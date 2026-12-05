# Missing Headers on Resources That Bypassed the Security Chain

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Scenario: HTML Pages Have Security Headers, JavaScript Files Do Not

A Spring Boot application uses Spring Security to protect its web UI. The response from `GET /dashboard` includes these headers:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Content-Security-Policy: default-src 'self'; object-src 'none'
~~~

Yet a resource loaded from the same host:

~~~http
GET /assets/app.8ac4e1.js HTTP/1.1
Host: app.example.com
~~~

receives:

~~~http
HTTP/1.1 200 OK
Content-Type: application/javascript
Cache-Control: public, max-age=31536000, immutable
~~~

`X-Content-Type-Options: nosniff` is absent on the JavaScript file; requests under `/assets/**` also never pass through Spring Security filters. A developer finds this configuration:

~~~java
@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring()
        .requestMatchers("/assets/**");
}
~~~

**This can be the direct cause:** `web.ignoring()` prevents matching requests from passing through the normal security filter chain, including the filter that writes HTTP security headers. A resource **permitted for public access** does not need to **bypass the entire security filter stack**.

However, you cannot conclude `web.ignoring()` is the cause merely by spotting one missing header. CSP is not enabled by default in Spring Security, HSTS depends on HTTPS, cache headers may be intentionally overridden by the app, and a CDN or web server may serve assets **outside Spring's path altogether**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `permitAll()` from `web.ignoring()` and from a URL matching no security chain at all.
2. Understand the roles of `HeaderWriterFilter` (Servlet) and `HttpHeaderWriterWebFilter` (Reactive).
3. Identify which headers are defaults, which require explicit configuration, and which only make sense on HTTPS or HTML.
4. Locate the exact cause of missing headers: matchers, multiple chains, static handlers, reverse proxy/CDN, redirect/error responses, or custom filters.
5. Fix Spring Security **Servlet and WebFlux** configurations without opening private APIs or disabling CSRF, CORS, and session protection.
6. Write tests using MockMvc, WebTestClient, curl, and Playwright against the public path.

## 2. "Permitted to Access" and "Bypassing the Security Chain" Are Two Different Things

In Spring Security, authorization decides who may use a resource. Security filters also perform many other tasks: writing security headers, managing security context, handling CORS/CSRF when needed, authentication entry points, logout, session management, and exception handling.

### Core Comparison

| Configuration | Request Traverses Spring Security Filters? | Authorization | Chain's Security Headers? |
|---|---|---|---|
| `requestMatchers("/assets/**").permitAll()` in a matching chain | **Yes** | Allows everyone | Usually present if header writers are enabled |
| `web.ignoring().requestMatchers("/assets/**")` (Servlet) | **Skips normal security filters** for ignored paths | Chain authorization rules do not apply | Not guaranteed by Spring Security header writers |
| URL matches no chain's `securityMatcher` | No matching security chain to apply headers | Other chains' rules do not apply | No header writers from those chains |
| Web server/CDN serves file before reaching Spring | Does not reach Spring | Policy belongs to server/CDN | Server/CDN is responsible |
| A chain matches, yet `headers().disable()` is set | Yes, but header-writing mechanism is disabled | Per chain | Missing by explicit configuration |

**Rule of thumb:** `permitAll()` removes the **access-control gate**, without removing other security filters. `ignoring()` is a **filter-chain bypass** in Servlet; use it with extreme caution.

### Two-Path Diagram

~~~mermaid
flowchart TD
    A[GET /assets/app.js] --> B{Ignored by web.ignoring or outside all chains?}
    B -- Yes --> C[Spring Security header writer does not run]
    C --> D[Static handler / container / proxy returns resource]
    B -- No --> E[Matching SecurityFilterChain]
    E --> F[HeaderWriterFilter and active filters]
    F --> G[Authorization permitAll for assets]
    G --> H[Static handler serves resource]
    H --> I[Response written with chain headers]
~~~

This diagram is conceptual; when headers are written depends on the filter and when the response commits. Always verify on **actual responses**, especially when proxies or caching are involved.

## 3. Servlet: What Does web.ignoring() Actually Skip?

A common legacy configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;

@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring()
        .requestMatchers(
            "/css/**",
            "/js/**",
            "/images/**",
            "/assets/**"
        );
}
~~~

Requests to these paths can still be served normally by Spring MVC's `ResourceHttpRequestHandler` or the servlet container's static resources, **but without running Spring Security filters for the matching path**.

This can omit:

- `X-Content-Type-Options: nosniff` that Spring Security would otherwise add.
- HSTS on HTTPS if Spring's header writer was the issuer.
- `X-Frame-Options` or other relevant policies.
- CSP, `Referrer-Policy`, `Permissions-Policy`, or custom headers **if configured on the Spring Security chain**.
- CORS processing or other filter functions placed **inside** the Spring Security chain, when relevant to the ignored route.

Not every item on this list must appear on every file. For example, **a CSP response header on a JS file is not equivalent to CSP on an HTML document**; the HTML document is where script/style/fetch loading policies normally apply. Evaluate **the specific header on the specific resource type**.

### A Dangerous Anti-Pattern

~~~java
@Bean
WebSecurityCustomizer dangerousIgnoring() {
    return web -> web.ignoring()
        .requestMatchers("/api/**");
}
~~~

If `/api/**` contains endpoints requiring authentication, this configuration strips Spring Security defenses from the entire API. **Never use `ignoring()` to "fix 401", "skip CSRF", or expose public APIs.** Select a matching `SecurityFilterChain` and configure authorization/CSRF per your threat model.

## 4. Fixing Servlet: permitAll for Public Resources, Keeping the Filter Chain

Instead of bypassing the chain for assets, an illustrative Spring Security Servlet configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(
                "/assets/**",
                "/css/**",
                "/js/**",
                "/images/**",
                "/favicon.ico"
            ).permitAll()
            .requestMatchers("/login", "/public/page").permitAll()
            .anyRequest().authenticated()
        );

        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        // Do not disable headers: preserve default header writers.
        return http.build();
    }
}
~~~

**Critical condition:** no other `WebSecurityCustomizer` still ignores these exact assets. `permitAll()` on a chain **has no effect** if the request was already ignored before chain selection.

### Why Does This Solution Make Sense?

For `GET /assets/app.js`:

1. The request matches the security chain.
2. `HeaderWriterFilter` has the opportunity to apply security header writers.
3. Authorization permits the resource without requiring login.
4. The static handler serves the file if it exists.

You do not need to require login to apply security headers. **Public assets can still be fetched by anonymous users while receiving headers from the security chain.**

### If API and UI Use Multiple Security Chains

The code above assumes a single general web chain. Applications with separate API, admin, and web chains must check **which chain actually matches assets**, rather than pasting `requestMatchers().permitAll()` into a chain that never matches `/assets/**`.

## 5. Which HTTP Security Headers Does Spring Security Write?

Spring Security supports common HTTP security headers, though **defaults vary by version, stack, and configuration**. In a modern Servlet application using Spring Security defaults, a typical set includes:

| Header | Example Value | Meaning | Expected on Every Response? |
|---|---|---|---|
| `X-Content-Type-Options` | `nosniff` | Restricts MIME sniffing | Usually helpful on JS/CSS and many assets |
| `X-Frame-Options` | `DENY` | Mitigates frame embedding of documents | Most useful for responses renderable as documents |
| `Cache-Control` | `no-cache, no-store, max-age=0, must-revalidate` | Limits caching of sensitive responses | **Do not apply mechanically to fingerprinted static assets** |
| `Pragma`/`Expires` | `no-cache`/`0` | Companion cache controls | Depends on header writer and response caching |
| `Strict-Transport-Security` | `max-age=31536000 ; includeSubDomains` | Instructs browsers to stick to HTTPS | **HTTPS only** and per HSTS policy |
| `X-XSS-Protection` | Often `0` in modern setups | Disables legacy XSS filter prone to unintended behavior | Depends on version/header writer |
| `Content-Security-Policy` | `default-src 'self'; object-src 'none'` | Constrains resource and script behavior of documents | **CSP is not enabled by default** |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Limits referrer leakage | Must be configured if desired |
| `Permissions-Policy` | `geolocation=(), camera=()` | Restricts browser features | Must be configured if desired |

**There is no single rigid header set for every response.** For example, `Strict-Transport-Security` is ignored by browsers over HTTP; Spring Security normally adds it only on secure requests. CSP must be tailored for HTML documents and relevant responses rather than forcing one complex default onto every app.

### An Absent Header Does Not Always Mean Bypass

For example:

- Missing CSP: the app may simply **not have configured CSP yet**.
- Missing HSTS on local HTTP: that may be **expected HTTPS-conditional behavior**.
- `Cache-Control: public, max-age=31536000, immutable` on hashed-filename JS: **may be an intentional caching policy**.
- Missing ACAO on same-origin responses: **CORS need not emit headers without a cross-origin request**.
- Missing `X-Frame-Options` on a CDN-served image: verify whether Spring actually served that image and assess actual risk before assuming security is turned off.

**Conclude a filter bypass caused the missing header only after comparing against a path sharing the same header policy and confirming the filter did not run.**

## 6. HeaderWriterFilter: Why permitAll Still Receives Headers

On **Servlet**, Spring Security uses `HeaderWriterFilter` (in `org.springframework.security.web.header`) to apply a list of `HeaderWriter` instances.

Conceptual flow:

~~~text
Browser GET /assets/app.js
  -> Servlet container / proxy
  -> Spring Security FilterChainProxy
  -> Matching SecurityFilterChain
  -> HeaderWriterFilter / header writers
  -> Authentication/CSRF/authorization filters as applicable
  -> MVC ResourceHttpRequestHandler
  -> HTTP response + writer-applied headers
~~~

`permitAll()` authorization **does not stop `HeaderWriterFilter`**. Changing `authenticated()` to `permitAll()` on assets still lets the header writer emit headers.

### Header Writers May Not Override App-Defined Cache Policies

In some configurations, Spring Security's cache-control writer does not overwrite an existing `Cache-Control` header. For fingerprinted static files, `ResourceHandler` or a CDN may deliberately emit:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Do not force all assets to `no-store` just to satisfy a literal scanner check. **Security headers and caching headers can have distinct goals**: aggressive caching fits immutable assets, while HTML/session/CSRF responses need dedicated cache policies.

## 7. Headers to Inspect on HTML, JavaScript, and Other Resources

| Response Type | Headers Worth Checking | Notes |
|---|---|---|
| HTML page | CSP, `X-Frame-Options` or CSP `frame-ancestors`, `Referrer-Policy`, HSTS over HTTPS | Evaluate policy on **the document** |
| JavaScript bundle | `X-Content-Type-Options: nosniff`, valid JS `Content-Type`, appropriate cache policy | Copying HTML's CSP onto JS is not how HTML is protected |
| CSS bundle | `nosniff`, CSS `Content-Type`, caching for fingerprinted assets | CSP `style-src` is normally governed by the HTML |
| Images/fonts | `Content-Type`, cache, CORS/CORP when loaded cross-origin | Depends on resource type and browser context |
| JSON API | `nosniff`, `Content-Type`, cache/`no-store` if sensitive, CORS for cross-origin browsers | Do not confuse CORS with default security headers |
| Login/logout/CSRF bootstrap pages | Restrictive caching, proper CSP, framing/referrer policies, HSTS on HTTPS | Involves state and sensitive data |
| Redirect/error pages | HSTS/relevant headers and CORS when required by API | Response may be produced before controller |

**CSP on HTML differs from CSP on a `.js` file.** The document's `script-src` policy governs which scripts load/execute; putting `Content-Security-Policy` on an individual script file does not substitute for the HTML document's CSP.

## 8. HSTS Is HTTPS-Conditional: Absence on HTTP Is Not Necessarily a Chain Bug

HSTS is easily misread in scanner reports:

~~~http
GET http://localhost:8080/assets/app.js
~~~

Do not expect `Strict-Transport-Security` from a local HTTP URL. Over HTTPS:

~~~http
GET https://app.example.com/assets/app.js

HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

In a properly designed deployment, HSTS may be emitted at the CDN/reverse proxy instead of Spring. What matters is that **the browser receives HSTS over public HTTPS**, and domain/subdomain scope has been reviewed.

### When Spring Sits Behind a TLS-Terminating Proxy

~~~text
Browser HTTPS
  -> Reverse proxy terminates TLS
  -> HTTP upstream to Spring Boot
~~~

If Spring sees the request as plain HTTP and lacks trusted forwarded-header configuration, Spring's HSTS writer may not apply as expected. Even when assets pass through the security chain, HSTS can still be absent.

**Never send `X-Forwarded-Proto: https` from untrusted clients** to force HSTS. Enforce the trust boundary: the proxy must strip client-supplied forwarded headers and set authoritative values. If the edge owns HSTS, test on the public response rather than blindly making an internal HTTP origin pretend to be HTTPS.

### Do Not Copy includeSubDomains/preload Without Review

`includeSubDomains` and HSTS preload can break subdomains not yet ready for HTTPS. They are host/domain-level deployment decisions, not quick fixes for a JS file missing a header.

## 9. Paths That Never Reach Spring Security Even Without web.ignoring()

Suppose the API runs behind a CDN and reverse proxy:

~~~mermaid
flowchart LR
    B[Browser] --> E[CDN/edge]
    E --> P[Reverse proxy]
    P --> S[Spring Security]
    S --> M[Spring MVC/WebFlux]
    E --> C[Cached static asset]
    P --> F[Filesystem served by nginx]
~~~

A file `/assets/app.js` may be returned by:

1. **Spring MVC `ResourceHttpRequestHandler`** — passes through Servlet filters unless ignored.
2. **Servlet container default servlet** — may pass through some or no filters depending on mappings and dispatch.
3. **Spring WebFlux resource handler** — passes through `WebFilter` instances when routed into that stack.
4. **Nginx/Apache static file location** — Spring never receives the request at all.
5. **CDN cache hit** — Spring does not handle this request; headers come from the cached object and edge rules.
6. **Object storage/static hosting** — hosted completely outside Spring; Spring headers are irrelevant.

Hence even a flawless `SecurityFilterChain` cannot add headers to a file served by nginx or a CDN **without hitting Spring**.

### First Locator Question

**Does `GET /assets/app.js` appear in Spring origin's access log?** If not, inspect the CDN/proxy/static server first. If it does, look at the selected security chain and header writers.

## 10. Multiple SecurityFilterChains in Servlet: Which Chain Matches the Resource?

Even without `web.ignoring()`, **no security chain might match** a path. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**");
    http.authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated()
    );
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/admin/**");
    http.authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated()
    );
    return http.build();
}
~~~

Here, `/assets/**` matches neither `/api/**` nor `/admin/**`. Without a **fallback chain**, that resource receives no HTTP security headers **from those two chains**, even with zero `web.ignoring()` config.

### Adding a Purposeful Fallback Chain

~~~java
import org.springframework.security.config.Customizer;

@Bean
@Order(3)
SecurityFilterChain webFallback(HttpSecurity http) throws Exception {
    // No securityMatcher declared -> applies to requests
    // not matched by higher-priority chains.
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/assets/**", "/css/**", "/images/**")
            .permitAll()
        .requestMatchers("/login", "/public/page").permitAll()
        .anyRequest().authenticated()
    );
    http.formLogin(Customizer.withDefaults());
    return http.build();
}
~~~

**Note:** the fallback chain must keep authentication, CSRF, headers, and appropriate rules intact. Never create an `anyRequest().permitAll()` fallback just to "let assets through", as that can accidentally expose endpoints not yet assigned to another chain.

### First-Match Rule

Spring Security picks the **first matching security chain**; it does not combine headers across chains. If the API chain sets `securityMatcher("/api/**")` while `/api/assets/**` actually holds static files, those files enter the API chain rather than the fallback; inspect the policy of **the selected chain**.

Checks:

1. `@Order` ordering.
2. `securityMatcher` scope.
3. Authorization `requestMatchers` **inside** the chain.
4. Whether header writers are enabled/customized in that chain.
5. Whether `web.ignoring()` or a higher-level filter registration bypasses it.

**Distinguish:** `securityMatcher()` picks the chain handling the request; `requestMatchers().permitAll()` sets the **authorization decision once that chain is selected**. Confusing the two levels leads to wrong diagnoses.

## 11. Deliberately Configuring Different Header Policies per Chain

Some systems need different CSPs across admin pages, web apps, and APIs. Configure them on the **matching chain**, while ensuring assets do not fall outside all chains:

~~~java
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain siteChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/assets/**", "/favicon.ico").permitAll()
        .requestMatchers("/", "/login", "/public/page").permitAll()
        .anyRequest().authenticated()
    );

    http.headers(headers -> headers
        .contentSecurityPolicy(csp -> csp
            .policyDirectives(
                "default-src 'self'; " +
                "object-src 'none'; " +
                "base-uri 'self'; " +
                "frame-ancestors 'none'"
            )
        )
    );
    http.formLogin(Customizer.withDefaults());
    return http.build();
}
~~~

This example **only works if this chain actually matches the route**, is not shadowed by a higher-priority catch-all chain, and no `WebSecurityCustomizer` ignores the assets. In real apps, CSP must account for script/style/font/connect sources, nonces, or hashes needed by the frontend. This snippet only shows **attaching a header writer to a chain**, not a guarantee every SPA runs verbatim under that policy.

### Do Not Copy CSP onto JS Files to "Fix Page CSP"

For HTML documents, CSP is normally taken from the **HTML response**, telling the browser which scripts, styles, and connections are allowed. `GET /assets/app.js` may not need the same CSP header as HTML, though it still benefits from `nosniff` and a valid MIME type.

**Thus, diagnosis has two layers:**

- Did the asset traverse a security chain, and which headers should the writer have emitted?
- Does that header carry **protective meaning** on that exact response type?

Never replace thoughtful security control design with "every file must carry identical headers".

## 12. Header Configuration Disabled on a Chain

If a developer configures:

~~~java
http.headers(headers -> headers.disable());
~~~

then HTTP security headers from Spring Security are disabled on that chain. Requests **still traverse** authentication/authorization/CSRF filters as configured, yet default header writers no longer run.

This cause is completely distinct from `web.ignoring()`:

| Situation | Matching Chain? | `HeaderWriterFilter`/headers | Authorization/CSRF |
|---|---|---|---|
| `web.ignoring()` | Request excluded from normal security filter chains | Bypassed | Bypassed |
| No matching chain | No | Not applied | Not applied from chains |
| `headers().disable()` | Yes | Disabled | May still run |
| `permitAll()` | Yes | Can still run | Public authorization; other filters still run |

Do not "fix" this by deleting all security configuration and relying on undocumented proxy headers. If a proxy genuinely owns headers, document the config, routes, HTTPS behavior, and public-response tests; Spring Security headers can be re-enabled selectively.

### Also Look for Individual Disabled Writers

For instance, `frameOptions(frame -> frame.disable())` affects only framing headers and does not prove the entire security chain was bypassed. When **a single header** is missing, check that specific header's config and version defaults before hunting for `ignoring()`.

## 13. Spring Boot Defaults Do Not Guarantee a Fallback Chain in Every Setup

When a Spring Boot app includes Spring Security and the developer **declares custom `SecurityFilterChain` beans**, default security auto-configuration may back off and stop providing a catch-all chain.

For example, declaring one bean protecting `/api/**` does not make Spring Boot automatically create a second web chain for all other paths.

**Reliable checks:**

- List all instantiated `SecurityFilterChain` beans in the application.
- Inspect `securityMatcher` and `@Order`.
- Enable controlled chain-selection logging.
- Test direct GET requests to resources outside the API chain.
- Never assume "Spring Security is on the classpath" guarantees every response carries security headers.

**No matching chain does not mean the app has zero filters outside Spring Security.** The servlet container, reverse proxy, or custom filters may still emit headers; you can only conclude **Spring Security's chain header writers did not apply**.

## 14. Spring Security Reactive/WebFlux: Servlet WebSecurityCustomizer Does Not Apply

WebFlux does not use Servlet's `HttpServletRequest`, `HttpSecurity`, or `WebSecurityCustomizer`. Instead it uses:

- `SecurityWebFilterChain` and `ServerHttpSecurity`.
- `WebFilterChainProxy` to execute security web filters by matcher.
- `HttpHeaderWriterWebFilter` for HTTP response security headers.
- `ServerWebExchangeMatcher` to select a Reactive security chain.
- `WebSession` and reactive session components.

If a WebFlux app declares only a chain for `/api/**`, `/assets/**` may **match no security chain at all**. WebFlux's resource handler still serves the files, yet the API chain's security header writer never processes them.

### Example API-Only Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Bean
@Order(1)
SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
    http.securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"));
    http.authorizeExchange(auth -> auth
        .anyExchange().authenticated()
    );
    http.httpBasic(Customizer.withDefaults());
    return http.build();
}
~~~

This code applies solely to `/api/**`; it **does not automatically add headers to `/assets/**`**. If no fallback chain exists, add an appropriate fallback chain rather than copying Servlet `WebSecurityCustomizer` into Reactive code.

## 15. WebFlux Fallback: permitAll Assets While Still Traversing Security Filters

Companion example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
@Order(2)
SecurityWebFilterChain webFallback(ServerHttpSecurity http) {
    // No securityMatcher restriction: fallback matches remaining routes.
    http.authorizeExchange(auth -> auth
        .pathMatchers("/assets/**", "/css/**", "/images/**")
            .permitAll()
        .pathMatchers("/", "/login", "/public/page").permitAll()
        .anyExchange().authenticated()
    );
    http.formLogin(Customizer.withDefaults());
    http.csrf(Customizer.withDefaults());
    return http.build();
}
~~~

When `GET /assets/app.js` enters the fallback chain, `HttpHeaderWriterWebFilter` applies the chain's security headers while authorization permits anonymous downloads. Headers are configured on the **Reactive chain**, not Servlet `HeaderWriterFilter`.

### When CSP Is Needed on WebFlux HTML

~~~java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; object-src 'none'; base-uri 'self'"
        )
    )
);
~~~

This shows Spring Security WebFlux syntax for versions supporting lambda-DSL `contentSecurityPolicy`. Verify APIs against your exact version and test HTML responses. **CSP is not emitted automatically just by using WebFlux or `permitAll()`.**

### Do Not Assume Every Reactive Response Passes Through the Fallback

If Spring Cloud Gateway or a static server returns the file **before the WebFlux handler**, security `WebFilter`s inside the API app never get a chance to write headers. Verify whether requests actually reach the app.

## 16. CORS and Static Resources: Another Side Effect of Filter Bypass

If assets are consumed from another frontend origin, CORS can affect resource loading or font/canvas/API usage under browser rules. Ignoring assets in Spring Security can simultaneously bypass **CORS processing configured inside the chain**.

Example:

~~~http
GET /assets/font.woff2 HTTP/1.1
Origin: https://frontend.example.com
~~~

If CORS is required for the font and only the Spring Security chain manages CORS, an ignored request may fail to receive `Access-Control-Allow-Origin`.

**However, not every cross-origin image or script uses CORS identically.** Embedding a resource, reading its bytes, and sending credentials follow distinct rules. Test **the exact resource type and browser mechanism in use**.

### Preflight Does Not Always Happen

A normal GET for a JS bundle may trigger no OPTIONS preflight even when response headers are missing. Absence of OPTIONS **does not prove CORS config applied** or that assets traversed the chain. Inspect the actual request/response for that resource.

## 17. Authentication, CSRF, and Headers Must Be Diagnosed Separately

A form POST returning 403 due to CSRF or authorization vs. a JS bundle GET returning 200 without `nosniff` are separate issues:

| Observation | Check First |
|---|---|
| Public JS 200 yet missing `nosniff` | Matching chain/header writer, or served by CDN? |
| Authenticated HTML missing CSP | Is CSP configured on the HTML chain? |
| POST 403 after login | CSRF token/session/auth; do not assume missing headers caused it |
| OPTIONS preflight 401 | CORS before authentication, right chain/proxy? |
| API 401 missing ACAO | CORS error response path and filter order |
| HTTP 400 `RequestRejectedException` | Servlet HTTP firewall/URL normalization |
| HTTPS document missing HSTS | Header writer/HSTS config, proxy/TLS, secure request? |
| Asset has long public cache | Intentional immutable hashed filename, or leaking data? |

Never drop CSRF to "make assets work", and never use `web.ignoring()` to solve CORS or authentication. If a resource must be public, prefer **a matching chain with `permitAll()`** to retain appropriate defenses.

## 18. DevTools: Confirming Where the Asset Response Came From

In browser DevTools → Network, select the resource suspected of missing headers. Record:

| Field | Question |
|---|---|
| Request URL | Is it Spring's public URL, a CDN, or a separate static host? |
| Scheme and hostname | HTTPS or HTTP; any redirects or host changes? |
| HTTP method and status | Real GET 200, cached 304, 302 redirect, 404, or 403? |
| Response Headers | Exactly which headers are missing vs. present? |
| `Content-Type` | Does it match `.js`/`.css`/`.html` properly? |
| `Cache-Control`/`Age`/cache status | Served from CDN or browser cache? |
| Response source/remote address | Edge, service worker, proxy, or origin? |
| Initiator/document URL | Which HTML page embedded the asset? |
| Security headers on **HTML document** | Are the page's CSP/HSTS/framing policies applied? |

**Do not impose HTML header expectations onto JS requests without considering semantics.** For CSP, inspect the HTML response. For `nosniff` or JS MIME types, inspect the JS response itself.

### Caching Can Hide the Real Header Source

If a resource is served from memory cache, disk cache, or a service worker, changes at Spring origin may not yet appear in the response the browser uses.

To run a clean control check:

1. Open a new browser context or disable cache in DevTools.
2. Request the exact public URL, avoiding arbitrary cache-busting queries on fingerprinted assets with dedicated policies.
3. Inspect status and cache source, not just one header line.
4. Cross-check with curl or integration tests against the same URL and TLS.

A `304 Not Modified` lacks the full body/headers of a 200 response because HTTP caching merges metadata per caching rules. Do not judge missing headers from a 304 alone; inspect **the actual representation the browser uses** and header policies on a fresh 200 response.

## 19. Curl: Fetching Real GET Responses and Comparing Paths

Examples in an authorized staging/production environment:

~~~bash
curl -i 'https://app.example.com/'
curl -i 'https://app.example.com/assets/app.8ac4e1.js'
curl -i 'https://app.example.com/login'
~~~

Look for:

~~~http
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Strict-Transport-Security: max-age=...
Content-Security-Policy: ...
Cache-Control: ...
~~~

**Do not use `curl -I` as your sole check.** `-I` sends `HEAD`, whereas application filter matchers, static handlers, proxies, or CDNs may handle `HEAD` differently from `GET`. Measure the **actual failing `GET`**, then optionally run `HEAD` as a secondary check.

### Comparing Origin and Public Path

In a proxied deployment:

~~~text
Public URL: https://app.example.com/assets/app.js
Origin internal: http://spring-service:8080/assets/app.js
~~~

Send the same GET via public path and origin **where authorized in a test environment**. Compare:

| Origin Response | Public Response | Possibility |
|---|---|---|
| Has `nosniff` | Has `nosniff` | Path delivers expected header |
| Has `nosniff` | Missing `nosniff` | Proxy/CDN stripped it or served stale cache |
| Missing `nosniff` | Has `nosniff` | Edge added the header (may be intentional design) |
| Missing in both | Missing security chain, disabled writer, or missing edge config |
| Origin never receives GET | File likely served by edge/static host without hitting Spring |

Do not call private origins directly without authorization. Use controlled access logs, trace IDs, and hop-by-hop header snapshots instead. If the proxy changes `Host` and path, verify the two compared requests are truly equivalent.

### Curl Does Not Fully Emulate a Browser

`curl` does not enforce CSP, HSTS, preflights, `SameSite`, service workers, or browser caching like a real user's browser. It is great for inspecting raw HTTP headers, while browser E2E tests are still needed for actual enforcement effects.

## 20. Logging: Finding the Exact Filter Chain Instead of Guessing from HTTP 200

In dev/staging, temporarily enable logging:

~~~properties
logging.level.org.springframework.security=DEBUG

# Diagnose Servlet FilterChainProxy and selected filters.
logging.level.org.springframework.security.web.FilterChainProxy=TRACE

# Diagnose Reactive security web filter proxy.
logging.level.org.springframework.security.web.server.WebFilterChainProxy=TRACE
~~~

Exact logger names and output depend on your Spring Security version. TRACE can be verbose, so **never leave it enabled broadly/long-term in production**. Correlate with nginx/CDN access logs and request IDs.

### How to Interpret

| Trace | Interpretation |
|---|---|
| Asset appears in origin access log, yet no selected security chain | Likely ignored/no matching chain or logging gap; check config |
| Asset selects a chain and `HeaderWriterFilter` is present | Header can still be absent due to writer config/HTTPS/proxy |
| HTML enters chain A, assets enter chain B | Header policies may differ between chains |
| Asset never hits Spring origin | Edge/static server likely owns the response |
| `headers().disable()` in matching chain | Filter chain runs, yet header writers are disabled |
| HSTS missing only on HTTP origin | Check public HTTPS/forwarded scheme |
| CSP missing on HTML while `HeaderWriterFilter` runs | Is CSP writer enabled on that exact chain? |

The framework does not necessarily print a "wrote header" log line per request. **Actual response headers and the selected chain** matter more than guessing from an absent log message.

## 21. MockMvc: Fixture Proving Assets Are Still Served Publicly

To test without adding JS files to the project, you can add a **lab/test-profile-only controller**:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AssetLabController {

    @GetMapping("/assets/lab.js")
    ResponseEntity<String> js() {
        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("application/javascript"))
            .body("console.log('lab');");
    }

    @GetMapping("/public/page")
    ResponseEntity<String> page() {
        return ResponseEntity.ok()
            .contentType(MediaType.TEXT_HTML)
            .body("<!doctype html><title>Lab</title><p>Demo</p>");
    }
}
~~~

Write integration tests using `@SpringBootTest` and `@AutoConfigureMockMvc` so the app genuinely wires Spring Security filters. **Do not use `MockMvcBuilders.standaloneSetup(...)` and assume Spring Security ran.**

### Testing with permitAll Configuration

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PublicAssetHeadersTest {

    @Autowired MockMvc mockMvc;

    @Test
    void assetPublicButSecurityHeadersPresent() throws Exception {
        mockMvc.perform(get("/assets/lab.js"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"
            ));
    }
}
~~~

Assumptions:

- Controller fixture `/assets/lab.js` exists in the test application context.
- No `web.ignoring()` applies to this path.
- A matching `SecurityFilterChain` keeps default headers enabled and grants `permitAll()` to assets.

A pass proves **anonymous requests receive the JS and `nosniff`** inside MockMvc. It does not prove a CDN or HTTPS browser receives the right headers on the public path.

### Testing HTML and Explicitly Enabled CSP

If the chain configures a CSP writer:

~~~java
mockMvc.perform(get("/public/page"))
    .andExpect(status().isOk())
    .andExpect(header().exists("Content-Security-Policy"));
~~~

Do not put this CSP assertion into a default test without configuring CSP, because Spring Security **does not add CSP automatically to every app**.

## 22. MockMvc: Reproducing the web.ignoring() Bug to Confirm Root Cause

In a **separate test configuration** intentionally configuring ignore:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;

@Bean
WebSecurityCustomizer ignoredAssetsForNegativeTest() {
    // ANTI-PATTERN FOR TESTING ONLY — never deploy to production.
    return web -> web.ignoring()
        .requestMatchers("/assets/**");
}
~~~

Comparison test:

~~~java
import org.springframework.test.web.servlet.MvcResult;
import static org.junit.jupiter.api.Assertions.assertTrue;

MvcResult ignored = mockMvc.perform(get("/assets/lab.js"))
    .andExpect(status().isOk())
    .andReturn();

assertTrue(ignored.getResponse()
    .getHeaders("X-Content-Type-Options").isEmpty());
~~~

This result is **expected only in a test context that deliberately excluded the Security header writer with no other filter/proxy adding headers**. Not every ignored response in production lacks `nosniff`: a web server, CDN, or another filter may still supply it.

### Keep Both Configurations Out of the Same Test Context

To run a proper control comparison, use **two separate application contexts or profiles**:

- Context A: assets use `permitAll()` only, not ignored.
- Context B: assets use `web.ignoring()` (negative control).

Do not declare the `@Bean WebSecurityCustomizer` ignore bean in the same context and expect `permitAll()` to "win". Once ignore applies, downstream authorization matchers cannot restore the security chain.

### Control Tests Must Include Anonymous Behavior

Test more than headers: both A and B can return HTTP 200 anonymously. That explains why checking only "static assets load" fails to catch paths bypassing Spring Security.

## 23. MockMvc: Multiple Chains and Public Routes Missing Headers

A regression suite should cover at least:

~~~text
GET /assets/lab.js  -> public, nosniff present
GET /public/page    -> public, right HTML header policy
GET /admin/home     -> unauthorized when anonymous
GET /api/private    -> unauthorized when anonymous
~~~

These latter routes are **illustrative names**; authentication entry points may return 401 or 302 depending on Basic/Bearer/form login rather than forcing one status across all systems.

### Testing an Unmatched Path

Create a test context with **only an API chain** `securityMatcher("/api/**")`. With the `/assets/lab.js` fixture:

~~~java
MvcResult result = mockMvc.perform(get("/assets/lab.js"))
    .andExpect(status().isOk())
    .andReturn();

// Without a fallback chain or other header source,
// the negative test expects nosniff to be absent.
boolean hasNosniff =
    result.getResponse().containsHeader("X-Content-Type-Options");
~~~

Inspect `hasNosniff` and chain-selection logs. If `nosniff` unexpectedly appears, an auto-configured fallback chain or custom header filter may still be active; investigate rather than "fixing the test" by deleting the assertion.

### Verify APIs Were Not Accidentally Opened

When adding a fallback chain, verify that unauthorized endpoints **still require authentication**. An `anyRequest().permitAll()` fallback can make headers appear while silently opening private endpoints; that is never a safe fix.

## 24. WebTestClient: Proving Reactive Public Assets Still Receive Headers

In WebFlux, you can use the same `GET /assets/lab.js` fixture idea:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReactiveAssetLabController {

    @GetMapping("/assets/lab.js")
    ResponseEntity<String> js() {
        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("application/javascript"))
            .body("console.log('webflux-lab');");
    }
}
~~~

The controller returns synchronous `ResponseEntity<String>`; WebFlux handles that return type cleanly. In real Reactive apps, never use Servlet classes for WebFlux routes. You can return `Mono<ResponseEntity<String>>` if desired, though it is not required solely to test response headers.

### WebTestClient with Security WebFilters

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactivePublicAssetHeadersTest {

    @Autowired WebTestClient webTestClient;

    @Test
    void assetCanBeReadAnonymouslyAndHasNosniff() {
        webTestClient.get()
            .uri("/assets/lab.js")
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .valueEquals("X-Content-Type-Options", "nosniff");
    }
}
~~~

**Conditions:** the app runs WebFlux, the test client binds the security web filter chain, the fixture exists, the fallback chain covers assets, and default headers are not disabled. Binding WebTestClient directly to a standalone controller in mock mode without Spring Security bypasses `WebFilterChainProxy` and yields false negatives.

### Negative Case: API-Only SecurityWebFilterChain

In an application context containing **only** `securityMatcher(pathMatchers("/api/**"))` with no fallback chain, `/assets/lab.js` can return 200 without `nosniff` from Spring Security.

**Never turn that negative setup into production config.** The test isolates the cause; then add a fallback chain or scope security matchers properly.

## 25. WebTestClient: Do Not Blindly Test Production HTTPS HSTS with Mock HTTP

A WebTestClient bound directly to a mock server may use `http` as the default URI scheme. Then:

~~~java
webTestClient.get()
    .uri("/assets/lab.js")
    .exchange()
    .expectStatus().isOk();
~~~

cannot verify HSTS behavior in **production HTTPS**. The HSTS writer may emit the header only on secure requests.

### Reliable Testing Approach

1. Run HTTP integration tests against an **HTTPS embedded server or HTTPS staging/public endpoint** with valid certificates.
2. Send GET to the exact public hostname.
3. Assert the HSTS header when required by policy.
4. Check `includeSubDomains` and `max-age` against reviewed policy.
5. If the edge owns HSTS, test **through the edge**, not only against an HTTP origin.

Checking merely "HSTS present" is incomplete: `max-age=0` actually tells browsers to remove HSTS, while `includeSubDomains` has broad deployment impact.

### Testing with WebTestClient Against an HTTPS Base URL

When WebTestClient points to a real HTTPS endpoint, you can assert:

~~~java
webTestClient.get()
    .uri("/assets/lab.js")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().exists("Strict-Transport-Security");
~~~

This assumes `webTestClient` **is bound to public/staging HTTPS** and the HSTS policy covers that endpoint. Never paste this assertion onto a mock HTTP WebTestClient and blame Spring Security when it fails.

## 26. Browser E2E: Headers on Real Documents and Subresources

A Playwright test can compare HTML against a JS asset:

~~~javascript
import { test, expect } from "@playwright/test";

test("public HTML and JS are served with expected headers",
  async ({ page }) => {
    const origin = "https://app.example.test";

    const documentResponse = await page.goto(
      origin + "/public/page"
    );
    expect(documentResponse).not.toBeNull();
    expect(documentResponse.status()).toBe(200);

    const htmlHeaders = documentResponse.headers();
    expect(htmlHeaders["x-content-type-options"]).toBe("nosniff");

    // Assert CSP only when the lab application actually configures CSP.
    expect(htmlHeaders["content-security-policy"]).toContain(
      "default-src"
    );

    const jsResponse = await page.request.get(
      origin + "/assets/lab.js"
    );
    expect(jsResponse.status()).toBe(200);
    expect(jsResponse.headers()["x-content-type-options"])
      .toBe("nosniff");
});
~~~

**Limitation:** `page.request.get()` uses Playwright's `APIRequestContext`, **not a subresource request triggered by browser rendering**. It helps inspect response headers on public URLs; to verify browser enforcement of headers during script embedding or CSP, have the document **actually load the JS** and monitor Network/browser behavior.

### Proving the Browser Loaded the Resource

In the HTML test fixture, embed:

~~~html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Security Headers Lab</title></head>
<body>
  <script src="/assets/lab.js"></script>
</body>
</html>
~~~

Then use Playwright to observe the subresource response:

~~~javascript
const jsResponsePromise = page.waitForResponse(response =>
  response.url().endsWith("/assets/lab.js")
);

await page.goto("https://app.example.test/public/page");
const jsResponse = await jsResponsePromise;

expect(jsResponse.status()).toBe(200);
expect(jsResponse.headers()["x-content-type-options"])
  .toBe("nosniff");
~~~

This snippet belongs **inside a test that already provides `page`**; the fixture must actually embed the script and CSP must allow the matching `script-src`. Browsers/engines may cache resources, so control caching and request listeners during tests. Do not conclude a script failed to load **solely** because a listener missed it; check CSP/MIME/network logs too.

### Never Enable Flags That Disable Web Security

Never run browsers with flags disabling CORS/CSP or skipping TLS checks just to turn tests green. The goal is verifying **default browser behavior over real HTTPS**.

## 27. Comparing the Same Header Across Multiple Response Paths

A thorough diagnosis builds a **per-path matrix**:

| URL Path | Resource Type | Response Source | Selected Chain? | Headers to Inspect |
|---|---|---|---|---|
| `/public/page` | HTML | Spring MVC/WebFlux | Web fallback | CSP, `nosniff`, framing, cache, HTTPS HSTS |
| `/assets/lab.js` | JavaScript | Spring MVC/WebFlux fixture | Web fallback | `Content-Type`, `nosniff`, cache |
| `/assets/app.hash.js` | Cacheable JS | CDN/origin | Possibly no | `nosniff` on public response, valid MIME, cache |
| `/api/private` | JSON API | Spring API chain | API chain | `nosniff`, cache/`no-store` if needed, CORS per Origin |
| `/login` | HTML | Spring web chain | Web chain | framing/CSP, cache, HTTPS HSTS |
| `/error` or 404 page | HTML/error | Dispatcher/container/proxy | Depends on source | Headers relevant to error responses |
| `/favicon.ico` | Image/icon | Static handler/CDN | Depends on route | `Content-Type`, cache, appropriate header policy |

**Never treat a single URL as representative of the entire app.** Resources and chains vary, and 404/500 responses can be generated by different components.

### Response Status Is Not a Complete Map of Filter Order

A `200 OK` JS file may come from Spring `ResourceHandler`, nginx, or a CDN. A `404 Not Found` may still traverse the security chain (and carry security headers). **Status alone does not prove which chain ran.**

## 28. Headers Missing Only on Error or Redirect Responses

When asset GET 200 has headers while errors lack them, find where the response was created:

~~~text
GET /assets/app.js          -> 200 from Spring -> nosniff present
GET /assets/missing.js      -> 404 from nginx  -> nosniff absent
GET /assets/private.js      -> 302 login       -> headers depend on chain
GET /api/private            -> 401 from proxy  -> Spring never ran
~~~

If a 404/500 response comes from servlet container error dispatch or a gateway outside the selected chain, the application's header writer may not run for that response. Conversely, an error response generated by a Spring Security entry point **inside the chain** can still receive security headers if writers are active.

**Fix direction:** locate error origin, mapping/dispatch, and header ownership. Do not add custom header writers inside every exception handler if that creates duplicate headers or inconsistent policies.

### Dispatcher Types and Filter Registration

Servlet filters can be registered for specific dispatcher types such as `REQUEST`, `ASYNC`, and `ERROR`. If `ERROR` dispatch does not traverse the same chain, error responses may lack headers present on normal requests.

Inspect your app's filter registrations **in your exact Spring Boot version**, rather than assuming every error dispatch traverses the same filter set. Never blindly alter dispatcher types: that impacts security filter re-execution, error handling, and request wrappers.

## 29. Spring Boot PathRequest: A Matcher Helper That Does Not Force ignoring()

Spring Boot provides a utility targeting common static resource locations:

~~~java
import org.springframework.boot.autoconfigure.security.servlet.PathRequest;
~~~

A frequently seen setup:

~~~java
@Bean
WebSecurityCustomizer ignoringCommonStaticResources() {
    return web -> web.ignoring()
        .requestMatchers(
            PathRequest.toStaticResources().atCommonLocations()
        );
}
~~~

**Easily missed detail:** `PathRequest.toStaticResources().atCommonLocations()` merely creates a matcher; the **ignore** behavior comes from `web.ignoring()`. The `PathRequest` API itself does not force skipping all security filters.

### Using That Matcher with permitAll

~~~java
import org.springframework.boot.autoconfigure.security.servlet.PathRequest;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers(
            PathRequest.toStaticResources().atCommonLocations()
        ).permitAll()
        .requestMatchers("/", "/login", "/public/page").permitAll()
        .anyRequest().authenticated()
    );
    return http.build();
}
~~~

Here the static-resource matcher is used in **security chain authorization**, so requests still traverse the chain when scoped properly and not ignored elsewhere. If the app serves `/assets/**` outside common locations, add an explicit matcher for it too.

### Points to Verify

- This `PathRequest` targets **Spring Boot Servlet**; do not copy it directly into WebFlux.
- "Common locations" follow Spring Boot conventions and do not cover CDN paths or custom resource chains automatically.
- The resource handler may have its own cache policy; do not break cache optimizations when switching from ignore to `permitAll`.
- With multiple chains, place the matcher in the chain that actually handles static resources.

## 30. Scenario A — CSS/JS Ignored, While HTML Has nosniff/CSP

**Symptom:** a scanner reports:

~~~text
GET /dashboard         -> 200, nosniff present, CSP present
GET /css/site.css      -> 200, nosniff missing
GET /js/app.js         -> 200, nosniff missing
~~~

In code:

~~~java
@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring()
        .requestMatchers("/css/**", "/js/**");
}
~~~

**Verified diagnosis:**

1. Confirm both assets are actually served by Spring origin, not a CDN.
2. Check `FilterChainProxy` logs: are the asset paths ignored?
3. Compare against a `permitAll()` public path that still traverses the chain and receives `nosniff`.
4. Confirm header writers are enabled on that chain; do not rush to edit CSP because `nosniff` is missing.

**How to fix:** remove the ignore rules for those paths; move `/css/**` and `/js/**` into `permitAll()` on the matching chain. Verify assets still load anonymously with proper MIME types, caching policy, and `nosniff`.

**Do not check only GET 200.** After fixing, verify the login page still loads CSS/JS anonymously and private API/admin routes still enforce permissions.

## 31. Scenario B — API Chain and Admin Chain Are Valid, Assets Match Neither Chain

**Symptom:** no `web.ignoring()` exists, yet `/assets/app.js` lacks security headers while the backend logs the GET.

The app defines:

~~~text
Chain @Order(1): /api/**
Chain @Order(2): /admin/**
No fallback chain
~~~

**Root cause:** security matchers do not cover static resources; authorization rules on those chains were never evaluated for `/assets/**`.

**How to verify:** enable chain-selection logs while fetching assets, and inspect beans/`@Order`/`securityMatcher`. Do not look only for `requestMatchers("/assets/**").permitAll()` in an arbitrary config class — it may live inside a chain scoped to `/api/**` and never match.

**Fix:** add a fallback chain for web paths, permitting assets and login while requiring authentication for remaining routes. Keep header writers enabled. Test at minimum assets, login, private API, and protected admin routes.

### Why Not Create an All-PermitAll Fallback?

If a new business route has not yet been assigned to the API or admin chain, `anyRequest().permitAll()` would silently expose it publicly. The right fix uses a **default-deny or authenticated fallback**, rather than just silencing scanner warnings.

## 32. Scenario C — WebFlux Uses securityMatcher Only for the API

**Symptom:** in a WebFlux Spring Boot project, JSON APIs carry `X-Content-Type-Options`, while CSS/JS served by the WebFlux resource handler do not.

Configuration:

~~~java
http.securityMatcher(
    ServerWebExchangeMatchers.pathMatchers("/api/**")
);
~~~

Without another `SecurityWebFilterChain` covering assets, Reactive `HttpHeaderWriterWebFilter` will not run for those paths.

**How to fix:** add a fallback `SecurityWebFilterChain` permitting resources with `pathMatchers(...).permitAll()`, keeping default headers enabled and protecting remaining routes. Verify with WebTestClient wired with WebFlux security and a browser check on the public path.

**Avoid stack confusion:** adding Servlet `WebSecurityCustomizer` to a WebFlux app does not configure security matching for Reactive `WebFilter`s. Inspect actual WebFlux beans/filters.

## 33. Scenario D — HSTS Missing Due to TLS Proxy, Not Ignored Assets

**Symptom:** a scanner hitting public HTTPS finds HSTS missing on certain paths, while local HTTP origin and MockMvc also lack HSTS. A developer immediately assumes the security chain bypassed assets.

**Investigation:**

1. Does public HTTPS return HSTS on **HTML**?
2. Is Spring or the CDN/edge supposed to issue HSTS by design?
3. Does Spring see the request as secure via trusted forwarded headers?
4. Do assets reach Spring, or are they served from CDN cache?
5. Was a 301 HTTP-to-HTTPS redirect mistaken for a real HTTPS response?

**Fix direction:** if the edge owns HSTS, configure it consistently across applicable HTTPS responses for that host. If Spring owns it, ensure secure-request detection via trusted proxies and a matching security chain. Test public HTTPS; never force HSTS on an HTTP upstream using client-supplied spoofed headers.

**Never disable `Secure` cookies, HSTS, or CSP to work around a routing/header bug.** HSTS is a domain-level security policy requiring subdomain and full-HTTPS readiness review.

## 34. Scenario E — CDN Serves Assets So Spring Headers Never Appear

**Symptom:**

~~~text
GET /dashboard       -> Spring Boot -> nosniff present
GET /assets/app.js   -> CDN cache HIT -> nosniff absent
~~~

**Checks:**

- Record the exact URL, response source, and cache hit/miss.
- Compare asset headers at origin vs. through the CDN.
- Check whether the CDN preserves/drops headers when caching or serving stale objects.
- If static files live on object storage, inspect metadata/header policies at the object store/CDN.
- Test first and subsequent GETs on the public endpoint after proper cache invalidation.

**Fix the right layer:** configure headers at the CDN/static host or ensure it preserves matching headers from origin. Switching `web.ignoring()` to `permitAll()` in Spring **cannot fix** responses that never reach Spring.

### Caching and Security Header Updates

A long-cached hashed bundle can continue being served by the edge with older headers. When updating policies, use proper versioning/invalidation rather than blindly setting `Cache-Control: no-store` on every asset just to dodge cache without a security reason.

## 35. Scenario F — "Missing CSP on JS" When HTML CSP Already Protects the Page

**Symptom:** a tool scans every HTTP response and flags "missing Content-Security-Policy" on `app.js`, `style.css`, images, and fonts.

**Technical investigation:**

1. Check the CSP on the HTML document loading those resources.
2. Verify `script-src`, `style-src`, `connect-src`, `img-src`, and `font-src` match your policy.
3. Inspect the browser Console and real violation reports.
4. Separately check `nosniff` and MIME types on JavaScript/CSS.
5. Distinguish an overly broad scanner rule from a real security gap.

**Potentially valid conclusion:** the HTML already enforces an appropriate CSP; putting CSP on a JS file **is not how `script-src` is delivered to documents**. Still verify whether the asset traverses a security chain or CDN, without treating every CSP-less response as the exact same bug.

### When Further Investigation Is Still Needed

If a path under `/assets/**` actually returns **HTML** (such as an SPA fallback, HTML document, or preview page), CSP and framing policies on that HTML response matter. **Classify by `Content-Type` and how the browser uses the response**, not merely by URL prefix.

## 36. Scenario G — Public Resources Load, Yet Private APIs Were Ignored by a Broad Pattern

**Symptom:** after "fixing" with:

~~~java
return web -> web.ignoring().requestMatchers("/**");
~~~

all assets load faster, yet private APIs stop requiring authentication and security headers vanish.

**This is a far more severe security flaw than a missing header.** Bypassing all of Spring Security strips authorization, authentication, CSRF, and all other security filters from those endpoints.

**Remediation:** remove the overly broad ignore pattern, design security matchers separating public assets from protected APIs, use narrow `permitAll()`, and keep `authenticated()` or `denyAll()` on remaining routes. Test:

~~~text
GET /assets/lab.js anonymous    -> 200 + nosniff
GET /login anonymous            -> 200 per config
GET /api/private anonymous      -> rejected
POST /api/private without CSRF  -> rejected when flow requires CSRF
GET /admin/home anonymous       -> rejected
~~~

The status on rejected routes depends on form login (302), Basic/Bearer (401), or authorization (403). Do not force all of them to 403.

## 37. Quick Diagnostic Table: What Is Missing, Where, and Why?

| Observation | Priority Hypothesis | Discriminating Test |
|---|---|---|
| HTML has `nosniff`, JS lacks it; both served by Spring | Assets ignored or unmatched by any chain | `FilterChainProxy` logs, `WebSecurityCustomizer`, fallback chain |
| `WebSecurityCustomizer` ignores CSS/JS | Servlet security filters bypassed for those paths | Remove ignore in test context, use `permitAll` |
| No `web.ignoring()`, yet assets lack headers | No matching chain or headers disabled | Check `securityMatcher`/`@Order`/selected chain |
| Chain has `permitAll()`, yet `nosniff` missing | `HeaderWriterFilter` skipped, disabled, or custom writer | Inspect selected filters, origin/public responses |
| Only CSP missing; default headers present | CSP not configured on the HTML chain | Inspect `ContentSecurityPolicy` config and HTML response |
| HSTS missing only on local HTTP | HSTS applies only to secure responses | Test public HTTPS, forwarding, and edge policy |
| HSTS missing on HTTPS behind proxy | Scheme detection/edge policy/cache | Compare public HTTPS, proxy, and origin |
| JS has `Cache-Control: public, immutable` | Likely intentional cache policy | Distinguish fingerprinted assets from HTML/tokens |
| Only CDN cache HIT lacks header | CDN drops headers or serves stale cached object | Compare cache hit/miss, public/origin |
| 404/500 lacks header while 200 has it | Different error response source | Dispatcher types, gateway error handling |
| OPTIONS lacks ACAO | CORS filter/matcher or invalid Origin | Preflight logs, CORS policy, path |
| JS blocked by CSP, no asset GET occurs | HTML CSP `script-src`/`connect-src` | Browser Console and document CSP |
| Response has headers yet browser blocks script | Wrong MIME type with `nosniff`, CSP, or CORP | Network `Content-Type`, browser violation |
| Private API returns 200 anonymously after config edit | Overly broad ignore/matcher | Authorization negative regression tests |
| WebFlux API has headers, assets do not | Missing fallback `SecurityWebFilterChain` | Matchers, `HttpHeaderWriterWebFilter` |
| Spring has headers, public path lacks them | Proxy/CDN rewrite, cache, or custom edge | Compare identical request at origin/public |

**Do not infer from one missing header that the entire security chain vanished.** If `X-Content-Type-Options`, `Cache-Control`, and framing headers all disappear on one path while appearing on other paths from the same server, suspect a bypass or chain-selection bug. If only one header is missing, check **that header's specific conditions and configuration** first.

## 38. Eight-Step Runbook: From Public Request to Header Writer

~~~mermaid
flowchart TD
    A[Header missing on a resource] --> B{Did Spring serve the actual response?}
    B -- No --> C[CDN, static server, object storage, edge headers]
    B -- Yes --> D{Was the request ignored?}
    D -- Yes --> E[Replace narrow ignore with matching chain + permitAll]
    D -- No --> F{Does a SecurityFilterChain match the path?}
    F -- No --> G[Add or adjust a safe fallback chain]
    F -- Yes --> H{Is header writer enabled?}
    H -- No --> I[Enable or configure header policy on right chain]
    H -- Yes --> J{Is header conditional or overwritten?}
    J -- Yes --> K[HTTPS, Content-Type, cache, proxy, error path]
    J -- No --> L[Inspect custom filters and actual response]
    C --> M[Positive/negative regression tests]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

### Step 1 — Identify the Exact Header and Response Type

Pick a real URL, real GET, scheme/host/path, `Content-Type`, status, and the missing security header. Note the resource type: HTML, JS, CSS, JSON, font/image, or redirect/error. **Never aim for "every URL has every header" without checking semantics.**

### Step 2 — Read Headers Over Public HTTPS

Use DevTools/curl to inspect the final response. If a CDN sits in front, record cache hit/miss and response source. Measure HSTS on HTTPS and CSP on HTML; test with GET rather than HEAD alone.

### Step 3 — Trace the Response Source

Correlate edge → proxy → Spring origin via request ID/timestamp. If the response never hit Spring, move to server/CDN configuration; do not edit Spring `HttpSecurity` to fix a file served by nginx.

### Step 4 — Check Ignoring First

In Servlet, search for `WebSecurityCustomizer` and `web.ignoring()` matching the path. Watch closely for `/**`, `/assets/**`, and `PathRequest.toStaticResources().atCommonLocations()`. Do not mistake `permitAll()` for ignore.

### Step 5 — Check Selected Chain and Order

Inspect `SecurityFilterChain.securityMatcher`/`@Order` or Reactive `SecurityWebFilterChain` matcher/order. If no chain matches, add a secure fallback chain for resources; if the wrong chain matched, fix matcher/order rather than making everything public.

### Step 6 — Check Writers and Header Conditions

Servlet: `HeaderWriterFilter`/`HttpSecurity.headers(...)`. Reactive: `HttpHeaderWriterWebFilter`/`ServerHttpSecurity.headers(...)`. Check for `headers().disable()` or individually disabled writers; verify whether CSP/Referrer/Permissions must be enabled explicitly; check secure-request detection for HSTS.

### Step 7 — Compare Caching, Error Paths, and Proxies

If origin has the header while public lacks it, check the edge. If only 404/500 lacks it, check the error response source/dispatcher. If a custom cache policy overwrote a header, confirm whether that behavior is intentional.

### Step 8 — Apply Minimal Fix and Test Other Defenses

Replace ignore with narrow `permitAll`, add a fallback chain, or enable the proper header writer. Re-test anonymous assets, private API authorization, CSRF on unsafe requests, HTML CSP, JS MIME/`nosniff`, HTTPS HSTS, and caching policies.

### Redacted Incident Record Template

| Field | Example |
|---|---|
| Request ID | `req-asset-42` |
| URL | `GET https://app.example.com/assets/app.hash.js` |
| Status, content type | `200 application/javascript` |
| Response source | `Spring MVC origin` |
| Expected header | `X-Content-Type-Options: nosniff` |
| Actual header | `missing` |
| Security chain | `ignored by /assets/**` |
| Proposed fix | `permitAll()` in fallback chain |
| Regression | Anonymous GET 200 + `nosniff`; private API remains protected |

Never include session IDs, bearer tokens, CSRF token values, cookie bodies, passwords, or personalized responses in tickets.

## 39. Anti-Patterns: Fixing Missing Headers by Breaking Protections

| Wrong Fix | Risk | Right Approach |
|---|---|---|
| `web.ignoring("/**")` to avoid authorization | All endpoints bypass Spring Security | Matching chains + narrow `permitAll` |
| Dropping security matchers to make every path public | Can accidentally expose APIs/admin | Authenticated/`denyAll` fallback; permit only public resources |
| `headers().disable()` to turn off an "annoying" header | Drops many default headers at once | Configure specific writers; review header policy |
| Adding arbitrary CSP onto all JS/CSS without checking HTML | Does not solve document CSP and can cause errors | Design CSP around HTML and browser needs |
| Forcing `Cache-Control: no-store` on every asset | Loses valid caching optimizations | Immutable cache for fingerprinted assets, `no-store` for sensitive data |
| Demanding HSTS on a local HTTP origin | Tests the wrong secure-request condition | Test public HTTPS/edge |
| Trusting client-sent `X-Forwarded-Proto: https` | Forwarded-header spoofing | Trusted proxy strips and sets authoritative headers |
| Editing Spring only when CDN serves the assets | Changes never reach users | Configure headers on the CDN/static host |
| Using `permitAll()` on the whole API to keep headers | Exposes endpoints unintentionally | Authorize API separately from public assets |
| Disabling CSRF/CORS because a JS bundle fails to load | Fixes the wrong layer, reduces protection | Check `Content-Type`/`nosniff`/CSP and paths |
| Disabling `StrictHttpFirewall` when a static URL fails | Opens URL/path confusion surface | Fix path/encoding; review narrow exceptions |
| Logging full `Cookie`/`Authorization` to find chains | Leaks credentials | Log only request ID, chain, presence flags |
| Running standalone controller unit tests to verify headers | No security filters run in standalone setup | MockMvc/WebTestClient integration + public browser |
| Checking only 200 and ignoring 404/500/redirects | Headers missing on alternate response paths | Test success/failure/error routes |
| Fixing scanner warnings without testing authentication | Can open critical vulnerabilities | Positive and negative security regression tests |

**A sound configuration does not necessarily emit identical headers on HTML, JS, JSON, and images.** However, headers designed to provide security must be emitted **at the right layer** and **on the right responses**, including public resources.

## 40. Comprehensive Practice Lab: Reproducing and Fixing Missing Headers

**Context:** Build a Spring Boot lab with `GET /public/page` returning HTML, `GET /assets/lab.js` returning JavaScript, `GET /api/private` requiring authentication, and `POST /api/change` requiring authentication and CSRF with browser sessions. Implement a Servlet version and a WebFlux version, and place an HTTPS reverse proxy in a controlled staging setup.

### Practice Steps

1. **Baseline:** verify both HTML and JS include `X-Content-Type-Options: nosniff` when traversing a matching security chain; assert CSP only after configuring it on HTML.
2. **Servlet negative:** create a test profile with `WebSecurityCustomizer web.ignoring("/assets/**")`. Fetch the JS anonymously with MockMvc, compare headers with `/public/page`, and note the selected chain.
3. **Servlet fix:** remove ignore and use `requestMatchers("/assets/**").permitAll()` in a matching chain. Verify JS still returns HTTP 200 anonymously with `nosniff`.
4. **Preserve protections:** call `/api/private` anonymously and confirm authentication is still required; verify `POST /api/change` without a token is still rejected by CSRF when CSRF applies.
5. **Multi-chain negative:** define only API/admin security chains with no fallback; observe JS GET still returning 200 while missing security-chain headers.
6. **Multi-chain fix:** add a fallback chain protecting remaining paths; permit assets and login while requiring authentication elsewhere per design. Test chain order.
7. **HeaderWriter disabled:** in a test profile, disable HTTP headers on the selected chain; confirm how it differs from `ignoring()`: authorization/CSRF can still run.
8. **Context-appropriate CSP:** enable CSP on HTML and test the document response; verify the JS bundle has `nosniff`/valid MIME without forcing it to mirror document CSP.
9. **HSTS:** measure public staging HTTPS vs. HTTP origin. Behind a proxy, configure trusted forwarded headers or edge HSTS rather than forcing HTTP origin to emit HSTS to pass tests.
10. **Caching:** serve `app.hash.js` with an appropriate cache policy instead of mechanically forcing `no-store`. Compare CDN cache hit vs. miss.
11. **Reactive negative:** declare only a `SecurityWebFilterChain` for `/api/**`. Use WebTestClient to observe the asset missing headers due to matching no chain.
12. **Reactive fix:** add a fallback `SecurityWebFilterChain` with `permitAll()` for assets. Verify `nosniff` with WebTestClient while keeping the API protected.
13. **Browser:** use Playwright to load HTML and JS over public HTTPS; compare response headers on document vs. asset and inspect the Console for MIME/CSP errors.
14. **Error route:** trigger a 404 from the static server/edge and compare against a Spring error response; identify the header owner for each.
15. **Handover:** compile a table listing URL, status, `Content-Type`, source, selected chain, intended headers, actual headers, root cause, fix, and regression PASS/FAIL.

### Expected Test Results Template

| Scenario | Public Asset GET | Security Headers from Spring | Assessment |
|---|---|---|---|
| Servlet `permitAll` in matching chain | 200 | Usually present per config | Correct approach |
| Servlet `web.ignoring` | 200 | Not guaranteed by chain | Needs review if headers rely on Spring |
| No matching chain | 200 if handler serves it | Absent from other chains | Missing fallback or wrong matcher |
| Chain matches, headers disabled | May be 200 | Absent from disabled writers | Fix header policy |
| Reactive fallback with `permitAll` | 200 | Can include default headers | Correct approach |
| CDN serves asset directly | 200 | Spring is not involved | Edge must own headers |
| HTTPS edge emits HSTS | 200 | Spring may not need to own HSTS | Measure public HTTPS |
| JS has immutable cache | 200 | `nosniff` can be present; public cache | Does not need `no-store` |

### Self-Assessment Questions

1. Why are `permitAll()` and `web.ignoring()` not equivalent?
2. What does `HeaderWriterFilter` do, and why do ignored paths receive no headers from it?
3. When using `PathRequest.toStaticResources().atCommonLocations()`, what actually decides between ignoring and `permitAll`?
4. Why does a `SecurityFilterChain` matching only `/api/**` not automatically apply headers to `/assets/**`?
5. What is the difference between `securityMatcher()` and `requestMatchers(...).permitAll()`?
6. Why can an `anyRequest().permitAll()` fallback be dangerous?
7. How does `headers().disable()` differ from ignoring?
8. Which headers does Spring Security typically apply by default, and which must be enabled explicitly?
9. Why should you not assume HTML's CSP must be copied onto JS files?
10. Why is `X-Content-Type-Options: nosniff` worth checking on JS/CSS?
11. Why is HSTS absent on an HTTP origin not necessarily a bug?
12. When a proxy terminates TLS, where must Spring trust forwarded headers from?
13. Why can `Cache-Control: public, immutable` be valid on hashed JS filenames?
14. Which components can serve an asset without ever invoking Spring?
15. Why is MockMvc `standaloneSetup` insufficient to prove Spring Security header writers work?
16. In what kind of context should negative tests for ignoring be isolated?
17. Why is a mock HTTP WebTestClient insufficient to prove HSTS on HTTPS?
18. In WebFlux, which class serves as the security header writer?
19. Why does WebFlux not use Servlet's `WebSecurityCustomizer`?
20. If a CDN cache hit lacks `nosniff` while Spring origin has it, which layer needs fixing?
21. Why should a 304 not be evaluated as if it were a standalone 200 response?
22. If 404 responses lack headers while 200 responses have them, which request paths should you inspect?
23. Why can a JS file with HTTP 200 still be blocked by the browser due to MIME/CSP?
24. When switching from ignore to `permitAll`, which tests verify that private APIs were not opened?

## 41. Key Takeaways

**Missing headers on resources that bypassed the security chain** commonly appear when Servlet configurations use `web.ignoring()` for static assets or when requests match no security chain at all. `permitAll()` is the right way to **allow public access while still traversing Spring Security filters** on a matching chain. On Servlet, inspect `HeaderWriterFilter` and `SecurityFilterChain`; on Reactive/WebFlux, inspect `HttpHeaderWriterWebFilter` and `SecurityWebFilterChain`.

Always **evaluate the right header on the right response**: `nosniff` protects JS/CSS alongside accurate MIME types; CSP is primarily evaluated on HTML documents; HSTS is verified over public HTTPS; and caching policies for fingerprinted static assets legitimately differ from HTML/session/CSRF responses. Assets served by nginx/CDN outside Spring must receive headers from **the layer actually serving them**, not from Spring Security.

The right workflow in `SPRING_SECURITY_HTTP_PROTECTION` is **confirm response source → check ignoring/chain matchers → check header writers and header conditions → apply minimal fix → regression-test security headers alongside authentication, authorization, CSRF, CORS, and session protection**. Never trade away a full security filter stack just to let a public resource load or silence a scanner warning.
