# Evaluating Log, Metric, and Trace Storage Costs

As a Spring AI application's traffic grows, observability costs can surge even if model invocation costs stay flat. Every request generates logs, spans, and metrics; a small change like adding `request_id` to metric labels can cause time series counts to explode. Logs indexed for fast search often consume more storage than the raw event size. Traces carry multiple spans, while metric backends may store millions of samples every day.

To control costs, you need to know what data is being generated, ingestion rates, compressed sizes, indexing overhead, replica counts, retention periods, and query frequencies. You cannot simply multiply raw log file size by retention days to forecast the entire bill.

After this lesson, you will be able to:

- Estimate log, metric, and trace volumes from traffic and instrumentation configs.
- Analyze metric cardinality and the impact of high-variance label values.
- Calculate ingestion, indexing, hot storage, archive, replica, and query costs.
- Choose appropriate sampling, aggregation, downsampling, and retention strategies.
- Design pipelines to filter and compress data before sending it to the observability backend.
- Read capacity dashboards to pinpoint abnormal growth sources and optimize safely.

## 1. Components Driving Observability Costs

An observability platform typically has several distinct cost items. Determine the billing model of your backend, since some services bill by GB ingested, while others bill by active series, spans, stored volume, or queries.

| Component | Cost source | Factors that increase cost |
|---|---|---|
| Log ingestion | Data sent into the backend | Many events/request, large events, debug logs, repeated payloads |
| Log indexing | Parsing and indexing fields for search | Many indexed fields, high-cardinality fields, long index retention |
| Metrics ingestion | Sample counts and active time series | Short scrape intervals, many labels, histogram buckets |
| Trace ingestion | Collected traces/spans | Many spans/request, high sampling rate, large attributes |
| Hot storage | Data requiring fast query access | Long retention, replicas, indexes, and metadata |
| Archive storage | Long-term data queried infrequently | Multiple copies, missing deletion lifecycles, archive restores |
| Query/compute | Dashboards, ad hoc queries, alerts, and exports | Broad queries, fast dashboard refreshes, large data scans |
| Network/replication | Data transfer across regions or clusters | Cross-region traffic, egress, collectors, and replicas |

Distinguish **ingest cost** from **storage cost**. If a vendor bills by GB ingested, shortening retention reduces stored volume without lowering ingestion fees. Conversely, if billing is by active series, reducing label cardinality lowers costs even when request volume stays unchanged.

## 2. Estimating Log Volume

Logs are typically estimated from event counts and average event size. Basic formula:

\[
V_{log/day} = R \times E \times S \times 86\,400
\]

Where:

- (R): requests per second.
- (E): average log events per request.
- (S): average size per event in bytes.
- (86\,400): seconds in a day.

If background events exist outside user requests—such as schedulers, health checks, or batch jobs—add their volume separately. Measure actual serialized event size, because JSON field names, timestamps, trace contexts, and metadata also consume space.

### 2.1. Log Ingest Calculation Example

Suppose a service handles an average of 25 requests/second, each request emits 4 events, and each event averages 1.2 KB:

\[
25 \times 4 \times 1.2\text{ KB} \times 86\,400
= 10.368\text{ GB/day}
\]

Over 30 days, raw data volume is roughly:

\[
10.368 \times 30 = 311.04\text{ GB}
\]

This is event volume before compression and indexing. Backends may compress stored data smaller, yet also add indexes, metadata, and replicas. Calibrate forecasts using actual measurements from your backend rather than assuming uniform compression across all logs.

### 2.2. Factors That Make Logs Unexpectedly Large

- Logging full prompts, questions, answers, or RAG contexts across multiple stages.
- Logging duplicate stack traces across multiple layers for the same exception.
- Enabling `DEBUG` or `TRACE` across broad packages in production.
- Logging individual tokens or chunks during streaming responses.
- Logging large JSON objects, unnecessary headers, or repeated fields.
- Indexing too many fields, especially fields unique per request.

For Spring AI applications, operational logs should carry metadata such as `request_id`, `trace_id`, model, prompt version, index version, token usage, status, and duration. Payloads needed for reproduction belong in a dedicated store with proper access controls and retention; logs should usually carry only an `evidence_ref`.

## 3. Estimating Metric Volume and Cardinality

Metrics differ from logs: the system stores numeric samples over time for each time series. A time series is identified by the metric name and its label set. Active series counts can explode when a new label is introduced.

Example metric `spring_ai_request_duration_seconds` with labels:

```text
model = 3 values
operation = 4 values
status = 3 values
environment = 2 values
```

The maximum series count from the Cartesian product of these labels is:

\[
3 \times 4 \times 3 \times 2 = 72\text{ series}
\]

Adding `tenant_id` with 5,000 values raises the theoretical series count to:

\[
72 \times 5\,000 = 360\,000\text{ series}
\]

A label that looks handy for dashboard filtering can multiply active series by thousands. Never use `request_id`, `trace_id`, `conversation_id`, email, user ID, document ID, or question text as metric labels. Those belong in access-controlled logs or traces.

### 3.1. Calculating Samples by Scrape Interval

For pull-based metrics, daily raw sample count can be estimated as:

\[
Samples/day = ActiveSeries \times \frac{86\,400}{ScrapeIntervalSeconds}
\]

For example, with 1,500 active series scraped every 15 seconds:

\[
1\,500 \times \frac{86\,400}{15} = 8.64\text{ million samples/day}
\]

Scraping every 5 seconds triples the sample count. Some backends bill by active series rather than sample count, yet scrape intervals still affect ingestion, network traffic, and storage footprint. Check the specific billing model.

Using a simple assumption of 16 bytes per sample:

\[
8.64\text{ million} \times 16\text{ bytes} = 138.24\text{ MB/day}
\]

This figure represents only raw sample payload to illustrate the math. Real storage engines add timestamp encoding, indexes, chunk metadata, replication, and overhead, while compression can shrink storage. Never treat 16 bytes/sample as a backend storage guarantee.

### 3.2. Histograms Multiply Series Counts

Histograms typically create multiple buckets per label combination, plus `_sum` and `_count` series. If a histogram metric has 12 buckets and 72 label combinations, total series can approach:

\[
72 \times (12 + 2) = 1\,008\text{ series}
\]

Exact bucket counts depend on configuration and backend. Histograms are invaluable for computing percentiles like p95, so pick buckets aligned with SLOs. Do not enable histograms on every metric unless distribution analysis is truly needed.

### 3.3. Label Design Rules

| Appropriate labels | Labels to avoid |
|---|---|
| `model` from a bounded model list | `request_id` |
| `operation` such as `chat`, `embedding`, `rerank` | `conversation_id` |
| `status` such as `success`, `error`, `rate_limited` | `user_id`, email |
| `environment` such as `dev`, `staging`, `prod` | `document_id`, `chunk_id` |
| `tenant_tier` such as `free`, `standard`, `enterprise` | `prompt_text`, URLs with variable IDs |
| `error_type` from a finite code list | Verbatim exception messages |

When per-tenant analysis is required, query access-controlled logs or billing/usage stores. You can use tenant tiers or bounded tenant groups as metric labels.

## 4. Estimating Trace Volume

A trace can include multiple spans: request ingress, retrieval, embedding, model calls, tool calls, retries, and post-processing. Trace size depends on span count, attributes, events, and sampling rate.

\[
V_{trace/day} = R \times P \times N_s \times S_s \times 86\,400
\]

Where:

- (R): requests per second.
- (P): fraction of traces retained, from 0 to 1.
- (N_s): average spans per trace.
- (S_s): average size per span.

Assume 25 requests/second, 10% trace sampling, 8 spans per trace, and 1 KB average span size:

\[
25 \times 0.10 \times 8 \times 1\text{ KB} \times 86\,400
= 1.728\text{ GB/day}
\]

Over 30 days, raw span volume is roughly 51.84 GB, excluding indexes, metadata, replicas, and trace backend overhead.

### 4.1. Intentional Trace Sampling

Head-based sampling decides whether to keep a trace as soon as the request begins. It is simple and bounds volume well, but it can drop error traces if sampled out upfront.

Tail-based sampling decides after the collector receives the full trace, using status, latency, or attributes. It can retain all error traces, slow traces, and a small fraction of healthy traces. In exchange, collectors require buffers, memory, and routing to gather all spans of a trace before deciding.

A reference policy:

- Retain 100% of traces with classified errors or latency threshold breaches.
- Retain 5–10% of successful traces via random sampling.
- Retain higher percentages in staging or canary environments during release evaluations.
- Cap maximum spans, attributes, and events per trace.
- Never attach prompts, responses, or full documents as span attributes.

These percentages are illustrative. Under heavy traffic, keeping 100% of error traces during a cascading failure can still overload collectors. Enforce volume limits, trace prioritization, and alerts when collector buffers fill up. Never let sampling drop error logs or aggregate metrics required for SLOs.

## 5. Calculating Total Volume and Storage Costs

Once all three telemetry sources are estimated, raw daily volume is:

\[
V_{raw/day} = V_{log/day} + V_{metric/day} + V_{trace/day}
\]

Metric backends typically store blocks with time-series compression; not every system can be estimated using a fixed bytes-per-sample constant. For preliminary budgeting, calibrate against actual ingest and storage measurements from a pilot run.

### 5.1. Combined Example

Using the assumptions above:

| Source | Raw volume/day | Raw volume/30 days |
|---|---:|---:|
| Logs | 10.368 GB | 311.04 GB |
| Metrics | 0.138 GB | 4.15 GB |
| Traces | 1.728 GB | 51.84 GB |
| **Total** | **12.234 GB** | **367.027 GB** |

The exact unrounded total is roughly **12.23424 GB/day** and **367.0272 GB/30 days**. The table rounds to three decimal places; keep unrounded values in your budgeting spreadsheets.

### 5.2. From Raw Volume to Physical Storage

Backend footprint can be approximated as:

\[
V_{physical} \approx V_{raw} \times C \times I \times R_p
\]

Where:

- (C): post-compression ratio relative to raw data.
- (I): index and metadata multiplier; e.g., 40% overhead gives a factor of 1.4.
- (R_p): replica or backup copy factor counted toward storage.

These factors depend on the backend, data type, configuration, and vendor billing rules. For SaaS platforms, ingest and retention prices may already bundle part of this overhead; do not multiply again if pricing already accounts for it.

### 5.3. Overall Cost Model

A general budget model:

\[
Cost_{total} = Cost_{ingest} + Cost_{hot} + Cost_{archive} + Cost_{query} + Cost_{network}
\]

For example:

- `Cost_ingest`: GB of logs/traces ingested or active metric series per price list.
- `Cost_hot`: GB-months in fast, indexed, queryable storage.
- `Cost_archive`: GB-months in cheaper cold storage plus restore/query fees.
- `Cost_query`: compute, scans, dashboard refreshes, alert evaluations, or exports.
- `Cost_network`: replication, cross-region transfers, and egress.

Never multiply a single per-GB rate by total volume and assume that represents the full bill. Separate cost drivers by telemetry type and reconcile against invoices/backend usage reports.

## 6. Hot Storage, Cold Archive, and Purpose-Driven Retention

Hot storage serves data requiring fast queries in daily operations. Archives fit data retained for compliance or long-term reference with rare queries. Aggregation or downsampling fits metrics needed for long-term trend analysis.

| Data | Hot tier | Long-term tier | Volume reduction methods |
|---|---|---|---|
| Logs | Filtered events, essential indexed fields | Compressed archive or delete when purpose expires | Cut duplicate events, drop payloads, trim indexed fields |
| Metrics | Full resolution over operational window | Downsample to minutes/hours or keep aggregates | Cut cardinality, tune scrape intervals |
| Traces | Error/slow traces and sampled successes | Usually keep aggregate metadata or targeted archives | Sampling, cap spans/attributes, short retention |

Not all data belongs in an archive. Once detailed payloads or traces outlive their purpose, policy-driven deletion is usually better than indefinite cold storage. Copies, backups, exports, and caches must also follow the data lifecycle.

## 7. Optimizing the Pipeline Before Sending Data

Trimming data in the application or collector before ingestion is usually far cheaper than filtering after paying ingestion fees. A well-structured pipeline performs:

1. **Normalize:** standardize field names, timestamps, severities, and resource attributes.
2. **Redact:** strip secrets, personal data, and disallowed payloads.
3. **Filter:** drop health checks or repetitive events with no diagnostic value.
4. **Aggregate:** roll repetitive events into counters/summaries where appropriate.
5. **Sample:** apply controlled sampling to traces or debug events.
6. **Batch/compress:** batch and compress payloads before shipping.
7. **Route:** send audit records, operational logs, traces, and metrics to the right backend or tier.

### 7.1. Reducing Logs Without Losing Evidence

For each Spring AI stage, emit a single structured completion event instead of multiple redundant log lines. For instance, one `ai.model.completed` event can hold model, prompt version, token usage, finish reason, retry count, and duration. When deeper inspection is needed, use `trace_id` to jump to the corresponding span.

Do not log entire `ChatRequest`, `ChatResponse`, `Prompt`, message histories, tool arguments, or retrieved documents merely for debugging convenience. Use a field allowlist. When payloads are required, store them separately and log only an `evidence_ref`.

### 7.2. Reducing Metric Cardinality

- Use labels with finite value domains.
- Never attach labels derived from user inputs or per-request generated IDs.
- Cap the set of models, operations, and error types allowed as labels.
- Enable histograms only for metrics requiring percentiles.
- Lengthen scrape intervals for slow-changing metrics when operational needs allow.
- Use recording rules to pre-aggregate expensive queries and long-range dashboards.

Before adding any new label, estimate series count as the Cartesian product of all label value counts. Monitor active series and churn; even a label with few simultaneous values can drive up churn and costs if values rotate constantly.

### 7.3. Optimizing Traces

- Create spans for meaningful operations: retrieval, model calls, tool calls, and downstream dependencies.
- Do not create spans for individual tokens or trivial helper steps unnecessarily.
- Keep helpful attributes such as model, operation, status, and retry count.
- Avoid attaching prompts, responses, user IDs, or documents as span attributes.
- Use parent-child spans and trace context instead of duplicating bulky metadata across every span.
- Apply tail sampling when keeping error/slow traces and collector capacity supports it.

## 8. Monitoring the Observability Budget

An observability cost dashboard should display:

| Panel | Metrics |
|---|---|
| Ingest volume | Log GB/day, spans/day, metric samples/day |
| Active cardinality | Active series, new series, label churn |
| Storage footprint | Hot GB, archive GB, index GB, replica GB |
| Retention | Data by age, remaining retention days, deletion backlog |
| Query usage | Query count, bytes scanned, dashboard refreshes, and query latency |
| Cost | Ingest cost, hot/archive cost, query/network cost, totals by service |
| Top contributors | Loggers/packages, services, environments, or datasets consuming the most volume |

Monitor both absolute levels and growth rates. For example, a 30% jump in active series after a release likely signals a newly introduced metric label. Log ingest doubling while request rates remain flat points to debug logging, event duplication, or accidental payload logging.

### 8.1. Allocating Costs by Service

To allocate costs, attach bounded-cardinality resource attributes such as `service.name`, `environment`, `team`, or `deployment`. You can use `tenant_tier` instead of `tenant_id`. Avoid putting identifying information or personal data in resource attributes.

When multiple services share a collector or backend, define allocation keys for ingest, storage, and queries. You can allocate by GB ingested, active series, or query compute share. Document the allocation rule, because one service may emit heavy telemetry with few queries while another emits light telemetry with heavy querying.

## 9. Example Analysis of a Cost Spike

After deploying a new release of the Spring AI assistant, the observability bill jumped 45% while request volume grew only 5%. Dashboards showed:

- Log ingest increased 70%.
- Active metric series grew 2.5x.
- Trace ingest increased 15%.
- Hot storage grew 30%.

Investigate step by step:

1. Compare log events/request before and after the release. If it spiked, inspect new loggers or duplicate logging inside retry loops.
2. Diff metric schemas. Look for newly added high-variance labels such as `conversation_id` or `document_id`.
3. Inspect trace spans/request and sampling rates. Small growth indicates traces are not the primary cost driver.
4. Check indexed fields, replicas, and retention to explain hot storage growth.
5. Check whether dashboard queries scan full time ranges or refresh excessively fast.
6. Estimate savings from dropping the offending label, trimming duplicate events, and archiving older data.
7. Roll out changes incrementally and verify both cost and diagnostic capability post-optimization.

Never slash sampling or delete logs blindly just to shrink the bill. Before modifying pipelines, identify which signals are essential for SLOs, incident response, security audits, and evaluations. After optimizing, run a simulated incident drill to confirm operators can still locate affected requests and traces.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Estimating only raw log size | Misses indexes, replicas, metadata, and query costs | Measure physical storage and actual invoices |
| Using unique IDs as metric labels | Cardinality explodes rapidly | Keep IDs in logs/traces; use bounded labels in metrics |
| Scraping overly aggressively | Unnecessary sample and network growth | Pick intervals matching freshness needs |
| Enabling all histogram buckets | Multiplies active series | Enable histograms only for required SLO/percentiles |
| Keeping 100% of success traces at high traffic | Trace ingest and storage balloon | Sample intentionally; retain error/slow traces per policy |
| Logging prompts and contexts in every span | Bloated spans, data risk, and high cost | Store metadata and evidence references |
| Cutting retention alone | Shrinks storage without cutting ingest fees | Optimize emission sources and check billing model |
| Archiving without a deletion lifecycle | Data accumulates forever | Enforce final expiration and verify deletion |
| Cutting costs without testing investigations | Missing evidence during incidents | Run incident drills after major changes |

## 11. Practice Exercise

A Spring AI application processes 25 requests/second. Each request produces 4 log events averaging 1.2 KB/event. The system has 1,500 active metric series with a 15-second scrape interval. Each request generates 8 spans averaging 1 KB each, and current trace sampling is 10%.

Perform the following:

1. Calculate raw daily log ingest and 30-day volume.
2. Calculate daily metric samples. Assuming 16 bytes/sample, estimate raw payload volume before overhead.
3. Calculate daily and 30-day trace ingest.
4. Compute total raw volume, then list the multipliers needed to estimate physical storage.
5. Propose changes to cut costs by 30% while keeping error traces, SLO metrics, and diagnostic evidence.
6. Identify high-cardinality metric label risks and how to replace them.
7. Design a dashboard tracking ingest, active series, hot/archive storage, retention, and query costs.
8. Propose an incident drill to verify optimizations did not break traceability.

**Self-verification criteria:** every calculation states clear units and assumptions; raw ingest is distinguished from physical storage; cardinality, indexing, replication, and query costs are accounted for; and every cost-saving measure has a check for its impact on observability quality.

## 12. Pre-Production Observability Checklist

- [ ] Request rate, events/request, spans/request, and active metric series are measured.
- [ ] Daily and monthly log, metric, and trace ingest volumes are estimated.
- [ ] Billing model is verified across ingest, active series, storage, queries, and network.
- [ ] Metric labels have bounded cardinality and contain no request/user IDs.
- [ ] Histograms are enabled only on metrics requiring percentiles.
- [ ] Trace sampling retains error/slow traces per policy and bounds collector buffers.
- [ ] Logs and spans exclude sensitive payloads and unnecessary duplicate data.
- [ ] Compression, batching, indexed fields, and replicas are factored into forecasts.
- [ ] Hot/archive tiers have lifecycles and final deletion dates.
- [ ] Dashboards show ingest, active series, storage, retention, and cost per service.
- [ ] Alerts exist for ingest spikes, cardinality churn, and deletion backlogs.
- [ ] Incident drills run after changing sampling, retention, or metric schemas.

Observability costs are decided the moment telemetry is emitted, not only at storage time. By accurately measuring log event rates, metric cardinality, span volumes, and backend billing drivers, engineering teams can eliminate redundant telemetry, choose suitable tiers and sampling, and still retain the evidence needed to operate and evaluate Spring AI applications.
