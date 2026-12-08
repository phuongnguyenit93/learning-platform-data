# Structured logs and correlation IDs

In the `SECURITY_API_SECURITY` module, API logs are part of security controls: they help detect anomalous access, investigate authorization errors, monitor resource abuse, and determine incident scope. Logs must be structured enough for machines to search and aggregate, while limiting recorded data so the observability system does not become a repository of tokens, PII, or sensitive payloads.

**Structured logging** records each event as fields with stable names and types, rather than concatenating a free-form text string. A **correlation ID** is an opaque identifier that links logs belonging to the same request or workflow across gateways, services, and workers. These two techniques complement each other: structured logs enable field-based filtering; correlation IDs connect related events. Both serve observability only—not proof of authentication or access permission.

## 1. Why do APIs need structured logging?

A free-form log line such as:

```text
User 42 failed to update order 912 for tenant acme from 10.0.0.8
```

may look easy to read, but it is hard to parse reliably. Search systems must guess the positions of user, order, tenant, and outcome within the sentence. Whenever the format changes, dashboards or alerts can break. The log line may also expose unnecessary identifiers and internal network details.

A structured log represents the same event with explicit fields:

```json
{
  "timestamp": "2026-11-18T10:15:30.123Z",
  "severity": "WARN",
  "service_name": "order-api",
  "event_name": "order_update_denied",
  "request_id": "7b2a3d4e-5f60-4a71-8b92-1c3d4e5f6071",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "http_method": "PATCH",
  "http_route": "/v1/orders/{orderId}",
  "http_status": 403,
  "error_code": "ORDER_WRITE_FORBIDDEN",
  "duration_ms": 18
}
```

The sample log uses a route template instead of a full URL, and omits tokens, emails, and raw payloads. Fields can be filtered, aggregated, and correlated without parsing prose sentences.

### 1.1. Benefits for API security

- **Detecting anomalous behavior:** repeated `401/403` responses, sequential ID probing, calls to sensitive endpoints, or sudden spikes in expensive requests.
- **Investigating authorization:** knowing which operation was denied, which policy code applied, and which trace the request belonged to.
- **Monitoring resource abuse:** measuring request size, item count, latency, quota decisions, and downstream failures per operation.
- **Investigating SSRF:** recording policy decisions, destination categories, and block reasons without logging signed URLs or query secrets.
- **Operational reconciliation:** linking API logs with message consumers, retries, DLQs, and provider requests via dedicated controlled IDs.
- **Automating alerts:** building dashboards and alerts from event names, status classes, error codes, and services.

Logs do not replace audit trails, metrics, distributed traces, or security controls. Each data type has distinct purposes, retention, and access permissions.

### 1.2. How logs differ from audits, metrics, and traces

| Data type | Primary question | Example |
|---|---|---|
| Application log | What happened in the code? | Validation failed, provider timeout |
| Security/audit event | Who performed which action and what was the decision? | Operator granted role to user |
| Metric | How often does an event occur and what is the trend? | 403 rate, p95 latency, queue depth |
| Distributed trace | Which services/spans did a request traverse and how long did each take? | Gateway → Order → Payment |
| Correlation ID | Which records belong to the same request/workflow? | Opaque propagated `request_id` |

An important event may appear in multiple systems, but full payloads must not be duplicated everywhere. Audits need integrity, dedicated access controls, and separate retention; metrics need low label cardinality; traces need sampling and context propagation; logs need stable schemas and redaction.

## 2. Designing a schema for structured logs

The log schema should be defined as an internal contract. Each service may add domain-specific fields, but shared fields must keep consistent names, types, and semantics so dashboards work across systems.

### 2.1. Core fields

A log event may include:

| Field | Meaning | Example |
|---|---|---|
| `timestamp` | Occurrence time in UTC with consistent precision | `2026-11-18T10:15:30.123Z` |
| `severity` | Log severity level | `INFO`, `WARN`, `ERROR` |
| `service_name` | Stable service name | `order-api` |
| `service_version` | Build/release version | `2.8.1` |
| `deployment_environment` | Environment | `production` |
| `event_name` | Stable event name | `order_update_denied` |
| `message` | Short human-readable description | `Order update denied by policy` |
| `request_id` | Opaque request ID | Random UUID |
| `trace_id` | Trace ID per tracing standard | 32 hex chars per W3C Trace Context |
| `span_id` | Current span ID if available | 16 hex chars |
| `http_method` | HTTP method | `PATCH` |
| `http_route` | Route template | `/v1/orders/{orderId}` |
| `http_status` | HTTP status | `403` |
| `duration_ms` | Processing time | `18` |
| `error_code` | Stable error code | `ORDER_WRITE_FORBIDDEN` |
| `outcome` | Standardized outcome | `success`, `denied`, `failure` |

Examples in this lesson use an internal `snake_case` schema for consistency between JSON and code. You may adopt OpenTelemetry semantic conventions with their standard field names, provided mappings are clearly defined at the collector/index and naming styles are not mixed within the same event family. Avoid having different services use `requestId`, `req_id`, `correlation`, and `xid` with divergent semantics.

### 2.2. Event names must be stable

Prefer `event_name` describing events in a standardized form such as `authentication_failed`, `authorization_denied`, `input_validation_failed`, `rate_limit_exceeded`, `ssrf_destination_rejected`, or `payment_provider_timeout`.

Do not construct event names from dynamic data, such as `user_12345_failed` or `order_9876_denied`. Dynamic values belong in bounded, access-controlled fields; event names must form a small, finite set for querying and aggregation.

### 2.3. Keep data types consistent

- Timestamps use a standard date-time format in UTC.
- Duration, body size, item count, and retry count use numeric types.
- Status codes use integers.
- Outcome/severity/error codes use enums or managed strings.
- Missing fields should be omitted or represented as `null` per schema; never mix `"null"`, `"unknown"`, and `0` interchangeably.

Do not log entire Java objects via a `toString()` field. Serializers can inadvertently dump passwords, tokens, lazy-loaded entities, or unexpected data into logs.

### 2.4. Route templates instead of raw URLs

Log `http_route: "/v1/orders/{orderId}"` instead of real URLs like `/v1/orders/12345?access_token=...`. Route templates keep metric cardinality low and avoid leaking resource IDs or query parameters. If specific resource lookup is needed for auditing, use a dedicated classified field that is masked/pseudonymized and access-controlled.

Do not log query strings by default. Queries may contain search terms, emails, reset tokens, signed URLs, or sensitive filters. If a specific query parameter is genuinely required for investigation, allowlist the key individually and normalize its value before logging.

## 3. Choosing log levels and event semantics

Log levels must reflect operational meaning, not merely how annoying an exception is. If every rejected request logs `ERROR`, the system creates noise and masks genuine faults.

| Level | When to use | Example |
|---|---|---|
| `TRACE` | Fine-grained detail, enabled strictly under control | Internal parser steps in debug environments |
| `DEBUG` | Development diagnostics, disabled broadly in production | DTO mapping or cache branches stripped of sensitive data |
| `INFO` | Normal operational events or notable state transitions | Request completed, job started/finished |
| `WARN` | Abnormal condition handled safely | Authorization denied, quota near threshold, retry scheduled |
| `ERROR` | Operation failed due to a system error requiring investigation | Database unavailable, unhandled exception |

A `403` caused by a user lacking permission may be `WARN` or a security event per policy; it is not necessarily `ERROR`. Normal validation errors can be logged at `INFO` or `WARN` depending on abuse risk and frequency. Prevent attackers from generating millions of `ERROR` logs by sending invalid requests.

### 3.1. Separate request summaries from detailed events

There is no need to log a separate line for every processing step. One request summary at the end of a request can carry method, route, status, duration, request ID, and outcome. Detailed events are emitted only at points requiring investigation, such as authentication failures, policy denials, quota rejections, or provider timeouts.

Avoid logging the same exception repeatedly across controllers, services, filters, and global exception handlers. Assign one log owner per failure path; other layers can enrich the exception or trace context without re-logging the entire stack trace.

### 3.2. Do not use log level as a substitute for security event severity

Some events must be routed to an audit/security pipeline with dedicated categories and priorities. For example, granting roles, rotating keys, changing MFA, or exporting multi-tenant data require auditing even when the operation succeeds and application logs only emit `INFO`.

Do not assume every `WARN` is a security event or every `ERROR` is an incident. Event types, policy decisions, and alert rules must be designed explicitly.

## 4. Correlation IDs and request IDs

A correlation ID links logs belonging to the same request or workflow. A request ID typically represents one request arriving at an edge or service. An architecture may use the same ID for both in simple synchronous flows, provided semantics are documented; in asynchronous or fan-out systems, they may differ.

### 4.1. IDs must be opaque and contain no sensitive data

Never derive IDs from emails, phone numbers, user IDs, tenant IDs, order IDs, business timestamps, tokens, or sessions. Never use hashes of PII as a way to hide data; deterministic hashes can still be guessed and linked.

Prefer UUIDv4 or random identifiers with sufficient entropy. Correlation IDs are not credentials and must never serve as authorization keys, idempotency keys, or capability URLs.

### 4.2. Generate IDs at trust boundaries

Public gateways should strip or overwrite client-sent request ID headers and issue canonical IDs. If keeping a client-provided reference is required, store it separately as `client_request_reference`, enforce length/character limits, and mark it untrusted. Never reflect raw strings directly into responses or logs.

If a service can be called directly, it must generate its own ID or accept an upstream ID only when the connection is verified and the proxy overwrites the header. Never trust `X-Request-ID` merely because it looks like an internal header name.

### 4.3. Distinguish correlation IDs from trace context

W3C Trace Context uses `traceparent` and `tracestate`; tracing SDKs manage trace IDs and span IDs. Correlation IDs can link workflows across multiple traces or messages. Never manually parse/modify `traceparent` with regex, and never use trace IDs as user identities.

`baggage` can propagate across many services. Allow only non-sensitive key/value pairs, bound sizes, and strip disallowed fields at trust boundaries. Never place JWTs, emails, tenant secrets, or full principals into baggage.

### 4.4. Propagate correlation metadata safely

Propagate IDs via HTTP headers or message metadata using an allowlist. Never copy all inbound headers downstream, as doing so can leak `Authorization`, `Cookie`, forwarded headers, or client-supplied metadata. Never send internal correlation headers to external user-supplied hosts.

With message queues, keep correlation references in dedicated metadata; consumers authenticate producers and enforce tenant policies independently. Never treat a correlation ID as proof of which tenant a message belongs to.

## 5. Data that must never be logged

Logs are often accessed by more teams than business databases and may be forwarded to telemetry vendors. Apply the **log allowlist** principle: log only fields required for operations and security instead of logging entire requests/responses and attempting to redact afterward.

### 5.1. Secrets and credentials

Never log:

- `Authorization`, bearer tokens, refresh tokens, API keys, or client secrets.
- Cookies, session IDs, CSRF tokens, or password reset tokens.
- Passwords, OTPs, private keys, signatures, or database credentials.
- Signed URLs with tokens in query strings.
- Provider secrets, webhook signing secrets, or key rotation material.

If a credential appears in logs, treat it as a data incident: determine scope, revoke/rotate the credential, restrict log access, and handle copies per incident/retention policy. Deleting log lines does not invalidate exposed credentials.

### 5.2. PII and sensitive business data

Do not log raw emails, phones, addresses, real names, account numbers, card numbers, message contents, uploaded documents, or health/financial data without an approved need. If analysis by user/tenant is needed, use pseudonymous identifiers or masked fields with dedicated access controls and retention; never embed them into correlation IDs.

Hashing a value does not automatically anonymize it. Values matchable against a source list still carry re-identification risk.

### 5.3. Request/response bodies and exception messages

Do not enable full body logging in production by default. Bodies can hold credentials, PII, file contents, or malicious payloads. If debugging a specific schema is necessary, log sanitized allowlisted fields, limit sizes, and enable it only for a controlled duration.

Exception messages from drivers or providers may contain SQL, connection strings, URLs, request fragments, or secrets. Log error codes, exception classes, and stack traces in appropriately restricted locations; never expose raw exception messages in client responses.

### 5.4. URLs, headers, and IP addresses

Avoid logging full URLs with query strings and fragments. For headers, use an allowlist; do not log all inbound headers. IP addresses may be personal data depending on legal and product context; collect them only with clear purpose, retention, and access control. Behind proxies, use forwarded IPs only from verified proxies; never trust client-supplied `X-Forwarded-For` headers.

### 5.5. Log injection and control characters

Client-controlled input may contain CR/LF, tabs, ANSI escapes, or control characters to forge log lines, break parsers, or confuse investigations. Use safe structured loggers/serializers, cap lengths, and never concatenate raw input into log lines. If an external reference must be logged, normalize or encode it according to the log format.

## 6. Redaction and data minimization

Redaction is a secondary layer of defense; the safer approach is keeping sensitive data out of logs from the start. Design log events to pull fields strictly from classified DTOs/metadata rather than serializing full objects.

### 6.1. Allowlist first, redact second

For example, a validation failure event needs only:

```json
{
  "event_name": "input_validation_failed",
  "request_id": "7b2a3d4e-5f60-4a71-8b92-1c3d4e5f6071",
  "route": "/v1/users",
  "error_code": "FIELD_TOO_LONG",
  "field_path": "displayName",
  "limit": 120
}
```

There is no need to log the actual value sent by the user. For SSRF rejections, log the destination category such as `private_ipv4` or `link_local`, the policy decision, and a masked hostname if needed; never log signed URLs or query secrets.

### 6.2. Redaction across multiple layers

Apply the policy at:

- Application loggers and exception handlers.
- API gateway/reverse proxy access logs.
- HTTP client/downstream instrumentation.
- Distributed tracing attributes and baggage.
- Message broker headers, DLQ metadata, and consumer logs.
- Audit exports, support dashboards, and log forwarding pipelines.

If redaction runs only in the application, gateways or tracing agents can still record sensitive headers before requests reach the app. Test the entire data flow end-to-end.

### 6.3. Masking can still leak data

Masking an email as `a***@example.com` or a phone number as `******4567` can still identify individuals within small sets. Use masking only when genuinely needed for support and under access control. For analytics, prefer aggregates or keyed tokenization/pseudonymization with lifecycle retention.

### 6.4. Limit log event size

A single request can trigger thousands of validation errors or repeated exceptions. Cap field counts, message lengths, and total event bytes. Never let client-sent payloads dictate unbounded log sizes. Count total errors and log only a sample of allowlisted field paths.

## 7. API logging across the request lifecycle

A request passes through multiple stages: ingress, authentication, authorization, validation, business logic, downstream calls, and response. Logs should capture key decisions without generating excessive duplicate events.

### 7.1. Request summary

A request summary at the end of the lifecycle can include:

- Request ID and trace/span ID if applicable.
- Service, environment, version.
- HTTP method and route template.
- Status code, outcome, and duration.
- Request size or response size if bounded and needed for monitoring.
- Standardized error code.

Do not log full URLs, bodies, or all headers. If a request is rejected before route resolution, log a route category or `unmatched` instead of a raw path that may carry client-controlled data.

### 7.2. Authentication events

Events such as `authentication_failed` should include a controlled reason code (`TOKEN_EXPIRED`, `INVALID_AUDIENCE`, `MISSING_CREDENTIAL`) and operation context. Never log tokens, signatures, or full claims. Do not return details that help attackers enumerate valid accounts if policy requires hiding existence.

### 7.3. Authorization events

For `authorization_denied`, log the operation, policy code, resource type, and outcome. If a resource reference or actor reference is needed, put it in a dedicated protected field that is pseudonymized/masked and access-controlled. Never embed it in the correlation ID.

Do not log full policy expressions, role graphs, or resource data if they reveal internal configuration. Separate security audit events for sensitive operations and ensure durable storage.

### 7.4. Validation and rate-limit events

Validation logs should include `field_path`, `error_code`, limits, and total sizes; avoid raw values. Rate-limit events can record bucket type, policy ID, limit, and retry-after; never log API keys or tokens. For abuse patterns, aggregate by pseudonymized principal reference or controlled tenant scope.

### 7.5. Downstream and SSRF events

Log timeouts/provider errors with dependency name, operation, status category, and duration. For URL fetchers, log the decision (`allowed`/`rejected`), destination class, and policy version; never log full URLs or credential headers. If hostname investigation is needed, use a masked field with limited retention.

## 8. Correlation IDs in Java/Spring

Correlation metadata must be generated and propagated consistently. The example below uses UUIDv4 for a local request ID, places it in SLF4J MDC, and returns it in a response header.

### 8.1. Filter generating request IDs

```java
@Component
public class RequestIdFilter extends OncePerRequestFilter {
    private static final String HEADER = "X-Request-ID";
    private static final String MDC_KEY = "request_id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String previous = MDC.get(MDC_KEY);
        String requestId = UUID.randomUUID().toString();
        try {
            MDC.put(MDC_KEY, requestId);
            response.setHeader(HEADER, requestId);
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove(MDC_KEY);
            } else {
                MDC.put(MDC_KEY, previous);
            }
        }
    }
}
```

This example proactively generates a new ID and does not trust `X-Request-ID` from the Internet. In a trusted gateway architecture, the application may accept a gateway-issued ID if the proxy overwrites the header, the upstream connection is verified, and the format is valid. Otherwise, generate a local ID.

The filter must be positioned appropriately in the servlet filter chain so the request ID is available even when authentication/authorization fails. For async servlet dispatches or nested filters, verify lifecycle behavior and context restoration semantics. Never let a previous request's MDC leak into a subsequent request in a thread pool.

### 8.2. Structured logging with SLF4J

With SLF4J 2.x, key-value events can be logged directly:

```java
log.atWarn()
    .addKeyValue("event_name", "authorization_denied")
    .addKeyValue("request_id", MDC.get("request_id"))
    .addKeyValue("operation", "order.update")
    .addKeyValue("error_code", "ORDER_WRITE_FORBIDDEN")
    .log("Request denied by authorization policy");
```

To output JSON, configure an appropriate logging backend/encoder and verify fields serialize as true JSON. The key-value API does not guarantee JSON output if the backend uses a text pattern. Never concatenate dynamic data into the message and never attach raw request objects.

### 8.3. Do not log the same exception multiple times

The global exception handler should standardize errors and log a single event containing the request ID and error code. Controllers/services should not log the same exception and rethrow it unless logging a distinct, meaningful event. Avoid logging stack traces for normal validation or authorization errors.

Example:

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    private static final Logger log = LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<ProblemDetail> handleDenied(AccessDeniedException ex) {
        log.atWarn()
            .addKeyValue("event_name", "authorization_denied")
            .addKeyValue("request_id", MDC.get("request_id"))
            .addKeyValue("error_code", "ACCESS_DENIED")
            .log("Request denied by policy");

        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.FORBIDDEN);
        problem.setTitle("Not authorized to perform action");
        problem.setProperty("code", "ACCESS_DENIED");
        problem.setProperty("requestId", MDC.get("request_id"));
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(problem);
    }
}
```

This snippet is illustrative; handle exception types per your actual API contract and ensure the request ID is generated before the exception handler runs. In Spring Security, authorization errors raised in the filter chain are typically handled by `AccessDeniedHandler` via `ExceptionTranslationFilter` and do not necessarily pass through `@RestControllerAdvice`; place structured events in the handler that actually owns that failure path to avoid missing or duplicate logs. Never put `ex.getMessage()` into responses or logs if it may contain inputs or secrets. For system errors requiring stack traces, log them in a location with appropriate access control and retention.

### 8.4. MDC and async context propagation

SLF4J MDC is tied to the current thread and does not propagate safely across every `@Async`, executor, `CompletableFuture`, or reactive pipeline automatically. Use `TaskDecorator`, Micrometer Context Propagation, OpenTelemetry instrumentation, or Reactor Context as suited to your stack.

Propagate only allowlisted fields like request ID and trace context. Never copy full security principals, access tokens, or request headers into MDC. Always restore/clear context in `finally` so reused threads do not retain metadata from previous tasks.

For message consumers running long after an HTTP request completes, preserve workflow/correlation references semantically while creating a fresh consumer span. Never keep the original request's thread-local state across extended periods.

## 9. Distributed tracing and propagation

Correlation IDs can accompany distributed traces, though they do not replace trace context standards.

### 9.1. W3C Trace Context

`traceparent` carries version, trace ID, parent span ID, and trace flags. Use OpenTelemetry or a compatible tracing SDK to inject/extract context. Never build `traceparent` via string concatenation and never trust trace context values to grant permissions.

### 9.2. Baggage requires an allowlist

Baggage propagates across many services and may reach external exporters. Allow only non-sensitive, small attributes with clear purposes. Never place emails, phones, user tokens, tenant secrets, or payloads into baggage.

### 9.3. Start a new trace at trust boundaries when needed

Client or partner trace context may be continued per policy or replaced with a fresh trace at ingress. When starting a new trace, you can link back to the original context using tracing links if needed for investigation; never treat an external trace ID as a canonical system identity.

### 9.4. Async traces and correlation

When publishing messages, inject trace context into message headers per instrumentation/broker conventions. Consumers extract the context and create a consumer span. If a message is retried or redriven, keep the message ID/correlation reference and start a new span per attempt to observe retry behavior.

## 10. Securing the log pipeline and observability platform

Logs can still contain sensitive operational data even after application redaction. The collection, transport, storage, and query infrastructure must be protected like a production data system.

### 10.1. Transport and storage

- Use TLS or protected channels when shipping logs to collectors.
- Encrypt log storage and backups per data policy.
- Authenticate agents/collectors; prevent any workload from writing into another service's index.
- Separate production, staging, and development environments as needed.
- Restrict export/download and broad query permissions.

### 10.2. Access control

Log read permissions should match roles and job requirements. Developers may need application logs for their own services; support may only need masked events; security teams may need audit events and broader investigative queries. Do not grant log administration privileges to everyone simply because they have deployment permissions.

If logs contain tenant references or pseudonymous user fields, ensure users of one tenant cannot query logs of another tenant by guessing correlation IDs. ID-based lookups still require authentication, authorization, and auditing.

### 10.3. Retention and deletion

Set retention based on operational need, sensitivity, and legal obligations. Do not retain debug logs indefinitely. Logs containing sensitive data need shorter retention or dedicated deletion workflows. Backups, exports, ticket attachments, and downloads must also be governed.

### 10.4. Integrity and auditability

For critical security/audit events, limit the ability of monitored actors to delete or modify their own logs. Use separate storage/permissions, append-only stores, or tamper-evident mechanisms where required. Log all changes to logging policies, retention, and access permissions.

### 10.5. Sampling and data loss

Sampling suits high-volume debug/trace data, but must not drop mandatory audit events or high-severity security events. Separate telemetry sampling from audit durability. Monitor collector drops, buffer saturation, and exporter failures; a log is not persisted merely because the application called the logger.

## 11. Logging must not introduce denial of service

Attackers can intentionally trigger massive authentication, validation, or route-miss errors to fill log storage and inflate ingestion costs. Logging must be bounded and resilient.

### 11.1. Limiting event and message sizes

- Cap field lengths and total event sizes.
- Do not log payloads or stack traces for every failing request.
- Rate-limit or sample repetitive low-risk events while keeping aggregate counters.
- Use bounded async appenders/buffers with defined overflow policies.
- Never block requests indefinitely because a log backend is slow.

### 11.2. Never drop critical security events

Request summaries or debug logs may be sampled, but events like privilege grants/revocations, secret access, policy changes, or sensitive data exports may require durable auditing. If the audit store is unavailable, define how sensitive operations behave: reject the operation, buffer via a durable outbox, or transition to an appropriate fail-safe mechanism.

### 11.3. Metric label cardinality

Never use request IDs, trace IDs, user IDs, order IDs, or raw URLs as metric labels. Each unique value creates a new time series. Metrics should use bounded dimensions such as service, route template, status class, event name, and error category.

### 11.4. Isolate logging failures from business exceptions

Do not let a logger failure cause business side effects to retry or mask the original exception. Define whether appenders fail-open or fail-closed per event class. Routine application logs should generally not fail business requests just because a collector slows down; mandatory audits may require a separate outbox/durable write.

## 12. Testing structured logging and correlation

Do not only check that logs "appear." Tests must verify schemas, redaction, propagation, and the absence of sensitive data.

### 12.1. Schema tests

- Output events parse as valid JSON.
- Common fields have stable names and types.
- Timestamps are UTC and severities are accurate.
- Event names/error codes belong to defined sets.
- Route templates are logged instead of raw URLs.
- Event sizes stay within limits.

### 12.2. Redaction tests

Send requests containing synthetic canary values for tokens, passwords, emails, phones, and signed URLs. After processing, search all logs/traces/test appenders and verify canaries never appear in forbidden fields. Never use real credentials as test fixtures.

Check exception messages, headers, queries, bodies, MDC, baggage, gateway access logs, and downstream instrumentation. Redacting in a single logger is insufficient.

### 12.3. Correlation propagation tests

- Requests without an ID generate an opaque ID.
- Client-sent headers are overwritten or isolated per policy.
- Downstream receives the canonical ID across trust boundaries.
- Message consumers preserve correlation references and create new spans.
- Async executors neither lose nor leak MDC.
- Subsequent requests on the same thread do not carry old IDs.

### 12.4. Abuse and failure tests

- Send CR/LF and oversized strings to verify log injection defense and size limits.
- Generate high volumes of `401/403` responses to test rate limits, sampling, and log storage.
- Slow down or disable the collector to verify requests do not block indefinitely.
- Confirm critical audit events are still persisted per durability policy.
- Verify metrics do not generate label cardinality by request/resource ID.

### 12.5. Recommended test matrix

| Test case | Expected result |
|---|---|
| Successful request | Request summary contains ID, route template, status, and duration |
| Authorization denied | Event code, operation, and outcome present; sensitive payload omitted |
| Validation failed | Field path/error code present; raw value omitted |
| Token/cookie canary | Absent from logs, traces, and exports |
| Spoofed client request ID | Canonical server-generated ID used; external reference isolated |
| CR/LF in external ID | Does not forge a new log line |
| Async worker | Context propagates safely and is cleaned up |
| Collector unavailable | Does not block indefinitely; audit path obeys durability policy |
| High volume of error requests | Event volume stays bounded; aggregates remain accurate |
| Metric scrape | No unique IDs used as labels |

## 13. Monitoring and alerting from structured events

Structured events allow more accurate alerting than text search. Examples:

- Rising `authentication_failed` rate by route/client.
- Rising `authorization_denied` events for a tenant or operation family.
- Sudden spikes in `rate_limit_exceeded` per principal bucket.
- Rising `ssrf_destination_rejected` events following URL fetcher changes.
- Rising `input_validation_failed` after a release indicating contract mismatch or probing.
- Concurrent spikes in `downstream_timeout` and retry events signaling dependency outages.
- Increasing log collector drops or audit outbox backlogs.

Alerts should rely on rates, ratios, baselines, and operation sensitivity; do not alert on a single normal `403` request. For sensitive operations, a single unauthorized access attempt or anomalous permission change may warrant immediate alerting.

Never build dashboards displaying raw tokens, PII, or request bodies. Dashboards should use aggregates and classified fields.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging only free-form text | Hard to query, fragile parsing | Structured events with stable fields |
| Logging full requests/responses | Leaks tokens, PII, and payloads | Field allowlists, redaction, and size limits |
| Using raw URLs | Leaks query secrets, high cardinality | Route templates and query allowlists |
| Correlation ID containing user/tenant ID | Cross-system tracking and data leakage | Random opaque IDs |
| Trusting client request IDs | Spoofs logs and misleads investigations | Generate/overwrite at trust boundaries |
| Using trace IDs as identities | Broken security boundaries | Separate principals; traces are telemetry only |
| Logging all errors at ERROR | Alert noise and log flooding | Severity by semantics and aggregation |
| Logging same exception across layers | Duplicate logs, higher cost | Single owner per failure path |
| Failing to clear MDC | Old request context leaks into new requests | Restore/remove in `finally` |
| Propagating all headers/baggage | Leaks credentials and PII | Metadata allowlists |
| Metric labels with unique IDs | High cardinality and cost spikes | Bounded label value sets |
| Redacting only application logs | Gateways/traces still leak data | End-to-end data flow reviews and tests |
| Not monitoring collector drops | Silent loss of investigative trails | Monitor buffers/exporters/audit backlogs |

## 15. Pre-release review checklist

- [ ] Log schema has timestamp, severity, service, version, environment, and stable event names.
- [ ] HTTP logs record method, route template, status, outcome, and duration.
- [ ] Correlation/request IDs are opaque and contain no PII, tenant/resource IDs, or secrets.
- [ ] Gateways generate/overwrite canonical IDs; client references are separated.
- [ ] Trace IDs/span IDs/baggage follow tracing standards and are not used as identities.
- [ ] Event names, error codes, and outcomes use managed value sets.
- [ ] Authorization, Cookies, passwords, OTPs, API keys, private keys, and signed URLs are never logged.
- [ ] Raw bodies/queries/headers are not logged and entities are not arbitrarily serialized.
- [ ] Untrusted log inputs are bounded and protected against CR/LF injection.
- [ ] Redaction is verified across gateway, application, trace, broker, and exporter layers.
- [ ] MDC/context is restored and propagated properly across async/reactive execution.
- [ ] Exceptions are not logged redundantly across layers; responses do not leak stack traces.
- [ ] Log pipelines have TLS, encryption, access control, retention, and auditing.
- [ ] Critical audit events have dedicated durability policies and are not dropped by sampling.
- [ ] Log sizes, event rates, buffers, and collector failures are bounded and monitored.
- [ ] Metrics do not use request/trace/user/resource IDs as labels.
- [ ] Tests cover schemas, redaction, spoofing, async propagation, and log floods.
- [ ] Alerts rely on event/error codes and baselines aligned with operation risk.

## Conclusion

Structured logging turns API logs into queryable, automatable data, while correlation IDs link events across services without embedding identities or business data. Standardize schemas and event names, use route templates, generate opaque IDs at trust boundaries, propagate metadata by allowlist, and enforce redaction throughout the log pipeline. Protect logs with access controls, encryption, retention, and auditing; bound event volumes so logging never becomes a denial-of-service vector. Combining schema tests, canary redaction tests, and monitoring keeps logs useful for investigation while minimizing exposure risk.
