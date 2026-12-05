# Writing Headers by Matcher or Request Data

## 1. The Problem: Within One Application, Not Every Response Needs the Same Headers

In the **HTTP Header Architecture** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security provides HTTP and browser defense layers such as CSRF, CORS, security headers, Content Security Policy (CSP), HTTP Strict Transport Security (HSTS), the HTTP firewall, and session protection. A real-world application usually serves many response types: login pages, admin pages, JSON APIs, reports, static assets, and CDN-hosted content. HTTP header policies should reflect **the exact path and data type** of each response.

For instance, `GET /reports/annual.pdf` serves an internal resource that should not be embedded/loaded by pages from another origin in certain browser contexts. We can emit:

```http
Cross-Origin-Resource-Policy: same-origin
```

If that same header were added to all public images served to partners, it could break legitimate integrations. Thus, we need **conditional header writing**.

Another requirement: CSP for `/catalog/**` pages needs to allow images from an approved CDN, while `/admin/**` pages should only load same-origin images. We need to **choose or build header values from reliably classified request data**:

```http
# Admin pages
Content-Security-Policy: default-src 'self'; script-src 'self'; img-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'

# Catalog pages
Content-Security-Policy: default-src 'self'; script-src 'self'; img-src 'self' https://images.example.test; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

These two mechanisms are related but distinct:

- **A matcher** decides **whether the writer runs** on a request; the header value itself can remain static.
- **A request-data-driven writer** selects or constructs the **header value** based on validated request/application information. That data may be prepared by a filter, security context, or server-side route classifier.

This lesson covers **Servlet** and **Reactive/WebFlux**, explaining how to pick built-in writers, build custom writers, test scopes, and handle security conflicts during deployment.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish the scopes of the security chain, the writer's matcher, and the input data used to construct headers.
2. Use `DelegatingRequestMatcherHeaderWriter` on Servlet and `ServerWebExchangeDelegatingServerHttpHeadersWriter` on WebFlux.
3. Implement `HeaderWriter`/`ServerHttpHeadersWriter` to select a policy from an approved set of values.
4. Handle advanced cases such as per-response CSP nonces, HTTPS/HSTS, and caching when policies vary.
5. Write tests proving a header appears only on intended URLs while other defaults stay intact.
6. Recognize untrusted inputs such as `Origin`, `Host`, `X-Forwarded-*`, and query parameters, and prevent them from weakening security policies.

## 2. Three Decision Layers: Selecting Chain, Selecting Writer, Selecting Value

A request can pass through three decision levels:

```mermaid
flowchart TD
    A[HTTP request] --> B{SecurityFilterChain / SecurityWebFilterChain matches?}
    B -->|No| X[Do not run header writers of that chain]
    B -->|Yes| C{Writer's own matcher matches?}
    C -->|No| Y[This writer skips the response]
    C -->|Yes or no matcher set| D[Writer picks value from defined policies]
    D --> E[Add header before response commit]
    E --> F[Gateway / CDN may alter header]
    F --> G[Browser receives and enforces supported headers]
```

| Layer | Servlet | Reactive/WebFlux | Meaning |
| --- | --- | --- | --- |
| Select security chain | `SecurityFilterChain` and `FilterChainProxy` | `SecurityWebFilterChain` and `WebFilterChainProxy` | Whether the request enters the chain's security header-writing mechanism. |
| Select writer per request | `RequestMatcher` | `ServerWebExchangeMatcher` | Writer is invoked only on matching requests. |
| Select header value | `HeaderWriter.writeHeaders(...)` | `ServerHttpHeadersWriter.writeHttpHeaders(...)` returning `Mono<Void>` | Specific policy is placed on the response. |
| Write response | `HttpServletResponse` | `ServerHttpResponse` via `ServerWebExchange` | Header must be finalized before commit. |

**A `permitAll` request still passes through the security chain** holding that rule, so it can receive headers. Conversely, resources bypassed from the security chain or served directly by a gateway/CDN will not automatically receive headers from the backend chain.

### 2.1. Matcher or Dynamic Writer?

| Need | Suitable implementation |
| --- | --- |
| Only `GET /reports/**` needs CORP `same-origin` | Matcher + static writer. |
| Admin and catalog pages have CSPs from two fixed policies | Writer selects policy by server-classified route type; can also be split into matchers + static writers. |
| HTML pages need a fresh CSP nonce per response | Generate random nonce before rendering; writer reads that request's exact nonce. |
| Change `X-Frame-Options` from `DENY` to `SAMEORIGIN` | Use dedicated `frameOptions(...)` DSL; avoid adding a duplicate-named writer. |
| HSTS based on HTTPS | Use built-in HSTS writer/DSL; never blindly reflect `X-Forwarded-Proto`. |
| CORS based on `Origin` and credentials | Use standard CORS configuration; never set `Access-Control-Allow-Origin` directly from client input. |
| Different `Cache-Control` between session HTML and public assets | Configure caching per response and check proxies; avoid conflict between default writer and controllers. |

A header with a shared name whose value varies does not have to be built by direct string concatenation. When the valid policies are few, **selecting from a predefined policy set** is usually easier to control and test.

## 3. Servlet: Emitting Headers Only When `RequestMatcher` Matches

### 3.1. Using the Built-in Writer

Spring Security Servlet provides `DelegatingRequestMatcherHeaderWriter`, accepting a `RequestMatcher` and a delegated `HeaderWriter`. If the matcher returns `true`, the inner writer runs; otherwise, this writer leaves the response untouched.

Example restricting `Cross-Origin-Resource-Policy` to GET requests under `/reports/**`, using Spring Security 6.x APIs:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.header.writers.DelegatingRequestMatcherHeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

RequestMatcher reportsGet = new AntPathRequestMatcher(
    "/reports/**", HttpMethod.GET.name());

HeaderWriter reportsPolicy = new DelegatingRequestMatcherHeaderWriter(
    reportsGet,
    new StaticHeadersWriter("Cross-Origin-Resource-Policy", "same-origin")
);

// Place inside the method configuring HttpSecurity:
http.headers(headers -> headers.addHeaderWriter(reportsPolicy));
```

The snippet above is a **configuration fragment** inside a method with `HttpSecurity http`, not a complete Java class. Many newer Spring Security releases mark `AntPathRequestMatcher` as deprecated; check `PathPatternRequestMatcher` or the matcher appropriate for your actual version. Do not mix Spring Security 5's `javax.servlet.*` classes with Spring Security 6's `jakarta.servlet.*`.

Actual scope:

| Request | Matcher `/reports/**` and GET | Header from this writer |
| --- | --- | --- |
| `GET /reports/annual.pdf` | Matches | `Cross-Origin-Resource-Policy: same-origin` |
| `GET /reports/2026/chart.png` | Matches | Yes |
| `POST /reports/annual.pdf` | Method mismatch | No |
| `GET /public/logo.svg` | Path mismatch | No |
| `GET /reports-archive/old.pdf` | Pattern mismatch | No |

**Note:** this is the scope of the **scoped writer**, not a guarantee that the header cannot also come from a controller or CDN. CORP is only appropriate when the resource truly should not be used in cross-origin contexts blocked by the policy; it does not replace authorization or CORS.

### 3.2. Placing Inside an Existing `SecurityFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.DelegatingRequestMatcherHeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

@Configuration
class ServletConditionalHeadersConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated()
        );

        http.headers(headers -> headers.addHeaderWriter(
            new DelegatingRequestMatcherHeaderWriter(
                new AntPathRequestMatcher("/reports/**", HttpMethod.GET.name()),
                new StaticHeadersWriter(
                    "Cross-Origin-Resource-Policy", "same-origin")
            )
        ));

        return http.build();
    }
}
```

In a project with existing chains, add the needed header config only to the **chain already managing that route**. Never create multiple chains with overlapping matchers just to add one response header. The snippet focuses on headers; authentication, CSRF, CORS, and session rules must be retained per application needs.

### 3.3. A Matcher Is Not an Access Control Policy

`DelegatingRequestMatcherHeaderWriter` decides **whether to emit a header**. It does not check whether a user is authorized to download a report, nor does it block POST methods. Access control belongs to authorization; CSRF checks tokens where appropriate; CORS decides whether browsers allow cross-origin JavaScript to read responses.

Therefore, if `GET /reports/**` must be restricted to a specific staff group, proper authorization rules are still required. Emitting CORP does not replace those rules.

## 4. Servlet: Selecting Header Values from Trusted Request Data

Suppose an application has two HTML document types:

- `strict`: admin pages, loading images only from the same origin.
- `catalog`: catalog pages, allowed to load images from an **approved CDN** `https://images.example.test`.

Instead of accepting a CDN domain sent by the client, a server-side filter **classifies the route** and attaches an attribute to the request. The writer reads that attribute and chooses **one of two fixed CSP strings**.

### 4.1. A Writer Using a Controlled Policy Set

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.header.HeaderWriter;

public final class ApprovedCspProfileHeaderWriter implements HeaderWriter {

    public static final String PROFILE = "app.security.cspProfile";

    private static final String STRICT =
        "default-src 'self'; script-src 'self'; img-src 'self'; " +
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'";

    private static final String CATALOG =
        "default-src 'self'; script-src 'self'; " +
        "img-src 'self' https://images.example.test; " +
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'";

    @Override
    public void writeHeaders(HttpServletRequest request,
                             HttpServletResponse response) {
        Object profile = request.getAttribute(PROFILE);

        String policy = "catalog".equals(profile) ? CATALOG : STRICT;
        response.setHeader("Content-Security-Policy", policy);
    }
}
```

Both `STRICT` and `CATALOG` are server-defined strings. If the attribute is absent or outside the approved set, the writer falls back to `STRICT`. There is no way for a client to inject `https://untrusted.example` into `script-src` or `img-src` via a query parameter.

**Data trusted by the writer must be produced by server-side code.** A request attribute is not automatically safe if the app copied it straight from `X-Tenant`, a cookie, or an unvalidated query parameter. Naming it `PROFILE` does not confer trustworthiness on its own.

### 4.2. Preparing the Profile Before Headers Are Written

```java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.web.filter.OncePerRequestFilter;

public final class TrustedCspProfileFilter extends OncePerRequestFilter {

    private final RequestMatcher catalog =
        new AntPathRequestMatcher("/catalog/**");

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain chain)
            throws ServletException, IOException {

        String profile = catalog.matches(request) ? "catalog" : "strict";
        request.setAttribute(
            ApprovedCspProfileHeaderWriter.PROFILE, profile);

        chain.doFilter(request, response);
    }
}
```

Inside `HttpSecurity` configuration:

```java
import org.springframework.security.web.header.HeaderWriterFilter;

http.addFilterBefore(new TrustedCspProfileFilter(), HeaderWriterFilter.class);
http.headers(headers -> headers
    .addHeaderWriter(new ApprovedCspProfileHeaderWriter()));
```

These are **two snippets inserted into the existing security chain**. The filter prepares the data before the handler runs; `HeaderWriterFilter` invokes the writer at the right moment before response commit. If a route bypasses the security chain, neither component may run.

This example uses the **server-processed request path** to classify the profile. With proxy path rewrites, servlet context paths, or multiple servlet mappings, verify the matcher actually matches the URL seen by the app. On newer versions, migrate to supported matchers rather than relying indefinitely on deprecated `AntPathRequestMatcher`.

### 4.3. Cases to Avoid

```java
// ANTI-PATTERN: building CSP from an arbitrary client Origin header.
String origin = request.getHeader("Origin");
response.setHeader("Content-Security-Policy",
    "script-src 'self' " + origin);
```

`Origin` can be spoofed by an HTTP client, may be absent, and is not an authoritative source for deciding which scripts are trustworthy. Likewise, never concatenate `request.getParameter("cdn")`, `Host`, or `Referer` directly into CSP or `Location`.

If a multi-tenant app needs to select a CDN origin, authenticate the tenant server-side, map the tenant to a **vetted configuration**, normalize the origin, and test against cross-tenant confusion. Checking whether a string "looks like a URL" is not enough to admit it into a security header.

## 5. Special Dynamic Case: A Fresh CSP Nonce per Response

A CSP nonce is a classic example of a value that **cannot be written statically** if an application must permit certain trusted inline scripts. A policy might look like:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-dGhpc0lzQW5FeGFtcGxlTm9uY2U='; object-src 'none'; base-uri 'self'
```

The value above is only a **syntax illustration**. A real nonce must be freshly generated using a cryptographic random generator, unpredictable, for **every HTML response**, and the value in the HTTP header must **match** the `nonce` attribute on allowed scripts:

```html
<script nonce="{{serverGeneratedNonce}}">
  // Server-controlled script, permitted by the same response's nonce
</script>
```

`{{serverGeneratedNonce}}` is a template variable populated from **server-generated data**, with proper HTML attribute encoding/escaping. Never use a fixed nonce in config or store one globally across requests.

### 5.1. Generating a Nonce in Servlet Before Rendering

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class CspNonceGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private CspNonceGenerator() {}

    public static String newNonce() {
        byte[] bytes = new byte[16]; // 128 bits
        RANDOM.nextBytes(bytes);
        return Base64.getEncoder().encodeToString(bytes);
    }
}
```

A filter places the nonce into a request attribute **before the handler/template**:

```java
// Inside doFilterInternal(...) of a OncePerRequestFilter
String nonce = CspNonceGenerator.newNonce();
request.setAttribute("app.security.cspNonce", nonce);
chain.doFilter(request, response);
```

A CSP writer reads the same attribute and emits:

```java
// Inside writeHeaders(...) of HeaderWriter, before response commit:
String nonce = (String) request.getAttribute("app.security.cspNonce");

String policy = nonce == null
    ? "default-src 'none'; object-src 'none'; base-uri 'none'"
    : "default-src 'self'; script-src 'self' 'nonce-" + nonce +
        "'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'";

response.setHeader("Content-Security-Policy", policy);
```

All of these pieces must be **integrated consistently** in the application: the filter prepares the nonce, templates use the exact attribute, the writer emits the header, and tests verify matching nonces. The isolated snippets are illustrative building blocks, not a complete CSP solution just by pasting into a controller.

Things to pay special attention to:

- Never attach **two** enforcing CSP writers with conflicting policies on the same response. When using a nonce writer, avoid accidentally registering a static CSP DSL for the same path.
- Never let a reverse proxy cache shared HTML containing a nonce and serve mismatched headers to another user; choose an appropriate `Cache-Control` and consider per-user/response variation.
- Never place nonces in URLs, public logs, shared cookies, or untrusted JavaScript.
- Nonces restrict which scripts are permitted, but you still need proper data escaping, avoiding dangerous DOM sinks, vetting libraries, and eliminating XSS at the root.

## 6. Reactive/WebFlux: Matchers Based on `ServerWebExchange`

In WebFlux, Spring Security uses `ServerWebExchangeMatcher`; match results are represented as `Mono<ServerWebExchangeMatcher.MatchResult>`. The framework provides **`ServerWebExchangeDelegatingServerHttpHeadersWriter`** to invoke a writer only when the matcher matches.

### 6.1. Restricting CORP Using the Built-in Delegating Writer

Equivalent Servlet example using APIs present in Spring Security Reactive 6.5.x:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.header.ServerWebExchangeDelegatingServerHttpHeadersWriter;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

ServerHttpHeadersWriter reportsPolicy =
    new ServerWebExchangeDelegatingServerHttpHeadersWriter(
        new PathPatternParserServerWebExchangeMatcher(
            "/reports/**", HttpMethod.GET),
        StaticServerHttpHeadersWriter.builder()
            .header("Cross-Origin-Resource-Policy", "same-origin")
            .build()
    );

// Place inside the ServerHttpSecurity configuration method:
http.headers(headers -> headers.addHeaderWriter(reportsPolicy));
```

**API detail:** in many Spring Security Reactive releases, `StaticServerHttpHeadersWriter` accepts `HttpHeaders` in its constructor or is built via `builder().header(...).build()`; do not assume it has a `(String, String)` constructor like Servlet's `StaticHeadersWriter`.

On Reactive, `PathPatternParserServerWebExchangeMatcher` can match both path pattern and HTTP method. These APIs can vary across versions; check your active library. The `/reports/**` matcher evaluates the path WebFlux receives after gateway/context-path transformations.

### 6.2. Registering in a `SecurityWebFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.ServerWebExchangeDelegatingServerHttpHeadersWriter;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
class ReactiveConditionalHeadersConfig {

    @Bean
    SecurityWebFilterChain reactiveChain(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers("/public/**").permitAll()
            .anyExchange().authenticated());

        http.headers(headers -> headers.addHeaderWriter(
            new ServerWebExchangeDelegatingServerHttpHeadersWriter(
                new PathPatternParserServerWebExchangeMatcher(
                    "/reports/**", HttpMethod.GET),
                StaticServerHttpHeadersWriter.builder()
                    .header("Cross-Origin-Resource-Policy", "same-origin")
                    .build()
            )));

        return http.build();
    }
}
```

This is an example of headers inside a chain; do not replace production authentication, CORS, CSRF, sessions, or matchers. A request hitting a `permitAll` chain still runs security web filters; a request not matching the chain will not receive writers from this chain.

## 7. Reactive/WebFlux: Dynamic Policy from Exchange Attributes

The pattern equivalent to Servlet section 4 is:

1. A server-side `WebFilter` classifies the request and stores a profile in `ServerWebExchange.getAttributes()`.
2. A `ServerHttpHeadersWriter` reads the profile and selects a policy from a fixed configuration set.
3. `HttpHeaderWriterWebFilter` coordinates the writer **before response commit**.

### 7.1. Writer Selecting CSP by Profile

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class ApprovedCspServerHttpHeadersWriter
        implements ServerHttpHeadersWriter {

    public static final String PROFILE = "app.security.cspProfile";

    private static final String STRICT =
        "default-src 'self'; script-src 'self'; img-src 'self'; " +
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'";

    private static final String CATALOG =
        "default-src 'self'; script-src 'self'; " +
        "img-src 'self' https://images.example.test; " +
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'";

    @Override
    public Mono<Void> writeHttpHeaders(ServerWebExchange exchange) {
        return Mono.fromRunnable(() -> {
            Object profile = exchange.getAttribute(PROFILE);
            String policy = "catalog".equals(profile) ? CATALOG : STRICT;
            exchange.getResponse().getHeaders()
                .set("Content-Security-Policy", policy);
        });
    }
}
```

`Mono.fromRunnable` wraps the header mutation in a publisher managed by Spring Security. **Do not manually call `subscribe()` or `block()` inside the writer.** If the response has already committed earlier, mutating `HttpHeaders` is no longer guaranteed to reach the client.

### 7.2. Preparing the Profile Before the Writer via a Security WebFilter

```java
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class TrustedCspProfileWebFilter implements WebFilter {

    private final ServerWebExchangeMatcher catalog =
        new PathPatternParserServerWebExchangeMatcher("/catalog/**");

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        return catalog.matches(exchange).flatMap(result -> {
            String profile = result.isMatch() ? "catalog" : "strict";
            exchange.getAttributes().put(
                ApprovedCspServerHttpHeadersWriter.PROFILE, profile);
            return chain.filter(exchange);
        });
    }
}
```

Register the filter **before** the header-writing web filter and add the writer to the security chain:

```java
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;

http.addFilterBefore(
    new TrustedCspProfileWebFilter(),
    SecurityWebFiltersOrder.HTTP_HEADERS_WRITER);

http.headers(headers -> headers
    .addHeaderWriter(new ApprovedCspServerHttpHeadersWriter()));
```

`SecurityWebFiltersOrder.HTTP_HEADERS_WRITER` is the constant name used in Spring Security Reactive 6.x releases. Verify your project's version before copying. The filter prepares the profile before the pipeline can commit the response; the writer chooses the policy when executed. **Do not manually instantiate an extra `HttpHeaderWriterWebFilter`.**

### 7.3. Why Not Concatenate Request Data Directly into CSP?

An error-prone snippet:

```java
// ANTI-PATTERN: never use an arbitrary Origin as a script source.
String origin = exchange.getRequest().getHeaders().getOrigin();
String policy = "script-src 'self' " + origin;
exchange.getResponse().getHeaders()
    .set("Content-Security-Policy", policy);
```

`Origin` is controlled by the sender and does not prove a script source is trustworthy. Even when the response has syntactically valid CSP, permitting arbitrary origins defeats the policy's goal. For multi-tenant apps, use server-authenticated tenant identity mapped to an immutable or curated policy allowlist—never reflect raw strings from the request.

### 7.4. CSP Nonces in WebFlux

A WebFlux application can likewise generate a fresh nonce in a `WebFilter` before the handler/template builds HTML, store it in `exchange.getAttributes()`, and emit CSP from a `ServerHttpHeadersWriter`:

```java
// Inside a WebFilter running before the handler and header writer:
byte[] random = new byte[16];
secureRandom.nextBytes(random);
String nonce = Base64.getEncoder().encodeToString(random);
exchange.getAttributes().put("app.security.cspNonce", nonce);
return chain.filter(exchange);
```

Ensure `SecureRandom`, `Base64`/imports are declared and managed properly, and that the Reactive template reads the exact nonce **for that same request**. This snippet illustrates the mechanism and is not a complete WebFilter file. The header writer must include `'nonce-' + nonce` in CSP using the server-generated value, and the template must use that exact nonce. Never store a nonce in a shared field on a singleton writer or initialize a static nonce at app startup.

## 8. Request Fields You Should Not Trust for Choosing Policies

| Data | Risk if used directly | Proper handling |
| --- | --- | --- |
| `Origin` | Clients can specify any Origin; does not establish trusted script sources. | Use standard CORS config; for CSP, pull sources from a server allowlist. |
| `Host`, `Forwarded`, `X-Forwarded-Host` | Host-header injection, spoofing through untrusted proxies. | Trust only configured proxies and validate hosts against an allowlist. |
| `X-Forwarded-Proto` | Easily spoofed if backend accepts directly from clients. | Accept forwarding headers only from trusted proxies; prefer HSTS writers with HTTPS checks. |
| Query parameter `?cdn=...` | Client picks arbitrary external sources in CSP. | Accept only validated keys mapped to fixed policies. |
| Cookie `tenantId` | Can be tampered with or fail to represent authorized tenant. | Verify tenant from server-side authentication/authorization. |
| `Referer` | May be missing or forged; not an authorization source. | Never grant access or relax CSP based on Referer. |
| User-Agent | Easily spoofed; browser support varies. | Test in browsers; avoid turning off security solely based on User-Agent. |
| Header `X-Role` | Client can self-assert any role. | Use authenticated server security context to determine permissions. |
| URI path | May differ after proxy rewrites, context paths, or encoding. | Use framework-appropriate matchers and test actual paths. |
| `Accept` | Client controls desired media format. | Use only to pick valid representations; never authorize by Accept. |

**Preventing header injection:** whenever a value must incorporate part of any external input, strictly validate its format and block CR/LF newline characters, invalid delimiters/directives, or off-allowlist URLs from entering headers. Container/framework-level protections do not replace sound trust-boundary design.

### 8.1. Per-User Policies and Cache Risks

Suppose CSP differs per tenant or per logged-in user. If a CDN/cache serves user A's cached HTML response to user B, the policy may no longer match the content and tenant. Consider `Cache-Control: private, no-store` for sensitive HTML and review the entire caching pipeline.

`Vary` is only appropriate when responses genuinely vary by **well-defined request headers** understood properly by caches; it does not automatically isolate differences by session or security context. Never use `Vary: Cookie` as a default substitute for proper personal-data cache protection.

### 8.2. Conditional Headers Do Not Replace Authorization Checks

Even if a route does not emit `Cross-Origin-Resource-Policy` for unauthenticated callers, data must still be protected with authentication/authorization. Browser policy headers cannot control which resources a user is allowed to fetch; CSRF, CORS, sessions, and the HTTP firewall still require separate configuration.

## 9. Testing Servlet: Matching, Non-Matching, and Profile Selection

### 9.1. Unit Testing `DelegatingRequestMatcherHeaderWriter`

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.header.writers.DelegatingRequestMatcherHeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class ConditionalHeaderWriterTest {

    private final HeaderWriter writer =
        new DelegatingRequestMatcherHeaderWriter(
            new AntPathRequestMatcher("/reports/**", "GET"),
            new StaticHeadersWriter("Cross-Origin-Resource-Policy", "same-origin")
        );

    @Test
    void writesOnlyOnMatchingGet() {
        var report = new MockHttpServletRequest("GET", "/reports/annual.pdf");
        report.setServletPath("/reports/annual.pdf");
        var reportResponse = new MockHttpServletResponse();

        writer.writeHeaders(report, reportResponse);
        assertEquals("same-origin", reportResponse.getHeader(
            "Cross-Origin-Resource-Policy"));

        var publicPage = new MockHttpServletRequest("GET", "/public/info");
        publicPage.setServletPath("/public/info");
        var publicResponse = new MockHttpServletResponse();

        writer.writeHeaders(publicPage, publicResponse);
        assertNull(publicResponse.getHeader("Cross-Origin-Resource-Policy"));
    }

    @Test
    void doesNotWriteForPostToSamePath() {
        var request = new MockHttpServletRequest("POST", "/reports/annual.pdf");
        request.setServletPath("/reports/annual.pdf");
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);
        assertNull(response.getHeader("Cross-Origin-Resource-Policy"));
    }
}
```

This test uses `spring-test`. It verifies the matcher and writer independently of the filter chain; add integration tests to verify the application's actual chain.

### 9.2. Unit Testing the Writer Selecting CSP from a Server Attribute

```java
@Test
void selectsOnlyApprovedCspProfiles() {
    var request = new MockHttpServletRequest("GET", "/catalog/home");
    var response = new MockHttpServletResponse();
    var writer = new ApprovedCspProfileHeaderWriter();

    request.setAttribute(ApprovedCspProfileHeaderWriter.PROFILE, "catalog");
    writer.writeHeaders(request, response);
    assertTrue(response.getHeader("Content-Security-Policy")
        .contains("https://images.example.test"));

    request.setAttribute(ApprovedCspProfileHeaderWriter.PROFILE,
        "https://attacker.example");
    writer.writeHeaders(request, response);

    assertFalse(response.getHeader("Content-Security-Policy")
        .contains("attacker.example"));
    assertEquals(
        "default-src 'self'; script-src 'self'; img-src 'self'; " +
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
        response.getHeader("Content-Security-Policy"));
}
```

The snippet above is a **test method added to a JUnit class with appropriate imports**, including `assertTrue`, `assertFalse`, and `assertEquals`. Even though the request attribute is set directly in the unit test, the real application must ensure only trusted server logic decides the profile.

### 9.3. Integration Testing with MockMvc

Assuming the app has `GET /reports/annual.pdf` and `GET /public/info` in the same security chain, both return appropriate statuses, and the test provides valid authentication if needed:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

@SpringBootTest
@AutoConfigureMockMvc
class ConditionalHeaderServletIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    @WithMockUser
    void reportHasCorpButPublicPageDoesNot() throws Exception {
        mvc.perform(get("/reports/annual.pdf"))
            .andExpect(header().string(
                "Cross-Origin-Resource-Policy", "same-origin"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));

        mvc.perform(get("/public/info"))
            .andExpect(header().doesNotExist(
                "Cross-Origin-Resource-Policy"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }
}
```

The example test assumes the endpoints and default policies exist; in a real application, add status/body assertions and match your Spring Boot dependencies/version. Also asserting `nosniff` helps detect accidentally disabling default writers when adding conditional writers.

## 10. Testing Reactive with WebFlux

### 10.1. Unit Testing the Reactive Matcher

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.header.ServerWebExchangeDelegatingServerHttpHeadersWriter;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class ReactiveConditionalHeaderWriterTest {

    private final ServerHttpHeadersWriter writer =
        new ServerWebExchangeDelegatingServerHttpHeadersWriter(
            new PathPatternParserServerWebExchangeMatcher(
                "/reports/**", HttpMethod.GET),
            StaticServerHttpHeadersWriter.builder()
                .header("Cross-Origin-Resource-Policy", "same-origin")
                .build());

    @Test
    void writesOnlyForMatchingExchange() {
        var report = MockServerWebExchange.from(
            MockServerHttpRequest.get("/reports/annual.pdf").build());
        var publicPage = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/info").build());

        StepVerifier.create(writer.writeHttpHeaders(report))
            .verifyComplete();
        StepVerifier.create(writer.writeHttpHeaders(publicPage))
            .verifyComplete();

        assertEquals("same-origin",
            report.getResponse().getHeaders()
                .getFirst("Cross-Origin-Resource-Policy"));
        assertNull(publicPage.getResponse().getHeaders()
            .getFirst("Cross-Origin-Resource-Policy"));
    }
}
```

`StepVerifier` belongs to `reactor-test`; mock exchanges belong to `spring-test`. If the policy is only allowed for GET, add a POST case without the header to verify the matcher enforces both method and path as intended.

### 10.2. Unit Testing Dynamic Values

```java
@Test
void reactiveWriterRejectsUnapprovedProfile() {
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/catalog/home").build());

    exchange.getAttributes().put(
        ApprovedCspServerHttpHeadersWriter.PROFILE,
        "https://attacker.example");

    var writer = new ApprovedCspServerHttpHeadersWriter();
    StepVerifier.create(writer.writeHttpHeaders(exchange)).verifyComplete();

    String csp = exchange.getResponse().getHeaders()
        .getFirst("Content-Security-Policy");

    assertNotNull(csp);
    assertFalse(csp.contains("attacker.example"));
    assertTrue(csp.contains("img-src 'self'"));
}
```

This is an extension method for a JUnit test already importing `assertNotNull`, `assertFalse`, `assertTrue`, and mock exchanges. The result shows that an unapproved profile value will not expand the header with a request-supplied string.

### 10.3. Integration Testing with WebTestClient

Assuming `/reports/annual.pdf` and `/public/info` are actually served by WebFlux and `ReactiveConditionalHeadersConfig` is loaded:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ConditionalHeaderReactiveIntegrationTest {

    @Autowired WebTestClient client;

    @Test
    @WithMockUser
    void reportAndPublicHaveDifferentHeaderSets() {
        client.get().uri("/reports/annual.pdf").exchange()
            .expectHeader().valueEquals(
                "Cross-Origin-Resource-Policy", "same-origin")
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");

        client.get().uri("/public/info").exchange()
            .expectHeader().doesNotExist("Cross-Origin-Resource-Policy")
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }
}
```

Across Spring Boot versions, test auto-configuration packages may change; check your active runtime and test dependencies. This test verifies headers in a mocked WebFlux chain; it does not verify TLS, gateways, or whether browsers enforce CORP/CSP.

## 11. Verification Outside the Test Environment

### 11.1. Observing the Final HTTP Response

```bash
# The URLs and domains below are examples to replace with your real environment.
curl -sS -D - -o /dev/null https://app.example.test/reports/annual.pdf
curl -sS -D - -o /dev/null https://app.example.test/public/info

# When permitted, compare directly with the backend.
curl -sS -D - -o /dev/null http://localhost:8080/reports/annual.pdf
```

On Windows PowerShell, use `curl.exe` and `-o NUL`. If the endpoint requires authentication, use a test account or an equivalent public endpoint; never put real cookies/tokens in shared docs or commands.

**Compare:** request method, URL, scheme, status, new header, default headers like `nosniff`, CSP, Cache-Control, HSTS if HTTPS, and proxy policies. A `GET` request can take a different code path than `HEAD`, so do not use `curl -I` alone to infer behavior for every response.

### 11.2. Verifying Browser Enforcement

- In **DevTools → Network**, select a resource under `/reports/**` and read `Cross-Origin-Resource-Policy` in Response Headers.
- To verify CORP, attempt to embed/load the resource from a controlled test origin in a browser context that enforces CORP. Never treat `curl` as a blocking behavior test.
- For dynamic CSP, select the real HTML response, read `Content-Security-Policy`, and test allowed vs. blocked scripts/images under `img-src`/`script-src`. Watch Console to identify the directive.
- If using CSP nonces, verify **the header nonce matches the script nonce in that exact HTML response**, and that the nonce changes on a fresh HTML response load.
- When iframes are involved, ensure `X-Frame-Options` and CSP `frame-ancestors` agree; either policy can block even if the other permits.

### 11.3. Testing Across Multiple Response Types

| Scenario | What to check |
| --- | --- |
| `GET /reports/**` | Matcher writer emits CORP accurately. |
| `POST /reports/**` | GET-only writer does not emit; CSRF/auth handled separately. |
| `GET /public/**` | Does not receive CORP from the conditional writer. |
| Catalog/admin HTML | Correct CSP selected from server-side profile. |
| Spoofed Origin/Host/query | Header does not expand with unvalidated input. |
| `302`/`401`/`403` | Does the response pass through the chain/writer? Never infer only from `200`. |
| `404`/`500` | Is the error generated by app, firewall, container, or gateway? |
| HTTP vs. HTTPS | HSTS must be evaluated over valid HTTPS. |
| Cached HTML | Do CSP/nonce and content match the same request and right user/tenant? |
| Streaming/SSE | Headers written before response commit / first chunk. |
| Multiple security chains | Each URL picks the chain and writer matching its policy. |

## 12. Diagnosing Real-World Conflicts

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Header appears on every route | Added static writer directly, forgot delegating matcher. | Scope via matcher or a suitably scoped chain. |
| `/reports/**` lacks CORP | Chain mismatch, wrong method, path rewrite, unregistered writer. | Check actual URL, matcher, and chain order. |
| Per-tenant CSP is overly permissive | Allowed origins from unvalidated `Origin`/`Host`/query. | Map server-side profile to an immutable allowlist. |
| CSP nonce rotates yet script is blocked | Header and template nonces mismatch; stale cached HTML. | Generate one nonce per response, share across header/template, and tune caching. |
| Nonce never changes across requests | Nonce stored in singleton/static state. | Use `SecureRandom` to create a fresh nonce per response. |
| Browser blocks iframe despite CSP update | `X-Frame-Options: DENY` or another `frame-ancestors` remains. | Synchronize policies and check the final response. |
| Two CSP policies coexist | Custom writer and CSP DSL/proxy both emit CSP. | Identify emitters and avoid accidentally duplicating policies. |
| HSTS missing at backend | Backend sees HTTP after TLS termination. | Check public HTTPS and trusted proxy forwarding. |
| CORS still fails despite valid CSP | Invalid CORS allowlist/preflight. | Configure CORS separately; inspect `OPTIONS`/credentials. |
| POST returns `403` with valid security headers | Invalid CSRF token or authorization. | Check CSRF/session/auth separately; do not drop headers. |
| Reactive writer uses `subscribe()` and headers vanish randomly | Work runs outside pipeline before commit. | Return the publisher to the framework; never subscribe manually. |
| Headers disappear only after deploy | Gateway/CDN, container, or different Spring Security version. | Compare backend/public responses and runtime dependencies. |
| JSON API has policy while HTML does not | Writer attached to API while document loads from another URL. | Target the real HTML response and test in a browser. |

### Investigation Order

1. Identify **URL, method, status, HTTPS/HTTP, and response type**.
2. Identify which chain handles the request; inspect both the chain matcher and the writer's matcher.
3. Confirm dynamic data is produced **before the writer runs**, comes from a trusted source, and selects only approved values.
4. Check the backend response, then the public response through reverse proxy/CDN.
5. Open Network/Console to verify the browser receives and enforces the expected policy.
6. Fix the matcher, profile, policy, or forwarding/proxy per root cause; re-run both matching and non-matching tests.

## 13. Applied Practice Exercises

**Exercise A — Matcher on both path and method.** Only `GET /reports/**` receives CORP `same-origin`, while `POST /reports/**` does not from this writer. Use `DelegatingRequestMatcherHeaderWriter` (Servlet) and `ServerWebExchangeDelegatingServerHttpHeadersWriter` (Reactive), then test both methods.

**Exercise B — Actual HTML document of an SPA.** An SPA loads `/index.html`, then client-side routing switches to `/admin` and calls `/api/admin/**`. If `Permissions-Policy` is emitted only on the API, does it restrict camera access on the SPA document? **You cannot assume that**; place the policy on the real document response and verify in a browser.

**Exercise C — CDN input from a tenant.** A user sends `?cdn=https://attacker.example`. Why must this string never be concatenated into `img-src`? Because the client would control which resource origins CSP allows. The fix is authenticating the tenant, picking from server-registered CDNs, and maintaining a safe fallback.

**Exercise D — Strict policy when profile is missing.** The writer receives an unknown profile name or missing attribute. What should the outcome be? Choose a predefined safe policy—never default to `'unsafe-inline'` or allow all origins. Unit test both valid and forged profiles.

**Exercise E — Mismatched nonce.** CSP in the header has nonce A while the HTML script tag has nonce B. How will the browser react? The script will likely be blocked for mismatching. Generate one fresh nonce per **response**, used consistently in both the header and template of that response.

**Exercise F — Gateway path rewrite.** Users call `/portal/reports/annual.pdf`; the gateway forwards `/reports/annual.pdf` to the backend. Which URL should the backend matcher match? The URL the backend/framework **actually receives**, accounting properly for context paths and servlet mappings, then test the public URL too.

**Exercise G — Two writers emitting CSP.** The backend has a dynamic policy and the gateway adds a "broader" static CSP. Will the browser definitely allow additional origins from the broader CSP? No. Multiple enforcing policies can restrict content cumulatively; unify policy emission at one source instead of adding a second policy.

**Exercise H — Distinguishing browser protection from API authorization.** Does `Cross-Origin-Resource-Policy: same-origin` stop a direct HTTP client from fetching a confidential report? No. Protect it with proper authorization and session/token checks; CORP only governs certain cross-origin browser resource usages.

## 14. Production Deployment Principles

1. **Use matchers to decide scope**, and writers to decide content. Pick the right security chain before considering sub-matchers.
2. **Prefer built-in writers**: `DelegatingRequestMatcherHeaderWriter` for Servlet and `ServerWebExchangeDelegatingServerHttpHeadersWriter` for WebFlux.
3. **Trust only server-authenticated and classified data**. Never reflect `Origin`, `Host`, query params, or client headers into CSP/HSTS/CORS.
4. **Use approved values**, especially when picking per-tenant CSP origins; missing or invalid inputs must fall back safely.
5. **CSP nonces must be fresh per response** and synchronized with templates; watch HTML caching and streaming.
6. **Avoid duplicate headers and conflicting policies**: use dedicated DSLs for HSTS, CSP, and frame options where appropriate, and inspect gateways.
7. **Keep defense layers independent**: CSRF, CORS, the HTTP firewall, authentication, and sessions/cookies must never be replaced by security response headers.
8. **Test both matching and non-matching cases** on Servlet/Reactive, plus public HTTPS and browsers to prove the policy genuinely takes effect.

### References

- [Spring Security Reference — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security API — DelegatingRequestMatcherHeaderWriter (6.5)](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/header/writers/DelegatingRequestMatcherHeaderWriter.html)
- [Spring Security API — ServerWebExchangeDelegatingServerHttpHeadersWriter (6.5)](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/server/header/ServerWebExchangeDelegatingServerHttpHeadersWriter.html)
- [Spring Security API — ServerHttpHeadersWriter (6.5)](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/server/header/ServerHttpHeadersWriter.html)
- [Spring Security API — SecurityWebFiltersOrder (6.5)](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/config/web/server/SecurityWebFiltersOrder.html)
- [Spring Security API — PathPatternParserServerWebExchangeMatcher (6.5)](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/util/matcher/PathPatternParserServerWebExchangeMatcher.html)
- [Spring Security API — StaticServerHttpHeadersWriter (6.5)](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/header/StaticServerHttpHeadersWriter.html)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy)
