# Static Scheduling and Dynamic Scheduling

## Learning Objectives

After this lesson, learners will be able to:

- Explain **scheduling** in dataflow and distinguish when a task becomes eligible to run from when the scheduler actually allocates resources to it.
- Compare **static scheduling** and **dynamic scheduling** in terms of prior information required, coordination overhead, adaptability, and predictability.
- Construct a static schedule for a dependency graph or a Synchronous Dataflow (SDF) network using the repetition vector, topological order, and resource limits.
- Describe ready queues, dependency tracking, priority, critical path, fairness, and work stealing in a dynamic scheduler.
- Analyze the impact of schedules on throughput, latency, memory, fairness, and progress without confusing execution schedules with logical results.
- Understand hybrid models: pre-scheduling parts of the graph with stable structure and dynamically scheduling regions with conditions or variable processing times.
- Implement a Java example using `CompletableFuture` and executors, while recognizing what the API leaves to the runtime to decide.

In **Dataflow Programming**, tasks are connected by dependency relations. A task can only run when its required input data is ready, but **being eligible to run does not mean running immediately**. The scheduler decides which task receives CPU, threads, connections, or other resources, and that decision affects completion time, resource utilization, and pipeline stability.

Two common organization approaches are **static scheduling**, in which task order or assignment is determined before execution, and **dynamic scheduling**, in which the runtime continuously observes the current state and picks a ready task. Neither is best for every graph: the choice depends on how much is known in advance about structure, token rates, processing times, and resources.

## 1. Where Does Scheduling Fit in Dataflow?

Consider an order processing pipeline:

```mermaid
flowchart LR
    IN["Receive order"] --> VALID["Validate"]
    VALID --> PRICE["Calculate price"]
    VALID --> RISK["Risk scoring"]
    PRICE --> JOIN["Create decision"]
    RISK --> JOIN
    JOIN --> SAVE["Save result"]
```

After `Validate` completes, both `Calculate price` and `Risk scoring` are eligible to run. The scheduler can:

- Run `Calculate price` first, then `Risk scoring`.
- Run both branches concurrently on two workers.
- Prioritize `Risk scoring` if that branch is typically slower.
- Run an I/O-bound branch on a dedicated executor, reserving CPU workers for computations.

In all of the above cases, the dependency relation remains identical: `Create decision` must wait for both branches. The scheduler chooses an **execution schedule** within those constraints.

### 1.1. States of a Task

A runtime typically needs to distinguish the following states:

| State | Meaning |
| --- | --- |
| **Blocked / waiting for dependency** | Missing results or tokens from a mandatory dependency |
| **Ready** | Has sufficient data and conditions to run |
| **Queued** | Placed into a queue waiting for execution resources |
| **Running** | Actively using a worker or resource |
| **Completed** | Produced its result successfully |
| **Failed / cancelled** | Terminated due to an error or cancellation |

Some runtimes merge `Ready` and `Queued`, but conceptually they differ: a task can be ready without yet being selected by the scheduler. When a task completes, the runtime updates dependency states; newly eligible tasks are placed into the ready set.

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Ready: Dependencies completed
    Ready --> Queued: Scheduler enqueues
    Queued --> Running: Worker available
    Running --> Completed: Success
    Running --> Failed: Error
    Running --> Cancelled: Cancellation
    Failed --> [*]
    Completed --> [*]
    Cancelled --> [*]
```

### 1.2. Scheduling Differs from Dependency Resolution

**Dependency resolution** determines whether a task has sufficient inputs. **Scheduling** decides when and where that task executes. If a task is waiting for a database result, increasing the number of CPU workers may not make the task ready any faster. Conversely, if thousands of tasks are ready but only four workers exist, the bottleneck lies in capacity and scheduling policy.

## 2. Static Scheduling

**Static scheduling** determines a schedule or a major portion of it in advance based on available information about the graph and resources. Such information may include:

- Graph topology and dependency edges.
- Actor firing counts or production/consumption rates.
- Number of workers, resource types, and concurrency limits.
- Estimated execution times or WCET in real-time systems.
- Buffer capacities and deadline requirements.

The schedule is then executed by the runtime according to the precomputed plan. In simple cases, the schedule may be a sequence of actors; in parallel cases, it can also specify **which task runs on which processor and during which time interval**.

### 2.1. Static Schedule Example for a DAG

For the order graph above, assume the structure and task count are fixed. One valid topological order is:

```text
Receive order -> Validate -> Calculate price -> Risk scoring
              -> Create decision -> Save result
```

This is a valid sequential schedule. A parallel schedule can be described in stages:

```text
Stage 1: Receive order
Stage 2: Validate
Stage 3: Calculate price  ||  Risk scoring
Stage 4: Create decision
Stage 5: Save result
```

```mermaid
flowchart TB
    S1["Stage 1: Receive order"] --> S2["Stage 2: Validate"]
    S2 --> S3["Stage 3: Calculate price"]
    S2 --> S4["Stage 3: Risk scoring"]
    S3 --> S5["Stage 4: Decision"]
    S4 --> S5
    S5 --> S6["Stage 5: Save"]
```

A static schedule may indicate that two branches share a stage, but the runtime still needs resources to run them concurrently. If there is only one worker, they will run sequentially in a valid order.

### 2.2. Static Scheduling for Synchronous Dataflow

In SDF, each actor consumes and produces a fixed number of tokens per firing. We can compute the **repetition vector** from the balance equations, then build a schedule that executes the required number of firings of each actor in one period.

Example:

```mermaid
flowchart LR
    A["A: produce 2"] -->|"A-B"| B["B: consume 3, produce 2"]
    B -->|"B-C"| C["C: consume 1"]
```

Balance equations:

\[
2q_A=3q_B,\qquad 2q_B=q_C
\]

Smallest positive integer repetition vector:

\[
q=(q_A,q_B,q_C)=(3,2,4)
\]

A valid periodic schedule:

```text
A, A, B, C, C, A, B, C, C
```

The schedule can be verified before deployment: each firing must have enough input tokens; each actor runs the exact required number of times; the final marking returns to the initial marking. With fixed topology and rates, the runtime can repeat this firing sequence without re-deciding which actor is ready at each step.

### 2.3. Advantages and Limitations

| Advantages | Limitations |
| --- | --- |
| Lower runtime coordination overhead because the schedule is precomputed | Requires prior knowledge of topology/rates and key constraints |
| Firing counts and peak buffer usage can be predicted | Hard to adapt when conditional branches or arrival data change |
| Easier to analyze deadlines and resources in stable systems | Actual timing may drift if I/O or execution times vary |
| Can optimize schedules for locality, memory, or critical path | Scheduling and rescheduling when topology changes can be costly |
| Supports pre-deployment verification | One failing or slow task can stall downstream steps in the plan |

Static scheduling is particularly well suited to signal processing pipelines, SDF graphs, fixed-structure workflows, and systems requiring high predictability. It is less favorable when task counts and dependency relations are only known at runtime.

## 3. Dynamic Scheduling

**Dynamic scheduling** lets the runtime select tasks based on current state. When a task completes, the scheduler updates dependencies, places newly ready tasks into the queue, and selects the next task according to policy.

```mermaid
flowchart TD
    DONE["Task completes"] --> UPDATE["Update dependency counters"]
    UPDATE --> READY["Find newly ready tasks"]
    READY --> QUEUE["Ready queue"]
    QUEUE --> SELECT["Scheduler selects task"]
    SELECT --> WORKER["Worker executes"]
    WORKER --> DONE
```

A task may become ready earlier or later depending on execution times and arriving data. The scheduler does not necessarily know the entire task order beforehand.

### 3.1. Ready Queue and Dependency Counters

A common implementation for DAGs:

1. Each task stores the count of unfinished dependencies (`pendingDependencies`).
2. Tasks with counter 0 are placed into the ready queue.
3. A worker takes a task from the queue and executes it.
4. When a task completes, the runtime decrements the counter of each successor.
5. Any successor whose counter just reached 0 is placed into the ready queue.
6. Repeat until completion, error, or cancellation of the entire workflow.

The queue may be a FIFO, a priority queue, or multiple worker-local queues. How tasks are selected determines latency, fairness, and the ability to keep workers busy.

### 3.2. Task Selection Policies

| Policy | Idea | Benefits | Trade-offs |
| --- | --- | --- | --- |
| **FIFO** | Earliest ready task is picked first | Simple, easy to understand | Does not prioritize tasks on the critical path |
| **Priority-based** | High-priority tasks run first | Serves deadlines/critical flows | Low-priority tasks may suffer starvation |
| **Shortest-job-first** | Prioritize tasks with short estimated duration | Can reduce average wait time | Requires estimates; long tasks may wait a long time |
| **Critical-path-first** | Prioritize tasks with major impact on final completion time | Can reduce makespan | Requires DAG analysis and duration estimates |
| **Round-robin** | Rotate across groups or work streams | Improves fairness across groups | Does not necessarily optimize throughput |
| **Work stealing** | Idle workers take tasks from other workers' queues | Balances load when tasks are unevenly distributed | Incurs synchronization and task migration overhead |

No single policy optimizes every metric. For example, prioritizing short tasks can lower average latency while making long tasks wait longer; prioritizing the critical path can increase throughput of a large workflow while reducing fairness across workflows.

### 3.3. Work Stealing

In a work-stealing scheduler, each worker may have a local queue. A worker normally pops tasks from its own queue; when it runs out of work, it tries to take a task from another worker.

```mermaid
flowchart LR
    subgraph W1["Worker 1"]
        Q1["Local queue: A, B"]
    end
    subgraph W2["Worker 2"]
        Q2["Local queue: C"]
    end
    subgraph W3["Worker 3"]
        Q3["Local queue: empty"]
    end
    Q3 -.->|"steal task"| Q1
```

Worker 3 can steal a task from Worker 1's queue instead of sitting idle. This is useful when one branch spawns many subtasks while another has little work. However, tasks may migrate between workers, losing cache locality or requiring queue synchronization. Some runtimes such as Java's `ForkJoinPool` use work stealing; exact behavior depends on the implementation and how tasks are spawned.

## 4. Comparing Static and Dynamic Scheduling

| Criterion | Static scheduling | Dynamic scheduling |
| --- | --- | --- |
| Decision time | Before running or before a period | During execution |
| Required information | Topology, rates, resources, time estimates | Current state, dependencies, ready queue, and available resources |
| Graph structure | Usually fixed or rarely changing | Can be generated dynamically from data/conditions |
| Runtime overhead | Typically lower | Incurs queue, synchronization, and task-selection overhead |
| Adaptability | Limited if environment changes | More flexible under latency and data uncertainty |
| Buffer/time predictability | Favorable when assumptions hold | Requires runtime measurement/estimation; harder to predict accurately |
| Examples | Periodic SDF schedule, fixed pipeline | Request-driven task DAG, token-ready actors |

**An important distinction:** a statically declared graph does not mean the scheduler must be static. A DAG with a fixed topology can still be dynamically scheduled by the runtime when tasks complete at varying times. Conversely, a workflow with dynamic stages can use static schedules inside individual stages that have stable structure.

## 5. Hybrid Scheduling

In practice, many systems combine both approaches:

- Use static analysis for known parts of topology and rates.
- Use a dynamic scheduler to react to actual completion times, resources, and data.
- Keep some regions internally statically scheduled, while deciding at runtime when to launch those regions.

```mermaid
flowchart LR
    INPUT["Input"] --> STATIC1["Static stage: parse/normalize"]
    STATIC1 --> DYNAMIC{"Dynamic route"}
    DYNAMIC -->|"Type A"| A["Dynamic tasks A"]
    DYNAMIC -->|"Type B"| B["Dynamic tasks B"]
    A --> STATIC2["Static stage: aggregate"]
    B --> STATIC2
    STATIC2 --> OUT["Output"]
```

For example, a video system may use static scheduling for a decoding and frame-filtering pipeline with fixed rates, while using dynamic scheduling to distribute recognition tasks to workers based on current GPU load. When a frame contains no objects to recognize, that branch may spawn no tasks; a dynamic scheduler need not reserve a firing for an empty branch.

### 5.1. When to Use Which Approach?

| Situation | Suitable Direction |
| --- | --- |
| Fixed token rates, stable topology | Static schedule or SDF schedule |
| Fixed-step workflow with variable I/O times | Static DAG with dynamic scheduler |
| Task count depends on payload or conditional branches | Dynamic scheduling |
| Real-time system with clear WCET and deadlines | Static/partitioned scheduling after resource analysis |
| Pipeline with stable regions and uncertain regions | Hybrid scheduling |
| Uneven CPU tasks and many workers | Dynamic scheduling with work stealing or load-balanced queues |

## 6. Critical Path, Throughput, and Latency

Scheduling is not just picking the next task. It can change the completion time of the entire workflow.

Suppose the graph is:

```mermaid
flowchart LR
    A["A: 2 ms"] --> B["B: 8 ms"]
    A --> C["C: 3 ms"]
    B --> D["D: 2 ms"]
    C --> D
```

After A, B and C are independent. If enough workers are available, B and C can run concurrently. D must wait for both. Ignoring overhead:

- Branch A-B-D: `2 + 8 + 2 = 12 ms`.
- Branch A-C-D: `2 + 3 + 2 = 7 ms`.
- The critical path is A-B-D, with length 12 ms.

Reducing C from 3 ms to 1 ms does not reduce the final completion time in this example because C is not on the critical path. Raising B's priority or reducing B's duration has a more direct impact.

### 6.1. Estimating Earliest Finish Time

For a task `v` with duration `d(v)` and predecessor set `pred(v)`, the earliest finish time in an unlimited-resource model can be computed as:

\[
EFT(v)=d(v)+\max_{u\in pred(v)} EFT(u)
\]

If there are no predecessors, `EFT(v)=d(v)`. This formula assumes independent branches can run in parallel with no worker contention. When workers are finite, actual time also depends on assignment schedules and queues.

### 6.2. Makespan and Throughput

- **Makespan:** time from when the workflow starts until the last task finishes.
- **Latency:** time for one request/element to traverse the pipeline.
- **Throughput:** number of requests/elements completed per unit of time.
- **Utilization:** fraction of time a resource is busy doing useful work.

Optimizing one metric can worsen another. Batching many elements together can increase throughput while making the first request wait longer. Prioritizing small tasks can reduce average latency while prolonging a large workflow.

## 7. Fairness, Starvation, and Resource Limits

The scheduler must balance efficiency with execution rights across workloads.

### 7.1. Fairness and Starvation

**Fairness** is the degree to which the scheduler shares execution opportunities across tasks, workflows, or tenants. **Starvation** occurs when a task is perpetually delayed because other tasks are continuously prioritized.

For example, if a queue always picks the highest-priority task and a high-priority source continuously emits new tasks, low-priority tasks may never run. Risk can be mitigated with aging (increasing priority with wait time), per-tenant quotas, weighted fair queueing, or capping concurrent high-priority tasks.

### 7.2. CPU-Bound and I/O-Bound

| Workload Type | Characteristics | Scheduling Considerations |
| --- | --- | --- |
| CPU-bound | Uses CPU continuously for computation | Worker pool sized near available CPUs; measure contention |
| I/O-bound | Spends most time waiting on network/disk/external services | Can use higher concurrency, but must limit sockets, quotas, and in-flight tasks |
| Blocking task | Holds a thread while waiting | Separate executors or use suitable async APIs |
| GPU-bound | Waits on GPU devices/queues and device memory | Schedule according to GPU capacity, memory, and batching |

Do not put a long blocking task into the same small pool as short CPU tasks if it can occupy all workers. Separating executors or switching to non-blocking APIs helps, while still requiring limits on total pending work.

### 7.3. Limiting Concurrency and Queues

A dynamic scheduler should not accept unbounded tasks and hold them all in RAM. It needs:

- Bounded queues or admission control to reject/throttle under overload.
- Limits on in-flight tasks per service or partition.
- Timeouts and cancellation to release tasks that are no longer needed.
- Backpressure from downstream when processing capacity cannot keep up.
- Per-tenant/group quotas so one source cannot monopolize all workers.

If producers generate 2,000 tasks/sec while the system completes only 1,200 tasks/sec, the backlog grows by roughly 800 tasks/sec without throttling, durable persistence, or load shedding. Changing the scheduler policy cannot compensate indefinitely for insufficient processing capacity.

## 8. Java: Static Dependency DAG with Runtime Scheduler

The following example declares in advance a DAG with two independent compute branches and a combine step. The dependency structure is known upfront, while the executor decides when each callback executes.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class StaticDagDynamicRuntime {
    record Quote(long subtotalCents, boolean lowRisk) {}

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            CompletableFuture<Integer> input =
                CompletableFuture.completedFuture(12);

            CompletableFuture<Long> price = input.thenApplyAsync(
                quantity -> quantity * 2_500L, pool);

            CompletableFuture<Boolean> risk = input.thenApplyAsync(
                quantity -> quantity < 100, pool);

            CompletableFuture<Quote> quote = price.thenCombineAsync(
                risk, Quote::new, pool);

            System.out.println(quote.join());
        } finally {
            pool.shutdown();
        }
    }
}
```

Run with JDK 17 or later:

```bash
javac StaticDagDynamicRuntime.java
java StaticDagDynamicRuntime
```

Output:

```text
Quote[subtotalCents=30000, lowRisk=true]
```

Key points to note:

1. The dependency graph is declared upfront: `input → price`, `input → risk`, then `price + risk → quote`.
2. `price` and `risk` can run concurrently if the executor has free workers.
3. `thenCombineAsync` runs only when both futures complete successfully.
4. This is a **static DAG executed by a runtime scheduler**, not a static schedule in the sense of a pre-fixed firing sequence.
5. `CompletableFuture` does not guarantee completion order between the two branches; pure functions ensure the logical result does not depend on which branch runs first.

## 9. Java: Dynamic Branching Based on Data

When topology depends on the payload, branches can be created at runtime using `thenCompose`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DynamicBranchDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> result =
                CompletableFuture.supplyAsync(() -> 7, pool)
                    .thenComposeAsync(value -> {
                        if (value % 2 == 0) {
                            return CompletableFuture.supplyAsync(
                                () -> value * 2, pool);
                        }
                        return CompletableFuture.supplyAsync(
                            () -> value * 3, pool);
                    }, pool);

            System.out.println(result.join()); // 21
        } finally {
            pool.shutdown();
        }
    }
}
```

Here, only after obtaining the value `7` does the program choose the multiply-by-3 branch. If the input were even, the multiply-by-2 branch would be created. This is a form of **data-driven topology control**; the runtime cannot schedule all branches before knowing the payload.

`thenComposeAsync` flattens the future returned by the callback into a single result future. The example only illustrates branch selection; real systems also require error handling, timeouts, cancellation, and limits on how many branches can be spawned. If one request can generate thousands of child tasks, admission control and bounded concurrency are necessary.

## 10. Common Scheduler Design Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Treating a ready task as a running task | Misjudges capacity and latency | Measure ready queue, running, and blocked separately |
| Choosing a static schedule when rates depend on payload | Schedule does not reflect actual firing counts | Use dynamic or hybrid scheduling |
| Putting all tasks into an unbounded queue | Backlog and memory grow uncontrollably | Bounded queues, admission control, backpressure |
| Strict priority for one group | Other groups starve | Aging, quotas, fairness policies |
| Running blocking I/O on a small CPU pool | Workers are held; CPU tasks have nowhere to run | Separate pools or use non-blocking I/O |
| Spawning too many tiny subtasks | Coordination overhead outweighs parallel gains | Batching, limit fan-out/concurrency |
| Optimizing short tasks while ignoring critical path | Makespan does not decrease | Prioritize tasks affecting final completion time |
| Assuming scheduler order determines logical output | Races and hard-to-find order dependencies | Keep dependencies explicit, pure functions, locked/ordered state |
| Not handling failed/cancelled tasks | Successors wait forever or state leaks | Define failure propagation and cleanup |

## 11. Process for Choosing and Verifying a Scheduling Strategy

1. **Describe the topology:** tasks, dependencies, conditional branches, loops, and I/O points.
2. **Assess predictability:** whether rates, task counts, execution times, and resources are fixed.
3. **Define objectives:** makespan, latency, throughput, buffer usage, deadlines, or fairness.
4. **Choose static, dynamic, or hybrid:** based on structure and degree of variability.
5. **Set resource bounds:** workers, queues, in-flight tasks, connections, memory, and quotas.
6. **Choose scheduler policy:** FIFO, priority, critical path, round-robin, or work stealing.
7. **Handle failures and cancellation:** how are successors handled when a predecessor fails or times out?
8. **Measure and test:** ready wait time, queue depth, task duration, utilization, throughput, latency, and starvation.
9. **Test under varied loads:** low load, bursts, slow branches, a dead worker, I/O timeouts, and topology changes.

Do not measure total workflow time alone. Measure **queue wait time** and **execution time** separately; if tasks run quickly yet wait a long time, the issue lies in the scheduler or resource limits rather than the algorithm inside the task.

## 12. Practice Exercises

### Exercise 1: Choose a Strategy

Choose static, dynamic, or hybrid for each scenario and explain:

1. A DSP pipeline with fixed topology where each actor has fixed production/consumption rates.
2. An API receiving requests where each request can spawn a varying number of subtasks depending on payload.
3. A fixed parse/normalize pipeline that subsequently branches by document type with different numbers of processing steps.
4. A real-time workflow with deadlines and analyzed worst-case execution times.

### Exercise 2: Identify Ready Tasks

Given the DAG:

```text
A -> C -> E
B -> C
B -> D -> E
```

1. Initially, which tasks are ready?
2. When A completes but B has not, is C ready?
3. When both A and B complete, which tasks can be placed into the ready queue?
4. Why might a ready task still not execute immediately?

### Exercise 3: Critical Path

Graph:

```text
S(2 ms) -> A(6 ms) -> C(3 ms)
       \-> B(2 ms) -> C(3 ms)
```

1. Which path is the critical path?
2. What is the ideal completion time if A and B run in parallel after S?
3. If B is reduced from 2 ms to 1 ms, does makespan change? Why?

### Exercise 4: Fairness and Queues

A scheduler always picks the highest-priority task. One tenant continuously submits high-priority tasks, while another tenant has low-priority tasks waiting for a long time.

1. What risk occurs?
2. Name two policies to mitigate starvation.
3. Why are bounded queues and fairness two separate concerns?

### Exercise 5: Distinguish Graph and Schedule

A DAG is fully declared in advance, but the runtime only places successors into the ready queue when predecessors complete. Is this static or dynamic scheduling? Explain the difference between **static topology** and **static execution schedule**.

### Reference Answers

- **Exercise 1:** (1) Static, because topology and rates are fixed; (2) Dynamic, because task counts depend on payload; (3) Hybrid, because the initial part is stable while the later part depends on document type; (4) Static or partitioned static after WCET/deadline analysis, optionally combined with runtime monitoring as required.
- **Exercise 2:** Initially A and B are ready. When only A completes, C is not yet ready because it still depends on B. When A and B complete, C and D become ready. Both C and D must also complete before E becomes eligible. Ready tasks may wait due to no available workers, queue priority favoring other tasks, or limited resources.
- **Exercise 3:** Critical path is `S → A → C`, length `2 + 6 + 3 = 11 ms`. A and B can run in parallel; C waits for the longer A branch. Reducing B does not change makespan because B is not on the critical path.
- **Exercise 4:** Low-priority tasks can starve. Techniques include aging, per-tenant quotas, weighted fair queues, or capping in-flight high-priority tasks. Bounded queues limit the number of retained elements; fairness determines how processing opportunities are shared among task groups.
- **Exercise 5:** The topology is static, but the runtime selects ready tasks based on completion state and available workers, so this is dynamic scheduling. A static execution schedule must predetermine execution order or assignment; merely knowing dependency edges upfront is not enough to call it a static schedule.

## Summary

**Static scheduling** determines task order or assignment upfront when topology, token rates, and resource constraints are sufficiently stable; it facilitates predicting buffers, timing, and deadlines. **Dynamic scheduling** selects tasks from actual ready state, adapting well to conditional branches, variable I/O times, and fluctuating loads, though it requires managing queues, fairness, and coordination overhead. Many systems combine both: pre-analyzing stable portions and using a runtime scheduler for parts that cannot be known beforehand. When evaluating a strategy, consider dependencies, critical path, throughput, latency, memory, fairness, and failure handling together.
