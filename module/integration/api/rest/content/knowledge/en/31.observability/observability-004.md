# Distributed Tracing and Identifying Slow Dependencies

A REST API returns `200 OK` after 1.4 seconds. In the controller log, business logic took only 35 ms. Where did the rest of the time go: the load balancer, a connection pool, another HTTP service, a SQL query, retries, or queue wait time? Looking only at logs on a single Java/Spring instance can lead you to optimize the wrong component. **Distributed tracing** connects operations belonging to **the same request across multiple services**, revealing the **critical execution path** and which dependency to investigate.

This lesson belongs to the **Observability** chapter of module `INTEGRATION_API_REST`: learning to design, operate, and test REST APIs built on resources, HTTP, Java/Spring, and clear data contracts. The focus is not installing a pretty dashboard, but using meaningful traces to answer: *Which request was slow? Which segment stalled? Why? Which signals corroborate it?*

**Learning outcomes:** learners distinguish traces, spans, logs, and metrics; propagate context over HTTP and across async boundaries; instrument Spring applications with OpenTelemetry; read waterfalls to find the critical path; correlate latency, errors, and load; and design sampling, data protection, and tests for distributed tracing.

## 1. Three Observability Pillars Answer Three Different Questions

| Signal | Primary Question | Example | Limitation |
| --- | --- | --- | --- |
| **Metrics** | *How severe is the issue, and over what window?* | `POST /v1/orders` p95 latency jumped from 250 ms to 1.2 s; 5xx rate | Does not pinpoint the exact path of one request |
| **Logs** | *What event did a specific component record?* | `inventory reservation timed out`, `connection pool exhausted` | Hard to correlate across services without trace context |
| **Traces** | *Which steps and dependencies did a request traverse?* | Gateway → Orders → Inventory → PostgreSQL; inventory span took 800 ms | A single trace is not representative of all traffic, and may be sampled or missing spans |

In operations, you typically start from an **SLO metric alert** (e.g., share of requests exceeding 1 second), open a **representative trace**, and then inspect logs for anomalous spans or dependencies to confirm the cause. Never replace metrics by estimating p95 from a handful of sampled traces: trace samples can be heavily biased.

Example symptom:

~~~text
http.server.request.duration (route=/v1/orders, p95): 1.4 s
http.server.request.duration (route=/v1/orders, p50): 0.18 s
error rate (5xx): 0.2%
~~~

Most requests are fast while the tail is clearly degraded. Before inspecting individual traces, slice metrics by **route template**, HTTP method, status, deployment region, release version, and dependency. Never use dynamic paths with IDs like `/v1/orders/ord-123` as metric labels; that causes cardinality explosion.

## 2. Traces, Spans, Parent–Child Links, and Context

A **trace** represents the logical journey of a request or operation and carries a **trace ID** (typically 32 hex characters representing 16 bytes). Each **span** is a unit of work with start/end timestamps, a unique **span ID** (typically 16 hex characters for 8 bytes), operation name, attributes, events, status, and relationships to other spans.

~~~mermaid
flowchart TD
    T["Trace: request POST /v1/orders"] --> G["Span: gateway HTTP inbound"]
    G --> O["Span: orders-api HTTP server"]
    O --> V["Span: validate-order"]
    O --> I["Span: HTTP client inventory-api"]
    I --> IS["Span: inventory-api HTTP server"]
    IS --> DB["Span: SELECT/UPDATE inventory"]
    O --> P["Span: HTTP client payment-api"]
    P --> PS["Span: payment-api HTTP server"]
    O --> W["Span: INSERT orders (JDBC)"]
~~~

In the diagram above:

- All spans in the **same trace** share a trace ID while having distinct span IDs.
- The `orders-api HTTP server` span is the parent of spans created while Orders handles the request.
- An outbound HTTP client span in Orders and inbound server span in Inventory represent two sides of **the same call**; parent–child linkage relies on context propagated over the network.
- A parent span can enclose many child spans, and child spans may **overlap in time** when running concurrently. **Never sum all child span durations** to infer total request duration.
- Spans may hold attributes such as `http.request.method=POST` or `http.route=/v1/orders`, plus events marking retries or exceptions; exact names depend on your instrumentation and semantic convention version.

### How Do Spans Differ from Logs?

This is an **illustrative** representation, not a mandatory JSON format for all exporters:

~~~json
{
  "traceId": "8c1f8e4e312f4cc3be553e2511c6db25",
  "spanId": "d71dbd6c211a1c08",
  "parentSpanId": "c9b9f154dc206a33",
  "name": "POST /v1/orders",
  "service": "orders-api",
  "startTime": "2026-11-18T09:00:00.000Z",
  "durationMs": 835,
  "attributes": {
    "http.request.method": "POST",
    "http.route": "/v1/orders",
    "http.response.status_code": 201
  }
}
~~~

A correlated log entry might look like:

~~~json
{
  "timestamp": "2026-11-18T09:00:00.760Z",
  "level": "WARN",
  "service": "orders-api",
  "trace_id": "8c1f8e4e312f4cc3be553e2511c6db25",
  "span_id": "d71dbd6c211a1c08",
  "message": "Inventory call required a retry",
  "dependency": "inventory-api",
  "retry_attempt": 1
}
~~~

Traces reveal **structure and timing**; logs supply rich contextual details unsuitable for span attributes; metrics show scale and trends. Correlate across signals via trace ID and span ID, but **never treat a trace ID as proof of authentication or authorization**.

## 3. W3C Trace Context: Stitching the Journey Across HTTP

When `orders-api` calls `inventory-api`, trace context travels with the HTTP request. The W3C Trace Context standard defines:

- `traceparent`: carries version, trace ID, parent span ID, and trace flags.
- `tracestate`: stores structured vendor-specific metadata under entry and size limits.
- `baggage`: a separate standard for propagating contextual key–value metadata; **never** use it for secrets, tokens, or personal data.

Example instrumented request:

~~~http
GET /v1/inventory/BOOK-42 HTTP/1.1
Host: inventory.internal
traceparent: 00-8c1f8e4e312f4cc3be553e2511c6db25-d71dbd6c211a1c08-01
tracestate: vendor=sample-state
~~~

Decoding `traceparent`:

~~~text
00   - 8c1f8e4e312f4cc3be553e2511c6db25 - d71dbd6c211a1c08 - 01
│      │                                  │                   │
version│                                  parent span ID      trace flags
       trace ID
~~~

Here `01` indicates the sampled bit in trace flags. **The sampled flag does not guarantee every span is stored in the backend**: collectors and exporters can still drop or filter data under overload. A handcrafted Postman header can carry an arbitrary trace ID, yet proves nothing about whether the system exported a trace.

### What Must Be Right at Service Boundaries

1. **Inbound:** the framework/extractor reads parent context from the request and starts a server span. Without a valid parent, the service starts a new trace per its sampling policy.
2. **Outbound:** instrumentation reads the active context, starts a client span, and injects `traceparent` (plus enabled propagation headers) onto the HTTP request.
3. **Receiver:** the target service extracts context and creates a linked server span.
4. **Async boundaries:** when dispatching work to a thread pool or message broker, propagate context deliberately. `ThreadLocal` does not follow tasks onto another thread automatically.
5. **Trust boundaries:** headers from Internet clients are untrusted input; validators/propagators must handle malformed values and cap metadata. Never log raw `baggage`, and never let clients assert tenant, role, or privilege via baggage.

If a gateway drops headers, an HTTP client is constructed outside instrumentation, or context is lost across `CompletableFuture`/executors, a single request splits into **two disconnected traces**. That is an observability defect rather than necessarily a business bug—yet it causes misdiagnosis.

## 4. Placing and Naming Spans So They Stay Queryable

For `POST /v1/orders`, three span tiers are useful:

| Tier | Example Name / Info | Rationale |
| --- | --- | --- |
| Entry HTTP server | `POST /v1/orders`, `http.route=/v1/orders`, status, duration | Track endpoint latency and SLOs |
| Automatic client/DB | `GET inventory-api`, normalized SQL statements, service host | Identify dependencies and network/DB waits |
| Manual business span | `orders.reserve-stock`, `orders.validate-policy` | Separate domain work from framework overhead |

**Span names and attributes must remain low-cardinality.** Use stable operation names (`orders.reserve-stock`, never `orders.reserve-stock-BUYER-98123`). Record route templates `/v1/orders/{id}` rather than concrete paths with UUIDs. Respect API and sensitivity budgets on attributes: exclude emails, bearer tokens, addresses, payment cards, raw SQL parameters, session cookies, and full JSON bodies.

Useful spans capture **waiting time**, not only CPU execution:

- HTTP client calls (including connection-pool acquisition wait if instrumented), server request handling, retries, and backoffs.
- JDBC transactions/queries, connection-pool acquisition waits, lock contention, and query counts.
- Queue publishes, consumer runs, **queue age** (enqueue → start processing), and job execution time.
- Cache lookups, cache misses falling back to DB, and semaphore/concurrency admission waits.

Avoid creating hundreds of spans inside tight loops unless they drive concrete decisions. For line-item processing, summarize counts and durations on a single bounded span or event so instrumentation overhead does not outweigh value.

### 4.1. When to Mark a Span as Error

**HTTP status and span status are not identical.** A legitimate `404` for a nonexistent resource can be an expected domain outcome rather than a system failure. Auto-instrumentation applies semantic convention rules to server/client spans; for manual spans, set `StatusCode.ERROR` when the operation **genuinely failed its intended purpose**, recording sanitized exception details.

For example, on a `429` rate-limit response, record `http.response.status_code=429` so metrics distinguish deliberate shedding from `5xx`. For DB or downstream timeouts, record timeout kind, dependency, and error state—never connection strings with passwords or sensitive payloads.

## 5. Reading a Waterfall: Finding Dependencies on the Critical Path

Examine a trace of `POST /v1/orders` with end-to-end duration **740 ms**. Timestamps below are synthetic and aligned on one clock for clarity:

| Span / Activity | Start (ms) | End (ms) | Duration |
| --- | ---: | ---: | ---: |
| Gateway HTTP inbound | 0 | 740 | **740 ms** |
| Orders API server | 20 | 726 | 706 ms |
| Load customer (JDBC) | 50 | 100 | 50 ms |
| Inventory HTTP client | 120 | 540 | **420 ms** |
| Pricing HTTP client (parallel) | 125 | 200 | 75 ms |
| Payment HTTP client (after inventory) | 550 | 680 | **130 ms** |
| Save order (JDBC) | 687 | 710 | 23 ms |

Timeline visualization:

~~~text
Time (ms)          0      100      200      300      400      500      600      700 740
Gateway            [===================================================================]
Orders API           [================================================================]
DB customer              [====]
Inventory HTTP                  [=========================================]
Pricing HTTP                     [=======]
Payment HTTP                                                               [============]
DB save                                                                                    [==]
~~~

**Common mistake:** adding `50 + 420 + 75 + 130 + 23 = 698 ms` and claiming "that is the total work." Pricing ran **in parallel** with Inventory, so its 75 ms **did not add to end-to-end latency** on this run. Conversely, gaps between spans, gateway overhead, and uninstrumented logic also matter, and parent span durations encompass child spans.

The **critical path** is the chain of dependent work determining final completion time. Here: load customer → wait for Inventory → call Payment → save Order forms the main sequential chain. Cutting Pricing from 75 ms to 10 ms yields **almost zero improvement** since Pricing already finishes before Inventory. Cutting Inventory from 420 ms to 150 ms without hitting another bottleneck offers major latency savings.

Even then, never conclude *Inventory server took 420 ms* from a **420 ms HTTP client span** alone. A client span can break down into:

~~~text
Inventory HTTP client: 120 .. 540 = 420 ms
    Connection pool wait:           120 .. 420 = 300 ms
    DNS/connect/TLS or network:     420 .. 455 =  35 ms
    Inventory server span:          455 .. 535 =  80 ms
    Response read / overhead:       535 .. 540 =   5 ms
~~~

**Accurate diagnosis:** Inventory server spent only 80 ms; the real bottleneck was **waiting on Orders' connection pool** (300 ms). Scaling Inventory CPU may accomplish nothing. Inspect pool metrics (active/idle/pending), connection reuse, concurrency, timeouts, long-held connections, and retries. This breakdown is illustrative; in real systems, DNS/network/pool phases appear separately only when instrumented.

**Cross-host clocks:** when comparing absolute start/end timestamps across services, account for clock skew, network transit, and instrumentation overhead. Durations measured by a monotonic clock within one process are usually more trustworthy than subtracting timestamps from two unsynchronized hosts. If a UI renders a child span starting before its parent, inspect context/clock sync before assuming "time travel."

### 5.1. Checklist for Reading Traces on a Slow API

1. Pick an endpoint, environment, release, and cohort with elevated p95/p99 from metrics; pull several **slow and fast** traces to compare.
2. Identify the root/server span, total duration, child timestamps, and parent–child hierarchy.
3. Trace **the spans along the path to completion**, not merely the single longest span.
4. Separate client-side latency from server-side latency of the same dependency; inspect gaps caused by pools, queues, backoff, connections, TLS, or missing instrumentation.
5. Check attributes, statuses, and events: retry counts, timeouts, database system, route group, cache hits, sampling, and deployment version.
6. Cross-check against histograms, pool/queue metrics, and logs matching the trace ID; rule out a hot shard/tenant or specific release.
7. Apply one controlled change and re-measure **p95/p99, error rate, and throughput** rather than stopping at a prettier waterfall.

## 6. Real Investigation Case: N+1 Queries, Retries, and Tail Latency

Suppose `GET /v1/orders?page=0&size=50` has p50 = 120 ms and p95 = 1,100 ms. A slow trace shows:

~~~text
GET /v1/orders              1,100 ms
  authorization                12 ms
  SELECT orders                32 ms
  load order details          840 ms
    SELECT detail WHERE id=1   14 ms
    SELECT detail WHERE id=2   16 ms
    ... (50 nearly sequential calls)
  serialize response           28 ms
~~~

Here the flaw may be an **N+1 query**: the service fetches 50 orders and then queries details one by one, issuing 51 queries instead of a batch load. Traces expose repeated JDBC spans; verify with SQL counts, request scope, and DB metrics. Fixes include batch queries, controlled `JOIN`s, tailored projections, or trimmed DTOs that avoid unnecessary relation fetches.

Another common slowdown is retries:

~~~text
orders → inventory (client) 900 ms
    attempt 1: 200 ms → timeout
    backoff:   100 ms
    attempt 2: 200 ms → timeout
    backoff:   200 ms
    attempt 3: 180 ms → 200 OK
    overhead:   20 ms
~~~

Traces should expose individual attempts or bounded events. If a retry wrapper emits a single 900 ms span hiding attempt details, you might wrongly blame "slow Inventory processing" when repeated failures and backoff caused the delay. Address with end-to-end deadlines, appropriate timeouts, retry budgets, exponential backoff with jitter, and circuit breakers; **never** blindly retry non-idempotent POSTs.

**Distinguish errors from speed:** `429` rate limits or `503` admission control can **lower** response times for rejected requests while user experience degrades. Always evaluate accepted/rejected ratios and successful SLO completions alongside 2xx p95 latency.

## 7. Instrumenting Spring Boot/Java with OpenTelemetry

**OpenTelemetry (OTel)** provides APIs, SDKs, instrumentation, and the OTLP export standard. Two common approaches exist in Spring:

- **OpenTelemetry Java agent**: attach the agent at JVM startup to auto-instrument supported Spring MVC, HTTP client, JDBC, and messaging libraries. Great for quick cross-service visibility with minimal code changes.
- **Micrometer Tracing in Spring Boot Actuator**: Spring's built-in observation/tracing bridged to OTel/OTLP. Fits teams preferring Spring-managed instrumentation and configuration.

**Never enable both mechanisms carelessly on the same HTTP request**: running the Java agent alongside the Micrometer bridge can emit duplicate spans or break propagation if configurations overlap. Pick one clear architecture and verify real spans against your Spring Boot/agent version docs.

### 7.1. Automatic Setup Example with Java Agent and OTLP

Staging container example with `opentelemetry-javaagent.jar` and an internal OpenTelemetry Collector. These are **illustrative Linux shell commands**, not commands to execute inside a lesson directory:

~~~bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,deployment.environment.name=staging"
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10

java -javaagent:/opt/opentelemetry-javaagent.jar -jar orders-api.jar
~~~

With OTLP over HTTP/protobuf, `OTEL_EXPORTER_OTLP_ENDPOINT` here is the **base endpoint**; the exporter appends signal paths such as `/v1/traces`. If using a trace-specific endpoint variable, check exact path rules for your exporter. OTLP/gRPC commonly uses port 4317 rather than 4318. Do not mix protocols, and configure TLS and authentication between apps and collectors in production.

Configure `inventory-api`, `payment-api`, and workers similarly. Keep `service.name` stable and distinguish pods or environments via resource attributes rather than creating a new service name per pod. Attach `service.version` or deploy metadata to compare before and after releases.

Typical trace flow:

~~~mermaid
flowchart LR
    C[Browser/mobile] --> G[API gateway]
    G --> O[orders-api + OTel]
    O --> I[inventory-api + OTel]
    O --> P[payment-api + OTel]
    O --> DB[(PostgreSQL)]
    G -. OTLP .-> COL[OTel Collector]
    O -. OTLP .-> COL
    I -. OTLP .-> COL
    P -. OTLP .-> COL
    COL --> B[(Trace backend)]
~~~

The **Collector** receives, filters, batches, bounds, and exports traces to the query backend; it neither fixes domain bugs nor guarantees zero span loss during outages. Configure bounded queues, retries, and memory limits and monitor export health. Never forward PII directly to unapproved external services.

### 7.2. Using Spring Boot Actuator + Micrometer Tracing

General configuration example for Boot 3.x versions supporting Micrometer Tracing/OTLP (confirm exact property names for your version):

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

The app still requires the right dependencies—such as Actuator, Micrometer Tracing OTel bridge, and OTLP exporter; YAML **does not install dependencies automatically**. Unlike the Java agent's base endpoint above, Spring's `management.otlp.tracing.endpoint` is typically the **full URL for traces**. Stick to one export/propagation strategy and verify traces arrive in the backend before raising sampling.

### 7.3. Adding Manual Business Spans via the OTel API

Auto-instrumentation does not know where "reserve inventory" begins or ends. Using the OpenTelemetry API, create a span with a fixed name:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class InventoryReservation {
    private final Tracer tracer =
        GlobalOpenTelemetry.getTracer("app.orders");
    private final InventoryClient inventoryClient;

    public InventoryReservation(InventoryClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    public void reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("orders.reserve-stock").startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("orders.item_count", 1L);
            inventoryClient.reserve(sku, quantity);
            span.addEvent("inventory.reservation.confirmed");
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR, "Inventory reservation failed");
            throw ex;
        } finally {
            span.end();
        }
    }
}

interface InventoryClient {
    void reserve(String sku, int quantity);
}
~~~

`Tracer` must be backed by a configured OTel SDK/provider (via the agent or dependency injection); adding only the API without an SDK/exporter exports nothing. `Scope` binds the span as the current context for downstream calls on the same thread; `finally` guarantees the span ends even on failure. Keep **exception recording** controlled: exception messages can contain user data, so scrub them via processors/filters or avoid putting sensitive values in exception strings.

Never include `sku`, email, access tokens, or JSON bodies in span names. If analyzing by product category, use an approved low-cardinality group rather than millions of product IDs as metric labels.

## 8. Propagating Traces Across Thread Pools, Message Brokers, and Background Jobs

### 8.1. Thread Pools and `CompletableFuture`

In async processing, context does not travel automatically across arbitrary executors. Example capturing and restoring context around a task:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public CompletableFuture<Void> runAsyncWithTrace(
        Executor executor, Runnable task) {
    Context parent = Context.current();
    return CompletableFuture.runAsync(() -> {
        try (Scope ignored = parent.makeCurrent()) {
            task.run();
        }
    }, executor);
}
~~~

Without context propagation, spans created inside `task` become disconnected root traces. If the task outlives the HTTP request, choose an appropriate link model (parent–child vs. span **link**) and independent lifecycle; never keep the HTTP server span open waiting for a minutes-long background job.

### 8.2. Message Brokers

With Kafka, RabbitMQ, or similar queues, publishers inject propagation context into **message headers** and consumers extract it on receipt. Library auto-instrumentation often handles this. When writing an adapter manually:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapPropagator;
import java.util.HashMap;
import java.util.Map;

TextMapPropagator propagator =
    GlobalOpenTelemetry.getPropagators().getTextMapPropagator();
Map<String, String> messageHeaders = new HashMap<>();

propagator.inject(
    Context.current(),
    messageHeaders,
    (carrier, key, value) -> carrier.put(key, value)
);

// Copy messageHeaders into broker headers using an appropriate adapter.
~~~

On the consumer side, use a matching header extractor and activate context before creating consumer/business spans. Never assume every broker uses plain String–String maps: Kafka headers are byte arrays and some brokers permit multi-valued headers; adapters must convert cleanly and guard against oversized headers.

**Parent–child is not always right.** An HTTP request may enqueue a job and return `202 Accepted`, with a worker running many minutes later. Workers can either link via propagated parent context or use **span links** back to producer operations when handling batches or independent lifecycles—representing causality accurately without pretending an HTTP request lasted minutes.

For queues, add an `enqueue timestamp → consumer start` metric to track **queue latency**. Consumer span durations usually measure only active worker execution, so a job sitting in a queue for 20 minutes can appear to "take only 50 ms" unless wait time is measured.

## 9. Sampling, Cost, and Trace Limitations

At 10,000 requests/second with 15 spans per request, the system generates **150,000 spans/second** before sampling. Exporting all of them strains network, CPU, storage, and query cost. Choose a sampling strategy:

| Strategy | Decision Timing | Pros | Caveats |
| --- | --- | --- | --- |
| **Head sampling** | Decided when trace starts, before final latency/errors are known | Cuts overhead early; simple to run | May drop rare but critical traces |
| **Parent-based sampling** | Respects parent's sampling decision within trusted scope | Keeps cross-service traces consistent | External context is untrusted; backends may still drop |
| **Tail sampling** | Collector buffers briefly and selects by error, latency, or attribute | Retains slow traces and rare failures | Must ingest/buffer spans first; high memory and state cost |
| **Always-on in small envs** | Captures everything | Easy debugging | Unsuitable for high traffic or ungoverned PII |

A system might head-sample 10% of normal traffic while prioritizing 5xx or slow traces at the collector. Remember: **tail sampling cannot recover spans already dropped by head samplers at the app**. To let the collector decide on complete traces, upstream services must send full candidate spans within controlled budgets; head sampling discards spans at the source.

**Bias warning:** keeping most slow/error traces while dropping fast ones skews any histogram computed from stored traces. Always derive SLOs, p95/p99, and error budgets from source metrics; use traces for root-cause analysis, not as an unbiased statistical sample.

### Protecting Information and Reliability

- Never include request/response bodies, `Authorization` headers, cookies, OTPs, addresses, emails, tokens, SQL parameters, or passwords in spans by default. Filter at both instrumentation and collector layers and verify error paths do not leak either.
- Client-supplied `traceparent` can be spoofed. Trace IDs serve correlation only—never session identity, audit proof, access control, or idempotency keys.
- Never trust `baggage` from external callers for tenant or role identity; authenticate every business decision from server-verified principals and data.
- Cap attribute/value lengths, event counts, baggage size, and spans per request. Avoid high-cardinality dimensions in metrics and trace indexes.
- Enforce TLS and authentication on OTLP export paths, plus viewer RBAC, retention, and masking for sensitive fields.
- Monitor dropped spans, collector queues, exporter errors, ingestion lag, traces missing services, and sampled vs. exported ratios. "No span visible" does not mean "the service was never called."

## 10. Combining Tracing with HTTP Semantics and REST APIs

Traces become far more actionable when REST APIs use **clear routes/resources and HTTP statuses**:

| Symptom | What to Inspect in Traces | Direction of Action |
| --- | --- | --- |
| High `GET /v1/orders/{id}` p99 | DB lookup, cache misses, N+1 queries, lock waits | Indexes, query plans, caching/projections |
| `POST /v1/orders` 5xx from inventory | HTTP dependency span, timeouts, retries, downstream status | Timeout budgets, circuit breakers, resilience |
| 429 surge after a release | Rate-limiter span, route, policy, *normalized* tenant tier | Tune admission and client retry/backoff—don't blindly raise quotas |
| 503/504 at gateway | Gateway span, whether request reached service, pools/resources | Separate ingress queueing from worker timeouts |
| `202 Accepted` but slow job finish | Publish latency, queue age, consumer span, job state | Investigate queue backlog and worker concurrency |
| Stale data on GET after POST | Write span, outbox, projection lag, cache | Inspect eventual consistency and read-your-writes |
| Slow only on large requests | Parser/validation, payload bytes/depth, DB cost | Bound request sizes and optimize schemas/batches |

**Complete traces may not exist when users report incidents.** Ask for UTC timestamp, route template, safe request/trace ID (if exposed), status, and release version. Use correlated logs and metrics to narrow scope—never ask users to send access tokens or secret payloads just to locate a trace.

### Linking Traces with Logs in Spring

When configured with Micrometer Tracing, Spring Boot can populate trace/span IDs for log correlation; with the OTel Java agent, log correlation depends on your logging framework and agent instrumentation. A normalized JSON log might look like:

~~~json
{
  "level": "ERROR",
  "service": "orders-api",
  "trace_id": "8c1f8e4e312f4cc3be553e2511c6db25",
  "span_id": "d71dbd6c211a1c08",
  "http_route": "/v1/orders",
  "event": "dependency_timeout",
  "dependency": "inventory-api",
  "retry_count": 2
}
~~~

Traces and logs must agree on IDs within the same context; if worker-pool logs lack trace IDs, inspect context propagation or MDC wiring rather than assuming async tasks inherit thread-local logging state. For metrics, pairing an `http.server.request.duration` histogram (by route/status) with trace **exemplars** lets responders jump directly from a tail-latency alert to a concrete waterfall, subject to exporter and backend support.

## 11. Testing Distributed Tracing: Don't Just Glance at Dashboards

To test thoroughly, run at least **Orders → Inventory** over HTTP plus an async/queue flow, exercising successes, 4xx, 5xx, timeouts, and retries. Export telemetry to a test collector/backend or use the OTel SDK's in-memory exporter in unit/integration tests where appropriate.

### 11.1. Testing HTTP Propagation

Send a request with a valid `traceparent`:

~~~bash
curl -i -X POST "http://localhost:8080/v1/orders" \
  -H "Content-Type: application/json" \
  -H "traceparent: 00-8c1f8e4e312f4cc3be553e2511c6db25-d71dbd6c211a1c08-01" \
  -d '{"items":[{"sku":"BOOK-42","quantity":1}]}'
~~~

`curl` only transmits the header; seeing traces requires **instrumenting the app and configuring an exporter**. The API also needs valid schema/auth (the sample body above may not match your production contract). Inspect Orders' inbound server span and outbound Inventory call: same trace ID, distinct span IDs, valid parent–child link, and check response status regardless of whether the API echoes trace IDs to callers.

Additional test cases:

1. **Missing `traceparent`:** server starts a trace per policy without failing business logic.
2. **Malformed header:** propagator ignores/replaces safely without returning 500 from header parsing.
3. **Multi-node routing:** load balancer routes across instances A/B without breaking trace context mid-journey.
4. **Thread pools:** spans inside async tasks have proper parents/links and logs carry the corresponding trace ID where expected.
5. **Outbound HTTP:** client instrumentation sends `traceparent` to dependencies without leaking internal headers to untrusted domains.
6. **Message queues:** producer–consumer traces or links connect, queue age is measured separately, and redeliveries are not mistaken for single requests.
7. **Errors and retries:** client spans/attempts or events expose retry budgets, timeouts, and backoff without leaking sensitive exception messages.
8. **Sampling and exporter outages:** the API still fulfills business requests; instrumentation/exporters never block requests indefinitely when the collector stalls.

### 11.2. Unit Test Example with an In-Memory Span Exporter

JUnit snippet using OTel SDK test utilities (assuming `opentelemetry-sdk-testing` matching your SDK version). It verifies a business span **is created, named properly, and leaks no PII**; HTTP propagation still requires separate integration tests.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.data.SpanData;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void businessSpanContainsNoCustomerEmail() {
    InMemorySpanExporter exporter = InMemorySpanExporter.create();
    SdkTracerProvider provider = SdkTracerProvider.builder()
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();
    try {
        Tracer tracer = provider.get("test.orders");
        Span span = tracer.spanBuilder("orders.reserve-stock").startSpan();
        try (Scope ignored = span.makeCurrent()) {
            span.setAttribute("orders.item_count", 2L);
        } finally {
            span.end();
        }

        List<SpanData> spans = exporter.getFinishedSpanItems();
        assertEquals(1, spans.size());
        assertEquals("orders.reserve-stock", spans.get(0).getName());
        assertFalse(spans.get(0).getAttributes().toString()
            .contains("linh@example.com"));
    } finally {
        provider.close();
    }
}
~~~

This test only proves one sample span lacks a specific email string; production verification must cover exception paths, headers, payloads, queue messages, and active processors/exporters. Never assert every span exists when sampling < 100%; use an `always_on` sampler or dedicated test provider in tests for deterministic results.

### 11.3. Testing with Fault Injection

| Injected Fault | What the Trace Should Show | Corroborating Metric / Log |
| --- | --- | --- |
| 800 ms Inventory delay | Linked client and server spans, lengthened critical path | Orders p95 rises; Inventory latency rises |
| HTTP pool of 1 connection with 20 parallel requests | Long client-span gap before server span | Pending-acquire, active pool, timeouts |
| 50 N+1 queries | Repeated JDBC spans within one request | DB query count, connection metrics |
| Inventory returns 503 twice then 200 | Retry attempts, backoff/deadline | Upstream 503s, retry counter |
| Queue worker paused for 60 s | Delayed consumer start vs. enqueue | Queue age/depth rises |
| Collector/exporter unavailable | Dropped/export-failed metrics; API stays responsive | Exporter errors, memory/queue |

Keep fault injection in controlled environments with strict deadlines and load caps; never disrupt production just to capture a trace.

## 12. Investigation Workflow and Optimization Decisions

A short playbook when someone reports "the REST API is slow":

~~~text
1. Pinpoint symptoms: route/method, time window, environment, release,
   p50/p95/p99, error rate, request rate, 429/503.
2. Pull slow traces + normal traces from the same cohort.
3. Locate the critical path, HTTP client/server spans, and gaps.
4. Correlate pool/queue/DB/cache/retry metrics and logs by trace_id.
5. Form a root-cause hypothesis (e.g., 300 ms spent acquiring a connection).
6. Change one controlled variable; avoid hiding symptoms with bigger timeouts.
7. Re-check SLOs, p95/p99, throughput, errors, and cost; roll back if worse.
~~~

**A single trace does not prove causality.** A 300 ms SQL span might be a symptom of overload from a retry storm rather than the original trigger. Confirm with metric trends, deploy history, pool state, incoming load, and controlled tests. If every span looks fast yet end-to-end requests are slow, inspect **uninstrumented layers**: ingress queues, TLS, app thread queues, proxy buffering, client network/browser time, or gaps from lost context.

## 13. Practice Exercises

**Exercise 1 — Computing the critical path.** An API executes: auth 20 ms → Inventory 250 ms **in parallel** with Pricing 80 ms → wait for both → Payment 140 ms → DB save 30 ms. Ignore overhead. (a) What is the approximate total latency? (b) If Pricing is optimized to 10 ms, how much does latency drop? (c) If Inventory is optimized to 90 ms, what is the new total latency? (d) If Pricing degrades to 310 ms, how does the critical path shift?

**Exercise 2 — Finding the right bottleneck.** A trace for `POST /v1/orders` takes 900 ms. The HTTP client span calling Inventory takes 600 ms, yet the Inventory server span is only 90 ms, and HTTP pool `pendingAcquire` metrics spike. List at least three hypotheses to measure next and propose fixes **beyond simply adding CPU to Inventory**.

**Exercise 3 — Designing instrumentation.** Sketch a trace for Gateway → Orders → Inventory → PostgreSQL, plus a `CompletableFuture` task and an `OrderCreated` event to a worker. Mark where `traceparent` is injected/extracted, how to choose parent vs. link for async jobs, stable span names, and allowed attributes. List 5 sensitive data items to strictly exclude from traces.

**Exercise 4 — SLOs and sampling.** A service handles 5,000 req/s with 12 spans per request. (a) Compute spans/s at 100% capture. (b) Estimate spans/s under 10% trace-level head sampling (assuming downstream services honor the parent decision). (c) Why should you not compute p99 from tail-sampled traces biased toward errors and slow calls?

**Exercise 5 — Fault testing.** Build an integration test with an HTTP client calling an Inventory stub configured to return 503 twice and then 200. Verify the API response, timeout/retry budget, and trace containing the individual attempts or retry events.
