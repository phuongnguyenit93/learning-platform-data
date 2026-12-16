# Unbounded Executor Queue Growth

An executor queue holds accepted tasks that do not yet have a worker thread to execute them. In a Java application, an unbounded queue can make the system appear to accept requests normally even after processing capacity has been exceeded. Tasks continue accumulating, wait times climb, the heap is retained by task objects, and eventually the JVM can experience memory pressure, prolonged garbage collection, or `OutOfMemoryError`. Under those conditions, a slow dependency or a brief load spike can escalate into a prolonged outage.

This lesson belongs to the **JVM and Java Applications** chapter in the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The module focuses on reliability testing via SLI/SLOs, long-running tests, fault injection, failover, and post-incident recoverability; learners must build scenarios measuring dependency failures, overload, data consistency, and recovery evidence verification against RTO/RPO. This topic helps identify the risks of unbounded executor queues, design admission and backpressure mechanisms, and test stability when load exceeds processing capacity.

After this lesson, learners will be able to:

- Explain why unbounded executor queues mask overload and increase heap pressure.
- Understand how `ThreadPoolExecutor` combines `corePoolSize`, `maximumPoolSize`, and the work queue.
- Choose bounded queues, rejection policies, and appropriate backpressure mechanisms.
- Estimate queue capacity from throughput, wait time, and per-task memory.
- Design fault injection and soak tests to detect sustained queue growth.
- Measure SLI/SLOs, verify task handling after restart or failover, and evaluate RTO/RPO.

## 1. How an Executor Queue Works

An executor accepts tasks from callers and dispatches them to worker threads. When a worker becomes available, it takes a task from the queue and executes it. The queue therefore decouples the moment work is accepted from the moment it is actually processed.

With `ThreadPoolExecutor`, the standard decision flow works as follows:

1. If running workers are fewer than `corePoolSize`, the executor can spawn a new worker to run the task.
2. Once `corePoolSize` is reached, the executor prefers placing the task into the work queue.
3. Only if the queue cannot accept more tasks does the executor attempt to spawn workers up to `maximumPoolSize`.
4. If the task can neither be queued nor trigger a new worker, the executor invokes the rejection handler.

The key point is that the queue directly governs whether the pool grows its worker count. With an unbounded queue, enqueuing almost always succeeds while memory suffices. Consequently, `maximumPoolSize` typically does not grow workers beyond `corePoolSize` in that setup: the executor keeps queueing tasks rather than spawning more workers.

For example, `Executors.newFixedThreadPool` typically uses a fixed number of workers paired with an unbounded `LinkedBlockingQueue`. When task arrival rate exceeds processing rate, queued tasks can grow continuously even though the thread count remains steady.

### Unbounded Queues vs. Bounded Queues

| Queue Type | Behavior | Risks or Benefits |
| --- | --- | --- |
| `LinkedBlockingQueue` without capacity | Very large theoretical capacity; practical bound is mainly memory | Easily accumulates tasks and creates heap pressure |
| `LinkedBlockingQueue` with capacity | Accepts only up to configured elements | When full, executor can grow workers to `maximumPoolSize` then reject |
| `ArrayBlockingQueue` | Array-backed queue with fixed capacity | Explicit capacity, predictable queue memory footprint |
| `SynchronousQueue` | Stores no waiting tasks; requires direct handoff to a worker | Pushes pressure onto worker creation or rejection; not an automatic fix for every workload |

An unbounded queue does not mean a queue can hold infinite items in practice. It simply means the application failed to place a useful admission bound; the ultimate bound becomes the heap, native memory, or process limits.

## 2. Why Unbounded Queue Growth Causes Incidents

When the task arrival rate exceeds the completion rate for long enough, backlogs grow. Without a bound, the executor keeps accepting tasks and holding their associated objects in the heap.

Tasks often retain references to:

- Input requests or payloads.
- User context, metadata, trace, and logging context.
- Result objects or callbacks.
- Buffers, collections, or decoded data.
- Service objects and application data captured in lambdas or anonymous classes.

Because the queue holds references to tasks, the garbage collector cannot reclaim objects still referenced by queued tasks. A task with a large payload can occupy far more memory than the task object's own shallow size visible in a profiler.

### Common Degradation Cascade

1. A slow dependency increases per-task processing time.
2. Workers complete fewer tasks per second.
3. Callers keep submitting tasks at the same rate.
4. The queue grows and pins more objects in the heap.
5. High heap occupancy causes GC to run frequently or pause longer.
6. Workers and request threads lose more time, further lowering throughput.
7. Latency and timeouts rise; client retries increase arrival rate further.
8. The JVM exhausts heap or the service stops responding.

This is an amplifying feedback loop: a slow dependency builds a backlog; the backlog worsens GC and latency; timeouts and retries pile even more load onto the system.

### Operational and User Consequences

- Requests are accepted yet complete far past business deadlines.
- Tasks become stale by the time they run, such as outdated UI state updates or late notifications.
- Heap grows steadily, GC pauses lengthen, and `OutOfMemoryError` risk climbs.
- The thread pool looks busy externally because all workers are active, while most requests are sitting in wait.
- On restart, tasks held only in memory can be lost.
- Once the dependency recovers, the huge backlog floods downstream, triggering a second overload wave.

Therefore, submission success rate is an insufficient measure of executor health. Measure wait times, queue depth, rejection rates, and business completion outcomes.

## 3. Quantifying Arrival Rate, Processing Capacity, and Queue Capacity

A queue is useful only for absorbing bounded bursts. If average arrival rate exceeds processing capacity over a sustained period, any finite queue will eventually fill; an unbounded queue only delays when the system exposes overload.

Let:

- `λ` be the task arrival rate, in tasks/second.
- `μ` be the overall processing rate, in tasks/second.
- `Q` be the number of tasks waiting in the queue.
- `C` be the number of workers able to execute concurrently.
- `S` be the average processing duration of one task.

A simple capacity estimate is:

    μ ≈ C / S

If `λ` exceeds `μ`, the backlog grows roughly at the rate `λ - μ` during steady load. Approximate time to fill a queue of capacity `Q` is:

    fill_time ≈ Q / (λ - μ)

This is a simple planning model; real loads exhibit bursts, variable task durations, and fluctuating dependency capacity.

### Capacity Sizing Example

Suppose an executor has 20 workers. Each task takes an average of 200 ms of CPU/worker time and is not constrained by another dependency. Approximate theoretical throughput is:

    μ ≈ 20 / 0.2 = 100 tasks/second

If the system receives 130 tasks/second during that period, the backlog grows by roughly 30 tasks/second. A queue of capacity 600 tasks can fill in roughly:

    fill_time ≈ 600 / (130 - 100) = 20 seconds

This shows a 600-task queue absorbs only a brief burst. It does not solve sustained load exceeding capacity.

### Sizing Queue by Wait-Time Budget

Queue capacity should align with the maximum wait time the business tolerates. If the executor processes `μ` tasks/second in total and `Q` tasks are waiting, a rough estimate of the last queued task's wait time is:

    queue_wait ≈ Q / μ

Thus, given a wait budget of `W` seconds, a starting estimate is:

    Q <= μ * W

Then validate under realistic load and latency distributions. Long-running or heterogeneous tasks make this simple estimate less accurate.

### Sizing Queue by Memory Budget

If one task retains an average of `M` bytes of live data, a queue of capacity `Q` can pin approximately:

    queued_memory ≈ Q * M

In practice, `M` must be measured via heap dumps or profiling with representative payloads, including referenced object graphs. Use high percentiles like p95/p99 to account for large tasks, plus heap reserved for in-flight requests, caches, frameworks, and GC overhead.

Queue capacity must satisfy both bounds simultaneously:

- Wait time does not breach the business budget.
- Memory retained by queued tasks does not consume all available heap.

If both bounds yield a very small capacity, increase processing capacity, shrink task size, throttle submission rate, or offload work to a controlled durable queue.

## 4. Configuring a Bounded ThreadPoolExecutor

A baseline configuration should explicitly define `corePoolSize`, `maximumPoolSize`, queue capacity, thread factory, and rejection handler. Choose values from load measurements rather than copying numbers verbatim from examples.

Java example:

    int core = 8;
    int max = 16;
    int queueCapacity = 200;

    BlockingQueue<Runnable> queue =
        new ArrayBlockingQueue<>(queueCapacity);

    ThreadPoolExecutor executor = new ThreadPoolExecutor(
        core,
        max,
        30,
        TimeUnit.SECONDS,
        queue,
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy()
    );

With a bounded queue, when the queue fills, the executor can create workers up to `maximumPoolSize`. Once both workers and queue reach their limits, the rejection handler is invoked.

Parameters to consider:

- **`corePoolSize`:** baseline worker count. Too low hurts throughput; too high increases threads, stack memory, and context switching.
- **`maximumPoolSize`:** max workers when the queue is full. Setting it too high can overload CPU, database connections, or dependencies.
- **queue capacity:** number of waiting tasks permitted. Must fit deadlines and memory.
- **`keepAliveTime`:** duration extra workers above core may sit idle before reclamation, if configuration allows.
- **`allowCoreThreadTimeOut`:** whether core workers can also time out when idle.
- **`ThreadFactory`:** sets thread names, uncaught error handlers, and attributes needed for observability.
- **`RejectedExecutionHandler`:** defines how the application reacts when capacity to accept tasks is exhausted.

### Choosing a Rejection Policy

| Policy | Behavior | When to Consider | Risks to Test |
| --- | --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | When callers can handle explicit rejection cleanly | If not caught and mapped properly, requests become unhelpful 500 errors |
| `CallerRunsPolicy` | Submitting thread runs the task itself unless executor is shut down | When synchronous backpressure is desired and caller can bear execution | Can block event loops, request threads, or critical threads |
| `DiscardPolicy` | Drops the newly rejected task | Only for tasks that are business-droppable with separate tracking/logging | Silent loss of work |
| `DiscardOldestPolicy` | Drops head of queue and retries submitting new task | Only when old tasks can be superseded with clear semantics | Dropping critical tasks or breaking execution order |

No single rejection policy suits every workload. For critical transactions, silently dropping tasks is rarely acceptable. `CallerRunsPolicy` provides backpressure, yet if the caller is a web server event loop or time-sensitive callback thread, it can stall the entire pipeline. Check the submitting thread type before choosing.

A common approach is `AbortPolicy` paired with application-layer rejection handling: return a meaningful overload error, route requests into another durable queue if the contract permits, or tell callers to retry after an appropriate delay. Never retry indefinitely upon receiving a rejection.

## 5. Backpressure and Admission Control

Backpressure slows down or rejects new work when the system lacks capacity to process it. Admission control decides which tasks are permitted into the executor. Together they keep backlogs bounded and surface overload signals early to callers.

Common implementation techniques:

- Limit concurrent requests before submitting tasks.
- Use semaphores to bound both running and waiting work.
- Bound queues per dependency or business operation class.
- Return `429` or `503` with appropriate retry hints when the service is overloaded.
- Use token buckets or rate limiters to cap arrival rates.
- Isolate critical workloads using dedicated executors or queues so one task class cannot starve all capacity.
- Enforce deadlines and drop expired tasks before execution if business rules permit.

### Failing Fast Is Better Than Waiting Indefinitely

If a task must finish within two seconds yet the queue implies a ten-second wait, admitting it into the queue makes a promise the system cannot keep. Rejecting early lets callers react within their deadlines, reduces pinned memory, and prevents expired tasks from consuming resources.

However, early rejection must still align with contracts. For operations with side effects, callers need to know whether the request was accepted. If a submission was durably recorded before the executor rejected processing, maintain an operation status and retry/reconciliation workflow. Never return an ambiguous error that prompts clients to submit a duplicate operation.

### Workload Isolation

Do not let email-sending tasks, background reports, and critical transaction processing share one queue if their runtimes and priorities differ. A long-running workload can occupy workers and stall short tasks. Separating executors limits blast radius, though total threads, connections, and queues across the entire JVM must still be budgeted together.

## 6. Expired Tasks, Cancellation, and Business Correctness

A task that waits too long may no longer be useful when dequeued. For instance, a UI state refresh task can be superseded by a newer one; a payment command or ledger update cannot simply be discarded.

Tasks should carry explicit deadlines or expiry timestamps where business logic allows. Before execution, workers can check whether the task is still valid. Discarding expired tasks requires:

- Recording the reason and count of dropped tasks.
- Distinguishing droppable tasks from those needing compensation or state transitions.
- Never dropping an operation whose receipt was acknowledged without updating operation state.
- Ensuring cancellation does not race with a worker starting execution.
- Using idempotency so retries are safe when callers do not know whether execution started.

An executor's in-memory queue is not durable storage. If the JVM crashes or the container is killed, unstarted and in-flight tasks can be lost. If work must survive restarts, persist the work intent to a database/outbox or durable message broker before acknowledging receipt. The executor then acts purely as an execution layer, while the source of truth remains the durable record.

## 7. JVM, Garbage Collection, and Observability

Unbounded queue growth typically manifests across multiple signals at once:

- Heap used and old generation climb over time.
- Allocation rate and retained objects increase.
- GC frequency, GC pauses, or concurrent cycles increase.
- Queued task count climbs while completed task rate does not keep pace.
- Task wait time climbs; p95/p99 request latency degrades.
- Active workers stay near max or all core threads remain continuously busy.
- CPU may be high due to GC or low if workers are blocked waiting on dependencies.
- Request timeouts and retries increase.

Do not rely solely on heap occupancy. A queue can grow while plenty of heap remains; that is an early warning to act before the JVM hits limits. Conversely, heap growth can stem from caches or other memory leaks, so combine queue metrics with heap profiling.

### Executor Metrics to Collect

| Metric | Meaning | Usage |
| --- | --- | --- |
| Queue size | Number of waiting tasks | Detect growing backlogs |
| Queue remaining capacity | Remaining queue slots | Alert near saturation |
| Queue wait time | Time from submit until worker starts | Measure actual wait experience |
| Active thread count | Number of executing workers | Assess pool utilization |
| Pool size / largest pool size | Current and peak worker count | Verify scaling behavior |
| Completed task count | Total completed tasks | Measure throughput |
| Rejected task count | Number of rejected tasks | Measure overload and admission |
| Task execution time | Execution duration | Spot slow dependencies or workloads |
| Heap used / GC pause | Memory and GC pressure | Correlate backlog with JVM degradation |

Record queue wait time using a monotonic clock to avoid distortion from wall-clock adjustments. For metrics, avoid task IDs or user IDs as labels to prevent high cardinality. Put granular identifiers in logs or traces.

### Useful Alerts

- Queue size grows steadily across multiple measurement windows.
- Queue remaining capacity drops below a threshold.
- Queue wait p95/p99 exceeds the business budget.
- Rejection rate climbs or completion rate stays below arrival rate persistently.
- Heap occupancy and GC pauses climb alongside queue depth.
- Active workers remain maxed while backlog continues growing.
- Expired or dropped task counts climb.

Alerts should evaluate trends and duration rather than a single instantaneous sample. A brief burst may raise the queue temporarily and drain afterward; sustained upward growth signals capacity cannot keep up with load.

## 8. Designing Fault Injection and Soak Tests

Testing must prove queues do not grow unboundedly when dependencies slow down, load exceeds capacity, or workers are disrupted. Before running, define baseline load, resource limits, test data, stop conditions, and recovery steps.

### Test Workflow

1. Record baselines: arrival rate, completion rate, queue depth, queue wait, active threads, heap, GC, CPU, and dependency latency.
2. Generate representative workloads with short tasks, long tasks, and realistic payload sizes.
3. Step up load incrementally to find the inflection point where queues start growing.
4. Inject latency or errors into dependencies used by the tasks.
5. Verify the queue is bounded, rejection/backpressure activates, and requests do not wait past deadlines.
6. Restore the dependency, monitor backlog drain rate and traffic hitting the dependency.
7. Restart a worker or instance in the test environment to verify in-memory and durable tasks are handled correctly.
8. Run a soak test across multiple load cycles to uncover slow backlog accumulation, heap growth, and GC degradation.
9. Reconcile counts of accepted, completed, rejected, expired, replayed, and still-pending tasks.
10. Store evidence and evaluate against SLI/SLOs and RTO/RPO.

### Fault Injection Matrix

| Scenario | Possible Induced Effect | What to Verify |
| --- | --- | --- |
| Arrival rate higher than throughput | Queue climbs steadily | Queue stops at capacity; admission/rejection signals fire |
| Slow dependency | Tasks hold workers longer | Bulkheads and timeouts bound resources; queue does not grow unboundedly |
| Dependency refuses connections | Tasks retry or fail | Retries are bounded; no retry storm |
| Short burst | Queue rises temporarily | Queue absorbs burst and drains back to baseline afterward |
| Sustained burst | Capacity exceeded for minutes | System rejects or throttles before heap degrades |
| Large task payloads | Each task pins significant heap | Memory budget is respected; early alerts fire |
| Long-running or hung tasks | Workers do not return to pool | Timeouts, cancellation, or isolation contain blast radius |
| Caller submits faster than capacity | Queue nears full | Rejection policy and backpressure work properly |
| JVM restart with queued tasks | In-memory tasks may be lost | Durable work recovers; unconfirmed tasks are not marked complete |
| Failover mid-task processing | Tasks may re-run on another instance | Idempotency prevents duplicate side effects |
| Post-outage load recovery | Backlog drains alongside new traffic | Drain rate does not re-overload the dependency |
| Long soak test | Backlog or heap may creep slowly | Queues, heap, GC, and latency stay stable throughout test |

A test run is valid only if load or faults actually produced the intended condition. If the dependency was not truly slow or arrival rate did not exceed throughput, results cannot prove the executor withstands overload.

## 9. SLI/SLOs and Acceptance Criteria

Measuring only request submission success can hide tasks waiting for long periods. Measure end-to-end from task acceptance to completion, alongside rejection rates and pending states.

| SLI | How to Measure | Meaning |
| --- | --- | --- |
| Task completion rate | Tasks completed on time / accepted tasks | Measures actual workload delivery |
| Queue wait latency | p95/p99 from submit to execution start | Measures backlog-induced delay |
| Queue saturation | Queue size / queue capacity | Measures proximity to full |
| Rejection rate | Rejected tasks / total submit attempts | Measures detected overload |
| Task execution latency | p95/p99 execution duration | Separates queue waiting from slow execution |
| Backlog drain time | Time from load drop until queue returns to normal | Measures recovery capability |
| Expired/cancelled task rate | Expired or cancelled tasks / accepted tasks | Measures work losing value while waiting |
| Heap and GC health | Heap occupancy, allocation, GC pauses | Measures JVM impact |
| Unknown/pending operation count | Operations lacking final outcome after error or restart | Tracks business impact |

SLOs must specify measurement windows, task classes, deadlines, and denominator rules. For example, a workload may require most valid tasks to start within a wait budget and finish within deadline; queues not to exceed defined capacity; and lost or duplicate task rates to be zero per business invariants. Specific thresholds must come from service requirements and baselines.

Test acceptance criteria should include:

- Queues have an effective bound and do not grow past capacity.
- Rejections or backpressure appear per policy when saturated.
- Queue wait and task execution latency stay within defined budgets.
- Heap, GC pauses, and thread counts stay stable across the soak test.
- One slow workload does not exhaust resources of another critical workload.
- When dependencies recover, backlogs drain smoothly without causing secondary overloads.
- Accepted tasks reconcile accurately after restart/failover; no out-of-contract lost or duplicate side effects.

## 10. Restarts, Failover, and RTO/RPO Evidence

An in-memory executor queue exists only for the JVM's lifetime. If the process crashes, the container is replaced, or a node fails over, un-dequeued tasks can vanish. In-flight tasks can be aborted mid-execution. Distinguish:

- **Tasks only in an in-memory queue:** can be lost on abrupt JVM exit.
- **In-flight tasks:** may have created side effects without recording completion.
- **Durably persisted tasks:** can be resumed by another worker after restart if state and leases are managed properly.
- **Completed tasks with lost ACK:** may be redelivered; require idempotency or deduplication.

For critical work, persist processing intent into a database/outbox or durable broker before returning acceptance confirmation. Workers claim tasks via timed leases/claims and record state and outcomes inside proper transactions. When a worker dies, the lease expires so another worker reclaims the task. Side effects must be idempotent so re-execution never creates duplicate results.

### Verifying RTO

RTO should not stop when the JVM restarts or health checks turn green. Measure until the executor accepts new tasks, drains backlogs at a safe rate, and critical business flows return to SLO.

Record timestamps for:

- Detection of queue growth or JVM degradation.
- Start of load shedding or rejecting new tasks.
- Completion of restart/failover.
- Resumption of workers accepting tasks.
- Return of backlog to acceptable levels.
- Return of critical tasks to deadlines and SLOs.

### Verifying RPO

RPO must quantify the amount or window of acknowledged work lost after restore/failover. Never use pre-crash queue size alone as evidence, since in-memory queues may not be durably persisted.

Reconcile:

- IDs of tasks confirmed accepted before the incident.
- Committed durable task or outbox records.
- In-flight tasks and side-effect states on target systems.
- Completed tasks whose ACK was not recorded.
- Tasks replayed after recovery and deduplication results.

If a task lived solely in an in-memory queue without a durable record, the system cannot prove recovery after a crash. This is a design limitation that must be reflected in RPO and business contracts.

## 11. Common Mistakes

- **Using unbounded queues to avoid rejections:** backlogs are merely deferred until heap or deadlines run out. Size capacity by wait time and memory budgets.
- **Raising `maximumPoolSize` while still using an unbounded queue:** the executor keeps enqueuing past `corePoolSize`, so workers may not scale as expected. Understand `ThreadPoolExecutor` queue-before-worker ordering.
- **Choosing queue capacity solely by task count:** large-payload tasks can retain far more heap than anticipated. Measure retained memory.
- **Retrying when the queue is already full:** piles more load onto an already overloaded system. Bound retries and surface backpressure signals.
- **Using `CallerRunsPolicy` on an event loop:** connection-handling threads can get blocked by background tasks. Identify submitting threads before picking a policy.
- **Using `DiscardPolicy` for critical work:** tasks vanish without caller awareness. Provide explicit rejections and auditing.
- **Monitoring only queue size:** reveals neither how long tasks wait nor whether workers are completing work. Measure queue wait and completion rate.
- **Running all workloads on one executor:** long tasks can block critical tasks. Separate workloads and budget total resources.
- **Treating an in-memory queue as durable:** crashes lose queued tasks. Use an outbox or broker for recoverable work.
- **Draining backlog at maximum speed right after an outage:** dependencies can overload a second time. Throttle drain rates and balance against new traffic.

## 12. Practice Exercise

A Java service handles report-generation requests and notification-sending requests. Both task types share a single fixed thread pool with an unbounded queue. When the database slows down, report tasks hold workers for a long time; new requests still submit successfully, yet the queue grows continuously. Heap occupancy and GC pauses climb, and then one instance restarts. After restart, whether several notifications were sent or not is unknown.

Design a remediation and testing plan addressing:

1. Why does `maximumPoolSize` fail to add workers in a fixed thread pool using an unbounded queue?
2. Which metrics must be measured to choose queue capacity by wait-time and memory budgets?
3. How should executors be separated for reports vs. notifications so long workloads do not starve resources?
4. Which rejection policy suits each task type? What risks can `CallerRunsPolicy` introduce if callers are request threads?
5. How should slow-database faults and load ramp-up be injected to prove queues are bounded and backpressure works?
6. After restart, how can you determine whether notifications were sent and prevent duplicate sends?
7. Which timestamps and data must be recorded to prove RTO/RPO and SLI/SLO compliance?

A strong plan distinguishes tasks waiting in memory from durably recorded tasks, enforces admission bounds, measures queue wait and heap, and applies idempotency or deduplication to side effects. Without proof of whether a notification was sent, keep its state indeterminate and reconcile before resending.

## Conclusion

Unbounded executor queues hide mismatches between task arrival rates and processing capacity. As backlogs grow, queues retain objects in the heap, lengthen wait times, increase GC overhead, and can render the JVM unable to serve. Design bounded queues, choose worker counts and rejection policies tailored to workloads, and enforce backpressure, deadlines, and budgeted retries. Testing must induce bursts, slow dependencies, hung tasks, restarts, and failovers; measure queue wait, throughput, rejections, heap, and GC; and reconcile tasks and side effects to verify recovery against SLI/SLOs and RTO/RPO.
