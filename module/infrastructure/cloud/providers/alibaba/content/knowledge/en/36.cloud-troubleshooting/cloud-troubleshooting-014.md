# Isolating Latency with Metrics, Logs, and Traces on Alibaba Cloud

## 1. Learning Objectives and Context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications spanning accounts, RAM, VPC, ECS, OSS, and databases through containers, serverless, and events. This lesson belongs to the **Troubleshooting** chapter and focuses on **isolating latency using the three observability pillars: metrics, logs, and distributed traces**.

Suppose a Java/Spring Boot system `orders-api` runs on ECS or ACK, receives HTTPS via Application Load Balancer (ALB), and calls ApsaraDB RDS MySQL, Tair/Redis, Object Storage Service (OSS), and Message Queue. Users report loading the orders list takes 8–12 seconds instead of under one second. Average ECS CPU is only 25%, and ALB still reports the backend as Healthy. From those two signals alone, you **cannot conclude** either that the app is fine or that Alibaba Cloud is slow. You must measure **exactly which hop consumes the time**, how many requests are affected, and when the issue began.

After completing this lesson, learners will be able to:

1. Distinguish **end-to-end latency**, per-hop latency, service time, queue wait, network time, throughput, saturation, and error rate.
2. Properly interpret **p50, p90, p95, and p99**, understand why simple averages fall short, and explain why percentiles across components cannot be summed.
3. Use **CloudMonitor/ALB metrics**, **ALB access logs in Simple Log Service (SLS)**, and **ARMS Trace Explorer** to pinpoint the slow processing layer.
4. Design telemetry for Java/Spring Boot with `trace_id`, `span_id`, `request_id`, route, version, region, AZ, and error codes without exposing sensitive data.
5. Diagnose latency caused by ALB/clients, VPC/networking, ECS/ACK/SAE, JVM/GC/thread pools, HikariCP/RDS, Tair, OSS, and MQ.
6. Choose safe experiments to validate or refute hypotheses rather than arbitrarily bumping timeouts, opening security groups, or restarting production.
7. Run a lab with injected delay, collect corresponding metrics/logs/traces, and verify impact resolution using SLIs/SLOs after remediation.

**Guiding principle:** metrics show **where and when an anomaly happens**; logs capture **events and context**; traces reveal **the steps of a request and each step's duration**. Each signal has blind spots and must be cross-checked against the others.

## 2. Define Latency Precisely Before Investigating

### 2.1. Timestamps Across an HTTP Request

~~~mermaid
flowchart LR
    C["Browser/Client"] --> DNS["DNS/TCP/TLS"]
    DNS --> LB["ALB/WAF/API Gateway"]
    LB --> N["VPC/Backend network"]
    N --> APP["Java Spring Boot"]
    APP --> RDS["RDS"]
    APP --> CACHE["Tair/Redis"]
    APP --> OSS["OSS/MQ/External API"]
    APP --> LB
    LB --> C
~~~

| Concept | Measurement Scope | Why It Matters |
| --- | --- | --- |
| **Client perceived latency** | From client sending request to receiving/rendering result | Includes DNS, TCP, TLS, request, response, network, and sometimes UI rendering |
| **ALB `request_time`** | Duration ALB takes to process HTTP request and finish response per product log definition | Excludes client-side DNS/TLS handshake prior to HTTP establishment |
| **ALB `upstream_response_time`** | Exchange time between ALB and backend after backend connection opens per ALB definition | High values usually point toward backend/app/dependencies, though do not pinpoint a slow SQL query alone |
| **Server handling time** | From Java web server receiving request until HTTP processing ends | Can include filters, thread queues, serialization, and downstream calls |
| **Dependency span duration** | Time attributed to a JDBC/Redis/HTTP/OSS/MQ call in a trace | May include pool acquisition, network, and response depending on instrumentation |
| **Queue wait** | Waiting for threads, connections, or buffers before work executes | Easily missed if looking only at SQL execution time |
| **Time to first byte (TTFB)** | Until arrival of the first response byte, measured at client or gateway | Distinct from total body download time; critical for streaming |
| **Batch/event processing latency** | From event creation/receipt until business processing completes | Differs from HTTP latency; requires queue age and consumer lag |

**Units are a common trap:** many ALB fields like `request_time` and `upstream_response_time` use **seconds**, whereas `read_request_time` and `write_response_time` use **milliseconds** in certain log editions. Never compare `request_time=2.4` directly against `read_request_time=200` and assume reading was 80x slower; normalize units first.

### 2.2. Application Latency Budget

Example checkout request targeting **p95 under 800 ms**:

| Processing Segment (Hypothetical) | Target Budget |
| --- | ---: |
| Client/gateway/network within measurement scope | 100 ms |
| Auth + validation + Java business logic | 100 ms |
| RDS pool wait and call | 250 ms |
| Redis / OSS / HTTP dependencies | 200 ms |
| Serialization / reserve overhead | 150 ms |
| **Illustrative linear total budget** | **800 ms** |

This is a **design budget table**, not proof that total p95 equals the sum of per-hop p95s. In reality, calls may run in parallel, uninstrumented queues exist, and worst-case dependency delays rarely coincide on the same request. To measure true end-to-end p95, measure the **actual end-to-end request distribution**.

### 2.3. Latency, Traffic, Errors, Saturation

An effective dashboard tracks four signal groups together:

- **Latency:** p50, p95, p99, histograms, and per-route timings.
- **Traffic:** requests/s, payload bytes, concurrent requests, and queue throughput.
- **Errors:** HTTP 5xx, timeouts, 429/throttling, business failures, and dependency exceptions.
- **Saturation:** CPU, memory, GC, queue depth, pending threads, Hikari pending, DB connections, and network I/O.

For example, 20% CPU does not rule out 150 requests waiting for a connection from a 20-connection pool; low CPU paired with very high latency happens routinely.

## 3. Understand p50/p95/p99 Before Hunting Bottlenecks

### 3.1. Percentiles and the Long Tail

Given 100 requests sorted by ascending latency:

- **p50:** roughly half of requests complete at or below this latency.
- **p95:** roughly 95% of requests complete at or below this value; about 5% are slower.
- **p99:** tracks tail latency affecting the slowest slice of requests.
- **Average:** easily skewed by a few outliers; useful in specific contexts, but never a substitute for tail metrics.

For instance, if 99 requests take 100 ms and one takes 10,000 ms, the average is **199 ms**, yet the unlucky user still waits 10 seconds. p99 also depends on **interpolation algorithms and sample size**; never treat a single p99 value computed over tiny sample counts as quantitatively precise.

### 3.2. Statistical Traps

1. **Never average per-Pod/instance p95 values** to get cluster-wide p95. Aggregate raw samples or histograms instead.
2. **Never sum dependency p95 values** to derive end-to-end p95; percentiles are not additive.
3. **Do not trust p99 over just 20 requests** in a window; small sample sizes create noisy tails.
4. Keep the **population identical** when comparing p95: same route, method, region, version, status class, and sampling policy.
5. When an endpoint serves 90% small fast responses and 10% large downloads, high p95 may reflect **response size or operation mix**; segment first.
6. Coarse **histogram buckets** distort quantile estimates; SLS `approx_percentile` is likewise an **approximation**, not exact.

### 3.3. Why Is p95 Bad While p50 Looks Fine?

| Observation | Priority Hypothesis |
| --- | --- |
| p50 stable, p95/p99 rising | Subset of slow Pods/instances, GC pauses, cold starts, retries, cache misses, or one degraded AZ |
| Both p50 and p95 rising | Shared dependency slowdown, cluster-wide capacity exhaustion, or broad code/query regression |
| Latency rises with QPS | Saturation or queueing; verify CPU, concurrency, DB pool, and throttling |
| Latency high even at low QPS | Misconfiguration, network timeouts, external APIs, DB locks, or cold paths |
| Latency low while error rate rises | Fast-fail from circuit breakers, missing backends, auth failures, or misrouting |
| p99 rises post-deploy while p95 is flat | Regression on a rare code path/request cohort, pool or lock contention |

**Do not automatically raise timeouts because p99 is high.** Overly long timeouts pin threads and connections, widening incidents. First locate **the slow segment on the critical path**.

## 4. Evidence-Driven Latency Isolation Workflow

### 4.1. Initial Triage

Before opening a profiler, record:

~~~text
Incident: INC-EXAMPLE-2026-122
Started: 2026-11-29T02:15:00Z (example)
User symptom: GET /api/orders p95 jumped from 350 ms to 3.5 s
Service: orders-api
Environment: prod
Account/Region/AZ: account-id / ap-southeast-1 / multiple AZ
Entry: WAF? -> ALB -> ACK/ECS -> Spring Boot -> RDS/Tair
Traffic: 750 req/s (before/after)
Error rate: rose from 0.1% to 2%
Recent changes: deploy, scaling, DB maintenance, secret rotation?
Evidence IDs: trace_id / ALB slb_xtrace / request_id
Rollback safe?: verify data compatibility first
Owner: incident commander + on-call
~~~

Values are illustrative. **Never paste tokens, Cookies, customer IDs, payment payloads, or passwords** into incident tickets.

### 4.2. Decision Tree

~~~mermaid
flowchart TD
    A["p95/p99 rises or users report slowness"] --> B["Lock UTC window, route, version, and SLIs"]
    B --> C{"Client slow while ALB<br/>request_time is normal?"}
    C -->|Yes| D["DNS/TLS/client network/CDN/WAF, payload size, UI"]
    C -->|No| E{"ALB upstream_response_time high?"}
    E -->|No| F["ALB/request size/client transfer, network, throttling"]
    E -->|Yes| G{"Do backend traces cover<br/>the slow requests?"}
    G -->|Yes| H["Trace critical path, self-time, and downstream spans"]
    G -->|No| I["Filter backend logs/metrics, check sampling + tracing"]
    H --> J{"Which component holds the<br/>largest share of time?"}
    I --> J
    J -->|Pool wait/SQL| K["Hikari + RDS"]
    J -->|HTTP/OSS/Redis/MQ| L["Dependency/network/retry"]
    J -->|JVM/app| M["CPU/GC/lock/thread/queue/serialization"]
    J -->|Single node/AZ only| N["ECS/ACK/SAE placement/capacity"]
    D --> O["Discriminating test + verification"]
    F --> O
    K --> O
    L --> O
    M --> O
    N --> O
    O --> P["Approved mitigation -> verify end-to-end"]
~~~

This tree shows **investigation priority, not causal proof**. Seeing slow ALB upstream time alongside slow JDBC spans does not rule out network retries or an undersized pool as the root trigger. Perform refuting checks.

### 4.3. High-Signal Discriminating Questions

| Question | Useful Measurement | Interpretation |
| --- | --- | --- |
| Slow on all routes or just one? | ALB path breakdown, ARMS interface analysis | One route → route-specific logic/dependency; all routes → shared bottleneck |
| Only one deploy version? | Logs/traces by `service.version` / image digest | Likely canary regression or config drift |
| Only one AZ/instance? | `upstream_addr`, pod/node/AZ labels | Points to node, network, or AZ capacity |
| Only under high load? | QPS vs. p95 vs. Hikari pending/CPU | Queueing/saturation likely |
| Old data or new data? | DB query plan, dataset size, indexes, schema change | Cardinality/plan regression or hot keys |
| Only after cache misses? | Cache hit/miss ratio, RDS reads and spans | Cache stampede driving DB load |
| Slow at client while ALB is fast? | Browser DevTools, `curl` timings, TTFB/body size | DNS/TLS/WAF/CDN/slow client or large response |
| High p95 yet traces are missing? | Sampling rate, context propagation, ARMS agent, SLS index | Missing telemetry does not mean zero faults |

## 5. Alibaba Cloud Tools: Data Sources and Limitations

### 5.1. Metrics — CloudMonitor, ALB, ARMS

**CloudMonitor** provides infrastructure/service metrics and alarms; **ALB Monitoring Center/Fine-grained Monitoring** tracks request rates, latencies, status codes, targets, and specialized breakdowns; **ARMS Application Monitoring** provides API latency, topology, traces, and slow call tracking.

| Tool | Latency Isolation Data | Limitations |
| --- | --- | --- |
| CloudMonitor | ECS CPU/network/disk, RDS connections/CPU/I/O, alarms, service metrics | Some host metrics require an agent; rollups can smooth short spikes |
| ALB Monitoring Center | Success rates, avg/p50/p90/p99 latency, top routes/targets | Covers only traffic reaching measured ALB listeners |
| ALB Fine-grained Monitoring | Access/upstream latency, QPS, errors at finer resolution where supported | Cannot inspect JVM controllers, SQL, or caches internally |
| ARMS Application Monitoring | Endpoint response times, errors, downstream calls, topology, Trace Explorer | Requires agents/instrumentation, subject to sampling and RBAC |
| ACK/SAE consoles | Pod/instance counts, restarts, app monitoring, scaling, deploy events | Must map Pod/instance IDs back to traces/routes |
| SLS dashboards | Aggregations over access and application logs | Subject to indexes, ingestion lag, cardinality, and cost |

**Metrics tell you where to dig**, rather than serving as standalone root-cause proof. For instance, high average CPU on an ACK node may come from a noisy neighbor Pod, not the Java service under investigation.

### 5.2. Logs — ALB Access Logs and SLS

ALB access logs stream into **Simple Log Service (SLS)** to inspect specific requests, latency, URIs, and backends, as well as compute percentiles. Per official docs (updated Sept 2026), ALB access logs **record established HTTP/HTTPS requests only**, omitting many TCP connection or pre-HTTP TLS handshake failures. If clients time out with nothing in ALB logs, inspect DNS/TLS/client networking and logging enablement. [ALB access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs).

Key fields:

| Field | Unit | Usage |
| --- | --- | --- |
| `time` | ISO 8601 | Align logs and traces chronologically |
| `request_uri`, `request_method`, `host` | Text | Segment by API route and hostname |
| `status`, `upstream_status` | HTTP status | Separate client-facing from backend errors |
| `request_time` | **Seconds** | Total request duration at ALB |
| `upstream_response_time` | **Seconds** | Backend communication duration |
| `read_request_time` | **Milliseconds** | Request body read duration where log edition includes it |
| `write_response_time` | **Milliseconds** | Response write duration where log edition includes it |
| `tcpinfo_rtt` | **Milliseconds** in ALB Standard Edition | Connection RTT signal, not total HTTP duration |
| `upstream_addr` | IP:port | Actual backend target serving the request |
| `slb_xtrace` | ALB Trace ID when enabled | Distinct from ARMS W3C `trace_id`; requires explicit mapping |
| `client_ip` | Address | Compare client network origin; protect PII access |

Available fields depend on **ALB Standard/Extensible Edition** and logging setup. Never assume every Logstore includes `slb_xtrace`, `status_details`, or custom headers. Sensitive headers are excluded per ALB logging rules. For correlation, rely on **propagated application request IDs and W3C Trace Context** rather than assuming distinct IDs match automatically.

### 5.3. Traces — ARMS Trace Explorer

**ARMS Trace Explorer** filters traces by service, operation, duration, status, and instance/IP to inspect spans and highlight slow-trace patterns. [ARMS Trace Explorer](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/call-chain-analysis).

Steps:

1. Select the exact region, environment, application, and time window.
2. Locate operations/routes showing elevated p95 in request metrics.
3. In Trace Explorer, filter **duration > threshold** and narrow by version, Pod, AZ, or error status if needed.
4. Pick representative **slow** and **normal** traces for the identical route.
5. Inspect parent-child timelines, critical path, pool waits, HTTP clients, JDBC/SQL, caches, and MQ.
6. Look up application logs in SLS using the trace ID; reconcile any gap versus ALB `request_time`.
7. Corroborate hypotheses with host/dependency metrics rather than relying on a single trace.

**Traces are often sampled:** absence of a slow request in Trace Explorer does not prove it never happened. Tail analysis must document any head/tail sampling or retention rules, and traffic-wide p95 must never be extrapolated from non-randomly retained traces.

### 5.4. Telemetry Wiring Required Before an Incident

~~~mermaid
flowchart LR
    ALB["ALB HTTP access logs"] --> SLS["SLS Project / Logstore + Index"]
    APP["Spring Boot logs<br/>trace_id, span_id, request_id"] --> SLS
    APP --> AGENT["ARMS Java Agent / OTel"]
    AGENT --> ARMS["ARMS Traces + APM Metrics"]
    ECS["ECS / ACK / SAE / RDS metrics"] --> CMS["CloudMonitor + Product Metrics"]
    SLS --> COR["Incident: correlate UTC window<br/>route/version/ID"]
    ARMS --> COR
    CMS --> COR
~~~

SLS does not ingest application logs automatically simply because ARMS is enabled. You must configure collection (e.g., LoongCollector/log agents or supported pipelines), Project/Logstore, and field indexes. **ARMS log analysis** requires binding the target Logstore and logging trace context; if logs are missing, check collectors, indexes, time windows, and trace propagation. [ARMS log analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis).

## 6. Capturing Baselines and Building a Reliable Timeline

### 6.1. Time Windows to Compare

Compare three periods:

- **T0 — Pre-incident:** same route and traffic pattern 15–60 minutes prior, or a matching baseline period.
- **T1 — During incident:** when p95/p99 climbed; correlate deploys, scaling, failovers, and maintenance.
- **T2 — Post-mitigation:** SLIs return within acceptable bounds across sufficient samples.

Never compare evening-peak p95 against quiet-morning p95 and blame a deployment. When QPS jumps from 100 to 2,000 req/s, separate **load effects** from **efficiency regressions**.

### 6.2. Clock Synchronization and Labels

A trace/log spans browsers, CDNs, ALB, ECS, ACK, RDS, and OSS. Ensure:

- Normalize timestamps to **UTC** or annotate timezones explicitly.
- Monitor NTP/clock skew; never subtract timestamps from two unsynchronized hosts to infer network latency.
- Use bounded, stable attributes: `service.name`, `service.version`, `environment`, `region`, `az`, `instance_id`, `pod`/`node`, `http.route`.
- Never place raw URLs with customer IDs or unmasked SQL in **metric labels** (causes cardinality explosions and leaks data).
- Group by HTTP method and route template (e.g., `/orders/{id}`) rather than per-ID URLs.

### 6.3. Diagnosing Missing Telemetry

| Situation | Invalid Inference | Checks to Run |
| --- | --- | --- |
| Missing ALB access logs | ALB definitely received no traffic | Logging enabled, pre-HTTP TCP/TLS errors, time window, SLS ingestion |
| Missing ARMS traces | Requests were fast | Agent active, sampling, framework support, context propagation |
| Trace exists without business logs | App logged no errors | SLS collector, project, Logstore, indexes, log format/context |
| Low CPU metrics | No bottleneck exists | Pools/queues/network/locks/GC, per-Pod metrics |
| Dashboard p95 differs from log query | One source is wrong | Matching population, units, window, ingestion lag, aggregation |
| Fast failures in ARMS | Good user experience | Evaluate error rates and success SLIs alongside latency |

## 7. Analyzing Production Latency via ALB Access Logs and SLS

### 7.1. Confirm Logstore and Permissions

In the ALB console, enable **Access Logs** to an SLS Project/Logstore in the same region with the required service-linked role and permissions. Configure **field indexes** for query/SQL fields such as `request_uri`, `status`, `request_time`, `upstream_response_time`, and `upstream_addr`.

If logging was off beforehand, **you cannot backfill historical requests by turning logs on today**. Logging also incurs SLS ingestion, storage, query, and transfer costs; set sensible retention and restrict fields that may contain PII.

Per September 29, 2026 ALB docs, Monitoring Center and Fine-grained Monitoring vary in resolution, fields, and UI depending on edition and configuration. See [Enable and manage ALB access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs).

### 7.2. Locating Truly Slow Requests

Suppose `GET /api/orders` p95 climbs after a deploy. Narrow the **time range** to the incident window and filter by host/method/URI. Example SLS search filter:

~~~text
request_uri:/api/orders
~~~

Once `request_uri` is indexed, add `request_method` or `status` to refine cohorts. Inspect individual records with high `request_time` and `upstream_response_time`, noting `upstream_addr` and timestamps.

**Check field types and units:** ALB `request_time` is in seconds (multiply by 1,000 for ms). Text-typed fields require safe casting and filtering out missing/non-numeric markers before aggregation.

### 7.3. Calculating ALB Request p50, p95, p99

On an indexed Logstore, illustrative SLS SQL query:

~~~sql
-- SLS Search and Analytics; verify field indexes and types in your Logstore.
* | SELECT
      count(*) AS requests,
      approx_percentile(TRY_CAST(request_time AS DOUBLE), 0.50) AS p50_seconds,
      approx_percentile(TRY_CAST(request_time AS DOUBLE), 0.95) AS p95_seconds,
      approx_percentile(TRY_CAST(request_time AS DOUBLE), 0.99) AS p99_seconds,
      approx_percentile(TRY_CAST(upstream_response_time AS DOUBLE), 0.95)
        AS p95_upstream_seconds
    FROM log
    WHERE request_uri LIKE '/api/orders%'
~~~

**Syntax note:** this illustrates SLS SQL style using ALB log fields. Compatibility of `TRY_CAST`, default `FROM log`, index fields, and types must be verified in your live Logstore/mode—some SLS search views use `* | SELECT ...` without `FROM log`. Never present an example snippet as having run on a live account without verifying.

SLS provides `approx_percentile(x, percentage)` with `percentage` in `[0, 1]`. See [SLS approximate functions](https://www.alibabacloud.com/help/en/sls/approximate-functions). To avoid syntax friction, you can start simpler:

~~~sql
* | SELECT
    count(*) AS request_count,
    approx_percentile(request_time, 0.95) AS p95_request_time
~~~

This shorter query assumes **`request_time` is indexed as DOUBLE**. If indexed as string, cast safely or fix the index type and verify on fresh records. Always label output units as **seconds**.

### 7.4. Grouping by Backend to Spot a Single Slow Node

~~~sql
-- Per-backend breakdown sample over an incident window.
* | SELECT
      upstream_addr,
      count(*) AS requests,
      approx_percentile(TRY_CAST(request_time AS DOUBLE), 0.95)
        AS p95_seconds,
      approx_percentile(TRY_CAST(upstream_response_time AS DOUBLE), 0.95)
        AS p95_upstream_seconds
    FROM log
    WHERE request_uri LIKE '/api/orders%'
    GROUP BY upstream_addr
    ORDER BY p95_seconds DESC
~~~

If one backend `10.20.10.21:8080` shows p95 = 4s while siblings show 0.3s, inspect that Pod/ECS for CPU throttling, GC, network drops, or rollout version skew. **Do not blame the host prematurely** if it happened to receive heavier payloads or sampled requests; compare matched routes/methods/statuses and traffic counts.

For Pod or Node IPs, map using **Pod/node inventory from the incident timestamp**. Never map current IPs backward hours later, as Kubernetes recycles Pod IPs.

### 7.5. Comparing `request_time` and `upstream_response_time`

Examples:

| Request | ALB `request_time` | `upstream_response_time` | Investigation Direction |
| --- | ---: | ---: | --- |
| A | 3.8 s | 3.5 s | Backend/Java/downstream dependencies or backend network |
| B | 3.8 s | 0.2 s | Reading request body, writing response, slow client/network/gateway, or buffering |
| C | 0.2 s | 0.15 s | ALB/backend fast; if user sees 5s, check DNS/TLS/CDN/client/UI |
| D | 5 s | Invalid / missing | Upstream inconclusive; check response flags, routing, status |

**Caution when subtracting:** `request_time - upstream_response_time` is only a hint about remaining time **within ALB's scope**. It does not strictly equal "network latency" and breaks down when retries hit multiple backends or fields are empty. Cross-check log format and read/write fields.

### 7.6. Slicing by Time and Release

Plot per-minute p95 and QPS for `/api/orders`, annotated with commit SHAs/rollouts, RDS failovers, and traffic spikes. Use time-bucket functions supported by your SLS SQL mode. Conceptually:

~~~text
For each 1-minute bucket in incident window:
    count requests
    compute p50/p95 from request_time (seconds)
    compute error-rate (5xx)
    record release/version when available
Compare with:
    ALB monitoring
    ARMS interface latency
    RDS, ECS/ACK metrics
~~~

Never aggregate HTTP 200 and 504 latencies without displaying the **error rate**. Fast-failing requests can make "successful request p95" appear artificially fast even as overall user experience collapses.

## 8. Correlating Logs with Java/Spring Boot Traces

### 8.1. Every Trace Needs Request IDs and App Metadata

A request carries:

- **W3C `traceparent`:** propagates trace ID, parent span ID, and sampling flags across services where supported.
- **`trace_id` and `span_id`:** trace/span identifiers in ARMS/OTel used to stitch logs together.
- **`request_id`:** API/gateway correlation ID useful for support and business logs; not necessarily identical to trace ID.
- **`service.version` or release SHA:** compares failing vs. healthy releases.
- **`http.route`:** parameterized route template avoiding high cardinality.
- **`instance/pod/AZ`:** pinpoints specific compute hosts.

Never mint a new trace ID on a downstream hop and discard incoming trace context; otherwise each hop creates a disconnected trace and breaks end-to-end critical path analysis.

### 8.2. Safe Structured Log Example

~~~json
{
  "timestamp": "2026-11-29T02:18:10.241Z",
  "level": "WARN",
  "service": "orders-api",
  "environment": "prod",
  "region": "ap-southeast-1",
  "service_version": "release-example-123",
  "trace_id": "example-trace-id",
  "span_id": "example-span-id",
  "request_id": "example-request-id",
  "http_method": "GET",
  "http_route": "/api/orders",
  "latency_ms": 3581,
  "status_code": 200,
  "dependency": "rds-mysql",
  "dependency_operation": "select-orders",
  "error_code": "POOL_ACQUIRE_SLOW"
}
~~~

This is an **application-defined log schema**, not default Spring Boot, ARMS, or SLS output. Never log raw URLs with PII, unmasked SQL parameters, customer IDs, passwords, Authorization headers, Cookies, tokens, bodies, or OSS signed URLs.

### 8.3. ARMS Agent and OpenTelemetry Context

ARMS Application Monitoring provides a Java agent that auto-instruments many frameworks, and starting with **agent 4.x**, builds on OpenTelemetry instrumentation. To instrument custom business methods missing spans, add **custom OpenTelemetry spans** per docs. [ARMS custom instrumentation](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/use-opentelemetry-sdk-for-java-to-manually-instrument-applications).

Illustrative Java span wrapper (assumes tracing agent/SDK and OTel API are configured):

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class PricingProbe {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("orders-api-pricing");

    public PriceQuote calculate(PricingService pricingService, OrderInput input) {
        Span span = TRACER.spanBuilder("pricing.calculate").startSpan();

        try (Scope scope = span.makeCurrent()) {
            // Do not use high-cardinality fields like orderId/customerId as span attributes.
            span.setAttribute("business.operation", "pricing");
            return pricingService.calculate(input);
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }
}
~~~

`PricingService`, `OrderInput`, and `PriceQuote` are illustrative domain types highlighting **span lifecycle management**. If `GlobalOpenTelemetry` resolves to a no-op instance because no agent/exporter is active, ARMS shows no traces even though the code executes. Never put order IDs or sensitive payloads into span attributes.

**Avoid double instrumentation:** when mixing the ARMS Java agent or OTel Java agent with Spring Boot/Micrometer, confirm telemetry components agree on one convention. Running redundant agents/exporters creates duplicate spans, extra billing, and broken context.

### 8.4. Logback MDC and Context Propagation

With Logback, structured logging can read `trace_id` and `span_id` from **MDC** when the agent/instrumentation injects them automatically. Exact MDC keys vary by agent, logging framework, and version; do not assume enabling Spring Actuator populates trace IDs in logs.

For async execution (`@Async`, Reactor, thread pools, Kafka/MQ consumers, scheduled jobs):

- Verify trace context propagates across executors and message headers.
- If controller logs include request IDs while worker threads omit them, inspect **context propagation** rather than matching timestamps manually and asserting they share a trace.
- Background jobs may intentionally start a **separate root trace** instead of attaching to an HTTP request; propagate/create traces deliberately.
- Never copy entire user baggage/headers onto async messages without sanitizing sensitive values.

[ARMS log analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis) details associating business logs and trace IDs in SLS, including async context-loss edge cases.

### 8.5. Tracing One Request End-to-End from ALB to Java

Suppose support provides a **request ID** from `X-Request-Id`, and Java logs capture both this ID and trace ID:

1. Search ALB access logs by time window, `request_uri`, and masked client/source.
2. Note `time`, `request_time`, `upstream_addr`, and `status`.
3. Look up the app log in SLS using `request_id` (assuming it was forwarded/captured).
4. Extract `trace_id` from the app log and open ARMS Trace Explorer.
5. Compare the HTTP server root span against JDBC/Redis/HTTP client spans.
6. If the app log has the ID yet Trace Explorer is empty, check sampling, agent status, and propagation.
7. If ALB `slb_xtrace` differs from the ARMS trace ID, **do not equate them** unless explicit mapping exists.

### 8.6. What If a Span Is Missing?

A 2.8-second root span whose child spans sum to just 0.2 seconds may indicate:

- Uninstrumented Java logic or serialization.
- Time waiting on thread locks, connection pools, or queues without spans.
- Unsupported framework/SDK version skipped by the agent.
- Broken context propagation across async boundaries.
- Sampling or exporter drops discarding portions of the trace.

Inspect **self-time and the critical path**, adding targeted instrumentation where blind spots exist. Never assume the unaccounted 2.6 seconds represents pure CPU execution—it can be 100% idle waiting.

## 9. Reading Trace Waterfalls Without Misdiagnosing

### 9.1. Parent/Child Spans and Overlapping Time

Illustrative Java trace:

~~~text
HTTP GET /api/orders (3,100 ms)
|
+-- Spring Security filter (20 ms)
+-- OrderService.listOrders (2,950 ms)
|   +-- Hikari pool acquire (2,100 ms)
|   +-- JDBC SELECT orders (90 ms)
|   +-- Redis GET user-summary (60 ms)
|   +-- JSON mapping (35 ms)
+-- HTTP response serialization (40 ms)
~~~

When spans nest or execute concurrently, **never sum every span duration**—that double-counts overlapping wall time. Follow the **critical path**, i.e., the chain gating completion. For parallel spans A and B, wall time tracks closer to `max(A, B)` than `A+B`, whereas sequential waits sum directly.

**Do not confuse "self time" with CPU execution:** time outside child spans can stem from queueing, locks, uninstrumented network calls, or instrumentation gaps.

### 9.2. Comparing Slow vs. Normal Traces

| Span/Metric | Normal Request | Slow Request | Hypothesis |
| --- | ---: | ---: | --- |
| HTTP total | 320 ms | 3,100 ms | Tail spike confirmed |
| Hikari acquire | 5 ms | 2,100 ms | Pool saturation / held connections |
| SQL execution | 80 ms | 90 ms | Query itself is barely slower |
| Redis GET | 50 ms | 60 ms | Redis unchanged |
| JVM GC pause | 2 ms | 2 ms | GC not the primary driver |
| Hikari pending | 0 | 140 | Threads queueing for DB connections |

This leads cleanly to inspecting **active/idle/pending/max pool size**, long transactions, and leaks—rather than blindly tuning SQL indexes simply because the endpoint touches RDS.

### 9.3. Slow Traces with Zero Errors

An HTTP 200 taking 12 seconds still badly violates SLO. Filter traces by **duration threshold** even when `status=OK`. Conversely, an HTTP 503 failing in 10 ms is not good performance; evaluate error rates alongside latency to prevent fast-fail distortions.

### 9.4. Incomplete Traces on Timed-Out Requests

Client/gateway timeouts often leave backend Java/DB work running in flight. Traces may show server/downstream spans finishing after the gateway gave up, or partial traces if canceled early. Verify:

- Did the client cancel the request?
- Does Java/Spring propagate cancellation/deadlines downstream?
- Are JDBC/socket/query timeouts bounded?
- Are threads/connections held after the caller disconnects?
- Do gateway/client retries generate duplicate load?

Do not raise a 504 timeout to 120 seconds just to turn error graphs green if users suffer intolerable waits and thread pools fill up.

## 10. Isolating Java Bottlenecks: JVM, Threads, HikariCP, and RDS

### 10.1. JVM Evidence Matrix

| Metrics / Symptoms | Suspects | Corroborating Evidence |
| --- | --- | --- |
| High JVM CPU + rising p95 | Hot code paths, serialization, compression, GC | CPU profiler, thread CPU, GC logs, span self-time |
| Rising GC pauses + high heap/old-gen | Memory pressure, allocation rate, leaks | GC pause histograms, heap occupancy, allocation profiles |
| Low CPU, busy request threads, maxed DB pool | I/O, locks, DB pool waits, held connections | Hikari active/pending, thread dumps, transaction lengths |
| ACK Pod CPU throttling | Low CPU limits, node contention/quota | Pod throttling metrics, node allocatable, requests/limits |
| Growing thread pool queue | Overloaded executor or slow downstream | Active/queued/rejected counts, downstream spans |
| High disk I/O, blocking logs | Excessive logging, I/O contention, filesystem waits | Per-node I/O, log throughput, disk latency |
| OOMKilled / Pod restarts | Memory limit/buffers/caches, JVM heap cap | Pod events, `lastState`, JVM max heap |
| Rising RDS slow queries | Query plans, locks, DB CPU/I/O | RDS slow SQL, execution plans, lock metrics |
| Fast RDS SQL yet high Hikari pending | Pool queueing, long transactions, connection leaks | Hikari metrics, pre-SQL spans, transaction paths |
| Errors rise when enlarging pool | RDS `max_connections`/quota hit | RDS connections, DB CPU, `replicas × pool` |

Always correlate against the **exact ECS/Pod, release, and UTC window**. High CPU on an ACK node might belong to another Pod entirely.

### 10.2. Read-Only Checks on ECS/Pods

On Linux ECS over an authorized session:

~~~bash
date -Is
uptime
free -h
df -h
df -i
ps -eo pid,etime,%cpu,%mem,cmd | grep '[j]ava'
ss -s
# Read recent lines only under authorized log access:
journalctl -u orders-api --since '15 minutes ago' --no-pager -n 100
~~~

On ACK with the authorized context/namespace:

~~~bash
kubectl -n orders-prod get pods -l app=orders-api -o wide
kubectl -n orders-prod top pods
kubectl -n orders-prod describe pod <POD_NAME>
kubectl -n orders-prod logs <POD_NAME> --tail=100
kubectl -n orders-prod get events --sort-by=.lastTimestamp
~~~

`kubectl top` requires an active metrics API, which not every cluster exposes. Outputs may print hostnames and sensitive log lines, so **sanitize before sharing**. Avoid taking full production heap dumps casually—they can contain secrets, consume disk, and freeze the JVM.

Where JDK diagnostics exist, approved workflows can use `jcmd` or **ARMS Arthas Diagnostics** to inspect method execution/stacks without leaving heavy continuous profiling running everywhere. [ARMS Arthas diagnostics](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/arthas-diagnostics).

### 10.3. HikariCP Pool Wait vs. Query Execution

A Spring Boot request can break down like this:

~~~text
HTTP thread receives request
  -> transaction starts
  -> waits to acquire connection from Hikari: 2,400 ms
  -> executes SQL on RDS: 35 ms
  -> receives and deserializes rows: 20 ms
  -> returns response
~~~

Looking solely at RDS slow-SQL logs shows 35 ms and leaves the 2+ second API delay unexplained. **Connection acquisition happens outside SQL execution time.** Inspect `hikaricp.connections.active`, `idle`, `pending`, and `timeout` where exported.

Audit aggregate capacity:

~~~text
maximumPoolSize per Pod = 20
Max Pods = 15
Max app-pool connections = 20 × 15 = 300 connections
~~~

This excludes background jobs, migrations, admin clients, and sibling services. Bumping `maximumPoolSize` from 20 to 50 across 15 Pods jumps theoretical connections from 300 to 750, risking RDS collapse if `max_connections` and capacity are ignored.

Common causes of high pool pending counts:

- Long-lived transactions holding connections while making HTTP calls or doing CPU work.
- Code failing to release connections promptly.
- DB failover causing new connections to stall or drop.
- Undersized pool relative to **measured load** (enlarging helps only if RDS has spare capacity).
- Web executor accepting excessive concurrency, creating downstream queues.
- Lock contention or giant result sets holding connections while average slow-log metrics obscure the wait.

### 10.4. RDS: Combining Traces and Service Metrics

When JDBC spans **actually execute slowly**, check:

| RDS Evidence | Sound Interpretation |
| --- | --- |
| Rising CPU and SQL elapsed time | Query plan regression or traffic growth; inspect slow logs/SQL insights |
| Connections hitting cap | Too many Pods/pools or leaks, not necessarily DB CPU |
| Rising lock waits | Transaction contention; analyze locking chains |
| Rising IOPS/I/O latency or disk full | Storage bottleneck, table scans, disk throughput, or backups |
| Failover/maintenance near spike | Dropped connections, reconnect storms, and retry tails |
| Normal RDS metrics yet slow app JDBC span | Pool wait, DNS/TCP/TLS/networking, or faulty instrumentation |

**Never alter IP whitelists to fix slow SQL** when TCP/TLS/auth already succeed. Never resize or restart RDS without first checking query, connection, and timeline metrics—such changes impact data and availability.

### 10.5. Retries and Timeout Budgets

Suppose a downstream HTTP client sets `readTimeout=10s` with 3 retries while the user-facing HTTP timeout is 5 seconds. Without deadline propagation, Java threads stay tied up for 30+ seconds hammering a failing dependency.

Design controls:

- End-to-end deadlines matched to request SLOs.
- Separate connect and response timeouts per dependency.
- **Bounded retries** for transient errors using exponential backoff and jitter.
- Circuit breakers, bulkheads, and concurrency caps to block retry storms.
- Retry writes only with an **idempotency key** or commit-status reconciliation.
- Track retry counts, timeouts, and queue waits as first-class latency signals.

When tuning timeouts, evaluate thread, connection, and backlog impact; raising timeouts may temporarily hide 504s while degrading user wait times and throughput.

## 11. Isolating Cloud-Layer Bottlenecks: ALB, VPC, ECS, ACK, SAE, OSS, and MQ

### 11.1. ALB and Client/Network

If **ALB `upstream_response_time` is low** while client-perceived latency is high:

1. Measure via Browser DevTools: DNS lookup, TCP connect, TLS handshake, TTFB, content download.
2. Compare from two distinct network vantage points using identical route, payload, and status.
3. Inspect CDN/WAF, DNS, certificates, proxies, and response sizes.
4. Check `request_time`, `read_request_time`, `write_response_time`, and `tcpinfo_rtt` where available.
5. If `request_time` is high while upstream time is low, check request body reading, response writing, slow clients, routing, and edition-specific fields.
6. For pre-HTTP/TLS failures, ALB access logs may **not exist**; do not infer zero traffic from empty logs.

Illustrative `curl` check from an **authorized** host:

~~~bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 15 \
  --write-out 'status=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/api/orders'
~~~

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from start**, not additive segments. Subtract adjacent timestamps to isolate stages; `time_appconnect` typically covers TCP + TLS for HTTPS.

Never use `curl -k` to "prove" healthy TLS. Verify valid cert chains and SNI properly, and never bypass TLS checks in production.

### 11.2. VPC, AZ, NAT, and Network Paths

Symptoms pointing toward networking:

- Only Pods on one node/AZ run slowly.
- High TCP connect time paired with low backend service time.
- Rising retransmissions, packet drops, or DNS timeouts.
- Fast calls from internal ECS yet slow calls over Internet/WAF/CDN.
- Calling OSS/RDS via cross-region or public endpoints unnecessarily.

Check **VPC, vSwitches, route tables, security groups, network ACLs, NAT, and private endpoints**, alongside egress/bandwidth caps. Security group blocks typically cause timeouts or resets rather than smooth latency increases—confirm via TCP evidence.

Never open `0.0.0.0/0` or alter production routes experimentally. If packet capture is truly required, obtain approval, tightly scope filters, and mask payloads.

### 11.3. ECS: Per-Instance Saturation vs. Average CPU

- Check CPU per **instance** and **process**, not just scaling-group averages.
- Review network packets/throughput, disk I/O, file descriptors, TCP sockets, and listen backlogs.
- Check whether the ECS instance family throttles network burst credits or baseline bandwidth.
- Inspect JVM GC, process thread states, and kernel logs.
- One degraded instance in a server group drags down p99 as long as ALB routes traffic to it.

If only one ECS instance shows elevated p99, compare its build/runtime/config and AZ placement before scaling out the entire group.

### 11.4. ACK: Pods, Nodes, CPU Throttling, and Scheduling

On ACK:

- Slice Pod metrics by `pod`, `node`, and `topology.kubernetes.io/zone`.
- Inspect Pod CPU throttling (cAdvisor/Prometheus), CPU/memory limits, JVM max heap, and Pod restarts.
- Check node allocatable capacity, taints, requests/limits, HPA/cluster autoscaler, Pending Pods, and Pod IP availability.
- Watch for warm-up/cold-start Pods or liveness-probe restart loops inside a Deployment.
- Use `topologySpreadConstraints` or affinity thoughtfully when one AZ degrades, without blindly shifting production Pods before knowing the cause.

**Running/Ready does not equal "fast enough."** Lightweight health endpoints stay green even while real business APIs stall on JDBC pools or CPU throttling.

### 11.5. SAE: Instance Lifecycle and Scaling

On Serverless App Engine (SAE), inspect:

- Application monitoring, change orders, instance health, and deployment revisions.
- Request rate, latency, instance count, CPU/memory, and autoscale timing.
- Java startup, runtime image/JDK, health path, VPC/vSwitch, and dependency links.
- Freshly warmed instances vs. steady instances.
- SAE-managed VPC/RAM/secret settings on RDS/Redis timeouts.

Do not assume ACK `kubectl` workflows apply to SAE; SAE is a distinct managed runtime. Diagnose through SAE's supported console, APIs, and runtime logs.

### 11.6. OSS and Tair/Redis

**OSS:** track `GetObject`/`PutObject` latency, SDK retries, payload sizes, multipart concurrency, timeouts, region/endpoint, and network path. Downloading large objects slows responses even when Java CPU stays low. For browser presigned URLs, measure browser-side transfer and check CORS/TLS independently—Java logs do not capture direct browser downloads.

**Tair/Redis:** track hit ratio, command latency, connections, slow logs/hot keys, failovers, and timeouts. A cache miss storm sends thousands of queries straight to RDS and spikes p99 even while Redis p95 stays low. Measure **app-level cache hits/misses**, not just single `GET` durations.

### 11.7. Message Queue and Asynchronous Latency

With MQ, clients may get HTTP 202 immediately while business completion finishes minutes later. Beyond HTTP p95, measure:

- Queue backlog depth and **age of oldest message**.
- Producer publish, broker accept, consumer start, and consumer ack/commit timestamps.
- Retry counts, DLQ traffic, connection errors, and consumer throughput.
- Total **event end-to-end latency** from event creation until business completion.

~~~text
event_latency
  = consumer_completed_at - event_created_at
queue_wait
  = consumer_started_at - message_enqueued_at
processing_time
  = consumer_completed_at - consumer_started_at
~~~

Across hosts, enforce NTP sync and UTC normalization. When messages retry multiple times, track both attempt count and original `event_id`—never overwrite original creation time with the retry timestamp.

## 12. Diagnostic Patterns Across Metrics, Logs, and Traces

| Metrics Signal | ALB/SLS Logs | ARMS Traces | Next Investigation Branch |
| --- | --- | --- | --- |
| p95 rises, steady QPS, low CPU | High upstream response across backends | High Hikari acquire, fast SQL | Pool wait / long transactions / concurrency |
| p95 rises alongside RDS CPU/slow SQL | Slow DB-heavy routes | Slow SQL spans | Query plans / indexes / locks / RDS capacity |
| p99 spikes on a single ECS/Pod | One `upstream_addr` outlier | Locally slow Java spans | Node/Pod CPU throttling, GC, config, AZ |
| High client p95, fast ALB request | Normal ALB log timings | Fast app server spans | DNS/TLS/CDN/client/body size |
| Rising 504s with QPS | Upstream near timeout | Repeated downstream retries | Saturation, retry storm, timeout budgets |
| Fast errors, clean success p95 | Rising 503/429s | Circuit breaker fast-fail | Error SLIs, capacity, failing dependency |
| Fast API, growing queue lag | Fast HTTP 202s | Fast producer, slow/missing consumer spans | MQ backlog / consumer processing |
| Only one route slows post-deploy | Concentrated on one URI/route | High self-time in new business method | Code regression, algorithm, serialization |
| Traces look fast yet logs look bad | ALB shows many slow calls | Only biased sampled traces | Sampling/trace completeness; measure full population |
| Metrics empty while logs flow | SLS logs active | ARMS shows No Data | Agent/exporter/discovery; app is not necessarily down |

### 12.1. Example A — JDBC Pool Starvation

Suppose:

~~~text
Baseline:
  /api/orders p95 = 320 ms
  Hikari pending = 0
Incident:
  /api/orders p95 = 3,100 ms
  ALB upstream p95 = 2,800 ms
  Hikari pending = 140
  Hikari active = max (20)
  RDS slow SQL: no notable rise
Trace:
  HTTP root = 3,100 ms
  Hikari acquire = 2,100 ms
  SELECT = 90 ms
~~~

**Testable conclusion:** delay happens **before** SQL execution while waiting on the connection pool. Investigate long transactions, leaks, concurrency, Pod count, Hikari max pool, and DB connection limits—**do not** start by rewriting indexes or blindly inflating pools.

Mitigation may involve bounding concurrency or rolling back code holding long transactions (if data-compatible). Verify via falling Hikari pending counts, recovered p95, and steady business success rates.

### 12.2. Example B — Single-AZ CPU Throttling

~~~text
ALB overall p95: 300 ms -> 1,200 ms
AZ A backend p95: 350 ms
AZ B backend p95: 3,500 ms
ACK Pod CPU throttling in AZ B: spiking
App traces: high self-time on AZ B Pods
RDS metrics: unchanged
~~~

**Hypothesis:** CPU limits/placement/capacity in AZ B drive slowness. Verify across multiple Pods, comparing requests/limits, node utilization, GC, and release versions (a canary release on AZ B could also trigger code regression). Never dump 100% of production traffic onto AZ A without confirming headroom.

### 12.3. Example C — Cache Stampede Causing DB Slowdown

~~~text
Tair hit ratio: 97% -> 50%
RDS read QPS: jumped 4x
RDS CPU/connection utilization: rising
ALB upstream latency: rising
Trace: cache miss -> many long JDBC SELECTs
Deploy: cache key format changed prior to incident
~~~

**Hypothesis:** cache key change triggered mass misses and pushed load onto RDS. Rule out Redis engine failure via cache error metrics and key-version logs. Mitigation may roll back key format (if compatible) and add TTL jitter, single-flight coalescing, or backpressure—never disable caching wholesale.

### 12.4. Example D — Large Response Body Slowing Clients

~~~text
Browser total time: 5,000 ms
ALB request_time: 4,600 ms
ALB upstream_response_time: 180 ms
body_bytes_sent: large
Java root server span: 150 ms
Mobile network: low download throughput
~~~

**Hypothesis:** client response download dominates total time. Verify read/write timing fields, response sizes, CDN/WAF, compression, and real client links. Do not upgrade ECS CPUs or RDS pools merely because browsers take 5 seconds.

### 12.5. Example E — Lost Trace Context Across Async Processing

~~~text
ALB request_time: 3.0 s
Root trace server span: 200 ms
Application log: task submitted, followed by worker timeout
Worker logs: missing trace_id
MQ queue age: climbing
~~~

**Hypothesis:** the endpoint triggers async work whose business completion sits outside the HTTP root span, and context was not propagated. Instrument consumers/workers, propagate standard trace headers, and track event end-to-end latency. Never conclude from a 200 ms HTTP span that user workflows finish in 200 ms.

## 13. Validating Hypotheses and Avoiding False Conclusions

### 13.1. Evidence Worksheet

| Step | Hypothesis | Expected If True | Test | Result | Decision |
| --- | --- | --- | --- | --- | --- |
| 1 | DNS/TLS bottleneck | High client connect/TLS timings | `curl -w` and browser waterfall | ... | Keep / reject |
| 2 | Slow ALB forwarding | Gap between `request_time` and upstream time | ALB/SLS log fields | ... | Keep / reject |
| 3 | Slowness isolated to Pod B | Skewed latency across backends/Pods/AZs | Backend + Pod labels | ... | Keep / reject |
| 4 | Hikari pool exhaustion | High pending count, long acquire span | ARMS + Micrometer | ... | Keep / reject |
| 5 | Slow SQL | Rising SQL span / slow queries | RDS / ARMS | ... | Keep / reject |
| 6 | Incident resolved | p95 + error rate return to baseline | Synthetic probes + metrics | ... | Accept |

**Require at least one hypothesis to be explicitly refuted by evidence.** Writing "RDS is slow because Java timed out" is speculation, not diagnosis.

### 13.2. Three Particularly Dangerous Mistakes

1. **Correlation does not automatically prove causation.** Rising latency after a deploy could coincide with a traffic spike or RDS maintenance. Check per-version splits and run discriminating tests.
2. **Averages hide tails.** Average CPU of 25% can mask one throttled Pod or p99 spikes every 100 requests. Inspect per-instance metrics, histograms, and time windows.
3. **Sampled traces do not represent total traffic.** Computing p95 over ARMS slow-sampled traces yields skewed statistics. Compute SLIs over full request metrics/logs and use traces to inspect paths.

### 13.3. Evidence-Backed Remediation Actions

| Mitigation | Appropriate When | Risks to Control |
| --- | --- | --- |
| Halt rollout / canary | Degradation aligns cleanly with release | Preserve evidence from the failing version |
| Drain slow Pod/instance | Single backend degraded with spare cluster capacity | Removing replicas can overload remaining instances |
| Roll back artifact | Prior version is DB/schema-compatible and approved | Never roll back blindly across breaking DB migrations |
| Add capacity | CPU/node saturation confirmed | Cold starts, quotas, DB connection storms |
| Tune pool / timeouts | Metrics prove bottleneck and load tests pass | Over-sizing amplifies downstream failures |
| Enable circuit breaker / rate limit | Downstream overloaded and needs shedding | Lowers immediate completion rate; notify stakeholders |
| Adjust caching | Cache stampede confirmed | Stale reads or renewed DB stampede on invalidation |
| Query / index tuning | Slow SQL reproduced with verified execution plan | Migration/index table locks and data impact |

High-risk changes require formal approval and rollback steps; never loosen RAM, SGs, whitelists, or bucket ACLs just to probe latency without network/auth evidence.

## 14. Latency Isolation Runbook for Spring Boot on Alibaba Cloud

### 14.1. Entry Criteria and Permissions

Trigger this runbook when an approved threshold is breached, for example:

- `GET /api/orders` p95 > 800 ms continuously for five minutes **with sufficient sample volume**.
- HTTP 5xx exceeds threshold or error budget burn spikes abnormally.
- Multiple users report slow checkout/order completions with request IDs and timestamps.
- Queue age climbs even though the HTTP producer returns quickly.

Before taking action:

1. Identify the account, region, environment, ALB ID, ECS/ACK/SAE app, and RDS instance.
2. Lock the incident ID and **UTC time window**.
3. Confirm on-call responder, read-only diagnostics access, and who approves rollbacks/scaling/changes.
4. Capture baseline metrics for the identical route, method, status mix, and load level.
5. Do not capture raw payloads, credentials, or unnecessary PII.

### 14.2. Runbook Tree (Pseudocode)

~~~yaml
# PSEUDOCODE RUNBOOK, NOT AN EXECUTABLE OOS TEMPLATE.
name: investigate-orders-api-latency
service: orders-api
environment: prod
entry:
  route: GET /api/orders
  symptom: "p95 > agreed SLO threshold"
  min_sample_count: "defined by service owner"
  time_window: "UTC start/end"
  incident_id: "INC-EXAMPLE"
read_only_steps:
  - check: "ALB QPS, 5xx, p95 and target health"
  - check: "ALB access logs: request_time, upstream_response_time, upstream_addr"
  - check: "ARMS slow versus normal traces for the same route"
  - check: "SLS application logs by trace_id / request_id"
  - check: "ECS/ACK/SAE host, pod and deployment metrics"
  - check: "Hikari pending, RDS SQL/connections, Tair/OSS/MQ metrics"
branch:
  - if: "Client slow, ALB request time normal"
    investigate: "client DNS/TLS/CDN/network/body transfer"
  - if: "ALB upstream high and JDBC acquire high"
    investigate: "Hikari pool, connection lifetime, long transaction"
  - if: "ALB upstream high and SQL span high"
    investigate: "RDS lock/slow SQL/IO/CPU"
  - if: "Only one backend/AZ high"
    investigate: "node/pod CPU/GC/route/release version"
  - if: "Traces missing"
    investigate: "agent, sampling, context, logs/index"
mitigation:
  approval: "incident commander/change approver"
  options:
    - "pause rollout"
    - "safe rollback or traffic shift"
    - "approved capacity/concurrency changes"
verification:
  - "external synthetic request with same route"
  - "p95, error rate, QPS, downstream pool return to baseline"
  - "read-only business test and data consistency"
  - "observe for an agreed stability window"
exit:
  - "write evidence, actual cause, action items and limitations"
~~~

### 14.3. First 15 Minutes Sequence

**Minute one: confirm whether users can still transact.** Compare live 5xx, success rate, and p95 against SLO. If data corruption or total outage threatens, engage the incident commander before profiling.

**Next: isolate the slow segment.** Compare client-facing vs. upstream ALB fields, verify backend health, top routes/targets, and single-AZ skew.

**Then: compare one slow trace with one normal trace.** Locate the span or uninstrumented gap driving the critical path, then corroborate via SLS logs carrying the same trace ID and dependency metrics.

**Pick one primary hypothesis**, test it read-only to confirm or refute, then execute a safe mitigation. Never change timeouts, DB pools, and instance counts all at once—you won't know what worked and may trigger new failures.

### 14.4. Incident Closure Criteria

Close a latency incident only when:

- Synthetic probes over the **user-facing path** succeed with valid payloads.
- Error rates and key-route p95/p99 remain acceptable across a **statistically sufficient observation window**.
- Hikari/RDS/ACK/ALB/queue saturation stops worsening.
- Zero unreconciled writes or duplicate transactions remain.
- Timeline, actions taken, proven root cause (or remaining unknowns), and follow-up owners are documented.

Never close an incident simply because `systemctl` is active, Pods show Ready, or `curl localhost` returned HTTP 200.

## 15. Hands-On Lab: Inject Delay and Isolate via Metrics–Logs–Traces

### 15.1. Lab Topology

A **sandbox** running Spring Boot `latency-demo` on ECS or ACK (swap ALB for a lab HTTP gateway if budget-constrained). Connect telemetry:

- **ALB** shipping access logs to SLS where available.
- **Spring Boot** configured with Actuator/Micrometer and the ARMS Java agent or OpenTelemetry exporter.
- **SLS** ingesting application logs with `trace_id`, `span_id`, `service`, `route`, and `latency_ms`.
- **CloudMonitor/ARMS** charting request rate, p95, errors, and resource usage.
- **Sandbox RDS** or a mock dependency injecting delay—never touch production databases.
- Generate bounded load solely within lab quotas and authorized endpoints.

**Cost note:** ALB, ECS/ACK, RDS, ARMS, SLS, and network traffic accrue charges. Set tight lab budgets/retention, time-box runs, and delete test resources when finished.

### 15.2. Creating Two Distinct Request Paths

Sandbox-only demo controller:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class DemoLatencyController {

    @GetMapping("/lab/quick")
    public String quick() {
        return "ok";
    }

    @GetMapping("/lab/slow")
    public String slow(@RequestParam(defaultValue = "500") long delayMs)
            throws InterruptedException {
        // Bound delay to avoid unbounded sleeping.
        long boundedDelay = Math.max(0, Math.min(delayMs, 2000));
        Thread.sleep(boundedDelay);
        return "ok";
    }
}
~~~

`Thread.sleep` inside an HTTP handler is **strictly for controlled lab latency injection**. Never ship such an endpoint to production, as it pins servlet threads and risks DoS under load.

To demonstrate an actual **dependency span** beyond self-time, run a mock service on a second port and call it via an instrumented HTTP client (or emit a custom span per Section 8.3); label it clearly as a mock, not real RDS.

### 15.3. Controlled Load Generation

Run a few manual GETs first, then run a rate-limited load test (k6, JMeter, or an approved equivalent) targeting the **sandbox endpoint**. Run these scenarios:

| Case | Request | Expectation |
| --- | --- | --- |
| Baseline | `GET /lab/quick` | Low p50/p95, near-zero errors |
| Injected latency | `GET /lab/slow?delayMs=700` | p95 rises roughly by injected delay before queueing |
| Tail latency | 95% quick, 5% slow | p95 vs. p99 diverge depending on sample count and estimator |
| Controlled overload (lab-capped) | Capped concurrency ramp | Shows thread/queue saturation and rising errors |

Never treat `700 ms` as a rigid benchmark target since network, JVM, cold starts, and telemetry overhead affect totals. Wait for metric windows to stabilize after stopping load.

### 15.4. Collecting Metrics and Logs

1. Record baseline QPS, success rate, p50/p95/p99, and CPU for `/lab/quick`.
2. Exercise `/lab/slow`, then check ALB `request_time` and `upstream_response_time` (in seconds).
3. Query the SLS Logstore filtered by `request_uri` and UTC window.
4. Run `approx_percentile` to compare p95 and sample counts across both routes.
5. Verify app logs carry `trace_id` and `latency_ms`.
6. Check runtime metrics: CPU stays **flat despite sleeping**, while thread utilization shifts.

### 15.5. Collecting Traces and Comparing Normal vs. Slow

1. Open **ARMS Trace Explorer** for the matching app/region/time range.
2. Filter `/lab/slow` with duration > 500 ms (or adjusted threshold).
3. Inspect a trace and record parent/server span duration.
4. Without custom sleep instrumentation, observe a long root span with short/no child spans—explain the **uninstrumented gap** rather than guessing CPU load.
5. With a mocked HTTP downstream span, inspect child span duration and map the critical path.
6. Find the matching application log in SLS via trace ID.
7. Compare trace timestamps against ALB access logs and `request_id` if forwarded; note any sampling gaps.

### 15.6. Practicing Other Decision Branches with Simulated Evidence

To practice without breaking production, work through these telemetry scenarios:

**Hikari case:** app p95 = 3.1s, pool acquire = 2.1s, SQL = 90 ms, pending = 140. Follow the pool branch, not index tuning.

**ALB/client case:** client = 5s, upstream = 180 ms, large response body. Follow client/gateway/transfer transfer branch, leave RDS untouched.

**ACK case:** one AZ shows p95 = 4s and Pod CPU throttling while sibling AZs stay healthy. Investigate Pod/node/release/capacity skew.

**Missing trace case:** SLS logs slow requests while ARMS has zero traces. Audit agent/sampling/context before claiming traffic bypassed the app.

### 15.7. Acceptance Evidence Checklist

| Criterion | Required Evidence |
| --- | --- |
| Latency defined | User-facing vs. ALB vs. app vs. dependency with units |
| Baseline & timing | UTC window, route, method, sample counts |
| Complete metrics | p50/p95/p99, QPS, errors, saturation before/during/after |
| ALB/SLS logs | `request_time`, `upstream_response_time`, backend/URI where applicable |
| Trace Explorer | Slow/normal traces, critical path, and sampling notes |
| Correlation | Trace ID or verified link between request logs and traces |
| Hypotheses | At least one hypothesis explicitly **refuted** |
| Mitigation | Sandbox-only or approved action with before/after records |
| Post-verification | p95/error rate restored within acceptance criteria |
| Safety | Zero tokens/passwords/PII; production untouched |

### 15.8. Result Report Template

~~~text
Lab: latency-demo
Time: UTC time window
Entry route: /lab/slow
Request count: N
Baseline p95: ... ms
During p95: ... ms
Recovered p95: ... ms
ALB request_time p95: ... s
ALB upstream_response_time p95: ... s
ARMS critical path: ...
Top suspect: ...
Rejected hypotheses: ...
SLS logstore/time/index: ...
Sampling and missing span notes: ...
Mitigation: ...
Verification: ...
Owner and next action: ...
~~~

Never fabricate numbers and label them "measured." Label mock datasets clearly as **illustrative figures**; only report real dashboard/log measurements when actually running the lab.

## 16. Common Pitfalls

| Pitfall | Consequence | Correct Approach |
| --- | --- | --- |
| Using average latency instead of p95/p99 | Hides tail-latency suffering | Inspect histograms and sample counts |
| Summing p95 across Java, RDS, Redis | Statistically wrong; ignores parallel spans | Measure per-request end-to-end and critical path |
| Summing parent + child span durations | Double-counts overlapping time | Respect nesting, overlap, and self-time |
| Assuming low CPU means no bottleneck | Misses pool waits, I/O, locks, queues | Check saturation metrics and trace spans |
| Assuming ALB `request_time` covers client DNS/TLS | Blames wrong hop | Respect exact measurement boundaries |
| Mixing ALB seconds with milliseconds | 1,000x calculation errors | Standardize units across dashboards/reports |
| Computing p95 from sampled slow traces | Biases distribution upward | Compute SLIs from full metric/log populations |
| Checking only one Pod or zone | Misses backend skew | Slice by instance, AZ, and version |
| Not tagging release SHA | Cannot isolate release regressions | Propagate sanitized `service.version` |
| Using `customerId` as a metric label | Cardinality explosion, cost, PII risk | Use route templates and low-cardinality labels |
| Skipping SLS field indexes | Queries fail to match data | Verify field-level indexes and ingestion |
| Treating absent logs as zero traffic | Misses pre-HTTP TLS failures or sampling | Audit logging, networking, and client timing |
| Double Java instrumentation | Duplicate traces and extra spend | Align agent/exporter setup and test |
| Dropping trace context across async calls | Broken critical paths | Propagate W3C context and message headers |
| Raising timeouts blindly on 504s | Pins threads and prolongs outages | Isolate root cause and enforce bounded deadlines |
| Enlarging Hikari pools without checking RDS | Exhausts `max_connections` | Budget `replicas × pool` across cluster |
| Restarting JVM before gathering evidence | Destroys thread/trace state | Capture logs/metrics/safe diagnostics first |
| Verifying fix only via `localhost` health | External ALB traffic stays broken | Run synthetic probes along the client path |
| Ignoring telemetry cost | Runaway SLS/ARMS spend and retention issues | Tune sampling, indexes, retention, and budgets |
| Logging request bodies or signed URLs | Exposes secrets and PII | Redact and enforce least privilege |

## 17. Production Latency Investigation Checklist

- [ ] Incident ID, user impact, SLO, route/method, and UTC timestamp captured.
- [ ] Baseline and incident windows collected with adequate request counts.
- [ ] All four signals—**latency, traffic, errors, saturation**—reviewed rather than CPU alone.
- [ ] p50/p95/p99 applied properly without summing percentiles or averaging instance p95s.
- [ ] Client timings compared against ALB request/upstream times with normalized units.
- [ ] ALB access logs confirmed enabled with populated Logstore and field indexes.
- [ ] Segmented by route, status, backend, release/region/AZ where data supports it.
- [ ] Representative slow and normal traces selected from identical populations.
- [ ] `trace_id`, `span_id`, and `request_id` correlate logs and traces reliably.
- [ ] Critical path, self-time, and uninstrumented gaps identified.
- [ ] Hikari/DB, JVM/GC, ACK/SAE/ECS, and OSS/Redis/MQ investigated along proper branches.
- [ ] Sampling rates, ingestion lag, and data gaps explicitly documented.
- [ ] At least one weak hypothesis **refuted** by test evidence.
- [ ] Mitigations/rollbacks approved without loosening security controls to probe latency.
- [ ] Post-fix external endpoint probes, p95/errors/QPS, and dependency health verified.
- [ ] Timeline, root cause, evidence limitations, and action items archived.
- [ ] Telemetry retention, cost, and PII handling reviewed.

## 18. Self-Check Questions

1. Which three distinct questions do metrics, logs, and traces answer when a Java API slows down?
2. If ALB reports `request_time=2.4` while Java logs `latency_ms=2400`, is ALB 1,000x slower?
3. Why can't you add JDBC p95 and Redis p95 to obtain HTTP p95?
4. What do 20% CPU, Hikari pending = 140, and SQL execution = 30 ms suggest?
5. When backend `upstream_response_time` is low yet client total time is high, which layer should you investigate?
6. Why is p99 over 20 requests far less trustworthy than p99 over tens of thousands?
7. If ARMS captures many slow traces, can you compute system-wide p95 directly from them?
8. Does a 2.8s root trace with 0.2s of child spans prove the remaining 2.6s was CPU execution?
9. Why should you never put raw paths containing user IDs into metric labels?
10. If SLS returns zero results for a known slow request, what checks run before assuming it never happened?
11. What conditions must match when comparing Pod p95 across two AZs?
12. Why can latency spike during an RDS failover even after the instance looks healthy again?
13. Why is `Thread.sleep` inside an HTTP controller acceptable in a lab yet dangerous in production?
14. When an order-creation request times out, why is retrying without an idempotency key risky?
15. An HTTP producer returns 202 instantly while consumers take 3 minutes: what extra latencies must you measure?
16. After mitigation, are lower CPU and Ready Pods sufficient to close the incident?
17. Does enabling ARMS log analysis against SLS automatically ingest your application logs?
18. Can you query historical ALB traffic from yesterday simply by enabling access logs today?

**Suggested Answers:** (1) Metrics: trends/when/where; logs: discrete events/context; traces: per-request hop breakdown. (2) No—ALB uses seconds, Java uses milliseconds. (3) Percentiles do not sum linearly and spans may overlap. (4) Connection pool contention/held connections, not necessarily slow SQL. (5) Client/TLS/CDN/network/body transfer. (6) Small sample sizes produce noisy tails. (7) No, biased sampling distorts the distribution. (8) No—could be locks, queue waits, I/O, or missing instrumentation. (9) Cardinality explosion, cost, and PII leakage. (10) Logging enablement, field indexes, UTC window, Logstore, pre-HTTP failures, and sampling. (11) Identical route, status mix, traffic load, release, and payload profile. (12) Stale JDBC connections must reconnect and pools/retries can back up. (13) Ties up servlet threads and invites DoS/saturation. (14) The transaction may already have committed server-side. (15) End-to-end event latency, queue wait, and consumer processing time. (16) No—verify client-path p95, error rate, and real business operations. (17) No—collectors and Logstores must be configured separately. (18) No.

## 19. References

The official links below serve as lookup references for APIs, editions, and versions. Always verify against your exact **Alibaba Cloud region, ALB edition, ARMS agent version, and Spring Boot version** before applying in production:

1. [Alibaba Cloud — ALB access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs): `request_time`/`upstream_response_time` units, fields, SLS, and log boundaries.
2. [Alibaba Cloud — ALB latency FAQ](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/faq-about-alb): comparing client-facing vs. upstream latency.
3. [Alibaba Cloud — ARMS Trace Explorer](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/call-chain-analysis): filtering slow traces and analyzing durations and patterns.
4. [Alibaba Cloud — ARMS Query traces](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/query-traces): request/interface snapshots and trace details.
5. [Alibaba Cloud — ARMS log analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis): correlating business logs in SLS with trace IDs.
6. [Alibaba Cloud — ARMS traces and SLS logs](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/identify-business-exceptions-by-analyzing-traces-and-logs): linking logs to call chains.
7. [Alibaba Cloud — Custom OpenTelemetry Java instrumentation](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/use-opentelemetry-sdk-for-java-to-manually-instrument-applications): custom spans and trace context.
8. [Alibaba Cloud — ARMS Arthas Diagnostics](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/arthas-diagnostics): analyzing Java methods in controlled environments.
9. [Alibaba Cloud — SLS approximate functions](https://www.alibabacloud.com/help/en/sls/approximate-functions): `approx_percentile` and quantile queries.
10. [Alibaba Cloud — SLS create indexes](https://www.alibabacloud.com/help/en/sls/create-indexes): field-level indexing and log ingestion.
11. [Alibaba Cloud — CloudMonitor](https://www.alibabacloud.com/help/en/cms/): per-product metrics and alarms.
12. [Alibaba Cloud — ARMS product documentation](https://www.alibabacloud.com/help/en/arms/): Application Monitoring and distributed tracing.
13. [Alibaba Cloud — ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/): connections, slow SQL, failover, and monitoring.
14. [Alibaba Cloud — Container Service for Kubernetes (ACK)](https://www.alibabacloud.com/help/en/ack/): Pods, nodes, networking, and resource metrics.
15. [Alibaba Cloud — Serverless App Engine (SAE)](https://www.alibabacloud.com/help/en/sae/): application lifecycle and monitoring.
16. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, metrics, and tracing.
17. [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): W3C trace context across services and async hops.
18. [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): backend monitoring quantiles and aggregation caveats.
