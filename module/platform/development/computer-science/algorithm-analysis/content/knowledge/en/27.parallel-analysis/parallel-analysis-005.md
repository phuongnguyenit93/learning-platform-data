# Brent's theorem and scheduling model assumptions

When an algorithm is divided into multiple tasks that can run concurrently, the number of processors is not the only factor determining completion time. Tasks may be independent, yet they may also depend on one another: a task is ready only after its predecessor tasks finish. Therefore, even with very many processors, a long dependency chain still forces part of the work to execute sequentially.

Brent's theorem describes the relationship between three quantities: total work \(W\), critical-path length \(S\), and processor count \(P\). For a dependency graph consisting of unit operations and a greedy scheduler, execution time \(T_P\) is bounded by:

\[
\boxed{
\max\left(\frac{W}{P},S\right)
\le T_P
\le \frac{W}{P}+S
}
\]

The lower bound indicates the limit imposed by total work and dependency chains. The upper bound states that a greedy schedule can finish in roughly total work divided by processor count, plus the critical-path length. This result holds only in the stated scheduling model. Data transfer, synchronization, task creation, memory contention, or indivisible tasks can make real execution time differ.

This lesson defines work and span, proves Brent's bound by classifying scheduling steps, explains average parallelism \(W/S\), and analyzes the conditions for using the result in algorithms and real systems.

## 1. Learning objectives

After this lesson, you can:

- Model a parallel computation as a directed acyclic graph (DAG).
- Define total work \(W\) and critical-path length \(S\).
- Explain the two lower bounds \(W/P\) and \(S\).
- State Brent's theorem for a greedy scheduler with unit operations.
- Prove the upper bound \(T_P\le W/P+S\).
- Distinguish a greedy scheduler from an arbitrary schedule.
- Compute average parallelism \(W/S\), speedup, and efficiency.
- Estimate execution time when the processor count P changes.
- Recognize the effects of granularity, synchronization, and data transfer costs.
- Identify cases where the model must be extended before applying Brent's bound.

## 2. Representing a computation as a DAG

### 2.1. Dependency nodes and edges

A parallel computation can be modeled as a directed acyclic graph:

\[
G=(V,E).
\]

Where:

- Each node \(v\in V\) is an operation or task.
- A directed edge \((u,v)\in E\) indicates that \(v\) can start only after \(u\) finishes.
- A DAG has no cycles, so there exists no dependency chain leading back to itself.

For example, the computation:

\[
z=(a+b)\cdot(c+d)
\]

has two independent additions. The multiplication can execute only after both additions finish.

This can be represented as:

~~~mermaid
flowchart TD
    A["Cộng a + b"] --> C["Nhân hai kết quả"]
    B["Cộng c + d"] --> C
    C --> D["Kết quả z"]
~~~

The two addition nodes do not depend on each other and can run concurrently. The multiplication node depends on both results.

### 2.2. Ready tasks

A node is called *ready* if all of its predecessor nodes have finished.

At a given point in time:

- A finished node does not need to be scheduled again.
- A node with at least one unfinished predecessor is not yet ready.
- A ready node can be assigned to an idle processor.

The set of ready nodes changes as execution progresses. When a node finishes, its child nodes can become ready.

### 2.3. An execution schedule

A schedule assigns each operation to a time interval and a processor such that:

- Each operation executes exactly once.
- No processor executes two operations simultaneously.
- All dependency constraints are respected.
- No operation starts before its required predecessors finish.

A valid schedule may leave a processor idle even when ready tasks exist. A good scheduler must avoid such waste.

## 3. Total work W

### 3.1. Definition

In the model where each node is a unit-duration operation, total work is the number of nodes in the DAG:

\[
\boxed{W=|V|.}
\]

If a computation has 1,000 unit operations, then \(W=1,000\), regardless of whether they run sequentially or in parallel.

W measures the total amount of computation the entire system must perform. Increasing the number of processors does not reduce W if the algorithm and DAG stay unchanged.

### 3.2. Work of a schedule

If a schedule uses P processors and completes in \(T_P\) time steps, the total number of processing slots provided is \(P T_P\). However, not every slot is necessarily used.

The total number of actually busy processing slots equals W in the unit-operation model:

\[
\text{Busy slots}=W.
\]

The remainder is idle processor time caused by lack of ready tasks or by a schedule failing to utilize resources.

### 3.3. Work is not synonymous with optimal sequential time

W is the number of operations in the parallel algorithm under consideration. It does not necessarily equal the time of the best sequential algorithm for the same problem.

A parallel algorithm may generate extra work to exploit concurrency, such as copying data, domain decomposition, spawning tasks, or performing redundant computations.

If \(T_1\) is the time of a reference sequential implementation, \(W\) can be regarded as the sequential cost of the DAG only when each operation has the same cost and that DAG executes sequentially with zero overhead. For a parallel algorithm to be effective, it is generally desirable that W is not much larger than the best sequential cost.

## 4. Critical-path length S

### 4.1. Definition

A path in a DAG is a sequence of nodes in which every node except the last has an edge to the next node.

Path length is the number of nodes on that path in the unit-operation model. A critical path is a longest path.

Let:

\[
\boxed{S=\text{length of the longest path in the DAG}.}
\]

S is also called the *span* or *depth* of the computation.

S measures the portion of work that cannot execute concurrently due to sequential dependencies.

### 4.2. Two-branch example

Consider the computation:

\[
z=(a+b)\cdot(c+d).
\]

The DAG has three main operations:

1. Compute \(a+b\).
2. Compute \(c+d\).
3. Multiply the two results.

The two additions run concurrently, but the multiplication must wait for both. Total work:

\[
W=3.
\]

The longest path goes through one addition and then to the multiplication, so:

\[
S=2.
\]

With two processors, the two additions run in the first step and the multiplication runs in the next step. Total time is 2 steps.

### 4.3. The critical path limits speed

Even with infinitely many processors, nodes on the critical path still must obey dependency order. Therefore:

\[
T_P\ge S.
\]

This is a lower bound independent of the processor count.

If S is large, increasing P may help little because the sequential portion still dominates running time.

## 5. Two fundamental lower bounds

Every valid schedule on P processors must respect two limits.

### 5.1. Bound from total work

There are P processors, each executing at most one unit operation per step. In \(T_P\) steps, total processing capacity does not exceed \(P T_P\).

To complete W operations:

\[
W\le P T_P.
\]

Thus:

\[
\boxed{T_P\ge\frac{W}{P}.}
\]

This bound is called the *work law*. It states that completion cannot be faster than total work divided by processing capacity.

### 5.2. Bound from the critical path

Every operation on the critical path must run in order. Therefore:

\[
\boxed{T_P\ge S.}
\]

This is the *span law* or *critical-path lower bound*.

### 5.3. Combining the two bounds

Time must satisfy both inequalities simultaneously:

\[
\boxed{
T_P\ge\max\left(\frac{W}{P},S\right).
}
\]

This is a key lower bound for evaluating a parallel schedule. If actual time is close to the lower bound, the schedule has effectively exploited the parallelism available in the DAG.

## 6. Brent's theorem

### 6.1. Statement in the unit-operation model

Consider a DAG of W unit operations with span S. There are P identical processors.

At each step, a *greedy* scheduler executes as many ready operations as possible, up to P operations:

- If at least P ready operations exist, it picks P operations.
- If fewer than P ready operations exist, it executes all of them.
- It never leaves a processor idle while unassigned ready operations remain.

With a greedy schedule, completion time satisfies:

\[
\boxed{T_P\le\frac{W}{P}+S.}
\]

Combined with the two lower bounds:

\[
\boxed{
\max\left(\frac{W}{P},S\right)
\le T_P
\le\frac{W}{P}+S.
}
\]

This is the commonly used form of Brent's theorem. Some statements have slightly different constants or step-time definitions; keep the operation and scheduling model consistent.

### 6.2. Meaning

The upper bound has two components:

- \(W/P\): the time needed if total work is divided evenly across P processors.
- \(S\): the additional time to handle sequential dependencies.

If the DAG has very much independent work compared to span, the \(W/P\) term dominates. If span is large, the sequential portion becomes the bottleneck.

This bound does not say every arbitrary schedule achieves that result. A scheduler that intentionally leaves processors idle while tasks are ready can be arbitrarily slow.

## 7. Proof of Brent's upper bound

We partition the steps of a greedy schedule into two types.

### 7.1. Full steps

A step is *full* if at least P operations are ready and the scheduler executes P operations.

Each full step completes P units of work.

Let F be the number of full steps. Since total work is W:

\[
FP\le W.
\]

Therefore:

\[
\boxed{F\le\frac{W}{P}.}
\]

### 7.2. Incomplete steps

A step is *incomplete* if fewer than P operations are ready. Because the greedy schedule executes all ready operations, at least one operation is executed in that step.

Consider the remaining DAG at the start of the step. Every critical path of the remaining work begins with a ready node, because the first node on the path has no remaining unfinished predecessors in that portion of the DAG.

Since an incomplete step has fewer than P ready nodes and the greedy scheduler executes all ready nodes, the first node of **every** current critical path is executed in that step.

After this step, no remaining path keeps length S: each old critical path has lost at least its first node. Every remaining path therefore has length at most S−1, so the span of the remaining DAG decreases by at least one unit.

Initially the span is S and it cannot drop below 0. Therefore, the number of incomplete steps U is bounded:

\[
\boxed{U\le S.}
\]

### 7.3. Adding the two step types

Total time is:

\[
T_P=F+U.
\]

Using the two inequalities just proved:

\[
T_P
\le\frac{W}{P}+S.
\]

Hence:

\[
\boxed{T_P\le\frac{W}{P}+S.}
\]

The proof shows that the upper bound comes from the greedy property. Each full step consumes lots of work; each incomplete step shortens the remaining critical path.

## 8. Greedy schedulers and necessary conditions

### 8.1. Work-conserving

A *work-conserving* scheduler never leaves a processor idle if a ready task exists that the processor can execute.

In the unit-operation and P identical-processor model, a greedy schedule executes up to P ready tasks at each step, so it is work-conserving.

### 8.2. Why is an arbitrary schedule not guaranteed?

Suppose there are 100 independent tasks, each taking one step, and 10 processors.

A greedy schedule finishes in:

\[
T_{10}=10.
\]

A poor schedule could assign only one task per step, leaving the other 9 processors idle. It would take 100 steps.

The DAG does not change; the difference comes from the scheduling policy. Therefore, Brent's upper bound cannot be applied to an arbitrary schedule lacking the greedy property.

### 8.3. Which task to pick when many tasks are ready?

In the unit-operation model, Brent's bound above does not require a specific priority order among ready tasks: the schedule just needs to execute the maximum possible number of tasks at each step.

In real systems, task selection can affect:

- Cache locality.
- Load balance across processors.
- Data transfer cost.
- Number of synchronizations.
- Ability to spawn further tasks.

When these factors carry costs, the basic unit model is not enough to predict real time.

## 9. Average parallelism W/S

### 9.1. Definition

The ratio:

\[
\boxed{\Pi=\frac{W}{S}}
\]

is called the average parallelism of the DAG.

It represents the average amount of work that can be exploited per unit time of the critical path, or total work relative to the longest sequential portion.

\(\Pi\) is not necessarily the maximum number of ready tasks at one moment. A DAG can have many independent nodes in some phases yet few ready nodes in other phases.

### 9.2. Connection to maximum speedup

In the idealized model, with one processor and zero overhead, the sequential time of the DAG is W.

Speedup on P processors:

\[
\operatorname{Speedup}(P)=\frac{W}{T_P}.
\]

Since \(T_P\ge S\), we have:

\[
\operatorname{Speedup}(P)\le\frac{W}{S}=\Pi.
\]

Since \(T_P\ge W/P\), we also have:

\[
\operatorname{Speedup}(P)\le P.
\]

Combining:

\[
\boxed{\operatorname{Speedup}(P)\le\min(P,\Pi).}
\]

This is the speedup limit imposed by processor count and DAG dependencies.

### 9.3. When P exceeds parallelism

If:

\[
P\gg\Pi=\frac{W}{S},
\]

then:

\[
\frac{W}{P}\ll S.
\]

The lower bound is dominated by span. Adding processors cannot shorten the critical path.

By Brent's bound:

\[
T_P\le\frac{W}{P}+S\approx S.
\]

When P is large enough, time approaches the span limit; additional hardware yields no proportional benefit.

### 9.4. Parallelism and slackness

The ratio:

\[
\sigma=\frac{W}{PS}
=\frac{\Pi}{P}
\]

can be used to describe the level of parallel work relative to processor count.

- If \(\sigma\) is significantly greater than 1, the DAG has abundant work relative to P and can likely keep processors busy.
- If \(\sigma\) is close to 1, average parallelism is roughly the processor count.
- If \(\sigma\ll1\), processor count exceeds average parallelism; many processors may be out of work during part of the schedule.

This is an aggregate metric; it does not replace inspecting DAG width at individual moments.

## 10. Speedup and parallel efficiency

### 10.1. Speedup

If reference sequential time is \(T_1\) and time on P processors is \(T_P\), speedup is defined as:

\[
\operatorname{Speedup}(P)=\frac{T_1}{T_P}.
\]

In the ideal DAG model with \(T_1=W\):

\[
\operatorname{Speedup}(P)=\frac{W}{T_P}.
\]

Ideal linear speedup is P, meaning time decreases by a factor of P. DAG dependencies can cap speedup at \(\Pi=W/S\).

### 10.2. Efficiency

Parallel efficiency:

\[
\operatorname{Efficiency}(P)
=
\frac{\operatorname{Speedup}(P)}{P}.
\]

In the idealized model:

\[
E(P)=\frac{W}{P T_P}.
\]

- \(E(P)=1\): every processor is busy throughout the entire duration.
- \(E(P)<1\): there is idle time or work is unevenly distributed.
- Efficiency drops when P exceeds available parallelism or overhead grows.

### 10.3. Efficiency bound from span

Since \(T_P\ge S\):

\[
E(P)
=
\frac{W}{P T_P}
\le
\frac{W}{PS}
=
\frac{\Pi}{P}.
\]

Therefore, if P is much larger than \(\Pi\), efficiency cannot be high even with a perfect scheduler.

## 11. Example: parallel sum via reduction tree

Suppose we need to sum 1,024 values using a balanced binary addition tree.

Each addition is a unit operation.

### 11.1. Work

To add n values into one sum requires n−1 additions:

\[
W=1024-1=1023.
\]

### 11.2. Span

The reduction tree has 10 levels because:

\[
2^{10}=1024.
\]

A path from leaf to root traverses 10 additions:

\[
S=10.
\]

### 11.3. With 8 processors

Lower bound from work:

\[
\frac{W}{P}
=
\frac{1023}{8}
\approx127.875.
\]

Lower bound from span:

\[
S=10.
\]

Therefore:

\[
T_8\ge\max(127.875,10)=127.875.
\]

Brent's bound for a greedy schedule:

\[
T_8\le127.875+10=137.875.
\]

Time is an integer number of steps, so a safe rounded bound is at most 138 steps in this model.

Average parallelism:

\[
\Pi=\frac{1023}{10}=102.3.
\]

Eight processors are far below average parallelism, so the DAG has enough work to keep processors active through most of the schedule.

### 11.4. If increased to 256 processors

When \(P=256\):

\[
\frac{W}{P}\approx3.996.
\]

Yet span remains 10, so:

\[
T_{256}\ge10.
\]

Brent's upper bound:

\[
T_{256}\le3.996+10\approx13.996.
\]

Even with many more processors, it cannot finish in fewer than 10 steps because the dependency chain of the addition tree is still length 10.

The example shows that increasing P helps only until span and DAG width become the primary limits.

## 12. Separating the algorithm from the scheduler

A parallel analysis must distinguish two layers:

**The algorithm** determines the DAG: how many operations exist, which dependencies exist, how many independent branches exist, and how long the critical path is.

**The scheduler** decides which ready operation is assigned to which processor and at what time.

Two algorithms solving the same problem can have different work and span. The same DAG can also have different running times under different schedulers.

For example, an algorithm with low work yet long span may perform poorly on many processors. An algorithm doing extra work to create many independent branches may have shorter span and run faster when sufficient resources exist.

Therefore, one should not report processor count alone. Report W, S, scheduler model, and overhead.

## 13. Tasks with different durations

### 13.1. Unit-operation model

Basic Brent's theorem assumes each node has a duration of one step. This allows counting W as the number of nodes and S as the number of nodes on the critical path.

If nodes have different durations, durations can be modeled as node weights:

\[
w(v)>0.
\]

Then:

\[
W=\sum_{v\in V}w(v),
\]

and span is the maximum total weight along a path:

\[
S=\max_{\pi}\sum_{v\in\pi}w(v).
\]

The lower bounds \(T_P\ge W/P\) and \(T_P\ge S\) still make sense in an ideal continuous-processing model.

### 13.2. Indivisible tasks

If a long task cannot be preempted or split into smaller parts, the scheduler may fail to utilize all processors while that task is running.

In that case, one must not automatically apply the unit-step proof without adjusting the model. Use weighted-task scheduling results, specifying whether tasks are preemptible and how the scheduler handles them.

One option in algorithm design is splitting large tasks into smaller units if possible. Splitting can increase overhead and add dependency edges, so W and S must be recomputed.

## 14. Scheduling, synchronization, and data transfer costs

Basic Brent's bound assumes:

- Assigning an operation to a processor takes zero time.
- Operations have uniform cost.
- There is no resource contention apart from processor count.
- Data transfer between tasks has no separate cost.
- Synchronization and dependency waiting are fully modeled by DAG edges.
- There is no separate startup or teardown time.

In real programs, these assumptions are often not completely true.

### 14.1. Task creation and scheduling overhead

If a task is very small, the time to create, enqueue, and dispatch it can exceed computation time.

Let \(H_s\) be total scheduling overhead. A more realistic model might be:

\[
T_P^{\mathrm{real}}
\approx
T_P^{\mathrm{ideal}}+H_s
\]

as a rough estimate. In practice, overhead can overlap with computation or change the schedule, so it cannot always be simply added.

### 14.2. Synchronization

Barriers, locks, atomic operations, and waiting on results can stall processors even when other logical operations exist.

If synchronization is represented by dependency edges, the waiting portion can increase span. Yet the execution cost of synchronization primitives still requires separate modeling if they are not unit operations.

### 14.3. Data transfer

In multi-core systems, a task may need to read data from another core's cache or from RAM. In distributed systems, data must traverse the network.

A DAG with only dependency edges does not automatically count bytes transferred or network latency. The model can be extended with edge weights, communication costs, or an appropriate BSP/LogP model.

### 14.4. Memory contention

Multiple processors may access RAM or cache lines simultaneously. Memory bandwidth is finite; false sharing and cache coherence can increase time even when the DAG has lots of independent work.

In that case, P processors do not mean a linear P-fold increase in effective computing capacity.

## 15. Task granularity

Granularity describes the size of work per task.

- Tasks too small: creation and scheduling overhead make up a large share.
- Tasks too large: few ready tasks, load can become unbalanced.
- Moderate tasks: enough units to distribute, while coordination cost is amortized across many computations.

### 15.1. Loop partitioning example

Suppose a loop has n independent elements. One could create n tasks, each processing one element. Yet if each element takes only a few operations, creating n tasks can be very expensive.

Instead, divide into chunks of size g:

\[
q=\left\lceil\frac{n}{g}\right\rceil
\]

tasks, each processing about g elements.

As g increases:

- The number of tasks q decreases.
- Scheduling overhead can decrease.
- Load balance may worsen if per-element time is uneven.

As g decreases, there are more tasks for the scheduler to balance load, yet overhead increases.

### 15.2. How work and span change with granularity

If each element has fixed cost and chunks merely group elements, total computational work stays nearly unchanged. However, the number of coordination operations rises or falls.

Span can change because a chunk forms an indivisible unit. If a chunk sequentially processes g elements, the chunk's length can grow with g.

Therefore, choosing granularity is a decision affecting both schedulability and overhead.

## 16. Relation to work stealing

Work stealing is a dynamic scheduling strategy: each processor typically pulls work from its own deque; when out of work, it can steal a task from another processor.

For certain structured classes of computations, especially fully strict computations, work-stealing results state that expected time has the form:

\[
\mathbb{E}[T_P]
=
O\left(\frac{W}{P}+S\right)
\]

under the assumptions of the specific model and work-stealing algorithm.

One should not generalize this result to every DAG, every scheduler, or every system. Specify the computation class, task spawning style, steal cost, and probabilistic assumptions.

Brent's theorem provides a bound for a greedy schedule in an abstract model. Work stealing is a concrete mechanism aimed at producing a schedule close to that limit under certain conditions.

## 17. When is Brent's bound useful?

Brent's bound is useful when:

- Estimating parallel time from W and S before simulating a detailed scheduler.
- Comparing two DAGs with different total work and span.
- Identifying the useful processor count before span becomes limiting.
- Assessing whether an algorithm has enough parallelism for a multi-core machine.
- Designing tree reductions, divide-and-conquer algorithms, or parallel loops.
- Separating algorithmic limits from scheduler quality.

The bound is especially helpful at design time. It reveals idealized limits prior to adding hardware and implementation costs.

## 18. When is a richer model needed?

Do not directly use \(W/P+S\) as a real-time prediction if:

- Tasks have widely varying durations and are indivisible.
- Inter-processor communication costs are large.
- The algorithm is memory-bandwidth bound.
- There are many barriers or locks with significant overhead.
- The scheduler may leave processors idle while work remains.
- Tasks are spawned dynamically and task-creation cost is high.
- Input data must be read from storage devices.
- There are memory limits or cache contention.
- Some resources allow only one task to run at a time.

In these cases, extend the DAG with cost nodes or weights, or use an appropriate resource model. Brent's bound remains an ideal reference for the modeled work and dependencies, though it does not automatically capture every cost.

## 19. Workflow for applying Brent's theorem

A parallel algorithm can be analyzed in steps:

**Step 1: Identify operations.**

Choose a clear unit of work, such as an addition, an element evaluation, or a chunk.

**Step 2: Build the dependency DAG.**

Create a node for each operation and an edge for every mandatory ordering constraint.

**Step 3: Compute work W.**

Sum the costs of all operations. For unit operations, W is the number of nodes.

**Step 4: Compute span S.**

Find the longest path by duration. For unit operations, S is the number of nodes on the critical path.

**Step 5: Identify P.**

State the number of identical processors capable of concurrent execution.

**Step 6: Check the scheduler.**

Determine whether the scheduler is greedy/work-conserving and whether any ready task is skipped.

**Step 7: Compute time bounds.**

Use:

\[
\max(W/P,S)\le T_P\le W/P+S.
\]

**Step 8: Compute parallelism.**

Compute \(\Pi=W/S\) to check whether P exceeds average parallelism.

**Step 9: Incorporate overhead into the model.**

Estimate scheduling, communication, synchronization, memory, and I/O.

**Step 10: Compare empirically.**

Measure time across different values of P, check speedup and efficiency, and explain gaps relative to the ideal bound.

## 20. Common mistakes

- **Equating W with parallel time.** W is total work, not running time with P processors.
- **Ignoring span.** Even with very large P, the critical path still takes at least S steps.
- **Using only W/P as a prediction.** That is a lower bound; dependencies can make time longer.
- **Assuming every schedule satisfies Brent's upper bound.** The upper bound requires a greedy schedule in the stated model.
- **Confusing node count with span.** W counts the entire DAG; S counts only the longest path.
- **Confusing parallelism W/S with maximum width.** W/S is an average ratio; it does not tell how many ready tasks exist at every moment.
- **Assuming large P is always good.** Once P exceeds W/S, most processors cannot be used effectively.
- **Forgetting synchronization costs.** Barriers and locks can introduce waiting time outside the unit model.
- **Ignoring data transfer.** A dependency DAG does not automatically describe network latency or bandwidth.
- **Making tasks too small.** Scheduling overhead can overwhelm work.
- **Making tasks too large.** Ready tasks may be insufficient to keep P processors busy.
- **Applying unit-operation results to indivisible long tasks.** Specify the duration model and preemptibility.
- **Using W as the best sequential time without checking.** A parallel algorithm may perform extra work.
- **Treating theoretical bounds as real measurements.** Real resources must be measured and modeled.

## 21. Self-check exercises

### Exercise 1: Work and span

A DAG has 40 unit-operation nodes. The longest path has 9 nodes. What are W and S?

**Solution.**

\[
W=40,\qquad S=9.
\]

### Exercise 2: Lower bound

An algorithm has W=120, S=15, and P=6. What is the time lower bound?

**Solution.**

\[
T_P\ge\max(120/6,15)=20.
\]

### Exercise 3: Brent's bound

With W=120, S=15, and P=6, what is the upper bound for a greedy schedule?

**Solution.**

\[
T_P\le120/6+15=35.
\]

Therefore:

\[
20\le T_P\le35.
\]

### Exercise 4: Parallelism

A DAG has W=900 and S=30. What is the average parallelism?

**Solution.**

\[
\Pi=W/S=900/30=30.
\]

### Exercise 5: Processors exceeding parallelism

With \(\Pi=30\), if P=120 processors are used, what is the upper bound on speedup?

**Solution.**

\[
\operatorname{Speedup}(P)\le\min(P,\Pi)=30.
\]

Speedup greater than 30 cannot be achieved in this DAG model.

### Exercise 6: Non-greedy schedule

There are 64 independent tasks, each taking one step, and P=8. How long does a schedule running only one task per step take? How long does a greedy schedule take?

**Solution.**

A schedule using only one processor takes 64 steps. A greedy schedule runs 8 tasks per step and therefore takes \(64/8=8\) steps.

### Exercise 7: Parallel summation

Add 256 values using a balanced binary tree. How many additions are there and what is the span?

**Solution.**

\[
W=256-1=255,
\qquad
S=\log_2 256=8.
\]

### Exercise 8: Maximum efficiency

A DAG has W=400, S=20, and P=40. What is the upper bound on efficiency from span?

**Solution.**

\[
E(P)\le\frac{W}{PS}
=\frac{400}{40\cdot20}
=0.5.
\]

Efficiency cannot exceed 50% in the idealized model with 40 processors.

### Exercise 9: Overhead

A program has many small tasks whose per-task computation time is lower than the time to create and enqueue a task. Is basic Brent's bound sufficient to predict time?

**Solution.** No. The basic model assumes zero scheduling cost. Task creation, queuing, and work distribution overhead must be accounted for, or granularity increased to reduce relative overhead.

## 22. Conclusion

Brent's theorem relates total work W, span S, and processor count P. Every valid schedule requires at least:

\[
\max(W/P,S)
\]

time. For a DAG of unit operations and a greedy scheduler, time is bounded above by:

\[
W/P+S.
\]

The proof relies on two types of steps: full steps consume P units of work, while each incomplete step decreases the span of the remaining DAG by at least one unit. Therefore, the number of full steps does not exceed W/P and the number of incomplete steps does not exceed S.

The ratio \(W/S\) describes average parallelism and bounds speedup due to dependencies. Increasing processor count helps only when the DAG supplies enough ready work. On real systems, scheduling, synchronization, data transfer, memory, and I/O can push time above the ideal bound. An accurate analysis must state the DAG, operation unit, scheduler, and which costs are or are not modeled.
