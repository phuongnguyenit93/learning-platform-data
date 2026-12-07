# Distinguishing CPU Time, Wall-Clock Time, and Profile Types

## 1. Learning Objectives

A request taking 2 seconds does not mean it used the CPU for 2 seconds. A profile totaling 30 seconds of CPU does not necessarily come from a 30-second observation window. A branch occupying 60% of a flame graph also does not tell you it accounts for 60% of user latency.

To use Continuous Profiler in Datadog effectively, you need to determine three things before looking at hotspots: **what resource is being measured, within what scope, and in what unit**. If these three are unclear, an accurate chart can still lead to the wrong optimization.

After this lesson, you will be able to:

- Distinguish elapsed time, CPU time, and wait time in a processing flow.
- Interpret time at request, thread, process, and multi-instance levels without mis-summing overlapping intervals.
- Explain the differences among CPU profiles, wall-time profiles, allocation profiles, and lock or memory data.
- Read flame graph weights, denominators, and scopes accurately.
- Choose complementary signals when profiles alone cannot explain latency.
- Design small verification experiments to confirm what a profile type actually reflects.

The profile type names in this lesson describe semantic categories. Availability, collection mechanisms, and exact units depend on the runtime, profiler/tracer version, and Datadog configuration in use. Do not assume every application provides every profile type.

## 2. Three Questions About Time

Start with an operation that reads data and builds a response:

```text
0 ms       request arrives, task submitted to pool
0–100 ms   task waits to be scheduled/run
100–140 ms task executes on CPU
140–340 ms task waits for I/O
340–350 ms task processes result and finishes
```

In this simplified model:

```text
Time from request arrival to completion: 350 ms
Time from task start to completion: 250 ms
CPU time of the illustrated task work: 50 ms
Time before task started: 100 ms
I/O wait time inside the task: 200 ms
```

This is an illustrative model with non-overlapping segments. In real programs there can be multiple threads, parallel branches, runtime work, or work outside the measured scope.

The three corresponding questions are:

1. How long did the caller have to wait for the result?
2. How much CPU processing time did the work actually consume?
3. Where was the remaining time spent waiting, and due to what condition?

No single profile type answers all three questions completely on its own.

## 3. Wall-Clock Time in Profiling Is Elapsed Time

In performance analysis, wall-clock time usually refers to elapsed time between two points. It includes time when the operation is running, paused, waiting on I/O, waiting for a lock, waiting to be scheduled, or waiting on another operation, depending on where you place the boundaries.

Distinguish two uses of the word “clock”:

| Usage | Purpose |
|---|---|
| Wall/calendar timestamp | Locating events in time of day, correlating across systems |
| Monotonic interval clock | Computing an operation's duration within the same measurement environment |

In Java, the following measures elapsed time of a code block; it does not measure CPU time:

```java
long started = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - started;
```

`doWork()` may wait on the network, sleep, wait on a lock, or run computation. All of these increase elapsed time. Values from this monotonic clock serve interval measurement inside the JVM; do not use its raw value as a shared timestamp to join with another machine.

When correlating traces, metrics, and profiles across multiple hosts, understand timestamps, display time zones, and collection windows. A misaligned range or a wider window can pull unrelated work into the incident you are analyzing.

## 4. CPU Time Is Time Executed on the CPU

CPU time reflects execution time on the CPU for the measured scope, such as a thread or process. Depending on the metric source and profiler mechanism, classification of user time, system time, or native work may vary.

Conceptually:

```text
a thread's elapsed time
    consists of time running on CPU
    and time not running during the observation window
```

The “not running” portion has many causes. A thread may be sleeping, waiting on a lock, waiting for I/O, waiting on another result, or runnable yet waiting for the scheduler to allocate CPU. Therefore, low CPU does not prove an application is not resource-constrained.

If a container is CPU-limited or throttled, tasks can slow down even if host-level CPU looks modest. Read measurements according to the right quota, process, and host. A CPU percentage is meaningful only when you know its denominator.

A CPU profile helps investigate call paths consuming CPU. It does not completely describe all off-CPU intervals, nor does it automatically attribute a process's CPU to individual requests without an appropriate correlation mechanism.

## 5. Aggregate Units Change How Numbers Are Read

Suppose a process uses 180 CPU-seconds total in a 60-second window:

```text
180 CPU-seconds / 60 elapsed-seconds = average of 3 busy cores
```

If a tool treats one core as 100%, the corresponding value may be 300%. If normalized by four available cores, the same processing corresponds to 75%. Two charts can describe the same phenomenon using different denominators.

This does not mean each request took 3 seconds or that the process ran three times faster. It simply describes aggregate CPU utilization over the observation window.

| Scope | What to determine |
|---|---|
| Thread | Which exact thread's CPU, and whether other work shares it |
| Process | Whether GC, schedulers, and background tasks are included |
| Container | What the quota and resource normalization method are |
| Host | Core count and other workloads running |
| Service | Whether multiple processes or instances are summed |
| Request | How CPU attribution per request is performed |

If a dashboard sums CPU across ten instances while a profile covers only one process, the two totals should not be compared directly. Match scopes before looking for reasons they differ.

## 6. Concurrency Makes Total Time Larger Than User Wait Time

One request spawns two tasks running in parallel:

```text
Elapsed time: 0--------------------------------500 ms
Branch A:     [-----------400 ms CPU-----------]
Branch B:     [-----------400 ms CPU-----------]
Merge/final:                                    [50 ms]
```

Both branches can consume roughly 800 ms of CPU combined while the request only waits around 450–500 ms in this example. Sufficient parallel execution capacity and matching assumptions must hold; illustrative numbers are not guaranteed across every machine or load.

The opposite also happens: a request waits 2 seconds while consuming only 20 ms of CPU if most of the time is I/O or resource waiting.

With a wall-time profile aggregated by thread, total time weight can also exceed the window length. If eight threads are within the observation scope for 60 seconds and the measurement sums all of their time, the conceptual total can be 480 thread-seconds. That is not 480 seconds of latency for one request.

When reading actual data, check how the profiler computes weights and whether all thread states are included. Do not assume every wall-time profile sums every thread's time under the exact same rule.

## 7. What Does a CPU Profile Actually Tell You?

A CPU profile typically attributes CPU activity or corresponding sampling weights to stacks. It helps answer:

- Which code paths contribute most to CPU in the selected scope?
- From which branch to which branch did a change shift CPU work?
- Does CPU sit in application code, libraries, the runtime, or observable native work?

Work frequently worth investigating includes serialization/deserialization, parsing, encryption, compression, computation, data copying, and GC. A method appearing large is not enough to conclude it is poorly implemented; it may simply be handling a large amount of legitimate work.

Displayed units may be estimated time, sample count, or another weight. Only convert sample counts to time when the collection mechanism and tool define that conversion. Do not assume one sample always equals a fixed duration in every profile.

If a function does not appear, it may not have been sampled, may sit outside filters, may be too brief in the window, may lack clear symbols, or may reside in an uncollected area. “No samples” is a much weaker statement than “did not execute.”

## 8. Where Is a Wall-Time Profile Useful?

A wall-time or elapsed-time profile, if supported, can provide visibility into stacks associated with elapsed time, including certain off-CPU states depending on profiler design. It is often helpful when latency is high yet a CPU profile does not explain it.

Examples of stacks it may surface:

- Waiting on I/O or client responses.
- Waiting on locks or synchronization conditions.
- Waiting on futures, workers, or a coordination stage.
- Long-running work that spends only a small fraction on CPU.

However, this profile type does not automatically pinpoint the root cause of the waiting. A stack waiting for a connection shows where the application waits; to understand why the pool ran out of connections, you also need pool, transaction, or dependency metrics.

Nor should a wide waiting frame be interpreted as “wasting CPU.” It may consume very little CPU while holding a thread or resource for a long time. Optimization must target the right resource and goal.

Read the definition of the profile type you have: which threads are counted, how states are classified, when stacks are captured, and what the weight means. Sharing the word “wall” does not guarantee two tools have identical semantics.

## 9. Queue Wait Does Not Automatically Appear as the Task's Stack

A task sitting in a queue before a worker picks it up does not yet have an execution call stack for the task body on that worker. Therefore, having a wall-time profile does not mean you automatically see full enqueue-to-start wait time for every task.

```mermaid
flowchart LR
    A[Submit task] --> B[Wait in queue]
    B --> C[Worker starts]
    C --> D[Code and dependencies]
    D --> E[Task completes]
```

To investigate queue wait, you may need:

- Timestamps or durations from submit time to start time.
- Queue size, active worker count, and rejected task count.
- Traces or instrumentation with appropriate scheduling boundaries.
- Task status logs when investigating a specific case.

A profile can show where workers are busy or what a calling thread is waiting on. That data helps explain pressure, but it does not replace measuring how long tasks sit in a queue.

This is an example of choosing the right measurement boundary. A task-body duration of 100 ms does not contradict a user waiting 1 second if the task waited 900 ms for a worker.

## 10. Profile Types Are Different Measurements

| Data type | Weights you may see | Appropriate question | Confusion to avoid |
|---|---|---|---|
| CPU | CPU time, samples, or CPU weight | Which code consumes processing? | CPU time vs. request duration |
| Wall/elapsed | Time or weight by observed stack/execution | Where is elapsed time associated? | Total thread time vs. single request duration |
| Allocation size | Bytes allocated per sampled/estimated data | Which code creates lots of heap data? | Bytes allocated vs. live bytes |
| Allocation count | Object count per measurement mechanism | Which code creates many objects? | Many objects vs. many bytes |
| Live/in-use memory, if available | Bytes or objects still alive within measured scope | Where is memory being retained? | Single snapshot vs. long-term leak proof |
| Lock/contention, if available | Wait duration, count, or event weight | Does synchronization cause delays? | Lock wait vs. CPU or lock hold duration |

This list is not a Datadog feature matrix for every runtime. Verify the profile types actually received, the sampling mechanism, and the units shown in your UI.

Do not place CPU percentages beside allocation percentages and sum them into a “total percentage.” They have different resources, denominators, and usually different event sets.

## 11. Allocation Size Differs from Allocation Count

Two pieces of code can produce:

```text
A: 1,000,000 small objects
B: 100 very large objects
```

If you inspect object count, A may stand out. If you inspect total bytes, B may matter more depending on actual sizes. Each view answers a different question about allocation cost, object management, and GC pressure.

Allocation profiles may use sampled events and estimated weights. Do not assume displayed numbers are an exact count of every individual object. Keep the same collection method and unit when comparing.

More importantly, an object allocated and collected shortly afterward no longer contributes to live memory later. Total bytes allocated in one minute can be many times larger than the heap size at any instant without any memory leak.

To investigate a memory leak, you need evidence of abnormal retention over time, workload, and data lifecycle. Allocation profiles help locate where objects are created; by themselves they do not prove who is holding them and for how long.

## 12. Lock Wait, Lock Hold, and Contention Count

Three quantities are often conflated:

- **Wait duration:** how long a party has to wait to acquire permission to proceed.
- **Hold duration:** how long the party holding the resource retains it.
- **Contention count:** how many times contention occurred according to the recording mechanism.

One lock may have few contentions yet very long waits per contention. Another may have many very short waits. Depending on latency or throughput goals, remediation priorities may differ.

Contention data may be attributed to the waiter's stack, the owner's stack, or another event type depending on the tool. Do not read a waiting thread's stack as certainly being the lock-holding code causing the slowdown. Know which side the data is attributed to.

Not every form of synchronization or waiting is captured in a lock profile. I/O, queues, connection pools, native coordination, or other libraries may need separate telemetry. Absence of contention events does not rule out all waiting time.

Before changing synchronization mechanisms, verify the protected resource, correctness, and behavior under concurrency. Reducing lock time by removing mandatory protection can corrupt data even if charts look better.

## 13. Read Flame Graphs According to the Selected Resource

An aggregated flame graph typically displays width proportional to a stack's share of weight in the selected dataset. Vertical layers show call-stack relationships, not severity. Horizontal position usually does not represent request chronological order.

The same frame can be wide in an allocation profile yet narrow in a CPU profile. That makes sense if it allocates many bytes without taking much CPU relative to other work. Conversely, a compute algorithm can be CPU-intensive while allocating very little.

| What to read | Verification question |
|---|---|
| Profile type | CPU, wall, bytes, objects, or contention? |
| Unit | Time, samples, or which weight? |
| Scope | Which process, thread, service, version, and time range? |
| Parent/child frames | Inclusive or self weight? |
| Filters | How did the denominator change after filtering? |
| Call path | From which paths was the same method called? |

A parent frame's inclusive weight normally includes its children according to the tool's aggregation. Do not sum parent and child as two independent costs. A wide framework frame may simply be the ancestor of most processing.

A method appearing across multiple call paths should be read both aggregated and per caller. A matching method name alone is not enough to understand the type of work and input data.

## 14. Percentages Always Have a Denominator

Suppose a branch has the following CPU weights across two selected windows:

| Window | Total CPU weight | Branch X weight | Share of X |
|---|---:|---:|---:|
| A | 100 units | 40 units | 40% |
| B | 200 units | 50 units | 25% |

X's percentage dropped while X's absolute weight increased. You cannot say X used fewer resources based only on relative width.

The reverse can also happen: after optimizing another branch, X keeps the same cost yet occupies a larger share of the total. That is a denominator change, not proof that X regressed.

Beyond the resource denominator, there is also the workload denominator. If requests double, higher total CPU does not necessarily mean worse efficiency. Look at resources per equivalent unit of work alongside latency, errors, and throughput.

When filtering to one endpoint or thread, the denominator can switch from the whole process to a subset. Record filters before sharing a claim like “this branch takes 70%.” Without scope, others cannot evaluate that statement.

## 15. Why CPU Metrics and CPU Profiles May Not Match Directly

Metrics and profiles can use different collection mechanisms, timing, scopes, and units. Before concluding the data is broken, check:

1. Is the metric for the host, container, process, or whole service?
2. Does the profile cover the same processes and time window?
3. Is the metric normalized by quota/cores or cumulative CPU time?
4. Is the profile showing samples, estimated time, or filtered percentages?
5. Are there threads, native frames, runtime work, or symbols not fully represented?
6. Were there warm-ups, restarts, delayed ingestion, or collection gaps?

For example, process CPU can include GC and background work. If a profile is filtered to a subset of request stacks, its total naturally will not equal total process CPU.

CPU profilers also have resolution and observation limits. Small differences in short windows are insufficient to infer a regression. You need enough data, fair comparison conditions, and an understanding of how the tool handles weights.

## 16. APM Span Duration Is Not a Per-Request CPU Profile

A span measures an operation from start to finish. Its duration is typically the elapsed time of that operation according to instrumentation boundaries. It can include I/O waiting, queuing, locks, or work across other threads.

A parent span and child spans can overlap. Two parallel child spans do not sum linearly to the parent's duration. “Remaining time” on a waterfall also needs to be read according to the tool's semantics, not automatically labeled entirely as CPU.

Linking APM with profiles, where supported by runtime and configuration, helps narrow the time range or activity to inspect. However, the degree of profile-to-request attribution follows the integration's actual capability; do not treat the entire profile from the same minute as belonging to the open trace.

A sound way to use them together is:

```text
APM: which latency segment and execution path need explanation?
CPU profile: which code is consuming CPU in the relevant scope?
Wall/lock data: what might off-CPU time be tied to?
Metrics: do resources and load support the hypothesis?
Logs: what events, timeouts, retries, or changes occurred?
```

If you lack data for exact attribution, state clearly that this is a process-level or service-level hypothesis. Do not turn temporal correlation into a per-request causal claim.

## 17. Choose Profile Types from Symptoms

| Initial symptom | Priority data | Complementary evidence |
|---|---|---|
| CPU rises, similar throughput | CPU profile | CPU/quota, version, workload, traces |
| Latency rises, CPU low | Wall/wait/lock if available | Queues, pools, dependencies, scheduler |
| Frequent GC and rising allocations | Allocation size/count | Heap, GC, CPU, workload |
| Live memory rises steadily | Suitable live/retained data if available | GC, caches, object lifetimes, heap analysis |
| Tail latency rises under high concurrency | Contention/wait if available | Locks, pools, thread states, traces |
| Only one version is abnormal | Same profile type across versions | Request distribution, config, resources |
| Background job impacts API | CPU/wall in the right process | Job schedule, API throughput, queues, and limits |

The table is a starting point. One symptom can have multiple causes, and each profile type observes only one slice. For instance, CPU rising from GC may stem from allocations; rising allocations may stem from retries triggered by a failing dependency. Connect evidence along testable causal chains.

Do not enable or analyze a profile type solely because it exists. State beforehand what question that data needs to answer and what would make you change your hypothesis.

## 18. Three Scenarios with the Same 1-Second Latency

### Case A: Computation Dominates

A request mainly executes a CPU-bound algorithm. The CPU profile shows prominent application stacks; CPU metrics rise with load. Wall duration is also long, while waiting is small under this hypothesis.

The direction to check is algorithm, input data, invocation counts, and repeated work. Verify that code changes preserve correct results and deliver meaningful impact on real workloads.

### Case B: Waiting on a Dependency

The request uses little CPU and then waits on a downstream HTTP call. The CPU profile explains very little of the 1 second, while client and dependency traces show a long wait.

The direction to check is downstream, network, retries, and deadlines. Optimizing a small loop inside the application may not noticeably improve latency if the dependency still dominates the critical path.

### Case C: Waiting to Execute

The request submits a task to a pool. The task waits a long time and then executes quickly. The profile of the task body may look completely normal, while queue and submit-to-start metrics climb sharply.

The direction to check is the pool, competing workloads, expired tasks still executing, and downstream capacity. Adding workers does not automatically improve things if the real bottleneck is a database or CPU quota.

The same latency figure in these three cases demands three different investigations. Separating time types prevents optimizing the wrong layer.

## 19. Small Experiments to Understand Your Available Data

Prepare a lab environment with synthetic data, bounded load, short durations, and resource cleanup. Do not induce saturation or unbounded allocations on shared systems.

Run sequentially:

| Scenario | Purpose | Expected item to verify |
|---|---|---|
| Bounded computation | Generate CPU activity | CPU profile and metrics reflect the work |
| Bounded wait | Generate elapsed time with low CPU | Duration rises, CPU does not rise proportionally |
| Two parallel branches | Observe totals and overlap | Total CPU can differ from request elapsed time |
| Controlled small queue | Separate pre-start wait | Task duration differs from submit-to-end |
| Many small objects | Inspect allocation count | Count and bytes can rank differently |
| Few large objects | Inspect allocation size | Do not infer retained heap from bytes alone |

Do not treat “expected” as confirmed results. Record the actual profile types received, window lengths, filters, and units, and compare them against the application's own measurements.

If wall or contention profiles are unavailable in that environment, document the limitation and use appropriate metrics/traces. Do not pretend a profile type exists or interpret a CPU profile as though it measured wait time.

## 20. Keep Comparisons Meaningful

Before and after a change, try to maintain:

- The same service, env, version, or clearly compared version groups.
- The same resource type and profile unit.
- Comparable workloads in endpoints, payload sizes, concurrency, and caching.
- Sufficiently representative observation windows, avoiding measuring only warm-up.
- Consistent filtering and a clear understanding of normalization per request or business unit.
- Monitoring of latency, errors, throughput, and auxiliary resources to spot trade-offs.

If workloads cannot be kept identical, record the differences and scope limits of the conclusion. A production profile can give good investigative direction without being a perfect controlled experiment.

Evaluate the overhead of profiling itself when deploying or changing settings: CPU, memory, GC, latency, throughput, and telemetry volume. Impact depends on the environment; no single fixed percentage fits every application.

Control labels and collected data. Stable `service`, `env`, and `version` tags aid comparison; continuously varying request or user IDs are usually unsuitable as tags on every metric. Do not put sensitive data into profile labels just for convenient linking.

## 21. Template for Recording a Profile Finding

```text
Investigation goal:
Service / env / version:
Runtime and profiler/tracer version:
Time window:
Workload and concurrency:

Profile type:
Unit and weight meaning:
Process / thread / instance scope:
Applied filters:

Finding:
Call path or frame:
Self or inclusive weight:
Absolute value and percentage:
Percentage denominator:

Cross-checks:
Operation elapsed time:
CPU metrics and normalization:
Related queue / I/O / lock / GC:
Supporting traces or logs:

Hypothesis:
Verification check:
Result and what remains unproven:
```

The template helps someone else understand exactly what “this code takes a lot of time” means. They need to know whether it is CPU, elapsed time, wait time, or another weight to evaluate the next step.

## 22. Self-Check Questions

1. Why doesn't `System.nanoTime()` wrapping an operation measure CPU time?
2. Can a process use 180 CPU-seconds in 60 seconds? What does that figure mean?
3. Under what conditions can 300% CPU and 75% CPU describe the same amount of processing?
4. How do two parallel branches change the relationship between total CPU and request latency?
5. Why can total thread-wall time exceed the observation window?
6. Does a task sitting in a queue already have an execution stack for its task body on a worker?
7. Which two questions do allocation count and allocation bytes answer?
8. Why is high allocated bytes insufficient to conclude a memory leak?
9. How can a lock profile attributed to waiters be misread?
10. Does a drop in hotspot percentage guarantee absolute cost dropped?
11. What must be checked before comparing a service's CPU metric against a single process's CPU profile?
12. If latency rises while the CPU profile has no clear hotspot, what is your next step?

Describe each finding by resource, unit, scope, and time boundary. When those four elements are clear, you can pick the right profile type, connect it with APM and metrics, and verify code changes against real operational goals.
