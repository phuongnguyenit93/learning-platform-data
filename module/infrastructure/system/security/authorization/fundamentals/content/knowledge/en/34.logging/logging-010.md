# Centralized authorization log: centralizing authorization logs

## 1. What do centralized authorization logs record?

In a system spanning multiple APIs, services, and tenants, the question **"Who was permitted or denied which action, on which resource, under which policy, and at what time?"** cannot be reliably answered using HTTP access logs alone. A request may return `200` while skipping permission checks; conversely, a request returning `500` may have **passed authorization** and then failed due to a business error.

A **centralized authorization log** is a mechanism for collecting, normalizing, and centrally storing **authorization decisions** made across the system. Every event should capture at least the four components of a decision:

- **Subject:** the user, service account, delegated actor, or process requesting access.
- **Action:** `document:read`, `invoice:approve`, `member:invite`, `report:export`, etc.
- **Resource:** the target object or collection, bound to its tenant/organization scope where applicable.
- **Context:** conditions relevant to the decision, such as active tenant, timestamp, authentication level, object state, or applied policy.

An authorization system may combine **RBAC** (roles), **ABAC** (attributes), **object-level permissions**, and **tenant** boundaries. Centralized logs must allow investigating these decisions even when emitted by multiple distinct services. They support auditing, incident analysis, abuse detection, and policy verification; logging itself **never replaces server-side authorization checks**.

### Distinguishing related log types

| Record type | Example | Question answered |
|---|---|---|
| Authentication log | Expired token, successful MFA login | How was the subject authenticated? |
| Authorization decision log | `DENY` when user reads another tenant's document | What was the access decision, and on what basis? |
| HTTP/access log | `GET /documents/42` returned `403` in 18 ms | Which request hit the endpoint and how did it respond? |
| Business audit log | Invoice transitioned from `PENDING` to `APPROVED` | Which business operation actually occurred? |

These logs **complement** one another. For instance, `ALLOW` only confirms the request passed authorization at evaluation time; it does not prove the operation succeeded. Correlate with business audit logs when confirming data changes.

## 2. Where in the processing flow should you log?

A typical design separates three roles:

- **Policy Enforcement Point (PEP):** the gate enforcing permissions, such as middleware, a service method, or a data-access layer; allows execution to proceed only upon a valid `ALLOW`.
- **Policy Decision Point (PDP):** the component evaluating policy, whether an in-process library or a dedicated service.
- **Authorization event collector:** receives decision events over a durable channel, normalizes them, and writes them to the central log store.

```mermaid
flowchart TD
    A[Client / service caller] --> B[API / service: PEP]
    B --> C[PDP: evaluate subject + action + resource + context]
    C --> D{Decision?}
    D -->|ALLOW| E[Proceed with business operation]
    D -->|DENY / ERROR| F[Block operation]
    C --> G[Emit authorization decision event]
    G --> H[Outbox / durable queue]
    H --> I[Collector: validate + normalize + deduplicate]
    I --> J[(Central log store)]
    J --> K[Audit / incident investigation / alerts]
```

**Key principle:** permission checks happen on the server at every sensitive entry point (APIs, background jobs, consumers, exports, data queries). Never rely on frontend-hidden buttons or prior gateway checks alone. When a PEP handles a decision, it creates an event sharing correlation IDs with the request; log delivery must be designed so collection failures never accidentally flip `DENY` into `ALLOW`.

Logging at the gateway can be useful, yet **is insufficient** when permissions depend on `document.ownerId`, record tenant, or business state known only to the service/repository. Every point making an **actual authorization decision** must emit its own record. When a request triggers multiple policy checks, multiple authorization events can share `trace_id` and `request_id`.

## 3. Standardizing the event schema

If each team logs ad-hoc strings like `permission=false`, `forbidden`, or `notAllowed`, unified search breaks down. Define a **versioned schema** clearly separating required and optional extension fields.

| Field | Meaning / notes |
|---|---|
| `event_id`, `schema_version` | Unique ID for deduplication; data contract version. |
| `occurred_at`, `received_at` | Decision timestamp and log ingestion timestamp; use UTC with explicit timezone. |
| `trace_id`, `request_id` | Links decisions across APIs, services, and data stores. |
| `subject.id`, `subject.type` | Stable user/service ID; never log tokens or credentials. |
| `subject.roles` | Role snapshot at evaluation time if needed; consider size and sensitivity. |
| `tenant_id` | Requested/active tenant; distinguish from owning resource tenant where needed. |
| `action` | Normalized permission name, preferably `resource:operation`. |
| `resource.type`, `resource.id`, `resource.tenant_id` | Target resource type, ID, and tenant boundary; avoid sensitive names/details. |
| `decision` | `ALLOW`, `DENY`, or `ERROR` if policy evaluation failed. |
| `reason_code` | Controlled reason code, such as `TENANT_MISMATCH`, `ROLE_MISSING`, `POLICY_UNAVAILABLE`. |
| `policy.id`, `policy.version` | Deciding policy/rule and version; tracks changes over time. |
| `enforcement_point`, `service`, `environment` | Checkpoint location, service, and originating environment. |
| `context_summary` | Only **genuinely relevant**, filtered attributes such as `mfa_level` or `ownership_match`; avoid dumping raw contexts. |

Example access denial due to crossing tenant boundaries:

```json
{
  "event_id": "8c19d9a5-5b10-4918-87ba-90cbcf1e5da7",
  "schema_version": "1.0",
  "occurred_at": "2026-11-28T09:15:30.124Z",
  "trace_id": "trace-c37e15",
  "request_id": "req-7f31",
  "service": "document-service",
  "environment": "production",
  "enforcement_point": "DocumentService.readById",
  "subject": { "id": "user-104", "type": "user", "roles": ["viewer"] },
  "tenant_id": "tenant-A",
  "action": "document:read",
  "resource": {
    "type": "document",
    "id": "doc-42",
    "tenant_id": "tenant-B"
  },
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "policy": { "id": "documents.read", "version": "2026-11-12.3" },
  "context_summary": { "same_tenant": false, "ownership_match": false }
}
```

In this example, the user's identity is known, yet a `tenant-A` user requested a `tenant-B` document. Denial must execute **before any query returning content**, or directly within a tenant-constrained query layer. Even a pristine `DENY` log is useless if the service already leaked data prior to logging.

### Notes on outcomes and HTTP status codes

`DENY` is an **authorization evaluation result** and does not force the server to return `403`. When unauthenticated, APIs typically return `401` and log an authentication event. When a resource exists yet its existence must remain hidden, APIs can return `404` while the authorization event still records `DENY` with an internal reason code. On PDP failures or timeouts, log `ERROR` and enforce **fail-closed** handling for protected actions; never mislog `ALLOW` or collapse `ERROR` into `DENY` losing investigative detail.

Never log raw policy expressions, SQL statements, JWTs, API keys, cookies, emails, IP addresses, or personal data fields without explicit audit justification. Use internal IDs/pseudonyms and set dedicated retention periods for sensitive fields.

## 4. Integration example at the enforcement point

Suppose a document management system lets users view documents when they belong to the right tenant and hold the right role or own the document. Every document-reading endpoint must invoke the same authorization check, including downloads and background tasks.

The TypeScript snippet below illustrates **binding events to decisions**, omitting HTTP adapters and concrete queue code:

```ts
type Decision = "ALLOW" | "DENY" | "ERROR";

type AuthorizationResult = {
  decision: Decision;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
};

type ReadDocumentInput = {
  subjectId: string;
  subjectTenantId: string;
  subjectRoles: string[];
  documentId: string;
  documentTenantId: string;
  traceId: string;
  requestId: string;
};

async function readDocument(input: ReadDocumentInput) {
  // In real apps, this receives tenant/resource looked up via
  // trusted data paths, never trusting client-supplied tenants.
  let result: AuthorizationResult;
  try {
    result = await evaluateDocumentReadPolicy(input);
  } catch {
    result = {
      decision: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyId: "documents.read",
      policyVersion: "unknown"
    };
  }

  // enqueueAuthorizationEvent must use a mechanism with suitable durability
  // (e.g., outbox/queue), monitored with retries, logging no tokens/raw PII.
  await enqueueAuthorizationEvent({
    event_id: crypto.randomUUID(),
    schema_version: "1.0",
    occurred_at: new Date().toISOString(),
    trace_id: input.traceId,
    request_id: input.requestId,
    service: "document-service",
    enforcement_point: "DocumentService.readDocument",
    subject: { id: input.subjectId, type: "user" },
    tenant_id: input.subjectTenantId,
    action: "document:read",
    resource: {
      type: "document",
      id: input.documentId,
      tenant_id: input.documentTenantId
    },
    decision: result.decision,
    reason_code: result.reasonCode,
    policy: { id: result.policyId, version: result.policyVersion }
  });

  if (result.decision !== "ALLOW") {
    throw new ForbiddenError("Not authorized to access document");
  }

  // Repository must still enforce tenant/object bindings here.
  return documentRepository.findAuthorizedById(
    input.documentId,
    input.subjectTenantId
  );
}
```

This function is **illustrative**: `evaluateDocumentReadPolicy`, `enqueueAuthorizationEvent`, `ForbiddenError`, and the repository must be implemented for your system. For sensitive operations, specify what happens if events cannot be persisted durably: some compliance requirements demand **halting the operation**, while others allow proceeding with a local outbox and alerts. Regardless of policy, **logging failures must never convert `DENY`/`ERROR` into an allow decision**.

An easily missed detail is reading metadata to check `ownerId` or `tenantId`. Those lookups must use trusted sources without disclosing resource content. For mutations, enforce tenant/owner predicates inside the update statement itself to prevent **TOCTOU** (the resource or permission changing between check and use).

## 5. Centralizing logs across services: reliability and integrity

Centralization is more than shipping text lines to a dashboard. Collectors must ingest **structured events**, validate schemas, normalize UTC timestamps, add `received_at`, deduplicate, and enforce security controls.

A practical pipeline typically includes:

1. **At the PEP/PDP:** emit the event immediately upon evaluation. Assign `event_id` before sending and keep the same ID across retries.
2. **In transport:** use outboxes or durable queues matching SLAs to reduce log loss during service/collector outages. For outboxes, persist events within the matching transaction and forward asynchronously.
3. **At the collector:** validate `schema_version`, reject or quarantine malformed records, and handle redeliveries safely (at-least-once + deduplication by `event_id`). Never guess missing permission fields.
4. **In storage:** enforce audit-role read permissions, encrypt in transit and at rest, set retention policies, and protect against unauthorized edits/deletions.
5. **In monitoring:** track delivery rates, `received_at - occurred_at` lag, schema error counts, queue backlogs, dead-letter queues, and silent event sources.

For strict auditing requirements, append-only stores, WORM/immutable storage, or tamper-evident controls plus access logs strengthen integrity proof. Manage keys and deletion rights per organizational policy; **centralization alone does not make logs immutable**.

Key operational considerations:

| Risk | Mitigation |
|---|---|
| Queue or collector outage | Durable buffers/outboxes, backoff retries, backlog monitoring, threshold alerts. |
| Retries producing duplicate events | Preserve `event_id`; deduplicate idempotently at the collector. |
| Skewed service clocks | Store both `occurred_at` and `received_at`; use UTC and time sync. |
| Traffic bursts from permission-probing attacks | Rate-limit/shed load, partition storage, prioritize preserving critical `DENY` and `ERROR` events. |
| Policy updates complicating investigations | Store policy ID/version and retain policy version history across the audit window. |
| One tenant seeing another tenant's logs | Enforce authorization in the log query system itself and verify tenant server-side. |

For mandatory security audits, **never randomly sample away `DENY`/`ERROR`** merely to save storage. Operational observability metrics may aggregate, yet original decision trails must be preserved per applicable security and legal mandates. Deciding whether to retain all `ALLOW` events or sample them must align with explicit audit objectives rather than assuming any event can be dropped.

## 6. Securing data inside the log system itself

Authorization logs are sensitive: they reveal who owns which documents, tenant layouts, privileged accounts, and access rules. Therefore, the centralized log store is itself a **resource requiring authorization**.

- **Minimal collection:** use controlled reason codes and essential attribute snapshots; never store full request bodies, tokens, passwords, cookies, or policies containing secrets.
- **Access control:** auditors view necessary evidence; operations teams view reduced-detail statistics; cross-tenant queries require dedicated permissions and trails. Protect log search/export APIs too.
- **Integrity protection:** restrict edit/delete permissions from source apps; audit log access and log-system configuration changes.
- **Data lifecycle:** retention aligned with sensitivity and organizational rules; define processes for personal data handling, archival, authorized deletion, and backup recovery.
- **Prevent log injection:** send events via schemas/serializers and escape outputs properly when rendering; never concatenate user inputs into log lines.

**Example:** instead of logging `reason = "Alice cannot read Bob's November payroll"`, log `reason_code = "OWNER_MISMATCH"`, `subject.id`, `resource.id`, and `policy.version`. Authorized investigators can look up underlying records through controlled workflows while shared dashboards leak no document contents.

## 7. From logs to investigation and alerting

To trace a security event, start with `trace_id` or `request_id`, retrieve all authorization events chronologically, inspect `decision`, `reason_code`, `policy.version`, and resource tenant. Then cross-check access logs and business audit logs to answer: **was the decision enforced, and was data accessed or modified?**

Example analytical SQL query (table/column names illustrative):

```sql
SELECT
    subject_id,
    tenant_id,
    COUNT(*) AS denied_attempts,
    COUNT(DISTINCT resource_tenant_id) AS target_tenants
FROM authorization_events
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
  AND decision = 'DENY'
  AND reason_code = 'TENANT_MISMATCH'
GROUP BY subject_id, tenant_id
HAVING COUNT(*) >= :alert_threshold;
```

This highlights subjects repeatedly probing another tenant's resources. That could reflect a misconfigured client or scanning behavior—verify context before concluding. Never show target tenant details to unauthorized viewers.

Signals worth monitoring include spikes in `DENY`, `ERROR` when the PDP is unavailable, break-glass/privileged usage, `ALLOW` rate shifts after policy deployments, repeated cross-tenant attempts, and **enforcement points going silent**. Missing logs can indicate a broken collector rather than zero requests.

## 8. End-to-end testing and common pitfalls

Test **actual enforcement decisions**, **responses**, and **centrally stored events** together. Asserting only HTTP status codes misses observability blind spots; asserting only logs misses enforcement bypasses.

| Scenario | What must be verified |
|---|---|
| User has right role, tenant, and object | PEP permits; `ALLOW` event includes subject/action/resource/policy version. |
| User lacks required role or attribute | No data leaked; `DENY` event with accurate reason code. |
| User accesses another tenant's object via guessable ID | Server blocks on the data path; logs reflect target tenant and `TENANT_MISMATCH` if policy uses that code. |
| Authentication fails before identifying a valid subject | Logs authentication event; never attaches an arbitrary user to an authorization decision. |
| PDP timeout or policy load failure | Protected action blocked fail-closed; `ERROR` event emitted with alert signal. |
| User permissions change between two requests | Each decision reflects policy/attributes at evaluation time; no stale cache past SLA. |
| Single request checks multiple resources or services | All decisions traceable via `trace_id`/`request_id`; object-level checks never skipped. |
| Queue redelivers same event after reconnect | Log store processes one logical event per `event_id` without inflating alert metrics. |
| Collector outage or invalid schema | Buffering/retries or defined error handling, metrics, and alerts active; no silent log loss. |
| Regular user searches or exports another tenant's logs | Query/export blocked and this permission check itself is logged. |

**Design mistakes to avoid:** logging only `403` at the API gateway; logging `ALLOW` based on post-processing HTTP `200`; trusting client-sent `tenantId`; collapsing all PDP errors into `DENY` and losing reasons; letting request logs capture JWTs or PII; letting source services arbitrarily modify logs; omitting policy versions; failing to alert when collection stops; treating logging as an access-control mechanism.

## 9. Implementation checklist

Before operating a centralized authorization log in production, verify:

1. All sensitive flows enforce server-side authorization where full object/tenant context is available.
2. Decision events share a common schema, unique IDs, UTC timestamps, correlation IDs, policy versions, and stable reason codes.
3. `ALLOW`, `DENY`, and `ERROR` are kept distinct from HTTP status codes and business outcomes.
4. The pipeline implements reliable delivery, retries, deduplication, drop alerts, and clear logging-failure behavior.
5. Logs are protected by permissions, tenant isolation, sensitivity controls, integrity safeguards, and retention policies.
6. Tests verify both real enforcement and queryability of events from the central store.

A robust authorization system both **blocks unauthorized access at execution time** and **explains and proves decisions afterward**. Centralized authorization logs supply evidence for the latter—essential when access depends on roles, attributes, objects, tenants, and multiple collaborating services.
