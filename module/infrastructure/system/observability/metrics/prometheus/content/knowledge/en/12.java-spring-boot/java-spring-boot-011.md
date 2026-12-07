# Reconciling Application Metrics Against Load Tests and PromQL Queries

## 1. Why Don't Load Tests and Prometheus Always Report the Exact Same Numbers?

A Spring Boot ops team runs a load test targeting 20 HTTP requests/second for 4 minutes. The load generator reports ~4,800 requests, 5% HTTP 503s, and p95 latency around 230ms. Yet in Grafana, PromQL queries show 4,750 requests, p95 of 250ms, or throughput around 19.8 RPS.

Differing numbers alone do not prove broken instrumentation. At least four perspectives are involved:

1. **The load generator** counts sent requests, received responses, connection errors, client-side durations, and iterations that failed to launch.
2. **Spring Boot/Micrometer** records HTTP requests passing through instrumentation, normally grouped by method, route template, and status.
3. **Prometheus** scrapes counters and histograms periodically, then `rate()`/`increase()` estimate values from sampled points.
4. **Grafana** renders data over a time range and query step; selecting a slightly different window or filter from the test report makes numbers diverge.

The goal is verifying **the same quantity, the same target, and the same time window**, rather than forcing numbers from two different tools to match down to the exact digit.

This lesson belongs to the *Java and Spring Boot* chapter of the Prometheus module: tying together app instrumentation, Actuator endpoints, scraping, PromQL, TSDB, histograms, labels, recording/alerting rules, Grafana, and performance/cardinality trade-offs.

### Learning Objectives

After this lesson, you will be able to:

- Enable the `/actuator/prometheus` endpoint and Micrometer HTTP request metrics.
- Build three handlers returning fast HTTP 200, slow HTTP 200, and deliberate HTTP 503.
- Execute an arrival-rate k6 load test with a controlled request mix.
- Compare request counts, RPS, HTTP 5xx ratio, mean latency, p95, and SLO buckets.
- Understand discrepancies from scrape intervals, `rate()`/`increase()` interpolation, counter resets, and measurement windows.
- Distinguish client, proxy, load-generator, and HTTP server observation errors.
- Diagnose mismatches and keep route labels free of high cardinality.
- Design repeatable checklists, dashboards, and result-recording procedures.

## 2. Reconciliation Architecture: Which Path Do Real Requests Take?

```mermaid
flowchart LR
    K["k6<br/>http_reqs / http_req_failed / http_req_duration"] -->|"HTTP load"| A["Spring Boot<br/>HTTP handlers"]
    A --> M["Micrometer<br/>http.server.requests"]
    M --> E["Actuator<br/>/actuator/prometheus"]
    P["Prometheus Server"] -->|"Scrape 15s"| E
    P --> T["TSDB"]
    T --> Q["PromQL<br/>rate / increase / histogram_quantile"]
    Q --> G["Grafana / alerting rules"]
```

A valid test chain requires k6 and Prometheus to observe **the exact same instance** or replica set. If k6 calls a Kubernetes Service distributing traffic across four Pods while Prometheus scrapes only one Pod, server metrics will show roughly one quarter of k6's volume.

### 2.1. Distinguishing the Metrics

| Source | Common Name | Measured Quantity |
| --- | --- | --- |
| k6 | `http_reqs` | Total HTTP requests executed on the client side |
| k6 | `http_req_failed` | Ratio of HTTP requests considered failed under k6's expected-response policy |
| k6 | `http_req_duration` | Time sending request + waiting on server + receiving response; **excludes** connection/DNS/TLS setup |
| k6 | `dropped_iterations` | Iterations that could not start on schedule due to insufficient VUs or execution constraints |
| Spring Boot / Micrometer | `http.server.requests` | HTTP server observations meter, named for app/Actuator JSON |
| Prometheus exposition | `http_server_requests_seconds_count` | HTTP Timer count, incremented on completed observations |
| Prometheus exposition | `http_server_requests_seconds_sum` | Total observation duration, in seconds |
| Prometheus exposition | `http_server_requests_seconds_bucket` | Cumulative classic histogram by `le`, **exported only if enabled** |
| Prometheus | `up` | Whether the target scrape succeeded (`1`) or failed (`0`); not HTTP business uptime |

`http_server_requests_seconds_*` reflects a common export pattern, **not a guarantee across every version**. Check actual data at `/actuator/prometheus`; meter names at `/actuator/metrics` can differ from normalized Prometheus names.

## 3. Conditions for Comparable Measurements

Use a controlled lab—never run unauthorized load against production. Assumptions:

- A Spring Boot Web app listening at `127.0.0.1:8080`.
- Prometheus running at `127.0.0.1:9090`.
- k6 running on the same host or a machine able to reach the app endpoint.
- JDK and Spring Boot versions compatible with the project; dependencies managed by the Spring Boot BOM.
- No external traffic hitting the three test routes during comparison, or a baseline recorded to subtract noise.

If Prometheus, k6, and the app run across Docker, VMs, or Kubernetes, `127.0.0.1` refers to each process's own network namespace. Use reachable DNS/Service/IP addresses rather than assuming localhost spans containers.

Before starting, record:

| Factor | Details to Capture |
| --- | --- |
| Build | JDK, Spring Boot, Micrometer, app commit/version |
| Infrastructure | Replica count, CPU/RAM, network, load balancer |
| Load test | Request mix, target RPS, duration, VU limits |
| Scrape | `scrape_interval`, timeout, job, instance, path |
| Metrics | Metric names, `uri`/`method`/`status` labels, histogram buckets |
| Timing | k6 start/end timestamps, time zone, clock sync |
| Dashboard | Query window, step, label filters, panel units |

Most serious discrepancies stem from **inconsistent measurement definitions or scopes**, not a single PromQL operator.

## 4. Enabling Spring Boot Metrics with Actuator and Micrometer

A standard Spring Boot Web app uses Actuator and the Prometheus registry.

Maven dependencies snippet (inside `<dependencies>` of a project with Spring Boot BOM):

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
  <scope>runtime</scope>
</dependency>
```

Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

On Spring Boot 4 and releases that adjust starters/auto-configuration, consult docs for your exact version and inspect the dependency tree. Never mix the modern Prometheus client registry with legacy simpleclient "just to be compatible."

### 4.1. Illustrative `application.yml`

```yaml
server:
  port: 8080

spring:
  application:
    name: metrics-load-lab

management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
  metrics:
    tags:
      application: metrics-load-lab
      environment: lab
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 50ms,100ms,250ms,300ms,500ms,1s
```

On Spring Boot versions supporting this property group:

- `exposure.include` opens diagnostic/metrics HTTP endpoints.
- `management.metrics.tags` adds stable tags to app metrics.
- `percentiles-histogram` configures histogram emission for `http.server.requests`.
- `slo` places meaningful bucket boundaries, including `300ms` for direct SLO comparison.

Test these properties and your registry's histogram output against the live runtime. If `_bucket` does not appear, do not run p95 queries and blame Prometheus: check distribution config effectiveness, meter name, and library versions.

### 4.2. Do Not Scrape the Wrong Actuator Endpoint

| Endpoint | Output | Intended For |
| --- | --- | --- |
| `/actuator/health` | Application health | Readiness/liveness per config |
| `/actuator/metrics` | JSON list/details of Micrometer meters | Diagnosing which meters exist |
| `/actuator/prometheus` | Prometheus/OpenMetrics exposition | **Prometheus server scraping** |

Actuator endpoints must be exposed deliberately and guarded with network/security policies; exposure does not equal authentication. With Spring Security or a separate management port, verify permissions, base path, and real port.

## 5. Three HTTP Endpoints with Predictable Behavior

To reconcile metrics, we need an API with controlled responses and latencies:

| Route | Outcome | Primary Lab Latency | Used to Test |
| --- | --- | --- | --- |
| `GET /api/lab/ok` | 200 | Fast | Successful throughput |
| `GET /api/lab/slow` | 200 | ~200ms sleep | Tail latency distribution |
| `GET /api/lab/fail` | 503 | Fast | HTTP 5xx ratio |

Lab-only Controller example:

```java
package example.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/lab")
public class LoadLabController {
    private final Counter accepted;
    private final Counter rejected;

    public LoadLabController(MeterRegistry registry) {
        accepted = Counter.builder("lab.business.operations")
            .description("Lab business operations")
            .tag("result", "accepted")
            .register(registry);

        rejected = Counter.builder("lab.business.operations")
            .description("Lab business operations")
            .tag("result", "rejected")
            .register(registry);
    }

    @GetMapping("/ok")
    public ResponseEntity<String> ok() {
        accepted.increment();
        return ResponseEntity.ok("ok");
    }

    @GetMapping("/slow")
    public ResponseEntity<String> slow() throws InterruptedException {
        // Simulates a 200ms wait; never block threads like this in production.
        Thread.sleep(200);
        accepted.increment();
        return ResponseEntity.ok("slow");
    }

    @GetMapping("/fail")
    public ResponseEntity<String> fail() {
        rejected.increment();
        return ResponseEntity.status(503).body("planned_failure");
    }
}
```

In Spring MVC with HTTP server observation enabled, the framework automatically records `http.server.requests` across all three routes. Custom counter `lab.business.operations` is a **separate measurement**, tracking where handler code calls `increment()`.

In real business systems, returning HTTP 200 does not automatically equal a committed transaction; place business counters at the exact semantically valid point. One request may trigger multiple business operations or none at all.

### 5.1. Verifying the API Before Load Testing

```bash
curl -i http://127.0.0.1:8080/api/lab/ok
curl -i http://127.0.0.1:8080/api/lab/slow
curl -i http://127.0.0.1:8080/api/lab/fail
```

Expect HTTP `200`, `200`, and `503` respectively. Do not pass `curl -f` to `/fail`, as 503 is a **planned** response, not a lab error.

Next:

```bash
curl -fsS http://127.0.0.1:8080/actuator/metrics
curl -fsS http://127.0.0.1:8080/actuator/metrics/http.server.requests
curl -fsS http://127.0.0.1:8080/actuator/prometheus
```

Look for illustrative lines like:

```text
http_server_requests_seconds_count{uri="/api/lab/ok",status="200",...} 1
http_server_requests_seconds_count{uri="/api/lab/fail",status="503",...} 1
http_server_requests_seconds_sum{uri="/api/lab/slow",status="200",...} 0.20
http_server_requests_seconds_bucket{uri="/api/lab/slow",le="0.3",...} 1
```

Live output also contains `method`, `application`, `exception`, `outcome`, and other labels. Never paste ellipses (`...`) into metric exposition; they merely illustrate structure.

### 5.2. Do Not Confuse Artificial Sleeps with Guaranteed Latency

`Thread.sleep(200)` is only the minimum wait in the slow branch; actual HTTP duration adds framework scheduling, serialization, JVM GC, and network overhead. If p95 exceeds 200ms, inspect which latency boundaries are being measured first.

## 6. Pointing Prometheus Scrape at the Application

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: spring-lab
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["127.0.0.1:8080"]
        labels:
          environment: lab
```

Here `job="spring-lab"` comes from Prometheus config and `instance="127.0.0.1:8080"` defaults from the target address. Micrometer tags like `application="metrics-load-lab"` appear on app metrics, yet **do not automatically appear on `up`** (since Prometheus generates `up`).

Validate config:

```bash
promtool check config ./prometheus.yml
```

After starting/reloading, inspect Targets and query:

```promql
up{job="spring-lab"}
```

```promql
scrape_duration_seconds{job="spring-lab"}
```

```promql
scrape_samples_scraped{job="spring-lab"}
```

`up=1` confirms the scrape succeeded; it does **not** prove the business service has zero errors. `scrape_samples_scraped` counts samples read from the exporter per scrape—**never** compare it directly to k6's `http_reqs`.

If `up=0`, inspect `lastError` in Targets: networking, port, Actuator path, 401/403, timeout, or parse error. Only start load tests once valid application metric series are flowing.

## 7. Know Exact Metric Names and Label Sets First

Spring Boot/Micrometer normally registers `http.server.requests`. When exported to Prometheus, it commonly produces:

```text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_bucket
```

However, names, tags, and histogram types depend on registry, version, and configuration. Query PromQL:

```promql
http_server_requests_seconds_count{job="spring-lab"}
```

If empty, inspect `/actuator/prometheus` to confirm whether the meter exists, the endpoint exports it, or filters/metric relabeling dropped it.

### 7.1. Pay Special Attention to the `uri` Label

In this lab, `uri` should carry route templates:

```text
uri="/api/lab/ok"
uri="/api/lab/slow"
uri="/api/lab/fail"
```

In a real app with `GET /api/orders/1001` and `GET /api/orders/1002`, the label must be `uri="/api/orders/{id}"`, not two live URLs. Putting `user_id`, `request_id`, order IDs, or query strings in tags triggers high cardinality and series churn that overload both the exporter and Prometheus.

### 7.2. `status` Label and Failure Definitions

`status` is normally `"200"`/`"503"`, though you must confirm the exact `status` label and runtime tags. Apps may attach extra `outcome` or `exception` labels. Never write alerts using matchers that don't actually exist.

## 8. Recording a Baseline Before Running k6

Counters do not reset to 0 when a load test starts. Prior `curl` probes already incremented them. To measure a single test run cleanly, record a **baseline** for those exact three routes:

```promql
sum(
  http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }
)
```

Assuming no other traffic or restarts, let `C_before` be the pre-test count and `C_after` be the post-test count after the final scrape:

```text
Observed server requests ≈ C_after - C_before
```

This works well for a quick single-instance lab check, but breaks if counters reset, replicas are missed, or background traffic exists. k6 and Prometheus must cover the exact same service/instances and time window.

Record the pre-test timestamp, `up=1` status, and `lab_business_operations_total` (if present). Wait through at least a few scrape cycles for a clean baseline.

## 9. Designing a k6 Load Profile with a Known Request Mix

Use **constant-arrival-rate** so k6 aims to start 20 iterations/second for 4 minutes. Each iteration sends **one HTTP request**. Planned mix:

- 80% to `/api/lab/ok`.
- 15% to `/api/lab/slow`.
- 5% to `/api/lab/fail`.

Assuming all scheduled iterations execute:

```text
4 minutes = 240 seconds
Planned total = 20 × 240 = 4800 HTTP requests

/ok   = 16/20 × 4800 = 3840
/slow =  3/20 × 4800 = 720
/fail =  1/20 × 4800 = 240
Expected HTTP 503s = 5%
```

This is only the **planned load**. If VUs run short, k6 records `dropped_iterations` and sends fewer requests. If requests fail before reaching the app, client and server counts diverge as well.

### 9.1. Illustrative `load-lab.js`

```javascript
import http from 'k6/http';
import { check } from 'k6';
import exec from 'k6/execution';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8080';

export const options = {
  discardResponseBodies: true,
  scenarios: {
    lab_load: {
      executor: 'constant-arrival-rate',
      rate: 20,
      timeUnit: '1s',
      duration: '4m',
      preAllocatedVUs: 30,
      maxVUs: 80,
    },
  },
  thresholds: {
    'http_req_failed{scenario:lab_load}': ['rate<0.10'],
    'http_req_duration{scenario:lab_load}': ['p(95)<500'],
    dropped_iterations: ['count<1'],
  },
};

export default function () {
  const slot = exec.scenario.iterationInTest % 20;

  let route;
  let expected;
  if (slot < 16) {
    route = '/api/lab/ok';
    expected = 200;
  } else if (slot < 19) {
    route = '/api/lab/slow';
    expected = 200;
  } else {
    route = '/api/lab/fail';
    expected = 503;
  }

  const response = http.get(BASE_URL + route, {
    tags: { name: route },
  });
  check(response, {
    'status matches planned route': (r) => r.status === expected,
  });
}
```

Explanation:

- `constant-arrival-rate` tries to maintain the **iteration start rate**; it does not guarantee how many requests the server finishes.
- `iterationInTest % 20` enforces the 16:3:1 split across executed iterations.
- `preAllocatedVUs` sets initial VU capacity and `maxVUs` allows bounded scaling. If `dropped_iterations` appears, check both VU shortages and slow server responses.
- `tags: { name: route }` pins URL grouping in k6 telemetry, avoiding dynamic path tags.
- `http_req_failed` treats HTTP 503 as a failure by default. `check` verifies "HTTP status matches the test plan," so checks can PASS on the 503 route without contradicting a rising failure rate.
- Thresholds are lab values (`http_req_failed < 10%` given ~5% planned 503s); real services set thresholds from SLOs.

Run:

```bash
k6 run load-lab.js
```

If the app is on another host, pass `BASE_URL` via environment or k6 CLI flags matching your OS. Never run this load against production without change control.

### 9.2. What to Record from the k6 Report?

| k6 Metric | Used to Reconcile |
| --- | --- |
| `http_reqs` | Executed HTTP requests and average rate |
| `http_req_failed` | Client-defined failure rate |
| `http_req_duration` | Client-side mean, p90, p95, and p99 latency |
| `checks` | Assertion pass percentage |
| `dropped_iterations` | Iterations k6 failed to launch |
| `vus`/`vus_max` or executor config | Load generator capacity |
| Start/end timestamps | Reference markers for PromQL windows |

Never treat `http_reqs` as **committed business operations**, and never treat `dropped_iterations` as HTTP errors; they represent distinct events.

## 10. Time Alignment: Test Duration Differs from PromQL Range

Timeline model:

```text
t0         t1                            t2          t3
|----------|=============================|-----------|
warm-up    k6 starts                    k6 stops   next scrape
  ↑        <------ 4-minute load ------->             ↑
baseline                                          post-test snapshot
```

- `t0`: warm up JVM, check endpoints, wait through scrapes, record counter baseline.
- `t1`: k6 begins scheduling iterations.
- `t2`: k6 stops starting iterations; in-flight requests may still finish during graceful shutdown.
- `t3`: wait for remaining requests to finish and the next scrape to complete, then record final counter.

Running `increase(counter[4m])` the instant k6 finishes may **misalign** the window with `t1–t2`. Likewise, Grafana "Last 1h" includes idle periods before/after the run.

**Match query to purpose:**

- Measure **steady-state RPS**: query `rate(...[1m])` or `[2m]` during the middle of the test.
- Measure **total test requests**: diff before/after counter snapshots or use `increase()` over a carefully aligned window.
- Measure **phase p95**: use histogram buckets covering the corresponding requests and time range.
- Compare client vs. server latency: account for different measurement boundaries even with aligned windows.

Clocks across k6, Prometheus, and app hosts must stay synchronized. Grafana's `step` only sets graph query resolution—it **does not** cause the app to emit extra samples.

## 11. Counting Requests with PromQL

The HTTP server counter typically produces `http_server_requests_seconds_count`. Instant total count across the three routes:

```promql
sum(
  http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }
)
```

Without restarts or background traffic, the `t0–t3` delta closely matches requests k6 completed on the app.

### 11.1. `increase()` Interpolates and Can Return Fractions

```promql
sum(
  increase(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[4m])
)
```

`increase()` calculates counter growth over the range, adjusts for resets, and **extrapolates** to window edges, so it can return `4751.7` instead of an integer.

Therefore, do not use `increase()` as an exact per-transaction audit log expecting integer parity with 15-second scrapes. Use logs or request-level auditing when exact per-request reconciliation is required.

### 11.2. Rate First, Sum Second

Correct:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

Compute `rate()` on **each individual counter** before aggregating so per-instance or per-tag-set resets are handled accurately. Summing first can mask a single replica's reset.

### 11.3. When Request Counts Diverge

| k6/Client vs. App/Server | Possible Cause |
| --- | --- |
| k6 lower than scheduled RPS | `dropped_iterations` due to insufficient VUs, rising latency, or early abort |
| k6 sent yet server didn't count | DNS/TCP/timeout, gateway/proxy answered before app, target mismatch |
| Server count exceeds k6 | Non-test traffic, manual curls, health probes, overly wide query window |
| Only half of requests seen | Prometheus scrapes only one of two replicas while k6 hits a load balancer |
| Count skewed after restart | Counter reset invalidated snapshot delta |
| Count still short right after k6 | Prometheus hasn't run final scrape yet or requests still finishing |
| Count empty while `up=1` | Wrong metric/tag name, HTTP observation disabled, or `metric_relabel` dropped samples |

Trace every discrepancy to its specific layer—never tweak the PromQL window just to force numbers to match a report.

## 12. Throughput: Comparing Actual Rate to Target Arrival Rate

k6 `rate: 20` is the load schedule. HTTP server throughput over a 2-minute window:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

The unit is **requests/second**. With adequate VUs and healthy responses, mid-test values sit around 20.

Broken down by route:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

Theoretical rates:

```text
/ok   approx. 16 requests/s
/slow approx.  3 requests/s
/fail approx.  1 request/s
Total approx. 20 requests/s
```

Because HTTP observations record upon request completion, server count increases can lag slightly behind client request starts. `rate[2m]` smooths fluctuations; once load stops, charts stay elevated briefly while the window still overlaps the active phase.

### 12.1. `rate()` vs. `irate()`

- `rate(counter[2m])`: average rate over the window; suited for throughput graphs and alerts.
- `irate(counter[2m])`: uses the last two data points; sensitive to brief spikes and noisier.

Do not compare a single `irate()` point against k6's **full-test average**.

### 12.2. The Load Generator Itself Can Be the Bottleneck

When `dropped_iterations` climbs, never assume the server hit its limit before checking k6's CPU, network, and VU pool. Under `constant-vus` instead of `constant-arrival-rate`, rising response times slow down each VU loop, lowering throughput even with zero dropped iterations.

Target RPS and fixed concurrency measure different things—always document which executor model was used.

## 13. Error Ratio: HTTP 5xx Differs from `http_req_failed`

Route `/api/lab/fail` intentionally returns 503 for ~5% of requests.

Server 5xx rate query:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)",
    status=~"5.."
  }[2m])
)
```

5xx error ratio:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)",
    status=~"5.."
  }[2m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

A result of `0.05` means `5%` when the denominator has data—do not read `0.05` as `0.05%`. In Grafana, choose unit Percent (0.0–1.0), or multiply by 100 for a 0–100 scale.

### 13.1. Why Can the Two Failure Ratios Differ?

k6's `http_req_failed` follows its expected-response policy. By default, unexpected HTTP statuses—including 503—count as failed, alongside client-side timeouts and connection failures.

PromQL matcher `status=~"5.."` sees only observations the server actually recorded with a 5xx status. It misses:

- DNS/connect failures before reaching the app.
- Gateway/proxy 502 or 503 responses never reaching the app.
- HTTP 4xx errors that k6 flags as failed.
- Dropped iterations that never sent a request.
- Responses unhandled by framework instrumentation.

Compare both ratios directly only when they share the same **failure definition** and **request set**.

### 13.2. Passing k6 `checks` Does Not Mean Zero HTTP Errors

The script's `check` asserts the status matches the planned route. `/fail` returning 503 passes its check even as `http_req_failed` sits near 5%.

- `checks`: did the API behave according to the test assertion?
- `http_req_failed`: how many requests did the client classify as failures?
- Server 5xx rate: how many 5xx responses did the application record?

Define one clear failure standard per SLO and label dashboard panels unambiguously.

## 14. Latency: Server Timer and Client Duration Have Different Scopes

k6's `http_req_duration` measures HTTP send + wait + receive, **excluding DNS/connect/TLS**. Micrometer's server Timer measures the request inside the application's framework observation layer. Their boundaries do not match one-to-one:

| Latency Component | k6 Duration | Server Timer |
| --- | --- | --- |
| DNS/TCP/TLS setup | Excluded from `http_req_duration` | Excluded |
| Client send & network wait | Included | Measures only server framework handling |
| JVM, controller, serialization | Impacts client duration | Included in server instrumentation scope |
| Proxy/ingress handling before app | May be included | Excluded outside JVM |
| Response transmission to client | Included | Not necessarily included in full |
| Client scheduler/timeouts | May affect | Not directly included |

Therefore, k6 p95 and Prometheus p95 need not match to the millisecond. A slow proxy inflates k6 duration while the server Timer stays low.

### 14.1. Mean Latency from `_sum`/`_count`

```promql
sum(
  rate(http_server_requests_seconds_sum{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

The unit is **seconds/request**. Multiply by `1000` to compare with k6's millisecond display. This gives the **request-weighted mean**; never take an unweighted average of the three routes' individual means since their traffic weights are 80/15/5.

### 14.2. Do Not Infer p95 from the Mean

Two systems with identical `_count` and `_sum` can have wildly different latency distributions. Mean cannot reconstruct p95. Quantiles require histograms, summaries, or raw observations.

## 15. Classic Histograms: p95 Has Interpolation Error

When `http_server_requests_seconds_bucket` actually exists:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="spring-lab",
      uri=~"/api/lab/(ok|slow|fail)"
    }[2m])
  )
)
```

This returns **p95 of aggregated observations** across buckets in seconds. Keeping `le` during aggregation is mandatory for classic histograms.

For p95 per route:

```promql
histogram_quantile(
  0.95,
  sum by (uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="spring-lab",
      uri=~"/api/lab/(ok|slow|fail)"
    }[2m])
  )
)
```

Never average three per-route p95s or per-replica p95s to compute service-wide p95. Quantiles are not additive or averageable.

### 15.1. Why Does Prometheus p95 Differ from k6 p95?

- k6 computes directly from client-side request durations.
- Classic histograms bin observations into `le` buckets, and `histogram_quantile` **linearly interpolates** inside the bucket containing p95.
- Wide buckets reduce quantile precision.
- The query's `[2m]` window and k6's full 4-minute run window may differ.
- Request mixes or status/route filters may not align.
- k6 and server Timers measure different network/framework boundaries.

To separate histogram interpolation error from network overhead, compare **one route, status, and matching time window** first, then inspect bucket boundaries.

### 15.2. Native Histograms Use a Different Query Path

If the registry and server genuinely export native histograms, a query like:

```promql
histogram_quantile(
  0.95,
  sum(
    rate(http_server_requests_seconds{
      job="spring-lab",
      uri=~"/api/lab/(ok|slow|fail)"
    }[2m])
  )
)
```

may apply. **Use this only when the base metric carries native histogram samples**; never blindly replace classic `_bucket` queries when native histograms aren't emitted. Support varies by client/server version and format.

## 16. Checking SLOs with an Exact-Boundary Bucket

Suppose the requirement is: at least 95% of lab HTTP requests complete under 300ms.

When a `le="0.3"` bucket exists, compute the compliance ratio:

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)",
    le="0.3"
  }[2m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

A value of `0.98` means 98% of observations finished within 300ms, provided buckets and labels are consistent.

This directly measures the **ratio below the SLO threshold**, unlike estimating p95 and comparing to 300ms. When an exact boundary bucket exists, the bucket-ratio query avoids quantile interpolation error for threshold SLOs.

### 16.1. Verify the Bucket Actually Exists

```promql
count by (le) (
  http_server_requests_seconds_bucket{
    job="spring-lab",
    uri="/api/lab/slow"
  }
)
```

Without `le="0.3"`, the threshold ratio query lacks data. Inspect `management.metrics.distribution.slo`, histogram enablement, and live exposition.

### 16.2. Does the Latency SLO Include Error Requests?

A 503 response can return very fast. Including 503s in a latency SLO counts failed responses as "on time" even though availability failed. Decide explicitly:

- Latency across all responses or only HTTP 2xx?
- Do requests timing out before reaching the app count in the SLI?
- Is scope service-wide or limited to specific business routes?

To measure only successful requests, add matching `status="200"` filters to both bucket and count, and compare against the matching subset on the client side rather than all of k6.

## 17. Reconciling Custom Business Counters to Find Lost Requests

The controller defines `lab.business.operations` with `result=accepted/rejected`. Prometheus typically exposes:

```text
lab_business_operations_total{result="accepted",...} ...
lab_business_operations_total{result="rejected",...} ...
```

Still, confirm exact names in the running app.

Query:

```promql
sum by (result) (
  rate(lab_business_operations_total{
    job="spring-lab"
  }[2m])
)
```

If every request reaches the handlers:

- `accepted` from `/ok` + `/slow` accounts for ~95% of requests.
- `rejected` from `/fail` accounts for ~5%.
- Total business counters closely match HTTP counts across the three routes when no requests fail before the handler.

When custom counters diverge from the HTTP Timer, examine semantics:

- Auth/filters may return 401/403 before reaching the handler.
- 404 requests never enter the Controller.
- One request may trigger multiple business operations.
- A request may return before an async job commits.
- Retries can send multiple HTTP requests for one valid business operation.
- Mid-flight client disconnects can affect completion tracking.

Therefore, **never enforce a blanket rule that one HTTP request must equal one business operation** in real systems. Use this comparison only when counting definitions intentionally align.

## 18. Illustrative Table of Observable Results

Suppose a test run records (**hypothetical numbers for illustration**, not executed output from this repository):

| Metric | k6 | Prometheus / App | How to Read |
| --- | ---: | ---: | --- |
| Scheduled load | 4,800 iterations | No direct equivalent | Target workload |
| Executed HTTP requests | 4,785 | ~4,780–4,790 observations | Compare matching routes/replicas/windows; `increase` interpolates |
| Dropped iterations | 15 | No server sample | Requests never launched |
| Steady-state RPS | ~20/s | ~19.8–20/s | 2-minute mid-test average |
| Client failure / server 5xx | ~5% | ~5% | Close only when failures are mainly app HTTP 503s |
| Mean latency | 65ms | 60ms | Client vs. server boundaries differ |
| p95 latency | 225ms | 250ms | Bucket-interpolated histogram |
| Scrape health | N/A | `up=1` | Shows metrics endpoint was scraped |

`4,785` aligns with 4,800 scheduled iterations minus 15 dropped iterations if each iteration fires one request with no other errors; in practice, rely on `http_reqs` and live metrics rather than deriving counts mechanically.

**Do not "tune the window until numbers match"**: if `increase[4m]` looks low, inspect sample timestamps, scrape boundaries, routes, replicas, and counter resets. Stretching windows arbitrarily pulls warm-up or background traffic into the result.

## 19. Layered Mismatch Diagnosis Workflow

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `up=1` yet HTTP count query empty | Instrumentation disabled, metric dropped, wrong name | `/actuator/metrics` and `/actuator/prometheus` |
| k6 20 RPS, app shows ~10 RPS | Prometheus scrapes only one replica while k6 hits LB | Targets, `instance`, traffic distribution |
| k6 requests below schedule | `dropped_iterations`, insufficient VUs, slow SUT | k6 executor/VU resources |
| Server count exceeds k6 | External traffic, dirty baseline, overly wide window | Isolate routes and traffic sources |
| k6 count exceeds server | Network/connect errors, proxy answered before app | k6 error codes, proxy logs |
| `increase` returns fractional value | Extrapolation at range boundaries | Understand `increase` semantics |
| RPS stays high after k6 stops | Rate window still overlaps active load | Check time range and `[2m]` |
| p95 query empty | Histogram buckets not exported | Check `_bucket` and `le` |
| k6 p95 differs widely from server | Measurement boundary gap, proxy/network, wide buckets | Group by identical route/status/window |
| HTTP 5xx below `http_req_failed` | Client connect/proxy/4xx failures | Align failure definitions |
| Counter drops after deployment | App restart reset counters | Use per-series `rate`, check uptime/restarts |
| Queries break after upgrade | Meter naming/tags/format changed | Diff exposition before/after |
| TSDB load spikes after enabling histograms | Many buckets × tags × instances | Measure series count; bound buckets/tags |
| Second load run faster than first | JVM JIT, caches, connection pools warmed up | Standardize warm-up and repeatability |

### 19.1. Checking k6 Load Generator Performance

Never conclude the app hit its limit simply because load stops scaling. The k6 machine can also exhaust CPU, network, or VUs. Under `constant-arrival-rate`, rising `dropped_iterations` can mean the load generator ran out of VUs to start iterations on schedule or slow app responses tied up existing VUs.

Compare executor models carefully:

- `constant-vus`: throughput depends on VU count and iteration duration.
- `constant-arrival-rate`: load schedules by arrival rate; requires adequate VUs and tracking `dropped_iterations`.

Never compare two runs while ignoring how their executors generate traffic.

## 20. Suggested Grafana Dashboard and Recording Rules

A load-test dashboard should include:

| Panel | Query or Signal | Unit |
| --- | --- | --- |
| Scrape health | `up{job="spring-lab"}` | 0/1 |
| HTTP throughput | `sum(rate(http_server_requests_seconds_count{job="spring-lab",uri=~"/api/lab/(ok&#124;slow&#124;fail)"}[2m]))` | requests/s |
| Throughput by route | `sum by(uri)(rate(http_server_requests_seconds_count{job="spring-lab"}[2m]))` | requests/s |
| 5xx ratio | Numerator 5xx / denominator all from Section 13 | Percent 0–1 |
| Mean latency | `rate(_sum)/rate(_count)` for matching metric family | seconds |
| p95 latency | `histogram_quantile` from classic `_bucket` | seconds |
| Within-300ms ratio | Bucket `le="0.3"` / count | Percent 0–1 |
| JVM CPU/GC/memory | Live exported JVM metrics | Per metric |
| Scrape duration | `scrape_duration_seconds` | seconds |

Some expressions in the table are abbreviated to illustrate layout; copy the **complete** queries from earlier sections before deploying.

### 20.1. Panel Time Ranges Must Align with Tests

- Mark k6 start/end timestamps as annotations.
- Inspect steady state in the middle of the test, excluding warm-up and cooldown unless studying them specifically.
- Panel `step` is not `scrape_interval`; coarse downsampling hides spikes.
- `job`, `instance`, `namespace`, or `service` variables must not omit replicas.
- Match Percent scaling and seconds/milliseconds units properly.

### 20.2. Recording Rules Once Queries Are Verified

```yaml
groups:
  - name: spring-lab-recordings
    interval: 30s
    rules:
      - record: job:lab_http_requests:rate2m
        expr: |
          sum by (job) (
            rate(http_server_requests_seconds_count{
              job="spring-lab",
              uri=~"/api/lab/(ok|slow|fail)"
            }[2m])
          )

      - record: job:lab_http_5xx:ratio2m
        expr: |
          sum by (job) (
            rate(http_server_requests_seconds_count{
              job="spring-lab",
              uri=~"/api/lab/(ok|slow|fail)",
              status=~"5.."
            }[2m])
          )
          /
          sum by (job) (
            rate(http_server_requests_seconds_count{
              job="spring-lab",
              uri=~"/api/lab/(ok|slow|fail)"
            }[2m])
          )
```

Evaluating the rule group every 30s **does not increase scrape frequency**. Recording rules generate new series, carrying storage cost. In production, add minimum traffic guards, zero-denominator/no-data handling, and test rules before wiring alerts.

## 21. Advanced Practice: Stepping Up Load and Observing Saturation

After the 20 RPS run, stage progressive load steps in an isolated environment:

| Phase | Arrival Rate | Duration | Verification Goal |
| --- | ---: | --- | --- |
| Warm-up | 5/s | 1m | Stabilize JVM/JIT/caches |
| Baseline | 20/s | 4m | Reconcile client/server counts and RPS |
| Medium | 40/s | 4m | Observe latency and CPU rise |
| High, when safe | 80/s | Short, bounded | Identify saturation signs |
| Recovery | 0/s | 2m | Confirm rates/errors/latency return to baseline |

Never push high load onto production without approval. Never run overlapping tests unless specifically designed; log timestamps and conditions for every run.

Example hypothesis: increasing from 20 to 40 RPS with spare resources scales HTTP server request rate proportionally without breaching p95 SLO. If request rate stalls while latency and k6 `dropped_iterations` climb, investigate thread pools, DB pools, downstream RPCs, CPU/GC, and the load generator.

A sound test states a clear hypothesis, collects enough evidence to accept or refute it, and preserves full context for reproducibility.

## 22. Reconciliation and Lab Acceptance Checklist

- [ ] k6 and Prometheus point to the exact same build, environment, and all tested instance(s).
- [ ] Confirmed `/actuator/prometheus` emits the HTTP Timer, proper labels, and real histogram buckets if p95 is needed.
- [ ] `up=1` stays steady with no scrape timeouts or `metric_relabel` drops losing target series.
- [ ] Checked actual exported metric names rather than guessing from `http.server.requests` in Actuator JSON.
- [ ] Isolated background traffic or recorded clean before/after baselines.
- [ ] Recorded k6 start/end times, request mix, and `dropped_iterations`.
- [ ] Reconciled against actual `http_reqs`, not `rate × duration` alone.
- [ ] Applied `rate()` before aggregation and accounted for `increase()` interpolation.
- [ ] Separated client `http_req_failed` from server HTTP 5xx error ratio.
- [ ] Clarified latency boundaries and seconds vs. milliseconds units.
- [ ] Inspected `le` boundaries to explain percentile/histogram interpolation differences.
- [ ] Accounted for counter resets/restarts and all active replicas.
- [ ] No tags contain request/user/order IDs or unnormalized URLs.
- [ ] Actuator ports and access are properly secured.
- [ ] Saved PromQL queries, k6 results, configs, and measurement caveats for reproducibility.

## 23. Self-Assessment Questions

**Q1.** k6 schedules 4,800 iterations and reports 30 dropped iterations. Can you automatically assume Spring Boot processed exactly 4,770 requests?

*Answer:* No. Check `http_reqs` and connection errors; dropped iterations never sent requests, yet sent requests can also fail before reaching the app.

**Q2.** Why can `increase(counter[4m])` return `4750.2` instead of an integer?

*Answer:* Because Prometheus extrapolates to range boundaries, adjusts for counter resets, and does not store discrete per-request event logs.

**Q3.** `up=1`, yet `http_server_requests_seconds_count` is missing. Is the Prometheus server broken?

*Answer:* Not necessarily. `up` only confirms the scrape succeeded. Check Micrometer observation, exposure, metric names, query matchers, and metric relabeling.

**Q4.** Client reports 7% failed requests while server shows only 5% 5xx. What should you check?

*Answer:* 4xx responses, client connection/timeout failures, proxy errors, expected-response policy, requests dropped before the app, and sample/time-window differences.

**Q5.** Can you average per-route p95 values to derive overall service p95?

*Answer:* No. Aggregate histogram buckets across the matching observations preserving `le`, then apply `histogram_quantile`.

**Q6.** To verify 95% of requests finish under 300ms, why is a `le="0.3"` bucket needed?

*Answer:* That bucket lets you directly divide observations ≤ 300ms by total count; without an exact boundary bucket, that direct bucket-ratio check isn't possible.

**Q7.** Why might one HTTP request not produce exactly one business counter increment?

*Answer:* Early failures before the handler, retries, multiple operations per request, async processing, or errors before the counter call. HTTP and business layers carry different semantics.

**Q8.** k6 targets 20 RPS yet the server reports 10 RPS. What should you check first?

*Answer:* Check k6 `dropped_iterations`, actual sent requests, host/network/proxy routing, and which targets/instances Prometheus scrapes before modifying metric configs.

**Q9.** Why is a `request_id` tag unsuitable for reconciling exact request counts?

*Answer:* Every request creates a new labelset, driving high cardinality and exporter/TSDB cost; use logs/traces for per-request tracing.

**Q10.** Does setting Grafana's refresh to 1s make Prometheus scrape every second?

*Answer:* No. Grafana refresh and query step are independent of `scrape_interval`; they do not generate new samples in the app.

## 24. Summary

- Load-test results and Prometheus match only when **traffic, scope, timestamps, units, and metric definitions** align.
- k6 measures on the client; Micrometer and Spring Boot Actuator measure inside the JVM; Prometheus scrapes snapshots to evaluate PromQL. Never assume every client request reaches HTTP server metrics.
- `http_reqs` differs from scheduled arrival rate, `dropped_iterations` differs from HTTP errors, and `up` differs from business health.
- `rate()` measures requests/s and `increase()` estimates windowed growth; both handle resets and interpolation. Compute `rate` on each individual counter **before aggregating**.
- Server HTTP 5xx error ratio (`status=~"5.."`) is not an exact mirror of `http_req_failed`.
- Mean server latency comes from `rate(_sum)/rate(_count)`. P95 requires an appropriate histogram; classic histograms compute via buckets and `histogram_quantile`, carrying interpolation error.
- Having an exact SLO-threshold bucket lets you measure the compliant fraction directly.
- Never treat a single k6 run as a production baseline; standardize warm-up, repeat runs, monitor load generator capacity, and document context.
- Put per-request details in logs/traces rather than adding user/request/order IDs or raw URLs as metric labels.

### Official References

- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator metrics, Prometheus endpoint, HTTP server observations.
- [Spring Boot — Application properties](https://docs.spring.io/spring-boot/appendix/application-properties/): histogram and SLO distribution settings.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): count/sum/totalTime and Timer behavior.
- [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histograms, percentiles, and aggregability.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, and extrapolation.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vectors, instant queries, and lookback.
- [k6 — Built-in metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/): `http_reqs`, `http_req_failed`, `http_req_duration`.
- [k6 — Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): arrival scheduling and VU limits.
- [k6 — Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/): unexecuted iterations and result interpretation.
