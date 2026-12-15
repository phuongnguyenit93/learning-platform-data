# Auditing Failed Authorization: Auditing Denied Access Requests

## 1. Why Audit Failed Authorization Attempts?

Suppose a user of **tenant A** sends `GET /documents/doc-42`, but the document belongs to **tenant B**. The server denies access. A `403 Forbidden` or `404 Not Found` response may suffice to stop reading the data on that call, yet it is insufficient to answer audit questions:

- Which subject requested access, how were they authenticated, and in which tenant were they operating?
- Which **action** did the subject attempt on which **resource**?
- Which **RBAC**, **ABAC**, object-ownership check, or tenant boundary led to the denial?
- In which service was the decision made, under which policy version, and was it actually enforced?
- Is this a permission misconfiguration, normal misuse, or a resource-enumeration sweep?

**Auditing failed authorization** is the recording, protecting, analyzing, and reconciling of **unauthorized/denied** requests against actual enforcement outcomes. It is part of authorization foundations built on **subject, action, resource, context**: auditing supplies evidence to investigate and refine policies, while server-side authorization enforcement bears the responsibility of blocking unauthorized access.

A single `DENY` **does not by itself prove an attack**; a user may follow an old link or have just lost access. Conversely, seeing zero `DENY`s does not prove the system is safe: an endpoint may have forgotten to check permissions, or the logging pipeline may be dropping events.

## 2. Identifying the Exact Failure Type

Never infer authorization outcomes solely from HTTP status codes. A `404` response may intentionally mask resource existence, while a `500` can occur after a valid `ALLOW` decision.

| Case | Authorization outcome | Evidence type | Typical API response |
|---|---|---|---|
| No valid authentication credentials | Cannot identify subject to decide permissions | **Authentication failure**; record separate auth event | `401` |
| Valid subject missing required role | `DENY` | Authorization failure: `ROLE_MISSING` | `403` |
| Subject has role but does not own object | `DENY` | Authorization failure: `OWNER_MISMATCH` | `403` or `404` |
| Active tenant differs from resource tenant | `DENY` | Authorization failure: `TENANT_MISMATCH` | `403` or `404` |
| Required attribute unsatisfied (MFA, status, scope) | `DENY` | Authorization failure: `CONDITION_NOT_MET` | `403` |
| Policy evaluation service timed out/unavailable | `ERROR`, handled **fail closed** | Authorization system error: `POLICY_UNAVAILABLE` | Usually `503` |
| `ALLOW` decision but business logic failed | `ALLOW` | Business/application error; **do not** label as authorization failure | `4xx`/`5xx` per cause |
| Privilege bypass discovered because execution skipped PEP | May have **no decision** | Security incident / enforcement gap | Cannot be inferred from HTTP |

`DENY` is a decision from the **Policy Decision Point (PDP)**; the **Policy Enforcement Point (PEP)** must block the operation. An `ERROR` during permission evaluation must never turn into `ALLOW`. For accurate investigations, logs can separately record **`decision`** and **`enforcement_result`** instead of conflating them. When users are not permitted to know a resource exists, the API may return `404`; the internal denial code must still be safely stored in the audit log.

## 3. Where to Log to Observe Actual Decisions?

Auditing must hook into the server points that **actually decide and enforce permissions**, such as middleware, service methods, resolvers, job handlers, consumers, or data-access layers. API gateway logs are useful but insufficient when policies require `owner_id`, `document.tenant_id`, invoice status, or user attributes unavailable to the gateway.

```mermaid
flowchart TD
  A[Request / background job] --> B{Subject authenticated?}
  B -->|No| C[Authentication failure event]
  B -->|Yes| D[PEP: assemble subject, action, resource, context]
  D --> E[PDP: evaluate RBAC / ABAC / object / tenant]
  E --> F{Decision}
  F -->|ALLOW| G[Execute operation with data constraints]
  F -->|DENY| H[Block operation, 403 or 404]
  F -->|ERROR| I[Fail closed, appropriate error response]
  H --> J[Authorization audit event]
  I --> J
  J --> K[Outbox / durable queue]
  K --> L[Central collector]
  L --> M[(Protected audit store)]
  M --> N[Investigation / alerting / reconciliation]
```

If one request traverses multiple services or checks multiple objects, **multiple decisions** may occur, each with its own `event_id` while sharing `trace_id` or `request_id`. Never log one `DENY` at the gateway and assume every downstream service checked permissions. For batch operations, check permissions on **each object or query scope**, and record which object/scope was denied without leaking disallowed data.

Logs must originate from **server-verified** context: principal from authentication results, verified tenant, resource type, and metadata from trusted sources. Never use arbitrary `userId`, `roles`, or `tenantId` from the request body as audit identities.

## 4. Designing a Useful Authorization Failure Event

A good event answers **who, did what, to which object, where, when, why it failed, and whether it was blocked**. Use a versioned schema and standardized reason codes so multiple services can be queried uniformly.

| Field | Meaning |
|---|---|
| `event_id`, `schema_version` | Unique ID for event deduplication and schema evolution control. |
| `occurred_at`, `received_at` | Decision timestamp and collector receipt timestamp; use UTC. |
| `trace_id`, `request_id` | Correlates request, authorization decision, and business actions across services. |
| `service`, `enforcement_point` | Service and exact checkpoint that evaluated permissions. |
| `subject.id`, `subject.type` | Authenticated subject; may be a user or service account. |
| `actor.id`, `on_behalf_of.id` *(when needed)* | Distinguishes the acting agent from the delegated/represented subject. |
| `subject_tenant_id` | Active tenant verified by the server. |
| `action` | Requested permission, e.g., `document:read`, `invoice:approve`, `report:export`. |
| `resource.type`, `resource.id` | Resource type and identifier; avoid dumping resource contents. |
| `resource.tenant_id` | Resource-owning tenant **if safely known from trusted data**. |
| `decision`, `reason_code` | `DENY` or `ERROR`, paired with stable codes like `ROLE_MISSING`, `TENANT_MISMATCH`. |
| `policy.id`, `policy.version` | Policy/rule evaluated and its version at decision time. |
| `enforcement_result` | Confirms the PEP actually `BLOCKED`, or another state upon error. |
| `context_summary` | Controlled, sensitive-data-filtered attributes influencing the decision. |

**Example:** a user with role `viewer` in tenant A requests reading a document belonging to tenant B; the service checks internal metadata and denies it.

```json
{
  "event_id": "2e4579b0-7162-4a51-9a18-0c211c2d4576",
  "schema_version": "1.0",
  "occurred_at": "2026-11-28T10:21:45.510Z",
  "trace_id": "trace-a9c1",
  "request_id": "req-82f3",
  "service": "document-service",
  "enforcement_point": "DocumentService.getById",
  "subject": { "id": "user-104", "type": "user" },
  "subject_tenant_id": "tenant-A",
  "action": "document:read",
  "resource": {
    "type": "document",
    "id": "doc-42",
    "tenant_id": "tenant-B"
  },
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "policy": { "id": "documents.read", "version": "v17" },
  "enforcement_result": "BLOCKED",
  "context_summary": { "same_tenant": false, "role_class": "viewer" }
}
```

The server is not always allowed or required to look up the tenant of an unauthorized object. If `resource.tenant_id` is unverified or looking it up leaks information, **omit the field or record `unknown` per schema** rather than guessing from client-sent IDs. IDs themselves can be sensitive data; restrict read access and use pseudonyms if audit goals permit.

### `reason_code` Conventions

Reason codes may include `ROLE_MISSING`, `PERMISSION_MISSING`, `OWNER_MISMATCH`, `TENANT_MISMATCH`, `CONDITION_NOT_MET`, `EXPLICIT_DENY`, `POLICY_UNAVAILABLE`, and `POLICY_EVALUATION_ERROR`. Reason codes must **match the actual policy outcome**: never record `ROLE_MISSING` when the denial was due to missing MFA or tenant mismatch. Maintain a versioned code table and avoid free-form error strings.

Internal audit reasons need not match the message returned to the client. For example, return a generic `404` to avoid revealing resource existence, while the audit log accessible only to authorized personnel records `TENANT_MISMATCH`.

## 5. Example PEP Audit Enforcement

The illustration below uses service-layer TypeScript. `loadAuthorizationMetadata` is a controlled internal helper returning only metadata needed for the decision; it never returns document contents prior to `ALLOW`. The event writer **is invoked when `DENY` or a policy evaluation error occurs**, coordinated with the log system's durability policy.

```ts
type PolicyDecision =
  | { effect: "ALLOW"; policyId: string; policyVersion: string }
  | { effect: "DENY"; reasonCode: string; policyId: string; policyVersion: string }
  | { effect: "ERROR"; reasonCode: string; policyId: string; policyVersion: string };

type RequestContext = {
  subjectId: string;       // obtained from server authentication
  activeTenantId: string;  // verified tenant
  requestId: string;
  traceId: string;
};

async function readDocument(ctx: RequestContext, documentId: string) {
  const metadata = await documentRepository.loadAuthorizationMetadata(documentId);
  if (!metadata) throw new NotFoundError();

  let decision: PolicyDecision;
  try {
    decision = await policyEngine.evaluate({
      subjectId: ctx.subjectId,
      subjectTenantId: ctx.activeTenantId,
      action: "document:read",
      resourceId: metadata.id,
      resourceTenantId: metadata.tenantId,
      ownerId: metadata.ownerId
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyId: "documents.read",
      policyVersion: "unknown"
    };
  }

  if (decision.effect !== "ALLOW") {
    // auditOutbox.persist() must ensure durable writes per deployment policy;
    // if writing fails, handle per operational rules and always block access.
    await auditOutbox.persist({
      event_id: crypto.randomUUID(),
      schema_version: "1.0",
      occurred_at: new Date().toISOString(),
      trace_id: ctx.traceId,
      request_id: ctx.requestId,
      service: "document-service",
      enforcement_point: "DocumentService.readDocument",
      subject: { id: ctx.subjectId, type: "user" },
      subject_tenant_id: ctx.activeTenantId,
      action: "document:read",
      resource: {
        type: "document",
        id: metadata.id,
        tenant_id: metadata.tenantId
      },
      decision: decision.effect,
      reason_code: decision.reasonCode,
      policy: { id: decision.policyId, version: decision.policyVersion },
      enforcement_result: "BLOCKED"
    });

    if (decision.effect === "ERROR") throw new ServiceUnavailableError();
    throw new ForbiddenError(); // may choose 404 to mask existence
  }

  // Repository must also bind tenant/object constraints when fetching data.
  return documentRepository.findByIdWithinTenant(documentId, ctx.activeTenantId);
}
```

This is **architecture-illustrative** code, not a standalone runnable app: `policyEngine`, `auditOutbox`, exception classes, and repository are adapters to implement. If a valid policy allows **controlled cross-tenant access**, the repository must enforce that granted scope instead of hardcoding `activeTenantId`; the example above assumes documents are readable only within the active tenant. When metadata is not found, record a **resource lookup event** if needed for investigation rather than arbitrarily labeling a lookup miss as `DENY`.

Distinguish **recording the decision** from **confirming the response was returned**. `enforcement_result: "BLOCKED"` in the example indicates the PEP did not invoke the read operation after denial; if proof of HTTP status and request termination is needed, record an additional outcome at the HTTP layer sharing `request_id`. When policies or data change between check and execution (TOCTOU), combining permission checks with conditions on update/read queries ensures the server enforces the exact scope.

## 6. Reliably Delivering Events to the Central Audit Store

A denial log has value only if it is recorded, retrievable, and trustworthy. The ingestion chain should include **schema validation**, UTC timestamps, delivery via durable queues or outboxes, retry/idempotency handling, and access control over the audit store.

| Risk | Mitigation |
|---|---|
| Service or collector interrupted | Use an SLA-appropriate outbox/durable queue, backoff retries, backlog monitoring, and dead-letter queues. |
| Retries inflate `DENY` counts | Preserve the same `event_id` across redeliveries; deduplicate at the collector. |
| Event misses fields or has a new schema | Validate against `schema_version`, quarantine malformed records, and alert; never guess permission results. |
| Service clocks drift | Record both `occurred_at` and `received_at`, synchronize clocks; do not trust absolute ordering under clock skew. |
| Audit logs altered or deleted | Separate application and log-admin privileges, restrict edits/deletes, use immutable or tamper-evident storage where appropriate. |
| One tenant reads another tenant's logs | Enforce server-side authorization on audit search/export APIs; log audit access itself. |
| Sensitive data leaks into logs | Use field allowlists, standardized reason codes, secret redaction, and policy-based retention. |

In systems with strict audit requirements, it may be necessary to **halt sensitive operations when audit events cannot be durably written**. Elsewhere, a local outbox may allow proceeding with alerts and catch-up delivery. Failure policies for the logging pipeline must be defined up front and tested. Even if the pipeline fails, **never turn `DENY` or `ERROR` into `ALLOW`**.

Do not randomly sample critical `DENY`/`ERROR` events merely due to high volume: sampling can break the evidentiary chain. Instead design scalability, storage tiers, and reasonable retention policies, while tuning `ALLOW` logging volume according to audit goals.

## 7. Reading Logs to Investigate Incidents and Detect Anomalies

An investigator should start from `trace_id`, `request_id`, `subject.id`, or `resource.id`; trace decisions at each PEP; and correlate **access logs**, **authentication logs**, and **business audit logs**. Three core questions are:

1. **Why was it denied?** Inspect `reason_code`, `policy.version`, roles/attributes at evaluation time, and tenant boundaries.
2. **Was it actually blocked?** Inspect `enforcement_result`, API response, and data side effects. A `DENY` log is insufficient if data was already returned beforehand.
3. **Is the denial part of a suspicious pattern?** Analyze rate, multiple target objects/tenants, privileged accounts, policy errors, and configuration changes around the event time.

Example query to detect abnormally high cross-tenant denials (table/columns illustrative):

```sql
SELECT
  subject_id,
  subject_tenant_id,
  COUNT(*) AS denied_attempts,
  COUNT(DISTINCT resource_id) AS distinct_targets
FROM authorization_audit_events
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
  AND decision = 'DENY'
  AND reason_code = 'TENANT_MISMATCH'
GROUP BY subject_id, subject_tenant_id
HAVING COUNT(*) >= :threshold;
```

This is an **investigative signal**, not proof of account compromise. Dashboards can track denial rates by action/service/policy, `ERROR` counts from PDP unavailability, blocked sensitive operations, and mismatches between service decision counts and collector ingestion counts. A shift in `DENY` rates after deploying a new policy may indicate a permission bug or the policy's intended effect.

**Typical scenario:** within 10 minutes, a user in tenant A requests 60 different document IDs, mostly denied with `TENANT_MISMATCH`. Investigators use `trace_id` to correlate requests; verify whether any export/download succeeded; check the `documents.read` policy; and find causes such as a client bug, cross-tenant cache pollution, or ID enumeration. If a request returned `200` with a tenant B document lacking a valid `ALLOW` decision, that indicates a suspected **authorization bypass**, which must be escalated separately at high priority.

## 8. Security and Privacy of the Audit Log Itself

Authorization failure logs can reveal tenant structure, resource names, privileged roles, internal paths, or usage habits. Never treat logs as public data simply because they record failed access.

- **Never log secrets:** tokens, passwords, session cookies, API keys, `Authorization` headers, raw request bodies, or unnecessary personal data.
- **Minimize data:** prefer IDs, resource types, reason codes, and condensed attributes; log raw details only when genuinely required for investigation and permitted.
- **Separate privileges:** investigators, operators, and administrators need different viewing rights; enforce tenant boundaries and audit log search/export actions as well.
- **Preserve evidence:** restrict modifications, implement retention, archiving, policy-driven deletion, and appropriate integrity checks.
- **Prevent log injection:** serialize events via schema, escape on display; never concatenate arbitrary strings from client path parameters.

For instance, avoid logging `"User alice@example.com was denied reading payroll of bob@example.com"`. Better to store `subject.id`, `resource.id`, `action`, `reason_code`, `policy.version`; authorized personnel then use controlled workflows to resolve identities and related context.

## 9. Testing Failed Authorization Auditing End-to-End

The goal of testing is not just seeing `403`, but proving **no unauthorized access occurred**, an **accurate record exists**, and the record is **queryable** from the audit store.

| Test case | What to verify |
|---|---|
| RBAC: user lacks `invoice:approve` | Server does not approve invoice; `DENY` recorded with accurate role/permission reason code. |
| ABAC: user lacks MFA or required condition | Operation halted; log captures relevant condition with minimized data. |
| Object-level: user knows another user's document ID | Cannot read contents; `DENY` bound to resource/action and matching reason code. |
| Cross-tenant: request spoofs tenant or object ID | Uses verified tenant, leaks no cross-tenant data; event reflects boundary violation. |
| Secondary endpoints: download/export/bulk/background jobs | All check permissions and log denied decisions, even when bypassing UI or gateway. |
| Unauthenticated or expired token | `401` and authentication log; never fabricate a subject for an authorization event. |
| PDP timeout/policy error | Fail closed, log or detect `ERROR`, and alert on PDP health. |
| API returns `404` to mask resource | Does not reveal resource to client; internal audit still records accurate decision if evaluated. |
| Duplicate event delivery during queue retry | Counts only one logical decision per `event_id`. |
| Audit collector failure/event loss | Retries, backlog, alerts, or defined fallback behavior; never silently treats audit as succeeded. |
| Querying/exporting another tenant's audit logs | Log API blocks access and audits the sensitive access attempt. |

When writing **BOLA/IDOR** tests, vary `resource.id` while keeping the same authenticated account, testing resources owned by other users and other tenants, then check both returned data and audit events. When testing **BFLA**, call privileged functional endpoints directly instead of relying on hidden frontend buttons. For TOCTOU logic, change permissions between the check and data operation to verify repository-level constraints still hold.

## 10. Short Hands-on Exercise

An application allows an `editor` to edit their own documents within the current tenant. User `user-21` holds role `editor` in `tenant-A` and sends `PATCH /documents/doc-99`. Trusted metadata shows `doc-99` belongs to `tenant-A` but has `owner_id = user-88`.

**Prompt:** identify the authorization decision, appropriate reason code, audit fields to store, and how to verify access was blocked.

**Solution hint:** If policy requires ownership, the decision is `DENY` with code `OWNER_MISMATCH`. The event must contain `user-21`'s ID, tenant A, action `document:update`, `doc-99`'s ID, policy ID/version, enforcement point, request/trace IDs, UTC timestamp, and `enforcement_result = BLOCKED`. Do not store document content or the raw PATCH payload. Verify document contents and version remained unchanged; query the event from the audit store by `request_id`; check for `403` or `404` response per API contract. If policy permits editors to edit others' documents, re-evaluate against the **actual policy**: never deduce `OWNER_MISMATCH` solely from a role name.

## 11. Pre-Production Checklist

1. Place PEPs on every sensitive server-side path; accurately evaluate subject, action, resource, and context across RBAC/ABAC/object/tenant rules.
2. Record `DENY` and `ERROR` using a shared schema, standardized `reason_code`, correlation IDs, and policy version.
3. Ensure the PEP blocks execution; distinguish permission decisions from HTTP codes, authentication failures, and business errors.
4. Deliver audit events over appropriately durable channels; monitor event loss, retries, duplicates, and latency.
5. Protect logs against unauthorized modification/deletion/access; minimize sensitive data and define retention periods.
6. Prove via testing that **unauthorized requests are blocked** and **denial evidence is queryable**, even across multiple services, tenants, or objects.

**Auditing failed authorization** is valuable when denied events are recorded faithfully, tied to actual policy and enforcement outcomes, stored securely, and rich enough for analysis. It exposes authorization gaps and suspicious behavior without turning the logging system into another sensitive-data leak vector.
