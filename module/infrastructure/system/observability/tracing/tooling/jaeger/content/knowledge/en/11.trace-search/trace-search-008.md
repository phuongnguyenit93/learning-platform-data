# Sorting, Narrowing Searches, and Selecting Traces Worth Investigating

Within the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson teaches how to locate the right traces in Jaeger v2 when a system has many services and high request volume. Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes data through the Collector pipeline, stores it, and provides a query interface. When dealing with thousands or millions of traces, effective searching requires knowing how to select service, operation, time range, duration, and tags, then sorting results to prioritize traces with the highest investigative value.

The goal is not merely looking up a trace by identifier. Operators need to start from observed symptoms, narrow the result set step by step, spot anomalous traces in the list, and open the right trace to analyze its span tree, timeline, errors, and service relationships. This article uses a slow payment API scenario to illustrate a systematic search workflow.

## 1. Understanding data used to search traces

Jaeger stores and queries traces built from spans. Each span has an operation name, start time, duration, kind, status, attributes, and relationships to other spans. One trace can contain spans from multiple services.

Fields commonly used to narrow searches:

| Field | Meaning | How to use |
|---|---|---|
| Service | Name of the service emitting spans | Start from the service showing anomalous symptoms |
| Operation | Span action name | Focus on a specific endpoint or business action |
| Time range / Lookback | Time interval to query | Restrict to when the incident occurred |
| Min duration | Minimum trace duration | Find traces slower than the threshold of interest |
| Max duration | Maximum trace duration | Exclude traces longer than a cap if analyzing another band |
| Tags | Key-value attributes on spans | Filter by HTTP status, errors, deployment region, or business traits |
| Result limit | Maximum traces returned | Reduce results to review and control query cost |

Service names typically come from the **service.name** resource attribute. Operation names typically correspond to span names. Tags can be standard OpenTelemetry attributes or application-specific attributes. For example, a trace may contain an HTTP span with a response status attribute, a database span with engine and operation attributes, or a business span with a payment outcome attribute.

Use attributes with stable values recorded consistently. If a service does not emit the attribute being filtered, Jaeger cannot use that attribute to find traces. Similarly, inconsistent service names or operation names across application versions can fragment queries into separate buckets.

## 2. Starting from the service and incident timestamp

In the Jaeger UI, open the Search page and select the relevant service first. If the issue is detected at an API gateway or ingress service, start with that service because its server span typically marks the journey entry point. If an alert points directly to a downstream service, search that service directly to narrow the scope.

Next, pick a time range surrounding the incident. Use a timezone and timestamps aligned with logs, dashboards, and deployment schedules. When the start time is known, set a window wide enough to include before and after the incident; when only an approximate window is known, start with a short lookback and widen gradually.

Example:

- Incident reported at 14:32.
- Select service **checkout-api**.
- Select time range from 14:25 to 14:40.
- Leave operation and tags blank on the first pass.
- Observe the returned trace count and duration distribution.

Avoid starting with too many filters at once. If results come back empty, it becomes hard to tell which condition eliminated the traces you wanted. Build a baseline query with service and time first, then add criteria one by one to observe how the trace set changes.

## 3. Narrowing with operation and tags

Once you have an initial set of traces, select the operation matching the behavior under investigation. For example, if a service exposes multiple endpoints, focus on the payment processing operation instead of all requests to the service.

Tags enable deeper filtering. Examples of attributes that may appear depending on instrumentation and semantic convention versions:

| Group | Example attributes | Purpose |
|---|---|---|
| HTTP | **http.response.status_code** | Focus on error responses |
| HTTP | **http.request.method** | Distinguish GET, POST, or other methods |
| RPC | **rpc.system**, **rpc.method** | Find specific RPC calls |
| Database | **db.system**, **db.operation.name** | Focus on database operations |
| Application | **app.payment.result** | Filter by standardized business outcomes |
| Deployment | **deployment.environment.name** | Narrow to an environment or deployment region if emitted |

Actual attribute names depend on instrumentation libraries, OpenTelemetry versions, and application configuration. Open a sample span to verify the exact stored names and data types, then use those exact keys in your query. Do not assume all versions share identical attribute names.

Payment error investigation example:

1. Select service **checkout-api**.
2. Select the operation handling payment requests.
3. Restrict time to the incident window.
4. Add an HTTP error status condition if spans carry that attribute.
5. If too many results remain, narrow by deployment region or standardized transaction type.

A string-like tag may actually be stored as a boolean, number, or string. Query values must match the stored type and representation in spans. If a key is missing or values are recorded inconsistently, filters may return fewer results than expected.

Do not add user IDs, email addresses, tokens, or personal data into tags purely for search convenience. For transaction identifiers needed in investigations, use only attributes approved by data policies and access controls. Prefer labels with bounded value sets such as outcome, operation type, or deployment region.

## 4. Using duration to find slow traces

Trace duration helps identify requests exceeding SLO thresholds or differing sharply from normal behavior. In the Jaeger UI, use Min Duration to exclude short traces and focus on sufficiently slow ones. Max Duration can define a specific duration band—for instance, finding traces between 500 ms and 3 seconds to compare against slower ones.

Example:

| Criterion | Illustrative value |
|---|---:|
| Min Duration | 800 ms |
| Max Duration | 5 s |
| Time range | 14:25–14:40 |
| Service | checkout-api |
| Operation | checkout.submit |

These are example thresholds only. Use your service's SLO, latency percentiles, or baseline to choose appropriate values. An endpoint that normally takes several seconds may not be anomalous, whereas an endpoint typically finishing in tens of milliseconds warrants investigation as soon as it climbs to hundreds of milliseconds.

Distinguish trace duration from the duration of a specific span. Trace duration typically reflects the interval from the earliest span to the latest span in the trace, whereas a child span has its own duration. A trace can stretch out due to queue waits or asynchronous branches even if individual processing spans are not very long.

When opening a trace, identify which span takes the most time and which spans lie on the critical path. A long span is not necessarily the root cause: it may be waiting on a downstream call, lock, retry, or external system response.

## 5. Sorting and prioritizing search results

The result list usually displays start time, duration, span count, and participating services. Column names and sorting capabilities may vary across Jaeger UI versions or Jaeger v2 distributions. If the interface offers column-header sorting controls, use the field matching your investigation question. If no such controls exist, narrow time and duration first, then compare metadata across returned results.

There are three common prioritization strategies:

**Prioritize by timestamp**

Use when reconstructing a newly occurring incident. Focus on traces in the time window immediately before and after the alert. The newest traces are often the right starting point to correlate with logs and deployment events.

**Prioritize by duration**

Use when alerts involve latency. Focus on the longest traces in the result set or traces exceeding the SLO threshold. Compare long traces against normal traces for the same service and operation to spot diverging spans.

**Prioritize by error and impact**

Use when investigating failures. Filter by error status or error tags if instrumented, then inspect traces involving many services, multiple error spans, or anomalous downstream branches. An error at an entry service may merely be a downstream timeout's consequence.

Do not pick a trace solely because it has the most spans or longest duration. Combine timestamp, operation, status, service count, and alert context to pick a set of representative traces. A single outlier trace may be test traffic, a cancelled request, or a rare edge case unrelated to a widespread incident.

## 6. Result limits and controlled query expansion

Result limit caps how many traces are returned. When result sets are large, starting with a moderate limit keeps the UI responsive and controls query cost. However, capped results do not mean every matching trace was returned.

If results hit the limit and you still need more, split the query into smaller time windows. You can also split by service, operation, or environment to inspect each group separately. When comparing two periods, hold other criteria constant and vary only the time window so you avoid comparing two different datasets.

A controlled approach:

1. Run a baseline query with service and time range.
2. Record the result count and active limit.
3. Add operation and note the change.
4. Add a meaningful tag and note the change.
5. Add Min Duration if investigating latency.
6. If results hit the limit, split the time range into smaller slices.
7. Open a few representative traces from each group to verify hypotheses.

When a query returns empty, remove the most recently added filter one step at a time. Check service name, operation, tag key/value, data type, and time range before concluding traces do not exist. An incorrect timezone or expired retention can also make queries return nothing.

## 7. Querying traces via the Jaeger Query API

Jaeger provides a query API for programmatic trace searches or integration into operations tooling. In Jaeger v2, endpoints and query capabilities depend on the Query service configuration and running distribution. When the Jaeger-compatible API is enabled, you can call the trace search endpoint with parameters such as service, operation, tags, time range, duration, and limit.

Illustrative request:

~~~http
GET /api/traces?service=checkout-api&operation=checkout.submit&limit=20&minDuration=800ms
~~~

You can add tags and time bounds according to the parameters supported by your deployed API version. When passing tags as JSON in a query string, URL-encode the entire JSON value so special characters are not misinterpreted. Example tags structure:

~~~json
{
  "http.response.status_code": "500",
  "app.payment.result": "declined"
}
~~~

Time parameters and duration formats must conform to the API of your Jaeger version. Check the API endpoints and documentation shipped with your deployment; do not assume a public endpoint or default port is always exposed in every cluster.

The API is well suited for automating queries, generating reports, or linking traces into incident systems. Avoid firing overly broad queries continuously against heavily loaded storage. Use small time windows, result limits, timeouts, and rate controls for automated jobs.

## 8. Selecting traces worth investigating

After filtering and sorting, pick traces likely to explain the issue. A trace worth inspecting usually displays one or more signs:

- Duration clearly exceeds the baseline for the same operation.
- Spans carry error status or events recording exceptions.
- Large gaps appear between two consecutive spans.
- One downstream service accounts for most of the trace duration.
- Retries or repeated calls to the same dependency occur.
- Service count or span structure looks unusual compared to normal requests.
- An asynchronous branch lacks expected continuation spans.

When opening a trace, examine both the span tree and the timeline. The span tree shows parent-child relationships; the timeline lets you compare timestamps and durations across branches. Read the root span first to grasp the overall request, then drill into child spans with high duration or error status.

Inspect attributes and events on relevant spans. Cross-reference Trace ID with application logs if logs include trace context. If an HTTP client span waits a long time, check the receiving service's server span; if a database span is slow, check database operation and attributes; if a gap appears between publish and consume, check queues and context propagation.

A trace does not always contain the root cause itself. It reveals the instrumented path and timing. If a component does not emit spans or context is broken, correlate with logs, metrics, and broker data to complete the picture.

## 9. Practical example: finding traces for a slow payment API

Suppose a dashboard reports p95 latency for **checkout-api** spiking between 14:25 and 14:40. Execute queries step by step:

**Step 1 — Build a baseline result set**

- Service: **checkout-api**
- Time range: 14:25–14:40
- Operation: leave blank on first pass
- Tags: leave blank on first pass
- Duration: unbounded

Goal: confirm the service has traces in that window and gauge result volume.

**Step 2 — Focus on the relevant action**

Select operation **checkout.submit**. If many results remain, apply Min Duration based on the SLO or alerting latency threshold, e.g., 800 ms.

**Step 3 — Segment by outcome**

If spans carry an outcome or HTTP status attribute, filter the error group separately. Keep a group of slow-but-successful traces to compare against error traces. This helps spot whether timeouts, business declines, and infrastructure faults leave different signatures.

**Step 4 — Sort and pick representative samples**

Prioritize the latest traces around the alert timestamp and high-duration traces. Pick one error trace, one slow-but-successful trace, and one normal trace as a baseline. Record Trace ID, start time, duration, span count, and participating services.

**Step 5 — Open traces and find the dominant span**

Suppose the slow trace contains these spans:

~~~text
checkout.submit                 2.4 s
├── inventory.reserve           0.1 s
├── payment.authorize            2.1 s
│   └── HTTP POST /authorize     2.0 s
└── order.persist                0.08 s
~~~

In this example, most time sits in the payment branch. Open the HTTP client span and locate the matching server span in the payment service. If the server span consumes considerable time, drill down into database or provider spans. If no receiving span exists, check propagation, sampling, and export before concluding the service never processed the request.

**Step 6 — Compare against baseline**

Open a normal trace for the same operation, same service, and a nearby timeframe. Compare span structures, branch durations, tags, and participating services. Patterns repeating across multiple traces provide stronger evidence than a single trace.

## 10. Limitations to keep in mind when searching

Sampling directly shapes the result set. If the SDK uses head sampling, Jaeger only receives traces emitted from the source. If the Collector uses probabilistic or tail sampling, some traces may be dropped by policy. Therefore, missing traces do not mean requests never happened.

Storage may enforce retention and query limits. Old traces may have expired; query limits can make results incomplete; backends may slow down or error under heavy load. Search time ranges must align with retention and system clock synchronization.

High-cardinality tags or unstandardized data make queries awkward and can increase storage costs. Prefer attributes with stable value sets. Do not treat trace search as an arbitrary analytics engine; metrics are generally better suited for aggregating latency distributions and error rates across high traffic.

Services must emit a consistent **service.name**. If service names vary across pods or versions, service lists and search results fragment. Use resource attributes by convention to describe services and instances, and check instrumentation whenever a service or operation does not appear as expected.

## 11. Checklist for searching and selecting traces

- [ ] Selected the right service based on the detection point or component under investigation.
- [ ] Set a time range aligned with the incident timestamp and system timezone.
- [ ] Started with a baseline query before stacking multiple filters.
- [ ] Selected an operation matching the actual span name.
- [ ] Used tag keys/values verified from a sample span.
- [ ] Chose Min Duration and Max Duration based on SLO or baseline.
- [ ] Understood result limits and split time windows when results hit the cap.
- [ ] Prioritized traces by timestamp, duration, error status, and participating services.
- [ ] Opened traces to inspect the span tree, timeline, events, and attributes.
- [ ] Compared anomalous traces against normal traces for the same operation.
- [ ] Correlated Trace IDs with logs, metrics, and downstream data when needed.
- [ ] Checked sampling, retention, and storage health before concluding traces do not exist.

Effective searching in Jaeger v2 starts with service and timestamp, then narrows using operation, tags, and duration. Prioritizing results around your investigation question helps select representative traces; inspecting the span tree, timeline, and attributes turns those traces into evidence pinpointing the responsible service or action.
