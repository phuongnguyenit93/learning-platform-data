# Decision Tracking — Tracing Authorization from Evaluation to Enforcement

> **Chapter:** Authorization lifecycle  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Recording, correlating, verifying, and monitoring **authorization decisions** across the entire request lifecycle: from subject authentication, attribute collection, and policy evaluation to server-side enforcement and auditing.

Suppose an employee tries to export a financial report of tenant `t1`. The API returns `403 Forbidden`. The support team needs to answer: who was that person really, what action was requested, on which resource, which policy version evaluated it, which membership attributes were used, what was the denial reason, and was any data returned or exported before the denial?

In another request, the PDP returns `ALLOW`, yet the record gets locked right before the DB updates. If only "ALLOW" is logged, the system might falsely conclude the update succeeded. **Decision tracking** bridges the gap between **policy decision** and **actual execution outcome**.

This is not just logging `403`. A trustworthy authorization system needs sufficient data to prove permissions were enforced accurately by **subject – action – resource – context**, including RBAC roles, ABAC attributes, object-level permissions, and tenant boundaries. At the same time, that audit data itself must be protected from unauthorized access and leakage of sensitive information.

After this lesson, learners can:

- Describe key tracking milestones from **PEP – PDP – PIP – PAP** to the data layer.
- Distinguish **decision**, **enforcement result**, **HTTP response**, and **business outcome**.
- Design audit events containing `requestId`, `evaluationId`, action, resource, tenant, policy version, reason code, and execution outcome.
- Combine **structured logs, metrics, and distributed traces** without turning logs into a data leakage source.
- Handle caching, multiple evaluations, asynchronous jobs, policy changes, and permission revocation scenarios.
- Write tests that verify both the **truth of the decision** and the **truth of the operation that occurred**.

## 1. Why Must Authorization Decisions Be Tracked?

The **authorization lifecycle** does not end at the `can(user, action, resource)` call. A request may flow through these components:

1. Gateway/API receives the request.
2. Middleware authenticates the caller's identity.
3. PEP identifies the requested action and resource.
4. PIP retrieves trustworthy membership, resource, relationship, and context data.
5. PDP evaluates policies against those facts.
6. PEP enforces `ALLOW`/`DENY` and mandatory obligations.
7. Database, object storage, or business system performs the action.
8. API emits the response; the system records audit logs and telemetry.

If any step is skipped, the final outcome may not match the policy. Decision tracking helps answer two categories of questions:

**Security questions:** Which user or service requested what action, on which resource, who granted the permission, and under which policy? Were there cross-tenant attempts, privilege escalation, or access to unowned objects?

**Operational questions:** Is the PDP/PIP failing, slow, or serving stale data? Did a policy change cause an abnormal spike in DENY rates? Are decision caches extending permissions after revocation? Does the API actually block operations when the PDP denies?

### Examples That Must Be Distinguished

| PDP Decision | Enforcement at PEP/Data Layer | Actual Outcome | Conclusion |
|---|---|---|---|
| `ALLOW` | Enforced properly | 1 record updated | Authorized and executed successfully |
| `DENY` | Blocked | No changes | Denied and enforced properly |
| `ALLOW` | DB detects record was just locked | 0 records updated | Decision was valid, **not executed** |
| `DENY` | Endpoint ignores result | Still returns document contents | **Critical vulnerability**: enforcement bypass |
| Unable to evaluate | PEP blocks | No changes | Fail-closed as designed |
| `ALLOW` with field-masking obligation | PEP skips masking | Returns raw sensitive fields | **Scope violation**, even though effect is ALLOW |

**Key point:** Logging an `ALLOW` decision does not prove the user successfully read, edited, or deleted data; logging `DENY` also does not by itself prove the system prevented every side effect.

## 2. Tracking the Lifecycle from Request to Outcome

~~~mermaid
flowchart TD
    A[Client sends request] --> B[Gateway creates requestId and traceId]
    B --> C[Authentication identifies subject]
    C --> D[PEP determines action resource tenant]
    D --> E[PIP supplies trusted attributes]
    F[PAP manages policy version] --> G[PDP evaluates policy]
    E --> G
    G --> H[Decision + evaluationId + reason]
    H --> I{Final decision}
    I -- DENY or error --> J[PEP blocks and records outcome]
    I -- ALLOW --> K[PEP enforces obligations and action]
    K --> L{Operation succeeded?}
    L -- Yes --> M[Outcome APPLIED or DATA_RELEASED]
    L -- No --> N[Outcome CONFLICT or FAILED]
    J --> O[Audit events and telemetry]
    M --> O
    N --> O
~~~

The four authorization components hold distinct responsibilities:

| Component | Role | Useful Data to Trace |
|---|---|---|
| **PEP** | Policy Enforcement Point — decides whether the request may proceed | Endpoint, action, resource, observed effect, enforcement outcome |
| **PDP** | Policy Decision Point — applies policies | Evaluation ID, effect, reason code, policy version, evaluation latency |
| **PIP** | Policy Information Point — supplies facts | Attribute source, version/fetch timestamp, data errors if any |
| **PAP** | Policy Administration Point — manages policies | Policy ID/version, change history, approvals, and deployment timestamps |

These are **logical responsibilities**, not necessarily corresponding to four microservices. A small application can execute them all inside one backend; separating the event stream still helps avoid mixing "who was allowed" with "what action occurred".

### Do Not Confuse Lifecycle Milestones

- **Request received:** an action was requested, not yet confirmed as permitted.
- **Identity authenticated:** the caller is authenticated, permissions on the resource not yet determined.
- **Policy evaluated:** PDP produced a result for a specific attribute set.
- **Decision enforced:** PEP blocked or allowed onward execution per final decision.
- **Business action completed:** data or workflow actually mutated or returned output.
- **Audit committed:** audit evidence was persisted or delivered per design guarantees.

Some flows do not pass through every milestone; for example, unauthenticated requests are blocked before the PDP. This must still be represented accurately without fabricating a record claiming the PDP returned `DENY`.

## 3. Units of Tracking: Request, Evaluation, and Operation

A single HTTP request can trigger multiple evaluations:

~~~text
Request req-1001: export 3 documents
  evaluation eval-1: document.export doc-42 -> ALLOW
  evaluation eval-2: document.export doc-43 -> DENY
  evaluation eval-3: document.export doc-44 -> ALLOW
  operation op-701: export request -> BLOCKED_ALL
~~~

Therefore, distinguish:

| Identifier | Used to Correlate | Note |
|---|---|---|
| `requestId` | One API request at the system boundary | Created or verified at gateway/server; never trust arbitrary client strings |
| `traceId` | Spans across multiple services | Useful when requests cross gateway, PDP, DB, and workers |
| `evaluationId` | **One single** PDP authorization evaluation | One request may contain multiple evaluations |
| `operationId` | One business operation or execution task | May span multiple requests or retries |
| `jobId` | Asynchronous job | Links enqueue time with execution time |
| `policyVersion` | Policy version that was used | Must be specific enough to trace back to the rule set |

Using only `requestId` for every event makes it hard to distinguish per-document decisions in a batch. Using only `evaluationId` makes it hard to tie decisions to update outcomes or responses.

**Important requirement on ID sources:** `requestId`/`traceId` from external headers can be spoofed by clients. The gateway should generate or normalize identifiers, constrain length/format, and apply trust rules when accepting trace context. Never allow client-supplied IDs to spoof logs, inject control characters, or influence permissions.

## 4. Minimum Event Schema for Decisions

A structured record should help answer: *who requested what, on which object, in which tenant, under which policy, with what decision, why, and what execution step followed?*

JSON example:

~~~json
{
  "eventType": "authorization.decision",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T10:15:00Z",
  "requestId": "req-1001",
  "traceId": "2ea80d61a0fd4e7aa601fa5a242b18ca",
  "evaluationId": "eval-2001",
  "actor": {
    "type": "user",
    "id": "u17"
  },
  "tenantId": "t1",
  "action": "document.update",
  "resource": {
    "type": "document",
    "id": "doc-42"
  },
  "effect": "DENY",
  "reasonCode": "DOCUMENT_LOCKED",
  "policyId": "documents.write",
  "policyVersion": "v7",
  "attributeState": "COMPLETE",
  "evaluationDurationMs": 12
}
~~~

These fields are **contract examples**, not mandatory for every system. For products storing sensitive data, you may need to pseudonymize `actor.id` or `resource.id` in observability pipelines, using internal identifiers or appropriate encryption.

### Purpose of the Fields

| Field | Meaning | Note |
|---|---|---|
| `eventType` | Separates decision from enforcement/permission-change audits | Do not lump everything into a generic "security log" |
| `schemaVersion` | Log structure version | Supports pipelines reading multiple event versions |
| `occurredAt` | Evaluation time per server clock | Never use client-declared timestamps |
| `actor` | Authenticated subject (user/service) | Never store tokens or secrets |
| `tenantId` | Organization scope checked | Ensure alignment with real resource |
| `action` | Specific business action name | Do not substitute HTTP method for action |
| `resource.type/id` | Target object being evaluated | Never treat an ID by itself as proof of permission |
| `effect` | `ALLOW`, `DENY`, or evaluation state | Must clarify whether final decision or intermediate result |
| `reasonCode` | Machine-analyzable reason | Limit details exposed to clients |
| `policyId/version` | Evaluated policy | Useful when comparing pre/post deployment |
| `attributeState` | Complete, missing, or error attributes | Helps detect PIP failures |
| `evaluationDurationMs` | Evaluation latency | Monitors PDP/PIP overload |

A reason code should be **stable and meaningful**, such as `TENANT_MISMATCH`, `OWNER_NOT_MATCHED`, `ROLE_NOT_GRANTED`, `RESOURCE_LOCKED`, or `POLICY_UNAVAILABLE`. Never put full database error messages or data contents into reason codes.

## 5. Separating PDP Decisions from PEP Outcomes and HTTP Responses

An **authorization.decision** event only reports the policy outcome. To prove the system enforced it, link it with **authorization.enforcement** or the corresponding business event.

Example when a document is locked after the PDP permitted access:

~~~json
{
  "eventType": "authorization.enforcement",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T10:15:01Z",
  "requestId": "req-1002",
  "evaluationId": "eval-2002",
  "operationId": "op-830",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "decisionEffect": "ALLOW",
  "enforcementResult": "CONFLICT",
  "affectedRows": 0,
  "responseStatus": 409
}
~~~

Useful enforcement outcomes:

| Value | Meaning |
|---|---|
| `BLOCKED` | PEP denied the operation per policy or evaluation failure |
| `APPLIED` | Mutation succeeded per contract |
| `DATA_RELEASED` | Data was returned/downloaded within permitted scope |
| `CONFLICT` | Conditions changed, e.g., no longer updatable |
| `FAILED` | Operation failed due to infrastructure/business error, not necessarily a permission issue |
| `CANCELLED` | Job or operation was canceled |
| `UNKNOWN` | Outcome not yet confirmed; requires handling/reconciliation |

**HTTP status does not replace enforcement result.** For example, `200` might be a batch API response where some items were denied; `204` may simply mean no body; `404` is sometimes used to conceal the existence of out-of-scope objects.

Audit records must describe **what actually occurred**. If a PEP ignores `DENY` and writes data anyway, detect that anomaly rather than assuming access was blocked just because a `DENY` log exists.

## 6. Tracking Exact Subject, Action, Resource, and Tenant

An `ALLOW` decision for user `u17` to read `doc-42` cannot be applied to:

- User `u18` on the same document.
- Action `document.delete` on `doc-42`.
- Document `doc-43` of the same type with a different owner.
- A document with the same ID in another tenant.
- The same document after permissions/membership or lock state change.

When auditing a decision, capture **all dimensions**:

~~~text
(actor, action, resourceType, resourceId, tenantId,
 relevantContext, policyVersion) -> decision
~~~

Never use logs like `user=u17, role=editor, allowed=true` to infer that u17 has permission on all documents. It lacks action, resource, tenant, and context.

### Multi-Tenant Example

~~~text
u17:
  editor in t1
  viewer in t2

doc-42:
  tenant=t1, owner=u17, locked=false

doc-43:
  tenant=t2, owner=u20, locked=false
~~~

| Evaluation | Decision | What the Trace Should Reflect |
|---|---|---|
| `u17` updates `doc-42` in t1 | `ALLOW` if policy allows editors to edit own docs | Role `editor@t1` and matching owner |
| `u17` updates `doc-43` in t2 | `DENY` | Role `viewer@t2` lacks update |
| `u17` attempts to update `doc-43` via t1 route | `DENY` | Resource tenant does not match requested tenant |
| `u17` updates `doc-42` after it is locked | `DENY` | Current resource state changed |

Audits for cross-tenant attempts must avoid disclosing to the caller that a document in another tenant exists. Internal log channels may still store reason codes sufficient for investigation, with appropriate access controls.

## 7. Tracking Provenance and Freshness of PIP Attributes

The PDP often relies on facts from the **PIP (Policy Information Point)**: role, membership, owner, lock state, sharing relationships, and environment. When investigating an unexpected outcome, you need to know where those attributes came from and whether they might be stale.

Example safe metadata:

~~~json
{
  "evaluationId": "eval-2003",
  "attributeSources": [
    { "source": "membership-db", "status": "OK", "version": "m-91" },
    { "source": "document-db", "status": "OK", "version": "doc-42:v12" }
  ],
  "attributeState": "COMPLETE",
  "policyVersion": "documents.v7",
  "effect": "ALLOW"
}
~~~

You do not necessarily need to log full attribute values. For debug logs, record condition groups and reason codes rather than sensitive values like salary, health status, or contract contents.

**Points to trace:**

- **Authoritative source:** where did membership come from, and which DB owns the document?
- **Scope:** which tenant does the role belong to; which resource does the ACL point to?
- **Version/timestamp:** was it stale data from a cache or replica?
- **Schema:** are `active`, `locked`, `role` values valid?
- **Missing data:** did the PDP safely convert `NOT_APPLICABLE`/`INDETERMINATE` into DENY?

If two sources return conflicting information, the system must determine the authoritative source or fail safely, **never picking an attribute merely because it grants access**.

## 8. Tracking Policy Lifecycle: Versions, Rollouts, and Permission Changes

A decision cannot be fully explained without knowing **which policy** ran. The PAP must manage policy changes; decision tracking should link back to that history.

Example:

~~~text
09:00  Policy documents.v6 is in effect.
09:15  Administrator approves documents.v7.
09:20  Tenant t1 receives policy v7.
09:22  Request req-1010 -> evaluated with v7 -> DENY.
09:25  An old node still on v6 -> request req-1011 -> ALLOW.
~~~

If two identical requests yield different policy versions, the discrepancy may be **unsynchronized rollout**, not necessarily a bug in the user's role.

Track:

- Policy ID, version/hash, and deployment timestamp.
- Which tenant/service/node group applies which policy version.
- Who approved the change (within a protected governance channel).
- Which actions or conditions were widened/narrowed.
- ALLOW/DENY or error rates before and after rollout.
- Rollback mechanism and regression results.

For new actions, **having no granting policy must lead to DENY**, avoiding a rule like "unknown action defaults to ALLOW" while two versions run in parallel.

### Why Not Log Only the Policy Name?

A name like `documents.write` can remain unchanged across many revisions. Version or approved content digest lets you reconstruct the exact conditions used. If the system uses a dynamic policy service, record the exact policy snapshot/version actually applied by the PDP at evaluation time.

## 9. Designing Audit Events and Emitting Them at PEP in TypeScript

The TypeScript example below demonstrates two separate events: **decision** and **enforcement**. Repositories/PDP/audit sinks are illustrative interfaces; production systems must address durability, retries, and consistency per business requirements.

~~~ts
type Effect = "ALLOW" | "DENY";
type Enforcement = "BLOCKED" | "APPLIED" | "CONFLICT" | "FAILED";

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
  evaluationId: string;
};

type AuthzIdentity = {
  actorId: string;
  actorType: "user" | "service";
  tenantId: string;
  action: string;
  resourceType: string;
  resourceId: string;
  requestId: string;
  traceId: string;
};

type DecisionEvent = {
  eventType: "authorization.decision";
  schemaVersion: 1;
  occurredAt: string;
  identity: AuthzIdentity;
  evaluationId: string;
  effect: Effect;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
};

type EnforcementEvent = {
  eventType: "authorization.enforcement";
  schemaVersion: 1;
  occurredAt: string;
  identity: AuthzIdentity;
  evaluationId: string;
  decisionEffect: Effect;
  enforcementResult: Enforcement;
  affectedRows?: number;
};

interface AuditSink {
  write(event: DecisionEvent | EnforcementEvent): Promise<void>;
}

function makeDecisionEvent(
  identity: AuthzIdentity,
  decision: Decision
): DecisionEvent {
  return {
    eventType: "authorization.decision",
    schemaVersion: 1,
    occurredAt: new Date().toISOString(),
    identity,
    evaluationId: decision.evaluationId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion
  };
}

function makeEnforcementEvent(
  identity: AuthzIdentity,
  decision: Decision,
  enforcementResult: Enforcement,
  affectedRows?: number
): EnforcementEvent {
  return {
    eventType: "authorization.enforcement",
    schemaVersion: 1,
    occurredAt: new Date().toISOString(),
    identity,
    evaluationId: decision.evaluationId,
    decisionEffect: decision.effect,
    enforcementResult,
    affectedRows
  };
}
~~~

Key characteristics:

1. `identity.actorId` and `tenantId` must be bound to server-verified identity/tenant, never taken directly from arbitrary headers.
2. `action` must correspond to the business operation being protected.
3. `evaluationId` links **one decision** to how the PEP used it.
4. `reasonCode` is structured, avoiding copying exception messages containing secrets.
5. `occurredAt` is server-generated; timestamps do not replace event ordering when retries or clock skew occur.
6. Events record **actual outcomes**; never emit `APPLIED` before the DB confirms success.

### Integrating into a Data-Mutating Endpoint

~~~ts
async function updateDocumentTitle(
  request: Request,
  audit: AuditSink
) {
  const actor = request.authenticatedUser;
  if (!actor) return response(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return response(400);

  const membership = await memberships.findActive(actor.id, tenantId);
  const resource = await documents.findByIdAndTenant(documentId, tenantId);
  if (!membership || !resource) return response(404);

  const identity: AuthzIdentity = {
    actorId: actor.id,
    actorType: "user",
    tenantId,
    action: "document.updateTitle",
    resourceType: "document",
    resourceId: documentId,
    requestId: request.serverRequestId,
    traceId: request.serverTraceId
  };

  const decision = await pdp.decide({
    subject: actor,
    membership,
    action: identity.action,
    resource
  });

  // Audit logging policy is enforced by the appropriate layer.
  await audit.write(makeDecisionEvent(identity, decision));

  if (decision.effect !== "ALLOW") {
    await audit.write(
      makeEnforcementEvent(identity, decision, "BLOCKED")
    );
    return response(403);
  }

  const title = validateTitle(request.body.title);

  // Repository re-enforces owner/tenant/role/state at write time.
  const result = await documents.updateTitleWithGuard({
    actorId: actor.id,
    tenantId,
    documentId,
    title
  });

  const outcome = result.updated ? "APPLIED" : "CONFLICT";
  await audit.write(
    makeEnforcementEvent(
      identity, decision, outcome,
      result.updated ? 1 : 0
    )
  );

  return result.updated ? response(204) : response(409);
}
~~~

**Note on durability:** This code illustrates logical flow and does not yet define handling when the audit sink fails, a transaction fails, or the process crashes between updating and emitting events. Production must decide **which audits are mandatory**, buffering/outbox/retry strategies, transaction boundaries, and failure responses; never report `APPLIED` if the update failed. Even `await audit.write` does not guarantee durable auditing by itself.

Never use *fire-and-forget* asynchronous logging for events required to be persisted durably before executing sensitive actions.

## 10. Binding Decisions to DB Operations and Preventing TOCTOU

**Time-of-check to time-of-use (TOCTOU)** scenario:

~~~text
10:00:00.001  PDP: u17 has permission to edit doc-42 -> ALLOW
10:00:00.050  Approval workflow locks doc-42
10:00:00.100  API attempts to write doc-42
10:00:00.101  DB: affectedRows = 0
~~~

If audit only logged `ALLOW`, investigators would not know the DB **blocked the operation**. Tracking data should record `CONFLICT` or `BLOCKED_AT_WRITE` per contract.

A conditional PostgreSQL statement protecting the update:

~~~sql
-- $1: validated title
-- $2: parsed documentId from route
-- $3: verified tenantId
-- $4: actorId from authenticated session
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.locked = FALSE
  AND d.owner_id = $4
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $4
      AND m.role IN ('editor', 'admin')
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING d.id;
~~~

This is only one policy example. If `admin` is allowed to edit unowned documents, adjust the `ownerId` condition to match policy; never leave SQL contradicting the PDP. For workflows requiring immediate permission revocation during concurrent transactions, design additional transaction isolation, locking, or synchronization accordingly.

**Reconciliation:** for writes, the `APPLIED` event must match the DB/transaction outcome. For reads, `DATA_RELEASED` should be recorded only after the PEP has constructed and emitted the response per reasonable confirmation mechanics; distinguish "sent" from "client received/read".

## 11. Durable Auditing, Transactions, and Logging System Failures

Not every event requires the same durability guarantee:

- **Operational logs:** for debugging, may use sampling and short retention.
- **Security audit:** for tracing sensitive access, permission changes, exports, and approvals; may require high durability, integrity, and regulatory retention.
- **Business events:** prove business state changes; can be persisted with data transactions or via event sourcing/outbox.
- **Metrics:** aggregate telemetry, never replacing per-request evidence.

### When the Audit Sink Is Unavailable

If an organization mandates **"no audit, no sensitive operation"**, the PEP must block the operation or use durable local persistence before proceeding. If an audit is purely operational, buffering, retrying, or deferred sending may work; however, document the risk and event-loss behavior clearly.

Every design must distinguish:

1. **Decision evaluated.**
2. **Decision audit durably stored.**
3. **Business operation committed.**
4. **Outcome audit stored or reconcilable.**

### Transactional Outbox for Data-Mutating Operations

If the business DB and outbox table live in the **same database/transaction**, you can persist the new state and an outbox event in one transaction; a worker relays the outbox to the audit/queue system with retries.

~~~sql
BEGIN;

-- Conditional update with business/authorization guards.
UPDATE documents
SET title = $1
WHERE id = $2
  AND tenant_id = $3
  AND locked = FALSE
RETURNING id;

-- Record APPLIED event only if UPDATE actually modified 1 row
-- and policy/membership is protected by an appropriate mechanism.
-- INSERT INTO audit_outbox (...) VALUES (...);

COMMIT;
~~~

This is a **logical pattern**, not complete SQL enforcing all permissions: the comment reminds you to verify update count and protect membership/owner/policy inside the transaction or an appropriate mechanism. An outbox narrows the gap between DB commit and event delivery, but requires handling **at-least-once delivery, duplicate events, idempotency, and event ordering**.

Never treat "event in queue" as proof that the client received the response. Use accurate outcome names.

## 12. Tracking Asynchronous Requests, Batches, and Retries

An action such as `report.export` may span hours or multiple workers:

~~~text
Request req-2000:
  actor u17 requests export of report-8
  evaluation eval-request -> ALLOW creating export job
  job job-77 is scheduled

Later:
  u17's membership is revoked

Worker:
  evaluation eval-execute -> DENY per current policy
  job job-77 -> BLOCKED
~~~

**Permission to enqueue a job** and **permission to execute a job** are two potentially distinct checks. Tracking must record original actor, tenant, data scope, applied policy, evaluation timestamp, and re-verification mechanism. Never treat enqueue-time `ALLOW` as permanent permission.

### Multi-Object Batches

If a user exports three documents, define the policy:

- **All-or-nothing:** deny the entire batch if any object is unauthorized.
- **Filtered result:** export only authorized objects, without leaking metadata of blocked ones.

In both cases, auditing should reflect **per-resource decisions** or equivalent evidence sufficient to explain how the result set was formed; never log only "export=ALLOW" while omitting the object list.

### Retries and Idempotency

When a client/worker retries, a single operation can produce multiple evaluations:

~~~text
operation op-77
  attempt 1 -> eval-1 -> ALLOW -> FAILED_TIMEOUT
  attempt 2 -> eval-2 -> ALLOW -> APPLIED
~~~

Without tying attempts to the operation, observers may mistakenly think two successful executions occurred. Include `attemptId` or attempt number, a stable `operationId`, distinct `evaluationId` per policy evaluation, and idempotency controls to prevent unintended duplicate side effects.

**Never blindly emit an APPLIED event for every retry.** Execution events must reflect verified results.

## 13. Structured Logs, Metrics, and Traces Complement Each Other

| Observability Type | Questions It Answers Well | Limitations |
|---|---|---|
| **Structured audit event** | Who requested, what decision, what outcome, which policy version? | Storage cost and data access controls required |
| **Metrics** | DENY/ALLOW rates, PDP/PIP errors, latency, trends by tenant/action | Does not prove per-request details |
| **Distributed traces** | Where did time go across gateway, PIP, PDP, or DB? | Often sampled, not guaranteed to capture every request |
| **Business records** | How did the record's state change? | Does not always explain why the PDP permitted it |

Appropriate metrics:

~~~text
authorization_decisions_total{effect,action,service}
authorization_evaluation_duration_ms{action,service}
authorization_pip_errors_total{source,service}
authorization_enforcement_mismatch_total{action,service}
authorization_policy_version_info{service,version}
~~~

**Keep metric label cardinality low.** Never put `userId`, `resourceId`, `requestId`, or arbitrary error strings into metric labels, as this explodes cardinality and risks leaking data. If tenant-level analysis is needed, consider bounds/grouping per policy.

Trace spans might look like:

~~~text
http.request
  authn.validate
  authz.attributes.load
  authz.policy.evaluate
  authz.enforce
  db.update
  audit.emit
~~~

Never put access tokens, document contents, secrets, or full sensitive claims into span attributes. Traces are typically sampled and must not serve as the sole audit source when complete evidence is required.

## 14. Alerting and Detecting Abnormal Authorization Signals

Decision tracking enables detecting several risk categories:

| Signal | Suggested Risk | Investigation Step |
|---|---|---|
| Sharp rise in `DENY` rate after rollout | Faulty new policy or users probing beyond privileges | Compare `policyVersion`, action, endpoint, and context |
| Repeated `TENANT_MISMATCH` | Cross-tenant probing / client bug | Inspect actor and resource, rate limit if needed |
| Many IDs denied in short window | ID enumeration / BOLA / IDOR | Inspect ID-swapping patterns, list/search APIs |
| `ALLOW` on new action before policy granted | Wildcard/role or PEP bypassing policy | Inspect effective permissions and registry |
| `DENY` yet data still mutated | Enforcement bypass | Treat as high-priority incident |
| `ALLOW` yet masking obligation skipped | Field-level data leak | Inspect response projection and PEP |
| PIP timeouts rising | Fail-closed decisions causing outage | Fix attribute source, never fail-open |
| Cache keeps returning ALLOW after revocation | Stale permissions exceeding design | Inspect TTL/invalidation and membership source |

Alert thresholds must be calibrated against **each system's baseline**, never applying one magic number across all environments. A high `DENY` rate might be normal when an endpoint is scanned by bots or unauthenticated callers; classify and correlate by action, service, time, and context.

Monitoring is a **detection tool**, not a substitute for prevention. To prevent privilege escalation, PEPs must still block server-side, enforce deny by default, and protect exact resources/tenants.

## 15. Keeping Audits Safe: Sensitive Data, Retention, and Integrity

Audit logs can contain traces of users, tenants, sensitive documents, and security policies. If logs are read without authorization, tracking itself becomes a leakage channel.

### Data Minimization

Store only what serves investigation and defined purposes:

- **Store under control:** actor ID or pseudonym, action, resource ID/scope, decision, reasonCode, policyVersion, request/evaluation ID, and outcome.
- **Avoid storing:** access/refresh tokens, cookies, passwords, full request bodies, document contents, unnecessary personal data, SQL parameters with sensitive values.
- **If attribute basis is needed:** consider recording only condition names or designed versions/hashes rather than all attribute values.
- **Separate sensitivity tiers:** operational logs may hold only event codes and correlation IDs, while detailed audits reside in a tightly controlled store.

### Access Control and Retention

Permission to **read audits** needs its own policy; an admin of tenant A must not automatically view audits of tenant B. Consider investigator roles, separation of duties, approved access, and retention/archival/deletion per applicable policy and legal requirements.

### Preventing Unauthorized Modification/Deletion

Options include:

- Append-only storage or protection against unauthorized updates/deletions.
- Separate read and write permissions.
- Signatures, hash chains, or integrity verification with proper key management.
- Reconciliation across outbox, business data, and audit store.
- Time synchronization, unique event IDs, and deduplication.

**Never claim logs are "tamper-proof" solely because they use hashes.** Assurance depends on key management, log store protection, and reconciliation processes.

## 16. Common Mistakes in Decision Tracking

| Mistake | Consequence | Fix |
|---|---|---|
| Logging only HTTP `403` | Unknown which PDP, policy, and resource were involved | Structured audit with action, resource, reason, policy version |
| Logging only `ALLOW`/`DENY` | Unknown whether the real operation occurred | Separate enforcement outcome |
| Logging only user and role | Insufficient to prove object/tenant permissions | Record action, resource, and tenant scope |
| Logging only current policy name | Cannot reconstruct historical decisions | Record actual policy version evaluated |
| Using unchecked client ID as correlation ID | Log spoofing, dirty data, or collisions | Generate/validate IDs at trusted boundary |
| Logging entire context | Sensitive data exposure | Restricted schema, redaction/pseudonymization |
| Treating sampled traces as complete audits | Missing evidence for unsampled requests | Dedicated durable auditing as required |
| Logging `APPLIED` before commit | Audit falsely claims success | Bind outcome to actual commit state |
| Not tracking jobs and retries | Miscounted executions, missed revocations | Use operation/job/attempt IDs and re-evaluate |
| Allowing execution when audit/PDP fails | Unintended privilege opening | Define fail-closed for authorization; risk-based audit failure policy |
| Keeping logs forever readable by anyone | Increased data risk and cost | Read access control, retention, integrity controls |
| Using resource ID as metric label | High cardinality and ID leakage | Low-cardinality labels; look up details in controlled audit |

## 17. End-to-End Testing of Decision Tracking

A good test checks not only that `decide()` returns the right value, but also **tracking events and actual outcomes**.

| Scenario | Decision | Outcome to Observe |
|---|---|---|
| Editor t1 edits owned unlocked document | `ALLOW` | `APPLIED`, right document and 1 row updated |
| Editor t1 edits colleague's document | `DENY` | `BLOCKED`, DB unchanged |
| Admin t1 accesses t2 document | `DENY` | No tenant t2 data returned |
| Viewer invokes delete action | `DENY` | No committed delete event |
| Resource locked after evaluation | Initial `ALLOW` | `CONFLICT` or appropriate outcome, no unauthorized write |
| PIP missing membership | No `ALLOW` | `BLOCKED` or safe failure, attribute error trace present |
| PDP timeout | No `ALLOW` | PEP does not execute action |
| `ALLOW` with `MASK_FIELDS` | `ALLOW` with obligation | Response masked; if masking fails, do not return raw |
| Batch of 3 docs, one unauthorized | Per batch policy | Audit distinguishes per-object decisions and aggregate outcome |
| Role revoked before job executes | `DENY` on re-evaluation | Job does not export unauthorized data |
| Repeated request with idempotency key | Possibly multiple evaluations | No duplicate side effects violating contract |
| Policy v7 deployed after v6 | Per active policy | Audit records exact version per evaluation |
| Access token contains sensitive claims | Per decision | Do not log unnecessary tokens/claims |
| Actor sends forged requestId/control chars | Per decision | Clean logs, server-managed correlation ID |

### Unit Test Example for Event Structure

~~~ts
const identity: AuthzIdentity = {
  actorId: "u17",
  actorType: "user",
  tenantId: "t1",
  action: "document.updateTitle",
  resourceType: "document",
  resourceId: "doc-42",
  requestId: "req-17",
  traceId: "trace-17"
};

const decision: Decision = {
  effect: "ALLOW",
  reasonCode: "OWNER_EDITOR_UPDATE",
  policyId: "documents.write",
  policyVersion: "v7",
  evaluationId: "eval-42"
};

const event = makeDecisionEvent(identity, decision);

expect(event.eventType).toBe("authorization.decision");
expect(event.identity.action).toBe("document.updateTitle");
expect(event.identity.tenantId).toBe("t1");
expect(event.policyVersion).toBe("v7");
expect(event.evaluationId).toBe("eval-42");
~~~

This unit test checks only **schema and data linkage**. Integration tests against real endpoints are also needed to prove DB/responses obey `DENY` or `ALLOW`, audits persist per requirements, and no read/write paths bypass the PEP.

### Testing Outcome Reconciliation

An important test idea: intentionally flip `locked=false -> true` between PDP evaluation and DB write. The expected result is:

~~~text
authorization.decision:
  effect = ALLOW
  evaluationId = eval-55

authorization.enforcement:
  evaluationId = eval-55
  enforcementResult = CONFLICT
  affectedRows = 0

database:
  document remains unchanged
~~~

If the code logs `APPLIED` despite `affectedRows=0`, the tracking system is producing false evidence.

## 18. Practice Scenario: Investigating an Access Incident

Illustrative data:

~~~text
Tenant t1:
  u17 is editor
  doc-42 belongs to u17, unlocked
  doc-43 belongs to u18, unlocked

Tenant t2:
  doc-44 belongs to u20

Policy documents.v7:
  editor may edit owned documents in the tenant while unlocked
~~~

Events observed:

~~~text
10:00:00  req-A, eval-1: u17 update doc-42 t1 -> ALLOW (v7)
10:00:01  req-A, eval-1: enforcement -> APPLIED, affectedRows=1

10:01:00  req-B, eval-2: u17 update doc-43 t1 -> DENY (OWNER_NOT_MATCHED)
10:01:00  req-B, eval-2: enforcement -> BLOCKED

10:02:00  req-C, eval-3: u17 update doc-42 t1 -> ALLOW (v7)
10:02:01  resource doc-42 changes to locked=true
10:02:02  req-C, eval-3: enforcement -> CONFLICT, affectedRows=0

10:03:00  req-D, eval-4: u17 update doc-44 t2 -> DENY (TENANT_MISMATCH)
10:03:00  req-D, eval-4: enforcement -> BLOCKED
~~~

Answer:

1. Which request actually modified a document?
2. Can we conclude req-C succeeded because the PDP returned ALLOW?
3. If req-B logged `DENY` yet the DB still had `affectedRows=1`, what kind of problem is that?
4. Why store `evaluationId` separately from `requestId`?
5. If policy documents.v8 deployed at 10:02, why is the version in req-C useful?
6. For req-D, should the client receive full information about doc-44 in t2?
7. If the membership service fails and the PDP cannot evaluate, what should the PEP do?
8. If an export job was requested yesterday, what events may need to be logged when the worker executes today?
9. Why not store access tokens and full document bodies in audits?
10. If metrics report a rise in DENY after rollout, what additional data is needed before concluding an attack is underway?

**Suggested Answers:**

1. **req-A** succeeded (enforcement `APPLIED`, affectedRows=1).
2. **No.** req-C received `ALLOW` but was blocked at the DB because state changed; outcome `CONFLICT`.
3. **Enforcement bypass**, a critical authorization vulnerability requiring investigation.
4. A single request may trigger **multiple PDP evaluations** across multiple objects; `evaluationId` links the exact decision to its outcome.
5. The policy version that actually ran is evidence explaining why a result occurred, even after the active policy changes.
6. **No.** Responses must follow non-disclosure policies; internal logs must also be protected.
7. Do not grant access when required facts are missing; fail safely and log PIP/PDP status as needed.
8. Record actor, tenant, action, resource/dataset, **re-evaluation** outcome, and execution outcome.
9. Because audits are a data store accessed by people/systems; logging secrets or sensitive payloads creates a new leakage risk.
10. Compare policy version, action, service, controlled tenant/scope, PIP/PDP errors, baseline, and deployment changes; rising DENY alone does not prove an attack.

## 19. Decision Tracking Implementation Checklist

- [ ] Every enforcement point cleanly correlates request, evaluation, and operation.
- [ ] Events accurately record **subject, action, resource, tenant**, and actual policy version.
- [ ] Distinguishes **decision effect** from **enforcement result** and **business outcome**.
- [ ] Uses stable reason codes; never exposes sensitive internal details to clients.
- [ ] Can trace provenance, freshness, and PIP attribute errors when needed.
- [ ] Audits suffice to explain RBAC, ABAC, object-level permissions, and tenant scope.
- [ ] PEP guarantees DENY and PDP/PIP failures do not lead to unauthorized actions.
- [ ] Writes include guards/transactions and outcomes accurately reflect affected rows/commits.
- [ ] Batches, retries, and async jobs have correlation and prevent duplicate outcome records.
- [ ] Logs, metrics, and traces serve distinct purposes; sampled traces are never treated as complete audits.
- [ ] Audit data is minimized, redacted/encrypted where needed, access-controlled, and retained/deleted per policy.
- [ ] Mechanisms exist to detect or reconcile decision–enforcement mismatches, especially `DENY` with data mutation.
- [ ] Tested success, denial, cross-tenant, policy failure, state changes, caching, and bypass paths.
- [ ] Able to compare pre/post rollout decisions and investigate permissions remaining active after revocation.

**Key takeaway:** **Decision tracking means tracking both "why it was allowed/denied" and "what actually happened".** A trustworthy authorization system links subject, action, resource, tenant, attributes, policy version, decision, and enforcement outcome across the entire request lifecycle, while safeguarding that audit data itself.
