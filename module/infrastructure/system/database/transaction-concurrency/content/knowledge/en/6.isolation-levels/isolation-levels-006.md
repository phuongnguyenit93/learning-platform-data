# Snapshot Isolation in Relation to SQL Levels

## 1. What Is Snapshot Isolation?

**Snapshot isolation (SI)** is a concurrency control mechanism based on multiple versions of data (*Multi-Version Concurrency Control – MVCC*). Each transaction reads data from a **consistent snapshot** at a defined point in time. Uncommitted changes from other transactions do not appear in that snapshot.

Instead of forcing every read operation to wait for writing transactions to finish, the DBMS can store multiple versions of the same row. Reading transactions select the version matching their snapshot; writing transactions create new versions. As a result, multiple transactions can overlap reads and writes without locking all ordinary reads.

Consider an accounts table:

| account_id | owner_name | balance |
| ---: | --- | ---: |
| 101 | An | 1000 |
| 202 | Binh | 500 |

At the moment transaction T1 starts, T1's snapshot has An's balance as 1,000. While T1 remains open, transaction T2 updates An's balance to 1,200 and commits. When T1 reads again, under SI, T1 still sees version 1,000 from its initial snapshot. A new transaction T3 starting after T2 commits can see 1,200.

```text
Time       T1 (snapshot S1)          T2                         T3
-----------------------------------------------------------------------
t1         BEGIN; snapshot S1
t2                                  BEGIN
t3                                  UPDATE balance = 1200
t4                                  COMMIT
t5         SELECT balance -> 1000
t6                                                             BEGIN; S3
t7                                                             SELECT -> 1200
t8         COMMIT
```

T1 does not read T2's change because that change was committed after T1's snapshot S1 was established. T3 started after T2 committed, so T3's snapshot includes the new version.

The core characteristic of SI is **consistency of the read snapshot**. This avoids dirty reads and non-repeatable reads in standard SI implementations. However, SI is not synonymous with the SERIALIZABLE isolation level: some schedules can still break business invariants even though each transaction sees a consistent snapshot.

## 2. How MVCC Creates and Uses Multiple Versions

In a simple single-version model, a row has only one current value. When a writer modifies the row, read and write operations may have to wait for each other because they access the same single version.

MVCC changes that organization. Conceptually, a row can have versions:

```text
X:
  version v1 = 1000  (committed earlier)
  version v2 = 1200  (created and committed by T2)
```

Each snapshot determines which transactions/versions are considered completed and visible. When reading X:

- T1 has a snapshot created before T2 committed, so it selects v1 = 1000.
- T3 has a snapshot after T2 committed, so it selects v2 = 1200.
- A transaction cannot see a version written by another transaction that has not yet committed.

This is a conceptual description. Version storage, transaction IDs, old version cleanup, and visibility rules differ among PostgreSQL, Oracle, SQL Server, MySQL/InnoDB, and other DBMSs.

### 2.1. A Snapshot Is Not a Separate Physical Copy of the Entire Database

A snapshot is usually a **visibility rule** applied to data committed at a given logical point in time, not necessarily a full copy created for every transaction. The DBMS uses metadata and row versions to return a consistent view.

Consequently, long transactions can require old versions to be retained longer. With MVCC, the DBMS must balance the ability to read old snapshots against reclaiming unneeded versions. Long-running read transactions can increase storage, cleanup, and version maintenance pressure.

### 2.2. Uncommitted Changes Remain Invisible

Suppose T1 writes a balance from 1,000 to 700 without committing. T2 opens a snapshot while T1 is uncommitted. T2 reads the previously committed version, 1,000, rather than 700. If T1 commits, T2's existing snapshot normally retains the old view; only a new transaction can see 700.

If T1 rolls back, the uncommitted version never becomes confirmed data. This mechanism prevents dirty reads under snapshot isolation.

## 3. Snapshot Isolation Compared to SQL Isolation Levels

The named isolation levels in SQL commonly include:

- `READ UNCOMMITTED`
- `READ COMMITTED`
- `REPEATABLE READ`
- `SERIALIZABLE`

Snapshot isolation is **an implementation mechanism/property** used by many DBMSs. It is not a distinct named level in the traditional list of four standard SQL levels. A DBMS may implement REPEATABLE READ using snapshot isolation, offer a separate snapshot option, or combine MVCC with locking differently.

| Concept | Goal/Characteristics | Relationship to SI |
| --- | --- | --- |
| READ UNCOMMITTED | May permit reading uncommitted changes in the classic model | Standard SI does not allow dirty reads |
| READ COMMITTED | Each statement reads committed data as of its statement/snapshot time | Snapshots may be refreshed per statement |
| REPEATABLE READ | Maintains a more stable view within a transaction | Some DBMSs implement this using transaction-level snapshots |
| Snapshot isolation | Reads in a transaction use a consistent snapshot; concurrent writes to the same row are usually detected/coordinated | May be used to implement REPEATABLE READ or a dedicated level |
| SERIALIZABLE | Outcomes of committed transactions are equivalent to a serial schedule | Pure SI does not guarantee this yet |

Do not infer behavior from isolation labels alone. Verify the DBMS, storage engine, configuration, and concrete behavior.

### 3.1. SI Is Not READ COMMITTED

Under READ COMMITTED, many systems create a new snapshot for **each statement**. Hence, the same transaction can read an old value in the first statement and a new value in a later statement if another transaction commits in between.

With transaction-level snapshot isolation, the snapshot stays fixed for the scope of the transaction. A subsequent SELECT keeps seeing the old snapshot. This prevents non-repeatable reads for the same data read through the snapshot.

### 3.2. SI Is Not Automatically SERIALIZABLE

SI guarantees a consistent read view and has rules for handling write conflicts. However, if two transactions read the same rows and then write different rows, they may not touch the same row to trigger a write conflict. Both can commit, while the combined outcome violates a business rule.

The classic phenomenon is **write skew**. This is why we must distinguish:
- **Repeatable reads via snapshot**: the same transaction sees a stable view.
- **Serializable execution**: the entire schedule can be arranged into a serial order while preserving valid observations and modifications.

The two goals are related but not equivalent.

## 4. Comparison with Classic Concurrency Phenomena

| Phenomenon | Description | How Standard SI Handles It |
| --- | --- | --- |
| Dirty read | Reading uncommitted changes of another transaction | Prevented |
| Non-repeatable read | Reading the same row twice and seeing different committed values | Prevented by fixed snapshot |
| Phantom read | Re-running a conditional query and the row set changes | Fixed snapshot normally prevents phantoms for snapshot-reading queries |
| Lost update | One transaction's change is overwritten by another | SI mechanisms usually detect same-row write conflicts or fail one transaction; details depend on DBMS and access pattern |
| Write skew | Two transactions read the same condition, write different rows, breaking a shared invariant | Can occur under SI |
| Serialization anomaly | Committed schedule is not equivalent to a serial order | Can occur under SI |

SI can provide stronger behavior than some minimum guarantees of SQL-standard REPEATABLE READ, yet still fails to eliminate every anomaly that SERIALIZABLE must prevent.

## 5. Write Skew: A Key Limitation of Snapshot Isolation

Suppose an on-call shift must always have at least one doctor on call. Table:

| doctor_id | name | on_call |
| ---: | --- | --- |
| 1 | An | TRUE |
| 2 | Binh | TRUE |

Business invariant:

\[
\text{Number of doctors on call} \geq 1
\]

Two transactions run concurrently:

- T1 reads both rows, sees two doctors on call; decides to let An go off call, updating An's row to FALSE.
- T2 also reads the snapshot with two doctors on call; decides to let Binh go off call, updating Binh's row to FALSE.

Each transaction writes only its own separate row. Therefore, they have no direct write conflict on the same row. Under snapshot isolation, both can commit if no extra mechanism protects the invariant. Final result:

| doctor_id | name | on_call |
| ---: | --- | --- |
| 1 | An | FALSE |
| 2 | Binh | FALSE |

No one remains on call, violating the rule.

### 5.1. Dependency Graph

Both transactions read the other's state before updating their own row:

```text
T1 reads Binh's row, then writes An's row
T2 reads An's row,   then writes Binh's row

T1 --RW anti-dependency--> T2
T2 --RW anti-dependency--> T1
```

The two edges form a dependency cycle. Snapshot isolation only controls write conflicts according to its implementation; when transactions write different rows, the RW cycle can go undetected without serializability checking.

### 5.2. Why Locking Only the Written Row May Not Suffice

If T1 locks only An's row and T2 locks only Binh's row, both transactions can still proceed. Locking only the row each transaction intends to modify does not protect the global condition "at least one doctor on call".

This can be addressed using approaches such as:
- Using an aggregate/representative row to serialize shift changes.
- Locking the entire relevant dataset under a consistent strategy.
- Defining an appropriate database constraint if the data model allows it.
- Using SERIALIZABLE isolation so the DBMS detects dangerous dependencies and aborts one transaction.

Which option to choose depends on the data structure and traffic. If using SERIALIZABLE, the application must handle serialization errors by retrying the entire transaction.

## 6. Snapshot Isolation in PostgreSQL

PostgreSQL uses MVCC. Each ordinary read statement observes a snapshot of committed data. How the snapshot is determined depends on the isolation level:

- **READ COMMITTED**: a new snapshot at the start of each statement.
- **REPEATABLE READ**: a stable snapshot across the entire transaction.
- **SERIALIZABLE**: a stable snapshot combined with Serializable Snapshot Isolation (SSI) to track dependencies that could cause serialization anomalies.

PostgreSQL implements REPEATABLE READ based on snapshot isolation. This level prevents dirty reads, non-repeatable reads, and ordinary phantom reads, yet **serialization anomalies can still occur**, including write skew.

PostgreSQL SERIALIZABLE adds detection of dangerous dependencies. When the system cannot guarantee a serial-equivalent schedule, it can abort a transaction with SQLSTATE `40001` (`serialization_failure`). The application must retry the entire transaction.

You can check the default isolation level:

```sql
SHOW default_transaction_isolation;
```

Set the isolation level for a transaction:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
-- Queries and updates use the transaction's snapshot.
COMMIT;
```

Or:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
-- Read, check invariants, and update.
COMMIT;
```

If commit or a statement encounters a serialization error, roll back if the transaction remains in an aborted state and retry **from the start of the transaction**, not just the final statement.

## 7. PostgreSQL Experiment: One Snapshot, Two Connections

This experiment demonstrates that a REPEATABLE READ transaction preserves its older view while another transaction commits an update. It is a concrete example of snapshot-level consistency.

### 7.1. Preparing the Table

Use a PostgreSQL database dedicated to practice. Open two independent `psql` windows connected to the same database. You can confirm two backends with:

```sql
SELECT current_database(), pg_backend_pid();
```

Create the table and data in one session:

```sql
DROP TABLE IF EXISTS public.si_accounts;

CREATE TABLE public.si_accounts (
    account_id INTEGER PRIMARY KEY,
    balance INTEGER NOT NULL
);

INSERT INTO public.si_accounts (account_id, balance)
VALUES (101, 1000), (202, 500);
```

Do not run DROP on data you need to preserve.

### 7.2. Observing a Stable Snapshot

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM public.si_accounts
WHERE account_id = 101;
-- 1000
```

Keep A open. **Session B:**

```sql
BEGIN;

UPDATE public.si_accounts
SET balance = 1200
WHERE account_id = 101;

COMMIT;
```

Return to **Session A**:

```sql
SELECT balance
FROM public.si_accounts
WHERE account_id = 101;
-- Still 1000 in A's snapshot.

COMMIT;
```

Open a new transaction or run a new SELECT after A finishes:

```sql
SELECT balance
FROM public.si_accounts
WHERE account_id = 101;
-- 1200
```

The result shows A maintained the view at its snapshot; new transactions see the subsequently committed version.

### 7.3. Comparing with READ COMMITTED

Reset the balance to 1000, then in A:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM public.si_accounts
WHERE account_id = 101;
-- 1000
```

Keep A open while B updates and commits balance 1200 as above. A reads again:

```sql
SELECT balance
FROM public.si_accounts
WHERE account_id = 101;
-- 1200 under READ COMMITTED.
COMMIT;
```

In PostgreSQL, a READ COMMITTED snapshot is refreshed for each statement. Thus, A can see B's commit on the second SELECT. The difference between the two experiments lies in **when the snapshot is taken**.

## 8. Write Skew Experiment Under REPEATABLE READ

We simulate the rule "at least one person on call". This experiment shows that a stable snapshot does not equate to serializable.

### 8.1. Preparing the On-Call Roster Table

```sql
DROP TABLE IF EXISTS public.doctor_roster;

CREATE TABLE public.doctor_roster (
    doctor_id INTEGER PRIMARY KEY,
    doctor_name TEXT NOT NULL,
    on_call BOOLEAN NOT NULL
);

INSERT INTO public.doctor_roster
VALUES
    (1, 'An', TRUE),
    (2, 'Binh', TRUE);
```

Ensure both doctors are on call before testing.

### 8.2. Running Two Transactions

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM public.doctor_roster
WHERE on_call = TRUE;
-- 2
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM public.doctor_roster
WHERE on_call = TRUE;
-- 2
```

Both rely on the snapshot showing two people on call. A updates An's row:

```sql
-- Session A
UPDATE public.doctor_roster
SET on_call = FALSE
WHERE doctor_id = 1;

COMMIT;
```

B updates Binh's row:

```sql
-- Session B
UPDATE public.doctor_roster
SET on_call = FALSE
WHERE doctor_id = 2;

COMMIT;
```

Because the two transactions write two different rows, PostgreSQL REPEATABLE READ can allow both to commit. Check:

```sql
SELECT doctor_id, doctor_name, on_call
FROM public.doctor_roster
ORDER BY doctor_id;
```

The result can be both `on_call = FALSE`. The business invariant is violated even though each transaction read a stable snapshot.

This is write skew, illustrating a critical limit of SI.

### 8.3. Protecting with SERIALIZABLE

Reset both doctors to `TRUE`, then repeat the procedure but change both transactions to:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
```

Both A and B read the on-call count, then each tries to turn one doctor off call. PostgreSQL SSI tracks the dependencies and can abort one of the two transactions with a serialization error. Do not expect a specific transaction to always be the one aborted; the outcome depends on execution timing and detection order.

The application must handle error `40001`, roll back, and retry the entire transaction. Upon retry, the new transaction reads the winning transaction's committed state and sees only one doctor remaining on call; therefore it no longer satisfies the condition to take the remaining doctor off call.

This experiment illustrates the mechanism. In real applications, design invariant checks inside transactions with bounded retries, backoff, logging, and proper idempotency mechanisms.

## 9. Snapshot Isolation and Lost Updates

Lost update is often described as two transactions reading an old value, computing a new value, and overwriting each other. Some SI variants detect concurrent write conflicts on the same row and abort one transaction. However, you cannot rely on the term "snapshot isolation" to assume all forms of lost updates are prevented in every DBMS or every SQL pattern.

Distinguish:

1. **Two direct writes to the same row while the other transaction is still open**: SI/locking mechanisms may cause the later transaction to wait or fail with a write conflict.
2. **Application reads first, ends the transaction, computes for a long time, and opens another transaction to write an absolute value**: conflicts can occur across two separate transaction boundaries; the new write's snapshot does not automatically know the computation originated from old data.
3. **Writing to different rows while depending on a shared invariant**: this can be write skew rather than a same-row lost update.

To prevent this, use atomic updates based on current values, locking before reading, optimistic versioning, or SERIALIZABLE depending on the business logic.

Example of a balance increment update safer than sending an absolute value:

```sql
UPDATE public.si_accounts
SET balance = balance + 200
WHERE account_id = 101;
```

If a business condition needs to protect multiple rows, a single-row UPDATE alone is not enough; check and lock related data or use SERIALIZABLE.

## 10. Differences Across DBMSs

The term "snapshot isolation" may be used as the name of a specific isolation level, a transaction property, or a description of how a DBMS implements REPEATABLE READ. Read the documentation for your exact DBMS and version.

| DBMS | Related Approach | Points to Watch |
| --- | --- | --- |
| PostgreSQL | MVCC; REPEATABLE READ is snapshot-based; SERIALIZABLE uses SSI | REPEATABLE READ can still allow write skew; SERIALIZABLE can return error 40001 |
| SQL Server | Has READ_COMMITTED_SNAPSHOT and SNAPSHOT isolation options | SNAPSHOT is typically enabled at the database level; distinguish from row-versioning READ COMMITTED |
| Oracle | Consistent reads based on undo and SCN; transactions have read consistency | Isolation naming/mapping differs from the simple four-level model; SERIALIZABLE has specific rules |
| MySQL InnoDB | MVCC for consistent reads; REPEATABLE READ typically uses a transaction read view | Locking reads and consistent reads behave differently; consider gap/next-key locks and configuration |

This table summarizes general outlines and does not replace official documentation for your exact version and engine. In particular, do not copy a PostgreSQL test verbatim to SQL Server or MySQL expecting identical results.

### 10.1. SQL Server: READ COMMITTED SNAPSHOT vs. SNAPSHOT

SQL Server has two easily confused concepts:

- **READ_COMMITTED_SNAPSHOT (RCSI)**: READ COMMITTED uses row versioning so each statement reads a consistent statement-level snapshot.
- **SNAPSHOT isolation**: transactions use a transaction-level snapshot, provided the required database option is enabled.

Both reduce read/write blocking via row versioning, yet differ in snapshot timing and how conflicting updates are detected. Do not treat RCSI and SNAPSHOT as the same mode.

### 10.2. MySQL InnoDB: Consistent Read vs. Locking Read

InnoDB uses MVCC for consistent nonlocking reads. At REPEATABLE READ, consistent reads in a transaction normally share the same read view. However, `SELECT ... FOR UPDATE` or `FOR SHARE` are locking reads that follow locking rules rather than simply reading the same snapshot as an ordinary SELECT.

Therefore, when mixing consistent reads with locking reads, understand precisely which mechanism each statement uses to fetch data. Knowing only that the isolation level is REPEATABLE READ is insufficient to predict every interaction.

## 11. Benefits, Costs, and Operational Considerations

### 11.1. Benefits

- **Reads rarely block writes**: ordinary read queries can view committed versions without waiting on rows currently being updated.
- **Stable view**: transaction-level snapshots allow multiple queries within the same transaction to analyze the same data state.
- **Reporting consistency**: multiple queries can be interpreted against the same snapshot instead of mixing states from multiple points in time.
- **High concurrency support**: reads and writes can overlap more smoothly in suitable workloads.

### 11.2. Costs and Risks

- **Retaining old versions**: long snapshot transactions can delay version reclamation.
- **Write conflicts**: concurrent transactions modifying the same row still must be coordinated; one transaction may wait or fail.
- **Write skew**: a stable snapshot does not guarantee cross-row invariants if transactions write different rows.
- **Retries**: at SERIALIZABLE, some transactions are aborted to preserve a serializable schedule; the application must retry the entire transaction.
- **Memory/storage and cleanup**: MVCC creates versions that must be tracked, potentially increasing vacuum/cleanup or version-store pressure depending on the DBMS.

### 11.3. When Is Snapshot Isolation Useful?

SI suits read-heavy workloads needing consistent results within a transaction and reduced read/write waiting. Examples include multi-query reports needing a shared view, transactions reading substantial data before updating a few rows, or workflows requiring a stable snapshot.

However, if the business logic has cross-row invariants—such as total credit limits, minimum on-call staff, remaining seats, or maximum accepted orders—actively protect those invariants. Consider database constraints, locking a representative row, locking the row set, or SERIALIZABLE.

## 12. Designing Applications When Using Snapshots

### 12.1. Keep Transactions Short

Do not open a transaction, let a user fill out a form for several minutes, and then commit. A long-lived snapshot can hold onto old versions and burden the DBMS. For long user interactions, consider optimistic locking via version numbers instead of keeping transactions and locks open continuously.

### 12.2. Retry the Entire Transaction on Serialization Failure

Logic pattern:

```text
Loop up to a bounded max attempts:
    BEGIN ISOLATION LEVEL SERIALIZABLE
    Read required data
    Check invariants
    Execute updates
    COMMIT

    If serialization failure:
        ROLLBACK if needed
        wait backoff
        re-run from the beginning
    If another error:
        handle by error type or return
```

Do not reuse read results from the previous attempt. A retry must obtain a fresh snapshot, re-read data, and re-evaluate decisions. External side effects outside the transaction, such as sending emails or calling APIs, must be designed separately—for instance using transactional outbox and idempotency—so they are not duplicated when the transaction retries.

### 12.3. Protect Invariants at the Right Scope

If a condition involves a single row, `CHECK`, `UNIQUE`, or conditional updates may suffice. If a condition spans multiple rows, identify the dataset that needs protection. Locking only the individual rows each transaction modifies may be insufficient if two transactions modify different rows while depending on a shared total or condition.

For example, a limit of at most 10 active bookings for an event cannot always be protected by locking only each newly inserted booking row. You may need an event row acting as a counter with a conditional atomic update, or SERIALIZABLE with retries, depending on requirements and design.

## 13. Self-Practice Exercises

### Exercise 1 — How Does a Snapshot Differ from READ COMMITTED?

T1 starts and reads X = 10. T2 changes X = 20 and commits. T1 reads X again.

- In PostgreSQL READ COMMITTED, what does the second read return?
- In PostgreSQL REPEATABLE READ, what does the second read return?
- Why?

### Exercise 2 — Identifying Write Skew

A system requires at least one server to remain in ACTIVE status. T1 and T2 both read two servers as ACTIVE. T1 shuts down server 1; T2 shuts down server 2.

- Do the two transactions write the same row?
- Can snapshot isolation allow both to commit?
- At what scope must the invariant be protected?

### Exercise 3 — Distinguishing SI and SERIALIZABLE

State the similarities and differences between snapshot isolation and serializable execution. Why can a transaction repeatedly read the same values yet the overall schedule still fail to be serializable?

### Exercise 4 — Handling Serialization Failures

A SERIALIZABLE transaction is aborted by PostgreSQL with SQLSTATE 40001. Should the application retry only the final UPDATE or the entire transaction? Why must data be re-read?

## 14. Key Takeaways

Snapshot isolation uses MVCC so each transaction reads a consistent snapshot of committed data. It prevents dirty reads, provides a stable view, and reduces blocking between reads and writes in many workloads. However, a consistent snapshot does not automatically turn an execution schedule into a valid serial order. Write skew is the classic example: transactions read the same condition but write different rows and both commit, violating the business invariant.

When choosing an isolation level, clearly identify the snapshot scope (per statement vs. per transaction), the types of write conflicts detected by the DBMS, invariants spanning multiple rows, and how the application handles retries. PostgreSQL REPEATABLE READ is an implementation based on snapshot isolation; SERIALIZABLE adds dependency detection to protect serializability and may require re-running the entire transaction. SQL level names are a starting point, while actual behavior must be determined for the specific DBMS.
