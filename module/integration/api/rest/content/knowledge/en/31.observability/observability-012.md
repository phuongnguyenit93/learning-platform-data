# Trace Sampling, Label Cardinality Limits, and Storage Costs

## 1. Being Observable Does Not Mean Storing Everything

A REST API handles 300 requests/second, averaging 12 spans per request. Capturing every trace for a day produces:

\[
300\ \text{request/s}\times12\ \text{span/request}\times86\,400\ \text{s/day}
=311\,040\,000\ \text{span/day}.
\]

That excludes logs, metrics, span attribute payloads, network egress, indexing, replication, and retention. Meanwhile, tagging `http.server.requests` with `userId` across 100,000 users balloons time series into the hundreds of thousands or millions for just a handful of routes. "More detailed" telemetry can **overload the observability stack, spike bills, and slow down the application itself**.

This lesson belongs to the **Observability** chapter of module `INTEGRATION_API_REST`: REST API design by resource, URI, HTTP methods/status, data contracts, pagination, caching, idempotency, OpenAPI, authN/authZ, errors, and Java/Spring testing. The focus is not opening a dashboard, but **balancing diagnostic power, accuracy, security, and telemetry cost**.

After this lesson, you will be able to:

1. Distinguish **trace sampling**, **metric label cardinality**, and **log retention**.
2. Choose **head, parent-based, or tail sampling** based on failure modes and distributed request structure.
3. Use **HTTP route templates** instead of raw URIs, enforce tag budgets, and prevent PII leaks.
4. Configure **Spring Boot, Micrometer, OpenTelemetry, and Collector** illustratively, and test sampling decisions and series counts.
5. Estimate costs, spot skewed telemetry, and govern sampling changes during incidents.

**Core principle:** observability is a product with **SLOs, data policies, budgets, and failure modes**. Never let a broken collector or backend take down production API requests—and never slash sampling so aggressively that critical incidents leave zero evidence.

## 2. Metrics, Traces, and Logs Have Different Constraints

| Signal | Common Unit | Value for REST APIs | Primary Cost Drivers |
|---|---|---|---|
| **Metrics** | Time series per metric name + label set | Request rates, error rates, latency histograms, saturation, SLOs | **High-cardinality labels**, histogram buckets, many instances/regions |
| **Traces** | Traces of parent–child spans | Pinpointing slow/failing hops across gateway → API → DB → downstream | Captured request rate, spans/trace, attributes, retention/search indexing |
| **Logs** | Events with messages/fields/timestamps | Domain details, controlled audits, contextualized errors | Volume, long bodies/stack traces, indexing every field, retention |

**A trace ID appearing in a log** aids correlation, yet **does not prove the backend stored that trace**: head sampling may have dropped it, the exporter may have failed, or retention may have expired. Metrics measuring **actual observed requests** must generally count **all eligible requests**; deriving request or error rates from sampled spans without correction yields skewed figures and misses traffic spikes.

Signal attributes behave differently too:

- **Metric labels/tags** create a distinct series per unique value combination. `route="/v1/orders/{id}"` stays small; `orderId="o-123"` can reach millions.
- **Span attributes** do not directly spawn *Prometheus time series*, yet inflate trace size, indexing cost, and PII exposure—never treat that as license to attach raw tokens.
- **Log fields** may be indexed and access-controlled separately; logging `requestId` aids triage, whereas raw request bodies or JWTs leak data.
- **Exemplars** link a metric observation to a retained trace ID; exemplars also need cardinality, retention, and access-control policies rather than archiving every request ID.

### 2.1. Match the Signal to the Question

Suppose p99 latency on `GET /v1/orders/{id}` spikes after a deploy:

1. **Metrics** surface the latency/error climb sliced by route, method, status class, and region.
2. **Traces** of slow requests reveal 80% of duration sat inside a DB query or partner call.
3. **Logs** for investigated requests/operations supply business error codes or fallback decisions without leaking sensitive payloads.

Logging full bodies on every request just to calculate p95 latency picks the wrong signal. Counting requests per minute from 1%-sampled traces gives wrong totals. **SLO metrics and trace sampling must remain decoupled in definition**, even when emitted from shared instrumentation.

### 2.2. Observability Budgets Are Non-Functional Requirements

An operational policy should specify max active series, trace spans/s and bytes/s, log bytes/s, trace sampling rates, hot/cold retention, indexing limits, and acceptable drop bounds during exporter/collector outages. **Enforce budgets via tests and alerts** instead of waiting for month-end invoices.

No single sampling rate fits every system. A 20 RPS REST API can often keep 100% of traces cheaply; a 50,000 RPS service with deep fan-out needs deliberate sampling.

## 3. Trace Sampling: Probability, Parent Decisions, and Post-Completion Signals

A distributed trace may span `gateway` → `orders-api` → `inventory-api` → `database`. If each service decides completely independently, backends receive **traces missing parents or branches**. Design sampling hand-in-hand with **context propagation**.

### 3.1. Head Sampling

**Head sampling** decides right when the trace/span starts, before final latency or HTTP status is known:

~~~text
Request arrives at API
     |
     +-- pick trace ID & sampling decision (e.g., 10%)
     |         |
     |         +-- sampled: record & export spans
     |         +-- not sampled: can still propagate trace context
     |
     +-- handle request → response
~~~

Pros: low memory, bounded SDK CPU/network overhead, and predictable scaling under steady traffic. Cons: **failing or ultra-slow traces can be discarded** before anyone knows they went wrong. `traceIdRatioBased(0.10)` means **10% probability**, not strictly 1 out of every 10 requests; short windows show statistical variance and traffic cohorts vary.

**Never infer total HTTP 500 counts from sampled traces.** If 1% of traces are retained, zero errors in a small sample proves nothing about error-free behavior. Unsampled metrics remain the source of truth for counts and SLOs.

### 3.2. Parent-Based Sampling and `traceparent`

In W3C Trace Context, `traceparent` carries trace ID, parent ID, and trace flags. The low-order sampled bit conveys the upstream sampling intent to downstreams.

~~~http
GET /v1/orders/o-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Here `01` sets the sampled bit. **This bit is a trace-context signal, not identity proof and not a guarantee the backend saved spans.** External callers can craft `traceparent` headers; APIs **must never** let trace IDs or sampled flags grant access or toggle body/secret debug logging. Enforce context size and trust limits at ingress, resetting sampling policies at trust boundaries so clients cannot force 100% retention.

A **parent-based sampler** follows the incoming parent's sampling decision paired with a root policy for fresh traces (e.g., roots sample 10% and downstreams inherit to keep traces intact). Configure remote/local parent handling, W3C propagation, gateways, and background workers consistently—**if a parent was not recorded, an independent child policy can emit fragmented traces**.

### 3.3. Tail Sampling

**Tail sampling** defers the decision until the collector buffers spans for a trace over a wait window, then inspects:

- span status/error state;
- total duration / latency threshold;
- service, route, operation, or approved attributes;
- probabilistic sampling for healthy baseline traffic.

~~~mermaid
flowchart LR
    A["SDK emits spans needed for decision"] --> B["Collector groups by trace ID"]
    B --> C{"Error / slow / critical trace?"}
    C -->|Yes| D["Keep trace per policy"]
    C -->|No| E{"Random normal sample?"}
    E -->|Selected| D
    E -->|No| F["Drop before storage backend"]
~~~

Pros: retains far more error and slow traces than pure head sampling. Cons: **pays the cost of creating, transmitting, and buffering spans before deciding**—demanding RAM, `decision_wait` tuning, trace budgets, and late-span handling. Long-lived traces or spans split across collectors may get decided **before all data arrives**; tail sampling does not guarantee every error trace survives.

If spans of one trace scatter across collectors, a tail sampler sees **incomplete traces**. Multi-replica collector tiers normally require **trace-ID-aware load balancing/routing**; per-span round robin breaks tail sampling. Cap `num_traces`/memory and monitor dropped spans/traces, late arrivals, OOMs, and decision latency.

### 3.4. Adaptive / Policy Sampling and Sample Bias

Policies can boost sampling during error spikes, prioritize payment/checkout, or down-sample health checks. Beware **sampling bias**: retaining 100% of errors and 1% of successes inflates the error ratio inside stored traces. Attach policy/probability metadata and **never equate "errors in stored traces" with actual error rate**.

Reconstructing counts from probabilistic samples requires sound statistical weighting; outcome-dependent tail policies defy simple `1/p` multipliers. Full-population metrics remain standard for operations and SLOs.

## 4. Label Cardinality: One Small Dimension Multiplies Every Series

In time-series systems like Prometheus, one **series** equals a metric name plus **one distinct combination of label values**. Potential series scale as the product of distinct values across dimensions.

For example, a request-rate metric with 12 route templates, 5 status classes, 4 HTTP methods, 3 regions, and 2 outcomes:

\[
N_{\text{series}}\leq 12\times5\times4\times3\times2=1\,440.
\]

That is the **upper bound when every combination occurs**, not a guaranteed count. Adding `tenantId` with 4,000 values where each hits every combination expands potential series to **5,760,000**. Across multiple metrics, pod/instance tags, histogram buckets, and churn, costs multiply further.

### 4.1. Route Templates, Never Raw Paths or Queries

| Label | Example | Assessment |
|---|---|---|
| `http.route` | `/v1/orders/{id}` | Good: bounded and reflects the operation |
| `http.request.method` | `GET`, `POST` | Good: small set of standard methods |
| `http.response.status_code` | `200`, `404`, `500` | Usually bounded; `status_class` cuts cardinality further |
| `deployment.environment` | `production`/`staging` | Good if allowlisted |
| `region` | `ap-southeast-1` | Good with bounded regions |
| `tenant.id` | `t-8831` | Avoid as a broad metric label |
| `user.id` / `order.id` | Unique per user/order | **Very high**, PII risk and cardinality explosion |
| `url.full` / `http.target` | `/v1/orders/o-42?email=...` | **Dangerous**: unbounded values, leaks tokens/PII in queries |
| `error.message` / `exception.stacktrace` | Varies per failure | Never use as a label; use standardized error codes |
| `trace_id` / `request_id` | Nearly unique 128-bit/UUID | Never a metric label; use for trace/log correlation |

`GET /v1/orders/o-42` and `GET /v1/orders/o-43` must share `http.route="/v1/orders/{id}"` in route metrics. Never rely on fragile regexes like "replace all digits with `{id}`": URLs contain slugs, UUIDs, encoded slashes, and unmatched paths—use **framework handler mapping / route templates** with a fixed fallback like `UNKNOWN` for unmatched URIs.

**Security note:** server-defined route templates carry far less risk than caller URLs, though internal route names can still be sensitive—align dashboards with telemetry access permissions, and keep raw query params, bearer tokens, cookies, customer emails, and order IDs out of labels.

### 4.2. Histograms Spawn More Series Than Simple Counters

A classic Prometheus latency histogram with `B` **finite bucket boundaries** typically creates `B+3` series per label combination (adding `+Inf`, `_sum`, and `_count`). With 10 finite boundaries, 1,440 label combinations expand to ~**18,720 series** before adding instance/job tags. Native histograms and other backends encode differently; treat the classic formula as specific to classic Prometheus histograms.

Do not strip all buckets just to "save money": latency SLOs require distributions, and histogram p95/p99 accuracy depends on bucket placement. Pick boundaries near key SLOs, balancing resolution, series count, and traffic, and use recording rules/aggregation to keep dashboards snappy.

### 4.3. Active Cardinality and Churn Are Distinct Risks

- **Active series:** distinct label sets receiving data in the current window—driving RAM, indexes, and ingestion.
- **Series churn:** rate at which new label sets appear over time (e.g., attaching `request_id` spawns fresh series every request); even short-lived series bloat indexes and metadata quickly.
- **Histograms + exemplars:** keep histogram labels bounded; exemplars link traces cleanly yet should not be abused or kept without limits.

**Enforce cardinality budgets per metric and dimension, not just globally:** for example, cap `http.route` at 200 approved templates and `error_code` at 80 stable codes. If `route=UNKNOWN` spikes, investigate uninstrumented routes or scanner floods rather than opening raw-URI labels "to see better."

### 4.4. "Top N Tenants" May Be Needed Without Unbounded Labels

Product teams often want to see which tenants drive load. Never put all tenant IDs onto every HTTP request metric. Instead:

1. Aggregate by a bounded **service plan / tenant tier** for fairness metrics.
2. Use **billing/usage event pipelines** or access-controlled analytics tables for per-tenant counts.
3. For short-term debugging, query access-controlled logs/traces by tenant ID within retention limits.
4. If using exemplars, top-K, or a dedicated tenant metric, enforce allowlists, cap N, set TTLs, and budget cardinality separately.

**Hashing `tenantId` before putting it in a label** only obscures plaintext—it **does not reduce cardinality**: 100,000 hashes still create 100,000 label values.

## 5. Diagnostic-Priority Sampling Strategies

Sampling rates tune **trace volume**, not everything. A balanced REST API policy might look like:

| Traffic Class | Goal | Illustrative Policy |
|---|---|---|
| Normal catalog GETs | Observe distributed latency | Head 5–10% |
| Checkout / payment POSTs | Trace side effects reliably | Higher head rate or error/slow-biased tail |
| HTTP 5xx, downstream timeouts | Debug incidents | Tail policy keeps error traces within budget |
| Requests exceeding latency SLO | Spot bottlenecks | Tail keeps traces over threshold |
| Health / readiness | Avoid noise | Very low rate or unsampled traces; keep health metrics |
| Background jobs / webhooks | Observe async chains | Propagate/link context and sample per operation |

These percentages are **not universal defaults**. Measure RPS, spans/request, tail latency, ingest cost, error rates, and analytical needs. If critical errors are rare, 1% head sampling can miss them; if an error storm spawns millions of 5xxs, "tail keep 100% of errors" can topple the backend. Add **budget caps and adaptive shedding**, prioritizing by severity while keeping metrics and minimal logs intact.

### 5.1. Avoid the "1% Head + Tail Keep All Errors" Misconception

If the SDK **head-drops 99%** before exporting spans, a collector tail sampler **cannot rescue the 99% already dropped**. For tail sampling to inspect errors, upstream apps must send candidate spans/metadata to the collector (using higher head rates on critical routes or matching instrumentation). Remember that sending more spans into collectors still consumes network/CPU even if the backend stores only 5%.

**Never treat client trace flags as a debug-elevation switch:** attackers can set `sampled=1` to force resource exhaustion if the edge blindly obeys. Enforce ingress trust boundaries and sampling quotas—honor incoming `sampled` from trusted internal callers while applying your own root sampling policy on untrusted external traffic.

### 5.2. Sampling Decisions Across Services and Workers

~~~text
Gateway (root) ----> Orders API ----> Inventory API
        \                  |
         \                 +----> DB span
          \
           ----> Queue producer ----> Consumer (async processing)
~~~

Over HTTP, instrumenters inject/extract W3C `traceparent` and `tracestate`. Over message brokers, propagate context in message headers where supported or create span links between producers and consumers per queue semantics. **Retries, batches, and async deliveries** rarely form one clean tree; span links preserve causality without faking long synchronous parents.

Never stuff bearer tokens, customer data, or raw message payloads into `baggage` to "carry context": baggage can travel downstream past trust boundaries and never grants access. With span links, still verify trace-ID routing at collectors so tail samplers see all relevant branches.

### 5.3. Separate "Sampled Traces" from "Error Diagnostics"

When a 500 trace is dropped by sampling, HTTP 500 still fired; error counters/histograms and **standardized error codes** in safe logs remain available independently. Structure observability around:

- Full-coverage metrics from middleware, independent of trace sampling.
- Logs carrying correlation IDs, error codes, and route templates—no raw tokens or bodies.
- Trace samples revealing dependency paths for retained requests.
- Controlled **temporary sampling boosts** during incidents with an owner, TTL, bytes/s cap, and rollback.

Define **coverage** and **confidence** per signal explicitly—never report "error rate = error traces / total traces" under outcome-biased sampling.

## 6. Spring Boot/Java: Safe Traces and Bounded Metric Labels

Examples use **Java 17+, Spring Boot 3.x, Micrometer Observation/Tracing, and OpenTelemetry**. Verify exact versions and exporters against your Spring Boot BOM; never spin up a second manual tracer provider alongside Boot auto-configuration, which causes **split pipelines or broken context**.

### 6.1. Dependencies and Head Sampling Configuration

Maven with Spring Boot BOM/parent:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
</dependencies>
~~~

~~~yaml
# application.yml — Spring Boot 3.x example
spring:
  application:
    name: orders-api
management:
  tracing:
    sampling:
      probability: 0.10  # 10% root head sampling via Boot config
  otlp:
    tracing:
      endpoint: http://otel-collector.internal:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

This illustrates a **controlled internal network setup**. Production requires securing exporter transport (TLS/mTLS per topology), collector auth, and strict access controls on Actuator/`/actuator/prometheus`—never expose sensitive metrics to the Internet. Property names and sampling details vary across versions/bridges; **check dependency trees and integration-test exported telemetry** rather than trusting YAML blindly.

One GET can produce an HTTP server observation, DB spans, and downstream client spans when libraries are instrumented. Avoid wrapping every tiny getter in a custom span; **place custom spans at meaningful business boundaries** to keep span counts lean.

### 6.2. Custom Observations Without Putting Sensitive IDs into Metric Tags

~~~java
@Service
class OrderService {
    private final ObservationRegistry observations;
    private final OrderRepository repository;

    OrderService(ObservationRegistry observations,
                 OrderRepository repository) {
        this.observations = observations;
        this.repository = repository;
    }

    OrderView create(Actor actor, CreateOrderCommand cmd) {
        return Observation.createNotStarted("orders.create", observations)
            .lowCardinalityKeyValue("operation", "orders.create")
            .lowCardinalityKeyValue("outcome_group", "write")
            .observe(() -> {
                OrderEntity saved = repository.insertScoped(actor, cmd);
                return OrderView.from(saved);
            });
    }
}
~~~

`Actor`, `OrderRepository`, `OrderEntity`, `CreateOrderCommand`, and `OrderView` are illustrative app types. **Low-cardinality key-values** become metric labels, so `operation` and `outcome_group` must stay bounded—never pass `orderId`, `userId`, email, bearer tokens, or bodies into `lowCardinalityKeyValue`.

Micrometer **high-cardinality key-values** target traces rather than metrics, yet still require data-policy approval, size/retention limits, and backend access controls. Never treat "high cardinality doesn't go into metrics" as permission to dump PII into traces. To trace a specific order, use a **secret-free correlation ID** and query access-controlled audit/business DBs rather than indexing order IDs on every span.

Direct `Observation` calls work properly only when `ObservationRegistry` has matching handlers/tracing bridges wired. This snippet omits transaction, authorization, retry, and exporter setup; keep observations around service use cases without attaching whole entities as attributes.

### 6.3. Configuring Parent-Based Samplers with the OpenTelemetry SDK Directly

In Java apps managing their own OTel SDK outside Boot auto-configuration:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10));

SdkTracerProvider provider = SdkTracerProvider.builder()
    .setSampler(sampler)
    // Production: configure span processors and exporters cleanly.
    .build();
~~~

This **illustrates sampler setup only** and exports nothing without span processors/exporters. Never use it to create a duplicate provider inside an auto-configured Spring Boot app. Parent-based + root probability keeps cross-service sampling consistent, yet **external `traceparent` headers are untrusted**—if ingress resets sampling policies, verify behavior with end-to-end tests across gateways and workers.

### 6.4. Custom Metrics with Label Allowlists

Apps normally emit `http.server.requests` via framework instrumentation; **never create an identical custom timer** for the same requests, which double-counts and wastes storage. For a **dedicated report-export operation metric**, enforce a strict label allowlist:

~~~java
@Component
class ExportMetrics {
    private static final Set<String> OPERATIONS =
        Set.of("reports.create", "reports.download", "reports.cancel");
    private final MeterRegistry meters;

    ExportMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    void record(String operation, String outcome, Duration duration) {
        String safeOperation = OPERATIONS.contains(operation)
            ? operation : "UNKNOWN";
        String safeOutcome = switch (outcome) {
            case "success", "failure", "cancelled" -> outcome;
            default -> "other";
        };

        Timer.builder("api.report.operation.duration")
            .description("Duration of report-group operations")
            .tag("operation", safeOperation)
            .tag("outcome", safeOutcome)
            .register(meters)
            .record(duration);
    }
}
~~~

Here `operation × outcome` has a **strict upper bound of 3×3 plus `UNKNOWN`/`other` fallbacks** (at most 4×4 = 16 combinations), completely independent of `reportId` or `tenantId`. It records operation durations via Micrometer Timer—measuring **specific instrumented operations** rather than replacing overall HTTP request latency.

**For HTTP server metrics**, use the route template from Spring MVC `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` or framework defaults—**never pass `request.getRequestURI()` or `request.getQueryString()` as metric tags**, and avoid writing wrappers that undo built-in normalization.

### 6.5. Log Correlation Without "Dumping the Whole Request"

~~~text
INFO operation=orders.create http.route=/v1/orders
     http.method=POST http.status=201 duration_ms=42
     trace_id=<opaque-trace-id> request_id=<opaque-request-id>

NEVER LOG:
  Authorization / Cookie / Set-Cookie / Idempotency-Key
  raw URLs with access_token queries / JSON bodies with PII
  SQL bind values, customer emails, private JWT claims
~~~

Use thread-scoped SLF4J/MDC in Spring MVC and trace/Reactor Context in WebFlux; **never copy MDC carelessly across async threads**, which can cross-wire users or requests. Trace IDs and request IDs are **correlation metadata**, neither authenticating callers nor authorizing data lookups.

## 7. OpenTelemetry Collector: Budgeted Tail Sampling and Topology

The Collector ingests OTLP from APIs and forwards to tracing backends. For **tail sampling**, route traces through a dedicated pipeline ensuring **all spans for a given trace ID reach the same decision node**. Illustrative config for **OpenTelemetry Collector Contrib**:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 3000
    policies:
      - name: error-spans
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: slow-traces
        type: latency
        latency:
          threshold_ms: 2000
      - name: normal-traffic
        type: probabilistic
        probabilistic:
          sampling_percentage: 10
  batch:
    timeout: 5s
    send_batch_size: 8192

exporters:
  otlp:
    endpoint: tracing-backend.internal:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
~~~

**Deployment warning:** this is a **structural example**, not a drop-in production manifest. Add network policies, mTLS/CA certs, and authentication; verify processor support in your Collector Contrib version; size resources realistically; and never bind receivers onto the public Internet (`0.0.0.0` belongs strictly inside protected networks). With `insecure: false`, supply valid TLS certs/CAs and any required exporter auth.

These policies retain traces containing `ERROR` spans, latency > 2 s, or 10% probabilistic samples; **policy matching relies on what the SDK actually emits**. If an endpoint returns `500` without instrumentation setting span status `ERROR`, `status_code` will miss it—verify semantic attributes and policy expressions against your Collector version when filtering by HTTP status.

### 7.1. One Collector Tier Fails If Spans Scatter Randomly

~~~text
                    [OTLP agents / gateways]
                              |
                  TRACE-ID Load Balancer
                   /                   \
         Tail sampler A             Tail sampler B
         (trace ID group A)         (trace ID group B)
                   \                   /
                      Tracing backend
~~~

If load balancers **round-robin individual spans**, multi-service traces split across samplers that see fragments and make conflicting choices. Use trace-ID routing or compatible sharding, and account for in-flight traces and late spans during scaling/rebalances. **Sticky routing does not grant infinite capacity:** each sampler still has bounded memory and can drop traces under spikes.

### 7.2. Measure Tail-Sampling Overhead Before Rolling Out Broadly

Under tail sampling, **upstream SDKs must send enough spans for policy evaluation**—typically higher/100% root sampling into the collector, because keeping 10% head sampling from Section 6 hides 90% of traces from the tail sampler. Sending more spans raises **ingress network, collector CPU, and collector RAM** even when storing only a fraction downstream. Measure:

- traces/spans received, kept, dropped by policy, and dropped due to memory/backpressure;
- decision latency, late traces, and incomplete traces;
- buffer size, RSS/heap usage, and export queue/retry behavior;
- egress bandwidth to collectors, backend ingestion, and retention.

Choose **SDK head sampling** when minimizing end-to-end overhead comes first; choose **tail sampling** when capturing rare errors/slow traces justifies higher ingestion and buffering. Large systems often **tier pipelines**: critical endpoints pass through budgeted tail pipelines while routine traffic head-samples at the source, preserving links across pipelines.

### 7.3. Collectors Do Not Replace Full-Population Request Counters

Never build SLO dashboards from `spanmetrics` placed **after tail sampling** and treat them as total traffic: dropped traces disappear from counts. Collect server-side HTTP metrics independently or run pre-sampling processors with verified semantics and sizing—avoiding **double-counting** from pipeline fan-out or duplicate instrumentation.

## 8. Cost Modeling: From RPS to Bytes/Day and Retention

With `R` req/s, `S` spans/request, retention probability `p`, and average `B` bytes per stored span, a first-order estimate is:

\[
\operatorname{spans/day}=R\times S\times p\times86\,400
\]

\[
\operatorname{raw\ bytes/day}\approx
R\times S\times p\times86\,400\times B.
\]

For `R=300`, `S=12`, `p=0.10`, and `B=700` bytes/span:

| Estimated Metric | Result |
|---|---:|
| Total spans before sampling | 311,040,000 spans/day |
| Spans kept at 10% | 31,104,000 spans/day |
| Raw payload kept | ~21.8 GB/day (decimal GB) |
| 7-day retention | ~152.4 GB raw payload |
| At 100% capture | ~217.7 GB raw payload/day |

**This is not your actual storage bill.** Backends add compression, indexes, replicas, WALs, metadata, search structures, object-store overhead, and query/storage tiers—some compress tightly while others spend heavily on indexes. Under **tail sampling**, even if storing ~21.8 GB/day, collectors may still **ingest ~217.7 GB/day** if upstreams ship 100% of spans prior to selection.

### 8.1. Match Retention to Use Case

| Data Class | Illustrative Retention | Purpose |
|---|---|---|
| Routine request trace details | 3–7 days | Fast debugging of recent incidents |
| Error / critical checkout traces | Longer under dedicated budget | Post-incident forensics and technical reconciliation |
| Aggregate metrics / recording rules | 30–90 days or per SLO | Trend and seasonality comparisons |
| Operational logs | Per incident/SRE policy | Access-controlled debugging |
| Security / audit logs | Dedicated security/compliance policy | Compliance investigations—never rely on sampled traces |

These durations are **illustrative only**, not universal mandates. Audits needing completeness and tamper resistance cannot share lossy sampled trace pipelines; payment/PII data must adhere to approved retention, residency, and access controls.

### 8.2. Metrics Costs: Series, Samples, and Queries

With 200,000 active series scraped **once every 15 seconds**, ingestion approaches:

\[
200\,000\times(86\,400/15)=1\,152\,000\,000\ \text{samples/day}.
\]

You cannot multiply sample counts by a single fixed byte constant to get GB: TSDB compression, chunks, WALs, indexes, classic vs. native histograms, and vendor billing vary widely. **Monitor active series, series creation/churn, samples ingested, query latency, retention, and storage bytes.** If a new label multiplies series by 100×, cutting trace sampling **does nothing** to shrink that metric bill.

### 8.3. The "One Log Line Per Request" Math

At 5,000 req/s averaging 1 KB of logs per request, raw volume hits ~**432 GB/day** before compression/indexing. Cut stack traces and gratuitous body logs, tune log levels, and apply policy-governed sampling to **routine logs** while keeping **security audits** lossless. Above all, for requests carrying `Authorization` or PII, **not collecting sensitive fields upfront** matters even more than shrinking volume.

### 8.4. Budgeting Across Three Layers

~~~text
At SDK:
  spans/request x RPS x head sampling x span attribute bytes
         |
         v
Collector:
  ingestion throughput + tail buffering/CPU/memory + export retries
         |
         v
Backend:
  stored spans/samples/logs x retention x replication/index/queries
~~~

Shortening backend retention does not cut SDK CPU. Cutting head sampling saves network and collector load at the risk of missing error traces. Trimming label cardinality shrinks metric series/indexes without affecting trace volume. **Identify which layer drives the cost before optimizing** using dashboards covering all three layers rather than total storage alone.

## 9. Securing Observability: Sampling Never Excuses Data Leaks

A 1%-sampled trace can still capture a real person's password or bearer token. Sampling never replaces masking, access control, or data minimization. Common REST API leak vectors:

| Data Source | Instrumentation Mistake | Mitigation |
|---|---|---|
| `Authorization`/`Cookie`/API key headers | Auto-capturing all request headers | **Deny by default**, safe allowlist, test real exports |
| URLs with `?token=...` or email | Spans recording `url.full`/`http.target` with raw URI | Use route templates; sanitize/redact queries across all pipelines |
| JSON requests/responses | Debug body logging or attaching bodies to span events | Omit bodies normally; require formal approval/policy if ever needed |
| User/tenant/order IDs | Using as metric labels or unrestricted searchable span tags | Pseudonymization/ACLs/limited use; never high-cardinality labels |
| SQL queries | Capturing bind parameters with PII | Normalized query shapes only; never bind values |
| `error.message` | Embedding rejected inputs, internal hosts, or secret-bearing stacks | Stable error codes; isolate scrubbed audits/stacks |
| `baggage` / `tracestate` | Propagating sensitive metadata to partners | Filter at trust boundaries; never store credentials |
| Exemplar trace links | Exposing another tenant's trace via dashboards | RBAC on tracing backends and multi-tenant query isolation |

**Never let callers request privileged telemetry:** `?debug=true` or `X-Debug-Trace: all` must never enable full payload logging. Any temporary debug toggle requires **admin authentication**, service/operation allowlists, TTLs, budgets, audits, and auto-expiry—never allow ordinary callers to force 100% trace retention.

### 9.1. Where Should Redaction Happen?

- **Instrumenter / SDK:** best place—**never emit** sensitive attributes at all.
- **Collector:** second line of defense to strip/hash/drop fields before storage; can still be bypassed by direct exporters or non-collector logs.
- **Backend / UI:** RBAC, tenancy, query scopes, retention, and export audits; **never** rely on UI masking alone once raw secrets are indexed.

When using Collector transform/filter processors, verify ordering before exporters and never call reversible/guessable hashes "anonymization." **Hashing IDs does not shrink distinct value counts**, and low-entropy inputs remain brute-forceable. Even an opaque trace link can expose cross-tenant data if the backend lacks access checks.

### 9.2. Sampling and Security Collide During Incidents

During a 5xx outage, tail policies retain more error traces right when exception messages most likely carry sensitive inputs. Before bumping sampling, verify **redaction coverage, backend RBAC, retention, and transfer regions**. Never substitute trace samples for **complete audits** when compliance demands every security decision—audits need dedicated integrity-preserving pipelines.

## 10. Testing Sampling and Series Limits with Java/Spring

### 10.1. Recommended Test Matrix

| Case | Input / Condition | Assertion |
|---|---|---|
| O01 | GET `/v1/orders/o-1` and `/v1/orders/o-999` | Same `http.route=/v1/orders/{id}` metric label |
| O02 | 10,000 distinct IDs sent to custom operation metric | Series count stays bounded, not linear growth |
| O03 | URI query with token/email | Zero queries/tokens in metric labels, trace attributes, or logs |
| O04 | User A and B from different tenants | No raw `tenantId` label; trace/search enforces permissions |
| O05 | 10% head sampling over 10,000 root traces | Kept ratio sits within statistical bounds—**never assert exactly 1,000** |
| O06 | Sampled parent with instrumented downstream | Trace context propagates and spans join under one trace per policy |
| O07 | Unsampled parent | Downstream does not force-emit spans absent explicit override policy |
| O08 | Tail receives trace with `ERROR` span | Trace retained when error policy matches and capacity remains |
| O09 | Tail receives trace exceeding latency threshold | Trace retained when policy matches and `decision_wait` completes |
| O10 | Spans of one trace hit two collectors via round robin | Test catches missing spans; requires trace-ID routing |
| O11 | Collector memory/backend outage | API keeps serving; telemetry drops/retries within budget and fires alerts |
| O12 | High 429/5xx traffic with low trace sampling | HTTP counts and SLO metrics stay accurate (not derived from sampled traces) |
| O13 | PR adds raw `requestId` tag | CI / cardinality guard rejects it |
| O14 | Temporary sampling boost during incident | Enforces RPS/byte cap, TTL, and automatic revert |

### 10.2. Unit Test Catching High-Cardinality Metrics Before Merge

Using `ExportMetrics` from Section 6 and Micrometer `SimpleMeterRegistry`:

~~~java
@Test
void customMetricsUseOnlyAllowedDimensions() {
    try (var registry = new SimpleMeterRegistry()) {
        var metrics = new ExportMetrics(registry);

        for (int i = 0; i < 10_000; i++) {
            // Non-allowlisted inputs must collapse into UNKNOWN.
            metrics.record("report-id-" + i,
                "some-client-value-" + i, Duration.ofMillis(8));
        }

        metrics.record(
            "reports.create", "success", Duration.ofMillis(30));
        metrics.record(
            "reports.download", "failure", Duration.ofMillis(40));

        var timers = registry.find("api.report.operation.duration")
            .timers();
        assertEquals(3, timers.size()); // UNKNOWN+other plus 2 valid samples
        assertTrue(timers.stream().noneMatch(t ->
            t.getId().getTags().stream().anyMatch(tag ->
                tag.getValue().startsWith("report-id-")
                    || tag.getValue().startsWith("some-client-value-"))));
    }
}
~~~

This snippet uses JUnit 5, `SimpleMeterRegistry`, and `java.time.Duration`. **Never test series counts after only 10 requests**: dynamic IDs often surface under larger batches. For HTTP middleware, add Spring Boot integration tests hitting many path IDs and inspect `http.server.requests` exports to prove route normalization. Unmatched routes collapsing to `UNKNOWN` are safe when tracked separately without spawning raw-URI series.

### 10.3. Integration-Testing Trace Sampling as Probability and Propagation

Head sampling `p=0.10` cannot be tested by asserting "every 10th request is traced"; decisions depend on trace IDs and samplers. Test cleanly:

1. Generate many **independent root traces** with SDK-generated trace IDs and measure sampling rates.
2. Verify the ratio falls within **statistical confidence bounds** for large N, or use deterministic/known IDs when testing sampler APIs directly.
3. Send incoming sampled and unsampled `traceparent` headers to instrumented downstreams and assert **matching trace IDs and parent span IDs**, without treating caller headers as authentication.
4. In Collector integration tests, wire a mock trace receiver backend and assert full span flows—never rely on `MockMvc` alone as proof of network propagation.

When testing tail samplers, **do not place 10% head sampling upstream** and expect the Collector to catch every error. Emit full test traces with proper span statuses or HTTP attributes, wait past `decision_wait` within a test deadline, and verify export—also testing **late spans, collector restarts, memory pressure, and multi-replica routing**.

### 10.4. Checking Directly Across HTTP and Logs

~~~http
GET /v1/orders/o-42?debug=false HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":"o-42","status":"CREATED"}
~~~

Plant a **synthetic sentinel** in queries and headers—never real credentials. Afterward, search **exported telemetry** (in the test backend, not just controller logs) and verify the sentinel never appears in metric labels, trace attributes, logs, or error bodies. Test trace-backend authorization with two distinct tenants/principals: HTTP `200` does not prove telemetry access control.

## 11. Monitoring Observability Itself and Budget-Overrun Runbooks

### 11.1. Minimum Self-Monitoring Dashboard

| Component | Metrics / Signals to Watch | Action When Abnormal |
|---|---|---|
| **Tracing SDK** | Spans created/sampled/exported, exporter failures, queue depth | Check sampler, exporter deadlines, and instrumentation |
| **Collector** | Receiver accepted/refused, dropped spans, memory limiter, pipeline latency | Check RAM, backpressure, trace-ID routing, tail buffers |
| **Backend** | Ingest bytes/s, stored spans, search/query latency, retention, cost | Trim indexing/retention or adjust policy responsibly |
| **Metrics TSDB** | Active series, new series/churn, samples/s, write failures, query RAM | Locate exploding metric/label; enforce allowlists |
| **Logs** | Bytes/s, indexed fields, exporter errors, PII sentinel scans | Disable raw body logging; trim verbosity per policy |
| **Source SLOs** | API request rate, 5xx/429, latency, checkout success | Verify core metrics stay unaffected by trace sampling |

Do not alert on `trace_export_success=0` on a single pod if healthy redundancy covers it; track **service-wide coverage** and observability SLOs. Conversely, seeing data on dashboards does not prove every service is instrumented or that critical traces aren't dropping.

### 11.2. Runbook When a Label Explodes Series Count

Suppose a release multiplies active series 50× because `http.target` carries order IDs:

1. **Detect:** correlate active-series/churn spikes with recent deploys, metric names, and label cardinality—never dump PII-bearing raw label values into public channels.
2. **Contain:** roll back instrumentation, toggle off the offending metric/attribute via feature flag, or apply a targeted `MeterFilter` without wiping out all critical HTTP metrics.
3. **Protect the backend:** enforce per-tenant/service ingestion quotas and cardinality caps, tuning scrape/drop rules carefully so SLO dashboards aren't blinded.
4. **Fix the root cause:** enforce route templates/allowlists, add a 10,000-ID unit test, collapse unknown routes cleanly, and inspect downstream recording rules and span metrics.
5. **Recover:** verify active series and churn drop once stale series expire, confirm request-rate/latency charts stay accurate, and watch ingestion bills normalize.

**Never simply raise Prometheus/backend limits** to silence errors: unbounded labels will exhaust the new limit too. Nor can cutting trace sampling fix a metric label explosion—they travel separate pipelines.

### 11.3. When Collectors Fail, the API Must Survive

Traces and logs are typically **resource-bounded best-effort**: bounded batch queues, export timeouts, capped retries, circuit breakers, or policy-driven drops when collectors stall. Never configure synchronous blocking exports on request paths that stall HTTP threads or drain pools.

When a **security audit event** must be durably persisted before sensitive execution proceeds, build a dedicated audit/outbox channel with clear transactional guarantees—**never entrust mandatory audits to a droppable trace sampler**. Request/error metrics should likewise emit from middleware independent of trace backends.

### 11.4. Controlled Sampling Changes

~~~text
Before change:
  Measure RPS, spans/request, trace ingest, error coverage,
  active metric series, collector RAM, and tracing spend.

Rollout:
  Canary on approved service/operation with TTL policy,
  bytes/s & num_traces caps—especially for tail samplers.

Verify:
  HTTP/SLO metrics stay stable, sampled traces have complete
  parent/child spans, zero PII, and backends stay under capacity.

Rollback:
  Auto-revert to baseline sampling after the incident,
  recording config/version history and incurred cost.
~~~

**Telemetry is a DoS vector:** attackers flooding distinct paths or inducing 5xxs can force a naive tail sampler to "keep all errors" and exhaust resources. Enforce edge rate limits, route-template metric labels, sampling budget caps, and never let unauthenticated request headers elevate instrumentation privileges.

## 12. Design Exercise and Checklist

### 12.1. Exercise: Optimizing Telemetry for the Orders API

A REST API averages **1,500 RPS**, emitting **8 spans/request** at **600 raw bytes/span**. The team plans **5% head sampling** retained for 14 days. Latency metrics have 20 route templates, 5 status classes, 4 HTTP methods, 3 regions, and 8 finite histogram boundaries. Someone proposes adding `tenantId` to all metric labels across 3,000 tenants.

**Tasks:**

1. Calculate spans/day and raw trace storage/day at 5% head sampling, plus 14-day totals (ignoring compression/indexing/replication).
2. Calculate maximum classic-histogram series before and after adding 3,000 tenant labels.
3. If switching to **tail-keeping error traces** instead of 5% head sampling, which costs climb **before the selection step**?
4. Design a policy protecting checkout-error visibility, keeping SLO metrics accurate, and leaking zero tokens or tenant PII.

### 12.2. Reference Solution

\[
1\,500\times8\times86\,400\times0.05
=51\,840\,000\ \text{spans/day}.
\]

At 600 bytes/span, raw payload is ~**31.1 GB/day**, or ~**435.5 GB over 14 days** before overhead. With `20 × 5 × 4 × 3 =` **1,200 label combinations**, classic histograms with 8 finite boundaries create `8 + 3 = 11` series each, totaling **13,200 series** if all combinations occur. Adding 3,000 tenant labels across all combinations expands the upper bound to **39,600,000 series** (`3,000 × 13,200`), depending on active traffic combinations.

Switching to tail sampling with upstreams sending 100% of spans requires collectors to ingest roughly:

\[
1\,500\times8\times86\,400\times600
\approx622.1\ \text{GB raw/day}
\]

before dropping/keeping traces, even if backend storage stays much smaller. Use **head sampling for routine traffic**, optionally route critical checkout/errors through a budgeted tail pipeline, keep full-population unsampled HTTP metrics tagged by route templates, omit `tenantId` from universal metrics, and use RBAC-protected audits/queries for per-tenant diagnostics.

### 12.3. Pre-Production Review Checklist

- [ ] **Metrics, traces, and logs** are cleanly separated; HTTP error and latency SLOs are never computed from sampled traces.
- [ ] Sampling targets and budgets are documented: head %, tail policy, trace coverage, error/slow paths, and retained bytes/s.
- [ ] W3C `traceparent`/context propagates across HTTP and async boundaries; ingress never trusts client `sampled` flags for auth or debug elevation.
- [ ] Tail sampling receives only needed spans, with trace-ID routing, bounded buffers, `decision_wait`, and dropped-span metrics.
- [ ] Metric labels stay bounded to **route templates, methods/status classes, and finite dimensions**—zero raw URLs, user/tenant/order IDs, tokens, or request IDs.
- [ ] Checked upper bounds for **series × histogram buckets × regions/instances** and churn, backed by CI/canary guards.
- [ ] Zero secrets or PII in trace attributes, baggage, log bodies, or query strings, verified with sentinel tests in exported backends.
- [ ] Prometheus/Actuator, collectors, and tracing backends are protected with network policies, TLS, RBAC, and tiered retention.
- [ ] Costs are tracked across **SDK, collector, and backend storage/index/query** with tailored retention for telemetry vs. audits.
- [ ] Dashboards monitor accepted/dropped telemetry, memory pressure, active series/churn, trace coverage, cost, and source SLOs.
- [ ] Collector/backend outages never block APIs; mandatory audits use dedicated reliable channels.
- [ ] Runbooks cover safe sampling adjustments with owners, TTLs, caps, and rollbacks.

**Key References:** [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/), [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/), [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor), [OpenTelemetry Semantic Conventions for HTTP](https://opentelemetry.io/docs/specs/semconv/http/), [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html), [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html), [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/), [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/), [W3C Trace Context](https://www.w3.org/TR/trace-context/).

**Conclusion:** Good REST API observability does not mean collecting **100% of traces and putting every ID into metric labels**. Measure SLOs with accurately scoped metrics, sample traces strategically for root-cause diagnostics, enforce cardinality caps at instrumentation, keep logs and traces secure, and model costs across **SDK → Collector → backend**. Sampling, retention, label budgets, and telemetry resilience must all be designed, measured, and tested as core parts of the API's operational contract.
