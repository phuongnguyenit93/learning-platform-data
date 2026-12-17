# Reading Performance Profiles and Stack Traces to Identify Bottlenecks or Wait Points

When a service is slow, a CPU profile can show which code consumes CPU, while a thread dump or off-CPU profile can show where threads are blocked. A distributed trace reveals which stage of a request those intervals fall into. Each tool sees only part of the picture: an exception stack trace does not measure execution time, a CPU profile does not fully explain I/O wait time, and a long span does not by itself tell what threads were doing. This lab guides you through reading each piece of evidence for the specific question it answers, correlating them, and avoiding conclusions that outrun the data.

This lesson belongs to the **Foundational Exercises** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**. In this module, "runtime" refers to the runtime of programs and software in general, not specific to any single programming language. Examples use synthetic function names and stacks applicable across many runtimes and operating systems. The objective is learning to read performance profiles, stack traces, thread states, and trace spans to distinguish CPU-bound from waiting-bound behavior, locate CPU hotspots, identify wait points, and propose next checks.

After this lesson, you can:

- Distinguish CPU profiles, off-CPU profiles, thread dumps, exception stack traces, and distributed traces.
- Read stack frames in call order and distinguish self time from inclusive/cumulative time.
- Understand sample counts, sampling periods, and profiling limitations.
- Read flame graphs and locate branches holding many CPU samples.
- Recognize stacks that are running, runnable, blocked, waiting, or sleeping.
- Distinguish where a thread is waiting from where a lock is held or a dependency is slow.
- Use trace spans to determine whether a request spent time in queues, application code, or dependencies.
- Correlate profiles, stack traces, and traces within the same time window and exact instance.
- Practice investigating a CPU-bound scenario and a lock/queue/dependency-wait scenario.
- Write evidence-backed conclusions distinguishing known facts from measurements still needed.

## 1. Tool Map: Which Question Does Each Data Type Answer?

Before opening a profile file or stack trace, clarify what question it was captured to answer.

| Data type | Typically captures | Primary question |
|---|---|---|
| CPU profile / on-CPU profile | Stacks sampled while threads run on CPU | Which code paths consume CPU? |
| Allocation profile | Sites allocating objects or memory | Which code paths generate heavy allocations? |
| Off-CPU profile | Stacks or events while threads are not running | Which code paths are threads waiting in? |
| Thread dump | Stacks and states of threads at a single instant | Are threads running, blocked, waiting, or sleeping? |
| Exception stack trace | Call chain when an exception was created/thrown | Which functions did the error pass through? |
| Distributed trace | Spans and durations across request components | Which stage of a request took elapsed time? |
| Runtime/OS metrics | CPU, queues, locks, GC, I/O, throttling, resource counters | At what scope did the symptom occur and how long did it last? |

Do not treat these data types as interchangeable labels for the same thing. A CPU profile is a time-based statistical sample; an exception stack trace is a snapshot of one failure; a thread dump is a point-in-time state snapshot; a distributed trace is an operation timeline.

## 2. Investigation Procedure Before Opening a Profile

A profile can be huge yet useless if you do not know when, which process, and what workload were measured.

Before analyzing, record:

1. **Symptom:** rising latency, dropping throughput, high CPU, timeouts, or queue backlog?
2. **Scope:** service, instance, process, thread, container, or host?
3. **Time window:** when did the incident occur?
4. **Workload:** which endpoints, request mix, payload sizes, and concurrency were active?
5. **Environment:** binary/runtime version, CPU quota, memory limit, and relevant settings.
6. **Tooling:** profile type, sampling period, capture duration, and expected overhead.
7. **Correlation:** request/trace ID, process ID, thread ID, and instance ID if available.

### 2.1. Pick the Right Time Window

If latency spiked during 10:05–10:10, a profile captured at 10:30 may miss the cause. Prefer profiles and traces captured inside the incident window or reproducing the exact same workload.

### 2.2. Pick the Right Instance

A service may run many replicas. Aggregate profiles can hide a single hot-CPU instance or throttled node. Compare slow instances against healthy instances whenever possible.

### 2.3. Ask a Specific Question

Examples:

- High CPU: which functions account for CPU samples?
- Slow requests with low CPU: what are threads waiting on?
- Blocked threads: which thread holds the lock?
- Growing queue: is the wait before workers or inside dependencies?

Do not start by reading every line in a profile. Start with a testable hypothesis.

## 3. How to Read a Stack Trace

A stack trace displays a sequence of stack frames. Each frame represents a function/method on the call stack at capture time.

Illustrative example:

~~~text
at CheckoutHandler.handleRequest(CheckoutHandler)
at Router.dispatch(Router)
at HttpServer.process(HttpServer)
at Worker.run(Worker)
at Thread.startRoutine(Thread)
~~~

Conventionally, the top frame is the deepest/currently executing location at capture time; subsequent frames are callers. Exact presentation order depends on the tool and stack format.

### 3.1. Reading Top-Down

In the stack above:

1. `Worker` is handling a request.
2. `HttpServer` calls `Router`.
3. `Router` calls `CheckoutHandler`.
4. `CheckoutHandler` is the innermost application code on the call path.

A stack shows only the call relationship at capture time. It does not indicate which function took more time without timing or sampling data.

### 3.2. Library Frames Are Not Automatically the Root Cause

A stack often includes runtime, framework, or library frames. The deepest frame may be where the thread waits or throws an exception; the root cause may lie in a caller passing bad data, holding a lock too long, or calling a slow dependency.

### 3.3. Source Lines Are Not Always Exact

Compiler optimization, inlining, stripped symbols, JIT compilation, or binary/source mismatches can omit or shift line numbers. Verify symbols/build IDs and the exact artifact before trusting line numbers.

## 4. Exception Stack Traces Differ from Performance Profiles

An exception stack trace is generated when an error occurs. It reveals the call path leading to the failure, not total CPU time or request latency.

Example:

~~~text
DatabaseTimeout: operation exceeded deadline
  at DbClient.read(DbClient)
  at InventoryRepository.load(InventoryRepository)
  at CheckoutService.checkStock(CheckoutService)
  at CheckoutHandler.handle(CheckoutHandler)
~~~

This stack shows the exception passed through `DbClient` and its callers. It does not tell you:

- Whether the database itself was slow or the connection pool was exhausted.
- How long the request waited before calling the database.
- Whether the thread suffered scheduler delays or throttling.
- Whether this is a widespread error or a single outlier.

Answering those requires traces, database/client metrics, pool wait metrics, and appropriate profiles.

## 5. Self Time and Inclusive/Cumulative Time

In CPU profiles, two timing measures are common:

- **Self time:** time/samples attributed directly to that frame itself, excluding child calls.
- **Inclusive/cumulative time:** time/samples belonging to that frame plus its entire call subtree underneath.

Example call tree:

~~~text
handleRequest             inclusive 100 ms
  validateRequest         inclusive  70 ms
    parsePayload          self       45 ms
    checkRules            self       25 ms
  writeResponse           self       30 ms
~~~

In this example:

- `handleRequest` has inclusive time 100 ms.
- `validateRequest` has inclusive time 70 ms.
- `parsePayload` has self time 45 ms.
- `checkRules` has self time 25 ms.
- `writeResponse` has self time 30 ms.

Never sum inclusive times across parent and child frames because child time is already included inside the caller's inclusive time. When hunting CPU optimizations, look at self time to find code directly consuming CPU and inclusive time to grasp total branch cost.

### 5.1. High Inclusive Time Yet Low Self Time

This usually means the parent spends most of its time inside child functions. Optimizing the parent's own body will yield little impact; expand child branches to find where CPU is actually spent.

### 5.2. High Self Time in a Leaf/Child Function

This is a direct candidate for checking algorithms, loops, parsing, copying, or computations. Still verify it runs on an important workload and is not a sampling artifact.

## 6. Sample Count and Sampling Period

CPU profilers usually sample stacks periodically or on events. For instance, a tool may record a stack periodically whenever a thread runs on CPU. Sample counts serve to estimate CPU distribution.

### 6.1. Sample Ratios Are Estimates

If 1,000 CPU samples are collected and 400 fall inside one branch, you can estimate that branch represents roughly 40% of CPU samples during the capture window. This is statistical estimation, not microsecond-exact measurement.

### 6.2. Low Sample Counts Weaken Conclusions

A profile with 20 samples cannot reliably rank functions taking 2–5%. Capture long enough or run enough iterations, and document the workload clearly.

### 6.3. Sampling Bias

Sampling period, scheduler behavior, CPU frequency, event sources, and profiler implementation affect sample distributions. Hardware-counter or event-based profilers have different semantics from timer-based profilers.

### 6.4. Do Not Compare Profiles from Different Configs Directly

For before/after comparisons, use the same profiler, sampling config, duration, workload, and resource limits when possible. If tooling or sampling period changes, note it and avoid naive percentage comparisons.

## 7. Reading a Flame Graph

A flame graph visualizes stack samples across call branches:

- The horizontal axis typically represents sample count or cumulative weight, **not** a timeline.
- Wider blocks represent more samples.
- The vertical axis represents call stack depth.
- Stacked blocks represent caller/callee relationships.

### 7.1. What Does a Wide Block Mean?

A wide block in a CPU flame graph means that branch accounts for a large share of CPU samples. It does not necessarily mean a single call ran slowly; the function might simply be called very frequently.

### 7.2. Reading from Caller to Callee

Spot wide branches and walk upward/downward through child frames to find where self samples concentrate. If a parent block is wide while children are spread evenly, cost is distributed across the branch; if one child block is very wide, drill deeper into that code path.

### 7.3. Flame Graphs Are Not Timelines

Left-to-right position usually does not represent chronological order. Never infer which request happened earlier from horizontal placement. Flame graphs show weighted call-stack shapes.

### 7.4. CPU Flame Graphs Miss Wait Time

Threads blocked waiting on network or locks are generally not sampled as running on CPU. A small CPU flame graph does not prove requests are fast; use off-CPU profiles, thread dumps, or traces.

## 8. Reading Thread Dumps and Thread States

A thread dump captures the stacks and states of multiple threads at an instant. It is invaluable when CPU is low yet requests are slow, or when deadlock/lock contention is suspected.

Common states, depending on OS/runtime:

| State | General meaning | Next check |
|---|---|---|
| Running | Thread is executing on a CPU | CPU profile, stacks, and cores |
| Runnable/Ready | Eligible to run, waiting for scheduler | Run queue, CPU saturation, affinity |
| Blocked | Waiting on a condition/resource, often a lock or sync I/O | Lock owner, I/O state, wait events |
| Waiting | Waiting on an event/condition/semaphore or another task | Who signals it, what condition must occur |
| Sleeping/Timed waiting | Waiting on a timer or timeout | Delays, polling, retry/backoff |

Exact state names and meanings vary by runtime. One runtime may label unscheduled threads "runnable"; another may report state at the task level.

### 8.1. One Dump Is One Instant

A thread seen blocked at capture time might wake up moments later. To separate normal brief waits from prolonged blocking, capture multiple dumps spaced appropriately or use wait-duration metrics.

### 8.2. Multiple Threads Sharing the Same Stack

If many threads pause at the same lock or queue, there may be contention or a choked worker pool. Verify whether they wait on the exact same resource instance or merely share a code path.

### 8.3. Thread Dumps May Omit Clear Lock Owners

Some runtimes record lock owners or monitor IDs; others do not. When owners are hidden, use lock profiling, runtime diagnostics, or instrument acquire/release to find the holding thread.

## 9. Identifying Wait Points and Lock Owners

The stack of a thread waiting on a lock shows only where it is trying to acquire the lock. It does not reveal which thread holds the lock or why it has not released it.

Example waiting thread:

~~~text
Thread-17: BLOCKED
  at Lock.acquire
  at InventoryCache.refresh
  at CheckoutService.loadInventory
  at CheckoutHandler.handle
~~~

Another thread holding the lock:

~~~text
Thread-04: RUNNABLE
  at InventoryRepository.queryRemote
  at InventoryCache.refreshSnapshot
  at InventoryCache.refresh
  at ScheduledRefresh.run
~~~

Hypothesis: `ScheduledRefresh` holds the lock while calling the remote repository. Checkout requests must wait on the lock until the remote call finishes.

### 9.1. Evidence to Look For

- Do lock/monitor identifiers match between waiter and owner?
- Does the owner perform I/O or lengthy work while holding the lock?
- Do lock hold durations correlate with request latency?
- Are multiple waiters contending on the same lock?
- Does lock ordering risk deadlock?

### 9.2. Never Conclude Solely from Function Names

A name like `InventoryCache.refresh` hints at lock contention, not proof. Verify lock identity, owner, duration, or reproduce under a profiler/trace.

## 10. Distributed Traces: Linking Stacks to Request Latency

Traces represent an operation's journey across components. Each span carries start time, duration, parent/child links, and instrumentation attributes.

Example request trace:

~~~text
Checkout request                 850 ms
  Application queue              310 ms
  Handler execution               45 ms
  Inventory lock wait            260 ms
  Database query                 180 ms
  Serialize + response            55 ms
~~~

These segments are assumed sequential so durations sum to 850 ms. In real traces, child spans may nest or run concurrently; never mechanically add up all span durations.

### 10.1. Traces Reveal Where Time Went

If the queue span is long, requests waited for a worker before the handler started. If the database span is long, inspect client pool wait, network, and database server. If the handler span is long while CPU is low, inspect locks, blocking I/O, or runtime scheduling.

### 10.2. Span Duration Does Not Equal CPU Time

A 300 ms span may burn only 5 ms of CPU and spend the rest waiting. CPU profiles and traces answer different questions.

### 10.3. Trace Context vs. Thread Context

In asynchronous runtimes, a request can hop across many threads/tasks. Thread IDs in stacks need not stay constant across a request. Correlate using trace/span context or request IDs rather than assuming a 1:1 thread binding.

## 11. Combining Profiles, Thread Dumps, and Traces

A practical workflow:

1. Use service metrics to spot abnormal latency, throughput, and affected instances.
2. Use distributed traces to locate spans or phases consuming wall-clock time.
3. If CPU is high, capture a CPU profile on the same instance and time window.
4. If CPU is low or waits appear, capture thread dumps/off-CPU profiles and wait metrics.
5. If locks are suspected, identify waiters and owners.
6. If dependencies are slow, compare client spans against server-side metrics.
7. Form hypotheses, pick measurements that distinguish them, and verify.

~~~mermaid
flowchart TD
    A["Abnormal latency/throughput"] --> B["Trace: which phase is slow?"]
    B --> C{"Does CPU execution dominate?"}
    C -- "Yes" --> D["CPU profile / flame graph"]
    D --> E["Find branches with high self samples"]
    C -- "No" --> F["Thread dump / off-CPU / wait metrics"]
    F --> G["Classify queue, lock, I/O, scheduler, timer"]
    E --> H["Correlate same request/instance/time window"]
    G --> H
    H --> I["Form hypothesis and verify with measurement"]
~~~

## 12. Lab A: CPU-Bound Payload Processing

### 12.1. Context

A reporting endpoint sees rising p95 latency as payloads grow. Instance CPU is high while throughput lags. Traces show handler execution accounts for most wall time.

A 60-second CPU profile under representative load collected 20,000 total samples:

| Branch/function | Self samples | Self sample share |
|---|---:|---:|
| `parsePayload` | 8,400 | 42% |
| `normalizeRecords` | 4,000 | 20% |
| `calculateAggregates` | 3,000 | 15% |
| `serializeOutput` | 2,000 | 10% |
| `GC/runtime support` | 1,600 | 8% |
| `Other` | 1,000 | 5% |
| **Total** | **20,000** | **100%** |

Abbreviated call tree:

~~~text
ReportHandler.generate       inclusive 100%
  parsePayload               self       42%
  normalizeRecords           self       20%
  calculateAggregates        self       15%
  serializeOutput            self       10%
  runtime/GC                 self        8%
  other                      self        5%
~~~

### 12.2. Questions

1. Which branch is the top CPU bottleneck candidate?
2. Why should we not conclude `ReportHandler.generate` itself consumes 100% CPU?
3. If `parsePayload` has 55% inclusive time yet 42% self time, where is the remainder?
4. What extra data should be collected before rewriting the algorithm?
5. After optimizing `parsePayload`, which metrics should be compared?

### 12.3. Hints

- Look at self samples to find code directly burning CPU.
- Expand `parsePayload`'s call tree to see its helpers.
- Inspect payload size, record counts, and request mix.
- Compare CPU per request alongside p95/p99 and throughput.

### 12.4. Solution

`parsePayload` is the top candidate because it accounts for 42% of self samples, highest in the profile. `ReportHandler.generate` shows 100% inclusive time because it is the call-tree root encompassing all callees; its own body does not burn all CPU.

If `parsePayload` has 55% inclusive time versus 42% self time, roughly 13% of samples sit inside its callees. Expand that subtree to inspect its helpers. You cannot assume all 42% is removable; parsing is required work, so the goal is lowering cost for identical output.

Before optimizing, inspect payload distribution, allocation profiles, parse counts, input data, and output correctness. Afterward, run the same workload and compare CPU time per operation, p95/p99, throughput, allocation/GC, and error rates. Group results if payload mix changed.

## 13. Lab B: Low CPU Yet Requests Waiting on Locks

### 13.1. Context

An inventory API sees p95 latency jump from 100 ms to 620 ms. Process CPU utilization is only ~30% and throughput drops. Trace of a slow request:

| Phase | Duration |
|---|---:|
| Application queue | 80 ms |
| Handler execution | 25 ms |
| Inventory lock wait | 350 ms |
| Database call | 120 ms |
| Serialize/response | 45 ms |
| **Total** | **620 ms** |

A thread dump records:

~~~text
Thread-17: BLOCKED
  at InventoryLock.acquire
  at InventoryCache.refresh
  at CheckoutService.loadInventory
  at CheckoutHandler.handle

Thread-04: RUNNABLE
  at InventoryRepository.queryRemote
  at InventoryCache.refreshSnapshot
  at InventoryCache.refresh
  at ScheduledRefresh.run
~~~

### 13.2. Questions

1. Is this a CPU-bound bottleneck? What evidence supports your conclusion?
2. What is `Thread-17` doing?
3. What role does `Thread-04` play in the hypothesis?
4. Does the stack dump prove `Thread-04` is the lock owner?
5. What additional data must be collected?
6. Why might raising CPU quota fail to improve p95?

### 13.3. Hints

- Compare CPU utilization against wall-clock time.
- Separate waiters from owners.
- Verify lock/monitor IDs.
- Check whether remote calls occur inside critical sections.
- Capture multiple dumps or lock profiles to observe hold times.

### 13.4. Solution

Current evidence points toward waiting-bound: CPU is only ~30%, the trace shows 350 ms in lock wait, and `Thread-17`'s stack shows it blocked acquiring the lock. `Thread-04` is executing in the refresh path and is a candidate owner because its stack passes through `refreshSnapshot`/`refresh`. However, synthetic stacks alone do not prove matching lock identities or that `Thread-04` holds that exact lock; lock owner metadata or a lock profiler is needed.

If `Thread-04` is confirmed holding the lock during remote repository calls, shorten the critical section: fetch remote data outside the lock and lock only the state swap, or use snapshot/single-flight patterns. Verify consistency and race safety afterward.

Raising CPU quota may not help because waiters are blocked on a lock, not starved of CPU capacity. If the owner waits on the network while holding the lock, adding CPU will not make the remote service reply faster.

## 14. Lab C: Queue Wait or Scheduler Wait?

### 14.1. Context

A worker service processes jobs from a queue. Dashboards show:

- Host CPU utilization: 45%.
- Container CPU utilization relative to quota: 95%.
- Throttled time increasing.
- Queue age rising from 20 ms to 400 ms.
- Worker thread count unchanged.

Job traces show 300 ms before the handler starts. Thread dumps do not show workers executing the handler when that job was enqueued.

### 14.2. Questions

1. Is the 300 ms before the handler necessarily OS run-queue wait?
2. Does 45% host CPU rule out container CPU limits?
3. Which metrics tell whether jobs wait for application workers vs. runnable threads?
4. Why must quotas and throttling be inspected at container scope?

### 14.3. Solution

No. If a job has not yet been dequeued by a worker, that is application queue wait. OS run-queue wait applies only when a thread is runnable yet awaiting CPU from the scheduler. Both delays can occur sequentially or combine into overall latency.

Host CPU at 45% does not rule out container throttling because a container quota may correspond to fewer cores than the whole host. Rising throttled time is direct evidence to inspect CPU quotas. Observe enqueue/dequeue timestamps, queue depth/age, active workers, runnable delay, throttled periods, and container-level CPU usage.

If queue wait grows due to an undersized worker pool, adding workers may help—though it can also raise contention or downstream load. If throttling prevents workers from running sufficiently, inspect quotas/capacity and node contention before adjusting concurrency.

## 15. Lab D: Slow Dependency or Slow Application Code?

### 15.1. Context

A request has 900 ms wall-clock latency. The service's CPU profile shows no application function taking a large share. Trace:

~~~text
GET /orders                    900 ms
  authenticate                  12 ms
  application queue             18 ms
  load order                    25 ms
  call pricing API              790 ms
  serialize response            55 ms
~~~

Client-side stack at capture time:

~~~text
Thread-22: WAITING
  at HttpClient.awaitResponse
  at PricingClient.quote
  at OrderService.calculate
  at OrderHandler.get
~~~

### 15.2. Questions

1. Which side does current evidence point toward?
2. Why might the CPU profile fail to show the pricing API as a bottleneck?
3. Which data on the pricing service side should be correlated?
4. Does a `WAITING` stack prove the thread is deadlocked?

### 15.3. Solution

The trace shows `call pricing API` takes 790 ms out of 900 ms. The stack shows the thread awaiting a response inside `HttpClient`. This points toward dependency wait, though you must check whether the span includes connection pool wait, DNS, connect/TLS, network transit, and server processing.

The caller's CPU profile will not show high CPU while the thread sits waiting for a response. Correlate pricing-service traces, client connection pool metrics, timeouts/retries, network latency, and server processing. A single `WAITING` stack snapshot does not prove deadlock; it can simply reflect normal response waiting.

## 16. Distinguishing Common Wait Points

| Signal | Likely type | Confirming evidence |
|---|---|---|
| Thread runnable, not yet executing | Scheduler wait | Runnable delay, run queue, per-core saturation |
| Thread blocked on mutex/monitor | Lock wait | Lock ID, owner, lock wait duration |
| Thread awaiting socket response | Network/dependency wait | Client span, socket state, server trace |
| Job not yet picked up by worker | Application queue wait | Enqueue/dequeue timestamps, queue age |
| Thread sleeping until deadline | Timer/sleep wait | Timer events, timeout/backoff policy |
| Container paused by quota | CPU throttling | Throttled periods/time and quota |
| Thread awaiting database connection | Connection pool wait | Pool pending count, acquire duration |
| Thread awaiting disk operation | Disk I/O wait | I/O trace, block metrics, syscall evidence |

Never deduce cause from a single label like `WAITING` or `BLOCKED`. Check how the runtime defines that state and which resource is awaited.

## 17. Common Mistakes Reading Profiles and Stacks

### 17.1. Picking the Highest Inclusive-Time Function to Optimize

A parent function may merely wrap child durations. Check self time and expand subtrees before modifying code.

### 17.2. Treating a Flame Graph as a Timeline

Horizontal width typically shows sample weight, not chronological time. Use trace timelines for request ordering and phase durations.

### 17.3. Treating an Exception Stack as a Performance Profile

An exception stack shows the call chain to an error, not CPU distribution or whole-request timings.

### 17.4. Treating a Thread Dump as Historical Evidence

A thread dump is an instantaneous snapshot. Multiple samples or duration metrics are needed to know how long a state lasted.

### 17.5. Confusing Waiter with Owner

A stack at lock acquire shows the waiter. Lock owner metadata or lock profiling is needed to find who holds the lock.

### 17.6. Assuming Low CPU Means No Bottleneck

Low CPU can coincide with queueing, locks, I/O, dependencies, or throttling at another scope.

### 17.7. Assuming One Profile Represents All Workloads

A profile represents only the measured workload, instance, time window, and config. Different payloads or traffic mixes shift hotspots.

### 17.8. Ignoring Overhead and Sampling Effects

Profilers can add CPU/memory overhead or affect timing. Record capture config and compare against an unprofiled baseline if needed.

## 18. Writing Verifiable Investigation Conclusions

A sound conclusion separates:

- **Observations:** what was measured directly?
- **Interpretation:** what cause do the observations suggest?
- **Confidence level:** is evidence conclusive or still a hypothesis?
- **Next step:** which measurement distinguishes competing hypotheses?

Example:

> During 10:05–10:10 on instance api-3, p95 rose to 620 ms while process CPU stayed near 30%. Traces recorded 350 ms in the inventory lock wait span. Thread dumps showed multiple waiters at `InventoryLock.acquire`, while a refresh thread was executing down a repository-calling branch. Current evidence points to lock contention, possibly from refresh holding the lock while awaiting a dependency. Lock ownership is unconfirmed because the dump lacked lock IDs. Next step is enabling lock profiling or capturing owner metadata under the same workload.

This conclusion is verifiable and avoids overclaiming unmeasured facts.

## 19. Capstone Exercise: Choosing the Next Tool

For each scenario, select what data to collect next and explain why.

| Scenario | Available data | Collect next |
|---|---|---|
| A | High CPU utilization, trace shows long handler execution | CPU profile / flame graph |
| B | Low CPU, thread dump shows many waiters on the same lock | Lock owner/wait profiling |
| C | Queue age rising, low handler CPU | Enqueue/dequeue metrics and worker pool metrics |
| D | Long client API span, client thread `WAITING` | Dependency-side trace and connection/network metrics |
| E | Exception stack shows input parse failure | Sample input, error frequency, and traces; profile if CPU cost suspected |
| F | One instance slow, service aggregate looks normal | Per-instance profile/trace and node/container metrics |

### 19.1. Self-Assessment Criteria

You are reading correctly when you can:

- State whether a tool measures CPU, wall time, state, or error call paths.
- Explain how self time and inclusive time differ.
- Avoid reading flame graphs as timelines.
- Distinguish waiters from lock owners.
- Identify which trace spans lie on the critical path.
- Specify one next measurement to verify a hypothesis.
- Document scope, time window, and conclusion limits.

## 20. Practice Checklist

Before wrapping up an investigation, verify:

1. Does the profile match the exact process, instance, and time window?
2. Does the workload represent the slow requests?
3. Are sampling duration and sample count sufficient?
4. Did you distinguish self time from inclusive time?
5. Did you read flame graphs as call-stack weights rather than timelines?
6. Is the stack trace an exception stack, thread dump, or profile sample?
7. Is the thread running, runnable, blocked, waiting, or sleeping per runtime semantics?
8. If lock wait is present, was the lock owner confirmed?
9. Did the trace separate queue, handler, and dependency time?
10. Did you avoid confusing span duration with CPU time?
11. Did you cross-check quotas/throttling, connection pools, and dependency metrics?
12. Did your conclusion separate observations, hypotheses, and confirming evidence?

## 21. Key Takeaways and Application

When reading performance profiles and stack traces, follow this order:

1. Identify symptoms, scope, instance, and time window.
2. Use traces to find which phase consumes request wall-clock time.
3. If CPU execution is large, read CPU profiles, self/inclusive times, and flame graphs.
4. If CPU is low or waits appear, read thread dumps, off-CPU profiles, and wait metrics.
5. If threads wait on locks, locate owners and hold durations.
6. If threads wait on dependencies, correlate client spans, server traces, and connection/network metrics.
7. Form hypotheses distinguishable by measurement.
8. After making changes, re-run the exact same workload and compare latency, throughput, CPU, and error rates.

**CPU profiles** reveal CPU-consuming code paths; **thread dumps/off-CPU profiles** reveal where threads wait; **distributed traces** place waits and executions along the request timeline; **exception stack traces** reveal call paths at failure points. Combining them within the same scope and time window separates CPU bottlenecks from lock, queue, I/O, or dependency waits.

In **RUNTIME_FUNDAMENTALS**, performance investigation means linking runtime state to operational experience. Reading the right evidence, knowing each tool's limits, and verifying hypotheses with targeted follow-up measurements pinpoint bottlenecks rigorously — independent of programming language.
