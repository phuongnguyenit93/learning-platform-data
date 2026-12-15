# Redact tokens in exceptions and traces

A Resource Server using OAuth 2.0 receives a request with the `Authorization: Bearer <access-token>` header. When the token expires, a developer trying to diagnose the `401` error adds:

~~~java
log.error("Auth failed: {}", request.getHeader("Authorization"), exception);
~~~

This line can copy the **entire bearer token** into logs. If the exception is automatically recorded into distributed traces, error reporting, or APM, the exact same value can also appear in span events, stack traces, dashboards, storage backends, and exports. Anyone with access to that data can **replay the token** while it remains valid, whether the token is a signed JWT or a random opaque token.

**Redaction** means removing or replacing sensitive values before data enters logs, exception responses, spans, events, or telemetry. For security tokens, the first choice is **never collecting them in the first place**. When diagnostics are needed, record only controlled information such as error codes, HTTP status, route templates, service names, trace IDs, and processing duration.

This lesson belongs to the **Bearer security** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on preventing exposure of access tokens, refresh tokens, ID tokens, and related secrets in Java/Spring apps, OAuth 2.0/OIDC, API gateways, and distributed tracing systems, while preserving validation of claims, scopes, audiences, lifetimes, permissions, and revocation mechanisms.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why **bearer tokens in logs/traces are credential exposure**, not merely a message formatting mistake.
2. Identify indirect leak vectors: HTTP headers, bodies, URLs, exception messages/causes, stack traces, APM, OpenTelemetry, baggage, and DTO serialization.
3. Distinguish **not recording data**, **redaction**, **partial masking**, **HMAC fingerprinting**, and **dashboard hiding**.
4. Build logging around an **allowlist of safe fields** rather than relying solely on regex to detect JWTs.
5. Handle Spring Security/MVC errors without returning or logging bearer tokens.
6. Design safe span attributes/events/statuses and configure agents/collectors under least privilege.
7. Test with canary credentials and respond to incidents where tokens have already entered telemetry.

## 2. Why is logging bearer tokens dangerous?

Bearer tokens allow any party holding the token to present it at the Resource Server. The server validates the signature or introspection, issuer, audience, scope, timestamps, and policy, yet **a bearer token does not inherently prove the current request sender is the user who logged in**.

For example:

~~~text
08:00  User logs in with MFA and receives an access token for orders-api.
08:01  API logs the Authorization header due to a validation error.
08:02  Someone with log read access copies the unexpired token.
08:03  That person presents the token to orders-api.
08:03  API may accept it if the token is still valid and authorized.
~~~

MFA raised assurance for the login event, but does not neutralize a copied bearer token. JWT signatures prevent payload tampering yet **do not prevent copying**. Random opaque tokens are hard to guess, yet once exposed can still be reused.

**Sender-constrained access tokens** (e.g., DPoP or mTLS) reduce the usability of copied tokens by requiring proof of possession of a key/certificate. Even so, **never log tokens**: keys/proofs might leak in the same environment, tokens can carry sensitive information, and telemetry is no place to store credentials.

### 2.1. Classifying data that must stay confidential

| Data | Risk | Policy |
|---|---|---|
| **JWT access token** | Bearer credential; JWS payload can expose `sub`, `aud`, `scope`, tenant/role. | Do not log tokens verbatim or arbitrarily truncated. |
| **Opaque access token** | Secret used to check state or access APIs. | Do not log even if the string looks meaningless. |
| **Refresh token** | Can obtain new access tokens; typically longer-lived than access tokens. | Do not log token endpoint requests/responses. |
| **OIDC ID token** | Contains authentication proof and potentially identity data. | Do not log; do not use in place of API access tokens. |
| **Authorization code** | Can be abused briefly if binding protections are broken. | Do not log callback queries or response `Location`. |
| **Session cookie / API key** | Can hijack sessions or authenticate apps. | Do not log `Cookie`, `Set-Cookie`, or API keys. |
| **Client secret / private key / PKCE verifier** | Authentication secrets or flow-binding secrets. | Do not log to logs, traces, or test outputs. |
| **DPoP proof and recovery codes** | Authentication/proof data that can be abused. | Do not log raw values. |

An "expired token" status is not enough to declare it safe for logs: tokens can still reveal internal/user data, linger in long-term backups, or be misaccepted by a buggy validator.

## 3. Model of how tokens get copied

~~~mermaid
flowchart LR
    C[Client with Bearer token] --> G[API Gateway]
    G --> API[Resource Server]
    API --> AUTH[Token Validation]
    AUTH -->|Exception containing request| LOG[Application Logger]
    AUTH -->|Auto recordException| SPAN[OpenTelemetry / APM]
    G -. Header or URL capture .-> COL[Telemetry Collector]
    LOG --> COL
    SPAN --> COL
    COL --> STORE[(Log / Trace Storage)]
    STORE --> VIEW[Dashboard / Export / Alert]
    VIEW -. Token exposed .-> A[Person holding token]
    A --> API
~~~

A token may be recorded before the application handles the request, such as at a reverse proxy or gateway; or after the app throws an error, such as in an HTTP client, agent, collector, or SaaS error reporter.

**Three defensive layers:**

1. **At the source**: never put credentials into log statements, exceptions, span attributes, body/URL captures, or baggage.
2. **In the pipeline**: agents/collectors filter or drop sensitive fields before export and protect telemetry transport.
3. **At storage**: RBAC, retention, encryption, auditing, export controls, and incident response.

Redaction solely on the **dashboard** is insufficient, because storage, backups, or export APIs still hold raw values.

## 4. Common leak vectors to inventory

| Source | Insecure example | Prevention |
|---|---|---|
| **Request logging** | `headers=... Authorization: Bearer ...` | Do not capture secret headers; use allowlists. |
| **Response logging** | `/token` JSON with `access_token`/`refresh_token` | Do not capture auth/token endpoint bodies. |
| **OAuth redirect logging** | `Location: /callback?code=...` | Do not log sensitive Location/query values. |
| **Exception messages** | `"Invalid token " + token` | Fixed error codes, never embed tokens. |
| **Stack traces/causes** | HTTP client exceptions logging URLs with queries/headers | Control exception sources; do not auto-log unscrubbed throwables. |
| **Wire/debug logging** | Reactor Netty, Feign, OkHttp, or Apache HttpClient logging requests | Never enable raw capture for credentials. |
| **Gateway access logs** | Logging raw request URIs with `?access_token=...` | Drop queries; use normalized route/templates. |
| **APM/tracing** | `url.full`, `exception.message`, `http.request.header.authorization` | Forbid sensitive attributes/events and inspect exporters. |
| **MDC/log context** | `MDC.put("token", rawToken)` | Use only safe trace/request IDs and error codes. |
| **W3C Baggage** | Passing `access_token` across microservices | Never carry secrets in baggage. |
| **DTO `toString()`** | Logging raw token responses/principals | Never serialize security DTOs into logs. |
| **HTTP error bodies** | Returning `ex.getMessage()` | Return fixed messages and correlation IDs. |
| **Crash/heap dumps** | Dumps holding in-memory tokens | Restrict creation, transfer, storage, read access, and retention. |
| **CI and bug reports** | Printing env vars/test tokens or tickets | Use dummy canaries, never real secrets. |

**Common trap:** the app redacted the `Authorization` header, yet the gateway still logged the full query; the app didn't log JWTs, yet the HTTP library attached a request snapshot to an exception; console output is clean, yet APM recorded `exception.stacktrace` containing the token.

## 5. Choosing non-collection, redaction, or fingerprinting

| Control | Behavior | Suitability |
|---|---|---|
| **Do not collect** | Never put tokens/headers/bodies into log/span objects. | **Highest priority.** |
| **Redact at source** | Drop sensitive fields or replace with `[REDACTED]` before emitting. | Useful if event structure must stay fixed. |
| **Partial masking** | Keep a few leading/trailing token characters. | Usually **inadvisable** for bearer tokens. |
| **Unkeyed hash** | Record digest to correlate tokens. | Risky if token entropy is low and linkable. |
| **HMAC fingerprint** | HMAC with dedicated audit key, storing truncated tag. | Only when security analytics/correlation is needed and controlled. |
| **Scrub at collector** | Strip credentials before backend export. | Supplementary defense, never replaces source prevention. |
| **Mask on dashboard** | UI hides tokens while storage retains them. | **Insufficient** to prevent leaks. |

**Three-part JWT regexes are insufficient**: opaque tokens may lack dots; tokens may be URL-encoded, JSON-escaped, in cookies, nested payloads, exceptions, or provider-specific formats.

Prioritize **source and field-name filtering**, define metadata allowlists, and treat pattern detection only as a final safety net.

### 5.1. Do not log token substrings

Even a few characters of a token can aid user/session correlation or expose metadata; slicing also encourages code to touch raw tokens. When a token must be identified for investigation, consider a protected fingerprint instead of `token.substring(...)`.

### 5.2. Using HMAC fingerprints only when truly necessary

Conceptual model:

~~~text
auditFingerprint = first128bits(
    HMAC_SHA256(dedicatedAuditKey, rawAccessToken)
)
~~~

Conditions:

- An HMAC key **dedicated to auditing**, never reusing JWT signing keys, client secrets, or other encryption keys.
- Manage the key in a secret manager; enforce rotation and access limits.
- Emit only to an appropriate **security audit stream**, never to general logs/spans.
- Evaluate retention needs and cross-service/cross-environment linkability.
- Never log both the fingerprint and the raw token; omit fingerprints when unneeded.

An HMAC fingerprint **does not replace** token protection and is not a mandatory JWT/OAuth claim.

## 6. Allowlist logging instead of logging raw requests

An authentication error log record might look like:

~~~json
{
  "timestamp": "2026-11-23T02:00:00Z",
  "service": "orders-api",
  "event": "authentication_denied",
  "http_method": "GET",
  "http_route": "/orders/{orderId}",
  "http_status": 401,
  "auth_error_code": "invalid_token",
  "trace_id": "b7d9f1225a6e4c7ab30d2189444b5f60"
}
~~~

No access tokens, headers, query strings, JWT claims, or exception messages. Store only trace IDs with valid formats and trusted provenance; never use tokens as correlation IDs.

| Field worth logging | Constraint |
|---|---|
| `service`, `environment` | Fixed configuration values containing no secrets. |
| `http.method` | HTTP method, excluding body. |
| `http.route` | **Route template** like `/orders/{id}`, not raw path/query. |
| `http.status_code` | Result code, not response body. |
| `auth.result` | Enum `success`, `denied`, `error`. |
| `auth.error_code` | Standardized error code, not `exception.getMessage()`. |
| `trace_id`, `span_id` | Valid trace IDs; no secrets or personal identifiers. |
| `duration_ms` | Latency; reveals no credentials. |

Metadata like `sub`, tenant, role, and scope can be personal/internal information. Store them only with a **clear audit purpose**, proper access controls, and retention. Never log all claims even after a JWT has been verified.

## 7. HTTP fields to prevent from being collected

### 7.1. Sensitive headers

Minimum list, matching header names **case-insensitively**:

~~~text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
X-API-Key
X-Auth-Token
X-Access-Token
X-Refresh-Token
DPoP
Custom credential headers according to application contracts
~~~

Never serialize an entire header map hoping regex will catch everything. Headers can carry multiple values or be merged by proxies.

### 7.2. Sensitive request/response fields

~~~text
access_token
refresh_token
id_token
code
code_verifier
client_secret
client_assertion
password
api_key
token
session
assertion
recovery_code
signed URL parameters
~~~

Expand this list per product. These fields can reside in queries, form bodies, nested JSON, token endpoint responses, or redirect `Location` headers.

**OAuth authorization codes in callback URLs** also require protection, even though they are not yet access tokens. `Location`, `Set-Cookie`, and token endpoint bodies are key response-side leak vectors.

### 7.3. Noteworthy tracing fields

~~~text
http.request.header.authorization
http.response.header.set_cookie
url.full
url.query
http.request.body
http.response.body
exception.message
exception.stacktrace
error.message
messaging.message.payload
rpc.request.metadata
baggage values
~~~

Exact attribute names vary by OpenTelemetry version and SDK/agent. **Inspect the actually exported data**, never relying on assumptions that defaults are safe.

## 8. How do exceptions typically leak tokens?

An exception may carry raw tokens or URLs inside `message`, `cause`, request snapshots, or stack traces.

Bad example:

~~~java
String bearer = request.getHeader("Authorization");
throw new IllegalArgumentException("Invalid credential " + bearer);
~~~

Followed by:

~~~java
log.error("Authentication failed", exception);
span.recordException(exception);
problem.setDetail(exception.getMessage());
~~~

All three paths can push the token to different places: logs, traces, and HTTP responses. Some agents record exceptions automatically **even when the app never calls `span.recordException` directly**.

**Safety rules:**

1. Security exceptions carry **fixed error codes** like `INVALID_ACCESS_TOKEN`, never raw credentials.
2. Never concatenate request headers, raw URLs with queries, request/response bodies, or access tokens into exception constructors.
3. Never log `ex.getMessage()`, `ex.toString()`, or raw throwables of unverified origin.
4. Never return raw exception messages to clients.
5. When stack traces are required, use a **dedicated debug channel with sanitizers and restricted access**, rather than automatically shipping every throwable to all sinks.
6. Error messages from libraries or upstreams are **untrusted data to log**; they may embed request snapshots.

### 8.1. Error codes are more useful than tokens in logs

Example classification table:

| Code | Condition | Typical HTTP status | Diagnostic metadata |
|---|---|---|---|
| `AUTH_TOKEN_MISSING` | Required bearer token absent | 401 | Route/status/trace ID |
| `AUTH_TOKEN_INVALID` | Invalid signature, issuer, audience, format, or expired | 401 | Generic error code |
| `AUTH_SCOPE_INSUFFICIENT` | Valid token lacking required scope | 403 | Error code, route |
| `AUTH_RESOURCE_DENIED` | Lacks permission on resource or tenant | 403 or 404 | Policy decision code |
| `AUTH_BACKEND_UNAVAILABLE` | Introspection/policy dependency error | Per fail-closed policy | Known dependency name, duration |
| `INTERNAL_ERROR` | Unexpected failure | 500 | Exception class, trace ID; no raw message |

Never embed rejected token details into `error_description` of `WWW-Authenticate`. If a client explanation is needed, use a **fixed** short phrase.

## 9. Spring Boot: returning safe error responses

Spring MVC example using `ProblemDetail`. This is illustrative code requiring integration with your framework version:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeErrorHandler {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeErrorHandler.class);

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(Exception ex) {
        String traceId = MDC.get("traceId");

        // Do not log ex.getMessage(), ex.toString(), or raw throwable.
        LOG.error(
            "request_failed category=internal_error type={} trace_id={}",
            ex.getClass().getSimpleName(),
            traceId
        );

        ProblemDetail result =
            ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        result.setTitle("Internal server error");
        result.setDetail("Request could not be completed");
        if (traceId != null) {
            result.setProperty("traceId", traceId);
        }
        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(result);
    }
}
~~~

Key takeaways:

- Responses carry only generic messages/trace IDs, never echoing bearer tokens.
- Loggers record only the exception **class**, never messages/stacks that might embed URLs/headers/tokens.
- `MDC.get("traceId")` works only when tracing/MDC is configured; validate provenance/format before exposing externally.
- This is not a complete production exception handler; you need application-specific error cases, HTTP statuses, and internal codes.
- **`@RestControllerAdvice` does not replace Spring Security's `AuthenticationEntryPoint` or `AccessDeniedHandler`** in the filter chain, where many access token errors occur before reaching controllers.

Example HTTP challenge for an **invalid token**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Access token is invalid or expired."
}
~~~

Per RFC 6750, a challenge for a **missing token** need not include `error="invalid_token"`; when a valid token lacks scope, `403` with `insufficient_scope` may be used. Regardless of scenario, comply with OAuth Bearer rules. **Never echo tokens or raw exceptions in challenges/bodies.**

## 10. Spring: auditing HTTP requests without reading bearer tokens

Instead of logging all HTTP headers/bodies, record a **minimal** event. Example `OncePerRequestFilter`:

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

public final class SafeHttpAuditFilter extends OncePerRequestFilter {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeHttpAuditFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {
        try {
            chain.doFilter(request, response);
        } finally {
            Object mapping = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE
            );
            String route = mapping instanceof String
                ? (String) mapping : "unmatched";

            LOG.info(
                "http_request method={} route={} status={}",
                request.getMethod(),
                route,
                response.getStatus()
            );
        }
    }
}
~~~

This pattern **never touches** `Authorization`, cookies, raw query strings, or request bodies. For requests rejected before reaching a controller, route mapping may not exist; use fixed `unmatched` instead of the raw path. Production implementations must handle filter ordering, async/error dispatches, correlation IDs, and final framework status codes.

**Statements to avoid:**

~~~java
LOG.info("headers={}", allRequestHeaders);
LOG.info("authorization={}", request.getHeader("Authorization"));
LOG.info("url={}", request.getRequestURL());
LOG.info("query={}", request.getQueryString());
LOG.info("body={}", rawRequestBody);
LOG.info("authentication={}", securityContext.getAuthentication());
~~~

`Authentication.toString()`, request/response DTOs, and auto-generated `toString()` methods can contain credentials or sensitive data depending on code and libraries. Never assume they are safe.

### 10.1. Gateways and HTTP clients must follow the same policy

In systems with nginx/reverse proxies, API gateways, Spring WebClient, RestClient, Feign, OkHttp, or Apache HttpClient, verify all of these:

- Do gateway access logs record raw URIs/queries or headers?
- Does HTTP client wire/debug logging record request/response bodies?
- Are token endpoint JSON responses with access/refresh tokens captured by client logging?
- Do redirect `Location` headers carry authorization codes or sensitive queries?
- Do HTTP client exceptions include URLs, headers, response bodies, or request snapshots?
- Are auto-generated reports sent to APM/error SaaS without scrubbing?

Having `SafeHttpAuditFilter` in the app is not enough if **the gateway already logged Authorization upstream**. Even temporary DEBUG activation in production must follow security policy and include a plan to disable and inspect captured data.

## 11. OpenTelemetry: span attributes and events

Distributed tracing links requests across services using trace context. A span can hold attributes, events, status descriptions, and exception data automatically recorded by instrumentation. If any of those fields contain bearer tokens, tokens are replicated into the tracing backend.

**Insecure** example:

~~~java
Span span = Span.current();
span.setAttribute(
    "http.request.header.authorization",
    request.getHeader("Authorization")
);
span.setAttribute("user.access_token", accessToken);
span.recordException(exception);
span.setStatus(StatusCode.ERROR, exception.getMessage());
~~~

**Safer** example:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;

public final class SafeSecurityTrace {
    private SafeSecurityTrace() {}

    public static void recordInvalidToken() {
        Span span = Span.current();
        span.setAttribute("auth.validation.result", "invalid");
        span.setAttribute("auth.error.code", "invalid_token");
        span.addEvent("authentication_denied");
        span.setStatus(StatusCode.ERROR, "AUTHENTICATION_DENIED");
    }
}
~~~

The custom attributes `auth.validation.result` and `auth.error.code` in the example are **illustrative system-chosen names**, not mandatory OpenTelemetry Semantic Conventions fields.

### 11.1. Why must `recordException(ex)` be controlled?

Depending on SDK/config, `recordException` can emit an event with `exception.type`, `exception.message`, and `exception.stacktrace`. If the exception's message or cause contains a URL with a `code`, a bearer token, or a token endpoint response body, that data can be exported. Agents may auto-capture exceptions even when app code never calls this method.

For expected authentication failures, fixed error codes and statuses usually suffice for operations. When stack traces are required, use a safe debugging mechanism, sanitize at the source, restrict viewing access, and avoid pushing unchecked throwables into spans automatically.

### 11.2. `url.full` versus `http.route`

`url.full` and raw paths can contain queries or tokens in routes. For example:

~~~text
GET /oauth/callback?code=CANARY_AUTH_CODE
GET /download?access_token=CANARY_ACCESS
GET /reset/CANARY_RESET_TOKEN
~~~

In telemetry, prefer template-style `http.route` like `/oauth/callback` or `/reset/{token}` instead of raw URLs. Also **fix APIs so bearer tokens are not carried in URLs** wherever possible. Low sampling does not fix the problem: a single sampled trace containing a token can still be exported.

### 11.3. W3C Trace Context and Baggage

| Mechanism | Purpose | Must never do |
|---|---|---|
| `traceparent` | Propagate trace ID/span relationship. | Use tokens as trace IDs or user credentials. |
| `tracestate` | Propagate standard vendor trace context. | Hide access tokens/client secrets in values. |
| `baggage` | Propagate key–value metadata across services. | Put tokens, cookies, emails, or sensitive info inside. |

Baggage can ride along requests across many services and be recorded by instrumentation in unexpected places. To call another service on a user's behalf, use an access token with the **right audience** or delegated authorization/token exchange, never passing credentials in baggage.

### 11.4. Be cautious with header-capture configs

Some Java agents and HTTP instrumentation allow listing headers to record onto spans. That list must be tightly controlled and **exclude** `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, `DPoP`, and custom token headers.

Never assume an agent's current defaults remain safe across every version. Inspect **span payloads after the exporter/collector**, including attributes, events, and status descriptions.

## 12. Unified telemetry policy

A **descriptive** policy might look like this; it is **not directly loadable syntax** for Spring or the OpenTelemetry Collector:

~~~yaml
observabilitySecurityPolicy:
  default: deny_sensitive_data

  applicationLogs:
    allowFields:
      - timestamp
      - service
      - environment
      - event
      - http.method
      - http.route
      - http.status_code
      - auth.error_code
      - trace_id
      - duration_ms
    forbiddenSources:
      - raw_request_headers
      - raw_response_headers
      - raw_request_body
      - raw_response_body
      - raw_query_string
      - throwable_message
      - throwable_stacktrace

  traces:
    allowedCustomAttributes:
      - auth.validation.result
      - auth.error.code
    forbiddenAttributes:
      - http.request.header.authorization
      - http.response.header.set_cookie
      - url.query
      - token
      - exception.message
      - exception.stacktrace
    captureRawBodies: false
    captureCredentials: false

  pipeline:
    scrubBeforeExport: true
    restrictReaders: true
    retention: minimum_required
    alertOnCanaryCredentials: true
~~~

**Controls that must coexist:**

1. Applications never emit logs/spans containing tokens.
2. Agents/instrumentation do not capture sensitive headers, bodies, or exceptions.
3. Collectors scrub/drop sensitive fields before export, backed by secret detection.
4. Telemetry backends enforce RBAC, retention, encryption, and access/export audits.
5. Regression tests confirm **no tokens remain at any sink**.

Collector scrubbing is only **defense in depth**, because tokens may already reside in local log files, agent buffers, local crash dumps, or other third-party systems before the collector runs.

### 12.1. Handling raw structures when unavoidable

If a component must inspect header/JSON structures for auditing, never serialize everything and hope fuzzy regex catches secrets. Apply a **key-based and allowlist** policy:

~~~text
for each field in structuredInput:
    normalizedName = lowerCase(field.name)
    if normalizedName in sensitiveNames:
        omit or replace with "[REDACTED]"
    else if normalizedName in approvedAllowlist:
        emit validatedNonSecret(field.value)
    else:
        omit
~~~

HTTP header names are case-insensitive. Account for repeated values, nested JSON, URL-encoded queries, signed URLs, and system-specific secret names. `Authorization` should normally be **dropped entirely from telemetry**, rather than emitting a placeholder.

JWT-matching regexes can help as a final pipeline check, yet cannot reliably detect all opaque tokens, refresh tokens, custom credentials, or encoded strings.

## 13. Security testing with canary tokens

Use **searchable dummy values**, never real tokens. Inject them through potential leak vectors, then inspect logs, trace exporters, gateways, collectors, and APM.

Spring Boot Test example (adapt URLs/beans and project security):

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ExtendWith(OutputCaptureExtension.class)
class TokenRedactionTest {
    private static final String CANARY =
        "CANARY_BEARER_NEVER_LOG_6D2E3A";

    @Autowired
    MockMvc mvc;

    @Test
    void invalidBearerIsNotPrinted(CapturedOutput output) throws Exception {
        mvc.perform(get("/orders")
                .header("Authorization", "Bearer " + CANARY))
            .andExpect(status().isUnauthorized());

        assertThat(output.getAll()).doesNotContain(CANARY);
    }
}
~~~

This test only checks **output captured by Spring Boot's `OutputCaptureExtension`**, and does not automatically cover file logs, gateways, trace exporters, or SaaS APM. Never conclude the entire system is safe from this test alone.

### 13.1. Canary test matrix

| Canary injection path | Target sink to inspect | Expectation |
|---|---|---|
| `Authorization: Bearer CANARY_ACCESS` | App/gateway logs, spans, alerts | Must not contain canary |
| Mixed-case header `aUtHoRiZaTiOn` | Header scrubber | Must not contain canary |
| `Cookie: session=CANARY_COOKIE` | Request logs and capture | Must not contain canary |
| Response `Set-Cookie` with canary | Response tracing/logging | Must not contain canary |
| `?access_token=CANARY_QUERY` | Access logs, `url.full`, and APM | Must not contain canary |
| OAuth callback `?code=CANARY_CODE` | Redirect/callback logs | Must not contain canary |
| JSON `refresh_token=CANARY_REFRESH` | Token endpoint body capture | Must not contain canary |
| Exception message with canary | App logs, trace exception events, error SaaS | Must not contain canary |
| HTTP client exception with canary URL/header | Outbound logs and traces | Must not contain canary |
| Baggage with canary | Downstream spans/telemetry | Must not contain canary |
| Dummy JWT with sensitive `sub`/email | Claim logs and traces | Do not print raw JWT/sensitive claims |
| URL-encoded/JSON-escaped secret | Collectors and parsers | No secret after processing |

**Positive testing:** once credentials are protected, verify logs still contain error codes, HTTP status, service, route templates, and trace IDs for investigation. Do not erase all diagnostic visibility.

### 13.2. Inspecting actual traces

Use an in-memory span exporter in tests or a dedicated staging observability backend, then inspect:

- Span attributes.
- Span events and `exception.message`/`exception.stacktrace`.
- Status descriptions and resource attributes.
- Baggage propagation across services.
- Data after export/collector processing, not merely pre-export `Span` objects.

If using a third-party APM, verify which modes SDKs/agents have enabled and whether actual exports/copies retain canaries.

## 14. Protecting telemetry across multiple services

Typical application chain:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Browser / Client
    participant G as API Gateway
    participant O as Orders API
    participant P as Payments Client/API
    participant T as Telemetry Backend
    C->>G: Bearer access token
    G->>G: Validate/log metadata; do not log token
    G->>O: Forward request per trust policy
    O->>O: Validate token, scope, audience, tenant
    O->>P: Call service with audience-appropriate token
    P-->>O: Result or categorized error
    O-->>G: Safe response
    G-->>C: Response
    G-->>T: Credential-free metadata logs
    O-->>T: Span/event error code and route template
    P-->>T: Telemetry without raw secrets
~~~

Responsibilities:

- The gateway **never logs** bearer headers/queries, and never trusts client-supplied `X-User-Id` headers.
- Orders API validates tokens without logging JWT payloads/raw claims.
- HTTP clients never log outbound Authorization, request/response bodies, or URL queries.
- Payments API never accepts tokens meant for Orders API merely because they share an issuer; each RS checks audience.
- Collectors and observability backends process minimal data with RBAC and retention controls.

**Sampling is not redaction.** A sampled trace can still contain tokens; even at 1% sampling, recording a token remains a vulnerability.

## 15. Incident response when a token leaks into logs or traces

If a real bearer token is found in telemetry, treat it as **credential exposure**.

### 15.1. Response sequence

1. **Stop further recording:** disable dangerous header/body captures, fix exception logging/tracing, and block sensitive exports.
2. **Scope the exposure:** what token type, when issued, still valid?, which sinks received it (gateways, app logs, collectors, APM, dashboards, alerts, exports, backups).
3. **Limit abuse:** revoke tokens/sessions/grants where supported; revoke refresh tokens; rotate exposed API keys/client secrets; force re-login if needed.
4. **Investigate:** use metadata, access audits, and anomalous token reuse indicators; never paste raw tokens into tickets or other logs.
5. **Contain residual data:** lock down unnecessary access, purge/redact copies, and adjust retention per operational/legal policy.
6. **Prevent recurrence:** add canary tests, audit all agents, and update code review practices.

### 15.2. Constraints to understand

- An unexpired access JWT may continue to be accepted by locally validating RSs until `exp` without a denylist/state check; revoking a refresh token **does not automatically revoke** older access JWTs.
- Opaque tokens can be marked inactive early, though introspection caches at RSs/gateways can delay enforcement.
- Logs stored in backups or exported to SaaS cannot always be deleted immediately; evaluate specific data paths.
- A leaked token **does not mean the signing key was compromised**. Never automatically rotate JWT signing keys just because a single bearer access token leaked; key rotation requires separate evidence and policy.
- Deleting a token from logs does not prove it was not abused beforehand.

## 16. Common implementation mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| `log.error("...", ex)` on token-bearing exceptions | Stack/message contains secret | Never log unchecked throwables; fixed error codes, sanitized debug channels |
| Logging raw Authorization to compare tokens | Long-lived credential storage | Do not log; controlled HMAC fingerprint when needed |
| Regex matching only three-part JWTs | Misses opaque/custom/encoded tokens | Field/path allowlists and prevention at source |
| Masking tokens only on dashboards | Storage still retains real tokens | Scrub before export and disable app/agent capture |
| Putting bearer tokens in MDC | Secrets spill across many log lines | MDC holds only correlation metadata |
| Calling `span.recordException` indiscriminately | Exception events hold messages/stacks | Emit error-code events/statuses, audit agents |
| Using `url.full` and raw paths | OAuth codes/tokens/signed URLs in traces | Route templates, drop queries and raw secret paths |
| Passing tokens via baggage | Secrets spread across services | Proper auth headers or token exchange |
| Enabling body capture on `/token` | Leaks access/refresh tokens | Disable body capture, inspect responses |
| Logging raw `Authentication`/DTOs | Can print credentials and PII | Structured logs with safe fields |
| Using sampling instead of redaction | Sampled traces still contain secrets | Redact even at 100% sampling |
| Redaction in app only, not gateway | Headers/queries logged before app | Inspect every hop/collector/sink |
| Returning `ex.getMessage()` in `401` | Leaks tokens to callers | Static OAuth-compliant errors/challenges |
| Ignoring downstream copies | Tokens linger in alerts, exports, backups | Inventory/retention/incident response |

## 17. Practice exercises

### Exercise 1 — Fix leaky code

~~~java
try {
    tokenValidator.validate(bearer);
} catch (Exception ex) {
    log.warn("Bad JWT: " + bearer, ex);
    span.recordException(ex);
    return ResponseEntity
        .status(401)
        .body(Map.of("error", ex.getMessage()));
}
~~~

Identify the flaws:

1. `bearer` is logged directly.
2. `ex` may carry requests/tokens in its stack or message.
3. `span.recordException(ex)` may push secrets into traces.
4. `ex.getMessage()` may be returned to the client.
5. APM auto-capturing exceptions can create copies outside the logger.

**Fix:** validate tokens per profile, return `invalid_token` with a generic message, log an error code and trace ID, never log tokens or raw throwables; inspect Spring Security entry points and tracing agents as well.

### Exercise 2 — Design a test matrix

Suppose a system uses Spring Boot, OTel Java Agent, a gateway, and a third-party APM. Create distinct canaries for:

- JWT and opaque access tokens.
- Refresh tokens, ID tokens, session cookies.
- OAuth callbacks with `code` in the query.
- Upstream exceptions containing headers and request bodies.
- Span events/`exception.message`/status descriptions.
- W3C Baggage, HTTP client wire logs.
- Error responses, gateway access logs, alert notifications.
- Mixed-case and URL-encoded fields.

Inspect **every final sink**, not just the console, while keeping trace IDs, error codes, HTTP statuses, and route templates intact.

### Exercise 3 — Design a response for wrong audience

The Orders API receives a token with a valid signature but `aud=payments-api`. Write:

1. `401` with an appropriate Bearer challenge, echoing no token.
2. Fixed error body.
3. Log `auth.error_code=invalid_token`, `http.route=/orders/{id}`, and trace ID.
4. Trace event `authentication_denied`, with no JWT payload.
5. Canary test proving the token does not appear in HTTP responses, logs, spans, or APM.

### Exercise 4 — Incident response

An APM recorded real refresh tokens inside exception messages for several hours. Write a playbook: stop capture, locate copies, revoke tokens/sessions, check for reuse, restrict APM access, handle retention/backups, and add regression tests. Never send raw refresh tokens in incident tickets.

## 18. Implementation checklist

- [ ] Classify access/refresh/ID tokens, authorization codes, session cookies, client secrets, DPoP proofs, and PKCE verifiers as sensitive data.
- [ ] App never logs raw Authorization, Cookie, Set-Cookie, token bodies, or secret-bearing queries.
- [ ] Auth exceptions use fixed error codes; never embed raw requests/headers/bodies into messages/causes.
- [ ] Spring Security entry points and Spring MVC exception handlers never return raw exceptions/tokens.
- [ ] Gateways, reverse proxies, HTTP clients, and debug logging never capture sensitive headers/bodies.
- [ ] OpenTelemetry spans/events/statuses contain no tokens, raw URLs/queries, unverified exception messages/stacks, or sensitive baggage.
- [ ] Logging schema uses an allowlist of metadata: service, route template, HTTP status, error code, and trace ID.
- [ ] If fingerprints are needed, use a dedicated HMAC/audit key with clear access controls and retention.
- [ ] Collectors scrub/drop as defense in depth; storage enforces RBAC, encryption, retention, and auditing.
- [ ] Canary tests run across app logs, gateways, exporters, APM, and alert sinks.
- [ ] RS validates JWT/opaque issuer, audience, expiry, scope, state, and permissions independently of telemetry.
- [ ] Procedures exist to revoke/rotate credentials and handle replicas when leaks are detected.
- [ ] Sampling and dashboard masking are never treated as complete redaction.
- [ ] When dependencies fail, the system fails closed securely while providing error codes/trace IDs for diagnosis.

**Remember:** a bearer token is a **reusable secret**, not debug data. The best defense is **not collecting tokens at the source**. When logs/traces are needed, use **error codes, route templates, HTTP statuses, and trace IDs**—never bearer headers, raw URLs/bodies, exception messages, or unchecked stack traces. Redaction succeeds only when tokens stay out of **apps, gateways, spans, collectors, APM, and exports**.

### Reference standards

- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer semantics and Bearer challenges (`invalid_token`, `insufficient_scope`).
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token protection and abuse mitigation.
- **RFC 7519 — JSON Web Token (JWT):** claims and data exposure considerations.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque access token state.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens.
- **OpenID Connect Core 1.0:** ID tokens, authorization codes, and authentication.
- **OWASP Logging Cheat Sheet:** what not to log, sanitization, and log protection.
- **OWASP Secrets Management Cheat Sheet:** managing and protecting secrets.
- **OpenTelemetry Documentation / Semantic Conventions:** HTTP attributes, span events, exception telemetry, and instrumentation.
- **W3C Trace Context and W3C Baggage:** context propagation across services.
- **Spring Security OAuth2 Resource Server / Spring Boot Actuator:** bearer authentication, Micrometer observation, and telemetry.
