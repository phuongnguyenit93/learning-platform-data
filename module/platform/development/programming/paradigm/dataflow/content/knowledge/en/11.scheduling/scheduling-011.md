# Handling Resource Dependencies Outside the Data Graph

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **data dependencies** from **resource dependencies** in a dataflow graph.
- Recognize finite resources such as CPU, GPU, memory, connection pools, file locks, workers, and external service quotas.
- Model capacity, per-task resource demands, and conditions under which multiple tasks can execute concurrently.
- Design resource-aware schedulers using admission control, semaphores, pools, concurrency limits, and rate limits.
- Detect deadlocks, starvation, priority inversion, and thread starvation caused by holding resources while waiting on I/O.
- Establish safe acquire/release rules in asynchronous pipelines using `CompletableFuture`.
- Distinguish single-process resource limits from limits shared across multiple replicas.
- Monitor wait times, utilization, and resource exhaustion to tune execution schedules.

In **Dataflow Programming**, graphs depict how values are produced and passed between tasks. Yet a task with all required input data may still be unable to run because **a resource it needs is currently occupied by another task**. For example, two processing branches may be data-independent while both require one GPU, draw connections from one database pool, or call an API with a tight quota.

These are **resource dependencies outside the data graph**. They do not necessarily create a value-passing edge between two tasks, yet they still constrain which tasks may run simultaneously. The scheduler must account for both data relations and resource capacities to prevent overload, long waits, and deadlocks.

## 1. Data Dependencies vs. Resource Dependencies

Consider an order processing pipeline:

```mermaid
flowchart LR
    IN["Order"] --> VALID["Validate"]
    VALID --> PRICE["Calculate price"]
    VALID --> RISK["Risk score"]
    PRICE --> JOIN["Build decision"]
    RISK --> JOIN
    JOIN --> SAVE["Persist"]
```

`Calculate price` and `Risk score` both receive output from `Validate`, and neither needs the other's result. Thus, they can run concurrently from a data standpoint. Suppose both require a single GPU to run inference, and the GPU allows only one exclusive task at a time. The scheduler must run one task and hold the other in a resource queue.

| Dependency Type | Question | Example | Resolution Mechanism |
| --- | --- | --- | --- |
| **Data dependency** | Does the task need a value produced by another task? | `Build decision` needs price and risk results | Data edges, tokens, futures, or dependency counters |
| **Resource dependency** | Does the task need a resource currently held by another task? | Two tasks need one GPU or one connection | Resource manager, semaphore, lock, pool, quota |
| **Control dependency** | Is the task allowed to run based on a prior condition or decision? | Send email only after order approval | Guards, routing, workflow state |

A data edge `A → B` means A's output is needed by B. Conversely, if A and B share an exclusive resource, that **does not mean B needs a value produced by A**. The scheduler merely ensures they do not use the conflicting resource at the same time.

### 1.1. Task Ready Yet Not Allocated Resources

A task can pass through these states:

1. **Waiting for data:** missing tokens or dependency results.
2. **Data-ready:** all mandatory inputs are available.
3. **Waiting for resource:** has sufficient data, not yet granted required resources.
4. **Runnable/queued:** both data and resources are ready or allocated per scheduler mechanics.
5. **Running:** actively executing and holding resources.
6. **Completed/failed/cancelled:** terminated, followed by releasing resources per contract.

```mermaid
stateDiagram-v2
    [*] --> WaitingData
    WaitingData --> DataReady: Dependencies completed
    DataReady --> WaitingResource: Resource unavailable
    WaitingResource --> Runnable: Resource granted
    DataReady --> Runnable: No extra resource needed
    Runnable --> Running: Worker scheduled
    Running --> Completed: Success and release
    Running --> Failed: Error and release
    Running --> Cancelled: Cancellation and cleanup
```

Do not merge `WaitingData` and `WaitingResource` into a single generic waiting state if performance diagnostics matter. Adding workers will not unblock a task missing a database connection; adding connections will not help a task that has not received its input tokens.

## 2. Resource Types and Capacities

Off-graph resources come in many forms. A scheduler must understand which resources are shareable, which require exclusivity, and which are time-window limited.

| Resource | Common Capacity Model | Example |
| --- | --- | --- |
| CPU workers | Concurrent execution slots | 8-worker pool for CPU-bound tasks |
| GPU or accelerators | Devices, streams, or VRAM bytes | One GPU runs at most one large batch |
| Database connections | Concurrent leases/connections | Pool of 20 connections |
| Files or data regions | Exclusive lock or read/write lock | Multiple readers, one writer |
| Memory | Available byte capacity | Task needs 2 GiB heap/native memory |
| External API | Concurrent requests or rate quota | Max 10 running requests or 500 requests/min |
| Specialized workers | Workers with a specific capability | Only workers with loaded models run the task |
| Licenses/business slots | Issued usage permits | Max 3 parallel processing sessions |

### 2.1. Exclusive Resources vs. Multi-Slot Resources

For an exclusive resource, only one task can hold it at a time, equivalent to capacity `1`. Examples include a file requiring sequential writes or a device that does not support concurrent access.

For a pool with `C` slots, up to `C` tasks can hold a slot simultaneously. For instance, a 20-connection pool serves at most 20 concurrent leases, though that does not guarantee the database handles 20 heavy concurrent queries efficiently.

For resources measured by capacity, tasks may demand varying amounts. If task memory budget is 8 GiB and tasks A and B require 3 GiB and 4 GiB respectively, both can run together provided total demand plus overhead stays within available capacity.

### 2.2. Capacity Model

Let:

- `C_r`: capacity of resource `r`.
- `d_{i,r}`: amount of resource `r` required by task `i` while running.
- `x_i(t)`: 1 if task `i` holds the resource at time `t`, else 0.

Capacity constraint:

\[
\sum_i d_{i,r}x_i(t) \le C_r
\]

Example: a GPU has 16 GiB free VRAM. Task A needs 6 GiB, B needs 5 GiB, C needs 7 GiB. A and B can run concurrently (11 GiB), whereas A+B+C requires 18 GiB and cannot be scheduled concurrently under this limit.

This is a simplified model. Real resources are not always divisible into uniform slots: a task may need a specific GPU, a CPU with a certain instruction set, or contiguous memory. In such cases the scheduler must check **resource type and compatibility**, not just sum quantities.

### 2.3. Concurrency Limit Differs from Rate Limit

Two limits frequently confused:

- **Concurrency limit:** caps how many requests are active simultaneously. E.g., max 10 requests awaiting response.
- **Rate limit:** caps how many requests start per time window. E.g., max 100 requests per second.

Semaphores usually fit concurrency limits. Token buckets or leaky buckets fit time-based rate limits. An API may need both: no more than 10 concurrent requests and no more than 100 requests/sec.

## 3. Why Must the Scheduler Be Resource-Aware?

If a scheduler checks only data dependencies, it can push too many ready tasks onto the same resource:

```mermaid
flowchart TD
    READY["100 data-ready tasks"] --> SCHED["Dependency-only scheduler"]
    SCHED --> GPU["GPU capacity = 2"]
    GPU --> OVER["Too many tasks contending"]
```

Consequences can include:

- Many tasks contending on one pool, causing long queues and timeouts.
- Constant OS context switching, reducing CPU throughput.
- GPU out-of-VRAM failures or forced runtime memory reclamation.
- Database overload because concurrent queries exceed capacity.
- External API rejections or throttling.
- Tasks holding locks for long periods, stalling unrelated branches.

A resource-aware scheduler decides **which tasks get admitted to execution**, not merely which ones have data.

### 3.1. Resource-Aware Readiness

A simple dispatch condition for task `i`:

\[
Ready(i) = DataReady(i) \land ResourceAvailable(i)
\]

For a task requiring multiple resources, the scheduler should verify all requirements before granting execution. For example, if a task needs one GPU slot and two database connections, granting the GPU first and then waiting for connections while holding the GPU can waste capacity or form wait cycles.

A generally useful rule is **acquire resources as close to actual use as possible and release immediately after last use**. Avoid holding connections, locks, or GPU slots while waiting on unrelated data dependencies.

### 3.2. Never Over-Allocate Capacity

The scheduler can use admission control:

1. Task finishes dependencies and becomes data-ready.
2. Scheduler inspects the task's resource demand.
3. If resources suffice, allocate slots/leases and dispatch.
4. If insufficient, hold the task in a resource queue per policy.
5. When another task releases resources, wake eligible waiting tasks.

If a task needs multiple resources simultaneously, use atomic allocation or a consistent acquisition order. Acquiring one resource and then blocking for the next can cause deadlocks.

## 4. Resource-Aware Scheduling

A scheduler can maintain separate queues per resource type:

```mermaid
flowchart TD
    DATA["Data-ready tasks"] --> CLASSIFY["Classify resource demand"]
    CLASSIFY --> CPUQ["CPU queue"]
    CLASSIFY --> IOQ["I/O queue"]
    CLASSIFY --> GPUQ["GPU queue"]
    CPUQ --> CPU["CPU worker pool"]
    IOQ --> IO["I/O executor / connection pool"]
    GPUQ --> GPU["GPU scheduler"]
    CPU --> RELEASE["Release / completion"]
    IO --> RELEASE
    GPU --> RELEASE
```

Classification keeps CPU tasks from being blocked behind slow I/O batches. Each queue can have its own limits and policies.

### 4.1. Dispatch Policies

| Policy | How It Works | When Useful | Risks |
| --- | --- | --- | --- |
| FIFO per resource | Longest-waiting task is considered first | Relatively uniform load | A task needing large resources can block smaller tasks behind it |
| Fit-first | Pick tasks fitting currently free resources | Reduces fragmentation or raises utilization | Tasks with large demands may wait a long time |
| Priority-aware | Considers priority and deadlines | Critical or SLA-bound workflows | Starvation of low-priority tasks |
| Fair sharing | Splits quotas across tenants/groups | Multi-tenant systems | Can lower instantaneous utilization |
| Backfill | Runs suitable small tasks while a large task waits, without delaying its reserved schedule | Cluster/HPC schedulers | Requires reliable resource and duration estimates |

Example: a GPU has 8 GiB free. Task A needs 10 GiB; task B needs 2 GiB. Fit-first can run B while A waits; however, if B-sized tasks keep arriving, A can starve. Combine with aging or reservations so A eventually gets resources.

### 4.2. Separating Executors by Workload Type

A practical Java pattern uses separate executors for CPU-bound and I/O-bound work:

- CPU pools have worker counts close to available processing cores, tuned via benchmarks.
- I/O pools or async APIs match connection counts and service quotas.
- Blocking tasks must not exhaust workers in pools needed to run callbacks that release resources.
- GPU tasks should go through a dedicated scheduler/queue when device memory or concurrency is limited.

Separating executors alone does not eliminate resource contention. If multiple executors call the same API, a shared cap for that API is still necessary.

## 5. Semaphores, Locks, and Resource Pools

Common mechanisms to represent finite resources in a single process:

| Mechanism | Purpose | Contract to Uphold |
| --- | --- | --- |
| `Semaphore` | Limits how many tasks hold a slot type concurrently | Every acquire must have a matching release |
| `ReentrantLock` | Protects mutable state or exclusive resources | Unlock in `finally`; never hold locks across long I/O waits |
| `ReadWriteLock` | Multiple readers or one writer | Ensure writers do not starve when policy requires |
| Connection pool | Manages reusable connections | Return connections once transactions/queries finish |
| Bounded queue | Limits waiting work | Define clear overflow/admission policy |
| Rate limiter | Limits request rate | Define burst, refill, and quota scope |

### 5.1. Semaphores as Permits

A semaphore with `C` permits represents at most `C` tasks holding rights simultaneously:

```text
Semaphore(3)

Task A acquires -> 2 permits left
Task B acquires -> 1 permit left
Task C acquires -> 0 permits left
Task D acquires -> must wait

Task B releases -> 1 permit available
Task D can be granted access
```

A semaphore does not necessarily own a physical resource. It is a coordination mechanism so tasks respect an agreed limit. If other code accesses the API without using that shared semaphore, the bound is no longer enforced.

### 5.2. Proper Acquire/Release Lifecycle

Basic synchronization pattern:

```java
semaphore.acquire();
try {
    callResource();
} finally {
    semaphore.release();
}
```

`finally` guarantees permits are returned even if the operation throws an exception. If `acquire` is interrupted before succeeding, do not release a permit the task never acquired. With multiple resources, track precisely which ones were acquired so only owned permits are released.

### 5.3. Resource Pools

Pools manage expensive objects such as database connections, buffers, or sessions. A task borrows an object, uses it briefly, and returns it to the pool.

```mermaid
flowchart LR
    TASK["Task needs DB"] --> BORROW["Borrow connection"]
    BORROW --> QUERY["Execute query / transaction"]
    QUERY --> CLOSE["Close / return to pool"]
    CLOSE --> POOL["Connection pool"]
```

In many Java libraries, `Connection.close()` on a pooled connection returns it to the pool instead of closing the underlying socket. Still, obey pool and driver contracts: do not hold a connection while waiting on unrelated tasks, and do not share one connection across concurrent tasks unless the driver/transaction allows it.

## 6. Deadlocks from Resource Dependencies

Deadlock occurs when tasks wait on each other in a cycle and none can proceed to release held resources.

Example:

- Task A holds a DB connection, then waits for lock L.
- Task B holds lock L, then waits for a DB connection.

```mermaid
flowchart LR
    A["Task A holds DB connection"] -->|"waits for lock L"| L["Lock L held by B"]
    B["Task B holds lock L"] -->|"waits for DB connection"| DB["DB connection held by A"]
```

A cannot get L until B releases it; B cannot get a connection until A releases it. If both keep holding what they have, the system deadlocks.

### 6.1. The Four Coffman Conditions

Deadlock can form when all four conditions hold simultaneously:

1. **Mutual exclusion:** at least one resource cannot be shared concurrently by multiple tasks.
2. **Hold and wait:** a task holding resources waits for additional resources.
3. **No preemption:** resources cannot be forcibly taken away from a holding task under current mechanics.
4. **Circular wait:** there is a cycle where task A waits for B's resource, B waits for C's, and eventually back to A.

Breaking at least one condition prevents that form of deadlock. In applications, common strategies are **consistent acquire ordering**, minimizing hold-and-wait, and timeouts/try-locks with recovery handling.

### 6.2. Prevention Measures

- **Global lock ordering:** always acquire resources in a fixed order, e.g., DB connection before lock L everywhere in the system.
- **Acquire all-or-nothing:** have the scheduler grant the entire required resource set atomically; if insufficient, wait without holding any part.
- **Short resource hold times:** avoid holding locks/connections while awaiting futures, user input, or external services.
- **Timeouts and try-acquire:** if acquisition times out, abort/rollback and retry with appropriate backoff.
- **Split phases:** read data, release connection, compute, then open a brief transaction to persist results.
- **Narrow lock scope:** lock per key or partition where business logic permits, instead of one global lock.

Timeouts break infinite waits, yet do not make operations safe automatically. If a task already performed a side effect before timing out, rollback, compensation, or idempotency is required.

## 7. Starvation, Priority Inversion, and Thread Starvation

### 7.1. Resource Starvation

Starvation occurs when a task is repeatedly denied resources because other tasks are prioritized or continuously claim slots. For example, a 4-slot pool sees short tasks arriving nonstop and being admitted ahead of a long task needing a slot for an extended run.

Mitigations include:

- FIFO or aging in waiting queues.
- Per-tenant or per-workflow quotas/fairness.
- Reservations for long-waiting tasks.
- Bounding in-flight tasks per tenant.
- Choosing suitable batch sizes and lease durations so tasks do not monopolize resources too long.

### 7.2. Priority Inversion

Priority inversion happens when a high-priority task waits for a lock held by a low-priority task, while medium-priority tasks continuously preempt the CPU so the low-priority task cannot run and release the lock.

Some real-time systems employ **priority inheritance**: temporarily boosting the lock holder's priority toward the waiter's level so it can finish and release the lock. This depends on scheduler/lock implementation; not all runtimes support it.

### 7.3. Thread Starvation Due to Blocking

A common future bug:

1. All executor threads run tasks blocked in `Semaphore.acquire()`.
2. The task holding the permit needs a callback scheduled on that very same executor to finish and release the permit.
3. No free thread remains to run the callback.
4. Tasks waiting on permits stall even though resources could be freed if callbacks ran.

This is **thread starvation/deadlock caused by executor misuse**, not necessarily an external resource deadlock. Avoid blocking all workers by separating executors, bounding submitted tasks, using truly async APIs, or managing permits non-blockingly.

## 8. Java: Limiting Concurrent Requests Sharing a Resource

The following example simulates multiple tasks calling an external service. `Semaphore(4)` allows at most four requests inside the service-call region simultaneously. Tasks run on a separate I/O executor; permits are released in `finally`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

public class ResourceAwareDataflow {
    static <T> T withPermit(Semaphore permits, Callable<T> action) {
        boolean acquired = false;
        try {
            permits.acquire();
            acquired = true;
            return action.call();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new CompletionException(e);
        } catch (Exception e) {
            throw new CompletionException(e);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }

    static String callPartner(String requestId) throws Exception {
        // Simulates I/O; in a real application, call an HTTP client.
        Thread.sleep(100);
        return "response-for-" + requestId;
    }

    public static void main(String[] args) {
        Semaphore partnerSlots = new Semaphore(4, true);
        ExecutorService ioPool = Executors.newFixedThreadPool(8);
        List<CompletableFuture<String>> tasks = new ArrayList<>();

        try {
            for (int i = 1; i <= 20; i++) {
                String requestId = "R-" + i;
                CompletableFuture<String> task = CompletableFuture.supplyAsync(
                    () -> withPermit(partnerSlots,
                        () -> callPartner(requestId)), ioPool);
                tasks.add(task);
            }

            CompletableFuture.allOf(
                tasks.toArray(CompletableFuture[]::new)
            ).join();

            tasks.forEach(task -> System.out.println(task.join()));
        } finally {
            ioPool.shutdown();
        }
    }
}
```

Save as `ResourceAwareDataflow.java` and run with JDK 17 or later:

```bash
javac ResourceAwareDataflow.java
java ResourceAwareDataflow
```

Key takeaways:

1. There are 20 tasks, yet at most 4 tasks hold permits inside the service call region at once.
2. `Semaphore(4, true)` requests fairness for waiting threads; fairness carries overhead and does not guarantee request completion order.
3. `finally` returns permits even when operations throw.
4. `InterruptedException` restores the interrupt flag; the task completes abnormally.
5. An 8-thread pool exceeds 4 permits so some threads can wait. In real systems, do not enqueue unbounded waiting tasks; use bounded executors/admission control.

**Important limitation:** this semaphore limits only tasks inside **one JVM sharing that exact semaphore instance**. Across 5 replicas, each with semaphore 4, total concurrent requests can still reach 20. Enforcing a system-wide quota requires shared coordination or dividing quotas across replicas.

## 9. Rate Limiters and Time-Window Quotas

A semaphore bounds concurrent requests, not the exact number of requests started per second. If an API allows 100 requests/sec and each request finishes very quickly, a 10-permit semaphore can still exceed the per-second quota.

### 9.1. Token Bucket

A token bucket has:

- Maximum capacity `B` tokens.
- Refill rate `r` tokens/sec.
- Each request consumes one or more tokens.
- If the bucket lacks tokens, the request waits or is rejected.

```mermaid
flowchart LR
    REFILL["Refill r tokens/s"] --> BUCKET["Token bucket capacity B"]
    REQUEST["New request"] --> CHECK{"Tokens available?"}
    BUCKET --> CHECK
    CHECK -->|"Yes"| SEND["Allow request"]
    CHECK -->|"No"| WAIT["Wait / reject"]
    SEND --> CONSUME["Consume token"]
    CONSUME --> BUCKET
```

A token bucket permits bursts up to accumulated tokens while capping the long-term average rate. It differs from a semaphore in that tokens represent **permission to start a request under a time quota**, not a slot held for the request's entire duration.

### 9.2. Combining Concurrency and Rate Limits

An API may simultaneously require:

- Max 8 active requests.
- Max 100 requests per second.
- 2-second timeout per request.

A sensible sequence checks rate permission before starting the request, acquires the concurrency permit right before the resource-using section, and releases it when the request finishes. Acquiring a concurrency permit and then waiting long for rate permission wastes a slot doing no useful work.

Exact order also depends on the API client and scheduler. Avoid acquiring two quota types in opposite orders on different branches, as that can create hold-and-wait.

## 10. Shared Resources Across Multiple Processes

An in-JVM Java `Semaphore` coordinates only threads sharing that instance. Across multiple containers or replicas, each process has its own counter, which does not enforce a global quota.

Ways to implement distributed limits:

- **Centralized rate limiter:** a service granting permissions or tokens from a shared quota.
- **Distributed semaphore/lease:** a shared coordination store tracking active leases.
- **Quota partitioning:** slicing the total budget into smaller per-replica quotas; requires adjustment when scaling in/out.
- **Broker/queue concurrency:** letting only a configured number of cluster consumers/workers pull work concurrently.
- **Database/advisory locks:** using locks or transactions to coordinate shared resources when load and semantics fit.

### 10.1. Leases, Timeouts, and Fencing Tokens

A distributed lease can expire if a client crashes without releasing. Upon expiration, another worker may be granted ownership. Yet the old worker might still be alive after a long pause or network partition recovery. If it resumes writing, two workers could act as if they both own the resource.

A **fencing token** attaches a monotonically increasing generation number to each lease. The resource/sink rejects operations carrying a token older than the highest accepted token, blocking stale owners from overwriting after a new lease is issued. Fencing only works if the target resource checks the token; a TTL on a distributed lock alone does not guarantee safety.

### 10.2. Do Not Use Distributed Locks for Everything

Distributed locks add network round-trips, failure modes, lease expiry, and recovery complexity. When data can be partitioned by key, a single-writer-per-partition model or ordered queue is often simpler. Use distributed locks only when mutual exclusion on a shared resource is truly necessary and disconnect behavior is well defined.

## 11. Optimizing Schedules When Multiple Tasks Contend for Resources

When tasks have differing resource needs, the scheduler may solve a **resource-constrained scheduling** problem: choosing a subset of concurrent tasks that stays within capacity while meeting latency/throughput/fairness goals.

### 11.1. Task Selection Example

A GPU has 12 GiB free VRAM. Ready tasks:

| Task | VRAM Needed | Estimated Duration | Priority |
| --- | ---: | ---: | --- |
| A | 8 GiB | 40 ms | High |
| B | 4 GiB | 20 ms | Medium |
| C | 6 GiB | 30 ms | High |
| D | 2 GiB | 10 ms | Low |

Some feasible combinations:

- A+B uses exact 12 GiB and can run concurrently.
- C+D uses 8 GiB and can run concurrently.
- A+C requires 14 GiB, exceeding capacity.
- A+D uses 10 GiB, leaving 2 GiB unused, yet fits if B is not yet ready.

If the scheduler blindly picks highest priority, A and C compete and cannot run together. If it picks fit-first, B+D may run ahead while A risks long waits. Blend priority, aging, reservations, and utilization goals.

### 11.2. Head-of-Line Blocking from Large Resource Requests

The head task in a queue needs 12 GiB VRAM while only 8 GiB is currently free. Smaller tasks behind it need only 2 GiB. Strict FIFO leaves available capacity idle while the large task waits. Backfilling lets small tasks run first, provided it does not break reservations or deadlines for the large task.

### 11.3. Release Resources as Early as Possible

If a task has multiple phases:

```text
Acquire DB connection -> read rows -> release connection
                         |
                         v
                       CPU transform
                         |
                         v
Acquire DB connection -> write result -> release connection
```

Separating connection hold time from CPU transform time lets the pool serve more tasks. However, if consistent transaction isolation across all phases is required, transactions cannot simply be split mid-way; align transaction boundaries with business semantics.

## 12. Resource Observability and Testing

A resource-aware scheduler should measure **data wait time**, **resource wait time**, and **execution time**.

| Metric | Question |
| --- | --- |
| `resource_capacity{resource}` | What is the configured total capacity? |
| `resource_in_use{resource}` | How many slots/bytes are currently in use? |
| `resource_waiters{resource}` | How many tasks are waiting? |
| `resource_wait_seconds{resource}` | How long do tasks wait for the resource? |
| `resource_hold_seconds{resource}` | How long do tasks hold the resource? |
| `resource_acquire_timeout_total` | How many acquire timeouts occurred? |
| `resource_pool_exhausted_total` | How many times was the pool exhausted? |
| `task_ready_queue_depth` | How many data-ready tasks have not started? |
| `task_blocked_by_dependency` | How many tasks still lack data? |
| `task_blocked_by_resource` | How many tasks are waiting only on resources? |
| `resource_deadlock_suspected` | Are there wait cycles or abnormal wait times? |

These are illustrative metric names. Avoid attaching unique `requestId` or `taskId` values as high-cardinality labels; put specific IDs in logs/traces. For shared resources, build dashboards per pool, task type, tenant, and worker.

### 12.1. Scenarios to Test

1. **Capacity boundary:** concurrent tasks never exceed declared capacity.
2. **Release on failure:** tasks throwing exceptions still return permits/connections/locks.
3. **Cancellation:** tasks cancelled while waiting or holding resources do not leak permits.
4. **Timeout:** acquire timeouts transition to proper error/retry states without releasing unacquired resources.
5. **Deadlock scenario:** test varying acquire orders and verify lock ordering prevents cycles.
6. **Slow consumer:** queues and resource waiters stay bounded.
7. **Fairness:** long-waiting tasks/tenants do not starve indefinitely.
8. **Multi-replica:** total limits hold across multiple processes when quotas are global.
9. **Resource recovery:** dead workers, expired leases, or pool reconnects do not permit dual writers.

## 13. Process for Designing Resource Dependencies

1. **List resources:** CPU, memory, GPU, connections, files, API quotas, licenses, and specialized workers.
2. **Define capacities:** slots, bytes, concurrent requests, rates/time, or device types.
3. **Attach task demands:** how much each task needs and in which phase.
4. **Separate data readiness from resource readiness:** know whether a task awaits tokens or resources.
5. **Choose management mechanisms:** semaphores, locks, pools, rate limiters, queues, or central schedulers.
6. **Set acquisition boundaries:** acquire right before use and release immediately after last use.
7. **Prevent deadlocks:** fixed acquire order, avoid hold-and-wait, timeouts, and cleanup.
8. **Set fairness/admission policies:** FIFO, priority, aging, tenant quotas, and bounded queues.
9. **Check scope:** whether limits apply per thread, JVM, host, or cluster-wide.
10. **Measure real load:** wait time, hold time, utilization, throughput, timeouts, and pool exhaustion.

## 14. Practice Exercises

### Exercise 1: Classify Dependencies

In a DAG, tasks `A` and `B` have no data dependency on each other. Both need the same exclusive GPU for inference.

1. Is there a data edge between A and B?
2. Why can the scheduler still not run A and B simultaneously?
3. Which mechanism should represent this constraint?

### Exercise 2: Compute Capacity

A worker host has 12 GiB memory for batch tasks. Ready tasks:

| Task | Memory Demand |
| --- | ---: |
| A | 5 GiB |
| B | 4 GiB |
| C | 6 GiB |
| D | 2 GiB |

1. Which pairs can run concurrently considering memory alone?
2. Why cannot A, C, and D run simultaneously?
3. If C has waited a long time, what policy can prevent starvation when A/B/D arrive steadily?

### Exercise 3: Deadlock

Task A acquires a DB connection then waits for lock L. Task B acquires lock L then waits for a DB connection.

1. Which Coffman conditions are present?
2. Propose two ways to break the wait cycle.
3. Why can merely adding a timeout without handling side effects still cause business errors?

### Exercise 4: Semaphore and Rate Limit

An API allows at most 5 concurrent requests and 60 requests per second.

1. How many permits should the semaphore have to bound concurrency?
2. Does the semaphore enforce the 60 requests/sec limit?
3. What additional mechanism is needed and why?

### Exercise 5: Multiple Replicas

An application runs 4 replicas. Each replica has `Semaphore(3)` protecting a partner API.

1. What is the maximum total concurrent requests allowed by the local semaphores?
2. If the API allows only 8 concurrent requests system-wide, does the current configuration guarantee that limit?
3. Name two ways to design a global limit.

### Reference Answers

- **Exercise 1:** There is no data edge because A needs no output from B and vice versa. However, the GPU has capacity 1, so only one task can hold the device at a time. Use a GPU scheduler, a single-permit semaphore, or a queued resource manager.
- **Exercise 2:** Every pair fits because the largest pair A+C needs `5+6=11 GiB`. Among triples, A+B+D needs `11 GiB` and B+C+D needs `12 GiB`, both fitting capacity; A+C+D needs `13 GiB` and A+B+C needs `15 GiB`, so they cannot run concurrently. If C waits long, use aging/reservations so continuous small tasks do not starve C.
- **Exercise 3:** Mutual exclusion, hold-and-wait, no preemption, and circular wait all hold. Standardize acquire order (DB before L in every task), or use all-or-nothing acquisition / split transactions so DB is not held while waiting for L. Timeouts can trigger retries after a side effect already ran; rollback, compensation, or idempotency is needed.
- **Exercise 4:** Use a 5-permit semaphore for max 5 concurrent requests. Semaphores do not limit request start rate per second. Add a token bucket/rate limiter refilling at 60 tokens/sec with burst capacity per the API contract.
- **Exercise 5:** Up to 12 concurrent requests total if all four replicas enforce local limits independently. That does not guarantee a global quota of 8. Use a shared distributed semaphore/rate limiter, or partition the quota at max 2 requests per replica (adjusting as replica count changes and accepting rigid allocation).

## Summary

Data dependencies decide **when a task has sufficient values to run**; resource dependencies decide **whether a task can use CPU, GPU, connections, locks, or quotas**. Schedulers must evaluate both to avoid dispatching past capacity. Semaphores, locks, pools, and rate limiters serve distinct limit types; they are safe only when acquire/release follow proper lifecycles and are applied consistently across the protected scope. Deadlocks, starvation, priority inversion, and thread starvation commonly arise when tasks hold resources too long or acquire multiple resources in inconsistent orders. In distributed systems, local limits do not replace global quotas. Good resource-aware scheduling measures resource wait/hold times, enforces clear bounds, and coordinates with backpressure, fairness, and error recovery policies.
