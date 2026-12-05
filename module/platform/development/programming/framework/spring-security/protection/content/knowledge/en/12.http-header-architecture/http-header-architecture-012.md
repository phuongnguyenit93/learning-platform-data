# Distinguishing Having a Writer Configured from Actually Having the Header on the Wire

## 1. The Problem: Seeing Configuration Code Is Not Proof the Client Receives the Header

In the **HTTP Header Architecture** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security supports HTTP and browser defense across multiple mechanisms: CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection. Part of this is implemented via **security response headers** sent by the application or infrastructure for the browser to interpret.

Suppose a project has this Java snippet:

```java
http.headers(headers -> headers
    .addHeaderWriter(new StaticHeadersWriter(
        "X-Header-Lab", "configured")));
```

The development team opens the file, sees the writer has been added, and concludes `X-Header-Lab` definitely appears on every HTTP response. That conclusion is **unproven**. Several possibilities exist:

- The code sits inside a `SecurityFilterChain` that **does not match** the request being tested.
- A different configuration is loaded in production; the sample configuration bean is inactive.
- The header writer is conditional, and the request **does not meet the condition**.
- A controller/filter returned the response via a special path, or the request was rejected before the security chain.
- The response already committed before a late-running custom header operation ran.
- A controller, another writer, the container, or a proxy **replaced, deleted, or appended values** afterward.
- A CDN returned a cached response without any request reaching the newly updated backend.
- The HTTP client or browser is inspecting a **different response** (redirect target, another resource, different-origin request) from the configured one.

We must distinguish **four statements**:

1. "The source code instantiates a writer."
2. "The running security chain has the writer registered."
3. "The writer wrote a value to the response object before commit."
4. "The HTTP client received the header with the expected value in the actual response."

Only statement **4** is direct evidence of the header **being observed at the client**. If you also require "the browser enforced the security policy," you must additionally test CSP, HSTS, CORS, cookies, or corresponding policy behavior.

### Learning Objectives

After this lesson, you will be able to:

- Describe the **checkpoints** from Java configuration to the response received by the client.
- Verify the exact chain, matcher, and writer-specific conditions on both Servlet and Reactive/WebFlux.
- Explain why `HstsHeaderWriter` does not necessarily emit headers over HTTP, and why CSP does not appear automatically unless declared.
- Distinguish a header being **present in mocks**, **present on the backend**, **present behind a gateway/CDN**, and **enforced by the browser**.
- Build unit tests, MockMvc/WebTestClient integration tests, and public HTTPS measurements to avoid false conclusions.
- Diagnose success responses, redirects, auth/CSRF errors, container/proxy errors, streaming, and caching.

## 2. The Chain of Evidence: Configuration → Filter Chain → Commit → Client

An HTTP security header may have to pass multiple checkpoints:

```mermaid
flowchart TD
    A[Code declares HeaderWriter / ServerHttpHeadersWriter] --> B{Bean / Security chain loaded?}
    B -->|No| F1[Exists only in source code]
    B -->|Yes| C{Request matches security chain?}
    C -->|No| F2[Chain's writers do not run]
    C -->|Yes| D{Writer or matcher conditions met?}
    D -->|No| F3[Writer skipped or intentionally omitted header]
    D -->|Yes| E{Header written before commit?}
    E -->|No| F4[Client may not receive the change]
    E -->|Yes| G[Backend response has header]
    G --> H{Gateway / CDN / cache preserves value?}
    H -->|No| F5[Public response differs from backend]
    H -->|Yes| I[HTTP client receives header]
    I --> J{Browser enforces supported policy?}
    J -->|No| F6[Header present but produces no expected behavior]
    J -->|Yes| K[Browser policy works]
```

Use this model to ask precise questions. For example, when `Strict-Transport-Security` is absent on HTTP localhost, the request may fail the HSTS writer's **secure** condition (checkpoint D), rather than Spring Security "not loading the configuration" (checkpoint B).

### 2.1. Levels of Evidence and Valid Conclusions

| Observed evidence | What does it prove? | What does it **not** yet prove? |
| --- | --- | --- |
| `http.headers(...)` config snippet in repository | Intent to add a writer. | Whether that bean runs at runtime, on the right chain, and for the right URL. |
| `SecurityFilterChain` bean exists in test context | Chain config is built in tests. | Whether a specific request matches the chain and runs the writer. |
| Unit test calls `writer.writeHeaders(...)` | Writer can set the header on a mock response when invoked. | Whether Spring Security automatically calls the writer on real HTTP requests. |
| MockMvc/WebTestClient observes header | Header passes through the app in the integration test environment. | Whether gateway, CDN, and public HTTPS preserve the header. |
| HTTP client calling backend directly sees header | Backend response carries the header on the measured endpoint. | Whether public Internet/client responses carry the same value. |
| `curl -D -` on public URL sees header | HTTP client sees the response header parsed from the connection. | Whether browsers support/enforce the policy, or whether other URLs match. |
| DevTools Network shows header | Browser received the policy on the selected response. | Whether the policy enforces as intended or conflicts with another header. |
| DevTools Console + matching behavioral tests | Evidence the browser enforced certain policies. | That other browsers/versions or all page-load scenarios behave identically. |

The phrase **"on the wire"** in this lesson should be understood as **the header present in the HTTP response the client actually receives**. Over HTTPS, wire bytes are encrypted; in HTTP/2 and HTTP/3, headers also undergo HPACK or QPACK framing/compression. Tools like `curl -D -` display **HTTP headers decoded/parsed by the client**, not a raw byte-for-byte dump of TLS packets. Byte-level inspection requires dedicated protocol tooling and capture access, which is unnecessary for most security-header verification.

## 3. A Configured Security Chain Does Not Match Every Request

In Spring Security Servlet, `FilterChainProxy` selects one matching `SecurityFilterChain`. Reactive/WebFlux works analogously with `WebFilterChainProxy` and `SecurityWebFilterChain`. When an app has multiple chains, a request is handled only by the selected matching chain, not an aggregate of writers from all chains.

Logical example:

```text
/api/**  --> Chain API: token authentication, headers for API
/**      --> Chain WEB: session, headers for HTML
```

If you add a CSP writer to the WEB chain, testing `GET /api/orders` and not seeing CSP **does not prove the WEB writer is broken**. The API request likely belongs to the API chain.

### 3.1. `permitAll` Is Still Inside the Chain

Servlet example:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/health").permitAll()
    .anyRequest().authenticated());
```

`/health` still goes through the security chain if its URL matches the chain, even though the endpoint requires no login. It can receive both default and custom security headers.

This **differs** from a request bypassing the Spring Security chain altogether, for example:

- Static resources served entirely by NGINX/CDN without hitting the backend.
- A URL excluded from the Spring Security filter chain on Servlet via the appropriate mechanism.
- An app with multiple chains where none matches the request.
- Requests rejected by the HTTP server/container before reaching Spring Security.

**Never use a missing header on a CDN-hosted asset to conclude that the backend Spring Security writer is misconfigured.**

### 3.2. A Writer's Matcher Is a Separate Decision Layer

Even when the security chain matches, a writer may apply only to a single route:

```java
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.header.writers.DelegatingRequestMatcherHeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

// Insert into the HttpSecurity configuration of the active chain:
HeaderWriter reportsOnly = new DelegatingRequestMatcherHeaderWriter(
    new AntPathRequestMatcher("/reports/**"),
    new StaticHeadersWriter(
        "Cross-Origin-Resource-Policy", "same-origin")
);

http.headers(headers -> headers.addHeaderWriter(reportsOnly));
```

This snippet illustrates Spring Security Servlet 6.x; `AntPathRequestMatcher` is deprecated in some newer releases. Use a matcher supported in your project's actual version.

If `GET /reports/annual.pdf` receives CORP while `GET /public/logo.svg` does not, that may be **exact intended design**. Test both **matching** and **non-matching** cases. When a gateway rewrites paths, the backend matcher inspects the path the backend actually receives, not necessarily the public URL.

## 4. Servlet: Registering Writers on the Right `HttpSecurity`

### 4.1. Minimal Observable Configuration

Example using a **diagnostic marker header with no security meaning** to separate wiring bugs from special HSTS/CSP conditions:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
class ServletHeaderProofConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/demo/**").permitAll()
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "X-Lab-Writer", "servlet-chain")));

        return http.build();
    }
}
```

`X-Lab-Writer` is only for measuring writer presence in a learning environment; it is **not** a standard HTTP security header and should be removed before production unless governed by an explicit operational requirement. Other enabled default security writers continue operating per chain/version configuration.

A simple controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class DemoPingController {
    @GetMapping("/demo/ping")
    String ping() {
        return "ok";
    }
}
```

When `GET /demo/ping` passes through the chain and no other layer strips headers, the expected result is:

```http
HTTP/1.1 200 OK
X-Lab-Writer: servlet-chain
X-Content-Type-Options: nosniff
```

You do not need to enable CSP or disable CSRF to check the marker. If the project already has a production chain, **add the headers section to that exact existing chain** rather than creating an overlapping matcher chain that alters authentication/authorization.

### 4.2. Instantiating a Writer Without Registering It: An Easy Mistake to Miss

```java
// Anti-pattern: instantiating the object and leaving it unused; Spring Security will not call it automatically.
StaticHeadersWriter writer =
    new StaticHeadersWriter("X-Lab-Writer", "servlet-chain");
```

The writer exists only in memory. Unless passed to `HttpSecurity.headers(...)` or another writer registry, `HeaderWriterFilter` will never discover this local variable.

The same bug occurs when declaring a `HeaderWriter` as a Spring bean without attaching it to the appropriate writer configuration. **Bean exists** does not mean **the filter chain uses the bean**.

### 4.3. `HeaderWriterFilter` and Response Commit Timing

`HeaderWriterFilter` coordinates `HeaderWriter`s in the Servlet security chain. Normal writers update `HttpServletResponse` before the response commits.

A hand-written filter like this is unreliable:

```java
// Anti-pattern: trying to add headers after the handler may have committed the response.
@Override
public void doFilter(ServletRequest request,
                     ServletResponse response,
                     FilterChain chain)
        throws IOException, ServletException {

    chain.doFilter(request, response);

    ((HttpServletResponse) response)
        .setHeader("Content-Security-Policy", "default-src 'self'");
}
```

If the handler called `flushBuffer()`, `sendRedirect()`, sent a large file, or began streaming, the header may be set **after commit**. Tests on small buffered responses can pass accidentally and mask the bug. Use `HttpSecurity.headers(...)`/writers and test responses along different paths.

### 4.4. Bug When a Different Security Chain Than Expected Is Selected

Common scenario: marker config is on the second chain, while the first chain with a broader matcher already claims the request. Check `@Order`, `securityMatcher`, and real mappings. Never reorder chains carelessly because doing so can alter **both authentication and authorization**, not just HTTP headers.

## 5. Reactive/WebFlux: Writers Must Return Work to the Pipeline

In Reactive, Spring Security uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `HttpHeaderWriterWebFilter`. The writer interface is `ServerHttpHeadersWriter` with `Mono<Void> writeHttpHeaders(ServerWebExchange exchange)`.

### 5.1. Configuring a Marker Header in WebFlux

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import reactor.core.publisher.Mono;

@Configuration
@EnableWebFluxSecurity
class ReactiveHeaderProofConfig {

    @Bean
    SecurityWebFilterChain reactiveChain(ServerHttpSecurity http) {
        ServerHttpHeadersWriter marker = exchange ->
            Mono.fromRunnable(() -> exchange.getResponse()
                .getHeaders().set("X-Lab-Writer", "webflux-chain"));

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/demo/**").permitAll()
                .anyExchange().authenticated())
            .headers(headers -> headers.addHeaderWriter(marker))
            .build();
    }
}
```

`X-Lab-Writer` remains strictly a diagnostic header, not a defense against CSRF/CORS/XSS. Registering the writer inside `ServerHttpSecurity.headers(...)` integrates writing into the response lifecycle. Do not instantiate an extra `HttpHeaderWriterWebFilter` outside the chain just to invoke the marker again.

Corresponding Reactive controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveDemoPingController {
    @GetMapping("/demo/ping")
    Mono<String> ping() {
        return Mono.just("ok");
    }
}
```

This example is a **separate configuration for a WebFlux application**; do not load it concurrently with the Servlet configuration class from the previous section in the same application test context.

### 5.2. Self-Invoked `subscribe()` Does Not Prove the Writer Ran Properly

A Reactive writer calling `subscribe()` on a publisher and returning `Mono.empty()` can introduce race conditions with response commit:

```java
// Anti-pattern: side effect runs outside the pipeline the framework awaits.
@Override
public Mono<Void> writeHttpHeaders(ServerWebExchange exchange) {
    someAsyncWork(exchange).subscribe();
    return Mono.empty();
}
```

If `someAsyncWork` sets headers after the response already committed, the client sees nothing even if logs say "processed." The fix is **returning the publisher** representing the work to complete:

```java
@Override
public Mono<Void> writeHttpHeaders(ServerWebExchange exchange) {
    return Mono.fromRunnable(() -> exchange.getResponse()
        .getHeaders().set("X-Lab-Writer", "webflux-chain"));
}
```

Never call `block()` on the event loop to force a writer to run; doing so can throw errors or degrade throughput. When a writer only mutates the header map, it generally needs neither network calls nor heavy async work.

### 5.3. `beforeCommit` Does Not Mean "Can Write After Commit"

`ServerHttpResponse.beforeCommit(...)` lets you register work to run **before** the commit point. Illustrative filter:

```java
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

final class DemoBeforeCommitFilter implements WebFilter {
    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        exchange.getResponse().beforeCommit(() ->
            Mono.fromRunnable(() ->
                exchange.getResponse().getHeaders()
                    .set("X-Lab-Before-Commit", "yes")));

        return chain.filter(exchange);
    }
}
```

This is a **lifecycle illustration**, not internal source code of `HttpHeaderWriterWebFilter`. Do not register this filter in production when standard headers are already managed by Spring Security. The callback must be registered while the response is **uncommitted**; calling `beforeCommit` after a body stream has begun cannot modify headers already sent.

An SSE controller may emit events continuously for hours. When the first event starts sending, initial response headers are already finalized; a custom writer running inside `doFinally(...)` when the stream ends is **far too late**.

## 6. Conditional Header Writers: A Missing Header Is Sometimes Right

Not every writer emits the exact same value on every request. When inspecting, distinguish **the writer was never invoked** from **the writer ran and decided not to set the header**.

### 6.1. HSTS Depends on HTTPS

`Strict-Transport-Security` is typically added by Spring Security only when the request is recognized as **secure/HTTPS**. Two checks can yield different results:

```http
# Internal HTTP backend request
HTTP/1.1 200 OK
X-Content-Type-Options: nosniff
```

```http
# Public HTTPS response behind gateway
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
```

The difference can be **completely right**: the gateway terminates TLS and emits HSTS, or the backend only emits on secure requests. Never force the app to emit HSTS over plain HTTP just to make a localhost test pass. Browsers only accept HSTS received over valid HTTPS.

If using forwarded headers so the backend detects the public scheme, trust only forwarding headers managed by a **trusted proxy**. Accepting `X-Forwarded-Proto` directly from untrusted clients can misclassify requests.

### 6.2. CSP Is Not a Predictable Default Policy

Spring Security supports `Content-Security-Policy`, but **does not infer the right script/font/API allowlist** for each app. If `X-Content-Type-Options: nosniff` is present while CSP is absent, ask:

- Is `contentSecurityPolicy(...)` configured in the chain handling that document?
- Is CSP emitted by the backend or the gateway, and does it apply to the real HTML response?
- Is the header `Content-Security-Policy-Report-Only` instead of enforcing CSP?
- Are multiple CSPs conflicting, or is a stale cached policy being served?

Merely seeing `Content-Security-Policy` in another chain's Java config does not prove the current document receives it.

### 6.3. Cache Headers Can Yield to Controllers

Spring Security commonly provides default cache headers to keep sensitive content out of caches. Yet a resource handler/controller can explicitly set `Cache-Control` for public assets. Hence the output is not always one fixed default no-store string.

Examples:

```http
# Account / session data
Cache-Control: no-store
```

```http
# Fingerprinted public asset
Cache-Control: public, max-age=31536000, immutable
```

Both can be valid when applied to the right data. **Inspect the actual policy** rather than assuming a header differing from defaults means the writer "didn't run."

### 6.4. Header Skipped Because It Already Exists

Some writers may skip overwriting when the header has already been set by the app/container. When investigating, check the exact version/implementation and see whether a controller or proxy already set a duplicate header.

Never rely on assuming some writer's `setHeader` or `addHeader` always wins. For HSTS, CSP, `X-Frame-Options`, CORS, or `Set-Cookie`, multiple values can have very different semantics and must be handled per header.

## 7. Unit Tests: Prove a Writer Can Write, Not On-Wire Presence

### 7.1. Servlet Unit Test

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.HeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ServletHeaderWriterUnitTest {

    @Test
    void writerPlacesValueOnMockResponse() {
        HeaderWriter writer = new StaticHeadersWriter(
            "X-Lab-Writer", "servlet-chain");

        var request = new MockHttpServletRequest("GET", "/demo/ping");
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertEquals("servlet-chain",
            response.getHeader("X-Lab-Writer"));
    }
}
```

This test verifies `StaticHeadersWriter` can write to `MockHttpServletResponse` **when called directly**. Even if the app forgot `.addHeaderWriter(...)`, the unit test still passes. This is an intentional limitation of unit tests.

### 7.2. Reactive Unit Test

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReactiveHeaderWriterUnitTest {

    @Test
    void writerCompletesAndPlacesValue() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/demo/ping").build());

        ServerHttpHeadersWriter writer = request ->
            Mono.fromRunnable(() -> request.getResponse().getHeaders()
                .set("X-Lab-Writer", "webflux-chain"));

        StepVerifier.create(writer.writeHttpHeaders(exchange))
            .verifyComplete();

        assertEquals("webflux-chain", exchange.getResponse()
            .getHeaders().getFirst("X-Lab-Writer"));
    }
}
```

`StepVerifier` comes from `reactor-test`. If someone builds the publisher in a unit test **without subscribing**, `Mono.fromRunnable` never runs; checking the header before `verifyComplete()` will show it missing even when writer code is right. Conversely, a unit test subscribing does not prove the production HTTP filter chain automatically calls the writer.

### 7.3. Using Unit Tests for HSTS/Matcher Conditions

A valuable unit test suite checks both **positive** and **negative** branches. For example, verify a custom matcher writes headers only on `/reports/**` and not on `/public/**`. For HSTS, verify secure-request conditions per version. Never force every input to produce the same header when the policy is conditional by design.

## 8. MockMvc: Proving the Servlet Security Chain Actually Writes the Header

When `ServletHeaderProofConfig` and `DemoPingController` are loaded in the test context:

```java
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
class ServletHeaderIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void chainAddsLabHeaderAndRetainsNosniff() throws Exception {
        mvc.perform(get("/demo/ping"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Lab-Writer", "servlet-chain"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }
}
```

This is a major step beyond unit tests: if the security config bean is not loaded or the request misses the chain containing the marker, assertions fail. However, **MockMvc does not send a real HTTP response over a socket to a public client**, nor does it simulate production CDN/NGINX/TLS. It proves the app configuration runs inside the **test context**, not the entire delivery path.

### 8.1. Tests Can Pass While Production Requests Still Differ

Typical differences:

| Test | Production |
| --- | --- |
| Single security chain picked by test auto-config | Multiple chains with `@Order` and specific matchers. |
| Direct request `/demo/ping` | Gateway rewrites from `/portal/demo/ping`. |
| No proxy/CDN | Proxy adds/hides headers or serves cache hits. |
| `secure(true)` set manually by test | Backend may receive HTTP due to TLS termination. |
| Test profile/beans loaded | Deployment uses different profiles/configs. |
| Controller returns normal statuses | Gateway or container emits errors before entering the chain. |

To conclude production works properly, inspect runtime/deployment and actual public responses.

### 8.2. Testing Conditional HSTS

Assuming Spring Security's default HSTS writer is enabled and unmodified:

```java
import static org.hamcrest.Matchers.containsString;

@Test
void secureRequestMayReceiveHsts() throws Exception {
    mvc.perform(get("/demo/ping").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("max-age=")));
}

@Test
void plainHttpHasNoHstsFromDefaultWriter() throws Exception {
    mvc.perform(get("/demo/ping").secure(false))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist("Strict-Transport-Security"));
}
```

These are **test methods added to a class** with matching imports. If the app intentionally alters the HSTS writer or tests a response where another layer adds HSTS, expectations must follow the real policy. Testing `secure(true)` checks only the Servlet mock's secure flag logic, without proving valid HTTPS certificates.

## 9. WebTestClient: Verifying the Reactive Security Chain, Not Just the Writer's Mono

With `ReactiveHeaderProofConfig` and `ReactiveDemoPingController`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveHeaderIntegrationTest {

    @Autowired
    WebTestClient client;

    @Test
    void chainAddsLabHeaderAndKeepsNosniff() {
        client.get().uri("/demo/ping")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Lab-Writer", "webflux-chain")
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }
}
```

If this test passes, there is evidence Spring Security WebFlux orchestrates the writer **in the test context**. Still, it does not prove the header survives a public gateway or CDN.

### 9.1. Reactive Race Conditions May Appear Only During Streaming

If a custom writer returns `Mono.empty()` and silently self-subscribes a header-writing task, tests on small responses may pass by chance. With `Flux<ServerSentEvent<?>>`, commit usually happens before the stream completes; late headers cannot change an already-sent response. Write tests against streaming endpoints and distinguish **headers arriving before the first event** from **publisher completion**.

### 9.2. Do Not Infer HSTS from Mock HTTP Requests

`WebTestClient` may run on a mock exchange lacking TLS. Missing HSTS in that test is **not enough** to conclude the HSTS writer or public HTTPS config is broken. To verify, test a real server over HTTPS or an exchange/request configured to simulate a secure scheme appropriately for your framework version.

## 10. Writing Headers Before Commit: A Boundary You Cannot Skip

There are three key milestones:

1. **Headers set on the response object**: still modifiable while uncommitted.
2. **Response commit**: status and headers are locked to begin protocol transmission.
3. **Body completion**: may arrive long after commit, or there may be no body for `HEAD`/`204`.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant F as Security filter / web filter
    participant H as Handler
    participant R as HTTP response
    C->>F: GET /events
    F->>R: Register header writer
    F->>H: Continue processing
    H->>R: Begin stream/SSE
    Note over R: Lock status + headers at commit
    R-->>C: Headers + first event
    loop While stream remains open
        R-->>C: Next event
    end
    Note over H,R: Completion may be much later
```

Once the first event is sent, even if `doFinally` or Servlet `finally` logs "set header succeeded," the client cannot re-receive an initial response header block already sent. If an app checks `isCommitted()`, treat it as a **diagnostic signal**, not a license to force post-commit writes.

### 10.1. Redirects, Errors, and Early Flushes

Servlet `sendRedirect(...)`, `sendError(...)`, `flushBuffer()`, or handlers writing enough body bytes can commit the response. Reactive `ServerHttpResponse.beforeCommit(...)` must be registered early.

A writer properly configured through Spring Security coordinates with the response lifecycle much more reliably than a custom filter writing in `finally`. However, **responses generated by an HTTP server or gateway before the security chain** cannot have headers added afterward by backend Spring Security.

## 11. From Backend to Public Client: Reverse Proxies and CDNs

A real response may follow this path:

```text
Browser --HTTPS--> CDN / gateway --Internal HTTP--> Spring application
```

After the backend emits `X-Lab-Writer`, the following can happen:

- The gateway uses an allowlist-forwarding rule and **strips** `X-Lab-Writer`.
- The reverse proxy adds `X-Frame-Options: DENY` while the backend emitted `SAMEORIGIN`.
- The CDN serves a response cached **before the new marker was deployed**.
- The proxy returns `502/503` due to upstream failure: the backend was never called.
- The gateway terminates TLS and emits HSTS while the HTTP backend has no HSTS.
- A redirect sends the client to another hostname; the target response belongs to another app.

### 11.1. Do Not Confuse Request Headers with Response Headers

In NGINX:

```nginx
# NGINX syntax illustration, not a complete production configuration.
location / {
    proxy_pass http://app_backend;

    # Header sent in the HTTP response to the client:
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    # Header sent in the forwarded request to the backend (different purpose):
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

`add_header` adjusts responses; `proxy_set_header` adjusts upstream requests. Do not edit `proxy_set_header` and conclude you ensured CSP/HSTS on responses.

If NGINX uses `proxy_hide_header`, an upstream header may never reach clients. `add_header` has status and scope-inheritance rules, and `always` extends applied statuses. Inspect the effective config in the target environment and test `200`, redirects, and errors—not just one route.

### 11.2. Public HTTP Clients Are Stronger Evidence Than Backend Logs

When backend logs say "HeaderWriter called" yet `curl` to the public URL shows no header, we know at least one of the following must hold:

- The measured request did not hit the **same instance/path** that produced the log.
- The header was altered/stripped in infrastructure downstream of the backend.
- The client received a cached or edge-generated response.
- The header was not written before commit even though the writer was invoked.

Next, measure at the **direct backend**, using the same route, host, method, status, and auth context. If the direct backend has the header while public does not, investigate proxy/CDN/cache. If the direct backend lacks it too, return to chains/matchers/commit and writer conditions.

Never put real `Authorization` headers, session cookies, or tokens into publicly shared commands. Use test accounts and environments with appropriate access.

## 12. Measuring HTTP Headers with `curl`

### 12.1. Observing the Final Response on Public HTTPS

```bash
# Illustrative domain: replace with an actual test endpoint.
curl -sS -D - -o /dev/null https://app.example.test/demo/ping
```

In PowerShell, invoke `curl.exe` and replace `/dev/null` with `NUL`:

```powershell
curl.exe -sS -D - -o NUL https://app.example.test/demo/ping
```

These commands show the status line and **HTTP response headers as parsed by the client**. They do not verify that browsers enforce CSP or store HSTS. With HTTP/2/TLS, this is the client's decoded representation, not raw TLS packets.

### 12.2. Comparing Backend vs. Public

```bash
# Public HTTPS via edge:
curl -sS -D - -o /dev/null https://app.example.test/demo/ping

# Internal HTTP backend, only when permitted:
curl -sS -D - -o /dev/null http://127.0.0.1:8080/demo/ping
```

When virtual hosts or path rewrites exist, the two commands may **not represent the same route**; verify Host, context path, ingress rewrites, and the selected security chain. HSTS also differs by secure scheme. Never infer the proxy "stripped HSTS" solely from comparing public HTTPS with an HTTP backend.

### 12.3. Redirects: Each Redirect Hop Is a Separate Response

```bash
# View the 302 itself (without auto-following redirects):
curl -sS -D - -o /dev/null https://app.example.test/account

# View multiple status/header blocks along the redirect chain:
curl -sS -L -D - -o /dev/null https://app.example.test/account
```

With `-L`, separate each response block: `302 Location: /login` is distinct from the login page's `200`. If redirecting to another hostname, security headers on the first response **do not guarantee** policies on the destination hostname.

Never auto-follow redirects to untrusted external hosts while carrying sensitive test credentials.

### 12.4. Testing Error Responses and Caching

Test `401`, `403`, or `500` on test endpoints designed to generate errors safely. Never send malformed traffic or overload production just to trigger `502/503`. When a CDN caches responses, note deploy timestamps and vendor cache metadata if emitted, without assuming `Age`/`Via` are always present or sufficient to prove cache hits.

Never use `curl -I`/`HEAD` as sole proof for `GET`; servers or CDNs may handle the two methods differently.

### 12.5. Browsers Require Two Kinds of Evidence

- **DevTools Network → Response Headers**: which headers did the browser receive on the **specific request/document**? Were redirects, cache hits, or service workers involved?
- **DevTools Console + runtime behavior**: does CSP block or allow scripts/iframes? Does CORS preflight succeed? Does Permissions-Policy block features? Does `nosniff` expose MIME bugs?

For example, an SPA loads its real document from `/index.html` and then calls `/api/admin/**`. CSP or `Permissions-Policy` on the JSON API **does not automatically become the policy of the `/index.html` document**. Checking the wrong Network request can falsely lead you to conclude HTML CSP is deployed.

## 13. Test Matrix: Same Writer, Many Response Types

| Scenario | Headers to inspect | Evidence and interpretation |
| --- | --- | --- |
| `GET 200` HTML page | CSP, XFO, `nosniff`, HSTS over HTTPS, caching | Right chain and real document; test in browser. |
| `GET 200` JSON API | `nosniff`, caching, CORS if applicable | HTML CSP may be out of scope for the API. |
| `204 No Content` | Valid headers per policy | Do not demand body or `Content-Type` like `200`. |
| `302` login redirect | `Location`, `nosniff`, HTTPS HSTS, caching | Redirect response and target URL must be measured separately. |
| `401` unauthenticated | `WWW-Authenticate` when appropriate, security headers | Basic/Bearer entry points differ from form login. |
| `403` missing CSRF token | Security headers and status | `403` can be right CSRF behavior, not a writer bug. |
| `404` app unmapped route | Headers per actual error handling | May go through different container/error mapping. |
| `500` controller-returned | Headers in application chain | Differs from unhandled exceptions or container errors. |
| `502/503` from gateway | Security headers at the edge | Backend Spring Security may never have run. |
| CDN static asset | `nosniff`, caching, CORP if appropriate | Do not expect backend writers if CDN serves directly. |
| SSE / streaming | Headers before first chunk/event | Post-commit writes have no effect. |
| Internal HTTP request | HSTS may be absent | Do not equate with public HTTPS browser behavior. |
| CORS preflight `OPTIONS` | Valid `Access-Control-Allow-*` | CORS processor differs from standard header writers. |

### 13.1. CSRF and CORS Are Common Sources of Confusion

A `403` from CSRF can still carry `X-Content-Type-Options` and CSP. This simply proves the response carried security headers **and** the CSRF token was rejected; there is no contradiction.

An `OPTIONS` response getting `401` before CORS runs can trigger a browser CORS error even when `X-Frame-Options`/`nosniff` are present. Never fix this by adding a static `Access-Control-Allow-Origin: *` across all responses when cookies/credentials exist; configure CORS and preflight properly.

### 13.2. Auth/Session Cannot Be Inferred from Security Headers

Having `X-Frame-Options: DENY` does not prove the user is logged in. Having `Strict-Transport-Security` does not prove cookies carry appropriate `Secure`/`HttpOnly`/`SameSite` flags. Having CSP does not prove endpoints reject dangerous HTTP methods or that the HTTP firewall is active.

To prove CSRF, session fixation, CORS, firewall, and authorization work, maintain dedicated tests for each mechanism alongside response header verification.

## 14. Temporary Diagnostic Check: "Did the Writer Actually Run?"

In test/staging environments, a simple marker writer helps answer **"did this chain actually write headers onto the backend response?"** It does not prove browser policy enforcement, so use it strictly to isolate the failing layer.

### 14.1. Controlled Debugging Workflow

1. Add `X-Lab-Writer` via a static writer on the **suspected chain**.
2. Send a representative request with the exact URL/method to the test environment.
3. Check the marker with MockMvc/WebTestClient.
4. Check the marker via a direct backend HTTP client.
5. Check the marker via a public HTTPS client.
6. If the marker reaches public responses yet HSTS is absent, investigate **HSTS/HTTPS conditions** instead of blindly editing the chain.
7. If the marker appears on the backend yet vanishes publicly, investigate **proxy/CDN/cache/path routing**.
8. Once the root cause is found, **remove the marker header** and replace it with regression tests for the real policy.

**Never log or place session tokens, usernames, CSRF tokens, CSP nonces, or sensitive data into markers or logs**. Do not leave markers exposing internal topology in production without an explicit security/monitoring requirement.

### 14.2. Do Not Trust a Single "writeHeaders called" Log Line

A logger at the start of `writeHeaders` proves only that the method was entered. If later code throws an exception, the response commits early, or a proxy strips headers, the client still misses the intended policy.

When tracing is needed, use an internal correlation ID and minimal fields such as normalized request path, security chain/matcher, server-detected scheme, commit state, writer outcome, and final status—complying with log protection policies. **Avoid logging raw Cookies, Authorization headers, or full headers containing personal data.**

## 15. Typical Diagnostic Scenarios

| Symptom | Additional evidence needed | Possible causes and resolutions |
| --- | --- | --- |
| Writer in source code, missing in endpoint unit/integration tests | Active bean/chain, matcher, DSL | Writer instantiated without registering; add to the right chain. |
| Writer unit test passes, MockMvc lacks header | Integration config/chain/matcher | Unit test invoked manually; runtime chain never calls writer. |
| MockMvc passes, public URL lacks header | Direct backend, proxy, cache | Header stripped/replaced at edge or cached response served. |
| Marker header appears yet HSTS is missing | HTTP/HTTPS scheme, HSTS config | HSTS writer requires secure condition; test public HTTPS. |
| Marker on API, missing HTML CSP | Chain and document response | CSP missing from HTML chain or wrong document URL tested. |
| Header present on `200`, missing on `302` | Separate redirect response, auth entry point | Inspect the chain/handler producing the `302` itself. |
| Header missing on `502` | Edge response | Backend never handled request; configure error headers at gateway. |
| Header in code, missing when streaming | Commit timing, side effects | Custom writer ran late; use security writer/lifecycle. |
| Two `X-Frame-Options` values | Raw backend/edge headers | Static writer duplicates built-in or proxy adds one; unify owner. |
| CSP present yet scripts still blocked | All CSP fields and Console | Another stricter policy applies; fix the emitting source. |
| CORS still fails despite `nosniff` | `OPTIONS` preflight, Origin, credentials | CORS and HTTP security headers are separate mechanisms. |
| `Cache-Control` differs from baseline | Controller/asset/resource cache policy | May be intentional; test per data classification. |
| HSTS appears only behind proxy | TLS termination, trusted forwarding | May be valid if gateway owns HSTS. |
| Session cookie fails to persist | `Set-Cookie` on public response/browser | Proxy corrupted cookies or attributes are invalid. |
| Two chains return different headers | Chain matcher/order, environment | May be intentional design; verify owners and policies. |
| HTTP/2 tests show lowercase header names | Protocol semantics | Header names are case-insensitive; not a missing header. |

### 15.1. Concise Yet Complete Investigation Process

**Step 1 — Identify the request:** full URL, method, status, scheme, hostname, environment, and any redirects/caching.

**Step 2 — Locate the handling chain:** Servlet `SecurityFilterChain` or Reactive `SecurityWebFilterChain`, ordering, matchers, and whether the app bypasses the chain.

**Step 3 — Check writer conditions:** HSTS needs HTTPS, path/method matchers, whether CSP is configured, whether a header already existed.

**Step 4 — Check timing:** did the response already commit? Any redirect/`sendError`/flush/streaming or custom reactive `subscribe()` running outside the pipeline?

**Step 5 — Check the application:** writer unit test → MockMvc/WebTestClient → direct backend.

**Step 6 — Check the public client:** same endpoint via gateway/CDN/HTTPS; compare final headers, status, and caching.

**Step 7 — Check browser policy:** Network and Console for CSP/XFO/CORS; HTTPS and HSTS; cookies/sessions per policy.

**Step 8 — Fix the exact root cause**, remove markers, and add regression tests across representative statuses/routes.

## 16. Practice Exercises with Guided Answers

### Exercise 1 — Writer in Code, Missing Header on Endpoint

A developer creates `new StaticHeadersWriter("X-Lab-Writer", "demo")` in a Java method without calling `addHeaderWriter(...)`. A unit test calling the writer directly passes, yet HTTP responses lack the header.

**Guided answer:** instantiating an object does not mean Spring Security invokes it. Register it via `HttpSecurity.headers(...)` on the chain actually handling the URL, then test with MockMvc.

### Exercise 2 — Header Missing Only on `/api/**`

An app has two security chains, WEB and API. The marker was added only to the WEB chain; `GET /home` has the marker while `GET /api/users` does not.

**Answer:** the request traverses a different chain. Define the intended policy for the API before adding writers, rather than assuming the framework merges writers across chains.

### Exercise 3 — Marker Present, HSTS Absent on HTTP Localhost

`curl http://localhost:8080/demo/ping` shows `X-Lab-Writer` but not `Strict-Transport-Security`. Public HTTPS has HSTS.

**Answer:** the marker writer has no secure condition, whereas HSTS does. Verify public HTTPS and TLS termination; never force HSTS onto plain HTTP to "fix a test."

### Exercise 4 — Reactive Writer Self-Subscribing

A writer calls `Mono.fromRunnable(...setHeader...).subscribe()` and returns `Mono.empty()`. Small responses carry the header; SSE responses lose it intermittently.

**Answer:** the side effect runs outside the reactive pipeline; return the publisher for Spring Security to coordinate before commit, without self-subscribing or blocking.

### Exercise 5 — MockMvc Passes, Browser Lacks Header

MockMvc verifies `X-Lab-Writer` successfully; public browsers see a `503` without the marker because the gateway generated the error itself.

**Answer:** backend tests prove only the application. Gateway-generated responses bypass Spring Security, so error header policies must be configured at the gateway if needed.

### Exercise 6 — CORS Error Despite Full Security Headers

An API returns `X-Content-Type-Options: nosniff`, CSP, and XFO, yet a cross-origin frontend sees a CORS error in the browser.

**Answer:** check preflight, `Origin`, `Access-Control-Allow-*`, credentials, CSRF/auth, and `Vary`. Never infer valid CORS from other security headers.

### Exercise 7 — Which Response Holds CSP?

An SPA loads HTML from `/index.html` and calls `/api/data`. CSP is emitted on the JSON API but not on the HTML document.

**Answer:** browser CSP must be evaluated on the appropriate document/resource response. A header on the API does not govern the document loaded from `/index.html`. Inspect the exact Network request.

### Exercise 8 — After Deployment, Public Responses Still Show Old Policy

The new backend sends CSP A; the public CDN still returns CSP B on cache-hit resources.

**Answer:** compare direct backend vs. public; check cache keys, cache invalidation, rolling deploys, and CSP ownership. Do not keep editing Java code if the backend is already right.

### Exercise 9 — Two XFOs, One CSP

Backend emits `X-Frame-Options: SAMEORIGIN` and CSP `frame-ancestors 'self'`; gateway adds XFO `DENY`. Same-origin iframes are blocked.

**Answer:** pick one owner, remove the conflicting XFO at the gateway or align policy per architecture; verify both XFO and CSP on real HTML responses.

### Exercise 10 — `204` and `304` Responses

A QA demands `Content-Type: text/html` and a body on all `2xx/3xx` responses and concludes the header writer is broken when `204`/`304` omit them.

**Answer:** those status codes have distinct body/caching semantics. Tests must assert headers actually appropriate to them rather than forcing the exact shape of `200`.

## 17. Final Checklist Before Declaring "The Header Is on the Wire"

1. **Confirm runtime configuration:** writer is registered in the right chain and active bean in the target environment.
2. **Confirm matchers and conditions:** path/method, HSTS secure scheme, CSP config, and whether a writer skips pre-existing values.
3. **Confirm lifecycle:** headers are written before commit, including on redirects, errors, and streaming/SSE.
4. **Confirm via integration tests:** MockMvc for Servlet, WebTestClient for Reactive/WebFlux; never treat direct-writer unit tests as sufficient.
5. **Confirm direct backend:** use an HTTP client against the matching backend endpoint when permitted.
6. **Confirm public response:** measure HTTPS through the gateway/CDN, accounting for cache hits and error responses.
7. **Inspect the right request:** HTML documents, APIs, redirects, static assets, and SSE each have their own URLs and policies.
8. **Never overlook interacting policies:** CSP/XFO, HSTS/TLS, CORS/preflight, `Cache-Control`/sessions, and cookie attributes.
9. **Distinguish presence from enforcement:** Network/headers prove receipt; Console/browser behavior proves enforcement.
10. **Write regression tests and remove debug markers**, keeping useful default security headers unrelated to the fixed issue.

### References

- [Spring Security Reference — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security API — HeaderWriterFilter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/header/HeaderWriterFilter.html)
- [Spring Security API — HttpHeaderWriterWebFilter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/header/HttpHeaderWriterWebFilter.html)
- [Spring Security API — ServerHttpHeadersWriter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/header/ServerHttpHeadersWriter.html)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Spring Framework Reference — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Spring Framework API — ServerHttpResponse](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/server/reactive/ServerHttpResponse.html)
- [MDN — HTTP response headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers)
- [MDN — HTTP Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [NGINX — HTTP headers module](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
