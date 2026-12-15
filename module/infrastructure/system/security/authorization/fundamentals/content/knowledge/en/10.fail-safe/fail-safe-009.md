# Maintaining Consistent State

## Learning Objectives

After this lesson, you can:

1. Explain what **maintaining consistent state** means in **fail-safe authorization**: denied, failed, or replayed operations must never leave data in an out-of-policy state.
2. Identify **invariants** across tenant, subject, action, resource, and business workflows; distinguish a **`PERMIT` decision** from an **actually succeeded transaction**.
3. Recognize **TOCTOU (time-of-check to time-of-use)** bugs when permissions, owners, states, or object versions change between checking and writing.
4. Design **transactions, conditional updates, optimistic locking, idempotency, and transactional outboxes**, understanding each mechanism's limits across multiple services.
5. Structure **PEP/PDP, RBAC/ABAC, object-level and tenant permissions** so unauthorized writes never happen; audit and test concurrency, retries, crashes, and background jobs.

## 1. What Does "Maintaining Consistent State" Mean?

**Fail-safe** in authorization does not mean only "deny the request when the PDP fails." It also requires the system **to leave no dangerous or contradictory mutations** if an execution step fails, permissions are revoked, or a request is replayed.

A protected operation has two distinct phases:

- **Authorization evaluation:** Given the current subject, action, resource, and context, does policy permit or deny?
- **Execution (state transition):** Once permitted, can the operation move data from the prior state to the next state validly and durably?

For example, Lan has `invoice:approve` permission on invoice `I17` in tenant A. If the PDP returns `PERMIT` at time T1, yet before the database write the invoice is frozen or Lan's role is revoked, the stale `PERMIT` **is not automatically sufficient** to execute at T2.

One way to state the goal:

```text
No valid PERMIT decision -> Do not execute the protected operation.

PERMIT exists, but preconditions changed -> Do not commit an out-of-policy state.

Commit succeeds -> Resource and dependent records
                  must reflect a valid business outcome.

Retry or crash -> Produce no unauthorized or unintended duplicate effects.
```

**Consistency does not mean every distributed system is always instantaneously synchronous.** Inside a single database, we can demand strong atomicity across related records. Across databases, message brokers, emails, and external services, asynchronous protocols, idempotency, reconciliation, and well-defined intermediate states are required.

## 2. Define Invariants Before Writing Code

An **invariant** is a property that must hold in every accepted state of the system, even after failures, retries, or two competing requests.

Multi-tenant invoicing application example:

| Invariant | Meaning |
| --- | --- |
| **Tenant boundary** | Never approve a tenant B invoice using permissions valid only in tenant A |
| **True identity** | `approvedBy` must come from the authenticated actor, never from client request bodies |
| **Valid state** | Only `pending`, non-`frozen` invoices may transition to `approved` |
| **Separation of duties** | An invoice's creator cannot self-approve if policy forbids it |
| **Limits and roles** | Actor must hold an active `approver` membership in the exact tenant with sufficient limit |
| **Resource version** | Never silently overwrite a newer state modified by another request |
| **Single effect** | The same approval request never produces duplicate notifications or payment orders |
| **Reconcilable trail** | Allow decision, committed transaction, and published events are traceable |

Write the state transition condition like this:

```text
approve(actor, invoice, tenant, context) succeeds only when:
    actor is authenticated and active
AND actor holds valid invoice:approve permission in tenant
AND invoice.tenantId == tenant
AND invoice.status == pending
AND invoice.frozen == false
AND invoice.createdBy != actor.id
AND invoice.amount <= actor.approvalLimit
AND mandatory context conditions remain valid
AND no version conflict occurs at commit time
```

If any condition fails, **do not transition to `approved`**. A nice error message does not fix database integrity; integrity must be defended right at the write path.

## 3. Never Confuse PERMIT with COMMITTED

The PEP (Policy Enforcement Point) intercepts requests and enforces policy outcomes. The PDP (Policy Decision Point) computes decisions from policies and trusted facts. The PIP supplies memberships, roles, ACLs, and resource states; the PAP administers policies and versions.

| Outcome | Means | Does NOT mean |
| --- | --- | --- |
| `PERMIT` from PDP | Policy allowed based on facts supplied at evaluation time | Database already updated successfully or permission stays valid forever |
| `DENY` | Policy determined execution is forbidden | Existing data must be deleted or a new state created |
| `NOT_APPLICABLE` | Rule/policy issues no decision for this request | Allowed by default if no other rules exist |
| `INDETERMINATE` | Cannot evaluate reliably due to missing attributes/error | Safe to try writing to "recover service" |
| Commit succeeded | Database confirmed mutation under transaction constraints | Emails were sent, events processed, or all replicas updated |

**Rule at the PEP:** Only a **final `PERMIT` decision** may start the protected execution branch, and that branch must keep defending required invariants. On `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, or timeout, the PEP must **fail closed**. If a write already happened before requesting permission, returning `403` at the end cannot fix the aftermath.

Reference flow:

```mermaid
flowchart TD
    A[Client requests approve] --> B[PEP authenticates actor and loads facts]
    B --> C[PDP evaluates policy]
    C --> D{Final decision PERMIT?}
    D -->|No| E[Do not execute action; audit denial]
    D -->|Yes| F[Start transaction and guard facts]
    F --> G{Role, tenant, state, version still valid?}
    G -->|No| H[Roll back or skip write; report conflict/deny]
    G -->|Yes| I[Conditional update + write audit/outbox in transaction]
    I --> J{Commit succeeded?}
    J -->|No| H
    J -->|Yes| K[Return success; emit event via outbox]
```

PEP/PDP may live in-process or as separate services. The rule stays unchanged: **enforcement points must exist on every business entry path** (HTTP, GraphQL, gRPC, workers, import/export), and client-supplied `role`, `ownerId`, or `tenantId` must never be trusted.

## 4. Define Clear State Transitions

Safe updates are typically modeled as a **state machine**. Invoice example:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> pending: submit (permitted)
    pending --> approved: approve (permitted and conditions met)
    pending --> rejected: reject (permitted)
    approved --> [*]
    rejected --> [*]
```

In this illustrative workflow, there is no direct transition `draft → approved` or `approved → pending`. Holding `invoice:approve` permission does not permit creating a forbidden state transition.

| Current state | Action | Target state | Minimum preconditions |
| --- | --- | --- | --- |
| `draft` | `invoice:submit` | `pending` | Authorized submitter, valid contents |
| `pending` | `invoice:approve` | `approved` | Valid approver, tenant, limit, unfrozen, no self-approval |
| `pending` | `invoice:reject` | `rejected` | Reject permission, right tenant |
| `approved` | `invoice:approve` | No transition | Never approve twice |
| `draft` | `invoice:approve` | No transition | Must submit first |
| `pending` and frozen | `invoice:approve` | No transition | Protective lock forbids approval |

**Cross-column invariant:** `approvedBy`, `approvedAt`, and `status=approved` must reflect **a single commit**. Never update `approvedBy` first and then fail changing `status`, leaving the invoice still pending yet already having an approver.

## 5. TOCTOU: Permission Valid at Check Time Can Be Invalid at Write Time

Consider two concurrent flows:

```mermaid
sequenceDiagram
    actor A as Lan / approve
    participant S as API + PDP
    participant DB as Database
    actor B as Admin / revoke
    A->>S: Approve I17
    S->>DB: Read role + invoice pending
    DB-->>S: Lan is approver, I17 pending
    S-->>A: Internal: PERMIT at T1
    B->>DB: Revoke Lan's approver role
    DB-->>B: Revoke committed at T2
    S->>DB: UPDATE I17 approved at T3
    Note over S,DB: Dangerous if write does not re-check permissions
```

Another variant: at T1 the invoice is `pending`, a second request transitions it to `rejected` at T2, and the first still writes `approved` at T3. This is a **lost update / stale decision**.

Several protections apply, depending on data model and requirements:

1. **Transactions + locking related rows:** Keep invoice state and **in-database permission data** unchanged improperly during the state transition. Administrative revocations must follow the same locking protocol.
2. **Optimistic concurrency control:** Check `version`/`updatedAt` in `UPDATE WHERE` and accept only if it matches the evaluated version; verify `affectedRows === 1`.
3. **Conditional updates:** Include `tenantId`, `status=pending`, and `frozen=false` in the write predicate. Even if a request holds a stale `pending` copy, the database writes nothing if current conditions changed.
4. **Authorization epoch/version:** When permissions live outside the resource database, use grant versions and verifiable revalidation at commit. Reading a cache or pre-checking before a transaction **does not guarantee** immediate revocation.
5. **Design effective timing:** Decide whether decisions must hold at request intake, job start, or **commit time**. High-risk workflows usually require sufficiently fresh checks at execution.

**Never claim generically that "using a transaction eliminates TOCTOU."** A transaction protects only the records and constraints it actually locks/checks inside participating systems. Roles in an external IdP, stale tokens, or off-transaction caches can still leave gaps.

## 6. TypeScript Pattern: PDP and Guarded Transaction

The following example uses a simple policy for `invoice:approve`. This is **illustrative contract-defining code**, independent of any specific framework or ORM. Actor and membership facts must come strictly from authoritative server sources.

### 6.1. Pure Decision from Facts

```ts
type InvoiceStatus = "draft" | "pending" | "approved" | "rejected";
type Effect = "PERMIT" | "DENY";

type Actor = {
  id: string;
  active: boolean;
};

type Membership = {
  actorId: string;
  tenantId: string;
  active: boolean;
  role: "viewer" | "approver" | "admin";
  approvalLimitMinor: number;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: InvoiceStatus;
  frozen: boolean;
  amountMinor: number;
  version: number;
};

type ApprovalFacts = {
  actor: Actor | null;
  membership: Membership | null;
  tenantId: string;
  invoice: Invoice;
  action: "invoice:approve";
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "invoice-approve-v1";

function decide(
  effect: Effect, reason: string
): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}

function authorizeApproval(facts: ApprovalFacts): Decision {
  const { actor, membership, invoice, tenantId, action } = facts;
  if (action !== "invoice:approve") {
    return decide("DENY", "UNKNOWN_ACTION");
  }
  if (!actor || actor.active !== true ||
      typeof actor.id !== "string" ||
      actor.id.length === 0) {
    return decide("DENY", "NO_ACTIVE_ACTOR");
  }
  if (!invoice || typeof tenantId !== "string" || !tenantId ||
      typeof invoice.id !== "string" || !invoice.id ||
      typeof invoice.tenantId !== "string" ||
      invoice.tenantId !== tenantId) {
    return decide("DENY", "TENANT_MISMATCH");
  }
  if (!membership || membership.active !== true ||
      membership.actorId !== actor.id ||
      membership.tenantId !== tenantId ||
      membership.role !== "approver") {
    return decide("DENY", "NO_APPROVER_MEMBERSHIP");
  }
  if (typeof invoice.createdBy !== "string" ||
      invoice.createdBy.length === 0 ||
      typeof invoice.frozen !== "boolean" ||
      !Number.isSafeInteger(invoice.amountMinor) ||
      invoice.amountMinor < 0 ||
      !Number.isSafeInteger(membership.approvalLimitMinor) ||
      membership.approvalLimitMinor < 0 ||
      !Number.isSafeInteger(invoice.version) ||
      invoice.version < 0) {
    return decide("DENY", "INVALID_POLICY_FACTS");
  }
  if (invoice.status !== "pending" || invoice.frozen) {
    return decide("DENY", "INVOICE_NOT_APPROVABLE");
  }
  if (invoice.createdBy === actor.id) {
    return decide("DENY", "SELF_APPROVAL_FORBIDDEN");
  }
  if (invoice.amountMinor > membership.approvalLimitMinor) {
    return decide("DENY", "OVER_LIMIT");
  }
  return decide("PERMIT", "APPROVAL_ALLOWED");
}
```

This function only decides permissions. It **does not write to the database**, does not emit HTTP responses, and does not treat `PERMIT` as proof state transitioned. In real systems, validate input schemas at runtime and bind facts to the right principal and tenant from trusted sources. If a mandatory attribute fails to load or PDP/PIP errors, **never** allow based on guessed facts.

### 6.2. PEP Enforcement and State Transition

```ts
// PSEUDOCODE: tx, db, session, audit, and HTTP are illustrative APIs.
async function approveInvoiceHandler(request) {
  const identity = await verifySession(request);
  if (!identity) return http(401);

  const tenantId = request.params.tenantId;
  const invoiceId = request.params.invoiceId;
  // Never take actorId, role, approvedBy, or status from body.

  try {
    return await db.transaction(async tx => {
      // Lock invoice and membership records under a consistent protocol.
      // Revoke transactions must follow the same convention if immediate
      // revocation effectiveness is required.
      const actor = await tx.loadActiveActor(identity.id);
      const membership = await tx.lockMembership(identity.id, tenantId);
      const invoice = await tx.lockInvoice(invoiceId, tenantId);
      if (!invoice) throw new NotFoundError();

      const facts = {
        actor, membership, tenantId, invoice,
        action: "invoice:approve",
      } as const;

      const decision = authorizeApproval(facts);
      if (decision.effect !== "PERMIT") {
        throw new AccessDeniedError(decision.reason);
      }

      // Conditional UPDATE: guards tenant, version, and state.
      const changed = await tx.updateInvoiceWhere({
        id: invoice.id,
        tenantId,
        expectedVersion: invoice.version,
        expectedStatus: "pending",
        expectedFrozen: false,
        nextStatus: "approved",
        approvedBy: identity.id,
        approvedAt: tx.databaseNow(),
        nextVersion: invoice.version + 1,
      });
      if (changed !== 1) throw new ConflictError();

      // Same transaction as business mutation.
      await tx.insertAuditEvent({
        actorId: identity.id,
        tenantId,
        invoiceId,
        action: "invoice:approve",
        effect: decision.effect,
        policyVersion: decision.policyVersion,
        outcome: "committed",
      });
      await tx.insertOutboxEvent({
        eventType: "invoice.approved",
        tenantId,
        invoiceId,
        version: invoice.version + 1,
        dedupeKey: "invoice-approved:" + invoice.id +
          ":" + (invoice.version + 1),
      });

      return { invoiceId, status: "approved" };
    });
  } catch (error) {
    // Never return success or emit events when transaction rolls back.
    // Record failure/denial audit via secure channel outside rolled-back
    // transaction; never put sensitive data into responses.
    await recordDeniedOrFailedAttemptSafely(identity.id, invoiceId, error);
    return safeHttpErrorFor(error);
  }
}
```

**Requirements to make the example sound in practice:**

- `lockMembership` and `lockInvoice` matter only when DB/isolation levels and **permission-revocation / state-update** flows obey the same protocol. If roles live outside the DB, a different revalidation/permission-versioning approach is needed.
- `updateInvoiceWhere` must actually emit a conditional write and return modified row count; `changed !== 1` means **never claim success**. Throwing rolls back all prior steps in the transaction.
- `insertAuditEvent` and `insertOutboxEvent` inside the invoice update transaction will not exist as a "succeeded" record if the transaction aborts. Logs for denied attempts may need a separate channel; never label them committed records.
- `databaseNow()`, `safeHttpErrorFor`, and similar helpers are illustrative APIs. Specific ORMs may not support locks/conditions as shown; test actual DB semantics.
- If the action requires context like recent MFA or dual approval, include those conditions in `authorizeApproval` and re-check them under the commit-time validity contract.

## 7. Conditional Updates and Optimistic Locking in SQL

When resources have a `version` column, a conditional update pattern looks like:

```sql
-- PostgreSQL pseudocode illustrating state/version checks.
-- Actor/tenant permission conditions must be guarded separately inside
-- the transaction or expressed via authoritative SQL predicates.
UPDATE invoices
SET status = 'approved',
    approved_by = :verified_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND frozen = FALSE
  AND version = :expected_version
RETURNING id, version;
```

If `RETURNING` comes back empty, never assume "approved." It could be a version conflict, transitioned status, wrong tenant, or missing resource; handle as **safe conflict/denial** and, depending on policy, reload facts to explain.

**Limits of `WHERE`:** It protects conditions inside that `UPDATE` statement itself—such as tenant, state, and version—**not role/ACL checks automatically**. If membership is revoked concurrently in another table or an IdP, add locks, authoritative predicates, or sync protocols. Under DB snapshot isolation, two transactions do not automatically preserve a **cross-table invariant** without proper locks/constraints.

### Choosing Consistency Level by Requirement

| Tool | Can protect | Caveats |
| --- | --- | --- |
| **DB transaction** | Writes in same transaction commit/roll back together | Excludes external network/email/IdP calls |
| **Row lock** | Prevents conflicting updates on locked rows under right protocol | Does not protect other tables/sources unless locked too |
| **Optimistic version/CAS** | Prevents overwriting data changed since read | Must check updated row count and handle retries |
| **Unique constraint** | Prevents duplicate records/idempotency keys | Must handle duplicate errors explicitly, not just catch |
| **Serializable isolation** | Prevents many DB anomalies per DB semantics | May require retrying serialization failures; does not replace authorization |
| **Policy epoch/revalidation** | Detects changed permissions/policies | Must guarantee freshness and right enforcement points |
| **Transactional outbox** | Atomically writes state and event intent in DB | Consumers still must handle duplicate delivery and disconnects |

## 8. Idempotency: Retries Must Never Create Unintended New Actions

Requests can arrive twice due to client timeouts, proxy retries, or duplicate queue deliveries. If `invoice:approve` committed yet the client missed the response, retrying can fail or trigger notifications/side effects twice.

**Idempotency** ensures a logical operation applies its intended effect only once, yet **never replaces authorization**.

A common design:

1. Client or server attaches an `idempotencyKey` to a business intent.
2. Server enforces a unique constraint on **operation namespace and idempotency key**; records **tenant, actor, action, and request fingerprint** to bind the key to one specific intent.
3. Inside a transaction, only one flow claims the key; others receive the prior result or wait for the valid result.
4. Success result binds to the exact committed record/state.
5. Retries with the **same key yet different payload, actor, tenant, or action** are rejected as conflicts, never treated as the same command.

```text
UNIQUE key:
  (operationNamespace, idempotencyKey)

Stored request binding:
  (tenantId, actorId, action, requestFingerprint)

When key is already present:
  if binding differs -> CONFLICT, do not execute
  if binding matches and COMMITTED -> return suitable recorded result
  if still PROCESSING -> wait or return controlled retry status
```

For an old result, the API must also consider **checking current permissions and data-disclosure policy** before returning sensitive contents. Returning "already processed" differs from letting a user whose access was revoked view the entire invoice.

Never store idempotency keys in local process memory in multi-instance setups requiring cross-instance guarantees; use a shared datastore with concurrency-safe constraints.

## 9. No Transaction Spans Email, Queue, and DB: Use an Outbox

A common bug:

```ts
// WRONG: emits event before DB commit is certain.
await messageBroker.publish({ type: "invoice.approved", invoiceId });
await db.invoices.update({ id: invoiceId, status: "approved" });
```

If the DB step fails, consumers already received "approved" while the invoice stays pending. Reversing the order does not fully solve it either: if DB commits and the process crashes before publishing, the event is lost.

**Transactional outbox**:

```mermaid
sequenceDiagram
    participant API as PEP / Business service
    participant DB as Transactional DB
    participant Relay as Outbox relay
    participant Bus as Message broker
    participant W as Consumer
    API->>DB: BEGIN + authz guards
    API->>DB: UPDATE invoice + INSERT outbox
    DB-->>API: COMMIT
    API-->>API: Return committed status
    Relay->>DB: Read unpublished outbox rows
    Relay->>Bus: Publish invoice.approved
    Bus->>W: Event (may redeliver)
    W->>W: Idempotent processing / dedupe
    Relay->>DB: Mark published
```

Business updates and recording the **intent to emit an event** are atomic within the **same DB transaction**. The relay may re-publish if it crashes after publishing before marking done; consumers must be **idempotent**. Outbox prevents "DB committed yet event permanently lost" when operated properly, though it **does not guarantee system-wide exactly-once delivery**.

For external calls such as email, payments, or partner APIs, use deduplication keys, request IDs, and clear processing states; many providers support idempotency keys, but check their specific contract. You cannot roll back a sent email using a DB transaction.

## 10. Multiple Services: Sagas, Compensation, and Intermediate States

An "approve and pay invoice" command might involve:

1. Evaluating approval permission at the invoice service.
2. Transitioning the invoice to `approved` and writing to outbox.
3. Payment service initiating a funds transfer.
4. Notification service sending an email.

If step 3 fails, you **cannot auto-roll back** step 2's transaction via a local transaction in the payment service. An appropriate design can use a **saga** and state model:

```text
pending -> approved -> payment_pending -> paid
                          |
                          v
                     payment_failed
                          |
                          v
                   retry / manual_review
```

"Compensation" must be a **valid business action**, such as canceling an unsettled reservation or creating a refund transaction per workflow, **not erasing audit trails**. Some actions cannot be undone, requiring `manual_review` states, safe retries, or recovery paths.

**Never cram too many cross-system steps inside one DB transaction.** Long-held transactions cause locks, timeouts, and deadlocks; balance service-local atomicity with asynchronous orchestration.

## 11. Consistency of Roles, Tenants, ACLs, and Caches

In authorization, critical state lives in more than just the invoice row. Permissions can mutate in separate sources:

| Data | Concurrent change example | Suitable measure |
| --- | --- | --- |
| **Role/membership** | Admin revokes approver role | Define revocation latency, lock/revalidate against authoritative source |
| **ACL/owner** | Document switches owner | Guard owner/ACL version before write |
| **Tenant membership** | User removed from tenant A | Never substitute tenant B role; avoid cross-tenant caching |
| **Resource state** | Invoice frozen or already approved | Conditional update with tenant/status/version |
| **Policy version** | Policy lowering limits just published | Define when new policy takes effect, update caches, and test |
| **Token/session** | Token still alive after role revoked | TTL, introspection/revocation, or sufficiently fresh membership source |
| **Delegated job** | Requester loses export rights while job is queued | Require execution-time revalidation, never rely on broad worker privileges |

If a system promises **revocation effective within at most 5 minutes**, be transparent about that risk and test that lag. For high-risk rights demanding **immediate** effect, design stricter synchronous protocols; reading old tokens or long-TTL caches will not meet the bar.

A self-verified signed token proves **valid identity/token** under issuance terms, not that every permission remains unchanged. **RBAC, ABAC, object-level, and tenant** rights must follow active policy and defined effective timestamps.

## 12. Error Handling and Responses Without Exposing Dangerous States

| Scenario | Safe behavior | Possible response |
| --- | --- | --- |
| No valid session | Do not evaluate as authenticated | `401` |
| PDP returns `DENY` or no final `PERMIT` | Write no data | `403` or `404` per disclosure policy |
| Membership/ACL/PIP fails to load | Never guess permissions; fail closed | Service error or safe denial |
| `expectedVersion` mismatch | Never overwrite; client can reload | `409`/`412` per protocol |
| Status already `approved` | Never re-approve outside idempotency rules | Conflict or verified processed result |
| Transaction timeout/deadlock/rollback | Never return success without confirmed commit | Error/controlled retry using idempotency |
| DB committed yet response lost | Retry checks idempotency before creating new side effect | Return verifiable outcome |
| Outbox relay/consumer error | Never alter committed invariants; retry or dead-letter | Monitoring and reconciliation |

Some failures leave the client **unsure whether the transaction committed** (e.g., disconnect right at COMMIT). Never assume failure by default; on retry, safely query state/idempotency records before re-executing.

**Crucially:** Never emit an "`approved`" event or `executionOutcome=committed` business log before the DB confirms commit. Audits of a **denied intent** can be logged separately, yet **must never mix** with audits of executed operations.

## 13. Auditing and Observing State Consistency

A useful audit record should distinguish **decision**, **write operation**, and **async side effects**.

| Attribute | Example | Helps verify |
| --- | --- | --- |
| `requestId`, `idempotencyKey` | Correlation IDs | Whether repeated requests share one intent |
| `actorId`, `tenantId`, `action` | `user:lan`, `A`, `invoice:approve` | Who acted within which scope |
| `resourceId`, `versionBefore/After` | `I17`, `4/5` | Which resource incremented version |
| `decision`, `reason`, `policyVersion` | `PERMIT`, `APPROVAL_ALLOWED`, `v1` | Why policy permitted |
| `transactionOutcome` | `committed`, `rolled_back`, `conflict` | Write result at source of truth |
| `outboxEventId`, `consumerStatus` | Event ID, `processed` | Which distributed step completed |
| `recheckOutcome` | `permission_still_valid` | Which invariants held at commit |

Failure logs and operational metrics to watch: `DENY` counts, `version conflict` counts, deadlock/serialization retries, outbox backlog depth, duplicate job processing, `approved` records missing dependent events, or events missing source records. A scheduled **reconciliation** process can detect and repair drifted states under controlled business rules.

Avoid logging access tokens, passwords, full invoice contents, or unnecessary sensitive data. Restrict who can read/edit logs and preserve actor and reason trails for recovery actions.

## 14. Anti-Patterns That Commonly Break Consistency

| Anti-pattern | Why dangerous | Fix |
| --- | --- | --- |
| Checking permission once in UI then letting server write blindly | API can be called directly or permissions changed | Enforce server-side at PEP and at write time |
| `if (authorized) updateById(id)` without tenant/version | TOCTOU, IDOR/BOLA, lost updates | Query by tenant, revalidate, and use conditional update |
| Writing `approvedBy` first, then checking status | Half-baked state on denial | Check first, update atomically in transaction |
| Sending events/emails before DB commits | Consumers see events contradicting source of truth | Transactional outbox and idempotent consumers |
| Publishing after DB commit without outbox | Crash loses events | Write outbox in same transaction |
| Treating retries as brand-new requests | Duplicate effects, double payments/alerts | Idempotency key + constraint + dedupe |
| Using stale role/ACL cache without revocation contract | Grants access after revocation | Risk-aligned TTL/invalidation/revalidation |
| Using tenant A `admin` to process tenant B | Cross-tenant privilege bypass | Verify tenant in both facts and DB predicates |
| Using transaction without locking/checking membership | External permission mutations go unprotected | Sync protocol or authz epoch when needed |
| Blindly retrying every error without reading current state | Retries overwrite states / violate workflow | Separate transient errors, conflicts, denials; re-evaluate |

A "catch exception and return 403" fix **is insufficient** if data was already written or events emitted before the exception. Fail-safe must be built into **operation ordering and commit constraints**.

## 15. Consistent State Test Matrix

Fixture: Lan is `approver` in tenant A, active account, limit **25 million VND**. Invoice I17 belongs to A, created by Minh, amount **18 million VND**, `pending`, `frozen=false`, `version=4`. System requires transactional audit/outbox on approval.

| Case | Scenario | Permission / state expectation |
| --- | --- | --- |
| 1 | Lan approves I17, no contention | Single commit: `status=approved`, `version=5`, `approvedBy=Lan`; matching audit/outbox |
| 2 | Minh, the creator, self-approves I17 | `DENY`; I17 stays `pending`, no `approved` outbox |
| 3 | Viewer user requests approval | `DENY`; no write |
| 4 | Lan in A sends invoice ID from B | `DENY`/`404`; tenant B untouched |
| 5 | I17 becomes `frozen` after Lan reads | Conditional update/guard prevents out-of-state commit |
| 6 | Second request moves I17 to `rejected` | Approval request with old version fails; no overwrite |
| 7 | Lan loses approver rights before commit | Per revocation contract, guard blocks commit if immediate effect required |
| 8 | Policy lowers limit to 10 million before commit | No commit if new permissions/policies must hold at commit |
| 9 | PDP/PIP timeout | No valid `PERMIT`; no write |
| 10 | DB throws after UPDATE before inserting outbox | Rolls back UPDATE; no `approved` record |
| 11 | Outbox/audit insert fails in transaction | Rolls back state transition too if mandatory component |
| 12 | DB commits yet API loses response | Retry with same key creates no second approval/event |
| 13 | Two requests share idempotency key with different payloads | Returns conflict, executes neither |
| 14 | Outbox relay crashes after publish before marking sent | Event may redeliver; consumer creates no duplicate side effects |
| 15 | Consumer receives wrong-tenant/resource event | Reject or quarantine event; never use worker privileges to cross tenants |
| 16 | Retry `approve` when invoice is already `approved` | No new approval; returns idempotent result only if verified same intent |
| 17 | Tamper `approvedBy` in request body | Server ignores or rejects forbidden field; uses authenticated actor only |
| 18 | Role still in old JWT yet revoked in permission store | Decision uses source/freshness matching revocation contract, never blindly trusts stale claims |
| 19 | Email sending fails after invoice is approved | DB state stays consistent; outbox retries/marks error without rolling back committed approval |
| 20 | Background job calls update directly bypassing HTTP controller | Service/worker PEP still enforces permissions; no bypass path |

Test layers to implement:

1. **PDP unit tests:** cover role, tenant, owner, self-approval, amount, status, frozen, and policy version; missing facts must yield no `PERMIT`.
2. **DB integration tests:** verify affected row counts, rollbacks, row locks, isolation, optimistic versions, and unique constraints **against a real DB**; never just mock transactions.
3. **Concurrency tests:** run competing approve/reject commands; revoke memberships or freeze resources mid-flight. Assert every committed outcome satisfies invariants.
4. **PEP/PDP contract tests:** simulate `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, timeouts; PEP executes only after final `PERMIT` and leaks no data in errors.
5. **Failure injection:** crash processes before COMMIT, after COMMIT, before/after publish, inside consumers; test retries, outboxes, and idempotency.
6. **Alternate call-path tests:** REST, GraphQL, import/export, cron, job queues, and internal APIs must all enforce the same invariants.

**Do not assert HTTP status alone.** Verify DB state, events/outbox, audit logs, side-effect uniqueness, and tenant boundaries after every denial or failure case.

## 16. Applied Exercise

An order-approval app uses three services: `order-api`, `approval-service`, and `notification-worker`. Actor An in tenant North is permitted to approve pending order O1, yet requests can be retried on network drops. Current flow:

```text
1. API queries PDP -> PERMIT
2. API sends email "O1 approved"
3. API updates order.status = approved
4. API returns 200
```

Analyze:

1. If step 3 fails, how is state consistency broken?
2. If step 3 commits yet step 4 drops connection, what consequences can retries cause?
3. If an administrator revokes An's permission between steps 1 and 3, what mechanism is needed?
4. If O1 belongs to tenant South, does merely changing `orderId` in the request let An approve it?
5. Redesign the workflow so state, audit, events, and notifications can recover from crashes.
6. If the email was already sent, can a database transaction roll back the email?

**Reference answers:**

| Question | Correct handling | Explanation |
| --- | --- | --- |
| 1 | Email sent while order unapproved: inconsistent distributed state | Never emit side effects before commit |
| 2 | May send duplicate emails/events or re-approve without guards | Use idempotency, status/version checks, and dedupe |
| 3 | Permission revalidation / locking / authz epoch protocol matching revocation rules | Stale `PERMIT` is not always valid at commit |
| 4 | **No**. Check actor, tenant, resource at PDP/DB | Knowing an ID does not grant object-level access |
| 5 | Transaction writes order + audit + outbox; relay publishes, consumer idempotent | Preserves local atomicity and safe eventual delivery |
| 6 | **No**. Email is an external side effect needing compensating states/workflows | Never promise cross-system rollback without suitable protocols |

## 17. Key Takeaways

**Maintaining consistent state** is an essential part of **fail-safe authorization**. Ask not only "who may do what?" but also **"when are permissions valid, which transitions are allowed, what preconditions must hold at commit, and what do errors/retries leave behind?"** The PEP executes only after a final `PERMIT` decision; transactions, locks/conditional updates, and versions guard DB invariants; idempotency and outboxes handle duplicate requests and async side effects; sagas and reconciliation handle cross-service steps that cannot roll back. Every operation must preserve **RBAC/ABAC, object-level rights, and tenant boundaries**, from evaluation through commit, backed by **auditing and concurrency/fault testing** proving no out-of-policy state is ever created.
