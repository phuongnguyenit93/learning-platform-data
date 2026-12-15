# Decisions Logged: Production Checklist for Authorization Auditing

## 1. Lesson Objectives

In the **Production Checklist** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the **“Decisions logged”** criterion requires the system to prove that every critical authorization decision has been **evaluated, enforced, and recorded** with sufficient context for investigation, monitoring, and compliance verification. Having the server print an `HTTP 403` line or having gateway access logs is **not enough** to conclude the system logs authorization decisions.

Authorization in this module relies on **subject, action, resource, and context**. This lesson connects RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, and security testing to **decision traceability** in production. Authentication establishes identity; authorization decides whether access is granted; auditing helps answer **why that decision was enforced**, under which policy, and with what business effect.

After this lesson, learners will be able to:

- Distinguish **request/access logs**, **authentication events**, **authorization decision events**, **enforcement events**, and **domain audit events**.
- Design structured decision records containing subject, action, resource, tenant, policy version, effect, reason code, and correlation IDs.
- Record **PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE** per policy contract as well as permission evaluation errors; avoid confusing timeouts with legitimate denials.
- Structure logging at trusted boundaries (PEP/PDP), link decisions to enforcement outcomes, and avoid misleading duplicate logs.
- Protect audits from leaking tokens, secrets, PII, sensitive resource information, or unauthorized modification/deletion.
- Define reliability, storage, monitoring, alerting, retention requirements, and handling when the logging pipeline fails.
- Write **integration tests** verifying that audit records actually exist, contain accurate content, and do not leak data.

**Production passing criterion:** for every action group required by policy to be audited, test evidence and operational data demonstrate that allow/deny/error decisions are logged with all required attributes, reconcilable to the request and real outcome, protected, and have accountable owners when logging fails.

## 2. What Does “Decisions Logged” Mean?

Suppose user Alice calls `PATCH /api/tenants/tenant_A/documents/doc_A1`. Alice has a valid access token, yet update permission also depends on role, tenant membership, ownership, locked state, classification, and scope. The processing flow may look like this:

~~~mermaid
flowchart TD
    REQ[HTTP request] --> AUTHN[Authenticate token / session]
    AUTHN -->|Invalid| AUTHFAIL[Authentication failure event]
    AUTHN -->|Valid| LOAD[Server loads resource and trusted attributes]
    LOAD --> PDP[PDP: evaluate subject / action / resource / context]
    PDP --> DEC[Authorization decision event]
    DEC --> PEP{PEP enforces decision}
    PEP -->|PERMIT| SERVICE[Service / DB / queue]
    PEP -->|DENY| BLOCK[Block, no unauthorized side effects]
    PEP -->|Authz evaluation error| FAIL[Block and handle error safely]
    SERVICE --> EFFECT[Domain outcome / related audit]
    BLOCK --> AUDIT[(Audit pipeline)]
    FAIL --> AUDIT
    DEC --> AUDIT
    EFFECT --> AUDIT
~~~

**Distinctions:**

| Log/Event Type | Question Answered | Example | What It Cannot Replace |
| --- | --- | --- | --- |
| **Access log** | Where did the request go, what status/latency? | `PATCH /documents/{id} → 403` | Which policy denied; which role/tenant was active |
| **Authentication event** | Did identity/token/session verify successfully? | `invalid_audience` or `principal_verified` | Permission to perform action on object |
| **Authorization decision event** | What did the policy return and why? | `DENY / OWNER_MISMATCH / policy=v14` | Whether PEP actually blocked data writes |
| **Enforcement event** | How did the PEP apply the decision? | `blocked / HTTP 403` | Whether downstream business task succeeded or failed |
| **Domain audit event** | How did the actual resource change? | `DocumentUpdated / owner=alice` | Authorization decision permitting the change |
| **Infrastructure audit** | Which cloud/database API did the workload call? | Object storage `GetObject` | Application user's permission on a specific doc |

In small systems, the decision and enforcement can be recorded **in a single standardized event**, provided the event reflects truth. In architectures where PDP and PEP live in separate services, logs from the PDP can represent the **evaluation result**, while the PEP must record or provide evidence that it **applied** that result. Never treat a `PERMIT` returned by the PDP as proof that the business operation succeeded.

### 2.1. Why Is Logging Only HTTP Status Insufficient?

Two requests may both return `403` yet for completely different reasons:

- Bob is a viewer trying to edit doc_A1: lacks role for the action.
- Alice is an editor in tenant A trying to read doc_B1 in tenant B: tenant boundary.
- Alice's access token lacks the `documents:write` scope: token scope.
- A document is `locked`: ABAC condition on resource state.

Conversely, `404` may be **intentionally hiding the existence of a forbidden object**, rather than always meaning the object does not exist. Ensure **internal logs** capture diagnostic reason codes while **public responses** disclose neither existence nor cross-tenant details.

### 2.2. Boundary Between Authentication and Authorization

When a request **lacks a verified principal** (missing token, invalid signature, expired token), do not log this as `DENY_OWNER_MISMATCH` or arbitrarily assign a subject ID from an unverified token. Emit an **authentication failure event** or authorization precondition failure per organizational standard, never treating unverified claims as trusted identity.

Only after authentication does the system evaluate the action and resource with a trusted subject. Policy denial reasons such as RBAC, ABAC, owner, tenant, and scope must be logged distinctly for accurate analysis.

## 3. Outcome Model: Decisions Differ from Business Outcomes

A policy engine may return `PERMIT`, `DENY`, `NOT_APPLICABLE`, or `INDETERMINATE`; for simpler systems, the API contract may return allow/deny/error. Regardless of model, **only a valid PERMIT may proceed**.

| Decision / State | Meaning | What PEP Does | What Audit Should Record |
| --- | --- | --- | --- |
| `PERMIT` | Rule allows after evaluating all conditions | Proceeds if request remains valid; checks other business constraints | PERMIT decision + policy/reason, then outcome when known |
| `DENY` | Rule/policy explicitly denied | Does not execute forbidden action | DENY and appropriate reason code |
| `NOT_APPLICABLE` | No policy/rule applies | **Never default to ALLOW**; fail closed per contract | NOT_APPLICABLE with enforcement status blocked |
| `INDETERMINATE` | Unable to conclude due to data/policy error | Blocks, returns safe error | INDETERMINATE and sanitized error category |
| `TIMEOUT/UNAVAILABLE` | PIP/PDP or permission source failed to respond in time | Blocks; handles 5xx/timeout per contract | Authz infrastructure error separate from business DENY |

Dependency errors must not be turned into `PERMIT` to avoid disruption; nor should they be lumped under `FORBIDDEN_BY_ROLE`, which hides operational failures.

**Comparison example:**

~~~text
Decision:  PERMIT documents:update doc_A1
PEP:       authorize => continue
Domain:    database update fails due to version conflict
HTTP:      409 Conflict

Conclusion: The PERMIT decision was real, but the operation DID NOT succeed.
            Must not log a successful DocumentUpdated DomainEvent.
~~~

The reverse case is even worse: a `DENY` event is logged yet the database updated before the PEP rejected it. Audits must therefore be tied to **enforcement and side effects**, and tests must prove prohibited actions did not occur.

## 4. Designing Structured Decision Records

Use structured logging rather than free-form strings like “Alice denied”. Every event needs a **versioned schema**, standardized identifier fields, and stable reason codes for filtering, alerting, and investigation.

### 4.1. Recommended Fields

| Field | Purpose | Security Note |
| --- | --- | --- |
| `schemaVersion` | Marks audit event structure version | Enables schema evolution and parsers |
| `eventId`, `decisionId` | Deduplicates events, correlates across systems | Server-generated; never trust client values |
| `occurredAt` | Decision timestamp | UTC ISO-8601, synchronized clocks |
| `requestId`, `traceId` | Links requests, spans, domain events | Never put tokens/secrets in trace attributes |
| `service`, `environment` | Originating service and environment | Pinpoints exact instance/deployment |
| `subjectRef`, `issuer` | Verified principal and identity source | May use internal ID or controlled pseudonym |
| `tenantRef` | Server-confirmed tenant | Never treat body tenant as proof |
| `action` | Canonical evaluated action | E.g., `documents:update`, not just HTTP method |
| `resourceType`, `resourceRef` | Checked resource type and ID | Limit sensitive info; log access control policies |
| `contextSummary` | Policy attributes needed for explanation | Log flags/groups/versions only, never dump full objects |
| `policyId`, `policyVersion` | Actual policy/bundle used | Crucial when policies change frequently |
| `decision`, `reasonCode` | PDP result and standardized reason | Distinguish DENY, missing attributes, timeout |
| `enforcement` | Whether PEP allowed, blocked, or remained inconclusive | Do not infer from HTTP status alone |
| `outcome` | Business result once known | May be a follow-up event, avoid premature success logs |
| `durationMs` | Permission evaluation duration | Tracks performance, timeouts, caching |

Not every field is mandatory for every event type. For instance, a non-existent resource may lack an owner, and a failed authentication request lacks a trusted subject. **Use explicit null/explanatory reasons** rather than fabricating metadata to make the schema look complete.

### 4.2. JSON Example for a Denied Decision

~~~json
{
  "schemaVersion": "1.0",
  "eventType": "authorization.decision",
  "eventId": "evt_authz_8f2d",
  "decisionId": "dec_3498",
  "occurredAt": "2026-11-28T10:10:31.240Z",
  "requestId": "req_71c2",
  "traceId": "trace_90ac",
  "service": "documents-api",
  "environment": "production",
  "subjectRef": "user_bob",
  "issuer": "trusted-idp",
  "tenantRef": "tenant_A",
  "action": "documents:update",
  "resourceType": "document",
  "resourceRef": "doc_A1",
  "contextSummary": {
    "role": "viewer",
    "membershipActive": true,
    "resourceTenantMatches": true
  },
  "policyId": "documents-authorization",
  "policyVersion": "v14",
  "decision": "DENY",
  "reasonCode": "ROLE_NOT_ALLOWED",
  "enforcement": "BLOCKED",
  "httpStatus": 403,
  "durationMs": 8
}
~~~

IDs and values are **hypothetical**. In real systems, `subjectRef` and `resourceRef` may be personal or sensitive data; consider opaque IDs/pseudonyms, encryption, and access controls before writing. A simple hash of a predictable ID **does not automatically ensure anonymity**; stronger pseudonymization requires dedicated design such as keyed pseudonymization with key management.

### 4.3. Stable Reason Codes, Never Raw Exceptions

Illustrative internal vocabulary:

| Group | Illustrative Reason Code |
| --- | --- |
| Token scope | `SCOPE_MISSING` |
| RBAC | `ROLE_NOT_ALLOWED` |
| Tenant isolation | `TENANT_MISMATCH`, `MEMBERSHIP_INACTIVE` |
| Ownership / BOLA | `OWNER_MISMATCH` |
| ABAC | `CLASSIFICATION_TOO_HIGH`, `RESOURCE_LOCKED` |
| Missing evaluation data | `ATTRIBUTES_UNAVAILABLE` |
| PDP/PIP error or timeout | `POLICY_EVALUATION_ERROR`, `POLICY_TIMEOUT` |
| No applicable rule | `NO_APPLICABLE_POLICY` |

Reason codes are a **system-defined vocabulary**, not a universal standard across all PDPs. Avoid writing raw DB/provider exception messages directly into broadly accessible logs, as messages may expose SQL, URIs, object names, or sensitive data. Deep diagnostic details can go to tighter-restricted logs linked by ID.

## 5. Logging at Which PEP, PDP, and Execution Paths?

**PDP (Policy Decision Point)** computes decisions. **PEP (Policy Enforcement Point)** blocks or allows operations. **PIP (Policy Information Point)** supplies roles, memberships, tenants, owners, and context attributes. **PAP (Policy Administration Point)** manages, approves, and publishes policies.

| Event Emitter | What Should Be Recorded? | Risk If Logging Only There |
| --- | --- | --- |
| **PDP** | Decision, policy version, applied rules/conditions, duration, error category | PDP returns PERMIT yet PEP might skip it or action might fail |
| **PEP at HTTP endpoint** | Normalized principal/action/resource, received decision, enforcement, HTTP mapping, requestId | Other endpoints, batches, or background jobs may not pass through the same PEP |
| **Service/domain boundary** | Permission checks for operations shared across callers, business outcome | Lacks HTTP context if correlation context is missing |
| **Repository / database guard** | Condition/row-level access outcomes when design allows | Does not always know business policy/subject |
| **PAP / policy lifecycle** | Who edited, approved, published, or rolled back which policy version | Does not replace runtime request decision events |
| **Gateway / authn** | Credential validation and request metadata | Does not know object owner/tenant or permission rules |

**Implementation recommendation:** designate an **authoritative audit point** for each action type. The PDP can emit decision events and the PEP can emit enforcement events, linked by `decisionId`. If logging one consolidated event at the PEP, ensure it uses the **real PDP result**, never guessing from status codes or frontend logic.

### 5.1. Avoiding Misleading Duplicate Events

A request may traverse a gateway, GraphQL resolver, service, and repository, each performing permission checks. Logging **multiple genuinely distinct decisions** is valid; truth should not be collapsed away. However, resending the same event due to network retries must share the same `eventId` or idempotency key so consumers can deduplicate.

Distinguish:

- **Decision ID:** identifies one policy evaluation for a specific action/resource request.
- **Event ID:** identifies an emitted audit record; one decision may have both a decision event and an enforcement event.
- **Request ID / trace ID:** groups multiple decisions and domain events within the same request/workflow.
- **Operation ID:** links steps of an asynchronous job, export, or retry after the HTTP request ends.

If a batch processes 100 objects, logging only `batch=ALLOW` is insufficient when policy requires permissions **per object**. Emit a summary event with counts plus controlled per-object or manifest events per audit requirements; never let aggregation erase tenant-boundary evidence.

### 5.2. Cached Decisions and Policy Versions

If caching `PERMIT`/`DENY` results, explicitly log the **decision used** (including cache hits), policy source, policy version, data age, and design-specified permission freshness mechanism. Never log “PDP evaluated” if it actually only read cache. Sensitive actions must obey freshness requirements on memberships/ownership and revocation deadlines.

**Trust boundary:** `subjectRef` must come only from an authenticated principal. `action` is mapped by the server from the operation. `resourceRef` and `tenantRef` must match the real resource from a trusted source. Request header `X-User-Role`, body `isAdmin`, or client-provided `tenantId` must never be treated as verified facts when constructing audits.

## 6. Illustrative TypeScript Code: Consistent Decision and Enforcement Logging

This is **architecture-illustrative pseudocode**, not a complete library. It assumes the request already passed authentication middleware, real adapters are implemented, and the audit sink has durability suited to the application's policy.

### 6.1. Separating Policy Outcomes from Infrastructure Errors

~~~ts
type PolicyEffect =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type PolicyResult = {
  effect: PolicyEffect;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
};

type AuditRecord = {
  eventId: string;
  decisionId: string;
  requestId: string;
  subjectRef: string;
  tenantRef: string | null;
  resourceRef: string | null;
  action: string;
  policyId: string;
  policyVersion: string;
  decision: PolicyEffect;
  reasonCode: string;
  enforcement: "ALLOWED" | "BLOCKED";
  // Null when action was allowed but final HTTP result is not yet known.
  httpStatus: number | null;
};

async function handleDocumentUpdate(req: Request, res: Response) {
  const principal = req.auth; // Principal authenticated by middleware
  const action = "documents:update"; // Server-determined action
  const requestId = req.requestId;
  const decisionId = newDecisionId();

  // Lookup can fail; that error must become INDETERMINATE, never bypass audit.
  let resource: Document | null = null; // Document is the application's domain type.
  let result: PolicyResult;
  try {
    resource = await documents.findByIdForAuthorization(req.params.documentId);
    if (!resource || resource.tenantId !== req.params.tenantId) {
      // Do not disclose existence of objects belonging to another tenant.
      result = {
        effect: "DENY",
        reasonCode: "RESOURCE_NOT_ACCESSIBLE",
        policyId: "document-policy",
        policyVersion: currentPolicyBundleVersion()
      };
    } else {
      result = await policy.evaluate({
        subject: principal,
        action,
        resource,
        context: await loadTrustedContext(principal, resource)
      });
    }
  } catch (_error) {
    result = {
      effect: "INDETERMINATE",
      reasonCode: "POLICY_EVALUATION_ERROR",
      policyId: "document-policy",
      policyVersion: currentPolicyBundleVersion()
    };
  }

  const tenantRef = resource?.tenantId ?? null;
  const allowed = result.effect === "PERMIT" &&
    resource !== null && resource.tenantId === req.params.tenantId;
  const httpStatus =
    allowed ? null :
    result.effect === "INDETERMINATE" ? 503 :
    result.reasonCode === "RESOURCE_NOT_ACCESSIBLE" ? 404 : 403;

  const record: AuditRecord = {
    eventId: newAuditEventId(),
    decisionId,
    requestId,
    subjectRef: principal.subjectId,
    tenantRef,
    resourceRef: resource?.id ?? null,
    action,
    policyId: result.policyId,
    policyVersion: result.policyVersion,
    decision: result.effect,
    reasonCode: result.reasonCode,
    enforcement: allowed ? "ALLOWED" : "BLOCKED",
    httpStatus
  };

  // This example picks a strict policy: if mandatory audit fails to persist,
  // do not execute the data-modifying operation.
  let persisted = false;
  try {
    persisted = await audit.writeRequired(record);
  } catch (_error) {
    persisted = false;
  }
  if (!persisted) return res.sendStatus(503);

  if (!allowed || !resource) return res.sendStatus(httpStatus ?? 503);

  // Validate editable fields; DB still needs owner/tenant/version conditions
  // and appropriate transaction/outbox to prevent TOCTOU.
  const input = validateDocumentPatch(req.body);
  const updated = await documents.updateAuthorized(resource, input, principal);
  await audit.recordDomainOutcome({
    requestId, decisionId, outcome: "DOCUMENT_UPDATED",
    resourceRef: updated.id
  });
  return res.json(updated);
}
~~~

The example shows execution continuing only on `PERMIT`. However, in production the code must still be **adapted to guarantee atomicity**: if recording a PERMIT audit succeeds yet the DB update fails, emit a failure outcome event; if the DB update succeeds yet recording the outcome fails, have recovery/retry or an outbox. Never treat this snippet as an atomicity guarantee just because `await` statements are present.

In real APIs, you may return `404` for concealed objects instead of `403`. Choose status codes per contract so existence is not leaked; never put sensitive reasons in responses. For non-existent objects vs. failed lookups, distinguish genuine `NOT_FOUND` from `LOOKUP_UNAVAILABLE` and fail closed.

### 6.2. Transactional Outbox for Sensitive Actions

With databases supporting transactions, place the business change and the **outbox event** record in the **same transaction**. This reduces the gap where “data changed yet no event exists to send to audit”:

~~~text
BEGIN TRANSACTION
  - verify update conditions still hold (tenant/owner/version)
  - UPDATE document ...
  - INSERT audit_outbox(eventId, decisionId, action, outcome, ...)
COMMIT

Outbox publisher
  - deliver event to protected sink
  - retry with backoff + limit
  - mark sent; consumer dedupes by eventId
  - alert if backlog / oldest event age exceeds threshold
~~~

**Limitation:** a transactional outbox guarantees events are durably stored in the same DB transaction as the update, yet **does not by itself guarantee exactly-once delivery** to downstream systems. The publisher can deliver duplicates; consumers need idempotency. Never store tokens or sensitive document payloads in the outbox.

For **DENY** cases with no business write transaction, events must still go to a sink or durable queue matching defined durability guarantees. You cannot rely solely on an outbox created upon successful updates; otherwise all denied attempts would go unlogged.

### 6.3. Explicitly Specifying Behavior When the Audit Sink Fails

No single option fits every action:

| Action Type | Handling That Must Be Decided Clearly | Risk to Control |
| --- | --- | --- |
| Routine resource reads | May use durable buffer/queue and recovery mechanism if policy permits | Losing audits when buffer fills or process dies |
| Sensitive exports, role changes, data deletion | Consider **blocking before action** when mandatory audit cannot be guaranteed | Must not return success while losing evidence |
| Denied requests | Continue blocking; attempt writing DENY per required durability and alert on failure | Never turn logging failure into ALLOW |
| Primary audit sink unavailable | Fail over to durable queue / approved secondary sink, or deny under control | Never silently keep logs only in memory |

This decision must be approved by policy/accountable teams, backed by **runbooks** and failure testing. All options must preserve the invariant: **a logging failure is never a reason to skip permission checks or execute a DENIED action**.

## 7. Protecting Logs: Data Minimization, Integrity, and Retention

Audit logs can reveal system maps, subjects, tenants, resources, roles, policy reasons, and user behavior. This is sensitive data; logs are valuable for investigation yet become a leak source if anyone can read them.

### 7.1. Do Not Log Unnecessary Data

**Never log verbatim:**

- Bearer access tokens, refresh tokens, session cookies, API keys, passwords, OTPs, private keys, recovery codes.
- Authorization headers, request bodies containing secrets, URLs with query tokens, or signed URLs.
- Document contents, attachments, detailed personal info, or restricted data when a reason code suffices.
- Full JWT payloads or all subject/resource attributes merely for debugging convenience.
- Stack traces / SQL exceptions containing secrets into audit indices readable by many people.

**Log enough to investigate** per policy: normalized/pseudonymized identifiers, action, resource type, verified tenant ref, policy version, reason code, decision, enforcement, timestamp, and correlation. Apply data minimization tailored to system sensitivity rather than using one ultra-wide schema across all sources.

### 7.2. Integrity and Protection Against Modification/Deletion

- Apply **RBAC/ABAC to the logging system**: audit-writing services do not automatically hold delete/modify rights; staff read logs by role, tenant, and need-to-know data scope.
- Use encryption in transit/at rest, key management, and log partitioning per requirements.
- Restrict deletion; for critical audits, consider append-only systems, WORM/retention locks, or immutable storage where supported.
- Synchronize clocks and store UTC timestamps; combine time source, requestId, and eventId to reconstruct order.
- Monitor configuration changes to log pipelines, filters, retention, IAM permissions, and index policies.
- Verify integrity and tamper-evidence where required: checksums, signatures/chaining, or separately governed audit services per architecture.

**Log injection:** never write untrusted client strings into logs as free-form text capable of injecting newlines, control characters, forged records, or manipulating analysis tools. Use JSON serialization, length/type validation, escaping, and avoid placing user payloads into fields used as labels/commands/templates.

### 7.3. Retention, Privacy, and Investigative Queries

Audit retention periods must reflect business needs, risks, contracts, policies, and applicable regulations; **there is no single default retention figure for all systems**. Separate long-lived decision evidence from short-lived debug data; build controlled expiry/deletion, query authorization, log-access reporting, and privacy-compliance workflows.

In multi-tenant environments, never allow analysts or self-service tools to accidentally access another tenant's logs. Control partitioning/indices, tenant-aware queries, masking, log exports, and dashboard-creation permissions. Even “counting how many requests were DENIED” can be sensitive metadata in some contexts.

## 8. Reliability: Buffering, Backpressure, Retries, and Recovery

A system that “has logs” in development is not guaranteed to have useful audits in production if logs drop under network faults or traffic spikes. Measure **write and delivery durability** rather than merely checking that a logger method was invoked.

### 8.1. Implementation Risks

| Risk | Symptom | Mitigation |
| --- | --- | --- |
| Async logger drops events when process dies | Complete locally, missing in production after crashes | Durable queue/outbox per requirements, controlled flush |
| Queue fills and silently drops | Decisions increase while logs decrease | Backpressure, drop alerts, overload policy |
| Infinite retries | Audit pipeline stalls, memory grows | Bounded retries, backoff, dead-letter/recovery plan |
| Consumer writes duplicates | One decision appears multiple times | Stable event ID and dedupe/idempotency |
| Missing schema/version | Parsers break after deploy | Versioning, schema validation, and compatibility tests |
| Clock skew | Cannot assemble event timeline | Time sync, distinguish event time from ingest time |
| Logging only PERMIT | Blocked BOLA/IDOR leaves no trace | Test DENY, errors, and 404 concealment |
| Logging DENY without policy version | Cannot reconstruct rationale after policy changes | Log policy bundle/version or trusted hash |
| Random audit sampling | Loses trace of sensitive actions | Ensure mandatory audit sources are never sampled away |

**Audit and telemetry differ:** traces and request access logs may be sampled to save cost; **mandatory audit events** typically require complete recording within declared scope. If sampling is ever applied to any decision group, state its purpose and risk explicitly; never claim “100% of decisions are audited” when only a sample is kept.

### 8.2. Avoiding Failure Loops

If the audit sink times out and the API retries synchronously on every request, it can trigger a retry storm and worsen degradation. Use bounded queues, backoff, circuit breakers/bulkheads where appropriate, and alerts on backlog and event age; circuit breakers must only transition the **audit write path** into controlled failure handling—**never turning a DENY decision into PERMIT**.

For actions requiring strict auditing, when no sufficiently durable event storage remains available, consider **blocking the action before writing data**. If the system allows proceeding while logging is temporarily unavailable, it must be able to prove events will not be lost and define a clear recovery window.

## 9. Observability, Incident Detection, and Alerting

Decision logs support investigating **individual requests**; aggregated metrics detect incidents across **many requests**. Metrics must come from genuine events rather than inferring DENY from all HTTP 4xx (which includes validation errors) or PERMIT from all HTTP 2xx.

### 9.1. Recommended Metrics

| Metric | Useful Dimensions | Purpose |
| --- | --- | --- |
| `authz_decisions_total` | service, route template, action, effect, reason group | Detect PERMIT/DENY/ERROR fluctuations |
| `authz_evaluation_duration_ms` | service, action, policy version | Track p50/p95/p99 PDP/PIP |
| `authz_enforcement_mismatch_total` | service, action | Alert on decision vs. enforcement divergence |
| `audit_events_created_total` | event type, service | Track generated record volume |
| `audit_events_persisted_total` | service, sink | Measure audit persistence success |
| `audit_delivery_failures_total` | sink, error class | Detect broken log delivery paths |
| `audit_queue_depth` / `oldest_event_age` | service, queue | Detect backlogs and log-loss risk |
| `audit_dropped_events_total` | service, reason | Alert on policy-violating audit drops |
| `authz_deny_rate` by action | route template, tenant tier if safe | Detect ID probing, BOLA, or bad policy rollouts |
| `policy_version_distribution` | deployment, policy version | Detect instances running stale policies |

**Cardinality:** never put `subjectId`, `requestId`, `documentId`, or raw high-count `tenantId` as labels in Prometheus-style metric systems. Those belong in access-controlled logs/traces. Use only low-cardinality labels like canonical action, environment, effect, or reason group to avoid cardinality explosion and cost.

### 9.2. Risk-Based Alerts

Alert-worthy situations:

1. Audit events fail to grow while the API receives protected traffic.
2. Unpersisted or dropped event rate exceeds thresholds; backlog ages past recovery bounds.
3. A principal probes multiple out-of-scope resource IDs, multiple tenants, or repeatedly hits `OWNER_MISMATCH` / `TENANT_MISMATCH`.
4. `PERMIT` appears for a sensitive action from an old policy version after privilege revocation.
5. `DENY` is detected yet domain events/DB indicate the corresponding operation executed.
6. A new endpoint receives request traffic without decision events when audit coverage is mandatory.
7. Anomalies in querying, exporting, modifying, or deleting audit data.

Alert thresholds must rely on baselines and the real system—do not treat every DENY as an attack. User permission mistakes, policy rollouts, or dependency failures can also raise DENY rates. Investigation must correlate traces, requestIds, policy versions, and recent deployment changes.

### 9.3. Covering Non-HTTP Activity Too

Authorization auditing must consider:

- Batch updates/deletes and bulk imports/exports.
- Background jobs, schedulers, and message consumers.
- WebSockets, GraphQL resolvers, and legacy API versions.
- Download links, presigned URLs, object sharing, and delegated access.
- Role, policy, permission, and tenant membership management operations.
- Service-to-service calls and operational tasks with privileged principals.

If a background worker accesses storage/databases with a broad identity, bind audit events to the **initiating actor**, action, resource, tenant, and **executing workload identity**. Never log an unverified user subject as if it were the cloud-executing principal.

## 10. Testing Decision Logging

**Principle:** integration tests must query audit records actually persisted in the test sink/database or durable queue. A mock logger asserting `toHaveBeenCalled()` only proves a method call occurred, not that the logging pipeline persisted the event, matched the schema, or stayed secure.

### 10.1. Minimum Test Matrix

Assume two tenants A/B; Alice is editor in tenant A owning doc_A1; Bob is viewer in tenant A; Mallory belongs to tenant B; doc_B1 belongs to tenant B; doc_A3 is classified restricted. The API enforces server-side authorization.

| # | Operation / Condition | Response / Side Effect | Audit Evidence Required |
| --- | --- | --- | --- |
| 1 | Alice validly updates doc_A1 | Succeeds and DB changes accurately | `PERMIT`, policy version, successful UPDATE outcome |
| 2 | Bob tries updating doc_A1 | `403`; DB unchanged | `DENY / ROLE_NOT_ALLOWED`, enforcement BLOCKED |
| 3 | Alice edits doc_B1 in tenant B | Blocked; DB unchanged | DENY with tenant/object reason, no tenant B data leaked to client |
| 4 | Alice edits doc_A2 owned by another user | Blocked; DB unchanged | `DENY / OWNER_MISMATCH` |
| 5 | Alice lacks write scope | `403` | `DENY / SCOPE_MISSING` |
| 6 | Request missing or invalid token | `401` | Authentication failure, do not trust subject from bad token |
| 7 | doc_A3 restricted, clearance missing | Blocked | `DENY / CLASSIFICATION_TOO_HIGH` |
| 8 | Document locked | Blocked | `DENY / RESOURCE_LOCKED` |
| 9 | PIP fails to return membership | No permission granted; no write | INDETERMINATE/UNAVAILABLE, error category |
| 10 | PDP timeout | No permission granted, contract error response | Timeout reason, not disguised as role-denied |
| 11 | API returns `404` to hide object | Existence not disclosed | Internal decision distinguished from public status |
| 12 | Policy bundle version upgraded | Decision matches active version | Event records new bundle/version |
| 13 | Membership revoked after token issuance | Old permission unusable past SLA | Event reflects current permissions/cache version |
| 14 | Update allowed yet DB version conflicts | `409`, no successful UPDATE | PERMIT and FAILED/CONFLICT outcome |
| 15 | Audit sink fails during audit-required operation | Business operation not executed if audit cannot be guaranteed | Internal error log/metric, no fake success event |
| 16 | Queue consumer retries same event | Logical event count does not increase | Dedupe by eventId |
| 17 | Payload sent with token or control characters | No secret/log injection appears | Redaction, serialization, length limit |
| 18 | Search/list/export | Contains no other tenant's data | Per-batch/object decision or audit per policy |

Beyond testing event presence, assert the **absence of forbidden data**. A DENY audit line for Bob may need `resourceRef` for investigation, yet should not contain titles, document contents, raw Authorization headers, or the full request body.

### 10.2. HTTP and Audit Sink Test Example

Illustrative TypeScript example using Supertest/Vitest. `createAuthzAuditHarness` is a hypothetical project fixture creating an **isolated** app, DB, token issuer, and audit sink; it is not a built-in API:

~~~ts
import request from "supertest";
import { describe, expect, it } from "vitest";

describe("Authorization decision audit", () => {
  it("logs DENY per request and does not update document", async () => {
    const h = await createAuthzAuditHarness();
    try {
      const token = await h.tokenFor("bob", {
        scopes: ["documents:write"] // scope present, yet viewer role blocked
      });
      const before = await h.db.documents.get("doc_A1");

      const response = await h.http
        .patch("/api/tenants/tenant_A/documents/doc_A1")
        .set("Authorization", "Bearer " + token)
        .send({ title: "Unauthorized update" });

      expect(response.status).toBe(403);
      expect(await h.db.documents.get("doc_A1")).toEqual(before);

      // Wait for consumer/sink using the harness's bounded sync mechanism,
      // rather than arbitrary sleeps treating missing logs as success.
      await h.audit.flushAndWaitForRequest(response.headers["x-request-id"]);

      const events = await h.audit.findByRequestId(
        response.headers["x-request-id"]
      );
      const decision = events.find(
        (e: { eventType: string }) =>
          e.eventType === "authorization.decision"
      );
      expect(decision).toMatchObject({
        action: "documents:update",
        resourceRef: "doc_A1",
        tenantRef: "tenant_A",
        decision: "DENY",
        reasonCode: "ROLE_NOT_ALLOWED",
        enforcement: "BLOCKED"
      });
      expect(decision.policyVersion).toBeTruthy();

      const serialized = JSON.stringify(events);
      expect(serialized).not.toContain(token);
      expect(serialized).not.toContain("Unauthorized update");
      expect(serialized).not.toContain("Authorization");
    } finally {
      await h.close();
    }
  });
});
~~~

**Example limitations:** the fixture must ensure Bob holds a valid token with write scope, active membership, and an existing document. If Bob is blocked due to an invalid token or missing scope, the case does not prove the role check. The request ID header in the example must be server-generated/controlled and returned per test contract; the harness must have a finite timeout when awaiting audits. To test duplicate or lost events, add dedicated tests for retries, crashes, and full queues.

### 10.3. PERMIT Tests Must Also Check Domain Outcomes

A positive test must:

1. Alice validly updates doc_A1; server evaluates policy and permits.
2. Verify DB modifies only doc_A1; tenant B is unaffected.
3. Locate the `PERMIT` event with accurate policy version and subject/tenant/action.
4. Locate the `DocumentUpdated` domain outcome tied to the same requestId/decisionId.
5. Run a database conflict case after PERMIT: **must not** log a successful outcome.

To test fail-closed behavior, inject PIP/PDP or sink faults **in a test environment** and prove the DB/queue experiences no forbidden effects. Avoid injecting faults in production or using real customer credentials.

## 11. Final Production Checklist: “Decisions Logged”

Mark items checked **only when observable evidence and clear owners exist**, not based on claims like “logging is turned on”. The boxes below form a checklist for readiness reviews:

### 11.1. Coverage and Correctness

- [ ] A list of **actions requiring audit** exists: read, update, delete, share, export, role assignment, tenant admin, policy change; including background jobs and alternate APIs where applicable.
- [ ] Every action has a clearly defined PEP; events are generated from server-verified principal/action/resource data, not UI/client state.
- [ ] Records exist for PERMIT and DENY decisions per committed scope; NOT_APPLICABLE, INDETERMINATE, and TIMEOUT are handled/logged separately.
- [ ] Policy ID/version, reason code, tenant/resource, and requestId/decisionId are persisted sufficiently for investigation.
- [ ] Authentication failures are not confused with authorization denies, and public 404s are not treated as proof of resource non-existence.
- [ ] PEP executes only on valid PERMIT; zero business effects occur on DENY/indeterminate.
- [ ] PERMIT events link to domain outcomes; success is never logged if DB/job fails.
- [ ] System distinguishes multiple decisions within one request and deduplicates retried events.

### 11.2. Data Security and Integrity

- [ ] Raw tokens, cookies, secrets, passwords, signed URLs, or unnecessary sensitive resource content are never logged.
- [ ] Schema versioning, type/length validation, escaping, and redaction exist before persisting events.
- [ ] Audit storage and search tools enforce least-privilege read/write/delete permissions; no cross-tenant log leaks.
- [ ] Encryption, admin privilege limits, and anti-tampering/deletion controls exist per approved assurance level.
- [ ] Retention, expiry/deletion, backup/recovery, and audit-reader access tracking policies exist.

### 11.3. Operations and Testing

- [ ] Appropriate persistence/delivery mechanism exists (durable queue/outbox or equivalent), with bounded retries, dedupe, and backlog handling plan.
- [ ] Behavior when sink is unavailable is **decided by risk**; audit-mandatory actions never execute silently without evidence.
- [ ] Metrics exist for created/persisted/dropped events, backlog, latency, DENY/ERROR; alerts have been tested.
- [ ] Integration tests verify persisted events, proper PEP blocking, no unauthorized DB mutations, and no secret leaks.
- [ ] Runbooks exist for investigation, replay/recovery, sink failures, policy rollouts, and anomalous events.
- [ ] Owners for schemas, retention, incidents, and audit pipeline change approvals are assigned.

### 11.4. Acceptance Evidence Template

| Item | Required Evidence | Confirming Owner |
| --- | --- | --- |
| Coverage | Action/endpoint list, owners, and PEPs; test IDs | Application security / service owner |
| Schema | Redacted sample JSON, schema version, and validator | Platform / logging owner |
| Enforcement | DENY tests with no side effects, PERMIT tests with outcomes | Backend team |
| Tenant isolation | Cross-tenant tests and log-query authorization | Security / tenant platform |
| Reliability | Fault-injection sink unavailable, queue backlog, replay | SRE / observability |
| Integrity/retention | Log storage IAM, retention config, and access checks | Governance / security |
| Monitoring | Metric dashboards, alert tests, and runbooks | SRE / on-call owner |

If a checklist line fails, record **risk level, impact scope, mitigations, assignee, and remediation deadline**. Checkboxes without accompanying evidence are insufficient grounds for approving a production release.

## 12. Runbook When Authorization Audits Are Missing or Wrong

**Scenario:** A dashboard shows the API still receives document-update requests, yet authorization decision events drop sharply; or a `DENY` is found alongside a modified record.

1. **Determine scope:** services, environments, actions, affected tenants, time window, policy versions, and missing log types.
2. **Inspect decision path:** Did the PEP call the PDP? Were events created, persisted to outbox/queue, delivered to sink, and indexed?
3. **Assess business impact:** reconcile transactions, DB state, domain events, and cloud audits by requestId/operationId.
4. **Prioritize data protection:** if enforcement is broken or mandatory audits cannot be guaranteed, consider temporarily blocking sensitive actions per approved runbook; never disable policies to reduce errors.
5. **Recover:** fix schemas/parsers, sink configuration, or write permissions; replay events from durable sources with eventId dedupe.
6. **Verify completeness:** compare action/transaction counts against events over the impacted window, explicitly flagging unrecoverable gaps.
7. **Postmortem:** investigate root cause, object/tenant impact, improve alerts, tests, and change controls.

Never “backfill” missing audit events with PERMIT/DENY decisions guessed from HTTP status. If events must be reconstructed from other sources, label them clearly as **reconstructed evidence** with source, confidence, and limitations; never pass them off as events emitted at decision time.

## 13. Practice Exercise: Accepting Decision Logging Before Release

**Context:** A Documents API serves tenants A/B with RBAC for viewer/editor/tenant admin, ABAC for restricted/locked documents, owner permissions, and versioned policies. The API supports GET, PATCH, DELETE, and POST export. Documents live in DB/object storage; exports run via an asynchronous worker. The team is preparing for production release.

**Tasks:**

1. **Inventory:** list endpoints and actions requiring audit; map each HTTP path, background job, and export/download to its PEP, technical owner, and sensitivity level.
2. **Schema:** build a JSON schema with eventId, decisionId, requestId, verified subject, tenant/resource, action, decision, reason code, policy version, enforcement, and timestamp; identify nullable fields.
3. **Source of truth:** specify which facts come from the verified principal, which from the resource DB, and which from the PDP; never trust client-declared roles/owners/tenants in the body.
4. **PERMIT flow:** send a request for an editor updating their own document, verifying the PERMIT event and successful domain outcome share the same requestId/decisionId.
5. **DENY flow:** test viewer editing, editor editing someone else's object, accessing tenant B, and locked documents; confirm zero unauthorized DB/domain side effects.
6. **Error flow:** induce PIP timeout/PDP unavailability and check error reason auditing, safe responses, and no default ALLOW.
7. **Data minimization:** intentionally send a fake bearer token and a request body with sensitive fields; verify none appear in logs, queues, traces, error reports, or dashboards.
8. **Durability:** simulate sink down / consumer restart; measure queued events, retries, dedupe, and handling when sensitive operations cannot guarantee audit.
9. **Governance:** verify audit read/delete permissions, retention, cross-tenant access, and whether logging policy changes are themselves audited.
10. **Evidence:** prepare a single acceptance page with test run ID, policy version, dashboards, redacted audit queries or screenshots, fault-injection report, accountable owners, and remaining exceptions.

### Sample Filled Acceptance Table

| Control | Expected Outcome | Evidence |
| --- | --- | --- |
| PERMIT decision has event | PASS when querying sink finds schema-valid event | Test request ID and event ID |
| DENY by role and tenant | PASS when DB unchanged and audit present | Integration test output |
| PDP error grants no permission | PASS if rejected and error reason distinguished | Fault injection results |
| Logs contain no unnecessary tokens/PII | PASS after checking redaction end-to-end | Redaction tests, log queries |
| Queue restart loses no mandatory events | PASS per durability commitment | Recovery tests, queue metrics |
| Non-audit staff cannot read/delete | PASS via real permission tests | IAM/RBAC tests |
| Audit drop/backlog alert fires | PASS after simulated trigger | Alert event, runbook link |

**Completion criteria:** every audit-required action has reliable events; denied actions produce zero business effects; logs capture accurate decisions and policy versions; zero credential leaks; evidence shows the logging pipeline tolerates faults per commitment and accountable owners exist for alerts. Exceptions must record risk, scope, deadline, and approval—never fake PASS.

### Self-Check Questions

**1. The gateway has access logs for every HTTP request. Is that enough to mark “Decisions logged”?** No. Gateways usually do not know tenant/owner/role/ABAC and policy version; decision events and enforcement evidence from trusted sources are needed.

**2. PDP returns PERMIT, yet the DB update fails. Should “update succeeded” be logged?** No. A PERMIT event reflects granted permission; the outcome must record the actual failure or conflict.

**3. Client sends an invalid-signature token claiming sub=admin. Should admin be logged as the authenticated subject?** No. Log only an authentication failure; never elevate unverified claims into trusted identity.

**4. API intentionally returns 404 to conceal another tenant's document. Should logs record the tenant condition?** Internal logs should record a safe reason code like `TENANT_MISMATCH` per policy; responses must expose neither existence nor cross-tenant data.

**5. The audit sink fails. Should permission checks be skipped so requests run faster?** Absolutely not. Use an alternative durable persistence mechanism or deny the operation per audit durability policy; never turn a logging failure into ALLOW.

**6. Why not put resourceId, requestId, and userId as metric labels?** Extremely high cardinality increases cost and hurts stability; those identifiers belong in access-controlled logs/traces.

**7. A DENY audit exists yet data was still modified. Does the checklist pass?** No. The PEP failed to enforce properly; logs do not replace action controls—real side effects must be checked.

**8. Is a unit test verifying the logger was called sufficient?** No. Integration tests reaching a durable sink/DB are needed, testing retries, redaction, schemas, and queue/sink recovery.

## 14. Summary

The **“Decisions logged”** item is a **verifiable control** in the production checklist, not a framework logging toggle. A trustworthy authorization system must connect **authenticated principal → subject/action/resource/context → policy version → decision → enforcement → domain outcome**. Logs must be clear enough to investigate RBAC, ABAC, BOLA/IDOR, and tenant isolation, yet restricted enough to disclose neither credentials nor sensitive data.

In real deployments, pick authoritative audit points, define schemas/reason codes, handle PERMIT/DENY/ERROR semantically, protect log integrity and access controls, ensure durability/recovery, configure metrics/alerts, and run integration tests proving **both decision logging and permission enforcement**. Mark the checklist satisfied only with **operational evidence** matching the assurance level the system committed to.

### References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — events to log, data protection, and log injection.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default, server-side permission checks, and auditing.
- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — checking wrong-object access.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — Audit and Accountability (AU) and Access Control (AC) control families.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final) — log management and operations.
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/concepts/signals/logs/) — log signal model and correlation in system observability.
