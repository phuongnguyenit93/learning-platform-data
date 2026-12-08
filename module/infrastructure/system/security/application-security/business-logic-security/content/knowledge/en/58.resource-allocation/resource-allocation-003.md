# Allocation fairness — Fairness in resource allocation

## 1. Why is allocation fairness a business security issue?

A system can properly authenticate users, check permissions on every request, and never allocate beyond total capacity, yet still allow one customer to consume almost all shared resources. Other customers still have the right to use the service, yet barely get served. In that case, the system protected technical limits without protecting business commitments.

**Allocation fairness** is defining and enforcing a policy for dividing resources among competing subjects. Resources can be report processing turns, concurrent running tasks, notification quotas, promotional budgets, inventory, or equipment usage schedules. Fairness always requires a concrete policy: fair among whom, based on what unit, over what time interval, and with what exceptions.

In business logic security, the goal is to stop one subject from gaining an unfair advantage outside policy by flooding requests, creating multiple identities, spoofing priority, holding unused slots, resending the same request, or exploiting gaps between checking and updating data.

Running example throughout the lesson: a SaaS platform has **12 report processing slots** shared across multiple tenants. A tenant is a customer organization; each tenant has multiple users and API keys. The system must allocate processing opportunities across organizations while preserving report permissions, usage quotas, task states, and correctness when multiple workers run concurrently.

> Fairness is a property of both policy and system-wide enforcement. A capacity counter, a FIFO queue, or a standalone API rate limit is not enough to prove fairness.

## 2. Clearly define what is being shared fairly

### 2.1. The subject receiving the resource share

The allocation unit must match the subject that the business wants to protect.

| Allocation unit | Appropriate when | Loophole if chosen poorly |
| --- | --- | --- |
| User | Each individual receives independent entitlements and identities are controlled | One organization creates many accounts to obtain multiple shares |
| Tenant or organization | Contracts and budgets are tied to the organization | One tenant creates many API keys if the system partitions by key |
| Project | Projects have separately granted budgets | Creating many projects can multiply total entitlements if organization caps are missing |
| Billing account | Entitlements are tied to the paying entity | Linked billing accounts may need separate aggregation policies |
| Business object | Each order, campaign, or record receives one benefit | Splitting or duplicating objects to claim multiple times |

In the example, the tenant is the primary fairness boundary. Each user may have an additional sub-limit to avoid starving colleagues' work. API keys of the same tenant consume from one shared tenant budget and allocation share.

Tenant must be derived from authenticated identity and valid membership. A client-sent `tenantId` field is merely input to cross-check; it is not proof of ownership. For administrative operations on behalf of another tenant, that permission must be checked separately and recorded in the audit log.

### 2.2. Resource unit

Do not assume one request equals one unit of cost.

- For tasks with nearly equal processing time, allocation can be counted by turns or slots.
- For reports with huge differences in weight, accounting may need slot-milliseconds, CPU time, scanned row counts, or a server-determined cost model.
- For inventory, the unit is the number of products held or purchased; hold duration is an additional constraint.
- For promotional budgets, the unit is monetary amount or benefit value, not merely API call count.

Concurrency limits and periodic quotas solve two different problems. A tenant limited to at most three concurrent slots can still consume most processing time by continuously running long tasks. Conversely, a tenant with remaining monthly quota can still congest the service by launching too many tasks at once.

### 2.3. Time scope and comparison conditions

A statement like "tenant A gets 50% of resources" must clarify:

1. Does A continuously have eligible work waiting?
2. Is the ratio calculated over launch count, execution time, or actual cost?
3. Is the ratio evaluated over a scheduling cycle, a time window, or a contract billing period?
4. When there is no contention, is A allowed to borrow idle capacity?
5. Are running tasks preempted, or does policy apply only at the next allocation?

Do not treat a long-term fairness ratio as a latency SLA for individual requests. Guaranteeing maximum wait time also requires conditions on admitted load, task duration, processing capacity, and priority classes.

## 3. Distinguishing fairness from related mechanisms

| Mechanism | Primary question | Limitation if used alone |
| --- | --- | --- |
| Authentication | Who is calling? | Valid users can still abuse resources |
| Authorization | Can the subject act on this object? | Action rights do not determine resource share entitled |
| Quota | How much can a subject consume in a period? | Does not decide service order among subjects with remaining quota |
| Rate limit | How many requests or units are allowed in a window? | Valid average rates can still create unfair contention |
| Concurrency limit | How many tasks can be held or run simultaneously? | Does not balance task duration or cost |
| Admission control | Should more work enter the system? | Needs a separate policy to choose who is served next |
| Fair scheduling | Among eligible jobs, who gets resources next? | Does not replace permission checks, quotas, or atomic transactions |
| Idempotency | Do retried requests cause extra business effects? | Does not stop a subject from creating many new valid requests exceeding its fair share |

A sound design combines these mechanisms. Permission checks block wrong-object operations; quotas and admission control limit accepted work; the scheduler protects shares under contention; transactions and idempotency protect the effects of each allocation.

## 4. Turning policy into business invariants

### 4.1. Safety invariants

Let `C` be total slots and `active(t)` be the number of slots held or running for tenant `t`. Slots currently being reclaimed whose stop has not yet been confirmed must continue to count as occupied.

```text
sum(active(t)) <= C
0 <= active(t) <= hardLimit(t)

heldQuota(t, period) + consumedQuota(t, period) <= quotaLimit(t, period)

A valid operation has at most one active allocation.
An allocation returns its slots strictly once.
Every allocation must belong to the proper tenant and object the subject is allowed to use.
Clients never self-determine weight, priority, cost, or hold duration.
```

`heldQuota` is the budget reserved for work; `consumedQuota` is the portion actually consumed. When work finishes, the system moves actual usage to consumed and releases excess held budget per policy. Do not refund already consumed cost simply because the client called cancel.

If quota is a hard limit and final cost is unknown upfront, reserving a low estimate and settling afterward is insufficient to protect the invariant. You must reserve an enforceable upper bound, or force the task to atomically request more budget before exceeding what was reserved and stop if denied. Post-run metering only detects overages; it does not prevent them.

### 4.2. Fairness and progress properties

Beyond preventing over-allocation, the system needs conditional guarantees:

- A tenant with eligible work waiting continuously must be considered for allocation per policy, even if another tenant submits far more requests.
- Sub-identities of the same tenant must not multiply the tenant-level allocation share.
- An idle tenant with no waiting work does not monopolize unused resources, if policy allows sharing slack capacity.
- High priority must have a budget or limit so it does not make other classes wait indefinitely outside business SLAs.
- Failed tasks, disconnected clients, or dead workers must not hold resources indefinitely.

Safety invariants can be verified on data state. Fairness and progress must also be verified against allocation history, wait times, and load conditions. A snapshot showing total slots equal to 12 does not tell you which tenant was starved for the preceding ten minutes.

## 5. Choosing an appropriate allocation policy

### 5.1. Global FIFO

Global FIFO serves in arrival order. It is easy to explain, but can let one tenant submit tens of thousands of tasks upfront and push all other tenants behind.

FIFO fits better inside individual tenant queues or within a scope that already has strict admission control. "First-come, first-served" is just one policy choice; it does not automatically create fairness among organizations with unequal request-submission capabilities.

### 5.2. Round robin across tenants

Each tenant has its own queue. The scheduler takes turns pulling work from each eligible tenant rather than pulling item by item from one shared queue.

```text
Queue A: A1, A2, A3, A4, ...
Queue B: B1, B2, ...
Queue C: C1, C2, ...

Illustrative grant order: A1, B1, C1, A2, B2, C2, ...
```

A sending 10,000 more requests does not create extra tenant positions in the scheduling round. However, if A's tasks run many times longer than B's tasks, fairness in launch count can still skew heavily in actual resource consumption.

### 5.3. Weighted allocation

Suppose weights come from contract policy:

```text
weight(A) = 2
weight(B) = 1
weight(C) = 1
```

When all three tenants continuously have eligible work and tasks have equal cost, a grant cycle could be `A, A, B, C`. Over 12 grants, the target ratio is `6 : 3 : 3`.

If B has no work and policy allows using spare capacity, the ratio between A and C can become `8 : 4` over 12 equivalent grants. When B has work again, the scheduler adjusts subsequent grants. With non-preemptible tasks, you cannot assume slots currently used by A or C can be taken back immediately.

These numbers illustrate **grant turn ratios for equal-cost work**. They do not guarantee running task counts match that exact ratio at every instant. Ensuring immediate available capacity for B requires considering reserved buffers, safe preemption, or task duration limits.

### 5.4. Max-min fairness

One way to interpret max-min fairness is increasing allocations evenly for unsatisfied subjects until each reaches its demand or hits a capacity constraint. Remaining resources continue to be split among subjects that still need more.

For example, with 12 slots, current demands of A = 1, B = 8, C = 8; slots are equivalently divisible and unweighted. The continuous solution is `1, 5.5, 5.5`. With integer slots, you can grant `1, 5, 6`, then alternate the remainder between B and C in later allocations to approximate the target over time. There is no need to leave four slots idle for A if A only uses one and policy allows sharing slack.

This policy helps when demands vary widely. With indivisible slots, multiple resource types, or non-preemptible running tasks, rounding rules and timing must be specified; do not treat an arithmetic division as a complete scheduler.

### 5.5. Deficit round robin for variable costs

One approach grants scheduling credits to each tenant per round:

```text
deficit[t] += quantum * weight[t]

If server-estimated cost of head-of-line job <= deficit[t]
and all allocation conditions are valid:
    allocate job;
    deficit[t] -= estimated cost.
```

This describes the idea, not complete implementation code. You must specify how to cap accumulated credit, handle tenants running out of work, jobs larger than one quantum, weight changes, and updating with actual cost.

Do not skip large jobs forever just because they lack enough credit yet. Allow bounded accumulation or provide a mechanism to serve large jobs with clear limits. Also do not allow a tenant to leave and rejoin the queue to wipe out a cost deficit it owes. If settling actual cost after execution, combine with an in-flight task limit so a tenant cannot rush many tasks before the difference is accounted for.

### 5.6. Multi-level fairness

A structure that often fits well:

```text
System-wide capacity
    -> service tier or contract group
        -> tenant
            -> project
                -> user
```

Child-level allocations must never increase the parent's total share. If tenant A has a target share of six slots, creating 100 projects does not turn that share into 600 slots. Each level can have hard limits, while borrowed capacity must comply with the parent's policy.

## 6. Attacks that skew allocation

| Behavior | Why it breaks fairness | Primary mitigation |
| --- | --- | --- |
| Flooding requests | Floods queue or scheduling turns | Per-tenant queues, backlog limits, and admission control |
| Creating many API keys or sub-accounts | Gains multiple shares if partitioned on wrong unit | Aggregate entitlements and limits at tenant or contract subject |
| Creating fake tenants | Multiplies share if tenant creation is unchecked | Entitlement policy, verification, or higher-level subject limits |
| Self-declaring `priority=HIGH` | Cuts ahead of other valid work | Server-derived priority; verify conditions and priority budget |
| Under-declaring cost | Gets more heavy jobs than entitled share | Server estimation, actual metering, and concurrency limits |
| Holding slots and abandoning them | Slots or inventory never reach others | Bounded leases, hold limits, safe reclamation |
| Retrying on timeout | Same operation gets multiple allocations | Idempotency and business-level unique constraints |
| Splitting one operation into many requests | Evades per-request limits | Aggregate by object, campaign, or real operation |
| Rapidly cancelling and re-submitting | Seeks fresh credits or dominates scheduling cycles | Credit lifecycle policy, churn limits, and tenant-level history |
| Continuously renewing holds | Turns short leases into indefinite occupancy | Total duration cap, renewal count cap, and renewal conditions |

Grouping API keys under one tenant only solves fragmentation within that tenant. It does not automatically stop multi-fake-tenant attacks. If free entitlements are granted per organization while organizations can be created without limit, identity and entitlement issuance policies must be designed alongside the allocation mechanism.

## 7. Allocation flow: from object permissions to transaction

### 7.1. Request intake

The API accepting report creation requests should minimally do:

1. Authenticate the subject and determine the tenant from trusted context.
2. Verify report creation permissions on the specific dataset or project.
3. Normalize inputs; fetch service class, weight, and limits from server policy.
4. Handle idempotency within the proper tenant, operation type, and key scope.
5. Check pending workload limits and required intake quota.
6. Persist the operation and queuing event in a recoverable manner.

If business data lives in a database while the queue is a separate system, a transactional outbox can be used: write the operation and outbox record in the same transaction, then let a relay publish to the queue. The relay may deliver duplicates, so the consumer must still guard against duplicate processing.

Backlog limits must be enforced atomically if multiple concurrent requests could pass the check simultaneously. Never merely count waiting jobs with a query and insert another without concurrency protection.

### 7.2. Selecting work to allocate

The scheduler inspects queues of eligible tenants. Eligibility may include:

- Validly admitted `QUEUED` jobs remain.
- The tenant is active and still entitled to service.
- Required object-level permissions remain valid at execution time per policy.
- Remaining quota exists and concurrency hard limit is not exceeded.
- It is the tenant's turn per fairness policy.

When object permissions change while waiting, do not assume permission at submission remains valid forever. Rules for re-checking or locked-in permissions per business rules must be stated explicitly. For sensitive report data, also check permission to receive results.

### 7.3. Finalizing the allocation

The scheduling decision must translate into an atomic allocation. Related side effects typically include:

```text
confirm operation is still QUEUED
+ confirm allocation turn per policy
+ reserve a global slot
+ reserve a tenant slot
+ reserve required quota
+ create allocation with lease and generation
+ transition operation to RESERVED
+ record outgoing dispatch event
```

If any condition fails, leave no partial updates. After rollback, the scheduler must consider other eligible tenants instead of stalling endlessly on the tenant that just ran out of quota.

Do not send execution commands externally and hope the database commit succeeds afterward. Dispatch events can be written to an outbox in the same transaction; the receiving worker starts only after confirming the allocation is still valid.

## 8. Transaction example: protecting counters alone does not protect fairness

### 8.1. Vulnerable pattern

```java
// Wrong when multiple requests or schedulers run concurrently.
if (globalActive() < capacity && tenantActive(tenantId) < tenantLimit) {
    createAllocation(operationId);
    incrementGlobalActive();
    incrementTenantActive(tenantId);
}
```

Two transactions can both see one free slot and both allocate it. Another bug is incrementing the global counter successfully while incrementing the tenant counter fails without rollback.

Even if counters are fixed with locks, multiple schedulers continually racing for slots on behalf of one tenant can still let that tenant win repeatedly. **Atomicity protects limits; consistent scheduling state protects turn-selection policy.**

### 8.2. Processing sketch in Java

Below is Java-style pseudocode. It illustrates transaction boundaries and coordination requirements; it is not a complete scheduler or a specific library.

```java
Allocation allocateNext(String poolId) {
    return transaction.execute(() -> {
        // Every scheduler for the pool follows this coordination mechanism.
        SchedulingState schedule = lockSchedulingState(poolId);
        Pool pool = lockPool(poolId);

        Candidate next = chooseEligibleTenant(schedule, pool);
        if (next == null) {
            return null;
        }

        TenantBudget budget = lockTenantBudget(poolId, next.tenantId());
        Operation operation = lockQueuedOperation(next.operationId());

        recheckEligibilityAndObjectPolicy(next.tenantId(), operation, budget);

        if (!pool.hasFreeSlot() || !budget.canReserve(operation.cost())) {
            return null; // Caller reschedules with updated eligible set.
        }

        Allocation allocation = createReservation(operation, budget);
        pool.reserveOne();
        budget.reserve(operation.cost());
        operation.markReserved(allocation.id());
        schedule.recordCommittedGrant(next, operation.cost());
        appendDispatchOutbox(allocation);

        return allocation;
    });
}
```

`lock...` functions must use synchronization effective across processes, not just `synchronized` inside one JVM. Scheduling state updates commit alongside the allocation; rollback must neither leave a phantom grant nor inadvertently lose credits.

All update paths must share a consistent locking order—for example scheduling state, pool, tenant budget, operation, then allocation. Completion flows must follow the same convention for the records they touch. If re-validation fails, the scheduling loop must temporarily exclude that candidate; retrying and repeatedly picking the same ineligible candidate can starve other tenants. The sketch above does not yet fully address transaction retries, lease reclamation, policy changes, and throughput optimization.

A single shared scheduling record can become a bottleneck. When partitioning schedulers by pool or shard, define whether fairness is guaranteed per pool or system-wide. Splitting counters without cleanly splitting allocation authority can let shards spend the same budget slice simultaneously.

### 8.3. SQL example for part of the invariants

The following example uses PostgreSQL syntax to conditionally increment counters:

```sql
BEGIN;

UPDATE resource_pool
SET active = active + 1
WHERE pool_id = :pool_id
  AND active < capacity
RETURNING pool_id;

-- Must receive exactly one row, otherwise ROLLBACK.

UPDATE tenant_pool_budget
SET active = active + 1
WHERE pool_id = :pool_id
  AND tenant_id = :tenant_id
  AND active < hard_limit
RETURNING tenant_id;

-- Must receive exactly one row, otherwise ROLLBACK.

-- Within the same transaction: reserve quota if applicable, check/transition
-- operation state, insert allocation, record grant history, and outbox event.
-- COMMIT only when all related steps succeed.

COMMIT;
```

These SQL statements only illustrate protecting two counters. They do not yet implement fair tenant selection, operation deduplication, or resource release. The `RETURNING` condition must be checked by the application; never ignore a zero-row update and create the allocation anyway.

Do not use counts from a read replica as a binding source for allocation decisions, because replication can lag. Cached metrics can assist display or scheduling hints, while final decisions must pass through synchronization and authoritative data sources.

## 9. State machine, leases, and proper release

A reference lifecycle:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RESERVED: Slot granted
    QUEUED --> CANCELLED: Cancelled before grant
    RESERVED --> RUNNING: Worker confirms valid start
    RESERVED --> EXPIRED: Expired before running
    RESERVED --> CANCELLED: Hold safely cancelled
    RUNNING --> COMPLETED: Completed
    RUNNING --> FAILED: Confirmed stopped due to error
    RUNNING --> CANCELLING: Cancellation requested
    CANCELLING --> CANCELLED: Confirmed stopped
```

This is a simplified diagram. An implementation may add failure and recovery states for the cancelling stage; all such states must still uphold the principle of returning the slot only when the resource has truly been freed.

### 9.1. Lease expiration does not mean the process stopped

A lease sets a deadline on usage rights. However, lease expiration does not automatically stop a process on another machine from consuming CPU, connections, or external resources.

For running tasks, if the system decrements counters as soon as heartbeats disappear while the old worker keeps running, the scheduler can grant a new slot and push real task count over capacity. Confirmed stopping mechanisms, execution isolation, or a resource model supporting real revocation are required.

Fencing tokens or generations allow rejecting commands, result writes, or callbacks from stale owners when the receiver checks the token. They do not automatically stop the old worker's CPU. If the protected resource is CPU, add corresponding process or execution controls.

For unstarted reservations, starting and expiring must compete for state transition through the same authoritative source. If expiration wins, a late worker must not start merely because it still holds an old message.

### 9.2. Returning resources strictly once

Completion, cancellation, and reclamation jobs may arrive simultaneously. Use conditional state transitions so only the winner that performs the transition executes release side effects.

```text
BEGIN
    lock required records in prescribed order
    verify resource has been freed or never started
    transition allocation from valid state to terminal state
        matching allocation_id, tenant_id, and generation

    if exactly one allocation transitioned:
        decrement corresponding slot counters
        settle quota based on actual cost
        write terminal event
    if none transitioned:
        do not decrement counters again
COMMIT
```

Do not use `max(0, active - 1)` to mask double-release bugs. Non-negative counters are necessary, but masking bugs can allow undetected over-allocation. Keep sufficient allocation history to reconcile and detect drift between the ledger and actual execution.

## 10. Idempotency and allocation ownership

Idempotency ensures resending an intent does not create extra resource shares. A record model might include:

```text
tenant_id
operation_type
idempotency_key
canonical_request_hash
operation_id
processing_state
result_reference
expires_at
```

Put a unique constraint on `(tenant_id, operation_type, idempotency_key)`. This record and operation creation must be coordinated atomically.

- Same key, same payload: return existing operation or its in-progress status.
- Same key, different payload: report conflict per API contract; never silently reuse.
- Two concurrent requests with the same key: only one operation is created, the other observes the existing outcome.
- Consumer receiving duplicate events: check operation and allocation state before allocating or running.

Keys do not replace object permissions. Tenant B must never read or retrieve Tenant A's result merely by knowing the key or `operation_id`.

Idempotency retention must cover the retry window and business lifecycle. If the deduplication record is deleted while an old operation can still execute or be replayed, a late request can create a new allocation. For workflows with a natural identifier such as one allocation per order, add a unique constraint on that business identifier and explicit re-run rules.

Idempotency also does not stop a tenant from sending 1,000 new keys for 1,000 new jobs. Backlog limits, quotas, and scheduling must still be enforced.

APIs such as cancel, renew, or view allocation must check both object relationship to the tenant and caller permissions. An unguessable allocation ID only reduces enumeration risk; it is not an authorization mechanism.

## 11. Priority, borrowing slack, and policy changes

### 11.1. Priority must have a basis

Priority can be grounded in contracts, business deadlines, or server-verified task types. Never let clients self-escalate priority via an arbitrary JSON field or header.

If all high-priority tasks are always served first, lower classes may never run under heavy load. You can use a dedicated budget for priority classes, a minimum capacity share for regular classes, or bounded wait-time aging.

Wait-time aging needs an authoritative timestamp and rules for cancel-then-resubmit. Manipulating timestamps or duplicating jobs must not grant queue-jumping outside policy.

### 11.2. Guaranteed share, hard limit, and borrowed capacity

Distinguish three concepts:

| Concept | Meaning |
| --- | --- |
| Guaranteed share | Target share or committed service level under contention given stated conditions |
| Hard limit | Maximum level a tenant may never exceed |
| Borrowed capacity | Idle resources temporarily used while other subjects do not need them |

A target share is not necessarily slots kept permanently idle for a tenant. Lending improves utilization but affects capacity recovery latency. For long non-preemptible tasks, explicitly state share-recovery latency and task duration limits.

Do not promise bounded wait times while accepting workloads exceeding long-term capacity without backlog limits or rejection policies.

### 11.3. Lowering quota or weights while tasks are running

If the new hard limit is two while a tenant is running four tasks, policy must pick how to handle it: stop new allocations until running count drops, or preempt via a pre-designed mechanism. Never force the counter down to two while four tasks still occupy resources.

The `active(t) <= hardLimit(t)` invariant earlier assumes active limits are not lowered abruptly below already-granted usage. When transition periods are allowed, explicitly represent the new limit, grandfathered active usage, and no-new-grants rule; if the new limit must take effect immediately, safely preempt before claiming compliance with the new limit.

Recording the policy version applied to an allocation decision helps explain why a task was accepted earlier. Also distinguish properties locked at creation from properties re-checked at execution; keeping a policy snapshot must not accidentally perpetuate revoked access rights.

## 12. Fairness across multiple regions or multiple schedulers

In-memory limits of a single instance only protect that instance. If four instances each let a tenant run up to three tasks, the tenant can run 12 tasks total without shared coordination.

Design approaches may include:

- A single authoritative scheduling source per pool, with state data protected by transactions.
- Partitioning a global budget into pre-allocated slices per region; total allocated slices do not exceed parent budget, and transfers are recorded safely.
- Using leases and fencing for scheduling authority while requiring allocation targets to check valid permissions and generation.

When losing contact with the budget source, do not default to "run first, reconcile later" if doing so can violate capacity commitments. The system may continue within valid pre-allocated budget slices or pause new allocations per policy.

Approximate fairness over time windows can be an acceptable choice, provided error bounds and measurement methods are stated. Do not call a set of independent local counters a global limit simply because they get summed in an end-of-day report.

## 13. Testing logic attack scenarios

Use a small pool, controlled task durations, and an observable grant schedule. Tests must verify both unbreakable invariants and that other tenants continue to receive service.

| Scenario | Setup | What to verify |
| --- | --- | --- |
| Burst submission | A submits 10,000 jobs; B and C each have waiting jobs | A does not monopolize turns; A's backlog is capped per policy |
| Multiple API keys | A sends the same load via one key then via 100 keys | A's total share does not rise with key count |
| Weights | A:B:C = 2:1:1, equal-cost jobs, all always have work | Grant schedule approaches target ratio within defined window |
| Unequal-cost jobs | A runs heavy reports, B runs light reports | Evaluated by chosen cost unit, not merely request count |
| Last slot | Use barrier for multiple schedulers competing for one slot | Total active allocations never exceed capacity |
| Concurrent retries | Multiple requests with same key and same payload | Only one operation and one active allocation |
| Same key, different payload | Same key, altered report parameters | Conflict reported, no additional resources gained |
| Termination race | Completion callback, cancel, and reclamation arrive together | Only one slot-return effect; quota settled once |
| Expired reservation | Worker receives stale message after reservation expired | Worker cannot start task using stale right |
| Worker loses heartbeat | Old worker keeps running after losing contact | No double-allocation from timeout alone; reclamation works |
| Idle tenant returns | B runs dry then gets work while A is borrowing slack | B is considered in later rounds per policy and task limits |
| Priority spoofing | Client alters `priority` or `tenantId` | Server does not escalate priority or switch subjects illegally |
| Object permission revoked | Project access removed while task waits | Task handled per published permission re-check rules |
| Policy change | Lower hard limit below running task count | Counters not faked; new grants and reclamation follow policy |
| Multiple instances | Run two schedulers and multiple workers | Tenant-level and pool-wide limits remain accurate |

For ratio tests, pre-define the observation window and rounding error tolerance. For example, using cycle `A, A, B, C` with equal-cost jobs and no errors, an integer number of full grant cycles must yield the exact cycle ratio. In realistic tests with arriving and departing jobs, compare against the set of tenants actually eligible at each moment.

A self-contained scenario can start as follows:

```text
Given:
    pool has 12 slots
    A, B, C have weights 2, 1, 1
    each task holds exactly one slot for the same duration
    all three tenants always have valid work
    all hard limits and quotas are large enough not to block target ratios

When:
    run multiple allocation and completion cycles
    A switches from one API key to many API keys
    replay some requests with the same idempotency key

Then:
    pool-wide active count never exceeds 12 at any point
    allocation schedule continues to follow tenant weights
    key count does not increase A's share
    replayed requests create no additional allocations
```

Testing varied event orderings is just as important as testing input data. Actively reorder commits, callbacks, timeouts, and duplicate deliveries to expose bugs that sequential tests miss.

## 14. Observing and explaining allocation decisions

Total request count metrics are insufficient to evaluate fairness. Observe:

- Waiting, reserved, and running jobs by pool, service class, and appropriate tenant granularity.
- Wait times and age of oldest waiting job by service class.
- Actual allocated resources or cost versus target share during contention intervals.
- Denials or deferrals due to quota exhaustion, hard limits, backlog, object permissions, or not yet being in turn.
- Expired reservations, abnormal renewals, slow reclamations, and callbacks arriving with stale generations.
- Discrepancies between allocation counters and actual resources in use.

With weight `w(t)`, you can compare `service(t) / w(t)` across tenants that are equally eligible and continuously have work in the same measurement window. Here, `service(t)` must be the service unit chosen by policy, such as actual cost. This is a diagnostic signal; it does not replace checking exhausted quotas, idle tenants, hard limits, or differing priority classes.

The audit log for an allocation decision should suffice to answer: which tenant, which operation, which pool, which policy version, what priority basis, how much resource was reserved, which generation, and why it was granted or deferred. Do not place sensitive report data or authentication secrets in logs.

If tenant count is high, avoid turning every tenant ID into an unbounded metric label. Combine aggregated metrics with logs or analytical stores for per-tenant investigation. Scheduling decisions should not depend on lagged dashboards.

## 15. Fixes that create a false sense of security

### "There's already a rate limit at the gateway"

Gateways often limit by IP or API key while actual entitlements bind to the tenant. Moreover, request intake rate limits do not decide allocation order for work already queued. Link to the true subject and add controls at resource allocation time.

### "Everyone has equal quota so it's fair"

Monthly quota does not guarantee service opportunities during peak hours. Two tenants having the same quota while one occupies every slot for hours is still a policy that can violate service commitments.

### "There's a lock in Java so there are no race conditions"

Locks inside one JVM do not coordinate other instances, other workers, or reclamation jobs. Synchronization must cover every party authorized to modify the same resource and scheduling state.

### "Decrement the counter immediately when lease expires"

This is only valid when the old right can no longer start or continue consuming resources under the designed model. For still-running processes, a timeout is a signal to handle, not proof the resource has been returned.

### "Just add weights and it's enough"

Client-declared weights, uncontrolled costs, or arbitrarily multiplied tenants can skew allocation shares. The scheduler must bind to trusted identity, policy sources, and reliable measurement units.

## 16. Practice exercise

Design a policy for a 12-slot platform with these requirements:

1. A, B, C have weights `2 : 1 : 1`; idle tenants' spare capacity may be borrowed.
2. Reports vary in cost; the server produces a pre-run estimate and post-run measurement.
3. Each tenant has many users and API keys, but only one tenant-level entitlement share.
4. APIs can time out; dispatch events and callbacks can arrive repeatedly.
5. Data permissions may be revoked while tasks remain in the queue.

Write out the fairness unit, hard limits, quotas, scheduling round eligibility conditions, cost update rules, reservation lifecycle, and task preemption/reclamation mechanism. Then construct three adversarial event schedules: multiple schedulers contending for the last slot, completion callback racing with cancellation, and a worker starting after reservation expiration.

A satisfactory solution must explain both sides: why over-allocation or double-allocation cannot occur, and why an eligible tenant does not lose service opportunities merely because another tenant floods requests. It must also state the conditions required to make wait-time guarantees, rather than inferring them from weights alone.

## 17. Key takeaways

Allocation fairness turns resource-sharing promises into enforceable and verifiable rules. The starting point is identifying the right subject, resource unit, and time conditions; next is choosing a scheduling policy aligned with business commitments.

To resist logic abuse, that policy must connect to object-level permissions, multi-level limits, atomic transactions, idempotency, and the allocation state machine. Under contention or distributed failures, the system must both keep exact allocated resource counts and prove why eligible tenants continue receiving opportunities for their share.
