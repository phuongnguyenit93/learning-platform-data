# Conflict-Serializability of 2PL-Compliant Schedules

Two-Phase Locking (2PL) is a concurrency control protocol. It governs when a transaction may acquire and release locks on data items. A fundamental property of 2PL is that **every valid execution schedule generated under 2PL is conflict-serializable**.

This means transactions can still execute interleaved, yet the outcome of the schedule is always equivalent to some serial execution order. We can prove this property by associating each transaction with a point in time called its **lock point**, and then showing that every edge in the precedence graph follows the ordering of lock points.

## 1. Serial Schedules and Conflict-Serializability

A transaction consists of data read and write operations. Common notation:

- `R1(A)`: transaction `T1` reads data item `A`.
- `W1(A)`: transaction `T1` writes data item `A`.
- `C1`: `T1` commits.
- `A1`: `T1` aborts.

A **schedule** is an execution ordering of operations from multiple transactions. A schedule must preserve the internal order of operations within each individual transaction, though operations from different transactions may interleave.

For example, if `T1` executes `R1(A)` followed by `W1(A)`, the schedule must not invert the order of those two operations. However, operations of `T2` may appear between them if concurrency control rules permit.

A schedule is **serial** when all operations of one transaction complete before the next transaction begins. Serial schedules are straightforward to analyze, but running only one transaction at a time typically results in low resource utilization.

A schedule is **conflict-serializable** if it can be transformed into an equivalent serial schedule by swapping non-conflicting operations. Two operations from different transactions are considered conflicting when they access the same data item and at least one of them is a write:

| Operation Pair | Conflicting? | Reason |
|---|---|---|
| `R1(A)` and `R2(A)` | No | Both only read `A`; swapping their order does not change the values read or written. |
| `R1(A)` and `W2(A)` | Yes | The write may alter the value observed by the read operation. |
| `W1(A)` and `R2(A)` | Yes | Swapping their order may cause `T2` to read a different value. |
| `W1(A)` and `W2(A)` | Yes | Swapping their order may change the final value of `A`. |
| `R1(A)` and `W2(B)` | No | The two operations access different data items. |

### Precedence Graph

We test conflict-serializability using a **precedence graph** (also called a serialization graph):

1. Each transaction in the schedule is a vertex.
2. Add an edge `Ti → Tj` if there is a pair of conflicting operations on the same data item where `Ti`'s operation precedes `Tj`'s operation.
3. Check the graph for cycles.

A schedule is conflict-serializable if and only if its precedence graph is acyclic. If the graph has no cycles, a topological ordering of its vertices gives an equivalent serial order.

For example, if `W1(A)` appears before `R2(A)`, we add the edge `T1 → T2`. If another conflicting pair creates an edge `T2 → T1`, the graph contains a cycle and the schedule is not conflict-serializable.

## 2. The Two-Phase Locking Protocol

2PL requires every transaction to follow two phases. The protocol applies to locks granted before the transaction reads or writes data.

### Two Basic Lock Modes

- **Shared lock `S(A)`**: used to read `A`. Multiple transactions can concurrently hold shared locks on the same data item.
- **Exclusive lock `X(A)`**: used to write `A`. When one transaction holds an exclusive lock, no other transaction can simultaneously hold a shared or exclusive lock on the same data item.

Lock compatibility table:

| Held Lock | Request `S` | Request `X` |
|---|---:|---:|
| `S` | Granted | Must wait |
| `X` | Must wait | Must wait |

A read operation requires an `S` or `X` lock; a write operation requires an `X` lock. If a transaction holds `S(A)` and then needs to write `A`, it must upgrade to `X(A)` while upgrades are still permitted.

### Growing Phase and Shrinking Phase

The **growing phase** begins when the transaction acquires its first lock. During this phase, the transaction may acquire additional locks and upgrade `S` to `X`, but may not release any locks.

The **shrinking phase** begins when the transaction releases its first lock or performs a lock downgrade. From that point on, the transaction may continue releasing locks, but must not acquire new locks or upgrade locks.

The core rule is:

> After releasing a lock, a transaction must not acquire any further locks.

For example, the following sequence complies with 2PL:

```text
X(A) → read/write A → X(B) → read/write B → U(A) → U(B)
```

The transaction acquires both locks before releasing its first lock. Conversely, the following sequence violates 2PL:

```text
X(A) → write A → U(A) → X(B) → write B → U(B)
```

After `U(A)`, the transaction has entered the shrinking phase. Acquiring `X(B)` afterward is invalid.

## 3. Lock Point

**The lock point of a transaction is the moment it acquires its final lock** (including any lock upgrade). This is the point at which the transaction finishes its growing phase and transitions to its shrinking phase.

If a transaction does not acquire any locks, it does not access protocol-protected data and can be omitted when ordering lock points. For transactions that acquire locks, the lock point occurs before the first lock release or coincides with the phase transition in the execution model under consideration.

The lock point is neither the time of the first lock acquisition nor necessarily the commit time. It marks the moment when the transaction has finished requesting additional data access rights.

The ascending order of lock points produces an equivalent serial order for 2PL-compliant transactions. The next section proves why.

## 4. Why Is Every 2PL-Compliant Schedule Conflict-Serializable?

Consider two transactions `Ti` and `Tj` with a pair of conflicting operations on data item `A`. Suppose `Ti`'s operation appears before `Tj`'s operation in the schedule.

Because the two operations conflict, at least one is a write. Therefore, the two transactions require incompatible locks on `A`: one transaction needs an exclusive lock, while the other needs a shared or exclusive lock. The lock manager cannot grant both locks simultaneously.

For `Tj`'s operation to execute after `Ti`'s operation, `Ti` must release the lock blocking `Tj`'s request from being granted. Under 2PL, `Ti` acquired all of its locks before its first lock release. Thus, `Ti`'s lock point occurs before the lock on `A` is released. `Tj` can only acquire the conflicting lock after `Ti` releases its lock; `Tj`'s lock point occurs at or after that acquisition.

We have the ordering:

```text
lock point(Ti)
    < Ti releases lock on A
    < Tj is granted conflicting lock on A
    ≤ lock point(Tj)
```

Therefore:

```text
If the precedence graph has an edge Ti → Tj,
then lock point(Ti) < lock point(Tj).
```

This is the key relationship in the proof.

### Proof That the Graph Cannot Contain a Cycle

Suppose the precedence graph contains a cycle:

```text
T1 → T2 → T3 → ... → Tn → T1
```

By the relationship just proved, every edge forces the lock point to strictly increase:

```text
LP(T1) < LP(T2)
     < LP(T3) < ... < LP(Tn)
     < LP(T1)
```

This requires a point in time to be strictly less than itself, which is impossible. Hence, the precedence graph has no cycles.

Because the precedence graph is acyclic, every schedule produced by 2PL is conflict-serializable. We can order the transactions by ascending lock points; that ordering is a serial order equivalent to the actual schedule.

## 5. Example: A 2PL-Compliant Interleaved Schedule

Consider two transactions:

```text
T1: X1(A), W1(A), X1(B), W1(B), U1(A), U1(B)
T2: X2(A), W2(A), U2(A)
```

Here `Xi(A)` denotes acquiring an exclusive lock on `A` for transaction `Ti`, and `Ui(A)` denotes releasing that lock. A valid interleaved schedule can be:

| Step | Operation | Explanation |
|---:|---|---|
| 1 | `X1(A)` | `T1` acquires exclusive lock on `A`. |
| 2 | `W1(A)` | `T1` writes `A`. |
| 3 | `X1(B)` | `T1` acquires exclusive lock on `B`; this is `T1`'s final lock. |
| 4 | `W1(B)` | `T1` writes `B`. |
| 5 | `U1(A)` | `T1` releases `A` and begins its shrinking phase. |
| 6 | `X2(A)` | After `T1` releases `A`, `T2` is granted the exclusive lock on `A`. |
| 7 | `W2(A)` | `T2` writes `A`. |
| 8 | `U2(A)` | `T2` releases `A`. |
| 9 | `U1(B)` | `T1` releases its remaining lock. |

This schedule is not serial: `T2` wrote `A` while `T1` still held a lock on `B`. However, both transactions comply with 2PL:

- `T1` acquired `A` and `B` before releasing its first lock. After step 5, `T1` only released its remaining lock.
- `T2` acquired `A`, performed the write, and released the lock; it did not acquire any new locks after beginning to release locks.

The two conflicting operations on `A` are `W1(A)` and `W2(A)`. Since `T1`'s operation precedes `T2`'s operation, the precedence graph has the edge:

```text
T1 → T2
```

There is no reverse edge `T2 → T1`, because `T2` has no conflicting operations on `B` and `T2`'s write on `A` occurs after `T1`'s write. The graph is acyclic. The equivalent serial order is:

```text
T1 → T2
```

Lock points also confirm this result: `LP(T1)` is at step 3, when `T1` acquires `X1(B)`; `LP(T2)` is at step 6, when `T2` acquires `X2(A)`. Since `LP(T1) < LP(T2)`, the lock-point order matches the edge `T1 → T2`.

This example shows that 2PL still permits transactions to interleave and hold locks on different data items concurrently. What is guaranteed is that conflict ordering never forms a cycle.

## 6. How to Analyze a Concrete Schedule

When asked to determine whether a schedule complies with 2PL and is conflict-serializable, follow these steps:

1. **List lock operations.** Identify `S` locks, `X` locks, upgrades/downgrades, and unlock operations for each transaction.
2. **Verify access permissions.** Every read must be covered by `S` or `X`; every write must be covered by `X`. Incompatible locks must not be held simultaneously on the same data item.
3. **Check the two-phase rule.** For each transaction, locate its first lock release. After that point, there must be no new lock acquisitions or upgrades.
4. **Find lock points.** Record the final lock acquisition of each transaction.
5. **Build the precedence graph.** Examine pairs of operations belonging to two different transactions on the same data item where at least one operation is a write. Add edges in order of appearance in the schedule.
6. **Conclude.** If the schedule complies with 2PL, the theorem guarantees the precedence graph is acyclic. When an equivalent serial order is needed, sort the transactions by ascending lock points or find a topological ordering of the graph.

If a problem only provides a schedule of read/write operations without specifying locks or the locking protocol, you can check conflict-serializability using the precedence graph, but you cannot assert that the schedule was produced by 2PL solely from that read/write ordering.

## 7. Scope of 2PL's Guarantees

2PL guarantees **conflict-serializability**. This does not mean the protocol solves every issue in transaction processing.

### 2PL Does Not Eliminate Deadlocks

Two transactions can hold different locks and wait for each other's lock:

```text
T1 holds X(A), waits for X(B)
T2 holds X(B), waits for X(A)
```

In this situation, `T1` waits for `T2` and `T2` waits for `T1`; neither can proceed unless the system detects and resolves the deadlock. This is a cycle in the **wait-for graph**, which differs from a cycle in the precedence graph. The wait-for graph represents lock-waiting relationships; the precedence graph represents the ordering of conflicting operations. 2PL guarantees the precedence graph is acyclic, but does not guarantee the wait-for graph is acyclic.

### Basic 2PL Does Not Automatically Guarantee Strict Schedules

In Basic 2PL, a transaction may release an exclusive lock before committing. If another transaction reads or writes that uncommitted value, and the first transaction later aborts, the second transaction may also have to roll back. Thus, Basic 2PL guarantees conflict-serializability, but does not by itself guarantee schedules free from dirty reads or cascading aborts.

Several variants add lock-retention rules:

- **Strict 2PL**: holds exclusive locks until commit or abort. This variant prevents other transactions from reading or writing data modified by an unfinished transaction, thereby avoiding cascading aborts and producing strict schedules under the standard definition.
- **Rigorous 2PL**: holds both shared and exclusive locks until commit or abort. The transaction completion order then also aligns with the serial order inferred from locks.

These variants still build on the two-phase principle and retain 2PL's conflict-serializability property.

### 2PL Is a Sufficient Condition, Not a Necessary Condition

There exist conflict-serializable schedules that do not comply with 2PL. For instance, a transaction might release a lock on `A` and later acquire a lock on `B`; that behavior violates the two-phase rule. Nevertheless, if all conflicts in the schedule still follow a consistent direction across transactions and the precedence graph is acyclic, the schedule remains conflict-serializable.

Therefore, from "the schedule complies with 2PL" we can conclude the schedule is conflict-serializable. The converse does not always hold: knowing a schedule is conflict-serializable is not enough to conclude it complies with 2PL.

## 8. Common Misconceptions

- **Assuming 2PL forces transactions to run one after another.** Incorrect. Transactions can still interleave; the lock manager only makes conflicting operations wait for each other.
- **Confusing the lock point with the first lock acquisition.** The lock point is the final lock acquisition, not the first one.
- **Assuming a new lock can be acquired after a release if it is on a different data item.** Incorrect. 2PL applies across the entire transaction, not per individual data item.
- **Confusing the precedence graph with the wait-for graph.** The precedence graph tests serializability; the wait-for graph detects deadlocks.
- **Assuming serializability implies recoverability safety.** Conflict-serializability concerns equivalence of operation ordering. Strictness, recoverability, and avoiding cascading aborts must be considered separately; Strict 2PL adds the rule of holding exclusive locks until transaction termination.

## Conclusion

The two phases constrain when a transaction can acquire and release locks. Whenever a pair of conflicting operations forces `Ti` before `Tj`, the rule forbidding lock acquisition after a release forces `Ti`'s lock point to precede `Tj`'s lock point. Because every edge in the precedence graph strictly increases the lock point, the graph cannot contain a cycle. Therefore, every 2PL-compliant schedule is conflict-serializable and can be mapped to a serial order ordered by lock points.
