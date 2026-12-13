# Allocation release — Safe Resource Release

## 1. The problem: releasing is also a sensitive operation

In the **Resource Allocation** chapter, an allocation is a record of the right to occupy an amount of resources for a subject and a business purpose. For example: reserving two seats for an order, reserving a virtual machine for a job, reserving storage capacity for a tenant, or reserving an execution slot in a bounded queue.

**Allocation release** is the process of terminating that right of occupancy and returning the resource to a state where it can be allocated again, when business conditions allow. The subject of this lesson is the right to occupy resources in a business system, not memory deallocation operations in a programming language.

Within the scope of business-logic security, release must answer the following questions:

- Who is allowed to release this specific allocation?
- What state is the allocation in, and is release allowed at the current time?
- How much resource is actually returned? Where does the system get that number from?
- If the same request is sent twice, or times out and retries, is the resource added back twice?
- If the task is still using the resource, could re-allocating cause two tasks to use the same unit of resource simultaneously?

An authenticated endpoint that only accepts the `POST` method can still be completely wrong on the questions above. Bugs often lie in the system trusting data from the client, skipping intermediate states, or separating state updates from capacity updates.

### Running example

A platform allocates slots to run jobs. Each pool belongs to one tenant and has a fixed capacity. A job can reserve multiple slots, then use them to run. When the job is cancelled or completed, the slots are returned to the pool.

If a user resends a cancellation request to inflate the number of available slots, or releases another tenant's allocation, they can exceed quotas, disrupt jobs, or cause duplicate allocations. This lesson establishes rules to prevent those scenarios.

## 2. Distinguishing related operations

Do not lump every termination action into a single `delete allocation` operation.

| Operation | Meaning | Conditions to check |
|---|---|---|
| Cancel reservation | Cancel a reservation not yet put into use | Caller has permission to cancel; no job is using the reservation yet |
| Release allocation | Terminate the right of occupancy and return resources | State allows it; returned quantity is taken from authoritative data |
| Request release | Request to end resource usage | May only start the process of stopping the job; not yet guaranteed to return capacity |
| Expire reservation | Reservation time has elapsed | Due according to the authoritative clock; usage has not been confirmed |
| Revoke allocation | Forced revocation by the system or an administrator | Revocation permission; approval policy if applicable; mechanism to stop or disable the consumer |
| Refund | Refund money or restore a financial entitlement | Separate billing rules; not inferred directly from returning slots |
| Delete record | Delete allocation data per retention policy | Allocation has ended; no longer depended on for auditing, reconciliation, or retries |

For example, cancelling a running job may only transition the allocation to `RELEASE_PENDING`. The system must confirm that the job has stopped or no longer has access to the resource before transitioning to `RELEASED` and re-allocating the slots.

Returning slots also does not automatically erase usage history, issue a refund, or restore daily request-count limits. Each type of limit and entitlement requires its own rules.

## 3. Defining business invariants before writing the endpoint

A business invariant is a condition that must always hold true at committed transaction boundaries. To illustrate, assume the system does not overcommit and each pool has a fixed capacity `C`.

Let:

- `A` be the number of units immediately available for allocation.
- `H` be the number of units currently held in reservation.
- `U` be the number of units currently in use.
- `P` be the number of units pending release, not yet allowed to be re-allocated.

When every unit belongs to one of these four groups:

```text
C = A + H + U + P
A >= 0, H >= 0, U >= 0, P >= 0
```

If the system has faulty resources, resources under maintenance, multi-dimensional quotas, or allows overcommit, corresponding variables and rules must be added. Do not mechanically apply the equation of this simple model.

Key invariants for release:

| Invariant | Implementation consequence |
|---|---|
| Only a subject authorized on the allocation may release it | Check tenant, object, action, and context; do not check only a generic role |
| Released quantity does not exceed the occupied quantity | Read the quantity from the stored allocation; do not add using a client-supplied `quantity` |
| A portion of a resource can only be returned once | State transition and capacity update must be tied to the same transaction outcome |
| A terminated allocation does not resurrect due to retries | Old requests must not create a new usage session or alter a new allocation |
| Resources are only re-allocated once the old consumer has been disabled or stopped | The pending-release state must still hold capacity |
| Updates must not exceed physical capacity or authoritative quota | Check bounds inside the transaction; database constraints help detect violations |
| Resource returns must be traceable | Record actor, reason, before/after states, quantity, and transaction identifier |

For partial release, an additional invariant is required:

```text
0 <= released_quantity <= allocated_quantity
remaining_quantity = allocated_quantity - released_quantity
```

This is the cumulative quantity for the same allocation. Two partial release requests with the same quantity are not necessarily the same intent; therefore, comparing the quantity alone is insufficient to prevent duplication.

## 4. The state model must reflect when resources are truly free

A simple state machine for the slot pool example:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Reservation succeeded
    RESERVED --> ACTIVE: Usage start confirmed
    RESERVED --> RELEASED: Reservation cancelled
    RESERVED --> EXPIRED: Reservation expired
    ACTIVE --> RELEASE_PENDING: Stop request accepted
    RELEASE_PENDING --> RELEASED: Stop or access revocation confirmed
    RELEASE_PENDING --> RELEASE_PENDING: Outcome undetermined, awaiting reconciliation
    RELEASED --> [*]
    EXPIRED --> [*]
```

`RELEASED` and `EXPIRED` are terminal states in this model. To run the job again, a new allocation with a new identifier and usage generation must be created.

| Current state | Actor or event | Allowed outcome | Capacity impact |
|---|---|---|---|
| `RESERVED` | Owner cancels | `RELEASED` | Move `H` to `A` exactly once |
| `RESERVED` | Expiration processor | `EXPIRED` | Move `H` to `A` exactly once |
| `RESERVED` | Usage confirmed | `ACTIVE` | Move `H` to `U`, do not increase `A` |
| `ACTIVE` | Valid release request | `RELEASE_PENDING` | Move `U` to `P`, do not increase `A` yet |
| `RELEASE_PENDING` | Evidence that the consumer has stopped or been disabled | `RELEASED` | Move `P` to `A` exactly once |
| `RELEASE_PENDING` | Retry stop request | Keep unchanged | Do not return additional resources |
| `RELEASED` | Retry release | Return terminated outcome | Do not change capacity |
| `EXPIRED` | Late usage confirmation request | Reject | Do not restore usage rights |

Do not let the client send `status=RELEASED` to write directly to the entity. The client requests an action; the server decides which state transition is valid.

### Business conditions beyond state

Some allocations can only be revoked with approval, after a lock period expires, or once related obligations are completed. These conditions belong to the state-transition guards and must be checked on the server within an appropriate consistency boundary.

For example, if a critical resource pool requires a second person to approve revocation, the release endpoint must verify an approval record tied to the right allocation, the right action, and a still-valid version. Having an administrative role does not implicitly allow bypassing an approval workflow required by policy.

## 5. Object-level authorization and authoritative data

Suppose the API receives:

```http
POST /allocations/8d41.../release
Authorization: Bearer <token>
Idempotency-Key: <opaque-key>
Content-Type: application/json

{
  "reason": "USER_CANCELLED"
}
```

For a full release, the request does not need to contain `poolId`, `tenantId`, `ownerId`, `quantity`, `availableCapacity`, or the target state. The server retrieves those fields from the allocation and the verified authentication context.

The processing order should be explicit:

1. Authenticate identity and determine the active tenant from the authoritative context.
2. Look up the allocation within that tenant's scope.
3. Check permission to perform the action on the allocation—for example, the owner can cancel their own reservation, or an operator can revoke per policy.
4. Check the state and business guards against current data.
5. Execute the state transition and related updates according to the designed transaction mechanism.

If the API includes the tenant in the URL or header, that value is only a scope-selection hint; the server must still verify membership and action permission. Do not treat knowledge of a hard-to-guess `allocationId` as proof of ownership.

When receiving a callback from a worker or provider, verify the sender and match the exact allocation, external resource ID, execution run, and allocation generation. A callback with a valid signature can still be a stale notification from a previous run.

### Retries must also pass authorization checks

Do not return a response stored in the idempotency store before checking current identity and access permissions. If the caller's permissions have been revoked, an old idempotency key must not become a way to re-read sensitive data or continue executing the action.

## 6. Typical logic flaws

### 6.1. Returning resources using client-supplied data

Incorrect pseudocode:

```java
// Wrong: request data determines the pool and returned quantity.
poolRepository.incrementAvailable(request.poolId(), request.quantity());
allocationRepository.markReleased(request.allocationId());
```

A caller can switch the pool, send a quantity greater than what was reserved, send a negative number, or resend the request multiple times. Calling `markReleased` afterward does not undo the damage already done.

The fix is to read the pool and quantity from the authoritative allocation, check object-level authorization, and only return capacity when that very transaction wins the right to transition the allocation from an allowed state to a terminal state.

### 6.2. Checking and updating at two separate points in time

```text
Request A: read allocation = RESERVED
Request B: read allocation = RESERVED
Request A: available += quantity
Request B: available += quantity
Request A: status = RELEASED
Request B: status = RELEASED
```

The final state looks correct, but capacity has been incremented twice. This is a race condition between the check and the data mutation. Checking with an `if` statement in Java does not automatically create atomicity in the database.

### 6.3. Deleting the record before release completes

If the allocation is deleted immediately upon receiving the request, the worker may lose the information needed to stop the job, retries no longer have a basis to recognize the previous operation, and reconciliation cannot tell whether the resource has been returned or not.

Retain terminated records along with history in accordance with the retention policy. Data cleanup is a separate process that accounts for retry windows and referential relationships.

### 6.4. Returning quota immediately upon sending a stop command

Successfully sending a `stop` command does not prove the job has stopped. If the system increases available slots right then, a new allocation could use the same capacity while the old job is still running.

Use `RELEASE_PENDING` and only return capacity after obtaining sufficiently strong evidence per the resource model. If the result is unknown due to a timeout, keep the pending state and reconcile.

### 6.5. Using a single release flag to refund every kind of limit

A job that ran for ten minutes before being cancelled may have its occupied slots returned, but the consumed runtime must still be recorded. If release simultaneously erases the job-creation count or restores the entire usage budget, users can loop create–cancel cycles to bypass limits.

Distinguish at least three quantities: concurrent usage, cumulative usage, and request rate. Release only adjusts the quantities permitted by policy.

## 7. Release in a single database: transactions and conditional state transitions

The example below uses PostgreSQL syntax to illustrate **full cancellation of a `RESERVED` allocation**, when resources are still managed entirely within the same database. The example does not apply directly to an `ACTIVE` job that needs to be stopped in an external system.

Minimum fields:

```text
resource_pool(
    id, tenant_id, capacity, available
)

allocation(
    id, tenant_id, owner_id, pool_id, quantity,
    status, version, expires_at, released_at, released_by
)
```

Supporting constraints:

```sql
CHECK (capacity >= 0)
CHECK (available >= 0 AND available <= capacity)
CHECK (quantity > 0)
```

The first two `CHECK` constraints belong to the pool table, and the last `CHECK` belongs to the allocation table. A foreign key is also needed to ensure the allocation references a pool in the same tenant, for example via the key pair `(tenant_id, pool_id)` referencing `(tenant_id, id)`.

Per-row constraints do not automatically guarantee the sum equation between the pool and all allocations. Allocation, usage confirmation, expiration, and release flows must all follow the same consistency mechanism.

### Illustrative transaction

```sql
BEGIN;

-- tenant_id is taken from the verified context.
SELECT id, tenant_id, owner_id, pool_id, quantity, status, version
FROM allocation
WHERE tenant_id = :tenant_id AND id = :allocation_id
FOR UPDATE;

-- Here the application must check authorization and state on the locked row.
-- No row: handle per not-found/unauthorized policy.
-- RELEASED: return already-released result, do not run the capacity-return step.
-- Other than RESERVED or fails guards: reject, do not modify data.

UPDATE allocation
SET status = 'RELEASED',
    released_at = CURRENT_TIMESTAMP,
    released_by = :actor_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :allocation_id
  AND status = 'RESERVED'
  AND version = :locked_version;

-- The application must verify affected_rows = 1 before continuing.
-- pool_id and quantity below are taken from the locked allocation row.
UPDATE resource_pool
SET available = available + :locked_quantity
WHERE tenant_id = :tenant_id
  AND id = :locked_pool_id
  AND available <= capacity - :locked_quantity;

-- The application must verify affected_rows = 1.
-- Otherwise: raise an error to ROLLBACK the entire transaction and investigate the discrepancy.

-- Write audit and outbox, if applicable, in the same transaction.
COMMIT;
```

This is a transaction outline with control branches executed by the application, not a script that can be run as a single block while ignoring the checks in the comments. Any error before `COMMIT` must roll back both the state transition and the capacity update.

The boundary condition on the pool helps reject outcomes that exceed capacity. However, if the pool still has plenty of free space, an extra addition might not yet exceed `capacity`; therefore, the boundary condition does not replace protecting the state transition.

### Role of each mechanism

- `FOR UPDATE` serializes concurrent operations on the same allocation under the database's locking model.
- The `status` and `version` conditions make explicit the version and state transition the operation intends to perform.
- The transaction binds allocation state, capacity, audit, and outbox into a single commit or rollback outcome.
- Database constraints detect certain invalid states even when the application has bugs.

Conditional updates or optimistic locking can be used instead of pessimistic locking, but the number of updated rows must be checked and only the winning transaction may return capacity. There is no need to combine every locking type if one mechanism already satisfies the concurrency model.

Every flow that modifies the same data must use a consistent lock ordering. If a transaction touches multiple allocations or multiple pools, define a stable lock order to reduce deadlocks. When a transaction must be retried due to a deadlock or serialization conflict, retry with a bounded limit and preserve the original business intent.

### Java service skeleton

The following code is a transactional service-style outline; the repositories and policies are illustrative interfaces, not standalone runnable Java code:

```java
@Transactional
public ReleaseResult releaseReservation(Actor actor, UUID allocationId) {
    Allocation allocation = allocations.lockInTenant(
        actor.tenantId(), allocationId
    ).orElseThrow(NotFoundException::new);

    // Check authorization even before the branch that returns a result for repeated requests.
    policy.requireCanRelease(actor, allocation);

    if (allocation.status() == RELEASED) {
        return ReleaseResult.alreadyReleased(allocation.id());
    }
    if (allocation.status() != RESERVED) {
        throw new InvalidTransitionException();
    }
    policy.requireReleaseGuards(actor, allocation);

    int changed = allocations.markReleasedIfReserved(
        actor.tenantId(), allocation.id(), allocation.version(), actor.id()
    );
    if (changed != 1) {
        throw new ConcurrentAllocationChangeException();
    }

    int returned = pools.returnWithinCapacity(
        allocation.tenantId(), allocation.poolId(), allocation.quantity()
    );
    if (returned != 1) {
        throw new CapacityInvariantViolationException();
    }

    audit.recordRelease(actor, allocation);
    outbox.recordAllocationReleased(allocation);
    return ReleaseResult.released(allocation.id());
}
```

In a real implementation, transaction configuration must ensure that exceptions failing the operation trigger a rollback. The audit or outbox used in the example must participate in the same database transaction; network calls to other systems do not automatically join that transaction.

## 8. Idempotency: recognizing repeated intent and protecting business effects

A release operation is idempotent when re-executing the same intent does not return additional resources and creates no additional business effects. HTTP responses may differ—for example, the first indicates released and subsequent ones indicate the allocation has already ended—while the final state remains unchanged.

Two layers of protection must be distinguished:

1. **Per-allocation protection:** an atomic state transition ensures an allocation can only return capacity once, even when the caller deliberately uses different idempotency keys.
2. **Per-request protection:** an idempotency store recognizes retries of the same intent and can return the corresponding result when the client does not know whether the previous attempt succeeded.

Having only an `Idempotency-Key` without state-transition protection is insufficient. An attacker can send thousands of different keys for the same allocation.

### Designing the idempotency store

One design can use a uniqueness scope:

```text
(tenant_id, actor_id, operation, idempotency_key)
```

Each record also stores `allocation_id`, a canonicalized request payload fingerprint, processing status, result, and retention period. `operation` must be specific enough, such as `release-allocation:v1`.

| Scenario | Handling |
|---|---|
| New key, valid request | Claim processing right via an insert with a unique constraint |
| Same key, same intent already completed | After checking current authorization, return the corresponding result |
| Same key but different allocation or different partial-release quantity | Reject because the key is being reused for a different intent |
| Same key currently being processed | Return in-progress status or wait according to a bounded policy |
| Different key but allocation already released | Do not add back capacity; handle per terminal state |
| Idempotency store has expired the old key | Allocation state transition must still prevent adding capacity a second time |

If the allocation, idempotency store, and pool reside in the same database, commit the idempotency result together with the business change. If the store is separate, clearly design recovery when request state and business outcome diverge; do not treat a `processed=true` flag in a cache as the sole proof that release completed.

### Partial release

If an allocation holds ten slots and the user wants to return three slots, the request must explicitly specify a partial release operation. The server checks `0 < requested_quantity <= remaining_quantity` on data protected by locks or version conditions.

Each partial release intent should have a unique operation identifier within the allocation's scope. Two requests each returning three slots with two different identifiers can be two valid intents, totaling six slots. If they are retries of a single intent, they must use the same identifier and return three slots only once.

Within a single transaction, record the unique operation, reduce the remaining occupied quantity, and increase the available quantity accordingly. The allocation only transitions to a terminal state when the remaining quantity reaches zero and release conditions have been met.

## 9. When resources reside outside the database transaction

Virtual machines, containers, devices, leases, and third-party systems often cannot be modified atomically alongside the allocation table. Do not hold a database transaction open for the duration of an external stop-resource API call to simulate atomicity.

A suitable workflow for a running job:

1. In the first transaction, check authorization and guards, transition `ACTIVE` to `RELEASE_PENDING`, keep capacity occupied, and write a stop command to the outbox.
2. A worker picks up the command from the outbox and calls the resource system using a stable operation identifier if the receiver supports deduplication.
3. If the call times out, the worker verifies external state by resource identifier and execution run. Do not infer that a timeout means either success or failure.
4. Once there is evidence the resource is no longer used by the old consumer, the second transaction transitions the exact allocation from `RELEASE_PENDING` to `RELEASED`, returns capacity, and records the outcome event.
5. Duplicate notifications or requests pass through the state-transition condition and do not return additional resources.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Allocation API
    participant D as Database
    participant W as Release worker
    participant R as Resource runtime
    C->>A: Request release
    A->>D: Transaction: ACTIVE → RELEASE_PENDING + outbox
    D-->>A: Commit
    A-->>C: Request accepted, releasing
    W->>D: Fetch command from outbox
    W->>R: Stop exact resource and generation
    R-->>W: Confirm stopped or disabled
    W->>D: Transaction: RELEASE_PENDING → RELEASED + return capacity
    D-->>W: Commit
```

The outbox avoids losing commands when a transaction commits but the process crashes before sending the event. The outbox does not by itself make external APIs idempotent and does not guarantee exactly-once delivery. Workers must still handle the possibility of commands or events being delivered multiple times.

### Living old consumers: leases and fencing

Time-limited leases help detect expired usage rights, but a stalled process that wakes up again can continue operating with stale credentials. If the resource supports it, use a monotonically increasing fencing token or generation for each resource usage grant.

For example, the new grant has token `42`, while the old process holds token `41`. The component that actually enforces resource access must reject operations with the old token. Merely recording the token in the allocation table without checking it where operations execute does not block the old consumer.

When capacity can be returned depends on the enforcement mechanism: confirmed stop, effective revocation of access credentials, applied fencing, or an equivalently strong business condition. While unconfirmed, keep `RELEASE_PENDING` and trigger reconciliation per policy.

If release fails while the consumer is still active, do not automatically revert to `ACTIVE` as a generic undo operation. Actual state must be verified and transitions allowed only according to the defined state machine. Arbitrary state reversal can restore permissions that were already revoked.

## 10. Races that must be designed for in advance

### Release vs. usage confirmation

Two transactions both observe `RESERVED`: one wants to cancel, the other wants to start running. Only one state transition may win. If cancellation wins, confirmation must be rejected; if confirmation wins, the release request must go through the `ACTIVE` → `RELEASE_PENDING` flow instead of returning capacity as an unused reservation.

### Expiration vs. usage confirmation

The expiration job and the confirmation request must use the same deadline rule and the same state-transition protection mechanism. Use authoritative server time, typically database time for transaction conditions. Define the boundary clearly—for example, confirm only when authoritative time is strictly less than `expires_at`.

A reservation may still have state `RESERVED` past its deadline because the cleanup job has not run yet. The confirmation endpoint must check expiration itself; do not rely on the assumption that a background job has updated the state in time. For long transactions, understand what point in time the database time function represents to avoid accepting expired data.

### Stale callback vs. new allocation

The old job has finished and the physical resource has been assigned to a new allocation, but a late release callback arrives for the old one. The callback may only affect the allocation and generation it references; never look up the currently active resource solely by a reusable name and release that resource.

### Release vs. pool capacity adjustment

If an administrator lowers capacity while allocations still exist, the system must define a dedicated policy. It may reject reductions below the currently occupied amount, or use a model that records temporary over-limit capacity and blocks new allocations. Do not force every change into the formula `available = capacity - used` if the model also includes resource groups or maintenance states.

### Release vs. refund

A successful release followed by a failed refund does not mean the resource must be re-allocated. Record the two states separately and use an appropriate recovery process. If a release event triggers a refund, the financial consumer must deduplicate by business identifier; an allocation returning capacity only once is not enough to guarantee money is refunded only once.

## 11. Reconciliation, auditing, and recovery

A secure system still faces crashed processes, programming bugs, and inconsistent historical data. Reconciliation is needed to detect discrepancies instead of merely trusting that the endpoint returned an HTTP success code.

### What must the audit answer?

Record at a minimum:

- The allocation, pool, tenant, and resource quantity involved.
- The executing actor or service identity; the approver if required by the workflow.
- Action, normalized reason, before/after states, and version or generation.
- Operation ID or request ID to correlate retries, workers, and events.
- Acceptance timestamp, completion timestamp, and external execution result when applicable.

Do not record authentication tokens or secrets in the audit log. A user-entered free-text `reason` field cannot replace an authorization decision or an approval record.

### Metrics and reconciliation queries

Useful signals include the number of allocations stuck in `RELEASE_PENDING` too long, capacity update failures, rejected state transitions, retry rates, wrong-generation callbacks, and mismatches between capacity and still-occupied allocations.

Recomputing totals must rely on a snapshot or a sufficiently consistent synchronization mechanism. Reading the pool and then reading allocations at two different times while the system is still changing can produce false alerts or overwrite a valid value with a stale total.

When a discrepancy is detected, the remediation process must have dedicated permissions, check versions, and leave an audit trail. Avoid using a periodic job that blindly returns every allocation that looks old without checking actual state in the resource runtime.

A typical recovery loop for `RELEASE_PENDING`:

1. Claim processing ownership of the record via a lease or locking mechanism designed for workers.
2. Inspect the resource ID and generation; query the authoritative source.
3. If already stopped or disabled, attempt to complete the release via a conditional update.
4. If still running, retry the stop command per policy and rate limits.
5. If undetermined, keep capacity unavailable and escalate to operational handling after a configured threshold.

Retries require backoff, bounds, and observability. Even a properly authorized release endpoint can be used to cause load via repeated requests, so rate limiting per system policy is needed.

## 12. Testing logic attack scenarios

Tests must verify the allocation state, resource quantity, and external side effects. Checking only HTTP `200` or `409` will miss double-return bugs.

| Scenario | Required outcome |
|---|---|
| User A releases B's allocation | Rejected per policy; allocation and pool remain unchanged |
| User alters tenant in URL or header | Cannot escape the verified scope |
| Client injects `quantity`, `poolId`, or target state | Data is not used to determine returned quantity or target object; invalid fields may be rejected |
| Same request sent sequentially multiple times | Resource is returned only once |
| Multiple concurrent requests for the same allocation with different keys | Only one state transition succeeds in returning capacity |
| Same key used for a different allocation or different payload | Rejected because it is not the same intent |
| Key deleted due to expiration, then old release request reappears | Terminated allocation is not credited again |
| Caller's permission revoked after the first request | Retry must still pass current authorization checks |
| Release runs concurrently with usage confirmation | One transition wins; cannot both start running and return the same resource |
| Expiration job runs concurrently with release | Only one party returns the reservation to the pool |
| Confirmation arrives after `expires_at` before the job runs | Must not start using an expired reservation |
| `ACTIVE` allocation receives a release request | Available quantity does not increase without sufficient safety evidence |
| Stop command times out or callback never arrives | Keeps pending state; recovers via retry or reconciliation |
| Worker processes the same completion notification repeatedly | Does not return resources or trigger financial effects repeatedly |
| Valid callback belonging to an old generation | Does not affect the new allocation |
| Failure after updating allocation but before updating pool | Transaction rolls back; the two records do not commit out of sync |
| Failure after commit before client receives response | Retry recognizes already-executed state and does not return more capacity |
| Repeated partial release with the same operation ID | Reduces occupied quantity and returns to pool only once |
| Multiple competing partial releases exceeding remaining quantity | Total returned quantity does not exceed allocated quantity |

### Quantitative concurrency scenario

Initialize a pool with `capacity = 10`, `available = 7`, and exactly one reservation holding three slots. Send multiple concurrent cancellation requests for that reservation using different idempotency keys.

After all transactions complete:

```text
allocation.status = RELEASED
pool.available = 10
number of business effects returning three slots = 1
```

There may be multiple audit entries recording the attempts, but only one successful state transition and one resource-return effect. If capacity becomes `13`, the test must fail even if every response looks valid.

Concurrency tests require real concurrent connections or transactions and appropriate synchronization points to create interleaving. A sequential loop or a mock repository returning canned results does not prove behavior under database concurrency.

### Fault-recovery scenario

For a running allocation, kill the process at different points: after committing `RELEASE_PENDING`, after the runtime has stopped but before the worker records the result, and after committing `RELEASED` but before acknowledging message processing.

After restart and repeated processing, the allocation must reach a state consistent with the actual resource; capacity is returned only once. If the runtime has not yet confirmed the state, the system must show pending rather than reporting release success and re-allocating too early.

## 13. Design self-check questions

Before deploying allocation release, the development team should be able to answer:

1. In what units is the resource measured, which source is authoritative, and is overcommit allowed?
2. Which states may be released directly; which states must wait for stopping or approval?
3. Who may release whose allocation, in which tenant, and under what conditions?
4. Which transaction ensures only one party transitions the state and returns capacity?
5. How are retries with the same key, different keys, expired keys, and retries after permission loss handled?
6. When an external call has an unknown outcome, what prevents the resource from being re-allocated prematurely?
7. Could a stale callback mistakenly affect a new resource or allocation?
8. Could release accidentally refund usage budget, request counts, or money contrary to policy?
9. After a failure or process crash, what data does the system use to recover and reconcile?
10. Which tests prove correct state, correct capacity, and non-duplicated external effects?

A release design meets requirements when old usage rights terminate according to the rules, resources are returned in the right amount at the right time, and all retries only replay an already-permitted intent without creating additional entitlements.
