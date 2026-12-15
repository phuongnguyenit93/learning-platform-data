# Reactive SecurityContext in Spring WebFlux: Propagating HMAC Identity Safely via Reactor Context

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client signs an HTTP request using HMAC with a **shared secret**. Client and server must share a **canonical request** contract specifying the exact method, URI/query, headers, and/or body to be signed. The server verifies the signature, timestamp, anti-replay nonce, and key status during rotation, and ensures proxies/gateways do not cause both sides to interpret the request differently. After authentication, the server must still check **authorization** according to the client's permissions.

In traditional Spring MVC, a custom servlet filter typically places `Authentication` into `SecurityContextHolder`, which defaults to `ThreadLocal`. That pattern does not transfer directly to **Spring WebFlux**: in reactive processing, a single request may continue across multiple threads, and a single thread may serve multiple distinct requests. The proper mechanism for carrying identity through a reactive pipeline is the **Reactor Context** and Spring Security's **`ReactiveSecurityContextHolder`** API.

This lesson belongs to the **Spring WebFlux integration** chapter, focusing on **Reactive SecurityContext**. By the end of this lesson, learners will be able to:

- Explain the difference between Servlet-style `SecurityContextHolder` and `ReactiveSecurityContextHolder` in WebFlux.
- Place an `Authentication` confirmed by an HMAC verifier into the Reactor Context so authorization, services, and controllers receive the right identity.
- Understand the roles of `SecurityWebFilterChain`, `WebFilter`, `ServerWebExchange`, and `ServerSecurityContextRepository`.
- Read and verify the request body with reactive APIs without blocking the event loop or losing the body before `@RequestBody`.
- Configure a stateless path for machine-to-machine HMAC, preventing a single signed request from persisting as a logged-in session for subsequent requests.
- Test 401/403 responses, context propagation, key rotation, replay, canonicalization, and requests through proxies/gateways.

> Examples target Spring Security 6.x, Spring Framework 6.x, Spring Boot 3.x, and Reactor. API names/overloads may differ in specific project versions. The snippets illustrate integration boundaries; a production system still requires a complete HMAC verifier, key registry, and nonce store.

## 2. Why Is ThreadLocal Insufficient for Reactive SecurityContext?

A WebFlux execution may start on a Netty event loop, switch to another scheduler, await an asynchronous query, and resume on the next thread. Switching threads is normal behavior in a reactive pipeline.

```mermaid
flowchart TD
    A["HTTP request with HMAC signature"] --> B["WebFlux WebFilter"]
    B --> C["Verifier authenticates HMAC asynchronously"]
    C --> D["Create authenticated Authentication"]
    D --> E["contextWrite(ReactiveSecurityContextHolder.withAuthentication(auth))"]
    E --> F["Reactive Spring Security authorization"]
    F --> G["WebFlux handler / controller"]
    G --> H["Reactive service / repository"]
    H --> I["HTTP response"]
```

`ThreadLocal` is bound to **a single thread**; Reactor Context is bound to the **subscriber/subscription** of a reactive sequence. When an operator chain switches threads during execution, downstream operators can still access information from the Reactor Context according to context propagation rules.

Comparison:

| Mechanism | Typical Servlet/MVC | Spring WebFlux |
| --- | --- | --- |
| Typical SecurityContext storage | `SecurityContextHolder` with `ThreadLocal` | Reactor Context |
| API to read context | `SecurityContextHolder.getContext()` | `ReactiveSecurityContextHolder.getContext()` |
| API to attach Authentication to scope | `SecurityContextHolder.setContext(context)` | `publisher.contextWrite(ReactiveSecurityContextHolder.withAuthentication(auth))` |
| Relationship to threads | Current thread's context | Subscription-scoped context, independent of a fixed thread |
| API model | Synchronous retrieval | Returns `Mono<SecurityContext>` |
| Cleanup | Request/thread-scoped context clearing | Subscription scope ends; does not write into global state |

A common mistake is writing `SecurityContextHolder.getContext().setAuthentication(auth)` inside a `WebFilter` and assuming every operator and reactive service will see the identity. In WebFlux, that may affect only the current thread and is unreliable under asynchrony or thread hopping.

## 3. Three Components: Authentication, SecurityContext, and ReactiveSecurityContextHolder

### 3.1. Authentication Is Confirmed Only When HMAC Is Valid

`Authentication` represents the principal and authorities of an authenticated client. With HMAC, a client may send `X-Key-Id` to locate a candidate key, yet **a request-declared key ID or client ID is not a verified identity**.

A verifier may construct an authenticated `Authentication` only after it has:

1. Selected the right key and checked its status (active, revoked, expired, key rotation window).
2. Built canonical bytes per the signing contract and verified the HMAC signature.
3. Verified the timestamp within the allowed clock skew window.
4. Checked and recorded the nonce atomically per key/client to prevent replay, even across multiple instances.
5. Loaded the principal and `GrantedAuthority` values from the **server-side** registry/policy; bound granted scopes/tenants to the request.

Example creating the result inside the verifier after all steps above:

```java
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

record ServicePrincipal(String clientId, String tenantId) {}

// Perform ONLY AFTER key, HMAC, timestamp, and nonce are all valid.
ServicePrincipal principal =
    new ServicePrincipal("billing-worker", "tenant-a");

Authentication authenticated =
    UsernamePasswordAuthenticationToken.authenticated(
        principal,
        null, // Never put the shared secret into Authentication.credentials
        List.of(new SimpleGrantedAuthority("ORDER_CREATE"))
    );
```

In a real implementation, `clientId`, `tenantId`, and authorities must come from verified trusted data. Never take `X-Role: ADMIN`, `X-Tenant`, or body permissions and treat them as authorities merely because the request has a valid signature: permissions are determined by server policy and key/tenant bindings.

### 3.2. SecurityContext Holds Authentication

Spring Security uses `SecurityContext` as the container holding `Authentication`. In reactive pipelines, Spring Security provides an API to place identity into the Reactor Context without manually managing a `ThreadLocal`.

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentClientId =
    ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication())
        .map(Authentication::getName);
```

`ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>`. If there is no context, the publisher may complete empty; if a context exists with an unauthenticated `Authentication`, the proper security policy must still be enforced. Never call `.block()` to turn it into a synchronous result inside a WebFlux handler.

### 3.3. contextWrite: Placing Context into Reactive Scope

Minimal example:

```java
Mono<String> protectedOperation =
    ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName());

Mono<String> result = protectedOperation
    .contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(authenticated)
    );
```

When subscribed to `result`, `protectedOperation` can read the exact `Authentication` from Reactor Context. `contextWrite(...)` attaches context for **the upstream chain relative to the operator's position in the pipeline**; wrapping `chain.filter(exchange)` as shown lets downstream filters and handlers called by the chain read the context.

Do not confuse this with:

```java
// Wrong context when using imperative style in WebFlux:
SecurityContextHolder.getContext().setAuthentication(authenticated);

// Wrong: creating an independent publisher without attaching context
// to the pipeline actually handling the HTTP request:
Mono.just("ok")
    .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
        authenticated
    ));
// Calling another publisher afterward will not carry this Authentication.
```

Reactor Context **is not a session** and does not persist automatically across separate HTTP requests. Machine-to-machine HMAC should require every request to carry its own valid signature.

## 4. Where Does Spring Security WebFlux Handle Context?

Spring Security WebFlux uses `SecurityWebFilterChain` to define reactive security filters and `WebFilterChainProxy` to pick the matching chain. Key components:

| Component | Responsibility |
| --- | --- |
| `ServerWebExchange` | Represents WebFlux request, response, and exchange metadata |
| `WebFilter` | Intercepts, coordinates, or transforms the exchange in the reactive pipeline |
| `SecurityWebFilterChain` | Filter list and matcher for a group of HTTP exchanges |
| `ServerWebExchangeMatcher` | Decides which security chain/policy applies |
| `ReactorContextWebFilter` | Bridges `ServerSecurityContextRepository` into Reactor Context within the Spring Security chain |
| `ReactiveSecurityContextHolder` | API for reading/writing `SecurityContext` via Reactor Context |
| `AuthenticationWebFilter` | Built-in Spring Security filter for reactive authentication |
| `AuthorizationWebFilter` and authorization manager | Decides whether a request may proceed based on context/rules |
| `ServerSecurityContextRepository` | Policy for loading/saving `SecurityContext` across requests, e.g., web session or no-op |

For stateless HMAC, an appropriate configuration uses `NoOpServerSecurityContextRepository` so sessions are never treated as the identity source for subsequent requests. The verifier still runs every time a client calls a signed endpoint.

`SecurityWebFilterChain` must match routes by **method/path**. Never use the presence of `X-Signature` as the sole condition for matching the chain: clients omitting the header must still enter the HMAC-required policy and receive an authentication error. Unmatched routes need an explicit fallback.

## 5. Writing a Custom Reactive WebFilter That Sets Authentication from HMAC

To understand the exact scope of Reactor Context, consider a custom `WebFilter` first. When a more standardized authentication flow is desired, you can use `AuthenticationWebFilter` with `ServerAuthenticationConverter` and `ReactiveAuthenticationManager`; Section 7 examines that option.

### 5.1. The Verifier Contract Must Be Reactive

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public interface ReactiveHmacVerifier {
    // Mono emits an authenticated Authentication if all checks pass;
    // emits AuthenticationException on failure.
    Mono<Authentication> authenticate(
        ServerWebExchange exchange,
        byte[] requestBody
    );
}
```

The verifier receives a bounded, buffered `byte[]` body so it does not have to re-subscribe to the body stream. Inside the verifier, look up the key/nonce store using a **reactive client** whenever possible. Avoid JDBC/blocking SDK calls, `Thread.sleep`, `Mono.block()`, or synchronous network I/O directly on the Netty event-loop thread. If a legacy API forces blocking, isolate it with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` with resource caps and consider migrating to a reactive driver.

Computing `Mac.doFinal(...)` on a bounded payload is usually brief synchronous CPU work; measure payload sizes and real load to avoid turning verification into heavy CPU work on the event loop. The HMAC algorithm must use the encoding, canonicalization, and signature comparison specified by the contract.

### 5.2. Reading the Raw Body Without Losing Data for the Handler

`ServerHttpRequest.getBody()` returns `Flux<DataBuffer>`. It is not an `InputStream` that can be arbitrarily re-read; the body stream should typically be consumed only once.

Wrong example:

```java
exchange.getRequest().getBody().subscribe(buffer -> {
    // Read here to check HMAC and hope the controller can still read the body.
});
return chain.filter(exchange);
```

A manual `subscribe()` creates a separate subscription, breaking the ordering between authentication and HTTP processing; the handler may execute before verification finishes, or the body may be consumed improperly. **Compose publishers** within the same pipeline and pass a fresh body downstream.

In the example below:

- `DataBufferUtils.join(..., MAX_BODY_BYTES)` merges data buffers up to a limit; exceeding the limit emits `DataBufferLimitException`.
- Bytes are copied into an array, and the joined `DataBuffer` is released via `DataBufferUtils.release(...)`.
- `ServerHttpRequestDecorator` re-emits the body to the handler from a copy, using a fresh buffer on each subscription.
- `ServerWebExchange.mutate().request(decoratedRequest).build()` passes the wrapped request down the chain.

This choice fits **small JSON bodies that are payload-wise synchronous but read with reactive I/O**. Do not apply it verbatim to huge uploads, streaming, or multipart payloads that require stream processing; design an appropriate signing protocol and verification mechanism instead.

### 5.3. Complete Illustrative WebFilter

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class HmacReactiveAuthenticationFilter implements WebFilter {

    private static final int MAX_BODY_BYTES = 1024 * 1024; // 1 MiB
    private final ReactiveHmacVerifier verifier;

    public HmacReactiveAuthenticationFilter(ReactiveHmacVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    public Mono<Void> filter(
        ServerWebExchange exchange,
        WebFilterChain chain
    ) {
        Mono<byte[]> bodyMono = DataBufferUtils
            .join(exchange.getRequest().getBody(), MAX_BODY_BYTES)
            .map(buffer -> {
                try {
                    byte[] bytes = new byte[buffer.readableByteCount()];
                    buffer.read(bytes);
                    return bytes;
                } finally {
                    DataBufferUtils.release(buffer);
                }
            })
            .defaultIfEmpty(new byte[0])
            .onErrorResume(DataBufferLimitException.class, ex ->
                reject(exchange, HttpStatus.PAYLOAD_TOO_LARGE)
                    .then(Mono.empty())
            );

        return bodyMono.flatMap(body -> {
            // Only verifier errors are translated to 401.
            Mono<Authentication> verified = verifier
                .authenticate(exchange, body.clone())
                .switchIfEmpty(Mono.error(
                    new BadCredentialsException("Missing HMAC identity")
                ))
                .flatMap(auth -> auth.isAuthenticated()
                    ? Mono.just(auth)
                    : Mono.error(new BadCredentialsException(
                        "HMAC not authenticated"
                    ))
                )
                .onErrorResume(AuthenticationException.class, ex ->
                    reject(exchange, HttpStatus.UNAUTHORIZED)
                        .then(Mono.empty())
                );

            return verified.flatMap(authentication -> {
                ServerHttpRequest replayable =
                    new ServerHttpRequestDecorator(exchange.getRequest()) {
                        @Override
                        public Flux<DataBuffer> getBody() {
                            return Flux.defer(() -> Flux.just(
                                exchange.getResponse().bufferFactory()
                                    .wrap(body.clone())
                            ));
                        }
                    };

                ServerWebExchange downstream = exchange.mutate()
                    .request(replayable)
                    .build();

                return chain.filter(downstream)
                    .contextWrite(
                        ReactiveSecurityContextHolder
                            .withAuthentication(authentication)
                    );
            });
        });
    }

    private static Mono<Void> reject(
        ServerWebExchange exchange,
        HttpStatus status
    ) {
        exchange.getResponse().setStatusCode(status);
        return exchange.getResponse().setComplete();
    }
}
```

Tracing the example in execution order:

1. The body is joined with a size limit. Requests exceeding 1 MiB receive **413 Payload Too Large** (the limit applies to the body received by WebFlux, which may have undergone infrastructure transformations).
2. The verifier receives a copy of the body and returns `Mono<Authentication>`. When key, signature, timestamp, or nonce is invalid, it emits `AuthenticationException` and the filter returns **401 Unauthorized**.
3. When the verifier emits an authenticated `Authentication`, the filter builds a request decorator so the controller still reads the exact body bytes.
4. `chain.filter(downstream).contextWrite(ReactiveSecurityContextHolder.withAuthentication(authentication))` attaches the identity to the **continuing reactive pipeline**, enabling authorization and handlers to read the right `SecurityContext`.
5. No `SecurityContextHolder.setContext(...)` or custom `ThreadLocal`, no `block()`, and no detached `subscribe()`.

Two error types are handled within narrow scopes: `DataBufferLimitException` during body reading returns 413, and `AuthenticationException` from the verifier returns 401. Do not catch every controller exception as "HMAC failed": a controller can return 400 validation errors, domain errors, or system errors even when HMAC is valid.

`DataBufferUtils.join` manages cleanup of source buffers on error/cancellation; once the joined buffer is received, the example releases it in `finally` after copying. The request decorator creates a **fresh** `DataBuffer` on each downstream subscription, avoiding sharing a consumed/released buffer. Still test against the actual Netty runtime, content types, and application resource limits.

**Limitations of the example:** Buffering the entire body consumes memory proportional to concurrent requests; this example targets small JSON payloads and raw-body signing contracts. Streaming, multipart, compressed payloads, or very large bodies require a dedicated stream/digest authentication strategy. Alongside max body size, enforce header, timeout, concurrency, and request-size limits at the gateway/Netty. The verifier must also cap the length, format, and count of security headers.

## 6. Configuring SecurityWebFilterChain for a Stateless HMAC API

We protect only the `POST /internal/orders` endpoint, requiring authority `ORDER_CREATE`. One dedicated chain handles HMAC, while a second chain denies all other routes in this closed-API example.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
class HmacWebFluxSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain hmacChain(
        ServerHttpSecurity http,
        ReactiveHmacVerifier verifier
    ) {
        var signedRoute = new PathPatternParserServerWebExchangeMatcher(
            "/internal/orders", HttpMethod.POST
        );

        return http
            .securityMatcher(signedRoute)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .authorizeExchange(exchanges -> exchanges
                .anyExchange().hasAuthority("ORDER_CREATE"))
            .addFilterAt(
                new HmacReactiveAuthenticationFilter(verifier),
                SecurityWebFiltersOrder.AUTHENTICATION)
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain fallbackChain(ServerHttpSecurity http) {
        return http
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .authorizeExchange(exchanges -> exchanges
                .anyExchange().denyAll())
            .build();
    }
}
```

Key takeaways:

- `PathPatternParserServerWebExchangeMatcher` checks **method and path**, so requests missing a signature still enter the HMAC chain and receive 401. Never build a matcher based solely on `X-Signature`.
- `@Order(1)` and `@Order(2)` define chain precedence; the first matching chain processes the exchange. The fallback denies requests outside published endpoints. Applications with public endpoints, actuator, or browser login need dedicated, intentionally declared chains.
- `SecurityWebFiltersOrder.AUTHENTICATION` places the custom `WebFilter` in the authentication stage before authorization. `ReactorContextWebFilter` and Spring Security filters cooperate to carry context through Reactor.
- `NoOpServerSecurityContextRepository` avoids saving `SecurityContext` to a session. Every HTTP request must be signed and authenticated independently; `contextWrite` suffices for the current request.
- `hasAuthority("ORDER_CREATE")` is **authorization**: a valid HMAC without that permission is still blocked (**403 Forbidden** under normal authenticated access-denied handling).
- `csrf.disable()` makes sense only for stateless machine-to-machine chains that do not rely on cookies/sessions as credentials. If the application serves browsers, configure CSRF and CORS separately on the appropriate routes.

In WebFlux, a `WebFilter` bean can be auto-registered application-wide. Declaring a `@Component` filter and also adding that same instance via `addFilterAt(...)` can run it twice or apply it to non-HMAC endpoints. This example instantiates the filter inside the chain configuration to bound its scope. If your project injects the filter as a bean, explicitly control registration so it runs only where intended.

Never call `chain.filter(...)` before verification finishes. If authentication asynchronously fetches keys or nonces, **compose** the verifier publisher into the pipeline as shown; never manually `subscribe()` and respond prematurely.

## 7. AuthenticationWebFilter and ReactiveAuthenticationManager: The Built-In Alternative

Spring Security provides `AuthenticationWebFilter` to implement a consistent authentication workflow:

```mermaid
flowchart LR
    A["ServerWebExchange"] --> B["ServerAuthenticationConverter"]
    B --> C["Unauthenticated Authentication"]
    C --> D["ReactiveAuthenticationManager"]
    D --> E{"HMAC / freshness / replay valid?"}
    E -- "Yes" --> F["Successful Authentication"]
    F --> G["SecurityContext and success handler"]
    E -- "No" --> H["Failure handler / 401"]
```

A common structure:

1. `ServerAuthenticationConverter` reads request metadata, extracts authentication evidence, and constructs an **unauthenticated** `Authentication`.
2. `ReactiveAuthenticationManager` verifies the HMAC and returns an authenticated `Mono<Authentication>` or emits the corresponding error.
3. `AuthenticationWebFilter` invokes success/failure handlers and propagates context, integrating with the configured `ServerSecurityContextRepository`.

Conceptual wiring example:

```java
AuthenticationWebFilter filter =
    new AuthenticationWebFilter(reactiveAuthenticationManager);

filter.setServerAuthenticationConverter(hmacAuthenticationConverter);
filter.setRequiresAuthenticationMatcher(signedRoute);
filter.setSecurityContextRepository(
    NoOpServerSecurityContextRepository.getInstance()
);

http.addFilterAt(filter, SecurityWebFiltersOrder.AUTHENTICATION);
```

Here `reactiveAuthenticationManager`, `hmacAuthenticationConverter`, and `signedRoute` are application dependencies to be defined separately. `AuthenticationWebFilter` fits well when you want Spring Security's standard authentication flow, failure/success handlers, and extensibility.

**Specifically for HMAC-signed bodies:** The converter may consume `Flux<DataBuffer>`. Reading the request body inside the converter **does not automatically make it re-readable by the controller**. You need a `WebFilter`/body decorator running at the proper position to buffer within limits, preserve bytes, and pass the decorated exchange downstream before the converter/manager use that data. Avoid two independent subscriptions to the source body.

If HMAC signs only method, URI, and headers, reading the body for authentication is unnecessary. However, when the body affects the action without being covered by the signature or another constraint, the contract may fail to protect integrity as intended.

## 8. Retrieving Authentication in Reactive Handlers and Services

### 8.1. In Controllers

Spring Security WebFlux supports injecting `@AuthenticationPrincipal` resolved from the Reactive `SecurityContext`:

```java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

record OrderCommand(String orderId) {}

@RestController
class InternalOrderController {

    @PostMapping("/internal/orders")
    Mono<Map<String, String>> create(
        @AuthenticationPrincipal ServicePrincipal principal,
        @RequestBody Mono<OrderCommand> body
    ) {
        return body.map(order -> Map.of(
            "clientId", principal.clientId(),
            "orderId", order.orderId()
        ));
    }
}
```

This merely illustrates retrieving the principal and body. In real business code, the controller must call a service to verify the client is authorized to create orders in the corresponding `tenantId`; holding `ORDER_CREATE` does not grant access to every resource across every tenant.

### 8.2. In Reactive Services

A service can read the context directly via a publisher:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public Mono<String> currentClientName() {
    return ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication())
        .filter(Authentication::isAuthenticated)
        .map(Authentication::getName);
}
```

If business logic requires a context to be present, handle `Mono.empty()` with an explicit error; never assume `Authentication` is always available. For complex workflows, passing the authenticated principal as a service parameter can make testing easier and permission boundaries clearer.

### 8.3. Context Propagation Across `publishOn`, `subscribeOn`, and Async Boundaries

Within a single Reactor chain, `contextWrite` still supplies context data to upstream operators per Reactor rules, even when the pipeline uses `publishOn` or `subscribeOn`. However, when spawning a **separate subscription**, using callbacks from non-Reactor libraries, publishing messages to a queue, or launching a background task with an independent `subscribe()`, context does not automatically turn into a permanent credential.

When background work is needed, pass minimal verified data (such as client ID and permitted tenant) in a controlled message, and enforce execution permissions at the consumer. Never copy raw HMAC keys, signatures, or the entire Reactor Context to external systems.

Never store `Authentication` in a mutable field on a singleton `WebFilter` or `@Service`: concurrent requests will overwrite each other. Never attempt to use `InheritableThreadLocal` to solve context propagation in WebFlux.

## 9. Reactor Context, Session Persistence, and Lifecycle

Three mechanisms have distinct scopes:

| Mechanism | Scope | Should It Persist HMAC Auth Across Requests? |
| --- | --- | --- |
| `ReactiveSecurityContextHolder.withAuthentication(auth)` | The wrapped reactive subscription | Yes, for the current request only |
| `NoOpServerSecurityContextRepository` | Does not persist `SecurityContext` to a repository | Appropriate for stateless HMAC |
| `WebSessionServerSecurityContextRepository` | Loads/saves `SecurityContext` tied to `WebSession` | Do not use as HMAC proof for new requests if every request must be signed |

For HMAC requests, a client may send multiple consecutive requests over the same TCP connection or with the same session cookie; each request **must still** carry a new timestamp, nonce, and signature. A prior request's success does not automatically authenticate the next request.

`ReactiveSecurityContextHolder.clearContext()` returns a Reactor Context modifier, not an imperative equivalent of `SecurityContextHolder.clearContext()`. If you need a reactive branch without context, design publisher scoping and apply context transformations at the right place. The HMAC example in Section 5 relies on scoping `contextWrite` to `chain.filter(...)`, so no `ThreadLocal` needs manual clearing when the response finishes.

Never place `contextWrite` at the end of an unrelated publisher and expect other filters or handlers to inherit it. Where you wrap the publisher and when subscription occurs determine which code sees the context.

## 10. Canonical Request and Proxy/Gateway in WebFlux

`ServerWebExchange` exposes `ServerHttpRequest`, from which you can read:

| WebFlux API | Value | Signing Caveats |
| --- | --- | --- |
| `getRequest().getMethod()` | HTTP method | Must be a field in the canonicalization contract |
| `getRequest().getURI().getRawPath()` | Raw path of the URI received by the application | Not automatically the original wire path before a proxy |
| `getRequest().getURI().getRawQuery()` | Raw query from the URI seen by the server | Differs from decoded pairs in `getQueryParams()` |
| `getRequest().getHeaders()` | HTTP headers received by WebFlux | Guard against duplicate/ambiguous headers and normalize per contract |
| `getRequest().getBody()` | `Flux<DataBuffer>` for the body | Must handle streaming and resource lifecycle |
| `getRequest().getPath()` | Parsed request path used in routing | Not automatically equal to canonical raw URI |
| `getRequest().getRemoteAddress()` | Peer address | Behind a proxy this is typically the gateway, not proof of client ID |

Cases that should have test vectors:

```text
POST /internal/orders?tag=a%20b&mode=fast
POST /internal/orders?mode=fast&tag=a+b
POST /internal/orders?tag=a%20b&tag=c
```

Requests can differ in raw bytes, query ordering, or parameter count. Specify explicitly whether queries are sorted, how duplicate keys are handled, whether percent-encoding is decoded, and whether `+` remains distinct from `%20`. Never rely solely on `getQueryParams()` to reconstruct the original representation.

For signed headers, agree on header names (case-insensitive), ordering, whitespace, multi-value handling, headers proxies may alter, and encoding. Never rely solely on `getFirst("X-Key-Id")` without a policy for duplicate identifier headers or proxy-merged headers.

For the body, signing raw bytes means two JSON payloads with different field ordering or whitespace produce different digests even if they express similar business data. If choosing canonical JSON, both sides must agree on a specific canonicalization standard; never parse into an object and re-serialize arbitrarily.

### 10.1. Risks Introduced by Gateways

- **Path rewriting:** client signs `/public/v1/orders` while WebFlux receives `/internal/orders`; decide which side verifies, or establish a clearly defined trusted mapping.
- **Forwarded headers:** trust `Forwarded`/`X-Forwarded-*` only from a trusted proxy. Headers sent directly by Internet clients are not proof of host, scheme, or path.
- **Header transformations:** gateways adding, removing, or merging headers can alter canonical bytes; sign a header set with a stable contract.
- **Body transformations:** decompression, line-ending normalization, or JSON re-serialization before the verifier can alter the signed body.
- **Multi-instance:** an in-memory nonce store on one node does not block replays to another node. Use a shared nonce store with atomic check-and-insert and an appropriate TTL.

HMAC verifies **authenticity and integrity of the signed content** under a shared key; it does not replace TLS, gateway controls, authorization, or resource limits.

## 11. Testing Reactive SecurityContext and HMAC End-to-End

### 11.1. Unit Test: Reactor Context Does Not Depend on ThreadLocal

Example using Reactor Test and an `Authentication` created by a test fixture:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveSecurityContextExampleTest {

    @Test
    void downstreamPublisherReadsAuthenticationFromReactorContext() {
        Authentication auth =
            UsernamePasswordAuthenticationToken.authenticated(
                "billing-worker",
                null,
                List.of(new SimpleGrantedAuthority("ORDER_CREATE"))
            );

        Mono<String> readPrincipal =
            ReactiveSecurityContextHolder.getContext()
                .map(ctx -> ctx.getAuthentication().getName());

        StepVerifier.create(readPrincipal.contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(auth)
            ))
            .expectNext("billing-worker")
            .verifyComplete();
    }
}
```

This test proves basic **context propagation**, not that the verifier checks signatures. When testing HTTP authentication, load the real `SecurityWebFilterChain` and use real signature test vectors or an explicitly controlled fake verifier.

### 11.2. Integration Test with WebTestClient

`WebTestClient` is well suited for testing WebFlux routes, responses, and security filters. For a test loading the full Spring Boot/WebFlux Security configuration:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class HmacWebFluxSecurityIntegrationTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void missingSignatureIsRejected() {
        webTestClient.post()
            .uri("/internal/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"orderId\":\"ORD-1001\"}")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

Do not merely use `@WithMockUser` or mock the controller and conclude HMAC works: those can create an authentication while bypassing the HMAC verifier completely. Send signatures from a client fixture to the HTTP endpoint and verify results at both authorization and controller layers.

### 11.3. Mandatory Test Matrix

| Scenario | Expected Outcome | What Is Verified |
| --- | --- | --- |
| Valid HMAC, client has `ORDER_CREATE` | Request succeeds per business logic | Context and authority reach the handler |
| Missing `X-Signature` | 401 | Matcher protects endpoint even without signing header |
| Bad signature or single body byte altered | 401 | Verifier genuinely checks signed content |
| Nonexistent, revoked, or expired Key ID | 401 | Key lifecycle and key rotation |
| Timestamp expired or too far ahead of clock | 401 | Freshness bounds |
| Replaying previously accepted key/nonce | 401 or agreed replay code | Atomic replay store |
| Two replay requests across two instances | Only one request accepted | Shared nonce state, race-free |
| Valid signature without `ORDER_CREATE` | 403 | Authentication separated from authorization |
| Client signs request for an unauthorized tenant | Rejected | Tenant/resource binding |
| Validly signed JSON with syntax error | Parse/validation error, typically 400 | MVC/WebFlux handler error not misreported as HMAC failure |
| JSON body read by filter then controller `@RequestBody` | Controller still receives full bytes | Request decorator works |
| Body exceeds `MAX_BODY_BYTES` | 413 | Buffer and memory limits |
| Different method/path than signed route | Fallback/other policy denies | No bypass by switching routes |
| Duplicate signed header or ambiguous value | Handled consistently per protocol | No gateway/app discrepancy |
| Gateway rewrites URI or re-serializes body | Matches agreed contract or rejects | Canonicalization at actual boundary |
| `publishOn` between filter and service | Service still sees exact principal | Reactor Context propagation |
| Two concurrent requests from two clients | No context bleed between subscriptions | No reliance on shared mutable state |
| Verifier fails due to network/nonce store outage | Fail closed; error code per policy | Never allow through by default on missing verification |

When debugging, log request ID, reason code, masked key ID, canonicalization version, and latency as needed; never log secrets, sensitive raw bodies, or expected signatures. Run proxy tests through the production rewrite and forwarded-header configuration whenever feasible.

## 12. Common Pitfalls and How to Fix Them

### 12.1. Using Servlet's SecurityContextHolder

```java
// Wrong for reactive WebFlux:
SecurityContextHolder.getContext().setAuthentication(auth);
```

Replace with `chain.filter(exchange).contextWrite(ReactiveSecurityContextHolder.withAuthentication(auth))` within the authenticated processing scope. Never expect `ThreadLocal` to follow a reactive subscription.

### 12.2. Manual `subscribe` or `block` Inside WebFilter

```java
// Wrong: detached subscribe does not wait for authentication before continuing.
verifier.authenticate(exchange, body).subscribe(...);
return chain.filter(exchange);
```

Compose the verifier's `Mono` and `chain.filter(...)` with `flatMap`, `then`, and appropriate operators so HMAC verification ordering is always explicit. Never call `block()` on the event loop; blocking I/O must be isolated in a controlled manner.

### 12.3. Reading the Body Twice from the Source Request

`getBody()` is the request body publisher, not an infinitely replayable copy. Reading it in the filter and letting the controller subscribe directly to the old body can cause data loss. Use bounded buffering and `ServerHttpRequestDecorator` with a fresh buffer for downstream, or design a suitable streaming verifier.

### 12.4. Attaching Context to an Unrelated Publisher

`contextWrite` applies only to the subscription scope of the wrapped publisher chain. If you create `Mono<Void> unused = ...contextWrite(...)` while the HTTP pipeline returns a different `Mono`, `unused`'s context will never reach the live pipeline.

### 12.5. Valid Signature Granting Every Permission

HMAC proves only that the client knows a valid secret and signed fields were unaltered per contract. Authorities must come from the server, and services still must check tenant or resource permissions. Never treat `isAuthenticated()` as equivalent to `hasAuthority("ORDER_CREATE")`.

### 12.6. Saving HMAC Context into WebSession

Persisting `SecurityContext` from one signed request into a session and reusing it on later requests can bypass per-request signature and nonce checks. Use `NoOpServerSecurityContextRepository` for stateless HMAC APIs unless there is an explicitly designed reason otherwise.

### 12.7. Confusing Request Routing with Canonicalization

`PathPatternParserServerWebExchangeMatcher` selects which endpoint receives a policy. It neither canonicalizes signatures nor prevents replays. Client and verifier need a dedicated canonical URI/query/header/body definition, and gateways must follow it too.

## 13. Project Implementation Steps

1. **Establish the signing contract:** define canonical request version, method, URI/query, signed headers, raw body digest, signature encoding, timestamp, and nonce.
2. **Define route scope:** write `ServerWebExchangeMatcher` by method/path for HMAC, a fallback chain, and specific authority rules in `authorizeExchange`.
3. **Isolate the reactive verifier:** look up keys, enforce key rotation, verify canonical signatures, distributed timestamp/nonce, and return `Mono<Authentication>` from trusted permission data.
4. **Handle bodies with bounds:** buffer only when strictly necessary; preserve bytes for the WebFlux handler, release `DataBuffer` instances, and handle cancellation/errors.
5. **Attach Reactive SecurityContext in the right scope:** wrap the `chain.filter(...)` publisher with `contextWrite(ReactiveSecurityContextHolder.withAuthentication(auth))` after authentication.
6. **Do not reuse identity across sessions:** configure `NoOpServerSecurityContextRepository` for stateless machine-to-machine APIs; every HTTP request signs itself.
7. **Enforce authorization separately:** `hasAuthority(...)` in the security chain and tenant/resource checks in services.
8. **Test end-to-end from HTTP to handler:** use `WebTestClient`, `StepVerifier`, test vectors, and multi-instance gateway/replay tests to verify both signatures and context propagation.

**Key takeaway:** In Spring WebFlux, the authenticated identity travels with the **Reactor Context of the reactive subscription**. The HMAC verifier proves the request is valid; `ReactiveSecurityContextHolder` carries `Authentication` to authorization and handlers; `SecurityWebFilterChain` determines which requests must be signed; authorization determines what the client is permitted to do. Getting all four links right secures HMAC APIs without relying on `ThreadLocal` or accidentally persisting login sessions across requests.
