# Observability Costs, Sampling, Label Cardinality, and Sensitive Data

Observability enables operations teams to infer a system's internal state from the data it emits. Metrics reveal trends and magnitudes, logs record events, and traces capture a request's path across multiple components. This data is invaluable for incident diagnostics, performance analysis, and verifying reliability.

However, collecting everything at high detail consumes CPU, memory, bandwidth, storage, and query resources. Labels with too many distinct values can trigger an explosion in time series counts. Logs and traces can also inadvertently capture passwords, tokens, personal data, or sensitive business records. Therefore, observability design must balance diagnostic capability, operational cost, and data protection.

This lesson focuses on three design decisions: controlling telemetry costs, choosing what to sample while keeping cardinality manageable, and establishing practices to minimize sensitive data from emission through storage.

## 1. Telemetry Is Valuable, Not Free

Telemetry is data emitted to describe software and infrastructure behavior. A typical pipeline looks like:

```mermaid
flowchart LR
  A["Applications and infrastructure"] --> B["SDK / Agent"]
  B --> C["Collector"]
  C --> D["Filter, sample, transform"]
  D --> E["Metrics backend"]
  D --> F["Logs backend"]
  D --> G["Traces backend"]
  E --> H["Dashboards / Alerts"]
  F --> H
  G --> H
```

Every stage incurs cost:

- **Generation:** the application must construct events, read clocks, format attributes, and write to buffers.
- **Transport:** SDKs, agents, and collectors use CPU, RAM, and network bandwidth to batch, compress, and retry on failures.
- **Ingestion and processing:** backends must parse, index, partition, compress, and aggregate incoming data.
- **Storage:** volume depends on emission rate, record size, and retention duration.
- **Query and visualization:** broad queries or overly frequent dashboard refreshes can consume substantial compute.
- **Operations:** managing collectors, schemas, access control, alerts, backups, and sensitive-data governance requires ongoing effort.

Total cost can be viewed as the sum of generation, transport, ingestion, storage, query, and governance costs. Optimizing one stage does not automatically cut total cost: heavy compression lowers bandwidth yet increases CPU; longer retention aids historical investigations yet expands storage and the footprint of protected data.

### Basic Capacity Estimation

For steady telemetry emission, raw volume can be estimated by:

\[
V = R \times S \times T
\]

Where:

- **R:** records or samples per second.
- **S:** average size per record in bytes.
- **T:** retention duration in seconds.

For example, a service emitting 2,000 logs per second averaging 500 bytes/log generates raw daily volume roughly equal to:

\[
2,000 \times 500 \times 86,400 = 86,400,000,000\text{ bytes}
\]

That is about 86.4 GB/day (decimal), before compression, metadata, indexing, replication, and auxiliary storage overhead. Retained for 30 days, raw volume reaches roughly 2.592 TB. This calculation shows how even a small bump in log rate or event size significantly impacts bills.

For metrics, sample count depends on active series count and scrape interval. With **N** series scraped every **Δ** seconds, daily samples are roughly:

\[
M = N \times \frac{86,400}{\Delta}
\]

For instance, 100,000 series scraped every 15 seconds produce roughly 576 million samples/day. This is why cardinality must be evaluated before adding new labels.

## 2. What Is Cardinality and Why Does It Grow Rapidly?

In a time-series metrics system, each unique combination of metric name and label set defines a distinct time series. **Cardinality** is the number of distinct series generated within a measurement scope.

Suppose `http_requests_total` carries these labels:

- `method`: 4 values.
- `status_class`: 5 values.
- `service`: 8 values.
- `region`: 3 values.

If every combination occurs, the maximum series count is:

\[
4 \times 5 \times 8 \times 3 = 480
\]

Adding a `user_id` label with 100,000 values pushes theoretical combinations to 48 million. Even if not every combination appears in practice, a single high-cardinality label can multiply series counts dramatically.

Labels prone to high cardinality include:

- User IDs, session IDs, request IDs, trace IDs.
- Full URLs containing path parameters or query strings.
- Filenames, order IDs, transaction codes.
- Source IP addresses when clients are numerous.
- Ephemeral container or pod names churning continuously under autoscaling.
- Exception messages or dynamic query strings.

Not every label with many values is bad in every system. What matters is how many series are created, how long they live, and whether the backend can handle them. Labels whose values change per request rarely fit metrics because they spawn new series continuously.

### Combinatorial Multiplication of Cardinality

Individual label counts tell only part of the story. Cardinality multiplies across label combinations. For example, 20 services × 10 regions × 6 status codes × 5 methods yields up to 6,000 series for one metric. If that metric is a 10-bucket histogram plus summary series, total series scale up by another substantial factor.

In classic Prometheus histograms, every bucket is its own series per label combination, alongside `_sum` and `_count`. With **B** buckets (including `+Inf`) and **L** label combinations, series count is roughly:

\[
N \approx L \times (B + 2)
\]

Here **B** includes `+Inf`; if counting only finite buckets, add one more bucket. Adding a fine-grained histogram to an already high-cardinality metric rapidly multiplies series counts.

### Cardinality Is Not the Same as Ingestion Rate

Two systems can share the same samples-per-second ingestion rate while differing sharply in cardinality. High cardinality stresses indexes, metadata, memory, and query engines; high ingestion rate stresses sample intake and storage throughput. They are related, yet distinct indicators.

Track all of the following:

- Active time series count.
- New series creation rate over time.
- Samples ingested per second.
- Fraction of stale series no longer written but still in retention.
- Label count and unique values per label.
- Index size and query latency.

## 3. Designing Labels with Controlled Cardinality

Labels should represent operationally meaningful dimensions with finite, bounded value sets. For example, instead of recording raw URLs:

```text
path="/orders/847291?session=abc123"
```

use a route template:

```text
route="/orders/{order_id}"
method="GET"
status_class="2xx"
```

Route templates retain business meaning without spawning a new series per order ID.

Practical principles:

1. **Prefer bounded-domain labels:** `method`, `status_class`, `operation`, `region`, or normalized API version.
2. **Normalize before emitting telemetry:** collapse dynamic URLs into route templates; group exceptions by type; map error codes to stable categories.
3. **Never use unique per-event IDs as metric labels:** request IDs and trace IDs belong in logs or traces.
4. **Cap distinct values:** define allowed label sets, maximum cardinalities, and fallback behavior when unexpected values arrive.
5. **Avoid ephemeral churn labels:** rapidly cycling pod, container, or ephemeral instance names cause old series to go stale and new ones to proliferate.
6. **Size histograms thoughtfully:** choose buckets aligned with SLO targets and latency distributions rather than adding buckets solely for higher resolution.
7. **Set cardinality budgets:** assign limits per metric or service team with alerts on breaches.

Do not strip useful labels blindly. A label like `region` is often essential to detect regional incidents. Weigh analytical value against cost and risk before deciding.

## 4. Comparing Metric Labels, Log Fields, and Trace Attributes

The three telemetry types handle data differently:

| Type | Primary Purpose | Appropriate Attributes | What to Avoid |
|---|---|---|---|
| Metrics | Measure trends, rates, percentiles, and state | `service`, `operation`, `method`, `status_class`, `region` | `request_id`, `user_id`, dynamic URLs |
| Logs | Record specific events and context | `event_name`, `error_type`, controlled request/trace IDs | Tokens, passwords, bodies with sensitive data |
| Traces | Track a request's path across services | Span name, `service`, `operation`, peer, trace context | Full payloads, queries containing secrets |

Metrics require stable labels because every label tuple spawns a time series. Logs and traces can hold richer variable attributes, though they are neither free nor risk-free: they still drive ingestion, indexing, storage, and sensitive-data exposure.

A trace ID is invaluable for linking logs with the matching trace. Instead of turning trace ID into a metric label, store it in logs or trace context and use **exemplars** if your metrics backend supports them. Exemplars attach a reference to a representative trace onto a metric observation without creating a new time series per trace.

## 5. What Is Sampling?

**Sampling** selects a subset of telemetry to collect or retain rather than keeping every event. Its goal is reducing cost while retaining enough signal to detect and investigate issues.

Sampling can happen at multiple points:

- **In the application/SDK:** decided immediately when an event or trace starts.
- **In the agent/collector:** received and filtered before forwarding to backends.
- **In the backend:** storing all or part of incoming data after ingestion.

Early sampling cuts downstream bandwidth and processing costs, yet has less information at decision time. Late sampling has richer context, yet requires receiving and buffering data before dropping it.

### Head Sampling

Head sampling decides whether to keep or drop a trace right when the trace begins, usually based on a probability or attributes available upfront.

For instance, a 10% rate keeps roughly one in ten traces on average. Its strength is scalability and immediate data reduction in the SDK. Its weakness is deciding before knowing whether the request will fail or run slowly, risking dropping rare but critical error traces.

### Tail Sampling

Tail sampling waits until more trace context arrives or the trace finishes before deciding. Collectors can retain traces containing errors, high latency, or critical services.

Its strength is prioritizing anomalous traces. Its weakness is requiring stateful collectors to buffer spans in memory and route all spans of the same trace to the same collector. That adds operational complexity, latency, and resource consumption. If spans arrive missing or split across collectors, tail sampling decisions can be inaccurate.

### Common Sampling Strategies

| Strategy | How It Works | Best Suited When |
|---|---|---|
| Probabilistic | Randomly selects at a fixed percentage | Uniform sampling with predictable cost is desired |
| Rate limiting | Caps events or traces per second | Enforcing an ingestion ceiling during traffic spikes |
| Head sampling | Decides at trace start | Early data reduction and simple pipelines are needed |
| Tail sampling | Decides after observing more trace info | Retaining errors, slow traces, or key subsets is needed |
| Adaptive sampling | Adjusts rates dynamically based on load or targets | Traffic fluctuates sharply and feedback control exists |
| Reservoir sampling | Retains a bounded representative sample over a window | Statistical sampling over an event stream is needed |

Strategies can be combined, provided their interactions are understood. For example, if SDK head sampling drops an error trace before the collector ever receives it, a tail sampler cannot recover it.

## 6. Sampling Traces and Logs Differs from Sampling Metrics

For traces, sampling decisions generally apply per whole trace to avoid keeping disconnected spans that break path structure. If spans from one trace scatter across multiple collectors, routing or grouping is needed so tail sampling sees the full trace.

For logs, sampling can be based on event type, severity, source, or percentage. However, randomly sampling all logs risks dropping rare critical events like authentication failures, payment errors, or crashes. A sound policy often retains 100% of classified critical events while sampling high-frequency repetitive chatter.

For metrics, the standard approach is aggregation, downsampling over time, or bounding label dimensions rather than randomly dropping individual points. Dropping counter or gauge samples arbitrarily without adjusting aggregation skews rates, totals, and peak detection. Histograms and summaries also carry specific semantics requiring appropriate aggregation rules.

A guiding rule is **never apply the same sampling rule blindly across all signals**. Each telemetry type answers different questions and preserves information differently.

## 7. Designing Sampling Without Losing Critical Signal

Sampling should align with observability goals and error-handling policies:

- Keep 100% of high-severity events when volume is manageable and operationally justified.
- Prioritize traces with errors, timeouts, latency breaches, or critical services.
- Retain a baseline sample of healthy requests to compare against failing ones.
- Apply lower rates to ultra-high-volume, stable endpoints.
- Use rate limits to shield backends from log storms while tracking counters of dropped events.
- Record sampling decisions or rates so analysts recognize incomplete coverage.
- Periodically audit whether sampling drops rare failure modes or traffic from small user cohorts.

For example, a service handling 100,000 requests/second might keep 1% of successful traces while keeping all error traces and traces over 2 seconds. If error traces are 0.1% of traffic, retained volume drops dramatically compared to storing 100%, while keeping vital diagnostic signals. This is only an illustrative policy: ensure collectors can ingest pre-sampled volume and handle error bursts safely.

Sampling can also introduce statistical bias. If you retain only slow requests, you cannot compute the overall fraction of slow requests from that trace set. If you keep a fixed random rate, queries must know the sampling rate and adjust counts/ratios accordingly. SLO metrics should come from metrics with exact counting semantics rather than intentionally biased tail-sampled traces.

## 8. Sensitive Data in Telemetry

Logs, traces, and metric attributes can accidentally expose data that should never be collected. Examples:

- Passwords, API keys, access tokens, refresh tokens, cookies, and session secrets.
- Email addresses, phone numbers, street addresses, names, or personal IDs.
- Request/response bodies, uploaded files, or payment details.
- URL query strings containing tokens or search queries.
- SQL statements with literal user values.
- Authorization headers, PII inside baggage, or cross-service metadata.
- Stack traces or exception messages exposing internal paths, usernames, or input values.

Telemetry typically flows to centralized platforms, gets retained longer, replicates across environments, and is accessible to broader teams. Consequently, sensitive data in logs or traces creates a wider exposure surface than data kept solely in application memory.

Do not rely on backend access permissions to justify collecting sensitive data indiscriminately. The safer approach is keeping unnecessary sensitive data out of telemetry from the start.

## 9. Principles for Minimizing and Handling Sensitive Data

A secure pipeline prioritizes these steps:

1. **Data minimization:** collect only attributes needed for operational questions; avoid dumping full payloads by default.
2. **Allowlist:** explicitly specify permitted telemetry fields rather than logging everything and filtering afterward.
3. **Redaction at source:** strip or mask tokens, passwords, cookies, and personal data before emitting logs/spans.
4. **Normalization:** use route templates, error codes, or business categories instead of raw user input.
5. **Data classification:** tag fields as public, internal, sensitive, or secret to apply matching rules.
6. **Least-privilege access:** restrict read access by role, environment, and job need; audit access to sensitive datasets.
7. **Encryption:** protect data in transit and at rest; manage keys separately with rotation procedures.
8. **Retention:** store data only as long as necessary; enforce deletion across indexes, object storage, backups, and exports.
9. **Continuous verification:** scan sample logs, test redaction rules, and detect newly introduced fields leaking unwanted data.

Redaction should occur as early as possible. If an SDK transmits a secret to a collector before stripping it, that secret may persist in buffers, collector logs, queues, or intermediate copies. Backend filtering is a defense-in-depth backup, not a primary control.

### Hashing Does Not Always Mean Anonymization

Replacing emails with hashes hides plain text, yet if the input domain is small or guessable, attackers can hash common values to recover originals. Deterministic hashes also permit cross-system tracking of the same individual. Where correlation is required, consider scoped, time-bounded tokenization or keyed HMAC with managed keys—and still treat resulting identifiers as linkable data requiring protection.

## 10. Example of Redaction and Safe Logging

Never log raw `Authorization` headers or full client-supplied URLs:

```text
Unsafe:
GET /reset?email=alice@example.com&token=eyJhbGciOi...
Authorization: Bearer eyJhbGciOi...
```

Log normalized, sanitized facts instead:

```json
{
  "event": "password_reset_requested",
  "route": "/reset",
  "method": "GET",
  "status_class": "2xx",
  "request_id": "req-7f31",
  "token_present": true
}
```

This JSON example uses a synthetic request ID and omits both the email and token value. If `request_id` can link back to a user in another system, manage it as identifiable data as well.

In code, construct logs explicitly from allowlisted fields rather than serializing whole request objects:

```python
def log_request(logger, request, status_code):
    logger.info(
        "request_completed",
        extra={
            "method": request.method,
            "route": request.route_template,
            "status_class": f"{status_code // 100}xx",
            "request_id": request.safe_request_id,
        },
    )
```

Attribute names depend on the framework. What matters is logging a normalized `route_template` and policy-compliant `safe_request_id` while excluding arbitrary headers, bodies, and query strings.

## 11. Access Control and Retention

Even after data minimization, observability platforms need lifecycle controls:

- **RBAC/ABAC:** operators see only data matching their role, service group, and environment.
- **Environment isolation:** production data demands stricter access than development; never copy raw production telemetry casually into test environments.
- **Auditing:** record who queries, exports, or alters retention policies.
- **Encryption in transit/at rest:** encrypt transport between apps, collectors, and backends, plus storage and backups.
- **Signal-specific retention:** aggregated metrics may be kept longer than verbose logs; traces carrying detailed attributes may warrant shorter retention.
- **Deletion and exports:** define how expired or deletion-requested data is purged across indexes, object stores, backups, and downloads.

Longer retention does not automatically improve observability. If rare incidents require multi-month history, retain compact summaries or minimal metadata rather than full detailed payloads.

## 12. Observability Budgets and Guardrails

Teams can set budgets by service or signal:

| Budget Metric | Governance Question |
|---|---|
| Samples/second | What are current and peak metric ingestion rates? |
| Active time series | Is active cardinality exceeding budget? |
| Logs bytes/day | Which services emit the largest log volume? |
| Trace spans/second | Is sampling cutting load enough while preserving critical traces? |
| Retention days | How long must detailed data remain stored? |
| Query cost/latency | Which dashboards or queries consume excessive compute? |
| Dropped telemetry | How much data is dropped due to sampling, rate limits, or export failures? |

Practical guardrails include:

- Reject or alert on new metrics introducing unapproved labels.
- Alert when active series spike or a label's unique value count exceeds budget.
- Cap log event sizes and strip raw payloads by default.
- Rate-limit repetitive logs to stop log storms.
- Configure per-service and per-endpoint sampling prioritizing errors and high latency.
- Bound collector queues/buffers and track dropped-telemetry counters under overload.
- Set distinct retention periods by signal type and data classification.
- Check existing dashboards, alerts, and queries before deleting metrics to avoid breaking critical monitors.

Never drop telemetry silently without metrics reporting the drops. If an observability pipeline loses data silently, operators may mistake missing data for a healthy system.

## 13. Worked Example

An API has 30 endpoints, 4 HTTP methods, 5 status groups, 3 regions, and 20 instances. If `http_requests_total` attaches all of those dimensions, maximum combinations equal:

\[
30 \times 4 \times 5 \times 3 \times 20 = 36,000
\]

Adding `user_id` with 50,000 values raises theoretical combinations to 1.8 billion. Fewer may occur in reality, yet a user identifier still does not belong on an aggregate metric. Using route templates instead of raw endpoints and omitting `user_id` keeps cardinality bounded; per-request investigations use request IDs in logs and traces.

The API also emits 5,000 traces/second. The operations team tries 5% head sampling for normal requests while retaining 100% of error or high-latency traces via tail sampling. They ensure collectors are adequately provisioned, spans of the same trace route to the same collector, and sampling rates are recorded for accurate interpretation.

During a review, the team discovers logs recording `Authorization` headers and emails inside query strings. They update instrumentation to log only normalized route templates, status classes, and controlled request IDs, keeping collector redaction as an extra safety net. Afterward, they track log volume, series cardinality, trace retention ratio, dropped record counts, and incident investigation effectiveness before and after to verify both cost savings and diagnostic quality.

## 14. Key Takeaways

Observability needs sufficient data to explain system behavior, yet growing volume drives processing, storage, and query costs. Cardinality multiplies across label combinations, so metrics should use stable, bounded dimensions; unique IDs belong in logs or traces. Sampling lowers data volume yet can introduce bias or drop rare events, so tailor policies per signal and preserve sampling metadata.

Minimize and redact sensitive data at the source before it enters centralized pipelines. Combine allowlists, redaction, access controls, encryption, retention limits, and auditing to safeguard remaining data. Monitor both cost metrics and dropped-telemetry counters to confirm your observability system delivers trustworthy signals.

## Self-Check Questions

1. Why does metric cardinality grow across label combinations rather than just with the number of metric names?
2. How can a `user_id` label explode the number of time series?
3. How do head sampling and tail sampling differ in decision timing and ability to retain error traces?
4. Why should you not apply the exact same sampling rate to metrics, logs, and traces?
5. How do exemplars connect metrics to traces without turning trace IDs into metric labels?
6. Why is redaction at the source safer than filtering only at the backend?
7. Does hashing an identifier always make data anonymous? Why or why not?
8. Which metrics belong in an observability budget to detect runaway costs and telemetry loss?
