# Total Work, Critical Path Length, and Speedup Potential

## Learning Objectives

In the **Parallel Algorithms** group, a program may create many tasks without automatically running faster as CPU core count increases. Some tasks **must wait for the results of other tasks**; others are independent but contend for memory bandwidth, CPU caches, or synchronization locks. To analyze an algorithm before implementing it, we need three quantities:

- **Work**, denoted `W` or `T_1`: the total amount of work required when accounting for all tasks.
- **Span** (longest dependency path length), denoted `S`, `D`, or `T_\infty`: the minimum dependency-constrained execution time given an unlimited number of processors in an ideal model.
- **Parallelism** (potential parallelism), denoted `W/S` when S>0: the average number of processors that can be utilized before the critical path becomes the bottleneck.

The foundational inequality for P identical processors in a well-defined work model is:

\[
\boxed{T_P\ge\max\left(\frac WP,\ S\right).}
\]

These two bounds have distinct meanings: **no more work can be completed than the combined capacity of P processors**, and **a mandatory chain of dependencies cannot be bypassed**.

This lesson helps you:

1. Represent a parallel algorithm as a **weighted task DAG**.
2. Compute work and span, and find a **critical path** using topological sorting and dynamic programming on a DAG.
3. Distinguish **task count**, **concurrent parallelism**, and **work/span parallelism**.
4. Derive lower bounds on execution time, upper bounds on speedup, and bounds for *greedy scheduling*.
5. Understand **sequential summation versus tree-based addition**, and distinguish reduction from prefix scan.
6. Distinguish **speedup**, **efficiency**, strong scaling, weak scaling, and the Amdahl/Gustafson models.
7. Choose task granularity, splitting thresholds, and understand the role of **work stealing**.
8. Implement a **Java 17+ ForkJoinPool** example that is correct with respect to dependencies, data ownership, and operation counting.
9. Avoid race conditions, false sharing, over-synchronization, and misleading benchmark figures.
10. Independently test work/span invariants, outputs, and edge-case handling.

---

## 1. Sequential Work Differs from Dependency Structure

Consider the sum:

\[
1+2+3+4+5+6+7+8.
\]

Mathematically, the result is:

\[
\boxed{36}.
\]

There are multiple ways to perform the additions.

**Sequential addition:**

```text
s = 1
s = s + 2
s = s + 3
...
s = s + 8
```

There are **7 additions**, but each addition requires the result of the previous one, forming a dependency chain of length 7.

**Balanced tree addition:**

```text
Level 1:   1+2     3+4     5+6     7+8
           (3)     (7)     (11)    (15)

Level 2:       3+7             11+15
               (10)            (26)

Level 3:                10+26
                        (36)
```

There are still only **7 additions**, yet the longest dependency path is only **3 additions**. Additions at the same level can execute concurrently if sufficient resources are available.

This is the difference between:

\[
\text{Work}=7
\]

and:

\[
\text{Span}=3.
\]

**Two algorithms with identical work can still have very different spans.** That is why analysis based solely on sequential time complexity O(n) is insufficient to predict parallelizability.

### 1.1. Independent Tasks and Dependent Tasks

If an addition requires two values produced by earlier additions, it must not start until **both inputs are ready**.

- Two additions that do not use each other's results can run concurrently.
- An addition that depends on another's result must follow the proper order.
- Appearing together in code with two `fork` calls does not mean two tasks are **truly independent**.

Parallel scheduling must respect those precedence constraints.

### 1.2. Scope of the Cost Model

In the addition-tree example, we **count only additions**, each costing 1 unit. Reading elements from memory, creating Java tasks, submitting work to a thread pool, `fork`, `join`, and CPU cache effects are not included in W=7, S=3.

If those operations are also counted, the actual work and span of the program will differ. **The ideal model is a structural analysis tool**, not a real-world CPU stopwatch.

---

## 2. Representing Dependencies with a DAG

A **DAG** (*directed acyclic graph*) is a directed graph without cycles. In the task model:

- Each vertex v is a task to be executed.
- An edge `u\to v` means **v cannot start before u completes**.
- A weight `w(v)>0` is the duration or amount of work assigned to task v in the model.
- Acyclicity: if u waits on v and v waits on u around a cycle, no schedule can complete.

### 2.1. Work on a Weighted DAG

If every task must be executed exactly once:

\[
\boxed{
W=\sum_{v\in V}w(v).
}
\]

In the unit-task model, `w(v)=1` and:

\[
W=|V|.
\]

Do not confuse **work** with **edge count**. Edges represent dependencies; an edge does not necessarily represent additional work unless the model explicitly assigns corresponding communication or synchronization work.

### 2.2. Span: Maximum-Weight Path

For any directed path `\pi=v_1\to v_2\to\cdots\to v_k`:

\[
length(\pi)=\sum_{i=1}^{k}w(v_i).
\]

**Span** is:

\[
\boxed{
S=\max_{\pi\text{ is a path in the DAG}}
\sum_{v\in\pi}w(v).
}
\]

A path achieving this maximum is called a **critical path**.

Because tasks along a single path must complete sequentially in order, the DAG cannot finish in less than S time even with infinitely many processors.

### 2.3. A DAG Need Not Have a Single Entry Point

A DAG may have multiple **sources** (vertices with indegree 0) and multiple **sinks** (vertices with outdegree 0). All sources can start independently, while the overall completion time is the completion time of the **last task to finish**.

The span formula must consider **all paths**, not only paths starting from a fixed vertex 0.

### 2.4. Topological Order

A topological order places every task u **before** every task v reachable via an edge `u\to v`.

Kahn's algorithm can be used:

1. Count `indegree[v]`.
2. Push all zero-indegree vertices into a queue.
3. Pop u from the queue and process u.
4. For each `u\to v`, decrement `indegree[v]`; if it reaches 0, enqueue v.
5. If fewer than |V| vertices were processed, the graph contains a cycle.

Kahn's algorithm takes:

\[
\boxed{O(|V|+|E|)}
\]

time, and O(|V|+|E|) memory for the graph and auxiliary state.

---

## 3. Computing the Critical Path via DAG Dynamic Programming

For each task v:

\[
start[v]=\max_{u\to v}finish[u],
\]

where for sources (no predecessors), `start[v]=0`.

Then:

\[
\boxed{
finish[v]=start[v]+w(v).
}
\]

Span:

\[
\boxed{
S=\max_{v\in V}finish[v].
}
\]

Computing `finish` in topological order guarantees that all predecessors have already been evaluated before updating v.

### 3.1. Reconstructing the Critical Path

To find not only the length S but also **which path imposes the limit**, record:

```text
predecessor[v] = u
```

whenever `finish[u]` yields a strictly larger value than the previous `start[v]`.

Finally, pick a vertex v with `finish[v]=S`, trace `predecessor` backward to a source, and reverse the order.

If multiple paths tie for maximum length, an algorithm may return **any valid critical path**. Vertex selection order or tie-breaking rules affect which path is returned, but **do not change S**.

### 3.2. Pseudocode

```text
ANALYZE_DAG(durations, edges):
    validate positive task durations
    build adjacency lists and indegrees

    work = sum(durations)
    start[v] = 0 for all vertices
    predecessor[v] = -1 for all vertices

    queue = all zero-indegree vertices

    while queue not empty:
        u = remove-first(queue)
        finish = start[u] + durations[u]

        update global maximum finish

        for each edge (u -> v):
            if finish > start[v]:
                start[v] = finish
                predecessor[v] = u

            indegree[v]--
            if indegree[v] == 0:
                queue.add(v)

    if processed vertices != V:
        reject cycle

    reconstruct critical path
    return work, maximum finish, critical path
```

### 3.3. Complexity

Each vertex is processed once and each edge is inspected once:

\[
\boxed{O(V+E)}
\]

time; storing adjacency lists, indegrees, and DP arrays takes O(V+E) space.

This is the **longest path problem on a DAG**, solvable via topological DP. Do not confuse it with the **longest path problem on an arbitrary graph with cycles**, which has no comparably simple solution.

### 3.4. Six-Task DAG Example

Given tasks and durations:

| Task | ID | Duration |
| --- | ---: | ---: |
| A | 0 | 2 |
| B | 1 | 3 |
| C | 2 | 4 |
| D | 3 | 5 |
| E | 4 | 2 |
| F | 5 | 3 |

Dependencies:

```text
A(2) ----> C(4) -----+
           ^          |
           |          v
B(3) ------+        E(2) ---> F(3)
  |
  +-------> D(5) -----^
```

Specifically, the edges are:

```text
0 -> 2
1 -> 2
1 -> 3
2 -> 4
3 -> 4
4 -> 5
```

Work:

\[
W=2+3+4+5+2+3=\boxed{19}.
\]

Earliest start and earliest finish times:

| ID | start | finish | Reason |
| ---: | ---: | ---: | --- |
| 0 | 0 | 2 | Source |
| 1 | 0 | 3 | Source |
| 2 | 3 | 7 | Waits for max(finish 0, finish 1)=3 |
| 3 | 3 | 8 | Waits for finish 1=3 |
| 4 | 8 | 10 | Waits for max(finish 2, finish 3)=8 |
| 5 | 10 | 13 | Waits for finish 4=10 |

Therefore:

\[
\boxed{S=13}.
\]

A critical path:

\[
\boxed{1\to3\to4\to5}
\]

with total weight:

\[
3+5+2+3=\boxed{13}.
\]

Although there are six tasks, the work/span parallelism is only:

\[
\boxed{\frac{19}{13}\approx1.461538}.
\]

Adding dozens of processors cannot shorten the mandatory 13-unit task chain in this model.

---

## 4. Two Lower-Bound Laws: Work Law and Span Law

Let `T_P` be the completion time of a DAG on P identical processors, each executing 1 unit of work per unit time, under an execution schedule that respects dependencies.

### 4.1. Work Law

All processors together can execute at most P units of work per unit time. To complete W units:

\[
\boxed{T_P\ge\frac WP}.
\]

For example, W=100, P=4 ⇒ it cannot finish faster than 25 time units, even if every task is independent.

### 4.2. Span Law

Every task along a dependency path of length S must complete in sequence. Hence:

\[
\boxed{T_P\ge S}.
\]

For example, W=100, S=40, P=100 ⇒ it still cannot finish faster than 40 units merely by having 100 processors.

### 4.3. Combined Bound

\[
\boxed{T_P\ge\max(W/P,S).}
\]

When task durations are discrete integers, the work bound can be rounded up:

\[
\boxed{T_P\ge\max(\lceil W/P\rceil,S).}
\]

**A lower bound is not a scheduling algorithm.** It states what time cannot be beaten, not that a schedule necessarily achieves the exact bound.

### 4.4. Bound on Ideal Speedup

In the ideal model, sequential execution of the same DAG takes time `T_1=W`, and:

\[
Speedup(P)=\frac{T_1}{T_P}.
\]

From the two lower bounds:

\[
\boxed{
Speedup(P)\le\min\left(P,\frac WS\right)
}
\]

provided S>0.

Here `W/S` is the **average parallelism**, or the speedup limit imposed by the critical path of a fixed DAG as more processors are added.

Do not interpret `W/S` as the actual number of cores busy simultaneously at every instant. For instance, one level of a tree has four independent additions, the next has two, and the last has one; the number of ready tasks varies over time.

### 4.5. When W or S Equals 0

If the model counts only additions, the one-element sum problem has:

\[
W=0,\quad S=0
\]

because no additions are needed. Then `W/S=0/0` is **undefined**. That does not imply the real program runs in 0 ns: reading values, function calls, allocations, and so on still take time.

Only use the ratio `W/S` when S>0 and work and span are defined consistently.

---

## 5. Brent's Theorem and Greedy Scheduling

Lower bounds alone do not specify how to execute tasks. A foundational result in DAG scheduling is the **work–span / Brent's theorem**, commonly stated in the unit-task model with greedy scheduling.

### 5.1. Greedy Schedule

At each time step, select **up to P ready tasks** to execute. A task is ready if all of its predecessors have completed.

"Greedy" here means:

- If at least P tasks are ready, keep all P processors busy.
- If fewer than P tasks are ready, execute all of them; never intentionally leave ready tasks delayed while processors sit idle.

### 5.2. Upper Bound in the Unit-Task Model

With W unit tasks and span S steps, a greedy schedule satisfies:

\[
\boxed{
T_P\le\frac{W-S}{P}+S
}
\]

in the corresponding time model; a looser form follows immediately:

\[
\boxed{T_P\le\frac WP+S.}
\]

In discrete time steps, T_P is an integer step count; the inequality remains valid with a real-valued right-hand side, and ceiling variants may appear depending on the formulation.

### 5.3. Proof Idea

Partition the time steps into:

- **Full steps**: execute P tasks.
- **Non-full steps**: fewer than P tasks are ready, and all of them execute.

In a non-full step, every ready task is executed. Any critical path in the **remaining DAG** must start at a ready task, so the remaining span decreases by at least 1. Therefore, there are **at most S non-full steps**.

Let F be the number of full steps and I be the number of non-full steps. Total work satisfies:

\[
W\ge PF+I
\]

because each full step completes P tasks and each non-full step completes at least 1 task.

Hence:

\[
F\le\frac{W-I}{P}.
\]

Total time:

\[
T_P=F+I
\le\frac WP+\left(1-\frac1P\right)I.
\]

Since I≤S:

\[
\boxed{
T_P\le\frac WP+\left(1-\frac1P\right)S
=\frac{W-S}{P}+S.
}
\]

### 5.4. Scope of the Theorem

This analysis applies to a model of **unit-cost DAG tasks, P identical processors, and zero overhead**. For tasks with heterogeneous durations, preemption, communication, memory contention, or scheduler overhead, you must specify the model and apply appropriate bounds; do not take the formula literally as a guarantee of Java wall-clock time.

**Brent's theorem does not guarantee that every arbitrary schedule meets this bound.** A schedule that deliberately delays ready work can be much slower.

### 5.5. When P Becomes Very Large

The lower bound `T_P\ge S` persists. As `P\to\infty`, the `W/P` term approaches 0, but the critical path does not disappear.

Thus reducing span is often just as important as reducing work. An algorithm with good work but linear span can scale very poorly when P is large.

---

## 6. Quantitative Example: Eight-Element Reduction

Count only **additions** for a sequence of eight values.

### 6.1. Sequential Addition

- Work: `W=7` additions.
- Span: `S=7` additions.
- Parallelism: `W/S=1`.

Even with P=8 processors, the critical path still requires 7 additions in this model. **There is no independent addition structure** to exploit.

### 6.2. Tree Addition

For n=8 (a power of two):

\[
\boxed{W=n-1=7}.
\]

Balanced tree depth:

\[
\boxed{S=\log_2 n=3}.
\]

Parallelism:

\[
\boxed{W/S=7/3\approx2.333333}.
\]

The levels require 4, 2, and 1 additions respectively, and operations within the same level are independent.

### 6.3. Bounds with P Processors

| P | Integer lower bound max(ceil(W/P),S) | Level-by-level schedule | Schedule speedup | Efficiency |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 7 | 7 | 7/7 = 1 | 1 |
| 2 | 4 | 4 | 7/4 = 1.75 | 7/8 = 0.875 |
| 4 | 3 | 3 | 7/3 ≈ 2.333333 | 7/12 ≈ 0.583333 |
| 8 | 3 | 3 | 7/3 ≈ 2.333333 | 7/24 ≈ 0.291667 |

**Computing the level schedule:** with m independent additions in a level, P processors need `\lceil m/P\rceil` steps. Levels execute sequentially:

\[
T_P^{\mathrm{level}}
=\sum_{\ell}\left\lceil\frac{m_\ell}{P}\right\rceil.
\]

For P=2:

\[
\lceil4/2\rceil+\lceil2/2\rceil+\lceil1/2\rceil
=2+1+1=\boxed4.
\]

For P=4:

\[
1+1+1=\boxed3.
\]

In this example, the level-by-level schedule matches the lower bound exactly. However, do not generalize that **every DAG** or **every level schedule** achieves `max(W/P,S)`.

### 6.4. Why Is P=8 No Faster Than P=4?

The final level has only **one** addition; the critical path has three levels. Going from P=4 to P=8 cannot execute that single final addition before its two child results are ready.

Extra processors do not alter the dependency structure and therefore **cannot eliminate span**.

### 6.5. When n Is Not a Power of Two

We can split nearly evenly into two halves and recurse:

- Work remains n−1 additions if each element is combined once.
- Span for a nearly balanced binary tree:
  \[
  \boxed{\lceil\log_2 n\rceil}
  \]
  additions on the longest path, when n≥2 and each internal node is one addition.

For example, n=6 has 5 additions and span 3; there is no need to pad to eight elements with dummy additions if the tree split supports unequal halves.

---

## 7. Work-Efficient vs. Span-Efficient

When optimizing for parallelism, do not count only the number of levels.

### 7.1. Work-Efficient

A parallel algorithm is **work-efficient** if its total work has the same asymptotic order as the best sequential algorithm being compared.

For example, reduction:

- Sequential: O(n) additions.
- Parallel tree: O(n) additions.
- Span drops from O(n) to O(log n).

This is good design: **reducing span without asymptotically increasing work**.

### 7.2. Span-Efficient

A span-efficient algorithm has a short dependency chain. However, some algorithms reduce span by performing redundant computations.

For example, computing all prefix sums by independently computing `sum(a[0..i])` for every i:

- If each prefix is computed with its own tree, the span of each query can be O(log n).
- Total work across n separate prefixes can be O(n²), because elements are summed repeatedly.

Speed with few processors can be **worse** than a work-efficient algorithm, despite having small span.

### 7.3. Optimizing Both Objectives Together

Suppose two algorithms solve the same problem:

| Algorithm | Work | Span |
| --- | --- | --- |
| A | O(n) | O(n) |
| B | O(n) | O(log n) |
| C | O(n log n) | O(log n) |

For sufficiently large P and ignoring overhead, B is typically attractive: it dramatically reduces span without asymptotically multiplying work. C is unlikely to beat B because its span is comparable while its work is larger.

Neither metric alone suffices when targeting execution time on finite P.

---

## 8. Reduction vs. Prefix Scan

### 8.1. Reduction

Input:

```text
[1,2,3,4,5,6,7,8]
```

Single output:

```text
36
```

A tree-based sum reduction has:

\[
W=n-1,\quad S=O(\log n).
\]

### 8.2. Prefix Scan

**Inclusive prefix scan** produces all prefix sums:

```text
Input:  [1,2,3,4,5,6,7,8]
Output: [1,3,6,10,15,21,28,36]
```

The output has n values, unlike reduction.

### 8.3. Hillis–Steele Scan

In round k, each element adds a value `2^k` positions away from **the previous round's array**, requiring a snapshot or double buffer to avoid reading values already updated in the same round.

- Span: O(log n) parallel rounds.
- Work: O(n log n) additions.

This is an example of reducing span while **not being work-efficient** compared with O(n) sequential scan.

### 8.4. Blelloch Scan

Blelloch's algorithm uses two phases:

1. **Upsweep:** aggregate partial sums up the tree.
2. **Downsweep:** distribute appropriate prefixes down the tree.

For addition with a complete, proper implementation:

\[
\boxed{W=O(n),\quad S=O(\log n).}
\]

This is a work-efficient parallel scan, typically presented first as an **exclusive scan** (the value at i is the sum of elements strictly before i). It can be converted to inclusive by adding `a[i]` to the exclusive result.

**Do not confuse reduction with scan:** reduction outputs one value, scan outputs n values; work accounting differs accordingly.

### 8.5. The Operator Must Be Associative

Reduction and scan trees can regroup parentheses when the operator is **associative**:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Mathematical integer addition is associative. However, for finite `double`, reordering additions can alter result bits due to rounding; a parallel sum may differ slightly from a sequential sum without any race condition.

For `long` integers, addition can overflow; use `Math.addExact` to detect overflow rather than silently wrapping around if the application requires exact mathematical sums within the `long` range.

---

## 9. Speedup, Efficiency, and Measurement Models

### 9.1. Speedup

For the same problem of fixed size and the same correctness criterion:

\[
\boxed{
Speedup(P)=\frac{T_{\mathrm{seq}}}{T_P}.
}
\]

Here `T_{\mathrm{seq}}` should be a clearly specified sequential baseline; it is not necessarily identical to work W if the baseline uses a different algorithm or environment.

For example, with an 80 ms baseline and a P=4 version taking 25 ms:

\[
Speedup(4)=80/25=3.2.
\]

### 9.2. Efficiency

\[
\boxed{
Efficiency(P)=\frac{Speedup(P)}P.
}
\]

For example, speedup 3.2 on P=4:

\[
Efficiency=3.2/4=0.8=80\%.
\]

Efficiency indicates how effectively the capacity of P processors is utilized **relative to the chosen baseline**, not the OS-reported CPU utilization percentage.

### 9.3. Theory Differs from Real Measurements

In the ideal DAG model with the same work:

\[
T_1=W,\qquad T_\infty=S.
\]

In real executions, however, there are:

- Task creation and teardown.
- Work splitting, synchronization, and `join`.
- Cache misses, memory bandwidth, and memory latency.
- Thread contention.
- OS scheduler, CPU frequency scaling.
- GC, JIT warmup, and object allocation in Java.

Therefore, never treat `W/S` as **measured** speedup. It is a structural bound under explicit assumptions.

### 9.4. Experimental Superlinear Speedup

Occasionally measurements show `Speedup(P)>P` because cache footprint or system factors change when using more processors. That does not refute the work law in a **fixed ideal model**: when comparing real configurations, memory/cache costs and even effective work may differ.

Analyze and report the benchmark setup instead of claiming the theorem is broken.

---

## 10. Amdahl's Law: The Sequential Fraction

In a simple model, suppose:

- A fraction `f` of a program's sequential time **cannot be parallelized**.
- The remaining fraction `1-f` can be divided evenly and ideally across P processors.
- No new overhead is introduced.

Then:

\[
\boxed{
Speedup_{\mathrm{Amdahl}}(P)
\le\frac{1}{f+(1-f)/P}.
}
\]

When this ideal model satisfies its assumptions, the ≤ sign becomes the model's predicted value.

### 10.1. Example: f=0.2 and P=8

\[
S_8\le\frac{1}{0.2+0.8/8}
=\frac1{0.3}
=\boxed{3.333333\ldots}.
\]

Even as processor count grows without bound:

\[
\lim_{P\to\infty}S_P\le\frac1f.
\]

With f=0.2:

\[
\boxed{S_\infty\le5.}
\]

**Having eight cores does not guarantee running eight times faster.**

### 10.2. Relationship to Work/Span

Amdahl views a program as two parts ("serial + evenly divisible"); work/span examines the **entire dependency graph**.

In some modeled cases, a DAG's span consists of a serial portion plus the dependency path inside the divisible portion; both perspectives help pinpoint bottlenecks. However, **f does not automatically equal S/W in every problem**, because Amdahl's f is defined in terms of a serial component and baseline speed assumptions, whereas a DAG can have richer dependency structures than one serial segment followed by a perfectly parallel segment.

### 10.3. Reducing the Serial Fraction Has High Impact

When f shrinks, the `1/f` limit rises rapidly. Sometimes optimizing a **non-parallelizable segment** (locks, barriers, serial initialization, final merge) yields greater speedup than adding more threads.

---

## 11. Gustafson's Law and Strong/Weak Scaling

### 11.1. Strong Scaling

**Strong scaling**: keep problem size fixed, increase processor count P, and observe how execution time changes.

Ideal algorithm work W and span S can be treated as fixed. As P increases, the `W/P` bound shrinks, while `S` does not, eventually hitting the critical-path limit.

### 11.2. Weak Scaling

**Weak scaling**: scale problem size with processor count, typically keeping work per processor roughly constant.

Because W—and possibly S—**change with problem size**, a system can process larger datasets in roughly the same time even when speedup on a fixed input stops growing.

Do not cite a weak-scaling plot as direct evidence of strong-scaling speedup.

### 11.3. Gustafson's Law

In a scaled-size model, let α denote the **fraction of serial time in the parallel run on P processors**, defined relative to runtime at configuration P in the model. The scaled speedup formula is commonly written:

\[
\boxed{
S_{\mathrm{Gustafson}}(P)=P-\alpha(P-1).
}
\]

If α=0.1 and P=8:

\[
S_G=8-0.1\cdot7=\boxed{7.3}.
\]

**α in Gustafson's law is not necessarily the same quantity as f in Amdahl's law**, because they are measured and defined in different baseline models. Do not plug values interchangeably between the two formulas and claim they contradict each other.

### 11.4. Application Scenarios

Processing 100 large images on four machines instead of 25 images on one machine in roughly the same time is a weak-scaling observation.

Conversely, keeping the exact same 100 images and scaling from one to four machines to compare completion times is strong scaling. Be explicit about whether you are optimizing **single-job latency** or **system throughput**.

---

## 12. Parallelization with Overhead: Extended Model

A practical approximation:

\[
T_P\approx\frac WP + \text{dependency term}
+\text{overhead}(P,n).
\]

This is a mental model, **not an exact universal equation**. The "dependency term" must not mechanically add S if critical-path work was already counted in W/P; work/span lower bounds use `max(W/P,S)`, while Brent's theorem gives an upper bound in another model.

Overhead can arise from:

### 12.1. Creating Tasks That Are Too Small

If a single addition takes a few CPU cycles while each `fork` requires task, queue, and `join` management, creating a task per addition is usually **more expensive than computing sequentially** for small n.

Choose a **threshold**: when a range is small enough, process it directly inside one task instead of splitting further.

### 12.2. Over-Synchronization

If many tasks must enter a `synchronized` block to update a global sum, they can serialize into a dependency chain via the lock.

Good reductions let each task compute a **private partial sum**, then merge at well-defined dependency points in the tree. Avoid having all threads increment a shared variable without synchronization or with heavy contention.

### 12.3. Race Condition

For example:

```java
// Unsafe if multiple threads execute concurrently:
sharedSum += partial;
```

Non-atomic read–modify–write under concurrency; some updates can be lost.

The Java code in this lesson uses `RecursiveTask<Long>` returning each branch's result and calling `join` before adding, avoiding shared sum variables to prevent data races.

### 12.4. False Sharing

Two threads may modify **two distinct variables** that happen to sit on the same cache line. Hardware then continually transfers cache-line ownership between cores, degrading throughput.

This is a performance bottleneck rather than a logical correctness bug. Techniques such as padding, data partitioning, and reducing shared updates can help, but should be measured on target hardware.

### 12.5. Memory Bandwidth and Locality

Many cores simultaneously reading large datasets can saturate RAM bandwidth. Beyond that point, increasing P does not scale throughput linearly. Contiguous regional access, fewer allocations, and avoiding unnecessary copies often matter greatly.

### 12.6. Load Imbalance

If one task is very heavy while others are tiny, many workers sit idle waiting for the heavy task. Total work may be large, yet **unevenly distributed**.

Balanced splitting and dynamic scheduling can reduce load skew, but cannot eliminate true dependencies on the critical path.

---

## 13. Work Stealing in ForkJoinPool

Java's **ForkJoinPool** supports tasks splitting into subtasks; idle workers can pull tasks from other workers' queues (*work stealing*) to improve load balance.

A standard pattern:

```text
compute(segment):
    if segment small:
        process sequentially
    else:
        split into left and right
        left.fork()
        rightResult = right.compute()
        leftResult = left.join()
        return combine(leftResult, rightResult)
```

### 13.1. What Do `fork` and `join` Mean?

- `fork()` schedules a task so it can execute concurrently.
- Calling `compute()` on the right branch keeps the current thread doing useful work instead of sitting idle.
- `join()` retrieves the left branch's result, **waiting** if it has not finished yet.
- `combine` is performed only after both child results are valid.

This matches the reduction tree: the two branches are independent until their partial sums need to be added.

### 13.2. `ForkJoinPool(4)` Does Not Guarantee Speedup 4

Setting parallelism=4 specifies the pool's target worker count; it **does not** promise that four physical cores will run concurrently at full speed or yield a 4× speedup.

With only eight input elements, task creation and `ForkJoinPool` overhead exceed the additions themselves. This example is **correct with respect to the dependency model**, not a speed benchmark.

### 13.3. Threshold Controls Granularity

With threshold=2:

- A task processes a segment of length 1 or 2 sequentially.
- Longer segments are split nearly evenly.
- For n=8, there are four leaf segments of length 2; each leaf performs one addition, followed by three combining additions at internal nodes.

Total remains:

\[
W=4\cdot1+3=7.
\]

Span from leaves to root:

\[
S=1+1+1=3.
\]

With a larger threshold, fewer tasks are created, but sequential span at the leaves can grow. With too small a threshold, task-management overhead rises. Choose the threshold by **measuring on real data sizes and hardware**.

---

## 14. Java 17+: DAG Analysis and ForkJoin Reduction

Standalone file: **`WorkSpanSpeedupDemo.java`**.

The program includes:

1. `ReductionTask` using `RecursiveTask<Long>`, halving the array and combining partial sums after `join`.
2. `profileReduction` computing **work/span on the addition tree** created by the tasks, counting additions only and **not** including `fork`, `join`, or memory-read costs.
3. `levelRounds` simulating a **level-by-level** schedule for power-of-two reductions, without pretending to measure runtime.
4. `analyzeDag` using Kahn + DP to compute work, span, and a critical path for a DAG with positive task durations.
5. `idealLowerBound` computing `max(ceil(W/P),S)` for integer task durations.
6. An Amdahl example (`f=0.2`, `P=8`), cyclic DAG rejection, and invalid processor-count rejection.
7. A single-element addition case where **addition-counting work/span is 0/0**.

### 14.1. Complete Source Code

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public final class WorkSpanSpeedupDemo {

    // Work/span counts ADDITIONS ONLY, not task overhead.
    public record Profile(long work, int span) {
    }

    public record DagAnalysis(
            long work,
            long span,
            int[] criticalPath) {
    }

    public static final class ReductionTask
            extends RecursiveTask<Long> {

        private final long[] values;
        private final int lo;
        private final int hi;
        private final int threshold;

        public ReductionTask(
                long[] values,
                int lo,
                int hi,
                int threshold) {

            if (values == null
                    || lo < 0
                    || hi > values.length
                    || lo >= hi
                    || threshold < 1) {
                throw new IllegalArgumentException(
                        "Invalid reduction task");
            }

            this.values = values;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            int length = hi - lo;

            if (length <= threshold) {
                // The first input needs no addition.
                long total = values[lo];

                for (int i = lo + 1; i < hi; i++) {
                    total = Math.addExact(total, values[i]);
                }

                return total;
            }

            int mid = lo + length / 2;

            ReductionTask left =
                    new ReductionTask(
                            values, lo, mid, threshold);

            ReductionTask right =
                    new ReductionTask(
                            values, mid, hi, threshold);

            // Left may run on another worker.
            left.fork();

            // Current worker keeps doing useful work.
            long rightTotal = right.compute();

            // Join is a dependency boundary.
            long leftTotal = left.join();

            return Math.addExact(leftTotal, rightTotal);
        }
    }

    // Describes the arithmetic dependency tree only.
    public static Profile profileReduction(
            int length, int threshold) {

        if (length < 1 || threshold < 1) {
            throw new IllegalArgumentException(
                    "Length and threshold must be positive");
        }

        if (length <= threshold) {
            return new Profile(length - 1L, length - 1);
        }

        int leftLength = length / 2;
        int rightLength = length - leftLength;

        Profile left =
                profileReduction(leftLength, threshold);

        Profile right =
                profileReduction(rightLength, threshold);

        long work = Math.addExact(
                Math.addExact(left.work(), right.work()),
                1L);

        int span = Math.addExact(
                Math.max(left.span(), right.span()),
                1);

        return new Profile(work, span);
    }

    // A particular level-by-level schedule.
    // Valid for a complete balanced power-of-two tree.
    public static long levelRounds(int n, int processors) {
        if (n < 1
                || (n & (n - 1)) != 0
                || processors < 1) {
            throw new IllegalArgumentException(
                    "n must be power of two; P >= 1");
        }

        long rounds = 0L;

        for (int ready = n / 2; ready > 0; ready /= 2) {
            long required = ready / processors;

            if (ready % processors != 0) {
                required++;
            }

            rounds = Math.addExact(rounds, required);
        }

        return rounds;
    }

    // P-processor theoretical LOWER bound.
    public static long idealLowerBound(
            long work, long span, int processors) {

        if (work < 0L
                || span < 0L
                || processors < 1) {
            throw new IllegalArgumentException(
                    "Invalid work/span/P");
        }

        long workBound = work / processors;

        if (work % processors != 0L) {
            workBound++;
        }

        return Math.max(workBound, span);
    }

    // Longest weighted path on an acyclic task graph.
    // Edge u->v means v waits for u.
    public static DagAnalysis analyzeDag(
            long[] duration, int[][] edges) {

        if (duration == null
                || duration.length == 0
                || edges == null) {
            throw new IllegalArgumentException(
                    "Need nonempty tasks and edge list");
        }

        int n = duration.length;

        List<List<Integer>> outgoing = new ArrayList<>();
        int[] indegree = new int[n];
        long[] earliestStart = new long[n];
        int[] predecessor = new int[n];

        Arrays.fill(predecessor, -1);

        long work = 0L;

        for (int v = 0; v < n; v++) {
            if (duration[v] <= 0L) {
                throw new IllegalArgumentException(
                        "Task durations must be positive");
            }

            work = Math.addExact(work, duration[v]);
            outgoing.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException(
                        "Edge must have two endpoints");
            }

            int from = edge[0];
            int to = edge[1];

            if (from < 0 || from >= n
                    || to < 0 || to >= n) {
                throw new IllegalArgumentException(
                        "Edge endpoint out of bounds");
            }

            outgoing.get(from).add(to);
            indegree[to]++;
        }

        ArrayDeque<Integer> queue = new ArrayDeque<>();

        for (int v = 0; v < n; v++) {
            if (indegree[v] == 0) {
                queue.addLast(v);
            }
        }

        int processed = 0;
        long span = 0L;
        int endpoint = -1;

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            processed++;

            long finish = Math.addExact(
                    earliestStart[u], duration[u]);

            if (finish > span) {
                span = finish;
                endpoint = u;
            }

            for (int v : outgoing.get(u)) {
                if (finish > earliestStart[v]) {
                    earliestStart[v] = finish;
                    predecessor[v] = u;
                }

                indegree[v]--;

                if (indegree[v] == 0) {
                    queue.addLast(v);
                }
            }
        }

        if (processed != n) {
            throw new IllegalArgumentException(
                    "Dependency graph has a cycle");
        }

        // Reconstruct one critical path.
        ArrayList<Integer> backwards = new ArrayList<>();

        for (int v = endpoint; v != -1;
                v = predecessor[v]) {
            backwards.add(v);
        }

        int[] path = new int[backwards.size()];

        for (int i = 0; i < backwards.size(); i++) {
            path[i] = backwards.get(
                    backwards.size() - 1 - i);
        }

        return new DagAnalysis(work, span, path);
    }

    public static void main(String[] args) {
        long[] values = {1, 2, 3, 4, 5, 6, 7, 8};
        int threshold = 2;
        int workers = 4;

        ForkJoinPool pool = new ForkJoinPool(workers);
        long sum;

        try {
            sum = pool.invoke(
                    new ReductionTask(
                            values, 0, values.length,
                            threshold));
        } finally {
            pool.shutdown();
        }

        Profile reduction =
                profileReduction(values.length, threshold);

        System.out.println(
                "Input: " + Arrays.toString(values));
        System.out.println("Parallel sum: " + sum);
        System.out.println(
                "Reduction arithmetic work: "
                        + reduction.work());
        System.out.println(
                "Reduction arithmetic span: "
                        + reduction.span());

        System.out.printf(
                Locale.ROOT,
                "Reduction parallelism: %.6f%n",
                (double) reduction.work() / reduction.span());

        for (int p : new int[] {1, 2, 4}) {
            System.out.println(
                    "Reduction lower bound P=" + p + ": "
                            + idealLowerBound(
                                    reduction.work(),
                                    reduction.span(),
                                    p));
        }

        System.out.println(
                "Level schedule P=2: "
                        + levelRounds(8, 2));
        System.out.println(
                "Level schedule P=4: "
                        + levelRounds(8, 4));

        long[] durations = {2, 3, 4, 5, 2, 3};
        int[][] edges = {
                {0, 2},
                {1, 2},
                {1, 3},
                {2, 4},
                {3, 4},
                {4, 5}
        };

        DagAnalysis dag = analyzeDag(durations, edges);

        System.out.println("DAG work: " + dag.work());
        System.out.println("DAG span: " + dag.span());
        System.out.println(
                "DAG critical path: "
                        + Arrays.toString(dag.criticalPath()));
        System.out.println(
                "DAG lower bound P=2: "
                        + idealLowerBound(
                                dag.work(), dag.span(), 2));

        System.out.printf(
                Locale.ROOT,
                "DAG parallelism: %.6f%n",
                (double) dag.work() / dag.span());

        double f = 0.2;
        int p = 8;
        double amdahl = 1.0 / (f + (1.0 - f) / p);

        System.out.printf(
                Locale.ROOT,
                "Amdahl f=0.2 P=8: %.6f%n",
                amdahl);

        boolean cycleRejected = false;

        try {
            analyzeDag(
                    new long[] {1, 1},
                    new int[][] {{0, 1}, {1, 0}});
        } catch (IllegalArgumentException ex) {
            cycleRejected = true;
        }

        System.out.println(
                "Cycle rejected: " + cycleRejected);

        boolean invalidPRejected = false;

        try {
            idealLowerBound(10, 5, 0);
        } catch (IllegalArgumentException ex) {
            invalidPRejected = true;
        }

        System.out.println(
                "Invalid P rejected: " + invalidPRejected);

        long singleton = new ReductionTask(
                new long[] {42}, 0, 1, 2).compute();

        Profile one = profileReduction(1, 2);

        System.out.println("Singleton sum: " + singleton);
        System.out.println(
                "Singleton arithmetic work/span: "
                        + one.work() + "/" + one.span());
    }
}
```

### 14.2. Compiling and Running

Requires **JDK 17 or later**:

```bash
javac WorkSpanSpeedupDemo.java
java WorkSpanSpeedupDemo
```

**Expected stdout:**

```text
Input: [1, 2, 3, 4, 5, 6, 7, 8]
Parallel sum: 36
Reduction arithmetic work: 7
Reduction arithmetic span: 3
Reduction parallelism: 2.333333
Reduction lower bound P=1: 7
Reduction lower bound P=2: 4
Reduction lower bound P=4: 3
Level schedule P=2: 4
Level schedule P=4: 3
DAG work: 19
DAG span: 13
DAG critical path: [1, 3, 4, 5]
DAG lower bound P=2: 13
DAG parallelism: 1.461538
Amdahl f=0.2 P=8: 3.333333
Cycle rejected: true
Invalid P rejected: true
Singleton sum: 42
Singleton arithmetic work/span: 0/0
```

### 14.3. Why Does the Parallel Result Still Equal 36?

`ReductionTask` splits the array into two non-overlapping halves. Each subtask only **reads** the input data and never modifies the array or a global sum variable. After both branches finish, their results are combined via:

```java
return Math.addExact(leftTotal, rightTotal);
```

No addition is dropped, no element is double-counted, and `join` ensures `leftTotal` is a completed result before it is used.

### 14.4. Work and Span Are Analyzed, Not Measured

`profileReduction` models the **addition** structure:

- A segment of length L≤threshold is summed sequentially, so work=L−1 and span=L−1.
- A larger segment is split in two; both branches can run concurrently, followed by one combining addition, so:
  \[
  W(L)=W(L_1)+W(L_2)+1,
  \]
  \[
  S(L)=\max(S(L_1),S(L_2))+1.
  \]

For eight numbers with threshold=2:

\[
W=7,\qquad S=3.
\]

These are **quantities in the addition DAG**, not milliseconds or nanoseconds of `ForkJoinPool`. Task creation, buffer/array accesses, and scheduler overhead are not included in the profile.

### 14.5. Counting Work Correctly When a Leaf Uses a Loop

A leaf in the program begins with:

```java
long total = values[lo];
```

and adds each remaining element. Thus a leaf of length L performs **L−1 additions**, not L additions onto an initial 0 accumulator. Both the profile model and the Java code agree on this counting rule.

### 14.6. Role of `Math.addExact`

`Math.addExact` throws `ArithmeticException` if a `long` addition overflows. That is preferable to silent wrap-around when the application requires overflow detection.

In the DAG analyzer, work and finish times also use `Math.addExact` to avoid silent overflow. That does not mean arbitrarily large inputs can run: memory and task counts remain finite.

### 14.7. Kahn's Algorithm and Critical-Path Reconstruction

`analyzeDag` takes two arrays:

- `duration[v]`: positive duration of task v.
- `edges[]`: each pair `{u,v}` means u must finish before v.

The code computes the earliest start for each v, records the predecessor yielding the longest path, and reconstructs a critical path. If a cycle exists, Kahn's algorithm processes fewer than n vertices and explicitly rejects it.

The code does not actually execute those DAG tasks on threads; `analyzeDag` is **theoretical dependency analysis**. Only `ReductionTask` computes a sum using `ForkJoinPool`.

### 14.8. Why Creating Four Workers Does Not Promise Time 3

`Level schedule P=4: 3` is the result of an **idealized schedule where each addition takes one step and overhead is zero**.

The real program must create tasks, read memory, schedule, `fork`, and `join`. A machine might not even have four physical cores; pool configuration is only one factor. Hence we never print a millisecond duration "3" and claim it was measured.

### 14.9. Applicability Limits of the Program

- The reduction input array must be **non-empty**; empty input is rejected.
- `threshold≥1`.
- `profileReduction` models additions, giving work/span 0 for a single element.
- `levelRounds` applies only when n is a **power of two**.
- DAG tasks must have positive durations, edge IDs within bounds, and no cycles.
- DAG weights are **abstract time units**, not necessarily real wall-clock times on a system.
- When a DAG has multiple tied critical paths, the code returns one specific path determined by queue order.
- `ForkJoinPool` is used only for reduction, not as a scheduler for the six-task DAG.

---

## 15. Other Problems Where Span Is the Bottleneck

### 15.1. Frontier-Based BFS

Graph BFS can process many vertices in **the same distance layer** concurrently. However, layer k+1 depends on the discoveries made in layer k.

- Work can be O(V+E) when each vertex/edge is visited a bounded number of times.
- Span is governed by the number of BFS layers, frontier sizes, and synchronization costs.
- A path-like graph has tiny frontiers at each layer, making single-source parallelism difficult even with many cores.

When multiple threads discover the same vertex, visited marking or distance updates must use proper synchronization/atomics; otherwise duplicate work or corrupted data can occur.

### 15.2. Dynamic Programming on a DAG

A recurrence such as:

\[
dp[v]=\max_{u\to v}(dp[u]+w(v))
\]

can be evaluated in topological order. Vertices whose predecessors are all ready and that are mutually independent can execute in parallel. Yet the dependency critical path remains a lower bound.

Not all "vertices with distinct indices" can run simultaneously if dependency edges connect them.

### 15.3. Matrices and Dot Products

Matrix multiplication allows many output cells to be computed independently. However, each output cell requires summing many products; if accumulated sequentially, each cell's span grows with the inner dimension. Using tree reduction per cell lowers span with similar asymptotic work.

Actual runtime is still dominated by locality, cache blocking, and memory bandwidth; an algorithm with very low theoretical span may still run slowly if RAM access is inefficient.

### 15.4. Pipelines

A pipeline has ordered processing stages (read, decode, transform, write). Different data items can occupy different stages concurrently, boosting **throughput**.

However, the **latency** of a single item still traverses all dependent stages sequentially. Increasing completed items per second via pipelining does not necessarily shorten the dependency path of an individual item.

---

## 16. Choosing an Algorithm Based on W and S

Suppose several designs share the same computational goal:

| Option | Work | Span | Notes |
| --- | --- | --- | --- |
| A | O(n) | O(n) | Low overhead, little parallelism |
| B | O(n) | O(log n) | Work-efficient, low span |
| C | O(n log n) | O(log n) | Similar span to B, extra work |
| D | O(n) | O(√n) | Middle ground between A and B |

At P=1, work is typically decisive. At very large P, span becomes more critical. For finite P, you must consider **both W/P and S**, in addition to overhead.

### 16.1. Choosing an Algorithm for P

Not every increase in P pays off. If `W/S≈2`, scaling from 4 to 64 workers mostly increases overhead.

Conversely, when `W/S` is huge yet tasks are too small or unevenly split, the program can still fall well short of ideal speed. The bottleneck then lies in **task creation and scheduling**, not just the abstract DAG.

### 16.2. Reducing Span May Require Changing the Algorithm

Sequential addition of n numbers has span n−1; wrapping it in a thread does not reduce span. Reducing span requires **changing the dependency structure**, such as switching from a sequential accumulator to a reduction tree.

Likewise, replacing a `for` loop with `parallel()` does not automatically make a sequentially dependent recurrence independent.

### 16.3. Practical Parallelism Checklist

A checklist:

1. What are each task's inputs?
2. Which tasks must run before which others?
3. Which results can be computed independently?
4. Is combining results associative?
5. How much does work increase compared with the best sequential algorithm?
6. How long is the remaining span?
7. Is task granularity large enough to amortize overhead?
8. Is there shared mutable state, locking, or contention?
9. Does data layout have enough locality to avoid memory bottlenecks?
10. Does P match core counts and resource limits?

---

## 17. Independent Testing

### 17.1. Reduction Correctness

For small arrays, compute the sequential sum with an independent loop and compare against `ForkJoinPool.invoke`.

Compare integers within the `long` range. With floating-point numbers, parallel results may differ by a few bits due to summation order even when the mathematical model is sound.

### 17.2. Reduction Tree Work

For all n≥1 and threshold≥1, if the tree partitions into non-empty ranges, each element appears once, and each merge of two sums performs one addition, then:

\[
\boxed{W=n-1}.
\]

This can be verified with the profile function for n=1..60 across various thresholds.

An independent model checked **600 combinations** of n from 1 to 60 and threshold from 1 to 10: work always equaled n−1, and span never exceeded work (for n≥1).

### 17.3. Critical Path Oracle

On small DAGs, one can **enumerate all paths** from sources to sinks to find the maximum total weight and compare against topological DP. Path enumeration has high complexity and is only suitable for small tests.

Alternatively, generate a pre-topologically-ordered DAG with `edges` directed strictly from smaller IDs to larger IDs, compute DP in ID order, and compare against Kahn's algorithm. Avoid building an oracle with the exact same logic and indexing mistakes as the implementation under test.

### 17.4. Cycle Test

```text
0 -> 1
1 -> 0
```

No topological order exists. `analyzeDag` must reject it rather than returning a finite span as if valid.

### 17.5. Multi-Source DAG Test

For example:

```text
0 -> 2
1 -> 2
```

Tasks 0 and 1 can start simultaneously. `start[2]` is the max finish of 0 and 1, not the sum of their finishes.

If an algorithm sums the durations of **all predecessors** to get start time, it computes span incorrectly.

### 17.6. Edge-Free DAG Test

For three tasks with durations [2,5,3] and no edges:

\[
W=2+5+3=10,\quad S=\max(2,5,3)=\boxed5.
\]

All three tasks can start together when three processors are available; span is not 10.

### 17.7. Reduction n=1 Test

For `[42]`, the sum is 42. Counting only additions:

\[
W=0,\quad S=0.
\]

Do not print `W/S`, which would be 0/0.

### 17.8. Non-Power-of-Two n Test

For n=5, the tree splits into parts of size 2 and 3; the sum remains exact, work=4 additions, and span (at threshold 1) equals 3 additions. There is no need to insert dummy elements unless the algorithm explicitly requires padding.

### 17.9. Overflow Test

For data containing `Long.MAX_VALUE` and another positive number, `Math.addExact` detects when an addition exceeds `long`. Never accept a wrapped negative value as the true sum.

If the problem requires summing huge numbers with exact mathematical results, replace `long` with `BigInteger` and re-analyze the overhead/cost model.

### 17.10. Real Benchmark Testing

When measuring Java speed:

- Warm up the JIT before measuring.
- Run multiple trials and report distributions (median, percentiles, or appropriate dispersion).
- Use sufficiently large inputs so overhead does not dominate the computation.
- Include an independent sequential baseline.
- Keep data, machine, and system load consistent.
- Report P, threshold, JDK version, CPU, and data size.
- Account for GC, task allocation, and CPU turbo/frequency scaling.
- Never treat stdout `Level schedule P=4: 3` as actual execution time.

---

## 18. Common Pitfalls

1. **Confusing work with execution time on P processors.**
2. **Confusing span with total work** when tasks are independent.
3. **Confusing span with longest edge count** when vertices have varying durations.
4. **Summing all predecessor durations** instead of taking the max when computing `earliestStart`.
5. **Evaluating a cyclic graph as a DAG** without checking topological ordering.
6. **Considering only critical paths starting at ID 0**, missing other sources.
7. **Forgetting that a DAG can have multiple tied critical paths.**
8. **Assuming n tasks run faster on n cores** without analyzing dependency edges.
9. **Computing W/S when S=0**, causing division by zero.
10. **Treating `W/S` as measured speedup**, which it is not.
11. **Assuming `T_P=max(W/P,S)` is always achieved**, when it is only a lower bound.
12. **Applying Brent's unit-task bound as a Java wall-clock guarantee**, ignoring overhead and uneven tasks.
13. **Assuming every arbitrary scheduler obeys the greedy-schedule bound**, which is false.
14. **Assuming `ForkJoinPool(8)` means eight physical cores always active.**
15. **Spawning a task per tiny addition** and expecting it to beat a loop.
16. **Omitting a threshold**, causing excessive task allocation.
17. **Setting the threshold too high**, leaving most work sequential.
18. **Adding into an unsynchronized shared variable**, causing lost updates.
19. **Using `synchronized`/locks on every single element**, destroying parallelism.
20. **Failing to `join` a task before reading its result**, consuming unready values.
21. **Calling `join` prematurely**, serializing otherwise independent tasks.
22. **Ignoring false sharing and RAM bandwidth**, leading to poor speedup despite clean work/span.
23. **Benchmarking an eight-element program and generalizing about CPU scaling**, where overhead dominates.
24. **Skipping JIT warm-up or reporting a single run**, producing unreliable benchmarks.
25. **Comparing against a baseline using a different algorithm or input without stating it**, invalidating speedup.
26. **Confusing efficiency with OS CPU utilization %**, which are different metrics.
27. **Confusing strong scaling with weak scaling**, comparing non-equivalent workloads.
28. **Substituting Gustafson's α for Amdahl's f unconditionally**, mixing incompatible models.
29. **Claiming Amdahl gives exact speedup for every program**, ignoring its assumptions.
30. **Confusing reduction with prefix scan**, which have different output specifications.
31. **Reordering `double` additions and demanding bitwise equality**, forgetting rounding.
32. **Using a non-associative operator in a reduction tree without re-analysis**, altering results.
33. **Forgetting to detect `long` overflow in integer summation.**
34. **Claiming every low-work parallel algorithm has low span**, which is false.
35. **Optimizing span alone while inflating work excessively**, hurting performance on small P.
36. **Counting Java tasks as equivalent to additions**, wrong whenever threshold ≠ 1.
37. **Failing to state what overhead a profile omits**, miscomparing theory with milliseconds.
38. **Equating pipeline throughput with single-item latency**, which is inaccurate.
39. **Failing to test edgeless or multi-source DAGs**, missing start/finish bugs.
40. **Checking only numeric totals without validating the critical path**, missing reconstruction bugs.
41. **Ignoring task readiness times in a schedule**, violating dependencies.
42. **Failing to distinguish an upper bound of a specific schedule from a lower bound across all schedules.**

---

## 19. Self-Check Exercises

### Exercise 1
What is work W in a task DAG with positive durations?

### Exercise 2
Along which path of a DAG is span S computed?

### Exercise 3
If a DAG has three independent tasks of durations 2, 5, 3, what are W and S?

### Exercise 4
Why does sequential addition of eight numbers have a span of 7 additions?

### Exercise 5
What are the work and span of a balanced addition tree for eight numbers?

### Exercise 6
Explain why two additions at the same level can execute concurrently.

### Exercise 7
Write the work-based lower bound for T_P.

### Exercise 8
Write the span-based lower bound for T_P.

### Exercise 9
Combine both lower bounds into an expression for T_P.

### Exercise 10
With W=100, S=40, P=4, what is the lower bound on T_P?

### Exercise 11
In the T1=W model, what is the ideal upper bound on speedup for P processors?

### Exercise 12
With W=7, S=3, P=4, what is the maximum speedup allowed by the bound?

### Exercise 13
Why is `W/S` not the number of threads running concurrently at every moment?

### Exercise 14
How many steps does a level-by-level schedule take for an eight-number reduction with P=2?

### Exercise 15
How many steps does a level-by-level schedule take for the same reduction with P=4?

### Exercise 16
For P=4 in the previous exercise, what is the efficiency of the level schedule?

### Exercise 17
State the rule of a greedy schedule on a unit-task DAG.

### Exercise 18
Write a Brent bound for a greedy schedule in the unit-task model.

### Exercise 19
Why does a greedy schedule have at most S non-full steps?

### Exercise 20
For the DAG with durations [2,3,4,5,2,3] and edges from Section 3, compute W and S.

### Exercise 21
Name a critical path of that six-task DAG.

### Exercise 22
Can a DAG with a cycle be analyzed by this topological DP?

### Exercise 23
Write the formulas for `start[v]` and `finish[v]`.

### Exercise 24
Why does `start[v]` take the max rather than the sum over predecessors?

### Exercise 25
Compute speedup if sequential takes 80 ms and P=4 takes 25 ms.

### Exercise 26
Compute efficiency for Exercise 25.

### Exercise 27
According to Amdahl's law, what speedup bound do f=0.2, P=8 give?

### Exercise 28
With f=0.2, what is the speedup limit as P→∞?

### Exercise 29
What scaled speedup does Gustafson's law give with α=0.1, P=8?

### Exercise 30
Distinguish strong scaling from weak scaling.

### Exercise 31
How do reduction and inclusive prefix scan outputs differ on [1,2,3,4]?

### Exercise 32
In what asymptotic order of work do Hillis–Steele scan and Blelloch scan differ?

### Exercise 33
Why does calling `fork` not eliminate a dependency between two tasks?

### Exercise 34
State the role of `join` and a case where omitting it can cause a race.

### Exercise 35
What trade-off exists between a small threshold and a large threshold?

### Exercise 36
What risk arises when multiple threads execute `sharedSum += partial` without synchronization?

### Exercise 37
What is false sharing?

### Exercise 38
Why can P=8 be slower than P=4 in practice even with identical W and S?

### Exercise 39
With a single input number, counting only additions, what are W and S, and is W/S defined?

### Exercise 40
Give an independent testing method for critical paths on small DAGs.

### Suggested Answers

1. `W=\sum_{v\in V}w(v)`, the total work of all tasks to execute.
2. A path with the maximum total task weight in the DAG.
3. W=10, S=5.
4. Each addition requires the previous result, creating a 7-step chain.
5. W=7, S=3.
6. There are no direct or indirect mandatory dependency edges between operations at the same level of the defined reduction tree.
7. `T_P\ge W/P`.
8. `T_P\ge S`.
9. `T_P\ge\max(W/P,S)`.
10. `max(100/4,40)=40`.
11. `Speedup(P)\le\min(P,W/S)` when S>0.
12. `min(4,7/3)=7/3≈2.333333`.
13. Because the number of ready tasks varies over time; W/S is the ratio of total work to critical-path length.
14. `2+1+1=4` steps.
15. `1+1+1=3` steps.
16. `(7/3)/4=7/12≈0.583333`.
17. Each step executes up to P ready tasks; no ready task is delayed while a processor is idle.
18. `T_P\le(W-S)/P+S`, or the weaker form `T_P\le W/P+S`.
19. Because in a non-full step every ready task executes, reducing the span of the remaining DAG by at least 1.
20. W=19, S=13.
21. `1\to3\to4\to5` with weight `3+5+2+3=13`.
22. No; cycles must be detected and rejected first because no topological order exists.
23. `start[v]=\max_{u\to v}finish[u]`, with source start 0; `finish[v]=start[v]+w(v)`.
24. Predecessors can execute concurrently; v only needs to wait for the **latest** predecessor to finish.
25. `80/25=3.2`.
26. `3.2/4=0.8=80%`.
27. `1/(0.2+0.8/8)=1/0.3≈3.333333`.
28. `1/f=5`.
29. `8-0.1(8-1)=7.3`.
30. Strong scaling keeps the problem fixed and increases P; weak scaling grows workload proportionally with P.
31. Reduction returns 10; inclusive scan returns `[1,3,6,10]`.
32. Hillis–Steele has O(n log n) work, Blelloch has O(n) work; both have O(log n) span in the standard model.
33. If a child task needs another task's output, it still must wait even if both are submitted to the scheduler.
34. `join` waits for a task's result; omitting synchronization while accessing state written concurrently can read unready data or cause a race.
35. Small thresholds create more parallel tasks with higher overhead; large thresholds have lower overhead but higher sequential leaf span.
36. Lost update / data race, so the total may miss contributions.
37. Distinct data updated by multiple cores sharing the same cache line, increasing coherency traffic.
38. Overhead, contention, memory bandwidth, or cache/GC costs may increase even when dependency bounds stay constant.
39. W=0, S=0; `W/S` is undefined, which does not mean real execution time is 0.
40. Enumerate all paths on small DAGs or run an independent DP oracle in a different topological order and compare maximum weight and path validity.

---

## Takeaways

**Work W** is total work required; **span S** is the length of the mandatory critical path; **parallelism W/S** is structural speedup potential in the ideal model when S>0.

Two laws:

\[
\boxed{
T_P\ge\frac WP,\qquad T_P\ge S.
}
\]

Combined:

\[
\boxed{
T_P\ge\max(W/P,S).
}
\]

In the unit-task DAG model with greedy scheduling, a typical upper bound is:

\[
\boxed{
T_P\le(W-S)/P+S.
}
\]

Hence, for the same ideal DAG:

\[
\boxed{
Speedup(P)\le\min(P,W/S).
}
\]

**Memorable examples:** an eight-number balanced-tree reduction has work 7, span 3, and potential parallelism 7/3; a level schedule takes 4 steps with P=2 and 3 steps with P=4. The six-task DAG in this lesson has W=19, S=13, and critical path `1\to3\to4\to5`, so its speedup potential remains limited regardless of worker count.

To achieve real performance, **reduce span without inflating work excessively**, choose sufficiently large tasks, minimize shared state and synchronization, respect dependencies, and **measure wall-clock time separately** instead of treating work/span numbers as benchmarks.
