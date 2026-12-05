# Metrics Present in Actuator but Not Reaching the Collection System

> **Chapter:** Troubleshooting  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG or tool-calling flow testing; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between meters existing in-process, data displayed by Actuator, data being scraped, and data reaching the central backend.
2. Distinguish the JSON `/actuator/metrics` endpoint from the Prometheus exposition endpoint `/actuator/prometheus`.
3. Diagnose mismatched ports, paths, context paths, security, networking, service discovery, and scrape configuration.
4. Spot metrics dropped by relabeling, metric relabeling, sample limits, or collector filters.
5. Distinguish scrape errors from `remote_write` errors or export errors from the OpenTelemetry Collector.
6. Use `curl`, Prometheus targets, PromQL, `promtool`, and integration tests to pinpoint the exact layer dropping metrics.
7. Design a safe, observable collection pipeline with regression tests for Spring AI VectorStore metrics.

## 1. Symptom and Incident Scope

The Spring AI application already has meters in Actuator. For example, calling `/actuator/metrics` shows VectorStore-related meters, yet the Prometheus dashboard or central monitoring system has no data.

This indicates that at least part of the in-process instrumentation is working. The investigation needs to focus on endpoint publication, scraping, data processing, or forwarding.

Common causes:

- Prometheus is scraping the wrong port, host, path, or scheme.
- Actuator runs on a separate management port, yet the target still points to the application port.
- `/actuator/metrics` is exposed, while `/actuator/prometheus` is not exposed or lacks a Prometheus registry.
- Spring Security, a reverse proxy, ingress, or network policy returns 401, 403, 404, or connection refused.
- The Prometheus target is not selected by service discovery due to wrong namespace, labels, selector, or annotations.
- `relabel_configs` drops the target or rewrites the address/path incorrectly.
- `metric_relabel_configs` drops the exact metric you are looking for.
- Sample limit, label limit, body size limit, or scrape timeout causes the scrape to fail.
- Prometheus scraped the data, but `remote_write` fails to forward it to the backend.
- OpenTelemetry Collector receives the scrape, but a filter processor or exporter drops the data.
- The dashboard queries the wrong metric name, labels, datasource, or time range.

**Trace the data hop-by-hop from the endpoint to the backend.** Do not change the application registry once the endpoint proves the meter exists; first identify which hop is not receiving data.

### 1.1. Metric Path

~~~mermaid
flowchart TD
  A["Spring AI VectorStore Observation"] --> B["Observation / MeterRegistry"]
  B --> C["Actuator MeterRegistry"]
  C --> D["/actuator/metrics"]
  C --> E["PrometheusMeterRegistry"]
  E --> F["/actuator/prometheus"]
  F --> G["Prometheus scrape target"]
  G --> H["Prometheus TSDB"]
  H --> I["remote_write queue"]
  I --> J["Remote metrics backend"]
  H --> K["Grafana / dashboard"]

  F --> L["OpenTelemetry Collector Prometheus receiver"]
  L --> M["Processors"]
  M --> N["OTLP / Prometheus exporter"]
  N --> J
~~~

The diagram shows two common collection branches:

- Prometheus scrapes the application directly and stores data in TSDB; it may then `remote_write` to another backend.
- OpenTelemetry Collector scrapes the Prometheus endpoint or receives OTLP metrics, processes them, and exports them to the backend.

A system may use both or only one branch. Identify the actual architecture before inspecting.

### 1.2. Layers and Required Evidence

| Layer | Evidence of Success | When Failing |
|---|---|---|
| MeterRegistry | Meter appears in `/actuator/metrics` | Inspect instrumentation/registry |
| Prometheus exposition | Series appears in `/actuator/prometheus` | Inspect registry exporter and endpoint |
| Scrape target | Target is UP and scrape succeeds | Inspect URL, auth, TLS, network, timeout |
| Prometheus ingestion | Direct query shows new series | Inspect metric relabel, sample limits, scrape window |
| Remote write | Destination backend receives new samples | Inspect queue, auth, network, and write relabel |
| Collector pipeline | Receiver ingests, processor keeps, exporter sends | Inspect pipeline wiring, filters, exporter |
| Dashboard | Queries the right series and time range | Inspect datasource, labels, query, and timezone |

## 2. Distinguishing the Actuator Metrics Endpoint from the Prometheus Endpoint

This is the single most common configuration mistake.

### 2.1. `/actuator/metrics` Is a JSON Diagnostic Endpoint

This endpoint lets you view meters registered in-process. For example:

~~~http
GET /actuator/metrics
~~~

You can then query a specific meter:

~~~http
GET /actuator/metrics/db.vector.client.operation
~~~

Actual meter names depend on the Spring AI/Micrometer version. The endpoint typically returns JSON containing the meter name, measurements, and available tags. This is an inspection interface for operators, **not the Prometheus text exposition format**.

Prometheus cannot scrape the JSON Actuator metrics endpoint as if it were a Prometheus endpoint. If a target configures the path `/actuator/metrics`, scraping can fail due to an incompatible format or a parser unable to read the payload.

### 2.2. `/actuator/prometheus` Is the Exposition Endpoint

When the application has a Prometheus registry implementation, this endpoint outputs data in Prometheus format:

~~~http
GET /actuator/prometheus
~~~

A timer may be represented by series such as:

~~~text
db_vector_client_operation_seconds_count{...} 12
db_vector_client_operation_seconds_sum{...} 0.42
~~~

Exact names and histogram series depend on the registry, naming convention, timer configuration, and version. Take names from the actual response rather than guessing.

### 2.3. Reference Spring Boot Configuration

Example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - health
          - info
          - metrics
          - prometheus
~~~

To have the Prometheus endpoint, the runtime classpath needs a Prometheus registry implementation compatible with Spring Boot/Micrometer. Having Actuator alone does not guarantee the Prometheus endpoint is created.

Do not expose all Actuator endpoints just to fix a scrape error. Expose only necessary endpoints and protect them with security/network policy.

### 2.4. Separate Management Port

An application may serve HTTP APIs on port 8080 and management endpoints on port 8081:

~~~yaml
server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include:
          - health
          - prometheus
          - metrics
~~~

In this case, Prometheus must scrape the management port. If it still scrapes port 8080, the target may return 404 or route to the API server without Actuator.

Beyond the port, check:

- Whether `management.server.address` restricts binding to localhost or another interface.
- Whether `management.endpoints.web.base-path` has been changed.
- Whether `server.servlet.context-path` or a reverse proxy adds a prefix.
- Whether `management.endpoints.web.path-mapping` renames the endpoint.
- TLS termination and HTTP/HTTPS scheme between the proxy and the application.

Never assume the URL is always `host:8080/actuator/prometheus`.

## 3. Checking the Endpoint Directly from Where the App Runs

Before opening a dashboard, call the endpoint directly from a machine/container that can reach the application.

### 3.1. Check HTTP Status and Content Type

~~~bash
curl -i http://localhost:8081/actuator/prometheus
~~~

The expected result is HTTP 200 with a body in Prometheus exposition format. If the endpoint requires HTTPS:

~~~bash
curl -i https://localhost:8443/actuator/prometheus
~~~

Do not disable TLS verification in production just to make scraping work. If a certificate is invalid, fix the trust chain/hostname or the scraper's TLS configuration.

### 3.2. Check JSON Metrics and Exposition Separately

~~~bash
curl -i http://localhost:8081/actuator/metrics
curl -i http://localhost:8081/actuator/prometheus
~~~

Reading the results:

| `/actuator/metrics` | `/actuator/prometheus` | Investigation Direction |
|---|---|---|
| Has meter | Has series | Application is publishing; move on to inspecting the scraper |
| Has meter | 404 | Endpoint not exposed, registry exporter missing, or path differs |
| Has meter | 401/403 | Security policy is blocking the exposition endpoint |
| Has meter | 200 but missing expected series | Check meter name, registry, filters, and whether meter has been recorded |
| No meter | No series | Go back to instrumentation/registry |
| 404 on both | Base path, management port, or exposure may be wrong | Inspect effective config and routes |

### 3.3. Distinguishing 401, 403, 404, and Connection Errors

- **401 Unauthorized:** the scraper has not provided valid credentials or the proxy requires authentication.
- **403 Forbidden:** the request reached the security layer, but the principal lacks permission.
- **404 Not Found:** wrong path/port/context path, endpoint not exposed, or wrong proxy route.
- **301/302 Redirect:** may be redirecting to HTTPS, a login page, or another route; Prometheus scraping needs the exact direct URL.
- **Connection refused:** no process listening at that address/port or wrong port mapping.
- **Timeout:** network, firewall, proxy, overloaded server, or scrape timeout too short.
- **TLS error:** mismatched CA, hostname, certificate chain, SNI, or protocol.
- **200 with HTML/JSON body:** scraping the wrong endpoint or a proxy returning another page.

Do not put tokens/passwords into shell command history or tickets. If the endpoint requires auth, configure a secret file or secret manager as supported by the scraper.

### 3.4. Calling from the Right Network Namespace

An endpoint working on `localhost` inside the application container does not prove Prometheus in another namespace can reach it. Test from:

- The pod/container running Prometheus or Collector.
- The node/network segment actually performing the scrape.
- The Service DNS or load balancer used by the scraper.

Check DNS, ports, routes, NetworkPolicy, firewalls, ingress, and service mesh. Avoid testing only from a laptop and concluding internal networking works.

## 4. Inspecting the Prometheus Scrape Configuration

Prometheus needs to know the target, scheme, path, port, interval, and authentication method.

### 4.1. Minimal Static Target Configuration

~~~yaml
scrape_configs:
  - job_name: spring-ai-evaluation
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - app-host.internal:8081
        labels:
          service: spring-ai-evaluation
          environment: staging
~~~

This is an example for lab/staging. In production, targets are typically generated via Kubernetes service discovery, cloud service discovery, or file-based discovery; credentials and TLS must be configured according to policy.

### 4.2. Fields to Cross-Check

| Field | Question |
|---|---|
| `job_name` | Is the target in the right job? |
| `targets` | Are host/port reachable from Prometheus? |
| `metrics_path` | Is it `/actuator/prometheus`? |
| `scheme` | Does the endpoint use HTTP or HTTPS? |
| `scrape_interval` | Are you waiting on the wrong time window? |
| `scrape_timeout` | Is it long enough without exceeding the interval? |
| `tls_config` | Are CA, `server_name`, and certificates correct? |
| `authorization`/`basic_auth` | Are credentials valid and granted the right permissions? |
| `proxy_url` | Does the proxy route to the management port? |
| `params` | Are any query parameters required? |

If the application uses a separate management port, the scrape target must point to that port. If the base path or reverse proxy prefix changes, `metrics_path` must match the final URL Prometheus calls.

### 4.3. Inspecting Targets in the Prometheus UI

Open the Prometheus Targets page or the protected targets API endpoint. For each target, check:

- Does the target appear?
- Is the state UP or DOWN?
- Last scrape time and last scrape duration.
- Last error.
- Labels after relabeling.
- Discovered labels and final labels if supported by the UI.

If the target does not appear, investigate service discovery and relabeling first. If the target appears but is DOWN, read the specific HTTP/TLS/network error.

### 4.4. Using Prometheus Self-Monitoring Metrics

Some useful metrics:

~~~promql
up{job="spring-ai-evaluation"}
~~~

A value of `1` means the latest target scrape succeeded; `0` means the scrape failed. If no series exists, the target may not have been discovered or the job/label selector is wrong.

Number of samples read from the target:

~~~promql
scrape_samples_scraped{job="spring-ai-evaluation"}
~~~

Number of samples remaining after metric relabeling:

~~~promql
scrape_samples_post_metric_relabeling{job="spring-ai-evaluation"}
~~~

Scrape duration:

~~~promql
scrape_duration_seconds{job="spring-ai-evaluation"}
~~~

New series created during the scrape:

~~~promql
scrape_series_added{job="spring-ai-evaluation"}
~~~

The exact names and availability of self-monitoring metrics depend on the Prometheus version. They help locate discrepancies between samples read and samples retained.

### 4.5. Reading Sample Count Differences

Example:

| Metric | Value |
|---|---:|
| `scrape_samples_scraped` | 1,250 |
| `scrape_samples_post_metric_relabeling` | 1,020 |

Prometheus read 1,250 samples, yet only 1,020 remained after metric relabeling. There are 230 samples dropped or not kept by the scrape's relabeling pipeline. Inspect `metric_relabel_configs` and `drop`/`keep` rules.

If the two values are equal, that still does not prove all desired metrics are present; the endpoint might never have emitted that metric or the target might be scraping the wrong application.

## 5. Relabeling Can Drop Metrics

Prometheus has multiple relabeling stages. Confusing them easily causes targets or samples to disappear.

### 5.1. `relabel_configs`: Modifying or Dropping Targets Before Scraping

`relabel_configs` runs on discovered target labels before scraping. It can:

- Modify `__address__` or `__metrics_path__`.
- Create, rename, or delete target labels.
- Keep only matching targets.
- Drop targets with the `drop` action.

Example:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: ai-platform
~~~

This rule keeps only targets in the `ai-platform` namespace. If the application is in another namespace, the target will not appear in the final scrape list.

Another error is rewriting `__address__` to the API port instead of the management port, or setting `__metrics_path__` to `/actuator/metrics`.

### 5.2. `metric_relabel_configs`: Dropping Samples After Scraping

`metric_relabel_configs` applies to each sample after Prometheus reads the endpoint and before ingestion. For example, the following rule drops VectorStore metrics:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "db_vector_client_operation_seconds_.*"
~~~

With such a rule, the endpoint still returns metrics and the target may remain UP, yet those series are dropped from TSDB.

Check the actions:

- `drop`: drops samples matching the regex.
- `keep`: keeps only samples matching the regex.
- `labeldrop`/`labelkeep`: removes or keeps labels, which can change how queries match.
- `labelmap`: maps label names, which can produce unexpected labels.
- `replace`: replaces label values or names depending on configuration.

Prometheus regexes are anchored to the full string in many relabel operations; read the actual configuration and test with `promtool`/fixtures instead of guessing.

### 5.3. `write_relabel_configs`: Dropping Samples During `remote_write`

A metric may exist in Prometheus local TSDB yet be dropped before sending to a remote backend:

~~~yaml
remote_write:
  - url: https://metrics.example.internal/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "db_vector_client_operation_seconds_.*"
~~~

This rule does not make the metric disappear from local Prometheus; it only affects the corresponding `remote_write` stream. If the dashboard queries the remote backend, the metric may be absent even though local Prometheus still has it.

### 5.4. How to Identify the Rule Dropping Metrics

1. Call `/actuator/prometheus` and confirm the series is in the body.
2. Confirm the target is UP and check `scrape_samples_scraped`.
3. Compare with `scrape_samples_post_metric_relabeling`.
4. Read all `relabel_configs` and `metric_relabel_configs` for the job.
5. Query directly on local Prometheus.
6. If local has it but the remote backend does not, check `write_relabel_configs` and the `remote_write` queue.
7. Test rules on staging config or a config copy with test fixtures before editing production.

Do not delete relabel rules in bulk just to make a metric appear; they may be protecting cardinality, stripping sensitive data, or capping cost.

## 6. Scrape Limits and Payload Errors

Prometheus has limits designed to protect resources:

- `scrape_timeout`.
- `sample_limit`.
- `label_limit`.
- `label_name_length_limit`.
- `label_value_length_limit`.
- `body_size_limit` in supported versions.

If an endpoint exports too many series, labels that are too long, or a body exceeding limits, scraping can be rejected or fail depending on configuration/version.

### 6.1. Common Signs

- Target DOWN with a last error mentioning sample limit or label limit.
- Scrape duration close to timeout.
- Series count spikes after adding a new tag.
- Endpoint response is unusually large.
- Cardinality grows after putting request ID, tenant ID, or document ID into metric tags.

### 6.2. Remediation Approach

1. Identify which metric family and labels are generating cardinality.
2. Remove raw queries, trace IDs, user IDs, tenant IDs, and document IDs from metric labels.
3. Normalize version/profile into a controlled set of values.
4. Use intentional histogram buckets rather than creating unbounded dynamic buckets.
5. Keep scrape limits aligned with capacity; do not raise limits before understanding why the payload grew.
6. Check series count after relabeling and TSDB size.

Raising `sample_limit` may let scrapes succeed, but it also increases load and cost. Fixing the source of cardinality is usually more sustainable.

## 7. Distinguishing Scraping from `remote_write`

A Prometheus setup has two separate stages:

1. Scrape the target and ingest samples into local TSDB.
2. Send samples from local TSDB to a remote backend via `remote_write`.

### 7.1. Check Local First

In local Prometheus, query directly:

~~~promql
db_vector_client_operation_seconds_count
~~~

Or by job:

~~~promql
{job="spring-ai-evaluation", __name__=~"db_vector_client_operation_seconds_.*"}
~~~

If local Prometheus has the series, Actuator and the basic scrape path are working. Move on to `remote_write` or the dashboard datasource.

If local does not have it:

- Check the exposition endpoint.
- Check that the target is UP.
- Check metric relabeling.
- Check the scrape interval and when the operation created the meter.

### 7.2. Remote Write Queue

When local has the series but the central backend does not, check:

- `remote_write` URL and network route.
- TLS, CA, auth token, and tenant header.
- HTTP status from the remote endpoint.
- Queue pending, retries, failed samples, and dropped samples if the version exports these metrics.
- Backend rate limits, payload limits, and retention.
- `write_relabel_configs`.

Internal remote storage metrics may have names such as `prometheus_remote_storage_samples_pending` or retry/failure counters; exact names vary by Prometheus version. Discover available metrics on the server itself.

### 7.3. Distinguishing Write Errors from Query Errors

If the `remote_write` queue is retrying or pending counts are rising, dashboards on the destination backend may lag behind local. If the queue is healthy yet the dashboard is empty, check tenant/project, datasource, metric name, and label mapping at the backend.

Do not treat `remote_write` HTTP 2xx as proof that every series is displayed on the dashboard. The backend may receive samples while queries are using the wrong tenant, namespace, metric name, or time range.

## 8. OpenTelemetry Collector: Receiver, Processor, and Exporter

Another architecture is having the Collector scrape Prometheus exposition and then export metrics via OTLP or another protocol. In this case, check three layers:

- Can the receiver scrape the target?
- Does the processor retain the metric?
- Does the exporter send successfully to the backend?

### 8.1. Example Prometheus Receiver Configuration

~~~yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: spring-ai-evaluation
          scrape_interval: 15s
          metrics_path: /actuator/prometheus
          static_configs:
            - targets: ["app-host.internal:8081"]

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:

exporters:
  otlp:
    endpoint: otel-gateway.internal:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

This is an illustrative configuration; endpoints, TLS, certificates, auth, and Collector version must be adapted to your environment. For production, use securely managed trust bundles/credentials.

### 8.2. Checking Pipeline Wiring

Declaring a receiver is not enough; it must be referenced in `service.pipelines.metrics`. Likewise, a processor or exporter not wired into the pipeline does not process data.

Check:

- Does the receiver name match the name in the pipeline?
- Is the pipeline type `metrics` or `traces`?
- Do any processors filter/drop metrics?
- Does the exporter have valid endpoint, TLS, and auth?
- Is the exporter listed in the `metrics` pipeline?
- Do Collector logs report retries, queue full, refused, unauthenticated, or throttled?

### 8.3. Processors Can Drop Metrics

Processors capable of filtering/transforming data include `filter`, `transform`, `attributes`, `resource`, and `metricstransform`. Check drop conditions, renames, or resource attributes that cause backend queries to stop matching.

If the Collector has multiple pipelines, the same receiver may be used across pipelines with different processors/exporters. Check the exact target pipeline that the dashboard reads from.

### 8.4. Separating Collector Internal Telemetry from Application Telemetry

The Collector has its own metrics to observe receivers/exporters, such as datapoints received, sent, refused, or queued. These metrics are not VectorStore metrics. They help show whether the Collector pipeline is running, but must be read alongside logs/errors and backend exporter status.

## 9. Kubernetes and Service Discovery

In Kubernetes, Prometheus Operator or discovery mechanisms may only select a ServiceMonitor/PodMonitor matching a selector.

Check:

- The Pod is Ready and the endpoint port has the right name/number.
- The Service selector matches the Pod labels.
- The Service `targetPort` points to the management port.
- ServiceMonitor `namespaceSelector` and `selector` match the Service.
- The Prometheus resource has a matching `serviceMonitorSelector`.
- PodMonitor selector/namespace are correct if scraping Pods directly.
- Annotations/path/port are correct if using annotation-based discovery.
- NetworkPolicy/service mesh allows Prometheus or Collector access.

### 9.1. Example Service Exposing the Management Port

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: spring-ai-evaluation
  labels:
    app: spring-ai-evaluation
spec:
  selector:
    app: spring-ai-evaluation
  ports:
    - name: management
      port: 8081
      targetPort: management
      protocol: TCP
~~~

This is an example Service; the Pod must actually declare a container port named `management` and the application must listen on that port. The Service port name/selector must match the ServiceMonitor/PodMonitor.

### 9.2. Example ServiceMonitor

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: spring-ai-evaluation
  labels:
    release: prometheus
spec:
  selector:
    matchLabels:
      app: spring-ai-evaluation
  namespaceSelector:
    matchNames:
      - ai-platform
  endpoints:
    - port: management
      path: /actuator/prometheus
      interval: 15s
      scheme: http
~~~

This example depends on Prometheus Operator CRDs and the label selector of the Prometheus resource. If a ServiceMonitor is not selected by Prometheus, it will not create targets even though the YAML was applied successfully. Inspect operator logs, resource labels, and the generated scrape config.

## 10. Dashboards Can Make Metrics Look Missing

When local Prometheus already has the series yet the dashboard displays nothing, check:

1. Is the dashboard using the right datasource/project/tenant?
2. Does the time range cover when the scrape and operation occurred?
3. Is the query filtering the wrong `job`, `instance`, `namespace`, or `environment`?
4. Has the series name been normalized or transformed via a recording rule?
5. Have labels been relabeled/renamed?
6. Is the panel displaying `rate`, while the counter lacks enough samples in the window?
7. Are dashboard variables empty or holding stale values?
8. Is there a timezone offset causing the viewer to select the wrong time window?

Timer count example:

~~~promql
sum by (job) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
~~~

If the actual metric uses different labels or a different name, this query returns empty even though the series exists. Use Explore to run the raw metric name before editing the panel.

### 10.1. Checking Stale Series

Prometheus marks series as stale when a target/series is no longer scraped according to its rules. A metric not appearing at the current time may be due to:

- No operation occurred recently.
- The meter is only created when the code path runs.
- The target moved instances or labels changed.
- Scrapes failed or series were relabeled/dropped.
- The dashboard is querying an instant vector at a timestamp without matching samples.

For counters, use `rate`/`increase` over an appropriate window; for gauges, check values and update semantics. Do not treat every empty panel as a scrape outage.

## 11. Evidence-Based Diagnostic Procedure

Follow these steps in order to locate the first layer where data disappears:

1. **Actuator JSON:** confirm the meter appears in `/actuator/metrics`.
2. **Prometheus exposition:** confirm the series is in `/actuator/prometheus` with HTTP 200.
3. **Right network path:** call the endpoint from the Prometheus/Collector network namespace.
4. **Target discovery:** confirm the target appears in Targets with the right labels.
5. **Scrape health:** inspect `up`, last error, scrape duration, and sample counts.
6. **Local ingestion:** query the series directly on local Prometheus.
7. **Relabeling:** compare `samples_scraped` with `samples_post_metric_relabeling`; read `drop`/`keep` rules.
8. **Remote write:** if local has it but the backend does not, check queue, auth, TLS, write relabel, and backend responses.
9. **Collector:** check receiver, processors, exporter, and logs if Collector is on the path.
10. **Dashboard:** check datasource, query, labels, and time range.
11. **Record the root cause:** state the first hop dropping data along with evidence.
12. **Add tests:** maintain smoke tests for the endpoint, scrape, and query to prevent regressions.

### 11.1. Symptom Matrix

| Symptom | Likely Cause | Evidence to Inspect |
|---|---|---|
| `/actuator/metrics` has it, `/actuator/prometheus` 404 | Missing exporter or endpoint not exposed | Runtime dependencies, HTTP status, effective config |
| Prometheus endpoint returns 401/403 | Security/auth | HTTP response, security rules, credentials scope |
| Prometheus endpoint returns JSON/HTML | Scraping wrong path or proxy route | Content-Type, body, `metrics_path` |
| Endpoint 200 but target DOWN | Network, TLS, timeout, parser, or limits | Target last error, scrape duration, logs |
| Target does not appear | Service discovery/relabel keep/drop | Discovered labels, selectors, relabel config |
| Target UP but metric missing locally | Metric absent, `metric_relabel` drop, or meter has no sample | Endpoint body, scrape sample counts, PromQL |
| `samples_scraped` greater than `post_metric_relabeling` | Metric relabel drop/keep | `metric_relabel_configs` |
| Local Prometheus has it, remote backend does not | `remote_write`, write relabel, or backend | Queue/retry/error, remote endpoint response |
| Collector receives, backend does not | Processor filter or exporter failure | Collector logs/internal metrics/pipeline config |
| Backend has it, Grafana is empty | Datasource, tenant, query, label, or time range | Explore/raw query and datasource settings |
| Only p95 missing, count/sum still present | Histogram buckets not exported or dropped | `_bucket` series and histogram config |
| Metric lost after deploy | Port/path/labels/config/service selector changed | Deployment diff, generated scrape config |

## 12. Testing the Collection Path

A test that only checks MeterRegistry in-process is insufficient. You need at least an endpoint exposition test and a scrape target smoke test in the deployment environment.

### 12.1. `PrometheusMeterRegistry` Integration Test

Example test in a Spring Boot context with a Prometheus registry:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class VectorStorePrometheusExportTest {
    @Autowired
    PrometheusMeterRegistry prometheusRegistry;

    @Autowired
    VectorStoreFixtureService fixtureService;

    @Test
    void vectorStoreQueryIsExported() {
        fixtureService.runSafeQuery();

        String exposition = prometheusRegistry.scrape();

        assertThat(exposition)
                .contains("db_vector_client_operation_seconds_count");
    }
}
~~~

This example assumes the Micrometer version uses the corresponding Prometheus registry package and that the fixture service calls the actual VectorStore adapter. Packages/APIs may differ across Micrometer generations; adjust to actual dependencies. If the meter name is normalized differently, assert against the verified actual output.

This test proves the registry can generate exposition after an operation. It does not prove the Prometheus server has scraped the application.

### 12.2. HTTP Smoke Test

In an integration environment, call:

~~~text
GET /actuator/prometheus
~~~

Assert:

- HTTP status 200.
- Content-Type is the appropriate Prometheus exposition format.
- The body contains the fixture metric after the operation runs.
- No raw queries, prompts, document content, or secrets appear in labels.

If there is a separate management port, the test must target the right management endpoint. Do not test the application port by mistake.

### 12.3. Testing Scrape Configuration

In CI for the Prometheus configuration repository:

~~~bash
promtool check config prometheus.yml
~~~

This command checks configuration syntax/structure supported by the `promtool` version. It does not prove targets are reachable, auth is right, or metrics are ingested. Add integration/smoke tests from a network environment close to Prometheus.

With Kubernetes, discovery tests must verify Service/ServiceMonitor/Prometheus selectors after deploying to a test environment; plain YAML linting does not prove targets are selected.

### 12.4. Testing `remote_write`/Collector

If using `remote_write` or Collector:

- Use a test backend or mock receiver to verify samples arrive at the destination.
- Create a canary metric with non-sensitive names/tags.
- Confirm processors do not drop permitted metrics.
- Confirm `write_relabel` does not remove the canary metric.
- Check exporter retries/errors and ensure queues do not grow continuously.
- Check tenant/resource attributes at the destination backend.

Do not use raw queries or customer identifiers as canary labels; canaries must be non-sensitive synthetic data.

## 13. Security When Exposing Metrics Endpoints

Metrics endpoints can reveal service names, backends, databases, indexes/collections, environments, error states, and system load. Do not make endpoints public just for Prometheus to scrape.

Apply:

- Allow only approved scrapers/collectors to reach the management port.
- Use network policies, firewalls, or private services.
- Protect with authentication/TLS when traffic crosses untrusted networks.
- Do not expose `env`, `configprops`, `heapdump`, or `mappings` broadly unless needed.
- Do not put raw queries, document IDs, tenant IDs, or prompts into metric labels.
- Cap cardinality and series count.
- Audit who can access Actuator and dashboards.
- Use a secret manager or mounted secret files for scrape credentials.

If an endpoint returns 403, do not disable all of Spring Security to solve it. Grant least-privilege permissions to the scraper principal on that specific endpoint.

## 14. Runbook by Inspection Result

### Case A: Actuator JSON Has the Meter, Prometheus Endpoint Does Not

1. Confirm the Prometheus registry implementation is on the runtime classpath.
2. Check whether the `prometheus` endpoint is exposed.
3. Check management port/base path/path mapping.
4. Check security responses and content type.
5. If the endpoint returns 200 but misses the meter, compare registries, meter filters, and output naming.

### Case B: Prometheus Endpoint Has the Metric, Target Is DOWN

1. Open Targets and read the last error.
2. Check port/path/scheme from the Prometheus network.
3. Check DNS, routes, firewalls, NetworkPolicy, and service mesh.
4. Check TLS/auth/redirects.
5. Compare scrape timeout against response duration and server load.

### Case C: Target Is UP, Yet Metric Is Missing in Local Prometheus

1. Query the raw metric name in the endpoint response.
2. Check `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling`.
3. Check `metric_relabel_configs` and sample/label limits.
4. Check the exact job/instance/labels and scrape time.
5. Verify the fixture operation ran before expecting timer series.

### Case D: Local Prometheus Has It, Remote Backend Does Not

1. Check `remote_write` queue, retries, failures, and dropped samples.
2. Check `write_relabel_configs`.
3. Check endpoint URL, tenant header, TLS/auth, and rate limits.
4. Verify the backend receives samples into the right tenant/project.
5. Verify the dashboard queries the right remote datasource.

### Case E: Collector Sits Between Application and Backend

1. Check Prometheus receiver targets and scrape errors.
2. Check that the `metrics` pipeline has the right receiver, processors, and exporter.
3. Check `filter`/`transform`/`metricstransform` processors.
4. Check exporter queue, retries, auth, and TLS.
5. Check Collector internal telemetry and backend ingestion.

## 15. Common Mistakes

1. **Configuring Prometheus to scrape `/actuator/metrics`.** This is a JSON endpoint, not Prometheus exposition.
2. **Scraping the application port by mistake.** Management endpoints may run on a separate port.
3. **Exposing only `metrics` and forgetting `prometheus`.** Actuator metrics JSON does not replace the registry exporter.
4. **Testing `localhost` and concluding Prometheus can reach it.** Network namespaces and NetworkPolicy can differ.
5. **Disabling security completely to fix 401/403.** Least-privilege permissions are needed on the management endpoint.
6. **Overlooking `relabel_configs`.** Targets can be dropped before scraping.
7. **Overlooking `metric_relabel_configs`.** The target is UP, yet samples can still be dropped.
8. **Overlooking `write_relabel_configs`.** Local has metrics, yet the remote backend never receives them.
9. **Increasing `sample_limit` immediately when scrapes fail.** This can mask cardinality issues.
10. **Assuming target UP means every metric is present.** UP only means scraping succeeded, not that a specific metric exists.
11. **Treating `scrape_samples_scraped` as the final stored series count.** Metric relabeling can reduce sample counts.
12. **Treating `remote_write` 2xx as proof the dashboard definitely has data.** Backend tenant/query/time range can still be wrong.
13. **Declaring a receiver and forgetting to wire it into the Collector pipeline.** Unreferenced components do not run.
14. **Reading Collector metrics as application metrics.** The two metric groups have different scopes.
15. **Failing to test after changing ports, paths, or service labels.** Scrape targets can disappear after deployment.

## 16. Self-Practice Exercise

**Scenario:** A Spring AI application has VectorStore meters in `/actuator/metrics`. The Prometheus target shows UP, yet the dashboard does not show `db.vector.client.operation`.

Tasks:

1. Call `/actuator/metrics` and record the actual meter name.
2. Call `/actuator/prometheus`, and confirm HTTP status, content type, and series.
3. Check management port, base path, path mapping, and security.
4. From the Prometheus network, call the endpoint using the same scheme/port/path.
5. Open Targets, and verify labels, last scrape, and scrape errors.
6. Query `up`, `scrape_samples_scraped`, and `scrape_samples_post_metric_relabeling`.
7. Read `relabel_configs` and `metric_relabel_configs`; identify drop rules if present.
8. Query raw metrics in local Prometheus.
9. If local has them but the backend does not, check `write_relabel_configs` and the `remote_write` queue.
10. If using Collector, inspect receiver, processor, exporter, and pipeline metrics.
11. Check the dashboard's datasource, labels, query, and time range.
12. Add an HTTP smoke test and `promtool check config` to CI.

**Self-Check Questions:**

- How do `/actuator/metrics` and `/actuator/prometheus` differ?
- Why can a target be UP while a specific metric still does not exist?
- At what stage does `relabel_configs` apply differently from `metric_relabel_configs`?
- Does `write_relabel_configs` affect local TSDB or `remote_write`?
- When `samples_scraped` is greater than `samples_post_metric_relabeling`, what should you inspect?
- Why does a separate management port make it easy to scrape the wrong target?
- When local Prometheus has series but the central backend does not, which hops must you inspect?
- Does a Collector receiver run if it is not declared in a pipeline?
- Why is a successful endpoint scrape from a laptop insufficient proof that Prometheus can reach it?
- When a scrape times out, should you raise the timeout immediately? What should you measure first?

## 17. Deployment Checklist

- [ ] Meters appear in Actuator and actual meter names are verified.
- [ ] Prometheus registry implementation is present at runtime when Prometheus exposition is needed.
- [ ] Prometheus scrapes `/actuator/prometheus`, not `/actuator/metrics`.
- [ ] Management port, base path, context path, scheme, and path mapping match.
- [ ] Endpoints are exposed and protected with least-privilege permissions.
- [ ] Endpoints have been tested from the scraper's network namespace.
- [ ] Prometheus targets are discovered and in UP state.
- [ ] Scrape errors, duration, and sample counts are monitored.
- [ ] `relabel_configs` does not accidentally drop targets or rewrite address/path incorrectly.
- [ ] `metric_relabel_configs` does not drop required metrics.
- [ ] Sample/label/body limits fit actual cardinality and payload size.
- [ ] Local Prometheus queries return the series before investigating remote backends.
- [ ] `write_relabel_configs`, `remote_write` queue, auth, TLS, and backend responses are verified.
- [ ] If using Collector, receiver/processors/exporters are wired into the `metrics` pipeline.
- [ ] Dashboards use the right datasource, metric name, labels, and time range.
- [ ] HTTP smoke tests exist for the exposition endpoint.
- [ ] `promtool check config` and discovery tests run after configuration changes.
- [ ] Queries, documents, tenant IDs, or secrets are not placed into metric labels.

## Summary

When a meter already exists in Actuator yet does not reach the collection system, break the path into hops: **MeterRegistry → Prometheus exposition → target discovery → scrape → local ingestion → remote_write/Collector → backend → dashboard**. `/actuator/metrics` is a JSON endpoint for diagnosing in-process meters; Prometheus requires a proper exposition endpoint such as `/actuator/prometheus`. Wrong ports, paths, security, networking, or service discovery can prevent targets from being scraped. Conversely, an UP target can still fail to store metrics due to metric relabeling or sample limits.

If local Prometheus already has series while the central backend does not, shift investigation to `remote_write`, write relabeling, Collector processors/exporters, and tenant/backend configuration. If the backend has data yet the dashboard is empty, inspect datasource, label selectors, metric names, and time range. Use evidence at each hop, canary metrics, and integration smoke tests to locate where data is dropped rather than blindly changing registries or weakening security.

## References

- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): management endpoints, exposure, and paths.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registries and the metrics endpoint.
- [Micrometer — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): PrometheusMeterRegistry and exposition.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, relabeling, and `remote_write`.
- [Prometheus — Targets](https://prometheus.io/docs/concepts/jobs_instances/): jobs, instances, and scrape targets.
- [Prometheus — Jobs and Instances](https://prometheus.io/docs/concepts/jobs_instances/): scrape target model.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): target, metric, and write relabeling.
- [Prometheus — Remote Write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write): configuring sample delivery to remote storage.
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, and pipelines.
- [Prometheus Operator — API](https://prometheus-operator.dev/docs/api-reference/api/): Prometheus, ServiceMonitor, and PodMonitor.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): configuration validation and diagnostic tools.
