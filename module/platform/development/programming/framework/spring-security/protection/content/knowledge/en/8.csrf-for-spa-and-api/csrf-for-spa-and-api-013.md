# Avoiding Putting Tokens into Logs, Public Caches, or Paths

## Objectives and Scope

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, a CSRF token is evidence actively sent by the frontend so the backend can verify state-changing requests instead of trusting browser-auto-attached session cookies alone. If the token is recorded in **URLs, access logs, analytics, APM, CDNs, or public caches**, this defense layer can weaken or leak into unauthorized contexts.

This lesson focuses on **minimizing CSRF token exposure** across Single-Page Application (SPA) flows, the **GET /api/csrf** endpoint, HTML forms, and HTTP layers: **Servlet, Reactive/WebFlux, proxies, gateways, CDNs, browsers, cookies, CORS, security headers, CSP, HSTS, and session protection**.

After this lesson, learners will be able to:

1. Classify risks when **raw CSRF tokens** or **XOR-masked tokens** enter logs, response caches, URLs, Referer headers, and telemetry.
2. Explain why CSRF tokens need the right **session context and access control**, even though the token itself is not a session credential.
3. Design a bootstrap GET returning tokens via a **JSON body** or appropriate cookie without placing tokens in query strings or paths.
4. Distinguish **Cache-Control: no-store**, no-cache, private, max-age=0, and Vary.
5. Implement a CSRF endpoint with no-store on Spring Security **Servlet** and **WebFlux**.
6. Build a **logging allowlist**, avoiding capturing request/response bodies and sensitive headers.
7. Design MockMvc/WebTestClient tests and CDN/browser checks to detect token leakage.
8. Handle incidents when tokens appear in logs, links, screenshots, or shared caches.

## 1. Threat Model: A CSRF Token Is Not a Password, Yet Must Not Be Public

Browsers can automatically send authentication cookies like JSESSIONID or HttpOnly JWTs on matching requests. CSRF protection requires an additional value that the legitimate frontend obtains and **explicitly sends** in a header or form parameter.

An attacking site can trigger certain requests to the backend, yet normally **cannot read the session-matching CSRF token** due to the same-origin policy and related defenses.

**Understand the actual severity accurately:**

- A CSRF token **is not a standalone login credential**. Having a token without a valid session cookie does not establish an authenticated session.
- However, if a token for an active session leaks to an actor able to abuse the victim's browser—or alongside another credential leak—it can help bypass CSRF protection.
- Exploitability depends on the repository, request handler, cookie scope, session binding, and how the browser sends credentials. Do not claim every token leak automatically leads to account takeover.
- **Same-origin XSS** can read JavaScript-readable tokens or call APIs directly within the user's session; CSRF does not replace XSS defense.
- A Bearer-only API has a different CSRF threat model, yet **JWTs, Authorization headers, and refresh tokens must never leak** into logs/URLs/caches either.

### 1.1. Proper Token Issuance Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant SPA as Frontend SPA
    participant B as Browser cookie jar
    participant SEC as Spring Security
    participant API as API handler
    SPA->>SEC: GET /api/csrf + session cookie
    SEC->>SEC: Repository supplies expected token
    SEC-->>SPA: JSON token, Cache-Control no-store
    SPA->>SPA: Keep token in memory
    SPA->>SEC: POST /api/orders + cookie + X-CSRF-TOKEN
    SEC->>SEC: CsrfFilter compares expected and actual
    SEC->>API: Allow through only when CSRF is valid
    API-->>SPA: Business response
~~~

**Never transmit tokens in URLs**:

~~~http
GET /api/csrf?token=secret-value HTTP/1.1
GET /api/action/secret-value HTTP/1.1
POST /api/orders?_csrf=secret-value HTTP/1.1
~~~

Those URLs can be recorded by proxies, load balancers, browsers, monitoring, and support tools. The token-fetching endpoint should be **GET /api/csrf with no secrets in query/path**, returning the token in the response body per policy.

### 1.2. Data Classification Table

| Data | Should it appear in normal logs/URLs? | Reason |
| --- | --- | --- |
| Raw CSRF token | No | Can serve as proof to pass CSRF in matching context |
| XOR-masked CSRF token | No | Can still be decoded and accepted by the request handler |
| JSESSIONID / session cookie | No | Session credential |
| JWT access token / refresh token | No | Directly usable credential |
| Authorization and Cookie headers | No | Typically carry credentials or CSRF tokens |
| Passwords, recovery codes | No | Standalone secrets |
| Random request correlation ID | Yes if free of secrets | Used to trace events |
| Route template like /api/orders/{id} | Yes when template holds no sensitive data | Avoid logging raw URLs/paths |

**Prefer a logging allowlist**: log only explicitly approved fields rather than logging everything and trying to strip every sensitive key variant afterward.

## 2. Where Can Tokens Leak?

### 2.1. Query Strings, Paths, History, and Referer

If a token appears in a URL such as:

~~~text
https://api.example.com/orders?csrf=actual-token
https://app.example.com/checkout/actual-token
https://app.example.com/profile#csrf=actual-token
~~~

risks arise from:

- **Browser history, bookmarks, tab sync, clipboard, screenshots**.
- **Nginx/Apache access logs**, API gateways, ingress, WAFs, load balancers, and CDNs.
- **Analytics, APM, error reports, session replay, HAR exports**.
- **Referer** headers on certain navigations/resource loads, depending on Referrer-Policy and browser.
- **URLs shared over chat/email**, pasted into support tickets, or copied into debug tools.

The fragment after `#` is normally not sent in HTTP requests, yet **still appears in browser history and can be captured by scripts, analytics, or screen recordings**. Hence fragments are **not a safe place to store CSRF tokens**.

**Referrer-Policy: no-referrer** can limit URL leakage across outbound requests, yet **does not fix a design that puts tokens into URLs**.

### 2.2. Application Logs and Access Logs

~~~java
// ANTI-PATTERN: may log query strings containing tokens.
logger.info("Request URL {}?{}", request.getRequestURL(),
    request.getQueryString());

// ANTI-PATTERN: request body may contain _csrf and other secrets.
logger.debug("Request body {}", requestBody);

// ANTI-PATTERN: Cookie and Authorization reside in headers.
logger.info("Incoming headers {}", headerMap);
~~~

Using **request.getRequestURI()** instead of the full URL is still unsafe if tokens were ever placed in a **path segment**. Logs should only record a verified **route template** (e.g., `/api/orders/{id}`), HTTP method, status, error category, and correlation ID. Never log raw paths or query strings for endpoints that may carry sensitive data.

### 2.3. Response Bodies and APM

A bootstrap GET typically returns:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"headerName":"X-CSRF-TOKEN","token":"actual-token"}
~~~

Even with a clean URL, **the response body holds the token**. If middleware, APM, or an error reporter captures **full response bodies**, the token still enters telemetry. Cache-Control does not redact data in logs or APM; configure redaction separately.

### 2.4. Frontend Logs

Never put tokens into **console.log**, breadcrumbs, session-replay recordings, analytics events, JavaScript router URLs, URLSearchParams, query strings, or crash reports. When an SPA uses session-scoped CSRF tokens, holding the token in **memory** is usually appropriate; avoid persisting tokens long-term in localStorage.

With **CookieCsrfTokenRepository**, XSRF-TOKEN may need HttpOnly=false so the SPA can read it. That does **not** mean JSESSIONID should also be JavaScript-readable. Authentication cookies should be HttpOnly and HTTPS/Secure; the browser still sends them per cookie policy without exposing values to scripts.

## 3. Raw Tokens, XOR-Masked Tokens, and HTML Forms

Spring Security can store the raw expected token in **HttpSessionCsrfTokenRepository** or **CookieCsrfTokenRepository**, while **XorCsrfTokenRequestAttributeHandler** generates a masked representation on the request attribute to mitigate **BREACH** risks when tokens appear in compressed responses.

| Location | Value | Should It Be Logged? |
| --- | --- | --- |
| Session repository | Raw expected token | No |
| XSRF-TOKEN cookie | Raw token | No |
| HTML form hidden field from XOR handler | Masked token | No |
| SPA X-XSRF-TOKEN header | Raw or masked per contract | No |
| JSON GET bootstrap | Token formatted per handler | No |
| CsrfFilter | Actual/expected tokens compared | Log only error category, never values |

**A masked token is not public data.** It remains a value the handler can accept to verify requests. Never place it in URLs/logs merely because the string randomizes across GETs.

### 3.1. Never Use a CSRF Token as a Trace ID

CSRF tokens can be cleared/refreshed on login/logout or session timeout, and masked representations vary across responses. They are unstable and **not meant for tracing**.

Generate an independent, random correlation ID containing no credentials. Log the correlation ID, categorized business code, route template, status, and exception type. Never log actual or expected tokens.

### 3.2. SSR HTML Containing Tokens Also Needs a Cache Policy

~~~html
<form method="post" action="/profile">
  <input type="hidden" name="_csrf" value="masked-token">
  <button type="submit">Save</button>
</form>
~~~

With Thymeleaf/JSP or SSR templates, HTML containing a session-scoped hidden CSRF token **must never enter a shared cache keyed identically across all users**. XOR masking mitigates one side channel, **not Cache-Control and cache partitioning**.

In particular, never cache an HTML fragment holding user A's token and serve that fragment to user B. Exclude tokens from shared fragment caches or ensure token-bearing fragments are never cached across users.

## 4. Cache-Control: no-store Differs from no-cache, private, and Vary

For an endpoint returning CSRF tokens, the right choice is usually:

~~~http
Cache-Control: no-store
~~~

**no-store** instructs HTTP caches not to store any part of the request/response for reuse. It does not erase previously cached entries, clear browser history, or stop screenshots, server logs, APM, or a script that already received the token from keeping it in memory.

### 4.1. Comparing Cache Directives

| Directive | Primary Meaning | Sufficient for Session-Scoped Tokens? |
| --- | --- | --- |
| **no-store** | Caches must not store request/response for reuse | **Preferred** for CSRF bootstrap |
| **no-cache** | Caches may store it, yet must revalidate before reuse | Not equivalent to no-store |
| **private** | Shared caches must not store, private caches still may | Helpful, yet weaker than no-store |
| **max-age=0** | Zero freshness lifetime | Caches may still store it |
| **must-revalidate** | Must revalidate once stale | Does not forbid storage |
| **Vary: Cookie** | Hints caches to key by Cookie | Does not replace no-store and risks cache-key misconfiguration |
| **Vary: Origin** | Important when CORS responses vary by Origin | Does not prevent cross-session token leaks |
| **Pragma: no-cache** | Compatibility for legacy HTTP caches | Does not replace no-store |

**Apply no-store to JSON tokens, token-bearing SSR forms/HTML, and sensitive authenticated responses per policy.** There is no need to put no-store on all public assets like CSS, versioned JS, or static images.

### 4.2. Set-Cookie Is Not a Cache-Prevention Policy

~~~text
User A: GET /api/csrf + JSESSIONID=A
CDN: caches JSON token-A under a URL-only cache key
User B: GET /api/csrf + JSESSIONID=B
CDN: serves cached JSON token-A to B
~~~

A's token may fail against B's session causing 403 on POST, yet **protected per-user data was served to the wrong recipient**. Combined with a session leak or weak cookie-based CSRF scheme, the risk worsens.

**Set-Cookie alone does not guarantee every reverse proxy/CDN skips caching the body.** Custom cache rules can override expected defaults.

### 4.3. Verify Every Layer

~~~mermaid
flowchart LR
    A["SPA"] --> B["Browser cache"]
    B --> C["CDN/reverse proxy"]
    C --> D["Gateway/WAF"]
    D --> E["Spring Security"]
    E -->|Token response + no-store| D
    D --> C
    C --> B
    B --> A
~~~

Verify:

1. The backend emits **Cache-Control: no-store** whenever an endpoint returns tokens.
2. CDNs/gateways **bypass cache** for `/api/csrf`, login/logout/refresh, user-specific content, and token-bearing SSR pages.
3. Never use a URL-only cache key for responses that depend on session cookies.
4. Error responses must likewise never expose tokens or dump bodies into telemetry.
5. Never use **Vary: Origin/Cookie** as a substitute for no-store.
6. Clearing/purging old caches requires a separate step if tokens were cached before fixing config.
7. Testing tools must inspect **responses from the real edge**, not just curl hitting the origin server directly.

## 5. Spring Security Servlet: JSON Token GET with no-store

Example uses **Spring Boot 3, Spring Security 6.x, Java 17+** and **HttpSessionCsrfTokenRepository**. The SPA receives tokens via JSON while the backend stores expected tokens per session. This fits setups where browser and API sit on different hostnames and the frontend cannot read the API's host-only XSRF cookie.

### 5.1. SecurityFilterChain Keeping CSRF and Cache-Control

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BrowserSecurityConfiguration {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http)
            throws Exception {
        return http
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .cacheControl(Customizer.withDefaults()))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

Spring Security **adds default cache-control security headers** to reduce caching of sensitive responses; however, never blindly assume "the framework handled it" when token endpoints traverse proxies/gateways or controllers override headers.

**Set Cache-Control: no-store directly inside the token-issuing endpoint**, and verify the final response after all filters/gateways. If a project intentionally disables default security cache headers for public static assets, preserve explicit policies on responses holding tokens and session data.

**permitAll GET /api/csrf does not disable CsrfFilter** for POST/PUT/PATCH/DELETE. If an app has multiple SecurityFilterChains, the token-issuing GET and protected POSTs must use compatible repositories/request handlers.

### 5.2. Controller Issuing Tokens as JSON Without Placing Them in URLs

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletCsrfBootstrapController {

    record CsrfPayload(String headerName, String token) {}

    @GetMapping(
        path = "/api/csrf",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<CsrfPayload> csrf(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException(
                "CSRF filter is not configured");
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(
                token.getHeaderName(),
                token.getToken()));
    }
}
~~~

**Why this approach fits:**

1. The request is a fixed **GET /api/csrf**; no tokens appear in query strings or paths.
2. The controller retrieves the token from the Spring Security **request attribute** rather than inventing a parallel token generator.
3. Calling **token.getToken()** materializes deferred tokens when needed.
4. The response carries **no-store**, mitigating HTTP cache storage of token bodies.
5. JSON contains only **headerName and token**, omitting session IDs, JWTs, passwords, or unnecessary account data.
6. Never log **CsrfPayload** or ResponseEntity bodies in controllers, access logs, or APM.

**Raw/XOR note:** In Spring Security 6.x Servlet, request attributes are normally populated by **XorCsrfTokenRequestAttributeHandler** to mitigate BREACH. The JSON token may be a **masked token**. The frontend must return the exact JSON string in the server-specified header, and the request handler must decode that format. Never pair masked JSON with an SPA handler that treats every header as a raw cookie token.

### 5.3. Illustrative Response

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
X-Content-Type-Options: nosniff

{"headerName":"X-CSRF-TOKEN","token":"session-specific-token"}
~~~

If this is the first token GET of an anonymous session, Spring Security may create a session cookie to store the expected token. Session cookies must have appropriate **HttpOnly, Secure, and SameSite** attributes; the browser sends them on GET/POST per credentials and cookie policies.

**Do not test by pasting raw tokens from responses into bug reports.** When proving the endpoint works, report only that a valid token was returned, the header name, and cache-control; redact the token value entirely.

### 5.4. If Using CookieCsrfTokenRepository

For a same-origin SPA reading raw tokens from the XSRF-TOKEN cookie, you can choose **CookieCsrfTokenRepository.withHttpOnlyFalse()** and a raw-header handler.

GET /api/csrf can return **204 No Content** and merely **materialize the token**, letting the frontend read the XSRF cookie. Yet cross-hostname browsers cannot read the API's host-only cookie via document.cookie; those cases need another design such as JSON tokens and a matching handler.

Even a 204 response emitting Set-Cookie should carry **Cache-Control: no-store** and proxy bypass, without logging cookies or tokens.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CookieCsrfBootstrapController {

    @GetMapping("/api/csrf-cookie")
    ResponseEntity<Void> bootstrap(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException("CSRF not configured");
        }

        token.getToken();
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

This is an **architectural variant**; do not deploy two endpoints serving the same purpose without clearly aligning repositories, request handlers, and frontend code. Cookie repositories and session repositories have different lifecycle constraints.

## 6. Reactive/WebFlux: no-store with Mono<CsrfToken>

WebFlux does not use HttpServletRequest/HttpSecurity. Its equivalents are **ServerHttpSecurity**, **SecurityWebFilterChain**, **CsrfWebFilter**, **ServerWebExchange**, **WebSession**, and **Mono<CsrfToken>**.

### 6.1. Reactive Security Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain browserReactiveChain(ServerHttpSecurity http) {
    return http
        .csrf(Customizer.withDefaults())
        .headers(headers -> headers
            .cache(Customizer.withDefaults()))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().permitAll())
        .build();
}
~~~

Across Spring Security WebFlux releases, **headers.cache(...)** manages cache-control security response headers; exact APIs may vary slightly by version. What is mandatory for this lesson is that **the token endpoint explicitly sets no-store** and final responses are verified at gateways/browsers. If using another API version, check the JavaDoc of your resolved version rather than dropping cache config.

### 6.2. Reactive Controller Issuing Tokens

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfBootstrapController {

    @GetMapping(
        path = "/api/csrf",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF filter is not configured"));
        }

        return tokenMono.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken())));
    }
}
~~~

**Never call block() in a WebFlux controller** to retrieve the token. The Mono must be subscribed by the response pipeline so the repository can load/create the token for the right WebSession.

**Never log the entire exchange** or response body, as it may contain cookies, JWTs, CSRF tokens, and personal data. Also never call **exchange.getRequest().getURI().toString()** for automatic logging: URIs can hold query strings.

### 6.3. Token Format and no-store Are Independent

WebFlux 6.x may use **XorServerCsrfTokenRequestAttributeHandler** to format tokens with XOR/BREACH protection. Clients submit the JSON token per the selected handler.

**Cache-Control: no-store does not fix a raw/XOR mismatch**, and **the right request handler does not make public caching safe**. Test both layers independently.

## 7. Frontend: Keep Tokens in Memory and Send the Right Header

A cross-origin SPA receiving tokens via JSON should keep them in session memory, never placing them in URLs or telemetry.

~~~javascript
const API_BASE = "https://api.example.com";
let csrfForCurrentSession = null;

async function getCsrfToken() {
  const response = await fetch(API_BASE + "/api/csrf", {
    method: "GET",
    credentials: "include",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("CSRF bootstrap failed: " + response.status);
  }

  const data = await response.json();

  if (!data || typeof data.token !== "string" ||
      typeof data.headerName !== "string") {
    throw new Error("Unexpected CSRF response");
  }

  return data;
}

async function ensureCsrf() {
  if (csrfForCurrentSession) return csrfForCurrentSession;
  csrfForCurrentSession = await getCsrfToken();
  return csrfForCurrentSession;
}

async function updateProfile(payload) {
  const csrf = await ensureCsrf();

  const response = await fetch(API_BASE + "/api/profile", {
    method: "PATCH",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(payload)
  });

  if (response.status === 403) {
    throw new Error("Forbidden: verify CSRF and authorization");
  }
  if (!response.ok) {
    throw new Error("Request failed: " + response.status);
  }
  return response.status === 204 ? null : response.json();
}

function clearCsrfAfterAuthenticationChange() {
  csrfForCurrentSession = null;
}
~~~

**Never print to console** the `data` object, `csrf`, response body tokens, or headers. A 403 response does not always mean CSRF; it can indicate missing permissions. Never auto-retry unsafe PATCH/POST requests without classifying the error and verifying idempotency.

### 7.1. Two Anti-Cache Layers in Fetch and HTTP Responses

- **cache: "no-store"** in fetch controls how the browser uses its own HTTP cache for the request.
- **Cache-Control: no-store** in the response instructs HTTP caches downstream.
- **CDN bypass** is a proxy/edge policy that must be configured and tested separately.
- **APM/log redaction** is a telemetry collection policy that cannot be inferred from the three above.

Never treat any single option above as sufficient alone.

### 7.2. Login/Logout Must Refresh Tokens Without Logging Them

After successful login or logout, the old token may be cleared by **CsrfAuthenticationStrategy** or **CsrfLogoutHandler** in Servlet. The frontend must refresh the token for the active session, for example:

~~~text
GET /api/csrf anonymous -> token A
POST login with token A and session cookie
Backend authenticates successfully; token A may be cleared
clearCsrfAfterAuthenticationChange()
GET /api/csrf authenticated -> token B
Business POST with token B
POST logout with active token B
clearCsrfAfterAuthenticationChange() after logout succeeds
GET /api/csrf anonymous -> token C if needed
~~~

**Never clear the in-memory token before POST logout** if logout requires a CSRF token; clear it only after the backend confirms logout. Across multiple tabs and late bootstrap GETs, use a generation/epoch counter to stop stale-session responses from overwriting fresh tokens.

Throughout all these transitions, tokens still never belong in URLs, analytics, or logs.

### 7.3. CORS for the JSON Token GET

If the SPA and API are cross-origin, GET /api/csrf normally needs **credentials: include** and a CORS response with the **exact origin**:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
~~~

**Wildcard CORS or arbitrary Origin reflection with credentials is dangerous** on cookie/session-scoped token endpoints. CORS does not replace CsrfFilter or no-store, nor does it let JavaScript on another subdomain read the API's host-only cookies.

## 8. Servlet Logging Allowlist Without Dumping Headers/Bodies

Operational logs need to answer: which request, what operation type, what status, and which error category. They do **not** need raw tokens.

### 8.1. HandlerInterceptor Logging Only the Route Template

Example with Spring MVC on Servlet:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.HandlerMapping;

@Component
final class SafeAuditInterceptor implements HandlerInterceptor {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeAuditInterceptor.class);

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {

        Object pattern = request.getAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);

        String route = (pattern instanceof String value)
            ? value
            : "unmapped";

        LOG.info("http method={} route={} status={}",
            request.getMethod(), route, response.getStatus());
    }
}
~~~

Register the interceptor via **WebMvcConfigurer.addInterceptors(...)** per your app config. The goal is logging the MVC-resolved **route template**, never raw URLs/queries, cookies, bodies, or CSRF headers.

**Limitation:** Requests blocked by Spring Security **before reaching MVC** may never hit HandlerInterceptor. To audit 403s from CsrfFilter, add an **AccessDeniedHandler/AuthenticationEntryPoint** or security audit hook that logs only the error category, status, and correlation ID—**never** exception messages holding untrusted data or request dumps.

### 8.2. Safe Audit Record

~~~text
timestamp=... correlationId=... method=POST
route=/api/orders status=403 errorType=INVALID_CSRF
~~~

Never record:

~~~text
cookie=JSESSIONID=...
csrfExpected=...
csrfProvided=...
authorization=Bearer ...
requestBody={"_csrf":"..."}
~~~

Diagnostic info that suffices is usually: **missing vs. invalid CSRF, which chain handled the request, whether authentication was present, route template, HTTP method, status, and trace ID**. For unresolved routes, log a fixed label like **unmapped** instead of raw paths.

### 8.3. Exception Handlers Must Also Avoid Exposure

Avoid returning to clients or logging objects containing full requests, headers, session attributes, or CSRF tokens. Error responses should carry a stable error code and trace/correlation ID:

~~~json
{"error":"REQUEST_FORBIDDEN","correlationId":"req-7e93"}
~~~

This is **illustrative data**, not an instruction to embed tokens inside correlation IDs. Error handlers must not log stack traces containing raw request bodies in production unless scrubbed/redacted.

## 9. Hardening Observability, Proxies, APM, and Analytics

Even when controllers never log tokens, other layers still might:

| Layer | Data Easily Captured | How to Handle |
| --- | --- | --- |
| **Reverse proxy access logs** | Full request URL and query, headers if configured | Log method/status + normalized route; omit bodies/secret headers |
| **API gateway/WAF** | Cookies, Authorization, JSON bodies, queries | Redact and tune per-endpoint collection rules |
| **APM/tracing** | Request params, headers, response bodies, exception metadata | Allowlist attributes; disable body capture on token endpoints |
| **Error reporting** | Breadcrumbs, fetch URLs, headers, response bodies | Scrub sensitive fields before upload |
| **Frontend analytics** | Current URL, query, event payloads | Never attach tokens; filter sensitive routes/queries |
| **Session replay** | Network payloads, form fields | Mask token fields; disable capture where needed |
| **CDN cache/logs** | URL cache keys, Set-Cookie, response bodies | Bypass `/api/csrf`; restrict edge log access |
| **Service mesh** | HTTP metadata, tracing baggage | Never pass tokens in baggage/tracing labels |
| **Support tickets / HAR** | Raw network requests/responses | Redact before sharing and restrict access |

**Safety is never achieved by renaming field `token` to `t`.** Audit **values and data flows**; a JSON token might get renamed during refactoring.

### 9.1. Why Default Access Logs Must Be Audited

Many web servers include the **request line**—method plus URI and query string—in default log formats. If tokens ever travel in query parameters, they get persisted automatically even when Spring code logs nothing.

Check actual log formats on **Nginx/Apache/Envoy/API Gateway/Ingress** in your deployment. **Never just turn off application loggers**, and never assume proxies ship with safe defaults.

### 9.2. Never Put Tokens into Tracing Baggage

Tracing baggage propagates across services and gets copied into spans, logs, and telemetry backends. Never use CSRF tokens as trace IDs, baggage values, span attributes, metric labels, or partition keys. Use random correlation IDs and categorized metadata.

### 9.3. Never Redact Late After Data Has Left the System

If a telemetry SDK already uploaded bodies/tokens to an external vendor before local logs filter them, secrets have already leaked. **Redaction must happen before collection or transmission**, and the full pipeline must be tested.

## 10. Referrer-Policy, CSP, HSTS, and Cookies Are Supplementary Layers

| Mechanism | Purpose | What It Does Not Solve |
| --- | --- | --- |
| **Cache-Control: no-store** | Stops HTTP caches from storing token responses | Does not scrub tokens from logs/APM |
| **Referrer-Policy: no-referrer** | Stops browsers from sending source URLs in Referer | Does not erase tokens already in URLs or history |
| **Content-Security-Policy (CSP)** | Reduces unwanted scripts and exfiltration paths | Does not replace CSRF or output encoding |
| **XSS prevention** | Stops malicious scripts from reading tokens in origin | Does not replace authentication/authorization |
| **HTTPS/HSTS** | Protects tokens in transit | Does not stop apps from logging tokens |
| **HttpOnly session cookie** | Prevents JS from reading session IDs directly | Browser can still auto-send cookies |
| **SameSite** | Limits certain cookie-bearing cross-site requests | Does not replace CSRF in every context |
| **CORS allowlist** | Restricts which JS origins can read JSON tokens | Does not replace no-store or CsrfFilter |
| **HTTP firewall** | Blocks anomalous HTTP requests | Does not detect tokens leaking into APM |

Illustrative response for sensitive pages:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'; object-src 'none'
~~~

This is **illustrative**, not a universal CSP: external scripts, OAuth redirects, iframes, and API origins may need tailored policies. **HSTS includeSubDomains** is only safe when every subdomain genuinely runs HTTPS.

Never reuse a **CSRF token as a CSP nonce, OAuth state, trace ID, or session identifier**. Each mechanism has a distinct purpose, exposure boundary, and lifecycle.

Even with a strict Referrer-Policy, **still never put CSRF tokens in URLs**: browser history, analytics, and access logs can still retain URLs.

## 11. MockMvc: Testing That Servlet Does Not Cache Tokens

Assuming **ServletCsrfBootstrapController** from section 5, a SecurityFilterChain with CSRF enabled, and **spring-security-test**.

### 11.1. Bootstrap GET Contains no-store

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfNoStoreServletTests {

    @Autowired MockMvc mvc;

    @Test
    void tokenEndpointMustNotBeStored() throws Exception {
        mvc.perform(get("/api/csrf"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")))
            .andExpect(header().doesNotExist(
                HttpHeaders.LOCATION))
            .andExpect(jsonPath("$.headerName").isNotEmpty())
            .andExpect(jsonPath("$.token").isNotEmpty());
    }
}
~~~

The test never prints token values to output. **MockMvc only verifies the application's response**, not that CDNs/gateways honored no-store; run end-to-end tests through your real edge.

### 11.2. Session Token Must Be Sent on Unsafe Requests

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfSessionServletTests {

    @Autowired MockMvc mvc;

    @Test
    void patchNeedsCsrfTokenInSameSession() throws Exception {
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

        mvc.perform(patch("/api/profile")
                .session(session)
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"A\"}"))
            .andExpect(status().isForbidden());

        mvc.perform(patch("/api/profile")
                .session(session)
                .with(user("alice"))
                .header(headerName, token)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"A\"}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**Limitations:** This sample assumes a real PATCH endpoint exists, the user is authorized, and input is valid. **user("alice")** mocks Authentication without testing real login. Add assertions that **no data changed** when 403 occurs, and test mismatched sessions plus stale tokens after login/logout.

**Never enable MockMvc print() in public CI logs** on responses containing tokens. Assert structure, cache directives, and statuses instead of dumping bodies.

## 12. WebTestClient: Testing WebFlux no-store and CsrfWebFilter

### 12.1. Reactive Token Bootstrap

~~~java
import org.springframework.http.HttpHeaders;

// Test body snippet; webTestClient must be wired with a real SecurityWebFilterChain.
webTestClient.get().uri("/api/csrf")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        HttpHeaders.CACHE_CONTROL, ".*no-store.*")
    .expectBody()
    .jsonPath("$.headerName").isNotEmpty()
    .jsonPath("$.token").isNotEmpty();
~~~

**valueMatches** detects `no-store` even when responses include additional directives. Never print the JSON body into test logs.

### 12.2. Reactive Unsafe Requests Require a Token

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test body snippet; requires java.util.Map and a real PATCH controller.
webTestClient.mutateWith(mockUser("alice"))
    .patch().uri("/api/profile")
    .bodyValue(Map.of("displayName", "A"))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .patch().uri("/api/profile")
    .bodyValue(Map.of("displayName", "A"))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

**mockUser()** and **csrf()** only simulate security in test mode and do not verify cookie/WebSession and JSON token synchronization. Integration tests must GET /api/csrf, preserve cookies/WebSession across the client, PATCH with missing/invalid/valid tokens, and observe login/logout lifecycles.

## 13. Testing CDNs, Proxies, Telemetry, and URL Leakage

### 13.1. Two Separate Sessions Traversing the Real Edge

Prepare **sessions A and B** in an authorized test environment:

1. User A GETs `/api/csrf` through the CDN and verifies a `no-store` response.
2. User B GETs the same URL with a different session cookie, verifying `no-store` and that A's cached body is not served.
3. Inspect provider headers like **Age, X-Cache, CF-Cache-Status** if present; never infer behavior solely from token strings.
4. Verify CDN configuration bypasses `/api/csrf` and no rule overrides Cache-Control.
5. Test SSR pages holding hidden CSRF fields; ensure user A's HTML fragment/token is never served to B.
6. Test requests missing cookies and expired sessions; the endpoint must not return another session's data.
7. Use browser DevTools to inspect responses from the **real edge**, not only direct curl calls to the origin server.
8. Never paste real tokens into tickets; report only outcomes, routes, cache policies, and mis-served responses.

**XOR masking can produce different masked strings across responses even within the same session.** Never rely solely on token A differing from token B as proof that caches are not leaking.

### 13.2. Synthetic Canary in Staging to Verify Redaction

Use a synthetic test string, **never a production token**:

~~~text
TEST_CSRF_CANARY_7f81
~~~

In a controlled staging environment, send the canary in the target test field/header, then inspect **application logs, gateway logs, APM, tracing, error reporting, session replay, CDN logs, and CI artifacts**.

Expected test outcome: the canary string does not appear in sensitive telemetry stores, while safe metadata (method, route, status, error code, correlation ID) remains intact.

**Never use a canary in production and never emit real tokens to logs during testing.** Also audit configs directly, since telemetry sampling may skip capturing a request even when redaction is misconfigured.

### 13.3. Auditing Paths That Place Tokens into URLs

During authorized code reviews/tests, search for:

- Frontend code building queries/paths/fragments with `token`, `_csrf`, `session`, `auth`, `jwt`, `key`.
- Routers or redirects passing tokens in `Location`.
- HTML forms placing tokens in `action` URLs rather than form fields/headers.
- Console/debug/loggers recording full request URLs, request headers, or response bodies.
- Access logs capturing raw request lines with query strings.
- Tracing baggage and metric labels using tokens as identifiers.
- Template fragment caches or edge caches serving session-bound CSRF tokens.
- Emails, notifications, support tickets, or HAR exports containing tokens.

**Never print production tokens to a terminal and paste search results into reports.** Use authorized configs, synthetic test data, and redacted findings.

## 14. Incident Response When Tokens Have Leaked

Good prevention also needs a process for **incidents that already occurred**. When a CSRF token is discovered in access logs, CDNs, analytics, or shared URLs, never just delete one log line and declare victory.

### 14.1. Triage and Scoping

Determine:

1. **What data leaked?** Raw CSRF token, masked token, session cookie, JWT, Authorization header, or user data? Never record verbatim secret values in reports.
2. **Where did it leak?** Browser history, URLs, proxy logs, application logs, APM, session replay, CDN cache, screenshots, HARs, emails, or support tickets?
3. **Who could access it?** Internal ops teams only, or public / third-party systems?
4. **Time window?** Is the token still active or did the session expire, and did login/logout token rotation occur?
5. **Which repository?** HttpSessionCsrfTokenRepository, CookieCsrfTokenRepository, or a custom signed token?
6. **Did credentials leak alongside it?** If JSESSIONID/JWT/refresh tokens also appeared, severity is higher.
7. **Were unauthorized requests processed?** Check authentication/authorization audits and side effects, not just 403 counts.

**Never guess risk solely from the token string.** A token might be unexploitable without a session cookie or if expired, yet still constitutes secret exposure requiring investigation.

### 14.2. Stop the Leak Source First

- Remove code putting tokens into **query/path/redirect URLs**.
- Disable logging/telemetry capturing **Cookie, Authorization, X-CSRF-TOKEN, X-XSRF-TOKEN, request/response bodies** on sensitive endpoints; better yet, enforce an allowlist.
- Set **Cache-Control: no-store** and **bypass CDN caching** on token endpoints and token-bearing pages.
- Restrict CORS reading JSON tokens to **trusted origins**, never wildcards with credentials.
- Audit SSR fragment caches, SPA analytics, and session replay.
- Ensure new logs record only **correlation ID, route template, status, exception type**, and safe metadata.

### 14.3. Invalidate Exposed Data

Actions depend on repository and authentication system:

| Situation | Action to Consider |
| --- | --- |
| Active session CSRF token leaked | Invalidate the token or session per app-supported mechanisms; issue fresh tokens per lifecycle |
| JSESSIONID cookie or refresh token leaked | Consider session invalidation/revocation and credential-compromise response |
| Broad-domain XSRF cookie token leaked | Audit Domain/Path, cookie injection, and cookie deletion/rotation |
| CDN cached session-bound JSON token | Fix rules and **purge/invalidate** cached entries per provider |
| Logs/APM already captured secrets | Restrict access, delete/purge per retention and security rules, coordinate with third-party owners |
| Shared link contains a token | Revoke/rotate the corresponding token if still active; never just delete the link in one chat |

**There is no universal "rotate all CSRF tokens" command across all repositories.** For session-backed tokens, invalidating sessions invalidates tokens too, though it forces users to log back in. For cookie/custom implementations, inspect invalidation support and session binding so you do not create a false sense of security.

Avoid mass logouts or dropping all user sessions without evaluating impact and choosing appropriate measures; serious incidents follow your organization's incident response process.

### 14.4. Post-Remediation Verification

1. Re-run `no-store` bootstrap GET tests through both origin and edge.
2. Issue tokens across distinct test sessions and confirm zero shared-cache replay.
3. Verify app/proxy/APM/CI logs no longer contain the synthetic canary.
4. Confirm requests with missing/invalid CSRF tokens remain blocked with zero side effects.
5. Test login/logout, session timeouts, multi-tab flows, and frontend token refreshes.
6. Verify CSP/Referrer-Policy/HTTPS and cookie scopes remain accurate.
7. Update code-review rules and regression tests so the flaw cannot return.

## 15. Practice Exercises

**Exercise A — URL leakage:** In a test environment, send a request with a dummy token in the query string and inspect server/proxy access logs. Then switch the frontend to bootstrap GET body + POST header and verify logs hold no secrets.

**Exercise B — no-cache vs. no-store:** Build a JSON CSRF token endpoint with `no-cache`, then switch to `no-store`. Explain the difference between revalidation and forbidding storage; verify `Cache-Control` via MockMvc or WebTestClient.

**Exercise C — CDN bypass:** Call `/api/csrf` through a CDN using two test sessions A and B. Inspect `Age` and provider cache-hit metadata; confirm zero shared responses across sessions.

**Exercise D — Logging allowlist:** Write a HandlerInterceptor logging only method, route template, and status—never raw URIs, queries, headers, cookies, or response bodies. Verify with a synthetic canary.

**Exercise E — APM/session replay:** Check whether your SDK captures request/response bodies or hidden form inputs. Configure masking/exclusions for CSRF tokens and other credentials, then verify in staging.

**Exercise F — SSR forms:** Render a form with a masked hidden CSRF token; verify template fragment caches never share tokens across sessions and HTML responses carry proper cache policies.

**Exercise G — Cross-origin SPA:** Place the SPA on app.example.com and API on api.example.com, serving JSON tokens over a CORS allowlist with credentials include. Keep cookie Domain narrow; verify the frontend never puts tokens in URLs or logs.

**Exercise H — Login/logout:** Fetch a pre-login token, perform real login, fetch a fresh token, and log out with the active token. Never log A/B/C; test only request status, session, and side effects.

**Exercise I — WebFlux:** Use `Mono<CsrfToken>` in a bootstrap GET, add `no-store`, verify the token with WebTestClient, and confirm zero data writes on CSRF-rejected requests.

**Exercise J — Incident response tabletop:** Assume a CSRF token leaked alongside JSESSIONID in APM. List steps for locking access, halting logging, handling sessions/tokens, purging/retention, and re-verification; explain why this differs from leaking only a masked CSRF token.

## 16. Deployment Checklist and Principles to Remember

### 16.1. Pre-Production Checklist

| Item | PASS/FAIL Question |
| --- | --- |
| **URL** | Are zero CSRF/JWT/session tokens placed in query strings, paths, fragments, redirect Locations, or shared links? |
| **Bootstrap GET** | Does GET /api/csrf return tokens via JSON body or cookie per contract with zero secrets in the URL? |
| **Cache-Control** | Does the endpoint set `no-store` and is the direct Spring response tested? |
| **Edge/CDN** | Do token routes and token-bearing HTML pages bypass cache with no custom rule overriding `no-store`? |
| **Logs** | Do apps, proxies, WAFs, and gateways log only essential metadata without dumping sensitive headers/bodies? |
| **Telemetry** | Do APM, tracing, analytics, session replay, and CI avoid capturing tokens or cookies? |
| **Errors** | Do 401/403/exception responses omit tokens and raw request dumps? |
| **CORS** | Are JSON tokens readable only by trusted browser origins, with no wildcard + credentials? |
| **CSRF filter** | Are POSTs with missing/invalid tokens rejected with unchanged data? |
| **Session** | Are tokens/sessions resynced after login/logout and session timeouts? |
| **Raw/XOR** | Does the frontend send tokens matching the repository/request handler without mixing masked JSON into raw handlers? |
| **HTTPS/HSTS/CSP** | Are security headers configured appropriately for deployment without accidentally exposing URLs/secrets? |
| **Cookies** | Are session cookies HttpOnly and Secure, and XSRF cookies JS-readable only if required by protocol? |
| **Staging canary** | Do redaction tests find zero synthetic tokens in log/observability systems? |
| **Incident response** | Are owners, cache-purge access, log retention handling, and token/session invalidation procedures defined? |

### 16.2. Ten Core Principles

1. **A CSRF token is not a password, yet its exposure scope must still be tightly restricted.**
2. **Never put tokens into URLs/paths/queries/fragments**; Referrer-Policy does not make token-bearing URLs safe.
3. **GET /api/csrf returns tokens in the response body/cookie as designed**, never accepting tokens via query parameters.
4. **Cache-Control: no-store** is the preferred directive for session-scoped token responses; no-cache, private, max-age=0, and Vary are not full substitutes.
5. **CDNs and proxies must bypass shared caching** for token endpoints; Set-Cookie is not a guarantee of safe caching.
6. **Logging uses a metadata allowlist**, never dumping headers, request/response bodies, or URLs containing sensitive data.
7. **XOR-masked tokens are still protocol-sensitive data** and must never be logged or placed in URLs.
8. **Servlet and WebFlux have different endpoints/APIs**, yet both require `no-store`, CSRF verification, and cross-layer redaction.
9. **CORS, CSP, HSTS, SameSite, HttpOnly, and HTTP firewalls are supplementary layers**, not replacements for keeping CSRF tokens confidential and verifying them.
10. **Test across origin, edge/CDN, browser, and observability**, not just a single 200 response or passing MockMvc test.

**Conclusion:** In Spring Security, CSRF design is incomplete if you enable CsrfFilter while letting tokens leak into URLs, access logs, or public caches. Treat the token as **a session-context value requiring controlled circulation**: issue it from an uncached endpoint, transmit it via headers/forms per contract, exclude it from logs and analytics, and verify each HTTP/observability layer independently. When an incident occurs, stop the leak source, handle exposed tokens/sessions, and verify with regression tests.

## Official References

- [Spring Security 6.5 — Servlet CSRF, SPAs, and request handlers](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — Servlet Security HTTP Response Headers / Cache Control](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html)
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — Reactive Security HTTP Response Headers / Cache Control](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html)
- [Spring Security 6.5 — Servlet CORS](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — Reactive CORS](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control)
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)




