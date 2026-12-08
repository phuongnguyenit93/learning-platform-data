# Allocation expiration: Safely expiring resource holds

## 1. Business problem to protect

**Allocation expiration** is the mechanism for terminating rights to hold or use a resource when a system-defined point in time is reached. In this lesson, an allocation primarily refers to a **temporary resource hold**: holding seats, holding inventory, holding a participation slot, or reserving part of a quota while the user completes a flow.

For example, a store lets a customer hold two items for five minutes to check out. Once five minutes pass, the customer no longer has the right to confirm that hold; the resource must be reclaimed so others can use it. If the system only hides the checkout button or waits for a periodic job to delete the record, the customer can still call the API directly, replay old requests, or exploit gaps between scan runs.

In business logic security, the key question is:

> When a hold expires, which operations must become invalid, who is authorized to perform them, and how does the system reclaim the resource strictly once without over-allocating?

These principles also apply to task-worker leases or time-bounded access rights. However, stopping a running process in another system requires additional mechanisms; changing database state alone does not automatically revoke all external effects.

## 2. Separating three time concepts

A verifiable design must distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| Expiration deadline | The timestamp when a hold is no longer allowed to be confirmed | `expires_at = 10:05:00Z` |
| Decision time | Server timestamp read to decide the operation inside a transaction | API reads time after acquiring required data locks |
| Reclamation time | Timestamp when a transaction transitions to `EXPIRED` and returns resources to the pool | Worker executes at `10:05:03Z` |

Convention for this lesson:

~~~text
A hold is valid for confirmation when:
state == HELD AND decision_at < expires_at

At exact expires_at:
decision_at >= expires_at  =>  confirmation disallowed
~~~

The validity interval is half-open at the upper bound: reaching the exact deadline invalidates it. A `HELD` state in the database does not suffice to prove a hold is still unexpired, because the worker may not have reclaimed it yet.

In the illustrative model, a valid decision is made after acquiring all required locks and the transaction holds those locks until commit. A confirmation decided before the deadline may commit after the deadline if the transaction takes extra time. This contract must be stated explicitly. If the business requires completion before the deadline by another milestone, separate criteria must be designed; HTTP receipt time, decision time, and commit time cannot be assumed to be identical.

Do not use browser time or a `client_now` field as authority. Client-side time is only for display and user experience.

## 3. Typical abuse scenarios

### 3.1. Confirming in the gap before the next scan

A hold expires at 10:05:00, yet the worker only runs at 10:05:30. If the API only checks `state == HELD`, the customer gets thirty extra seconds beyond policy.

Countermeasure: every confirmation path must check both state and deadline using authoritative time.

### 3.2. Infinite renewal to hoard resources

A customer repeatedly calls `renew`, or switches accounts to create new holds. Even though each request is syntactically valid, others still cannot buy items or claim quota.

Countermeasure: limit total hold lifetime, hold count, resource quantity, and renewal budget; also evaluate post-expiration re-creation behavior.

### 3.3. Two workers reclaiming concurrently

Two workers both see an expired hold. Both add the quantity back to inventory, making available resources larger than reality.

Countermeasure: only the transaction that successfully performs the `HELD -> EXPIRED` transition may decrement held resource counts.

### 3.4. Confirmation racing against reclamation

One request transitions a hold to `CONFIRMED`, while a worker returns the resource for someone else. If the two operations lack a shared serialization mechanism, the same resource can be committed twice.

Countermeasure: lock and update state and resource counters within the same transaction.

### 3.5. Replaying messages or late callbacks

An old expiration message arrives after a hold was renewed; or a payment webhook arrives after the resource was granted to another customer.

Countermeasure: process against current state and version. A late event has no authority to resurrect a terminated hold.

## 4. Business invariants

Given a pool with total `capacity`, let:

- `held_units`: total units currently recorded in state `HELD`, including overdue holds not yet reclaimed.
- `committed_units`: total units committed by `CONFIRMED` allocations.
- `available_units = capacity - held_units - committed_units`.

Invariants to preserve:

~~~text
capacity >= 0
held_units >= 0
committed_units >= 0
held_units + committed_units <= capacity

held_units = SUM(units of allocations currently in state HELD)
committed_units = SUM(units of allocations currently in state CONFIRMED)
~~~

The two sum equalities assume the illustrative scope does not yet include fulfillment, refunds, or commitment completion. When adding those workflows, states and corresponding counter definitions must be extended.

Lifecycle invariants:

1. Only unexpired `HELD` allocations may be confirmed or renewed.
2. `EXPIRED` allocations may never return to `HELD` or `CONFIRMED`.
3. Each hold returns its units only once.
4. Renewal never increases held units; changing quantity is a separate operation with its own capacity check.
5. Every change affecting resources must follow the same concurrency rules.
6. Permissions to confirm, cancel, or renew must be checked on the exact object and tenant.
7. Retries must not create a new hold or alter deadlines beyond original intent.

**Validity and resource accounting are two separate concerns.** An overdue hold must be rejected for confirmation immediately, yet may still occupy `held_units` until the reclamation transaction commits. This design may temporarily report insufficient seats when workers lag, yet still preserves capacity.

Do not simultaneously compute availability by excluding all overdue records while keeping counters that include those records on other write paths. Two inconsistent calculations will cause over-allocation or false rejections.

## 5. State machine for a hold

~~~mermaid
stateDiagram-v2
    [*] --> HELD: Hold granted
    HELD --> HELD: Valid renewal
    HELD --> CONFIRMED: Confirmed before deadline
    HELD --> CANCELLED: Cancelled before deadline
    HELD --> EXPIRED: Due and reclaimed
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

In this lesson, if the cancel API encounters an already-overdue `HELD` allocation, the system records `EXPIRED` and returns the resources using the same reclamation function. As a result, the final state meaning does not depend on whether the user clicked cancel before or after the worker ran.

| Operation | Condition | Result |
| --- | --- | --- |
| Create hold | Sufficient resources, proper permissions and quota | Increment `held_units`, create `HELD` |
| Confirm | `HELD`, unexpired, proper permissions | Decrement `held_units`, increment `committed_units` |
| Renew | `HELD`, unexpired, within policy | Update deadline and version |
| Cancel before deadline | `HELD`, proper permissions | Decrement `held_units`, transition to `CANCELLED` |
| Reclaim | `HELD`, deadline reached | Decrement `held_units`, transition to `EXPIRED` |
| Retry on terminal state | Same recorded operation or terminal state | Return matching result, counters unchanged |

Never accept arbitrary `state`, `owner_id`, `tenant_id`, quota values, or `expires_at` from requests and write them straight onto the entity. The client sends intent; the server decides state transitions and deadlines.

## 6. Minimal data model

~~~text
resource_pool
  id
  tenant_id
  capacity
  held_units
  committed_units

allocation
  id
  tenant_id
  pool_id
  owner_id
  units
  state
  created_at
  expires_at
  max_hold_until
  generation
  version
~~~

Meaning of key fields:

- `expires_at`: current server-computed deadline.
- `max_hold_until`: absolute time ceiling, e.g., creation time plus fifteen minutes.
- `generation`: expiration schedule generation; incremented on successful renewal to detect stale schedule messages.
- `version`: version used for conditional updates or lost-update detection. Having a `version` column does not make operations safe automatically; write statements must actually use it when choosing version-based concurrency control.
- `owner_id`, `tenant_id`: object-level permission boundaries. Values checked against must derive from authenticated identity.

Idempotency and outbox tables can be added as needed. Idempotency keys should have a defined scope, such as `(tenant, actor, operation, key)`, alongside a parameter fingerprint and result reference.

At the database level, include constraints `units > 0`, non-negative counters, and `held_units + committed_units <= capacity`. Constraints on a pool row help catch bugs, but do not replace maintaining consistency between the sum of allocations and counters inside transactions.

Use data types storing absolute instants and standardize time exchange, typically UTC. Datetime strings without timezone easily cause drift across components.

## 7. Transactions and locking order

### 7.1. An easy-to-analyze implementation approach

With a relational database as the authoritative data source, all operations on a pool can be serialized using row locks:

1. Begin transaction.
2. Lock the pool row.
3. Lock the target hold and re-verify its relationship with the pool.
4. Check tenant, owner, and operation permissions.
5. Read authoritative time after acquiring all locks.
6. Check state, deadline, and policy.
7. Write state, counters, and outbox records if needed.
8. Commit, then return result or trigger external side effects via outbox.

All write paths must use the same order: create, confirm, renew, cancel, reclaim, and administrative operations. Across multiple pools, lock in a stable order—such as ascending by ID—before locking allocations.

Locking the pool first makes the illustrative design easy to prove, though it also limits concurrency on hot pools. Conditional updates or partitioned designs can be chosen when needed; invariants must still be re-proven.

Reading `pool_id` for routing before the transaction is only advisory. Inside the transaction, verify that the allocation belongs to the right pool and tenant; never trust client-supplied `pool_id` or `owner_id`.

### 7.2. Do not read time too early

Suppose a request reads the time at 10:04:59 and then waits five seconds for a lock. If after acquiring the lock it still uses the stale timestamp, a hold expiring at 10:05:00 could be wrongly confirmed.

Read the timestamp after acquiring all locks, then use that same value for the decision. In PostgreSQL, `CURRENT_TIMESTAMP` reflects transaction start time; `clock_timestamp()` reflects real wall-clock time at invocation. Therefore, the example below retrieves a `clock_timestamp()` value after acquiring locks.

Read the time value with a statement that actually executes after the locking statements, avoiding assumptions about when time expressions inside complex SQL queries are evaluated relative to lock waits.

This rule reduces bugs from lock waits, though it does not eliminate risks from misconfigured system clocks. The system needs a consistent time source, drift monitoring, and operational policies for clock anomalies.

## 8. Confirmation flow with expiration check

Below is Java pseudocode to illustrate transaction boundaries; repository methods and result types must be implemented by the application.

~~~java
ConfirmResult result = transaction.execute(() -> {
    Pool pool = poolRepository.lockForUpdate(tenantId, poolId);
    Allocation hold = allocationRepository.lockForUpdate(
        tenantId, poolId, allocationId
    );

    authorization.requireConfirm(principal, hold);

    // Run time query after acquiring all required locks.
    Instant decisionAt = databaseClock.readNow();

    if (hold.isConfirmed()) {
        return confirmationRepository.previousResultForSameIntent(
            hold, requestFingerprint
        );
    }

    if (!hold.isHeld()) {
        return ConfirmResult.closed(hold.state());
    }

    if (!decisionAt.isBefore(hold.expiresAt())) {
        hold.expire(decisionAt);
        pool.releaseHeld(hold.units());

        allocationRepository.save(hold);
        poolRepository.save(pool);
        outboxRepository.addExpired(hold);

        // Return result so transaction commits the reclamation.
        return ConfirmResult.expired();
    }

    hold.confirm(decisionAt);
    pool.moveHeldToCommitted(hold.units());

    allocationRepository.save(hold);
    poolRepository.save(pool);
    confirmationRepository.saveResult(hold, requestFingerprint);
    outboxRepository.addConfirmed(hold);

    return ConfirmResult.confirmed(hold.id());
});

// Map business result to HTTP after the transaction finishes.
return responseMapper.toHttp(result);
~~~

Points to uphold during implementation:

- Check permissions before returning cached results or modifying data. Knowing an allocation ID does not mean having permission.
- When returning an idempotent result for a prior confirmation, check matching intent: allocation, quantity, approval document, or related order details.
- A previously `CONFIRMED` allocation is not cancelled merely because its original hold deadline has passed. Hold expiration only governs transitions out of `HELD`.
- Persisting confirmation results and idempotency data must be atomic with the state transition.
- Database errors must roll back the transaction; never return success when writes fail.

**Rollback trap:** if the expired branch both writes reclamation and throws an exception that rolls back the transaction, the resources are not reclaimed as intended. You can choose to merely reject and let the worker reclaim later; if you choose to reclaim immediately in the API, you must commit that result before mapping it to a business error response.

Never call payment services or send emails while holding pool locks. Write to an outbox inside the transaction, process external side effects after commit, and ensure consumers tolerate duplicate messages.

## 9. Reclamation workers and safe duplicate handling

Workers typically find candidates via:

~~~sql
SELECT id, pool_id, tenant_id
FROM allocation
WHERE state = 'HELD'
  AND expires_at <= :scan_time
ORDER BY expires_at, id
LIMIT :batch_size;
~~~

This list is only a work hint. After the read, an allocation might already have been renewed, cancelled, or confirmed.

Process each candidate inside a transaction using the same lock order as the API:

~~~text
BEGIN

  lock pool
  lock allocation
  re-verify tenant and pool
  decision_at = read time after lock

  if state != HELD:
      COMMIT, do not reclaim

  if decision_at < current expires_at:
      COMMIT, not yet due

  transition HELD -> EXPIRED
  decrement pool.held_units by exact allocation.units
  write AllocationExpired event to outbox

COMMIT
~~~

Conditional updates can serve as an additional safeguard:

~~~sql
UPDATE allocation
SET state = 'EXPIRED',
    version = version + 1
WHERE id = :allocation_id
  AND tenant_id = :tenant_id
  AND pool_id = :pool_id
  AND state = 'HELD'
  AND expires_at <= :decision_at
RETURNING units;
~~~

Only when exactly one row is returned may `held_units` be decremented and the event recorded, all in the same transaction. If zero rows are affected, do not return resources.

Operational details directly affecting correctness:

- Workers run with scoped system privileges; do not turn a reclamation endpoint into an API allowing users to edit others' allocations.
- Indexes supporting state and deadline conditions assist batch scanning. Choose batch sizes to avoid holding locks for too long.
- If using row-locking during scan such as `SKIP LOCKED`, redesign to maintain consistent lock order. Do not lock allocation first and pool second while the API does the reverse.
- Multiple worker replicas may run; correctness comes from in-transaction checks, not from assuming only one worker exists.
- Retries after deadlocks or transient errors must rerun the entire transaction with fresh state and timestamps.

When confirmation wins the race, the worker sees `CONFIRMED` and does not return resources. When reclamation wins, confirmation sees `EXPIRED` and is rejected. No valid outcome can both commit and return the same resource quantity.

## 10. Renewal and occupancy caps

A sample policy:

~~~text
initial_hold = 5 minutes
max_total_lifetime = 15 minutes from created_at
max_renewals = 2
renewal_window = last 60 seconds before expires_at
~~~

These values are illustrative; actual choices must depend on payment flows, resource scarcity, and abuse risk.

To renew, the server must check inside a transaction:

1. The caller has permission on the allocation.
2. The allocation is still `HELD`.
3. `decision_at < expires_at`; expired holds cannot be rescued via `renew`.
4. Within the renewal window and remaining renewal budget.
5. New deadline does not exceed `max_hold_until` or resource limits.
6. New deadline is strictly greater than the current deadline; otherwise return an unchanged result and do not count it as a new renewal.

Example formula for extending from decision time:

~~~text
new_expires_at = min(
    decision_at + renewal_duration,
    max_hold_until,
    resource_booking_deadline
)
~~~

Another business flow might add duration onto the current deadline. Choose one policy explicitly, because the two approaches yield different results when clients call early or retry.

Successful renewal updates `expires_at`, increments `generation`, increments `version`, and records any required schedule/events in the same transaction.

Beyond per-allocation caps, limit concurrent hold quantities and re-creation behavior. If a customer keeps cancelling and creating anew, a fifteen-minute cap per hold will not stop continuous hoarding. Account- and organization-level quotas, rate limits, time-based hold budgets, or extra prerequisites for scarce resources can be applied.

Do not rely solely on IP address to identify ownership or unique quotas; many users can share one network, while abusers can change IPs.

## 11. Stale expiration messages and schedule generations

Suppose a hold has `generation = 3`, expiring at 10:05. After renewal, it has `generation = 4`, expiring at 10:10. A message created from the old schedule can still arrive at 10:05.

Messages should carry information such as:

~~~json
{
  "allocationId": "hold-842",
  "expectedGeneration": 3,
  "expectedExpiresAt": "2026-11-22T10:05:00Z"
}
~~~

Consumers must not treat this payload as an unconditional reclamation command. They must lock and read current state:

- If `generation` differs, the stale schedule message must not expire the new schedule.
- If the current deadline has not passed, do not reclaim; ensure the new schedule or scanner will handle it later.
- If the allocation is already terminal, treat as a no-op.
- If `generation` matches and deadline has passed, perform the state transition strictly once.

An alternative is treating every message merely as a wake-up signal and deciding entirely from current state and deadline. Both approaches require a reconciliation scanner to recover when messages are lost or systems go down.

`generation` helps identify stale schedules for a single allocation. It does not replace deadline checks, transaction locks, or fencing tokens against stale tasks on external resources.

## 12. Idempotency for creation, renewal, and confirmation

Retries are normal when network responses are lost. Each operation must prevent retries from becoming new business changes.

| Operation | Behavior on retry with same key and parameters | Risk if done wrong |
| --- | --- | --- |
| Create hold | Return already-created allocation | Each retry holds another share of resources |
| Renew | Return result of that renewal | Each retry extends deadline or consumes more budget |
| Confirm | Return committed confirmation result | Creates multiple orders or double-commits |
| Reclaim | Leave counters unchanged after first state transition | Returns resources multiple times |

If the same key is sent with different parameters, reject per API contract. Never allow an old key to be reused to alter allocation, quantity, or confirmation intent.

The unique key for idempotency must be enforced in the authoritative store. On new creation requests, inserting the key, creating the allocation, and incrementing counters must happen in the same transaction. If a unique key collision occurs under concurrency, roll back any new allocation work before reading and returning the existing result.

Idempotency does not freeze time. Retrying hold creation returns the old ID and old deadline; checking whether it is still valid requires reading current state. It does not automatically create a new hold after the old one expires.

Similarly, retrying an already-succeeded confirmation can return the old receipt even after the original hold deadline passed. If confirmation never committed and the hold has now expired, the retry must be rejected.

Idempotency record retention must cover the retry window supported by the system. Deleting keys too early can cause an old request to be interpreted as a new one.

## 13. Late payments and re-allocated resources

A common scenario:

1. Customer A holds seats until 10:05.
2. At 10:05, A's hold expires.
3. Worker reclaims; customer B holds or confirms the seats.
4. At 10:06, a webhook reports A's payment succeeded.

An authenticated webhook only proves the payment event per integration contract; it does not prove the seats still belong to A.

Handling must be chosen upfront:

- Attempt re-allocation via a new operation with full capacity checks and transaction.
- If re-allocation is impossible, route to refund, credit, or exception handling per policy.
- Persist payment outcomes and resource allocation outcomes separately for reconciliation.

Never transition `EXPIRED -> CONFIRMED` directly just because a callback carries a success status. Never revoke B's rights to cover up A's flow failure.

If the business allows a grace period while waiting for payment, explicitly model that waiting period and keep counting the resource in held capacity. A dedicated state with its own deadline and invariants can be used. Do not add a secret grace period solely inside the webhook handler.

If decisions rely on provider event timestamps rather than callback receipt time, define trusted event sources, replay protection, and hold policies while waiting. An old timestamp cannot magically recreate resources already granted to someone else.

## 14. TTL, caches, and lease boundaries

### 14.1. TTL does not replace business checks

Cache TTLs or automatic record deletion can assist cleanup, but should never be the sole condition allowing confirmation.

Common bugs:

- Cache still returns `HELD` even after the deadline passed.
- Cache evicts a key, making the server think resources are free while allocations remain committed in the database.
- Allocation records are deleted before returning counters or logging reclamation events.
- Components apply different time precisions or rounding rules.

Write paths must check state and deadline at the authoritative datastore. When reading caches for display, responses should include `server_time` and `expires_at` so clients render countdowns; those values still do not replace API-side checks.

Retain terminal records long enough for audit, idempotency, and reconciliation. History purging is a separate retention policy executed after related business obligations finish.

### 14.2. Expiration does not automatically halt stale processes

For worker or device resources, a process holding a lease may lose network, pause, and then resume after expiration. The server has already granted a new lease, yet the stale process still tries to write results.

This requires adding a **fencing token**: a monotonically increasing sequence number per grant on the same resource. The system receiving write commands must check the token atomically and reject stale tokens per designed protocol.

Tokens must be issued and verified within the shared resource's scope. A `generation` variable incrementing independently inside each allocation is insufficient to compare two different owners.

If the target system does not verify tokens or support an equivalent revocation mechanism, expiring a lease in the database alone cannot guarantee stale processes stop acting.

Across multiple regions or databases, you also cannot assume row locks in one place protect everywhere. You must define the allocation authority or coordination mechanism that preserves invariants.

## 15. Testing logic attack scenarios

Use controllable clocks in unit tests and deliberate synchronization mechanisms in transaction tests. Avoid relying primarily on `sleep`, as results easily depend on machine speed.

| Scenario | Result to prove |
| --- | --- |
| Confirm right before deadline | Succeeds if all other conditions are met |
| Confirm at exact deadline | Rejected; `committed_units` not incremented |
| Confirm after deadline before worker runs | Still rejected |
| Request starts before deadline but acquires lock after | Decides using post-lock timestamp, not stale timestamp |
| Two workers reclaim same allocation | `held_units` decremented only once |
| Concurrent confirm and reclaim | Only one terminal state transition wins |
| Concurrent renew and reclaim | Respects lock order and current deadline |
| Stale-generation message arrives after renewal | Does not terminate unexpired hold |
| Renew at exact deadline or after | Rejected, does not resurrect allocation |
| Retry renewal after lost response | Does not renew an extra time |
| Concurrent duplicate creation key | Only one allocation and one counter increment |
| Same key, changed allocation or quantity | Rejected |
| Altered `owner_id`, `tenant_id`, or ID in request | Does not bypass object-level permissions |
| Altered client clock or arbitrary `expires_at` | Does not alter server decision |
| Payment callback arrives after re-allocation | Does not double-confirm resources |
| Transaction fails after state update | Counters and state roll back together |
| Worker stops and restarts | Retries safely, gradually reclaims all overdue holds |
| Rapid cancel and re-create | Quotas and hold budgets enforced |

To test races, use two real connections/transactions:

~~~text
T1 locks pool and allocation
T2 starts competing operation, waits on lock

T1 reads decision_at, writes result and commits
T2 acquires lock, re-reads data and time, then decides

Verify final state, counters, receipts, and outbox
Repeat scenario with T1/T2 order reversed
~~~

For a one-unit pool, the final state can only match one of two branches:

~~~text
Confirmation wins:
  allocation.state = CONFIRMED
  held_units = 0
  committed_units = 1
  available_units = 0

Reclamation wins, no new allocation yet:
  allocation.state = EXPIRED
  held_units = 0
  committed_units = 0
  available_units = 1
~~~

Do not check only HTTP status codes. An API returning a proper error could still have wrongly incremented counters, emitted duplicate events, or triggered external side effects before rollback.

In randomized tests with many create, renew, cancel, confirm, and reclaim operations, re-check invariants after every committed sequence. This catches bugs that isolated single cases easily miss.

## 16. Observability and recovery

Useful signals:

- Count of `HELD` allocations past deadline not yet reclaimed.
- Reclamation lag: `expired_transition_at - expires_at`, by percentile and pool.
- Count of confirm/renew requests rejected due to expiration.
- Rate of stale messages or duplicate reclamations becoming no-ops.
- Lock wait counts, deadlocks, and transaction retries.
- Resource occupancy by account, organization, and re-creation loops.
- Drift between pool counters and allocation sums.

Rising worker lag is a resource availability incident; it must never become bonus validity time for customers.

Audit logs should record allocation ID, subject, operation, before/after state, current deadline, decision time, generation, and correlation ID. Limit sensitive data in logs.

Reconciliation must read a consistent data snapshot or coordinate locks; reading pool and allocations at two different instants while concurrent activity runs can raise false alerts. When discrepancies are found, repair via a controlled workflow, avoiding direct ad-hoc increments/decrements while live transactions modify the same data.

If a worker stops, restart by scanning overdue holds. If outbox items back up, keep replaying to idempotent consumers. The system must be recoverable from committed data, not dependent on an in-memory timer remaining alive.

## 17. Questions to answer before implementation

1. Does expiration govern holding rights, confirmation rights, or post-confirmation usage rights as well?
2. Is reaching the exact deadline rejected, and where is the decision timestamp obtained?
3. Which APIs, workers, callbacks, and admin actions can change state?
4. Do all write paths share the same locking rules or conditional updates?
5. Do counters include overdue holds not yet reclaimed?
6. Who is allowed to renew, how many times, and what is the maximum total duration?
7. Can retries or duplicate messages create extra resources or extend deadlines?
8. When late payment succeeds, under what policy does the system re-allocate or compensate?
9. If an old task keeps running after lease expiry, can the target system block stale rights?
10. What evidence proves state, counters, and external effects remain correct after failures?

A safe expiration mechanism combines decision-point time checks, non-resurrecting state machines, object-level permissions, resource-conserving transactions, and controlled duplicate handling. Reclamation workers return resources to use; timely confirmation rights must be protected directly in every business operation.
