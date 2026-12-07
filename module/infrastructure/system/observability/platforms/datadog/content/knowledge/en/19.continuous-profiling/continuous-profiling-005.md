# Investigating Memory Allocations, Contention, and Resource-Heavy Methods

A method appearing prominently in a profile is not automatically code that must be changed. It may be called heavily due to high traffic, allocate valid temporary objects, wait on a dependency, or sit at a parent layer above methods that actually consume CPU. Investigating with Continuous Profiling should start from the symptom and resource type, then follow the stack toward a testable cause.

This lesson explains how to use Datadog to investigate allocations, contention, and resource-heavy methods. Examples primarily use Java while keeping the principle that profile names, sampling approaches, and support scope differ across runtimes. Numbers and stacks in this lesson are analytical illustrations, not measurements from a live system.

## 1. Turn Symptoms into Investigation Directions

Do not start by picking the widest frame in an arbitrary profile. First identify what operators are observing:

| Symptom | Data direction to check first |
| --- | --- |
| CPU increases, throughput does not rise proportionally | CPU profile and CPU/request |
| GC increases, heap shows frequent collection cycles | Allocation count, allocated memory, and runtime metrics |
| Live memory rises over the long term | Live heap where supported, heap trends, and retained objects |
| Latency rises while CPU is not high | Wall time/timeline, thread states, waits, and dependencies |
| Many requests wait on a shared resource | Contention, lock owner, pools, and queues |
| A new version uses more resources | Compare profiles under equivalent workloads |

An incident can involve multiple directions at once. For instance, creating too many temporary objects triggers GC, causing threads to hold locks longer and increasing wait time. You must separate the initial trigger from amplifying effects.

Write an initial falsifiable hypothesis, such as: “The new version allocates extra buffers when building responses, raising allocation/request and GC.” That hypothesis is clearer than “Java is slow.”

## 2. Lock In Scope and Profile Quality

Before reading stacks, record:

```text
Service and environment
Application version
Time window
Host/container/process or runtime identity
Profile type and unit
JDK/runtime, SDK, and profiler engine
Workload during measurement window
Recent deployment changes
```

Verify that the profile actually comes from affected processes and overlaps the incident window. A service-wide aggregated profile can hide an outlier instance or mix multiple endpoints with very different workloads.

Profile types and features depend on runtime, version, and engine. Specifically, do not apply the semantics of Go Mutex/Block profiles or Python Lock Wait Time to Java merely because both mention resource waiting. Check which data types exist in your environment. [Profile Types documentation](https://docs.datadoghq.com/profiler/profile_types/).

If a needed profile type is missing, distinguish “no evidence of contention” from “current collection does not observe that type of contention.” Missing data does not mean wait time is zero.

## 3. Read Self, Inclusive, and Display Modes Properly

Two figures frequently need separating:

| View | Meaning |
| --- | --- |
| Frame inclusive/total | Resource cost of the call path including underlying work under the current aggregation |
| Method self | Portion attributed to the method itself, excluding work attributed to callees in that view |

Illustrative CPU profile:

```text
OrderController.list                 40% inclusive
└─ OrderRenderer.render              36% inclusive
   ├─ PayloadFormatter.format        25% inclusive
   └─ JsonWriter.write               11% inclusive
```

Do not add 40 + 36 + 25 + 11 and treat that as total CPU. Parent and child frames overlap. If the controller's self cost is very low, modifying the controller solely because its inclusive weight is high may not touch the CPU-consuming work.

Flame graphs aggregate similar stacks; they are not left-to-right timelines. Width also depends on the chosen profile type, such as CPU or allocated memory. Datadog also provides top lists by self cost and timeline/call graph views to support different questions. [Profile Visualizations documentation](https://docs.datadoghq.com/profiler/profile_visualizations/).

With sampling, figures are statistical evidence shaped by the collection mechanism, not a complete record of every function call. A short function absent from the profile may simply have few samples; a wide stack should be read alongside total volume and workload.

## 4. Distinguish Allocation Count from Allocated Bytes

Two questions are not equivalent:

- How many objects does the code create?
- How many total bytes does the code allocate on the heap?

For example, one call path creates huge numbers of small objects, while another creates a few large arrays. Pick the profile matching your question:

| Observation | What to examine |
| --- | --- |
| High allocation count, modest bytes | Boxing, wrappers, iterators, or small structures created repeatedly |
| High bytes, moderate count | Large arrays/buffers/strings or payload copying |
| Both count and bytes high | Higher workload, loops, or pipelines creating many objects |
| Low allocations yet high process memory | Long-lived objects or memory sources outside profile scope |

Allocation profiles include objects that may already have been reclaimed afterward. Total bytes allocated in one minute can be many times larger than max heap because heap space is reused across GC cycles.

Example:

```text
JVM max heap:            2 GiB
Allocated in the minute: 12 GiB per profile source
```

The two numbers do not contradict each other. Do not conclude the JVM simultaneously retained 12 GiB of objects just from allocations in one window.

## 5. Trace from Object Classes to Business Call Paths

When byte arrays, strings, or a collection class stand out, ask who requested their creation. A heavily appearing library class may be where allocation happens, while the decision to construct the data lies in an application caller.

Workflow:

1. Select allocated memory or allocation count appropriately.
2. Filter by the relevant service/version/process and time window.
3. Find stacks contributing heavily by absolute value.
4. Walk up the stack to application classes.
5. Check why that call path runs often or builds large data.
6. Correlate with endpoints or operations in APM when appropriate linking exists.

Illustrative stack:

```text
OrderEndpoint.handle
└─ OrderRenderer.render
   └─ PayloadFormatter.formatLine
      ├─ Intermediate string creation
      └─ Buffer copying
```

Questions to verify in code: is the formatter called repeatedly, is configuration recreated, does data pass through multiple intermediate representations, and what are the input sizes? The profile alone does not prove a specific allocation is redundant.

Do not immediately alter a library simply because its frame is wide. A change in the caller—such as avoiding building unused data or reducing conversion passes—often addresses the true cause better.

## 6. Normalize Allocations by Workload

Total allocations can rise simply because requests increased. When a matching-scope request count is available:

```text
Allocated bytes/request = allocated bytes in window
                          / corresponding request count

Objects/request = estimated objects per collection source
                  / corresponding request count
```

Check whether the profile source provides already scaled/weighted values or raw sample counts before deriving object counts. Do not multiply each sample by an unverified constant.

Example totals across two 60-second windows with the same workload type:

| Metric | Before | After |
| --- | --- | --- |
| Requests | 6,000 | 6,000 |
| Profile allocated memory | 12 GiB | 6 GiB |
| Allocation/request | 2.048 MiB | 1.024 MiB |

The allocation/request reduction is 50%. If the later window only had 3,000 requests, 6 GiB would still equal 2.048 MiB/request, showing no per-request improvement.

Also keep endpoint mix and payload sizes comparable. For a service handling both short requests and large batches, dividing total allocations across all requests can produce a hard-to-interpret ratio. Separate workload groups or use a more suitable unit of work.

## 7. High Allocation Is Not Automatically a Memory Leak

Separate two directions:

| Symptom | Investigation question |
| --- | --- |
| Many temporary objects | Can creation/copying work be reduced to lower CPU or GC? |
| Unintended growth of long-lived objects | What holds references and why are they not released? |

Live heap profiling, where supported, tracks sampled objects that survive GC and helps find retention clues. It is not equivalent to a full heap dump of every object. [Java profiler documentation on allocations and live heap](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/).

To form a leak hypothesis, cross-check:

- Whether heap after appropriate collection cycles continues climbing.
- Whether traffic, cache warm-up, queue backlogs, and legitimate business data grew.
- Whether a class/stack group shows rising live count or live bytes across multiple windows.
- Whether restarts only temporarily clear the symptom.

An allocation stack shows where objects are created, not necessarily where references are retained. A cache, listener registry, or task queue may retain objects allocated elsewhere. When confirmation is needed, use retained-object/reference-path analysis or heap diagnostics permitted by your tools and environment.

Do not schedule heap dumps across all instances simply because allocations rose. Pick timing and scope based on a hypothesis, because dumps can consume resources and contain application data.

## 8. Distinguish CPU-Bound Work from Resource Waiting

CPU profiles answer where observed CPU is spent, whereas wall time/timeline and wait events support latency questions. A method using very little CPU yet experiencing long waits can still be the request bottleneck.

Example:

```text
Request duration: 800 ms
CPU attributed to request work: small
Many stacks at acquiring connections or waiting on resources
```

This points to a wait investigation, not evidence to optimize arithmetic. Cross-check pools/queues, thread states, and dependencies.

Conversely, if CPU is high, compute stacks dominate the profile, and throughput is saturated, inspect algorithms, repeated work, and CPU limits before increasing thread pools.

Total CPU time across multiple threads can exceed the window's elapsed time. For example, two threads each running on CPU for 30 seconds total 60 CPU-seconds in 30 elapsed seconds. Do not treat that sum as a single request's latency.

## 9. Contention Is Competing Access, Not Every Kind of Wait

Common forms of waiting:

| Form | Example | Evidence to collect |
| --- | --- | --- |
| Monitor/lock contention | Multiple workers compete for a shared lock | Wait stacks, lock owner, locked region |
| Pool saturation | Exhausted connections or workers | Active/limit, pending, acquire time, timeouts |
| Dependency I/O | Waiting on database or external HTTP | Dependency traces, network, and server-side evidence |
| Queue/backpressure | Tasks waiting their turn | Queue length, queue time, throughput |
| Normal idle waiting | Workers waiting for new work | Idle pool, workload, and thread state |

In Java, a `WAITING` thread is not automatically an error. `BLOCKED` specifically relates to waiting for a monitor; do not label all I/O waits as `BLOCKED`. Read both the stack and the thread's role.

In the Java profiler, use wall time/timeline and supported events or insights to narrow down contention. Do not insist on finding a menu literally named “Mutex” just because an example from another runtime uses that name.

A noteworthy sign is many requests stopping at the same point while the resource owner keeps working for a long time. To fix it properly, find both where threads wait and what holds the resource.

## 10. Investigate Both the Waiter and the Lock Holder

A waiting thread's stack may point to entering a `synchronized` block or lock operation. Yet the cause of long waits usually sits inside the critical section or in the thread currently holding the lock.

Trace through:

1. Which threads are waiting on the same resource?
2. Who holds that lock or resource at the time of observation?
3. Inside the locked region, is code computing, doing I/O, logging, or waiting on another resource?
4. Does the locked region protect more work than necessary?
5. Is there a wait cycle or inconsistent lock-acquisition order?

Illustrative code needing investigation:

```java
synchronized (sharedLock) {
    refreshFromRemoteService();
    updateSharedState();
}
```

If the remote call is slow, the lock can be held for a long time and other requests must wait. However, you cannot simply pull `refreshFromRemoteService()` outside the lock and consider it fixed: update ordering, stale data, duplicate calls, and atomicity could break. Redesign according to the application's synchronization contract and run appropriate concurrency tests.

Thread dumps or thread management tools can supplement lock owner and wait relationships. In Java, a deadlock is a cycle of resource waits, not merely many blocked threads. For instance, `ThreadMXBean` can detect certain cycles among platform threads within documented API limits. [ThreadMXBean documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html).

## 11. Read Wait Time in the Right Unit

Total wait time summed across multiple threads does not equal the latency of a single request.

Suppose 8 threads each wait on a lock for 5 seconds:

```text
Observation window elapsed time:  5 seconds
Ideal total thread-wait time:     40 thread-seconds
```

If the data source sums time per thread, the total can exceed the window length. That does not mean one request waited 40 seconds.

When inspecting wait profiles, confirm:

| What to verify | Why |
| --- | --- |
| Whether unit is event count, duration, or sample weight | Cannot be used interchangeably |
| Whether aggregated by thread or request | Avoid confusing concurrency with latency |
| Whether there is an event capture threshold | Short waits may go unrecorded |
| Whether events are recorded at start or end | An ongoing hang might not yet appear as expected |
| Whether profile scope is process, endpoint, or span | Background work does not automatically belong to the investigated request |

Do not take a Go event-recording rule and apply it to Java. Read the collector's definition, especially when an application is hung and deadlock needs specialized tools to prove.

## 12. Use Automated Analysis as a Lead

Datadog Automated Analysis can surface patterns such as high lock contention, GC overhead, allocation stalls, or thread issues depending on supported runtimes and data sources. These are context-aware heuristics, not substitutes for causal verification. [Automated Analysis documentation](https://docs.datadoghq.com/profiler/automated_analysis/).

For each insight, record:

```text
Observed insight
Service/process/time scope
Related stack or timeline
Concurrent application impact
Plausible hypothesis
Additional data required to confirm
```

No insights does not prove the system is healthy. Rules may not apply, data may be missing, thresholds may not be met, or the problem may fall outside recognized patterns.

For applications using virtual threads, verify tool and runtime versions. Platform-thread counters/diagnostics do not automatically describe all virtual threads. Do not infer “few platform threads means no contention” when the app can still wait on locks, connections, or downstream calls.

## 13. Prioritize Methods Worth Fixing by Impact and Changeability

The largest hotspot does not always yield the biggest gain after a fix. Prioritize using multiple questions:

| Criterion | Question |
| --- | --- |
| Absolute contribution | How much CPU/bytes/wait does it consume in the measured scope? |
| User impact | Is it on a critical endpoint or less urgent background work? |
| Necessity of work | Is data being created or processed without being used? |
| Feasibility of fix | Does the team own the caller, config, or relevant library? |
| Correctness risk | Could changing it affect currency, ordering, caching, or synchronization? |
| Expected payoff | Does it genuinely eliminate work or merely shift cost elsewhere? |

A parent method with 60% inclusive yet low self weight likely warrants drilling deeper. A method with 8% self weight doing clearly redundant work, affecting every request, and safe to change may be a better candidate.

Evidence-based directions to consider:

- Avoid constructing unused intermediate results.
- Avoid rebuilding static configs/parsers on hot paths when safe sharing is possible.
- Choose algorithms or data structures suited to input sizes.
- Narrow the scope of data mapped or serialized.
- Redesign synchronized regions to reduce resource hold times while keeping correctness.

Do not blindly apply object pooling or `ThreadLocal` to every allocation. Those approaches can extend object lifetimes, hold memory longer, and introduce new synchronization/lifecycle bugs. The goal is eliminating unintended work, not just making an allocation metric look lower.

## 14. An Illustrative Case Combining Allocation and Contention

Suppose after a release, `GET /orders` shows higher latency, CPU, and GC. The team gathers evidence:

| Evidence | Initial deduction |
| --- | --- |
| Allocated memory per request increased | Extra data creation or larger payloads |
| Stacks concentrate in `OrderRenderer` and `PayloadFormatter` | Inspect response-building path |
| Many workers wait on a region using a shared formatter | Likely contention on a shared resource |
| The lock-holding thread formats and copies payloads | Critical section contains substantial work |
| Heap after appropriate collections stays relatively steady | No clear evidence of a long-term leak in this window |

Inspecting code, suppose the team confirms the formatter creates multiple intermediate representations while synchronizing the entire payload build. That confirmation comes from code and data; a wide formatter frame alone would not suffice for that conclusion.

The team redesigns it to eliminate an unnecessary copy and shrink the shared section under a tested concurrency contract. They then compare the same 6,000 requests across 60-second windows:

| Illustrative metric | Before | After |
| --- | --- | --- |
| CPU time in measured scope | 120 CPU-seconds | 90 CPU-seconds |
| CPU/request | 20 ms | 15 ms |
| Allocated memory | 12 GiB | 6 GiB |
| Total wait time per observed source | 18 thread-seconds | 6 thread-seconds |
| HTTP p95 from matching traffic source | 450 ms | 320 ms |

You can report CPU/request fell 25% and allocation/request fell 50% in the test case. The p95 improvement is confirmed from request distributions, not by subtracting total CPU or thread-wait time.

You must still verify response accuracy, data ordering, race bugs, and long-lived memory. Improper buffer reuse could make things faster while returning corrupted data between requests; performance never replaces correctness.

## 15. Compare Profiles Before and After Properly

Datadog supports comparing profiles or profile sets across time and tags, such as version or canary groups. Pick the same measurement type and equivalent workloads to interpret changes. [Compare Profiles documentation](https://docs.datadoghq.com/profiler/compare_profiles/).

Before concluding, check:

- Duration and completeness of collection windows.
- Request rate, endpoint mix, and payload sizes.
- Process count, CPU/memory limits, and throttling.
- JDK, GC, SDK/profiler engine, and sampling/event configurations.
- Warm-up, JIT, cache state, and batch activity.

Keep both relative shares and absolute quantities. For instance, method A dropping from 40% to 30% does not necessarily use less CPU if total CPU doubled. Conversely, A's share rising could occur because another area was heavily optimized while A's absolute CPU still fell.

If a framework/library renames stack frames between two versions, a disappearing frame does not guarantee the work vanished. Check equivalent call paths and total resources for the business operation.

Comparison colors only show differences under the chosen measurement and profile set. They do not automatically tell you whether a change is good or bad for users.

## 16. Verify with Traces, Metrics, and Functional Tests

After optimizing, verify simultaneously:

| Area | Criterion to meet |
| --- | --- |
| Correctness | Data, ordering, atomicity, and error handling remain valid |
| Requests | Latency, timeouts, errors, and throughput improve or do not regress unexpectedly |
| Resources | CPU/request, allocation/request, or waiting changes in line with the hypothesis |
| Long-term memory | Low allocations did not trade off into unbounded object retention |
| Downstream | No spikes in queries/connections or load on other services |
| Observability | Profiles/traces still identify the right version and scope |

For concurrency changes, include multi-request concurrent tests as well as failure/cancellation/timeout cases, not only single-threaded tests. For formatting changes, test edge-case inputs, charsets, timezones, and precision per the actual contract.

Expand rollout only after data sufficiently represents the target. Keep a rollback path and continue observing critical load cycles. A short benchmark does not represent caches growing over hours or an end-of-day batch.

## 17. Conclusions Easy to Get Wrong

| Hasty conclusion | Re-check |
| --- | --- |
| Allocated bytes exceeds max heap so measurement is broken | Allocations in a window include reclaimed objects |
| High allocation equals a memory leak | Check live/retained memory and reference-holding paths |
| `byte[]` is the class to fix | Walk up the stack to the caller creating payloads/buffers |
| Large inclusive frame means the method uses lots of CPU itself | Read self weight and callees |
| Low CPU means the app has no problem | Check waits, queues, and dependencies |
| Many WAITING threads mean deadlock | Check thread roles, owners, and wait cycles |
| 40s total wait means each request waited 40s | Distinguish per-thread sums from elapsed/request latency |
| No contention events means no waiting | Check support, thresholds, and collection mechanism |
| Color shifting from red to green means successful optimization | Cross-check workload, units, and user impact |
| Raising pool sizes or removing synchronized solves all contention | Maintain correctness contracts and resource capacity |
| Lowering allocations immediately reduces RSS | Object lifetimes, GC, and off-heap memory also affect RSS |
| Hotspot gone means cost is gone | Work may have shifted to another stack or resource |

## 18. Lab Exercise

Use a test service with appropriate profiling, APM, and runtime metrics enabled. Choose a flow where you can generate controlled load without sensitive data.

Execute:

1. Record the symptom, service/version/process scope, and supported profile types.
2. Select a baseline and an issue window with comparable workloads.
3. Inspect CPU, allocation count, and allocated memory from available sources.
4. Walk from a library frame up to an explainable business caller.
5. Distinguish temporary objects from signs of long-term memory retention.
6. For a contention branch, identify the waiter, resource, and owner or missing data.
7. Formulate a testable hypothesis and pick a small-scoped change.
8. Verify correctness and concurrency relevant to the change.
9. Compare before/after using absolute amounts, per-work-unit metrics, and request impact.
10. Write a conclusion separating observations, hypothesis, confirmed findings, and remaining limits.

The lab succeeds when you can use profiles to explain a concrete resource-consumption path, show why it affects the system, and prove the change reduced work or wait time while preserving application behavior.
