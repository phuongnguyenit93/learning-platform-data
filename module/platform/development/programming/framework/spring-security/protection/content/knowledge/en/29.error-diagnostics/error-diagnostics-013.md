# Collecting Essential Logs Without Recording Tokens or Sensitive Content

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Scenario: While Chasing a 403, Operations Accidentally Logs Session Cookies

After updating Spring Security, users can no longer submit the profile update form. The API returns `403 Forbidden`. An operator turns on verbose logging and writes to the centralized log system:

~~~text
2026-11-26T12:00:00Z ERROR POST /account/update?resetKey=<redacted>
Authorization: Bearer <redacted>
Cookie: JSESSIONID=<redacted>; XSRF-TOKEN=<redacted>
X-CSRF-TOKEN: <redacted>
requestBody: {"fullName":"<redacted>","address":"<redacted>"}
~~~

This example already substitutes `<redacted>` for secrets, yet **in a real raw-request logging configuration**, those fields can be stored verbatim. A log record intended merely for debugging risks containing:

- Bearer/access/refresh tokens, HTTP Basic credentials, or API keys.
- Session IDs, authentication cookies, CSRF tokens, signed URLs, or one-time codes.
- Passwords, personal data, document contents, or payment details.
- Query strings carrying password-reset tokens, invitation codes, or OAuth `code`/`state`.
- Response bodies containing business data, exception messages embedding URLs/headers, or unchecked stack traces.

Everything needed to investigate the 403 may simply be:

~~~text
timestamp=2026-11-26T12:00:00Z
event=security_request_denied
request_id=88c1a4e2-7964-4cb6-bbdc-f30232135f0c
method=POST
route_template=/account/update
status=403
decision=csrf_rejected
csrf_reason=missing_or_invalid
security_chain=web
duration_ms=18
~~~

You do not need to store the token value to tell that the request was rejected by the CSRF filter. If you must distinguish **a missing token** from **a present-but-invalid token**, record a state from a fixed set of values (`missing`/`invalid`/`accepted`/`not_checked`), never the token itself.

**Lesson goal:** build observability and runbooks capable of diagnosing Spring Security's HTTP/browser defenses while preventing logs, metrics, and traces from turning into a secondary store of credentials and sensitive data.

## 2. Learning Outcomes

After this lesson, learners can:

1. Distinguish **diagnostic evidence** from unnecessary sensitive data.
2. Design a minimal security event schema using event codes, decisions, route templates, status codes, request IDs, trace IDs, and timestamps.
3. Pick appropriate log levels/categories for Spring Security Servlet and Reactive/WebFlux without turning on broad DEBUG/TRACE in production.
4. Attach controlled request correlation, understanding `MDC` limits across Servlet threads and Reactor async execution.
5. Pinpoint 401/403, CSRF, CORS/preflight, HTTP firewall, security headers, CSP, HSTS, and session failures without recording tokens, cookies, or bodies.
6. Handle leakage risks across access logs, proxies/WAFs/CDNs, URL queries, exception messages, tracing spans, baggage, and log collectors.
7. Run anti-leakage tests across logs, traces, exports, and error-reporting paths.
8. Apply retention policies, access controls, masking, sampling, and incident response when logs are exposed.

## 3. Safe Model: Record *Decisions* Instead of Recording *Secret Evidence*

A good security log answers:

- Which layers did the request traverse, and where was it blocked?
- Was the outcome an authentication challenge, authorization denial, CSRF failure, CORS rejection, or HTTP firewall rejection?
- Which chain, route, and policy version applied?
- Timestamp, correlation ID, environment, latency, and frequency?
- Can it be reproduced using synthetic data?

It **never needs** to answer: what the user's password was, which session token was sent, what prefix the bearer token had, the document contents in the request, the user's address, or the CSRF token value.

~~~mermaid
flowchart LR
    R[HTTP request] --> S[Spring Security filters]
    S --> E[Security event classifier]
    E --> P[Allowlisted metadata only]
    P --> L[Structured log / metric / trace]
    L --> A[Alert, dashboard, investigation]
    R -. Never pass credentials/body .-> L
~~~

### Three Layers of Observability Data

| Layer | Purpose | Examples of data to use |
|---|---|---|
| **Metric** | Trends, alerting, SLOs | Counts of 401/403 by route group and failure category, latency histograms |
| **Structured log** | Investigating a specific event | Event code, sanitized route, status, request/trace ID |
| **Distributed trace** | Finding which hop blocked a request | Trace ID, route-based span name, service identity, duration, outcome |

**Do not treat traces as safer than logs.** Trace attributes, span events, HTTP URLs, exception stacks, and W3C baggage can all carry secrets; the same minimization discipline must apply across every telemetry stream.

## 4. Data Classification: What to Keep, What to Exclude, and Under What Conditions?

| Field | Default | Rationale |
|---|---|---|
| UTC timestamp, event code | **Allowed** | Group events and build timelines |
| Service/environment/version | **Allowed** | Distinguish canaries and active policies |
| Normalized HTTP method | **Allowed** | Distinguish safe vs unsafe requests |
| Route template such as `/users/{id}` | **Allowed** | Avoid storing concrete IDs from actual paths |
| HTTP status, duration, outcome | **Allowed** | Diagnose without capturing bodies |
| Server-generated request ID | **Allowed** | Correlate across layers |
| Valid trace ID without client-injected data | **Conditionally allowed** | Locate spans, never use for authorization |
| Security chain/policy version code | **Conditionally allowed** | Spot matcher/config regressions |
| CSRF token present? / failure reason enum | **Allowed** | Reveals nothing about the token itself |
| Authentication present? / mechanism enum | **Allowed** | Records no credentials |
| Origin allowed? / method/header classification | **Allowed** | Diagnoses CORS without raw `Origin` when grouping works |
| Raw URL path/query | **Denied by default** | IDs, emails, tokens, and sensitive data can live in URLs |
| `Authorization`/`Proxy-Authorization` | **Values prohibited** | Bearer/Basic credentials |
| `Cookie`/`Set-Cookie` | **Values prohibited** | Session, remember-me, CSRF, refresh tokens |
| CSRF token header/parameter value | **Prohibited** | Request-protection token |
| Passwords, access/refresh tokens, API keys | **Prohibited** | Reusable secrets |
| Request/response body | **Denied by default** | May contain PII, financial data, documents, passwords |
| Raw stack trace/exception message | **Restricted policy only** | May embed URLs, headers, input, SQL parameters |
| Full IP, email, username, tenant ID | **Requires purpose and separate review** | Data linked to individuals; may constitute personal data |
| Raw `User-Agent`/`Referer`/`Origin` | **Restricted** | Client-controlled; may carry identifiers or URLs |

**"Do not log tokens" does not mean merely masking `Authorization`.** Secrets can reside in query strings, paths, bodies, responses, exception text, custom headers, service mesh traces, and data exports. Post-hoc regex scrubbing after logs are emitted is a last-resort safety net, not the primary guarantee.

## 5. HTTP Fields That Easily Become Leak Sources

### 5.1. Authentication and Session Headers

Never record:

~~~http
Authorization: Bearer <secret>
Authorization: Basic <encoded-credentials>
Proxy-Authorization: <secret>
Cookie: SESSION=<secret>; JSESSIONID=<secret>
Set-Cookie: SESSION=<secret>; HttpOnly; Secure
X-API-Key: <secret>
X-CSRF-TOKEN: <secret>
X-XSRF-TOKEN: <secret>
~~~

These lines only illustrate **dangerous header names** to recognize, not suggestions to log raw values. Header names vary by project and may include `X-Auth-Token`, `X-Session-ID`, or custom names.

### 5.2. URL Queries and Paths

Two URLs can look like ordinary routing:

~~~text
/reset-password?token=<secret>
/login/oauth2/code/provider?code=<secret>&state=<secret>
~~~

That is why you should not log `request.getRequestURI()` or `request.getQueryString()` by default: even if an API route omits query parameters, path segments themselves can still hold email addresses, account IDs, or recovery codes.

**Prefer server-defined route templates:**

~~~text
GET /users/{userId}
POST /reset-password
GET /login/oauth2/code/{provider}
~~~

When Spring Security blocks a request **before handler mapping**, no route template may be resolved yet. Use application-defined route groups/chains or an enum like `unmatched_security_request`—**never fall back to the raw URL**.

### 5.3. Do Not Assume `User-Agent`, `Referer`, and `Origin` Are Harmless

`User-Agent`, `Referer`, and `Origin` may carry client-controlled data or personal URLs. Logging a full value such as:

~~~text
Referer: https://app.example.com/account?invite=<secret>
~~~

still leaks a token. To diagnose CORS, logging `origin_policy=allowed/rejected/absent` or a **policy class code** is usually enough; if raw `Origin` is genuinely necessary, apply allowlisting/canonicalization, length bounds, retention limits, and security review.

## 6. Choosing Log Levels: ERROR/WARN/INFO vs DEBUG/TRACE

Never enable:

~~~properties
# ANTI-PATTERN: do not enable broadly or permanently in production.
logging.level.root=TRACE
logging.level.org.springframework=TRACE
logging.level.org.springframework.security=TRACE
logging.level.org.springframework.web=TRACE
~~~

Framework DEBUG/TRACE output can write extra request details, matcher logic, principals, exceptions, or headers into logs depending on version and configuration. **Never assume all framework log lines are automatically redacted.**

### Better Strategy

| Environment | Log level | Investigation approach |
|---|---|---|
| Normal production | Policy-driven INFO/WARN/ERROR | Minimal structured events, sanitized metrics/traces |
| Production incident | Temporarily enable a **specific logger**, with approval | Sampling, strict time box, instance/route scope, field audit |
| Staging with synthetic data | Selective DEBUG | Reproduce request/chain/exception without printing secrets |
| Test/local | Short-lived DEBUG/TRACE | Dummy data only; never copy real logs into issues |

A safe baseline configuration:

~~~properties
logging.level.root=INFO
logging.level.org.springframework.security=INFO
logging.level.org.springframework.web=INFO
~~~

These settings only mitigate part of the risk. A custom filter calling `logger.info("{}", request.getHeader("Authorization"))` still leaks secrets even with Spring Security set to `INFO`.

## 7. Targeted Logs Instead of "Full Request Dumps"

Suppose you need to know which Spring Security chain rejected a preflight request. Instead of dumping all headers and query strings, record:

~~~json
{
  "event": "cors_preflight_rejected",
  "service": "SPRING_SECURITY_HTTP_PROTECTION",
  "request_id": "b4d245b7-0323-4c7c-9476-ac578621a81e",
  "method": "OPTIONS",
  "route_group": "api",
  "status_code": 403,
  "origin_policy": "not_allowed",
  "requested_method": "POST",
  "requested_headers_policy": "allowed",
  "security_chain": "api",
  "policy_version": "cors-v7"
}
~~~

You **do not need** to log raw `Origin`, raw `Access-Control-Request-Headers`, `Cookie`, or `Authorization`. Here, the requested method name comes from a controlled allowlist; header names themselves can also reveal sensitive metadata, so prefer policy evaluation outcomes over printing the client's full list.

### Distinguishing Diagnostic Logs from Audit Logs

Diagnostic logs help pinpoint technical failures and typically carry short retention. Audit logs record security/compliance-critical actions under stricter protection, retention, and access rules. **Never use auditing as an excuse to log passwords, tokens, session cookies, or sensitive bodies.**

If a fraud-investigation requirement calls for linking events to an account, design a dedicated pseudonymous subject reference mechanism with proper authorization and retention. By default, this lesson **does not log user IDs or usernames**.

## 8. A Minimal, Testable Security Event Schema

Proposed schema for a Spring application:

~~~json
{
  "timestamp": "2026-11-26T12:00:00Z",
  "event": "security_request_denied",
  "event_version": 1,
  "service": "SPRING_SECURITY_HTTP_PROTECTION",
  "environment": "staging",
  "application_version": "2026.11",
  "request_id": "9db01f72-8c56-43fb-b619-5b3bb8f529b3",
  "trace_id": "d56f34d9a98e8a44e453d282392c1ef2",
  "method": "POST",
  "route_template": "/api/orders/{orderId}",
  "security_chain": "api",
  "status_code": 403,
  "decision": "authorization_denied",
  "reason": "insufficient_authority",
  "duration_ms": 23
}
~~~

| Field | Constraint |
|---|---|
| `event`/`decision`/`reason` | **Allowlisted enums**, never raw exception text |
| `request_id` | Server-generated, never used as an access credential |
| `trace_id` | Valid format, received from trusted tracing pipeline when applicable |
| `method` | Only valid HTTP methods or `OTHER` |
| `route_template` | Server-defined, without concrete path parameters |
| `security_chain` | Application-defined logical name, not arbitrary filter internals |
| `duration_ms` | Valid integer containing no request input |
| `application_version` | Build identifier containing no commit URLs or credentials |
| `environment` | Fixed value from server configuration |

Do not include `headers`, `cookies`, `body`, `exception.message`, or `url.raw` fields by default. The schema must be **allowlist-driven**: every new field requires review before collectors accept it.

## 9. Three Levels of Error Identification: Status Alone Is Not Root Cause

| HTTP / event | Possible source | Minimal event/metadata |
|---|---|---|
| 401 | Authentication entry point | `authentication_required`, mechanism enum, request ID |
| 403 | Authorization denied | `authorization_denied`, policy/role class (no username) |
| 403 | Missing/invalid CSRF | `csrf_rejected`, reason enum, unsafe method |
| 403 | Rejected by CORS processor | `cors_rejected`, origin/method/header policy flags |
| 400 | HTTP firewall / rejected request | `request_rejected`, classified reason code |
| 302 | Form login entry point | `authentication_redirect`, destination class (no raw URL) |
| 429 | Rate limiter / gateway | `rate_limited`, policy ID |
| Browser CSP violation | Browser; may never hit backend | `csp_violation`, normalized directive/disposition |
| Missing HSTS header | App/proxy/edge response | `header_policy_missing`, header name enum, public HTTPS flag |
| Session expired | Session/auth state | `session_unavailable` or `authentication_required`, no session ID |

**Never assume `403 = missing role` or `400 = definitely firewall`.** Require evidence from the filter, proxy, handler, or controlled reproduction—not just an HTTP status code.

## 10. Request ID: Correlating Events Without a Session ID

A request may flow through:

~~~mermaid
flowchart LR
    B[Browser] --> C[CDN / WAF]
    C --> G[Gateway]
    G --> S[Spring Security]
    S --> D[Controller / downstream]
    C -. trusted request ID, trace context .-> G
    G -. controlled correlation .-> S
~~~

With a non-PII request ID:

~~~text
edge:   request_id=6c52f8... upstream_status=403
api:    request_id=6c52f8... event=csrf_rejected status=403
client: X-Request-ID: 6c52f8...
~~~

you can join events across hops without recording raw paths, account names, or tokens.

### Risks with Client-Supplied Request IDs

A client can send:

~~~http
X-Request-ID: <client-controlled-value>
~~~

If the application logs this value directly, an attacker can inject oversized strings, newlines, log-forging payloads, or even secrets into logs. Therefore:

- **Simplest approach:** generate a random UUID server-side and ignore client-provided IDs.
- If ingress generates the ID, accept it only from a **trusted proxy** with strict format and length validation.
- Enforce one canonical ID; never use raw headers as file names, metric labels, or query builders.
- A request ID is a **correlation handle**, never an authentication token, secret, or data-access capability.

In multi-hop architectures, standardize ID creation/propagation rules and echo the safe ID back to the browser. Services regenerating fresh IDs at every hop make log correlation difficult; design trace context and ID mapping upfront.

## 11. Servlet: A Minimal Logging Filter That Never Touches Request Body or Headers

Here is a Spring Boot Servlet example using a container-level filter to log **method, route template, status, duration, and request ID**. The filter **never calls** `getInputStream()`, `getReader()`, `getParameterMap()`, `getHeader("Authorization")`, `getCookies()`, or `getQueryString()`, and never logs the raw URI.

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 20)
public final class SafeHttpRequestLogFilter
        extends OncePerRequestFilter {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeHttpRequestLogFilter.class);

    private static final Set<String> METHODS = Set.of(
        "GET", "HEAD", "POST", "PUT",
        "PATCH", "DELETE", "OPTIONS"
    );

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws IOException, ServletException {

        String requestId = UUID.randomUUID().toString();
        String method = METHODS.contains(request.getMethod())
            ? request.getMethod() : "OTHER";
        long start = System.nanoTime();

        // Server-generated request ID, never copied blindly from client header.
        response.setHeader("X-Request-ID", requestId);

        try (MDC.MDCCloseable ignored =
                MDC.putCloseable("requestId", requestId)) {
            try {
                chain.doFilter(request, response);
            } finally {
                Object matched = request.getAttribute(
                    HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE
                );
                String route = matched instanceof String s
                        && s.length() <= 160
                    ? s : "UNMAPPED";

                long durationMs =
                    (System.nanoTime() - start) / 1_000_000;
                LOG.info(
                    "event=http_request_end request_id={} " +
                    "method={} route_template={} status={} duration_ms={}",
                    requestId, method, route,
                    response.getStatus(), durationMs
                );
            }
        }
    }
}
~~~

**Technical prerequisites:** this snippet uses Java pattern matching for `instanceof`, and Spring MVC request-mapping metadata must be populated when a handler matches. `UNMAPPED` is **intentional** for pre-security rejections, static/error routes, or unmatched paths: never fall back to the raw URL.

### What This Example Guarantees

- Never logs tokens, cookies, queries, bodies, or raw paths itself.
- Produces a server-generated request ID for client/server correlation.
- Uses the framework-supplied route template when available.
- Cleans up `MDC` via `try-with-resources`, preventing ID leakage onto reused worker threads.

### What This Example Does **Not** Automatically Guarantee

- It does not redact secrets emitted by **other loggers** in the app or third-party dependencies.
- If an exception is thrown and an error dispatch updates the status after the filter's `finally` block runs, the logged status may not match the final public response. Cross-check proxy/HTTP responses.
- If a request enters Servlet async dispatch, thread-local `MDC` does not automatically follow asynchronous work; `finally` logging may measure an incomplete phase. Use an `AsyncListener`, Observation, or appropriate lifecycle hooks for accuracy.
- Container-registered Servlet filters and the Spring Security filter chain sit at **different layers**. Requests bypassed via `web.ignoring()` may still run this filter, which does **not** mean they passed through Spring Security.
- Requests rejected by the HTTP parser before Servlet filters **produce no record from this filter**; inspect container/proxy logs instead.

## 12. Servlet MDC: Scoped Usage and Reliable Cleanup

`MDC` is normally a thread-local map letting log formatters append the request ID to log lines emitted on the same request thread:

~~~properties
logging.pattern.level=%5p [reqId:%X{requestId:-}]
~~~

When an event fires:

~~~text
WARN [reqId:6c52f8...] event=authorization_denied ...
~~~

Key rules:

1. **Place only non-sensitive metadata** into MDC.
2. Use `try/finally` or `MDC.putCloseable` to always clear the context.
3. Thread pools reuse threads; missing cleanup leaks a previous request's ID or username onto later requests.
4. Never put `sessionId`, `Authorization`, raw `Origin`, or request bodies into MDC.
5. With `@Async`, `CompletableFuture`, Servlet async, or Reactor, execution may switch threads; MDC will not propagate automatically.

**Never "fix" this by storing a mutable singleton `currentRequestId` in the app.** Concurrent requests will overwrite each other, corrupting data and breaking investigations.

## 13. Servlet: Recording Categorized 403 Events from AccessDeniedHandler

Spring Security Servlet forwards `AccessDeniedException` (including certain CSRF errors) to `AccessDeniedHandler`. To emit a dedicated diagnostic event, **never log the exception object or raw message**.

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.security.web.access.AccessDeniedHandlerImpl;
import org.springframework.security.web.csrf.CsrfException;

public final class SafeAccessDeniedHandler
        implements AccessDeniedHandler {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeAccessDeniedHandler.class);
    private final AccessDeniedHandler delegate =
        new AccessDeniedHandlerImpl();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            AccessDeniedException exception)
            throws IOException, ServletException {

        String reason = exception instanceof CsrfException
            ? "csrf_rejected" : "authorization_denied";

        LOG.warn("event=security_request_denied reason={} " +
                 "status_expected=403", reason);

        // Preserve HTTP denial behavior; never return 200 to mask errors.
        delegate.handle(request, response, exception);
    }
}
~~~

Wire it intentionally into a **specific Servlet chain**:

~~~java
http.exceptionHandling(handler -> handler
    .accessDeniedHandler(new SafeAccessDeniedHandler())
);
~~~

**This is illustrative, not a drop-in configuration.** For a Bearer resource server, a plain `AccessDeniedHandlerImpl` can strip OAuth2 challenge/error details that the Bearer handler would emit. When using OAuth2/Bearer, **wrap/delegate to that mechanism's proper handler** (e.g., the Bearer-specific handler) to preserve RFC-compliant status and `WWW-Authenticate` headers.

### Never Log Exception Messages Directly

Do not write:

~~~java
LOG.warn("Access denied: " + exception.getMessage(), exception);
~~~

Exception messages and stack traces can embed request URLs, principals, or user-controlled values inside custom exceptions. Log an **allowlisted reason enum** and a valid request ID to correlate with safe technical records when needed.

## 14. Servlet Authentication Failures: Log Outcomes, Not Principals or Passwords

Authentication events arise across many mechanisms: form login, HTTP Basic, Bearer/OAuth2, session, remember-me, or authentication entry points. Never assume every 401 means "user typed the wrong password."

### Minimal Event Codes

~~~text
event=authentication_required mechanism=bearer status=401
event=authentication_failed mechanism=form reason=bad_credentials
event=authentication_required mechanism=session reason=missing_session
event=authorization_denied mechanism=authenticated reason=insufficient_authority
~~~

**Never log** raw usernames/emails, submitted passwords, raw `Authorization`, decoded JWT claims, or `Authentication.toString()`.

### Why the Exception Object Is Not a Safe Field

An `AuthenticationException` can carry nested causes or debug details, while `Authentication`/`Credentials` objects may reveal principal details when customized. Log **allowlisted classes/reasons** (such as `bad_credentials`, `invalid_token`, `session_missing`); never call `log.warn("{}", authentication)` or dump the full `SecurityContext`.

### Do Not Alter Responses Just to Make Logs Neater

HTTP Basic requires a challenge, Bearer resource servers have RFC `WWW-Authenticate` requirements, and form login redirects. Diagnostic logging **must never change the authentication mechanism or status code** solely for uniform event formatting.

## 15. Distinguishing 401, 403, CSRF, and Session Errors Without Tokens

| Incident | Minimal dataset sufficient for diagnosis | Avoid |
|---|---|---|
| Unauthenticated 401 | Route group, entry point type, auth mechanism enum, status | Bearer tokens, passwords, raw usernames |
| Missing role/scope 403 | `authorization_denied` decision, rule ID/role class | Unreviewed full JWT claims / `Authorities` strings |
| CSRF 403 | `csrf_state=missing/invalid`, method, route template | Header value, token cookie, session ID |
| Session timeout | `session_state=not_found/expired` if determinable, status | Session IDs, raw `Set-Cookie` |
| Login redirect loop | Policy/chain, status, redirect target **class** | Full `Location`/query (OAuth code/state) |
| Multiple `SecurityFilterChain`s | Normalized chain ID, request group | Dumping filter graphs containing raw requests |

### Caution When Logging CSRF State

Determining `missing` vs `invalid` cleanly is not always trivial across every filter or stack. Without reliable evidence, log `csrf_rejected` rather than guessing or logging tokens to compare. **HTTP 403 alone is not proof of CSRF**, since authorization, the CORS processor, or a proxy can also return 403.

## 16. CORS and Preflight: Log Policy Outcomes, Not Raw Origins or Credentials

A typical preflight request:

~~~http
OPTIONS /api/orders
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Suggested event record:

~~~json
{
  "event": "cors_preflight_evaluated",
  "method": "OPTIONS",
  "route_group": "orders_api",
  "requested_method": "POST",
  "origin_state": "approved",
  "requested_headers_state": "approved",
  "result": "accepted"
}
~~~

When `Origin` fails policy:

~~~json
{
  "event": "cors_preflight_evaluated",
  "route_group": "orders_api",
  "origin_state": "rejected",
  "result": "denied"
}
~~~

### When More Detail Is Needed

In staging with test origins, you may emit **labels** such as `origin_group=frontend_staging` or `origin_group=unrecognized`; never print raw `Origin`, URLs, `Cookie`, or `Bearer` just to spot a mismatch. For client-sent method/header names, enforce allowlists and length bounds.

Distinguish clearly:

- `OPTIONS` getting `401`/`302` before CORS processing.
- `OPTIONS` getting `403` from an actual CORS policy denial.
- `OPTIONS` getting `403`/`405` at the WAF/gateway without Spring ever seeing it.
- `OPTIONS` accepted, followed by the actual `POST` getting `403` due to CSRF or authorization.

Do not lump all of these under `cors_error`, because that hides which layer actually needs fixing.

## 17. HTTP Firewall and RequestRejectedException: Minimal Data Suffices

In Spring Security Servlet, `StrictHttpFirewall` can reject invalid URLs before requests enter the security filter chain, depending on container and filter order.

~~~text
event=http_request_rejected
component=spring_security_firewall
reason_class=path_normalization
method=GET
status_class=4xx
request_id=...
~~~

**Never log the raw rejected URL.** Malformed URLs can carry encoded secrets, usernames, or log-forging payloads. To categorize rejections, use a fixed enum:

~~~text
path_normalization
invalid_method
invalid_header
url_encoding
other_request_rejection
~~~

These are **custom domain labels**, not claims that Spring ships these exact enums out of the box. Classify only from verified version-specific evidence; when safe classification is uncertain, use `other_request_rejection`.

### Failures Before the Application

A reverse proxy or container HTTP parser can reject requests before Spring Security runs. In that case the app emits **no log**; consult ingress/container metrics and sanitized rejection categories. Never turn on full-traffic packet captures holding credentials just because an application log line is missing.

## 18. Reactive/WebFlux: Do Not Rely on Thread-Local MDC Across a Request

Reactive processing is asynchronous; one request can hop across multiple event-loop threads or schedulers. If code runs:

~~~java
MDC.put("requestId", id);
return chain.filter(exchange);
~~~

expecting every `flatMap`/`publishOn`/`subscribeOn` to keep the same `MDC`, logs can lose the ID or inherit another request's ID when threads are reused.

In WebFlux:

- `ServerWebExchange` holds attributes scoped to the exchange lifecycle.
- Reactor `Context` carries immutable metadata downstream through the reactive chain.
- Micrometer Tracing/Observation has its own context-propagation mechanisms requiring compatible config and versions.
- If MDC integration is desired, use **verified context propagation**—never assume `ThreadLocal` is request-local in Reactor.

### A WebFilter Logger That Never Records Headers or Bodies

~~~java
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.HandlerMapping;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import org.springframework.web.util.pattern.PathPattern;
import reactor.core.publisher.Mono;

@Component
public final class SafeReactiveRequestLogFilter
        implements WebFilter {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeReactiveRequestLogFilter.class);
    private static final Set<String> METHODS = Set.of(
        "GET", "HEAD", "POST", "PUT",
        "PATCH", "DELETE", "OPTIONS"
    );

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();
        exchange.getAttributes().put("safeRequestId", requestId);
        exchange.getResponse().getHeaders()
            .set("X-Request-ID", requestId);

        return chain.filter(exchange)
            .contextWrite(context ->
                context.put("safeRequestId", requestId))
            .doFinally(signal -> {
                Object matched = exchange.getAttribute(
                    HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE
                );
                String route = matched instanceof PathPattern pattern
                    ? pattern.getPatternString() : "UNMAPPED";

                String rawMethod = exchange.getRequest()
                    .getMethod().name();
                String method = METHODS.contains(rawMethod)
                    ? rawMethod : "OTHER";

                HttpStatusCode status =
                    exchange.getResponse().getStatusCode();
                String statusCode = status == null
                    ? "UNKNOWN"
                    : Integer.toString(status.value());

                long durationMs =
                    (System.nanoTime() - started) / 1_000_000;
                LOG.info(
                    "event=http_request_end request_id={} " +
                    "method={} route_template={} status={} " +
                    "signal={} duration_ms={}",
                    requestId, method, route, statusCode,
                    signal.name(), durationMs
                );
            });
    }
}
~~~

Notice here:

- Each exchange generates its own ID rather than trusting a raw client header.
- It never calls `getQueryParams()` or `getHeaders()` to log values, and never touches request/response bodies.
- It reads the WebFlux handler-mapping `PathPattern`, defaulting to `UNMAPPED` when blocked early.
- `signal.name()` is a Reactor enum distinguishing completion, error, or cancellation without printing exceptions.
- `contextWrite(...)` provides the ID to reactive stages that read Reactor `Context`; **it does not automatically populate MDC**.

**Technical limitations:** `doFinally` runs according to the reactive publisher lifecycle and does not guarantee all bytes flushed to the network. On error paths, the status code may still be unset or set by an outer handler; check proxy/HTTP logs for the final public status. If `matched` is not a `PathPattern`, the logger intentionally logs `UNMAPPED` instead of calling `toString()` on unchecked data.

### WebFlux: A Safe Logger Does Not Replace `SecurityWebFilterChain`

A minimal event-logging `WebFilter` provides **request observability**, not authorization configuration. The application still needs a properly scoped security chain:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityProtection {
    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers("/api/public/**").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This example uses HTTP Basic purely to illustrate authentication; for OAuth2 Bearer or form/session apps, configure the appropriate mechanism and CSRF threat model rather than copying a chain blindly and altering policy. `SafeReactiveRequestLogFilter` logs metadata independently and never records credentials even on 401/403 responses.

## 19. Reactor Context and Safe Request Metadata

Inside a reactive service pipeline, code can read the request ID from Reactor `Context` when correlation is needed:

~~~java
Mono<String> operation = Mono.deferContextual(ctx -> {
    String requestId = ctx.getOrDefault(
        "safeRequestId", "UNAVAILABLE"
    );
    // Use requestId strictly for correlation, never for access control.
    return Mono.just("event=operation_started request_id=" + requestId);
});
~~~

This snippet illustrates reading `Context`; it does not recommend building ad-hoc log strings manually instead of using a centralized structured logger.

### Never Substitute ThreadLocal for Reactor Context

A WebFlux request may resume on another thread after a DB query or HTTP client call. To carry `traceId`/request ID across threads, rely on stack-supported Observation/Tracing and Reactor context propagation.

### Traces and Baggage Need Allowlists Too

W3C `traceparent` handles trace correlation, yet incoming trace headers can originate from clients. Never treat a trace ID as a token or assume the caller is trusted. `baggage` can carry arbitrary caller-defined key-value pairs; **never forward raw baggage into logs or metrics**. Propagate only policy-approved keys with strict size limits, retention, and no PII.

## 20. Obtaining Correlation from a Trusted Edge Across Multiple Services

If the gateway assigns request IDs upstream of Spring, the app may preserve that ID for system-wide correlation. Doing so requires an explicit trust boundary:

~~~text
Internet client (untrusted headers)
   -> CDN/ingress:
      strip invalid inbound X-Request-ID
      generate or strictly validate canonical ID
      attach internal X-Request-ID
   -> Spring (reachable ONLY from ingress)
      read ID issued by trusted proxy
      log request_id field
~~~

Common mistake:

~~~text
X-Request-ID: <newline-or-long-user-controlled-string>
~~~

passed straight into a log formatter. That opens log forging or lets secrets enter logs. **Presence of a header does not prove it came from a trusted source.**

### W3C `traceparent` Carries No User Identity

Trace IDs are randomly generated per the tracing protocol specification. Never "encode" user IDs, tokens, or session information inside a trace ID. Tracing backends may start a fresh root trace if an incoming context is malformed or untrusted; define sampling and upstream-link policies explicitly.

## 21. Spring Security Logging Categories: Enable Only What You Need

In staging, you can selectively enable **a targeted logger** to diagnose filter chain ordering:

~~~properties
# Enable briefly ONLY in staging/canary with synthetic data.
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
~~~

Reactive has the corresponding component:

~~~properties
logging.level.org.springframework.security.web.server.WebFilterChainProxy=TRACE
~~~

**Key constraints:**

- Logger names, messages, and logged details vary across Spring Security/Boot versions.
- TRACE/DEBUG can expose URIs, matchers, or principal details through framework or custom filters.
- Never enable `org.springframework.security=TRACE` on live production traffic without a formal risk review.
- Never log full `SecurityContext`, `Authentication`, or `Exception` objects in place of proper chain-selection diagnostics.
- After resolving an incident, **revert** temporary log levels and verify what fields collectors received and their retention.

### Logging to Solve 401/403 Without Tokens

Capture event classification **right at the decision point**:

| Point | Safe to record | Avoid recording |
|---|---|---|
| Authentication entry point | Mechanism, status, request ID | Token values, raw usernames |
| `AccessDeniedHandler` | Reason class `csrf/authorization` | Exception message, CSRF token |
| CORS processor | Origin/method/header allowlist decision | Unreviewed raw origin/header values |
| HTTP firewall handler | Rejection category, status | Raw rejected URL |
| Gateway/WAF | Rule code, correlation, upstream reachability | Full request dumps, sensitive headers |
| WebFlux security filters | Sanitized decision/event | `ServerWebExchange.toString()`, body |

Not every internal component exposes a clean public extension hook for logging. Where none exists, rely on safe metrics, controlled tests, and selective framework loggers—never reflection or brittle filter-order hacks.

## 22. Tomcat Access Logs: Do Not Keep Queries or Full Request Lines by Default

Certain access-log patterns write URLs, query parameters, or client IPs to disk. On Spring Boot Servlet with embedded Tomcat, a **minimal pattern for aggregate troubleshooting**:

~~~properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.pattern=%t %m %s %D
~~~

Here `%t` is the timestamp, `%m` is method, `%s` is status, and `%D` is elapsed time in Tomcat's pattern syntax. Verify placeholders and units against your exact container version.

**Do not configure**:

~~~properties
# ANTI-PATTERN: %r/%q and header captures can record secrets.
server.tomcat.accesslog.pattern=%h %l %u %t "%r" %s %b %{Authorization}i %{Cookie}i
~~~

`%h` may log client IP/hostname, `%u` identity, and `%r` normally logs the request line including URL and query string. In Netty/WebFlux deployments, Tomcat access-log properties **do not govern Reactor Netty access logging**.

### Limits of Minimal Access Logs

They omit route templates and CSRF reasons by design: route classification belongs in structured application events, while access logs track traffic, methods, statuses, and latency. Join the two sources via a trusted request/trace ID.

## 23. Reverse Proxy / WAF / CDN: Protect Logs Before Requests Reach Spring

A request can be blocked before Spring Security ever runs:

~~~text
Browser -> CDN/WAF [403] -> never reaches Spring Boot
Browser -> Nginx [400] -> never reaches FilterChainProxy
Browser -> Gateway [302] -> never reaches Controller
~~~

Therefore, a 403 incident with zero Spring logs **does not prove the client never sent the request**. You need sanitized logs at the edge.

### Every Layer Should Enforce the Same Minimal Data Policy

| Layer | Useful data | Avoid |
|---|---|---|
| CDN | Event, edge rule/policy ID, status, request ID, cache disposition | Cookies, auth headers, raw URL queries |
| WAF | Rule category, allow/block/challenge, request group | Raw captured attack payloads outside a secure sandbox |
| Ingress/Gateway | Upstream selected?, status, duration, route group | Full request/response bodies |
| Servlet container/Netty | Parser rejection, status, method, timing | Raw request lines containing tokens |
| Spring Security | Chain/decision reason enum, status, request ID | `Authentication`/CSRF objects |
| App handler | Validation error code/class, route template | Form fields, personal values |

If the WAF must store payloads for forensic analysis, treat that as a **separate approved workflow** with tight access controls, encryption, and short retention—never the default for normal traffic.

### Proxy Access Logs Must Be Audited Separately

Nginx, Envoy, Apache, CDNs, and API gateways each format logs differently. Never assume proxy logs are clean just because Spring avoids logging headers. An edge access log using `$request` can record queries; a WAF "debug capture" can archive entire bodies. Audit **the entire collection pipeline**, not just application code.

## 24. CSP Reports: Report URLs Are Not Automatically Harmless

Browsers can send CSP violation reports to assist investigation:

~~~text
event=csp_violation
disposition=enforce
effective_directive=script-src-elem
resource_class=inline_script
policy_version=csp-v12
~~~

Raw reports may include `document-uri`, `blocked-uri`, `source-file`, and sometimes `sample` depending on reporting configuration and browser behavior. Those URLs and code samples can expose private routes, query secrets, or injected data.

### Safe Handling Practices

1. Accept only reviewed fields matching the browser schema/version.
2. Extract `effectiveDirective`/`disposition` and classify the resource; do not store full `document-uri`/`blocked-uri` by default.
3. Do not enable `'report-sample'` broadly if it risks exposing inline code or user data.
4. Enforce payload size, rate limits, and short retention, as the collector receives untrusted input.
5. Place the CSP report endpoint under its own monitoring policy; never disable CSRF across the whole API to ingest reports.
6. Never forward raw reports to third-party vendors with unredacted sensitive URLs.

**A CSP report is not proof an attack script executed.** It describes a browser policy check; in `Report-Only` mode, the action may still have been permitted.

## 25. HSTS and Security Headers: Record Policy State, Not Secrets

To diagnose missing HSTS behind a reverse proxy, you do not need cookies or sessions:

~~~text
event=header_policy_check
header=Strict-Transport-Security
public_scheme=https
upstream_scheme=http
app_secure_detection=false
header_writer_enabled=true
result=missing_on_public_response
~~~

These fields come from **controlled environment measurements**, not built-in Spring events emitted automatically. Correlate:

- Browser HTTPS → proxy TLS termination → HTTP upstream.
- `Forwarded`/`X-Forwarded-Proto` inserted by a **trusted** proxy.
- Servlet `request.isSecure()` or Reactive URI scheme.
- Selected security chain/header writer and the public HTTPS response.

**Never log raw `Forwarded` or all `X-Forwarded-*` headers just to debug HSTS.** Those headers can be spoofed by clients; check proxy config and log only normalized state. If the browser sees HTTPS while the app thinks `isSecure()` is false, fix trusted forwarding or designate edge-owned HSTS—never disable cookie `Secure`.

## 26. Sensitive Routes: Login, Password Reset, OAuth, and Downloads

These routes frequently carry secrets in URLs, forms, or responses:

| Route group | Safe to log | Data especially needing exclusion |
|---|---|---|
| `/login` | `authn_failure`/reason class, status | Username, password, Basic credentials |
| `/oauth2/authorization/{provider}` | Allowlisted provider ID, event code | Raw authorization URL/query/state |
| `/login/oauth2/code/{provider}` | Route template, callback outcome | OAuth authorization code, state |
| `/reset-password` | Event code, outcome, rate limit | Reset token, email, secret URL |
| `/download/{id}` | Route template, status/latency | Filename, sensitive file ID, file body |
| `/api/payments/{id}` | Route template, status, outcome | Card/payment/financial details |
| `/api/profile` | HTTP method, status/validation code | Name, address, phone, date of birth |
| `/admin/**` | Policy class/denial type | Admin usernames, session IDs |

### Never Automatically Log Validation Exception Arguments

Validation exceptions often embed rejected field values. Logging `BindingResult.toString()`, `ConstraintViolation.toString()`, or an entire DTO can leak PII. Prefer:

~~~text
event=request_validation_failed
route_template=/api/profile
validation_code=invalid_format
field_class=contact_info
status=400
~~~

using pre-defined enums rather than printing raw invalid inputs or client-driven field paths.

## 27. Request/Response Body Logging: Utilities Easily Misused

In Spring MVC, developers sometimes reach for `CommonsRequestLoggingFilter` or `ContentCachingRequestWrapper` to inspect bodies. In WebFlux, they use a `WebFilter` with `ServerHttpRequestDecorator`/`ServerHttpResponseDecorator` or framework codec logging.

**Never enable these to dump full bodies in production.** Login, upload, payment, OTP, profile, or OAuth endpoints all carry secrets. Buffering bodies for logging also:

- Raises memory pressure and latency on large payloads.
- Breaks streaming/backpressure properties in Reactive apps if misimplemented.
- Risks leaking uploaded files or encrypted response payloads.
- Captures regulated payloads prohibited by data-governance rules.
- Causes exception loggers or APMs to capture buffered bodies unexpectedly on failure.

### Configuration That *Must Not* Reach Production

~~~java
// ANTI-PATTERN: never enable broad payload logging.
requestLoggingFilter.setIncludePayload(true);
requestLoggingFilter.setIncludeHeaders(true);
requestLoggingFilter.setIncludeQueryString(true);
~~~

If payload inspection is essential in a lab, use **synthetic data**, an approved endpoint allowlist, a short TTL, and turn it off immediately afterward. In production, rely on business error codes and field-value-free validation states.

### Is Logging Body Length Safe?

Even `Content-Length` can act as a side-channel in certain domains (e.g., private file or medical-record sizes). If needed, round into coarse size buckets strictly for approved observability. Never log raw hashes of arbitrary bodies: low-entropy inputs can be guessed and correlated via hashes.

## 28. Redaction: Prefer Not Collecting over "Masking Later"

Three defense tiers apply:

1. **Do not collect:** logging code reads only non-sensitive allowlisted fields.
2. **Validate and classify before emitting:** if a request attribute is genuinely needed, map it to a controlled enum/bucket and enforce length/charset bounds.
3. **Sink/collector redaction:** backup safeguard against accidental bugs, never the sole defense.

### Why a Single Regex Is Never Enough

Secrets take many forms:

~~~text
authorization / Authorization / AUTHORIZATION
X-API-Key / api_key / token / access_token / refreshToken
Cookie / Set-Cookie / session / csrf / _csrf
?code=...&state=...
Nested JSON objects, base64, URL-encoded, multipart
~~~

A regex matching `Bearer ` misses Basic credentials, signed URLs, custom headers, nested JSON, and exception text. Conversely, an overly aggressive regex can shred structured logs and destroy diagnostic value.

**Right pattern:** allowlist serializer/schema by default; test with synthetic secrets in multiple positions; apply collector redaction as defense-in-depth; audit exporters, tracing, and log shipping.

### Do Not Hash Tokens and Pretend They Are Completely Safe

Unsalted hashes of tokens/CSRF values/sessions allow cross-event user linkage and brute-forcing of low-entropy values. Even keyed HMAC produces pseudonymous identifiers requiring retention, key-management, and access policies; never log token fingerprints by default.

If a forensic incident truly requires token correlation, require **explicit design review**, never baseline system-wide logging.

## 29. Defending Against Log Forging and High-Cardinality Injection

Never concatenate arbitrary input into logs:

~~~java
LOG.warn("invalid route=" + request.getRequestURI());
LOG.warn("trace=" + request.getHeader("X-Request-ID"));
~~~

Because URLs and headers are client-controlled, they can inject control characters, newlines, or huge strings—especially dangerous when collectors parse plain text logs into structured fields.

### Defenses

- Never log raw user-controlled strings needlessly.
- Use server-defined route templates and enums.
- If a reviewed value must be logged, enforce length, charset, validation, and structured serialization that escapes control characters.
- Never put raw `Origin`, paths, tokens, user IDs, or request IDs into **metric labels**.
- Never derive event names from exception messages.
- Ensure request input can never alter server-defined `event`, `severity`, or `service` fields.

### Why Metrics Are Also Vulnerable to Cardinality Explosions

A metric such as:

~~~text
http_requests_total{path="/users/123456",user="alice"}
~~~

explodes label cardinality and leaks identifiers. Prefer:

~~~text
http_requests_total{route="/users/{id}",outcome="4xx"}
~~~

drawn from a bounded list of route templates. Apply the same discipline to trace span names and dashboards.

## 30. Structured Logging: JSON Does Not Automatically Guarantee Privacy

JSON logs offer explicit field boundaries, not automatic sanitization.

**Do not emit:**

~~~json
{
  "request": {
    "headers": "<raw headers>",
    "body": "<raw body>",
    "url": "/reset-password?token=<secret>"
  }
}
~~~

**Prefer:**

~~~json
{
  "event": "request_rejected",
  "request_id": "eaf6d4c6-3d4b-487a-974b-8835f258c64c",
  "method": "POST",
  "route_template": "/reset-password",
  "status_code": 400,
  "reason": "invalid_request"
}
~~~

### Framework-Added Context Fields

An APM or OTel agent may automatically attach `http.url`, `url.full`, `http.target`, or exception attributes depending on version/instrumentation. Inspect **the actual exported payloads** rather than assuming traces are clean just because application JSON logs omit queries.

**Audit all export paths:** stdout/files, sidecar logs, metrics, traces, alert webhooks, crash reports, support tickets, and shared dashboard links.

## 31. Sampling: Reduces Volume Without Fixing Exposure

Under high traffic, logs/traces may be sampled:

| Event category | Collection recommendation | Notes |
|---|---|---|
| Normal successful `GET` | Aggregate metrics + sampled traces | Never capture body |
| 401/403 spikes | Minimal events by route group | No IP/token labels |
| CSRF rejections | Counts by route/method/reason | Never log CSRF token |
| CORS preflight failures | Counts by policy version and outcome | No raw `Origin` or headers |
| Firewall rejections | Counts by rejection category | No raw malicious URI |
| HSTS/CSP deployment regressions | Synthetic checks + sanitized events | Never capture HTML containing PII |
| Rare critical security events | Restricted-access audit event | Never dump full payload automatically |

**Sampling never sanitizes.** A single leaked secret in a 1%-sampled stream is still a breach. Every event must pass allowlisting/minimization before sampling.

### Record Size Limits

Enforce max event size, max field length, and nesting depth before exporting. Never allow a user-controlled header to inflate a log record to megabytes and choke logging queues/collectors. Apply rate limiting and aggregation during error storms.

## 32. Retention, Access Control, and Sensitive Data in Log Storage

A sound log platform needs:

- **Explicit retention:** keep diagnostic logs only long enough for investigation, never indefinitely.
- **Role-based access:** restrict read access to operators who need it; gate export/download separately.
- **Encryption in transit and at rest:** protect pipelines and storage.
- **Log-access auditing:** track who queried/exported records, without duplicating sensitive content inside the audit log itself.
- **Policy-driven deletion/remediation:** maintain workflows to purge leaked secrets across replicas and exports.
- **Data residency and compliance:** follow contract, jurisdictional, sector, and data-class rules; never assume one universal TTL.
- **Dashboard guardrails:** forbid arbitrary unbounded queries or publicly shared snapshot links.

**Masking alone is insufficient if every employee can download full logs.** Even metadata like routes, request IDs, timestamps, and policy decisions reveals system activity; govern access and purpose explicitly.

## 33. Temporary Debugging During Incidents: Time-Boxed Procedure

Before raising log verbosity:

1. Verify whether the bug reproduces with synthetic traffic in staging.
2. Specify the exact logger, instance, route group, event scope, and duration required.
3. Review that framework/custom loggers do not print secrets at that level.
4. Target a canary or constrained instance and avoid capturing live sensitive traffic unless strictly required.
5. Set an automatic TTL/rollback under change control; never leave TRACE running after the incident.
6. Verify actual ingested fields in the collector, not just config files.
7. Separate framework, gateway, and browser causes via request IDs instead of enabling global DEBUG.
8. Afterward, lower the level, review what was collected, and update runbooks.

Temporary targeted setting in staging:

~~~properties
# Illustrative only; NOT a production default.
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
~~~

**If a TRACE logger itself might emit secrets, reject using it in production.** Emit a safer allowlisted diagnostic event or reproduce synthetically instead.

### Dynamic Log-Level Endpoints

Spring Boot Actuator can manage logger levels dynamically depending on config/version. If exposed, require administrative authentication/authorization and network isolation. **Never expose log-level mutation endpoints publicly**; unauthorized users could enable TRACE to trigger data leaks or degrade performance.

## 34. After Sensitive Data Has Been Logged: Deleting Code Lines Is Not Enough

Suppose an app or proxy accidentally logged Bearer tokens or session cookies. Follow an incident-response sequence:

1. **Stop further recording:** disable the offending logger, filter, or access-log field cleanly.
2. **Determine scope:** time window, services, indexes, exports, alert webhooks, backups, and accessors.
3. **Assess sensitivity and replayability:** access/refresh tokens, session IDs, OTPs, credentials, PII.
4. **Revoke/rotate exposed credentials** as warranted and feasible, without pasting exposed tokens into tickets.
5. **Restrict access / quarantine records** per policy; stop sharing raw log exports.
6. **Execute purge/retention handling across copies** under legal/operational rules and document actions.
7. **Notify/escalate** through applicable security/privacy incident channels.
8. **Add regression tests** ensuring the logging pipeline never captures that data class again.

**Never promise "we deleted the logs so the tokens are safe."** Tokens may already have been exported, cached, or read; evaluate revocation and incident scope thoroughly.

## 35. Never Paste Raw Logs into Tickets, Chat, or Support Tools

A risky habit:

~~~text
"Please send me the browser cURL or full request/response HAR so I can debug."
~~~

Raw HAR/cURL exports carry `Authorization`, `Cookie`, `Set-Cookie`, URL tokens, form payloads, and personal data. Replace them with sanitized evidence:

~~~text
Incident: POST /api/profile returns 403
Request ID: <server-generated-id>
UTC time: <timestamp>
Route template: /api/profile
Security decision: csrf_rejected
CSRF state: missing_or_invalid
Environment/build: staging/build-2026.11
Expected behavior: authorized POST with valid CSRF accepted
Actual behavior: 403; request reached Spring security filter
No token, cookie, body or user identifier attached
~~~

If transferring a HAR/log archive to a security team is unavoidable, use an approved channel with verified redaction and strict access/retention controls. Never treat "the user consented to share it" as permission to waive secret protection.

## 36. Servlet Testing: Plant Fake Secrets and Prove the Logger Stays Clean

A thorough test asks not just "did the log include a request ID?" but also: **when the request carries multiple fake secrets, does the log output contain any of them?**

In Spring Boot Servlet, test `SafeHttpRequestLogFilter` directly using Logback's `ListAppender`:

~~~java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class SafeLoggingServletTest {

    @Autowired MockMvc mockMvc;

    @Test
    void neverLogsFakeSecrets() throws Exception {
        String secret = "TEST_SECRET_DO_NOT_LOG_7319";

        Logger logger = (Logger) LoggerFactory.getLogger(
            SafeHttpRequestLogFilter.class
        );
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);

        try {
            mockMvc.perform(post("/api/profile")
                .queryParam("reset_token", secret)
                .header("Authorization", "Bearer " + secret)
                .header("Cookie", "SESSION=" + secret)
                .header("X-CSRF-TOKEN", secret)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"password\":\"" + secret + "\"}"))
                .andReturn();

            String captured = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .collect(Collectors.joining("\n"));

            assertFalse(captured.contains(secret));
            assertTrue(captured.contains("event=http_request_end"));
            assertTrue(captured.contains("request_id="));
            assertTrue(captured.contains("route_template="));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
~~~

**Assumptions:** the test uses Logback, `SafeHttpRequestLogFilter` is registered, and Spring MVC + Spring Security are present. `post("/api/profile")` may return 403/401/404 depending on fixtures; this test **verifies only that single logger's output**, not the whole system. Isolate tests when running in parallel because appenders attach to shared loggers.

### Why Use a Synthetic Sentinel?

You never need real secrets to prove non-leakage. An easily recognizable marker string lets assertions scan log outputs cleanly. **Never use production tokens as test data.**

### Extending Coverage Across the Full Pipeline

A `ListAppender` on one class **cannot see** Tomcat/Nginx access logs, Reactor Netty wiretap, APM agents, trace exporters, or CDNs. In staging E2E tests, query permitted downstream sinks/exports and assert the sentinel appears in zero streams exposed to request data.

## 37. WebFlux Testing: Asynchronous Logging Must Also Leak Zero Secrets

In Reactive apps, send a request carrying fake tokens in query/headers/body and inspect `SafeReactiveRequestLogFilter` output:

~~~java
String secret = "TEST_SECRET_DO_NOT_LOG_7319";

webTestClient.post()
    .uri(uriBuilder -> uriBuilder
        .path("/api/profile")
        .queryParam("reset_token", secret)
        .build())
    .header("Authorization", "Bearer " + secret)
    .header("Cookie", "SESSION=" + secret)
    .header("X-CSRF-TOKEN", secret)
    .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
    .bodyValue("{\"password\":\"" + secret + "\"}")
    .exchange()
    .expectStatus().is4xxClientError();
~~~

This snippet assumes the route requires authentication/CSRF so the status is 4xx. **Bind `WebTestClient` to the real application context with active `WebFilter`s and `SecurityWebFilterChain`**, not just a standalone controller.

### Asserting Reactive Logs

Attach an isolated test appender and synchronize on a completion signal/latch or await helper rather than guessing with `Thread.sleep(...)`. Verify:

- An `http_request_end` event exists with request ID and method.
- The sentinel is absent from both formatted messages and structured arguments.
- No other filter appended raw URI/query/headers/body.
- MDC/context never mixes IDs between concurrent requests.
- On cancellation, the event records `signal=CANCEL` or a normalized outcome without logging raw `Throwable`s.

**Note:** `WebTestClient` tests only capture in-process sinks; exporters, tracing, and edge proxies still require separate pipeline regression.

## 38. Negative Tests: Preventing Log Injection and Overflow

Safe-environment synthetic test cases:

| Case | Synthetic input | Expected result |
|---|---|---|
| Bearer token in header | `Authorization: Bearer TEST_SECRET...` | Zero secret in logs |
| Session cookie | `Cookie: SESSION=TEST_SECRET...` | Zero cookie value |
| CSRF token | `X-CSRF-TOKEN: TEST_SECRET...` | Only state/reason enum |
| Query token | `?reset_token=TEST_SECRET...` | No raw query |
| Path with synthetic email | `/users/user@example.invalid` | Only route template or `UNMAPPED` |
| JSON password | `{"password":"TEST_SECRET..."}` | Body never logged |
| Synthetic multipart upload | File content containing sentinel | Payload and sensitive filename not logged |
| Synthetic exception message | Exception embedding sentinel | Exception text not logged |
| `User-Agent` with newline | Control-character string | Raw `User-Agent` not logged; no forged records |
| Oversized `X-Request-ID` | Long malformed characters | Server regenerates or rejects; never echoes raw value |
| Client-supplied trace baggage | `baggage: user=...` | Raw baggage excluded from logs/metrics |
| CORS `Origin` with PII subdomain | `https://user123.example.test` | Only allowed/rejected/policy group logged |
| CSP `blockedURI` with query | Synthetic URL carrying sentinel | Full `blockedURI` never stored |
| 401/403/404/500 | Diverse response paths | Safe logging never bypassed |
| Concurrent requests | Distinct request IDs | Metadata/MDC never mixed |
| High-rate error burst | Hundreds of synthetic errors | Rate-limited/sampled; no memory spike |

**Use synthetic values exclusively**, and never send traffic against unauthorized targets. When testing container/firewall 404/400 rejections, app-filter events may not exist; verify proxy/container sinks instead.

## 39. Keeping Functional Security Tests Secret-Free

Functional Spring Security tests must still assert exact protection behavior:

### Servlet/MockMvc

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

// Authenticated user without CSRF -> denied per Servlet session config.
mockMvc.perform(post("/api/profile")
        .with(user("lab-user").roles("USER")))
    .andExpect(status().isForbidden());

// User + valid CSRF -> lab endpoint returns 204 if authorized.
mockMvc.perform(post("/api/profile")
        .with(user("lab-user").roles("USER"))
        .with(csrf()))
    .andExpect(status().isNoContent());
~~~

### Reactive/WebTestClient

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

webTestClient.mutateWith(mockUser("lab-user").roles("USER"))
    .post().uri("/api/profile")
    .exchange().expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("lab-user").roles("USER"))
    .mutateWith(csrf())
    .post().uri("/api/profile")
    .exchange().expectStatus().isNoContent();
~~~

These snippets assume the demo endpoint exists and returns `204` on valid requests; match your real controller, body, and auth setup. **Never use production usernames** or log injected test principals. Spring Security test helpers simulate auth/CSRF; they **do not prove a real browser fetched a token and transmitted session cookies properly**.

### Log Safety Tests and Functional Tests Are Orthogonal

A passing `POST no CSRF -> 403` test does not prove logs are secret-free. A passing secret-free log test does not prove CSRF is enabled. **You need both security-behavior tests and telemetry-minimization tests.**

## 40. Catching Secrets in Log Exports: Test the Pipeline, Not Just Source Code

In staging using synthetic requests:

~~~text
Synthetic client
  -> HTTPS edge / WAF / gateway
  -> Spring (Servlet or WebFlux)
  -> stdout / file / sidecar / collector
  -> log index / metrics / tracing backend
  -> alert webhook / dashboard / export
~~~

Verify a synthetic sentinel string across every accessible destination:

1. Application logger.
2. Container/Netty access logs.
3. Edge/CDN/WAF/Gateway logs.
4. APM/traces/spans, baggage/attributes.
5. Error-reporting platform.
6. Alert messages and automated tickets/workflows.
7. Raw exports/data lakes/archives/backups per process.

**Never paste raw log exports into chat** for review; report `sentinel_found=true/false`, location, and the sanitized field type instead.

### Clear PASS Criterion

> Zero secret sentinels appear in any listed sink; events retain timestamps, event codes, request IDs, route templates, statuses, and outcomes sufficient for diagnosis; 401/403/CSRF/CORS and other defenses remain active.

Any unchecked sink must be recorded as **NOT VERIFIED**, never rolled into an overall pass claim.

## 41. Tracing a Production 403 Without Capturing Full Payloads

Suppose the backend receives a `POST` and returns 403:

~~~text
request_id=req-safe-001
time=2026-11-26T12:20:00Z
method=POST
route_template=/api/profile
status=403
~~~

The runbook proceeds as follows:

1. Determine whether the actual response came from CDN/WAF, Spring Security, or the application.
2. Check `upstream_reached=true` in gateway logs by request ID.
3. Locate a `csrf_rejected`, `authorization_denied`, or `cors_rejected` event emitted by the corresponding component.
4. If CSRF: confirm `present/missing/invalid` diagnostic state without requesting the token value.
5. If authorization: inspect policy ID and required authority **class** without dumping JWT claims.
6. If CORS: compare origin policy outcome with preflight method/header classifications.
7. If no Spring event exists: inspect edge/HTTP firewall/container.
8. Reproduce using **synthetic** credentials/tokens and re-measure after the fix.

**Never ask users to send DevTools screenshots showing `Cookie` or `Authorization`.** If a user session is affected, ask for timestamp, status, and server-returned request ID; operators investigate using sanitized logs.

## 42. Scenario A — Enabling DEBUG for a CSRF 403 Ends Up Logging Tokens

**Symptom:** After a deploy, `POST /api/profile` returns 403. A developer adds:

~~~java
// ANTI-PATTERN: risks exposing session/CSRF secrets.
log.debug("headers={}", request.getHeaderNames());
log.debug("csrf={}", request.getHeader("X-CSRF-TOKEN"));
log.debug("body={}", requestBody);
~~~

Even logging header names reveals mechanisms in use, while the primary exposure here is gratuitously logging **token values and bodies**.

### Sufficient Diagnosis

~~~text
event=csrf_rejected
request_id=...
method=POST
route_template=/api/profile
csrf_state=missing
status=403
~~~

Reproduce with `MockMvc` with and without `with(csrf())`, confirming the filter/handler makes the right call. Avoid grabbing a live token to "check if they match"; if distinguishing missing vs invalid is required, rely on a test-environment error-handler enum.

**Fix:** remove all raw header/body logs, retain only the reason event, run sentinel checks against logger and collector, and never turn off CSRF just to get a 200.

## 43. Scenario B — CORS Preflight Fails While Operators Log Origin and Every Header

**Symptom:** Browser reports a CORS error when staging frontend calls the API. Spring receives `OPTIONS`; occasionally the proxy returns 401 or 403.

**Mistake:** dumping all request and response headers including `Cookie`, `Authorization`, and arbitrary `Origin`, then assuming every 403 is a role failure.

### Safe Diagnosis

~~~text
event=cors_preflight_evaluated
request_id=...
route_group=api
requested_method=POST
origin_policy=rejected
method_policy=accepted
header_policy=accepted
status=403
source=spring_cors_processor
~~~

If 401 came from a Basic entry point, log:

~~~text
event=authentication_required
request_id=...
method=OPTIONS
chain=api
status=401
~~~

**Proper fix:** verify whether preflight was blocked ahead of CORS or properly rejected by the CORS processor. Keep an `Origin` allowlist, permitting only reviewed origins/methods/headers; never record `Cookie`/`Authorization` in preflight logs or fall back to wildcards.

## 44. Scenario C — Browser CSP Blocks a Script While Spring Sees Zero Requests

**Symptom:** A page button stops working after enabling CSP, and the Spring controller sees no `POST`.

When browser CSP blocks an inline bootstrap script, **no `POST` occurs to log**, and no `POST` CSRF rejection happens. Record:

~~~text
event=csp_violation
disposition=enforce
effective_directive=script-src-elem
resource_class=inline_script
page_group=checkout
policy_version=csp-v12
~~~

Never record full `document-uri` queries, `blocked-uri`, `script-sample`, or whole inline scripts. When using nonces, verify the **CSP header and HTML of the same document response** in the lab; never log production nonces.

**Proper fix:** fix nonce/template/policy or script loading and test both allowed and blocked scripts in a browser. Never add `'unsafe-inline'` just to make the button work again.

## 45. Scenario D — Missing HSTS Behind a Reverse Proxy Leads to Logging Raw Forwarded Headers

**Symptom:** Browsers connect over public HTTPS, yet Spring sees `request.isSecure()==false` and omits HSTS.

**Mistake:** dumping raw client-supplied `Forwarded`/`X-Forwarded-*` headers into logs as ground truth, or blindly trusting `X-Forwarded-Proto: https` from any sender.

### What to Measure

~~~text
event=hsts_policy_mismatch
public_tls=true
upstream_transport=http
app_secure_detection=false
hsts_writer_expected=true
response_hsts_present=false
policy_owner=spring
~~~

Values must come from **verified measurements and trust boundaries**, never untrusted client headers. Compare public HTTPS responses, proxy settings, Boot's forwarded strategy, and the matched chain.

**Proper fix:** configure trusted forwarding or consistent edge-owned HSTS while preserving cookie `Secure`, CSP, and CSRF.

## 46. Scenario E — HTTP Firewall Rejects Requests Before Application Filters

**Symptom:** Clients get 400, the application logger records zero events, and operators want to enable raw request capture.

**Investigation:**

1. Determine whether the 400 came from CDN, WAF, container HTTP parser, or Spring `RequestRejectedException`.
2. Inspect the sanitized rejection category at the layer that rejected it without requesting raw URLs.
3. If the request never reached Spring, application `MDC`/filters **cannot** assign a request ID; correlate via the edge ID.
4. Reproduce using a synthetic URL in a lab and check test logger categories and status codes.
5. Never weaken `StrictHttpFirewall` or permit malformed paths just to stop log gaps.

Example record:

~~~text
event=http_request_rejected
source=container_parser
reason_class=invalid_request_target
status=400
edge_request_id=...
~~~

**Not every 400 is the firewall:** controller validation and malformed JSON also return 400. Always identify the component generating the response.

## 47. Scenario F — Proxy Access Logs Capture Reset Tokens Despite Clean Spring Logs

**Symptom:** The app uses route templates and avoids logging bodies, yet an external log collector still surfaces a password-reset URL containing a token.

**Possible causes:**

- Nginx/Apache access logs record raw request lines.
- CDN logs full URLs/queries.
- Tracing auto-instrumentation attaches `url.full` or `http.target`.
- Alerts embed raw exception messages with URLs.
- Customer-support HAR exports carry query strings.

**Fix:** audit **at every emitter** and exporter; replace raw URLs with route groups, strip queries/route params, adjust trace semantic attributes per instrumentation version, and run an E2E synthetic sentinel test. If real tokens hit logs, run incident response and token revocation per severity.

Never claim logging is safe solely because a Spring filter unit test passed.

## 48. Scenario G — Concurrent WebFlux Requests Mix Up MDC

**Symptom:** Two unrelated requests share the same request ID in downstream logs even though gateway IDs are distinct. A custom `WebFilter` used a mutable singleton or raw MDC without propagation/cleanup.

**Cause:** Reactor hops threads across publishers; `ThreadLocal` does not align with exchange lifetimes. Any MDC value left on an event-loop thread leaks into the next request running there.

### How to Fix

- Generate IDs per exchange and store them in a `ServerWebExchange` attribute or Reactor `Context`.
- Use properly configured Micrometer/OTel context propagation; never attach tokens to `ThreadLocal`.
- Clean up MDC across lifecycle and scheduler/thread boundaries in any custom integration.
- Test concurrent requests, cancellation, errors, and timeouts.
- Never reuse session IDs as correlation IDs for "stability."

Mixed request IDs do not just confuse debugging; they can invalidate forensic/audit conclusions about user actions.

## 49. Diagnostic Table by Missing or Leaked Data Location

| Symptom | Likely source | Quick check |
|---|---|---|
| App 403 with only a generic log | Missing event classifier | Log CSRF/authz/CORS reason enums |
| Logs show `Bearer` despite clean app logger | Framework TRACE, proxy, APM | Run synthetic secret across full pipeline |
| Tokens exposed in URL access logs | Raw request line/query | Update access-log pattern and source fields |
| Cookies appear in distributed traces | HTTP-header tracing capture | Audit span attributes and exporters |
| CSP reports contain query tokens | Raw document/blocked URIs | Allowlist collector fields and strip queries |
| No Spring event, browser sees 403 | Edge/WAF blocked upstream | Check edge request ID and `upstream_reached` |
| HTTP 400 with no Spring logs | Pre-app container parser/firewall | Inspect sanitized parser/edge logs |
| 401 logged as bad password | Wrong authentication categorization | Emit entry point/mechanism enums |
| User-injected newline in request ID | Trusting raw `X-Request-ID` | Generate server-side or validate at ingress |
| WebFlux logs swap request IDs | Broken `ThreadLocal` MDC | Test Reactor `Context` under concurrency |
| Enabling TRACE causes log storm | Overly broad debug, zero sampling | Target specific logger with strict TTL |
| App omits `Origin` but CDN logs it | Separate edge policy | Audit CDN fields and retention |
| Tracing baggage contains email | Unallowlisted baggage keys | Drop/restrict metadata keys |
| Metrics explode to millions of series | Raw paths/user IDs as labels | Use route templates and fixed enums |
| Access log lacks route templates | Container sits before MVC mapping | Rely on separate app structured events |
| 500 logs dump stack traces with bodies | Raw exception logging | Use sanitized error codes and bounded diagnostics |
| Secrets leak via alert webhooks | Alerts forward raw log lines | Use sanitized event schemas and webhook payloads |
| Logs shared outside authorized group | Weak access/export controls | Invoke incident response and rotate secrets if needed |

### When Is User Identity Actually Required?

Certain audits require subject linkage. Even then, that **never justifies directly logging session tokens**. Design a dedicated data classification: a stable pseudonymous identifier if genuinely required, key management/rotation, retention limits, and strict access controls while honoring privacy duties. For diagnosing CSRF or CORS errors, identity linkage is normally unnecessary.

## 50. Eight-Step Secret-Free Diagnostic Runbook

~~~mermaid
flowchart TD
    A[HTTP/browser security incident] --> B[Identify request ID and public outcome]
    B --> C{Did Spring receive request?}
    C -- No --> D[CDN/WAF/proxy/parser sanitized event]
    C -- Yes --> E[Route template, selected chain, decision enum]
    E --> F{Failure type?}
    F --> G[401 auth; 403 authz/CSRF/CORS; 400 firewall]
    F --> H[CSP/HSTS/header/session/browser]
    G --> I[Reproduce with synthetic credentials/tokens]
    H --> I
    D --> I
    I --> J[Test security behavior and log leakage]
    J --> K[Smallest fix and verify all telemetry sinks]
~~~

### Step 1 — Capture Symptoms Without Requesting Dumps

Gather UTC timestamp, HTTP method, public hostname/path **by route group**, status code, user-visible error, and **server/edge-generated** request ID. Never ask users for credentials, raw HAR files, or DevTools cookie screenshots.

### Step 2 — Identify Which Layer Generated the Response

Browser CSP can block pre-network; gateways/WAFs can block pre-Spring; Spring Security can block pre-controller. Compare public response, edge upstream status, and Spring events. Never enable DEBUG everywhere just because an app log is missing.

### Step 3 — Pinpoint the Defense Layer from the Event

Look specifically for:

- 401: authentication mechanism/entry point.
- 403: CSRF, authorization, CORS processor, or edge rule.
- 400: input validation, parser, or firewall.
- Browser CSP: directive, disposition, policy version.
- HSTS/CSP header mismatch: HTTPS public response, proxy/chain/policy owner.

Record only fixed **reason classes**; never store tokens, user IDs, or raw URLs for grouping.

### Step 4 — Correlate Hops Safely

Use controlled request/trace IDs. If client IDs are untrusted, generate fresh IDs at the edge or app; in distributed systems, document ID-to-trace mapping. Never use `Cookie` or token hashes as "correlation keys."

### Step 5 — Reproduce with Synthetic Data

Construct synthetic sentinel tokens/cookies/bodies in staging and test OPTIONS, POST, login, CSRF, CORS, and browser CSP. Never reproduce with production secrets or raw customer requests.

### Step 6 — Collect Minimal Logs at the Right Place

Log event code, route template, status, policy/chain version, timestamps, and latency. If verbosity must rise briefly, bound logger, instance, TTL, and fields, and review output. Never turn on full HTTP body/wiretap dumps.

### Step 7 — Verify Both Security Behavior and Telemetry Cleanliness

Confirm security rules hold: anonymous requests get denied appropriately, valid CSRF tokens pass, disallowed origins stay rejected by CORS. Simultaneously confirm **zero sentinel secrets appear** in any in-scope log, metric, trace, alert, or export.

### Step 8 — Hand Off and Tear Down Debug Settings

Restore normal log levels, revoke temporary permissions, and document a sanitized incident summary, retention, and verified scope. If any real credential entered logs, initiate the security/privacy incident procedure—never mark the issue resolved merely because code changed.

## 51. Anti-Patterns: Logging Habits Riskier Than the Outage

| Mistake | Risk | Right approach |
|---|---|---|
| `log.info("request={}", request)` | Wrapper/`toString` may include raw input | Schema allowlist, route template |
| Printing all request headers | Captures Bearer, Cookie, CSRF/API keys | Policy outcomes and header-presence enums |
| Printing body to debug CSRF | Captures passwords, PII, uploads | CSRF filter reason class |
| Logging 4xx/5xx response bodies | Exposes user info and stack traces | Sanitized error code/status |
| Logging `SecurityContext`/`Authentication` | Exposes principal/credentials/details | Event code and mechanism |
| Logging `Exception.getMessage()` everywhere | Embeds URLs/queries and rejected values | Allowlisted enums/classes |
| Logging raw URL query strings | Exposes OAuth code/state, reset tokens | Route template or route group |
| Enabling `logging.level.root=TRACE` prod-wide | Unbounded volume and data capture | Targeted logger with strict TTL |
| Enabling Netty HTTP body wiretap | Dumps streaming payloads and secrets | Safe Reactive event metadata |
| Using session cookie as correlation ID | Exposes sessions and adds linkability | Random request ID |
| Trusting raw client `X-Request-ID` | Log forging and input injection | Generate/validate at trust boundary |
| Adding raw userId/path to metrics | High cardinality and PII | Route templates and fixed labels |
| Feeding raw CSP reports into analytics | Captures sensitive URLs/code samples | Schema allowlist and privacy filtering |
| Pasting HAR files in public tickets | Leaks secrets/PII in headers/body | Sanitized evidence only |
| Relying on post-emit regex scrubbing | Upstream sinks already saw secrets | Avoid collecting at the source |
| Hashing JWTs/tokens for long-term logs | Linkability and token fingerprint risks | Avoid token-derived log IDs by default |
| Turning on DEBUG to prove missing roles | Framework may log identities | Authorization reason class |
| Exposing Actuator loggers publicly | Attackers can flip TRACE on | Admin-only auth and network rules |
| Disabling CSRF/CORS/firewall to quiet errors | Destroys HTTP/browser protection | Fix policies at the right layer |
| Keeping logs indefinitely "just in case" | Expands breach radius and liability | Purpose-bound retention |
| Testing only app logger output | Misses CDN/WAF/tracing exports | E2E telemetry sentinel tests |
| Disabling logging completely to stay safe | Blind to attacks and outages | Minimal secret-free events |

**The goal is not "zero logs."** The goal is **explaining every security decision with minimal data**, sufficient for triage, testing, and operations without creating a second credential vault.

## 52. Capstone Lab: Building Secure Diagnostics for Servlet and WebFlux

### Lab Environment

Create two independent Spring Boot variants:

~~~text
Servlet:
  GET  /api/public/ping
  GET  /api/private
  POST /api/profile       (session + CSRF in lab)

Reactive:
  GET  /api/public/ping
  GET  /api/private
  POST /api/profile       (reactive security)

Infrastructure:
  Simulated HTTPS staging reverse proxy/WAF
  Collector/test sink for logs + traces
  Controlled browser automation environment
~~~

These endpoints and infrastructure are **illustrative**, not existing production endpoints. Use test accounts/credentials and synthetic payloads exclusively.

### Required Tasks

1. **Schema design:** define event codes for authentication required, authorization denied, CSRF rejected, CORS preflight rejected, request rejected, and header policy mismatch.
2. **Servlet:** add `SafeHttpRequestLogFilter` or equivalent instrumentation capturing only request ID, method, route template, status, and duration.
3. Clean up MDC request IDs inside `try/finally`; verify back-to-back requests never cross-contaminate IDs.
4. **Reactive:** use `SafeReactiveRequestLogFilter` with exchange attributes and Reactor `Context`; test concurrent requests and cancellation.
5. **Auth/CSRF:** verify anonymous private `GET` is blocked, `POST` without CSRF returns 403 in the lab flow, and valid `POST` succeeds; events hold only reason classes.
6. **CORS:** send `OPTIONS` from both allowed and disallowed origins. Events must distinguish policy denials from early auth rejections.
7. **HTTP firewall:** send a synthetic malformed URL in the Servlet lab; if the container rejects pre-app, locate the sanitized edge/container event rather than expecting a Spring log.
8. **CSP:** trigger a violation from an inline script missing a nonce in the browser lab and extract `effectiveDirective`/`disposition` without storing full document URLs/queries.
9. **HSTS:** terminate TLS behind the proxy; measure public HTTPS STS and secure-detection state without logging raw `Forwarded` headers.
10. **Access logs:** enable a safe Tomcat pattern (when using Servlet Tomcat); confirm proxy/CDN log fields omit query strings.
11. **Sentinel test:** inject the same synthetic secret into `Bearer`, `Cookie`, CSRF header, query, and body; assert zero occurrences across logs, appenders, and trace exports.
12. **Log injection:** send `X-Request-ID` with newlines/oversized strings alongside synthetic `User-Agent`/custom headers; confirm no forged records appear.
13. **Metrics labels:** measure 401/403 by route template and outcome with zero user IDs, raw paths, or token fingerprints.
14. **Tracing:** ensure valid trace IDs propagate across the gateway without forwarding raw sensitive baggage.
15. **Incident drill:** temporarily raise one scoped logger in staging, revert it, and verify collector fields.
16. **Handoff:** document audited sources/sinks, retention/access policies, and any `NOT VERIFIED` gaps.

### Acceptance Table

| Criterion | PASS condition |
|---|---|
| CSRF 403 diagnosed | `csrf_rejected` event logged without any token |
| Authentication vs authorization distinguished | Appropriate reason/entry-point class emitted |
| CORS preflight diagnosed | Origin/method/header allowlist outcomes logged without raw headers |
| HTTP firewall / edge rejection | Rejecting layer and sanitized category identified |
| CSP/HSTS diagnosed | Policy version and status/secure flags captured without raw URL/query |
| Request correlation | Random server request ID, never cookies or raw client values |
| MVC route representation | Route template or `UNMAPPED`, never user paths |
| WebFlux propagation | Concurrent requests never mix contexts |
| Token sentinel | Absent from every audited sink |
| Logging controls | TTL, RBAC, and retention documented |
| Security regression | 401/403/CSRF/CORS/firewall continue functioning properly |
| Reporting | Tickets hold sanitized evidence only; gaps explicitly listed |

### Sample Incident Report

~~~text
Incident type: CSRF rejection spike
Environment: staging
Time range (UTC): 2026-11-26 12:00–12:15
Service: SPRING_SECURITY_HTTP_PROTECTION
Route group: account_api
Affected operation: POST /api/profile
Event code: csrf_rejected
Observed status: 403
Observed count: synthetic test 12
Correlation: server-generated request IDs
Sensitive material collected: none
All test sinks checked: application, proxy, trace, alert
Unverified sinks: none in this lab
Remediation: restore browser CSRF token bootstrap
Post-fix behavior: valid CSRF -> expected success; invalid -> 403
Log-leakage regression: PASS
~~~

**Never copy these sample numbers verbatim into a real incident report.** They illustrate format and synthetic lab values only.

## 53. Self-Check Questions

1. What minimal data suffices to diagnose a CSRF 403 without capturing the token?
2. Why can `request.getRequestURI()` be sensitive even without a query string?
3. How does a route template differ from a raw path when URLs contain user IDs?
4. When a security filter rejects before the controller, how should you log the route without a resolved template?
5. Why is logging full `Authorization` and `Cookie` dangerous even if DEBUG stays on for just a few minutes?
6. Why do client headers such as `Origin`, `Referer`, and `User-Agent` still need review before logging?
7. How can a client-supplied request ID cause log forging?
8. Why is a request ID not a session ID and never usable for authorization?
9. What cleanup is mandatory when using `MDC` in Servlet?
10. Why is raw thread-local `MDC` unsuitable by default in WebFlux Reactor?
11. What guarantees do `ServerWebExchange` attributes and Reactor `Context` provide?
12. If `doFinally` observes an `UNKNOWN` status, should your code invent a final HTTP status?
13. Why does enabling framework TRACE not guarantee sanitized logs?
14. Which layers can produce an HTTP 403?
15. If a WAF returns 403 before Spring, where should you look for the event?
16. What types of sensitive information can a CSP violation report contain?
17. Which flags diagnose missing HSTS behind a proxy without logging raw `Forwarded` headers?
18. Why doesn't investigating CORS preflight require `Cookie` or `Authorization` values?
19. Where can default access logs leak password-reset or OAuth tokens?
20. Why doesn't a `Logback ListAppender` test on a single class prove the entire logging pipeline is safe?
21. In which request locations should a synthetic secret sentinel be planted?
22. How do you verify concurrent WebFlux requests never cross-contaminate request IDs?
23. Why is hashing tokens rarely a good default logging strategy?
24. How can a simple redaction regex miss secrets?
25. How do high-cardinality metric labels affect both PII exposure and system performance?
26. Does sampling make a secret-bearing log safe?
27. What role do retention and RBAC play even when logs are already sanitized?
28. If live tokens were written into a SIEM, what actions are required beyond fixing code?
29. Why shouldn't users be asked to send raw HAR/cURL captures for diagnosis?
30. What criteria must pass before declaring a system's security diagnostics safe?

## 54. Key Takeaways

**Collecting essential logs without recording tokens or sensitive content** means designing observability around **allowlisted metadata**: request/trace ID, event code, route template, method, status, duration, selected security chain, and decision reason. Diagnosing 401/403, CSRF, CORS/preflight, HTTP firewall, CSP, HSTS, and sessions never requires passwords, Bearer tokens, `Cookie`/`Set-Cookie`, CSRF tokens, raw URLs/queries, request/response bodies, or `Authentication`/`Exception` objects.

In **Servlet**, use request-scoped correlation and cleaned-up MDC while accounting for `HeaderWriterFilter`/`FilterChainProxy`, MVC handler mapping, filter registration, and Servlet async boundaries. In **Reactive/WebFlux**, rely on `ServerWebExchange`, Reactor `Context`, or verified context propagation instead of assuming `ThreadLocal` MDC follows event-loop hops. Both stacks need safe structured events at decision points rather than broad DEBUG/TRACE output.

**Security logging is an end-to-end problem:** browser → CDN/WAF/gateway → HTTP parser/container → Spring Security → application → logs/metrics/traces/APM/alerts/exports. A secret excluded from the application logger can still leak through access logs, CSP reports, trace attributes, or support tickets. Verify reality with synthetic sentinel tests, enforce retention and access controls, and keep incident response ready.

Within `SPRING_SECURITY_HTTP_PROTECTION`, a diagnostic setup succeeds when operators **see clearly which defense layer rejected a request** without harvesting secrets—while authentication, authorization, CSRF, CORS, security headers/CSP/HSTS, HTTP firewall, and session protections **all remain fully enforced**.
