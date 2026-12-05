# Available parallelism W/S

When an algorithm runs on multiple processors, the key question is not only how many processors exist, but also how much independent work is ready to execute at each moment. A program may contain millions of operations yet still be hard to speed up if most operations must wait for the result of a previous step.

The work-span model describes parallelism using two quantities:

- **Work \(W\):** the total amount of work of the algorithm, usually the total number of operations or total processing time of all tasks.
- **Span \(S\):** the length of the longest dependency path in the task graph, also called the critical path. This is the minimum time when infinitely many processors are available in an idealized model.

The ratio:

\[
\mathcal{P}=\frac{W}{S}
\]

is called the **available parallelism** (parallelism) of the algorithm. It represents the average degree of parallelism that the algorithm's dependency structure can exploit. If \(W/S\) is small, adding more processors will quickly hit a limit due to the critical path. If \(W/S\) is large, the algorithm has the potential to utilize more processors, although actual efficiency still depends on scheduling, task size, communication, and resource contention.

This lesson develops the work-span model, how to read dependency graphs, how to compute \(W\), \(S\), and \(W/S\), time bounds on \(P\) processors, and then applies them to parallel reduction, array summation, and loops with dependencies. The lesson also distinguishes average parallelism from the number of concurrent tasks at a given instant, and explains why a large theoretical bound does not necessarily produce good speed on real hardware.

This lesson belongs to the **Parallel Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Therefore, when analyzing W/S one must clearly specify the task model, the cost of each task, dependency relations, processor count, and which communication costs are included or omitted. There are no additional notes for this lesson.

## 1. The work-span model

The work-span model views a parallel algorithm as a set of tasks with dependency relations. A task can start only when all of its predecessor tasks have completed.

### 1.1. Work \(W\)

Work is the total amount of work an algorithm must perform if the costs of all tasks are summed:

\[
W=\sum_{v\in V}w(v),
\]

where \(V\) is the set of tasks and \(w(v)\) is the cost of task \(v\).

If every task is an operation with unit cost, \(W=|V|\), i.e., the total number of tasks.

On one processor, no two tasks run concurrently. In the idealized model, the sequential running time is:

\[
T_1=W.
\]

When tasks have different weights, work is the total sequential processing duration of all tasks, not simply the number of nodes.

### 1.2. Span \(S\)

Span is the total cost along the longest dependency path of the task graph:

\[
S=\max_{\pi}\sum_{v\in\pi}w(v),
\]

where \(\pi\) ranges over a valid path from an initial task to a final task.

This longest path is called the **critical path**. A task on the critical path cannot be bypassed by adding processors, because the next task must wait for the previous one.

With infinitely many processors and no scheduling overhead, all independent tasks can run as soon as they are ready. The ideal completion time is then:

\[
T_\infty=S.
\]

Therefore, work measures the total amount of work, while span measures the limit imposed by dependencies.

### 1.3. A small example

Consider the tasks:

- \(A\) and \(B\) are independent.
- \(C\) runs only after \(A\) finishes.
- \(D\) runs only after both \(B\) and \(C\) finish.

If each task takes one unit of time, work is:

\[
W=4.
\]

The longest path is \(A\rightarrow C\rightarrow D\), so:

\[
S=3.
\]

With infinitely many processors, \(A\) and \(B\) run together, followed by \(C\), then \(D\). The ideal time is 3. On one processor, 4 time units are needed.

### 1.4. Task graph

A dependency graph is usually represented by a DAG (directed acyclic graph):

- Nodes are tasks.
- Edge \(u\rightarrow v\) means \(v\) must wait for \(u\).
- A DAG has no cycles because a task cannot cyclically depend on itself.

Example:

~~~text
       A       B
        \     /
          C
          |
          D
~~~

Here \(A\) and \(B\) are independent; \(C\) waits for both; \(D\) waits for \(C\). If each node has cost one, \(W=4\), \(S=3\).

## 2. Available parallelism \(W/S\)

Available parallelism is defined as:

\[
\boxed{\mathcal{P}=\frac{W}{S}}
\]

This quantity is dimensionless if \(W\) and \(S\) are measured in the same unit of work or time.

### 2.1. Interpretation

- Large \(W\) means the algorithm has a large amount of total work.
- Small \(S\) means that work is not arranged into an overly long dependency chain.
- Large \(W/S\) means the algorithm has abundant opportunity to exploit concurrent execution.
- Small \(W/S\) means sequential dependencies account for a large proportion.

In the idealized model:

\[
\mathcal{P}=\frac{T_1}{T_\infty}.
\]

Since \(T_1=W\) and \(T_\infty=S\), this ratio is precisely the maximum speedup between running sequentially and running with infinitely many processors.

### 2.2. Limits of interpretation

\(W/S\) is the average parallelism over the entire duration of the critical path. It does not claim that at every moment there are exactly \(W/S\) ready tasks.

A DAG may have:

- An initial stage with thousands of independent tasks.
- A final stage with only one long dependency chain.

The ratio \(W/S\) may be large, yet the number of ready tasks in the final stage remains very small. Thus, one must look at both the DAG shape and the width of task layers, not only the overall ratio.

### 2.3. Quick calculation example

Suppose an algorithm has:

\[
W=1200,\qquad S=120.
\]

Then:

\[
\mathcal{P}=\frac{1200}{120}=10.
\]

The algorithm has an average available parallelism of 10. This indicates that the ideal speed cannot exceed 10 times sequential execution, even with infinitely many processors.

With 4 processors, there may still be enough work to keep processors busy most of the time. With 64 processors, the processor count far exceeds average parallelism and many processors may have to wait.

## 3. Time bounds on \(P\) processors

Let \(T_P\) be the completion time of the algorithm when there are \(P\) identical processors.

Two fundamental lower bounds are:

\[
T_P\ge\frac{W}{P}
\]

and:

\[
T_P\ge S.
\]

Combined:

\[
\boxed{
T_P\ge\max\left(\frac{W}{P},S\right)
}
\]

### 3.1. Work bound

\(P\) processors over time \(T_P\) have a maximum total processing capacity of \(PT_P\). Since \(W\) units of work must be completed:

\[
PT_P\ge W
\quad\Rightarrow\quad
T_P\ge W/P.
\]

This is the bound due to total work volume.

### 3.2. Span bound

Tasks on the critical path must execute in exact dependency order. Adding processors cannot run two dependent tasks simultaneously. Therefore:

\[
T_P\ge S.
\]

This is the bound due to mandatory sequential structure.

### 3.3. Combined bound

The work and span bounds indicate that time cannot be smaller than whichever quantity is larger:

\[
T_P\ge\max(W/P,S).
\]

A commonly used upper bound for greedy/list scheduling in the idealized task model is:

\[
T_P\le \frac{W}{P}+O(S).
\]

Under appropriate scheduling assumptions, one can write a more concrete form:

\[
T_P\le \frac{W}{P}+\left(1-\frac1P\right)S.
\]

The constants and applicability conditions depend on the scheduler definition and DAG model. The key takeaway is that time can be bounded by the sum of work divided by processor count and span.

### 3.4. Brent's theorem

Brent's theorem allows converting a DAG with work \(W\) and span \(S\) into a schedule on \(P\) processors with time bounded as:

\[
T_P=O\left(\frac{W}{P}+S\right).
\]

This bound highlights two dominating components:

- \(\frac{W}{P}\): the time required to distribute total work across \(P\) processors.
- \(S\): the unavoidable time due to dependencies.

If \(W/P\) is larger than \(S\), work is the bottleneck. If \(S\) is larger than \(W/P\), the critical path is the bottleneck.

## 4. Speedup and efficiency

Speedup on \(P\) processors is defined as:

\[
\operatorname{Speedup}(P)=\frac{T_1}{T_P}
=\frac{W}{T_P}.
\]

Efficiency is:

\[
\operatorname{Efficiency}(P)
=
\frac{\operatorname{Speedup}(P)}{P}
=
\frac{W}{PT_P}.
\]

### 4.1. Speedup bound

From the work bound:

\[
T_P\ge W/P
\]

it follows that:

\[
\operatorname{Speedup}(P)\le P.
\]

This is the linear limit: \(P\) processors cannot yield a speedup greater than \(P\) in this model.

From the span bound:

\[
T_P\ge S
\]

it follows that:

\[
\operatorname{Speedup}(P)\le W/S.
\]

Therefore:

\[
\boxed{
\operatorname{Speedup}(P)
\le
\min\left(P,\frac{W}{S}\right)
}
\]

This is why \(W/S\) is regarded as the speedup limit imposed by algorithm structure.

### 4.2. Efficiency bound

From the speedup bound:

\[
\operatorname{Efficiency}(P)
\le
\min\left(1,\frac{W}{PS}\right).
\]

If \(P\) is much larger than \(W/S\), ideal efficiency drops. Adding processors then no longer produces a proportional speedup.

### 4.3. Numerical example

Given:

\[
W=1000,\qquad S=100.
\]

Available parallelism:

\[
W/S=10.
\]

| Number of processors \(P\) | \(W/P\) | Lower bound \(T_P\ge\max(W/P,S)\) | Maximum speedup |
|---:|---:|---:|---:|
| 1 | 1000 | 1000 | 1 |
| 2 | 500 | 500 | 2 |
| 4 | 250 | 250 | 4 |
| 8 | 125 | 125 | 8 |
| 10 | 100 | 100 | 10 |
| 16 | 62.5 | 100 | 10 |
| 32 | 31.25 | 100 | 10 |
| 64 | 15.625 | 100 | 10 |

The table uses ideal bounds without accounting for overhead. As \(P\) increases from 1 to 8, the work bound dominates. From around 10 processors upward, span dominates and maximum speedup is capped at 10.

## 5. Computing W and S from a DAG

To compute available parallelism, one must determine work and span from the task graph.

### 5.1. Work of a DAG

If every node has cost one:

\[
W=|V|.
\]

If nodes have weights, sum the weights of all nodes:

\[
W=\sum_{v\in V}w(v).
\]

Do not add edge lengths unless edges represent operations with separate costs, such as data transfer.

### 5.2. Span of a DAG

Span is the path with the largest total weight. It can be computed using dynamic programming in topological order:

\[
D(v)=w(v)+\max_{u\in pred(v)}D(u),
\]

with \(D(v)=w(v)\) if \(v\) has no predecessors.

Then:

\[
S=\max_{v\in V}D(v).
\]

### 5.3. Algorithm to compute span

~~~text
COMPUTE_WORK_SPAN(DAG):
    W = 0

    for each vertex v:
        W = W + weight(v)

    process vertices in topological order

    for each vertex v:
        if v has no predecessor:
            dist[v] = weight(v)
        else:
            dist[v] = weight(v) +
                      max(dist[u] for u in predecessors(v))

    S = max(dist[v] for all v)
    return W, S, W / S
~~~

If the DAG has \(V\) nodes and \(E\) edges, computing a topological order and longest paths on the DAG can be performed in:

\[
O(|V|+|E|)
\]

time, assuming appropriate weight representation and arithmetic.

### 5.4. Tasks with different costs

If one task is a small matrix multiplication while another is merely an assignment, assuming all nodes have cost one can distort the result. Weights can be assigned based on time bounds or the chosen cost model.

In practical parallel analysis, one must also distinguish:

- Computation cost of a node.
- Data transfer cost on an edge.
- Synchronization cost at a convergence point.
- Task creation and scheduling cost.

If these costs are significant, include them in the DAG or an extended model.

## 6. Example: array summation via reduction

Given an array of \(n\) numbers, we need to compute the sum of all elements.

### 6.1. Sequential summation

~~~text
SUM_SEQUENTIAL(A):
    total = 0

    for i = 0 to n - 1:
        total = total + A[i]

    return total
~~~

There are \(n\) additions, so:

\[
W=\Theta(n).
\]

The additions depend sequentially because the next addition uses the current total value. Therefore:

\[
S=\Theta(n).
\]

Available parallelism:

\[
W/S=\Theta(1).
\]

Even with many elements, this version has almost no inherent parallelism at the addition level.

### 6.2. Tree reduction

We can add independent pairs of elements, then add the results level by level:

~~~text
PARALLEL_SUM(A):
    while length(A) > 1:
        create a new array B

        in parallel for each pair (A[2i], A[2i + 1]):
            B[i] = A[2i] + A[2i + 1]

        if one element remains:
            copy it to B

        A = B

    return A[0]
~~~

At the first level, there are about \(n/2\) independent additions. The next level has about \(n/4\), then \(n/8\), until one value remains.

The total number of additions is:

\[
W=\frac n2+\frac n4+\cdots+1=\Theta(n).
\]

The number of levels is:

\[
S=\lceil\log_2 n\rceil
\]

if \(n\) is a power of 2; in general it remains \(\Theta(\log n)\) with a balanced tree.

Therefore:

\[
\frac WS=\Theta\left(\frac n{\log n}\right).
\]

Tree reduction has far greater available parallelism than sequential summation.

### 6.3. Example with 16 elements

With \(n=16\):

- Level 1: 8 parallel additions.
- Level 2: 4 additions.
- Level 3: 2 additions.
- Level 4: 1 addition.

Work is:

\[
W=8+4+2+1=15.
\]

Span is 4 levels:

\[
S=4.
\]

Therefore:

\[
W/S=15/4=3.75.
\]

The value is non-integer because this is average parallelism, not a fixed processor count.

### 6.4. Why is a balanced tree important?

If each step only folds one element into the previous total, the tree depth is \(O(n)\). If split evenly into two groups at each level, the depth is \(O(\log n)\).

With the same \(\Theta(n)\) work, reducing span increases \(W/S\). This is how efficient parallel algorithms are designed: keep work low and shorten the critical path.

## 7. Example: map then reduce

Many data problems have two stages:

1. Transform each element independently.
2. Combine the results.

Suppose we need to compute the sum of values \(f(A[i])\).

~~~text
MAP_REDUCE(A):
    in parallel for i = 0 to n - 1:
        B[i] = f(A[i])

    return PARALLEL_SUM(B)
~~~

Suppose each call to \(f\) has work \(w_f\) and span \(s_f\), and the reduction uses unit additions.

Work:

\[
W=nw_f+\Theta(n).
\]

Span:

\[
S=s_f+\Theta(\log n)
\]

if the computations \(f(A[i])\) are independent and share the same span bound.

Available parallelism:

\[
\mathcal P=
\frac{nw_f+\Theta(n)}
{s_f+\Theta(\log n)}.
\]

If \(f\) performs heavy work yet has small span, the map stage can supply many independent tasks. If \(f\) contains a long dependency chain, its span can become the bottleneck despite many elements.

## 8. Parallel loops and data dependencies

A loop with many iterations cannot necessarily run in parallel.

### 8.1. Independent iterations

~~~text
for i = 0 to n - 1:
    B[i] = A[i] * A[i]
~~~

Each iteration reads one element and writes to its own location. If there are no hidden dependencies, the iterations are independent.

With each iteration costing \(c\):

\[
W=nc,\qquad S=c.
\]

Therefore:

\[
W/S=n.
\]

Available parallelism is proportional to the number of elements.

### 8.2. Dependent loop

~~~text
x = 1

for i = 1 to n:
    x = x * A[i]
~~~

Each iteration needs the value of \(x\) from the previous iteration. The iterations form a dependency chain:

\[
W=\Theta(n),\qquad S=\Theta(n),
\]

so:

\[
W/S=\Theta(1).
\]

Increasing the number of processors does not automatically shorten this chain.

### 8.3. Parallel scan

Some associative operations can be converted from a dependency chain into a parallel tree or scan. Examples include sum, product, min, max, or combining operations on a monoid.

However, the operation must truly be associative under the semantics being used. For floating-point numbers, addition is not strictly associative due to rounding errors; changing the order of addition can change the result. When bit-for-bit identical results are required, one must specify the order or use exact summation.

### 8.4. Read/write dependencies

Two iterations may write to the same location, or one iteration may read data written by another. In that case, there is a data dependency or race condition.

W/S analysis is only valid for a proper DAG that reflects all necessary dependencies. Omitting a dependency edge can produce an incorrect parallel schedule.

## 9. Average parallelism and width at each moment

\(W/S\) is not synonymous with the maximum width of the DAG.

### 9.1. Width

A concurrent task layer is a set of mutually independent nodes in the same schedule slice. The maximum width of a DAG relates to the number of tasks that can run simultaneously at one time.

A DAG may have:

- A very large maximum width.
- A large span as well.
- Only moderate \(W/S\).

Conversely, a DAG may have high work and small span yet unevenly distributed task layers.

### 9.2. Two-stage example

Suppose there are:

- Stage A: 900 independent tasks.
- Stage B: a chain of 100 dependent tasks.

Work:

\[
W=1000.
\]

Span:

\[
S=100+1=101
\]

if stage A tasks can complete in one time unit and stage B starts after A. Then:

\[
W/S\approx9.9.
\]

In stage A, nearly 900 concurrent tasks can be exploited. In stage B, only one task is ready at each step. The value \(W/S\) of roughly 10 is an average across the entire critical path, not a constant level of parallelism always present.

### 9.3. Implications for choosing P

If \(P\) is larger than average parallelism, there may be intervals where many processors sit idle. Yet if the DAG has very wide stages, a large processor count can still be useful during those stages.

For better performance prediction, examine:

- Global work and span.
- Width of layers or regions of the DAG.
- Lengths of dependency chains.
- Task size and subdivisibility.
- Waiting time for data and synchronization.

## 10. Parallel slackness

Parallel slackness describes having more ready tasks than processors, giving the scheduler choices when a task is blocked or when task loads are uneven.

An algorithm with \(W/S=P\) only has average parallelism equal to the processor count. In practice, to keep \(P\) processors steadily busy, one usually needs more ready tasks than \(P\), i.e., some amount of slack.

### 10.1. Why is slack needed?

- Tasks have heterogeneous running times.
- Some tasks may wait on data.
- The scheduler takes time to distribute work.
- Synchronization and communication leave some processors temporarily idle.
- Some branches may be longer than others.

If there are only exactly \(P\) ready tasks, one slow task can leave other processors with no replacement work.

### 10.2. Slack is not a universal constant

There is no single slack factor valid for every algorithm and hardware platform. The required surplus of tasks depends on the scheduler, task-time distribution, memory latency, and communication cost.

W/S is the fundamental structural metric. Slackness is an additional factor when transitioning from an idealized model to real systems.

## 11. Amdahl's law and sequential limits

Amdahl's law describes the speedup limit when a portion of work cannot be parallelized.

Suppose a fraction \(f\) of sequential time is strictly sequential, while \(1-f\) can be evenly divided across \(P\) processors. Ideal speedup is bounded by:

\[
\operatorname{Speedup}(P)
\le
\frac{1}{f+\frac{1-f}{P}}.
\]

As \(P\rightarrow\infty\):

\[
\operatorname{Speedup}_{\max}\le\frac1f.
\]

### 11.1. Connection to span

Amdahl's law emphasizes the sequential portion of a program. Work-span is more general because span is determined by the longest dependency path in the DAG, which can consist of unbalanced parallel branches rather than just one isolated sequential section.

If a DAG has a long dependency chain, \(S\) is large and \(W/S\) is small. This produces a similar speedup limit: speedup cannot exceed \(W/S\).

### 11.2. Example

If 10% of the time is sequential, Amdahl's law gives a speedup limit of:

\[
1/0.1=10.
\]

Adding 100 or 1000 processors cannot exceed the ideal 10x limit in this model.

### 11.3. Using both analyses together

- Use Amdahl when the sequential fraction of a program is known under a sequential/parallel split model.
- Use W/S when a DAG is available or work and critical path can be constructed.
- Use both to identify limits from dependencies and limits from indivisible work.

## 12. Task creation overhead and grain size

Idealized work-span usually assumes tasks are small enough to distribute for free. Real systems pay the cost of creating, enqueuing, dequeuing, and synchronizing tasks.

### 12.1. Tasks too small

If each task performs only a few operations while the scheduler spends significant time managing it, overhead can exceed useful computation.

For example, creating a task for every element of a one-million-element array can spawn too many tiny tasks.

### 12.2. Tasks too large

If too many elements are bundled into one task, the number of tasks may fall below the processor count. Some processors then have no work to run, despite large total work.

### 12.3. Choosing grain size

A common approach is to partition data into chunks:

- Each task processes a sufficiently large segment.
- There are more tasks than processors for load balancing.
- Scheduling overhead is amortized over many operations.
- Chunk size is not overly large, avoiding loss of parallelism.

There is no universal optimal chunk size. One must measure on the target workload and hardware.

### 12.4. Work-span accounting for overhead

If task creation, synchronization, or data transfer has significant cost, add them to work and span or use an extended cost model. One should not compare an idealized W/S bound directly against real running time without accounting for omitted costs.

## 13. Example: matrix multiplication by independent entries

Given two \(n\times n\) square matrices, compute the product \(C=AB\).

Each element is:

\[
C_{ij}=\sum_{k=1}^{n}A_{ik}B_{kj}.
\]

If each entry is computed independently:

- There are \(n^2\) entry-computation tasks.
- Each task performs \(n\) multiplications and about \(n-1\) additions.
- Different entries are independent if they only read A, B and write to distinct positions in C.

Work:

\[
W=\Theta(n^3).
\]

If each entry is computed sequentially, the span of one task is \(\Theta(n)\). Entries run in parallel, so:

\[
S=\Theta(n).
\]

Therefore:

\[
W/S=\Theta(n^2).
\]

This model shows that parallelism can be exploited at the entry level. However, memory accesses, cache, bandwidth, and data partitioning can make real time differ significantly.

### 13.1. Reducing span within each entry

A tree reduction can be used to sum the \(n\) products in each entry. Then the span of one entry drops from \(\Theta(n)\) to \(\Theta(\log n)\), while work remains \(\Theta(n)\).

If all entries can run simultaneously, the ideal DAG has:

\[
W=\Theta(n^3),\qquad S=\Theta(\log n),
\]

so:

\[
W/S=\Theta\left(\frac{n^3}{\log n}\right).
\]

This is huge theoretical parallelism, but it requires many small tasks and incurs creation/synchronization costs for the reductions. A good implementation can group operations to balance overhead and memory locality.

## 14. Work efficiency and sequential cost

A parallel algorithm is called work-efficient if its work has the same asymptotic order as the best sequential algorithm or the baseline sequential algorithm.

For example, summing an array via tree reduction has:

\[
W=\Theta(n),
\]

the same order as sequential summation. It reduces span from \(\Theta(n)\) to \(\Theta(\log n)\) without increasing the order of work.

Conversely, an algorithm may make many copies or recompute data to reduce span, causing work to rise sharply. Actual speedup may then be poor despite a short critical path.

### 14.1. Work overhead

Let \(W_s\) be the work of the reference sequential algorithm and \(W_p\) be the work of the parallel algorithm. The ratio:

\[
\frac{W_p}{W_s}
\]

indicates the level of work overhead relative to the baseline.

If this ratio grows with input size, the parallel algorithm may have to perform increasingly more redundant work.

### 14.2. Fair comparison

When comparing parallel and sequential algorithms, use the same:

- Input and output definitions.
- Precision and correctness requirements.
- Arithmetic cost model.
- Measurement methodology and hardware type.
- Scope of timing initialization, data reads, and result writes.

If the parallel algorithm performs more work, measured speedup must be interpreted alongside work overhead.

## 15. Communication, synchronization, and memory costs

The basic W/S model usually focuses on computational dependencies. In real systems, data must move and processors can contend for resources.

### 15.1. Communication

If a task needs data from another processor, transfer time may depend on:

- Number of bytes transferred.
- Fixed latency per message.
- Bandwidth.
- Memory placement and network topology.

A data-transfer edge can be modeled with a weight or by adding a communication task to the DAG.

### 15.2. Synchronization

Barriers, locks, atomic operations, or rendezvous points can force tasks to wait for one another. Synchronization points can introduce extra dependency edges and increase span.

### 15.3. Memory contention

Multiple tasks may access the same cache line, memory region, or memory channel. False sharing and contention can increase running time even when the DAG shows independent tasks.

### 15.4. I/O

If an algorithm reads/writes large data, speed can be limited by storage or network bandwidth. Adding CPUs does not proportionally increase I/O speed.

When I/O costs dominate, an I/O or external-memory model should supplement W/S.

## 16. How to use W/S to choose processor count

Suppose \(W\) and \(S\) have been estimated. The following steps can be used to evaluate \(P\):

1. Compute parallelism \(\mathcal P=W/S\).
2. Compare \(P\) against \(\mathcal P\).
3. Compute the work bound \(W/P\).
4. Compute the span bound \(S\).
5. Use \(\max(W/P,S)\) as the time lower bound.
6. Estimate the scheduling bound \(O(W/P+S)\).
7. If \(P\) is much larger than \(W/S\), predict diminishing marginal returns.
8. Inspect the width of each DAG stage to detect intervals lacking tasks.
9. Estimate task, communication, synchronization, and I/O overheads.
10. Measure empirically on the target configuration.

### 16.1. Selection example

Suppose:

\[
W=10^8,\qquad S=10^5.
\]

Then:

\[
W/S=10^3.
\]

A 16-processor configuration is well below average parallelism, so work divided by P may still dominate. A 256-processor configuration is still under 1000 yet may hit limits due to stage widths. A 4096-processor configuration exceeds average parallelism; span will be the bottleneck in the idealized model.

This is a preliminary analysis, not an exact time prediction. Task distribution, overhead, and hardware details are required.

## 17. Measuring W, S, and parallelism in programs

In real programs, an easily readable static DAG is not always available. A DAG can be constructed or estimated from fork-join structure, task runtime, or execution traces.

### 17.1. Counting work

One can count operations or total task time if different task types have different costs. The same model must be used across all measurements.

### 17.2. Estimating span

Span is hard to measure directly in a single multi-processor run because the schedule interleaves tasks. One approach is DAG analysis or instrumentation to record task creation, completion, and dependency relations.

### 17.3. Estimating from timing

In the idealized model:

\[
W=T_1,\qquad S=T_\infty.
\]

Single-processor running time can approximate work if runtime overhead is small. Span can be estimated from the critical path in the DAG or by simulating a schedule with a very large processor count, while avoiding confusing real measured time with pure theoretical span.

### 17.4. Comparing with real time

Measure \(T_P\) across multiple values of P, then compute:

\[
\operatorname{Speedup}(P)=T_1/T_P
\]

and:

\[
\operatorname{Efficiency}(P)=T_1/(PT_P).
\]

If speedup falls below the ideal bound, the cause may be span, overhead, load imbalance, bandwidth, or synchronization. Profiling and tracing are needed to identify which component dominates.

## 18. Common misconceptions

- **Treating W/S as the exact number of processors needed.** This is average parallelism and the ideal speedup limit, not a universally optimal configuration.
- **Treating W/S as the number of ready tasks at every instant.** A DAG may have very wide stages and nearly sequential stages.
- **Counting only loop iterations to conclude parallelism.** Loops can have data dependencies.
- **Ignoring the critical path.** High total work does not help if span is also large.
- **Reducing span by multiplying work without measuring cost.** The algorithm may generate excessive redundant work.
- **Using the W/P bound while forgetting the S bound.** Time cannot be smaller than the critical path.
- **Assuming adding processors always increases speedup linearly.** Speedup is bounded by both P and W/S.
- **Confusing work with running time on P processors.** Work is total work, whereas \(T_P\) depends on the schedule and processor count.
- **Ignoring task-creation overhead.** Tiny tasks may spend more time in management than computation.
- **Ignoring communication and synchronization.** These costs can increase practical work or span.
- **Ignoring memory bandwidth and I/O.** CPUs sit idle when data does not arrive in time.
- **Confusing parallelism with efficiency.** \(W/S\) is available parallelism; efficiency also depends on P and actual schedule time.
- **Using Amdahl in place of all DAG analysis.** Amdahl models the sequential fraction; W/S reflects the general critical path.
- **Assuming operations are always associative.** Changing reduction order can alter floating-point results.
- **Comparing algorithms with different work without stating it.** Speedup must be accompanied by work overhead and a shared measurement baseline.

## 19. Self-check exercises

1. What is work \(W\) in the work-span model?
2. How is span \(S\) determined from a task graph?
3. Why are \(T_1=W\) and \(T_\infty=S\) in the idealized model?
4. Define available parallelism \(W/S\).
5. Why may \(W/S\) differ from the number of ready tasks at a given time?
6. State two lower bounds on \(T_P\) with \(P\) processors.
7. State the work-and-span time bound commonly used for a greedy schedule.
8. What quantities bound speedup?
9. How is parallel efficiency calculated?
10. A DAG has \(W=1200\), \(S=120\). Compute parallelism.
11. With \(W=1000\), \(S=100\), what is the maximum ideal speedup?
12. Compute the work and span of a tree reduction on \(n\) elements.
13. Why does sequential summation have \(\Theta(1)\) parallelism?
14. When can a loop writing elements to distinct positions be parallelized?
15. Why does a loop updating an accumulator variable usually have linear span?
16. Distinguish average parallelism from the maximum width of a DAG.
17. How does parallel slackness help the scheduler?
18. How does Amdahl's law limit speedup when a sequential fraction \(f\) exists?
19. Why can overly small tasks degrade performance?
20. List the practical costs that should be added when using W/S to predict time.

**Suggested answers**

1. The total cost of all tasks in the algorithm.
2. It is the largest total weight along a valid dependency path of the DAG.
3. One processor executes all work sequentially; infinitely many processors still must follow the critical path.
4. \(\mathcal P=W/S\).
5. It is a global average ratio; width and the number of ready tasks can vary over time.
6. \(T_P\ge W/P\) and \(T_P\ge S\), so \(T_P\ge\max(W/P,S)\).
7. \(T_P\le W/P+O(S)\) under appropriate scheduling assumptions.
8. \(P\) and \(W/S\): speedup does not exceed \(\min(P,W/S)\).
9. \(\operatorname{Efficiency}=W/(PT_P)=\operatorname{Speedup}/P\).
10. \(1200/120=10\).
11. \(W/S=10\) times.
12. \(W=\Theta(n)\), \(S=\Theta(\log n)\).
13. Both work and span are \(\Theta(n)\), so their ratio is constant.
14. When there are no read/write dependencies or races between iterations.
15. Each iteration needs the result of the previous iteration.
16. Parallelism is average work/span; width is the maximum number of independent tasks in one layer.
17. There are surplus tasks so other processors can pick up work when current tasks are slow or blocked.
18. Speedup does not exceed \(1/(f+(1-f)/P)\), and the infinite-processor limit is \(1/f\).
19. Overhead of creation, distribution, and synchronization can exceed the task's computation.
20. Communication, synchronization, scheduling, load imbalance, memory, I/O, and initialization costs.

## 20. Key takeaways

Work \(W\) is total work; span \(S\) is the longest dependency path. The ratio \(W/S\) measures average available parallelism and bounds ideal speedup imposed by the DAG structure:

\[
\operatorname{Speedup}(P)\le\min(P,W/S).
\]

Time on \(P\) processors always has the lower bound:

\[
T_P\ge\max(W/P,S),
\]

and with an appropriate greedy schedule has an upper bound of the form \(O(W/P+S)\). Therefore, achieving speedup requires both keeping work reasonable and shortening span. In real implementations, one must consider stage widths, task size, scheduling, communication, synchronization, memory, and I/O; \(W/S\) is a structural analysis tool, not a promise of measured speedup.
