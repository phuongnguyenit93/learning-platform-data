# Precedence Graphs and Checking Conflict Serializability

When multiple transactions access a database concurrently, the database can interleave their statements to serve many requests at once. Interleaving improves resource utilization, yet it can also produce execution schedules whose outcomes differ from any one-by-one execution of the transactions. A **precedence graph** (also called a *serialization graph* in the context of single-version execution schedules) is the tool for visualizing dependencies between transactions and checking whether a schedule satisfies **conflict serializability**.

The core idea: if an operation of transaction T1 must precede a conflicting operation of T2, we draw an edge **T1 → T2**. After examining all conflicts, a graph with **no cycles** indicates the execution schedule can be transformed into a conflict-equivalent serial schedule.

This lesson focuses on formulating schedules, identifying conflicts, building the graph, finding cycles, deriving an equivalent serial order, and understanding the limits of this check in real databases.

## 1. From transactions to execution schedules

A **transaction** consists of operations executed in the internal order specified by the program. When multiple transactions run concurrently, their operations form a **schedule** if the internal order within each transaction is preserved while operations from different transactions are allowed to interleave.

For analysis, use this notation:

| Symbol | Meaning |
|---|---|
| `R1(X)` | Transaction `T1` reads data item `X`. |
| `W1(X)` | Transaction `T1` writes data item `X`. |
| `R2(Y)` | Transaction `T2` reads `Y`. |
| `W3(X)` | Transaction `T3` writes `X`. |
| `C1` | `T1` commits. |
| `A1` | `T1` aborts/rolls back. |

The transaction index can be written `R_1(X)` or `R1(X)`; both mean the same thing. A **data item** can be a row, a logical value, or whatever unit of access the problem chooses. The choice of data unit must reflect the actual conflicts needing analysis.

Example with two transactions:

```text
T1: R1(X) → W1(X) → R1(Y) → C1
T2: R2(Y) → W2(Y) → C2
```

A valid interleaved schedule:

```text
S = R1(X), R2(Y), W1(X), W2(Y), R1(Y), C2, C1
```

In this schedule, T1's operations still preserve the order `R1(X)`, `W1(X)`, `R1(Y)`, and T2's operations still preserve `R2(Y)`, `W2(Y)`. Although the transactions run interleaved, neither transaction's internal order is inverted.

### What is a serial schedule?

A **serial schedule** places all operations of one transaction before the operations of the next transaction. For example:

```text
T1 runs completely: R1(X), W1(X), R1(Y), C1
T2 runs completely: R2(Y), W2(Y), C2
```

or vice versa, T2 before T1. It is easy to reason about a serial schedule because there is no interruption at the transaction level.

However, real systems usually want a **non-serial schedule** to improve throughput. What must be proven is not that “transactions ran strictly one after another,” but whether **the interleaved schedule produces an effect equivalent to some valid serial schedule**.

## 2. When do two operations conflict?

Two operations belonging to **two different transactions** are said to **conflict** when they simultaneously satisfy three conditions:

1. They access the **same data item**.
2. They belong to **two different transactions**.
3. **At least one** of the two operations is a write (`W`).

For two transactions T1 and T2 accessing `X`, the following table summarizes:

| Operation pair in order of appearance | Conflict? | Why? |
|---|---|---|
| `R1(X)` then `R2(X)` | No | Two reads do not modify data. |
| `R1(X)` then `W2(X)` | Yes | T2's write could change what T1 reads if their order were swapped. |
| `W1(X)` then `R2(X)` | Yes | The value T2 reads may depend on T1's write. |
| `W1(X)` then `W2(X)` | Yes | The order of writes can determine the final value. |
| `W1(X)` then `W2(Y)` | No if `X ≠ Y` and no other logical dependency is modeled | The two operations affect two independent data items in the model under consideration. |
| `R1(X)` then `W1(X)` | Does not create an inter-transaction edge | Same T1; T1's internal order must already be preserved. |

An important point is that conflicts are defined by **the operations and accessed data**, not by the final values. Two transactions both writing the value `1` to `X` still create a write–write conflict in this model, because reversing the order of writes is not automatically considered equivalent under the definition of conflict equivalence.

### Why don't read–read operations conflict?

Consider:

```text
R1(X), R2(X)
```

Swapped to:

```text
R2(X), R1(X)
```

When there are only two read operations on the same data state with no intervening write, swapping their order does not change the values read. These two operations can be swapped when reasoning about conflict serializability.

Conversely, with:

```text
W1(X), R2(X)
```

swapping them to:

```text
R2(X), W1(X)
```

can cause T2 to read a different version of `X`. Therefore, this order must be preserved when looking for an equivalent serial schedule.

### An easy-to-misread example

```text
R1(X), W1(X), R2(Y), W2(Y)
```

Even though both reads and writes are present, there is **no cross-transaction conflict pair** if `X` and `Y` are independent. Transactions T1 and T2 can execute in either serial order and remain conflict equivalent.

Conversely:

```text
R1(X), W2(X)
```

is already enough to create an ordering constraint, even though T1 never writes `X`.

## 3. Conflict equivalence and conflict serializability

Two schedules `S` and `S'` are called **conflict equivalent** when:

- They contain the exact same operations of the transactions under consideration.
- They preserve the relative order of every **pair of conflicting operations**.

You can picture transforming one schedule into another by repeatedly **swapping two adjacent non-conflicting operations**, while preserving operation order within each transaction. Swapping two conflicting operations could change read values or write order; that swap is forbidden in a conflict-equivalence proof.

A schedule is called **conflict-serializable** if there exists at least one **serial schedule** that is conflict equivalent to it.

Example:

```text
S  = R1(X), R2(Y), W1(X), W2(Y)
```

T1 only accesses `X` and T2 only accesses `Y`. We can swap adjacent non-conflicting operations to obtain:

```text
S' = R1(X), W1(X), R2(Y), W2(Y)
```

`S'` is the serial schedule T1 followed by T2. Hence `S` is conflict-serializable, even though the original operations were interleaved.

**Note:** “Conflict equivalent” is a strict criterion that can be checked with a graph. It does not mean every schedule producing the same final values is conflict equivalent; a later section will show a schedule that is not conflict-serializable yet is still *view-serializable*.

## 4. Precedence graph: from conflicts to ordering constraints

Given schedule `S`, construct a directed graph `G(S) = (V, E)`:

- **Vertices `V`:** each distinct transaction in the schedule corresponds to one vertex.
- **Edge `Ti → Tj`:** there exists an operation `Oi(X)` of Ti appearing **before** an operation `Oj(X)` of Tj in the schedule, and the two operations conflict.

In other words, an edge `Ti → Tj` means: **in any conflict-equivalent serial schedule, Ti must appear before Tj**.

### Three common edge patterns

```text
R1(X) ... W2(X)   ⇒ T1 → T2   (read–write)
W1(X) ... R2(X)   ⇒ T1 → T2   (write–read)
W1(X) ... W2(X)   ⇒ T1 → T2   (write–write)
```

The `...` indicates other operations may sit in between. Two conflicting operations do not have to be **adjacent** in the schedule. When building the graph, you must examine every conflicting pair of operations across two transactions, not just adjacent pairs.

If several different pairs lead to `T1 → T2`, only **one edge** is needed in the graph; you can annotate the reasons for explanation. If you also find `T2 → T1`, both edges must be kept: together they form a cycle of length 2.

### Example with an edge from multiple operations

```text
S = W1(X), R2(X), W1(Y), W2(Y)
```

Edges:

- `W1(X)` before `R2(X)` ⇒ `T1 → T2`.
- `W1(Y)` before `W2(Y)` ⇒ `T1 → T2` again.

The graph has two vertices and one edge `T1 → T2`. Because there is no cycle, the schedule is conflict-serializable in the order T1 then T2.

There is no need to draw edges originating from `R1(X)` and `W1(X)` if both belong to T1; those orders are already fixed within the transaction.

## 5. Testing theorem: no cycles ⇔ conflict-serializable

In the single-version read/write schedule model under consideration:

> **A schedule is conflict-serializable if and only if its precedence graph contains no directed cycles.**

This is the core criterion for solving the problem.

- **Acyclic graph** (*DAG – Directed Acyclic Graph*): there exists at least one **topological ordering** of the transactions. That ordering produces a conflict-equivalent serial schedule.
- **Cyclic graph**: no serial order satisfies all conflict constraints simultaneously; the schedule is **not** conflict-serializable.

### Intuition behind the theorem

Suppose edge `T1 → T2` appears due to a conflicting pair. In an equivalent serial schedule, all of T1 must be placed before all of T2; placing T2 first would invert that conflicting pair.

If we have:

```text
T1 → T2
T2 → T3
T3 → T1
```

we must simultaneously satisfy T1 before T2, T2 before T3, and T3 before T1. No linear order can achieve that. The cycle proves the schedule cannot be conflict-serialized.

If the graph is a DAG, topological sort finds a linear order respecting every edge. Concatenating the transactions into a serial schedule following that topological order preserves the original order of all conflicting operation pairs. Hence the two schedules are conflict equivalent.

You cannot simply count edges: a graph with many edges can still be acyclic, while a graph with just **two opposing edges** already has a cycle.

## 6. Complete example: interleaved yet still conflict-serializable

Consider three transactions T1, T2, T3 and data items `X`, `Y`, `Z`, `K`. Execution schedule:

| Step | Operation | Transaction | Explanation |
|---:|---|---|---|
| 1 | `R2(Y)` | T2 | T2 reads Y. |
| 2 | `R1(X)` | T1 | T1 reads X. |
| 3 | `R3(Z)` | T3 | T3 reads Z. |
| 4 | `W2(K)` | T2 | T2 writes K. |
| 5 | `W1(Y)` | T1 | T1 writes Y. |
| 6 | `W3(X)` | T3 | T3 writes X. |
| 7 | `W3(Z)` | T3 | T3 writes Z. |
| 8 | `C2` | T2 | T2 commits. |
| 9 | `C1` | T1 | T1 commits. |
| 10 | `C3` | T3 | T3 commits. |

The transactions have interleaved operations, yet this schedule can still be equivalent to a serial schedule. We build the graph per data item.

**Step A: inspect Y.** `R2(Y)` (step 1) precedes `W1(Y)` (step 5): different transactions, same Y, includes a write ⇒ **T2 → T1**.

**Step B: inspect X.** `R1(X)` (step 2) precedes `W3(X)` (step 6) ⇒ **T1 → T3**.

**Step C: inspect Z.** `R3(Z)` and `W3(Z)` both belong to T3, so they create no inter-transaction edge. For K there is only `W2(K)`, so there is no cross-transaction edge either.

Graph:

```mermaid
flowchart LR
    T2["T2"] -->|"R2(Y) before W1(Y)"| T1["T1"]
    T1 -->|"R1(X) before W3(X)"| T3["T3"]
```

There are no cycles. The unique topological order is:

```text
T2 → T1 → T3
```

Equivalent serial schedule:

```text
T2: R2(Y), W2(K), C2
T1: R1(X), W1(Y), C1
T3: R3(Z), W3(X), W3(Z), C3
```

With respect to the order of conflicting pairs, the interleaved schedule and the serial schedule above are equivalent. This example demonstrates that **real-time serial execution is not required to guarantee conflict serializability**.

### One graph can have multiple topological orderings

If there is only an edge `T1 → T3` while T2 is completely independent, all of the following orderings are valid:

```text
T1, T2, T3
T2, T1, T3
T1, T3, T2
```

Each topological ordering produces a conflict-equivalent serial schedule. The algorithm does not have to return a unique order; what matters is that every edge goes from an earlier transaction to a later transaction.

## 7. Example with a cycle: non-conflict-serializable schedule

Now consider the schedule:

```text
S = R1(X), R2(Y), W1(Y), W2(X), C1, C2
```

In execution order:

| Step | Operation | Related conflict |
|---:|---|---|
| 1 | `R1(X)` | Precedes `W2(X)` at step 4. |
| 2 | `R2(Y)` | Precedes `W1(Y)` at step 3. |
| 3 | `W1(Y)` | Creates edge **T2 → T1** from `R2(Y)`. |
| 4 | `W2(X)` | Creates edge **T1 → T2** from `R1(X)`. |
| 5–6 | `C1, C2` | Both transactions commit. |

Graph:

```mermaid
flowchart LR
    T1["T1"] -->|"R1(X) before W2(X)"| T2["T2"]
    T2 -->|"R2(Y) before W1(Y)"| T1
```

There is a cycle **T1 → T2 → T1**.

If we choose the serial schedule T1 before T2, we reverse `R2(Y)` before `W1(Y)` from the original schedule. If we choose T2 before T1, we reverse `R1(X)` before `W2(X)`. There is no third option with two transactions. The schedule is not conflict-serializable.

### Real-world connection: write skew

Suppose a hospital on-call system requires **at least one doctor on call at all times**:

```text
Doctor A: on_call = true
Doctor B: on_call = true
```

Both transactions rely on the initial state:

- T1 reads that Doctor B is on call, then takes A off duty.
- T2 reads that Doctor A is on call, then takes B off duty.

Logical schedule:

```text
R1(B)  -- T1 sees B on duty
R2(A)  -- T2 sees A on duty
W1(A)  -- T1 sets A = false
W2(B)  -- T2 sets B = false
C1, C2
```

We have **T1 → T2** because `R1(B)` precedes `W2(B)` and **T2 → T1** because `R2(A)` precedes `W1(A)`. If both commit, no doctor remains on call. This *write skew* anomaly is a clear example of a non-serializable schedule.

In PostgreSQL, `REPEATABLE READ` implements snapshot isolation and can allow this case where two transactions update two different rows to both commit; `SERIALIZABLE` uses dependency-tracking mechanisms to rule out non-serializable schedules by aborting one transaction. That requires the application to handle `serialization_failure` and retry the entire transaction when appropriate.

## 8. Three-transaction cycle: no direct opposing edges needed

A common mistake when reading graphs is looking only for pairs `T1 → T2` and `T2 → T1`. However, a cycle can pass through **three or more transactions**.

```text
S = R1(X), R2(Y), R3(Z), W2(X), W3(Y), W1(Z), C1, C2, C3
```

From each data item:

- `R1(X)` before `W2(X)` ⇒ **T1 → T2**.
- `R2(Y)` before `W3(Y)` ⇒ **T2 → T3**.
- `R3(Z)` before `W1(Z)` ⇒ **T3 → T1**.

```mermaid
flowchart LR
    T1["T1"] --> T2["T2"]
    T2 --> T3["T3"]
    T3 --> T1
```

We get the cycle `T1 → T2 → T3 → T1`. Even though no pair of vertices has direct bidirectional edges between them, the graph still has a cycle; the schedule is not conflict-serializable.

To check accurately, you need a general cycle-detection algorithm or topological sort, not just scanning for reversed pairs.

## 9. Manual procedure for building a precedence graph

For a long schedule, a clear workflow helps avoid missing conflicts.

### Step 1: list transactions and operations

Write the schedule in chronological order, keeping transaction IDs and data items intact. Example:

```text
R1(A), W2(A), R3(B), W1(B), R2(C), W3(C)
```

The vertices are `T1`, `T2`, `T3`.

### Step 2: group operations by data item

| Data item | Operations in schedule order |
|---|---|
| A | `R1(A)`, `W2(A)` |
| B | `R3(B)`, `W1(B)` |
| C | `R2(C)`, `W3(C)` |

Grouping by data item is a practical trick because two operations on two independent items do not conflict in the standard model.

### Step 3: examine every conflicting pair

- A: `R1(A)` before `W2(A)` ⇒ **T1 → T2**.
- B: `R3(B)` before `W1(B)` ⇒ **T3 → T1**.
- C: `R2(C)` before `W3(C)` ⇒ **T2 → T3**.

Remember to check **every pair** on the same item if that item has more than two operations, such as `R1(A), W2(A), W3(A)`. In that case, there is also an edge `T1 → T3` from `R1(A)` preceding `W3(A)` if all three operations access A.

### Step 4: draw the directed graph

```mermaid
flowchart LR
    T3["T3"] --> T1["T1"]
    T1 --> T2["T2"]
    T2 --> T3
```

### Step 5: find a cycle or topological order

There is `T3 → T1 → T2 → T3`, so the schedule is not conflict-serializable. If no cycle is found, perform a topological sort to output at least one equivalent serial schedule.

You do not need to know the concrete values of A, B, and C to perform these steps. Analysis relies on **access order** and **operation types**.

## 10. Graph-based checking algorithm

For a schedule with `n` read/write operations and `t` transactions, the simplest approach is comparing every pair of operations in order of appearance.

### Edge-construction algorithm

```text
Input:
  schedule = [op1, op2, ..., opN]
  each op has transactionId, kind ∈ {R, W}, itemId

V = set of all transactionId values in schedule
E = empty set

for i = 1 .. N:
    for j = i+1 .. N:
        a = schedule[i]
        b = schedule[j]

        if a.transactionId == b.transactionId:
            continue

        if a.itemId != b.itemId:
            continue

        if a.kind == R and b.kind == R:
            continue

        E.add(a.transactionId → b.transactionId)

return (V, E)
```

Be careful to only add edges directed **from the earlier operation to the later operation**; never infer direction from transaction names or commit order. A single transaction can have both outgoing and incoming edges.

With direct pairwise comparison, edge construction takes `O(n²)` time excluding edge storage costs; it can be optimized by grouping operations per item or tracking generated dependencies. Duplicate edges should be deduplicated in the edge set.

### Cycle detection using Kahn's algorithm (topological sort)

After building the graph:

1. Compute the **in-degree** of each vertex: the number of edges pointing into that vertex.
2. Push all vertices with in-degree 0 into a queue.
3. Pop a vertex, append it to the topological order, and remove the effect of its outgoing edges by decrementing the in-degree of each target vertex.
4. When any target vertex's in-degree reaches 0, push it into the queue.
5. If **all t vertices** are processed, the graph is acyclic; the extracted sequence is an equivalent serial order.
6. If the queue empties before all vertices are processed, the graph contains a cycle.

```text
topologicalSort(G):
    indegree[v] = number of incoming edges to v
    ready = all v with indegree[v] = 0
    order = []

    while ready is not empty:
        u = pop one vertex from ready
        order.append(u)

        for each edge u → v:
            indegree[v] -= 1
            if indegree[v] == 0:
                ready.add(v)

    if |order| == |V|:
        return (CONFLICT_SERIALIZABLE, order)
    else:
        return (NOT_CONFLICT_SERIALIZABLE, "Has cycle")
```

Once the graph is built, Kahn's algorithm runs in `O(|V| + |E|)` time with an appropriate queue and adjacency list. If a deterministic topological order is desired for display, you can prefer smaller transaction IDs; choosing any valid ready vertex first does not affect correctness.

### DFS-based description

Another method is depth-first search (DFS) with three states:

- **Unvisited**: vertex has not been explored yet.
- **Visiting (on current path)**: vertex is on the current recursion stack.
- **Visited (completed)**: all vertices reachable from it have been processed.

If traversing an edge encounters a vertex currently **on the path (visiting)**, a directed cycle has been detected. Encountering an already **completed** vertex does not prove a cycle. DFS also has `O(|V| + |E|)` complexity.

## 11. Python illustration: from schedule to answer

The code below directly implements both steps: building the graph from read/write operations and using Kahn's algorithm to find a topological order. It is an educational tool for understanding the algorithm, not a replacement for a database's transaction manager.

```python
from collections import deque


def build_precedence_graph(schedule):
    """
    schedule: list[(transaction_id, operation, item)]
    operation is "R" or "W".
    Ignores C/A since we are checking read/write conflict order.
    """
    graph = {transaction: set() for transaction, _, _ in schedule}

    for i, (tx1, op1, item1) in enumerate(schedule):
        for tx2, op2, item2 in schedule[i + 1:]:
            if tx1 == tx2:
                continue
            if item1 != item2:
                continue
            if op1 == "R" and op2 == "R":
                continue
            graph[tx1].add(tx2)

    return graph


def topological_transaction_order(graph):
    indegree = {transaction: 0 for transaction in graph}

    for destinations in graph.values():
        for destination in destinations:
            indegree[destination] += 1

    # sort() so the problem produces deterministic display output.
    ready = deque(sorted(tx for tx, d in indegree.items() if d == 0))
    order = []

    while ready:
        tx = ready.popleft()
        order.append(tx)

        for destination in sorted(graph[tx]):
            indegree[destination] -= 1
            if indegree[destination] == 0:
                ready.append(destination)

    return order if len(order) == len(graph) else None


acyclic_schedule = [
    ("T2", "R", "Y"),
    ("T1", "R", "X"),
    ("T3", "R", "Z"),
    ("T2", "W", "K"),
    ("T1", "W", "Y"),
    ("T3", "W", "X"),
    ("T3", "W", "Z"),
]

cyclic_schedule = [
    ("T1", "R", "X"),
    ("T2", "R", "Y"),
    ("T1", "W", "Y"),
    ("T2", "W", "X"),
]

for schedule in (acyclic_schedule, cyclic_schedule):
    graph = build_precedence_graph(schedule)
    order = topological_transaction_order(graph)
    print("Edges:", sorted(
        (source, target)
        for source, targets in graph.items()
        for target in targets
    ))
    if order is None:
        print("Not conflict-serializable")
    else:
        print("Conflict-serializable:", " -> ".join(order))
```

For `acyclic_schedule`, the graph has edges `T2 → T1` and `T1 → T3`, so the topological order is `T2, T1, T3`. For `cyclic_schedule`, the graph has `T1 → T2` and `T2 → T1`, so the algorithm returns no topological order.

The code intentionally accepts simple read/write schedules. To model complex SQL statements, accurately identifying the *item* and dependency types may require information about rows, locks, query ranges, and data versions.

## 12. Distinguishing conflict-serializable and view-serializable

**View serializability** is a broader concept. Two schedules are *view equivalent* when they preserve key observational properties, namely:

1. If a read obtains the **initial value** of a data item, it also obtains the initial value in the equivalent schedule.
2. If a read obtains the value written by a specific transaction, it still reads from that transaction.
3. The **final transaction writing** to each data item must be the same.

Every conflict-serializable schedule is view-serializable, but the converse is **not always true**.

### Example with blind writes

```text
S = W1(X), W2(X), W1(X)
```

Both T1 and T2 only write `X` without reading `X` first; these are *blind writes* (writes not based on a read in the schedule under consideration).

According to the precedence graph:

- The first `W1(X)` precedes `W2(X)` ⇒ `T1 → T2`.
- `W2(X)` precedes the final `W1(X)` ⇒ `T2 → T1`.

There is a cycle, so the schedule is **not conflict-serializable**.

However, consider the serial schedule **T2 then T1**:

```text
S_serial = W2(X), W1(X), W1(X)
```

Neither schedule contains any reads, and both have **the final write to X belonging to T1**, so they are equivalent under the view definition described. Thus schedule `S` is **view-serializable** even though it is not conflict-serializable.

Do not conclude “cyclic graph ⇒ no equivalent serial schedule exists in any sense.” The accurate conclusion is **no conflict-equivalent serial schedule exists**. Conflict serializability is a strong and practical criterion decidable via cycle checking.

## 13. Serializability and recoverability are two different properties

The precedence graph answers questions about **conflict ordering**. It does not itself prove whether transactions commit in an order safe for failure recovery.

Consider:

```text
W1(X), R2(X), C2, C1
```

Here, T2 reads the value of `X` written by T1 while T1 **has not yet committed**. The only edge is `T1 → T2`, with no cycles; this read/write schedule is conflict-serializable in the order T1 then T2.

Yet T2 committed **before** T1. If T1 later aborts instead of committing, T2 has committed based on data that never existed in the confirmed state. This schedule is **non-recoverable** in the sense of read-from dependency control; it also contains a dirty read.

Related properties:

| Property | Focus of guarantee |
|---|---|
| **Conflict serializability** | Is the conflict order between operations equivalent to some serial execution order? |
| **Recoverable schedule** | If T2 read a value written by T1, T2 commits **only after T1 commits**. |
| **Cascadeless schedule** | Transactions only read data written by other transactions **after they commit**, avoiding cascading rollbacks from dirty reads. |
| **Strict schedule** | Other transactions may not read or overwrite an item written by an uncommitted transaction; simplifies recovery. |

A reliable transactional system typically requires both serializability or an appropriate isolation guarantee **and** safe recovery/commit policies. You cannot replace all ACID analysis with a single graph check.

### Do commit and rollback change how the graph is built?

In introductory conflict-serializability problems, edges are formed from **R/W** ordering; `C` and `A` symbols help clarify lifecycle and recoverability, but `C1` before `C2` alone does not create an edge `T1 → T2` merely due to commit order.

For schedules containing aborted transactions, you must specify whether you are analyzing the **entire raw schedule**, the schedule of operations of **committed transactions**, or a specific recovery model. You must not arbitrarily drop operations that already influenced other transactions and then treat the graph result as proof that the system handled rollback safely.

## 14. From textbook graphs to MVCC databases

The examples above examine simple schedules of read/write operations on data items under a **single-version model**. In PostgreSQL and many modern DBMSs, **MVCC** (*multi-version concurrency control*) allows multiple logical versions of a row to coexist so a transaction reads a snapshot matching its point in time.

This makes dependency analysis richer:

- **Write → Read (wr):** T2 reads a version written by T1. T2 has a read-from dependency on T1.
- **Write → Write (ww):** T2 writes a version after the version written by T1; write order matters.
- **Read → Write (rw, anti-dependency):** T1 reads an older version while T2 creates a newer version that T1 does not see in its snapshot. This edge type is crucial for anomalies like write skew.

Because multiple versions exist, a real analyzer needs to know **which version a read saw**, not just the chronological order of SQL lines. DBMSs may also read data via indexes, row-set scans, predicate locks, or internal structures. You cannot deduce full serializability of an MVCC schedule merely by grouping table names or comparing SQL statements as plain text.

### Predicates and phantoms

Consider the business query:

```sql
SELECT COUNT(*)
FROM reservations
WHERE room_id = 10
  AND start_time < :requested_end
  AND end_time > :requested_start;
```

Transaction T1 reads the set of reservations overlapping a time range. Transaction T2 may **insert a new row** matching that predicate. Even though T1 never read that specific new row (because it did not exist at read time), T1's count or decision could be affected under a different order.

A graph that only records `R1(rowA)` and `W2(rowB)` and concludes no conflict exists because the IDs differ will miss **predicate-level dependencies**. For SQL-level schedules, you must model predicate/range read scopes and how writes affect them.

### Snapshot isolation is not equivalent to Serializable

Snapshot isolation gives each transaction a stable view of data and prevents two transactions from updating the same row under certain write-conflict rules. Even so, two transactions **reading the same invariant and writing two different rows** can still both commit and produce write skew.

The on-call doctors example in Section 7 creates a read–write dependency cycle. In a DBMS providing true serializability, **only schedules whose effect is equivalent to some serial schedule can all commit completely**. The database may delay, lock, or abort a transaction; thus in empirical analysis, you must distinguish **the schedule of attempted operations** from **the schedule of transactions that actually commit successfully**.

In PostgreSQL, *Serializable Snapshot Isolation* (SSI) monitors dangerous dependency patterns and can raise error `40001`; the application must retry the entire transaction by re-reading data. Precedence graphs explain why cycles must be ruled out, while how a specific database detects and handles dependencies is an implementation matter.

## 15. Do not confuse precedence graphs with wait-for graphs

Both graphs have transactions as vertices, yet **their edges mean different things**:

| Characteristic | Precedence graph | Wait-for graph |
|---|---|---|
| Meaning of edge `Ti → Tj` | A conflicting operation of Ti occurred before Tj's operation, requiring Ti before Tj in an equivalent serial schedule. | Ti is currently **waiting** for a resource/lock held by Tj. |
| Used for | Checking **conflict serializability** of a schedule. | Detecting **deadlocks** in resource-waiting mechanisms. |
| Meaning of a cycle | Schedule is **not conflict-serializable**. | A wait cycle exists; in an appropriate lock-wait model, this indicates a deadlock. |
| Requires blocked transactions? | No. | Yes, edges represent active waiting relationships. |

For example, two transactions can read stale snapshots and write **two different rows**, creating a dependency cycle representing write skew with zero row-lock deadlocks. Conversely, a deadlock can occur before both transactions are allowed to finish; the DBMS must break the wait by aborting one side.

Therefore, **“the graph has a cycle” must specify which graph** to draw the right conclusion. Never directly substitute deadlock-detection results for a conflict-serializability proof, or vice versa.

## 16. Common mistakes when solving problems

### Mistake 1: only checking adjacent operations

```text
W1(X), R3(Y), R2(X)
```

`W1(X)` and `R2(X)` are separated by another operation yet still conflict, creating `T1 → T2`. You must inspect pairs on the same item **at any distance**.

### Mistake 2: treating read–read as a conflict

`R1(X), R2(X)` creates no edge. Drawing edges for every pair touching the same item can introduce false cycles.

### Mistake 3: drawing edges between operations of the same transaction

`R1(X), W1(X)` does not generate an edge `T1 → T1`. Intra-transaction order is already fixed; such a self-loop does not reflect inter-transaction conflicts.

### Mistake 4: ignoring reverse-direction edges

If a schedule has both `W1(X)` before `R2(X)` and `W2(Y)` before `R1(Y)`, the graph has both `T1 → T2` and `T2 → T1`. Having already drawn one edge between two transactions **does not** allow skipping the reverse edge.

### Mistake 5: assuming there must be an edge for every pair of transactions

Two transactions accessing non-conflicting data may have no edge connecting them. The graph does not need to be connected. Every valid topological order remains a conflict-equivalent serial order.

### Mistake 6: using commit order instead of operation order

`C1` before `C2` does not itself create an edge `T1 → T2`. Precedence edges originate from **the order of conflicting read/write operations**. Commit plays an important role in evaluating recoverability and transaction outcomes, but does not replace edge-construction rules.

### Mistake 7: seeing a cycle and concluding every form of serializability fails

A cycle proves the schedule is **not conflict-serializable**. It may still be view-serializable in blind-write cases as examined above. Answer for the exact type of “serializability” asked by the problem.

### Mistake 8: equating a single SQL row with the entire dependency scope

A conditional query can read **a set of rows** or a key range; an `INSERT` statement can affect an earlier query's result even with a new ID. When analyzing real schedules, model predicate scopes and versions, rather than just comparing table names or row IDs written on a whiteboard.

## 17. How to check a schedule quickly in exams or interviews

When given schedule `S`, present your solution in four short parts:

**1. Define the vertices.** List all appearing transactions: `V = {T1, T2, T3, ...}`.

**2. List each conflicting operation pair.** Explicitly state `Ri(X)` before `Wj(X)` or `Wi(X)` before `Rj(X)`/`Wj(X)` in schedule order. Even when multiple pairs create the same edge, listing the causes lets readers verify your conclusion.

**3. Draw directed edges and check for cycles.** If there is a cycle, state the concrete path such as `T1 → T3 → T2 → T1`. If acyclic, provide a topological order.

**4. State the conclusion with accurate scope.** “The schedule is conflict-serializable, conflict-equivalent to serial schedule T2 → T1 → T3” or “The schedule is not conflict-serializable because of cycle ...” If the question also asks about recoverability, dirty reads, phantoms, or deadlocks, analyze them as separate properties.

Do not conclude solely from final values or an intuition that “the transactions look independent”; conflict checking is a procedure provable through schedules and edges.

## 18. Practice exercises

### Exercise 1: A graph with multiple topological orders

```text
S1 = R1(A), R2(B), W1(A), R3(A), W2(B), C1, C2, C3
```

List all conflicting pairs and build the graph. Is there an edge between T1 and T3? Does T2 depend on any other transaction? List all conflict-equivalent serial orders.

*Hint:* `R3(A)` follows `W1(A)` giving `T1 → T3`, whereas access to B in this example belongs solely to T2.

### Exercise 2: Three-step cycle

```text
S2 = R1(X), R2(Y), R3(Z), W2(X), W3(Y), W1(Z)
```

Explain why checking only for opposing edges between **one pair** of transactions is insufficient to catch the error. Write out the specific cycle path.

### Exercise 3: Conflicts present without a cycle

```text
S3 = W1(X), R2(X), W2(Y), R3(Y), W1(Z), C1, C2, C3
```

List the edges, determine whether there is a cycle, and provide an equivalent serial schedule. Does `W1(Z)` add any extra edge?

### Exercise 4: Blind write

```text
S4 = W1(X), W2(X), W1(X)
```

Build the precedence graph and conclude on conflict serializability. Then find a serial schedule with the same transaction performing the final write to `X`, and explain why *view equivalence* must be distinguished from *conflict equivalence*.

### Exercise 5: Serializability and recoverability

```text
S5 = W1(X), R2(X), C2, C1
```

Answer two questions separately: (a) is the read/write schedule conflict-serializable? (b) is the schedule recoverable given the commit order? Why can the two answers differ?

### Exercise 6: Practical scenario

Two transactions both execute “if no booking overlaps interval I, create a new booking”:

```text
T1: count bookings overlapping interval I → sees 0
T2: count bookings overlapping interval I → sees 0
T1: INSERT booking for I
T2: INSERT booking for I
```

If you only model operations on each pre-existing booking row, what gets missed? Propose how to represent the *predicate read* and analyze why the business logic needs a stronger invariant-protection mechanism than simply reading and inserting with two unsynchronized SQL statements.

## 19. Key takeaways for application

The precedence graph turns a complex execution schedule into constraints on **which transaction must precede which**. Each edge originates from a pair of operations belonging to two different transactions, accessing the same data item, with at least one write operation. **No cycles** means a topological ordering exists, yielding a conflict-equivalent serial schedule. **Having a cycle** means no serial order satisfies every conflict.

In real database applications, use this model to explain concurrency phenomena, and then layer in what basic R/W schedules cannot express alone: commit/rollback, recoverability, MVCC versions, predicate queries, phantoms, and isolation-level-specific behavior. Understanding the meaning of **edges**, **cycles**, and **topological ordering** is the foundation for explaining why some concurrent schedules are safe while others must be prevented or force a transaction to retry.
