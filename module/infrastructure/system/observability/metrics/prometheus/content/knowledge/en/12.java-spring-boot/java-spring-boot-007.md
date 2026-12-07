# Reading HTTP, Database Connection Pool, and Application Thread Pool Metrics

## 1. The Problem: Is a Spring Boot App Slow Because of HTTP, the Database, or Threads?

A Java/Spring Boot checkout service shows symptoms: HTTP p95 rises, occasional HTTP 5xx errors appear, yet host CPU remains low. Operators must answer: is incoming request volume surging, is the JDBC connection pool exhausted, or are HTTP/async worker threads busy? Looking at a single CPU chart makes localization hard.

Spring Boot provides **Actuator** and integrates **Micrometer** to export metrics by subsystem. Prometheus scrapes `/actuator/prometheus` and stores the time series; PromQL combines metrics to form hypotheses, Grafana visualizes correlations, and alerting rules fire when thresholds are breached.

~~~mermaid
flowchart LR
    U["HTTP client"] --> A["Spring Boot / Tomcat"]
    A --> H["HTTP request timing"]
    A --> J["HikariCP connection pool"]
    J --> PG[("PostgreSQL")]
    A --> TH["JVM threads / Tomcat worker pool / async executor"]
    H --> ACT["Actuator + Micrometer registry"]
    J --> ACT
    TH --> ACT
    P["Prometheus scraper"] -->|"GET /actuator/prometheus"| ACT
    ACT -->|"Exposition: samples + labels"| P
    P --> T[("TSDB")]
    T --> Q["PromQL / recording / alerting"]
    Q --> G["Grafana"]
~~~

This lesson belongs to the **Java and Spring Boot** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Building on scraping, discovery/relabeling, and metric design, the goal here is to **read metric semantics accurately**, spot patterns linking HTTP, database connections, and thread pools, and avoid confusing Counters with Gauges, scrape failures with app errors, or using unbounded-cardinality labels.

After this lesson, you will be able to:

1. Enable and verify Spring Boot Actuator + the Micrometer Prometheus registry.
2. Query HTTP request rate, 5xx error ratio, and p95 latency using Counters/Histograms.
3. Read **HikariCP** Gauges—active, idle, pending, max—plus the timeout Counter.
4. Distinguish **JVM thread states**, **Tomcat worker threads**, and **application async executors**.
5. Combine all three metric groups to investigate slow HTTP, connection pool saturation, and thread starvation.
6. Build a Spring Boot + PostgreSQL + Prometheus lab with sample dashboards and alerts while enforcing security and cardinality controls.

## 2. Where Do the Actual Metric Names Come From?

Code/Micrometer names normally use dots; when exported to Prometheus, they are converted per Prometheus conventions, often with unit suffixes appended.

| Group | Common Micrometer/Spring Name | Common Prometheus Name | Data Type to Understand |
| --- | --- | --- | --- |
| HTTP server | `http.server.requests` | `http_server_requests_seconds_count`, `_sum`, and `_bucket` when histogram enabled | Timer expressed as count, total duration, buckets |
| HikariCP | `hikaricp.connections.active` | `hikaricp_connections_active` | Gauge: connections currently leased |
| HikariCP | `hikaricp.connections.idle` | `hikaricp_connections_idle` | Gauge: idle connections |
| HikariCP | `hikaricp.connections.pending` | `hikaricp_connections_pending` | Gauge: threads waiting for a connection |
| HikariCP | `hikaricp.connections.max` | `hikaricp_connections_max` | Gauge: pool limit |
| HikariCP | `hikaricp.connections.timeout` | `hikaricp_connections_timeout_total` | Counter: timeouts while waiting for a connection |
| JVM | `jvm.threads.live` | `jvm_threads_live_threads` | Gauge: live Java threads |
| JVM | `jvm.threads.states` | `jvm_threads_states_threads` | Gauge broken down by thread state |
| Tomcat | `tomcat.threads.busy` | `tomcat_threads_busy_threads` | Gauge: busy worker threads |
| Tomcat | `tomcat.threads.config.max` | `tomcat_threads_config_max_threads` | Gauge: configured thread limit |
| Executor | `executor.active`, `executor.queued` | Often `executor_active_threads`, `executor_queued_tasks` | Gauge per executor bean/registry |

**Important version note:** metric sets, tag names, and exporter conventions vary across Spring Boot, Micrometer, HikariCP, servlet containers, and configurations. Not every app emits every series in this table. For example, Tomcat metrics require using Tomcat with its components enabled/registered; executor metrics appear only if executors are instrumented/bound to the registry. Always use **`/actuator/prometheus` to verify exact Prometheus names** and `/actuator/metrics` for Micrometer meter names when permitted.

### 2.1. Distinguishing Timer, Counter, and Gauge

- **Timer** records event counts and processing duration. Prometheus exposition typically provides `_count` (total observations), `_sum` (total seconds), and `_bucket{le="..."}` when histograms are enabled.
- **Counter** only increases (aside from process restarts); read rate with `rate()` or window growth with `increase()`.
- **Gauge** can rise and fall; use instantaneous values or functions like `avg_over_time()` and `max_over_time()`. **Never apply `rate()` to a Gauge just to get a rate-like chart.**

For example, `http_server_requests_seconds_count` is a timer count suited for `rate()`; `hikaricp_connections_active` is a Gauge tracking active connections, suited for current level or saturation ratio against `hikaricp_connections_max`.

## 3. Enabling HTTP Metrics with Actuator and the Prometheus Registry

### 3.1. Maven Dependencies for Spring Boot 3.x

A typical Spring Boot MVC application needs:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Actuator provides operational endpoints and Micrometer collects meters. `micrometer-registry-prometheus` exports metrics in Prometheus format. JDBC starters/drivers are required to observe datasources/HikariCP. If the app uses R2DBC or another connection pool, **do not assume HikariCP semantics** apply.

### 3.2. Actuator Configuration in `application.yml`

~~~yaml
server:
  port: 8080
  tomcat:
    mbeanregistry:
      enabled: true

spring:
  application:
    name: checkout-service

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
      application: checkout-service
    distribution:
      percentiles-histogram:
        http.server.requests: true
  prometheus:
    metrics:
      export:
        enabled: true
~~~

**What each setting does:**

- `management.endpoints.web.exposure.include` enables HTTP access to the listed endpoints. Spring Boot does not expose all Actuator endpoints by default.
- `/actuator/health` is the application health endpoint; it is not `/actuator/prometheus`.
- `/actuator/prometheus` exports **all registered meters supported by the Prometheus exporter** at scrape time.
- `management.metrics.tags.application` adds common tag `application="checkout-service"` for grouping without relying on dynamic hostnames.
- `management.metrics.distribution.percentiles-histogram.http.server.requests=true` enables histograms on the HTTP meter so buckets exist for p95 via `histogram_quantile()`.
- `server.tomcat.mbeanregistry.enabled=true` exposes Tomcat MBeans/metrics on compatible Spring Boot/Tomcat versions; it has no effect on WebFlux/Netty or other servers.

**Safety:** never expose `/actuator/**` to the public Internet. Restrict metrics, health, and APIs to Prometheus and authorized operators using a separate management port, ingress/reverse proxy, and Spring Security as appropriate. Metrics can reveal service names, routes, thread counts, pool sizes, and deployment metadata.

### 3.3. Checking Directly on the Application

Once Spring Boot starts:

~~~bash
curl -i http://127.0.0.1:8080/actuator/health
curl -fsS http://127.0.0.1:8080/actuator/prometheus
~~~

`/actuator/prometheus` output should contain lines like:

~~~text
# TYPE jvm_threads_live_threads gauge
jvm_threads_live_threads{application="checkout-service"} 23.0

# TYPE http_server_requests_seconds_count counter
http_server_requests_seconds_count{application="checkout-service",method="GET",status="200",uri="/api/orders/{id}",outcome="SUCCESS"} 42.0
~~~

This is an **illustrative example** of common labels; real output may include other labels and values. For a route's HTTP metric to appear, **at least one request must hit that route**. With histograms enabled, the exporter typically emits `http_server_requests_seconds_bucket` as well.

Cross-check meter names via:

~~~bash
curl -fsS http://127.0.0.1:8080/actuator/metrics/http.server.requests
curl -fsS http://127.0.0.1:8080/actuator/metrics/hikaricp.connections.active
~~~

**Run those two commands only if the `metrics` endpoint is exposed** (it is not included in the HTTP exposure list in the YAML above). When temporarily troubleshooting, add `metrics` to the allowlist under strict network/auth controls rather than opening every endpoint just to inspect one meter. Even without `metrics` exposed over HTTP, `/actuator/prometheus` shows exported names.

## 4. Reading HTTP Request Rate, Errors, and Latency

### 4.1. Common HTTP Labels

Micrometer HTTP server observations typically attach these dimensions:

| Label | Example | Meaning |
| --- | --- | --- |
| `method` | `GET`, `POST` | HTTP method |
| `uri` | `/api/orders/{id}`, `/api/checkout` | **Route template**, not per-request URL |
| `status` | `200`, `404`, `500` | HTTP response status |
| `outcome` | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR` | Outcome classification |
| `exception` or error label | Framework/version dependent | Grouped error info; values must stay bounded |
| `application`, `service`, `instance` | From common tags or target labels | Application/infrastructure context |

Never build `uri` from raw paths like `/api/orders/123456` or full URLs with `?access_token=...`. Frameworks provide the matched-route template, keeping cardinality low and avoiding leaking order/user IDs. Unmatched 404 requests may map to a special group such as `NOT_FOUND`, depending on version and filters.

### 4.2. Request Rate per Second

~~~promql
# Total requests/second per instance.
sum by (instance) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)

# RPS by route and method.
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)
~~~

`http_server_requests_seconds_count` counts cumulative observations per label set. `rate(...[5m])` handles Counter resets and estimates requests/second. Across multiple replicas, **compute `rate()` per series before calling `sum()`**.

### 4.3. 5xx Error Ratio

~~~promql
# 5xx error RPS.
sum by (service) (
  rate(http_server_requests_seconds_count{
    job="spring-boot",
    status=~"5.."
  }[5m])
)

# Total service RPS.
sum by (service) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)
~~~

The 5xx error ratio is `RPS_5xx / RPS_total` when the denominator exceeds 0. A service-level expression can be written as:

~~~promql
(
  sum by (service) (
    rate(http_server_requests_seconds_count{job="spring-boot",status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
    )
  )
)
/
clamp_min(
  sum by (service) (
    rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
  ),
  1e-9
)
~~~

The `or on(service) 0 * ...` clause retains a **0-error** series when no 5xx series exist, preventing an empty query result simply because zero errors occurred. `clamp_min` prevents division by zero; under very low traffic, ratios can be noisy, so alerts should enforce a **minimum traffic threshold**.

### 4.4. Mean Latency and p95

When the Timer exports count and sum:

~~~promql
# Mean latency per request, in seconds.
sum by (service) (
  rate(http_server_requests_seconds_sum{job="spring-boot"}[5m])
)
/
clamp_min(
  sum by (service) (
    rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
  ),
  1e-9
)
~~~

When histogram buckets are enabled as in Section 3:

~~~promql
# P95 latency by route template, in seconds.
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{job="spring-boot"}[5m])
  )
)
~~~

`histogram_quantile()` on classic histograms requires retaining `le` after aggregation. Do not write `sum by (uri)` inside, or bucket boundaries disappear. Missing buckets may mean histograms are disabled, no samples occurred yet, the meter name differs, or export settings changed. **You cannot compute true p95 from the mean `_sum / _count`.**

Aggregating p95 across multiple replicas by summing **bucket rates before computing the quantile** is far more statistically sound than averaging per-replica p95s. If the app switches to native histograms on compatible versions, PromQL syntax differs; do not assume every deployment emits classic `_bucket` series.

## 5. Reading JDBC/HikariCP Connection Pool State

### 5.1. Why Can an App Be Slow Even When the Database Is UP?

A service may connect to PostgreSQL fine, yet its pool caps concurrency at 4 connections. When 20 concurrent HTTP requests need SQL queries, only 4 can lease connections; the rest wait. If waiting exceeds `connectionTimeout`, the app throws a connection-acquisition exception and returns 5xx.

~~~mermaid
flowchart LR
    R["Concurrent HTTP requests"] --> T["Tomcat worker threads"]
    T --> W{"HikariCP: free connection?"}
    W -->|Yes| DB[("PostgreSQL")]
    W -->|No| P["Pending: waiting for connection"]
    P -->|Connection returned| DB
    P -->|connectionTimeout exceeded| E["SQLException / 5xx"]
    DB --> RE["Connection returned to pool"]
    RE --> W
~~~

HikariCP is Spring Boot's default JDBC pool, but it is **neither** the JDBC driver nor the database. It manages leasing/returning physical connections and enforces limits. Its metrics measure the **client-side connection pool**, not database-side stats like sessions, lock waits, slow queries, or replication lag.

### 5.2. Key Gauges

| Common Prometheus Metric | Meaning | How to Read |
| --- | --- | --- |
| `hikaricp_connections_active` | Connections currently leased by the app | Rises as requests/transactions hold connections |
| `hikaricp_connections_idle` | Open connections currently idle | Persistently low while active nears max suggests capacity shortage |
| `hikaricp_connections_pending` | Threads **waiting to acquire a connection** | Sustained values > 0 indicate contention |
| `hikaricp_connections_max` | `maximumPoolSize` limit | Denominator for saturation calculations |
| `hikaricp_connections_min` | Configured minimum idle connections maintained | Does not equal current idle count |
| `hikaricp_connections` | Total connections in the pool | Normally `active + idle` at a given instant |
| `hikaricp_connections_timeout_total` | Connection acquisition timeout count | Counter; use `rate()` or `increase()` |

Metrics may carry `pool` (HikariCP pool name), `application`, `instance`, and discovery labels. Exact metric sets, labels, and names vary by version. **Verify exact series at `/actuator/prometheus`** before adopting examples into production.

### 5.3. Reading Individual Quantities

~~~promql
# Active connections per pool/instance.
hikaricp_connections_active{job="spring-boot"}

# Threads waiting for a connection, not necessarily running SQL queries.
hikaricp_connections_pending{job="spring-boot"}

# Pool utilization percentage.
100 *
hikaricp_connections_active{job="spring-boot"}
/
clamp_min(
  hikaricp_connections_max{job="spring-boot"},
  1
)

# Connection timeouts per second.
sum by (service, pool) (
  rate(hikaricp_connections_timeout_total{job="spring-boot"}[5m])
)
~~~

The active/max vector division assumes both metrics share matching labels for one-to-one pairing. If registry rules alter labels, align them or apply explicit vector matching; **do not blindly `sum()` across distinct pools**.

### 5.4. What Hypotheses Does a Pool State Suggest?

| Observation | Hypothesis | Additional Checks |
| --- | --- | --- |
| `active ≈ max`, `idle ≈ 0`, `pending` rising | Pool saturation; requests hold connections long or pool is too small | SQL latency, transaction length, DB locks, thread states |
| `pending` rising and `timeouts_total` rising | Requests timed out waiting for a connection | Hikari logs, SQL latency, `connectionTimeout`, HTTP 5xx |
| `active` low, `idle` high, yet HTTP p95 high | Bottleneck likely outside DB pool | Tomcat/async threads, downstream HTTP, GC, request logic |
| `active` high yet DB CPU low | Possible lock waits, network latency, or long-open transactions | PostgreSQL activity/locks, tracing, SQL timings |
| Raising `max` increases DB errors | Enlarging pool may overload the database | DB `max_connections`, CPU, memory, waits, connection churn |

**Do not automatically raise `maximumPoolSize` whenever pending appears.** Enlarging the pool merely shifts pressure onto the database if queries are slow or locked; often the real fix is optimizing SQL, shortening transactions, capping concurrency, setting sensible timeouts, or isolating workloads.

### 5.5. HikariCP Metrics vs. Database Exporter Metrics

HikariCP measures the Java client side: connections **managed by the pool**, pending threads, timeouts. A PostgreSQL exporter measures the server side: sessions, transaction rate, deadlocks, disk, and database activity. Connection counts reported by Hikari do not necessarily match total `pg_stat_activity` because databases serve multiple clients and pools.

During investigations, inspect **both sides**: Hikari active/pending from Spring Boot and database sessions/lock waits from PostgreSQL (if a suitable exporter is deployed). A single metric alone is insufficient to blame the database.

## 6. JVM Threads, Tomcat Worker Threads, and Async Executors

### 6.1. JVM Thread Metrics: Overall View

The Micrometer JVM binder can provide:

~~~promql
# Live JVM threads.
jvm_threads_live_threads{job="spring-boot"}

# Daemon threads.
jvm_threads_daemon_threads{job="spring-boot"}

# Threads broken down by state.
jvm_threads_states_threads{job="spring-boot"}

# Blocked threads (when the state label exports as in this example).
jvm_threads_states_threads{job="spring-boot",state="blocked"}
~~~

States corresponding to `java.lang.Thread.State` typically include:

| State | Basic Java Meaning | Troubleshooting Interpretation |
| --- | --- | --- |
| `RUNNABLE` | Executing or ready to execute in the JVM | Does not mean all runnable threads are maxing CPU |
| `BLOCKED` | Waiting for a monitor lock to enter a `synchronized` block | Rising count may indicate lock contention |
| `WAITING` | Waiting indefinitely for a condition/signal | Common in idle worker pools |
| `TIMED_WAITING` | Waiting with a timeout | Sleep, timeout, wait, or scheduler |
| `NEW`, `TERMINATED` | Not yet started / already finished | Not actively processing requests |

Exported `state` label values may be lowercase/normalized. Run an unfiltered query before locking in selectors. **Many threads in `WAITING` do not automatically mean deadlock**: healthy thread pools normally keep idle threads waiting for work.

JVM-level metrics track **all threads in the entire JVM**—GC, schedulers, web server, JDBC background tasks, and libraries. They **do not directly reveal** whether the Tomcat worker pool is saturated or an `@Async` executor queue is full.

### 6.2. Tomcat Worker Threads: Request Acceptance and Processing Capacity

For Spring Boot MVC running embedded Tomcat with MBeans/metrics enabled, you may see:

~~~promql
# Busy Tomcat worker threads.
tomcat_threads_busy_threads{job="spring-boot"}

# Current total Tomcat worker threads.
tomcat_threads_current_threads{job="spring-boot"}

# Configured worker thread limit.
tomcat_threads_config_max_threads{job="spring-boot"}
~~~

If these names/labels are absent, verify the app actually runs **Tomcat**, `server.tomcat.mbeanregistry.enabled` applies to your Boot version, and the meters are registered. Never assume all web servers share metric names: Jetty, Undertow, and Netty/WebFlux use different metrics.

Signs of Tomcat worker exhaustion:

- `tomcat_threads_busy_threads` hugs `tomcat_threads_config_max_threads` for several minutes.
- HTTP latency climbs or requests queue at the connector/proxy.
- Concurrent requests block on DB connections, locks, or downstream network calls.

However, **high busy threads do not automatically imply high CPU**. Workers may be blocked on I/O; correlate with Hikari pending and thread dumps/traces under proper access controls.

### 6.3. Executors for `@Async`, Scheduled Jobs, and Background Tasks

Applications may use dedicated `ThreadPoolTaskExecutor` beans for background work. Micrometer can record `executor.active`, `executor.pool.size`, `executor.queued`, and related meters when the executor is bound to the registry.

Example configuration for a dedicated pool (demo only):

~~~java
@Configuration
@EnableAsync
public class AsyncPoolConfig {
    @Bean("batchExecutor")
    public ThreadPoolTaskExecutor batchExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(25);
        executor.setThreadNamePrefix("batch-");
        executor.initialize();
        return executor;
    }
}
~~~

This snippet requires the corresponding Spring Framework imports (`Configuration`, `Bean`, `EnableAsync`, `ThreadPoolTaskExecutor`). In production, design shutdown policies, exception handling, bounded queues, backpressure, and task cancellation—never configure unbounded queues carelessly.

Meters may export as `executor_active_threads`, `executor_queued_tasks`, and `executor_pool_size_threads` with an executor-identifying label **if** Spring Boot/Micrometer actually binds that bean. Custom unmanaged executors require explicit binder/instrumentation registration. Never substitute `jvm_threads_live_threads` for executor gauges.

| Thread Metric Source | What It Shows | What It Does Not Show |
| --- | --- | --- |
| JVM thread states | Total thread count and states | Individual executor task queues |
| Tomcat worker pool | Threads serving the HTTP connector | Database lock waits or batch executors |
| Async executor | Active workers, queued tasks, pool size | Live HTTP request count or all JVM threads |

### 6.4. Thread Groups Should Not Have Unbounded Label Cardinality

To slice by thread group, use a **bounded set of executor names** such as `http-worker`, `batch`, or `scheduler`, rather than dynamic `thread_id` or per-thread `thread_name` labels. Thread names change over time and churn series; per-thread inspection belongs in secured profiling or thread dumps rather than long-term time series.

## 7. Combining All Three Metric Groups to Pinpoint Bottlenecks

### 7.1. Signal Correlation Matrix

| HTTP | HikariCP | Thread Pool | Likely Area to Investigate |
| --- | --- | --- | --- |
| p95 up, 5xx up | Active near max, pending & timeouts up | Tomcat busy up | Requests stalled waiting for DB connections; check SQL/locks/pool |
| p95 up yet DB metrics normal | Pending low, idle plentiful | Tomcat busy near max | HTTP worker saturation, blocking code, or other downstream calls |
| RPS spikes suddenly | Pending rises with traffic | Busy up, queue up | Load exceeded serving capacity; examine capacity/backpressure |
| RPS low yet p95 high | Active low | Executor queue growing | Background tasks competing for resources or stuck workers |
| 5xx up, p95 barely rises | Hikari timeouts low | Threads normal | Logic errors, validation failures, or fast-failing downstream |
| Scrape `up=0` | Hikari series stop updating | JVM threads stop updating | Network/Actuator/Prometheus issue; **insufficient proof** the app crashed |

These rows are **hypotheses**, not automated verdicts. Confirm using app logs, traces, database metrics, JVM GC/CPU, thread dumps, and real user reachability.

### 7.2. Example Timeline

~~~text
12:00:00  RPS = 40/s; p95 = 120ms; Hikari active=2/8, pending=0
12:02:00  RPS = 70/s; p95 = 350ms; Hikari active=8/8, pending=5
12:04:00  RPS = 72/s; p95 = 1.5s; Hikari active=8/8, pending=18
12:05:00  5xx rises; Hikari connection timeouts rise
~~~

These numbers illustrate chart reading. Next steps: check database locks, query latency, connection hold time/usage, long transactions holding connections, and concurrency. Do not conclude `maximumPoolSize` needs raising before measuring what the database is actually doing.

### 7.3. Distinguishing Target `up` from Application Health

`up{job="spring-boot"} = 1` only means Prometheus successfully scraped `/actuator/prometheus` on the latest attempt. It does **not** prove the database is reachable, business endpoints return HTTP 2xx, or thread pools have capacity.

Conversely, `up=0` can stem from a wrong scrape path, network policy, TLS/auth error, or timeout. Even when Actuator health reports `DOWN` due to a failed datasource, the metrics endpoint may still respond depending on app config. Monitor multiple indicators rather than relying on one metric.

## 8. Self-Contained Lab: Spring Boot MVC + PostgreSQL + Prometheus

This lab uses Spring Boot 3.x, Java 17+, Maven, PostgreSQL, and Docker Compose. The goal is generating HTTP traffic, holding JDBC connections briefly to observe Hikari pending, and comparing against JVM/Tomcat threads. **Credentials and data are strictly for an isolated lab**—never use them in production.

The files below are meant to be created **in a separate lab directory**. This lesson does not require adding auxiliary files to the documentation repository.

### 8.1. Sample Project Layout

~~~text
spring-metrics-lab/
├── pom.xml
├── Dockerfile
├── compose.yaml
├── prometheus.yml
└── src/main/
    ├── java/com/example/metrics/
    │   ├── MetricsDemoApplication.java
    │   └── DemoController.java
    └── resources/
        └── application.yml
~~~

### 8.2. `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>spring-metrics-lab</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
      <groupId>io.micrometer</groupId>
      <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
      <groupId>org.postgresql</groupId>
      <artifactId>postgresql</artifactId>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Version `3.5.0` is an **illustrative Spring Boot 3 milestone**, not a claim of the latest release. In real operations, pick a supported, tested patch version and verify Micrometer/exporter metric names on that version.

### 8.3. `MetricsDemoApplication.java`

~~~java
package com.example.metrics;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MetricsDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(MetricsDemoApplication.class, args);
    }
}
~~~

### 8.4. `DemoController.java`

~~~java
package com.example.metrics;

import java.sql.Statement;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class DemoController {
    private final JdbcTemplate jdbc;

    public DemoController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/orders/{id}")
    public Map<String, Object> order(@PathVariable long id) {
        Integer probe = jdbc.queryForObject("select 1", Integer.class);
        return Map.of("id", id, "databaseProbe", probe);
    }

    @GetMapping("/api/slow")
    public Map<String, Object> slow(@RequestParam(defaultValue = "300") long ms)
            throws InterruptedException {
        long boundedMs = Math.max(0, Math.min(ms, 1000));
        Thread.sleep(boundedMs); // Only for observing worker blocking in the lab.
        return Map.of("sleptMs", boundedMs);
    }

    @GetMapping("/api/error")
    public void error() {
        throw new ResponseStatusException(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Simulated service error for metrics lab"
        );
    }

    @GetMapping("/api/hold-db")
    public String holdDatabaseConnection() {
        return jdbc.execute((ConnectionCallback<String>) connection -> {
            try (Statement statement = connection.createStatement()) {
                statement.execute("select pg_sleep(2)");
            }
            return "ok";
        });
    }
}
~~~

**Route breakdown:**

- `/api/orders/{id}` runs `SELECT 1` and returns the result, generating HTTP and Hikari metrics.
- `/api/slow?ms=...` deliberately blocks a Tomcat worker for up to 1 second; never use `Thread.sleep` like this in production to simulate I/O.
- `/api/error` intentionally returns HTTP 503 to observe error ratios.
- `/api/hold-db` holds a connection for ~2 seconds via `pg_sleep` **strictly in the lab**, triggering pool waiting under concurrent requests. Never run sleeping/blocking queries on a real database.

Parameters `id` and `ms` **do not become metric labels** when the HTTP meter uses route templates. Attaching order IDs, user emails, or query strings as labels causes security and cardinality issues.

### 8.5. `application.yml`

~~~yaml
server:
  port: 8080
  tomcat:
    mbeanregistry:
      enabled: true

spring:
  application:
    name: checkout-service
  datasource:
    url: jdbc:postgresql://db:5432/demo
    username: demo
    password: lab_only_password
    hikari:
      pool-name: checkout-pool
      maximum-pool-size: 4
      minimum-idle: 1
      connection-timeout: 8000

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
      application: checkout-service
    distribution:
      percentiles-histogram:
        http.server.requests: true
  prometheus:
    metrics:
      export:
        enabled: true
~~~

Note `spring.datasource.password` is a **dummy lab-only password**; never commit real secrets to `application.yml`, Git, or container images. In production, use a secret manager/workload identity, least-privilege DB roles, TLS, and rotation. The password can be overridden via `SPRING_DATASOURCE_PASSWORD` at deployment.

`maximum-pool-size: 4` and `connection-timeout: 8000` intentionally reproduce pending states without heavy load. When many requests wait beyond 8 seconds, calls time out; this is observable lab behavior, not an optimal production configuration.

### 8.6. `Dockerfile`

~~~dockerfile
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q -DskipTests dependency:go-offline
COPY src ./src
RUN mvn -q -DskipTests package

FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /src/target/*.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In production, pin base image digests and scan dependencies/security patches. Never copy secrets or private keys into the build context. The lab builds the artifact with a Maven image and runs it on a separate JRE image.

### 8.7. `compose.yaml`

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: lab_only_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 20

  app:
    build: .
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - app

volumes:
  prometheus-data:
~~~

In the lab, host ports bind only to `127.0.0.1`. Prometheus reaches Spring Boot via service name `app:8080` on the Compose network; **`localhost:8080` inside the Prometheus container is not Spring Boot's address**. Pin specific image tags instead of `latest` in production, and never expose unauthenticated HTTP management endpoints on public networks.

### 8.8. `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: spring-boot
    metrics_path: /actuator/prometheus
    scrape_timeout: 5s
    static_configs:
      - targets: ["app:8080"]
        labels:
          service: checkout
          environment: lab
~~~

The Spring Boot job must specify `metrics_path: /actuator/prometheus` rather than the default `/metrics`. Labels `service="checkout"` and `environment="lab"` are added at the target level, enabling service-wide aggregation without embedding them in every meter in application code.

## 9. Running the Lab, Generating Load, and Observing Metrics

### 9.1. Starting Up and Verifying Endpoints

From the lab directory:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=60 app
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Verify:

~~~bash
curl -i http://127.0.0.1:8080/actuator/health
curl -fsS http://127.0.0.1:8080/actuator/prometheus
curl -fsS http://127.0.0.1:8080/api/orders/123
curl -i http://127.0.0.1:8080/api/error
~~~

`/api/error` intentionally returns HTTP 503; `curl -i` lets you inspect the status without treating it as a curl error. `/actuator/prometheus` should return exposition containing metric names and labels. If you see `404`, check dependencies/exposure/path. If `/actuator/health` isn't UP yet, inspect logs and the DB first.

Open the Prometheus UI:

~~~text
http://127.0.0.1:9090/targets
~~~

Job `spring-boot` should show `http://app:8080/actuator/prometheus` as UP. In PromQL:

~~~promql
up{job="spring-boot"}

http_server_requests_seconds_count{job="spring-boot"}

hikaricp_connections_active{job="spring-boot"}

jvm_threads_live_threads{job="spring-boot"}
~~~

Some metrics only appear after the corresponding component initializes or handles an event. For example, per-route HTTP requests appear after that route is invoked, the Hikari pool initializes when the datasource is used, and Tomcat thread metrics may require enabled MBeans.

### 9.2. Generating HTTP Traffic

Run sample requests in Bash:

~~~bash
for i in $(seq 1 30); do
  curl -fsS "http://127.0.0.1:8080/api/orders/$i" > /dev/null
done

for i in $(seq 1 10); do
  curl -s -o /dev/null "http://127.0.0.1:8080/api/slow?ms=300"
done

for i in $(seq 1 5); do
  curl -s -o /dev/null "http://127.0.0.1:8080/api/error"
done
~~~

This is a small batch strictly for the lab. On Windows PowerShell, use an equivalent `Invoke-WebRequest` loop; never run load tests against production without authorization and safeguards.

Try:

~~~promql
sum by (uri, status) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[1m])
)

histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{job="spring-boot"}[1m])
  )
)
~~~

Wait for at least two scrapes within the window; if data is sparse, extend the observation window or switch to `[5m]`. With only a handful of requests, p95 from buckets suffers quantization error and sample sensitivity—never evaluate SLOs from a few dozen requests.

### 9.3. Inducing HikariCP Pool Pending in the Lab

In another Bash shell, fire 12 concurrent requests that hold JDBC connections:

~~~bash
for i in $(seq 1 12); do
  curl -s -o /dev/null http://127.0.0.1:8080/api/hold-db &
done
wait
~~~

Because the pool caps at 4 connections, extra requests go **pending** while waiting. Repeat a few rounds and observe immediately in Prometheus:

~~~promql
hikaricp_connections_active{job="spring-boot"}
hikaricp_connections_pending{job="spring-boot"}
hikaricp_connections_idle{job="spring-boot"}
hikaricp_connections_max{job="spring-boot"}

increase(hikaricp_connections_timeout_total{job="spring-boot"}[5m])
~~~

**Observation warning:** a 2–6 second burst may **miss the 10-second scrape ticks**; Prometheus might not catch the pending peak. To observe clearly, repeat bursts over a longer period in the lab or temporarily tighten `scrape_interval` in a controlled way. Never infer from `pending=0` at scrape instants that no queueing occurred between scrapes.

### 9.4. Observing JVM/Tomcat Threads

While sending load:

~~~promql
jvm_threads_live_threads{job="spring-boot"}
jvm_threads_states_threads{job="spring-boot"}

tomcat_threads_busy_threads{job="spring-boot"}
tomcat_threads_current_threads{job="spring-boot"}
tomcat_threads_config_max_threads{job="spring-boot"}
~~~

Compare when Tomcat busy rises versus when Hikari pending rises. If Tomcat busy climbs while Hikari still has idle connections, look elsewhere—sleeps, downstream HTTP, locks, or CPU. If `jvm_threads_live_threads` climbs, verify whether it is normal worker-pool scaling or a thread leak rather than jumping to conclusions from one sample.

### 9.5. Wrapping Up the Lab

~~~bash
docker compose down
~~~

`docker compose down` preserves the named `prometheus-data` volume by default, so historical data remains on restart. If you need a clean reset, be aware that removing volumes deletes data—never run volume-deletion commands in environments where TSDB history must be preserved.

## 10. Sample Grafana Dashboard and Alerting Rules

### 10.1. Practical Dashboard Layout

| Panel | Query / Metric | Purpose |
| --- | --- | --- |
| HTTP RPS | `sum by (service)(rate(http_server_requests_seconds_count[5m]))` | Spot traffic surges |
| HTTP 5xx RPS | `sum by (service)(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))` | Separate 5xx errors from total request rate |
| HTTP p95 | `histogram_quantile(0.95,sum by(le,uri)(rate(http_server_requests_seconds_bucket[5m])))` | Identify slow routes |
| Hikari active/max | `hikaricp_connections_active` and `hikaricp_connections_max` | Connection pool utilization |
| Hikari pending/timeouts | `hikaricp_connections_pending`, `rate(hikaricp_connections_timeout_total[5m])` | Connection wait and failures |
| Tomcat busy/max | `tomcat_threads_busy_threads`, `tomcat_threads_config_max_threads` | Worker saturation |
| JVM thread states | `jvm_threads_states_threads` | Blocked/waiting/runnable |
| Scrape | `up{job="spring-boot"}` and `scrape_duration_seconds` | Collection health |

Expose `service`, `environment`, and `instance` filters from Prometheus discovery/target labels—never emails, session IDs, or dynamic URLs. When Grafana and Prometheus run as separate containers on the same Compose network, the datasource URL is normally `http://prometheus:9090`, not `localhost:9090` from Grafana's container perspective.

### 10.2. Alerting Rules: Pool Saturation and Target Down

~~~yaml
groups:
  - name: spring-boot-health
    rules:
      - alert: SpringBootMetricsTargetDown
        expr: up{job="spring-boot"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Cannot scrape Spring Boot at {{ $labels.instance }}"
          description: "Check /actuator/prometheus, network, TLS/auth, and target."

      - alert: HikariConnectionsSaturated
        expr: |
          (
            hikaricp_connections_active{job="spring-boot"}
            /
            clamp_min(hikaricp_connections_max{job="spring-boot"}, 1)
          ) > 0.9
          and
          hikaricp_connections_pending{job="spring-boot"} > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Hikari connection pool {{ $labels.pool }} shows signs of saturation"
          description: "Active near max with requests waiting for a connection."

      - alert: HikariConnectionTimeouts
        expr: increase(hikaricp_connections_timeout_total{job="spring-boot"}[5m]) > 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Timeouts acquiring connections from pool {{ $labels.pool }}"
~~~

These rules assume gauges for the same pool carry matching labels for PromQL vector matching. If source labels differ, adjust vector matching explicitly. Thresholds are **learning examples**, not universal SLOs. Alertmanager handles grouping/routing/notifications; if Prometheus stops or a target disappears entirely from discovery, `up==0` alone may not catch it.

### 10.3. Never Mix Units and Metric Types

When configuring Grafana units:

- `http_server_requests_seconds_*` → seconds for latency; `rate(_count)` → requests/second.
- `hikaricp_connections_*` → connection count; `connections_timeout_total` with `rate()` → timeouts/second.
- `jvm_threads_*`, `tomcat_threads_*` → thread count.
- Pool active/max ratio → percent.

Never label a raw cumulative Counter as `requests/second`, or apply `rate(jvm_threads_live_threads[5m])` to interpret live thread count.

## 11. Troubleshooting: Missing Metrics or Conflicting Numbers

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `/actuator/prometheus` returns 404 | Missing Actuator/Prometheus registry or endpoint unexposed | Dependencies, `management.endpoints.web.exposure.include`, base path |
| `/actuator/prometheus` returns 401/403 | Security filter/proxy requires auth | Check policy; configure dedicated Prometheus auth rather than opening all endpoints |
| Prometheus `up=0` | Wrong hostname/port/path, network/TLS/auth, timeout | Targets `lastError`, `scrapeUrl`, `app:8080` reachability from container |
| `up=1` yet route's HTTP metric missing | No matching request yet, meter filter, or different version | Trigger route, check raw exposition, labels, and `metric_relabel_configs` |
| `_count` and `_sum` present but no `_bucket` | Histogram not enabled for `http.server.requests` or different config | Check properties and raw meter |
| P95 empty | No buckets, insufficient samples, wrong names/labels | Query raw `_bucket`, time window, and `le` |
| `hikaricp_connections_active` missing | Hikari unused / DataSource uninitialized, other pool, or inactive binder | Check dependencies, datasource bean, registry, raw `/metrics` |
| Hikari pending rises while HTTP RPS is low | Queries holding connections long, lock waits, background tasks using pool | Check DB exporter/locks, transaction duration, threads |
| `hikaricp_connections_timeout_total` rate rising | Waiting too long on pool or DB not returning connections | Check Hikari logs, DB latency, pool size, `connectionTimeout` |
| Tomcat metrics missing | Using another server or Tomcat MBeans/metrics disabled | Check servlet container, `server.tomcat.mbeanregistry.enabled` |
| Executor metrics missing | Executor not bound/instrumented with Micrometer | Check bean type, binder, meter registry, version |
| JVM threads climbing | Worker pool scaling under load or leak/thread churn | Check states, thread dumps, executor/connector pools, CPU |
| HTTP latency rises yet pool unsaturated | Downstream HTTP, CPU/GC, locks, thread starvation | Check GC, CPU, threads, tracing, client metrics |
| HTTP 5xx occurred yet error rate query empty | No 5xx series at that selector/range or different status label | Query raw `_count`, inspect labels/status and timestamp |
| Grafana `No data` yet Prometheus has data | Wrong datasource URL, label filters, time range, or permissions | Run query in Prometheus UI first, then check Grafana |
| Abnormal series growth | URI uses raw IDs, too many dynamic labels, many histogram buckets | Check `prometheus_tsdb_head_series`, route templates, buckets |

### 11.1. Seven-Step Runbook

1. **Is the app actually running?** Check `/actuator/health` and business routes, distinguishing health from metrics.
2. **Is Actuator publishing metrics?** Inspect `/actuator/prometheus`; verify exported names and labels.
3. **Is Prometheus scraping?** Check `/targets`, `up{job="spring-boot"}`, and `lastError`.
4. **Does HTTP have enough samples for `rate`?** Query raw `http_server_requests_seconds_count`, then `rate()`.
5. **Is the DB pool waiting?** Compare active, idle, pending, max, and the timeout Counter.
6. **Are workers or executors blocked?** Compare JVM states, Tomcat busy/max, and executor queues; inspect thread dumps/traces if needed.
7. **Are queries/Grafana/rules correct?** Verify units, label filters, time ranges, histogram buckets, datasource, and alert thresholds.

Follow the **first failing stage**, rather than blindly tweaking memory/thread/pool settings just because a panel changed color.

## 12. Common Metric Design Mistakes

### 12.1. Dynamic Labels Causing High Cardinality

Never attach:

- `user_id`, email, session ID, or access token.
- Raw request URIs with distinct order IDs.
- Exception messages containing SQL or customer data.
- Thread names with ever-changing sequence numbers, connection IDs, or request IDs.
- Query string data or payloads inside HELP/metadata/alert annotations.

With 10 replicas × 40 route templates × 5 status classes × 4 HTTP methods, theoretical combinations for one metric group reach **8,000 series** before other labels. Enabling classic histograms with many `le` buckets multiplies series further; design bucket boundaries around SLOs rather than turning on distributions everywhere without bounds.

### 12.2. Misunderstanding Sampling

A 2-second Hikari pending spike can fall **between 15-second scrapes** and never show up in the Gauge. Meanwhile, Counter `hikaricp_connections_timeout_total` accumulates total timeouts, so `increase()` catches events occurring between scrapes as long as the process does not lose data via restarts/churn and sufficient samples exist.

For short-lived bursts, supplement with tracing, logs, or well-designed distribution/counter metrics. Raising scrape frequency carries overhead and is not a universal fix.

### 12.3. Ignoring Environment and Version Differences

Metrics can differ across:

- Spring Boot 2.x vs. 3.x/4.x; Micrometer/Prometheus client naming changes.
- Embedded Tomcat vs. Jetty/Netty.
- JDBC/HikariCP vs. R2DBC or other connection pools.
- Classic histograms vs. native histograms.
- Management endpoints with custom paths/ports or different security policies.

Before importing a dashboard template found online, verify **actual metric names and labels** on your running instance. An empty query sometimes means the metric does not exist, not that its value is 0.

## 13. Self-Check Questions and Exercises

1. Why are both `spring-boot-starter-actuator` and `micrometer-registry-prometheus` needed for `/actuator/prometheus`?
2. Distinguish `/actuator/health`, `/actuator/prometheus`, and `up{job="spring-boot"}`. What does each signal confirm?
3. Why is `http_server_requests_seconds_count` suitable for `rate()`, whereas `hikaricp_connections_active` is not?
4. When histograms are enabled, why must p95 be calculated from `http_server_requests_seconds_bucket` preserving `le`, rather than averaging `_sum/_count`?
5. An app handles 10 HTTP requests/second with zero 5xx errors. Why might a query filtering `status=~"5.."` return empty? How do you represent a 0% error ratio in PromQL?
6. Explain `hikaricp_connections_active=4`, `max=4`, `pending=12`, and `idle=0` in a pool.
7. If pool pending rises while PostgreSQL CPU remains low, name three causes unrelated to CPU shortage.
8. How do `jvm_threads_live_threads`, `tomcat_threads_busy_threads`, and `executor_queued_tasks` represent three distinct monitoring scopes?
9. Why is a high count of JVM threads in `WAITING` insufficient to prove a thread deadlock?
10. A lab intentionally holds 12 JDBC connections for 2–6 seconds, yet `hikaricp_connections_pending` always shows 0 at scrape time. What could cause that?
11. If the app returns HTTP 503 for `/api/error`, which metric tracks the errors and which only reports whether Prometheus scraped successfully?
12. Why can increasing Hikari `maximumPoolSize` make the database less stable?
13. In Docker Compose, why is `targets: ["localhost:8080"]` wrong when Prometheus and Spring Boot run in separate containers?
14. Design a dashboard with at least six panels linking HTTP rate/p95/5xx, Hikari, Tomcat/JVM, and scraping.
15. A system sets `uri="/api/orders/12345"` instead of a route template. What are the security and cardinality risks, and at which layer should you fix it?
16. Write two distinct alerts: scrape target DOWN and connection pool saturation. Why shouldn't one alert replace both?

**Reference hints:**

- `/actuator/health` reports app health; `/actuator/prometheus` serves metrics exposition; `up` reports Prometheus scrape status.
- Counters/Timer counts fit `rate()`; Gauges track current levels or time-window aggregates.
- Rising Hikari pending alongside `active ≈ max` is only a sign of contention; inspect SQL/locks/DB concurrency.
- JVM thread states are not equivalent to the Tomcat worker pool or executor queues.
- Histogram p95 must retain buckets/`le` during aggregation; mean is not p95.
- `localhost` inside the Prometheus container points to itself; route templates prevent per-request series growth.

## 14. Operational Checklist and References

Before promoting dashboards and alerts to production:

- [ ] Verified Spring Boot/Actuator/Micrometer versions and active Prometheus registry.
- [ ] Exposed only needed Actuator endpoints; protected paths, networks, and auth/TLS.
- [ ] Prometheus scrapes the right `metrics_path` and discovery labels have clear ownership.
- [ ] Inspected raw metrics to confirm exact names, units, labels, and histogram presence.
- [ ] HTTP `uri` uses route templates; no user IDs, order IDs, or tokens present.
- [ ] Used `rate()` on Counters and Timer counts/sums, never on pool/thread Gauges.
- [ ] Preserved `le` when aggregating classic histograms for p95 latency.
- [ ] Distinguished Hikari pending/active/timeout from database-side metrics.
- [ ] Verified Tomcat vs. Jetty/Netty and whether async executors are instrumented.
- [ ] Monitored histogram bucket cardinality and scrape duration; bounded dynamic labels.
- [ ] Recording/alerting rules match SLO thresholds, enforce sample/traffic minimums, and connect to Alertmanager.
- [ ] Maintain a runbook linking HTTP → Hikari → threads → DB instead of reflexively increasing pool/thread sizes.

Official references for version-specific configuration checks:

- [Spring Boot Actuator: metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Spring Boot Actuator: endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
- [Micrometer concepts: timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).
- [Micrometer concepts: histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).
- [Prometheus querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [HikariCP repository and configuration](https://github.com/brettwooldridge/HikariCP).

**Conclusion:** Reading Spring Boot metrics accurately means understanding **the interplay between HTTP load, JDBC connection availability, and JVM/Tomcat/executor processing resources**. Verify metric sources and label schemas first, apply `rate()`/`histogram_quantile()` appropriately per metric type, combine Hikari and thread Gauges to form hypotheses, and corroborate with SQL/GC/traces before tuning operational configurations.
