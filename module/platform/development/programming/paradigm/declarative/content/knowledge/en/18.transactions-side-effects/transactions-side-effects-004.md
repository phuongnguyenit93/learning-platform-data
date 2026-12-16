# Isolation Levels and Assumptions About Observed Data

## Objectives

After this lesson, you will be able to:

- Explain why two concurrent transactions can observe different versions of data.
- Distinguish transactions, commits, rollbacks, and ACID properties.
- Identify dirty reads, non-repeatable reads, phantom reads, lost updates, read skew, and write skew.
- Describe SQL isolation levels and understand the limitations of the ANSI classification table.
- Distinguish locking, multi-version concurrency control (MVCC), and snapshot isolation.
- Understand why a consistent snapshot can still allow certain serialization anomalies.
- Choose a concurrency control strategy suited to invariants and workloads.
- Recognize the impact of replica lag, caches, and out-of-transaction data on read assumptions.
- Design retries, idempotency, transactional outbox, and sagas when side effects occur outside the database.
- Test concurrent interleavings rather than testing transactions only in isolation.

## 1. What data does a transaction see?

An SQL statement can describe the data to query without specifying step-by-step file reads, index scans, or table joins. The database engine chooses the execution plan. However, query results also depend on **which version of data the transaction is permitted to observe**.

Suppose two users update the same account concurrently:

- Transaction A reads balance = 100.
- Transaction B reads balance = 100.
- A adds 20 and writes 120.
- B subtracts 10 and writes 90.

If both write based on the values they read, the final result may be 90 or 120 instead of 110. This is a form of lost update.

Each SQL statement may be syntactically valid and each transaction may commit successfully, yet the interleaving schedule causes the result to violate business rules.

Therefore, when a transaction reads data, we must ask:

- As of what point in time does it see committed data?
- Can it see uncommitted changes from another transaction?
- Can two reads of the same row return different values?
- Can a predicate query see new rows appear on a subsequent read?
- Are related rows observed from the same snapshot?
- When two transactions protect a shared invariant, does the database detect conflicts?

These questions belong to **isolation**—the degree of separation between concurrently executing transactions.

## 2. Transactions and ACID properties

A transaction is a logical unit of work consisting of one or more read/write operations. Applications typically want those operations treated as a consistent unit.

The four ACID properties:

| Property | Meaning |
|---|---|
| Atomicity | Changes in a transaction commit as one unit or roll back per the database mechanism |
| Consistency | A valid transaction transitions data from one invariant-satisfying state to another |
| Isolation | Concurrent transactions do not observe or interfere with each other beyond the chosen isolation level |
| Durability | Once committed successfully, changes are guaranteed to persist per the database's durability commitment |

ACID does not mean all transactions execute strictly sequentially. Databases can run multiple transactions concurrently using locking, MVCC, or other techniques to uphold corresponding guarantees.

### 2.1. Atomicity does not mean rolling back every side effect

A database transaction can roll back changes within the same transaction and resource manager. It does not automatically undo:

- Sent emails.
- HTTP requests sent to other services.
- Messages pushed to a non-transactional broker.
- Files written to a filesystem.
- Payment commands accepted by an external system.

This is a critical boundary when a business flow combines a database with external side effects. Later sections revisit this issue.

### 2.2. Consistency requires defined invariants

Databases can enforce some invariants using:

- `PRIMARY KEY` and `UNIQUE`.
- `FOREIGN KEY`.
- `NOT NULL`.
- `CHECK` constraints.
- Triggers or stored procedures.
- Business rules verified within the transaction.

If an invariant exists only in a developer's head without constraints or suitable concurrency control, two transactions can both observe the condition holding and then perform conflicting updates that violate it at the end.

## 3. Execution schedules and data-reading anomalies

Databases can interleave operations across transactions. An execution schedule is the ordering of read, write, commit, and rollback operations of those transactions.

When a schedule allows a transaction to observe unintended states, anomalies can occur.

### 3.1. Dirty read

A dirty read happens when a transaction reads a change not yet committed by another transaction.

Example:

~~~text
T1: UPDATE account SET balance = 0 WHERE id = 7
T1: not yet COMMITted

T2: SELECT balance FROM account WHERE id = 7
T2: reads 0

T1: ROLLBACK
~~~

T2 read the value 0, which never became committed data. If T2 bases business decisions on it, those decisions rest on a discarded transient state.

Dirty reads are usually prevented at `READ COMMITTED` and above. However, consult the documentation of the specific database in use for exact guarantees.

### 3.2. Non-repeatable read

A non-repeatable read happens when the same transaction re-reads the same row and receives a different value because another transaction committed an update in between.

~~~text
T1: SELECT balance FROM account WHERE id = 7
    -> 100

T2: UPDATE account SET balance = 150 WHERE id = 7
T2: COMMIT

T1: SELECT balance FROM account WHERE id = 7
    -> 150
~~~

T1 observed two different values for the same row within one transaction.

This causes trouble when a transaction needs a stable view across multiple queries for calculations.

### 3.3. Phantom read

A phantom read happens when a transaction re-executes a query with a condition and the matching row set changes due to another transaction committing.

Example:

~~~text
T1: SELECT * FROM orders WHERE status = 'PENDING'
    -> 5 rows

T2: INSERT INTO orders(id, status)
    VALUES (900, 'PENDING')
T2: COMMIT

T1: SELECT * FROM orders WHERE status = 'PENDING'
    -> 6 rows
~~~

Unlike non-repeatable reads, which focus on an already-read row, phantom reads involve the result set of a predicate or query condition.

Locking only existing rows may not suffice to prevent inserting a new row matching the predicate. Some databases use range locks, predicate locks, or MVCC/serializable mechanisms to handle this.

### 3.4. Lost update

A lost update occurs when two transactions read the same old value, compute independently, and overwrite each other. One update is lost from the final outcome.

~~~text
Initial balance = 100

T1: READ balance -> 100
T2: READ balance -> 100

T1: WRITE balance = 120
T1: COMMIT

T2: WRITE balance = 90
T2: COMMIT

Final balance = 90
Expected balance = 110
~~~

One way to avoid this is an atomic update in the database:

~~~sql
UPDATE account
SET balance = balance + 20
WHERE id = 7;
~~~

If business logic must inspect the value before updating, use `SELECT ... FOR UPDATE`, an optimistic version column, or an appropriate isolation level. Do not assume all databases prevent lost updates identically across isolation levels.

### 3.5. Read skew and inconsistent reads

Read skew occurs when a transaction reads multiple related values at different points in time, yielding a combination that never existed as a consistent state.

Example transferring 10 units from account A to B:

~~~text
Initial:
A = 80
B = 20
Total = 100

T1: BEGIN
T1: READ A -> 80

T2: UPDATE A = 70
T2: UPDATE B = 30
T2: COMMIT

T1: READ B -> 30
~~~

T1 sees A = 80 and B = 30, totaling 110. No committed state ever had a sum of 110; T1 combined values from before and after the transfer transaction.

A transaction-level consistent snapshot prevents this skew by letting T1 read both rows from the same snapshot.

### 3.6. Write skew

Write skew can occur under snapshot isolation when two transactions read the same dataset, check an invariant, and write to disjoint rows.

On-call rule example: at least one doctor must always remain on call.

Initially both Alice and Binh are on call:

~~~text
Alice.on_call = true
Binh.on_call  = true
Invariant: at least one doctor remains on call
~~~

Two transactions run concurrently:

~~~text
T1: reads Alice=true, Binh=true
T2: reads Alice=true, Binh=true

T1: sets Alice.on_call=false
T2: sets Binh.on_call=false

T1: COMMIT
T2: COMMIT
~~~

If each transaction writes a different row and the database only detects direct write conflicts on the same row, both can commit. The result is zero doctors on call.

Each transaction individually saw another doctor on call, yet combining both updates breaks the invariant. Serializable isolation or an appropriate locking/constraint design prevents this scenario.

### 3.7. Serialization anomaly

An execution schedule has a serialization anomaly if its outcome is not equivalent to any serial ordering of those transactions.

Serializable isolation aims to ensure concurrent transactions produce an outcome equivalent to a valid serial order.

This does not mean the database actually runs transactions one by one. The engine can execute concurrently, provided it detects, blocks, or aborts schedules that cannot be serialized.

## 4. SQL isolation levels

SQL defines four traditional isolation levels, described by the read phenomena a transaction must prevent or may allow.

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| READ UNCOMMITTED | Possible | Possible | Possible |
| READ COMMITTED | No | Possible | Possible |
| REPEATABLE READ | No | No | Possible per standard definition |
| SERIALIZABLE | No | No | No |

This table describes minimum levels under traditional ANSI/SQL phenomena. It does not capture all possible anomalies and does not replace documentation for each DBMS.

### 4.1. READ UNCOMMITTED

`READ UNCOMMITTED` provides the weakest observation guarantee. Transactions may read uncommitted data from other transactions.

This can reduce certain read waits in specific systems, but read data may later roll back. Most business applications are incompatible with this assumption.

Some databases do not actually implement dirty reads even when `READ UNCOMMITTED` is requested; they may provide stronger behavior equivalent to `READ COMMITTED`.

### 4.2. READ COMMITTED

`READ COMMITTED` permits reading only committed data.

In many DBMSs, each statement receives a consistent view as of statement start. Thus, two `SELECT` statements in the same transaction can see different committed states if another transaction modifies data in between.

This level often fits independent operations where multiple reads do not require the same snapshot. However, be cautious with read-then-decide-write logic based on recently read data.

### 4.3. REPEATABLE READ

`REPEATABLE READ` ensures already-read data does not change in ways causing non-repeatable reads within a transaction.

However, database implementations differ:

- Some systems use MVCC-based snapshot isolation.
- Some systems use locking or combine row locks and range locks.
- Handling of phantoms and other anomalies varies.

Per the traditional SQL phenomena table, phantom reads may still occur under `REPEATABLE READ`. Yet some databases offer stronger guarantees in certain cases. Do not deduce full semantics from the isolation level name alone.

### 4.4. SERIALIZABLE

`SERIALIZABLE` is the strongest isolation level in the traditional SQL model. Concurrent transaction outcomes must be equivalent to some serial order.

Databases may achieve this via locking, predicate/range locks, serialization graph validation, or other techniques.

Some transactions may be blocked or aborted with a serialization failure for the application to retry. This is not necessarily a database bug; it is a correctness protection mechanism.

Serializable can reduce concurrency or raise retries under high-contention workloads. Select it only after understanding invariants and measuring performance on realistic workloads.

## 5. Isolation level names do not guarantee identical semantics across databases

SQL levels provide a shared vocabulary, but real implementations differ:

- MVCC and locking mechanisms differ.
- Whether snapshots are per-statement or per-transaction can differ.
- Predicate locks and range locks vary.
- Anomalies outside the ANSI table may still occur.
- Two databases sharing the same level name do not necessarily behave identically.

For instance, in some systems `REPEATABLE READ` is implemented as snapshot isolation and may prevent phantoms in its own way, while still allowing write skew. Another system might use next-key locks to lock index ranges in certain queries.

When choosing isolation, verify:

1. Database engine and version.
2. Default connection or transaction isolation.
3. When snapshots are taken.
4. Whether multiple `SELECT` statements share a snapshot.
5. How update conflict detection works.
6. How predicate/range queries are protected.
7. Which error indicates a serialization failure.
8. Whether the entire transaction must be retried.

## 6. MVCC and snapshot isolation

Multi-Version Concurrency Control (MVCC) is a technique where the database retains multiple versions of a row so transactions read a version matching their snapshot.

Rather than forcing every reader to wait for writers or vice versa, MVCC can let readers read an earlier committed version while a writer creates a new version.

~~~text
Row version:
v1: balance = 100  (committed)
v2: balance = 120  (new version by T2)

T1 snapshot sees v1
T2 writes v2 and commits
T1 may continue seeing v1
New transaction sees v2
~~~

Version management, vacuum/garbage collection, and snapshot visibility depend on the database.

### 6.1. Snapshot isolation

Snapshot isolation generally gives each transaction a consistent snapshot of committed data at a specific point in time. Reads within the transaction see the same snapshot plus changes made by the transaction itself per database semantics.

Benefits:

- Readers rarely block writers in many scenarios.
- A transaction can read across multiple tables from one consistent view.
- Reduces read skew.
- Suits many mixed read/write workloads.

However, snapshot isolation does not equal serializable. Two transactions can read the same snapshot and write disjoint rows, violating cross-row invariants as in the write-skew example.

### 6.2. Read-your-writes

A transaction generally observes changes it made itself, even before committing.

This is read-your-writes consistency. It does not mean the transaction sees all latest changes committed by other transactions.

When debugging, distinguish:

- Values the current transaction just wrote.
- Values committed by other transactions.
- Values in the current transaction's snapshot.
- Values potentially cached or read from a replica.

### 6.3. Snapshot lifetime

Snapshots may be held for the entire transaction or only for a single statement depending on isolation and database.

Long-running transactions can retain older versions longer, increasing version storage, cleanup, or vacuum overhead. Thus, avoid opening transactions and holding them across long flows, user waits, or slow network calls.

## 7. Locking and conflict control

Locking is another concurrency control mechanism. Databases place locks on data or ranges to prevent conflicting operations from running simultaneously.

### 7.1. Pessimistic locking

Pessimistic locking assumes conflicts are likely and locks resources before updating.

Example:

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE id = 7
FOR UPDATE;

UPDATE account
SET balance = balance - 10
WHERE id = 7;

COMMIT;
~~~

`SELECT FOR UPDATE` requests row locks per database semantics. Other transactions wishing to update that row may have to wait until the lock is released.

Use locking when:

- Contention probability is high.
- Read-then-write must guard the same row.
- Lock waiting is acceptable.
- Specific data regions must be serialized.

### 7.2. Optimistic concurrency control

Optimistic concurrency control allows multiple transactions to read and compute, then verifies at write time whether data changed since being read.

A common approach uses a version column:

~~~sql
UPDATE inventory
SET quantity = 8,
    version = version + 1
WHERE id = 42
  AND version = 5;
~~~

If the updated row count is 0, the version changed or the row no longer qualifies. The application must re-read, recompute, or report a conflict.

In ORMs, this mechanism is commonly called optimistic locking and implemented via a version field.

### 7.3. Atomic updates

If business logic only increments or decrements a value, let the database perform an atomic update:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE id = 42
  AND quantity >= 1;
~~~

The updated row count indicates whether the conditional operation succeeded. This avoids application-side read-modify-write patterns prone to lost updates.

### 7.4. Deadlocks

Deadlocks occur when transactions hold locks and wait for locks held by others in a cycle.

Example:

~~~text
T1 holds lock A, waits for B
T2 holds lock B, waits for A
~~~

Databases typically detect deadlocks and abort one transaction to break the wait cycle.

Reduce risk by:

- Accessing multiple rows in a consistent order.
- Keeping transactions short.
- Never calling external services while holding locks.
- Locking only the needed scope.
- Using bounded retries on appropriate deadlock errors.

Do not blindly retry every database error. Distinguish deadlocks, serialization failures, constraint violations, and connection errors.

## 8. Protecting cross-row invariants

A common design mistake is checking an invariant via `SELECT` and updating multiple rows without guarding the condition between steps.

Quota limit example: total active reservations must not exceed 1,000.

~~~text
Current reservations = 900
T1 reads total = 900
T2 reads total = 900

T1 reserves 80
T2 reserves 80

Final total = 1,060
~~~

Each transaction individually saw 100 remaining quota and deemed reserving 80 valid. Combining both exceeds the limit.

Protection options include:

- Using an aggregate quota row with atomic conditional updates.
- Locking the representative invariant row before checking.
- Using serializable isolation.
- Modeling the invariant as a database-enforceable constraint.
- Designing a reservation ledger and explicit concurrency-aware allocation.

Not every invariant can be expressed as a simple `CHECK` constraint, especially when aggregating across rows. Choose concurrency control based on the data scope the invariant depends on.

## 9. Choosing isolation levels by business requirement

Do not pick the strongest level for every query nor the weakest solely for performance. Determine what must remain true.

| Need | Consideration |
|---|---|
| Independent list reads tolerating changes between statements | `READ COMMITTED` may suffice |
| Multiple reads needing the same view within a transaction | `REPEATABLE READ` or suitable snapshot semantics |
| Updating one row based on current value | Atomic update or optimistic/pessimistic locking |
| Protecting complex cross-row invariants | `SERIALIZABLE` or explicitly designed locks/constraints |
| Report reads needing a consistent snapshot | Suitable snapshot transaction or snapshot export |
| High-contention workloads needing throughput | Measure contention, lock scope, retries, and isolation level |

### 9.1. Start from invariants

Write business rules as verifiable conditions:

- Balances cannot go negative.
- Each order is paid at most once.
- At least one staff member is always on call.
- Total reservations never exceed quota.
- A coupon code can be redeemed at most N times.

Then identify which data participates in the invariant and which transactions can modify it concurrently.

### 9.2. Choose the smallest mechanism that protects the invariant

If an invariant involves a single row, an atomic update or row lock may suffice.

If an invariant spans multiple rows, consider predicate/range locking, serializable transactions, or a coordinating parent row.

Avoid raising isolation globally if only a small operation needs special protection. Configure isolation per transaction or per use case if the framework and database support it.

## 10. Reading from replicas, caches, and other systems

Database isolation does not automatically guarantee all application data sources observe the same state.

### 10.1. Replica lag

A read replica can lag behind the primary. After a successful primary write, reading from a replica may not yet reflect the committed change.

This creates application-level read-after-write inconsistency even though the primary transaction committed properly.

If the business flow needs immediate visibility of newly written data, you can:

- Read from the primary for the required window.
- Use session consistency or replication position tokens if supported by the database.
- Return newly written data from the command result instead of re-reading a replica.
- Accept eventual consistency and show pending status in the UI.

### 10.2. Caches

Caches can retain stale values after the database commits.

If cache invalidation runs before commit, a reader can reload stale data from the database and write it back to the cache. If invalidation never happens, the cache continues serving stale entries.

Define the cache consistency contract:

- Cache-aside.
- Write-through.
- Write-behind.
- TTL-based expiration.
- Event-driven invalidation.

Do not assume a database transaction and cache update form an atomic transaction unless an integrated mechanism genuinely guarantees it.

### 10.3. Multiple data sources

A single screen may combine:

- Primary database.
- Read replica.
- Redis.
- Search index.
- Other service APIs.

Each source can have its own snapshot and lag. A composite response may not reflect a single global point in time.

If the business requires a consistent view, establish a source of truth and synchronization mechanism, or design the UI to reflect potentially delayed data.

## 11. Transaction boundaries and external side effects

A database transaction does not extend atomicity to HTTP services, message brokers, email, or filesystems.

Unsafe example:

~~~text
BEGIN DATABASE TRANSACTION
  1. Insert order
  2. Call payment service
  3. Send confirmation email
  4. Update inventory
COMMIT
~~~

If the payment service charges funds but the inventory update fails and the database rolls back, the database has no order while external payment occurred.

Conversely, if the email goes out but the database commit fails, the customer receives a notification for a non-existent order.

### 11.1. Do not hold transactions open during long network waits

Calling external HTTP services inside a transaction can:

- Hold row locks longer.
- Increase transaction duration.
- Increase deadlocks and contention.
- Roll back the database without undoing sent requests.
- Couple transaction health to external system availability.

Keep database transactions short and set clear side-effect boundaries.

### 11.2. Transactional outbox

Transactional outbox bridges the gap between database commit and message publishing.

Within a single database transaction:

1. Insert the order.
2. Insert an outbox event describing `OrderCreated`.
3. Commit both.

A separate publisher reads the outbox and dispatches messages to the broker. Upon success, the publisher marks the event processed or updates corresponding state.

~~~text
Application transaction
    |
    +--> INSERT order
    |
    +--> INSERT outbox event
    |
    +--> COMMIT
             |
             v
       Outbox publisher
             |
             v
         Message broker
             |
             v
          Consumer
~~~

Because the order and outbox event share the same database transaction, the scenario where the order commits without recording the event due to separate database operations cannot occur.

The publisher may still duplicate messages if it fails after the broker accepts the message but before marking it sent. Therefore, consumers must be idempotent or perform deduplication.

### 11.3. Idempotent consumers

Consumers should process messages so receiving the same event again causes no duplicate side effects.

A common approach stores processed event IDs in the database within the same transaction as business changes:

~~~text
BEGIN
  Check event_id
  If already processed:
      return existing result
  Else:
      apply business update
      insert processed_event(event_id)
COMMIT
~~~

A unique constraint on event ID helps guard against concurrent duplicate processing.

## 12. Sagas and multi-step workflows

When a business flow spans multiple independent services or databases, a single ACID transaction usually cannot cover them all.

A Saga splits the workflow into multiple local transactions. Each step commits independently and may define a compensating action if a later step fails.

Order placement example:

~~~text
Create order
    |
    v
Reserve inventory
    |
    v
Charge payment
    |
    v
Arrange shipment
    |
    v
Confirm order
~~~

If charging payment fails after reserving inventory, the saga can run a compensating action to release inventory.

### 12.1. Compensation is not atomic rollback

A compensating action is a new business operation to bring the system to an acceptable state. It does not erase historical events and does not guarantee every side effect is perfectly reversed.

Examples:

- A refund does not erase the bank's record of the original charge.
- Canceling a shipment does not guarantee the parcel has not left the warehouse.
- Sending an apology email does not recall the original email.

A saga must specify clearly:

- Steps and states.
- Timeouts.
- Retry policy.
- Compensation per step.
- Which steps cannot be compensated.
- How to handle failures when compensation itself fails.
- How operators intervene manually.

### 12.2. Orchestration and choreography

- Orchestration: a coordinator decides the next step and tracks outcomes.
- Choreography: services react to each other's events without a central coordinator.

Orchestration makes workflow state easy to observe but adds a coordinating component. Choreography reduces central coupling but can make flows harder to trace and event loops harder to spot.

Whichever option is chosen, ensure correlation IDs, event IDs, idempotency, and queryable workflow state.

## 13. Retrying failed transactions

Some databases abort transactions due to serialization failures or deadlocks. Applications may need to re-run the transaction.

Proper retry requires:

- Identifying retryable errors.
- Retrying the entire transaction from the start, not just the last statement if earlier reads used a stale snapshot.
- Bounding retry attempts.
- Applying backoff and jitter where appropriate.
- Not unconditionally repeating external out-of-database side effects.
- Ensuring commands carry idempotency keys if clients can resend them.

Conceptual retry logic:

~~~text
for attempt in bounded attempts:
    BEGIN
    try:
        read required state
        validate invariant
        write changes
        COMMIT
        return success
    catch retryable concurrency failure:
        ROLLBACK
        wait with backoff
        retry from BEGIN
    catch non-retryable failure:
        ROLLBACK
        return error
~~~

Do not retry constraint violations caused by invalid input as though they were contention errors. Nor should retries be unbounded, which can overload the system when database contention is high.

## 14. Isolation in Spring and Java applications

Spring can declare transaction boundaries via annotations or `TransactionTemplate`. Example:

~~~java
@Service
public class AccountService {
    private final AccountRepository repository;

    public AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional(isolation = Isolation.REPEATABLE_READ)
    public AccountSummary summarize(long accountId) {
        Account account = repository.findById(accountId);
        List<Entry> entries = repository.findEntries(accountId);
        return summarize(account, entries);
    }
}
~~~

Isolation is requested for the transaction managed by Spring's transaction manager. Actual behavior depends on the transaction manager, database, and how the transaction started.

### 14.1. Propagation and existing transactions

Under default `REQUIRED` propagation, a method normally joins an existing transaction if one already wraps it. When joining an existing transaction, a newly declared isolation level on the inner method is not necessarily reapplied.

For tight control, understand propagation, the transaction manager, and corresponding `validateExistingTransaction` settings. Do not assume isolation annotations on nested methods always create a transaction with a distinct level.

### 14.2. Self-invocation and proxy boundaries

In default proxy setups, internal method calls within the same instance may bypass the Spring proxy. Thus `@Transactional` on an internally called method may not apply as expected.

Place transaction boundaries on methods called through proxies or use appropriate transaction coordination. Unit tests calling objects directly outside a Spring context also do not exercise transaction proxy semantics.

### 14.3. Testing with real transactions

H2 or in-memory databases may differ from production databases in isolation, locking, MVCC, and SQL semantics. For concurrency-dependent logic, run integration tests against the same engine or an environment compatible with production.

## 15. Testing isolation and concurrency

Sequential unit tests rarely uncover anomalies caused by two interleaved transactions. Test multiple concurrent transactions with controlled synchronization points.

### 15.1. Using barriers to reproduce interleavings

A test can be structured as:

1. T1 reads data and waits at a barrier.
2. T2 reads data, updates, and commits.
3. T1 resumes to update or re-read.
4. Inspect final outcomes and transaction states.

Do not use fixed sleeps to guess thread ordering. Use `CountDownLatch`, `CyclicBarrier`, or equivalent synchronization primitives to pinpoint where each transaction stands.

### 15.2. Scenarios to test

- Dirty read: are uncommitted reads blocked?
- Non-repeatable read: does the same row keep its value within the transaction?
- Phantom: can predicate queries see newly added rows?
- Lost update: do two concurrent updates drop changes?
- Write skew: are cross-row invariants violated?
- Deadlock: how are errors detected and handled?
- Serialization failure: is the whole transaction retried properly?
- Replica lag: is read-after-write upheld as required?
- Outbox duplicate: does repeated consumer handling avoid duplicate side effects?

### 15.3. Testing per database engine

The same test can produce different outcomes across PostgreSQL, MySQL, SQL Server, Oracle, or an in-memory database.

Document:

- Database engine and version.
- Actual configured isolation level.
- Autocommit and transaction boundaries.
- Lock timeout and deadlock policy.
- Whether replica or primary is queried.
- When the ORM flushes or batches updates.

Do not use a test on H2 to claim production PostgreSQL or MySQL shares identical concurrency behavior.

## 16. Observing and diagnosing isolation issues

Common symptoms:

| Symptom | Likely areas to inspect |
|---|---|
| Wrong balance or inventory under high load | Lost update, update atomicity, locking |
| Report totals do not reconcile | Read skew, snapshot boundary |
| Invariant violated despite each request being valid | Write skew or race condition |
| Requests wait long | Lock contention, long transactions |
| Deadlocks | Lock acquisition order, lock scope, transaction overlap |
| Serialization failures | Serializable validation or snapshot conflicts |
| Read-after-write sees stale data | Replica lag or stale cache |
| Message processed twice | Outbox delivery semantics, consumer idempotency |

Collect:

- Transaction duration.
- Lock wait duration.
- Deadlock count.
- Serialization retry count.
- Query latency.
- Connection pool saturation.
- Replica replay lag.
- Cache hit/miss and invalidation delay.
- Outbox backlog and redelivery counts.

Logs should avoid unnecessary sensitive data. Use transaction IDs, request IDs, correlation IDs, and protected entity keys to correlate events.

## 17. Common misconceptions

**"Transactions execute sequentially."** False. Databases run transactions concurrently and use concurrency control to maintain isolation.

**"READ COMMITTED means every read in a transaction sees the same data."** False. Many databases create snapshots per statement, so two `SELECT` statements can see different committed states.

**"REPEATABLE READ always has the same semantics in every database."** False. MVCC implementations, locking, and phantom handling vary.

**"Snapshot isolation is equivalent to SERIALIZABLE."** False. A consistent snapshot can still permit write skew and serialization anomalies.

**"No dirty reads means no lost updates."** False. These are distinct anomalies; atomic updates, locking, version checks, or appropriate isolation levels are still needed.

**"Locking read rows always prevents phantoms."** Not necessarily. A new row can be inserted into the predicate range unless the database protects that range.

**"Database rollback undoes emails and HTTP requests."** False. External side effects require outbox, sagas, compensation, or proper transaction integration.

**"Retrying just the last SQL statement is enough."** False if write decisions depend on snapshots and earlier reads. Usually the entire transaction must be retried.

**"Serializable is always the best choice."** Not always. It strengthens guarantees but can increase blocking, aborts, and retries; evaluate the workload.

**"A long transaction keeps everything more consistent."** False. Long transactions hold snapshots and locks longer, increasing contention and version management overhead.

**"In-memory databases produce identical concurrency results as production."** Not guaranteed. Isolation and locking semantics can differ from the real engine.

## 18. Process for selecting and verifying isolation

When designing a business operation with concurrent reads and writes, follow these steps:

1. **Write down invariants:** what conditions must always hold after commit?
2. **List involved data:** which rows, row sets, predicates, and tables participate in the invariant?
3. **Identify interleavings:** can other transactions read or write that data concurrently?
4. **Choose snapshot assumptions:** is statement-level committed reading sufficient, or is a stable transaction-wide snapshot required?
5. **Select concurrency control:** atomic update, optimistic version, row lock, range/predicate lock, or serializable.
6. **Identify failure modes:** lock timeouts, deadlocks, serialization failures, or constraint violations.
7. **Design retries:** retry only appropriate errors, retry the whole transaction, and bound attempts.
8. **Isolate side effects:** never assume database rollback undoes external services.
9. **Use outbox or sagas:** when emitting events or coordinating multiple resource managers.
10. **Test interleavings:** use barriers and a production-compatible database engine.
11. **Monitor workload:** measure lock waits, transaction duration, retries, and replica lag.
12. **Document the consistency contract:** state explicitly which data may be stale and which operations require read-after-write.

## Conclusion

Isolation defines the assumptions a transaction can rely on when observing data while other transactions concurrently mutate it. `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` offer different guarantees; level names alone do not suffice to deduce every behavior of a specific database. Understanding dirty reads, non-repeatable reads, phantoms, lost updates, read skew, and write skew helps identify what bugs can arise.

MVCC and snapshot isolation serve many concurrent read/write workloads efficiently, yet a consistent snapshot does not automatically safeguard every cross-row invariant. When necessary, use atomic updates, optimistic versioning, locking, or serializable transactions and test real interleavings.

Finally, database transactions control only changes within their resource manager's scope. Emails, HTTP requests, message brokers, and external services require separate boundaries such as transactional outbox, idempotent consumers, or sagas. A reliable declarative design makes explicit what data a transaction sees, which invariants are protected, what side effects can happen, and how the system recovers on conflicts or failures.
