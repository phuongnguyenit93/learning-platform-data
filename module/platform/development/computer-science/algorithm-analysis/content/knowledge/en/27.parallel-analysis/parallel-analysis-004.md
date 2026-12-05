# Time lower bounds from processor count and span

*Chapter: Parallel Analysis*

With \(P\) processors, an algorithm can perform multiple pieces of work at the same time. However, increasing the number of processors does not make every piece of work run concurrently: an operation may have to wait for the result of a previous operation. These waiting relationships form **dependency paths** in the computation graph and limit parallel speed.

Two fundamental quantities describe that limit:

- **Work \(W\):** the total amount of work of all tasks.
- **Span \(D\):** the length of the longest dependency path, also called critical-path length or depth.

In a model with \(P\) identical processors, where each processor executes at most one unit task in one unit of time, every task has duration one, and communication cost is not yet counted, we have two lower bounds:

\[
T_P\ge \frac WP,
\qquad
T_P\ge D.
\]

Therefore:

\[
\boxed{T_P\ge\max\left\{\frac WP,D\right\}.}
\]

The first bound states that \(P\) processors cannot process total work \(W\) faster than their combined capacity. The second bound states that tasks on a dependency path must be executed in order. Even with infinitely many processors, a dependency path of length \(D\) still requires at least \(D\) time units.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and space of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions with respect to input size. Work and span help assess whether an algorithm has enough parallel work to utilize \(P\) processors or is constrained by a long dependency chain.

## 1. Parallel computation model

To state lower bounds, we first fix the model.

In the basic model of this lesson:

1. There are \(P\) identical processors.
2. Each processor executes only one task at a time.
3. Each task has unit duration.
4. A task can start only when all of its predecessor tasks have completed.
5. Tasks that do not depend on one another can run concurrently.
6. Memory and data transfer are treated as unlimited or having zero cost in the initial model.

The last assumption isolates limits imposed by processor count and dependencies. On real systems, communication, synchronization, memory contention, and I/O can make running time larger than the ideal bound.

## 2. Directed acyclic dependency graph

A parallel computation is represented by a directed acyclic graph (DAG):

\[
G=(V,E).
\]

- Each vertex \(v\in V\) is a task.
- A directed edge \(u\to v\) means that \(v\) can execute only after \(u\) completes.
- A DAG has no cycles, because a task cannot indirectly depend on itself.

For example, to compute:

\[
z=(a+b)\cdot(c+d),
\]

there are two independent additions. The multiplication can execute only after both additions finish. The DAG has two unconnected addition nodes and one multiplication node receiving data from both addition nodes.

The two additions can run concurrently on two processors. The multiplication must wait for both.

## 3. Work: total amount of work

For a DAG with unit task durations, work is the number of vertices:

\[
\boxed{W=|V|.}
\]

If tasks have different durations \(w(v)\), work is the sum of durations:

\[
W=\sum_{v\in V}w(v).
\]

Work measures the total processing resources needed if summing the times of all tasks, regardless of whether they run concurrently or sequentially.

In the unit-task model, running the DAG on one processor takes \(W\) time units if there is no overhead. Hence, \(W\) is also usually the sequential time of that DAG itself:

\[
T_1=W.
\]

If a sequential algorithm is designed differently or has extra auxiliary work, one must distinguish \(W\) of the parallel DAG from the time of a reference sequential program.

## 4. Span and the longest dependency path

A path in a DAG is a sequence of tasks in which each subsequent task depends on the preceding task. For unit tasks, path length is the number of vertices on the path.

Span \(D\) is the maximum length among all dependency paths:

\[
\boxed{
D=\max_{\pi\text{ is a path in the DAG}}|\pi|.
}
\]

If tasks have time weights:

\[
D=\max_{\pi}\sum_{v\in\pi}w(v).
\]

A path achieving the maximum is called a **critical path**. Every valid execution schedule must preserve the order along this path. Tasks lying on the critical path cannot be executed concurrently with the next task on that same path.

Span is also called the ideal running time with infinitely many processors, assuming communication cost is ignored and every independent task can run immediately when ready:

\[
T_{\infty}=D.
\]

## 5. Proof of the lower bound from work

During time \(T_P\), each processor performs at most \(T_P\) units of work. With \(P\) processors, the maximum total work that can be completed is:

\[
P T_P.
\]

To finish the entire DAG, all \(W\) units of work must be executed:

\[
W\le P T_P.
\]

Dividing both sides by \(P\):

\[
\boxed{T_P\ge W/P.}
\]

Since execution time is usually an integer number of units when tasks have unit duration, one can write more tightly:

\[
T_P\ge\left\lceil\frac WP\right\rceil.
\]

The argument does not depend on the scheduling method. An algorithm may utilize processors very well, yet cannot exceed a total processing capacity of \(P\) tasks per unit time in this model.

## 6. Proof of the lower bound from span

Consider a longest dependency path with \(D\) tasks:

\[
v_1\to v_2\to\cdots\to v_D.
\]

Because \(v_{i+1}\) starts only after \(v_i\) completes, the tasks on this path must execute sequentially.

Each task takes one unit of time, so this path needs at least \(D\) units of time:

\[
\boxed{T_P\ge D.}
\]

Adding processors does not shorten the dependency chain. Additional processors can only help run tasks outside that path concurrently with ready tasks.

For weighted tasks, the total duration on the critical path is a lower bound:

\[
T_P\ge\max_{\pi}\sum_{v\in\pi}w(v).
\]

If a dependency edge also has a mandatory data-transfer latency \(\delta(u,v)\), that latency must be included in the weighted path length when modeling communication.

## 7. Combining the two bounds

We have proven:

\[
T_P\ge W/P
\]

and:

\[
T_P\ge D.
\]

Any execution time must satisfy both conditions simultaneously. Therefore:

\[
\boxed{
T_P\ge\max\left\{\frac WP,D\right\}.
}
\]

This is the fundamental lower bound of work-span analysis. It is commonly used to check how fast a parallel algorithm can possibly be before considering implementation overhead.

One must not add the two bounds into \(W/P+D\) and call that a general lower bound. From \(T_P\ge a\) and \(T_P\ge b\), we deduce \(T_P\ge\max(a,b)\), not necessarily \(T_P\ge a+b\).

## 8. Example: summation via parallel reduction tree

Given \(n\) numbers:

\[
x_1,x_2,\ldots,x_n.
\]

We need to compute:

\[
S=\sum_{i=1}^{n}x_i.
\]

A reduction tree adds two elements at each node:

- The first level adds pairs.
- The next level adds pairwise sums.
- Continue until one sum remains.

When \(n\) is a power of 2, the tree has:

\[
W=n-1
\]

additions and:

\[
D=\log_2 n
\]

dependency levels.

With \(P\) processors:

\[
T_P\ge
\max\left\{\frac{n-1}{P},\log_2 n\right\}.
\]

If \(n\) is not a power of 2, elements can be paired level by level using:

\[
D=\lceil\log_2 n\rceil,
\qquad W=n-1.
\]

A proper schedule can achieve time of the same order:

\[
O(n/P+\log n)
\]

in the idealized model. The reduction tree thus has linear work and logarithmic span.

## 9. Example: unparallelizable dependency chain

Consider the computation:

\[
x_1\to x_2\to x_3\to\cdots\to x_n,
\]

where each task needs the result of the immediately preceding task.

Then:

\[
W=n,\qquad D=n.
\]

Lower bound:

\[
T_P\ge\max\{n/P,n\}=n.
\]

Even with thousands of processors, time is still at least \(n\) units. This is a completely sequential computation.

A practical example is a sequence of state updates where each step must read the state produced by the previous step, or computing a linear recurrence directly:

\[
F_i=F_{i-1}+F_{i-2}.
\]

The sequential method has a dependency chain of length \(n\), although other algorithms such as fast doubling may exist with a different dependency DAG and lower depth.

## 10. Example: sequential parallel phases

Suppose an algorithm consists of \(r\) phases. In each phase, there are \(n\) independent tasks, followed by a synchronization step before moving to the next phase.

Work:

\[
W=rn.
\]

If each phase has a synchronization barrier and the phases are sequential, span is at least:

\[
D\ge r
\]

if each phase is viewed as a unit parallel step. If within each phase there is also a chain of \(d_i\) dependent steps, span is the sum of path lengths across each phase:

\[
D=\sum_{i=1}^{r}d_i
\]

under the corresponding structural assumptions.

Work bound for \(P\) processors:

\[
T_P\ge rn/P.
\]

Span bound:

\[
T_P\ge r
\]

in the unit-phase model. Therefore:

\[
T_P\ge\max\{rn/P,r\}.
\]

When \(P\ge n\), adding more processors does not reduce time below \(r\), because phases still must wait in order.

## 11. Parallelism: maximum average parallelism

The ratio:

\[
\boxed{\mathcal P=\frac WD}
\]

is called the parallelism of the DAG (which can also be understood as average parallelism).

It indicates how many times larger total work is than span. Since:

\[
T_P\ge\max\{W/P,D\},
\]

ideal speedup cannot exceed:

\[
\frac WD.
\]

If \(P\) is smaller than \(W/D\), the work bound \(W/P\) is usually the significant term. When \(P\) is larger than \(W/D\), the span bound \(D\) dominates and linear speedup in \(P\) can no longer continue.

Parallelism is the average number of tasks that can run concurrently across the entire length of the computation. It does not necessarily equal the maximum width of the DAG at a single moment.

## 12. Speedup and efficiency

Let \(T_1\) be sequential time and \(T_P\) be running time on \(P\) processors.

Speedup:

\[
S_P=\frac{T_1}{T_P}.
\]

Efficiency:

\[
E_P=\frac{S_P}{P}
=\frac{T_1}{P T_P}.
\]

If the DAG has work \(W=T_1\), from the work bound:

\[
T_P\ge W/P
\]

it follows that:

\[
S_P\le P.
\]

From the span bound:

\[
T_P\ge D
\]

it follows that:

\[
S_P\le W/D=\mathcal P.
\]

Combining:

\[
\boxed{S_P\le\min\{P,W/D\}.}
\]

Therefore, linear speedup can only be achieved while the processor count does not exceed available parallelism, and also depends on overhead and schedule quality.

## 13. Processor count saturation point

When:

\[
P\approx W/D,
\]

the work and span bounds have the same order:

\[
W/P\approx D.
\]

This is the regime where the processor count is large enough to exploit most of the DAG's average parallelism. Increasing \(P\) significantly beyond this level usually brings diminishing returns.

For example, if:

\[
W=10^9,\qquad D=10^4,
\]

then:

\[
W/D=10^5.
\]

A system with around \(10^5\) processors already reaches the average parallelism under work-span. If increased to \(10^6\), the span bound remains \(10^4\); one cannot expect a 10x speedup simply by adding processors.

The saturation point is a theoretical indicator. In practice, communication and resource contention may cause efficiency to drop before reaching this level.

## 14. Comparison with Brent's theorem

The lower bound states that time cannot be less than:

\[
\max\{W/P,D\}.
\]

To see whether a schedule can get close to that bound, we use the work-span scheduling result commonly associated with Brent's theorem: for a unit-task DAG and an appropriate greedy scheduler, an upper bound of the same order can be achieved:

\[
T_P=O(W/P+D).
\]

This result shows that work and span do not merely produce a lower bound; they also predict the time of a good parallel schedule in the idealized model.

Since:

\[
\max\{a,b\}\le a+b\le2\max\{a,b\},
\]

the two expressions \(\max\{W/P,D\}\) and \(W/P+D\) differ by at most a constant factor. Hence, the lower and upper bounds match asymptotically in the assumed model.

The theorem does not say that any arbitrary schedule achieves the bound. A poor schedule can leave processors idle even when ready tasks remain.

## 15. Example of computing time with a reduction tree

Suppose:

\[
n=2^{20},\qquad W=n-1,\qquad D=20.
\]

With \(P=2^{10}=1024\):

\[
\frac WP\approx\frac{2^{20}}{2^{10}}=2^{10}=1024.
\]

Since \(1024\) is larger than \(20\), the work bound dominates:

\[
T_P\ge1024.
\]

With \(P=2^{16}=65536\):

\[
\frac WP\approx16.
\]

Now span \(D=20\) is larger:

\[
T_P\ge20.
\]

Increasing processors from 1024 to 65536 cannot bring time below 20 units because the tree has 20 dependency levels. A good schedule can run in order \(W/P+D\), but actual time also depends on synchronization and data transfer costs between levels.

## 16. DAGs with heterogeneous task durations

In real applications, tasks do not necessarily take the same time. For example:

- A small integer addition may be fast.
- A matrix multiplication may take a lot of time.
- A file-reading task may wait on a device.
- A data-processing task may have input-dependent size.

Assign weight \(w(v)\) to each vertex. Work:

\[
W=\sum_{v\in V}w(v).
\]

Span:

\[
D=\max_{\pi}\sum_{v\in\pi}w(v).
\]

If each processor has a speed of one unit of work per unit time, we still have:

\[
\boxed{T_P\ge\max\{W/P,D\}.}
\]

If processors have different speeds, the processing-capacity model must be changed; one cannot use the formula with \(P\) directly as if all processors were identical.

## 17. Lower bounds with communication costs

In the basic model, dependency edges only specify ordering. In distributed or multi-core systems, data from a preceding task may need to be transferred to another processor.

Additional costs may include:

- Message send/receive latency.
- Transfer time proportional to data size.
- Synchronization or barriers.
- Bus, cache-line, or shared-memory contention.

If each edge on the critical path requires a minimum transfer latency \(\delta_i\), weighted span can be extended:

\[
D_{\mathrm{comm}}
=\max_{\pi}
\left(
\sum_{v\in\pi}w(v)
+\sum_{e\in\pi}\delta(e)
\right).
\]

Then:

\[
T_P\ge D_{\mathrm{comm}}.
\]

This is a specific modeling choice; not every dependency edge necessarily requires message passing. If two tasks run on the same processor or data is already in cache, the actual cost may differ.

## 18. Synchronization can create long dependency paths

A barrier forces tasks in the current phase to complete before the next phase begins. If an algorithm has \(r\) sequential barriers, span must include the latency of those barriers.

For example:

1. Each processor computes a local sum.
2. All processors wait at a barrier.
3. A reduction level combines the results.
4. Possibly another synchronization occurs before the next phase.

If each barrier has latency \(\sigma\), a dependency path traversing \(r\) barriers can contribute at least:

\[
r\sigma
\]

to time. When \(r\) is large, synchronization cost can dominate even if work is very large and many processors are available.

Optimizing parallel algorithms therefore often seeks to reduce the number of synchronization phases, batch work, or replace global barriers with local communication.

## 19. Low work is not enough to guarantee low time

An algorithm with small work can still have large span.

For example, a DAG that is a chain of \(n\) tasks has:

\[
W=n,\qquad D=n.
\]

Work is only linear, yet span is also linear. Increasing \(P\) cannot reduce time below \(n\).

Conversely, a DAG with many independent tasks can have:

\[
W=n,\qquad D=1
\]

if all tasks can run concurrently and finish in one step. Then, a sufficiently large number of processors can reduce time substantially.

To evaluate a parallel algorithm, one must examine both total work and dependency length. Only reporting operation count or only reporting processor count is insufficient.

## 20. Large work but small span

A DAG can have very many independent tasks at each level and only a few dependency levels. Then:

\[
W\gg D.
\]

This is the high-parallelism case. For instance, applying the same independent transformation to \(n\) elements has:

\[
W=\Theta(n),\qquad D=\Theta(1)
\]

if each element is processed in one unit task and there is no dependent aggregation step.

With \(P\) processors:

\[
T_P\ge\max\{\Theta(n/P),\Theta(1)\}.
\]

In the idealized model, as \(P\) grows to order \(n\), time can drop to a constant. Yet if results must be gathered, outputs written, or threads synchronized, those steps increase span.

## 21. A lower bound from processor count is not an execution guarantee

The expression:

\[
T_P\ge\max\{W/P,D\}
\]

only states that every valid schedule must take at least that amount of time. It does not claim that a schedule exists achieving the exact bound.

Actual time can be larger because:

- The scheduler does not distribute tasks well.
- Ready tasks are not discovered promptly.
- Tasks are too small relative to creation and management overhead.
- Data must be transferred between processors.
- Memory or bandwidth becomes a bottleneck.
- Synchronization, I/O, or resource contention occurs.

To prove an algorithm meets the bound, an upper-bound analysis is also needed, such as using Brent's theorem in an appropriate model or describing a concrete execution schedule.

## 22. Choosing processor count from work and span

If estimates of \(W\) and \(D\) are known, one can estimate the useful processor level:

\[
P^*\approx W/D.
\]

If \(P\ll P^*\), processing resources may be insufficient to exploit all parallel work. If \(P\gg P^*\), span limits time and many processors may have nothing to do.

In implementation, one also needs:

- Physical core count and hardware threads.
- Context-switching cost.
- Minimum beneficial task size.
- Task-creation and queuing overhead.
- Memory bandwidth and locality capability.
- Number of ready tasks at each point in time.

Estimating \(W/D\) is a starting point for choosing \(P\), not a substitute for benchmarking on the real architecture.

## 23. Extension: multiple resource types

Some algorithms require CPU, GPU, memory, and I/O together. In that case, the work bound \(W/P\) only reflects CPU resources if work is measured in CPU operations.

One can formulate separate bounds:

- CPU work divided by CPU capacity.
- Bytes transferred divided by memory bandwidth.
- I/O bytes divided by device bandwidth.
- Weighted critical path including mandatory latency.

Total time must be at least each resource bound and each dependency bound. In a simple model:

\[
T\ge\max\left\{
\frac{W_{\mathrm{CPU}}}{P},
\frac{Q_{\mathrm{mem}}}{\beta_{\mathrm{mem}}},
\frac{Q_{\mathrm{IO}}}{\beta_{\mathrm{IO}}},
D
\right\},
\]

where \(Q_{\mathrm{mem}}\), \(Q_{\mathrm{IO}}\) are data transfer amounts and \(\beta\) are corresponding bandwidths. This formula must be adjusted if resources cannot operate concurrently or share bandwidth.

## 24. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using only \(W/P\) as parallel time | Ignores dependency chains | Include span \(D\) |
| Using only \(D\) | Ignores total processing-capacity limit | Include \(W/P\) |
| Adding the two lower bounds into \(W/P+D\) | Two separate bounds only imply the max bound | Write \(\max\{W/P,D\}\) |
| Assuming adding processors always reduces time linearly | Span creates an insurmountable limit | Compute parallelism \(W/D\) |
| Confusing node count with longest path length | Many nodes can run concurrently | Compute the critical path on the DAG |
| Omitting task weights | Operations have different durations | Use weighted work and span |
| Omitting data transfer cost | Dependency edges may require communication | Add latency/communication to the model |
| Treating a lower bound as achievable time | A lower bound does not provide an execution schedule | Prove an upper bound or construct a concrete schedule |
| Using \(W/D\) as the exact required core count | This is average parallelism, not width at every instant | Combine DAG structure and benchmarking |
| Omitting barrier cost | Synchronization can chain phases sequentially | Count synchronization depth and cost |

## 25. Workflow for analyzing parallel time lower bounds

For a parallel algorithm:

1. **Describe the model.** Processor count \(P\), task durations, memory, and communication cost.
2. **Draw the DAG.** Each node is a task; each edge is a dependency relation.
3. **Compute work \(W\).** Sum the durations of all tasks.
4. **Find the critical path.** Compute span \(D\), including weights and mandatory latency if modeled.
5. **Derive the work bound.** \(T_P\ge W/P\).
6. **Derive the span bound.** \(T_P\ge D\).
7. **Combine.** \(T_P\ge\max\{W/P,D\}\).
8. **Compute parallelism.** \(\mathcal P=W/D\).
9. **Compare with the upper bound.** Check whether a greedy/Brent or concrete schedule achieves \(O(W/P+D)\).
10. **Examine overhead.** Communication, synchronization, memory, I/O, and scheduling.
11. **Choose \(P\).** Compare planned processor count against \(W/D\).
12. **Verify empirically.** Measure speedup, efficiency, CPU time, wall-clock time, and processor utilization.

## 26. Self-check exercises

### Exercise 1

A DAG has \(W=1200\) unit tasks and span \(D=30\). With \(P=10\), what is the time lower bound?

**Answer:**

\[
T_P\ge\max\{1200/10,30\}=120.
\]

### Exercise 2

For the same DAG, if \(P=100\), what is the lower bound?

**Answer:**

\[
T_P\ge\max\{12,30\}=30.
\]

Span dominates.

### Exercise 3

Why does a DAG with \(W=n\) and \(D=n\) not speed up when adding processors?

**Answer:** All work lies on a dependency chain of length \(n\). The span bound \(T_P\ge n\) does not decrease with \(P\).

### Exercise 4

A reduction tree summing \(n=2^{10}\) numbers has \(W=n-1\) and \(D=10\). What is the parallelism?

**Answer:**

\[
\mathcal P=\frac{2^{10}-1}{10}\approx102.3.
\]

### Exercise 5

From \(T_P\ge W/P\) and \(T_P\ge D\), what is the correct combined conclusion?

**Answer:**

\[
T_P\ge\max\{W/P,D\},
\]

not automatically the sum of the two quantities.

### Exercise 6

If tasks have different durations, how must the calculation of work and span change?

**Answer:** Work is the total duration of all tasks; span is the total duration along the longest dependency path.

### Exercise 7

Why can an algorithm with small \(W/P\) still take a long time to run?

**Answer:** A long dependency path, communication, synchronization, memory contention, or I/O can dominate running time. The work bound only reflects total processing capacity.

## 27. Conclusion

Parallel time lower bounds are determined by two independent limits. Total work \(W\) must be divided among \(P\) processors, so \(T_P\ge W/P\). The longest dependency path has span \(D\), and tasks on that path must execute in order, so \(T_P\ge D\). Combined:

\[
\boxed{T_P\ge\max\{W/P,D\}.}
\]

The ratio \(W/D\) describes average parallelism and indicates how many useful processors can be exploited before span becomes the bottleneck. Brent's theorem provides an upper bound of the same order \(O(W/P+D)\) for an appropriate greedy schedule in the idealized model, helping compare lower bounds with scheduling capability.

The formulas hold only under the stated model and assumptions. Weighted tasks, data transfer, barriers, memory, I/O, and heterogeneous processors can change work, span, or add resource bounds. A reliable analysis must describe the DAG, compute both work and critical path, and only then evaluate speedup and the effectiveness of the allocated processor count.
