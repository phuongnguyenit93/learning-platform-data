# Monitoring CSRF Failures and Distinguishing Integration Bugs from Anomalous Requests

## Objectives and Operational Context

In the **Operations and Monitoring** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** service, Spring Security protects HTTP and browsers through **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection**. An application with **`CsrfFilter`** enabled on Servlet or **`CsrfWebFilter`** on Reactive/WebFlux still needs visibility into **why requests are rejected** so it can block genuine CSRF while avoiding breaking legitimate users with integration bugs.

For instance, a cross-site request without a token and an SPA that failed to refresh its token after login may both receive **403 Forbidden**. Looking only at a rising 403 count and disabling CSRF turns an integration bug into a vulnerability. Conversely, treating every 403 as an attack causes operations teams to overlook broken `SameSite` cookies, CORS preflight failures, raw/XOR token mismatches, or session loss after an upgrade.

This lesson walks through the workflow: **classify → collect safe signals → compare baselines → inspect browser/gateway/filter chain → resolve incident or rollback**. It applies to API/SPA, form login, Servlet, Reactive, and multi-instance setups behind proxies/CDNs.

After completing this lesson, you will be able to:

1. Distinguish **missing/invalid CSRF token** errors from authorization 403s, authentication 401s, CORS preflight failures, HTTP firewall rejections, and gateway rejections.
2. Trace token lifecycles across sessions, login/logout, deferred tokens, raw repository tokens, and XOR-masked representations.
3. Identify frontend/backend integration bugs and anomalous traffic patterns without **inferring attack intent from a single request**.
4. Design structured events, dashboards, and alerts with **low-cardinality labels** that never leak CSRF tokens, Cookies, JWTs, or session IDs.
5. Instrument and test Servlet/Reactive stacks while understanding the limits of 403-only observers and exception-class instrumentation.
6. Build MockMvc, WebTestClient, browser/edge, and canary probe scenarios to prove protections remain active.
7. Use runbooks for investigation, incident classification, operational coordination, and safe rollbacks.

## 1. HTTP 403 Does Not Equal CSRF: Identify the Layer Making the Decision

CSRF exploits the browser's automatic attachment of **ambient credentials**, typically session cookies, to requests. For state-changing methods, Spring Security requires a CSRF token fetched by the legitimate page and **explicitly submitted** via a header or form field.

An HTTP 403 can originate from several layers.

| Symptom | Possibility | What to Verify |
| --- | --- | --- |
| **403 due to CSRF** | Expected token missing, actual token mismatched or missing | CSRF exception category, token lifecycle, repository/handler |
| **403 due to authorization** | Authenticated user lacks role/scope/ownership | Non-CSRF `AccessDeniedException`, authorization audit |
| **401 Unauthorized** | Unauthenticated, invalid session/JWT | `AuthenticationEntryPoint`, credential state |
| **302 redirect to login** | Form-login flow instead of JSON API response | `Location`, `Accept`, security chain |
| **CORS error** | `OPTIONS` gets 401/403, wrong allow headers/origin | Browser Network, `OPTIONS`, and CORS headers |
| **400/RequestRejected** | HTTP firewall, URL decoding/path normalization | Scrubbed firewall/gateway logs |
| **404/405** | Route/method outside API contract | Controller mapping, gateway rewrite |
| **429/503** | Rate limit/WAF/overload | Gateway status, WAF decision |
| **Custom 419/440** | Custom system signaling session/CSRF expiry | Not a default Spring Security status |

Spring Security **does not use 419 by default** for expired CSRF. Most setups return **403**. Never build dashboards assuming every 403 is `CsrfFilter` or every 419 is CSRF.

### 1.1. MissingCsrfTokenException and InvalidCsrfTokenException

In Servlet Spring Security, two subclasses commonly appear:

- **`MissingCsrfTokenException`**: no matching expected CSRF token exists in the repository along the request path. **Do not assume for certain** that the frontend failed to send a token.
- **`InvalidCsrfTokenException`**: the actual CSRF token fails validation against the expected token (including when actual is absent while expected exists).
- **`CsrfException`**: common CSRF base exception, useful for separating CSRF from authorization 403s.

Accordingly, metric names should stay neutral: **`missing_expected_token`**, **`invalid_or_missing_actual`**. A boolean **`csrf_header_present`** (true/false) can help, provided **the header value is never recorded**.

In Reactive, `CsrfWebFilter` and exception handling flow through WebFilters/`ServerAccessDeniedHandler` depending on version. Use **`WebTestClient` to verify which handler actually catches the error** rather than assuming every 403 follows one path.

### 1.2. A Single Denial Does Not Prove Who Is an Attacker

A CSRF denial means **the request failed CSRF validation**, not proof of malicious intent. Likewise, a request with a valid CSRF token does not prove sufficient authorization, absence of XSS, or absence of business fraud.

An operational event can carry:

~~~text
decision=denied
security_control=csrf
reason=invalid_or_missing_actual
confidence=confirmed_by_csrf_handler
suspected_abuse=unknown
~~~

Escalate suspicion only from **multiple independent signals**: request patterns, rates, WAF signals, origin context, session state, multi-route probing attempts, and behavioral telemetry. Avoid labeling `"attack confirmed"` from a single 403.

## 2. Request Path and Observation Points

~~~mermaid
flowchart TD
    A["Browser / SPA"] --> B["CDN, WAF, gateway"]
    B --> C{"Preflight?"}
    C -->|Yes| D["CORS processing"]
    C -->|No| E["Spring Security chain"]
    D --> E
    E --> F{"Unsafe request matches CSRF matcher?"}
    F -->|No| G["Authn, authz, and application"]
    F -->|Yes| H["Load expected + resolve actual token"]
    H --> I{"Token accepted?"}
    I -->|No| J["CSRF denied + safe audit"]
    I -->|Yes| G
    J --> K["Response 403"]
    G --> L["Business response"]
~~~

Actual ordering depends on the security chain, matchers, CORS configuration, and framework version; the diagram depicts **logical responsibilities**, not an invariant filter order.

### 2.1. Four Places to Cross-Check

1. **Browser:** preflight, response status, blocked cookies, fetch credentials mode, token refresh, CSP `connect-src`, JS errors.
2. **Gateway/edge:** method/route template, WAF decision, redirects, path rewrites, CORS headers, and release/region.
3. **Spring Security:** CSRF exception category when properly instrumented, authentication/authorization decisions, security chain, and session-present flag.
4. **Business layer:** whether state changed prior to denial, login/checkout completion rates, and request idempotency.

If the browser reports a CORS error, the backend may **never have received the actual POST**. If the gateway emits 403, the app may **have zero `CsrfException`s**. If the app emits 403, it cannot tell by itself whether the browser saved the cookie.

### 2.2. Correlation IDs Independent of Tokens

~~~text
timestamp=...
request_id=req-86b7
release=r52
method=POST
route=/api/orders
status=403
control=csrf
reason=invalid_or_missing_actual
~~~

Correlation IDs must be generated and managed independently; never use CSRF tokens, `JSESSIONID`, or JWTs as request IDs, metric labels, tracing baggage, or log context. If accepting request IDs from clients, validate length and characters to prevent log injection or cardinality explosions.

## 3. Integration Bug or Anomalous Request: Compare Patterns, Not Single Statuses

### 3.1. Signals Pointing Toward an Integration Regression

- CSRF 403s spike **right after a frontend/backend/gateway release**.
- Concentrated on **one legitimate flow**, such as `POST /api/profile` after login or `POST /logout`.
- Isolated to one client version/browser while other versions succeed.
- `GET /api/csrf` fails to return a valid token, fails to materialize a deferred token, or is CDN-cached.
- The SPA reuses stale tokens after session rotation, login/logout, session timeout, or account switching.
- `X-CSRF-TOKEN`/`X-XSRF-TOKEN` headers are skipped by an interceptor or sent under the wrong header name.
- CORS `OPTIONS` omits custom headers or redirects to login.
- The browser does not send the session cookie due to `SameSite`/`Secure`/`Domain`/`Path`/credentials.
- Raw tokens from an XSRF cookie clash with an XOR-masked request handler after a Spring Security upgrade.
- Pod A succeeds while Pod B returns 403 due to session store/config drift.
- An older tab holds a stale token or a delayed `GET` token response overwrites a newer token.

These are **hypotheses**, not conclusions. A malicious actor can also generate traffic coinciding with a deploy; inspect browser behavior, code, revisions, and state history.

### 3.2. Signals Warranting Investigation as Anomalous Traffic

- Many unsafe requests targeting multiple endpoints without preceding `GET`/bootstrap flows.
- Probing obsolete routes, admin paths, strange path encodings, or contract-invalid methods.
- CSRF denials appearing alongside 401s, authorization 403s, `RequestRejectedException`s, and WAF alerts.
- High request rates, repeated retries after denials, or automation fingerprints.
- `Origin` or `Referer` outside trusted browser apps; **these headers can be absent or spoofed**, so never rely on them alone.
- High-volume POST attempts without any session or cookie.
- Anomalies skewed by route group/region/client class rather than matching a frontend release pattern.

**Never use IP, country, or `User-Agent` alone as behavioral proof**: NAT/proxies and client libraries cause false positives, and attackers rotate them easily.

### 3.3. Triage Classification Matrix

| Observation | Priority Hypothesis | Next Check |
| --- | --- | --- |
| 403 after SPA release, single route | Frontend token bootstrap/interceptor | `GET` token, POST header presence, version |
| 403 after login/logout | CSRF/session rotation | Test login → fresh token → unsafe POST |
| 403 only on a specific browser | `SameSite`/third-party cookies | DevTools cookie blocked reasons |
| 403 differs across pods | Session/config drift | Revision, session storage, and routing |
| OPTIONS 401, no POST seen | CORS filter/preflight | Cookie-free OPTIONS, allow headers |
| Valid CSRF yet 403 | Insufficient authorization | Role/scope/object ownership |
| 403 spread across routes at high rate | Possible probing/automation | Request classes, WAF, side effects |
| 403 after long idle time | Session expiry, stale tab | TTL, refresh, and multi-tab handling |
| Machine-to-machine webhook 403 CSRF | Wrong security boundary | Signature/Bearer-only check, cookie fallback |
| POST without CSRF still mutates data | Critical bypass | Halt rollout, inspect chain/matchers and DB |

### 3.4. Evaluating Against Baseline and Cohort

Compare metrics **before/after release**, between canary/control, by route, and by client:

~~~text
before:
  csrf_denied_rate(/api/profile) = low
  valid_post_success_rate = stable

after:
  csrf_denied_rate(/api/profile) = spiking
  valid_post_success_rate = dropping
  frontend_release = r52
  other_routes = minimally changed
~~~

This illustrative scenario **leans toward an integration regression**; do not conclude until verifying the root cause in tokens/CSRF handler/cookies/browser. If 403s rise while valid POST success holds steady and denials hit scanned routes, defenses may simply be working as intended.

## 4. Token Lifecycle and Failures After Login/Logout

### 4.1. Session-Backed vs Cookie-Backed Tokens

| Repository or Stack | Where Expected Token Lives | Mismatch Sources to Investigate |
| --- | --- | --- |
| **`HttpSessionCsrfTokenRepository`** (Servlet) | Server-side `HttpSession` | Session timeout, login session rotation, pod hop without shared session |
| **`CookieCsrfTokenRepository`** (Servlet) | Browser-held cookie | XSRF cookie host/path/scope, unreadable by frontend, raw/header mismatch |
| **`WebSessionServerCsrfTokenRepository`** (WebFlux) | Reactive `WebSession` | `WebSession` expiry, distributed state, unmaterialized token `Mono` |
| **`CookieServerCsrfTokenRepository`** (WebFlux) | Reactive cookie | Cookie scope/`HttpOnly`/frontend contract |
| **Custom repository** | Implementation-dependent | Token signing, serialization, TTL, key rotation, multi-instance consistency |

A CSRF token **is not an independent login cookie**. Although a leaked CSRF token alone cannot mint an authenticated session, it remains a protective secret that must never enter logs, URLs, or public caches.

### 4.2. Token Flow A → B → C Around Login/Logout

~~~mermaid
sequenceDiagram
    autonumber
    participant SPA as SPA
    participant SEC as Spring Security
    participant REP as Session/CSRF repository
    SPA->>SEC: GET /api/csrf anonymous
    SEC->>REP: Materialize expected token A
    SEC-->>SPA: Token A + no-store
    SPA->>SEC: POST login, cookie, token A
    SEC->>REP: Authentication success, may clear token A
    SEC-->>SPA: Session/auth transition
    SPA->>SEC: GET /api/csrf authenticated
    SEC->>REP: Materialize token B
    SEC-->>SPA: Token B + no-store
    SPA->>SEC: POST /api/orders with token B
    SEC-->>SPA: Result per CSRF + authz
    SPA->>SEC: POST logout with token B
    SEC->>REP: Logout, may clear token B
    SPA->>SEC: GET /api/csrf anonymous if needed
    SEC-->>SPA: Token C
~~~

In Servlet, **`CsrfAuthenticationStrategy`** and **`CsrfLogoutHandler`** clear tokens during standard authentication/logout transitions. Frontends must fetch a **fresh token after auth transitions**; do not wipe the token before sending `POST /logout` if logout itself requires the current token.

Never emit real tokens A/B/C into APM, logs, or test reports. Record only booleans/enums like **`token_refresh_attempted`**, **`token_refresh_success`**, anonymous/authenticated stage, and **`session_present`** when needed.

### 4.3. Deferred Tokens, XOR Masking, and SPA Contract Mismatches

Spring Security 6.x supports **deferred CSRF token loading**: a `GET /api/csrf` controller must access the token to materialize it in the repository. On Servlet, **`XorCsrfTokenRequestAttributeHandler`** may present tokens in masked form to mitigate response-compression attacks like BREACH.

An SPA reading a **raw `XSRF-TOKEN` cookie** usually requires a request handler supporting raw headers, whereas HTML forms or JSON bootstraps may receive masked representations. Never conclude a token was forged merely because two representations look different.

Characteristic symptoms:

- `GET` token returns 200 with cookie and header present, yet POSTs fail **`invalid`** across the board after a Spring Security upgrade.
- SSR form POSTs succeed while SPA POSTs fail, or vice versa.
- A request handler expects a raw header while the frontend sends a masked JSON token.
- The deferred token was never accessed, so the expected XSRF cookie never appears.
- The frontend sends a different header name from the repository/request handler contract.

**Inspect configuration** of `CsrfTokenRepository`/`ServerCsrfTokenRepository`, the matching `CsrfTokenRequestHandler`, `headerName`, lifecycle, and integration tests with session cookies. You do not need to print expected/actual tokens to debug this.

### 4.4. Multi-Tab and Race Conditions

Some issues cannot be reproduced with a single request:

- Tab A logs out while Tab B still holds stale token B in memory.
- `GET` token A started before login arrives late and overwrites token B.
- A POST launches concurrently while the session rotates.
- An SPA automatically retries unsafe POSTs after 403 or timeout when the prior request may already have mutated state.
- Two frontend release versions share a session cookie yet send tokens differently.

Mitigation: track an **epoch/generation** across auth transitions, fetch a fresh token once login/logout confirms, synchronize state across tabs when needed, and never auto-retry non-idempotent mutations. Metrics should record **client release, auth stage, and refresh outcome**, never token text.

## 5. Cookies, CORS, CSP, and Gateways: Integration Errors That Look Like CSRF

### 5.1. Valid Browser Cookie + CSRF Request

An SPA at `app.example.com` calls an API at `api.example.com` using session cookies:

~~~http
GET /api/csrf HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: JSESSIONID=<synthetic-session>
~~~

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/json

{"headerName":"X-CSRF-TOKEN","token":"<synthetic-token>"}
~~~

The SPA obtains the token (via JSON or XSRF cookie per architecture) and explicitly sends the CSRF header on **unsafe requests sharing that session**. Values above are illustrative notation, not real credentials.

### 5.2. Browser CORS Preflight Does Not Carry Cookies Like POST

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

If `OPTIONS` receives 401/403, redirects to login, or `Allow-Headers` lacks the CSRF header, the browser **never sends the actual POST**. In that case, a frontend complaint of "POST failing on CSRF" actually stems from **CORS**.

CORS must process preflights **before authentication** per Spring Security integration. Use an **exact trusted origin** for credentialed browsers; never combine wildcard `Allow-Origin` with `Allow-Credentials: true`. Passing preflight also **does not prove CSRF is enabled** on POST — run a separate negative test.

### 5.3. Session Cookie Fails to Reach the Server

| Setting / State | Observable Impact |
| --- | --- |
| **`Secure`** | An HTTPS cookie will not be sent to an HTTP endpoint with the wrong scheme |
| **`HttpOnly`** | Correct for session cookies; JS must not need or read `JSESSIONID` |
| **`SameSite`** | Cross-site vs same-site determines when browsers attach cookies |
| **`Domain`/`Path`** | An API host-only cookie is unreadable from a different SPA hostname |
| **Fetch `credentials: include`** | Omitting it prevents cross-origin requests from sending cookies |
| **Third-party cookie policy** | Browsers may block cookies even when `Set-Cookie` is in the response |
| **Expiry/rotation** | Session expires or rotates ID while frontend retains an old token |
| **Multiple pods** | Unshared sessions or mismatched cookie signing/session config revisions |

**Cross-origin does not automatically mean cross-site.** CORS and `SameSite` address different problems. Seeing `Set-Cookie` in a response does not prove the browser saved or sent it; inspect DevTools **Network/Storage and blocked reasons**.

### 5.4. Headers, Proxies, and CDNs Can Alter Failure Modes

| Component | Common Fault | Symptom |
| --- | --- | --- |
| **CSP `connect-src`** | Blocks `GET` CSRF bootstrap | SPA gets no token; console shows CSP error, not CSRF 403 |
| **HSTS/TLS redirect** | Wrong HTTPS host/scheme behind reverse proxy | `Secure` cookie dropped, login loop |
| **HTTP firewall** | Rejects URLs with unusual encoding | 400/403 before controller |
| **WAF/gateway** | Blocks unsafe routes or `OPTIONS` | Edge 403, Spring never sees the request |
| **CDN caching** | Caches `GET /api/csrf` by URL, ignoring session | Token mismatch / sensitive response leak |
| **`SecurityFilterChain` matcher** | Route hits Bearer-only chain instead of cookie chain | CSRF missing or enforced in wrong place |
| **Authorization** | Insufficient role/scope | 403 despite valid CSRF token |
| **Session store** | Node A and B hold divergent state | Failure only on pod switches |

With TLS termination, inspect **trusted forwarded headers**, `Set-Cookie` `Secure`/`Domain`/`Path`, and HSTS at the public HTTPS edge; **never trust `X-Forwarded-Proto`/`Host` sent directly by internet clients**.

If frontend HTML is served by a CDN, document CSP belongs on the **HTML origin**. CSP on a JSON API response does not protect that HTML; conversely, a broken `connect-src` in HTML CSP can break token bootstrap before a request ever reaches the CSRF filter.

## 6. Structured Auditing Without Exposing Tokens or Credentials

### 6.1. Minimal Event Schema

An audit event can carry:

~~~json
{
  "event": "http.security.denied",
  "control": "csrf",
  "reason": "invalid_or_missing_actual",
  "httpMethod": "POST",
  "route": "/api/orders",
  "status": 403,
  "requestId": "req-8a3c",
  "environment": "prod",
  "release": "r52",
  "chain": "browser-cookie",
  "authPresent": true,
  "sessionPresent": true,
  "csrfHeaderPresent": false,
  "clientClass": "spa",
  "outcome": "denied"
}
~~~

This is a **suggested schema**, not a built-in Spring Security event. Fields like **`authPresent`/`sessionPresent`/`headerPresent`** carry booleans only; they are not absolute proof of browser identity or root cause. Avoid dumping full user details to classify errors.

### 6.2. Data You Must Never Record

| Data | Reason to Avoid Recording |
| --- | --- |
| Actual/expected raw or XOR CSRF tokens | Per-session request protection values that could be abused in context |
| `JSESSIONID`, `Cookie` headers | Session credentials |
| `Authorization` Bearer/JWT/refresh tokens | Directly usable credentials |
| Request/response bodies | May contain passwords, CSRF tokens, PII, business data |
| Full URL queries/fragments | May contain tokens, emails, sensitive data |
| Arbitrary raw `Origin`/`Referer` | Can leak URLs or create high cardinality |
| Raw exception messages/stack dumps with request data | May leak unscrubbed input |
| CSP report raw script samples | May contain code or personal data |
| Public hashes of CSRF tokens | Not safe by default: can become tracking identifiers or allow guessing checks |

Never log a "token prefix" or "last four characters" just for debugging. **Knowing header presence, repository type, stage, and request correlation is usually sufficient** for integration troubleshooting.

### 6.3. Logging Allowlists Over Late Redaction

~~~text
timestamp=...
requestId=req-8a3c
method=POST
routeTemplate=/api/orders
status=403
securityControl=csrf
reason=invalid_or_missing_actual
release=r52
~~~

Never record:

~~~text
cookie=JSESSIONID=...
csrfExpected=...
csrfProvided=...
headers={Authorization: Bearer ..., X-CSRF-TOKEN: ...}
requestBody={"_csrf":"..."}
url=/orders?csrf=...
~~~

**Prefer an allowlist** of fields permitted into logs/APM over dumping everything and trying to strip a few field names afterward. Redaction must happen **before data leaves to third parties**; `Cache-Control: no-store` does not stop APM agents from capturing request/response bodies.

### 6.4. Avoiding Measurement Errors from Misplaced Loggers/Handlers

A filter inspecting only **`response status == 403`** lumps **CSRF, authorization, and gateway errors** together. To observe **`MissingCsrfTokenException`/`InvalidCsrfTokenException`** accurately, instrument at the **exact `CsrfFilter`/`CsrfWebFilter` denial path** or a handler verified to receive that exception.

An `AccessDeniedHandler` intended for authorization may **not** automatically see every CSRF exception if the CSRF filter uses its own handler or sits in a different order. In Reactive, a `Mono` error path may be converted into a response by another `WebFilter`; test each case.

**Measurement rule:** Record aggregate 403s in one counter, and record **`csrf_denied_confirmed`** only when backed by trustworthy filter/exception evidence. Never double-count the same event into totals.

## 7. Metrics and Dashboards: Measure Signals, Not Tokens

### 7.1. Custom Application Metrics

~~~text
http_security_denials_total{
  environment="prod",
  route_group="orders",
  control="csrf",
  reason="invalid_or_missing_actual",
  release="r52"
}

http_security_denials_total{
  environment="prod",
  route_group="admin",
  control="authorization",
  reason="insufficient_role",
  release="r52"
}

csrf_bootstrap_requests_total{
  environment="prod",
  outcome="success",
  auth_stage="authenticated",
  client_class="spa"
}

csrf_browser_flow_outcome_total{
  environment="prod",
  flow="login_to_post",
  outcome="success",
  release="r52"
}
~~~

Metric names are **illustrative suggestions for custom instrumentation**, not Spring Security/Micrometer defaults. Map them to your actual version and never emit per-token metrics.

### 7.2. Recommended Low-Cardinality Dimensions

- Bounded `environment`, workload/region group, and `release` revision.
- HTTP method and **route template/group**, never raw paths carrying user IDs.
- Decision: `success`/`denied`/`error`.
- Control: `csrf`/`authentication`/`authorization`/`cors`/`firewall`/`gateway`.
- Stable reason category: `missing_expected`, `invalid_actual`, `authz_denied`, `cors_preflight_failed`.
- Client class: SPA/mobile/SSR/test (classified by the app itself, never trusting self-reported client strings).
- Auth stage: `anonymous`/`authenticated`/`unknown`, carrying no user identity.
- Bounded browser family if normalized telemetry exists.

**Never use** raw IPs, session UUIDs, request IDs, user IDs, JWTs, arbitrary Origins, or tokens as metric labels due to cardinality and sensitivity. Request IDs belong in access-controlled audit logs for investigation, not as Prometheus dimensions.

### 7.3. Journey-Oriented Dashboards

A practical dashboard should show:

1. **Total unsafe requests and CSRF denial rate** by route/release; ensure the denominator includes only applicable requests.
2. **`MISSING_EXPECTED` vs `INVALID_ACTUAL`** over time; do not infer header causes solely from exception names.
3. **`GET /api/csrf` success rate** and failures after login/logout.
4. **`OPTIONS` preflight** success for trusted origins; isolate cases where browsers never send the POST.
5. **Session expiry/login success** and the login → first unsafe POST flow rate.
6. **Authorization 403s** separated out, rather than one 403 chart mixing every layer.
7. **WAF/HTTP firewall decisions**, rejected requests by route group and region.
8. **Canary vs control**: valid POST success, frontend errors, CSRF denied.
9. **Pod/config revisions**: drift in CSRF repository/handler/session store.
10. **Security negative probes**: POSTs missing tokens remain denied with zero side effects.

### 7.4. Rates Need Proper Denominators and Definitions

Never judge from raw 403 counts alone. For example:

\[
\text{CSRF deny rate} =
\frac{\text{Unsafe requests rejected by CSRF filter}}
{\text{Unsafe requests to CSRF-protected routes}}
\]

If the edge counts all requests without separating protected routes, the denominator is skewed. A low-traffic canary will swing wildly; require minimum sample size/confidence and account for telemetry lag.

For SPAs, also track:

\[
\text{First POST success after login} =
\frac{\text{Login sessions with successful first unsafe POST}}
{\text{Login sessions that actually attempt first unsafe POST}}
\]

This is an **anonymized/aggregated product telemetry definition** and does not require logging session IDs in metrics. Perform correlation safely under internal data policies without turning it into unnecessary identity tracking.

### 7.5. Never Assume Rising 403s Mean Protection Must Be Reduced

A bot scan can spike 403/WAF rejections while legitimate flow success stays rock solid. Conversely, a regression may cause only a small 403 uptick yet break a high-value checkout step. **Alerts should combine baselines, traffic quality, route criticality, release timing, and legitimate user outcomes.**

## 8. Servlet: Observing 403 Statuses and Classifying at the CSRF Denial Handler

Examples use **Spring Boot 3.x, Spring Security 6.x, and Java 17+**. On Boot 3, Servlet APIs live in **`jakarta.servlet`**. The goal is to illustrate **two distinct** measurement layers: aggregate 403s and confirmed CSRF exceptions.

### 8.1. Observer for All 403 Statuses — Never Label as CSRF

~~~java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.filter.OncePerRequestFilter;

final class ForbiddenStatusObserver extends OncePerRequestFilter {

    private static final Logger LOG =
        LoggerFactory.getLogger(ForbiddenStatusObserver.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        chain.doFilter(request, response);

        if (response.getStatus() == 403) {
            // Do not log requestURI, query, headers, or body.
            LOG.info("http_denied status=403 method={}",
                request.getMethod());
        }
    }
}
~~~

This observer can be placed **before `CsrfFilter`** to wrap part of the security chain:

~~~java
import org.springframework.security.config.Customizer;
import org.springframework.security.web.csrf.CsrfFilter;

// Snippet inside browser chain HttpSecurity configuration.
http
    .csrf(Customizer.withDefaults())
    .addFilterBefore(
        new ForbiddenStatusObserver(), CsrfFilter.class);
~~~

**Crucial point:** 403s seen by this observer are **aggregate 403s**, including authorization or downstream rejections. Never name the metric `csrf_invalid` purely from status 403. Moreover, gateway/WAF 403s emitted **before reaching the Spring app** never enter this observer. On certain error dispatches/filter orderings, the observer may miss the final status; verify with integration tests.

In production, prefer standard HTTP/observability instrumentation if available rather than adding custom per-request filters without evaluating overhead, double counting, and async dispatches.

### 8.2. Classifying CsrfException at the Actual CSRF Denial Path

For higher fidelity, an **`AccessDeniedHandler` invoked by the actual `CsrfFilter`** can separate Missing vs Invalid. This is a **standalone** handler example, not auto-wired into every filter.

~~~java
import java.io.IOException;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.security.web.access.AccessDeniedHandlerImpl;
import org.springframework.security.web.csrf.CsrfException;
import org.springframework.security.web.csrf.InvalidCsrfTokenException;
import org.springframework.security.web.csrf.MissingCsrfTokenException;

final class SafeCsrfDeniedHandler implements AccessDeniedHandler {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeCsrfDeniedHandler.class);

    private final AccessDeniedHandler delegate =
        new AccessDeniedHandlerImpl();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            AccessDeniedException denied)
            throws IOException, ServletException {

        if (denied instanceof CsrfException) {
            String reason = "other_csrf";
            if (denied instanceof MissingCsrfTokenException) {
                reason = "missing_expected";
            } else if (denied instanceof InvalidCsrfTokenException) {
                reason = "invalid_or_missing_actual";
            }

            boolean headerPresent =
                request.getHeader("X-CSRF-TOKEN") != null
                || request.getHeader("X-XSRF-TOKEN") != null;

            LOG.warn(
                "control=csrf decision=denied reason={} method={} " +
                "sessionPresent={} csrfHeaderPresent={}",
                reason,
                request.getMethod(),
                request.getSession(false) != null,
                headerPresent);
        }

        // Use compatible 403 handling instead of a response containing tokens.
        delegate.handle(request, response, denied);
    }
}
~~~

**Do not assume `ExceptionTranslationFilter.accessDeniedHandler` handles every `CsrfException`.** `CsrfFilter` may use its own `AccessDeniedHandler`; if instantiating `CsrfFilter` manually, **`CsrfFilter#setAccessDeniedHandler`** attaches the handler, though you must avoid registering **two `CsrfFilter` instances** when default CSRF DSL is enabled. Verify integration with your exact `HttpSecurity`/DSL version in tests confirming **missing expected and invalid actual actually invoke `SafeCsrfDeniedHandler`**, not just that the bean exists.

**Never alter production security configuration solely to gather metrics.** If the framework/version lacks a convenient extension point, keep neutral status-only metrics and pair them with controlled tests/observations; never read/log expected repository tokens in arbitrary filters.

### 8.3. Why Never Log Raw URLs Even on CSRF Denials?

Avoid:

~~~java
// ANTI-PATTERN: query and path may carry sensitive data.
logger.warn("CSRF rejected request url={}",
    request.getRequestURL());

// ANTI-PATTERN: may contain JSESSIONID/JWT/CSRF header.
logger.warn("Headers={}", allRequestHeaders);

// ANTI-PATTERN: tokens are not needed to classify errors.
logger.warn("Actual={} Expected={}", actualToken, expectedToken);
~~~

A CSRF exception can fire **before MVC handler mapping**, when no route template has been resolved yet. To tag a route group in telemetry, use a **static path-group allowlist** (e.g., `orders`, `profile`, `login`, `other`) rather than writing raw `servletPath`/query strings to logs. This grouping is **for metrics only** and never replaces authorization/`securityMatcher`s.

### 8.4. Returning Contract-Compliant Error Responses Without Leaking Details

Example JSON response for a browser API:

~~~json
{
  "error": "REQUEST_FORBIDDEN",
  "requestId": "req-86b7"
}
~~~

Clients receive a generic "request forbidden" code, while access-controlled internal audits store the scrubbed category. Never return **expected CSRF tokens, raw tokens, or session IDs** in 403 responses. Clients should not blindly retry every POST/PATCH on 403; classify first and rely on idempotency guarantees.

### 8.5. Where Events Can Be Missed

- Gateway/WAF returns 403 before Spring.
- CORS preflight `OPTIONS` does not reach unsafe POST.
- Authorization 403 goes through a different handler from CSRF.
- Exceptions handled separately by the servlet container/error dispatch.
- Another `SecurityFilterChain` matches the route.
- Async/error dispatches causing duplicate events if filters are unguarded.
- Endpoints intentionally exempted from CSRF (machine-to-machine webhooks, report collectors) emit no CSRF denial even on tokenless POSTs.

Therefore track **total HTTP 403**, **confirmed CSRF denied**, **authorization denied**, and **edge denied** as four independent categories rather than adding them into one "attack counter".

## 9. Reactive/WebFlux: Separating HTTP Outcomes and CsrfWebFilter Exceptions

WebFlux uses **`ServerHttpSecurity`, `SecurityWebFilterChain`, `CsrfWebFilter`, `ServerWebExchange`, and `WebSession`**. Do not copy `HttpServletRequest`, servlet filters, or `StrictHttpFirewall` into Reactive apps.

### 9.1. WebFilter Counting Aggregate 403 Statuses

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
final class ReactiveForbiddenObserver implements WebFilter {

    private static final Logger LOG =
        LoggerFactory.getLogger(ReactiveForbiddenObserver.class);

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        return chain.filter(exchange).doFinally(signal -> {
            HttpStatusCode code =
                exchange.getResponse().getStatusCode();

            if (code != null && code.value() == 403) {
                LOG.info(
                    "reactive_http_denied status=403 method={}",
                    exchange.getRequest().getMethod());
            }
        });
    }
}
~~~

**This only counts 403s** and does not distinguish CSRF from authorization. Some exceptions may be handled outside the `WebFilter` chain or status set after the callback, so verify end-to-end in your app; never assume the observer sees 100% of request/edge responses. Also avoid **`doOnError`** dumping `Throwable`s and request bodies during investigation.

If existing Micrometer/Observations already count HTTP statuses, do not create duplicate counters. This `WebFilter` illustrates telemetry **placement** and limits, not a mandate to hand-roll filter instrumentation everywhere.

### 9.2. Classifying AccessDeniedException on a Verified Reactive Path

A **`ServerAccessDeniedHandler`** is an extension point for certain WebFlux 403 paths:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.server.authorization.HttpStatusServerAccessDeniedHandler;
import org.springframework.security.web.server.authorization.ServerAccessDeniedHandler;
import org.springframework.security.web.csrf.CsrfException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class ReactiveDeniedAuditHandler
        implements ServerAccessDeniedHandler {

    private static final Logger LOG =
        LoggerFactory.getLogger(ReactiveDeniedAuditHandler.class);

    private final ServerAccessDeniedHandler delegate =
        new HttpStatusServerAccessDeniedHandler(HttpStatus.FORBIDDEN);

    @Override
    public Mono<Void> handle(
            ServerWebExchange exchange,
            AccessDeniedException denied) {

        if (denied instanceof CsrfException) {
            LOG.warn("control=csrf decision=denied method={}",
                exchange.getRequest().getMethod());
        }
        return delegate.handle(exchange, denied);
    }
}
~~~

The example above **does not automatically attach the handler to `CsrfWebFilter`**. Even when wired via `exceptionHandling` in `ServerHttpSecurity`, test whether `CsrfWebFilter` rejections actually flow through that handler in your **deployed version**. Never claim accurate CSRF visibility simply because a `ServerAccessDeniedHandler` bean compiles.

A version-specific solution may require instrumenting the **security `WebFilter` exception path** or using an appropriate audit/observation hook. Avoid writing custom `WebFilter`s that compare tokens manually, as that risks altering CSRF logic and raw/XOR semantics.

### 9.3. Deferred Mono\<CsrfToken\> and WebSession

A WebFlux `GET` bootstrap typically reads a **`Mono<CsrfToken>`** attribute from `ServerWebExchange` and **materializes the token inside the response pipeline**:

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfBootstrapController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> bootstrap(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF WebFilter is not configured"));
        }

        return tokenMono.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken())));
    }
}
~~~

**Never call `block()`** on a reactive request thread to read the token. The `GET` bootstrap returns the token bound to `WebSession`, and the **token-bearing response body must never be logged** or shared via caches.

### 9.4. Reactivity, Sampling, and Event Ordering

A Reactor pipeline completes differently from blocking request/response execution. Verify:

- Response status is recorded accurately after security filter handling.
- Cancelled or timed-out requests are not counted as false completed 403s.
- Errors are not double-counted across `WebFilter`, global exception handlers, and HTTP server observations.
- Metrics never trigger blocking operations on the event loop.
- CORS preflights and gateway error responses are attributed at the right source.
- Trace correlation uses safe request IDs instead of assuming thread-local request objects.

## 10. Boundary Between Cookie-Authenticated Browsers and Bearer-Only APIs

### 10.1. When Does a Route Truly Carry CSRF Risk?

**Bearer tokens explicitly attached by JavaScript in the `Authorization` header**, without relying on browser auto-sent cookies, typically have a different threat model from session-cookie APIs. However:

- If the backend permits **`JSESSIONID` or a refresh cookie** to authenticate an unsafe route, assess CSRF.
- A JWT stored inside a **cookie** still acts as an ambient credential; "JWT" does not automatically mean stateless or CSRF-exempt.
- An API accepting **both Bearer headers and session cookies** can be vulnerable to CSRF on the cookie fallback branch if boundaries are blurred.
- Machine-to-machine webhooks using HMAC/signatures or Bearer-only auth may warrant a narrow CSRF exemption; independent authentication/authorization remains mandatory.
- CSP reporting or machine-to-machine endpoints must exempt **only exact paths/methods** when they do not send CSRF; never strip `CsrfFilter` application-wide.

### 10.2. Multiple SecurityFilterChains Can Skew Every Measurement

Architectural example:

~~~text
/api/browser/**  -> session cookie + CsrfFilter + CORS
/api/mobile/**   -> OAuth2 Resource Server, Bearer-only
/webhooks/**     -> signature verification, no ambient cookie auth
/actuator/**     -> private management network/auth
~~~

These routes need tested **`securityMatcher`s and ordering**. A mobile POST returning 403 is not automatically a "CSRF error"; conversely, a browser POST **not blocked by CSRF** can be a critical vulnerability if it accidentally matches the mobile chain.

On both Servlet and WebFlux, filters/chains differ yet share the same verification requirements:

1. Browser cookie auth is permitted only on CSRF-protected chains.
2. Bearer-only routes have no implicit cookie fallback.
3. Exact CORS origins/headers apply to browser flows.
4. Authorization checks role/scope/ownership after CSRF passes.
5. Error responses carry the right status and audit category.
6. `GET` bootstrap tokens and protected POSTs use compatible repositories and request handlers.
7. No bypass exists via proxy rewrites or relaxed HTTP firewalls.

### 10.3. Never Auto-Refresh and Retry Every 403

An SPA may retry `GET` token when a request fails with a **verified** CSRF 403, yet **non-idempotent `POST`/`PUT`/`PATCH`/`DELETE`** should never be blindly replayed without knowing side effects. A 403 can also indicate missing permissions, which refreshing tokens will not fix.

Prefer returning a stable error code, classifying internally, surfacing errors to users, and retrying only when **an idempotency protocol or proven-safe operation exists**. Never send a new expected CSRF token in error responses or logs to "help the frontend self-heal".

## 11. Servlet/MockMvc Testing: From 403 to Reproducible Root Cause

Examples use Spring Boot 3, Spring Security 6.x, and **`spring-security-test`**, assuming route **`POST /api/orders`** uses session cookies/CSRF and user Alice is authorized to place orders. Snippets verify only the stated conditions; real controllers, repositories, and business validation must exist in the project.

### 11.1. Unsafe POST Without Token Must Be Denied

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCsrfMonitoringRegressionTests {

    @Autowired MockMvc mvc;

    @Test
    void postWithoutCsrfMustBeForbidden() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfStillNeedsUserPermission() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**Include a database assertion in the 403 case** to prove no order was created. If mock Alice lacks permission or the payload is invalid, even a request with valid CSRF may return 403/400; test authorization and business validation separately. The `user()` and `csrf()` helpers **do not simulate real login or session rotation**.

Monitoring goal of the test: the aggregate 403 observer sees an event, while the **confirmed CSRF counter** increments only when the real handler is wired properly. If you merely define a `SafeCsrfDeniedHandler` bean without wiring it into `CsrfFilter`, 403 responses still occur while the dedicated CSRF event never fires.

### 11.2. Servlet Bootstrap Token Endpoint

A `GET` endpoint for SPAs using a session-backed repository can return JSON tokens without caching:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletCsrfBootstrapController {

    record CsrfPayload(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfPayload> bootstrap(
            HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException(
                "CSRF filter is not configured");
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(
                token.getHeaderName(), token.getToken()));
    }
}
~~~

Reading **`getToken()`** materializes a deferred token. Depending on the repository/request handler, the token exposed via the attribute may be masked. Never log the JSON body or shared-cache it across sessions.

### 11.3. Reusing the Real Session from GET Bootstrap for POST

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

// Test body snippet inside a class with MockMvc mvc.
@Test
void realBootstrapTokenWorksWithSameSession() throws Exception {
    MvcResult boot = mvc.perform(get("/api/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    String json = boot.getResponse().getContentAsString();
    String headerName = JsonPath.read(json, "$.headerName");
    String token = JsonPath.read(json, "$.token");
    MockHttpSession session =
        (MockHttpSession) boot.getRequest().getSession(false);

    if (session == null) {
        throw new AssertionError("Expected CSRF session");
    }

    mvc.perform(post("/api/orders")
            .session(session)
            .with(user("alice"))
            .header(headerName, token)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"P100\",\"quantity\":1}"))
        .andExpect(status().is2xxSuccessful());
}
~~~

This assumes **`HttpSessionCsrfTokenRepository`** and a compatible Servlet request handler. When using `CookieCsrfTokenRepository`, replicate the exact cookie jar and raw/XOR header contract. **Never enable MockMvc `print()`** on token-bearing responses in CI logs.

This test verifies `GET`/`POST` token behavior within one session, **not real login** when using `user("alice")`. Add full integration tests for login → fresh token → POST, logout → fresh token, and multi-tab flows if your app uses them.

### 11.4. CORS Preflight Must Be Tested Independently

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Test inside a class with mvc, app has exact-origin CORS source.
mvc.perform(options("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
            "content-type,x-csrf-token"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Access-Control-Allow-Origin",
        "https://app.example.com"));
~~~

Preflight tests **omit session cookies**. If `OPTIONS` fails, the browser will not send the POST; do not count that `OPTIONS` 403 as a missing-CSRF error on POST. Test an Origin outside the allowlist to verify it cannot read credentialed responses.

### 11.5. Test Classification Events, Not Only HTTP Responses

Add assertions on metrics/audits in real projects:

| Scenario | Expected HTTP | Audited Category Verified |
| --- | --- | --- |
| Cookie-auth POST missing actual token, expected exists | 403 | CSRF invalid/missing actual |
| POST when expected token is gone after session timeout | 403 or other auth flow per contract | CSRF missing expected or authentication/session outcome |
| POST with valid token yet insufficient role | 403 | Authorization denied; **does not** increment confirmed CSRF counter |
| POST with valid token and sufficient role | 2xx | Success; no denial increment |
| `OPTIONS` from trusted Origin | 2xx | CORS preflight; not counted as unsafe CSRF denial |
| Request blocked by WAF before app | 403 edge | WAF denial; no Spring CSRF event |
| True Bearer-only route | Per auth contract | No false-positive CSRF denial |

Do not hardcode one expected exception for **every case** if the framework/repository chooses a different branch; verify via tests pinned to your version and align category mappings accordingly. What remains invariant is **zero side effects on security denial**.

## 12. WebTestClient: Testing CSRF, WebSession, and Statuses on Reactive

### 12.1. CsrfWebFilter Rejects Unsafe Requests Without Tokens

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test snippet in a WebFlux context with WebTestClient and an actual POST route.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Import `java.util.Map` in complete test classes. The `mockUser()`/`csrf()` helpers are **test-only** and do not verify real `WebSession` cookies or JavaScript bootstraps. When verifying metrics, a status-403-only observer must carry a generic name, while confirmed `CsrfException` metrics must originate from a handler path actually exercised by `WebTestClient`.

### 12.2. Reactive GET Token with WebSession

Example Reactive controller materializing `Mono<CsrfToken>`:

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfBootstrapController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> bootstrap(
            ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF WebFilter not configured"));
        }
        return tokenMono.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken())));
    }
}
~~~

Never call `block()` in a Reactive controller. Use a **test client preserving cookies/`WebSession` across GET and POST** to verify end-to-end, including tokens after login/logout and cookie-based repositories if used.

### 12.3. Verifying no-store and Preflight on WebFlux

~~~java
import org.springframework.http.HttpHeaders;

// Test body snippet in a WebFlux test context with exact-origin CORS.
webTestClient.get().uri("/api/csrf")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        HttpHeaders.CACHE_CONTROL, ".*no-store.*");

webTestClient.options().uri("/api/orders")
    .header(HttpHeaders.ORIGIN, "https://app.example.com")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
        "content-type,x-csrf-token")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://app.example.com");
~~~

The Reactive CORS source must match the right origins, paths, methods, and headers. Mock `WebTestClient` does not prove browser `SameSite` policies or real CDN headers; add browser/edge tests.

### 12.4. Never Turn 403 into CSRF When the Filter Does Not Route Exceptions to the Handler

Use two separate tests:

1. `WebTestClient` unsafe request missing/wrong CSRF, recording an **expected confirmed CSRF event** if the handler is wired.
2. `WebTestClient` with valid token but unauthorized user, recording an **authorization denied event** without incrementing confirmed CSRF.

If both emit category `"csrf"`, instrumentation is **mislabeling**. If both only increment aggregate HTTP 403s, telemetry lacks **granularity**, not CSRF protection — never fix that by logging tokens.

## 13. Browser and Edge Integration Tests: Confirming Requests Reach the Filter

### 13.1. Pre-Production Request Matrix

| Scenario | Observable Signal | Must Prove |
| --- | --- | --- |
| Anonymous `GET /api/csrf` | JSON response, cookie if repository requires | Token bootstrap, `no-store` |
| `GET` token after login | Session/cookie transition | Current token works |
| Unsafe POST missing header | Real browser request | 403, no side effects |
| Unsafe POST wrong token | Invalid CSRF | 403, right category |
| Unsafe POST valid token, missing role | Authorization denied | Non-CSRF 403 |
| Unsafe POST valid token, authorized | Succeeds | No CSRF denial emitted |
| `OPTIONS` trusted Origin | No Cookie, right method/headers | Preflight unblocked by auth |
| `OPTIONS` untrusted Origin | CORS policy | No credentialed browser access |
| Cookie blocked in browser | DevTools Storage/Network | `SameSite`/`Secure`/third-party reason |
| Session timeout | Auth state + stale token | Clear refresh/relogin flow |
| Login/logout and multi-tab | Token rotated/invalidated | No unexpected stale token usage |
| Pod A/B and canary/control | CSRF denials per revision | No session/config drift |
| CDN caching `GET` token | `Age`/`X-Cache` and two test sessions | No shared-cached tokens |
| Bearer/signature webhook | Separate security chain | CSRF exemption does not leak to browsers |
| HTTP firewall unusual path | 400/`RequestRejected` | No matcher/authorization bypass |
| WAF denial before app | Edge event | No fake app `CsrfException` |
| CSP `connect-src` failure | Browser console | Not confused with CSRF 403 |

### 13.2. Inspecting the Real Cause in Browser DevTools

- **Network**: was an `OPTIONS` sent before POST, and what were `OPTIONS` status/headers?
- **Request Headers**: is the CSRF header name present? **Never copy its value** into tickets.
- **Cookies**: was the session cookie sent or blocked by the browser? If `Set-Cookie` appeared, why wasn't it saved?
- **Response Headers**: `Cache-Control: no-store` for tokens, exact-origin CORS, HTTPS redirect `Location`.
- **Console**: did CSP `connect-src` block token bootstrap, or did frontend JS error out?
- **Initiator**: did the request originate from a legitimate flow and interceptor?
- **Application/Storage**: actual cookie `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path`.
- **Browser version**: are there third-party cookie restrictions or WebView quirks?

Never rely on successful curl/Postman calls to conclude browser CORS/`SameSite`/CSP work. Curl does not enforce those rules like a browser.

### 13.3. Edge Tracing and Request Sampling

A request may pass through CDN/WAF/gateway and receive 403 **before reaching Spring**. To distinguish layers, use safe request IDs and metadata:

~~~text
edge:
  requestId=req-86b7
  routeGroup=orders
  decision=allow
  statusForwarded=403

spring:
  requestId=req-86b7
  control=csrf
  reason=invalid_or_missing_actual
  status=403
~~~

Or:

~~~text
edge:
  requestId=req-86b8
  routeGroup=orders
  decision=waf_denied
  status=403

spring:
  no matching request event
~~~

The second pattern **suggests** the edge blocked it, yet still account for log sampling/drops; absence of an app log is not absolute proof the request never reached Spring. Use gateway counters, trace propagation, and synthetic requests to verify.

### 13.4. Keeping Real Tokens/Sessions Out of Investigation Artifacts

Before sharing HAR files, screenshots, browser logs, or network traces, **redact `Cookie`, `Authorization`, CSRF/XSRF headers, request/response bodies, and query secrets**. Never paste real tokens into issues to "prove a mismatch"; engineers can reproduce with test accounts, event classes, and request IDs.

## 14. Alerting and Rollout Gates: Never Let Integration Fixes Weaken Defenses

### 14.1. Conditions That Should Halt Rollout Immediately

- A cookie-authenticated browser POST without a token is processed and **creates side effects**.
- A `SecurityFilterChain` matcher or `CsrfConfigurer` accidentally skips CSRF on a browser route requiring protection.
- Credentialed CORS opens a wildcard or reflects untrusted Origins.
- Production session cookies lose `Secure`/`HttpOnly` or leak to out-of-policy hosts/paths.
- `GET` CSRF bootstrap loses `no-store` and gets shared-cached.
- A frontend release causes widespread login → first POST failures, especially on critical flows.
- New telemetry starts logging raw CSRF tokens/`JSESSIONID`/JWTs.
- Single-pod config drift allows CSRF bypass on a key route.

### 14.2. When Should Rising 403s Not Trigger an Incident?

If WAF/CSRF-denied traffic rises on scanned routes while **legitimate user-flow success**, negative security tests, and policy invariants stay green, defenses may be working normally. Classify the traffic and tune baseline-relative alerts rather than disabling `CsrfFilter`.

Conversely, a low aggregate error rate concentrated on legitimate user checkout/MFA can merit top priority. Set thresholds using **flow criticality, release timing, baseline, and sufficient request volume** — no single threshold fits every organization.

### 14.3. Tiered Gates

~~~mermaid
flowchart LR
    A["Build + security unit tests"] --> B["Staging browser/edge"]
    B --> C["Partial canary"]
    C --> D["CSRF negative/positive probes"]
    D --> E["Categorized 403 metrics + UX"]
    E --> F{"Protection and user flows PASS?"}
    F -->|Yes| G["Broad rollout"]
    F -->|No| H["Stop, triage, rollback"]
    G --> I["Periodic drift + monitoring"]
    H --> J["Restore artifact + config + edge policy"]
    J --> D
~~~

Record **artifact digest, Spring Security dependency revision, CSRF repository/handler policy, config revision, gateway/CDN revision, and frontend release** in deployment metadata. Never store tokens or secrets in manifests.

### 14.4. Rollbacks Must Account for Browser/Session State

Rolling back a Java artifact while leaving a new frontend build or old CDN header rules behind may not resolve the failure. A repository/handler migration can invalidate **existing tokens**, requiring clear refresh/relogin handling. **Browser HSTS caches**, CORS preflight caches, and service-worker/cached SPA shells can also retain old behavior after deploy.

After rollback, test `GET` token → valid POST, tokenless POST blocked, login/logout, and cookie scope in a real browser. **Never declare a rollback successful just because pods report HEALTHY.**

## 15. Incident Investigation Runbooks and Coordination Workflow

### 15.1. Runbook A — CSRF 403 Spike Immediately After Frontend/Backend Deploy

**Symptoms:** Legitimate users hit elevated 403s on a form/SPA route right after release, and workflow completion drops.

1. **Pin the timeline**: frontend release, backend artifact, Spring Security/BOM, gateway/CDN config, and active profiles.
2. Separate **confirmed CSRF** from authorization 403s and gateway denials. Never use one aggregate 403 chart as proof.
3. Break down failure rates by **route, client release, browser family, canary/control, and pod**.
4. Check whether `GET /api/csrf` before POST succeeds with **`no-store`** and preserves cookies/sessions across requests.
5. Check whether the frontend sends the **right CSRF header name** and raw/XOR token mode matching the repository/request handler.
6. Reproduce with a **test account and browser DevTools**, without needing real production tokens.
7. Run a tokenless POST to confirm CSRF still blocks; run a valid-token authorized POST to confirm functionality.
8. If the regression impacts broad users, **halt rollout / roll back the compatible frontend + backend/config pair**.
9. After remediation, re-run canary, monitor valid-flow success and audit categories, and document root cause in the postmortem.

**Never fix with `csrf.disable()` or `ignoringRequestMatchers("/api/**")`.** That lowers 403s by opening a vulnerability.

### 15.2. Runbook B — 403 Only After Login/Logout or Account Switch

**Symptoms:** Login succeeds, yet the subsequent first POST or logout returns 403; refreshing the browser may "temporarily fix" it.

1. Verify the **login POST carried the pre-login token** and a valid session cookie.
2. Check whether **`CsrfAuthenticationStrategy`/`CsrfLogoutHandler`** clears old tokens on success as designed.
3. Check whether the frontend **clears stale tokens and fetches a fresh token** after auth transitions.
4. Check for request races: late pre-login `GET` token responses, multi-tab logouts, or account switches.
5. Check whether session ID rotation / session fixation protection altered the cookie jar.
6. When keeping tokens in SPA memory, use an **epoch** to discard stale bootstrap responses and synchronize tabs appropriately.
7. Test login → `GET` token B → POST → `POST /logout` with token B → `GET` token C; record **states**, never token strings.
8. Never retry non-idempotent POSTs just to get past 403.

### 15.3. Runbook C — "CSRF Error" That Is Actually a Blocked CORS Preflight

**Symptoms:** Browser console logs CORS/preflight failures; server sees `OPTIONS` 401/403 and no matching POST.

1. Send `OPTIONS` **without Cookies** in staging/public edge with matching `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
2. Inspect exact `Access-Control-Allow-Origin`, `Allow-Methods`, `Allow-Headers`, and `Allow-Credentials`.
3. Check whether `CorsFilter`/`CorsWebFilter` runs before authentication and whether the gateway redirects `OPTIONS` to login.
4. Reconcile API origin, frontend origin, request method, and CSRF header name after deploy.
5. Reproduce the **actual POST** once preflight succeeds; only then evaluate `CsrfFilter`.
6. Confirm untrusted Origins still lack credentialed access; never use a wildcard as a "fix".
7. Add CORS preflight regression tests for login/logout/refresh endpoints outside `/api/**` if the SPA calls them cross-origin.

### 15.4. Runbook D — 403 Concentrated on One Browser or After Long Idle

**Symptoms:** Safari/WebView or long-open tabs hit 403 while desktop browsers work normally.

1. Inspect cookie blocked reasons and `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` in DevTools.
2. Distinguish same-origin from same-site; inspect browser third-party cookie policies.
3. Confirm Fetch includes **`credentials: include`** and backend CORS returns `Allow-Credentials` for the exact origin.
4. Check session timeouts, in-memory CSRF tokens, and post-idle refresh logic.
5. Test tab switching, logout/relogin, and concurrent sessions.
6. Confirm CSP `connect-src` does not block token bootstrap.
7. If cookie architecture must change, review end-to-end security and canary the rollout; never drop `HttpOnly` from session cookies.

### 15.5. Runbook E — 403 Uneven Across Pods/Regions

**Symptoms:** Valid requests succeed sometimes and 403 other times, especially under load balancing.

1. Slice 403 rates by **release, region, workload, and pod group**, avoiding per-pod-ID metric cardinality explosions in dynamic clusters.
2. Compare **secret-free** config fingerprints, token repositories, and request handler versions.
3. Inspect `HttpSession`/`WebSession` stores, sticky routing, session expiry, and cookie signing keys.
4. Verify whether gateway path rewrites or `securityMatcher`s differ across revisions.
5. Reproduce with **two separate test sessions**, never putting real session tokens in logs.
6. If a group of instances has weaker configuration or lacks CSRF protection, isolate canary/roll back per policy.
7. Once artifact + config + edge rules align, test sessions/tokens across pods and re-check dashboards.

### 15.6. Runbook F — Broad 403 Surge Across Routes Suspected as Anomalous Traffic

**Symptoms:** Many unusual unsafe paths hit CSRF denials alongside 401/authorization denials or WAF signals.

1. Confirm **which layer** sees the traffic and whether legitimate user flows are impacted.
2. Use route group, method, windowed request rate, WAF rule class, and auth status — never raw headers/tokens.
3. Distinguish internet scanners from misconfigured partner integrations: is there a release timeline or recognizable partner pattern?
4. Run **negative tests confirming tokenless POSTs remain blocked** with zero database side effects.
5. To shed load, consider reviewed rate limits/WAF/bot mitigation — never disable CSRF.
6. Monitor false positives and impact on users behind NAT or corporate proxies.
7. Classify as **suspected abuse** only with multiple corroborating signals; trigger incident response if any bypass, credential leak, or unauthorized success appears.

### 15.7. Runbook G — 403 from Gateway/WAF or Firewall with Zero CsrfException

1. Correlate request IDs between **edge and Spring**; check for edge denial events.
2. Inspect status/`Location`/response signatures from WAF, reverse proxy, or container.
3. For unusual path encodings, compare gateway normalization, **`StrictHttpFirewall`** (Servlet), security matchers, and MVC mappings.
4. Ensure HTTPS redirects and forwarded headers are sanitized from trusted proxies.
5. Test both via public edge and direct to app, not only localhost curl.
6. Never relax `StrictHttpFirewall` or drop HTTP filters solely to cut 403 counts without evaluating bypass risks.
7. If ingress conflicts exist, fix at the true layer/owner and add regression tests.

### 15.8. Runbook H — CSRF Token or Session Credential Leaked in Telemetry

**Symptoms:** A debug event or HTTP dump contains `JSESSIONID`, raw/XOR CSRF tokens, Bearer tokens, query secrets, or token JSON responses.

1. Restrict access and halt the leaking logging/body capture **before forwarding further to APM**.
2. Never paste raw payloads into tickets, emails, or chat channels.
3. Identify credential/token types, access scope, and exposure window.
4. If sessions/JWTs/refresh tokens also leaked, execute credential/session revocation/rotation per severity.
5. For a standalone CSRF token, evaluate session binding and TTL; do not assume every leak equals full account takeover.
6. If the CDN cached a token response, fix `no-store`/edge bypass and purge/invalidate the cache.
7. Coordinate with log/APM owners on retention, deletion, and security obligations.
8. Use a **staging synthetic canary** to verify redaction while preserving useful audit metadata.

### 15.9. Condensed Decision Tree

~~~mermaid
flowchart TD
    A["Browser/app records 403"] --> B{"Did request reach Spring?"}
    B -->|Unclear / No| C["Check gateway, WAF, CORS OPTIONS"]
    B -->|Yes| D{"Confirmed CsrfException?"}
    D -->|No| E["Authorization/authentication/firewall/other"]
    D -->|Yes| F{"Many valid users after release?"}
    F -->|Yes| G["Check token lifecycle, cookies, raw-XOR, revision"]
    F -->|No| H["Compare baseline, WAF, route patterns"]
    G --> I["Reproduce + safe canary, fix or rollback"]
    H --> J["Triage suspected abuse, false positives"]
    I --> K["Negative tests + user-flow success PASS"]
    J --> K
    C --> K
    E --> K
~~~

Never treat a decision tree as a sole automated oracle. Real incidents often combine **multiple concurrent failures**, such as a broken SPA CORS preflight alongside bot scans spiking 403s simultaneously.

## 16. Hands-On Exercises

**Exercise A — Separate 403s:** Create a Servlet cookie-auth endpoint and two requests: POST missing CSRF, and POST with valid CSRF by an unauthorized user. Observe both return 403 yet produce distinct reason categories without logging tokens.

**Exercise B — Missing vs Invalid:** Using a session-backed repository, test an absent expected token vs an invalid actual token. Inspect which exception Spring Security emits on your pinned version and explain why **`MissingCsrfTokenException` does not always mean "missing header"**.

**Exercise C — Post-Login SPA:** Simulate login → token cleared → frontend sends stale token, then fix by fetching a fresh `GET` bootstrap token. Compare first-POST success rates before and after.

**Exercise D — Multi-Tab Race:** Open two tabs sharing a session; log out in Tab A and POST from Tab B. Design auth-state notifications and an epoch guard for token refreshes.

**Exercise E — Cookies/CORS:** SPA on `app.example.com`, API on `api.example.com`. Test cookie-free `OPTIONS`, Fetch credentials, `SameSite`, and host-only cookies without using wildcard credentials.

**Exercise F — Raw/XOR:** Have the frontend send a raw XSRF cookie while the server request handler expects a masked token; write a test reproducing 403, then align the contract without printing tokens in CI logs.

**Exercise G — Low-Cardinality Metrics:** Design dashboards for CSRF/authorization/WAF denials, route templates, and releases. Explain why IPs or session IDs must never be Prometheus labels.

**Exercise H — Servlet Audit:** Wire a status-only filter and a CSRF denial handler on the exact processing path. Verify authorization 403s are never counted as confirmed CSRF and no double-counting occurs.

**Exercise I — WebFlux Parity:** Write `WebTestClient` tests for `CsrfWebFilter` missing/valid tokens, `WebSession` expiry, and safe metrics. Confirm the handler actually observes the exception before reporting confirmed CSRF.

**Exercise J — Gateway/WAF:** Simulate a request blocked at the edge before Spring. Use request IDs to prove edge counts must stay separate rather than inferring zero attacks from absent app logs.

**Exercise K — Canary Regression:** A frontend release drops the CSRF header on `POST /api/profile`. Design a canary stop gate using valid-flow success and confirmed CSRF denials without "fixing" via `csrf.disable()`.

**Exercise L — Session Store Drift:** Configure two staging pods with mismatched session repository settings. Verify 403s hit only the misconfigured pod and confirm consistency after rollback.

**Exercise M — Log Privacy:** Inject a synthetic canary in staging and confirm logs/APM/traces capture zero CSRF/Cookie/Authorization/body values, retaining only reason category and request ID.

**Exercise N — Incident Response:** Build a triage table where a bot scanner simultaneously causes thousands of 403s alongside a real post-deploy checkout failure. Prioritize by risk and impact rather than raw counts.

## 17. Release, Monitoring, and Incident Response Checklist

### 17.1. Deployment Checklist

| Control Group | PASS Criteria |
| --- | --- |
| **Route map** | Cookie-auth routes requiring CSRF vs Bearer-only routes without cookie fallback are mapped |
| **Filter chain** | Servlet/Reactive chains have right matchers/order, no unintended CSRF bypasses |
| **Token bootstrap** | `GET /api/csrf` returns token matching repository/handler with `no-store` |
| **Token lifecycle** | Login/logout/session timeouts require fresh tokens where appropriate |
| **Raw/XOR contract** | SPA cookie raw vs JSON masked, handler, and header name align |
| **CSRF negative test** | POST missing/wrong token is blocked with **zero side effects** |
| **Authorization** | POST with valid token but insufficient user privileges is still blocked |
| **CORS** | Cookie-free trusted preflight succeeds; untrusted Origins get no credentialed access |
| **Cookie/session** | `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` and session store match deployment |
| **HTTP firewall/gateway** | URL normalization cannot bypass matchers; edge denials tracked separately |
| **CSP/HSTS** | Does not inadvertently block token bootstrap; TLS/redirects/cookies intact |
| **Servlet monitoring** | Status-only counter never labeled CSRF; confirmed handler tested end-to-end |
| **Reactive monitoring** | `WebFilter` statuses and `CsrfException` paths categorized separately |
| **Metrics** | Low-cardinality labels; zero IPs/tokens/sessions/JWTs/raw URLs |
| **Audit/logs** | No raw headers/bodies; safe reason categories and request IDs |
| **Dashboards** | Broken down by route/release/client class against valid-flow success and baseline |
| **Canary** | Stop/rollback gates active for CSRF bypasses or integration regressions |
| **Rollback** | Known-good artifact, frontend, config, and gateway/CDN policy identified |
| **Incident response** | Runbooks ready for integration, abuse traffic, sessions, CORS, and data leaks |

### 17.2. Twelve Core Principles

1. **Not every 403 is CSRF.** Verify the denying layer and reason.
2. **`MissingCsrfTokenException` does not always mean the frontend omitted a header**; understand the expected/actual token context.
3. **A CSRF failure does not prove malicious intent**; base conclusions on multiple independent signals.
4. **CSRF tokens follow session/auth lifecycles**, can change after login/logout, and must not stay stale in SPAs.
5. **Raw cookie tokens, XOR-masked representations, and deferred loading** require a consistent frontend-server contract.
6. **CORS preflight is not POST CSRF**; browsers never send the actual request if `OPTIONS` fails.
7. **`SameSite`, CORS, CSP, HSTS, and firewalls are distinct layers**; diagnose each layer rather than disabling defenses to mask symptoms.
8. **Status-only 403 observers must never be labeled confirmed CSRF**; classify exceptions only where handlers have proof.
9. **Never log CSRF tokens, Cookies, JWTs, or request bodies**; use route templates, categories, revisions, and request IDs.
10. **Compare canary/control, baselines, and business-flow success**, not merely blocked request counts.
11. **Tokenless POSTs must fail without side effects**, even during active attacks or regressions.
12. **Rollbacks and fixes must never weaken defenses**: restore artifact/config/frontend/edge policy in sync and re-run negative tests afterward.

**Conclusion:** Effective CSRF monitoring is not merely plotting an HTTP 403 graph. It is the capability to **pinpoint real denial paths, explain token/session lifecycles, slice data by release and client, recognize interactions across CORS, CSP, gateways, authorization, and CSRF**, and make operational decisions preserving both security and availability. When missing/invalid tokens and anomalous requests are classified via safe audits, multi-layer tests, and runbooks, operations teams can resolve integration bugs without opening CSRF bypasses.

## Official References and Supplementary Material

- [Spring Security 6.5 — Servlet CSRF, SPA, and Request Handlers](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — Servlet CORS](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — Reactive CORS](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [Spring Security 6.5 — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/firewall.html)
- [Spring Security 6.5 — Servlet HTTP Security Headers](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html)
- [Spring Security 6.5 — Reactive HTTP Security Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html)
- [Spring Boot — Actuator and Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
