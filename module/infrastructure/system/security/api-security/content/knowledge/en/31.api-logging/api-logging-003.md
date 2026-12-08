# Logging rate limit, validation, and dependency failures

API logging must help operations teams determine which requests were rate-limited, what types of input data frequently fail validation, and which dependencies are failing. These three event groups carry both operational value and security significance: rate limits can reveal abuse, validation failures can indicate fuzzing or endpoint probing, and dependency failures can expose availability issues, retry storms, or dangerous fallback behavior.

Good logging records enough context to investigate without copying tokens, secrets, personal data, or full payloads into the logging system. Distinguish event logs, aggregate metrics, distributed traces, and audit records; each has different purposes, detail levels, access permissions, and retention periods.

## 1. Goals and boundaries of logging

For each request, the system should be able to identify:

- Route template, HTTP method, API version, and processing outcome.
- Which rate limit policy applied, which bucket hit its threshold, and the allow/deny decision.
- Which rule group failed validation, at which step, and whether it was rejected before any side effects.
- Which dependency was called, which operation failed, and whether the error was a timeout, connection failure, HTTP response error, or circuit breaker rejection.
- Which request/trace links logs across gateways, APIs, workers, and dependencies.
- Whether there are signs of abuse, misconfiguration, or availability incidents requiring alerts.

Logging does not replace authorization, rate limiting, input validation, circuit breakers, or auditing. It records the outcomes and context of those controls so humans and monitoring systems understand what happened.

### 1.1. Distinguishing logs, metrics, traces, and audits

| Telemetry type | Primary question | Example |
|---|---|---|
| Structured log | How did a specific event happen? | Request received `429` due to policy `orders-read-per-user` |
| Metric | How often does an event occur and what is the trend? | `429` rate by route and client tier |
| Distributed trace | Which services did a request traverse and where was latency spent? | Span calling payment provider took 2.4 seconds then timed out |
| Audit record | Who performed which security/business action? | Principal was denied `payments:refund` on a resource |

Do not use logs as metrics by counting every log line in dashboards if metrics can be emitted directly. Do not use traces to store sensitive payloads. Audit records require dedicated durability, access control, and retention because they may be used for investigations or compliance.

## 2. Designing consistent structured logs

Prefer structured logs such as JSON over free-form string concatenation. Stable fields make querying, filtering, aggregating, and alerting accurate.

A request log schema might include:

| Field | Meaning | Example |
|---|---|---|
| `timestamp` | UTC event timestamp | `2026-11-18T10:15:30.125Z` |
| `level` | Log severity level | `INFO`, `WARN`, `ERROR` |
| `event` | Controlled event name | `api.rate_limit.denied` |
| `service` | Service name | `orders-api` |
| `environment` | Environment | `production` |
| `route` | Route template, not raw URL | `/api/orders/{orderId}` |
| `method` | HTTP method | `GET` |
| `status_code` | HTTP status | `429` |
| `request_id` | Internal correlation ID | `req_8f2c` |
| `trace_id` | Distributed trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` |
| `principal_ref` | Pseudonymized identifier if needed | `usr_hmac_92ab` |
| `tenant_ref` | Permitted tenant reference | `tnt_hmac_14ef` |
| `duration_ms` | Processing time | `34` |
| `outcome` | General outcome | `denied`, `invalid`, `timeout` |

Example JSON log:

```json
{
  "timestamp": "2026-11-18T10:15:30.125Z",
  "level": "INFO",
  "event": "api.rate_limit.denied",
  "service": "orders-api",
  "environment": "production",
  "route": "/api/orders/{orderId}",
  "method": "GET",
  "status_code": 429,
  "request_id": "req_8f2c",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "principal_ref": "usr_hmac_92ab",
  "policy_id": "orders-read-per-user",
  "limit": 120,
  "window_seconds": 60,
  "retry_after_seconds": 18,
  "outcome": "denied"
}
```

Field names, event names, and data types should be standardized across services. Do not put raw URLs with query strings into `route`; queries may contain emails, tokens, search terms, or personal data. Route templates reduce cardinality and avoid storing private IDs in logs.

## 3. Logging rate limit decisions

When a rate limiter rejects a request, logs should identify the policy and limit scope without exposing credentials or internal bucket values.

### 3.1. What to log

- Event name, e.g., `api.rate_limit.allowed` or `api.rate_limit.denied`.
- Route template and method.
- Applied policy ID/version.
- Limit dimension: principal, API client, tenant, IP, or route class.
- Limit, window, and retry-after if applicable.
- Request count or bucket state in a minimal form where needed.
- Pseudonymized principal/client/tenant reference if subject-level investigation is required.
- HTTP status and correlation/trace ID.

Example:

```json
{
  "event": "api.rate_limit.denied",
  "level": "INFO",
  "route": "/api/reports/export",
  "method": "POST",
  "policy_id": "report-export-per-tenant",
  "limit_dimension": "tenant",
  "tenant_ref": "tnt_hmac_14ef",
  "limit": 10,
  "window_seconds": 3600,
  "retry_after_seconds": 240,
  "status_code": 429,
  "request_id": "req_91b7"
}
```

### 3.2. Do not log raw rate-limit keys or credentials

Rate limiters may derive keys from API keys, user IDs, tenant IDs, or IPs. Do not log raw key values if they contain credentials or personal identifiers. Do not log `Authorization`, cookies, API keys, or session IDs.

If multiple events for the same principal must be correlated, use an HMAC-pseudonymized reference with a dedicated logging key, or an internal ID approved for logging. Unkeyed hashes of emails or predictable IDs can be reversed via dictionary attacks; do not treat plain SHA-256 as sufficient pseudonymization for low-entropy data.

IP addresses may constitute personal data depending on legal context. Store them only with a clear security purpose, restricted access, and defined retention; consider truncating IPv4/IPv6 or using tokenized references. Do not take arbitrary `X-Forwarded-For` values from clients as the real IP; trust forwarding headers only from proxies in a trusted proxy list using proper hop selection rules.

### 3.3. Choosing log levels and avoiding log floods

A `429` request can be normal behavior when a client hits a published quota. You do not necessarily need to log each request at `WARN` or `ERROR`; doing so can cause alert fatigue and turn logging into a DoS surface.

Recommendations:

| Scenario | Recommended logging |
|---|---|
| Client hits normal quota | Metric/counter; sampled or threshold-based `INFO` log |
| One principal repeatedly exceeds limits abnormally | `WARN` or aggregated security event |
| Multiple principals/IPs create attack-like bursts | Security alert/aggregate event |
| Rate limiter store unreachable | `ERROR` for dependency failure, including fallback policy |
| Misconfigured policy or limits unexpectedly bypassed | `ERROR`/audit event and operational alert |

Do not log every allowed request at high detail when traffic is heavy. Use metrics for all traffic, sampled logs for normal requests, and full logs for high-risk anomalous decisions.

### 3.4. Explicitly log fail-open or fail-closed behavior

If Redis or the rate-limit service is unavailable, the system may fail-open or fail-closed depending on the endpoint and threat model. That decision must be logged explicitly:

```json
{
  "event": "api.rate_limit.dependency_failure",
  "level": "ERROR",
  "dependency": "rate-limit-store",
  "route_group": "payments-write",
  "failure_type": "timeout",
  "fallback": "fail_closed",
  "request_outcome": "rejected",
  "request_id": "req_2d11"
}
```

Do not merely log "rate limit error". You need to know whether the system allowed the request through or rejected it when the limiter failed, especially on payment creation, OTP sending, login, or data export endpoints.

## 4. Logging validation failures

Validation failures can stem from misintegrated clients, frontend bugs, schema drift, fuzzing, or attackers attempting to bypass parsers. Logs must help distinguish these root causes without copying input values.

### 4.1. Classifying validation errors

Standardize error code categories:

| Category | Example | Recommended event/code |
|---|---|---|
| Syntax/parse | Malformed JSON, wrong encoding | `request.parse_failed` |
| Missing field | Required field omitted | `request.validation_failed` / `REQUIRED_FIELD_MISSING` |
| Type mismatch | String instead of integer | `TYPE_MISMATCH` |
| Format | Invalid UUID, date, or email format | `INVALID_FORMAT` |
| Range/length | Negative number, oversized string | `VALUE_OUT_OF_RANGE` |
| Enum/allowlist | Unsupported method, sort, or status | `UNSUPPORTED_VALUE` |
| Cross-field rule | `from` after `to` | `CONSTRAINT_VIOLATION` |
| Business validation | State does not allow transition | `BUSINESS_RULE_REJECTED` |
| Resource limit | Body, array, or nesting exceeds threshold | `INPUT_LIMIT_EXCEEDED` |

Do not use raw exception classes or library messages as public event codes. Error codes should be stable, drawn from a controlled list, and free of arbitrary client-supplied content.

### 4.2. What to log

- Event name and validation code.
- Route template, method, API version.
- Normalized field name or JSON Pointer if non-sensitive.
- Error location in a bounded index/path format.
- Schema version or validator version.
- Content type and bucketed body size if helpful.
- Pseudonymized principal/client/tenant reference.
- HTTP status, request ID, and trace ID.
- Whether side effects started; normally validation must occur before any side effects.

Example:

```json
{
  "event": "api.validation.failed",
  "level": "INFO",
  "route": "/api/orders",
  "method": "POST",
  "api_version": "v2",
  "validation_code": "VALUE_OUT_OF_RANGE",
  "field": "items[2].quantity",
  "schema_version": "orders-create-2.1",
  "body_size_bucket": "1-4KB",
  "status_code": 400,
  "principal_ref": "usr_hmac_92ab",
  "side_effect_started": false,
  "request_id": "req_33c1"
}
```

### 4.3. Do not log field values or full payloads by default

Do not log passwords, access tokens, refresh tokens, API keys, card numbers, health data, addresses, or full request contents just to explain a validation failure. Instead, log the field name, error type, length, or value bucket when genuinely needed.

Unsafe example:

```text
Validation failed: password=CorrectHorseBatteryStaple123
```

Better example:

```json
{
  "event": "api.validation.failed",
  "validation_code": "VALUE_TOO_SHORT",
  "field": "password",
  "observed_length_bucket": "8-15"
}
```

Even field names can contain data if an API accepts dynamic map keys. Limit length, strip control characters, and avoid logging raw client-created JSON Pointers if they can hold arbitrary data.

### 4.4. Prevent validation logging from becoming log injection

Clients can send newlines, tabs, ANSI escapes, or spoofed JSON strings inside headers/fields. Structured loggers generally serialize safely, yet caller-controlled fields still require bounds and sanitization.

Never concatenate raw input into a free-form log line. Use structured fields, encode according to format, cap lengths, and strip control characters. Never let an attacker supply a value that overrides system metadata such as `event`, `level`, `service`, or `principal`.

### 4.5. Distinguish client bugs from attack indicators

An isolated validation failure is usually a normal request error. A sequence of anomalous payloads, varied schema violations, path traversal probes, or high-rate repeated invalid requests may warrant a security alert.

Do not escalate every `400` error into a security alert. Combine frequency, principal/client, route, error type, and surrounding behavior to spot patterns. Cap detailed events so attackers cannot exhaust log storage by continuously sending malformed payloads.

## 5. Logging dependency failures

Dependency failures occur when an API calls a database, cache, message broker, identity provider, payment provider, or internal service and does not receive the expected result. Logs must distinguish dependency errors from caller request errors and show how the system retried, fell back, or opened a circuit breaker.

### 5.1. Classifying failures

| Type | Example | Operational meaning |
|---|---|---|
| Connection failure | DNS, TCP connect refused, TLS handshake | Could not establish connection |
| Timeout | Connect/read/request timeout | No result within deadline |
| Upstream HTTP error | `429`, `500`, `502`, `503`, `504` | Dependency returned error response |
| Protocol/parse error | Wrong content type or schema in response | Dependency responded out of contract |
| Authentication failure | Service credential expired, wrong audience | Service identity or token exchange failed |
| Authorization failure | Upstream rejected scope/permission | Permission or policy misconfiguration |
| Circuit open | Circuit breaker blocked the call | Dependency is being protected from new requests |
| Bulkhead rejection | Out of concurrency slots/thread pool | Internal resource limit reached |
| Retry exhausted | Retry limit reached | Request could not complete under retry policy |
| Fallback used | Returned cached/stale/default or degraded result | Result did not come from primary dependency |

Do not lump everything into `UPSTREAM_ERROR`. Clear classification helps determine whether an incident stems from networking, the dependency, credentials, schemas, or internal resource limits.

### 5.2. Fields to include in dependency logs

- Logical dependency name, e.g., `payment-provider` or `customer-profile-service`.
- Operation, e.g., `authorize-payment`, `lookup-customer`.
- Upstream status or failure type.
- Timeout budget and elapsed time.
- Retry attempt, retry limit, and backoff if applicable.
- Circuit breaker state or bulkhead result.
- Applied fallback/degraded mode.
- Request/trace ID to link upstream spans.
- Final outcome returned to the API caller.

Example:

```json
{
  "event": "api.dependency.failed",
  "level": "ERROR",
  "dependency": "payment-provider",
  "operation": "authorize-payment",
  "failure_type": "read_timeout",
  "timeout_ms": 2000,
  "elapsed_ms": 2004,
  "retry_attempt": 2,
  "retry_limit": 2,
  "circuit_state": "OPEN",
  "fallback": "none",
  "request_outcome": "503",
  "request_id": "req_5a01",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

### 5.3. Do not leak connection details and credentials

Do not log full upstream URLs if query strings contain API keys or signed parameters. Do not log `Authorization`, cookies, client secrets, database connection strings, TLS private keys, or response bodies containing sensitive data.

Logging the logical dependency name and operation is usually sufficient for investigation. If host/region is needed to distinguish instances, use approved identifiers like `upstream_cluster` or `region` rather than arbitrary response-controlled URLs.

Never return HTTP client exception messages directly to callers; messages may contain hostnames, internal IPs, paths, queries, or credentials. Public responses should return an error code and correlation ID, keeping technical details in protected logs.

### 5.4. Explicitly log retries and fallbacks

Retries can amplify incidents when many requests retry continuously. Logs should indicate the current attempt, retry limit, backoff, and retry reason. Avoid logging a full stack trace on every attempt; log a concise event per attempt and one detailed exception on the final failure or via sampling.

When a fallback is used, log the exact fallback applied:

- Cache hit / stale data.
- Degraded response with missing fields.
- Queued task for deferred processing.
- Circuit breaker short-circuit rejection.
- Fail-open or fail-closed for security dependencies.

Do not log a generic `success` when the API only returned stale data or skipped a verification step. Degraded outcomes must be clearly represented so dashboards and operators do not mistake them for full success.

## 6. Linking rate limit, validation, and dependency failures via correlation

A single request can generate multiple events: validation pass, rate limit allow, dependency timeout, retry, and finally returning `503`. A stable request-scoped correlation ID is needed to link these logs.

Example event sequence:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant R as Rate Limiter
    participant V as Validator
    participant P as Payment Provider
    C->>A: POST /payments
    A->>R: Check quota
    R-->>A: Allowed
    A->>V: Validate request
    V-->>A: Valid
    A->>P: Authorize payment
    P--xA: Read timeout
    A->>P: Retry attempt 1
    P--xA: Timeout
    A-->>C: 503 + correlation ID
```

Logs can share `request_id`, `trace_id`, route template, and respective outcomes. Never use correlation IDs as credentials or log access keys. If clients are allowed to send a request ID, the server must validate its format/length or generate a new internal ID; do not trust an arbitrary value to link security events.

### 6.1. External trace context

W3C `traceparent` can link distributed traces, but client-sent trace context is observability metadata, not identity. Validate syntax, enforce size limits, and never put sensitive data into `tracestate` or baggage.

Do not place access tokens, emails, tenant secrets, or payloads into span attributes. Span names should use route templates rather than URLs containing IDs or queries. If principal linkage is required, use a pseudonymized reference in security logs rather than putting raw identities into every trace.

## 7. From logs to metrics and alerts

Logs explain events; metrics reveal trends. Emit dedicated metrics for these three groups:

| Metric | Suggested labels | Purpose |
|---|---|---|
| `api_rate_limit_decisions_total` | `route`, `policy`, `decision` | Track allow/deny by policy |
| `api_validation_failures_total` | `route`, `validation_code`, `schema_version` | Detect client bugs or input probing |
| `api_dependency_failures_total` | `dependency`, `operation`, `failure_type` | Track dependency degradation |
| `api_dependency_duration_seconds` | `dependency`, `operation` | Measure upstream latency |
| `api_dependency_retries_total` | `dependency`, `operation` | Detect retry storms |
| `api_circuit_breaker_state` | `dependency`, `state` | Observe protection state |

Never use `user_id`, `request_id`, raw IP, email, or resource ID as metric labels because cardinality can grow unbounded. Those values belong in access-controlled logs.

### 7.1. Alert examples

- Sudden spike in `429` rates on login, OTP, or export endpoints.
- Sharp increase in validation failures from a single client or emergence of unusual error codes.
- Dependency timeouts exceeding thresholds over a time window.
- Rising retry rates accompanied by falling upstream success rates.
- Circuit breaker opening repeatedly or failing to close after expected intervals.
- Rate limiter store failure causing policies to fall back to fail-open.
- A dependency returning invalid schemas or widespread authentication failures.

Alerts should rely on rates, durations, and impact rather than a single `ERROR` log line. Burn rates or SLOs can prevent alerting on transient glitches.

## 8. Protecting logs against data leaks and tampering

Logs are a sensitive data store. They may hold user identifiers, security behaviors, tenant references, dependency errors, and infrastructure details.

### 8.1. Redaction and data minimization

Do not log the following by default:

- Passwords, access tokens, refresh tokens, API keys, session cookies.
- Private keys, HMAC secrets, client secrets, and database credentials.
- Full request/response bodies containing personal or financial data.
- Card numbers, verification codes, OTPs, or full identifying data.
- URLs with signed query parameters or credentials.
- Stack traces/exception messages sent to log channels that unauthorized users can read.

Substitute error codes, field names, bucketed sizes, dependency IDs, route templates, and pseudonymized references. Redaction must run before logs leave for collectors; do not merely mask data on dashboards.

### 8.2. Access control and integrity protection

- Grant log read access strictly by role and investigative need.
- Separate audit/security log access from general operational access where appropriate.
- Encrypt in transit and at rest.
- Limit retention by purpose; establish deletion or archiving procedures.
- Protect logs against unauthorized modification/deletion using immutable storage or appropriate integrity controls.
- Synchronize system clocks so timestamps across services are comparable.
- Log all access, exports, and logging configuration changes.
- Prevent clients from controlling `level`, `event`, `service`, or timestamps arbitrarily.

### 8.3. Controlled sampling

Sampling reduces cost but must never drop critical security events. You may sample normal successful requests while preserving full metrics and logging denials, major failures, or a representative sample per policy.

When logging by threshold, record both aggregate counts and time windows. Do not allow an attacker to generate high event volume that causes random sampling to drop the initial signal or important principals.

## 9. Implementation examples in Java/Spring

The example below illustrates logging validation failures using controlled error codes. Do not serialize the entire request DTO into logs.

```java
@RestControllerAdvice
public class ValidationLogHandler {
    private static final Logger log =
            LoggerFactory.getLogger(ValidationLogHandler.class);

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException ex,
            HttpServletRequest request) {

        List<String> fields = ex.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(error -> safeFieldName(error.getField()))
                .distinct()
                .limit(10)
                .toList();

        log.atInfo()
                .addKeyValue("event", "api.validation.failed")
                .addKeyValue("route", routeTemplate(request))
                .addKeyValue("method", request.getMethod())
                .addKeyValue("validation_code", "CONSTRAINT_VIOLATION")
                .addKeyValue("fields", fields)
                .addKeyValue("request_id", requestId(request))
                .log("Request validation failed");

        ProblemDetail problem = ProblemDetail.forStatus(400);
        problem.setTitle("Invalid request");
        problem.setProperty("code", "VALIDATION_FAILED");
        return ResponseEntity.badRequest().body(problem);
    }

    private String safeFieldName(String field) {
        if (field == null || field.length() > 100) return "unknown";
        return field.replaceAll("[^A-Za-z0-9_.\\[\\]-]", "_");
    }
}
```

The `routeTemplate()` and `requestId()` helpers must retrieve normalized data from the framework or trusted middleware. Never use raw request URIs with query strings. In production, limit the number of reported error fields, avoid logging the same payload excessively, and never log `error.getRejectedValue()`.

### 9.1. Dependency failure logging example

```java
try {
    return paymentClient.authorize(command);
} catch (ReadTimeoutException ex) {
    log.atError()
            .addKeyValue("event", "api.dependency.failed")
            .addKeyValue("dependency", "payment-provider")
            .addKeyValue("operation", "authorize-payment")
            .addKeyValue("failure_type", "read_timeout")
            .addKeyValue("retry_attempt", attempt)
            .addKeyValue("request_id", requestId)
            .log("Payment provider did not respond within timeout");

    throw new PaymentDependencyUnavailableException();
}
```

Do not log `ex.getMessage()` if the library might embed sensitive URLs, headers, or queries in the message. Full stack traces may be kept in restricted internal logs, though repetition across every retry should be avoided.

### 9.2. Rate limit decision logging example

```java
void logRateLimitDenied(
        String route,
        String method,
        String policyId,
        String principalRef,
        long retryAfterSeconds,
        String requestId) {

    log.atInfo()
            .addKeyValue("event", "api.rate_limit.denied")
            .addKeyValue("route", route)
            .addKeyValue("method", method)
            .addKeyValue("policy_id", policyId)
            .addKeyValue("principal_ref", principalRef)
            .addKeyValue("retry_after_seconds", retryAfterSeconds)
            .addKeyValue("request_id", requestId)
            .log("Request rejected by rate limit policy");
}
```

`principalRef` must be derived from a verified identity source and pseudonymized per logging policy. Never pass raw API keys or tokens into logging functions.

## 10. Testing logging

Do not merely test whether the code calls the logger. Verify that logs are emitted with required fields, contain no forbidden data, and correlate with metrics/traces.

| Scenario | Outcome to verify |
|---|---|
| Rate-limited request | Appropriate event/policy/route/status/retry-after present |
| Normal allowed request | Metrics updated; detailed logs follow sampling |
| Rate-limit store timeout | Logs dependency failure and actual fail-open/closed decision |
| Malformed JSON | Parse failure code present; raw body not logged |
| Invalid field validation | Field/code/schema version present; sensitive rejected value not logged |
| Input with newline/control characters | Cannot inject logs or spoof system fields |
| Oversized payload | Logs size/bucket and limit; does not copy payload |
| Dependency connect/read timeout | Dependency, operation, failure type, and elapsed time present |
| Multiple retries | Attempt/retry limit clearly logged; no stack trace flood |
| Circuit breaker open | Logs/metrics reflect state and request outcome |
| Fallback used | Accurate degraded mode logged, not full success |
| Token or API key fixture | Secret does not appear in logs, traces, or error reports |
| Query string with fake email/token | Raw query is omitted from access logs |
| Multiple tenants/principals | Log references do not expose out-of-policy identifiers |
| Anomalous client correlation ID | Validated or replaced with internal ID |
| Log collector unavailable | Buffering/drop/backpressure behavior defined, API does not crash |

Use searchable fake secret fixtures in log tests to confirm redaction. Test across application loggers, gateway/access logs, APM agents, and log collectors, because one layer might log data that another layer redacted.

## 11. Handling logging system failures

The logging pipeline is also a dependency. If the collector is slow or unavailable, the application could block on synchronous appenders, fill up disk, or experience backpressure.

Design must define:

- Synchronous vs. asynchronous appenders and queue capacity.
- Behavior when queue is full: drop, block, or buffer locally.
- Which logs are mandatory to keep vs. which can be sampled/dropped.
- Alerts when log loss or collector lag exceeds thresholds.
- Disk quotas, rotation, and protection of local log files.
- Preventing attackers from triggering mass validation failures to exhaust disk space.

Do not halt the entire API simply because debug logs fail to ship. For mandatory audit/security events, a durable queue or separate transactional outbox may be required; decide this based on event criticality. Never silently drop mandatory audit records.

## 12. Operational monitoring matrix

| Signal | Source | Investigative action |
|---|---|---|
| Rising `429` on a route | Rate-limit metric/log | Inspect clients, policies, traffic bursts, and potential abuse |
| Validation failures rising by schema version | Validation metric | Check client rollouts, schema drift, or fuzzing |
| A principal tries varied unusual fields/paths | Security log | Assess probing, enumeration, or malicious automation |
| Rising dependency timeouts | Dependency metric/trace | Inspect latency, network, connection pools, and upstream health |
| Retries rising alongside upstream errors | Retry metric | Check retry storms, backoff, and idempotency |
| Circuit breaker stays open | Circuit metric/log | Inspect dependency and breaker thresholds |
| Rate limiter fail-open | Security/operational event | Assess endpoint risk and restore limiter |
| Log collector lag or drops | Logging pipeline metric | Inspect queues, storage, network, and backpressure |
| Secret detected in log scan | DLP/redaction test | Handle credential exposure and fix redaction path |

Dashboards should distinguish legitimate traffic hitting quotas from abuse, client-rollout validation bugs from input probing, and dependency failures from API bugs. Avoid dashboards that merely count `ERROR`, since many normal rate limit or validation events are not system errors.

## 13. Logging checklist for rate limit, validation, and dependency failures

- [ ] Logs are structured with consistent event names and field schemas.
- [ ] Routes use templates; raw URLs/query strings are not logged.
- [ ] Rate limit logs include policy ID, dimension, limit/window, and retry-after where applicable.
- [ ] Rate-limit keys, API keys, tokens, cookies, and session IDs are not logged in raw form.
- [ ] Principal/IP/tenant references are handled per privacy policy.
- [ ] Validation logs record error code and necessary field/schema context, without rejected values or payloads.
- [ ] Client-controlled inputs are bounded/sanitized to prevent log injection.
- [ ] Dependency logs distinguish connection, timeout, HTTP, parse, auth, circuit, and retry failures.
- [ ] Retry/fallback/fail-open/fail-closed behavior reflects the true outcome.
- [ ] Exception messages and upstream URLs do not leak credentials or internal details.
- [ ] Request IDs/trace IDs correlate layers without being used as credentials.
- [ ] Metric labels have bounded cardinality; arbitrary user/resource IDs are excluded.
- [ ] Log levels, sampling, and alert thresholds prevent log floods and alert fatigue.
- [ ] Log storage has access control, encryption, retention, and integrity protection.
- [ ] Redaction is tested at app, gateway, APM, and collector layers.
- [ ] Monitoring covers log loss, queue lag, and collector outages.

## 14. Design principles

Rate limit logging must show which policy allowed/denied a request and which limit was reached without storing raw credentials or identifiers. Validation logging must categorize errors using stable codes, record minimal field/schema context, and avoid copying payloads. Dependency failure logging must distinguish failure types, operations, timeouts, retries, circuit breakers, and fallbacks so operations teams understand the real system state.

Use structured logs, validated correlation/trace IDs, low-cardinality metrics, and dedicated audit records for events requiring durability. Protect logs like sensitive data stores, test redaction at every tier, and define behavior when the logging pipeline fails. **Useful logs provide enough detail to investigate and act, without turning input data, credentials, or internal details into a new leak surface.**
