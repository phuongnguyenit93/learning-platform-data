# Race Conditions, Lost Updates, and Invariant Violations

A service can pass single-threaded testing yet still corrupt data when multiple requests simultaneously read and update a resource. Two requests may both see inventory count equal to one and both confirm an order; two workers may process the same message concurrently; a money transfer may update the source account but fail before updating the destination account. Individual requests may all return success, while the final state violates business rules.

These belong to the class of concurrency bugs. They are often difficult to reproduce because they depend on the interleaving order between operations, thread scheduling timing, network latency, transaction isolation, retries, and failover. A single error-free run does not prove a system is safe under concurrent operations.

Reliability testing must identify business invariants, create intentional interleavings, test for race conditions and lost updates, and verify protection mechanisms in the database, application, and distributed services. Results must be reconciled against final data and operation history, not solely from individual request responses.

## 1. What is a race condition?

A race condition occurs when the outcome of an operation depends on the execution order or timing of concurrent activities, while that order is not sufficiently controlled to guarantee a correct result.

For example, a ticketing system with one seat remaining:

1. Request A reads `available = 1`.
2. Request B also reads `available = 1`.
3. A checks there is enough availability and decides to book the ticket.
4. B also checks there is enough availability and decides to book the ticket.
5. Both record a successful booking.

Without synchronization or atomic updates, the system can sell two tickets for one seat. Each individual request observed a valid condition, but that condition was no longer true at the moment both wrote.

Race conditions do not only appear in databases. They can happen between:

- Two threads in the same process.
- Two processes on the same machine.
- Multiple replicas of a service.
- Multiple consumers reading the same queue.
- Multiple services updating the same business entity.
- A background operation and a user request.
- An old process continuing to write after its lease has moved to a new process.

### 1.1. Interleaving

Interleaving is how the steps of multiple operations interweave with one another. A correct design must ensure every permitted interleaving preserves required invariants.

Example of two counter increment operations:

```text
Initial value: counter = 10

Worker A: read counter -> 10
Worker B: read counter -> 10
Worker A: compute 10 + 1 -> 11
Worker B: compute 10 + 1 -> 11
Worker A: write 11
Worker B: write 11
```

The final result is 11 even though two increment operations succeeded. One update has been lost. If the operations had executed sequentially, the result would be 12.

### 1.2. A race is not synonymous with a random error

A race condition can recur very consistently when interleaving conditions are the same. Conversely, a random network or resource failure is not necessarily a race condition. To determine root cause, record:

- Which operations access the same resource.
- Where read, check, and write steps occur.
- Transaction boundaries and isolation levels.
- Locks, versions, or compare-and-swap mechanisms used.
- Order of start, commit, and completion.
- Whether retries, timeouts, or process restarts intervened.

## 2. Lost updates

A lost update occurs when two or more operations read the same data version, compute separate results, and overwrite each other. An accepted update is no longer reflected in the final state.

### 2.1. Counter example

Suppose `counter = 10`. Two requests execute concurrently:

```text
value = read(counter)
write(counter, value + 1)
```

If both read before either writes, both compute 11. The final result only increases by one.

### 2.2. Account balance example

An account has a balance of 1,000. Two concurrent transactions:

- A deducts 200.
- B deducts 300.

If both read balance 1,000 and then write 800 and 700 respectively, the later transaction can overwrite the earlier one. The final balance becomes 700 instead of 500. If the ledger still records both transactions, the aggregated balance and materialized balance may diverge.

### 2.3. Profile update example

Two people edit the same profile simultaneously:

- A changes the address.
- B changes the phone number.

If each client submits the entire old record with one changed field, the later operation can overwrite the earlier operation's change. This is still a lost update even though two users edited two different fields.

### 2.4. How to detect

To detect lost updates:

1. Initialize a known starting value.
2. Send multiple concurrent updates to the same record or business key.
3. Record the count of operations acknowledged as successful.
4. Read the final state from the authoritative source.
5. Compute the expected result from all accepted operations.
6. Compare final data, version, and audit history.

Do not check only HTTP 200 responses or successful request counts. If ten requests return success but the counter only increments by nine, the system lost an update.

## 3. Business invariants

An invariant is a condition that must always hold in every valid state of the system. Concurrency testing should start from invariants rather than starting only from endpoints.

Examples:

- Account balance must not be negative if business rules forbid overdrafts.
- Total debits and credits of a transaction must balance.
- Sold tickets must not exceed capacity.
- One reservation can be confirmed for only one order.
- One idempotency key does not produce multiple business effects.
- A `PAID` order must have a corresponding payment record.
- A message produces only one final business outcome, even if delivered multiple times.
- Entity version must not regress.
- A job has only one valid worker holding execution ownership at a time.
- Available inventory quantity is non-negative and does not exceed total physical stock.

### 3.1. State invariants and transition invariants

**State invariants** check data at a point in time. For example, `available_stock >= 0`.

**Transition invariants** check the relationship between before and after states. For example, transferring 100 must decrease the source account by 100 and increase the destination account by 100, while keeping the sum of balances unchanged.

A system may satisfy a state invariant at the end while still producing wrong intermediate side effects. For example, an order is created twice and one record is deleted to fix it; final data looks right, yet two emails or two payment requests were emitted. Check events, ledgers, audits, and external side effects as well.

### 3.2. Invariants must be checked at the right scope

An invariant may apply:

- Within a single row or entity.
- Across multiple rows in the same database.
- Across an aggregate or tenant.
- Across multiple services.
- Across the whole system or over a time window.

If an invariant spans multiple rows, checking each row individually may miss violations. If an invariant spans multiple services, a single database query is insufficient; reconcile by business key or workflow ID.

## 4. Common concurrency anomaly types

| Anomaly type | Description | Example |
|---|---|---|
| Lost update | Overwriting an already accepted update | Two requests increment a counter |
| Dirty read | Reading uncommitted data from another transaction | Reading a temporary balance before the source transaction rolls back |
| Non-repeatable read | The same row yields different values within one transaction | Reading price before and after another transaction updates it |
| Phantom read | Re-running the same query predicate returns a changed row set | Counting reservations twice yields different counts |
| Write skew | Transactions read the same snapshot and write different rows, violating a shared invariant | Two doctors both leave shift because each saw the other still on duty |
| Check-then-act race | Checking a condition and acting, while the condition changes in between | Checking stock then creating a reservation |
| TOCTOU | Time-of-check and time-of-use are separated, allowing state to change | Checking file permissions then opening the file after path swap |
| Duplicate execution | The same business effect executes multiple times | Two workers process the same job |
| Stale write | An old client or replica overwrites a newer version | An outdated form saves back the full record |
| Split ownership | Two workers both believe they hold processing ownership | Lease expires while old worker keeps writing |

Not every database management system allows every anomaly at every isolation level. Read the semantics of the database in use and write tests to verify actual behavior.

## 5. Write skew and multi-record invariant violations

Write skew is an anomaly that can occur when two transactions read a snapshot satisfying an invariant and then update different records such that the combined state is no longer valid.

For example, an on-call schedule has two staff members A and B, and the rule requires at least one person on call at all times:

1. Transaction A reads that both A and B are on call.
2. Transaction B also reads that both A and B are on call.
3. A sets A's status to `OFF`.
4. B sets B's status to `OFF`.
5. Both transactions write different rows and commit.

Neither transaction conflicts at the row level, yet the final state leaves nobody on call. An invariant across the dataset has been violated.

Protection approaches can include:

- Using a strong enough isolation level such as `SERIALIZABLE` if supported by the database and the cost is acceptable.
- Locking a row representing the invariant or aggregate.
- Designing data so contending operations compete on the same constraint/record.
- Using appropriate constraints or triggers.
- Moving the decision into a service/transaction that owns the invariant.

Do not add locks arbitrarily without identifying the invariant being protected. Locking the wrong scope can still let write skew slip through or degrade throughput unnecessarily.

## 6. Transaction isolation and limits of each level

Isolation levels define how much concurrent transactions can observe one another's effects. Names and implementation details can vary across databases.

| Isolation level | General guarantee | What to test |
|---|---|---|
| Read Uncommitted | May read uncommitted data in systems supporting this level | Dirty reads and transient data |
| Read Committed | Reads only committed data; repeated reads may see newer versions | Non-repeatable reads, lost updates depending on update style and database |
| Repeatable Read | Keeps read rows stable per database semantics | Phantoms and write skew depending on implementation |
| Snapshot Isolation | Transactions read a consistent snapshot; write conflicts can be detected | Write skew across different rows |
| Serializable | Outcome equivalent to a valid serial execution order | Serialization failures, retries, and throughput |

Do not infer behavior from isolation level names alone. For instance, one database's Repeatable Read may use snapshot isolation; another may use locks or another mechanism. Verify documentation and actual engine behavior.

### 6.1. Serializable may require retries

A database may reject a transaction to preserve outcomes equivalent to serial execution. The application must recognize serialization failures and retry the entire transaction per policy.

Testing must verify:

- A rejected transaction leaves no partial effects.
- Retries re-execute all logic from a fresh snapshot.
- Retries have limits and backoff.
- External side effects are not duplicated when the transaction is retried.
- If the retry budget is exhausted, the caller receives a clear error and the workflow is not marked successful.

Do not retry only the last statement if business decisions depended on values read earlier. Re-run the entire transaction unit according to contract.

## 7. Mechanisms to prevent lost updates and race conditions

### 7.1. Atomic operations

If the database supports atomic updates, perform the calculation and write within a single statement rather than reading into the application and writing back.

Example counter increment:

```sql
UPDATE counters
SET value = value + 1
WHERE counter_id = 'requests';
```

Example conditional inventory deduction:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42'
  AND available >= 1;
```

The application checks the affected row count. If zero rows were updated, either the condition is no longer met or the SKU does not exist. Distinguish the two cases if business rules require it.

Atomic updates shrink the race window between read and write. However, they do not automatically resolve invariants spanning multiple tables or multiple services.

### 7.2. Optimistic concurrency control

Optimistic locking uses a version or token to detect whether a record changed since it was read.

Example:

```sql
UPDATE account_profile
SET phone = '0900000000',
    version = version + 1
WHERE account_id = 'A-100'
  AND version = 7;
```

If row count equals 1, the update applied on the expected version. If zero, the record changed or no longer exists; the application must re-read, merge, or report conflict per business rules.

What to test:

- Two updates with the same version cannot both succeed when policy requires a single winner.
- A client receiving a conflict does not silently overwrite newer data.
- Retries read the new version and recompute correctly.
- Versions do not reset or regress after restore/failover.
- Every write path honors the version check.

If one endpoint uses optimistic locking while a background job bypasses the version condition, lost updates can still occur.

### 7.3. Pessimistic locking

Pessimistic locking locks a resource before reading or updating so other transactions cannot perform conflicting operations while the lock is held.

Example:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE sku = 'SKU-42'
FOR UPDATE;

-- Check available and update within the same transaction.

COMMIT;
```

Locks should be held for the transaction and released on commit or rollback. Testing should verify:

- Whether competing transactions actually wait or are rejected.
- Whether lock timeouts are handled properly.
- Whether deadlocks are detected and safely retried.
- Whether transactions hold locks too long due to internal network calls.
- Whether locks are released when a process or connection disconnects.

Avoid holding database locks while calling slow external APIs whenever possible. Doing so can spread lock contention and exhaust connection pools.

### 7.4. Unique constraints and conditional writes

Some races are best prevented by constraints where data is written:

- Unique constraint on idempotency keys.
- Unique constraint for one active reservation per business key.
- Check constraint for non-negative values.
- Conditional update to transition status from `PENDING` to `CONFIRMED` only once.

Example conditional state transition:

```sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE order_id = 'ORD-501'
  AND status = 'PENDING';
```

The application considers the state transition successful only if exactly one row was updated. A subsequent update cannot transition from `PENDING` again because the predicate no longer matches.

### 7.5. Compare-and-swap

Compare-and-swap (CAS) updates a value only if the current value still equals the observed value. CAS is commonly used in atomic variables, caches, key-value stores, or APIs with ETag/version headers.

HTTP example:

- Client reads resource with version/ETag `v7`.
- Client sends update with `If-Match: v7`.
- Server writes only if version is still `v7`.
- If the resource changed, server returns conflict/precondition failed.

Testing must verify that two clients both sending `v7` cannot both overwrite successfully under the same condition.

## 8. Concurrency across multiple services and workers

### 8.1. Idempotency is not mutual exclusion

Idempotency ensures repeating the same operation identity does not produce additional business effects. Mutual exclusion limits the number of operations executing concurrently on a resource. The two mechanisms solve different problems.

For example, two workers receive the same message:

- Idempotency/deduplication prevents duplicate processing from creating an extra payment.
- Locking or partition ownership prevents two workers from processing at the exact same moment.

A system still needs idempotency even with locks, because a worker can crash after committing but before acknowledging. Conversely, idempotency does not prevent two workers from simultaneously burning CPU, holding locks, or sending requests to dependencies.

### 8.2. Distributed locks and leases

Distributed locks can coordinate processing ownership across multiple instances. A lease typically has a time limit; if a worker fails to renew it, ownership can transfer to another worker.

Risks:

- Old worker pauses for a long time and does not know its lease expired.
- New worker acquires the lease and starts processing.
- Old worker resumes running and writes after waking up.
- Both workers execute side effects.

A control-plane lock alone is insufficient if the write target does not verify current ownership. Increasing monotonic fencing tokens can be used; the target storage or service accepts only operations carrying the latest token.

### 8.3. Queues and partition ownership

Consumer groups often assign partitions or messages across workers. During rebalancing, a partition can move from an old worker to a new worker. Testing must verify:

- The old worker stops processing the partition after losing ownership.
- Offsets are committed only up to durably processed positions.
- The new worker starts from a valid checkpoint.
- Redelivered messages do not create duplicate side effects.
- Per-partition ordering is preserved if required by business rules.

### 8.4. Multiple services updating the same business entity

If multiple services write state for one business entity, define the owner of each field or aggregate. Avoid letting two services independently decide the same invariant without a coordination protocol.

Approaches include:

- One service owning state transitions.
- Versioned and conditional commands.
- Sequenced/versioned events.
- Sagas with compensation.
- Reconciliation to detect discrepancies.

An eventually consistent system may temporarily exhibit different states across services. What must be tested is that states converge within deadline and never violate invariants that are forbidden from breaking even temporarily.

## 9. Designing reproducible concurrency tests

### 9.1. Identify the contended resource

Before generating load, explicitly document:

- Contended entity, row, key, partition, or aggregate.
- Related read/write operations.
- Invariants that must hold.
- Transaction boundaries.
- Isolation level and lock/version mechanisms.
- Which operations can retry or produce side effects.

Without knowing the contended resource, a large stress test may generate heavy load yet never trigger the specific race being sought.

### 9.2. Use barriers to force interleaving

A test can use barriers or latches to synchronize multiple workers at critical points:

1. Initialize a record with a known value.
2. Open two independent database sessions.
3. Have both sessions read the same version.
4. Pause both at a barrier after the read step.
5. Simultaneously allow both sessions to proceed with writing.
6. Read the final state and check invariants.

This makes races much easier to reproduce than simply increasing random request volume. Barriers belong only in the test harness; never add wait logic to production code.

### 9.3. Test multiple concurrency levels

Run at multiple levels:

- One worker to confirm baseline behavior.
- Two workers to force a simple race.
- Moderate worker counts to test lock contention.
- Higher levels to test throughput, queues, and tail latency.
- Hot keys so many operations contend on the same resource.
- Wide key distributions to compare against low-contention load.

Record actual concurrency, not just configured thread count. Connection pools, schedulers, and worker limits can make actual concurrent operations lower than expected.

### 9.4. Test different execution orders

For two operations A and B, test:

- A starts first, B commits first.
- B starts first, A commits first.
- Both read the same snapshot.
- One operation is delayed before commit.
- One operation times out after commit.
- One operation retries while the other is still running.
- Process restart or failover in between.

A test that exercises only one interleaving may miss other execution paths.

### 9.5. Stress tests and deterministic tests

**Deterministic concurrency tests** intentionally synchronize workers to produce a specific interleaving. They are useful for reproducing known races.

**Stress tests** generate high load or varied interleavings to uncover unknown bugs. They are useful for exploration but can be hard to reproduce.

Use both:

- Deterministic tests to verify protection mechanisms.
- Stress tests to discover races under diverse execution schedules.
- When a bug is found, record seed, request IDs, transaction IDs, event order, and timestamps for reproduction.

## 10. Test example: two requests booking the last available slot

Suppose the `inventory` table has a SKU with `available = 1`. Two concurrent requests attempt to reserve one unit.

### 10.1. Invariants

After both requests finish:

- Successful reservations do not exceed one.
- `available` is non-negative.
- Total reserved quantity does not exceed initial stock.
- The rejected request receives a clear business outcome.

### 10.2. Scenario

1. Reset inventory to `available = 1`.
2. Create two requests with two distinct order IDs.
3. Synchronize both requests to start together at the reserve step.
4. Send concurrently.
5. Wait for both to finish.
6. Read inventory and reservations from the authoritative source.
7. Verify exactly one reservation succeeded and `available = 0`, or an equivalent design-compliant result.

### 10.3. Verifiable protection approach

One approach is a conditional update:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42'
  AND available >= 1;
```

Only the request that updates one row is allowed to proceed with creating the reservation. The other request must receive an out-of-stock or appropriate conflict outcome.

If reservations and inventory reside in two separate services, workflow state, idempotency, and compensation are also needed. A local conditional update alone cannot protect cross-service invariants.

## 11. Test example: transferring money between two accounts

Suppose account A has 500 and account B has 100. Two concurrent transactions:

- T1 transfers 300 from A to B.
- T2 transfers 250 from A to B.

Invariants:

- Total balance `A + B` remains unchanged.
- Neither account goes negative if overdrafts are disallowed.
- Each transfer is recorded only once.
- Debit and credit of the same transfer both complete according to the transaction contract.

Valid outcomes can be:

- Only T1 succeeds: `A = 200, B = 400`.
- Only T2 succeeds: `A = 250, B = 350`.
- Both are rejected: `A = 500, B = 100`.

Invalid outcomes occur if both report success while A only decreases by 300 and B increases by 300; or A decreases without B increasing; or total balance changes outside defined fees.

If both accounts reside in the same database, a single transaction covering debit and credit with balance checks and consistent lock ordering can be used. If the accounts reside in two services, sagas/ledgers and compensation are required; tests must cover failures after debit but before credit.

## 12. Lock contention, deadlock, and starvation

### 12.1. Lock contention

Lock contention happens when multiple transactions need the same lock simultaneously. Mild contention can be normal; high contention increases wait times, reduces throughput, and raises p99 latency.

Monitor:

- Lock wait duration.
- Number of waiting transactions.
- Lock timeouts.
- Throughput as concurrency rises.
- Transaction duration.
- Hot keys or heavily contended rows.

A lock that correctly protects invariants yet is held too long can cause the service to miss SLOs. Testing must evaluate both correctness and performance.

### 12.2. Deadlock

A deadlock occurs when transactions hold resources and wait on one another, forming a wait cycle.

Example:

- T1 locks row A then waits for row B.
- T2 locks row B then waits for row A.

Databases typically detect deadlocks and abort one transaction. The application must handle the error and retry the full transaction with limits and backoff.

Reduce risk by:

- Acquiring locks on resources in a consistent order.
- Keeping transactions short.
- Avoiding network calls while holding locks.
- Locking only necessary rows.
- Having timeouts and observing lock waits.

### 12.3. Starvation

Starvation occurs when an operation repeatedly fails to acquire resources or locks because other operations are always prioritized. It can leave a tenant or request waiting indefinitely even when overall throughput looks good.

Testing must measure wait time by group, tenant, or job type, not only system-wide averages. Define fairness policies and wait-time bounds if business rules require them.

## 13. Retries can worsen race conditions

When a request times out, the client may retry while the first request is still running. Two executions can concurrently update the same resource.

Example:

1. Request A sends a reservation command.
2. The server starts processing, but the response is delayed.
3. The client times out and sends retry B.
4. Both A and B process the same order.
5. Without idempotency, both may reserve stock or emit events.

Mitigations:

- Use an idempotency key stable across retries.
- Persist operation state and results durably.
- Enforce unique constraints on operation identity.
- Set appropriate timeouts and retry budgets.
- Do not retry unsafe failures.
- Look up unknown outcomes before creating a new operation.

Testing must intentionally inject response delays after commit to verify retries do not produce duplicate side effects.

## 14. Observability and evidence collection

### 14.1. Metrics

Monitor:

- Request success/error rate by operation.
- p50/p95/p99 latency.
- Committed, rolled-back, and serialization-failed transaction counts.
- Optimistic conflict count.
- Lock wait, lock timeout, and deadlock count.
- Active/waiting connection pool counts.
- Worker concurrency and queue depth.
- Retry count and idempotency conflicts.
- Duplicate suppression count.
- Invariant violation count.
- Reconciliation backlog.

### 14.2. Logs and traces

Attach correlatable fields:

- Request ID and correlation ID.
- Business key or entity ID.
- Transaction ID.
- Idempotency key (masked/hashed if needed).
- Version before and after update.
- Worker/instance ID.
- Attempt number.
- Timestamps for start, read, lock, commit, and completion.
- Conflict, retry, or rollback outcomes.

Do not log secrets or sensitive data. Avoid high-cardinality request IDs or entity IDs in metric labels; use logs and traces for detailed queries.

### 14.3. Final data verification

After the test, query the authoritative source and verify:

- Number of acknowledged operations versus number of data changes.
- Whether counters or totals are accurate.
- No negative values or exceeded bounds.
- Versions did not regress.
- No duplicate business keys.
- Ledgers and projections match within consistency deadlines.
- Events and side effects were not emitted repeatedly outside policy.

## 15. Procedure for testing race conditions

**Step 1 — Define invariants.** Write the conditions that must hold before and after all concurrent operations.

**Step 2 — Identify contended resources.** Select the row, key, aggregate, partition, or workflow.

**Step 3 — Review protection mechanisms.** Document isolation levels, locks, versions, CAS, constraints, idempotency, and ownership.

**Step 4 — Prepare baseline data.** Use unique IDs and reconcilable states.

**Step 5 — Force interleaving.** Use barriers/latches or fault delays at read, check, commit, and response points.

**Step 6 — Scale concurrency.** Test two workers, many workers, hot keys, and wide key distributions.

**Step 7 — Inject retries/restarts.** Create post-commit timeouts, worker restarts, or lease transitions.

**Step 8 — Reconcile.** Check responses, transaction logs, final data, events, side effects, and invariants.

**Step 9 — Evaluate performance.** Measure lock waits, conflicts, throughput, p99, and queues as concurrency increases.

**Step 10 — Repeat and record evidence.** Save seeds, interleavings, request IDs, transaction IDs, and outcomes for reproduction.

## 16. Common evaluation errors

- **Checking responses only:** multiple requests can all succeed while final data is wrong.
- **Running single-threaded only:** fails to produce interleavings that cause races.
- **Stressing without invariants:** high load without knowing what counts as incorrect.
- **Assuming the ORM protects automatically:** read-modify-write through an ORM can still lose updates.
- **Relying on a lock in only one layer:** another worker or service can bypass that lock.
- **Using idempotency instead of mutual exclusion:** prevents duplicate effects but does not necessarily prevent contention or concurrent execution.
- **Using locks without fencing:** an old worker can still write after lease expiry.
- **Retrying single statements:** decisions based on stale snapshots can still be wrong.
- **Not checking write skew:** transactions write different rows yet violate a shared invariant.
- **Not checking side effects:** database looks right while emails, payments, or events duplicate.
- **Checking totals only:** two errors can cancel out in aggregate quantities.
- **Not measuring lock waits:** correctness passes while latency and throughput degrade severely.

## 17. Checklist for test reports

| Group | Verification question |
|---|---|
| Invariant | Which business condition must always hold and at what scope? |
| Contention target | Which requests/workers access the same resource? |
| Interleaving | Were two or more read/write operations forced to interleave? |
| Isolation | What are the database isolation level and actual semantics? |
| Protection | Where are atomic updates, locks, versions, CAS, or constraints applied? |
| Lost update | Are all acknowledged updates fully reflected in the final state? |
| Write skew | Do transactions writing different rows violate any shared invariant? |
| Retry | Do post-commit timeouts create duplicates or overwrites? |
| Distributed ownership | Do leases, locks, and fencing stop old workers from writing? |
| Side effects | Are events, payments, emails, reservations, or jobs duplicated? |
| Performance | How do lock waits, deadlocks, conflicts, p99, and throughput change? |
| Reconciliation | Do ledgers, projections, events, and final data match? |
| Evidence | Are request IDs, transaction IDs, versions, traces, and commit histories saved? |

## 18. Conclusion template

**Objective:** [race/lost update/invariant under test].

**Contended resource:** [entity, row, key, partition, or workflow].

**Invariant:** [pre/post condition that must always hold].

**Protection mechanism:** [isolation, atomic operation, lock, version, CAS, constraint, idempotency, or fencing].

**Test design:** [concurrency, barrier/interleaving, workload, retry, timeout, and restart].

**Results:** [succeeded/failed requests, transaction commits/rollbacks, versions, and final state].

**Correctness:** [lost updates, duplicates, write skew, invariant violations, and reconciliation].

**Performance:** [lock wait, deadlocks, conflict rate, throughput, p95/p99, and queues].

**Limitations:** [untested interleavings, repetition count, database semantics, or environment].

**Conclusion:** [pass/fail criteria, remaining risks, and next actions].

## 19. Takeaways

A race condition is a bug dependent on execution order; a lost update is when an accepted update gets overwritten or lost. Invariant violations can occur even when each individual transaction is valid, especially with write skew or multi-service workflows.

Testing must start from business invariants, create reproducible interleavings, verify protection mechanisms where data is written, and reconcile the final state. Atomic updates, optimistic/pessimistic locking, isolation, constraints, CAS, idempotency, and fencing have different protection scopes; no single mechanism prevents every race. Reliability evaluation must cover both correctness and performance: lock contention, deadlocks, starvation, retries, and tail latency. Only when every acknowledged operation is accurately reflected, side effects are not duplicated, and invariants hold under concurrent load does a system have credible evidence of concurrency safety.
