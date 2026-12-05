# Configuring Static Headers with the Appropriate Writer

## 1. When Should You Use a Static Header?

In the **HTTP Header Architecture** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security coordinates HTTP and browser defense layers: CSRF, CORS, security headers, Content Security Policy (CSP), HTTP Strict Transport Security (HSTS), the HTTP firewall, and session protection. One group of defenses works by having **the server send HTTP response headers**, after which **the browser reads and enforces the policies it supports**.

Many policies have a **fixed value for a group of responses**. For example, an internal admin page that never uses the camera, microphone, or geolocation can emit:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

The empty parentheses `()` in the example above represent an empty allowed-origin list for those three features. In browsers supporting the corresponding directives, the document carrying that policy cannot use those features, even if application scripts attempt to call the APIs. This does not replace browser permission prompts or server-side authorization.

This is the right scenario for a **static header writer**: the header name and value are fixed in configuration and do not need recalculation per user or per response. Across both stacks, Spring Security provides the corresponding approach:

| Stack | Static writer | Where configured | Header coordinator |
| --- | --- | --- | --- |
| Servlet / Spring MVC | `StaticHeadersWriter` | `HttpSecurity.headers(...)` | `HeaderWriterFilter` |
| Reactive / Spring WebFlux | `StaticServerHttpHeadersWriter` | `ServerHttpSecurity.headers(...)` | `HttpHeaderWriterWebFilter` |

**Desired output:** HTML responses under `/admin/**` additionally receive the application's chosen `Permissions-Policy`, while other enabled writers such as `X-Content-Type-Options: nosniff`, frame policy, cache headers, and HSTS (when HTTPS conditions are met) continue operating.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **static** headers, **request-conditional** headers, and headers requiring **dynamically generated values**.
2. Choose `StaticHeadersWriter` for Servlet, `StaticServerHttpHeadersWriter` for Reactive, and configure them on the right security chain.
3. Know when to prefer specialized writers/DSLs over a static writer.
4. Scope a writer to specific URLs using a matcher when a policy applies only to part of the application.
5. Test header values, scope of application, preservation of remaining defaults, and browser behavior.
6. Diagnose conflicts when a proxy, controller, or multiple writers emit the same header.

## 2. "Static" Describes the Value, Not Universal Safety for Every Response

A static header is a pre-declared **name–value** pair:

```text
Header-Name: fixed-value
```

It is suitable when the exact same value is right for **every response within the writer's scope**. That scope may be the entire security chain or just a group of URLs when using a matcher.

Examples:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cross-Origin-Resource-Policy: same-origin
Referrer-Policy: strict-origin-when-cross-origin
```

These three headers serve different roles:

- `Permissions-Policy` controls whether the document and related frames may use certain browser features.
- `Cross-Origin-Resource-Policy` can restrict a resource from being loaded from inappropriate cross-origin contexts.
- `Referrer-Policy` instructs the browser on how much source URL data to send in the `Referer` header.

You can emit these values with a static writer when they genuinely fit the scope. However, for headers where Spring Security already has a **dedicated builder** like `Referrer-Policy` or CSP, prefer the framework DSL to reduce conflict risk and express intent more clearly.

### 2.1. Writer Selection Workflow

```mermaid
flowchart TD
    A[Need to add or replace an HTTP response header] --> B{Is there a suitable dedicated DSL / writer?}
    B -->|Yes| C[Use the dedicated configuration]
    B -->|No| D{Is the value fixed within the target scope?}
    D -->|No| E[Design a dynamic writer or separate mechanism]
    D -->|Yes| F{Does only a subset of requests need the header?}
    F -->|Yes| G[Static writer + matcher]
    F -->|No| H[Static writer in the matching chain]
    C --> I[Test the header and defaults]
    E --> I
    G --> I
    H --> I
    I --> J[Verify live response and browser behavior]
```

**A simple rule:** the fact that `StaticHeadersWriter` can emit any arbitrary string **does not mean** you should use it to replace all built-in mechanisms.

| Requirement | Recommendation | Rationale |
| --- | --- | --- |
| Fixed-value header without a convenient DSL in the active version | Static writer | Clear name and value configuration, easy to test. |
| `X-Frame-Options` | `frameOptions(...)` | Avoids adding a static writer conflicting with the default writer. |
| HSTS | Dedicated HSTS builder | HTTPS conditions, `max-age`, and subdomain scope must be managed properly. |
| Static CSP for a page | Prefer `contentSecurityPolicy(...)` | Avoids duplicate policies and makes enforce/report-only mode explicit. |
| CSP with a distinct nonce per response | Secure nonce generation per request/template | Value is no longer static; a fixed nonce defeats the purpose of nonces. |
| Origin/credential-based CORS | Spring Security/Web CORS config | CORS involves preflight requests and credential semantics; never blindly emit `*`. |
| `Set-Cookie` holding session/tokens | Cookie/session management | Cookies and tokens require specific values, flags, and lifecycles. |
| `Cache-Control` for sensitive HTML vs. fingerprinted assets | Response-type caching config | Cannot force a single static cache policy on all content. |
| `Content-Type` | Handler/content negotiation/static resource config | MIME types depend on content and must not be hardcoded for every response. |

### 2.2. Do Not Use a Static Writer to Fake Flexibility

Flawed design example:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

This combination is invalid for a credentialed CORS response accepted by browsers. A static writer does not replace preflight handling or origin allowlists. When multiple origins and credentials are involved, use the framework's CORS mechanism.

Another example: sending the exact same CSP nonce across multiple responses:

```http
Content-Security-Policy: script-src 'nonce-fixed-secret'
```

This is not a secure nonce implementation. **A CSP nonce must be randomly generated, unpredictable, and fresh for every HTML response that needs it**, and attached properly to the corresponding `<script>` tags. If a page only needs a static CSP policy without nonces, configure it with the dedicated CSP builder and test resource origins.

## 3. How Does a Static Writer Reach the Response?

A static writer **does not run just because it was instantiated with `new`**. It must be registered into the security chain managing the request.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Security chain
    participant W as Static header writer
    participant H as Handler
    B->>S: GET /admin/dashboard
    Note over S: Request matches chain
    S->>H: Continue processing
    Note over S,W: Writer coordinated before commit
    S->>W: Write fixed header
    W-->>S: Permissions-Policy set
    H-->>S: Response
    S-->>B: Response containing security headers
    Note over B: Browser enforces supported policies
```

The diagram only describes responsibilities. On Servlet, `HeaderWriterFilter` coordinates calling `HeaderWriter`s; on Reactive, `HttpHeaderWriterWebFilter` coordinates `ServerHttpHeadersWriter`s according to the response lifecycle. Exact execution timing can depend on stack and version, but **headers must be written before the response commits**.

If another Servlet filter simply calls `response.setHeader(...)` after `chain.doFilter(...)`, the handler may already have flushed/redirected/committed earlier. If WebFlux writes headers in `doFinally(...)` after the stream ends, that can also be too late. Integrating static writers through Spring Security leverages the framework's header-writing lifecycle.

### Conditions for the Header to Appear

- The request must be processed by the **security chain** containing that writer.
- The writer only writes if the corresponding **matcher** allows it, when a matcher is used.
- The response must still be within the framework-managed header-writing lifecycle.
- No controller, proxy/CDN, or other writer deletes/overwrites the header afterward.
- The browser must support the header/directive for the policy to take effect.

`permitAll()` only decides access authorization while keeping the request in the chain. Bypassing the security chain on Servlet or serving resources directly from a CDN can prevent Spring Security's headers from appearing.

## 4. Servlet: `StaticHeadersWriter`

Core Servlet interface:

```java
package org.springframework.security.web.header;

public interface HeaderWriter {
    void writeHeaders(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response
    );
}
```

This is the reference signature for Spring Security 6.x using Jakarta Servlet. Spring Security 5.x typically uses `javax.servlet.*`. `StaticHeadersWriter` is a built-in implementation in the `org.springframework.security.web.header.writers` package.

### 4.1. Configuring a Static Header in an Existing Chain

Example where admin pages always deny camera, microphone, and geolocation:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
public class ServletStaticHeadersConfig {

    private static final String PERMISSIONS =
        "camera=(), microphone=(), geolocation=()";

    @Bean
    SecurityFilterChain webSecurityChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/admin/**").authenticated()
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated()
        );

        http.headers(headers -> headers
            .addHeaderWriter(new StaticHeadersWriter(
                "Permissions-Policy", PERMISSIONS))
        );

        return http.build();
    }
}
```

**Watch the scope:** because the writer has no matcher yet, `Permissions-Policy` in the example above applies to **all responses passing through the chain**, including `/public/**`. Even though public paths are `permitAll`, they still traverse the chain. Only configure it this way if the policy genuinely suits every page in the chain.

Do not use this illustrative config to replace a production `SecurityFilterChain` that already has authentication, CSRF, CORS, sessions, and custom matcher order. **Add only the `.headers(...)` section** to the existing chain. A header writer only manages headers; it does not replace authentication or CSRF filters.

### 4.2. Separating Adding a Header from Replacing a Default Header

The snippet above **adds** `Permissions-Policy`. Enabled default writers such as `ContentTypeOptionsHeaderWriter` and `FrameOptionsHeaderWriter` remain managed by Spring Security; `addHeaderWriter(...)` does not automatically drop default writers.

Do not confuse this with configurations like:

```java
// DO NOT use just to add one new header.
http.headers(headers -> headers.disable());
```

Disabling all headers is a broad change. If you only need to change `X-Frame-Options: DENY` to `SAMEORIGIN`, use:

```java
http.headers(headers -> headers
    .frameOptions(frame -> frame.sameOrigin()));
```

Similarly, if you need a specific HSTS max-age or page CSP, prefer the dedicated DSL so two writers do not emit the same header.

### 4.3. Applying a Static Header Only to `/admin/**`

If the `Permissions-Policy` above only belongs on **HTML documents in the admin area**, a matcher limits where the writer runs. On Spring Security 6.x versions still supporting `AntPathRequestMatcher`:

```java
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.header.writers.DelegatingRequestMatcherHeaderWriter;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

// Snippet inside the HttpSecurity configuration method:
HeaderWriter restrictedPolicy = new StaticHeadersWriter(
    "Permissions-Policy",
    "camera=(), microphone=(), geolocation=()"
);

http.headers(headers -> headers
    .addHeaderWriter(new DelegatingRequestMatcherHeaderWriter(
        new AntPathRequestMatcher("/admin/**"),
        restrictedPolicy))
);
```

`DelegatingRequestMatcherHeaderWriter` invokes the delegated writer only if the `RequestMatcher` matches the request. `AntPathRequestMatcher` is deprecated in some newer Spring Security releases; new projects should check `PathPatternRequestMatcher` or the matcher appropriate for their version. Never copy imports from another version without verifying dependencies.

**Important limitation:** browsers enforce `Permissions-Policy` primarily in the context of the **document** receiving the policy. If the admin UI loads at `/index.html` and JavaScript subsequently calls `/admin/api/**`, emitting the policy only on API responses does not automatically apply the desired policy to the `/index.html` document. The matcher must target **the URL of the document loaded by the browser**, even after proxy URL rewrites. This is why browser testing is essential rather than relying solely on an API endpoint check.

### 4.4. When Only One Group of Responses Needs `Cross-Origin-Resource-Policy`

Another example is allowing sensitive resources under `/reports/**` to be loaded only in same-origin contexts:

```java
HeaderWriter reportPolicy = new StaticHeadersWriter(
    "Cross-Origin-Resource-Policy", "same-origin"
);

http.headers(headers -> headers
    .addHeaderWriter(new DelegatingRequestMatcherHeaderWriter(
        new AntPathRequestMatcher("/reports/**"),
        reportPolicy))
);
```

This policy affects cross-origin resource loading scenarios where browsers support CORP; it does not replace CORS or authorization. Apply it only when report resources truly do not need third-party embedding or sharing. Placing it on public images or fonts can break CDN/cross-origin integrations.

## 5. Reactive: `StaticServerHttpHeadersWriter`

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, `HttpHeaderWriterWebFilter`, and the contract:

```java
package org.springframework.security.web.server.header;

import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public interface ServerHttpHeadersWriter {
    Mono<Void> writeHttpHeaders(ServerWebExchange exchange);
}
```

The writer receives a `ServerWebExchange` instead of `HttpServletRequest`/`HttpServletResponse`. `Mono<Void>` represents the header-writing task as a publisher coordinated by the framework within the response lifecycle. Reactive apps cannot directly use Servlet's `StaticHeadersWriter` because the two interfaces have different signatures.

### 5.1. Adding a Static Header on WebFlux

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveStaticHeadersConfig {

    private static final String PERMISSIONS =
        "camera=(), microphone=(), geolocation=()";

    @Bean
    SecurityWebFilterChain webFluxSecurityChain(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers("/admin/**").authenticated()
            .pathMatchers("/public/**").permitAll()
            .anyExchange().authenticated()
        );

        http.headers(headers -> headers
            .addHeaderWriter(new StaticServerHttpHeadersWriter(
                "Permissions-Policy", PERMISSIONS))
        );

        return http.build();
    }
}
```

`StaticServerHttpHeadersWriter` serves the equivalent role of the Servlet static writer. Without its own matcher, the writer applies to every request in the Reactive security chain. The policy is written to `ServerHttpResponse` when the framework processes a request, not to a shared response at application startup.

If the system already has a `SecurityWebFilterChain` with routes, authorization, CSRF/CORS, or custom login rules, add the writer to the **existing chain** rather than creating a competing chain.

### 5.2. Applying Only to Specific Paths via `ServerWebExchangeMatcher`

A clean way to separate the condition from the write action is an adapter:

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class MatchedServerHeadersWriter implements ServerHttpHeadersWriter {
    private final ServerWebExchangeMatcher matcher;
    private final ServerHttpHeadersWriter delegate;

    public MatchedServerHeadersWriter(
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

For a non-matching request, the adapter returns `Mono.empty()` without adding that header. Never manually call `subscribe()` inside a writer: it detaches the action from the pipeline and can cause headers to be written too late.

Registering the adapter in `ServerHttpSecurity`:

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

// Snippet inserted inside the method configuring ServerHttpSecurity:
ServerHttpHeadersWriter policyForAdmin = new MatchedServerHeadersWriter(
    new PathPatternParserServerWebExchangeMatcher("/admin/**"),
    new StaticServerHttpHeadersWriter(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()")
);

http.headers(headers -> headers.addHeaderWriter(policyForAdmin));
```

This is a **code snippet to place inside a configuration method**, not a standalone compilable Java class. The pattern must match the request WebFlux actually sees, especially if a gateway rewrites paths. If the entire security chain does not match the request, the writer is never called either. When your version provides a built-in specialized writer/matcher meeting the same requirement, prefer that API over the illustrative adapter.

### 5.3. Why Not Set Headers in `doFinally`?

```java
// ANTI-PATTERN: response may already be committed when this callback runs.
return chain.filter(exchange)
    .doFinally(signal -> exchange.getResponse().getHeaders()
        .set("Permissions-Policy", "camera=()"));
```

With streams or already-committed responses, edits inside `doFinally` may never reach the client. `HttpHeaderWriterWebFilter` ties header writing to the response lifecycle to avoid this common mistake. When writing a custom WebFilter, understand `ServerHttpResponse.beforeCommit(...)`; normally configuring via `ServerHttpSecurity.headers(...)` is simpler.

## 6. How to Test a Single Writer

Before testing the full security chain, you can unit test a static writer to verify the header name/value.

### 6.1. Servlet Unit Test with `MockHttpServletResponse`

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ServletStaticHeadersWriterTest {

    @Test
    void addsPermissionsPolicy() {
        HeaderWriter writer = new StaticHeadersWriter(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()");

        MockHttpServletRequest request = new MockHttpServletRequest();
        MockHttpServletResponse response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertEquals("camera=(), microphone=(), geolocation=()",
            response.getHeader("Permissions-Policy"));
    }
}
```

`MockHttpServletRequest` and `MockHttpServletResponse` belong to `spring-test`. This test checks the writer, **without proving** that the security chain, matcher, or proxy calls the writer in the right place.

### 6.2. Reactive Unit Test with `MockServerWebExchange`

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReactiveStaticHeadersWriterTest {

    @Test
    void addsPermissionsPolicy() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/admin/dashboard").build());

        ServerHttpHeadersWriter writer = new StaticServerHttpHeadersWriter(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()");

        StepVerifier.create(writer.writeHttpHeaders(exchange))
            .verifyComplete();

        assertEquals("camera=(), microphone=(), geolocation=()",
            exchange.getResponse().getHeaders()
                .getFirst("Permissions-Policy"));
    }
}
```

`StepVerifier` belongs to `reactor-test`. This test confirms the publisher completes and the mock response carries the header, without simulating TLS/gateways or browser behavior.

### 6.3. Unit Test for the Reactive Matcher Adapter

Assuming `MatchedServerHeadersWriter` was built in section 5:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class MatchedHeadersWriterTest {

    @Test
    void writesOnlyForAdminPath() {
        ServerHttpHeadersWriter writer = new MatchedServerHeadersWriter(
            new PathPatternParserServerWebExchangeMatcher("/admin/**"),
            new StaticServerHttpHeadersWriter(
                "Permissions-Policy", "camera=()"));

        var admin = MockServerWebExchange.from(
            MockServerHttpRequest.get("/admin/home").build());
        var publicPage = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/home").build());

        StepVerifier.create(writer.writeHttpHeaders(admin)).verifyComplete();
        StepVerifier.create(writer.writeHttpHeaders(publicPage)).verifyComplete();

        assertEquals("camera=()",
            admin.getResponse().getHeaders().getFirst("Permissions-Policy"));
        assertNull(publicPage.getResponse().getHeaders()
            .getFirst("Permissions-Policy"));
    }
}
```

Testing both **allowed paths** and **disallowed paths** is crucial. A misconfigured matcher can leak extra headers onto third-party integrated pages even though a "header is present" test passes.

## 7. Testing on the Full Servlet/Reactive Security Chain

A passing unit test on a single writer does not prove it is registered or runs on the intended endpoints. You need integration tests through the security chain.

### 7.1. Sample Routes for Servlet

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AdminDocumentController {

    @GetMapping("/admin/dashboard")
    String dashboard() {
        return "Test admin page";
    }

    @GetMapping("/public/info")
    String publicInfo() {
        return "Public information";
    }
}
```

In a real app, HTML pages may be rendered by templates; the endpoints above help test routing/filtering. If `Permissions-Policy` is only needed for HTML documents, add appropriate response/document checks in your design or make sure the matcher targets the exact HTML URL; a plain text API does not automatically govern permissions of another document.

### 7.2. MockMvc: New Header and Defaults Coexist

The example below assumes the Servlet app uses the configuration **without a separate static-writer matcher** from section 4.1. `spring-security-test` provides mock authentication:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletStaticHeaderIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    @WithMockUser
    void adminResponseKeepsDefaultsAndAddsPolicy() throws Exception {
        mvc.perform(get("/admin/dashboard").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string("Permissions-Policy",
                "camera=(), microphone=(), geolocation=()"))
            .andExpect(header().string("X-Content-Type-Options", "nosniff"))
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string("Strict-Transport-Security",
                containsString("max-age=")));
    }
}
```

This assumes `nosniff`, frame options, and HSTS have not been customized by the app. If the real security chain differs, update expected values per your chosen **security contract**. `secure(true)` simulates an HTTPS request in MockMvc without verifying real certificates/TLS. Test packages in newer Spring Boot versions may differ; verify against your actual version.

With the `/admin/**` matcher configuration from section 4.3, add a test for `/public/info`:

```java
@Test
void publicPathDoesNotReceiveAdminOnlyPolicy() throws Exception {
    mvc.perform(get("/public/info"))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist("Permissions-Policy"))
        .andExpect(header().string("X-Content-Type-Options", "nosniff"));
}
```

This is an **extension of the test class**, assuming the matcher-scoped writer is configured and test matchers are imported as above. If a gateway injects `Permissions-Policy` on all public responses, backend tests may pass while final headers from the gateway differ; inspect in the deployed environment.

### 7.3. WebTestClient: Verifying the Reactive Chain

In WebFlux, use `WebTestClient` on an endpoint passing through `SecurityWebFilterChain`. Assuming `/admin/dashboard` returns `200`, `spring-security-test` provides `@WithMockUser`, and the writer is added to the chain:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveStaticHeaderIntegrationTest {

    @Autowired WebTestClient client;

    @Test
    @WithMockUser
    void adminResponseContainsPolicyAndNosniff() {
        client.get().uri("/admin/dashboard").exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Permissions-Policy",
                "camera=(), microphone=(), geolocation=()")
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }
}
```

To test the Reactive matcher from section 5.2, add a test for `/public/info` asserting `Permissions-Policy` is **absent** unless supplied elsewhere. For HSTS, test a request recognized as HTTPS or a real HTTPS deployment, since mocked HTTP `WebTestClient` requests may not emit HSTS.

## 8. Verification on HTTP Responses and Browsers

### 8.1. Inspecting External Responses

```bash
curl -sS -D - -o /dev/null https://app.example.test/admin/dashboard
curl -sS -D - -o /dev/null https://app.example.test/public/info
```

With Windows PowerShell, use `curl.exe` and `-o NUL`. If the endpoint requires login, test using a valid test session or pick a public endpoint sharing the same policy to observe. Never put real cookies/tokens in shared docs or commands. When unauthenticated, the server may return `302`/`401`; that response is still useful for checking writers, but distinguish the login page's policy from the actual admin document.

Use `curl -i` or `curl -D -` to inspect final header names and values. Do not use `curl -I`/`HEAD` to make absolute conclusions about `GET` if a proxy/controller treats the two methods differently.

### 8.2. Inspecting in the Browser

Open **Developer Tools → Network**, reload the document under `/admin/**`, and select the HTML response. Check `Permissions-Policy` in **Response Headers**. In the **Console** tab, test the relevant feature in an allowed environment; supporting browsers may report that camera/microphone/geolocation are blocked by document policy.

**Verify the actual document:** if the frontend is an SPA that always loads HTML at `/index.html` while `/admin/**` calls only return JSON, policies on JSON APIs do not change the policy on `/index.html`. Locate the exact response owning the document before configuring the matcher.

For `Cross-Origin-Resource-Policy`, test resources loaded by a cross-origin page when required by design; if the browser blocks a valid image, font, or file, inspect the **resource response** headers and related CORS/CORP settings. `curl` only verifies what the server sends and cannot replace browser testing.

### 8.3. Responses to Test

| Scenario | What to verify |
| --- | --- |
| `200` HTML document | New header has exact name/value; other defaults remain. |
| `302` redirect or `401` unauthenticated | Headers on both redirect response and target response; which chain produced each. |
| `403` from authorization or CSRF | Whether writers execute on security-chain errors. |
| `404`/`500` | Whether response comes from app, container, or proxy; whether it runs through the right chain. |
| HTTP vs. HTTPS | HSTS appropriate on HTTPS; do not mistake missing HSTS on HTTP for a static writer bug. |
| Static assets or CDN responses | Whether app or CDN emits headers; avoid mis-scoped values. |
| Streaming/SSE | Headers must reach the client before the first chunk/event. |
| Multiple security chains | Each URL handled by the right chain and scoped writer. |

## 9. Avoiding Duplicate Writers and Policy Conflicts

A static writer is very easy to use, yet precisely because it writes a fixed string, it can easily collide with default writers or other HTTP layers.

```mermaid
flowchart LR
    A[Spring Security defaults] --> D[Backend response]
    B[Application static writer] --> D
    C[Controller / custom filter] --> D
    D --> E[Proxy / CDN]
    F[Policy at proxy] --> E
    E --> G[Headers received by browser]
```

### 9.1. Do Not Use a Static Writer to Change a Header That Already Has a Dedicated Writer

Error-prone example:

```java
// ANTI-PATTERN: adding a writer with the same name as a default writer.
http.headers(headers -> headers
    .addHeaderWriter(new StaticHeadersWriter(
        "X-Frame-Options", "SAMEORIGIN")));
```

If the framework already has `FrameOptionsHeaderWriter` emitting `DENY`, the outcome can depend on write order or emit multiple values. To change the policy, use the DSL:

```java
http.headers(headers -> headers
    .frameOptions(frame -> frame.sameOrigin()));
```

If the app also emits `Content-Security-Policy: frame-ancestors 'none'`, the browser can still block the iframe even after `X-Frame-Options` is `SAMEORIGIN`. Design both policies consistently. Never use a second static writer to try to "override" an already-enforced CSP; browsers can enforce multiple CSPs simultaneously.

### 9.2. `setHeader`, `addHeader`, and Duplicate Values

In Servlet, `setHeader(name, value)` replaces existing values for a header name, whereas `addHeader(name, value)` appends a value. In Reactive, `HttpHeaders.set(...)` and `add(...)` behave similarly. However, **you should never rely on ordering multiple writers to achieve a security policy**: containers, proxies, and browsers can handle repeated headers differently depending on header semantics.

For instance, if a proxy adds `Permissions-Policy: camera=(self)` while the backend already emits `camera=()`, the browser may receive conflicting policies with unintended effects. The fix is establishing **one responsible layer** for the policy or a clear merging convention, then verifying the public response.

### 9.3. A Static Value Is Not Immutable Over Deployment Time

A policy may be static **within a single deployment version** yet change as application requirements evolve. For instance, an internal meeting tool gains video support; leaving `Permissions-Policy: camera=()` on the meeting tool's document will break the new feature in supporting browsers. Update policies, tests, and deployment docs alongside the new feature.

Keep policies in an easy-to-find location, name constants meaningfully, and avoid duplicating string literals across controllers, security configs, and gateways.

## 10. Interactions with CSRF, CORS, HSTS, Sessions, and the Firewall

A static header writer solves **emitting a header**. It does not handle other defense mechanisms.

| Mechanism | Related components/policies | Watch out when investigating |
| --- | --- | --- |
| CORS | CORS configuration, `OPTIONS` preflight, and `Access-Control-*` | Never use a static `Access-Control-Allow-Origin` writer arbitrarily when credentials are involved. |
| CSRF | `CsrfFilter`/`CsrfWebFilter` and tokens | A POST missing a token still returns `403` despite full security headers. |
| HSTS | Dedicated HSTS writer/DSL and HTTPS | Header requires secure flag, accurate `max-age`, and proper subdomain scope. |
| CSP | CSP writer/DSL, nonces/hashes, and resource origins | Static CSP fits some pages; script nonces must rotate on every response. |
| Session/cookie | `Set-Cookie`, `Secure`, `HttpOnly`, `SameSite`, and session management | Cookies have their own lifecycle; never issue session tokens via a static writer. |
| HTTP firewall | Request validation and filter chain traversal | Requests rejected early may not receive headers from normal writers. |
| Authentication/authorization | Security filters and access rules | Header presence does not prove the user is authorized to access the page. |
| Caching | `Cache-Control`, `Pragma`, `Expires` | Do not apply one static cache policy to both personal data and public assets if goals differ. |

**CORS example:** a frontend at `https://frontend.example.test` calls a cookie-authenticated API at `https://api.example.test`. If the server emits `Access-Control-Allow-Origin: *` via a static writer alongside `Access-Control-Allow-Credentials: true`, browsers reject that credentialed CORS configuration. Configure origin allowlists, methods, headers, and preflight handling via the standard CORS mechanism.

**CSRF example:** a form POST missing a CSRF token returns `403`. If `Permissions-Policy` is still present in the response, the static writer is working, and it is unrelated to the POST rejection. Check CSRF/session rather than editing `Permissions-Policy`.

## 11. Troubleshooting in Practice

| Symptom | Likely causes to check | Resolution |
| --- | --- | --- |
| Instantiated `new StaticHeadersWriter(...)` but response lacks header | Not registered via `addHeaderWriter(...)` or chain does not match | Register in the chain handling the URL; verify with MockMvc. |
| Writer runs on all URLs when only `/admin/**` was intended | Missing matcher or overly broad chain scope | Use `DelegatingRequestMatcherHeaderWriter` or appropriate chain/path matching. |
| WebFlux writer header never appears | Used Servlet class by mistake, or not added to `ServerHttpSecurity.headers(...)` | Use `StaticServerHttpHeadersWriter` and check `SecurityWebFilterChain`. |
| Header appears on API but HTML document features remain unrestricted | Writer applies to JSON API instead of the document response | Move matcher to the document URL and test in a browser. |
| `X-Frame-Options` has two values | Static writer duplicates default writer, or proxy adds one | Use `frameOptions(...)` DSL; trace header emitters. |
| Multiple `Content-Security-Policy` headers keep scripts blocked | Both backend and proxy enforce CSP | Design one consistent policy; remember multiple CSPs apply cumulatively. |
| Default `nosniff`/HSTS vanished after adding header | Accidentally disabled `headers(...)` or matched a different chain | Keep default writers, only add the new writer, and run regression tests. |
| HSTS missing on HTTP backend | Request not recognized as secure; TLS terminates at gateway | Check public HTTPS, trusted forwarding, and where HSTS is emitted. |
| Browser reports camera error even after user granted permission | `Permissions-Policy: camera=()` is still blocking the document | Re-evaluate feature requirements and policy scope. |
| Static CORP breaks partner-embedded resources | `same-origin` applied too broadly | Scope matcher strictly to resources needing restriction. |
| Local and production responses differ | Proxy/CDN overwrites, different deployed version, different chain route | Compare backend and public responses; inspect runtime dependencies. |
| Handler flushed/streamed before custom filter wrote header | Header written too late | Use a security-chain header writer or properly timed `beforeCommit`. |
| Gateway error responses lack headers | Gateway generated the error without hitting backend | Configure security headers at the gateway layer if required. |

Helpful investigation order: **request URL/method/scheme → matching chain → registered writer → matcher → backend response → proxy/CDN response → browser Network/Console**. Each step rules out a distinct class of root causes.

## 12. Comprehensive Practice Scenarios

### Scenario A: Restricting Browser API Permissions on Admin Documents

Requirement: admin HTML pages must not use camera, microphone, or geolocation; video meeting pages at `/meeting/**` must retain functionality by design.

- Use a static writer with `camera=(), microphone=(), geolocation=()`.
- Attach a matcher targeting admin **document URLs**.
- Verify admin documents carry the header while meeting documents do not receive this policy from the writer.
- Test in browsers supporting `Permissions-Policy` and confirm meeting features remain intact.

**Key takeaway:** only responses matched by the writer differ; a JSON API under `/admin` does not control permissions of a document loaded from a different URL.

### Scenario B: Public API Needing Credentialed CORS

Requirement: multiple legitimate frontends access a cookie-based API. The team plans to emit `Access-Control-Allow-Origin: *` using a static writer.

**Analysis:** unsuitable. When credentials are used, a wildcard origin cannot satisfy CORS and preflight rules; configure CORS with an origin allowlist and align cookie/session policies. A static writer cannot validate allowed `Origin` values.

### Scenario C: Ops Team Wants to Add HSTS via Static Writer

Someone proposes:

```java
new StaticHeadersWriter(
    "Strict-Transport-Security",
    "max-age=31536000; includeSubDomains")
```

**Analysis:** prefer the HSTS writer/DSL because HTTPS conditions and subdomain scope need proper management. If emitting HSTS at the gateway, verify valid public HTTPS and maintain a single policy source. Never send static HSTS on plain HTTP responses just to make the "header list look complete."

### Scenario D: A Fixed Policy Can Still Have the Wrong Scope

`Cross-Origin-Resource-Policy: same-origin` is applied to every route. A public image library served via a cross-origin CDN starts failing.

**Analysis:** the static value is not syntactically wrong; **its scope is wrong**. Restrict the writer to paths of resources that genuinely need protection, or design origin/caching separately.

### Scenario E: New Writer Works, Default Disappears

After adding `Permissions-Policy`, `X-Content-Type-Options: nosniff` vanishes.

**Analysis:** inspect chains/matchers and check whether `headers.disable()` or a defaults-disabling strategy was used. Normal `addHeaderWriter(...)` does not turn off all defaults. Write tests asserting both the new header and the preserved policies.

### Scenario F: React SPA and Document URLs

The app serves only one document at `/index.html`, and all admin pages are client-side routes under `/admin/dashboard`. A static writer matches `/api/admin/**`, yet the browser still lets the page use geolocation.

**Analysis:** `Permissions-Policy` must be emitted on the HTTP response of the **actual loaded document**, which may be `/index.html`. Client-side routes and API URLs are not necessarily document requests. Check DevTools Network to locate the true HTML document request.

## 13. Checklist Before Finalizing Configuration

1. **Identify the header and goal:** which behavior to block, which browsers enforce it, and which paths/documents/resources need the policy.
2. **Pick the stack-appropriate writer:** `StaticHeadersWriter` for Servlet; `StaticServerHttpHeadersWriter` for WebFlux.
3. **Prefer specialized APIs when available:** `frameOptions`, HSTS, CSP, referrer policy, and CORS have dedicated semantics.
4. **Confirm static nature:** the value needs no per-response nonce, dynamic origin, token/session, or per-user data.
5. **Limit scope:** if applying to part of the app, use a matcher matching the URL the server sees and the response the browser consumes.
6. **Preserve security defaults:** add the writer to the existing chain without disabling the headers group; avoid duplicate writers.
7. **Test across three layers:** unit test the writer, integration test the Servlet/WebFlux chain, and check public HTTPS and browsers.
8. **Test non-matching paths too:** verify the policy does not leak onto pages needing cameras/iframes/CDNs/cross-origin access.
9. **Review other protection layers:** CSRF, CORS, sessions/cookies, the firewall, and authorization must each be configured for their own responsibilities.

### References

- [Spring Security Reference — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security API — StaticHeadersWriter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/header/writers/StaticHeadersWriter.html)
- [Spring Security API — StaticServerHttpHeadersWriter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/header/StaticServerHttpHeadersWriter.html)
- [Spring Security API — DelegatingRequestMatcherHeaderWriter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/header/writers/DelegatingRequestMatcherHeaderWriter.html)
- [Spring Framework Reference — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html)
- [MDN — Permissions-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy)
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
