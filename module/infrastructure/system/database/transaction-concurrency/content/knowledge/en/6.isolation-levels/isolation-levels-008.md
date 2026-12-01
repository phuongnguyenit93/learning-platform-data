# Mapping Isolation Levels by Anomalies and Invariants to Protect

Choosing an isolation level should not begin with the question "Which level is the strongest?" Instead, it should start from **which business invariants must always hold when multiple transactions execute concurrently**. Only then should you identify which transaction schedules could violate those invariants, which isolation level eliminates those schedules, and whether constraints, atomic update statements, or explicit locks are also needed.

An isolation level describes how the DBMS allows a transaction to observe and interact with concurrent changes. Anomalies such as dirty read, non-repeatable read, phantom read, lost update, and write skew help identify hazards. However, **there is no simple one-to-one mapping from an anomaly to an isolation level**: the same anomaly can be handled differently across DBMSs, and a single business invariant may require multiple mechanisms working together.

This lesson provides a systematic mapping approach: describe invariants, construct counterexample schedules, identify anomalies, select an isolation level, add constraints, and verify using concurrent transactions.

## 1. Starting from Business Invariants

An **invariant** is a condition that must hold true for the data state at all points the system commits as valid. An invariant may span one row, multiple rows, a dataset matching a predicate, or an entire workflow crossing multiple services.

Examples:

| Domain | Invariant to Protect | Scope |
|---|---|---|
| Inventory | Available quantity is non-negative: `available >= 0` | Single product row |
| Funds transfer | Available balance is non-negative; debit and credit are confirmed together | Two or more account rows |
| Seat booking | Each seat has at most one active booking for a trip | Multiple requests targeting the same trip/seat key |
| On-call staffing | At least one person is always on call per shift | Set of staff rows per shift |
| Credit limit | Customer's total debt does not exceed the credit limit | Multiple loans/transactions per customer |
| Order processing | An order transitions only along valid state-machine edges | Single order row, sometimes multiple tables |
| Checkout | The same request intent does not create multiple orders or duplicate charges | Multiple API calls and systems outside the DB |

Invariants must be stated concretely enough to test. "Data must be consistent" is not enough. "No two CONFIRMED bookings share the same trip_id and seat_id" or "total allocated amount does not exceed balance" can be translated into test assertions and sometimes into constraints.

### 1.1. Single-Row Invariants

Some rules depend only on the state of a single row:

```text
inventory.available >= 0
account.balance >= 0
order.total_amount >= 0
```

These conditions can often be protected with `NOT NULL`, `CHECK`, and conditional update statements. The strongest isolation level is not always needed if an atomic statement and constraints already protect the invariant accurately.

### 1.2. Multi-Row or Predicate Invariants

Rules such as "at least one doctor on call", "at most 100 seats", or "total debt below limit" involve a set of rows. Two transactions updating different rows can still violate the shared invariant.

This is where special care is needed:

- Predicate/range: the set of rows matching a query condition can change.
- Write skew: transactions read a shared state and then modify different rows.
- Aggregates: SUM/COUNT results can change between checking and updating.
- Cross-table dependencies: validity of a row depends on data in another table.

An ordinary `CHECK` constraint evaluates only a single row; you cannot assume it protects sums across multiple rows. Evaluate DBMS-specific constraints, schema design, locking protocols, or appropriate `SERIALIZABLE` isolation.

## 2. Anomaly Matrix: What Does Each Isolation Level Protect?

The four traditional SQL levels are usually introduced via three phenomena: dirty read, non-repeatable read, and phantom read.

| Isolation Level in SQL Model | Dirty Read | Non-Repeatable Read | Phantom Read |
|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible |
| `READ COMMITTED` | Prevented | Possible | Possible |
| `REPEATABLE READ` | Prevented | Prevented | Possible in standard model |
| `SERIALIZABLE` | Prevented | Prevented | Prevented |

This is a conceptual matrix based on classic anomalies. It **does not fully capture lost updates, write skew, all serialization anomalies, or real-world implementations**.

### 2.1. Dirty Read

T1 modifies data without committing. T2 reads that value. If T1 rolls back, T2 used a value that was never confirmed.

```text
T1: BEGIN
T1: UPDATE account SET balance = 0
T2:                         SELECT balance -> 0
T1: ROLLBACK
T2:                         continues using the read value
```

If the business logic must never act on uncommitted changes, you need an isolation level that prevents dirty reads. `READ COMMITTED` usually suffices for this specific goal; do not infer that `SERIALIZABLE` is mandatory for it.

### 2.2. Non-Repeatable Read

T1 reads a row twice. Between the two reads, T2 updates that row and commits. T1 observes two different values.

```text
T1: SELECT status -> PENDING
T2: UPDATE status = CONFIRMED; COMMIT
T1: SELECT status -> CONFIRMED
```

If T1's logic requires a stable value throughout the transaction, you need an isolation level or snapshot guaranteeing repeatable reads. If T1 only needs the latest committed state per query, `READ COMMITTED` may fit better.

### 2.3. Phantom Read

T1 queries a set of rows matching a condition. T2 inserts, deletes, or updates a row so it matches the condition, then commits. When T1 re-runs the query, the row count or result set changes.

Example:

```sql
-- T1
SELECT *
FROM bookings
WHERE trip_id = 50
  AND status = 'CONFIRMED';

-- T2
INSERT INTO bookings(id, trip_id, seat_no, status)
VALUES (900, 50, 'A10', 'CONFIRMED');
COMMIT;

-- T1 re-runs the query
SELECT *
FROM bookings
WHERE trip_id = 50
  AND status = 'CONFIRMED';
```

If the business logic needs to protect a predicate, check whether the DBMS uses range/predicate locks or serializable mechanisms to prevent invalid schedules. Locking only already-read rows does not necessarily stop new rows from appearing inside the search range.

## 3. Lost Update and Write Skew Need Separate Comparison

The three anomalies in the SQL matrix are insufficient for designing concurrent write workloads. Two other crucial hazards are lost update and write skew.

### 3.1. Lost Update

Initial value `quantity = 10`. T1 and T2 both read 10, then each subtracts one and writes 9:

```text
T1: READ quantity -> 10
T2: READ quantity -> 10
T1: WRITE quantity = 9
T2: WRITE quantity = 9
T1: COMMIT
T2: COMMIT
```

After two item deductions, the expected value is 8, yet the result is 9. One update was overwritten.

A typically sound protection approach:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity >= 1;
```

The conditional update executes atomically in the DBMS. The application checks the affected row count: `1` means the update succeeded; `0` means insufficient stock or row not found. If multiple attributes must be read before computing, you can use `SELECT ... FOR UPDATE` or a version column for optimistic locking. How a DBMS detects lost updates at each isolation level still needs verification.

### 3.2. Write Skew

Rule: every shift always has at least one doctor. T1 and T2 both read that doctors A and B are on call. T1 turns A off; T2 turns B off. Because the two transactions write different rows, some snapshot isolation systems allow both to commit.

```text
Initially: A.on_call = TRUE; B.on_call = TRUE

T1: reads A, B -> sees 2 doctors on call
T2: reads A, B -> sees 2 doctors on call
T1: UPDATE A.on_call = FALSE
T2: UPDATE B.on_call = FALSE
T1: COMMIT
T2: COMMIT

Result: nobody on call
```

Keeping a stable snapshot does not mean a condition across a set of rows is protected. Possible remedies include:

- Using `SERIALIZABLE` and retrying the entire transaction on serialization failure.
- Locking a shared coordinating row per shift before checking and modifying; all update paths must follow the same protocol.
- Remodeling the rule so an appropriate DBMS constraint can enforce it.

Locking only row A for T1 and row B for T2 does not protect the invariant "at least one person on call".

## 4. Mapping by Invariant Type

The table below is a starting point when choosing mechanisms. The final choice depends on the DBMS, queries, indexes, transaction boundaries, and workload.

| Invariant | Primary Hazard | Typically Suitable Protection | Isolation to Consider |
|---|---|---|---|
| Non-negative quantity for a product | Lost update, concurrent deductions | `UPDATE ... WHERE quantity >= :n` + `CHECK` | `READ COMMITTED` may suffice if statement is atomic; locking/versioning if multi-step logic |
| Each email belongs to one user | Two transactions both check "does not exist" | `UNIQUE(email)` | Constraint is primary protection; handle conflicts |
| Each seat booked at most once | Phantom / concurrent inserts | Unique key on trip-seat-active status or appropriate constraint mechanism | Isolation per DBMS; handle constraint violation on insert/commit |
| At least one doctor on call | Write skew | Shared lock, suitable constraint, or transaction control over row set | `SERIALIZABLE` typically warrants consideration |
| Total allocation within budget limit | Write skew, predicate changes, lost update | Aggregate/ledger row, limit lock, or serializable control | `SERIALIZABLE` or explicit coordination mechanism |
| Report requiring a consistent snapshot | Non-repeatable read, phantoms between queries | One read-only transaction using a shared snapshot | Transaction snapshot / `REPEATABLE READ` depending on DBMS |
| Transfer between two accounts | Partial update, same-row conflict | Same transaction, locks/conditional updates, constraints | Level suited to operation; `SERIALIZABLE` when wide dependencies exist |
| Valid order state transitions | Lost update, transition race | Conditional update on state or version | `READ COMMITTED` with conditional update may suffice |
| Retried request does not create two orders | Duplicate request | Idempotency key + UNIQUE | Not solved by isolation alone; requires API and DB design |

### 4.1. Why Is a Constraint Often Stronger Than a Checking SELECT?

Suppose we create users with unique emails. The following pattern is prone to races:

```sql
SELECT COUNT(*)
FROM users
WHERE email = 'a@example.test';

-- If COUNT = 0 then INSERT.
```

Two transactions can both receive 0 and both insert. A constraint:

```sql
ALTER TABLE users
ADD CONSTRAINT uq_users_email UNIQUE (email);
```

delegates the uniqueness rule to the DBMS, where concurrent writes are coordinated. The application can still query beforehand to display user-friendly messages, but must handle unique violation errors on insert/commit.

You do not need `SERIALIZABLE` solely to protect a unique value if a unique constraint already expresses the invariant accurately.

### 4.2. Why Can an Atomic UPDATE Be Enough?

The statement:

```sql
UPDATE accounts
SET balance = balance - :amount
WHERE id = :account_id
  AND balance >= :amount;
```

lets the DBMS perform the condition check and modification as one update operation. When multiple transactions target the same row, the DBMS coordinates write conflicts per its semantics. The application checks affected rows and returns the corresponding business outcome.

If the business rule also depends on the sum across multiple accounts, a shared limit, or state in an external service, this single statement is insufficient. You must expand the invariant and protection scope.

## 5. Mapping Against the Four SQL Levels

### 5.1. READ UNCOMMITTED: Accepting the Possibility of Reading Unconfirmed Data

May be considered for certain temporary analytical tasks or non-sensitive data **if** the DBMS actually implements dirty reads and the application tolerates undefined results after rollbacks. In many DBMSs, this level maps to a stronger level or has distinct behavior.

Inappropriate when decisions affect balances, inventory, payments, bookings, or business states where uncommitted data could trigger wrong actions.

### 5.2. READ COMMITTED: A Balance for Many Standard Operations

READ COMMITTED prevents reading uncommitted data, though each query can see a different snapshot. It is usually suitable when:

- Each statement needs confirmed data as of statement time.
- Multiple queries within the transaction do not need to share a single snapshot.
- Write invariants are protected via conditional updates, constraints, explicit locks, or clear protocols.

It does not automatically prevent non-repeatable reads, phantoms, write skew, or all lost updates.

### 5.3. REPEATABLE READ / Snapshot: Multiple Queries Needing the Same View

Useful when a transaction reads the same row multiple times or builds a multi-query report from the same snapshot. However:

- Phantoms are handled differently across DBMSs.
- Snapshot isolation can permit write skew.
- Snapshots can become stale when transactions run long.
- Writes on already-modified data may wait or fail depending on the DBMS.

Do not pick REPEATABLE READ merely because its name sounds "safer" without analyzing multi-row constraints.

### 5.4. SERIALIZABLE: When Invariants Depend on Multi-Transaction Schedules

This level should be considered when a transaction reads a dataset, makes a decision, and updates data, and every dangerous schedule must be equivalent to some serial order. Typical examples include "at least one person on call", total budget limits, or multi-row aggregate conditions.

Costs can include lock waits, deadlocks, serialization failures, or retries. Implement bounded full-transaction retry logic; do not retry infinitely and do not repeat external side effects like payments or emails without idempotency/outbox.

## 6. Same Isolation Name, Different Behavior Across DBMSs

The anomaly matrix is a theoretical baseline; DBMSs may offer stronger guarantees than the minimum or use different mechanisms.

| DBMS / Common Mode | Key Characteristics to Note |
|---|---|
| **PostgreSQL** | `READ UNCOMMITTED` behaves like `READ COMMITTED`. `READ COMMITTED` uses per-statement snapshots; `REPEATABLE READ` uses a stable snapshot and prevents phantoms in ordinary queries but can still allow write skew; `SERIALIZABLE` uses Serializable Snapshot Isolation to detect dangerous dependencies and may report serialization failures. |
| **MySQL InnoDB** | Default is typically `REPEATABLE READ` (verify configuration). Consistent reads use MVCC; locking reads and range accesses can use record/gap/next-key locks. Exact behavior depends on the SQL query, indexes, engine, and isolation level. |
| **SQL Server** | `READ COMMITTED` can use locking or row versioning when `READ_COMMITTED_SNAPSHOT` is enabled. `SNAPSHOT` is a separate option; `SERIALIZABLE` uses appropriate key-range locks. Distinguish session/database options. |
| **Oracle Database** | `READ COMMITTED` is the common default with statement-level read consistency; `SERIALIZABLE` uses transaction snapshots and can raise errors when data is modified concurrently under Oracle's rules. |
| **SQLite** | Locking/journaling models or WAL and transaction modes strongly affect concurrency; do not infer directly from PostgreSQL/InnoDB behavior. |

Do not just compare names. In operations, check DBMS version, configuration, engine, autocommit, the actual isolation active on the connection, and whether queries are consistent reads or locking reads.

### 6.1. PostgreSQL Example of READ COMMITTED and REPEATABLE READ

Suppose T1 and T2 use two connections. Initial balance is `100`.

T1 at READ COMMITTED:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance FROM accounts WHERE id = 1;
-- 100
```

T2:

```sql
BEGIN;
UPDATE accounts SET balance = 80 WHERE id = 1;
COMMIT;
```

T1 reads again:

```sql
SELECT balance FROM accounts WHERE id = 1;
-- Can see 80 in PostgreSQL READ COMMITTED.
COMMIT;
```

If T1's transaction is changed to `REPEATABLE READ` and the snapshot was established on the first read, T1 continues seeing `100` for consistent reads in the transaction. That illustrates the snapshot difference—not a guarantee that T1 can successfully write to any data already modified by T2.

## 7. Choosing Mechanisms with a Decision Tree

You can follow this reasoning flow after stating the invariant:

```text
Start: What invariant needs protection?
       |
       v
Scoped to a single row?
       |
       +-- Yes --> Can it be expressed with CHECK/UNIQUE?
       |             |
       |             +-- Yes --> Use constraints.
       |             |
       |             +-- No  --> Conditional UPDATE,
       |                         row lock, or version check.
       |
       +-- No  --> Depends on multiple rows/predicate?
                     |
                     v
           Can it be modeled with constraints,
           a coordinating row, or a shared lock?
                     |
              +------+------+
              |             |
             Yes            No
              |             |
        Use constraints/    Consider SERIALIZABLE
        coordination mech.  and handle retries
              |             |
              +------+------+
                     |
                     v
        Does the transaction need a stable snapshot
        across multiple reads/reports?
                     |
                     v
        Choose snapshot/isolation per DBMS,
        verify whether replicas/caches are in scope
                     |
                     v
        Test with two or more transactions
        and measure lock wait / abort / latency
```

This is not an automatic isolation-picking algorithm. It is a sequence of questions to avoid using isolation levels instead of constraints, or using single-row constraints to solve aggregate rules.

## 8. Synthesis Example: Seat Booking and Capacity Control

A trip has 100 seats. The system must protect:

1. One seat cannot be confirmed for two bookings.
2. Total confirmed seats cannot exceed 100.
3. Retrying the same checkout request does not create two bookings.
4. Booking status must follow valid transitions.

### 8.1. Seat-Locking Rule

If each seat has its own inventory row:

```sql
CREATE TABLE trip_seats (
    trip_id BIGINT NOT NULL,
    seat_no VARCHAR(10) NOT NULL,
    status VARCHAR(20) NOT NULL,
    booking_id BIGINT,
    PRIMARY KEY (trip_id, seat_no)
);
```

Conditional update:

```sql
UPDATE trip_seats
SET status = 'CONFIRMED',
    booking_id = :booking_id
WHERE trip_id = :trip_id
  AND seat_no = :seat_no
  AND status = 'AVAILABLE';
```

Only one transaction is considered successful when affected row count is 1. If the row was already held or confirmed, row count is 0; the application returns a seat conflict outcome.

### 8.2. Total Capacity Rule

If the system uses a counter row:

```sql
UPDATE trips
SET confirmed_count = confirmed_count + 1
WHERE trip_id = :trip_id
  AND confirmed_count < capacity;
```

The trip row becomes the coordinating resource; transactions incrementing the counter contend on that same row. Both the counter update and booking creation belong in the same transaction so that if booking insertion fails, the counter also rolls back. Adding `CHECK (confirmed_count <= capacity)` further protects row state.

Counting `COUNT(*)` over all bookings and then inserting a new row without proper locking/coordination lets multiple transactions simultaneously see the last remaining seat. That is the kind of predicate/aggregate problem that READ COMMITTED alone does not solve.

### 8.3. Request Idempotency

Unique key for requests:

```sql
CREATE TABLE booking_requests (
    request_key VARCHAR(100) PRIMARY KEY,
    booking_id BIGINT,
    status VARCHAR(20) NOT NULL
);
```

The same request key must return the prior result or appropriate processing status without incrementing the counter or reserving seats again. This guards against duplicate requests, not a direct effect of isolation levels.

### 8.4. Defining Transaction Boundaries

```text
BEGIN

1. Record/check idempotency key.
2. Claim trip_seats row via conditional UPDATE.
3. Increment trips.confirmed_count if still below capacity.
4. Create booking.
5. Write outbox event if notifications are needed.

COMMIT

Outside the transaction:
6. Publisher sends event; consumer handles duplicates safely.
```

If steps 2, 3, or 4 fail, roll back the entire DB part. On serialization/deadlock errors, retry the entire transaction; if the seat is already taken, that is a business outcome—do not retry blindly. If message publishing fails, the outbox retains the work for another worker to retry.

## 9. How to Design Anomaly-Based Tests

A good test must specify **initial state, coordinated schedule, expected result, and exact DBMS**.

| Test | Schedule to Construct | What to Observe |
|---|---|---|
| Dirty read | A updates uncommitted; B reads | Does B see the uncommitted value? |
| Non-repeatable read | A reads; B updates+commits; A reads again | Does A see a different value? |
| Phantom | A queries predicate; B inserts matching predicate+commits; A re-queries | Does the result set change or stay protected? |
| Lost update | A and B both read a value; both write values computed from it | Is a change overwritten, blocked, or one transaction aborted? |
| Write skew | A and B read the same multi-row condition; each writes a different row | Can both commit and break the invariant? |
| Capacity race | Multiple sessions race for the last seat | Is capacity exceeded or two bookings created for the same seat? |

### 9.1. Using Multiple Real Sessions

Open at least two independent connections. Coordinate using deliberate pause points:

1. A starts and reads data.
2. Keep A uncommitted.
3. B starts and runs the conflicting statement.
4. Observe whether B waits, succeeds, or errors.
5. Have A commit/rollback.
6. Observe the final result from a new connection.

Do not run statements sequentially in a single session and claim concurrency was tested.

### 9.2. Treating Errors as Expected Isolation Outcomes

At serializable level, an aborted transaction can be a valid contract outcome. Tests must not treat "all commit" as the only success criterion. Define:

- Which transactions are expected to succeed.
- Which transactions may receive serialization failures/deadlocks.
- After retries, which invariants the final result must preserve.
- Whether retries duplicate external side effects.
- Maximum retry attempts and behavior when retries are exhausted.

### 9.3. Checking Both Final State and Event History

A valid final counter value does not prove all schedules are right. For example, inventory ends at 0 yet two orders sold the same last item. Tests should cross-check order counts, seats, ledgers, request keys, and events—not just one counter column.

## 10. Mistakes When Choosing Isolation Levels

| Wrong Choice | Problem | Adjustment |
|---|---|---|
| Picking SERIALIZABLE for everything without measuring | May cause unnecessary waits or retry rates | Start from invariants, constraints, and real conflict schedules |
| Using READ COMMITTED because it is the default | May allow non-repeatable/phantom/write skew hazards that must be stopped | Write tests for anomalies relevant to the domain |
| Using REPEATABLE READ to handle all write skew | A stable snapshot is not necessarily serializable | Protect multi-row rules with SERIALIZABLE or coordination mechanisms |
| Using only SELECT existence check then INSERT | Race between check and insert | Unique constraint and violation handling |
| Locking only rows currently read | Does not necessarily guard predicates or rows to be inserted | Range/predicate locks or a coordinating resource |
| Checking only primary isolation | Replicas/caches may return stale data | Specify consistency per endpoint |
| Retrying one statement instead of the whole transaction | Decisions made from the stale snapshot remain | Roll back and re-run entire logic on serialization errors |
| Treating conflict errors as abnormal system bugs | Conflicts are expected in concurrency control | Classify business conflicts, retryable conflicts, and operational errors |

## 11. Checklist for Expressing Isolation Decisions in Design

A technical design doc or code review should clearly answer:

1. **Invariant:** what condition must hold, at row, predicate, or multi-service scope?
2. **Concurrent actors:** which APIs, jobs, consumers, or users can modify the data concurrently?
3. **Anomalies to eliminate:** which dirty reads, non-repeatable reads, phantoms, lost updates, write skew, or serialization anomalies could break the invariant?
4. **Primary mechanism:** constraints, conditional updates, unique keys, pessimistic locks, optimistic versions, snapshots, or serializable?
5. **Actual isolation:** which DBMS/version, and what isolation is actually applied to connections and transactions?
6. **Read scope:** do primary, replicas, caches, and stale-read endpoints share the same guarantee?
7. **Error behavior:** how are blocks, timeouts, deadlocks, serialization failures, and business conflicts classified?
8. **Retry:** can the entire transaction re-run safely, with idempotency for side effects?
9. **Testing:** which concurrent schedule proves the invariant holds? Do tests inspect multiple related tables/effects?
10. **Operations:** how are lock waits, deadlocks, serialization failure rates, transaction durations, and retry counts monitored?

If you cannot yet answer the anomaly questions, do not conclude the isolation level is sufficient.

## 12. Key Takeaways

**Choose isolation by invariant first, by anomaly second, and by DBMS semantics last.** Dirty reads are generally eliminated by READ COMMITTED and above; needs for repeatable reads or stable snapshots point toward REPEATABLE READ/Snapshot as appropriate; multi-row conditions risking write skew or predicate races may require SERIALIZABLE, shared locks, or well-designed constraints. Single-row rules are often protected effectively with CHECK, UNIQUE, and conditional updates.

No universal anomaly matrix replaces business analysis. Construct counterexample schedules for each invariant, pick a mechanism strong enough within real transaction boundaries, and verify with multiple connections on the exact DBMS and configuration you will run.
