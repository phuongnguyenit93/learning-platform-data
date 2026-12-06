# Choosing Isolation Levels Based on Invariants and Access Patterns

A persistence feature can pass single-threaded tests yet fail when two concurrent requests read and modify the same data. Examples include two users buying the last unit of a product, two doctors requesting leave on the same shift, or two room-booking requests seeing the same open slot. Each transaction may obey its own check steps while the final result still breaks business rules.

This lesson belongs to the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. We will select isolation levels based on **data invariants**, **read/write patterns of concurrent transactions**, and **protection cost**. The approach applies to persistence boundaries in Java with JDBC, Spring, and relational DBMSs.

**Core principle:** state the condition that must hold after every commit before asking whether to use READ COMMITTED, REPEATABLE READ, or SERIALIZABLE.

## 1. Learning Objectives

After this lesson, learners can:

- Express a business invariant as a verifiable condition.
- Distinguish dirty read, non-repeatable read, phantom, lost update, and write skew through a two-transaction schedule.
- Explain why identical isolation level names do not guarantee identical behavior across all databases.
- Choose constraints, atomic SQL, optimistic locking, explicit locks, or SERIALIZABLE according to access patterns.
- Configure isolation levels in Java and Spring, placing retries outside the transaction being retried.
- Design concurrency tests that force race conditions to surface and evaluate lock waits, aborts, throughput, and latency.

## 2. Starting from Business Invariants

An **invariant** is a condition that must always hold in any data state considered valid, especially after each transaction commits.

| Scenario | Invariant | Data needing coordination |
|---|---|---|
| Sales | Sellable stock quantity is non-negative | One inventory row per SKU/warehouse |
| Accounts | Cannot spend beyond available balance when overdraft is disallowed | One or more balance/hold rows |
| Order creation | Order code is unique within tenant scope | Multiple concurrent INSERTs that may collide on keys |
| On-call schedule | Each shift always has at least one doctor on call | Multiple rows of one shift |
| Room booking | No two confirmed bookings overlap in room and time | A set of rows matching a range condition |
| Reporting | Numbers read in the same report reflect one logical point in time | Multiple SELECTs and tables |
| Quota grants | Total grants do not exceed campaign quota | Multiple users sharing a quota |

For each invariant, answer:

1. **Who can write?** Only one API, or also batch jobs, consumers, migrations, or other services?
2. **Who reads before deciding to write?** Point lookup by primary key, range scan, or counting an entire matching row set?
3. **Do transactions write the same row?** If they read a shared set and write two different rows, ordinary row conflicts may not detect the bug.
4. **Can the database express the condition as a constraint or a single atomic SQL statement?** This is often the simplest protection.
5. **If an attempt is rejected, can the whole unit of work be retried safely?** External HTTP calls, emails, or payments do not roll back automatically.

Do not infer an isolation level solely from a list of SELECT and UPDATE operations while ignoring how requests can interleave.

## 3. Reading Concurrent Execution Schedules

Let T1 and T2 denote two transactions on two independent connections:

~~~text
Time           Transaction T1                 Transaction T2
   |           BEGIN                          BEGIN
   |           SELECT ... -> state A
   |                                          SELECT ... -> state A
   |           UPDATE row X
   |                                          UPDATE row Y
   |           COMMIT
   v                                          COMMIT
~~~

A transaction executing read, check, update, commit in the right sequence **is not enough** to prove the final state is right. Two transactions can both rely on stale data to make mutually conflicting business decisions.

### 3.1. Dirty Read: Reading Uncommitted Data

~~~text
T1: UPDATE accounts SET balance = 20 WHERE id = 1; -- uncommitted
T2: SELECT balance FROM accounts WHERE id = 1;      -- may see 20
T1: ROLLBACK;
~~~

If T2 sees 20 and computes using it, the decision was made from a state that was never committed. READ COMMITTED by definition prevents dirty reads. PostgreSQL does not perform dirty reads even when READ UNCOMMITTED is requested: that mode is treated like READ COMMITTED.

### 3.2. Non-Repeatable Read: Same Row, Two Reads, Two Values

~~~text
T1: BEGIN;
T1: SELECT balance FROM accounts WHERE id = 1; -- 100
T2: UPDATE accounts SET balance = 200 WHERE id = 1; COMMIT;
T1: SELECT balance FROM accounts WHERE id = 1; -- 200 at READ COMMITTED
T1: COMMIT;
~~~

In PostgreSQL READ COMMITTED, each statement typically gets its own snapshot of committed changes. Two SELECTs in the same transaction can therefore see two different versions.

For a request that merely fetches one row and returns it, this can be completely acceptable. For a report that must compute totals and details on the same snapshot, it can make results temporally inconsistent.

### 3.3. Phantom: The Set of Rows Matching a Condition Changes

~~~text
T1: SELECT COUNT(*) FROM bookings
    WHERE room_id = 5 AND status = 'CONFIRMED';  -- 3
T2: INSERT INTO bookings(... room_id=5, status='CONFIRMED');
T2: COMMIT;
T1: SELECT COUNT(*) FROM bookings
    WHERE room_id = 5 AND status = 'CONFIRMED';  -- 4 at READ COMMITTED
~~~

Non-repeatable read usually illustrates **one row changing**. Phantom usually refers to **an entire row set** defined by WHERE: new rows added, or rows no longer matching the condition.

The SQL standard distinguishes REPEATABLE READ and SERIALIZABLE regarding phantom possibility. However, **PostgreSQL REPEATABLE READ uses snapshot isolation and does not observe phantoms in regular reads within the same transaction**. Detailed behavior depends on the database; do not draw general conclusions solely from the level name.

### 3.4. Lost Update: Overwriting Each Other's Changes

Initially stock equals 10. Both transactions read 10 in the Java application, compute 9, and then save 9:

~~~text
T1: SELECT available FROM inventory WHERE sku='A'; -- 10
T2: SELECT available FROM inventory WHERE sku='A'; -- 10
T1: UPDATE inventory SET available=9 WHERE sku='A'; COMMIT;
T2: UPDATE inventory SET available=9 WHERE sku='A'; COMMIT;
~~~

Two sales occurred, yet inventory decreased by only one. The **read → compute → write** pattern can cause lost updates when the isolation mechanism and statement permit overwriting with a precomputed value. PostgreSQL REPEATABLE READ may reject updating the same row after conflict; at READ COMMITTED, writing a fixed value from an old read remains dangerous.

A better protection for a single-row counter is:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'A'
  AND available >= 1
RETURNING available;
~~~

In PostgreSQL READ COMMITTED, updates on the same row coordinate via row locks, and the condition can be re-evaluated after waiting for another transaction. When only 1 unit remains, two conditional UPDATEs cannot both succeed in deducting if all write paths follow this rule. Zero rows returned means no matching row existed when the command applied; the application should distinguish out-of-stock from non-existent SKU if required by the API contract.

### 3.5. Write Skew: Writing Different Rows While Breaking a Shared Rule

A shift must always have at least one doctor on call:

~~~sql
CREATE TABLE doctor_shift (
    shift_id  bigint NOT NULL,
    doctor_id bigint NOT NULL,
    on_call   boolean NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);
~~~

Initially both A and B have on_call=true. T1 wants A to leave; T2 wants B to leave. Both execute:

~~~sql
SELECT COUNT(*) FROM doctor_shift
WHERE shift_id = 7 AND on_call = true;

-- If count > 1, let the corresponding doctor leave.
UPDATE doctor_shift SET on_call = false
WHERE shift_id = 7 AND doctor_id = :doctorId;
~~~

A dangerous execution schedule:

| Step | T1: let A leave | T2: let B leave |
|---|---|---|
| 1 | Reads count = 2 | |
| 2 | | Reads count = 2 |
| 3 | Writes row A to false | |
| 4 | | Writes row B to false |
| 5 | COMMIT | |
| 6 | | COMMIT |
| Result | **No one remains on call** | |

The transactions do not overwrite the same row. In PostgreSQL REPEATABLE READ, **snapshot isolation can permit write skew** because both transactions decide from valid snapshots and then write different rows.

In PostgreSQL SERIALIZABLE, read/write dependency checking detects non-serializable schedules; one transaction may be aborted with SQLSTATE **40001**. When retrying the entire transaction, it reads the remaining on-call count after the other transaction's commit and prevents the last doctor from leaving.

## 4. Understanding Isolation Levels and Differences Across DBMSs

| Level | Core property | What to watch out for |
|---|---|---|
| READ UNCOMMITTED | Under theoretical model, dirty reads possible | PostgreSQL executes equivalently to READ COMMITTED |
| READ COMMITTED | Does not see uncommitted changes | Each SQL statement can use a different snapshot; multi-step check-then-write needs extra protection |
| REPEATABLE READ | No non-repeatable reads per SQL standard | PostgreSQL keeps a stable snapshot for regular reads, no phantoms, yet write skew risk remains |
| SERIALIZABLE | Outcome of committed transactions equals some serial execution order | May wait or abort; application must retry entire transaction on serialization error |

**Do not equate two concepts:**

- **Snapshot consistency:** reads inside a transaction see the same version of data.
- **Serializability:** all committed transactions produce an outcome equivalent to a valid serial schedule.

A consistent snapshot is insufficient to protect all multi-row invariants. The doctor schedule is an example: two transactions both read count=2 from consistent snapshots, yet committing both violates the invariant.

### 4.1. PostgreSQL

- READ COMMITTED provides a new snapshot per statement; UPDATE can wait on a locked row and re-evaluate its condition against the committed version.
- REPEATABLE READ preserves a transaction snapshot; same-row updates after a concurrent modification may be rejected rather than overwritten, yet write skew across different rows can still occur.
- SERIALIZABLE relies on detecting dangerous conflict structures to guarantee serializable behavior, potentially aborting at statement or commit time; it **does not** mean locking the entire database until one transaction finishes.

### 4.2. Other DBMSs

MySQL/InnoDB differentiates consistent reads from locking/current reads, with next-key/gap locks in specific scenarios. SQL Server has snapshot / read committed snapshot options depending on configuration. Other systems may share isolation level names while locks and snapshots behave differently.

When correctness must be proven, pin down **the DBMS, version, isolation configuration, SQL statements, indexes, and write paths** before concluding. Do not carry PostgreSQL descriptions verbatim across every DBMS.

## 5. Choosing Protection Tools by Invariant Shape

### 5.1. Constraint: If the Database Can Express the Rule, Let the DB Enforce It

Example: each tenant has unique order codes:

~~~sql
CREATE TABLE orders (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    order_code text NOT NULL,
    UNIQUE (tenant_id, order_code)
);
~~~

Two requests running SELECT to verify code ABC does not exist yet can still both see empty results. A UNIQUE constraint blocks a final state with duplicate rows under the same key. The application must handle UNIQUE conflicts or upsert according to the business contract.

Single-row invariants can use CHECK:

~~~sql
CREATE TABLE inventory (
    sku text PRIMARY KEY,
    available integer NOT NULL CHECK (available >= 0)
);
~~~

CHECK does not automatically protect multi-row aggregate rules such as "at least one doctor on call." Enforcing that rule requires another design.

### 5.2. Atomic UPDATE: Check Condition Inside the Write Statement

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity
RETURNING available;
~~~

A single conditional write is generally better than SELECT, compute in Java, then UPDATE a fixed value. Ensure the deducted quantity is positive and handle 0-row results; constraints must still protect other write paths.

### 5.3. Optimistic Locking: Protecting an Entity via Version

~~~sql
CREATE TABLE order_state (
    id bigint PRIMARY KEY,
    status text NOT NULL,
    version bigint NOT NULL DEFAULT 0
);

UPDATE order_state
SET status = 'CONFIRMED', version = version + 1
WHERE id = :orderId
  AND status = 'PENDING'
  AND version = :expectedVersion;
~~~

If UPDATE returns 0 rows, the entity is no longer in the expected status/version. The application must report a conflict or reload. In JPA, `@Version` supports optimistic locking when updates flow through the corresponding entity mechanism; bulk SQL or other write paths can bypass version checking unless explicitly coordinated.

Optimistic locking **does not** automatically resolve invariants over a multi-row set checked only via `SELECT COUNT(*)`.

### 5.4. Guard Row: Locking a Common Point Before Deciding

For a shift, you can create a row representing the shift and require **every write path** to lock that row before counting and modifying doctors:

~~~sql
CREATE TABLE shifts (
    id bigint PRIMARY KEY,
    starts_at timestamptz NOT NULL
);

BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT id FROM shifts WHERE id = 7 FOR UPDATE;

SELECT COUNT(*) FROM doctor_shift
WHERE shift_id = 7 AND on_call = true;

-- If count > 1 and the requester is still on_call:
UPDATE doctor_shift
SET on_call = false
WHERE shift_id = 7 AND doctor_id = 101 AND on_call = true;

COMMIT;
~~~

T2 concurrently modifying shift=7 must wait on the locked guard row. When T2 proceeds at READ COMMITTED, it recounts after T1's commit and can reject letting the last doctor leave.

**For this to be correct:** the guard row must exist, all transactions affecting the same invariant must lock the same guard before checking/writing, and all write paths must obey the rule. It creates contention on hot groups, yet is usually very easy to reason about.

Merely running `SELECT ... FOR UPDATE` on existing rows does not automatically lock **non-existent rows** or future rows matching a predicate. Range/predicate locking behavior depends on the database and access path.

### 5.5. SERIALIZABLE: When Rules Span a Predicate

If no simple constraint or coordination point exists, serializable transactions are a suitable choice to detect schedules where two transactions read a predicate and write different rows:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) FROM doctor_shift
WHERE shift_id = 7 AND on_call = true;

-- Update only if business conditions allow.
UPDATE doctor_shift
SET on_call = false
WHERE shift_id = 7 AND doctor_id = 101 AND on_call = true;

COMMIT;
~~~

Both transactions may pass the initial read, yet at least one cannot commit in PostgreSQL SERIALIZABLE's write-skew schedule. Upon receiving a serialization failure, you must **redo the entire transaction** starting from reading the count, instead of repeating only the UPDATE.

Ensure relevant writers cooperate with the protection mechanism; if one flow updates outside transactions or skips check logic, the invariant can still be broken.

## 6. Decision Table by Access Pattern

| Scenario | Access pattern | Starting strategy | What to check |
|---|---|---|---|
| Two requests deduct stock for same SKU | Multiple UPDATEs contending on one row | READ COMMITTED + atomic UPDATE + CHECK | Are any other write paths bypassing the condition? |
| Create unique order code | Concurrent INSERTs contending on logical key | UNIQUE + conflict/idempotency handling | Tenant scope, soft-delete states |
| Transition state of one order | Read-modify-write on one entity | Version compare-and-set or row lock | Does the request carry the matching version? |
| At least one person per shift | Read COUNT on set, write two different rows | Guard row + lock, or SERIALIZABLE + retry | Do all writers follow the workflow? |
| Non-overlapping bookings | Range-predicate read, INSERT new row | Range constraint if DB supports, guard, or SERIALIZABLE | Boundary conditions, timezones, indexes, retries |
| Multi-query report on same snapshot | Repeated reads across tables, few/no writes | Read-only REPEATABLE READ per suitable DB | Where snapshot sits, transaction duration |
| DB + HTTP + broker workflow | Multiple resources outside one transaction | Local transaction + outbox, Saga, idempotency | DB isolation does not cover external services |
| Very hot write row group | Many writers locking/updating together | Shorten transactions, reduce hotspots, atomic updates | Lock waits, deadlocks, throughput, p95 |

The table is merely a starting point for design. One project may choose SERIALIZABLE as default if data and load fit; another may use READ COMMITTED and enforce most rules with constraints and atomic SQL. What matters is **reasoning explicitly about invariants and concurrent schedules**, not picking a level out of habit.

### 6.1. When Many Requests Update the Same Row

Suppose a popular SKU sees thousands of sales per minute. Raising the isolation level does not remove the hotspot: same-row writes still require coordination. If each request can deduct stock with a conditional UPDATE, that approach is usually simpler and cheaper to reason about.

Monitor updated row counts, contention on hot SKUs, lock hold times, and retries. When throughput needs exceed a single row's capacity, consider reservations or warehouse-level partitioning, though the aggregate invariant must be redesigned accordingly.

### 6.2. When Two Requests Read the Same Set but Update Different Rows

This is the classic **write skew** hazard: doctors requesting leave, two admins canceling the last reservation, or two tasks checking total quota and writing separate detail rows. Locking updates on individual target rows may fail to block conflicting decisions.

Find a **common synchronization point** that every transaction must lock before deciding, or use SERIALIZABLE with retries. Do not merely switch to REPEATABLE READ and assume a consistent snapshot suffices.

### 6.3. When a Read-Only Transaction Runs Multiple SQL Statements

For instance, a report computing order count, total amount, and refunds across separate SELECTs. If all figures must share one snapshot, PostgreSQL REPEATABLE READ can fit better than READ COMMITTED.

However, a report lasting several minutes can retain an old snapshot and impact old-version cleanup or connection resources. Define max duration, optimize SQL, and consider snapshotting metrics / materialized results if appropriate.

### 6.4. When a Predicate Covers Rows That Do Not Yet Exist

Checking "no overlapping booking exists yet" and then INSERTing easily hits phantoms and races:

~~~sql
SELECT COUNT(*) FROM bookings
WHERE room_id = :roomId
  AND status = 'CONFIRMED'
  AND starts_at < :newEnd
  AND ends_at > :newStart;
~~~

If no overlapping row exists yet, `SELECT FOR UPDATE` on an empty result may lock nothing in some systems. In PostgreSQL, an **exclusion constraint** on the range and `room_id` can express the rule at the schema level when business conditions permit; otherwise use a per-room guard row or SERIALIZABLE with retries and test boundary cases.

Clearly define half-open intervals `[start, end)`, timezones, and which booking statuses occupy a room.

## 7. Setting Isolation Levels in Java/JDBC

When managing JDBC transactions manually, set isolation on the connection before starting the transaction, execute all related reads/writes on the same connection, and roll back on failure.

~~~java
try (Connection connection = dataSource.getConnection()) {
    int originalIsolation = connection.getTransactionIsolation();
    boolean originalAutoCommit = connection.getAutoCommit();

    try {
        connection.setTransactionIsolation(
            Connection.TRANSACTION_SERIALIZABLE
        );
        connection.setAutoCommit(false);

        // All operations must use this connection.
        validateBusinessInvariant(connection);
        applyBusinessUpdate(connection);

        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }
        throw ex;
    } finally {
        connection.setAutoCommit(originalAutoCommit);
        connection.setTransactionIsolation(originalIsolation);
    }
}
~~~

This is an illustrative example, not a production-ready JDBC utility. Handle commit connection-loss cases with **indeterminate** outcomes separately, as well as errors while restoring connection properties. Connection pools/frameworks usually manage session resets; only change isolation via mechanisms supported by the pool and driver. In Spring, do not manually commit/rollback a connection managed by the transaction manager.

A serialization failure in PostgreSQL typically carries SQLSTATE **40001**. After receiving this error, the failed transaction cannot continue. If retrying, open a new transaction and redo **both reads and write decisions**. Lost ACKs on commit are not automatically 40001; use idempotency or reconciliation to avoid duplicate side effects.

## 8. Spring `@Transactional`: Accurate Boundaries Matter More Than Annotations

Suppose a repository reads and writes shift schedule data in the same PostgreSQL DataSource:

~~~java
@Service
public class OnCallTransactionService {
    private final DoctorShiftRepository repository;

    public OnCallTransactionService(DoctorShiftRepository repository) {
        this.repository = repository;
    }

    @Transactional(isolation = Isolation.SERIALIZABLE)
    public void removeFromOnCall(long shiftId, long doctorId) {
        int onCallCount = repository.countOnCall(shiftId);

        if (onCallCount <= 1) {
            throw new IllegalStateException(
                "A shift must have at least one doctor on-call"
            );
        }

        int changed = repository.markOffCall(shiftId, doctorId);
        if (changed != 1) {
            throw new IllegalStateException(
                "Doctor is not on-call for this shift"
            );
        }
    }
}
~~~

In the repository, `markOffCall` needs a predicate matching the exact on-call row:

~~~sql
UPDATE doctor_shift
SET on_call = false
WHERE shift_id = :shiftId
  AND doctor_id = :doctorId
  AND on_call = true;
~~~

If two serializable transactions both read doctor count 2 and update two different doctors, PostgreSQL prevents both from committing in a write-skew schedule; one attempt can hit serialization failure. After retrying from the beginning, the count logic decides again based on the fresh state.

**Important pitfall:** if a `@Transactional` method joins an existing transaction, the isolation setting declared on the inner method normally does not upgrade the outer transaction's level. When tight control is needed, verify the transaction manager, propagation, how proxies invoke methods, and existing-transaction validation settings such as `validateExistingTransactions` in your Spring environment.

### 8.1. Retry Must Sit Outside the Transaction

The orchestration layer should sit **outside** the `@Transactional` method being retried, so each attempt invokes through the Spring proxy and opens a fresh transaction:

~~~java
@Service
public class OnCallCommandService {
    private final OnCallTransactionService txService;

    public OnCallCommandService(OnCallTransactionService txService) {
        this.txService = txService;
    }

    public void remove(long shiftId, long doctorId) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                txService.removeFromOnCall(shiftId, doctorId);
                return;
            } catch (CannotSerializeTransactionException
                     | DeadlockLoserDataAccessException ex) {
                if (attempt == 3) {
                    throw ex;
                }
                // Jittered backoff, retry budget, and metrics as appropriate.
                // Next attempt re-runs the ENTIRE method in a new transaction.
            }
        }
    }
}
~~~

The exceptions above illustrate types that Spring's translation layer can map from database errors. Exact classification requires checking the driver, exception translation, and SQLSTATE. Do not blindly retry UNIQUE errors, invalid data errors, or business exceptions like "only one doctor left on call": those errors will not vanish merely by calling again.

If each retry re-sends emails, calls payment APIs, or publishes messages, the application can produce duplicate effects that a database rollback cannot erase. When events must be emitted after commit, record the intent via a **transactional outbox** in the same DB transaction and let a dispatcher process it durably in another step.

### 8.2. What Spring Does Not Do Automatically for You

- Self-calls via `this.someMethod()` inside the same object generally bypass transactional proxies.
- Isolation levels belong to **newly created transactions**; when joining an existing transaction, the outer configuration typically governs.
- `@Transactional(readOnly = true)` is an optimization/enforcement hint depending on configuration, not a substitute for isolation or DB permissions.
- `REQUIRES_NEW` creates a separate transaction; it does not make two transactions commit atomically together.
- Transaction context does not automatically propagate to `@Async` threads or separate processes.
- Two independent DataSources / transaction managers do not automatically form one single transaction.
- Keeping transactions open during long HTTP calls increases connection holding, locks, and conflict risk.

## 9. SERIALIZABLE: Correctness Must Have Its Cost Measured

SERIALIZABLE ensures the outcome of committed transactions matches a suitable serial execution order within the database scope. It does not force the database to line up every request sequentially; PostgreSQL can run concurrently and abort some attempts when dangerous conflicts are detected.

Costs depend on workload:

- Longer transactions have higher odds of touching data used by another transaction.
- Wide predicate reads or poorly indexed queries can increase work and conflict-dependency footprints.
- Many writers contending on the same data group raise retries, lock waits, and reduce throughput.
- Whole-transaction retries increase the actual SQL executed per successful request.
- Long-held transactions impact pools and DB resources even when they ultimately roll back.

There is no rule that SERIALIZABLE is always slower by a fixed multiplier. Measure on representative data and concurrency levels while checking **that invariants still hold**.

| Metric | Question |
|---|---|
| PostgreSQL serialization failures (40001), deadlocks (40P01) | How many attempts had to abort? |
| Attempts per successful request | How much extra DB load do retries add? |
| Lock waits and transaction duration | Are there long transactions or overly hot rows? |
| Request median, p95, p99 | Are users experiencing large latency spikes from retries? |
| Throughput, CPU, I/O, connection pool | Did the change reduce overall processing capacity? |
| Invariant violation count | Are there correctness bugs in unprotected write paths? |

For high-contention write volumes, reshaping the data model or converting business operations into atomic steps can fit better than raising isolation levels.

## 10. Replicas, Caches, and Multiple Resources: Boundaries of Guarantees

Suppose an API writes an order to the primary using a SERIALIZABLE transaction. Immediately afterward, another request reads from an asynchronously lagging read replica and sees stale state. That is a **cross-resource stale read** issue, not a write skew bug between transactions on the primary.

Similarly, an un-invalidated cache can return stale versions. If a decision requires guaranteed visibility of fresh state, specify where to read from and the consistency model of that read source. `@Transactional` does not automatically upgrade cache or replica consistency.

Changes in other databases, message brokers, HTTP APIs, and object storage also do not automatically belong to the local transaction. DB isolation protects access schedules within the DB transaction scope; external resources need idempotency, outboxes, or suitable business coordination.

## 11. Concurrency Testing to Prove Your Choice

Single-threaded tests do not reproduce write skew or lost updates. For multi-row invariants, use **two independent connections and transactions**, coordinating steps with barriers/latches to force the dangerous execution schedule to occur.

~~~text
Initially: shift=7 has doctors A and B, both on_call=true.

Thread T1                        Thread T2
---------                        ---------
BEGIN                            BEGIN
COUNT on_call -> 2               COUNT on_call -> 2
          \                      /
           barrier: both have read
          /                      \
UPDATE A=false                   UPDATE B=false
COMMIT                           COMMIT

Final check: COUNT(on_call=true) >= 1
~~~

On PostgreSQL REPEATABLE READ, without a guard or other constraint, both transactions can commit and break the rule. With SERIALIZABLE, the database refuses to let both commit in the write-skew schedule; after retry, the logic recounts and rejects letting the last doctor leave.

With **guard row + READ COMMITTED**, the guard must be locked before COUNT. When testing, place the synchronization point at the guard-lock contention point rather than forcing both to read COUNT before locking, as that would alter the protocol under test.

Recommended scenarios:

1. Two requests concurrently deduct the last unit of an item: exactly one sale succeeds.
2. Two requests concurrently create duplicate order codes: data stays unique.
3. Two requests update status using an old version: one update must detect conflict.
4. Two doctors concurrently request leave: the on-call count invariant is not broken.
5. Two reporting SELECTs interleaved with another transaction's commit: evaluate snapshot consistency.
6. Serialization failure followed by whole-transaction retry: no duplicate external non-DB effects.
7. A background worker following a separate write path: still obeys constraints/guards.
8. Lost response at commit: client and server avoid duplicating work via idempotency when needed.

Do not merely insert random `Thread.sleep` calls and hope to catch races. Use controlled schedules running on a real DBMS when behavior depends on MVCC/locking/SSI. What must be verified is **the post-commit invariant**, not just exception counts in logs.

## 12. Process for Choosing Isolation Levels in a Java Project

**Step 1 — Write down the invariant.** For example: "After every commit, available is non-negative", "No two confirmed bookings overlap", or "Every shift retains at least one on-call doctor."

**Step 2 — Inventory writers and read/write paths.** Include REST APIs, scheduled jobs, consumers, and migrations. Confirm actual SQL emitted by JPA/JDBC, checked predicates, and writable rows.

**Step 3 — Sketch two concurrent transactions.** Determine whether they can both read the initial condition; whether they write the same row, different rows, or INSERT into currently empty ranges.

**Step 4 — Pick the simplest protection that is strong enough.** Try constraints and atomic updates first. For a single versioned entity, consider CAS. For a group with a representative row, consider a guard row. For complex predicates, consider SERIALIZABLE with whole-transaction retry.

**Step 5 — Keep transactions short.** Ensure condition reads and dependent writes share the same transaction. Avoid waiting on HTTP, brokers, or external work. Verify Spring proxies, DataSources, transaction managers, and propagation.

**Step 6 — Measure before finalizing.** Run contention tests near realistic load, monitoring lock waits, serialization failures, attempts, p95/p99, and throughput. A correct solution causing excessive contention may call for redesigning invariant scope or data layout.

~~~mermaid
flowchart TD
    A["Write invariant and all writers"] --> B{"Are constraints or atomic SQL enough?"}
    B -->|Yes| C["UNIQUE / CHECK / conditional UPDATE"]
    B -->|No| D{"Suitable guard row or version exists?"}
    D -->|Yes| E["Lock guard or optimistic CAS"]
    D -->|No| F["SERIALIZABLE + retry transaction"]
    C --> G["Race test + measure cost"]
    E --> G
    F --> G
    G --> H{"Invariant holds and performance acceptable?"}
    H -->|Yes| I["Deploy and monitor"]
    H -->|No| A
~~~

## 13. Common Misconceptions

| Claim | Accurate understanding |
|---|---|
| "REPEATABLE READ never has race conditions." | PostgreSQL REPEATABLE READ can still suffer write skew. |
| "SERIALIZABLE locks all transactions to run sequentially." | The DB can run concurrently and abort an unserializable attempt. |
| "READ COMMITTED is too weak for inventory." | Atomic UPDATE + CHECK suffices for many single-row invariants. |
| "SELECT then INSERT prevents duplicate codes." | Two transactions can both see none yet; a UNIQUE constraint is needed. |
| "FOR UPDATE locks even rows that don't exist yet." | Locking current rows does not automatically lock future predicates across all DBs. |
| "Isolation declared on an inner method always applies." | When joining an existing transaction, the outer transaction's isolation usually governs. |
| "Retrying just the UPDATE after 40001 is enough." | You must retry the entire transaction, including reads and decision logic. |
| "SERIALIZABLE ensures replicas/caches always read latest." | Local isolation does not guarantee consistency of external data sources. |

## 14. Self-Check Exercises

**Exercise A — Inventory.** An SKU has exactly one item left. Two requests both read available=1, both write available=0, and both create confirmed orders. State the broken invariant and a better SQL statement.

*Hint:* Use a single UPDATE decrementing available conditioned on `available >= 1` and check whether a row was updated. Keep `CHECK (available >= 0)`; order creation and stock deduction must sit inside an appropriate transaction boundary.

**Exercise B — On-call schedule.** Two doctors are on call. Two PostgreSQL REPEATABLE READ transactions both count count=2, then update two different rows. Why did the snapshot fail to guarantee correctness?

*Hint:* Write skew: each transaction is valid under its own snapshot yet the aggregate state is invalid. Use a guard row or SERIALIZABLE + retry.

**Exercise C — Booking.** Two requests both see no overlapping booking, then both INSERT. `SELECT FOR UPDATE` returned 0 rows. Can both INSERTs be considered protected?

*Hint:* No. Use an appropriate range constraint (if DB supports), per-room guard row, or serializable with retries, and verify time/boundary conditions.

**Exercise D — Spring.** A method marked SERIALIZABLE joins an outer READ COMMITTED transaction. Is the inner method guaranteed to raise isolation?

*Hint:* No. Check transaction manager, proxy, propagation, and existing-transaction validation if needed.

**Exercise E — Retry.** A SERIALIZABLE transaction hits SQLSTATE 40001. Code catches the error inside the method and re-runs only the UPDATE. How should it be fixed?

*Hint:* The transaction has already failed; let the exception propagate out, start a new transaction, and redo all read/check/write steps. Do not repeat non-idempotent side effects.

## 15. Pre-Deployment Checklist

- [ ] Invariant is clearly defined for post-commit state.
- [ ] All write paths inventoried, including jobs and consumers.
- [ ] T1/T2 schedules documented illustrating dangerous contention cases.
- [ ] Constraints, atomic SQL, and optimistic CAS evaluated before raising isolation.
- [ ] If using a guard, all writers lock the same point before reading to decide.
- [ ] If using REPEATABLE READ, actual DB semantics and write-skew exposure are understood.
- [ ] If using SERIALIZABLE, whole-transaction retries, attempt limits, and metrics are in place.
- [ ] Spring proxies, DataSource, transaction manager, and propagation verified.
- [ ] No external non-DB side effects duplicated on retry.
- [ ] No decisions made on stale replicas/caches when fresh reads are required.
- [ ] Controlled race tests executed; lock waits, p95/p99, and throughput measured.
- [ ] Handling defined for business errors, conflicts, and indeterminate commit outcomes.

**Takeaway:** choosing an isolation level must start from invariants and access patterns. Constraints or atomic writes often suffice for single-row rules; multi-row and predicate rules may require locking a coordination point or SERIALIZABLE with retries. The choice is complete only once concurrent schedules are verified and operational costs are measured on a representative workload.
