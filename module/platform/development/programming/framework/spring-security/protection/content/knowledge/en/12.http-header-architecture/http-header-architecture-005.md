# Header Writing Timing and Completed Responses

## 1. Framing the Problem: When Must Headers Be Written?

In the **HTTP Header Architecture** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection together form multiple defense layers. Security headers are a special layer: **Spring Security or server infrastructure writes policies onto the HTTP response; the browser reads and applies those policies when it receives the response**.

However, there is a critical timing constraint: **HTTP response headers can only be modified reliably before the response is committed**. Once the server has sent the status line and header block over the wire, adding `Content-Security-Policy`, `Strict-Transport-Security`, or `X-Frame-Options` to the application-side response object cannot recall the bytes already sent to the browser.

This lesson focuses on the question **"Header Writing Timing and Completed Responses"**: when the system prepares headers, when headers become immutable, when the body actually finishes sending, and how Spring Security handles this on both **Servlet** and **Reactive/WebFlux**.

### Lesson Objectives

- Distinguish between **uncommitted**, **committing**, **committed**, and **body transfer completed** states.
- Explain the role of `HeaderWriterFilter` on Servlet and `HttpHeaderWriterWebFilter` on WebFlux.
- Understand the behavior of `HttpServletResponse.isCommitted()`, `flushBuffer()`, `ServerHttpResponse.beforeCommit(...)`, and `isCommitted()`.
- Spot patterns that write headers too late in Servlet filters, Reactive callbacks, and streaming/SSE endpoints.
- Test headers on `200` responses, redirects, `401`/`403`, errors, HTTPS, and streaming requests; diagnose conflicts caused by proxies, security chains, CSP, HSTS, and CSRF/CORS.

## 2. Four Commonly Confused Milestones

A response can exist in several stages. Returning `Mono<Void>` from a handler, finishing a controller method, or exiting a filter does not automatically mean all bytes have finished transmitting.

| Stage | What is happening | Ability to modify headers | Common misconception |
| --- | --- | --- | --- |
| **Preparing response** | Handler or filter sets status, headers, and data into buffer/response object. | Usually still modifiable. | "Called `setHeader`" does not mean the client has received the header. |
| **Committing response** | Server locks in status and headers and begins transmitting the response on the wire per protocol. | From commit onward, modifying status/headers cannot be expected to reach the client. | "Committed" is **not** "entire body finished sending". |
| **Sending body** | Server transmits body bytes, possibly across multiple chunks or a long-lived stream. | Initial response headers are already finalized. | Later chunks/SSE events cannot append new security headers to the initial header block. |
| **Completed / stream closed** | Body finishes, stream completes, connection closes or moves to the next request. | No further opportunity to modify headers for that response. | With HTTP keep-alive, a completed response does **not necessarily** mean the TCP connection is closed. |

Example of a page response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
X-Content-Type-Options: nosniff
Content-Security-Policy: script-src 'self'
Transfer-Encoding: chunked

...HTML chunks streamed progressively...
```

When the server starts sending headers and body, the browser already has the information needed to enforce CSP. The HTML may keep streaming for seconds; a filter running too late and attempting to call `setHeader("Content-Security-Policy", "...")` cannot change the policy already sent.

### State Model

```mermaid
stateDiagram-v2
    [*] --> Uncommitted: Create response
    Uncommitted --> Uncommitted: setHeader / setStatus / edit buffer
    Uncommitted --> Committing: flush / send body / commit triggered
    Committing --> Committed: Status and headers finalized
    Committed --> SendingBody: Send chunks / stream
    SendingBody --> SendingBody: Additional chunks / SSE events
    SendingBody --> Completed: Body finished / stream ended
    Committed --> Completed: Response with no body
    Completed --> [*]
```

This is a **conceptual** diagram. Depending on the Servlet container or Reactive server, some transitions may happen almost instantaneously. With `HEAD` or `204 No Content`, a response can complete without sending a body. With Server-Sent Events (SSE), body completion can occur long after commit.

### Three Diagnostic Questions

1. **Were headers written to the response object?** Check filters/writers, policies, and the server-side header map.
2. **Did the response commit before the write operation?** Check flush/`sendRedirect`/`sendError` timing, `isCommitted()`, and callbacks.
3. **Which headers did the client finally receive?** Inspect Network or `curl` on the public URL, since gateways and CDNs can modify headers downstream of the backend.

## 3. Spring Security Servlet: `HeaderWriterFilter` and Commit Timing

On Servlet, `FilterChainProxy` selects a matching `SecurityFilterChain` for the request. Inside the chain, `HeaderWriterFilter` coordinates writers implementing the `HeaderWriter` interface:

```java
package org.springframework.security.web.header;

public interface HeaderWriter {
    void writeHeaders(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response
    );
}
```

The signature above illustrates Spring Security 6.x using Jakarta Servlet. Older projects may use `javax.servlet.*`. When invoked, writers typically set headers via the Servlet response API; for instance, `ContentTypeOptionsHeaderWriter` emits `X-Content-Type-Options: nosniff`, and `HstsHeaderWriter` applies HSTS policy based on secure request conditions.

### 3.1. Why Not Simply Write All Headers as Soon as the Filter Runs?

A handler, authentication entry point, exception handler, or another filter can modify the response later. The Servlet container can also commit the response early when sending a redirect, flushing buffers, or writing enough data. Therefore, Spring Security must coordinate with the **response lifecycle** rather than assuming an arbitrary `response.setHeader(...)` call is always sufficient.

In modern Spring Security releases, `HeaderWriterFilter` supports writing headers as the response approaches commit while ensuring writers run along appropriate paths. The filter API offers `setShouldWriteHeadersEagerly(boolean)` to request eager writing in special situations. Normally, application developers **do not need to instantiate or control this filter directly**; configuring via `HttpSecurity.headers(...)` is standard practice.

Note: response wrapping details, eager/deferred defaults, and filter ordering can depend on version. Do not extrapolate from one version's source code to all of Spring Security; check the docs/API of your exact version.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as Servlet container
    participant F as Spring Security HeaderWriterFilter
    participant H as MVC handler
    C->>S: GET /account
    S->>F: request + HttpServletResponse
    F->>H: Continue filter chain
    H-->>F: Response prepared or redirect triggered
    Note over F,S: HeaderWriterFilter ensures policies are written at the right moment before commit
    F-->>S: Response with security headers
    S-->>C: Status + headers sent
    S-->>C: Body may continue streaming
```

The diagram only illustrates responsibilities. In early-commit scenarios, writing can occur as the response prepares to commit, **without necessarily waiting for the handler to return before calling the writer**.

### 3.2. Servlet Operations That Can Trigger Response Commit

| Servlet API / event | Impact to watch |
| --- | --- |
| `response.setHeader(...)`, `addHeader(...)` | Prepares headers while the response is still uncommitted. |
| `response.setStatus(...)` | Sets status before commit; does not immediately send the response. |
| `response.flushBuffer()` | Forces buffer flush and commits the response. |
| `ServletOutputStream.flush()` / `PrintWriter.flush()` | Can force buffered data to be sent and commit the response. |
| `response.sendRedirect(...)` | Emits a redirect and commits/completes the response per Servlet contract; do not expect headers added after the call. |
| `response.sendError(...)` | Triggers error handling/commit per Servlet container; response may go through an error dispatch. |
| Writing body beyond buffer size | Container can commit to flush data once the buffer fills. |
| `startAsync()` / async processing | Response can outlive the filter method's return; must account for async/commit lifecycle. |
| `response.isCommitted()` | Indicates whether the container considers the response committed at the time of checking. |

A common anti-pattern:

```java
// ANTI-PATTERN example: trying to write security headers in a filter after the handler.
@Override
public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain) throws IOException, ServletException {
    chain.doFilter(request, response);

    // The handler may already have flushed, redirected, or streamed.
    ((HttpServletResponse) response)
        .setHeader("Content-Security-Policy", "default-src 'self'");
}
```

For handlers returning small buffered bodies, the snippet above **may work by accident**. With streaming, flushes, redirects, or early-committing responses, it is unreliable. That is why security headers should be placed in Spring Security's header writer configuration.

### 3.3. Example Distinguishing Uncommitted vs. Committed Using Servlet Mocks

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletResponse;

import java.io.IOException;

import static org.junit.jupiter.api.Assertions.*;

class ServletCommitTimingTest {

    @Test
    void flushBufferTransitionsToCommitted() throws IOException {
        MockHttpServletResponse response = new MockHttpServletResponse();

        assertFalse(response.isCommitted());

        response.setStatus(200);
        response.setHeader("X-Header-Lab", "before-flush");

        response.flushBuffer();

        assertTrue(response.isCommitted());
        assertEquals("before-flush",
            response.getHeader("X-Header-Lab"));
    }
}
```

This test uses `spring-test` and demonstrates the mock's commit transition. **Do not generalize** that the mock simulates real sockets, proxies, browsers, or every Servlet container's reaction to post-commit header writes. To prove what a real client receives, integration tests and actual HTTP checks are needed.

## 4. Servlet: Configuring Writers in the Right Place

Spring Security lets you declare headers on the `SecurityFilterChain` managing your endpoints. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHeadersConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/health", "/jump").permitAll()
                .anyRequest().authenticated())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")));

        return http.build();
    }
}
```

The example uses Spring Security 6.x lambda DSL; details can vary across versions. If the application already has multiple chains, **add the configuration to the right existing chain** for the URLs being protected. `permitAll()` does not bypass the chain: an unauthenticated request can still receive headers from `HeaderWriterFilter`.

**Key points:**

- The CSP policy is configured at startup; writing to the response happens when **a request** passes through the chain.
- CSP is not automatically inferred from a page's HTML/JS. Applications must inventory scripts, fonts, images, and API connections and design their own policy.
- HSTS normally appears only for requests Spring Security recognizes as HTTPS; not seeing HSTS on `http://localhost` does not prove the filter is broken.
- `headers(headers -> headers.disable())` can turn off an entire group of protections. When a frame or script is blocked, adjust only the relevant directive.

### 4.1. Do Redirects and Errors Receive Headers?

A `302` redirect is itself a **response** with a status and headers. If the request passed through a security chain with header writers, it can receive security headers before commit. Likewise, `401`/`403` responses produced by authentication/authorization/CSRF mechanisms can also be protected.

However, **there is no guarantee that every error at every layer traverses the same chain**. For example:

- The HTTP firewall may reject a request before the normal filter chain executes.
- The Servlet container may serve its own error page or handle it via an error dispatch.
- A reverse proxy may return `502`/`503` instead of forwarding an error from Spring.
- A route may be excluded via configuration so it bypasses the security filter chain.

Therefore, verify `200`, `302`, `401`/`403`, and `404`/`500` responses separately along their specific paths and do not generalize from a single endpoint.

### 4.2. Controller-Set Headers Can Interact with Spring's Headers

```java
// Illustrative controller response for a public resource.
@GetMapping("/assets/example.txt")
ResponseEntity<String> asset() {
    return ResponseEntity.ok()
        .cacheControl(CacheControl.maxAge(365, TimeUnit.DAYS).cachePublic())
        .body("public content");
}
```

The snippet assumes Spring MVC/Java imports inside a `@RestController`. A controller can proactively set an appropriate cache policy for public assets, while sensitive responses require `no-store`. Thus, a `Cache-Control` value differing from Spring Security's baseline is not necessarily a bug; check whether the controller, Spring Security, or a proxy determines the final header.

Avoid writing the same security header with two inconsistent values from a controller and a writer. With `X-Frame-Options` and CSP, conflicts can break legitimate iframes. To change a policy that has a built-in writer, prefer the DSL for that header.

## 5. Reactive/WebFlux: `ServerHttpResponse.beforeCommit` and Publishers

On Reactive, Spring Security uses `ServerHttpSecurity`, `SecurityWebFilterChain`, `HttpHeaderWriterWebFilter`, and the `ServerHttpHeadersWriter` interface. Core writer signature:

```java
package org.springframework.security.web.server.header;

import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public interface ServerHttpHeadersWriter {
    Mono<Void> writeHttpHeaders(ServerWebExchange exchange);
}
```

The code above shows the interface contract for learning, not a file to create in your project. `Mono<Void>` allows Spring Security to compose header writing into the reactive processing stream. Never call `subscribe()` manually or `block()` inside a writer: both can cause commit race conditions or block the event loop.

### 5.1. How Does `beforeCommit` Work?

`ServerHttpResponse.beforeCommit(Supplier<? extends Mono<Void>> action)` registers an operation to run **just before the response commits**. At registration time, the callback is **not necessarily executed immediately**; when the server prepares to commit, the action is triggered according to the response lifecycle.

```java
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class TimingExampleWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        exchange.getResponse().beforeCommit(() ->
            Mono.fromRunnable(() -> exchange.getResponse().getHeaders()
                .set("X-Header-Lab", "before-commit")).then()
        );
        return chain.filter(exchange);
    }
}
```

This is a **filter illustrating the pre-commit registration mechanism**, not the internal source code of Spring Security's `HttpHeaderWriterWebFilter`. For this filter to take effect, it must be registered in the WebFlux application; you do not need to add it if you only want standard headers already managed by Spring Security. The `X-Header-Lab` header is purely for observation and should be removed after practice.

Important: `beforeCommit` must be **registered while the response is still uncommitted**, and the callback must return a publisher linked to the pipeline. Calling `beforeCommit` after the response has already committed will not make the framework retroactively alter the response.

### 5.2. Distinguishing Reactive Timing Points

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as WebFlux WebFilter
    participant H as Handler
    participant R as ServerHttpResponse
    B->>W: GET /events
    W->>R: Register beforeCommit(callback)
    W->>H: chain.filter(exchange)
    H->>R: Write body Publisher
    Note over R: Preparing to commit
    R->>R: Run callback and finalize headers
    R-->>B: Status + headers
    loop While SSE remains open
        R-->>B: data: new event
    end
    Note over R: Stream completes later
```

A `Mono<Void>` returned from a handler/filter may only complete when the corresponding response processing completes; **it is not a safe default place to inject headers**. Operators running after the handler such as `then(...)` or `doFinally(...)` may fire long after the response has committed.

Unreliable code pattern:

```java
// ANTI-PATTERN: writing headers after the chain completes.
@Override
public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
    return chain.filter(exchange)
        .doFinally(signal -> exchange.getResponse().getHeaders()
            .set("Content-Security-Policy", "default-src 'self'"));
}
```

`doFinally` runs when the sequence terminates, errors, or is cancelled. If the response already committed earlier, the new header will not reach the client. Moreover, `doFinally` is not the right place for a side effect affecting response security policy integrity.

### 5.3. Writing Headers with a Purpose-Built Reactive Writer

```java
import org.springframework.security.web.server.header.ServerHttpHeadersWriter;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class LabReactiveWriter implements ServerHttpHeadersWriter {
    @Override
    public Mono<Void> writeHttpHeaders(ServerWebExchange exchange) {
        return Mono.fromRunnable(() -> exchange.getResponse().getHeaders()
            .set("X-Header-Lab", "reactive-writer"));
    }
}
```

When registered via `ServerHttpSecurity.headers(...)`, Spring Security coordinates the writer inside the security web filter chain. Do not attach another filter to invoke the same writer again.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

// Combine with the chosen security rules for the application.
@Bean
SecurityWebFilterChain reactiveChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/health").permitAll()
            .anyExchange().authenticated())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; object-src 'none'; frame-ancestors 'none'"))
            .addHeaderWriter(new LabReactiveWriter()))
        .build();
}
```

This configuration illustrates the Spring Security 6.x Reactive API with a public `/health` route. In production, preserve existing auth, session, CORS/CSRF rules, and chain matchers; do not create a new overlapping chain just to modify headers. Using `Mono.fromRunnable` in the writer example binds the write action to subscription, though mutating `HttpHeaders` can also happen directly when the framework calls the writer at the right moment.

### 5.4. Checking Commit Timing in WebFlux Tests

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpResponse;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveCommitTimingTest {

    @Test
    void beforeCommitRunsBeforeResponseCompletes() {
        MockServerHttpResponse response = new MockServerHttpResponse();

        response.beforeCommit(() -> Mono.fromRunnable(() ->
            response.getHeaders().set("X-Header-Lab", "before-commit")));

        assertFalse(response.isCommitted());

        StepVerifier.create(response.setComplete()).verifyComplete();

        assertTrue(response.isCommitted());
        assertEquals("before-commit",
            response.getHeaders().getFirst("X-Header-Lab"));
    }
}
```

`MockServerHttpResponse` belongs to `spring-test` and `StepVerifier` belongs to `reactor-test`. The test checks the mock response lifecycle; it **does not prove** security chain configuration or TLS/gateway behavior in production. When evaluating real HTTP headers, add integration tests with `WebTestClient` and inspect public HTTPS.

## 6. Streaming, SSE, and Slow Responses: Commit Does Not Wait for Body End

Large file downloads, Server-Sent Events, JSON streams, and chunked responses easily expose late header-writing bugs.

SSE example with WebFlux:

```java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class EventsController {

    @GetMapping(path = "/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<String>> events() {
        return Flux.interval(Duration.ofSeconds(1))
            .map(i -> ServerSentEvent.<String>builder()
                .data("tick-" + i)
                .build());
    }
}
```

Here the stream can run indefinitely. The browser needs the headers when the HTTP response begins, before the first event. You cannot wait for the `Flux` to complete before adding CSP or HSTS because the stream may never terminate while the connection stays open.

**Operations that must happen before commit:**

- Set `Content-Type: text/event-stream` handled by the WebFlux handler or declare `produces` appropriately.
- Register security headers in `ServerHttpSecurity.headers(...)` or a carefully designed `beforeCommit` mechanism.
- Set caching, cookies, and specialized response headers before body writing starts.
- Design stream closure, timeouts, and error behavior at the proper response layer; do not assume you can change status to `500` after already sending `200` and the first event.

For **WebSocket**, the HTTP handshake has an initial response phase followed by a protocol upgrade. Do not mechanically apply CSP rules to WebSocket message payloads; authentication, per-case Origin/CSRF checks, and session protection must be evaluated separately for the handshake and the upgraded channel.

## 7. Security Headers and Non-Standard Response Flows

### 7.1. Login Redirects

A `302 Found`/`303 See Other` is a real response and can carry security headers. When the server returns a `Location` header and commits the redirect, the browser receives that response and may follow up with another request. Redirect responses should not be treated as needing no default protection.

```http
HTTP/1.1 302 Found
Location: /login
X-Content-Type-Options: nosniff
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
```

A security chain that has writers only for `/account` and redirects to a separate login system does not automatically guarantee that login system emits the same headers. Inspect **every response in the redirect chain**.

### 7.2. Error Handling, CSRF `403`, and `500`

A POST rejected by the CSRF filter can produce `403 Forbidden`. If the response goes through a chain containing header writers, it can still carry browser-protection headers. However, `403` is the result of **token/permission verification**, not CSP blocking the POST itself.

If an exception occurs after the response has committed, the server may simply close the connection or fail the stream; it cannot always change the already-sent status to `500`. Likewise, errors from a reverse proxy or container do not traverse the application's security chain and may have a different header set.

| Response source | Guaranteed to pass through app's security header writers? | How to verify |
| --- | --- | --- |
| Normal controller on a chain-matched path | Usually yes if headers are enabled. | Test `200` and read final HTTP response. |
| Authentication redirect or `401` from security chain | Possibly, depending on order and how response is built. | Test unauthenticated endpoint access. |
| `403` from CSRF/authorization | Possibly, if the request enters the matching chain. | Intentionally send a request missing token/permission in tests. |
| Application `404`/`500` error page | Depends on filter chain, dispatcher, and exception handling. | Inspect each case individually. |
| Early rejection by HTTP firewall | May happen before standard header writers. | Compare against a valid request on the same route. |
| `502`/`503` error from gateway | Does not pass through backend Spring Security. | Check security header configuration at the gateway. |
| Static assets served by CDN | Does not hit backend if CDN serves directly. | Read actual response from the CDN. |

### 7.3. `204 No Content` and `HEAD`

Bodyless responses can still carry security headers. For `HEAD`, the server returns the resource's headers (depending on implementation) without sending a body; a commit point still exists. Never assume **headers only matter when there is an HTML body**. At the same time, do not assume `HEAD` results strictly represent `GET` if controllers, proxies, or CDNs handle the two methods differently.

## 8. Conflicts Caused by Multiple Writers, Chains, and Proxies

Correct **timing** is necessary but not sufficient. Multiple components may write the same header:

```mermaid
flowchart LR
    A[Spring Security header writers] --> D[Backend response]
    B[Controller / custom filter] --> D
    D --> E[Gateway / reverse proxy / CDN]
    C[Header rules at gateway] --> E
    E --> F[Headers finally seen by client]
```

**Example:** the Servlet chain emits `X-Frame-Options: DENY`, the controller sets `SAMEORIGIN`, and the gateway has a rule adding `DENY`. The result can be an overwrite or multiple values depending on `setHeader`/`addHeader` usage and infrastructure; browsers may enforce according to header-specific rules. The proper fix is to standardize who owns that policy.

**Another example:** the application emits two CSP policies. Browsers generally enforce **both** policies simultaneously, making the page more restricted; browsers do not choose the "most lenient" policy. Thus, attempting to override CSP at a proxy by *adding* another CSP header may fail to relax restrictions from the original policy.

For HSTS, a backend receiving plain HTTP behind a TLS-terminating gateway may omit `Strict-Transport-Security`. If the gateway itself emits HSTS on public HTTPS, check the client-received response and host/subdomain scope before deciding to emit at both places. Avoid trusting untrusted client-sent `X-Forwarded-Proto` headers.

## 9. Testing Header Write Timing: From Unit to Integration

### 9.1. Checking the Servlet Chain with MockMvc

Suppose a Servlet app has a `/jump` route redirecting to `/login`:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class RedirectController {

    @GetMapping("/jump")
    ResponseEntity<Void> jump() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/login"))
            .build();
    }
}
```

If `/jump` belongs to a security chain with header writers, you can verify the redirect still carries headers:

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
class RedirectHeadersServletTest {

    @Autowired MockMvc mvc;

    @Test
    void redirectStillCarriesSecurityHeader() throws Exception {
        mvc.perform(get("/jump"))
            .andExpect(status().isFound())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }
}
```

The example uses common Spring Boot 3.x test packages; check corresponding packages for other versions. The test is only meaningful when `/jump` actually passes through the chain and is not blocked earlier by another security rule. If expecting HSTS, simulate a secure request with `get("/jump").secure(true)`; however, MockMvc does **not** verify real TLS.

### 9.2. Checking the WebFlux Chain with WebTestClient

Suppose a WebFlux app has a public `/health` route and default or configured security headers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class WebFluxHeadersTest {

    @Autowired WebTestClient client;

    @Test
    void normalResponseCarriesSecurityHeader() {
        client.get().uri("/health").exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals("X-Content-Type-Options", "nosniff");
    }
}
```

If the `/health` handler does not exist or does not return `200`, adjust the route. For integration tests, instead of checking only one endpoint, test redirects, unauthenticated requests, and application-generated error responses. A mocked `WebTestClient` does not replace observing real HTTPS and reverse proxies.

### 9.3. Checking on a Live Environment

```bash
# Observe the actual HTTP response, including status and headers.
curl -sS -D - -o /dev/null https://app.example.test/health

# If direct backend access is allowed, compare against the public path.
curl -sS -D - -o /dev/null http://localhost:8080/health
```

On Windows, invoke `curl.exe` and use `-o NUL` where needed. Replace the host with your environment. To inspect redirects step-by-step, **do not** enable auto-follow redirects; read each `302` response and `Location` header. To verify HSTS, inspect valid HTTPS; using `curl -k` to read headers from a self-signed test server does not prove a browser will accept HSTS.

In DevTools **Network**, select the request and inspect **Response Headers**. For CSP, test loading an out-of-allowlist script or disallowed iframe to observe messages in **Console**. Network proves headers reached the browser, whereas runtime behavior/Console shows whether the browser enforced the policy.

### 9.4. Recommended Test Matrix

| Test case | Expectation to verify | Sign to investigate |
| --- | --- | --- |
| `200` with small body | Headers emitted before response completes. | Missing headers even though route hits the chain. |
| `302` redirect | Redirect response itself still follows policy. | Headers appear only on the target URL. |
| `401`/`403` | Policy appropriate for security/error responses. | Error handler builds response outside the chain. |
| `404`/`500` | Baseline headers per application architecture. | Container/proxy generates a different response. |
| `204` or `HEAD` | Headers observed despite empty body. | Special handler skips policy. |
| Streaming/SSE | Headers present before first chunk/event. | Attempting to set headers after stream starts. |
| HTTP vs. HTTPS | HSTS present on HTTPS; absence on HTTP may be right. | Backend fails to recognize secure requests. |
| Backend vs. CDN | Final policy values consistent. | Duplicated/overwritten headers at gateway. |
| Multiple security chains | Each URL gets the right chain's policy. | Matcher order or new chain altered routing. |

## 10. Diagnosing "Header Was Set, but Client Does Not See It"

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `setHeader` runs in `finally` but browser misses it | Handler already flushed or committed response before `finally`. | Move to `HttpSecurity.headers(...)`/writer in the right chain. |
| Header appears on small JSON but disappears on stream | Stream response committed early. | Prepare headers before sending the first chunk. |
| WebFlux `doFinally` writes header with no effect | Callback runs after response already completed/cancelled. | Register `beforeCommit` early or configure in `ServerHttpSecurity`. |
| `beforeCommit` does not run as expected | Registered too late or response deviates from expected lifecycle. | Register while filter still controls exchange; test live response. |
| Firewall-rejected request lacks headers | Rejection occurred before header-writing filter. | Identify rejecting component and compare with valid control request. |
| Redirect has different headers from target page | Each response/host passes through different chain/infra. | Inspect each response and origin individually. |
| HSTS missing on HTTP backend | HSTS writer normally applies only to secure requests. | Check public HTTPS, trusted forwarding headers, and gateway. |
| CSP present on response but script still runs | CSP is Report-Only, or directive does not block that source. | Check header name, policy, and Console; test a truly disallowed source. |
| CORS error despite full security headers | Incorrect CORS preflight/origin/method/credentials. | Inspect `OPTIONS` and `Access-Control-*`; CSP does not replace CORS. |
| POST `403` mistaken for CSP | Missing CSRF token or insufficient permissions. | Check `CsrfFilter`/`CsrfWebFilter`, session, and auth. |
| Duplicate `Content-Security-Policy` or `X-Frame-Options` | Two writers, controller, and proxy all writing. | Establish policy ownership; inspect response across each layer. |
| Headers changed after upgrading Spring Security | APIs/defaults/chains changed by version or new config. | Identify runtime dependencies and consult exact version docs. |

A good investigation starts from **URL + method + status + scheme + commit timing**, then traces back to filters/writers. Never treat a log line saying "called `setHeader`" as proof that the client received the header.

## 11. Scenario-Based Thinking Exercises

**Scenario A — A Servlet filter writing after the controller.** A filter sets `Content-Security-Policy` after `chain.doFilter(...)`. On a 2 KB page, CSP appears; on a 500 MB file download, it disappears. Explanation: the small page stayed buffered, whereas the large file committed; move CSP into a Spring Security header writer.

**Scenario B — Login redirect.** A user visits `/account` and gets a `302` to `/login`. Verification: inspect headers on both the `302` and the `200` at login. The two responses may be served by different chains or hosts, so verify each response individually.

**Scenario C — SSE in WebFlux.** A handler returns an unending `Flux<ServerSentEvent<?>>`. A developer waits for `doFinally` to add `X-Frame-Options`. Prediction: by the time the callback fires, the stream's headers were sent long ago; configure the writer in the security chain or register `beforeCommit` before the stream begins.

**Scenario D — CSRF and security headers.** A POST missing a CSRF token returns `403`, and the browser still receives `nosniff`, HSTS, and CSP. Explanation: headers were written onto the response, while rejecting the POST is CSRF protection's job; these are two independent defense layers.

**Scenario E — Gateway emitting `503`.** The Spring Security backend never receives the request because the service is unavailable; the gateway returns `503` without CSP/HSTS. Inspect header policies at the gateway for error pages and TLS state, rather than only editing the backend `HeaderWriterFilter`.

**Scenario F — HSTS preload.** A team wants to strengthen HSTS with `includeSubDomains; preload`. Before rollout, verify HTTPS across all related subdomains and understand long-term implications; the issue is not merely writing the header before commit.

**Scenario G — Late `beforeCommit` registration.** A WebFlux handler already emitted the first chunk before calling `beforeCommit(...)`. Prediction: the callback may no longer get a chance to execute for that response; register early in a filter/handler before producing the body.

**Scenario H — Multiple CSP policies.** The backend emits `script-src 'self'`, and the proxy adds another CSP to allow a CDN. The CDN script is still blocked. Explanation: browsers can enforce multiple CSP policies simultaneously; fix the source emitting the restrictive policy and design a unified policy.

## 12. Production Deployment Principles

1. **Place policies at the right response-management layer.** Servlet uses `HttpSecurity.headers(...)`/`HeaderWriterFilter`; Reactive uses `ServerHttpSecurity.headers(...)`/`ServerHttpHeadersWriter`.
2. **Prepare headers before commit.** Use writers or `beforeCommit` for special cases; do not rely on callbacks after a handler flushes or a stream ends.
3. **Distinguish commit from body completion.** Streaming, SSE, file downloads, and bodyless responses show how far apart these two milestones can be.
4. **Understand special response paths.** Redirects, authentication errors, CSRF `403`s, container errors, firewall rejections, and gateway errors may follow different paths.
5. **Never rely blindly on a single header-writing spot.** Check controllers, the framework, and proxies/CDNs; avoid duplicating or overwriting security headers.
6. **Test from low to high.** Unit test commit/writers, integration test chains with MockMvc/WebTestClient, then observe public HTTPS with a browser.
7. **Keep defense layers within their true responsibilities.** CSP does not replace CORS; HSTS does not replace TLS; security headers do not replace CSRF, authorization, sessions, or the HTTP firewall.

### References

- [Spring Security Reference — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security API — HeaderWriterFilter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/header/HeaderWriterFilter.html)
- [Spring Security API — ServerHttpHeadersWriter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/header/ServerHttpHeadersWriter.html)
- [Spring Security API — HttpHeaderWriterWebFilter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/header/HttpHeaderWriterWebFilter.html)
- [Spring Framework API — ServerHttpResponse](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/server/reactive/ServerHttpResponse.html)
- [Jakarta Servlet API — HttpServletResponse](https://jakarta.ee/specifications/servlet/)
- [MDN — HTTP messages and response structure](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Messages)
