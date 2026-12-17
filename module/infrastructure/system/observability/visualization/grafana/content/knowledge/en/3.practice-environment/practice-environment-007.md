# Distinguishing Sample Data from Live System Telemetry

When learning Grafana, learners often start with prebuilt dashboards, simulated datasets, or replayed examples to practice quickly. These charts can look remarkably like real operational telemetry: CPU curves, error rates, latency spikes, warning logs, or even traces simulating a failed request. Yet **a plausible-looking chart does not prove it reflects a live, operating system**.

This lesson belongs to the **Practice Environment** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module focuses on designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources—using Explore, panels, variables, transformations, signal correlation, permissions, and provisioning in incident analysis. Therefore, before interpreting any chart, answer the foundational question: **Where does this data come from, which environment does it represent, and how fresh is it?**

After this lesson, you can:

- Distinguish static sample data, synthetic data, replayed data, live test-environment telemetry, and production system telemetry.
- Verify a Grafana panel's provenance via data source, query, labels, timestamps, and collection pipeline.
- Understand why continuously updating data can still be synthetic, while real data can arrive delayed or stop updating.
- Separate dashboards used for **UI practice** from dashboards trustworthy enough to **evaluate service health**.
- Design safe, reproducible labs with clear data-source verification criteria.

## 1. Two Identical Charts Can Mean Completely Different Things

Suppose two panels both display p95 latency for the `checkout` service jumping from 200 ms to 2 s over 15 minutes:

- **Panel A** uses Grafana's **TestData DB** to generate an incident-shaped curve for practicing thresholds and reading time series.
- **Panel B** queries Prometheus scraping metrics from a `checkout` service running in production.

Their curves may look identical, yet their meaning is worlds apart. Panel A proves you built and read the visualization. Panel B can help diagnose a real incident **provided** the data source, environment labels, timestamps, and collection pipeline are trustworthy. Equally, Panel B could be reading stale series, a staging environment, or a mislabeled test exporter.

Never equate **"Grafana renders a chart"** with **"the system is healthy or experiencing an incident"**.

### Concepts to Distinguish

| Data Type | Origin | Time Behavior | Good For | Do Not Infer |
| --- | --- | --- | --- | --- |
| **Static sample** | CSV, JSON, snapshots, fixture files, example tables | Values and timestamps are usually fixed | Learning panels, transformations, postmortem walkthroughs | Current service state |
| **Synthetic / simulated** | Data generators, TestData DB, metric/log/trace scripts | Can emit fresh points continuously | Practicing dashboards, test alerts, layouts, drilldowns | Real user impact |
| **Replayed** | Historical telemetry re-ingested into a pipeline | Timestamps may be original or shifted to present | Reproducing past incidents, testing queries | That an incident is happening right now |
| **Live test/staging telemetry** | Apps, exporters, and collectors in non-prod environments | Can update near real time | Validating instrumentation and telemetry pipelines | Production health |
| **Production telemetry** | Production apps, exporters, and collectors | Usually near real time, with pipeline lag | Investigating service health if provenance is verified | Full coverage or root cause from a single panel |

**"Real data"** does not automatically mean **"production"**: logs from a running staging service are real logs *of staging*. Conversely, synthetic records written into a production Prometheus or Loki instance remain synthetic in substance.

**Grafana Live** refers to Grafana's streaming/live-update capability. It does not certify that incoming data comes from production workloads; a synthetic stream can also push updates continuously. Separate *the transport/refresh mechanism* from *the measurement's source*.

## 2. Verify Across Five Dimensions, Never Rely on Dashboard Titles

A panel usually shows only numbers. To trust its operational meaning, check at least five dimensions:

| Verification Dimension | Practical Question | Example Evidence |
| --- | --- | --- |
| **Origin** | Who or what emitted the record? | Live service, TestData DB, replay script, exporter, collector |
| **Environment** | Does it belong to lab, dev, staging, or prod? | Data source, endpoint, tenant, labels `environment`, `cluster`, `service` |
| **Time** | When did the event happen, and when did Grafana receive it? | Sample timestamp, log event time, ingestion time, time picker, lag |
| **Collection path** | Which pipeline measured, shipped, filtered, or sampled it? | Prometheus scrape/remote write, Loki agent/collector, Tempo tracing pipeline |
| **Intended use** | Is this trustworthy for UI practice or operational decisions? | Reliability, coverage, freshness, alert rules, access controls |

Names like `Prometheus-Prod`, labels like `env="prod"`, or a **LIVE** badge on a dashboard are *hints*, not independent proof. Data sources get misnamed, labels get misapplied, and queries can accidentally point at test datasets.

### Data Provenance Chain

```mermaid
flowchart LR
    A["Application / workload"] --> B["Instrumentation / exporter"]
    B --> C["Collector / agent / scrape"]
    C --> D["Storage: Prometheus, Loki, Tempo"]
    D --> E["Grafana data source"]
    E --> F["Panel / Explore"]
    G["Generator / fixture / replay"] --> C
    H["TestData DB"] --> E
```

Tracing a full pipeline answers *where data traveled*, yet you must still inspect the starting point: a collector may receive telemetry from a real workload **or** from a generator. Both can feed the exact same panel.

## 3. Common Sample Data Sources in Grafana Labs

### 3.1. TestData DB

Grafana ships a **TestData DB** data source for testing and demos. Depending on version and configuration, it provides scenarios generating time series, tables, and other patterns. Learners can use it when Prometheus or instrumented apps are not yet available.

TestData DB is great for:

- Testing Time series, Stat, Table, Thresholds, and Field options.
- Observing how `No data`, fluctuating curves, or anomalies render using controlled inputs.
- Practicing transformations, variables, or data links when a scenario supplies the needed shape.

**Limitation:** TestData DB outputs do not reflect real CPU, HTTP requests, or application errors just because a panel is titled as such. Depending on the scenario, new values may still generate every time you refresh.

### 3.2. Files, Snapshots, and Preloaded Data

CSVs/JSONs, dashboard snapshots, or files loaded via compatible data sources/plugins provide stable exercises—especially for tables and transformations. Note that file-import capabilities depend on installed plugins and Grafana versions; not all environments support identical import flows.

A snapshot freezes **the data rendered at capture time**. Reopening a snapshot does not mean Grafana is querying the upstream backend live; for current data, open a dashboard backed by live data sources and queries.

### 3.3. Generators and Replays Pushed into Telemetry Pipelines

A script can send test requests to a lab app, or push crafted metrics/logs/traces straight into collection pipelines. Those records carry current timestamps and land in Prometheus/Loki/Tempo, yet **what is being measured may be purely a test scenario**.

Distinguish two cases:

1. **Generating test workload:** a script sends HTTP requests to a running lab service; metrics measured by the service genuinely reflect that test workload.
2. **Generating synthetic records:** a script emits metrics/logs/traces directly with no underlying business event; record values are dictated by the generator.

Both are useful, provided you label them as **lab/test** and document what generated the data to prevent mistaking them for real user traffic.

## 4. How to Audit Any Panel in Grafana

In training environments, instructors may supply sample dashboards. Follow this workflow to verify provenance before interpreting values.

### Step 1 — Read the Dashboard Context

Inspect the **title**, description, folder, tags, time picker, variables, and existing notes. A well-structured dashboard clearly indicates tags like `DEMO`, `LAB`, `STAGING`, or `PROD` and the service it represents.

This is only orientation. UI labels can become stale after cloning dashboards, swapping data sources, or redeploying; always inspect the underlying query next.

### Step 2 — Inspect the Panel's Data Source and Query

From the panel menu, open the editor or **Inspect → Query/Data** if version and permissions allow. Record:

- The exact data source selected (ideally including UID or connection type if visible).
- The actual query with variable values resolved.
- Label filters for `service`, `environment`, `cluster`, `namespace`, `job`, or equivalents.
- Any **transformations**, expressions, mixed data sources, or overrides altering displayed meaning.
- Time range and query options, including panel-level time overrides differing from the dashboard.

For instance, if a panel titled **Checkout errors – prod** queries `job="demo-generator"` or uses **TestData DB**, the title alone does not make it production error data.

If you lack permission to view query definitions, explicitly note **data source unverified** and ask an administrator rather than guessing from chart shapes.

### Step 3 — Check Data Source Configuration and Ingestion Targets

With sufficient permissions, inspect connection configs for Prometheus, Loki, Tempo, or compatible sources. URLs/endpoints, tenants, organizations, clusters, and provisioning routes help confirm the real environment.

Notes:

- **URLs/UIDs identify the query target**, not whether every record inside was emitted by a real app. A single endpoint can mix test and production data if not properly isolated.
- You do not need to view or copy API keys, passwords, or tokens to verify provenance; compare only non-sensitive metadata like target environment and label conventions.
- Without admin permissions on data sources, learners can still verify queries, labels, and observed records—just document that limitation.

### Step 4 — Verify Timestamps and Freshness

Check **the event/measurement timestamp**, not merely when you clicked refresh. For example, a panel can repeatedly query static historical data and redraw every 10 seconds.

- For metrics, inspect the latest sample timestamp, scrape interval, and whether a series has gone stale.
- For logs, compare timestamps inside the log payload against event times and Loki ingestion times if recorded.
- For traces, check trace start times, span durations, and sampling; seeing a recent trace does not mean every request was captured.
- For replayed data, check whether timestamps retain historical values or were rewritten to current time.

Never rely solely on a spinning refresh icon, a dense Time series line, or a `Data source connected` status to claim data is fresh.

### Step 5 — Cross-Check Across More Than One Signal

If a dashboard claims to reflect a live running system, verify at least one corroborating piece of evidence: HTTP request rates move when valid lab workload runs; matching logs appear; a trace matches the service and timestamp; or scrape/ingestion status confirms active collection.

Cross-checks strengthen confidence in origin and coverage without being foolproof—for example, a **single** synthetic generator might emit both metrics and logs simultaneously, or different pipelines may lag differently.

## 5. Metrics: Reading Prometheus in Context

Suppose a lab has Prometheus and a `checkout` service instrumented to expose counter `http_requests_total` with labels `job`, `environment`, `code`. These metric/label names are **illustrative assumptions**; replace them with actual names from your lab.

### Were Requests Recorded Recently?

```promql
sum(
  rate(
    http_requests_total{
      job="checkout",
      environment="lab"
    }[5m]
  )
)
```

If the result rises when sending test traffic to the lab service, that **supports** data coming from the lab workload. Still, it does not prove real users sent the traffic—a load generator may have driven it.

An empty result could mean no matching series exist, different metric names, mismatched labels, unscraped exporters, or too few requests within the 5-minute window. Never interpret "No data" as "0 requests."

### Is Prometheus Scraping the Target?

```promql
up{job="checkout"}
```

When a target exists and is scraped, `up = 1` means the latest scrape succeeded, and `up = 0` means it failed. It does **not** prove the application handles business requests, guarantee all expected metrics exist, or detect targets missing from scrape config altogether.

To inspect the latest sample timestamp of a series:

```promql
timestamp(up{job="checkout"})
```

To check sample age at evaluation time:

```promql
time() - timestamp(up{job="checkout"})
```

The result unit is **seconds**. This measures the age of **the `up` sample returned by Prometheus**, not individual HTTP requests or internal app timestamps. If a target disappears long enough, the series stops being returned rather than reporting an arbitrarily large age. Run these checks in **Instant** query mode for easy reading.

### Why Doesn't Metric Shape Alone Prove Origin?

A generator can emit `http_requests_total` labeled `environment="prod"`, and Prometheus will happily store it. Conversely, a real production service might show sparse points due to long scrape intervals, wrong query filters, or remote-write lag. Combine three facts:

1. **Measurement:** metric name, value, timestamp, labels.
2. **Collection path:** exporter/collector, target, scrape or ingestion.
3. **Measured subject:** live workload, load test, synthetic generator, or replayed dataset.

## 6. Logs: Separating Live, Test, and Replayed Records

In Loki, a label selector locates **stored log streams**, without inherently proving which environment emitted them. For example:

```logql
{service_name="checkout", environment="lab"} |= "timeout"
```

This searches log lines containing `timeout` within streams matching those labels—usable only if your pipeline attaches them. With JSON logs, `| json` parses fields like HTTP status, request ID, or trace ID, though exact field names vary by application.

To determine origin, check:

- Do records carry fields identifying environment, service, instance, version, or emitter?
- Do log timestamps align with actions actually performed in the lab?
- Were logs produced by real requests hitting a lab service, printed deliberately by a generator, or re-ingested from historical logs?
- Can logs be correlated with matching requests/traces, and do identifiers propagate across services?

A replayed log archive might contain "production failure" messages from last month while appearing in today's active Loki instance. Neither **message text** nor **storage location** alone proves a new production incident.

Never inject personal data, tokens, or sensitive business payloads into lab logs. High-cardinality values like request IDs or trace IDs are generally unsuitable as indexed Loki stream labels.

## 7. Traces: Per-Request Evidence and Sampling Caveats

Tempo or a compatible tracing backend holds traces/spans sent by instrumentation or generators. Example TraceQL query for spans associated with `checkout`:

```traceql
{ resource.service.name = "checkout" }
```

In Grafana Explore, inspect the trace waterfall, participating services, timings, and metadata to verify request execution. Interpret within proper bounds:

- **Traces from a running lab app:** reflect real request execution inside the lab, whether triggered by a learner or a load tool.
- **Synthetic traces:** simulate inter-service calls and span durations; great for practicing waterfall reading, but not proof those calls occurred.
- **Replayed traces:** may carry historical service names, errors, and latencies; check original timestamps and replay scripts.
- **Sampled production traces:** represent only a subset of requests; you cannot compute overall service error rates solely from counting error traces found.

A fresh trace may also carry `deployment.environment="lab"` or arrive from another environment via collector routing. Cross-check **resource attributes**, ingestion destinations, and trace IDs linked to logs/requests in the target environment.

## 8. Common Misconceptions: Fresh Data That Is Not Live Production Telemetry

| Observation | Premature Conclusion | How to Verify |
| --- | --- | --- |
| Panel refreshes every 5 seconds | Fresh production measurements arrive every 5s | Check latest sample timestamp, query, and source |
| `up = 1` | The service is completely healthy | Check requests, SLIs, business errors, and health checks |
| Data source named `PROD` | Every record inside is production data | Verify endpoint, tenant, labels, and emitters |
| Smoothly fluctuating CPU curve | A real machine's CPU is fluctuating | Inspect generator/TestData DB and collection path |
| Log with `ERROR` level | Production is failing right now | Check environment, timestamp, and emitting process |
| Tempo shows error traces | Global error rate is spiking | Check sampling policies and aggregate metrics |
| Dashboard snapshot shows an alert | The alert is currently firing | Open live data source and inspect active alert state |
| Metric shows No data | No incident is occurring | Check targets, scraping, labels, and query permissions |
| Metric carries recent timestamps | All telemetry is real-time | Check ingestion lag, clock skew, and query window |

A signal can be **real yet stale**, **fresh yet synthetic**, **real in staging**, or **real in production yet non-representative**. Making these distinctions prevents false conclusions during drills and incident response.

## 9. Designing Lab Dashboards That Avoid Operational Confusion

Use naming and metadata conventions right on the dashboard rather than relying on verbal explanations outside class.

| Element | Lab Suggestion | Rationale |
| --- | --- | --- |
| Dashboard title | `[LAB] Checkout - Metrics`; `[DEMO] Synthetic Traffic` | Makes context obvious in lists |
| Panel description | Explicitly note synthetic, fixture, or scrape source | Prevents newcomers from guessing from titles |
| Variables | `environment`, `service`, `cluster` where labels exist | Reduces accidental cross-environment queries |
| Data sources | Stable UIDs, clear environment names, isolated targets | Avoids pointing at wrong backend after cloning/provisioning |
| Time notes | Document static/replay bounds and recommended window | Prevents mistaking replays for live events |
| Links | Preserve environment, service, and time range on drilldown | Prevents losing context when opening Explore |
| Permissions | Scope folder/data source access by environment | Protects real systems from unintended edits |

Whenever possible, separate lab data sources or tenants from production. If sharing storage infrastructure is unavoidable, enforce reliable labels, strict collector routing, and real access controls; variable names are **not** data isolation mechanisms.

**Provisioning:** For repeatable labs, version-controlling dashboard JSON and data source configs gives learners a consistent baseline. When promoting from lab to staging or production, audit every data source UID/endpoint, variable default, label, and link. A dashboard cloned from production into a lab may still point to production sources if not properly updated.

**Notifications and alerting:** If a lab exercises alerting, mark rules clearly as tests and route them to test notification channels so synthetic alerts never wake on-call responders. Create or edit alert rules strictly within lab permissions and guidelines.

## 10. Hands-On Exercise: Auditing the Provenance of Two Panels

### Scenario

Your instructor provides two panels temporarily titled **Checkout request rate**:

- **Panel A:** backed by TestData DB or a confirmed synthetic generator showing recent fluctuating data.
- **Panel B:** querying lab Prometheus for request metrics from a running test service.

If TestData DB or Prometheus is unavailable in your environment, perform the inspection using prepared screenshots/configs and sample exports, clearly noting what could not be verified live.

### Steps

1. **Read the dashboard:** record title, folder, description, time range, variables, and auto-refresh setting. Draw no provenance conclusions from the title alone.
2. **Inspect panels:** identify data source type, query, filters, and transformations. Document concrete evidence proving A is synthetic and B queries Prometheus.
3. **Check timing:** record the latest timestamp and compare it to current observation time. Switch the time picker from 15 minutes to 1 hour; describe how the view changes and any interpretation caveats.
4. **Verify B:** if permitted to generate **lab** workload, send designated test requests and observe the request rate (and optionally `up`). If not allowed to generate load, inspect existing data and note "unverified via load change."
5. **Cross-check logs/traces (if available):** open Explore for the same service, environment, and time window; search for matching logs or traces. Do not assume correlation links are pre-configured.
6. **Relabel accurately:** update descriptions or propose clearer titles reflecting true origin: `[DEMO] Generated request rate` and `[LAB] Checkout request rate`. If lacking edit permissions, draft a change proposal.
7. **Write a conclusion:** state evidence of origin, freshness, environment scope, confidence level, and remaining unknowns.

### Audit Worksheet Template

| Field | Panel A | Panel B |
| --- | --- | --- |
| Data source / UID | Fill from inspection | Fill from inspection |
| Query / generator | Fill from inspection | Fill from inspection |
| Service and environment | Fill or mark unknown | Fill or mark unknown |
| Latest timestamp | Fill from observation | Fill from observation |
| Data generation path | Synthetic/fixture/replay? | Exporter/collector/scrape? |
| Corroborating evidence | Generator scenario | Target, traffic, logs, traces if any |
| Sufficient basis for operational decisions? | Yes/No and why | Yes/No and why |
| Unverified limitations | State explicitly | State explicitly |

### Example Acceptable Answer

> "Panel A pulls from TestData DB for visualization testing; although fresh points appear on refresh, I have no evidence of an underlying live service. Panel B queries lab Prometheus with the `checkout` label, and the request rate responds to test workload. This indicates Panel B reflects the running lab service, though it says nothing about production. I would still verify target configs and the collection pipeline before relying on it operationally."

This example deliberately separates **what was observed**, **what can be inferred**, and **unverified limitations**.

## 11. Self-Check Questions

**1. A panel uses TestData DB and refreshes continuously. Is it production data?**  
No. Fresh data points only show the generator and Grafana are updating; the origin remains synthetic.

**2. Should real logs from staging be classified as sample data?**  
They are real logs of the staging environment. When using them in exercises, label the environment accurately and never draw conclusions about production health.

**3. If `up{job="checkout"}` equals 1, can we conclude `checkout` is serving end users normally?**  
No. That value only means the target scrape succeeded. You must also inspect SLIs such as request success/error rates, latency, and business behavior.

**4. A trace shows service `checkout`, a recent timestamp, and an error status. Is that enough to declare a production outage?**  
Not yet. Verify trace origin, environment, sampling, and cross-check metrics and logs across the same time range.

**5. Why must we inspect a panel's query instead of trusting the dashboard title?**  
Because titles and descriptions can be copied or mislabeled. The query, data source, and labels reveal what data is actually being fetched.

## Summary

In Grafana, a **chart** merely visualizes query results, whereas **origin and operational validity** must be verified independently. To distinguish sample data from live system telemetry, inspect the data emitter, environment, collection pipeline, timestamps, and cross-signal corroboration across metrics, logs, and traces. Synthetic data teaches dashboard mechanics; lab workload data teaches live system observation; production data supports operational decisions only once context and collection integrity are confirmed.
