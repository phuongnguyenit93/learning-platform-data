# ServerExchangeRejectedHandler and the Rejection Response

## 1. Why Does a Firewall Rejection Response Need Its Own Handler?

In a Spring WebFlux application with Spring Security, valid requests traverse the security WebFilter chain for authentication, authorization, CSRF validation, and security headers. However, a dangerously shaped request—such as `TRACE /api/profile`, a path containing `/../`, disallowed semicolons, or encoded slashes `%2F`—can be **rejected by the Reactive HTTP firewall right before security chain selection**.

When that happens, the system must return an intentional HTTP response. It should not echo the raw URL, bearer token, cookie, or overly detailed technical reasons into the body; nor should it automatically turn all rejection events into `401` or `403`, because the request was rejected due to **invalid HTTP shape**, not necessarily because the user lacks authentication/permissions.

In Spring Security Reactive, `StrictServerWebExchangeFirewall` emits `ServerExchangeRejectedException`; `WebFilterChainProxy` uses `ServerExchangeRejectedHandler` to produce the response. The default implementation is `HttpStatusExchangeRejectedHandler`, returning **HTTP 400 Bad Request**. Applications can keep a minimal response, change the status via a Bean, or write a custom handler returning stable JSON.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module teaches applying HTTP and browser defenses from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection for both Servlet and Reactive. This lesson dives deep into **`ServerExchangeRejectedHandler` and the rejection response**, covering API contract design, Reactor publishers, response commit handling, observability, testing, and resolving conflicts with gateways/other protection layers.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the exact roles of `ServerExchangeRejectedHandler`, `ServerExchangeRejectedException`, and `HttpStatusExchangeRejectedHandler`.
2. Trace the `WebFilterChainProxy.filter(...)` flow from firewall inspection to `onErrorResume(...)` and the final response.
3. Keep the default HTTP 400 or declare a Bean returning another status, understanding the trade-offs of each choice.
4. Write a custom handler producing minimal JSON/Problem Details, preventing data leaks and never blocking the event loop.
5. Handle `HEAD`, already-committed responses, `Mono<Void>`, and headers in a controlled manner.
6. Distinguish firewall rejections from `401`, `403`, `404`, `405`, CORS/CSRF errors, and HTTP parser/gateway errors.
7. Test the handler directly, test `WebFilterChainProxy`, `WebTestClient`, and the real Netty/proxy path.
8. Design logging/metrics, CORS/cache rules, and deployment checklists without disabling the strict firewall.

## 2. API Contract and Version Scope

Key types reside in Reactive's `org.springframework.security.web.server.firewall` package:

| Type | Role | Key Details |
| --- | --- | --- |
| `ServerWebExchangeFirewall` | Inspects and optionally wraps `ServerWebExchange` | `getFirewalledExchange(exchange)` returns `Mono<ServerWebExchange>` |
| `StrictServerWebExchangeFirewall` | Default strict implementation | Rejects suspicious requests instead of trying to repair all inputs |
| `ServerExchangeRejectedException` | `RuntimeException` signaling a rejected exchange | Not an authentication or controller error |
| `ServerExchangeRejectedHandler` | Interface converting rejection into response handling | `handle(exchange, exception)` returns `Mono<Void>` |
| `HttpStatusExchangeRejectedHandler` | Simple status-returning handler | No-arg constructor chooses 400; overloaded constructor takes `HttpStatus` |
| `WebFilterChainProxy` | Applies firewall, selects security chains, and handles rejections | Has `setExchangeRejectedHandler(...)` |

Core signature:

```java
public interface ServerExchangeRejectedHandler {

    Mono<Void> handle(
        ServerWebExchange exchange,
        ServerExchangeRejectedException exception
    );
}
```

`ServerExchangeRejectedException` has a constructor taking `String message`. The handler receives the exception instance to observe **the incident category**, without any requirement to return `getMessage()` to the client.

### 2.1. Verify the Exact Version Before Use

Javadoc on Spring Security **6.4+** branches specifies `Since: 6.4` for the Reactive firewall and rejection handler APIs discussed here. `WebFilterChainProxy` has been present since 5.0, yet the age of the proxy cannot be used to infer the age of all setters/handlers.

One note on maintenance branches: Javadoc for **5.8.16** may list `ServerExchangeRejectedException` with milestone `5.7.13` due to backporting. Thus, do not assert absolutely that every 5.x artifact lacks this class completely; **whether a class exists and whether Bean auto-wiring works are not the same thing**. For projects prior to 6.4, verify the jar, class signatures, security configuration, and tests on the actual version.

| Situation | How to Decide |
| --- | --- |
| Spring Security 6.4+ | Use the corresponding Reactive reference/Javadoc and test Bean customization |
| Spring Security 6.0–6.3 | Do not copy 6.5/7.x examples assuming they work |
| 5.7.x/5.8.x maintenance branches | Check the exact patch release and integration approach |
| Spring Boot has both `starter-web` and `starter-webflux` | Determine whether the real app runs Servlet or Reactive |
| IDE cannot find type or tests do not invoke Bean | Inspect resolved `spring-security-web`/`spring-security-config` and application context |

Java examples below target Spring Security **6.4+**, Spring WebFlux, and Java 17+; snippets illustrate **alternative** configurations and must not all be declared as Beans simultaneously.

## 3. Error Flow Inside WebFilterChainProxy

```mermaid
flowchart TD
    A["Request arrives at HTTP server"] --> B["Proxy / Netty creates ServerWebExchange"]
    B --> C["WebFilterChainProxy.filter(exchange, chain)"]
    C --> D["ServerWebExchangeFirewall.getFirewalledExchange"]
    D --> E{"Emits exchange or error?"}
    E -- "Exchange accepted" --> F["Select first matching SecurityWebFilterChain"]
    F --> G["Authentication, authorization, CSRF, headers"]
    G --> H["Controller / Service"]
    E -- "onError(ServerExchangeRejectedException)" --> I["ServerExchangeRejectedHandler.handle"]
    I --> J["Rejection status and headers/body"]
    J --> K["Complete Mono<Void>"]
```

The relevant portion of current `WebFilterChainProxy` source code looks like:

```java
return this.firewall.getFirewalledExchange(exchange)
    .flatMap((checked) -> filterFirewalledExchange(checked, chain))
    .onErrorResume(ServerExchangeRejectedException.class,
        (rejected) -> this.exchangeRejectedHandler
            .handle(exchange, rejected)
            .then(Mono.empty()));
```

This is a **flow-explaining excerpt**, not how to re-create a proxy for an application. It highlights four things:

1. The firewall checks **before** searching for a `SecurityWebFilterChain`. For initial firewall errors, the security chain/handler has not yet run.
2. `onErrorResume` selects **specifically `ServerExchangeRejectedException`**, rather than converting every exception into 400.
3. The handler is invoked with the **original exchange** (`exchange` prior to the firewall returning the inspected exchange), so request data must not be assumed safely normalized for reflection.
4. Once the handler's `Mono<Void>` completes, rejection handling finishes; `WebFilterChainProxy` does not proceed to the controller for that request.

**Reactor nuance:** The `onErrorResume` operator sits after `flatMap` across the entire upstream publisher. Hence, if a downstream component deliberately emits `ServerExchangeRejectedException`, the operator may catch it too. **Never use this exception for business logic in controllers**, and never assume it always originated from the firewall if the app re-emits that type.

### 3.1. Two Requests, Two Different Paths

```mermaid
sequenceDiagram
    participant C as Client
    participant P as WebFilterChainProxy
    participant F as StrictServerWebExchangeFirewall
    participant R as RejectedHandler
    participant S as SecurityWebFilterChain
    C->>P: TRACE /api/profile
    P->>F: getFirewalledExchange
    F-->>P: onError(ServerExchangeRejectedException)
    P->>R: handle(originalExchange, error)
    R-->>C: HTTP 400, terminates
    Note over S: No chain selected for this TRACE
    C->>P: GET /api/profile
    P->>F: getFirewalledExchange
    F-->>P: onNext(firewalledExchange)
    P->>S: matches and runs filters
    S-->>C: 200/401/403 per policy
```

### 3.2. An HTTP 400 Alone Does Not Prove the Firewall Ran

Before Spring Security sit the CDN, reverse proxy, and HTTP parser. Each layer can reject paths, methods, or headers in its own way. Only by observing `ServerExchangeRejectedHandler` being called, or directly testing that the firewall emits `ServerExchangeRejectedException`, do you have proof of **the Spring Security rejection path**.

## 4. Default: HttpStatusExchangeRejectedHandler

The Spring Security reference specifies that `HttpStatusExchangeRejectedHandler` is used by default to return **400 Bad Request** when the firewall rejects a request.

Simple API:

```java
// Keep default behavior: 400.
new HttpStatusExchangeRejectedHandler();

// Choose status per custom contract: 404.
new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND);
```

If an application only needs to reject suspicious requests with status 400, **no custom Bean is needed**. Keeping the default reduces code and avoids creating another place where data could leak via an error body.

### 4.1. Do Not Assume a Default JSON Body

Javadoc describes the handler as an implementation sending an error with a configured status. Do not write tests assuming it automatically returns:

```json
{"error":"invalid_request"}
```

or RFC 9457 Problem Details when the application has **not** declared body generation. A status-only response is valid per an agreed contract; converting status-only into JSON must be done via a custom handler and tested separately.

### 4.2. When to Keep 400, When to Consider 404?

| Choice | Advantages | Limitations |
| --- | --- | --- |
| `400 Bad Request` (default) | Accurate semantics for invalid request; easy to diagnose | Caller knows the request was rejected as invalid |
| `404 Not Found` | May avoid distinguishing "suspicious" URLs from non-existent URLs per policy | 404 also comes from router, causing confusion without telemetry |
| `403 Forbidden` | Generally **not recommended** to replace default | Easily confused with access denied even for unauthenticated callers |
| `401 Unauthorized` | **Unsuitable** as a blanket firewall rejection status | 401 carries challenge/authentication semantics; this is not a token error |
| `429 Too Many Requests` | Use only with a genuine rate-limiting contract | Firewall rejection does not equate to rate limiting |
| `500 Internal Server Error` | Unsuitable for normal policy rejections | Misattributes client error to server failure |

Keep 400 unless there is a clear API requirement. If changing to 404, test criteria and monitoring must **distinguish router 404s from firewall 404s**.

## 5. Configuring a Status-Changing Bean in Spring WebFlux

The customization approach documented by the Spring Security Reactive reference is exposing a `ServerExchangeRejectedHandler` Bean.

### 5.1. A Bean Returning 404

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class ReactiveRejectedHandlerConfig {

    @Bean
    ServerExchangeRejectedHandler serverExchangeRejectedHandler() {
        return new HttpStatusExchangeRejectedHandler(
            HttpStatus.NOT_FOUND);
    }
}
```

When the corresponding Spring Security Reactive infrastructure picks up this Bean, a firewall-rejected request returns 404 instead of 400. **This configuration does not relax any firewall rules.**

To avoid wiring bugs:

- The Bean must exist in the right **Reactive ApplicationContext** containing `WebFilterChainProxy`.
- Do not register multiple competing `ServerExchangeRejectedHandler` Beans without clear Bean selection rules.
- Do not manually create another `WebFilterChainProxy` just to change status; the proxy could duplicate or omit security filters.
- If the app uses a manually built proxy or custom integration, verify `setExchangeRejectedHandler(...)` received the intended instance.
- On older/backported versions, test in practice rather than relying solely on method or Bean names.

### 5.2. Do Not Confuse the Handler Bean with the Firewall Bean

`StrictServerWebExchangeFirewall` answers **which requests get rejected?**, while `ServerExchangeRejectedHandler` answers **which response is sent upon rejection?**

```java
@Bean
StrictServerWebExchangeFirewall reactiveFirewall() {
    var firewall = new StrictServerWebExchangeFirewall();
    // Customize rules only when genuinely required.
    return firewall;
}

@Bean
ServerExchangeRejectedHandler rejectedHandler() {
    return new HttpStatusExchangeRejectedHandler(
        HttpStatus.BAD_REQUEST);
}
```

This illustrates two **different Bean types** that can coexist. Do not mistake them for two handlers processing the same request, and never add `ServerExchangeRejectedHandler` via `ServerHttpSecurity.addFilterAt(...)`: it is not a `WebFilter`.

### 5.3. Distinguishing from `ServerHttpSecurity.exceptionHandling`

`ServerHttpSecurity.exceptionHandling(...)` configures entry points/handlers for **authentication and access denied** errors inside a security chain, not a direct replacement API for the proxy-level firewall's `ServerExchangeRejectedHandler`.

A `GET /api/me` missing a token needs `ServerAuthenticationEntryPoint`, whereas `TRACE /api/me` is blocked by the firewall before checking tokens. The two errors follow two independent configuration paths.

## 6. Designing the Contract for Rejection Responses

A rejection response should possess these properties:

1. **Intentional status:** typically 400, or 404 if evaluated.
2. **No input disclosure:** never send exception messages, raw URLs, queries, cookies, tokens, or internal stack traces to the client.
3. **Short, stable body:** clients can recognize `code` without detailed technical content.
4. **Accurate Content-Type:** if returning JSON, declare `application/json` or `application/problem+json` accordingly.
5. **Prevent shared-cache misuse:** consider `Cache-Control: no-store` for error bodies, especially if any request-specific data exists.
6. **No side effects:** never create a session or call DB/external services just to compose a 400.
7. **Do not muddle auth semantics:** never turn a firewall rejection into a login challenge or form-login redirect.
8. **Measurable:** emit rejection metrics/logs safely with non-sensitive request IDs.

### 6.1. Status-Only or JSON Body?

| Response Type | Example | When Appropriate |
| --- | --- | --- |
| Status-only | `HTTP/1.1 400 Bad Request` | Most firewall rejections; minimal code |
| Fixed JSON | `{"code":"invalid_http_request"}` | API clients needing a stable error code |
| Problem Details | `application/problem+json` with `type/title/status` | Organizations already standardized on RFC 9457 |
| Generic HTML | Static error page containing no input | Websites needing an error UI, accounting for CSP and caching |
| Login redirect | `302 /login` | **Do not** use when rejecting due to dangerous request shapes |

**Never reflect** strings like `/admin;hack=1/../foo` into the body claiming to "aid debugging," because that input itself may contain sensitive data or characters affecting browsers/parsers/logs.

### 6.2. Problem Details Need Not Expose `detail`/`instance`

A safe response can look like:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
X-Content-Type-Options: nosniff

{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "code": "request_rejected"
}
```

`code` is an application-defined extension member. **There is no need** to populate `detail` with `exception.getMessage()` or `instance` with the raw request URI. If returning status 404, update `status/title` consistently as well; never return HTTP 404 with JSON `status:400`.

## 7. Custom ServerExchangeRejectedHandler Returning Fixed Problem Details

If the API requires a body, the example below illustrates a **non-blocking Reactive** implementation that never reflects request data.

### 7.1. Full Implementation

```java
import java.nio.charset.StandardCharsets;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class SafeProblemRejectedHandler
        implements ServerExchangeRejectedHandler {

    private static final byte[] BODY = (
        "{"
        + "\"type\":\"about:blank\","
        + "\"title\":\"Bad Request\","
        + "\"status\":400,"
        + "\"code\":\"request_rejected\""
        + "}"
    ).getBytes(StandardCharsets.UTF_8);

    @Override
    public Mono<Void> handle(
            ServerWebExchange exchange,
            ServerExchangeRejectedException rejected) {

        ServerHttpResponse response = exchange.getResponse();

        if (response.isCommitted()) {
            // Cannot alter status/headers or rewrite body at this point.
            // Propagate so infrastructure knows the response was committed.
            return Mono.error(rejected);
        }

        response.setStatusCode(HttpStatus.BAD_REQUEST);
        response.getHeaders().setContentType(
            MediaType.parseMediaType("application/problem+json"));
        response.getHeaders().set(
            HttpHeaders.CACHE_CONTROL, "no-store");
        response.getHeaders().set(
            "X-Content-Type-Options", "nosniff");

        // HEAD does not send a response body.
        if (HttpMethod.HEAD.equals(exchange.getRequest().getMethod())) {
            return response.setComplete();
        }

        return response.writeWith(Mono.fromSupplier(
            () -> response.bufferFactory().wrap(BODY)));
    }
}
```

Key characteristics of this example:

- The handler **uses nothing** from `rejected.getMessage()` or `exchange.getRequest().getURI()` to build the body.
- `BODY` is an immutable byte array after initialization; each request wraps a `DataBuffer` when the publisher is subscribed.
- `writeWith(Mono<...>)` returns `Mono<Void>` so WebFlux manages subscription/lifecycle; never call `subscribe()` manually.
- `HEAD` produces only status/headers without returning a body. If the product requires `Content-Length` on HEAD, design semantics/adapters explicitly and test.
- Do not manually set `Content-Length` on responses processed by compression/transfer-encoding middleware; let the server compute it or set it carefully if required by contract.
- With `response.isCommitted()`, the implementation **does not attempt to overwrite an already started response**; instead, it signals the error for infrastructure handling. This situation is rare for rejections right at the firewall yet still worth recognizing in operations.
- Adding `X-Content-Type-Options: nosniff` is proactive because the error response may be created **before the selected security chain applies security headers**.
- `Cache-Control: no-store` is only the HTTP-cache policy layer; CDN/proxy rules forcing caching must still be verified.

Technical note: Returning `Mono.error(rejected)` when the response is already committed cannot "unsend" bytes already transmitted. It merely **avoids hiding the error**; the connection may be closed or logged as an error by infrastructure. Never attempt to make an already-committed body "safe" by writing a second time.

### 7.2. Registering the Handler Bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class SafeProblemConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return new SafeProblemRejectedHandler();
    }
}
```

Use only **one** matching `ServerExchangeRejectedHandler` Bean within the same context. If you already used the 404-returning Bean in section 5.1, treat this Bean as an **alternative**.

### 7.3. When Should You Avoid a Custom Handler?

If clients only need 400, keep the default `HttpStatusExchangeRejectedHandler`. Writing a custom handler increases responsibility for Content-Type, HEAD semantics, `DataBuffer`, response commit, CORS, caching/headers, and tests. Many implementation bugs start from wanting to "standardize all errors into JSON" yet accidentally reflecting raw inputs or depending on DB/remote logging on the event loop.

## 8. Common Pitfalls When Writing Reactive Handlers

### 8.1. Calling `subscribe()` Manually

```java
// WRONG: subscription is detached from the request lifecycle.
response.setComplete().subscribe();
return Mono.empty();
```

Right way:

```java
return response.setComplete();
```

With a body:

```java
return response.writeWith(
    Mono.fromSupplier(() ->
        response.bufferFactory().wrap(fixedBytes)));
```

The framework must manage subscriptions. Calling `subscribe()` yourself easily desynchronizes errors, cancellations, and response commits.

### 8.2. Blocking I/O on the Event Loop

Never call:

```java
// Avoid inside a Netty event loop handler:
boolean accepted = externalAuditClient.blockingSend(rejected);
```

before returning 400. If the external audit server is slow, requests hold the event loop and can exhaust resources.

Instead, use short, non-blocking internal metrics/logs; if the organization requires durable auditing, use an independently bounded queue/observability mechanism without making the rejection response wait on remote calls. **You do not need the full exception message** to count rejected requests.

### 8.3. Returning Exception Details Directly

```java
// WRONG: raw request-target or header values may appear
// inside the message or exception stack.
String body = rejected.getMessage();
```

This opens doors to data leaks, log injection, and policy fingerprinting. Client responses should use a fixed error code; internal systems can use normalized metric categories.

### 8.4. Modifying Status/Headers After Commit

Once `response.isCommitted()` is true, it cannot reliably be changed to 400. Handlers must respect this constraint and avoid appending another body atop transmitted bytes. In the standard flow, firewall rejections happen early, though the same error type could be emitted downstream by custom code; never use it for business logic.

### 8.5. Creating Sessions/Cookies Just to Send an Error

There is no need to initialize a session, set `Set-Cookie`, redirect, or persist data for a firewall-rejected request. Those operations introduce unnecessary side effects and security/tracking issues.

## 9. Distinguishing the Firewall Error Flow from Other Protection Layers

| Case | Typical Handling Layer | Common Outcome | Is It `ServerExchangeRejectedHandler`? |
| --- | --- | --- | --- |
| `TRACE /public/ping` reaches strict firewall | Firewall | Default 400 | **Yes**, if Spring firewall rejected it |
| Path with `;` rejected by strict firewall | Firewall | Default 400 | **Yes**, if `;` remained when reaching Spring |
| Malformed HTTP framing | Netty/proxy | 400 or connection close | Usually **no** |
| `GET /api/me` missing bearer token | Authentication entry point | 401 or login redirect | No |
| User lacks role for admin | Authorization / access denied | 403 | No |
| Cookie-based POST missing CSRF token | CSRF filter | 403 | No |
| Controller finds no route | WebFlux router | 404 | No |
| Handler does not support method | WebFlux handler mapping | 405 | No |
| Malformed JSON DTO structure | Body parser/validation | 400/422 per contract | No |
| Rate limit exceeded | Gateway/rate limiter | 429 | No |
| Custom rejected handler returns 404 | Firewall rejection handler | 404 | **Yes**, though do not infer solely from status |

### 9.1. Why Not Arbitrarily Return 401 or 403?

`401` is an authentication challenge signal with specific semantics; `403` indicates authorization denial, not dangerous URIs/methods. A rejected request may never have reached authentication. If everything returned 401, clients might attempt refreshing tokens when the real issue was an encoded slash or `TRACE`, failing to address the root cause.

### 9.2. Why Doesn't `WebExceptionHandler` Replace It?

`WebExceptionHandler` is an exception-handling extension point in the WebFlux framework. It can be used for other application errors, yet it is **not the mechanism recommended by the Spring Security Reactive reference to customize firewall rejections**: `WebFilterChainProxy` already handles `ServerExchangeRejectedException` via `ServerExchangeRejectedHandler`. If you only customize a global `WebExceptionHandler`, it may never see exceptions already turned into HTTP responses by the proxy.

### 9.3. Servlet Uses Different API Names

| Aspect | Reactive / WebFlux | Servlet / Spring MVC |
| --- | --- | --- |
| Firewall | `ServerWebExchangeFirewall` | `HttpFirewall` |
| Strict implementation | `StrictServerWebExchangeFirewall` | `StrictHttpFirewall` |
| Rejection exception | `ServerExchangeRejectedException` | `RequestRejectedException` |
| Rejection handler | `ServerExchangeRejectedHandler` | `RequestRejectedHandler` |
| Status handler | `HttpStatusExchangeRejectedHandler` | `HttpStatusRequestRejectedHandler` |
| Proxy | `WebFilterChainProxy` | `FilterChainProxy` |
| Request model | `ServerWebExchange` | `HttpServletRequest` |
| Test tools | `StepVerifier`, `WebTestClient` | Servlet filter tests, `MockMvc` |

Do not import `org.springframework.security.web.firewall.RequestRejectedHandler` into WebFlux. Applications carrying both Spring MVC and WebFlux dependencies must check the real runtime stack before designing Beans.

## 10. Headers on Rejected Responses: Why Inspect Them Separately?

Firewall rejection happens **before a `SecurityWebFilterChain` is selected**. Consequently, you cannot automatically assume response security headers configured inside the selected chain will be applied to a 400 response.

### 10.1. Header Groups to Consider

| Header | Goal | Notes |
| --- | --- | --- |
| `Cache-Control: no-store` | Prevent caching sensitive error bodies/metadata | Verify CDN does not override |
| `Content-Type: application/problem+json` | Help browsers/clients interpret JSON properly | Must match actual bytes |
| `X-Content-Type-Options: nosniff` | Mitigate MIME sniffing | Can be added at handler or proxy |
| `Content-Security-Policy` | When response is HTML, restrict executable content | HTML error pages need suitable CSP |
| `Strict-Transport-Security` | Protect HTTPS browser connections | Usually managed at TLS terminator/outer WebFilter per topology |
| `Access-Control-Allow-Origin` | Let browsers read responses when CORS is valid | Never echo arbitrary `Origin` just to fix CORS errors |
| `Vary: Origin` | Distinguish CORS variants if response depends on Origin | Does not replace authorization or `no-store` |
| `Retry-After` | Suitable for certain rate-limit/service availability errors | Do not add automatically to firewall 400s |

If the organization requires HSTS/CSP on all responses including rejections, **measure the actual final response** through the gateway/HTTPS and add headers at a layer covering early rejections rather than relying solely on ordinary chain config.

### 10.2. Firewall HTTP 404s Can Be Mistakenly Cached

A CDN may have a policy caching error responses, especially 404s. If you change the default rejection from 400 to 404, verify:

- Does the CDN cache 404s by URL or status?
- Does the cache key distinguish `Host`, path, and required context?
- Is there log/cache poisoning risk when URLs contain abnormal encodings?
- Does the error body contain per-request/per-user data or only fixed JSON?
- Is `Cache-Control: no-store` or an appropriate bypass configured?

Never switch to 404 merely to hide behavior without reviewing caching and observability policies.

## 11. CORS and Browsers: When Can Clients Not Read Error JSON?

For cross-origin browser requests, a firewall-rejected response may **skip CORS WebFilters located inside the selected chain**. Hence, the browser might show only a generic CORS/network error to JavaScript even though the server sent a valid 400/JSON.

### 11.1. Never Echo Arbitrary Origins

The following **should not** be used:

```java
// AVOID: opens the response to any Origin.
response.getHeaders().set(
    "Access-Control-Allow-Origin",
    exchange.getRequest().getHeaders().getOrigin());
```

This is especially dangerous when combined with `Access-Control-Allow-Credentials: true` or when the response contains request-specific data. If the API contract requires browsers to read error JSON, enforce **a controlled CORS policy at a layer covering rejections** (proxy/outer WebFilter in the appropriate position) and validate allowed origins, credentials, headers, and preflights properly.

Do not assume CORS headers will be added by `ServerHttpSecurity.cors(...)` if the strict firewall rejects the request before the chain runs.

### 11.2. OPTIONS Preflight and the Firewall

By default, the strict firewall allows `OPTIONS`, as it belongs to the standard method set. If a custom firewall configures only GET/POST and drops `OPTIONS`, preflight requests can be rejected before CORS runs. **Adding OPTIONS to the allowlist does not define a CORS policy by itself.** You must test both "method not rejected by firewall" and "CORS genuinely permits valid origins."

## 12. Testing the Status-Only Handler Independently of Spring Context

### 12.1. Unit Testing Default 400 and Custom 404

With JUnit 5, `spring-test`, and `reactor-test`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.test.StepVerifier;

class HttpStatusRejectedHandlerTest {

    @Test
    void defaultHandlerReturns400() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        var handler = new HttpStatusExchangeRejectedHandler();

        StepVerifier.create(handler.handle(
                exchange,
                new ServerExchangeRejectedException("test")))
            .verifyComplete();

        assertEquals(HttpStatus.BAD_REQUEST,
            exchange.getResponse().getStatusCode());
    }

    @Test
    void configurableHandlerCanReturn404() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        var handler = new HttpStatusExchangeRejectedHandler(
            HttpStatus.NOT_FOUND);

        StepVerifier.create(handler.handle(
                exchange,
                new ServerExchangeRejectedException("test")))
            .verifyComplete();

        assertEquals(HttpStatus.NOT_FOUND,
            exchange.getResponse().getStatusCode());
    }
}
```

In a unit test, constructing `ServerExchangeRejectedException` directly to invoke the handler is appropriate. **Never turn this pattern into throwing the same exception type from controllers.**

### 12.2. Handler Tests Differ from Firewall Tests

The tests above verify **the handler sets the status**, without proving `StrictServerWebExchangeFirewall` rejects `TRACE` or that the Bean is wired into `WebFilterChainProxy`. Those require separate tests.

## 13. Testing SafeProblemRejectedHandler: Status, Headers, and Body

Testing the implementation from section 7 without a server:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.test.StepVerifier;

class SafeProblemRejectedHandlerTest {

    @Test
    void emitsFixedProblemWithoutLeakingExceptionMessage() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        var handler = new SafeProblemRejectedHandler();
        var failure = new ServerExchangeRejectedException(
            "sensitive-test-marker");

        StepVerifier.create(handler.handle(exchange, failure))
            .verifyComplete();

        assertEquals(HttpStatus.BAD_REQUEST,
            exchange.getResponse().getStatusCode());

        assertEquals(
            MediaType.parseMediaType("application/problem+json"),
            exchange.getResponse().getHeaders().getContentType());
        assertEquals("no-store",
            exchange.getResponse().getHeaders()
                .getFirst(HttpHeaders.CACHE_CONTROL));
        assertEquals("nosniff",
            exchange.getResponse().getHeaders()
                .getFirst("X-Content-Type-Options"));

        StepVerifier.create(
            exchange.getResponse().getBodyAsString())
            .assertNext(body -> {
                assertEquals(
                    "{\"type\":\"about:blank\","
                    + "\"title\":\"Bad Request\","
                    + "\"status\":400,"
                    + "\"code\":\"request_rejected\"}",
                    body);
                assertFalse(body.contains("sensitive-test-marker"));
            })
            .verifyComplete();
    }
}
```

This test proves **the isolated handler emits the right response**. If the body is not written because the mock response was already committed or due to other logic, the test fails. It does not prove Spring Security auto-wiring.

### 13.1. Testing HEAD

For `HEAD`, tests must verify proper status/headers and **no response body**. The Spring HTTP server may also enforce HEAD rules when encoding responses, yet a custom handler should honor the contract before writing bytes.

```java
var exchange = MockServerWebExchange.from(
    MockServerHttpRequest
        .method(org.springframework.http.HttpMethod.HEAD, "/public/ping")
        .build());

StepVerifier.create(
    new SafeProblemRejectedHandler().handle(
        exchange,
        new ServerExchangeRejectedException("test")))
    .verifyComplete();

// Assert status and empty body per MockServerHttpResponse
// of the Spring Framework version in use.
```

This is a snippet inside a test with existing imports/method context; add assertions matching the mock response API of your actual version.

## 14. Testing WebFilterChainProxy: Is the Handler Invoked?

A proxy-level test should separate **firewall emitting an error** from **handler translating the error**. To avoid depending on raw URIs that a mock parser might normalize, you can use a `ServerWebExchangeFirewall` test double that deliberately emits the exception.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.WebFilterChainProxy;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveRejectionProxyTest {

    @Test
    void proxyUsesConfiguredHandlerAndSkipsDownstream() {
        var proxy = new WebFilterChainProxy(
            List.<SecurityWebFilterChain>of());

        proxy.setFirewall(exchange ->
            Mono.error(new ServerExchangeRejectedException(
                "synthetic-test-rejection")));

        proxy.setExchangeRejectedHandler(
            new HttpStatusExchangeRejectedHandler(
                HttpStatus.NOT_FOUND));

        AtomicBoolean downstreamCalled = new AtomicBoolean();
        WebFilterChain downstream = exchange -> {
            downstreamCalled.set(true);
            return Mono.empty();
        };

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        StepVerifier.create(proxy.filter(exchange, downstream))
            .verifyComplete();

        assertEquals(HttpStatus.NOT_FOUND,
            exchange.getResponse().getStatusCode());
        assertFalse(downstreamCalled.get());
    }
}
```

This is a **proxy-mechanism test** with no real security chains and no Spring Boot configuration. Its value is proving `WebFilterChainProxy` routes `ServerExchangeRejectedException` to the handler and **skips downstream**.

### 14.1. Testing StrictServerWebExchangeFirewall Separately

Another test must verify the real strict firewall emits the expected exception type:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class StrictFirewallExceptionTest {

    @Test
    void traceIsRejected() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.TRACE, "/public/ping")
                .build());

        var firewall = new StrictServerWebExchangeFirewall();

        StepVerifier.create(
            firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

**Separating evidence:** the strict firewall test verifies **who creates the exception**; the proxy test verifies **who handles the exception**; the ApplicationContext test verifies **which Bean is actually wired**.

## 15. WebTestClient Integration: Verifying the Bean in the Application

Assume a Spring Boot WebFlux app has:

- `@EnableWebFluxSecurity` and a `SecurityWebFilterChain` protecting URLs;
- the `SafeProblemRejectedHandler` Bean from section 7;
- a public controller `GET /public/ping`;
- `WebTestClient` running through security integration.

### 15.1. Probe Endpoint

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class PublicProbeController {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

### 15.2. Integration Test

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveRejectionIntegrationTest {

    @Autowired WebTestClient client;

    @Test
    void validGetStillWorks() {
        client.get()
            .uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void rejectedTraceGetsSafeProblemResponse() {
        client.method(HttpMethod.TRACE)
            .uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest()
            .expectHeader().valueEquals(
                HttpHeaders.CACHE_CONTROL, "no-store")
            .expectHeader().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json"))
            .expectBody()
            .jsonPath("$.code")
                .isEqualTo("request_rejected");
    }
}
```

This test uses `MediaType.parseMediaType(...)` to pass the right `MediaType` instance to `contentTypeCompatibleWith`. Keep imports and security integration aligned with your Spring Framework version.

**Limitation:** This test applies only when the custom handler is Bean-wired; otherwise, the default returns 400 without the Problem Details body. `TRACE` might be rejected by the HTTP server/test client before `WebFilterChainProxy` in some setups; pair with proxy tests to confirm the cause.

### 15.3. With a 404-Returning Bean

If the application uses `HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND)` from section 5, tests must expect 404 and **not** expect a JSON body if the handler is not designed to return JSON. Do not treat 404 status as sole proof of auto-wiring if the router can also return 404; use direct/proxy tests or telemetry proving the handler was invoked.

## 16. E2E Testing Through Netty and a Reverse Proxy

Execute in an **authorized** environment with dummy data. The same request may be handled differently by the proxy and origin:

```bash
# Purpose: compare valid and invalid requests.
curl -i 'http://localhost:8080/public/ping'

curl -i -X TRACE 'http://localhost:8080/public/ping'

curl -i --path-as-is \
  'http://localhost:8080/secure/../admin'

curl -i --path-as-is \
  'http://localhost:8080/secure;role=guest/report'

curl -i --path-as-is \
  'http://localhost:8080/secure%2Freport'
```

`--path-as-is` prevents `curl` from collapsing dot segments, **without guaranteeing** Netty/proxy will not alter the path. When testing through a gateway, compare the request-target sent by the client with the request-target seen by origin, and record **which layer generated the response**.

| Observation Point | Question |
| --- | --- |
| Client | What raw method/path was sent? |
| CDN/WAF | Did it deny/normalize the request before Spring? |
| Reverse proxy | Did it rewrite the URL, alter Host, or strip headers? |
| Reactor Netty | Did the parser accept the request to create `ServerWebExchange`? |
| WebFilterChainProxy | Did the firewall emit `ServerExchangeRejectedException`? |
| Rejection handler | Was the default/custom Bean invoked? |
| SecurityWebFilterChain | If firewall accepted, which chain matched? |
| Controller/service | Did the request reach the handler, and was data authorization enforced? |

**Never send raw HTTP request-smuggling payloads to unauthorized systems.** Testing `Content-Length`/`Transfer-Encoding` belongs in separately approved infrastructure test plans; a WebFilter running after the HTTP parser cannot substitute for the proxy/server on message framing.

### 16.1. Testing Whether Headers Survive Edge Proxies

When a custom handler returns `Content-Type`, `Cache-Control`, and `nosniff`, a proxy/CDN may add or overwrite headers. Test the final response over the real HTTPS domain, not just `MockServerWebExchange`.

If the organization mandates HSTS on all HTTPS responses, check TLS terminator/outer infrastructure configuration because firewall rejections can happen before the security chain adds HSTS. Never disable TLS certificate verification to run tests.

## 17. Safe Observability and Error Reporting

A rejected request may carry URLs with encoded control characters, malicious headers, or credentials. Never write `rejected.getMessage()` or raw request-targets into routine logs.

### 17.1. Fields to Record

| Attribute | Recommendation |
| --- | --- |
| Timestamp/service/environment | Record |
| Generated or validated request ID | Record |
| Event type `FIREWALL_REJECTED` | Record |
| Final handler status | Record |
| Rejecting layer (proxy/Netty/Spring firewall) | Record if determinable |
| Request count of same type over time | Count, sample/rate-limit |
| Raw `Authorization`/`Cookie`/tokens | Do not record |
| Full exception message or stack trace for every rejected request | Avoid |
| Raw URI/query/header values with control chars | Do not write to routine logs |
| Metric labels from user input | Do not use due to data exposure and high cardinality |

Illustrative metric example:

```text
spring_reactive_firewall_rejections_total{
  service="spring-security-http-protection",
  outcome="rejected",
  http_status="400"
}
```

This is a **suggested** name, not a metric guaranteed to be emitted automatically by Spring Security. Never use raw exception messages as labels or create high-cardinality metrics per URI.

### 17.2. Where to Log?

Place telemetry at a layer guaranteed to observe rejections, such as a custom `ServerExchangeRejectedHandler` or proxy tracing. Do not rely on controller `@ExceptionHandler` because controllers **have not executed yet** when the firewall rejects early.

If using a tracing framework, attach stable tags like `security.rejection=firewall` and status, avoiding raw user input strings in trace attributes. Rate-limit logs because a bot can send thousands of malformed requests.

## 18. Incident Troubleshooting

| Symptom | Hypothesis | Investigation Path |
| --- | --- | --- |
| TRACE returns 400 yet custom handler is not invoked | Netty/proxy rejected before Spring | Compare direct firewall, proxy unit tests, and upstream logs |
| TRACE returns 404 after changing Bean | Custom handler applied or router 404 | Run dedicated proxy/telemetry test; do not infer from status |
| `400` contains full exception message in body | Custom error handling reflects input | Replace with fixed body; stop logging raw details |
| HTTP response already committed when handler runs | Same exception type thrown late/downstream | Never use this exception for business logic; inspect lifecycle |
| Browser client cannot read 400 JSON | CORS does not cover early rejections | Inspect CORS policy on outer filter/proxy and Origin allowlist |
| Custom handler 404 cached by CDN | Edge rule caches 404 | Add no-store/bypass, verify E2E |
| POST returns 403 | CSRF/authorization, not firewall | Check CSRF token/authz chain |
| Private GET returns 401 | Authentication entry point | Do not modify rejected handler to fix this |
| PUT returns 405 | Handler does not support method | Distinguish firewall allowlist from controller mapping |
| Bean exists yet response stays default 400 | Bean not wired to proxy, wrong stack, or test takes different path | Inspect Reactive ApplicationContext and integration tests |
| Two handler Beans of same type | Ambiguous Bean selection/inconsistent config | Keep one deliberate handler |
| After dependency upgrade, test body/status changes | Changes in version/HTTP parser/Bean wiring | Check Javadoc and run regressions |
| Every rejection creates huge stack traces | Overly verbose logging or scan traffic | Use sampling/metrics; stop logging raw input |
| A valid URL reaches handler without auth | No security chain matched / missing catch-all | Fix chain coverage; firewall is not default deny |
| HEAD test returns a body | Custom handler ignores HTTP HEAD semantics | Write no bytes for HEAD; test HTTP server/proxy |

### 18.1. Short Investigation Sequence

1. Verify version and WebFlux runtime.
2. Test handler directly: status and response body/headers.
3. Test firewall directly: `ServerExchangeRejectedException`.
4. Test proxy directly: handler invoked and downstream skipped.
5. Test ApplicationContext with `WebTestClient`: correct Bean integrated.
6. Test via Netty and gateway: did the raw request actually reach Spring?
7. Distinguish 400/401/403/404/405; do not relax the firewall until the cause is known.
8. Re-run security and backward-compatibility tests after fixing.

## 19. Pipeline Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| H01 | Default handler with synthetic exception | Returns 400 |
| H02 | Handler configured with 404 | Returns 404, no JSON body asserted |
| H03 | Custom Problem handler | `application/problem+json`, status 400, fixed body |
| H04 | Exception message contains sensitive marker | Marker absent from response |
| H05 | Custom handler for HEAD | Sends no body |
| H06 | Already committed response | Does not attempt writing status/body twice |
| H07 | Non-blocking rejection handler | Performs no synchronous I/O before completing |
| F01 | Strict firewall with standard GET | Emits valid exchange |
| F02 | Strict firewall with TRACE | Emits `ServerExchangeRejectedException` |
| F03 | Strict firewall with default semicolon | Rejects if `;` remains when reaching firewall |
| P01 | `WebFilterChainProxy` using custom handler | Handler called, downstream not executed |
| P02 | Proxy with no matching chain on valid request | Do not mistake firewall pass for authorization deny |
| I01 | `WebTestClient` calling public GET | Succeeds per contract |
| I02 | `WebTestClient` calling TRACE | Status/body matches configured handler |
| I03 | Valid CORS OPTIONS | Not mistakenly rejected by custom method allowlist |
| I04 | Cookie POST missing CSRF | CSRF error, not confused with firewall |
| I05 | Private GET unauthenticated | Authentication error, not confused with firewall |
| E01 | Abnormal raw URI through proxy | No permission bypass; identify rejecting layer |
| E02 | Custom response through CDN | Cache-Control, Content-Type, nosniff not overwritten against policy |
| E03 | Changing handler 400→404 | Monitoring separates firewall 404 from route 404 |
| E04 | Upgrading Spring Security/Netty | Regress statuses/headers/responses |

A passing test is meaningful when it proves the **responsible layer**; merely asserting `status != 200` can miss route security bugs or unexpected status changes.

## 20. Comprehensive Practice Exercise: Standardizing Rejection Responses for a Reactive API

A Spring WebFlux application running Spring Security 6.5+ has:

- public `GET /public/ping`;
- `GET /api/profile` requiring bearer tokens;
- `POST /api/documents` requiring authentication and architectural CSRF policy;
- `/admin/**` requiring role ADMIN;
- a cross-origin frontend routed through a CDN;
- custom `StrictServerWebExchangeFirewall` allowing only GET and POST;
- `ServerExchangeRejectedHandler` currently returning 404;
- some clients expecting `application/problem+json` with a stable error code.

The operations team observes:

1. `OPTIONS /api/documents` receives 404 and the frontend reports a CORS error.
2. `TRACE /public/ping` receives 404, yet the controller never executes.
3. `GET /api/profile` without a bearer token receives 401.
4. `POST /api/documents` missing CSRF in cookie flow receives 403.
5. The proxy does not clearly indicate whether 404 came from the router or rejected handler.
6. A developer wants to print `exception.getMessage()` into JSON to simplify debugging.

### Tasks

1. Diagram the flow `WebFilterChainProxy → StrictServerWebExchangeFirewall → onErrorResume → ServerExchangeRejectedHandler`.
2. Distinguish which events genuinely produce `ServerExchangeRejectedException` and which belong to CORS, CSRF, authentication, or routing.
3. Keep default 400 or switch to 404? Present trade-offs in semantics, caching, and observability.
4. Write a `ServerExchangeRejectedHandler` Bean returning only 400 or 404; explain how to prove the Bean is wired.
5. Write a custom handler returning **fixed** Problem Details without leaking exception messages/URIs/tokens.
6. Add `Cache-Control: no-store` and `X-Content-Type-Options: nosniff` if policy applies to JSON responses.
7. Explain why `OPTIONS` must be in the method allowlist so preflight reaches CORS logic; adding `OPTIONS` does not open all origins.
8. Write `StepVerifier` tests for default handler 400, custom handler 404, and strict firewall `TRACE` rejection.
9. Write a proxy test proving the custom handler is called and downstream does not run.
10. Write `WebTestClient` tests for status, `Content-Type`, `Cache-Control`, and JSON `code`.
11. Use `curl` across origin/proxy to determine where URLs with semicolons/encoded slashes get blocked.
12. Create a safe metric and logging policy avoiding raw URIs/tokens or exception messages.
13. Verify `HEAD` semantics and handling of already-committed responses.
14. Prove security chains have catch-all default deny and services protect owner/tenant properly rather than expecting the firewall to do that job.

### Answer Guide

- The strict firewall rejects suspicious requests; the proxy catches `ServerExchangeRejectedException` and calls the handler **before the selected chain runs**.
- `HttpStatusExchangeRejectedHandler` defaults to 400; a custom 404 Bean changes only the status, not the firewall policy.
- Clients needing JSON can receive `application/problem+json` with fixed `type/title/status/code`; never echo `getMessage()`.
- For frontend CORS, `OPTIONS` handling and allowed origin/method/header policies are separate responsibilities; early error responses may lack CORS headers without an outer policy.
- `401`/`403` belong to authn/authz/CSRF, not default firewall rejection.
- Tests must separate **handler → proxy → ApplicationContext → real proxy/CDN**.
- Logging uses valid request IDs, event types, and statuses; metric labels remain fixed with no raw inputs.
- Never disable the strict firewall or method validation just to "reduce errors" before knowing which layer rejected.

## 21. Acceptance Checklist

- [ ] Correct Spring Security version/API and WebFlux runtime, not confused with Servlet.
- [ ] `ServerExchangeRejectedHandler` is unambiguously selected in the ApplicationContext.
- [ ] Default 400 response or custom status is documented in design.
- [ ] `ServerExchangeRejectedException` is never used as a business exception.
- [ ] JSON errors contain no raw exception messages, URIs, credentials, PII, or stack traces.
- [ ] Problem Details `status`/`title` match the final HTTP status.
- [ ] `Content-Type`, `no-store`, `nosniff`, and `HEAD` semantics tested when returning custom bodies.
- [ ] Handler is non-blocking, never calls `subscribe()` manually, and never writes to an already-committed response.
- [ ] CORS policy tested on firewall-rejected responses if browsers must read the body.
- [ ] Firewall rejections are not semantically converted into 401/403.
- [ ] Custom 404 is neither mis-cached by CDN nor conflated with route 404s in monitoring.
- [ ] Infrastructure logs/metrics distinguish edge, HTTP parser, firewall, authentication, authorization, and controller.
- [ ] Logs/metrics contain no tokens, cookies, exception messages, or abnormal raw paths.
- [ ] `StepVerifier`, proxy-level, `WebTestClient`, and network-path tests all pass within authorized scope.
- [ ] `SecurityWebFilterChain` instances have coverage/default deny and services still verify per-record/tenant permissions.
- [ ] Regression plan exists for changes to Spring Security, gateway, Netty, routing, or error contracts.

## References

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): defaults, Bean customization, and `ServerExchangeRejectedHandler`.
- [Spring Security — ServerExchangeRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedHandler.html): `handle(exchange, exception)` contract.
- [Spring Security — HttpStatusExchangeRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/HttpStatusExchangeRejectedHandler.html): default 400 status handler and custom status constructor.
- [Spring Security — ServerExchangeRejectedException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedException.html): exchange rejection error type.
- [Spring Security — StrictServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): firewall rules.
- [Spring Security — WebFilterChainProxy Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): `setExchangeRejectedHandler` and `setFirewall`.
- [Spring Security — WebFilterChainProxy source](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/server/WebFilterChainProxy.java): `getFirewalledExchange`/`onErrorResume` flow.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): security chains and default deny.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): preflight and allowed-origin policy.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): distinguishing CSRF errors from firewall errors.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): WebFlux integration tests.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` and publisher lifecycle.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): `application/problem+json`, `type`, `title`, `status`, and extension members.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP statuses/HEAD and response semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, HTTP parser, and proxies.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): method handling risks.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): URI/path normalization.
