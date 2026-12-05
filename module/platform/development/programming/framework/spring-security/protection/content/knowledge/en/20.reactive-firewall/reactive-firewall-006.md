# ServerExchangeRejectedException and the Error Flow

## 1. Context: An HTTP 400 Is Not Always the Same Error

A Spring WebFlux application protected by Spring Security has `/public/**`, `/api/**`, and `/admin/**` endpoints. A typical user accesses:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <test-token>
```

Meanwhile, an abnormal request might look like:

```http
TRACE /api/profile HTTP/1.1
Host: api.example.com
```

or a path containing suspicious sequences such as `/api/../admin`, `/api;mode=1/profile`, or `/api%2Fprofile`. Spring Security Reactive needs to **block requests likely to cause discrepancies during HTTP/path parsing** before the router and authorization reach different decisions.

With the Reactive firewall API, `StrictServerWebExchangeFirewall` can emit `ServerExchangeRejectedException` when a rule is violated. `WebFilterChainProxy` forwards that error to `ServerExchangeRejectedHandler`; the default handler `HttpStatusExchangeRejectedHandler` returns **HTTP 400 Bad Request**.

However, an HTTP 400 can also originate from Netty, a CDN, a reverse proxy, or controller validation. Without understanding the error flow, operators easily relax the firewall unnecessarily, misconfigure handlers, or mistake an authentication `401` / authorization `403` error for a request-path error.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers HTTP and browser defense layers in Spring Security—from CSRF, CORS, security headers, CSP, HSTS, and HTTP firewall to sessions—for both Servlet and Reactive. Here, the focus is **`ServerExchangeRejectedException` and the complete Reactive firewall error flow**, including HTTP response design, observability, testing, and resolving conflicts with other protection layers.

### Learning Objectives

After this lesson, you will be able to:

1. Identify the exception type, package, constructor, and version scope of `ServerExchangeRejectedException`.
2. Explain the sequence `getFirewalledExchange → select SecurityWebFilterChain → error handler` in `WebFilterChainProxy`.
3. Distinguish firewall rejections from parsing errors, authentication failures, access denied, CSRF failures, WebFlux 404/405, and business exceptions.
4. Configure `ServerExchangeRejectedHandler` via a Bean, or write an implementation returning minimal error JSON without leaking dangerous URLs/headers.
5. Write unit tests with `StepVerifier`, proxy tests with mock exchanges, integration tests with `WebTestClient`, and HTTP tests through a gateway.
6. Design logs/metrics with incident codes and rate limits without recording credentials or malicious raw payloads.
7. Diagnose 400/404/401/403 across systems with multiple security chains, Netty, and reverse proxies.
8. Know when **not** to relax `StrictServerWebExchangeFirewall` setters.

## 2. Four APIs to Distinguish

These components reside in Reactive's `org.springframework.security.web.server.firewall` package:

| API | Kind | Responsibility |
| --- | --- | --- |
| `ServerWebExchangeFirewall` | Interface | Inspects and optionally wraps a `ServerWebExchange` |
| `StrictServerWebExchangeFirewall` | Implementation | Rejects suspicious requests with `ServerExchangeRejectedException` |
| `ServerExchangeRejectedException` | `RuntimeException` | Signals that an exchange was rejected by the firewall |
| `ServerExchangeRejectedHandler` | Interface | Converts the rejection event into `Mono<Void>` response processing |
| `HttpStatusExchangeRejectedHandler` | Implementation | Returns a specific HTTP status; defaults to 400 |

`ServerExchangeRejectedException` has the shape:

```java
package org.springframework.security.web.server.firewall;

// API type summary: this is not verbatim source code.
public class ServerExchangeRejectedException extends RuntimeException {
    public ServerExchangeRejectedException(String message) {
        super(message);
    }
}
```

Javadoc states the class's purpose is to signal that a `ServerWebExchange` was rejected. It is **not** an `AuthenticationException`, `AccessDeniedException`, or `ResponseStatusException`. Nor is it Spring Security Servlet's `RequestRejectedException`.

### 2.1. Spring Security Version

Current documentation/Javadoc lists **`Since: 6.4`** for `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall`, `ServerExchangeRejectedException`, and `ServerExchangeRejectedHandler` on the modern Reactive API branch. Therefore, examples in this lesson assume **Spring Security 6.4+** as the operating baseline.

However, some Javadoc pages for older **5.7.x patch releases** also list corresponding classes with a different milestone due to backporting. Thus, do not make an absolute claim that *every* 5.x release lacks these class names. Verify **the resolved jar, API signatures, and actual configuration**, rather than inferring backward solely from the Spring Boot version or `current` Javadoc.

| Situation | How to Handle |
| --- | --- |
| Running 6.4+ | Cross-check Javadoc for the exact minor/patch version and test Bean wiring |
| Running 6.0–6.3 | Do not assume current APIs and handler mechanisms apply; inspect the actual jar |
| Using a backported 5.x release | Check the specific class, setters, and Bean mechanism of that patch |
| Import compiles but custom handler is never called | Inspect the running `WebFilterChainProxy`/security configuration |
| Boot app has both MVC and WebFlux | Check the actual runtime: it may be running on the Servlet stack |

This lesson uses Java 17+ per modern Spring Security examples. Never run Reactive examples by mistakenly importing `org.springframework.security.web.firewall.RequestRejectedException` (Servlet).

## 3. Successful Request Flow vs. Firewall-Rejected Flow

```mermaid
flowchart TD
    A["HTTP client"] --> B["Gateway / Proxy / HTTP server"]
    B --> C["WebFilterChainProxy.filter"]
    C --> D["firewall.getFirewalledExchange(exchange)"]
    D --> E{"Does firewall return Mono with exchange?"}
    E -- "Yes" --> F["Find first matching SecurityWebFilterChain"]
    F --> G{"Chain matched?"}
    G -- "Yes" --> H["Run security WebFilters"]
    G -- "No" --> I["Delegate to original WebFilterChain"]
    H --> J["Handler / Service"]
    I --> J
    E -- "Error: ServerExchangeRejectedException" --> K["onErrorResume by exception type"]
    K --> L["ServerExchangeRejectedHandler.handle(originalExchange, ex)"]
    L --> M["HTTP response: typically 400"]
```

**Order is critical:** The firewall runs before `SecurityWebFilterChain` selection. A request blocked at this step normally does not reach the controller, does not run the selected chain's WebFilters, and does not reach the service for owner/tenant checks.

### 3.1. Success Sequence

1. The HTTP server constructs a `ServerWebExchange` from the parsed request.
2. `WebFilterChainProxy.filter(exchange, chain)` invokes `firewall.getFirewalledExchange(exchange)`.
3. The firewall determines whether the request satisfies its rules.
4. If valid, `Mono<ServerWebExchange>` emits the inspected/wrapped exchange.
5. The proxy tests each `SecurityWebFilterChain.matches(firewalledExchange)` and selects **the first matching chain**.
6. The selected chain's WebFilters process authentication, authorization, CSRF, security headers, etc.
7. If authorized, the request reaches the handler/service.

**If no chain matches**, the proxy may delegate onward to the original chain without applying security filters from the configured chains. This is a **missing coverage** risk, not automatic firewall `denyAll`. The design requires an appropriate catch-all chain or rules covering every sensitive URL.

### 3.2. Rejection Sequence

1. The firewall emits a `ServerExchangeRejectedException` instead of a valid exchange.
2. The Reactor publisher switches to the error path.
3. `WebFilterChainProxy` applies `onErrorResume(ServerExchangeRejectedException.class, ...)`.
4. The proxy calls `exchangeRejectedHandler.handle(originalExchange, exception)`.
5. The handler builds the error response. Default HTTP status is **400**.
6. When the handler completes successfully, the proxy's `Mono<Void>` completes normally without necessarily propagating exceptions downstream.

If `ServerExchangeRejectedHandler` **itself emits an error**, the new error may continue propagating. Never assume `onErrorResume` swallows every `Throwable` or recovers automatically once a response has been committed.

### 3.3. Pseudocode Compared to Source

The flow below is **paraphrased for learning** from current `WebFilterChainProxy`, not a verbatim source copy:

```java
Mono<Void> filter(ServerWebExchange original, WebFilterChain downstream) {
    return firewall.getFirewalledExchange(original)
        .flatMap(checked ->
            chooseSecurityChainThenFilter(checked, downstream))
        .onErrorResume(ServerExchangeRejectedException.class, ex ->
            rejectedHandler.handle(original, ex).then(Mono.empty()));
}
```

Key takeaways:

- The handler is invoked with the **original exchange**, not necessarily the firewalled exchange.
- `onErrorResume` attaches to the entire upstream publisher, so operator-wise it catches **that exception type** if emitted anywhere upstream; its design intent is handling firewall rejections.
- **Never throw `ServerExchangeRejectedException` yourself from a controller for business errors**: use `ResponseStatusException`, validation, or layer-appropriate error handling. Throwing the same exception downstream may, depending on the pipeline, get caught as a firewall rejection and distort observability.
- The default handler does not re-invoke the firewall or run authentication.
- When rejection occurs before chain selection, do not assume response security headers added by a chain have been applied.

## 4. What Causes StrictServerWebExchangeFirewall to Reject a Request?

`StrictServerWebExchangeFirewall` prioritizes blocking requests likely to cause parser/matcher discrepancies or containing disallowed characters. Notable categories:

| Category | Illustrative Input | Reason |
| --- | --- | --- |
| Unusual HTTP method | `TRACE /api/profile` | Mitigates XST and HTTP verb tampering |
| Unnormalized URL | `/secure/../admin`, `/secure//admin` | Prevents matchers and routers from interpreting paths differently |
| Semicolon | `/secure;role=user/admin` | Path parameters can skew matching |
| Encoded slash | `%2F` | Separator decoded differently at another layer |
| Encoded percent | `%25` | Risk of double decoding |
| Backslash | `\` or `%5C` | Some components treat it as a separator |
| Encoded Null/CR/LF | `%00`, `%0D`, `%0A` | Control characters and ambiguity |
| Hostname | Host failing configured predicate if enabled | Limits abnormal host routing |
| Header name/value | Control or undefined codepoint | Protects against invalid inputs |
| Parameter name | Control or undefined codepoint | Reduces ambiguity |
| Parameter value | Fails custom predicate | Defaults to **allow** for this predicate |

These cases are **examples to test**, not a guarantee every raw payload reaches the firewall: Reactor Netty, HTTP clients, or proxies may normalize/reject earlier.

### 4.1. Default Permitted HTTP Methods

Spring Security Reactive documentation lists:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

`TRACE` is absent from the default set. When customizing the method allowlist, consider `OPTIONS` for CORS preflight and `HEAD` for metadata/resources. Allowing a method at the firewall **does not** mean the handler permits it or the user is authorized.

### 4.2. Do Not Fix Errors by Disabling the Firewall

Do not use these options simply to avoid HTTP 400:

```java
// Anti-pattern illustration ONLY: NEVER use in production configuration.
firewall.setUnsafeAllowAnyHttpMethod(true);

// ServerWebExchangeFirewall.INSECURE_NOOP
// is a no-check firewall option and is not recommended.
```

If a URL containing `%2F` or `;` is rejected, revisit URI/matrix variable design, parser/proxy behavior, and test security matchers. Only open a narrow exception when genuinely needed and tested.

## 5. Testing the Exception Independently of HTTP Status

Firewall-level errors can be verified with `StepVerifier` without starting an HTTP server.

### 5.1. Testing a Valid Request

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class ReactiveFirewallAcceptTest {

    @Test
    void normalGetPasses() {
        var firewall = new StrictServerWebExchangeFirewall();
        var request = MockServerHttpRequest.get("/public/ping").build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .assertNext(checked ->
                assertEquals(HttpMethod.GET,
                    checked.getRequest().getMethod()))
            .verifyComplete();
    }
}
```

For a valid request, the publisher emits **one exchange** and completes without throwing an exception.

### 5.2. Testing a Blocked Request Method

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class ReactiveFirewallRejectionTest {

    @Test
    void traceEmitsServerExchangeRejectedException() {
        var firewall = new StrictServerWebExchangeFirewall();
        var request = MockServerHttpRequest
            .method(HttpMethod.TRACE, "/public/ping")
            .build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

This **verifies the exception type** right at the firewall. It does not verify the HTTP response status because `WebFilterChainProxy` and `ServerExchangeRejectedHandler` are **absent** in this direct test.

### 5.3. Testing Semicolons

```java
var firewall = new StrictServerWebExchangeFirewall();

var request = MockServerHttpRequest
    .get("/public;mode=debug/ping")
    .build();

StepVerifier.create(firewall.getFirewalledExchange(
        MockServerWebExchange.from(request)))
    .expectError(ServerExchangeRejectedException.class)
    .verify();
```

This snippet belongs inside a test method with imports similar to section 5.2. If `setAllowSemicolon(true)` is enabled or an HTTP/mock parser strips semicolons before the firewall, the result will differ. **Always test the exact running version/configuration.**

## 6. Default Handler: HttpStatusExchangeRejectedHandler

Javadoc confirms:

```java
new HttpStatusExchangeRejectedHandler();
```

uses HTTP **400**.

The constructor allows changing the status:

```java
new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND);
```

`HttpStatusExchangeRejectedHandler` implements `ServerExchangeRejectedHandler`, with the signature:

```java
Mono<Void> handle(
    ServerWebExchange exchange,
    ServerExchangeRejectedException exception);
```

**Do not assume a default JSON body or `ProblemDetail` structure.** Its documented purpose is sending the status; if the API contract requires a specific error body, configure a custom handler and test it.

### 6.1. Independent Unit Test of the Default Handler

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.test.StepVerifier;

class RejectedHandlerUnitTest {

    @Test
    void defaultHandlerProducesBadRequest() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        var handler = new HttpStatusExchangeRejectedHandler();

        StepVerifier.create(handler.handle(
                exchange,
                new ServerExchangeRejectedException("test rejection")))
            .verifyComplete();

        assertEquals(
            HttpStatus.BAD_REQUEST,
            exchange.getResponse().getStatusCode());
    }

    @Test
    void handlerCanUseConfiguredNotFoundStatus() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        var handler =
            new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND);

        StepVerifier.create(handler.handle(
                exchange,
                new ServerExchangeRejectedException("test rejection")))
            .verifyComplete();

        assertEquals(
            HttpStatus.NOT_FOUND,
            exchange.getResponse().getStatusCode());
    }
}
```

Constructing a test exception in a unit test to **invoke the handler directly** is valid. Never use `ServerExchangeRejectedException` as a business exception in production controllers.

### 6.2. Why Is 400 Reasonable?

An HTTP request with an ambiguous URI/method/header fails server-side requirements; 400 helps clients/gateways classify input errors before demanding user login. Still, 400 is not exclusive proof that the strict firewall rejected it; an upstream parser may also return 400.

Some organizations prefer returning **404** for suspicious URLs to avoid leaking distinct signals. This is configurable, yet requires care: 404 can also mean a missing route, making operations harder to distinguish without metrics/traces. Never change the status to hide wiring bugs.

## 7. Configuring the Rejected Handler in Spring WebFlux

Per the Spring Security Reactive reference, the standard approach is exposing a `ServerExchangeRejectedHandler` Bean.

### 7.1. Keeping Default 400: No Separate Bean Needed

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
```

Using standard integration with the Reactive firewall API, requests rejected by the strict firewall are turned into HTTP 400 by `WebFilterChainProxy`'s default handler. The security rules above only illustrate **authorization**, not configuration enabling a specific exception type.

### 7.2. Customizing Status via a Bean

If the API contract specifies `404` for firewall rejections:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class RejectedRequestConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return new HttpStatusExchangeRejectedHandler(
            HttpStatus.NOT_FOUND);
    }
}
```

This is an **alternative** to default behavior; do not create another unused `HttpStatusExchangeRejectedHandler` Bean at the same time.

Notes:

- The configuration must load into the **Reactive ApplicationContext** hosting `WebFilterChainProxy`.
- If the app builds its proxy manually or uses another version, verify the Bean is actually attached.
- Changing the status does not alter `StrictServerWebExchangeFirewall` predicates.
- Receiving `404` from this handler does not mean every `404` in the app comes from the firewall.
- Older branches may have different Bean integration mechanisms; verify with integration tests rather than trusting Bean names.

### 7.3. The Status Handler Is Not a Security Filter

`ServerExchangeRejectedHandler` is not a `WebFilter` to register via `ServerHttpSecurity.addFilterAt(...)`. The handler is invoked by the proxy when it catches the matching exception type. Registering a global WebFilter to catch every `400` is not equivalent.

## 8. Writing a Custom ServerExchangeRejectedHandler That Leaks No Request Data

A JSON API may want a predictable response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_http_request"}
```

**Do not** echo `exception.getMessage()` or the raw URL/header/path into the error JSON. They may contain control payloads, tokens, or internal details. For firewall errors, client responses should be terse and minimally detailed.

### 8.1. Implementation with Fixed JSON

```java
import java.nio.charset.StandardCharsets;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class SafeJsonRejectedHandler
        implements ServerExchangeRejectedHandler {

    private static final byte[] BODY =
        "{\"error\":\"invalid_http_request\"}"
            .getBytes(StandardCharsets.UTF_8);

    @Override
    public Mono<Void> handle(
            ServerWebExchange exchange,
            ServerExchangeRejectedException rejected) {

        ServerHttpResponse response = exchange.getResponse();

        // Cannot reliably alter status/headers once the response
        // is already committed. Do not attempt writing another body then.
        if (response.isCommitted()) {
            return Mono.empty();
        }

        response.setStatusCode(HttpStatus.BAD_REQUEST);
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);
        response.getHeaders().set(HttpHeaders.CACHE_CONTROL, "no-store");

        return response.writeWith(Mono.fromSupplier(() ->
            response.bufferFactory().wrap(BODY)));
    }
}
```

Here:

- The body is a **constant**, containing no violation details or client input.
- `no-store` prevents HTTP caches from storing error bodies.
- `MediaType.APPLICATION_JSON` accurately reflects the returned bytes.
- `Mono<Void>` is returned from `response.writeWith(...)`: never call `subscribe()` manually.
- `response.isCommitted()` is checked to avoid writing headers/body after response start, though late commits from races can still occur; test and observe appropriately.
- Do not abuse `isCommitted()` to silently mask serious downstream errors; maintain telemetry at another layer.

**Example limitation:** An exception from the early-pipeline firewall normally occurs before response commit. If a downstream WebFilter/controller manually throws the same exception **after sending a body**, the handler cannot guarantee switching to clean 400/JSON. Never use this exception for business errors.

### 8.2. Registering the Implementation as a Bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class JsonRejectionConfiguration {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return new SafeJsonRejectedHandler();
    }
}
```

This is an **alternative** to the `404`-returning Bean in section 7.2. Specify one consistent error policy in the ApplicationContext to avoid ambiguity.

### 8.3. If No Error Body Is Needed: Simpler Is Better

Returning the default status with `HttpStatusExchangeRejectedHandler` is usually sufficient and requires less code. Write a custom handler only when an explicit JSON/telemetry contract requires it; custom code increases testing responsibilities for content type, response commit, encoding, caching, and error handling.

## 9. Classifying 400 / 401 / 403 / 404 / 405 and Error Sources

A common mistake: labeling every failed request "blocked by firewall." Instead, distinguish:

| Status / Situation | Possible Source | Is It `ServerExchangeRejectedException`? |
| --- | --- | --- |
| `400` with suspicious path | Reactive firewall, Netty, gateway | **Possibly**, must verify |
| `400` from DTO/Bean Validation | WebFlux handler/controller | Usually **no** |
| `401` | Authentication entry point | Usually **no** |
| `403` | Access denied, CSRF failure, policy | Usually **no** |
| `404` | No matching route, or custom rejected handler | Possibly, but do not infer solely from status |
| `405` | Handler does not support method | Not firewall by default |
| `415` | Unsupported media type/consumes | Not a firewall method rejection |
| `429` | Rate limiter/gateway | Not the firewall itself |
| `502`/`503` | Proxy/upstream | Does not prove a Spring error |
| Network reset | HTTP parser/server closed connection | Spring may not have received the request |

### 9.1. Examples: TRACE, POST, and DELETE

- `TRACE /public/ping`: default strict firewall disallows the method; can reject early.
- `POST /public/ping`: POST is in the firewall allowlist, yet a handler with only `@GetMapping` may return 405. If CSRF is enabled and the request lacks a token, it may return 403 before reaching the handler.
- `DELETE /api/documents/1`: DELETE is in the firewall allowlist, yet authorization and business services must decide who may delete.
- `GET /api/private/me` without credentials: valid URL/method, passes the firewall; Spring Security may return 401 or redirect to login depending on authentication mechanism.
- `GET /api/private/me` authenticated but lacking permission: may return 403.
- `GET /api/private/does-not-exist` with valid auth: handler may return 404.

**The firewall determines request-shape acceptability, not resource access permissions.**

### 9.2. Do Not Mix Servlet and Reactive Exceptions

| Aspect | Reactive / WebFlux | Servlet / MVC |
| --- | --- | --- |
| Firewall interface | `ServerWebExchangeFirewall` | `HttpFirewall` |
| Strict implementation | `StrictServerWebExchangeFirewall` | `StrictHttpFirewall` |
| Rejection exception | `ServerExchangeRejectedException` | `RequestRejectedException` |
| Exception handler | `ServerExchangeRejectedHandler` | `RequestRejectedHandler` |
| Default HTTP status handler | `HttpStatusExchangeRejectedHandler` | `HttpStatusRequestRejectedHandler` |
| Security proxy | `WebFilterChainProxy` | `FilterChainProxy` |
| Request abstraction | `ServerWebExchange` | `HttpServletRequest` |
| Testing | StepVerifier, WebTestClient | MockMvc, Servlet filter tests |

Do not import `org.springframework.security.web.firewall.RequestRejectedException` into a Reactive handler expecting it to catch WebFlux errors.

## 10. Error Flow with Multiple SecurityWebFilterChain Beans

Suppose a system has:

- Chain 1: `/api/**` using bearer authentication.
- Chain 2: `/admin/**` using admin role.
- Chain 3: remaining URLs using sessions and default-deny.

`StrictServerWebExchangeFirewall` runs **before** the proxy selects a chain:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as WebFilterChainProxy
    participant F as StrictServerWebExchangeFirewall
    participant H as RejectedHandler
    participant S as Security chains
    C->>P: TRACE /api/profile
    P->>F: getFirewalledExchange
    F-->>P: ServerExchangeRejectedException
    P->>H: handle(originalExchange, exception)
    H-->>C: HTTP 400 (default)
    Note over S: Neither API nor Admin chain is selected for this request
```

A valid `GET /api/profile` request is accepted by the firewall first, then selects the API chain. If no chain matches, the request may proceed without passing through defined security filters; a catch-all policy is required.

**Consequence for error handling:** A standard `ServerExchangeRejectedHandler` Bean applies at the proxy level, not per API chain. Thus, do not assume you can return JSON for `/api/**` and HTML for the website via the selected chain when the firewall already rejected **before chain selection**. If the product strictly requires differentiated responses, place simple, safe logic in the handler based on trustworthy info without creating bypasses by parsing suspicious raw paths.

## 11. Reactor Semantics: Never Use Exceptions for Business Flow Control

`ServerWebExchangeFirewall#getFirewalledExchange` returns `Mono<ServerWebExchange>`. Understand the difference among three outcomes:

| Reactor Signal | Meaning |
| --- | --- |
| `onNext(firewalledExchange)` then `onComplete` | Firewall accepted the exchange |
| `onError(ServerExchangeRejectedException)` | Firewall rejected per rules |
| `onError(other exception)` | Different error; not the default rejection path |

`WebFilterChainProxy` specifically filters for `ServerExchangeRejectedException.class`. Not every server exception gets converted to 400.

### 11.1. Do Not Use Synchronous `try/catch` Assuming It Catches All Mono Errors

This is the **wrong** way to try catching Reactive errors:

```java
try {
    Mono<ServerWebExchange> result =
        firewall.getFirewalledExchange(exchange);
    // Mono may emit the error only upon subscription.
} catch (ServerExchangeRejectedException ex) {
    // Not guaranteed to execute for errors emitted on the publisher.
}
```

Proper Reactor testing uses:

```java
StepVerifier.create(firewall.getFirewalledExchange(exchange))
    .expectError(ServerExchangeRejectedException.class)
    .verify();
```

The goal is verifying the **terminal signal**, not merely constructing the `Mono`.

### 11.2. Do Not Call `subscribe()` Inside the Handler

Wrong:

```java
// Avoid: breaks pipeline error/cancel/backpressure propagation.
response.setComplete().subscribe();
return Mono.empty();
```

Right:

```java
return response.setComplete();
```

Or when writing bytes:

```java
return response.writeWith(Mono.just(dataBuffer));
```

By returning the publisher, the framework manages subscription, lifecycle, and error propagation.

### 11.3. What If the Handler Errors?

If a custom handler throws or returns `Mono.error(...)`, the proxy cannot guarantee a valid error response was sent. You should:

- Keep the handler minimal, without depending on external HTTP/database services to decide a 400.
- Avoid blocking operations on the event loop.
- Avoid waiting for an external log/metrics call before sending the response.
- Test I/O failure or response-already-committed cases if the implementation writes a body.
- Maintain safe infrastructure-level telemetry rather than relying solely on response bodies.

## 12. Filter Order and Which Layer Blocked the Request?

A request can be rejected **before reaching Spring Security**:

```mermaid
flowchart LR
    A["Client"] --> B["CDN/WAF"]
    B --> C["Reverse proxy"]
    C --> D["Reactor Netty / HTTP parser"]
    D --> E["WebFilterChainProxy + Reactive firewall"]
    E --> F["Security WebFilters"]
    F --> G["Controller"]
```

If a gateway receives `GET /a/../b` and normalizes it to `GET /b`, Spring inspects only the forwarded path. If Netty rejects an invalid HTTP header, `ServerExchangeRejectedException` **never appears** in Spring. If the firewall rejects, the controller/security chain has not run. If the request passes the firewall yet lacks a token, authentication handles it.

### 12.1. Layer-by-Layer Debugging

1. Use a test ID and record the exact request-target/method sent.
2. Check whether the CDN/WAF rejected or rewrote the request.
3. Check whether the HTTP server accepted the request to create a `ServerWebExchange`.
4. Check whether `WebFilterChainProxy` and the rejected handler were invoked.
5. If not rejected, inspect the selected security chain and authn/authz result.
6. If it reached the controller, inspect validation/business exception handlers.
7. Never take `HTTP 400` as proof that a strict firewall rule triggered.

### 12.2. Why `curl --path-as-is` Is Useful but Insufficient

In an authorized test environment:

```bash
curl -i --path-as-is \
  'http://localhost:8080/api/../admin/users'

curl -i --path-as-is \
  'http://localhost:8080/api;v=1/profile'

curl -i --path-as-is \
  'http://localhost:8080/api%2Fprofile'

curl -i -X TRACE \
  'http://localhost:8080/public/ping'
```

`--path-as-is` prevents curl from collapsing `..` segments automatically. It **does not guarantee** the proxy/HTTP server preserves the path or handles errors identically across versions. For authorization tests, the objective is ensuring unauthorized access is impossible and identifying the rejecting layer, not demanding 400 for every payload.

Never run these tests outside authorized environments or place real tokens/cookies into logs.

## 13. Testing at WebFilterChainProxy: Exception Converted to Status

Direct firewall tests in section 5 prove the exception type. A proxy-level test is needed to confirm **the handler is called** and downstream does not execute when a request is blocked.

### 13.1. Proxy Using the Default Handler

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Collections;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.WebFilterChainProxy;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveProxyRejectTest {

    @Test
    void rejectedTraceDoesNotReachDownstream() {
        var proxy = new WebFilterChainProxy(
            Collections.<SecurityWebFilterChain>emptyList());

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.TRACE, "/public/ping")
                .build());

        AtomicBoolean downstreamCalled = new AtomicBoolean();
        WebFilterChain downstream = ex -> {
            downstreamCalled.set(true);
            return Mono.empty();
        };

        StepVerifier.create(proxy.filter(exchange, downstream))
            .verifyComplete();

        assertEquals(HttpStatus.BAD_REQUEST,
            exchange.getResponse().getStatusCode());
        assertFalse(downstreamCalled.get());
    }
}
```

Because there are no security chains in this proxy test, a **valid** request would delegate downstream; `TRACE`, however, is rejected by the default strict firewall before chain selection happens.

### 13.2. Setting a Custom Handler to Verify Wiring

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Collections;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.WebFilterChainProxy;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveProxyCustomStatusTest {

    @Test
    void customHandlerReturnsNotFound() {
        var proxy = new WebFilterChainProxy(
            Collections.<SecurityWebFilterChain>emptyList());

        proxy.setExchangeRejectedHandler(
            new HttpStatusExchangeRejectedHandler(
                HttpStatus.NOT_FOUND));

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.TRACE, "/public/ping")
                .build());

        StepVerifier.create(proxy.filter(exchange, ex -> Mono.empty()))
            .verifyComplete();

        assertEquals(
            HttpStatus.NOT_FOUND,
            exchange.getResponse().getStatusCode());
    }
}
```

This is a proxy-level test, **not proof that Spring Boot auto-configuration picked up the Bean in the ApplicationContext**. Production code should expose Beans per the reference and add integration tests.

### 13.3. Testing "No Matching Chain" Differs from Firewall Rejection

Create a `SecurityWebFilterChain` whose `matches(exchange)` returns `Mono.just(false)` and send a valid `GET`. Downstream may be invoked; do not mistake "firewall enabled" for a default mechanism protecting all URLs. In real applications, add a catch-all chain with `denyAll()` and test that no sensitive route falls outside scope.

## 14. WebTestClient: Verifying ApplicationContext and Actual Responses

Create a public test endpoint:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class PublicPingController {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

With Spring Boot WebFlux including `spring-boot-starter-test`, `spring-security-test`, `@EnableWebFluxSecurity`, and a `SecurityWebFilterChain`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.HttpMethod;
import org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class FirewallRejectionWebFluxTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient().build();
    }

    @Test
    void validGetWorks() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void traceIsRejectedByDefaultHandler() {
        client.method(HttpMethod.TRACE).uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

This test assumes **the default 400 handler** and that requests reach `WebFilterChainProxy`. If the application declares the custom `404` Bean from section 7.2, update assertions accordingly. If a mock/server parses the request before the firewall and returns a distinct error, distinguish via telemetry/direct tests.

### 14.1. Testing a Custom JSON Handler

If the application context registers `SafeJsonRejectedHandler` from section 8 instead of the default:

```java
client.method(HttpMethod.TRACE)
    .uri("/public/ping")
    .exchange()
    .expectStatus().isBadRequest()
    .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
    .expectHeader().valueEquals(
        "Cache-Control", "no-store")
    .expectBody()
    .jsonPath("$.error").isEqualTo("invalid_http_request");
```

This is a test snippet placed inside a class with a `client` field as in section 14; import `org.springframework.http.MediaType`. It assumes the `SafeJsonRejectedHandler` Bean is registered and `WebTestClient` runs through security integration.

**Do not** compare error JSON against `exception.getMessage()`, because the goal is not returning dangerous input details to the client.

### 14.2. Confirming the Bean Truly Takes Effect

A test that merely checks the Bean class in the context is **insufficient** to prove the proxy uses it. Convincing evidence includes:

1. The `ServerExchangeRejectedHandler` Bean is registered.
2. A firewall-rejected request yields the altered response configured by the Bean (e.g., 404 status or JSON body).
3. The handler can be observed in tests via a mock/spy if needed, without relying on messages containing sensitive data.
4. End-to-end tests through Netty/gateway confirm the real rejection point and that the proxy does not alter responses against policy.

## 15. Safe Logging and Observability

Firewall rejections can occur on requests containing **CR/LF, encoded control characters, abnormal URL paths, dangerous headers, or spoofed Host headers**. Logging inputs verbatim can cause log injection, leak bearer tokens or cookies, or generate massive log volume during continuous scans.

### 15.1. What Should Be Logged?

| Data | Should Log? | Notes |
| --- | --- | --- |
| Timestamp, environment, service | Yes | For correlation |
| Controlled request ID / tracing ID | Yes | Never use unvalidated raw user-supplied IDs |
| Rejecting layer (edge/Netty/firewall) | Yes | To classify error source |
| Returned HTTP status | Yes | 400/404 per policy |
| Rejection counter metric | Yes | Attach low-cardinality labels |
| Normalized route template or rule group | Yes, if safely determinable | Do not log abnormal raw paths |
| Verbatim exception message | **No** in routine logs | May contain raw input/request details |
| `Authorization`, `Cookie`, tokens | **No** | Sensitive data |
| Raw URI/query/header values | Avoid | May contain payloads, PII, and control chars |
| Stack trace for every rejected request | Avoid | Causes log flooding; sample when needed |

### 15.2. Emit Metrics Instead of Logging Every Payload

Emit a counter with stable labels such as:

```text
reactive_http_firewall_rejected_total{
    service="spring-security-http-protection",
    source="webfilterchainproxy",
    status="400"
}
```

The metric name above is illustrative; it is not a built-in metric guaranteed to exist in Spring Security. Never use `exception.getMessage()`, raw URIs, or tokens as **metric labels** due to cardinality and sensitive data exposure.

If a custom handler logs, use minimal metadata and rate-limit it:

```java
// Idea inside a handler with a configured logger.
// Do NOT print rejected.getMessage() or request headers.
log.debug("Reactive firewall rejected request; requestId={}",
    exchange.getRequest().getId());
```

In production, loggers need appropriate rate-limiting/sampling to prevent request floods from saturating logs. When advanced forensics are required, follow approval procedures and store data separately and securely rather than mixing it into routine logs.

### 15.3. Inspecting Response Headers Behind a Proxy

Because rejection occurs before the selected security chain, do not assume response headers such as CSP/HSTS/cache policies added by a chain are fully applied to the 400 response. Test **the final response through the CDN/proxy**, checking at least cache policy, content type (if a body is present), absence of debug details, and HTTPS/security headers per product standards. External WebFilters or the edge may add headers, which must be verified along the real path.

## 16. Conflicts with CSRF, CORS, Authentication, and Session

### 16.1. CORS Preflight Rejected by the Firewall

A cross-origin browser may send:

```http
OPTIONS /api/documents HTTP/1.1
Origin: https://frontend.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

If a custom firewall excludes `OPTIONS` from the method allowlist, it may return 400 **before** CORS is evaluated. Add `OPTIONS` if needed, while still configuring allowed origins/methods/headers and credentials accurately.

Never turn `ServerExchangeRejectedHandler` into a workaround for CORS preflight by returning 200 for all rejected requests; that **masks errors instead of protecting requests**.

### 16.2. CSRF Returning 403 Is Not a Firewall Rejection

In cookie/session apps, a `POST` with valid method/path may lack a CSRF token. The result is normally `403` from CSRF, without emitting `ServerExchangeRejectedException`. Do not disable CSRF just to make a path/method test pass.

### 16.3. Authentication Returning 401 or Redirecting

`GET /api/private/me` without credentials has a valid path and method; the firewall may accept it, and then the authentication entry point returns `401` or redirects to a login page depending on the app. Never change the rejection handler status to 401 to handle missing tokens — that is a **different mechanism**.

### 16.4. Session and Logout

After logout, requests with an old session may be rejected by authentication/session handling, not the firewall. If the logout path contains abnormal encoding and is blocked earlier by the firewall, the logout handler may never run. Test with genuinely valid URLs and actual session state rather than assuming a session was invalidated solely from a 400 status.

### 16.5. Security Headers and Caching

A firewall 400 response has no personal data body, yet a custom JSON/error page could accidentally include private information. Use a minimal error body and `Cache-Control: no-store` on custom handlers when policy calls for it; if caching error responses at a CDN, verify the edge does not force `public` against origin's intent. This connects the Reactive firewall chapter with the caching/MIME and browser security headers chapters.

## 17. Detecting Requests Rejected Before Spring

### 17.1. HTTP Parser and Request Framing

Reactor Netty or a gateway may reject syntactically invalid requests before creating a `ServerWebExchange`. For HTTP/1.1, `Content-Length` and `Transfer-Encoding` govern message framing; if the proxy and backend parse them differently, request smuggling can occur. **The Reactive firewall does not replace configuring parser alignment at the server/proxy** per RFC 9112.

A WebFilter only sees an already-parsed exchange and cannot reliably recover raw bytes to inspect CL/TE ambiguity cases.

### 17.2. Reverse Proxy URL Normalization

If a client sends `/api/../admin` and the proxy converts it to `/admin` before forwarding, Spring may see only the normalized path. The firewall cannot infer the original raw request-target. The next safeguard is ensuring `/admin` is protected by authorization. Tests must examine both proxy rewriting and selected security chains.

### 17.3. A 404 Request May Not Be a Rejection

If a custom handler returns 404, both a rejected request and a non-existent route return 404. Status and response body alone cannot distinguish them. Telemetry in the **handler** or comparison with direct origin tests is required.

## 18. Troubleshooting by Symptom

| Symptom | Primary Possibility | How to Distinguish |
| --- | --- | --- |
| `TRACE` returns `400`, controller does not run | Strict firewall, Netty, or proxy rejection | Test firewall directly and trace proxy/origin |
| `TRACE` returns `404` after custom Bean | Handler changed status or router unsupported | Check rejected handler invocation |
| `POST` returns `403` | CSRF/authorization | Check security chain; do not attribute to firewall |
| Private `GET` returns `401` | Missing/invalid credentials | Check authentication entry point |
| `PUT` returns `405` | Firewall allowed it, yet controller does not support method | Check allowlist and handler mapping |
| `GET /path;v=1` returns 400 | Strict default forbids semicolons | Fix URL design or tested narrow exception |
| `%2F` returns 400 behind CDN | Encoded slash blocked, or parser/proxy | Compare request-target before/after each layer |
| `400` with no Spring logs | Parser/edge rejected before `WebFilterChainProxy` | Inspect gateway/Netty access logs |
| Custom handler Bean has no effect | Not WebFlux, version/wiring mismatch, or custom proxy | Test ApplicationContext and proxy integration |
| Handler invoked yet JSON body empty | Response already committed, encoder/writer or publisher error | Unit test handler and response lifecycle |
| Handler logs raw exception message | Leaks payload/credentials/log injection | Replace with safe event code and trace ID |
| Multi-chain app returns uniform error status regardless of chain | Firewall rejects before chain selection | Configure handler at proxy level; do not depend on selected chain |
| Valid URL passes firewall and reaches private handler without auth | Missing catch-all chain or wrong chain order | Inspect matchers + authorization coverage |
| Different status after version upgrade | Changes in parser/firewall/handler integration | Compare dependencies/Javadoc and run regression tests |
| Relaxing firewall lowers 400s yet causes unexpected 403/404s | Requests now reach auth/router deeper in pipeline | Re-evaluate paths/matchers and URI design |

**Investigation workflow:** (1) verify version; (2) test firewall directly; (3) test handler/proxy; (4) test `WebTestClient`; (5) test network through Netty/proxy; (6) compare statuses and logs per layer; (7) apply minimal fix and re-run all negative/positive tests.

## 19. Recommended Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| R01 | GET `/public/ping` | Firewall passes, handler executes |
| R02 | TRACE `/public/ping` | `ServerExchangeRejectedException` in direct test |
| R03 | TRACE through default proxy | HTTP 400, downstream does not run |
| R04 | TRACE through custom 404 proxy | HTTP 404, distinguished from route 404 via handler telemetry |
| R05 | Default semicolon path | Rejected if `;` reaches firewall |
| R06 | Encoded slash path | Does not bypass private matcher |
| R07 | Dot segments/duplicate slashes | Does not bypass route security; identify rejecting layer |
| R08 | Parameter value forbidden by custom predicate | Rejected per configured policy |
| R09 | Valid OPTIONS preflight | Not mistakenly blocked by custom method allowlist |
| R10 | Valid POST missing CSRF | CSRF error, not a firewall exception |
| R11 | Private GET anonymous | Authentication entry point, not firewall rejection |
| R12 | Private GET unauthorized | Access denied per policy, not firewall rejection |
| R13 | HTTP 400 from controller validation | Not misattributed to firewall |
| R14 | Custom JSON rejected handler | Fixed body, proper Content-Type, no-store |
| R15 | Handler after response commit | Does not attempt writing committed headers/body |
| R16 | No matching `SecurityWebFilterChain` | Do not confuse firewall pass with default-deny |
| R17 | Spring proxy vs gateway on same request | No authorization loss from URL rewrite |
| R18 | Multiple security chains | Rejection handled before chain selection |
| R19 | Request containing raw control chars | Handled safely by parser/firewall without logging raw payload |
| R20 | Spring Security/Netty upgrade | Re-run regressions, compare errors/statuses |

A passing result is not "every abnormal request must return HTTP 400." The true expectation is **that dangerous representations cannot access unauthorized resources**, and **error flows are identified, logged safely, and responded to properly at the relevant layer**.

## 20. Practice: Fixing a System with a Broken Error Flow

A Spring WebFlux system has:

- public `/public/**`;
- `/api/**` using bearer tokens;
- `/admin/**` requiring role ADMIN;
- a reverse proxy performing path rewrites;
- a `ServerExchangeRejectedHandler` Bean returning 404;
- CORS preflight using `OPTIONS`;
- a custom firewall allowing only `GET` and `POST`.

Observed symptoms:

1. Frontend reports CORS errors calling APIs because preflight fails to complete.
2. Testing `TRACE /public/ping` returns 404; operators think the endpoint does not exist.
3. A `GET /api/private/me` request without a token returns 401.
4. `POST /api/documents` without a CSRF token returns 403 in session mode.
5. A URL `/admin;tag=public/users` is rejected, yet the gateway records no trace.
6. A developer wants to fix this with `INSECURE_NOOP` so "every request reaches the controller."

### Requirements

1. Describe the path from `WebFilterChainProxy` through `ServerWebExchangeFirewall`, `onErrorResume`, and `ServerExchangeRejectedHandler`.
2. Identify **which errors are genuinely** `ServerExchangeRejectedException` and which are authn/CSRF/router errors.
3. Explain why 404 can come from the custom rejected handler rather than a missing route.
4. Design a firewall Bean preserving strict defaults and keeping `OPTIONS` when required.
5. Write `StepVerifier` unit tests confirming `TRACE` is rejected and valid `GET` is accepted.
6. Write a proxy-level test confirming downstream **does not run** when the firewall rejects.
7. Write a `WebTestClient` integration test for the custom rejected handler and fixed JSON response.
8. Add appropriate `no-store`/`content-type` headers to the error body without echoing exception messages.
9. Design logs/metrics distinguishing gateway, Netty, firewall, authentication, and controller.
10. Test the same request via localhost and gateway, using `curl --path-as-is` when needed to preserve client request-targets.
11. Explain why `setUnsafeAllowAnyHttpMethod(true)` or `INSECURE_NOOP` must not be used to fix error statuses.
12. Propose tests for catch-all chains, ADMIN role, and object-level authorization so the firewall is not confused with authorization.

### Solution Guide

- The modern Reactive API throws `ServerExchangeRejectedException` when the strict firewall rejects; the proxy catches that exception and delegates to the handler, defaulting to 400.
- A custom 404 handler changes only **how the response is sent**, without making malicious URLs valid.
- CORS `OPTIONS` must be allowed through the method allowlist if the app uses preflight; CORS policy must still be configured separately.
- `401` stems from authentication and `403` may come from CSRF/authorization; not all security errors are firewall rejections.
- A JSON handler should return a fixed body containing no raw paths/headers/tokens or exception messages.
- Testing needs three layers: firewall unit → proxy/application integration → server/gateway E2E.
- The firewall does not replace default-deny chains or service authorization; never use no-op configurations.
- With proxy normalization, safe logs must identify the rejecting layer to diagnose root causes accurately.

## 21. Deployment Checklist

- [ ] Verified Spring Security version/API; did not confuse Reactive with Servlet.
- [ ] `StrictServerWebExchangeFirewall` is active in `WebFilterChainProxy`.
- [ ] Neither `INSECURE_NOOP` nor disabled method validation is used unnecessarily.
- [ ] URL rules relaxed only for real business needs with cross-layer matcher/handler tests.
- [ ] Default rejected handler returns status per contract; custom Beans tested in context.
- [ ] `ServerExchangeRejectedException` is not thrown for business errors.
- [ ] JSON error body contains no exception messages/raw requests/headers/PII.
- [ ] Error responses are not improperly cached by proxies/CDNs.
- [ ] Handler operates properly in the Reactor pipeline without manual `subscribe()`.
- [ ] Raw credentials, cookies, queries, or control characters are never logged.
- [ ] Metrics/traces distinguish edge, HTTP parser, firewall, authentication, authorization, and controller.
- [ ] CORS OPTIONS, CSRF, logout/session, and security response headers verified.
- [ ] Every sensitive URL is inside an appropriate security chain; catch-all deny matches policy.
- [ ] `StepVerifier`, proxy tests, `WebTestClient`, and `curl` through real infrastructure executed in authorized environments.
- [ ] Regression tests re-run after changing proxy rewrites, Reactor Netty, Spring Security, or authentication methods.

## References

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): strict firewall, rejected handler, and Bean customization.
- [Spring Security — ServerExchangeRejectedException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedException.html): `RuntimeException` and intended usage.
- [Spring Security — ServerExchangeRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedHandler.html): `handle(exchange, rejected)` and `Mono<Void>`.
- [Spring Security — HttpStatusExchangeRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/HttpStatusExchangeRejectedHandler.html): default 400 constructor and custom status.
- [Spring Security — ServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): `getFirewalledExchange` and version milestone.
- [Spring Security — StrictServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): rejection rules and setters.
- [Spring Security — WebFilterChainProxy Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): firewall/rejected handler configuration.
- [Spring Security — WebFilterChainProxy source](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/server/WebFilterChainProxy.java): `onErrorResume` and security chain selection.
- [Spring Security — Reactive HTTP Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange` and default-deny.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF and 403 errors.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): CORS preflight.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): integration tests.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, terminal signals, and publisher testing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, statuses, and request semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): HTTP request parsing/framing.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): method handling risks.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): URL/path normalization ambiguity.
