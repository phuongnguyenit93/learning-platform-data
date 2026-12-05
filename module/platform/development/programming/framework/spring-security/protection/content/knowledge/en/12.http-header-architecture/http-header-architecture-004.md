# ServerHttpHeadersWriter and Header Writing Mechanism on Reactive

## 1. Why Does WebFlux Need a Dedicated HTTP Security Header Writing Mechanism?

In the **HTTP Header Architecture** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, HTTP response headers form a defense layer between the server and the browser. The server emits policies such as `X-Content-Type-Options`, `Content-Security-Policy` (CSP), `Strict-Transport-Security` (HSTS), and `X-Frame-Options`; the browser reads them to restrict how pages are rendered, how resources are loaded, whether iframes can embed them, or whether HTTPS must be used. These headers work alongside CSRF, CORS, the HTTP firewall, and session protection, with each component addressing a different risk category.

For **Servlet**, Spring Security uses `HeaderWriterFilter` and the `HeaderWriter` interface taking `HttpServletRequest`/`HttpServletResponse`. For **Reactive/WebFlux**, Spring Security uses `ServerHttpSecurity`, `SecurityWebFilterChain`, `HttpHeaderWriterWebFilter`, and the **`ServerHttpHeadersWriter`** contract on `ServerWebExchange`. A Reactive writer returns `Mono<Void>`, reflecting WebFlux's asynchronous execution model and response commit lifecycle.

For example, a WebFlux API returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Content-Security-Policy: default-src 'self'; object-src 'none'; frame-ancestors 'none'

{"status":"ok"}
```

Spring Security can add headers to the response above before sending it to the client. **Successfully writing a header does not mean every policy carries the same significance for JSON**: for example, CSP directives regarding scripts/iframes are usually more directly relevant to HTML documents; `nosniff` and HSTS have different scopes of effect. Policies should be chosen based on response type and browser needs.

After this lesson, learners should be able to:

1. Describe the request path through `WebFilterChainProxy`, `SecurityWebFilterChain`, and `HttpHeaderWriterWebFilter`.
2. Explain the `ServerHttpHeadersWriter` interface and the meaning of `Mono<Void>` during header writing.
3. Distinguish **registering the write before commit**, **executing the writer**, and **the browser enforcing the policy**.
4. Customize `ServerHttpSecurity.headers(...)`, add custom writers, scope writers using matchers, and resolve header-overwriting issues.
5. Test using `WebTestClient`, HTTP clients, and browsers; diagnose differences across WebFlux, HTTPS, gateways, and browsers.

## 2. Header Writing Architecture in Spring Security WebFlux

### 2.1. From WebFilter to Response Headers

WebFlux uses the `WebFilter` model instead of `jakarta.servlet.Filter`. Spring Security integrates into this flow via `WebFilterChainProxy`, which selects a matching `SecurityWebFilterChain` for the request and applies the web filters in that chain. The component dedicated to writing HTTP response headers is **`HttpHeaderWriterWebFilter`**, which coordinates configured `ServerHttpHeadersWriter` implementations.

```mermaid
flowchart TD
    A[Browser / API client] --> B[WebFlux HTTP server]
    B --> C[WebFilterChainProxy]
    C --> D{Which SecurityWebFilterChain matches?}
    D -->|Yes| E[Security WebFilters]
    D -->|No| X[No security headers from that chain]
    E --> F[HttpHeaderWriterWebFilter]
    F --> G[ServerHttpHeadersWriter]
    G --> H[ServerHttpResponse headers]
    F --> I[Handler / RouterFunction / Controller]
    I --> J[Response committed]
    H --> J
    J --> K[Gateway / proxy / CDN if present]
    K --> L[Client receives HTTP response]
```

The diagram shows **responsibility relationships**, not an absolute runtime sequence of every operation. A reactive pipeline is assembled before it is subscribed to; header writing can be scheduled to complete before the response commit point. Do not infer that every writer executes immediately when the configuration code runs.

| Component | API/context | Responsibility |
| --- | --- | --- |
| `ServerHttpSecurity` | Reactive security DSL | Builds the configuration of web filters and header policies. |
| `SecurityWebFilterChain` | Reactive | Group of security web filters applied to matching requests. |
| `WebFilterChainProxy` | Reactive | Selects and dispatches to the matching chain. |
| `HttpHeaderWriterWebFilter` | Reactive | Orchestrates adding security response headers. |
| `ServerHttpHeadersWriter` | Reactive | Contract for performing header writes on `ServerWebExchange`. |
| `ServerWebExchange` | Spring WebFlux | Provides request, response, and attributes for an HTTP exchange. |
| `ServerHttpResponse` | Spring WebFlux | Holds `HttpHeaders` and the response commit state. |

Spring Security Reactive does not use the Servlet `HeaderWriter` interface to write headers. In WebFlux, there is no `HttpServletResponse` in the standard processing flow. Mixing up Servlet and Reactive APIs leads to code that fails to compile or configurations that have no effect.

### 2.2. A Response Passing Through Multiple Layers

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Gateway / reverse proxy
    participant W as Reactive security WebFilter
    participant H as WebFlux handler
    participant R as ServerHttpResponse
    B->>G: GET https://app.example.test/account
    G->>W: Request forwarded to backend
    Note over W: Matching chain contains HttpHeaderWriterWebFilter
    W->>R: Prepare to write security headers
    W->>H: Continue reactive chain
    H->>R: Write status, body / complete response
    Note over R: Header writer completes before commit
    R-->>G: Response + headers
    G-->>B: Public response (headers may be altered)
    Note over B: Browser interprets CSP, HSTS, frame policy...
```

A gateway can terminate TLS and forward plain HTTP to the backend. If the backend does not recognize the request as HTTPS, HSTS conditions may behave differently than expected. Inspect proxy/trusted forwarded headers configuration and actual responses reaching the browser; do not just read Java code to conclude headers reached the user.

## 3. The `ServerHttpHeadersWriter` Interface

The central contract in Spring Security Reactive is `org.springframework.security.web.server.header.ServerHttpHeadersWriter`. Its main signature typically looks like:

```java
package org.springframework.security.web.server.header;

import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public interface ServerHttpHeadersWriter {
    Mono<Void> writeHttpHeaders(ServerWebExchange exchange);
}
```

The snippet above illustrates the **core API**; in actual usage, import the interface from your running Spring Security dependency instead of redefining this interface in your project.

The input `ServerWebExchange` holds both the request and response:

```java
var request = exchange.getRequest();
var response = exchange.getResponse();
var headers = response.getHeaders();
```

A writer can inspect the URI, method, secure scheme, or request attributes to decide the appropriate header. `response.getHeaders()` returns an `HttpHeaders` object; before the response commits, you can set `headers.set("Header-Name", "value")`.

### 3.1. Writing a Simple Writer

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class LabServerHttpHeadersWriter implements ServerHttpHeadersWriter {

    @Override
    public Mono<Void> writeHttpHeaders(ServerWebExchange exchange) {
        exchange.getResponse().getHeaders().set("X-Header-Lab", "reactive");
        return Mono.empty();
    }
}
```

`X-Header-Lab` is a **marker header for learning purposes**, not a standard security header. This writer performs a synchronous operation on `HttpHeaders` and returns `Mono.empty()` to signal completion. For a writer whose work depends on a reactive pipeline, it can return a `Mono<Void>` representing the work to be executed along the stream.

### 3.2. Why Return `Mono<Void>`?

`Mono<Void>` represents an asynchronous task that can **complete**, **fail**, or be **cancelled**, without emitting a data item. Spring Security can compose writer tasks with other tasks in the response lifecycle.

Example written to defer the action until subscription:

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class DeferredHeaderWriter implements ServerHttpHeadersWriter {

    @Override
    public Mono<Void> writeHttpHeaders(ServerWebExchange exchange) {
        return Mono.fromRunnable(() ->
            exchange.getResponse().getHeaders().set("X-Header-Lab", "deferred"));
    }
}
```

This example shows that `Mono` represents work executed upon subscription. **Do not call `.subscribe()` manually** inside a writer: doing so detaches the work from the pipeline, making it hard to guarantee completion before commit or propagate errors properly. **Do not call `.block()`** in WebFlux request processing threads: blocking an event-loop thread can degrade throughput or cause errors.

A writer that only mutates `HttpHeaders` in memory does not need complex asynchronous work. Avoid putting HTTP calls or blocking operations inside a per-response header writer unless genuinely necessary.

### 3.3. Headers Must Be Written Before Response Commit

`ServerHttpResponse` provides `beforeCommit(...)` to register an action executed prior to commit. When writing a custom `WebFilter`, you can observe this principle:

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class ConceptualHeaderWebFilter implements WebFilter {
    private final ServerHttpHeadersWriter writer;

    public ConceptualHeaderWebFilter(ServerHttpHeadersWriter writer) {
        this.writer = writer;
    }

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        exchange.getResponse().beforeCommit(() -> writer.writeHttpHeaders(exchange));
        return chain.filter(exchange);
    }
}
```

This is a **WebFilter illustrating the `beforeCommit` principle**, not the source code of Spring Security's `HttpHeaderWriterWebFilter`. In an application using Spring Security, configure via `ServerHttpSecurity.headers(...)` so the framework integrates it into the chain automatically, avoiding duplicate filter registration. Adding headers after the response has committed is no longer guaranteed to alter the headers the client receives.

If a handler returns `Mono<Void>` after sending streaming/SSE data, be even more careful about commit timing. Security headers must be prepared **before the first data frame**, rather than waiting seconds and trying to add headers once the body has started sending.

## 4. Built-in Writers and the Reference Header Set

Spring Security provides `ServerHttpHeadersWriter` implementations to generate standard headers, helping avoid hand-rolling complex policies.

| Common Reactive writer | Header | Usage notes |
| --- | --- | --- |
| `CacheControlServerHttpHeadersWriter` | `Cache-Control`, `Pragma`, `Expires` | Caching-related; responses setting custom cache control can yield different values. |
| `ContentTypeOptionsServerHttpHeadersWriter` | `X-Content-Type-Options: nosniff` | Prevents MIME sniffing; still requires configuring an accurate `Content-Type`. |
| `FrameOptionsServerHttpHeadersWriter` | `X-Frame-Options` | Anti-clickjacking; reference default is typically `DENY`. |
| `HstsServerHttpHeadersWriter` | `Strict-Transport-Security` | Depends on HTTPS/secure request; affects subdomains if `includeSubDomains` is used. |
| `XXssProtectionServerHttpHeadersWriter` | `X-XSS-Protection` | Historical header; defaults have varied across Spring Security generations. |
| `ContentSecurityPolicyServerHttpHeadersWriter` | `Content-Security-Policy` | Requires an application-chosen resource origin policy. |
| `ReferrerPolicyServerHttpHeadersWriter` | `Referrer-Policy` | Controls how much source URL data is sent to other sites. |
| `StaticServerHttpHeadersWriter` | One or more headers with static values | Suitable for specialized headers lacking dedicated configuration. |
| `CompositeServerHttpHeadersWriter` | Aggregates multiple writers | Combines configured header-writing operations. |

Class names and builders can vary by version: check the API of your active dependency. Below is an **example baseline commonly seen in Spring Security 6.x releases**, not an immutable contract for every version:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 0
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**HSTS** is normally written only when Spring Security recognizes the request as secure (HTTPS). Hence, not seeing HSTS on HTTP localhost is not automatically a bug. `X-XSS-Protection` in older versions may differ; in modern browsers, CSP and output encoding/escaping are the primary anti-XSS tools.

Spring Security cannot automatically deduce every valid script, API, CDN, and form target, so **you should not assume CSP is enabled by default**. `Referrer-Policy`, `Permissions-Policy`, and many isolation headers must also be configured according to your application and version.

### 4.1. `set` and `add` Have Different Effects

```java
var headers = exchange.getResponse().getHeaders();
headers.set("X-Header-Lab", "one");
headers.add("X-Header-Lab", "two");
```

`set` replaces the value list for a header name; `add` appends a value. Two writers or a proxy both emitting CSP, HSTS, or `X-Frame-Options` can produce results that are hard to interpret and diagnose. For headers that already have a dedicated DSL, modify them via that DSL rather than adding a `StaticServerHttpHeadersWriter` with the same header name.

## 5. Configuring Headers in `ServerHttpSecurity`

In WebFlux, you configure a `SecurityWebFilterChain` using `ServerHttpSecurity`. The illustrative code below is for **Spring Security Reactive using lambda DSL**, assuming an application has a `/health` route accessible without login:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveHeaderSecurityConfig {

    @Bean
    SecurityWebFilterChain webFluxSecurityChain(ServerHttpSecurity http) {
        http.authorizeExchange(exchanges -> exchanges
            .pathMatchers("/health").permitAll()
            .anyExchange().authenticated()
        );

        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; "
                    + "script-src 'self'; "
                    + "object-src 'none'; "
                    + "base-uri 'self'; "
                    + "frame-ancestors 'none'"
            ))
            .addHeaderWriter(new StaticServerHttpHeadersWriter(
                "X-Header-Lab", "reactive"))
        );

        return http.build();
    }
}
```

Key points:

- `.headers(...)` configures writers inside the security chain being built; it does not immediately add headers to `ServerHttpResponse` at application startup.
- `.contentSecurityPolicy(...)` adds a writer to emit CSP. The policy in the example restricts scripts and frames, which may break frontends using inline scripts/CDNs; inventory actual resources before applying to production.
- `.addHeaderWriter(...)` registers an additional static writer. The `X-Header-Lab` header is only for observation and should be removed after the lesson.
- `.pathMatchers("/health").permitAll()` **still routes requests through the security chain**, allowing public requests to receive security headers.
- The authorization section is only an illustrative example. Integrate with existing authentication, CORS, CSRF, session/token configurations, and matchers rather than creating a new chain overlapping production routes.

Do not use `.headers(headers -> headers.disable())` just to fix an iframe or CSP error: doing so can strip away many useful security headers. Fix only the conflicting policy.

### 5.1. Changing Only the Frame Policy

An application has a dashboard that needs to be embedded **same-origin**; `X-Frame-Options: DENY` can block that requirement. Inside the `SecurityWebFilterChain` managing the URL, update it to:

```java
http.headers(headers -> headers
    .frameOptions(frame -> frame.mode(
        org.springframework.security.web.server.header.XFrameOptionsServerHttpHeadersWriter.Mode.SAMEORIGIN))
);
```

The snippet above illustrates the **mode** style of frame options configuration in certain Spring Security Reactive versions. If your exact version's API differs, check the `ServerHttpSecurity.HeaderSpec.FrameOptionsSpec` documentation before copying. In particular, if the response simultaneously carries `Content-Security-Policy: frame-ancestors 'none'`, the browser may still block the iframe. When deciding to allow same-origin embedding, configure both policies **consistently**—for instance, CSP `frame-ancestors 'self'` when appropriate.

### 5.2. Using CSP Report-Only Before Enforcing

If an existing system has many scripts and API connections, immediately enforcing CSP may break the SPA. When supported by your DSL version, use:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("default-src 'self'; script-src 'self'; object-src 'none'")
        .reportOnly())
);
```

The emitted header is `Content-Security-Policy-Report-Only`, letting you observe violations without **blocking** under that reporting policy. Verify script, style, font, image, `connect-src`, and report URLs; only once legitimate traffic passes should you switch to enforcing CSP. Avoid fixing errors by allowing `'unsafe-inline'` or unrestricted wildcards without evaluating the risk.

## 6. Writing a Conditional `ServerHttpHeadersWriter`

Not every URL needs the exact same policy. For example, an application may want a custom header on report endpoints while not applying it to public resources integrated externally. Reactive provides the **`ServerWebExchangeMatcher`** interface to determine whether an exchange matches a rule; the match result is represented as `Mono<MatchResult>`.

Example of writing a matcher-based writer:

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class ConditionalHeadersWriter implements ServerHttpHeadersWriter {
    private final ServerWebExchangeMatcher matcher;
    private final ServerHttpHeadersWriter delegate;

    public ConditionalHeadersWriter(
            ServerWebExchangeMatcher matcher,
            ServerHttpHeadersWriter delegate) {
        this.matcher = matcher;
        this.delegate = delegate;
    }

    @Override
    public Mono<Void> writeHttpHeaders(ServerWebExchange exchange) {
        return matcher.matches(exchange)
            .flatMap(result -> result.isMatch()
                ? delegate.writeHttpHeaders(exchange)
                : Mono.empty());
    }
}
```

The code above intentionally **does not manually subscribe** to `matcher.matches(exchange)`: the condition and the write operation stay in the same pipeline. Specific matcher APIs may vary across versions; the key idea is that the writer only invokes the delegate when the condition matches.

Using the writer in `ServerHttpSecurity` configuration:

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

ServerHttpHeadersWriter reportOnlyWriter = new ConditionalHeadersWriter(
    new PathPatternParserServerWebExchangeMatcher("/reports/**"),
    new StaticServerHttpHeadersWriter(
        "Cross-Origin-Resource-Policy", "same-origin")
);

http.headers(headers -> headers.addHeaderWriter(reportOnlyWriter));
```

This is a **snippet inserted into a configuration method**, not a standalone compilable Java file. `Cross-Origin-Resource-Policy: same-origin` can restrict resources from being embedded/loaded from another origin in supporting browser contexts; choose it only if report data genuinely requires it and test integration flows. It does **not** replace CORS, authentication, or authorization.

In practice, prefer built-in writers/matchers from your Spring Security version when they meet requirements. The custom example demonstrates how to combine `Mono`, `ServerWebExchangeMatcher`, and `ServerHttpHeadersWriter` without mixing request-matching logic into complex header-mutating functions.

### 6.1. Why Not Use `String.startsWith("/reports")`?

Raw string prefix matching can fail on `/reports-v2`, encoded paths, context paths, and gateway routes. `PathPatternParserServerWebExchangeMatcher` expresses patterns much more accurately, though you still must test actual URLs after any gateway path rewrites. If the security chain containing the writer **does not match the request**, the writer's matcher never gets invoked.

## 7. Interaction with CORS, CSRF, Session, and HTTP Firewall

Although the module covers CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection, not all of these mechanisms are implemented via `ServerHttpHeadersWriter`.

| Mechanism | Primarily responsible | Key distinction |
| --- | --- | --- |
| HTTP security response headers | `HttpHeaderWriterWebFilter` + `ServerHttpHeadersWriter` | Writes browser policies onto the response. |
| CORS | CORS configuration and request/preflight handling | `Access-Control-Allow-*` depends on origin/method/credentials; cannot be replaced by CSP. |
| CSRF | `CsrfWebFilter` and token verification | Validates tokens for state-changing requests; headers alone do not validate tokens. |
| Session | Session/cookie handling and security context | Cookie flags (`Secure`, `HttpOnly`, `SameSite`) are not automatically set by CSP/HSTS. |
| HTTP firewall / request rejection | Request validation before or inside the security chain | Requests rejected very early may bypass header-emitting web filters. |
| Authentication / Authorization | Security web filters and access rules | HTTP security headers neither authenticate users nor authorize APIs. |

For example, a React page on `https://frontend.example.test` calls `https://api.example.test` and receives a **CORS error** in the browser. Having `X-Content-Type-Options: nosniff` and CSP on the API response **does not fix** a missing `Access-Control-Allow-Origin` or a failed `OPTIONS` preflight. Similarly, a POST missing a CSRF token can return `403` even with full headers. Diagnose each mechanism according to its own responsibility.

### 7.1. HSTS and HTTPS at a Reverse Proxy

Suppose the browser uses HTTPS, while the gateway calls the WebFlux backend over HTTP:

```text
Browser --HTTPS--> Gateway --Internal HTTP--> WebFlux backend
```

If the backend emits HSTS based on the request scheme it perceives, the header may be missing when the request appears insecure. Design **one clear source for HSTS** (the gateway or the application), verify scheme forwarding from trusted proxies, and check real HTTPS certificates. Avoid trusting client-supplied `X-Forwarded-Proto` headers without controlling the trusted proxy boundary.

`max-age=31536000; includeSubDomains` applies a long duration and broad scope: before choosing `includeSubDomains` or `preload`, make sure every related subdomain serves valid HTTPS. HSTS does not replace HTTP → HTTPS redirects and does not protect the initial HTTP connection when the host has no HSTS state yet (except preload).

## 8. Unit Testing a Standalone `ServerHttpHeadersWriter`

When isolating header-writing logic from the Spring Security chain, use `MockServerWebExchange` and `MockServerHttpRequest` from `spring-test`. For a static writer, test that the `Mono` completes and the header is set:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReactiveHeaderWriterUnitTest {

    @Test
    void writerAddsHeaderOnSubscription() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/health").build());

        ServerHttpHeadersWriter writer = new StaticServerHttpHeadersWriter(
            "X-Header-Lab", "reactive");

        StepVerifier.create(writer.writeHttpHeaders(exchange))
            .verifyComplete();

        assertEquals("reactive", exchange.getResponse().getHeaders()
            .getFirst("X-Header-Lab"));
    }
}
```

`StepVerifier` belongs to `reactor-test`, usually available via WebFlux project test dependencies. If your project lacks it, declare the test dependency matching your Reactor version. This test proves **the writer works on a mock exchange**, not that Spring Security's `HttpHeaderWriterWebFilter` invokes it on a real HTTP path.

### 8.1. Testing Non-Matching Paths

For the conditional writer from section 6, test at least two requests:

```java
var matching = MockServerWebExchange.from(
    MockServerHttpRequest.get("/reports/2026").build());
var other = MockServerWebExchange.from(
    MockServerHttpRequest.get("/public/logo.svg").build());

StepVerifier.create(reportOnlyWriter.writeHttpHeaders(matching)).verifyComplete();
StepVerifier.create(reportOnlyWriter.writeHttpHeaders(other)).verifyComplete();

assertEquals("same-origin", matching.getResponse().getHeaders()
    .getFirst("Cross-Origin-Resource-Policy"));
assertEquals(null, other.getResponse().getHeaders()
    .getFirst("Cross-Origin-Resource-Policy"));
```

The snippet above is a **continuation of the unit test**, assuming `reportOnlyWriter` was created per section 6 and `StepVerifier`, `assertEquals`, and mock request/exchange classes are imported. It will not run standalone outside a test class. Testing the negative branch is even more important than the matching branch: it prevents accidentally emitting cross-origin restriction headers on URLs meant for public access.

## 9. Testing the Entire WebFlux Security Chain

After unit tests, add an integration test verifying the writer is attached to the chain that real requests pass through. For a Spring Boot WebFlux app with a `/health` route, an example controller is:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class HealthEndpoint {
    @GetMapping("/health")
    Mono<String> health() {
        return Mono.just("ok");
    }
}
```

Using `ReactiveHeaderSecurityConfig` from section 5, verify with `WebTestClient`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveSecurityHeadersIntegrationTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void healthReceivesConfiguredHeaders() {
        webTestClient.get()
            .uri("/health")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals("X-Header-Lab", "reactive")
            .expectHeader().valueEquals("X-Content-Type-Options", "nosniff")
            .expectHeader().valueMatches(
                "Content-Security-Policy", ".*frame-ancestors 'none'.*");
    }
}
```

This example follows common **Spring Boot 3.x** test organization; packages/auto-configuration in newer Boot versions may vary. The test passes only if the route and chain actually exist, share the configuration from section 5, and have no conflicting header customizations. If the application already has multiple security chains or custom auth, integrate into the active configuration and update expected headers to match the decided policy.

### 9.1. Evaluating HSTS with Real HTTPS

A `WebTestClient` bound to a mock server typically does not simulate full TLS, reverse proxies, or browser HSTS storage. Therefore, **do not conclude WebFlux fails to emit HSTS just because simulated HTTP unit/integration tests omit the header**. To verify deployment, test HTTPS with a valid certificate:

```bash
curl -sS -D - -o /dev/null https://app.example.test/health
curl -sS -D - -o /dev/null http://localhost:8080/health
```

On Windows PowerShell, use `curl.exe` and `-o NUL` instead of `/dev/null`. The commands above inspect the **HTTP response** without proving whether the browser stores HSTS. Use DevTools to inspect Network/Response Headers, check the public HTTPS response, and verify TLS/host status. `curl -k` only bypasses certificate verification for diagnostic inspection; it does not prove a browser will trust the HSTS header.

### 9.2. Do Not Check Only a Single `200` Response

| Scenario | What to observe | Potential causes when headers are missing |
| --- | --- | --- |
| `GET /health` returns `200` | Configured headers and defaults | WebFilter chain does not match or writer is not registered. |
| Unauthenticated `GET /account` | Do `401`/`302`/error responses include headers? | Different auth entry point, chain, or redirect path. |
| State-changing POST missing CSRF token | `403` and response headers | CSRF policy or error handling; do not infer a writer bug from status. |
| URL with static assets | Cache, nosniff, CSP if applied | Assets served by another server or matched by another rule. |
| HTTP vs. HTTPS access | Does HSTS differ? | Secure scheme / TLS termination. |
| Streaming/SSE request | Do headers arrive before the first event? | Response committed before custom header write ran. |
| URL through CDN | Are headers added/overwritten/duplicated? | Gateway/proxy configuration. |

## 10. Diagnosing Common Reactive Header Issues

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Writer created but header never appears | Writer not added to `ServerHttpSecurity.headers(...)`, or chain does not match | Check DSL, matchers, `SecurityWebFilterChain` order, and request URL. |
| Calling `.subscribe()` in writer causes flaky missing headers | Side effect executes outside pipeline before commit | Return a `Mono<Void>` containing the work; let the framework manage subscription. |
| `IllegalStateException` or headers fail to update | Response already committed or writer ran too late | Schedule work before commit; avoid writing inside callbacks after streaming begins. |
| Duplicate header or unexpected value | Static writer duplicates built-in writer, or proxy/CDN also writes it | Use the dedicated DSL for that header; identify emitters at backend and proxy. |
| Header present in `WebTestClient` but missing in production | Different deployment/image, gateway, chain, or routing | Inspect runtime dependencies, compare internal URL vs. public HTTPS. |
| HSTS absent on HTTP backend | Secure request not detected; TLS terminates at gateway | Verify real HTTPS and trusted scheme forwarding. |
| CSP blocks CDN/inline script/iframe | Directive too strict or `frame-ancestors` conflicts with requirements | Use Report-Only, inventory sources, and adjust directives; avoid disabling CSP entirely. |
| `403` on POST despite full security headers | Missing CSRF token or insufficient authorization | Check CSRF/auth filters, cookies, and session separately. |
| Browser reports CORS error despite CSP on response | Preflight or CORS allowlist is incorrect | Check `OPTIONS` and `Access-Control-*`; CSP does not replace CORS. |
| SSE/WebSocket API behaves differently from normal HTTP | Protocol upgrade or streaming responses have their own lifecycle | Check handshake and pre-commit response; design headers for the connection type. |
| Headers on `401`/`500` differ from `200` | Exception handler/gateway generates response outside expected flow | Identify the chain and error-producing component; test each status. |

**Diagnostic workflow should go from reality to code:**

1. Record the URL, method, status, scheme, server, and environment of the failing request.
2. Observe response headers at the client-facing point via `curl -D -` or DevTools Network.
3. Find the `SecurityWebFilterChain` matching the request, its `ServerHttpSecurity.headers(...)` config, and the writers attached to that chain.
4. For conditional writers, verify `ServerWebExchangeMatcher` after any path rewrites; if HSTS is missing, verify HTTPS and trusted proxies.
5. If responses differ across a gateway, pinpoint which layer adds/overwrites headers. If CSP blocks something, inspect the Console and exact policy.
6. Fix only the offending matcher, writer, or directive, then re-test `200` responses, error responses, redirects, and target browsers.

### 10.1. Why `permitAll` Is Not Equivalent to Bypassing the Security Chain

Example:

```java
http.authorizeExchange(exchanges -> exchanges
    .pathMatchers("/health", "/assets/**").permitAll()
    .anyExchange().authenticated());
```

URLs marked `permitAll` still pass through the matching security chain, so they can receive `HttpHeaderWriterWebFilter` and that chain's header writers. If a request matches **no** `SecurityWebFilterChain`, or a gateway serves the resource directly, headers will not automatically appear from that chain. Clearly distinguish the two cases before editing header configuration.

### 10.2. Multiple Chains and URL Matching Order

An application might have one chain for `/api/**` and another for the web UI. `WebFilterChainProxy` picks the matching chain in configured order; it does not automatically merge writers from all chains for every URL. Thus, you can intentionally apply CSP only to HTML while APIs get their own cache/security headers. Test representative URLs and statuses for each chain. When adding a new chain, verify `@Order` and `securityMatcher` rather than assuming the older chain still catches every request.

## 11. Comparison with Servlet to Avoid Using the Wrong API

| Topic | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Configuration DSL | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Header coordinator | `HeaderWriterFilter` | `HttpHeaderWriterWebFilter` |
| Writer contract | `HeaderWriter` | `ServerHttpHeadersWriter` |
| Writer method | `void writeHeaders(HttpServletRequest, HttpServletResponse)` | `Mono<Void> writeHttpHeaders(ServerWebExchange)` |
| HTTP exchange | `HttpServletRequest`/`HttpServletResponse` | `ServerWebExchange`/`ServerHttpResponse` |
| Matcher for writers | `RequestMatcher` | `ServerWebExchangeMatcher` |
| HTTP testing | `MockMvc` | `WebTestClient` |
| Key consideration | Response commit in Servlet lifecycle | Reactive publisher, subscription, and `beforeCommit` |

Both stacks emit HTTP response headers for the browser to enforce, but **you cannot cast or adapt a Servlet `HeaderWriter` into a Reactive `ServerHttpHeadersWriter`**. When a Spring Boot app contains both `spring-webmvc` and `spring-webflux` dependencies, identify which stack actually initializes rather than concluding from a single dependency's presence.

## 12. Practice Exercises and Self-Check Questions

**Exercise 1 — Header disappears after refactoring.** You instantiate `new StaticServerHttpHeadersWriter("X-Header-Lab", "reactive")` without adding it to `.headers(...)`. Prediction: nothing invokes this instance, so no new header appears. Add the writer to the chain actually matching the URL and re-test with `WebTestClient`.

**Exercise 2 — Two paths, one conditional writer.** Use `ConditionalHeadersWriter` for `/reports/**` with `Cross-Origin-Resource-Policy: same-origin`. Test `/reports/2026` and `/assets/logo.svg`; only the first request should receive the header from this writer. If both have it, check the matcher or another writer/proxy emitting the same header.

**Exercise 3 — CSP and SPA.** An SPA loads JavaScript from a CDN and calls a cross-origin API, yet you only set `script-src 'self'` and `default-src 'self'`. Prediction: the browser can block scripts and connections. Switch to Report-Only to discover origins, then design appropriate `script-src` and `connect-src` instead of dropping CSP altogether.

**Exercise 4 — Writer with `.subscribe()`.** A developer calls an asynchronous `Mono` in a writer and invokes `.subscribe()`; headers intermittently vanish on fast responses. Explanation: the task detached from the pipeline waiting to finish before commit. Return the proper publisher instead, or write headers directly when safe.

**Exercise 5 — HSTS via proxy.** The public HTTPS URL receives HSTS from the gateway, while the HTTP backend does not. Can this still meet security goals? Yes, provided the browser always receives accurate HSTS over public HTTPS and the proxy policy is sound; confirm the single source of emission and test external endpoints.

**Exercise 6 — POST rejected.** The browser sends a POST with a session cookie but no CSRF token; the `403` response includes HSTS, CSP, and `nosniff`. Is this a bug in `ServerHttpHeadersWriter`? No; inspect `CsrfWebFilter`, authorization, and session context.

**Exercise 7 — Stream with late headers.** A handler emits the first SSE event before trying to add CSP. Prediction: headers may already be committed. Use the security chain configuration or an appropriate `beforeCommit` hook to prepare headers before sending data.

**Exercise 8 — Using Servlet classes in WebFlux.** A learner tries calling `HeaderWriter.writeHeaders(HttpServletRequest, HttpServletResponse)` inside `ServerHttpSecurity`. Explain why this does not work, and replace it with `ServerHttpHeadersWriter.writeHttpHeaders(ServerWebExchange)` returning `Mono<Void>`.

## 13. Production Deployment Checklist

1. **Identify the right stack and version:** Reactive WebFlux uses `ServerHttpSecurity`, not `HttpSecurity`/Servlet APIs. Verify writers and header DSLs against your actual version.
2. **Keep writers in the appropriate security chain:** valid requests and `permitAll` URLs also need policies if required by the application.
3. **Respect the Reactive lifecycle:** return `Mono<Void>`, do not `.subscribe()` or `.block()` in the request pipeline, and ensure headers are written before response commit.
4. **Customize intentionally:** base CSP on real origins; base HSTS on HTTPS/TLS; base frame policy on embedding needs; base caching on response types; never disable all defaults for a local issue.
5. **Avoid overwrites and duplicates:** pinpoint header emitters across Spring Security, the application, and proxies/CDNs.
6. **Verify across layers:** unit test writers, integration test chains with `WebTestClient`, inspect public HTTPS and browser Console/Network; also test error responses and streaming if used.
7. **Separate responsibilities:** CORS, CSRF, cookies/sessions, and authorization require separate configuration and testing. HTTP security headers are only one layer in the defense strategy.

### References

- [Spring Security Reference — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security Reference — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security API — ServerHttpHeadersWriter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/header/ServerHttpHeadersWriter.html)
- [Spring Security API — HttpHeaderWriterWebFilter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/header/HttpHeaderWriterWebFilter.html)
- [Spring Framework Reference — WebFlux HTTP handling](https://docs.spring.io/spring-framework/reference/web/webflux.html)
- [Spring Framework API — ServerHttpResponse](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/server/reactive/ServerHttpResponse.html)
- [Project Reactor Reference — Mono and reactive streams](https://projectreactor.io/docs/core/release/reference/)
