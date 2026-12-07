# Trace ID, Span ID, and Business Identifiers Serve Different Purposes

When investigating a Java/Spring Boot request spanning multiple services, operations teams typically need three kinds of identifiers: **Trace ID**, **Span ID**, and **business identifiers** such as `order.id`, `payment.id`, or `customer.reference`. They may appear together in trace attributes, logs, and message metadata, yet they represent distinct concepts.

Trace ID groups all spans belonging to a single distributed trace. Span ID identifies a specific operation within that trace and is used to represent parent/child relationships. Business identifiers identify domain objects or transactions, can outlive a single trace, and are used inside business systems. Never use these ID types interchangeably: each has its own lifecycle, uniqueness scope, semantics, and security requirements.

## 1. Distinguishing the Three Types of IDs

| Identifier | Represents | Scope | Typical lifecycle | Example |
|---|---|---|---|---|
| Trace ID | A distributed execution being observed | One trace across multiple processes/services | From root span until trace completion | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Span ID | A specific operation or unit of work in a trace | One specific span within a trace | From span start until span end | `00f067aa0ba902b7` |
| Business ID | A domain object or transaction | Defined by the business data model | Can persist across multiple requests, traces, and days/months | `order.id=ORD-84219` |

Trace ID and Span ID belong to the OpenTelemetry tracing model. Business ID belongs to the application's data contract. For instance, an order may be created in trace T1, updated in trace T2, paid in trace T3, and shipped in trace T4; `order.id` still refers to the same order while Trace ID changes with each observed execution.

```mermaid
flowchart TD
    O[Order ORD-84219] --> T1[Trace T1: create order]
    O --> T2[Trace T2: payment]
    O --> T3[Trace T3: shipment]
    T1 --> S11[Span: POST /orders]
    T1 --> S12[Span: INSERT order]
    T2 --> S21[Span: POST /payments]
    T2 --> S22[Span: authorize payment]
    T3 --> S31[Span: dispatch shipment]
```

One business ID can link to many traces. Conversely, one trace can contain multiple business IDs if a single request processes multiple orders, payments, or related entities.

## 2. What Is a Trace ID?

A Trace ID identifies a trace, meaning a causally related collection of spans within an execution flow. According to W3C Trace Context, a Trace ID is 16 bytes long, typically represented as 32 lowercase hexadecimal characters. An all-zero value is invalid.

A Trace ID is generated when a new trace starts, usually at the root span. Downstream services continue using the same Trace ID when extracting context from a request or message. Thus, when viewing a trace in a backend, Trace ID is the key used to query all spans belonging to that trace.

A Trace ID is not:

- A user, order, payment, or session ID.
- A database primary key.
- An authentication token or proof of a trusted sender.
- A guarantee that the trace will be stored in the backend; sampling or export failures can prevent a full trace from appearing.

Trace IDs are typically random with low collision probability, yet they should not be used as long-lived business identifiers or security mechanisms.

## 3. What Is a Span ID?

A Span ID identifies a specific span. According to W3C Trace Context, a Span ID is 8 bytes long, typically represented as 16 lowercase hexadecimal characters; an all-zero value is invalid.

A trace usually contains multiple spans:

- A server span represents an incoming request to a service.
- A client span represents an outbound call to another service.
- An internal span represents an observable internal operation.
- Producer/consumer spans represent sending/receiving a message.

Each span within the same trace has its own Span ID. Child spans record their relationship to a parent span via parent span ID. Span ID answers "which operation was slow or failed?" whereas Trace ID answers "which operations belong to the same flow?"

Span ID must not be used as an order or transaction ID. One business operation can produce multiple spans; a single span can also process multiple business entities.

## 4. Parent/Child Relationships Between Spans

Suppose a request enters `checkout-api`, calls `payment-api`, and then queries a database. The trace may contain:

| Service | Span | Trace ID | Span ID | Parent Span ID |
|---|---|---|---|---|
| `checkout-api` | `POST /orders` | T | A1 | None (root) |
| `checkout-api` | `POST payment-api` | T | A2 | A1 |
| `payment-api` | `POST /payments` | T | B1 | A2 |
| `payment-api` | `SELECT payment` | T | B2 | B1 |

Trace ID `T` stays constant across the trace; Span ID changes per operation. Parent Span ID indicates which operation established the context for the next operation.

```mermaid
flowchart TD
    A[checkout-api<br/>POST /orders<br/>Trace T, Span A1] --> B[checkout-api<br/>HTTP client<br/>Trace T, Span A2]
    B --> C[payment-api<br/>POST /payments<br/>Trace T, Span B1]
    C --> D[payment-api<br/>JDBC SELECT<br/>Trace T, Span B2]
```

If a service creates a new span manually without using the current context, the trace can split into two independent traces. If the parent is set incorrectly, the trace may contain all spans, yet the tree structure will misrepresent the execution flow.

## 5. `traceparent` Propagates Trace ID and Span ID Over HTTP

W3C Trace Context defines the `traceparent` header to propagate tracing context across processes. Common format:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Its parts in order are:

| Part | Meaning | Length |
|---|---|---|
| `00` | Header version | 2 hex characters |
| `4bf92f3577b34da6a3ce929d0e0e4736` | Trace ID | 32 hex characters |
| `00f067aa0ba902b7` | Parent ID of the outbound request, which is the sender's current Span ID | 16 hex characters |
| `01` | Trace flags; the sampled bit is represented in this byte | 2 hex characters |

When `checkout-api` sends a request to `payment-api`, the propagator injects `traceparent` with the current Trace ID and the Span ID of `checkout-api`'s client span. `payment-api` extracts the header and creates a new server span: Trace ID stays the same, a new Span ID is generated, and the parent span ID is the Span ID passed by the sender.

`tracestate` is an optional header carrying vendor-specific information per W3C Trace Context. It does not replace Trace ID or Span ID. Baggage is a separate context propagation mechanism for passing application-chosen key-value pairs; baggage should not be used as a store for secrets or business objects.

## 6. Business IDs Carry Domain Meaning

Business IDs are identifiers used by business systems to locate or update entities. Examples:

- `order.id`: an order.
- `payment.id`: a payment transaction.
- `shipment.id`: a shipment batch.
- `customer.reference`: an approved customer reference for observability.
- `request.id`: a request identifier generated by a gateway or application.
- `correlation.id`: an organization-defined correlation code for a workflow or event.

A business ID may be a UUID, an auto-incrementing number, a prefixed code, or a value issued by an external system. There is no universal length rule like Trace ID/Span ID; semantics are defined by the domain.

`request.id` and `correlation.id` do not automatically become a Trace ID either. One request may span multiple traces due to retries, fan-out, or async continuations. One correlation ID may link multiple requests across a workflow. If a system chooses to reuse the same value for two purposes, the contract must be clearly specified without blurring the distinction between the two concepts.

## 7. Where Should Business IDs Appear in OpenTelemetry?

When permitted and genuinely useful, business IDs can be added as span attributes or log attributes. They provide domain context alongside Trace ID/Span ID.

Example in Java:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public void authorizeOrder(String orderId) {
    Span span = tracer.spanBuilder("payment.authorize")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("order.id", orderId);
        span.setAttribute("payment.operation", "authorize");
        performAuthorization(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        throw exception;
    } finally {
        span.end();
    }
}
```

Here:

- `trace_id` and `span_id` come from the OpenTelemetry-managed `SpanContext`.
- `order.id` is an application-defined business attribute.
- `payment.operation` describes the operation.
- The span name `payment.authorize` describes the operation type and contains no dynamic order ID.

The attribute name `order.id` in the example is application-defined. Use official semantic conventions whenever an applicable convention exists; do not present custom names as OpenTelemetry standards.

## 8. Correlating Logs with Trace ID and Span ID

Logs typically need two layers of context:

1. Trace ID/Span ID to pivot from a log to a trace and identify the operation that emitted the log.
2. Business IDs to find logs related to an order, payment, or workflow.

The OpenTelemetry Logs Data Model defines dedicated fields `TraceId`, `SpanId`, and `TraceFlags`. When a log is emitted within the active span's context and the logging integration preserves that context, the log record can be linked to the corresponding span.

Example using the OpenTelemetry Logs API:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.context.Context;

logger.logRecordBuilder()
        .setContext(Context.current())
        .setSeverity(Severity.INFO)
        .setBody("Order authorization completed")
        .setAttribute(AttributeKey.stringKey("order.id"), orderId)
        .emit();
```

`setContext(Context.current())` binds the log record to the current context so the SDK can extract trace/span context. `order.id` remains a separate business attribute. Logging bridge/appender setup and Logs API export depend on the SDK/starter/agent in use.

When emitting JSON logs via SLF4J/Logback, `trace_id`, `span_id`, and `order.id` can be emitted as separate fields. Avoid concatenating everything into a single message string if the backend needs field-level filtering. Verify that MDC instrumentation or the appender actually injects trace context; do not assume every logging framework adds these fields automatically.

## 9. Metrics Should Use Exemplars Instead of Dynamic ID Labels

Metrics aggregate trends and measurements at scale. Putting Trace ID, Span ID, order ID, customer ID, or request ID into metric attributes creates a new time series per value. Cardinality grows rapidly, increasing memory, indexing, and query costs.

Appropriate metric example:

```text
http.server.request.duration{
  http.request.method="POST",
  http.route="/orders",
  http.response.status_code="500"
}
```

Inappropriate example:

```text
http.server.request.duration{
  order.id="ORD-84219",
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736",
  customer.id="C-10928"
}
```

To jump from an anomalous metric point to a sample trace, an **exemplar** can store a link to trace/span context without turning Trace ID into a standard metric label. Exemplar collection and display depend on the SDK, metric reader, exporter, and backend. An exemplar does not store every request; it is a sampled link for deep investigation.

## 10. Identifiers in Asynchronous Processing and Message Brokers

When a service sends a message, two distinct groups of information must be transmitted:

- Trace context (`traceparent`, optionally accompanied by `tracestate`) to connect observability context.
- Business IDs such as `order.id` so the consumer knows which business entity the message concerns.

Example message headers/body:

```json
{
  "headers": {
    "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
  },
  "body": {
    "event_type": "OrderCreated",
    "order_id": "ORD-84219"
  }
}
```

The consumer extracts trace context and creates a span for receiving/processing the message. `order_id` is still read per the business schema and can be added to span/log attributes if permitted by policy. Never replace `traceparent` with `order_id` in message headers.

For a message processed after a long delay, trace relationships can be modeled using parent-child or span links depending on the causal model. When a consumer processes a batch of messages from multiple traces, span links are usually more appropriate than forcing them all under a single parent. Business IDs identify the entity; span links describe relationships between observed activities.

## 11. Correlation ID and Trace ID: When Do You Need Both?

Some organizations already had `correlation_id` before adopting distributed tracing. It does not necessarily have to be removed. The two ID types can serve different queries:

| Question | Appropriate ID |
|---|---|
| All spans belonging to a single distributed execution? | Trace ID |
| Which span represents the call to the payment service? | Span ID |
| Find every processing step for an order over several days? | `order.id` |
| Find requests belonging to the same business-defined workflow? | `correlation.id` |
| Find a request passing through a gateway when the trace was not exported? | `request.id` if provided by the system contract |

If `correlation.id` simply duplicates Trace ID, it can create ambiguity and leave operators unsure which field is the canonical source. Document the purpose of each field clearly in log, event, and API schemas.

## 12. Do Not Use Business IDs in Span Names

Span names should describe the operation type and stay stable, for example:

- `POST /orders`
- `payment.authorize`
- `inventory.reserve`
- `SELECT orders`

Avoid names like `payment.authorize.ORD-84219` or `order.process.C-10928`. Dynamic span names hinder trace grouping and inflate the number of distinct names in backend UIs. Keep operation names stable and place necessary IDs in controlled attributes.

Do not place personal IDs or business IDs into metric labels solely to look up a transaction. Use logs/traces for per-entity investigation; keep metrics to bounded-value dimensions.

## 13. Security and Privacy Rules

Trace IDs and Span IDs are typically random technical identifiers, yet they can still be used to correlate activity. Business IDs can directly expose personal data or enable data access if leaked. Apply appropriate policies:

- Do not use Trace ID/Span ID as credentials or authorization tokens.
- Do not record passwords, access tokens, session cookies, or secrets in attributes.
- Evaluate whether `customer.id`, email, phone, or account references are permitted in telemetry.
- When customer linkage is required, consider pseudonymous identifiers per policy; hashing alone does not automatically anonymize data.
- Restrict access to trace/log backends and set retention according to purpose.
- Do not put business IDs into baggage unless cross-service propagation is needed.
- Do not expose predictable IDs externally without proper controls and clear intent.

Trace ID is not a secret, yet it should not be treated as an arbitrary public value in URLs or broadly shared documents if the trace backend holds sensitive information. Anyone holding a Trace ID could query data if the backend lacks proper access controls.

## 14. Checking Links Between Logs, Traces, and Business Data

A solid investigation workflow works in both directions:

**From trace to business entity:**

1. Find the Trace ID from a request, alert, or log.
2. Open the trace and identify the failing/slow span using Span ID.
3. Inspect permitted span attributes such as `order.id` or `payment.id`.
4. Use the business ID to query audit/event/database records subject to access permissions.

**From business entity to trace:**

1. Search for `order.id` in logs or audit events.
2. Read the Trace ID from a correlated log record.
3. Open the trace to inspect the request and downstream calls.
4. Use the Span ID to pinpoint the specific failing operation.

Trace sampling, retention, and export failures can prevent finding a trace even when logs contain the business ID. Therefore, critical business audit trails should not depend solely on the trace backend; use business/audit systems with appropriate durability.

## 15. End-to-End Example: An Order Across Three Services

Suppose a customer creates order `ORD-84219`:

1. `checkout-api` receives `POST /orders`, creating a root/server span with Trace ID `T` and Span ID `A1`.
2. The application sets `order.id=ORD-84219` in span attributes/log context.
3. `checkout-api` calls `payment-api`; client span `A2` uses Trace ID `T` with parent `A1`.
4. `payment-api` extracts `traceparent` and creates server span `B1` with Trace ID `T` and parent `A2`.
5. `payment-api` creates internal span `B2` to authorize; the business ID remains `ORD-84219` or `payment.id` once issued.
6. `checkout-api` publishes `OrderCreated`, injects trace context into the message header, and includes `order_id` in the payload per schema.
7. `fulfillment-worker` extracts trace context or creates a linked span, processes the message, and records `order.id` in log/trace attributes per policy.
8. Logs carry the Trace ID/Span ID matching the active span along with the business ID so all processing steps for the order can be found.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as checkout-api
    participant P as payment-api
    participant K as Message broker
    participant F as fulfillment-worker
    C->>O: POST /orders
    Note over O: Trace T / Span A1<br/>order.id=ORD-84219
    O->>P: POST /payments + traceparent(parent=A2)
    Note over P: Trace T / Span B1<br/>payment.id=PAY-551
    P-->>O: Payment authorized
    O->>K: OrderCreated + trace context + order_id
    K->>F: Deliver message
    Note over F: Continue/link trace context<br/>order.id=ORD-84219
```

In this example, Trace ID supports investigating one distributed execution; Span ID identifies each operation; `order.id` and `payment.id` link activity to business entities. None of these replaces the others.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using order ID as Trace ID | An order spanning multiple requests produces invalid traces or improper merges | Let the tracing SDK generate Trace ID; record `order.id` as an attribute |
| Using Trace ID as database primary key | Observability ID depends on sampling/trace lifecycle and does not represent the entity | Use a separate business primary key |
| Using Span ID to search for an entire request | Only finds a single operation, missing sibling/child spans | Use Trace ID to open the full trace |
| Each service generates a new Trace ID | Distributed trace is fragmented | Propagate `traceparent` and extract context properly |
| Using correlation ID as Trace ID without a contract | Confusion between a workflow and a single execution | Name fields clearly and document the purpose of each ID |
| Embedding IDs in span names | High span-name cardinality and hard-to-group traces | Use stable operation names and place permitted IDs in attributes |
| Putting trace/business IDs into metric labels | Cardinality explosion and higher costs | Use exemplars and logs/traces for detailed investigation |
| Logging business ID without trace context | Difficult to pivot from logs to traces | Attach current context to log records and verify logging integration |
| Passing business IDs in baggage | Propagates data more broadly than necessary | Keep baggage minimal and free of PII/secrets |
| Treating Trace ID as authentication proof | Can lead to authorization vulnerabilities | Enforce independent authentication/authorization |

## Correlation Design Checklist

- [ ] Use Trace ID to group spans of a single distributed trace.
- [ ] Use Span ID to identify individual operations and parent/child relationships.
- [ ] Use business IDs to identify domain entities/transactions.
- [ ] Propagate `traceparent` over HTTP and message headers.
- [ ] Keep business IDs in business payloads/schemas and add them to telemetry only when needed and permitted.
- [ ] Keep span names stable; never embed dynamic IDs in span names.
- [ ] Link logs with current trace/span context and keep business IDs in separate fields.
- [ ] Use exemplars instead of Trace ID/Span ID as metric dimensions.
- [ ] Use span links when async/batch relationships do not fit simple parent-child trees.
- [ ] Never use trace context as credentials or a replacement for authorization.
- [ ] Govern PII, baggage, retention, and telemetry access permissions.
- [ ] Maintain an independent business audit trail when complete history is required across sampling or outages.

Trace ID answers "which trace is this?", Span ID answers "which operation inside the trace is this?", and business ID answers "which business entity is being processed?". Keeping these three roles distinct allows Java/Spring Boot applications to link logs to traces, query workflows by business entity, and analyze metrics without distorting semantics or creating unnecessary cardinality.