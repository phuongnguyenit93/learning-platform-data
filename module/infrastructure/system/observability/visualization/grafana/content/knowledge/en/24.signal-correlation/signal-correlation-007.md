# Distinguishing Profile Flame Graphs from Trace Timelines

## 1. Two Different Views of the Same System

In the **Signal Correlation** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, operators often need to combine metrics from Prometheus, logs from Loki, traces from Tempo, and profiles from Grafana Pyroscope or a compatible profiling source. These signals may all describe a slow service, yet they answer different questions.

A **profile Flame graph** groups execution samples by call stack to show which functions account for CPU, memory allocation, lock contention, or whichever resource is profiled. A branch's width represents the sample weight of that stack; the horizontal axis is arranged for readability and **is not a time axis**.

A **trace timeline** (trace waterfall) displays the spans of a distributed operation by start time and duration. The horizontal axis represents time; branches represent parent-child relationships or operation structure. It helps identify where a request waited, which service called which, and what sat on the request's execution path.

Both visualizations can appear in the same investigation workflow, yet neither replaces the other. A 5-minute aggregated profile can identify the top CPU-consuming function in a service; a single request's trace shows which spans that request traversed and where elapsed time went. Without an appropriate linking mechanism, you cannot infer that a service-wide profile explains a single isolated trace.

**After this lesson, learners can:**

1. Explain profiles, samples, call stacks, flame graphs, traces, spans, and waterfalls.
2. Read width, depth, self time, and inclusive time on a flame graph according to the selected profile type.
3. Read start time, duration, parent-child, span kind, and parallel branches on a trace timeline.
4. Choose the right tool for questions about CPU/memory contention versus single-request latency.
5. Correlate metrics, logs, traces, and profiles by service, environment, time range, exemplars, trace IDs, or span profiles when supported by the system.
6. Distinguish correlational evidence from causal proof; avoid drawing conclusions from a profile population different from the trace under investigation.
7. Build reproducible dashboard/Explore workflows and clearly document data limitations.

> **Visual reading principle:** Flame graphs answer “which call stacks concentrate execution samples?”; trace waterfalls answer “which spans did this operation traverse and how long did they take?”

## 2. Profiles, Samples, and Traces: Foundational Data Models

### 2.1. Profiles Are Sampled Data About Execution Activity

Profilers collect samples from a process or runtime over a period of time. Each sample can record the call stack at sampling time along with a weight and metadata such as service, process, thread, container, version, or profile type.

Profiles are usually aggregated over many samples rather than recording every function call. This keeps profiling overhead lower than tracing every fine-grained operation, which also means profiles are **statistical estimates**. A function absent from a profile does not prove it never ran; it may simply not have been sampled during the observation window.

Common profile types:

| Profile Type | Primary Question | Common Interpretation of Weight |
| --- | --- | --- |
| CPU | Which code consumes CPU? | CPU samples or sampled CPU time |
| Wall time | Which code/stack accounts for elapsed time? | Wall-clock samples, profiler-dependent |
| Allocations | Which code creates many objects/bytes? | Allocated object count or bytes |
| In-use memory / heap | Which code retains memory? | Live objects/bytes at profile time |
| Mutex / lock | Which stacks wait on or hold locks? | Contention duration or waiting sample count |
| Block | Which stacks block while waiting? | Blocked duration/sample count |
| Goroutine/thread | How many execution contexts exist and where are they? | Stack count or profiled state |

Profile type names and units depend on language, runtime, profiler, exporter, and datasource. Before reading a flame graph, confirm the selected **profile type and sample unit**.

### 2.2. A Sample Is a Weighted Observation

A CPU profiler samples periodically. If a stack appears in many samples, its accumulated weight is larger. Illustrative example:

| Stack | CPU Samples | Share of 1,000 Samples |
| --- | ---: | ---: |
| checkout.handle → json.decode | 400 | 40% |
| checkout.handle → cache.lookup | 250 | 25% |
| checkout.handle → db.serialize | 150 | 15% |
| checkout.handle → other | 200 | 20% |
| **Total** | **1,000** | **100%** |

This table describes sample shares in the chosen profile. It does not directly mean 40% of every request ran `json.decode`, nor does it mean requests spent 40% of wall-clock latency in that function.

### 2.3. Traces Are Data About a Specific Operation

A trace groups spans belonging to the same distributed operation. Each span typically includes:

- Trace ID and span ID.
- Parent span ID or span links.
- Operation name, service/resource attributes, and span kind.
- Start timestamp, end timestamp, and duration.
- Status, events, and attributes.
- Context propagated across HTTP, gRPC, messaging, or process boundaries.

A trace can describe a request, job, or asynchronous operation. One request can have many spans; span count does not equal request count. Traces do not necessarily record every internal function call inside a process.

### 2.4. Profiles and Traces Have Different Populations

Profiles may aggregate samples across an entire process, service, or label group over a time range. A trace typically represents a single instrumented operation that survived sampling and ingestion.

Even when profiles and traces share the same service and time window:

- A profile can contain activity from thousands of requests; a trace is a single request.
- A CPU profile can omit I/O wait time; trace span duration includes waiting time.
- Traces may be sampled; profiles also sample on their own schedule.
- A memory allocation profile does not directly explain the CPU time of a span.
- Profiles and traces may use different clocks, labels, sampling policies, and retentions.

Therefore, use profiles to form hypotheses about code hotspots, then use traces/logs/metrics to verify specific requests; do not automatically treat the two datasets as the same population.

## 3. Reading Profile Flame Graphs

### 3.1. Stack Structure and Width

Flame graphs typically display call stacks as stacked rectangles:

- **Vertical axis:** depth of the call stack; a callee frame appears below or above its caller depending on display orientation.
- **Width:** accumulated weight of samples belonging to that stack/frame for the profile type.
- **Horizontal branch:** samples sharing the corresponding call path or frame.
- **Parent frame:** can include weights of child frames (inclusive value).
- **Child frame:** shows the contribution of a specific sub-branch.
- **Color:** usually differentiates frames/branches or follows a palette; unless the UI/legend explicitly states otherwise, do not assume red means error or warm colors mean high CPU.

Flame graphs arrange branches using layout algorithms to group call paths, so left/right position **does not indicate which function executed earlier or later**.

### 3.2. Self Value and Inclusive Value

Suppose a profile has the stack:

~~~text
checkout.handle          inclusive 100 ms-samples
├── json.decode          inclusive  40 ms-samples
│   └── parser.next      self       25 ms-samples
└── db.serialize         inclusive  30 ms-samples
~~~

- **Inclusive value** of `checkout.handle` includes weights from descendants.
- **Self value** of a frame is the weight attributed directly to that frame, excluding descendants per profile/query semantics.
- Inclusive values across nested frames must not be summed as independent parts because the same sample would be double-counted across stack levels.

A frame with a large inclusive value may simply be a high-level caller wrapping lots of work. To find where resources are directly spent, inspect self values or drill down into descendants using your tool.

### 3.3. Reading Percentages and Units

If a profile has 1,000 CPU samples and one frame accounts for 400 samples, its share is 40% in that selected profile. Still, verify:

- Is the selected profile CPU, wall, alloc, or in-use memory?
- Are total samples normalized by time or process count?
- When comparing two time ranges, do duration, service scope, labels, and profile type match?
- Are values sample counts, bytes, nanoseconds, or percentages?
- Is the flame graph displaying absolute values or relative percentages?

A frame 40% wide in a CPU profile does not mean overall host CPU usage is 40%. It means that frame accounts for 40% of the selected profile's weight under the current calculation.

### 3.4. Flame Graphs Change with Profile Type

The same call path may be wide in a CPU profile yet narrow in an allocation profile. For instance, `json.decode` may consume CPU while `cache.copy` creates heavy allocations. Switching profile types changes what width represents.

Do not use generic titles like “Top functions” without the profile type. State clearly:

- Checkout CPU profile — last 5m.
- Checkout allocated bytes — last 15m.
- Checkout in-use heap — snapshot.
- Checkout mutex contention — last 10m.

### 3.5. What Do Flame Graphs Show and Not Show?

**Can show:**

- Which call paths carry high profile weight.
- Which frames have high self/inclusive values.
- Which branches increased in share between two comparable profiles.
- Hotspots by service, process, version, or profile labels.

**Do not inherently show:**

- How many milliseconds a specific request spent in that frame.
- Chronological execution order between two branches.
- Whether the function caused a business error.
- Whether a specific span called that frame without trace/profile correlation.
- Whether all traffic shares the same call stack as sampled profiles.

## 4. Reading Trace Timelines (Waterfalls)

### 4.1. Time Axis and Span Duration

Trace waterfalls order spans by relationship and time:

- **Horizontal axis:** timestamp or elapsed time relative to trace start.
- **Span width:** duration from start to end.
- **Span position:** start timestamp.
- **Nesting:** usually represents parent-child relationships.
- **Parallel branches:** multiple spans may execute concurrently.
- **Gaps:** intervals with no visible span; may be waiting, uninstrumented code, sampling/drops, or missing data.

Unlike flame graphs, waterfalls are time representations. If an `inventory.reserve` span takes 80 ms, that is the elapsed duration of the instrumented operation; it is not necessarily 80 ms of CPU time. The span may spend most of that time waiting on network, locks, queues, or databases.

### 4.2. Parent Duration Does Not Equal Sum of Child Durations

Example:

~~~text
API GET /checkout                 240 ms
├── auth.validate                  12 ms
├── inventory.reserve CLIENT       80 ms
│   └── inventory SERVER           65 ms
└── orders.insert CLIENT            90 ms
    └── PostgreSQL operation        72 ms
~~~

The 240 ms parent span encompasses child spans as well as uninstrumented gaps. If inventory and orders run in parallel, do not add 80 + 90 + 12 to derive total duration; overlaps cause the sum of child durations to differ from wall-clock elapsed time. If they run sequentially, the critical path differs. Read actual timestamps and nesting.

### 4.3. Span Kind and Service Boundaries

An RPC may create a client span on the caller and a server span on the callee. These two spans represent two sides of the same call, linked as parent-child with the same trace ID if context propagation works. They do not share the same span ID.

Database, messaging, and internal spans carry distinct kinds/attributes. One service may instrument server spans without client spans, or vice versa. A missing span alone does not prove an operation never occurred.

### 4.4. What Do Waterfalls Show and Not Show?

**Can show:**

- Which recorded spans a specific request/operation passed through.
- When each span started/ended and its duration.
- Nested calls, parallel branches, errors, and attributes.
- Which segments had high latency in the selected trace.

**Do not inherently show:**

- Which internal functions consumed CPU inside a span.
- Whether all requests in the service follow the same path as this trace.
- Whether gaps are definitely idle CPU time.
- Whether a long span is caused by slow code inside that span; it may be waiting on downstream calls.
- Whether the trace is complete if parent/child spans or events were sampled/dropped.

## 5. Direct Comparison: Flame Graphs vs. Trace Waterfalls

| Criterion | Profile Flame Graph | Trace Waterfall |
| --- | --- | --- |
| Data unit | Samples and call stacks | Traces and spans |
| Typical scope | Process/service or profile label group over time range | A single request/job/operation or searched trace set |
| Horizontal axis | Call stack layout, does not represent time | Start time and duration |
| Vertical axis | Stack frame depth | Span relationships/nesting |
| Width | Sample weight per profile type | Span duration |
| I/O wait time | Only shown if profiler/profile type captures it | Usually included in span elapsed duration |
| CPU hotspots | Well suited when using CPU profiles | Does not directly identify CPU-consuming functions |
| Single-request latency | Insufficient without correlation | Well suited |
| Representativeness | Statistical across profile population | A trace may be a sampled instance |
| Typical question | Which function consumes CPU/alloc/lock contention? | Which service/span made the request slow? |
| Interpretation risk | Mistaking width for time or host-wide CPU | Mistaking span duration for CPU time or one trace for all traffic |

### 5.1. Example Where Two Findings Are Both True

Suppose a 5-minute CPU profile shows `json.decode` accounts for 35% of checkout CPU samples. In the same window, a checkout trace takes 1.8 seconds and its database span takes 1.2 seconds.

Both observations are consistent:

- The profile shows `json.decode` is a CPU hotspot in the profiled population.
- The trace shows this specific request mostly waited on the database in elapsed time.
- Optimizing `json.decode` may lower overall CPU yet might not speed up this 1.2-second request.
- Operation-correlated profiles/traces are needed to test whether this request spent significant CPU inside `json.decode`.

### 5.2. Do Not Convert Flame Graph Percentages into Span Milliseconds

Do not take a frame accounting for 30% of a CPU profile and multiply by a 500 ms span duration to conclude the frame used 150 ms of CPU. The two numbers may differ in population, time basis, sample weighting, process scope, and time window. Conversion is only valid if data and measurement methods are designed for quantitative correlation; never assume dashboards provide this out of the box.

## 6. Choosing Visualizations by Investigation Question

| Operational Question | Priority Signal | Rationale |
| --- | --- | --- |
| Service CPU rose after deploy; which function is hot? | CPU profile + Flame graph | View call stacks with high CPU sample weight |
| Memory allocation spiked; what code allocates objects? | Allocation profile | View stacks creating allocations |
| Where is heap retaining memory? | In-use heap profile | Separate allocation rate from retained memory |
| Which service slowed p95/p99 for a specific request? | Trace waterfall | Reveals spans and elapsed durations |
| Which downstream caused a request timeout? | Trace + logs | Identifies error spans and related logs |
| Many requests slow without clear code hotspot? | Metrics → profile → trace | Move from aggregate symptom to code and request |
| Lock contention rising? | Mutex/block profile + trace | Profile locates waiting stacks; trace shows affected requests |
| Queue backlog growing? | Metrics + messaging traces + logs | Metrics measure backlog, traces follow operations, logs explain errors |
| Wide frame exists yet latency did not improve? | Profile comparison + trace | CPU hotspot may not sit on the critical path |
| Flame graph lacks frames for the service? | Check profile scope/labels/retention | Wrong process, profile type, or time range may be selected |

**Selection rule:** need to know *what resource code consumes* → open profiles; need to know *where a request spent time* → open traces. When unsure of the cause, start from metrics to select service and time range.

## 7. Correlating Metrics, Profiles, Traces, and Logs

### 7.1. Metrics Locate Anomaly Timing and Scope

Metrics are typically the first signal detecting issues at service/cluster scale:

- Request rate and error ratio indicate throughput/failures.
- Histogram quantiles indicate latency distributions.
- CPU utilization, CPU seconds/second, and throttling indicate compute pressure.
- Memory, allocation rate, garbage collection, and queue depth indicate runtime pressure.
- Collector/exporter metrics verify whether the telemetry pipeline is dropping data.

PromQL example of CPU time rate by service:

~~~promql
sum by (service) (
  rate(process_cpu_seconds_total[$__rate_interval])
)
~~~

This is CPU seconds/second summed by service if metrics and labels match. Values can exceed 1 when summing multiple cores/processes; do not assume it equals host-wide CPU percentage.

Example p95 from classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket[$__rate_interval])
  )
)
~~~

Verify actual metric names, labels, histogram types, and units in the live system.

### 7.2. Metrics → Profiles

When metrics show CPU or allocation increasing:

1. Select the exact service, environment, deployment/version, and time range.
2. Open Profiles/Explore profiles or the Grafana Pyroscope datasource per deployed UI.
3. Choose the matching profile type: CPU, alloc, in-use heap, mutex, or block.
4. Apply selectors for service/environment/version; verify actual labels.
5. Inspect Flame graph, self/inclusive values, and sample units.
6. If differential profiles are available, compare two equivalent periods before/after deploy or change.
7. Document the profile population and selected time window.

Do not compare a 5-minute profile of one pod with a 1-hour profile of the whole cluster and conclude code caused frame share shifts. Scope, traffic mix, replica count, and sample units must be comparable.

### 7.3. Metrics → Traces via Exemplars

Exemplars can attach a metric observation to a trace ID. When Prometheus instrumentation/exporters and Grafana datasources support exemplars, operators can jump from an anomalous metric point to a related trace.

Workflow:

1. Verify the metric emits and stores exemplars.
2. Confirm exemplars carry valid trace IDs.
3. Confirm Prometheus datasource and Tempo datasource links are configured.
4. Click an exemplar in panel/Explore to open the trace.
5. Verify trace ID, service, environment, and timestamp before analyzing the waterfall.

Not every metric sample carries an exemplar. Exemplars may be capped, sampled, or absent depending on instrumentation/configuration. Lack of exemplars does not mean lack of traces.

### 7.4. Traces → Profiles When Span Profiles Are Supported

Some Grafana versions/integrations provide links from traces/spans to profiles via Tempo and Pyroscope or span profiles/trace-to-profiles mechanisms. Availability depends on version, datasource configuration, profile labels, and correlation fields.

When supported:

- Select the trace or span to investigate.
- Use the integrated profile link/action in the trace view.
- Verify the profile shares the service/process, timing, and profile type.
- Check whether the profile actually carries trace/span context or is merely an aggregate profile near that time.
- Read the Flame graph to find resource-consuming stacks.

If profiles are only stored by service and time range without trace/span correlation, time-based links only open profiles near that moment. They **do not prove** the profile contains only activity from the selected trace.

### 7.5. Logs ↔ Traces via Trace ID

Loki logs can include trace IDs if the application writes trace context to structured logs. Grafana can configure derived fields/data links to open traces from log lines. Conversely, trace span details can include log links if datasource mappings are set up.

LogQL example filtering checkout timeouts:

~~~logql
{service_name="checkout"} |= "timeout"
~~~

If logs contain a `trace_id` field, verify parsers/derived fields to link to Tempo. Do not automatically join logs and traces purely by timestamp; multiple requests can log within the same millisecond.

### 7.6. Correlation Matrix

| From | To | Good Linking Key | Limitation |
| --- | --- | --- | --- |
| Metric | Trace | Exemplar trace ID | Not every metric point has an exemplar |
| Log | Trace | `trace_id`/`span_id` in structured log | Logs may lack context or be sampled |
| Trace | Profile | trace/span-aware profile link or labels | Time/service match alone does not prove same request |
| Profile | Trace | trace ID/span ID if profile retains correlation metadata | Aggregate profiles lack per-request IDs |
| Metric | Profile | Service, environment, version, time range, profile type | Time-window correlation is approximate scope only |
| Trace | Log | `trace_id`/`span_id`, derived fields | Requires logs retaining same context and permissions |

### 7.7. Standardize Metadata Before Linking

Datasources should use consistent conventions for:

- Service name.
- Environment/cluster/namespace.
- Deployment version or build ID.
- Region/zone when needed.
- Trace ID/span ID in logs/exemplars/profiles if supported.
- Timestamps/timezones and retention.
- Tenant/datasource permissions.

Do not assume `service`, `service_name`, and `service.name` are identical fields. Verify actual resource attributes, Prometheus labels, Loki stream labels, and Pyroscope labels. Mismatched mappings send links to the wrong service or return empty profiles.

## 8. Workflow for Reading Flame Graphs and Traces in Grafana

### 8.1. Reading Profiles in Profiles/Explore Profiles

Tab/UI names vary across Grafana versions and plugins. With Grafana Pyroscope or compatible profiling datasources, the workflow typically includes:

1. Select the profiling datasource.
2. Select profile type, e.g., CPU.
3. Select application/service label and required filters.
4. Select a time range matching metrics/incident.
5. Select Flame graph view.
6. Inspect wide frames, self/inclusive values, and stack descendants.
7. Drill down into suspect frames; inspect function/module/file/line if symbolization exists.
8. Compare against a baseline window profile if available.
9. Save query, labels, profile type, and time range for reproducibility.

If the flame graph only shows addresses or unresolved symbols, check symbolization/debug symbols, build IDs, and corresponding artifacts. Do not assume an unresolved frame belongs to a specific application function.

### 8.2. Reading Traces in Explore

1. Open Explore, select the Tempo datasource.
2. Search by trace ID or TraceQL/service/time range.
3. Open the trace and identify the root span.
4. Read the waterfall by start/end/duration.
5. Select long or ERROR spans to inspect attributes/events/links.
6. Compare client spans with downstream server spans.
7. Open logs by trace ID if derived fields exist.
8. Open related profiles via span profiles/trace-to-profiles if supported.
9. Note missing segments, sampling, and query timestamp.

### 8.3. A Summary Dashboard Should Group Panels by Question

| Dashboard Area | Suggested Panels | Goal |
| --- | --- | --- |
| Service health | Request rate, error ratio, p95/p99 | Identify incident start time and scope |
| Resources | CPU, memory, throttling, queues | Identify pressured resource type |
| Code hotspots | Profile flame graph or profile drilldown link | Locate high-weight stacks |
| Request path | Trace waterfall or exemplar links | Identify spans/critical path |
| Evidence | Loki logs by service/trace ID | Read specific errors and context |
| Correlation | Exemplars, trace-to-profile, derived fields | Navigate across signals |

Do not force a single dashboard panel to display both a flame graph and a waterfall as if they were two layers of the same chart. Place them side by side or build data links/drilldowns passing consistent time ranges and labels.

## 9. Comparing Profiles Over Time Without Drawing False Conclusions

### 9.1. Differential Flame Graphs

Differential profiles compare two profile sets, typically to spot frames/stacks that gained or lost weight between baseline and candidate. Colors/direction depend on UI; read legends and units instead of assuming colors mean the same thing across plugins.

A valid comparison requires:

- Identical profile type and sample unit.
- Identical service/process scope or valid normalization.
- Comparable time windows in duration and traffic pattern.
- Identical labels/filters except the dimension under test.
- Identical instrumentation and symbolization conditions.
- Accounting for deployment version, replica count, and traffic volume.

If the candidate profile had double the traffic, total samples can double even if per-request cost stayed constant. When comparing efficiency, consider normalized/per-request values or matching traffic mixes if supported.

### 9.2. Trace Comparison

Two traces can be compared by matching route, service version, status, payload class, or business conditions. Remember each trace is a single operation and may have been sampled. One fast trace and one slow trace are not enough to prove a release caused a regression; you need metrics and a representative set of traces.

### 9.3. Three Layers of Evidence

- **Metrics:** did the issue occur at service scale, and during which window?
- **Profiles:** across the profiled population, which stacks consumed the resource in question?
- **Traces:** which specific operations were slow/failed, and where did span time go?

A strong hypothesis connects all three while explicitly stating limitations. For example: “Checkout CPU rate rose after deploy; CPU profile for the same service/version shows `json.decode` share increased; several slow traces show long `checkout.handle` spans. We must confirm whether profiles correlate to those traces or have representative coverage before concluding `json.decode` caused the latency.”

## 10. Investigating an Incident with Both Profiles and Traces

### 10.1. Scenario: Checkout Slow After Deploy

Suppose dashboards show request rate nearly flat, p95 latency rose from 250 ms to 900 ms, checkout CPU time rate increased, several traces have long root spans, and database spans account for much of the elapsed time. Meanwhile, the new version's CPU profile shows `json.decode` carrying a higher sample share than baseline.

These facts can all be true yet remain insufficient to blame `json.decode` for the entire latency regression. Separate three hypotheses:

1. **CPU-bound:** new code consumes more CPU, forcing requests to wait for CPU.
2. **I/O-bound:** requests wait on database/network; the CPU hotspot may be a concurrent issue not on the trace's critical path.
3. **Mixed:** higher CPU demand increases queueing while downstream is also slow; both contribute to latency.

### 10.2. Investigation Procedure

1. **Scope with metrics.** Pick service, environment, deployment/version, and time range. Compare request rate, error ratio, p95/p99, CPU, throttling, memory, and queue depth.
2. **Pick the right profile type.** If CPU rose, open CPU profile; if memory rose, open allocation or in-use heap. Never use an allocation flame graph to explain a CPU spike.
3. **Compare baseline and candidate.** Keep duration, service scope, profile type, labels, and traffic mix as close as possible. Record replica count and version.
4. **Read flame graphs.** Identify frames with high inclusive and self values. Drill down to verify whether weight sits in descendants or in the frame itself.
5. **Select suitable traces.** Use exemplars, trace IDs from logs, or TraceQL to find slow requests in the exact service/version/time range.
6. **Read waterfalls.** Identify long spans, critical paths, sequential/parallel calls, status, and downstream dependencies.
7. **Open correlated profiles if supported.** If only service/time-range profiles exist, state clearly that this is a profile population near the trace time, not proven to be that exact request's call stack.
8. **Cross-check logs.** Use trace ID/request ID to find timeouts, retries, exceptions, and deployment info.
9. **Test hypotheses with controlled changes.** Compare profiles/metrics/traces before and after a small change under comparable load.
10. **Document conclusions by evidence level.** Separate observations, inferences, and unverified facts.

### 10.3. Example of a Conclusion with Clear Boundaries

**Evidence:** checkout CPU rate rose 25% after deploy; CPU profile for the same service/version shows `json.decode` self samples rose from 8% to 22%; p95 increased; sample traces show longer database client spans than baseline.

**Hypothesis:** `json.decode` increased checkout CPU demand, while database latency also contributed to prolonging certain requests.

**Not yet proven:** that `json.decode` directly caused long database spans; aggregate profiles do not attach CPU samples to individual traces. Span-profile correlation or controlled tests are needed to prove per-request impact.

## 11. Common Pitfalls

| Misconception | Why It Is Wrong | Accurate Reading |
| --- | --- | --- |
| A 40% wide flame graph frame means the function took 40% of a request's time | Width is sample weight per profile type, not a span timeline | Check profile type, sample unit, and population |
| Flame graph horizontal axis is time | Flame graphs arrange call stacks by layout | Only trace waterfalls represent time on the horizontal axis |
| The widest frame is always the optimization target | It may be a parent with high inclusive value and low self value | Drill down and check self/inclusive |
| CPU profiles explain total wall-clock latency | CPU profiles may omit I/O wait time | Read trace span durations and matching profile types |
| A long span means internal functions burned CPU the whole time | Duration includes waiting and elapsed time | Use CPU profiles to find CPU hotspots |
| Parent span duration equals sum of child durations | Children can overlap and parents have uninstrumented intervals | Inspect start/end and concurrency |
| Trace waterfalls capture every function call | Traces only contain instrumented and stored spans | Use profiles for stack-level detail |
| One trace represents all requests | Traces may be sampled and request mixes vary | Use metrics and representative trace sets |
| A profile in the same service/time range must belong to the open trace | Profiles may aggregate many requests/processes | Treat only as scope correlation unless trace-aware linked |
| No exemplar means no traces | Exemplars do not attach to every metric sample | Look up trace IDs in logs or search by other criteria |
| Unresolved symbols in flame graph mean code didn't run | Symbolization/debug symbols may be missing | Check build IDs and symbol files |
| Low CPU profile means a healthy service | It may be I/O-bound, throttled, queued, or lacking samples | Cross-check latency, saturation, throughput, and traces |

## 12. Lab A — Reading Flame Graphs by Sample Weight

### 12.1. Hypothetical Profile

A checkout CPU profile has 1,000 samples. The Flame graph interprets inclusive/self sample counts:

| Frame | Inclusive Samples | Self Samples |
| --- | ---: | ---: |
| checkout.handle | 1,000 | 200 |
| json.decode | 300 | 100 |
| parser.next | 200 | 200 |
| cache.lookup | 200 | 200 |
| db.serialize | 100 | 100 |
| other | 200 | 200 |
| **Total self samples across leaves/root** | — | **1,000** |

Child branches total 800 inclusive samples; root has 200 self samples, giving a total population of 1,000 samples. Do not sum all inclusive values, as that double-counts samples across parent/child frames.

### 12.2. Tasks

1. Which frame has the largest inclusive value?
2. How many self samples and inclusive samples does `json.decode` have?
3. If `json.decode` rises from 300 to 450 inclusive samples in a candidate profile of 1,000 samples, how does its share change?
4. Can we conclude each request spends 45% of its time in `json.decode`?
5. If switching profile type to allocation, can we reuse the exact CPU sample interpretation?
6. Why must we compare identical service scope, time range, and traffic mix?

### 12.3. Suggested Answers

- `checkout.handle` is the root with 1,000 inclusive samples; it encompasses all branches.
- `json.decode` has 100 self samples and 300 inclusive samples; `parser.next` is a descendant with 200 samples.
- The candidate has 450/1,000 = 45% inclusive weight for the `json.decode` branch in that hypothetical profile.
- We cannot conclude 45% per request or 45% wall-clock duration. Profiles are population samples, not per-request timelines.
- Allocation profiles have different sample units; read bytes/objects rather than CPU sample percentages.
- Differing scope/traffic mix/replica counts can alter total samples and shares even when code is unchanged.

**Pass criteria:** explains inclusive/self, avoids double-counting nested frames, and does not treat width as milliseconds.

## 13. Lab B — Reading Trace Waterfalls and Linking Profiles

### 13.1. Hypothetical Trace

A checkout request has the following timeline:

~~~text
API GET /checkout SERVER          0 ms --------------------------- 500 ms
  auth.validate                  0 ms -- 15 ms
  pricing CLIENT                20 ms ------ 90 ms
  inventory CLIENT             100 ms ------------ 220 ms
    inventory SERVER           105 ms ---------- 205 ms
  orders CLIENT                240 ms ---------------- 430 ms
    PostgreSQL operation       260 ms -------------- 410 ms
~~~

Over the same window, checkout's CPU profile shows `json.decode` taking 35% of CPU samples. The profile is aggregated by service and lacks `trace_id`/`span_id` labels.

### 13.2. Tasks

1. Identify which span has the longest duration in the trace.
2. Estimate intervals in the root span not covered by listed child spans.
3. Are client and server spans the exact same span?
4. Can we attribute the 35% CPU samples to the request above?
5. Can we conclude the long database span was caused by `json.decode`?
6. List ways to gather further evidence from logs, metrics, and profiles.
7. If Grafana provides span profiles, what must be verified before trusting that the Flame graph directly relates to the span?

### 13.3. Suggested Answers

- Root span lasts 500 ms; among listed child spans, `orders CLIENT` lasts 190 ms, database operation 150 ms, and `inventory CLIENT` 120 ms.
- Root gaps include 15–20 ms, 90–100 ms, 220–240 ms, 430–500 ms, and other intervals unrecorded by instrumentation. These are not automatically idle CPU.
- Client span and server span are two distinct spans on opposite sides of an RPC; they may share a trace ID while having different span IDs.
- We cannot assign the 35% CPU samples to this request because the aggregate profile has no trace/span correlation.
- We cannot conclude `json.decode` caused database latency from two separate charts.
- Use exemplars/trace IDs, logs by request ID, database latency metrics, profiles for the exact service/version, and span-profile links if configured.
- Verify profile type, service/process, time range, trace/span identity, sampling, and how the integration constructs links. If it only matches service/time, conclude it as time-window correlation.

**Pass criteria:** distinguishes elapsed duration from CPU samples, avoids inferring causal relationships merely from concurrent charts, and requires metadata for accurate correlation.

## 14. Checklist Before Sharing Dashboards or Incident Conclusions

- [ ] Titles/descriptions clearly state whether they show a profile flame graph or trace waterfall.
- [ ] Profile type and sample unit are stated explicitly: CPU, wall, alloc, in-use heap, mutex, block, etc.
- [ ] Flame graphs are read by stack depth and sample weight; the horizontal axis is not treated as time.
- [ ] Self and inclusive values are inspected; parent/child frames are not double-counted.
- [ ] Trace waterfalls are read by start/end/duration and parent-child; gaps are not assumed idle.
- [ ] Span duration is not confused with CPU time.
- [ ] Profiles and traces match in service, environment, version, time range, and scope.
- [ ] Differential profiles use comparable profile types, labels, windows, and traffic mixes.
- [ ] Frame shares are not directly converted into span milliseconds.
- [ ] Exemplars contain trace IDs and link to the right Tempo datasource if used.
- [ ] Logs contain trace/request IDs and working derived fields/data links if used.
- [ ] Trace-to-profile/span profiles are trusted only once correlation fields/identities are verified.
- [ ] If matched only by service/time range, dashboards state it is scope-level correlation, not a per-request link.
- [ ] Sampling/retention/late arrival and profile coverage are documented.
- [ ] Symbolization/build IDs match running binaries.
- [ ] Datasource/tenant permissions and labels do not expose out-of-scope data.
- [ ] Conclusions separate observations, hypotheses, verified causes, and unknowns.
- [ ] Queries, filters, profile types, time ranges, and versions are reproducible.

**Conclusion:** Profile flame graphs show which call stacks hold weight for the profiled resource type; trace waterfalls show how an operation's spans unfold in time and duration. Start from metrics to pick service/time range, use profiles to find code hotspots, use traces to understand request paths, and link logs/exemplars/span profiles when true correlation keys exist. **Do not turn sample weight into elapsed time, do not turn span duration into CPU time, and do not turn service/time correlation into causation.**

## 15. Official References

- Grafana — Profiles and profiling: https://grafana.com/docs/grafana/latest/explore/profiles/
- Grafana Pyroscope — Documentation: https://grafana.com/docs/pyroscope/latest/
- Grafana Pyroscope — Profile types and flame graphs: https://grafana.com/docs/pyroscope/latest/view-and-analyze-profile-data/
- Grafana — Flame graph visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/flame-graph/
- Grafana Tempo — Traces and TraceQL: https://grafana.com/docs/tempo/latest/
- Grafana — Configure Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — Exemplars: https://grafana.com/docs/grafana/latest/fundamentals/exemplars/
- OpenTelemetry — Traces concepts: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry — Context propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/

Menu names, profile types, profile-to-trace integrations, and data link configurations vary across Grafana, Pyroscope, Tempo, and plugin versions. When deploying, consult documentation for your exact version and verify profile types, labels, trace IDs, datasource UIDs, and permissions. Do not claim a profile is linked to a span if the system only filters by service and time range.
