# Separating Responsibilities Between Prometheus Server, Alertmanager, and Dashboards

In a monitoring system, a chart is not the same as an alert, and an alert in the *firing* state does not mean the on-call engineer has received a notification. To design and troubleshoot effectively, you must clearly separate three responsibilities: **Prometheus Server collects, stores, and evaluates data; Alertmanager decides how to route and deliver alerts to recipients; dashboards help humans observe and investigate.**

This lesson belongs to the **Architecture** section of the **OBSERVABILITY_METRICS_PROMETHEUS** module, focusing on time-series metric flows, scraping, discovery, relabeling, PromQL, recording/alerting rules, TSDB, and Grafana integration. After this lesson, learners can trace how data flows through each component, place configurations in the right component, and pinpoint faults when charts or notifications misbehave.

## 1. Overall Diagram and Responsibility Boundaries

~~~mermaid
flowchart LR
    APP["Application / exporter<br/>HTTP /metrics"]
    SD["Service discovery<br/>and relabeling"]
    PROM["Prometheus Server<br/>scrape · TSDB · PromQL · rules"]
    AM["Alertmanager<br/>route · group · inhibit · silence"]
    DEST["Alert receivers<br/>email / chat / on-call / webhook"]
    GRAF["Grafana / dashboard<br/>panels · Explore · variables · RBAC"]
    USER["Operator"]

    SD -->|"target list"| PROM
    PROM -->|"HTTP scrape (pull)"| APP
    APP -.->|"metrics response"| PROM
    PROM -->|"alert instances (firing/resolved)"| AM
    AM -->|"notifications"| DEST
    GRAF <-->|"PromQL over HTTP API"| PROM
    USER --> GRAF
    USER -.->|"view, silence, inspect routes"| AM
~~~

The dashboard query path and the alerting delivery path are **two independent branches** originating from Prometheus. If Grafana fails, Prometheus can still scrape and Alertmanager can still send notifications. If Alertmanager fails, dashboards can still display metrics, but alert delivery to on-call responders may be disrupted.

| Component | Input | Core Responsibility | Output | Not Primarily Responsible For |
|---|---|---|---|---|
| **Prometheus Server** | Targets from service discovery/static config; HTTP metrics | Scrape, relabel, store in TSDB, evaluate PromQL, recording rules, and alerting rules | Time series, query results, alert instances | On-call scheduling, grouping notifications, sending email/chat |
| **Alertmanager** | Alert instances sent by Prometheus or compatible alert sources | Route, group, deduplicate, inhibit, silence; send and repeat notifications per policy | Notifications to receivers | Scraping metrics, storing TSDB, running PromQL to detect thresholds |
| **Dashboard (typically Grafana)** | Query results from Prometheus or other data sources | Visualize numbers, correlate signals, filter and investigate | Panels, tables, charts, shared dashboards | Serving as raw metrics store or being required for Prometheus to fire alerts |

Applications and exporters **expose metrics**, usually at the <code>/metrics</code> endpoint; they do not push metrics directly into Alertmanager. Grafana also does not read every application's endpoint directly: Prometheus is the collection and query layer in the typical architecture.

## 2. Prometheus Server: Sampling, Storing Time Series, and Evaluating Alert Conditions

### 2.1. Sampling and Label Normalization

Prometheus uses a **pull** model: periodically making HTTP calls to targets in the scrape configuration. Targets can be statically declared or discovered via Kubernetes, files, DNS, cloud service discovery, etc. On each scrape cycle, Prometheus reads metric samples, attaches labels, and writes valid samples into its local TSDB.

Several key decisions live inside Prometheus:

1. <code>scrape_configs</code> defines **jobs**, targets, paths, scrape intervals, and transport options.
2. **Service discovery** generates potential targets; <code>relabel_configs</code> processes labels and can keep/drop targets **before scraping**.
3. <code>metric_relabel_configs</code> applies to already-scraped metric samples **before storage**; it does not replace target relabeling.
4. A time series is identified by **metric name plus full label set**. Changing labels creates new series, impacting TSDB disk usage, RAM, and query speed.
5. Prometheus generates the <code>up</code> metric for scraped targets: <code>1</code> when scrape succeeds, <code>0</code> when scrape fails. If a target disappears from service discovery, its corresponding <code>up</code> series may cease to exist; this is not the same situation as <code>up == 0</code>.

For example, <code>http_requests_total{job="api",instance="api:8080",status="500"}</code> represents the HTTP 500 counter at one target. Do not attach <code>user_id</code>, request IDs, or URLs with dynamic values as labels: every distinct value can rapidly increase cardinality.

### 2.2. TSDB, PromQL, and Rules

**TSDB** is where Prometheus stores samples over time along with the label index. PromQL reads and aggregates those series. <code>rate()</code> computes the average per-second rate of increase of a counter over a time range; operations like <code>sum by (...)</code>, <code>histogram_quantile()</code>, or vector arithmetic turn raw numbers into operationally meaningful signals.

Prometheus also evaluates two rule types at configured intervals:

- **Recording rules** run PromQL and write results as new time series. For example, precomputing requests/second for high-traffic dashboards.
- **Alerting rules** run PromQL to determine whether a set of series violates a condition. A condition can remain in *pending* for the <code>for</code> duration, then transition to *firing* and be sent to Alertmanager.

This is a critical distinction: **alert thresholds and the <code>for</code> duration are defined in Prometheus alerting rules**, whereas recipient addresses, repeat intervals, and temporary silences belong to Alertmanager. Alertmanager configuration cannot turn an incorrect PromQL expression into a correct one.

Prometheus ships an expression browser and pages for inspecting targets/rules/alerts, while deep visualization is generally handled by Grafana.

## 3. Alertmanager: Coordinating Notifications After Conditions Are Detected

Alertmanager receives **alert instances** with labels, annotations, and state. For each alert, it uses labels to traverse a **routing** tree, groups related alerts together, limits duplicate notifications, and forwards them to matching receivers.

Capabilities often confused with Prometheus rules:

| Alertmanager Feature | Operational Scenario |
|---|---|
| **Routing** | Alerts labeled <code>team="backend"</code> go to the backend on-call channel; higher severities can take separate routes. |
| **Grouping** | Multiple instances affected by the same incident are bundled into a single notification instead of one alert per instance. |
| **Deduplication** | Alertmanager tracks duplicate or recently sent alerts to reduce unnecessary repeat deliveries. |
| **Inhibition** | While a matching <code>critical</code> alert is active, related <code>warning</code> notifications can be suppressed based on matching labels. |
| **Silence** | Temporarily mute notifications for alerts matching label matchers during maintenance; the alert condition may still fire in Prometheus. |
| **Notification timing** | <code>group_wait</code> waits for initial grouping; <code>group_interval</code> throttles updates when a group changes; <code>repeat_interval</code> controls reminders while still firing. |

**Inhibition** is an automatic policy driven by an active source alert; a **silence** is a temporary rule defined by matchers and an expiration window. Both affect **notifications**—they do not delete metric series and do not stop alerting rules from evaluating.

Alertmanager does not store metric history in a TSDB and does not compute <code>rate()</code>. It maintains state needed for notification delivery, such as silence data and notification logs, but that state does not replace Prometheus historical data. In setups where multiple Prometheus replicas send alerts simultaneously, Alertmanager instances can coordinate to reduce duplicate sends; this should not be interpreted as an *exactly-once* guarantee under every network failure mode.

## 4. Dashboards: Querying Data for Observation and Diagnosis

Grafana is typically configured with a **Prometheus data source**, and each panel executes PromQL over Prometheus's HTTP API. For example:

~~~promql
sum by (job) (rate(http_requests_total{job="api"}[5m]))
~~~

This panel shows request throughput per second over a 5-minute window. On the same dashboard, you can place panels for 5xx error ratio, response latency, resource usage, and a table of failing instances. Changing the displayed time window, <code>job</code>/<code>instance</code> template variables, query step, or aggregation alters the chart **without altering underlying data or alert conditions**.

Distinguish three cases:

- **Blank dashboard:** check time range, PromQL, labels, data source, and permissions before concluding metrics are missing.
- **Dashboard shows high errors but no notification arrived:** check alerting rule evaluation in Prometheus, <code>for</code> duration, pending/firing state, and routes/silences in Alertmanager.
- **Notification arrived but dashboard does not reflect the incident:** check whether the panel uses the right metric/labels/aggregation, refresh interval, and time range.

Grafana now also offers **Grafana Alerting** to evaluate rules and dispatch alerts via its own configuration. That is **a separate alerting architecture**: if you use Grafana Alerting, clearly establish which engine owns rule evaluation, which notification policy applies, and whether alerts might duplicate Prometheus alerting rules. In this lesson's architecture flow, **Prometheus evaluates alerting rules; Alertmanager dispatches notifications; Grafana visualizes**.

## 5. End-to-End Example: API Experiencing High HTTP 5xx Rate

Suppose the <code>api</code> service emits <code>http_requests_total</code> with a <code>status</code> label (such as <code>200</code>, <code>500</code>). The goal is to display traffic in Grafana and notify backend engineers if **the 5xx ratio exceeds 5% continuously for 10 minutes**, while traffic is above 1 request/second to avoid noisy alerts during tiny request volumes.

### Step 1 — Prometheus Knows Where to Scrape and Where to Send Alerts

Example <code>prometheus.yml</code>:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/api.yml

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    static_configs:
      - targets: ["api:8080"]

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

Hostnames are illustrative and must resolve **from where the Prometheus process runs**. In dynamic environments, replace <code>static_configs</code> with service discovery and relabeling. <code>scrape_interval</code> is the sampling cadence; <code>evaluation_interval</code> is the rule evaluation cadence, not Grafana's chart refresh rate.

### Step 2 — Prometheus Computes Recording Rules and Evaluates Conditions

Example <code>/etc/prometheus/rules/api.yml</code>:

~~~yaml
groups:
  - name: api.rules
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total{job="api"}[5m]))

      - record: job:http_requests_5xx:rate5m
        expr: sum by (job) (rate(http_requests_total{job="api",status=~"5.."}[5m]))

      - alert: ApiHigh5xxRatio
        expr: |
          (
            job:http_requests_5xx:rate5m
            /
            job:http_requests:rate5m
          ) > 0.05
          and on (job)
          job:http_requests:rate5m > 1
        for: 10m
        labels:
          severity: warning
          team: backend
        annotations:
          summary: "API 5xx error ratio exceeded 5%"
          description: "High error ratio persisted for at least 10 minutes while traffic > 1 req/s."
~~~

The two recording rules produce requests/second and 5xx/second series per <code>job</code>. The alerting rule computes their ratio, requires sufficient denominator traffic, and enforces a 10-minute sustained condition. Because rules evaluate periodically, the transition from *pending* to *firing* depends on the next evaluation cycle rather than millisecond-accurate timers.

This example targets **one API job**. In production, decide thresholds, minimum traffic gates, and aggregation dimensions such as <code>cluster</code>, <code>namespace</code>, or <code>service</code> to avoid mixing unrelated environments. If instrumentation uses <code>code</code> instead of <code>status</code>, adjust queries to match actual metrics. When the denominator has no data, division does not automatically fire a "service vanished" alert; a separate rule is needed to check scraping or series absence.

### Step 3 — Alertmanager Decides Whom to Notify and When

Example <code>alertmanager.yml</code>:

~~~yaml
route:
  receiver: general
  group_by: [alertname, job]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: backend
      matchers:
        - team="backend"

receivers:
  - name: general
    webhook_configs:
      - url: https://notify.example.test/general
  - name: backend
    webhook_configs:
      - url: https://notify.example.test/backend
~~~

The two <code>example.test</code> URLs are **placeholder addresses, not live notification services**. In a real system, replace them with deployed receivers, protect credentials, and verify network reachability from Alertmanager. Alerts with <code>team="backend"</code> follow the backend route; unmatched alerts fall back to the default <code>general</code> receiver.

### Step 4 — Dashboard Queries the Same Signals for Investigation

In Grafana, configure a Prometheus data source (for example <code>http://prometheus:9090</code> if Grafana and Prometheus share an internal DNS network). Use this query for the error ratio panel:

~~~promql
100 *
(
  job:http_requests_5xx:rate5m
  /
  job:http_requests:rate5m
)
~~~

The panel unit is **percent (0–100)**. You can also plot <code>job:http_requests:rate5m</code> alongside to compare traffic volume. **The panel does not trigger notifications** in this flow: it simply reads results of recording rules already computed by Prometheus.

### Timeline of an Incident

~~~mermaid
sequenceDiagram
    participant S as API / exporter
    participant P as Prometheus Server
    participant A as Alertmanager
    participant G as Grafana
    participant O as On-call
    loop Every 15 seconds
      P->>S: GET /metrics
      S-->>P: Counters, gauges, histogram...
      P->>P: Write TSDB
    end
    loop Every 30 seconds
      P->>P: Recording rules and alerting rules
    end
    Note over P: 5xx ratio > 5%, traffic > 1/s
    Note over P: Pending for 10 continuous minutes
    P->>A: Alert ApiHigh5xxRatio firing
    A->>A: Route, group, deduplicate, check silences
    A->>O: Send notification after group_wait
    G->>P: Query PromQL for panel
    P-->>G: Time-series data
    O->>G: Open dashboard to investigate
~~~

In reality, Grafana can query Prometheus at any time, including before an alert appears. Prometheus's sends to Alertmanager also repeat while the alert remains active to refresh state; the diagram simplifies that to a single send for readability.

## 6. Troubleshooting: Pinpoint the Right Component Before Fixing

| Symptom | Check First | Component to Fix |
|---|---|---|
| Target is discovered but <code>up == 0</code> | **Status → Targets** page; endpoint, DNS, TLS, network, timeout | Exporter, scrape connectivity, Prometheus scrape config |
| Target or expected labels disappeared | Service discovery, <code>relabel_configs</code>, labels and filters | Discovery/relabeling in Prometheus |
| Target is healthy but metric is missing | <code>/metrics</code> endpoint, metric name, <code>metric_relabel_configs</code>, time range | Instrumentation and ingestion in Prometheus |
| Queries very slow or Prometheus RAM high | Cardinality, long range queries, sample count, recording rules, TSDB | Metric design, queries, and Prometheus resources |
| Dashboard shows "No data" | Data source, PromQL, variables, time range, permissions, panel transformations | Grafana and/or Prometheus query endpoint |
| Panel exceeds threshold but alert stays *inactive/pending* | Alert expression, label matching, <code>for</code>, rule evaluation, traffic gate | Alerting rule in Prometheus |
| Alert is *firing* in Prometheus but no message arrives | Prometheus → Alertmanager connection; route, matcher, receiver, silence, inhibition, delivery errors | Alertmanager and notification pipeline |
| Receiving repeated duplicate notifications | Alert labels, <code>group_by</code>, timing, multiple evaluation/HA sources, receiver policy | Alertmanager and alert organization |
| Grafana goes down yet notifications still arrive | Dashboard unreachable; check Grafana health | Grafana; the independent alerting path is still operating |
| Prometheus stops running and nobody is alerted | Rules are no longer evaluated; need external Prometheus monitoring, watchdog, or appropriate replicas | High-availability architecture of the monitoring stack |

**Note on lost targets:** <code>up{job="api"} == 0</code> only reports scrape failures for <code>up</code> series that still exist. To detect **no remaining <code>up</code> series at all** for a job, you can use:

~~~promql
absent(up{job="api"})
~~~

This expression is useful for checking if an entire job vanished, though it will not automatically identify individual missing replicas while other replicas remain. When verifying specific replicas, consider discovery, expected target lists, or replica-count sources.

## 7. Operational Design: High Availability, Performance, and Access Control

**Operational ownership.** The application team owns instrumenting accurate metrics and labels; the Prometheus team defines scrapes, retention, recording/alerting rules, and TSDB resources; the Alertmanager team maintains routes, receivers, and silence schedules; the dashboard team ensures queries, visualizations, and view permissions reflect business needs. One organization may assign one team to manage all three, yet the technical responsibilities remain distinct.

**High availability.** Running two Prometheus replicas scraping the same targets and evaluating the same rules reduces single-server failure risk, though each replica maintains its own local TSDB. Alertmanager can run as a cluster to coordinate silence and notification state. Running HA does not automatically merge TSDBs; if long-term history or multi-cluster querying is required, design an appropriate storage/query backend (such as a receiver for <code>remote_write</code>). Grafana queries its configured data sources and does not replace that retention mechanism.

**Data cost.** High-cardinality labels increase series counts in **Prometheus** immediately at ingestion, then degrade PromQL latency, recording rules, and Grafana panels. Before adding a label, check whether its value set is finite, needed for aggregation, and whether it creates per-request/per-user series. Avoid trying to "fix" poor instrumentation on the dashboard using overly heavy queries.

**Security and change control.** Restrict access to admin/config APIs and management endpoints, protect network traffic with appropriate TLS/authentication, keep receiver tokens out of public documentation, and enforce permissions on dashboards and silence creation. Who can adjust alert thresholds, who can mute notifications, and who has read-only panel access should be clearly defined to prevent accidental blind spots.

## 8. Hands-On Boundary Verification

You can practice in a test environment containing Prometheus, Alertmanager, Grafana, and an API/exporter:

1. **Verify collection:** open Prometheus **Status → Targets**, locate target <code>api:8080</code>; query <code>up{job="api"}</code> and the request counter metric.
2. **Verify rules:** validate config and rule files before applying using <code>promtool check config prometheus.yml</code> and <code>promtool check rules api.yml</code>; check **Status → Rules** and **Alerts** to observe *inactive*, *pending*, and *firing*.
3. **Verify delivery:** validate Alertmanager config with <code>amtool check-config alertmanager.yml</code>; inject controlled 5xx errors in staging, observe the alert in Prometheus, then verify routing, receivers, and notifications in Alertmanager. Replace placeholder URLs above with a real endpoint to receive messages.
4. **Verify dashboard:** use Grafana Explore or a panel with the error ratio query; cross-check values against the Prometheus expression browser for the same time range and label filters.
5. **Test fault isolation:** disable Grafana access in staging; verify scraping and alerting continue. Next, create a silence in Alertmanager and confirm the alert can still be *firing* in Prometheus while notifications are suppressed.

Expected outcome: after each test, you can identify **which component owns the behavior**, where its configuration lives, where to inspect status, and the real impact when that component fails.

### Self-Check

1. **To change the threshold from 5% to 10%:** edit the **alerting rule expression in Prometheus**, not the Alertmanager route.
2. **To send critical alerts to a different on-call group:** edit the **route/receiver in Alertmanager**, not the chart query.
3. **To display the error ratio over 24 hours instead of 1 hour:** change the **time range/panel in the dashboard**, without needing to change <code>scrape_interval</code>.
4. **To keep metrics longer:** review **TSDB retention and metric storage architecture**, rather than increasing Alertmanager's <code>repeat_interval</code>.
5. **To perform maintenance without being paged repeatedly:** create a **silence in Alertmanager** for the appropriate duration; the alerting rule still evaluates so actual state remains tracked.

Remember the architectural flow: **exporter → Prometheus (scrape, TSDB, PromQL, rules) → Alertmanager (notifications)**, while **Grafana → Prometheus (query)** handles visualization and investigation. Keeping these two branches separate is the foundation for scaling an observability stack while knowing clearly where data, alerts, and operator experience are controlled.
