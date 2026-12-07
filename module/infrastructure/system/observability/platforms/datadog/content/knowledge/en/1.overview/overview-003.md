# Metrics, Logs, Traces, Profiles, and Change Events

A slow payment request can leave multiple trails: a rising latency chart, a log line reporting a timeout, a trace showing a prolonged database query, a profile showing CPU time concentrated in data encryption, and an event recording a newly deployed version. These signals describe the same system yet answer different questions.

Within the scope of learning Datadog to observe infrastructure and applications, what matters is choosing the right signal for each question, recognizing its limitations, and connecting signals into an evidence-based investigation. Collecting massive amounts of data does not automatically produce good observability; data must have shared context, sufficient quality, and be kept at an appropriate cost.

## 1. Five signal types and their roles

| Signal | Typical unit of information | Questions typically answered | Limits to keep in mind |
| --- | --- | --- | --- |
| Metrics | Numerical values over time, tagged with classification dimensions | Is the system healthy or degrading? What is the magnitude and scope of impact? | Aggregated data usually does not retain full details of individual requests |
| Logs | Records of an action, state, or error at a point in time | What happened in this request or component? | May lack context, contain too much noise, or omit logging in the branch under investigation |
| Traces | Chains of spans with parent-child or linked relationships | Which components did a unit of work traverse and where did time go? | Depends on instrumentation, context propagation, and sampling strategy |
| Profiles | Execution samples grouped by function or call stack | Inside the process, which code consumes resources or time? | Reflects only the resources, runtime, and time interval actually observed by the profiler |
| Change events | Records of deployments, configuration, resource scaling, or operational changes | Did any change occur near the time the system began behaving differently? | Coincidence in time does not prove causality |

A common investigative flow to remember is:

> Metrics detect symptoms; traces locate the path; logs explain the specific situation; profiles drill into execution; change events provide operational context.

This is a coordination pattern, not a mandatory sequence. A log-based alert can be the starting point. A high-risk change can be a reason to proactively open a dashboard before an alert fires.

In Datadog, signals are typically worked with through capabilities such as Metrics, Log Management, APM, Continuous Profiler, dashboards, and event or deployment views. Being able to pivot from one view to another depends on enabled integrations, data, and configuration—not merely on residing within the same product.

## 2. Metrics: describing state and trends numerically

### 2.1. A metric is meaningful with sufficient context

A data point can be visualized as follows:

```text
metric: shop.checkout.requests
value: 420
interval: 60 seconds
unit: request
labels/tags:
  env:prod
  service:checkout-api
  region:ap-southeast-1
  outcome:success
```

The data point indicates there were 420 successful requests during the described collection interval. It is not equivalent to "420 requests per second." The unit, aggregation interval, and how the metric is submitted determine how the value is interpreted.

The metric name describes the quantity; tags create slices for comparison. An overall latency metric may not reveal a problem, whereas splitting by service, region, or version may show one cohort degrading. Conversely, adding every detail into tags can generate excessive time series.

### 2.2. Distinguishing metric types

| Metric type | Meaning | Example | Notes when reading |
| --- | --- | --- | --- |
| Gauge | Value at the time of observation | Memory usage, open connections | Whether sum or average makes sense depends on the quantity |
| Count | Number of occurrences in an interval | Request count, error count, completed jobs | Must know the counting interval and how data is submitted |
| Rate | Occurrences per unit of time | Requests/sec, bytes/sec | Do not divide by time again if the value is already a rate |
| Value distribution | Set of observations of a quantity | Request latency, payload size | Percentiles can be used to see the tail of the distribution |

In Datadog, there are metric types and aggregation mechanisms such as histograms and distributions. When using them, verify the aggregation scope and query capabilities of the selected data type. Do not assume two charts both labeled "p95" are computed over the exact same set of observations.

Suppose there are 100 requests: 95 requests take 100 ms, while 5 requests take 5 seconds. The average is 345 ms. Looking only at the average can hide a very slow experience for a group of users. Percentiles like p95 or p99 help observe the tail, yet they must still be read alongside throughput and sample size.

**Do not average the p95 values of individual hosts and call that the system-wide p95.** The percentile of a combined set must be computed from appropriate distribution information. Similarly, a system-wide error rate must be derived from total errors and total requests within the same scope, rather than an unweighted average of rates across hosts carrying different traffic volumes.

```text
error_ratio = failed_requests / total_requests
error_percent = error_ratio × 100
```

When building charts or alerts, both numerator and denominator must share the same time window, environment, request definition, and service scope. If there are zero requests, explicitly define how a zero denominator is handled instead of treating the result as a 0% error rate.

### 2.3. What are metrics suited for?

Typical groups of questions include:

- Is traffic rising or falling, when did it start, and where?
- Do error rates and latency exceed acceptable levels?
- Are CPU, memory, I/O, connections, or queues approaching limits?
- Does a new version differ from the previous version?
- Does the impact appear across multiple services or only one deployment region?

Metrics are usually a good starting point for dashboards, trend tracking, and alerts. However, a rising CPU chart only indicates a symptom. It does not yet reveal which function consumes CPU, which request triggers it, or which change caused the state.

### 2.4. Frequency and aggregation can change the story

A 10-second spike of errors can be smoothed out when viewed as a 5-minute average. Maximum values highlight peaks but do not show the duration of impact. Sum works for counts over an interval, yet is generally inappropriate for summing percentages across independent hosts.

When reading a widget, check all of the following:

1. Filtered tag scope.
2. Quantity and unit being displayed.
3. Aggregation across series.
4. Time aggregation and window width.
5. Meaning of data gaps.

Missing data points can mean lost collection, a stopped component, no activity occurring, or the metric not being emitted during that interval. It does not automatically mean the value is 0.

## 3. Logs: recording details of a situation

### 3.1. Structured logs enable querying and correlation

A plain text line like `checkout failed` tells you an error occurred, but is not enough to investigate. Structured logs can preserve required attributes consistently:

```json
{
  "timestamp": "2026-11-29T03:12:10.450Z",
  "level": "ERROR",
  "service": "checkout-api",
  "env": "prod",
  "version": "2026.11.29.1",
  "message": "Payment authorization timed out",
  "operation": "authorize_payment",
  "duration_ms": 2100,
  "dependency": "payment-gateway",
  "error_type": "UpstreamTimeout",
  "request_id": "req-example-42"
}
```

This is an example of log content design, not an automatic configuration guaranteeing Datadog recognizes every field. Ingestion and parsing pipelines must properly interpret the timestamp, severity level, service, and related attributes.

In Datadog, filtering logs by service, environment, version, or error attributes is meaningful once the data has been parsed properly. A field present inside a JSON string that has not been parsed as intended may not behave as a searchable, groupable, or correlatable attribute as operators expect.

### 3.2. Log levels should reflect operational action

- `DEBUG`: diagnostic details, typically high volume.
- `INFO`: valuable operational milestones, such as job completion or significant state changes.
- `WARN`: abnormal or degraded conditions where the operation may still complete.
- `ERROR`: a failed operation requiring information to understand and address.

If every retry attempt is logged as `ERROR`, alerts may reflect transient errors that recovered. If only the final failure is logged while discarding earlier causes, the investigation may lack evidence. Logging policies must align on operation lifecycles, retries, and what errors mean to users.

### 3.3. Connecting logs to traces

Logs often hold error messages, return codes, business state, and stack traces. To go from a trace to the exact log, the application must inject trace context into logs and the pipeline must recognize the correlation fields. With proper integration, Datadog can use trace and span identifiers to build cross-navigation links.

Points to verify include:

- The log is written within the right request or task context.
- The logging library receives context from the tracer.
- Field names, representations, and ID formats are compatible with the integration in use.
- Service and environment metadata are consistent between logs and traces.
- Related traces or logs remain within retention and access scope.

An application-generated `request_id` is useful for internal tracing, but it does not automatically become a trace ID. Do not arbitrarily transform or truncate IDs just to make two fields look alike.

### 3.4. Limits of log evidence

Not finding a log does not prove an operation did not happen. That branch might not log, the log level may be filtered, the agent or transport may have issues, timestamps may be wrong, data may not have arrived yet, or search filters may not match.

Log volume can also rise because logging changed without a corresponding change in real traffic. Therefore, log line counts should only be used as a proxy for request counts when there is a clear convention and known edge cases that generate extra or missing lines.

Avoid logging passwords, tokens, secret keys, payment payloads, or unnecessary personal data. Detailed identifiers may be needed for investigations, but must be chosen intentionally, access-controlled, and governed by data retention policies.

## 4. Traces: following a unit of work across components

### 4.1. What are traces and spans?

A trace describes the execution of a monitored request or job. A trace consists of spans. Each span typically represents an operation with a start time, duration, attributes, and relationships with other spans.

```text
Trace: one POST /checkout call
└─ checkout-api: handle request
   ├─ validate cart
   ├─ call inventory-api
   │  └─ query inventory
   ├─ call payment-gateway
   └─ write order
      └─ database query
```

A distributed trace can cross multiple processes and services. To preserve linkage, context must be propagated over HTTP, RPC, queues, or other communication mechanisms using methods suitable for the libraries and protocols in use.

For asynchronous processing, background tasks may not fit inside the lifetime of the initial request. Parent-child or linked relationships between units of work should reflect execution semantics rather than forcing every task into a synchronous chain.

### 4.2. Reading traces to locate time

In APM, a trace can help answer:

- Which service is the slow request in?
- How much time do database or external service calls take?
- Are there retries, repeated calls, or too many small calls?
- Where did the error originate and which layers did it propagate through?
- Do missing spans leave a blind spot in an important segment of the path?

Do not simply sum the durations of all spans to infer total latency. A parent span may include the duration of child spans; multiple child spans may also run in parallel. What impacts completion time depends on the execution path and operations blocking the result.

For example, two parallel calls taking 300 ms and 500 ms usually do not make the request wait 800 ms in total just because the two numbers add up to 800. You must read start times, end times, and waiting dependencies between operations.

### 4.3. Instrumentation determines what can be seen

Automatic instrumentation can generate spans for supported libraries and frameworks. Custom spans can clarify business logic segments that default instrumentation does not expose, such as pricing calculations, data aggregation, or waiting on an internal resource.

However, a 3-second wrapper span only reveals that the segment took 3 seconds. Without internal details, you cannot conclude whether the cause is CPU, locks, I/O, or a downstream service.

Choose stable operation and resource names. For example, the route `/orders/{order_id}` is more general than `/orders/983724`. Order identifiers can serve as investigative attributes per data policy, but should not turn every request into a brand-new resource name.

### 4.4. Trace sampling and interpretation

Tracing can generate large data volumes. Systems may apply sampling or selection mechanisms to ingest, index, or retain traces. Specific mechanisms depend on configuration and collection paths.

Operational consequences to keep in mind:

- Not seeing a trace for a request is insufficient to conclude the request did not exist.
- A few slow traces illustrate a scenario, but do not tell what percentage of requests are affected.
- Error rates calculated from retained traces may be skewed if the trace set prioritizes retaining errors or slow requests.
- Metrics generated from tracing and trace lists may be computed at different processing stages; check the data source before reconciling counts.

Use appropriate metrics to gauge impact scale; use representative traces to understand execution paths. These two roles complement each other.

## 5. Profiles: looking inside process activity

### 5.1. What do profiles observe?

A profiler collects execution samples over a period of time and aggregates them by function or call stack. Depending on the runtime, collector, and configuration, data may relate to CPU, wall-clock time, memory allocations, lock contention, or other resource types.

Datadog Continuous Profiler enables observing profiles over time for supported environments and runtimes. Do not assume every language supports the same profile types or that all profile types are enabled by default.

Profiles can answer questions such as:

- Which functions consumed most CPU during the incident window?
- Which code allocated large amounts of memory?
- Did a change increase data serialization or copying?
- Which stacks concentrated the observed execution time?

### 5.2. Understanding flame graphs

Flame graphs typically represent aggregated call stacks. Width represents sample weight or the metric being viewed; height represents stack depth. It is usually not a left-to-right timeline.

A wide block alone does not mean that function is slow per single call. It could be called very frequently, or include work done by child functions. When reading, distinguish inclusive cost (including callees) from self cost (belonging strictly to that function).

Suppose a CPU profile shows most samples under the stack:

```text
handleCheckout
  └─ buildResponse
     └─ serializeLargeObject
        └─ encodeString
```

This is notable CPU evidence for response construction within the observed dataset. It is not sufficient to conclude that the entire request latency comes from this segment, because the request could also spend substantial time waiting on an external service.

### 5.3. CPU time and wait time are different

A request taking 2 seconds while using only 30 ms of CPU may mostly be waiting. A CPU profile in that case may not expose the primary cause of latency. Traces can help detect prolonged dependency calls; wall-clock or wait-time profile types can provide additional help if supported by the runtime and configuration.

Conversely, a trace showing only a long processing span may not pinpoint the CPU-intensive function inside. Profiles can supply that exact layer of detail.

When Datadog and instrumentation support linking traces to profiles, you can narrow down from an operation to relevant execution activity. Verify the linkage scope: a service's profile over a whole interval is not automatically the profile of a single request alone.

### 5.4. Using profiles for controlled comparisons

Before-and-after comparisons require selecting intervals with comparable traffic, request types, and resources. If traffic doubles, higher total CPU does not prove each request costs more CPU. You may need to compare CPU per unit of work, request-type ratios, and latency.

Sampling-based profiles have their own resolution and error margins. Very short or rare functions may appear infrequently. Do not treat a single profile snapshot as a complete record of every execution.

## 6. Change events: placing data in operational context

Notable changes include:

- Deploying an application version or rolling back a version.
- Changing configuration, feature flags, or resource limits.
- Scaling up or down the number of instances, pods, or workers.
- Infrastructure, network, or dependency changes.
- Maintenance tasks and operational actions that may affect the system.

In Datadog, this information can come from integrations, deployment systems, or appropriate event-submission mechanisms. They help place change markers next to metrics, logs, and traces during investigations. A change only appears if the corresponding data feed has been set up.

### 6.1. What does a useful change record need?

| Attribute | Purpose |
| --- | --- |
| Start and end times, if available | Distinguish deployment duration from when impact occurred |
| Service and environment | Identify the exact scope of the change |
| Version or change identifier | Compare before and after, correlate with application data |
| Change type | Distinguish deploy, config, scale, and maintenance |
| Actor or executing system | Trace back to the workflow that triggered the change |
| Outcome and reference link | Inspect details, confirm success or failure |

Avoid sending only a "deploy completed" message lacking service, environment, and version. When multiple teams deploy concurrently, such a message is hard to correlate with affected data.

### 6.2. Time correlation is a starting point

If latency increases immediately after a deployment, the deployment is a hypothesis worth testing. Additional evidence must be gathered:

1. Did latency begin changing after the new version actually started receiving traffic?
2. Does the cohort running the new version differ from the cohort running the old version?
3. Does the impact match the service and functionality that changed?
4. Were there concurrent changes in traffic, databases, or external services?
5. Do results after a rollback or controlled test align with the hypothesis?

Even when a rollback restores the system, read the context carefully: traffic might also have dropped or a dependency might have just recovered. The confidence of a conclusion should match the evidence.

## 7. Shared context connects all five signals

### 7.1. Standardizing service, environment, and version

Datadog uses unified tagging with `service`, `env`, and `version` keys to support data correlation. A consistent convention might be:

```text
service:checkout-api
env:prod
version:2026.11.29.1
```

Other dimensions such as region, cluster, or team can be added as needed. Choose conventions compatible with the integrations in use and apply them consistently across signals.

If metrics use `service:checkout-api` while logs use `service:checkout`, investigators may filter the wrong data or lose correlation links. If `version` is assigned a random value on every startup, comparing across deployment versions also becomes meaningless.

Not every signal carries full context. A host-level infrastructure metric may serve multiple services; a system log may not belong to any request. Assign service only when that relationship has a solid basis, avoiding false associations.

### 7.2. Clocks and timestamps must be sufficiently reliable

Processes may use different time zones or suffer clock skew. The time data is created, the time it is received by the agent, and the time it becomes searchable do not necessarily coincide.

Distinguish event timestamps from ingestion timestamps. When correlating signals, select the same time range and expand the window in a controlled manner if transport lag exists. For incidents requiring exact ordering, check time synchronization and how the pipeline parses timestamps.

A deployment at 10:00 and an error at 09:59 might not have occurred in that actual order if the two sources have clock skew. Do not use small time offsets to conclude causality without verifying time quality.

### 7.3. A practical correlation model

```mermaid
flowchart TD
    M[Metrics: latency and error rate] --> T[Traces: path and slow operations]
    T --> L[Logs: errors and operation context]
    T --> P[Profiles: in-process execution]
    E[Change events: deploy, config, scale] --> M
    E --> T
    C[Shared context: service, env, version, time] --> M
    C --> L
    C --> T
    C --> P
    C --> E
```

Arrows depict investigative direction and context sharing; they do not imply every link is generated automatically. Links to a specific request still require appropriate identifiers and instrumentation.

## 8. Investigation example: slow checkout after deployment

Suppose the operations team notices customers are taking much longer to complete checkout. The data below is an illustrative scenario.

### Step 1: Confirm symptoms and scope with metrics

Over the past 10 minutes, checkout p95 rose from about 400 ms to 2.5 seconds. Traffic is nearly unchanged; the error rate increased slightly. Filter by environment to confirm this is `prod`, then compare by region and version.

The new version shows noticeably higher latency, though you should not yet conclude the new code caused it. Check request counts and traffic distribution across each group, avoiding comparing a group with a few requests against one with thousands of requests.

### Step 2: Cross-check change events

A deployment event shows the new version began receiving traffic right before latency increased. The event provides a marker and scope to narrow the investigation window. This is contextual evidence, not proof of the failure mechanism.

### Step 3: Inspect representative traces

Several slow traces show the `payment-gateway` call span is prolonged, while database queries remain near normal levels. Continue inspecting more traces and request groups to determine whether this pattern repeats or is an isolated case.

If a span contains retries, total time may come from multiple sequential attempts. Read the relationship and timing of each operation before attributing all latency to a single call.

### Step 4: Use logs to understand specific conditions

From the trace context, search logs for the same request. Logs show a timeout on the first call and success on the retry. Cross-check against version, timeout settings, and call target to form a hypothesis: a connection or retry configuration change increased wait times.

The count of timeout logs can exceed the count of final failed requests because retries recovered. Therefore, do not use timeout log counts directly as the user-facing failure rate.

### Step 5: Use profiles when internal code questions remain

If metrics show CPU also spiked and traces show a prolonged internal processing segment, check profiles for the same service, version, and time window to locate CPU-consuming stacks. If CPU did not rise and traces clearly point to waiting on a dependency, a CPU profile may add little to the primary hypothesis.

You do not need to open every signal type for every incident. Select signals capable of testing unanswered questions.

### Step 6: Verify the hypothesis with appropriate action

After fixing configuration or rolling back per operational procedures, monitor latency, error rate, and traffic again. Use new traces and logs to confirm the suspected mechanism has changed. Document both supporting evidence and limitations of the conclusion.

A useful conclusion takes the form: "After the new version received traffic, retries to payment increased; traces showed retries prolonged requests, logs confirmed first-attempt timeouts; upon reverting the configuration, both retry counts and latency dropped under comparable traffic." This phrasing is clearer than an assertion based solely on a single coinciding chart.

## 9. Designing collection for useful data at an appropriate cost

### 9.1. Managing tag cardinality

Cardinality is the number of distinct values of an attribute; for metrics, the number of tag combinations that actually occur contributes to the number of time series. For instance, 3 environments × 10 services × 4 regions × 5 outcomes can create up to 600 combinations if all combinations appear. Adding a dimension with millions of request identifiers can cause the combination count to surge dramatically.

Dimensions with stable value sets like environment, service, or region are usually suitable for metric grouping. Granular values like request IDs, emails, URLs with unique parameters, or order IDs should be weighed by signal type and intended use.

Just because a field is valuable for investigating in logs or traces does not mean it should become a tag on every metric. Indexing, creating facets, or enabling analytics on fields should also be based on specific usage questions.

### 9.2. Choosing policies per signal type

| Signal | Decisions to clarify | Control examples |
| --- | --- | --- |
| Metrics | Which quantities to track, resolution, and grouping dimensions | Avoid request identifiers in tags, drop duplicate or unused metrics |
| Logs | What to record, where to search, and retention duration | Reduce repetitive logs, apply intentional sampling to high-volume logs when appropriate |
| Traces | Instrumentation scope, sampling, and retention mechanisms | Retain enough samples for investigation; check how errors and slow requests are prioritized |
| Profiles | Runtimes, profile types, and processes to observe | Enable data types serving real questions, monitor overhead |
| Change events | Which changes are operationally meaningful and how to record them | Send deploy/config/scale events with clear service, environment, and references |

Cost depends on products, data volume, and actual usage configuration. Do not equate data collected, ingested, indexed, and retained; these stages may carry different policies.

Data reduction must preserve the ability to answer operational questions. Stripping all information about a rare yet severe error may make cost charts look better while degrading investigative capability.

### 9.3. Collection quality must also be monitored

A green dashboard can mean a healthy system, or it can mean lost data. Monitoring agent health, transport errors, dropped data, ingestion latency, and silent sources helps distinguish the two cases.

When a correlation link does not work, check from source to destination: is the application emitting data, is context propagated, is the pipeline parsing properly, do filters match, and is the data still within retention?

## 10. Common misreadings

| Misreading | Why it easily misleads | Appropriate handling |
| --- | --- | --- |
| High CPU equals user impact | Could be background work or sufficient headroom remains | Cross-check latency, errors, throughput, and service scope |
| No error logs means no errors | Logging may be missing, filtered, or delayed | Check collection and cross-reference metrics and traces |
| Slowest trace represents all requests | That trace may be rare or prioritized for retention | Use metric distributions to measure prevalence |
| Sum all spans to get total latency | Spans can be nested or execute in parallel | Read timing relationships and blocking operations |
| Flame graph is a timeline | Usually stacks aggregated by sample weight | Read profile type, width meaning, and time scope |
| Deployment near incident is definitely the cause | Concurrent changes or clock skew may exist | Verify scope, mechanism, and corroborating results |
| All data with the same service auto-links | Missing IDs, mismatched environments, or format errors may occur | Verify shared tags, timestamps, and request context |
| Averaging p95 gives overall p95 | Percentiles do not aggregate that way | Use distribution data and proper aggregation |

## 11. Guided practice in Datadog

Select a test service you have permission to observe and a short time window with known traffic. Record your answers for each task:

1. **Metrics:** identify one traffic metric, one error metric, and one latency metric. Note the unit, time window, tag scope, and aggregation being viewed.
2. **Logs:** find a log from the chosen operation. Identify timestamp, service, env, level, and attributes that help explain the operation. Check whether the content is structured enough for filtering.
3. **Traces:** find a related trace if data is available. Sketch the main spans, point out the long operation, and explain why you should not sum all spans.
4. **Profiles:** if the profiler is supported and enabled, select the matching service, version, and time range, then identify the profile type. Name one prominent stack and the limits of conclusions drawn from that profile.
5. **Changes:** find a deploy or configuration event in the same observation window. Identify attributes sufficient to tie it to the service and version.
6. **Correlation:** try pivoting between two signals for the same operation. If linking fails, note the exact missing link: ID, tag, instrumentation, timestamp, retained data, or access permission.
7. **Cost and quality:** pick one high-cardinality field and explain where it should be used. Identify one signal showing that collection is still working.

A satisfactory outcome is not simply opening all five screens. Learners must be able to explain what evidence each signal adds, what data is still missing, and which conclusions remain hypotheses. Once this coordination is mastered, dashboards and alerts in Datadog become entry points to a methodical investigation rather than disconnected data screens.
