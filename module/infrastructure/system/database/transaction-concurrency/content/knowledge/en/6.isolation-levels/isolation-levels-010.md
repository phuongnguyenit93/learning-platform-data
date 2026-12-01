# Trade-Offs Among Lock Waits, Transaction Aborts, Data Freshness, and Throughput

When multiple transactions access a database concurrently, a stronger isolation level is not simply "better" in every situation. One choice may give operations a more consistent view of data while increasing snapshot retention time, lock waits, or the number of transactions aborted due to conflicts. Conversely, an isolation level allowing more concurrency may increase throughput, while forcing the application to accept data changing between statements and to protect critical business invariants itself.

Four factors to weigh are:

- **Lock wait:** a transaction must wait for another transaction to release a locked resource.
- **Transaction abort:** the database refuses to complete a transaction due to deadlock, serialization conflict, timeout, or other errors; the application may need to re-run the entire transaction.
- **Data freshness:** how recently committed changes are reflected in reads and whether different data items share the same snapshot point.
- **Throughput:** the amount of business work completed per unit of time, not merely the number of SQL statements sent to the database.

The design goal is to pick a mechanism that guarantees the right invariants at an acceptable operational cost. No single isolation level is optimal for all workloads.

## 1. The Four Factors and Their Relationships

### Lock Wait

Locks coordinate transactions when they simultaneously want to modify or lock a resource. If T1 holds a lock on row A while T2 needs to update A, T2 may have to wait for T1 to commit or roll back.

Wait time depends on many factors: how long the lock-holding transaction stays open, number of contending transactions, lock acquisition order, indexes and scanned data range, execution plans, and database configuration.

A fast statement can turn into a slow request if it waits a long time for a lock. Therefore, distinguish **query execution time** from **lock wait time**.

### Transaction Abort

The database may proactively abort a transaction to protect correctness or break a wait cycle. Examples:

- Deadlock: two transactions wait on each other's locks.
- Serialization failure: an interleaving cannot be accepted at Serializable level.
- Lock timeout or statement timeout: the transaction/statement exceeds a time limit.
- Constraint violation: an operation violates a data constraint.
- Connection failure: the session is lost or cannot continue.

Not every error should be retried. Serialization failures can usually retry the entire transaction; a duplicate key caused by a user submitting an existing ID is usually a business error to handle differently.

### Data Freshness

A query can read recently committed data, yet freshness must be understood relative to **its snapshot**. A snapshot fixed before the latest commit will not mutate mid-query merely because another transaction just committed.

Freshness and consistency are also two distinct requirements:

- Reading at a newer snapshot can include more recent commits in the results.
- Reading multiple statements from one fixed snapshot provides a consistent view, even though that snapshot is older than the latest state.
- Reading each metric at its own snapshot can provide fresher information per metric, without guaranteeing they reflect the same point in time.

### Throughput

Throughput is commonly measured in successful transactions per second (TPS), or completed business requests per second. It is influenced by execution time, locks, I/O, CPU, network, connection pools, retries, and transaction aborts.

If a system receives 1,000 requests/second while 30% of transactions abort and retry multiple times, raw statement volume may be huge while successful business work stays low. Track both **attempts** and **successful commits**.

## 2. Isolation Level Is Part of the Decision, Not the Whole Solution

Common SQL isolation levels:

| Level | General Guarantee/Characteristic | Trade-Offs to Watch |
|---|---|---|
| READ UNCOMMITTED | Weakest guarantee in the SQL model; dirty reads may be permitted | Can observe uncommitted data; some engines promote this level higher |
| READ COMMITTED | Does not read uncommitted data under normal semantics; snapshots are typically per-statement in PostgreSQL | Multiple reads can see different commits; read skew/non-repeatable/phantoms vary by engine |
| REPEATABLE READ | Maintains a more stable read view within a transaction | Snapshots may be staler; implementations vary; write skew can still happen on some engines |
| SERIALIZABLE | Successfully committed transactions are equivalent to a serial order | Can increase waits, conflicts, or aborts/retries; cost depends on engine and workload |

Do not read this table as a fixed performance ranking. Two DBMSs can implement the same isolation name with different mechanisms. An engine using range locks can increase lock waits; an engine using MVCC and dependency tracking may block reads less while aborting transactions upon detecting conflicts.

Know which actual database is running, where isolation is configured, how the transaction manager is set up, and whether the driver passes the configuration accurately.

## 3. Locking and MVCC Create Different Kinds of Trade-Offs

### Pessimistic Locking

With pessimistic locking, a transaction acquires locks before or while reading/writing to prevent conflicting operations from occurring concurrently.

PostgreSQL example:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE sku = 'BOOK-01'
FOR UPDATE;

-- Check quantity and update while holding the lock.
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'BOOK-01' AND quantity > 0;

COMMIT;
```

Other transactions wanting to lock/modify that row may have to wait. Pessimistic locking fits when contention occurs frequently or when a read-then-write operation needs an explicit protection zone.

Trade-offs:

- Creates lock waits when multiple transactions need the same resource.
- The longer a transaction holds locks, the longer the queue behind it grows.
- Locking multiple rows in inconsistent orders can cause deadlocks.
- Locking existing rows does not necessarily protect a predicate or nonexistent rows.
- If a transaction performs external work outside the database while holding locks, blocking time can spike sharply.

### MVCC (Multi-Version Concurrency Control)

MVCC lets a transaction read a data version matching its snapshot instead of always blocking writers. In PostgreSQL, ordinary reads under MVCC generally do not block writes, and writes do not need to block ordinary reads.

Trade-offs:

- Old versions must be retained while any active snapshot needs them.
- Long transactions can hold snapshots open, delaying reclamation of old versions.
- Transactions writing the same row can still wait or conflict.
- A stable snapshot does not automatically solve all multi-row invariants; write skew can occur at snapshot isolation.
- Serializable mechanisms may need dependency tracking and transaction aborts.

MVCC does not mean "the database no longer uses locks". Databases still use locks for writes, DDL, locking reads, constraints, and other coordination scenarios.

### Operational Comparison

| Question | Pessimistic Locking | MVCC / Snapshot |
|---|---|---|
| Do readers wait for writers? | Possibly, depending on lock type and engine | Ordinary reads typically read matching versions without waiting for writers |
| Can writers wait for writers? | Yes, on the same resource | Yes, especially when updating the same row |
| How to protect read-then-write? | Lock resources before deciding | Use appropriate isolation, conflict checks, or lock coordination |
| Risk of long transactions | Holds locks, blocks other transactions | Retains snapshots/old versions, and may still hold locks if writing |
| Main multi-row hazard | Deadlocks and contention | Write skew/serialization conflicts depending on level and engine |

## 4. Lock Waits: Why Short Transactions Matter

Suppose T1 locks row A, then calls a payment API taking 2 seconds before updating and committing. Meanwhile, T2 and T3 also need to update A.

```text
T1: BEGIN
T1: UPDATE A             -> holds lock on A
T1: call external API    -> waits 2 seconds
T2: UPDATE A             -> waits on T1
T3: UPDATE A             -> waits on T1
T1: COMMIT
T2: proceeds
T3: proceeds
```

If T1 only needed 20 ms for the database update yet held the lock for 2 seconds waiting on an API, it dramatically increases wait time for other transactions.

Principles for reducing lock waits:

1. Keep transactions short, enclosing only database operations that must be atomic.
2. Never wait on user input, make HTTP calls, send emails, or process files while holding locks.
3. Lock multiple resources in a deterministic order, such as ascending account ID.
4. Use appropriate indexes to avoid scanning too many rows and acquiring unintended locks.
5. Verify the exact scope of locking reads and WHERE clauses.
6. Set timeouts deliberately, understanding whether timeouts abort the statement or the transaction per engine/configuration.

### Consistent Lock Ordering Reduces Deadlocks

Two funds-transfer transactions might lock accounts in opposite orders:

```text
T1: locks A -> needs B
T2: locks B -> needs A
```

If each holds its first lock, they wait on each other in a cycle. One strategy is to always lock the account with the smaller ID first:

```sql
BEGIN;

SELECT account_id, balance
FROM account
WHERE account_id IN (:accountA, :accountB)
ORDER BY account_id
FOR UPDATE;

-- After acquiring locks in the same order, execute the transfer.

COMMIT;
```

This strategy eliminates one common cause of deadlocks, though it cannot eliminate all deadlocks: databases involve multiple lock types and execution paths. Applications must still handle deadlock errors if they occur.

## 5. Transaction Aborts: The Cost Is More Than an Exception

An aborted transaction already consumed resources reading, computing, acquiring locks, or writing data before rolling back. On retry, that work must be repeated.

Example under SERIALIZABLE:

```text
Attempt 1:
  BEGIN
  read limit
  read accounts
  compute
  write row A
  serialization failure
  ROLLBACK

Attempt 2:
  new BEGIN
  re-read limit
  re-read accounts
  re-compute
  write row A
  COMMIT
```

Retry cost grows with the number of aborted transactions and the amount of repeated work. If transaction logic is long or runs expensive queries, a high abort rate can reduce throughput.

### Do Not Mechanically Retry Only the End of a Transaction

On a serialization failure, the data the transaction already read may be why its decision is no longer valid. Re-running only the final UPDATE reuses a decision made on a stale snapshot.

The right way is to retry the **entire business unit** in a new transaction:

- Start a new transaction.
- Re-read relevant rows and conditions.
- Re-check invariants.
- Re-compute.
- Write and commit.
- Cap retry attempts and apply backoff under high contention.

### Not Every Error Is Retryable

| Error Category | Example | Typically Appropriate Handling |
|---|---|---|
| Serialization conflict | PostgreSQL SQLSTATE 40001 | Roll back and retry entire transaction if business logic permits |
| Deadlock victim | PostgreSQL SQLSTATE 40P01 | Bounded full-transaction retry; review lock ordering |
| Duplicate key | SQLSTATE 23505 in PostgreSQL | Identify business duplicate, idempotency, or bad input; do not retry blindly |
| Check constraint violation | SQLSTATE 23514 | Fix data/logic or return a business error |
| Validation failure | Insufficient balance, limit exceeded | Usually return failure outcome; do not immediately retry same data |
| Connection loss before/during commit | Network error, SQLSTATE class 08, or timeout | Commit outcome may be uncertain; reconcile using request ID/idempotency |

### Retries Must Be Controlled

A sound retry policy needs:

- **Attempt bounds:** prevent infinite loops.
- **Backoff:** increase pause between attempts under high contention.
- **Jitter:** add randomness so multiple requests do not retry at the exact same instant.
- **Error classification:** retry only recoverable errors.
- **Idempotency:** protect business effects from duplicate execution.
- **Observability:** record retry counts, reasons, and final outcomes.

If a system is already overloaded, overly aggressive retries can cause an amplification loop: failed transactions spawn extra attempts, adding load, causing even more transactions to fail.

## 6. Data Freshness and Snapshot Stability

Data freshness is not simply "does a query see the latest commit?". There are at least three dimensions:

1. **Snapshot time:** at what point is the snapshot taken?
2. **Consistency scope:** one statement, one transaction, or multiple data sources?
3. **Staleness tolerance:** how stale may results be for the business use case?

### READ COMMITTED in PostgreSQL

Each ordinary SELECT uses its own snapshot. If another transaction commits between two statements, the later statement can see fresher data.

Advantages:
- Subsequent reads can see recent commits.
- Read transactions are not frozen at an old snapshot for their whole lifetime.
- Suits many independent CRUD operations.

Limitations:
- Multiple statements can exhibit read skew.
- A multi-step report can mix data from different points in time.
- Read-then-write decisions may need stronger protection.

### REPEATABLE READ / Transaction-Level Snapshot

In PostgreSQL, REPEATABLE READ uses a transaction-level snapshot for ordinary queries. Subsequent reads continue seeing the established state, even as other transactions commit new data.

Advantages:
- Multi-query reports can read one stable snapshot.
- Prevents non-repeatable reads and phantom reads under PostgreSQL's implementation.
- Prevents read skew across multiple SELECTs.

Limitations:
- Snapshots can lag behind current state.
- Long transactions can increase pressure to retain old versions.
- Does not automatically prevent write skew across different rows.
- Certain update conflicts can abort the transaction.

### SERIALIZABLE

Serializable guarantees successfully committed transactions have effects equivalent to a serial execution order. In PostgreSQL, Serializable Snapshot Isolation (SSI) tracks dangerous dependencies and may abort a transaction instead of blocking all operations upfront.

Advantages:
- Protects invariants with complex relationships across multiple rows better than pure snapshot isolation.
- Applications can reason using a serial transaction model for committed transactions.

Limitations:
- Serialization failures can occur, requiring retries.
- Retries increase execution work and latency.
- Long transactions or high-conflict workloads can increase abort rates.
- Must be measured on real workloads; cost cannot be deduced from the isolation level name alone.

## 7. An Illustrative Workload: Freshness vs. Throughput

Suppose a system serves two request types:

- **Dashboard:** reads multiple metrics for display, tolerating numbers shifting slightly across panels while updating frequently.
- **Limit enforcement:** reads total limit across multiple accounts and decides whether to allow or reject a new increase.

Using the same isolation level for both is rarely optimal.

| Workload | Priority | Potentially Suitable Mechanism |
|---|---|---|
| Fast-updating dashboard | Per-metric freshness and throughput | A single aggregate query or READ COMMITTED; disclose metric timestamp/freshness |
| Report requiring one consistent cutoff | Multi-read consistent snapshot | REPEATABLE READ or reporting snapshot |
| Check-then-update shared limit | Protecting cross-row invariant | Constraints/data model, coordinating lock, or SERIALIZABLE |
| Updating inventory for the same SKU | Do not oversell quantity | Conditional atomic UPDATE or row lock |
| Transfer between two accounts | Both sides commit or roll back, non-negative balance | Short transaction, ordered row locks, constraints, and affected row check |

A dashboard normally should not lock rows and slow down business transactions. Conversely, limit enforcement cannot simply raise data freshness by using READ COMMITTED if two transactions can decide on an old total and breach the cap.

## 8. Throughput: Why Higher Concurrency Does Not Always Mean Higher Throughput

Increasing concurrent requests can boost throughput up to a point. Once resources saturate or contention rises, extra concurrency can degrade performance.

Example:

```text
Low concurrency:
  little lock waiting
  CPU/I/O may be underutilized
  throughput rises as workers are added

Optimal concurrency:
  resources are well utilized
  lock waits and retries stay acceptable
  throughput reaches a healthy plateau

Excessive concurrency:
  many requests contend for the same locks
  long queues form
  context switching, retries, and timeouts spike
  latency rises and throughput can drop
```

You can picture a throughput curve rising toward saturation; beyond that point, contention and retries prevent successful work from scaling with incoming requests.

### Little's Law and Queues

A fundamental relationship in a stable system:

[
L = lambda W
]

Where:

- (L): average number of requests currently in the system.
- (lambda): throughput (completed requests per unit time).
- (W): average time a request spends in the system.

If lock wait time rises, (W) rises. With steady arrival rate, the number of waiting requests in the system (L) also rises. Connection pools can become exhausted by transactions waiting on locks, preventing other requests from obtaining a connection even before running any SQL.

Therefore, monitor latency percentiles (p50, p95, p99), pool waits, lock waits, transaction age, and successful throughput. Mean latency can hide a subset of requests blocked for a very long time.

## 9. Measurement Example: Fast Query, Slow Request

Suppose an inventory update request shows these numbers:

| Component | Time |
|---|---:|
| Waiting for connection from pool | 8 ms |
| Waiting for row lock | 450 ms |
| Executing UPDATE after acquiring lock | 4 ms |
| Commit and network round-trip | 3 ms |
| Approximate total time | 465 ms |

Optimizing the UPDATE from 4 ms down to 2 ms saves only 2 ms. The main problem is the 450 ms lock wait. You must find which transaction holds the lock and why it has not finished, rather than only tuning query syntax.

Another case:

| Component | Attempt 1 | Attempt 2 |
|---|---:|---:|
| Read/check | 12 ms | 12 ms |
| Write | 8 ms | 8 ms |
| Outcome | Serialization failure | Successful commit |
| Total application DB work | 20 ms | 20 ms |

The successful request performed 40 ms of DB work instead of 20 ms, excluding backoff time. If abort rates rise, throughput per unit of CPU can drop even without long lock waits.

These numbers only illustrate latency breakdown, not benchmark numbers for any specific DBMS.

## 10. Deadlocks, Timeouts, and Configurations to Consider

### Deadlock Timeout / Detection

The database can detect deadlocks and pick a victim transaction. In PostgreSQL, deadlock errors usually carry SQLSTATE `40P01`. Mitigation:
- Acquire locks in a consistent order.
- Keep transactions short.
- Avoid locking unnecessary rows.
- Use indexes so operations target the exact row set.
- Implement bounded retries for victim transactions.

Do not merely increase timeouts to "cure" deadlocks. A deadlock is a circular wait dependency; waiting longer does not break the cycle.

### Lock Timeout and Statement Timeout

PostgreSQL has distinct settings:
- `lock_timeout`: limits how long a statement waits to acquire a lock.
- `statement_timeout`: limits total execution time of a statement.
- `idle_in_transaction_session_timeout`: limits how long a session stays idle inside a transaction.

They do not share identical semantics. A timeout can fail a statement and put the current transaction into an aborted state; you must roll back or recover via savepoint. Applications must clean up transaction state before reusing connections.

### Application-Layer Transaction Timeouts

An HTTP timeout or client-side request timeout does not necessarily cancel the database transaction immediately. The client may give up while the server keeps running. Explicitly coordinate cancellation, database timeouts, and transaction cleanup; never assume a timeout at one layer automatically terminates all lower layers.

### Differences Across Databases

- PostgreSQL READ COMMITTED uses per-statement snapshots; locking reads and UPDATE have specific semantics when encountering concurrently updated rows.
- MySQL InnoDB uses MVCC for consistent reads; locking reads and writes have distinct locking rules, and default REPEATABLE READ differs in semantics from PostgreSQL.
- SQL Server can use traditional locking or row-versioning depending on isolation and database options such as READ_COMMITTED_SNAPSHOT / SNAPSHOT.
- Oracle uses statement-level read consistency and its own transaction consistency mechanisms.

You cannot port a lock-wait or snapshot schedule directly from one engine to another without verifying implementation and configuration. When switching databases or enabling row versioning, re-test critical concurrency scenarios.

## 11. JDBC: Managing Isolation and Bounded Retries

JDBC example using PostgreSQL SERIALIZABLE to protect a multi-row decision:

```java
public void applyLimitChange(DataSource dataSource, long groupId,
                             BigDecimal increase) throws SQLException {
    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_SERIALIZABLE);

            try {
                BigDecimal currentTotal =
                        readGroupTotal(connection, groupId);

                if (currentTotal.add(increase)
                        .compareTo(new BigDecimal("10000")) > 0) {
                    connection.rollback();
                    throw new IllegalStateException("Group limit exceeded");
                }

                updateOneAccount(connection, groupId, increase);
                connection.commit();
                return;

            } catch (SQLException ex) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }

                if (!isSerializationFailure(ex) || attempt == maxAttempts) {
                    throw ex;
                }
                // Connection closes at end of try; next attempt starts a new transaction.
            }
        }
    }
}

private boolean isSerializationFailure(SQLException ex) {
    for (SQLException current = ex;
         current != null;
         current = current.getNextException()) {
        if ("40001".equals(current.getSQLState())) {
            return true;
        }
    }
    return false;
}
```

This sketch highlights key principles:

- Each attempt uses a new transaction and re-reads data.
- Retry only classified serialization errors, not all `SQLException`s.
- Bound the number of attempts.
- Roll back when the transaction fails.
- Do not perform side effects outside the database inside a retryable block without idempotency.

Production code also needs backoff, driver exception-unwrapping handling, input validation, and idempotency design. If the connection drops during commit, you cannot assume rollback succeeded; the business outcome may require reconciliation via request ID.

## 12. Spring: Isolation Levels, Propagation, and Retries

Spring allows specifying isolation:

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public DashboardSummary loadDashboard() {
    // Display queries can accept separate per-statement snapshots
}
```

An operation protecting a multi-row invariant can choose:

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void reserveCapacity(...) {
    // Read state, verify limits, and write inside the transaction.
}
```

However, annotations do not handle retries automatically. Keep in mind:

- Retries must create a new physical transaction for each attempt.
- Place the retry loop in a bean/layer outside the transactional method so every call passes through the transaction proxy as expected.
- Do not catch and swallow exceptions inside the transaction if the transaction needs to roll back.
- A method joining an outer transaction may not apply the isolation level declared on the inner method.
- Do not hold a transaction open while waiting on external APIs or user input.

A clean structure is:

```text
Retry coordinator (outside transaction)
   |
   +-- Attempt 1 -> transactional service -> abort 40001
   |
   +-- backoff
   |
   +-- Attempt 2 -> transactional service -> commit
```

If an attempt sends an email or calls a payment provider before committing, retries can cause duplicate effects. Use an outbox or proper idempotency key; a database transaction does not automatically roll back actions in external systems.

## 13. Process for Selecting a Solution by Workload Characteristics

You can follow this sequence when designing:

### Step 1: Identify Business Invariants

State precisely what must always hold after commit:
- Balance must not be negative.
- A ticket cannot be sold to two people.
- Group total limit must not exceed the cap.
- A report must align at the same data point.

If you have not stated the invariant, you cannot know which isolation level is sufficient.

### Step 2: Identify Read/Write Scope

Does the transaction:
- Read and write the same row?
- Read multiple rows but write one row?
- Read a predicate and then insert new rows?
- Read multiple tables to make a decision?
- Write multiple resources in different orders?

This scope helps uncover lost updates, phantoms, write skew, deadlocks, and other dependencies.

### Step 3: Choose the Minimal Mechanism Satisfying the Invariant

- Simple single-row condition: constraint or atomic UPDATE.
- Read-then-write on a single row: SELECT FOR UPDATE or optimistic versioning.
- Multi-statement report needing the same snapshot: REPEATABLE READ suited to the engine.
- Multi-row invariant hard to lock manually: SERIALIZABLE or modeling a single synchronization point.
- Dashboard tolerating mismatched snapshots: READ COMMITTED may fit, provided freshness is understood and disclosed.

### Step 4: Evaluate Contention and Error Costs

Measure lock waits, deadlocks, serialization failures, retries, pool exhaustion, p95/p99 latency, and successful TPS. If enabling a stronger isolation level spikes aborts, inspect which transactions have overlapping reads/writes and whether scope or transaction duration can be narrowed.

### Step 5: Test with Representative Concurrent Schedules

Do not test only single isolated requests. Create scenarios:
- Two transactions updating the same row.
- Two transactions acquiring locks in opposite order.
- One transaction reading multiple rows while another commits.
- Two transactions reading a predicate and then inserting/updating different rows.
- Timeout or dropped connection while sending commit.

Verify both data outcomes and latency/retry counts.

## 14. Reasoning Exercises

### Exercise 1: Contention on the Same Row

T1 and T2 both run SELECT FOR UPDATE on an inventory row. T1 holds the lock for 800 ms, then commits. T2 waits 800 ms and then updates.

- Which component dominates T2's latency?
- Would tuning the UPDATE from 5 ms down to 2 ms solve most of the problem?
- How do you identify the transaction holding the lock?

### Exercise 2: Snapshot and Freshness

A dashboard runs 5 SELECTs under PostgreSQL READ COMMITTED. T1 commits an update between the second and third query.

- Can the dashboard reflect the new data in the third query?
- Do the metrics share the same snapshot?
- When is REPEATABLE READ needed, and when can each metric disclose its own approximate timestamp?

### Exercise 3: Serializable and Retries

Two transactions both check a total limit and then update two different rows. One transaction receives SQLSTATE 40001.

- Why can the database abort the transaction?
- Why is retrying only the final UPDATE unsafe?
- List three requirements for a production retry mechanism.

### Exercise 4: Throughput and Concurrency

Increasing workers from 20 to 100 doubles incoming requests/s, yet successful TPS drops, p99 latency climbs, and serialization failures surge.

- Why can increasing concurrency reduce throughput?
- Which metrics should you inspect?
- Can contention be reduced by partitioning data scope or changing transaction ordering?

### Exercise 5: Choosing Mechanisms

An endpoint both displays the sum of balances across multiple accounts and allows transferring funds. Separate the read and write requirements:
- Reporting only needs a consistent snapshot.
- Transfers must debit/credit atomically or roll back together.
- Group limit rules must always hold across concurrent transactions.

Propose queries, isolation levels, and locking/constraint mechanisms for each requirement.

## Conclusion

Choosing an isolation level is a balancing problem across correctness, data freshness, lock waits, transaction aborts, and throughput. Pessimistic locking provides direct coordination but can increase lock waits and deadlocks. MVCC enables snapshot reads with minimal writer blocking, yet long snapshots incur version-retention costs and snapshot isolation does not automatically protect all multi-row invariants. Serializable gives stronger guarantees for committed transactions but may require retrying entire transactions.

Start from business invariants and read/write scope, then select constraints, atomic UPDATEs, locks, snapshots, or Serializable. Measure **successful throughput, lock waits, aborts/retries, and latency percentiles** on real workloads to evaluate. A good design does not run at the strongest isolation level at all costs; it delivers the exact guarantees required at a cost the system can sustain reliably.
