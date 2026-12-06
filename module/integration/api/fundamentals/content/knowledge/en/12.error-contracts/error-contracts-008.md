# Correlation IDs for Looking Up Errors During Integration Support

> **Chapter:** Designing Errors as Part of the Contract  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A sales system sends a shipment creation request and receives `500 Internal Server Error`. On the partner side, logs record thousands of requests per minute. If the consumer merely reports "the API failed this morning," support struggles to pinpoint the exact call, root cause, failing component, and whether side effects already happened. However, if the response includes a **correlation ID** such as `req_01JH8AZ2K5F6M4V9T3`, operators can use that ID to locate the corresponding logs or distributed trace, verify timing, and assist the consumer much faster.

The task does not stop at stuffing an arbitrary string into a header. Identifiers must have defined **scope, lifecycle, origin, cross-system propagation rules, logging practices, security controls, and lookup procedures**. Dropped responses, retried commands, gateway-generated errors, and asynchronous background tasks each require distinct linking strategies.

This lesson belongs to `INTEGRATION_API_FUNDAMENTALS`, where APIs serve as **communication contracts between systems**: spanning request–response, data exchange, HTTP semantics, errors, versioning, security, reliability, performance, and compatibility. **Correlation IDs are part of the error and integration supportability contract**, never substituting for error content, authorization, or authoritative business outcome verification.

After this lesson, you will be able to:

1. Explain the purpose and limits of correlation IDs when investigating API errors.
2. Distinguish **request ID**, **correlation ID**, **trace ID**, **span ID**, **business/operation ID**, **event ID**, and **idempotency key**.
3. Design correlation metadata across HTTP responses, Problem Details, and gateway/service logs.
4. Trace context propagation paths across proxies, services, databases, queues, and webhooks.
5. Handle missing HTTP responses, gateway-generated errors, retries, and asynchronous processing.
6. Build an integration support workflow providing sufficient evidence without leaking tokens or customer data.
7. Write acceptance criteria for uniqueness, linkability, security, performance, and compatibility of error metadata.

## 1. The Problem: "The API Failed" Is Rarely Enough to Investigate

Suppose a partner reports:

> Around 10 a.m., we called the shipment creation API and got a 504 error. Could you check?

This lacks context: hundreds of calls may have occurred in that minute; a request may traverse an API gateway, shipping service, and carrier provider, while `504` only indicates the gateway timed out waiting for upstream—it **does not prove** the request went unprocessed.

A far more helpful report:

```text
Environment: production
HTTP method: POST
API route: /v1/shipment-requests
Observed timestamp: 2026-11-27T03:00:06Z
HTTP status: 504 Gateway Timeout
X-Request-Id: req_01JH8AZ2K5F6M4V9T3
shipmentRequestId: srq_8245_1
Idempotency-Key: [redacted, share via secure channel if needed]
Did caller retry? Yes, once, preserving same intent
Final side effect: unconfirmed
```

This is **illustrative data**; IDs and timestamps do not refer to real transactions. Yet these details distinguish:

- **Which HTTP exchange** failed?
- **Which business task** was that exchange attempting?
- Was there a **retry** with the same intent, or a brand-new intent?
- Was the error emitted at the **gateway** or an **upstream service**?
- To verify the final outcome, look up by **business ID**, not merely HTTP status.

**Principle:** A correlation ID helps **locate evidence**; it is not self-contained proof that an error occurred in a specific component or that a transaction rolled back.

## 2. From "Correlation ID" to Distinct Identifiers That Must Be Separated

The term "correlation ID" is used differently across organizations. Some treat it as the ID of **one HTTP request**, others as the ID of **a multi-request business journey**, and others as a synonym for a distributed trace ID. Contracts must pick concrete definitions.

| ID Type | What Does It Identify? | Typical Scope and Lifecycle | Example |
| --- | --- | --- | --- |
| **Request ID** | One HTTP request entering the API boundary. | Usually differs per attempt, including retries. | `req_01JH8AZ2K5F6M4V9T3` |
| **Correlation ID** | A group of linked activities per application convention. | May span a sequence of requests/responses in one integration flow. | `corr_shipment_8245` |
| **Trace ID** | One distributed trace spanning multiple spans. | Preserved across hops when context propagates. | `4bf92f3577b34da6a3ce929d0e0e4736` |
| **Span ID** | One operation or processing leg within a trace. | Differs across spans. | `00f067aa0ba902b7` |
| **Business ID** | Business resource or entity. | Persists across resource lifecycle. | `shp_501` |
| **Operation/request-for-work ID** | An asynchronous processing intent. | Persists from acceptance to terminal state. | `srq_8245_1` |
| **Event ID** | A specific event notification. | Identifies messages and prevents duplicate processing. | `evt_7190` |
| **Idempotency key** | Same command intent across multiple resends. | Scope and retention governed by provider contract. | `ship-ord8245-attempt1` |
| **Support case ID** | A support ticket holding gathered evidence. | Follows support team ticket lifecycle. | `CASE-1042` |

These identifiers **do not substitute for one another**. A shipment creation command retried three times may have **three request IDs**, potentially multiple trace IDs, yet **one operation ID** and **one idempotency key** if representing the same intent under the contract.

### 2.1. Why Not Use Request ID as the Shipment ID?

A request ID locates a specific call; it is **not** a durable resource identifier. On retry, the new attempt's ID may change while the shipment must remain single. If a system mints a new shipment from every request ID, post-timeout retries risk creating duplicates.

### 2.2. Why Not Use Idempotency Key as the Default Support Lookup Key?

An idempotency key matches retries of the same intent per provider policy. It may contain consumer-generated strings, has a retention window, and stays constant across retries. A server-issued request ID works better for looking up individual attempt logs. For reconciling business outcomes, supplement with an operation ID or supported business identifier.

### 2.3. Publish the Exact Meaning of `correlationId`

An API can define:

- `requestId`: each HTTP call receives a unique value at the gateway.
- `correlationId`: client may supply this to group multiple calls in one workflow.
- `traceId`: managed by distributed observability infrastructure.
- `shipmentRequestId`: durably persisted shipment request ID.

If an API exposes only a single `correlationId`, specify clearly **whether it identifies one call, one workflow, or one trace**. Never leave SDKs and gateways to interpret it inconsistently.

## 3. Uniqueness Scope, Generation Point, and Retention Window

An identifier is useful only when systems know how to generate, propagate, store, and query it.

### 3.1. Generating IDs at the Request Boundary

A common policy: the gateway or API edge **generates a server request ID** upon receiving a request; if a valid ID arrives from trusted infrastructure, it may inherit it per rules. Internal services record the same **public request ID** in logs and may generate additional **local span IDs** or hop-specific IDs.

Server-issued IDs should:
- Have negligible collision probability within **the log scope and retention window** queried.
- Never depend on table names, IP addresses, phone numbers, emails, or mutable data.
- Be short enough to share in error reports, with stable charset/length, free of newlines or control characters.
- Be generated prior to business execution so early-stage failure logs still carry it.
- Be included in both success and failure responses wherever layers **actually produce an HTTP response**.

Illustrative view:

```text
requestId: req_01JH8AZ2K5F6M4V9T3
scope: single HTTP request entering the public API
issuer: API gateway
propagation: gateway -> service -> internal clients
retention: tied to log retention policy, not business resource lifetime
```

These values are **illustrative conventions**. No HTTP standard requires every API to use the `req_` prefix.

### 3.2. Should Clients Generate Correlation IDs Themselves?

Yes, optionally. When clients need to link multiple requests within a workflow, they can send a client-generated ID via an agreed header like `X-Correlation-Id`. However, the server must never blindly trust this header as **the sole unique log identifier**: client-supplied strings can collide, be forged, be excessively long, or inject log-breaking characters.

A practical policy:

1. Clients may send `X-Correlation-Id` to group related operations.
2. The gateway **validates** format, length, and input acceptance rules.
3. The gateway still mints its own **dedicated server request ID** per attempt.
4. Logs store both `requestId` and `clientCorrelationId` when accepted and useful.
5. During support, look up by server request ID first; correlation IDs group related calls without automatically granting permission to view them.

### 3.3. Uniqueness Must Match the Search Scope

"Unique on one machine" fails when production spans multiple replicas and regions. Use UUIDs or distributed ID generators. **Never rely on guessing or decoding timestamps/shards from the ID** to search; rely on proper log indexing and tracing backends.

High uniqueness does not replace access control. Even an unguessable ID can leak and is never a credential.

## 4. Designing Error Responses with Lookup IDs

Suppose an API receives invalid data types:

```http
POST /v1/shipment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
X-Correlation-Id: checkout-8245

{
  "orderId": "ord_8245",
  "packageWeightGrams": -5
}
```

An illustrative response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_01JH8AZ2K5F6M4V9T3

{
  "type": "https://api.example.test/problems/invalid-package",
  "title": "Invalid package",
  "status": 422,
  "detail": "Package weight must be greater than 0.",
  "code": "INVALID_PACKAGE_WEIGHT",
  "requestId": "req_01JH8AZ2K5F6M4V9T3"
}
```

This is an **illustrative schema** using Problem Details (`application/problem+json`). Within Problem Details, fields like `type`, `title`, `status`, and `detail` carry standard meanings; `code` and `requestId` here are **API-published extension members**.

### 4.1. Distinct Roles Within One Error

| Component | Used To | Should Not Be Used To |
| --- | --- | --- |
| **HTTP 422** | Classify the exchange outcome at the HTTP layer. | Uniquely pinpoint one transaction among millions. |
| **`code: INVALID_PACKAGE_WEIGHT`** | Tell consumers the stable application error type for handling. | Look up logs for a single specific request call. |
| **`detail`** | Help human readers understand and fix input safely. | Serve as a stable machine-readable error code; wording may change. |
| **`requestId`** | Provide a log/trace lookup key for this specific exchange. | Assert the shipment was not created, or prove caller authorization. |
| **`type`** | Identify the problem category and optionally point to docs. | Replace all support metadata or request IDs. |
| **`instance` if used** | Identify a specific problem occurrence per Problem Details. | Assume a publicly accessible URL anyone can fetch. |

### 4.2. Header or Body: Should You Return Both?

If an API exposes `X-Request-Id` and `requestId` in the body, **guarantee they match** for the same response, or document clearly if they serve distinct roles. Returning the header helps when clients cannot parse JSON bodies; returning it in the body helps support when users paste only application error logs.

Not every error has a body: `204 No Content` carries no body, and failed responses can be intercepted by proxies, truncated in transit, or return another Content-Type. Therefore, **do not build workflows relying on only one location**. Some APIs publish headers only, others both; consistency with the contract is key.

### 4.3. Request ID Is Not an HTTP Requirement

`X-Request-Id` and `X-Correlation-Id` are **header conventions**, not universal HTTP mandates. An organization may choose different header names or standard trace-context headers for observability. For any new API, documentation must specify:
- Exact header names and allowed character sets.
- Whether the server regenerates IDs when omitted or malformed by clients.
- Across which responses—successes, validation failures, gateway errors—IDs appear.
- Where clients find the ID when no JSON body exists.
- Whether IDs propagate downstream and how context gaps are handled.

## 5. A Request Flowing Through Gateways, Services, and Dependencies

Correlation IDs deliver maximum value when components follow unified propagation rules.

```mermaid
sequenceDiagram
    autonumber
    participant C as Partner Client
    participant G as API Gateway
    participant S as Shipping Service
    participant D as Database
    participant P as Carrier Provider
    C->>G: POST /v1/shipments + clientCorrelationId
    G->>G: Mint requestId and trace context
    G->>S: Request + requestId + appropriate traceparent
    S->>D: Query/write data
    D-->>S: Result
    S->>P: Call external API per contract
    P-->>S: Error or success
    S-->>G: HTTP response + error metadata
    G-->>C: Response + X-Request-Id
    Note over G,S: Logs across hops linked via requestId/traceId
```

The diagram shows an **illustrative flow**; not every request hits both DB and external partners. From an operational viewpoint:
- **Gateway** logs timestamp received, route template, permitted client identity/tenant, status sent to client, upstream target, and connection/timeout errors if any.
- **Shipping service** logs request ID, trace/span context, validation step, business error code, and side-effect outcome if appropriate.
- **DB/queue** can record span/operation IDs; there is no need to push every public ID into every storage record needlessly.
- **Carrier provider** may not support the same request ID format. Store a **mapping** between internal IDs and partner-returned request/transaction IDs where terms and technology allow.

### 5.1. Multi-Hop Tracing Is Not a Single Unchanging ID String

A trace contains multiple spans. Each span has a **different span ID**, sharing a **trace ID** when context holds. Gateways and services can share the **public request ID** for support lookup without forcing identical span IDs everywhere.

If every service invents a fresh request ID and **drops the external link**, support cannot stitch logs together. Better approaches:
- Log `externalRequestId` or `rootRequestId` from the gateway at every hop.
- Each hop may record its own `localRequestId`, `traceId`, and `spanId`.
- Traces reflect parent–child relationships via trace context and metadata.

### 5.2. Intermediate Services Are Also Clients

Shipping service is a **server** to the gateway, yet a **client** when calling the carrier provider. If the provider returns a request ID on error, the service can record `providerRequestId` and provider name in protected logs, linked to the root request ID. Avoid leaking internal IDs and internal hostnames into public responses without a contract purpose.

## 6. Trace IDs and W3C Trace Context

Across multi-service topologies, distributed tracing is standard. **W3C Trace Context** defines headers like `traceparent` and `tracestate` to propagate trace context across compatible components.

Example `traceparent` header (version 00):

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Illustrative parts:
- `00`: format version.
- `4bf92f3577b34da6a3ce929d0e0e4736`: 16-byte **trace ID**, formatted as 32 hex characters.
- `00f067aa0ba902b7`: 8-byte **parent ID** in the header, representing the caller's span.
- `01`: trace flags; in the current format, the sampled bit has defined semantics and **does not guarantee every span was recorded/persisted**.

Example of two logs sharing a trace:

```json
{
  "service": "api-gateway",
  "requestId": "req_01JH8AZ2K5F6M4V9T3",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "httpStatus": 504
}
```

```json
{
  "service": "shipping-service",
  "requestId": "req_01JH8AZ2K5F6M4V9T3",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "b7ad6b7169203331",
  "operation": "create-shipment",
  "outcome": "processing"
}
```

**Trace IDs and request IDs do not share a mandatory format.** An organization may adopt trace IDs as its primary lookup key, yet when aiming for W3C compatibility and public APIs, document the mapping clearly rather than labeling everything `correlationId`.

### 6.1. Trace Context Must Be Handled at Trust Boundaries

Caller-sent trace headers are **untrusted input**. Gateways must validate format/bounds, enforce sampling and propagation policies, and decide whether to continue or start a fresh trace at each boundary. Never trust external `tracestate` or baggage values to authorize requests or pick tenants.

**Baggage** (if used) propagates metadata across services; never put tokens, addresses, emails, health info, account numbers, or secrets into it. Propagating traces across external partners requires evaluating metadata sharing, privacy, and compatibility.

### 6.2. Tracing Can Be Incomplete

Sampling drops some spans. Process crashes or collector outages create missing trace segments. Not finding a span **never proves** a request did not run or a DB did not commit. To confirm side effects, check authoritative audit/DB records, operation IDs, or source-of-truth systems.

## 7. Embedding Correlation IDs in Structured Logs

Structured logs enable search and correlation far better than plain strings like "API error":

```json
{
  "timestamp": "2026-11-27T03:00:06.250Z",
  "environment": "production",
  "service": "shipping-service",
  "route": "POST /v1/shipment-requests",
  "httpStatus": 422,
  "applicationErrorCode": "INVALID_PACKAGE_WEIGHT",
  "requestId": "req_01JH8AZ2K5F6M4V9T3",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "operationId": "srq_8245_1",
  "durationMs": 41,
  "outcome": "rejected-validation"
}
```

Helpful practices:

1. **Consistent key names** across services, or clear mapping queries/adapters.
2. **Timezone-aware timestamps**, preferably ISO 8601/UTC; synchronize clocks and account for skew.
3. **Templated routes** like `POST /v1/shipments/{id}` in metrics to avoid cardinality explosions; logs may hold IDs under access controls.
4. **Separate HTTP status from error code**, rather than burying everything under a vague `error` field.
5. **Per-layer timings**: gateway duration differs from service duration and end-to-end business completion latency.
6. **Stable error codes** so consumers/support group root causes reliably instead of mutable prose messages.
7. **Sensitive data masked/omitted**; never dump entire headers/bodies just to capture an ID.

### 7.1. Event-Based or State-Based Logging?

A request passes multiple milestones:
- `received`
- `authenticated`
- `validation-rejected`
- `business-intent-recorded`
- `upstream-call-started`
- `upstream-timeout`
- `response-sent`

Each milestone needs the request ID and relevant metadata. Yet logging every step verbosely on every request is unnecessary: balance performance, observability, log volume, retention, and data risk. For investigating **business outcomes**, commit and operation-state logs outweigh a mere "started" message.

### 7.2. Evidence Must Match the Observing Component

A `response-sent` log only shows the application handed the response to the socket—it **does not prove the client received and read the full body**. A `business-committed` log is reliable if emitted after a successful commit, though transaction scope and downstream dependencies still matter.

**Traces represent evidence from each component's vantage point**, not absolute truth about the entire exchange.

## 8. When Error Responses Are Generated by the Gateway

A request may never reach the business service, yet the client still receives an HTTP response. For instance, a gateway may:
- Return `413 Content Too Large` when body size exceeds limits.
- Return `429 Too Many Requests` per rate-limit policy.
- Return `401 Unauthorized` when tokens fail edge validation.
- Return `502 Bad Gateway` for invalid upstream connections/responses per gateway rules.
- Return `504 Gateway Timeout` when upstream wait exceeds timeout.

### 8.1. Example 504 Response at the Edge

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_01JH8B7H6ETX9G5S27

{
  "type": "https://api.example.test/problems/gateway-timeout",
  "title": "Upstream did not respond in time",
  "status": 504,
  "code": "UPSTREAM_TIMEOUT",
  "requestId": "req_01JH8B7H6ETX9G5S27"
}
```

When the gateway generates responses directly, **it must attach the published correlation ID itself**; putting ID middleware only inside backend services is insufficient. Across CDN/edge proxies and gateways, define which layer owns the public ID and how it flows across layers.

### 8.2. Never Treat Request IDs as Proof of Where Processing Stopped

A client reports `req_01JH8B7H6ETX9G5S27`. Engineering inspects logs and finds:

```text
edge: response_status=504, upstream_wait=3.0s
gateway: request forwarded to shipping-service
shipping-service: request received, worker started
DB: commit_success at 5.1s
```

Here `504` was merely the **gateway's wait cutoff**, while the database work still committed. Use the **operation ID** to verify the outcome and avoid duplicate retries.

## 9. Missing HTTP Responses: Limits of Server-Returned IDs

When DNS fails, TLS handshakes fail, connections reset, or clients time out before receiving headers, **there is no guarantee any server-issued `X-Request-Id` exists for the client to read**.

Client applications can proactively generate:
- `clientAttemptId`: per-attempt local log identifier created by the client.
- `clientCorrelationId`: identifier linking multiple workflow requests.
- `idempotencyKey`: identifier held constant for the same business intent per contract.

Pre-call example:

```text
clientAttemptId: app-req-23c5
clientCorrelationId: checkout-8245
operationId: srq_8245_1
attempt: 1
requestSentAt: 2026-11-27T03:00:00Z
```

If no response arrives, the customer can send **clientAttemptId, UTC timestamp, route, environment, network error kind, and operation ID** to support. If the request reached the server and correlation headers were accepted, both sides can correlate logs. If the request never reached the gateway, **no server log will exist**.

### 9.1. Do Not Fabricate HTTP Statuses for Transport Errors

Examples:
- DNS failure: no HTTP status.
- Invalid TLS certificate: no HTTP status.
- Socket timeout: possibly no HTTP response received.
- `504 Gateway Timeout`: must come from an actual HTTP response emitted by a proxy/gateway.

Client SDKs must distinguish `NetworkError`/`TimeoutError` from `HttpError(status=504)`. Turning every timeout into a synthetic 504 sends support teams looking at the wrong layer and hides network path failures.

### 9.2. Absence of Server Logs Does Not Prove Unprocessed

Logs can be dropped, sampled out, delayed, stored in another region, or missing for certain hops. For side-effecting operations like charging or shipping, concluding "not processed" requires **authoritative business evidence**, not merely failing to find a request ID in logs.

## 10. Retries: One Intent, Multiple Attempts

Suppose a client sends `POST /v1/shipment-requests`; the server accepts it, yet the response is lost in transit. The client resends because the outcome is unknown.

| Attempt | HTTP Request ID | Client Correlation ID | Idempotency Key | Operation ID |
| --- | --- | --- | --- | --- |
| Attempt 1 | `req_A1` | `checkout-8245` | `ship-ord8245-attempt1` | `srq_8245_1` |
| Attempt 2 | `req_A2` | `checkout-8245` | `ship-ord8245-attempt1` | `srq_8245_1` |
| Attempt 3 | `req_A3` | `checkout-8245` | `ship-ord8245-attempt1` | `srq_8245_1` |

**Request IDs differ** so each attempt and specific failure can be traced. **Idempotency key and operation ID stay stable** for the same intent within contract limits. A workflow correlation ID can stay constant to group attempts; that is an application convention, not a guarantee every tracing product merges separate HTTP retries into one trace.

### 10.1. Should Trace ID Stay Constant Across Retries?

Depending on tracing architecture: an SDK may keep the same trace context across a journey or start a fresh trace per attempt linked via metadata/trace links. **Trace IDs do not strictly need to stay identical across distant retries.** What matters is never letting a changed trace ID alter business intent or duplicate shipments.

### 10.2. Use IDs for Support, Not Blind Retries

An HTTP `500`, `502`, or `504` never guarantees zero side effects. For write commands:
1. Keep the same idempotency key for the same intent if supported.
2. Look up status by operation ID or stable business key.
3. If retrying, enforce attempt caps, backoff, jitter, and total deadline.
4. Never initiate a new business request while the previous outcome is undetermined.
5. Reconcile or escalate to support if the idempotency retention window has expired.

Correlation IDs find attempts; **idempotency mechanisms and authoritative state** determine whether repeating is safe.

## 11. Asynchronous Processing: Request IDs Do Not Follow Tasks Forever

An API can return `202 Accepted` and process work asynchronously via queues/workers. Once the initial HTTP response completes, **that response's request ID is no longer enough** to convey final task status.

Example:

```http
POST /v1/certificate-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: certificate-cmp-123

{
  "completionAttemptId": "cmp_123"
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_123
X-Request-Id: req_001

{
  "issuanceRequestId": "cerq_123",
  "processingStatus": "PENDING"
}
```

Later, the client checks status:

```http
GET /v1/certificate-requests/cerq_123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req_002

{
  "issuanceRequestId": "cerq_123",
  "processingStatus": "FAILED",
  "failureCode": "CERTIFICATE_TEMPLATE_UNAVAILABLE"
}
```

**HTTP 200 on the GET indicates the status lookup succeeded**, not that certificate issuance succeeded. The two request IDs `req_001` and `req_002` differ; `issuanceRequestId` stays constant to trace the full task and its final error.

### 11.1. Linking HTTP Requests to Queues

When queues/workers support metadata, record:
- `operationId` as the durable identifier.
- `originRequestId`: initial request that triggered task creation.
- `trace context`/trace links across queues when safe and supported.
- `eventId` per queued message.
- `attemptNumber` or worker retry metadata.

Do not use `originRequestId` as a message/job deduplication key: one task can produce multiple messages and internal retries. Deduplicate at the appropriate business/consumer level.

### 11.2. Broken Traces Between HTTP and Deferred Execution

A task may run hours later or on another system without continuous trace context support. Persisting `operationId` and `originRequestId` in state/audit tables can matter far more than trying to keep one trace span open for hours. Distributed tracing can use trace links or metadata relationships to explain async flows.

## 12. Webhooks and External Partners

When emitting a webhook announcing shipment creation, consumers must distinguish:

```json
{
  "eventId": "evt_7190",
  "eventType": "ShipmentCreated",
  "shipmentId": "shp_501",
  "originOperationId": "srq_8245_1",
  "occurredAt": "2026-11-27T03:00:07Z"
}
```

- `eventId`: identifies **the notification** for duplicate detection.
- `shipmentId`: identifies **the shipment**.
- `originOperationId`: links back to the accepted **shipment creation request**.
- HTTP request ID of the webhook delivery: traces **that specific delivery attempt**, distinct from event ID.
- Trace IDs can link further when both parties agree to share context across security boundaries.

If a webhook fails 5 times and is retried, each delivery attempt can carry a unique request ID while **`eventId` stays unchanged** for the same event. Never generate a new event ID per retry if the event contract uses IDs for deduplication.

### 12.1. When Each Partner Uses Different ID Formats

A carrier might return `X-Provider-Request-Id` in its own format. An orchestration API should store a mapping:

```text
ourRequestId       = req_01JH8AZ2K5F6M4V9T3
ourOperationId     = srq_8245_1
providerName       = carrier-A
providerRequestId  = carrier-req-7782
providerShipmentId = carrier-shp-901
```

Because values can collide across carriers, **qualify lookups by source system and account scope** when querying partner IDs. Never force both parties onto one ID string when ownership, formatting, and lifecycles differ.

## 13. An Actionable Integration Support Workflow

The goal is enabling consumers to supply enough evidence without sending tokens or full customer payloads.

### Step 1 — Gather Minimal Evidence from the Consumer

Request the following when available:
- Environment (test/production) and **disclosable** organization/support account ID.
- Endpoint as a route or sanitized path; HTTP method.
- Timestamp with timezone, ideally UTC, plus approximate window.
- HTTP status or transport error type; if response arrived, Content-Type and application error code.
- **Server request ID** from header/body, if received.
- **Client attempt/correlation ID**, if no server request ID exists.
- **Operation/business ID** to check side effects, shared via contract channels.
- Retry count and whether idempotency key was preserved or changed.
- Subsequent business state observed (shipment created, processing, unknown).

Never ask for **bearer tokens, API keys, cookies, passwords, payment details, or full personal data** in ordinary support tickets.

### Step 2 — Verify Support Scope Before Querying Data

Support must verify whether the inquiring partner/account is authorized for the transaction being queried. **Having a request ID does not confer permission to inspect logs or data.** An ID could leak via screenshots, emails, or another tenant's system.

### Step 3 — Start at the Boundary Closest to the Consumer

Search the server request ID in gateway/edge logs:
- Did the request arrive?
- Which component generated the HTTP response?
- What actual HTTP status was sent?
- Which upstream was selected and did it reply validly?
- Are there trace IDs or downstream IDs to follow further?

If not found, check log scope, retention window, timestamps/timezones, deployment region, sampling, and client-side code. Do not prematurely declare the request was never sent.

### Step 4 — Follow Traces into Services and Dependencies

Use trace IDs/spans, root request IDs, or mapped IDs to inspect logs:
- Did the service receive the request, authenticate, and pass validation?
- Did it call DB/providers/queues?
- What errors occurred at each hop?
- Where and when were 500/502/504 errors generated?
- What task and state did the DB/queue record?

### Step 5 — Verify Side Effects Using Business IDs

For commands creating shipments, charging payments, or issuing certificates, query by **operation ID or business ID** in the authoritative system. **Never infer final outcomes from a request ID.** Results may be committed, processing, failed, compensated, or still unknown.

### Step 6 — Reply to the Consumer with Concrete Actions

A good reply states:
- Whether the request was located and up to which layer.
- Verified root cause or active hypothesis under investigation.
- **Confirmed business state** or what remains uncertain.
- Safe recovery steps: fix data, look up status, retry with idempotency, or await support.
- Support case ID, update channel, and contract changes if relevant.

Never disclose internal hostnames, stack traces, SQL, other tenant identities, or security details in support replies.

## 14. Support Request Template for Consumers

Standardize an easy-to-copy template using secret-free fields:

```text
Subject: API shipment request – 504 error – req_01JH8B7H6ETX9G5S27

Environment: production
Timestamp: 2026-11-27T03:00:06Z
Method and route: POST /v1/shipment-requests
HTTP status: 504 Gateway Timeout
Application error code: UPSTREAM_TIMEOUT
Server request ID: req_01JH8B7H6ETX9G5S27
Client correlation ID: checkout-8245
Operation ID: srq_8245_1
Attempt count: 2 (initial + 1 retry)
Idempotency: preserved same key for same intent
Business outcome: unconfirmed; no new request created
Support request: verify operation state and advise next step
```

If no server request ID was returned, the template should explicitly state **"no HTTP response received"** or **"server returned no ID"**, rather than inventing a server ID. Support can then use client-generated correlation IDs, timestamps, and operation IDs within evidentiary limits.

## 15. Security and Privacy of Correlation IDs

Correlation IDs look harmless, yet often sit alongside logs carrying user data, tokens, payloads, and business journeys. Hence they need a dedicated threat model.

| Risk | Manifestation | Mitigation |
| --- | --- | --- |
| **Putting PII inside IDs** | ID embeds email, phone, full name, or sensitive record ID. | Generate opaque IDs; separate personal identifiers from lookup IDs. |
| **Header injection/log forging** | Client sends ID containing control characters, newlines, oversized strings. | Validate charset, length, and escape before logging. |
| **ID collision/spoofing** | Two clients reuse the same ID to cause ambiguity. | Generate dedicated server request IDs; limit trust in client correlation IDs. |
| **Trace context/baggage leaks** | Propagating sensitive metadata across services or third parties. | Propagate only needed metadata, restrict baggage, enforce trust boundaries. |
| **Unauthenticated log lookup** | Anyone holding a request ID can read raw logs/transactions. | Authenticate staff and enforce tenant-scoped permissions, support scope, and audits. |
| **Internal architecture exposure** | Error body leaks private IPs, DB names, clusters, stack traces. | Return error code and request ID; keep technical details in protected logs. |
| **Unintended cross-session tracking** | Long-lived per-user correlation ID enables cross-activity tracking. | Bound ID scope/lifetime; avoid unnecessary long-term tracking identifiers. |
| **Log/trace flooding** | Caller spawns endless IDs/traces to exhaust storage. | Rate limits, sampling, quotas, and metadata size limits. |
| **Leaks via support URLs** | IDs and private details exposed in widely shared query strings. | Use authenticated support portals, minimize PII, keep credentials out of URLs. |

### 15.1. Lookup IDs Are Not Access Credentials

A route like `/support/requests/{requestId}`, if implemented, must enforce **authorization**; never let anyone holding an ID view full logs. For shareable support links, require proper capability mechanisms (scoped tokens, expiration, revocation), never treating plain request IDs as security secrets.

### 15.2. Never Trust Tenant Identity from Correlation Inputs

A client can send `X-Correlation-Id: tenantB-...`. That string is **no proof** the client belongs to tenant B. Tenant identity and permissions must come solely from verified auth context and authoritative data.

### 15.3. Retain Data Under Minimization Principles

Request IDs can appear in short-term logs, sampled traces, long-term audits, and support tickets. Enforce retention policies, access restrictions, compliant deletion, and synchronization across log and support systems. Never retain sensitive full payloads for months solely to look up an ID.

## 16. Performance and Observability: Avoid Turning Logs into Bottlenecks

Adding IDs to requests/responses consumes minimal bandwidth, yet logging and storing every span/log at maximum verbosity impacts cost, latency, and operability.

### 16.1. Balancing Logs, Metrics, and Distributed Traces

| Signal Type | Best Used For | Caveat |
| --- | --- | --- |
| **Structured logs** | Finding specific requests, error causes, business outcomes. | Proper indexing, PII protection, clear retention. |
| **Metrics** | Tracking error rates, latency, SLA/SLO, retry rates. | **Never use request ID/trace ID as metric labels** due to extreme cardinality. |
| **Distributed traces** | Visualizing cross-hop paths and per-span latency. | Sampling and dropped spans can yield incomplete traces. |
| **Business audit/status** | Verifying side effects, transaction state, final outcome. | Business access control and retention; do not depend purely on traces. |
| **Support tickets** | Attaching evidence and incident communications. | Store only necessary details; never use tickets as raw token stores. |

Reasonable metric: `api_errors_total{route="/v1/shipment-requests",status="504"}`. Unreasonable: adding `requestId="req_..."` as a label per request, exploding label series count.

### 16.2. When Logs Live Across Multiple Stores

One request ID might span:
- Edge logs retained for 7 days.
- Service logs retained for 14 days.
- Sampled traces with a different retention period.
- Business audits retained longer per policy.

These numbers are **illustrative**, not prescriptive retention recommendations. Support teams must know **which system holds what data and for how long**. Once logs expire, be transparent that hop-by-hop details are unavailable while checking business systems if authorized.

## 17. Web Clients and CORS: Reading IDs from Response Headers

A browser on another origin can receive an API HTTP response, yet JavaScript **cannot automatically read every response header** unless CORS exposes them.

Example actual CORS response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Expose-Headers: X-Request-Id
X-Request-Id: req_01JH8AZ2K5F6M4V9T3

{
  "type": "https://api.example.test/problems/invalid-package",
  "title": "Invalid package",
  "status": 422,
  "code": "INVALID_PACKAGE_WEIGHT",
  "requestId": "req_01JH8AZ2K5F6M4V9T3"
}
```

`Access-Control-Expose-Headers` lets the frontend read `X-Request-Id` when CORS permits the response. Without it, JS can still read a CORS-allowed body yet cannot access the custom header.

Note as well:
- CORS preflight uses `Access-Control-Allow-Headers` to permit **request headers** sent by clients; it does not replace `Access-Control-Expose-Headers` on responses.
- Backend-to-backend clients are not governed by browser CORS, though they still require authentication and authorization.
- If preflight fails or CORS blocks the actual response, JS may **fail to extract IDs from either headers or body** even if the gateway logged the request. Fall back to client IDs/timestamps.
- With credentialed CORS, configure allowed origins and credential headers strictly per CORS rules; avoid reckless wildcard origins.

### 17.1. Error Message Displayed to End Users

The UI can display:

> Unable to complete the operation. Please retry per instructions or contact support with reference code: `req_01JH8AZ2K5F6M4V9T3`.

Never display raw stack traces or ask users to screenshot/send tokens. Show the server ID only if actually received in the response; otherwise show the stored client attempt ID and note it is an application-side ID.

## 18. Describing Contracts and Error Conventions in OpenAPI

An API should document correlation fields on **every response where they can appear**, not merely in prose introductions.

Abbreviated OpenAPI 3.1 example:

```yaml
openapi: 3.1.0
info:
  title: Shipping API
  version: 1.0.0
paths:
  /v1/shipment-requests:
    post:
      summary: Accept a shipment creation request
      responses:
        "202":
          description: Request accepted
          headers:
            X-Request-Id:
              description: Server ID of the HTTP exchange for support lookup.
              schema:
                type: string
        "422":
          description: Request is syntactically valid but invalid per contract.
          headers:
            X-Request-Id:
              description: Server ID for error lookup.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type:
                    type: string
                  title:
                    type: string
                  status:
                    type: integer
                  code:
                    type: string
                  requestId:
                    type: string
        "500":
          description: Unexpected server error.
          headers:
            X-Request-Id:
              description: Support ID if emitted by the responding layer.
              schema:
                type: string
```

This is an **illustrative** contract sketch, not a full production OpenAPI spec (missing request schemas, security, complete responses, reusable problem schemas, range errors, etc.). In real deployments, document gateway errors (`401`, `429`, `502`, `504`) and response-less scenarios. Never promise **every network/TLS failure carries `X-Request-Id`**, since an HTTP response does not always exist.

### 18.1. One Consistent Error Convention Across Layers

The API team can standardize:
- HTTP status classifies protocol errors.
- `code` is a stable application error code free of PII.
- `requestId` identifies the exchange that produced the response.
- `operationId` is returned for long-lived stateful operations.
- `X-Request-Id` header is emitted from the edge on applicable responses.
- Error bodies use Problem Details whenever a JSON body is sent.
- Public errors never expose internals; detailed diagnostics reside in internal logs/traces.

Some gateway errors never reach the service. The gateway itself must implement matching error schemas/correlation so frontends do not receive an utterly different format when a 422 becomes a 504.

### 18.2. Versioning Correlation Metadata

Renaming `X-Request-Id` to `X-Trace-Id` is not harmless if consumers rely on the old header when opening tickets. Assess:
- Do field/header names or semantic scopes change?
- Do ID format/length changes affect validation, SDKs, or log parsers?
- Will both headers coexist during transition, and do they hold the same or different IDs?
- Can internal lookup tools still find previously issued IDs?
- Have browser clients updated `Access-Control-Expose-Headers`?

**An ID string lacking clear semantics and lifecycle cannot sustain long-term compatibility.**

## 19. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Returning only `500` and "Unexpected error." | Impossible to pinpoint the call quickly. | Add server request ID and stable application error code. |
| Treating `requestId` as proof of rollback. | Retries cause duplicate side effects. | Query operation/business ID and authoritative state. |
| Reusing one request ID across retries. | Logs cannot separate individual attempts. | New request ID per attempt; keep idempotency key for same intent. |
| Naming every kind of ID `correlationId`. | Clients confuse scope and lifecycle. | Separate request/trace/business/event/idempotency IDs. |
| Blindly trusting client-sent IDs. | Collisions, log injection, spoofing, or overload. | Validate and mint dedicated server IDs as needed. |
| Service returns IDs while gateway errors omit them. | Cannot trace edge 502/504 incidents. | Generate/propagate IDs at the response-emitting boundary. |
| Using `traceId` as a metric label. | Cardinality explodes, inflating monitoring cost. | Keep IDs in logs/traces; bound metric label values. |
| Inconsistent timezones. | Searching wrong time windows. | Use UTC/timezone-aware timestamps, account for clock skew. |
| Using request IDs as support credentials. | Leaks logs/PII to unauthorized parties. | Authenticate, authorize per tenant, and audit support lookups. |
| Embedding tokens/emails in IDs or baggage. | Data leaks across multiple services. | Propagate minimal, safe metadata only. |
| Dropping context across queues. | Worker errors cannot be linked to original requests. | Store operation ID, origin request ID, and trace links where apt. |
| Assuming missing trace means request never ran. | False conclusions from sampling/dropped logs. | Cross-check business audits and authoritative state. |
| Using webhook delivery ID as event ID. | Retried webhooks get processed twice. | Durable event ID; separate delivery attempt ID. |
| Putting request ID only in JSON body. | Unparseable responses or gateway rewrites lose the ID. | Header and/or body per contract, with clear fallbacks. |
| Forgetting to expose custom headers via CORS. | Frontend cannot read ID for support tickets. | Set `Access-Control-Expose-Headers` on actual responses. |
| Promising every failure carries a server request ID. | DNS/TLS/client timeouts cannot fulfill the promise. | State guarantee scope and fall back to client attempt IDs. |
| Changing ID formats without notifying SDKs. | Old clients reject or truncate IDs. | Define IDs as opaque strings with compatibility rules. |

## 20. Given–When–Then Acceptance Criteria

These tests describe **observable behavior** in test environments without tying to a single logging/tracing tool.

### AC-01 — Validation Error Includes Lookup ID

```gherkin
Given the API publishes the X-Request-Id header and requestId extension in error bodies
When the client sends an invalid request and the service returns 422
Then the client receives a non-empty X-Request-Id
And requestId in the body equals the X-Request-Id value per contract
And support can find logs for that attempt using the ID within retention
```

### AC-02 — Gateway-Generated Error Still Carries an ID

```gherkin
Given the gateway emits a 504 response due to upstream timeout
And the business service may not have returned an HTTP response
When the client receives the 504 response
Then the gateway attaches a server request ID per contract
And the gateway records wait duration and upstream target in protected logs
And the public response contains no internal IPs, stack traces, or access tokens
```

### AC-03 — Retries Distinguish Individual Attempts

```gherkin
Given the client creates a shipment with operation ID O and idempotency key K
And the first response is lost
When the client retries with the same intent and key K
Then each HTTP attempt receives a distinct request ID
And operation ID O and idempotency key K continue representing the same intent
And the provider creates no extra shipment beyond committed idempotency rules
```

### AC-04 — No Response Means No Fabricated Server ID

```gherkin
Given the client hits a DNS failure before connecting to the API
When the client library throws NetworkError without an HTTP response
Then the client does not assign HTTP status 500, 502, or 504
And does not label a client-generated ID as a server request ID
And the support report can use client attempt ID, timestamp, and route
```

### AC-05 — Context Across Services and Workers

```gherkin
Given the API accepts async task O with root request ID R
When the task is enqueued and processed by a worker
Then business state remains identified by operation ID O
And worker audits/logs link back to O and root request R per rules
And the notification event ID differs from both operation ID and request ID
```

### AC-06 — Nobody Views Logs Solely by Having a Request ID

```gherkin
Given tenant A has request ID R for a sensitive transaction
And a user in tenant B learns string R
When that user attempts to open support info for R
Then the system enforces authentication and tenant-scoped authorization
And discloses no logs, payloads, or outcomes belonging to tenant A
```

### AC-07 — Incoming Correlation Header Is Validated

```gherkin
Given clients are permitted to send X-Correlation-Id per contract
When a client sends an ID with control characters or exceeding size limits
Then the gateway rejects or normalizes it per published policy
And does not write the raw dangerous string into logs
And the trusted server request ID still follows internal generation rules
```

### AC-08 — Browser Reads ID from Actual Response

```gherkin
Given a browser on a CORS-permitted origin calls the API
When the API returns an error response with header X-Request-Id
Then the actual response exposes X-Request-Id via CORS
And JavaScript on the permitted origin can read that support ID
And a disallowed origin receives no access merely by knowing a request ID
```

### AC-09 — Terminal Business Error Differs from Lookup HTTP Status

```gherkin
Given certificate request O was accepted with HTTP 202
And the worker later records processingStatus FAILED
When the client uses GET to look up status of O
Then the GET response has its own lookup request ID
And HTTP 200 on the GET is not mistaken for certificate issuance success
And the client receives FAILED status and terminal error code per contract
```

### AC-10 — Dropped Trace Span Still Leaves Reconciliation Path

```gherkin
Given distributed trace sampling did not persist all spans
And operation ID O was recorded in the business state store
When support cannot locate some request spans
Then support does not conclude O never ran solely from missing spans
And support can still look up O's business state under proper authorization
```

## 21. Practice Exercise: Supporting Payment Failure Followed by Certificate Issuance

**Scenario:** A training platform receives a course purchase request, uses an external payment service, and issues a certificate upon learner completion. Several calls return `502` or `504` at the gateway; the user was charged yet the UI shows a failure. In another case, the API returns `422` due to invalid input data.

### Tasks

1. Design **one ID per HTTP attempt**, **one ID for the payment–enrollment workflow**, **one payment transaction ID**, **one payment idempotency key**, **one trace ID**, and **one certificate issuance operation ID**. Explain who generates each and when it changes.
2. Write a `422` Problem Details response containing HTTP status, application error code, and support request ID.
3. Write a gateway-emitted `504` response, listing safe public info and metadata kept in gateway logs.
4. Draw the flow client → gateway → payment service → provider → DB/queue and mark where IDs are recorded so errors trace back to the exact transaction.
5. When a charge response drops and the client retries, which ID stays constant to prevent double charging?
6. When the user calls GET to check certificate issuance, why does the GET's request ID differ from the issuance task ID?
7. Draft a support ticket template omitting tokens, card details, passwords, or excessive learner data.
8. Propose tests for 422, gateway 502, 504 with late commit, response-less transport errors, CORS, and cross-tenant log access.
9. Set size limits for correlation headers and design handling for strings containing control characters.
10. Explain how to answer honestly if traces/logs passed retention while business transaction status can still be queried.

### 21.1. Suggested ID Table

| ID | Example | Meaning |
| --- | --- | --- |
| `requestId` | `req_pay_001`, `req_pay_002` | One ID per HTTP attempt. |
| `clientCorrelationId` | `checkout-learner-271` | Groups workflow calls after input validation. |
| `traceId` | `4bf92f3577b34da6a3ce929d0e0e4736` | Links spans of a trace when context propagates. |
| `paymentId` | `pay_8172` | Payment transaction recorded at the authoritative source. |
| `paymentIdempotencyKey` | `pay-enroll-271-v1` | Same payment intent within the committed window. |
| `certificateOperationId` | `cerq_123` | Tracks certificate issuance task to terminal state. |
| `eventId` | `evt_payment_confirmed_09` | Distinguishes `PaymentConfirmed` messages across delivery retries. |

Distinguish **IDs carrying personal data** from opaque IDs: `checkout-learner-271` is merely a readable example; in production, use random/opaque IDs or identity-free formats while bounding scope and lifetime.

### 21.2. A Responsible Support Reply

> We located the HTTP call matching `req_pay_001`. The gateway recorded an upstream wait timeout, though that code does not prove the transaction was not processed. Checking the authoritative payment status source, transaction `pay_8172` succeeded. Do not submit a new payment intent; use the status lookup endpoint or published synchronization flow. If enrollment still has not appeared, share the support case ID to continue reconciliation.

Use such wording only once those facts **have actually been verified**. If verification data is missing, clearly state the investigation is ongoing—**never guess "charged" or "definitely not charged" from a 5xx code**.

## 22. Checklist Before Publishing Correlation IDs in Error Contracts

- [ ] Clearly distinguishes **request ID, correlation ID, trace ID, span ID, operation/business ID, event ID, and idempotency key**.
- [ ] Every ID defines generator, uniqueness scope, lifecycle, and when it changes.
- [ ] Server request IDs are minted early enough at the proper boundary to trace failures occurring before business services.
- [ ] Validation/trust rules exist for client-supplied correlation/trace headers.
- [ ] Error headers/bodies expose IDs under consistent, non-contradictory rules.
- [ ] Gateway-generated errors also carry lookup IDs whenever an HTTP response can be formed.
- [ ] Never promises server request IDs when **no HTTP response exists**; falls back to client attempt IDs/timestamps.
- [ ] Retry request IDs are kept distinct; idempotency keys/operation IDs preserve intent per contract.
- [ ] Trace context propagates across hops when appropriate and is validated at trust boundaries.
- [ ] Queues/workers/webhooks carry metadata linking back to operation IDs and event IDs.
- [ ] Consumers can share safe lookup IDs with support without sending tokens or raw PII.
- [ ] Support teams authenticate and authorize access before looking up tenant logs/transactions.
- [ ] Logs include UTC timestamps, route templates, statuses, error codes, and linking IDs.
- [ ] Metrics never use request IDs or trace IDs as high-cardinality labels.
- [ ] Policies cover sampling, retention, log protection, and missing-trace handling.
- [ ] APIs provide ways to verify business outcomes independently of request IDs, especially after 500/502/504 or timeouts.
- [ ] Correlation headers on actual CORS responses are exposed when browsers need to read them.
- [ ] Error schemas, OpenAPI specs, SDKs, and support workflows stay synced across header, format, or meaning changes.
- [ ] Tests cover validation, gateway errors, retries, missing responses, async flows, security, and traceability.
- [ ] Support runbooks distinguish **verified evidence** from **hypotheses** and non-conclusive boundaries.

**Takeaway:** **Correlation IDs neither explain errors in place of logs nor confirm business outcomes in place of authoritative state.** They are **keys linking evidence** across request–response exchanges, gateways, services, traces, and support workflows. Good API design states clearly which ID identifies **a single call**, which links **multiple activities**, and which identifies **tasks or resources**, while protecting data and lookup permissions. Only then can all sides handle errors accurately, retry safely, reconcile reliably, and maintain compatibility in integrated systems.
