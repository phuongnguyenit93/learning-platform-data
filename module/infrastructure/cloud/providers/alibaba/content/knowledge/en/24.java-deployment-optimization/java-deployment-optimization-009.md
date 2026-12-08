# Latency Analysis and Distinguishing JVM Bottlenecks from Infrastructure Bottlenecks

## 1. Context and Learning Outcomes

In the **CLOUD_PROVIDERS_ALIBABA** module, learners deploy applications on Alibaba Cloud combining VPC, ECS, ACK, RDS/PolarDB databases, OSS, containers, monitoring, and cost control. In the **Java Deployment and Optimization** chapter, a recurring operational question is: *a Spring Boot API is responding slowly, but is the bottleneck inside the JVM, application code, networking, or downstream cloud services?*

Suppose the `orders-api` service runs on **Container Service for Kubernetes (ACK)**, receives HTTP requests via an **Application Load Balancer (ALB)**, reads from **ApsaraDB RDS/PolarDB**, and calls an external service over VPC/NAT Gateway. Following a traffic surge, `p99 latency` jumps from 400 ms to 2.5 seconds. Increasing `-Xmx`, adding Pods, or upsizing ECS nodes may achieve nothing if time is actually spent waiting on a HikariCP queue, SQL locks, DNS, TCP connections, or the client side.

This lesson enables learners to:

- Accurately define end-to-end latency, per-hop latency, queueing time, and `p50/p95/p99` percentiles.
- Combine **metrics, traces, logs, and profiling** to isolate a slow request rather than guessing from CPU or heap alone.
- Recognize signs of **GC pauses, CPU saturation/throttling, lock contention, thread pool exhaustion**, and allocation pressure in Java.
- Distinguish those symptoms from **ALB/Ingress, VPC networking, DNS/TLS, RDS/PolarDB, OSS, Redis, and external APIs**.
- Use observability on **Alibaba Cloud ARMS, Managed Service for Prometheus, CloudMonitor, and SLS** alongside JVM/ACK tools.
- Design an evidence-backed runbook with controlled experiments and acceptance criteria for latency tuning.

Examples focus on **Java 17/21, Spring Boot 3.x, ACK, and ALB**. Metric names can vary by Micrometer/OpenTelemetry exporter, Java agent version, and service edition; always verify actual metrics on your system before running sample queries verbatim.

## 2. Mapping the Request Path

Before analyzing, define **where the request starts and ends**. An HTTP request passes through multiple components, each seeing only part of the timeline:

```mermaid
flowchart LR
    C["User / client"] -->|"DNS, TCP/TLS, upload"| A["ALB / WAF"]
    A --> I["Ingress / Service on ACK"]
    I --> P["Spring Boot Pod"]
    P --> J["Thread pool, JVM, business code"]
    J --> H["HikariCP / DB client pool"]
    H --> DB["RDS / PolarDB"]
    J --> X["OSS / Redis / MQ / HTTP API"]
    DB --> J
    X --> J
    J --> P
    P --> I
    I --> A
    A -->|"download"| C
```

There are at least five distinct measurements:

| Measurement | Start → End | What Time It May Include |
| --- | --- | --- |
| **Client end-to-end latency** | Client prepares/sends request → receives complete response | DNS, connection setup, TLS, upload, ALB, backend, download, and client processing if included by the tool. |
| **ALB `request_time`** | ALB receives request → finishes sending response per log field definition | Request reading, routing, backend, response writing; excludes pre-ALB DNS/TLS setup costs. |
| **ALB `upstream_response_time`** | Time ALB spends interacting with the backend | Typically includes waiting for/receiving backend responses; not purely Java execution time. |
| **Server HTTP duration** | App HTTP server instrumentation receives → completes response | Runtime/app processing, potentially including servlets/filters/serialization; misses client DNS/TLS and pre-app queueing. |
| **Child span / dependency duration** | Java starts calling DB/Redis/HTTP client → call returns | May include connection pool wait, network, retries, reading response, and library overhead; not necessarily server execution time on the target. |

**Do not subtract trace time from ALB time and declare the difference exact "network latency."** Clocks, paths, streaming, buffering, retries, sampling, and span boundaries differ across tools. Subtraction provides a **signal to form hypotheses**, requiring further boundary measurement.

### 2.1. Where Does Time Go Inside a Transaction?

For a simple sequential request, total duration roughly equals non-overlapping phases: entering the app, Java execution, DB waiting, SQL query, and writing the response. However, if code calls two services **in parallel**, child spans **overlap**; the sum of child span durations can exceed the parent span. Identify the **critical path** (the chain dictating completion time) rather than summing every span.

Illustrative breakdown:

```text
Total client time:                 920 ms
  - pre-ALB / upload phase:         50 ms
  - time observed at ALB:          820 ms
       - hop to backend:            30 ms
       - Spring Boot HTTP server:  710 ms
            - DB pool wait:        340 ms
            - SQL execution:       220 ms
            - Java/serialization:  150 ms
       - remainder:                 80 ms
  - response download post-ALB:     50 ms

Numbers illustrate a hypothetical decomposition only;
in practice, define the exact clock boundaries for each tool.
```

If evidence proves **340 ms** went to HikariCP acquisition, optimizing the SQL query will not directly remove pool wait time; investigate why connections are held too long, request concurrency, and downstream limits.

## 3. Reading Percentiles, Load, and Queues Properly

### 3.1. `p50`, `p95`, and `p99`

For requests measured over a window:

- **`p50` (median):** roughly 50% of requests have latency no greater than this value.
- **`p95`:** roughly 95% of requests have latency no greater than this value; the remaining 5% form the slow tail.
- **`p99`:** roughly 99% of requests do not exceed this value; sensitive to rare glitches with major user impact.
- **Average (mean):** useful for broad tracking, yet masks tail latency. For instance, 99 requests at 100 ms plus 1 request at 10 seconds average ~199 ms even though the unluckiest user waited 10 seconds.

| Illustrative Metric | Off-Peak | Peak |
| --- | ---: | ---: |
| Requests/second | 120 | 400 |
| p50 | 75 ms | 95 ms |
| p95 | 180 ms | 900 ms |
| p99 | 350 ms | 2,500 ms |
| Error rate | 0.2% | 1.6% |

Here, **`p50` barely moves while `p99` surges**: investigate bursts, queues, retries, pool saturation, CPU quotas, or abnormally long queries. Also inspect **error rate**: a system failing fast with `503`s can display deceptively fast latency if looking only at response times.

Percentiles are not additive: `p95(A) + p95(B)` does not equal `p95(A+B)`. **Never compute "cluster-wide p95" by averaging per-Pod p95s**, since each Pod sees different traffic and distributions. Aggregate properly via mergeable histogram buckets or sample-weighted distribution math.

### 3.2. Little's Law and Queue Growth

By Little's Law in near-steady state: `L = λ × W`, where `L` is average concurrent requests in the system, `λ` is effective throughput (requests/second), and `W` is average residence time in the system (seconds). This relates **averages**, not `p99`.

Example: a service processing 200 req/s at 0.1 s average latency holds ~20 concurrent requests. If average latency climbs to 0.5 s at the same throughput, concurrency climbs to ~100; pools and thread queues can begin saturating.

**Sign of nearing max capacity:** sending more requests stops increasing throughput proportionally while queue depth and latency climb rapidly. Separate **JVM CPU saturation** from **I/O wait or downstream saturation**.

### 3.3. Defining SLOs and Latency Budgets

Sample SLO: `99% of GET /api/orders/{id} complete under 800 ms over 30 days, conditioned on valid successful outcomes`. Stage budgets serve as design targets, e.g.:

| Non-Overlapping Stage (Hypothetical) | Target |
| --- | ---: |
| Client ↔ edge, request read/write | 120 ms |
| ALB/Ingress and app queue wait | 60 ms |
| Java business code and serialization | 150 ms |
| DB pool wait + SQL + DB network | 350 ms |
| Variance and retry headroom | 120 ms |
| **Total design budget** | **800 ms** |

This budget guides prioritization, **not** a guarantee that every request equals the sum of columns. For parallel calls, budget along the critical path. Combine latency, availability, error rates, and true completion rates in SLOs.

## 4. Combining Four Evidence Sources

On Alibaba Cloud, combine the following services (depending on edition, agents, and configured permissions):

| Source | Appropriate Tool | What It Reveals | Limitations |
| --- | --- | --- | --- |
| **Application traces** | ARMS Application Monitoring / Trace Explorer or Managed Service for OpenTelemetry | Service-to-service paths, slow spans, errors, dependencies | Sampling, incomplete instrumentation, uninstrumented wait gaps. |
| **Application/JVM metrics** | Spring Boot Actuator + Micrometer; ARMS JVM Monitoring | HTTP latency histograms, GC pauses, heap, threads, CPU, executors | Metrics may lag or drop samples; names/labels depend on registry. |
| **ACK/Node metrics** | Managed Service for Prometheus, CloudMonitor | CPU quota/throttling, memory, restarts, Pod/Node health, network | High CPU% alone does not pinpoint the offending code. |
| **Edge/network logs** | ALB access logs in SLS, Ingress access logs, VPC/network telemetry | `request_time`, `upstream_response_time`, HTTP codes, backends | HTTP logs miss pre-HTTP handshakes; clocks may differ from spans. |
| **Database diagnostics** | RDS/PolarDB slow SQL, Performance Insight/DAS, DB metrics | SQL duration, locks, active sessions, DB CPU/I/O | Long client spans may stem from pool waits or network despite fast SQL. |
| **JVM profiling** | JFR, thread dumps, `jcmd`, async-profiler if organization-approved | Hot CPU methods, allocation pressure, locks, GC, thread states | Profiling adds overhead; control duration and sensitive data. |

**Four key signals:** metrics show *how the system changes over time*; traces show *which stages a specific request traversed*; logs give *contextual events/details*; profiling shows *which threads or methods burn CPU or block*. Any single signal rarely suffices to prove root cause.

### 4.1. Correlating a Request Across Layers

Standardize fields from app and infrastructure:

```json
{
  "timestamp": "2026-11-29T06:00:00Z",
  "service": "orders-api",
  "environment": "prod",
  "route": "/api/orders/{id}",
  "traceId": "bd807f8b730a4d5e9fbc23dfeaf37c10",
  "spanId": "c1a193e8d29140a7",
  "outcome": "success",
  "durationMs": 784,
  "pod": "orders-api-7fd9f-demo"
}
```

Values are illustrative. Propagate standard `traceparent` context across supporting services, standardize on UTC, and limit clock skew with NTP. Use the **route template** (`/api/orders/{id}`) for `route`, never `/api/orders/12345` as a metric label (extreme cardinality). Use `traceId` in logs/traces—**never put it in Prometheus labels**.

**Avoid logging full requests/responses, `Authorization` headers, session cookies, URLs containing tokens, or customer data** in log/trace attributes. APM agents may auto-capture SQL, URLs, or exceptions; verify data scrubbing rules before enabling in production.

If running both the ARMS Java agent **and** OpenTelemetry Java agent simultaneously, check for duplicate instrumentation/spans/metrics; normally pick one pipeline per organizational standard or configure an intentional bridge.

## 5. Enabling Latency Measurement in Spring Boot

### 5.1. Using Micrometer and Actuator

In Spring Boot with dependency management:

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

Sample configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: [100ms, 300ms, 800ms, 2s]
```

With Spring MVC/WebFlux and default Micrometer settings, the app exposes `http.server.requests` (rendered in Prometheus as `http_server_requests_seconds_bucket`). Under newer OpenTelemetry semantic conventions, duration is often named `http.server.request.duration`; **the two backends use distinct metric/bucket names**—do not copy PromQL across them blindly.

Never expose `/actuator/prometheus` publicly to the Internet; restrict access via Kubernetes Service/NetworkPolicy, IAM/proxies, mTLS, or platform controls. Histograms allow cross-Pod quantile aggregation at the cost of higher time-series cardinality and storage; tune SLO buckets realistically and avoid unbounded labels.

### 5.2. Sample PromQL for HTTP p95

When Prometheus scrapes **Micrometer classic histograms** for the HTTP server:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",
      uri="/api/orders/{id}"
    }[5m])
  )
)
```

Durations in this sample metric are in **seconds**. `histogram_quantile` estimates percentiles from buckets; accuracy depends on bucket boundaries and sample density. Filter on `application` only if your exporter attaches that label. For native histograms, OTLP, delta temporality, or differing metric names, adapt queries accordingly after checking exact series/labels in Prometheus.

Compute request rate and error rate separately:

```promql
# Requests/second (Micrometer metric example):
sum(rate(http_server_requests_seconds_count{
  application="orders-api"
}[5m]))

# Ratio of 5xx responses over total requests, aligned in time.
sum(rate(http_server_requests_seconds_count{
  application="orders-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api"
  }[5m])), 1e-9
)
```

When request volume is tiny, `p99` over 1–5 minute windows fluctuates wildly due to low sample counts. Inspect sample count/throughput, longer windows, and individual slow traces alongside it.

### 5.3. Timing a Business Operation with `Timer`

This example measures total time from calling JDBC until reading results; the metric includes **HikariCP connection borrow time**, driver network transfer, and SQL execution on RDS/PolarDB. It does **not** measure database execution alone:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Optional;

@Service
public class OrderStatusService {
    private final JdbcTemplate jdbc;
    private final MeterRegistry registry;

    public OrderStatusService(JdbcTemplate jdbc, MeterRegistry registry) {
        this.jdbc = jdbc;
        this.registry = registry;
    }

    public Optional<String> getStatus(long orderId) {
        Timer.Sample sample = Timer.start(registry);
        try {
            List<String> rows = jdbc.query(
                    "SELECT status FROM orders WHERE id = ?",
                    (rs, rowNum) -> rs.getString("status"),
                    orderId
            );
            return rows.stream().findFirst();
        } finally {
            sample.stop(Timer.builder("orders.db.lookup")
                    .description("JDBC call duration including client-side waits")
                    .tag("operation", "get_status")
                    .publishPercentileHistogram()
                    .register(registry));
        }
    }
}
```

`orderId` must never become a metric tag; use bounded tags like `operation`. To separate `pool wait` from `SQL server time`, pair **HikariCP pool metrics/observations**, JDBC client instrumentation, and DB-side slow SQL / Performance Insight. Never conclude "the DB is slow" solely because `orders.db.lookup` rose.

When ARMS or OpenTelemetry Java agents already auto-instrument JDBC/HTTP, avoid creating duplicate custom spans; add custom spans only at uninstrumented business boundaries.

## 6. Outside-In Latency Investigation Workflow

Start from what users observe and follow the evidence inward. Never change configurations before identifying which hop is slow:

```mermaid
flowchart TD
    A["p95/p99 spike or SLO breach"] --> B["Confirm time window, route, version, zone, QPS, and error rate"]
    B --> C{"Client slow,<br/>ALB slow too?"}
    C -->|ALB low| D["DNS/TLS/client/edge/upload/download<br/>or mismatched boundary"]
    C -->|ALB high| E{"ALB upstream<br/>response time high?"}
    E -->|No| F["ALB edge, request/response I/O,<br/>proxy/Ingress/network"]
    E -->|Yes| G{"Java server/span<br/>also high?"}
    G -->|Unclear / low| H["Ingress, backend queue, streaming,<br/>missing instrumentation"]
    G -->|Yes| I{"Child DB/API span<br/>on critical path?"}
    I -->|Yes| J["Pool wait, SQL/locks,<br/>network, external service"]
    I -->|No| K["GC, CPU throttling, hot code,<br/>thread contention, serialization"]
    J --> L["Compare dependency-side metrics"]
    K --> M["JFR, GC logs, threads, CPU"]
    D --> N["Re-measure and confirm hypothesis"]
    F --> N
    H --> N
    L --> N
    M --> N
```

### Step 1 — Isolate the Exact Window and Scope

Record **UTC timestamps**, API route, rollout version, region/zone, Pod/node, user segment (if permitted), HTTP status, QPS, payload sizes, cache state, and latency inflection time. Compare *before – during – after*.

- Slow across **all routes and all Pods**: suspect ALB, shared infra, database, DNS, saturation, or traffic surges.
- Slow on **one route**: inspect route code, route-specific SQL/external calls, or payload structure.
- Slow on **one Pod/node**: inspect cgroup throttling, node network/disk, restarts, GC, or version/config drift.
- Slow **after a deploy**: diff image/JDK, thread/DB pools, flags, endpoints, schemas, and traffic shifts; time correlation alone does not prove causation.
- Slow **during bursts**: inspect queue depth, retry amplification, connection creation, cold caches, and saturation.

### Step 2 — Inspect ALB/Ingress

Common ALB access log fields:

| Field | Unit | How to Read |
| --- | --- | --- |
| `request_time` | **seconds** | Time ALB served the HTTP request from receipt to response completion per log definition. |
| `upstream_response_time` | **seconds** | Time interacting with backend; high values point toward app/backend. |
| `read_request_time` | **milliseconds** | Time ALB spent reading the request; high implies slow client upload or huge body. |
| `write_response_time` | **milliseconds** | Time writing the response; high implies slow client download or huge response. |
| `upstream_status`, `status` | HTTP status | Compare backend error codes against edge-returned codes. |
| `upstream_addr` | IP:port | Isolate the specific backend instance. |

Exact definitions vary by log version/template; for example, ALB logs report `request_time` and `upstream_response_time` in seconds while `read_request_time` and `write_response_time` are in milliseconds. **Never compare 0.4 seconds directly against 400 while forgetting unit conversion.**

If `request_time=1.8s` and `upstream_response_time=1.5s`, investigate app/backend first. If `request_time=1.8s` while `upstream_response_time=0.1s`, check request/response transfer, clients, edge, ALB, or network before blaming the JVM. Differences **cannot be cleanly subtracted** into exact components due to timekeeping rules, streaming, retries, and keep-alive.

TCP/TLS failures before an HTTP request forms **generate no HTTP access log**; check client logs, ALB connection metrics, DNS/network, and TLS handshakes when requests vanish.

### Step 3 — Inspect Slow Traces in ARMS

In ARMS Application Monitoring, select the app/region and window, then filter **Trace Explorer** by route, service, status, duration, or instance. Compare several slow traces **alongside** normal traces on the same endpoint:

1. How long is the HTTP server parent span? Does it align with ALB slowness?
2. Which child span sits on the **critical path**? Is there a DB client, HTTP client, cache, message publish, serialization, or wait span?
3. Are there retries or N+1 repeated calls inside a single request?
4. Are there large uninstrumented gaps between spans? Gaps may be uninstrumented code, thread queueing, GC pauses, or broken async context—**do not guess a cause blindly**.
5. Which Pod/version/zone hosts the slow traces, and do that Pod's metrics correlate?

Traces are typically **sampled**: rare p99 spikes may vanish if sampling is sparse or drops slow paths. Consider controlled tail sampling or targeted rules while weighing storage costs and payload security; never generalize from a few biased traces.

### Step 4 — Correlate JVM with ACK Resources and Downstreams

Decision checkpoints:

- Does the JVM exhibit **GC pauses, CPU hot methods, lock contention, or thread starvation** matching the slow window?
- Does ACK show **CPU throttling, memory pressure, Pod restarts, or node network/disk saturation**?
- Does HikariCP show **pending connections**, or does the DB show **slow SQL, locks, or high active sessions**?
- Do external HTTP/OSS/Redis calls show **both client call duration and server-side latency** rising, or only client duration due to DNS/connect/pool/retries?

Only after forming a concrete hypothesis should you pull JFR, SQL plans, or packet captures.

## 7. JVM Bottleneck Signals and Verification Tools

### 7.1. Garbage Collection and Allocation Pressure

**Suggestive signs:** p99 spikes align with GC pauses or Full GCs; high post-GC heap occupancy, high allocation rates, heavy promotion, or GC CPU overhead. Stop-the-world pauses appear as gaps across spans when threads freeze.

**Checks:**

```bash
# At startup on HotSpot/JDK 17 or 21:
java -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags \
     -jar /app/app.jar

# If JDK tools exist in the image and JVM attach is permitted:
jcmd <java-pid> GC.heap_info
jcmd <java-pid> VM.flags
```

Ensure the log directory exists, is writable, rotates with retention, and cannot fill the disk. In containers, send GC logs to stdout for agent collection instead of local files. Correlate **pause durations and timestamps** with slow requests; seeing "heap at 80%" alone does not prove GC caused the latency.

Evidence-backed fixes: cut allocations, eliminate retention, review caches/batches, profile heap/JFR, and tune heap/collector within headroom; avoid raising `-Xmx` near container memory limits, which risks `OOMKilled`.

### 7.2. CPU Saturation and CPU Throttling

**Suggestive signs:** high process CPU, many runnable threads, rising p99 as throughput saturates; in ACK containers with `limits.cpu`, CFS throttling rises simultaneously. A JVM reporting `availableProcessors()=2` is not guaranteed 2 uninterrupted cores at every instant.

```bash
kubectl -n prod top pods -l app=orders-api --containers
kubectl -n prod describe pod <orders-api-pod>

# Cgroup v2; paths may vary by image/runtime:
kubectl -n prod exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/cpu.stat
kubectl -n prod exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/cpu.max
```

Sample PromQL if your exporter provides CFS metrics:

```promql
100 *
sum(rate(container_cpu_cfs_throttled_periods_total{
  namespace="prod",container="orders-api"
}[5m]))
/
clamp_min(
  sum(rate(container_cpu_cfs_periods_total{
    namespace="prod",container="orders-api"
  }[5m])), 1e-9
)
```

This yields the **percentage of throttled periods**, not % of lost CPU time. Also examine CPU usage, `container_cpu_cfs_throttled_seconds_total` (if exported), latency, and throughput. Some nodes/pipelines omit these series or use different quota mechanisms; verify against actual cgroups.

**Distinction:** high CPU from code/JIT/GC is a JVM hypothesis; CPU throttling is a container/infra quota limit that amplifies JVM execution times. Both can happen together. Raise CPU limits only after confirming the CPU consumer, headroom, and downstream impact.

### 7.3. Thread Contention, Executor Queues, and Blocked I/O

**Suggestive signs:** slow requests with low CPU; many threads `BLOCKED` or waiting on `java.util.concurrent`, HikariCP, HTTP client pools, or socket I/O. `WAITING` alone is normal for idle pool threads; inspect stacks, affected thread counts, duration, and queue depth.

```bash
# Capture multiple snapshots during the incident to see if threads progress:
jcmd <java-pid> Thread.print -l
```

Take **a few tightly spaced samples** per operational policy rather than flooding; thread dumps can reveal URLs, thread names, or sensitive details. Look for:

- `BLOCKED` on the same monitor: lock contention or overly broad `synchronized` blocks.
- Threads stuck in `SocketInputStream` / HTTP clients: slow external I/O or excessive timeouts.
- Threads waiting in `HikariPool.getConnection`: pool saturation, connection leaks, or long transactions.
- Growing task/executor queues: worker count/quota lagging workload.
- **Tomcat max workers** or blocked reactive event loops: requests queueing before handlers even start.

Do not label every `WAITING`/`TIMED_WAITING` a "deadlock." True deadlocks exhibit circular lock ownership cycles confirmed via thread dumps and JFR.

### 7.4. JFR for Hot Methods and Wait Times

In images with JDK tools and attach access:

```bash
# Capture 60s JFR in an authorized environment; path inside container.
jcmd <java-pid> JFR.start name=latency \
  settings=profile duration=60s \
  filename=/tmp/orders-latency.jfr
```

Open in JDK Mission Control / JFR tools to inspect **CPU samples, allocations, GC pauses, monitor contention, and socket I/O** per enabled events. `settings=profile` adds more overhead than `default`; evaluate impact and cap duration, especially in high-load production. JFR files can expose method names, exceptions, paths, URLs, and internal metadata—restrict read permissions and delete after analysis.

JFR observes inside the JVM; if the JVM is simply waiting on RDS/OSS responses, JFR shows waiting threads **without proving** RDS/OSS itself caused the delay. Measure the dependency directly.

## 8. Infrastructure and Dependency Bottleneck Signals

### 8.1. ALB, Ingress, Service, and VPC Networking

| Signal | Layer to Investigate | Additional Evidence |
| --- | --- | --- |
| Client slow, ALB `request_time` normal | Client/DNS/TLS/Internet or mismatched boundary | Client timings (DNS, connect, TLS, TTFB, download); redacted network HAR. |
| High ALB `request_time`, low `upstream_response_time` | Edge read/write, client upload/download, ALB/WAF, or routing | `read_request_time`/`write_response_time`, payload sizes, ALB status codes, retransmissions. |
| High ALB upstream, low/missing app trace spans | Ingress/proxy buffering, connection queues, missing instrumentation, sampling | Ingress access logs, Pod targets, request IDs, clock alignment, queue metrics. |
| Slowness isolated to one node/zone | Node network, ENI/CNI, CPU/disk/network contention | Node events/metrics, Pod placement, packet drops, retransmissions, node load. |
| First request unusually slow | Cold DNS/cache, TCP/TLS handshake, new pool connections | Client connect timing, DNS/CoreDNS, connection reuse, TLS handshakes. |
| Latency rises calling public endpoints from private net | NAT Gateway/egress path, routing, or quotas | Egress metrics, NAT port/conntrack usage, retries/timeouts, regional endpoints. |

**Optimize network paths:** prefer same-region VPC private endpoints for RDS/PolarDB, OSS, and supporting services where architecture permits; avoid blaming "cross-region latency" without RTT/trace proof. When using sidecars/service meshes, also measure proxy queues and mesh retries.

### 8.2. RDS/PolarDB and Connection Pools

A long `db.client` span alone does not prove SQL was slow. Distinguish:

| Case | Java-Side Signal | DB-Side Signal | Preliminary Conclusion |
| --- | --- | --- | --- |
| **High pool wait** | Hikari `pending`/acquire time climbs; `active` near `max` | SQL execution times look normal | App-side connection contention. |
| **Slow SQL / locks** | High JDBC duration; threads waiting in query execution | Slow logs, active sessions, lock waits, plans, high I/O/CPU | Focus on SQL, indexes, transactions, and DB load. |
| **Network / driver** | High JDBC duration; timeouts/resets/connect time climb | Low DB SQL time, normal DB throughput | Check TLS, DNS, VPC/routes, drivers, connection churn. |
| **Long-held transaction connections** | High active Hikari, rising pending | Sessions `idle-in-transaction` or prolonged locks | Audit code holding DB connections across HTTP/remote I/O or oversized transactions. |

**HikariCP** exposes `hikaricp.connections.active`, `hikaricp.connections.pending`, and `hikaricp.connections.timeout` via Micrometer (converted to Prometheus naming conventions). When pending rises, inspect hold times, Pod count × `maximumPoolSize`, and RDS/PolarDB session limits before enlarging pools—many Pods with oversized pools overwhelm the database.

For RDS for MySQL, inspect slow query logs/SQL analysis at your configured collection level; for PolarDB for MySQL, use **Diagnostics and Optimization → Slow SQL/Performance Insight** if enabled and authorized. *An empty slow log* does not prove the DB is innocent: thresholds skip fast high-frequency queries, lock contention may fall short, or clients may be stuck in pools/network.

### 8.3. Redis, OSS, Kafka/RabbitMQ, and External HTTP

- **Tair/Redis:** check client command latency, pool waits, server CPU/evictions, hot keys, and network RTT; surging cache misses can push load onto RDS and raise DB latency indirectly.
- **OSS:** separate DNS/connect/TLS, time-to-first-byte, transfer speed, retries, and payload sizes; use VPC private endpoints where suitable and match bucket regions.
- **Kafka/RabbitMQ:** for synchronous publish confirms, measure broker ack time; for async consumers, track **end-to-end event latency** from `occurredAt` to completion separately from HTTP latency. Watch Kafka consumer lag or RabbitMQ ready/unacked depth.
- **External HTTP:** monitor connection pools, timeouts, retry counts, and upstream latency; 3 sequential 300 ms HTTP calls add 900 ms even if no single call breaches its threshold.
- **DNS/TLS:** misconfigured DNS caches, slow resolvers, or constant connection churn elevate p99 at low JVM CPU; measure new-connection rates and reuse rather than just running `ping`.

For every dependency, ask: **is client call duration larger than server execution time?** If yes, that gap points to pools, network, serialization, retries, or instrumentation—never automatically blame the remote service.

## 9. Diagnostic Matrix: JVM vs. Infrastructure?

| Observed Pattern | Priority Hypothesis | Confirming Evidence Needed | Action Once Confirmed |
| --- | --- | --- | --- |
| High p99 + matching GC pauses | GC/allocation or heap pressure | GC logs/JFR, allocations, post-GC heap, cgroup memory | Cut allocations/retention; tune heap/GC with load tests. |
| High p99 + CPU near quota + throttling | CPU quota / CPU-bound code | `cpu.stat`, CPU profiles, process CPU, p99, throughput | Optimize hot paths, adjust concurrency, test CPU limit/replicas. |
| High p99 + low CPU + many `BLOCKED` | Lock contention / deadlock | Thread dumps / JFR monitor enter and lock owners | Shrink critical sections, fix lock ordering, tune concurrency. |
| High p99 + Hikari `pending` & `active≈max` | DB pool saturation | Acquire waits, TX duration, slow SQL, DB connections | Shorten transactions, tune SQL, resize pool within DB capacity. |
| Long Java DB span while SQL server is fast | Network / pool / driver | DB slow log, pool acquire waits, DNS/TLS/RTT | Fix client-side hop; avoid pointless DB upsizing. |
| High ALB `request_time`, low upstream | Client / ALB / edge / read-write | ALB read/write times, payload size, client network | Paginate/stream, shrink payloads, tune client timeouts. |
| Only one node/Pod slow | Isolated node or JVM instance | Pod/node placement, cgroups, GC, restarts, versions | Reschedule/inspect node; fix configuration drift. |
| Slow after release, CPU/GC unchanged | Code path, dependency, config | Rollout diff, before/after traces, SQL plans, configs | Controlled rollback and optimize regressing change. |
| p99 rises with flat QPS | Intermittent dependency/GC/network fault | Error spikes, traces, DB locks, node events | Isolate and remediate the affected hop. |
| QPS rises, throughput stalls, queues grow | Saturation / backpressure | Arrival vs. completion rate, queues, retry storms | Cap concurrency, shed load, scale only if downstream supports it. |

**Require at least two independent evidence sources for root cause** whenever possible—for example, JFR showing GC pauses aligning with app stalls **plus** GC/p99 metrics spiking together; or Hikari acquire waits rising **while** RDS SQL execution stays flat.

## 10. Case Study: Three Incidents with Identical Symptoms

### Case A — API Slow Due to JVM / CPU Throttling

**Context:** `GET /api/orders/{id}` p99 jumps from 300 ms to 1.6 s during traffic bursts. Both ALB `upstream_response_time` and server spans are high; DB spans stay ~25 ms. Pod has `limits.cpu: 500m`, and throttled periods spike.

**Evidence:** JFR shows JSON serialization/validation burning CPU; GC pauses are negligible; `cpu.stat` records heavy throttling. DB access is not on the slow path.

**Action:** optimize serialization, cap concurrency to match quota, and test raising the CPU limit from 500m to 1000m in staging while comparing p95/p99, throughput, and cost. Even if more CPU lowers p99, continue optimizing wasteful hot paths.

### Case B — API Slow Due to HikariCP Pool Contention

**Context:** p99 ~2 s; JDBC client traces ~1.5 s, yet RDS slow SQL shows no heavy queries. Hikari active stays pinned at 10/10 with heavy pending; a transaction calls an external API before releasing the connection.

**Evidence:** high acquire waits; RDS CPU has headroom and SQL execution is brief; thread dumps show requests blocked waiting to borrow connections.

**Action:** narrow transactions strictly to DB operations, never hold connections across HTTP calls, verify connections return cleanly, then size pools against total replicas and DB connection limits. Merely raising Hikari `connectionTimeout` only hides the symptom longer.

### Case C — Client Slow at ALB/Edge While JVM Is Healthy

**Context:** browsers report 2.2 s while Spring Boot server p95 stays ~120 ms. ALB `request_time` is high while `upstream_response_time` is ~100 ms; `read_request_time` or `write_response_time` spikes on large payloads and slow client links.

**Evidence:** ALB logs, client timings, and payload sizes all point to upload/download/edge bottlenecks. JVM GC and CPU remain normal.

**Action:** add pagination/streaming, appropriate compression, smaller payloads, and client timeouts; consider CDN for static assets. Never upsize heap or DB instances for this issue.

## 11. Practical Incident Runbook

Follow this sequence when p95/p99 or error rates breach SLOs:

1. **Capture incident scope:** UTC start/end times, region/zone, API route, error codes, p50/p95/p99, QPS, release version, and user impact.
2. **Validate measurements:** time windows, UTC/NTP alignment, seconds vs. milliseconds, exporters, missing metrics, sampling, route labels, warm-up, and sample counts. If ARMS shows no data, check the agent/traffic before assuming the system is fast.
3. **Compare client ↔ ALB ↔ application:** align ALB `request_time`/`upstream_response_time`, HTTP server traces, app metrics, and access logs for matching requests. Compare genuine slow traces against normal baseline traces.
4. **Trace the critical path:** break down Java time (CPU/GC/locks/queues) vs. dependencies (pools/network/SQL/APIs); note overlaps and retries.
5. **Correlate infrastructure:** Pod/node CPU, memory, restarts, throttling, Hikari pools, RDS/PolarDB slow SQL, ALB, network paths, and external dependencies over the exact same window.
6. **Form a falsifiable hypothesis:** e.g., "p99 rose due to Hikari pool waits while DB SQL execution stayed flat"; state which metric would disprove it.
7. **Test one small change in a controlled environment:** code fix, transaction scope, CPU limit, SQL index, or timeout—one variable at a time; never run disruptive load tests in production.
8. **Verify effectiveness:** compare before/after SLOs, p95/p99, error rates, throughput, and cost under matching load with rollout/canary/rollback; ensure bottlenecks did not merely shift to RDS/Redis/OSS.
9. **Complete the postmortem:** preserve charts, authorized trace IDs, applied changes, root cause, and preventive action items. Never paste secrets, personal payloads, or heap/JFR dumps into broad tickets.

### Quick ACK Inspection Commands

```bash
# Check Pod resource consumption and node placement.
kubectl -n prod get pods -l app=orders-api -o wide
kubectl -n prod top pods -l app=orders-api --containers

# Pod events, restarts/last termination reason, limits, and probes.
kubectl -n prod describe pod <orders-api-pod>

# Pre-restart logs if still retained by the runtime.
kubectl -n prod logs <orders-api-pod> -c orders-api --previous

# Cgroup v2: inspect CPU quota/throttling and current memory.
kubectl -n prod exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/cpu.stat
kubectl -n prod exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/memory.current
```

`/sys/fs/cgroup` examples assume cgroup v2; paths differ on cgroup v1. `kubectl top` requires an active Metrics Server/pipeline; missing metrics do not mean zero CPU or memory. Run `jcmd`/JFR only when Java binaries and attach permissions exist; never relax production security privileges solely for one ad-hoc command.

### Investigation Record Template

```text
Incident: orders-api high p99
UTC window: 2026-11-29 06:00–06:15
Route + version: GET /api/orders/{id}, build 1.8.3
Traffic: 420 req/s, error rate 1.4%
Client p99 / ALB p99 / App p99: ... / ... / ...
Trace samples (slow + normal): ...
ALB upstream vs request time: ...
JVM GC pause / CPU / threads: ...
ACK CPU throttle / memory / restarts: ...
DB pool acquisition / SQL server time: ...
Primary hypothesis + falsifying evidence: ...
Trial change + rollout + rollback: ...
Post-change results (same load/SLO): ...
```

## 12. Hands-On Verification Lab

Practice inside an **ACK test namespace/cluster** using a Java app and synthetic data. Use an approved load generator (k6, JMeter, or Gatling) plus Prometheus/ARMS or equivalent observability. Never induce faults or saturate production.

### Lab A — Measure p95/p99 and Attach Traces

1. Create a mock read endpoint `GET /api/orders/{id}`; enable Actuator histograms and traces tagged with `service.name` and route templates.
2. Run steady load for 2–5 minutes post-warm-up; record p50/p95/p99, throughput, error rate, and sample count.
3. Capture one slow trace and one normal trace on the same route/version. Diagram the critical path and mark overlapping spans.
4. Compute p95 from `http_server_requests_seconds_bucket` if using Micrometer Prometheus; explain why averaging per-Pod p95s is invalid.

### Lab B — Create a Controlled JVM Bottleneck

1. Run a bounded CPU-bound Java workload in test under `limits.cpu=500m` and then `1500m`, holding everything else constant.
2. Measure CPU usage, `cpu.stat`/throttling, p99, and throughput. Use a short JFR to inspect hot methods.
3. In a separate test, add bounded allocation pressure with GC logging; correlate GC pauses and latency rather than guessing from heap usage alone.
4. Document whether raising the CPU quota cut throttling at the expense of higher vCPU cost.

### Lab C — Create a Dependency and Queue Bottleneck

1. Add a **mock** dependency with a fixed 400 ms delay or use an isolated test DB with an intentionally slow query; never slow down production RDS.
2. Raise concurrency until pools/worker queues build pending waits; monitor p99, throughput, and Hikari acquisition wait.
3. Compare client span duration against known mock server execution time; isolate pool wait and network/serialization overhead.
4. Test capping concurrency, shrinking transaction scopes, and speeding up the dependency before enlarging pools.

### Lab D — Separate ALB/Client from the JVM

1. Route traffic through a test ALB with access logs and app metrics enabled.
2. Send small requests vs. large-body/large-response requests over a bandwidth-throttled test client; record client time, ALB `request_time`/`upstream_response_time`, and app duration.
3. Compare identical response sizes across different client link speeds; if ALB/client latency climbs while server spans stay flat, explain which stage grew.
4. Design payload reduction, caching, or compression improvements and re-measure.

### Acceptance Criteria

- [ ] Clearly distinguish client, ALB, app, and dependency boundaries, reading log units accurately.
- [ ] Capture latency histograms, QPS, and error rates by route template without mixing p99 and averages.
- [ ] Provide slow and control traces, mapping the critical path and overlapping spans.
- [ ] Distinguish GC/CPU/threads from cgroup CPU throttling and app-level queues.
- [ ] Separate pool wait from SQL execution time and network/dependency latency.
- [ ] Support the primary hypothesis with at least two independent sources while noting unruled alternatives.
- [ ] Present before/after measurements under matching load plus a rollback plan, with zero leaked credentials or sensitive payloads.

## 13. Self-Check Questions

1. Why is a tiny p50 increase paired with a sharp p99 spike an important warning? Why cannot you average p99 across two Pods for system-wide p99?
2. If the client measures 2 s, ALB `request_time` is 1.8 s, and `upstream_response_time` is only 0.1 s, which layers do you inspect first?
3. A JDBC span takes 1.5 s while RDS executes the SQL in 30 ms. Name three causes other than "the DB server is slow."
4. Can you conclude GC causes high p99 merely because heap usage is 90%? What evidence is needed?
5. When the node still has idle CPU yet a Pod hits CFS throttling, why can latency still spike?
6. Does `Thread.State.WAITING` alone prove a deadlock or thread leak? What else must you check?
7. Why can the sum of child span durations exceed parent duration in a completely valid trace?
8. When Hikari `pending` rises, why can raising `maximumPoolSize` on all Pods slow RDS down further?
9. If ARMS shows no trace during a slow request window, can you conclude the request never happened? Give three reasons data might be missing.
10. Why can increasing retry counts worsen p99 and amplify downstream overload?

## 14. References

Always verify against your active **ACK/ARMS/Java agent, Spring Boot, and service editions**:

1. [Alibaba Cloud ARMS — Application Monitoring overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/) — topology, JVM, slow transactions, SQL analysis, and profiling.
2. [Alibaba Cloud ARMS — Trace Explorer](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/call-chain-analysis) — querying and analyzing slow/failed traces.
3. [Alibaba Cloud ARMS — Troubleshoot Java application reporting gaps on ACK](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/guide-for-troubleshooting-java-applications-accessing-arms-without-data-in-ack-environment) — agents, instrumentation, and missing-data diagnostics.
4. [Alibaba Cloud ALB — Access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs) — `request_time`, `upstream_response_time`, `read_request_time`, and network fields.
5. [Alibaba Cloud ACK — Monitoring overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/monitoring-management/) — CloudMonitor / Managed Service for Prometheus and container infrastructure.
6. [Alibaba Cloud ACK — Best practices for container observability](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/observability-best-practices) — metrics, logs, and traces from nodes to apps.
7. [Alibaba Cloud PolarDB for MySQL — Slow SQL query](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/slow-sql-query) — slow logs, query insights, and SQL bottlenecks.
8. [Alibaba Cloud RDS for MySQL — Slow log collection policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-collection-policy-for-slow-logs-in-rds) — slow query collection limits and behavior.
9. [Spring Boot — Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — HTTP server metrics and histogram/percentile configuration.
10. [OpenTelemetry — Semantic conventions for HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) — `http.server.request.duration` and `http.client.request.duration`.
11. [Oracle JDK 21 — Troubleshooting Tools](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html) — `jcmd`, thread dumps, JFR, and JVM diagnostics.
12. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — `histogram_quantile`, quantiles, and aggregation.
