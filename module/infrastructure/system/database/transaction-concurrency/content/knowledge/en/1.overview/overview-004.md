# Correctness and Performance When Multiple Transactions Access Data Concurrently

## 1. Why Is Concurrency Control Needed for Transactions?

In a multi-user system, transactions frequently interleave on the same data: two customers buying the last unit of a product, multiple requests debiting the same account, or two staff members editing the same order simultaneously. Concurrent execution lets the server utilize CPU, memory, and I/O to serve more requests. However, if reads and writes are not coordinated, each transaction can make decisions from a stale data state.

For example, a warehouse has a product with `stock = 1`. Two transactions both execute:

1. Read `stock = 1`.
2. Check that quantity is sufficient to sell.
3. Create a purchase order.
4. Write `stock = 0`.

The result is **two orders accepted for a single product**. The stock column does not necessarily go negative, so checking `stock >= 0` alone still fails to catch the business bug.

The goal of **database transaction concurrency** is to satisfy two conditions simultaneously:

- **Correctness:** every committed outcome must obey data and business rules, even under competing requests.
- **Performance:** serve a reasonable transaction volume at acceptable latency, limiting lock wait times, retry counts, and resource consumption.

These two goals are closely tied: reducing locking can increase concurrency capacity but risks exposing conflicts; overly broad locking keeps data safe but forces many transactions to queue. Good design starts from **business invariants**, then chooses the appropriate isolation level and coordination mechanisms.

### 1.1. Concepts to Distinguish

| Concept | Meaning | Question to answer |
|---|---|---|
| Transaction | Group of read/write operations with a commit or rollback boundary | Which steps must succeed or fail together? |
| Concurrency | Multiple transactions with overlapping execution lifetimes | Do they read/write the same data? |
| Consistency invariant | Condition that must hold before and after valid transactions | Can inventory go negative? Does a shift need at least one person? |
| Isolation | Degree to which a transaction is shielded from effects of other transactions' changes | Which state is a transaction permitted to observe? |
| Contention | Multiple transactions competing for the same lock, row, range, or resource | Where is the hotspot causing transactions to wait? |
| Throughput | Number of completed transactions per unit of time | How many transactions/second does the system complete? |
| Latency | Time from request to response | How long does a request take, especially at p95/p99? |

**Concurrency** does not necessarily mean parallel execution across multiple CPU cores. Simply having two transactions with interleaved operations is enough for risks to appear.

## 2. Define Correctness Before Optimizing

### 2.1. Business Invariants Are the Ultimate Measure

A database can commit successfully yet still hold business-invalid data if the application checks and updates improperly. Common invariants include:

- `products.stock >= 0` and total sold quantity does not exceed allocatable quantity.
- `accounts.balance >= 0` when the product does not support overdrafts.
- Total money across accounts participating in a transfer must be conserved, absent fees or external cash flows.
- Each payment request ID must be recorded exactly once.
- A shift must always have at least one doctor on call.
- Two bookings must not occupy the same room during overlapping intervals.

**Single-row** invariants are often easy to enforce with `CHECK`, `UNIQUE`, or conditional update statements. **Multi-row or multi-table** invariants require analyzing what transactions read, what they write, and how they can contend with each other.

For instance, `CHECK (stock >= 0)` keeps inventory non-negative, yet it does not stop the application from creating two orders and both setting `stock = 0` if order creation and stock updates are not properly coordinated.

### 2.2. What Does ACID Help With, and Where Is It Not Enough?

- **Atomicity:** a transaction's changes are applied completely or rolled back completely.
- **Consistency:** a valid transaction must preserve data constraints and business invariants. The database can enforce some declarative constraints, while many rules remain the application's responsibility.
- **Isolation:** restricts how an executing transaction affects or is observed by other transactions. The level of protection depends on the isolation level and database implementation.
- **Durability:** after commit succeeds per the DBMS's guarantees, data persists according to the system's storage and recovery configuration.

**Atomicity is not synonymous with strong isolation.** Two transactions can both be atomic yet still make decisions based on stale data and cause business anomalies.

### 2.3. Execution Schedules and Serial Equivalence

A **schedule** is the actual ordering of operations across multiple transactions. A *serial* schedule finishes all of T1 before starting T2, or vice versa. An *interleaved* schedule may run part of T1, switch to T2, and then return to T1.

**Serializability** is the property where the outcome of committed transactions is equivalent to some serial execution of those same transactions. It is a very useful model for reasoning about correctness: if each transaction preserves invariants when run alone, a serializable schedule prevents many interleaving bugs.

However, serializability applies only to operations inside the same transactional control boundary. A sent email or completed API call before a rollback is not automatically undone. Moreover, standard serializability does not inherently guarantee real-time ordering constraints across clients; that requirement relates to stronger models like *strict serializability*.

## 3. Concurrency Anomalies

### 3.1. Dirty Read: Reading Uncommitted Changes

Suppose T1 updates a balance from 100 to 500 without committing yet. T2 reads 500; afterward T1 rolls back. T2 used a value that never became committed state.

~~~text
T1: BEGIN -> UPDATE balance = 500 ----------> ROLLBACK
T2:                    READ balance = 500 --> wrong decision
~~~

Dirty reads can occur in systems and isolation levels that allow reading uncommitted data. Most standard transaction configurations block this type of read.

### 3.2. Non-Repeatable Read: A Row Changes Between Two Reads

T1 reads a product price of 100. T2 updates the price to 120 and commits. T1 re-reads the same row within the same transaction and sees 120.

~~~text
T1: READ price = 100 ---------------- READ price = 120
T2:                   UPDATE 120; COMMIT
~~~

This behavior can be completely legal under `READ COMMITTED`, yet problematic if T1 computes under the assumption that the data it read stays constant throughout the transaction.

### 3.3. Phantom Read: The Set of Rows Matching a Condition Changes

T1 runs `SELECT COUNT(*) FROM bookings WHERE room_id = 5 AND booking_date = ...` and receives 0. T2 inserts a matching booking and commits. T1 re-runs the exact same query and receives 1.

Phantoms involve **the result set of a search predicate**—including newly appearing or disappearing rows—rather than simply re-reading an existing row's value. A stable snapshot can prevent result-set changes within a read transaction; exact protection depends on the database.

### 3.4. Lost Update: One Transaction's Change Is Overwritten

Initially `counter = 10`. T1 and T2 both read 10; T1 computes 11, and T2 also computes 11. Both transactions sequentially write 11. The final result is 11 instead of 12.

| Step | Transaction T1 | Transaction T2 |
|---|---|---|
| 1 | Read `counter = 10` | |
| 2 | | Read `counter = 10` |
| 3 | Write `counter = 11` and commit | |
| 4 | | Write `counter = 11` and commit |
| 5 | **Final value = 11** | **One increment lost** |

Distinguish two update patterns:

~~~sql
-- Risky: application reads 10, computes 11, and overwrites the old value.
UPDATE counters SET value = 11 WHERE id = 1;

-- Safer for a single-row increment:
UPDATE counters SET value = value + 1 WHERE id = 1;
~~~

In standard transactional databases, `UPDATE value = value + 1` performs the increment inside the database and coordinates same-row writes via the engine's locking/conflict mechanism. This differs from the sequence **read in app → compute → assign fixed value**. Multi-row rules still require separate protection.

### 3.5. Write Skew: Each Transaction Modifies a Different Row

A shift has two doctors A and B, with the rule that **at least one person must remain on call**. Initially both are on call.

- T1 reads the list, sees A and B; decides to let A take off and updates `A.on_call = false`.
- T2 also reads the same initial state; decides to let B take off and updates `B.on_call = false`.
- Because the two transactions modify **two different rows**, mechanisms that only detect same-row write conflicts can allow both to commit.

Result: nobody is left on call. This is **write skew**, a classic example showing that snapshot isolation can prevent many read anomalies yet still fail to protect a set-wide invariant.

~~~text
Initially: A = on call, B = on call   Invariant: on-call count >= 1

T1: reads A,B = on call ---- updates A = off call ---- COMMIT
T2: reads A,B = on call ---- updates B = off call ---- COMMIT

Finally:   A = off call, B = off call   Invariant violated
~~~

Solutions can include `SERIALIZABLE` with retries upon abort, or turning the decision into an operation serialized through a single shared row/lock representing the shift, depending on the data model.

### 3.6. Summary of Anomalies

| Anomaly | Symptom | Example | Mitigation direction |
|---|---|---|---|
| Dirty read | Reading uncommitted data | Seeing a balance that gets rolled back | At least `READ COMMITTED` on supporting engines |
| Non-repeatable read | Reading the same row twice yields two committed values | Price changes mid-calculation | Stable snapshot or locking when needed |
| Phantom | Set of rows matching a predicate changes | New booking inserted | Predicate/constraint protection, or serializable |
| Lost update | One update overwrites another | Two increments result in only one | Atomic SQL, version check, or locking |
| Write skew | Writes to different rows jointly break a set invariant | Two doctors both go off call | Serializable, shared coordination lock, or invariant redesign |

**Do not equate "no dirty reads" with "data is definitely correct."** An application can still suffer lost updates, write skew, or duplicate request processing even when reading only committed values.

## 4. How Do Databases Coordinate Transactions?

### 4.1. Locking

Some DBMSs use shared/exclusive locks or variants thereof to coordinate reads and writes. Locks may apply to rows, pages, tables, index ranges, or another logical resource.

- **Exclusive lock:** prevents incompatible concurrent updates on the locked resource.
- **Shared lock:** allows compatible read operations to proceed concurrently, depending on the database, isolation level, and read type.
- **Range/key/predicate protection:** additionally guards sets of records matching a condition, since locking only existing rows cannot prevent new rows from appearing.
- **Explicit row lock:** `SELECT ... FOR UPDATE` in supporting DBMSs can lock selected existing rows so the transaction can inspect and modify them.

Example:

~~~sql
BEGIN;

SELECT balance
FROM accounts
WHERE id = 42
FOR UPDATE;

-- Check sufficient balance, then UPDATE within the same transaction.
-- Transactions requesting an incompatible write lock on this row will wait or abort.

COMMIT;
~~~

Locks protect state at a cost: transactions wait on one another, deadlocks occur, and durations lengthen if a transaction performs slow I/O. **Locking existing rows does not automatically guard a row that does not yet exist**, such as checking "no booking exists yet" before inserting; you need constraints, range locks, or an appropriate mechanism.

### 4.2. MVCC: Multiple Versions of a Record

**Multi-Version Concurrency Control (MVCC)** retains data versions so many reads can observe an appropriate snapshot without always waiting on write transactions.

Conceptually:

~~~text
Version V1: balance = 100, committed
Version V2: balance = 120, committed later

Transaction reading with older snapshot -> may see V1
Transaction reading with newer snapshot -> may see V2
~~~

Key takeaways:

1. MVCC improves read concurrency, but **does not mean writes need no coordination**.
2. Snapshots may be created per statement or per transaction, depending on isolation level and engine.
3. Reading a consistent snapshot does not necessarily eliminate write skew.
4. Old versions must be cleaned up; overly long transactions can pressure storage and version maintenance.

Specifically: in **PostgreSQL**, `READ COMMITTED` typically takes a snapshot per statement, while `REPEATABLE READ` uses a single consistent snapshot for the transaction. In **MySQL InnoDB**, consistent reads and locking reads under `REPEATABLE READ` follow different rules; never infer exact engine behavior solely from an isolation level name in another engine.

### 4.3. Pessimistic vs. Optimistic Concurrency Control

**Pessimistic control** proactively acquires locks before modifying state: suited when conflict likelihood is high or decisions must rely on just-locked data. The main cost is lock hold duration and lock waits.

**Optimistic control** allows reading and computing, then checks at write time whether the data still matches the read version. If the version changed, the write fails and the application must reload, recompute, or retry.

Example:

~~~sql
-- Previously read version = 7 and stock = 8.
UPDATE products
SET stock = stock - 2,
    version = version + 1
WHERE id = 100
  AND version = 7
  AND stock >= 2;
~~~

If the updated row count is 0, another transaction may have changed the version, stock may no longer suffice, or the product may not exist. The application must determine the cause and handle it per business logic; never assume success.

**Optimistic does not mean lock-free at write time.** The database still coordinates the `UPDATE` statement. The benefit is avoiding holding locks throughout the read and compute phase, in exchange for potential retries under high contention.

### 4.4. Deadlocks and Serialization Failures

**Deadlock** occurs when T1 holds lock A and waits for B, while T2 holds lock B and waits for A. The database typically detects and aborts one transaction to break the wait cycle.

~~~text
T1: locks account 10 -> waits for account 20
T2: locks account 20 -> waits for account 10
                        ^ lock wait cycle ^
~~~

One way to reduce risk is always acquiring locks in the same order, such as ascending `account_id`. Keep transactions short, choose suitable indexes, and avoid slow network communication while holding locks.

**Serialization failure** occurs when the database cannot allow the current execution schedule to commit while still upholding `SERIALIZABLE` isolation; the database aborts one transaction so the application can retry. This can be normal operation of the data protection mechanism. Deadlocks and serialization failures are not identical, though both typically require controlled retries.

## 5. Choosing an Isolation Level for the Context

Isolation level names in the SQL standard describe minimum protection against certain read phenomena. Real-world behavior in PostgreSQL, MySQL/InnoDB, SQL Server, Oracle, etc. differs in snapshots, locking, concurrent update handling, and additional anomalies like write skew.

| Isolation level | General meaning | Caution needed |
|---|---|---|
| `READ UNCOMMITTED` | May permit observing uncommitted data in the standard model | Avoid when decisions require confirmed data; PostgreSQL treats this level name as `READ COMMITTED` |
| `READ COMMITTED` | Each read sees only committed data per engine rules | Separate statements may read different results; read–check–write sequences are race-prone |
| `REPEATABLE READ` | Protects repeated row reads per standard requirements; many engines use consistent snapshots | Must not be assumed to prevent all phantoms/write skew in every engine |
| `SERIALIZABLE` | Committed transactions have effects equivalent to a serial schedule | May wait, fail, and require retries; cost and implementation vary by engine |

Important notes:

- In the classic SQL standard anomaly table, `REPEATABLE READ` does not necessarily block all phantoms; **PostgreSQL Repeatable Read** actually uses snapshots and thus avoids phantoms in regular reads, yet can still experience write skew.
- **Serializable** does not make flawed business statements right; it only enforces serial equivalence. If a single transaction allows negative balances on its own, stronger isolation will not fix that bug.
- Not every operation needs `SERIALIZABLE`. A stock deduction on a single row can be protected effectively with **one conditional `UPDATE`** under `READ COMMITTED`.
- Reading from a **read replica** with replication lag or coordinating across external services falls outside a single-database transaction's isolation scope. End-to-end consistency must be evaluated.

Selection principle: identify the set of rows a decision depends on, whether the write actually evaluates the condition at write time, and expected conflict levels. Only then choose the isolation level, constraints, and locking strategy.

## 6. SQL Patterns That Preserve Correctness

The examples below use **PostgreSQL** syntax for illustration. `:product_id`, `:qty`, and colon-prefixed names are **application-bound parameters**, not literal SQL values runnable verbatim in `psql`.

### 6.1. Sales: Combine Checking and Stock Deduction into One Operation

Suppose we have these tables:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key TEXT NOT NULL UNIQUE,
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

An error-prone approach is:

~~~text
SELECT stock
-> application checks stock >= qty
-> INSERT order
-> UPDATE products SET stock = computed_value
~~~

Two transactions can both read remaining stock before either writes. A cleaner and safer approach for a single-product case is:

~~~sql
BEGIN;

UPDATE products
SET stock = stock - :qty
WHERE id = :product_id
  AND stock >= :qty
RETURNING id, stock;

-- Proceed only when UPDATE returns exactly one row.
-- If zero rows: ROLLBACK and report out-of-stock / product not found.

INSERT INTO orders (request_key, product_id, quantity)
VALUES (:request_key, :product_id, :qty);

COMMIT;
~~~

Why does this work?

- The `stock >= :qty` check is evaluated alongside the update statement itself. Concurrent updates on the same row are coordinated by the engine; a later transaction cannot deduct based on the same stale stock while bypassing the check at write time.
- The `CHECK (stock >= 0)` constraint adds another layer of data protection.
- `INSERT orders` and `UPDATE products` belong to the **same transaction**: if order creation fails, the stock deduction rolls back.
- `UNIQUE (request_key)` prevents storing duplicate entries for the same business request.

**Easy-to-miss detail:** on duplicate `request_key`, never use `INSERT ... ON CONFLICT DO NOTHING` and still commit after having deducted stock; that could deduct stock twice for one request. Roll back or implement an explicit idempotent flow, then query the existing order to return the corresponding result. Before updating, the application must also validate `qty > 0`; the `orders` schema above only rejects invalid values at insert time.

### 6.2. When Complex Decision Logic Is Needed: Intentional Row Locking

If processing must read multiple columns of the same row, compute conditions, and update based on them, you can use:

~~~sql
BEGIN;

SELECT stock, reserved_stock
FROM inventory
WHERE product_id = :product_id
FOR UPDATE;

-- Compute available quantity and decide based on the locked row.
UPDATE inventory
SET reserved_stock = reserved_stock + :qty
WHERE product_id = :product_id;

COMMIT;
~~~

This works well when the entire decision depends on the locked row. However, if "available" depends on **many other rows**, locking a single row may not fully protect the rule. You must identify the exact dataset across which all contending transactions must coordinate via a shared lock or constraint.

### 6.3. Optimistic Locking for Data Update Forms

One user opens an edit form with `version = 5`. Meanwhile, someone else saves version 6. When the first user clicks Save:

~~~sql
UPDATE documents
SET title = :new_title,
    body = :new_body,
    version = version + 1
WHERE id = :document_id
  AND version = :expected_version;
~~~

If `affected_rows = 0`, the application should report that the data changed, reload for comparison, or perform an intentional merge. Never silently overwrite someone else's just-saved work.

Version checking fits single-entity update conflicts. It **does not automatically prevent write skew** when two transactions modify two distinct entities and jointly violate a cross-entity invariant.

### 6.4. Money Transfer: Atomicity, Lock Ordering, and Condition Checks

Suppose transferring `amount` from `from_id` to `to_id`. Both updates must sit within **one transaction**; the source account needs sufficient funds, and the system must prevent two concurrent transfers from spending the same balance twice.

One straightforward approach is locking both rows **in ascending ID order**, then checking the locked balance:

~~~sql
BEGIN;

-- Application sorts both IDs ascending, then sequentially:
SELECT id, balance FROM accounts WHERE id = :smaller_id FOR UPDATE;
SELECT id, balance FROM accounts WHERE id = :larger_id FOR UPDATE;

-- Require from_id != to_id, amount > 0.
-- Verify both rows were found; check sufficient source balance from locked data.

UPDATE accounts
SET balance = balance - :amount
WHERE id = :from_id;

UPDATE accounts
SET balance = balance + :amount
WHERE id = :to_id;

COMMIT;
~~~

If funds are insufficient, an account is missing, or an error occurs, the transaction rolls back. Add `CHECK (balance >= 0)` when overdrafts are disallowed. Use exact numeric types like `NUMERIC` or integer minor currency units to avoid floating-point rounding errors.

Real-world transfers also require idempotent request keys, ledger/audit records, and side-effect controls. The example above illustrates single-database transaction coordination, not a complete payment system design.

### 6.5. Multi-Row Invariants: Lock a Coordination Point or Use SERIALIZABLE

Returning to the two doctors requesting time off. Locking only doctor A's or B's row causes no conflict because the two transactions modify different rows. You can design a `shifts` table and require **every request altering shift staffing to lock the same `shifts.id` row** before counting on-call staff and updating. That serializes decision-making on the same shift.

Another option is using `SERIALIZABLE` across **read on-call count → check → set off call → commit**, then retrying the entire transaction when the database reports a serialization failure. Verify exact conflict detection behavior and retry strategy for the engine in use.

**Declarative constraints are still preferred** whenever an invariant can be expressed directly: `UNIQUE` for unique codes, `FOREIGN KEY` for references, `CHECK` for single-row values, and appropriate exclusion constraints (such as PostgreSQL exclusion constraints for overlapping intervals). They are generally far more reliable than scattered application checks.

## 7. Retries, Timeouts, and Idempotency

### 7.1. Cases Requiring Retries

A sound concurrency control design expects transactions to fail occasionally even with valid input:

- **Serialization failure:** PostgreSQL typically reports SQLSTATE `40001`.
- **Deadlock:** PostgreSQL typically reports SQLSTATE `40P01`.
- **Optimistic version conflict:** `UPDATE` affects zero rows because the version changed.
- **Lock timeout:** a transaction cannot wait longer than policy allows.

Not every error is retryable. Invalid input, genuinely insufficient balance, or business rule violations must return proper errors. A `UNIQUE` violation may indicate a duplicate request; look it up by `request_key` instead of retrying blindly.

### 7.2. Retry the Entire Decision, Not Just the Final SQL Statement

When a transaction aborts due to conflict, earlier read results may already be stale. Therefore, **start a new transaction, re-read, re-check invariants, and re-execute the entire logic**.

~~~text
attempt = 1..MAX_ATTEMPTS
    begin transaction
    read required state
    validate business conditions
    update and write related data
    commit

    if retryable serialization failure / deadlock:
        rollback (if needed)
        wait a short backoff with jitter
        restart from scratch on a new transaction
    if business error:
        return appropriate outcome
    if retry budget exceeded:
        return controlled error and log/record metric
~~~

Bound the attempt count and use short jittered backoff to avoid multiple clients repeatedly colliding on the same hotspot. Never perform unbounded retries inside a web request.

In Spring applications, `@Transactional` defines transaction boundaries via the transaction manager, but **retries must wrap an invocation that creates a fresh transaction**, rather than looping inside a transaction already marked for rollback. Also review rollback configuration for specific exception classes and database exceptions.

### 7.3. Side Effects and the "Committed Without Client Knowing" Problem

A client can time out immediately after the database commits successfully. If the client resends the request, a new transaction could create duplicate orders or transfers if an **idempotency key** is missing.

To prevent duplicate processing:

1. Assign a stable `request_key` to the same business operation.
2. Enforce a uniqueness constraint in the database and persist associated status/results.
3. When receiving the same key again, return the processed result or in-progress status after verifying that parameters do not conflict.
4. Ensure all business updates and the processing marker belong to the appropriate transaction.

If post-commit events must be published, use a **transactional outbox**: write business changes and the event record in the same database transaction, then let a separate worker publish events with idempotent delivery handling. Never call an external payment API or send an email and assume a database rollback will undo that external action.

## 8. Why Can Correctness Protection Reduce Performance?

### 8.1. Contention Determines Useful Parallelism

If two transactions update two independent rows, many engines can execute them quite concurrently. If thousands of transactions all try to update the exact same inventory, account, or counter row, many operations must wait or retry.

~~~text
Low contention:
T1: update row A ---- COMMIT
T2: update row B ---- COMMIT
T3: update row C ---- COMMIT

Shared hotspot:
T1: lock X -> update -> COMMIT
T2:     wait X --------> lock X -> COMMIT
T3:     wait X ------------------> lock X -> COMMIT
~~~

When contention rises, adding workers or enlarging the connection pool does not necessarily raise throughput. More connections may simply create longer queues, pushing p95/p99 latency up and increasing timeout rates.

### 8.2. Common Cost Sources

| Cost source | Symptom | Investigation and mitigation direction |
|---|---|---|
| Lock wait | Slow queries even when CPU is not high | Identify lock-holding transactions and shorten hold duration |
| Deadlock | Transactions aborted in waves | Enforce consistent lock ordering, narrow lock scope |
| Excessive retries | CPU/DB load rises while commit rate stays low | Measure conflict rate, reduce hotspots, or change strategy |
| Long transactions | Old versions retained long, locks held long | Move non-transactional tasks outside, commit early |
| Large data scans | More rows updated/locked than expected | Inspect execution plans and index filter conditions properly |
| Single-row hotspot | Throughput saturates as clients increase | Redesign workload partitioning if invariants allow |
| Over-sized connection pool | Many sessions waiting on each other, tail latency spikes | Cap concurrency to DB capacity, measure queue wait |
| External I/O inside transaction | Locks held during API/file/network calls | Move external work post-commit or use outbox |

An appropriate index can help queries locate target rows faster and reduce processing time. However, indexes also add update overhead and cannot replace proper locks or constraints. Never optimize by blindly adding indexes or lowering isolation.

### 8.3. Optimize in Order

**Step 1 — Narrow transaction boundaries.** Keep inside a transaction only the reads/writes needed for one consistent decision; avoid slow queries, long computations, or external service calls between `BEGIN` and `COMMIT`.

**Step 2 — Narrow contended data scope.** Use indexed `WHERE` predicates, update only needed rows, and avoid locking overly broad sets. If the business allows, partition workloads by tenant, warehouse, account, or shard.

**Step 3 — Use a single atomic SQL statement when sufficient.** `UPDATE ... SET stock = stock - n WHERE stock >= n` is usually cleaner than "SELECT then UPDATE," reducing round trips and the conflict window.

**Step 4 — Match strategy to contention level.** Low conflicts with long user editing: version checks usually fit well. High conflicts with short decisions: intentional locking or atomic updates may waste fewer retries.

**Step 5 — Measure under realistic load.** Compare throughput, latency, retry/abort rate, and invariant violation rate. Never trade away correctness while measuring only HTTP success counts.

### 8.4. Metrics to Observe

- **Throughput:** business transactions actually committed per second, separate from request rate and retry rate.
- **Latency:** p50, p95, p99 end-to-end and database times; distinguish SQL execution time from lock wait time.
- **Lock wait:** wait counts, wait durations, blocking transactions holding up others.
- **Deadlock / serialization abort:** counts and rates by business operation, trend across load.
- **Retry rate:** retries per successful request; requests exhausting retry budget.
- **Database resources:** CPU, I/O, buffer/cache, active connections, and connection pool wait queue.
- **Data correctness:** business metrics such as oversold orders, duplicate requests, or violated invariants.

With PostgreSQL, you can start with illustrative diagnostic queries:

~~~sql
-- Find sessions currently waiting on a Lock resource at observation time.
SELECT pid, state, wait_event_type, wait_event, query
FROM pg_stat_activity
WHERE wait_event_type = 'Lock';

-- Cumulative deadlocks per database since stats reset.
SELECT datname, deadlocks
FROM pg_stat_database;
~~~

These metrics are clues for investigation, not self-sufficient proof of root cause. Combine them with logs, query plans, measurement windows, engine versions, and actual configuration.

## 9. Testing Correctness Under Concurrent Load

Testing a single transaction in isolation cannot prove safety under contention. To reproduce issues, drive concurrent clients **simultaneously with intentionally initialized data**.

### 9.1. Testing Two Buyers for the Last Item

**Setup:** create a product with `stock = 1`, clear test orders, and use two independent connection sessions. Both submit orders for the same product with different `request_key` values.

**Synchronization:** use a test barrier so both requests start close together, or pause deterministically right after the read step in a deliberately buggy read–check–write version; do not rely solely on random `sleep` calls as proof.

**Expectation:** at most one order **commits successfully**, and remaining stock is 0. The failed transaction due to insufficient stock or conflict must produce a clean result; no "ghost" order is created.

**Scale out:** increase to tens or hundreds of clients, repeating across many independent datasets. Verify invariants after all transactions complete while measuring retries, latency, and lock waits.

### 9.2. Testing Write Skew

Initialize two doctors on call. Run two concurrent transactions, each reading the on-call count before either writes; each attempts to turn off a different doctor. Under the chosen invariant-protection strategy, the acceptable result is at least one doctor remaining on call; if a serialization failure occurs, the application must retry and re-check rather than committing both.

### 9.3. Testing Retries and Lost Responses

- Force a controlled deadlock or serialization failure; verify retries use a **new transaction** and are bounded.
- Resend the same `request_key` after the first request commits; verify orders or transfers are not duplicated.
- Simulate a client timeout after commit; verify querying by request key returns the persisted outcome.
- If using an outbox, simulate delivering the same event multiple times and verify idempotent consumer handling.

Test assertions must distinguish three states: transaction committed successfully, transaction intentionally rolled back, and unknown outcome due to lost connection. "Client did not receive a response" does **not** imply the database rolled back.

## 10. Decision Workflow When Designing a Concurrent Operation

For each use case, walk through these questions:

1. **What is the invariant?** Express it as a clear predicate, such as `stock >= 0` and "never accept more orders than allocatable stock."
2. **What does the transaction read and write?** One row, multiple rows, a predicate-matched set, or data across multiple systems?
3. **If two transactions run concurrently, which condition can go stale?** Trace a concrete T1/T2 interleaved schedule.
4. **Can any database constraint enforce it?** Prefer `UNIQUE`, `CHECK`, foreign keys, or exclusion constraints when applicable.
5. **Can the operation be expressed as a single conditional SQL statement?** If yes, that is often the simplest and most efficient solution for single-row updates.
6. **If multiple rows must be checked, how do competing transactions coordinate?** Consider a shared lock, data model redesign, or `SERIALIZABLE` with retries.
7. **Which failures must be handled?** Unmet business conditions, optimistic conflicts, deadlocks, serialization failures, timeouts, duplicate requests.
8. **Has performance been measured?** Benchmark contention on genuinely conflicting data, measuring the metrics in section 8.

Quick reference table:

| Scenario | Typically suitable approach | What to avoid |
|---|---|---|
| Increment same-row counter | Atomic `UPDATE value = value + 1` | Read–increment in app–write fixed value |
| Deduct stock of one product | Conditional `UPDATE` and check affected rows | Read stock first then update unconditionally |
| Users editing the same document | Optimistic `version` or conflict detection | Silent overwrites |
| Transfer money between two accounts in one DB | One transaction, consistent locks/checks, idempotency | Two independent updates, retrying without request key |
| Invariant across a set of rows | Appropriate constraints; lock coordination point; serializable + retry | Locking only the individual row each transaction modifies |
| Workflow with external APIs | Transactional outbox or idempotent orchestration | Assuming DB rollback undoes external side effects |
| High-contention hotspot | Measure lock wait/retries then reduce contention compatible with invariants | Scaling workers/connection pools indefinitely |

## 11. Check Your Understanding

**Scenario A.** Two transactions run `SELECT stock` and see 5, then each deducts 3 via `UPDATE products SET stock = 2`. Why can a final stock value of 2 still be wrong? How do you fix it?

*Hint:* Stock reflects only one deduction, yet the business may have accepted two orders totaling 6 units. Combine checking and deduction into one conditional `UPDATE` inside the same transaction that creates the order.

**Scenario B.** One transaction reads an on-call count of 2 and sets one doctor off call. Another transaction does the same for the other doctor. Why is an optimistic version check **on each doctor's row** insufficient?

*Hint:* The two transactions update different rows, so no same-row version conflict occurs. The "at least one person on call" rule depends on the entire set of rows.

**Scenario C.** Lost updates are gone, yet p99 latency spikes sharply when request volume doubles. Which metrics should you inspect before scaling up hardware?

*Hint:* Check lock waits, active/waiting transaction counts, transaction duration, retry/abort rates, row hotspots, and connection pool utilization. Adding resources only helps if the bottleneck truly lies in those resources.

**Scenario D.** A client submits a transfer request and hits a timeout. Should it retry with a new request key?

*Hint:* No, because the first attempt may already have committed. Retry or query using the **same idempotency key** to determine the outcome and guarantee the system does not transfer twice.

## 12. Takeaways for Practice

Correctness in concurrent transactions does not come from a single isolation level setting. It comes from **defining invariants, grouping dependent steps into the same transaction, applying appropriate constraints and coordination mechanisms, and handling conflicts and retries accurately**.

Performance must also be understood from real measurements: snapshot reads can reduce waits, atomic updates cut round trips, properly scoped locks protect business decisions, and short transactions release resources early. When many transactions contend on a hotspot, the system pays via waits, retries, or data model changes; simply increasing connection counts does not resolve the underlying contention.

A design is satisfactory when concurrent schedules continue to uphold invariants, retryable errors are handled cleanly with bounds and observability, and throughput and latency meet targets under realistic load.
