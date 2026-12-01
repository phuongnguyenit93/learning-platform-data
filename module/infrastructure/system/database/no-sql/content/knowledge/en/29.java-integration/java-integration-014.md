# Request Identification, Metrics, and Diagnostic Logging

## 1. Opening Scenario: Same Timeout, Unknown Which Request Wrote Data

A Java API receives a request to create an order. The user clicks “Place Order” once, yet the gateway returns `504 Gateway Timeout`. Meanwhile, one order exists in the database, and the system recorded two `insert` calls.

Operations finds scattered log lines:

```text
17:00:00.100 INFO  POST /orders
17:00:00.300 WARN  Mongo write timeout
17:00:00.450 INFO  retry attempt
17:00:00.610 INFO  order created
17:00:00.700 WARN  gateway timeout
```

Without a request ID, operation ID, or shared trace, they cannot tell:

- Which request that `retry attempt` line belongs to.
- Whether `order created` came from the first attempt or the second.
- Whether the timeout occurred before commit or only dropped the ACK after commit.
- Whether wait time happened in the connection pool, the network, or the database.
- Whether the two `insert` calls represent two distinct business operations or one intent replayed.
- Whether an error in Search/Redis relates to the newly created order.

For effective diagnostics, the application should emit a correlated telemetry chain:

```text
Request R-7f2d
  Operation CREATE_ORDER O-92c1
    Trace 4d8e...
      HTTP span
      ValidateOrder span
      MongoDB insert attempt=1
      MongoDB lookup after timeout
      Outbox write
      Publish event E-1001
```

These identifiers **do not replace one another**. `requestId` identifies one HTTP attempt; `operationId` identifies one business intent needing idempotency; `traceId` links spans across the execution flow; `eventId` identifies an emitted event; and `db request ID` is typically assigned by the driver or engine within its own scope.

This lesson guides **observability design for Java–NoSQL integration**: assigning properly scoped identifiers, emitting meaningful metrics, structured logging, propagating context across boundaries, and using telemetry to investigate incidents.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `requestId`, `traceId`, `spanId`, `correlationId`, `operationId`, `idempotencyKey`, `eventId`, `resourceId`, and driver/database identifiers.
2. Generate request IDs at the ingress boundary, safely handle client-supplied IDs, and propagate IDs over HTTP.
3. Use **SLF4J MDC** for structured logging in synchronous flows, while understanding hazards when moving to async/reactive code.
4. Use **OpenTelemetry** to link spans across API, repository, database, and event consumer layers.
5. Instrument **Micrometer** for counters, timers, histograms, retries, and transaction outcomes.
6. Design bounded-cardinality metric labels; keep granular IDs in logs and traces rather than metric labels.
7. Separate client, connection pool, network, database, cache, and queue latencies.
8. Record query fingerprints and error classes without logging raw queries containing sensitive data.
9. Monitor MongoDB, DynamoDB, Cassandra, Redis, and Elasticsearch/OpenSearch according to driver capabilities.
10. Build dashboards, alerts, runbooks, and fault tests to diagnose timeouts, hot partitions, scans, retry storms, and out-of-sync projections.

## 3. Three Questions Telemetry Must Answer

Effective observability lets you ask:

**“What happened to one specific operation?”**

Requires request/correlation IDs, trace spans, operation status, and timestamps.

**“What is happening to the system as a whole?”**

Requires request rates, error rates, latency distributions, saturation, retry rates, and backlogs.

**“Why did it happen?”**

Requires scoped detailed logs/traces, query shapes, driver metrics, database diagnostics, deployment events, and temporally correlated evidence.

Roughly mapping to the three pillars:

```text
Log:    A discrete recorded event with structured fields.
Metric: An aggregated count or distribution over a time window.
Trace:  Execution path and parent-child relationships across stages.
```

Logging every request without aggregate metrics hides systemic failures. Having only a p99 histogram without traces hides where requests stall. Having only a trace ID without a business operation ID prevents verifying outcomes across client retries.

## 4. Distinguishing Identifier Types

| Identifier | Scope | Created By | Purpose |
| --- | --- | --- | --- |
| **Request ID** | One pass through API/gateway | Gateway or API | Locate logs for one HTTP request |
| **Correlation ID** | A chosen workflow | Gateway/app/orchestrator | Link multiple messages by convention |
| **Trace ID** | One distributed trace | Tracing system | Connect spans across services |
| **Span ID** | One span | Tracing system | Distinguish one stage inside a trace |
| **Operation ID** | One business intent | Client or server | Track progress and recover outcomes |
| **Idempotency key** | One intent applied at most once | Client or server | Deduplicate retries per business contract |
| **Event ID** | One domain event | Event producer/source | Deduplicate during publish/consume |
| **Resource ID** | One document/item/aggregate | Business/data layer | Locate persisted data |
| **Driver request ID** | One protocol/connection call | Driver | Pair command started/succeeded/failed events |
| **Transaction ID** | One engine-scoped transaction | Driver/server | Investigate commits and aborts |
| **Log offset/sequence** | One stream/partition | Broker/CDC | Replay and ordering within a defined scope |
| **Tenant ID** | One customer/organization | Domain/auth layer | Authorization/isolation; potentially sensitive |

### 4.1. Request ID Is Not an Idempotency Key

A user submits an order creation intent. The browser times out and retries:

```text
HTTP request 1: requestId=REQ-A, operationId=ORDER-100
HTTP request 2: requestId=REQ-B, operationId=ORDER-100
```

Two distinct HTTP requests can share one **logical business operation**.

If you use each attempt’s fresh request ID as the idempotency key, the system can create two orders.

### 4.2. Trace ID Does Not Automatically Persist Across Retries

A browser retry can open a new HTTP request and a new trace. Thus:

```text
traceId=T1, operationId=R100
traceId=T2, operationId=R100
```

is normal. Use **trace links** or operation lookups to connect traces instead of forcing independent retries to share one long-lived trace context indefinitely.

### 4.3. Event ID Is Not a Span ID

An event redelivered three times by a broker keeps `eventId=E1001`, yet each delivery creates a separate span:

```text
E1001 attempt 1 -> trace T1 / span S1
E1001 attempt 2 -> trace T2 / span S2
E1001 attempt 3 -> trace T3 / span S3
```

Use event IDs for deduplication; use trace/span IDs for execution diagnostics.

## 5. Flow Model from HTTP to NoSQL and Event Consumers

```mermaid
flowchart TD
    C["HTTP Client"] --> G["Gateway: requestId"]
    G --> A["Java API: traceId / operationId"]
    A --> V["Validation span"]
    A --> R["Repository span"]
    R --> D[("NoSQL database")]
    A --> X[("Outbox / event intent")]
    X --> P["Publisher span"]
    P --> B[("Broker")]
    B --> E["Consumer span"]
    E --> IDX[("Search / Read model")]
    A --> O["Metrics, logs, traces"]
    R --> O
    P --> O
    E --> O
```

Example for one intent:

```text
operationId = OP-1001

  requestId = REQ-1
  traceId   = TRACE-A
  dbAttempt = 1
  result    = TIMEOUT_UNKNOWN

  requestId = REQ-2
  traceId   = TRACE-B
  dbAttempt = 2
  result    = ALREADY_COMPLETED

  eventId   = EVT-1001
  consumer  = search-indexer
  outcome   = APPLIED
```

Linking traces by operationId must respect **security and access control**. Never treat any ID as an authorization token or expose it indiscriminately across tenants.

## 6. Where Are Identifiers Generated?

Define a policy at the **ingress boundary**:

1. Gateway receives the HTTP request.
2. If a client-supplied request ID header meets policy rules, either preserve or replace it.
3. If missing or invalid, the server generates an ID.
4. API places the accepted ID into structured logs and response headers.
5. API continues trace context according to trust rules.
6. When recording business operations, keep a stable `operationId` per intent.
7. When emitting events, keep a stable `eventId` across publish retries.

### 6.1. UUID Is One Option

```java
import java.util.UUID;

String requestId = UUID.randomUUID().toString();
```

Random UUIDs suit many correlation use cases. Yet a randomly generated ID **does not enforce business uniqueness without an atomic database constraint** if used as a resource key.

### 6.2. ULID, UUIDv7, and Sortable IDs

Time-prefixed ID formats help **approximate sorting by creation time**. However:

- Clocks drift across hosts.
- An earlier-generated request does not always commit first.
- Two processes can generate IDs at the same timestamp.
- Lexical ID order does not substitute for commit order or causal order.

Never rely on lexical ID ordering as strict proof of cross-shard transaction ordering.

### 6.3. Client-Supplied IDs Are Untrusted Input

Never write raw arbitrary headers straight into logs:

```http
X-Request-ID: a-very-long-string-with-control-characters-...
```

Risks include log injection, storage bloat, high cardinality, and confusion. Validate **length, charset, and format**, or replace with server-generated IDs; if partner IDs must be retained, store them in a validated separate field.

## 7. W3C Trace Context and HTTP Propagation

For distributed tracing, the standard header is:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Conceptual structure:

```text
version - trace-id - parent-id - trace-flags
```

Participants use W3C Trace Context to stitch parent/child spans. Instrumented outbound HTTP calls inject context into headers; inbound services extract and continue the trace.

### 7.1. Three Distinct Responsibilities

- **Trace context propagation:** carries trace identifiers and sampling flags.
- **MDC propagation:** binds selected logging fields to the active execution context.
- **Business context propagation:** passes operation/tenant identity strictly to authorized services.

Never dump all three into an unbounded `Map<String,String>` forwarded to every downstream service.

### 7.2. Trace Context Is Not Authorization

External callers can craft any `traceparent`. Systems may accept it for tracing support, yet must never treat trace IDs, baggage, or arbitrary headers as proof of authentication.

### 7.3. `tracestate` and `baggage`

- `tracestate` carries standardized, bounded vendor/tracing state.
- `baggage` propagates key-value pairs depending on instrumentation.

Baggage can travel to many downstream services. Never place API tokens, emails, session secrets, or sensitive PII into baggage just for convenience while debugging.

## 8. Designing the API Request-ID Contract

HTTP example:

```http
POST /orders
X-Request-ID: 1692ca50-cc0e-4dc8-9c93-d1c835af9209
Idempotency-Key: ORDER-T01-R100
Content-Type: application/json

{"sku":"P100","quantity":2}
```

Sample response:

```http
HTTP/1.1 202 Accepted
X-Request-ID: 1692ca50-cc0e-4dc8-9c93-d1c835af9209
Location: /operations/ORDER-T01-R100
Content-Type: application/json

{
  "operationId": "ORDER-T01-R100",
  "status": "PENDING"
}
```

In this example, `202` is valid only if the server **has durably recorded the request per contract**. If even persisting the intent hit an ambiguous outcome, the server must not falsely claim “accepted” without proof.

### 8.1. How Request IDs in Responses Help

When users report errors, they can share the request ID so support locates matching traces/logs. Support must still enforce access permissions before reading details; the ID is not a credential.

### 8.2. When the Gateway Already Assigns a Request ID

If a trusted reverse proxy assigns IDs under clear policy, the API can preserve them for consistency. Still confirm whether that gateway ID identifies **one HTTP hop**, **one client request**, or **one trace**, since gateway conventions vary.

## 9. Structured Logging: Every Log Line Is a Data Record

Plain-text logs like:

```text
Timeout when creating order
```

are far harder to query than structured records:

```json
{
  "timestamp": "2026-11-14T10:02:30.123Z",
  "level": "WARN",
  "service": "order-api",
  "environment": "production",
  "requestId": "REQ-7F2D",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "operationRef": "hash-or-masked-reference",
  "operation": "CreateOrder",
  "dbSystem": "mongodb",
  "dbCollection": "orders",
  "dbQueryShape": "insertOne_by_stable_id",
  "attempt": 1,
  "elapsedMs": 842,
  "outcome": "UNKNOWN_AFTER_TIMEOUT",
  "errorType": "NETWORK_TIMEOUT",
  "message": "DB write outcome not confirmed"
}
```

### 9.1. Benefits

- Filter by operation and result class.
- Group logs by trace or request.
- Compare latency before and after deployments.
- Find every attempt tied to one business operation.
- Reconstruct timelines spanning multiple services.
- Aggregate error reasons without parsing free-form text.

### 9.2. Log Schemas Need Consistency Too

If one service logs `request_id`, another `correlationId`, and a third `req`, search tools must map three names. Standardize field names and version logging conventions when needed.

### 9.3. Not Every Log Must Populate Every Field

Startup logs have no `requestId`. Background compaction logs may only carry `node` and `jobId`. Never inject fake IDs just to satisfy a schema.

## 10. Log Levels: ERROR, WARN, INFO, DEBUG

| Level | Typical Usage | Example |
| --- | --- | --- |
| **ERROR** | Failure affecting outcome or needing action | Unable to recover commit outcome after retry budget |
| **WARN** | Recoverable anomaly | Retry #2 due to throttling |
| **INFO** | Key business/lifecycle transition | Operation accepted or completed |
| **DEBUG** | Technical detail on demand | Query fingerprint, selected route |
| **TRACE** | Deep/high-volume diagnostics | Controlled driver protocol traces |

### 10.1. Do Not Turn Transient Timeouts into Thousands of ERRORs

If the SDK transparently retries once during failover and succeeds, emitting a structured event with `retryReason` is useful without raising ERROR for every transient attempt.

Conversely, if the terminal result is `UNKNOWN`, that is a critical operational event that must be recorded prominently.

### 10.2. One Event Logged at Many Layers

If repository, service, controller, and gateway all log **the same exception** at ERROR, one incident manufactures four error records per request.

Designate which layer owns **terminal error logging**, while lower layers contribute scoped span events and metrics as needed.

## 11. SLF4J MDC in Java: Foundation for Log Correlation

**Mapped Diagnostic Context (MDC)** stores key-value fields bound to the current logging thread/context. With SLF4J:

```java
import org.slf4j.MDC;

public final class MdcExample {
    public void handle(String requestId) {
        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", requestId)) {

            // Logs inside this scope can include requestId
            // if the logging backend and pattern/encoder are configured.
            doWork();
        }
    }

    private void doWork() {
        // Illustrative logic.
    }
}
```

MDC only works when the logging backend supports it and the encoder outputs the field. **Calling `MDC.put` alone does not produce JSON logs** without configuring Logback/Log4j/structured encoders.

### 11.1. Why Is Cleanup Mandatory?

Servlet containers reuse threads:

```text
Thread-17 handles Request A
Thread-17 is reused for Request B
```

If Request A forgets to clear `requestId`, Request B’s logs inherit A’s ID—damaging diagnostics as well as privacy/tenant isolation.

### 11.2. Use `try/finally`

```java
MDC.put("requestId", requestId);
try {
    processRequest();
} finally {
    MDC.remove("requestId");
}
```

`finally` must run on exceptions too. In nested scopes, carefully **restore the previous MDC value** rather than wiping context owned by outer layers.

## 12. Example Servlet Filter Assigning Request IDs

In Jakarta Servlet API applications, a conceptual filter looks like:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;

import java.io.IOException;
import java.util.UUID;

public final class RequestIdFilter implements Filter {

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletRequest req = (HttpServletRequest) request;
        HttpServletResponse res = (HttpServletResponse) response;

        String inbound = req.getHeader("X-Request-ID");
        String requestId = isAcceptedId(inbound)
            ? inbound
            : UUID.randomUUID().toString();

        String previous = MDC.get("requestId");
        MDC.put("requestId", requestId);

        try {
            res.setHeader("X-Request-ID", requestId);
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove("requestId");
            } else {
                MDC.put("requestId", previous);
            }
        }
    }

    private static boolean isAcceptedId(String id) {
        return id != null
            && id.length() >= 8
            && id.length() <= 64
            && id.matches("[A-Za-z0-9_-]+");
    }
}
```

**Limitations of this example:**

- Must be registered according to your framework/container.
- Covers standard synchronous dispatches; async servlets or re-dispatches require lifecycle-aware context attachment and cleanup.
- Client headers may need to be **replaced unconditionally** at trust boundaries; trusting inbound headers is only conditional policy.
- Trace IDs should come from OpenTelemetry instrumentation rather than inventing trace semantics with a UUID in a Filter.
- `X-Request-ID` is not a substitute for W3C `traceparent`.

## 13. MDC Across `ExecutorService`: Thread Boundaries Easily Drop Context

In an application:

```java
executor.submit(() -> repository.save(order));
```

the task runs on a different thread. MDC bound to the calling thread **does not automatically propagate** across standard executor implementations.

Controlled snapshot propagation:

```java
import org.slf4j.MDC;

import java.util.Map;
import java.util.concurrent.ExecutorService;

public final class MdcExecutor {
    private final ExecutorService executor;

    public MdcExecutor(ExecutorService executor) {
        this.executor = executor;
    }

    public void executeWithMdc(Runnable task) {
        Map<String, String> captured =
            MDC.getCopyOfContextMap();

        executor.execute(() -> {
            Map<String, String> previous =
                MDC.getCopyOfContextMap();

            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        });
    }
}
```

### 13.1. Why Restore Context?

Executor threads get reused. Calling `MDC.setContextMap(captured)` without restoring or clearing leaks the prior request ID onto subsequent tasks.

### 13.2. MDC Does Not Propagate Full Trace Context

The snippet above copies **logging fields only**. OpenTelemetry context also carries the active span and baggage; use tracer propagation APIs or supported executor instrumentation.

If you copy only a `traceId` string via MDC without propagating span context, logs show a trace ID while child spans split into unrelated traces.

### 13.3. Context Propagation Has Overhead

Do not copy full request bodies, auth tokens, or tenant-sensitive payloads across async tasks merely for logging; copy the minimal set. For tasks running long after the HTTP request closes, decide whether they belong inside the original trace or a new linked trace.

## 14. Java Async, CompletableFuture, Virtual Threads, and Reactor

Each concurrency model demands its own context-propagation approach.

### 14.1. `CompletableFuture`

A `thenApplyAsync` lambda can execute on another pool; never assume caller-thread MDC survives. Use instrumented executor wrappers and verify error and cancellation paths.

### 14.2. Virtual Threads

Virtual threads aid blocking concurrency without turning `ThreadLocal` or MDC into global cross-request context. Scope and clean up context just like platform threads, keeping secrets and stale context short-lived.

### 14.3. Reactor / WebFlux

In reactive pipelines, execution switches threads repeatedly. Plain `ThreadLocal` MDC is unreliable for tracking request context.

Use **Reactor Context** paired with supported framework/observability context-propagation bridges so MDC populates cleanly at log sites when needed.

Pseudocode:

```java
return reactiveRepository.findById(orderId)
    .contextWrite(ctx ->
        ctx.put("requestId", acceptedRequestId)
    );
```

This merely demonstrates storing context in Reactor—**it does not automatically turn entries into MDC fields or span attributes**. Exact wiring depends on Reactor, Micrometer Context Propagation, OpenTelemetry, and Spring versions.

### 14.4. Never `.block()` on an Event Loop Just for Logging

Blocking a reactive chain stalls event loops via head-of-line blocking. Observability instrumentation must match the execution model and never become a latency bottleneck itself.

## 15. OpenTelemetry: Traces, Spans, Context, Attributes

OpenTelemetry provides APIs, SDKs, and instrumentation to record distributed traces.

Sample trace tree:

```text
TRACE-1
  span: HTTP POST /orders             500 ms
    span: ValidateRequest               5 ms
    span: CreateOrder                   470 ms
      span: MongoDB insertOne           390 ms
        event: retry
      span: MongoDB findOne              60 ms
    span: SerializeResponse              3 ms
```

A span records:

- Trace ID and Span ID.
- Parent span or trace links.
- Start and end timestamps.
- Attributes describing the operation.
- Timestamped events during execution.
- Status and error details.

### 15.1. OTel Java API Example

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class TracedOrderService {
    private final Tracer tracer;

    public TracedOrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public void createOrder(String operationType) {
        Span span = tracer.spanBuilder("orders.create")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("app.operation", operationType);
            performCreate();
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setAttribute("app.error.type",
                ex.getClass().getSimpleName());
            throw ex;
        } finally {
            span.end();
        }
    }

    private void performCreate() {
        // Service/repository call.
    }
}
```

Assumes `Tracer` is configured from a compatible SDK or agent. Never copy raw stack traces containing secrets into span attributes; `recordException` still requires sensitive-data redaction and sampling rules.

### 15.2. Automatic vs Manual Instrumentation

**Automatic instrumentation** captures HTTP and database spans across supported libraries and runtimes.

**Manual instrumentation** adds business spans invisible at the network boundary:

```text
ReserveInventory
AuthorizePayment
ReconcileUnknownWrite
ApplySourceVersion
```

Do not wrap every trivial variable assignment in a span; spans incur overhead and should represent diagnostically meaningful stages.

## 16. Parent-Child, Trace Links, and Requests Spawning Background Jobs

An HTTP request may enqueue a job and finish, while the job executes 30 minutes later.

Two telemetry strategies apply:

- Continue the producer’s trace context in the consumer when timing and retention make sense.
- Start a fresh consumer trace with a **trace link** back to the producer context—especially for batched messages or long-delayed jobs.

Ensure relationships remain clear and context propagation obeys trust rules.

### 16.1. One Message Processed Multiple Times

```text
Event E1001 published once
Consumer attempt 1: timeout
Consumer attempt 2: success
```

Record distinct consumer spans sharing `eventId` with differing attempt numbers, tagging `messaging.operation` and `retry.attempt` per your stack’s semantic conventions.

### 16.2. Batches Containing Multiple Messages

A batch pulls events from many traces. Never arbitrarily make the first event’s trace the parent of all others. Use span links when multiple upstream traces feed one batch.

## 17. Trace Sampling: Keeping Signal Under Heavy Traffic

At 100,000 requests/s, storing every detailed trace can become prohibitively expensive.

Common strategies:

- **Head-based probability sampling** at trace origin.
- **Parent-based** honoring upstream sampling decisions.
- **Tail-based** at the collector, keeping error or high-latency traces per policy.
- **Rule-based** always sampling critical routes or operations.
- **Targeted temporary sampling** during live investigations.

### 17.1. The 1% Sampling Trap

A rare bug may vanish from sampled traces. **Absence of a failing trace never proves absence of errors.**

Metrics must capture complete totals or known coverage; traces explain sampled instances.

### 17.2. Tail Sampling Incurs Latency and Memory Cost

Collectors must buffer spans before deciding whether to keep a trace, consuming memory and adding delay. Collector overload during an incident can drop telemetry when you need it most.

### 17.3. Business-Critical Operations

For payments, stock reservations, permission revocations, and unknown commits, keep a **policy-backed durable audit trail** separate from sampled tracing. Traces never replace authoritative transaction ledgers.

## 18. Metrics: Measure Distributions, Not Just Request Counts

A database call can look fast at p50 while breaching SLOs at p99. Averages alone cannot guard SLOs.

Core groups:

| Category | Question | Sample Metric |
| --- | --- | --- |
| Traffic | How many requests/sec? | `app_db_operations_total` |
| Errors | Which failure classes occur? | `app_db_failures_total` |
| Duration | What is the latency distribution? | `app_db_duration_seconds` |
| Saturation | Are pools, nodes, or queues backing up? | `db_pool_pending`, `db_queue_depth` |
| Retries | How many DB calls per intent? | `app_db_retries_total` |
| Correctness | Any unknown or deduplicated outcomes? | `app_operation_unknown_total` |
| Freshness | How far behind are projections? | `projection_lag_seconds` |

Metric names are illustrative and not guaranteed to exist verbatim in every driver/exporter.

### 18.1. Counter

A counter increments when events happen:

```text
app_db_operations_total{db_system="mongodb",operation="insert",outcome="ok"}
```

Calculate throughput via **windowed `rate`/delta**, never by comparing cumulative totals across instances with different uptimes.

### 18.2. Gauge

A gauge reflects instantaneous state:

```text
db_pool_in_use
db_pool_pending
outbox_backlog
```

It rises and falls. Use gauges to spot current saturation while mindful of scrape intervals, aggregation, and label lifecycles.

### 18.3. Timer / Histogram

Timers measure durations. Histograms allow estimating quantiles from bucket counts when configured appropriately. Never average per-instance or per-shard p99 values to produce a cluster-wide p99.

## 19. Micrometer: Instrumenting NoSQL Operations

Java Micrometer example:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.Callable;

public final class DbMetering {
    private final MeterRegistry registry;

    public DbMetering(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(
            String operation,
            String dbSystem,
            Callable<T> action
    ) throws Exception {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.call();
        } catch (Exception error) {
            outcome = classify(error);
            throw error;
        } finally {
            Timer timer = Timer.builder("app.db.operation.duration")
                .description("Application-observed DB operation time")
                .tag("operation", operation)
                .tag("db_system", dbSystem)
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);

            sample.stop(timer);

            Counter.builder("app.db.operation.attempts")
                .tag("operation", operation)
                .tag("db_system", dbSystem)
                .tag("outcome", outcome)
                .register(registry)
                .increment();
        }
    }

    private static String classify(Exception error) {
        // Placeholder: map SDK-specific exceptions to a
        // finite, reviewed set of outcome classes.
        return "error";
    }
}
```

### 19.1. What Latency Does This Measure?

Wrapping `action.call()` measures **application-observed time**, which may include:

- Connection pool wait.
- Serialization.
- Network RTT.
- Server execution.
- Internal SDK retries.
- Deserialization.

It does **not equal database server execution time**.

### 19.2. Keep Tag Sets Finite

Never pass raw query strings, `userId`, `orderId`, `tenantId`, or raw keys into `operation`/`dbSystem`. Allow only a reviewed enum/set such as `findOrder`, `reserveStock`, `searchProducts`.

### 19.3. Separate Attempts from Logical Operations

`app.db.operation.attempts` increments once per wrapper call. A single `CreateOrder` might retry three times. Emit separate counters tracking **unique logical intents** reaching completion or unknown outcomes.

### 19.4. Micrometer Does Not Automatically Export Server Metrics

Micrometer instruments the Java application. MongoDB/Cassandra/DynamoDB/Redis emit separate server/service metrics. Plot both on aligned timelines without assuming identical units or resolution.

## 20. Histograms, p95/p99, and PromQL

Suppose the exporter publishes histogram series:

```text
app_db_operation_duration_seconds_bucket
app_db_operation_duration_seconds_sum
app_db_operation_duration_seconds_count
```

Illustrative PromQL calculating p99 per database operation:

```promql
histogram_quantile(
  0.99,
  sum by (le, operation) (
    rate(app_db_operation_duration_seconds_bucket[5m])
  )
)
```

Request rate:

```promql
sum by (operation) (
  rate(app_db_operation_attempts_total[5m])
)
```

Illustrative error ratio:

```promql
sum(
  rate(app_db_operation_attempts_total{outcome!="success"}[5m])
)
/
sum(
  rate(app_db_operation_attempts_total[5m])
)
```

**These Prometheus names are examples**; verify actual Micrometer naming rules, labels, and histogram export configuration before copying.

### 20.1. Why Not Average p99 Values?

Suppose Shard A serves 100 requests and Shard B serves 100,000 requests. Averaging their two p99 values misweights traffic completely and cannot reconstruct the true overall distribution.

With compatible histograms, sum bucket counts across matching dimensions first, then compute quantiles—never average precomputed quantiles.

### 20.2. Bucket Resolution Must Match SLOs

If your SLO is 100 ms yet buckets jump straight from 50 ms to 1 s, any p99 estimate near 100 ms loses precision. Pick bucket boundaries aligned to SLOs and observed latency distributions instead of accepting blind defaults.

### 20.3. Approximation Error and Footprint

Histograms approximate distributions via buckets, and high-cardinality tags multiply series counts. Enable detailed histograms selectively on key operations while watching metric footprint.

## 21. Metric Cardinality and Time-Series Explosion

Avoid:

```text
db_requests_total{order_id="O1001",tenant_id="T01"}
db_requests_total{order_id="O1002",tenant_id="T01"}
...
```

Across millions of orders, series multiply per ID—further multiplied by region, operation, outcome, and pod instance.

### 21.1. Explosion Math

Suppose a metric carries:

```text
10,000 order IDs
20 tenant IDs
5 operations
3 results
```

If all combinations materialize, cardinality reaches:

\[
10{,}000 \times 20 \times 5 \times 3 = 3{,}000{,}000
\]

Millions of series from a single metric. Real traffic may trigger fewer combinations, yet this demonstrates the magnitude of risk.

### 21.2. Safe vs Dangerous Labels

| Consider Including | Avoid Putting Directly in Labels |
| --- | --- |
| `db_system` | `raw_query` |
| `operation` from enum | `orderId` |
| `collection` from small list | `userId` |
| `region` | `email` |
| `result_class` | `phone` |
| `retry_reason` from enum | `accessToken` |
| `service` | `sessionId` |
| `shard` if small, bounded, controlled | `idempotencyKey` |
| `tenant_tier` | `tenantId` with millions of values |

`shard` is not automatically low-cardinality; if shards churn frequently, account for series growth.

### 21.3. Finding Hot Keys Without Exploding Labels

Use:

- Protected sampled logs and traces.
- Key-frequency sketches or bounded Top-N structures.
- Database-native hot-key/contributor analytics where supported.
- Fixed-cardinality hash buckets.
- Controlled offline query-log aggregation in an analytics system.

Note that a hot hash bucket does not automatically prove **one single key** is hot; several keys may collide into that bucket.

## 22. Design Query Fingerprints Instead of Logging Raw Queries

Two MongoDB queries:

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(20);
```

```javascript
db.orders.find({
  tenantId: "T02",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(20);
```

share one query shape:

```text
orders.find({tenantId:?,status:?})
.sort({createdAt:-1}).limit(?)
```

Fingerprints let you:

- Compare frequency and cumulative cost across identical query shapes.
- Pinpoint query shapes driving timeouts.
- Catch deployments turning targeted lookups into full scans.
- Compare performance across server upgrades.
- Reduce PII exposure compared to raw query literals.

### 22.1. Fingerprints Must Preserve Structural Meaning

Do not strip everything. Distinguishing:

```text
where tenantId=? and status=?
```

from:

```text
where status=?
```

is vital in a database sharded by `tenantId`. Dropping the shard key forces scatter–gather across all shards.

### 22.2. Keep Fingerprints Generic Enough

Including literal `tenantId`, `userId`, or raw request JSON destroys grouping and risks leaking data.

### 22.3. Query Plans Still Require Separate Inspection

Identical fingerprints do not guarantee identical cost: index availability, selectivity, partition size, and node load vary. Pair fingerprints with `keysExamined`, `documentsExamined`, read bytes, capacity units, and database execution plans.

## 23. Never Log Arbitrary Payloads and Credentials

Hazardous logging:

```java
log.debug("Executing query {}", rawQueryDocument);
log.error("Connection failed for URI {}", connectionUri);
```

Raw queries often hold emails, addresses, or tokens; connection URIs often embed usernames and passwords.

### 23.1. Data Minimization

Instead of:

```text
creditCard=4111111111111111
email=user@example.com
```

record:

```text
paymentProviderRef=masked-reference
dbQueryShape=payment.findByReference
resultClass=TIMEOUT_UNKNOWN
```

Diagnostic telemetry must follow data classification, access control, retention, encryption, and audit standards.

### 23.2. Hashing PII Is Not Automatically Safe

Unsalted hashes over emails or phone numbers fall easily to dictionary brute-force attacks. Where pseudonymization is required, consider managed-key HMAC, rotating tokens, or access-controlled lookup mappings—never claim raw hashes are “fully anonymized”.

### 23.3. Log Injection

Inputs containing newlines or control characters can forge log entries if encoders fail to escape properly. Structured JSON encoders and strict ingress validation mitigate this risk.

## 24. Breaking Down Latency Along the Database Path

An 800 ms request can split across:

```text
HTTP admission / app queue:   100 ms
Validation:                     5 ms
Connection pool wait:         400 ms
Network + DB server + codec:  250 ms
Serialization/response:        45 ms
                              -------
Total:                        800 ms
```

If you only measure `dbCallDuration=650 ms`, you do not yet know whether the server was slow.

### 24.1. Which Boundaries Need Instrumentation?

```text
incoming request
  -> application queue
  -> business logic
  -> connection acquisition
  -> outbound request
  -> server execution
  -> response receive
  -> retry/backoff
  -> final business status
```

Not every SDK exposes all intermediate timestamps. When gaps remain, label the measurement honestly as **application-observed latency**, never “server execution”.

### 24.2. Never Add Layer p99s Together

HTTP p99, pool wait p99, and server execution p99 **do not sum to end-to-end p99**. Each quantile summarizes different requests and correlations vary.

Inspect individual traces for a request’s critical path, and use a measured end-to-end histogram for overall distributions.

### 24.3. Queue Time Is Real User Time

If requests wait 500 ms for the pool and execute for 10 ms on the server, adding indexes barely touches API p99. Fix pool sizing, concurrency, retries, or operations holding connections too long.

## 25. Connection Pool Metrics

Across many NoSQL drivers, pools manage connections to nodes and endpoints.

Track where exposed by the SDK:

```text
connections_in_use
connections_available
connections_created_total
connection_acquire_wait
connection_acquire_timeout_total
pool_max_size
pool_pending_requests
```

### 25.1. Undersized Pool

An overly small pool builds long wait queues even with spare DB capacity. Conversely, raising pool limits indiscriminately floods the backend with concurrent heavy queries.

### 25.2. Resource Leaks

Unclosed cursors or sessions keep connections/resources pinned longer than intended. Monitor active pool connections, open cursors, heap/GC, and request lifecycles.

### 25.3. Per-Node Pools

A client may maintain separate pools per replica, shard, or endpoint. Total sockets can exceed a single `maxPoolSize` multiplied naively; verify exact driver pooling semantics.

## 26. Retries: Leave a Trace for Every Attempt

Example:

```text
operationId=R100

attempt=1:
  dbWrite=TIMEOUT
  result=UNKNOWN

attempt=2:
  dbWrite=CONDITION_FAILED
  lookup=EXISTING_OPERATION_MATCHED

final business status=COMPLETED
```

Looking only at Attempt 1 makes the order look failed. Looking only at Attempt 2 hides the preceding timeout. Track both **attempt metrics** and **logical outcome metrics**.

### 26.1. Useful Fields

```text
operation_type
attempt_number
retry_reason
backoff_ms
remaining_deadline_ms
db_request_ref
db_region
result_class
final_outcome
```

Keep granular IDs inside traces and logs; restrict metric labels to finite reason/outcome categories.

### 26.2. Retry Storms

If clients retry 3 times, the gateway retries twice, and the driver retries 3 times, one intent amplifies across layers.

Track:

```text
business_intents_total
db_attempts_total
retry_attempts_total
timeout_total
throttle_total
unknown_outcomes_total
```

A rising `db attempts / business intents` ratio paired with spiking p99 flags retry amplification.

### 26.3. Timeouts Are Not Certain Failures

Classify result categories explicitly:

```text
SUCCESS_ACKNOWLEDGED
CONDITIONAL_REJECTED
VALIDATION_REJECTED
THROTTLED
TIMEOUT_UNKNOWN
COMMIT_UNKNOWN
```

Never map every exception to `success=false` so dashboards treat timeouts as confirmed failures.

## 27. Idempotency and Telemetry Complement—Not Replace—Each Other

Request IDs and trace IDs reveal **what happened**. They do not stop duplicate writes.

An API carrying:

```text
requestId=REQ-A
traceId=TRACE-A
```

can still trigger two payment charges if retries send different provider IDs.

To block duplicate business effects, enforce:

- Stable business operation IDs / idempotency keys.
- Unique or conditional writes at the authoritative store.
- Atomic deduplication + side effects or safe outbox/saga workflows.
- Authoritative outcome lookups.
- Error-class-aware retry policies.
- Adequate retention windows.

Telemetry should record how those safeguards behaved, **never repurposing a trace ID as an idempotency key**.

## 28. Observing the MongoDB Java Driver

The MongoDB Java Driver supports command monitoring and connection pool monitoring depending on version.

Example command-monitoring skeleton using driver event types:

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.event.CommandEvent;
import com.mongodb.event.CommandFailedEvent;
import com.mongodb.event.CommandListener;
import com.mongodb.event.CommandStartedEvent;
import com.mongodb.event.CommandSucceededEvent;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class MongoMonitoring {
    private static final Logger log =
        LoggerFactory.getLogger(MongoMonitoring.class);

    public static MongoClient create(String uri) {
        CommandListener listener = new CommandListener() {
            @Override
            public void commandStarted(CommandStartedEvent e) {
                log.debug("mongo command start name={} request={}",
                    e.getCommandName(), e.getRequestId());
            }

            @Override
            public void commandSucceeded(CommandSucceededEvent e) {
                log.debug("mongo command ok name={} request={}",
                    e.getCommandName(), e.getRequestId());
            }

            @Override
            public void commandFailed(CommandFailedEvent e) {
                log.warn("mongo command failed name={} request={}",
                    e.getCommandName(), e.getRequestId());
            }
        };

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .addCommandListener(listener)
            .build();

        return MongoClients.create(settings);
    }
}
```

This illustrates the command-monitoring listener API in driver versions providing these types. Before rollout, check your exact driver version, event types, and listener overhead.

### 28.1. Driver Command Request ID Has Its Own Scope

`getRequestId()` pairs start and completion events for **one driver command**. Never treat it as the HTTP request ID or a cluster-wide unique identifier.

Multiple commands executed during one HTTP request get distinct driver request IDs.

### 28.2. Listeners Do Not Automatically Share the HTTP Thread’s MDC

Drivers may dispatch listener callbacks on different threads. Seeing command logs without `requestId` in MDC does not mean instrumentation broke—it typically reflects missing SDK context propagation.

Never read MDC blindly inside callbacks assuming it reflects the HTTP request. Combine library-supported tracing instrumentation, operation metadata, or explicit correlation mechanisms.

### 28.3. Never Log Full BSON Commands

Command documents can contain:

- User identifiers.
- Credential-like fields.
- Search input text.
- Personal data.
- Filter predicates.
- Session tokens in options.

Log only command name, duration, result class, and canonicalized query fingerprint; enable deeper capture strictly under redaction policies.

### 28.4. Pair with Server-Side Diagnostics

Slow commands can stem from:

```text
COLLSCAN
Blocking sort
High documentsExamined
Hot shard
Lock contention
Compaction/IO
Pool wait outside DB
```

Use `explain`, profiler output, slow-operation logs, and per-shard metrics per version and authorization to pinpoint causes. Driver command duration alone never proves server slowness.

## 29. Observing DynamoDB AWS SDK for Java v2

AWS SDK for Java v2 offers metrics, instrumentation, and execution interceptors in supported releases. Pair SDK telemetry with **CloudWatch service metrics**.

Key diagnostic dimensions:

```text
Table / GSI
Operation: GetItem, Query, PutItem, UpdateItem
HTTP status / SDK exception class
Attempt count
Retry reason
Consumed read/write capacity
Throttling
Latency
Region / endpoint
```

### 29.1. AWS Request ID

Service responses include a **service request ID** useful for AWS support and trace correlation. It differs from:

- Your Java API’s HTTP request ID.
- Your logical idempotency key.
- Individual SDK attempt numbers.
- DynamoDB item primary keys.

Retain service request IDs in protected logs/traces when available, yet never use them as business deduplication keys.

### 29.2. Retries and Attempt Metrics

When the SDK retries internally, one `DynamoDbClient.putItem()` call can encompass multiple HTTP attempts. Distinguish:

```text
one application-level call
multiple SDK HTTP attempts
one logical business operation
```

Use attempt-level SDK metrics to explain latency and throttling, without double-counting attempts across uncoordinated logging layers.

### 29.3. Throttling Reasons Carry Diagnostic Signal

A table with spare aggregate capacity can still throttle on a hot partition key or GSI. Inspect metrics scoped by table, index, operation, and throttling reason.

Never generalize 429s into “DynamoDB is slow” without inspecting partition load, GSI throttling, API shape, and SDK retries.

### 29.4. Guard IAM Headers and Item Payloads

SDK signing state and credential chains must never enter logs. Exclude request headers containing authorization signatures or session tokens. Region, table name, and operation class provide far safer, cleaner dashboard dimensions.

## 30. Cassandra: Tracing, Driver Metrics, and Consistency

Apache Cassandra Java drivers expose metrics per request, node, connection pool, and speculative execution depending on driver version.

Useful fields:

```text
queryShape=orders_by_tenant_day.select_recent
consistency=LOCAL_QUORUM
localDatacenter=dc1
coordinatorNode=<controlled-ref>
pagingStatePresent=true
attempt/retry reason
requestLatency
```

### 30.1. Never Put Raw CQL Literals into Metric Labels

Prepared query:

```sql
SELECT order_id, status
FROM orders_by_tenant_day
WHERE tenant_id = ?
  AND order_day = ?
LIMIT 20;
```

Fingerprint:

```text
orders_by_tenant_day.select_recent
```

Never place raw `tenant_id` (potentially huge cardinality) into metric labels.

### 30.2. Query Tracing Has Overhead

Cassandra supports built-in query tracing for targeted diagnostics. Enabling tracing across all production queries creates significant data and load overhead. Use authorized targeted/sampled tracing carefully without leaking sensitive partition keys.

### 30.3. LWT Conflicts vs Timeouts

An `IF NOT EXISTS` returning `applied=false` is clearly distinct from a `WriteTimeoutException` or uncertain outcome. Separate metric outcomes cleanly:

```text
CONDITION_FALSE
TIMEOUT_UNKNOWN
UNAVAILABLE
SUCCESS
```

Never blindly retry conditional business operations like regular reads.

### 30.4. Monitor Per Node and Per Partition

One hot logical partition can saturate a node even when token ranges look balanced. Combine per-node driver metrics, server latency/compaction metrics, top-partition diagnostics where available, and sampled traces.

## 31. Redis Lettuce / Jedis: Simple Protocol, Complex Workloads

Redis clients expose command latency, connect/reconnect events, and event-loop diagnostics depending on library.

Distinguish:

- Frequent `GET` bursts on a hot key.
- Huge `HGETALL` calls on a big key.
- `SLOWLOG` entries showing server-side slow commands.
- Client latency from network or connection pools.
- Cluster `MOVED`/`ASK` redirections.
- Cache misses triggering origin database load.
- Long-running Lua scripts blocking Redis.

### 31.1. Big Key Differs from Hot Key

```text
Key A = 20 MB, read once/day
Key B = 1 KB, read 50,000 times/sec
```

Key A is big; Key B is hot. Monitor both memory/serialization cost and access frequency.

### 31.2. Avoid Logging Raw Keys

Redis keys frequently embed user emails, session IDs, or tokens. Do not dump full raw keys into shared logs or labels.

To investigate hot keys, use approved sampling/top-key tooling or controlled hashed references.

### 31.3. Cache-Miss Correlation

Typical log trail:

```text
GET cache P100 -> MISS
DB GET product P100 -> slow
Cache SET -> success
```

Emit `cache_result`, origin query latency, and query class—without putting raw SKUs into every metric label.

### 31.4. TTL Expiry and Cache Stampedes

When a popular key expires, thousands of simultaneous misses can hammer MongoDB or DynamoDB. Traces tie cache misses to origin spikes, while per-route hit-ratio metrics expose broad regressions.

## 32. Elasticsearch / OpenSearch: Search Requests and Query Diagnostics

Java search clients should observe:

```text
index / alias
operation: search, bulk, index, delete
query fingerprint
shards contacted
request duration
timeout / partial failure
bulk item errors
search phase / fetch phase
```

### 32.1. HTTP Header Correlation

Certain search engines/versions support headers such as `X-Opaque-Id` to attach a client-supplied ID to logs and task diagnostics.

If used:

- Verify exact support in your product/version.
- Generate short, validated identifiers.
- Exclude PII and secrets.
- Never treat the header as authorization.
- Do not assume identical behavior across all Elasticsearch and OpenSearch versions.

### 32.2. Bulk Requests Have Per-Item Outcomes

A `200 OK` bulk HTTP response does not prove **every item** indexed cleanly. Track per-item failures, retries, and stable document IDs.

Metrics:

```text
bulk_requests_total
bulk_items_total
bulk_item_failures_total
bulk_retry_attempts_total
```

A batch of 1,000 items with 5 item errors must never be recorded as “all success”.

### 32.3. Profile API and Slow Logs

Search profiling and slow logs expose expensive shard and query phases at non-trivial cost. Enable selectively for targeted debugging rather than permanently cluster-wide.

### 32.4. Refresh Visibility Differs from Indexing ACK

After a source write, search visibility lags due to CDC, queues, and index refresh intervals. Pair `sourceVersion` with `projection_lag` metrics to distinguish “event hasn’t arrived” from “indexed yet not refreshed/searchable”.

## 33. Event Brokers and CDC: Preserving Correlation Across Async Hops

Sample event envelope:

```json
{
  "eventId": "EVT-O1001-V1",
  "aggregateId": "O1001",
  "aggregateVersion": 1,
  "operationRef": "masked-or-controlled-reference",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "traceContext": {
    "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
  },
  "payload": {
    "orderId": "O1001",
    "status": "PENDING"
  }
}
```

Trace context can live in **message headers** rather than the payload when supported by your broker/SDK. This JSON shows the concept, not a mandatory schema across brokers.

### 33.1. One Fixed Event ID Across Redeliveries

A publisher may deliver E1001 three times. The consumer logs:

```text
eventId=E1001
deliveryAttempt=3
result=DUPLICATE_IGNORED
```

and increments `consumer_deduplicated_total`, **without reapplying business side effects a third time**.

### 33.2. Parent Traces vs Consumer Traces

Consumers can continue the producer’s trace or open a linked trace depending on latency gaps and tooling. Keep links traceable without conflating eventId with trace ID.

### 33.3. Kafka / Stream Offsets

Offsets are meaningful strictly within **a specific partition or stream shard**—never compare offset 200 on partition A with offset 900 on partition B as a global timeline.

Across sharded CDC, log sequence numbers and resume tokens carry per-shard scope; do not reconstruct global ordering from client wall-clock timestamps.

## 34. Diagnostic Logs That Never Misrepresent Business Truth

Log lines must report **exactly what was observed**.

Wrong:

```text
ERROR: Order creation failed
```

when the actual observation was a post-write network timeout.

Accurate:

```text
WARN: Write response not received; outcome unknown
```

After lookup:

```text
INFO: Existing order located for operation; outcome confirmed
```

### 34.1. Unknown Commits

On timeout, the database may have committed. Never mark status `FAILED` solely because the client deadline elapsed.

Separate metrics:

```text
write_timeout_total
write_unknown_outcome_total
unknown_reconciled_success_total
unknown_reconciled_rejection_total
```

### 34.2. Validation Errors

A request rejected before touching the DB has a known outcome. Never log it as a “database timeout”.

### 34.3. Log Order Can Mislead

Different hosts experience clock skew and log pipeline lag. A larger `timestamp` does not guarantee an event happened later.

Reconstruct business ordering using `operationId`, `sourceVersion`, event sequence numbers, transaction metadata, and parent-child trace relationships. Log timestamps never override consensus commit order.

## 35. Audit Logs Differ from Diagnostic Logs

**Diagnostic logs** serve latency, error, and resource troubleshooting; they may use sampling and shorter retention per policy.

**Audit logs** serve as authoritative evidence of who did what, under which authorization, which outcome was confirmed, and which state changed—requiring stricter immutability, retention, and access control.

Example:

```text
Diagnostic:
  "MongoDB write timeout after 800 ms"

Audit:
  "Operation R100 terminal state COMPLETED,
   Order O1001 version 1,
   authorized actor reference A..."
```

Never rely on sampled `DEBUG` logs as a financial or security audit trail.

### 35.1. Audits Must Also Omit Raw Secrets

Recording actor identity never requires logging passwords, card numbers, or access tokens. Use controlled actor references under retention and privacy policies.

### 35.2. Sampling Audits Destroys Evidence

For operations subject to mandatory auditing, never apply a 1% trace sample rate to audit records.

## 36. Complete Metric Set per Logical Operation

In an Order API, distinguish:

```text
HTTP Requests
Business Intents
DB Attempts
DB Acknowledged Writes
Business Outcomes
Event Publications
Consumer Applies
```

Example for one retried intent:

```text
HTTP requests:       2
Business intents:    1
DB write attempts:   2
DB ACK successes:    1
Order created:       1
Outbox event:        1
Broker deliveries:   3
Consumer applies:    1
```

These counts **do not need to match**.

### 36.1. Illustrative Metrics

| Metric | Logical Unit |
| --- | --- |
| `http_server_requests_total` | HTTP requests |
| `business_operations_total` | Unique intents |
| `business_completed_total` | Terminal business successes |
| `business_rejected_total` | Terminal business rejections |
| `business_unknown_current` | Intents currently awaiting outcome verification |
| `db_attempts_total` | Driver/application DB attempts |
| `db_timeout_total` | Observed timeouts |
| `db_retry_total` | Retry attempts |
| `outbox_pending_current` | Unpublished outbox events |
| `events_published_total` | Publish attempts/successes per contract |
| `consumer_event_dedup_total` | Skipped duplicate deliveries |
| `projection_applied_total` | Successful target updates |

Document each metric’s **exact scope and increment point** so dashboards do not double-count.

## 37. Java NoSQL Diagnostic Dashboard

Place these panels within the same synchronized time window:

```text
[1] HTTP request rate, error rate, p50/p95/p99
[2] Business operation outcomes: completed/pending/unknown
[3] DB operations/s by operation/collection/table
[4] DB client duration p95/p99
[5] Driver retries/throttling/connection errors
[6] Connection pool in-use/pending/acquire wait
[7] Query fingerprints by total cost and tail latency
[8] Database server CPU, IO, queue, slow queries
[9] Per-shard/partition load distribution
[10] Cache hit/miss and Redis latency
[11] Outbox/CDC lag and consumer backlog
[12] Deploy/failover/rebalance/config-change annotations
```

### 37.1. Never Rely Solely on Cluster Averages

One shard can hit 98% CPU while the cluster average reads 40%. Track max/median, per-shard p99, and controlled top-key shares.

### 37.2. Correlation Is Not Causation

If p99 and CPU spike together after a deployment, possible culprits include:

- A new query shape triggering full scans.
- Changed pool config injecting more concurrent requests.
- Modified retry policies.
- GC pauses.
- Concurrent batch jobs.
- Cross-region network routing shifts.

Inspect traces and query plans to pinpoint root cause.

### 37.3. Panels Depend on the Engine

No single dashboard fits every NoSQL product. DynamoDB highlights capacity units and index throttling; Cassandra highlights compaction and thread pools; Redis highlights command latency and evictions; MongoDB highlights shard targeting and locks; Search engines highlight coordinating and fetch/merge metrics.

## 38. Case Study: Slow Requests Despite Fast Database Server

Incident:

```text
POST /orders p99:          1,200 ms
MongoDB server execution:    18 ms
Pool acquisition p99:       950 ms
Retry rate:                normal
```

### 38.1. Hypothesis

Waiting occurs in the application/driver connection pool, not inside slow database query scans.

### 38.2. Verification Steps

- Inspect HTTP request trace spans.
- Check driver pool acquisition timers.
- Check database server query execution times.
- Track connections in use and pending acquires.
- Capture thread dumps for synchronous blocking.
- Hunt unclosed cursors or long transactions holding connections.
- Audit recent deployment changes to concurrency or pool sizes.

### 38.3. Resolution

- Close cursors and sessions cleanly.
- Cap concurrent expensive operations.
- Size pools against benchmarks and server capacity.
- Fix connection leaks.
- Shed or smooth traffic bursts.
- Enforce coherent timeout budgets.

Never add shards merely because someone sees “Mongo query latency 1.2s” when nearly all of it is pool acquisition wait.

## 39. Case Study: Hot Key Triggering a Retry Storm

A flash sale generates 8,000 conditional updates/s targeting one SKU. Metrics:

```text
ReserveStock p99:         850 ms
Conditional conflicts:    up 12x
DB attempt / intent:      up 4x
One shard write queue:    near limit
```

Logs/traces reveal either repeated attempts sharing one `operationId` or thousands of distinct operations hitting the same hotspot resource.

### 39.1. Distinguish Two Kinds of Contention

- **Retries of the same operation ID:** enforce idempotency without reapplying.
- **Distinct operation IDs hitting the same SKU:** enforce conditional stock invariants, admission queues, or escrow quotas.

### 39.2. Essential Signals

```text
requestId/traceId
operationId reference
dbAttempt
result=CONDITION_FAILED/TIMEOUT_UNKNOWN
hot-key contributor analysis
shard load
retries per intent
business successful reservations
```

### 39.3. Never Put Raw SKUs into High-Cardinality Labels

Use protected targeted/top-N logs and traces instead. Remember sampled key frequencies require accounting for sampling bias.

### 39.4. Never Retry Unboundedly

Retry storms overload the hot shard further. Enforce bounded retries, backoff, clear stock-out vs conflict handling, and stock invariants.

## 40. Case Study: Search Cannot Find Newly Created Data

Flow:

```text
Order API: MongoDB Order committed
Outbox: Event E1001 pending
Broker: not yet received
Search: missing Order O1001
```

Users see the created Order on the detail view while Search omits it.

### 40.1. Telemetry Correlation

```text
operationId=R100
  Order committed version=1
  Outbox eventId=E1001
  Publisher attempt=0
  Outbox pending age=120s
  Search sourceVersion=missing
```

This immediately reveals publisher/CDC lag, not lost writes in the Order DB.

### 40.2. Never Infer DB Failure from Search `NOT_FOUND`

Search is an eventual derived projection; never treat `NOT_FOUND` there as proof the authoritative store did not commit. Outcome lookups must query the authoritative datastore.

### 40.3. Freshness Metrics

Track:

```text
outbox_oldest_pending_age_seconds
cdc_checkpoint_age_seconds
projection_source_lag_seconds
consumer_apply_failures_total
```

Never track only completed events: if the consumer dies completely, a histogram of “processed event latency” still looks healthy.

## 41. Case Study: Disconnected Logs Across an Async Boundary

An HTTP API runs:

```java
log.info("Start order");
return CompletableFuture.supplyAsync(() -> {
    log.info("Save order");
    return repository.save(...);
});
```

The first log contains `requestId`; the second lacks it.

### 41.1. Likely Cause

MDC was set on the HTTP worker thread without propagation into the async executor. In Reactor applications, context lives in Reactor Context rather than `ThreadLocal`.

### 41.2. Solution

- Wire framework-appropriate context propagation.
- Restore/clean up context on every task exit.
- Propagate full trace context via proper APIs, not just raw strings.
- Keep propagated context fields minimal.
- Test thread reuse, cancellation, and exception paths.

### 41.3. Verification via Tests

Send two concurrent requests with distinct IDs spawning async tasks, and verify neither logs nor spans lose or swap IDs. In production, still never treat a request ID as authorization proof.

## 42. Actionable Alerts

A generic alert like:

```text
DB latency p99 > 1s
```

flags impact without localizing cause.

A sharper alert combines signals:

```text
ALERT DbPoolSaturation

IF
  connection_acquire_p99 > threshold
AND
  pending_requests > 0
FOR 5 minutes
```

Or:

```text
ALERT AmbiguousWrites

IF
  unknown_outcome_count > 0
AND
  oldest_unknown_age > operational_SLO
```

This is pseudocode—adapt to actual metric names and SLO targets.

### 42.1. What Should Every Alert Include?

- Dashboard link.
- Runbook link.
- Service, region, and operation name.
- Error class and start timestamp.
- PII-free trace/log query links.
- Owner / on-call rotation.
- Safe temporary load-shedding actions.
- Escalation criteria.

### 42.2. Alerts Must Never Leak Raw Data

Never embed access tokens or full order payloads in Slack or email alerts “for convenience”. Include controlled references pointing to access-controlled log viewers.

### 42.3. Alert on User Impact

Rising throughput with healthy p99 and spare capacity warrants capacity planning notice rather than a wake-up page. Conversely, rising unknown payment outcomes can warrant immediate high priority even at low volume.

## 43. Runbook for Investigating a NoSQL Timeout

### Step 1 — Confirm Blast Radius

Which endpoints, tenant tiers, regions, and SLOs are impacted? Check rates, p95/p99, error classes, and business success rates.

### Step 2 — Gather Trusted Request / Trace IDs

Pull from API responses, gateway logs, or support tickets. Access detailed logs under proper RBAC; never treat an untrusted caller-supplied ID as proof of data access rights.

### Step 3 — Locate Logical Operation ID

For mutations like CreateOrder/ReserveStock, locate the operation ID across logs and source records to see whether retries spawned extra HTTP requests.

### Step 4 — Build the Span Timeline

Inspect HTTP ingress, service logic, pool acquisition, driver command, retry/backoff delays, DB server execution, and downstream events.

### Step 5 — Classify the Error

Connection refused, auth failure, throttling, transient failover, conditional conflict, post-write network timeout, or unknown commit? Never collapse everything into “DB failed”.

### Step 6 — Align Metrics on One Timeline

Compare HTTP p99, driver attempts, pool waits, server CPU/IO, hot shards, networking, GC, and queues.

### Step 7 — Inspect Query Fingerprints

Targeted point read, range scan, sort, aggregation, batch, missing partition key? Did a deploy change filters or drop index coverage?

### Step 8 — Check the Authoritative Source

When write outcomes are ambiguous, never mint a new intent. Perform an authoritative lookup or conditional retry with the same key under supported consistency guarantees.

### Step 9 — Inspect Downstream Pipelines

Check outbox tables, brokers, CDC, Search, Redis, and Analytics. Separate normal propagation lag from dropped events.

### Step 10 — Apply Safe Mitigation

Enforce rate limits, tighten retry caps, pause noncritical batch jobs, scale capacity, tune pools, or roll back bad deployments using evidence. Never arbitrarily weaken consistency for money, inventory, or permissions.

### Step 11 — Verify Recovery

Compare before and after across latency, error rates, unknown outcomes, retry amplification, backlogs, resource saturation, and business correctness.

### Step 12 — Post-Incident Follow-Up

Document root-cause evidence, missing instrumentation, runbook updates, schema/query fixes, and regression tests needed.

## 44. Four Common Mistakes That Corrupt Telemetry

### 44.1. Double Counting

One failing request gets logged at the controller, repository, gateway, and SDK, and dashboards sum all four as separate incidents.

**Fix:** define clear metric scopes and ownership. Maintain distinct `http_errors_total` and `db_attempt_failures_total` without summing incompatible units.

### 44.2. Misleading Timestamps

Clock skew across two hosts reorders logs visually.

**Fix:** synchronize clocks, record causal trace links, operation IDs, source revisions/sequences, and uncertainty. Never treat UTC log timestamps as total commit order.

### 44.3. Missing Async Context

Child tasks either drop parent traces or inherit stale MDC values from prior requests.

**Fix:** propagate context explicitly per executor/reactive framework, clean up reliably, and test under concurrency.

### 44.4. Over-Instrumentation

Logging full DB command payloads and tracing every row inflates CPU, storage bills, and latency.

**Fix:** enforce bounded labels, selective spans, sampling, structured error classes, capacity budgets, and access controls.

## 45. Anti-Patterns and Fixes

| Anti-Pattern | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| One ID for every concept | Conflates HTTP attempts with business intents | Separate request, trace, operation, and event IDs |
| Generating a new idempotency key per retry | Risks double writes | Preserve one stable operation key |
| Using trace ID for authorization | Not a security credential | Enforce separate authentication/authorization |
| Trusting arbitrary `X-Request-ID` headers | Enables log injection / PII bloat | Validate or replace at ingress |
| Skipping MDC cleanup | Leaks IDs across pooled threads | Scoped MDC + `finally` cleanup |
| Copying MDC assuming traces follow | Trace context is separate | Use OTel context propagation |
| Relying on raw `ThreadLocal` in WebFlux | Work hops across event-loop threads | Reactor Context + context-propagation bridges |
| Labeling metrics by `orderId` | Time-series cardinality explosion | Keep IDs in logs/traces; bound metric labels |
| Logging raw queries / connection URIs | Leaks PII and credentials | Query fingerprints + redaction |
| Logging HTTP 504 as “DB didn’t commit” | ACK may have dropped post-commit | Model unknown outcomes + authoritative lookup |
| Emitting ERROR on every transient retry | Log noise and alert fatigue | Classify errors + log terminal outcomes |
| Tracking only average latency | Masks severe tail latency | Histograms for p95/p99 |
| Averaging per-shard p99s | Statistically invalid aggregation | Merge compatible histograms before quantile calc |
| Blaming DB server for all client latency | Pool/network may dominate | Layered spans and pool/server metrics |
| Using debug logs as audit trails | Sampling/retention gaps | Dedicated authoritative audit trail |
| Leaving heavy profilers on continuously | High overhead and privacy risks | Targeted, sampled diagnostics |
| Discarding cloud/service request IDs | Slows vendor incident debugging | Log controlled provider request refs |
| Counting raw HTTP calls as created orders | Retries distort business metrics | Dedicated business operation counters |
| Treating Search `NOT_FOUND` as DB failure | Projections lag asynchronously | Authoritative source lookups |
| Treating larger log timestamp as later commit | Clock skew across hosts | Source sequences/revisions |
| Alerts without runbooks | Slows incident response | SLO-tied alerts + clear diagnostic pointers |
| Monitoring only cluster averages | Hides hot shards/partitions | Per-shard/partition distributions |
| Retaining un-sampled traces forever | High cost and privacy risk | Sampling and retention policies |
| Never measuring telemetry overhead | Observability causes outages | Telemetry budgets and cardinality reviews |
| One identical dashboard/labels for all DBs | Engines differ drastically | Engine-specific operational metrics |

## 46. Multi-Level Instrumentation Testing

### 46.1. Unit Tests for Request IDs

- Missing header → server generates ID.
- Valid header → policy preserves or replaces correctly.
- Oversized header or control chars → rejected/replaced.
- Response header ID matches the ID written to logs.
- Exception paths still clean up MDC.

### 46.2. Integration Tests for Context Propagation

- Two concurrent requests never cross-contaminate context.
- `CompletableFuture` and Reactor chains propagate trace context.
- Cancellations and timeouts leave reused threads clean.
- Zero tokens or raw PII leak into span/log attributes.

### 46.3. Metric Tests

- One DB call increments `db_attempts_total` once per wrapper contract.
- One business operation retrying three times increments business intent count once.
- Error classes distinguish conditional rejections from timeouts.
- Histogram buckets cover SLO boundaries accurately.
- All tag values belong to bounded sets.

### 46.4. Fault Injection

| Scenario | Expected Telemetry Signal |
| --- | --- |
| Pool saturation | Pool pending/wait climbs while server time stays normal |
| Network timeout before response | `TIMEOUT_UNKNOWN` with scoped span error |
| DB commit with lost ACK | Lookup/dedup links matching operation IDs |
| Replica failover | Topology shift, retry reason, affected ops visible |
| DynamoDB throttling | Throttle reason, retries, consumed capacity |
| Cassandra LWT conflict | `CONDITION_FALSE` separated from timeout |
| Redis cache stampede | Cache miss jump paired with origin read spike |
| Search partial bulk failure | Per-item failure counts exposed beyond HTTP 200 |
| Event redelivery | Same `eventId` with consumer dedup increment |
| Outbox publisher halted | Pending age and checkpoint age climbing |
| Driver auth credential rotation | Auth failure spike followed by reconnect |
| Deployment altering query shape | Shift in query fingerprint and cost |
| Clock skew | Commit ordering ignores skewed log timestamps |

Run fault injection only in isolated test environments or under approved testing procedures.

## 47. End-to-End Log Timeline Example

Suppose an order creation request times out on its first write, yet subsequent lookup confirms the commit succeeded:

```json
{
  "timestamp": "2026-11-14T10:00:00.000Z",
  "level": "INFO",
  "requestId": "REQ-A",
  "traceId": "TRACE-A",
  "operationRef": "OP-REF-100",
  "stage": "ORDER_ACCEPTED"
}
```

```json
{
  "timestamp": "2026-11-14T10:00:00.200Z",
  "level": "WARN",
  "requestId": "REQ-A",
  "traceId": "TRACE-A",
  "operationRef": "OP-REF-100",
  "dbSystem": "mongodb",
  "queryShape": "orders.insertStableId",
  "attempt": 1,
  "stage": "DB_RESPONSE_TIMEOUT",
  "outcome": "UNKNOWN"
}
```

```json
{
  "timestamp": "2026-11-14T10:00:00.270Z",
  "level": "INFO",
  "requestId": "REQ-A",
  "traceId": "TRACE-A",
  "operationRef": "OP-REF-100",
  "stage": "AUTHORITATIVE_LOOKUP",
  "result": "EXISTING_ORDER_FOUND"
}
```

```json
{
  "timestamp": "2026-11-14T10:00:00.330Z",
  "level": "INFO",
  "requestId": "REQ-A",
  "traceId": "TRACE-A",
  "operationRef": "OP-REF-100",
  "stage": "BUSINESS_COMPLETED",
  "resourceRef": "ORDER-REF-1001"
}
```

### 47.1. What Can Be Inferred

- One HTTP request ran under request ID `REQ-A`.
- One write attempt timed out awaiting a DB response.
- The authoritative store returned an existing record matching the operation reference.
- The application concluded the business operation completed per executed logic.

### 47.2. What Cannot Be Inferred from Logs Alone

- Whether secondary replicas have replicated the change.
- Whether search indexes have updated.
- Whether confirmation emails were sent.
- Whether external payments were captured.
- Whether the record is immune to rollback under all lower-level failure modes.
- Whether clocks across all services are perfectly synchronized.

Verify those from the corresponding systems and consistency contracts.

## 48. End-to-End Observability Design Process

### Step 1 — Define Identity Scopes

Specify how request, trace, operation, resource, event, and provider request IDs differ.

### Step 2 — Identify Trust Boundaries

Map gateway, public API, internal services, queue consumers, and databases; set policies for validating, minting, and forwarding IDs.

### Step 3 — Standardize Log Schema

Align timestamp, severity, service, environment, route/operation, IDs, outcomes, error classes, query fingerprints, and durations.

### Step 4 — Instrument the Right Boundaries

Cover HTTP ingress, service operations, repositories, drivers, publishers, consumers, and authoritative outcome lookups.

### Step 5 — Emit Metrics in Accurate Units

Separate HTTP requests, business intents, DB attempts, retry attempts, event deliveries, and consumer applications.

### Step 6 — Enforce Cardinality Bounds

Expose tags strictly from bounded lists, watching tenant/shard churn and query fingerprint explosion.

### Step 7 — Protect Sensitive Data

Enforce redaction, HMAC/opaque references, IAM/RBAC, retention, and encryption for telemetry.

### Step 8 — Choose Sampling Deliberately

Tune trace sampling to traffic and error importance; never randomly sample mandatory audit logs.

### Step 9 — Decompose Latency

Separate pool wait, driver/client duration, server execution time, retry backoff, and user-perceived total.

### Step 10 — Integrate Engine Diagnostics

Add engine-specific metrics for MongoDB, DynamoDB, Cassandra, Redis, and Elasticsearch/OpenSearch.

### Step 11 — Design SLO-Backed Alerts

Alert on p99, error ratios, throttles, unknown outcomes, lag, and freshness—each linked to a runbook.

### Step 12 — Test Concurrency and Faults

Exercise MDC isolation, async trace propagation, post-commit timeouts, retries, failovers, event redeliveries, and cache stampedes.

### Step 13 — Control Cost and Lifecycle

Monitor telemetry volume, exporter throughput, retention, and access controls so observability never destabilizes production.

### Step 14 — Embed Into Incident Workflow

Practice pivoting from ID → trace → query fingerprint → server metrics → business verification.

## 49. Sample Event Log Standardization Table

| Field | Required When | Example | Notes |
| --- | --- | --- | --- |
| `timestamp` | Every log | UTC ISO timestamp | Does not prove global commit order |
| `severity` | Every log | WARN | Logging framework level |
| `service.name` | Every log | order-api | Bounded value |
| `service.version` | Deployed builds | build-2026-11 | Helpful across rollouts |
| `deployment.environment` | Every log | production | Contains no secrets |
| `requestId` | HTTP scope | REQ-A | Validated ID |
| `traceId` | Span scope | hex trace ID | Per tracing system |
| `spanId` | Span scope | hex span ID | Optional outside spans |
| `operationRef` | Business write | opaque ref | Never a raw metric label |
| `eventId` | Event processing | E1001 | Dedup reference |
| `db.system` | DB operation | mongodb | Bounded |
| `db.operation` | DB operation | insertOne | Bounded |
| `db.collection` | DB operation | orders | Bounded |
| `db.query.fingerprint` | Query diagnostics | orders.insertStableId | Keep bounded where possible |
| `attempt` | Retry path | 2 | Logged value |
| `durationMs` | Timed span/event | 842 | Consistent unit |
| `resultClass` | Operation result | TIMEOUT_UNKNOWN | Managed enum |
| `errorType` | Errors | NETWORK_TIMEOUT | Avoid raw exception messages with PII |
| `region` | Distributed setup | ap-southeast-1 | Subject to access policy |
| `sourceVersion` | CDC/projection | 17 | Per aggregate |
| `checkpointRef` | Stream processor | opaque offset | Per partition/scope |

This design is a starting template; align field names with OpenTelemetry semantic conventions, your logging backend, and organizational schemas.

## 50. Operational Readiness Checklist

Before releasing a Java service connected to NoSQL:

- **Are Request IDs generated and validated at ingress?**
- **Do responses return an ID usable for support lookup?**
- **Do Trace IDs propagate cleanly across HTTP and async hops?**
- **Are operation IDs / idempotency keys separated from request/trace IDs?**
- **Are observability IDs strictly kept from acting as auth tokens?**
- **Do log lines follow a unified schema with proper escaping?**
- **Is MDC reliably cleared after requests without leaking across threads?**
- **Has Executor/Reactor context propagation been tested under load?**
- **Do metrics track operation rates, latency histograms, errors, and saturation?**
- **Do metrics separate DB attempts from logical business operations?**
- **Are metric labels completely free of raw IDs and query literals?**
- **Do histogram buckets align with SLO thresholds?**
- **Are pool wait, retries, and backoff times broken out separately?**
- **Are backend-specific driver and server metrics collected per NoSQL product?**
- **Do post-write timeouts classify as UNKNOWN rather than confirmed FAILED?**
- **Is authoritative lookup wired for ambiguous outcomes?**
- **Do query fingerprints preserve filter, index, and shard-key shapes?**
- **Does logging redact credentials, tokens, PII, and sensitive payloads?**
- **Are trace sampling policies decoupled from mandatory audit logging?**
- **Do Outbox, CDC, and consumers emit event IDs and lag metrics?**
- **Are alerts tied to SLOs, runbooks, and escalation rules?**
- **Are clock skew and timestamp limitations respected during investigations?**
- **Have telemetry volume and exporter failure modes been load-tested?**
- **Do instrumentation upgrades have canary and rollback plans?**

## 51. Practice Exercises

### Exercise 1 — Request ID vs Operation ID

A user creates Order R100, hits an HTTP timeout, and retries. The gateway issues `REQ-A` and `REQ-B`.

**Question:** Which ID must remain constant if this is still one purchase intent?

**Hint:** The business `operationId` / idempotency key. Request IDs can differ.

### Exercise 2 — Span ID

A trace contains three spans: API, repository, and DB command.

**Question:** Do all three share the same `spanId`?

**Hint:** No. They normally share a trace ID while having distinct span IDs.

### Exercise 3 — Client-Supplied ID

A client sends a 20,000-character `X-Request-ID`.

**Question:** Should it be written verbatim to logs?

**Hint:** No. Validate length/charset or generate a server-side replacement ID.

### Exercise 4 — Forgetting to Clear MDC

Two HTTP requests run sequentially on the same thread: A sets `requestId`, B does not.

**Question:** What can happen to B’s logs?

**Hint:** They can inherit A’s request ID erroneously.

### Exercise 5 — Executor Context

A `CompletableFuture.supplyAsync` task logs without `requestId`.

**Question:** Where should you investigate?

**Hint:** Async context propagation and MDC across the executor thread boundary.

### Exercise 6 — Reactor

A WebFlux service uses `ThreadLocal` MDC while switching schedulers repeatedly.

**Question:** Which context mechanism should be used?

**Hint:** Reactor Context with a supported context-propagation bridge.

### Exercise 7 — Metric Cardinality

A metric uses `orderId` across one million orders.

**Question:** What is the hazard?

**Hint:** Time-series explosion and soaring costs; move granular IDs to logs and traces.

### Exercise 8 — Hashing PII

A developer hashes emails with SHA-256 and logs the digest.

**Question:** Is that guaranteed safely anonymized?

**Hint:** No; emails can be brute-forced; consider keyed HMAC or governed pseudonymization.

### Exercise 9 — Timer Scope

A Micrometer Timer wraps a driver call: server execution is 10 ms while client timing is 700 ms.

**Question:** Can you conclude the database query took 700 ms on the server?

**Hint:** No. Pool wait, retries, network RTT, or serialization may account for the gap.

### Exercise 10 — Quantiles

Two shards report p99 values of 10 ms and 100 ms.

**Question:** Is the global p99 equal to 55 ms?

**Hint:** No. Compute quantiles from properly merged distributions/histograms.

### Exercise 11 — Counter Resets

A cumulative DB operations counter resets on process restarts.

**Question:** How should throughput be queried?

**Hint:** Use reset-aware `rate`/`increase` functions, never raw cumulative counters.

### Exercise 12 — Fingerprints

Two queries carry different tenant IDs yet identical filter structure.

**Question:** Should they produce two separate fingerprints?

**Hint:** Normally group under one query shape; exclude raw IDs from fingerprints.

### Exercise 13 — Shard Key

A deploy accidentally drops the `tenantId` predicate, turning single-shard reads into cluster-wide scatter–gather.

**Question:** Which telemetry reveals it?

**Hint:** Query fingerprints, shards contacted, keys/bytes examined, and CPU/latency spikes.

### Exercise 14 — Mongo Driver Events

A command listener supplies a driver request ID.

**Question:** Should it replace the HTTP request ID?

**Hint:** No, they have distinct scopes.

### Exercise 15 — DynamoDB Request ID

AWS returns a service request ID for a `PutItem` attempt.

**Question:** Does that prevent duplicate business writes?

**Hint:** No. Enforce operation IDs and idempotent conditional writes.

### Exercise 16 — Cassandra Conflicts

One LWT clearly returns `applied=false`, while another call times out.

**Question:** Should both share the exact same error class?

**Hint:** No. `applied=false` is a known conditional outcome; timeout may be unknown.

### Exercise 17 — Redis Cache

Service-wide cache hit ratio is 95%, while endpoint P100 sits at 10%.

**Question:** Is the overall average hiding a problem?

**Hint:** Yes. Break metrics down by bounded routes/classes and correlate with origin reads.

### Exercise 18 — Search Bulk

A bulk HTTP request succeeds while 3 out of 1,000 items fail.

**Question:** How should success be counted?

**Hint:** Track both request-level and per-item outcomes rather than marking HTTP 200 as 100% success.

### Exercise 19 — Broker Redelivery

Event E1001 is delivered three times.

**Question:** What must the consumer store to avoid applying the effect three times?

**Hint:** The event ID inside an atomic inbox or idempotent effect boundary.

### Exercise 20 — Outbox Pending

The outbox publisher crashes completely, yet the histogram of published-event latency still looks normal.

**Question:** What alert would catch this?

**Hint:** Pending count, oldest pending event age, and checkpoint age.

### Exercise 21 — Unknown Commit

A DB write commits, the ACK drops, and the API sees a timeout.

**Question:** What should the log record?

**Hint:** `TIMEOUT_UNKNOWN` paired with outcome lookup; never assert `FAILED`.

### Exercise 22 — Retry Amplification

One business intent triggers 8 driver attempts.

**Question:** Which denominators should dashboards display?

**Hint:** Business intents, DB attempts, retries per intent, and terminal business outcomes.

### Exercise 23 — Pool Wait

API p99 = 900 ms, pool wait p99 = 800 ms, server query = 12 ms.

**Question:** Where should investigation start?

**Hint:** Connection pool saturation, concurrency, leaks, and retries—do not jump straight to resharding.

### Exercise 24 — Clock Skew

Host A logs 10:00:09 while Host B logs 10:00:03.

**Question:** Does that prove A happened after B?

**Hint:** Not without bounded clock error; rely on trace causality and source sequences.

### Exercise 25 — Trace Sampling

At 1% sampling, zero failing payment traces appear.

**Question:** Can you conclude there are zero payment errors?

**Hint:** No. Check full-coverage metrics, audit logs, and sampling policy.

### Exercise 26 — Audit Trails

A payment system keeps sampled traces for 7 days.

**Question:** Can those serve as the financial audit ledger?

**Hint:** No. Maintain an authoritative audit ledger with appropriate retention and security controls.

### Exercise 27 — Log Injection

A client submits a request ID containing newlines and a fake `ERROR` line.

**Question:** What is the fix?

**Hint:** Validate/reject or replace the ID, plus use structured encoders that escape properly.

### Exercise 28 — Context Leak Tests

Two concurrent requests share a pool, and one throws an exception.

**Question:** What must the test verify?

**Hint:** Correct MDC/trace isolation per request and full cleanup on exceptions and cancellation.

### Exercise 29 — Metric Label `tenant_id`

A multi-tenant platform has hundreds of thousands of tenant IDs.

**Question:** Should you emit a p99 histogram per tenant ID?

**Hint:** Not by default due to cardinality explosion. Use tenant tiers, bounded analysis, and sampled details.

### Exercise 30 — End-to-End Design Exercise

Design observability for a Java Order API using MongoDB, Redis, Outbox/Kafka, and OpenSearch.

**Requirements:** Specify ID scopes, log schemas, Micrometer metrics, OpenTelemetry spans, redaction rules, error classes, latency breakdown, dashboards, alerts, and a test plan.

**Hint:** Separate request/trace/operation/event IDs; include client-reuse/pool metrics; canonicalize query fingerprints; log unknown retry outcomes; deduplicate by event ID; track projection lag; bound label cardinality; and keep targeted traces plus access-controlled audits.

## 52. References and Further Reading

These references help during production implementation; always match docs to your deployed stack version:

- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- OpenTelemetry context propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- W3C Trace Context: https://www.w3.org/TR/trace-context/
- Micrometer concepts/documentation: https://docs.micrometer.io/micrometer/reference/
- Prometheus histograms: https://prometheus.io/docs/practices/histograms/
- SLF4J MDC documentation: https://www.slf4j.org/manual.html
- MongoDB Java driver monitoring: https://www.mongodb.com/docs/drivers/java/sync/current/logging-monitoring/monitoring/
- AWS SDK for Java v2 developer guide: https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/home.html
- Apache Cassandra documentation: https://cassandra.apache.org/doc/latest/
- Redis observability and command docs: https://redis.io/docs/latest/
- Elasticsearch API documentation: https://www.elastic.co/docs/
- OpenSearch documentation: https://docs.opensearch.org/

Links are for reference only; exact feature/event names, SDK behaviors, and semantic conventions evolve across releases. Code snippets are illustrative and never replace integration testing against your real deployment.

## 53. Conclusion

**Identifiers, metrics, logs, and traces only deliver value when each keeps accurate semantics and links together with verifiable evidence.** `requestId` locates an HTTP attempt; `traceId` stitches execution paths; `operationId` anchors a business intent; `eventId` enables event deduplication; driver request IDs aid low-level command diagnostics. Mixing them creates blind spots where systems see many attempts without knowing how many operations actually completed.

In Java, build **structured logging with disciplined MDC cleanup**, reliable context propagation across executor and reactive boundaries, bounded-cardinality Micrometer counters/timers/histograms, and OpenTelemetry spans with explicit parent/link relationships. Pair them with database-side metrics, query fingerprints, pool acquisition timings, retry reasons, and authoritative outcome lookups to tell genuinely slow databases apart from pool saturation, hot keys, cache stampedes, failovers, or lost post-commit ACKs.

Strong production operations require more than pretty dashboards: you must be able to **find any request, explain every hop and retry, protect sensitive data, detect SLO breaches accurately, and verify final business outcomes** without letting telemetry itself become the next bottleneck.
