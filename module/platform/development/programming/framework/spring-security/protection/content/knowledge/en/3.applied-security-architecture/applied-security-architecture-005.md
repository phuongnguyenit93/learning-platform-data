# Header-Writing Layer Before Response Commit

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection on both Servlet and Reactive WebFlux.  
> **Focus:** How Spring Security adds security headers **while the response is still mutable**, including responses returned early by security filters, and how to verify those headers actually reach the browser across proxies, TLS, and error handling.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish between **setting a header**, **writing headers to the HTTP response**, and a **committed response**; identify when status, headers, or cookies can still be modified.
2. Explain the role of `HeaderWriterFilter` and `HeaderWriter` implementations on Servlet; compare them with `HttpHeaderWriterWebFilter` and `ServerHttpHeadersWriter` on WebFlux.
3. Predict whether headers appear on `200`, `204`, `302`, `401`, `403`, CORS preflight, and error responses based on **the path through the security chain**, not the status code alone.
4. Configure CSP, HSTS, and other security headers appropriately for browsers and APIs; distinguish them from CORS headers, cookies, and CSRF tokens.
5. Explain the impact of `sendError`, `sendRedirect`, `flushBuffer`, streaming responses, reverse proxies, and overwritten headers.
6. Write MockMvc/WebTestClient tests for normal responses and early-blocked responses, while identifying what must be verified over real HTTPS and browsers.
7. Diagnose cases where headers are missing, misconfigured, or not enforced by the browser even when configuration code ran.

## 2. What Does "Committing" an HTTP Response Mean?

An HTTP response consists of a status, headers, and a body. When the server **commits the response**, the status and headers are locked in for transmission; the application can no longer expect to modify them for that response.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'
Strict-Transport-Security: max-age=31536000; includeSubDomains

<!doctype html>
<html>...</html>
```

In this example:

- `Content-Type` describes the body; `X-Content-Type-Options` reduces MIME sniffing.
- `Content-Security-Policy` (CSP) restricts content sources the browser may load/execute.
- `Strict-Transport-Security` (HSTS) instructs the browser to use HTTPS on subsequent connections after receiving the header over valid HTTPS.
- Headers **must be present before the response commits** to be reliably delivered to the client. Calling `setHeader(...)` after commit cannot alter HTTP headers already sent over the wire.

### 2.1. Milestones in a Response's Lifecycle

```mermaid
flowchart TD
    A["Request enters filter chain"] --> B["Select SecurityFilterChain / SecurityWebFilterChain"]
    B --> C["Register or prepare header writers"]
    C --> D["Filters and handler process request"]
    D --> E{"Response committed?"}
    E -- "No" --> F["Can set status / header / cookie"]
    F --> G["Write security headers before commit point"]
    G --> H["Commit: status and headers finalized"]
    E -- "Yes" --> I["Cannot alter headers already sent"]
    H --> J["Body/stream continues or completes"]
    I --> J
```

Several operations can trigger commit depending on the Servlet container, response wrapper, or reactive HTTP server: `flushBuffer()`; writing enough body bytes to overflow the buffer; `sendError()`; `sendRedirect()`; flushing the output stream; or a WebFlux pipeline beginning to write the response. Do not assume all of these behave identically across every container or version.

**Distinguish two actions:**

- **Setting a header value** on the response object: e.g., `response.setHeader("X-Content-Type-Options", "nosniff")`. This value may still sit in a buffer, not yet on the wire.
- **Committing the response**: the server finalizes status/headers and begins transmitting the response. After this point, header-adding code cannot alter transmitted headers.

### 2.2. Response "Completion" Differs from "Commit"

A response can **commit before the body finishes**; this is especially common when streaming large payloads or sending `Flux`/SSE on WebFlux. The phrase "header-writing layer before the response finishes sending" is more accurately understood as: **headers must be written before the commit point**, which often occurs **before the body completes**.

```text
Create response  ──────► set headers ──────► COMMIT ──────► write body ──────► complete
                                               ^
                                 Last point to modify headers
```

Never place logic adding CSP/HSTS inside an `onComplete` callback or in code running after the body has flushed; by then it is too late.

## 3. Servlet: What Does `HeaderWriterFilter` Do?

In Spring Security Servlet, `HeaderWriterFilter` is the security filter responsible for applying the `HeaderWriter` instances configured by `HttpSecurity.headers(...)`. Each writer sets one or more headers according to policy.

Summary of responsibilities:

| Component | Role |
|---|---|
| `HttpSecurity.headers(...)` | Configures header policies when building `SecurityFilterChain`. |
| `HeaderWriterFilter` | Runs in the security chain, coordinating header writes while the response is still mutable. |
| `HeaderWriter` | Sets specific headers such as cache control, nosniff, frame protection, HSTS, or CSP. |
| Servlet `HttpServletResponse` | Buffers status/headers/body; exposes `setHeader`, `addHeader`, `sendError`, `sendRedirect`, `isCommitted`. |
| Servlet container | Manages commit timing and transmits response bytes to the client. |

Spring Security does not depend on controllers manually invoking each header writer. When `HeaderWriterFilter` is present and the request reaches it, it can protect both controller-generated responses **and** responses terminated early by downstream filters.

### 3.1. Relative Position of the Header-Writing Filter

Conceptual diagram:

```mermaid
flowchart TD
    A["Servlet container"] --> B["DelegatingFilterProxy"]
    B --> C["FilterChainProxy"]
    C --> D{"HTTP firewall + select SecurityFilterChain"}
    D -- "Rejected" --> X["Rejected response before header filter"]
    D -- "Chain selected" --> E["SecurityContext / HeaderWriterFilter / ..."]
    E --> F["CorsFilter"]
    F --> G["CsrfFilter"]
    G --> H["Authentication filters"]
    H --> I["ExceptionTranslationFilter + AuthorizationFilter"]
    I --> J["DispatcherServlet / controller"]
    F --> K["May return preflight response"]
    G --> L["May return CSRF 403"]
    H --> M["May return auth 401/302"]
    I --> N["May return access denied 403"]
    J --> P["Write headers before response commit"]
    K --> P
    L --> P
    M --> P
    N --> P
```

**Diagram limitations:** Actual security filters vary by version and enabled features. `HeaderWriterFilter` typically sits ahead of CORS/CSRF/authentication/authorization filters in a standard filter chain, yet it is not the very first component for every HTTP request. The HTTP firewall and custom filters outside the security chain can terminate requests before `HeaderWriterFilter` runs.

### 3.2. Write Immediately or Write on Commit?

On Servlet, `HeaderWriterFilter` coordinates with a response wrapper so headers can be written **right as the response is about to commit** or at an appropriate exit point of the filter. Some versions provide an option to write headers eagerly, though you should not rely on internal flags to paper over design issues.

Mental model to remember:

```text
HeaderWriterFilter receives request
   ├─ Prepares HeaderWriters / response wrapper
   ├─ Invokes subsequent filters in chain
   │     ├─ CORS may terminate with preflight
   │     ├─ CSRF may terminate with 403
   │     ├─ Authentication may redirect / 401
   │     ├─ Authorization may deny with 403
   │     └─ Controller may return 200/204 or error
   └─ Ensures writers are applied before commit along supported paths
```

Exact internals should be verified against your Spring Security version. Observable behavior matters more than assuming a wrapper will always write headers on every response.

### 3.3. Why Are `sendError()` and `sendRedirect()` Notable?

An authentication filter may invoke a redirect to the login page or send an error. If a header-writing layer only attempts to alter the response **after** a committing call, it can be too late. `HeaderWriterFilter` is designed to hook into response-writing lifecycle points to apply headers to such responses, provided the request passed through the filter and the container permits it.

However:

- If a request is rejected by a reverse proxy/Servlet container **before** Spring Security, the application's header writer never runs.
- If a custom filter **ahead of** `HeaderWriterFilter` sends a response itself, Spring Security-managed headers may be absent.
- If the response or an error dispatch is subsequently handled/overwritten by another component, re-check the final headers.
- If headers are only added after the response is committed, `isCommitted()` helps detect the condition but **cannot** undo an already-transmitted response.

## 4. WebFlux: `HttpHeaderWriterWebFilter` and `beforeCommit`

In Spring Security Reactive WebFlux, the counterpart is `HttpHeaderWriterWebFilter`. It uses `ServerHttpHeadersWriter` implementations and interacts with `ServerHttpResponse`.

The core WebFlux API hook is:

```java
ServerHttpResponse response = exchange.getResponse();
response.beforeCommit(() -> {
    // Runs immediately before the HTTP response is committed.
    return Mono.empty();
});
```

`beforeCommit(...)` registers an asynchronous callback executed before the response commits. The callback must **return a publisher** so the runtime awaits the required work before committing; never spawn a detached subscription by calling `.subscribe()` inside the callback.

### 4.1. A Diagram for WebFlux Responses

```mermaid
sequenceDiagram
    participant Client
    participant Header as HttpHeaderWriterWebFilter
    participant Other as CORS / CSRF / Authentication / Authorization
    participant Handler as WebFlux handler
    participant Response as ServerHttpResponse
    Client->>Header: HTTP request via WebFilterChainProxy
    Header->>Response: Register/schedule pre-commit header writes
    Header->>Other: Continue reactive chain
    alt Security filter returns early response
        Other->>Response: Set status 401/403/302...
    else Permitted
        Other->>Handler: Forward request
        Handler->>Response: Set status, body, or stream
    end
    Response->>Header: Before commit: apply header writers
    Response-->>Client: Status + Headers, then body if any
```

This diagram shows architectural timing; exact implementations of `HttpHeaderWriterWebFilter` and its writers depend on the Spring Security version. Do not assume every writer always runs only after the handler finishes.

### 4.2. Reactivity Changes What You Need to Watch

In WebFlux, a filter returns `Mono<Void>`. `chain.filter(exchange)` represents downstream processing chained into the reactive pipeline. Avoid three mistakes:

1. **Registering headers too late:** only adding `beforeCommit` inside a callback that runs after the response has committed.
2. **Creating detached subscriptions:** calling `somePublisher.subscribe()` inside a filter instead of returning the publisher detaches work from the pipeline and Reactor Context.
3. **Blocking inside `beforeCommit`:** performing blocking I/O on the event-loop thread to compute headers stalls the loop; if policy data is needed, fetch it upstream non-blockingly and wire the callback properly.

With streaming `Flux` responses, later chunks cannot alter headers of a response already committed when the first chunk was sent.

### 4.3. A WebFilter Illustrating `beforeCommit`

The example below adds only a custom observability header and **does not replace** Spring Security's header writers:

```java
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class ResponsePhaseWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        exchange.getResponse().beforeCommit(() -> {
            if (!exchange.getResponse().getHeaders()
                    .containsKey("X-Response-Phase")) {
                exchange.getResponse().getHeaders()
                    .set("X-Response-Phase", "before-commit");
            }
            return Mono.empty();
        });

        return chain.filter(exchange);
    }
}
```

If registered **globally**, it affects only requests traversing the `WebFilter` chain; registration order determines whether it wraps Spring Security. If added to a `SecurityWebFilterChain`, it applies only to that chain. Never register it both as a global bean and inside a security chain unless you intentionally guard against double execution.

**In production:** For built-in security headers like CSP, HSTS, nosniff, and frame options, use the official `ServerHttpSecurity.headers(...)` DSL. The `beforeCommit` snippet is a learning tool for understanding response commit timing, not an invitation to re-implement built-in security features.

## 5. Which Layer Writes Which Header?

Not every HTTP header originates from `HeaderWriterFilter` or `HttpHeaderWriterWebFilter`. Different layers own different responsibilities:

| Header / data | Typical owning layer | Meaning and caveats |
|---|---|---|
| `X-Content-Type-Options: nosniff` | Security header writer | Reduces risk of browser MIME-type sniffing. |
| `X-Frame-Options` | Security header writer | Restricts iframe embedding per policy; combine with CSP `frame-ancestors` in modern browsers. |
| `Content-Security-Policy` | CSP header writer when configured | Restricts script/style/object/frame sources; no universal default policy fits every app. |
| `Content-Security-Policy-Report-Only` | Optional CSP report-only policy | Observes CSP violations before enforcement; does not replace enforcing CSP. |
| `Strict-Transport-Security` | HSTS header writer or reverse proxy | Browsers only trust it when received over valid HTTPS. |
| `Cache-Control`, `Pragma`, `Expires` | Cache-control headers/policy | Limits caching of sensitive content; review public static asset requirements. |
| `Referrer-Policy` | Security header writer / proxy / app | Limits referrer URL information leaked on navigation/requests. |
| `Permissions-Policy` | App/proxy header policy | Restricts access to browser features per policy. |
| `Access-Control-Allow-Origin` | CORS filter/gateway | Emitted per request Origin and allowlist; not a generic header writer for every response. |
| `Vary: Origin` (and preflight headers) | CORS/filter/cache layer | Helps caches distinguish responses varying by Origin/method/headers. |
| `Set-Cookie` | Session/login/CSRF/cookie handling | Attributes `Secure`, `HttpOnly`, `SameSite` depend on design; must be set before commit. |
| `WWW-Authenticate` | Authentication entry point | Challenge header on 401 responses for Basic/Bearer schemes. |
| `Location` | Redirect handler/controller | Target URL for 3xx redirects; not CSP/HSTS. |

**Key distinction:** CORS headers can be written early and govern preflight termination. CSP/HSTS headers are **response** policies for browsers written by the header writer or proxy. CSRF tokens protect **state-changing requests** and may be supplied by the server, yet are not a simple static security response header applied to every URL.

### 5.1. Default Security Headers and Their Limits

Spring Security provides version-appropriate default security headers; common defaults include nosniff, frame protection, cache-control, and HSTS over HTTPS. However:

- **CSP must be actively designed and configured**; never assume a complete safe policy is enabled by default.
- Legacy headers like `X-XSS-Protection` do not replace CSP and should not be relied upon as a primary XSS defense.
- Defaults in Spring Security 6, 7, or patch releases can evolve. Inspect headers on **actual responses** rather than copying a list from another version's docs.
- Security header writers may **not overwrite** an existing header or may apply rules conditionally per request; never assume every response carries identical values.
- Proxies/CDNs can add, modify, merge, or strip headers after the backend emits them.

## 6. Writing CSP Before Commit: What Browsers Enforce

CSP restricts the sources of content a document may load and execute. Example:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Primary meanings:

- `default-src 'self'` sets the default allowed source to same-origin.
- `object-src 'none'` blocks embedded objects/plugins.
- `base-uri 'self'` constrains the document's base URL.
- `frame-ancestors 'none'` prevents embedding inside frames/iframes.

**CSP is a document-level policy enforced according to how browsers render responses.** Attaching CSP to a JSON API response will not govern scripts running on an HTML page that calls the API the way an HTML document's CSP does. Prioritize verifying HTML pages, login pages, error pages, and the SPA shell.

### 6.1. CSP Sent at the Right Time Can Still Break the UI

Suppose an application uses inline scripts or loads libraries from a CDN. A strict policy like the one above can block legitimate JavaScript or styles. Seeing the header arrive before commit proves only that **the header-delivery layer works**; it does not prove **the policy fits the app**.

Safe rollout workflow:

1. Inventory required script, style, image, font, connect, and frame sources.
2. Design explicit directives such as `script-src`, `style-src`, `connect-src`, `img-src`, and `frame-ancestors`.
3. Use `Content-Security-Policy-Report-Only` to observe violations in staging where appropriate.
4. Prefer properly generated nonces/hashes for legitimate scripts; avoid sprawling `unsafe-inline`.
5. Verify in the browser console against real assets before switching to enforce mode.

When using per-request nonces, the nonce must be generated and injected into the response **before commit**, and the header value must match the `nonce` attribute on authorized script tags. Never generate separate nonces in the filter and the template so that they mismatch.

### 6.2. CSP on Error Responses and Redirects

If login pages or 403 pages return HTML, those documents also need sensible CSP policies. A 302 redirect response can carry CSP/security headers, yet the browser navigates to the next response; **the target document's policy** governs that document's scripts.

Never validate CSP using only the initial URL when the browser automatically follows a redirect. Inspect every entry in the Network tab: the 302, the target 200 document, 4xx error pages, and gateway-generated responses.

## 7. HSTS: Having the Right Header Isn't Enough—It Must Be Valid HTTPS

HSTS emits:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Browsers record HSTS only from responses received over a **valid HTTPS connection**. HSTS does not turn an insecure HTTP response into HTTPS during that initial request.

Conditions to verify:

1. The site serves valid HTTPS at the domain accessed by the browser.
2. The HSTS policy is present on the final HTTPS response (from backend or reverse proxy).
3. `max-age` fits your rollout plan; consider `includeSubDomains` carefully if not all subdomains are HTTPS-ready.
4. If TLS terminates at a reverse proxy, the backend recognizes the HTTPS scheme properly for request security; trust `Forwarded`/`X-Forwarded-*` only from trusted proxies.
5. If the proxy manages HSTS instead of the backend, ensure there are no duplicate or conflicting policies.

### 7.1. HTTP, HTTPS, and Reverse Proxies

```mermaid
flowchart LR
    Browser["Browser HTTPS"] --> Proxy["Trusted reverse proxy - TLS termination"]
    Proxy --> App["Internal Spring Boot HTTP"]
    App --> Writer["Security header writer"]
    Writer --> Proxy
    Proxy --> Browser
```

If the backend sees the request as HTTP because scheme information is not handled properly, Spring Security may omit HSTS under its default HTTPS condition. This is a common cause of "missing HSTS header" even when `headers()` is enabled. Fix it according to topology: configure trusted forwarded headers from the proxy, or set HSTS at the TLS termination point.

**Never** allow arbitrary external clients to send `X-Forwarded-Proto: https` and be trusted as HTTPS by the backend; that breaks the trust boundary.

### 7.2. HSTS and Error Status Responses

When the browser connects over HTTPS, 302, 401, or 403 responses can also carry HSTS if they pass through the header writer or proxy. However, if an error originates at a gateway or from a TLS handshake failure **before HTTP**, the application cannot attach HSTS to that response.

HSTS tests must use real HTTPS and check the **final public hostname/domain** seen by the browser, not just a mocked request flag in unit tests.

## 8. Do CSRF, CORS, Authentication, and Authorization Affect Headers?

Yes. These layers can return responses early, which is why placing the header writer ahead of them in the standard chain matters.

```mermaid
flowchart TD
    P["Request enters security chain"] --> HW["Header writer prepared before commit"]
    HW --> COR{"CORS preflight?"}
    COR -- "Valid" --> PRE["CORS returns preflight"]
    COR -- "No / continue" --> CS{"Valid CSRF if required?"}
    CS -- "No" --> ERR1["403 CSRF"]
    CS -- "Yes" --> AUTH{"Valid authentication?"}
    AUTH -- "No" --> ERR2["401 API / 302 form login"]
    AUTH -- "Yes" --> ACL{"Authorization permitted?"}
    ACL -- "No" --> ERR3["403 access denied"]
    ACL -- "Yes" --> OK["Handler returns 200/204 or business error"]
    PRE --> COMMIT["Write applicable headers before commit"]
    ERR1 --> COMMIT
    ERR2 --> COMMIT
    ERR3 --> COMMIT
    OK --> COMMIT
```

**This diagram illustrates a common path.** CORS is not present in every chain; the HTTP firewall can block earlier; authentication filters can handle login directly; and the header filter must actually be on the execution path for security headers to be written.

### 8.1. Response Matrix to Test

| Scenario | Filter/handler that may end request | Headers to inspect |
|---|---|---|
| `GET /public` returning 200 | Controller/handler | CSP on HTML, nosniff, frame policy, HSTS if HTTPS and configured |
| `GET /api/items` returning 200 JSON | API handler | nosniff and security headers configured for API |
| `POST /profile` missing CSRF | CSRF filter → 403 | Browser chain headers if header writer ran |
| `GET /profile` anonymous | Authentication entry point → 302 | Browser headers and `Location` |
| `GET /api/orders` no Bearer | API entry point → 401 | API headers and possibly `WWW-Authenticate` |
| `GET /admin` logged in, missing role | Authorization/access denied → 403 | Browser headers if inside chain |
| Allowed OPTIONS preflight | CORS filter | Appropriate CORS headers; security headers if header writer ran earlier |
| Rejected OPTIONS preflight | CORS filter | No allow-origin for untrusted origin; security headers depend on path |
| Request with abnormal URL | Proxy/container/firewall may block | Cannot assume Spring Security headers are present |
| Response created by reverse proxy | Proxy | Only headers added by proxy or preserved from upstream |
| `204 No Content` | Handler/filter | Still verify relevant headers despite empty body |
| `304 Not Modified` | Cache/server | Separate header rules, may depend on cache/proxy; do not infer from 200 |
| SSE/streaming response | WebFlux handler or Servlet async | Headers must be established before the stream commits |

**Testing takeaway:** You do not need an identical header set on every response. Prove that **the policy-mandated headers for each response category** are present when real clients receive them, including key error paths.

### 8.2. Why a 403 Has Security Headers While a 400 Does Not

Suppose a browser sends `POST /profile` without a CSRF token: the request enters the browser chain, passes through the header writer, and `CsrfFilter` returns 403. Headers can still be written before commit.

Another suspicious URL gets rejected by `StrictHttpFirewall` directly inside `FilterChainProxy` **before** any security chain executes. In that case `HeaderWriterFilter` never runs. This does not contradict `headers(...)` configuration; the header writer's scope begins only after that filter is entered.

If policy requires headers even on gateway- or container-generated error responses, configure them at the response-producing layer or a common edge layer covering those responses.

## 9. Spring Security Servlet Configuration with the Header-Writing Layer

Example for a Spring MVC application compatible with Spring Boot 3 / Spring Security 6. Browser routes use form login/sessions and CSRF; the API accepts Bearer JWTs. **This is a sample configuration** requiring a real JWT decoder, user store, and handlers.

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ServletHeadersConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(Customizer.withDefaults())
            // Disable CSRF only when the API truly uses Bearer headers
            // and does not use browser cookies as credentials.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            // Let the default security headers set operate.
            .headers(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            // Fallback: protects URLs outside /api/**.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'"))
                .httpStrictTransportSecurity(hsts -> hsts
                    .includeSubDomains(true)
                    .maxAgeInSeconds(31536000)))
            .build();
    }
}
```

**Explanation:**

- The API chain keeps default security headers and JWT protection without the HTML browser chain's CSP; if an API returns HTML, define an appropriate policy.
- The browser chain serves as fallback. `/login` and `/assets/**` use `permitAll()` so they still pass through security filters, including the header writer.
- CSP is explicitly configured; HSTS takes effect only when received by the browser over HTTPS.
- The call order of `headers(...)` in the DSL is not the filter execution order. Spring Security constructs the chain using its defined filter order.
- If CORS is needed on the API, supply a `CorsConfigurationSource` matching the path/origin/method/headers (or compatible configuration picked up by `cors(Customizer.withDefaults())`).
- Never disable browser CSRF to "fix" missing response headers; CSRF and header writing are independent layers.

### 9.1. Controlling a Custom Header on Servlet

When you need an application header, use `HeaderWriter` via the DSL:

```java
.headers(headers -> headers
    .addHeaderWriter((request, response) -> {
        // Fixed header example; never put secrets in headers.
        response.setHeader(
            "X-Application-Policy", "browser-v1");
    })
    .contentSecurityPolicy(csp -> csp.policyDirectives(
        "default-src 'self'; object-src 'none'; base-uri 'self'")))
```

This is **part of the `HttpSecurity` configuration** and can be attached to the browser chain. Do not use it to hand-roll CSP/HSTS when Spring Security builders already support them. If the response already carries a header from a gateway, align on overwrite policy; `setHeader` replaces existing values, whereas `addHeader` can append multiple values.

Never use custom headers to expose stack traces, sensitive user IDs, tokens, session IDs, or secret keys.

### 9.2. Why Does `web.ignoring()` Easily Drop Headers?

Servlet `web.ignoring()` causes matching requests to **bypass the Spring Security filter chain**. Static assets may still be served, but Spring Security's `HeaderWriterFilter` will not run for those requests.

Normally prefer:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/assets/**").permitAll()
    .anyRequest().authenticated());
```

instead of skipping the entire chain. Anonymous users can still fetch assets while HTTP security filters still execute.

## 10. WebFlux Configuration: Security Headers in the Reactive Pipeline

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `HttpHeaderWriterWebFilter`. This example mirrors the same protection intent; place it in a **separate WebFlux application** rather than mixing with Servlet config.

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
@EnableWebFluxSecurity
public class ReactiveHeadersConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain api(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .cors(Customizer.withDefaults())
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .headers(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

WebFlux notes:

- Spring Security WebFlux adds the header filter to the chain when headers are configured; when the response is about to commit, header writers complete per the reactive contract.
- `ServerWebExchange` holds `ServerHttpResponse`; `ReactiveSecurityContextHolder` uses Reactor Context to propagate identity, unlike Servlet's thread-bound `SecurityContextHolder`.
- HSTS and default security headers must be verified over real HTTPS; depending on version, Reactive HSTS configuration APIs differ from Servlet, so do not copy Servlet's `httpStrictTransportSecurity(...)` blindly onto `ServerHttpSecurity`.
- Reactive CORS uses `org.springframework.web.cors.reactive.CorsConfigurationSource`. With multiple CORS/gateway configurations, specify the source explicitly and test preflights.
- `NoOpServerSecurityContextRepository` does not prevent non-security components from creating a `WebSession`/cookie, and disabling API CSRF is valid only under the stated Bearer-header threat model.

### 10.1. Header Policy Is Only Right When Chain Selection Is Right

```text
@Order(1)  /api/**  → JWT + API security headers
@Order(2)  fallback → form login + CSRF + browser CSP/headers
```

If the fallback precedes the API chain, `/api/orders` requests may receive a login redirect along with browser CSP instead of a Bearer 401. If only the API chain exists with no fallback, URLs outside `/api/**` may miss Spring Security's header writer.

**Correct headers do not imply correct authorization.** A request can receive nosniff and CSP yet still be routed with the wrong permissions; test both headers and authentication/authorization outcomes.

## 11. Testing Servlet with MockMvc

Assume the app exposes demo endpoints:

- `GET /page` returns HTML/200 when authenticated.
- `POST /profile` returns 204 when authenticated with valid CSRF.
- `GET /api/public/items` returns JSON/200.
- `GET /api/orders` is a private resource.
- `GET /assets/app.css` is public.

When using `@SpringBootTest` + `@AutoConfigureMockMvc`, ensure Spring Security Test is integrated with MockMvc (standard Spring Boot configuration provides this) and the application context has an appropriate JWT decoder/user store.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletResponseHeadersTest {

    @Autowired
    MockMvc mvc;

    @Test
    void htmlPageHasConfiguredCsp() throws Exception {
        mvc.perform(get("/page")
                .with(user("lan").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                "default-src 'self'; object-src 'none'; " +
                "base-uri 'self'; frame-ancestors 'none'"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void csrfFailureStillHasBrowserSecurityHeaders()
            throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden())
            .andExpect(header().exists("Content-Security-Policy"));
    }

    @Test
    void apiAnonymous401StillHasSecurityHeaders()
            throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void publicAssetIsStillInBrowserSecurityChain()
            throws Exception {
        mvc.perform(get("/assets/app.css"))
            .andExpect(status().isOk())
            .andExpect(header().exists("Content-Security-Policy"));
    }

    @Test
    void hstsIsWrittenWhenRequestIsSecure()
            throws Exception {
        mvc.perform(get("/page")
                .secure(true)
                .with(user("lan").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(header().exists("Strict-Transport-Security"));
    }

    @Test
    void csrfSuccessCanReachHandler() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }
}
```

Required static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Other imports: `org.junit.jupiter.api.Test`, `org.springframework.beans.factory.annotation.Autowired`, `org.springframework.boot.test.context.SpringBootTest`, `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc`, and `org.springframework.test.web.servlet.MockMvc`.

**Meaning of the HSTS test:** `.secure(true)` simulates an HTTPS request **inside MockMvc** to verify the app writes the header when the request is flagged secure. It **does not prove** browsers will accept HSTS from a real deployment or that a reverse proxy forwards the scheme correctly. Pair it with real HTTPS integration tests as described in section 13.

**Example limitations:** Endpoints and statuses are assumed; if no controllers or static assets exist, create them or adjust assertions to match your project. Expecting CSP on an asset reflects the sample configuration; a real application may intentionally apply CSP only to HTML, in which case tests should match real policy rather than forcing CSP onto every asset.

### 11.1. Verifying Headers on CSRF-Generated Responses

A very useful test verifies:

```text
POST /profile + authenticated user + missing CSRF
           ↓
HeaderWriterFilter joined the browser chain
           ↓
CsrfFilter rejects
           ↓
HTTP 403 + browser protection headers (as configured)
```

If the test returns 403 without CSP, check whether the request actually entered the browser chain, whether `HeaderWriterFilter` is present, or whether an external filter returned 403 beforehand. Asserting `status().isForbidden()` alone does not confirm security headers were applied.

## 12. Testing WebFlux with WebTestClient

On WebFlux, bind `WebTestClient` to the Spring application context and apply `springSecurity()` to run security WebFilters.

```java
@SpringBootTest
class ReactiveResponseHeadersTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void browserPageHasCsp() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .get().uri("/page")
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
            .valueEquals("Content-Security-Policy",
                "default-src 'self'; object-src 'none'; " +
                "base-uri 'self'; frame-ancestors 'none'");
    }

    @Test
    void csrf403IncludesHeaderFromBrowserChain() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .post().uri("/profile")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().exists("Content-Security-Policy");
    }

    @Test
    void api401StillReceivesSecurityHeaders() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }

    @Test
    void publicAssetHasConfiguredBrowserPolicy() {
        client.get().uri("/assets/app.css")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().exists("Content-Security-Policy");
    }
}
```

Common imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*;
```

This pattern tests security filter chain behavior. It requires Spring Security Test, WebFlux Test, demo controllers/handlers, and corresponding authentication/JWT config so the context boots. `mockUser()` mocks authentication and **does not test passwords or real session persistence**.

### 12.1. Testing "Before Commit" with the Illustrative WebFilter

If `ResponsePhaseWebFilter` from section 4.3 is wired into the test pipeline in scope, an assertion:

```java
client.get().uri("/api/public/items")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "X-Response-Phase", "before-commit");
```

proves the callback wrote the header in time on that path. It does not prove every response passes through the filter: add 403 and redirect tests, plus tests for server/gateway-rejected paths to establish scope.

### 12.2. Checking 204 and Streaming Behavior

A `204 No Content` response has no body yet can still carry security headers. A test should assert both `isNoContent()` **and** the relevant headers. For SSE/Flux, verify headers before the first chunk; stream completion callbacks are the wrong place to add headers. Never wait for an infinite stream to complete before inspecting CSP/HSTS.

## 13. Real Deployment Testing Over HTTPS and Browsers

Unit/integration tests inside the application context verify most **Spring Security logic**, yet the final response can still be altered across reverse proxies, CDNs, TLS termination, or browsers.

### 13.1. Checking the Final Response with an HTTP Client

Illustrative commands against a test host with DNS/HTTPS ready:

```bash
# Check HEADERS on browser page:
curl -I https://app.example.com/page

# Check redirect step-by-step; do not follow automatically:
curl -i https://app.example.com/profile

# Check anonymous API 401:
curl -i https://app.example.com/api/orders

# Check preflight:
curl -i -X OPTIONS 'https://app.example.com/api/orders' \
  -H 'Origin: https://client.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

**Note:** `curl -I` sends HEAD rather than GET; an application may enforce a different policy for HEAD or omit support on that route. To test exact GET responses, use `curl -sS -D - -o /dev/null https://app.example.com/page` or inspect the Network tab. Domain names here are illustrative only, not live endpoints.

Also verify `403` responses from CSRF and authorization with appropriate test requests while protecting real credentials in logs/terminals.

### 13.2. Proving the Browser Enforces CSP

On a test HTML page:

1. Open DevTools → Network and select the **document** response.
2. Verify `Content-Security-Policy` on the document itself (not only on an asset).
3. Use Console/Reporting to spot CSP violations.
4. Exercise every script, style, font, iframe, and WebSocket/fetch endpoint needed by the app.
5. Use report-only policy during major changes, then confirm actual enforcement.

If a header is written **after commit**, the client never receives it; if the header is sent yet violates a directive, the browser still blocks the asset. Distinguish these two causes.

### 13.3. Proving HSTS Over HTTPS and Proxies

Fetch the HTTPS response from the **public domain**. Verify `Strict-Transport-Security` along with a valid certificate/scheme. If missing:

- Does the backend see the request as HTTP because the proxy did not forward the scheme reliably?
- Did the proxy add the header only for a CDN layer to strip it?
- Is HSTS enabled only in a different security chain?
- Did the request hit plain HTTP, an IP address, a subdomain, or a management port by mistake?
- Was the error response generated by the proxy before reaching the backend?

Only conclude a Spring Security filter bug after inspecting the real HTTP path.

## 14. Diagnosing Missing or Mistimed Headers

| Symptom | Cause to check first | How to verify |
|---|---|---|
| CSP present on 200 but missing on CSRF 403 | 403 generated before header writer or response altered | Trace chain/CSRF filter, logs, and raw response headers |
| API 401 lacks nosniff | Request missed the right API chain/header writer | Check matchers, `@Order`, and filter list |
| Gateway 404 lacks CSP | Response never reached Spring Security | Check gateway/backend access logs and gateway policy |
| Login 302 lacks CSP while login page 200 has it | Two responses took different paths | Inspect each response step, redirect filter, and chain |
| Browser shows "CSP blocked script" | Header is present, directive is too strict | Inspect CSP violation and asset, consider nonce/hash |
| HSTS absent after TLS termination | Backend unaware of HTTPS or proxy handles headers | Check trusted forwarded headers and final response |
| HSTS present yet ignored by browser | Received over HTTP or invalid HTTPS | Verify URL, certificate, and browser behavior |
| Cache-control slows down assets | Default cache policy unsuitable for static files | Separate public asset policy, check CDN/cache headers |
| Preflight lacks allow-origin | Misconfigured CORS filter/source, not CSP writer | Check `Origin`, method, request headers, chain |
| Header written twice with two values | Both app and gateway emit header, or multiple writers | Check headers at backend then at edge; standardize owner |
| Custom header missing on SSE | Written after stream committed | Register `beforeCommit` before starting the stream |
| WebFlux event loop/commit timeout error | `beforeCommit` callback blocked or publisher never completed | Inspect reactive publishers, blocking code, logs/metrics |
| Header missing only on bypassed URL | `web.ignoring` or no matching chain | Use `permitAll`/fallback properly and add negative tests |
| Header not written after `sendError` | Response already committed or container error dispatch | Inspect `isCommitted` and error dispatch |
| Headers appear on public API but handler didn't run | Invalid auth token or firewall blocked first | Separate tokenless public test from bad-token public test |

### 14.1. Layer-by-Layer Investigation Workflow

**Step 1 — Capture the real response.** Record method, post-gateway URL, status, response headers **at the edge**, and whether redirects were followed. Distinguish GET from HEAD.

**Step 2 — Identify the response-producing layer.** HTTP server, reverse proxy, `FilterChainProxy`/`WebFilterChainProxy`, CSRF/authentication/authorization filter, or controller?

**Step 3 — Check the chain and header filter.** Servlet: is `HeaderWriterFilter` inside the selected `SecurityFilterChain`? WebFlux: are `HttpHeaderWriterWebFilter` and `ServerHttpHeadersWriter` configured?

**Step 4 — Check commit timing.** Were headers set before response commit? Did `sendRedirect`, `sendError`, `flushBuffer`, or streaming start too early?

**Step 5 — Verify values and enforcement.** Do CSP directives fit the page? Does HSTS reach the browser over valid HTTPS? Does CORS match the right origin? Does another gateway overwrite headers?

**Step 6 — Add regression tests.** Include at least one success response and one security-rejected early response, plus HTTPS staging verification.

Never fix missing headers by removing `CsrfFilter`, removing authorization, or marking every URL `permitAll`. Fix the header-writing point or chain scope directly.

## 15. Protection Limits to State Clearly

### 15.1. Not Every Security Writer Affects Every Response

Requests stopped by a firewall/container/gateway before entering the security chain, or URLs intentionally bypassing the proxy, may not receive Spring Security-written headers. Static responses served by a CDN may also bypass the application. If policy is required across the entire edge, configure edge-generated responses too.

### 15.2. Security Headers Do Not Replace CSRF or Authorization

CSP, HSTS, nosniff, and frame protection mitigate browser/transport risks. They do not authenticate users, grant authorization, or replace CSRF tokens for requests using browser-attached credentials. Likewise, CORS does not prove a user is authorized to perform a transaction.

### 15.3. Having a Header Does Not Prove a Safe Policy

CSP `default-src *` is syntactically valid yet overly permissive. HSTS `max-age=0` disables an active policy. A flawed header value does not become secure simply because it was written before commit.

### 15.4. A Header on a Response Doesn't Guarantee the Page or Browser Used It

Caches, proxies, and redirects can mislead an observer into inspecting the wrong response. Browsers apply CSP to the received document and HSTS to origins over valid HTTPS. Backend header tests must be paired with edge and browser verification.

## 16. Practice Exercises

### Exercise A — Predict Commit Timing

Consider four cases:

1. A controller calls `response.setHeader(...)` and then returns HTML.
2. A controller flushes the output stream and calls `setHeader(...)` afterward.
3. An authentication filter sends a 302 redirect to `/login`.
4. A WebFlux handler starts streaming a `Flux` and attempts to add CSP after the first chunk.

**Task:** Determine in which cases headers still have a chance to reach the client and in which it is too late. Hint: case 1 is usually in time; cases 2 and 4 are usually too late after commit; case 3 depends on the header writer preceding the redirecting filter and hooking into commit timing.

### Exercise B — Two Different 403 Responses

Trigger a browser POST missing a CSRF token (403) and an unauthorized user GET to an admin page (403). Inspect response headers on both. If one response lacks CSP, identify which filter chain was selected, which layer produced the 403, and whether the header writer ran before commit.

### Exercise C — Compare `permitAll` with Bypassing the Security Chain

On Servlet, route `GET /assets/app.css` via `permitAll()` and inspect CSP/nosniff. Then test `web.ignoring()` for the same URL in a test environment. Compare security header differences and explain the risk of bypassing the chain.

### Exercise D — CSP Report-Only and Real Assets

Enable CSP report-only with `default-src 'self'` and specific sources needed by the app. Open a WebFlux or MVC page in a browser, collect violation reports, and refine the policy. Verify that when switching to enforce mode, required scripts/fonts continue working while unwanted sources are blocked.

### Exercise E — HSTS Behind a Reverse Proxy

Terminate public HTTPS at a proxy while the backend runs HTTP. Verify HSTS appears on public HTTPS responses when the proxy forwards a trusted scheme or manages HSTS itself. Test 200, 302, and 403; confirm results in the browser and raw responses, not only mocked requests.

### Exercise F — WebFlux Streaming

Write an SSE endpoint returning `Flux<ServerSentEvent<String>>`. Set a custom header using `beforeCommit` in a WebFilter registered early enough. Confirm the header exists as soon as the stream begins; try writing a header after the first chunk to observe why that point cannot be used for CSP/HSTS.

## 17. Architectural Summary to Remember

- **Servlet `HeaderWriterFilter`** and **WebFlux `HttpHeaderWriterWebFilter`** coordinate header writers to enforce policies on responses traversing a security chain.
- **The critical milestone is response commit.** Status and headers must be set **before commit**; body transmission can continue afterward, especially during streaming.
- **The header writer must sit on the execution path.** Responses terminated early by CSRF/authentication/authorization can still carry headers; responses blocked by a proxy/container/firewall before the security chain may not.
- **CSP, HSTS, nosniff, frame options, cache-control, CORS headers, and `Set-Cookie` serve distinct responsibilities.** Know which layer writes each header, when it happens, and whether the browser enforces the policy.
- **HSTS requires valid HTTPS and trusted proxy handling; CSP requires policies tailored to documents/assets.** Presence of a header alone is not proof of safety.
- **Test real responses:** 200, 204, 302, 401, 403, CORS preflight, proxy errors, HTTPS, and streams. Always check the selected security chain, commit timing, and final headers reaching the client.
