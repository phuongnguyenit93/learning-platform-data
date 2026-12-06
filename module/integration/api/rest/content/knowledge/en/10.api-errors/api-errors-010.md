# Correlation IDs and Linking Errors to Diagnostic Data

## 1. From an Error Response to the Root Cause in a Distributed System

A customer calls **POST /orders** to create an order and receives **500 Internal Server Error**. Behind the REST API sit an API gateway, order service, inventory service, database, and event queue. The user only knows the request failed; operations must pinpoint which request failed, when it happened, which components it traversed, and where it broke.

If every service writes separate logs with no linking key, engineers have to hunt by timestamp, network address, or user data. That is slow, error-prone when thousands of concurrent requests run simultaneously, and encourages over-collecting sensitive user data. **Correlation IDs** solve the problem of finding the exact group of events belonging to a single request or operation.

Example of a structured response:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Correlation-ID: 1cdb7c7a-e1cc-420a-9239-138aa1524cb7
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Unable to complete the request. Please try again per service guidance.",
  "code": "INTERNAL_ERROR",
  "correlationId": "1cdb7c7a-e1cc-420a-9239-138aa1524cb7"
}
~~~

When contacting support, the user provides the **correlationId**. An engineer queries logs and traces using that identifier and sees the call to Inventory Service timed out. Client-facing error codes and diagnostic technical details have **separate roles**: the client gets enough info to recognize the outage and contact support, without receiving stack traces, connection strings, or other users' data.

Within the **INTEGRATION_API_REST** module, this topic connects resource/URI/HTTP method design, status codes, error contracts, OpenAPI, authentication/authorization, idempotency, caching, and API testing in Java/Spring. A correlation ID is an **observability and diagnostic mechanism**, not a new HTTP status code and not a substitute for semantically accurate error handling.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **correlation ID, request ID, trace ID, span ID, error ID**, and **idempotency key**.
2. Define generation points, trust boundaries, propagation mechanisms, and lifetimes across HTTP, services, and asynchronous jobs.
3. Design responses using **RFC 9457 Problem Details** that link cleanly to logs/traces without exposing internal details.
4. Implement correlation IDs in Java/Spring MVC using filters, MDC, and exception handlers.
5. Know when to use **W3C Trace Context**, traces/spans, and OpenTelemetry rather than relying solely on a custom header.
6. Design diagnostic lookups, access control, retention, sampling, and sensitive-data minimization.
7. Test propagation, concurrency, retries, async processing, and error handling across both gateways and applications.

## 2. Distinguishing Identifiers and Their Purposes

The identifiers below can appear together in a single flow, yet they are **not synonymous**:

| Identifier | Typical scope | Where generated? | Question answered |
|---|---|---|---|
| **Correlation ID** | A related chain of processing, usually starting from an inbound request | Gateway or trusted entrypoint | Which logs/events belong to the same logical processing flow? |
| **Request ID** | One specific inbound or handled HTTP request | Gateway or individual service | Which exact HTTP invocation is this, even across retries of the same action? |
| **Trace ID** | A distributed trace composed of multiple spans | Component initiating the trace in the tracing system | Across which spans was the entire causal journey observed? |
| **Span ID** | A single unit of work inside a trace | Service/client instrumentation | Which specific step was slow or failed? |
| **Error/incident occurrence ID** | One specific error occurrence or diagnostic record | Error handling or incident system | Which specific failure needs investigation? |
| **Idempotency key** | One logical business operation that might be retried | Client per API contract | Is this retry a duplicate or a brand-new operation? |
| **Business ID** | A business entity/process | Domain logic | Which order, payment, or resource was affected? |

**Example:** a user taps “Pay” once, the mobile client sends POST, loses the response, and retries. The system may record **two request IDs** for two HTTP attempts, use **one idempotency key** to prevent double charging, and generate one or more traces depending on instrumentation strategy. The correlation ID may stay shared across a retry chain if the contract/workflow allows, or be generated fresh per inbound request while tied together by the idempotency key. **Define scopes consistently** rather than assuming all identifiers mean the same thing.

### 2.1. Is a correlation ID the same as a trace ID?

Not necessarily. In simple systems, an application might use only a correlation ID to search logs. In systems with distributed tracing, the **trace ID** already links spans; correlation ID acts as a search label or bridge to events outside traces (audits, domain events, support tickets). An organization may choose to expose the trace ID as its public correlation ID, provided it evaluates privacy, ID generation, sampling, lifecycles, and multi-trace workflows.

Do not invent trace IDs by renaming an arbitrary string; the W3C standard mandates specific formats for trace IDs and span IDs.

### 2.2. Correlation IDs are not security tokens

A correlation ID **proves no identity**, grants no permission, and must never act as a secret key to access diagnostic records. Knowing a correlation ID **must never automatically permit reading logs, customer records, or another tenant's data**. Any internal support lookup endpoint must enforce authentication, authorization, and auditing.

## 3. Scope of IDs in a REST Architecture

A system should establish minimum unified rules:

1. Every external inbound request receives **one public support identifier**, issued or normalized by a trusted entrypoint.
2. Downstream services receive and record the correlation ID in their processing context and forward it to internal calls that need linking.
3. Every system-controlled error response carries a **consistent correlation ID** in headers and inside Problem Details when promised by contract.
4. Standard trace context is managed by instrumentation; never use a correlation header to replace distributed trace parent/child context.
5. When emitting jobs/events, store the correlation ID in **trusted metadata**, while consumers create linked spans or traces via proper tracing mechanisms.
6. When an error occurs at a gateway/proxy before reaching the application, the gateway must still emit error codes and identifiers so operations finds the **right failing layer**.

~~~mermaid
flowchart LR
    USER[Web / Mobile Client] --> GW[API Gateway]
    GW --> API[Order API]
    API --> INV[Inventory Service]
    API --> DB[(Orders DB)]
    API --> BUS[[Event Bus]]
    BUS --> WK[Notification Worker]
    GW -. "Correlation ID / trace context" .-> API
    API -. "Context propagation" .-> INV
    API -. "Event metadata" .-> BUS
    GW --> OBS[(Logs / Traces / Metrics)]
    API --> OBS
    INV --> OBS
    WK --> OBS
    OBS --> SUP[Authorized diagnostic system]
~~~

A multi-service flow does not necessarily produce only one error. There can be a root error (Inventory Service timeout), cascading errors (Order API returns 503, worker receives no event), and multiple operational events sharing the same correlation ID. **Correlation IDs merely group them**; traces/spans, error codes, timestamps, and operation types reconstruct causality.

### 3.1. Choosing stable conventions and scope

| Policy | Practical recommendation |
|---|---|
| Public header | Can use **X-Correlation-ID** per product contract; it is **not a mandatory standard HTTP header** |
| ID format | UUID v4 or opaque, random, length-bounded format; never embed emails, usernames, or private data |
| Generation point | API gateway or authenticated entrypoint designated as issuer |
| Client-supplied ID | Accept only from trusted callers or validate/normalize; for public clients, always replace with a server ID |
| Response header | Return the established ID; sufficient for support lookups |
| Logs | Attach ID under a structured key on diagnostic events |
| Async | Propagate via message metadata; never rely on thread-locals after the request ends |
| Retries | Decide whether retries get new IDs or keep an activity ID; also log request ID and idempotency key when needed |
| Retention | Retention duration and query access follow operational/compliance needs |

If a system uses another header such as **X-Request-ID**, that is equally valid under its own contract. What matters is **documenting and implementing it consistently** across gateways, services, clients, and support docs.

## 4. W3C Trace Context: Propagating Traces Across Services

Distributed tracing systems typically rely on **W3C Trace Context**, specifically these headers:

- **traceparent**: carries version, trace ID, parent span ID, and trace flags.
- **tracestate**: vendor-specific tracing state adhering to format/length rules; never use it to stuff arbitrary sensitive business data.

Example:

~~~http
GET /inventory/items/SKU-9 HTTP/1.1
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Correlation-ID: 1cdb7c7a-e1cc-420a-9239-138aa1524cb7
~~~

Common **traceparent** format:

~~~text
version-trace-id-parent-id-trace-flags
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
   |--------------------------------|----------------|--|
      16 bytes / 32 hex chars         8 bytes / 16 hex  1 byte flags
~~~

In the example, the trace ID locates the full trace; **parent-id** represents the calling span. The receiving service creates its own child span managed by the tracing library. One trace holds many span IDs sharing one trace ID.

### 4.1. Never implement traceparent via string concatenation

SDKs and tracing instrumentations like **OpenTelemetry**, Micrometer Tracing, or equivalents are responsible for parsing, validating, propagating, and creating spans. Hand-assembling traceparent risks invalid formatting, mixing up parent-id and current span-id, unintentionally mutating trace IDs, or breaking span links.

Inbound trace headers from external networks are **strictly untrusted data**. The entry gateway needs policies to accept or regenerate context at the trust boundary, bounding length and format. Never allow clients to alter authentication state or business permissions via traceparent/tracestate.

### 4.2. Is Baggage the place to carry every attribute?

**W3C Baggage** propagates key/value pairs across services, yet may cross network boundaries, logs, and third-party vendors. Never place access tokens, passwords, emails, phone numbers, payment details, or sensitive data into baggage. Propagate only strictly necessary attributes under an allowlist and privacy policy.

If **tenant ID** is needed, derive it from authenticated context with authorization and isolation enforced in each service; never treat baggage or client headers as proof of authorized tenant access.

## 5. Designing Error Responses Linked to Diagnostics

### 5.1. Problem Details per RFC 9457

RFC 9457 defines the **application/problem+json** format for HTTP API errors. Core fields include:

| Field | Role | Notes |
|---|---|---|
| **type** | URI identifying the **problem type** | Should be stable, documented when dereferenced |
| **title** | Short, clear name of the error type | Need not embed per-request data |
| **status** | HTTP status at generation time | Must match actual response status |
| **detail** | Specific explanation of this failure | Never leak exceptions, SQL, secrets, or sensitive data |
| **instance** | URI reference identifying the **occurrence** of the problem | Optional; do not treat as a public URL to query logs |
| **code** (extension) | Contract-stable business error code | E.g. **ORDER_CONFLICT** |
| **correlationId** (extension) | Key aiding lookup of diagnostic records | Grants zero log access permissions |

RFC 9457 **does not require** correlationId and code; they are **extension members** the API must publish. If using **instance** as a unique URI for the error occurrence, still keep it separate from internal diagnostic dashboard URLs. A URN like **urn:uuid:...** can be used if the contract defines it appropriately, though it is not required.

### 5.2. Example of an actionable business error

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Correlation-ID: a45b0426-08be-4526-a762-e64e545269db
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "detail": "The order has changed. Reload the status before updating.",
  "code": "ORDER_CONFLICT",
  "correlationId": "a45b0426-08be-4526-a762-e64e545269db"
}
~~~

**409** explains the resource/business conflict, while **correlationId** lets developers locate related events. The code field is the application contract; it never replaces the HTTP status.

Other status codes must still accurately match the failure: **400** for invalid requests, **401/403** for auth/permissions, **404** when resource is missing, **412** when If-Match fails, **422** for processable syntax violating rules, **429** when rate limited, **503** when temporarily unavailable. Never turn every exception into 500 just to attach a correlation ID easily.

### 5.3. Dividing public info from internal info

| Data | Public HTTP response | Authorized internal logs/traces |
|---|---|---|
| HTTP status, stable error code | Yes | Yes |
| Correlation ID | Yes per contract | Yes, for lookup |
| Helpful, non-sensitive message | Yes | May be recorded in coded form |
| Stack traces, raw SQL queries, connection strings | No | Only when needed, secret-scrubbed and access-restricted |
| Access tokens, sessions, passwords, private keys | No | **Do not log** |
| Customer email/phone/document contents | Avoid; only when business strictly allows | Minimize, sanitize, or mask per policy |
| Links to internal log/trace systems | No | Allowed inside internal support tools |
| Trace ID / span ID | Per contract; unnecessary to expose | Yes when tracing is active |

Public error messages should be actionable. For example, **429** can add **Retry-After** when suitable; **409/412** can prompt re-reading the resource; **500** should avoid promising retries are guaranteed safe, especially on non-idempotent POST/PATCH operations.

## 6. Diagnostic Data to Record for Troubleshooting

Correlation IDs are only useful when **accompanying logs and telemetry carry enough context** to pinpoint causes. Illustrative structured log event:

~~~json
{
  "timestamp": "2026-11-18T09:12:44.125Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "prod",
  "event": "order.create.failed",
  "correlationId": "1cdb7c7a-e1cc-420a-9239-138aa1524cb7",
  "requestId": "req-845821",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "http.method": "POST",
  "http.route": "/orders",
  "http.status_code": 500,
  "error.code": "INVENTORY_TIMEOUT",
  "downstream.service": "inventory-service",
  "duration_ms": 2050
}
~~~

Values are hypothetical examples. In production, log **route templates** (like /orders/{id}) rather than raw URIs carrying IDs, tokens, or sensitive queries. Logs should carry timezone-aware timestamps, service, environment, event type, status, duration, error code, and correlation/trace IDs. Fields like tenant ID, user ID, or resource ID are logged only under minimization, access control, and investigative necessity.

### 6.1. Logs, traces, metrics, and audits answer different questions

| Data | Used to find what? | Limitations |
|---|---|---|
| **Structured logs** | Events, errors, business check outcomes, operation details | May drop events, duplicate logs, or have limited retention |
| **Distributed traces** | Service path, slow/failing spans, parent/child relations | Subject to **sampling**; not every request's trace is stored |
| **Metrics** | Error rates, latency, throughput, saturation, trends | Putting correlation IDs on every data point causes extreme cardinality |
| **Audit events** | Who did what, when, on which resource, allowed changes | Requires strict integrity protection, retention, and access control |
| **Incidents/tickets** | Incident timeline, owners, and conclusions | Does not replace original telemetry evidence |

Never put **correlationId as a label on every time-series metric**: each unique ID spawns a new time series, exploding cardinality and monitoring costs. Aggregate metrics by status, route template, service, and error category; use logs/traces to query by specific ID.

### 6.2. Connecting layers during investigation

A diagnostic tool might let engineers:

1. Enter the customer-reported correlation ID and approximate time window.
2. Search **gateway access logs** to identify route, status, request ID, deployment region, and trace ID.
3. Open the trace by trace ID if present, locating failing or slow spans.
4. Query downstream service logs by correlation ID/trace ID and timestamp.
5. Cross-reference deployment versions, dependency health, audit events, and DB/queue health.
6. Record findings under an internal incident ID/ticket; share only appropriate info with the customer.

**Timestamps and service names** still matter greatly. One correlation ID can span retries, messages, or partially trusted systems. Never rely on a single ID alone to assign blame or assume causality.

## 7. Java/Spring MVC: Generating Correlation IDs and Populating MDC

In Spring MVC on the Servlet stack, a straightforward approach is **OncePerRequestFilter**. The filter runs near the entrypoint, establishes a server-controlled identifier, attaches it to the request, response, and **SLF4J MDC** so loggers emit it automatically across same-thread processing.

### 7.1. Filter example

~~~java
import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class CorrelationIdFilter extends OncePerRequestFilter {
    public static final String HEADER = "X-Correlation-ID";
    public static final String ATTRIBUTE =
        CorrelationIdFilter.class.getName() + ".correlationId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        // Public boundary: issue a fresh ID instead of trusting arbitrary client headers.
        String correlationId = UUID.randomUUID().toString();
        request.setAttribute(ATTRIBUTE, correlationId);
        response.setHeader(HEADER, correlationId);

        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("correlationId", correlationId)) {
            filterChain.doFilter(request, response);
        }
    }
}
~~~

This example **deliberately generates a new ID for every public request**. If an API gateway is the controlled issuer, the service may accept the header ID **only after verifying trust boundaries, format, and length**. Never log raw client-supplied values verbatim: oversized strings, control characters, or forged content can trigger **log injection, query noise, or storage exhaustion**.

**try-with-resources** guarantees removing the key from MDC when the filter finishes, preventing request A's context from bleeding into request B when thread pools reuse threads. Thread-bound MDC **does not propagate safely** across CompletableFuture, @Async, schedulers, or reactive flows; use platform-appropriate context propagation tools.

### 7.2. Creating Problem Details error responses

An exception handler for business errors:

~~~java
import java.net.URI;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorHandler {

    @ExceptionHandler(OrderConflictException.class)
    ResponseEntity<ProblemDetail> handleConflict(
            OrderConflictException ex,
            HttpServletRequest request) {

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setType(URI.create(
            "https://api.example.test/problems/order-conflict"));
        problem.setTitle("Order conflict");
        problem.setDetail(
            "The order has changed. Reload before updating.");
        problem.setProperty("code", "ORDER_CONFLICT");
        problem.setProperty(
            "correlationId",
            request.getAttribute(CorrelationIdFilter.ATTRIBUTE)
        );

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .contentType(MediaType.valueOf("application/problem+json"))
            .body(problem);
    }
}
~~~

The example assumes **OrderConflictException** exists and the API runs Spring Framework 6+/Spring Boot 3+. Maintain consistent error codes, exception mappings, and response policies across application-managed 4xx/5xx failures. Never blindly add an **Exception.class** handler returning 500 everywhere, as it can swallow 400, 404, 405, 415, or framework-determined validation codes.

The filter already set **X-Correlation-ID** before reaching the controller; the handler reads the same attribute for the body. If an error occurs at a **reverse proxy, gateway, or servlet container before the filter**, the Spring handler will not receive the request. Configure correlation and error responses at whichever layer intercepts the request.

### 7.3. Logging without repeating details or leaking data

In services, use a structured logger. Example:

~~~java
private static final Logger log =
    LoggerFactory.getLogger(OrderService.class);

void createOrder(CreateOrderCommand command) {
    try {
        // Process order.
    } catch (InventoryUnavailableException ex) {
        log.error(
            "order.create.failed errorCode={} dependency={}",
            "INVENTORY_UNAVAILABLE",
            "inventory-service",
            ex
        );
        throw new OrderUnavailableException();
    }
}
~~~

The logging pattern must be configured to output the **correlationId** MDC key on every event; simply calling MDC.put does not guarantee log lines print it. Avoid logging the exact same stack trace repeatedly across **gateway, controller, service, and repository** for one error; designate which layer owns detailed technical logging, while other layers emit concise events or span statuses.

Never return **ex.getMessage()** directly to clients if it could contain SQL, file paths, hostnames, library info, or sensitive data. **Public error codes** should remain stable while technical details vary across implementations.

## 8. Propagation Across HTTP, Events, and Async Tasks

### 8.1. Service-to-service HTTP calls

When Order API calls Inventory Service, two contexts are needed:

- **Trace context**: traceparent/tracestate propagated by OpenTelemetry or tracing instrumentation to build the span tree.
- **Correlation ID**: if contracted, pass the validated ID across internal boundaries and log it downstream.

One clean option is configuring an HTTP client interceptor/filter (RestClient, WebClient, Feign, or equivalent). Avoid manually adding headers in every business method, which is easy to miss. When calling external providers, send only contract-permitted headers—**never auto-forward all internal headers**, tenant info, baggage, or tokens.

### 8.2. Asynchronous jobs and events

When publishing a message:

~~~json
{
  "metadata": {
    "eventId": "evt-7ad2",
    "correlationId": "1cdb7c7a-e1cc-420a-9239-138aa1524cb7",
    "traceContext": "managed-by-instrumentation"
  },
  "data": {
    "orderId": "ord-1001",
    "eventType": "OrderPlaced"
  }
}
~~~

This example depicts a **logical contract**, not a specific message broker schema. On Kafka, RabbitMQ, or similar brokers, tracing metadata usually travels in **headers/properties** managed by instrumentation; avoid stuffing raw traceparent strings into arbitrary payload fields when using context-propagation libraries.

Consumers must authenticate the event source, apply tenant/permission context via trusted mechanisms, and attach correlation ID to logs for that execution. **Never let thread-local MDC from a previous message leak into the next message**. Events may be redelivered, processed independently by multiple consumers, or batched from many source events; in such cases tracing can use **span links** or linked traces rather than forcing everything into a misleading single parent-child tree.

### 8.3. Retries link attempts rather than guaranteeing business correctness

Suppose a client loses connection after the server created an order. The client retries:

- Correlation ID helps locate both attempts and determine which one committed.
- **Idempotency-Key** lets the server distinguish a retry of the same operation from a new order and enforce deduplication per contract.
- **If-Match/ETag** protects resource updates against stale versions, not duplicate action execution.

Never implicitly treat a correlation ID as an idempotency key: observability IDs may be regenerated per inbound request, carry different scopes, and are not necessarily persisted atomically with business state.

## 9. Linking Errors to Diagnostics Without Exposing Internal Systems

The goal is not merely placing a correlation ID in responses. Support must be able to **look up evidence** and have procedures when logs or traces are missing.

### 9.1. Diagnostic flow from an ID

Suppose a customer reports: “At 16:10, POST /orders returned 503, request code c87f...”.

~~~mermaid
sequenceDiagram
    participant U as Customer
    participant S as Support
    participant Q as Internal lookup tool
    participant L as Logs / Traces
    participant E as Engineering
    U->>S: HTTP status + correlationId + timestamp
    S->>Q: Authorized ID lookup
    Q->>L: Search gateway logs / traces / service logs
    L-->>Q: Filtered events and relevant info
    Q-->>S: Safe summary for support
    S->>E: Escalate ticket + ID + internal evidence
    E->>L: Analyze failing spans / dependencies / deployments
    E-->>S: Root cause and remediation
    S-->>U: Helpful notice, no internal data leaked
~~~

A useful lookup view includes:

| Information | Purpose |
|---|---|
| Correlation ID, time range, environment, region | Narrows down the exact request and system |
| API route template, method, status, error code | Identifies the affected HTTP contract |
| Gateway request ID and trace ID | Pivots from access logs to distributed traces |
| Per-service/span timeline, duration, dependencies | Locates where failure or latency occurred |
| Deployment version and feature flags | Correlates recent changes around failure time |
| Queue event IDs and consumer attempts | Identifies async processing and retries |
| Incident/ticket ID and status | Links support handling with evidence |
| Access permissions and lookup audit trail | Ensures only authorized staff can inspect |

**Never include internal log-query URLs** inside Problem Details sent to clients. Diagnostic links can reveal cluster names, user IDs, sensitive filter queries, or infrastructure layouts. Construct those links **inside internal support tools**, after checking permissions, from the received correlation ID.

### 9.2. What when no logs are found?

Zero search results do not prove the request never ran. Possibilities:

- The gateway returned an error **before the service received the request**.
- The log collector experienced an outage or events are delayed in transit.
- The trace was **sampled out and not stored**.
- A service logged without correlationId due to missing logging config or broken context propagation.
- Logs passed their retention window; the ID came from a different environment or system clocks drifted.
- Failure happened in a background job after the request succeeded, requiring lookup by event ID or business ID.

Runbooks must specify **fallback lookup sources**: gateway access logs, application logs by route/time, APM traces, metrics, audit events, job events, and incident logs. Never promise customers that an ID **guarantees** full stack trace recovery under every condition.

### 9.3. Diagnosis does not mean disclosing everything to everyone

Frontline support may only need to see: error recorded, processing state, error category, timestamp, and customer guidance. Higher-privilege engineers see traces/exceptions; data custodians may have to approve deep audit access. Apply **RBAC/ABAC**, tenant scoping, query auditing, and time-bound access grants.

**A correlation ID is a search key, not an authorization key.** Guessing or leaking an ID must never become a shortcut to download logs or customer data.

## 10. Security, Privacy, and Trust Boundaries

### 10.1. Common threats

| Threat | Scenario | Mitigation |
|---|---|---|
| **ID spoofing** | Client sends a correlation ID matching another request | Issue IDs at public edge; accept IDs only from verified trusted sources |
| **Log injection** | Header contains newlines or forged log entries | Validate format/length; structured logging; never log raw headers |
| **Header DoS** | Client sends multi-megabyte ID | Cap header size at gateway and parser; regenerate ID if invalid |
| **Sensitive data leak** | Logging Authorization, tokenized URLs, error bodies, or exception messages | Redact/minimize; log route templates, error codes, and structured fields |
| **Cross-tenant access** | Tenant A's ID used to query tenant B's logs | Enforce tenant permissions on diagnostic scope |
| **Header leakage to third parties** | Service auto-forwards internal baggage and IDs to partners | Allowlist headers per destination; control egress |
| **Excessive retention** | Logs kept indefinitely holding identifying info | Retention policies, access control, deletion, and audits |
| **High cardinality** | Every correlation ID becomes a metric label | Query IDs in logs/traces; aggregate metrics by route/status/service |

UUID v4 provides strong unpredictability when generated properly, yet **unpredictability does not make an ID a secret**. Never use correlation IDs as access tokens, CSRF tokens, webhook signatures, or idempotency keys.

### 10.2. Handling headers from trusted partners

If accepting **X-Correlation-ID** generated upstream, you must:

1. Define the **trust boundary**: gateways, service meshes, proxies, or API partners verified via authentication and access policies.
2. Strip or overwrite the header from public clients at the entrypoint if internal services trust upstream headers.
3. Accept only allowlisted formats, such as valid UUIDs; enforce length and character limits.
4. If replacing an ID, link the **upstream request ID** in internal logs only when truly needed, never logging raw untrusted strings.
5. Keep tracing context (traceparent) distinct from correlation headers and protect privacy in both.

Never maintain an “internal headers” list auto-forwarded to every outbound destination. HTTP clients also call external partners, so propagation policies must be scoped by target endpoint and trust relationship.

### 10.3. Error responses and caching

For error responses containing user-specific data or incident details, use **Cache-Control: no-store** per API policy. Never assume all 4xx/5xx responses are uncacheable in HTTP: cacheability depends on status, headers, and context. Choosing no-store for sensitive Problem Details is an application **data-protection decision**.

If a browser client calls the API **cross-origin**, JavaScript cannot read custom headers unless CORS permits it. Configure **Access-Control-Expose-Headers: X-Correlation-ID** for permitted origins when clients need the ID; align CORS settings with origin, credential, and security policies.

## 11. OpenAPI: Publishing a Supportable Error Contract

OpenAPI should specify **response media types, error codes, correlation IDs in headers/bodies**, and statuses relevant to each endpoint. Condensed OpenAPI 3.x example:

~~~yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    post:
      summary: Create order
      description: >
        On error, clients receive a correlation ID to provide to
        support. Do not use correlation ID as an idempotency key;
        if the API supports safe retries, consult the separate
        Idempotency-Key contract.
      responses:
        "201":
          description: Order created successfully
        "409":
          description: Order state conflict
          headers:
            X-Correlation-ID:
              description: ID for diagnostic lookup
              schema:
                type: string
                format: uuid
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "500":
          description: Unexpected error
          headers:
            X-Correlation-ID:
              description: ID for diagnostic lookup
              schema:
                type: string
                format: uuid
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
components:
  schemas:
    ApiProblem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        correlationId:
          type: string
          format: uuid
      required: [type, title, status, code, correlationId]
~~~

This is an **illustrative contract**; RFC 9457 does not require every Problem Details object to include all fields marked required above. Because this API mandates code and correlationId in its errors, the schema tightens the generic format. If `400`, `401`, `403`, `404`, `412`, `422`, `429`, or `503` responses follow the same convention, document them consistently—optionally reusing response components to avoid repetition.

**Never embed correlationId into business resource paths** as a substitute for order IDs. It belongs to request-processing metadata. Business error codes must keep a contract independent of server-side tracing or logging tools.

### 11.1. What should client SDKs do?

Clients can:

- Read X-Correlation-ID from the response (or Problem Details body).
- Offer a “Copy request code” button on error screens.
- Include the code alongside timestamp, status, and attempted action when filing a support ticket.
- Retry strictly per **HTTP semantics, Retry-After, idempotency keys, and endpoint contracts**, never based on correlation ID.
- Avoid sending error bodies containing sensitive data to client-side analytics tools.

An SDK must handle **missing IDs** because network failures can happen before any response arrives, or a gateway might lack the header configuration. Generating a separate **client diagnostic ID** helps correlate client-side logs without falsely implying the request reached the server.

## 12. Observability, Sampling, Retention, and Cost

### 12.1. Trace sampling must not eliminate basic supportability

In high-traffic systems, storing **100% of distributed traces** can be expensive. Head-based or tail-based sampling can be configured in the tracing system. However:

- A request's trace might be dropped even when an error log exists.
- Sampling across services must align so analyzed spans are not fragmented.
- For major errors, keep sufficient **structured logs** at decision points recording status, error code, and dependency; logging entire payloads is unnecessary.
- Never promise “entering a correlation ID will always pull up a complete trace”, because telemetry can be lost during collector, network, or backend outages.

Correlation ID should be **filterable/queryable** in the logging backend for the required retention window without turning into a label on every metric.

### 12.2. Defining an explicit retention policy

Example policy decisions:

| Data type | Policy decisions to specify |
|---|---|
| Access logs | Retention period, detail level, storage location, read access, deletion support |
| Error logs | Minimum window for ticket investigation and limits on sensitive info |
| Distributed traces | Sampling rate, retention period, internal access paths |
| Audit logs | Integrity rules, mandatory retention period, audit permissions |
| Tickets/incidents | Retention for linked IDs and safely redacted data |

There is **no single fixed retention period** for every app. Base it on contracts, regulations, cost, sensitivity, and diagnostic needs. If logs retain 7 days while tickets arrive after 20 days, support must know that limit and consult other valid sources.

### 12.3. Signals that correlation is working

Monitor meaningful operational indicators:

- Percentage of application/gateway-controlled 4xx/5xx responses carrying a correlation ID per contract.
- Percentage of error logs containing correlation ID, service, environment, and error code.
- Rate at which trace IDs can be located from gateways or logs on traced errors.
- Rate of messages/worker events missing context when linking is needed, distinguishing jobs with no originating request.
- Time from receiving an ID in a ticket to identifying the first failing service.
- Error rate of logging/collector drops losing diagnostic data.

These are **suggested measurements**, not mandatory SLO thresholds. Each team sets acceptable targets based on traffic and support needs. Evaluate by **route/service/status**, never attaching millions of distinct correlation IDs to metrics.

## 13. Java/Spring and Integration Test Matrix

### 13.1. HTTP API tests

| Scenario | Test action | Verification outcome |
|---|---|---|
| Successful request | Valid GET/POST | ID present in response if contracted, queryable in logs |
| Business error | Trigger controlled 409 or 422 | Accurate HTTP status; stable code; header/body share correlation ID |
| Server failure | Simulate dependency timeout | Client receives safe message; logs hold correlation ID and useful cause |
| Two concurrent requests | Send in parallel from two clients | IDs do not mix across requests or logs |
| Thread pool reuse | Send sequential requests over few workers | MDC cleared; old ID never bleeds into next request |
| Client sends forged header | Send arbitrary/long X-Correlation-ID | Public edge issues fresh ID or applies validation; no log injection |
| CORS | Valid cross-origin browser API call | JavaScript can read ID if exposed via CORS headers |
| Early gateway rejection | Oversized body, bad URI, invalid header | ID issued at rejecting layer or known limit & gateway log lookup documented |
| Trace propagation | Order API calls Inventory Service | Spans keep proper trace relationship; downstream logs carry correlation ID |
| Async job | Emit event then worker processes | Event metadata and worker logs link cleanly; no MDC leak across messages |
| HTTP retry | Timeout then retry POST/PATCH | Correlation aids investigation; idempotency prevents duplicate business effects if contracted |
| Dropped trace | Sampling drops trace | Error logs still preserve minimum diagnostic fields |
| Exception holding secret | Throw driver/SDK error with sensitive string | Problem Details leaks zero secrets or stack traces |

### 13.2. MockMvc example verifying correlation IDs

Assuming the filter and handler from section 7 are loaded in the Spring MVC test context:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class CorrelationIdTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void responseUsesServerGeneratedCorrelationId() throws Exception {
        MvcResult result = mockMvc.perform(
                get("/health-check-example")
                    .header("X-Correlation-ID", "spoofed-value"))
            .andExpect(header().exists("X-Correlation-ID"))
            .andReturn();

        String id = result.getResponse()
            .getHeader("X-Correlation-ID");

        UUID.fromString(id);           // Must be a valid UUID.
        org.junit.jupiter.api.Assertions.assertNotEquals(
            "spoofed-value", id
        );
    }
}
~~~

This **hypothetical example** assumes a **/health-check-example** endpoint in test fixtures. Even if it returns 404, the filter header can be checked, though asserting a specific status requires matching fixtures. This test verifies only header creation; add tests for **Problem Details bodies and logs/MDC** to ensure ID consistency everywhere.

For requests triggering business errors:

~~~java
MvcResult result = mockMvc.perform(
        get("/orders/{id}", "conflict-fixture"))
    .andExpect(status().isConflict())
    .andExpect(header().exists("X-Correlation-ID"))
    .andReturn();

String responseId = result.getResponse()
    .getHeader("X-Correlation-ID");

// Verify JSON response in integration test:
// $.correlationId == responseId
// $.code == ORDER_CONFLICT
// No stackTrace, sql, or secret fields present.
~~~

This snippet assumes fixture **/orders/conflict-fixture** intentionally raises OrderConflictException. In real projects, never add production endpoints solely to trigger test errors; use repository/service test doubles or valid test data. Run end-to-end tests through the gateway to verify failures happening **before the filter**.

### 13.3. Testing concurrency and observability

Unit testing the filter is not enough to prove every scenario. Also verify:

1. Fire concurrent requests, capturing logs with request ID and correlation ID; confirm zero mismatched log lines.
2. Hand off execution to **@Async, executors, WebClient/Reactor, or message consumers**; confirm context propagates using that platform's mechanism.
3. Make real or test-server HTTP calls downstream; verify trace ID/span relationships and correlation headers.
4. Shut down or disrupt the collector in a test environment; ensure the app degrades per policy without blocking indefinitely on logging.
5. Verify correlation IDs on gateway/WAF/ingress error responses and confirm lookup in access logs.

When using OpenTelemetry/Micrometer, **avoid building a second custom context propagation mechanism** that drifts from traces; use official instrumentation and attach correlation metadata only where needed.

## 14. Case Study: Finding the Root Cause of an Order Creation Failure

### 14.1. Context

A retail system includes:

- **API Gateway** receiving mobile client requests.
- **Order API** validating orders and persisting to database.
- **Inventory Service** confirming stock reservations.
- **Event Bus** publishing OrderPlaced events.
- **Notification Worker** sending notifications after order creation.

At some moment, a user sees **503 Service Unavailable** when placing an order. The response includes illustrative correlation ID **c-a81f** (production would use UUID).

### 14.2. Logs found via the ID

| UTC Time | Service | Event / Span | Outcome |
|---|---|---|---|
| 09:15:00.000 | gateway | request.received, POST /orders | request ID req-501, trace t-11 |
| 09:15:00.018 | order-api | order.create.started | Order validation succeeded |
| 09:15:00.050 | order-api | inventory.reserve.requested | Calling Inventory Service |
| 09:15:02.051 | order-api | inventory.reserve.timeout | Timed out after 2 seconds |
| 09:15:02.058 | order-api | order.create.failed | Code INVENTORY_TIMEOUT |
| 09:15:02.064 | gateway | request.completed | HTTP 503, correlationId c-a81f |

All rows **share the same correlation ID**. The trace shows Order API's span waiting on Inventory Service; metrics show Inventory timeout rates climbing. Engineers now have evidence the failure was not invalid JSON, token encoding, or gateway routing—while still checking **order/transaction status** before advising the client to retry.

### 14.3. An error can occur after the response was returned

Suppose Order API writes the DB successfully, returns **201 Created**, and enqueues OrderPlaced. Five seconds later, Notification Worker fails to send the email. The worker should still log the **correlation ID or linked event ID** for tracing, yet an email failure **must never retroactively flip** the 201 response into a 500. That is an **asynchronous failure** requiring retries, dead-lettering, or alerting per contract.

Conversely, if Order API timed out after the DB committed while the 201 response got lost, the client might resend the same POST. **Correlation ID helps investigate both attempts**, while **idempotency keys** and proper transactions/outbox prevent creating duplicate orders.

### 14.4. Lessons from the case study

Support only needs to escalate **correlation ID, timestamp, endpoint, status, and operation description** to engineering. Engineering queries authorized logs/traces, locates the timeout, checks DB write status, and decides remediation. There is never any need to ask customers for access tokens or screenshots of sensitive data to investigate.

## 15. Practice Exercise: Designing a Diagnostic Pipeline for a REST API

**Prompt.** A booking platform exposes two endpoints:

- **POST /appointments** creates an appointment, returning **201** on success.
- **PATCH /appointments/{id}** updates status, requiring If-Match.

The backend includes an API Gateway, Booking API, PostgreSQL, and Payment Service; it emits events to an SMS Worker. Mobile clients retry on network drops. In production, some failures happen at the gateway and others occur after messages enter the queue.

Design:

1. Correlation header name, **generation point**, format, trust boundary, and rules for client-provided IDs.
2. **application/problem+json** templates for **412 Precondition Failed**, **503 Service Unavailable**, and unexpected 500 errors, with error codes and correlation IDs.
3. How to propagate correlation IDs and W3C trace context across Booking API → Payment Service → SMS Worker, distinguishing redelivered events.
4. Log field set sufficient for debugging without **recording tokens, sensitive bodies, or SQL with personal data**.
5. Client behavior when receiving only a **network timeout** with no response; how idempotency keys / If-Match prevent duplicate business actions.
6. Three concurrency tests, three propagation tests, and two observability-loss scenarios.
7. Workflow for support staff to create tickets from an ID without permission to view all tenant data.

### Solution hints

A solid design uses gateway-generated **X-Correlation-ID**, always returned when the handling layer permits, while Booking API attaches the ID to structured logs and message metadata. Traceparent is propagated across HTTP calls by tracing SDKs; consumers handle trace context via message instrumentation using span links when needed.

**412** should explain stale ETag, prompt re-GETting, and avoid endless blind retries. **503** can advise bounded retries when semantically safe, pairing with Retry-After where applicable. **500** uses a generic message hiding implementation details. Each error carries a stable application code and lookup ID.

For POST operations capable of charging fees or double-booking, an **idempotency key** identifies the business action; correlation ID only helps find traces. For PATCH with If-Match, status 412 does not prove an earlier retry succeeded; re-read state or use an appropriate query mechanism.

Three concurrency tests: concurrent requests on the same thread pool, parallel POST retries with the same idempotency key, and workers processing duplicate/cross-tenant messages. Propagation tests: downstream HTTP, event queues, and exception handlers. Two observability-loss cases: trace sampling drops and log collector outages. Support workflows must restrict access by role/tenant, audit lookups, and never treat correlation IDs as authorization.

## 16. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Using timestamps or IPs instead of correlation IDs | Collides under concurrent traffic; IPs are shared | Issue dedicated IDs and propagate consistently |
| Trusting any X-Correlation-ID from the Internet | Header injection, log forging, duplicate IDs | Generate IDs at public edge; verify trusted upstreams |
| Using correlation IDs as tokens or idempotency keys | Wrong purpose, broken deduplication, permission flaws | Separate authentication, idempotency, and observability |
| Attaching IDs only in controllers | Gateway, filter, and framework errors lack IDs | Implement at entrypoint and every error-handling layer |
| Failing to clear MDC after requests | Log A shows B's ID, leaking associations | try/finally, test thread reuse and async contexts |
| Blindly copying MDC to all threads | Stale context or leaks after task ends | Use framework propagation, clear context per lifecycle |
| Relying solely on traces without error logs | Trace sampling drops evidence | Maintain minimal structured error events |
| Using correlationId as a metric label | Cardinality explosion and cost spikes | Query IDs in logs/traces; aggregate metrics by route/status |
| Returning stack traces and internal log URLs to clients | Leaks security and infrastructure details | Safe Problem Details, access-controlled lookup tools |
| Logging all request/response bodies | Exposes personal data, raises storage costs | Redaction, field allowlists, retention |
| Converting all exceptions to 500 | Clients misread errors, unsafe retries | Classify 4xx/5xx and error codes accurately |
| Assuming an ID guarantees finding everything | Logs/traces may drop, lag, or expire | Document fallback sources and telemetry-loss alerts |

## 17. Pre-Production Checklist

- [ ] Agreed that correlation ID, request ID, trace ID, span ID, and idempotency key are distinct concepts.
- [ ] Entry gateway or trusted service issues/normalizes IDs; raw untrusted client headers are never accepted blindly.
- [ ] Error HTTP responses carry status, stable error code, and correlation ID per published contract.
- [ ] Problem Details leaks no exception messages, stack traces, tokens, connection strings, or PII.
- [ ] Structured logs at gateway and services include correlation ID, route template, status, service/environment, and timestamp.
- [ ] W3C trace context is propagated via supported instrumentation; never hand-concatenated out of spec.
- [ ] Async jobs, message retries, and event consumers carry trusted linking metadata and clean up contexts per lifecycle.
- [ ] MDC is cleared after request handling and tested across thread pools, @Async, or Reactor if used.
- [ ] Diagnostic queries enforce authentication, role/tenant authorization, and auditing.
- [ ] Policies finalized for log redaction, retention, sampling, cardinality, and CORS headers where needed.
- [ ] Errors intercepted by gateways/WAFs/containers before Spring have been verified.
- [ ] Runbook exists for correlation ID lookups, fallback sources when traces are absent, and engineering escalations.
- [ ] End-to-end tests span client → gateway → service → message consumer and verify IDs across diagnostics.

## 18. Key Takeaways and References

**Correlation IDs connect an error response to its chain of diagnostic records**, while **trace IDs/span IDs** map the work journey, **request IDs** identify single HTTP calls, and **idempotency keys** protect retried business operations. Issue IDs at trusted boundaries, propagate them consistently, log structured events, and return IDs inside **Problem Details** when appropriate. A supportable system can pinpoint root causes while **preserving accurate HTTP codes, protecting data, and governing telemetry access**.

Reference materials:

- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): application/problem+json error format and extension members.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics, status codes, preconditions, and retries.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent/tracestate syntax and propagation.
- [W3C Baggage](https://www.w3.org/TR/baggage/): cross-service metadata propagation and scoping considerations.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): instrumentation, tracing, and context propagation.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): ProblemDetail and error handling in Spring MVC.
