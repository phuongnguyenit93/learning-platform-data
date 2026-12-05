# Total work W and longest dependency path (span) S

When analyzing parallel algorithms, merely counting the total number of operations is not enough. Two algorithms may perform the same amount of work yet have very different abilities to run concurrently. One algorithm may split work into many independent branches; the other may force every operation to wait for the previous operation to finish. To describe this difference, we use two fundamental quantities: **total work** \(W\) and the **length of the longest dependency path**, often called **span** or **critical path**, denoted \(S\).

\(W\) measures the total amount of computation the algorithm must perform. \(S\) measures the longest chain of work that dependencies force to execute sequentially. Therefore, \(W\) reflects the scale of the work, while \(S\) reflects the parallelism limit imposed by the algorithm's structure.

In the **Computer Science Algorithm Analysis** course, we analyze correctness, time, and space with respect to input size. When studying parallel algorithms, the dependency graph model connects algorithm analysis to processor count, speedup potential, load balance, and coordination overhead. This lesson focuses on defining and using \(W\) and \(S\), and from them deriving fundamental bounds on running time on \(p\) processors.

After this lesson, you can:

- Represent a parallel computation as a directed acyclic graph (DAG).
- Compute total work \(W\) by summing the costs of all operations.
- Compute span \(S\) as the maximum-weight path in the DAG.
- Explain why \(W\) and \(S\) are two distinct quantities.
- Prove the lower bounds \(T_p\ge W/p\) and \(T_p\ge S\).
- Use Brent's theorem to estimate the running time of a greedy schedule.
- Compute average parallelism \(W/S\), speedup, and efficiency.
- Analyze independent loops, dependency chains, and tree reductions.
- Formulate recurrences for the work and span of recursive algorithms.
- Identify the effects of task granularity, load imbalance, synchronization, and data transfer cost.
- Distinguish theoretical bounds from performance measured on real systems.

## 1. Why are both W and S needed?

Suppose two algorithms both perform 100 additions.

- Algorithm A can perform 100 independent additions. If enough processors are available, many additions run concurrently.
- Algorithm B may need the result of the first addition before starting the second, forming a chain of 100 operations.

Both have the same total work:

\[
W=100.
\]

However, their spans differ:

\[
S_A=1,\qquad S_B=100
\]

if each addition has unit cost and A's additions are completely independent.

With many processors, A has the opportunity for strong speedup. B can hardly speed up because of sequential dependencies. Knowing only \(W\) cannot distinguish these two cases.

### Two separate questions

When analyzing a parallel algorithm, separate two questions:

1. **How much total work must be done?** This is \(W\).
2. **How long is the mandatory dependency chain?** This is \(S\).

A good algorithm usually needs both low \(W\) and low \(S\). However, reducing span sometimes increases total work, for example by adding operations to split tasks into smaller pieces or combine results.

## 2. The DAG dependency graph model

We represent a computation by a directed acyclic graph:

\[
G=(V,E).
\]

Where:

- Each vertex \(v\in V\) is an operation or a task.
- A directed edge \(u\to v\) means that \(v\) can start only after \(u\) finishes.
- The graph has no cycles, because a finite computation cannot have a cyclic dependency where an operation must wait for its own result.

This graph is also called a *computation DAG* or task graph.

### Dependency example

Suppose a computation consists of:

1. Computing \(a=x_1+x_2\).
2. Computing \(b=x_3+x_4\).
3. Computing \(c=a+b\).

The first two additions are independent, but the third addition needs the results of both preceding ones. One can picture a DAG with two initial vertices that do not depend on each other, both pointing to the final combining vertex. The first two vertices can run concurrently; the final vertex must wait for both.

### Cost of a vertex

Each vertex can be assigned a cost \(c(v)>0\), representing the time to execute that operation on one processor in the model under consideration.

- If all operations have unit cost, set \(c(v)=1\).
- If operations have different costs, use the corresponding weights.
- If a task consists of multiple elementary operations, it can be grouped into one vertex with weight equal to its total cost, provided the grouping does not hide parallelism inside the task.

Edges are usually treated as having zero cost in the basic model. If data transfer or synchronization has significant cost, we must include that cost in the model as separate operations or weights.

## 3. Definition of total work W

**Total work** \(W\) is the sum of the costs of all vertices in the DAG:

\[
\boxed{W=\sum_{v\in V}c(v).}
\]

If every vertex is a unit operation:

\[
\boxed{W=|V|.}
\]

In other words, \(W\) is the total amount of computation that the algorithm must perform, regardless of whether operations run concurrently or not.

### Connection to sequential running time

If the DAG runs on a single processor, with no extra scheduling overhead and each operation takes exactly its assigned weight, the total sequential time is:

\[
T_1=W.
\]

This is an idealized model. In real programs, measured sequential time may also include memory allocation, condition checks, data accesses, thread startup, and costs not modeled in the DAG. In that case, one must decide whether to include those costs in \(W\) or report them separately.

### W does not depend on the number of processors

For a fixed algorithm and a fixed input, \(W\) is a property of the computation. Increasing the number of processors does not make work disappear; it only allows part of the work to be performed concurrently.

If a parallel algorithm uses extra operations for coordination, data copying, or combining results, those operations must also be counted in \(W\) if they are part of the model.

### Example

A loop executes \(n\) independent multiplications, each with unit cost:

\[
W(n)=n.
\]

If there is then an extra addition to combine two results, total work must add that operation. One must not ignore the combining step just because it is smaller than the main loop.

## 4. Definition of span S and critical path

**Span** \(S\) is the total cost along a longest dependency path in the DAG:

\[
\boxed{
S=\max_{P\text{ is a path in }G}
\sum_{v\in P}c(v).
}
\]

A path achieving the maximum value is called a **critical path**. If every vertex has unit cost, the span is simply the maximum number of vertices on a directed path.

One can understand \(S\) as the minimum time the computation needs if infinitely many processors are available, in a model that ignores coordination and edge data-transfer costs.

### Span differs from the number of vertices in the graph

A DAG may have thousands of vertices while each dependency path consists of only a few vertices. In that case, \(W\) is large while \(S\) is small.

Conversely, a DAG with few vertices where all of them lie on one long chain will have \(W=S\), so it has almost no parallelism.

### Computing span using dynamic programming

For a DAG, the longest path length can be computed by traversing vertices in topological order.

Let \(L(v)\) be the maximum length of a path ending at \(v\). Then:

\[
L(v)=c(v)+\max_{u\to v}L(u),
\]

with the convention \(\max\varnothing=0\) for a vertex with no predecessors.

After computing all vertices:

\[
S=\max_{v\in V}L(v).
\]

The algorithm to compute span can run in \(O(|V|+|E|)\) time after the DAG has been constructed, if each edge and vertex is visited a constant number of times.

### Pseudocode for computing W and S

~~~text
WORK-AND-SPAN(G):
    W = 0

    for each vertex v in G:
        W = W + cost(v)

    order = topological_order(G)
    for each vertex v in G:
        L[v] = 0

    for each vertex v in order:
        best = 0
        for each predecessor u of v:
            best = max(best, L[u])
        L[v] = cost(v) + best

    S = 0
    for each vertex v in G:
        S = max(S, L[v])

    return (W, S)
~~~

If the graph has integer or real weights, addition and comparison in the algorithm above are understood according to the corresponding cost model. The cost of constructing the DAG is not automatically included in \(W\) of the modeled computation; if constructing the DAG itself is part of the actually running algorithm, account for that part separately or include it in the graph.

## 5. Two fundamental lower bounds for time T_p

Suppose there are \(p\) identical processors, each executing at most one operation at a time. Let \(T_p\) be the completion time of the computation on \(p\) processors. Every valid schedule must respect the dependency edges.

### Lower bound from total work

In \(T_p\) units of time, \(p\) processors can perform at most \(pT_p\) units of work. Since total work is \(W\):

\[
W\le pT_p.
\]

It follows that:

\[
\boxed{T_p\ge\frac{W}{p}.}
\]

This is a bound due to finite processing capacity. Even if the work is completely independent, \(p\) processors cannot finish \(W\) units of work faster than \(W/p\).

### Lower bound from the critical path

Operations on a dependency path must run in order. They cannot be executed concurrently if a later operation needs the result of an earlier operation. The longest path has total cost \(S\), therefore:

\[
\boxed{T_p\ge S.}
\]

This bound holds for any number of processors, even when there are very many processors.

### Combining the two bounds

A schedule must satisfy both conditions simultaneously:

\[
\boxed{
T_p\ge\max\left(\frac{W}{p},S\right).
}
\]

If operations are unit-cost and running time is measured in integer steps, an appropriate rounded form such as \(T_p\ge\lceil W/p\rceil\) can be used, while still having to satisfy the span bound.

These two bounds state that time cannot be smaller than the average work per processor and also cannot be shorter than the longest dependency chain.

## 6. Brent's theorem and the upper bound of a greedy schedule

The two lower bounds tell us the best limit we can hope for. To know whether we can schedule close to that limit, we need a scheduling result.

In the DAG model with unit operations, a **greedy schedule** at each step assigns ready operations to processors as long as ready operations and idle processors remain. An operation is ready when all of its predecessors have finished.

A commonly used form of Brent's theorem states that the time of a greedy schedule is bounded by:

\[
\boxed{T_p=O\left(\frac{W}{p}+S\right).}
\]

Under standard assumptions on the DAG and unit operations, one can use a concrete bound of the form:

\[
T_p\le \frac{W}{p}+S
\]

for an appropriate greedy schedule. Variants of the theorem may give a tighter coefficient on span. When applying it, keep the assumptions about operation cost and scheduling method intact.

### Meaning

- The term \(W/p\) is the time needed to distribute total work across \(p\) processors.
- The term \(S\) is the unavoidable time due to dependencies.
- When \(W/p\) is much larger than \(S\), time can be close to proportional to \(W/p\).
- When \(S\) is larger than \(W/p\), adding more processors helps little because the critical path already dominates.

Combining the lower and upper bounds, in the idealized model with a greedy schedule, time is often described asymptotically as:

\[
T_p=\Theta\left(\frac{W}{p}+S\right)
\]

because the sum and the maximum of two nonnegative numbers differ by at most a constant factor. This is a description in the stated model; practical overheads can make the result worse.

## 7. Average parallelism W/S

The ratio:

\[
\boxed{\Pi=\frac{W}{S}}
\]

is called the **average parallelism** of the computation. It indicates how many times larger the total work is than the longest dependency path.

- If \(W/S\) is large, the computation has a lot of work that can be placed off the critical path.
- If \(W/S\) is close to \(1\), most of the work lies on one long dependency chain.
- If \(W/S=1\), in a positive-cost model, all work lies on one critical path and there are no two independent operations to execute in parallel.

### Why is it called average parallelism?

If infinitely many processors are available and coordination is ignored, the minimum time is \(S\). During time \(S\), total work is \(W\). Hence, the ratio \(W/S\) represents the average number of processors that need to be active to sustain the entire amount of work over that time interval.

This is an average quantity over the entire computation; it does not mean that at every moment there are exactly \(W/S\) ready operations.

### Speedup limit

In the idealized model, sequential time is \(T_1=W\). Speedup on \(p\) processors is:

\[
Speedup(p)=\frac{T_1}{T_p}.
\]

Since \(T_p\ge W/p\) and \(T_p\ge S\):

\[
Speedup(p)\le\min\left(p,\frac{W}{S}\right).
\]

Therefore:

\[
\boxed{Speedup(p)\le\min(p,\Pi).}
\]

The number of useful processors cannot exceed the average parallelism in the sense of achieving linear speedup. If \(p\) is much larger than \(W/S\), the critical path limits the benefit of additional hardware.

## 8. Example 1: parallel sum via reduction tree

Given \(n=8\) values \(x_1,\ldots,x_8\). We need to compute:

\[
x_1+x_2+\cdots+x_8.
\]

If added sequentially from left to right, 7 additions are needed and each result depends on the previous one. Then:

\[
W_{\mathrm{seq}}=7,\qquad S_{\mathrm{seq}}=7.
\]

We can organize the computation into a balanced tree.

### Levels of the tree

- Level 1: add 4 independent pairs.
- Level 2: add 2 pairs of results.
- Level 3: add the final 2 results.

The total number of additions is still:

\[
W=4+2+1=7.
\]

The critical path goes through one addition at each level:

\[
S=3.
\]

Thus, the reduction tree preserves work while reducing span from 7 to 3.

### Schedule with p = 2

- Level 1 has 4 additions, running in 2 batches: 2 time units.
- Level 2 has 2 additions, running concurrently: 1 unit.
- Level 3 has 1 addition: 1 unit.

Total time:

\[
T_2=4.
\]

Lower bound:

\[
T_2\ge\max(7/2,3)=3.5.
\]

Since time is measured in unit steps, the schedule above completes in 4 steps and is close to the lower bound.

### Schedule with p = 4

Each level can finish in one step:

\[
T_4=3.
\]

The lower bound is:

\[
T_4\ge\max(7/4,3)=3.
\]

The schedule achieves the exact span bound.

### Parallelism

\[
\Pi=\frac{W}{S}=\frac{7}{3}\approx2.33.
\]

Even with 8 processors, this computation cannot achieve a linear 8x speedup because there are only 3 dependency levels and total work is only 7 operations.

### Sum of n elements

With a balanced reduction tree and \(n\) being a power of 2:

\[
W(n)=n-1,\qquad S(n)=\log_2 n.
\]

For arbitrary \(n\), an imperfectly balanced tree can be built to maintain:

\[
W(n)=\Theta(n),\qquad S(n)=\Theta(\log n).
\]

Average parallelism has order:

\[
\Pi(n)=\Theta\left(\frac{n}{\log n}\right).
\]

## 9. Example 2: completely independent tasks

Suppose there are \(n=12\) independent tasks, each taking \(c=2\) time units.

There are no dependencies between tasks. Therefore:

\[
W=12\cdot2=24.
\]

Each path contains only one task:

\[
S=2.
\]

Average parallelism:

\[
\Pi=\frac{24}{2}=12.
\]

With \(p=4\), the 12 tasks can be divided into 3 batches of 4 tasks each:

\[
T_4=3\cdot2=6.
\]

Lower bound:

\[
T_4\ge\max(24/4,2)=6.
\]

The schedule meets the lower bound. With \(p=12\), all tasks run concurrently and the time is 2, equal to the span.

This example shows that if tasks are independent and uniformly sized, a good schedule can achieve high efficiency until the number of processors is approximately the average parallelism.

## 10. Example 3: unacceleratable dependency chain

Consider a chain of \(n\) operations, where the \((i+1)\)-th operation needs the result of the \(i\)-th operation. If each operation has unit cost:

\[
W=n,\qquad S=n.
\]

Average parallelism:

\[
\Pi=\frac{W}{S}=1.
\]

For any number of processors \(p\):

\[
T_p\ge\max(n/p,n)=n.
\]

Because the operations are completely dependent, adding processors does not reduce the ideal time. To speed it up, one must change the algorithm or computational representation to shorten the dependency chain, if the problem allows.

## 11. Parallel loops and how to compute W and S

A loop with \(n\) iterations does not automatically have \(O(1)\) span. One must check dependencies between iterations.

### Independent case

~~~text
parallel for i = 0 to n - 1:
    A[i] = f(i)
~~~

If each iteration costs \(c\) and there are no dependencies:

\[
W(n)=nc,\qquad S(n)=c.
\]

If each iteration has a different cost \(c_i\), then:

\[
W(n)=\sum_{i=0}^{n-1}c_i,\qquad S(n)=\max_i c_i.
\]

### Accumulative dependency case

~~~text
s = 0
for i = 0 to n - 1:
    s = s + A[i]
~~~

Each update to \(s\) needs the previous result. With unit additions:

\[
W(n)=n,\qquad S(n)=n.
\]

Using a reduction tree can change the dependency structure and bring span down to \(O(\log n)\), while work remains \(O(n)\).

### Group-dependent case

Suppose iterations are divided into \(k\) independent groups, but within each group there is a chain of \(r\) steps. Then:

\[
W=kr,\qquad S=r
\]

if each step has unit cost and groups do not depend on one another. Up to \(k\) branches can run in parallel, but steps inside a group cannot be parallelized if the dependency remains.

## 12. Recurrences for work and span

Many parallel algorithms have a recursive structure. We usually need to write two separate recurrences:

- \(W(n)\): total work of a problem of size \(n\).
- \(S(n)\): span of a problem of size \(n\).

Suppose an algorithm splits a problem into \(a\) subproblems of size \(n/b\), then performs a combine step.

### Subproblems run in parallel

If the \(a\) subproblems are independent and of the same size, total work is:

\[
W(n)=aW(n/b)+W_{\mathrm{combine}}(n).
\]

Span does not sum the spans of all subproblems, because they can run concurrently. If the combine step only starts after all subproblems finish:

\[
S(n)=S(n/b)+S_{\mathrm{combine}}(n).
\]

If the branches have different sizes or times:

\[
S(n)=\max_i S_i(n_i)+S_{\mathrm{combine}}(n).
\]

### Subproblems run sequentially

If the algorithm must execute the subproblems one after another, span must add the time of each branch:

\[
S(n)=\sum_{i=1}^{a}S_i(n_i)+S_{\mathrm{combine}}(n).
\]

When branches are identical:

\[
S(n)=aS(n/b)+S_{\mathrm{combine}}(n).
\]

Work still adds all the work of the branches, regardless of whether they run sequentially or in parallel.

### General example

Suppose two halves of an array are processed independently, then the results are merged:

\[
W(n)=2W(n/2)+\Theta(n).
\]

If merging the results sequentially has span \(\Theta(n)\), we have:

\[
S(n)=S(n/2)+\Theta(n)=\Theta(n).
\]

If a parallel merge algorithm is available with work \(\Theta(n)\) and span \(\Theta(\log n)\), then:

\[
S(n)=S(n/2)+\Theta(\log n)=\Theta(\log^2 n).
\]

Both approaches have the same order of work but different spans. This shows that the combine step can determine the scalability of a recursive algorithm.

## 13. Trade-offs between work and span

Reducing span is not always free. It may require:

- Splitting a large task into many small tasks.
- Creating extra combine steps or data copies.
- Using auxiliary data structures to eliminate dependencies.
- Precomputing multiple cases to shorten decision chains.
- Synchronizing at boundaries between parallel phases.

A variant may have:

\[
W'(n)>W(n),\qquad S'(n)<S(n).
\]

If the number of processors is small, the added work may not be worthwhile. If the number of processors is large and the old span was the bottleneck, this trade-off can improve running time.

### Reduction tree and addition chain example

- Sequential addition: \(W=n-1\), \(S=n-1\).
- Tree addition: \(W=n-1\), \(S=\Theta(\log n)\).

In this example, span decreases without significantly increasing work. However, not every algorithm can achieve such a result; the dependency structure of a problem may force some work to remain sequential.

## 14. Speedup and efficiency

In the idealized model, the sequential running time of the same DAG is \(T_1=W\). Speedup on \(p\) processors is:

\[
\boxed{Speedup(p)=\frac{W}{T_p}.}
\]

Processor efficiency is:

\[
\boxed{
Efficiency(p)=\frac{Speedup(p)}{p}
=\frac{W}{pT_p}.
}
\]

If \(T_p=W/p\), speedup equals \(p\) and efficiency equals 1. This is the ideal case with no sequential work or additional overhead.

### Bound from span

Since \(T_p\ge S\):

\[
Speedup(p)\le\frac{W}{S}.
\]

Since \(T_p\ge W/p\):

\[
Speedup(p)\le p.
\]

Combining:

\[
Speedup(p)\le\min(p,W/S).
\]

### Efficiency as p increases

If \(p\) is much smaller than \(W/S\), theoretically there is still enough parallelism to utilize additional processors. If \(p\) is larger than \(W/S\), maximum efficiency drops because the critical path does not disappear when hardware increases.

In practice, efficiency also drops due to scheduling overhead, synchronization, communication, memory contention, and load imbalance.

## 15. Distinguishing W/S from the number of ready tasks at one point in time

\(W/S\) is the average parallelism across the entire computation. It does not precisely describe the number of ready operations at each moment.

A DAG may have very many ready tasks in the initial stage, a low-branching critical path segment in the middle, and then a final stage requiring sequential combination. Therefore, there may be times when all processors are busy and times when only one processor is active, even if \(W/S\) is large.

### Example

Suppose there are 100 independent tasks, after which all must pass through a 20-step combining chain. If each initial task costs 1 and each combining step costs 1:

\[
W=100+20=120.
\]

A critical path goes through one initial task and 20 combining steps:

\[
S=21.
\]

Average parallelism:

\[
W/S\approx5.71.
\]

However, in the initial stage there are up to 100 independent tasks, while the combining stage has only a 20-step chain. The average number 5.71 reflects neither the peak parallelism of 100 at the start nor the parallelism of 1 at the end.

## 16. Granularity and coordination overhead

The basic model assumes each operation has a known cost and assigning ready operations is free. On real systems, a task that is too small may spend less time computing than the overhead of creating, enqueuing, and synchronizing the task.

### Task granularity too small

If a loop has millions of tiny operations and each operation is assigned separately to a thread, scheduling overhead can overwhelm useful work.

### Task granularity too large

If too many operations are grouped into one large task, the number of ready tasks may be smaller than the number of processors. Some processors will sit idle even when plenty of total work remains.

### How to model

Multiple elementary operations can be grouped into a task with cost \(c(v)\). When implementation evaluation is needed, add the costs of:

- Creating and terminating tasks.
- Transferring data between processors.
- Synchronization and waiting at barriers.
- Contention for locks or shared resources.
- Moving data across memory hierarchy levels.

If these costs are modeled as weighted vertices or edges, they increase \(W\), \(S\), or both.

## 17. Data dependencies and correctness

A DAG is only useful when it accurately represents all necessary dependencies.

### Missing a dependency edge

If operation \(v\) truly needs the result of \(u\) but the DAG lacks edge \(u\to v\), a schedule may execute both operations concurrently and produce incorrect results.

For example, two threads updating a shared variable without synchronization can cause a race condition. This access relationship must be handled in the model.

### Adding unnecessary edges

If two operations are independent yet we add a dependency edge between them, the result may still be correct, but span increases and parallelism decreases.

### Distinguishing true dependencies from code-induced dependencies

A sequential loop may contain independent iterations. Sequential code structure is not necessarily proof that the problem has data dependencies. Conversely, writing a loop as parallel-for does not make iterations independent if they read/write related state.

Before computing \(W\) and \(S\), verify the correctness of the dependency graph.

## 18. W and S do not replace space analysis

Work and span describe the amount of computation and time bounds from dependencies. They do not automatically reveal peak memory usage.

An algorithm may have good \(W\) and \(S\) yet spawn many concurrent tasks, each holding a large data region. Peak memory may grow as the number of processors or concurrency increases.

For a complete evaluation, examine separately:

- Input and output memory.
- Auxiliary memory per task.
- Number of simultaneously live tasks.
- Buffers and intermediate data.
- Data copying or partitioning costs.
- Read/write traffic and memory bandwidth.

If allocating or copying data is part of the work, it can also be included in \(W\) and \(S\), yet memory capacity remains a separate metric.

## 19. Workflow for analyzing W and S of an algorithm

When encountering a parallel algorithm, one can follow this sequence:

1. **Identify elementary operations:** choose the unit of work and the cost of each operation type.
2. **Identify input/output data:** specify which inputs are used by each operation.
3. **Build the DAG:** create vertices for operations or tasks, and add edges for every dependency.
4. **Compute work:** sum the costs of all vertices to obtain \(W\).
5. **Compute span:** find the maximum-weight path to obtain \(S\).
6. **Express in terms of input size:** write \(W(n)\) and \(S(n)\) in asymptotic form.
7. **Compute parallelism:** use \(\Pi(n)=W(n)/S(n)\).
8. **Evaluate with p processors:** apply \(T_p\ge\max(W/p,S)\) and the appropriate scheduling bound.
9. **Account for practical overheads:** add scheduling, synchronization, communication, memory, and imbalance.
10. **Verify correctness:** confirm that the DAG omits no dependencies and the schedule preserves results.

### Results summary table

| Quantity | Question to answer |
|---|---|
| \(W(n)\) | How does total work grow with the input? |
| \(S(n)\) | How does the longest dependency path grow? |
| \(W(n)/S(n)\) | What is the average parallelism? |
| \(T_p\) | What are the lower and upper bounds with \(p\) processors? |
| Speedup | Compared to sequential time, what is the maximum speedup? |
| Efficiency | What fraction of processing capacity is used productively? |
| Space | How does peak memory change as parallelism increases? |

## 20. Common mistakes

**Equating work with span.** Work is the total cost of all operations; span counts only the longest dependency path.

**Adding spans of branches that run in parallel.** If branches are independent and launched together, the span of the branched part is the maximum of the branch spans, not the sum.

**Choosing the path with the most vertices when costs differ.** Span is the path with the largest total weight. A path with fewer vertices can still be longer if its vertices have high costs.

**Assuming more processors always reduces time by \(1/p\).** The \(W/p\) bound ignores span. Time cannot be less than \(S\).

**Treating \(W/S\) as the exact number of threads to create.** This is average parallelism, not the optimal task count at every instant.

**Ignoring the combine step.** Branches may run independently, yet final results still need to be merged. Work and span of the combine step must be counted.

**Omitting auxiliary costs.** If creating tasks, transferring data, or synchronizing takes significant time, the idealized model underestimates real running time.

**Confusing the code's DAG with the problem's DAG.** Sequential syntax can hide independent operations; parallel syntax can hide race conditions.

**Using operation count instead of weighted cost when operations are heterogeneous.** If multiplication costs more than addition, use weights or explicitly state a unit-cost assumption.

**Applying Brent's bound without stating assumptions.** The scheduling bound relies on the DAG model and assumptions about processors, ready operations, and coordination cost.

**Ignoring memory.** \(W\) and \(S\) are insufficient to conclude that an algorithm uses little memory or has good bandwidth behavior.

## 21. Self-check exercises

### Exercise 1 — Definition of work

A DAG has 20 vertices, each being a unit operation. What is the total work?

**Answer:** \(W=20\), because work equals the sum of costs of all vertices.

### Exercise 2 — Definition of span

A DAG has three independent branches, each a chain of length 4, 7, and 5 unit operations respectively, with no combining step afterward. What is the span?

**Answer:** \(S=7\), which is the length of the longest branch.

### Exercise 3 — Lower bound in p

A computation has \(W=120\), \(S=15\), and runs on \(p=8\) processors. What is the lower bound for \(T_p\)?

**Answer:**

\[
T_p\ge\max(120/8,15)=15.
\]

### Exercise 4 — Average parallelism

With \(W=120\), \(S=15\), what is the average parallelism?

**Answer:**

\[
W/S=120/15=8.
\]

### Exercise 5 — Maximum speedup

If \(W=120\), \(S=15\), and processor count \(p=32\), what is the upper bound on ideal speedup?

**Answer:**

\[
Speedup\le\min(32,120/15)=8.
\]

### Exercise 6 — Reduction tree

Compute the sum of 16 elements using a balanced reduction tree, where each addition has unit cost. What are the work and span?

**Answer:**

\[
W=16-1=15,\qquad S=\log_2 16=4.
\]

### Exercise 7 — Dependency chain

A chain has 50 unit operations, where each operation needs the result of the previous one. Compute \(W,S\) and average parallelism.

**Answer:**

\[
W=50,\quad S=50,\quad W/S=1.
\]

### Exercise 8 — Independent loop

There are \(n\) independent tasks, each taking \(c\). Write the work and span.

**Answer:**

\[
W=nc,\qquad S=c.
\]

### Exercise 9 — Parallel recursion

An algorithm splits a problem into two independent halves, processes them in parallel, and combines with span \(g(n)\). Write the span recurrence if the two halves have the same size.

**Answer:**

\[
S(n)=S(n/2)+g(n).
\]

### Exercise 10 — Sequential recursion

If the two subproblems must run sequentially, how does the span recurrence change?

**Answer:**

\[
S(n)=2S(n/2)+g(n).
\]

### Exercise 11 — Missing dependency

If an operation reads data written by another operation but the DAG has no dependency edge, what can happen?

**Answer:** A schedule may run both operations concurrently, causing reads of unready data or a race condition, leading to wrong results.

### Exercise 12 — Interpreting Brent's theorem

A computation has work \(W\), span \(S\), and runs on \(p\) processors in an idealized model. What is the commonly used greedy time bound?

**Answer:**

\[
T_p=O(W/p+S).
\]

This bound relies on the assumptions of the DAG model and does not automatically include practical system overheads.

## 22. Lesson completion criteria

You have mastered total work and span when you can:

- Construct a DAG that accurately represents the dependencies of a computation.
- Compute \(W\) by summing the costs of all operations.
- Compute \(S\) as the maximum-weight path.
- Distinguish total operation count from the mandatory sequential chain of operations.
- Prove \(T_p\ge W/p\) and \(T_p\ge S\).
- Apply the bound \(T_p=O(W/p+S)\) in the greedy scheduling model.
- Compute average parallelism \(W/S\).
- Derive the speedup limit \(\min(p,W/S)\).
- Formulate work and span recurrences for loops, reduction trees, and recursive algorithms.
- Identify trade-offs between reducing span and increasing work.
- Explain why scheduling, communication, synchronization, and memory costs alter real-world performance.

\(W\) tells how much work the algorithm must do; \(S\) tells the longest dependency chain that every schedule must respect. Analyzing both helps evaluate true parallelism potential, set realistic bounds on speedup, and identify which parts of an algorithm's structure need improvement before increasing the processor count.
