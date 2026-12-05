# Distinguishing Application Failures from Observability Failures

When a dashboard shows no data, traces vanish, or an unusual alert fires, the operations team must determine **whether the application is failing or the observability system itself is failing**. Both failure types can produce similar symptoms yet have different root causes, impact levels, and remediations.

An **application failure** occurs when business functionality or request handling fails to meet requirements: requests return errors, latency breaches thresholds, the database is unreachable, or domain event listeners fail. An **observability failure** occurs when metrics, logs, or traces are not collected, transported, stored, or displayed properly, even while the application continues processing business traffic normally.

Both types of failures can also happen simultaneously. For example, an overloaded database causes requests to fail while the OpenTelemetry Collector stops exporting traces because its exporter queue is full. Therefore, a green or blank dashboard alone is never enough to conclude service health.

This lesson belongs to the **Alerting** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module covers using Spring Modulith to document application module boundaries and observe interactions across parts of Spring Boot via the module graph, Actuator, event metrics, tracing, and context propagation. We will combine these signals with Prometheus, Alertmanager, and internal Collector telemetry to classify incidents.

> Examples use Spring Boot 4.2, Spring Modulith 2.2, Micrometer, Prometheus, and OpenTelemetry Collector. Scraped metric names depend on the registry, naming conventions, and versions. Confirm actual metrics and labels from your endpoints or Prometheus before deploying rules to production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish application failures, observability failures, and simultaneous incidents.
2. Understand the layers of telemetry generation, collection, transport, storage, and querying.
3. Use health, request metrics, the event publication registry, logs, and traces to evaluate the application.
4. Monitor the status of Prometheus scraping, the OpenTelemetry Collector, and trace backends.
5. Design separate alerts for business/application failures and telemetry pipeline failures.
6. Write Prometheus alerting rules with **`for`**, labels, and annotations.
7. Use Alertmanager grouping, routing, inhibition, and silences to manage notifications.
8. Distinguish a metric value of 0 from missing metric data.
9. Design independent checks to detect when the entire observability stack goes dark.
10. Build runbooks that classify and resolve incidents without misdiagnosing the root cause.

## 2. Two Distinct Failure Types

### 2.1. Application Failure

An application failure is a fault in the business execution path or the application's ability to serve traffic. Examples:

- Sudden spike in HTTP 5xx responses.
- p95/p99 latency breaching SLOs.
- Exhausted database connection pools or query timeouts.
- One module failing when calling another module.
- A listener receiving a domain event and throwing an exception.
- Event publications accumulating, failing, or being abandoned by policy.
- JVM out-of-memory errors, saturated thread pools, or the application not receiving traffic.

In these cases, telemetry may still work cleanly: Prometheus scrapes succeed, logs capture full stack traces, traces show error spans, and dashboards clearly display the cause.

### 2.2. Observability Failure

An observability failure prevents the operations team from receiving reliable signals about the application. Examples:

- Prometheus cannot scrape **/actuator/prometheus**.
- Actuator endpoint port, base path, or access policy changed.
- OpenTelemetry Collector fails to receive spans or fails to export them to the backend.
- Exporter queue fills up, retries drag on, or the Collector drops telemetry.
- Log agent stops reading files or shipping logs.
- Tracing/logging/metrics backend fails to ingest data.
- Dashboards query the wrong metric name, labels, or time range.
- Clock skew makes timestamps hard to query.
- Sampling drops traces by design, yet dashboards misinterpret this as trace loss.

The application may still return HTTP 200 and process events normally while the observability pipeline is broken.

### 2.3. Both Failure Types Can Happen Together

~~~mermaid
flowchart TD
    A["Incident detected"] --> B{"Evidence of business/app failure?"}
    B -->|"Yes"| C["Application failure"]
    B -->|"Unclear"| D{"Evidence of telemetry pipeline failure?"}
    D -->|"Yes"| E["Observability failure"]
    D -->|"Unclear"| F["Insufficient data"]
    C --> G{"Is the telemetry pipeline failing?"}
    G -->|"Yes"| H["Both failure types"]
    G -->|"No"| I["Application failing, observability working"]
    E --> J["Check application via independent source"]
    F --> K["Run synthetic probe / independent check"]
~~~

Missing observability data is a **signal to investigate**, not proof that the application is either failing or healthy.

## 3. Observability Architecture and Possible Failure Points

A typical observability flow:

~~~mermaid
flowchart LR
    A["Spring Boot application"] --> B["Micrometer / Observation"]
    A --> C["Logging framework"]
    B --> D["Prometheus scrape"]
    B --> E["OTel SDK exporter"]
    C --> F["Log agent"]
    E --> G["OpenTelemetry Collector"]
    F --> H["Log backend"]
    G --> I["Trace backend"]
    D --> J["Prometheus TSDB"]
    J --> K["Grafana / Alert rules"]
    H --> L["Log search"]
    I --> M["Trace search"]
    K --> N["Alertmanager"]
    N --> O["On-call / incident channel"]
~~~

Each path can fail independently:

| Layer | Typical Failure | Verification Signal |
| --- | --- | --- |
| Application | Request or listener fails | HTTP status, business metrics, Event Publication Registry |
| Instrumentation | Fails to create meters/spans or missing tags | Actuator `/metrics`, log patterns, span attributes |
| Scrape/agent | Cannot read endpoint or log file | Prometheus **`up`**, agent health, scrape errors |
| Collector | Receiver refuses, processor drops, exporter errors | Collector internal metrics and logs |
| Storage/backend | Ingest error, quota full, slow queries | Backend health, ingest errors, query API |
| Dashboard/alerting | Wrong query, rule not evaluating, notification unrouted | Prometheus rule status, Grafana Explore, Alertmanager |
| On-call delivery | Receiver fails to deliver notifications | Alertmanager logs, receiver status, and target channel |

Never rely on a signal from the same pipeline to prove that entire pipeline is healthy. For instance, a Grafana dashboard cannot be the sole source confirming Grafana/Prometheus itself is operating.

## 4. Quick Triage Matrix

| Symptom | Application | Observability System | Initial Assessment |
| --- | --- | --- | --- |
| HTTP 5xx rises; Prometheus and traces still have data | Signs of failure | Appears healthy | Investigate application |
| HTTP 200 normal; Prometheus target **`up`** equals 0 | No evidence of business failure yet | Scrape error or unreachable target | Check endpoint, network, and process |
| External synthetic probe fails; app metrics also stop updating | Likely failing | May be failing alongside | Check app and monitoring path independently |
| HTTP 200, request counter rises, yet trace backend has no traces | Appears healthy | Likely tracing failure or sampling | Check sampled decision, exporter, Collector |
| Event publications rise; listener publications show FAILED | Event processing failure | Likely healthy | Investigate listener and registry |
| Dashboard blank while `/actuator/metrics` still returns data | Unclear | Prometheus scrape/query/dashboard issue | Investigate metrics pipeline |
| Logs show errors without matching traces | Errors are being logged | Tracing may be sampled or propagation/export failing | Use logs and trace IDs to analyze separately |
| Both Prometheus and Collector healthy yet zero requests | System may be idle | Likely healthy | Verify traffic expectation before alerting |

This is an initial classification. Always confirm from at least one independent source before finalizing the root cause.

## 5. Verifying Application Health with Business Signals

### 5.1. HTTP Status Codes and Request Metrics

Spring Boot automatically instruments Spring MVC and WebFlux requests with the default **`http.server.requests`** meter. This meter provides request counts, processing duration, and tags such as method, outcome, status, and URI depending on conventions.

After conversion via Prometheus naming conventions, the timer counter typically appears as **`http_server_requests_seconds_count`**. However, inspect **/actuator/prometheus** to confirm actual names and labels.

Example query for HTTP 5xx ratio:

~~~promql
sum(rate(http_server_requests_seconds_count{job="shop-modulith", status=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{job="shop-modulith"}[5m])),
  1e-9
)
~~~

If the result rises, it proves HTTP errors along the measured application or upstream path. It does not by itself reveal whether the cause is code, database, dependency, or gateway.

**Limitation:** exceptions handled inside controllers may not appear with the exception/status tags operators expect. Business failures may also return HTTP 200 with a rejection payload. Therefore, combine request metrics with business metrics and logs.

### 5.2. Latency and Saturation

Rising latency can stem from:

- CPU throttling or prolonged garbage collection.
- Slow database queries.
- HTTP dependency timeouts.
- Saturated thread pools or connection pools.
- Lock contention or event backlog processing.

A latency alert must use enabled histogram buckets. For example, if the application exports **`http_server_requests_seconds_bucket`**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="shop-modulith"}[5m])
  )
)
~~~

Without histogram buckets, this query will not work. Never substitute a non-aggregable per-instance percentile gauge and label it service-wide p95.

### 5.3. Health, Liveness, and Readiness

Actuator **health** reports the status of the application and configured health contributors. For Kubernetes, Spring Boot supports health groups:

- **/actuator/health/liveness**: whether the application remains alive per availability state.
- **/actuator/health/readiness**: whether the application is ready to accept traffic.

These two probes serve different purposes. **Liveness should not depend on external databases or services**; if an external dependency fails and flips liveness to DOWN, Kubernetes may restart instances en masse, triggering a cascading failure. Readiness can check dependencies if that matches how your system serves traffic.

If Actuator runs on a separate management port, health probes may succeed even when the main HTTP server cannot accept requests. Spring Boot lets you expose probe paths on the main server port with:

~~~yaml
management:
  endpoint:
    health:
      probes:
        add-additional-paths: true
~~~

With this setting, default paths **/livez** and **/readyz** can be served on the main port. This keeps probes closer to the application's real ingress path.

### 5.4. Spring Modulith Event Publication Registry

The publication counter tells you how many times events were published; it does not tell you whether listeners succeeded.

Spring Modulith's Event Publication Registry tracks publication states per transactional listener. Statuses include:

| Status | Meaning |
| --- | --- |
| PUBLISHED | Publication persisted and waiting to be processed or picked up |
| PROCESSING | Listener picked up the publication and is executing |
| COMPLETED | Listener finished successfully |
| FAILED | Listener threw an exception or publication was marked failed |
| RESUBMITTED | Failed publication was sent for reprocessing |
| ABANDONED | Policy decided to stop retrying a failed publication |

Publications stuck in PROCESSING or PUBLISHED can point to crashes, wedged listeners, or non-running workers. Inspect publication age and completion attempts rather than merely counting published events.

The `EventPublicationRegistry` API provides operations to query incomplete publications, such as **`findIncompletePublications()`** and **`findIncompletePublicationsOlderThan(Duration)`**. You can build a dedicated health indicator or gauge on top of these queries; that is custom application instrumentation, so do not assume a built-in Prometheus metric exists for every registry status.

## 6. Verifying the Observability System

### 6.1. Checking Prometheus Scrapes

Prometheus generates the **`up`** metric for each scrape target:

- **`up = 1`**: the latest scrape succeeded.
- **`up = 0`**: the scrape failed or the target was unreachable.

Example:

~~~promql
up{job="shop-modulith"}
~~~

**`up = 0` alone does not prove the Spring Boot process died.** Causes can include:

- Process stopped or port not listening.
- Network/firewall/DNS failure.
- Actuator port or base path changed.
- Endpoint no longer exposed.
- Security requires authentication that Prometheus is not providing.
- TLS certificate or scrape timeout errors.

Pair with external blackbox probes hitting URLs real clients use. If scrape targets are down while business URLs succeed, the issue likely lies in the management endpoint or monitoring path.

### 6.2. Checking OpenTelemetry Collector

The Collector exposes internal telemetry for self-monitoring. OpenTelemetry documentation describes metrics for:

- Receiver accepted/refused telemetry.
- Processor input/output.
- Exporter sent/failed telemetry.
- Exporter queue size and capacity.
- Request count, duration, and size.
- Process uptime, CPU, and memory.

By default, the Collector commonly exposes internal Prometheus metrics on port **8888** at **/metrics**; verify exact addresses and config for your running version.

Common metric names look like:

~~~text
otelcol_receiver_accepted_spans
otelcol_receiver_refused_spans
otelcol_exporter_sent_spans
otelcol_exporter_send_failed_spans
otelcol_exporter_queue_size
otelcol_exporter_queue_capacity
~~~

Exact names and suffixes can vary by Collector version/registry. Treat the Collector's own **/metrics** endpoint as the source of truth.

Example check for export failures:

~~~promql
rate(otelcol_exporter_send_failed_spans[5m]) > 0
~~~

Example tracking queue utilization:

~~~promql
otelcol_exporter_queue_size
/
clamp_min(otelcol_exporter_queue_capacity, 1)
~~~

A steadily rising queue alongside send failures signals the exporter cannot keep up or the backend/network is impaired. A single send failure does not automatically mean data loss because the exporter may retry; inspect queue depth, retries, failure duration, and Collector logs.

### 6.3. Do Not Compare Accepted and Sent Mechanically

Receiver accepted spans and exporter sent spans do not have to match in the same window because pipelines may involve:

- Sampling or filtering.
- Routing to multiple exporters.
- Batching and queuing delaying egress.
- Processors dropping or transforming data.
- Replication creating multiple outbound copies.
- Sending only selected signal types.
- Data still buffered in queues.

To verify data loss, compare matching signal types, traces/paths, and time windows while accounting for processors. A count mismatch alone does not prove data was lost.

### 6.4. Checking the Backend and Dashboards

Even when the Collector exports successfully, the backend may:

- Reject ingestion due to quotas.
- Lag on indexing or compaction.
- Fail to retain data due to retention/configuration settings.
- Hit query timeouts or scan limits.
- Hold the data while dashboards filter the wrong service, environment, time range, or labels.

Verify layer by layer:

1. Does data appear at the source endpoint?
2. Did the Collector/agent receive it?
3. Did the exporter send it successfully?
4. Did the backend confirm ingestion?
5. Do direct backend queries find it?
6. Does the dashboard use the right query and time range?

## 7. Dedicated Alerts for Application Failures

Alerts should reflect user or business impact. Avoid alerting on every technical exception without clear thresholds or remediation actions.

### 7.1. Application Target Unscrapable

~~~yaml
groups:
  - name: application-availability
    rules:
      - alert: ApplicationScrapeUnavailable
        expr: up{job="shop-modulith"} == 0
        for: 2m
        labels:
          severity: critical
          category: target-availability
        annotations:
          summary: "Cannot scrape shop-modulith"
          description: "Prometheus could not scrape metrics from {{ $labels.instance }} for at least 2 minutes."
          runbook: "Check process, management port, endpoint exposure, auth, and network."
~~~

This alert detects an unavailable scrape target. It **does not yet distinguish** a dead process from a broken management path/network. To classify, cross-check blackbox probes and application logs.

### 7.2. High HTTP 5xx Rate

~~~yaml
      - alert: ApplicationHigh5xxRate
        expr: |
          (
            sum(rate(http_server_requests_seconds_count{job="shop-modulith",status=~"5.."}[5m]))
            /
            clamp_min(sum(rate(http_server_requests_seconds_count{job="shop-modulith"}[5m])), 1e-9)
          ) > 0.05
        for: 10m
        labels:
          severity: page
          category: application
        annotations:
          summary: "HTTP 5xx ratio exceeds 5%"
          description: "5xx error ratio stayed above 5% for 10 minutes."
          runbook: "Check logs, dependency spans, database, and recent deployments."
~~~

The 5% threshold and 10-minute duration are examples. Choose thresholds based on actual SLOs and baselines. Verify metric names and status labels in Prometheus; if your application meters use another naming convention, adjust the query.

### 7.3. p95 Latency Exceeds SLO

~~~yaml
      - alert: ApplicationHighP95Latency
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(http_server_requests_seconds_bucket{job="shop-modulith"}[5m])
            )
          ) > 1
        for: 10m
        labels:
          severity: warning
          category: application
        annotations:
          summary: "p95 HTTP latency exceeds 1 second"
          description: "p95 latency remained above 1 second for 10 minutes."
          runbook: "Check JVM, thread pools, database, and downstream spans."
~~~

This example requires histogram buckets to be exported. Replace the 1-second threshold with your API's real SLO.

### 7.4. Publication Failures in Spring Modulith

Do not assume **`module.events.published`** measures listener completion. When alerting on publication status, you can:

- Query the Event Publication Registry periodically.
- Export dedicated gauges/counters for FAILED, overly old PROCESSING, or ABANDONED publications.
- Attach bounded labels such as module and listener type.
- Alert when publication count or age breaches business thresholds.

Example application-registered metric names:

~~~text
spring_modulith_event_publications_incomplete{module="inventory"} 12
spring_modulith_event_publications_failed{module="inventory"} 3
~~~

These are **illustrative custom metrics**, not default Spring Modulith metric names. Since the registry stores publications per listener, metrics must clearly define whether they count publications or listener-target pairs to avoid miscounting.

## 8. Dedicated Alerts for Observability Failures

### 8.1. Collector Target Unavailable

~~~yaml
groups:
  - name: observability-pipeline
    rules:
      - alert: OpenTelemetryCollectorUnavailable
        expr: up{job="otel-collector"} == 0
        for: 2m
        labels:
          severity: critical
          category: observability
        annotations:
          summary: "Cannot scrape OpenTelemetry Collector"
          description: "Collector target {{ $labels.instance }} is not responding to scrapes."
          runbook: "Check Collector process, internal telemetry endpoint, network, and deployment."
~~~

An unavailable Collector target does not prove the application is down. It can cause trace pipeline loss or SDK queue buildup; inspect logs and independent metric paths.

### 8.2. Continuous Exporter Span Send Failures

~~~yaml
      - alert: OpenTelemetrySpanExportFailures
        expr: rate(otelcol_exporter_send_failed_spans[5m]) > 0
        for: 5m
        labels:
          severity: warning
          category: observability
        annotations:
          summary: "Collector experiencing span send failures"
          description: "Exporter has sustained send failures; inspect queue, retries, and backend."
          runbook: "Check backend endpoint, TLS, authentication, quotas, and Collector logs."
~~~

The metric name here follows Collector internal telemetry conventions. Confirm exact names and semantics in your running version.

### 8.3. Exporter Queue Nearly Full

~~~yaml
      - alert: OpenTelemetryExporterQueueNearCapacity
        expr: |
          (
            otelcol_exporter_queue_size
            /
            clamp_min(otelcol_exporter_queue_capacity, 1)
          ) > 0.8
        for: 10m
        labels:
          severity: warning
          category: observability
        annotations:
          summary: "Exporter queue nearly full"
          description: "Queue usage exceeded 80% of capacity for 10 minutes."
          runbook: "Check send failures, backend throughput, queue configuration, and Collector resources."
~~~

The 80% threshold is illustrative. Verify that queue metrics are gauges, labels align between size and capacity, and whether the backend exporter is retrying.

### 8.4. Telemetry Stops Arriving

You can use **`absent_over_time()`** on a series expected to exist continuously:

~~~promql
absent_over_time(up{job="shop-modulith"}[10m])
~~~

However, `up` may be absent if a target dropped out of service discovery or the label selector is wrong. For low-traffic applications, never conclude failure from an absent request counter. Alert on **continuously expected signals**, such as scrape targets, synthetic probes, or periodic application heartbeat metrics.

Do not confuse:
- Metric value **0**: series exists and equals 0.
- Metric has no series: no data yet, stale series, or mismatched selector.
- Scrape **`up = 0`**: target is known, but scrape failed.
- Missing `up` series: target was never discovered or was removed.

## 9. Alerting Rules and Alertmanager

Prometheus alerting rules evaluate PromQL expressions. When an expression returns one or more series, the corresponding alert becomes active. The **`for`** clause requires the condition to persist continuously before firing; **`keep_firing_for`** keeps the alert firing briefly after the condition clears to avoid flapping.

Example rule file:

~~~yaml
groups:
  - name: application
    interval: 30s
    rules:
      - alert: ApplicationHigh5xxRate
        expr: |
          sum(rate(http_server_requests_seconds_count{job="shop-modulith",status=~"5.."}[5m]))
          /
          clamp_min(sum(rate(http_server_requests_seconds_count{job="shop-modulith"}[5m])), 1e-9)
          > 0.05
        for: 10m
        keep_firing_for: 5m
        labels:
          severity: page
          team: shop
        annotations:
          summary: "High HTTP 5xx rate"
          description: "5xx ratio is {{ $value }}."
          runbook_url: "https://runbooks.example/application-5xx"
~~~

In this example:

- **`expr`** defines the condition.
- **`for`** filters brief spikes.
- **`keep_firing_for`** reduces rapid toggling when metrics hover near the threshold.
- **`labels`** classify, route, and group alerts.
- **`annotations`** supply human-readable text and runbook links.

### 9.1. Alertmanager Grouping

Alertmanager receives alerts from Prometheus, then deduplicates, groups, and routes them to receivers such as email, PagerDuty, or other notification systems.

Conceptual configuration example:

~~~yaml
route:
  receiver: default-ops
  group_by: [alertname, cluster, service]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - category="observability"
      receiver: observability-ops
    - matchers:
        - severity="page"
      receiver: on-call

receivers:
  - name: default-ops
  - name: observability-ops
  - name: on-call
~~~

These receiver names are illustrative logical names; real configs must declare integrations matching your notification systems.

### 9.2. Inhibition and Silences

When an entire cluster or large network loses connectivity, hundreds of alert instances may fire simultaneously. Alertmanager inhibition suppresses secondary alerts when a root-cause alert is already firing. For example, while **ClusterUnreachable** fires, you can suppress **ApplicationScrapeUnavailable** alerts in the same cluster to prevent notification storms.

Silences pause notifications matching selectors for a defined window, such as planned maintenance. Silences do not fix application state or replace investigation; always document author, reason, and expiration.

## 10. Designing Independent Observation

If both the application and the observability pipeline share a single dependency, a fault in that dependency can destroy both data and detection capability. Maintain at least some independent checks:

### 10.1. External Synthetic Probes

An external blackbox probe running outside the cluster calls real endpoints, such as:

- **GET /health** or properly secured readiness endpoints.
- A read-only API testing a user flow.
- A lightweight synthetic transaction with a dedicated correlation ID.

Probes should test DNS, TLS, routing, authentication, and response time from a client perspective. An internal health endpoint alone does not prove public routes or gateways work.

### 10.2. Monitoring the Monitoring

Monitor:

- Prometheus target health and rule evaluation.
- Alertmanager process/cluster health and receiver errors.
- Collector internal metrics, queues, and exporter failures.
- Log agent health and backlogs.
- Backend ingestion/query availability.
- Grafana datasource/query failures.

These health signals should be collected over an independent path or at least checked from outside the pipeline being monitored.

### 10.3. Intentional Heartbeats

If you need to detect telemetry stoppage during zero-traffic periods, emit a periodic heartbeat metric or synthetic event. Heartbeat-based alerts only make sense when the emission schedule is defined and verified independently.

Conceptual PromQL example:

~~~promql
time() - max(application_heartbeat_timestamp_seconds{job="shop-modulith"}) > 180
~~~

The timestamp metric is a custom gauge emitted by the application or agent. It is not a built-in Spring Boot metric. If the application pauses or its scheduler stalls, the heartbeat stops too; analyze alongside **`up`** and blackbox probes.

### 10.4. Inspecting Logs and Traces via Correlation ID

When request metrics show rising 5xx responses:

1. Extract `traceId` from logs if present.
2. Look up the matching trace in the backend.
3. Inspect error spans along with `module.identifier`, `module.method`, and `module.invocation-type`.
4. If no trace exists, check sampled decisions, parent context, exporter, and Collector.
5. Continue investigating with logs and business metrics even when the trace backend has no data.

Never treat "trace not found" as proof that a request never happened.

## 11. Scenario-Based Triage Matrix

| Scenario | Data to Check | Classification Direction |
| --- | --- | --- |
| Blackbox fails, `up=0`, app logs show startup/crash errors | External probe, scrape status, process logs | Application failure likely cascading into observability failure |
| Blackbox succeeds, request metrics have data, trace backend empty | Probe, Prometheus, Collector internal metrics | Tracing pipeline/sampling/propagation issue |
| Blackbox succeeds, `/actuator/metrics` has data, Prometheus `up=0` | Local Actuator, target config, auth/network | Prometheus scrape failure |
| Prometheus target UP, Grafana panel shows No data | Direct Prometheus query, labels, time range | Dashboard/query failure |
| Collector receives spans, exporter fails and queue grows | Collector accepted/refused/sent/failed/queue | Observability export failure |
| Request 200, event publication counter rises, registry shows FAILED | Business response, event registry, listener logs | Application/domain processing failure |
| Request 5xx, trace has ERROR span, Collector queue normal | Request metrics, traces, logs | Application failure, observability healthy |
| Request 5xx, traces missing, Collector exporter failures rising | Application logs, request metrics, Collector metrics | Both failure types |
| No request metrics while service may simply be idle | Blackbox, `up`, traffic expectation | Insufficient data to declare application failure |
| Event publication counter flat while request traffic is also 0 | Request metrics, synthetic traffic | Likely normal idle state |

## 12. Incident Triage Runbook

When an alert fires or users report errors, proceed in order:

### Step 1 — Confirm User Impact

- Trigger a synthetic probe from an independent location.
- Test key business APIs.
- Check status codes and latency.
- Scope whether the issue affects the whole service, one route, or a subset of users.

If the probe fails, prioritize checking the application path, gateway, DNS, TLS, and dependencies.

### Step 2 — Confirm Prometheus Scraping

- Check **`up{job="shop-modulith"}`**.
- Verify target URL, port, path, and authentication.
- Call **/actuator/prometheus** directly from Prometheus's network.
- Check target labels and service discovery.

If app URLs succeed while scrapes fail, fix the management endpoint or scrape configuration.

### Step 3 — Confirm the Application Emits Signals

- Query **/actuator/metrics** to inspect meters.
- Check request counters, JVM, executor, and database metrics.
- Check domain event publication counters.
- Check the Event Publication Registry if listener status is needed.

If the source has data while backends do not, investigate from scrape/collector onward.

### Step 4 — Inspect the Telemetry Pipeline

- Collector receiver accepted/refused counts.
- Processor pipelines and filtering/sampling.
- Exporter sent/failed counters.
- Queue size/capacity, retries, and Collector logs.
- Backend ingestion errors and query visibility.

If the Collector receives data while exports fail, troubleshoot network, TLS, auth, quotas, or backend availability.

### Step 5 — Classify Scope and Update Incident

Classify into one of four states:

1. Application failure.
2. Observability failure.
3. Both occurring together.
4. Insufficient data.

Record evidence, start time, impact, confirmed root cause, and which telemetry paths remain trustworthy.

## 13. Common Reasoning Mistakes

| Wrong Inference | Why It Is Wrong | Correct Reasoning |
| --- | --- | --- |
| "Blank dashboard means the app is dead." | Dashboard/query/backend may be broken or traffic is idle | Check blackbox, scrapes, and source metrics |
| "Prometheus `up=0` definitely means the process is down." | Network, auth, path, and TLS also break scrapes | Test endpoint from the scrape network and check process logs |
| "No trace means the request never ran." | Sampling, propagation, or exporters can drop traces | Cross-check request metrics and logs |
| "Collector process running means traces were saved." | Exporters may queue or fail sends | Check internal telemetry and backend queries |
| "Exporter send succeeded means backend queries see it immediately." | Ingest/indexing/querying may lag or fail | Verify directly in backend |
| "Event publication counter rose means listener succeeded." | Counter measures publication | Inspect Event Publication Registry |
| "Event metric flat means event publisher is broken." | There may be zero traffic or meter not initialized | Cross-check request/business metrics |
| "Liveness DOWN so restart every instance." | External dependency outages can cause restart storms if liveness checks dependencies | Keep liveness process-focused; use readiness for traffic |
| "Raising sampling will recover already-dropped traces." | SDK/Collector cannot recover unsent data | Adjust policy for future runs |
| "Accepted spans != sent spans definitely means data loss." | Routing, replication, batching, filtering, and sampling change counts | Compare matching pipelines and signal types |
| "Alert firing means page immediately." | Alert may be warning, pending, or grouped/inhibited | Check severity, action, and receiver |

## 14. Practice: Building a Two-Group Alert Suite

### 14.1. Prepare Metrics and Labels

Verify the application exports:

- HTTP request counts/durations.
- JVM memory, GC, and process metrics.
- Event publication counters.
- Custom listener outcome metrics if needed.
- Collector internal metrics.
- Prometheus `up` and synthetic probe results.

Never create rules on unverified metric names. If a needed metric is missing, instrument intentionally and assign an owner.

### 14.2. Write Application Alerts

Create rules for 5xx rates and latency using **`for`** to filter brief spikes. For event listeners, add metrics or health indicators backed by the publication registry.

### 14.3. Write Observability Alerts

Create rules for:

- Prometheus scrape target unavailable.
- OpenTelemetry Collector unavailable.
- Sustained exporter send failures.
- Exporter queue nearly full.
- Backend ingestion or query failures.
- Missing heartbeat/synthetic probe data.

### 14.4. Test the Alerts

In staging:

1. Create a controlled test endpoint returning 500.
2. Confirm `ApplicationHigh5xxRate` moves from pending to firing.
3. Temporarily misconfigure the scrape path to test `ApplicationScrapeUnavailable`.
4. Briefly block Collector-to-backend connectivity to test send failures/queue alerts.
5. Restore configuration and confirm alerts resolve.
6. Verify Alertmanager grouping, routing, silences, and receivers.

Never break production pipelines just to test alert rules.

## 15. Practice Exercises

### Exercise 1 — Classify Four Scenarios

Classify these cases:

- API returns 500; Prometheus and traces still work.
- API returns 200; Collector fails to export traces.
- API returns 500; Collector also fails to send spans.
- Dashboard has no data, yet synthetic probes and APIs succeed.

Explain each conclusion using at least two pieces of evidence.

### Exercise 2 — Test Health Groups

Configure **/actuator/health/liveness** and **/actuator/health/readiness**. Make the database unavailable in a lab environment and observe which probe changes. Explain why not every external dependency should be placed in liveness.

### Exercise 3 — Create an HTTP 5xx Alert

Use **`http_server_requests_seconds_count`** or your application's equivalent metric. Write PromQL computing the 5xx ratio; set **`for: 5m`** and add annotations with a runbook.

### Exercise 4 — Create Collector Alerts

Scrape Collector internal telemetry. Monitor exporter send failures and queue utilization. Simulate a backend rejecting telemetry and observe alerts.

### Exercise 5 — Separate Publication from Listener Failure

Publish a domain event with a succeeding listener, then test a failing listener. Compare the publication counter with Event Publication Registry statuses. Explain why both signals are necessary.

### Exercise 6 — Test Missing Dashboard Data

Temporarily alter a query label in Grafana so a panel returns No data while Prometheus holds the series. Use Explore and direct queries to isolate the fault to the dashboard.

### Exercise 7 — Design Alertmanager Routing

Create separate routes for `category=application` and `category=observability`. Group by service/cluster; configure inhibition so one cluster outage does not spawn hundreds of secondary notifications.

## 16. Review Questions

1. How do application failures and observability failures differ?
2. Why doesn't missing telemetry prove the application is dead?
3. Why is Prometheus `up=0` insufficient on its own to conclude the process is down?
4. What kinds of errors does Spring Boot's `http.server.requests` help detect?
5. Why might business failures not show up as HTTP 5xx?
6. How do liveness and readiness differ?
7. Why shouldn't liveness depend on the database?
8. Which statuses does the Spring Modulith Event Publication Registry provide?
9. Does `module.events.published` measure listener completion?
10. Which issues does Collector internal telemetry help diagnose?
11. Why shouldn't accepted spans and sent spans be compared as numbers that must always match?
12. What problems do Prometheus `for` and `keep_firing_for` solve?
13. How do Alertmanager grouping, inhibition, and silences differ?
14. Why do you need synthetic probes independent of the monitoring pipeline?
15. When Grafana shows no data, which layers should you inspect?

## 17. Key Takeaways

**An application failure is a fault in serving traffic or processing business logic; an observability failure is a fault in collecting and presenting signals about the system.** They can occur independently or simultaneously. Use request metrics, health checks, business metrics, and the Event Publication Registry to verify business execution; use Prometheus `up`, Collector internal telemetry, exporter queues, and backend checks to verify the observability pipeline.

In Spring Modulith, publication counts only indicate events were published; the registry lets you check whether listeners are pending, processing, completed, or failed. In tracing, missing traces may reflect sampling or export failures, not proof that requests never ran.

Design alerts in two separate groups, align thresholds and hold durations with SLOs, provide runbooks, and use Alertmanager to group and inhibit notifications. Keep an independent verification path such as synthetic probes so you still detect incidents even when the observability system itself fails.

### Official References

- [Spring Boot — Actuator Health, Liveness and Readiness Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
- [Spring Boot — Metrics and HTTP Server Request Instrumentation](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Spring Modulith 2.2 — Production-ready Features and Observability Metrics](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html).
- [Spring Modulith — Working with Application Events: Event Publication Registry and lifecycle](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Modulith — EventPublicationRegistry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html).
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
- [Prometheus — Alertmanager Concepts](https://prometheus.io/docs/alerting/latest/alertmanager/).
- [OpenTelemetry Collector — Internal Telemetry and Monitoring](https://opentelemetry.io/docs/collector/internal-telemetry/).
- [OpenTelemetry Collector — Configuration and Health Check Extension](https://opentelemetry.io/docs/collector/configuration/).
