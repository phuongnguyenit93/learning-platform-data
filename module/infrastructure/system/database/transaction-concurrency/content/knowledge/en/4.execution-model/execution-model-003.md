# Read–Write, Write–Read, and Write–Write Conflicts in the Transaction Execution Model

## 1. Why must we analyze conflicts between operations?

In a multi-user system, two *transactions* can access the same data object before either of them finishes. Interleaving statements improves throughput, yet also raises a critical question: **does the order of reads and writes change the outcome or violate business rules?**

For example, an accounts table currently has a row:

```text
account_id = 101
balance    = 1000
```

Two transactions operate on it concurrently:

- **T1**: reads the balance to decide whether to allow a withdrawal.
- **T2**: updates the balance due to another transfer transaction.

If T1 reads before T2 updates, T1's decision may be based on the old balance. If T2 has written and committed before T1 reads, T1 may see the new value. If both write to the same row, the DBMS must coordinate the updates. These relationships form the foundation of the **operation conflict model** in concurrency control theory.

We must distinguish two meanings that are often conflated:

1. **Conflict in execution schedule theory**: two operations belong to different transactions, access the same data object, and at least one is a write. This definition is used to analyze **ordering constraints** between transactions.
2. **Execution contention**: an operation must wait for a lock, is rejected, or is aborted because of another transaction. This is concrete behavior of a DBMS and isolation level; a theoretical conflict **does not necessarily** cause lock waiting or an error.

A conflict by itself is not yet an error. When T2 updates data and commits, T1 reading the new data is normal and useful. Problems arise when dependency relationships form an invalid ordering, or when the program fails to protect business invariants under concurrency.

## 2. Read, write, and execution schedule notation

We use standard notation from database systems:

| Symbol | Meaning |
| --- | --- |
| `T1`, `T2` | Two distinct transactions |
| `r1(X)` | Transaction T1 reads data object X |
| `w1(X)` | Transaction T1 writes/modifies X |
| `r2(Y)` | Transaction T2 reads Y |
| `c1` | T1 commits |
| `a1` | T1 aborts or rolls back |

An **execution schedule** (denoted S) describes the order of operations from one or more transactions. For example:

```text
T1:   r1(X) ---------------------- w1(Y) --- c1
T2:            r2(Y) --- w2(X) ---------------- c2

S = r1(X), r2(Y), w2(X), w1(Y), c1, c2
```

Left-to-right order is the order in which operations appear in the schedule. One transaction can start earlier yet commit later than another; therefore, looking only at `BEGIN` or `COMMIT` order is not enough to understand interactions between operations.

### 2.1. When are two operations considered conflicting?

In a **single-version schedule** model, two operations `op_i(X)` and `op_j(Y)` conflict when they **simultaneously satisfy three conditions**:

1. They belong to **two different transactions**: `i ≠ j`.
2. They access the **same data object**: `X = Y`.
3. **At least one operation is a write**.

The third condition leads to three conflict types:

| Operation order | Name | Notation | Meaning |
| --- | --- | --- | --- |
| Read first, write later | **Read–Write** (RW) | `r1(X) → w2(X)` | T1 read X before T2 modified X |
| Write first, read later | **Write–Read** (WR) | `w1(X) → r2(X)` | T2 reads X after T1 wrote X in the schedule |
| Write first, write later | **Write–Write** (WW) | `w1(X) → w2(X)` | Both T1 and T2 modify X; the order of writes matters |

The arrow denotes **dependency order in the schedule**, not that the second operation is guaranteed to block.

Two **read–read** operations `r1(X)` and `r2(X)` do not conflict under this definition: swapping two reads does not change data content. Likewise, `r1(X)` and `w2(Y)` do not conflict when `X` and `Y` are two independent objects.

**The scope of object X matters greatly.** X can be a row, a logical record, or an abstract entity in the problem. In real DBMSs, there are also conflicts at the table level, value ranges, indexes, foreign keys, and *predicates* (query conditions). When examining a theoretical row-level example, you must state assumptions about data scope clearly.

### 2.2. Why can swapping two conflicting operations change the result?

Suppose `X = 100`.

- `r1(X); w2(X := 120)`: T1 may read `100`.
- `w2(X := 120); r1(X)`: T1 may read `120` if the new write is visible under the isolation rules.

Swapping the two operations creates a difference in the data T1 uses for computation. For a write–write pair:

- `w1(X := 120); w2(X := 90)`: if both writes take effect and the later write replaces the earlier value, the final X is `90`.
- `w2(X := 90); w1(X := 120)`: the final X is `120`.

That is why conflict analysis cares about the **order** between operations. The examples above use a simple model; in PostgreSQL with MVCC, a read may see an earlier committed version rather than another transaction's uncommitted change.

## 3. Read–Write conflict (RW): reading an old state before someone else changes it

A read–write conflict pair has the form:

```text
T1:  r1(X) ---------------------------
T2:             w2(X) --------- c2

Relation: T1 --RW--> T2
```

T1 reads X; afterward T2 writes X. If T1 uses the value it read to decide a subsequent operation, T1's outcome may no longer align with the newly modified data.

### 3.1. Example: checking inventory before placing an order

Suppose X is the remaining stock quantity, initially `stock = 10`:

1. T1 reads `stock = 10` and decides to accept an order of quantity `8`.
2. T2 completes another order, reducing `stock = 4`.
3. T1 continues relying on the `10` it already read, proceeding to place the order for `8`.

If the program lacks proper checking and updating steps, it can confirm sales exceeding available stock. The pair `r1(stock) → w2(stock)` indicates that **the value T1 used has become stale**; this is one of the conditions that can produce a *check-then-act* bug.

However, T1 reading before T2 updates **does not automatically** corrupt data. If T1 only displays reference information and does not perform further writes or decisions requiring consistency, that change may be completely acceptable.

### 3.2. Relation to non-repeatable read

At PostgreSQL's `READ COMMITTED` level, T1 can run two `SELECT` queries inside the same transaction:

```text
Time         Transaction T1                Transaction T2
   1         BEGIN
   2         SELECT X --> 100
   3                                       BEGIN
   4                                       UPDATE X = 120
   5                                       COMMIT
   6         SELECT X --> 120
   7         COMMIT
```

The second read returns a different value from the first; this is a **non-repeatable read**. The key point is that one transaction read the data, and another transaction committed a change before the next read.

At PostgreSQL's `REPEATABLE READ`, two ordinary `SELECT`s within the same transaction use a consistent snapshot, so this scenario does not naturally show T1 the new value on the second read. Yet a consistent snapshot still **does not mean** the entire execution schedule is equivalent to a serial order for every problem.

### 3.3. RW anti-dependency in MVCC databases

PostgreSQL uses **MVCC** (*Multi-Version Concurrency Control*): reads normally view a consistent data version without blocking writing transactions. When T1 has read an older version of X and T2 creates a new replacement version, this relationship is often called an **RW anti-dependency** in version-dependency graph analysis.

The term *anti-dependency* emphasizes that T1 **did not read T2's write**; instead, T1 read the state **prior to** that change. If T1 proceeds to write other data, multi-sided anti-dependencies can form dependency cycles, contributing to *write skew* or subtler concurrency anomalies.

One point to remember: **ordinary PostgreSQL `SELECT` queries do not acquire exclusive row locks merely for reading**. Therefore, an RW conflict does not necessarily create a lock-wait queue.

## 4. Write–Read conflict (WR): reading the result of a prior write

A write–read conflict pair has the form:

```text
T1:  w1(X) ----------- c1
T2:                         r2(X)

Relation: T1 --WR--> T2
```

T1 writes X; afterward T2 reads X. If T2's read actually observes the version created by T1, we have a **read-from dependency**: T2's result depends on the value T1 produced.

### 4.1. Normal case: reading committed data

For example, T1 deposits `100` into an account, changing the balance from `1000` to `1100`, then commits. T2 later queries the balance and sees `1100`.

This is a **valid and common** WR conflict: subsequent transactions must be able to read data committed by earlier transactions. There is no reason to view every WR as a bug.

### 4.2. Dangerous case: dirty read

Suppose a theoretical schedule allows T2 to see data written by T1 while T1 **has not yet committed**:

```text
T1:  BEGIN --- w1(X := 1100) ---------------- ROLLBACK
T2:                        r2(X) -> 1100 --- continues processing
```

T2 read a value that never became a committed state because T1 rolled back. This phenomenon is called a **dirty read**. If T2 uses `1100` to make a payment decision, the result may be invalid.

In **PostgreSQL**, an ordinary `SELECT` at `READ COMMITTED` will **not** read T1's uncommitted data; it reads the previously committed version. PostgreSQL also treats `READ UNCOMMITTED` effectively like `READ COMMITTED`. Therefore, you cannot reproduce a dirty read using ordinary `SELECT` statements in PostgreSQL and expect T2 to see uncommitted values.

That **does not make WR disappear** from the dependency model. It shows that the DBMS controls which version is permitted to be read. To analyze accurately, you need to know not only the operation order `w1(X) → r2(X)`, but also **which version of X T2 reads** and whether T1 has committed yet.

### 4.3. Dirty read and cascading rollback

In a model that allows dirty reads, if T2 reads an uncommitted value produced by T1, T2 may proceed to compute or write results based on it. When T1 rolls back, T2 may also have to roll back to avoid keeping data dependent on a failed transaction. This chain-reaction undoing is called a **cascading abort**.

Modern transactional DBMSs typically provide mechanisms to prevent dirty reads or restrict unrecoverable schedules via locking rules, MVCC, and isolation. A **recoverable** schedule requires that a transaction that read another transaction's data must not commit before the producing transaction commits; a **cascadeless** schedule provides stronger protection by allowing reads only of data produced by already committed transactions.

## 5. Write–Write conflict (WW): two transactions modifying the same object

A write–write pair has the form:

```text
T1:  w1(X) ------------ c1
T2:       (wait if needed) ----- w2(X) --- c2

Relation: T1 --WW--> T2
```

Two writes to the same object can produce different results depending on order, and the DBMS must decide when the second transaction is permitted to update.

### 5.1. Intuitive example: two balance overwrites

Initially X is a balance of `1000`:

- T1 executes `UPDATE balance = 1200`.
- T2 executes `UPDATE balance = 900`.

If both writes complete, the write that takes effect last determines the final value of X (in this absolute-assignment example). Reversing the order leaves X ending at `1200` or `900`.

In PostgreSQL, two transactions running `UPDATE` on **the same row** normally contend for a row lock. If T1 has not finished, T2 must wait on the lock; after T1 commits, T2 can proceed according to the isolation level and statement predicates, or may hit a conflict error at higher isolation levels.

### 5.2. Lost update: reading stale data then overwriting

**Lost update** is typically a bug arising from both **RW** and **WW** relationships, not a lone WW pair.

Suppose two applications read balance `1000` and compute new values outside SQL:

```text
T1:  read 1000; wants to add 200; computes 1200
T2:  read 1000; wants to subtract 100; computes 900

Actual execution:
T1:  r1(X=1000) -------- w1(X=1200) --- COMMIT
T2:       r2(X=1000) -------------------- w2(X=900) --- COMMIT

Result: 900, whereas applying both +200 and -100 should yield 1100.
```

T2 writes `900` computed from old data, so the effect of T1's `+200` is overwritten. Having the DBMS grant locks sequentially to the two `UPDATE` statements **does not automatically fix a formula the application already miscomputed from a stale snapshot**.

A simple fix for single-row addition/subtraction is to **update relative to the current value in the same SQL statement**:

```sql
UPDATE accounts
SET balance = balance + 200
WHERE account_id = 101;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101
  AND balance >= 100;
```

When both `UPDATE` statements run concurrently under PostgreSQL `READ COMMITTED`, the DBMS uses locking and current-row update rules, so addition/subtraction does not overwrite with an absolute value computed from a stale balance. For more complex requirements, you can use `SELECT ... FOR UPDATE`, version checks, or an appropriate isolation level.

### 5.3. WW does not equal deadlock

If T1 holds a lock on X and T2 needs to write X, T2 normally **waits**. This is ordinary lock contention, not necessarily a deadlock.

A **deadlock** requires a **wait cycle**. For example:

```text
T1 has locked account A, wants to lock B.
T2 has locked account B, wants to lock A.

T1 waits for T2 to release B
T2 waits for T1 to release A
           -> wait cycle
```

PostgreSQL has deadlock detection and aborts one of the transactions to break the wait cycle. Business workflows usually reduce this risk by acquiring multi-row locks in a consistent order, keeping transactions short, and implementing retry logic on deadlock.

## 6. Quick comparison of the three conflict types

| Aspect | RW: `r1(X) → w2(X)` | WR: `w1(X) → r2(X)` | WW: `w1(X) → w2(X)` |
| --- | --- | --- | --- |
| Earlier operation | Read | Write | Write |
| Later operation | Write | Read | Write |
| Key question | Is the data T1 read still valid when T2 modifies it? | Which version created by T1 does T2 see, and has T1 committed? | Who updates X first and which version is kept? |
| Typical risk | Decisions based on stale values, non-repeatable read, write skew | Dirty read if permitted; depending on an uncommitted transaction | Lock waits, overwriting with stale values, lost update, deadlock with multiple locks |
| In standard PostgreSQL | `SELECT` normally does not block `UPDATE` | `SELECT` does not read uncommitted changes | Two `UPDATE`s on the same row are coordinated via locks |
| Common mitigation | Locking reads, conditional updates, version checks, serializable | Disallowing dirty reads, controlling isolation level and commit timing | Atomic updates, ordered locking, optimistic locking, retry |

The “Typical risk” column lists phenomena that **may be related**; it does not mean a pair matching the notation will always trigger that phenomenon. Whether a bug occurs depends on how the application uses the read value, the order of other operations, commit/rollback, and the isolation level.

## 7. Conflict graph and serialization order

A stronger tool than the three-conflict-type table is building a **precedence graph** (also called a *conflict graph*) from the entire schedule.

### 7.1. How to build the graph

- Each transaction is a **vertex**.
- If two conflicting operations exist and `Ti`'s operation precedes `Tj`'s operation, draw a **directed edge** `Ti → Tj`.
- Multiple reasons may create an edge between the same pair of transactions, but a single directed edge suffices to represent the ordering constraint.
- If the graph **has no cycles**, the schedule is **conflict-serializable** in the classic single-version model; transactions can be ordered topologically to form a serial schedule equivalent with respect to conflicting operation pairs.
- If the graph **has a cycle**, no serial order exists that preserves **all** conflicting ordering relationships of that schedule; the schedule is not conflict-serializable.

### 7.2. Example without a cycle

Consider the schedule:

```text
S1 = r1(X), w1(X), c1, r2(X), w2(X), c2
```

We have:

- `w1(X) → r2(X)`: edge `T1 → T2` of type WR.
- `r1(X) → w2(X)`: edge `T1 → T2` of type RW.
- `w1(X) → w2(X)`: edge `T1 → T2` of type WW.

Graph:

```text
  +----+      WR, RW, WW      +----+
  | T1 | ------------------> | T2 |
  +----+                     +----+
```

There is only an edge from T1 to T2, so there is no cycle. The serial order `T1` then `T2` matches schedule S1.

### 7.3. Example with a cycle: each transaction reads and modifies a different row

Suppose X and Y represent two rows or two interrelated business conditions. Consider the schedule:

```text
S2 = r1(X), r1(Y), r2(X), r2(Y), w1(X), w2(Y), c1, c2
```

Notable edge-creating pairs:

1. `r2(X) → w1(X)` creates **`T2 → T1`** of type RW.
2. `r1(Y) → w2(Y)` creates **`T1 → T2`** of type RW.

Graph:

```text
                    r1(Y) -> w2(Y)
              +-------------------------+
              |                         v
            +----+                    +----+
            | T1 |                    | T2 |
            +----+                    +----+
              ^                         |
              +-------------------------+
                    r2(X) -> w1(X)
```

There is a cycle `T1 → T2 → T1`, so the schedule is **not conflict-serializable**. Notably, **T1 writes X and T2 writes Y**, with no WW on the same row. Two RW relationships were enough to create a cycle.

### 7.4. Connection to write skew

Consider a system that always requires at least one doctor on duty. There are two rows:

| Doctor | On duty |
| --- | --- |
| An | Yes |
| Binh | Yes |

T1 reads both rows, sees 2 doctors on duty, and takes **An** off duty. T2 also reads both rows, sees 2 doctors on duty, and takes **Binh** off duty. If each transaction relies on a snapshot prior to the other's change, both can commit because each updates a different row. Eventually **no doctor remains on duty**, violating the business rule.

Dependencies:

- T1 read Binh's row before T2 updated Binh's row: `T1 → T2` (RW).
- T2 read An's row before T1 updated An's row: `T2 → T1` (RW).

This is a form of **write skew**. It illustrates why checking only WW conflicts on **the same row** is insufficient to protect invariants **spanning multiple rows**.

In PostgreSQL, such a situation can occur under `REPEATABLE READ` (implemented with snapshot isolation). `SERIALIZABLE` uses additional mechanisms to detect dangerous dependency structures and can abort a transaction with a retryable error, ensuring results equivalent to serial execution for committed transactions.

> **Model limitation:** The classic conflict graph above examines read/write operations on a single object X in a single-version schedule. With MVCC, each read binds to a **specific version**, and serializability analysis must consider *read-from* relations, write version order, and RW anti-dependencies. You should not assume PostgreSQL literally builds a graph directly from SQL text identical to this example or aborts a transaction whenever it sees a single RW pair.

## 8. Hands-on PostgreSQL lab with two independent sessions

These experiments let you observe how conflicts are handled by the DBMS. They differ in **operation order**, so finish one experiment completely before starting the next.

### 8.1. Preparing the database and two connections

If PostgreSQL is already installed, you can use any practice database. To create an isolated environment with Docker (with Docker Desktop or Docker Engine running):

```powershell
docker run --name conflict-schedule-lab -e POSTGRES_USER=lab_user -e POSTGRES_PASSWORD=lab_password -e POSTGRES_DB=conflict_lab -p 127.0.0.1:55434:5432 -d postgres:16
```

Verify PostgreSQL is ready:

```powershell
docker exec conflict-schedule-lab pg_isready -U lab_user -d conflict_lab
```

Open **Terminal A** and **Terminal B**, running separately in each window:

```powershell
docker exec -it conflict-schedule-lab psql -X -U lab_user -d conflict_lab
```

In each `psql` session, confirm you are connected to the same database and have two distinct backend connections:

```sql
SELECT current_database(), pg_backend_pid();
SHOW default_transaction_isolation;
```

The database name must match, and `pg_backend_pid()` must differ. The following experiments assume the default level is `READ COMMITTED`; if not, use `BEGIN ISOLATION LEVEL READ COMMITTED;` instead of `BEGIN;`.

In **Session A**, create the data:

```sql
DROP TABLE IF EXISTS public.conflict_accounts;

CREATE TABLE public.conflict_accounts (
    account_id INTEGER PRIMARY KEY,
    balance INTEGER NOT NULL CHECK (balance >= 0)
);

INSERT INTO public.conflict_accounts (account_id, balance)
VALUES (101, 1000), (202, 500);
```

`DROP TABLE` is only for the practice database. Both sessions use the same `public.conflict_accounts` table.

To reset balances before each experiment, run this **only when both sessions have committed or rolled back all open transactions**:

```sql
UPDATE public.conflict_accounts
SET balance = CASE account_id
    WHEN 101 THEN 1000
    WHEN 202 THEN 500
END
WHERE account_id IN (101, 202);
```

### 8.2. WR experiment: Session B reads after A writes and commits

**Session A**:

```sql
BEGIN;

UPDATE public.conflict_accounts
SET balance = balance + 200
WHERE account_id = 101
RETURNING balance;
-- Result in A: 1200. Do not COMMIT yet.
```

**Session B**, while A has not committed:

```sql
SELECT balance
FROM public.conflict_accounts
WHERE account_id = 101;
-- Expected: 1000, because uncommitted changes are not read.
```

Back in **Session A**:

```sql
COMMIT;
```

Now **Session B** runs again:

```sql
SELECT balance
FROM public.conflict_accounts
WHERE account_id = 101;
-- Expected: 1200.
```

**Observation:** B read the old version while A's transaction was still open; after A committed, a new `SELECT` read version `1200`. The WR relationship matters on the second read: T2 saw the value written by T1. This scenario also shows that **WR does not inherently mean dirty read**.

### 8.3. RW experiment: B modifies data after A's first read

Reset data to `1000 / 500`.

**Session A**:

```sql
BEGIN;

SELECT balance
FROM public.conflict_accounts
WHERE account_id = 101;
-- Result: 1000.
```

**Session B**:

```sql
BEGIN;

UPDATE public.conflict_accounts
SET balance = balance - 100
WHERE account_id = 101;

COMMIT;
```

**Session A**, still in the same open transaction:

```sql
SELECT balance
FROM public.conflict_accounts
WHERE account_id = 101;
-- Under READ COMMITTED: 900.

ROLLBACK;
```

**Observation:** `rA(X=1000)` occurred before `wB(X=900)`. Two reads in transaction A returned different results because B committed in between. This manifests RW and non-repeatable read under `READ COMMITTED`.

A uses `ROLLBACK` to end its open transaction; since A made no changes, rolling back **does not undo** the `100` deduction that B already committed.

### 8.4. WW experiment: two sessions update the same row

Reset data to `1000 / 500`.

**Session A**:

```sql
BEGIN;

UPDATE public.conflict_accounts
SET balance = balance + 200
WHERE account_id = 101
RETURNING balance;
-- A sees 1200. Keep the transaction open.
```

**Session B**:

```sql
BEGIN;

UPDATE public.conflict_accounts
SET balance = balance - 100
WHERE account_id = 101
RETURNING balance;
```

The `UPDATE` in B **waits** because A holds the update lock on row 101. While B is waiting, switch to **Session A** and run:

```sql
COMMIT;
```

B resumes processing; under PostgreSQL `READ COMMITTED`, subtracting `100` applies to the row value after A committed, so `RETURNING` in B is expected to return `1100`. Finish **Session B**:

```sql
COMMIT;

SELECT balance
FROM public.conflict_accounts
WHERE account_id = 101;
-- Expected: 1100.
```

**Observation:** there is a WW relationship and lock waiting, yet both proper arithmetic updates are preserved. No update is lost in this schedule. The experiment is designed for B to **wait**; if you want to bound the wait time on your own machine, you can set `SET LOCAL lock_timeout = '10s';` after `BEGIN` in B. If a timeout triggers an error, run `ROLLBACK;` in B and repeat in order.

You can observe the waiting process while B is still blocked. In **Session A**, before `COMMIT`, run:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid();
```

If B is waiting on a lock, `wait_event_type` may be `Lock`; `blocking_pids` will include Session A's PID. Monitoring data changes over time, so do not rely on a fixed PID value.

### 8.5. Lost update experiment from computing a new value from an old read

Reset data to `1000 / 500`.

**Session A**:

```sql
BEGIN;
SELECT balance FROM public.conflict_accounts WHERE account_id = 101;
-- 1000, A's application computes 1000 + 200 = 1200.
```

**Session B**:

```sql
BEGIN;
SELECT balance FROM public.conflict_accounts WHERE account_id = 101;
-- 1000, B's application computes 1000 - 100 = 900.
```

**Session A**:

```sql
UPDATE public.conflict_accounts
SET balance = 1200
WHERE account_id = 101;

COMMIT;
```

**Session B**, using the `900` computed earlier:

```sql
UPDATE public.conflict_accounts
SET balance = 900
WHERE account_id = 101;

COMMIT;
```

Check the balance:

```sql
SELECT balance
FROM public.conflict_accounts
WHERE account_id = 101;
-- Result: 900.
```

Adding `200` and subtracting `100` should have brought `1000` to `1100`. The value `900` shows A's result was overwritten because B used an **absolute value computed from a stale read**. This example distinguishes **WW lock waiting** from solving **RW stale reads** at the application layer.

## 9. How do MVCC, locking, and isolation change behavior?

Conflict theory answers **which operations depend on order**. DBMS concurrency control mechanisms answer **how operations are executed safely**.

### 9.1. Exclusive and shared locks

In classic locking models:

- **Shared lock (S)** allows multiple readers while blocking corresponding writes.
- **Exclusive lock (X)** protects write operations and is incompatible with conflicting locks.

**Strict two-phase locking (strict 2PL)** holds write locks until the transaction ends, preventing many faulty schedules and aiding recovery; exact variants and lock scopes depend on the DBMS.

PostgreSQL uses **MVCC** combined with several lock types. Ordinary `SELECT` at `READ COMMITTED` does not hold row locks that exclude `UPDATE`, whereas `SELECT ... FOR UPDATE` actively acquires row locks to synchronize check-then-modify flows. Do not infer from textbook shared-lock concepts that every PostgreSQL `SELECT` blocks `UPDATE`.

### 9.2. MVCC snapshots and the three dependency types

In a multi-version DBMS:

- **WR dependency** typically describes T2 **reading the exact version** created and committed by T1, although statement timing and snapshot visibility determine whether T2 sees it.
- **WW dependency** reflects the version order written by two transactions to the same object; writers normally must coordinate or detect conflicting updates.
- **RW anti-dependency** indicates T1 read a version **older than the version** created by T2. It can exist even when T1 and T2 never wait on locks for each other.

Because multiple versions exist, the notation `w1(X) → r2(X)` in a simple schedule is no longer enough to conclude T2 read T1's value. You must specify **which data version is read** and **snapshot visibility rules**.

### 9.3. Comparing PostgreSQL isolation levels

| Isolation level | Implications for the three conflict types |
| --- | --- |
| `READ COMMITTED` | Each statement sees a snapshot of data committed as of statement start; no dirty reads. Two `SELECT`s can see different values; `UPDATE`s on the same row are synchronized by locks. |
| `REPEATABLE READ` | Uses a consistent snapshot across the entire transaction per PostgreSQL's implementation; no non-repeatable reads. Attempting to update a row already modified by a concurrent transaction after the snapshot can raise a serialization error; write skew across different rows can still occur. |
| `SERIALIZABLE` | Produces behavior equivalent to some serial order for committed transactions. PostgreSQL uses Serializable Snapshot Isolation (SSI) to detect dangerous dependency structures, and may abort a transaction requiring a full retry. |

Example of setting the isolation level when starting a transaction:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
-- Read, check conditions, and update data.
COMMIT;
```

You must catch SQLSTATE `40001` and **retry the entire transaction from the beginning**, because information read during the earlier attempt may no longer be valid. For deadlock errors (SQLSTATE `40P01`), the aborted transaction should also be considered for safe retry. Never retry by re-running only the final `UPDATE` statement while skipping earlier business-condition checks.

### 9.4. Phantoms and predicate-based conflicts

A statement such as:

```sql
SELECT COUNT(*)
FROM reservations
WHERE room_id = 7
  AND status = 'ACTIVE';
```

reads **the set of rows matching a predicate**, not just one fixed row. If another transaction inserts a new reservation matching the condition, a later query may return a larger count. This is an example of a **phantom read** at isolation levels that allow it.

If we represent conflicts solely as `r1(X)` and `w2(X)` on already existing rows, we miss how a new `INSERT` alters the result of a conditional query. Therefore, serializable isolation mechanisms must consider **range/predicate** relationships in addition to individual rows.

## 10. Choosing a handling technique by conflict type

Not every system needs `SERIALIZABLE` for every statement. The right solution depends on business invariants, contention frequency, wait costs, and retry capability.

| Scenario | Typically appropriate technique | Key considerations |
| --- | --- | --- |
| Displaying committed balance | Ordinary `SELECT` | Balance may change after display; avoid using displayed values as later decision conditions |
| Deducting balance if funds suffice | `UPDATE ... SET balance = balance - :amount WHERE balance >= :amount` | Check exact updated row count; roll back if insufficient funds |
| Checking multiple conditions then updating a few rows | `SELECT ... FOR UPDATE` on the rows to protect | Choose lock scope and lock ordering carefully; avoid holding locks too long |
| User edits a record from a form loaded much earlier | **Optimistic locking** with a `version` column | `UPDATE ... WHERE version = :expectedVersion`, check updated row count |
| Two transactions edit different rows sharing an invariant | Constraints, appropriate locking, or `SERIALIZABLE` | Locking only the written rows may not prevent write skew; retries may be needed |
| Multiple accounts must be locked for a transfer | Acquire locks in a consistent account-ID order | Reduces deadlock risk; verify all accounts and sufficient balances |
| High-contention workloads | Shorten transaction duration, narrow lock scope, choose appropriate partitioning | Must preserve business correctness |

### 10.1. Example conditional update to avoid decisions from a stale balance

```sql
BEGIN;

UPDATE public.conflict_accounts
SET balance = balance - 300
WHERE account_id = 101
  AND balance >= 300
RETURNING account_id, balance;

-- Proceed only if UPDATE matched exactly 1 row.
UPDATE public.conflict_accounts
SET balance = balance + 300
WHERE account_id = 202
RETURNING account_id, balance;

-- COMMIT only if both operations are valid and the target account exists.
COMMIT;
```

This snippet illustrates the **happy path**. If the first statement updates 0 rows or the second fails to find the target account, the application must `ROLLBACK`, never `COMMIT`. Otherwise, an atomic transaction can still carry out **incorrect business logic**.

### 10.2. Optimistic locking with a version column

Add a `version` column to the application schema (this is a structural example, not a required command for the earlier lab exercises):

```sql
ALTER TABLE public.conflict_accounts
ADD COLUMN version INTEGER NOT NULL DEFAULT 0;
```

The application reads `balance` and `version` together, e.g., receiving `balance=1000, version=0`. When updating:

```sql
UPDATE public.conflict_accounts
SET balance = 1200,
    version = version + 1
WHERE account_id = 101
  AND version = 0
RETURNING version;
```

If another transaction already updated the row and incremented the version, the statement above affects **0 rows**. The application must detect the conflict, re-read the data, recompute, and take appropriate action instead of overwriting unconditionally. This approach works well for edit forms, state updates, or workflows where holding long locks is undesirable.

## 11. Common misconceptions

**“Whenever two transactions access the same row, there is a conflict.”**  
Not necessarily. Two **read-only** operations on the same row do not conflict in the basic read/write model. At least one operation must be a write, and they must belong to different transactions.

**“Conflict means deadlock or data corruption.”**  
No. A conflict is an operation ordering relationship. A deadlock is a **resource wait** cycle, while data corruption depends on business logic and the execution schedule. A schedule with many conflict edges can still be conflict-serializable.

**“If no statement is waiting, there is definitely no conflict.”**  
No. Ordinary `SELECT` statements in PostgreSQL can read an older version while another transaction is writing. An RW anti-dependency can exist without direct lock waiting.

**“Just avoiding WW eliminates all concurrency bugs.”**  
No. Write skew can happen when each transaction **writes a different row** while reading data tied to a shared invariant. Two RW edges can form a cycle even without any WW on the same row.

**“Using transactions means every transaction automatically runs as if serial.”**  
No. `BEGIN` and `COMMIT` define transaction boundaries; isolation levels and synchronization techniques determine which concurrency phenomena are allowed. Atomicity alone does not make every schedule serializable.

**“Two reads returning different values proves a dirty read occurred.”**  
No. Two reads at `READ COMMITTED` can differ because another transaction **committed** a change between the two statements. That is a non-repeatable read, distinct from a dirty read which reads **uncommitted** data.

**“A single RW edge in the graph guarantees PostgreSQL will raise a serialization error.”**  
No. PostgreSQL `SERIALIZABLE` evaluates dependency structures across multiple operations/transactions and execution conditions. A single RW pair alone is not enough to conclude a transaction must abort.

## 12. Practice exercises on analyzing execution schedules

The exercises below use the single-version schedule model. Mark conflicting pairs, draw dependency edges, and determine whether any cycles exist.

### Exercise 1. Three transactions in one direction only

```text
S = r1(X), w1(X), r2(X), w2(Y), r3(Y), c1, c2, c3
```

Key pairs:

- `w1(X) → r2(X)`: WR, edge `T1 → T2`.
- `w2(Y) → r3(Y)`: WR, edge `T2 → T3`.

The graph `T1 → T2 → T3` has no cycles; the schedule is **conflict-serializable** in the order `T1, T2, T3`.

### Exercise 2. Two RW edges forming a cycle

```text
S = r1(X), r2(Y), w1(Y), w2(X), c1, c2
```

- `r1(X) → w2(X)`: RW, `T1 → T2`.
- `r2(Y) → w1(Y)`: RW, `T2 → T1`.

The graph has a cycle, so the schedule is **not conflict-serializable**. There are never two writes to the same row, yet a bidirectional dependency exists.

### Exercise 3. Non-conflicting operations

```text
S = r1(X), r2(X), w1(Y), r2(Z), c1, c2
```

The two reads `r1(X)` and `r2(X)` do not conflict. `w1(Y)` and `r2(Z)` also do not conflict because they touch different objects. Assuming X, Y, and Z are independent as stated, there are no conflict edges between the two transactions. This reminds us that **two transactions interleaving do not automatically create a dependency**.

### Exercise 4. WW present without a cycle

```text
S = w1(X), w2(X), r2(Y), c1, c2
```

There is `w1(X) → w2(X)`: WW, `T1 → T2`. With only this edge, the graph has no cycle. The schedule is conflict-serializable in the order `T1 → T2` for the given operations. However, a theoretical schedule with WW does not specify whether the DBMS allows dirty writes or what recovery looks like if a transaction aborts; that is a separate issue from **conflict-serializability**.

### Exercise 5. Classifying practical scenarios

For each event, state the primary conflict type and potential risk:

| Scenario | Analysis |
| --- | --- |
| T1 reads inventory `10`; T2 reduces it to `4`; T1 uses `10` to accept a new order | RW, risk of making a decision based on stale data |
| T1 updates a price and commits; T2 reads the new price | WR, valid dependency on a committed write |
| T1 writes an uncommitted balance; T2 is allowed to read that balance immediately | WR accompanied by a **dirty read** in a system permitting dirty reads |
| Two sessions both update the same balance row | WW; requires coordination, may block waiting for a lock |
| T1 and T2 both read the entire on-call roster, each taking a different person off duty | Bidirectional RW anti-dependencies that can lead to **write skew** |

## 13. Method for reading any execution schedule

When encountering a new schedule, analyze it in this order:

1. **List the transactions** and mark each read/write operation, the accessed object X/Y, and commit or rollback.
2. **Filter conflicting pairs**: two different transactions, the same object, and at least one write operation.
3. **Determine direction by order**: whichever operation comes first creates an edge from its transaction to the transaction of the later operation.
4. **Label each edge RW, WR, or WW** to clarify the nature of the dependency.
5. **Draw the graph** and check for cycles if the problem asks about conflict-serializability.
6. **Cross-check DBMS mechanisms**: is MVCC used, which version does each read see, what is the isolation level, which locks are held, and are there retryable errors?
7. **Cross-check business invariants**: a schedule looking valid in terms of operations is not enough; does the outcome preserve balances, inventory, reservations, and business rules?

In summary, an **RW** conflict indicates one transaction read before another transaction's change; **WR** indicates a read follows a write; and **WW** indicates two writes contending for order on the same data. These three relationship types are the building blocks for constructing dependency graphs, distinguishing serializable schedules, explaining concurrency phenomena, and selecting appropriate data-protection techniques in a real DBMS.
