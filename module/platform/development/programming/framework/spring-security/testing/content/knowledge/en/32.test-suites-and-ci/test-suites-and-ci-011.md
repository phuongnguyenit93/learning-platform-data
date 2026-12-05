# Collecting Diagnostic Logs with Token, Cookie, and Credential Redaction

When a Spring Security test fails in CI, engineers naturally want as much context as possible: requests, responses, filters, exceptions, JWT claims, and session state. Yet a seemingly harmless statement like `log.debug("headers={}", requestHeaders)` can write **Bearer access tokens, refresh tokens, session cookies, API keys, or passwords** into the console, log files, JUnit XML reports, or artifacts stored far longer than the test environment itself.

This lesson belongs to the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module. The module verifies authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive stacks; learners use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, simulated JWT/OAuth2/OIDC, and allow/deny cases. This topic focuses on **collecting diagnostic logs sufficient to debug failing tests without disclosing tokens, cookies, or credentials**.

> **Core principle:** The safest approach is **never putting secrets into log events in the first place**. Log only approved fields (an allowlist). Regex masking/redaction, CI "mask secrets" features, and log access controls are defense-in-depth layers; never rely on them as the sole protection mechanism.

## 1. Why are test logs also a security boundary?

On a developer workstation, logs look like ephemeral text. In CI, that exact same data can travel through:

```mermaid
flowchart TD
    T["JUnit / MockMvc / WebTestClient"] --> L["SLF4J / Logback / console"]
    L --> C["CI job logs"]
    L --> X["JUnit XML / test reports"]
    L --> F["File logs / archived artifacts"]
    C --> U["Build viewers"]
    X --> U
    F --> U
    C --> M["Search / monitoring / log shipping"]
    M --> R["Retention and backups"]
```

A token printed to stdout can end up stored in **multiple places** even after the team deletes a line from the CI screen. Tests often run in parallel, get rerun, and may execute on pull requests from less trusted environments.

Primary risks:

- **Token replay:** an exposed Bearer token can be replayed until expiration or revocation, depending on the mechanism.
- **Session hijacking:** a session cookie or `Set-Cookie` carrying a session ID enables impersonation.
- **Credential disclosure:** `Authorization: Basic ...`, API keys, OAuth2 client secrets, passwords, and OTPs can be reused.
- **Identity and sensitive data exposure:** JWT claims, emails, phone numbers, addresses, tenant IDs, and business payloads.
- **Secret sprawl:** an assertion failure dumping the whole request can push tokens into test reports, issue trackers, and chatbots unexpectedly.
- **Skewed debugging:** logs containing intact tokens encourage copying real credentials to reproduce bugs instead of constructing safe test data.

Even tokens created specifically for tests must be governed. They may point at a sandbox IdP or real resources in an integration environment; there is no guarantee every credential suffixed with `-test` is harmless.

## 2. Classify data before enabling logging

Set an explicit policy for each data category. Never decide based on a hunch that "it only runs in tests so we can log everything".

| Data | Example | Default policy |
|---|---|---|
| Access token / refresh token | `Bearer eyJ...`, opaque token | **Never log values** |
| OIDC ID token | JWT containing user identity | **Never log values or raw claims** |
| Authorization header | `Bearer ...`, `Basic ...` | Never log value; may log mechanism type only if needed |
| Request cookie | `Cookie: SESSION=...` | Never log value |
| Response cookie | `Set-Cookie: SESSION=...; HttpOnly` | Never log value; verify attributes via dedicated assertions |
| API key | `X-Api-Key`, `api_key`, query secret | Never log value |
| Password, OTP, recovery code | Form/JSON body, query | Never log value |
| OAuth2 authorization code | Callback `?code=...` | Never log value |
| OAuth2 client secret | Token endpoint body/Basic auth | Never log value |
| PKCE `code_verifier` | Token request | Never log value |
| CSRF token / anti-forgery secret | Header/form/cookie | Never log value |
| Session ID / JSESSIONID | Cookie, URL rewriting | Never log value |
| Raw JWT claims | `sub`, `email`, `aud`, custom claims | Log minimal fields only after dedicated review |
| Request body | JSON/form/GraphQL | Do not log by default; test separately if diagnostic payload needed |
| Query string | `?token=...&code=...` | Never log raw string |
| Raw path | `/users/alice@example.com` | Prefer route template, not path containing concrete values |
| HTTP method | `GET`, `POST` | Safe to log after format validation |
| Route template | `/api/orders/{id}` | Safe to log |
| HTTP status | `200`, `401`, `403` | Safe to log |
| Duration | `duration_ms=23` | Safe to log |
| Server-issued request/correlation ID | Secret-free UUID | Safe to log |
| Error category | `BAD_CREDENTIALS`, `ACCESS_DENIED` | Safe to log |
| Classified exception type | `BadCredentialsException` | Safe to log if policy permits |
| Raw exception message / stack trace | May contain URI/token/header | Do not log by default on credential paths |

**Caution:** The `Authorization` header may carry Base64-encoded Basic credentials. Base64 is **not encryption**; log neither the encoded string nor the decoded value. An `HttpOnly` cookie stops browser JavaScript access, yet does **not** make cookie values safe to write into server logs.

## 3. Allowlist instead of "log everything then mask strings"

Two strategies:

**Weak strategy:**

```java
// DO NOT USE: passing the raw request into logs before masking.
log.debug("request={}", request);
log.debug("headers={}", request.getHeaderNames());
log.debug("auth={}",
        request.getHeader("Authorization"));
```

Logging header names alone rarely leaks values, whereas logging the request object, all headers, body, or `Authorization` can expose credentials. A downstream layout/appender or formatter may persist the data before regex masking finishes.

**Preferred strategy:**

```java
log.info(
    "security_http method={} route={} status={} request_id={} duration_ms={}",
    safeMethod,
    safeRouteTemplate,
    responseStatus,
    safeRequestId,
    elapsedMillis);
```

Values are **constructed or validated** from safe sources. Never pass `HttpServletRequest`, `ServerWebExchange`, `Authentication`, `Jwt`, `HttpHeaders`, `Cookie[]`, or DTOs holding secrets into a logger.

An allowlist JSON log record:

```json
{
  "event": "security_http",
  "method": "GET",
  "route": "/api/reports/{id}",
  "status": 403,
  "outcome": "ACCESS_DENIED",
  "requestId": "ea68c5fe-c956-4517-9897-4627e8e03c43",
  "durationMs": 19
}
```

This record answers "which request, which endpoint, how it was rejected, and how long it took" without containing an access token or session cookie.

### 3.1. Do not assume all metadata fields are safe

- `request.getRequestURI()` may contain emails, path-embedded access codes, usernames, or sensitive identifiers.
- `request.getQueryString()` may contain `code`, `state`, `access_token`, `password`, or `client_secret`.
- Client-supplied `X-Correlation-ID` may be huge, contain newlines/control characters, or intentionally embed a token.
- `exception.getMessage()` may echo the raw request target, username, or credential contents from third-party libraries.
- `authentication.getPrincipal()` may be a full JWT/OIDC object carrying personal information.
- Uncontrolled MDC may carry data from another request or client-supplied values.

Therefore, log only a **server-generated request ID** or a correlation ID validated for format and length. If preserving a client ID is unnecessary, generate a fresh UUID and echo it in `X-Request-ID`.

## 4. Separating diagnostics, audit, and credential protection

There are three distinct needs:

| Purpose | Example | Required data |
|---|---|---|
| **Diagnostic logging** | Test unexpectedly returns `401` | Route template, status, error category, request ID, duration |
| **Security audit** | Who attempted an unauthorized action | Verified subject or minimal internal ID, action, resource class/ID per policy, outcome |
| **Incident investigation** | Investigating an attack or system incident | Provenance-tracked events, access controls, retention, and minimal policy-approved data |

Never log an intact JWT to audit logs just to debug JWT validation. Nor should an audit record trust a client-supplied `X-User-Id` header in place of the authenticated identity.

To distinguish `AUTHENTICATION_FAILED` from `AUTHORIZATION_DENIED`, log:

```text
security_auth event=authentication_failed mechanism=bearer reason=invalid_token request_id=...
security_auth event=authorization_denied mechanism=bearer rule=reports.read request_id=...
```

`reason=invalid_token` is an application-defined classification code; **never** use raw `OAuth2Error.getDescription()`, parser errors containing tokens, or unvetted exception messages as the reason. Avoid returning overly detailed authentication failure internals in client responses so you do not create an attack oracle.

## 5. Designing a standard log schema for the suite

A safe HTTP/test-level schema:

```text
event_type
service
environment
request_id
trace_id
http_method
route_template
http_status
outcome_code
auth_mechanism
duration_ms
test_case_id          (tests only)
```

Conventions:

- `service` is a configuration-managed service name, not an arbitrary header value.
- `test_case_id` is a fixed test identifier, not a raw display name carrying secret data.
- `auth_mechanism` is only `none`, `basic`, `bearer`, `form`, `oidc`, etc. when reliably determined by the system; no tokens attached.
- `trace_id` is generated by the tracing system or validated.
- `outcome_code` comes from an enum/allowlist, never an exception message.
- `route_template` is `/api/reports/{id}`, not the raw URL.
- `duration_ms` is measured via a monotonic clock (`System.nanoTime()`), not by subtracting two UTC wall timestamps that can jump.

**Avoid logging usernames/emails by default.** If auditing requires an actor ID, take it strictly post-authentication from a trusted source under separate access controls and retention; unsalted hashing does not always protect identity, especially over small value sets.

## 6. Servlet: a safe logging filter using allowlisted data

The following example designs a diagnostic filter for Spring MVC. It **never accesses `Authorization`, `Cookie`, or the request body**, never reads the raw query string, never logs exception messages, and uses a server-generated UUID.

```java
public final class SafeHttpDiagnosticFilter
        extends OncePerRequestFilter {

    private static final Logger log =
        LoggerFactory.getLogger(
            SafeHttpDiagnosticFilter.class);

    private static final Set<String> METHODS = Set.of(
        "GET", "POST", "PUT",
        "PATCH", "DELETE", "HEAD", "OPTIONS");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        long startedNanos = System.nanoTime();

        // Return non-secret request ID to the client for log lookup.
        response.setHeader("X-Request-ID", requestId);

        String outcome = "completed";

        try (MDC.MDCCloseable ignored =
                MDC.putCloseable("requestId", requestId)) {
            try {
                chain.doFilter(request, response);
            } catch (ServletException | IOException
                    | RuntimeException failure) {
                // Never log failure.getMessage() or raw stacktrace.
                outcome = "unhandled_exception";
                throw failure;
            } finally {
                String method = METHODS.contains(
                        request.getMethod())
                    ? request.getMethod()
                    : "OTHER";

                Object routeAttribute = request.getAttribute(
                    HandlerMapping
                        .BEST_MATCHING_PATTERN_ATTRIBUTE);

                String route = routeAttribute instanceof String
                    ? (String) routeAttribute
                    : "not_routed";

                // If an exception was not mapped yet, status here
                // may not be the final HTTP status.
                String status = "unhandled_exception"
                        .equals(outcome)
                    ? "unresolved"
                    : Integer.toString(response.getStatus());

                long durationMs =
                    TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startedNanos);

                log.info(
                    "security_http method={} route={} status={} request_id={} outcome={} duration_ms={}",
                    method, route, status,
                    requestId, outcome, durationMs);
            }
        }
    }
}
```

Typical imports:

```java
import java.io.IOException;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;
```

**What the example guarantees:** The filter emits a record built strictly from allowlisted metadata without reading raw credentials. Whether a logger in another component records credentials is **not guaranteed** by this filter alone.

**Limitations to understand:**

- When Spring Security denies a request before Spring MVC `HandlerMapping`, `BEST_MATCHING_PATTERN_ATTRIBUTE` may not exist yet. `not_routed` is a safe fallback; **do not** substitute `request.getRequestURI()` without evaluating sensitive data exposure.
- An unmapped exception may leave the final response status to be set by the container **after the filter exits**; log `unresolved` instead of mistakenly logging `200`.
- If Servlet starts async processing and the response has not committed yet, the initial dispatch log does not reflect the final outcome. To log final responses, use proper async lifecycle/observation integration and test async dispatches.
- The Servlet thread's MDC is cleared after `try-with-resources`. Do not assume MDC automatically follows `@Async`, thread pools, or Reactor context.
- `X-Request-ID` is not a session or credential; never use it as a basis for authorization.

### 6.1. Registering once without breaking SecurityFilterChain

One option is registering the filter at the Servlet container boundary:

```java
@Configuration(proxyBeanMethods = false)
class SafeDiagnosticConfiguration {

    @Bean
    FilterRegistrationBean<SafeHttpDiagnosticFilter>
            safeDiagnosticRegistration() {

        FilterRegistrationBean<SafeHttpDiagnosticFilter>
                registration =
                    new FilterRegistrationBean<>();

        registration.setFilter(
            new SafeHttpDiagnosticFilter());

        registration.setOrder(
            Ordered.HIGHEST_PRECEDENCE + 10);

        return registration;
    }
}
```

Imports:

```java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
```

This registers a **Servlet filter**, distinct from adding a filter inside `SecurityFilterChain`. Do not simultaneously annotate with `@Component` auto-registration and call `.addFilterBefore(...)`/`.addFilterAfter(...)` for the same filter without checking registration mechanics; a filter running twice produces duplicate logs or wrong ordering.

In setups with multiple dispatches (REQUEST/ASYNC/ERROR), decide explicitly whether you want one log per dispatch or one log for the final request, and write tests accordingly. This experimental logger is a **diagnostic example**; it should not replace standard observability/HTTP server metrics if your project already has proper tooling.

### 6.2. Why not read headers and mask them yourself?

Unsafe pattern:

```java
// DO NOT USE:
log.debug("Authorization = {}",
    request.getHeader("Authorization"));

log.debug("Cookie = {}",
    request.getHeader("Cookie"));
```

Even if a layout regex masks tokens at the end of the pipeline, the raw secret is already inside the log event/argument array and can be emitted by another appender. **Never constructing log events with secrets** is a far stronger defense.

## 7. Testing the Servlet filter with MockMvc and canary secrets

We need a test that deliberately sends **credential-shaped dummy values** with distinctive markers and then verifies log output does not contain them. Never use real production tokens to test redaction.

The example assumes a Spring MVC app with `/api/private` requiring a Bearer JWT, a production decoder that rejects invalid tokens, and `SafeHttpDiagnosticFilter` registered.

```java
@SpringBootTest
@AutoConfigureMockMvc
@ExtendWith(OutputCaptureExtension.class)
class SafeDiagnosticsIT {

    @Autowired
    MockMvc mockMvc;

    @Test
    void invalidBearerAndCookieNeverAppearInConsole(
            CapturedOutput output) throws Exception {

        String bearerCanary =
            "SENSITIVE_BEARER_CANARY_0c12a7";
        String cookieCanary =
            "SENSITIVE_SESSION_CANARY_29b7d1";
        String apiKeyCanary =
            "SENSITIVE_APIKEY_CANARY_58d9e0";

        mockMvc.perform(get("/api/private")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + bearerCanary)
                .header(HttpHeaders.COOKIE,
                    "SESSION=" + cookieCanary)
                .header("X-Api-Key", apiKeyCanary))
            .andExpect(status().isUnauthorized())
            .andExpect(header().exists(
                "X-Request-ID"));

        String logs = output.getAll();

        assertThat(logs)
            .contains("security_http")
            .doesNotContain(
                bearerCanary,
                cookieCanary,
                apiKeyCanary);
    }
}
```

Key imports:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;
```

**Meaning:** The test sends three non-secret strings in leak-prone locations, checks the `401` response, and checks that logs captured by `OutputCaptureExtension` do not contain them. This checks **the captured output stream in the test environment**; it does not by itself prove every appender/file/remote sink is safe.

To make the test genuinely verify filter/policy behavior:

1. Include a positive case with valid test credentials receiving the expected status, catching misconfigurations that reject every request.
2. Run loggers at a level matching CI rather than turning off all logging just to make redaction tests pass.
3. Ensure requests traverse the real `SecurityFilterChain`; do not use `.with(jwt())` in a case meant to exercise the JWT decoder.
4. Do not call `.andDo(print())` or print the raw `MvcResult`, which dumps headers/cookies to the console **before redaction assertions**.
5. If application logs go to a dedicated file or a Logback appender other than stdout/stderr, verify that sink appropriately; `CapturedOutput` covers only output captured by the extension.
6. Do not run unisolated global stdout capture tests concurrently with other tests in the same JVM where output can mix.

### 7.1. Testing authorization works while logs leak nothing

A suite should cover all three groups:

| Case | Request | HTTP assertion | Log assertion |
|---|---|---|---|
| A | Missing Bearer | `401` | Has request ID/status; no cookie |
| B | Invalid Bearer | `401` | No raw token or raw parser message |
| C | Valid Bearer lacking scope | `403` | Has denial event type; no access token |
| D | Valid Bearer with scope | `200` | Only allowlisted metadata |
| E | Invalid session cookie | Unauthorized per policy | No raw cookie |
| F | Failed OAuth2 login callback | Login fail | No raw `code`, `state`, or ID token |
| G | Request with password in JSON | Rejected or handled per contract | Never prints request body/password |
| H | Response issues `Set-Cookie` | Status per contract | Logs contain no session ID |

A `doesNotContain("Bearer")` check can cause false positives because logs may legitimately record lowercase **mechanism names** like `mechanism=bearer`. To test real leaks, prefer unique canary values and their encoded forms, and inspect all relevant sinks.

## 8. `CapturedOutput`, `ListAppender`, and what each piece of evidence means

There are multiple ways to collect logs in tests:

| Tool | Scope | Risk |
|---|---|---|
| Spring Boot Test `OutputCaptureExtension` | Captured stdout/stderr | Does not automatically cover every appender or log shipping |
| Logback `ListAppender` | Events from a specific logger | Does not cover other loggers/frameworks; events may still hold arguments/raw throwables |
| In-memory fake audit sink | App-generated audit events | Covers only the injected audit port |
| Test file appender | Log files with configured layout/encoder | Requires cleanup and file/artifact protection |
| E2E CI artifact inspection | Real files/test reports post-job | Catches multi-layer leaks, yet avoid saving/copying real secrets |

You can use `ListAppender<ILoggingEvent>` to assert a component **never passes credentials into a log event**:

```java
Logger logger = (Logger) LoggerFactory
        .getLogger(SafeHttpDiagnosticFilter.class);

ListAppender<ILoggingEvent> appender =
        new ListAppender<>();
appender.start();
logger.addAppender(appender);

try {
    // Call MockMvc with test secret canaries.
    // Read captured events:
    List<String> messages = appender.list.stream()
        .map(ILoggingEvent::getFormattedMessage)
        .toList();

    assertThat(messages)
        .allSatisfy(message ->
            assertThat(message)
                .doesNotContain("SENSITIVE_BEARER_CANARY"));
} finally {
    logger.detachAppender(appender);
    appender.stop();
}
```

This is a **helper test snippet**; `Logger` is `ch.qos.logback.classic.Logger`, and `ListAppender` and `ILoggingEvent` are Logback APIs. Requires `logback-classic` on the test classpath. Never use this with another SLF4J provider where the cast is incompatible.

Reading `getFormattedMessage()` alone does not cover every leak path: an event can still hold `getArgumentArray()`, throwable proxies, MDC, and markers/key-value pairs with sensitive data, or another appender may receive the raw event. When the goal is ensuring no credentials enter the logger, **inspect event fields** and prefer code that builds records strictly from an allowlist.

Never leave a temporary root logger appender shared across parallel tests where it collects events from other tests; when capturing root logs, isolate the JVM/suite or serialize execution.

## 9. Reactive WebFlux: logging in a `WebFilter` without exposing Reactor context

In WebFlux, requests pass through `SecurityWebFilterChain` and identity lives in the Reactor Context. Never use `SecurityContextHolder.getContext()` on a processing thread to infer a Reactive request's user, and never log the whole `ServerWebExchange`.

An illustrative allowlist-logging `WebFilter`:

```java
@Component
public final class SafeReactiveDiagnosticWebFilter
        implements WebFilter {

    private static final Logger log =
        LoggerFactory.getLogger(
            SafeReactiveDiagnosticWebFilter.class);

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        String requestId = UUID.randomUUID().toString();
        long startedNanos = System.nanoTime();

        exchange.getResponse()
            .getHeaders()
            .set("X-Request-ID", requestId);

        return chain.filter(exchange)
            .doFinally(signal -> {
                Object pattern = exchange.getAttribute(
                    HandlerMapping
                        .BEST_MATCHING_PATTERN_ATTRIBUTE);

                String route = pattern instanceof String
                    ? (String) pattern
                    : "not_routed";

                HttpStatusCode status =
                    exchange.getResponse().getStatusCode();

                String statusText = status == null
                    ? "unresolved"
                    : Integer.toString(status.value());

                long durationMs =
                    TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startedNanos);

                log.info(
                    "security_http method={} route={} status={} request_id={} signal={} duration_ms={}",
                    exchange.getRequest()
                        .getMethod().name(),
                    route,
                    statusText,
                    requestId,
                    signal.name(),
                    durationMs);
            });
    }
}
```

Imports:

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.HandlerMapping;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
```

The example intentionally **never accesses raw Authorization, Cookie, body, query, or JWT claims**. `doFinally` runs when the subscription completes, errors, or cancels, which is helpful for diagnosing Reactive signals.

**Important limitations:**

- An error handler outside this `WebFilter` may update the HTTP status **after** the error signal, so status here can occasionally be `unresolved` or an intermediate state. To log final status reliably, use properly ordered observation/error-handler integration.
- For infinite streams/SSE, `doFinally` runs only when the stream terminates/cancels; do not treat the terminal log as "initial response headers sent".
- Reactor `Context` is not identical to the current thread's SLF4J MDC. If trace IDs must appear across operators, use properly configured context propagation rather than manually copying principals/JWTs into MDC.
- Spring WebFlux `WebFilter` beans are auto-registered; do not also add the same filter to a separate chain without checking ordering and duplicate registration.
- `getMethod().name()` returns an HTTP method value, though if the environment receives unusual methods, normalize against an allowlist like Servlet when strict compliance logging is required.

### 9.1. `WebTestClient` checking logs and responses across two boundaries

With a WebFlux app running on a random port:

```java
@SpringBootTest(
    webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
@ExtendWith(OutputCaptureExtension.class)
class ReactiveSafeDiagnosticsIT {

    @LocalServerPort
    int port;

    @Test
    void invalidTokenIsRejectedWithoutLeaking(
            CapturedOutput output) {

        String canary =
            "SENSITIVE_REACTIVE_BEARER_447a9e";

        WebTestClient client =
            WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .responseTimeout(Duration.ofSeconds(3))
                .build();

        client.get()
            .uri("/api/private")
            .headers(headers ->
                headers.setBearerAuth(canary))
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader().exists("X-Request-ID");

        assertThat(output.getAll())
            .contains("security_http")
            .doesNotContain(canary);
    }
}
```

`WebTestClient.bindToServer()` sends real HTTP to the app. Calling `.mutateWith(mockJwt())` on a context-bound client injects a JWT object into the test server to check authorization; it does **not** test the decoder receiving tokens over the network. To verify real signature/issuer/audience checks, send a test-key-signed Bearer JWT via the header and keep the application's real decoder/validators.

## 10. Authentication errors: log error codes, not credentials

A leak-prone pattern:

```java
// DO NOT USE:
catch (AuthenticationException ex) {
    log.warn("Authentication failed: {}",
        ex.getMessage(), ex);
}
```

`ex.getMessage()` and exception causes/stack traces can carry raw URIs or credentials if thrown by an uncontrolled library. Replace with an **explicitly classified** error code:

```java
enum AuthOutcome {
    BAD_CREDENTIALS,
    TOKEN_EXPIRED,
    INVALID_TOKEN,
    ACCESS_DENIED,
    INTERNAL_AUTH_ERROR
}

AuthOutcome classify(AuthenticationException ex) {
    if (ex instanceof BadCredentialsException) {
        return AuthOutcome.BAD_CREDENTIALS;
    }

    if (ex instanceof CredentialsExpiredException) {
        return AuthOutcome.TOKEN_EXPIRED;
    }

    return AuthOutcome.INVALID_TOKEN;
}
```

In a Servlet failure handler, log:

```java
AuthOutcome result = classify(exception);

log.warn(
    "security_auth result={} request_id={}",
    result.name(), safeRequestId);
```

To distinguish exact signature/issuer/audience failures, include them in the taxonomy **only when the decoder/validator emits reliable signals**, rather than parsing exception messages with brittle regexes. Internal errors unrelated to authentication failure may need separate audit/incident handling; avoid collapsing everything into `BAD_CREDENTIALS`.

**Never log directly:**

```java
log.warn("failed auth={}", authentication);
log.warn("jwt={}", jwt.getTokenValue());
log.warn("claims={}", jwt.getClaims());
log.warn("details={}", exception.getMessage());
```

`Authentication` often contains credentials or principal details; `Jwt` contains raw tokens and claims. When diagnosing missing scopes, log the **rule identifier** and outcome rather than dumping full authorities/claims if they may hold sensitive information.

## 11. OAuth2/OIDC: where secrets commonly appear outside the Authorization header

In OAuth2/OIDC integration tests, sensitive data is not confined to Bearer headers.

| Boundary | Leak-prone fields | Safe diagnostic approach |
|---|---|---|
| Redirect to authorization endpoint | `state`, `nonce`, `code_challenge`, `redirect_uri` | Log `registrationId`, flow step, and request ID; never log full `Location` |
| OIDC/OAuth2 callback | `code`, `state`, `session` | Log callback matched/failed and reason code |
| Token endpoint | `client_secret`, `code_verifier`, authorization code | Log grant type/HTTP outcome, never body/Basic auth |
| ID token validation | ID token, `sub`, email, profile claims | Log validator category and outcome |
| JWT Resource Server | Raw Bearer/JWT, scope, audience | Log status and error code/required rule |
| Refresh token exchange | Refresh token and new token response | Log token refresh attempted/succeeded/failed |
| Logout | Session cookie, ID token hint, logout token | Log logout type and outcome, never raw URL/body |
| Test IdP/HTTP stub | `RecordedRequest` holding raw credentials | Never print full `RecordedRequest`; assert directly in memory |

An especially dangerous example:

```java
// CAN EXPOSE code and state in the query string.
log.debug("redirect={}",
    mvcResult.getResponse().getRedirectedUrl());
```

In tests verifying callbacks/redirects, parse the response **in memory**, assert required fields, and never print the full URL. Instead of logging the full `Location`, log `redirect_uri_matches_config=true` or `flow_step=authorization_redirect`.

`state` and `nonce` serve different purposes than access tokens, yet remain authentication-transaction data that must stay confidential under many threat models. Do not drop them into diagnostic logs out of habit.

## 12. URLs, payloads, cookies, and framework errors

Leak sources extend beyond the application's own loggers:

### 12.1. `MockMvcResultHandlers.print()` and assertion failures

```java
// Easily dumps request/response headers, cookies, and body into CI logs.
mockMvc.perform(get("/api/private")
        .header("Authorization", "Bearer " + token))
    .andDo(print());
```

Use `andExpect(...)` and log allowlisted metadata instead of `print()` in shared suites. If you must inspect one specific request, run locally with dummy credentials, restrict console access, and remove the dump before committing.

### 12.2. `WebTestClient` exchange details

`WebTestClient` can print diagnostics when HTTP/body assertions fail. Never print the raw `ExchangeResult`, `requestHeaders`, `responseHeaders`, or response body if cookies, tokens, or PII are present. Avoid adding `consumeWith(result -> log.debug("{}", result))`.

For APIs returning `Set-Cookie`, verify attributes like `HttpOnly`, `Secure`, and `SameSite` via contract assertions; never log the cookie value to prove the cookie exists.

### 12.3. HTTP wiretap and request-logging middleware

HTTP client/server logging middleware, Reactor Netty wiretap, header-dumping filters, proxy access logs, or HTTP traces/HARs can capture sensitive info:

- Netty/wiretap in HEX/byte/text mode can expose raw HTTP headers/bodies.
- Request logging with `includeHeaders`/`includePayload` enabled can capture secrets in headers/forms/JSON.
- Server access logs can record request lines **including query strings**; OAuth2 callbacks carry `code` and `state`.
- Reverse proxies/API gateways/load balancers may log `Authorization`, cookies, or queries per their config.
- Exception handlers may log raw URIs or `Throwable`s built with embedded secrets.

Never enable raw traffic dumps on shared CI just to debug a `401` test. If forced to capture on an isolated machine, use **dummy secrets, short retention, and narrow access**, deleting artifacts immediately after analysis per procedure.

### 12.4. Never log the `SecurityContext` object

```java
// DO NOT USE:
log.debug("context={}",
    SecurityContextHolder.getContext());
```

The context can hold principals/credentials and authentication source details. In Reactive, `ReactiveSecurityContextHolder.getContext()` is a subscription-bound publisher; logging full contexts or JWTs into MDC also risks cross-thread leaks if propagation is misconfigured.

## 13. Layout-level masking/redaction: supplementary defense only

Regexes or redacting encoders at the logging sink can mask unwanted values. However, recognize their limits:

- Headers may vary in casing, have unusual whitespace, or span multiple lines.
- Credentials can appear in query strings, JSON-escaped, URL-encoded, Base64, or binary/hex dumps.
- Copies of data may already have reached another appender or exporter **before masking**.
- Stack traces, MDC, structured key-value pairs, or nested objects can bypass regex filters that only inspect the message string.
- A new logger or library upgrade may change formatting away from what the regex expects.
- CI secret masking usually matches only pre-configured literal strings; dynamic tokens, split/encoded tokens, and newly generated credentials are not guaranteed to be masked.

A protection checklist should cover:

```text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
X-Api-Key
X-Auth-Token
password, passwd, secret
access_token, refresh_token, id_token
client_secret, authorization_code
code_verifier, csrf_token
JSESSIONID, SESSION, session_id
```

This is a **checklist of items to locate and exclude at the log source**, not a promise that a regex matching those names covers every case. Prioritize emitting only approved fields, then add canary detection checks at the sinks.

### 13.1. Avoid inventing unsafe token "fingerprints"

Do not log the last four characters of an access token to distinguish requests; do not log an unsalted SHA-256 hash of a secret and assume it is anonymous. Low-entropy or unprotected codes can be dictionary-guessed.

If the organization requires correlating tokens in audit logs, build a dedicated design using **keyed HMAC, key rotation, restricted access, and privacy review**; for routine Spring Security tests, `requestId`, `traceId`, `clientRegistrationId`, or `eventId` suffice for diagnostics without touching tokens.

## 14. Testing redaction with multiple canaries and multiple paths

A good canary must:

- Have zero validity outside tests.
- Carry an unmistakable prefix, e.g., `SENSITIVE_COOKIE_CANARY_...`.
- Not resemble real user data.
- Be placed in **every risky slot**: cookies, Authorization, queries, bodies, OAuth2 callbacks, responses.
- Have a unique ID per case or fixture to avoid confusing output from another test.

Suggested matrix:

| ID | Dummy input | Possible leak location | Check result |
|---|---|---|---|
| L01 | `Authorization: Bearer CANARY_A` | Servlet/Reactive log, JWT exception | No CANARY_A |
| L02 | `Authorization: Basic CANARY_B` | HTTP Basic filter/logger | No CANARY_B |
| L03 | `Cookie: SESSION=CANARY_C` | Request logging/access log | No CANARY_C |
| L04 | `Set-Cookie: SESSION=CANARY_D` | Response logging/test failure | No CANARY_D |
| L05 | `X-Api-Key: CANARY_E` | Custom filter/provider | No CANARY_E |
| L06 | Form `password=CANARY_F` | Request body/logger | No CANARY_F |
| L07 | JSON `"password":"CANARY_G"` | Body dump/exception | No CANARY_G |
| L08 | `?code=CANARY_H&state=...` | Access log/redirect print | No CANARY_H |
| L09 | OAuth2 `client_secret=CANARY_I` | Token endpoint wiretap | No CANARY_I |
| L10 | Raw JWT `CANARY_J` | Decoder failure | No CANARY_J |
| L11 | Raw ID token `CANARY_K` | OIDC login failure | No CANARY_K |
| L12 | `X-Request-ID` header containing control chars | MDC/log injection | Server issues clean ID; raw not logged |
| L13 | Path containing email/secret | Raw request target | Logs route template, not raw path |
| L14 | URL-encoded token | Access log/query formatter | Logs neither raw nor decoded value |
| L15 | Password appearing in exception message | Exception logger | Logs error category only |
| L16 | Valid request gets `200` | Business/service logs | Leaks no credentials even on success |
| L17 | Auth failure `401` | Error logs | Leaks no raw token/cookie |
| L18 | Access denied `403` | Authorization logs | Leaks no claims or secrets |
| L19 | Reactive pipeline switches schedulers | MDC/log context | Does not mix another request's data |
| L20 | Failing test produces JUnit XML artifact | Test reports | Contains zero canaries |

**Never test only the success path.** Leaks commonly appear on JWT/OIDC parse errors, exception messages, or test assertion failures where developers tend to turn on DEBUG.

### 14.1. A test finding no canary is insufficient if nothing was logged

A test seeing no canary simply because **nothing was logged** will also pass. Therefore add a positive control:

```java
assertThat(output.getAll())
    .contains("security_http");

assertThat(output.getAll())
    .doesNotContain(bearerCanary);
```

With Logback `ListAppender`, assert the event exists on the target logger with valid `status` and `request_id` fields, and carries no raw secrets in message/arguments/MDC. In addition, inspect other sinks enabled in CI.

## 15. Checking leaks in CI artifacts, not just console output

A pipeline typically generates:

```text
build/test-results/test/*.xml
build/reports/tests/test/...
build/logs/...
artifacts/
screenshots/
network-captures/
```

These are **illustrative paths** (not a requirement to create or scan files in STEP 4). Sensitive data can appear in:

- `<system-out>` / `<system-err>` in JUnit XML.
- Stack traces in failure reports when assertions print bodies/headers.
- Gradle/Maven HTML reports.
- Browser screenshots/HTML snapshots containing session tokens in the DOM/URL.
- HAR/network captures containing Cookie/Authorization.
- Serialized HTTP stub recorded requests uploaded as artifacts.
- Console logs from test containers, proxies, or identity servers.
- Log files uploaded by overly broad globs.

**Sound CI workflow:**

1. Before building, inventory every log sink and artifact produced.
2. On safe test fixtures, inject canaries into every credential source requiring protection.
3. Run success and failure cases at the expected CI log level.
4. Check stdout, JUnit XML, HTML reports, log files, and uploadable artifacts **before publishing**.
5. If a canary is found, treat it as a security regression; fix at the log source and add a regression test.
6. Upload only vetted diagnostic files; never upload entire environment directories or raw network dumps.
7. Apply short retention, least-privilege view/download permissions, and proper deletion policies.
8. Never use production credentials in jobs whose artifacts have broad read access.

If a job ever records **real credentials**, do not merely delete the artifact: trigger incident response, revoke/rotate credentials where possible, audit who accessed the logs, and purge all addressable copies per policy.

## 16. Configuring CI test logging: enough to debug, no extra secrets

Pick log levels by purpose:

| Logger / layer | Default recommended level | Reason |
|---|---|---|
| Application allowlisted security events | `INFO` for observable outcomes | Provides request ID, status, and reason code |
| Framework HTTP wiretap | Off / disabled | Avoids raw HTTP headers and bodies |
| Full request/response dump | Off on shared CI | Avoids tokens/cookies/PII |
| `org.springframework.security` | Do not enable broad DEBUG by default | Can emit overly detailed logs depending on version/filters |
| Custom auth provider | Code-only reason category | Contains no raw credentials |
| Test output / assertion failures | Useful fields only | Never prints full request objects |
| Security audit | Per dedicated policy | Distinct retention/access controls from diagnostics |

Never pass `--debug`, `--info`, or `--stacktrace` across the entire build assuming CI masking will catch every secret. Those flags **do not automatically leak secrets**, yet expand the surface area that must be audited; enable them only deliberately, with safe fixtures and controlled artifacts.

A Gradle test task example showing summaries/failures without automatically printing standard streams:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()

    testLogging {
        events "failed"
        showStandardStreams = false
        exceptionFormat = "short"
    }
}
```

This is **a noise-reduction layer**, not a safety guarantee: libraries, test runners, and XML reports can still write stdout/stack traces. `exceptionFormat = "short"` can hide helpful details, so tune it to diagnostic needs, yet never treat it as a substitute for eliminating secrets at the source.

### 16.1. Using GitHub Actions or other CI systems

Best practices:

- Pass secrets via a secret store and least-privilege environment variables.
- Restrict secrets on pull requests from forks or untrusted workflows.
- Avoid shell tracing (`set -x`) when running commands with credentials.
- Never print the full environment/configuration.
- Never place tokens in command-line arguments visible in logs/process listings.
- Never upload the full workspace, browser profiles, or HTTP captures.
- Consider disabling artifact uploads until redaction checks pass.
- Remember that CI secret masking usually **does not guarantee masking encoded/split tokens or dynamically generated tokens**.

Do not use environment variable names like `SPRING_SECURITY_OAUTH2_CLIENT_REGISTRATION_*` or YAML dumps as an excuse to print all properties; properties can contain `client-secret`.

## 17. Protecting logs when testing real JWT, OAuth2, and OIDC

### 17.1. JWT Resource Server

To test signatures/issuer/audience, send tokens signed with a test key via `Authorization: Bearer ...`, keeping the real `JwtDecoder` or `ReactiveJwtDecoder`.

For invalid tokens:

- **HTTP assertion:** `401`.
- **Diagnostic assertion:** includes `request_id`, `status=401`, or matching error code.
- **Redaction assertion:** raw token never appears in console/files/artifacts.
- **Business assertion:** no data written and no unauthorized events emitted.

For valid tokens lacking scope:

- HTTP typically `403` per the illustrative chain.
- Log `ACCESS_DENIED` and route/rule code, **never** dumping claims/access tokens.
- Do not automatically log users out on an authorization denial unless policy specifically requires it.

### 17.2. OAuth2 Client and OIDC Login

For the authorization code flow:

```mermaid
sequenceDiagram
    participant B as Browser/Test
    participant C as Spring Client
    participant I as Test Identity Provider
    B->>C: GET /oauth2/authorization/org
    C-->>B: 302 redirect (state/PKCE)
    B->>I: Authorization request
    I-->>B: Callback (code/state)
    B->>C: GET callback
    C->>I: POST token request (code/verifier/client auth)
    I-->>C: Access/ID token
    C-->>B: Authenticated session/redirect
```

A safe diagnostic event:

```text
auth_flow registration=org stage=token_exchange outcome=failed request_id=...
```

An unsafe diagnostic event:

```text
token_request code=... code_verifier=... client_secret=...
id_token=... refresh_token=...
```

`oauth2Login()`/`oidcLogin()` in `spring-security-test` create simulated principals. Use them for application logic, yet never conclude the entire OIDC flow was tested. When testing an IdP stub, `RecordedRequest` may contain Basic client auth and the token body; assert fields strictly **in memory**, never dumping raw requests.

### 17.3. Avoid leaking credentials in error responses

Public error messages should use appropriate error codes and request IDs, never access tokens, passwords, client secrets, session IDs, or raw JWT validation details. Tests should check **both the HTTP body and logs**; masking a token in logs while echoing it back to the client in error JSON is still a vulnerability.

## 18. Diagnosing 401/403 failures without exposing credentials

When a bad-JWT test fails, these fields usually answer the technical question:

```text
test_case=wrongAudienceIsUnauthorized
request_id=ea68c5fe-c956-4517-9897-4627e8e03c43
method=GET
route=/api/reports/{id}
mechanism=bearer
status=401
outcome=INVALID_TOKEN
validator=AUDIENCE
duration_ms=12
```

What is **unnecessary**:

```text
Authorization: Bearer eyJ...
Cookie: SESSION=...
JwtAuthenticationToken(principal=..., credentials=...)
id_token=...
aud claim full object=...
```

If classifying `validator=AUDIENCE` has reliable evidence from the production validator, logging that category is fine. If the parser only reports a generic `invalid_token`, do not guess it was an audience failure and print claims to "see better". Write separate independent tests for wrong signature, issuer, audience, and expiration paired with a valid-token control.

### 18.1. Be careful when writing failure tests

A log-redaction suite must **intentionally trigger errors** such as malformed tokens and invalid API keys because exception paths are where raw credentials leak most often. Still, never put real credentials inside assertion messages:

```java
// DO NOT USE:
assertThat(response).as("JWT " + rawToken)
    .isNotNull();
```

Write a safe message:

```java
assertThat(response)
    .as("JWT validation result for request " + requestId)
    .isNotNull();
```

`requestId` here must be a controlled internal value; if derived from user input, validate it first.

## 19. Log injection, encoded data, and context mix-ups

An attacker can supply:

```text
X-Correlation-ID: normal-value\nstatus=200 actor=admin
```

If a logger writes that string verbatim, a log line can be forged or log parsers disrupted. Therefore:

- When accepting client-provided correlation IDs, restrict characters/length and normalize against an allowlist before logging.
- Or generate a server-side UUID and store any mapping to external trace IDs only through a safe tracing mechanism.
- Never log raw route URIs/queries for unvalidated requests.
- For JSON structured logging, use a standard encoder rather than string concatenation.
- Clear MDC when a thread/request completes, especially in Servlet thread pools.
- In Reactor, context attaches to subscribers; never assume ThreadLocal MDC automatically follows every operator without configured context propagation.
- Third-party exceptions may contain URL-encoded or Base64 strings; redaction tests should cover multiple canary encodings, while the policy **never log secret inputs** stays the primary defense.

Example issuing a clean correlation ID instead of trusting headers:

```java
String safeRequestId = UUID.randomUUID().toString();

response.setHeader("X-Request-ID", safeRequestId);

log.info("request_id={} outcome={}",
    safeRequestId,
    "ACCESS_DENIED");
```

Never put `response.getHeader("Set-Cookie")` or raw `request.getHeader("Cookie")` into MDC for correlation.

## 20. Capstone practice exercise

Assume a Spring Boot API `/api/reports` protected by a JWT with scope `reports.read`; the test environment has a mock IdP/JWKS and can mint real signed test JWTs.

### Part A — Safe diagnostic filter

1. Create a Servlet or WebFlux filter logging only method, route template, response status, request ID, duration, and normalized outcome.
2. Never access `Authorization`, `Cookie`, `Set-Cookie`, request body, or query string to construct log events.
3. Return a safe `X-Request-ID` to the client for correlating HTTP responses with log lines.
4. For Servlet, manage the MDC lifecycle; for WebFlux, avoid ThreadLocal as an identity source.
5. If requests are async/streaming, document when the log is emitted and whether it reflects the final response.

### Part B — `401/403/200` tests

1. Send a request **without Bearer**, assert `401`, logs carry request ID without containing test cookies.
2. Send a malformed Bearer canary token, assert `401`, logs contain no token.
3. Send a real signed JWT lacking scope, assert `403`, logs contain no token/raw JWT claims.
4. Send a valid JWT with sufficient scope, assert `200`, still logging no token.
5. Across all four cases, assert proper route template/status and that HTTP responses disclose no credentials.
6. If the API issues `Set-Cookie`, assert cookie security attributes per contract without printing the raw value.

### Part C — Integrating into CI

1. Use `OutputCaptureExtension` for stdout/stderr and capture mechanisms for any other file/sink appenders.
2. Intentionally trigger failure paths for JWTs, API keys, OAuth2 callbacks, and request bodies containing canaries.
3. Run at the exact log level expected in CI.
4. Inspect generated reports/console/uploadable artifacts; verify zero raw/encoded canaries appear.
5. If a canary appears, fix **where the log event is built** first, then add defense-in-depth redaction.
6. Never publish/upload raw debug traces; verify report retention and access controls.

### Self-check questions

**1.** Why not log `Authorization` and rely on regex replacement with `***`? Because the raw secret already entered the log event and can reach unmasked appenders/encoders, not to mention alternative encodings.

**2.** Does `CapturedOutput` showing no token prove every log sink is safe? **No.** It checks only captured stdout/stderr, not automatically files, remote appenders, or JUnit XML.

**3.** Why is `MockMvc.andDo(print())` dangerous? It can print raw request/response headers, cookies, bodies, and URIs into console/CI reports.

**4.** Should we log OIDC ID tokens to debug a mismatched `nonce`? **No.** Log validator outcomes and request IDs; ID tokens contain identity data and can be misused.

**5.** An expired token gets `401`, yet logs lack a request ID: what is the problem? You cannot correlate the request/response for investigation; include a safe request ID without logging the token.

**6.** Can a client-supplied `X-Correlation-ID` be put verbatim into MDC? **No.** Validate/bound it or generate a fresh ID to avoid log injection and accidental secret logging.

**7.** Does `HttpOnly` on a session cookie make the cookie safe to log? **No.** It only restricts browser JavaScript access, offering zero protection for server logs.

**8.** Output lacks `SENSITIVE_*`, yet the test also shows no `security_http` record: what do you conclude? Redaction evidence is insufficient because logging may have been turned off; require a positive control showing valid log events appear.

## 21. Review checklist before enabling CI logging

- [ ] The log schema is an allowlist, not request/response serialization.
- [ ] Never logs Authorization, Cookie, Set-Cookie, API keys, passwords, OTPs, client secrets, or CSRF tokens.
- [ ] Never logs raw JWTs, ID tokens, refresh tokens, OAuth2 codes, `state`, or `code_verifier`.
- [ ] Never logs raw query strings, request bodies, or URIs carrying sensitive identifiers.
- [ ] Logs only route templates, statuses, request IDs, and outcome codes when needed.
- [ ] Correlation IDs are safely generated/validated; never trusts raw user headers.
- [ ] MDC is cleared per request/thread; WebFlux uses proper context propagation.
- [ ] Failure handlers never log raw exception messages or unvetted stack traces.
- [ ] HTTP wiretap/full request logging is off in CI runs using sensitive credentials.
- [ ] Tests cover successful login, bad tokens, insufficient-scope tokens, and failed OAuth2 callbacks.
- [ ] Dedicated canaries exist for Bearer, Basic, session cookies, API keys, and bodies.
- [ ] Redaction tests include a positive control proving the logger actually runs.
- [ ] Checked console, log files, JUnit XML, HTML reports, and HARs/screenshots if any.
- [ ] Never uploads raw test dumps/`RecordedRequest`/binary network captures.
- [ ] Approved artifacts have minimal retention and restricted download access.
- [ ] Parallel suite runs never mix events/captured output or MDC.
- [ ] Logs and error responses contain neither tokens nor out-of-scope personal data.
- [ ] When a real leak occurs, a revoke/rotate and copy-remediation process exists.
- [ ] Security tests still assert statuses, authorization, and postconditions; redaction never replaces authorization tests.
- [ ] Conclusions explicitly list which sinks/environments were verified rather than claiming "all logs are safe" from stdout capture alone.

## 22. References

- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
- [Spring Framework — Servlet Filters](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html)
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Spring Boot — Testing Applications: OutputCaptureExtension](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)

**Conclusion:** Good diagnostic logging is not logging the most data, but logging **the exact necessary evidence**: request ID, route, status, outcome, and latency are enough to investigate `401/403` without disclosing tokens, cookies, or credentials. Across `MockMvc`, `WebTestClient`, JWT/OAuth2/OIDC, and CI, eliminate secrets right when events are built, test with canaries across every relevant sink, and use masking/retention/access controls as supplementary layers. A green test suite is trustworthy only when it both verifies security policies and introduces no new exposure risk during diagnostics.
