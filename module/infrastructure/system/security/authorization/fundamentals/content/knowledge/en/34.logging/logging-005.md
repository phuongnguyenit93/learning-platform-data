# Log action: logging actions in authorization systems

In an authorization system, returning HTTP `200`, `403`, or `404` is not enough to answer critical operational questions: **who requested which operation, on which resource, in which tenant, based on which authorization decision, and did the operation actually succeed?** *Log action* is the practice of recording structured events at key milestones in an action's lifecycle to support auditing, anomaly detection, incident investigation, and business reconciliation.

This lesson belongs to the **Logging** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It applies concepts of **subject – action – resource – context**, distinguishing authentication from authorization, RBAC/ABAC models, object-level and tenant authorization, server-side enforcement, policies, auditing, and testing for unauthorized access.

Running example: an employee calls an API to rename a document. The system must authenticate the identity, verify the document belongs to the employee's tenant, decide whether the user holds `document:rename`, perform the update, and record the outcome. Action logs allow reconstructing that event sequence; logging itself **never replaces the authorization check**.

## 1. What is an "Action" and when should it be logged?

In authorization, an *action* describes the operation a subject wants to perform on a resource, for example:

| Action | Resource | Example authorization condition | Logging significance |
| --- | --- | --- | --- |
| `document:read` | Document | Same tenant and view permission | May log for sensitive documents; consider volume |
| `document:rename` | Document | Owner or role with edit permission | Log who changed it, which object, and outcome |
| `document:delete` | Document | Delete permission per policy and document state | Log clearly whether it succeeded or was denied |
| `user:assign-role` | Role assignment | Authorized administrator within tenant | Sensitive security event; warrants durable audit |
| `report:export` | Report / dataset | Sufficient export permission, valid tenant and data scope | Log export request, completion status, and job ID |
| `policy:update` | Policy | Authorized policy administration and approval | Log before/after versions and change trail |

Name actions consistently by convention, such as `resource:verb`. Distinguish `document:read` from `document:export` because they carry different risk levels. Do not directly use endpoint paths or UI button labels as action names when a single endpoint can perform multiple business operations.

An action event can reflect a **request**, a **permission decision**, or an **execution outcome**. These occur at different times. Never infer "document was deleted" merely because a user sent a delete request.

## 2. Distinguishing request logs, authorization logs, and action logs

| Log type | Question answered | Example |
| --- | --- | --- |
| HTTP access/request log | Which request arrived, what HTTP status was returned, how long did it take? | `POST /api/documents/42/rename → 200` |
| Authentication log | How was the session or credential authenticated? | `login.succeeded`, `token.rejected` |
| Authorization decision log | Did policy return `allow` or `deny` for a `subject/action/resource/context` tuple? | `document:rename` denied by `POLICY_NOT_SATISFIED` |
| Action/audit log | Which business action was requested, denied, or completed? | `document.rename.completed` for `doc-42` |
| Application/error log | Where did the system fail internally? | `DATABASE_TIMEOUT` while saving changes |

These logs **link together** via `requestId`, `traceId`, `operationId`, or `correlationId`, rather than being merged into a single hard-to-parse text line.

Example: an API returns `202 Accepted` when creating a report export job. The access log records HTTP 202, the authorization log records `allow`, and the action log records `export.requested`. Only when the worker finishes generating the file should `export.completed` be emitted. If the worker fails, emit `export.failed`; never log completion immediately upon returning HTTP 202.

## 3. States to distinguish

A typical lifecycle includes:

```mermaid
flowchart TD
    A[Receive request] --> B[Authenticate subject]
    B -->|Failed| C[Authentication event]
    B -->|Succeeded| D[Resolve resource in tenant]
    D -->|Not visible in scope| E[Return not found]
    D -->|Ready to check| F{Evaluate policy}
    F -->|Deny| G[authorization.decision: deny]
    G --> H[action.denied]
    F -->|Allow| I[authorization.decision: allow]
    I --> J[Execute business logic]
    J -->|Succeeded and committed| K[action.completed]
    J -->|Failed| L[action.failed]
    K --> M[Response or job completion]
    H --> N[Denial response]
    L --> O[Error response or retry]
```

Status values can be standardized as:

- `requested`: operation received or queued; neither permission nor execution is guaranteed yet.
- `denied`: authorization check returned deny; action blocked before producing side effects.
- `succeeded`: operation completed at the defined business boundary, such as transaction commit.
- `failed`: execution did not complete; store a classified error code without sensitive details.
- `cancelled`: task cancelled per workflow, if supported by the system.

For synchronous APIs, `action.denied` and `action.completed` may suffice for important operations. For long-running or asynchronous workflows, also use `action.requested`, `action.failed`, and `action.cancelled` to track progress. Never emit two "completed" records simply because a request or message was reprocessed.

**An `allow` decision does not guarantee operation success.** A transaction can roll back, a resource version can change, or a worker can fail after passing authorization. Logs must accurately reflect the stage at which the event was recorded.

## 4. Structure of an action event

An audit event can use JSON with specific fields:

```json
{
  "schemaVersion": 1,
  "eventId": "0b7c9db4-c9bc-4aec-9541-a4d2a744b38b",
  "eventType": "action.completed",
  "occurredAt": "2026-11-28T11:03:25.671Z",
  "requestId": "req-d9fc",
  "operationId": "rename-235",
  "actor": {
    "type": "user",
    "id": "user-42",
    "tenantId": "tenant-A"
  },
  "action": "document:rename",
  "resource": {
    "type": "document",
    "id": "doc-42",
    "tenantId": "tenant-A"
  },
  "authorization": {
    "decision": "allow",
    "policyVersion": "policy-v12"
  },
  "outcome": "succeeded",
  "source": "document-service"
}
```

Field meanings and design rules:

| Field | Purpose | Notes |
| --- | --- | --- |
| `schemaVersion`, `eventType` | Enable controlled schema evolution and classification | Do not rename fields arbitrarily across services |
| `eventId` | Uniquely identify a single event | Useful for deduplicating at-least-once log delivery |
| `occurredAt` | Timestamp when the event occurred | Use UTC; add ingestion timestamp if needed |
| `requestId`, `operationId` | Correlate requests, workers, and business operations | Generated/controlled server-side; do not blindly trust client headers |
| `actor` | Actual requesting or executing subject | Distinguish service accounts, users, delegation, or impersonation where applicable |
| `action` | Business operation with a stable name | Use codes from a unified action catalog |
| `resource` | Type, ID, and tenant of the target object | Log only identifiers needed for investigation; protect log access |
| `authorization` | Related decision and policy version | May include internal `reasonCode` for denials |
| `outcome` | Succeeded, failed, denied, etc. | Must reflect real result, especially after commit |
| `source` | Service emitting the event | Helpful in multi-service systems |

In practice you may add `traceId`, `jobId`, `idempotencyKey`, `resourceVersion`, `errorCode`, and `policyId` as needed; avoid adding fields without a clear audit purpose. Client-supplied values must be validated for format, length, and special characters before logging.

**Data never to log verbatim:** access tokens, refresh tokens, cookies, passwords, API keys, document contents, export payloads, payment details, unnecessary personal data, policy expressions containing secrets, and stack traces in broadly accessible audit stores. Log `role` or ABAC attributes only when genuinely needed, access-controlled, and aligned with retention policy.

## 5. Designing logs around authorization principles

### 5.1. Check permissions on the server before side effects

A client may send `action=document:delete` or claim `role=admin`. Logs must not treat those as verified facts. The server must extract the actor from a verified session/token, load resource data from a trusted source, evaluate policy, and emit events from real results.

For example, `user-42` has role `viewer`. Policy requires role `editor` or document ownership to rename. When `decide(...)` returns `deny`, the service logs `action.denied` with an internal reason code and returns `403`. No data is modified after denial.

### 5.2. Tenant boundaries

Every data source and audit record must bind accurately to the verified subject's and object's tenants. When reading a resource, queries should constrain `id` together with `tenantId`. If `doc-900` belongs to tenant B while the user belongs to tenant A, returning `404` avoids disclosing resource existence. Internal security logs may record access attempts against the requested ID as necessary, while the API must never return tenant B data.

If a system supports cross-tenant administration, record **both the actor's tenant and the resource's tenant** when they differ, along with verified cross-tenant delegation details. Never take a tenant from the request body as proof of authorization.

### 5.3. Objects and dynamic context

In ABAC, decisions may depend on ownership, classification, time, network location, document state, or delegated scope. Logs should include the relevant policy version and reason code. When these attributes can change between permission checking and the write operation, the service must re-verify on consistent data or use locking/version checks to prevent *time-of-check/time-of-use* (TOCTOU) flaws.

### 5.4. When dependencies or audit mechanisms fail

If policy cannot be evaluated due to a timeout, never default to `allow`. Log a separate authorization error event, and never emit `action.completed`.

Log durability guarantees depend on event type. Diagnostic logs may be queued with bounded loss permitted under operational policy; for highly sensitive events like granting admin roles, changing policies, or exporting data, systems typically require durable auditing per business requirements. If policy mandates auditing and the audit cannot be persisted, halt the operation or use a transactional mechanism guaranteeing a trail rather than silently dropping it.

## 6. TypeScript example: logging a document rename action

The example below demonstrates separating **authorization decision**, **action denied**, and **action completed**. Ports represent interfaces to repositories, the policy engine, and the production audit system; `renameWithAuditOutbox` must be implemented as a single transaction writing both the business update and the outbox record.

```ts
import { randomUUID } from "node:crypto";

type Subject = {
  id: string;
  tenantId: string;
  roles: string[];
};

type RequestContext = {
  // Set by the server after authentication.
  subject: Subject;
  requestId: string;
  operationId: string;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  version: number;
};

type Decision = {
  allow: boolean;
  reasonCode: string;
  policyVersion: string;
};

type ActionOutcome = "denied" | "succeeded";

type ActionEvent = {
  schemaVersion: 1;
  eventId: string;
  occurredAt: string;
  requestId: string;
  operationId: string;
  actorId: string;
  actorTenantId: string;
  resourceType: "document";
  resourceId: string;
  resourceTenantId: string;
  action: "document:rename";
  eventType: "action.denied" | "action.completed";
  outcome: ActionOutcome;
  decision: "allow" | "deny";
  policyVersion: string;
  reasonCode?: string;
};

type Ports = {
  // Enforces WHERE id = ? AND tenant_id = ? in the DB.
  findWithinTenant(id: string, tenantId: string): Promise<Document | null>;

  decide(input: {
    subject: Subject;
    action: "document:rename";
    resource: Document;
    context: { requestId: string };
  }): Promise<Decision>;

  // Durably records denial events; audit write failure stops the operation.
  recordDenied(event: ActionEvent): Promise<void>;

  // Inside one DB transaction:
  // 1) re-verify tenant, version, and active authorization attributes;
  // 2) rename document;
  // 3) insert outbox event;
  // 4) commit all three or roll back all three.
  renameWithAuditOutbox(args: {
    documentId: string;
    tenantId: string;
    expectedVersion: number;
    newTitle: string;
    event: ActionEvent;
  }): Promise<void>;
};

class NotFoundError extends Error {}
class ForbiddenError extends Error {}

function makeEvent(
  ctx: RequestContext,
  document: Document,
  decision: Decision,
  eventType: ActionEvent["eventType"]
): ActionEvent {
  const denied = eventType === "action.denied";
  return {
    schemaVersion: 1,
    eventId: randomUUID(),
    occurredAt: new Date().toISOString(),
    requestId: ctx.requestId,
    operationId: ctx.operationId,
    actorId: ctx.subject.id,
    actorTenantId: ctx.subject.tenantId,
    resourceType: "document",
    resourceId: document.id,
    resourceTenantId: document.tenantId,
    action: "document:rename",
    eventType,
    outcome: denied ? "denied" : "succeeded",
    decision: denied ? "deny" : "allow",
    policyVersion: decision.policyVersion,
    ...(denied ? { reasonCode: decision.reasonCode } : {})
  };
}

export async function renameDocument(
  ctx: RequestContext,
  documentId: string,
  newTitle: string,
  ports: Ports
): Promise<void> {
  const document = await ports.findWithinTenant(
    documentId,
    ctx.subject.tenantId
  );

  // Same response for nonexistent ID or outside active tenant.
  if (!document) throw new NotFoundError();

  const decision = await ports.decide({
    subject: ctx.subject,
    action: "document:rename",
    resource: document,
    context: { requestId: ctx.requestId }
  });

  if (!decision.allow) {
    await ports.recordDenied(
      makeEvent(ctx, document, decision, "action.denied")
    );
    throw new ForbiddenError();
  }

  // Completed event commits atomically with the data change.
  // Outbox worker publishes after commit, using eventId to prevent duplicates.
  await ports.renameWithAuditOutbox({
    documentId: document.id,
    tenantId: ctx.subject.tenantId,
    expectedVersion: document.version,
    newTitle,
    event: makeEvent(ctx, document, decision, "action.completed")
  });
}
```

Notice how the code deliberately **does not** call `console.log("rename success")` right after the DB update: if the process crashes between commit and emitting the log, the event is lost. The **transactional outbox** pattern inserts the success event into an outbox table in the same transaction as the rename. A publisher reads committed records and delivers them to the audit store; consumers must deduplicate by `eventId` because the publisher may retry.

Two mandatory implementation details:

1. `renameWithAuditOutbox` must re-check critical constraints at write time, especially tenant, object version, and mutable ABAC attributes. If conditions no longer hold, roll back the transaction; never commit `action.completed`.
2. `recordDenied` logs a separate event because the denied branch has no rename transaction. In systems mandating auditing, audit write failures must halt the operation and return a normalized operational error. For rollbacks or business failures after authorization, emit a separate `action.failed` based on deterministic outcomes, avoiding logging "failed" solely on a client timeout when the transaction may have committed.

This example is streamlined to emphasize log flow. Production systems also need title validation, version conflict handling, payload size limits, retention config, public error codes, audit read access controls, and retry handling.

## 7. Examples of denied and succeeded action logs

Suppose `user-42` has role `viewer` in tenant A alongside `doc-42`, but lacks rename permission. The enforcement point records:

```json
{
  "schemaVersion": 1,
  "eventType": "action.denied",
  "eventId": "2ad7bb64-c742-479d-a83c-50aba8f0db18",
  "requestId": "req-101",
  "actorId": "user-42",
  "actorTenantId": "tenant-A",
  "action": "document:rename",
  "resourceType": "document",
  "resourceId": "doc-42",
  "decision": "deny",
  "reasonCode": "POLICY_NOT_SATISFIED",
  "policyVersion": "policy-v12",
  "outcome": "denied"
}
```

The client only needs `403 Forbidden` with a public code like `ACCESS_DENIED`. `reasonCode` and policy version support internal investigation; omit them from responses if they expose policy structure.

If `user-88` is an editor and the operation commits successfully, the event has `eventType=action.completed`, `decision=allow`, and `outcome=succeeded`. Record the object ID and commit timestamp; if before/after changes are required, log only allowlisted and appropriately masked fields, or store a reference to a protected history record.

## 8. Action logs across multi-service systems and async jobs

A single call may traverse an API gateway, document service, policy engine, database, and worker:

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Policy as Policy Engine
    participant DB as Database + Outbox
    participant Worker as Outbox Publisher
    participant Audit as Audit Store
    Client->>API: renameDocument(doc-42)
    API->>Policy: decide(subject, action, resource, context)
    Policy-->>API: allow + policyVersion
    API->>DB: transaction: update + action.completed outbox
    DB-->>API: commit
    API-->>Client: success
    Worker->>DB: read committed outbox
    DB-->>Worker: eventId + audit payload
    Worker->>Audit: deliver event (retry as needed)
    Audit-->>Worker: acknowledged
```

When multiple services handle the same operation, share a common **`operationId`** to correlate events, while each service asserts only the portion of work it actually performed. A service cannot claim an entire workflow succeeded if downstream steps are still running. When reprocessing messages, use a stable `eventId` and idempotency key to prevent duplicate audits or repeated side effects.

Clocks across systems can skew; store both `occurredAt` and audit ingestion time when ordering matters, rather than assuming earlier arrival means earlier occurrence. For long-running tasks, emit `requested`, `completed`, `failed`, and `cancelled` according to the actual lifecycle.

In every data-owning service, re-verify permissions on protected resources even when the gateway has already authenticated the caller. Actor and tenant fields passed between services must travel within trustworthy identity/delegation mechanisms rather than trusting headers spoofable from the internet.

## 9. Protecting action logs

Logs hold high investigative value but also contain user activity trails and sensitive resources. Protect logs using these principles:

- **Data minimization:** retain only fields needed for auditing; never put raw document contents, form data, tokens, cookies, passwords, or export payloads into events.
- **Log access control:** tenant A users must never view tenant B audits; audit read, export, and delete permissions require separate server-side checks. Audit access to and exports of critical logs too.
- **Integrity and tamper resistance:** restrict who can edit/delete audits; use append-only storage, separate write access from application admin privileges, and use tamper-detection mechanisms when risk requires.
- **Transport/storage security:** encrypt in transit and at rest, manage keys, and set retention per data policy and legal obligations.
- **Prevent log injection:** bound length, strip/escape control characters, and validate formats of client inputs. Use structured logging to prevent attackers from injecting fake lines like `[ADMIN] action.completed`.
- **Error and backpressure control:** bound queues, use retries, dead-letter handling, and alerts when audit publishers lag or fail; never silently drop mandatory events.
- **Cost control:** durable audits are not always needed for every public read; prioritize state-changing actions, permission changes, sensitive data access, and specific compliance requirements.

Metrics can track `action.denied` counts by action type and service, failure rates, outbox publish latency, and audit write latency. Avoid placing `userId`, `requestId`, or `resourceId` into high-cardinality metric labels; keep those inside access-controlled event logs.

## 10. Common logging mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Logging "completed" immediately after `allow` | Log claims success even if transaction rolls back | Emit completion only after real commit, ideally via outbox |
| Logging only in HTTP middleware | Misses business outcomes, workers, and message consumers | Log at both authorization decision and business execution points |
| Using client-supplied `tenantId` | Misattributes tenant, corrupts audit | Use verified tenant and real resource tenant |
| Logging raw request bodies or tokens | Leaks sensitive data via logging systems | Schema allowlist and data filtering |
| Using logs instead of authorization checks | Unauthorized edits/exports still occur | Policy enforcement must precede side effects |
| Ignoring policy engine errors and continuing | Grants access without a valid decision | Fail closed; never emit success events |
| Emitting a fresh event on every retry | Inflates audit counts, complicates reconciliation | Use `eventId`/idempotency key and idempotent consumers |
| Logging only `Permission denied` strings | Cannot trace actor, resource, or policy | Store structured schema and correlation IDs |
| Exposing internal policy reasons to clients | Leaks permission structure or resource metadata | Return generic public codes; keep details in internal audits |
| Allowing audits to be edited/deleted like normal data | Hinders investigations of admin and access behavior | Protect write/delete permissions and enforce integrity |

## 11. Testing action logging flows

Tests must verify **whether the action actually had or did not have side effects**, in addition to checking event content:

| Test case | Expectation |
| --- | --- |
| Unauthenticated subject | Request blocked; no `action.completed`; appropriate auth-failure event emitted |
| Role lacks permission | Emits `action.denied` with `decision=deny`; data unchanged |
| ABAC denies due to owner/classification | Event includes accurate action, resource, policyVersion, and internal reasonCode; data unchanged |
| Cross-tenant resource access | Returns non-disclosing error (usually `404`); no success event emitted |
| Same tenant and sufficient permission | Data commits and exactly one logical completion event exists |
| Database rollback | Failed transaction emits no `action.completed` |
| Attribute changes between check and commit | Re-checked or version conflict detected; no false success logged |
| Policy engine timeout | Does not allow by default; does not execute action; logs appropriate security/ops error |
| Outbox publisher redelivers event | Audit store deduplicates by `eventId`; does not record two completions |
| Export job returns HTTP 202 then fails | `requested` and `failed` exist; no fake `completed` |
| Client sends token, newlines, or malicious payload | Logs contain no secret, no forged lines, and valid schema |
| Cross-tenant actor tries to read audits | Denied per audit API permissions |
| Mandatory audit store unavailable | Sensitive action halted or durably held per policy |

Tests should use the same `operationId` to correlate `allow/deny` decisions, transactions, and action events. For outboxes, verify directly that the event record commits alongside the data change, then separately test publishing, retries, and deduplication. Do not merely assert that `logger.info` was called.

## 12. Practice exercise

Suppose `POST /api/roles/assign` lets an administrator assign a role to a member within a tenant. Design events for when the operation is permitted and commits, when the actor lacks permission, and when the data change fails.

For each event, specify: `actorId`; actor's and target's tenants; `action=user:assign-role`; target object; `eventType`; `outcome`; `policyVersion`; `operationId`; and the exact point at which the outcome can be asserted. Avoid logging raw access tokens or full member profiles. Then test that the denied path cannot change roles and a failed commit never emits `action.completed`.

A correct solution demonstrates that **logs of requests, permission decisions, and execution outcomes are distinct events**. When combined with server-side authorization, tenant isolation, structured auditing, and event durability controls, action logs become reliable evidence for auditing and detecting access vulnerabilities.
