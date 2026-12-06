# Request ID, Correlation ID, and Distributed Tracing

A user clicks **Pay** on a website. The browser sends an HTTP `POST` to the API gateway. The gateway forwards the request to `order-service`, which calls `payment-service`, queries a database, and publishes an `OrderCreated` event so `notification-service` sends an email. Two minutes later, the customer reports: "My order was created, but I never received the email." If logs contain only timestamps, paths, and statuses, how can you tell **which log lines across four different systems belong to the same journey**?

That is the role of **request ID**, **correlation ID**, and **distributed tracing**. A request ID looks up a specific request; a correlation ID groups activities belonging to a workflow; and a **distributed trace** captures steps and causal relationships via **trace ID** and **span ID**. However, these three ID types **do not automatically hold the same value**, are not authentication tokens, and do not guarantee complete logs/traces when sampling is active or errors happen before request receipt.

This lesson belongs to the **Observability and Diagnostics** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module explains the HTTP request–response journey via URLs, methods, status codes, headers, bodies, protocol versions, and connections, alongside hands-on analysis of caching, redirects, content negotiation, and transport errors. Within that scope, this lesson focuses on **identifying, propagating context, and reconstructing the client–server journey** across HTTP, proxies, services, and asynchronous jobs reliably using logs, metrics, and traces.

After this lesson, you will be able to:

- Distinguish request ID, correlation ID, trace ID, span ID, parent span ID, and business ID.
- Parse and validate a W3C Trace Context `traceparent` header.
- Explain `tracestate`, `baggage`, the sampled flag, and trust boundaries for Internet-originated context.
- Design rules for generating, accepting, and forwarding request IDs at the gateway, between microservices, and across retries or redirects.
- Construct trace trees and properly apply parent–child relationships and **span links** for HTTP, queues, fan-out/fan-in, and background tasks.
- Attach trace context to HTTP requests, logs, and Spring/Java instrumentation without confusing MDC with context propagation.
- Handle sampling, high cardinality, PII, log injection, header spoofing, timeouts, client disconnects, and missing final HTTP statuses.
- Diagnose cases such as gateway `504` with origin `200`, multiple retries, cache hits, post-commit response errors, and lost context across queues.

## 1. The Challenge of Observing a Multi-Service Journey

Suppose a checkout flow traverses four components:

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    participant Q as Message Broker
    participant N as Notification Worker
    B->>G: POST /v1/orders
    G->>O: POST /internal/orders
    O->>P: POST /payments/authorize
    P-->>O: 200 authorization result
    O->>Q: Publish OrderCreated
    O-->>G: 201 Created
    G-->>B: 201 Created
    Q-->>N: Deliver OrderCreated
    N->>N: Send email / record outcome
```

The user sees `201 Created`, yet no email arrives. Questions to investigate include:

1. Which response did the browser receive from the gateway, and when?
2. Did the gateway route the request to the right `order-service` instance?
3. How many times did `order-service` call `payment-service` due to retries?
4. Did the database transaction commit, and was the event published?
5. Did the broker receive and deliver the message to the consumer?
6. Did the worker succeed in sending the email, or did it retry, dead-letter, or time out?

**No single HTTP request spans the entire journey.** There are multiple HTTP requests plus non-HTTP messages. The request ID of the browser-to-gateway request does not automatically appear inside broker transactions. A correlation mechanism must connect **related units of work** without assuming everything always shares one ID type.

### 1.1. Example Logs Without Correlation

```text
10:00:00.020 gateway  POST /v1/orders       201  143ms
10:00:00.071 order    POST /internal/orders  201  95ms
10:00:00.090 payment  POST /authorize        200  54ms
10:00:02.350 notify   email-send-failed     retryable
```

These lines **merely fall near the same time**; they do not prove they belong to the same order. At 10,000 requests/s, matching by timestamp, user ID, and guesswork quickly fails.

### 1.2. Example with Correlation IDs and Trace Context

```text
gateway  request_id=gw-91 trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7
order    request_id=ord-18 trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=b7ad6b7169203331
payment  request_id=pay-07 trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=6d3b8f9a22335f91
notify   event_id=evt-55 correlation_id=checkout-472 trace_id=4bf92f3577b34da6a3ce929d0e0e4736
```

This is **illustrative data**. The chosen `span_id` values have valid 16-hex-digit syntax, yet the table does not assert parent–child relationships; inspecting hierarchy requires properly recorded **parent context/links**. Some asynchronous designs start a **new trace with a span link** instead of reusing one trace ID throughout.

### 1.3. Rule One: Always Name ID Fields Explicitly

Never create a generic `id` field that holds a request ID in one place, an order ID in another, and a trace ID elsewhere. Use clear names such as `request_id`, `correlation_id`, `trace_id`, `span_id`, and `order_id`. Coexisting in one record is not redundant when they represent **different scopes**.

## 2. Six Common Identifier Types

| Name | Scope | Who creates/manages it? | Can it span multiple requests? |
|---|---|---|---|
| **Request ID** | One HTTP request or request-processing step per policy. | Edge, proxy, or HTTP server. | May be forwarded for the same logical request; not automatically a global trace ID. |
| **Correlation ID** | A workflow, transaction, interaction, or group of tasks per contract. | Application or trusted ingress. | Yes, across HTTP and message queues alike. |
| **Trace ID** | One distributed trace comprising multiple spans. | Tracing SDK/instrumentation per W3C rules. | Yes across hops; sometimes a new trace uses links. |
| **Span ID** | One individual unit of work/span in a trace. | Tracing SDK. | Should not be used as the workflow-wide ID. |
| **Parent span ID** | Parent relationship of a span within a trace. | Extracted from propagated context when span is created. | Reflects individual span hierarchy; not a request ID. |
| **Business/resource ID** | Order, file, payment, event, or user. | Domain/database. | Has its own business lifecycle; may be sensitive. |

### 2.1. Request ID: Pinpointing One HTTP Exchange

Example:

```text
request_id=gw-20261129-9d8a
method=POST
route=/v1/orders
status=201
duration_ms=143
```

A gateway can generate a request ID upon receiving a request and include it in the response so support can locate the corresponding logs. However, **header names and ID formats are not universally standardized by HTTP**: `X-Request-ID` is widespread by convention, not mandated by RFC 9110.

A request ID may be **copied** upstream for cross-layer lookup, or each service may generate a **local request ID** and also log the inbound/cross-service ID. Never assume two local request IDs match if services lack a shared forwarding contract.

### 2.2. Correlation ID: Linking a Workflow

Consider a checkout spanning API calls, retries, and email delivery:

```text
correlation_id=checkout-472
request_id=gw-91
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
```

Minutes after returning `201`, the system may still process notifications. `correlation_id` groups steps belonging to the same checkout. Its scope must be **explicitly defined** by the application: one click, one order attempt, one immutable order, or one batch. Two distinct orders must not accidentally share a correlation ID merely because they belong to the same user.

### 2.3. Trace ID: Identifying One Distributed Trace

Under W3C Trace Context version `00`, `trace-id` is **16 bytes**, represented as **32 lowercase hex characters** in the `traceparent` header; an **all-zero** value is invalid.

`trace_id` locates spans in the same trace, but **does not guarantee every hop produced a span**: a service may lack instrumentation, context may be lost at an async boundary, the trace may be unsampled, or an external system may not support the protocol.

### 2.4. Span ID: Individual Work and Causality

`span-id` in `traceparent` version `00` is **8 bytes**, represented as **16 lowercase hex characters**, and cannot be all zeros. Each span represents one unit of work such as:

- HTTP server handling `POST /v1/orders`.
- HTTP client calling `payment-service`.
- Database query.
- Broker publishing a message.
- Worker processing a message.

A single trace contains multiple span IDs. **Never use a span ID as the identifier for the whole request chain**, because each hop/span gets its own ID.

### 2.5. Business ID Is Not Synonymous with Correlation ID

`order_id=ord-12345` may be shared across many separate interactions: order creation, cancellation, refund, and status lookup. It locates business records, but can be sensitive and is not a natural key for individual traces.

Never use user ID, email, or order ID as `trace_id`; beyond format rules, doing so enables **unintended long-term tracking** and leaks PII into telemetry.

### 2.6. Can One ID Serve Multiple Roles?

A small application might use a single ingress-generated ID as `correlation_id` to look up logs for one HTTP request. Once it grows to include retries, async jobs, and traces, **separate the semantics**. Using the same string does not automatically make a request ID a valid W3C trace ID; W3C requires specific formatting, uniqueness, and context handling.

## 3. What Does an HTTP Record with IDs Look Like?

Example JSON log of a completed HTTP request at the gateway:

```json
{
  "timestamp": "2026-11-29T10:10:00.143Z",
  "observer": "api-gateway",
  "event": "http.request.completed",
  "request_id": "gw-91",
  "correlation_id": "checkout-472",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "method": "POST",
  "route": "/v1/orders",
  "status": 201,
  "duration_ms": 143.1,
  "request_body_bytes_received": 512,
  "response_body_bytes_sent": 180,
  "outcome": "complete"
}
```

This is an **application-defined schema**, not an HTTP standard JSON or mandatory OpenTelemetry format. The byte counts assume **actual** measurement at the observing hop; `Content-Length` must not be substituted as actual bytes sent/received. Status must be the final status **observed by that hop**, not merely what a controller intended to return.

### 3.1. Why Are Both `observer` and `request_id` Needed?

A request passing through gateway and origin may produce two events:

```text
gateway request_id=gw-91 status=504 duration_ms=2000
origin  request_id=api-56 status=200 duration_ms=3200
```

If the gateway times out after 2 seconds while the origin continues for 3.2 seconds, both lines can be accurate. With propagated trace context or an appropriate correlation ID, you can recognize they belong to the same execution rather than claiming "the status was logged wrong."

### 3.2. Not Every Log Must Have a Trace ID

A health check, a request blocked by WAF before tracing middleware, or an uninstrumented app may **lack valid trace context**. In that case:

```json
{
  "request_id": "gw-92",
  "trace_id": null,
  "span_id": null,
  "outcome": "blocked_before_origin"
}
```

`null` means **no usable value was present**, not an all-zero string (all-zero trace IDs are invalid). Never fabricate a trace ID from a non-conforming request ID just to "fill the column."

### 3.3. You Do Not Need to Log Bodies to Correlate Requests

For tracing, IDs, method, route template, status, duration, scoped byte counts, outcome, and normalized error type are usually enough. Never dump `Authorization`, `Cookie`, raw queries, payment data, or file bytes into logs. Consistent IDs **reduce the need to search by PII**.

## 4. W3C `traceparent`: Structure and Validation

`traceparent` is an HTTP header defined by **W3C Trace Context**, widely used to propagate trace context across services and HTTP clients. Version `00` syntax is:

```text
traceparent: 00-<trace-id>-<parent-id>-<trace-flags>
```

Where:

| Component | Length | Example | Meaning |
|---|---:|---|---|
| `version` | 2 hex | `00` | Trace Context syntax version. |
| `trace-id` | 32 hex | `4bf92f3577b34da6a3ce929d0e0e4736` | 16-byte Trace ID, non-zero. |
| `parent-id` | 16 hex | `00f067aa0ba902b7` | Span ID of the caller that injected the context, non-zero. |
| `trace-flags` | 2 hex | `01` | Bit flags, where the sampled flag uses the least significant bit. |

### 4.1. Valid Header Example

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

For version `00`, the `traceparent` value is **55 characters** including hyphens:

```text
2 (version) + 1 + 32 (trace-id) + 1 + 16 (parent-id) + 1 + 2 (flags) = 55
```

When receiving the header, the server should use a **tracing library parser** that checks version, length, hex characters, non-zero trace/parent IDs, and forward compatibility. Never write ad-hoc `split("-")` parsing and trust arbitrary strings.

### 4.2. `parent-id` Does Not Mean the Receiver Keeps the Same Span ID

The request above carries the caller span's `parent-id`. When the receiving service creates a **new server span**, the new span typically gets:

- **The same trace ID** if the context is continued.
- **A new span ID** generated by the SDK.
- **A parent span ID** pointing to the received span context.

Hence an `order-service` span must not reuse the `gateway` client span's ID. **Preserve the trace ID across propagation; generate a new span ID per span.**

### 4.3. `trace-flags` and the Sampled Bit

Examples:

```text
trace-flags=01  -> sampled bit is set
trace-flags=00  -> sampled bit is not set
```

The sampled bit **does not guarantee** the backend stored a complete trace or all corresponding logs. Samplers and collectors may make different policy decisions; pipelines can also drop spans under overload. Nor is it an HTTP success/failure flag.

Unrecognized bits in flags must not be assigned arbitrary meaning by applications; use a version-compliant propagator/SDK.

### 4.4. Common Invalid Examples

```text
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-01
traceparent: 00-not-a-trace-id-00f067aa0ba902b7-01
```

- Line 1: all-zero trace ID.
- Line 2: all-zero parent ID.
- Line 3: wrong trace ID length/non-hex characters.

These are examples of contexts to **reject or ignore**, not reasons to automatically reject the entire HTTP request with `400`. Policy for malformed trace headers should stay separate from business validation so telemetry cannot disrupt service availability.

### 4.5. `traceparent` Is Not an Authentication Secret

`traceparent` correlates spans; **it is not a bearer token, signature, or authorization proof**. Internet callers can pick any trace ID—including intentionally colliding with a known trace; thus inbound values must be treated as **untrusted** until checked by trust/validation policies.

Knowing or guessing a trace ID **does not grant log-reading privileges**. Logging and tracing backends must enforce RBAC, tenant isolation, and retention separately.

## 5. `tracestate` and `baggage`: Two Headers with Different Purposes

W3C Trace Context defines `traceparent` and `tracestate`. W3C Baggage is a related but **distinct** specification using `baggage` to propagate key/value context. Do not lump them into "a trace header" and copy them blindly.

### 5.1. `tracestate` Serves Tracing Vendors

Syntax illustration:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor1=opaque-value,vendor2=other-value
```

`tracestate` allows tracing systems/vendors to exchange private context within spec limits. It is **not for arbitrary business data**, not a secrets channel, and grants no permissions. Ordering, key/value syntax, entry/byte limits, and hop updates must conform to W3C Trace Context, ideally handled by the SDK.

A system can propagate trace context with `traceparent` alone; `tracestate` is not mandatory on every request.

### 5.2. `baggage` Propagates Cross-Service Context

Example:

```http
baggage: deployment.region=ap-southeast-1,feature.variant=beta
```

This is **non-sensitive illustrative data**. Baggage is useful when multiple services need a workflow-scoped context field, though baggage keys do not automatically become span attributes or log fields; instrumentation must be configured to read and apply them safely.

**Never place** bearer tokens, passwords, card details, home addresses, emails, or file contents in `baggage`. Because baggage propagates across hops, sensitive values could travel to external services or vendors.

### 5.3. Baggage Can Be Spoofed

A public client can send:

```http
baggage: tenant.id=admin,plan=enterprise
```

The server **must never use** these values to decide authorization, billing tier, or tenant identity. Trusted business context must come from verified authentication/database state and be attached internally—never elevate privileges from caller-supplied baggage.

### 5.4. Header/Byte Limits and Transmission Cost

Long headers add network, logging, and parsing overhead. `tracestate` and `baggage` have spec/SDK size limits; proxies also enforce **header limits** that can reject requests with `431 Request Header Fields Too Large` or other errors.

Allowlist keys, cap sizes, strip sensitive data, and track propagation failures. **Never use baggage to carry large objects or debug payloads.**

### 5.5. Not All "Trace" Headers Follow the Same Standard

Legacy systems may use B3, Jaeger, or vendor-specific headers. If upstream emits B3 while downstream only reads W3C Trace Context, traces break. Choose compatible propagators across components under a **migration plan** rather than emitting conflicting formats and hoping SDKs guess right. If supporting multiple propagators, define consistent **precedence/trust, outbound format, and duplicate-handling** policies.

## 6. Generating and Managing Request IDs at Ingress

`X-Request-ID` is a common convention, yet **no universal HTTP rule requires servers or proxies to use it**. Systems must therefore explicitly decide **where IDs are created, their format, length, trust source, propagation, and what is returned to clients**.

### 6.1. A Useful Ingress Policy

A practical deployment policy might be:

1. Gateway receives an HTTP request from the Internet.
2. Check external `X-Request-ID` if permitted; restrict length, characters, and syntax.
3. Generate a **new internal request ID** with low collision risk—e.g., random UUID—or accept a verified ID from a trusted upstream.
4. Log the external ID in a separate field **only after validation**, if client cross-referencing is needed.
5. Forward the **trusted internal request ID** to internal services in a contract-defined header.
6. Return an appropriate **public support ID** in the response so users can quote it to support.
7. Never use any ID as a credential or authorization key.

You do not always need to generate **a fresh ID at every hop**: sometimes keeping the propagated request ID simplifies lookup; other times adding `local_request_id` separates retries/attempts. Name and define fields clearly instead of overwriting a single field.

### 6.2. Convention-Based Request/Response Example

Client request:

```http
GET /v1/files/f-42/metadata HTTP/1.1
Host: api.example.test
X-Request-ID: client-generated-a17

```

Gateway generates an internal ID and responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: 8c1539d9-4819-423d-a7f4-f9d61f5b8a10

{"size":1000}
```

This is a **hypothetical contract** provided by the gateway. No RFC requires `X-Request-ID` in responses or requires echoing the client's original value. Any returned public ID must avoid leaking tenant identifiers or sensitive database IDs.

### 6.3. Choose a Random, Bounded Format

A version-4 UUID from an appropriate random generator is often a straightforward choice for an internal request ID:

```java
import java.util.UUID;

String requestId = UUID.randomUUID().toString();
```

This does not make a request ID a *secret*. Avoid collision-prone values like **epoch seconds plus a local counter** across multiple instances, or reusing `userId`/`orderId` as request IDs. If choosing ULID/UUIDv7 for ordering, evaluate entropy, timestamp leakage, clock skew, and library collision properties.

### 6.4. Prevent Header Injection and Oversized IDs

An attacker can send an `X-Request-ID` containing huge strings, newlines, unusual Unicode, or strings crafted to break parsers/logs. The gateway should:

- Cap byte length and restrict accepted character sets;
- Handle duplicate/empty headers by policy;
- Never write unescaped raw input into text logs;
- Never use the header as a file path or database key;
- Never use request IDs as metric labels;
- Generate trusted internal IDs instead of blindly trusting public headers.

### 6.5. A Request ID Is Not an Idempotency Key

Suppose a client sends `POST /v1/payments` and loses the response. `X-Request-ID` only helps look up the request; **it does not prevent retries from creating two payments**. Idempotency normally relies on a dedicated **idempotency key** with explicit contract and state persistence, scoped to principal/operation/payload by design.

| ID | Purpose | Automatically prevents duplicate processing? |
|---|---|---|
| Request ID | Look up an HTTP request. | No. |
| Trace ID | Correlate spans. | No. |
| Correlation ID | Group a workflow. | No. |
| Idempotency key | Safe deduplication/replay per API contract. | Potentially, **if the server enforces the contract properly**. |

Do not reuse one ID for every role just because they all look like UUIDs.

## 7. Propagating Context Over HTTP: What Caller and Callee Actually Do

Trace propagation has two operations:

- **Inject:** the caller takes the active context and encodes it into an outbound carrier, typically HTTP headers.
- **Extract:** the callee parses conforming headers to construct a remote parent context so instrumentation can open a new server span.

Propagating context **does not mean** copying all external headers verbatim; trace propagation follows standards, trust policies, and tool-managed span ID generation.

### 7.1. Inspecting an HTTP Request

```http
POST /internal/orders HTTP/1.1
Host: order.internal.example.test
Content-Type: application/json
X-Request-ID: 8c1539d9-4819-423d-a7f4-f9d61f5b8a10
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"sku":"A-10","quantity":1}
```

In this example:

1. `X-Request-ID` is forwarded per **application policy**.
2. `traceparent` uses the W3C standard to link the trace.
3. The JSON request body carries business payload, not required trace context.
4. The service must still **authenticate and authorize** the caller even if trace context looks valid.

### 7.2. Caller Span and Callee Span Do Not Share an ID

Example trace tree:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736

gateway SERVER span           id=0101010101010101
└── order HTTP CLIENT span     id=00f067aa0ba902b7
    └── order SERVER span      id=b7ad6b7169203331
        └── application span   id=5a8132ba9087f623
            └── payment CLIENT span id=6d3b8f9a22335f91
                └── payment SERVER span id=ad18bf2290ac7371
```

IDs here are non-zero illustrative values. The outbound order request's `traceparent` carries `parent-id=00f067aa0ba902b7`, the ID of the **caller's client span**, and `order-service`'s server span becomes its **child** with a new span ID. Remember a trace tree **is not a strict sequential call stack**: spans can overlap, and other relationships can use links.

### 7.3. Does the Server Create a Span Before or After Authentication?

HTTP server instrumentation typically creates the server span early, before authentication/filters/handlers run. This provides visibility into `401`/`403`/`404` responses, provided:

- Inbound trace context remains untrusted input.
- Tokens, bodies, and PII are never attached as span attributes.
- Spans never grant permissions.
- A gateway may block requests before they reach the service, leaving no origin span.

If WAF/nginx rejects a request at ingress, only edge logs/traces observe it.

### 7.4. Propagating Over HTTPS, HTTP/1.1, HTTP/2, and HTTP/3

`traceparent`/`tracestate` semantics apply as **HTTP fields** across all HTTP versions. Differences include:

| Layer | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Wire header encoding | Text header fields. | Header blocks/HPACK. | Header blocks/QPACK. |
| `traceparent` | Normal HTTP field. | HTTP field, lowercase on wire. | HTTP field, lowercase per spec. |
| Span scope | Logical request/client/server operation. | Same. | Same. |
| Transport errors | TCP/TLS or framing errors. | Stream/connection resets. | QUIC stream/connection errors. |

**An HTTP/2 DATA frame or QUIC packet does not create a new trace ID.** Tracing observes operations at the HTTP/application layer, never mapping spans 1:1 to packets.

### 7.5. When Upstreams Have Deadlines/Timeouts

If the gateway times out after 2 seconds while the origin keeps processing, the trace may record spans of different durations:

```text
gateway server span: ~2 s, final response 504
origin server span:  ~3 s, response intended/observed 200
```

Do not consider gateway and origin contradictory just because they share a trace ID. They measure **hops/operations** with distinct deadlines. Alongside correlation, log `observer`, `method`, `route`, `status`, and duration scope at every hop.

### 7.6. Propagating from Public Internet to Private Services

A sound structure might:

- **Trust internal request IDs** generated by trusted ingress;
- Accept or **start a fresh trace** at the public boundary per observability policy, preventing trace spam and tenant mixing;
- Strip/allowlist untrusted baggage;
- Attach authenticated tenant context **only after auth**, never trusting `tenant.id` from baggage;
- Inject trace context from active spans when making internal calls;
- Never propagate credentials to external hosts without an explicit policy.

**Accepting an incoming `traceparent` does not mean trusting everything inside it.** Even when continuing an external trace context, callers could craft IDs and flags; control sampling and telemetry cost server-side.

## 8. Retries, Redirects, Caching, and Connections: When to Mint a New ID?

HTTP mechanisms cause one user action to emit **multiple HTTP messages**. ID design must accommodate both the **logical operation** and **each attempt**.

### 8.1. Client-Side Retries

Example:

```text
User action: checkout-472
Attempt 1: POST /v1/orders -> connection reset, request_id=req-1
Attempt 2: POST /v1/orders -> 201 Created, request_id=req-2
```

Both attempts should have **distinct request IDs** so you know which reached the server; `correlation_id=checkout-472` can group them. Depending on tracing policy, each attempt can be a child span under a logical operation span or its own trace linked by correlation ID.

**Do not equate retries with idempotency**: the first POST may have committed before the response dropped, so you need a separate idempotency contract to prevent duplicate orders.

### 8.2. Internal Gateway Retries

```text
Browser -> gateway 1 request
Gateway -> origin A  attempt=1 timeout
Gateway -> origin B  attempt=2 success
Gateway -> browser   final 200
```

The gateway may keep the same inbound request ID for the overall interaction while recording distinct `attempt_number`/`upstream_attempt_id` values in logs/traces. A tracing implementation should create **one span per HTTP client attempt** rather than reusing one span ID and overwriting its duration/status.

Retrying methods with side effects must obey HTTP semantics and API contracts. Never retry every POST automatically just because a trace ID exists.

### 8.3. Redirects Create New HTTP Requests

```text
GET /downloads/latest  -> 302 Location: /downloads/v8
GET /downloads/v8      -> 200
```

These are two HTTP requests in HTTP semantics. Clients or proxies may assign a new request ID to the redirect; a logical correlation ID may persist. W3C tracing may model multiple client spans or separate traces depending on instrumentation and policy; a `302` never proves the client received the final file.

When redirecting **to an external origin**, do not forward `Authorization` or secret-bearing baggage by default. Outbound trace context must also follow policy to avoid internal leaks or unintended cross-origin trace linking.

### 8.4. Cache Hits May Produce No Origin Span

```text
client -> CDN -> 200 cache HIT
origin-service: no request received
```

The gateway/CDN still creates its request ID/log, while the origin cannot have an HTTP server span for a request it **never received**. Do not call a trace "lost" just because an origin span is absent on a valid cache hit. Record `cache_outcome=hit` at the edge and verify the response source.

### 8.5. Keep-Alive Connections Are Not Request IDs

HTTP/1.1 keep-alive and HTTP/2 multiplexing allow multiple requests over one TCP/QUIC connection. **Never use connection ID as request ID.** One HTTP/2 connection can carry many concurrent streams and independent traces; request IDs belong to **requests**, not sockets.

### 8.6. `100 Continue` Does Not End a Request

An upload may receive informational `100 Continue` followed by final `201 Created` or `413 Content Too Large`. For request summaries, record the **final response** status, never `100` as the final outcome. A span may record an event for `100` if useful, while preserving accurate HTTP status modeling.

## 9. Async, Message Brokers, Fan-Out, and Span Links

When `order-service` emits an event, it may return HTTP `201` **before** the notification worker runs. The browser HTTP request has ended while the workflow continues. Dropping correlation context at publish/consume makes worker logs hard to tie back to the originating request.

### 9.1. HTTP Requests and Messages Have Different Semantics

Example:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant Q as Broker
    participant N as Notification Worker
    U->>A: POST /v1/orders
    A->>Q: Publish OrderCreated + context
    A-->>U: 201 Created
    Note over A,U: HTTP request has ended
    Q-->>N: Deliver event 2 minutes later
    N->>N: Send email, may retry
```

No second HTTP response returns to the browser two minutes later unless the app uses separate polling, WebSocket, or push mechanisms. Therefore:

- HTTP POST `request_id` belongs to the POST request.
- `event_id` identifies the specific message record.
- `correlation_id` tracks the checkout/order workflow.
- Trace context may propagate from producer to consumer or be connected via **span links**.
- `delivery_attempt` distinguishes broker redeliveries of the same message.

### 9.2. Propagating Context Through Message Headers/Properties

A producer might inject:

```text
message topic: orders.created
message id: evt-55
properties:
  correlation_id: checkout-472
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-cd11a142c4b38152-01
payload: {...business event...}
```

This is an **illustrative contract**, not a single mandatory Kafka/RabbitMQ format. Messaging systems define different header/property structures; tracing libraries must use propagators matching the message carrier. Never place tokens, PII, or secret payloads into trace headers.

### 9.3. Should Consumers Use a Parent or a Link?

Both models work depending on causality and conventions:

**Parent–child:** a consumer processing span has a remote parent pointing to the propagated producer context. Suitable when processing one message is treated as a continuation of the same distributed operation and context propagated cleanly.

**Span link:** the consumer starts its own span/trace and adds links to the triggering event span contexts. Useful for **batching**, delayed/asynchronous processing, or multiple causal sources that cannot be modeled with a single parent.

Never attach **multiple direct parents** to one consumer span. Standard span models permit at most one parent; additional causal relationships use **links**.

### 9.4. Fan-Out: One Event Triggers Multiple Consumer Operations

```text
OrderCreated(evt-55)
├── inventory worker
├── notification worker
└── analytics worker
```

Each consumer operation gets its own span and can share the correlation ID. Never share **one span ID across three workers** just because they consumed the same event. If the three consumers end up in separate traces due to sampling, deadlines, or ownership, span links and business correlation preserve context.

### 9.5. Fan-In: One Job Depends on Multiple Messages

An aggregation job might wait on three partition results from three traces:

```text
source message A: trace_id=A
source message B: trace_id=B
source message C: trace_id=C
aggregation operation: trace_id=D
links: A, B, C
```

Strings A/B/C/D are **model labels**, not valid W3C trace IDs. Using links expresses **multiple origins** without arbitrarily picking one parent and losing the other two relationships.

### 9.6. Queue Delay Is a Separate Measurement

An event is published at 10:00:00 and consumed at 10:02:00. Even if the consumer span measures **50 ms of processing**, the user waited over two minutes. Capture timestamps/metrics for:

- Publish/produce time;
- Broker enqueue/receive time;
- Queue latency/delay;
- Consumer processing duration;
- Delivery attempts and ack/retry/dead-letter outcomes.

Never sum every span's duration directly to obtain workflow elapsed time: spans can overlap and consumers run in parallel.

### 9.7. Retries and Dead-Letter Queues

If a worker fails and the message is redelivered:

```text
event_id=evt-55
delivery_attempt=1 outcome=timeout
delivery_attempt=2 outcome=timeout
delivery_attempt=3 outcome=dead_lettered
correlation_id=checkout-472
```

Each processing attempt is distinct work needing its own ID/span to show which retry occurred. `event_id` can remain constant across deliveries. **Trace context does not replace consumer idempotency**: a message can be delivered more than once, so design deduplication/transaction semantics per broker and domain requirements.

### 9.8. Do Not Stretch Traces Indefinitely for Multi-Day Workflows

A workflow can span hours or days. Keeping **one giant trace** across all activities, retries, and manual interventions inflates cost, hits retention limits, and clutters timelines. A practical alternative is per-stage traces tied together with protected `correlation_id`/business metadata and span links where helpful.

Choose boundaries based on **diagnostic goals and lifecycle**, not a dogma that "every event for an order must share one trace ID."

## 10. Logs, Spans, Events, Attributes, and Status Do Not Replace Each Other

A distributed trace consists of spans; each span has:

- Operation name, span kind, start/end timestamps, span context;
- Controlled span attributes;
- Span events (e.g., exceptions);
- Span status per tracing API;
- Parent or links;
- Resource attributes (service name, version, environment, etc.).

Logs add point-in-time detail; metrics summarize counts and distributions across requests. Use all three in their proper roles.

### 10.1. Span Kinds in HTTP

| Span kind | Typical use | Example |
|---|---|---|
| `SERVER` | Service receiving and handling a request. | Order API handling `POST /v1/orders`. |
| `CLIENT` | Service calling a remote dependency. | Order calling payment HTTP API. |
| `INTERNAL` | Work inside the process. | Validating request, calculating totals. |
| `PRODUCER` | Publishing/sending a message. | Sending `OrderCreated` to broker. |
| `CONSUMER` | Receiving/processing a message. | Worker receiving `OrderCreated`. |

Some instrumentation creates separate spans for HTTP client/server and framework internals; avoid creating duplicate HTTP server spans if an agent already auto-instruments HTTP routes.

### 10.2. Span Names and HTTP Route Templates

Good:

```text
POST /v1/orders
GET /v1/files/{id}/download
```

Dangerous:

```text
GET /v1/files/user-573/private-report.pdf?token=SECRET
```

Span names with raw URLs cause **high cardinality and leak PII/secrets into telemetry**. Use route templates or normalized operation names and place bounded metadata in attributes. `http.route` may be absent if a request is rejected before routing or fails to match; never substitute unbounded raw paths in metrics.

### 10.3. Span Status Differs from HTTP Response Status

HTTP statuses `404`, `429`, and `503` are response codes. OpenTelemetry span status uses **UNSET/OK/ERROR** per API and semantic conventions, not HTTP status integers. Mapping `4xx` or `5xx` to span error follows instrumentation/convention rules and depends on client vs server span semantics.

**Do not blindly mark every `4xx` as ERROR** without context. An API validly serving 404 for a missing object is not necessarily an infrastructure failure warranting the same alert severity as a `503`.

### 10.4. Exception Events Are Not Body Logs

When an operation fails:

```text
span.name=payment.authorize
span.status=ERROR
exception.type=TimeoutException
error.code=PAYMENT_UPSTREAM_TIMEOUT
```

Never attach full request bodies, payment cards, Authorization headers, or raw SQL with PII to exception events. Record exception type/error code, retry attempt, and allowlisted metadata. Exception messages themselves sometimes contain URLs or tokens; redact before export.

### 10.5. Measure Duration with the Right Scope

Span duration covers **that span's** start and end. An origin HTTP server span might close before or after certain streaming operations depending on instrumentation. A gateway span might include sending the body to the client, while a controller method took only 30 ms. Never treat a trace waterfall as identical to browser-perceived timing.

To confirm **the client received the full response**, you need an observer tracking transfer completion. `Content-Length` and HTTP status `200` are only metadata/status; a client disconnecting after headers still causes a failed download.

### 10.6. Service/Resource Attributes

Resource attributes like `service.name`, environment, and deployment version distinguish spans across services. Choose stable service names rather than pod UUIDs; pod/instance identity can be a separate managed attribute.

When two releases serve the same HTTP path, deployment version lets you slice traces by release, while still keeping sensitive attributes and storage costs in check.

### 10.7. Correlating Logs with Trace IDs

When logging inside an active span scope, enrich structured logs with `trace_id` and `span_id` via an appropriate instrumentation/MDC bridge. However, log `trace_id` only when the **span context is valid**; emitting `000...` on every log without a tracer creates noise.

A log lacking a trace ID **is not necessarily a business failure**. It may originate from an un-instrumented background thread, a request blocked before instrumentation, or an unconfigured tracer. Monitor trace-context coverage and gaps rather than injecting synthetic IDs.

## 11. Java + OpenTelemetry: Reading Context, Creating Spans, and Propagating Over HTTP

OpenTelemetry Java provides APIs for managing span context and propagators. In practice, **prefer auto-instrumentation/agents or framework integrations** for HTTP servers and clients where supported; add manual tracing only for custom business steps or uninstrumented transports.

### 11.1. Reading the Active Trace ID and Span ID

Example in Java 17+ using OpenTelemetry API:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class TraceAwareLogger {
    private static final Logger LOG =
            LoggerFactory.getLogger(TraceAwareLogger.class);

    public static void logOperation(String operation) {
        SpanContext sc = Span.current().getSpanContext();

        if (sc.isValid()) {
            LOG.info("operation={} trace_id={} span_id={}",
                    operation, sc.getTraceId(), sc.getSpanId());
        } else {
            LOG.info("operation={} trace_context=absent", operation);
        }
    }
}
```

This only reads the **active SpanContext in the current thread/scope**. Without a configured SDK/agent, the OpenTelemetry API acts as a no-op and `Span.current()` returns an invalid context. Never turn all-zero IDs into a "valid" trace. This code also does not create an HTTP server span; active context requires instrumentation or an explicit span made current.

### 11.2. Creating a Manual Span for a Business Operation

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderTracing {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.order-service");

    public static void validateOrder() {
        Span span = TRACER.spanBuilder("order.validate")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            // Assumed to invoke real validation logic.
            validateBusinessRules();
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }

    private static void validateBusinessRules() {
        // Call domain validation service; do not log PII into the span.
    }
}
```

Explanation:

- `spanBuilder("order.validate")` creates a bounded operation name.
- `setSpanKind(INTERNAL)` marks internal work, **not** replacing the HTTP `SERVER` span created by an agent/framework.
- `makeCurrent()` activates the context in scope so child operations inherit the right parent.
- `try (Scope scope...)` guarantees the scope closes even on exceptions.
- `recordException` and `setStatus(ERROR)` capture span failure.
- `span.end()` closes the span; forgetting it leaves missing or unclosed timelines.

Never put raw user IDs, private filenames, or payment details into span names. At millions of calls, excessive manual spans add overhead; add spans only at meaningful boundaries.

### 11.3. Injecting Context into an HTTP Request Manually

When an HTTP client **is not auto-instrumented**, here is an example using `HttpClient` (Java 11+) and the OpenTelemetry API:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class ManualHttpPropagation {
    public static void callInventory() throws Exception {
        Tracer tracer = GlobalOpenTelemetry
                .getTracer("example.order-service");
        HttpClient client = HttpClient.newHttpClient();

        Span clientSpan = tracer.spanBuilder("GET inventory")
                .setSpanKind(SpanKind.CLIENT)
                .startSpan();
        try (Scope scope = clientSpan.makeCurrent()) {
            HttpRequest.Builder builder = HttpRequest.newBuilder(
                    URI.create("https://inventory.example.test/health"));

            GlobalOpenTelemetry.getPropagators()
                    .getTextMapPropagator()
                    .inject(Context.current(), builder,
                            (carrier, key, value) ->
                                    carrier.header(key, value));

            HttpRequest request = builder.GET().build();
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            clientSpan.setAttribute(
                    "http.response.status_code", response.statusCode());
        } finally {
            clientSpan.end();
        }
    }
}
```

This **demonstrates injecting from current context**. It assumes `GlobalOpenTelemetry` is configured with an **SDK and W3C propagator**; with only a no-op API/propagator, no `traceparent` header is emitted. It also omits timeouts, authentication, retries, exception recording, and status mapping.

**Do not inject manually if a Java agent/framework already auto-instruments the HTTP client**: mixing manual and automatic instrumentation produces duplicate spans or conflicting propagation headers. Pick one controlled approach and verify outbound `traceparent` on real traffic.

### 11.4. Server-Side Extraction

When an HTTP server is properly instrumented, the SDK/agent typically:

1. Reads `traceparent`/`tracestate` via the W3C propagator.
2. Validates the context.
3. Starts a new HTTP `SERVER` span with the remote parent when appropriate.
4. Makes the span current within the handling scope.
5. Records status/duration/attributes per semantic conventions and ends the span at the proper lifecycle point.

If writing custom middleware, use the configured propagator and manage scopes and error/async boundaries carefully. **Never** create a server span by copying the inbound span ID; that breaks parent–child hierarchy.

### 11.5. Thread Pools Lose ThreadLocal Context Without Propagation

Hazardous example:

```java
// Executor thread may not carry the caller's current trace context.
executor.submit(() -> {
    TraceAwareLogger.logOperation("async-task");
});
```

Without a context-aware executor or automatic instrumentation, trace IDs can disappear inside async tasks. One manual fix:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context captured = Context.current();
executor.submit(() -> {
    try (Scope scope = captured.makeCurrent()) {
        TraceAwareLogger.logOperation("async-task");
    }
});
```

`captured` captures the active context **at submission time**. The scope must close so context never leaks into the next task executed on that pooled thread. If a task runs **after the HTTP request ends** as a distinct workflow step, consider a new span or span link matching the causal model instead of keeping the request's server span open indefinitely.

### 11.6. Reactor, CompletableFuture, Virtual Threads, and Context

Asynchronous models handle context differently:

- `CompletableFuture` and custom executors require explicit or wrapper-based context propagation.
- Reactor uses **Reactor Context**; tracing integrations bridge it with ThreadLocal/MDC, though you must not assume every operator propagates context automatically.
- Java virtual threads do not remove the need to manage trace/baggage scopes across task boundaries.
- Callbacks executing after the HTTP response completes may no longer have the request's active span context.

Choose integrations matching your **exact Spring/Reactor/OTel/Micrometer versions** and test an async pipeline calling downstream. Never "fix" missing trace context with a global `static String currentTraceId`: concurrent requests will overwrite and mix IDs across users.

### 11.7. Trace IDs in Exception Logs

When an exception occurs, you might log:

```text
level=ERROR service=order-service
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=b7ad6b7169203331
error_type=PaymentTimeout
route=/v1/orders
status=503
```

Never log bearer tokens or full payment payloads "for easier debugging." To link traces and logs, record the **exact active trace ID/span ID** at the time of failure instead of generating a new ID in the `catch` block.

## 12. Spring Boot, MDC, and Request IDs in Logs

In the Java ecosystem, **SLF4J MDC** stores per-thread logging key/value pairs (exact behavior depends on logger implementation). It is handy for injecting `request_id` or trace IDs into log patterns, yet **MDC does not propagate W3C trace context across HTTP services**.

### 12.1. Illustrative Filter Generating a Request ID at HTTP Ingress

Spring Boot 3 / Jakarta Servlet example:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class RequestIdFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Direct ingress example: do not trust raw external X-Request-ID.
        String requestId = UUID.randomUUID().toString();
        response.setHeader("X-Request-ID", requestId);

        MDC.put("request_id", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("request_id");
        }
    }
}
```

This is a **minimal example for one synchronous servlet dispatch**, not a complete gateway solution:

- If a **trusted gateway** already assigned a request ID, the app should have a contract to accept/validate that trusted ID rather than generating an unrelated one.
- `OncePerRequestFilter` and `ASYNC`/`ERROR` dispatches must be configured/tested so IDs do not change unexpectedly across dispatches.
- Thread-bound `MDC` does not automatically follow `@Async`, `CompletableFuture`, Reactor, or thread pools.
- `response.setHeader` has no effect if the response is already committed; setting the ID early ensures the header is sent.
- `X-Request-ID` is an HTTP convention, not a tracing SDK feature.

### 12.2. Keep MDC Scope as Short as Possible

`MDC.put` without a `finally remove` can **leak `request_id`** into the next request when a thread pool reuses threads. Manage MDC scopes via `try/finally` or supported framework mechanisms.

Never blindly copy the entire MDC (which might contain secrets) into job queues or outbound HTTP headers. Trace context propagation and MDC log enrichment are **two separate concerns**, even when instrumentation bridges them.

### 12.3. Log Patterns and Structured Logging

An illustrative log pattern:

```text
timestamp level service request_id trace_id span_id message
```

In Logback/SLF4J, MDC keys appear in patterns or JSON encoders **when configured**. With an OpenTelemetry/Micrometer tracing bridge, `traceId`/`spanId` can be populated automatically; exact key names may differ from `trace_id`/`span_id` depending on the integration.

**Do not assume** adding `%X{traceId}` to a pattern guarantees values: you need active tracing instrumentation, a valid active context, and the right bridge/encoder. Also, if a request is unsampled, logs may contain a valid trace ID while the tracing backend stores no spans.

### 12.4. Automatic Tracing in Spring Boot

Spring Boot/Micrometer Observation/Tracing and the OpenTelemetry Java agent are common choices. They can create HTTP server/client spans, capture response statuses, inject/extract context, and populate MDC with trace/span IDs. Keep in mind:

- Dependencies and configurations are not enabled uniformly across all apps.
- Metric names and semantic conventions evolve across versions.
- Never run two overlapping instrumentation pipelines expecting accurate results.
- Verify async and reactive context propagation explicitly.
- Secure Actuator/trace exporters and configure sampling and privacy rules.

In Spring MVC, `StreamingResponseBody` or `ResponseEntity<Resource>` responses continue sending bytes after the handler method returns; verify **when the HTTP span ends** and when completion logs fire under your specific instrumentation. Never treat controller method duration as proof that the client received the full file.

### 12.5. Setting `correlation_id` from an Authenticated Workflow

An API can create a correlation ID when checkout begins and store it in workflow records and message metadata:

```json
{
  "workflowId": "checkout-472",
  "sourceRequestId": "gw-91",
  "sourceTraceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "eventType": "OrderCreated"
}
```

This is an **illustrative business schema**, not a requirement to store raw trace IDs forever on every event. Retention, access control, sensitivity, and storage volume must follow policy. A correlation ID must never act as a session token or order access key.

## 13. Nginx/Gateway: Request ID and Trace Propagation Are Not Automatically Identical

A reverse proxy may know its **proxy-level request ID** without being configured to produce distributed tracing spans. Having `$request_id` in Nginx does not mean you have W3C `traceparent` across the entire system.

### 13.1. Example: Nginx Generating a Request ID

Illustrative snippet—place directives in the proper `http`, `server`, and `location` contexts of your running Nginx config:

```nginx
http {
    log_format http_access escape=json
      '{"time":"$time_iso8601",'
      '"request_id":"$request_id",'
      '"method":"$request_method",'
      '"path":"$uri",'
      '"status":$status,'
      '"request_time_s":$request_time,'
      '"upstream_time_raw":"$upstream_response_time"}';

    server {
        listen 8080;

        access_log /var/log/nginx/access.json http_access;

        location / {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://application_upstream;
            add_header X-Request-ID $request_id always;
        }
    }
}
```

**This is a template, not a copy-paste production config**: `application_upstream`, proxy trust/TLS, timeouts, caching, redaction, and health checks must match your real environment. If your config already defines an `http` block, do not nest another. `$request_id` is available in supporting Nginx versions/builds; verify your environment.

In this example, Nginx:

- Writes the request ID to its access log.
- Sends `X-Request-ID` to the origin.
- Returns the ID in the response (including error responses via `always`) so clients can report it to support.
- **Does not create or propagate W3C tracing spans via those three lines alone.**

### 13.2. Should Proxies Forward Raw `traceparent`?

A proxy can forward HTTP headers by configuration, yet a `traceparent` from a public caller **does not become trusted** merely by passing through a proxy. If you want the gateway to emit spans and propagate proper parent context, use an **OpenTelemetry integration/module or service instrumentation with an explicit propagator**, verifying:

1. Is the header parsed and validated?
2. Is inbound context from the Internet continued or replaced with a new root trace?
3. Does the gateway emit its own server/child client spans?
4. Does outbound `traceparent` carry the actual span ID of the caller span?
5. Are `tracestate`/`baggage` filtered per policy?
6. Does the proxy export logs/metrics/traces with accurate resource identity?

**Never** blindly copy an unvalidated header with a forwarding directive and consider distributed tracing done. Header forwarding may be part of a setup, but it does not replace instrumentation and trust policies.

### 13.3. Nginx `$request_id` Is Not a Standard Trace ID

Even when `$request_id` is a hex string, do not automatically treat it as `trace-id` unless it meets W3C format/quality/policy requirements and carries parent/span context. A gateway may assign a request ID to 100% of requests while traces are only sampled or uninstrumented.

### 13.4. Nginx `$uri` Is Not a Spring Route Template

`$uri=/v1/users/573/orders` is a proxy-normalized URI path, not `/v1/users/{userId}/orders`. For metrics, prefer route templates from the Spring router or managed bounded mappings. Putting `request_id` in metric labels causes extreme cardinality; keep it in logs and traces.

### 13.5. Gateway Status and Origin Status Can Differ

Example:

```text
nginx status=504 request_id=gw-91
spring status=200 request_id=gw-91
```

When timings differ under the same ID, inspect `$upstream_response_time`, `$request_time`, proxy timeouts/retries, and HTTP server spans. **Sharing an ID does not require sharing a status**, because each hop observes a different response.

### 13.6. The Edge Can Serve Cache or Block Before Java

On a cache hit, Spring has no request ID or span because the request never reached Java. When WAF blocks `403`/`413` before origin, only the edge observes it directly. Never force origin to log requests it never received; use edge access logs/traces to cover that gap.

## 14. Sampling, Cardinality, and Telemetry Resource Limits

Distributed tracing is rich, yet storing spans for **100% of requests across every service** can be prohibitively expensive at scale. Sampling determines which traces/spans are recorded, exported, or retained.

### 14.1. Head Sampling vs. Tail Sampling

| Strategy | When decided | Benefits | Limitations |
|---|---|---|---|
| **Head sampling** | Early, when a trace is created or received. | Cuts cost immediately at SDK/producer; relatively simple. | Can miss later errors because outcome is unknown at start. |
| **Parent-based sampling** | Follows parent's sampled decision plus root rules. | Keeps decisions consistent across a trace chain. | Does not guarantee uniform service config or backend retention. |
| **Tail sampling** | After the collector/processor sees some or all spans. | Can prioritize error, slow, or rare traces. | Requires collector buffering and compute; risks losing spans under high load/failures. |

No strategy guarantees **every trace is complete**. Collector overload, process crashes, network partitions, or uninstrumented services can all leave missing spans even when the sampled flag is set.

### 14.2. `trace-flags=01` Does Not Guarantee Stored Traces

Header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

shows the context's sampled flag is set. It **does not prove** the collector received every span or that the backend retained the trace. When a user provides a trace ID missing from the UI, check samplers, exporter queues, collector health, and retention—do not immediately assume the ID is fake.

### 14.3. Trace Sampling and Log Sampling Are Independent

A single request might:

- Have a request ID in the access log;
- Have a valid trace ID in logs;
- Have **no stored trace** due to sampling;
- Still be counted in HTTP request/duration metrics if the metric pipeline is unsampled.

Therefore **never use stored trace counts to compute exact request rates or 5xx rates** under sampling. Use proper metric counters/histograms, and document any log sampling rates if estimating volumes.

### 14.4. Metric Labels Must Be Bounded

Good direction:

```text
service.name="order-service"
http.request.method="POST"
http.route="/v1/orders"
http.response.status_code="201"
```

Never use as metric labels:

```text
request_id="gw-20261129-9d8a"
trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
user_id="573"
raw_url="/v1/orders/123?token=SECRET"
```

Because nearly every request gets a new ID, putting request/trace IDs in Prometheus labels creates nearly **one new time series per request**. Logs and traces are the place to look up individual IDs under retention and access controls.

### 14.5. Span Attributes Also Need Bounds

Tracing backends often index attributes; adding raw URLs, filenames, user emails, SQL parameters, or event payloads to every span increases cost and leak exposure. Prefer:

- `http.route` templates;
- Normalized HTTP method/status;
- Bounded `error.type`/error codes;
- Controlled service/component/region tags;
- Non-PII general business tags;
- Truncation/denylisting of risky fields.

Never treat "traces aren't Prometheus" as an excuse to attach arbitrary sensitive data.

### 14.6. Align Sampling with Diagnostic Goals

To investigate rare `5xx` errors, consider tail sampling that favors errors or head sampling at a sufficient rate. However, if trace context is dropped at a broker, tail sampling **cannot reconstruct** a span link that was never propagated; fix propagation first.

Even when errors are prioritized, a sampled trace set alone cannot prove a service's overall error rate.

### 14.7. Telemetry Pipelines Fail Too

Monitor:

- Spans/logs dropped due to full exporter queues.
- Collector CPU/RAM/queue latency.
- Export failures and timeouts.
- Share of request logs carrying a valid trace ID.
- Rate of parentless/orphan spans.
- Sampled traces missing downstream spans.
- Cardinality, ingestion cost, and retention.

**Avoid feedback loops** when exporters fail: a broken telemetry pipeline must never block HTTP request processing or trigger OOMs.

## 15. Security and Privacy When Propagating Identifiers

Identifiers used to correlate logs can become **behavioral tracking metadata**. Even without names, an ID can link a customer's actions or expose internal topology if leaked outside controlled bounds.

### 15.1. Never Use Observability IDs for Authorization

Suppose a caller sends:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
X-Request-ID: admin-case-01
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

The server must authenticate the principal and verify file permissions. **Knowing a request ID or trace ID never makes a caller an admin**, nor does it bypass ACLs, quotas, rate limits, or private file access checks.

Never treat `baggage: tenant.id=admin` as tenant identity. Tenant identity must come from verified auth/authz credentials and only then be placed into restricted internal context.

### 15.2. Trust Boundaries: Public Client → Gateway → Internal Services

| Boundary | Risk | Practical policy |
|---|---|---|
| Browser/public API | Client chooses trace/request IDs, sampled flags, baggage. | Validate format, cap sizes and sampling cost, decide whether to continue or start a new trace. |
| Gateway → internal API | IDs dropped/mutated or headers conflict. | Trusted header contract, log observer/hop, inject context via SDK. |
| Internal API → third party | Leaking trace metadata, baggage, or credentials. | Cross-origin propagation policy, header allowlists, strip secrets. |
| API → broker | Context/baggage dropped or holds long-lived sensitive data. | Explicit message propagation, TTL/retention, prevent spoofing from untrusted events. |
| Collector → observability backend | Logs/traces contain PII or excessive data. | Pre-export redaction, TLS/RBAC/tenant isolation/retention. |

A trace spanning multiple tenants/customers must never accidentally merge into a single UI view simply because callers can pick arbitrary trace IDs. Enforce backend tenant isolation, verified internal attributes, and access controls; never treat trace IDs as partitioning boundaries.

### 15.3. Never Log Raw Secrets

Fields to omit from access logs, spans, and baggage by default:

- `Authorization` and bearer/access tokens.
- `Cookie`/`Set-Cookie` or session IDs.
- Query parameters containing signed URLs/OAuth codes.
- Unredacted private filenames, paths, or object IDs.
- Passwords, payment card details, emails, phone numbers.
- Full request/response bodies, including JSON with personal data.
- Exception messages or SQL statements embedding raw input.

Log **route templates, statuses, bounded error codes, bytes, timings, and controlled request IDs** instead. Apply redaction at the source or trusted pipeline rather than hoping a dashboard hides raw stored values.

### 15.4. Log Injection and Header Value Sanitization

`X-Request-ID` can be client-controlled. If a logger writes:

```text
request_id=<raw header value> status=200
```

newlines or control characters can forge log entries. Generate internal IDs, validate/truncate external headers, use structured JSON escaping, and never interpolate unvetted data into plain log formats.

A W3C propagator checks trace header syntax, **but does not automatically scrub sensitive data from baggage**. Review allowed baggage keys explicitly.

### 15.5. Cross-Session User Tracking Is a Privacy Risk

An overly long-lived correlation ID (e.g., a fixed user ID kept for years) enables tracking every action of that user. Define **scope and TTL** around the actual interaction/workflow under observation instead of reusing long-lived business IDs globally.

### 15.6. Trace IDs Are Not Unique Database Primary Keys

Trace IDs exist for observability and may come from callers or independent generators. Never use a trace ID as a **business primary key**, **idempotency key**, or deduplication key without a dedicated contract. For payments, maintain proper business transaction IDs and idempotency mechanisms.

### 15.7. Access Control on Observability Systems

Possessing a trace ID must not grant access to all related logs without authorization. Trace and log backends need:

- Authentication, RBAC, and multi-tenant isolation.
- Retention and erasure policies.
- Encryption in transit and at rest where appropriate.
- Auditing of access to sensitive logs/traces.
- Controls on exporting to external vendors/regions per policy.
- Field filtering and exfiltration protections.

When returning `X-Request-ID` to customers, treat it **strictly as a controlled support lookup key**, never as a bearer token opening internal PII views.

## 16. Diagnosing Broken Traces or Mismatched Logs

### 16.1. Symptom and Cause Matrix

| Symptom | Possible causes | Where to check |
|---|---|---|
| Gateway has request ID, origin does not | CDN cache hit, WAF block, proxy dropped header, different route. | Edge access logs, cache status, proxy config. |
| Origin has a different trace ID from gateway | A hop started a new trace, header was stripped, or header was invalid. | Compare outbound/inbound `traceparent`, propagators, and trust policy. |
| Same trace ID, disconnected spans | Wrong parent span ID, copied span ID directly, context not made current. | Inspect parent context, SDK span tree, and injection timing. |
| Spans appear, but no logs carry trace ID | Logger lacks context enrichment, MDC bridge misconfigured, or unsampled logs. | Inspect active `SpanContext`, logging encoder, and sampling. |
| Logs carry trace ID, UI shows no trace | Trace unsampled, collector/exporter dropped spans, retention, wrong tenant scope. | Sampler decision, collector health, and search scope. |
| Async task loses trace ID | Thread pool/`CompletableFuture`/Reactor failed to propagate context. | Capture/restore context or proper framework integration. |
| Worker has event ID but no parent trace | Message headers lacked inject/extract, or policy started new trace. | Producer/consumer instrumentation and span links. |
| One event produces multiple processing spans | Broker redelivery or fan-out. | Event ID, delivery attempt, consumer group. |
| Two unrelated requests share correlation ID | Unvalidated client-supplied ID or overly broad scope. | Ingress policy and correlation ID lifecycle. |
| Multiple origin spans for one client request | Gateway retries/upstream attempts. | Attempt IDs, client span tree, retry logs. |
| Gateway `504` while origin `200` | Different deadlines or buffering. | Shared trace/correlation, timestamps, durations, proxy status. |
| Client sees `200`, file download truncated | Headers committed before stream reset. | Transfer outcome, actual bytes, client completeness/integrity. |
| Nginx logs `499` | Client closed connection per Nginx. | Client cancellation, upstream duration, proxy error log. |
| Origin has no span for `403` | WAF blocked before forwarding. | Edge/ingress telemetry; not automatically an origin bug. |
| Response request ID differs from log | Gateway overwrote header, multiple proxy hops, or error response path. | Header injection/overwrite policy and observer. |
| Correlation ID leaked to another tenant | Untrusted baggage/header or overly broad scope. | Auth context, tenant isolation, propagation policy. |
| Metric labels exploded | Attached trace/request ID or raw path. | Label cardinality, route templates, denylists. |
| Collector overloaded | Excessive sampling, queues, or attribute cost. | Exporter dropped spans, CPU/RAM/backpressure. |
| Context lost across redirect | Client changed origin, stripped custom headers. | Redirect policy, final URL, instrumentation. |
| `trace-flags=01` visible, yet no trace | Flag does not guarantee backend storage. | SDK/collector/exporter/retention. |

### 16.2. Step-by-Step Debugging Workflow for Missing HTTP Traces

1. **Pick one specific request** via its public request ID or redacted timestamp/route.
2. Confirm which hops—**client, CDN/WAF, gateway, origin, downstream**—actually received it.
3. Compare `method`, `route`, `status`, `duration`, and `observer`; do not expect identical statuses across hops.
4. Check inbound `traceparent` for **valid format and non-zero IDs** at the first controlled hop.
5. Verify outbound context injection at the caller and inbound extraction at the callee.
6. Confirm the callee created a **new span ID** with its parent pointing to the caller context.
7. If async, inspect Context/MDC capture/restore, queue message metadata, and producer/consumer spans or links.
8. Inspect the sampled flag, sampler, exporter queue/drop counters, collector health, and backend retention.
9. Check whether the request was retried, redirected, or served from cache.
10. Conclude strictly from **real observation points**—never invent fake IDs or nonexistent final statuses.

### 16.3. Scenario A — `504` at Gateway, `200` at `order-service`

```text
gateway: correlation_id=checkout-472 request_id=gw-91
         status=504 duration_ms=2000
origin:  correlation_id=checkout-472 request_id=ord-18
         status=200 duration_ms=3100
```

These are two distinct measurements. The gateway timed out before the origin finished; the origin continued and returned `200` to an expired upstream connection. Tracing shows per-hop durations; logs show the final status **observed at each hop**. Backend `200` does not mean the browser received `200`.

### 16.4. Scenario B — Order Created Successfully, Email Fails 10 Minutes Later

The HTTP POST trace has already completed. The worker lacks a trace ID because the queue did not propagate context, yet the event carries:

```text
event_id=evt-55
correlation_id=checkout-472
business_outcome=email_retry_exhausted
```

You can trace the workflow via the correlation ID, then add producer/consumer instrumentation and span links for better tracing next time. Never fabricate a fake HTTP server span for email delivery, as sending email is not a user HTTP request.

### 16.5. Scenario C — Valid Trace ID, Yet SDK Exports No Spans

The request has:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00
```

The sampled bit is off. If the system uses parent-based sampling and drops unsampled contexts, the backend will have no spans. Logs can still include request/correlation IDs per policy. Never hardcode the sampled flag to `01` in business code just to "force traces to show up"; adjust sampling policy properly instead.

### 16.6. Scenario D — Gateway Request ID Propagates, Yet the Trace Splits

```text
gateway trace_id=A request_id=gw-91
origin  trace_id=B request_id=gw-91
```

Labels A/B here **are not valid W3C IDs**, only illustrating two separate traces. Possible causes:

- Gateway did not inject `traceparent`.
- Origin only parses B3 while gateway only emits W3C.
- A proxy stripped or overwrote the header.
- Inbound context was malformed or reset by trust policy.
- Request crossed an async boundary lacking propagation.

Never rewrite origin `trace_id` strings manually just to "match logs": fix the propagator and context lifecycle.

### 16.7. Scenario E — HTTP `206` Has a Request ID, Yet Download Is Incomplete

The client requests missing bytes:

```http
GET /files/object HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"

```

The server emits `206 Partial Content`, yet the client connection resets mid-body. Trace ID connects the request to proxy/storage spans; **it does not confirm all 600 bytes arrived**. You still need `Content-Range`, actual bytes, transfer outcome, and checksum/resume metadata to verify integrity. This is where tracing meets HTTP file-range semantics.

### 16.8. Scenario F — Retried `POST` Charged Twice

The trace shows two payment attempts; an HTTP response may have dropped after the backend committed. Tracing reveals the timing and relationship of the requests, yet **does not prevent duplicate side effects**. You need an idempotency key and transactional business logic. Never cite a trace ID as proof of "exactly-once processing."

### 16.9. Scenario G — Too Few Traces to Estimate Error Rate

A service serves 1,000,000 requests and stores 1% of traces. Finding 5 `500` traces does not mean there were only 5 errors. Use properly collected HTTP metric counters/5xx rates; sampled traces support **root-cause investigation**. Sampled logs likewise require stating the sampling rate before estimating totals.

## 17. Testing Request IDs, Propagation, and End-to-End Tracing

To verify "tracing works," test **real HTTP paths through proxies** and **asynchronous boundaries**, not just a unit test on a UUID generator.

### 17.1. Test Matrix

| Test | Input / scenario | Expectation to verify |
|---|---|---|
| Normal GET without inbound ID | Client omits `X-Request-ID`. | Ingress generates public/internal request ID per policy and logs accurately. |
| Client sends valid request ID | `X-Request-ID: user-generated`. | Gateway validates and either keeps external ID separately or creates an internal ID without confusing sources. |
| Client sends newline/oversized ID | Malicious header. | Parser/sanitizer rejects or replaces; no log injection. |
| Client sends duplicate request ID headers | Two distinct values. | Clear canonicalization policy, no arbitrary pick. |
| Valid W3C `traceparent` | Non-zero trace/span IDs. | Server starts child span with a **new span ID**; trace ID follows propagation policy. |
| All-zero trace ID | Malformed context. | Rejected as a valid remote context. |
| All-zero parent ID | Malformed context. | Not used as parent; handled safely. |
| Wrong length/non-hex `traceparent` | Malformed context. | No crash and no auth bypass. |
| `traceparent` with `sampled=00` | Parent-based sampling. | Recording decision follows policy; request executes normally. |
| Vendor `tracestate` | Vendor entries. | Parser/propagator handles cleanly without leaking secrets. |
| `baggage` with token/PII | Untrusted input. | Filtered/not forwarded to third parties; never used for auth. |
| Gateway → Spring server | HTTP request via proxy. | Same trace context when continued; new server span ID. |
| Spring → downstream `HttpClient` | Outbound HTTP call. | Client span/inject works; remote server span links parent cleanly. |
| Auto + manual instrumentation | Both accidentally enabled. | No duplicate spans/traces or duplicate headers. |
| Thread pool without propagation | `CompletableFuture`/executor. | Test detects missing context; fixed with context-aware mechanism. |
| Thread pool with propagation | Capture/restore Context. | Child task sees right trace; scope cleanup prevents leaks to subsequent tasks. |
| Async Reactor pipeline | Multiple operators/schedulers. | Context survives boundaries; MDC logs stay accurate via bridge. |
| Broker publish/consume | Event carries trace context in properties. | Producer/consumer parent or span links match model. |
| Fan-out to 3 consumers | One event to three workers. | Three separate processing spans, consistent correlation ID. |
| Batch of multiple messages | Consumer handles batch of events. | Span links to multiple sources where appropriate; no fake multi-parent. |
| Broker retry/DLQ | One event, multiple delivery attempts. | Stable event ID, distinct attempt IDs/spans, clear outcome. |
| Gateway upstream retry | One client request → two attempts. | Upstream attempts distinguished; users not double-counted. |
| HTTP redirect | `302` then `200`. | Two HTTP requests recognized; outbound credential/tracing policy enforced. |
| CDN cache hit | Origin never receives request. | Edge log/trace records ID; origin needs no span for cache hit. |
| WAF `403` | Blocked before application. | Edge status/request ID present; do not expect origin log. |
| Gateway `504` / origin `200` | Differing hop deadlines. | Same correlation, distinct status/latency properly interpreted. |
| Client disconnect mid-download | `200`/`206` headers committed. | Tracing distinguishes incomplete transfer where measurable. |
| Exporter down | Collector unreachable. | HTTP requests still succeed; dropped-data metrics/telemetry health alert. |
| 10% head sampling | High request volume. | Sampled trace count not used as exact request count. |
| Route with rising raw IDs | `/users/1`, `/users/2`, ... | Metric labels use route templates, not growing series per user ID. |
| Logs have trace context, backend lacks spans | Sampling/exporter drop. | Do not assume fake log solely because UI lacks trace. |
| Response exposes public request ID | `X-Request-ID`. | ID leaks no secrets/tenant data; support lookup enforces RBAC. |

### 17.2. Testing Headers and Status with `curl`

The endpoint below is an **example for a test environment you control**:

```bash
curl --http1.1 --silent --show-error \
  --dump-header - \
  --output ./probe-response.json \
  -H 'X-Request-ID: client-probe-001' \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  'https://api.example.test/v1/orders/123'
```

Inspect:

1. Final HTTP status (`200`/`401`/`404` per endpoint and auth).
2. Whether response `X-Request-ID` matches contract.
3. Which ID the gateway access log recorded and its external/internal policy.
4. Whether origin logs carry trace ID, span ID, and route template.
5. Whether downstream spans show the right **parent relationship**.

The `traceparent` above is kept fixed intentionally for syntax testing; **never reuse one fixed trace ID across production requests**, or unrelated operations will merge.

### 17.3. Testing a Malformed Inbound `traceparent`

```bash
curl --http1.1 \
  -H 'traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01' \
  -D - \
  'https://api.example.test/health'
```

Per W3C rules, an all-zero trace ID is invalid. The system should ignore it or start a fresh context per policy—**never grant privileges**, never crash, and never allow log injection. `/health`'s HTTP response belongs to the endpoint itself; do not expect `400` purely because a trace header was malformed.

### 17.4. Testing Against MDC Leakage Across Requests

In a test environment with a reusable thread pool:

1. Send request A and verify logs show `request_id=A`.
2. Finish A.
3. Send request B and log `request_id=B` on the same worker thread if possible.
4. Verify no log line for request B ever carries `request_id=A`.

For Spring `@Async`/Reactor, add separate context-propagation tests; ThreadLocal/MDC scopes must close or be bridged via proper integration.

### 17.5. Testing the HTTP → Broker → Worker Chain

A solid integration test:

1. POST to create an order with a server-managed correlation ID.
2. Capture trace context at the producer span.
3. Publish the event with context headers/properties per contract.
4. Have the consumer extract parent/link context.
5. Have the consumer start a new span and log event ID, correlation ID, and outcome.
6. Intentionally retry the message; verify distinct attempt spans.
7. Verify no tokens/PII leak into baggage, spans, or logs.
8. Verify the workflow still succeeds when the tracing exporter is temporarily unavailable.

**Do not test merely by grepping one trace ID string**; verify span relationships, context creation points, and async/retry states.

### 17.6. Testing Trace Completeness and Sampling

With an auto-instrumented service, simulate:

- A successful request across 3 services.
- A request failing at the third downstream hop.
- A request canceled by the client.
- One service failing to propagate context.
- Collector dropping spans.

Inspect **which spans appear, which hops are missing and why**, while confirming HTTP metric counts and error rates stay accurate. Fewer traces in the UI than total requests under sampling is not automatically a bug.

### 17.7. Testing Privacy and Metric Cost

Send multiple raw URLs with varying IDs and hypothetical sensitive query values:

```text
/v1/files/1/download?sig=secret-a
/v1/files/2/download?sig=secret-b
/v1/files/3/download?sig=secret-c
```

Verify:

- Metric labels **do not** include `sig` or file ID.
- Span names use route templates or bounded operation names.
- Logs redact raw query values.
- `baggage` does not carry secrets to external services.
- Telemetry cardinality and ingestion cost stay flat rather than scaling with IDs.

### 17.8. Testing Proxy vs. Origin Status Handling

Create a 3-second origin handler behind a 2-second gateway timeout in a test environment. You may observe gateway `504` while the origin later logs `200` or a connection error depending on implementation. The goal is to **correlate the request/trace and understand each observer**, not force the two statuses to match.

## 18. Practice Scenarios with Answers

### Exercise 1 — What Question Does a Request ID Answer?

A customer provides `X-Request-ID: gw-91` after encountering `503`. What is this ID best used to find?

**Answer:** Logs and events for the request to which the gateway attached that ID per contract. It does not by itself prove which service failed, is not an authentication token, and is not necessarily a trace ID.

### Exercise 2 — Correlation ID vs. Request ID

A checkout involves an HTTP POST, publishing an event, and sending an email 5 minutes later. Should one request ID replace all other identifiers?

**Answer:** No. Keep a **checkout-scoped correlation ID** to link the workflow, request IDs for HTTP attempts, and event/delivery IDs for messages.

### Exercise 3 — How Long Is a Trace ID?

In W3C `traceparent` version `00`, how many bytes and hex characters does a trace ID have?

**Answer:** **16 bytes = 128 bits = 32 lowercase hex characters**. All-zero is invalid.

### Exercise 4 — How Long Is a Span ID?

In the same version, how many bytes and hex characters does a parent/span ID have?

**Answer:** **8 bytes = 64 bits = 16 lowercase hex characters**. All-zero is invalid.

### Exercise 5 — Parsing `traceparent`

Analyze:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

**Answer:** `00` is version, the 32-hex part is trace ID, the 16-hex part is parent span ID, and `01` is flags with the sampled bit set. It is neither a credential nor a business ID.

### Exercise 6 — Length of Version `00` `traceparent`

How many characters is a standard version `00` `traceparent` value, excluding the header name and colon?

**Answer:** **55 characters**: `2+1+32+1+16+1+2 = 55`.

### Exercise 7 — All-Zero Trace ID

A request carries:

```http
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
```

Is the context valid?

**Answer:** **No**, because the trace ID is all zeros. Tracing middleware must reject/ignore invalid contexts per spec/policy rather than treating this as a valid trace.

### Exercise 8 — All-Zero Parent ID

The trace ID is valid, yet `parent-id` consists of 16 `0`s. Can it be used as a remote parent span ID?

**Answer:** **No** under version `00`; an all-zero parent ID is invalid. The SDK/propagator should discard the invalid context or apply an appropriate fallback.

### Exercise 9 — Do Caller and Callee Share a Span ID?

Gateway sends `traceparent` with parent-id `00f067aa0ba902b7`, and `order-service` creates a server span. Which ID should the server span use?

**Answer:** **A new span ID**, with its parent linking to `00f067aa0ba902b7`. If continuing the trace, the trace ID remains the same per propagation policy.

### Exercise 10 — Does `sampled=01` Guarantee the Trace Was Saved?

The header has trace-flags `01`, yet the tracing UI finds no trace. Can we be sure the server never processed the request?

**Answer:** No. Sampling flags do not guarantee the collector/exporter/backend retained the data; the request may still have been processed. Check the telemetry pipeline, retention, and search scope.

### Exercise 11 — Does `sampled=00` Mean the Request Failed?

A GET with trace-flags `00` returns `200`. Is that contradictory?

**Answer:** No. `00` simply leaves the sampled bit unset; it **carries no HTTP success/failure semantics**.

### Exercise 12 — What Is `tracestate`?

Should we put a bearer token in `tracestate` so downstream services can read it easily?

**Answer:** No. `tracestate` is for tracing vendor/system context per spec, never a channel for secrets or authentication.

### Exercise 13 — Does `baggage` Grant Permissions?

A client sends `baggage: tenant.id=admin`. Should the server allow downloading files of tenant `admin`?

**Answer:** No. Baggage is untrusted context; tenant identity must come from verified authentication/authorization.

### Exercise 14 — Request ID vs. Idempotency Key

A client retries a POST payment using the same `X-Request-ID`. Is that enough to guarantee only one payment is created?

**Answer:** No. A request ID only aids lookup; you need an **idempotency contract** and server deduplication/transaction logic.

### Exercise 15 — One HTTP Request, Two Upstream Attempts

A gateway retries across two origin instances. Should it create two client spans or reuse one span ID and overwrite its status?

**Answer:** Model **each upstream attempt as its own operation/span** with appropriate attempt metadata. Never share one span ID across two independent attempts.

### Exercise 16 — Gateway `504`, Origin `200`

Gateway times out at 2 seconds; origin runs for 3 seconds and returns `200`. Are differing statuses in the two access logs a telemetry bug?

**Answer:** Not necessarily. Each hop records its own response/timeout; traces and correlation IDs connect and explain them.

### Exercise 17 — Is Nginx `$request_id` a W3C Trace ID?

Nginx generates `$request_id` and forwards `X-Request-ID`. Does the system now automatically have distributed tracing?

**Answer:** Not yet. You also need W3C propagators/instrumentation creating spans, parent relationships, and exporters; a request ID alone is not enough.

### Exercise 18 — Cache Hit Without an Origin Span

The CDN serves `GET /assets/logo.png` from cache, and the origin has no trace/span. Was the trace definitely lost?

**Answer:** No. The origin never received the request; edge logs/traces are the meaningful observation point.

### Exercise 19 — How Many Requests Does a Redirect Create?

A client calls GET `/latest`, gets `302`, and then calls GET `/v8`, getting `200`. How many HTTP requests occurred?

**Answer:** **Two requests**. Each can have its own request ID; correlation/tracing links them per policy. The `302` response is not the final file body.

### Exercise 20 — Keep-Alive and IDs

Ten HTTP/2 requests share one connection. Should the connection ID serve as the request ID for all ten?

**Answer:** No. A connection multiplexes multiple streams/requests; request IDs must identify requests or attempts, not sockets.

### Exercise 21 — Fan-Out to Three Workers

One event triggers email, analytics, and inventory consumers. Should all three share the same span ID?

**Answer:** No. Each processing operation gets its own span; they may share correlation ID/event ID and appropriate parent/links.

### Exercise 22 — Fan-In from Multiple Sources

A worker aggregates results from three messages with different parent contexts. Should it declare three parent span IDs on one span?

**Answer:** No. A span normally has at most one parent; use **span links** to represent multiple causal sources under appropriate messaging conventions.

### Exercise 23 — Message Retries

The broker redelivers a message three times. Must the event ID change on every retry to trace them?

**Answer:** The event/message identity can stay unchanged; use a **delivery attempt ID/counter** and distinct processing spans to separate each attempt. Do not confuse event ID with attempt ID.

### Exercise 24 — Worker Runs Ten Minutes Later

A notification job starts ten minutes after HTTP `201`. Should the POST server span stay open for ten minutes just to capture the email outcome?

**Answer:** Not by default. The HTTP request already finished; use linked traces/spans or a workflow correlation ID for the async stage. Avoid unbounded trace lifetimes due to cost and lifecycle issues.

### Exercise 25 — MDC and `CompletableFuture`

MDC has `request_id=gw-91` on the servlet thread; a `CompletableFuture` task on another worker thread does not see it. Why?

**Answer:** MDC is typically thread-bound and does not propagate automatically. Use a context-aware executor/logging integration and proper scope management.

### Exercise 26 — Forgetting `MDC.remove`

A servlet filter puts request ID A into MDC and forgets to clear it after the request finishes. The thread then handles request B. What is the risk?

**Answer:** **Context leakage**: logs for B may carry A's ID. Use `try/finally` or proper scope-management mechanisms.

### Exercise 27 — Global Static Trace ID

To "avoid losing traces," a developer creates `static String currentTraceId`. Is this safe for a service handling concurrent requests?

**Answer:** No. A shared static variable will be overwritten across concurrent requests, mixing traces across users/tenants. Use scoped Context propagation across scopes and threads.

### Exercise 28 — Manual Tracing Alongside Auto-Instrumentation

A Java agent already instruments `HttpClient`, yet a developer adds manual HTTP client spans and header injection. What can go wrong?

**Answer:** Duplicate spans or overlapping context injection. Choose one consistent instrumentation strategy and test parent relationships.

### Exercise 29 — Valid Code, Yet No SDK

An app imports OpenTelemetry API without configuring an SDK/agent. `Span.current().getSpanContext()` is invalid. Why?

**Answer:** The API acts as a no-op without a configured tracing provider. Importing the API alone does not generate or export traces.

### Exercise 30 — Span Status vs. HTTP Status

HTTP returns `404`. Should span status store the numeric `404`?

**Answer:** No. OpenTelemetry span status uses UNSET/OK/ERROR per API; HTTP status belongs in its dedicated attribute. Whether `404` counts as ERROR depends on semantic conventions and context.

### Exercise 31 — Log Has Trace ID, Trace UI Is Empty

A log entry contains a valid trace ID, yet the UI shows no trace. Should the log be discarded as "invalid"?

**Answer:** No. The span may be unsampled, dropped by an exporter, expired from retention, or outside the current search scope. Check the pipeline.

### Exercise 32 — Error Rate from Sampled Traces

A service keeps 1% of traces and finds 5 error traces. Can we deduce the exact `5xx` count is 500?

**Answer:** No. Sampling is not guaranteed uniformly random or error-proportional, and 5 traces cannot yield exact totals. Use reliable HTTP request metric counters.

### Exercise 33 — Trace ID as a Prometheus Label

A system serves one million requests, each with a new trace ID. Should `trace_id` be a label on a latency histogram?

**Answer:** No. That creates cardinality proportional to requests times histogram buckets. Keep labels bounded to route template/method/status; look up IDs in logs/traces.

### Exercise 34 — Raw Path as Span Name

A span is named `GET /v1/users/alice@example.test/orders?token=SECRET`. What is wrong?

**Answer:** High cardinality and PII/token exposure. Use `GET /v1/users/{userId}/orders` or the matching route template, never raw queries.

### Exercise 35 — Must Malformed `traceparent` Return HTTP 400?

A client sends a wrong-length `traceparent` on an otherwise valid business GET request. Must the API return `400 Bad Request` solely for the invalid trace context?

**Answer:** No. Tracing middleware can ignore invalid context or start a fresh trace per policy; do not conflate telemetry parsing issues with business payload errors.

### Exercise 36 — `X-Request-ID` with Newlines

A client sends an ID containing newline characters and the logger interpolates it verbatim into logs. What is the risk?

**Answer:** Log injection/forged log lines, or even breaking parsers. Generate/validate bounded IDs and apply structured JSON escaping and redaction.

### Exercise 37 — Browser Receives `206`, Then Aborts Download

The trace shows a `206` server span, yet the client's file is missing 20 MiB. Does the trace ID guarantee file integrity?

**Answer:** No. You need `Content-Range`, actual bytes, stream outcome, strong validators, and contract checksums; tracing only links operations.

### Exercise 38 — Client Sends Tenant via Baggage

An unauthenticated caller sends `baggage: tenant.id=t-1` and requests `/v1/tenants/t-1/files`. Can baggage bypass object-level authorization?

**Answer:** No. Tenant identity and permissions must be verified through authentication/authorization; baggage is untrusted context.

### Exercise 39 — Can Span Durations Always Be Added?

A trace shows two parallel worker spans taking 2 seconds each. Can we conclude the user waited 4 seconds by adding 2+2?

**Answer:** No. Spans can **overlap**. Workflow elapsed time requires clear start/end milestones, queue delay, and completion status.

### Exercise 40 — Designing a Log Entry for a Traced Request

At origin, `GET /v1/files/f-42` returns `206` after 150 ms; internal request ID is `req-42`, with the standard example trace ID. Show an appropriate log structure.

**Illustrative answer:**

```json
{
  "observer": "origin",
  "request_id": "req-42",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "b7ad6b7169203331",
  "method": "GET",
  "route": "/v1/files/{id}",
  "status": 206,
  "duration_ms": 150.0,
  "duration_scope": "origin_request_completion",
  "response_body_bytes_sent": null,
  "outcome": "complete"
}
```

`response_body_bytes_sent=null` indicates **no reliable byte measurement in the app**, distinct from 0 bytes. If origin instrumentation actually measures bytes, plug in the measured value. Never put raw file IDs, queries, or tokens in metric labels; `outcome=complete` is only valid if the measuring point genuinely knows the request/stream completed.

## 19. Checklist for Implementing Request IDs and Distributed Tracing

| Check | Target requirement |
|---|---|
| Are request ID, correlation ID, and trace ID distinguished? | Each field has clear scope, lifecycle, and owner. |
| Is "one HTTP request" vs "one workflow" defined? | Retries, redirects, and async steps are not ambiguously conflated. |
| Is internal request ID generation strong? | Appropriate length/entropy/collision policy; never use user IDs. |
| Is `X-Request-ID` understood as non-mandatory? | Recognized as a convention, not assumed universal across proxies. |
| Does ingress handle untrusted external IDs? | Validates/replaces, caps bytes/chars, handles duplicates. |
| Is a public support ID returned in responses when needed? | Leaks no secrets; log lookups enforce RBAC. |
| Is log injection prevented? | Structured escaping, length limits, sanitized raw header values. |
| Which standard does trace context follow? | W3C `traceparent`/`tracestate` or explicit migration contract. |
| Is version `00` Trace ID valid? | 32 lowercase hex chars, non-zero. |
| Is Parent/Span ID valid? | 16 lowercase hex chars, non-zero. |
| Is the sampled flag handled properly? | Never treated as auth, success, or export guarantee. |
| Are malformed inbound `traceparent` headers handled safely? | No crashes, no auth bypass, no fabricated contexts. |
| Does the callee generate a new span ID? | Never copies incoming parent ID as its own server span ID. |
| Does outbound HTTP inject context? | Uses appropriate SDK/agent/propagator without duplicate headers. |
| Does Spring MVC/server instrumentation match lifecycle? | No duplicate HTTP spans; status/duration have clear scope. |
| Do async/WebFlux paths propagate context? | Preserved across executors/schedulers with scope cleanup. |
| Is MDC cleared/restored? | No ID leaks across requests reusing pooled threads. |
| Is MDC distinguished from W3C propagation? | MDC enriches logs only; not a standard HTTP carrier. |
| Does broker messaging propagate via headers/properties? | Follows messaging semantics; no context stuffed into PII payloads. |
| Does fan-out create distinct processing spans? | Multiple workers never share a single span ID. |
| Do fan-in/batches use links where appropriate? | Never fabricate multiple direct parents for one span. |
| Are event IDs and delivery attempts distinguished? | Clear broker retry/DLQ logs and idempotent handling. |
| Do multi-hour workflows have sensible trace boundaries? | Correlation IDs/span links used instead of infinite traces. |
| Is tracing kept separate from idempotency keys? | Yes; transaction/dedupe contracts remain independent. |
| Do gateway retries include attempt metadata? | Multiple origin attempts are not counted as multiple user requests. |
| Do redirects enforce outbound context/credential policies? | No tokens or baggage leaked across origins. |
| Are CDN cache hits observed at the edge? | No origin span expected when origin was never called. |
| Are WAF/ingress rejections logged? | Pre-origin 403/413/431 carry edge IDs/outcomes. |
| Are per-hop HTTP statuses kept distinct? | Gateway `504` is not forced to match origin `200`. |
| Are transport failures without final status logged separately? | Never fill in fake HTTP statuses. |
| Are streaming `200`/`206` statuses not mistaken for full transfer? | Track outcome/bytes/integrity where required. |
| Is resource/service identity stable? | `service.name`, environment/version set per policy. |
| Do span names use bounded routes? | No raw URLs, user IDs, filenames, or query tokens. |
| Is span status separated from HTTP status code? | Mapped per instrumentation conventions, not raw numbers. |
| Is `tracestate` used properly? | No secrets or business payloads. |
| Does `baggage` enforce an allowlist and trust policy? | Untrusted values never used for ACLs/tenants. |
| Does the tracing backend enforce RBAC/tenant isolation? | Trace IDs never grant log access on their own. |
| Are retention and redaction policies enforced? | Protects PII/tokens prior to export. |
| Are sampling and collector dropped spans monitored? | Do not claim full traces solely from the sampled bit. |
| Do metrics maintain low cardinality? | Never attach `request_id`/`trace_id`/raw path as labels. |
| Do HTTP metrics count requests/errors independently of sampling? | Never use sampled trace counts as total requests. |
| Are gateway → service → broker integration tests in place? | Parent/links, attempt IDs, logs, and errors verified. |
| Are malformed headers and async leaks tested? | No crashes, no log injection, no mixed IDs. |
| Are telemetry exporter failures handled gracefully? | HTTP services stay up; drop metrics/alerts fire. |

## Key Takeaways

**Request IDs locate a single HTTP hop; correlation IDs connect a workflow; trace IDs link a trace's spans; span IDs identify individual operations.** They can appear together in one log yet **do not automatically substitute for one another**, and none of them are **authentication credentials**. Correlation IDs can outlive HTTP requests; starting a new trace with span links is often better than stretching one trace across queues for days.

**W3C `traceparent` carries trace context via a trace ID, parent ID, and flags**, allowing callers and callees to build parent–child spans. Callers inject active context; callees extract it and start a **new span ID**. `tracestate` carries tracing vendor state; `baggage` propagates separate key/value data and must be tightly controlled—never carrying secrets or granting privileges from caller-supplied values.

**Useful tracing also depends on instrumenting HTTP and async lifecycles properly:** gateway retries, redirects, cache hits, proxy timeouts, thread pools, Reactor, broker fan-out/fan-in, and interrupted streams all affect logs, statuses, and span trees. Never force a gateway `504` to match an origin `200` or assume a valid trace ID proves a file downloaded completely. Use **logs to inspect requests**, **metrics for rate/latency/error distributions**, and **traces for cross-operation causality**, always clarifying each measurement's observer and scope.

**For safety,** generate/validate IDs at trusted boundaries, keep trace/request IDs out of metric labels, never log queries/tokens/PII, secure tracing backends with RBAC/tenant isolation, cap baggage/header sizes, and monitor sampling and exporter health. Tracing aids incident investigation, **yet never replaces idempotency, authorization, checksums, or retention policies**.

**References:** W3C *Trace Context* (`traceparent`, `tracestate`, propagation); W3C *Baggage*; OpenTelemetry *Context*, *Traces*, *Semantic Conventions*, *Java API/SDK/Instrumentation*, and *Collector*; RFC 9110 (*HTTP Semantics*: methods/statuses/headers); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); Spring Boot/Micrometer Tracing docs, Java `HttpClient`, Servlet async lifecycle, and Nginx `$request_id`/access logging. When implementing, verify against your **exact SDK, framework, gateway, propagator, sampling policy, and trust boundaries**.
