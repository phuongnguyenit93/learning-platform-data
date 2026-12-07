# What Continuous Profiler Adds to APM and Metrics

## 1. Learning Objectives

When a service is slow, CPU charts can show that resources are heavily utilized, while APM can pinpoint which requests and dependencies take a long time. However, an important question remains: inside the process, which code is consuming resources and along which call path?

Continuous Profiler adds that perspective by collecting profiling data while the application is running. Depending on the supported runtime, profiler, and configuration, the data can reflect CPU activity, memory allocations, waiting, or resource contention. It helps move from service-level symptoms to testable hypotheses at the code level.

After this lesson, you will be able to:

- Distinguish the questions answered by metrics, APM traces, logs, and profiles.
- Explain continuous profiling and why sampling does not record every execution.
- Read a flame graph according to the selected resource type, data scope, and weight.
- Distinguish CPU time from elapsed time, and allocations from retained memory.
- Combine signals in Datadog to investigate latency, resource usage, and post-deployment changes.
- Evaluate an optimization by workload, business outcome, and resources while controlling overhead and collected data.

This lesson focuses on the role of Continuous Profiler in system observability. Supported profile types, trace correlation capabilities, and compatibility requirements must be verified against your actual language, runtime, tracer/profiler version, and environment.

## 2. One Symptom, Multiple Layers of Questions

Suppose the P95 latency of a payment service rises from 250 ms to 900 ms. Several pieces of information may appear at the same time:

```text
Metrics: CPU increases, throughput stays nearly constant.
APM: in-application processing time increases, database spans do not increase correspondingly.
Logs: no obvious errors, many requests still succeed.
Profile: a JSON-processing call path accounts for a high share of CPU during that window.
```

Each signal contributes a piece. The profile makes the JSON-processing hypothesis worth investigating, but it does not prove that every slow request is caused by JSON. You still need to check the version, workload, profile scope, resource type, and actual execution path.

If CPU has not increased while the connection pool is exhausted, a CPU profile with few samples does not disprove the problem. When most of the time is spent waiting, you need signals suited to wait time and resource state.

The value of a profiler lies in adding evidence, helping you choose the next check with a solid basis.

## 3. Metrics, Traces, Logs, and Profiles View the System Differently

| Signal | Primary unit of observation | Questions commonly answered | Limits to keep in mind |
|---|---|---|---|
| Metrics | Values or distributions over time and tags | How do load, errors, latency, and resources change? | Usually do not show full call paths in code |
| APM traces | Related operations within a single execution | Where does a request go, which dependency is slow, how do steps relate? | Do not automatically describe the full stack and resource usage of every line of code |
| Logs | Events recorded by the application or system | What happened, with what status or message? | Depend on log content and where logs are emitted |
| Profiles | Resource activity tied to stacks or profiling events | Which code consumes CPU, allocations, or waiting according to the profile type? | Scope and granularity depend on collection and sampling mechanisms |

A high CPU metric does not tell you whether the cause is serialization, encryption, compression, GC, or background tasks. A long trace does not confirm that all of that time was spent on CPU. A log stating “processing started” does not fully measure the duration and resource cost of the work.

A profile can show the call stack leading to the code consuming resources. Then traces help verify whether that activity lies on the critical path of a request, while metrics confirm the scale and service-level impact.

## 4. What Does Continuous Profiling Mean?

Profiling is the collection of information about a program's execution behavior. Continuous profiling applies that collection over an extended or regularly recurring period of operation, making it possible to inspect what happened when symptoms appeared.

“Continuous” does not mean recording every CPU instruction, every function call, or all of memory at every instant. A profiler typically uses sampling, runtime events, or a combination of mechanisms. Data is aggregated over time intervals and sent to the analysis backend according to the product design.

This differs from starting a profiling tool only after an incident has already disappeared. Having prior data lets you ask: which version started consuming more CPU, which stacks appeared during a load spike, and which background tasks coincided with increased latency?

```mermaid
flowchart LR
    A[Running application] --> B[Profiler collects data]
    B --> C[Profiles by time window]
    C --> D[Filter by service, env, version, and resource]
    D --> E[Analyze stacks or flame graph]
    E --> F[Correlate with metrics, traces, and logs]
    F --> G[Hypothesis and verification test]
```

The diagram illustrates the conceptual workflow. The data transport pipeline, collection intervals, display latency, and required components depend on the Datadog configuration in use. Do not assume a profile must appear instantaneously after every request.

## 5. Sampling Produces Statistical Evidence

A sampling CPU profiler can observe stacks at points during execution and accumulate weight by call path. A function that runs longer or consumes more CPU has a higher chance of appearing in samples, depending on the collection mechanism.

Limits to understand:

- A function may execute without appearing in samples of a short time window.
- Sample count is not the number of times a function was called.
- A very short function called many times can contribute significant resources even though each call is tiny.
- Runtimes, thread states, and sampling mechanisms can affect how representative the data is.
- Displayed data also depends on the filtered scope, profile type, and selected weight.

If a profile has 10,000 units of selected CPU weight and one branch accounts for 4,000 units, that branch represents 40% of the weight in that dataset. You cannot immediately convert that number into 40% of every request's latency or 40 ms per invocation.

To compare meaningfully, you need enough data and a representative workload. A short profile captured during application startup is not equivalent to a profile after warm-up under steady load. JIT, caches, connection initialization, and background tasks can all change the shape of a profile.

## 6. CPU Time Differs from Elapsed Time

Elapsed time is the duration from when an operation starts until it finishes. CPU time reflects processing time on the CPU within the measured scope. When multiple threads run across multiple cores, a process's total CPU time can exceed the elapsed time of the observation window.

For example, a request lasting 1 second:

```text
80 ms    computation and data preparation
700 ms   waiting for resources or I/O
120 ms   response processing
100 ms   other parts and coordination
```

This is an illustrative breakdown. In real systems, activities can overlap, and data is needed to determine boundaries. You should not use a CPU profile to attribute the entire 1 second to compute code.

Another case: two workers run in parallel, each using about 400 ms of CPU. Total CPU for both workers may be close to 800 ms, while the elapsed time spanning them is only a bit over 400 ms. Adding durations across branches while ignoring concurrency leads to wrong conclusions.

| Symptom | Perspective to prioritize |
|---|---|
| CPU rises with steady throughput | CPU metrics and CPU profile, then correlate with traces |
| Latency rises while CPU stays low | Queues, connection pools, I/O, locks, and wait profiles if supported |
| CPU rises after deploy | Compare versions, workloads, background work, and CPU-consuming stacks |
| Request duration drops while CPU rises | Check concurrency, throughput, and resources per unit of work |

A wall-time or elapsed-time profile, if supported by the environment, can help inspect stacks across a broader elapsed-time scope than active CPU execution alone. However, read the exact definition of that profile type: do not assume it is a complete breakdown of all request latency or every wait state.

## 7. Resource Categories That Profiling Can Clarify

| Profile or data category | Investigation question | What not to conclude immediately |
|---|---|---|
| CPU | Which call paths are consuming processing capacity? | The widest branch is the sole cause of P95 latency |
| Allocation | Which code creates many objects or bytes? | Those objects are long-lived or represent a memory leak |
| Live/retained memory, if available | Where is memory currently being held? | A single snapshot is enough to prove a leak |
| Lock/contention, if available | Which synchronization resource is causing waits? | Replacing every lock with another mechanism will improve the system |
| Wall time or wait time, if available | Which stacks and operations are associated with elapsed time? | Every portion of time is fully categorized |

Not every runtime provides the same data types. A feature available in one language or version is not guaranteed to exist for another application. The first step is confirming which profile types, units, and scopes your application is actually sending.

A profiler also does not replace every specialized tool. Thread dumps, heap analysis, database monitoring, or OS-level data may still be needed depending on the question. Choose the tool based on the missing type of evidence.

## 8. Allocation Does Not Mean Memory Leak

An application can create many short-lived objects and release them quickly. An allocation profile helps find the call paths creating objects, enabling you to investigate GC pressure or allocation cost. By itself, it does not tell you that all of that memory remains retained.

For instance, the same endpoint repeatedly creates temporary strings to format data. A high allocation rate can accompany frequent GC and higher CPU, while the heap after collection cycles remains stable. This is an efficiency issue that may be worth optimizing, but it is not enough to call it a memory leak.

Conversely, a cache retaining objects over time can cause live heap to grow even if its allocation rate is not the largest branch. You must inspect object lifetimes, cache limits, load, GC cycles, and appropriate reference-retention data.

A sound workflow is:

1. Metrics identify memory and GC trends over a sufficiently long window.
2. An appropriate profile points to allocation paths or memory data that may be involved.
3. Cross-check workload, configuration changes, and data lifecycle.
4. Use verification tests or required memory tools to distinguish churn from abnormal retention.

Do not reduce allocations at all costs if the change makes code harder to maintain or retains data longer. The end goal is application efficiency and stability, not simply shrinking a number in a profile.

## 9. Reading a Flame Graph Along the Right Axes

A flame graph typically merges stacks that share call relationships and represents their share of weight by width. In a typical aggregated flame graph, the horizontal axis represents the share of the selected resource or weight; it is not a single-request timeline. The vertical axis represents stack depth, not severity.

```text
                      [ parseRules ] [ validate ]
          [ buildQuote                  ] [ serialize ]
[ handleRequest                                               ]
[ framework / runtime / entry                                 ]
```

This illustrates relationships, not actual measurements. Ordering, stack direction, and UI interactions can vary by view mode. Always check the labels, profile type, and units on the screen you are using.

Useful concepts:

- **Inclusive weight**: the weight associated with a frame together with its children according to the tool's aggregation method.
- **Self weight**: the portion of weight attributed to the frame itself, excluding children under that calculation.
- **Call path**: the same method name can appear under different callers and carry different meanings.
- **Selected total**: the denominator after selecting a time range, process, tag, thread, or other filter.

A wide framework frame may simply be the ancestor of a lot of work. Drill down into child branches and examine self weight before deciding to modify the framework. A small method appearing across many call paths may also warrant investigation when aggregated by name, but return to the call paths to understand the context.

A flame graph does not mean branches on the left ran before branches on the right. Nor should you add a parent frame's percentage to a child frame's percentage as two independent costs: they can include the same weight.

## 10. Choose the Right Scope Before Choosing Code

A profile covering multiple processes and endpoints can obscure an issue affecting a small subset of requests. Before analyzing, note clearly:

```text
service: which service?
env: which environment?
version: which deployed version?
time range: which window and time zone?
profile type: CPU, allocation, or which type?
unit: samples, time, bytes, or which unit?
workload: request, batch, warm-up, or background?
filters: what data was filtered and excluded?
```

If your goal is to compare two versions, avoid accidentally mixing both into one profile and attributing an entire hot branch to the new version. If only one instance shows anomalies, inspect at the instance level before concluding the entire service behaves the same.

A process-level profile can contain HTTP handlers, schedulers, GC, cache refreshes, consumers, and background jobs. They compete for the same resources without necessarily belonging to a single request. APM integration or supported labels can help narrow the scope; specific capabilities must be verified on the runtime in use.

Filtering increases relevance but can reduce data volume. A branch disappearing after an overly narrow filter may be due to insufficient samples left, not because that code never ran.

## 11. How Does Linking Profiles with APM Help?

APM helps identify which request, endpoint, or service is slow. A profile lets you ask deeper questions about code and resources within the relevant scope. When the runtime and configuration support correlation, navigating from a trace to profiling data can shorten the step of finding the right time window and workload to inspect.

However, do not treat a link button in the UI as a complete recording of every stack for that exact request. You need to know the collection window of the profile, the correlation level, and how the data was sampled. Two datasets from the same time only establish a temporal relationship; request-level attribution depends on actual integration capabilities.

An investigation sequence:

1. Use APM to select the endpoint and time window with abnormal latency.
2. Inspect dependency spans to separate external waiting from internal processing.
3. Switch to the appropriate profile, keeping the relevant service, env, version, and time range.
4. Locate stacks with significant weight and match them against code on the path of interest.
5. Check metrics and logs to confirm scale, system state, and concurrent changes.

If direct linking is unavailable, you can still correlate using service identifiers and timestamps, though with greater caution regarding attribution. Do not automatically attribute all process CPU to a trace just because the trace occurred during the same minute.

## 12. Workflow from Symptom to Hypothesis

```mermaid
flowchart TD
    A[Detect abnormal latency, errors, or resource usage] --> B[Metrics determine scope and timing]
    B --> C[APM identifies requests and dependencies]
    C --> D{Need to understand in-process execution?}
    D -->|Yes| E[Select appropriate profile type]
    E --> F[Read stacks and weights in the right scope]
    F --> G[Form hypothesis about code or resources]
    G --> H[Verify under representative workload]
    H --> I[Evaluate latency, errors, throughput, and resources]
    D -->|Insufficient data| J[Add appropriate logs, metrics, or tools]
    J --> C
```

Do not start from a prominent flame graph branch and look for any excuse to optimize it. Start from a concrete objective: reducing CPU for the same throughput, reducing allocations causing GC pressure, or lowering latency for a critical endpoint.

Each hypothesis should be falsifiable. For example: “After deploy, the tax calculation path re-invokes the rule parser multiple times per request, increasing CPU per unit of work.” You can test this via code paths, workload data, before/after profiles, and results after removing the repeated work.

## 13. Scenario 1: High CPU and Long In-Application Processing

A quote-calculation service has nearly steady throughput. After a deployment, CPU increases, P95 latency rises, and APM shows longer in-application processing time. Database and HTTP dependency spans show no corresponding change.

The CPU profile for that exact version and time window shows an expression-parsing call path accounting for a large share. Code inspection reveals that rules are re-parsed for every line item instead of reusing results consistent with the data lifecycle.

Verification steps:

- Confirm before and after workloads have comparable line-item counts and distributions.
- Distinguish rule-parsing code from rule-evaluation code; both may sit under the same caller.
- Test the change in a controlled environment while preserving correct business results.
- Compare CPU per unit of work, latency, errors, and memory.
- Verify that reuse does not introduce stale data or unbounded cache growth.

If the post-change profile shows a smaller percentage for parsing while total CPU jumped due to a different workload, you cannot conclude overall improvement yet. Check absolute values and the comparison denominator.

## 14. Scenario 2: High Latency with Low CPU

An API experiences rising P95 latency while process CPU remains low. The CPU profile shows no application branch consuming substantial resources. APM reveals requests spend a long time before a query starts; connection pool metrics show many waiting requests.

The hypothesis is resource waiting rather than an expensive compute function. Next evidence to gather may include:

- Connection acquisition time and waiter count.
- Active, idle, and maximum connection counts.
- Connection hold duration inside transactions.
- Slow dependencies preventing resources from being returned promptly.
- Wait/lock stacks or profiles if supported by the environment.

The CPU profile is still useful: it prevents assuming every latency spike comes from CPU-heavy code. However, sparse CPU data does not prove the service is healthy. Users can wait a very long time while most threads are not executing on CPU.

Do not simply increase pool size because waiters are high. Inspect downstream limits and why resources are being held. The profiler is one source of evidence in this process, not a tool that automatically prescribes optimal configuration.

## 15. Scenario 3: Increased Allocation and More Frequent GC

After adding detailed logging, a service shows a higher allocation rate and more frequent GC. APM records fluctuating latency, and the CPU profile shows extra string-processing and GC work. The allocation profile points to large string creation paths in log message construction code.

The next questions are not only “which method creates many bytes,” but also:

- Are messages constructed even when that log level is disabled?
- Is large or sensitive data being placed into logs?
- Is the same data being serialized repeatedly?
- Does changing how logs are emitted retain enough information for investigation?
- Does the heap return to a stable baseline after GC?

A sound optimization reduces redundant work while keeping necessary observability. After the change, check log volume, informational completeness, CPU, allocations, GC, and user-facing outcomes. Do not label this a memory leak without evidence of abnormal object retention.

## 16. Before-and-After Comparisons Require the Same Unit of Work

Suppose there are two steady operating intervals:

| Interval | Average CPU in measured scope | Completed throughput | Simple CPU/throughput ratio |
|---|---:|---:|---:|
| A | 2 CPU-seconds per second | 100 requests/second | 20 ms CPU/request |
| B | 2.4 CPU-seconds per second | 160 requests/second | 15 ms CPU/request |

Total CPU rose, yet the resource-per-request ratio dropped. This is an aggregate efficiency indicator, not an exact per-request CPU measurement: CPU may include background work, different request types, retries, and work still in flight during the window.

To make comparisons more reliable, keep:

- The same service/instance scope and CPU measurement method.
- Workloads with comparable endpoint distribution, payload sizes, and cache hit rates.
- Sufficiently long intervals, not just warm-up or an atypical batch.
- The same profile type, weight, and filter settings.
- Latency, errors, throughput, and business metrics to spot trade-offs.

A change that lowers CPU by skipping required validation or increasing errors fails the goal. A change that lowers CPU while pushing memory into instability also needs re-evaluation.

## 17. From Profile to Controlled Code Change

A hot frame is a starting point. Before changing code, determine why it is hot:

```text
Is it running more times than expected?
Is each invocation processing more data?
Does the algorithm's cost grow rapidly with input size?
Is there repeated serialization, parsing, copying, or data conversion?
Is background work competing for the same resources?
Did JIT, caching, libraries, or configuration change?
```

The same method may be necessary and reasonable under the current workload. If a step takes 70% of CPU yet cannot be reduced significantly without changing business logic, controlling load or provisioning resources may matter more. Profiles quantify areas to understand; they do not declare every hotspot a bug.

Once you have a hypothesis, pick a small change with predictable impact. Verify correctness first, then measure under an appropriate workload. Use the same filters to see where the profile shifts; if a new bottleneck appears, evaluate against the overall goal rather than only the old point.

There is no need to pursue a micro-optimization just because a method name looks familiar. Differences in a microbenchmark may have negligible impact on the real path when most latency comes from I/O or queuing.

## 18. Overhead Must Be Measured in a Real Environment

Collecting profiles consumes resources. Impact depends on the runtime, data types, configuration, frequency, stack depth, workload, and environment. Do not use a single fixed overhead percentage to represent every application.

When enabling or changing profiling configuration, monitor:

| Area | Data to compare |
|---|---|
| User impact | Latency, errors, timeouts, and business outcomes |
| Performance | Throughput, CPU, memory, and GC |
| Operations | JVM startup, process stability, container limits |
| Telemetry | Received profiles, display delay, send errors, and data volume |
| Auxiliary resources | Network, buffering, or storage if used by the deployment mechanism |

Choose a representative workload, establish a baseline, and compare sufficiently long windows. If two runs differ in load or data, the difference cannot automatically be attributed to the profiler.

Keep a plan to tune or disable profiling via supported mechanisms when needed. Some changes may require a restart; verify according to your actual setup. Disabling profiling also reduces evidence for subsequent windows, so record the change so investigators understand why data is missing.

## 19. Identity, Data, and Cost

Consistent `service`, `env`, and `version` tags help correlate profiles with metrics and traces. They must reflect the deployed application accurately; if `version` is wrong, before/after comparisons can misattribute data.

Stacks can contain class names, methods, libraries, and code structure details. Additional metadata or labels may also carry application data. Identify what data is actually collected in your environment, along with access controls and retention aligned with operational needs.

Do not add tokens, request bodies, user IDs, or sensitive business data to labels just to make profiles easier to search. Prefer stable identifiers with bounded cardinality that are sufficient to filter workloads. A continuously varying request ID is not an appropriate tag for every accompanying metric.

Product cost cannot be inferred from sample count or a branch's width alone. Check product billing rules and the usage applied to your organization. Technically, track collection volume, enabled workloads, and the investigative value gained in return.

You do not need to turn on every data type across every application from the start. Choose an appropriate scope, confirm the data is useful and impact is acceptable, then expand as needed. When reducing collection, document which questions will become harder to answer.

## 20. Lab Exercise: Connecting the Three Views

Use a test application and synthetic data. Choose an endpoint that combines in-process work with a dependency. Set load and duration limits to avoid affecting shared environments.

Run three small scenarios:

1. **Increase computation:** add a bounded CPU-processing block in the lab. Inspect CPU metrics, processing time on traces, and stacks in the CPU profile.
2. **Increase wait time:** introduce a controlled wait or slow dependency. Verify that latency rises while CPU may not rise proportionally; look for evidence in dependencies or resource state.
3. **Increase allocations:** allocate bounded temporary objects. If an appropriate profile type is available, compare allocations with memory/GC metrics; do not conclude a leak from allocation volume alone.

For each scenario, record:

```text
Service / env / version:
Time window and workload:
Profile type / unit / filters:
Changed metrics:
Which trace boundary changed:
Notable stacks or branches:
Hypothesis:
Missing evidence:
Outcome when returning the app to baseline:
```

The lab succeeds when you can explain why the signals align with a hypothesis and identify what they have not yet proven. Do not force every scenario to produce the same flame graph shape.

## 21. Common Misreadings

| Hasty conclusion | Better check |
|---|---|
| Widest branch causes all latency | Check profile type, critical path, workload, and wait time |
| 1,000 samples means 1,000 function calls | Check weight and sampling mechanism; use proper counters if call counts are needed |
| Function not visible means it never ran | Check filters, window length, and sampling likelihood |
| High allocation means memory leak | Check retention, heap, GC, and object lifecycle |
| Percentage dropped means absolute cost dropped | Check total weight and the same unit of work |
| Flame graph is a timeline | Read it as call stack aggregation by the view's weight |
| Process profile belongs to one request | Check scope and actual APM linking capabilities |
| Low CPU means the app is healthy | Check latency, queues, I/O, locks, and business outcomes |
| Profiler shows a method so you know the exact line to fix | Inspect code, runtime optimizations, call paths, and verification tests |
| One snapshot represents all traffic | Compare multiple representative intervals with understood workloads |

These limitations do not make profiling less useful. They help you use the right kind of evidence and avoid optimizing the wrong place.

## 22. Self-Check Questions

1. What information is missing from high CPU metrics that a CPU profile can supply?
2. Why does a 2-second trace not mean the application used 2 seconds of CPU?
3. Does continuous profiling guarantee recording every method invocation?
4. What do width and height typically mean in an aggregated flame graph?
5. Why shouldn't you add a parent frame's weight to a child frame's weight as two independent costs?
6. How does an allocation profile differ from memory leak evidence?
7. When latency rises while CPU stays low, what data will you check next?
8. What conditions must be kept consistent to compare profiles before and after a deploy?
9. If throughput grows faster than CPU, what wrong conclusion could looking only at total CPU lead to?
10. When a profile is linked to a trace, what attribution limits do you still need to understand?
11. How will you measure profiling overhead and operational value?
12. Is a reduced hotspot after optimization enough to conclude the system is better?

Answer using a concrete incident: metrics establish scale, traces show the execution path, profiles take the investigation to stacks and code, and verification confirms whether the change improved the actual goal.
