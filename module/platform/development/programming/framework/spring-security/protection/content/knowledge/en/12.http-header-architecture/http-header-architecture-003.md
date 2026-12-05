# HeaderWriterFilter and HeaderWriter on Servlet

## 1. Why Does Spring Security Have a Filter Dedicated to Writing HTTP Headers?

In the **Spring Security HTTP Protection** (`SPRING_SECURITY_HTTP_PROTECTION`) architecture, defense layers such as CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection work together to protect requests and browsers. **Security response headers** specifically have a distinct trait: the server must emit policies on HTTP responses, while the browser enforces supported policies when rendering pages, loading resources, or navigating.

On the **Servlet stack**, Spring Security uses `HeaderWriterFilter` as its integration point in the Servlet filter chain. This filter invokes objects implementing the `HeaderWriter` interface to add headers to the response. Separating **when headers are applied** from **which headers are applied** enables the framework to provide safe defaults while letting applications customize individual headers.

Example:

```http
HTTP/1.1 200 OK
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Content-Security-Policy: default-src 'self'; object-src 'none'; frame-ancestors 'none'
```

`HeaderWriterFilter` is responsible for **writing the configured values**. The browser is responsible for enforcing `nosniff`, frame policies, CSP, etc., according to its capabilities; it is not a Java filter actively blocking a `<script>` after the response has been sent. Meanwhile, authentication, authorization, CSRF, and firewall checks are handled by other dedicated components in the security chain.

After this lesson, you will be able to:

1. Explain the relationship `FilterChainProxy` → `SecurityFilterChain` → `HeaderWriterFilter` → `HeaderWriter` on Servlet.
2. Distinguish built-in writers from custom writers and recognize the risks of overwriting/duplicating headers.
3. Add policies using `HttpSecurity.headers(...)`, or scope them using a `RequestMatcher`.
4. Test headers across response types and diagnose differences when running behind a proxy, HTTPS, or multiple security chains.
5. Know which parts belong to Servlet and which parts must be configured separately if an application uses Reactive/WebFlux.

## 2. Architecture: Where Does `HeaderWriterFilter` Live?

In a Spring MVC/Servlet application, the Servlet container receives a request and passes it through the filter chain. Spring Security integrates via `DelegatingFilterProxy`, delegating to the `FilterChainProxy` bean. `FilterChainProxy` selects **one matching `SecurityFilterChain`** for the request and executes that chain's security filters. One of the filters involved with the HTTP response is `HeaderWriterFilter`.

```mermaid
flowchart TD
    A[Browser / HTTP client] --> B[Servlet container]
    B --> C[DelegatingFilterProxy]
    C --> D[FilterChainProxy]
    D --> E{Which SecurityFilterChain matches?}
    E -->|Yes| F[Security filters of the chain]
    E -->|No| G[No HeaderWriterFilter from Spring Security]
    F --> H[HeaderWriterFilter]
    H --> I[List of HeaderWriters]
    I --> J[HttpServletResponse and security headers]
    H --> K[Controller / handler / rest of the chain]
    K --> L[Response to browser]
    J --> L
    G --> L
```

The diagram depicts **responsibility relationships**, not absolute chronological order: `HeaderWriterFilter` may wait until response commit time or the end of filter processing to write headers, and the exact ordering relative to other security filters depends on version/configuration. What matters is that the request must pass through a chain containing this filter.

Each component has distinct responsibilities:

| Component | Role | Does not handle |
| --- | --- | --- |
| `FilterChainProxy` | Selects a security chain and coordinates security filters per configuration | Does not define the application's CSP/HSTS list itself. |
| `SecurityFilterChain` | Set of filters applied to a group of Servlet requests | Not an HTTP response header or a standalone Servlet filter. |
| `HeaderWriterFilter` | Coordinates writing headers through a list of `HeaderWriter`s | Does not authenticate users, authorize requests, or sanitize JavaScript in HTML. |
| `HeaderWriter` | Decides which header/value gets written to the response for a given request | Does not automatically apply to every URL unless attached to a filter/chain. |
| `HttpServletResponse` | Object receiving `setHeader`/`addHeader` calls before commit | Does not prove the browser will support/enforce every header. |

### Same Endpoint, Multiple Layers Can Modify the Response

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Proxy / CDN
    participant F as Spring Security filters
    participant C as Controller
    B->>P: GET /account
    P->>F: HTTP request to backend
    Note over F: HeaderWriterFilter coordinates HeaderWriters
    F->>C: Continue request processing
    C-->>F: HttpServletResponse
    Note over F: Headers written before response commit
    F-->>P: Response + security headers
    Note over P: May add / overwrite headers
    P-->>B: Public response
    Note over B: Browser enforces supported policies
```

If a reverse proxy terminates TLS, a browser's HTTPS request can become plain HTTP toward the backend. In that case, `request.isSecure()` and safe forwarding configuration can affect the HSTS writer. Consequently, `curl` directly against the backend and the public HTTPS response can differ even with the same code.

## 3. Contract of the `HeaderWriter` Interface

The core API on Servlet is:

```java
package org.springframework.security.web.header;

public interface HeaderWriter {
    void writeHeaders(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response
    );
}
```

This is the illustrative signature for **Spring Security 6.x using Jakarta Servlet**. Spring Security 5.x projects typically use the `javax.servlet.*` namespace; check your exact dependency version before copying imports.

A writer receives the request and response to decide whether and what header to write. For a simple implementation, the typical approach is:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.header.HeaderWriter;

public final class TrainingHeaderWriter implements HeaderWriter {
    @Override
    public void writeHeaders(HttpServletRequest request, HttpServletResponse response) {
        response.setHeader("X-Header-Lab", "servlet");
    }
}
```

`X-Header-Lab` is only an **illustrative header for observing filter flow**; it carries no standard security meaning. From this example, remember three technical points:

- `setHeader(name, value)` replaces any existing header value of the same name on the response per Servlet API semantics; `addHeader(name, value)` can append additional values. Browsers may interpret multiple policies with the same header name according to specific rules, so do not arbitrarily append duplicate security headers.
- A writer should produce **deterministic, clear results independent of shared mutable state**. Avoid storing per-request state in mutable fields of a singleton writer.
- Only write headers while the response can still be modified. Once an HTTP response is committed, header changes may no longer take effect. `HeaderWriterFilter` handles write timing; if you write another custom Servlet filter, be especially careful around commit timing.

For standard policies like CSP, frame options, HSTS, referrer policy, etc., use Spring Security's built-in DSL/header writers. Custom writers are appropriate when you need a header not yet supported by the DSL or a genuinely justified custom rule.

## 4. How `HeaderWriterFilter` Does Its Job

`org.springframework.security.web.header.HeaderWriterFilter` is the Servlet filter used by Spring Security to invoke a **list of `HeaderWriter`s**. Conceptually, the mechanism can be understood as follows:

```java
// Pseudocode to explain responsibilities, NOT Spring Security source code.
final class ConceptualHeaderWriterFilter {
    private final List<HeaderWriter> writers;

    void writeConfiguredHeaders(HttpServletRequest request,
                                HttpServletResponse response) {
        for (HeaderWriter writer : writers) {
            writer.writeHeaders(request, response);
        }
    }
}
```

The actual implementation also handles the Servlet filter chain, response wrapping, and writing headers at the appropriate time. In modern versions, `HeaderWriterFilter` usually runs its writers **when the response is about to commit or at the completion of filter processing**, reducing the risk of writing headers too early and having other code alter them. The API provides `setShouldWriteHeadersEagerly(boolean)` to request earlier writing in special situations; **do not enable eager writing by default** just because an endpoint is missing headers, as the cause usually lies in matchers, chains, or responses generated by another layer.

### 4.1. Why Does Commit Timing Matter?

A controller, authentication entry point, or exception handler can call `sendRedirect`, `sendError`, write a large body, or flush the output stream. These actions can trigger response commitment. Spring Security must coordinate with the Servlet response lifecycle so headers are present before the client receives the response. However, there is no universal guarantee that **every error response generated by any layer** passes through `HeaderWriterFilter`: for example, the HTTP firewall or container may reject a request very early, before it reaches the intended security chain.

### 4.2. What Happens When Different Chains Are Selected?

Suppose there are two chains:

```text
/api/**  → SecurityFilterChain API  → HeaderWriterFilter API
/**      → SecurityFilterChain Web  → HeaderWriterFilter Web
```

By chain selection rules, `FilterChainProxy` picks the **first matching chain** based on order. If the API chain has different header configuration from the Web chain, `/api/orders` and `/home` can certainly have different headers. Making a route `permitAll` **still keeps the route inside the security chain**; conversely, bypassing the chain via `WebSecurityCustomizer.ignoring()` can prevent Spring Security from emitting default headers for that route.

## 5. Built-in `HeaderWriter`s and Common Policies

Spring Security provides many implementations in the `org.springframework.security.web.header.writers` package. Exact names and customization options should be checked against the documentation for your project's version.

| HeaderWriter / writer group | Primary header | Operational meaning |
| --- | --- | --- |
| `ContentTypeOptionsHeaderWriter` | `X-Content-Type-Options: nosniff` | Reduces browser MIME-type sniffing when loading resources. |
| `FrameOptionsHeaderWriter` | `X-Frame-Options` | Prevents unauthorized framing/clickjacking; default value is typically `DENY`. |
| `HstsHeaderWriter` | `Strict-Transport-Security` | Emits HSTS on secure requests; depends on detected scheme and HSTS configuration. |
| `CacheControlHeadersWriter` | `Cache-Control`, `Pragma`, `Expires` | Limits caching of sensitive responses; respects application-defined response caching. |
| `XXssProtectionHeaderWriter` | `X-XSS-Protection` | Related to legacy XSS filters; values/defaults have changed across versions. |
| `ContentSecurityPolicyHeaderWriter` | `Content-Security-Policy` or `Content-Security-Policy-Report-Only` | Requires a policy tailored to each application's resource sources rather than a generic guess. |
| `ReferrerPolicyHeaderWriter` | `Referrer-Policy` | Controls source URL data sent in the referrer. |
| `StaticHeadersWriter` | Custom static header | Useful when a header with a fixed value is needed. |
| `DelegatingRequestMatcherHeaderWriter` | Header generated by delegated writer | Activates the delegate writer only when the request matches a `RequestMatcher`. |

In many Spring Security 6.x releases, the default security response header set typically includes `Cache-Control`, `Pragma`, `Expires`, `X-Content-Type-Options`, `X-Frame-Options`, `X-XSS-Protection: 0`, and HSTS **over HTTPS**. These values are a reference baseline, **not a guarantee for every version or every chain**. Spring Security does not automatically enable a CSP allowlist suitable for every app; CSP and policies like `Referrer-Policy`/`Permissions-Policy` generally require active configuration.

Example of HSTS:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

HSTS is only meaningful when remembered by the browser from a **valid HTTPS connection**. If all subdomains are not yet ready for TLS, `includeSubDomains` must be evaluated before rollout. Do not treat HSTS as a substitute for HTTPS or certificate configuration.

## 6. Configuring with `HttpSecurity.headers(...)` on Servlet

In an existing application, **extend the `SecurityFilterChain` already managing the URLs** instead of creating an overlapping chain just to test headers. The snippet below illustrates Spring Security 6.x lambda DSL configuration, with a public `/health` endpoint and other paths requiring authentication:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter.ReferrerPolicy;

@Configuration
@EnableWebSecurity
public class WebSecurityConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated()
        );

        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; "
                    + "object-src 'none'; "
                    + "base-uri 'self'; "
                    + "frame-ancestors 'none'"
            ))
            .referrerPolicy(referrer -> referrer
                .policy(ReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN))
            .addHeaderWriter(new StaticHeadersWriter(
                "X-Header-Lab", "servlet"))
        );

        return http.build();
    }
}
```

The snippet above demonstrates header configuration; **authentication, CSRF, CORS, and session rules must be preserved according to the real system's requirements**. Do not use a sample configuration to overwrite production chains that have their own matchers, login flows, and authorization rules. The CSP in this example is intentionally minimal; if the frontend needs cross-origin scripts, images, fonts, or APIs, inventory and declare appropriate directives before enforcing.

Here:

- `.contentSecurityPolicy(...)` registers the writer that emits CSP with the declared policy.
- `.referrerPolicy(...)` configures `Referrer-Policy` through Spring Security's provided writer.
- `.addHeaderWriter(...)` appends a writer to the list for `HeaderWriterFilter` to execute.
- Default headers that have not been disabled remain managed by Spring Security's headers mechanism. Adding a writer **does not** disable or replace all default writers.

`X-Header-Lab` is for inspecting the flow and can be removed after the lab; it is not a recommendation to ship non-functional custom headers to production.

### 6.1. Changing a Built-in Header for a Clear Purpose

If a report page needs to be embedded **same-origin**, the default `X-Frame-Options: DENY` may be unsuitable. Modify only the policy that needs adjustment:

```java
// Place inside the HttpSecurity of the active SecurityFilterChain.
http.headers(headers -> headers
    .frameOptions(frame -> frame.sameOrigin())
);
```

The expected result on that chain is `X-Frame-Options: SAMEORIGIN`. If CSP `frame-ancestors 'none'` is emitted at the same time, the browser can still refuse embedding because this CSP is stricter. For same-origin embedding, design both policies consistently—for example, `frame-ancestors 'self'` if appropriate; do not arbitrarily remove clickjacking protection.

### 6.2. `setHeader` vs. `addHeader`, and the Risk of Two Writers with the Same Name

Configuration example of **what not to do**:

```java
http.headers(headers -> headers
    .addHeaderWriter(new StaticHeadersWriter("X-Frame-Options", "SAMEORIGIN"))
);
```

Adding a writer with the same header name as the built-in `FrameOptionsHeaderWriter` can produce write-order-dependent or overwritten results, causing unpredictable behavior across framework/proxy upgrades. To change `X-Frame-Options`, use the `.frameOptions(...)` API designed for that header. Similarly, avoid emitting two CSP policies simultaneously without understanding that multiple policies can jointly restrict a resource.

Do not use `http.headers(headers -> headers.disable())` to fix a minor issue. Disabling the entire headers group removes other protective defaults like `nosniff`, frame policies, or cache headers.

## 7. Writing a Conditional `HeaderWriter` per Request

A custom writer is useful when an application has a requirement outside the DSL. For instance, you may want to apply `Cross-Origin-Resource-Policy: same-origin` only to report resources at `/reports/**`, while other public resources can be embedded/loaded cross-origin by design.

Spring Security provides `DelegatingRequestMatcherHeaderWriter`, cleanly separating request matching from header-writing logic:

```java
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.header.writers.DelegatingRequestMatcherHeaderWriter;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

HeaderWriter reportResourcePolicy = new StaticHeadersWriter(
    "Cross-Origin-Resource-Policy", "same-origin");

http.headers(headers -> headers.addHeaderWriter(
    new DelegatingRequestMatcherHeaderWriter(
        new AntPathRequestMatcher("/reports/**"),
        reportResourcePolicy
    )
));
```

This is a **snippet inserted inside the `HttpSecurity` configuration method**, not a standalone compilable class. In newer projects using MVC-specific request matchers or framework upgrades, check the matcher API appropriate for your version. The `/reports/**` rule only applies if that URL actually matches paths handled by the security chain containing this writer.

`Cross-Origin-Resource-Policy: same-origin` restricts how another origin embeds/loads resources in supporting browser contexts. Do not enable it indiscriminately for all images, fonts, files, or endpoints with external integrations, as it can cause legitimate breakages. This header also **does not replace CORS or authentication**; verify specific browser behavior.

If writing a class that checks request conditions itself, use `RequestMatcher` rather than manual `startsWith` to avoid context-path and URL-pattern mistakes:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.util.matcher.RequestMatcher;

public final class ConditionalHeaderWriter implements HeaderWriter {
    private final RequestMatcher matcher;
    private final HeaderWriter delegate;

    public ConditionalHeaderWriter(RequestMatcher matcher, HeaderWriter delegate) {
        this.matcher = matcher;
        this.delegate = delegate;
    }

    @Override
    public void writeHeaders(HttpServletRequest request, HttpServletResponse response) {
        if (matcher.matches(request)) {
            delegate.writeHeaders(request, response);
        }
    }
}
```

This class demonstrates the delegation mechanism so learners understand the `HeaderWriter` interface. In real applications, prefer the built-in `DelegatingRequestMatcherHeaderWriter`; there is no need to re-implement the illustrative class above.

## 8. Testing a Single Writer and the Entire Servlet Filter Chain

Good testing is divided into two layers:

**Layer A — writer:** verifies whether a `HeaderWriter` writes the expected value given a mock request/response. **Layer B — chain:** verifies that `HeaderWriterFilter` is actually integrated into the application route, without being shadowed by another chain or infrastructure.

### 8.1. Unit Testing a `HeaderWriter` with Mock Servlet Objects

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

import static org.junit.jupiter.api.Assertions.assertEquals;

class HeaderWriterUnitTest {

    @Test
    void staticWriterAddsConfiguredHeader() {
        HeaderWriter writer = new StaticHeadersWriter("X-Header-Lab", "servlet");
        MockHttpServletRequest request = new MockHttpServletRequest();
        MockHttpServletResponse response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertEquals("servlet", response.getHeader("X-Header-Lab"));
    }
}
```

`MockHttpServletRequest`/`MockHttpServletResponse` come from `spring-test`. This test **does not prove that the filter chain invoked the writer**; it only tests the writer's contract.

### 8.2. Spring Boot Servlet Integration Test with MockMvc

Suppose you added `X-Header-Lab` per section 6 and have a controller returning `200` at `/health`:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class HealthController {
    @GetMapping("/health")
    String health() {
        return "ok";
    }
}
```

Testing a request flowing through the security chain:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SecurityHeadersIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void httpsResponseContainsHeadersFromFilterChain() throws Exception {
        mvc.perform(get("/health").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Header-Lab", "servlet"))
            .andExpect(header().string("X-Content-Type-Options", "nosniff"))
            .andExpect(header().string("Content-Security-Policy",
                containsString("frame-ancestors 'none'")))
            .andExpect(header().string("Strict-Transport-Security",
                containsString("max-age=")));
    }

    @Test
    void httpResponseDoesNotGetHstsByDefault() throws Exception {
        mvc.perform(get("/health").secure(false))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist("Strict-Transport-Security"))
            .andExpect(header().string("X-Header-Lab", "servlet"));
    }
}
```

The example uses **Spring Boot 3.x / Spring Security 6.x** APIs; test packages may change in newer versions. Both tests assume the chain has not disabled HSTS/default `nosniff` and that headers are configured as in section 6. If the system has multiple chains or custom policies, adjust the paths/expected values accordingly. `.secure(true)` only simulates a secure request in MockMvc; it **does not verify real TLS/certificates/proxies**.

To test CSRF and authorization, add tests appropriate for those filters—for example, a POST missing a CSRF token returning `403` when CSRF is enabled. Do not treat the presence of security headers as proof that CSRF/session handling is secure.

### 8.3. Testing Real Responses from Browser and `curl`

```bash
curl -sS -D - -o /dev/null https://app.example.test/health
curl -sS -D - -o /dev/null http://localhost:8080/health
```

In Windows PowerShell, you can use `curl.exe` and `-o NUL`. Compare status, `X-Header-Lab`, `X-Content-Type-Options`, CSP, and HSTS between the internal backend and the public URL. Open **DevTools → Network → Response Headers** to see what the browser receives. If a CSP policy blocks a script or iframe, read the message in the **Console** to prove blocking behavior, since `curl` only reads headers.

When testing APIs, do not use a `HEAD` response (`curl -I`) to draw conclusions about all `GET` requests if the application handles the two methods differently. When testing redirects/login flows, you may need to observe **every** intermediate response rather than only the final one.

## 9. Diagnosing Missing Headers and Common Conflicts

| Symptom | Possible cause | How to verify and resolve |
| --- | --- | --- |
| `/health` has headers, `/static/app.js` does not | Static resource is ignored by Spring Security or served by another server | Compare chain matchers; if headers are needed, allow via `permitAll` in the chain or configure them on the file-serving server. |
| Headers disappear after adding a new security chain | The first matching chain differs from the chain with configured writers | Check `@Order`, `securityMatcher`, and URL scopes of each `SecurityFilterChain`. |
| `X-Frame-Options` appears multiple times or has conflicting values | Built-in writer and `StaticHeadersWriter`/proxy both write it | Use `.frameOptions(...)` to change the default; also inspect proxy/CDN configs. |
| Header visible in `curl` but policy does not block in browser | Header does not apply to that request type, browser lacks support, or policy is not what was expected | Test the concrete scenario, read Console and browser docs; note CSP report-only does not block. |
| CSP blocks cross-origin JS, fonts, or APIs after adding writer | `script-src`, `font-src`, `connect-src` do not match actual resource origins | Inventory origins and test `Content-Security-Policy-Report-Only` before enforcing. |
| No HSTS when going through HTTP backend | HSTS writer checks for secure requests; TLS terminates at proxy | Check public HTTPS, scheme forwarding, and trusted proxy configuration. |
| `403` from CSRF despite full security headers | `HeaderWriterFilter` and `CsrfFilter` handle separate responsibilities | Check token, cookies, session, and request method; do not alter headers to bypass CSRF. |
| Firewall-blocked response lacks headers | Request may be rejected before `HeaderWriterFilter` runs | Test a valid request on the same route and identify which layer produces the error response. |
| `Cache-Control` does not match default values | Controller/static resource already emitted its own cache policy | Decide per response type: `no-store` for sensitive data, appropriate caching for public assets. |
| Headers match in MockMvc but differ in production | Proxy, CDN, web server, TLS termination, or different image version | Compare direct backend/public responses and check deployed runtime dependencies. |

**Investigation process:**

1. Identify the URL, method, scheme, status, and environment of the failing request.
2. Check which `SecurityFilterChain` owns the URL; check whether `HeaderWriterFilter` is still enabled and the writer is registered.
3. Observe the response at the backend and the final response through the gateway/CDN, especially when HTTPS termination is present.
4. Compare received headers with the **intended policy**, and inspect Console/Network to see how the browser interprets them.
5. Fix the specific matcher, writer, scheme, or policy causing the issue; re-test across related endpoints and statuses.

### Why Not Add a Custom Header-Writing Filter Outside Spring Security?

An application-registered Servlet `Filter` may run **before or after** `springSecurityFilterChain`, or even run on different dispatcher types. If it writes the same header, the outcome depends on execution order and commit timing. When the goal is HTTP security response headers, using `HttpSecurity.headers(...)` and `HeaderWriter` centralizes the policy inside the right security chain. Only use a separate filter when there is a special integration need and you have verified the Servlet container's response lifecycle.

## 10. Boundary with Reactive/WebFlux

Do not port Servlet classes directly to a WebFlux application. The classes and APIs in this lesson belong to Servlet:

| Servlet | Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpServletRequest` / `HttpServletResponse` | `ServerWebExchange`, `ServerHttpRequest` / `ServerHttpResponse` |
| `HeaderWriterFilter` and `HeaderWriter` (Servlet API) | Security header writing via Reactive web filter and `ServerHttpSecurity.headers(...)` API |
| `MockMvc` | `WebTestClient` |

Both stacks can emit CSP, HSTS, `nosniff`, frame policies, and related headers for the browser to enforce, but **the Servlet `HeaderWriter` interface taking `HttpServletRequest`/`HttpServletResponse` cannot be used directly in WebFlux**. For Reactive applications, refer to `ServerHttpSecurity`'s security header APIs and test with `WebTestClient` alongside public HTTPS.

## 11. Comprehensive Practice Scenarios

**Scenario A — Proving the writer is in the chain.** Add `StaticHeadersWriter("X-Header-Lab", "servlet")` to the existing chain; call `/health` via MockMvc and via a real URL. Once `servlet` is observed at every checkpoint, you have verified the writer runs on those paths. After the exercise, remove the marker header that serves no production purpose.

**Scenario B — Ignored route.** `/assets/logo.svg` is served on a path excluded by `web.ignoring()`, while `/health` is `permitAll`. Prediction: `/health` still goes through the Spring Security filter chain, whereas the ignored asset receives no headers from that chain's `HeaderWriterFilter`. Decide whether to pass assets through the chain or set headers at the server layer serving the assets.

**Scenario C — Portal embedding requirement.** `X-Frame-Options: DENY` and `Content-Security-Policy: frame-ancestors 'none'` prevent an internal portal from embedding reports. Propose the right change if **only same-origin** embedding is allowed: `SAMEORIGIN` and `frame-ancestors 'self'`; test from both same-origin and cross-origin pages.

**Scenario D — HSTS missing behind load balancer.** The browser uses HTTPS, but the backend receives HTTP and sees requests as insecure. Locate where HSTS is emitted, verify trusted forwarded headers and public responses. Do not enable `includeSubDomains` or `preload` without evaluating TLS coverage.

**Scenario E — Differences across chains.** `/api/orders` and `/web/home` return different CSPs because they use two security chains. Inspect matching/order, list each chain's writers, and test both routes; do not assume Spring Security merges writers across multiple chains.

**Scenario F — Testing CSP safely.** Before enforcing `script-src 'self'` in a system with CDNs and inline scripts, start with report-only mode, inventory valid sources, deploy the proper policy, and check the browser Console. Do not resolve errors by allowing all unrestricted origins or disabling the security filter.

## 12. Key Takeaways

- `HeaderWriterFilter` is the **orchestration point** for security response headers in the Servlet security chain; `HeaderWriter` is the **header-generation contract**.
- `HeaderWriter` writes to `HttpServletResponse`, but the **final values** also depend on the Servlet response lifecycle, which chain matches, and any upstream proxy/CDN.
- Configuring via `.headers(...)` preserves default writers and applies intentional changes; avoid registering a writer with the same header name as a built-in writer or disabling all headers.
- `DelegatingRequestMatcherHeaderWriter` is useful when only a subset of URLs needs a specialized header. Always test the matcher and its impact on integrated resources/applications.
- Test **an individual writer**, **the security chain**, and **real responses in the browser** to separate Java configuration bugs from HTTP/HTTPS and browser issues.
- This Servlet mechanism cannot be copied verbatim to Reactive; WebFlux uses `ServerHttpSecurity` and different response-handling components.

### References

- [Spring Security Reference — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security API — `HeaderWriterFilter`](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/header/HeaderWriterFilter.html)
- [Spring Security API — `HeaderWriter`](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/header/HeaderWriter.html)
- [Spring Security API — `DelegatingRequestMatcherHeaderWriter`](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/header/writers/DelegatingRequestMatcherHeaderWriter.html)
- [Spring Security Reference — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
