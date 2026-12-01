# Request Identifiers, Structured Logging, and Cross-Component Tracing

## 1. When a Request Traverses Five Components, Where Is the Bug?

Suppose a user clicks **Place Order** in a Java application. The system executes:

1. API Gateway authenticates and routes the request.
2. Order Service validates data and writes the order to NoSQL.
3. Inventory Service reserves stock with a conditional update.
4. Event publisher emits `OrderCreated` to a broker.
5. Search/Read Model Consumer updates the orders screen; Notification Service sends a notification.

Sometimes the API returns `500` after 2 seconds, yet the user still sees the order appear minutes later. On-call engineers open each service's logs and see only scattered lines:

```text
INFO  POST /orders
INFO  insert succeeded
WARN  timeout waiting for response
INFO  publishing message
ERROR duplicate key
```

There is no reliable way to tell whether these lines belong to **the same request**, different users, or which **retry attempt** produced them.

Adding an arbitrary UUID to each service's logs without propagating it across HTTP, gRPC, message brokers, and background workers still leaves disconnected fragments. Having a trace without attaching appropriate business context to logs tells an engineer which call was slow, but not necessarily which order has an unknown outcome. Logging every request/response body for easy search can expose tokens, addresses, and personal data.

**Request identifiers, structured logs, and distributed tracing** answer three distinct questions:

- **What is this request?** Identifiers and relationships among requests, commands, events, and attempts.
- **What did each component observe?** Log records with controlled context, structure, and sensitivity.
- **Which components did the work traverse, in what order, and how long did it take?** Traces composed of spans with parent–child or causal link relationships.

This lesson belongs to **Database No SQL — Observability and Diagnosis**, progressing from concepts to Java implementation and real-world fault diagnosis across MongoDB, DynamoDB, Cassandra, Redis, and asynchronous CDC/event pipelines.

> **Guiding principle:** Identifiers must carry semantics, context must propagate across boundaries, and observability data must be structured and safe. Putting a UUID in a log line does not by itself give a system distributed tracing.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish request ID, correlation ID, trace ID, span ID, event ID, aggregate ID, and operation/idempotency ID.
2. Explain `traceparent` and `tracestate` in W3C Trace Context, along with trust limits for inbound headers.
3. Design JSON structured logs for filtering, aggregation, querying, and trace linking.
4. Use SLF4J MDC in Java and clean up context safely.
5. Create application spans with OpenTelemetry Java, recording attributes, events, and errors at the right granularity.
6. Propagate context across HTTP/gRPC, asynchronous executors, Reactor, and Kafka/event consumers.
7. Choose between parent–child spans, span links, or business correlation for asynchronous work.
8. Instrument NoSQL access without logging raw queries and sensitive data.
9. Control sampling, log volume, attribute cardinality, retention, and cost.
10. Combine logs, metrics, and traces to resolve p99 latency, timeouts, unknown commits, and consumer lag.
11. Distinguish query errors, connection errors, server throttling, and business-condition rejections.
12. Build operable acceptance tests, dashboards, alerting, and runbooks.
13. Understand the difference between *observability* and proving transaction correctness.

## 2. One Diagram for Three Signal Types

```mermaid
flowchart LR
    C["Mobile / Web"] --> G["Gateway"]
    G --> O["Order Service (Java)"]
    O --> DB["NoSQL source"]
    O --> I["Inventory Service"]
    I --> INV["NoSQL inventory"]
    O --> B["Event broker"]
    B --> P["Read-model projector"]
    P --> R["NoSQL read table"]
    B --> N["Notification worker"]

    G -. "Logs" .-> L["Log storage"]
    O -. "Logs" .-> L
    I -. "Logs" .-> L
    P -. "Logs" .-> L

    G -. "Spans" .-> T["Trace collector / backend"]
    O -. "Spans" .-> T
    I -. "Spans" .-> T
    P -. "Spans" .-> T

    O -. "Metrics" .-> M["Metrics backend"]
    I -. "Metrics" .-> M
    P -. "Metrics" .-> M
```

**Logs**, **metrics**, and **traces** complement rather than replace one another:

| Signal | Primary question | Example |
|---|---|---|
| **Log** | Which event/state did the component detect? | `ORDER_COMMIT_OUTCOME_UNKNOWN`, retry attempt, error code |
| **Metric** | What are the frequency, ratio, distribution, and trend? | HTTP error rate, DB p99, retry rate, consumer lag |
| **Trace** | Which steps did the work follow and where was time spent? | Gateway 20 ms → Order 600 ms → DB 480 ms |
| **Audit record** | What security/business action occurred and who is accountable? | Who changed permissions, who edited price, when, what outcome |

Audit logs may require stricter tamper-resistance, retention, and access control than operational logs. Never treat debug lines that may be sampled or dropped as a reliable audit ledger.

## 3. Dictionary of Identifiers

Consider a user submitting an order creation request and then retrying:

```text
Business operation ID  = create-order-8f2c
HTTP request ID A      = req-101
HTTP request ID B      = req-102       (client retry)
Trace ID A             = 51ab...      (request A)
Trace ID B             = 72cd...      (request B)
Order/aggregate ID     = O42
Event ID               = evt-O42-v1
Consumer attempt ID    = consume-7c1
```

These IDs **do not share the same job**.

| ID | Scope, meaning | Kept across retries? | Used for what? |
|---|---|---|---|
| **Request ID** | One request received/handled at a specific boundary | Usually one ID per HTTP attempt | Searching access/application logs |
| **Correlation ID** | A chain of related work across a workflow | May persist across requests/events | Investigating a business journey |
| **Trace ID** | One distributed trace per tracing context | Per trace; a retry may start a new trace | Stitching spans in the trace backend |
| **Span ID** | One unit of work inside a trace | Different per span | Parent–child timing |
| **Operation/Idempotency ID** | One logical business command requiring deduplication | **Must stay stable across attempts of the same command** | Preventing duplicate side effects |
| **Event ID** | One logical published event | Kept across redelivery/replay | Inbox/dedup and traceability |
| **Aggregate ID** | Identity of a business entity | Kept for the entity | Queries/ownership/versioning |
| **Aggregate version** | Order of changes within an aggregate | Incremented per committed transition | Preventing stale updates |
| **Transaction ID** | Database/app transaction scope | Engine-dependent | Analyzing transaction lifecycle |
| **Consumer attempt ID** | One specific message-processing attempt | Usually changes on redelivery | Retry/failure diagnosis |

### 3.1. Do Not Use Trace ID as an Idempotency Key

A user sends `POST /orders`, times out, and retries. Two HTTP attempts can create **two distinct traces**. If you deduplicate by trace ID, the application can create two orders.

An idempotency ID must represent **the same business action**, not the same diagnostic journey.

### 3.2. Do Not Use Request ID as a Primary Key

A request ID can be generated by a proxy, replaced by a gateway, or differ on every retry. Order ID is the resource's identity; request ID cannot substitute for it.

### 3.3. Correlation ID Is a Business Concept, Not a Wire Standard

An "order created → paid → shipped" workflow can span days across hundreds of traces. A `correlationId` or `workflowId` links events, jobs, and compensations.

Do not mandate that **all work over multiple days share a single trace**. Overly long traces, sampling/retention limits, and boundaries make that impractical. A stable business correlation ID fits better.

### 3.4. Any Client-Supplied Identifier Is Untrusted Input

A client might send `X-Request-ID: "admin-user@example.com"` or a multi-megabyte string. Never put it straight into MDC/logs without validation, length limits, normalization, and a security policy.

## 4. W3C Trace Context: `trace-id`, `parent-id`, and Flags

W3C Trace Context defines standard HTTP headers so different vendors can exchange tracing context:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Format of `traceparent` for version `00`:

```text
version-trace-id-parent-id-trace-flags
  00       32 hex    16 hex      2 hex
```

- **Version:** `00` in this example.
- **Trace ID:** 16 bytes (32 hex chars); all zeros is invalid.
- **Parent ID:** 8 bytes (16 hex chars); all zeros is invalid.
- **Trace flags:** bit flags, typically containing the sampled bit.

A valid `traceparent` value is only **context to link a trace**; it does not prove user identity.

### 4.1. Incoming `parent-id` Is Not the Current Span

When Service B receives a header from Service A, `parent-id` points to the upstream span. Service B creates a **new span ID**, keeps the trace ID if it accepts parent context, and propagates a new `traceparent` carrying its own span ID to Service C.

### 4.2. The Sampled Flag Does Not Guarantee the Trace Will Be Stored

`-01` may indicate the sampled flag is set, yet downstream systems can still apply other policies: tail sampling, exporter failures, retention, or rate limits. Never promise that "every trace with flag 01 can always be found".

### 4.3. `tracestate`

`tracestate` carries vendor/system-specific tracing metadata. Never use it to carry account passwords, authorization tokens, or PII. Syntax and size limits must follow the W3C spec.

### 4.4. W3C Baggage Is a Separate Header

`baggage` passes key-value properties across services. It is **not a dumping ground for arbitrary business data**, as it risks leaking PII across trust boundaries, inflating request headers, and exploding attribute cardinality.

### 4.5. Inbound Trace Input Is Not Authoritative

External upstreams can forge arbitrary Trace IDs or inject trace context to pollute logs/traces. Your system must define:

- At which trust boundary is `traceparent` accepted?
- Does the gateway reset or sanitize it?
- Are malformed or oversized headers rejected?
- Is a fresh context created when inbound headers are invalid?
- Never use a trace ID to grant permissions, enforce quotas, or authorize financial actions.

Use standard instrumentation/libraries to parse and propagate rather than writing custom regex parsers for every version.

## 5. A Trace Consists of Spans, Not Just an ID

A span represents an operation with start/end timestamps, attributes, and status:

```text
Trace ID: 4bf92f...e4736

Span A: HTTP POST /orders           730 ms
  Span B: OrderService.create        690 ms
    Span C: MongoDB insert            85 ms
    Span D: Inventory reserve         520 ms
      Span E: DynamoDB UpdateItem    460 ms
    Span F: Event publish             40 ms
```

### 5.1. Span Attributes and Events

**Attributes** describe the span:

```text
service.name = order-service
http.request.method = POST
http.route = /orders
db.system.name = mongodb
db.operation.name = insert
app.operation.kind = create_order
app.retry.attempt = 1
```

**Span events** mark notable points inside the operation:

```text
reservation.retry_scheduled
db.commit_outcome_unknown
business_operation.reconciled
```

**OpenTelemetry semantic convention** attribute names can change across versions and stability stages; match your instrumentation version and avoid inconsistent names across services.

### 5.2. Span Status

A span may end with `ERROR` when execution fails. However, a **business rejection** like "out of stock" or "invalid coupon" is usually an expected domain outcome rather than an infrastructure error by default. Define clear classification and monitoring rules.

### 5.3. Parent–Child and Concurrency

A server span may contain client spans calling MongoDB and Inventory. When executed in parallel, the sum of child durations can exceed the parent span's duration; do not naively sum child durations to estimate request latency.

### 5.4. A Trace Does Not Prove Commit Outcome

A `MongoDB insert` span ending in ERROR from a client timeout **does not prove the DB failed to commit**. The span records only what the client/driver observed. To know whether a business operation committed, consult an authoritative lookup/ledger and transaction semantics.

## 6. One Request Chain Can Span Multiple Traces

There are two distinct patterns:

**Synchronous HTTP/gRPC:**

```text
Client -> Gateway -> Order -> Inventory -> NoSQL
               same trace with proper propagation
```

**Long-lived asynchronous:**

```text
HTTP request:     Trace A
OrderCreated:     Event ID E1
Projector:        Trace B (link to producer context A)
Scheduled retry:  Trace C (same workflow correlationId/orderId)
```

A message consumer can start a span as a **child** of the producer span, or start a new trace with a **span link** to the producer context. The choice depends on messaging instrumentation, latency, fan-out, batching, and tracing policy.

Do not assume every event handler should be a direct child of an HTTP request spanning hours.

### 6.1. When Is Parent–Child Appropriate?

When there is a relatively direct causal relationship with a single parent context: service A calling service B, or a single message processed under a clear instrumentation policy.

### 6.2. When to Use Span Links?

- A batch consumer processing many events from multiple producers.
- A job triggered by multiple causes.
- A retry or catch-up run that is a separate execution tied to an original event.
- Decoupling trace lifetimes and sampling while preserving causal references.

### 6.3. Business Correlation Outlives Traces

A `workflowId` or `orderId` lets you locate all related trace IDs over days. This is **business-layer linking**, not a replacement for tracing-protocol parent/link relationships.

## 7. Designing Structured Logs: Every Event Is an Object

A "structured" log means named, typed fields rather than just a prose sentence:

```json
{
  "timestamp": "2026-11-14T10:04:05.123Z",
  "severity": "WARN",
  "service.name": "order-service",
  "service.version": "2.8.1",
  "deployment.environment": "production",
  "event.name": "DB_WRITE_OUTCOME_UNKNOWN",
  "message": "Order write timed out after command was sent",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-101",
  "correlation_id": "wf-701",
  "operation_id": "create-order-8f2c",
  "tenant_key": "tenant-opaque-17",
  "db.system.name": "mongodb",
  "db.operation.name": "insert",
  "db.collection.name": "orders",
  "duration_ms": 880,
  "retry_attempt": 1,
  "error.type": "MongoSocketReadTimeoutException",
  "outcome": "UNKNOWN"
}
```

This is an **illustrative schema**. The OpenTelemetry log data model and backend-specific field conventions may differ; pick one canonical contract and document mappings.

### 7.1. Why Structured Beats Plain Text

A sentence like:

```text
Order create failed in MongoDB after 880ms for tenant 17
```

must be regex-parsed and breaks easily whenever wording changes. With JSON fields:

```text
event.name = DB_WRITE_OUTCOME_UNKNOWN
AND db.system.name = mongodb
AND duration_ms > 500
```

it is far easier to filter, group by service/error, and build dashboards.

### 7.2. Not "Key-Values Inside One Message String"

A log like:

```json
{
  "message": "request_id=req-101 tenant=t17 db=mongodb retry=1"
}
```

still requires parsing `message` to extract fields. Emit distinct JSON properties using your logging framework's encoder or structured logging API.

### 7.3. Consistent Field Naming

Establish a shared convention:

- `service.name` or `service_name`: pick one contract/mapping.
- `trace_id` and `span_id`: consistent lowercase hex matching backend format.
- `request_id` and `correlation_id`: identical semantics across services.
- `event.name`: stable and backed by a dictionary.
- `error.type`: bounded classification.
- `outcome`: `SUCCESS`, `FAILURE`, `UNKNOWN` per business/technical contract.
- `duration_ms` or seconds: explicitly indicate units.

If one service logs `reqId`, another `requestId`, and another `rid`, operators have to maintain multiple query variants.

### 7.4. Version Log Schemas When Needed

Logs are downstream analytical data too. Changing `durationMs` from a string to a number can break dashboards and alerts. A `log_schema_version` or compatibility policy helps protect critical event logs.

## 8. Which Log Level to Use?

| Level | Purpose | Example |
|---|---|---|
| **TRACE** | Very fine detail, usually enabled temporarily under control | Internal parser step |
| **DEBUG** | Logic/flow investigation, disabled at scale if noisy | Retry branch, backend choice |
| **INFO** | Notable operational milestones | Application started, migration finished |
| **WARN** | Abnormal, potentially recoverable condition | Timeout with unknown outcome, retry scheduled |
| **ERROR** | Failed operation requiring attention | Quorum unavailable, unexpected DB failure |
| **Audit** | Security/business facts managed separately | Permission changed, order cancelled |

### 8.1. Do Not Log the Same Exception at Every Layer

An exception bubbles through the DB adapter, service, controller, and gateway. If every layer logs `ERROR` with a full stack trace, one fault produces 4–5 noisy entries and drives up cost.

A practical pattern:

- Lower layers **annotate/map errors** and propagate the cause.
- One responsible boundary logs the error with trace context and response outcome.
- Specific boundaries (retries/circuit breakers) can log distinct milestones at an appropriate level.

### 8.2. Do Not Turn Business Rejections Into Sea-of-Red Errors

A `ConditionalCheckFailed` because stock ran out may be a routine `OUT_OF_STOCK` business result, not a database outage. Logging `ERROR` for every out-of-stock response renders error rates meaningless.

### 8.3. Log Few, High-Value Milestones

Suggested milestones for a write workflow:

```text
request.received
business.validation_rejected
db.write.unknown_outcome
retry.scheduled
business.operation.reconciled
request.completed
```

There is no need to log every line of code or every document field.

### 8.4. Log Stack Traces Conditionally

Full stack traces help for unknown bugs, but they are bulky and can contain sensitive messages. Capture class/cause code, span context, and stack traces according to level/sampling/redaction policies; never log raw DB credentials or connection URIs.

## 9. HTTP Request Identifiers: Who Creates and Who Can Modify?

An HTTP request may pass through an ingress proxy, load balancer, API Gateway, and application.

### 9.1. Generate IDs at Trusted Boundaries

The gateway is usually the right place to generate or normalize a request ID. If accepting a client-supplied ID:

- Enforce a length limit.
- Validate syntax/character allowlist.
- Accept only within a defined namespace/trust policy.
- Generate a fresh ID if invalid.
- Never log a malicious raw header before validation.
- Never treat a request ID as authentication proof.
- Do not necessarily expose internal trace IDs to every client.

### 9.2. One ID at the Gateway and One in the App?

You can keep:

```text
edge_request_id = ID issued by ingress
request_id = internal application ID
```

If a single ID is already normalized and trusted, it can be forwarded across hops. What matters is **consistent naming and semantics**, not the number of IDs.

### 9.3. Return the Request ID in the Response

Example:

```http
HTTP/1.1 503 Service Unavailable
X-Request-ID: req-101
Content-Type: application/json

{
  "error": "TEMPORARILY_UNAVAILABLE",
  "requestId": "req-101"
}
```

Users give the ID to support; engineers filter logs. This is not an idempotency key and should never reveal internals like database node IPs.

### 9.4. Client Retries

Two attempts may produce distinct `request_id` values while preserving the same `operation_id`:

```text
request-101 -> operation create-O42
request-102 -> operation create-O42
```

Logs can then correlate both individual attempts and the logical business operation.

## 10. Java SLF4J MDC: Attaching Context to Logs

**Mapped Diagnostic Context (MDC)** typically uses thread-local storage to attach key-value context to log events emitted on a thread.

Example:

```java
import org.slf4j.MDC;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrderHandler {
    private static final Logger log =
        LoggerFactory.getLogger(OrderHandler.class);

    public void handle(String requestId, String orderId) {
        try {
            MDC.put("request_id", requestId);
            MDC.put("operation_kind", "CREATE_ORDER");

            log.info("Order command received");
            // Call service/repository...
            log.info("Order command completed");
        } finally {
            MDC.remove("request_id");
            MDC.remove("operation_kind");
        }
    }
}
```

### 10.1. MDC Does Not Produce JSON by Itself

`MDC.put` only inserts properties into the logging context. To output them as JSON fields, your logging backend (Logback/Log4j2 encoder/structured logging config) must be configured accordingly.

### 10.2. MDC Does Not Propagate Across Threads Automatically

MDC is generally bound to the logging thread. When code submits work to an `ExecutorService`, worker threads **do not automatically inherit the right context**, or worse, still retain stale context from a prior task if cleanup failed.

### 10.3. MDC Is Not Trace Context

MDC does not create spans, parent–child links, sampling, or `traceparent`. OpenTelemetry has its own context propagation; trace/span IDs can be bridged into MDC when supported by your framework/instrumentation.

### 10.4. Clean Up Context in `finally`

Server threads are reused. Forgetting to clear MDC can cause user B's logs to carry user A's request ID or tenant context. Always use `try/finally` and test exception paths.

### 10.5. Avoid Arbitrary `MDC.clear()` Inside Libraries

A library called during a request might wipe keys managed by instrumentation or the outer framework. Remove or restore only the keys you own. If a request boundary owns the entire MDC snapshot, save and restore the map per contract.

## 11. Java Servlet Filter: Validated Request ID with Cleanup

The pattern below uses the Spring Web Servlet stack with `OncePerRequestFilter` (Spring Framework 6 / Jakarta Servlet style), illustrating an **HTTP correlation ID boundary**, not an OpenTelemetry tracer.

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

public final class RequestIdFilter
        extends OncePerRequestFilter {

    private static final String HEADER = "X-Request-ID";
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9_-]{8,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String incoming = request.getHeader(HEADER);
        String requestId = isAllowed(incoming)
            ? incoming
            : UUID.randomUUID().toString();

        // Preserve previous MDC value so nested filters do not
        // accidentally clobber the caller's context.
        String previous = MDC.get("request_id");

        try {
            MDC.put("request_id", requestId);
            response.setHeader(HEADER, requestId);
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove("request_id");
            } else {
                MDC.put("request_id", previous);
            }
        }
    }

    private static boolean isAllowed(String value) {
        return value != null &&
            value.length() <= 64 &&
            SAFE_ID.matcher(value).matches();
    }
}
```

### 11.1. Intentional Limitations

- Client-supplied headers must follow a trust policy; pattern/length checks **do not prove** an ID is trusted or unique.
- If the gateway is designated to mint IDs, the app may trust headers only from the authenticated gateway, or generate a separate ID for external traffic.
- `UUID.randomUUID()` suffices for illustrating request correlation; never use a request UUID for idempotency.
- This code applies to standard synchronous handling. **Async Servlet dispatch, Reactor/WebFlux, virtual threads, and executor tasks require separate propagation.**
- `OncePerRequestFilter` behaves according to dispatch type/config; do not assume every async continuation keeps the right MDC automatically.
- `MDC` is for logs only and does not create traces; tracing instrumentation must be configured independently.
- Never log invalid raw inbound headers.
- Before production use, verify framework/version behavior, proxy trust, and HTTP response schema.

## 12. OpenTelemetry: Context and Spans in Java

OpenTelemetry (OTel) provides APIs/SDKs and instrumentation to emit and collect telemetry. In Java there are usually two approaches:

1. **Auto-instrumentation/Java agent:** automatically creates spans for HTTP servers/clients, supported JDBC/driver libraries, messaging, etc.
2. **Manual instrumentation:** adds **application spans/events** where domain logic needs explanation.

You do not need to hand-write spans for every HTTP/DB call if the agent already emits them; duplicate spans add noise and overhead.

### 12.1. Java 17: Business Span Without Logging PII

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class ReserveInventoryUseCase {
    private final Tracer tracer =
        GlobalOpenTelemetry.getTracer(
            "example.inventory.usecase", "1.0.0");

    private final InventoryRepository repository;

    public ReserveInventoryUseCase(
            InventoryRepository repository) {
        this.repository = repository;
    }

    public ReservationResult reserve(
            String sku, String operationId, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute(
                "app.operation.kind", "reserve_inventory"
            );
            span.setAttribute(
                "app.request.quantity_bucket",
                quantity == 1 ? "1" : "2_plus"
            );

            ReservationResult result =
                repository.reserve(sku, operationId, quantity);

            span.setAttribute(
                "app.outcome", result.status().name()
            );
            return result;
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(
                StatusCode.ERROR, "Reservation processing failed"
            );
            throw ex;
        } finally {
            span.end();
        }
    }
}
```

`InventoryRepository` and `ReservationResult` are hypothetical application domain interfaces/types; the example focuses on span creation. In deployment, configure the OpenTelemetry SDK/exporter/collector/agent appropriately; an unconfigured `GlobalOpenTelemetry` behaves as a no-op depending on runtime configuration.

### 12.2. Every Span Must End

Always call `span.end()` in `try/finally`. Forgetting to end spans creates incomplete spans or memory overhead; ending twice due to broken lifecycle makes traces hard to read.

### 12.3. `Scope` Matters

`makeCurrent()` binds the span into the current context for downstream instrumentation. Calling `startSpan()` and invoking the repository outside the scope can leave DB client spans without the right parent.

### 12.4. Do Not Put Raw `orderId`/`operationId` on Span Attributes by Default

Every unique business ID has huge cardinality, inflating trace indexing costs and risking data exposure. When you need lookup by operation ID, prefer **access-controlled logs**, hashed/pseudonymized identifiers, or log-to-trace links per security policy.

### 12.5. Attributes Must Be Useful and Controlled

Prefer:

```text
app.operation.kind = reserve_inventory
app.outcome = OUT_OF_STOCK
db.operation.name = update
db.system.name = dynamodb
retry.attempt = 2
server.region = ap-southeast-1
```

Avoid:

```text
user.email = actual-address
authorization.token = Bearer ...
db.statement = full_query_with_customer_data
http.request.body = full_payment_payload
```

## 13. Instrumenting NoSQL: Which Span Measures What?

An application may produce all of these:

```text
OrderService.create               application span
  MongoDB findById                database client span
  MongoDB updateOne               database client span
  Kafka publish                   messaging producer span
```

### 13.1. Application Span vs. DB Span

**Application span** answers: which use case is running? What retry policy applied? What was the business result?

**DB client span** answers: how long did one command from app to DB take? What command type, DB engine, policy-allowed server address, and error type occurred?

They complement each other. A successful DB span does not prove the overall business transaction committed when other writes remain.

### 13.2. Semantic Conventions

OpenTelemetry defines attributes under `db.*`, `server.*`, `network.*`, `messaging.*`, and `http.*`; exact names evolve across versions and convention stability levels. When upgrading libraries/agents, verify dashboard queries and sampling rules against the matching version rather than copying hard-coded attributes from another major version.

### 13.3. Do Not Misinterpret the Boundary

A Cassandra request taking 350 ms may include:

- Connection/pool wait.
- Driver retries.
- Server execution.
- Network RTT.
- Response decoding.

A driver span may capture part or all of these depending on instrumentation. Never conclude "the server spent 350 ms executing the query" if the span measures **end-to-end client latency**. Separating them requires driver metrics, DB server metrics/tracing, connection pool stats, and appropriate query profiling.

### 13.4. Command Span Status and Business Conflicts

A MongoDB duplicate key or DynamoDB conditional check failure may be a driver-level command error, yet for the business operation it may be an expected `ALREADY_EXISTS` or `OUT_OF_STOCK` outcome. Define error classification to cut false positives while keeping diagnostic detail.

### 13.5. Do Not Log Raw Query Statements by Default

Document filters and command parameters can hold emails, phone numbers, tokens, and PII. If instrumentation emits `db.query.text`, `db.statement`, or raw SQL/CQL/JSON queries, redact or disable capture per policy. Prefer command name, **categorized** collection/table, query shape/fingerprint, and error code over raw values.
## 14. Propagating Context Over HTTP with Standard Libraries

A trace only spans services if the outgoing request carries context from the current span and the receiving service **extracts** it properly.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Order Service
    participant B as Inventory Service
    participant DB as NoSQL

    C->>A: POST /orders
    Note over A: Span A, trace T, request ID R
    A->>B: POST /reserve + traceparent from client span
    Note over B: Extract trace context, create Span B
    B->>DB: Conditional update
    DB-->>B: ACK / error
    B-->>A: Result
    A-->>C: Response + request ID R
```

### 14.1. Auto-Instrumentation Is Usually the Starting Point

Many HTTP libraries are supported by the OpenTelemetry Java agent or Spring/Micrometer Tracing integrations. When present, inspect actual headers and span relationships before adding manual propagation. Two uncoordinated instrumentation layers can emit duplicate spans or pass the wrong parent.

### 14.2. Java OpenTelemetry API: Injecting Context Into an HTTP Request

Example with JDK `HttpClient` and `HttpRequest.Builder`:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.net.URI;
import java.net.http.HttpRequest;

public final class TracedHttp {
    private static final TextMapSetter<HttpRequest.Builder> SETTER =
        (builder, key, value) -> {
            if (builder != null) {
                builder.setHeader(key, value);
            }
        };

    public static HttpRequest outgoing() {
        HttpRequest.Builder builder = HttpRequest.newBuilder()
            .uri(URI.create("https://internal.example.test/reserve"))
            .POST(HttpRequest.BodyPublishers.noBody());

        GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .inject(Context.current(), builder, SETTER);

        return builder.build();
    }
}
```

This example demonstrates propagation only; it sends no network request and omits HTTP client authentication, timeouts, and authorization. If HTTP client instrumentation already injects automatically, **do not inject manually a second time**.

### 14.3. Extracting on the Server

In an instrumented server stack, extraction typically happens on request ingress. When implementing manually, supply a `TextMapGetter` reading HTTP headers, call `extract`, start a span with that parent context, and handle untrusted upstreams per policy.

Never create a child span simply by copying a trace ID into a string; span relationships must be established through the tracing API/context.

### 14.4. Header Forwarding and CORS/Proxies

Proxies can drop or rewrite `traceparent`/`tracestate`. A gateway enforcing a trust boundary may intentionally start a new root trace and optionally record a link per policy. Verify headers end-to-end across your HTTP/gRPC path rather than assuming they survive every hop.

### 14.5. Do Not Forward the Entire MDC as HTTP Headers

MDC can contain internal-only values. Propagate only approved headers, such as W3C Trace Context and a contracted request/correlation ID. Never dump the entire MDC map into `X-Debug-Context` or baggage.

## 15. Propagating Context Through `ExecutorService` and `CompletableFuture`

Java thread pools are a common reason logs lose their trace ID.

```text
HTTP thread (request_id=req-101, trace=T)
  -> executor.submit(task)
     -> worker thread (empty MDC or another request's MDC)
```

### 15.1. Why `ThreadLocal` Is Not Enough

MDC normally relies on thread-local storage. A worker thread serves many requests and has no automatic knowledge of the submitting thread's context. OpenTelemetry `Context.current()` likewise requires explicit propagation or instrumentation.

### 15.2. Example Wrapping Both OpenTelemetry Context and MDC

```java
import io.opentelemetry.context.Context;
import org.slf4j.MDC;

import java.util.Map;
import java.util.concurrent.Executor;

public final class ContextAwareExecutor {
    private final Executor delegate;

    public ContextAwareExecutor(Executor delegate) {
        this.delegate = delegate;
    }

    public void execute(Runnable task) {
        Context capturedTrace = Context.current();
        Map<String, String> capturedMdc =
            MDC.getCopyOfContextMap();

        Runnable wrapped = capturedTrace.wrap(() -> {
            Map<String, String> previous =
                MDC.getCopyOfContextMap();

            try {
                if (capturedMdc == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(capturedMdc);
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

        delegate.execute(wrapped);
    }
}
```

### 15.3. Important Limitations

- This applies only to tasks submitted via the wrapper. Tasks submitted straight to `delegate` are unwrapped.
- If a framework/instrumentation already propagates OpenTelemetry context, avoid redundant wrappers.
- MDC snapshots can carry PII if the app mistakenly placed sensitive data in MDC.
- Never capture the worker thread's current trace context at execution time instead of submission time.
- Save and restore previous MDC to prevent cross-task leakage.
- Cancellation, scheduling/deadlines, and structured concurrency have their own semantics.
- A job running for hours does not necessarily keep the HTTP span as a direct parent; it can start a root or linked trace while retaining business correlation.

### 15.4. `CompletableFuture`

`supplyAsync` does not guarantee preserving caller thread context in every execution environment. Use a context-aware executor, proper instrumentation, or explicit context passing. Tests must run two different requests concurrently on a shared thread pool to catch cross-request contamination.

### 15.5. Virtual Threads

Virtual threads have their own thread-local semantics; do not assume swapping platform threads for virtual threads solves context propagation or database pooling. Verify lifecycle/scope and avoid storing request metadata in static/global fields.

## 16. Reactive Java: Reactor Context and MDC Are Different

Spring WebFlux, Reactor, and reactive NoSQL clients frequently hop across threads. Calling `MDC.put` and assuming downstream reactive operators stay on the same thread causes lost or mixed context.

### 16.1. Context

```text
HTTP request
  -> Reactor operator A (thread-1)
  -> async DB operation (thread-4)
  -> operator B (thread-2)
```

Reactor attaches a **Context** to the subscriber, which is not Java `ThreadLocal`.

### 16.2. Recommended Approach

- Use framework/OTel instrumentation supporting Reactor context propagation for your version.
- Inject request/correlation context at the proper reactive boundary.
- Open an MDC scope only for the duration of emitting a log event, then restore.
- Do not create a span inside every `map()` without diagnostic value.
- Test `publishOn`/`subscribeOn` and concurrent requests to detect trace mixing.

### 16.3. Do Not Copy MDC Once and Assume It Is Complete

A reactive pipeline can change context during execution and hop across many threads. Snapshotting MDC at assembly time may be wrong at subscription time. Use the official mechanisms of your reactive stack.

### 16.4. Attribute Names Are More Stable Than Thread Names

A structured log should carry `trace_id`, `request_id`, `service.name`, and `operation.kind`; thread name is merely supporting detail. One business request does not imply a single thread.

## 17. Message Brokers: Propagating Trace Context in Kafka Headers

HTTP typically has a direct request/response cycle. Kafka or another broker may publish an event today that a consumer processes tomorrow. Preserve all of:

- **Tracing context:** to link producer–consumer spans.
- **Business correlation:** originating workflow/order/request.
- **Event ID:** deduplication on broker redelivery.
- **Aggregate version:** ordering/state reconciliation.
- **Event schema version:** decoding payloads accurately.

### 17.1. Producer Creating a Message with Headers

Java pseudocode using the OpenTelemetry API and Kafka `ProducerRecord`:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import org.apache.kafka.clients.producer.ProducerRecord;

import java.nio.charset.StandardCharsets;

public final class KafkaTraceHeaders {
    private static final TextMapSetter<
        ProducerRecord<String, String>
    > SETTER = (record, key, value) -> {
        if (record != null) {
            record.headers().remove(key);
            record.headers().add(
                key,
                value.getBytes(StandardCharsets.UTF_8)
            );
        }
    };

    public static void inject(
            ProducerRecord<String, String> record) {
        GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .inject(Context.current(), record, SETTER);
    }
}
```

This demonstrates API propagation only and omits producer send/ACK/transaction settings. Real event publishing needs its own event ID, schema, idempotency, and failure policy. If an auto-instrumented Kafka producer already injects headers, avoid overlapping propagation policies.

### 17.2. Consumer Extraction

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public final class KafkaReadContext {
    private static final TextMapGetter<
        ConsumerRecord<String, String>
    > GETTER = new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(
                ConsumerRecord<String, String> record) {
            List<String> keys = new ArrayList<>();
            if (record == null) {
                return keys;
            }
            for (Header header : record.headers()) {
                keys.add(header.key());
            }
            return keys;
        }

        @Override
        public String get(
                ConsumerRecord<String, String> record,
                String key) {
            if (record == null) {
                return null;
            }
            Header header = record.headers().lastHeader(key);
            return header == null
                ? null
                : new String(
                    header.value(),
                    StandardCharsets.UTF_8
                );
        }
    };

    public static Context extract(
            ConsumerRecord<String, String> record) {
        return GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), record, GETTER);
    }
}
```

### 17.3. Parent or Link?

After `extract`, a consumer can do:

```java
Context producerContext = KafkaReadContext.extract(record);

// Strategy 1: child of the remote producer context.
Span span = tracer.spanBuilder("order.events.process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(producerContext)
    .startSpan();
```

Or to start a **new trace** linked to the producer context:

```java
Span span = tracer.spanBuilder("order.events.process")
    .setSpanKind(SpanKind.CONSUMER)
    .setNoParent()
    .addLink(
        io.opentelemetry.api.trace.Span.fromContext(
            producerContext
        ).getSpanContext()
    )
    .startSpan();
```

These snippets show the two options; pick one consistent policy matching your instrumentation and semantic conventions. Never manually build spans while auto-instrumentation also emits duplicates.

### 17.4. A Batch From Multiple Traces

If a worker processes 100 messages from many producers, no single parent span represents all of them. Create a batch span with **links** to the producer contexts (bounding link count) or trace per message depending on volume and system design.

### 17.5. Do Not Send Only `traceparent`

If a consumer must deduplicate `OrderCreated`, it needs `eventId`/business operation ID. `traceparent` is insufficient: a message can be replayed with a fresh tracing context while remaining the exact same logical event.

### 17.6. Messaging Headers Also Require Trust Boundaries

External producers can send oversized or malformed headers or spoof trace identities. Broker access control, validation, and trust boundaries matter. Never treat `traceparent` as a credential bypassing authorization.

## 18. Transactional Outbox and Trace Continuity

A common pattern:

```text
Order Service transaction:
  update order O42
  insert outbox E42
commit

Outbox publisher:
  read E42
  publish to Kafka
Consumer:
  apply E42
```

The outbox publisher might run minutes after the HTTP request or after a restart. The original request span has already ended.

### 18.1. What to Store in the Outbox?

An illustrative record:

```json
{
  "eventId": "evt-O42-v1",
  "eventType": "OrderCreated",
  "aggregateId": "O42",
  "aggregateVersion": 1,
  "operationId": "create-order-8f2c",
  "correlationId": "wf-701",
  "traceContext": {
    "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
  },
  "payload": {
    "orderId": "O42",
    "status": "CREATED"
  }
}
```

Not every system needs to persist `traceparent` in the outbox; if you do, apply appropriate serialization, privacy, retention, and trust policies.

### 18.2. When the Outbox Publisher Reads an Old `traceparent`

It can create a publish span referencing the original context via a span link, or a child relationship per policy. **Never keep the HTTP request span open** until the publisher finishes.

### 18.3. One Event Can Have Multiple Delivery Attempts

```text
eventId=evt-O42-v1
publishAttempt=1 -> broker ACK lost
publishAttempt=2 -> broker accepted
consumeAttempt=1 -> target commit, ACK lost
consumeAttempt=2 -> duplicate detected
```

Logs should include both the **stable event ID** and the **attempt/retry count**. Even if each attempt creates a new trace, `correlationId`/`eventId` still connects them.

### 18.4. Outbox Telemetry Does Not Prove Downstream Exactly-Once

Structured logs and trace links help reveal duplicate deliveries. They do not replace an idempotent consumer, inbox, or target conditional write. Telemetry itself can be dropped or sampled; **never use log lines as an authoritative deduplication ledger**.

## 19. CDC and Background Projectors: Trace Continuity Is Partial

CDC may read a database oplog/stream without any incoming HTTP trace context. A source mutation might originate from an import job, maintenance script, or untraced service.

### 19.1. When CDC Has Correlation Metadata

If the authoritative record or outbox stores `operationId`/`eventId`/`correlationId`, the projector can log that ID and emit spans referencing the causal event.

### 19.2. When CDC Has Only Mutation Data

If the stream yields only:

```json
{
  "op": "u",
  "key": "O42",
  "sourcePosition": "opaque-token",
  "updatedFields": {"status": "CONFIRMED"}
}
```

you cannot reliably reconstruct the original HTTP trace from this record alone. Instead:

- Log `sourcePosition` and DB operation metadata.
- Link via a record version/operation ledger if one exists.
- Start a new trace for the CDC projector.
- Use business IDs to look up related logs.
- Never fabricate a fake `traceparent` representing the mutation.

### 19.3. A Pipeline Trace Might No Longer Exist in the Backend

If a source event occurred months ago, the original trace data may have aged out of retention. Business correlation/event IDs should be kept in logs/audit/indexes under appropriate retention rather than promising eternal trace search.

### 19.4. Consumer Lag vs. Trace Duration

A message commits at 10:00, and the consumer starts at 10:30. The processing span takes 12 ms, yet **end-to-end freshness** lagged by 30 minutes. Measure all of:

- Source commit/event time.
- Broker enqueue time.
- Consumer start time.
- Processing time.
- Target commit time.
- Source stream offset/watermark.

Looking only at a 12 ms span hides a 30-minute backlog.

## 20. Instrumenting MongoDB

A MongoDB Java driver operation can encompass server selection, pool wait, network, command execution, retries, and response decoding. A client span or slow log saying only "`find` 350 ms" must be interpreted against instrumentation boundaries.

### 20.1. Useful Fields

```json
{
  "event.name": "NOSQL_COMMAND_COMPLETED",
  "db.system.name": "mongodb",
  "db.operation.name": "find",
  "db.collection.name": "orders",
  "db.query.shape": "tenant_id_and_order_id",
  "elapsed_ms": 350,
  "retry_attempt": 1,
  "outcome": "SUCCESS",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

The field name `db.query.shape` is an illustrative custom schema; when adopting current OpenTelemetry conventions, map to the key matching your version.

### 20.2. Command Monitoring Callbacks

The MongoDB Java driver offers command monitoring APIs for started/succeeded/failed events (depending on driver version), enabling measurement of operation categories, durations, and failures. **Do not log entire command documents from callbacks by default** because filters and updates may hold PII, tokens, or addresses.

### 20.3. Server Selection vs. Server Execution

If most time sits in server selection because the primary is unavailable, the query plan is unlikely to be the culprit. Combine driver cluster/pool metrics with server logs/metrics to tell them apart.

### 20.4. Unknown Transaction Outcome

A MongoDB transaction commit may succeed on the server while the client loses the ACK. Log:

```json
{
  "event.name": "COMMIT_OUTCOME_UNKNOWN",
  "operation_id": "create-order-8f2c",
  "db.system.name": "mongodb",
  "retry_attempt": 2,
  "outcome": "UNKNOWN"
}
```

Attach the operation ID so authoritative state can be reconciled. Avoid logging `order created twice` solely because there were two client attempts before reconciling.

### 20.5. `comment` and Tags in Queries

Some engines/driver APIs support attaching comment/tag metadata to commands. If used to link queries to requests, **do not** put PII or secret correlation IDs into query comments or query text; comments can show up in profilers and server logs. Check feature/version limits.

### 20.6. Slow Query Profiling

Use the MongoDB profiler/slow query logs with appropriate security and performance controls. Cross-check query shape, index usage, docs examined, query plan, server resources, and client spans; do not treat a 500 ms client wait as proof the server spent 500 ms executing the query.

## 21. Instrumenting DynamoDB

DynamoDB is a managed service; the Java application observes HTTP/SDK calls, retries, and service responses.

### 21.1. What to Record?

- `db.system.name=dynamodb`.
- Operation: `GetItem`, `Query`, `UpdateItem`, `TransactWriteItems`.
- Logical table name where policy permits.
- Latency from the client's perspective.
- SDK retry attempt count.
- Throttling/rate-limit error category.
- Conditional check/business conflict.
- AWS request ID when provided, per policy.
- Cloud provider capacity metrics where available.
- Application-level correlation/trace IDs.

### 21.2. Throttling Differs From Condition Failures

`ConditionalCheckFailedException` due to `stock=0` may be an expected business rejection. Throttling/resource exhaustion may require backoff/jitter. Merging both into `DYNAMODB_ERROR` makes dashboards cry wolf about false outages.

### 21.3. Client Latency Differs From Service Execution

A slow request can stem from network issues or SDK retries. Inspect CloudWatch/service-side metrics and SDK attempt metadata as needed; do not blame every delay on a hot partition without evidence.

### 21.4. Do Not Log Full `AttributeValue` Payloads

`PutItem`, `UpdateItem`, or `TransactWriteItems` payloads can hold customer data. Record operation names and sanitized keys/shapes; never dump full request bodies by default.

### 21.5. Tracing Scope Within a Transaction

`TransactWriteItems` is a single SDK/API operation to the service, yet it can bundle multiple conditional mutations. A single span does not break down each condition, and telemetry never substitutes for transaction response semantics.

## 22. Instrumenting Cassandra

Cassandra involves partition keys, consistency levels, token routing, coordinators/replicas, driver retries, speculative executions, and tombstones. Engineers must distinguish:

- **Client-side latency:** statement completion time from Java.
- **Server-side query tracing/metrics:** work inside the cluster.
- **Coordinator/network:** causes distinct from the CQL plan.
- **Consistency outcome:** read/write timeouts or `Unavailable`.
- **Partition behavior:** hot partitions and cross-node fan-out.
- **Tombstone/compaction pressure:** impact on tail latency.

### 22.1. Suggested Attributes

```text
db.system.name=cassandra
db.operation.name=SELECT
app.query.shape=orders_by_customer
app.consistency.level=LOCAL_QUORUM
app.paging.enabled=true
app.retry.attempt=2
```

`app.consistency.level` is an illustrative custom app attribute; do not assume it is a stable semantic convention. Never log raw partition keys if they contain sensitive tenant/customer IDs.

### 22.2. Prepared Statements Do Not Make Queries Invisible

Prepared statements still have query shapes and bound parameters. Log the shape or statement identity/fingerprint, **not all bound values**. Separate preparation latency from execution latency when relevant.

### 22.3. Paging

One screen may fetch multiple pages. Tracing only the first page underestimates total end-to-end latency. Track page count/row buckets, cursor lifecycle, and p99 per logical read operation.

### 22.4. Speculative Execution

The driver may fire multiple attempts for one logical read to trim tail latency. Logs/spans must separate logical commands from physical attempts; do not count speculative attempts as multiple business reads or treat them as errors when triggered intentionally by policy.

### 22.5. Do Not Enable Cassandra Server-Side Tracing Broadly

Server-side tracing adds overhead and can persist sensitive details; use it per documentation in bounded diagnostic windows rather than enabling it across all production traffic indefinitely.

## 23. Instrumenting Redis

Redis serves as cache, counter, rate limiter, locks/leases, or streams. A fast `GET` span proves neither cache correctness nor source-of-truth freshness.

### 23.1. Cache Metrics Must Be Separated

- Cache hit/miss rate.
- Cache load latency.
- Redis round-trip latency.
- Cache fill/invalidation errors.
- Key expiry behavior.
- Eviction count.
- Pipeline/batch size.
- Pool wait time.
- Fallback source-DB latency.

### 23.2. Do Not Log Raw Keys by Default

A Redis key might look like `user:email@example.com` or `session:<token>`. Logging raw keys leaks PII/tokens. Design key names without embedded secrets and log key **prefixes/categories** or policy-approved hashed identifiers instead of raw values.

### 23.3. A `GET` Miss Is Not an ERROR

A cache miss is normal behavior. Logging `ERROR` on every miss creates alert noise. Track metrics and sampled debug logs if needed.

### 23.4. Redis Streams

When consuming a stream entry, record:

```text
stream_name
consumer_group
logical_event_id
delivery_attempt
processing_lag
trace_id (if present)
correlation_id
ack_outcome
```

Do not log raw stream payloads if they contain sensitive business data. Consumer ACK before target DB commit can drop side effects; measure and test recovery.

### 23.5. Lease Expiry Is Not a Correctness Proof by Itself

If worker A's Redis lease expires while its trace keeps running, the trace aids investigation; it does not stop A from writing. Target-side fencing/version checks are what protect invariants. Logs should show the token/generation **in a safe form** alongside the conditional write outcome.

## 24. A Long Trace Does Not Equal a Distributed Transaction

Example trace:

```text
POST /orders
  MongoDB insert
  HTTP Inventory reserve
  Kafka publish
  HTTP Payment capture
```

Even with parent–child spans, this **does not turn four steps into one ACID transaction**. It is entirely possible for:

- MongoDB to commit.
- Inventory reservation to commit.
- Kafka publish to succeed.
- Payment capture to fail.

Tracing reveals execution order and timing; consistency relies on outbox, sagas, idempotency, and explicit transaction boundaries.

### 24.1. Never Mark Outcome `SUCCESS` When Commit Is Unknown

If the driver times out after sending a commit, logs/traces should show `UNKNOWN` and trigger reconciliation. Assuming `FAILED` can push clients to retry and create duplicate side effects.

### 24.2. Span Status and Business State Are Separate

HTTP `202 Accepted` may trigger asynchronous processing rather than a `CONFIRMED` order. The HTTP trace span can succeed even if the final business transaction fails later. Separate event/business status queries are required.

### 24.3. Telemetry Can Be Lost

A down collector, sampling, or network outage can prevent a trace or log from arriving. Never treat the absence of a log as proof that a business operation never happened.

## 25. From Logs to Traces: Standard Correlation Workflow

A log query:

```text
service.name="order-service"
AND request_id="req-101"
```

shows the milestones Order Service observed during that HTTP attempt. A log carrying `trace_id` lets you open the trace timeline. From the trace you spot that `Inventory.reserve` was slow, then pivot to service logs by trace ID or operation ID to inspect exceptions and domain state.

### 25.1. Typical Investigation Path

1. Obtain an HTTP request ID from the client.
2. Look up the access log and `trace_id`.
3. Open the trace to identify which service sits on the critical path.
4. From the failing span, extract `error.type` and DB operation.
5. Query matching structured logs by trace ID/span ID.
6. Extract the business operation ID from logs.
7. Check authoritative operation state in NoSQL.
8. Cross-check broker/outbox/consumer lag.
9. Identify fault, blast radius, and recovery action.
10. Document the incident timeline and corrective actions.

### 25.2. A Trace ID Matches Many Logs, Not Every Log

Logs emitted before context creation or by libraries lacking MDC/OTel integration may miss `trace_id`. Investigations need fallbacks via timestamp, service instance, request ID, event ID, and aggregate ID.

### 25.3. When No Sampled Trace Exists

`db.operation.latency` metrics or error histograms pinpoint the failing window; unsampled logs or temporary targeted sampling support investigation. Never turn on full debug/body capture across production just because one trace is missing.

## 26. What Should Structured Logs for NoSQL Errors Contain?

An event log for a failed DB operation should answer:

| Information group | Suggested fields | Avoid |
|---|---|---|
| Time | UTC timestamp, `elapsed_ms` | Local timestamps without timezone |
| Origin | service, version, env, instance/pod | Host secrets, raw config |
| Correlation | `trace_id`, `span_id`, `request_id`, `operation_id` | Using IDs as auth proof |
| Business | `operation_kind`, `outcome`, safe tenant reference | Customer PII, card data |
| DB | `db.system`, operation, query shape, table/collection class | Raw query values |
| Failure | `error.type`, driver error code/label | Full responses containing secrets |
| Retry | attempt, `backoff_ms`, final/recoverable | Logging each retry as an unclassified error |
| Consistency | mode/concern where useful | Weakening consistency to "make errors go away" |
| Pipeline | `event_id`, `source_position`, partition | Confusing offset with event ID |
| Result | success/rejected/unknown | Guessing outcome after timeout |

### 26.1. Use Stable Event Names

`DB_WRITE_OUTCOME_UNKNOWN`, `CDC_RESUME_GAP`, and `CACHE_STALE_FILL_REJECTED` are identifiers that anchor reliable dashboards and alerts. Human-readable `message` text can change wording or language without breaking queries.

### 26.2. Never Mix Application Errors With Storage Errors

`INVALID_ORDER_QUANTITY` needs no `db.system=mongodb` if the DB was never called. `CONDITIONAL_WRITE_REJECTED` can be a business conflict, distinct from `THROTTLED` and `NETWORK_TIMEOUT`. Error taxonomies must align with the service contract.

### 26.3. Include Attempt Boundaries

Example:

```json
{
  "event.name": "DB_RETRY_SCHEDULED",
  "operation_id": "create-order-8f2c",
  "retry_attempt": 2,
  "retry_reason": "SERVER_SELECTION_TIMEOUT",
  "backoff_ms": 250,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Avoid repeating the exact same huge exception and stack trace hundreds of times during a widespread outage.

## 27. Sampling: Keeping Enough Signal Without Storing Everything

At 50,000 requests/second, 10 spans and 8 logs per request makes storing 100% of every record prohibitively expensive. Design sampling and retention per signal.

### 27.1. Head Sampling

Decides at trace start based on probability or rules. Pros: predictable cost and downstream alignment; cons: can miss rare failures without complementary policies.

### 27.2. Tail Sampling

Decides after inspecting more span data, such as keeping error or very slow traces. Requires stateful collectors, increases memory use, and requires routing all spans of a trace to the same collector instance/policy.

### 27.3. Parent-Based Sampling

Keeps sampling decisions consistent across parent–child spans. Cross-tenant/external traffic, delayed async work, and span links still need explicit policies; never let external upstreams force 100% trace retention via the sampled bit.

### 27.4. Never Scale Metrics by Copying Trace Sampling Rates

Counters, latency histograms, and error rates should normally cover full traffic per instrumentation design. Counting requests only from sampled traces without proper weighting skews SLOs.

### 27.5. Logs Have Their Own Sampling and Rate Limiting

- Low-value DEBUG logs: can be sampled.
- Repeated retry WARN logs: can be aggregated or rate-limited.
- Security/audit records: need dedicated guarantees, never blind sampling.
- Error logs: retain fields needed for triage within budget and privacy rules.

### 27.6. Sampling and Tail Latency

A 200-span trace does not always indicate a complex request; it may indicate over-instrumentation. Audit span budgets, group spans around meaningful operations, and avoid creating a span per tight loop iteration.

## 28. Cardinality: One Wrong Field Can Break Observability Costs

**Cardinality** is the number of distinct values a label/attribute takes across a dataset. Example:

```text
service.name: 20 values
db.operation.name: 6 values
http.route: 40 values
customerId: 10,000,000 values
orderId: 100,000,000 values
```

### 28.1. Metric Labels Must Stay Low-Cardinality

Creating a metric:

```text
db_request_latency_ms{order_id="O42"}
```

per order creates millions of time series, exhausting memory/storage and slowing queries.

Use:

```text
db_request_latency_ms{
  service="order-service",
  operation="insert",
  outcome="success",
  region="ap-southeast-1"
}
```

### 28.2. Logs Can Hold Unique IDs With Controls

Indexing every unique `order_id` in structured logs can still be costly and sensitive. Allow searching request/operation IDs in the log backend under dedicated index/sampling/retention policies, without promoting every ID to a metric label.

### 28.3. HTTP Routes Must Be Normalized

Never label metrics with raw paths:

```text
/orders/O42
/orders/O43
/orders/O44
```

Use route templates:

```text
/orders/{orderId}
```

as provided by the framework. Raw URLs can also carry tokens/PII.

### 28.4. High Cardinality in Traces

Trace backends may tolerate some unique per-span attributes depending on storage, yet indexing, cost, and privacy impacts still apply. Never assume "traces aren't metrics so any business ID is harmless".
## 29. Security and Privacy When Writing Logs and Traces

A powerful observability stack becomes a major data-leak vector if it stores full request bodies, authentication headers, or database query parameters.

### 29.1. Data That Should Normally Never Be Logged

- Passwords, access tokens, refresh tokens, API keys, session cookies.
- OTPs, private keys, connection URIs with credentials.
- Card numbers, CVVs, full bank account numbers.
- Health data or sensitive personal identifiers.
- Emails, phone numbers, and street addresses unless strictly necessary.
- Full document payloads in `InsertOne`/`PutItem`.
- Raw SQL/CQL/JSON queries containing parameter values.
- User-generated text that might contain secrets.
- HTTP query strings containing tokens or personal info.
- Uncontrolled W3C baggage.

### 29.2. Multi-Layer Redaction Policy

1. **Application:** never put sensitive values into log/trace attributes in the first place.
2. **Instrumentation/SDK:** disable body/statement capture and filter attributes appropriately.
3. **Collector:** add attribute filtering/hashing/dropping where permitted.
4. **Storage/backend:** RBAC, encryption, retention, and tenant isolation.
5. **Query/UI:** restrict who can query logs by tenant/user.
6. **Audit:** track who accessed observability data and when.

Never rely solely on collector redaction: if the collector is bypassed or down, an SDK/exporter or secondary log sink may already have shipped raw data.

### 29.3. Hashing Alone Is Not Anonymization

Plain hashes of emails or phone numbers are vulnerable to dictionary attacks. When correlation is needed without exposing raw identifiers, consider keyed HMAC pseudonymization with managed salt/secret lifecycles per security policy. Even an HMAC remains linkable data subject to retention/privacy rules.

### 29.4. Multi-Tenant Observability

Two key risks:

- Tenant A's dashboard/query viewing Tenant B's logs.
- A client-supplied `tenantId` header logged as trusted tenant context.

Authoritative tenant context must come from the authentication/authorization layer, never untrusted client headers. Test RBAC/attribute access controls on the log backend too.

### 29.5. Trace Sampling Does Not Replace Access Control

"We only sample 1%" does not make logging tokens safe. Any sampled record can contain sensitive data; redact before export.

### 29.6. Retention and Right to Erasure

Logs and traces follow lifecycles separate from the database. A data deletion request may need to reach:

- Operational log stores.
- Trace backends.
- Archived exported logs.
- BI pipelines fed from logs.
- Support tickets containing raw payloads.
- Backups per policy.

Data minimization from the start avoids hunting down PII scattered across observability systems.

## 30. Collectors and Telemetry Pipelines

OpenTelemetry commonly uses a collector to receive, process, and route telemetry to backends.

```mermaid
flowchart LR
    A["Java service / OTel SDK or agent"] --> C["OTel Collector"]
    B["Java worker / SDK"] --> C
    D["Infrastructure agents"] --> C

    C --> P["Processors: batch, memory limit, filter"]
    P --> T["Tracing backend"]
    P --> M["Metrics backend"]
    P --> L["Log backend (if integrated)"]
```

### 30.1. Emitting vs. Persisting

`Span.end()` does not guarantee immediate upload. In-memory batches, queues, exporter retries, network drops, or backend throttling can delay or drop spans.

### 30.2. Receivers, Processors, Exporters

A collector configuration typically includes:

- **Receivers:** OTLP gRPC/HTTP or other protocols.
- **Processors:** batching, memory limiter, attribute filtering, sampling/routing.
- **Exporters:** trace, metric, and log backends.
- **Service pipelines:** wiring receivers → processors → exporters.

Syntax and component availability depend on your OpenTelemetry Collector distribution and version. Never copy a random config to production without verifying security/TLS and compatibility.

### 30.3. OTLP Endpoint

Java instrumentation can configure exporters via `OTEL_EXPORTER_OTLP_ENDPOINT` and the appropriate runtime protocol. Keep credentials out of source code and verify SSL/mTLS and network routing.

### 30.4. Resource Attributes

Attach meaningful metadata:

```text
service.name=order-service
service.version=2.8.1
deployment.environment.name=production
service.instance.id=...
cloud.region=...
k8s.namespace.name=...
```

Follow matching semantic conventions/agent configs and check attribute key versions. Never embed `userId` or `orderId` in `service.name`; it breaks service aggregation and cardinality.

### 30.5. Keep the Collector Off the Write Critical Path

If the telemetry backend slows down, the main application must not block business transactions indefinitely by default. Use bounded queues, timeouts, and backpressure/drop policies. For durable audit records, use a dedicated reliable persistence path rather than a best-effort trace exporter.

### 30.6. Monitor the Observability System Itself

Monitor collector queue fill/drops, exporter failures, backend ingestion lag, storage quotas, query latency, sampling rates, log parse failures, format mismatches, and trace-to-log linking coverage.

A broken observability stack makes incidents harder to resolve. Maintain baseline health metrics and independent access to infrastructure telemetry.

## 31. Java Logging Frameworks and JSON Encoders

SLF4J is an API; Logback, Log4j2, or another backend controls formatting and output. Use a JSON encoder or structured logging feature provided by your framework.

### 31.1. SLF4J 2: Key-Value Pairs

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class DbLog {
    private static final Logger log =
        LoggerFactory.getLogger(DbLog.class);

    public void recordTimeout(int attempt, long latencyMs) {
        log.atWarn()
            .addKeyValue("event.name", "DB_RETRY_SCHEDULED")
            .addKeyValue("db.system.name", "mongodb")
            .addKeyValue("db.operation.name", "insert")
            .addKeyValue("retry.attempt", attempt)
            .addKeyValue("latency_ms", latencyMs)
            .log("Database retry scheduled");
    }
}
```

### 31.2. Why `addKeyValue` Alone Is Not Enough

The logging backend/encoder must be configured to emit key-values as structured fields. A plain-text pattern may inline them into the message string or drop them depending on configuration.

### 31.3. Combining MDC With Structured Key-Values

Use MDC for request-scoped context (`request_id`, `trace_id`) and the per-event key-value API for fields that change on each log call (`db.operation`, `retry_attempt`). Never put `error.type` once into MDC and forget to remove it, tagging subsequent logs with the same error.

### 31.4. Watch Out for Structured Arguments

Passing an `Order` domain object straight into `addKeyValue` or a JSON logger serializer may serialize the entire object, including PII. Log only explicitly selected, sanitized attributes.

### 31.5. Timezones and Clocks

Log timestamps should use UTC/ISO-8601 or epochs with explicit units. Trace span timestamps and source DB server logs can suffer clock skew; maintain NTP/time synchronization and never treat cross-host timestamps as a reliable total order.

## 32. Combining Three Signals in a p99 Latency Incident

Suppose dashboards show `POST /orders` p99 jumping from 200 ms to 2.5 s after a deployment.

### 32.1. Metrics

```text
http.server.duration:
  route = /orders
  p99 = 2.5s

db.client.duration:
  system = mongodb
  p99 = 2.1s

mongodb.connection_pool.wait:
  p99 = 1.7s
```

Metrics establish trend and blast radius, though not individual requests.

### 32.2. Trace

A sampled trace:

```text
Gateway            2.53 s
  Order Service     2.47 s
    DB pool wait    1.80 s
    MongoDB update  0.50 s
    Response build  0.03 s
```

The trace shows most time spent in **pool wait**, not necessarily server query execution.

### 32.3. Structured Logs

```json
{
  "event.name": "DB_POOL_WAIT_TIMEOUT",
  "service.name": "order-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-101",
  "db.system.name": "mongodb",
  "pool_wait_ms": 1800,
  "pool_max_size": 50,
  "outcome": "FAILURE"
}
```

### 32.4. Hypotheses to Verify

- The Java service increased concurrency after the deploy.
- More requests are arriving than available connections.
- There is a client pool leak.
- Slow DB server responses are holding connections open longer.
- A retry storm is multiplying load.
- Some query is missing an index.

Do not assume simply raising `maxPoolSize` fixes it. If the server is already overloaded, adding connections can worsen contention. Compare pool wait against DB server CPU, I/O, and query plans before acting.

### 32.5. How They Fit Together

Metrics detect and quantify. Traces pinpoint the critical path. Logs explain error details and context. DB metrics/profiling confirm storage-layer root causes. Together they support diagnosis rather than turning any single signal into absolute truth.

## 33. Incident: Timeout Yet the Order Still Appears

Timeline:

```text
T0 Client sends POST /orders, operationId=R42.
T1 Order Service starts trace A, requestId=req-101.
T2 MongoDB commits order O42 and operation ledger R42.
T3 Network drops DB response -> client observes timeout.
T4 Order Service logs outcome=UNKNOWN.
T5 Client retries, requestId=req-102, trace B, same operationId=R42.
T6 Repository reads ledger R42=COMMITTED.
T7 API returns the same orderId=O42.
```

### 33.1. Logs Should Link via Operation ID

```json
{
  "request_id": "req-101",
  "trace_id": "trace-A",
  "operation_id": "R42",
  "event.name": "DB_COMMIT_ACK_LOST",
  "outcome": "UNKNOWN"
}
```

```json
{
  "request_id": "req-102",
  "trace_id": "trace-B",
  "operation_id": "R42",
  "event.name": "IDEMPOTENT_RESULT_REPLAYED",
  "order_ref": "O42",
  "outcome": "SUCCESS"
}
```

`trace-A`/`trace-B` are illustrative placeholders; real trace IDs must follow standard format.

### 33.2. Never Decide Retries From Logs

A log line saying "commit attempted" does not prove the commit succeeded. Only the source-of-truth operation ledger or conditional reads provide the authoritative business result under your consistency contract. Logs merely help reconstruct the timeline.

### 33.3. Do Not Manually Merge Two HTTP Requests Into One Trace

Link them via operation ID and trace links. Never force retry attempt B to reuse all of trace A, which may already have completed, been sampled out, or dropped.

### 33.4. Meaningful Alerts

Do not count only HTTP 500s; track:

- `unknown_commit_outcome_total`.
- `idempotent_retry_replayed_total`.
- `duplicate_business_effect_total` — must be 0 per invariant.
- `reconciliation_pending_age`.
- `db_command_timeout_total`.
- `request_latency_p99`.

## 34. Incident: "Search Shows a Deleted Product"

Listing `L42` was deleted in the NoSQL source, yet search still returns hits.

### 34.1. Identifiers Needed

- `operationId` of the delete request.
- `aggregateId=L42` and source version.
- `eventId` of the deletion.
- CDC source position/resume token.
- Projector consumer group/partition/offset.
- Target index/version.
- Correlation ID if triggered by a specific workflow.
- Trace ID of the projector attempt, if available.

### 34.2. Investigation Tree

```text
Source delete v19 committed?
  |
  +-- No -> write/transaction failure
  |
  +-- Yes -> Outbox/CDC event E19 emitted?
             |
             +-- No -> publisher/CDC gap
             |
             +-- Yes -> Broker delivered E19?
                        |
                        +-- No -> retention/offset/permissions
                        |
                        +-- Yes -> Projector processed E19?
                                   |
                                   +-- No -> lag/DLQ/poison event
                                   |
                                   +-- Yes -> Target accepted delete?
                                              |
                                              +-- No -> sink failure/version logic
                                              |
                                              +-- Yes -> Search cache/refresh/ACL?
```

### 34.3. A Tracing Gap Does Not Mean a Missing Event

If deletion happened in a background maintenance job without an HTTP trace, business event/log metadata can still suffice for diagnosis. If a search projector span is missing due to sampling, never conclude the projector failed to run.

### 34.4. Protect Privacy and Authorization at Serving Time

A stale search index may still surface records that should no longer be visible. For sensitive data, the read API needs serving-time authorization checks and fail-closed policies rather than waiting for debug traces to revoke access.

### 34.5. Key Metrics

- Delete propagation lag.
- Missing delete events.
- CDC consumer lag per partition.
- Search index version mismatch.
- Tombstone resurrection rejections.
- Search revalidation failures.
- Privacy delete SLA violations.

## 35. Incident: "One Tenant Is Slow While Others Are Normal"

A request-level trace can identify a tenant hitting a hot key or partition, yet logging tenant IDs can carry sensitivity and high-cardinality risk.

### 35.1. Choose Appropriate Grouping

Use tenant tier, workload class, region, or an opaque reference with appropriate access control rather than pushing every tenant ID into metric labels.

### 35.2. Locate the NoSQL Bottleneck

- DynamoDB: hot partition/throughput throttling.
- Cassandra: hot partitions, large partitions, tombstone scans.
- MongoDB: index/query shape and shard key skew.
- Redis: hot keys, long scripts, pool saturation.

### 35.3. Correlation Alone Is Not Root Cause

If Tenant T17's traces are slow, still inspect workload size, configuration, authorization, query shapes, retry storms, and upstream dependencies. Avoid stopping at "the tenant is slow because of the tenant" without analysis.

### 35.4. Do Not Put Raw Partition Keys in Broad Telemetry

A partition key might be an email or user ID. Use a hashed bucket or normalized partition class for diagnosis if it preserves incident triage while meeting privacy policy.

## 36. Alerting: From Telemetry to Action

An alert should answer:

1. **What broke?**
2. **Who is impacted and what is the scope?**
3. **For how long and how severely?**
4. **What immediate action is needed?**
5. **Which logs, traces, dashboards, or runbooks verify it?**

### 36.1. Error Rate

```text
http.server.error_rate{route="/orders"} > SLO_threshold
```

Choose suitable windows and ratios; avoid paging on a single failed request when traffic is low.

### 36.2. Tail Latency

Monitor p95/p99 histograms by route, operation, and service; avoid averaging away a severely slow tail.

### 36.3. DB Dependency Health

- Pool wait exhaustion.
- Connection failures.
- Timeouts/retry attempts.
- Throttling/rate limits.
- Query latency per shape.
- Unavailable/no quorum.
- Replication lag.
- Slow query/large scan counts.
- Storage pressure/compaction/evictions.

### 36.4. Asynchronous Pipelines

- Oldest unpublished outbox age.
- Consumer lag in offsets and time.
- Oldest DLQ message age.
- Event decode/schema failure rate.
- Target write failures.
- Reconciliation mismatches.
- Projection freshness.
- Delete propagation.

### 36.5. Observability Pipeline Health

- Trace export failure/drop rate.
- Log ingestion lag.
- Collector queue saturation.
- Schema parse errors.
- Sampling/retention policy drift.

### 36.6. Business Invariant Alerts Differ From Observability System Alerts

For example, `confirmedReservations > availableInitial` is a critical invariant violation even when DB latency looks fast. Do not let performance metrics crowd out correctness alerts.

## 37. SLOs and Observability Budgets

An SLO defines product quality, not log volume.

Hypothetical examples:

| SLO/Objective | How measured | Supporting signals |
|---|---|---|
| 99.9% of order creates return valid responses | HTTP outcome per business contract | Metrics + trace/log exemplars |
| p99 create-order below threshold | Histogram by route/method | Metrics + sampled traces |
| Zero duplicate confirmed orders | Authoritative ledger/invariants | Business checks + diagnostic logs |
| 99% of projection updates within 30 seconds | Source commit → target visible | Stream watermarks + metrics |
| Sensitive deletes never exposed on API | Serving-time authorization | Access tests + deletion metrics |
| Incident trace-log correlation coverage hits target | Share of linkable trace IDs | Telemetry pipeline tests |
| Crashes never leak MDC cross-user | Thread-pool isolation tests | Test assertions |

Percentages and durations above are illustrative; products must set thresholds based on business risk and real measurement capability.

### 37.1. Observability Must Not Consume Excessive Latency Budget

Instrumenting a 2 ms NoSQL call while serializing a 4 MB JSON log makes tracing itself slow the service down. Measure instrumentation overhead under load and cut unhelpful spans, logs, and attributes.

### 37.2. A Clean Trace With Wrong Data Is Still a Broken System

Projection freshness and correctness must be measured using source watermarks and correctness checks, not just "the consumer span succeeded".

### 37.3. Verify Observability Targets Too

- What percentage of HTTP requests carry trace context?
- What percentage of DB errors include `error.type` and operation kind?
- What percentage of producer/consumer events preserve event ID?
- What percentage of logs use UTC timestamps?
- How many traces are orphaned or dropped?
- Is any service emitting misnamed or mistyped fields?
- Is any PII or token leaking into telemetry?

## 38. A Log/Trace Strategy for High-Volume NoSQL

Suppose 5,000 requests/s, averaging 20 spans/request and 12 logs/request.

### 38.1. Theoretical Record Volume

\[
SpansPerSecond=5{,}000\times20=100{,}000
\]

\[
LogsPerSecond=5{,}000\times12=60{,}000
\]

In one day:

\[
SpansPerDay=100{,}000\times86{,}400=8{,}640{,}000{,}000
\]

\[
LogsPerDay=60{,}000\times86{,}400=5{,}184{,}000{,}000
\]

These hypothetical figures exclude compression, index overhead, retention, and replication. They illustrate why you must design budgets, sampling, storage, and privacy instead of enabling full tracing/debug on every request indefinitely.

### 38.2. 1% Head Sampling Does Not Cut Logs by 99%

With 1% trace head sampling, nominal sampled spans drop sharply, yet application logs usually flow through a separate pipeline. Do not estimate log costs from sampled span counts.

### 38.3. Tail Sampling Preserves More Error Traces

Tail sampling retains slow and failing traces, but collectors must buffer spans before deciding. Spans arriving late from async messages or uncoordinated collectors can leave traces incomplete.

### 38.4. Top-K Heavy Hitters

To spot load-driving query shapes, aggregate metrics by **bounded query shape IDs** or top-N cardinality instead of creating a metric series per raw query parameter.

### 38.5. Environment Policies

- Development: richer detail, synthetic data.
- Staging: controlled full tracing for E2E/failover tests.
- Production: sampling/rate limits/PII policy, plus targeted diagnostic modes during incidents.

Never enable production-wide DEBUG long-term just to chase one hot partition when targeted options exist.

## 39. Metrics, Logs, and Traces Should Not Duplicate Identical Data

An effective distribution of information:

| Data | Metric | Log | Trace |
|---|---|---|---|
| Operation kind | Low-cardinality label | Field | Attribute |
| Success/error category | Label | Field | Status/attribute |
| Latency | Histogram | Only if needed per event | Span duration |
| Request ID | **Never a label** | Controlled field | Optional link if needed |
| Trace ID | Exemplar/link if backend supports | Field | Inherent to trace |
| Event ID | Never a label | Access-controlled field | Optional link |
| Aggregate/Order ID | Never a label | Only if policy permits | Limit high-cardinality use |
| Raw request body | No | Avoid | Avoid |
| DB query shape | Bounded label | Field | Attribute |
| Full DB query values | No | Avoid | Avoid |
| Error stack trace | No | Per policy/sampling | Exception event collected under control |
| Tenant tier | Bounded label | Field | Attribute |
| Auth token | No | **No** | **No** |

### 39.1. Exemplars

A metrics backend supporting exemplars can attach a representative request's trace ID to a histogram sample, letting you jump from a p99 chart straight to a trace. Even so, exemplar availability depends on sampling and backend support; never assume every data point is clickable.

### 39.2. Span Events vs. Log Entries

A span event helps mark a moment within a trace but vanishes if the trace is not sampled/exported. A critical operational log with distinct retention may need to live independently. Choose storage per requirement rather than duplicating payloads endlessly.

## 40. Where Can Cross-Component Tracing Break?

Common break points:

- API Gateway does not forward `traceparent`.
- HTTP client lacks instrumentation.
- gRPC metadata propagation is disabled.
- Thread-pool tasks fail to capture `Context.current()`.
- Reactor operators hop threads without bridging MDC.
- Kafka producer omits trace headers.
- Broker converters/sink connectors strip headers.
- Outbox publisher drops correlation metadata.
- Raw CDC mutations lack the original trace context.
- Batch workers start new traces without span links.
- Trace exporters/collectors drop spans.
- Services use mismatched sampling policies.
- Baggage or `tracestate` hits size limits.
- A Java library starts a new root span with no parent.
- A service fails to set a canonical `service.name`.
- Cross-region collector routing splits spans of the same trace.

### 40.1. Never Fix Breaks by Overwriting Trace ID Arbitrarily

Trace ID lives in `SpanContext`, not in a mutable MDC property. Writing a `trace_id` string into MDC may help log searches, but it does not build a tracing graph.

### 40.2. Finding the Break Point

An E2E test can inject a valid `traceparent` from the test harness (respecting trust policy) and inspect spans at the gateway, services, DB client, and consumer. If service B starts a new root, inspect propagation/instrumentation on the A → B hop.

### 40.3. When Breaking Is Intentional

A trust boundary may intentionally reset incoming external trace context. That can be sound security; if support correlation is still needed, pass a safe correlation reference rather than trusting external trace claims.
## 41. Testing Context Propagation and Structured Logging

Identifiers, logs, and tracing often look right for a single request yet fail under concurrency, async execution, or exceptions. Test **behavior at boundaries**, not just a single log string assertion.

### 41.1. Test Matrix

| Case | Expectation |
|---|---|
| HTTP request without `X-Request-ID` | Generates valid ID, echoes in response, sets MDC |
| HTTP request with valid ID | Per policy: preserves or mints a linked ID |
| Oversized request ID header | Never logs raw value; mints fresh ID |
| Header with control characters | Reject/sanitize; no log injection |
| Controller throws exception | MDC cleaned up in `finally` |
| Two requests on same server thread | No leakage of previous request's ID/tenant |
| Executor task runs on another thread | Receives right trace context and MDC |
| Two concurrent executor tasks | No cross-request contamination |
| HTTP A→B | B creates child/parented span properly |
| Kafka producer→consumer | Consumer extracts context and keeps event ID |
| Kafka message redelivery | Same event ID, new attempt ID per policy |
| Multi-message batch consumer | Links/parent policy avoids assigning one false parent |
| Outbox publish after restart | Carries event ID/correlation without open request span |
| CDC mutation without `traceparent` | Creates new trace; never fabricates upstream |
| DB client timeout | Trace status/error + `outcome=UNKNOWN` if commit unclear |
| Business validation rejected | Not counted as DB outage |
| Untrusted user/tenant header | Never used as auth/tenant authority |
| PII in DB filter | Absent from logs/traces |
| Collector unavailable | Business path follows fail-open/fail-safe contract |
| 1% sampling | Metrics still reflect full traffic per design |
| High-cardinality input | No metric label created per raw ID |
| Backup/replay event | Preserves event ID and source version; no payment/email side effects |

### 41.2. Validating Log-to-Trace Correlation

An E2E test can:

1. Send an HTTP request to service A with a fixed operation ID.
2. Capture `X-Request-ID`.
3. Fetch access/application logs by request ID.
4. Extract `trace_id` from the logs.
5. Query the test trace backend or in-memory exporter by trace ID.
6. Verify spans for A, HTTP B, and the DB command match expected topology.
7. Verify B's logs share the same trace ID or linked reference per policy.
8. Verify no authorization headers, raw user inputs, or full DB query values appear.
9. Send a second request reusing the same thread pool; confirm zero context bleed.

If the test uses **head sampling**, configure test sampling so required spans are collected rather than relying on a 1% roll.

### 41.3. Test Exception Cleanup Separately

A `try/finally` block is easily forgotten at async boundaries. Force an exception in a handler/worker, then run the next task on the same thread and assert no stale MDC keys remain.

### 41.4. Test the No-Op Tracer Case

The application must execute business logic properly even without an OTel SDK/exporter or with tracing disabled. Business logic must never require a valid trace ID to permit a database write.

### 41.5. Do Not Assert Exact Wall-Clock Durations

Traces span multiple clocks and threads; functional tests should assert span names, parents/links, and key attributes rather than demanding an exact 5 ms duration. Latency/performance belongs in a dedicated suite.

## 42. JUnit 5: Testing MDC Cleanup After an Exception

A small unit test verifying a business method restores MDC in `finally`; no log backend is required to prove cleanup:

```java
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

import static org.junit.jupiter.api.Assertions.*;

class MdcCleanupTest {

    private static void failingHandler(String requestId) {
        String previous = MDC.get("request_id");
        try {
            MDC.put("request_id", requestId);
            assertEquals(
                requestId,
                MDC.get("request_id")
            );
            throw new IllegalStateException("simulated failure");
        } finally {
            if (previous == null) {
                MDC.remove("request_id");
            } else {
                MDC.put("request_id", previous);
            }
        }
    }

    @Test
    void restoresContextWhenHandlerThrows() {
        String before = MDC.get("request_id");
        try {
            assertThrows(
                IllegalStateException.class,
                () -> failingHandler("req-test-001")
            );
            assertEquals(before, MDC.get("request_id"));
        } finally {
            if (before == null) {
                MDC.remove("request_id");
            } else {
                MDC.put("request_id", before);
            }
        }
    }
}
```

### 42.1. What Does This Test Prove?

On the test thread, `failingHandler` restores the previous MDC value after an exception, preventing same-thread leaks.

### 42.2. What Does It Not Prove?

- That the JSON encoder actually outputs `request_id` as a field.
- That the HTTP filter is registered and invoked properly.
- That MDC propagates across a thread pool.
- That OTel `trace_id` matches the active span.
- That the collector receives events.
- That no PII leaks into logged payloads.
- That no context leaks during async framework dispatch.

Those behaviors require dedicated integration tests.

### 42.3. Testing JSON Logs

Configure a test logging appender to capture structured events and assert `event.name`, `request_id`, `trace_id`, and field types. Avoid matching the whole log line with regex when your goal is schema field validation.

## 43. Testing OpenTelemetry Span Context and Exporters

Use an OpenTelemetry SDK test/in-memory exporter (per version) to verify manual spans without network calls.

### 43.1. What to Assert

- Tracer creates a span named `inventory.reserve`.
- Span has `SpanKind.INTERNAL`.
- Span belongs to the expected parent trace context.
- Attribute `app.operation.kind` is accurate.
- Expected business rejections are not marked as infrastructure errors.
- Real exceptions are recorded per policy and the span ends.
- No raw order IDs, passwords, or PII appear in attributes.
- Child DB spans (if provided by instrumentation) have the right parent/causal link.

### 43.2. What Not to Assert

- A hard-coded `trace_id` generated randomly by the SDK.
- Exact nanosecond durations.
- Every library call emitting exactly one span across agent versions.
- Every sampled trace appearing in the production backend.
- Byte-for-byte identical serialized stack traces across versions.

### 43.3. Testing Real Configuration

An in-memory exporter test does not exercise Collector OTLP endpoints, TLS, queue overload, backend RBAC, or production sampling. Run integration/staging smoke tests against the real pipeline.

### 43.4. Testing gRPC

Many Java gRPC integrations rely on metadata interceptors; test unary and streaming RPCs, error paths, deadlines, and cancellations. When streaming RPCs carry multiple business messages on one stream, do not assume each message gets a new request ID/trace automatically—define context scope explicitly.

## 44. Runbook for Investigating NoSQL Access Failures

A runbook needs concrete steps so responders never have to guess during an incident.

### Step 1 — Locate the Request

Obtain at least one of:

- Request ID from the response.
- Correlation/operation ID.
- Event ID.
- Trace ID.
- Time window + service + authorized tenant scope.
- Order/listing reference per security procedure.

### Step 2 — Confirm Impact

Use metrics to determine:

- Which route/service shows elevated errors or latency.
- When it started.
- Which deployment version is running.
- Which region/tenant tier is impacted.
- Whether it affects one shard/partition or the whole system.
- Whether any ongoing data consistency violation exists.

### Step 3 — Open Traces If Available

Inspect the critical path:

- Gateway/HTTP routing.
- Java service internal spans.
- DB command spans.
- External HTTP/gRPC calls.
- Broker publish.
- Async consumer spans/links.

Separate direct call duration from queue or CDC wait time.

### Step 4 — Query Structured Logs

Filter by trace/request ID and inspect:

- `event.name`.
- `error.type` and code.
- Retry attempts.
- Pool wait.
- Unknown transaction outcomes.
- Operation ID.
- Source/target version.
- Consumer offset.
- Service version.

### Step 5 — Inspect DB/Service-Side Metrics

**MongoDB:** query plans, indexes, server selection, pool wait, replica/primary health.

**DynamoDB:** throttling, conditional failures, SDK retries, capacity/hot partition metrics.

**Cassandra:** coordinator/consistency timeouts, partition/query shapes, tombstones/compaction, driver attempts.

**Redis:** hit ratio, connection counts/pool, memory/evictions, slow commands, hot keys, stream pending counts.

### Step 6 — Prove Business Outcome

Query the authoritative state/ledger by operation ID. If outcome is `UNKNOWN`, never issue a new command under a different ID until reconciliation determines the next step.

### Step 7 — Verify Downstream

If the API write succeeded yet the read model is stale, check the outbox, broker, CDC source positions, DLQ, target versions, and cache.

### Step 8 — Mitigation Actions

Options include:

- Capping retries.
- Scaling consumers when backlog is the real bottleneck.
- Throttling noisy clients/tenants per policy.
- Rolling back a regressing deployment.
- Fixing indexes/query shapes after verification.
- Switching reads to an authoritative fallback if permitted.
- Quarantining poison events and running rebuild/reconciliation.

Never weaken consistency or durability arbitrarily just to make latency graphs look prettier.

### Step 9 — Postmortem

Record incident timeline, root cause/evidence, blast radius, business data correctness, telemetry gaps, and preventive actions. Never write just "restarted the DB".

## 45. Common Anti-Patterns

| Anti-pattern | Risk | Right approach |
|---|---|---|
| Each service mints its own correlation ID without forwarding | Cannot stitch requests | Standardize cross-boundary propagation |
| Using trace ID as idempotency key | Retries create duplicate effects | Stable business operation ID |
| Using request ID as order ID | Conflates identities | Separate resource vs. attempt |
| Copying client headers straight to MDC unvalidated | Log injection/PII/oversized fields | Trust policy, length/allowlist |
| Treating `traceparent` as authentication proof | Security flaw | Trace context grants no authority |
| Single trace for a multi-day workflow | Oversized trace/retention expiry | Business correlation + span links |
| Logging unstructured plain text | Brittle regexes | JSON structured logs |
| Wrapping key-values inside a plain message string | Cannot filter fields directly | Structured encoder/attributes |
| One service uses `rid`, another `requestId` | Fragmented queries | Canonical schema |
| Every layer logs `ERROR` + stack trace | Noise/storage explosion | Log at responsible boundary |
| Logging every cache miss as `ERROR` | False alarms | Metrics/sampled DEBUG policy |
| Failing to clear MDC on thread pools | Cross-user context leakage | `finally`/snapshot restoration |
| Using MDC instead of tracing context | No span graph | OTel context + propagation |
| Assuming MDC crosses Reactor automatically | Lost context | Reactive instrumentation/Context |
| Manually injecting Kafka headers alongside agent | Duplicate/conflicting headers | One instrumentation policy |
| Kafka consumer treats trace ID as event ID | Broken deduplication | Stable event ID |
| Dropping source correlation in outbox | Hard async linking | Store event/operation ID |
| Demanding original HTTP trace on CDC mutations | Unrealistic | New span + source position |
| Measuring only consumer processing span | Hides queue lag | Commit → visible freshness metrics |
| Logging full MongoDB commands | Exposes customer data | Query shape/operation |
| Logging DynamoDB `PutItem` payloads | PII leak | Redact attributes |
| Logging Redis keys containing tokens | Secret leak | Key category/HMAC policy |
| Assuming slow client DB span = slow server query | Wrong boundary | Driver pool/server metrics |
| Assuming HTTP error = business operation failed | Unknown commits | Ledger/reconciliation |
| Using sampled traces as exact request counts | Skewed SLOs | Independent metric instrumentation |
| Adding `orderId` to Prometheus labels | Cardinality explosion | Low-cardinality dimensions |
| Raw URLs with IDs as route labels | Cardinality/PII | Route templates |
| Down collector blocks writes forever | Reliability coupling | Bounded async exporters |
| Using logs as an audit ledger | Sampling/drops, mutable | Dedicated audit persistence |
| Never testing exporter/collector | Local spans exist, backend empty | Pipeline smoke tests |
| Never testing redaction | PII enters telemetry | Security-focused tests |
| Keeping debug logs indefinitely | Cost/compliance | Sampling/retention |
| Investigating only traces while ignoring source data | Wrong conclusions | Authoritative validation |

## 46. Hands-On Exercises

### Exercise 1 — Distinguishing Identifiers

An order-creation request has `requestId=req-01`, `traceId=T1`, `operationId=OP42`, and `orderId=O42`.

**Task:** explain why a client retry needs a new request ID and trace ID while keeping the same operation ID.

### Exercise 2 — Span Diagram

Draw a trace for Gateway → Order Service → Inventory Service → DynamoDB, with a parallel MongoDB read.

**Task:** show parent–child spans and explain why the sum of child durations can exceed the parent duration.

### Exercise 3 — W3C `traceparent`

Given header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

**Task:** identify version, trace ID, parent ID, and flags; check whether an all-zero value is valid.

### Exercise 4 — Trust Boundary

A client sends a 1 MB `X-Request-ID` containing control characters.

**Task:** design validation, limits, fresh ID generation, and demonstrate prevention of log injection.

### Exercise 5 — Structured Log

Convert:

```text
WARN insert MongoDB failed after 750ms at attempt 3
```

into a JSON event containing timestamp, service, operation, duration, retry count, error type, and trace ID.

### Exercise 6 — Log Taxonomy

How do `OUT_OF_STOCK`, `DYNAMODB_THROTTLED`, `NETWORK_TIMEOUT`, and `AUTH_DENIED` differ?

**Task:** choose severity, retry, and reporting contracts for each.

### Exercise 7 — MDC Leak

A servlet thread handles user A and then user B. Request A throws an exception before `MDC.remove`.

**Task:** describe the consequence and write a `finally` block restoring context.

### Exercise 8 — Executor Context

`CompletableFuture.supplyAsync` calls a repository on a thread pool.

**Task:** capture and restore MDC/OTel context, and test two concurrent requests without mixing IDs.

### Exercise 9 — Reactor

A WebFlux request passes through `publishOn` and `subscribeOn` and logs at the final stage.

**Task:** explain why thread-local MDC is insufficient and outline a Reactor propagation solution.

### Exercise 10 — OTel Span

Create an application span `order.validate` with attribute `app.operation.kind`, record exceptions, and end the span.

**Task:** avoid capturing raw bodies/payment data; distinguish validation rejections from infrastructure errors.

### Exercise 11 — Parent or Link?

A batch worker reads 100 events from 20 producers.

**Task:** analyze when to use span links instead of picking one producer as parent.

### Exercise 12 — Kafka Headers

A Kafka record carries `eventId=E42` and `traceparent`.

**Task:** show producer injection, consumer extraction, and explain why trace ID cannot be used for deduplication.

### Exercise 13 — Outbox

The HTTP request finishes at 10:00, and the outbox publisher emits the event at 10:10.

**Task:** preserve correlation without keeping the HTTP span open for 10 minutes.

### Exercise 14 — CDC Missing Trace

A MongoDB change stream delivers `updateDescription` and a resume token, but no request ID.

**Task:** design a new trace for the projector, attach source position/event ID, and state the limits of linking back to the original HTTP call.

### Exercise 15 — Unknown Commit

MongoDB commits the order, then the ACK is lost and the client times out.

**Task:** what outcome should structured logs and traces record? How is the authoritative ledger used to resolve the result?

### Exercise 16 — MongoDB Latency

A trace reports `find` took 800 ms, yet the DB server profiler shows 20 ms.

**Task:** propose hypotheses covering pool wait, network, server selection, and driver retries, and list metrics to check.

### Exercise 17 — DynamoDB Conflict

`TransactWriteItems` returns a conditional check failure due to insufficient inventory.

**Task:** distinguish business rejection from service outage/throttling and design metric labels.

### Exercise 18 — Cassandra Tracing

A CQL request is slow and the driver triggers speculative executions.

**Task:** separate logical requests from physical attempts, and inspect consistency/coordinator and query shape.

### Exercise 19 — Redis Key Privacy

Cache keys contain emails and access tokens.

**Task:** redesign key formatting and telemetry redaction, and explain why hashing alone does not provide anonymization.

### Exercise 20 — Slow p99

HTTP p99 climbs; OTel traces show 1.8 s pool wait and 50 ms query execution.

**Task:** why isn't adding a DB index the first move? What should be measured on the Java pool?

### Exercise 21 — Delete Propagation

A deleted listing still appears in search.

**Task:** map the timeline across source commit, CDC, broker, projector, search refresh, and cache; identify IDs/metrics to inspect at each hop.

### Exercise 22 — Sampling

A system handles 10,000 requests/s with 20 spans/request and 2% head sampling.

**Task:** compute nominal spans before and after sampling, and explain why request-count metrics must not rely on sampled spans.

### Exercise 23 — Metric Cardinality

A team adds `order_id` to labels on `db_request_latency`.

**Task:** analyze the resulting cardinality explosion and replace it with `operation_kind`, `outcome`, and `region`.

### Exercise 24 — Security

The OTel agent captures HTTP headers, raw DB queries, and baggage by default.

**Task:** define an allowlist/redaction policy and verify collectors, exporters, and trace UIs do not leak secrets.

### Exercise 25 — Collector Unavailable

The collector loses network connectivity for 20 minutes.

**Task:** should transaction processing continue? How should telemetry queues, drop policies, audit requirements, and health alerts behave?

### Exercise 26 — E2E Trace Propagation

Write an integration test for Gateway → Order → Kafka → Projector.

**Task:** assert trace relationships/links, stable event ID, identical business correlation, and zero duplicate side effects on redelivery.

### Exercise 27 — Multi-Trace Incident

A customer submits the same logical command three times over flaky Wi-Fi, producing three request IDs and three trace IDs.

**Task:** use the operation ID to group them and verify at most one DB write commits per semantics.

### Exercise 28 — Complete Runbook

A Java product using MongoDB, Redis, Kafka, and OpenSearch suffers high p99 and stale read-model data.

**Task:** write a runbook following metrics → traces → logs → authoritative source → CDC/broker → target, including privacy policy and recovery steps.

## 47. Checklist for Identifiers, Logging, and Tracing

### Identifiers

- [ ] Distinguished request ID, correlation ID, trace ID, and operation ID?
- [ ] Business idempotency key stable across retries?
- [ ] Event ID stable across redelivery/replay?
- [ ] Aggregate ID/version given clear semantics?
- [ ] Client-supplied headers validated against a trust boundary?
- [ ] Trace/correlation IDs never used for authorization?
- [ ] API responses include request ID per support contract?

### Structured Logging

- [ ] Logs include UTC timestamps and clear service/version/env?
- [ ] Canonical field names and types enforced?
- [ ] Stable `event.name` used?
- [ ] `trace_id`/`span_id` attached whenever context exists?
- [ ] Request/operation/event IDs logged at appropriate scope?
- [ ] ERROR/WARN/business outcomes classified accurately?
- [ ] Error code/driver label, attempt count, and outcome recorded?
- [ ] True JSON encoder configured rather than "JSON inside message"?
- [ ] MDC cleaned up in `finally`?
- [ ] Same exception not logged as `ERROR` at every layer?
- [ ] Enough metadata captured to diagnose unknown commits and retries?

### Propagation

- [ ] W3C `traceparent`/`tracestate` compliant with library/contract?
- [ ] HTTP/gRPC clients and servers propagate context properly?
- [ ] Async executors capture and restore context?
- [ ] Reactor/WebFlux not blindly relying on thread-local MDC?
- [ ] Kafka headers carry trace context where needed?
- [ ] Outbox preserves business correlation and event ID?
- [ ] CDC/projectors start fresh traces when no upstream exists?
- [ ] Parent–child vs. span links applied consistently per policy?
- [ ] Baggage governed by allowlist and free of PII?
- [ ] No duplicate manual and agent instrumentation?

### NoSQL Diagnostics

- [ ] MongoDB command metrics separate pool wait, query execution, and server selection?
- [ ] DynamoDB conditional conflicts separated from throttling?
- [ ] Cassandra tracing accounts for consistency, coordinator, and retries?
- [ ] Redis logs exclude raw tokens and sensitive cache keys?
- [ ] Query shape/fingerprint logged safely?
- [ ] DB command spans interpreted at the client-side latency boundary?
- [ ] Unknown timeout outcomes reconciled at the authoritative source?
- [ ] CDC/outbox/consumer lag and source positions measured?
- [ ] Delete/tombstone/replay correctness covered by diagnostics?

### Privacy and Cost

- [ ] No secrets, auth tokens, full PII, or raw payment payloads?
- [ ] Redaction applied in the application before reaching the collector?
- [ ] Metric labels avoid high-cardinality user/order IDs?
- [ ] Sampling, rate limits, and retention policies configured?
- [ ] Audit trail separated from sampled operational logs?
- [ ] RBAC/tenant isolation enforced on log/trace backends?
- [ ] Deletion/retention policies cover telemetry archives?
- [ ] Collector/exporter drops and failures monitored?
- [ ] Telemetry pipeline never blocks business transactions indefinitely?

### Testing and Operations

- [ ] HTTP request ID generation and invalid-header tests in place?
- [ ] MDC cleanup tested on exception paths?
- [ ] Context propagation tested across executors and reactive operators?
- [ ] Kafka producer/consumer propagation tested?
- [ ] Batch span links and retry trace differences tested?
- [ ] Redaction and absence of PII tested?
- [ ] JSON field types and backend parsing tested?
- [ ] Exporter/collector pipeline smoke-tested in staging?
- [ ] Correlation coverage and trace drop rates monitored?
- [ ] Dashboards cover NoSQL p99, retries, pool wait, throttling, and lag?
- [ ] Runbooks cover timeouts, unknown commits, and stale projections?
- [ ] Business invariants verified at the source during incidents?

## 48. References

The following resources help verify APIs, semantic conventions, and configuration **for the exact versions** you run:

- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — format and propagation of `traceparent`/`tracestate`.
- [W3C Baggage](https://www.w3.org/TR/baggage/) — passing context properties and limits.
- [OpenTelemetry Concepts](https://opentelemetry.io/docs/concepts/) — logs, metrics, traces, spans, and contexts.
- [OpenTelemetry Java](https://opentelemetry.io/docs/languages/java/) — Java SDK/API and instrumentation.
- [OpenTelemetry Java Instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/) — Java agent and auto-instrumentation.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — parent/context across boundaries.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — names/attributes for HTTP, DB, messaging, and resources.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/) — receivers/processors/exporters, sampling, and operations.
- [OpenTelemetry Specification — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — `Tracer`/`Span`/`SpanContext`.
- [OpenTelemetry Specification — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/) — structured log fields and trace correlation.
- [SLF4J Manual](https://www.slf4j.org/manual.html) — logging API and fluent key-value API.
- [SLF4J MDC](https://www.slf4j.org/api/org/slf4j/MDC.html) — Mapped Diagnostic Context.
- [Logback Documentation](https://logback.qos.ch/documentation.html) — logging backend configuration.
- [Spring Framework OncePerRequestFilter](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html) — Servlet filter lifecycle.
- [Project Reactor Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html) — context in reactive pipelines.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — producer/consumer records, headers, partitions, and delivery.
- [MongoDB Java Driver Monitoring](https://www.mongodb.com/docs/drivers/java/sync/current/monitoring/) — command/cluster/pool monitoring by driver version.
- [MongoDB Database Profiler](https://www.mongodb.com/docs/manual/tutorial/manage-the-database-profiler/) — server-side profiling, overhead, and security notes.
- [Amazon DynamoDB Monitoring](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/monitoring.html) — CloudWatch metrics and diagnostics.
- [AWS SDK for Java 2.x](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/home.html) — retries, interceptors, and client lifecycle.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL, tracing, consistency, and metrics.
- [Redis Monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) — latency diagnosis, slow commands, and operations.
- [Google SRE Books](https://sre.google/books/) — SLOs, incident response, and monitoring principles.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — distributed systems, consistency, and failure scenarios.

No single standard guarantees that every OTel agent, database client, and broker emits the exact same attribute set or always preserves an unbroken trace. Verify the **exact versions, instrumentation configuration, trust boundaries, and export pipeline** of your live system.

## 49. Conclusion

In a multi-service NoSQL system, a failure rarely fits inside a single log line or a single service. A write operation can traverse the gateway, a Java service, a connection pool, the database, an event broker, a CDC projector, and a cache. Without end-to-end identifiers and propagated context, each component tells a disconnected story.

Three foundational layers must work together:

1. **Semantic identifiers:** request ID for an attempt; trace/span IDs for the execution graph; correlation ID for workflows; event ID for a logical event; stable operation ID for business idempotency. Never mix their roles.
2. **Structured logs:** timestamp, service, event name, trace/request/operation IDs, operation type, error classification, retry attempt, and outcome. Log enough to investigate without dumping PII, secrets, or raw NoSQL command payloads.
3. **Cross-component tracing:** use W3C Trace Context and OpenTelemetry context propagation across HTTP/gRPC, thread pools, Reactor, and message brokers; choose parent–child spans or span links appropriately for asynchronous work.

A well-instrumented system also distinguishes **client latency from DB server time**, **business conflicts from infrastructure errors**, **unknown outcomes from failed operations**, **queue delay from consumer execution time**, and **trace sampling from full-traffic metrics**. It pairs these with collectors, retention, sampling, RBAC, cardinality controls, tests, and incident runbooks so observability data is genuinely actionable.

Above all, **telemetry never replaces correctness safeguards**: a trace does not make a transaction atomic, a "commit attempted" log does not prove a write succeeded, a correlation ID does not enforce idempotency, and a missing span does not prove an event went unprocessed.

A practical question to evaluate any design is:

> **When a customer says "I clicked pay, got a timeout, and then saw two notifications", can on-call engineers go from the request ID to both attempts, recognize the same logical operation, check the real commit in NoSQL, locate which event was published and consumed, pinpoint where the duplicate occurred, and do all of that without exposing sensitive customer data?**

If you can answer that with structured data, intact tracing context, and an executable runbook, your system has a solid foundation for **observability and diagnosis**—rather than merely collecting more logs.




