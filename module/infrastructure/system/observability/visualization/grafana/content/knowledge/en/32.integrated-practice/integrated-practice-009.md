# Analyzing Profiles with Flame Graphs When CPU Evidence Is Needed

## Learning Objectives

After completing this lesson, learners can:

- Distinguish CPU metrics from profiling data and explain when a Flame graph is needed to find what is consuming CPU.
- Describe the workflow from CPU signals in Prometheus/Grafana to profiles collected by Pyroscope, pprof, or compatible profilers.
- Pick the right service, pod, container, profile type, and time range to avoid analyzing the wrong workload.
- Read a Flame graph: stack frames, width by sample weight, self cost, and cumulative cost.
- Distinguish CPU time from wall-clock latency, blocked time, I/O wait, and memory allocation.
- Locate hot paths, CPU-heavy functions, and the call paths reaching those functions.
- Use profile comparison/diff to compare before and after a change under equivalent conditions.
- Combine metrics, logs, traces, and profiles to build causal evidence.
- Verify sampling, symbolization, profile coverage, label scope, and data quality before concluding.
- Execute an elevated-CPU investigation workflow from detection, scoping, profile reading, testing a fix, to post-deploy verification.
- Document limitations, risks, and reproducible test evidence.

## 1. When Is a Flame Graph Needed?

Metrics tell you **where and when CPU is increasing**. A Flame graph answers **which functions are consuming CPU and via which call paths they are invoked**.

For example, a dashboard shows `checkout` service CPU jumping from 0.4 cores to 2.8 cores after a deploy. Metrics confirm consumption rose, yet cannot pinpoint which code path caused the change. A CPU profile Flame graph might reveal most samples sitting inside JSON serialization, payload compression, or repeated computation.

Flame graphs are helpful when:

- CPU usage rises abnormally and you need the hot path inside the application.
- Latency rises alongside CPU usage, suggesting CPU-bound synchronous work.
- A new release exhibits higher CPU/request than the prior release.
- One pod/instance consumes noticeably different CPU than sibling replicas.
- You need to verify whether a code optimization genuinely lowered post-deploy CPU.

CPU Flame graphs are far less useful if the issue is mainly waiting on databases, networks, locks, or queues. When CPU stays low while requests lag, inspect traces, off-CPU/block/mutex profiles, or dependency metrics instead.

## 2. Metrics and Profiles Answer Different Questions

| Signal | Answers | Example |
|---|---|---|
| CPU metric | CPU consumption over time | Service uses 2.8 CPU cores |
| CPU profile | Which call stacks received CPU samples | `serialize` function takes most samples |
| Trace | Which spans spent time in a request | 700 ms waiting on database |
| Logs | What events occurred | New deploy, retries climbing, timeout errors |
| Memory profile | Where memory is allocated/retained | Function allocating excessive objects |

A high CPU metric alone never proves a specific hot function exists. Conversely, a wide frame in a Flame graph never tells you how many total cores the service consumes. Combine signals within matching scopes.

### 2.1. CPU Cores vs. CPU Percentage

CPU usage is often expressed as CPU cores consumed. For example, 2.0 CPU cores means the workload consumes roughly two CPU cores' worth of compute over the measurement window. CPU percentage can be computed against varying quotas/limits or capacities; always document the denominator.

### 2.2. Profile Samples Are Not Direct Host CPU Percentages

Flame graphs typically display each frame's share of sample weight within the selected profile scope. A frame taking 40% of samples describes sample allocation inside that profile scope—it does not mean the entire machine is at 40% CPU.

## 3. End-to-End Investigation Workflow

~~~mermaid
flowchart TD
    A["Grafana CPU dashboard: spike or regression"] --> B["Select service / environment / pod"]
    B --> C["Cross-check deploy, traffic, and time range"]
    C --> D["Open Pyroscope / profile data source"]
    D --> E["Select CPU profile type"]
    E --> F["Read Flame graph and find hot path"]
    F --> G["Correlate logs / traces / code version"]
    G --> H["Propose and test change"]
    H --> I["Deploy to controlled environment"]
    I --> J["Compare metrics and profiles before / after"]
    J --> K{"CPU/request and latency improved?"}
    K -->|Yes| L["Record evidence and monitor"]
    K -->|No| M["Expand hypotheses / roll back if needed"]
~~~

Investigation must begin with a concrete question: which service, which pod, which window, at what traffic volume, and which release version saw CPU rise? Without narrow scoping, profiles mix disparate workloads and dilute the signal.

## 4. How Are Flame Graphs Generated?

Profilers collect samples of executing call stacks or profiler-supported runtime states. For sampling CPU profilers, the system captures call stacks periodically or on sampling events. Many stack samples aggregate into a profile, and a Flame graph visualizes the accumulated weight of each stack frame.

A typical pipeline:

1. The application or an agent collects profiles.
2. Profiles carry labels such as `service`, `environment`, `version`, `instance`.
3. Profiles ship to Pyroscope or a compatible profiling backend.
4. Grafana connects to the profile data source.
5. Operators choose profile type, labels, and time range.
6. Grafana renders a Flame graph or alternative view.

### 4.1. Ways to Collect Profiles

- **In-process instrumentation/SDK:** the application explicitly captures and pushes profiles.
- **Runtime profiler:** the language runtime or library exposes a profiling endpoint/format.
- **pprof:** a common profiling format and toolkit in Go and compatible ecosystems.
- **eBPF/system profiling:** captures stack samples at OS/process level without modifying every code line; requires compatible permissions/kernels/runtimes.
- **Agent/collector:** gathers profiles from workloads and forwards them to the backend.

Pyroscope is a continuous profiling backend commonly paired with Grafana. Agent/SDK details, eBPF support, and profile formats depend on language, runtime, kernel, and version.

### 4.2. Not Every Profile Is a CPU Profile

Profiling backends store multiple profile types such as CPU, allocations, in-use memory, goroutines, mutexes, or blocks. Picking the wrong profile type answers the wrong question.

## 5. What Does a CPU Profile Measure?

Sampling CPU profiles capture call stacks when threads/processes consume CPU according to the profiler's sampling mechanism. Sample weights generally relate to sampled CPU time, though exact interpretation depends on the profiler and profile type.

CPU profiles excel at uncovering:

- CPU-heavy compute loops.
- Serialization/deserialization.
- Repeated regex compilation or parsing.
- Compression, encryption, or hashing.
- Garbage collection CPU overhead.
- Functions called far too frequently.
- Heavy framework/runtime overhead.

### 5.1. CPU Profiles Are Not Wall-Clock Profiles

A request can take 2 seconds end-to-end while using only 30 ms of CPU and waiting 1.97 seconds on a database. A CPU Flame graph highlights where CPU samples burned; it does not necessarily explain wait time.

### 5.2. CPU Profiles Are Not Allocation Profiles

A function may allocate many objects without burning much CPU; conversely, a compute function may burn heavy CPU with minimal allocations. When suspecting memory churn, inspect allocation profiles; when suspecting retained memory, inspect in-use/heap profiles.

## 6. Defining Scope Before Opening a Profile

Record at least:

| Attribute | Example |
|---|---|
| Service | checkout-api |
| Environment | production |
| Namespace | commerce |
| Pod/instance | checkout-api-7d9f |
| Container | application |
| Version | release-2026.12.08 |
| Region/cluster | ap-southeast |
| Time range | 10:05–10:15 |
| Profile type | CPU |
| Workload | normal traffic or load test |

Actual label names depend on instrumentation. Examples here illustrate how to structure scope.

### 6.1. Never Mix Service Versions

If a profile query selects two versions simultaneously, function names may match while underlying code paths differ. Tag version/build labels and filter strictly to the release under investigation.

### 6.2. Never Mix Replicas When Hunting Outliers

Aggregating profiles across an entire service exposes shared hot paths. However, when only one pod spikes CPU, filter to that specific pod and compare it against a healthy replica.

### 6.3. Keep Labels Useful and Stable

`service`, `environment`, `version`, `namespace`, and `region` are typically helpful. Avoid high-cardinality profile labels like request ID, user ID, or raw URLs unless explicitly justified and controlled.

## 7. Cross-Checking CPU Metrics Before Inspecting Flame Graphs

With cAdvisor container CPU metrics, an illustrative query is:

~~~promql
sum by (namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      namespace="commerce",
      container!="",
      image!=""
    }[5m]
  )
)
~~~

The result generally expresses CPU cores used per container. Verify metric names and labels against your actual Prometheus pipeline.

### 7.1. CPU by Service

~~~promql
sum by (service) (
  rate(process_cpu_seconds_total{
    environment="production",
    service="checkout-api"
  }[5m])
)
~~~

This assumes the app exports process CPU counters with a `service` label. Real deployments may use different metrics/labels.

### 7.2. Comparing CPU Against Traffic

~~~promql
sum by (service) (
  rate(process_cpu_seconds_total{service="checkout-api"}[5m])
)
/
sum by (service) (
  rate(http_requests_total{service="checkout-api"}[5m])
)
~~~

This approximates CPU-seconds per request when both counters share service scope and time window. When traffic is `0`, division has no valid value. Never call this CPU percentage.

### 7.3. CPU Throttling and Limits

Evaluate CPU usage alongside quotas/limits and throttling metrics in cgroups/Kubernetes. A container can suffer severe CPU throttling even when overall node CPU looks low. Flame graphs do not replace checking throttling.

## 8. Choosing the Right Profile Type in Grafana

In the Grafana Pyroscope data source or compatible profile viewer, select:

1. The data source matching your environment/cluster.
2. Profile type = CPU.
3. Selector labels matching service/version/pod.
4. Time range matching the metric spike window.
5. Verify the query/selection returns valid profile data.

Profile types often carry technical composite names combining sample type, unit, and aggregation type. For example, CPU profiles in some pprof setups use sample types representing CPU/nanoseconds. Never hardcode one profile type string across all runtimes; select from profile types actually advertised by your backend.

### 8.1. Illustrative Selector

~~~text
{service_name="checkout-api", environment="production"}
~~~

This selector illustrates filtering profiles by labels. Actual label names and query syntax depend on your Pyroscope/plugin/version.

### 8.2. Picking the Exact Time Window

If metrics spiked from 10:05 to 10:15, inspect profiles from that exact window plus a baseline window just beforehand. Off-window profiles may reflect completely different code paths.

### 8.3. Verify Sufficient Profile Samples

Too short a profile or too light a workload captures sparse samples, letting statistical noise dominate the Flame graph. Inspect profile duration, sample count/weight, and ingestion gaps where provided by the UI.

## 9. How to Read Flame Graph Structure

Flame graphs visualize aggregated stack traces:

- Each rectangle represents a function/frame.
- Width typically scales proportionally with sample weight passing through that frame or stack.
- The vertical axis shows call stack depth.
- Stacked frames represent caller/callee relationships in the stack.
- Wide branches warrant attention first because they account for a large share of samples.

### 9.1. The Horizontal Axis Is Not a Timeline

Traditional Flame graphs are not chronological timelines. Left-to-right ordering does not mean one function executed earlier or later than another—it is simply an alphabetical or layout sorting of merged stack paths.

### 9.2. The Vertical Axis Is Call Depth

A lower frame is typically a caller/ancestor; frames stacked above are deeper callees. Read from root/caller toward the deepest leaf function according to your visualization's orientation.

### 9.3. Width Is Not Always Absolute Call Count

Width reflects aggregated sample weight. It correlates with estimated CPU time, yet cannot tell you exact invocation counts because call durations vary.

### 9.4. Colors

Colors typically differentiate frames, packages, or diff deltas depending on visualization mode. In standard Flame graphs, never assume red automatically means "hotter" or "dangerous". Read the legend/tooltip and active mode.

## 10. Self Cost vs. Cumulative Cost

These two concepts are critical when locating hot paths:

- **Self cost / self time:** CPU sample weight attributed directly to a function/frame itself, excluding work done in its descendants.
- **Cumulative / inclusive cost:** sample weight of the function together with all its descendants in the call path.

A parent function has a large cumulative cost because it invokes many children—it does not necessarily burn most CPU itself.

### 10.1. Example

| Function | Self CPU | Cumulative CPU |
|---|---|---:|
| handleCheckout | 2% | 65% |
| renderInvoice | 8% | 40% |
| encodeJSON | 22% | 25% |
| regexpCompile | 15% | 15% |

`handleCheckout` shows 65% cumulative CPU due to descendants, while its self cost is just 2%. Optimizing solely based on wide root cumulative frames risks targeting the wrong layer.

### 10.2. Finding Functions Directly Consuming CPU

Look for frames with high self cost, then inspect ancestors to see why they are called. A high-self-cost function inside a branch triggered only for one feature points straight to a targeted feature optimization.

### 10.3. Never Sum Parent and Child Cumulative Costs

A parent's cumulative cost already includes its descendants. Adding parent and child cumulative values double-counts CPU weight.

## 11. Finding Hot Paths Step by Step

1. Select the CPU profile for the right service and time range.
2. Scan the overview for the widest branches.
3. Identify functions with high self cost.
4. Zoom into that branch to examine the full call path.
5. Read callers/ancestors to locate the entry point.
6. Check whether the function sits in app code, a framework, or runtime internals.
7. Inspect source file/line if symbolization provides them.
8. Cross-check the running build/version.
9. Compare against a baseline profile or healthy replica.
10. Formulate a testable hypothesis—never conclude solely from one frame.

### 11.1. Prioritize Both Share and Total CPU

A function taking 50% of a profile when the service burns 0.1 cores matters far less than one taking 15% when burning 30 cores. Combine profile percentages with total CPU cores and CPU per request.

### 11.2. Check Across Replicas

If a frame is wide across all replicas, it is likely a shared code hot path. If isolated to a single pod, inspect traffic imbalance, noisy neighbors, configuration differences, or skewed input data.

## 12. Flame Graph Example: Post-Deploy CPU Regression

Suppose the dashboard shows:

- Checkout CPU jumped from 0.5 to 2.5 cores.
- Request rate rose slightly—nowhere near enough to explain the CPU jump.
- p95 latency rose.
- The spike started immediately after version `v2.8.1`.

The CPU profile of the new release shows the `validatePayload` branch widened sharply; self cost of `regexp.Compile` jumped visibly. Source review reveals the regex is compiled inside every single request.

### 12.1. Hypothesis

Repeated regex compilation burns unnecessary CPU. Pre-compiling the regex outside the request path should cut CPU/request.

### 12.2. Illustrative Go Code Change

~~~go
func validCode(value string) bool {
    re := regexp.MustCompile("^[A-Z]{3}-[0-9]{6}$")
    return re.MatchString(value)
}
~~~

After:

~~~go
var codePattern = regexp.MustCompile("^[A-Z]{3}-[0-9]{6}$")

func validCode(value string) bool {
    return codePattern.MatchString(value)
}
~~~

This is an illustrative example, valid only when the regex is constant and concurrency-safe. In practice, benchmark correctness, allocations, and CPU under equivalent workloads.

### 12.3. Verification

- Did CPU cores and CPU/request drop?
- Did p95 latency improve?
- Did the new profile shrink `regexp` compilation self cost?
- Did error rates and validation behavior stay intact?
- Did memory/startup behavior avoid regressions?

Never declare victory merely because the new Flame graph looks differently colored or shaped.

## 13. Comparing Before and After Profiles

Profile comparison/diff highlights frames that grew or shrank across two time ranges or datasets, depending on backend/Grafana features.

### 13.1. Conditions for a Fair Comparison

- Same service and profile type.
- Equivalent workload class and traffic mix.
- Same duration or explicit normalization.
- Same environment/region and replica scope.
- Exact before/after versions identified.
- Exclude sparse profiles or mid-deploy transition windows.

### 13.2. Compare CPU per Request

If post-deploy traffic doubled, total CPU rises even if CPU/request improved. Pair CPU metrics with request rate to normalize rather than comparing raw Flame graph widths alone.

### 13.3. Reading Diff Views

Diff views use colors/values to depict relative weight increases or decreases. Always check the UI legend and calculation mode—never assume red/green means the exact same thing in every UI.

### 13.4. Check Both Regressions and Trade-Offs

Cutting CPU can increase allocations or retained heap memory. Whenever optimizing CPU, re-check memory, GC, latency, and error rates.

## 14. CPU Profiles vs. Other Profile Types

| Profile Type | Question | When to Use |
|---|---|---|
| CPU | Which call stacks consume CPU samples? | High CPU usage |
| Alloc objects/bytes | Which functions churn allocations? | Allocation churn |
| In-use/heap | Which memory remains retained? | Suspected memory growth/leak |
| Goroutines/threads | Where is concurrent work parked/running? | Goroutine/thread buildup |
| Mutex | Where are lock waits happening? | Lock contention |
| Block/off-CPU | Where do threads/goroutines block? | Low CPU yet high latency |

Exact profile type names vary across runtimes and profilers. Not every profile type exists in every language.

### 14.1. Pick by Symptom

- High CPU: start with CPU profile.
- Rising memory: check allocation and in-use/heap profiles.
- Growing goroutines: check goroutine profile.
- Lock contention: check mutex/block profiles.
- Slow requests with low CPU: inspect traces and block/off-CPU profiles.

### 14.2. Never Use CPU Flame Graphs to Explain All Latency

If a request spends 900 ms waiting on a database and 20 ms on CPU, CPU profiles only explain tiny compute overhead—not the 900 ms wait. Use traces for database spans and dependency metrics.

## 15. Symbolization: Are Function Names Trustworthy?

Flame graphs are only actionable when stack frames resolve cleanly. Symbolization translates raw addresses/stack records into readable function names and optionally file/line info.

### 15.1. Symbolization Prerequisites

- Binary/build matches the running profile.
- Debug symbols or symbol tables are available.
- Build ID/version tracked and matched accurately.
- Runtime/language profiler supports the stack format.
- Compiler inlining and optimizations understood properly.

### 15.2. Inlined Functions

Compilers inline functions, omitting intermediate frames relative to source code. Function/line attribution shifts depending on build flags.

### 15.3. Stripped Binaries

If debug symbols are stripped without separate symbol artifacts uploaded, Flame graphs render raw hex addresses or incomplete names. Archive build symbol artifacts securely per policy.

### 15.4. Never Read Source from the Wrong Version

Identical function names can have completely different implementations across releases. Match the profile's exact build/version to the corresponding source commit.

## 16. Sampling, Reliability, and Limitations

Sampling profiling is statistical. Profiles estimate CPU distribution well, yet are not exhaustive traces of every instruction or function call.

### 16.1. Profile Too Short

Sparse samples can make an incidental function appear artificially wide. Collect longer profiles or repeat across equivalent workloads to check stability.

### 16.2. Profile Too Long

Overly long ranges blend changing traffic mixes, deploy versions, and incident phases, diluting transient spike hot paths.

### 16.3. Sampling Bias

Sampling intervals, profiler implementation, runtime safepoints, OS scheduling, and aggregation can bias profiles. Treat profiles as statistical evidence paired with metrics and benchmarks.

### 16.4. Verify Coverage

Confirm target pods/containers are actually profiled, ingestion timestamps exist without gaps, and profile labels align with metric labels. A profile missing a key replica cannot represent the whole service.

## 17. Correlating Flame Graphs with Metrics

Metrics pinpoint when and where to open profiles.

### 17.1. CPU Cores

CPU cores show aggregate consumption. Profiles show relative sample breakdown inside the profiled scope.

### 17.2. CPU Throttling

If container CPU throttling rises, inspect CPU limits, quotas, and node contention. Flame graphs reveal what ran while scheduled, not directly time lost waiting throttled.

### 17.3. CPU per Request

Rising CPU/request signals a code regression even if total CPU stays flat during a traffic dip. Pair request rate and CPU counters over the same time window.

### 17.4. Correlate by Time Range

Match profile windows to metric spikes. If the profile UI displays a different timezone or time granularity, verify timestamps before comparing.

## 18. Correlating with Logs

Logs add event context:

- Deploy/version rollouts.
- Feature flag toggles.
- Rising retries or validation errors.
- Batch job starts.
- Payload size shifts.
- Dependency errors.

### 18.1. Use Logs to Anchor Milestones

Find deploy or config-change logs marking when the CPU spike began, then filter profiles by that matching version and window.

### 18.2. Logs Do Not Prove Hot Functions

Logs confirm an endpoint saw heavy calls or retries, yet cannot identify which function burned CPU. Flame graphs and benchmarks supply that proof.

### 18.3. Keep Sensitive Payloads Out of Profile Labels

Use stable labels such as service/version/namespace. Never attach raw request bodies, access tokens, or user identifiers to profile metadata.

## 19. Correlating with Traces

Traces identify slow requests/spans and code paths/dependencies. Profiles reveal where CPU burned inside processes.

### 19.1. Trace Time Is Not CPU Time

A 1-second span may consist of 800 ms waiting on a DB plus 200 ms CPU work. CPU profiles reflect only the compute portion—never compare both numbers as identical quantities.

### 19.2. Match Service and Version

Align service, environment, version, and time range across traces and profiles. Trace IDs can help navigate if span-profiling integration is configured, though profiles typically represent aggregated windows/labels.

### 19.3. From Slow Spans to Profiles

When multiple slow `checkout-api` spans coincide with rising CPU, filter profiles to that service/pod. When requests lag with low CPU, focus on dependency spans instead.

### 19.4. Correlation Is Not Causation

Simultaneous CPU spikes and slow traces may share a root cause or merely coincide. Verify hot paths, traffic volume, deployments, and controlled experiments.

## 20. Integrated Investigation Case Study

**Hypothetical scenario:** after deploying `v2.8.1`, `checkout` API CPU and p95 latency jump.

| Signal | Before Deploy | After Deploy |
|---|---|---:|
| CPU cores | 0.6 | 2.4 |
| Request rate | 450 req/s | 480 req/s |
| p95 latency | 180 ms | 420 ms |
| 5xx rate | 0.2% | 0.3% |

CPU rose far faster than traffic. Profile comparison reveals surging self CPU in regex compilation and JSON normalization. Logs show `v2.8.1` enabled a new validation path. Traces confirm validation spans grew on the CPU side while database spans barely moved.

### 20.1. Hypothesis

The new validation path compiles regexes and normalizes payloads repeatedly per request.

### 20.2. Required Evidence

- Metrics confirm CPU/request jumped at stable traffic scope.
- CPU profile shows rising self cost in the suspected functions.
- Source code at that version confirms the hot path runs more often.
- Logs/deploy annotations pinpoint rollout timing.
- Traces confirm app validation grew while dependency wait stayed flat.

### 20.3. Experiment

Optimize regex compilation/normalization on a test branch; run equivalent load tests with matching request mix, comparing CPU/request, p95, allocations, and errors.

### 20.4. Bounded Conclusion

If the fresh profile shrinks the hot path and metrics improve under matching load, evidence supports the hypothesis. Continue monitoring production post-deploy and inspect other profile types if memory/GC shift.

## 21. When Flame Graphs Do Not Answer the Question

| Symptom | What to Inspect Instead |
|---|---|
| Low CPU, high latency | Distributed traces, block/off-CPU, dependency metrics |
| High CPU, empty profile | Profiler coverage, permissions, ingestion, profile type |
| Flame graph full of runtime/kernel frames | eBPF/runtime symbols, profiler scope, build symbols |
| Unreadable function names | Symbolization, build ID, debug symbols |
| Only one pod slow | Pod-specific profile, traffic skew, node contention |
| Profile swings wildly between captures | Sampling noise, unstable workload, window too short |
| Total CPU up while CPU/request flat | Traffic growth or concurrency shift |
| CPU/request up while total CPU flat | Traffic drop or payload/load mix shift |
| Memory up, normal CPU profile | Allocation/in-use heap profiles |
| High lock waits, low CPU | Mutex/block profiles |

## 22. Profiler Performance and Overhead

Profilers consume CPU, memory, network, and storage. Continuous profiling targets low overhead, yet actual impact depends on runtime, sample rate, enabled profile types, agents, and workloads.

### 22.1. Measure Overhead

- Compare CPU/memory metrics with profiling enabled vs. disabled in lab.
- Monitor agent/collector resource usage.
- Verify sampling frequency and upload intervals.
- Monitor ingestion lag and dropped profiles.
- Avoid running overlapping profilers simultaneously without measuring impact.

### 22.2. Collect Only Needed Profile Types

Do not enable every profile type at highest frequency without need. Continuous CPU profiling is often practical; heap/mutex/block profiling may need tailored settings per runtime.

### 22.3. Cap Cardinality and Retention

High-cardinality profile labels raise storage/index/query costs. Set retention to match investigation needs and data policies.

## 23. Security and Sensitive Data in Profiles

Profiles expose function names, package paths, module names, runtime symbols, and labels. Custom labels can inadvertently embed application metadata.

### 23.1. Never Write Secrets into Labels

Avoid tokens, passwords, raw URLs with sensitive query params, emails, user IDs, or request payloads.

### 23.2. Access Control for Profile Data

Profiles expose architecture and internal code paths. Restrict access by service/team/environment, enforce backend/data source authorization, and audit usage as supported.

### 23.3. Symbol Artifacts

Binaries and debug symbols contain internal details. Store and distribute them per security policy; never expose profile/debug endpoints on untrusted networks.

### 23.4. pprof Endpoints

If apps expose `pprof`/debug endpoints, restrict network access and require authentication by design. Never leave profiling endpoints public just for Grafana or ad hoc access.

## 24. Grafana Operational Workflow

1. Open the service dashboard and confirm the CPU spike.
2. Select `environment`, `service`, `namespace`, and `pod`.
3. Record version, request rate, CPU cores, throttling, and time range.
4. Open the profile data source / Explore per your integration.
5. Pick the runtime's CPU profile type.
6. Set labels and time range matching the incident.
7. Verify profile sample count/coverage.
8. Open the Flame graph.
9. Inspect wide branches, self cost, and cumulative cost.
10. Zoom into the hot path, recording function/stack/version.
11. Check logs for deploy/config/event markers.
12. Check traces to separate CPU work from dependency waits.
13. Compare against a baseline or healthy replica.
14. Write a testable hypothesis and experiment plan.
15. Post-change, compare CPU/request, latency, errors, and profiles.
16. Document conclusion, evidence, and unverified gaps.

## 25. Local Profiling Practice with Go pprof

Go provides `net/http/pprof` and `go tool pprof`. In a lab, capture a CPU profile from a secured local endpoint:

~~~bash
go tool pprof -http=127.0.0.1:8081 \
  'http://127.0.0.1:6060/debug/pprof/profile?seconds=30'
~~~

This example runs in a local/lab environment. Endpoints and ports depend on the app; run only where pprof and access controls are properly configured. Never expose debug endpoints publicly.

### 25.1. Viewing Top Functions

~~~bash
go tool pprof -top cpu.prof
~~~

Text `-top` output highlights self vs. cumulative CPU quickly before opening visual graphs.

### 25.2. Reading via UI

~~~bash
go tool pprof -http=127.0.0.1:8081 cpu.prof
~~~

The pprof web UI offers graph and flame-like views depending on tool version. This works as a standalone lab method; production pipelines typically ship continuous profiles to Pyroscope for querying inside Grafana.

## 26. Integrated Hands-On Lab

**Objective:** starting from a simulated CPU spike, isolate the hot path via profiling, propose a hypothesis, and prove a fix cuts CPU without breaking behavior.

**Prerequisites:** lab Grafana with metrics dashboard; Pyroscope or compatible profile data source; test app exposing CPU profiles (e.g., Go pprof or supported SDK/agent); synthetic logs/traces if available. Never inject load on production or access unauthorized debug endpoints.

### Part A — Generate Detection Signal

1. Set up CPU metrics by service/pod and request rate.
2. Build dashboard panels showing CPU cores, CPU/request, and p95 latency.
3. Record baseline time range under normal workload.
4. Run controlled test load triggering a CPU spike.
5. Verify metrics jump and note exact pod/version.

### Part B — Collect and Read Profile

6. Confirm the profiler is active and profiles are ingesting.
7. Pick the right CPU profile type.
8. Filter by service, environment, version, and pod.
9. Set time range matching the spike.
10. Check sample count/coverage.
11. Open the Flame graph and identify wide branches.
12. Compare self cost vs. cumulative cost.
13. Record the hot function, caller path, and build version.

### Part C — Correlate Signals

14. Check logs to pinpoint deploy/config events.
15. Check traces to separate app processing from dependency waits.
16. Confirm CPU spike is not merely proportional to higher request rate.
17. Check throttling/CPU limits and sibling replicas.
18. Write a testable root-cause hypothesis.

### Part D — Optimize and Compare

19. Apply a small optimization in the test app.
20. Run identical workload/request mixes before and after.
21. Compare CPU cores, CPU/request, p95, errors, and allocations.
22. Compare before/after profiles using identical profile type and scope.
23. Verify the hot path shrank without creating a new bottleneck.
24. Record remaining trade-offs or limitations.

### Acceptance Table

| Criterion | Evidence | Outcome |
|---|---|---|
| CPU signal | CPU cores and request rate in same window | PASS / FAIL / NOT TESTED |
| Scope | Service/pod/version identified | PASS / FAIL / NOT TESTED |
| Profile ingestion | Profile data exists for incident window | PASS / FAIL / NOT TESTED |
| Profile type | Accurate CPU profile selected | PASS / FAIL / NOT TESTED |
| Coverage | No unexpected missing pods/profiles | PASS / FAIL / NOT TESTED |
| Flame graph | Width/stack/self/cumulative read cleanly | PASS / FAIL / NOT TESTED |
| Hot path | Function and caller path backed by evidence | PASS / FAIL / NOT TESTED |
| Logs/traces | Deploy and dependency context correlated | PASS / FAIL / NOT TESTED |
| Hypothesis | Testable via controlled experiment | PASS / FAIL / NOT TESTED |
| Before/after | Equivalent workload and time window | PASS / FAIL / NOT TESTED |
| Correctness | No error/behavior regressions | PASS / FAIL / NOT TESTED |
| Overhead/security | Profiler scope and access verified | PASS / FAIL / NOT TESTED |

## 27. Self-Assessment Questions

### Question 1

CPU usage jumps from 0.5 to 2.5 cores. What does a Flame graph tell you that metrics cannot?

**Hint:** How CPU samples distribute across call stacks and function hot paths.

### Question 2

Does a frame spanning 40% width mean the entire machine uses 40% CPU?

**Hint:** No. It reflects sample share/weight within the profile scope.

### Question 3

Why isn't high cumulative cost enough to conclude a function burns heavy CPU itself?

**Hint:** Cumulative cost includes descendants; inspect self cost.

### Question 4

Can a CPU Flame graph explain a request waiting 900 ms on a database?

**Hint:** Not completely; CPU profiles record on-CPU work, while traces show dependency waits.

### Question 5

Why avoid comparing before/after profiles across different traffic mixes and durations?

**Hint:** Different workloads/sample populations shift relative shares without proving optimization.

### Question 6

Why can a profile with very few samples mislead you?

**Hint:** Sampling noise and brief windows can make an incidental function look artificially wide.

### Question 7

If function names render as hex addresses, what should you check?

**Hint:** Symbolization, binary/build ID, and debug symbols.

### Question 8

How does a CPU profile differ from an allocation profile?

**Hint:** CPU profiles show where CPU samples burned; allocation profiles show where allocations occurred.

### Question 9

If only a single pod has high CPU, which profile should you inspect first?

**Hint:** A profile filtered to that exact pod/version, compared against a healthy replica.

### Question 10

After an optimization, the Flame graph looks cleaner yet CPU/request hasn't dropped. Can you declare success?

**Hint:** No. Check metrics/benchmarks along with profile scope, traffic, and sample weights.

## 28. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Flame graphs instead of CPU metrics | No view of total CPU impact | Combine CPU cores and CPU/request |
| Picking wrong profile type | Answers wrong question | Pick CPU/heap/mutex per symptom |
| Mixing multiple versions | Blends incompatible hot paths | Filter by build/version |
| Aggregating all pods when one is an outlier | Dilutes signal | Filter outlier pod and compare replicas |
| Treating width as call count | Misinterprets sample weights | Read sample weights and tooltips |
| Treating horizontal axis as timeline | Misreads execution order | Remember Flame graphs are not timelines |
| Reading only cumulative cost | Optimizes the caller instead of bottleneck | Inspect self cost |
| Adding parent + child cumulative costs | Double-counts CPU | Understand inclusive cost |
| Assuming red always means hot | Misreads visualization | Check legend and diff mode |
| Using CPU profiles to hunt I/O waits | Misses latency bottleneck | Use traces/block/off-CPU profiles |
| Profile too short | Sampling noise | Lengthen duration / repeat captures |
| Profile too long | Blends workloads/deploy phases | Narrow time range |
| Symbolizing against wrong version | Misreads source lines | Match build ID and artifacts |
| Profile missing replicas | Unrepresentative conclusions | Verify coverage |
| Comparing unequal before/after traffic | Unfair diff | Match workload or normalize CPU/request |
| Ignoring CPU throttling | Misses quota contention | Inspect cgroup/Kubernetes metrics |
| Exposing `pprof` publicly | Information disclosure / attack surface | Lock down endpoint and network |
| Putting request/user IDs in labels | Cardinality and privacy risk | Use stable bounded labels |
| Skipping profiler overhead checks | Unplanned resource load | Benchmark profiler in lab |
| Concluding from one frame alone | Lacks causal proof | Corroborate metrics/logs/traces and test |

## 29. Pre-Conclusion Investigation Checklist

- [ ] CPU metric increase confirmed with clear unit/denominator.
- [ ] Service, environment, pod, container, and version identified.
- [ ] Request rate/traffic mix cross-checked.
- [ ] CPU throttling/limits checked where relevant.
- [ ] Profile type is CPU.
- [ ] Profile time range matches incident window.
- [ ] Profile ingestion and coverage verified.
- [ ] Sample count/weight sufficient for interpretation.
- [ ] Flame graph read accurately for width and stack depth.
- [ ] Self cost and cumulative cost distinguished.
- [ ] Hot function and caller path documented.
- [ ] Source/build ID/symbolization match running version.
- [ ] Logs identify related deploy/config/events.
- [ ] Traces separate app CPU work from dependency waits.
- [ ] Profile comparisons use equivalent scope/workload.
- [ ] CPU/request and latency measured before/after.
- [ ] Correctness, errors, and memory trade-offs checked.
- [ ] Profiler overhead and data access reviewed.
- [ ] Zero secrets/PII in labels or profile metadata.
- [ ] Conclusions state evidence and clear limitations.

## 30. References

- [Grafana Pyroscope documentation](https://grafana.com/docs/pyroscope/latest/) — continuous profiling, data sources, and profile analysis.
- [Grafana Pyroscope: View and analyze profile data](https://grafana.com/docs/pyroscope/latest/view-and-analyze-profile-data/) — inspecting and investigating profiles.
- [Grafana: Pyroscope data source](https://grafana.com/docs/grafana/latest/datasources/grafana-pyroscope-data-source/) — connecting profile data in Grafana.
- [Grafana Pyroscope: Profile types](https://grafana.com/docs/pyroscope/latest/configure-server/about-profile-types/) — profile types and sample types.
- [Go diagnostics](https://go.dev/doc/diagnostics) — profiling and diagnosing Go applications.
- [Go net/http/pprof](https://pkg.go.dev/net/http/pprof) — pprof endpoint in Go.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, aggregations, and metric query functions.
- [OpenTelemetry: Profiling](https://opentelemetry.io/docs/specs/semconv/profiles/) — profiling semantic conventions where supported.

Menu names, profile types, selector labels, diff behavior, and integrations vary across Grafana/Pyroscope versions, runtimes, and profilers. Queries, metrics, and function names in this lesson are illustrative examples; verify actual schemas and versions before applying to production.

## 31. Key Takeaways

**Metrics tell you where and when CPU rose; CPU Flame graphs tell you which call stacks burned those samples.** Start with CPU cores, CPU/request, traffic, and time range; then filter to the exact service, pod, version, and CPU profile type. Read widths by sample weight, separate self cost from cumulative cost, and trace the hot path to a verifiable function.

Flame graphs are not timelines, do not directly show host CPU percentages, and cannot explain every form of latency. When requests wait on dependencies, inspect traces; when memory climbs, inspect allocation/in-use profiles; when locks/blocks occur, pick the matching profile type. Before/after comparisons require equal workloads, scope, and durations alongside checks on CPU/request, latency, errors, and profiler overhead.

A solid investigation links **metric spike → profile hot path → logs/traces and code version → hypothesis → controlled experiment → post-change metrics/profiles**. Document sample coverage, symbolization, comparison conditions, and limitations. Flame graphs offer strong evidence of CPU allocation when captured properly, yet root cause is confirmed only after your hypothesis passes a controlled test.
