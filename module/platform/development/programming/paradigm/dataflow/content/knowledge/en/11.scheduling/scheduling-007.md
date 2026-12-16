# Work Distribution, Fairness, and Starvation Avoidance

## 1. Why Does Dataflow Need a Scheduler?

In **Dataflow Programming**, work is described by processing nodes and the dependency relations between them. When data arrives, certain nodes become ready (*ready/enabled*); the runtime must decide which node executes, on which worker, and at what time. That is the job of the **scheduler**.

For example, an order processing pipeline has branches checking price, inventory, risk, and shipping. A node is placed into the ready queue only when its required inputs are available. If many orders arrive simultaneously, thousands of nodes might become ready at once while workers and database connections are limited. The scheduler must distribute work so the system uses resources efficiently, keeps latency predictable, and prevents a low-load stream from being neglected indefinitely.

This lesson belongs to the **Scheduling** chapter of the **DATAFLOW_PROGRAMMING** module. We focus on three concerns: distributing ready firings/tasks to workers; sharing execution opportunities or resources according to a fairness policy; and preventing eligible work from being delayed indefinitely. The scheduler decides when and where work executes; data contracts, dependencies, errors, and backpressure must still be managed separately.

After this lesson, you should be able to distinguish ready tasks from running tasks, choose suitable scheduling algorithms, recognize starvation, design fairness per tenant/actor/key, bound queues and concurrency, and know how to observe and test scheduler behavior.

## 2. From Dependency Graph to Ready Queue

A dataflow scheduler typically participates in a node's lifecycle as follows:

```mermaid
flowchart TD
    A[Input tokens / dependencies] --> B{Dependencies satisfied?}
    B -->|No| C[WAITING]
    B -->|Yes| D[READY queue]
    D --> E{Capacity and resource available?}
    E -->|No| F[QUEUED / THROTTLED]
    E -->|Yes| G[DISPATCH to worker]
    G --> H[RUNNING]
    H --> I{Execution result}
    I -->|Success| J[Publish outputs]
    I -->|Failure| K[Failure policy / retry]
    J --> A
    K --> L[Failed / retry queue]
```

A task can pass through these states:

| State | Meaning | What Can the Scheduler Do? |
|---|---|---|
| WAITING | Still missing inputs or dependencies | Wait for an event that makes the task ready |
| READY | Data conditions satisfied, not yet picked up by a worker | Enqueue and choose execution order |
| QUEUED / THROTTLED | Waiting for capacity or quota | Throttle admission/dispatch |
| RUNNING | Worker is executing | Track execution time and resources |
| COMPLETED | Succeeded, outputs published per contract | Trigger downstream nodes |
| FAILED | Terminated with error | Apply retry, dead-letter, or fail graph |
| CANCELLED | Work cancelled upon request | Clean up resources and pending state |

**READY** does not mean the CPU is idle, and **RUNNING** does not mean results have been committed downstream. Separating states distinguishes waiting on data, waiting on the scheduler, waiting on resources, and actual execution.

### 2.1. Scheduler and Worker Pool Do Two Different Jobs

- **Scheduler** decides which task is selected next.
- **Executor/worker pool** provides threads or processes to execute dispatched tasks.
- **Admission control** decides whether to accept additional work into the system or reject/throttle it.
- **Backpressure** signals downstream acceptance capacity upstream so upstream slows down or keeps data within bounds.

A FIFO queue is not always a complete scheduler. It only dictates element retrieval order; cross-tenant fairness, concurrency limits, priorities, deadlines, and retries require additional policies.

### 2.2. Schedulers Can Operate at Multiple Levels

In a large system, several schedulers may coexist:

1. The graph scheduler selecting eligible actors/firings.
2. The runtime scheduler selecting workers or executors.
3. The operating system scheduler allocating CPU time to threads/processes.
4. The broker or cluster scheduler assigning partitions to consumers.

These levels have different goals. A graph scheduler picking the right actor will still suffer long task waits if the thread pool is saturated. A broker distributing partitions evenly can still suffer worker load imbalance if one partition holds a hot key.

## 3. Static Scheduling vs. Dynamic Scheduling

### 3.1. Static Scheduling

With models that have known rates such as **Synchronous Dataflow (SDF)**, we can compute the repetition vector and build a firing schedule before execution. A static schedule can be verified for feasibility, firing order, and buffer capacity.

For example, a periodic schedule might be built as:

```text
A, A, B, C, A, B, C
```

Advantages:

- Reduces scheduler decision overhead at runtime.
- Required buffers and firing positions can be precomputed.
- Easier to verify schedules for graphs with fixed behavior.
- Suited to embedded systems, signal processing, or pipelines with clear periodicity.

Limitations:

- Hard to adapt when load or execution times fluctuate.
- One slow task can delay dependent parts of the schedule behind it.
- Unexpected events or payload-dependent rates do not fit classic SDF assumptions.
- A schedule optimal for one worker configuration may degrade when resources change.

### 3.2. Dynamic Scheduling

In dynamic scheduling, the runtime picks the next task based on current state: whether dependencies are satisfied, queue depths, idle workers, approaching deadlines, and which tenant has received fewer resources.

Example:

```text
Ready queue at T0: [A1, B1, C1, A2, B2]
Worker 1 takes A1
Worker 2 takes B1
Worker 3 takes C1
A2 and B2 remain queued
```

The advantage is adapting to actual data and load. In exchange, the runtime must synchronize queues, handle races, bound memory, and measure policy behavior. Dynamic scheduling can also make behavior harder to reproduce when task order depends on completion timing.

### 3.3. Hybrid Scheduling

Many systems use static scheduling within a stage and dynamic scheduling at boundaries between stages. For instance, a worker runs a fixed sequence of transformations per batch, while a cluster scheduler distributes batches to workers based on current load.

| Characteristic | Static | Dynamic | Hybrid |
|---|---|---|---|
| Task selection time | Before running | At runtime | Partly upfront, partly runtime |
| Load adaptability | Low | High | Per stage |
| Runtime scheduler overhead | Low | Can be higher | Moderate |
| Buffer analysis | Computable under fixed assumptions | Usually requires runtime bounds and observation | Combined |
| Suitability | SDF, periodic pipelines | Event streams, variable workloads | Multi-tier systems |

## 4. Common Work Distribution Policies

No single algorithm is best for every task type. Choose a scheduler based on objectives: latency, throughput, deadlines, fairness, locality, or per-key ordering.

### 4.1. FIFO / FCFS

**First-In, First-Out** or **First-Come, First-Served** picks tasks in arrival order. Its advantage is simplicity, explainability, and suitability when tasks have comparable cost and equal priority. Its drawback is that a long task at the head of the queue can force shorter tasks behind it to wait a long time (*head-of-line blocking*). FIFO also fails to guarantee cross-tenant fairness if one tenant enqueues far more tasks than others.

### 4.2. Shortest Job First (SJF) and Shortest Remaining Time

SJF prioritizes tasks with shorter predicted processing times; its preemptive variant picks the task with the shortest remaining time. SJF can reduce average wait times in some models, yet requires estimating processing duration; long tasks can be repeatedly postponed when short tasks keep arriving; and not every dataflow runtime can safely preempt a running firing.

SJF can be used in batch workloads with predictable durations, paired with aging or wait-time bounds if long tasks also need progress guarantees.

### 4.3. Priority Scheduling

Each task carries a priority; the scheduler picks high-priority tasks first. Priority is useful when deadlines and criticality vary. However, if high-priority tasks arrive continuously, low-priority tasks can **starve**. A bare priority queue offers no fairness guarantee.

Define who may assign priorities, whether priority changes with deadlines or wait time, whether per-priority quotas exist, whether high-priority tasks can preempt running tasks, and whether aging gradually boosts long-waiting tasks.

### 4.4. Round Robin (RR)

Round Robin distributes opportunities in rotation. Each queue/tenant gets one turn, then control moves to the next queue that still has work.

```text
Tenant A: A1, A2, A3
Tenant B: B1, B2
Tenant C: C1

Round Robin: A1, B1, C1, A2, B2, A3
```

RR prevents a tenant with a long queue from monopolizing all dispatch slots when tasks have similar costs. However, basic RR divides **turn counts**, not exact CPU time. If one task from A takes 10 seconds while B's task takes 10 milliseconds, one turn per tenant is still unfair in resource time.

### 4.5. Weighted Round Robin and Deficit Round Robin

**Weighted Round Robin (WRR)** grants turns proportional to weights. A tenant with weight 2 can receive two turns per round while a tenant with weight 1 receives one turn.

**Deficit Round Robin (DRR)** is better suited when tasks vary in size/cost. Each queue receives a weighted quantum; a task is dispatched only when its estimated cost fits within the current deficit. Unused deficit carries over to the next round.

| Tenant | Weight | Quantum per Round | Goal |
|---|---:|---:|---|
| A | 3 | 300 units | Higher service share |
| B | 2 | 200 units | Moderate share |
| C | 1 | 100 units | Still guaranteed progress |

WRR/DRR help allocate capacity across tenants per contract, provided cost estimates are reasonable and active task counts are bounded. Weights represent target shares when sufficient backlog exists, not absolute latency guarantees.

### 4.6. Work Stealing

In **work stealing**, a worker can pull tasks from another worker's queue when its own local queue is empty. This helps DAGs with many independent tasks or recursively decomposed workloads.

Advantages:

- Reduces idle workers when initial task distribution is uneven.
- Keeps tasks close to the worker that spawned them, improving locality.
- Supports workloads with unequal branch sizes.

Limitations:

- Work stealing alone does not guarantee cross-tenant or priority fairness.
- Migrating tasks can lose cache locality and raise contention.
- A task blocked on I/O can tie up a worker for a long time if the pool is not designed for blocking.
- Tasks with affinity or per-key order cannot be freely migrated unless state is safely transferred.

Java's **ForkJoinPool** is a familiar example of a work-stealing executor for suitable tasks. It is not a full multi-tenant fairness system; do not assume using `ForkJoinPool` automatically prevents starvation.

## 5. Fairness Means Fair According to Which Criterion?

*Fairness* has no single definition. A scheduler may be fair in turn count yet unfair in CPU time; fair across tenants yet unfair among individual requests within a tenant.

| Criterion | Question | Example |
|---|---|---|
| Per-task fairness | Does every task get a chance to be dispatched? | Do not leave old tasks waiting forever |
| Per-tenant fairness | Does every tenant receive a reasonable share of capacity? | A does not consume all of B's workers |
| Per-key fairness | Does one hot key crowd out other keys? | Account A does not block account B |
| Resource fairness | How are CPU, memory, and connections shared? | One branch does not exhaust the connection pool |
| Deadline fairness | Are tasks near deadlines appropriately prioritized? | Interactive requests ahead of long batches |
| Priority fairness | Do low-priority tasks still have a chance to progress? | Aging or quotas |

### 5.1. Throughput and Fairness Can Conflict

Always picking the shortest task can boost throughput and cut average wait time, while pushing long tasks back. Giving equal turns to all tenants can make workers switch queues more often and hurt locality. Prioritizing nearest deadlines can delay batch jobs.

Do not claim a scheduler is "fair" without specifying the shared unit (tasks, bytes, CPU time, requests, tenants), measurement window, load conditions, resource and task-duration bounds, and acceptable deviation.

### 5.2. Weighted Fairness

If tenant A has weight 2 and tenant B has weight 1, the target may be for A to receive roughly twice the capacity of B while both continuously have work. This ratio is meaningful only when measured in the same resource unit, such as processed work units or CPU time. Counting task numbers can mislead if tasks differ drastically in cost.

## 6. Starvation: When Tasks Are Perpetually Delayed

**Starvation** occurs when an eligible task is repeatedly denied an opportunity to run due to scheduler policy or resource scarcity. It differs from deadlock: under starvation, the system still makes progress and other tasks continue running.

Priority queue example:

```text
t0: Low-1 enters queue
t1: High-1 arrives -> selected
t2: High-2 arrives -> selected
t3: High-3 arrives -> selected
...
Low-1 remains READY indefinitely
```

Some causes:

- Low-priority tasks are continuously bypassed by arriving high-priority tasks.
- A tenant with a huge backlog dominates a single global FIFO scheduler.
- A hot key occupies most partitions/workers.
- The scheduler continuously selects short tasks, leaving long tasks unserved.
- Workers are blocked or hold connections for long periods, depriving other tasks of resources.
- A retry queue has overly high priority, crowding out new tasks.
- One upstream branch continuously generates work for another branch while downstream lacks capacity.

### 6.1. Starvation, Deadlock, and Overload

| Phenomenon | Does the System Still Progress? | Symptoms |
|---|---|---|
| Deadlock | No involved firing makes progress | Dependent tasks wait on one another |
| Starvation | Other tasks run, one group waits excessively | READY age of one queue grows continuously |
| Overload | Demand exceeds capacity over a sustained period | Queues, latency, and rejections climb |
| Head-of-line blocking | A slow task at the head blocks later tasks | One queue has a long-running head task |
| Resource leak | Capacity drains away because resources are not released | In-flight/connections fail to drop |

An overloaded system can lead to starvation, though the two concepts are distinct. If total incoming work persistently exceeds processing capacity, no scheduler can guarantee every task finishes on time without rejecting, shedding load, or adding capacity.

## 7. Techniques to Avoid Starvation

### 7.1. Aging: Raising Priority Over Wait Time

Aging boosts a task's priority as it waits longer. An illustrative formula:

\[
priority_{effective}=priority_{base}+\alpha \times waitingTime
\]

Where \(\alpha\) is the priority growth rate. Once wait time is large enough, a low-priority task can overtake newly arrived high-priority tasks.

This formula is only a conceptual model; real systems must guard against overflow, define time units, cap priority, and account for deadlines. Aging cannot guarantee completion if workers lack capacity or a task never becomes executable.

### 7.2. Round Robin Across Queues

Instead of a single global FIFO, maintain one queue per tenant or work group. Each turn pops one task from the next non-empty queue. This stops a high-volume tenant from monopolizing dispatch slots. When task costs vary, combine with WRR/DRR or execution time caps.

### 7.3. Quotas and Admission Control

Limit in-flight tasks, connections, and submission rates per tenant. A tenant sending excessive work is throttled or rejected early rather than consuming all memory.

Quotas can be based on:

- Requests per second.
- Running task count.
- Tokens/bytes held in queues.
- CPU time or estimated cost.
- Connections to a dependency.

Quotas must coordinate with fairness: overly tight caps can leave resources idle while another tenant has backlog; overly loose caps let one tenant monopolize capacity.

### 7.4. Combining Aging, Priority, and Deadlines

A task with an imminent deadline may be prioritized, while non-deadline or distant-deadline tasks still need progress. A policy can blend base priority by job class, aging by wait time, deadline urgency, tenant weight, and quota/concurrency limits.

Do not sum arbitrary numbers and call the result fairness. Document trade-offs, bounds, and tie-breaking precedence when two policies conflict.

### 7.5. Bounding Worker Occupancy Time

Long CPU tasks can be broken into smaller steps with checkpoints/yields if the algorithm permits. I/O tasks need timeouts and async APIs so threads are not held waiting. Preemption is safe only if an actor can pause at a consistent point; a firing actively mutating state cannot be arbitrarily interrupted.

## 8. Fairness When Dataflow Requires Per-Key Ordering

A pipeline may require events sharing a key to execute sequentially while different keys run in parallel.

Example:

```text
Account A: A1 -> A2 -> A3   (preserve order)
Account B: B1 -> B2         (preserve order)
Account C: C1               (independent)
```

The scheduler can distribute queues by key while preserving invariants:

- Do not run two firings of the same key concurrently if key state is not thread-safe or business rules require ordering.
- Allow different keys to run in parallel.
- Do not let one hot key monopolize all workers.
- When a key moves between partitions/workers, transfer state and enforce fencing so the old worker stops writing.
- Use sequences/versions to detect missing or out-of-order events.

### 8.1. Hot Keys and Partition Fairness

If `accountId` is hashed into 8 partitions, one high-volume account can dominate most of one partition's work. Other partitions sit idle while the hot partition builds backlog.

Business-dependent solutions include:

- Increasing partition count if overall hash distribution is insufficient.
- Splitting a hot key into sub-keys only when results can be aggregated without breaking order/state.
- Rate-limiting load generation for that key at the source.
- Isolating hot keys onto dedicated workers.
- Separating read-heavy paths from write-ordered paths.

Do not arbitrarily split a key into sub-keys if updates depend on order. For account balances or order state machines, preserving strict order may matter more than throughput.

## 9. Backpressure and Scheduler Fairness

Backpressure throttles emission when downstream cannot accept more data. Fair scheduling decides **who receives the available capacity**. The two mechanisms complement each other.

```mermaid
flowchart LR
    P1[Producer A] --> Q1[Queue A]
    P2[Producer B] --> Q2[Queue B]
    P3[Producer C] --> Q3[Queue C]
    Q1 --> S[Fair scheduler]
    Q2 --> S
    Q3 --> S
    S --> W[Bounded worker pool]
    W --> D[Downstream demand]
    D -. Capacity / demand feedback .-> S
```

If downstream demand is 0 or the worker pool is full, the scheduler must reduce dispatch. Fairness does not mean blindly rotating dispatches when there is no capacity; it means that when capacity returns, policy does not repeatedly skip any queue.

### 9.1. Bounded Buffers Are Essential

If every queue is unbounded, even a fair scheduler can run out of memory when arrival rate exceeds processing rate. Set bounds in task counts or bytes, and specify full-queue behavior:

- Block the producer if the protocol permits.
- Return a backpressure signal.
- Reject new tasks with a clear error/quota signal.
- Persist to a durable queue.
- Drop/sample only for data allowed to be lost.

Do not silently drop transactional or audit events.

### 9.2. Fairness Among Subscribers of Different Speeds

A publisher broadcasting to multiple subscribers may have one slow subscriber. If that subscriber's private buffer fills up, the system needs a policy: slow down the shared source, cap/drop that branch, decouple via a broker, or cancel the subscription per contract. If all branches share one unbounded queue, a slow subscriber can exhaust memory for the entire pipeline.

## 10. Java 17: Per-Tenant Round-Robin Dispatcher

The following example illustrates a fair turn-based queue across tenants. Each tenant has its own FIFO; the scheduler pops one task from the next tenant and rotates that tenant to the back if it still has work.

This is an **illustrative sequential dispatcher**, not a full multithreaded executor. It clarifies task selection policy; real task execution also needs a worker pool, in-flight limits, error handling, and backpressure.

```java
import java.util.ArrayDeque;
import java.util.LinkedHashMap;
import java.util.Map;

public class FairRoundRobinDemo {
    static final class FairTaskQueue {
        private final int maxQueuedPerTenant;
        private final Map<String, ArrayDeque<String>> queues =
            new LinkedHashMap<>();
        private final ArrayDeque<String> activeTenants =
            new ArrayDeque<>();

        FairTaskQueue(int maxQueuedPerTenant) {
            if (maxQueuedPerTenant <= 0) {
                throw new IllegalArgumentException("Capacity must be positive");
            }
            this.maxQueuedPerTenant = maxQueuedPerTenant;
        }

        // Returns false when this tenant has reached its queue limit.
        synchronized boolean submit(String tenant, String taskId) {
            ArrayDeque<String> queue =
                queues.computeIfAbsent(tenant, ignored -> new ArrayDeque<>());

            if (queue.size() >= maxQueuedPerTenant) {
                return false;
            }

            boolean wasEmpty = queue.isEmpty();
            queue.addLast(taskId);

            if (wasEmpty) {
                activeTenants.addLast(tenant);
            }
            return true;
        }

        // Returns null when no task is waiting.
        synchronized String next() {
            String tenant = activeTenants.pollFirst();
            if (tenant == null) {
                return null;
            }

            ArrayDeque<String> queue = queues.get(tenant);
            String task = queue.removeFirst();

            if (!queue.isEmpty()) {
                activeTenants.addLast(tenant);
            } else {
                queues.remove(tenant);
            }

            return tenant + ":" + task;
        }

        synchronized boolean isEmpty() {
            return activeTenants.isEmpty();
        }
    }

    public static void main(String[] args) {
        FairTaskQueue scheduler = new FairTaskQueue(10);

        scheduler.submit("A", "A1");
        scheduler.submit("A", "A2");
        scheduler.submit("A", "A3");
        scheduler.submit("B", "B1");
        scheduler.submit("B", "B2");
        scheduler.submit("C", "C1");

        while (!scheduler.isEmpty()) {
            System.out.println(scheduler.next());
        }
    }
}
```

Save as **FairRoundRobinDemo.java**, compile with **javac FairRoundRobinDemo.java**, and run **java FairRoundRobinDemo** on Java 17 or later.

Output:

```text
A:A1
B:B1
C:C1
A:A2
B:B2
A:A3
```

### 10.1. Analyzing the Example's Limitations

- Each tenant can hold at most **maxQueuedPerTenant** waiting tasks. **submit** returns **false** when a tenant's queue is full so callers can apply backpressure or reject.
- A tenant with many tasks is moved to the back after each turn, preventing it from monopolizing dispatch turns.
- When a tenant's queue empties, the tenant is removed from rotation; if new tasks arrive later, it is re-added.
- All operations are **synchronized** to keep queue structures consistent in the example. This lock is simple but can become a bottleneck at high throughput.
- The scheduler divides task turns, not CPU time. A long-running task can still hold a worker long after dispatch.
- The code lacks retries, deadlines, cancellation, tenant weights, or multiple workers. Those must be added for a production runtime.

### 10.2. Extending to Weighted Scheduling

We can store a **weight** per tenant and grant multiple turns according to weight. However, repeating tenant entries in the ring creates extra entries or requires per-round quota counters. When tasks vary in cost, DRR expresses resource distribution goals better than simply repeating turn counts.

When extending, maintain one invariant: each queue with tasks must have exactly one representation in the scheduler structure (or a well-defined quota state). Avoid inserting duplicate tenant entries into the ring, which can give a queue more turns than intended.

## 11. Java and Executors: Choosing the Right Worker Pool

Java provides abstractions to execute tasks, but **ExecutorService** itself does not define multi-tenant fairness.

| API | Main Behavior | Best Fit |
|---|---|---|
| **Executors.newFixedThreadPool(n)** | Fixed pool, unbounded default queue | Simple examples; watch out for backlog |
| **ThreadPoolExecutor** | Configurable core/max threads, queue, and rejection policy | Servers needing clear resource limits |
| **ForkJoinPool** | Work stealing for suitably splittable tasks | CPU-bound fork/join |
| **CompletableFuture** | Composes async stages | Dependency task DAGs |
| **Flow** | Demand-driven publisher/subscriber protocol | Streams with backpressure |

Key principles:

- CPU-bound tasks generally need a pool sized to available cores and desired parallelism.
- I/O-bound tasks should use async APIs or pools designed specifically for blocking.
- Avoid running long blocking I/O on the common **ForkJoinPool** if it can starve workers needed by other stages.
- Choose bounded queues and suitable rejection policies; fixed thread pools have no queue bound by default.
- Separate pools by dependency or workload so one slow branch does not stall every branch.

### 11.1. CompletableFuture Does Not Guarantee Fairness Automatically

**CompletableFuture.supplyAsync** typically defaults to the common pool when no executor is passed. Creating many futures does not mean the system has in-flight limits, fair queues, or tenant quotas. For real services, pass explicitly configured executors and apply admission control before spawning excessive tasks.

**thenApply/thenCompose** can continue on the thread completing the preceding stage if the non-async variant is used, affecting which thread runs the callback. Use **thenApplyAsync** with a specific executor to switch stages to another pool, without treating adding Async as an automatic fairness solution.

## 12. Priorities, Deadlines, and Aging in Practice

An interactive system often handles diverse workloads:

| Workload | Characteristics | Suggested Policy |
|---|---|---|
| Interactive requests | Need low latency | High priority/deadline, bounded quota |
| Write transactions | Need ordering and durability | Per-key ordering, idempotency, no drops |
| Batch analytics | Can run slower | Separate pool, lower quota |
| Retries | Must avoid amplifying failures | Retry budget, backoff, concurrency cap |
| Background cleanup | Can be deferred | Low priority with aging |
| Reconciliation | Must finish periodically | Per-batch deadlines, reserved capacity |

Priorities should be assigned by a trusted system component based on request type, verified SLAs, or deadlines. If clients set arbitrary priorities, every request can claim urgency and break the policy.

### 12.1. Aging and Deadlines Can Conflict

An older task may have waited a long time while a new task has a closer deadline. The scheduler needs arbitration rules: hard deadlines, capped aging, per-priority quotas, or dedicated capacity reserved for background work.

No algorithm can simultaneously guarantee deadlines for every task and completion for every task when load exceeds capacity. Reject early or shed admission when the system cannot keep up.

### 12.2. Retry Queues Must Not Crowd Out New Queues

If retries always outrank new tasks, a failing dependency can make the retry queue grow rapidly and consume all workers. Use exponential backoff with jitter, retry budgets, circuit breakers, and separate retry quotas. When the dependency recovers, prevent a synchronized burst of retries from creating another load spike.

## 13. Observing Fairness and Starvation

Fairness cannot be evaluated from total throughput alone. Measure per queue/tenant and over time windows.

| Suggested Metric | Meaning |
|---|---|
| scheduler_ready_tasks{queue} | Number of waiting tasks |
| scheduler_oldest_ready_seconds{queue} | Age of the oldest waiting task |
| scheduler_dispatch_total{queue} | Number of dispatched tasks |
| scheduler_wait_seconds{queue} | Wait time before execution |
| scheduler_running_tasks{pool} | Number of running tasks |
| scheduler_rejected_total{queue,reason} | Tasks rejected due to quota/capacity |
| scheduler_queue_bytes{queue} | Queue size in bytes |
| scheduler_task_duration_seconds{stage} | Execution duration |
| scheduler_retry_total{stage} | Retry count |
| scheduler_deadline_missed_total{class} | Tasks missing deadlines |

Metrics must use bounded-cardinality labels. Do not attach `requestId`, `userId`, or `accountId` as general metric labels; use controlled logging/tracing to inspect specific tasks.

### 13.1. Signs of Starvation

- One queue's oldest waiting task age rises steadily while other queues keep getting dispatched.
- A low-priority group's wait time climbs despite high overall system throughput.
- A tenant with backlog receives far less than its weighted dispatch share over a sustained interval.
- One hot partition/key lags behind while other partitions sit idle.
- The retry queue is served more than new tasks while a dependency remains broken.

To distinguish starvation from overload, compare total arrival rate to service rate. If the entire system receives more work than its capacity, every group's queue may grow; if one queue is skipped while others are served, the issue likely lies in fairness or scheduling policy.

### 13.2. Measuring Fairness by Resource Share

For tenants with weights \(w_i\), a simple target during periods when all tenants have backlog is:

\[
share_i \approx \frac{w_i}{\sum_j w_j}
\]

Share should be measured in an appropriate resource unit (CPU time, processed bytes, tokens, or estimated cost), not necessarily task counts. Compare over sufficiently long windows to smooth out noise from short/long tasks and empty queues.

## 14. Testing the Scheduler

| Scenario | Setup | What to Prove |
|---|---|---|
| Single queue | Only one tenant has tasks | Tasks run in queue FIFO order |
| Multiple queues | A has many tasks, B/C few | RR prevents A from taking every turn |
| Empty then refilled queue | Tenant leaves ring then submits again | Tenant is re-added exactly once |
| Full queue | Submit past capacity | Caller receives rejection/backpressure signal |
| Long and short tasks | Varying durations | Distinguishes turn fairness from time fairness |
| Continuous priority stream | High tasks arrive steadily, Low waits | Aging/quota gives Low progress |
| Retry storm | Dependency fails, many retries | Retries do not consume the whole pool |
| Hot key | One key has large backlog | Other keys still progress if policy permits |
| Worker saturation | All workers busy | Ready queue stays bounded, does not grow indefinitely |
| Cancellation | Task cancelled while queued/running | Queue and resources are cleaned per contract |
| Shutdown | Tasks waiting and running | Clean drain or explicit rejection, no silent state loss |
| Work stealing | Skewed local queues | Idle workers help without breaking key affinity |

### 14.1. Verifying Fairness Takes More Than One Run

A single run with a handful of tasks cannot prove fairness. Test with:

- Multiple tenants with sustained backlogs.
- Tasks with varying durations/costs.
- Tenants appearing and disappearing over time.
- Full queues and throttled producers.
- A slow or failing dependency.
- Load surging past capacity and then subsiding.

Measure percentile wait times (p50/p95/p99), dispatch share, oldest-ready age, and rejections. If weighted, compare actual resource share against targets under workloads satisfying the model assumptions.

## 15. Common Design Mistakes

**A single global FIFO for all tenants.** High-volume tenants take most queue positions. Use per-group queues and turn/cost-sharing policies.

**Priority without aging or quotas.** Low-priority tasks can wait forever under continuous high-priority arrivals.

**Counting tasks instead of resources.** One task per tenant is unfair if task costs differ vastly.

**Treating work stealing as fairness.** Work stealing balances workers; it does not enforce cross-tenant quotas or priority fairness.

**Unbounded queues.** A scheduler may pick tasks fairly while the system runs out of memory before catching up.

**Absolute priority for retries.** A retry storm can block new tasks and worsen a weakened dependency.

**Holding workers on long blocking I/O.** The worker pool drains while other ready tasks cannot execute.

**Splitting keys and breaking order.** Raising parallelism by splitting a stateful key can corrupt business outcomes.

**Not measuring oldest-ready age.** High aggregate throughput can hide a starved group of tasks.

**Confusing cancellation with preemption.** Cancelling a running task may neither halt execution nor roll back side effects.

## 16. Hands-On Exercise: Build a Fair Scheduler for a Multi-Tenant Pipeline

### Requirements

A pipeline receives tasks from three tenants A, B, and C. Each tenant has its own queue; the system has two workers and a cap of 100 queued tasks per tenant. Tenant A has weight 2, B has weight 1, and C has weight 1. Tasks have `estimatedCost`, `deadline`, and `key` fields.

### Implementation Steps

1. Create a bounded queue per tenant.
2. Implement basic Round Robin and verify one task per queue per round.
3. Add weights so A gets a higher dispatch share than B/C when all three have backlog.
4. Try DRR if `estimatedCost` varies substantially.
5. Preserve order for identical keys while letting distinct keys run in parallel.
6. Add aging or quotas so low-priority tasks do not starve.
7. Add a retry budget and separate retry queue.
8. Measure wait time, oldest-ready age, dispatch share, and rejections.
9. Test overload, cancellation, and graceful shutdown.

### Acceptance Criteria

- Queues are bounded and submissions past limits are handled explicitly.
- Every tenant with sustained backlog gets dispatch opportunities per policy.
- Weights are measured in a defined resource unit.
- Same-key tasks preserve order if required by contract.
- Retries do not completely crowd out new tasks.
- Idle workers can pick up eligible work without violating affinity.
- Metrics expose starving or overloaded queues.
- Cancellation and shutdown do not silently drop task state.

## 17. Pre-Production Scheduler Checklist

1. **Readiness:** what conditions make a task READY; are dependencies and tokens satisfied?
2. **Policy:** FIFO, priority, RR, WRR/DRR, work stealing, or static schedule; why does it fit?
3. **Fairness unit:** shared by task, tenant, key, CPU time, bytes, or cost?
4. **Starvation:** do low-priority tasks and small queues have aging/quotas?
5. **Capacity:** are workers, queues, buffers, connections, and in-flight counts bounded?
6. **Backpressure:** how do producers react when downstream or the worker pool is full?
7. **Ordering:** is per-key/partition sequentiality required; how does the scheduler preserve the invariant?
8. **Blocking:** do CPU-bound and I/O-bound tasks have appropriate pools?
9. **Retry/deadline:** are retry budgets, backoff, deadlines, and priority queues clearly defined?
10. **Cancellation:** how are queued/running tasks cancelled and cleaned up?
11. **Observability:** are oldest-ready age, wait time, dispatch share, rejections, and task durations tracked?
12. **Recovery:** how are dispatched tasks recovered/made idempotent if a worker dies?

Effective work distribution is not merely keeping workers busy. The scheduler must pick the right ready tasks, share opportunities by a meaningful fairness unit, and keep queues within resource bounds. Combining suitable policies with backpressure, quotas, aging, and oldest-ready-age monitoring allows a dataflow pipeline to exploit parallelism without letting any tenant, key, or priority tier monopolize execution.
