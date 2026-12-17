# Distinguishing Test Data, Preloaded Fixtures, and Live Telemetry Sources

> **Chapter:** Data Sources  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Learning to distinguish synthetic test data, prepared fixtures, and live telemetry when using Grafana to query metrics from Prometheus, logs from Loki, and traces from Tempo or compatible sources. Applies to Explore, panels, variables, transformations, signal links, permissions, and provisioning during incident investigation.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Trace backwards from a Grafana panel to its query, data source, backend, and the actual producer emitting the data.
2. Distinguish **synthetic test data**, **preloaded fixtures (historical snapshots)**, and **live generated telemetry**.
3. Explain why "updating in real time" does not equate to "real production customer data".
4. Verify origin, environment labels, sample timestamps, and collection pipelines across Prometheus, Loki, and Tempo.
5. Recognize differences between **0**, **No data**, **stale data**, **pipeline sample loss**, and **query errors**.
6. Label demo, fixture, and live dashboards properly, and select reliable evidence before making operational decisions.

**Central question:** "Who **generated** the values I am seeing, **when** were they collected, which **environment** do they belong to, and do they accurately reflect the target system?"

## 2. From Raw Data to a Grafana Panel

A panel does not carry full provenance proof on its own. Typically, it displays the final output of a processing chain:

~~~mermaid
flowchart LR
    A["App / exporter / agent / SDK"] --> B["Scrape / push / OTLP"]
    B --> C["Prometheus / Loki / Tempo"]
    C --> D["Grafana data source"]
    D --> E["Query in Explore or panel"]
    E --> F["Transformations and rendering"]
    X["Test script or generator"] -.-> B
    Y["Fixture / replay data"] -.-> B
    Z["TestData DB"] --> E
~~~

Distinguish each component clearly:

| Component | Role | What it does NOT prove on its own |
|---|---|---|
| **Producer** | Application, exporter, agent, SDK, or generator creating metrics/logs/spans | That numbers represent real users |
| **Pipeline** | Scrape, push, collector, OTLP, parsing, and forwarding | That no samples were dropped, delayed, or replayed |
| **Backend** | Prometheus, Loki, Tempo storing and serving queries | That fresh data exists for the target service |
| **Grafana data source** | Plugin, endpoint, auth, and permission config to query a backend | That a source named "Prod" actually points to production |
| **Panel / Explore** | Issues queries, applies time range, variables, and transformations | That plotted numbers are raw records or current live events |

For instance, Grafana querying Prometheus and getting `1` from an internal scrape metric **does not mean** production checkout is healthy. It only confirms one measurement of a scraped target.

## 3. Identifying the Three Data Categories

### 3.1. Test / Synthetic Data

Test data is intentionally generated to test rendering, calculations, and ingestion pipelines rather than represent real production events.

Examples:

- Grafana's **TestData DB** data source (if allowed by version and deployment policy) generating synthetic series or tables.
- The **Random Walk** scenario creating fluctuating curves to test Time series, thresholds, colors, legends, units, and tooltips.
- Scripts generating fake traffic for a demo service, simulating HTTP 500s, timeouts, or high latency.
- JSON log and OpenTelemetry span generators verifying Loki/Tempo pipelines.
- Demo services emitting deliberately unrealistic metrics to test queries and alerts.

Subtle point: a demo service may be running and emitting metrics **in real time**, yet the traffic comes from a load generator. Describe this accurately as **live telemetry from a demo service under synthetic workload**—never conflate it with real customer behavior.

### 3.2. Preloaded Data (Fixtures / Preloaded / Historical)

This is pre-prepared data allowing multiple learners or engineers to study or test the exact same scenario:

- Sample metrics, logs, or traces preloaded into a lab backend.
- A sanitized snapshot of a past incident.
- A fixed set of 100 requests, 5 of which failed, used to validate calculations.
- Records **replayed** into today's system to reproduce a historical incident.

There are two ways timestamps are handled during replay:

1. **Preserve original timestamps:** learners must select the historical time range; opening "Last 15 minutes" may show nothing.
2. **Shift timestamps to the present:** charts appear live, yet events still come from a static fixture rather than current business activity.

A **preloaded dashboard JSON** differs from **preloaded data**. JSON only defines panels, queries, variables, and layout; the backend still needs matching samples, logs, or traces to display anything.

### 3.3. Live Telemetry Sources

Live data is generated or measured by a running component and continuously collected by a backend, for example:

- Prometheus scraping checkout request counters and latency histograms every 15 seconds.
- An agent tailing fresh logs from a request-handling API and forwarding them to Loki.
- An OpenTelemetry SDK or Collector shipping spans of new requests to Tempo.
- Prometheus scraping metrics of Prometheus itself or Grafana.

"Live" describes only the **generation/collection process**, not that the environment is production. It can be **live lab**, **live staging**, **live production**, or live metrics of the observability stack itself.

Conversely, real metrics captured from production yesterday have **production origin**, yet do not reflect current production state.

### 3.4. Quick Comparison

| Criterion | Test data | Preloaded fixture | Live data |
|---|---|---|---|
| Producer | Generator, TestData, script, demo workload | Fixture, snapshot, historical export, replay | Running app, exporter, agent, SDK |
| Purpose | Test queries/panels/pipelines | Reproduce a lab exercise or incident | Observe state and investigate incidents |
| Can update on Refresh? | Yes, while generator runs | Yes, if replaying or shifting timestamps | Yes, while producer and pipeline emit data |
| Can carry current timestamps? | Yes | Yes, during replay | Yes, subject to pipeline latency |
| Sufficient for production action? | No | Not for current state; usable as historical evidence | Only after verifying target, environment, freshness, and coverage |
| Primary risk | Mistaking fake numbers for real state | Mistaking history for the present | Confusing service/env, lag, missing telemetry, or miscalculation |

**Do not force every case into a single label.** For instance, "a fixture replayed in real time" should record both **fixture origin** and **replay ingestion method**.

## 4. Using Seven Dimensions to Describe Provenance

To classify a panel accurately, record attributes across independent dimensions:

| Dimension | Question | Example |
|---|---|---|
| **Origin** | Who created the event? | Live checkout, demo app, TestData, fixture |
| **Environment** | Where does the system run? | prod, staging, lab, local |
| **Time** | When did the event occur? Which window is queried? | Last 30m, old incident window, replay |
| **Ingestion path** | How did data reach the backend? | Prometheus scrape, Loki push, OTLP, fixture import |
| **Transformations** | Was it recomputed/aggregated? | 5m rate, histogram quantile, recording rule, transformation |
| **Quality** | Are samples complete, labeled, fresh, and accurate? | Stale target, trace sampling, dropped logs |
| **Access scope** | Who is authorized to view this? | Lab viewer, production on-call, logs with sensitive fields |

Recommended dashboard labels:

- **DEMO / SYNTHETIC:** UI or pipeline test data.
- **FIXTURE / HISTORICAL:** preloaded data; include the original time range.
- **LAB / LIVE:** live telemetry from a system running in a lab; may use synthetic workload.
- **PRODUCTION / LIVE:** verified live production telemetry.
- **UNKNOWN / VERIFY SOURCE:** insufficient evidence; do not use for critical decisions.

Labels can live in the dashboard description, a text panel, tags, or panel descriptions. Keep environment and entity names consistent; a human-written "Prod" label alone does not prove origin.

## 5. Procedure to Trace Source Provenance from Grafana

Never stop at looking at a plotted line. Start from the questionable panel and trace backwards:

1. **Dashboard context:** do the title, folder, description, tags, time range, and variables match the expected service/env/region?
2. **Panel query:** which data source, expression, and label/attribute filters are used, and are there multiple queries?
3. **Data source settings:** do plugin type, UID, backend URL, access permissions, and provisioning match expectations?
4. **Explore:** re-run the query in the same time range; narrow or widen filters methodically.
5. **Query inspector or tabular data:** inspect timestamps, series labels, fields, HTTP/query errors, and raw frames received by Grafana.
6. **Backend and producer:** verify scrape targets, agents, collectors, OTLP receivers, or a known test event to confirm the end-to-end pipeline.

Menu paths (**Connections**, **Data sources**, **Explore**, **Inspect**, **Query inspector**) may vary by Grafana version/permissions; follow the principle **panel → query → data source → backend → producer**.

### 5.1. Misleading Signs

| Observation | What you CAN say | What you CANNOT yet say |
|---|---|---|
| Graph fluctuates continuously | Some source emits or returns varying samples | Production customers are sending requests |
| Clicking Refresh shows new numbers | Query/generator responds | Data is live for the target service |
| Data source named "Prod" | A configuration carries the name Prod | The backend is actually production |
| Data source shows "healthy" | Connection/query API passed health checks | The app has valid logs/traces/metrics |
| Panel turns green | Value satisfies configured display thresholds | The system is definitely healthy |
| Query returns 0 | An expression evaluates to 0 | There are no errors or missing data |
| Traces have a trace ID | A trace identifier field exists | The ID matches a real request retrievable in Tempo |

Whenever evidence is missing, mark it **"unverified"** rather than guessing.

## 6. Test Data in Grafana TestData and Demo Services

In installations enabling **TestData DB**, learners can select synthetic series scenarios in the query editor. **Random Walk** is a classic example for practicing charts, legends, units, thresholds, and transformations. Available scenarios and whether the data source is enabled depend on Grafana version and policy, so do not assume every setup includes TestData.

A panel can be titled **"Checkout error rate"** and plot a curve from TestData. The panel title does not create checkout telemetry. That panel proves **rendering capability**, not that backends or producers work.

A demo app can drive an end-to-end chain:

~~~text
Synthetic load generator
       ↓ HTTP requests
Demo application
       ├── metrics /metrics → Prometheus → Grafana
       ├── application logs → agent → Loki → Grafana
       └── spans → OTLP collector → Tempo → Grafana
~~~

In this setup:

- Actual metrics/logs/traces record the behavior of the **demo application**.
- Workload comes from the **generator**; errors may be triggered by deliberate scenarios.
- If the pipeline runs, data is **live in the lab** while also being a **synthetic workload**.
- Use it only for testing ingestion, queries, drill-downs, data links, and alerts away from production.

When labeling for classification, prefer stable low-cardinality labels like **environment=lab**, **service=checkout-demo**, **source=synthetic**. Avoid per-request labels such as `request_id`, `trace_id`, or timestamps on Prometheus series due to high cardinality.

## 7. Preloaded Fixtures and Replay: How to Verify

Suppose a fixture contains 100 checkout requests and 5 HTTP 5xx requests. The error ratio for the **entire fixture** is 5/100 = **5%**. When replayed over time, the ratio computed by PromQL in **each 5-minute window** can be higher or lower than 5% because request distribution over time is uneven.

Fixtures are useful for:

- Letting all learners inspect the same failure scenario and expected numbers.
- Testing PromQL, LogQL, TraceQL syntax, variables, or transformations.
- Practicing metrics → logs → traces investigation with pre-prepared correlation IDs.
- Reproducing past incidents without breaking production.

For every preloaded dataset, record:

| Attribute | Meaning |
|---|---|
| **Fixture ID / description** | Identifies the dataset in use |
| **Origin** | Synthetic or sanitized snapshot from a past system |
| **Original event time** | Actual or simulated event timestamps |
| **Ingest/replay time** | When the backend received the data |
| **Timestamp rule** | Preserved, shifted by offset, or replayed with current timestamps |
| **Isolation labels** | lab, fixture, separate tenant, or separate data source |
| **Limitations** | Does not reflect current production; may lack sampling or full context |

**Warning:** Never push fixtures into production streams/tenants without isolation and clear tagging. Replaying error fixtures into production can spike error charts or trigger false alerts.

### 7.1. A Provisioned Dashboard May Still Have No Data

A provisioned JSON dashboard can open with a complete layout, data sources, and prewritten queries. It will still display **No data** if the backend lacks matching samples, uses different labels, or the time range misses the data.

Do not equate:

- **Having a sample dashboard** with **having a sample dataset**;
- **Having a data source** with **having ingested telemetry**;
- **Having a valid query** with **querying the right service and environment**;
- **Having historical logs/traces** with **the service running right now**.

## 8. Prometheus: Checking Whether Metrics Are Live

### 8.1. Checking Scrape Targets

Suppose Prometheus scrapes a job configured as **checkout**:

~~~promql
up{job="checkout"}
~~~

Correct interpretation:

- **1:** the scrape recorded in the returned sample succeeded.
- **0:** the scrape failed.
- **No data:** target may be undefined, filtered out, absent in the time range, or series stale.

**up=1 does not prove the application handles requests successfully.** It only reports scraping of the target's endpoint. An exporter can keep returning metrics while business logic fails.

### 8.2. Checking Sample Freshness

~~~promql
time() - timestamp(up{job="checkout"})
~~~

As an **instant** query at the current time, the result reports the age in seconds of the `up` sample returned by Prometheus. Due to staleness and lookback windows, if no sample remains selectable, the expression returns **empty** rather than a huge age number. When suspecting telemetry loss, also check target status, scrape history, and backend logs.

Refreshing a browser panel every 5 seconds **does not create** new Prometheus samples if the scrape interval is 15 seconds. Nor should you equate query timestamp with application event time if clocks or pipeline stages introduce delay.

### 8.3. Checking for Real Traffic on the Right Application

Suppose the app exposes counter **http_requests_total** with labels **service** and **environment**:

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout", environment="lab"
    }[5m]
  )
)
~~~

Metric and label names are illustrative; adapt to your real instrumentation. In a lab:

1. Open Explore and note values before sending requests.
2. Send a known number of test requests to **demo checkout**.
3. Observe the counter rising after the next scrape; the rate query adjusts over its window.
4. Confirm `service`/`environment` labels and the actual demo app endpoint.

When traffic is very sparse, a 5-minute rate may fluctuate or return No data if fewer than two samples fall inside the window. Inspect the raw counter at two scrape timestamps or use a longer window. Seeing a computed number never replaces verifying the producer.

### 8.4. Watch Out for Live Metrics of the Observability Stack Itself

In many labs, Prometheus scrapes itself:

~~~promql
up{job="prometheus"}
~~~

When this returns 1, you confirm Grafana queries the Prometheus data source and Prometheus scrapes its own target. **Do not conclude** checkout, API gateways, or application services are connected.

Common cases:

| Metric source | Data classification | What it can prove |
|---|---|---|
| Prometheus self metrics | Live observability infrastructure | Prometheus scrape/process health |
| Grafana process metrics | Live Grafana infrastructure | Grafana runtime state if metrics endpoint is enabled |
| Demo checkout with load generator | Live lab, synthetic workload | Demo ingestion path, queries, and charts |
| Production checkout with real traffic | Live production app once verified | Operational impact within metric coverage |
| Recording rule aggregated from live metrics | Live yet derived data | Status per rule definition; trace back to source rule when needed |

When using Prometheus-compatible remote backends, federation, remote-write, or recording rules, additional processing layers and latency apply. Read configurations and rule definitions before calling any series raw target data.

## 9. Loki: Checking Whether Logs Are Fresh or Pre-Existing

A queryable Loki data source **does not mean** application logs exist. Loki needs an agent or push pipeline.

### 9.1. Checking Streams and Labels

Suppose a lab log stream has labels **service_name=checkout** and **environment=lab**:

~~~logql
{service_name="checkout", environment="lab"}
~~~

If the payload is JSON with a **level** field, filter error logs:

~~~logql
{service_name="checkout", environment="lab"}
| json
| level="error"
~~~

Distinguish **Loki stream labels** from **JSON payload fields**. If logs carry a `service` field inside JSON yet the agent did not promote it to a label, filtering by label `service_name` may return empty.

### 9.2. Emitting an Identifiable Test Record

In a lab, trigger the demo app to emit a safe marker log, such as **event=lab-check-001**, note the emission timestamp, and search in Explore.

Required evidence:

- Log appears in the right data source/tenant and service/environment.
- Timestamp aligns with the test event plus reasonable pipeline delay.
- Marker text matches the emitted event.
- You can explain the path from app/agent to Loki.

If fixture logs are replayed with current timestamps, similar signs appear, so still verify **marker origin and replay scripts**.

### 9.3. Counting Logs Is Not Counting Failed Requests

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"}
    | json
    | level="error"
    [5m]
  )
)
~~~

This counts **log entries** matching the filter over 5 minutes; it does not necessarily equal failed HTTP requests. One request can emit several logs or none. When no streams/samples exist, distinguish how the backend represents No data from a valid value of 0.

## 10. Tempo: Checking Whether Traces Are Live, Fixtures, or Sampled

Tempo stores and serves traces sent by span ingestion pipelines, typically via OTLP. Grafana connecting to Tempo's query API does not generate new traces.

### 10.1. Illustrative Queries

Suppose trace resources carry attribute **service.name=checkout**:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Filter traces with duration over 500 ms if your Tempo config/version supports the expression:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

To confirm a trace came from a fresh request, inspect **trace ID**, **start time**, **service/resource attributes**, spans, environment, and durations. A demo trace also contains full spans, errors, and timeouts; trace shape alone does not establish provenance.

### 10.2. Verifying a Test Request

1. Pick a demo app with OpenTelemetry instrumentation and observable trace IDs.
2. Send a test request; record timestamp, endpoint, and trace ID if exposed.
3. Confirm SDK/Collector shipped spans to the right Tempo OTLP receiver.
4. In Grafana Explore, choose Tempo and look up the trace ID or filter by service/time range.
5. Compare spans with the test request timestamp and link logs by trace ID if properly instrumented.

Traces may be absent due to **sampling**, exporter errors, wrong receiver, network failure, mismatched attributes, wrong time range, or expired retention. **Not seeing a trace does not prove a request never happened.**

### 10.3. Interpreting a Fixture Trace

If a prebuilt trace reproduces "payment timeout", learners can practice reading spans effectively. Still, document the scenario, original timestamps, and sampling assumptions. Never infer real-world error rates from the error ratio inside a trace fixture.

## 11. Emission, Ingestion, and Display Times Can Differ

~~~text
T0  Producer generates request / event
     ↓
T1  Exporter, agent, or SDK records timestamp
     ↓
T2  Backend scrapes/ingests, possibly with batching or buffering
     ↓
T3  Grafana queries the data source
     ↓
T4  Browser renders the panel
~~~

Between T0 and T4, scrape intervals, batching, network hops, backend indexing, query execution, and browser rendering add delays. Thus a "just appeared" log might be an older event flushed from a pipeline backlog.

| State | How to recognize | Next action |
|---|---|---|
| **Fresh data, right source** | Timestamps, labels, and controlled events align | Use for intended purpose if quality suffices |
| **Valid zero value** | Traffic/samples exist and formula yields 0 | Verify denominator and definition |
| **No events** | No requests/logs in the window | Verify whether traffic genuinely stopped or pipeline broke |
| **Missing or stale data** | Target down, old sample timestamps, collector backlog | Inspect scrape/pipeline/time range |
| **Query/source error** | Timeouts, syntax errors, auth errors, backend unavailable | Fix query, data source, and infrastructure |
| **Fixture at current time** | Replay or shifted timestamps | Trace back to raw data and replay scripts |

Never replace **No data** with **0** just to keep a panel green. Whether "no traffic" is normal or an incident depends on business expectations; inspect the pipeline first.

## 12. Beware Calculations, Transformations, and Labels

A Grafana panel can present data processed across multiple layers:

~~~mermaid
flowchart LR
    Raw["Samples / logs / spans"] --> Query["Query and aggregation<br/>rate, sum, histogram_quantile"]
    Query --> Frame["Grafana data frame"]
    Frame --> Transform["Transformations<br/>join, filter, reduce, calculate"]
    Transform --> Visual["Panel<br/>units, legend, thresholds"]
~~~

Examples:

- **5 error logs** do not equal **5 failed requests**, let alone a **5% error rate** without total requests.
- A counter processed with **rate(...[5m])** is an average rate across the window, not an instantaneous event count.
- **Recording rules** can produce aggregated series from live metrics; inspect the source rule when verifying semantics.
- **Variables** change the executed query. A title saying "Production" while an environment variable is set to **lab** causes bad decisions.
- For ratios in **0–1**, set panel percent units properly; 0.05 means **5%**, not 0.05%.
- **Caching, downsampling, and transformations** can make panels differ from raw samples or update more slowly than expected.
- A table joining multiple data sources must document where each column originates, and whether time ranges and units align.

When cross-checking, save **raw queries, data source UIDs, variable values, time range, units, and transformations**. A cropped chart screenshot alone rarely suffices to prove provenance.

## 13. Data Provenance Sheet for a Panel

Use this template when discussing or accepting a dashboard. The right-hand columns are illustrative examples only.

| Field | TestData Panel | Checkout 5xx Panel |
|---|---|---|
| Purpose | Test Time series | Monitor app errors |
| Classification | DEMO / SYNTHETIC | PRODUCTION / LIVE once verified |
| Producer | TestData scenario | Checkout instrumentation |
| Environment | Lab | Production |
| Path | TestData DB → panel | Checkout → Prometheus → Grafana |
| Data source | TestData UID per setup | Production Prometheus UID |
| Query | Scenario in query editor | 5xx rate / total request rate |
| Time range | Last 15 minutes | 1 hour or incident window |
| Timestamp | Generated by scenario | Sample timestamp from Prometheus |
| Transformations | Per panel | Ratio, percent unit |
| Evidence | TestData responded as expected | Scrape target, counter, and traffic verified |
| Limitations | Measures no real app | Measures only instrumented requests |

Never label a panel "PRODUCTION / LIVE" merely because it sits in a production folder. Environment, collection path, and freshness require evidence.

## 14. Lab Workflow: Three Sources on One Dashboard

### 14.1. Entry Conditions

Assumptions:

- Grafana connects to a Prometheus instance and can add/read other data sources if permitted.
- Prometheus scrapes itself; a demo checkout app may exist for app testing.
- Verifying Loki/Tempo requires an **agent/Collector and a demo app emitting matching telemetry**.
- If Grafana lacks TestData DB, use another clearly documented lab generator.

Do not generate test logs/traces in production. Emit all test events in lab environments using non-sensitive data.

### 14.2. Case A: TestData

Open Explore or a panel query, select TestData DB if available, and pick an available Time series scenario.

Record scenario name, data source UID, time range, observed values, and classify as **SYNTHETIC**. Change the time range or refresh. Even though the graph updates, conclude only that **synthetic test querying/rendering works**.

### 14.3. Case B: Live Prometheus Metrics

Run:

~~~promql
up{job="prometheus"}
~~~

If the result is **1**, record job, instance, timestamp, and label **LIVE / INFRASTRUCTURE / LAB** (when truly a lab). This is a live collection-infrastructure metric, **not a business metric**.

If demo checkout has a scrape target, query that job and send test requests. Compare counter/rate before and after. Label **LAB / LIVE / SYNTHETIC WORKLOAD** if traffic comes from a generator.

### 14.4. Case C: Preloaded Fixture

Load or use the lab's provided preloaded dataset per your assigned scenario. Document origin, original timestamps, and ingestion method. If no live fixture exists, analyze an illustrative 100-request/5-error set and mark it **not yet ingested**; never pretend Loki/Tempo already stores that dataset.

In Explore, compare fixture queries and time ranges against live data. When sharing a data source, filter strictly by label/source to avoid mixing them.

### 14.5. Comparison Summary

| Check | A — TestData | B — Live Prometheus | C — Fixture |
|---|---|---|---|
| Can render as Time series? | Yes | Yes | Yes once appropriately ingested |
| Proves app runs currently? | No | Only for exact app target with evidence | No |
| Shows fresh samples on Refresh? | Yes | Yes after new scrape | Yes during replay |
| What producer to check? | Scenario | Target/producer/traffic | Dataset and load script |
| Label to use | DEMO/SYNTHETIC | LIVE + environment + producer | FIXTURE/HISTORICAL/REPLAY |

**Completion criteria:** learners explain **which system's data is live**—never just "real-time"—and provide provenance evidence tracing back to the source for each panel.

## 15. Analysis Scenario: Three Panels All Showing 5% Errors

Three panels share similar titles yet different meanings:

1. **Panel A:** TestData generating a curve hovering around 5%, retitled "Checkout errors".
2. **Panel B:** A fixture containing 5 failed requests out of 100; query accurately computes 5% across the fixture.
3. **Panel C:** Prometheus scraping production checkout, calculating 5xx/total ratio over 5 minutes, with verified traffic, timestamps, and labels.

All three may turn red if the panel threshold is 3%. Yet:

- **A** tests visualization only.
- **B** tests queries or replays a scenario; says nothing about current production.
- **C** supports incident response, though you still cross-check traffic volume, absolute error counts, p95 latency, region/version scope, and telemetry health.

An actionable decision dashboard must answer more: **Who is affected? When did it start? Did any change coincide? Which logs/traces should we inspect?** Never conclude a deployment caused errors solely from two coincident timestamps.

## 16. Common Pitfalls and Diagnostics

| Misconception | Why it is risky | Proper check |
|---|---|---|
| "The chart is moving so it is live production" | Generators and fixture replays also emit new points | Trace producer and environment |
| "Data source name is Production" | URL may still point to lab | Check endpoint, UID, permissions, labels |
| "Healthy data source means data exists" | Backend may respond to API without ingested logs/traces | Verify samples or event markers |
| "Prometheus up=1 means checkout has no errors" | `up` measures scraping, not business logic | Check error SLIs, latency, traffic |
| "Loki ready means app logs exist" | No agent may be shipping logs yet | Query real streams and emit a lab marker |
| "Tempo ready means traces exist" | Requires instrumentation and OTLP ingestion | Send test request, look up trace ID |
| "No data means zero errors" | Pipeline may be broken or filter wrong | Check staleness, targets, time range |
| "Error log = failed request" | One request may emit multiple logs | Use request counters and correlation IDs |
| "No trace means request didn't happen" | Sampling/retention may drop spans | Check SDK/collector/sampling |
| "Replayed fixture is today's incident" | Timestamps may be shifted to present | Document original events and replay window |
| "Provisioned dashboard already has data" | JSON does not ingest telemetry | Verify queries and backends |
| "Refresh creates new samples" | Refresh only sends queries | Check scrape/ingest intervals |

## 17. Practice Exercises

### Exercise 1 — Multi-Dimensional Classification

Record **origin, environment, time, collection method, and classification label** for each case:

1. Grafana TestData DB generating Random Walk, changing on refresh.
2. Prometheus scraping itself inside a Docker Compose lab.
3. A sanitized past incident replayed into Loki today.
4. Staging checkout receiving load-generator traffic, shipping metrics/logs/traces to a real stack.
5. A dashboard titled Production Summary whose environment filter is currently set to lab.

**Cross-check:** (1) synthetic; (2) live lab infrastructure; (3) historical/replayed fixture; (4) live staging under synthetic workload; (5) re-verify URL, query, and labels rather than trusting the title.

### Exercise 2 — No Data Is Not Zero

Grafana reports the Prometheus data source connected; **up{job="prometheus"}** returns 1, yet the checkout error rate panel is empty. List hypotheses and inspection order: scrape target, labels, metric name, time range, samples for rate, zero traffic, denominator and division, variables, data source permissions.

**Unacceptable answer:** "Map No data to 0 so the panel isn't blank."

### Exercise 3 — Are Logs Actually Fresh?

Loki holds two **payment timeout** records:

- A is a log from a prepared fixture.
- B is a log emitted by the demo app when you just sent an error request.

Record evidence distinguishing them: producer, marker, original event timestamp, ingest time, labels, replay source, and why B cannot prove production is failing.

### Exercise 4 — Metrics Present, Traces Missing

A Prometheus p95 latency panel spikes, yet Tempo returns no matching trace. List at least five possible causes: request uninstrumented, SDK export failure, wrong OTLP endpoint, Collector drop, sampling, different resource attributes, wrong time range, expired trace retention, data source permissions.

Explain why p95 metrics can remain accurate even when traces do not appear.

### Exercise 5 — Panel Provenance Sheet

Pick one panel in the lab and complete:

| Required field | Learner-supplied content |
|---|---|
| Panel and data source UID | Actual name and UID |
| Producer and environment | Service / demo / fixture / TestData |
| Query, labels, time range | Exact filter conditions and window |
| Timestamp and freshness | Latest sample or check limits |
| Classification | Synthetic / fixture / live lab / live production / unknown |
| Proof | e.g., scrape target, test request, log marker, trace ID |
| Limitations | Sampling, low traffic, transformations, retention, or missing data |

**Pass Criteria:** evidence traces back to producer or pipeline, never merely "the chart updates".

## 18. Checklist Before Trusting a Dashboard

- [ ] Identified the producer and data path through the backend.
- [ ] Accurately classified as synthetic, fixture, replay, or live; environment documented.
- [ ] Verified data source UID, endpoint, and access permissions.
- [ ] Verified query, variables, labels, attributes, time range, and units.
- [ ] Checked latest timestamps and reasonable latency matching collection intervals.
- [ ] Distinguished 0, No data, stale, query error, and zero traffic.
- [ ] Verified whether data passed through recording rules, aggregations, transformations, or sampling.
- [ ] Avoided mistaking Prometheus self-metrics for application metrics.
- [ ] Avoided equating log entry counts with failed requests or trace counts with total traffic.
- [ ] In labs, used a test event/request to verify end-to-end ingestion.
- [ ] For fixtures, documented original timestamps and replay method.
- [ ] Demo dashboards are not mistaken for production incident evidence.
- [ ] Before operational decisions, verified sample counts, scope, and source limitations.

## 19. Key Takeaways

**Identical charts do not imply identical provenance or reliability.** Test data validates UI rendering and pipelines; preloaded fixtures reproduce scenarios with known outcomes; live data monitors running systems once target, environment, freshness, and quality are verified.

Whenever examining any Grafana panel, ask: **"Whose data is this, when was it generated, does it reflect real ongoing events, and what evidence confirms it?"** Reliable verification traces **panel → query → data source → backend → pipeline → producer**, using Explore and a verifiable reference event to prove each link.
