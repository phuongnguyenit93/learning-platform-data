# Correlation IDs and Trace Context Across Multiple Systems

## 1. A Request Passes Through Five Services: How Do We Know Where an Error Originated?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. The contract does not only specify what a request sends and what a response returns: when a request travels through a gateway, business services, databases, queues, and workers, operations teams must also know **which processing chain occurred, where it ran, and how long each step took**.

Suppose a user sends:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: create-order-intent-81
Content-Type: application/json

{"customerId":"CUS-81","items":[{"sku":"BOOK-42","quantity":2}]}
~~~

The execution path might look like:

~~~mermaid
flowchart LR
    C["Client"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    O --> Q["Event Broker"]
    Q --> W["Notification Worker"]
    W --> E["Email Provider"]
~~~

When a `504 Gateway Timeout` response appears, logs from each component are typically written on **different machines**, even across different cloud accounts. The on-call engineer's questions are:

- Which request did the Gateway receive?
- Did Order Service actually create an operation?
- At which leg did Inventory or Payment slow down?
- Did retries cause **two attempts**?
- Did the Worker receive an event after the HTTP response timed out?
- Are we looking at logs for **the same user request**, or accidentally mixing two separate requests?

**Correlation IDs** link records sharing the same context. **Distributed trace context** creates and connects **spans**, allowing observation of call relationships, latencies, and branching across systems. The two mechanisms complement each other yet **are not synonymous**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **correlation ID, request ID, trace ID, span ID, operation ID, and idempotency key**.
2. Understand the structure of **W3C Trace Context** (`traceparent` and `tracestate`) alongside the role of `baggage`.
3. Propagate trace context across **clients, gateways, HTTP/gRPC services, message brokers, and workers**.
4. Build a **span tree**, handling fan-out, retries, async boundaries, and span links.
5. Attach trace IDs/correlation IDs to **structured logs** and combine traces with metrics to investigate incidents.
6. Design rules for **trust boundaries, input validation, PII/secret protection, and log redaction**.
7. Test propagation, sampling, error paths, and ensure observability **never replaces authorization, idempotency, or business status**.

## 2. Concept Map: Six Commonly Confused IDs

| Type | What does it identify? | Typical scope | Used for permissions or deduplication? |
| --- | --- | --- | --- |
| **Correlation ID** | Groups logs/events belonging to an investigation context | Organization-defined: request, workflow, or task chain | **No** |
| **Request ID** | One request/attempt at an HTTP receiving boundary | One ingress hop or end-to-end if actively propagated | **No** |
| **Trace ID** | One distributed trace | Multiple related spans within a trace | **No** |
| **Span ID** | One unit of work within a trace | One span at a time | **No** |
| **Operation/job ID** | Stateful business record or task | Persists across retries and after the HTTP request ends | Can be used to **look up status**, yet still requires AuthZ |
| **Idempotency key** | Identifies **a write intent to prevent duplicate execution** per policy | One logical operation within a defined scope/retention | Used for idempotency handling, **not** a tracing ID |

### 2.1. Correlation IDs Have No Universal Mandatory Format

A system may use custom headers:

~~~http
X-Correlation-ID: corr-7dd2a8e3d5
~~~

or:

~~~http
X-Request-ID: req-8a84b10e
~~~

`X-Correlation-ID` and `X-Request-ID` are **header names by convention**, not a protocol standard mandating uniform semantics, TTL, or format across all APIs. Therefore, **publish**:

- Where is the ID generated?
- May the caller pass in an ID?
- Across which hops is the ID preserved?
- How many request IDs can one logical workflow contain?
- Do response headers echo the ID?
- Must the ID be opaque and have format/length limits?

### 2.2. Gateway Request ID Differs from Operation ID

Example:

~~~text
req-81: first POST /orders     -> 504, client uncertain of result
req-82: retry POST /orders     -> 200, operation already exists
op-91:  Order creation operation created once
~~~

Two HTTP requests may have **two request IDs**, yet map to **one operation ID** via the idempotency policy. Conflating request ID with operation ID makes retries hard for clients to understand and makes it hard for servers to prove only one business effect occurred.

### 2.3. Trace ID Is Not Operation ID

A trace may end when the HTTP response is sent, while a payment operation runs for minutes. Conversely, one operation can span **multiple traces** during:

- Client polling.
- Worker event retries at a later time.
- Periodic system reconciliation.
- User status lookup requests.

To connect them, put **operation ID** in log/span attributes or use **span links** when appropriate, rather than forcing all requests into an unbounded trace.

### 2.4. Do Not Treat These IDs as "Credentials"

Even if a correlation ID is a hard-to-guess UUID, it **does not prove resource ownership**. Given:

~~~http
GET /v1/order-operations/OP-91 HTTP/1.1
X-Correlation-ID: corr-7dd2a8e3d5
~~~

the server must still check authentication, tenant, and authorization. Knowing a request ID or trace ID **does not grant** the caller access to orders, logs, or operations.

## 3. Traces, Spans, and Parent–Child Relationships

### 3.1. What Is a Distributed Trace?

A **distributed trace** is a set of contextually related spans representing a distributed workflow. Each **span** records an activity with start/end times, name, span context, and optional attributes, events, and status.

Example:

~~~text
Trace T (trace_id = 4bf92f...)
|
+-- gateway SERVER span
    |
    +-- order-service SERVER span
        |
        +-- inventory HTTP CLIENT span
        |   +-- inventory SERVER span
        |
        +-- payment HTTP CLIENT span
        |   +-- payment SERVER span
        |
        +-- message PRODUCER span
            +-- notification CONSUMER/PROCESS span (may follow another policy)
~~~

This diagram is an **example**, not a requirement that every system produce the same number of spans. In practice, a trace may miss spans due to instrumentation, sampling, timeouts, export errors, or async boundaries.

### 3.2. Every Span Has Its Own ID

A span context typically includes:

- **Trace ID**: identifies the trace.
- **Span ID**: identifies the current span.
- **Trace flags**: at minimum carries sampling information per standard.
- **Trace state**: metadata for distributed tracing vendors/systems.

A span may have a **parent span** if context was propagated and a parent–child relationship was chosen.

### 3.3. Why Is Span ID Needed If Trace ID Already Exists?

If Order Service calls Inventory and Payment in parallel, both branches share the same trace ID. Yet to compute **which branch caused latency**, span IDs/parent relationships are needed:

~~~mermaid
flowchart TD
    A["Trace T: Order request"] --> B["Gateway span"]
    B --> C["Order Service span"]
    C --> D["Inventory client/server spans"]
    C --> E["Payment client/server spans"]
    C --> F["Publish event span"]
~~~

Trace ID shows which spans belong to the same trace; span ID and parent relationships construct the **structural hierarchy**.

### 3.4. Span Durations Do Not Automatically Sum to Total Request Time

If Inventory takes 80 ms and Payment takes 120 ms **in parallel**, the two spans have a summed duration of 200 ms, yet the critical path for these two tasks may be only around 120 ms, aside from overhead.

Do not blindly add all span durations to conclude end-to-end latency. Inspect the **timeline, concurrency, and critical path**.

### 3.5. A Span Can Record Events and Status

Example of a client span:

~~~text
Span name: POST /v1/payments
Kind: CLIENT
Attributes:
  http.request.method = POST
  server.address = payment.internal
  http.response.status_code = 504
Event:
  timeout waiting for downstream
Status:
  ERROR (per instrumentation rules)
~~~

Naming and attribute conventions depend on the tool's semantic conventions version (e.g., OpenTelemetry). **Do not hardcode all label keys** without checking the library/SDK in use.

## 4. Correlation ID: Designing an ID Searchable in Logs

### 4.1. Generating a Correlation ID When Missing at Ingress

At the API gateway, middleware can:

1. Read the `X-Correlation-ID` header if the API supports it.
2. Validate format, length, and allowed characters.
3. Apply trust policy: accept a valid ID or generate a new ID.
4. Put the normalized value into the **request context**.
5. Write it into structured logs.
6. Propagate it onward per the convention agreed with downstreams.
7. If permitted by the contract, echo the ID in the response.

Example:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
X-Correlation-ID: corr-7dd2a8e3d5
Location: /v1/order-operations/OP-91

{"operationId":"OP-91","state":"queued"}
~~~

This helps callers report the **correlation ID** to the support team, yet **does not guarantee** every log was collected or every span exists.

### 4.2. Header Naming Must Be Consistent

A system having:

~~~text
Gateway:      X-Request-ID
Orders:       X-Correlation-ID
Payments:     X-Trace-ID
Notifications: requestId (in body)
~~~

can split a single processing chain across four names. Define a **mapping document**:

| Boundary | Inbound field | Internal context key | Outbound field |
| --- | --- | --- | --- |
| Public HTTP | `X-Correlation-ID` (optional) | `correlation_id` | `X-Correlation-ID` |
| Internal HTTP | `X-Correlation-ID` | `correlation_id` | `X-Correlation-ID` |
| Queue message | `correlation_id` metadata | `correlation_id` | Metadata |
| Worker logs | Metadata | `correlation_id` | Logs/events when needed |

Header/custom metadata names here are **convention examples**. If the whole organization uses another name, prioritize **having a unified contract over renaming arbitrarily**.

### 4.3. One Request ID Per Hop or End-to-End?

Both options can make sense:

**Strategy A — one ID across multiple hops:**

~~~text
API Gateway -> Orders -> Inventory -> Payment
correlation_id: corr-81
~~~

**Strategy B — per-hop request IDs + parent correlation:**

~~~text
Gateway request_id=req-gw-81
Order request_id=req-ord-82, correlation_id=corr-81
Payment request_id=req-pay-83, correlation_id=corr-81
~~~

Strategy B distinguishes each hop/attempt, yet requires logs to record both the **shared correlation ID and local request ID**. Strategy A is simpler for linear investigation, yet cannot replace span IDs for distinguishing **parallel fan-out**.

### 4.4. Do Not Use User ID as Correlation ID

Wrong:

~~~text
X-Correlation-ID: email-user@example.com
~~~

Correlation IDs should be **opaque, containing no PII**, avoiding putting unnecessary information into logs, dashboards, tickets, and HTTP responses.

### 4.5. Size and Character Limits

A client must not send an arbitrary megabyte-long ID and force every service to log it verbatim. You must:

- Limit length.
- Accept only safe characters/formats.
- Block control characters, carriage-return/line-feed, and header injection.
- Have a fallback to generate a new ID for invalid inbound IDs.
- Never use the ID as a raw log field name, SQL clause, or metric label.

A specific limit like **64 or 128 characters** is an implementation decision, **not a universal standard for all correlation IDs**.

## 5. W3C Trace Context: `traceparent` and `tracestate`

Unlike custom correlation IDs, **W3C Trace Context** defines an interoperable way to pass trace context over HTTP between different tracing systems.

Two core HTTP headers:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor1=opaque-value,vendor2=other-value
~~~

`traceparent` carries the standard IDs and flags needed to link traces; `tracestate` can carry extended information for tracing systems under their own rules. Not every request needs `tracestate`.

### 5.1. Structure of `traceparent` (version 00)

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             ^^ ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^^^^ ^^
             |  |                                |                |
          version    trace-id                    parent-id       trace-flags
~~~

For version `00`:

| Component | Length | Meaning |
| --- | --- | --- |
| `version` | 2 hex chars | Format version; `00` is the version defined in the example |
| `trace-id` | 32 hex chars (16 bytes) | Global trace identifier; must not be all zeros |
| `parent-id` | 16 hex chars (8 bytes) | ID of the outgoing span/context; must not be all zeros |
| `trace-flags` | 2 hex chars (1 byte) | Flag bits; the least significant bit is used for **sampled** |

Example:

~~~text
trace-id  = 4bf92f3577b34da6a3ce929d0e0e4736
parent-id = 00f067aa0ba902b7
flags     = 01
~~~

The `trace-id` and `parent-id` here are **illustrative values** and should not be reused as fixed constants in production or external test data as if they were real random IDs.

### 5.2. Do Not Confuse `parent-id` with Trace ID

On an outbound request, `parent-id` is the **span ID of the context the caller is propagating**. The receiver creates its own span and links it to that parent context per instrumentation policy.

Example:

~~~text
Orders CLIENT span:
  trace_id = T
  span_id  = A

Outgoing HTTP header:
  traceparent: 00-T-A-01

Payments SERVER span:
  trace_id  = T
  span_id   = B
  parent_id = A
~~~

When Payments calls another service, the outbound `parent-id` corresponds to the active span context at the new call, **not keeping value A fixed** across the entire chain.

### 5.3. Sampled Flag

Example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Bit `0x01` of `trace-flags` usually indicates **sampled**. The value `00` illustrates the sampled flag unset. However:

- This is a **sampling signal**, not proof the trace will be stored.
- SDKs/samplers and collectors may make different decisions per policy.
- Spans can be lost due to export timeouts/drops/buffers, not only sampling.
- Tracing flags neither grant permissions nor alter business behavior.

Do not conclude "no trace means the request did not happen."

### 5.4. What Role Does `tracestate` Play?

~~~http
tracestate: vendor1=opaque-value,vendor2=other-value
~~~

`tracestate` carries **tracing-related metadata** shared among multiple tracing systems within standard bounds, such as vendor sampling/parent context information. Application contracts **should not use `tracestate` to store tenant identity, access tokens, PII, or business commands**.

Do not automatically trust every string in `tracestate`; it is still a header that may come from an untrusted caller.

### 5.5. Receiving Invalid Headers

An invalid `traceparent`:

~~~http
traceparent: 00-00000000000000000000000000000000-0000000000000000-01
~~~

because the trace ID and parent ID are all zeros. The propagation layer typically **does not use an invalid context as a parent**, and starts a new trace per policy.

Receiving a malformed trace header **does not necessarily require rejecting the whole business request**; that is an HTTP boundary/security policy decision. However, never copy raw invalid input verbatim into internal trace IDs, logs, or storage.

### 5.6. Trace Headers Are Also Untrusted Input

Even a **well-formatted** `traceparent` can be deliberately chosen by a client. Therefore:

- Do not treat trace IDs as secrets.
- Do not use tracing context for authorization decisions.
- You may **restart the trace** or normalize context at untrusted boundaries per policy.
- Limit trust/metadata and prevent sampling abuse per policy.

## 6. `baggage`: Propagating Application Context Separate from Trace Identity

**W3C Baggage** is a mechanism for propagating key–value pairs across hops, often used with distributed tracing/telemetry. Example:

~~~http
baggage: deployment.environment=staging,feature.variant=blue
~~~

Do not confuse them:

| Header/context | What it should contain | What not to do |
| --- | --- | --- |
| `traceparent` | W3C trace/span identity and flags | Insert user ID/email/token |
| `tracestate` | Standard vendor tracing metadata | Use as business data or permissions |
| `baggage` | Intentional, non-sensitive context keys | Pass secrets/PII/trusted identity |
| Custom correlation header | Opaque ID for log lookup | Use as access token or idempotency key |

### 6.1. Propagated Baggage Can Cross Many Boundaries

When Orders calls Payment and then a third-party API, baggage may be forwarded onward if auto-instrumentation injects all baggage. Therefore:

- Do not put access tokens, session cookies, emails, phone numbers, or addresses into baggage.
- Allowlist only truly necessary keys.
- Strip baggage when leaving the trust domain if needed.
- Bound size and cardinality.
- Never use caller-sent baggage to **override verified tenant scope**.

### 6.2. Baggage Is Not a Store for Authorization

Wrong:

~~~http
baggage: tenant=ACME,role=admin,permission=all
~~~

if services trust these values to bypass permission checks.

Better:

~~~text
Trusted authentication context:
  principal = verified identity
  tenant = verified membership/context

Tracing baggage:
  feature.variant = blue (controlled, non-sensitive)
~~~

### 6.3. Do Not Blindly Use Baggage as Metric Labels

Attaching every baggage key to every metric can cause **high cardinality**, raising costs and degrading observability quality. Pick bounded-cardinality attributes (e.g., environment, route template, outcome), never raw trace IDs or user IDs as time-series labels.

## 7. Lifecycle of Trace Context as an HTTP Request Passes Through a Gateway

### 7.1. Basic Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant I as Inventory Service
    C->>G: POST /orders + traceparent(optional)
    G->>G: Extract/validate trace context
    G->>O: HTTP + propagated traceparent
    O->>O: Create SERVER span
    O->>I: HTTP + child CLIENT span context
    I->>I: Create SERVER span
    I-->>O: Inventory result
    O-->>G: 201/202/error
    G-->>C: HTTP response + optional correlation ID
~~~

If the client sends no context, the gateway or ingress service can **create a new root trace context**. If valid context arrives, the layer can continue it per trust policy.

### 7.2. Extract, Start Span, Inject, End Span

Typical middleware/instrumentation:

~~~text
On incoming HTTP request:
  inboundContext = propagator.extract(request.headers)
  activeContext = applyTrustPolicy(inboundContext)
  serverSpan = tracer.startSpan("HTTP SERVER", parent=activeContext)

  in scope(serverSpan):
      call handler
      for each outbound HTTP request:
          clientSpan = tracer.startSpan("HTTP CLIENT")
          propagator.inject(outbound.headers, clientSpan.context)
          perform request
          close clientSpan

  record response status/exception as appropriate
  close serverSpan
~~~

This is **pseudocode**, not the exact API of a specific language or SDK. OpenTelemetry libraries often provide auto-instrumentation for HTTP servers/clients; avoid **creating duplicate spans** when combining auto-instrumentation with manual wrapping of the same request.

### 7.3. Do Not Treat the Response as a Standard Channel for Forwarding `traceparent`

The common W3C Trace Context model **propagates headers on outbound requests**. Returning a trace ID/correlation ID to callers is a controlled **custom response header** choice, e.g.:

~~~http
HTTP/1.1 201 Created
X-Correlation-ID: corr-7dd2a8e3d5
~~~

Do not assume every service automatically returns `traceparent` in responses or that every client has permission to query traces using that header.

### 7.4. Propagation Must Follow the Active Execution Context

If an application calls a downstream using a thread pool/task pool and loses the active context, the request may lack `traceparent` or carry the wrong parent. This is a common instrumentation bug: requests still succeed, yet the trace **breaks into disconnected branches**.

## 8. Relationship Between HTTP Correlation ID and W3C Trace ID

A request may carry both:

~~~http
X-Correlation-ID: corr-7dd2a8e3d5
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

### 8.1. Why Keep Both?

- **Correlation ID** helps support, audits, logs, or legacy systems lacking tracing.
- **Trace ID** is standardized, convenient for span-based distributed tracing systems.
- **Request ID** at the gateway helps distinguish retries and individual attempts.
- **Operation ID** remains necessary for async workflows and durable side effects.

### 8.2. Can Trace ID Be Used as Correlation ID?

You can choose to **use trace ID as the primary lookup key** in a tracing-standardized system. Yet understand:

- Trace ID usually ties to **one trace**, not necessarily a long-lived workflow.
- Sampling can leave **no complete trace**.
- Custom correlation IDs can link **multiple traces** of a single business operation.
- Traces have different retention from logs and operation records.

Not every architecture must keep two independent IDs. What matters is publishing **one–to–many relationships** between ID types and knowing which IDs can be looked up where.

### 8.3. Example Log Carrying Both IDs

~~~json
{
  "timestamp":"2026-11-27T09:30:00Z",
  "level":"ERROR",
  "service":"payment-service",
  "message":"Downstream timeout",
  "correlation_id":"corr-7dd2a8e3d5",
  "request_id":"req-pay-82",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id":"00f067aa0ba902b7",
  "operation_id":"OP-91",
  "http_route":"POST /v1/payments",
  "error_type":"upstream_timeout"
}
~~~

Not every log line needs **all** IDs when irrelevant; however, critical diagnostic records must have enough context to join logs with traces and operations. Avoid logging full bodies containing PII.

## 9. Do Not Use the Same ID to Solve Every Problem

### 9.1. Attempting to Equate Correlation ID and Idempotency Key

Client sends:

~~~http
X-Correlation-ID: corr-81
Idempotency-Key: op-create-order-81
~~~

On retry, policy may keep **the same idempotency key** while generating a **new request ID**:

~~~text
Attempt 1:
  request_id=req-81, correlation_id=corr-81, idempotency_key=op-create-order-81

Attempt 2:
  request_id=req-82, correlation_id=corr-81, idempotency_key=op-create-order-81
~~~

Never enforce idempotency by "dropping a request if an old correlation ID is seen." Correlation IDs can collide, be forged by clients, be reused across a workflow, or be omitted.

### 9.2. Operation ID Outlives the Trace

An operation persisted in a database:

~~~json
{
  "operationId":"OP-91",
  "state":"running",
  "orderId":null
}
~~~

Customers can look up the operation minutes later, after the original trace has expired, been sampled out, or not yet been exported. **The operation record** is the authoritative source of business status per contract, not span status.

### 9.3. Correlation ID Is Not the Sole Security Audit ID

For sensitive actions, audit logs can carry their own audit event ID, actor, action, resource, policy decision, and timestamp. Correlation IDs help tie audit events to requests, yet **do not prove an action was authorized** and do not replace immutable audit records.

### 9.4. Trace Span ERROR Does Not Mean Business Operation FAILED

If Payment Service times out after the provider already committed, the client span may be marked ERROR because no response arrived. Yet the **business operation** may have succeeded. Never use trace/span status to decide **to retry as a new transaction**; check operation/transaction state and use idempotency.

## 10. Propagating Trace Context Over HTTP: Gateways, Reverse Proxies, and Multiple SDKs

### 10.1. Inbound at the API Gateway

Example client request:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Correlation-ID: corr-7dd2a8e3d5
~~~

Gateway:

1. Checks authentication and enforces authorization policy per gateway role.
2. Reads trace context and **validates against W3C Trace Context**.
3. Reads/normalizes correlation ID per policy.
4. Creates a server span for the request.
5. Propagates the active trace context on the outbound call to Order Service.
6. Emits logs/status/metrics for the Gateway hop.

**Exact ordering depends on implementation**, yet trace headers must never replace authentication. Correlation ID and `traceparent` are **untrusted metadata** at public ingress.

### 10.2. A Reverse Proxy Does Not Automatically Enable Propagation

A proxy may:

- Preserve `traceparent` when forwarding.
- Strip tracing headers due to policy.
- Create its own span and inject a new context.
- Forward only selected headers.

Do not assume "ingress tracing exists, so downstream spans automatically connect." Verify proxy, SDK, and sampling configs at every hop.

### 10.3. HTTP Client Auto-Instrumentation

With instrumented HTTP libraries, the propagator usually auto-injects:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-8b9871c4dc91e280-01
~~~

`parent-id` here belongs to the outgoing **outbound client span**. When using auto-instrumentation, do not:

- Create an extra CLIENT span wrapping the same network call if that creates duplicate spans.
- Hardcode `traceparent` to a static ID from config.
- Use a shared mutable global context across concurrent requests.
- Write raw Authorization/sensitive baggage headers into span attributes.

### 10.4. If Inbound `traceparent` Is Missing

Example:

~~~text
Client sends no traceparent
Gateway initiates trace T1
Order Service receives T1's traceparent
Inventory Service continues trace T1
~~~

The system can still build a complete trace from the point where observation begins. **Missing incoming context is not a request error.**

### 10.5. If Inbound `traceparent` Is Forged or Oversized

For public endpoints:

- Parse against standard propagation formats and bounds.
- Do not copy unvalidated tracing headers into logs.
- Do not reflect raw values into error responses.
- Strip/replace untrusted fields.
- Optionally start a **new trusted root trace** and record minimal linkage if policy allows.

In multi-tenant architectures, never attach **client-sent baggage** to resource/authorization context.

## 11. gRPC: Propagating Context via Metadata Without Changing Message Schemas

### 11.1. gRPC Metadata Is the Corresponding Channel

A gRPC call carries metadata:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-8b9871c4dc91e280-01
tracestate: vendor1=opaque-value
x-correlation-id: corr-7dd2a8e3d5
authorization: Bearer <redacted>
~~~

gRPC metadata carries auxiliary information outside protobuf request/response messages. Header names in gRPC metadata are typically **lowercase**, and validity/size limits depend on HTTP/2 and the framework.

If a gRPC server lacks instrumentation, `traceparent` in metadata **does not automatically create spans**. A propagator/interceptor is needed to extract context, create a SERVER span, and inject it into outbound calls.

### 11.2. Interceptors Handle Context Across Middleware

~~~text
grpcServerInterceptor(call, metadata):
    extracted = propagator.extract(metadata)
    context = applyTraceTrustPolicy(extracted)
    span = tracer.startSpan("grpc.server", context)

    try:
        with context.withSpan(span):
            return next(call)
    finally:
        span.end()
~~~

This is pseudocode; SDK API names vary by language/version. In async environments, context must stay bound to the RPC/stream lifetime, not ending the span prematurely while coroutines are still running.

### 11.3. Can One gRPC RPC Create Multiple Spans?

There can be:

- CLIENT span on the caller.
- SERVER span on the callee.
- Database spans and downstream spans inside the callee.

For streaming RPCs, definitions of **duration and events** must be consistent: a span may cover the stream lifetime or instrumentation-defined operation semantics; do not compare latency directly with unary RPCs if measurement meanings differ.

### 11.4. Deadlines Are Not Trace Context

gRPC supports RPC-level deadlines/timeouts. Deadlines propagate through gRPC's own mechanism, whereas trace context carries identity/relationships.

Do not put processing deadlines into `tracestate` or `baggage` and expect servers to enforce them. **Observability metadata does not replace execution control.**

## 12. Async Messages: Context Moving from HTTP to Broker and Consumer

### 12.1. Why Do Async Flows Easily Break Traces?

An HTTP request can finish with 202 right after enqueuing:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant B as Broker
    participant W as Worker
    C->>O: POST /v1/orders
    O->>B: Publish OrderRequested + trace metadata
    O-->>C: 202 + operationId
    Note over O,W: HTTP request has already finished
    B->>W: Deliver event 30 seconds later
    W->>W: Process and update operation
~~~

If the producer fails to put **trace context into message metadata**, the worker may open a brand-new trace with no link to the originating HTTP request.

### 12.2. Message Metadata and Business Payload Must Be Distinct

Business payload:

~~~json
{
  "eventId":"EVT-81",
  "eventType":"OrderRequested",
  "operationId":"OP-91",
  "tenantId":"ACME",
  "orderId":"ORD-81"
}
~~~

Message metadata:

~~~text
traceparent = 00-4bf92f3577b34da6a3ce929d0e0e4736-8b9871c4dc91e280-01
tracestate = vendor1=opaque-value
correlation_id = corr-7dd2a8e3d5
~~~

Metadata names **depend on the broker/instrumentation**; not all message brokers natively understand `traceparent`. Some transports have header maps, while others use attributes/properties requiring adapters. Do not embed trace context in the business body if a stable metadata channel is available; if forced into an envelope, document the contract/version clearly.

### 12.3. Producer Span and Consumer Span

In message tracing, you can create:

- **PRODUCER span** for publishing.
- **CONSUMER/RECEIVE/PROCESS spans** depending on instrumentation/messaging semantic conventions.
- Parent–child relationship or **span link** connecting producer to consumer.

Do not assume **every consumer is a direct child of the HTTP SERVER span**. Once queuing, retries, batching, fan-in, and delayed delivery appear, span links may be needed to model relationships accurately.

### 12.4. Broker Delay and Processing Time Differ

If enqueuing takes 20 ms while the worker runs 45 seconds later:

~~~text
Producer publish latency: 20 ms
Queue dwell time:         ~45 seconds
Worker processing:        120 ms
~~~

A trace can aid investigation, yet only when instrumentation/message timestamps or metrics exist for **queue age/lag**. Never infer queue dwell time from the worker span's duration alone.

### 12.5. Do Not Use Trace IDs as Event Deduplication Keys

A business event has `eventId` and `operationId`. Trace IDs can differ when an event is replayed or reprocessed. Consumer deduplication/idempotency requires event/operation identity and business policy, never trace IDs.

## 13. Parent–Child or Span Links in Asynchronous Processing?

### 13.1. Parent–Child Fits When There Is One Clear Cause

When an HTTP client span sends a request directly to a receiving server, parent–child naturally captures the **direct call path**.

~~~text
Orders CLIENT span -> Payments SERVER span
~~~

### 13.2. Span Links Fit When There Are Multiple Contexts

A worker may:

- Process a batch of 100 events from multiple producers.
- Merge results from multiple queues.
- Replay an old event.
- Retry the same job minutes later.

A span can have only one direct parent in a tree model, yet it can carry **multiple span links** pointing to related span contexts.

~~~mermaid
flowchart TD
    A["Trace A<br/>OrderRequested"] --> PA["Producer span A"]
    B["Trace B<br/>PaymentConfirmed"] --> PB["Producer span B"]
    PA -. "link" .-> C["Batch consumer PROCESS span"]
    PB -. "link" .-> C
~~~

This example represents **association**, without necessarily merging two traces into one trace ID. Depending on the SDK, collector, and UI, span links may render differently from parent–child edges.

### 13.3. When Not to Create an Unboundedly Long Trace

Suppose an order is created today, an email is sent tomorrow, and reconciliation runs next week. Forcing all of them under a single continuous parent trace can cause the trace to:

- Become oversized.
- Complicate retention/sampling.
- Yield unreadable timelines.
- Fragment due to telemetry backend limits.

Create **independent traces for each stage** and use operation IDs/log fields/span links to connect them.

### 13.4. Choose a Strategy and Document It

| Workload | Commonly considered relationship | Notes |
| --- | --- | --- |
| HTTP synchronous RPC | Parent–child | Propagate current span context properly |
| Single message processed right after publish | Parent–child or link per conventions | Check vendor/instrumentation |
| Batch of multiple messages | Links to each producer context | Limit number of links |
| Delayed replay/retry | New root + link/reference | Operation ID still needed |
| Fan-in from multiple HTTP requests | Links or new trace | Do not pretend there is a single parent |

The key is to **reflect actual relationships**, rather than gluing everything into one trace just so the UI looks continuous.

## 14. Parallel Fan-Out: Same Trace ID, Multiple Branches

### 14.1. Order Service Calls Two Dependencies

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    par Inventory
        O->>I: Reserve stock + child span
        I-->>O: Reserved
    and Payment
        O->>P: Authorize payment + child span
        P-->>O: Authorized
    end
    Note over O: Wait for both results per business policy
~~~

If both outbound calls carry the **same trace ID** yet **distinct parent/span IDs**, the tracing UI accurately renders both branches.

### 14.2. Do Not Share Mutable Span Context Improperly Across Threads

In languages with thread-local context or async-local storage, ensure:

- Each task retains the context of the request it handles.
- Client spans attach to the right parent.
- Never inject a previous request's `traceparent` into the current request.
- Cancellations/exceptions do not leak context into subsequent tasks.

If a gateway handles 10,000 concurrent requests, a global variable like:

~~~text
currentTraceId = incomingRequest.traceId
~~~

must never serve as a shared source across requests. **Context must be scoped to execution**, not stored in global mutable variables.

### 14.3. Context Does Not Auto-Propagate Across Every Async Boundary

Auto-instrumentation may cover common frameworks, yet places like:

- Scheduled executors.
- Custom coroutine dispatchers.
- Manually spawned background threads.
- Callbacks bypassing context-aware wrappers.
- Message handlers dispatched by custom libraries.

can lose context. Tests must run across those actual boundaries, not only unit-test a synchronous function.

### 14.4. Traces Help Identify the Critical Path

If Inventory takes ~60 ms and Payment takes ~350 ms in parallel, Payment lies on the fan-out stage's critical path. Yet if tracing misses Payment's CLIENT span due to lost context, operators might wrongly conclude "Order Service itself took 350 ms."

**Span completeness and semantic conventions** matter just as much as passing the right trace ID.

## 15. Retries: One Logical Call Can Have Multiple Attempts

### 15.1. Retrying the Same Dependency

~~~text
Order Service -> Payment attempt #1 -> timeout
              -> backoff
              -> Payment attempt #2 -> HTTP 200
~~~

This can be modeled as:

~~~text
Logical payment operation
  +-- HTTP CLIENT attempt #1 (timeout)
  +-- HTTP CLIENT attempt #2 (200)
~~~

Traces thus distinguish **one logical call** from **two network calls**.

### 15.2. Each Attempt Can Have Its Own Span

Instrumentation may create one CLIENT span per HTTP attempt. A retry library may also wrap a higher-level span for the logical call with attempts as children or events. Document instrumentation so **durations are not double-counted**.

### 15.3. Should Retries Keep or Change Correlation ID?

There is no single rule:

- If correlation ID represents a **workflow**, retries can keep the shared ID.
- If request ID represents **each attempt**, generate a new ID.
- Trace ID can continue within a still-live request or start a new trace when a client retries minutes later.

What is required is the **ability to link back to operation ID** and distinguish attempts.

### 15.4. Traces Do Not Enforce Idempotency

Never use the same `traceparent` in place of `Idempotency-Key`. If the server times out after committing, an **ERROR trace** does not prove rollback. Use operation records, idempotency stores, and transaction states.

### 15.5. Retry Amplification

If the gateway retries 3 times, Order Service retries Payment 3 times, and the Payment SDK also retries 3 times, attempts multiply across layers. Tracing makes amplification visible, yet **does not prevent it**.

Operations need retry budgets, backoff, jitter, deadlines, circuit breakers, and clear rules on **which layer is permitted to retry**.

## 16. Deadlines, Timeouts, and Cancellation in Traces

### 16.1. Timeout Is an Observation, Not Always a Business State

Example:

~~~http
HTTP/1.1 504 Gateway Timeout
X-Correlation-ID: corr-7dd2a8e3d5
~~~

The gateway can only confirm **it did not receive an upstream response on time**. The order may already be saved and the event published. Investigation therefore requires:

- Correlation ID/trace ID to trace the path.
- Operation ID to query durable state.
- Idempotency key to retry the same intent.

### 16.2. Spans Can End at Different Times

~~~text
Client gives up at T+1000ms
Gateway stops waiting at T+1100ms
Order Service continues until T+1300ms
Payment Provider commits at T+1250ms
~~~

A trace can show spans ending at different times. **Client cancellation does not automatically roll back downstream transactions.**

### 16.3. Deadline Context Differs from Trace Context

A timeout/deadline can propagate over HTTP/gRPC via its own **application protocol**. `traceparent` assists **observation**, not carrying request deadlines. Deadlines/remaining budgets can be recorded as controlled span attributes for diagnostics, yet never use trace flags as timing controls.

### 16.4. Observing Cancellations

Where supported by libraries, record:

- Request cancelled/timeout outcome.
- Latency spent before cancellation.
- Whether downstream work continued or cancelled per design.
- Later result reconciliation.

Do not invent fake status codes for every cancellation when the server had no actual HTTP response; some proxies use internal/operational codes (such as 499), not all sharing identical semantics.

## 17. Structured Logging with Correlation ID and Trace ID

### 17.1. Why Do Logs Need Structure?

Free-form logs:

~~~text
Something went wrong!
~~~

are hard to query. Structured log:

~~~json
{
  "timestamp":"2026-11-27T09:30:00Z",
  "level":"ERROR",
  "service.name":"orders-service",
  "environment":"production",
  "message":"Payment dependency timed out",
  "correlation_id":"corr-7dd2a8e3d5",
  "request_id":"req-ord-81",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id":"8b9871c4dc91e280",
  "operation_id":"OP-91",
  "http.route":"POST /v1/orders",
  "http.response.status_code":504,
  "dependency":"payment",
  "error.code":"DOWNSTREAM_TIMEOUT"
}
~~~

Values here illustrate a log schema; **not all keys are mandatory standard names**. Choose a consistent naming convention and configure collectors/indexers for effective querying.

### 17.2. Use Route Templates; Do Not Put Raw URLs with PII into Metric Labels

Use:

~~~text
http.route = POST /v1/orders/{orderId}
~~~

instead of:

~~~text
http.target = /v1/orders/ORD-ACME-A-81?email=alice@example.invalid
~~~

because raw URLs may contain IDs/PII and cause high cardinality. Raw URLs in debug logs, if truly necessary, require redaction, retention, and access-control policies.

### 17.3. Logs, Spans, and Metrics Have Different Functions

| Signal | Answers | Examples |
| --- | --- | --- |
| **Logs** | What was recorded at a specific point? | Error code, operation ID, exception type |
| **Traces** | Which steps are connected, where was it slow? | Gateway → Orders → Payment |
| **Metrics** | What is the overall health over time? | RPS, error rate, p95 latency, queue lag |

Do not replace metrics by counting sampled logs, and do not replace business audits with trace sampling.

### 17.4. Correlation on the Log Index

An investigation workflow:

~~~text
Support receives corr-7dd2a8e3d5
    |
    +--> Search logs by correlation_id
    +--> Identify trace_id + operation_id
    +--> Open trace waterfall to find slow hop
    +--> Query operation store for authoritative business state
    +--> Confirm incident, response and recovery
~~~

A trace ID might not exist in the backend (due to sampling/export drops), yet **structured logs and operation state** still provide evidence.

## 18. Metrics, SLIs, and Exemplar Links to Traces

### 18.1. Metrics Can Carry Trace Exemplars

A latency histogram measures:

~~~text
http_server_request_duration_seconds
  labels:
    service=orders-service
    route=POST /v1/orders
    status_class=5xx
~~~

Some telemetry backends support **exemplars**: sample metric points carrying links to a relevant trace/span ID. On-call engineers can click an anomalous p99 point and open a representative trace.

### 18.2. Do Not Use Trace ID as a Normal Metric Label

Wrong:

~~~text
http_requests_total{
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
} 1
~~~

Each request has a nearly unique trace ID, exploding **time-series cardinality**. Trace IDs belong in span/log contexts or exemplar links where supported, not as a grouping dimension on every metric.

### 18.3. Metrics Answer Different Questions from Traces

| Metric | Incident investigation |
| --- | --- |
| Error rate by route/status | Is the API seeing increased errors? |
| Latency histogram p50/p95/p99 | How is the latency distribution shifting? |
| Dependency timeout rate | Which downstream leg has issues? |
| Retry attempts per logical call | Is retry amplification happening? |
| Queue lag/age | Are workers receiving jobs too late? |
| Dropped spans/logs | Is observability losing data? |
| Sampling/export success rate | Are there enough traces to investigate? |

### 18.4. Use Exemplars and IDs with Access Control

A link to a trace on a dashboard can expose a trace ID. Dashboards still require **authentication, authorization, and retention policies**. Knowing a trace ID does not entitle a viewer to read all trace attributes or logs.

## 19. OpenTelemetry Conceptually: API, SDK, Propagators, and Collectors

An observability architecture can use OpenTelemetry:

~~~mermaid
flowchart LR
    A["App instrumentation"] --> B["OpenTelemetry API / SDK"]
    B --> C["Exporter"]
    C --> D["Collector"]
    D --> E["Tracing backend"]
    B --> F["Logs / metrics pipeline"]
~~~

### 19.1. Component Roles

| Component | Role |
| --- | --- |
| **Instrumentation** | Records HTTP/database/message activity as spans/metrics/logs |
| **Context propagation** | Extracts/injects W3C trace context and baggage across boundaries |
| **Tracer/SDK** | Creates spans, sampling, processors, export |
| **Collector** | Receives, transforms, filters, batches, routes/exports telemetry |
| **Backend** | Stores/indexes/visualizes traces, logs, metrics as supported |

An application may be only partially instrumented: e.g., HTTP is instrumented while the broker is not. In that case, traces **break at the async boundary** even though the service uses the OpenTelemetry SDK.

### 19.2. Semantic Convention Names Can Change Across Versions

Attribute names and instrumentation defaults can change across OpenTelemetry releases. In real deployments, consult **documentation for the exact SDK/instrumentation version running** when choosing:

- HTTP server route naming.
- Messaging consumer/producer attributes.
- Database spans.
- Error status and exception recording.
- Sampling/propagator configuration.

This lesson explains **contract principles**, without binding to a specific API function/SDK version.

### 19.3. Do Not Treat the OTel Collector as Business Truth

Collectors/trace backends can:

- Buffer and export with delay.
- Drop telemetry under resource pressure.
- Sample.
- Retain data briefly.
- Miss traces for very early errors.

Use traces to **observe/investigate**, while operation records, event stores, databases, and audit logs verify business outcomes.

## 20. Sampling: Why Can a Request Have an ID Yet No Visible Trace?

### 20.1. Trace Context Existence Differs from Stored Spans

An application can generate/propagate trace context for every request, yet record and export only a fraction of traces. Thus:

~~~text
Request received     -> yes
Trace ID assigned    -> yes
traceparent outgoing -> yes
Trace visible in UI  -> maybe
~~~

Do not claim "seeing a trace ID means all spans were stored."

### 20.2. Head-Based Sampling

Some samplers decide **early** when a trace begins whether to record spans/traces, based on probability, parent decisions, or rules.

Example:

~~~text
Head sampling:
  10% request traces recorded
  90% are not fully recorded
~~~

10% is illustrative only, not a universal recommendation. If ingress sampling ignores error types, rare yet critical requests can still lack full traces.

### 20.3. Parent-Based Sampling and the Remote Sampled Flag

When a service receives `traceparent`, the SDK can use a **parent-based sampler** to follow or consider the upstream sampled flag. Yet tracing policies may vary by environment and trust boundary.

Do not let the sampled bit become a **client command** forcing the backend to collect every span. For public clients, always sending `trace-flags:01` can overload observability if the system blindly honors external sampling decisions.

### 20.4. Tail-Based Sampling

A backend/collector can hold spans for a processing window and decide whether to store a trace based on its outcome:

- HTTP 5xx.
- High latency.
- Error spans.
- Critical endpoints.
- A baseline percentage of normal traces.

Benefit: keeps useful traces more reliably. Trade-off: tail sampling incurs:

- Memory/buffer cost.
- Routing all spans of the same trace to the deciding collector.
- Trace visibility delay.
- Risk of incomplete spans if some services fail to send or spans arrive late.

Never promise tail sampling saves **100% of errors** when infrastructure has limits or traces were dropped before reaching the sampler.

### 20.5. Sampling and Metrics Are Relatively Independent

Metric counters/histograms should measure along the proper telemetry stream; never infer total request counts solely from sampled trace counts. When sampling policies change, investigators must understand why:

~~~text
Metric: 10,000 requests
Trace UI: 500 traces
~~~

does not mean the system "lost 9,500 requests." Actual visibility depends on instrumentation/export and sampling.

### 20.6. What Needs to Be Documented

- At which layer is the sampling decision made?
- Is parent-based sampling applied?
- Is tail sampling enabled or not?
- Are there rules prioritizing error/high-latency traces?
- What are rate/limits for public traffic?
- How is dropped telemetry monitored when collectors overload?
- Does the system require separate **unsampled** forensic/audit records?

**Audit trails and transaction correctness must never depend on sampled traces.**

## 21. Trust Boundary Security: Context Is Not Trusted Data

### 21.1. Tracing Headers Can Be Crafted by Callers

A client can manually set:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Correlation-ID: corr-same-as-another-client
baggage: tenant=BETA,role=admin
~~~

Even when `traceparent` is **syntactically valid**, a caller can forge IDs or replay previously seen IDs. The server must never:

- Use a trace ID to unlock tenant BETA's data.
- Treat `role` in baggage as an authenticated principal.
- Return another user's logs merely because they know the correlation ID.
- Unconditionally obey the client's sampled flag.

### 21.2. Four Boundaries to Check

| Boundary | Risk | Mitigation |
| --- | --- | --- |
| Internet → Gateway | Spoofed headers, oversized baggage, sampling abuse | Validate, limit, regenerate/strip as needed |
| Gateway → Internal Service | Client-supplied identity headers forwarded as trusted | Strip before injecting trusted context |
| Service → Third Party | Baggage/attributes leaking PII/tenant metadata | Allowlist/strip outbound metadata |
| Internal logs/traces → Support UI | Trace viewers reading sensitive data | AuthZ, redaction, retention, access audit |

### 21.3. Restarting Traces at Boundaries Still Preserves Investigation Needs

A gateway can choose:

~~~text
Untrusted incoming trace T_client
             |
             v
Trusted internal trace T_internal
~~~

If policy permits, **sanitized linkage** or a span link can preserve investigability. Never pass raw untrusted context to all downstream services as credentials or tenant bindings.

### 21.4. Cross-Tenant Trace Collision/Poisoning

Suppose two public tenants deliberately send the exact same trace ID. The tracing backend may group spans under that ID, creating a single trace containing spans from **multiple tenants**.

Never rely solely on trace IDs to enforce **tenant isolation** in observability systems. Measures can include:

- Trust policy creating new root traces at public ingress.
- Tenant-aware access control using metadata provided by trusted systems.
- Never using client-sent baggage tenant IDs for authorization.
- Restricting access to logs/traces per organizational policy.

### 21.5. Correlation IDs Can Be a Log Injection Vector

If a server logs:

~~~text
INFO request=<raw-client-x-correlation-id>
~~~

and the client supplies newline/control characters, text-based logs can receive forged lines. Parse/validate/escape, bound length, and use structured logging instead of raw string concatenation.

### 21.6. Never Use Trace IDs as Secrets or Verification Codes

Trace IDs and correlation IDs are **diagnostic identifiers**. They may appear in response headers, support tickets, or dashboard URLs. Never use them as:

- Passwords.
- Bearer tokens.
- Session IDs.
- HMAC signatures.
- Payment approval codes.
- Substitutes for idempotency/operation ownership.

## 22. Privacy: Span Attributes and Baggage Can Leak Data

### 22.1. Fields That Should Not Appear in Routine Telemetry

- Authorization bearer tokens.
- API keys, secrets, session cookies.
- Passwords or OTP codes.
- Payment card numbers, sensitive identifying data.
- Full request/response bodies containing PII.
- Raw URLs with queries containing email, phone, or token.
- Baggage containing usernames, confidential tenant names, or customer data.

A span:

~~~json
{
  "http.request.header.authorization":"Bearer eyJ...",
  "http.request.body":"{\"creditCard\":\"...\"}"
}
~~~

is an **illustrative anti-pattern**; never copy real data into traces.

### 22.2. Use Route Templates and Bounded Outcome Codes

Better:

~~~json
{
  "http.request.method":"POST",
  "http.route":"/v1/orders",
  "http.response.status_code":422,
  "error.code":"INVALID_ORDER",
  "service.name":"orders-service"
}
~~~

For endpoints with dynamic IDs, use templates:

~~~text
http.route: /v1/orders/{orderId}
~~~

instead of raw paths carrying user IDs. If investigations require resource/operation IDs, enforce suitable retention and view permissions; never place raw identifiers in **metric labels**.

### 22.3. Cardinality and Cost

| Attribute | Default metric label? | Why? |
| --- | --- | --- |
| `http.route` template | Usually suitable | Finite number of routes |
| `http.response.status_code` | Usually suitable | Bounded value set |
| `service.name` | Usually suitable | Managed list of services |
| `trace_id` | No | Nearly unique per trace |
| `span_id` | No | Nearly unique per span |
| `correlation_id` | No | Often unique per request |
| `user.email` | No, and usually shouldn't be collected | PII, high cardinality |
| `order_id` | Not as a general label | High cardinality and contextually sensitive |

### 22.4. Sampling Is Not a Security Control

You cannot argue "we only keep 1% of traces so logging PII is fine." A sampled trace still holds sensitive information; anyone with viewing access or a compromised system can read it. Protection must start with **data minimization/redaction**.

### 22.5. Retention and Viewing Permissions

Distinguish:

- Metrics retained per SLO/operations needs.
- Traces retained per cost and risk.
- Logs retained per investigation needs and organizational policy.
- Audit records with dedicated completeness, protection, and retention requirements.

Do not assume all traces/logs share the same permissions as business APIs. Tracing platforms need proper **access controls, tenant boundaries, audits, and deletion policies**.

## 23. Multi-Tenant Observability: Do Not Mix Customer Traces

### 23.1. Tenant ID May Be Needed for Incident Triage

On-call may need to know an error affects only tenant ACME. Yet putting raw `tenantId` onto every metric label can:

- Cause high cardinality with hundreds of thousands of tenants.
- Expose customer information.
- Create uncontrollable storage costs.

Instead use:

- Bounded tags like `tenant_tier=premium`, `region=apac`.
- Trace/log tenant metadata only when **verified from trusted context**.
- Tenant lookup mechanisms in authorized investigation systems.

### 23.2. Never Take Tenant from Caller Baggage to Authorize Trace UI

Wrong:

~~~text
incoming baggage: tenant=ACME
tracing backend stores tenant=ACME
support authorization uses that as tenant ownership
~~~

If caller BETA attaches `tenant=ACME`, the trace can be mispartitioned. **Telemetry tenant metadata must come from a trusted source**, not untrusted baggage.

### 23.3. Redact and Filter Across Multiple Layers

Layers can include:

1. Instrumentation selecting safe attributes before export.
2. SDK processors filtering sensitive keys.
3. Collectors filtering/replacing values per policy.
4. Backend index/search restricting permissions.
5. Dashboards masking fields in UI.

**UI-only filtering after data is stored is insufficient** if the goal is never storing secrets. Prioritize reducing data at the source.

### 23.4. Trace Context Does Not Override API Tenant Boundaries

A request sharing a trace ID with another tenant's request must still pass:

~~~text
authenticate principal
authorize operation
authorize resource & tenant
execute business logic
~~~

There is no exception for "the span is a child of a trusted service." Actor/service identity and user delegation must be verified at each security boundary.

## 24. Time Synchronization and Span Timestamps: Beware of Clock Skew

### 24.1. Clocks Across Machines Are Never Perfectly Aligned

Gateway, Orders, and Payment may run on different system clocks. If one host runs 30 ms fast and another 20 ms slow, the trace UI can display a child span "starting before its parent" even though the send–receive order was valid.

Do not immediately conclude requests traveled backward in time. Check:

- NTP/clock synchronization.
- Timestamps and span relationships.
- Monotonic durations measured within the same process.
- Network latency and exporter delays.

### 24.2. Duration and Absolute Timestamps Differ

| Data | Meaning | Limitations |
| --- | --- | --- |
| Span start/end timestamp | Position on multi-system timeline | Subject to clock skew |
| Span duration | Active duration of span | Affected by how SDK measures/ends span |
| HTTP client latency | Time caller waits for RPC | Includes network/queue depending on measurement |
| Queue age | Message wait from publish to process | Needs trustworthy timestamps |

### 24.3. Never Use Trace Clocks to Determine Transaction Order

If the system must guarantee payment/write ordering, use transaction versions, sequence numbers, or business event ordering. Trace timestamps are **observational evidence**, not source-of-truth ordering.

### 24.4. Late-Exported Spans Do Not Mean Late Execution

A span may finish at 09:00:00 yet reach the collector at 09:00:15 due to batch exporting. **Ingestion timestamp** is not span execution time. Distinguish both timestamps during incident analysis.

## 25. Testing Propagation: Assert Relationships, Not Just Header Presence

### 25.1. Basic Test

~~~text
Given a valid traceparent and correlation ID at ingress
When Gateway calls Orders and Orders calls Inventory
Then:
  all relevant spans share the expected trace_id if continuing trace
  each new span has a fresh valid span_id
  child spans link to the correct immediate parent context
  HTTP logs include the configured correlation ID
~~~

Tests must not check only:

~~~text
header traceparent exists
~~~

because a **malformed or stale span ID** header could still be present.

### 25.2. Testing W3C Format

Cases:

| Inbound `traceparent` | Check |
| --- | --- |
| Missing | Start new trace per policy |
| Valid version `00` | Parse and continue/new per trust policy |
| All-zero Trace ID | Reject as valid parent |
| All-zero Parent ID | Reject as valid parent |
| Too short/long Trace ID | Do not parse as valid v00 |
| Valid flag values | Sampled bit interpreted properly |
| Unsupported version | Handle per W3C version parsing rules/policy without crashing |
| Control chars in header | Reject/sanitize |
| Oversized header | Bound resources and fail safely |
| Invalid `tracestate`/`baggage` | Must not break business requests or cause log injection |

Do not write partial custom parsers when standard SDK/propagators exist; tests must still verify **actual configuration**.

### 25.3. Testing Per-Hop Span IDs

~~~text
Gateway SERVER span_id           = G
Gateway CLIENT (Orders) span_id  = C
Orders SERVER span_id            = S
Orders CLIENT (Inventory) span_id= I
Inventory SERVER span_id         = V
~~~

In a typical auto-instrumentation model:

~~~text
Orders SERVER span parent = Gateway CLIENT (Orders) context C
Inventory SERVER span parent = Orders CLIENT (Inventory) context I
~~~

Span names/positions need not be identical if instrumentation models differ, yet **relationships must be coherent** and duplicate span IDs from hardcoded IDs must not appear.

### 25.4. Testing Across Async Boundaries

~~~text
Given Order API publishes OrderRequested
When worker consumes event later
Then:
  worker can correlate to originating operation/event
  trace relation follows selected parent/link policy
  message metadata carries valid propagation context if promised
  eventId/operationId still used for dedup/status, not trace_id
~~~

### 25.5. Testing Fan-Out with Shared Trace ID

Call Inventory and Payment **in parallel**:

- Both client spans have distinct span IDs.
- Task A's parent ID is not overwritten onto Task B by a mutable global context.
- If part of the same logical trace, both share the same trace ID.
- Response and error paths both end spans properly.

### 25.6. Testing Retry Attempts

For two HTTP attempts:

- Enough information exists to see **attempt #1 timed out, attempt #2 succeeded**.
- Business records do not duplicate the logical operation.
- Shared correlation ID or mapping per policy.
- Trace sampling does not make span-count tests flaky; in test environments, use **deterministic sampling** and an in-memory exporter.

## 26. Testing Observability on Errors and Rejected Requests

### 26.1. When Authentication Fails

A request without a token may be blocked before reaching handlers. Minimal telemetry should still exist:

~~~json
{
  "service":"api-gateway",
  "outcome":"authentication_failed",
  "http_status":401,
  "correlation_id":"corr-new-81",
  "route":"/v1/orders"
}
~~~

Never log raw credentials. Never log unverified claims as if authenticated.

### 26.2. When Authorization Fails

For example, caller BETA requests an ACME order:

~~~text
AuthN: valid
AuthZ: deny cross-tenant
HTTP: 403 or 404 per contract
Telemetry:
  policy_decision = deny
  reason_category = cross_tenant
  trace_id = T
  operation = order.read
~~~

If logging tenant/entity identifiers, enforce proper permission/retention policies. Never return detailed reasons like "Order ACME belongs to Alice" to an unauthorized caller.

### 26.3. When a Service Times Out

Test:

- Client span records timeout properly.
- Parent span records accurate outcome/latency.
- Correlation ID remains in logs.
- Response includes request ID per contract.
- Operation status is not assumed "failed" solely because the trace has ERROR.

### 26.4. When a Process Crashes Before Ending a Span

A span may fail to export if the process dies. Do not make instrumentation **synchronously write telemetry on every business critical path** at the cost of hurting reliability. Choose appropriate buffering/export policies alongside separate trustworthy **business audit/operation state**.

### 26.5. When a Queue Redelivers

Test duplicate delivery:

~~~text
eventId EVT-81 delivered twice
worker attempt #1 trace W1
worker attempt #2 trace W2
business email should be sent once or per declared idempotency semantics
logs link attempts to EVT-81 and OP-91
~~~

Traces reveal attempt counts; an **idempotent consumer** governs business effects. Never use trace IDs as deduplication keys.

### 26.6. When the Tracing Backend Is Unavailable

Expectations:

- Business requests do not depend synchronously on the tracing backend unless specifically required.
- SDK/exporter enforces memory/buffer/backpressure limits.
- Dropped spans are measured.
- No crashes or infinite retry loops occur during exporter outages.

This is an operational requirement **important yet separate** from `traceparent` parsing.

## 27. Test Matrix: Inputs, Expected Propagation, and Security

| Case | Input/path | Expected |
| --- | --- | --- |
| 1 | Request without `traceparent` | New root context, business request still runs |
| 2 | Valid v00 `traceparent` | Extract/propagate per trust policy |
| 3 | Invalid all-zero trace ID | Rejected as valid parent |
| 4 | Invalid all-zero parent ID | Rejected as valid parent |
| 5 | Missing correlation ID | Generate new ID if contract requires |
| 6 | Oversized/control-char correlation ID | Regenerate/reject per policy, no log injection |
| 7 | Client sends same trace ID for two tenants | No cross-tenant permission/data mixing |
| 8 | Baggage has `role=admin` | Does not elevate permissions |
| 9 | Baggage contains fake secret | Not exported/logged outside policy |
| 10 | Gateway → Order HTTP | Proper parent–child span |
| 11 | Order → Inventory HTTP | Active context injected properly |
| 12 | Order → Payment gRPC | Metadata carries trace context, server span linked |
| 13 | Parallel fan-out | Span contexts not mixed across requests |
| 14 | Thread pool/coroutine boundary | Active context not lost |
| 15 | Broker publish/consume | Metadata/links match event and operation |
| 16 | Worker processes batch of messages | Span links or published relationship model |
| 17 | Retry same HTTP request | Attempts distinguished |
| 18 | Client retry after response timeout | OperationId/idempotency remain consistent |
| 19 | 504 after downstream commit | Trace error does not mark business operation failed |
| 20 | AuthN 401 | Minimal telemetry present, no credential leaked |
| 21 | AuthZ 403/404 | No unauthorized resource/tenant leaked |
| 22 | 202 response | Contains operationId and correlation metadata when promised |
| 23 | Operation polling | Separate traces still link via operationId |
| 24 | Correlation ID in response | Header echoed/normalized per policy |
| 25 | Shared cache and trace IDs | Private cached responses not served out of scope |
| 26 | Head sampling disabled | Do not assume trace backend has spans |
| 27 | Tail sampling of errors | Stores traces per rule while backend operates |
| 28 | Collector export failure | Business runs independently; dropped spans measured |
| 29 | Clock skew across hosts | Do not misinterpret timing from absolute timestamps |
| 30 | High-cardinality attributes | No metric labels by raw trace/user ID |
| 31 | Third-party HTTP call | Strip baggage/headers per trust policy |
| 32 | End span on exception path | Span ends, error attributes recorded safely |
| 33 | Background job 24 hours later | Do not force an unbounded trace; link via operation ID |
| 34 | 304 conditional response | Validator does not replace authorization, trace linked appropriately |
| 35 | Many concurrent requests | No global mutable correlation context |

### 27.1. Test Oracles Must Be Independent of the Production Parser

If a test calls the same `traceparent` parser function from production code and compares output against itself, a bug can hide in both implementation and test.

Use:

- Known **W3C Trace Context test vectors**.
- Self-defined valid/invalid cases from the specification.
- An in-memory span exporter to verify parent IDs.
- An HTTP stub server capturing actual outgoing headers.
- A broker test consumer capturing message metadata.

### 27.2. Deterministic Sampling in Integration Tests

If production samples only 1%, tests expecting spans every time will flake. In test environments, configure:

~~~text
sampler = always-on
in-memory exporter
trace IDs generated per test
~~~

This is for **testing**; production sampling must follow cost, privacy, and operational needs.

### 27.3. End-to-End Tests Should Not Require Real Data Access

Use **synthetic** tenants, orders, payment tokens, and emails. If testing against a real SaaS observability backend, use a test environment, appropriate roles, and sanitized data.

## 28. Case Study: Checkout Timeout Yet Order Created Successfully

### 28.1. Context

Suppose the system supports order creation with an idempotency key:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: create-order-CUS-81-2026-11-27
X-Correlation-ID: corr-checkout-81
Content-Type: application/json

{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Gateway initiates/continues W3C trace:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Workflow:

1. Gateway receives request.
2. Order Service checks authentication/authorization.
3. Order Service calls Inventory and Payment.
4. Payment Provider may have received/committed authorization yet delayed responding.
5. Gateway times out and returns 504.
6. Order Service finishes recording operation state, or downstream committed before cancellation arrived.

### 28.2. Hypothetical Timeline

~~~text
09:30:00.000  Gateway receives POST /v1/orders
09:30:00.015  Order Service receives request
09:30:00.040  Inventory reservation started
09:30:00.090  Inventory reservation completed
09:30:00.110  Payment authorization started
09:30:00.950  Payment Provider commits authorization
09:30:01.000  Gateway timeout -> HTTP 504
09:30:01.080  Payment Service receives delayed provider response
09:30:01.100  Order Service marks operation succeeded
09:30:01.130  Publish OrderCreated event
09:30:01.140  Notification worker may run later
~~~

This is a **hypothetical timeline**, not real system logs. Host clocks can skew; inspect trace relationships, service clocks, and operation records before asserting absolute order.

### 28.3. IDs in the Incident

| Identifier | Example | Role |
| --- | --- | --- |
| Correlation ID | `corr-checkout-81` | Search logs related to the workflow |
| First request ID | `req-gw-81` | Request/attempt returning 504 |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | Reconstruct request path and spans |
| Payment span ID | `8b9871c4dc91e280` | Pinpoint Payment call leg |
| Operation ID | `OP-91` | Look up durably persisted state |
| Idempotency key | `create-order-CUS-81-2026-11-27` | Identify one order-creation intent per policy |
| Order ID | `ORD-81` | Created resource if succeeded |
| Event ID | `EVT-81` | Track/deduplicate event across publish/consume |

A support engineer can receive the **correlation ID** from the response. An on-call engineer can use the trace ID to open the timeline. Yet only the operation/resource store tells whether the order ultimately exists.

### 28.4. Structured Log from Gateway

~~~json
{
  "timestamp":"2026-11-27T09:30:01Z",
  "level":"ERROR",
  "service":"api-gateway",
  "correlation_id":"corr-checkout-81",
  "request_id":"req-gw-81",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "route":"POST /v1/orders",
  "http_status":504,
  "duration_ms":1000,
  "error.code":"UPSTREAM_TIMEOUT"
}
~~~

This Gateway log only confirms **the upstream did not respond within the Gateway's timeout**. It does not say the transaction rolled back.

### 28.5. Structured Log from Order Service

~~~json
{
  "timestamp":"2026-11-27T09:30:01.100Z",
  "level":"INFO",
  "service":"orders-service",
  "correlation_id":"corr-checkout-81",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "operation_id":"OP-91",
  "order_id":"ORD-81",
  "event":"operation_succeeded",
  "business_state":"succeeded"
}
~~~

If this log is trustworthy while the trace was sampled out, investigators can still locate the operation ID via the correlation ID. Even so, logs **should not be the sole source** for financial commits; check the operation store/authoritative data.

### 28.6. Looking Up Operation Status

Clients/support can call an AuthZ-protected API:

~~~http
GET /v1/order-operations/OP-91 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"OP-91",
  "state":"succeeded",
  "orderId":"ORD-81"
}
~~~

`OP-91` is not by itself a credential. The server still verifies the caller/tenant is authorized to read the operation.

### 28.7. When the Client Retries

~~~http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-CUS-81-2026-11-27
X-Correlation-ID: corr-checkout-81
Authorization: Bearer <redacted>
Content-Type: application/json

{"customerId":"CUS-81","items":[{"sku":"BOOK-42","quantity":2}]}
~~~

The client can reuse **the same idempotency key** within contract scope/retention. The retry request has:

~~~text
request_id = req-gw-82
trace_id   = T2 (may differ from T1)
operation_id = OP-91 (must not create a second business effect)
~~~

If policy retains a shared correlation ID for workflow investigation, allow linking T1/T2 to OP-91. **Do not require the new trace ID T2 to match T1** if the client initiates the retry after the original trace ended.

### 28.8. Notification Worker Side

When Order Service publishes:

~~~text
Event:
  eventId = EVT-81
  operationId = OP-91
  orderId = ORD-81

Metadata:
  correlation_id = corr-checkout-81
  traceparent = context from producer span
~~~

Worker:

- Receives event, creates a consumer span or attaches a span link per instrumentation policy.
- Writes logs with event ID, operation ID, and correlation ID.
- Uses event ID/business key to prevent duplicate processing.
- Never uses trace ID to decide whether to send an email a second time.

### 28.9. What Can and Cannot Be Concluded from Traces

| Signal | Can conclude | Cannot automatically conclude |
| --- | --- | --- |
| Gateway span ERROR/504 | Gateway timed out | Order was not created |
| Payment CLIENT span timeout | Caller did not receive response in time | Provider did not commit |
| Order Service span success | Service recorded processing success per instrumentation | Database is definitely right if logs are wrong |
| Trace absent | No trace stored/displayed | Request never happened |
| Operation store `succeeded` | Business operation finished per defined source-of-truth | All webhooks/emails already finished |
| Event `EVT-81` | Event was emitted per recording mechanism | Consumer processed it properly or only once |

### 28.10. Operational Lesson

A well-handled incident needs a **bridge from signals to authoritative state**:

~~~text
Reported correlation ID
        |
        v
Gateway request ID + trace ID
        |
        v
Trace spans / service logs
        |
        v
Operation ID + idempotency key
        |
        v
Authoritative business state
        |
        v
Safe retry / reconciliation / customer response
~~~

Never turn tracing into a payment mechanism or state decision engine; use it to **understand why an outcome appeared** and locate the next verification source.

## 29. Playbook for Investigating Broken Traces or Missing Spans

### 29.1. A Broken Trace Has Many Possible Causes

~~~text
Gateway SERVER span
  -> Orders SERVER span
      -> [missing Payment span]
          -> response timeout
~~~

Do not assume Payment was never called. Possibilities:

- HTTP client is not instrumented.
- Active context lost across threads/coroutines.
- Proxy strips `traceparent`.
- Payment Service does not extract the header.
- Sampling or export drop.
- SDK errored/crashed before ending/exporting the span.
- A new trace was intentionally started at a trust boundary.
- Late span export / tail sampling has not yet decided.

### 29.2. Investigation Order

1. Retrieve `correlation_id`, `request_id`, `operation_id` from logs/response if available.
2. Verify whether the request actually reached the next hop via logs/network metrics.
3. Verify outbound `traceparent` was injected into request/metadata.
4. Verify the receiver extracted it and created a SERVER span with the right parent.
5. Check sampling policies on caller and receiver.
6. Check collector/exporter errors, drops, queues, and buffers.
7. Check whether the gateway/proxy reset the trace ID under trust policy.
8. Check ingestion delay and retention.
9. Check business operation state independently.
10. Add a regression test targeting the boundary where context was lost.

### 29.3. If Spans Exist Without a Visible Parent

Possible causes:

- Parent span was sampled/dropped.
- Receiver used a different context.
- Model uses a **span link** instead of parent–child.
- Parent span belongs to another trace per policy.
- Backend has not yet rendered full relations.

Do not fix this by forcing all spans to share the same parent ID; that corrupts the trace tree.

### 29.4. If Correlation ID Changes Between Hops

Check:

- Gateway normalizes or regenerates ID when header is invalid.
- Proxy overwrites `X-Request-ID` to generate a per-hop ID.
- Service creates a new ID because propagation middleware is missing.
- Queue producer does not copy metadata.
- Worker reads from body while producer placed it in headers.

If the organization uses **per-hop request IDs**, changing across hops is intentional; a **shared correlation key** or ID mapping is required.

### 29.5. If All Spans Share One Parent ID

Likely instrumentation sent the **original inbound header** to every downstream call instead of the active client span's context. This makes the trace look like an inaccurate star graph.

Tests must verify each hop injects the active client span context, especially when callers use custom HTTP wrappers.

### 29.6. If a Trace Appears Unusually Long

Check:

- Span not ended when a promise/callback failed.
- Does span end when a stream actually completes?
- Background job attached to a long-lived parent.
- Collector receiving late spans.
- Infinite retry loop.

**High span duration** can stem from incorrect lifetime instrumentation rather than a genuinely slow service.

## 30. Documenting Correlation/Tracing in API Contracts and Integration Docs

### 30.1. What Should Be Published?

In consumer-facing API docs:

| Topic | What to specify |
| --- | --- |
| Correlation header | Is `X-Correlation-ID` supported? |
| Caller-supplied ID | May it be sent, and how is it validated/regenerated? |
| Response echo | Is the correlation ID returned in response headers? |
| Format/length | Opaque ID, character/length limits |
| Trace Context | Is W3C `traceparent` accepted? |
| Trust policy | Is context reset across public boundaries? |
| Sampling | Does every request have a trace? (usually no) |
| Support workflow | Which IDs should callers supply when reporting errors? |
| Sensitive data | No tokens/PII allowed in correlation/tracing headers |
| Retention | How long can support look up IDs? (if published) |

### 30.2. OpenAPI Header Parameter for Custom Correlation ID

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      parameters:
        - $ref: '#/components/parameters/CorrelationId'
      responses:
        '202':
          description: Operation accepted
          headers:
            X-Correlation-ID:
              description: >
                Opaque correlation identifier accepted or generated
                by the gateway under its validation policy.
              schema:
                type: string
            Location:
              description: URI of the durable operation status resource
              schema:
                type: string
components:
  parameters:
    CorrelationId:
      name: X-Correlation-ID
      in: header
      required: false
      description: >
        Optional diagnostic ID for support. It is not a credential
        and does not define idempotency or authorization.
      schema:
        type: string
        minLength: 1
        maxLength: 64
~~~

This is an **illustrative OpenAPI snippet**. The 64-character limit is an API-chosen example; accepting a client-sent correlation ID does not force the server to echo it verbatim if it violates policy.

### 30.3. W3C Headers Can Be Described in Prose

OpenAPI can document headers as needed, yet avoid:

- Turning `traceparent` into a business property in the JSON body.
- Treating `traceparent` as a security scheme.
- Putting a fixed trace ID in examples and implying callers must copy that ID.
- Coupling consumers to a vendor-specific `tracestate`.

State clearly: "The API supports W3C Trace Context for propagation; public tracing headers are not used for authentication or authorization. The system may reset context under its trust policy."

### 30.4. HTTP Status and Response Headers Remain a Separate Contract

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
X-Correlation-ID: corr-7dd2a8e3d5
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/rate-limited","status":429}
~~~

`Retry-After` is the HTTP retry signal; the correlation ID only helps locate logs. Never derive retry timing from a correlation ID.

### 30.5. Returning Trace ID in Responses Is Optional

If an API wants to assist support/debugging, it may consider returning a trace ID in a dedicated server-managed header. However:

- Define who may view/query the ID.
- Do not expose tracing backend endpoints.
- Do not treat trace ID as proof of ownership.
- Do not promise every ID resolves to a trace given sampling/retention.

Returning only a correlation ID with internal mapping to traces is also a sound design.

## 31. Operational Roadmap for Rolling Out Instrumentation

### 31.1. Phase 1 — Standardize IDs and Logs

- Choose correlation ID convention and validation policy.
- Middleware generates an ID if missing.
- Structured logging carries IDs from request context.
- Response echoes ID when published in contract.
- Look up request ID/correlation ID in the log index.
- Do not log bodies/Authorization secrets.

This establishes investigability **even before full distributed tracing exists**.

### 31.2. Phase 2 — Instrument HTTP/gRPC

- Auto-instrumentation at gateway, Orders, Payment/Inventory.
- W3C Trace Context propagator.
- Verify incoming/outgoing `traceparent`.
- Verify trace trees and span durations.
- Prevent duplicate spans.
- Add fan-out/concurrency regression tests.

### 31.3. Phase 3 — Async Brokers and Operation Links

- Propagate context via broker metadata.
- Instrument worker consumer/processing spans.
- Use span links or parent–child per workload.
- Record event ID/operation ID in logs.
- Never use trace IDs for event deduplication.
- Test delayed processing and replay.

### 31.4. Phase 4 — Sampling, Collectors, and Privacy

- Select head/tail sampling based on risk/cost.
- Control baggage and vendor `tracestate`.
- Measure exporter/collector drops.
- Design retention and telemetry viewing permissions.
- Redact sensitive attributes at the source.
- Maintain an incident playbook for missing traces.

### 31.5. Phase 5 — Connect Investigation with SLOs

- Metrics for RPS/errors/p95–p99 latency.
- Exemplars if the backend supports them.
- Alerts identifying affected regions/services.
- Drill-down from metrics to traces, logs, and operation state.
- Verify tracing **does not add significant tail latency** or overload backends.

### 31.6. Canaries and Rollouts

When enabling new instrumentation:

- Watch CPU/memory of both apps and collectors.
- Watch outbound headers and avoid excessive metadata bloat.
- Verify logs contain no secrets/PII.
- Verify sampling stability and backend costs.
- Ensure requests do not fail if the telemetry pipeline drops.

An instrumentation change can also impact performance/reliability; roll out carefully rather than stopping once dashboards light up.

## 32. Common Mistakes When Using Correlation and Trace Context

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using correlation ID as access token | Privilege bypass upon knowing ID | Independent AuthN/AuthZ |
| Merging correlation ID with `Idempotency-Key` | Broken retry/idempotency | Separate IDs by semantics |
| Using trace ID instead of operation ID | Cannot verify business state post-async | Durable operation record |
| Every hop uses the same span ID | Trace tree cannot distinguish spans | Generate new span ID per span |
| Copying original `traceparent` to all downstreams | Broken parent relationships | Inject active client span context |
| Blindly trusting `traceparent` from Internet | Spoofing/cross-tenant trace poisoning | Trust boundary policy |
| Putting user email into correlation ID | PII leaked via logs/tickets | Opaque generated ID |
| Writing bearer token into baggage | Secret leaked to downstreams/telemetry | Strip/allowlist |
| Using baggage role/tenant for permissions | Authorization bypass | Trusted principal context |
| Putting `trace_id` as a metric label | High-cardinality metrics | Traces/logs/exemplars |
| Treating `trace-flags=01` as guaranteed storage | Missing traces mislead investigation | Understand sampling/export drops |
| Treating missing trace = request never happened | Wrong investigation conclusion | Logs/metrics/operation state |
| Treating 504 ERROR trace = uncommitted | Retry causes double charge | Check operation and idempotency |
| Instrumenting only HTTP servers | Missing spans for outbound calls | Instrument clients/dependencies |
| Forgetting context in thread pools | Trace breaks at async boundary | Context-aware wrappers/tests |
| Making batch consumer child of one message | Misrepresents multi-producer cause | Span links when appropriate |
| Stretching one trace across multi-day jobs | Oversized traces/hard retention | Separate traces, link via operation ID |
| Forgetting queue dwell/lag | Hides asynchronous latency | Messaging metrics/timestamps |
| Assuming proxies always forward `traceparent` | Trace breaks at gateway/CDN | Test ingress/egress propagation |
| Auto-instrumentation + overlapping custom spans | Wrong durations, inflated volume | Avoid double instrumentation |
| Not blocking log injection / oversized IDs | Fake logs/telemetry overload | Validate/escape/size limit |
| Attaching raw URL queries to spans/metrics | PII leakage, cardinality | Route templates/redaction |
| Trusting `tracestate` data blindly | Metadata spoofing/vendor abuse | Treat as untrusted propagation |
| Forcing default sampling policy everywhere | Misses rare errors or overloads collector | Design tailored sampling |
| Treating traces as sole audit trail | Sampling/drops lose evidence | Dedicated audit storage |
| Using span timestamps for business order | Clock skew and ingestion delay | Transaction/event versioning |
| Returning response trace ID without UI access controls | Multi-tenant telemetry leak | AuthZ/retention policy |
| Checking only that `traceparent` header exists | Header may be invalid/stale | Validate IDs and relationships |
| Tests without deterministic sampler | Flaky tests due to sampling | In-memory exporter/always-on in tests |
| Collector outage failing business requests | Reduced reliability due to telemetry | Async bounded export/fail-safe |

## 33. Practice Exercises and Suggested Answers

### Exercise 1 — How Does Correlation ID Differ from Trace ID?

A support ticket contains only `X-Correlation-ID: corr-81`, while the tracing backend uses trace IDs. Can you look up by correlation ID?

**Hint:** Yes, if middleware/logs record the correlation ID ↔ trace ID mapping. They are not by default the same ID, and tracing backends are not required to understand custom correlation IDs.

### Exercise 2 — Request ID and Operation ID After Retry

A client's first POST times out; the second succeeds. Two request IDs differ, yet both share one operation ID. Is this contradictory?

**Hint:** No. Request IDs can represent individual attempts; operation ID represents the durable business result. Idempotency policy keeps the same intent from creating duplicate effects.

### Exercise 3 — Is an ID a Credential?

A user submits another tenant's trace ID to request GET operation status. Is this allowed?

**Hint:** No. Trace/correlation IDs are only for investigation; the server still performs AuthN/AuthZ on the resource and tenant.

### Exercise 4 — Checking `traceparent`

Consider:

~~~http
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
~~~

Is this `traceparent` valid under the v00 format?

**Hint:** No. All-zero trace IDs are forbidden. The propagator must not accept it as a valid parent.

### Exercise 5 — Role of `parent-id`

Orders calls Payment over HTTP. What should the `parent-id` field in the outbound `traceparent` be?

**Hint:** The span ID of the context/span Orders is propagating for that call, usually the active CLIENT span; not a static span ID shared across the whole trace.

### Exercise 6 — Sampled Flag

A request has `trace-flags` `01`. Is it guaranteed the collector saved the trace?

**Hint:** No. The sampled flag is a hint/signal; backends may drop or apply other policies. Tracing does not replace authoritative state.

### Exercise 7 — `tracestate` and `baggage`

How do the two headers differ?

**Hint:** `tracestate` carries W3C trace-system-specific context; `baggage` carries propagated key–value context. Neither is a credential/authorization channel, and both may come from untrusted callers.

### Exercise 8 — Avoiding Data Leaks

A developer sets `baggage: email=real-user@company.com` for easy log filtering. Should they?

**Hint:** No. Baggage can propagate to many downstreams/third parties; use opaque correlation IDs and controlled logging, never put PII in baggage.

### Exercise 9 — Proxy Breaks the Trace

The gateway has a trace, yet Order Service starts a different trace while the request still returns 200. What should be checked?

**Hint:** Inbound/outbound `traceparent`, proxy rules, client instrumentation, extractors/samplers, and trust-boundary reset policies.

### Exercise 10 — Two Parallel Branches

Orders calls Inventory and Payment concurrently. Both branches share the same trace ID yet have different span IDs. Is this correct?

**Hint:** Yes, in the shared-trace model; distinct span IDs/parents distinguish parallel branches.

### Exercise 11 — Summing Durations

Inventory takes 80 ms and Payment takes 120 ms in parallel. Can we conclude the fan-out stage took 200 ms?

**Hint:** No. The critical path is likely closer to 120 ms plus overhead. Look at the timeline rather than summing all span durations.

### Exercise 12 — Async Worker 30 Seconds Later

Order API returns 202, and the worker receives the message 30 seconds later. Can the same trace continue?

**Hint:** Depends on instrumentation choices and workload. Metadata must be propagated; parent–child or span link/new trace can be used. Operation ID still connects the workflow durably.

### Exercise 13 — Batch Consumer with Two Producers

A worker processes a batch of events from two traces. Should both parent IDs be set on the same span?

**Hint:** A span has only one direct parent. Use span links to represent multiple contexts.

### Exercise 14 — Event Deduplication

Event `EVT-81` is delivered twice with two trace IDs. Which ID should the consumer use to avoid sending a duplicate email?

**Hint:** Event/business operation identity with idempotency policy, never trace ID.

### Exercise 15 — Retry After Timeout

A client sees a payment trace ERROR and sends a new POST with a different idempotency key. What is the risk?

**Hint:** Payment may already have committed; trace ERROR only reflects the observed timeout. Check operation state and retry the same logical intent per contract.

### Exercise 16 — gRPC Metadata

A gRPC request has `traceparent` in metadata yet no SERVER span appears. Why?

**Hint:** Metadata does not self-instrument; interceptors/propagators/SDK plus active sampling/export are needed.

### Exercise 17 — Deadlines

A developer puts a deadline timestamp into baggage and assumes every service will auto-abort upon expiry. Correct?

**Hint:** No. Deadlines/cancellations belong to a separate execution-control protocol, not enforced just because baggage holds a key.

### Exercise 18 — Tracing Backend Unavailable

The collector suffers an outage. Should a payment POST API reject all requests because it cannot export spans?

**Hint:** Generally, the telemetry pipeline should not dictate business availability. Use async bounded export/fail-safe behavior and separate audit/operation storage as business requires.

### Exercise 19 — Sampling and Metrics

Metrics measure 10,000 requests, while the trace UI shows only 400. Did 9,600 requests definitely fail?

**Hint:** No. It could be due to sampling, export drops, or retention. Metrics and traces serve different functions.

### Exercise 20 — High Cardinality

A team adds `trace_id` as a label on `http_requests_total`. Consequence?

**Hint:** Creates a nearly unique time series per trace, driving up cardinality and cost. Use traces/logs/exemplars instead of metric labels.

### Exercise 21 — Time in Traces

A child span has a start timestamp earlier than its parent because two hosts have a 30 ms clock skew. Did business order reverse?

**Hint:** Cannot conclude that. Check clock skew, span relationships, and monotonic durations; transaction order needs its own source of truth.

### Exercise 22 — Log Injection

A client sends a correlation ID containing newlines, causing text logs to show two forged lines. Remediation?

**Hint:** Validate/normalize/escape IDs, limit size, use structured logging, and avoid keeping raw untrusted input.

### Exercise 23 — Cross-Tenant Trace Poisoning

Tenant BETA intentionally sends a trace ID observed from ACME, and the tracing backend merges spans. Can trace ID be used for tenant authz?

**Hint:** No. Trust boundaries can restart traces; tenant metadata must be verified and the backend needs independent AuthZ.

### Exercise 24 — Span Without a Parent

Trace UI shows a consumer span without a parent yet with a span link to a producer. Is this automatically a bug?

**Hint:** No. Async/batch processing can use span links intentionally. Check instrumentation semantics before "fixing" it.

### Exercise 25 — Operation Status vs. Trace Status

The HTTP span shows ERROR due to client timeout, yet `GET /operations/OP-91` returns `succeeded`. Which determines the business outcome?

**Hint:** The published operation store/source of truth. The trace helps explain why the HTTP request did not receive its response in time.

### Exercise 26 — Correlation in OpenAPI

An API returns `X-Correlation-ID` for support, yet does not document this header. Where should it go?

**Hint:** Request header can use a Parameter Object `in:header` (if callers may send it), response header under `responses.headers`, with descriptions covering validation, viewing permissions, and non-credential nature.

### Exercise 27 — Test Has `traceparent` Yet Wrong Parent

A test only asserts HTTP requests carry `traceparent`, while all outgoing calls reuse an old parent ID. The test passes. What is missing?

**Hint:** Assert exact trace ID/span ID/parent relationships via an in-memory exporter or stub capture, not just header presence.

### Exercise 28 — Why Not Stretch One Trace Across Seven Days?

A payment is created today and reconciliation runs next week. Should the original trace remain open continuously?

**Hint:** Not necessary; long traces complicate retention/costs. Separate traces, span links/operation IDs, and audit records can connect them.

## 34. Checklist for Designing API Correlation and Distributed Tracing

- [ ] Clearly define **correlation ID, request ID, trace ID, span ID, operation ID, idempotency key** and each one's boundaries.
- [ ] Never use tracing/correlation IDs as credentials, proof of ownership, or idempotency keys.
- [ ] Define `X-Correlation-ID`/`X-Request-ID` header conventions if used, with clear scope and validation policy.
- [ ] When clients omit an ID, gateway/services generate a fresh opaque value per policy.
- [ ] Control length, character set, and log injection on client-supplied IDs.
- [ ] Never put emails, tokens, cookies, payment cards, or PII into correlation IDs.
- [ ] Parse W3C `traceparent` per format/version; reject all-zero trace/span IDs.
- [ ] Distinguish `traceparent` from `tracestate` and `baggage`.
- [ ] Never use client-sent `baggage`/`tracestate` to determine principal/tenant/permissions.
- [ ] Establish trust policies for public ingress and outbound third-party calls.
- [ ] If restarting traces at trust boundaries, implement appropriate correlation/linkage strategies.
- [ ] Create spans under the **active execution context**, never global mutable request/span IDs.
- [ ] HTTP gateways/clients/servers extract/inject context and avoid double instrumentation.
- [ ] gRPC metadata/interceptors propagate trace context where required.
- [ ] HTTP/gRPC retry attempts are distinguishable from logical operations.
- [ ] Parallel fan-out spans have distinct span IDs and accurate parent relationships.
- [ ] Thread pools/coroutines/callbacks do not lose active context or mix requests.
- [ ] Message brokers carry context via metadata/envelopes per contract.
- [ ] Async workers/batches/replays use parent–child or span links per chosen semantics.
- [ ] Do not stretch one trace indefinitely over multiple days when operation IDs/independent traces fit better.
- [ ] Operation ID/event ID/idempotency key retain separate roles for business status/deduplication.
- [ ] 202/504/timeouts/cancellations are not interpreted as business success/failure from traces alone.
- [ ] Logs are structured with `correlation_id`/`trace_id`/`span_id` where relevant.
- [ ] Use `http.route` templates and bounded attributes; never raw URLs/PII as metric labels.
- [ ] Metrics cover RPS, errors, p95/p99 latency, dependency timeouts, retries, and queue lag.
- [ ] Never place `trace_id`, `correlation_id`, or user/email in standard time-series labels.
- [ ] Understand head sampling, parent-based, tail sampling, and telemetry drop types.
- [ ] Never assume missing trace means request never occurred; never use sampled traces as sole audit trail.
- [ ] OTel exporters/collectors have buffer/limits, drop monitoring, and recovery on backend failure.
- [ ] Instrumentation does not make business requests synchronously dependent on the tracing backend.
- [ ] Redaction/data minimization happens before sensitive data is stored.
- [ ] Logs/traces/dashboards enforce authentication/authorization, retention, and tenant isolation.
- [ ] Lookup from correlation ID to traces and operations is documented and tested.
- [ ] Incident playbooks cover missing parents, broken propagation, clock skew, and export loss.
- [ ] Tests cover invalid/missing `traceparent`, malformed baggage, concurrency, retries, fan-out, async, and 401/403/504.
- [ ] Test environments use deterministic sampling/in-memory exporters when asserting spans.
- [ ] Requests across trust boundaries tested with forged client headers without elevating permissions.
- [ ] API docs/OpenAPI state correlation request/response headers, tracing support, and non-security nature of IDs.
- [ ] Only authorized synthetic data is used in telemetry examples and tests.

---

**Remember:** **Correlation IDs** link logs within an investigation context; **trace IDs** group spans in a distributed trace; **span IDs** identify individual steps and parent–child relationships; while **operation IDs, event IDs, and idempotency keys** govern business lifecycles and deduplication. **W3C `traceparent`/`tracestate`** standardizes trace context propagation, while **`baggage` is propagated metadata that cannot be trusted for authorization**. A reliable design propagates context properly across HTTP, gRPC, queues, and workers; uses span links for multi-source work; combines logs, metrics, traces, and authoritative operation state; and controls sampling, cardinality, PII, secrets, and tenant boundaries. **Traces explain the path and latency of what happened—they do not replace authentication, authorization, deadlines, idempotency, or proof that a transaction committed.**
