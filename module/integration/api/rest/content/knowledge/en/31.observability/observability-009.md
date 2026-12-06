# Masking Authorization, Cookies, Personal Data, and Sensitive Payloads

## Learning Objectives

After this lesson, you can:

- Pinpoint where REST APIs accidentally leak **`Authorization`**, **`Cookie`**, tokens, personal data, and sensitive payloads across logs, traces, metrics, HTTP errors, and monitoring backends.
- Distinguish **non-collection**, **redaction/masking**, **pseudonymization**, and **true anonymization**, choosing the right approach for incident debugging.
- Design a **field allowlist** capturing route templates, statuses, latency, error codes, and trace IDs instead of logging entire requests or responses.
- Configure safe logging in Java/Spring, reverse proxies, and observability pipelines, understanding the limits of filters, interceptors, APMs, and OpenTelemetry.
- Test with canary values to catch secrets leaking into logs, traces, metrics, error responses, and exported observability data.
- Establish access controls, retention limits, and incident-response procedures when sensitive data enters telemetry.

## 1. Why Can Observability Leak Data?

A REST API needs logs, metrics, and distributed tracing to answer which request failed, which layer stalled, where errors happened, and who was impacted. Yet the very same requests carry **authentication credentials, personal information, and sensitive business payloads** that operators have no reason to view.

Example frontend request:

```http
POST /api/orders?campaign=fall-sale HTTP/1.1
Host: api.example.com
Authorization: Bearer <ACCESS_TOKEN>
Cookie: __Host-session=<SESSION_SECRET>; preferences=light
Content-Type: application/json
X-Request-Id: req-8a91

{
  "recipientName": "Nguyen Van A",
  "phone": "0900000000",
  "shippingAddress": "Sample Street Address",
  "items": [{"sku": "keyboard-01", "quantity": 2}],
  "payment": {"cardNumber": "4111111111111111", "cvv": "123"}
}
```

This is **synthetic sample data**; in real commerce systems, ordinary backends should avoid receiving or handling raw card numbers/CVVs altogether by delegating to tokenization/payment providers. A single log line dumping all headers and bodies ships those values to log collectors, APMs, vendors, dashboards, backups, and alert channels. Who can read telemetry is usually **different** from who is authorized to read order records.

A classic mistake:

```java
// DANGEROUS — illustrative anti-pattern only; never use in real systems.
log.info("Request headers={}, body={}", headers, requestBody);
```

Likewise, logging `request.getQueryString()`, `request.getRequestURI()`, `exception.getMessage()`, or `HttpRequest.toString()` can inadvertently leak PII or tokens. **Calling a log level `debug` does not make data less sensitive**: `DEBUG` logs still get turned on in production or captured by agents.

### Information Boundaries to Preserve

To detect that the order API is slow, you usually only need:

```json
{
  "event": "http.server.request.completed",
  "method": "POST",
  "route": "/api/orders",
  "status": 201,
  "duration_ms": 138,
  "trace_id": "9f3d92af207a47dc8020f15e39c6a81e",
  "error_code": null
}
```

These fields measure latency, error rates, and cross-service correlation **without** storing bearer tokens, cookies, names, phone numbers, addresses, or bodies. A trace ID is a technical correlation key, though linking traces back to user records in other systems still requires governance.

## 2. Identifying Data Requiring Protection

Secrets do not live only in `Authorization` and `Cookie`. Sensitive values appear in requests/responses, URLs, exceptions, message brokers, and auto-captured library metadata.

| Source | Sensitive Data Examples | Default Handling |
| --- | --- | --- |
| Request headers | `Authorization`, `Proxy-Authorization`, `Cookie`, `X-API-Key`, `X-Auth-Token`, custom secret headers | **Do not collect values**; record presence only if genuinely needed |
| Response headers | `Set-Cookie`, custom API token headers, login URLs carrying secrets | Do not collect or mask before emission |
| URL / path / query | Emails, phone numbers, recovery codes, OAuth `code`, `access_token`, presigned URLs | Log **route template**, strip query/fragment; avoid raw paths |
| Request body | Passwords, OTPs, PINs, addresses, bank accounts, cards, tokens, chat text, uploaded docs | Do not log bodies by default |
| Response body | JWTs/tokens, PII, profile records, payment outputs, reset secrets | Do not log bodies by default |
| Error / exception | SQL parameters, rejected validation inputs, upstream messages containing payloads | Log **standardized error code** and code site; scrub messages |
| Trace / span | HTTP header attributes, full URLs, DB statements, message payloads, baggage | Retain only allowlisted attributes |
| Metric labels | `userId`, email, `orderId`, raw URLs, tokens, session IDs | Use only **low-cardinality, non-identifying** labels |
| Audit / security events | Account, access actions, privilege changes, access source | Minimal dedicated schema, protected sink, explicit retention |

Fields such as `User-Agent`, `Referer`, `X-Forwarded-For`, IP addresses, and device identifiers can identify users or embed URLs/tokens. Never assume they are harmless merely because they sit outside JSON payloads.

### Classifying by Necessity

- **Authentication secrets:** bearer tokens, refresh tokens, session cookies, API keys, OTPs, passwords, private keys, presigned URLs; generally **exclude from telemetry completely**.
- **Personal and sensitive business data:** emails, phones, addresses, names, account details, health/financial records, document contents; retain only with explicit purpose, authorization, and retention limits.
- **Linkable identifiers:** user IDs, customer IDs, order IDs, IPs, email hashes, device fingerprints; even without plaintext names, they can link back to individuals.
- **Normalized operational signals:** HTTP method, route template, status, duration, error enums, dependency names, trace IDs; usually sufficient for dashboards and incident triage.

Classify by **context and linkability**, not field names alone. Even an order ID becomes personal data if log readers can resolve it back to a customer.

## 3. Four Ways to Handle Data

| Technique | Description | When to Use |
| --- | --- | --- |
| **Data minimization / omission** | Never capture the value at the source | Default for `Authorization`, `Cookie`, bodies, and unneeded fields |
| **Redaction** | Replace the entire value with `[REDACTED]` | When knowing a field was present matters without needing its value |
| **Masking** | Hide most characters, sometimes keeping e.g. last 4 digits | Only when the visible tail has operational value and linkability risk was reviewed |
| **Pseudonymization** | Replace identifiers with controllably linkable tokens | When investigations must join events using protected keys/mapping tables |

Example:

```json
{
  "authorization_present": true,
  "authorization": "[REDACTED]",
  "cookie": "[REDACTED]",
  "phone": "[REDACTED]",
  "error_code": "ORDER_VALIDATION_FAILED"
}
```

Usually **omitting the field entirely** is better than emitting `[REDACTED]` on every event. Unless needed, even recording whether an auth header was present is unnecessary.

**Plain hashing is not anonymization.** For instance, SHA-256(email) can still be dictionary-attacked against common emails and yields a stable tracking identifier. If event matching genuinely requires a stable token, consider a **keyed HMAC with managed secret**, scoped rotation, and still treat the output as linkable data—never placing user IDs or HMACs into high-cardinality metric labels.

### Why Allowlisting Beats Blocklisting

A blocklist like `password|token|secret` misses `sessionKey`, `refreshJwt`, `clientAssertion`, nested structures, renamed keys, arrays, GraphQL variables, and multipart fields. Regexes matching JWT-like three-segment strings also fall short: not all tokens are dot-separated, and PII takes countless shapes.

A stronger design **defines allowed telemetry fields up front**:

```text
INPUT HTTP request (headers, path, query, body)
       |
       v
Auth / routing / business processing
       |
       +--> Build telemetry event from allowlist:
       |       method, route template, status,
       |       elapsed time, trace ID, error code
       |
       v
Exporter / Collector / Log backend
```

Do not build log events by serializing the entire request and deleting a few keys afterward. **The safest scrubbing point is before sensitive values ever enter logs, spans, or metrics**—not hiding them on a dashboard after export.

When tracking a specific business field is unavoidable, build a **dedicated observability DTO** containing only approved fields rather than slapping `@ToString` on entities, serializing `HttpServletRequest`, or logging a full `Map<String, Object>` request body.

## 4. Leak Points Along the REST API Request Path

A request crosses multiple layers, each capable of emitting its own telemetry:

```mermaid
flowchart LR
    C["Client"] --> G["Ingress / Gateway"]
    G --> S["Spring Security + MVC"]
    S --> A["Application service"]
    A --> D["Database / Downstream API"]
    G --> T["Telemetry exporter"]
    S --> T
    A --> T
    D --> T
    T --> O["Collector / Log / APM"]
```

Check each point independently:

1. **Gateway / reverse proxy:** default access logs often include the request line with query strings or log all headers; WAFs may store request bodies for inspection.
2. **Spring Security:** filter-chain debug logs, auth errors, token parsers, and IdP responses must never log raw credentials.
3. **Controllers and exception handlers:** `@RequestBody`, `@Valid`, and binding/validation errors can embed `rejectedValue`; `@ControllerAdvice` must never echo request bodies.
4. **HTTP clients:** debug interceptors can log `Authorization`/`Cookie` and payloads when calling payment, email, or OAuth providers.
5. **Database:** SQL trace logs with bind parameters can expose emails, account numbers, transaction keys, and tokens.
6. **Message brokers:** consumer logs, dead-letter records, and retry logs may serialize sensitive payloads verbatim.
7. **OpenTelemetry / APM:** auto-instrumentation can capture full URLs, SQL statements, and headers when enabled; custom spans may attach `user.email` or payloads.
8. **Downstream sinks:** exporters, collectors, SIEMs, tickets, Slack alerts, dashboard screenshots, support bundles, backups, and vendor SaaS.

Safe Spring settings **do not fix** Nginx access logs or out-of-JVM agent header capture. Assign owners and inspect actual output at **every layer**.

### URLs: Route Templates Instead of Real Paths

Given request:

```http
GET /api/customers/nguyen@example.com/orders?access_token=CANARY_TOKEN HTTP/1.1
```

**Never log** the raw URL, `requestURI`, `queryString`, or request line. Safer event:

```json
{
  "method": "GET",
  "route": "/api/customers/{customerId}/orders",
  "status": 400
}
```

Route templates are **application-defined** rather than client-supplied. For unmatched routes, log `unmatched` or a fixed bucket—never fall back to raw paths, because 404s are precisely where sensitive query params or tokens often appear.

## 5. Safe Logging Contract for a REST API

An operational event schema might include:

| Field | Example | Notes |
| --- | --- | --- |
| `event` | `http.server.request.completed` | Fixed event name |
| `service` | `integration-api-rest` | Configured service name, never user input |
| `method` | `POST` | HTTP method value |
| `route` | `/api/orders/{orderId}` | Low-cardinality template |
| `status` | `503` | HTTP response status |
| `duration_ms` | `127` | Measured duration |
| `trace_id` | Random tracing ID | Links traces; never encode PII into IDs |
| `error_code` | `DOWNSTREAM_TIMEOUT` | Approved enum/code, nullable |
| `dependency` | `payment-service` | Approved service catalog value |

Exclude `Authorization`, `Cookie`, `Set-Cookie`, full bodies, emails, phone numbers, IPs, raw URIs, and `exception.getMessage()` from this event. Correlate trace IDs with business records only under strict access control during support investigations.

### Returning Errors to Clients

Example Problem Details response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "The order details are invalid.",
  "code": "ORDER_VALIDATION_FAILED",
  "traceId": "9f3d92af207a47dc8020f15e39c6a81e"
}
```

Never echo rejected values when fields hold passwords, card numbers, emails, raw payloads, or unreviewed exception messages. Omit stack traces, SQL statements, and request headers from Problem Details. `traceId` lets operators locate logs/traces without asking users for tokens.

In OpenAPI, document `code` as an enum and `traceId` as an optional diagnostic ID. Apply the same data-protection rules across `400`, `401`, `403`, `422`, `429`, and `500` responses.

## 6. Java/Spring MVC: Logging Method, Route, Status, and Latency

In Java/Spring, a `HandlerInterceptor` can emit safe metadata events without touching request bodies, query strings, or header values:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.HandlerMapping;

@Component
public class SafeHttpLoggingInterceptor implements HandlerInterceptor {
    private static final Logger log =
        LoggerFactory.getLogger(SafeHttpLoggingInterceptor.class);
    private static final String START_NANOS =
        SafeHttpLoggingInterceptor.class.getName() + ".start";

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        request.setAttribute(START_NANOS, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception ex) {
        Object start = request.getAttribute(START_NANOS);
        if (!(start instanceof Long startNanos)) return;

        long durationMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startNanos);
        Object matched = request.getAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        String route = matched instanceof String pattern
            ? pattern : "unmatched";
        String method = safeMethod(request.getMethod());
        String traceId = MDC.get("traceId");

        log.info(
            "http_request method={} route={} status={} duration_ms={} trace_id={}",
            method, route, response.getStatus(),
            durationMs, traceId == null ? "unavailable" : traceId
        );
    }

    private static String safeMethod(String raw) {
        return switch (raw) {
            case "GET", "HEAD", "POST", "PUT", "PATCH",
                 "DELETE", "OPTIONS", "TRACE" -> raw;
            default -> "OTHER";
        };
    }
}
```

Registering the interceptor:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class SafeHttpLoggingConfig implements WebMvcConfigurer {
    private final SafeHttpLoggingInterceptor interceptor;

    SafeHttpLoggingConfig(SafeHttpLoggingInterceptor interceptor) {
        this.interceptor = interceptor;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(interceptor)
            .addPathPatterns("/api/**");
    }
}
```

This sample requires Java 17+, Spring MVC, and SLF4J and enforces these safeguards:

- Reads `route` from the **server-defined mapping pattern**, never `getRequestURI()`. If invoked without a pattern, logs `unmatched` rather than falling back to the raw URI. Unmatched `404` requests may bypass this interceptor altogether.
- Reads `traceId` only if populated in MDC by tracing (such as Micrometer Tracing), never inventing one from unverified headers.
- Restricts `method` to a known allowlist so arbitrary client methods never appear verbatim in logs.
- Never reads `Authorization`, `Cookie`, `Set-Cookie`, `X-Forwarded-For`, bodies, queries, principal names, rejected validation inputs, or exception messages.

**Technical limits:** MVC interceptors only run once Spring MVC matches a handler. Requests blocked earlier by gateways or Spring Security may never reach it; 404s, async dispatches, or unhandled exceptions may require lower-level instrumentation to capture true final statuses. `response.getStatus()` inside `afterCompletion` is not always the final status sent by the container/proxy when error dispatches follow. For complete request coverage, use standard HTTP server observations configured with allowlisted attributes and inspect actual output.

### Safe Exception and Validation Handling

`@RestControllerAdvice` must avoid writing `BindingResult`, `FieldError.getRejectedValue()`, request payloads, or `ex.getMessage()` directly to logs or responses:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class SafeApiErrorHandler {
    private static final Logger log =
        LoggerFactory.getLogger(SafeApiErrorHandler.class);

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalid(
            MethodArgumentNotValidException ignored) {

        log.warn("api_error code={}", "REQUEST_VALIDATION_FAILED");
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST, "The request contains invalid data.");
        body.setTitle("Invalid request");
        body.setProperty("code", "REQUEST_VALIDATION_FAILED");
        return ResponseEntity.badRequest().body(body);
    }
}
```

This intentionally omits field names and rejected values. If your contract includes field-level errors, return **only** allowlisted field names and standardized **validation codes**—never echo sensitive fields like passwords, OTPs, or CVVs. Internal system errors may warrant stack traces for debugging, provided message/stack scrubbing, sink permissions, and retention are governed beforehand; never assume `log.error("...", ex)` is automatically harmless.

Never add `ContentCachingRequestWrapper` solely to log payloads: it retains sensitive bodies in RAM and increases exposure risk if printed anywhere. When an endpoint genuinely needs audit logging, emit an event **after validation** from explicitly selected domain-service fields rather than capturing raw bytes in a filter.

### When Logging Limited Business Context Is Needed

Suppose you track orders rejected due to out-of-stock items. Instead of logging the customer, address, and entire cart:

```java
enum OrderFailureCode {
    OUT_OF_STOCK,
    INVALID_QUANTITY,
    PAYMENT_DECLINED,
    DOWNSTREAM_TIMEOUT
}

void recordOrderFailure(OrderFailureCode code, String operationId) {
    // operationId is used only when logging policy permits internal correlation;
    // never add request bodies or customer data.
    log.warn("order_failed code={} operation_ref={}", code, operationId);
}
```

Even `operationId` can trace back to an order. If operators only need aggregate failure counts, **omit `operationId`** from logs and metrics; if case-level tracing is needed, protect logs and restrict viewer permissions accordingly.

## 7. Safe Configuration Across Proxies, Clients, and Libraries

### Ingress / Reverse Proxy

Minimal Nginx access log example:

```nginx
log_format safe_api escape=json
  '{"time":"$time_iso8601",'
  '"method":"$request_method",'
  '"status":$status,'
  '"request_time_s":$request_time}';

access_log /var/log/nginx/api_access.log safe_api;
```

This template **intentionally omits** `$request`, `$request_uri`, `$args`, `$http_authorization`, `$http_cookie`, `$sent_http_set_cookie`, and `$request_body`. Even `$uri` without query strings can contain emails or IDs in paths, making application-supplied route templates safer for per-endpoint breakdowns. This covers only Nginx access logs; WAFs, debug logs, and other proxies have separate capture mechanisms to inspect.

With Tomcat access logs in Spring Boot, verify the **effective pattern**: request lines can carry URLs/queries, and pattern tokens can log headers. Exclude auth headers and raw request lines. HTTP client libraries (wiretaps, request/response logging interceptors) must likewise be locked down on both outbound requests and responses.

### Keeping Secrets Out of Exceptions and Custom Logging

Patterns to avoid:

```java
// Anti-pattern: these objects can hold credentials or PII.
log.debug("outbound request: {}", httpRequest);
log.error("payment failed: " + exception.getMessage());
log.info("request body={}", jsonMapper.writeValueAsString(body));
```

Safer alternative:

```java
log.warn("payment_call_failed dependency={} code={}",
    "payment-service", "DOWNSTREAM_TIMEOUT");
```

Whether to log stack traces is an **independent decision based on exception contents and sink access control**. Exceptions thrown by third-party SDKs can embed full request URLs, query parameters, response bodies, or tokens inside messages; merely switching `INFO` to `DEBUG` does not fix the leak.

Especially with SQL/JPA/Hibernate, never enable bind-parameter logging on sensitive production data just to find one slow query. Use query timing metrics, normalized query fingerprints, execution plans, and restricted diagnostic tools. Avoid dumping full `SQLException`s into broadly readable logs when messages contain SQL with literal values.

## 8. OpenTelemetry, Distributed Tracing, and Metrics

**Traces** connect spans across gateways, Java/Spring, databases, and downstreams. **Metrics** aggregate counts and latencies; **logs** record discrete events. Each channel leaks data differently.

### Tracing: Keep Routes and Useful Attributes

A server span might keep:

```json
{
  "name": "POST /api/orders",
  "attributes": {
    "http.request.method": "POST",
    "http.route": "/api/orders",
    "http.response.status_code": 503,
    "server.address": "api.example.com"
  }
}
```

This illustrates OpenTelemetry HTTP semantic convention attribute names; exact names depend on instrumentation/SDK versions. Data that **should stay out** of normal spans:

- `Authorization`, `Cookie`, `Set-Cookie`, or custom secret headers.
- Raw `url.full` when carrying sensitive queries; request/response bodies and uploads.
- Emails, phone numbers, names, addresses, card details, OTPs, tokens, or sensitive JWT claims.
- Raw SQL statements containing literal/bind values or message payloads.
- `baggage` carrying user emails, access tokens, session IDs, or sensitive domain data, since baggage crosses service boundaries.

Settings like "capture request headers," "capture response bodies," "record exception messages," and "capture DB statements/binds" are **independent per agent/SDK/version**. Never assume disabling capture in app config turns off other agents/libraries. Verify the exact deployed instrumentation stack—including auto-instrumentation, exporters, and collector processors.

**Sampling is not redaction.** Keeping just 1% of traces still stores raw tokens or PII in that 1%. Collector-side redaction is **defense in depth**: once data leaves the app or hits pre-collector logs, it has already crossed the initial boundary.

### Metrics: Secrets Can Leak Through Labels Too

Keep metric labels low-cardinality and strictly governed:

| Metric | Safe Labels | Labels to Avoid |
| --- | --- | --- |
| HTTP request count | `method`, `route`, `status` | `url.full`, email, IP, user ID |
| Latency histogram | `route`, `status_class`, `dependency` | `orderId`, raw query, request body |
| Authentication failures | enum `reason_code`, enum `client_type` | Tokens, raw usernames, passwords |
| Outbound calls | Approved dependency name, outcome code | Signed URLs, `Authorization`, customer accounts |

Beyond security, user/ID-varying labels **explode time series** and monitoring costs. To locate one specific request, use trace IDs under controlled access rather than embedding personal data in labels.

### Correlating Traces and Logs

System-generated trace IDs may be logged in approved places. Never derive correlation IDs from emails, phone numbers, or tokens. Treat client-supplied `X-Request-Id` as **untrusted input**: enforce length and character limits—and preferably generate internal IDs server-side to prevent log injection or unintended PII carry-through.

On dependency failure, emit:

```json
{
  "event": "dependency.request.failed",
  "dependency": "payment-service",
  "code": "TIMEOUT",
  "duration_ms": 800,
  "trace_id": "9f3d92af207a47dc8020f15e39c6a81e"
}
```

This links outbound spans, timeout metrics, and error logs cleanly without serializing the payment provider's HTTP request or response.

## 9. Observing Security and Audit Events Without Exposing Data

Recording security events remains essential: repeated login failures, expired tokens, authorization denials, permission changes, and anomalous access. Yet **audit logs are not exempt from data protection**.

Never log:

```text
login failed username=<raw-email> password=<raw-password>
authorization failed token=<raw-bearer-token>
permission denied for payload=<raw-json>
```

Normalized safer event:

```json
{
  "event": "authentication.failed",
  "method": "bearer",
  "reason_code": "TOKEN_EXPIRED",
  "route": "/api/orders",
  "trace_id": "9f3d92af207a47dc8020f15e39c6a81e"
}
```

Keep `reason_code` a **bounded system enum**—never raw `exception.getMessage()` or provider-returned error prose. If security teams must tie events to principals, design dedicated reference IDs, access controls, and retention rather than putting raw usernames or emails into common log fields or metric names.

Legal or compliance audits that must capture actors, resources, and evidence belong in **dedicated schemas, storage, ACLs, retention tiers, and retrieval workflows**, not mixed into developer debug log streams. "Do not log request bodies" does not mean skipping mandatory business audits; instead, emit **explicitly chosen events from validated data** protected at the proper tier.

### Special Care with Authentication and Authorization

- **`401 Unauthorized`:** log a reason code such as `MISSING_CREDENTIAL`, `TOKEN_EXPIRED`, or `INVALID_SIGNATURE`—never `Authorization` or full JWTs.
- **`403 Forbidden`:** avoid logging full role/permission claims or bodies revealing private permissions; record route, action code, and approved reason code.
- **Password changes, account resets, OTP/MFA:** never log OTPs, reset links, old/new passwords, recovery answers, or TOTP secrets.
- **OAuth/OIDC callbacks:** `code`, `state`, and parameters can be sensitive; never log raw query strings or full redirect URLs, and never turn `state` into a metric label.
- **Session expiry or logout:** log enum events without raw session IDs or cookies in audits or traces.

## 10. Canary Testing Against Data Leaks

Do not verify configurations by visual inspection alone. Inject **distinct synthetic canary strings** into sensitive fields and search all resulting logs, traces, and metrics. Never use real secrets or real PII as test inputs.

### 10.1. Unit / MockMvc Test for Spring MVC Logging

Example using Spring Boot Test, JUnit 5, Spring MVC Test, and AssertJ, assuming `SafeHttpLoggingInterceptor` from Section 6 is on the classpath:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@ExtendWith(OutputCaptureExtension.class)
class SafeHttpLoggingTest {
    @RestController
    static class TestApi {
        @PostMapping("/api/orders")
        ResponseEntity<Void> create(
                @RequestBody Map<String, Object> ignored) {
            return ResponseEntity.status(HttpStatus.CREATED).build();
        }
    }

    @Test
    void secretCanariesNeverAppearInRequestLog(
            CapturedOutput output) throws Exception {
        String authCanary = "CANARY_BEARER_82Y";
        String cookieCanary = "CANARY_COOKIE_5LQ";
        String emailCanary = "CANARY_EMAIL_6MQ@example.test";
        String queryCanary = "CANARY_QUERY_9FR";

        MockMvc mvc = MockMvcBuilders
            .standaloneSetup(new TestApi())
            .addInterceptors(new SafeHttpLoggingInterceptor())
            .build();

        mvc.perform(post("/api/orders")
                .queryParam("source", queryCanary)
                .header("Authorization", "Bearer " + authCanary)
                .header("Cookie", "session=" + cookieCanary)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"" + emailCanary + "\"}"))
            .andExpect(status().isCreated());

        String logs = output.getOut();
        assertThat(logs).contains(
            "route=/api/orders", "status=201");
        assertThat(logs).doesNotContain(
            authCanary, cookieCanary, emailCanary, queryCanary);
    }
}
```

This checks both that the **interceptor emits useful events** (positive assertion) and that canaries stay absent from captured stdout (negative assertion). If logs write to files or async appenders instead of console, attach a **matching test appender or sink** rather than mistaking an empty `output.getOut()` for safety. Standalone `MockMvc` does not exercise proxies, security filters, outbound clients, or exporters; it specifically tests the interceptor.

### 10.2. Full-Pipeline Integration Testing

To verify sensitive data never reaches log backends or vendors, run an isolated test environment with a queryable collector and telemetry backend:

1. Send valid requests through the **real ingress/gateway**, Spring Security, controllers, services, and a mocked outbound client. Place distinct canaries in `Authorization`, `Cookie`, `Set-Cookie`, query params, path params, nested JSON bodies, response bodies, exception messages, and custom headers.
2. Ensure requests emit **real logs, spans, and metrics** with adequate test sampling enabled; record trace IDs and time windows per case.
3. Collect artifacts from **Nginx/gateway access logs**, app logs, outbound HTTP instrumentation, trace collectors, metric backends, SIEM/alerts, and error trackers if present.
4. Search for every canary. Run positive assertions confirming expected telemetry arrived (method, status, route, trace ID), then negative assertions confirming **none** of the sensitive canaries appear.
5. Exercise error paths: `400` validation, `401` missing/invalid tokens, `403`, raw-path `404`s, `429`, `500`, downstream timeouts, multipart uploads, and arrays/nested JSON.
6. Restart services, toggle approved log levels, and test instrumentation upgrades to catch regressions from library or agent updates.

Expected check table:

| Canary Location | Leak Path to Catch | Expected Outcome |
| --- | --- | --- |
| `Authorization: Bearer CANARY_AUTH` | Gateway logs, debug filters, HTTP client spans | Value absent |
| `Cookie: session=CANARY_COOKIE` | Servlet loggers, proxies, trace header capture | Value absent |
| `Set-Cookie: session=CANARY_SET_COOKIE` | Response loggers, APM response attributes | Value absent |
| `GET /api/users/CANARY_PATH?email=CANARY_QUERY` | Request line, `url.full`, 404 error logs | Route template or `unmatched` only |
| JSON `{"password":"CANARY_BODY"}` | Body logs, validation errors, exceptions | Value absent |
| Nested JSON/array with `CANARY_NESTED` | Shallow regex field filters | Value absent |
| `X-Request-Id: CANARY_CLIENT_ID` | Correlation logs/baggage | Absent verbatim unless validated |
| Error message with `CANARY_EXCEPTION` | `log.error`, error trackers, Problem Details | Value absent |

**Tests must fail if telemetry disappears:** if spans were sampled out, sinks never received events, or exporters disconnected, "canary not found" **proves nothing**. Always verify the expected event arrived before asserting redaction.

### 10.3. Verifying Functional Correctness and Performance

- **Functionality:** logging policies must never strip `Authorization` or `Cookie` from **real requests entering authentication**—only omit them from telemetry. Stripping live headers turns valid requests into `401`s.
- **Latency:** filters must never read or serialize whole payloads only to redact them afterward; CPU and heap costs spike on large payloads, uploads, and streams.
- **Structured logs:** encode captured values safely rather than concatenating untrusted inputs into log lines where they enable log injection or forged events.
- **Nested schemas:** test objects, lists, dynamic maps, multipart uploads, binaries, case-variant JSON keys, and auto-added SDK fields.
- **Failure paths:** test errors rejected at proxies/security filters before controllers, as well as exporter/collector outages.

## 11. Telemetry Governance and Handling Data Exposure Incidents

Controls must span the full telemetry lifecycle:

| Stage | Required Controls |
| --- | --- |
| **Design** | Data inventory, purpose per field, allowlist schema, review when APIs add fields |
| **Collection** | No default secret/body capture; pin and review logger and instrumentation versions |
| **Transport** | Encrypted channels, authenticated exporters, restrict sending to unapproved vendors |
| **Storage** | Role-based read/write access, access audits, encryption, environment isolation |
| **Usage** | Dashboards/alerts show only needed fields; avoid pasting logs into public tickets/chats |
| **Retention** | Match operational needs and applicable obligations; never retain indefinitely by default |
| **Deletion / remediation** | Procedures covering indexes, archives, backups, vendors, and screenshots |

### When Tokens or Personal Data Are Found in Logs

1. **Stop the source:** fix instrumentation/loggers or disable sensitive capture safely while verifying normal traffic still succeeds.
2. **Scope exposure:** identify affected events, time range, receiving sinks, authorized viewers, and external exports.
3. **Rotate credentials:** for exposed live secrets, revoke or rotate tokens, sessions, API keys, or credentials per type and impact—never merely mask display text.
4. **Limit and purge data:** restrict access and execute purge/redaction workflows across logs, traces, backups, and vendors where permissible and feasible, documenting actions taken.
5. **Assess notification and harden:** coordinate with security/privacy teams per policy, add canary regression tests, and update runbooks.

Do not stop at "removing it from the dashboard": copies may already reside in collector queues, object storage, exported archives, alerts, tickets, or snapshots. Post-hoc redaction never invalidates an active leaked token.

### Debugging Production When Minimal Logs Aren't Enough

If minimal logs lack detail for a tough bug, add **approved signals** rather than turning on global body/header dumps: structured error codes, dependency outcomes, normalized query fingerprints, non-sensitive trace spans, and per-stage latency. Any temporary diagnostic mode must require case approval, time limits, restricted access, auditing, and automatic shutoff. Never enable cluster-wide raw HTTP body/header capture for a rare bug.

## 12. Practice Exercises

**Exercise 1 — Spotting leaks.** Given:

```java
log.info("user={} request={} result={}",
    authentication.getName(), request, responseBody);
log.error("failed: {}", exception.getMessage());
```

List all data that could leak through `authentication.getName()`, `request`, `responseBody`, and `exception.getMessage()`. Rewrite as an event holding only method, route, status, duration, code, and trace ID. Explain why error handlers must not echo raw request bodies in `application/problem+json`.

**Exercise 2 — Classifying fields.** For `Authorization`, `Set-Cookie`, `userEmail`, `userId`, `orderId`, `http.route`, `http.status_code`, `duration_ms`, `db.statement` with bind values, and `trace_id`, decide which to drop, which can be logged generally, and which belong only in access-controlled audit sinks. Justify based on linkability.

**Exercise 3 — Spring MVC and canary data.** Wire `SafeHttpLoggingInterceptor` on a `POST /api/orders` endpoint accepting JSON with email and phone number. Test happy path, `400`, `401`, and `500` using distinct header/query/body canaries. Confirm route templates replace raw URIs and all secrets stay absent from logs. Extend tests through the security filter or gateway to catch pre-MVC rejections.

**Exercise 4 — OpenTelemetry and metrics.** A team uses `http.request.header.authorization` and `user.email` as span attributes, plus `orderId` as a metric label. Redesign attributes/labels using only method, route, status, dependency, error enums, and latency. Explain why 1% sampling does not cure leaks and why user/order labels cause cardinality explosions.

**Exercise 5 — Real incident drill.** After an HTTP client logging upgrade, a payment provider API key appears in traces and alerts. Outline the steps to halt capture, scope exposure, rotate keys, scrub backend/vendor copies, and add regression tests—clarifying the difference between masking a dashboard and purging exported data.

### Self-Evaluation Criteria

You succeed when tests prove: (1) the API still authenticates and processes valid requests; (2) logs/traces/metrics contain **method, route, status, latency, error code, and trace ID**; (3) zero `Authorization`, cookies, PII, or sensitive payloads appear across tested sinks; (4) library upgrade regressions are caught automatically; and (5) leaks have clear owners and remediation playbooks.

## References

- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [Spring Framework — MVC Interceptors](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/interceptors.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [MDN — Authorization header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Authorization)
