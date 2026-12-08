# Concurrent Updates, Isolation Levels, and Data Conflicts

Two learners try to claim the last seat in a class at the same time. Two staff members simultaneously approve a refund. A grading service updates scores while a reporting service aggregates results. When these operations happen concurrently, how do we ensure **capacity is never exceeded**, **funds are never debited twice**, **updates are never lost**, and **inconsistent states are never observed**?

The challenge lies deeper than SQL syntax. A database must handle overlapping transactions competing for the same records or the same **business invariants**. A single transaction succeeding in isolation does not prove a **concurrent collection of transactions** yields a valid state. Good design requires understanding **execution schedules, isolation levels, locking mechanisms, version control, and conflict-handling policies**.

This lesson belongs to the **Persistent Data** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, where learners build computer science foundations from computational thinking, information representation, logic, algorithms, data structures, and complexity, connecting them to how programs interact with operating systems, networks, databases, and practical problems. Examples primarily use **SQL**, **PostgreSQL** where specific engine behavior matters, and **Python 3 / SQLite** for local simulation. **Isolation levels and locking mechanics differ across DBMSs, versions, and configuration modes**; check the stated conditions before porting any example to another platform.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why concurrent updates cause conflicts even when each request's logic is simple.
2. Distinguish **transactions**, individual SQL statements, committed states, and uncommitted intermediate states.
3. Represent execution **schedules**, **read/write** operations, dependencies, and **serial/serializable** concepts.
4. Analyze **lost update, dirty read, non-repeatable read, phantom read, read skew, and write skew** using two-transaction schedules.
5. State the assumptions, differences, and limitations of **READ UNCOMMITTED, READ COMMITTED, REPEATABLE READ, and SERIALIZABLE**.
6. Understand **snapshot isolation (SI)** and **MVCC**, without equating SI to serializability.
7. Apply **row locks, SELECT FOR UPDATE, optimistic locking, version columns, and conditional updates** appropriately.
8. Protect **cross-row invariants** with suitable constraints or transaction isolation.
9. Explain **deadlocks, lock waits, and serialization failures**, retrying whole transactions within bounded limits.
10. Distinguish **DB conflicts** from **client-side timeout retries**, and design idempotency.
11. Write Python/SQL examples performing conditional updates rather than race-prone separated checks.
12. Test controlled interleavings and establish diagnostic workflows for correctness and performance.

## 2. Opening Example: Only One Seat Left in a Class

Suppose we have a table:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    enrolled INTEGER NOT NULL DEFAULT 0,
    CHECK (enrolled >= 0 AND enrolled <= capacity)
);
```

For `course_id = 42` with `capacity = 30` and `enrolled = 29`, requests A and B both read that one seat remains.

### 2.1. Unsafe Handling

```text
Time            A                                  B
   t1       SELECT enrolled -> 29
   t2                                          SELECT enrolled -> 29
   t3       Compute new enrolled = 30
   t4                                          Compute new enrolled = 30
   t5       UPDATE enrolled = 30
   t6                                          UPDATE enrolled = 30
   t7       Return "enrolled successfully"     Return "enrolled successfully"
```

The counter ends at 30, yet **two users were promised seats**. If inserting an `enrollments` row occurs separately from the capacity guard, the class table and enrollment table contradict each other.

This shows why you **must not inspect only a single final column value**. State the real invariant: **confirmed accepted enrollments** must not exceed capacity, and every success response must correspond to a verifiable enrollment record.

### 2.2. A Conditional Update Statement

In PostgreSQL, if `enrolled` is a counter maintained transactionally:

```sql
UPDATE courses
SET enrolled = enrolled + 1
WHERE course_id = 42
  AND enrolled < capacity
RETURNING enrolled;
```

Condition checking and incrementing occur inside **one `UPDATE` statement**. When two concurrent transactions touch the same row, PostgreSQL's row locking and `READ COMMITTED` predicate re-evaluation allow only one transaction to advance from 29 to 30; the other finds no matching row satisfying the predicate when its turn arrives.

**Important:** verify the **returned row count**: zero rows means full or missing course. If the workflow must also **`INSERT` an enrollment row**, both operations and duplicate-enrollment guards must sit in the **same transaction**. A standalone `UPDATE` protects only the counter column itself.

### 2.3. State Invariants Before Picking Techniques

Write the correctness condition first:

\[
0 \le \text{enrolled}(c) \le \text{capacity}(c)
\]

and, when tracking an `enrollments` table:

\[
\text{enrolled}(c) = \#\{\text{valid enrollments for course } c\}.
\]

Techniques like **row locks, version checks, unique constraints, or `SERIALIZABLE`** exist to uphold those invariants; they cannot replace business specifications.

## 3. A Transaction Is a Logical Unit of Work

A **transaction** groups multiple DB operations into a unit governed by DBMS guarantees. A typical lifecycle:

```sql
BEGIN;
-- SELECT, UPDATE, INSERT, DELETE statements...
COMMIT;
```

Or upon detecting an error:

```sql
BEGIN;
-- Operations
ROLLBACK;
```

### 3.1. Autocommit vs. Multi-Statement Transactions

In many DB clients/drivers, **autocommit** mode commits each SQL statement independently per driver rules. Then:

```text
SELECT balance;
-- another transaction can update here
UPDATE balance using read value;
```

does not automatically share one transaction. **Even wrapping both in `BEGIN...COMMIT` is not always enough**, since isolation level and statement design govern lost updates and write skew.

### 3.2. ACID

| Property | General Meaning | What Is Not Automatically Guaranteed? |
| --- | --- | --- |
| **Atomicity** | Transaction changes apply as a unit or not at all per contract | Cannot make external side effects outside the DB roll back |
| **Consistency** | A valid transaction transitions from one invariant-preserving state to another | DB cannot know business rules left unspecified/unenforced |
| **Isolation** | Bounds how concurrent transactions observe and affect each other | Does not mean every isolation level is serializable |
| **Durability** | Committed data persists per storage/DB guarantees | Does not promise survival across every disaster or loss of all copies |

**Isolation (I)** is the focus here: intermediate states, snapshots, and multi-transaction conflicts require clear rules.

### 3.3. Transactions Do Not Enforce Unwritten Business Rules

A transaction inserting an `enrollments` row can commit cleanly yet **still be wrong** if capacity is exceeded or a learner enrolls twice. You need **constraints and proper logic** under all permitted concurrent schedules.

## 4. Execution Schedule Model

Represent transactions `T1` and `T2` with operations:

- `R1(x)`: transaction 1 reads `x`.
- `W1(x)`: transaction 1 writes `x`.
- `C1`: transaction 1 commits.
- `A1`: transaction 1 aborts/rolls back.

A **serial schedule** finishes one transaction completely before starting another:

```text
R1(x) W1(x) C1   R2(x) W2(x) C2
```

An **interleaved schedule** lets operations alternate:

```text
R1(x) R2(x) W1(x) C1 W2(x) C2
```

### 4.1. Why Do DBs Allow Interleaving?

One transaction may wait on disk or network while another can execute. Interleaving improves **concurrency, throughput, and resource utilization**, requiring controls to protect outcomes.

### 4.2. When Do Two Operations Conflict?

In the read/write conflict model on the same data item:

1. They belong to two different transactions.
2. They access the same data item.
3. At least **one operation is a write**.

| Operation Pair | Conflicting in Read/Write Model? |
| --- | --- |
| `R1(x)`, `R2(x)` | No |
| `R1(x)`, `W2(x)` | Yes |
| `W1(x)`, `R2(x)` | Yes |
| `W1(x)`, `W2(x)` | Yes |
| `R1(x)`, `W2(y)` when `x != y` | Not on separate items in the basic model |

**Predicate-based conditions** (e.g., "all doctors currently on call for the shift") can still conflict logically even when two transactions write two **different rows**. That is the key to understanding phantoms and write skew.

### 4.3. Serializable Does Not Mean "Non-Interleaved"

A **serializable** schedule may freely interleave operations as long as observed outcomes match some **valid serial execution order** under the chosen criterion. The DB does not have to run transactions strictly one after another physically.

## 5. Conflict Serializability and Precedence Graphs

**Conflict serializability** is a theoretical criterion: if a schedule can be transformed into a serial schedule by swapping adjacent non-conflicting operations, it is conflict-serializable.

Construct a **precedence graph**:

1. Each node is a transaction.
2. Add edge `Ti -> Tj` if an operation of `Ti` precedes and conflicts with an operation of `Tj` on the same item.
3. If the graph has **no cycles**, the schedule is conflict-serializable in the model.

### 5.1. Acyclic Example

```text
R1(x) W1(x) R2(x) W2(x)
```

Conflicts enforce `T1 -> T2` with no reverse edge; the schedule is conflict-equivalent to running `T1` before `T2`.

### 5.2. Cyclic Example

```text
R1(x) R2(y) W1(y) W2(x)
```

`R1(x)` before `W2(x)` gives `T1 -> T2`; `R2(y)` before `W1(y)` gives `T2 -> T1`. The graph contains a cycle:

```mermaid
flowchart LR
    T1["Transaction T1"] -->|Read x before write x| T2["Transaction T2"]
    T2 -->|Read y before write y| T1
```

Hence the schedule is not **conflict-serializable**. In MVCC DBs, **read-write anti-dependencies** are also crucial when analyzing snapshot anomalies.

### 5.3. Note on Theory vs. Real DBs

Conflict graphs here are a **textbook model over concrete item operations**. Real DBMSs add multi-granularity locks, snapshots, phantoms, predicates, commits/aborts, and optimizations; never deduce a real DB's serializability simply by eyeballing a few SQL lines in a log.

## 6. Lost Update: Two Updates Overwriting Each Other

Suppose `counter = 10`:

```text
T1                             T2
R1(counter) -> 10
                               R2(counter) -> 10
W1(counter = 11)
COMMIT
                               W2(counter = 11)
                               COMMIT
```

Each transaction intended to increment by 1, yet the final result is 11 instead of 12. **One increment was lost**.

### 6.1. Hazardous Read–Modify–Write Pattern

```sql
-- Pseudocode split across application steps:
SELECT count FROM metrics WHERE id = 1;
-- Application computes new_count = old_count + 1.
UPDATE metrics SET count = :new_count WHERE id = 1;
```

If two requests read the old value concurrently, both write the same computed value. **`BEGIN...COMMIT` alone is insufficient** across all isolation levels.

### 6.2. Use Relative Updates in SQL

```sql
UPDATE metrics
SET count = count + 1
WHERE id = 1;
```

In PostgreSQL, when transactions update the same row, row-level write conflicts and predicate/value re-evaluation prevent two increments from blindly overwriting each other with stale app-computed values. **Exact semantics depend on DBMS/isolation**, yet relative updates in a single statement generally beat stale read–modify–write patterns.

### 6.3. Lost Update vs. Intentional "Last Writer Wins"

If business rules intentionally specify "save the latest description draft and accept **last writer wins**," overwriting can be a deliberate policy. When every update carries an independent delta that must be preserved, last writer wins is **data loss**. Clarify update semantics before labeling something a "conflict."

## 7. Dirty Read: Reading Uncommitted Data

Suppose `x` starts at 100.

```text
T1                             T2
BEGIN
UPDATE x = 0   (uncommitted)
                               SELECT x -> 0
ROLLBACK
                               Uses x=0 for a decision
```

`T2` used `T1`'s **uncommitted** value. After `T1` rolls back, 0 never belonged to any safe committed history. This is a **dirty read**.

### 7.1. Harm

Dashboards report false values, notifications trigger erroneously, or jobs act on transient state—especially dangerous if `T2` produces external side effects (emails, payments) that cannot roll back alongside `T1`.

### 7.2. Why Do Many DBs Disallow Dirty Reads?

Modern relational DBs commonly default to **READ COMMITTED** or stronger, preventing dirty reads by default. While **READ UNCOMMITTED** exists in the SQL standard and some engines behave distinctly, never claim every DB exhibits dirty reads merely because that level name is selected.

## 8. Non-Repeatable Read: Same Row, Two Different Reads

Transaction `T1` reads the same row twice:

```text
T1                             T2
BEGIN
SELECT price -> 100
                               BEGIN
                               UPDATE price=120
                               COMMIT
SELECT price -> 120
COMMIT
```

`T1`'s two queries observe different **committed** versions. This is a **non-repeatable read** in standard terminology.

### 8.1. Dirty Read vs. Non-Repeatable Read

- **Dirty read:** observes `T2`'s **uncommitted** data.
- **Non-repeatable read:** observes **committed** changes between two reads of the same item.

They are distinct phenomena.

### 8.2. Sometimes This Is Desired Behavior

In near-real-time inventory counters, `READ COMMITTED` letting each statement read the newest committed value may be desirable. In multi-query reports needing a **consistent snapshot**, shifting values between reads cause discrepancies. Match isolation level to the **data contract**.

## 9. Phantom Read: Set of Matching Rows Changes

A transaction queries:

```sql
SELECT COUNT(*) FROM enrollments
WHERE course_id = 42 AND status = 'active';
```

Suppose `T1` sees 29 rows, `T2` inserts a new active enrollment for course 42 and commits, and `T1` re-runs the predicate and sees 30 rows. The new row is a **phantom** relative to the earlier scan.

```text
T1                              T2
COUNT(active in course 42)=29
                                INSERT active enrollment
                                COMMIT
COUNT(active in course 42)=30
```

### 9.1. Difference from Non-Repeatable Read

Non-repeatable read typically describes an **already-read row changing value**; phantom describes the **set of rows matching a predicate changing** via inserts, deletes, or attribute edits moving rows into or out of the predicate.

### 9.2. Locking Existing Rows May Not Suffice

Calling `SELECT ... FOR UPDATE` on **currently existing** `enrollments` rows may not lock **future key ranges** against `T2` inserting new matching rows, depending on DBMS and isolation. Design phantom protection via predicate/range locking, serializable isolation, locking a stable parent row, constraints, or suitable conditional updates.

## 10. Read Skew: Observing an Inconsistent Snapshot

Suppose total funds across two wallets equal 100:

\[
A + B = 100.
\]

`T1` transfers 10 from `A` to `B` in one transaction, while `T2` reads `A` and then `B` in two statements under `READ COMMITTED`:

```text
Initial A=50, B=50.

T2: reads A -> 50
T1: updates A=40, B=60; COMMIT
T2: reads B -> 60

T2 concludes A+B=110.
```

**The database may never have held any committed state summing to 110**. `T2` stitched together observations from **two different points in time**.

### 10.1. Reducing the Risk

A **transaction-wide consistent snapshot** ensures reads observe a single committed view per DB semantics. Still, never assume every DB's `REPEATABLE READ` uses identical snapshot mechanics, and **consistent snapshots still permit write skew** on updates.

### 10.2. Single SQL Queries vs. Multi-Query Reports

In DBs using per-statement snapshots at `READ COMMITTED`, a single aggregate query sees one consistent statement snapshot. A report running **multiple separate queries** and joining results in app code can observe mixed timestamps. Use a transaction snapshot / reporting isolation level or combine calculations appropriately.

## 11. Write Skew: Updating Different Rows While Breaking an Invariant

This anomaly is critical because **two transactions do not overwrite the same row**, defeating simple row-level write-conflict checks.

Suppose a shift requires at least one doctor on call, and both Dr. A and Dr. B start on call:

```text
T1 (Dr. A asks off)              T2 (Dr. B asks off)
BEGIN                           BEGIN
SELECT COUNT(on_call)=2
                                SELECT COUNT(on_call)=2
UPDATE doctors
  SET on_call=false
  WHERE doctor='A'
                                UPDATE doctors
                                  SET on_call=false
                                  WHERE doctor='B'
COMMIT                          COMMIT

Result: zero doctors on call.
```

Each transaction **reads shared state** and updates a **distinct row**; each believes the other doctor stays on call. This is **write skew**.

### 11.1. Why Can Snapshot Isolation Permit It?

**Snapshot isolation** lets concurrent transactions read separate snapshots and prevents same-row concurrent commits (*first-committer / first-updater wins* depending on implementation), yet when `T1` and `T2` **modify disjoint rows**, both commit even though the "at least one on call" rule breaks.

Therefore:

**Never assume "using snapshots/MVCC" guarantees "all invariants behave as if run serially."**

### 11.2. Two Design-Level Fixes

1. Use **`SERIALIZABLE`** properly and **retry aborted transactions** upon serialization failure.
2. Funnel logical conflicts onto a **shared update/lock point** or enforceable constraint: e.g., lock a shared shift-guard row before updating doctor statuses inside the same transaction.

Using `SELECT FOR UPDATE` on chosen rows only works if every write path follows the **exact same locking convention**.

### 11.3. "Each Row Valid" Does Not Prove "Whole Set Valid"

`CHECK (on_call IN (true, false))` cannot block an **all-false** state because it validates only individual rows. Set-wide invariants require transactions, schema redesign, or cross-row guards.

## 12. Dirty Writes, Cascading Aborts, and Write–Write Conflicts

Beyond read anomalies, a weak system could let one transaction overwrite another transaction's **uncommitted** write (*dirty write*).

```text
Initially x=10.
T1: W1(x=20)   (uncommitted)
T2: W2(x=30)   (before T1 finishes)
T1: ROLLBACK
T2: COMMIT
```

Without protection, rolling back `T1` leaves recovery and final state ambiguous. Standard transactional DBs use write locks or version checks to prohibit uncommitted overwrites under their contracts.

### 12.1. Cascading Aborts

If `T2` reads `T1`'s **uncommitted** data and proceeds, and then `T1` rolls back, `T2` would also have to abort to avoid acting on invalid state (*cascading abort*).

Isolation levels forbidding dirty reads eliminate this class of cascading aborts, though application transactions can still fail for other reasons.

### 12.2. Write–Write Conflicts Need Not Be Lost Updates to Matter

When two transactions edit the same row, the DB can **wait on a lock**, **report a conflict**, or **abort one transaction**. That technical mechanism maintains isolation; the application must still decide **which write is valid** under business rules.

## 13. The Four SQL Isolation Levels and What They Promise

Familiar level names:

1. `READ UNCOMMITTED`
2. `READ COMMITTED`
3. `REPEATABLE READ`
4. `SERIALIZABLE`

### 13.1. Traditional SQL Phenomenon Matrix

| Traditional SQL Taxonomy Level | Dirty Read | Non-Repeatable Read | Phantom Read |
| --- | --- | --- | --- |
| **READ UNCOMMITTED** | Possible | Possible | Possible |
| **READ COMMITTED** | No | Possible | Possible |
| **REPEATABLE READ** | No | No | Possible under classical SQL taxonomy |
| **SERIALIZABLE** | No | No | No |

**This matrix is a phenomenon taxonomy**, not a universal specification for every DBMS. Many engines are stronger than the minimum label requires; e.g., PostgreSQL **`REPEATABLE READ`** uses snapshots that prevent simple read phantoms in plain repeated queries, yet **write skew remains possible**. Crucial anomalies like write skew and lost updates are **not fully captured** by these three columns alone.

### 13.2. Common SQL Syntax

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
-- Transaction queries.
COMMIT;
```

Exact syntax and valid timing differ across DBMSs and drivers; in PostgreSQL, set isolation **before executing queries requiring protection**. Many frameworks configure isolation via connection/transaction APIs rather than raw SQL strings.

### 13.3. Higher Isolation Is Not Always Simply "Better"

Stronger isolation can:

- Prevent hazardous interleavings.
- Increase **lock waits, aborts/retries, or version tracking overhead**.
- Lower throughput under high-contention workloads.

At the same time, weaker isolation is **not automatically faster** in every case; MVCC mechanics, indexes, queries, and access patterns decide. Measure **both correctness** and **latency, abort rates, and cost**.

## 14. `READ UNCOMMITTED`: The Name Does Not Guarantee Dirty Reads Everywhere

In the classical taxonomy, `READ UNCOMMITTED` lets transactions read other transactions' **uncommitted** edits, creating dirty reads and invalid inferences.

### 14.1. PostgreSQL

PostgreSQL accepts `READ UNCOMMITTED` syntactically yet **executes it identically to `READ COMMITTED`**. Never use PostgreSQL to demonstrate dirty reads merely by setting this level.

### 14.2. SQLite

SQLite normally isolates connections; `PRAGMA read_uncommitted` **does not enable dirty reads across arbitrary setups**. Cache sharing and behavior depend on **shared-cache mode**, connection settings, and locking; do not equate it with `READ UNCOMMITTED` in other DBs.

### 14.3. When to Be Cautious

Financial reports, grades, and submission statuses should never drive decisions from changes **subject to rollback**. If near-real-time monitoring is needed, design explicit data models and bounded staleness rather than trading away correctness for "early reads."

## 15. `READ COMMITTED`: Per-Statement Snapshots, Not Transaction-Wide

**`READ COMMITTED`** typically guarantees queries never see uncommitted changes. In PostgreSQL, plain queries obtain a **snapshot as of statement start** (with specific rules for writes and locking operations).

```text
T1: BEGIN (READ COMMITTED)
T1: SELECT A -> version V1
T2: UPDATE A; COMMIT
T1: SELECT A -> version V2
T1: COMMIT
```

`T1` can observe `V1` and then `V2`; both were committed at their respective statement times.

### 15.1. Why Does It Suit Many APIs?

Short requests running single conditional updates or single-statement reads often want the **newest committed value** per statement. `READ COMMITTED` is usually a sensible concurrency default whenever **invariants are guarded by atomic statements, constraints, or locks**.

### 15.2. Unsuitable for Multi-Query Reports Needing One Snapshot

A report executing:

```sql
SELECT SUM(amount) FROM ledger WHERE account_id = 1;
SELECT COUNT(*) FROM ledger WHERE account_id = 1;
```

can combine totals and counts from two different committed moments if another transaction commits between statements. Use a **consistent transaction snapshot** or compute both aggregates in one query.

### 15.3. Using `UPDATE` to Avoid Check-Then-Act

In PostgreSQL, `UPDATE ... SET quantity = quantity - :n WHERE quantity >= :n` combines **condition checking and updating** in one statement, with lock/re-evaluation rules under concurrent writers. No need to pull inventory out to app code and act on a stale snapshot.

## 16. `REPEATABLE READ`: Do Not Confuse the Name with Every Anomaly

By name, `REPEATABLE READ` avoids seeing row values change when reading the same row twice inside one transaction. **Actual semantics vary**, however, across DBMSs and read modes.

### 16.1. PostgreSQL

PostgreSQL `REPEATABLE READ` uses a **transaction-level snapshot**. Plain `SELECT`s observe one consistent committed view; classical insert phantoms do not appear in repeated plain reads. Still, **write skew / serialization anomalies** can occur; never equate `REPEATABLE READ` with `SERIALIZABLE`.

When a transaction attempts to update a row modified by another committed transaction since snapshot start, PostgreSQL raises a **serialization failure** rather than silently overwriting. Application code must catch and handle this at the **transaction level**.

### 16.2. MySQL InnoDB

In standard MySQL/InnoDB setups, `REPEATABLE READ` pairs **read-view consistent reads** with **locking reads** having distinct semantics. **Gap / next-key locks** prevent certain phantoms for locking reads across index ranges.

Never assume all statements inside an InnoDB transaction behave identically to PostgreSQL transaction snapshots. Distinguish **consistent nonlocking reads**, **current/locking reads**, isolation settings, indexes, and statement types.

### 16.3. When to Use It?

Use it when one transaction needs a stable snapshot across multiple queries or wants stronger protection while accepting conflict handling per DB behavior. For strict cross-row invariants, check whether **write skew is possible**, and opt for `SERIALIZABLE`, shared locks, or constraints instead.

## 17. Snapshot Isolation (SI) and MVCC

**Snapshot isolation (SI)** lets each transaction read a consistent committed snapshot while resolving write conflicts per rules—typically blocking two concurrent transactions from **both committing updates to the same row**.

**MVCC (Multi-Version Concurrency Control)** is an **implementation mechanism** retaining multiple row versions to serve reads and writes under one or more isolation levels. MVCC alone does not specify all isolation guarantees.

### 17.1. MVCC at the Row-Version Level

```text
Row account 42:
Version V1: balance=100, created by committed T0
Version V2: balance=80,  created by committed T1
Version V3: balance=95,  created by committed T2

Snapshot A may observe V1.
Snapshot B may observe V2.
Newer transactions observe V3 depending on timing.
```

In real DBs, timestamps/transaction IDs, visibility rules, vacuuming, and storage layouts vary by engine; this diagram is conceptual, not a universal storage spec.

### 17.2. MVCC Helps Readers Avoid Always Blocking Writers

Often readers consume an older committed version matching their snapshot without blocking behind an active writer. That boosts concurrency for read-heavy workloads.

Yet **writer–writer conflicts, locks, DDL/schema locks, and vacuum/version retention** still affect performance; MVCC **never eliminates lock waits altogether**.

### 17.3. SI Alone Cannot Stop Write Skew

Two transactions on the same snapshot each read "doctors on call" and update **their own separate rows**; no same-row write conflict arises, yet the set invariant breaks. That is why **consistent snapshots do not imply serializable**.

### 17.4. Long-Running Snapshots and Version Bloat

Holding a read transaction open for long stretches forces MVCC engines to retain obsolete row versions per GC/vacuum rules, inflating storage and snapshot overhead. Never keep transactions open while awaiting user forms or unrelated network calls.

## 18. `SERIALIZABLE`: Behavior Equivalent to a Serial Order

**Serializability** requires committed outcomes to match some **serial execution schedule** in the model. It preserves invariants upheld by each individual transaction running alone from a valid state, provided **all relevant read/write paths participate properly**.

### 18.1. Serializable Does Not Mandate "One Transaction at a Time"

DBMSs can implement it via:

- **Strict Two-Phase Locking (S2PL)** or equivalent lock protocols.
- **Serializable Snapshot Isolation (SSI)**, as used in PostgreSQL.
- **Optimistic validation** or other coordination mechanisms.

Multiple transactions may still execute **physically concurrently**, while commits violating any valid serial order are prevented.

### 18.2. PostgreSQL SSI

Under PostgreSQL `SERIALIZABLE`, the engine tracks **read-write dependencies** and detects **dangerous structures** capable of creating serialization anomalies. When needed, it **aborts a transaction** with a serialization error rather than allowing an invalid history to commit.

In Section 11's Dr. A/B example, with both transactions at `SERIALIZABLE` reading on-call counts and updating their own row: when interleaved dangerously, one aborts and application logic **retries the transaction from scratch**.

### 18.3. Do Not Assume Errors Happen Every Time

Two serializable transactions do not always conflict. If the engine schedules or locks them into a valid serial order, both commit cleanly. When conflicts arise, the DB **waits, aborts, or reorders** depending on implementation.

### 18.4. Serializability Does Not Cover the Outside World

If a transaction sends an email via HTTP mid-flight and then aborts, the DB cannot unsent the email. DB serializability governs **operations inside the DB transaction**; external side effects need **outboxes, idempotency, or sagas/reconciliation**.

### 18.5. Do Not Equate Serializable with Linearizable

**Serializability** demands equivalence to some serial order without necessarily preserving **real-time ordering across non-overlapping transactions**. **Strict serializability / linearizable transactions** add that real-time guarantee.

A `SERIALIZABLE` DB **does not automatically promise** global linearizability across distributed nodes, read replicas, or external systems. When strict real-time ordering matters, inspect the engine and architecture contracts.

## 19. Choosing Isolation by Invariant, Not Habit

| Requirement | Measures to Consider | Notes |
| --- | --- | --- |
| Read one committed row at a time | Typical `READ COMMITTED` | Subsequent reads may see newer commits |
| Multi-query report on one snapshot | Snapshot transaction (`REPEATABLE READ` per DB) | Watch long transactions / version retention |
| Keep a single balance non-negative | Conditional `UPDATE` + `CHECK` constraint | Verify affected rows and transaction |
| Prevent duplicate business keys | `UNIQUE` constraint/index | Never replace with `SELECT` before `INSERT` |
| Ensure edits match last-read version | Version column / CAS (compare-and-swap) | Catch and handle stale versions |
| Multi-row read, disjoint-row write invariant | `SERIALIZABLE` or shared lock/redesign | Snapshot/`RR` may permit write skew |
| Task updating both DB and message queue | Outbox / consistency pattern | DB isolation excludes brokers |
| Point-in-time reports vs. real-time metrics | Snapshot / bounded-time semantics | Clarify acceptable freshness |

### 19.1. A Principle Worth Remembering

**Isolation level is part of the contract, not the entire contract.** Combine:

- **Schema constraints** (`UNIQUE`, `FOREIGN KEY`, `CHECK`).
- Proper transaction boundaries.
- Atomic/conditional DML statements.
- Coordination mechanisms where needed.
- Retries and idempotency.
- Concurrency testing.

## 20. Pessimistic Locking

**Pessimistic locking** anticipates conflicts and uses locks to block incompatible reads or modifications ahead of updates per DB rules.

### 20.1. Row Locking in PostgreSQL

```sql
BEGIN;
SELECT capacity, enrolled
FROM courses
WHERE course_id = 42
FOR UPDATE;

-- Application checks enrolled < capacity,
-- then updates and inserts enrollment inside this transaction.
UPDATE courses
SET enrolled = enrolled + 1
WHERE course_id = 42
  AND enrolled < capacity;

COMMIT;
```

`FOR UPDATE` holds a row lock on `courses` until transaction end, preventing concurrent writers obeying the **course 42 lock convention** from acting on stale capacity. Still:

- If the course **does not exist yet**, there is no row to lock.
- If another code path **skips the lock convention**, invariants can break.
- Insertions into `enrollments` must stay in the **same transaction** with `UNIQUE` enforced.
- Long locks invite **lock waits and deadlock risk**.

### 20.2. Locking to Guard Predicates

Do not run `SELECT ... FOR UPDATE` on a few existing rows and assume newly **`INSERT`ed** rows matching the predicate are blocked in every DB. Protection depends on **predicate/range/gap locks** or SSI. When guarding total enrollments per course, locking the **parent `course` row as the serialization point** protects capacity provided every registration path takes that lock.

### 20.3. `NOWAIT` and `SKIP LOCKED`

PostgreSQL and some other DBs support:

```sql
SELECT job_id
FROM pending_jobs
WHERE status = 'pending'
ORDER BY job_id
FOR UPDATE SKIP LOCKED
LIMIT 10;
```

`SKIP LOCKED` lets workers claim unlocked jobs without stalling behind busy ones—ideal for **queue-like workloads**. However, it gives an **incomplete view skipping locked rows**, making it unsuitable when strict total ordering or financial completeness is required.

`NOWAIT` errors immediately instead of waiting on a lock. Both are **concurrency-scheduling clauses**, not isolation levels.

### 20.4. Database Locks vs. Application Locks

A DB row lock coordinates only **operations participating in transactions on that DB**. External caches or files written independently are **not protected** by DB row locks.

## 21. Optimistic Concurrency Control (OCC)

**Optimistic concurrency control (OCC)** lets readers inspect data and edit offline without holding DB locks, **verifying right before commit that underlying state stayed unchanged**.

### 21.1. Version Columns

A simple table:

```sql
CREATE TABLE lesson_notes (
    note_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
```

Client reads:

```sql
SELECT body, version
FROM lesson_notes
WHERE note_id = 10;
-- Returns version = 7
```

When saving, the client submits the **expected version**:

```sql
UPDATE lesson_notes
SET body = :new_body,
    version = version + 1
WHERE note_id = 10
  AND version = 7;
```

If affected rows = 1, the version matched and updated atomically. If affected rows = 0, the row was **modified or deleted** concurrently; the application must **merge, return `409 Conflict`, or re-read**.

### 21.2. Two Updates Against One Version Cannot Both Win

Both clients read `version = 7`; client A advances it to 8 and commits. When client B executes `WHERE version = 7`, it matches 0 rows instead of silently overwriting A. This acts as row-level **compare-and-swap** when backed by atomic conditional updates.

### 21.3. Never Blindly Retry with Stale Content

If a user edited a long document in the browser and hits a version conflict, fetching the newest version number and blindly **re-saving the user's old snapshot** still erases someone else's edits. Surface the **conflict to the user**, merge intentionally, or apply safe deltas.

### 21.4. OCC Does Not Guard Arbitrary Cross-Row Invariants

Two transactions updating **different rows**, each passing its own version check, can still break a shared cross-row invariant. Per-row versioning **does not provide table-wide serializability**.

## 22. Compare-and-Swap and Conditional Updates

Database-level **compare-and-swap (CAS)** commonly takes the form:

```sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE sku = :sku
  AND quantity >= :requested;
```

Always check affected row count. With `quantity = 1` and two competing orders requesting 1:

1. Order A updates 1 row from 1 down to 0 and commits.
2. Order B arrives, finds the condition false, and updates 0 rows.
3. Order B reports **out of stock** rather than overselling.

### 22.1. Put the Invariant Inside the Update Predicate

Avoid:

```sql
SELECT quantity FROM inventory WHERE sku = :sku;
-- In app code: if quantity >= n:
UPDATE inventory SET quantity = quantity - :requested
WHERE sku = :sku;
```

Another transaction can decrement `quantity` between `SELECT` and `UPDATE`. Keep **checking and mutating in a single statement**, backed by `CHECK (quantity >= 0)` as a defense-in-depth guardrail.

### 22.2. Money Values and Arithmetic

For money, use **`DECIMAL`/`NUMERIC` or integer minor units** per policy, never `FLOAT` for exact currency math. An atomic update with binary floating-point rounding drift still breaks financial invariants.

### 22.3. DB CAS Differs from CPU Atomic Instructions

The name recalls a CPU's `compare_exchange`, yet here the target is a **database row inside a transaction**, governed by DBMS coordination, failures, isolation, and network boundaries. Clients never directly execute atomic read-modify-writes bypassing the DB.

## 23. Constraints: Guardrails Enforced Inside the DB

Multiple services, cron jobs, admin tools, and consumers often write to the same DB. Checking invariants solely in one API route leaves all other paths exposed.

### 23.1. `UNIQUE` Stops Duplicate Enrollments

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    student_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (course_id, student_id)
);
```

In PostgreSQL, a unique constraint prevents **two concurrent transactions from both committing** identical `(course_id, student_id)` rows. One waits for the other to commit or abort, then either succeeds or fails with a uniqueness violation.

**Note:** this assumes one enrollment per student–course pair over all time. If learners can **drop and re-enroll** while keeping historical rows, use a conditional partial unique index or state-history design.

### 23.2. `CHECK` Guards Per-Row Rules

```sql
ALTER TABLE courses
ADD CONSTRAINT courses_capacity_valid
CHECK (enrolled >= 0 AND enrolled <= capacity);
```

`CHECK` validates columns on the row itself, yet **cannot verify** that `enrolled` equals the row count in `enrollments`. Cross-table consistency still demands transactions, triggers, schema structure, or suitable isolation.

### 23.3. `FOREIGN KEY`

Foreign keys prevent enrollments referencing nonexistent courses per referential integrity policy. They **do not** prove seat availability—that is a separate invariant.

### 23.4. Constraints Do Not Replace Error Handling

When two concurrent transactions hit a `UNIQUE` violation, one receives an error. That error **protects data integrity**, while application logic must map it cleanly to "already enrolled," "duplicate request," or an appropriate state—never turning off constraints to silence 500s.

## 24. Bounded-Seat Course Registration Pattern

From the opening problem, perform two actions **in one transaction**:

1. Reserve a seat via a conditional update on `courses.enrolled`.
2. Insert a valid `enrollments` row for the learner.

Illustrative PostgreSQL transaction flow:

```sql
BEGIN;

UPDATE courses
SET enrolled = enrolled + 1
WHERE course_id = :course_id
  AND enrolled < capacity
RETURNING enrolled;

-- Proceed ONLY if the statement above returned exactly one row:
INSERT INTO enrollments (course_id, student_id)
VALUES (:course_id, :student_id);

COMMIT;
```

**This is SQL transaction pseudocode with application-driven branching**, not a blind batch script that skips `INSERT` automatically if `UPDATE` touches 0 rows.

### 24.1. Branches to Handle

| Outcome | Action in Same Transaction | Meaning |
| --- | --- | --- |
| `UPDATE` returns 0 rows | `ROLLBACK`, check missing course vs. full | Never promise enrollment |
| `UPDATE` 1 row, `INSERT` succeeds | `COMMIT` | Counter and enrollment take effect atomically |
| `UPDATE` 1 row, `INSERT` hits `UNIQUE` | `ROLLBACK` entire transaction | Must not leave incremented seat count behind |
| `UPDATE` 1 row, `INSERT` fails on DB/network | Roll back if connected; inspect state if unknown | Never assume commit succeeded |
| `COMMIT` raises serialization failure | Retry whole transaction per policy | Discard stale snapshot decisions |

### 24.2. Concurrent Requests from the Same Learner

If the same learner fires two concurrent requests:

- `UNIQUE (course_id, student_id)` ensures at most one enrollment commits under this schema.
- The second hits a unique violation and must roll back its counter increment.
- The API may map that conflict to "already enrolled" per contract after confirming DB state.

### 24.3. Preserving Invariants on Cancellation

Any **unenroll** flow must delete/update `enrollments` and decrement `courses.enrolled` in the same transaction. Deleting in one worker and decrementing later in another **without durable coordination** risks breaking `enrolled = COUNT(enrollments)`.

### 24.4. Counterless Designs

Instead of storing `enrolled`, you could count `enrollments` rows directly. However, running `SELECT COUNT(*)` followed by `INSERT` under `READ COMMITTED` introduces a **check-then-insert race**. Enforcing capacity still requires locking the parent `course` row, `SERIALIZABLE` isolation, seat slots, or equivalent serialization—dropping the counter does not magically vanish concurrency hazards.

## 25. Two-Account Transfer: Atomicity Across Multiple Updates

Suppose account A holds 100 units and B holds 30. Transferring 20 from A to B must maintain:

\[
A + B = 130, \quad A \ge 0, \quad B \ge 0.
\]

Sample PostgreSQL transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :from_id
  AND balance >= :amount
RETURNING balance;

-- If 0 rows returned: ROLLBACK and report insufficient funds or missing account.

UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :to_id
RETURNING balance;

-- If target missing: ROLLBACK.
-- COMMIT only after both succeed.
COMMIT;
```

**Mandatory preconditions:** `:amount` is positive, `:from_id != :to_id` where disallowed, tables enforce non-negative checks, and exact numeric types (`NUMERIC` or integer units) are used. This describes a **single-DB transaction**, not a complete production financial architecture.

### 25.1. What If Two Separate `UPDATE`s Run Outside a Transaction?

If debiting A commits and the app crashes before crediting B, total money drops below 130. Wrapping both inside **one transaction** lets the DB abort the partial debit on pre-commit crashes per ACID.

### 25.2. Concurrent Transfers Out of Account A

With `UPDATE ... WHERE balance >= :amount` on the same row, the DB serializes write conflicts. A transfer lacking funds **must not blindly proceed**—check returned rows and roll back the entire transaction.

### 25.3. Interleaved `A -> B` and `B -> A` Transfers

Each transaction updates both rows, potentially acquiring locks in **opposite orders** and triggering a **deadlock** (examined next). Unlike a lost update, either order would be valid sequentially, yet lock acquisition forms a wait cycle.

### 25.4. Mutable Balances vs. Append-Only Ledgers

In production systems, an **immutable append-only ledger** with reconciliation checks matters far more than mutable balance rows alone; real transfers involve double-entry postings, audits, limits, and idempotency. Isolation techniques remain foundational, yet do not replace domain ledger architecture.

## 26. Deadlocks: Mutual Lock Waiting

Suppose `T1` and `T2` both edit rows A and B:

```text
T1                                  T2
UPDATE account A (holds lock A)
                                    UPDATE account B (holds lock B)
UPDATE account B -> waits for B
                                    UPDATE account A -> waits for A
```

`T1` waits for `T2` to release B; `T2` waits for `T1` to release A. This forms a **wait-for cycle**:

```mermaid
flowchart LR
    T1["T1 holds A; waits for B"] --> T2["T2 holds B; waits for A"]
    T2 --> T1
```

### 26.1. How Does the DB Respond?

DBMSs detect cycles and **abort one victim transaction** to break the wait; PostgreSQL signals SQLSTATE `40P01` (`deadlock_detected`). The application must treat the aborted transaction as **uncommitted** and never attempt further statements on the failed transaction.

### 26.2. Reducing Deadlocks via Consistent Lock Ordering

If every transaction touching both A and B locks the **smaller ID before the larger ID**, `A <-> B` cycles shrink dramatically:

```sql
BEGIN;

-- Application sets low_id = min(:from_id, :to_id)
-- and high_id = max(:from_id, :to_id).
SELECT account_id FROM accounts
WHERE account_id = :low_id
FOR UPDATE;

SELECT account_id FROM accounts
WHERE account_id = :high_id
FOR UPDATE;

-- Verify both exist, then update and COMMIT.
COMMIT;
```

Using **two ordered lock queries** makes lock order explicit; in a single multi-row query (`IN (...)`), actual row lock order depends on the execution plan rather than input list order. Apply consistent ordering across **every relevant code path**, not just one endpoint.

### 26.3. Limits of Lock Ordering

Canonical ordering cannot eliminate deadlocks involving **indexes, foreign keys, schema locks, triggers, or mixed resources**. Always handle DB-reported deadlocks with retries and keep transactions brief.

### 26.4. Deadlock vs. Prolonged Lock Wait

| Phenomenon | Nature | Behavior |
| --- | --- | --- |
| **Lock wait** | One transaction waits for another to finish | Proceeds once the lock clears |
| **Deadlock** | Cyclic dependency that cannot self-resolve | DB aborts a victim |
| **Lock timeout** | Wait exceeded configured limit | Statement/transaction fails |
| **Statement timeout** | Overall statement duration exceeded limit | May stem from locks, I/O, CPU, or query |

A statement timeout **does not prove** a deadlock; inspect wait graphs, logs, and exact error codes.

## 27. Lock Granularity and Throughput Trade-Offs

Databases lock at multiple granularities:

- Row/record locks.
- Index/key-range, gap, or predicate-related locks per engine.
- Table, page, or schema locks.
- Application-defined advisory locks.

### 27.1. Coarse Locks

Locking an entire table to guard one rule is simple to reason about, yet forces **unrelated requests to queue**. Under rising traffic, throughput collapses behind a single bottleneck.

### 27.2. Fine-Grained Locks

Row locks improve concurrency, yet fail to guard **set-wide or range invariants** by themselves. For example, ensuring "no overlapping time slots on a classroom calendar" by locking existing bookings cannot block a conflicting new insert unless the DB enforces predicate/gap locks or exclusion constraints.

### 27.3. Locking a Stable "Parent" Row

A practical pattern locks the **`course`** or **`room`** row as a serialization point, then validates and inserts child rows. That simplifies invariants when all writers obey it, though the parent row becomes a **serialization bottleneck**. Measure contention before scaling load.

### 27.4. Advisory Locks

PostgreSQL provides advisory locks keyed by application-chosen integers to coordinate tasks difficult to anchor on table rows. Still:

- They work only when **all relevant write paths acquire them**.
- **Session-level** and **transaction-level** advisory locks behave differently.
- Session locks risk leaking across requests in connection pools.

Never substitute advisory locks for `UNIQUE`/`FK`/`CHECK` when schema constraints can enforce the invariant directly.

## 28. Retrying Transactions: Conflict Errors Are Not Always Business Bugs

Under concurrency, some transactions must abort to uphold isolation. Applications must distinguish **retryable conflicts** from **permanent errors**.

### 28.1. Common PostgreSQL Error Codes

| SQLSTATE | General Name | Handling Direction |
| --- | --- | --- |
| **40001** | Serialization failure | Eligible for **full-transaction** retry |
| **40P01** | Deadlock detected | Generally eligible for bounded full retry |
| **23505** | Unique violation | Usually business conflict; do not blindly retry |
| **23503** | Foreign key violation | Fix bad data or order; do not blindly retry |
| **55P03** | Lock not available | Wait/retry or return busy per policy |
| **57014** | Query canceled | Timeout or cancellation; inspect cause |

These codes are **PostgreSQL-specific**. MySQL, SQLite, and other DBMSs use different error codes and retry rules; never port error tables blindly.

### 28.2. Retry from the Beginning, Never Mid-Flight

Flawed logic:

```text
T1 reads balance, seat count, version from old snapshot.
T1 updates -> serialization failure.
App retries only the UPDATE using old variables.
```

Sounder approach:

```text
Attempt 1:
  BEGIN
  SELECT preconditions and compute
  UPDATE/INSERT ...
  COMMIT -> 40001
  ROLLBACK if required by driver

Attempt 2:
  New BEGIN
  RE-READ preconditions from fresh snapshot
  Recompute outcomes and apply DML
  COMMIT
```

**Read–decide–write** is one indivisible logical unit to repeat whenever isolation conflicts abort an attempt.

### 28.3. Retry Budgets and Backoff

When many clients collide, immediate retries trigger **thundering herds**. Apply:

- Bounded max attempts.
- Overall request deadline.
- Exponential backoff with **jitter**.
- Concurrency caps and queuing.
- Telemetry on serialization/deadlock abort rates.

Not every failure recovers on retry. Specifically, a **`UNIQUE` conflict indicating a learner already enrolled** should convert into an accurate domain state after verification.

## 29. Python: Retry Pattern with Clear Transaction Boundaries

This driver-agnostic template defines **retry boundaries** without assuming identical exception classes across DBMSs.

```python
import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class RetryableTransactionConflict(Exception):
    """Application maps only explicitly retryable DB errors to this."""


def run_with_transaction_retry(
    attempt: Callable[[], T],
    *,
    max_attempts: int = 4,
    base_delay_seconds: float = 0.02,
) -> T:
    if max_attempts < 1 or base_delay_seconds < 0:
        raise ValueError("Invalid retry configuration")

    for number in range(1, max_attempts + 1):
        try:
            # attempt() must open a fresh transaction and handle COMMIT/ROLLBACK.
            return attempt()
        except RetryableTransactionConflict:
            if number == max_attempts:
                raise
            cap = min(1.0, base_delay_seconds * (2 ** (number - 1)))
            time.sleep(random.uniform(0.0, cap))

    raise AssertionError("Unreachable branch")
```

### 29.1. Requirements on `attempt()`

- Start a **brand-new transaction** per invocation.
- **Re-read** all mutable preconditions per invocation.
- Properly roll back / clean up connections on error paths.
- Avoid external side effects prior to commit, or wrap them in **idempotency/outbox**.
- Never reuse failed cursors or old snapshots across attempts.

### 29.2. Never Write `except Exception: retry`

Syntax errors, permission denials, unique violations, and Python bugs are not retryable contention. Driver adapters must inspect **reliable error codes**, never fragile error text substrings alone.

### 29.3. Structural Example, Not a Cure for Network Timeouts

If a connection drops **after sending `COMMIT`**, the app may not know if commit succeeded. Never blindly retry a side-effecting request on `ConnectionError`. First rely on **request IDs / idempotency or durable state lookup**, covered next.

## 30. Timeouts After `COMMIT`: Unknown Outcomes

Scenario:

```text
Client                               DB
BEGIN -------------------------------->
INSERT payment / enrollment --------->
COMMIT ------------------------------->
                                     COMMIT succeeds
                    X response lost on the network
Client hits timeout
```

**A client timeout never proves the transaction rolled back**. Re-issuing an `INSERT` under a fresh ID risks duplicate charges/enrollments or confusing violations.

### 30.1. Idempotency Keys

The client attaches a **stable `request_id`** for one logical action. Inside the transaction, the server stores that key and outcome under a unique constraint:

```sql
CREATE TABLE request_results (
    request_id TEXT PRIMARY KEY,
    action_type TEXT NOT NULL,
    resource_id BIGINT,
    outcome TEXT NOT NULL
);
```

On retry, the server looks up the committed outcome by `request_id`. Ensure **checking, recording the ID, and applying business effects happen inside the same atomic commit**, with rules handling **concurrent arrivals of the same ID**.

### 30.2. Never Keep Idempotency State Only in Process RAM

An in-memory dictionary vanishes on restarts and is unshared across workers. Multi-worker and crash-safe deduplication requires **durable storage** with uniqueness and transactions.

### 30.3. Request IDs Alone Do Not Catch Payload Changes

If a client reuses `request_id` while changing amount, course, or student, the server needs a **payload mismatch policy** (e.g., comparing canonical request fingerprints). Never return a prior success result for a completely different payload.

### 30.4. Idempotency vs. Serializability

**Serializability** governs concurrent DB schedule equivalence; **idempotency** guards repeated delivery of the same logical request. Real systems often need **both**.

## 31. Isolation Does Not Create Cross-System Transactions

A DB transaction cannot automatically roll back:

- Emails dispatched via an external mail provider.
- Messages published to a broker.
- Files renamed on another host/filesystem.
- HTTP calls that already committed state in another service.

### 31.1. Transactional Outbox

Pattern:

```text
Inside one DB transaction:
  Update enrollment
  INSERT outbox_event ("EnrollmentConfirmed", request_id)
  COMMIT

Relay (later):
  Read committed outbox
  Publish to broker
  Mark progress per policy

Consumer:
  Deduplicate / process idempotently
```

The outbox binds **publish intent** atomically to the DB commit. Still, if the relay crashes **after publishing to the broker yet before marking the outbox row sent**, the event republishes; consumers still need deduplication.

### 31.2. Sagas and Compensation

When workflows span services lacking a shared atomic commit, use **sagas** with compensating steps. Compensation is a **new business reversing action**, not a magical technical rollback erasing history; compensations can fail and require reconciliation.

### 31.3. A Different Consistency Dimension

Caches, search indexes, read replicas, and analytics pipelines often **update asynchronously** behind the primary DB. Primary isolation **does not keep caches or replicas instantaneously synchronized**. Document an explicit **consistency contract** per endpoint.

## 32. Isolation Levels and Replication: Do Not Equate Them

**Isolation** asks: how do concurrent transactions on one DB observe one another? **Replication consistency** asks: which state version do replicas serve, and how do updates propagate?

Reading an **asynchronously lagging replica** after primary commit may return stale values. That is **replication lag**, not a dirty read.

### 32.1. Read-Your-Writes

A learner submits progress and immediately reloads from a lagging replica showing "incomplete." To provide **read-your-writes**:

- Route sensitive reads to the primary for a short window.
- Use DB-supported session consistency tokens.
- Wait for the replica to reach the required LSN/log position.

Mechanisms depend on architecture; **`SERIALIZABLE` on the primary does not make asynchronous read replicas linearizable**.

### 32.2. Consistency and Availability

Geo-distributed stores prioritizing local availability during network partitions may serve stale reads or require conflict resolution. Never apply a single-node SQL isolation matrix blindly to distributed key-value stores without reading their actual consistency models.

## 33. Conflict Control at the API Layer

For HTTP resources, pair **ETag / `If-Match`** with database OCC contracts:

```http
GET /notes/10

HTTP/1.1 200 OK
ETag: "v7"

{"body":"Current note"}
```

Later, the client submits:

```http
PUT /notes/10
If-Match: "v7"
Content-Type: application/json

{"body":"Edited version"}
```

The server maps `If-Match` directly to an **atomic DB condition** such as `WHERE version = 7`. If stale, HTTP semantics typically return `412 Precondition Failed`, prompting the client to refresh or merge.

### 33.1. Checking ETag Only in RAM

Flawed implementation:

```text
Server A checks ETag v7: matches.
Server B updates row to v8.
Server A runs UPDATE without WHERE version=7.
```

That reintroduces a **check-then-act race**. Keep the version comparison **inside the atomic update/transaction**.

### 33.2. ETags Are Not Always Integer Versions

HTTP ETags are resource validators that may use content hashes or version numbers. Never assume every `ETag` parses as an integer, nor rely on weak unauthenticated hashes as tamper-proofing. Maintain a clean mapping between representations and DB validators.

## 34. SQLite: Single-Writer Model and Multiple Read Modes

SQLite is an embedded file-backed database well suited for small demos and local tools. Its **concurrency model differs fundamentally from PostgreSQL and MySQL**.

### 34.1. One Writer at a Time

In standard SQLite operation, **only one writer holds write lock at any moment** on the database file. Concurrent write connections queue up to `timeout` or receive `SQLITE_BUSY` / `database is locked`.

Never extrapolate from PostgreSQL row locks that "SQLite locks per row so 100 threads can update 100 distinct rows in parallel." Writer serialization is a key throughput distinction.

### 34.2. Rollback Journal vs. WAL

- **Rollback-journal mode:** classic file locking and rollback-journal recovery.
- **WAL (Write-Ahead Logging) mode:** readers continue reading snapshots concurrently while a writer appends to the `-wal` file, though **still one writer at a time**.

WAL improves reader–writer concurrency significantly, **without making SQLite a parallel multi-writer engine on one file**.

### 34.3. `BEGIN`, `BEGIN DEFERRED`, and `BEGIN IMMEDIATE`

In SQLite, plain `BEGIN` defaults to **`DEFERRED`** and waits until the first write before taking a write lock. `BEGIN IMMEDIATE` acquires the write lock upfront, surfacing writer contention cleanly instead of failing halfway when upgrading a read transaction.

Do not use `BEGIN IMMEDIATE` on read-only reports; grabbing the write lock early stalls real writers needlessly.

### 34.4. Stale Snapshots and Read-to-Write Upgrade Errors

In WAL mode, a read transaction holding an old snapshot that later attempts to write after another writer committed raises `SQLITE_BUSY_SNAPSHOT` instead of silently overwriting from stale state. **Roll back and restart a fresh transaction**, rather than retrying a single statement inside the stale transaction.

### 34.5. `PRAGMA read_uncommitted`

SQLite does not allow dirty reads across arbitrary connections by default. `PRAGMA read_uncommitted` applies only under specific shared-cache conditions; do not treat it as a universal dirty-read toggle.

## 35. Python/SQLite Example: Transaction-Safe Counter Increments

This standalone **Python 3 / SQLite** example is runnable locally, though **not executed or load-tested during authoring**.

```python
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3


def init_database(path: Path) -> None:
    with closing(sqlite3.connect(path)) as conn:
        # Configure WAL outside an explicit write transaction.
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""
            CREATE TABLE counter (
                id INTEGER PRIMARY KEY,
                value INTEGER NOT NULL CHECK (value >= 0)
            )
        """)
        conn.execute("INSERT INTO counter (id, value) VALUES (1, 0)")
        conn.commit()


def increment_many(path: Path, how_many: int) -> None:
    # Each thread uses its own connection.
    conn = sqlite3.connect(path, timeout=15.0, isolation_level=None)
    try:
        for _ in range(how_many):
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    "UPDATE counter SET value = value + 1 WHERE id = 1"
                )
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
    finally:
        conn.close()


def demo() -> None:
    with TemporaryDirectory() as folder:
        db_path = Path(folder) / "course.sqlite3"
        init_database(db_path)

        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = [pool.submit(increment_many, db_path, 50) for _ in range(4)]
            for job in jobs:
                job.result()  # Surface any worker exception.

        with closing(sqlite3.connect(db_path)) as conn:
            actual = conn.execute(
                "SELECT value FROM counter WHERE id = 1"
            ).fetchone()[0]
        assert actual == 200
        print("Final counter:", actual)


if __name__ == "__main__":
    demo()
```

### 35.1. Why One Connection Per Thread?

Python's `sqlite3` connections carry thread-affinity checks (`check_same_thread`) and shared mutable transaction state. Giving each worker **its own connection** avoids unsynchronized sharing bugs.

### 35.2. Why `UPDATE value = value + 1`?

Incrementing inside SQL avoids stale values captured in Python. `BEGIN IMMEDIATE` acquires writer turn upfront and `COMMIT` completes each increment atomically.

### 35.3. Why Can Errors Still Occur?

Heavy contention exceeding `timeout`, slow disks, or filesystem limits can still raise `sqlite3.OperationalError`. Production workers need **bounded retries**, precise error classification, and loss-safe handling. The `4 x 50` size and timeout here are illustrative, **not guaranteed on arbitrary hardware**.

### 35.4. At Larger Scale

For thousands of concurrent writers, SQLite is rarely ideal for raw write throughput. Consider a **single-writer queue, batched transactions, or a client-server DBMS** instead of spawning unbounded writer threads.

## 36. Concurrency Tests Must Exercise Real Schedules, Not Single Runs

Race conditions depend on thread scheduling, I/O latency, and timing. Passing 100 uncoordinated runs **proves nothing** about absence of hazardous interleavings.

### 36.1. Barrier Tests to Force Schedules

To reproduce a lost update in a weak setup:

1. Let `T1` read `value = 10` and pause at a barrier.
2. Let `T2` read `value = 10` and pause at a barrier.
3. Let `T1` write `11` and commit.
4. Let `T2` attempt to write `11` and commit (if allowed by DB/level).
5. Verify expected `12` versus corrupted `11`.

On real DBs, locks or SSI may **block or abort `T2`** instead of committing both. Record that **observed enforcement**, rather than treating the abort as a test bug.

### 36.2. Testing Write Skew

Seed two doctors on call; run two transactions reading the same snapshot before updating disjoint rows.

Expected observations:

- Under snapshot isolation without extra guards, write skew may leave both doctors off call.
- Under `SERIALIZABLE`, **both must never commit together** into an invariant-breaking state when queries and transactions are properly written.

Assert **final invariants and committed counts**, not merely whether an error popped up.

### 36.3. Testing Deadlocks

Have `T1` lock `A` then wait for `B`, while `T2` locks `B` then waits for `A` using barriers inside an isolated test timeout. Verify the DB breaks the deadlock and application logic **cleanly retries or rejects safely**.

### 36.4. Testing Serialization Failures

Run two `SERIALIZABLE` transactions through a dangerous dependency cycle on a supporting DB. Verify:

- Conflicting transactions **never both commit**.
- Aborted transactions **restart from the beginning**.
- No external side effects escaped prior to commit.
- Invariants hold after retries complete.

### 36.5. Testing Timeout After `COMMIT`

No real network sabotage required; simulate via adapters/mocks:

1. Commit a transaction for `request_id = R42`.
2. Drop the response before the client sees it.
3. Resend the exact `request_id`.
4. Confirm the DB applied **exactly one business mutation** and returned the saved outcome.

This validates **idempotency** alongside isolation.

## 37. From Two-Transaction Schedules to System-Wide Invariant Checks

In production systems, contention spans **hundreds of concurrent requests**, multiple tables, replicas, and background jobs.

### 37.1. Designing Checks from Invariants

For enrollments:

\[
\forall c:\ 0 \le \text{enrolled}(c) \le \text{capacity}(c),
\]

\[
\forall (c, s):\ \#\text{enrollment}(c, s) \le 1
\]

under the one-enrollment-per-pair rule, and:

\[
\text{enrolled}(c) = \#\{\text{committed active enrollments for } c\}.
\]

Turn these into **automated assertions and reconciliation queries** in test suites to catch bugs missed by simple unit CRUD tests.

### 37.2. Verify Execution Histories, Not Just Final Snapshots

If two callers both receive "enrolled successfully" yet the DB only inserted one row, final table state looks **within capacity** even though **one false acknowledgment** escaped!

Therefore test harnesses should log:

- Request IDs and payloads.
- Start/end timestamps from a consistent clock source.
- Transaction commit/abort outcomes.
- Exact responses delivered to clients.
- State snapshots across phases.

For complex consistency guarantees, check recorded histories against **serializability/linearizability** specs rather than peeking at one final scalar value.

### 37.3. Avoid Using `sleep()` to "Trigger Races"

`sleep(0.01)` can hit a race on one CPU and vanish on another. Use **deterministic barriers, latches, and controlled test hooks** to force exact interleavings and assert outcomes reliably.

## 38. Observability: What Are Transactions Waiting On?

A slow API is often not CPU-bound; transactions may be **blocked on locks, deadlocks, old-version cleanup, or connection pools**.

### 38.1. Metrics to Collect

| Category | Question |
| --- | --- |
| Transaction duration | How long stay transactions open, and where is time spent? |
| Lock wait duration | How long do transactions wait on locks, and who blocks them? |
| Deadlock count | How often do wait cycles trigger? |
| Serialization failure rate | How frequently do `40001` or equivalent aborts rise? |
| Connection pool wait | Are requests queuing for connections or waiting inside SQL? |
| Active / idle-in-transaction | Are connections sitting idle inside open transactions? |
| Hot-row conflicts | Which keys/rows draw heavy concurrent writes? |
| Long snapshots | Are open snapshots holding back vacuum/version GC? |
| Retry count | Are retries amplifying load and latency? |
| API p95/p99 latency | How severely are tail requests impacted? |

### 38.2. PostgreSQL Conceptual Observability

PostgreSQL exposes views such as `pg_stat_activity` and `pg_locks`, alongside deadlock and timeout logging depending on config.

A **read-only** inspection example:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       xact_start,
       query_start
FROM pg_stat_activity
WHERE datname = current_database();
```

Visibility depends on privileges and DB version. A long `idle in transaction` session can pin snapshots and locks, yet **one instantaneous snapshot** alone is not proof—correlate waiters, blockers, and SQL fingerprints.

### 38.3. Lock Timeouts and Statement Timeouts

Depending on DBMS, configure:

- **Lock timeout:** fail fast if waiting on a lock too long.
- **Statement timeout:** cancel a statement exceeding its total time budget.
- **Transaction timeout:** bound overall transaction duration where supported.

Timeouts keep queues from hanging indefinitely, yet **do not replace** lock ordering, retries, and short transactions.

### 38.4. Never Dump Sensitive Data into Logs Carelessly

Full SQL logs can expose learner names, tokens, submissions, or financial details. When debugging concurrency, log **request IDs, transaction IDs, timings, and normalized query fingerprints**, redacting sensitive payloads per policy.

## 39. Performance: Is Strong Isolation Always Slow?

There is no universal "always." Depending on DBMS:

- `READ COMMITTED` still **blocks on row locks** under heavy same-row writes.
- `REPEATABLE READ` retains snapshots and can trigger **conflicts/aborts**.
- `SERIALIZABLE` adds SSI/predicate tracking or stricter locking depending on engine.
- `UNIQUE` constraints cause contention regardless of weak isolation.
- Bloated transactions, missing indexes, and slow I/O frequently dominate isolation overhead.

### 39.1. Practical Trade-Offs

| Goal | Risk of Blindly Raising Concurrency | Approach |
| --- | --- | --- |
| Registration throughput | Contention on one `course` row | Cap concurrent attempts; shard/partition per course if feasible |
| Consistent reporting | Long snapshots, lag/version retention | Bound snapshot lifetimes; optimize queries |
| Profile edits | Concurrent overwrites on one record | OCC/version checks to catch stale edits |
| Job queues | Workers thrashing over identical locks | Controlled `SKIP LOCKED` and sensible batch sizes |
| Payments | Deadlocks/conflicts across multi-account updates | Lock ordering, idempotency, and ledgers |
| Auditing | Lost or duplicated post-commit events | Outbox, deduplication, and reconciliation |

### 39.2. Changing Isolation for Throughput Is a Correctness Change

Lowering `SERIALIZABLE` to `READ COMMITTED` is **never purely a performance tweak**. You must prove every business invariant remains guarded by constraints, locks, or atomic updates at the weaker level—otherwise higher TPS just produces **silent data corruption** faster.

### 39.3. Transaction Size

One giant transaction issuing 10,000 updates holds locks for a long window. Batching amortizes commit overhead, yet grows lock hold duration, WAL volume, memory footprint, and rollback cost. Tune batch sizes balancing correctness, durability, and latency measurements.

### 39.4. Connection Pools Are Not Infinitely Scalable

If a DB efficiently processes only a finite number of truly active concurrent transactions, expanding a pool from 20 to 500 often **worsens contention and tail latency**. Sizing pools, queues, and backpressure is integral to concurrent update engineering.

## 40. Distinguishing Expected Conflicts from Design Bugs

Seeing `40001` or a deadlock abort is not automatically a system bug. Under `SERIALIZABLE`, **aborting to preserve correctness** is a normal part of the concurrency control protocol.

### 40.1. Expected Business Conflicts

Two learners grabbing the last seat: one enrolls, one gets "full." Two collaborators editing the same note: one saves, the other receives `409 Conflict` to merge. Those are **valid domain outcomes**.

### 40.2. Real Design Bugs

- Telling two callers "enrolled" when only one seat existed.
- Charging a payment twice on a network retry.
- Holding DB locks across slow outbound HTTP calls.
- Swallowing serialization failures and reporting false success.
- Skipping version checks and silently overwriting fresh edits.
- Publishing broker events pre-commit and leaving phantom events after DB rollback.

### 40.3. Correctness Means "Valid Outcome," Not "Zero Exceptions"

A run throwing zero exceptions while violating invariants is a **failure**. Conversely, cleanly aborting a conflicting transaction and safely retrying is **correctness enforcement in action**.

## 41. Case Study: Concurrent Submissions and Automated Grading

Consider a learning platform with two conceptual tables:

```sql
CREATE TABLE submissions (
    submission_id BIGINT PRIMARY KEY,
    student_id BIGINT NOT NULL,
    assignment_id BIGINT NOT NULL,
    content_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE grades (
    submission_id BIGINT PRIMARY KEY
        REFERENCES submissions(submission_id),
    score NUMERIC(5,2) NOT NULL,
    CHECK (score >= 0 AND score <= 100)
);
```

Assume **each submission holds one current grade**. If full regrading audit history is required, model an append-only grade-versions table rather than cramming multiple grades into one primary key.

### 41.1. Two Workers Grading the Same Submission

Workers A and B both receive the same job due to broker redelivery. If both execute:

```text
SELECT ... grade missing
INSERT grade ...
```

they race. `PRIMARY KEY (submission_id)` blocks **committing two grade rows for the same submission**, yet:

- Workers must handle unique conflicts per policy.
- If two workers compute **different results**, unconditional `ON CONFLICT DO UPDATE` makes scores flip unpredictably with arrival order.
- Define **which job attempt is authoritative** using state transitions and versions.

### 41.2. Version-Guarded Transitions

If only work matching **version 7** may record the grade:

```sql
UPDATE submissions
SET status = 'graded',
    version = version + 1
WHERE submission_id = :submission_id
  AND version = :expected_version
  AND status = 'submitted';
```

Proceed to write `grades` in the **same transaction** only when that update modifies 1 row, and enforce the same version/state machine on all mutation paths. Zero affected rows means it was already graded, re-submitted, missing, or stale.

### 41.3. Grading Succeeds Yet Score Notification Fails

Never hold the DB transaction open while emailing learners. Commit **grade + outbox event** atomically, dispatch via an outbox worker, and apply consumer idempotency to avoid spamming duplicate grade alerts.

### 41.4. Distinguishing Simultaneous Submissions from Seat Limits

Recording **a submission** and **claiming a course seat** govern different invariants. Do not rely on "just turn `SERIALIZABLE` on everywhere" as a substitute for modeling:

- Allowed submission state transitions.
- Maximum allowed submissions per learner.
- Confirmed capacity limits in a course.
- How clients resolve uncertain commit outcomes after timeouts.
- Safe redelivery behavior in background workers.

### 41.5. A Multi-Stage Pipeline Mixing Consistency Models

```mermaid
flowchart LR
    API["Submission API"] --> DB["DB: submission transaction"]
    DB --> OUT["Outbox event"]
    OUT --> WORK["Grading worker"]
    WORK --> GRADE["DB: grade transaction"]
    GRADE --> READ["Score read API"]
    GRADE --> CACHE["Async cache / read model"]
```

**DB transactions** enforce local invariants; the **outbox** bridges commits to worker intent; **workers** guard against duplicates; **caches/read models** reflect bounded staleness explicitly. No single isolation level covers the entire pipeline.

### 41.6. SLOs and Correctness

A sound design enforces:

- Never having two conflicting active grades for one submission.
- Never silently dropping an acknowledged submission.
- Forbidding invalid reverse state transitions.
- Safe worker retries after crashes without corrupted overwrites.
- Returning "grading in progress" instead of displaying `0` before grading completes.
- Serving committed scores accurately while documenting any cache propagation delay.

**Bottom line:** concurrency control exists to uphold **real business invariants**, not merely suppress DB error logs.

## 42. Comparing the Three Conflict-Control Strategies

| Criterion | Conditional Update | Pessimistic Locking | Optimistic / Version Check |
| --- | --- | --- | --- |
| Core idea | Validate + mutate in one statement | Hold locks blocking concurrent edits | Verify version stayed unchanged since read |
| Best suited for | Counters, balances, stock, state changes | Multi-step flows with real contention | Form editing, low-contention updates |
| On conflict | 0 affected rows / constraint error | Lock wait / timeout / deadlock | 0 affected rows / stale version |
| Strengths | Compact, fewer round-trips | Straightforward protection across steps | Avoids holding locks across user/API think time |
| Risks | Condition misses broader invariants | Long locks, lock ordering, contention | Complex retry/merge; misses cross-row invariants |
| Extras needed | Schema constraints; transactions for multi-step | Universal lock adoption across all paths | Version column, rowcount check, conflict UX |

### 42.1. Not Mutually Exclusive

A transaction can combine **`SERIALIZABLE`**, **`UNIQUE` constraints**, **`UPDATE ... WHERE`**, and **version columns**. Layering defenses works cleanly as long as each layer has a clear purpose without pointless complexity.

### 42.2. Match Solution to Invariant

- **Single row?** Consider atomic update, row lock, or OCC.
- **Unique business key?** `UNIQUE` index + transaction.
- **Cross-row predicate invariant?** `SERIALIZABLE`, shared parent lock, or predicate-enforcing schema.
- **Retried HTTP request?** Idempotency key.
- **Committed DB state needing downstream events?** Outbox.
- **Replicas or caches?** Explicit consistency/freshness contract.

### 42.3. Measure Performance Only After Proving Correctness

Before relaxing isolation or dropping locks for higher TPS, verify **concurrency tests and invariants pass**. A fast benchmark that double-enrolls students or fakes ACKs is broken, not optimized.

## 43. Practice Exercises with Solutions

### Exercise 1 — Transactions vs. Statements

**Prompt:** A `SELECT` followed by an `UPDATE` executes under autocommit. Are they guaranteed to run as one logical transaction?

**Solution:** **No.** Autocommit generally treats each statement as an independent transaction per driver/DB rules. Transaction boundaries must be explicitly opened and committed. Even inside one transaction, isolation or atomic statements are still required to protect read–modify–write logic.

### Exercise 2 — Lost Update in Read–Modify–Write

**Prompt:** `counter = 5`; `T1` and `T2` both read 5 and write 6. What is the final value, and what went wrong if each meant to add 1?

**Solution:** It can end at **6 instead of 7** in schedules permitting both writes; that is a **lost update**. Use relative `UPDATE counter = counter + 1` in the DB with write concurrency controls or CAS/versioning.

### Exercise 3 — Dirty Read

**Prompt:** `T1` updates a score from 60 to 90 without committing. `T2` reads 90, and then `T1` rolls back. Which anomaly hit `T2`?

**Solution:** A **dirty read**, because `T2` read `T1`'s **uncommitted** state.

### Exercise 4 — Non-Repeatable Read

**Prompt:** `T1` reads `price = 100`; `T2` commits `price = 110`; `T1` reads `price` again inside the same transaction and sees 110. What is this?

**Solution:** A **non-repeatable read**: same row, two different committed values observed at different reads within one transaction.

### Exercise 5 — Phantom

**Prompt:** `T1` counts 12 active enrollments; `T2` inserts a new active enrollment and commits; `T1` re-counts and sees 13. Why is this a phantom?

**Solution:** The set of rows matching the predicate changed because a **new matching row appeared**, not merely a column edit inside an existing row.

### Exercise 6 — Read Skew

**Prompt:** `A + B = 100` in every committed state; `T1` transfers money and commits between `T2` reading `A` and reading `B` under `READ COMMITTED`. `T2` computes `110`. Did the DB ever commit a state summing to 110?

**Solution:** **No.** `T2` combined reads from two different snapshots under `READ COMMITTED`—a read skew anomaly.

### Exercise 7 — Write Skew

**Prompt:** Two doctors read the same snapshot showing two doctors on call, and each marks their own row off call. Both commit, leaving zero on call. Name the anomaly.

**Solution:** **Write skew**: both edited distinct rows yet jointly broke a cross-row invariant, possible under snapshot isolation.

### Exercise 8 — Why Is MVCC Insufficient Alone?

**Prompt:** A DB uses MVCC and transactions read stable snapshots. Does that prove every schedule is serializable?

**Solution:** No. **MVCC is a mechanism**; snapshot isolation still permits **write skew**. Verify the actual isolation level, SSI, locking, and constraints.

### Exercise 9 — SQL Standard Levels

**Prompt:** In the classical SQL phenomenon table, what is the lowest level forbidding dirty reads?

**Solution:** **`READ COMMITTED`**. Real implementations may be stronger; PostgreSQL runs `READ UNCOMMITTED` as `READ COMMITTED`.

### Exercise 10 — PostgreSQL `READ UNCOMMITTED`

**Prompt:** Does switching PostgreSQL to `READ UNCOMMITTED` let you read uncommitted changes from concurrent transactions?

**Solution:** **No.** PostgreSQL maps this level to **`READ COMMITTED`**, disallowing dirty reads regardless of the label.

### Exercise 11 — `READ COMMITTED` and Two Queries

**Prompt:** Under PostgreSQL `READ COMMITTED`, `T1` runs two `SELECT`s inside one transaction while `T2` commits between them. Why can the results differ?

**Solution:** PostgreSQL acquires a fresh snapshot **per statement** for plain queries under `READ COMMITTED`, letting `T1` observe two distinct committed points in time.

### Exercise 12 — PostgreSQL `REPEATABLE READ`

**Prompt:** Does PostgreSQL `REPEATABLE READ` exhibit classical simple phantom reads as shown in the old SQL standard table?

**Solution:** No. PostgreSQL `RR` uses a **transaction-level snapshot**, so repeated plain queries will not suddenly see newly committed inserts within that transaction. However, **write skew remains possible**.

### Exercise 13 — `SERIALIZABLE`

**Prompt:** Does `SERIALIZABLE` force the engine to finish `T1` completely before starting `T2`?

**Solution:** **No.** Execution can interleave concurrently as long as committed results match some valid serial order in the model. The DB may block or abort transactions when needed to preserve equivalence.

### Exercise 14 — Precedence Graph

**Prompt:** Conflicts yield edge `T1 -> T2` on `x` and `T2 -> T1` on `y`. Is the schedule conflict-serializable?

**Solution:** **No**, because the precedence graph contains the cycle `T1 <-> T2`.

### Exercise 15 — Predicates and Newly Inserted Rows

**Prompt:** `SELECT ... FOR UPDATE` locks only existing `enrollments` rows. Does that stop concurrent transactions from inserting a new enrollment for the same course across every DB?

**Solution:** **No.** Protection depends on predicate/range/gap locking, engine, and isolation. You may need to lock the parent `course` row, use `SERIALIZABLE`, or redesign invariants.

### Exercise 16 — Atomic Updates

**Prompt:** Stock has `quantity = 1`, and two orders try to buy 1. Why is `UPDATE ... SET quantity = quantity - 1 WHERE quantity >= 1` safer than `SELECT` first?

**Solution:** Condition check and decrement execute **inside one statement**, letting the DB synchronize row-level write conflicts. Only one order decrements 1 to 0; the other updates 0 rows without overselling.

### Exercise 17 — Affected Rows

**Prompt:** `UPDATE ... WHERE version = 7` updates 0 rows. Should the application report "saved successfully"?

**Solution:** No. The row may have changed, disappeared, or failed preconditions. **Re-read and handle the conflict**.

### Exercise 18 — Version Columns

**Prompt:** Two clients read version 3; A commits version 4; B submits `WHERE version = 3`. What happens?

**Solution:** B must not overwrite fresh edits; under CAS, B **updates 0 rows**, triggering a conflict error or merge prompt.

### Exercise 19 — Row Versioning vs. Set Invariants

**Prompt:** Each doctor row has its own `version`, and both edit disjoint rows. Does per-row versioning prevent both going off call?

**Solution:** No. Write skew can still happen because they **do not contend on the same version row**; guard the shared invariant explicitly.

### Exercise 20 — `UNIQUE` Constraints

**Prompt:** Why is `SELECT 1 FROM enrollments WHERE course = ? AND student = ?` followed by `INSERT` insufficient to block duplicates?

**Solution:** Two concurrent transactions can both observe "not found" and then both `INSERT`. Enforce a **`UNIQUE` constraint** in the DB on `(course, student)` and handle conflict errors cleanly.

### Exercise 21 — `CHECK` Constraints

**Prompt:** Does `CHECK (enrolled <= capacity)` guarantee `enrolled = COUNT(enrollments)`?

**Solution:** No. A per-row `CHECK` cannot enforce **cross-table** invariants; maintain synchronization inside shared transactions or redesign.

### Exercise 22 — Single-Seat Enrollment Rollback

**Prompt:** Inside a transaction, `UPDATE` increments `enrolled` from 29 to 30, and then `INSERT` hits a `UNIQUE` violation. What must happen?

**Solution:** **`ROLLBACK` the entire transaction** so the incremented seat count is discarded too. Never commit `UPDATE` and report only the `INSERT` failure.

### Exercise 23 — Multi-Row Money Transfers

**Prompt:** Why must debiting A and crediting B share one transaction when stored in the same DB?

**Solution:** To prevent committing the debit on A before crashing prior to crediting B; **atomicity** binds both mutations as one all-or-nothing unit.

### Exercise 24 — Deadlocks

**Prompt:** `T1` holds `A` waiting for `B`; `T2` holds `B` waiting for `A`. What error is this, and how should it be handled?

**Solution:** A **deadlock**. The DB aborts one transaction; application logic handles the abort, runs bounded full-transaction retries, and reduces recurrence via **consistent lock ordering**.

### Exercise 25 — PostgreSQL `40001`

**Prompt:** PostgreSQL returns SQLSTATE `40001` when committing a `SERIALIZABLE` transaction. Can you retry just `COMMIT` while keeping old query results?

**Solution:** No. You must **re-execute the whole transaction from scratch** against a fresh snapshot under a retry budget, discarding stale decisions.

### Exercise 26 — Unique Violations

**Prompt:** PostgreSQL returns SQLSTATE `23505` on an existing `(student, course)` pair. Should code retry forever?

**Solution:** No. That signals a **domain/uniqueness conflict**; look up state and return "already enrolled" or conflict cleanly without causing a retry storm.

### Exercise 27 — Timeout After `COMMIT`

**Prompt:** The DB committed an enrollment, yet the network dropped the response and the client timed out. Can the client assume the enrollment failed?

**Solution:** **No.** The outcome is **unknown to the client**. Use a stable request ID / idempotency lookup instead of blindly submitting a new request.

### Exercise 28 — Outboxes

**Prompt:** An outbox relay publishes an event and crashes right before marking the outbox row published. Can the event be delivered twice?

**Solution:** **Yes.** Outboxes preserve publish intent rather than eliminating duplicates automatically. Consumers must implement idempotency/deduplication.

### Exercise 29 — SQLite Writers

**Prompt:** Does SQLite WAL allow two writers to mutate the same database file truly simultaneously?

**Solution:** **Not in standard writer models**; WAL expands reader–writer concurrency while typically allowing one writer at a time. Configure appropriate timeouts, retries, and short write transactions.

### Exercise 30 — SQLite `BEGIN IMMEDIATE`

**Prompt:** Why is `BEGIN IMMEDIATE` helpful when a transaction knows upfront it will write?

**Solution:** It claims write access at transaction start, surfacing contention immediately instead of hitting a stale-snapshot upgrade failure mid-transaction. Avoid using it needlessly on read-only queries.

### Exercise 31 — Read Replicas

**Prompt:** The primary commits score 90, yet an API reading a replica sees 70 for several seconds. Is that a dirty read?

**Solution:** Not necessarily. It reflects **replication lag / stale reads**. Apply read-your-writes routing or read from primary when immediate freshness is needed.

### Exercise 32 — ETags and Lost Updates

**Prompt:** A backend verifies `If-Match: "v7"` in RAM and then executes `UPDATE` without `WHERE version = 7`. Is a race still possible?

**Solution:** **Yes.** A concurrent update can advance the version right after the check. Put `WHERE version = 7` directly in the atomic `UPDATE` or guarded transaction.

### Exercise 33 — Lock Contention

**Prompt:** Adding 100 workers where every transaction runs `FOR UPDATE` on the same `course` row: does throughput scale 100x?

**Solution:** No. That single `course` row becomes a **serialization bottleneck**; adding workers simply lengthens queues, lock waits, latency, and timeouts.

### Exercise 34 — Concurrency Testing

**Prompt:** Running a normal test 1,000 times shows zero lost updates. Does that prove the system is serializable?

**Solution:** **No.** Rare interleavings may simply not have triggered. Use forced-schedule barrier tests, formal schedule analysis, and DB-guaranteed enforcement.

### Exercise 35 — Correctness Includes User Acknowledgments

**Prompt:** Two callers both receive "enrolled successfully," yet the DB records one enrollment and `enrolled = 1`. Why is the system still broken?

**Solution:** **One false success confirmation** escaped. System invariants cover the **correspondence between client responses and committed DB state**, not just final counter numbers.

## 44. Common Misconceptions and Anti-Patterns

| Misconception / Anti-Pattern | Risk | Better Understanding & Fix |
| --- | --- | --- |
| "Wrapping in `BEGIN` stops lost updates" | Weak isolation + stale read–modify–write | Use atomic updates, locks/CAS, or `SERIALIZABLE` |
| "Transactions always run one by one" | DBs interleave for concurrency | Distinguish serial schedules from serializable outcomes |
| "`READ COMMITTED` uses one snapshot per TX" | Two `SELECT`s observe different commits | Know statement snapshots vs. transaction snapshots |
| "PostgreSQL `READ UNCOMMITTED` reads dirty" | PostgreSQL runs it as `READ COMMITTED` | Check engine docs rather than trusting names |
| "`REPEATABLE READ` means the same across DBs" | PG snapshots differ from InnoDB gap locks | Specify DBMS, version, and mode |
| "Snapshot isolation = `SERIALIZABLE`" | Write skew breaks cross-row invariants | Use SSI/`SERIALIZABLE` or shared locks/constraints |
| "MVCC eliminates all lock waits" | Writer conflicts and schema locks remain | Analyze write conflicts and long snapshots |
| "`FOR UPDATE` on existing rows blocks inserts" | Predicates/gaps remain unguarded | Use range locks, `SERIALIZABLE`, or parent locks |
| "No dirty reads means zero anomalies" | Non-repeatable, phantom, skew still happen | Match isolation to exact invariants |
| "`SELECT` before `INSERT` prevents duplicates" | Check-then-insert race | Enforce `UNIQUE` constraints inside DB |
| "API version check before `UPDATE` suffices" | TOCTOU race between check and write | Atomic `UPDATE WHERE version = ...` |
| "Per-row OCC guards cross-row rules" | Write skew across disjoint rows | Guard the shared invariant explicitly |
| "Wider locks are always safer and fine" | Severe contention and collapsed TPS | Lock minimal sufficient scope; profile waits |
| "Dropping locks boosts speed acceptably" | Races and silent corruption | Optimize design without sacrificing correctness |
| "Deadlocks imply corrupted data" | DB aborts safely to protect integrity | Retry full transaction under policy |
| "Any error can retry infinitely" | Retry storms and repeated logic bugs | Classify SQLSTATEs, cap retries, use backoff |
| "On `40001`, retry only the failing statement" | Acts on stale snapshot decisions | Restart whole read–decide–write transaction |
| "`UNIQUE` conflicts are always system errors" | Often benign duplicate user retries | Map to clean domain state per contract |
| "Timeout = DB definitely rolled back" | Response may drop after `COMMIT` | Track stable request IDs and look up state |
| "`SERIALIZABLE` rolls back sent emails" | External effects sit outside DB scope | Use outboxes and reconciliation |
| "Outboxes guarantee zero duplicate publishes" | Relay can crash post-publish pre-ACK | Make consumers idempotent |
| "Reading a replica post-commit is always fresh" | Replication lag | Route for read-your-writes / session consistency |
| "SQLite WAL runs parallel multi-writers" | Still one writer at a time per DB file | WAL helps reader–writer concurrency; manage write queues |
| "Bigger connection pools fix slow queries" | Amplifies lock contention and tail latency | Profile queries, indexes, transactions, and locks |
| "No exceptions means everything succeeded" | False ACKs or silent lost updates | Verify invariants and execution histories |
| "One clean test run proves thread safety" | Rare race interleavings stayed hidden | Build deterministic barrier tests and history checks |

## 45. Concurrent Update Design Checklist

Before shipping a write path to production, check:

1. **Business invariants:** what properties must hold across all committed states?
2. **Commit unit:** which statements and tables must update atomically?
3. **Storage scope:** one DB, multiple DBs, message broker, cache, or filesystem?
4. **Idempotency:** can callers resend the request after timeouts or crashes?
5. **Read dependencies:** does read–decide–write depend on concurrently mutable values?
6. **Contended rows:** do writers collide on one row or alter disjoint rows breaking a shared rule?
7. **Predicates:** are there existence checks ("none exist," "at least one," "fewer than N")?
8. **Unique keys:** which business keys need DB `UNIQUE` enforcement?
9. **`CHECK` / `FK`:** which invariants can schema constraints guard directly?
10. **Isolation:** what level is **actually active** on pooled connections?
11. **DBMS semantics:** what exact snapshot/lock rules do your PostgreSQL/MySQL/SQLite versions follow?
12. **Snapshot scope:** do queries see statement snapshots, transaction snapshots, or current reads?
13. **Atomic updates:** can `SELECT` + `UPDATE` become a single conditional `UPDATE ... WHERE`?
14. **OCC:** do version checks inspect affected rows and resolve stale conflicts cleanly?
15. **Pessimistic locks:** is lock scope minimal and hold duration short?
16. **Lock ordering:** do all code paths lock multi-row sets in a consistent order?
17. **Deadlocks:** do handlers abort, roll back, and retry whole transactions within budgets?
18. **Serialization failures:** which SQLSTATEs/exceptions are explicitly classified retryable?
19. **Commit uncertainty:** how do callers verify outcome if connections drop during `COMMIT`?
20. **Side effects:** do emails, queues, and HTTP calls use outboxes and idempotency keys?
21. **Read replicas:** do endpoints require read-your-writes or accept bounded lag?
22. **Caches:** are invalidation/versioning and freshness guarantees well defined?
23. **Connection pools:** are pool caps, queues, and busy policies configured?
24. **Long transactions:** are locks/snapshots ever held across user input or external I/O?
25. **Metrics:** are lock waits, deadlocks, retries, `40001`s, pool queues, and latency monitored?
26. **Schedule tests:** do barrier tests deliberately force lost updates, write skew, and duplicates?
27. **Response fidelity:** do success responses correspond strictly to committed DB truth?
28. **Crash recovery:** do restarts avoid dropping acknowledged work or replaying unguarded side effects?
29. **All write paths:** do admin scripts, batch jobs, and workers obey the same invariants?
30. **Performance verification:** after proving correctness, are throughput and p95/p99 measured under target load?

### Quick Reference Table

| Term | Key Idea |
| --- | --- |
| **Transaction** | Group of DB changes bounded by commit/rollback |
| **Schedule** | Interleaved execution sequence across concurrent transactions |
| **Serial** | Transactions running sequentially without interleaving |
| **Serializable** | Outcome equivalent to a valid serial order per contract |
| **Lost update** | Update silently overwritten using stale reads |
| **Dirty read** | Reading another transaction's uncommitted data |
| **Non-repeatable read** | Re-reading the same row yields a newer committed value |
| **Phantom read** | Set of rows matching a predicate changes mid-transaction |
| **Read skew** | Combining reads from two different snapshots/times |
| **Write skew** | Disjoint-row updates jointly break a shared invariant |
| **MVCC** | Mechanism storing multiple data versions |
| **Snapshot isolation** | Reads consistent snapshots and blocks same-row conflicts; not full serializable |
| **Row lock / `FOR UPDATE`** | Locks specific records across multi-step updates |
| **OCC / version check** | Updates only if the version still matches the read copy |
| **Conditional update** | Evaluates preconditions and mutates in one SQL statement |
| **Unique constraint** | DB-enforced key uniqueness guard |
| **Deadlock** | Cyclic wait where transactions hold locks needed by each other |
| **Serialization failure** | DB abort preventing non-serializable committed history |
| **Idempotency key** | Stable request ID preventing duplicate execution on retry |
| **Transactional outbox** | Recording publish intent atomically inside the DB transaction |
| **Replication lag** | Delay before read replicas reflect primary commits |

## 46. Conclusion

**Concurrent updates** are not merely simultaneous SQL calls—they are the challenge of preserving **data invariants across every permitted execution schedule**. Anomalies such as **lost updates, dirty reads, non-repeatable reads, phantoms, read skew, and write skew** show how individually sensible transactions can corrupt state when interleaved. Analysis begins with read/write schedules, identifying **contended records and cross-row predicates**, before picking controls.

**Isolation levels** define what concurrent behaviors are permitted. `READ COMMITTED` generally provides per-statement committed views; `REPEATABLE READ` and snapshot isolation stabilize reads across transactions yet **do not inherently stop write skew**; `SERIALIZABLE` enforces equivalence to a serial order and may **abort and retry** conflicting transactions. Level names are only starting points: **PostgreSQL, MySQL/InnoDB, SQLite, and distributed stores implement them differently**, so base decisions on your real engine's contract.

To engineer reliable systems: **state invariants explicitly, enforce DB constraints, define tight transaction boundaries, use conditional updates, apply locks or version checks where warranted, and handle deadlocks/serialization failures with bounded full-transaction retries**. Pair that with **idempotency for timeouts, outboxes for external events, and clear replica/cache freshness policies**. Never trade correctness for TPS by weakening isolation or dropping locks without proof.

Across a learning platform, these fundamentals ensure **every seat is allocated fairly, every submission is recorded accurately, and every score updates consistently**, even under heavy parallel requests and workers. **A persistent data system must do more than save changes durably—it must decide accurately which concurrent changes are allowed to coexist.**
