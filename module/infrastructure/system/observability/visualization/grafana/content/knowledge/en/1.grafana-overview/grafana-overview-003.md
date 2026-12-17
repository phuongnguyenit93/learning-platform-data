# Distinguishing Grafana from Where Metrics, Logs, and Traces Are Collected and Stored

## Lesson Objectives

When starting to observe a system, a common question is: "I already installed Grafana, why does my dashboard still have no data?" The root cause is confusing the **query and visualization tool** with the **systems that generate, collect, and store** observability data (telemetry).

After this lesson, learners will be able to:

- Distinguish the **instrumentation → collection → storage/query backend → visualization/analysis** layers in an observability system.
- Explain the responsibilities of **Grafana**, **Prometheus**, **Loki**, **Tempo**, and collectors such as **Grafana Alloy** or **OpenTelemetry Collector**.
- Trace the path of **metrics, logs, and traces** from an application to dashboards or Explore, and pick the right place to check when signals are missing.
- Identify which configurations Grafana stores versus the telemetry data stored by specialized backends.

Scope: Grafana serves as the query and visualization layer across multiple data sources for incident analysis; the illustrative backends are Prometheus (metrics), Loki (logs), and Tempo (traces) alongside compatible collectors. Deployments using other backends follow the same separation of roles.

## 1. Four Roles Commonly Confused

A complete observability stack typically involves four roles. In practice, a single product may cover more than one role, so you should distinguish **functions** before naming tools.

| Role | Question Answered | Examples | What Happens If Missing? |
| --- | --- | --- | --- |
| **Signal emission (instrumentation)** | What observability data is generated and with what attributes? | App exposes `/metrics` endpoint; writes logs; OpenTelemetry SDK creates spans | Collectors cannot invent business request counts, stack traces, or call flows the app never measured/logged |
| **Collection and forwarding (collection/pipeline)** | How is data pulled/received, filtered, labeled, and shipped? | Prometheus scrape; Grafana Alloy; OpenTelemetry Collector; log shipper | Data stays local to the app/host or never reaches the backend |
| **Ingestion, storage, and querying (backend)** | Where does data live, how long is it retained, and what language queries it? | Prometheus TSDB/Mimir for metrics; Loki for logs; Tempo for traces | Grafana has no historical data to query, even if dashboards are built properly |
| **Querying, correlation, and presentation (frontend)** | How do operators view, compare, investigate, and share results? | **Grafana** with data sources, Explore, dashboards, panels, links, and alerting | Data may still be collected/stored in backends, but lacks a unified analysis interface |

**Core point:** In a self-managed Grafana setup, Grafana primarily **connects to backends and issues queries** to fetch data for display. Creating a dashboard **does not make Grafana automatically collect requests, read application logs, or store traces**.

Grafana maintains its own database to manage **dashboards, organizations, users, data source configurations, alert rules, and other metadata**. That is separate from storing application telemetry. Some features may maintain state or caches depending on version/configuration, but they do not replace dedicated metrics, logs, and traces backends.

## 2. Three Signal Types: Metrics, Logs, and Traces

| Signal | Typical Data Shape | Question Answered Best | Common Backends | Query Language |
| --- | --- | --- | --- | --- |
| **Metric** | Numerical value over time with labels; e.g., request count, error rate, latency | **When, how much, and what is the trend?** | Prometheus, Mimir, or compatible metrics sources | PromQL (with Prometheus/Mimir) |
| **Log** | Event record with timestamp and message/attributes; e.g., DB connection error | **What specific event occurred?** | Loki or compatible log backends | LogQL (with Loki) |
| **Trace** | A series of parent–child spans for a request traversing services | **Where did the request go, and which step was slow or failed?** | Tempo or compatible distributed tracing backends | TraceQL (with Tempo) |

Example: the `checkout-api` system starts returning HTTP 500. Metrics show the error rate jumping at 09:10; logs record `database connection timeout`; traces reveal the span calling `payments-db` took an unusually long time. The three signals reinforce one another, yet **you cannot derive all details of one signal solely from another**.

### Data Flow Diagram

```mermaid
flowchart LR
    M["App / exporter<br/>exposes metrics"] -->|HTTP scrape| P["Prometheus<br/>collects + stores metrics"]
    L["App / host<br/>writes logs"] --> A["Alloy / OTel Collector<br/>receives, processes, forwards"]
    T["App with tracing SDK<br/>exports spans via OTLP"] --> A
    A -->|push logs| K["Loki<br/>stores + queries logs"]
    A -->|push traces| E["Tempo<br/>stores + queries traces"]
    G["Grafana<br/>Explore / Dashboard / Alerting"] -.->|PromQL| P
    G -.->|LogQL| K
    G -.->|TraceQL| E
```

Solid arrows represent **data emission/collection flows**; dashed arrows represent **Grafana querying backends when users open panels or Explore**. The diagram depicts one deployment pattern, not a mandatory topology: Alloy can scrape metrics and forward them via remote write to a metrics store, and Prometheus can also forward data to external metrics backends.

### An Important Distinction: Prometheus Plays Two Roles

In a standard setup, a Prometheus server **both scrapes metrics from targets and stores samples in its TSDB**. Thus, Prometheus acts as both a collection component and a metrics backend. By contrast, Loki typically **receives logs pushed by an agent/collector**, and Tempo typically **receives spans through a tracing pipeline**. Do not mechanically assume logs or traces use the same `/metrics` scraping pattern as Prometheus.

## 3. Tracing Each Signal Type from Application to Grafana

### 3.1. Metrics: Application → Prometheus → Grafana

Suppose `checkout-api` exposes a counter `http_requests_total` with a `status` label. Prometheus is configured to discover targets and periodically scrape the metrics endpoint. It writes timestamped samples to its time-series store and serves PromQL queries. When a Grafana panel loads, the Prometheus data source receives the query, runs it against the backend, and returns results.

Example query calculating average **HTTP 5xx requests per second** over a 5-minute window:

```promql
sum(
  rate(http_requests_total{job="checkout-api", status=~"5.."}[5m])
)
```

Explanation:

1. `http_requests_total` is a monotonically increasing counter emitted by the application or exporter.
2. `status=~"5.."` selects only series with HTTP 5xx status codes.
3. `rate(...[5m])` estimates the per-second rate of counter increase over 5 minutes.
4. `sum(...)` sums the matching series.

**Note:** The metric name and `job`, `status` labels here are illustrative; real systems may use `http_server_requests_seconds_count`, `http_response_status_code`, or names defined by their instrumentation library. Verify actual metric and label names in Prometheus before copying queries.

| Task | Responsible Component |
| --- | --- |
| Recording HTTP request counts | Application / exporter |
| Scraping metrics endpoints periodically | Prometheus (or a collector configured to scrape) |
| Storing samples and enforcing retention | Prometheus TSDB or the metrics backend in use |
| Computing `rate`, `sum` via PromQL | Metrics backend query engine |
| Plotting lines, selecting time range and variables | Grafana |

You can test PromQL in **Grafana Explore** first, then place the verified query into a time-series panel. If a scrape target is `DOWN` or emits no metrics, editing the dashboard will not make data samples appear.

### 3.2. Logs: Application → Collector → Loki → Grafana

Applications write logs to stdout, journal, or files. A collector (such as Grafana Alloy) reads configured sources, optionally attaches service/environment metadata, and forwards logs to Loki. Loki ingests and stores log payloads in chunks while indexing primarily **log stream labels**, rather than building a full-text index over every word in every line.

An illustrative log entry:

```json
{
  "time": "2026-01-15T09:10:05Z",
  "level": "error",
  "service": "checkout-api",
  "message": "database connection timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Example LogQL filtering lines containing `timeout` in streams labeled with `service`:

```logql
{service="checkout-api"} |= "timeout"
```

To count matching lines over a 5-minute window:

```logql
sum(
  count_over_time({service="checkout-api"} |= "timeout" [5m])
)
```

In the second query, `{service="checkout-api"} |= "timeout" [5m]` acts as a LogQL log-range expression; the result is a **count of log lines**, which does not necessarily equal the number of failed requests (a single request might log multiple lines, or none).

**Important distinction:** The `service` label only exists if the pipeline actually creates or maps that label. With OpenTelemetry, the source attribute might be `service.name` and get transformed when ingested into Loki. Do not treat this example as a claim that every system uses identical label names.

Fields like `trace_id` usually have very high cardinality; you should not turn them into **indexed labels** in Loki. Instead, keep them in the log payload or structured metadata and configure trace linking in Grafana.

### 3.3. Traces: Instrumentation → Collector → Tempo → Grafana

Tracing requires instrumenting the application to emit spans and **propagate trace context across services**. An OpenTelemetry library or compatible instrumentation generates traces and exports spans over protocols such as OTLP to a collector, which forwards them to Tempo. Tempo organizes, stores, and serves trace queries.

Example structure of a traced request:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
POST /checkout                       920 ms
  ├─ validate-cart                    35 ms
  ├─ reserve-inventory               110 ms
  └─ charge-payment                  760 ms
       └─ query payments-db          710 ms
```

In Explore, the Tempo data source can search for error spans belonging to a service using TraceQL:

```traceql
{ resource.service.name = "checkout-api" && span:status = error }
```

A trace shows step relationships and individual span durations. Grafana displays the waterfall/trace detail returned by the backend; Grafana **cannot infer** these spans from CPU charts or logs if the application is not instrumented to send traces.

A system may use **sampling** to retain only a fraction of traces; therefore, metrics might show 1,000 failed requests while Tempo stores traces for only a subset. When a specific trace is missing, check context propagation, sampling, the collector, and retention before assuming Grafana is broken.

## 4. What Is Grafana Actually Responsible For?

In the Grafana dashboard design module, the following capabilities belong to the query/visualization layer or Grafana operational configuration:

| Grafana Component | Function | What Not to Confuse It With |
| --- | --- | --- |
| **Data source** | Defines backend URL/endpoint, authentication, plugin choice, and query options | A local copy of all metrics/logs/traces |
| **Explore** | Test and refine PromQL, LogQL, TraceQL; run ad-hoc data investigation | A host telemetry collector |
| **Dashboard / panel** | Runs queries over time range/refresh and renders tables, charts, logs, etc. | Long-term historical storage replacing backends |
| **Variables** | Select `env`, `service`, `cluster` to reuse dashboards | Commands that rewrite labels inside stored data |
| **Transformations** | Transform or join query results for visualization | Tools that modify raw data in Prometheus/Loki/Tempo |
| **Data links / correlations** | Navigate from metrics to logs/traces, or from a log with trace ID to Tempo | Automatically generating missing logs/traces in the pipeline |
| **Grafana Alerting** | Evaluates rules against supported data sources and manages contact points/policies | Replacing all collection/storage; or assuming all alert rules live inside Grafana |
| **Provisioning** | Manages data sources, dashboards, and select settings via files/IaC | Automatically provisioning external telemetry storage backends |
| **Access permissions** | Manages Grafana access by org, folder, dashboard, and edition capabilities | Guaranteeing Grafana permissions directly enforce every backend access control |

In Grafana, each data source is essentially **a connection to where data resides**. A single dashboard can easily contain three panels: one querying Prometheus, one querying Loki, and one querying Tempo. Queries execute on the respective backends; data availability depends on the backend, network, credentials, time range, and collection pipeline.

Grafana Alerting and backends can also have **separate rule mechanisms**: for example, Prometheus has its own recording/alerting rules. Know where rules are evaluated and stored before troubleshooting missing alerts.

### Exception to Understand Properly: Grafana Cloud

**Grafana OSS/self-managed** is a frontend application that connects to backends you operate. **Grafana Cloud** is a broader managed service that can also provide managed metrics, logs, and traces backends. Saying "send data to Grafana Cloud" means data actually goes to **Cloud-provided backend services**, not that a dashboard turns itself into a database. Do not apply the statement "Grafana does not store telemetry" blindly across all of Grafana Cloud.

## 5. Analyzing an Incident Using All Three Signals

Scenario: after deploying a new release, `checkout-api` p95 latency spikes suddenly and users encounter HTTP 500 errors.

1. **Start with metrics:** Open the latency/error-rate panels, select the incident time window, and set `service=checkout-api`. Identify when the issue began and its impact scope. If needed, verify the query in Explore against Prometheus.
2. **Pivot to logs:** Keep the same time window and corresponding service label; query Loki for `timeout`, `error`, or exceptions. Filter to the right log stream before scanning line contents.
3. **Jump to traces:** Grab a `trace_id` from a log line or a metric exemplar (if present); use a data link or derived field to open it in Tempo. Check which span took the most time or errored.
4. **Cross-check root cause:** If the trace shows `payments-db` bottlenecked, inspect DB connection metrics, DB logs, and deployment events before concluding.
5. **Preserve findings:** Create or refine dashboards, annotations, and links for future investigations; fix the underlying bug in the application, dependency, or pipeline.

**Correlation does not happen by itself.** Smooth navigation across the three signals requires consistent timestamps, service/environment labels, trace context propagation, and a `trace_id` field, along with configured data links, derived fields, or correlations in Grafana. Metric exemplars only appear if the metrics pipeline supports and actively emits them.

### Quick Diagnostic Map

| Symptom | First Check | Component Usually Needing a Fix |
| --- | --- | --- |
| Grafana cannot connect to data source | Endpoint, DNS, TLS, permissions, authentication, health check | Grafana ↔ backend connectivity |
| Data source test succeeds, yet metrics panel has no data | Time range, PromQL, actual metric/label names, Prometheus targets and scrape status | Query or metrics collection path |
| No new logs appear | Is collector reading the right file/stdout, labels, tenant, pushing to Loki, time range | Logging pipeline / Loki |
| Traces do not appear | Instrumentation, context propagation, OTLP endpoint, collector, sampling, retention | Tracing pipeline / Tempo |
| Both logs and traces exist, but cannot jump between them | Is a valid trace ID present; are mapping, derived fields, and data links configured properly | Grafana correlation config and telemetry metadata |
| Dashboard disappears after redeployment | Is Grafana's database persistent; check provisioning and where JSON/dashboards are stored | Grafana configuration/metadata |
| Dashboard loads slowly | Query cost, overly wide range, high series/stream count, backend load, refresh interval | Query design and backend capacity; sometimes panel config |

Never conclude a root cause from a single "No data" message. Distinguish **not collected**, **not stored/retained**, **wrong query**, and **wrong Grafana display context**.

## 6. Deployment and Operational Responsibilities

When designing observability, make decisions at the right layer:

- **Instrumentation:** Choose metric names, labels, and granularity; structure logs; create spans; attach `service.name`, environment, and trace context. Avoid putting sensitive data into logs or attributes.
- **Collection:** Decide between scrape and push; configure endpoints, credentials, retry/buffering, filtering, label processing, and rate limits. Alloy/OTel Collector can handle multiple signal types, but only explicitly configured pipelines run.
- **Storage:** Set retention, scaling, cardinality/ingestion limits, tenant isolation, access policies, and budget. Prometheus TSDB, Loki, and Tempo have different storage and query mechanics.
- **Grafana:** Configure data sources; design dashboards, variables, and transformations; standardize cross-signal links; manage permissions, provisioning, and appropriate alert rules.

Pay special attention to **retention**: changing the Grafana time picker from "1 hour" to "30 days" **cannot bring back** data that the backend already expired and deleted.

### Common False Conclusions

| Statement | Assessment | Why? |
| --- | --- | --- |
| "Installing Grafana automatically gives me metrics, logs, and traces." | **False** | Instrumentation, collection, backends, and connections are still required |
| "Prometheus only draws charts." | **False** | Prometheus server usually scrapes and stores metrics, and provides PromQL |
| "Loki stores logs and builds a full-text index of all log text." | **False** | Loki primarily indexes labels; line contents are still searchable within selected streams |
| "Tempo generates traces just by knowing an app's URL." | **False** | A trace source and proper ingestion pipeline are required |
| "Grafana saves dashboards, so it also saves all plotted data samples." | **False** | Dashboard metadata and telemetry samples are two separate types of data |
| "The three signals are always linked automatically." | **False** | Shared metadata, propagation, and correlation settings are needed; sampling can also affect coverage |
| "Grafana can query sources outside the LGTM stack." | **True** | Data source plugins support many other compatible backends |

## 7. Thought Exercises and Self-Check

**Exercise 1 — Role Assignment.** An ops team has three tools: `Grafana`, `Prometheus`, and `Alloy`. An application already exposes `/metrics`. Identify which tool can scrape and store metrics in a standard Prometheus setup, which tool can build a telemetry forwarding pipeline, and which tool renders panels.

**Exercise 2 — Finding the Break.** An HTTP 5xx panel displays data, but Loki Explore finds no `timeout` logs. Name at least three possible causes other than "the dashboard is broken."

**Exercise 3 — Picking the Signal.** To answer "How many failed requests occurred in the last 5 minutes?", "What was the exact exception?", and "Which step in the call chain was slowest?", match each to the appropriate signal type.

**Exercise 4 — Evaluating a Claim.** If changing the time picker to 90 days shows no data older than 15 days, will creating a new dashboard fix it? What should you check?

**Reference Answers:**

1. Prometheus typically scrapes and stores time series; Alloy is a collector/pipeline that can be configured to scrape/forward; Grafana queries and displays results.
2. Examples: the collector is not reading the right log source; logs are not reaching Loki; wrong time range or label selected; pipeline dropped logs; backend retention expired; or no `timeout` log line was actually emitted.
3. Respectively: **metrics → logs → traces**.
4. No. Check retention and historical query capabilities at the metrics/logs/traces backend, the time range, and the query; dashboards cannot recover expired data.

## 8. Summary and Further Reading

One way to verify responsibilities is to ask three questions for each component: **Who extracts data from the application? Who holds the data and executes queries? Who helps humans inspect and analyze the results?** In a common setup: Prometheus scrapes/stores metrics, a collector ships logs/traces to Loki/Tempo, and Grafana queries them all through data sources to drive incident investigation.

Official references:

- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/)
- [Prometheus — Overview](https://prometheus.io/docs/introduction/overview/)
- [Grafana Loki — Overview](https://grafana.com/docs/loki/latest/get-started/overview/)
- [Grafana Tempo — Documentation](https://grafana.com/docs/tempo/latest/)
- [Grafana Alloy — Introduction](https://grafana.com/docs/alloy/latest/introduction/)
