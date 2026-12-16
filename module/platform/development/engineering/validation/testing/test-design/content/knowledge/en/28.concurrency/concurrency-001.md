# Identifying Shared State and Invariants to Preserve

Concurrency bugs often appear when multiple threads, requests, workers, or processes read and modify related data at the same time. Each individual operation may be correct when executed in isolation, yet the overall outcome can still be wrong when operations interleave. To design tests for these situations, you must first identify the **shared state** and define the **invariants** that every valid execution schedule must preserve.

Shared state is data or a resource that can be observed or modified by multiple actors. An invariant is a condition that must always hold for a valid state, even when multiple operations occur concurrently. For example, multiple requests may reserve seats concurrently, but the number of confirmed seats must not exceed capacity; multiple transactions may update accounts concurrently, but total debits and credits must obey ledger rules.

In **VALIDATION_TESTING_TEST_DESIGN**, accurately identifying shared state and invariants helps turn business requirements into test cases with inputs, operation ordering, expected results, and traceability. This article explains how to find shared data, determine ownership and competing operations, express testable invariants, and build tests to detect violations under concurrent load.

## 1. Concurrency and shared state

Concurrency occurs when multiple activities have overlapping execution intervals. Activities may run across multiple threads, processes, servers, or workers. They do not have to execute at the exact same instant; as long as the order of steps can interleave, there is a risk of interaction.

A business operation typically consists of multiple steps:

1. Read current data.
2. Check conditions.
3. Compute a new value.
4. Write data.
5. Emit events or produce side effects.

If multiple actors execute this sequence on the same data, interleaving orders can change the result.

For example, two requests both check the available seat count and see 1. Both see availability, both create a booking, and the system confirms two seats. Each individual request sees a valid condition, but the overall state violates capacity.

### 1.1. Types of shared state

Shared state is not limited to global variables in memory. It can reside across many layers:

| Location | Examples | Actors that may access concurrently |
|---|---|---|
| In-process memory | Map, cache, singleton, counter | Multiple threads or tasks |
| Inter-process memory | Shared memory, file lock, local socket | Multiple processes on the same machine |
| Database | Inventory count, balance, record version | Multiple requests or services |
| Distributed cache | Session, quota, distributed counter | Multiple application instances |
| Message broker | Queue, partition, consumer offset | Multiple producers/consumers |
| File or object storage | Report export file, manifest, metadata | Multiple workers |
| External services | Payment intent, booking, account | Multiple services or clients |
| Business resources | A seat, a discount code, a quota limit | Multiple users or transactions |

When identifying shared state, record both where the data is stored and the scope within which multiple actors can observe or update it concurrently.

### 1.2. Local state and shared state

A local variable that exists only within a single function call and is not accessed by other actors usually does not cause direct conflict. However, a local value may be computed from stale shared state and then used to write back to shared state. In that case, it participates in the concurrency problem.

For example:

- A local variable holds a balance just read from the database.
- Requests A and B each keep a copy of the balance in their own local variable.
- Each request computes a new balance and writes it back to the database.
- The local variable is not shared, but both the source and destination data are shared.

Therefore, do not look only for variables that may be accessed concurrently. Trace the entire read, decision, and write chain involving a shared resource.

## 2. How to identify shared state in a system

You can start from business requirements, APIs, data schemas, and integration points. The goal is to find values whose correctness depends on multiple actors operating on them concurrently.

### 2.1. Find business nouns and identified resources

Read the requirements and list nouns with a lifecycle or distinct identifier:

- Accounts, balances, wallets, and transaction ledgers.
- Products, inventory, batches, and reservations.
- Bookings, seats, rooms, and capacity.
- Orders, payments, coupons, and limits.
- Profiles, versions, and approval statuses.
- Jobs, attempts, messages, and events.
- Quotas, counters, rate limits, and sessions.

For each resource, ask: can multiple users or services read it concurrently? Can they modify it concurrently? Does one operation affect another resource?

### 2.2. Map read and write operations

Explicitly record which operations read, create, update, or delete each piece of state.

| Resource | Read | Write | Actors |
|---|---|---|---|
| Inventory | Read available quantity | Decrement on order confirmation, increment on cancellation | Order service, warehouse worker |
| Account balance | Read balance and status | Record debit/credit | Transfer API, settlement worker |
| Booking | Read status and availability | Create, confirm, cancel | Client, booking service |
| Job status | Read current status | Transition queued/running/terminal | API, scheduler, worker |
| Coupon usage | Read redemption count | Increment count when applied | Checkout service |

One operation may read one resource while writing multiple resources. For example, confirming an order may simultaneously decrement inventory, change order status, record a ledger entry, and emit an event. These updates may require the same transaction or a testable coordination mechanism.

### 2.3. Look for race-prone operation patterns

Pay attention to the following patterns:

- **Read-modify-write:** read a value, compute, then write it back.
- **Check-then-act:** check a condition before performing an action.
- **Increment/decrement:** increase or decrease a counter, balance, or inventory count.
- **Allocate/reserve:** allocate a finite resource.
- **Create-if-absent:** check that something does not exist, then create it.
- **Append-and-publish:** write data, then publish an event.
- **Read-many/write-many:** one operation updates multiple related records.
- **Delete-or-update:** one actor deletes while another actor modifies.
- **Retry/replay:** the same intent is re-executed after a timeout or redelivery.

An operation pattern does not prove a bug already exists, but it helps pinpoint where to model and test.

## 3. Determine ownership and sharing scope

Not all data read by multiple components follows the same update rules. You must determine who has the authority to mutate state and which component is the authoritative source of truth.

An ownership map should answer:

- Which component owns the data?
- Which components only read or hold a cache?
- Who is allowed to update each field?
- Which operations are performed atomically?
- Is data replicated or synchronized elsewhere?
- When two copies differ, which source is considered authoritative?
- Is there an identifier key or version to recognize the same resource?

For example, the Order Service may own order status; the Inventory Service owns inventory. The Order Service should not directly mutate inventory records if the architectural contract requires all changes to go through the Inventory Service.

### 3.1. Shared read and shared write

| Access pattern | Characteristics | Primary risk |
|---|---|---|
| Multiple actors reading only | No writes during the period under consideration | Stale data or replica lag |
| One actor writing, multiple reading | Concurrent updates and observations | Reading old data or intermediate state |
| Multiple actors writing the same resource | Contention over updates | Lost update, overwrite, race |
| Multiple actors writing related resources | Each individual record may be valid, but overall relationship is wrong | Global invariant violation |
| Multiple replicas synchronizing concurrently | Data replicated across nodes | Conflict resolution and eventual consistency |

A test needs to know whether it is verifying consistency for a single record, an aggregate, or across multiple services. That scope affects the oracle and the timing of verification.

## 4. What is an invariant?

An invariant is a condition that must always hold for every state considered valid. Invariants are usually derived from business rules, data constraints, or system contracts.

Examples:

- Available inventory is non-negative.
- Confirmed bookings do not exceed capacity.
- An idempotency key within its defined scope maps to only one business intent.
- Total debits and credits of a transaction balance according to ledger rules.
- A cancelled order cannot simultaneously be considered delivered.
- An account must not have two primary owners if policy requires uniqueness.
- A record's version does not decrease after a successful update.
- Each reservation can only be confirmed for one booking.

An invariant is not necessarily about a single field. It often describes relationships across multiple fields, records, or resources.

### 4.1. Invariant vs. precondition and postcondition

| Concept | When it applies | Example |
|---|---|---|
| Precondition | Before an operation | Available quantity must be at least the requested quantity |
| Postcondition | After a specific operation | Upon successful booking, a reservation is created |
| Invariant | In every valid state | Total confirmed reservations do not exceed capacity |
| Temporal property | Across an event sequence or over time | Every accepted job must eventually succeed or end in an observable failure state |

An operation can satisfy its individual postcondition while still causing a system-wide invariant violation. For example, two requests may both return "booking created" while total bookings exceed capacity.

### 4.2. Local invariant vs. global invariant

- **Local invariant:** checked on a single record or aggregate. For example, a wallet balance is non-negative.
- **Relational invariant:** checked across multiple records. For example, total allocated quantity does not exceed total granted quantity.
- **Global invariant:** checked across the whole system or a tenant scope. For example, every confirmed booking must reference exactly one valid reservation.
- **Cross-service invariant:** checked on relationships between resources owned by different services. For example, an order in PAID status must have a valid payment reference.

Determine the scope before writing assertions. A global invariant cannot be proven merely by inspecting a single request's response.

## 5. Expressing invariants as testable conditions

Invariants should be written clearly, avoiding vague phrasing like "does not go wrong," "no data loss," or "handled properly." Specify the variables, scope, operators, and verification timing.

### 5.1. Quantity invariant examples

If capacity is C and confirmed bookings count is B:

~~~text
0 <= B <= C
~~~

If there are temporary holds R, the rule may be:

~~~text
B + R <= C
~~~

However, if expired reservations are counted separately or there is a releasing state, the formula must accurately reflect how the system defines "currently holding a seat."

### 5.2. Balance invariant examples

For an account that does not allow overdrafts:

~~~text
available_balance >= 0
~~~

For a double-entry ledger, a posted transaction must satisfy:

~~~text
sum(debit_entries) = sum(credit_entries)
~~~

If multiple currencies are involved, comparisons must be made in the same currency unit and according to approved conversion rules. Do not directly add amounts from different currencies.

### 5.3. Uniqueness invariant examples

If each booking can only be confirmed once:

~~~text
count(active_confirmations for booking_id) <= 1
~~~

If a coupon can be used at most N times within a campaign:

~~~text
confirmed_redemptions(campaign_id) <= usage_limit(campaign_id)
~~~

You must define which statuses count as active/confirmed. Does a cancelled or rolled-back record count? Does a reservation awaiting payment consume the quota? These questions must be resolved in the requirements before turning the formula into an oracle.

### 5.4. State invariants

An order cannot simultaneously hold two mutually exclusive terminal state flags:

~~~text
not (cancelled == true and delivered == true)
~~~

With a state machine, an invariant may state that a state can only be reached given the corresponding event or prerequisite condition. For example, an order can only transition to PAID when a valid payment confirmation exists.

## 6. Distinguishing safety and liveness

Two important property categories when testing concurrency:

- **Safety:** something bad never happens. For example, no overselling inventory, no double charging, no two bookings occupying the same seat.
- **Liveness:** something good eventually happens. For example, an accepted job gets processed or ends in an observable failure state; a valid message is eventually processed if the system recovers and operating conditions are met.

Safety can usually be checked via invariants over state. Liveness requires time bounds, progress conditions, and system assumptions. You cannot conclude liveness from an instantaneous snapshot alone.

For example, a queue losing no messages is a safety property; whether workers continue processing messages is a progress (liveness) property. Tests must define a deadline or convergence condition to avoid waiting indefinitely.

## 7. Relationship between invariants and synchronization mechanisms

After identifying the invariant, examine which mechanism protects it. The mechanism is not the final expected result; the invariant is what needs to be verified.

| Mechanism | How it helps protect the invariant | What to test |
|---|---|---|
| Atomic operation | Combines check and update into one atomic operation | No intermediate state or partial update |
| Database transaction | Groups multiple operations to commit/rollback together | Atomicity, rollback, and visibility |
| Unique/check constraint | Prevents data states that violate rules | Constraint is actually enforced under concurrent writes |
| Optimistic version check | Rejects writes based on stale versions | Conflicts are detected, newer data is not overwritten |
| Pessimistic lock | Serializes operations on a resource | Locking, timeouts, deadlocks, and release |
| Compare-and-swap | Updates only when the current value still matches | Only one actor wins with the same expected value |
| Message deduplication | Prevents duplicate events from causing duplicate business effects | Redelivery does not produce a second side effect |
| Partitioning / single writer | Routes operations for the same key into a single processing order | Key-based ordering and failover behavior |

Do not conclude a system is safe merely because locks or transactions exist. Tests must prove the invariant holds under feasible execution schedules and real configurations.

## 8. Atomicity, ordering, and consistency

When multiple operations happen concurrently, you must identify the guarantees the system declares.

### 8.1. Atomicity

An atomic operation is observed as either completing entirely or having no part committed. If updating a balance and recording a ledger entry belong to the same transaction, a mid-flight failure must not leave one updated and the other un-updated.

Tests need to inject failures at intermediate points in the transaction and verify rollback or recovery according to contract.

### 8.2. Ordering

Some rules depend on event ordering. For example, a version 5 state update must not be overwritten by a late-arriving version 4 event. For messages sharing a partition key, a broker may guarantee a specific order; tests must verify that exact guarantee scope.

### 8.3. Consistency

Consistency can have several meanings. In database transactions, it usually means post-commit state still satisfies constraints. In distributed systems, a read replica or cache may update with lag. Explicitly state whether the test is verifying a business invariant, read-after-write, monotonic reads, or eventual consistency.

Do not assume every API must immediately return identical data if the contract allows convergence lag. At the same time, never use eventual consistency to justify safety violations such as overselling inventory.

## 9. Complete example: limited-capacity seat reservation

Suppose an event has 100 seats. Multiple users can concurrently request a seat reservation. The system allows temporary reservations for 10 minutes; upon successful payment, the reservation becomes confirmed. When expired, the reservation is released.

### 9.1. Identifying shared state

| Data | Assumed owner | Read/write actors |
|---|---|---|
| Capacity | Event service | Booking service reads; administrator may update |
| Active reservations | Booking service | Multiple requests create/cancel reservations |
| Confirmed bookings | Booking service | Payment callback and workers update |
| Reservation expiry | Booking service / scheduler | API, scheduler, cleanup worker |
| Payment status | Payment service | Callback, reconciliation worker |

### 9.2. Defining invariants

If B is the number of confirmed bookings and R is the number of active reservations:

~~~text
B + R <= 100
B >= 0
R >= 0
A reservation can be confirmed at most once
An expired reservation must not be confirmed unless policy permits
~~~

If operations exist to increase or decrease capacity, you must add rules for capacity changes when B + R already exceeds the new capacity. You cannot assume capacity is always fixed if an administrator can alter it.

### 9.3. Concurrency scenario

There are 2 seats left and 5 requests simultaneously ask for 1 seat each. A valid outcome may be at most 2 reservations created, with the remaining 3 requests rejected or waitlisted per policy. There must never be 5 active reservations.

The test needs to:
1. Prepare an event with 2 seats remaining.
2. Synchronize 5 requests so they reach the capacity check point together.
3. Allow concurrent processing.
4. Query reservation state and capacity after all complete.
5. Verify active reservations do not exceed 2.
6. Verify accepted and rejected request counts match the response contract.
7. Check that there are no orphaned reservations or payment side effects for rejected requests.

### 9.4. Illustrative test cases

| Test ID | Input / execution schedule | Expected result |
|---|---|---|
| CAP-01 | Single request reserves 1 seat when 2 remain | Creates one active reservation |
| CAP-02 | Two concurrent requests, each reserving 1 seat when 2 remain | Both may succeed; total active does not exceed 2 |
| CAP-03 | Five concurrent requests when 2 remain | At most 2 reservations succeed; remaining requests handled per policy |
| CAP-04 | Two requests with the same reservation ID confirm payment | Only one booking is confirmed |
| CAP-05 | Reservation expiration races with payment callback | One valid final state per commit order/policy |
| CAP-06 | Reservation release worker runs repeatedly | Does not increment available capacity more than once |
| CAP-07 | Capacity reduced while reservations exist | Change rejected or defined policy applied; invariant preserved |

## 10. Complete example: money transfer between two accounts

Suppose 300,000 VND is transferred from account A to B. A valid operation must record a debit on A and a credit on B within the same business transaction.

### 10.1. Shared state

- Available balances of A and B.
- Ledger entries.
- Transaction status.
- Idempotency key.
- Transfer limits.
- Audit trail.

### 10.2. Invariants

~~~text
debit_total(transaction) = credit_total(transaction)
balance(account) = opening_balance + credits - debits
available_balance(account) >= 0
A transfer_id has only one commit outcome
~~~

If the transfer succeeds, A decreases by 300,000 VND and B increases by 300,000 VND. If an error occurs before commit, A must not decrease without B increasing. If the client retries the same intent, debit/credit must not be recorded a second time.

### 10.3. Concurrency scenario

Two transfers concurrently withdraw from A, each for 700,000 VND, while A only has 1,000,000 VND. If both read the initial balance and both accept, the available balance invariant is violated.

The test needs to drive both requests to read the same state or execute across a contended transaction boundary. Then verify:
- Only valid transfers are committed.
- A's balance is non-negative.
- Each committed transfer has balanced debits and credits.
- No duplicate ledger entries exist.
- Rejected requests produce no partial side effects.

## 11. Turning invariants into test oracles

An oracle is the criterion for deciding whether an execution result is right or wrong. For concurrency tests, the oracle often has to inspect state after all related operations finish, not just each request's response.

An invariant can become assertions:

~~~text
assert active_reservations <= capacity
assert available_balance >= 0
assert debit_total == credit_total
assert confirmed_count_per_booking <= 1
assert version_after_commit > version_before_commit
~~~

For distributed systems, you may need to wait within a deadline for data to converge before evaluating eventual invariants. However, safety invariants must be protected at the commit point or by an equivalent mechanism; you should not wait a long time only to check a state that was already violated.

### 11.1. Choosing observation timing

Specify when the invariant must hold:
- After each transaction commit.
- After all requests in the batch complete.
- After workers/consumers finish processing all messages.
- After the system converges within a deadline.
- Before and after a specific transition.

An invariant may have to hold at every commit point, whereas a projection or cache is allowed to update with lag. Tests must distinguish the authoritative data source from read replicas.

### 11.2. Checking both responses and final state

A response may indicate a request succeeded, yet only the final state reveals whether the system preserved the invariant. Conversely, a valid final state with an incorrect response is still a contract defect.

Check:
- Response and error code of each request.
- Number of accepted operations.
- Committed state and data.
- Related records.
- Emitted events/messages.
- External side effects.
- Logs and correlation IDs.

## 12. Designing reproducible concurrent execution schedules

Running multiple threads at the same time does not guarantee the test created the necessary interleaving. If you want to test a specific race, you must control synchronization points.

Common tools used in tests:
- Barriers so multiple actors wait together before a step.
- Latches so the test waits until actors have finished reading.
- Semaphores to limit how many actors enter a critical section.
- Test hooks to pause before or after an operation.
- Controlled schedulers to decide which task runs next.
- Transaction coordination to create read/write orders on the database.

Do not use fixed sleeps as the sole way to trigger a race. Execution timing depends on machine, load, and environment; tests may pass or fail randomly.

### 12.1. Execution schedule example

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Shared state
    A->>S: Read value
    B->>S: Read value
    Note over A,B: Barrier: both have read
    A->>S: Write derived value
    B->>S: Write derived value
    Note over S: Assert invariant after both complete
~~~

This schedule illustrates an interleaving that can lose an update. The test must specify synchronization conditions and expected final state.

### 12.2. Testing multiple execution schedules

A race may only appear in certain step orderings. For read, check, write, and event emission operations, identify risky interleavings and create corresponding tests. You do not necessarily have to enumerate every permutation if the count is huge; prioritize points where invariants could break.

For systems with many threads or workers, you can combine stress tests, controlled schedulers, or model-based testing. Stress tests are useful for finding rare bugs, but they do not replace deterministic tests for a known interleaving.

## 13. Testing consistency when multiple replicas exist

Shared state may be replicated across primary databases, read replicas, caches, and search indexes. Some systems tolerate update lag. Distinguish:

- **Strong consistency:** reads per the guarantee must observe the committed write order.
- **Read-after-write:** an actor reading back after a successful write must see its own update.
- **Monotonic reads:** a client does not observe an older version after having seen a newer version.
- **Eventual consistency:** replicas converge if no new updates occur and the system operates normally.

Tests must know which invariants apply at the authoritative data source and which properties are permitted to lag at replicas. For example, a search index may update with lag, yet the primary database must still never record two bookings for the same seat.

### 13.1. Do not confuse stale reads with invariant violations

A client reading a stale replica may see a balance that does not yet reflect a recent transaction. That may violate read-after-write if the contract promises that guarantee; however, it is not necessarily a ledger invariant violation if the authoritative source remains accurate.

Tests must explicitly specify the read source, consistency guarantee, and convergence deadline.

## 14. Distinguishing data race and race condition

These two terms are often used interchangeably, but they have different meanings:

- **Data race:** two threads access the same memory location, at least one operation is a write, and there is no proper synchronization according to the memory model. This is a memory access issue.
- **Race condition:** the outcome depends on the relative order or timing of activities. It can occur even when every individual read/write operation is thread-safe.

For example, two requests calling an atomic increment may not produce a data race, yet a workflow consisting of "read remaining quantity, check greater than 0, then decrement" can still have a race condition if the three steps are not atomic together.

Functional tests should focus on invariants and observable behavior. Data race detection tools can provide supplementary evidence at the memory level, but they do not replace verifying business rules.

## 15. Shared state and invariant identification matrix

You can use the following template when analyzing a requirement:

| Analysis field | Information to record |
|---|---|
| Resource / state | Shared resource or data |
| Owner | Service or component that owns the data |
| Readers | Actors that can read |
| Writers | Actors that can write |
| Operations | Read, check, update, delete, publish |
| Concurrency window | Interval where operations can interleave |
| Invariant | Condition that must always hold |
| Scope | Record, aggregate, tenant, system-wide, or cross-service |
| Consistency guarantee | Strong, read-after-write, eventual, or custom rule |
| Protection mechanism | Transaction, lock, version, atomic operation, dedup |
| Observable evidence | Response, database, ledger, event, log |
| Test IDs | Tests verifying the invariant |

This table connects business requirements with data, protection mechanisms, and test evidence.

## 16. Common analysis mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Looking only for global variables in code | Misses databases, queues, caches, and out-of-process resources | Trace data across all boundaries |
| Testing only individual requests in isolation | Fails to detect interleavings | Design multi-actor tests and execution schedules |
| Writing vague invariants | Cannot build clear oracles | Write formulas, scopes, and verification timing |
| Checking only individual records | Misses invariants across multiple records | Check aggregates and global relationships |
| Assuming having a lock is enough | Locks may be scoped wrongly or not cover the full operation | Verify invariants under real interleavings |
| Treating every stale read as a bug | False positives on eventual consistency systems | Cross-check guarantees and authoritative sources |
| Checking only responses | Misses side effects or corrupted final data | Check responses alongside persisted state and events |
| Using sleep to trigger races | Unstable tests | Use barriers, latches, or controlled schedulers |
| Ignoring retries and duplicates | One intent may produce effects multiple times | Add uniqueness/idempotency invariants |
| Not identifying the owner | Multiple services mutate one state without rules | Explicitly document authoritative source and update rights |

## 17. Application workflow

1. **Read requirements and business flows:** identify resources, actors, states, and side effects.
2. **List shared state:** include memory, databases, caches, queues, files, and external services.
3. **Identify owners and access patterns:** who reads, who writes, which operations can overlap.
4. **Decompose multi-step operations:** find read-modify-write, check-then-act, and transaction boundaries.
5. **Write invariants:** express as concrete conditions, stating scope and counted states.
6. **Identify guarantees:** atomicity, ordering, consistency, retries, and liveness.
7. **Select protection mechanisms to verify:** locks, versions, constraints, atomic updates, or deduplication.
8. **Design interleavings:** choose orderings likely to break invariants and control them with barriers/hooks.
9. **Define oracles and evidence:** responses, final state, ledger, events, and logs.
10. **Trace and maintain:** link tests to requirements, resources, invariants, and synchronization mechanisms.

### 17.1. Review checklist

- Has shared state been identified at every layer, including caches and external services?
- Has local state been distinguished from shared data?
- Have owners, readers, and writers been identified?
- Are there read-modify-write or check-then-act operations?
- Are invariants written as concrete, testable conditions?
- Is the invariant scope record, aggregate, or system-wide?
- Have preconditions, postconditions, invariants, and liveness been distinguished?
- Has the timing when invariants must be preserved been defined?
- Are guarantees for atomicity, ordering, and consistency clear?
- Do tests create concurrent interleavings reproducibly?
- Are final state and side effects verified instead of responses alone?
- Are data replicas evaluated under the right consistency model?
- Do test IDs trace back to requirements and invariants?

## 18. Conclusion

Identifying shared state is the first step toward understanding where and how multiple actors can affect the same data. Trace resources, owners, readers, writers, and read/check/write sequences. From business rules, express invariants as clear conditions, specifying scope and when those conditions must always hold.

Once invariants are defined, design tests with multiple actors and controlled interleavings; verify responses, committed state, side effects, and consistency guarantees. Locks, transactions, versions, or deduplication are only supporting mechanisms. The most important evidence is that the system preserves invariants under the valid execution schedules permitted by requirements.
