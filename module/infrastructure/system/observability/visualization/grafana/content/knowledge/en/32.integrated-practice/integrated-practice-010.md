# Designing a Spring Boot Application Dashboard with Missing Data and Simulated Errors

A development team just deployed a Spring Boot order-processing application. Grafana dashboards show traffic, yet when a dependency slows down or an endpoint returns HTTP 503, on-call cannot tell where failures began. Sometimes charts vanish entirely; other times zero values get mistaken for a healthy application. To design a trustworthy dashboard, we need to intentionally generate **normal traffic**, **controlled errors**, **high latency**, and **data gaps**, observing how Prometheus and Grafana represent each condition.

This lab belongs to the **Integrated Practice** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module focuses on designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. This lesson guides you through building a dashboard for a **Spring Boot application with missing data and simulated errors**, from instrumentation to dashboards and testing.

After this lesson, learners can:

- Enable Spring Boot Actuator and the Micrometer Prometheus registry to export metrics.
- Configure Prometheus to scrape the Spring Boot endpoint.
- Verify metric names, labels, counters, and histograms in Explore.
- Generate successful traffic, HTTP 5xx, and slow requests in a lab environment.
- Distinguish real `0`, No data, scrape target down, and metrics never emitted yet.
- Write PromQL for request rate, error ratio, p95 latency, and scrape health.
- Design dashboard variables, panels, thresholds, annotations, and data links.
- Simulate a data gap without distorting metrics.
- Verify dashboard behavior as the application recovers.
- Document evidence, limitations, and post-lab cleanup plans.

**Safety scope:** all failures and data gaps in this lesson must be created strictly on an authorized local/lab application. Never stop services, alter scrape configs, inject load, or trigger errors on production. Versions of Spring Boot, Micrometer, Prometheus, and Grafana vary; always inspect real metric schemas before copying queries.

## 1. Scenario, Architecture, and Completion Criteria

### 1.1. Lab Scenario

The sample app is named `orders-api`, running Spring Boot and exposing three endpoints:

| Endpoint | Expected Behavior | Observed Signal |
| --- | --- | --- |
| `GET /lab/ok` | Fast HTTP 200 | Request counter rises, low latency |
| `GET /lab/fail` | Intentional HTTP 503 | Counter rises, 5xx status label appears |
| `GET /lab/slow` | Sleeps ~1–2s then returns HTTP 200 | Latency histogram shifts upward |

A Prometheus instance scrapes `/actuator/prometheus`. Grafana connects to Prometheus and renders the dashboard. If Loki and Tempo exist in the lab, learners may extend to logs/traces; they are optional for verifying metrics and missing data.

### 1.2. Logical Architecture

```mermaid
flowchart LR
    U["Learner / test traffic"] --> A["Spring Boot orders-api"]
    A --> M["Actuator + Micrometer"]
    M --> P["/actuator/prometheus"]
    P --> PR["Prometheus scrape + TSDB"]
    PR --> G["Grafana panels / Explore"]
    G --> D["Dashboard: traffic, errors, latency, scrape health"]
    G -. "optional drilldown" .-> L["Loki logs"]
    G -. "optional drilldown" .-> T["Tempo traces"]
```

Prometheus actively scrapes the application; Grafana queries Prometheus when rendering panels. Grafana never generates metrics itself, and `/actuator/prometheus` returning HTTP 200 does not prove business metrics have been emitted.

### 1.3. States That Must Be Distinguished

| State | Target `up` | HTTP Request Metric | Meaning |
| --- | ---: | --- | --- |
| App scraped, successful traffic | 1 | Samples exist | Data available to compute RED |
| Requests returning 503 | 1 | Samples exist with 5xx status | App still scraped; requests failing |
| No requests yet since fresh startup | 1 | HTTP series may not exist yet | Cannot conclude errors equal 0 |
| App stopped or scrape endpoint errors | 0 if target still discovered | Series may go stale/stop | Scrape target down |
| Target removed from discovery/config | `up` series may vanish | Series may vanish | Differs from `up=0` |
| Traffic exists without histogram instrumentation | 1 | Counter exists, buckets missing | Latency signal missing |

`up=1` only means the scrape succeeded at evaluation time; it does not prove the app has zero business errors. Conversely, HTTP 503 responses from a simulated endpoint can still accompany `up=1`.

### 1.4. Completion Criteria

- Prometheus discovers the `orders-api` target.
- The metrics endpoint scrapes cleanly.
- Dashboard shows request rate, 5xx ratio, p95 latency, and scrape health.
- Traffic to `/lab/ok`, `/lab/fail`, and `/lab/slow` visibly moves corresponding signals.
- A missing-data scenario accurately shows No data/Unknown or target down semantics.
- Upon recovery, the dashboard resumes displaying data without relying on `null → 0` defaults.
- Learner can explain each panel and prove numbers in Explore.

### 1.5. Variant When Loki/Tempo Are Unavailable

Complete the Prometheus metrics dashboard first. If Loki/Tempo are unconfigured, mark logs/traces sections `NOT_VERIFIED`; never fabricate data sources, tenants, trace IDs, or permissions. The lesson still passes its core objectives once metrics, simulated errors, and missing data are fully verified.

## 2. Preparing Spring Boot and Micrometer

### 2.1. Adding Dependencies

In a Maven-based Spring Boot application, typical dependencies are:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

The Spring Boot BOM/parent manages compatible versions. Avoid pinning a separate Micrometer version when Spring Boot already manages dependencies; version mismatches can break the registry.

With Gradle, equivalent dependencies are:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Use your app's actual build tool; the two snippets are alternatives, not meant to be added together.

### 2.2. Configuring the Actuator Endpoint

Example `application.yml` for the lab:

```yaml
server:
  port: 8080

spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Explanation:

- `prometheus` is exposed so Prometheus can scrape metrics over HTTP.
- Common tag `application=orders-api` differentiates applications when multiple targets are scraped.
- Histogram buckets for `http.server.requests` are enabled to compute latency quantiles.
- `show-details: never` keeps health responses minimal in the lab; real deployments require proper authentication/authorization policies.

Property names and endpoint security policies vary across Spring Boot versions. Check version-matched docs. **Never expose all Actuator endpoints to the Internet or shared networks**; `/env`, `/configprops`, `/heapdump`, and sensitive endpoints must stay protected or unexposed.

### 2.3. Verifying the Metrics Endpoint

Start the lab application and visit:

```text
http://localhost:8080/actuator/health
http://localhost:8080/actuator/prometheus
```

Expected:

- Health endpoint returns a healthy status.
- Prometheus endpoint returns text exposition format containing metric families.
- After receiving requests, HTTP server request metrics appear.

If `/actuator/prometheus` returns 404, check registry dependencies, endpoint exposure, app port, and security configuration. If it returns 401/403, check scrape credentials and security policies; never disable production authentication just to run a lab.

### 2.4. Common HTTP Metrics

With Spring Boot / Micrometer Prometheus registry, `http.server.requests` typically exports as:

| Prometheus Metric | Meaning |
| --- | --- |
| `http_server_requests_seconds_count` | Total observations/requests recorded by timer |
| `http_server_requests_seconds_sum` | Total observed duration in seconds |
| `http_server_requests_seconds_bucket` | Histogram buckets if histograms are enabled |

Common labels often include `application`, `method`, `status`, `outcome`, `uri`, `exception`. Actual schemas vary across Spring Boot/Micrometer versions, filters, custom conventions, and instrumentation. Open `/actuator/prometheus` to inspect **real metric names and labels** before writing PromQL.

### 2.5. Adding Custom Business Metrics When Needed

HTTP metrics capture web-layer requests. To measure business events, register a `Counter` or `Timer` with bounded-cardinality tags. Example:

```java
Counter.builder("orders.simulated.failures")
    .description("Number of simulated lab failures")
    .tag("kind", "dependency")
    .register(meterRegistry)
    .increment();
```

This illustrates Micrometer's API; inject `MeterRegistry` into the target bean. Never pass `requestId`, `userId`, `orderId`, raw URLs, or exception messages as metric tags due to unbounded cardinality. Never dynamically register a new meter per request.

## 3. Creating Endpoints Simulating Success, Errors, and Latency

### 3.1. Lab-Only Controller

Minimal example controller:

```java
@RestController
@RequestMapping("/lab")
public class LabController {

    @GetMapping("/ok")
    public Map<String, String> ok() {
        return Map.of("result", "ok");
    }

    @GetMapping("/fail")
    public ResponseEntity<Map<String, String>> fail() {
        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(Map.of("result", "simulated failure"));
    }

    @GetMapping("/slow")
    public Map<String, String> slow() throws InterruptedException {
        Thread.sleep(1200);
        return Map.of("result", "slow response");
    }
}
```

This is a sample controller for a lab app; include appropriate Spring Web imports. In production applications, never expose public endpoints that intentionally return 503 or sleep on request threads. Keep such controllers guarded under a dev/lab profile, excluded from production artifacts unless explicitly justified.

### 3.2. Why Three Endpoints Produce Three Distinct Signals

- `/lab/ok` produces normal requests, giving counters and histograms a baseline.
- `/lab/fail` returns status 503; requests still reach the app and increment HTTP server metrics. This is not a scrape failure.
- `/lab/slow` delays requests; timer duration grows, pushing histogram observations into higher buckets.

Errors here are simulated at the HTTP layer; measuring real downstream failures requires instrumenting dependency calls separately. Never assume all 503s come from database/network issues.

### 3.3. Generating Controlled Traffic

PowerShell:

```powershell
1..20 | ForEach-Object {
  Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/ok |
    Out-Null
}

1..5 | ForEach-Object {
  try {
    Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/fail |
      Out-Null
  } catch {
    # HTTP 503 is an intentional simulated outcome in the lab.
  }
}

1..3 | ForEach-Object {
  Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/slow |
    Out-Null
}
```

These commands target localhost only. Keep request counts small for verification; never run high-volume load loops. If using another shell, adapt syntax while preserving the small request caps.

### 3.4. Error Data May Not Appear Immediately

Prometheus scrapes periodically. After calling endpoints, wait at least a couple of scrape intervals before concluding a query has no data. With a 15-second scrape interval, waiting ~30–45 seconds is a reasonable initial pause; actual lag depends on configuration and load.

### 3.5. Confirm the HTTP Status Label

Check `/actuator/prometheus` or Explore for status labels. Spring Boot/Micrometer usually emits `status="200"` and `status="503"` on HTTP server requests, so never assume `status_code`. If a 5xx query stays empty after calling `/lab/fail`, inspect raw series and match your actual schema.

## 4. Configuring Prometheus to Scrape the Application

### 4.1. Scrape Job Configuration

If Prometheus shares a Docker Compose network with the app, example `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: orders-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-api:8080
```

Hostname `orders-api` must resolve from inside the Prometheus container. If Prometheus runs directly on the host machine, target may be `localhost:8080`; inside a container, `localhost` points to the Prometheus container itself. Use the hostname, service name, or host gateway fitting your environment.

### 4.2. Checking Target Status

Open Prometheus UI → **Status → Targets** (path varies by version) and locate job `orders-api`.

Expected:

- State `UP`.
- Scrape URL is `/actuator/prometheus`.
- Last scrape and scrape duration are populated.
- No connection or HTTP response errors.

In Prometheus queries:

```promql
up{job="orders-api"}
```

`1` means the latest scrape succeeded; `0` means the target is still monitored yet scraping failed. Missing series means the target is not discovered/configured or `job` differs. Never collapse missing series into `up=0`.

### 4.3. If Using Docker Compose

A minimal lab layout might look like:

```yaml
services:
  orders-api:
    build: .
    ports:
      - "8080:8080"

  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"

  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
```

This is a lab skeleton; add image version pinning, persistent volumes, health checks, and environment-appropriate credentials. Never expose unprotected default configs on public networks. Services on the same Compose network reach each other by service name.

### 4.4. Validate Config and Reload

After editing `prometheus.yml`, validate syntax using the tool matching your Prometheus image/version, then reload/restart per lab workflow. Re-verify Targets and `up`; never assume scraping works just because the Prometheus container runs.

### 4.5. Keep Application Errors Separate from Scrape Health

`/lab/fail` returns HTTP 503 while `/actuator/prometheus` still returns 200. Therefore:

- `up=1`: Prometheus scrapes the metrics endpoint cleanly.
- `http_server_requests_seconds_count{status="503"}` rises: the app served failing requests.

These are distinct signals. Dedicate separate panels for **Scrape health** and **Application errors**.

## 5. Connecting Grafana and Verifying in Explore

### 5.1. Add Prometheus Datasource

In lab Grafana:

1. Open **Connections / Data sources** (menu varies by version).
2. Add a Prometheus data source.
3. URL must be reachable from Grafana; in Compose, typically `http://prometheus:9090`.
4. Save and click **Save & test**.
5. Record the data source UID for stable dashboard/provisioning references.

Avoid `localhost:9090` if Grafana runs in its own container; `localhost` points to Grafana itself. Restrict data source permissions appropriately for dashboard viewers.

### 5.2. Probe Raw Metrics

Open **Explore**, choose the Prometheus data source, and try:

```promql
up{job="orders-api"}
```

Then:

```promql
http_server_requests_seconds_count
```

```promql
http_server_requests_seconds_bucket
```

Metrics may remain absent until the app handles requests or histograms are enabled. If names differ, inspect `/actuator/prometheus` or use the metrics browser; never mask schema errors in the dashboard.

### 5.3. Confirm Labels

Count request series by `application`/`status`:

```promql
count by (application, status) (
  http_server_requests_seconds_count
)
```

If `application` is missing, common tags may not be configured or meter naming differs. If the status label differs, adapt to your schema. This counts series, not requests.

### 5.4. Verify Simulated Traffic

Call `/lab/ok`, wait for scrape, and run:

```promql
sum by (application) (
  rate(http_server_requests_seconds_count{
    application="orders-api"
  }[5m])
)
```

Result is average requests/second over 5 minutes, not cumulative request count. With very few requests, values will be tiny; that is normal.

### 5.5. Verify Failing Requests

After calling `/lab/fail`:

```promql
sum by (application, status) (
  increase(http_server_requests_seconds_count{
    application="orders-api",
    status=~"5.."
  }[5m])
)
```

This estimates 5xx requests over 5 minutes. With low request counts, `increase()` yields fractional values due to extrapolation. Use it for trends rather than treating every output as an exact integer counter.

### 5.6. Verify Latency Histogram

After calling `/lab/slow`, run:

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{
    application="orders-api"
  }[5m])
)
```

If bucket series are absent, check histogram properties, registry, endpoint scrape, and metric name. Never substitute `http_server_requests_seconds_sum / ..._count` and call it p95; that division is **mean duration**, not a percentile.

### 5.7. Record Verification Queries

Log queries and outputs in your lab sheet: target `up`, request rate, 5xx count/rate, histogram buckets, and p95. This baseline separates query bugs from panel/transformation bugs.

## 6. Writing PromQL for the Spring Boot Dashboard

### 6.1. Request Rate

Using the example metric schema, request rate:

```promql
sum by (application) (
  rate(
    http_server_requests_seconds_count{
      application="orders-api"
    }[5m]
  )
)
```

Unit is **requests/s**. `rate()` must run per counter series before summing to handle counter resets. Only add `uri` grouping for drill-down; keep overview tables aggregated by application to avoid row explosion.

### 6.2. 5xx Error Rate

```promql
sum by (application) (
  rate(
    http_server_requests_seconds_count{
      application="orders-api",
      status=~"5.."
    }[5m]
  )
)
```

Label `status` is common in Spring Boot/Micrometer. If your real metric uses another key, adjust the matcher. This counts HTTP 5xx responses only; exceptions handled as HTTP 200 or non-HTTP business failures are excluded.

### 6.3. Error Ratio

```promql
(
  sum by (application) (
    rate(
      http_server_requests_seconds_count{
        application="orders-api",
        status=~"5.."
      }[5m]
    )
  )
  /
  sum by (application) (
    rate(
      http_server_requests_seconds_count{
        application="orders-api"
      }[5m]
    )
  )
)
```

Returns a `0–1` fraction when the denominator is positive. Choose Percent (0–1) in Grafana so `0.02` renders `2%`. When traffic is `0`, ratio is undefined; keep No data/N/A or a dedicated state rather than forcing `0%`.

### 6.4. p95 Latency

With classic histograms:

```promql
histogram_quantile(
  0.95,
  sum by (application, le) (
    rate(
      http_server_requests_seconds_bucket{
        application="orders-api"
      }[5m]
    )
  )
)
```

Preserve `le` until `histogram_quantile`. Output is in seconds when the timer emits seconds. If histograms aren't enabled, the query returns no data; never map to `0ms`.

### 6.5. Mean Latency for Comparison, Never Instead of p95

Check mean duration via:

```promql
sum by (application) (
  rate(http_server_requests_seconds_sum{
    application="orders-api"
  }[5m])
)
/
sum by (application) (
  rate(http_server_requests_seconds_count{
    application="orders-api"
  }[5m])
)
```

Mean can look low while a subset of requests lags badly. Plot mean and p95 in separate panels/columns if both add value.

### 6.6. Scrape Health and Missing Targets

```promql
up{job="orders-api"}
```

Returns `1` or `0` while Prometheus monitors the target. To detect an absent `up` series:

```promql
absent(up{job="orders-api"})
```

`absent()` emits a 1-element vector when the selector matches zero series. This flags that the target is absent from query results (removed from discovery/config or wrong `job` label)—distinct from `up=0` on scrape failure.

### 6.7. Checking HTTP Metrics Never Emitted Yet

```promql
absent_over_time(
  http_server_requests_seconds_count{
    application="orders-api"
  }[10m]
)
```

This only indicates zero samples existed in 10 minutes—which happens when zero requests arrived, metric schemas mismatch, scraping failed, or instrumentation is missing. **Never use this query alone to declare a service down**; cross-check `up`, target status, and traffic expectations.

### 6.8. Never Use `or vector(0)` to Mask All Missing Data

Avoid unconditional fallbacks like:

```promql
sum(rate(http_server_requests_seconds_count[5m])) or vector(0)
```

When metrics vanish due to broken scrapes or lost instrumentation, this renders `0` and makes dashboards look healthy. Apply zero-fill only when anchored on a known active service/target backbone proving missing series mean "zero events", and always maintain a separate scrape health/freshness panel.

## 7. Creating the Dashboard and Organizing Panels

### 7.1. Layout Ordered by Investigation Sequence

Arrange panels in the order on-call asks questions:

1. **Target / scrape health:** is Prometheus scraping metrics?
2. **Traffic:** is the app receiving requests?
3. **Errors:** is 5xx rate/ratio climbing?
4. **Latency:** is p95 breaching thresholds?
5. **Request status breakdown:** which status codes are rising?
6. **Logs/traces drill-down (if available):** inspect individual events.

A lab dashboard might look like:

| Position | Panel | Visualization | Query |
| --- | --- | --- | --- |
| Row 1 | Target health | Stat | `up` by job `orders-api` |
| Row 1 | Requests/s | Time series | Request rate |
| Row 1 | 5xx ratio | Stat / Time series | Error ratio |
| Row 1 | p95 latency | Time series | Histogram quantile |
| Row 2 | Requests by status | Time series / Bar chart | `rate` grouped by `status` |
| Row 2 | HTTP requests table | Table | `application`/`uri`/`status` |
| Row 3 | Logs / trace links | Logs / Text / links | Optional Loki/Tempo |

### 7.2. Create the New Dashboard

1. Open lab Grafana, select right organization and authorized folder.
2. Create a new dashboard titled **Spring Boot - Orders API**.
3. Set default time range to **Last 1 hour**.
4. Set refresh matching scrape interval, e.g., 15s or 30s in the lab; never refresh every second when scrapes happen every 15s.
5. Add panel **Prometheus target health** using the Prometheus data source.
6. Add request rate, error ratio, and p95 panels.
7. Verify every panel shares the same time range.

Menu labels may be **Add visualization**, **New panel**, or similar depending on Grafana version.

### 7.3. Target Health Panel

Query:

```promql
up{job="orders-api"}
```

Suggested settings:

- Visualization: Stat.
- Unit: none.
- Value mappings: `1 → UP`, `0 → SCRAPE DOWN`.
- No value / no series: display `NO TARGET DATA` or `No data`, never map to `UP`.
- Description: "1 = scrape succeeded; 0 = target discovered but scrape failed; no series = target missing or wrong selector."

With multiple replicas, `up` returns multiple series; pick explicit aggregation like `min`/`avg` or show per instance rather than letting Stat reduce ambiguously. For service-level health, `min by(job)(up{job="orders-api"})` drops to `0` if any target fails, though verify multi-target job labels first.

### 7.4. Requests/s Panel

Use request rate query from Section 6.1. Time series visualization:

- Unit: requests/s (custom or built-in equivalent).
- Legend: `application`.
- Title: **HTTP request rate (5m)**.
- Description notes this is a 5-minute rate, not total requests.

After calling `/lab/ok`, the rate climbs and then decays across the rolling window rather than holding a flat plateau equal to request count.

### 7.5. 5xx Ratio Panel

Use error ratio query from Section 6.3:

- Visualization: Stat for snapshot or Time series for trend.
- Unit: Percent (0–1).
- Decimals: 2.
- Example lab thresholds: `0.01` = Warning, `0.05` = Critical; adjust per exercise policy.
- No data: Unknown/No data, never forced to `0%`.

After calling `/lab/fail`, 5xx ratio climbs. With zero traffic in the window, ratio is undefined; display N/A.

### 7.6. p95 Latency Panel

Use histogram quantile query from Section 6.4:

- Visualization: Time series or Stat.
- Unit: seconds (s) if metric records seconds.
- Legend: `application`.
- Example lab thresholds: `0.5s` Warning, `1s` Critical; not universal SLOs.
- Description notes classic histogram, 5-minute window, and bucket source.

After calling `/lab/slow`, p95 rises once sufficient histogram observations accumulate. A handful of slow calls may not push p95 above 1.2s; p95 is a distribution quantile, not max latency.

### 7.7. Status Breakdown Panel

```promql
sum by (status) (
  rate(
    http_server_requests_seconds_count{
      application="orders-api"
    }[5m]
  )
)
```

Visualization: Time series or Bar chart. Legend by `status` when present. This highlights HTTP 503 after calling `/lab/fail`. To compare 2xx/4xx/5xx, `outcome` can work if instrumented, after verifying its semantics.

### 7.8. Traffic by URI Panel

```promql
sum by (uri, method) (
  rate(
    http_server_requests_seconds_count{
      application="orders-api"
    }[5m]
  )
)
```

Use in the lab only with bounded route templates. If `uri` captures dynamic raw paths, tables/legends explode cardinality; never group by request IDs or URLs containing order IDs. Aggregate overview panels by `application` and split by URI only in drill-downs.

### 7.9. Data Status Panel

Optionally add a Stat for:

```promql
absent_over_time(
  http_server_requests_seconds_count{
    application="orders-api"
  }[10m]
)
```

However, title it **HTTP request metric absent (10m)** and document that absence may reflect zero requests, missing instrumentation, scrape failure, or schema mismatch. Never label `absent` results as "0 requests" without proof.

### 7.10. Save Dashboard and Record UID

Save dashboard to the authorized lab folder. Record its UID and data source UID. If dashboards are provisioned/as-code and UI Save is disabled, follow your org's source workflow; never edit production container files directly to finish an exercise.

## 8. Variables and Query Scope

### 8.1. The `application` Variable

Create variable `application`:

- Type: Query (Prometheus) or Custom in a minimal lab.
- Label: Application.
- Name: `application`.
- Suggested query once metric exists: `label_values(http_server_requests_seconds_count, application)`.
- Multi-value/All: disabled in the basic lab to avoid unintended query expansion.
- Default: `orders-api`.

Variable query syntax varies by Grafana data source/plugin version. If your editor does not take `label_values()` directly, use the equivalent Query type or a Custom variable for the lab.

### 8.2. Use Variables Across All Panels

Request rate example:

```promql
sum by (application) (
  rate(
    http_server_requests_seconds_count{
      application=~"${application:regex}"
    }[$__rate_interval]
  )
)
```

Apply the same variable to error ratio, histogram, and status breakdown. For single-select variables, equality matching also works; for multi-value, `:regex` ensures valid matcher formatting.

### 8.3. Do Not Default to All When Scope Is Large

With many apps, All queries every target and slows dashboards. Set explicit defaults or split dashboards per team/service. Variables filter queries only; the backend must enforce access controls. Never treat `application` as a security boundary.

### 8.4. Verify Interpolation

Open Query Inspector to see queries after Grafana substitutes variables and macros. Confirm:

- `application` is non-empty.
- Multi-value produces a valid matcher.
- `$__rate_interval` resolves to a valid range.
- Data source is right.
- Time range matches your test scenario.

If queries work without variables yet return blank with variables, check actual label values and case sensitivity.

## 9. Controlled Application Failure Simulation

### 9.1. Normal Baseline

1. Confirm target `up=1`.
2. Call `/lab/ok` a small number of times.
3. Wait for Prometheus scrape.
4. Observe `Requests/s` increase.
5. Observe `5xx ratio` at 0 or very low if status series exist.
6. Observe baseline `p95 latency`.

Do not expect error ratio to equal exact 0 if health probes or wider request populations share the metric.

### 9.2. Simulating HTTP 503 Errors

Call `/lab/fail` several times using the PowerShell loop in Section 3.3. Wait for scrape, then verify:

- Status breakdown shows `503`.
- 5xx rate rises.
- Error ratio shifts over the 5-minute window.
- `up` stays `1` because `/actuator/prometheus` still scrapes cleanly.

This is an **application-level failure**, not a Prometheus scrape failure.

### 9.3. Simulating Latency

Call `/lab/slow` several times and observe:

- HTTP request duration histogram buckets.
- p95 latency once enough observations exist.
- `Requests/s` changes minimally.
- `up` stays `1`.

Never equate p95 with max latency; a handful of slow requests may not move p95 past thresholds.

### 9.4. Simulating Exceptions

To simulate exception-driven errors, add a controlled lab endpoint returning 500 via an exception handler. Document which HTTP status the exception maps to and how Micrometer labels `exception`/`status`. Never spawn infinite exception loops, log storms, or unbounded failures.

### 9.5. Simulating Dependency Failures

No real dependency needs shutting down. A lab endpoint returning 503 with `"simulated dependency failure"` generates clear signals. To illustrate dependency metrics, register a dedicated Timer/Counter with bounded static tags like `dependency=inventory` and `result=error`—never raw URLs or exception messages.

## 10. Simulating Missing Data and Distinguishing Causes

### 10.1. Four Distinct Forms of "No Data"

There is no single uniform No data state:

1. **Query mismatch:** wrong metric name, label, variable, or time range while Prometheus is healthy.
2. **Metric never created yet:** meters only appear after the first event, e.g., timer before first request.
3. **Target down:** Prometheus still discovers the target, yet scraping fails (`up = 0`).
4. **Target absent:** target dropped from discovery/config or series went stale (`up` returns no series).

Dashboards must help on-call distinguish which one occurred. One blank RED panel cannot tell you the app is down.

### 10.2. Scenario A — Zero Requests in Window

After baseline traffic, send zero requests for at least 5 minutes. Counter series typically persist at their cumulative value while 5-minute rates drop toward `0` without new increments. This is **zero traffic in window**, not a missing metric.

Expected outcome:

- `up` stays `1`.
- Request counter series still exist.
- Request rate drops to `0`.
- Error ratio becomes undefined when denominator hits `0`.
- p95 lacks observations in the window.

Never map null p95 to `0` seconds. Label `NO TRAFFIC` or `N/A`.

### 10.3. Scenario B — Application Unscrapeable

Strictly on local lab:

1. Record app and Prometheus target states.
2. Stop **only the lab `orders-api` process** however you launched it.
3. Wait for Prometheus to attempt scraping again.
4. Open Targets and confirm scrape errors.
5. Query `up` for job `orders-api`.

Expected: `up=0` while target stays in scrape config. Request metrics turn stale and stop returning instant values. This is a **scrape failure**, not HTTP 503 returned by the app.

Never stop shared Prometheus, Grafana, or shared apps; never do this on staging/production.

### 10.4. Scenario C — Target Removed from Scrape Config

This isolates **target absent**, strictly in lab:

1. Back up the lab scrape config file.
2. Temporarily remove `orders-api:8080` from the job's targets list.
3. Validate syntax and reload/restart Prometheus as supported in lab.
4. Wait past Prometheus's stale lookback interval.
5. Query `up` and `absent(up)` for job `orders-api`.
6. Restore the original config, reload, and verify target returns.

Expected: `up` returns zero series once stale lookback passes; `absent()` returns a vector flagging no matching series. During transition, old samples linger per staleness/lookback rules. Never judge immediately after reload.

### 10.5. Scenario D — Query Wrong Label or Variable

Keep app and Prometheus running, while selecting a nonexistent `application` variable or invalid label matcher:

```promql
http_server_requests_seconds_count{
  application="unknown-app"
}
```

Query returns empty while `up=1`. This is a **query mismatch**, not a service outage. Restore the right variable and verify labels in Explore.

### 10.6. Scenario E — Histogram Metric Not Instrumented

In an isolated lab copy, disable histogram configuration on the HTTP timer, restart the app, and send traffic. Request counters still increment while bucket series vanish, leaving p95 as No data.

Never disable histograms on shared applications. Record before/after config and restore afterward. Without an isolated app instance, simulate using a wrong metric name and document clearly that it tests **query mismatch** rather than an instrumentation gap.

### 10.7. Expected Outcomes Matrix

| Scenario | `up` | Request Rate | 5xx Ratio | p95 | Status to Display |
| --- | --- | --- | --- | --- | --- |
| Traffic OK | 1 | >0 | 0 or low | Value present | UP / NORMAL |
| HTTP 503 | 1 | >0 | Rising | Value if samples exist | APPLICATION ERROR |
| Slow requests | 1 | >0 | Unchanged | Rises once sufficient samples | LATENCY HIGH |
| Zero traffic | 1 | 0 | N/A | N/A / no observations | NO TRAFFIC |
| Scrape failure | 0 | Stale/No data | No data | No data | SCRAPE DOWN |
| Target absent | No series | No data | No data | No data | TARGET ABSENT / UNKNOWN |
| Wrong variable/selector | 1 | Empty | Empty | Empty | QUERY SCOPE / NO MATCH |
| Missing histogram | 1 | >0 | Possibly present | No data | LATENCY METRIC MISSING |

Values represent conceptual behavior; staleness, lookback, and data source settings affect exact transition timing.

### 10.8. Do Not Paint Every State Green

Never apply `null → 0 → OK` value mappings across all panels. Design clearly:

- **0:** real measured zero.
- **No data:** query returned nothing.
- **Unknown:** insufficient evidence to classify.
- **Down:** scrape failure or defined health check confirms down.
- **Error:** app returned business/HTTP errors.

Use zero-fill only when backed by a valid service/target backbone and proven that absent series mean "zero events occurred"—never when targets or data sources vanish.

## 11. Recovery After Failure and Recording Events

### 11.1. Restoring the Application

After stopping the app or removing targets:

1. Restart lab `orders-api`.
2. Restore original scrape config if edited.
3. Confirm Prometheus target returns `UP`.
4. Send a few `/lab/ok` requests.
5. Wait for scrape and confirm new request metric samples arrive.
6. Verify error ratio and p95 over the fresh window.

Old samples remain visible inside the time range; read the recovery timestamp accurately rather than assuming errors persist simply because historical chart lines stay red.

### 11.2. Recovery Does Not Erase History

After service recovery, Grafana still renders earlier errors within the active time range. That is expected: dashboards reflect history. Use the time picker and annotations to separate incident windows from recovery rather than erasing history or shrinking ranges to hide incidents.

### 11.3. Adding Annotations for Lab Events

Add manual or query annotations (depending on version) marking:

- Simulated HTTP 503 started.
- Slow endpoint test started.
- Prometheus scrape target stopped.
- Prometheus target restored.

Annotations align timeline shifts with actions. For manual annotations, use accurate timestamps and label them lab events; never write credentials, request payloads, or personal data.

### 11.4. Do Not Confuse Dashboard Thresholds with Alert Rules

Panel color thresholds are purely visual. For real alerting, configure standalone Grafana Alerting or Prometheus alert rules specifying:

- Query/condition and evaluation interval.
- Pending (`for`) duration.
- No data and error handling.
- Labels/annotations.
- Contact points and notification policies.

This lab does not require external notifications. Never wire real contact points or message other people without authorization.

### 11.5. Conceptual Alert Logic

Example condition:

```promql
(
  sum by (application) (
    rate(http_server_requests_seconds_count{
      application="orders-api",
      status=~"5.."
    }[5m])
  )
  /
  sum by (application) (
    rate(http_server_requests_seconds_count{
      application="orders-api"
    }[5m])
  )
) > 0.02
```

This checks error ratio against 2% over 5 minutes. It does not by itself handle zero traffic, missing targets, pending periods, or notification routing. Add dedicated scrape-health and No-data rules in real deployments.

## 12. Extending to Logs and Traces If Datasources Exist

### 12.1. Logs Explain Why Requests Failed

If the app ships structured logs to Loki, keep stream labels low-cardinality (`service_name`, `environment`, `cluster`). Store trace IDs, request IDs, and exception details in log fields or structured metadata rather than Loki stream labels.

Illustrative query:

```logql
{service_name="orders-api", environment="lab"}
  |= "simulated failure"
```

Labels must match your real ingestion pipeline. If Loki is absent, mark this `NOT_VERIFIED`.

### 12.2. Keeping Correlation IDs in Log Context

With tracing enabled, logs record `trace_id` and `span_id` fields for jumping to traces. Never attach these IDs to Prometheus labels due to cardinality. Keep tokens, passwords, session cookies, and sensitive payloads out of log formats.

### 12.3. Traces for Slow Endpoints

If Spring Boot uses OpenTelemetry / Micrometer Tracing exporting to Tempo, inspect `/lab/slow` traces for:

- Service/resource name matching `orders-api`.
- Matching HTTP route/span name.
- Duration exceeding baseline.
- Appropriate status/error attributes.
- Child spans (if any) showing downstream time.

Note that `Thread.sleep(1200)` alone creates no downstream child span; it simply extends the request span duration. Simulating dependency latency requires instrumenting an actual lab dependency call.

### 12.4. Data Links from Metrics to Logs/Traces

Create links from error/latency panels to Explore:

- Preserve active time range.
- Pass accurate `application`/`environment`.
- Pass `service`/`route` from clicked rows in Tables.
- Pass Trace ID to Tempo only when a real trace ID exists.

Check URL preview, data source UID, permissions, and tenant. Never pass a fake Trace ID to TraceQL and blame the link.

### 12.5. No Logs or No Traces Does Not Mean No Errors

Logs/traces may be absent due to sampling, ingestion delay, retention, exporter/collector drops, or data source permissions. Dashboards should surface "No logs/traces found" honestly as a query state while on-call cross-checks metrics and telemetry pipelines.

## 13. Troubleshooting and Acceptance Criteria

### 13.1. Common Troubleshooting Table

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| `/actuator/prometheus` 404 | Missing registry or endpoint not exposed | Dependencies, endpoint exposure, path |
| `/actuator/prometheus` 401/403 | Security policy blocks scrape | Auth/authorization and Prometheus credentials |
| Prometheus target DOWN | Wrong host/port/path or app stopped | Targets page, scrape error, network |
| No `up` series | Wrong `job` label or removed from discovery | Scrape config and real labels |
| `up=1` while request metric empty | No requests yet, meter unregistered, wrong name | Call endpoint and inspect raw exposition |
| `/lab/fail` doesn't raise 5xx | Different status label, exception mapping, unscraped | Raw series by status/outcome |
| p95 has no data | Histogram disabled or wrong metric name | Bucket series, histogram property, `le` |
| p95 always 0 | Wrong unit/mapping/query or no observations | Histogram count, raw query, unit |
| p95 flat after slow call | Few samples, scrape/window lag, bucket layout | Send more small lab calls and inspect buckets |
| Error ratio NaN/No data | Zero denominator or missing series | Keep N/A; check traffic and numerator/denominator |
| Error ratio 0 after 503 | Wrong status matcher or window misses samples | Check label values and time range |
| Dashboard empty while Explore has data | Panel data source, variable, or transformation | Query Inspector and panel data frames |
| All panels No data | Wrong data source/time range/tenant | Test data source and Explore |
| Variable has no options | Wrong query variable syntax/label | Query variable editor and label schema |
| `application=All` heavy | Selector expands across all apps | Default selection, grouping, dashboard scope |
| Logs miss failure | Wrong Loki labels/ingestion/parser | Stream selector and raw logs |
| Trace not found | Sampling, export, tenant, retention | Collector, Tempo data source, trace ID |
| Dashboard shows UP while app returns 503 | Looking solely at scrape health | Split `up` and application error ratio panels |
| Dashboard shows 0% during zero traffic | Null/NaN forced to 0 | Fix No data/value mapping |
| Alert doesn't fire despite red panel | Visual threshold ≠ alert rule | Check independent alert rules and evaluation |
| Other viewers cannot query | Different data source/tenant/folder permissions | Verify authorization; never bypass selectors |

### 13.2. Investigation Sequence

1. Check target health and Prometheus Targets.
2. Check `/actuator/prometheus` directly.
3. Open Explore for raw metrics and labels.
4. Run request rate, 5xx rate, and histogram queries individually.
5. Check variables/time range in Query Inspector.
6. Confirm panel transformations don't filter away frames.
7. Distinguish No traffic, No data, scrape down, and query mismatch.
8. If using Loki/Tempo, check pipeline/tenant/retention before concluding.
9. Record event timestamps and recovery states.

### 13.3. Acceptance Criteria

- [ ] `/actuator/prometheus` works in the lab.
- [ ] Prometheus target discovered with accurate `up` state.
- [ ] Request rate rises after `/lab/ok`.
- [ ] 5xx rate/ratio rises after `/lab/fail`.
- [ ] p95/latency rises appropriately after `/lab/slow` with sufficient observations.
- [ ] Scrape health separated from HTTP application errors.
- [ ] No traffic, No data, target down, and target absent distinguished.
- [ ] Dashboard never maps all nulls to `0`/Healthy.
- [ ] Variables/query scopes do not expand unintentionally.
- [ ] Panels have clear titles, units, windows, and descriptions.
- [ ] Query Inspector and Explore verify data.
- [ ] Recovery verified after restoring the lab.

## 14. End-to-End Lab

### 14.1. Scope and Assumptions

Run on an authorized local or sandbox Spring Boot app, Prometheus, and Grafana in an isolated environment. Metric/label names here are examples; substitute your real schema. Never inject simulated errors, stop targets, or generate traffic on production.

### Part A — Prepare the Application

1. Record Spring Boot and build tool versions.
2. Add the Actuator dependency.
3. Add the Micrometer Prometheus registry.
4. Configure server port and application name.
5. Expose `health` and `prometheus` endpoints per lab policy.
6. Add common tag `application`.
7. Enable histograms for the HTTP server request timer for p95.
8. Start the app and check the health endpoint.
9. Open `/actuator/prometheus` and verify exposition text.
10. Record actual metric names/labels on the lab sheet.

### Part B — Generate Traffic and Metrics

11. Add the lab controller `/lab/ok`, `/lab/fail`, `/lab/slow`.
12. Restrict endpoints to a dev/lab profile.
13. Send a small batch of `/lab/ok` requests.
14. Call `/lab/fail` several times, catching HTTP 503 in your client.
15. Call `/lab/slow` several times.
16. Wait through a few scrape intervals.
17. Verify counter counts and status labels.
18. Verify histogram buckets/count/sum.

### Part C — Scrape and Datasource

19. Configure Prometheus job `orders-api`.
20. Set `metrics_path` to `/actuator/prometheus`.
21. Use target hostname matching the lab network.
22. Validate Prometheus config and reload.
23. Open Targets and confirm `UP`.
24. Add Prometheus data source in Grafana.
25. Save & test data source, recording its UID.
26. Open Explore and query `up`.

### Part D — PromQL and Dashboard

27. Write request rate from `http_server_requests_seconds_count`.
28. Write 5xx rate using the real status label.
29. Write error ratio over matching population/window.
30. Write p95 from histogram buckets preserving `le`.
31. Write mean latency for comparison if helpful.
32. Write `up` and `absent(up...)` queries distinguishing target down vs. absent.
33. Create dashboard `Spring Boot - Orders API`.
34. Add Target health panel.
35. Add Requests/s panel.
36. Add 5xx ratio panel.
37. Add p95 latency panel.
38. Add status breakdown panel.
39. Configure units, thresholds, and descriptions.

### Part E — Missing Data and Recovery

40. Run baseline `/lab/ok`, verifying traffic and target health.
41. Call `/lab/fail`, confirming application errors rise while `up` stays `1`.
42. Call `/lab/slow`, verifying histograms/p95.
43. Stop only the lab app process, observing `up=0`.
44. Restart the app, verifying target recovery.
45. If allowed, remove target from lab Prometheus config, wait past staleness, and observe `absent(up...)`.
46. Restore original config and confirm target resumes scraping.
47. Select a nonexistent `application` variable to simulate query mismatch.

### Part F — Verification and Handover

48. Create `application` variable and verify query interpolation.
49. Verify dashboard never colors No data green.
5. Add annotations marking 503/slow/scrape down/recovery times.
51. If Loki/Tempo exist, test links preserving time range and application.
52. Clean up lab endpoints or disable the lab profile afterward.
53. Record dashboard UID, data source UID, and PASS/FAIL/NOT_VERIFIED outcomes.
54. Complete the acceptance sheet and note remaining assumptions.

### 14.2. Lab Results Sheet

| Item | Value / Outcome |
| --- | --- |
| Spring Boot version | … |
| Micrometer/Prometheus registry version | … |
| Grafana version | … |
| Application name | … |
| Prometheus job/target | … |
| Datasource UID | … |
| Actual metric names and labels | … |
| Histogram enabled | PASS / FAIL |
| `/lab/ok` request rate | PASS / FAIL |
| `/lab/fail` 5xx signal | PASS / FAIL |
| `/lab/slow` p95 behavior | PASS / FAIL / NOT_VERIFIED |
| `up=0` when lab app stops | PASS / FAIL |
| Target absent after removal from lab config | PASS / FAIL / NOT_VERIFIED |
| Query mismatch recognized | PASS / FAIL |
| No traffic distinguished from No data | PASS / FAIL |
| Recovery verified | PASS / FAIL |
| Dashboard panels/units/thresholds | PASS / FAIL |
| Query Inspector/Explore | PASS / FAIL |
| Loki/Tempo drill-down | PASS / FAIL / NOT_VERIFIED |
| Lab cleanup | PASS / FAIL |
| Final outcome | PASS / FAIL / NOT_VERIFIED |

### 14.3. Suggested Grading Rubric

| Criterion | Weight | Evaluation Method |
| --- | ---: | --- |
| Instrumentation and schema | 20% | Actuator/registry, metric names, labels, histogram |
| Prometheus scrape and Explore | 15% | Target UP, scrape path, raw queries |
| RED PromQL | 25% | Request rate, 5xx ratio, p95 semantics accurate |
| Dashboard and missing states | 20% | Panels, units, thresholds, No data/zero/down |
| Simulation and recovery | 15% | HTTP 503, slow requests, scrape gap, restore |
| Evidence and cleanup | 5% | UIDs, Inspector, results sheet, lab cleanup |

This rubric is a learning guide and does not replace official organizational evaluation criteria.

### 14.4. PASS Criteria

The lab is technically complete when the learner explains each metric's source, generates and observes normal traffic alongside HTTP 5xx, separates application errors from scrape health on the dashboard, plots p95 where histograms exist, distinguishes zero/No data/target down/target absent accurately, and restores the lab afterward. Any step lacking environment or permission to execute must be marked `NOT_VERIFIED`.

## 15. Self-Check Questions and Answers

**1. Why are Actuator and Micrometer Prometheus registry needed?**  
Actuator exposes management/metrics endpoints; Micrometer registry formats meters into Prometheus exposition format for scraping.

**2. Which endpoint does Prometheus scrape in this lab?**  
The metrics endpoint—typically `/actuator/prometheus` once the registry dependency is added and endpoint exposure enabled.

**3. Why avoid exposing all Actuator endpoints on the network?**  
Some endpoints expose configuration, environment variables, or sensitive runtime state; restrict exposure and enforce network/auth policies.

**4. What does `http_server_requests_seconds_count` measure?**  
Total observations/requests recorded by the timer—it is a cumulative counter, not RPS.

**5. Why apply `rate()` to request counters?**  
To estimate per-second request rates over a window while handling counter resets.

**6. Why must `rate()` run before `sum`?**  
So resets on each individual counter series are detected prior to aggregating series.

**7. Does HTTP 503 from `/lab/fail` make Prometheus `up=0`?**  
Not necessarily. While `/actuator/prometheus` scrapes cleanly, `up` stays `1`; 503 is an application-level error.

**8. What does `up=0` mean?**  
Prometheus still discovers the target, yet the latest scrape failed; inspect Targets and scrape errors.

**9. How does no `up` series differ from `up=0`?**  
Missing series may mean the target was removed from discovery/config or the selector is wrong; `up=0` means the target remains configured yet scraping failed.

**10. Why might the request counter not appear before the first request?**  
Meters are often registered/recorded lazily upon first handler execution depending on instrumentation.

**11. Why does p95 require histogram buckets?**  
Classic histograms record observations across bucket boundaries; Prometheus aggregates buckets and estimates quantiles.

**12. Why keep the `le` label when calling `histogram_quantile`?**  
`le` defines bucket boundaries; dropping it early destroys the structure needed to compute the quantile.

**13. Can mean duration replace p95?**  
No. Mean is total duration divided by count; p95 captures distribution tail and must come from histograms/quantiles.

**14. Why never map No data to `0`?**  
No data may indicate scrape, instrumentation, or selector failures; `0` is a concrete measurement. Merging them hides telemetry failures.

**15. How does zero requests in 5 minutes differ from an absent metric?**  
Counter series persist with rate `0`; an absent metric means the selector matched zero series/samples in the evaluation range.

**16. Does `absent_over_time(http metric[10m])` prove a service is down?**  
No. It only shows zero samples existed in that window; cross-check `up`, target status, traffic, and instrumentation.

**17. Why might `/lab/slow` not push p95 up immediately?**  
p95 reflects all observations across the window; a few slow calls may not move the 95th percentile significantly.

**18. Do dashboard thresholds create alerts automatically?**  
No. Thresholds affect visualization only; alert rules require independent queries, evaluation, no-data handling, and notification policies.

**19. When the target returns, does the dashboard erase error history?**  
No. Historical data stays visible across the time range; on-call uses annotations and time pickers to distinguish errors from recovery.

**20. How should you report results if Loki/Tempo are absent in the lab?**  
Complete the metrics dashboard and mark logs/traces `NOT_VERIFIED`; never assume unverified data sources, tenants, or links work.

## 16. References, Version Caveats, and Key Takeaways

### 16.1. Official Documentation

1. [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/): endpoints, exposure, and security.
2. [Spring Boot metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer meters, common tags, and distribution settings.
3. [Micrometer Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus naming and exposition.
4. [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape configs, targets, and scrape intervals.
5. [Prometheus querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant/range queries, and absent data.
6. [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `absent`, `absent_over_time`, and `histogram_quantile`.
7. [Grafana Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): data source setup and query editor.
8. [Grafana dashboards](https://grafana.com/docs/grafana/latest/dashboards/): building dashboards, panels, and time ranges.
9. [Grafana thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/): configuring visualization thresholds.
10. [Grafana annotations](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/annotate-visualizations/): marking events on dashboards.
11. [Grafana alerting](https://grafana.com/docs/grafana/latest/alerting/): alert rules, no-data handling, and notification policies.
12. [Grafana Loki LogQL](https://grafana.com/docs/loki/latest/query/): stream selectors and log queries.
13. [Grafana Tempo TraceQL](https://grafana.com/docs/tempo/latest/traceql/): searching traces and span/resource attributes.

### 16.2. Version and Environment Caveats

Metric names, labels, endpoint security, Actuator properties, histogram config, Grafana menus, and PromQL histogram behavior vary across Spring Boot, Micrometer, Prometheus, Grafana, and plugin versions. Metric names above are common examples; inspect the raw exposition endpoint and query Explore directly before adopting them. Query examples assume classic histograms and `application`/`status` labels; native histograms or custom conventions may require different expressions.

Never inject simulated errors, stop targets, or alter scrape configurations on production. Dashboards can be shared across environments, while data source authorization, tenant isolation, and view access must be enforced on the backend; variables are never a security control. 5xx/p95 thresholds in this lesson are lab examples, not default SLOs.

### Key Takeaways

A reliable Spring Boot dashboard separates **scrape health** from **application health**. HTTP 503 responses can occur while Prometheus still scrapes cleanly; conversely, targets can go down before error samples appear. Use Actuator/Micrometer to export counters and histograms, configure Prometheus to scrape the right endpoint, and compute request rate, 5xx ratio, and p95 in PromQL. Simulate normal traffic, errors, and latency in the lab; test zero traffic, No data, scrape failures, absent targets, and query mismatches separately. Keep No data distinct from `0`, annotate key events, verify via Explore/Query Inspector, and always restore the lab environment afterward.
