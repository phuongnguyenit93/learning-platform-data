# Scarce resource claim: protecting the acquisition of scarce resources

## 1. Business problem

In the **Resource Allocation** chapter, a "claim" is the operation of requesting and having the system record the right to hold or use a limited portion of a resource. The resource may be seats for an event, meeting rooms, appointment slots, task execution quotas, virtual machines in a pool, or product inventory allocated for a sales launch.

Running example: an event has 100 seats. Customers can hold seats for 5 minutes to complete registration requirements, and then confirm. Each customer may occupy at most 4 seats, counting both held and confirmed seats.

An endpoint that only checks "seats available" and then writes data may work properly when one person operates sequentially, but fails when:

- Two requests read the same remaining seat count and both claim the last seat.
- One person creates multiple holds using different idempotency keys.
- A customer modifies `quantity`, `resourceId`, `tenantId`, or `claimId` to exceed the granted scope.
- A confirmation request and an expiration job process the same claim concurrently.
- A user resends a request after losing the response and the system deducts resources again.
- The client sends its own price, priority level, approved status, or a hold duration longer than policy allows.

This is a business rule protection problem: each API call may pass authentication and schema validation, yet the combination of operations violates allocation rights.

After this lesson, learners should be able to:

1. Write business invariants for holding, confirming, and returning resources.
2. Design a state machine with explicit state transition conditions.
3. Place permission checks, quota checks, and resource updates within a consistent boundary.
4. Handle concurrency, idempotency, and expiration without over-allocating capacity.
5. Test abuse scenarios rather than only testing the happy registration flow.

## 2. Identifying the resource and trust boundaries

Before choosing a lock or algorithm, you must answer: **what unit is being allocated?**

| Resource type | Unit to protect | Design consequence |
| --- | --- | --- |
| Unnumbered seats | Seat count of an event | A counter per event can be used |
| Numbered seats | A specific seat in an event | Each seat has at most one current owner |
| Meeting rooms | Room along with a time interval | Booked intervals must not overlap per policy |
| Task processing machines | An active slot | Access to the actual resource must be tied to the slot grant |
| Inventory | Product quantity at a warehouse | Must define when items are held, sold, and restocked |

A quantity counter is not enough to prove non-overlapping schedules. A lock on one event does not protect resources belonging to another event. The scope of the invariant must match the scope of the controlled data.

The server is the authority that decides:

- The tenant and the actor's identity from the authentication context.
- The customer or quota subject whom the actor is permitted to represent.
- Whether the resource is open for allocation.
- Valid quantity, quota limits, and priority levels.
- Hold duration, approval conditions, and confirmation conditions.
- Price or associated entitlements if the allocation is paid.

The client may propose a desired quantity and resource; that proposal is not yet an allocation decision. Hard-to-guess UUIDs, hidden buttons, or a UI that disallows selecting more than 4 seats are no substitute for server-side checks.

If staff can book on behalf of a customer, store **actor** (the person performing the action) separately from **subject** (the recipient of the resource). Operation permissions are based on the actor; business quotas are usually based on the subject. Using the actor for both could allow switching staff accounts to bypass the quota of the same customer.

## 3. Writing invariants before writing endpoints

Let:

- K be the capacity of a pool.
- H be the sum of `quantity` for claims currently in the `HELD` state.
- C be the sum of `quantity` for claims currently in the `CONFIRMED` state.
- A be the amount available for further allocation, with A = K − H − C.
- Q(s) be the total resources currently occupied by subject s within the quota scope.
- L(s) be the quota limit applicable to that subject.

The invariants that must hold after every committed transaction:

| Invariant | Meaning |
| --- | --- |
| K ≥ 0, H ≥ 0, C ≥ 0 | No negative capacity or counters |
| H + C ≤ K | Never allocate beyond capacity |
| `quantity` is a positive integer and bounded | Cannot increase resources with negative numbers or cause integer overflow |
| H and C match the sum of `quantity` of the corresponding claims | Counters never diverge from ownership records |
| Q(s) ≤ L(s) | A subject never exceeds the business quota |
| A claim only goes through allowed state transitions | Cannot re-confirm an expired or released claim |
| Every operation respects tenant and object-level permissions | Cannot confirm, cancel, or read someone else's claim |
| Same idempotency key and payload yield only one initial creation result | Retries do not generate additional usage rights |
| Each return state transition takes effect only once | Retries and workers do not create phantom capacity |
| Confirm only if still unexpired at decision time | Do not use stale data read before waiting for a lock |

In this model, H counts claims with state `HELD` in the database, including claims past `expires_at` that have not yet transitioned to `EXPIRED`. The passage of time does not automatically change the counter. The system may temporarily report fewer available seats than could be reclaimed; that is an availability issue to be handled via expiration reclamation.

You must not simultaneously exclude overdue claims from the availability calculation while keeping state-based counter updates without a consistent rule. Two divergent calculation methods easily lead to double-returning resources.

Quota scope must also be clear. "At most 4 seats per customer for an event" differs from "at most 4 holds per minute" and "at most 4 seats purchased across the entire campaign". A quota must specify the time window, resource, and which states are counted.

## 4. State machine of a claim

| State | Occupies resources? | Interpretation |
| --- | --- | --- |
| HELD | Yes, in H | Temporarily held, awaiting confirmation conditions |
| CONFIRMED | Yes, in C | Official usage rights granted |
| RELEASED | No | Voluntarily returned hold while still valid |
| EXPIRED | No | Reclaimed overdue hold |
| CANCELLED | No, if policy allows seat refund | Cancelled confirmed right and returned seats |

~~~mermaid
stateDiagram-v2
    [*] --> HELD: Seat granted
    HELD --> CONFIRMED: Conditions met and unexpired
    HELD --> RELEASED: Voluntarily returned while valid
    HELD --> EXPIRED: Due and reclaimed
    CONFIRMED --> CANCELLED: Cancellation and refund allowed
~~~

The diagram has no `EXPIRED → CONFIRMED` edge. An expired claim must create a new request if it wants to request seats again. Changing the `status` field directly from a request is not a valid business operation.

In the event example, `CANCELLED` is only used when cancellation actually makes the seats available for resale. For delivered goods, used appointment slots, or consumed resources that cannot be returned, do not mechanically copy this transition.

Time rules:

- Confirmation is allowed when t < `expires_at`.
- Expiration applies when t ≥ `expires_at`.
- t is taken from the authoritative server-side time source.
- The decision timestamp is taken after acquiring the required locks.

Do not use `<=` or `>=` for both conditions; if both confirmation and expiration are valid at exact `expires_at`, the business boundary becomes contradictory.

State and time are two distinct conditions. A claim can still carry state `HELD` while already past its deadline, so checking `state = HELD` alone is insufficient.

## 5. Minimal storage model

The example uses a relational database as the final source of truth for a pool. This is illustrative SQL; timestamp types, how wall-clock time is read, and parameter syntax must be chosen according to the DBMS.

~~~sql
CREATE TABLE resource_pool (
    tenant_id      VARCHAR(64)  NOT NULL,
    resource_id    VARCHAR(64)  NOT NULL,
    capacity_qty   BIGINT       NOT NULL,
    held_qty       BIGINT       NOT NULL DEFAULT 0,
    confirmed_qty  BIGINT       NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, resource_id),
    CHECK (capacity_qty >= 0),
    CHECK (held_qty >= 0),
    CHECK (confirmed_qty >= 0),
    CHECK (held_qty + confirmed_qty <= capacity_qty)
);

CREATE TABLE resource_claim (
    tenant_id      VARCHAR(64)  NOT NULL,
    claim_id       VARCHAR(64)  NOT NULL,
    resource_id    VARCHAR(64)  NOT NULL,
    subject_id     VARCHAR(64)  NOT NULL,
    quantity       BIGINT       NOT NULL,
    state          VARCHAR(16)  NOT NULL,
    expires_at     TIMESTAMP    NOT NULL,
    version        BIGINT       NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, claim_id),
    FOREIGN KEY (tenant_id, resource_id)
        REFERENCES resource_pool (tenant_id, resource_id),
    CHECK (quantity > 0),
    CHECK (state IN (
        'HELD', 'CONFIRMED', 'RELEASED', 'EXPIRED', 'CANCELLED'
    ))
);
~~~

Constraints block part of invalid data, but do not prove that the sum of `quantity` in `resource_claim` equals the counters in `resource_pool`. Application transactions must maintain that relationship; reconciliation helps detect discrepancies.

A complete system also needs:

- Quota data scoped correctly by tenant, subject, and business scope.
- Idempotency records with a unique key and request fingerprint.
- Sales launch policies, confirmation conditions, delegation permissions, and audit milestones.
- Indexes supporting lookup of expired `HELD` claims and queries by subject.
- Conventions on timezone, precision, and timestamp type mapping.

The idempotency key does not replace `claim_id`. One value identifies the call so the creation result can be retrieved; `claim_id` identifies the object in subsequent operations.

If the resource is individual specific seats, there should be a current-state record per seat, with a unique key by tenant, event, and seat code. Transitioning a seat from vacant to owned must be an atomic conditional update. History may contain many terminated holds, but each seat has only one current owner.

## 6. Why "check-then-write" gets exploited

The following conceptual code is unsafe if the steps lack a shared synchronization mechanism:

~~~text
available = readAvailable(resourceId)
if available >= requestedQuantity:
    insertClaim(requestedQuantity)
    decreaseAvailable(requestedQuantity)
~~~

When only one seat remains:

| Time | Request A | Request B |
| --- | --- | --- |
| 1 | Read available = 1 | |
| 2 | | Read available = 1 |
| 3 | Create claim for one seat | |
| 4 | | Create claim for one seat |
| 5 | Write counter based on read value | |
| 6 | | Write counter based on read value |

Two claims can appear for one seat, even though the final counter still shows no seats left. Checking only for non-negative counters misses the discrepancy between ownership and quantity.

Wrapping statements in a transaction without choosing an appropriate concurrency control mechanism is also insufficient. A decision point is needed where competing requests cannot both pass based on stale data.

| Mechanism | Condition for proper protection |
| --- | --- |
| `SELECT ... FOR UPDATE` | All flows modifying the pool must follow the same locking protocol |
| Conditional `UPDATE` checking remaining capacity | Check updated row count and insert claim in the same transaction |
| Optimistic locking with `version` | Every related write checks `version`; handle retries on conflict |
| Isolation detecting serialization conflicts | Understand DBMS behavior and retry the entire aborted transaction |
| Unique constraint for a specific slot | Represent strictly one current owner per slot |

Do not rely on `synchronized` within a single Java process as the sole guarantee when there are multiple instances, workers, or other write paths.

## 7. Creating a claim in a single transaction

### 7.1. Order of operations

1. Authenticate the actor, determine the tenant and the subject allowed to be represented.
2. Validate that `quantity` is a positive integer and does not exceed the single-request limit.
3. Canonicalize business payload and compute the fingerprint for idempotency.
4. Begin transaction, acquire the idempotency lock or return the existing result.
5. Lock the target pool.
6. Lock the subject's quota data.
7. Re-check object-level permissions and conditions that must be consistent with the allocation decision.
8. Read authoritative time after acquiring locks, compute `expires_at` per server policy.
9. Check and increment quota, conditionally increment H, insert `HELD` claim.
10. Record the idempotency result and commit.
11. Return response after successful commit.

In this single-database model, quota, pool, claim, and the idempotency result of a successful creation must commit together or roll back together.

If permissions or approval conditions reside in data that can change concurrently, protect that data as well—for instance by locking the relevant row or checking version on write. Simply reading permissions inside a transaction does not guarantee they did not change right before commit.

### 7.2. Capacity update portion

The SQL below illustrates only the pool and claim portion after handling idempotency, permissions, and quota. Tenant, subject, `claim_id`, and `expires_at` are all determined or verified by the server.

~~~sql
BEGIN;

SELECT capacity_qty, held_qty, confirmed_qty
FROM resource_pool
WHERE tenant_id = :tenant_id
  AND resource_id = :resource_id
FOR UPDATE;

UPDATE resource_pool
SET held_qty = held_qty + :quantity
WHERE tenant_id = :tenant_id
  AND resource_id = :resource_id
  AND capacity_qty - held_qty - confirmed_qty >= :quantity;

-- Only proceed if UPDATE affected exactly one row.
-- If capacity is insufficient, do not INSERT claim.

INSERT INTO resource_claim (
    tenant_id, claim_id, resource_id, subject_id,
    quantity, state, expires_at, version
)
VALUES (
    :tenant_id, :claim_id, :resource_id, :subject_id,
    :quantity, 'HELD', :expires_at, 0
);

-- Quota and idempotency result belong to the same transaction.
COMMIT;
~~~

A locking `SELECT` serializes decisions on the pool. The condition inside `UPDATE` directly protects incrementing the held quantity. If `INSERT` fails, the transaction must roll back the counter increment as well.

In the abbreviated SQL, insufficient capacity can end with a rollback. If you want to persist and replay a business rejection result, you need an explicit transaction branch: if neither quota nor pool has been modified yet, the rejection result can be written and committed. If partial changes were made, they must be undone using an appropriate transaction mechanism before saving the result. Never commit a rejection result while leaving resources deducted.

### 7.3. Java service structure illustration

This is Java-style pseudocode; `tx`, `idem`, `pools`, `quotas`, and `claims` represent data access layers, not out-of-the-box libraries.

~~~java
ClaimResult claim(AuthContext auth, ClaimCommand cmd) {
    Subject subject = authorization.resolveSubject(auth, cmd.subjectId());
    long quantity = policy.validateQuantity(cmd.quantity());
    String fingerprint = canonicalFingerprint(
        auth.tenantId(), subject.id(), cmd.resourceId(), quantity
    );

    return tx.required(connection -> {
        IdempotencyDecision decision = idem.acquire(
            connection, auth, "CREATE_CLAIM",
            cmd.idempotencyKey(), fingerprint
        );

        if (decision.hasResult()) {
            return decision.originalResult();
        }

        Pool pool = pools.lock(
            connection, auth.tenantId(), cmd.resourceId()
        );
        Quota quota = quotas.lock(
            connection, auth.tenantId(), subject.id(), pool.quotaScope()
        );

        authorization.checkClaimPermission(connection, auth, subject, pool);
        policy.checkEligibility(connection, subject, pool);
        quota.requireRoom(quantity);

        Instant decisionTime = clock.readDatabaseWallClock(connection);
        Instant expiresAt = policy.expiryFrom(decisionTime, pool);

        if (pools.reserveIfAvailable(connection, pool, quantity) != 1) {
            throw new InsufficientCapacity();
        }

        quotas.increase(connection, quota, quantity);
        Claim created = claims.insertHeld(
            connection, auth.tenantId(), subject.id(),
            pool.id(), quantity, expiresAt
        );

        ClaimResult result = ClaimResult.created(created);
        idem.complete(connection, decision, result);
        return result;
    });
}
~~~

Accompanying conditions:

- All internal calls use the same connection and transaction.
- `tx.required` returns the success result outward only after commit.
- The insufficient capacity error in the Java example causes a rollback and does not save a rejection result.
- `readDatabaseWallClock` must read the time when called, after waiting for locks. Do not assume an expression returning the transaction start time has the same semantics.
- `quantity` must be bounded before arithmetic additions. `BIGINT` or `long` does not replace range validation.
- TTL is determined by the server based on the hold type the subject is permitted to use.
- Do not make slow network service calls while holding pool locks.

When using a transaction management framework, verify the actual transaction boundaries, method call paths, and rollback rules. A single annotation alone does not prove all changes share the same transaction.

## 8. Confirmation, release, and expiration

### 8.1. Shared locking protocol

Creation, confirmation, release, expiration, and cancellation flows must share a consistent locking order. For example:

1. The operation's idempotency record, if any.
2. Pools in sorted key order.
3. Quota rows in sorted key order.
4. Claims in sorted key order.

When looking up `claim_id` to find the pool and subject, routing data may be read beforehand if those fields are immutable after creation. After acquiring all locks, re-read current state and verify permissions before deciding.

Do not lock the claim first in the expiration worker while locking the pool first in the confirmation API. Do not acquire a new pool lock after already locking quota if the protocol dictates all pools must be locked first. Consistent ordering reduces deadlock risk; the application must still handle deadlocks or conflicts with bounded retries.

### 8.2. Confirmation

Inside the transaction:

1. Lock the right pool, required quota, and claim.
2. Verify tenant, subject, operation permissions, and approval conditions.
3. Read authoritative time t after acquiring locks.
4. If claim is `HELD` and t < `expires_at`, transition to `CONFIRMED`.
5. Decrease H and increase C by the same `quantity`.
6. Record proof of confirmation conditions per business requirements and commit.

H + C remains unchanged, so confirmation is not an additional allocation. If quota counts both `HELD` and `CONFIRMED`, the subject's total quota usage is also unchanged.

If the claim is already `CONFIRMED`, repeated responses must represent the confirmed state and must not increment C again. If the claim is `EXPIRED`, `RELEASED`, or `CANCELLED`, do not restore the old right.

If already overdue while still `HELD`, the transaction may transition it to `EXPIRED`, return the resources, and then return a "cannot confirm" result. This branch must commit the reclamation before returning the business error. Throwing an exception that rolls back the entire transaction would undo the resource return just performed.

A request that arrives before the deadline but waits on a lock until after the deadline does not automatically get confirmed. The unexpired condition must be evaluated once exclusive decision rights over the claim are held.

### 8.3. Voluntary release and expiration reclamation

Voluntarily releasing while unexpired performs the `HELD → RELEASED` transition. If already overdue, it can be normalized to `HELD → EXPIRED`. Both decrease H and the occupied quota accordingly.

A worker can find candidates with a lightweight query:

~~~sql
SELECT tenant_id, claim_id, resource_id, subject_id
FROM resource_claim
WHERE state = 'HELD'
  AND expires_at <= :candidate_scan_time;
~~~

This is only a candidate list. When processing each claim, the worker must open a transaction, acquire locks following the same protocol, and re-check `state` and `expires_at` using the current decision time. The claim may have already been confirmed, released, or renewed before the worker acquired the lock.

~~~sql
UPDATE resource_claim
SET state = 'EXPIRED',
    version = version + 1
WHERE tenant_id = :tenant_id
  AND claim_id = :claim_id
  AND state = 'HELD'
  AND expires_at <= :decision_time;
~~~

Only when the statement affects exactly one row may H and quota be decremented by the `quantity` read under lock. All changes happen in the same transaction; if counter checks fail, roll back and record a consistency error for investigation.

Do not decrement counters based on stale scan data. Two workers may see the same candidate, but only one `HELD → EXPIRED` transition is allowed to return resources.

### 8.4. Confirmation racing against expiration

Two valid outcomes:

- Confirmation acquires the lock, checks that it is still unexpired, and commits `CONFIRMED`; the worker re-reads and skips the claim.
- The worker transitions the overdue claim to `EXPIRED` and commits; subsequent confirmation is rejected.

If confirmation acquires the lock after `expires_at`, it must not succeed simply because the worker has not run yet. Worker schedule determines how fast reclamation occurs, not the validity of confirmation rights.

## 9. Idempotency and anti-hoarding

### 9.1. Handling retried requests

The idempotency key must be bound at least to the tenant, authenticated caller identity, operation type, and client-supplied key.

The payload fingerprint includes the subject, resource, `quantity`, and options affecting the outcome. If the client selects an identified quote, that identifier must also be part of the bound payload and verified by the server for validity.

| Scenario | Behavior |
| --- | --- |
| New key | Execute at most one effective creation |
| Same key, same payload, result exists | Return stored initial creation result |
| Same key, different payload | Reject conflict |
| Same key, first attempt in progress | Bounded wait or return in-progress status |
| Creation transaction rolled back | Leave no partial claim or deducted resources |

A unique constraint is needed in the idempotency store so two instances do not both "miss the key" and create two claims. In a single-transaction model, the record and completion result are committed together with the claim; do not commit an indefinite in-progress status without a recovery mechanism.

Lost-response example:

1. Claim creation transaction succeeds.
2. Server loses connection before the client receives `claim_id`.
3. Client resends with the same key.
4. Server returns the created `claim_id`, without deducting additional seats.

The replayed response describes the initial creation outcome. The claim may have expired or been cancelled afterward. The API should provide a way to read current state; replaying an old response does not imply the right is still valid.

Idempotency record retention must match the supported retry window. Deleting keys after 30 seconds while allowing 5-minute retries may cause late retries to be treated as new requests. The API contract must specify this limit.

### 9.2. Multiple keys can still exhaust capacity

Idempotency does not stop a customer from sending 1,000 requests with 1,000 keys. Additional policies are required:

- Per-subject quota, counting `HELD` and `CONFIRMED` as defined.
- Limits on quantity and number of active holds.
- Maximum hold duration and renewal policy.
- Eligibility conditions to receive resources.
- Rate limits on creating, cancelling, and recreating.
- Multi-identity abuse controls according to product assurance requirements.

Quota must be checked and updated atomically. If two requests both see the subject holding 3 out of a limit of 4 and each holds 1 more, the invariant is still broken even if the pool has plenty of capacity left.

Rate limits throttle request rate. Quotas limit currently occupied volume or total granted rights within scope. Requests-per-minute limits do not replace seat count limits.

IP addresses and devices are supporting signals: many legitimate users may share a network, while abusers can switch addresses. Do not use IP as the sole definition of a subject.

## 10. TTL, renewal, and fairness

### 10.1. Expiration reflecting occupancy cost

Too long a TTL lets resources be held without completion; too short a TTL causes legitimate users to lose rights while fulfilling required steps.

Need to define:

- Default hold duration.
- Maximum hold duration measured from initial creation.
- Number of renewals and conditions for renewal.
- Whether renewal is allowed after expiration; this example disallows it.
- Behavior during payment or waiting for external approval.

If every call sets `expires_at = now + TTL`, the client can renew indefinitely. A cap based on `created_at` or a server-managed absolute deadline is required.

Renewal must check permissions, state, and time inside a transaction. A worker that picked candidates must re-read `expires_at` after acquiring the lock.

### 10.2. Reclamation keeping pace with real load

You can combine small-batch background workers, reclamation on accessing overdue claims, and bounded reclamation when the pool runs low on capacity.

If reclaiming claims across multiple subjects, maintain the prescribed locking order. Do not open overly large transactions or arbitrarily lock additional subjects' quotas after already passing the claim-locking step.

Slow workers keep resources held longer in terms of counters. Reliable reclamation and latency monitoring are needed; do not bypass capacity checks to compensate for workers.

### 10.3. Queues and priority levels

First-come, first-served allocation needs to define where "first-come" happens: HTTP receipt, queue entry, or transaction decision time. Database lock acquisition order does not automatically guarantee fairness by button-click time.

If using a queue:

- Tickets and priority levels are issued and verified by the server.
- Clients must not self-escalate priority or reuse consumed tickets.
- Queue abandonment, expiration, and retry rules must be explicit.
- Users called from the queue must still pass the final capacity check.

Capacity preservation and fairness are two separate design goals. Over-allocation prevention can be completely correct while still letting a group of bots repeatedly win all seats.

## 11. Object-level permissions and approval conditions

Every read, confirm, release, renew, or cancel endpoint must check:

~~~text
Which tenant does the actor belong to?
Is the actor allowed to operate on behalf of this subject?
Does the claim belong to the right tenant and allowed subject?
Is the operation valid for the current state?
Does the approval or payment proof match this specific claim?
~~~

Do not load a claim by `claim_id` and assume whoever knows the ID is allowed to operate on it. Queries must be tenant-scoped; policies verify the subject or delegated management rights.

Approval evidence must be bound to the approved content. If a manager approves 1 seat for customer A, the client must not change `quantity` to 4 or transfer that right to customer B and confirm.

If there is a price, the server looks up the valid price or quote, computes the total amount, and verifies the link between payment and claim. A lower price or a `paid = true` flag from the client is insufficient.

When approved content changes, either keep claim content immutable or increment a version and require re-approval of the new version.

Logs should show who granted, confirmed, cancelled, under what authority, and which policy version. This helps detect API paths that allow bypassing a mandatory step.

## 12. Payments and external services

The allocation database cannot automatically commit atomically alongside a payment gateway over ordinary HTTP.

Do not hold pool locks during network calls assuming every failure can be rolled back. A payment can succeed even if the application times out and the local transaction aborts.

A possible model:

1. Create a `HELD` claim with necessary data and an outbox event in a local transaction.
2. After commit, process payment or approval with appropriate idempotency.
3. Verify the result source and accurately match payment, claim, quantity, amount, and version.
4. Transition state per business policy.

There must be a branch when payment arrives after the claim expires:

- If policy allows, attempt re-allocation via a new decision with full capacity checks.
- Or refund / handle compensation according to policy.

Do not resurrect `EXPIRED` and increment C directly when the resource has already been granted to someone else.

If rights must be guaranteed during payment, model the occupancy state and duration explicitly. An intermediate state still belongs to the capacity calculation; renaming it `PAYMENT_PENDING` does not remove the occupied quantity from the invariant.

With multiple services, clearly choose the authority for resource allocation. A standalone distributed lock does not replace persisting decisions and durable retry handling.

## 13. Fencing when rights are used outside the database

For event seats, the claim itself may be the right to protect. For task slots or VMs, a worker also accesses the real resource after being granted.

Scenario:

1. Worker A holds a slot and starts processing.
2. A hangs or loses connection; the lease expires.
3. The system grants the same slot to B.
4. A resumes and continues writing data.

Reclaiming the claim may not stop A. A fencing token can be used when the old owner must be prevented from causing further side effects:

- Each re-allocation of the same resource or slot has a monotonically increasing generation.
- The worker sends the token when operating on the target resource.
- The receiver checks atomically and rejects stale generations.

A version incrementing independently per new claim is not automatically a slot fencing token. If claims A and B both start at version 0, you cannot tell who was granted later. Tokens must increment per specific resource from which stale owners must be fenced out.

Fencing works only when the receiver actually checks the token and retains generation state. It does not replace authentication, deadline checks, or job cancellation mechanisms. If the target resource does not support fencing, another mechanism must isolate or revoke the old right before re-allocating.

## 14. Testing logic attack scenarios

Both API results and committed database data must be observed. HTTP 200 or 409 alone does not prove resources are conserved.

| Scenario | How to execute | What must be asserted |
| --- | --- | --- |
| Contention for last seat | Two connections simultaneously request 1 seat when K = 1 | Only one valid claim; H + C = 1 |
| Multiple concurrent requests | Total requested `quantity` exceeds K | Granted amount never exceeds K |
| Retry after lost response | Commit then drop response, resend same key | Same `claim_id`, H not incremented again |
| Duplicate key, different payload | Change `quantity` or `subject`, keep key | Conflict rejected, data unchanged |
| Multiple keys bypassing quota | Same subject sends concurrent requests with different keys | Total within scope does not exceed L |
| Invalid `quantity` | 0, negative, huge, decimal | Rejected before altering data |
| Wrong object permission | Switch to another user's `claim_id` | No sensitive data read or rights modified |
| Wrong tenant | Use another tenant's `resource_id` | No impact on out-of-scope resources |
| Confirmation racing expiration | Two transactions process same claim | One state transition wins; counters match |
| Exact time boundary | Decision at t = `expires_at` | Confirmation rejected |
| Lock wait past deadline | Block confirmation until overdue | Does not use timestamp read before waiting |
| Repeated worker execution | Two workers reclaim the same claim | H and quota decremented only once |
| Stale expiration candidate | Renew after scan, before worker locks | Worker does not reclaim unexpired claim |
| Repeated confirm or release | Call again after success | Counters not changed a second time |
| Mid-transaction failure | Error after incrementing H, before INSERT or commit | No partial changes saved |
| Late payment arrival | Deliver result after `EXPIRED` | Do not resurrect right; compensate per policy |
| Capacity reduction | Set K smaller than H + C | Reject or follow explicit reclamation workflow |
| Old lease holder returns | A uses old token after slot granted to B | Receiver rejects A if fencing is used |

Organizing concurrency tests:

1. Use multiple real transactions and connections against the target DBMS.
2. Use barriers or coordination mechanisms to hit exact contention points.
3. Deliberately hold and release locks per scenario.
4. Collect all results, including deadlocks, timeouts, and retries.
5. Re-query committed data to verify invariants.

Do not use only mock repositories or random sleeps and conclude there is no race condition. Sleep may fail to produce the interleaving that triggers the bug. Test clocks must accurately reflect decisions made after lock acquisition.

Reconciliation checks:

~~~text
held_qty
    = SUM(quantity of claims with state HELD)

confirmed_qty
    = SUM(quantity of claims with state CONFIRMED)

held_qty + confirmed_qty <= capacity_qty

quota_used(subject, scope)
    = SUM(quantity of claims counted by quota policy)
~~~

Reconciliation requires a consistent snapshot or appropriate synchronization. Reading counters before a commit and the claim list after commit can produce false discrepancies.

In this model, `SUM` for `HELD` does not filter by `expires_at`. Only when a transaction transitions to `EXPIRED` do the claim set and counter change together.

## 15. Observability and handling discrepancies

Things worth monitoring:

- Success rate, insufficient capacity, quota exceeded, and permission denials.
- Lock wait time, deadlocks, retries, and queue depth.
- Count of overdue `HELD` claims not yet reclaimed, held volume, and reclamation lag.
- Create-then-cancel, renewal, and expiration patterns by cohort.
- Idempotency replays and same-key payload conflicts.
- Discrepancies between counters, claim sums, and quotas.
- Late confirmations or operations rejected due to stale fencing tokens.

Audit logs can include `claim_id`, `resource_id`, tenant, actor, subject, before/after state, `quantity`, decision timestamp, and denial reason, with appropriate log access controls. Do not log authentication tokens or sensitive payment data.

Do not use individual `claim_id` or `subject_id` values as unbounded metric labels. Aggregated metrics serve operations; access-controlled logs serve specific object investigations.

If counters diverge from claim data, do not manually reset available capacity while the system is still allocating seats. You must control related write paths, identify the authoritative data source, repair in a coordinated way, and keep an audit trail. Fixing counters while ignoring claims that hold real rights can lead to additional over-capacity allocations.

## 16. Designs prone to rule violations

| Design | Issue | Better alternative |
| --- | --- | --- |
| Frontend disables button after one click | Direct requests can still be sent | Idempotency and server-side checks |
| Read balance then write computed number | Two requests use stale data | Locking or conditional updates |
| Rate-limit requests only | Many small requests still take all seats | Volume- and subject-based quota |
| Allocate in Redis, write claim in separate DB | Failures can cause the two stores to diverge | Single authoritative decision point and consistent protocol |
| Add seats on TTL expiry without checking state | Repeated workers return seats multiple times | Conditional state transition in the same transaction |
| Check only `HELD` on confirmation | Overdue claims still get accepted | Check both state and time |
| Infinite renewal on client ping | One person holds seats forever | Absolute deadline and renewal conditions |
| Trust hard-to-guess `claim_id` | Knowing the ID allows seizing rights | Permissions by tenant, subject, and action |
| Retry with a new key | Creates extra claims after lost response | Reuse key within supported window |
| Protect only the create endpoint | Cancel or capacity edits skew counts | Every write path preserves the same invariant |

If multiple resources are needed simultaneously, such as a room and equipment, decide whether partial allocation is allowed. For all-or-nothing operations in one database, lock pools in a stable order, check everything, then commit in the same transaction. Across multiple systems, a reservation protocol and corresponding compensation handling are required.

## 17. Implementation checklist

- Which resource unit and tenant scope are being protected?
- Which of `HELD`, `CONFIRMED`, and intermediate states occupy capacity?
- Who is the actor, who is the subject, and whom is quota calculated against?
- Do pool, claim, quota, and idempotency share the same commit boundary?
- Do create, confirm, release, expire, renew, and capacity edit follow the same concurrency protocol?
- Is validity time decided after acquiring locks using which clock source?
- How is same-key different-payload handled; how long are idempotency records retained?
- Are hoarding via multiple keys and infinite renewals prevented?
- Are approvals and payments bound to the exact claim and approved content?
- Can re-running workers or returning old lease holders cause effects again?
- Have concurrency tests verified counters match ownership after commit?
- When reclamation lags or data diverges, which invariants does the repair process protect?

A safe claim is a grant decision with clear subject, scope, quantity, state, and deadline. Those relationships must be upheld throughout the resource lifecycle, even when requests are retried, transactions compete, and users actively attempt abuse.
