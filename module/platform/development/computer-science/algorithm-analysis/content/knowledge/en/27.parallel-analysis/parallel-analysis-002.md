# Task graphs and dependencies limiting concurrent execution

A parallel algorithm may contain a lot of work, yet not all work can run at the same time. A task can start only when the results it depends on are ready. A task graph represents these before-after relationships with vertices and directed edges. From the graph, we determine the total amount of work, the critical path, potential parallelism, and speed limits when only finitely many processors are available.

Task graphs help distinguish two reasons why a program fails to speed up: lack of processors or lack of independent work to assign to processors. If all tasks depend sequentially on one another, adding processors does not shorten the critical path. If there are many independent branches but too few tasks or an unbalanced split, some processors may have to wait. Proper analysis must account for data dependencies, synchronization, task creation overhead, and data exchange.

This lesson belongs to the **Parallel Analysis** chapter of the course on analyzing correctness, time, and space of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also covers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Model an algorithm as a directed acyclic task graph.
- Interpret dependency edges and identify the set of ready tasks.
- Compute work, span, critical path, and potential parallelism.
- Derive time bounds with \(P\) processors.
- Distinguish true data dependencies from dependencies induced by implementation.
- Identify read-write dependency types and control dependencies.
- Evaluate the effects of task size, synchronization, communication, and load imbalance.

## 1. From sequential algorithms to a set of tasks

A sequential algorithm is usually described as a sequence of operations. When moving to parallel execution, we partition the work into tasks. Each task is a unit of work that can be scheduled independently once its prerequisites are satisfied.

For example, to compute the sum of four elements:

\[
S=a_1+a_2+a_3+a_4
\]

We can compute two independent subsums:

\[
x=a_1+a_2,\qquad y=a_3+a_4
\]

and then compute:

\[
S=x+y
\]

The first two additions do not depend on each other and can run concurrently. The final addition must wait for both \(x\) and \(y\). This precedence structure is essential information for parallel analysis.

## 2. Directed task graphs

A task graph is represented as:

\[
G=(V,E)
\]

Where:

- \(V\) is the set of vertices, each vertex representing a task.
- \(E\) is the set of directed edges, each edge representing a dependency relation.

If there is an edge:

\[
(u,v)\in E
\]

then task \(v\) can start only after task \(u\) completes. We say \(u\) is a predecessor of \(v\), and \(v\) is a successor of \(u\).

A task graph must usually be a directed acyclic graph (DAG). If a dependency cycle exists, such as \(A\) waiting for \(B\), \(B\) waiting for \(C\), and \(C\) waiting for \(A\), no task in the cycle can complete first to unblock the next task.

### 2.1. Example diagram

Suppose tasks A and B are independent; C needs both A and B; D needs only A; E needs both C and D:

~~~mermaid
flowchart LR
    A[A: chuẩn bị dữ liệu] --> C[C: kết hợp kết quả]
    B[B: tính nhánh phụ] --> C
    A --> D[D: kiểm tra]
    C --> E[E: tạo kết quả]
    D --> E
~~~

From the diagram:

- A and B can start at the same time.
- C is ready only when A and B complete.
- D only needs to wait for A.
- E is ready only when C and D complete.

The graph describes the correctness conditions of an execution schedule; it does not prescribe which specific processor will run which task.

## 3. Ready tasks and topological order

A task \(v\) is called ready when all of its direct predecessors have completed. Tasks with no predecessors can be ready right from the start.

At any given time:

- If multiple tasks are ready, the scheduler can distribute them across multiple processors.
- If no task is ready while unfinished tasks remain, the schedule may have encountered a deadlock due to an incorrect dependency model or locked resources.
- If only one task is ready, many other processors must wait even though they still have computing capacity.

For a DAG, there exists at least one topological order: an ordering of vertices such that every vertex appears before its successors. A topological order proves that tasks can be arranged according to precedence relations without violating any dependency edge.

A topological order is not a complete parallel schedule. Many different topological orders can exist, and the scheduler must choose how to assign tasks to times and processors.

## 4. Weights of tasks and edges

In a simple model, each task has execution time \(w(v)\). Weighted graphs allow tasks to have different costs:

\[
w(v)\geq0
\]

Some models also assign weights to edges to represent data transfer, synchronization, or task startup costs. If edge \(u\to v\) has transfer cost \(c(u,v)\), task \(v\) can start only after the result from \(u\) is transferred to the execution site.

When ignoring communication cost, we are assuming data is shared with negligible cost or already included in task weights. When communication cost is significant, it must be included in the model rather than merely counting vertices.

## 5. Work: total amount of computation

Work, denoted \(W\), is the total execution time of all tasks if individual task costs are summed:

\[
\boxed{W=\sum_{v\in V}w(v)}
\]

In the unit-task model, \(W=|V|\). Work represents the total amount of work the system must complete, regardless of how many processors there are.

If the algorithm runs sequentially using the same task decomposition and without extra parallel overhead, the corresponding sequential time is approximately \(W\). In practice, an optimal sequential version may use a different algorithm or avoid some task-creation costs; therefore one should clarify whether \(W\) measures the parallel program or an equivalent sequential algorithm.

Work is a lower bound on total computing resources. Adding processors can distribute work, but does not eliminate the amount of work to be done.

## 6. Span and critical path

Span, denoted \(S\), is the length of a maximum-weight path in the DAG:

\[
\boxed{
S=\max_{\pi\text{ is a path in }G}
\sum_{v\in\pi}w(v)
}
\]

A path achieving the maximum value is called a critical path. Tasks on the critical path have dependencies that prevent them from overlapping in a way that violates ordering.

Even with infinitely many processors, execution time cannot be smaller than \(S\), because each task on the critical path must wait for its corresponding predecessor.

Span is not total work. Independent branches can run at the same time, so infinite-processor execution time is determined by the critical path, not the sum of times of all branches.

## 7. Example of computing work and span

Consider a DAG with four tasks:

- A takes 4 time units.
- B takes 6 time units.
- C takes 3 time units and requires A and B to finish.
- D takes 2 time units and requires only A to finish.

Edges:

\[
A\to C,\quad B\to C,\quad A\to D
\]

Work:

\[
W=4+6+3+2=15
\]

Main paths:

- A then C: \(4+3=7\).
- B then C: \(6+3=9\).
- A then D: \(4+2=6\).

Therefore:

\[
S=9
\]

The critical path is B then C. Although A and B can run simultaneously, C still must wait for B to finish; then C needs 3 more time units.

With infinitely many processors, one can schedule:

- Time 0–4: A and B run together.
- Time 4–6: D runs; B continues until time 6.
- Time 6–9: C runs.

Completion time is 9, matching the span.

## 8. Time bounds with P processors

Suppose there are \(P\) identical processors, each running only one task at a time. Every valid schedule must satisfy two bounds:

### 8.1. Work bound

Total processing capacity over time \(T_P\) is \(P T_P\). To complete work \(W\):

\[
P T_P\geq W
\]

Thus:

\[
T_P\geq\frac WP
\]

### 8.2. Span bound

Tasks on the critical path must execute sequentially according to dependencies. Therefore:

\[
T_P\geq S
\]

Combining:

\[
\boxed{
T_P\geq\max\left(\frac WP,S\right)
}
\]

This is a lower bound for any schedule on \(P\) processors. It shows that increasing processor count only helps until the \(W/P\) term is no longer larger than span.

## 9. Potential parallelism

The ratio:

\[
\boxed{\mathcal P=\frac WS}
\]

is called the parallelism or average parallelism of the DAG. It measures the average amount of work that can be executed in parallel along the critical-path duration.

If \(W/S=1\), the DAG is almost completely sequential: total work is approximately span.

If \(W/S\) is large, there is a lot of independent work relative to dependency depth.

For the example above:

\[
\mathcal P=\frac{15}{9}=\frac53
\]

This means average parallelism is limited to about 1.67 useful processors under the work-span model. Even if the system has 8 processors, this DAG does not contain enough independent work to keep all 8 processors busy the entire time.

## 10. Brent's law and greedy scheduling

A fundamental result in work-span analysis states that a DAG can be scheduled on \(P\) processors with time bounded by:

\[
\boxed{T_P=O\left(\frac WP+S\right)}
\]

This is commonly called Brent's law in an appropriate parallel computation model. Combining with the lower bound:

\[
\max(W/P,S)\leq T_P
\]

we see that work and span together determine the asymptotic order of time when a sufficiently good scheduler is available and overhead does not dominate.

A greedy scheduler that never leaves a processor idle when ready tasks remain typically achieves an upper bound of the same order. The idea is that at each moment, if fewer than \(P\) ready tasks exist then the DAG is constrained by dependencies along some paths; if at least \(P\) ready tasks exist then full processing capacity can be utilized.

This result is a guarantee for the idealized model. A real runtime also incurs task creation, queuing, data movement, synchronization, and resource contention costs.

## 11. Level-by-level scheduling and DAG width

An intuitive way to view concurrency potential is to partition the DAG into levels:

- Level 0 consists of tasks with no predecessors.
- Level 1 consists of tasks ready only after predecessors in the previous level finish.
- Continue until all tasks are assigned a level.

Tasks within the same level are not always independent if same-level edges exist; under the level definition based on longest depth, an edge from \(u\) to \(v\) makes \(v\)'s level strictly greater than \(u\)'s level, so there are no edges between two tasks at the same level.

The width of a level is the number of tasks that can run concurrently at that level. The maximum width across levels shows how many tasks can be ready simultaneously under this layering.

However, maximum width is not sufficient to determine running time. A DAG may have one very wide level while other levels are very narrow; total work and critical path still must be computed.

## 12. Types of data dependencies

Data dependencies arise when one task reads or writes data that another task also uses.

### 12.1. Read after write (RAW)

This is a true dependency: task B needs to read a value produced by A.

Example:

~~~text
A: x = compute()
B: y = x + 1
~~~

B must wait for A to finish writing x. We need the edge:

\[
A\to B
\]

### 12.2. Write after read (WAR)

Task B writes to a location whose old value A must read beforehand.

Example:

~~~text
A: y = x + 1
B: x = 0
~~~

If B writes x before A reads x, the result may change. Thus we must ensure A reads x before B writes x. This is an anti-dependency, which can arise from reusing the same storage location.

### 12.3. Write after write (WAW)

Two tasks write to the same location. If the write order affects the final result, an ordering must be specified:

~~~text
A: x = 1
B: x = 2
~~~

If the specification requires the final value to be 2, B must write after A. Without an ordering rule, the result can depend on the execution schedule.

### 12.4. Control dependencies

A task branch is executed only when a condition's outcome is known:

~~~text
A: flag = test(input)
B: process_left()   if flag
C: process_right()  if not flag
~~~

B or C is triggered only after A determines flag. Branches B and C do not need to run concurrently because only one branch is taken in a single execution.

## 13. True dependencies and implementation-induced dependencies

Not every sequential order in source code is a mandatory dependency. A loop may be written sequentially yet have data-independent iterations:

~~~text
for i = 0 to n - 1:
    B[i] = A[i] * 2
~~~

Each iteration only reads A[i] and writes B[i]. If memory regions do not overlap and there is no shared state, iterations can run in parallel.

Conversely:

~~~text
for i = 1 to n - 1:
    A[i] = A[i] + A[i - 1]
~~~

Each iteration reads the value just updated by the previous iteration. This is a chain-like loop-carried dependency and one cannot arbitrarily execute all iterations at once.

Some dependencies exist only because of shared temporary variables, locks, or sequentially updated data structures. Data can be redesigned or a reduction used to remove artificial dependencies, provided semantics are proven to remain correct.

## 14. Loop dependencies and reductions

Many aggregations can be transformed from a dependency chain into a reduction tree:

### Sequential summation

\[
s_1=a_1+a_2,\quad
s_2=s_1+a_3,\quad\ldots
\]

Each step depends on the previous result, so the span is \(\Theta(n)\).

### Tree summation

Pair up the sequence, add in parallel, and continue adding the subsums:

\[
W=\Theta(n),\qquad S=\Theta(\log n)
\]

If addition is associative and the result is allowed to change grouping order, a reduction tree preserves the sum mathematically.

For floating-point numbers, addition is not strictly associative due to rounding. A reduction tree may yield a result differing from sequential addition in the last bits. If exact reproducibility in sequential order is required, that constraint must be modeled or an appropriate guaranteed summation technique used.

## 15. Tasks that are too small and task-creation overhead

A graph with millions of tiny tasks does not necessarily run faster than one with fewer large tasks. Each task can incur:

- Cost of creation and enqueuing.
- Cost of dequeuing the task.
- Cost of synchronization and waking threads.
- Cost of passing references or copying data.
- Cost of context switching or runtime management.

If the work inside a task is too small, overhead can exceed the useful computation.

One way to reduce overhead is to coarsen multiple small operations into a larger task. However, grouping too much can reduce the number of ready tasks and hurt load balance. Task size should be chosen large enough to amortize management overhead, yet small enough to distribute work effectively.

## 16. Load imbalance

Suppose there are four independent tasks with times:

\[
1,\ 1,\ 1,\ 9
\]

With four processors, if each processor receives one task, three processors finish after 1 unit while the last processor must run for 9 units. Total time is still 9.

If the long task can be split into independent parts, work can be distributed more evenly. But if the long task has internal dependencies, splitting may be infeasible or increase overhead.

Task graphs help identify:

- Which branch has large work.
- Which task lies on the critical path.
- Which task can be subdivided.
- Where synchronization is required before proceeding.

A dynamic scheduler can distribute ready tasks over time, reducing reliance on static partitioning. Even so, it cannot bypass true dependencies in the DAG.

## 17. Speedup and processor efficiency

Let \(T_1\) be the running time on one processor and \(T_P\) be the running time on \(P\) processors.

Speedup:

\[
\boxed{S_P=\frac{T_1}{T_P}}
\]

Efficiency:

\[
\boxed{E_P=\frac{S_P}{P}}
\]

If \(T_1\approx W\), ideal speedup is \(P\), and ideal efficiency is 1.

From the span bound:

\[
T_P\geq S
\]

so:

\[
S_P\leq\frac WS=\mathcal P
\]

Potential parallelism \(\mathcal P=W/S\) limits speedup even when many processors are available.

If \(P\) far exceeds \(W/S\), most processors cannot be kept continuously busy. In that case, adding more processors usually yields little benefit.

## 18. Connection to Amdahl's law

If a fraction \(f\) of a program must run sequentially and the remainder can be perfectly parallelized, speedup on \(P\) processors is bounded by:

\[
S_P\leq
\frac{1}{f+\frac{1-f}{P}}
\]

As \(P\to\infty\):

\[
S_P\leq\frac1f
\]

The critical path in a DAG generalizes this idea: instead of a single sequential segment, there can be multiple dependency chains, branches, and convergence points. Work-span allows analyzing that structure in greater detail.

## 19. Correctness under concurrent execution

A correct DAG must represent all dependencies that affect the outcome. If an edge is missing, two tasks may run concurrently even though one needs data that the other has not finished producing.

Issues to check:

- **Race condition:** two tasks access the same data, with at least one writing, without proper synchronization.
- **Atomicity:** updates must be performed as an atomic operation if multiple threads modify state concurrently.
- **Visibility:** written results must become visible to successor tasks after synchronization completes.
- **Deadlock:** tasks or threads wait on one another in a resource cycle.
- **Determinism:** different schedules may alter the outcome if operations or update orders are not controlled.

Not every shared access creates a dependency. Multiple tasks can concurrently read immutable data. Issues arise when writes occur or when results depend on the order in which updates are observed.

## 20. Dynamic tasks and runtime dependency graphs

Some algorithms do not know the entire task graph prior to execution. New tasks may be spawned based on newly processed data:

- Graph traversal: when processing a new vertex, the algorithm discovers neighboring vertices.
- Divide and conquer: each task spawns two subproblems.
- Branch-and-bound search: states are expanded depending on bounds and data.
- Stream processing: new tasks appear as input data arrives.

In this case, the DAG is a logical model of actual dependencies, while the runtime builds or updates task queues during execution.

Analysis must also consider:

- Total number of spawned tasks.
- Maximum dependency depth.
- Amount of work in each branch.
- Cost of task creation and synchronization.
- Risk of spawning too many tiny tasks or too few parallel tasks.

If search branches depend on earlier results, the execution graph can vary across inputs. Analysis must then be parameterized by input or taken in expectation under a data model.

## 21. Communication and data transfer between tasks

A dependency edge may require transferring data from the processor running the predecessor task to the processor running the successor.

If the data has size \(s\), transfer cost can be simply modeled as:

\[
T_{\mathrm{comm}}=\alpha+\beta s
\]

Where:

- \(\alpha\) is the fixed latency for a single transfer.
- \(\beta\) is the cost per unit of data.
- \(s\) is the size of the transferred data.

If two tasks run on the same processor, data can pass through local memory or cache at lower cost. If they run on two different machine nodes, network communication may occur.

A DAG with many edges does not always incur heavy communication; one must examine data sizes on edges and how tasks are mapped onto processors. Conversely, a few edges can carry very large data and become bottlenecks.

## 22. Empirical measurement of work, span, and time

To evaluate a parallel program:

1. Record the total number of tasks and estimated total work.
2. Identify the critical path or estimate span from the execution DAG.
3. Measure single-processor time as a baseline.
4. Measure time across multiple values of \(P\).
5. Compute speedup and efficiency.
6. Record the number of ready tasks over time.
7. Measure synchronization wait time and communication cost.
8. Measure skew across processors to detect load imbalance.
9. Repeat across different input sizes and types.
10. Report both average time and percentiles when latency varies.

One should not measure only total time and conclude an algorithm has good or poor parallelism. Work, span, ready-task counts, overhead, and communication help explain why.

## 23. Workflow for analyzing a task graph

When given a parallel algorithm, carry out:

1. Identify elementary tasks and their weights.
2. Identify all mandatory precedence relations.
3. Draw the DAG and verify there are no cycles.
4. Identify ready tasks and graph levels.
5. Compute work \(W\) as the sum of vertex weights.
6. Compute span \(S\) as the longest path.
7. Compute parallelism \(W/S\).
8. Use \(\max(W/P,S)\) as the time lower bound.
9. Estimate the upper bound with a greedy schedule under work-span.
10. Add task creation, synchronization, data transfer, and I/O costs.
11. Check for race conditions and verify correctness of dependency edges.
12. Compare the model against measured speedup and efficiency.

A DAG with few edges is not necessarily well parallelizable; a DAG with many edges is not necessarily poor. What matters is the dependency structure, task weights, critical path depth, and edge execution costs.

## 24. Common mistakes

- **Confusing work with span.** Work is the total cost of all tasks; span is the cost of the longest dependency path.
- **Assuming many vertices means high parallelism.** If vertices are connected in a chain, they still must run sequentially.
- **Omitting data dependency edges.** A DAG missing edges can allow a schedule to produce wrong results.
- **Adding unnecessary edges.** Artificial dependencies reduce ready tasks and limit concurrency.
- **Using a topological order as a schedule.** A topological order only guarantees validity, not optimal time on \(P\) processors.
- **Taking \(W/P\) as the exact running time.** Span may be larger and become the limit.
- **Computing parallelism \(W/S\) and treating it as guaranteed speedup.** This is a potential limit in the model, not an implementation guarantee.
- **Ignoring tasks that are too small.** Management overhead can exceed useful computation.
- **Ignoring load imbalance.** One long branch can dictate completion time even when many processors are idle.
- **Treating every shared access as a dependency.** Multiple tasks reading immutable data can still run in parallel.
- **Ignoring edge communication.** Large data or network transfers can increase practical span.
- **Assuming reduction results are always identical to sequential order.** Floating-point numbers can differ due to addition grouping order.

## 25. Practice exercises

**Exercise 1.** A DAG has three tasks A, B, C with durations 5, 7, 2 respectively. A and B are independent; C needs both A and B. Compute work, span, and parallelism.

**Answer hint:**

\[
W=5+7+2=14
\]

The longest path is B then C:

\[
S=7+2=9
\]

Therefore:

\[
\mathcal P=W/S=14/9
\]

**Exercise 2.** For the DAG in Exercise 1, with \(P=4\) processors, what is the running-time lower bound?

**Answer hint:**

\[
T_P\geq\max(W/P,S)
=\max(14/4,9)=9
\]

Span dominates, so adding processors cannot reduce time below 9.

**Exercise 3.** Two tasks A and B both read variable x; neither writes x. Is it strictly necessary to add a dependency edge between them? Explain.

**Answer hint:** No. If x is immutable while both tasks read it, the reads can run concurrently. A dependency edge is only needed when there is a mandatory before-after relation, such as one task writing x and the other having to read the new value.

**Exercise 4.** A program has \(W=1\,200\) and \(S=60\). What is the potential parallelism? With 40 processors, what is the lower bound from work and span?

**Answer hint:**

\[
\mathcal P=W/S=20
\]

With \(P=40\):

\[
T_P\geq\max(1200/40,60)=\max(30,60)=60
\]

Span dominates; 40 processors exceed the average parallelism of the DAG.

## Conclusion

A task graph represents work as vertices and precedence relations as directed edges. Work \(W\) is the total cost of all tasks, while span \(S\) is the length of the critical path. On \(P\) processors, every schedule requires at least \(\max(W/P,S)\) time; an appropriate greedy schedule has an upper bound of the same order \(O(W/P+S)\) in the idealized work-span model. RAW, WAR, WAW, and control dependencies determine which tasks can truly run concurrently. Implementation analysis must also account for task size, load imbalance, synchronization, communication, and I/O, while ensuring the DAG retains enough dependencies for correct parallel results.
