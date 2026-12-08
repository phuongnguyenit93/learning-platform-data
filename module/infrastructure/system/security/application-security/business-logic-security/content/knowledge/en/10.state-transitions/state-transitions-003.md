# Transition preconditions — Conditions before a state transition

## 1. Why is the right state still not enough?

In the **State Transitions** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), a state such as `APPROVED` only describes part of the truth. It does not tell who is allowed to use the approval result, which content version was approved, or whether that decision is still valid.

Suppose a procurement workflow has these steps:

```text
DRAFT → PENDING_APPROVAL → APPROVED → CONFIRMED
```

A user opens the screen while the order is `APPROVED`. Before they click confirm, someone else edits the quantity and invalidates the approval. If the server trusts the state displayed on the UI or a stale check result, the order could be confirmed on unapproved content.

Similar situations also arise when:

- The caller holds the right role, but the order belongs to a different tenant or department.
- The quote has expired even though the order is still `APPROVED`.
- The order creator tries to call the approve API directly to self-approve.
- Two requests observe the same source state and both apply effects.
- A client resends an old command after related data has changed.

A **transition precondition** is a condition that must hold for a command to be allowed to execute a specific state transition edge. It is usually a combination of source state, object-level permissions, business content, version, time, and dependent data.

The goal of this lesson is to help you write those conditions into an explicit contract and enforce them at the time the decision takes effect.

## 2. A simple model for reasoning

Let:

- `S`: the current state and data of the object.
- `C`: the command, for example `ApproveOrder` or `ConfirmOrder`.
- `A`: the authenticated actor along with relevant permission scopes.
- `D`: dependent data such as limits, inventory reservations, or policies.
- `t`: the server timestamp used to evaluate validity.

We can describe a processing step as follows:

```text
If G(S, C, A, D, t) is true:
    produce new state S' and permitted effects
Otherwise:
    do not apply that state transition
```

`G` is the **guard**, meaning the conditional expression protecting the state transition edge.

For example:

```text
canConfirm(order, command, actor, decisionTime)
=
    actor has permission to confirm that exact order
    ∧ order.status = APPROVED
    ∧ command.expectedContentRevision = order.contentRevision
    ∧ order.approval exists
    ∧ order.approvedRevision = order.contentRevision
    ∧ approver differs from creator
    ∧ decisionTime < order.quoteExpiresAt
```

This expression relies on an example policy: every order requires approval, no self-approval, and the quote must still be valid when confirmation is accepted. A system that does not use expiring quotes does not need that time condition.

Two important questions always accompany a guard:

1. Which data is used to conclude that the guard holds?
2. What prevents that data from changing in a way that invalidates the decision before the update is applied?

Answering only the first question does not provide guarantees against concurrent operations.

## 3. Distinguishing types of conditions

| Concept | Example | When it matters |
| --- | --- | --- |
| Input validation | `orderId` is non-empty, quantity is a positive integer | When receiving and parsing the request |
| Transition precondition | Order is pending approval and actor is authorized to approve that exact order | When deciding whether to accept the command |
| Business invariant | A confirmed order is always tied to approval of the exact content version | At defined consistency boundaries |
| Postcondition | After successful confirmation, the order is `CONFIRMED` and has exactly one confirmation result | After the operation succeeds |
| Liveness / progress condition | An accepted command is eventually processed or routed to incident handling | During subsequent operations |

Some rules participate in multiple roles. For instance, checking `approvedRevision = contentRevision` is a guard of the confirm command; maintaining that relation across every confirmed order is an invariant.

Do not put every rule into an input validation function. Data can be valid when the request arrives yet have changed by the time the transaction executes, especially when the request waits on a lock or passes through a queue.

Conversely, domain guards do not replace validation either. A command missing an object identifier or having invalid types must be blocked before being interpreted as a business action.

## 4. Define transition edges before writing conditions

### 4.1. Workflow example

This lesson uses a purchase order with the following policies:

- The creator must not self-approve.
- Approval is bound to the current content version.
- Editing content that affects the approval decision increments the revision and invalidates the approval.
- Confirmation may only occur while the quote is still valid at the time the command is accepted.
- A confirmed order cannot be edited or cancelled via the illustrative commands below.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit
    PENDING_APPROVAL --> APPROVED: Approve
    APPROVED --> CONFIRMED: Confirm
    APPROVED --> PENDING_APPROVAL: Edit meaningful content
    PENDING_APPROVAL --> PENDING_APPROVAL: Edit meaningful content
    DRAFT --> CANCELLED: Cancel
    PENDING_APPROVAL --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel
    CONFIRMED --> [*]
    CANCELLED --> [*]
```

The diagram helps visualize the edges but does not fully express guards. The `APPROVED → CONFIRMED` edge does not mean anyone can confirm any order labeled `APPROVED`.

### 4.2. Building a table of commands, guards, and effects

| Command | Source state | Typical additional conditions | Effect when accepted |
| --- | --- | --- | --- |
| `Submit` | `DRAFT` | Actor has submit permission; required data complete; server-calculated price valid | Transition to pending approval |
| `Approve` | `PENDING_APPROVAL` | Actor has approval scope and limit; differs from creator; viewed revision matches current revision | Record approver, approved revision, and transition to `APPROVED` |
| `EditContent` | `DRAFT`, `PENDING_APPROVAL`, `APPROVED` | Actor has edit permission; new content valid | Increment revision; clear approval validity; if approved, return to pending approval |
| `Confirm` | `APPROVED` | Actor has confirm permission; approval matches revision; quote still valid | Transition to `CONFIRMED`; record business result and outbox if needed |
| `Cancel` | `DRAFT`, `PENDING_APPROVAL`, `APPROVED` | Actor has cancel permission; no non-cancellable obligations have arisen per policy | Transition to `CANCELLED` and handle related data per design |

A command can transition from a state back to itself and still change business state. For example, editing an order pending approval does not change the state label, yet it must increment the revision. Therefore, controlling only changes to the `status` column is not enough.

Do not expose a generic API allowing clients to set `status` arbitrarily and hope clients choose valid paths. Business-named commands help the server enforce conditions and effects for each edge.

## 5. Condition groups to review regularly

### 5.1. Identity, tenant, and object-level permissions

A role such as `APPROVER` usually indicates only general capability. Permission to approve a specific order may also depend on tenant, department, owner, approval limit, and the relationship between the actor and the order.

```text
actor has an approver role
≠
actor is allowed to approve the requested orderId
```

Obtain the tenant from the authenticated context and verify permissions. If the user is allowed to select a tenant, that selection must also be verified; never trust `tenantId` directly from the body.

Load the object by scope, such as `(tenantId, orderId)`, and evaluate permissions against the loaded data. Do not accept an `authorized = true` flag from the client to bypass this step.

### 5.2. Source state

You must define the set of allowed states for each command, not merely the disallowed states.

```text
Allowed: Confirm when status = APPROVED

Prone to omission: Confirm when status != CANCELLED
```

The second condition can accidentally allow `DRAFT`, `PENDING_APPROVAL`, or a new state added later.

### 5.3. Business content and evidence

Depending on the command, guards may need to check:

- Required data is complete.
- Prices and totals are computed from a server-accepted source.
- Approval belongs to the exact order and content version.
- Critical payee identifiers, accounts, or addresses have not changed after approval.
- No business obligation exists that prohibits the operation.

Do not just check `approval != null`. Evidence that exists but is tied to an old revision does not permit the transition.

### 5.4. Version and user intent

`expectedContentRevision` indicates which content the user is acting upon. When data has changed, the system must reject or require re-reading per contract.

The client-supplied version is an **expected condition**, not an authoritative value to overwrite the current version. The server must compare it against stored data and protect that comparison against concurrency.

Also distinguish:

| Version | Purpose |
| --- | --- |
| `contentRevision` | Binds business decisions to reviewed or approved content |
| `rowVersion` | Detects that a record has been updated since it was read |

If only internal notes are edited, the business logic might increment `rowVersion` while keeping `contentRevision`. If the order value is edited, both typically must be incremented by design.

### 5.5. Time and validity

A time guard must answer "before what point in time?" and "which clock decides?".

Example policy in this lesson:

```text
decisionTime < quoteExpiresAt
```

At exactly `quoteExpiresAt`, the quote is no longer valid. `decisionTime` is determined by a trusted server, not taken from an arbitrary client timestamp.

Distinguish request arrival time, lock acquisition time, decision acceptance time, and commit time. If the system allows accepting before the deadline and committing after the deadline, documentation must state that explicitly. If requirements differ, the enforcement mechanism must differ too.

In some databases, time functions may stay fixed at the start of the transaction or the start of the statement. Do not blindly use a value captured before waiting on a long lock to prove a quote is still valid after waiting. Choose appropriate time semantics and test near-boundary cases.

### 5.6. Dependent data

If confirming an order requires preserving a quota or limit, the condition "quota currently available" is only part of it. The confirmation operation must consume or reserve the corresponding quota using a consistent mechanism.

```text
Check 10 units of quota remaining
→ two requests both pass
→ each request uses 8
→ total usage exceeds quota
```

Guards depending on multiple objects need an appropriate coordination point: a shared budget record, reservation, conditional update, suitable isolation level, or an explicitly modeled asynchronous workflow.

## 6. Writing clear guards in Java

The following snippet separates `Confirm` condition evaluation for readability. It does not write to a database or create a transaction on its own.

`AuthorizedConfirmation` is a context created by a trusted component **after object-level authorization checks**. Clients must not submit such an object to self-declare authorization.

```java
import java.time.Instant;
import java.util.Objects;

final class ConfirmationGuard {
    enum Status {
        DRAFT, PENDING_APPROVAL, APPROVED, CONFIRMED, CANCELLED
    }

    record OrderSnapshot(
            String tenantId,
            String orderId,
            String createdBy,
            Status status,
            long contentRevision,
            Long approvedRevision,
            String approvedBy,
            Instant quoteExpiresAt) {
        OrderSnapshot {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(createdBy);
            Objects.requireNonNull(status);
            Objects.requireNonNull(quoteExpiresAt);
            if (contentRevision <= 0) {
                throw new IllegalArgumentException("INVALID_REVISION");
            }
        }
    }

    record ConfirmCommand(long expectedContentRevision) {}

    // Created only from server-side authorization results.
    record AuthorizedConfirmation(
            String tenantId,
            String orderId,
            String actorId,
            Instant decisionTime) {
        AuthorizedConfirmation {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(actorId);
            Objects.requireNonNull(decisionTime);
        }
    }

    static void requireAllowed(
            OrderSnapshot order,
            ConfirmCommand command,
            AuthorizedConfirmation authorization) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(command);
        Objects.requireNonNull(authorization);

        if (!order.tenantId().equals(authorization.tenantId())
                || !order.orderId().equals(authorization.orderId())) {
            throw new IllegalStateException("WRONG_AUTHORIZATION_SCOPE");
        }
        if (order.status() != Status.APPROVED) {
            throw new IllegalStateException("INVALID_SOURCE_STATE");
        }
        if (command.expectedContentRevision()
                != order.contentRevision()) {
            throw new IllegalStateException("CONTENT_CHANGED");
        }
        if (order.approvedRevision() == null
                || order.approvedRevision().longValue()
                    != order.contentRevision()
                || order.approvedBy() == null) {
            throw new IllegalStateException("APPROVAL_NOT_CURRENT");
        }
        if (order.createdBy().equals(order.approvedBy())) {
            throw new IllegalStateException("SELF_APPROVAL_FORBIDDEN");
        }
        if (!authorization.decisionTime()
                .isBefore(order.quoteExpiresAt())) {
            throw new IllegalStateException("QUOTE_EXPIRED");
        }
    }
}
```

Intentional choices in the example:

- Check the authorization result's scope before applying it to the object.
- `approvedRevision` may be missing; check for null before comparing values.
- Compare revision values rather than relying on `Long` object reference identity.
- Expiration is handled explicitly with `isBefore`; equality is rejected.
- Do not take price, new state, or approval evidence from the client's command.

However, naming a type "Authorized" does not enforce authorization by itself. If the API layer can bind it from a request, or the application layer constructs it without invoking the proper policy, the guard will trust a false premise.

Similarly, a snapshot only reflects the moment it was read. Calling `requireAllowed` and then writing the state later with an `UPDATE` lacking a lock or version condition can still create concurrency bugs.

In a complete application, guards can sit directly inside the domain method performing the state transition to reduce the risk of forgetting to call them. Regardless of code organization, every write path needs the same guarantees.

## 7. Binding checks and state changes into one consistent decision

### 7.1. Anti-pattern: checking before starting protection

```text
order = load(orderId)
requireAllowed(order)

BEGIN
    update status = CONFIRMED
COMMIT
```

The transaction wraps only the write statement. Another operation can alter data between the read and the write.

Even when moving the read inside the transaction, ordinary isolation levels do not automatically prevent every interleaving. You must choose a specific mechanism based on the data the guard depends on.

### 7.2. Interleaving that makes a guard stale

| Step | A: confirm | B: edit content |
| --- | --- | --- |
| 1 | Reads approved status, revision 4 | |
| 2 | Guard passes on revision 4 | |
| 3 | | Edits content, increments revision to 5 |
| 4 | | Invalidates approval and commits |
| 5 | Writes status confirmed without re-checking | |

At step 5, the check result from step 2 no longer applies. This is a **time of check to time of use** bug, commonly abbreviated as **TOCTOU**.

The fix must protect data from evaluation time until application time, or reliably detect that data has changed and reject the write.

### 7.3. Approach A: locking and checking inside a transaction

An illustrative flow:

```text
BEGIN

1. Load order by (tenantId, orderId), lock the root record.
2. Read dependent data according to the chosen consistency mechanism.
3. Check object-level permissions and current content.
4. Obtain decisionTime per time policy.
5. Evaluate guards.
6. Transition state, write business result and outbox if needed.

COMMIT
```

In databases that support it, step 1 can use `SELECT ... FOR UPDATE`. The critical point is that **all paths modifying content or approval must follow the same coordination protocol**.

If transaction B is allowed to edit line items directly without locking the order record, transaction A locking the order record is insufficient. If approval permissions or limits can change independently, they must also be included in reasoning about the consistency boundary.

Do not hold a transaction open while waiting for a user to click a button or waiting on a long network operation. The user sends the command with the version they viewed; the server opens a short transaction to re-read, check, and apply.

### 7.4. Approach B: conditional updates and version control

If critical data is represented on a single record, part of the guard can be placed into the write statement itself:

```sql
UPDATE purchase_order
SET status = 'CONFIRMED',
    confirmed_by = :actor_id,
    confirmed_at = :decision_time,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND id = :order_id
  AND row_version = :expected_row_version
  AND content_revision = :expected_content_revision
  AND status = 'APPROVED'
  AND approved_revision = content_revision
  AND approved_by IS NOT NULL
  AND approved_by <> created_by
  AND quote_expires_at > :decision_time;
```

Identity, tenant, and `decision_time` parameters must be obtained or verified server-side. The SQL statement illustrates the record-level conditions; object-level permissions must still be enforced via appropriate authorization mechanisms.

Results are handled as follows:

- **One row updated:** the guards encoded in the statement held at application time per database mechanics.
- **Zero rows updated:** must not return success as if the transition occurred.

A 0-row result may be due to wrong scope, nonexistent object, expiration, invalid state, or version conflict. Do not infer a single cause solely from the row count.

If error classification is needed, you can re-read within authorized scope to construct an appropriate response. That error-explaining read must never turn into a subsequent unconditional update.

Ensure every related update path participates in the version mechanism, and data outside the single record is not overlooked. With optimistic locking, retries must re-read data and re-evaluate guards.

### 7.5. Do not bypass guards to make retries succeed

Suppose an approve command using revision 4 hits a conflict because the order moved to revision 5. The system must not automatically change expected revision to 5 and proceed to approve on the user's behalf.

The approver expressed intent for revision 4 content. Automatically shifting that intent to different content can turn conflict handling into a business logic vulnerability.

You may automatically retry technical errors while preserving command semantics, but after re-reading, all business conditions must still hold. If changes altered the meaning of the original decision, return a conflict and ask the user to review again.

## 8. Guards depending on permissions and external data

### 8.1. Permissions changing while a command is pending

Consider a user who had permission when sending the request, but had it revoked before a worker processed it.

Choose a policy:

| Policy | What to enforce |
| --- | --- |
| Permissions must remain valid at execution time | The worker re-checks permissions against current data before applying |
| Permissions at acceptance create a separately valid delegation | Delegation evidence must be server-created, scope- and time-bounded; revocation rules must be defined |

Do not accidentally adopt the second policy merely by checking permissions at the API and putting the request onto a queue.

If the requirement "permission revocation stops all subsequent decisions" is strict, reading permissions from a cache or another service with lag must be evaluated. You may need policy versions, locking, or an authorization protocol; locking the order row does not lock permission state in another system.

### 8.2. Checking resource availability differs from reserving resources

Suppose confirm's guard requires sufficient stock and sufficient quota. Calling an inventory API that returns `available = 1` does not make that single unit belong to the order being confirmed.

An appropriate design may look like:

```text
APPROVED
    → CONFIRMATION_PENDING
    → request reservation using a stable identifier
    → receive valid reservation result
    → CONFIRMED

If reservation fails:
    → CONFIRMATION_REJECTED or an appropriate business state
```

State names should reflect facts the system actually knows. Without a guarantee on the resource, do not use `CONFIRMED` to mean "resources are definitively secured."

The final step's guard must verify reservation evidence belonging to the exact order, exact version or required content, sufficient quantity, and still valid per contract.

### 8.3. Timeouts do not prove a condition failed

If a reservation service times out, the request may have executed while the response was lost. Resending with a new identifier could reserve twice.

Combine stable business identifiers, partner idempotency if supported, result lookup, and reconciliation. If compensation is needed, the compensating operation also needs transition preconditions and idempotent handling.

An outbox records the intent to emit a command within the local transaction. It does not automatically make conditions on remote resources an atomic part of that transaction.

## 9. Retries and idempotency must work alongside guards

### 9.1. Two distinct problems

Guards answer:

> Is this command allowed to produce a new state transition in the current context?

Idempotency answers:

> Is this submission the same logical command that was already processed earlier?

The two mechanisms do not replace each other.

- If a client uses a new key to confirm an already confirmed order, guards and business uniqueness must block a second effect.
- If a client reuses the same key after a success whose response was lost, the system should handle it per the idempotency contract instead of re-running the command.
- If the same key is sent with a different payload, that is a key-usage conflict, not a valid replay request.

### 9.2. Do not evaluate a replay as a new state transition

Example:

```text
Request 1:
    idempotencyKey = K
    APPROVED → CONFIRMED
    commit succeeds
    response lost

Request 2:
    same K, same command
    current state is already CONFIRMED
```

If you always run the guard "source must be APPROVED" before recognizing the completed result for K, the second request will be rejected even though it is only asking again for the first command's outcome.

A sensible processing order is:

1. Authenticate identity and establish trusted scope.
2. Look up or claim key ownership within the defined scope, with mechanisms preventing two requests from owning the key simultaneously.
3. If a committed result for the same command already exists, verify permission to view the result and return it per contract.
4. If it is a new command, load protected data, check execution permissions, and evaluate guards.
5. Persist business effects and idempotency results consistently within an appropriate transaction.

Never return a result simply because the caller knows a key. Scope can include tenant, actor, and operation type; the command fingerprint must cover `orderId` and meaningful parameters.

With two concurrent requests sharing the same key, key uniqueness and waiting or in-progress handling must be explicit. A single `SELECT` finding no key does not prove a request holds exclusive execution rights.

### 9.3. Idempotent state assignment does not mean idempotent effects

A handler might always assign `status = CONFIRMED`, yet each assignment sends another email, inserts another business record, or dispatches another external request.

Therefore:

```text
Assigning the same state value multiple times
≠
The entire operation can repeat without creating new effects
```

Define business uniqueness, such as one confirmation result per order in a confirm-once model. If there is a separate confirmation table, a unique constraint on `(tenant_id, order_id)` can be part of the mechanism.

Emitted events also need stable identifiers, and consumers must handle duplicates properly. Checking only the final state without checking related effects easily misses violations.

## 10. Queued commands must be re-checked at execution time

A command passing through a queue can wait a long time. Meanwhile:

- The order gets cancelled.
- Content changes.
- The sender's permissions are revoked.
- The quote or reservation expires.
- Another command already completed the same business flow.

Checking at the API can be useful for early rejection, but the worker still needs to evaluate execution conditions per the chosen policy.

A command message should carry data such as:

```text
commandId
authenticated source tenantId
targetId
actorId or authorization evidence per design
expectedContentRevision
permitted business payload
```

Tenant and actor identifiers inside the message must be protected by the trust boundary of the message producer, consumer, and transport system. The mere presence of these fields does not prove they are authentic.

Also distinguish **commands** from **events**:

- A command is a request to act; it can be rejected because guards are not met.
- An event describes something that already happened in a source system. The consumer must validate message authenticity, required ordering or version, and local model update rules; do not arbitrarily deny historical events just because an actor's current permissions later changed.

If an incoming event triggers the consumer to initiate a new business action, that new action still has its own guards. For example, receiving `OrderApproved` does not mean money can be sent immediately if execution still depends on reservation validity or another state.

## 11. Returning errors and observing rejections

### 11.1. Classifying errors by what should happen next

| Category | Example | Appropriate handling |
| --- | --- | --- |
| Invalid request data | Missing revision, out-of-range quantity | Fix request |
| Insufficient permission or out of scope | Actor not allowed to act on order | Do not execute; respond per anti-disclosure policy |
| Invalid source state | Confirm while pending approval | Re-read workflow and current state if authorized |
| Content changed | Expected revision differs from current | Re-read content before deciding |
| Condition expired | Quote has expired | Obtain a new quote and run required steps again |
| Technical conflict | Deadlock or version contention | Bounded retry while preserving command semantics |
| Integration outcome unknown | Timeout after sending external command | Look up or reconcile using a stable identifier |

HTTP status codes and error structures are API contracts to be designed explicitly. Do not turn every error into "try again," as clients may repeat an action that is no longer valid.

Distinguish detailed internal errors from information allowed to be returned to the caller. If an actor has no right to know an order exists, the response must not disclose its state, approver, or value.

### 11.2. When a guard fails, what is allowed to change?

Normally, no state transition is applied and no business effects of the rejected command are created. However, the system may still record an audit or metric for the attempt.

If the business wants to move an expired order to an `EXPIRED` state, define which action that is and its conditions. Do not let a guard function that appears read-only silently perform partial updates.

For errors occurring after some statements ran but before commit, the transaction must roll back changes belonging to that decision. Audits or external systems in separate boundaries must be designed separately.

### 11.3. Useful observability data

Within permitted storage policies, you can record:

- Command and target object.
- Tenant, actor, and correlation ID.
- State and revision used for the decision.
- Rejected condition code.
- Policy version if decision reconstruction is needed.
- Command identifier or related key in a form compliant with data protection requirements.

Do not log tokens, secrets, or entire sensitive payloads merely for debugging. Audits are evidence supporting investigation; they do not replace mechanisms that block invalid transitions.

## 12. Testing guards across both values and execution schedules

### 12.1. Minimum test matrix for the example

| Scenario | Outcome to prove |
| --- | --- |
| Valid permissions, approved, matching revision, unexpired | Confirmation succeeds and creates exact expected effects |
| State is draft or pending | Does not bypass approval |
| Actor belongs to another tenant | Does not modify order and does not leak out-of-scope data |
| Actor has role but is outside object scope | Rejected despite matching role |
| Creator attempts self-approval | Does not create valid approval |
| Missing approval or stale approved revision | Does not confirm |
| Stale expected revision | Does not automatically accept new content |
| Price, line items, or critical data changed after approval | Increments revision, invalidates approval, blocks old confirmation |
| Decision time before expiration | Passes time condition if other conditions hold |
| Decision time equal to or after expiration | Blocked per lesson policy |
| Two confirm commands run concurrently | Does not create two business results |
| Edit content runs concurrently with confirm | Does not commit a confirmed order tied to mismatched approval revision |
| Lost response after commit then retry with same key | Returns result per idempotency contract, creates no new effects |
| Same key but different orderId or payload | Rejects inconsistent key usage |
| Different keys concurrently confirming one order | State machine and uniqueness still prevent duplicates |
| Command waits in queue until cancelled or expired | Worker does not reuse stale API-time check results |
| Partial write followed by failure before commit | Leaves no half-applied transition result |

### 12.2. Testing each condition independently

Create a fixture satisfying all guards, then break one condition at a time:

```text
Valid fixture
    → change tenant
    → change source state
    → remove approval
    → change approvedRevision
    → change expectedContentRevision
    → set approver equal to creator
    → set decisionTime equal to expiration timestamp
```

Cases should branch independently from the valid fixture to avoid an earlier failure masking the condition being tested. When testing authorization ordering and anti-disclosure, you can add cases where multiple conditions fail together.

For time, pass a controllable instant or clock instead of relying on the test runner's real wall clock. Add dedicated tests for taking time after lock waits if that boundary is critical.

### 12.3. Concurrency testing on an appropriate database

Guard unit tests do not prove transaction correctness. Mock repositories typically do not simulate real database locking or version conflicts.

Integration tests should actively control schedules using barriers or latches:

```text
1. Prepare an approved order at revision 4.
2. Bring threads A and B to designated synchronization points.
3. A confirms; B edits content or also confirms.
4. Release them to proceed along the schedule under test.
5. Wait for transactions to finish.
6. Re-read state and committed effects.
```

Valid outcomes may differ depending on which thread wins first. What must be verified is that every committed state preserves invariants and the unaccepted thread creates no extra effects.

In this lesson's model, if confirmation wins first, the subsequent edit must be rejected because the order is confirmed. If the edit wins first, confirmation using the old approval must be blocked.

Do not inspect only the response. Re-read state, revision, approval evidence, confirmation result count, and related outbox entries. A handler returning an error after commit may still have created effects; a handler returning success while updating 0 rows may have done nothing.

## 13. Implementation patterns that easily neutralize guards

| Practice | Problem |
| --- | --- |
| Hiding UI buttons without API checks | Callers can hit the API directly |
| Accepting `newStatus`, `approvedBy`, or `authorized` from the client | Client decides outcomes the server must control |
| Checking only "not cancelled" | Unconsidered states can slip through |
| Checking only role | Ignores tenant, object, limits, and actor relationships |
| Reading guards from cache then writing current data unconditionally | Decisions rely on potentially stale data |
| Using transactions without proper coordination | Two transactions can still both pass guards |
| Locking the order row while allowing out-of-protocol edits to line items | Approved data changes even while the root row is locked |
| Ignoring updated row count or optimistic locking errors | Reports success when conditions failed or writes were not applied |
| Retrying by replacing expected revision with the new value | Silently changes the content the user agreed to |
| Checking at the API and having workers execute unconditionally | Ignores state, permission, and time changes while queued |
| Calling external services before final guard decisions | Creates non-rollbackable effects even if the command is rejected |
| Using audits instead of blocking transitions | Only detects violations after they occur |

## 14. Specification template for a new command

When adding a command, document all of the following before wiring it into an API or worker:

| Item | Example for Confirm |
| --- | --- |
| Intent | Finalize an approved order to initiate downstream obligations |
| Source state | Only `APPROVED` |
| Scope | Matching tenant and orderId |
| Permissions | Actor authorized to confirm the exact order under current policy |
| Content | User's expected revision equals current revision |
| Evidence | Current approval, matching revision, approver differs from creator |
| Time | Accepted before quote expiration per chosen clock and boundary |
| Dependencies | Required resources already reserved or protected by an appropriate mechanism |
| Atomicity mechanism | Locks or conditional updates, plus transaction for related local writes |
| Postconditions | Order confirmed and local business records consistent |
| Retry | Recognizes old commands; produces no new effects for valid replays |
| On rejection | Does not apply command effects; returns error and records per policy |
| Test evidence | Each guard failing, near-deadline, wrong permission, revision conflict, and concurrent schedules |

A good guard is not merely a list of `if` statements. It is the verifiable part of a transition contract: which data is trusted, which conditions must hold, at what point in time, and what mechanism keeps that conclusion valid when changes commit.
