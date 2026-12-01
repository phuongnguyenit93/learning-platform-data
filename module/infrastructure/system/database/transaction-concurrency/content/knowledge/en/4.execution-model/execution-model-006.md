# Distinguishing Start Order, Completion Order, and Equivalent Serial Order

In a database system handling many concurrent requests, these three questions **do not mean the same thing**:

1. **Which transaction started first?**
2. **Which transaction finished first?**
3. **If the execution schedule is serializable, which transaction comes first in an equivalent serial schedule?**

A transaction can start early and finish late yet still sit **earlier** in an equivalent serial schedule. Conversely, there are cases where it starts early and finishes early yet sits **after** the other transaction in the equivalent serial order. Some schedules allow **multiple** equivalent serial orders, or **none** at all.

This is a core distinction of the **Execution Model** chapter in **Database Transaction Concurrency**: wall-clock order describes *when* a transaction enters and exits the system; equivalent serial order describes *which serial order of transactions can explain the observed read/write results*.

## 1. Concepts before reading execution schedules

### 1.1 Transactions and execution schedules

A transaction is a unit consisting of a sequence of operations on data, for example:

```text
T1:
  BEGIN
  READ X
  WRITE Y
  COMMIT

T2:
  BEGIN
  WRITE X
  COMMIT
```

Within each transaction, the internal order of operations is preserved. When two transactions run concurrently, the DB's scheduler and concurrency mechanisms may **interleave** the operations of T1 and T2.

We call that interleaved sequence an **execution schedule** (*schedule* or *history*, depending on theoretical context). For a completed schedule, we can observe which values were read, which values were written, and which transactions committed or aborted.

A **serial schedule** runs all of T1 and only then T2, or vice versa. A **non-serial** schedule has T1 and T2's operations interleaved. A non-serial schedule **can still be correct** if it is equivalent to a serial schedule under an appropriate criterion.

### 1.2 Notation used in this lesson

| Symbol | How to read it |
| --- | --- |
| `b₁` | T1 begins; corresponds to a `BEGIN` milestone in the simple model |
| `r₁(X)=0` | T1 reads X and receives value 0 |
| `w₁(X←1)` | T1 writes value 1 to X |
| `c₁` | T1 commits successfully |
| `a₁` | T1 aborts/rolls back |
| `T1 → T2` | Directed relation “T1 must precede T2” in the dependency graph or serial order under consideration |
| `X=0, Y=0` | Initial data state of the example |

The subscript is a **transaction ID**, not start order, commit order, or data version rank. Names T1 and T2 serve only to distinguish two flows.

**Convention:** in the initial examples, “complete” means the transaction **committed successfully** at the DB. When a transaction rolls back, the ending symbol is `aᵢ`. In real systems, the moment the DB commits successfully and the moment the application/client **receives the response** can differ due to network latency, timeouts, or dropped connections; always clarify which milestone is being measured before comparing order.

### 1.3 Three ordering relationships

**Start order:** T1 starts before T2 if milestone `b₁` appears before `b₂` on the chosen timeline.

**Completion order:** T1 completes before T2 if T1's designated commit/abort event occurs before T2's ending event. For successful transactions, this can specifically be called **commit order**.

**Equivalent serial order (or serialization order):** an ordering that runs all transactions serially and produces **observations consistent** with the actual schedule. What counts as “consistent” must be tied to an equivalence criterion, such as *conflict equivalence*, *view equivalence*, or the DB's serializability model.

This order is a **logical conclusion about data dependencies**; it is not necessarily the order stored in a column, transaction ID numbers, `BEGIN` timestamps, or `COMMIT` order.

| Question | Based on what evidence? | Can it be inferred from names T1/T2? |
| --- | --- | --- |
| Who started first? | Start/admission timestamp | No |
| Who finished first? | Actual completion/commit timestamp | No |
| Who must come first when serialized? | Read values, write order, conflicts, and schedule constraints | No |
| Is there a unique serial order? | Dependency graph/relations among transactions | No; there may be multiple |

## 2. Why are the three orders easily confused?

When running a single request at a time, we usually see:

```text
b1 → ...all work of T1... → c1
b2 → ...all work of T2... → c2
```

In this simple serial schedule, start order, completion order, and the schedule's own order are all **T1 then T2**. Observing this pattern by habit leads learners to mistakenly assume the three orders always coincide.

However, when transactions overlap, we can have:

```text
Time ────────────────────────────────────────────────────────>

T1:  BEGIN ───── READ X ───────────────── WRITE Y ── COMMIT
T2:             BEGIN ── WRITE X ── COMMIT

Start: T1 → T2
Completion: T2 → T1
Read/write dependencies: must analyze; do not guess by looking at the clock
```

T1 is still active when T2 finishes. From the diagram above, there is **not enough information** to conclude an equivalent serial order without knowing what value T1 read and which data items the transactions read/wrote.

There are three fundamental reasons:

- **Time overlap:** the DB can switch between transactions and let a short transaction finish before a long transaction that started earlier.
- **Locking and snapshot mechanisms:** a transaction's read may observe a different version from another transaction. Transaction start time is not necessarily snapshot creation time, depending on the DBMS and isolation level.
- **Behavioral equivalence:** a serial order must explain **read values and final results**; the times an application calls start or receives `COMMIT` cannot prove that on their own.

## 3. Example A — T1 starts first, T2 finishes first, yet equivalent serial order is T1 → T2

Suppose the initial state is:

```text
X = 0
Y = 0
```

T1 needs to read X then write Y; T2 needs to modify X.

| Chronological order | T1 | T2 | Observation |
| --- | --- | --- | --- |
| 1 | `b₁` | | T1 starts |
| 2 | `r₁(X)=0` | | T1 reads old X |
| 3 | | `b₂` | T2 starts |
| 4 | | `w₂(X←1)` | T2 modifies X |
| 5 | | `c₂` | T2 commits first |
| 6 | `w₁(Y←1)` | | T1 modifies Y |
| 7 | `c₁` | | T1 commits later |

Compact schedule:

```text
b1  r1(X)=0  b2  w2(X←1)  c2  w1(Y←1)  c1
```

Three orders:

- **Start:** T1 before T2.
- **Completion:** T2 before T1.
- **Equivalent serial order:** **T1 before T2**.

**Why?** T1 read X as 0 before T2 wrote X as 1. If all of T2 ran before T1, T1 would read X as 1, failing to reproduce the read result that actually occurred. Conversely, if all of T1 runs before T2:

```text
T1: r1(X)=0; w1(Y←1); c1
T2: w2(X←1); c2
```

then T1 still reads X as 0 and the final state remains `X=1, Y=1`.

T2 committing first **does not mean** T2 must come first in the equivalent serial schedule. T1 has a **read–write dependency** toward T2: T1 read the version of X that T2 subsequently replaced.

This can be shown as:

```mermaid
flowchart LR
    A["T1: reads X=0"] -->|"r1(X) before w2(X)"| B["T2: writes X=1"]
```

Looking only at commit time, someone might wrongly guess `T2 → T1`. Looking only at start time happens to guess right in this example, yet **the reasoning is still wrong**: the true evidence is the dependency on X.

**Note on modifying the example:** if T1 reads X again after T2 commits and gets 1, we have added a new observation. That new observation can change the serializability of the entire schedule. Therefore, every conclusion must be tied to the **complete schedule**, not just the begin/commit timestamps.

## 4. Example B — T1 starts first and finishes first, yet equivalent serial order is T2 → T1

Take the same initial state `X=0, Y=0`, this time shifting operation positions:

| Chronological order | T1 | T2 | Observation |
| --- | --- | --- | --- |
| 1 | `b₁` | | T1 starts but has not read/written yet |
| 2 | | `b₂` | T2 starts |
| 3 | | `r₂(X)=0` | T2 reads old X |
| 4 | `w₁(X←1)` | | T1 modifies X |
| 5 | `c₁` | | T1 commits first |
| 6 | | `w₂(Y←1)` | T2 writes Y |
| 7 | | `c₂` | T2 commits later |

Schedule:

```text
b1  b2  r2(X)=0  w1(X←1)  c1  w2(Y←1)  c2
```

Three orders:

- **Start:** T1 before T2.
- **Completion:** T1 before T2.
- **Equivalent serial order:** **T2 before T1**.

T2 must appear before T1's write to X when arranging into a serial schedule, because T2 must read the old value `X=0`. The serial schedule:

```text
T2: r2(X)=0; w2(Y←1); c2
T1: w1(X←1); c1
```

reproduces the observed read/write results. The fact that T1 started and committed before T2 **does not create a constraint that “T1 must serialize first”** under standard serializability criteria, because the two transactions **overlapped**: T2 started before T1 finished.

The memorable lesson in this example is that both **start order** and **commit order** point T1 → T2, yet **serialization order points the opposite way**.

## 5. Example C — No single unique serial order exists

Suppose T1 only modifies X, T2 only modifies Y, and neither reads the other's data:

```text
Initial: X=0, Y=0

b1  w1(X←1)  b2  w2(Y←1)  c2  c1
```

This schedule has:

- Start order: `T1 → T2`.
- Completion order: `T2 → T1`.
- No data conflicts between T1 and T2.

Both of the following serial schedules produce the same result:

```text
Serial schedule 1:
  T1: X←1
  T2: Y←1

Serial schedule 2:
  T2: Y←1
  T1: X←1
```

Without additional observations or constraints, both are valid. Therefore, the phrase “**the equivalent serial order**” does not always refer to **one** unique order.

A more accurate phrasing is: “The actual schedule is equivalent to **at least one serial schedule**; mandatory ordering constraints are derived from data dependencies. Transactions unconstrained relative to each other can swap places.”

This is especially important when application logs print lines in a fixed order: logs may show **one chronological order**, yet the schedule may be equivalent to **multiple serial orders**.

## 6. When does no equivalent serial order exist at all?

Consider two transactions:

- T1: reads X; if it decides to proceed, writes Y.
- T2: reads Y; if it decides to proceed, writes X.

Initially `X=0, Y=0`. Schedule:

| Step | T1 | T2 |
| --- | --- | --- |
| 1 | `b₁` | |
| 2 | | `b₂` |
| 3 | `r₁(X)=0` | |
| 4 | | `r₂(Y)=0` |
| 5 | `w₁(Y←1)` | |
| 6 | | `w₂(X←1)` |
| 7 | `c₁` | |
| 8 | | `c₂` |

Two mandatory constraints:

1. T1 reads X before T2 writes X, so to preserve `r₁(X)=0`, the serial order must put **T1 before T2**.
2. T2 reads Y before T1 writes Y, so to preserve `r₂(Y)=0`, the serial order must put **T2 before T1**.

```mermaid
flowchart LR
    A["T1"] -->|"r1(X) before w2(X)"| B["T2"]
    B -->|"r2(Y) before w1(Y)"| A
```

There is a cycle `T1 → T2 → T1`: it is impossible to simultaneously place T1 before T2 **and** T2 before T1 in a serial schedule.

Verify directly by checking both possibilities:

| Assumed serial order | Required read value in the serial schedule | Matches real observation? |
| --- | --- | --- |
| T1 then T2 | T1 reads X=0; after T1 writes Y=1, T2 must read Y=1 | **No**: in the real schedule T2 read Y=0 |
| T2 then T1 | T2 reads Y=0; after T2 writes X=1, T1 must read X=1 | **No**: in the real schedule T1 read X=0 |

Thus this schedule is **not serializable** given the stated read/write observations, regardless of how we try to sort by start or completion order.

This is the structure of a **write skew** anomaly: two transactions read a shared condition and then write **two different rows**. In PostgreSQL `REPEATABLE READ` with snapshot isolation, two transactions writing different rows like this example can both commit. Under `SERIALIZABLE`, PostgreSQL must uphold serializability, so when such a conflicting schedule forms, at least one transaction cannot commit successfully with those observations; the application may receive serialization error `40001` and must retry the entire transaction.

## 7. Dependency graphs: how to derive an equivalent serial order

For simple read/write schedules under a single-version model, you can use a **precedence graph** (or *serialization graph*) to check conflict serializability.

### 7.1 How to build the graph

1. Each transaction is **one vertex**.
2. Find operation pairs belonging to **two different transactions** on the **same data item**.
3. If at least one operation is a **write**, those two operations conflict. When Ti's operation precedes Tj's operation in the schedule, add edge `Ti → Tj`.
4. Repeat for all conflicting operation pairs to obtain the dependency graph.
5. If the graph **has no cycles**, the schedule is *conflict-serializable*; every topological order of the graph corresponds to a conflict-equivalent serial schedule. If it **has a cycle**, the schedule is not conflict-serializable.

Three fundamental conflict patterns:

| Operation order on the same X | Edge | Intuitive meaning |
| --- | --- | --- |
| `w₁(X)` then `r₂(X)` | `T1 → T2` | T1 writes a version that T2 can observe |
| `r₁(X)` then `w₂(X)` | `T1 → T2` | T1 reads before T2 replaces that value |
| `w₁(X)` then `w₂(X)` | `T1 → T2` | Write order on the same data affects the outcome |

Two read-only operations on the same X (`r₁(X)` and `r₂(X)`) **do not create a read/write conflict** in the basic model.

Example A creates edge `T1 → T2`. Example B creates edge `T2 → T1`. Example C has no edges, giving two topological orders. The write skew example creates bidirectional edges, giving no topological order.

### 7.2 Three points to know when applying this to a real DB

**First, conflict serializability is one specific criterion.** If the conflict graph has a cycle, that proves the schedule is not *conflict-serializable*. Theoretically, some schedules are still *view-serializable* without being *conflict-serializable*, such as certain schedules containing writes that do not depend on prior reads (*blind writes*). Do not misuse a simple conflict graph to draw incorrect conclusions for every equivalence model.

**Second, MVCC makes real schedules richer.** A `SELECT` statement can read an **older version** permitted by its snapshot, even when a newer version has already committed. Therefore, when analyzing PostgreSQL or other MVCC databases, you must identify **which version was read**, *read-from* relations, write version order, and *read–write anti-dependencies*; merely looking at the order SQL statements appear in logs may be insufficient.

**Third, query predicates are also dependency data.** If T1 queries “how many employees are currently on duty?” and T2 inserts/deletes a row changing the result, that is a dependency over a **row set/predicate**, even without touching the same primary key. A DB's serializable mechanism must account for such interactions, not just a single cell X from a paper-and-pencil example.

### 7.3 Is considering only committed transactions enough?

In this lesson's examples, we examine **committed transactions** to ask whether the final observable effect is equivalent to serial execution. Schedules with aborted transactions, in-flight transactions, or transactions reading uncommitted data also require analyzing:

- The impact of rollback on reads that already occurred.
- Whether any transaction depended on uncommitted data leading to *cascading abort*.
- *Recoverability*, strictness, and isolation of running transactions.
- Results returned to callers before or after commit.

You cannot simply ignore aborted transactions in every schedule and declare the whole system safe. However, starting with committed transactions in short examples clarifies the three orders we need to distinguish.

## 8. Distinguishing serializability from strict serializability

**Serializability** requires a concurrent execution schedule to behave equivalently to **some serial schedule**. This criterion addresses **logical orderability**, yet by itself **does not require** the serial order to preserve the wall-clock order of non-overlapping transactions.

**Strict serializability** adds a **real-time order** condition:

> If T1 **finished before T2 started**, the equivalent serial order must place T1 before T2.

This condition only constrains transactions with a clear real-time ordering. If T1 and T2 **overlap**, strict serializability can still choose T2 before T1 or T1 before T2, as long as data observations and other constraints allow it.

### 8.1 “Started first” is not real-time precedence

Consider:

```text
T1: BEGIN ─────────────────────────────── COMMIT
T2:          BEGIN ───── COMMIT
```

T1 started before T2, yet the two transactions **overlap**. There is no “T1 finished before T2 started” condition, so real-time order alone **does not force** T1 before T2 in a strict-serializable schedule.

The condition takes effect in the following schedule:

```text
T1: BEGIN ── WRITE X ── COMMIT
T2:                            BEGIN ── READ X ── COMMIT
```

T1 completed before T2 started; under strict serializability, **T1 must precede T2** in the serial schedule. That is an additional constraint beyond finding just any serial order.

### 8.2 Example that is serializable but not strict-serializable

Consider a schedule at an **abstract data service** level that can return a stale replica:

```text
Initially X=0.

T1: BEGIN; WRITE X←1; COMMIT succeeded.
    [T1 already finished; client knows T1 succeeded]

T2: BEGIN; READ X=0; COMMIT succeeded.
    [T2 only starts after T1 finishes]
```

For T2 to read X=0 from the initial state, a serial schedule equivalent with respect to read observations places **T2 before T1**:

```text
T2: reads X=0
T1: writes X=1
```

This serial order explains the read result and final value `X=1`, so the schedule can be *serializable* under a criterion that does not preserve real-time order. However, it is **not strict-serializable**: real-time order requires `T1 → T2`, opposite to the order needed to explain T2 reading old data.

This example fits when reasoning about services reading from lagging replicas or systems returning stale snapshots; **it must not be taken as default behavior for a fresh query on a standard-configured PostgreSQL primary**.

> **Key point:** real time imposes an ordering constraint only when one transaction **completed before** the other started. Which order two overlapping transactions started in is insufficient to position them in a serial schedule.

### 8.3 Relationship to linearizability

*Linearizability* is usually defined for concurrent operations on a single object: each operation appears to take effect atomically at some logical point between invocation and response, while preserving real-time ordering.

*Strict serializability* can be understood as extending that spirit to **multi-operation transactions**, combining serializability with real-time order. The two terms should not be treated as completely synonymous in every API context: the unit of linearizability is usually **a single operation**, whereas the unit of strict serializability is **a transaction**.

## 9. Start and completion order also differ from snapshot time

In real databases, learners often observe these milestones:

1. Request arrives at the API.
2. Application calls `BEGIN` or the framework opens a transaction scope.
3. DB assigns a transaction ID if and when needed.
4. DB establishes a snapshot for reading.
5. Read/write SQL statements run; they may wait on locks or hit conflicts.
6. DB receives `COMMIT`, runs checks, and decides commit/abort.
7. Driver returns result; API sends response; client receives response.

These milestones **do not always coincide**. For example:

- In PostgreSQL `READ COMMITTED`, each statement sees data matching **that statement's** snapshot, so two SELECTs in the same transaction can see different data.
- In PostgreSQL `REPEATABLE READ`, the query snapshot is established per isolation-level rules, typically at **the first statement requiring a snapshot**, which must not be equated strictly with the timestamp when the application called `BEGIN`.
- A transaction that started early may block on locks for a long time and commit late. A transaction arriving later with less contention may finish earlier.
- Having a smaller transaction ID is not **general proof** that a transaction comes earlier in serial order.
- A successful DB commit and a success response received by the client are two separate events; if a response is lost, the client may not know whether the transaction committed. That is a separate protocol and idempotency issue.

Therefore, when reading logs, name milestones explicitly: **request_received, tx_begin, first_read, snapshot, first_write, commit_accepted, response_sent, response_received** (record only milestones actually measured). Without that precision, logs easily create misleading “orders.”

## 10. Hands-on PostgreSQL practice with two connections

The experiments below are meant solely to **observe ordering differences**. Use a test database and two separate `psql` windows (Session A and Session B), since a single connection cannot hold two independently active transactions.

### 10.1 Preparing data

Run once outside the test transactions:

```sql
CREATE TABLE IF NOT EXISTS tx_order_lab (
    item text PRIMARY KEY,
    value integer NOT NULL
);

INSERT INTO tx_order_lab (item, value)
VALUES ('X', 0), ('Y', 0)
ON CONFLICT (item) DO UPDATE SET value = EXCLUDED.value;
```

Before **each scenario** below, wait until all previous transactions have committed/rolled back, then reset:

```sql
UPDATE tx_order_lab
SET value = 0
WHERE item IN ('X', 'Y');
```

To avoid mixing up scenarios, follow the exact step order orchestrated manually. The two windows do not run a single shared script.

### 10.2 Scenario A: A starts first, B commits first, equivalent serial order A → B

**Session A:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT value FROM tx_order_lab WHERE item = 'X';
-- X=0. Keep transaction A open, switch to session B.
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

UPDATE tx_order_lab SET value = 1 WHERE item = 'X';

COMMIT;
-- B finishes before A.
```

**Back to Session A:**

```sql
UPDATE tx_order_lab SET value = 1 WHERE item = 'Y';

COMMIT;
```

Verify after both finish:

```sql
SELECT item, value
FROM tx_order_lab
ORDER BY item;

-- X=1, Y=1.
```

More important than the final state is recording that **A read X=0** before B updated X. To preserve that read result, the equivalent serial order is **A before B**, even though B committed first.

### 10.3 Scenario B: A starts and commits first, yet equivalent serial order B → A

Reset data to `X=0, Y=0`.

**Session A:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;
-- Pause here: A has run BEGIN, not yet read/written.
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT value FROM tx_order_lab WHERE item = 'X';
-- X=0. Keep B open.
```

**Back to Session A:**

```sql
UPDATE tx_order_lab SET value = 1 WHERE item = 'X';

COMMIT;
-- A finishes before B.
```

**Back to Session B:**

```sql
UPDATE tx_order_lab SET value = 1 WHERE item = 'Y';

COMMIT;
```

Comparison:

| Order | Observation |
| --- | --- |
| Start | A → B |
| Completion | A → B |
| Equivalent serial | B → A |
| Decisive constraint | B read X=0 before A wrote X=1 |

Here, the time A ran `BEGIN` does not force A's data effects to appear before B in serial order. A and B overlapped, while B's read result `X=0` requires B to precede A's write to X.

### 10.4 Non-serializable scenario: two reads before two writes

Reset data to `X=0, Y=0`.

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT value FROM tx_order_lab WHERE item = 'X';
-- X=0.
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT value FROM tx_order_lab WHERE item = 'Y';
-- Y=0.
```

**Session A:**

```sql
UPDATE tx_order_lab SET value = 1 WHERE item = 'Y';
-- Keep transaction open.
```

**Session B:**

```sql
UPDATE tx_order_lab SET value = 1 WHERE item = 'X';
-- Both sessions write to two different rows.
```

Then commit A followed by B:

```sql
-- Session A:
COMMIT;

-- Session B:
COMMIT;
```

In PostgreSQL `REPEATABLE READ`, this schedule can complete both transactions because there is no update contention on **the same row**. Yet no serial order can simultaneously explain both reads `A:X=0` and `B:Y=0` along with both updates.

To see the DBMS enforce serializability, reset the data and rerun the same schedule with:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
```

in both A and B. PostgreSQL `SERIALIZABLE` may terminate one transaction with error `40001` upon detecting a dependency cycle preventing both from committing under a serial-equivalent schedule. That signals the application must **retry the entire transaction**, not merely re-run `COMMIT`.

Note: per-session outcomes may vary in real runs; the goal is to preserve the order where **both A and B read before both writes occur**.

## 11. Analyzing execution schedules with a consistent workflow

When encountering any concurrency diagram or log, answer in this order:

### Step 1 — Identify the boundaries of each transaction

List `BEGIN`, every read/write, and `COMMIT` or `ROLLBACK`. Record the results of reads; merely writing “SELECT X” without knowing **which version it read** is usually not enough to draw conclusions.

### Step 2 — Record the two observed chronological orders

Create a table:

| Transaction | Started at | Completed at | Outcome |
| --- | --- | --- | --- |
| T1 | `b₁` | `c₁` or `a₁` | Commit or abort |
| T2 | `b₂` | `c₂` or `a₂` | Commit or abort |

From there, explicitly state the **start order** and **completion order**. Do not infer serial order at this step.

### Step 3 — Construct data dependencies

For single-version schedules, find read/write or write/write pairs on the same data item and draw dependency edges. For snapshots/MVCC, also record the versions read and updates changing those versions or query result sets.

Key questions:

- Did T1 read a value written by T2, or a value **before** T2 modified it?
- Did the two transactions write the same data item or different data items?
- Which transaction checked a condition/predicate that the other transaction altered?
- Does the business constraint depend on a set of multiple rows rather than a single variable X?

### Step 4 — Find serial schedules that reproduce the observations

With two transactions, test both `T1 then T2` and `T2 then T1`. With more transactions, use a topological order of the dependency graph when conflict serializability applies.

Possible outcomes:

1. **Only one order** explains the observations: a unique equivalent order is mandatory.
2. **Multiple orders** explain them: serialization order is not unique.
3. **No order** explains them: the schedule is not serializable under the chosen criterion.

### Step 5 — Check real-time requirements if needed

If the system promises **strict serializability**, add real-time edges `T1 → T2` whenever **T1 completed before T2 started**. The chosen serial schedule must preserve these edges alongside data dependencies.

### Step 6 — Check business outcomes

Serializability lets you reason about equivalent ordering, but **does not automatically fix buggy business code**. If an isolated serial transaction still allows negative inventory due to missing checks, a serializable schedule can still yield wrong results. Always check against invariants, e.g.:

- Inventory never goes negative; never issue two orders for the last single item.
- Money transfers never lose or double-count amounts.
- Never allow two active bookings for the same seat.
- Always keep at least one person on shift.

## 12. Wrong inferences to eliminate

### “T1 called BEGIN first, so T1 serializes first”

False. `BEGIN` time only shows when T1 **started**; equivalent position depends on operations and observations. Example B showed T1 calling `BEGIN` first while the mandatory serial order was T2 before T1.

### “Whoever commits first must come first in serial order”

False. Example A had T2 committing first while T1 had to precede T2 to explain reading X=0. Commit order is a temporal event, not a dependency graph calculation.

### “Smaller transaction ID means earlier serial execution”

There is no such general rule. ID assignment depends on the DBMS, transactions can wait on locks or roll back, IDs may be assigned at a different time from `BEGIN`, and snapshot/serial order has its own semantics.

### “A schedule that did not run serially cannot be serializable”

False. Interleaved operations can still be equivalent to a serial schedule; that is precisely what serializability permits so systems can achieve both correctness and concurrency.

### “Serializable means finishing earlier must be seen earlier”

Distinguish carefully. **Strict serializability** adds the condition of preserving real-time order when one transaction finishes before another starts. Do not assume that condition for every guarantee merely labeled “serializable” without checking the system model.

### “No cycle in the conflict graph means all business logic is safe”

An acyclic graph proves *conflict serializability* for the operations and model put into the graph. If predicate reads, versions read, external-to-DB data, or unenforced business rules are omitted, the conclusion does not cover them.

### “Looking only at final data reveals the serial order”

Insufficient. The same final state `X=1, Y=1` can result from multiple schedules; the values **returned by reads** reveal mandatory dependencies. Therefore, when analyzing schedules, always record read results, not just UPDATE/COMMIT statements.

### “Both transactions committing successfully proves the schedule is serializable”

Insufficient. The write skew example lets both transactions commit under a given isolation level, yet no serial schedule is equivalent to the observed read results.

## 13. Practice exercises on distinguishing the three orders

For the exercises below, assume all data items start at 0, transactions commit successfully unless stated otherwise, and every read records its value. Determine **(a) start order; (b) completion order; (c) one or all equivalent serial orders; (d) data dependency reasons**.

### Exercise 1 — Commits later yet must come first

```text
b1
r1(X)=0
b2
w2(X←7)
c2
w1(Y←9)
c1
```

**Answer:** start T1 → T2; completion T2 → T1; equivalent serial **T1 → T2** because `r₁(X)` must occur before `w₂(X)`.

### Exercise 2 — Starts first and commits first yet still comes second

```text
b1
b2
r2(X)=0
w1(X←4)
c1
w2(Y←8)
c2
```

**Answer:** start T1 → T2; completion T1 → T2; equivalent serial **T2 → T1** because `r₂(X)` observed the old value prior to `w₁(X)`.

### Exercise 3 — No unique serial answer

```text
b1
b2
w1(X←11)
w2(Y←22)
c1
c2
```

**Answer:** start T1 → T2; completion T1 → T2; both **T1 → T2** and **T2 → T1** are equivalent for the stated reads/writes, because the two transactions touch no shared data. Adding a read that creates a dependency could narrow the valid orders.

### Exercise 4 — Bidirectional cycle

```text
b1
b2
r1(X)=0
r2(Y)=0
w1(Y←1)
w2(X←1)
c1
c2
```

**Answer:** start T1 → T2; completion T1 → T2; **no equivalent serial order exists** for the reported read values. T1 must precede T2 due to X, yet T2 must precede T1 due to Y.

### Exercise 5 — Three transactions, only one mandatory relation

```text
Initially X=0, Y=0, Z=0.

b1
b2
b3
r1(X)=0
w2(X←1)
w3(Z←1)
w1(Y←1)
c3
c2
c1
```

**Answer:** start T1 → T2 → T3; completion T3 → T2 → T1. The mandatory dependency is **T1 → T2** due to the read of X. T3 is independent of both, so there are three equivalent serial orders: **T1,T2,T3**; **T1,T3,T2**; **T3,T1,T2**.

### Exercise 6 — Real time adds a new constraint

```text
T1: BEGIN; WRITE X←1; COMMIT (returned success).
[Only after T1 finishes does T2 begin.]
T2: BEGIN; READ X=0; COMMIT.
```

**Answer:** with respect to data observations, ordering T2 before T1 explains T2 reading the old value. However, real time requires T1 before T2. Therefore, the schedule is **not strict-serializable**. Keep in mind this is a conceptual example for systems that can serve stale data, not a claim that a PostgreSQL primary would return that result.

## 14. Note-taking template for analyzing any schedule

When studying or auditing a system, you can keep a short template per scenario:

```text
Problem:
Business invariant:

Transaction T1:
  BEGIN:
  READ (read from version / value):
  WRITE:
  COMMIT/ROLLBACK:

Transaction T2:
  BEGIN:
  READ (read from version / value):
  WRITE:
  COMMIT/ROLLBACK:

Actual interleaved schedule:
  1. ...
  2. ...

Start order:
Completion order:
Dependency relationships:
Cycle present?:
Equivalent serial orders:
Real-time order preservation required?:
Invariant check result:
Observation limits / unmeasured timestamps:
```

When analyzing production incidents, the “**versions/values read**” field is often the most frequently missing piece yet decisive for identifying the root cause of a concurrency bug. If logs do not record enough detail, reproduce with a two-connection test or add proper tracing before asserting a specific serial order.

---

## Key takeaways

**Start order** answers “who entered first”; **completion order** answers “who exited first”; **equivalent serial order** answers “which serial order can explain the outcomes of the concurrent schedule.” The first two belong to the execution timeline, while the third rests on data dependencies and observations.

To draw accurate conclusions, read the **entire schedule**, record read/write values, construct dependencies, and find equivalent serial schedules. Only after that should you add **real-time order** if strict serializability is the goal. The fact that all three orders happen to coincide in a simple example does not establish a rule for concurrent transactional systems.
