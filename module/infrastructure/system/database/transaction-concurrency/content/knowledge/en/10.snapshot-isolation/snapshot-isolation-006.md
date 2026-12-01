# Read-Write Dependencies and Why Snapshots Alone Do Not Guarantee Serializability

Snapshot Isolation (SI) lets each transaction read a consistent snapshot of data at a point in time. By reading committed versions rather than waiting on every write, multiple transactions can read concurrently without seeing uncommitted data or a state pieced together from different points in time.

However, a consistent snapshot only ensures a transaction sees a valid data state as of its start time. It does not ensure that decisions made from that snapshot remain compatible with all other transactions when everyone commits. Two transactions can read the same state, update different rows, and combine their changes into a state that breaks a business rule.

The root cause lies in read-write dependencies, also called read-write anti-dependencies. When one transaction reads an older version of data and another writes a newer version, that read-write ordering creates an edge in the serialization graph. Multiple read-write edges can form a cycle even when no two transactions overwrite the same row. That is why Snapshot Isolation is insufficient to guarantee serializability.

## 1. What Does a Consistent Snapshot Guarantee?

Under Snapshot Isolation, a transaction typically reads data from a snapshot determined when the transaction starts or when the DBMS establishes the snapshot. Changes committed after that point do not appear in subsequent snapshot reads of the transaction.

This provides several useful properties:

- A transaction does not read uncommitted values from another transaction.
- Reads within the same transaction see a stable set of versions according to the snapshot.
- Transactions can read with minimal waiting for other transactions' write locks, depending on the DBMS's MVCC mechanism.
- Many systems apply a rule rejecting a transaction when it attempts to write to a row modified by another concurrent transaction since its snapshot. This rule is commonly called first-committer-wins or first-updater-wins, depending on the implementation.

These guarantees help avoid many read anomalies and prevent two transactions from committing conflicting write versions on the same row under the standard SI model. Yet they do not thoroughly check relationships across different rows that transactions read and wrote.

For example, transaction T1 reads rows A and B and updates only A. Transaction T2 also reads A and B but updates only B. Because the two transactions' write sets do not overlap, same-row write conflict detection may allow both to commit. If each update depended on a condition the transaction read, the final result can still violate an invariant involving both A and B.

## 2. Dependency Types in the Serialization Graph

To determine whether an execution schedule is equivalent to a serial execution order, we can construct a serialization graph. Each transaction is a vertex. A directed edge from one transaction to another represents an ordering constraint the execution schedule must preserve.

With multi-version data, three main dependency types matter:

| Dependency type | Situation | Edge direction |
|---|---|---|
| Write–read (wr) | T2 reads a version written by T1. | T1 → T2 |
| Write–write (ww) | T2 overwrites a version previously written by T1. | T1 → T2 |
| Read–write (rw), or anti-dependency | T1 reads an older version; T2 writes a newer version of the same data. | T1 → T2 |

An easy point of confusion is the direction of an rw edge. T1 read before T2 wrote the new version, so in an equivalent serial schedule, T1 must precede T2. The edge goes from the transaction reading the older version to the transaction writing the newer version: `T1 →rw T2`.

For example, T1 reads `balance = 100`, and then T2 updates the balance to 80. If T1 read 100 from an older snapshot, T1 and T2 have an rw relationship in the direction T1 → T2. In an equivalent serial order, T1 must come before T2; if T2 came before T1, T1 would have had to read 80.

An execution schedule can be equivalent to a serial order only if the serialization graph is acyclic. When a cycle exists, ordering constraints contradict one another: transaction A must precede B, B must precede C, yet C must precede A. No serial order satisfies all constraints.

## 3. Classic Example: Write Skew with Two On-Call Doctors

Suppose a shift has two doctors A and B. The business rule is that at least one doctor must always be on call:

```text
on_call(A) + on_call(B) >= 1
```

Initially both doctors are on call:

| Doctor | Initial state |
|---|---:|
| A | 1 (on call) |
| B | 1 (on call) |

Two transactions run nearly concurrently:

| Time | Transaction T1 | Transaction T2 |
|---|---|---|
| 1 | Starts, receives snapshot | |
| 2 | | Starts, receives snapshot |
| 3 | Reads A=1, B=1 | |
| 4 | | Reads A=1, B=1 |
| 5 | Decides to turn off A's on-call status | |
| 6 | | Decides to turn off B's on-call status |
| 7 | Writes A=0, commits | |
| 8 | | Writes B=0, commits |

After both commit, the data is:

| Doctor | Final state |
|---|---:|
| A | 0 (off call) |
| B | 0 (off call) |

The invariant is violated because no doctor remains on call. Each transaction individually read a valid snapshot and updated only one row. The two transactions did not write to the same row, so mechanisms checking only same-row write conflicts do not necessarily reject either transaction.

### Read-Write Dependency Graph

T1 read B's status before T2 wrote B=0. Therefore T1 must precede T2 in a serial order:

```text
T1 ──rw──> T2
```

T2 read A's status before T1 wrote A=0. Therefore T2 must precede T1:

```text
T2 ──rw──> T1
```

Combining both edges:

```text
        rw
   T1 -------> T2
    ^           |
    |           |
    +-----------+
         rw
```

The graph has a cycle T1 → T2 → T1. T1 and T2 cannot be arranged into any valid serial order. The execution schedule is therefore not serializable, even though both transactions read consistent snapshots.

This phenomenon is called **write skew**. Two transactions read a shared business condition but write to different rows. Each transaction sees a state where its own change looks valid; the combined changes break the invariant.

## 4. Why Is Same-Row Write Conflict Detection Not Enough?

Many Snapshot Isolation implementations use rules preventing two transactions from concurrently committing conflicting changes on the same row. That helps avoid certain lost update cases, yet write skew in the example above has different traits:

- T1 writes row A.
- T2 writes row B.
- T1 only reads row B to decide whether A can be turned off.
- T2 only reads row A to decide whether B can be turned off.
- There is no write–write conflict on the same row, but there are two opposing read–write dependencies.

Hence, disjoint write sets do not mean two transactions are independent from a business standpoint. One transaction can depend on data the other will modify, even without writing to that exact data itself.

This is the difference between checking physical conflicts on written rows and checking serializability of the entire execution schedule. Serializability must consider the reads that influenced write decisions.

## 5. How Do Snapshot Isolation and Serializable Differ?

| Trait | Snapshot Isolation | Serializable |
|---|---|---|
| Data read | Reads from a consistent snapshot. | Must produce results equivalent to a valid serial order. |
| Dirty read | Does not read uncommitted data. | Does not read uncommitted data. |
| Repeatable read | Snapshot reads see stable versions. | Behavior must match a serial order; DBMS may use locks or versions. |
| Same-row writes | Many implementations reject one transaction on concurrent write conflict. | DBMS must ensure a serializable schedule; may wait or abort a transaction. |
| Read–write dependencies across different rows | Can form cycles and write skew. | Must detect or prevent schedules forming cycles. |
| Possibility of write skew | Can occur. | Not allowed to commit schedules violating serializability. |

Snapshot Isolation is a strong and useful guarantee, but it is not synonymous with Serializable. Serializable requires the result of concurrent transactions to be equivalent to some serial execution order. If a combination of reads and writes forms a cycle in the graph, the DBMS must prevent that schedule from committing in full.

Do not assume an isolation level named `REPEATABLE READ` is always equivalent to Snapshot Isolation or Serializable. Standard SQL and individual DBMSs differ in semantics, mechanisms, and support levels. Verify the documentation for the exact product, version, and configuration in use.

## 6. Where Can Read-Write Anti-Dependencies Appear?

Read-write dependencies commonly appear when a transaction reads a condition and then updates part of the data within or related to that condition.

### 6.1. Enrollment Cap

A class has a capacity of 30 students. Two transactions both read the enrollment count as 29, then each adds one student. If the two transactions insert different enrollment rows, snapshots may detect no same-row write conflict. The result is 31 students.

The `COUNT(*)` reads depend on rows inserted by the other transaction. This is a read-write relationship on a predicate (query condition), even though the inserted row did not exist in the initial snapshot.

### 6.2. Budget Across Multiple Line Items

A department has two expense items A and B, with total spending capped at 100 million. T1 reads both items and increases A; T2 also reads both and increases B. If each transaction only checks the old total before writing, both can jointly exceed the aggregate limit without overwriting the same row.

### 6.3. Resource Allocation Under a Shared Limit

A system allows at most N active tasks. Multiple workers concurrently read the running task count and then update the status of different tasks. If checking and updating are not coordinated around a shared invariant, the task count can exceed the limit.

All these examples share a common trait: a transaction makes a decision based on a dataset or aggregate result, yet another transaction's change can invalidate that decision.

## 7. How to Detect and Prevent Dependency Cycles

### 7.1. Use Serializable Level

If an invariant depends on multiple rows or predicates and cannot be safely expressed as an atomic operation, Serializable is usually the direct choice. The DBMS can use locks, predicate/range locks, or read–write dependency tracking to prevent cycles.

Serializable does not mean all transactions must run strictly one after another. Many transactions can still execute concurrently; the DBMS only needs to ensure the committed schedule is equivalent to some serial order. When that cannot be guaranteed, it may wait or abort a transaction.

The application must handle serialization failures by rerunning the entire transaction when business logic permits. Do not rerun only the final statement, because earlier reads may have produced decisions that are no longer valid.

### 7.2. Serializable Snapshot Isolation (SSI)

Some DBMSs implement Serializable by tracking read-write dependencies on snapshots instead of locking every read. This approach is commonly called Serializable Snapshot Isolation (SSI).

SSI tracks anti-dependencies and identifies dangerous structures that could complete a serialization cycle. When such a structure is detected, the DBMS can abort one transaction to ensure remaining transactions form a serializable schedule.

Because detection can be conservative, a transaction may occasionally be aborted even when the specific final schedule might still have been serializable. Applications should treat serialization errors as normal outcomes under concurrent load and implement a bounded retry policy.

### 7.3. Lock a Shared Coordination Row

If every transaction capable of altering an invariant locks the same coordination row before reading related data, operations are serialized at that point.

For example, add a `class_capacity` row per class. Every enrollment transaction locks the class's row before counting and inserting an enrollment. While T1 holds the lock, T2 must wait before reading capacity state. Only after T1 commits does T2 proceed and read the updated state.

Coordination locks work only when all relevant write paths obey the same rule. Locks must be acquired before reads that drive business decisions. On DBMSs that establish a snapshot as soon as a transaction begins, verify how locking interacts with snapshots so a waiting transaction does not continue reading a stale snapshot.

### 7.4. Express the Invariant in a Single Row or Constraint

When possible, bring the aggregate rule down to a single atomically updated row. For example, use a capacity counter and a conditional `UPDATE` statement:

```sql
UPDATE class_capacity
SET enrolled_count = enrolled_count + 1
WHERE class_id = :class_id
  AND enrolled_count < capacity;
```

The application checks the affected row count. If one row is updated, proceed to insert the enrollment record in the same transaction; otherwise, reject because the class is full or does not exist. A unique constraint can also prevent a student from enrolling in the same class multiple times.

A coordination row or counter turns a multi-row rule into a controllable single write point. However, the counter and detail records must be updated in the same transaction to prevent drift.

### 7.5. Use Range Locks or Predicate Locks

If an invariant depends on all rows matching a condition, locking existing rows may not suffice because another transaction can still insert a new row matching the condition. Range locks or predicate locks can protect the query predicate, depending on DBMS capabilities.

Verify that the lock covers the exact business scope and do not assume every `SELECT ... FOR UPDATE` locks non-existent rows. If the DBMS does not support suitable predicate locking, use Serializable or a coordination row.

## 8. Distinguishing Write Skew from Lost Update

The two phenomena are often confused because both stem from concurrent transactions:

| Phenomenon | Characteristics | Example |
|---|---|---|
| Lost update | Two transactions both update one value based on a stale read; one change is overwritten. | Two balance increments both read 100 and write 110, losing one increment. |
| Write skew | Two transactions read a shared invariant yet update different rows; combined changes break the invariant. | Two doctors both read that another doctor is on call and each turns off their own on-call status. |

A Snapshot Isolation implementation can prevent lost updates on the same row by rejecting a conflicting write, yet still permit write skew because no write–write conflict occurs. Thus, checking whether transactions write the same row is not enough; you must examine which reads influenced write decisions.

## 9. Read-Write Dependency Analysis Workflow

When investigating a concurrency bug or designing multi-step transactions, follow this sequence:

1. Write the business invariant as a testable condition, e.g., total staff on call is always greater than or equal to one.
2. List the read set and write set of each transaction, including query predicates and rows that might be newly inserted.
3. Identify which reads influenced which write decisions.
4. For each row or predicate read, find concurrent transactions that could write changes rendering that read stale.
5. Draw rw edges from transactions reading older versions to transactions writing newer versions; add necessary wr and ww edges.
6. Check whether the graph contains a cycle. If so, the schedule is not serializable.
7. Choose how to prevent cycles: Serializable/SSI, coordination locks, predicate/range locks, constraints, or atomic update design.
8. Test with multiple overlapping connections and verify the invariant after all transactions finish.

A write skew test should control ordering explicitly: both transactions start and read the same snapshot before either writes; then each updates a separate row and attempts to commit. Merely running T1 and then T2 sequentially will not reproduce the faulty schedule.

## 10. What to Monitor in Operations

When moving a workload to Serializable or adding coordination mechanisms, monitor:

- Number of transactions rejected due to serialization failures.
- Retry counts and retry success rate.
- Lock wait times and deadlocks if the solution uses locking.
- Commit latency and throughput as load increases.
- Critical invariants after periods of high concurrency.

Retries must rerun the entire transaction, with bounded attempts and appropriate backoff. If a transaction has side effects outside the database such as sending emails or calling payment services, ensure retries do not duplicate side effects; events can be recorded in the same transaction and processed post-commit via a transactional outbox.

Do not raise the isolation level solely to fix a bug without identifying the offending dependency. A coordination row or atomic update may be simpler and more efficient for a specific invariant. Conversely, if transactions depend on many complex predicates, a Serializable mechanism may be easier to prove correct than manually managing scattered locks.

## 11. Checklist When Snapshots Are Not Enough

- [ ] Identified invariants depending on multiple rows or predicates.
- [ ] Listed read sets and write sets of every involved transaction.
- [ ] Examined read–write dependencies, not just same-row write conflicts.
- [ ] Understood rw edge direction: the transaction reading the older version precedes the transaction writing the newer version.
- [ ] Checked whether the dependency graph has a cycle.
- [ ] Distinguished write skew from lost update.
- [ ] Confirmed what Snapshot Isolation and Serializable mean on the DBMS in use.
- [ ] Selected an appropriate cycle-prevention mechanism: Serializable/SSI, coordination locks, predicate locks, constraints, or atomic updates.
- [ ] Designed whole-transaction retries and protected external side effects.
- [ ] Tested true concurrent schedules and verified invariants after commit.

A consistent snapshot guarantees a transaction reads a stable data state. Serializability additionally requires that all read–write relationships among transactions align with a single execution order. When transactions read shared data yet write different rows, anti-dependencies can form cycles and cause write skew. Protecting invariants in such cases requires dependency control at the Serializable level or a shared locking/update design adhered to by every involved transaction.
