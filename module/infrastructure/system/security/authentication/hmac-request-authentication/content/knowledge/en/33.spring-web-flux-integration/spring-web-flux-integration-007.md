# Reactive Authentication in Spring WebFlux for HMAC HTTP Request Authentication

## 1. What Is Reactive Authentication and What Problem Does It Solve?

In Spring WebFlux systems, HTTP requests are processed using asynchronous `Publisher` chains, most commonly Project Reactor's `Mono` and `Flux`. Authentication is not simply a function returning `true` or `false`: the application must retrieve keys, compute and compare signatures, validate timestamps/nonces, identify the client, establish a security context, and proceed to authorization without blocking the event loop.

With the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client generates an HMAC from a **shared secret** and a **canonical request** per the signing contract. Signed data may include the HTTP method, URI, selected headers, and a body hash. The server must verify the signature, prevent replay attacks using timestamps and nonces, support key rotation, test behavior behind proxies/gateways, and distinguish **authentication** from **authorization**.

In Spring WebFlux:

- **Authentication**: verifies that the request comes from a client holding a valid shared secret and creates a trusted principal.
- **Authorization**: checks whether the authenticated principal holds the authority or permissions for a specific resource/tenant.
- **Reactive authentication**: performs authentication steps through Reactor operators; any I/O waiting on a key store or nonce store should use non-blocking APIs.
- **Security context**: lives in the **Reactor Context** of the processing chain, rather than relying on a fixed `ThreadLocal` throughout the request as commonly done in blocking servlets.

For example: a client signs `POST /api/orders` with a JSON body. The signature is valid, yet the client holds only `orders:read`: the request **is authenticated** but receives `403 Forbidden` when authorization requires `orders:create`. If the signature is invalid, the request is unauthenticated and typically receives `401 Unauthorized`.

The goal of this lesson is to implement a structured request path that preserves the exact signed bytes and returns consistent errors **before the handler causes any side effects**.

## 2. WebFlux Security Flow Compared to Spring MVC

Spring MVC Servlet typically uses `SecurityFilterChain`, `OncePerRequestFilter`, and `HttpServletRequest`. Spring WebFlux uses different APIs:

| Servlet / Spring MVC | Reactive / Spring WebFlux | Role |
| --- | --- | --- |
| `SecurityFilterChain` | `SecurityWebFilterChain` | Defines filters and policies for HTTP requests |
| `FilterChainProxy` | `WebFilterChainProxy` | Selects and dispatches security web filters |
| `OncePerRequestFilter` | `WebFilter` | Intercepts, forwards, or transforms requests/responses |
| `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` | Accesses the HTTP request and exchange |
| `AuthenticationManager` | `ReactiveAuthenticationManager` | Validates credentials |
| `AuthenticationFilter` or custom filter | `AuthenticationWebFilter` | Converts credentials into an authenticated principal |
| `AuthenticationConverter` (Servlet) | `ServerAuthenticationConverter` | Extracts credentials from the request |
| `SecurityContextHolder` | `ReactiveSecurityContextHolder` | Reads the Reactor-compatible security context |
| `AuthenticationEntryPoint` | `ServerAuthenticationEntryPoint` | Responds when authentication is required, typically 401 |
| `AccessDeniedHandler` | `ServerAccessDeniedHandler` | Responds when authenticated but lacking permission, typically 403 |
| `MockMvc` | `WebTestClient` | Tests HTTP/filter chains |

```mermaid
flowchart TD
    A["HTTP request arrives at WebFlux"] --> B["Spring Security WebFilterChainProxy"]
    B --> C["Bounded body buffer / replay if body is signed"]
    C --> D["AuthenticationWebFilter"]
    D --> E["ServerAuthenticationConverter"]
    E --> F["ReactiveAuthenticationManager"]
    F --> G{"HMAC, timestamp,\nnonce, key valid?"}
    G -->|No| H["Failure handler / 401"]
    G -->|Yes| I["Authenticated principal\nin Reactor Context"]
    I --> J["AuthorizationWebFilter"]
    J -->|Insufficient permission| K["Access denied / 403"]
    J -->|Authorized| L["WebFlux Handler + Service"]
```

The diagram shows logical relationships; the ordering of other filters (CORS, security context, headers, etc.) depends on configuration. For signed request bodies, buffering must happen before the converter/verifier reads the body. If the body is not signed, buffering may be unnecessary.

**Do not port Servlet code verbatim to WebFlux**: `HttpServletRequestWrapper`, `OncePerRequestFilter`, and calling `SecurityContextHolder.getContext()` are not equivalent to `ServerHttpRequestDecorator`, `WebFilter`, and Reactor Context.

## 3. Core Components of Reactive Authentication

### 3.1. `ServerAuthenticationConverter`

`ServerAuthenticationConverter` accepts a `ServerWebExchange` and returns `Mono<Authentication>`. Its responsibility is **extracting credentials**, such as key ID, timestamp, nonce, signature, and canonical request data.

- `Mono.just(authentication)`: credentials extracted and authentication should be attempted.
- `Mono.empty()`: no authentication attempt on a path permitted to skip; appropriate only when policy explicitly allows requests to follow that path.
- `Mono.error(new BadCredentialsException(...))`: invalid or missing credentials on an endpoint requiring HMAC.

The converter **must never** treat the mere presence of an `X-Signature` header as proof of successful authentication. It only builds an unauthenticated token for the manager to verify.

### 3.2. `ReactiveAuthenticationManager`

`ReactiveAuthenticationManager.authenticate(Authentication)` returns `Mono<Authentication>`. The manager must invoke the verifier, look up valid credentials/keys, verify signature, timestamp, and nonce, and map authorities from a trusted source. On success, it produces an authenticated `Authentication`.

I/O calls to the key store or nonce store must preserve the reactive pipeline. Avoid `block()`, `toFuture().get()`, `Thread.sleep()`, and manual `subscribe()` calls inside converters, managers, or filters. Out-of-band `subscribe()` calls easily break error propagation, cancellation, and security context propagation.

### 3.3. `AuthenticationWebFilter`

`AuthenticationWebFilter` connects the converter, manager, and authentication handlers. When authentication succeeds, it establishes the security context and continues the filter chain. On failure, it invokes `ServerAuthenticationFailureHandler`, which can use `ServerAuthenticationEntryPointFailureHandler` to return `401`.

For stateless APIs, `NoOpServerSecurityContextRepository` is typically configured so identity is not persisted in a web session. Identity still propagates to downstream processing in the Reactor Context of the current request.

### 3.4. `SecurityWebFilterChain` and Authorization

`ServerHttpSecurity.authorizeExchange(...)` defines route policies. For instance, `POST /api/orders` requires `orders:create`. After the manager authenticates, the authorization filter checks the principal and authorities. A valid HMAC client can still receive `403`.

Tenant/ownership authorization must also be enforced in services or resource-protection policies; a broad authority such as `orders:read` does not permit reading orders belonging to an arbitrary tenant.

## 4. Why Is Reactor Context Important?

In a reactive application, a processing chain may hop from one thread to another. `ThreadLocal` is not a reliable place to hold principals across operators and schedulers.

Example service accessing the current identity:

```java
public Mono<String> currentClientId() {
    return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getPrincipal)
            .cast(HmacClientPrincipal.class)
            .map(HmacClientPrincipal::clientId);
}
```

This assumes the manager produced an `HmacClientPrincipal` of that type. In a WebFlux controller, you can also use `@AuthenticationPrincipal`:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public Mono<ResponseEntity<OrderResponse>> create(
            @AuthenticationPrincipal HmacClientPrincipal principal,
            @RequestBody Mono<CreateOrderRequest> body) {

        return body.flatMap(input ->
                service.create(principal.clientId(), input))
                .map(order -> ResponseEntity.status(HttpStatus.CREATED)
                        .body(order));
    }
}
```

`OrderService`, `CreateOrderRequest`, and `OrderResponse` are application types. Services should handle I/O reactively when using this stack. Never use imperative `SecurityContextHolder.getContext()` as the default source of identity in WebFlux.

Important: when spawning a new chain via manual `subscribe()`, context and errors do not naturally flow with the request chain. To let Spring Security manage authentication, return `Mono`/`Flux` and compose them intentionally with `map`, `flatMap`, `then`, and `onErrorResume`.

## 5. Special Problem: WebFlux Request Body Is Flux<DataBuffer>

`ServerHttpRequest.getBody()` returns `Flux<DataBuffer>`. Each `DataBuffer` may reference pooled/reference-counted memory (such as Netty). Do not assume the body stream can be subscribed to indefinitely; many real HTTP requests provide a single-use body.

If HMAC signs a body hash, the verifier needs the **exact bytes the handler will receive**. If the authentication converter reads the body and downstream reads the original request again, downstream may see an empty stream or a subscription error. If verification waits until the handler finishes reading, side effects may have already occurred before rejecting the request.

Solution for small JSON APIs:

1. Enforce explicit body limits at the gateway/container and in the application.
2. Aggregate the body into a **bounded** byte array before authentication.
3. Release `DataBuffer` instances per Spring WebFlux's contract.
4. Reconstruct the request with `ServerHttpRequestDecorator`, whose `getBody()` replays the exact verified bytes.
5. Pass the aggregated body bytes as input to the HMAC verifier.
6. Allow the request to reach the controller only after HMAC, timestamp/nonce, and key checks succeed.

`DataBufferUtils.join(publisher, maxByteCount)` helps aggregate buffers within a byte limit. Never call `collectList()` or unbounded `join()` on bodies coming from the Internet. Call `DataBufferUtils.release(...)` after reading the returned buffer; if the pipeline is cancelled or exceeds the limit, rely on `DataBufferUtils`'s cleanup contract and test with the real container.

### Why Not Use Blocking Reads?

```java
// Wrong in a WebFlux handler/filter:
byte[] body = request.getBody()
        .map(this::bytes)
        .collectList()
        .block() // Blocks event loop and breaks reactive composition.
        .get(0);
```

Besides blocking, this example imposes no body limit and fails to guarantee buffer release. Reactive authentication must return a publisher so downstream proceeds once data and authentication results are ready.

## 6. Pattern for a Bounded Body-Buffering WebFilter That Replays Downstream

A clean way to keep responsibilities separate is a **body-buffering `WebFilter`** running before `AuthenticationWebFilter`. The HMAC converter then reads the buffered body from an internal exchange attribute without reading the body stream again.

The code below illustrates a blocking-free JSON API with a 1 MiB body cap; **do not apply it verbatim to streaming uploads, multipart requests, or very large payloads**.

```java
public final class SignedBodyBufferingWebFilter implements WebFilter {

    public static final String ATTR_BODY =
            SignedBodyBufferingWebFilter.class.getName() + ".body";
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        String path = exchange.getRequest()
                .getPath().pathWithinApplication().value();

        // Endpoint defined as public; no need to read body for HMAC.
        if ("/api/health".equals(path)) {
            return chain.filter(exchange);
        }

        return DataBufferUtils.join(
                        exchange.getRequest().getBody(), MAX_BODY_BYTES)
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
                .flatMap(bytes -> {
                    // byte[] scoped to current exchange; avoid retaining across requests.
                    exchange.getAttributes().put(ATTR_BODY, bytes.clone());

                    ServerHttpRequest replayable =
                            new ServerHttpRequestDecorator(
                                    exchange.getRequest()) {
                        @Override
                        public Flux<DataBuffer> getBody() {
                            return Flux.defer(() ->
                                    Flux.just(exchange.getResponse()
                                            .bufferFactory()
                                            .wrap(bytes.clone())));
                        }
                    };

                    return chain.filter(exchange.mutate()
                            .request(replayable).build());
                })
                .onErrorResume(DataBufferLimitException.class, error -> {
                    exchange.getResponse()
                            .setStatusCode(HttpStatus.PAYLOAD_TOO_LARGE);
                    return exchange.getResponse().setComplete();
                });
    }
}
```

The example uses types from `org.springframework.web.server`, `org.springframework.http.server.reactive`, `org.springframework.core.io.buffer`, and Reactor; imports are omitted for readability.

Key details to understand:

- `join(..., MAX_BODY_BYTES)` caps the total bytes collected. Empty bodies become `byte[0]`.
- `DataBufferUtils.release(buffer)` sits in `finally` because the joined buffer may require releasing.
- `Flux.defer(...)` creates a fresh publisher per subscription; `bytes.clone()` protects request data from downstream reads mutating the array.
- The filter stores a copy of bytes in an exchange attribute for the converter. Never use body-holding attributes as a global cache; never log raw bodies.
- Exceeding the size limit returns `413 Content Too Large` and halts the pipeline before authentication/handlers.
- The example processes bodies only within the filter's scope. With multiple chains/routes, align matchers to avoid buffering bodies unnecessarily.
- `Content-Length` is metadata; always measure **actual received bytes** since the header may be missing or forged.

Memory cost is roughly body size multiplied by concurrent requests and copies. Even with a 1 MiB limit, thousands of concurrent requests can create heavy heap pressure. Enforce gateway limits, read timeouts, connection/rate limits, and appropriate backpressure. For large payloads, choose a streaming verification design or separate upload ingestion path.

**Production fix needed:** When CORS preflight or other public endpoints exist, add precise skip matchers. Never treat an unsigned preflight as a business API call, and never open a vulnerability by unconditionally skipping every `OPTIONS` request on protected endpoints.

## 7. Converter: Building an Unauthenticated Token from the Request

The converter extracts HMAC headers, HTTP method, URI/query, and body bytes. It never accesses the shared secret directly or grants authorities itself.

Assume the contract uses four headers `X-Key-Id`, `X-Request-Timestamp`, `X-Request-Nonce`, and `X-Signature`; the example includes only `Content-Type` among signed headers. In practice, agree on the header list and canonicalization rules with the client.

```java
public record HmacEvidence(
        String keyId,
        String timestamp,
        String nonce,
        String signature,
        HttpMethod method,
        String rawPath,
        String rawQuery,
        String contentType,
        byte[] body) {

    public HmacEvidence {
        body = body.clone();
    }

    @Override
    public byte[] body() {
        return body.clone();
    }
}

public final class HmacServerAuthenticationConverter
        implements ServerAuthenticationConverter {

    @Override
    public Mono<Authentication> convert(ServerWebExchange exchange) {
        String path = exchange.getRequest()
                .getPath().pathWithinApplication().value();

        if ("/api/health".equals(path)) {
            return Mono.empty();
        }

        byte[] body = exchange.getAttribute(
                SignedBodyBufferingWebFilter.ATTR_BODY);
        if (body == null) {
            // Misconfiguration/filter-order error; never treat as valid credential.
            return Mono.error(new IllegalStateException(
                    "HMAC body buffer is missing"));
        }

        HttpHeaders h = exchange.getRequest().getHeaders();
        String keyId = h.getFirst("X-Key-Id");
        String timestamp = h.getFirst("X-Request-Timestamp");
        String nonce = h.getFirst("X-Request-Nonce");
        String signature = h.getFirst("X-Signature");

        if (isBlank(keyId) || isBlank(timestamp)
                || isBlank(nonce) || isBlank(signature)) {
            return Mono.error(new BadCredentialsException(
                    "Invalid HMAC credentials"));
        }

        URI uri = exchange.getRequest().getURI();
        HmacEvidence evidence = new HmacEvidence(
                keyId, timestamp, nonce, signature,
                exchange.getRequest().getMethod(),
                uri.getRawPath(), uri.getRawQuery(),
                h.getFirst(HttpHeaders.CONTENT_TYPE), body);

        Authentication candidate =
                UsernamePasswordAuthenticationToken.unauthenticated(
                        evidence, null);

        return Mono.just(candidate);
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

`HmacEvidence` is an **unauthenticated** credential object. Never use `UsernamePasswordAuthenticationToken.authenticated(...)` in the converter because the signature has not been compared yet.

Parsing should enforce length limits per header, reject duplicate/ambiguous headers per contract, and validate timestamp, nonce, and signature formats. Calling `getFirst(...)` is acceptable only if the contract **forbids** duplicate authentication headers and the application/ingress checks for them, preventing signer and server from interpreting different values.

`getRawPath()` and `getRawQuery()` reflect the representation observed by the server at that moment. When a gateway rewrites paths or normalizes queries, specify the exact canonical representation to sign and trust forwarding headers only from controlled proxies. Never use `@PathVariable` or parsed JSON objects to reconstruct the raw URI/body.

## 8. ReactiveAuthenticationManager: Verifying HMAC and Creating the Principal

Consider an application-provided verifier:

```java
public record HmacClientPrincipal(String clientId, String tenantId) {
}

public record VerifiedHmacClient(
        HmacClientPrincipal principal,
        Collection<? extends GrantedAuthority> authorities) {
}

@FunctionalInterface
public interface ReactiveHmacVerifier {
    Mono<VerifiedHmacClient> verify(HmacEvidence evidence);
}
```

The verifier is responsible for:

1. Looking up the credential from `keyId` in a trusted store and confirming the key version is active. During rotation overlap, accept only authorized key versions.
2. Reconstructing the canonical request per contract: method, path/query, selected headers, raw body hash, and timestamp/nonce.
3. Computing the HMAC with the shared secret (e.g., `HmacSHA256`) and comparing signatures **byte-wise** using a timing-safe operation; rejecting invalid signatures.
4. Checking the timestamp within the defined UTC/clock-skew acceptance window.
5. Preventing replay using the nonce within the appropriate client/key scope, via an atomic operation in a store shared across instances.
6. Returning the principal and authorities mapped from server policy, **never trusting caller-declared roles/tenants**.

The manager can be compact:

```java
public final class HmacReactiveAuthenticationManager
        implements ReactiveAuthenticationManager {

    private final ReactiveHmacVerifier verifier;

    public HmacReactiveAuthenticationManager(
            ReactiveHmacVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    public Mono<Authentication> authenticate(
            Authentication candidate) {

        if (!(candidate.getPrincipal() instanceof HmacEvidence evidence)) {
            return Mono.error(new BadCredentialsException(
                    "Unsupported authentication credential"));
        }

        return verifier.verify(evidence)
                .switchIfEmpty(Mono.error(new BadCredentialsException(
                        "Invalid HMAC credentials")))
                .map(verified ->
                        UsernamePasswordAuthenticationToken.authenticated(
                                verified.principal(),
                                null, // Do not store secret in Authentication.
                                verified.authorities()));
    }
}
```

The example uses `UsernamePasswordAuthenticationToken` because it clearly illustrates authenticated/unauthenticated state; production systems can define a dedicated `AbstractAuthenticationToken` for HMAC to express types, metadata, and credential-erasure policies cleanly.

A sensible contract for `ReactiveHmacVerifier`: ordinary authentication failures throw `BadCredentialsException` or a subclass of `AuthenticationException`; key/nonce store outages are system failures, not silently turned into "wrong signature." Avoid `onErrorReturn(validPrincipal)` or failing open when the anti-replay store is unavailable.

### 8.1. Anti-Replay Rules Under Concurrency

After signature and timestamp pass, the verifier must mark the nonce as used via an **atomic** operation. With Redis, one approach is `SET key value NX EX ttl` or an equivalent transactional/unique-constraint primitive. A repository API could look like:

```java
public interface ReactiveNonceStore {
    // true if reservation succeeded; false if nonce already exists.
    Mono<Boolean> reserveOnce(
            String credentialId, String nonce, Duration ttl);
}
```

Key scope should use the verified identity/credential rather than a global nonce. TTL must at least cover the replay acceptance window plus clock skew; key rotation strategies must ensure old nonces do not reopen unexpected acceptance windows.

Never use a split `exists()` followed by `put()` flow because two concurrent requests can both see "not present." If the store returns an error, the verifier must fail closed and respond with an appropriate service error (e.g., `503`), avoiding processing requests when anti-replay cannot be guaranteed.

### 8.2. Separating Authentication Errors from Operational Errors

| Scenario | Classification | Recommended HTTP Response |
| --- | --- | --- |
| Missing signature or required header on HMAC route | Unauthenticated | `401` |
| Nonexistent `keyId`, revoked key, or signature mismatch | Authentication failed | `401` with generic message |
| Timestamp outside window or reused nonce | Invalid freshness/replay | Typically `401` per contract |
| Authenticated but missing `orders:create` | Insufficient permission | `403` |
| Body exceeds published limit | Invalid request size | `413` |
| Bad media type/JSON after authentication | Input error at WebFlux handler | `415` / `400` |
| Key store or nonce store disconnected | Operational failure | `503` or appropriate `5xx` |
| Programming bug in converter/filter | Internal error | `5xx`, no authenticated principal created |

Exact error codes and response bodies are part of the API contract; no universal rule forces every API to return identical codes for nonce/timestamp errors. Never disclose key status or expected signatures in public responses.

## 9. Integrated SecurityWebFilterChain Configuration

Complete wiring example connecting the components defined above:

```java
@Configuration
public class ReactiveApiSecurityConfiguration {

    @Bean
    SecurityWebFilterChain apiChain(
            ServerHttpSecurity http,
            ReactiveHmacVerifier verifier) {

        ServerAuthenticationEntryPoint entryPoint = (exchange, ex) ->
                writeProblem(exchange, HttpStatus.UNAUTHORIZED,
                        "Unauthorized", true);

        ServerAccessDeniedHandler deniedHandler = (exchange, ex) ->
                writeProblem(exchange, HttpStatus.FORBIDDEN,
                        "Forbidden", false);

        AuthenticationWebFilter hmacFilter =
                new AuthenticationWebFilter(
                        new HmacReactiveAuthenticationManager(verifier));

        hmacFilter.setServerAuthenticationConverter(
                new HmacServerAuthenticationConverter());
        hmacFilter.setSecurityContextRepository(
                NoOpServerSecurityContextRepository.getInstance());
        hmacFilter.setAuthenticationFailureHandler(
                new ServerAuthenticationEntryPointFailureHandler(entryPoint));

        return http
                .securityMatcher(
                        ServerWebExchangeMatchers.pathMatchers("/api/**"))
                .securityContextRepository(
                        NoOpServerSecurityContextRepository.getInstance())
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
                .exceptionHandling(errors -> errors
                        .authenticationEntryPoint(entryPoint)
                        .accessDeniedHandler(deniedHandler))
                .authorizeExchange(authz -> authz
                        .pathMatchers("/api/health").permitAll()
                        .pathMatchers(HttpMethod.POST, "/api/orders")
                            .hasAuthority("orders:create")
                        .pathMatchers(HttpMethod.GET, "/api/orders/**")
                            .hasAuthority("orders:read")
                        .anyExchange().authenticated())
                .addFilterAt(
                        new SignedBodyBufferingWebFilter(),
                        SecurityWebFiltersOrder.FIRST)
                .addFilterAt(
                        hmacFilter, SecurityWebFiltersOrder.AUTHENTICATION)
                .build();
    }

    private static Mono<Void> writeProblem(
            ServerWebExchange exchange, HttpStatus status,
            String title, boolean challenge) {

        ServerHttpResponse response = exchange.getResponse();
        response.setStatusCode(status);
        response.getHeaders().setContentType(
                MediaType.APPLICATION_PROBLEM_JSON);

        if (challenge) {
            // HMAC is the scheme defined by this API's own contract.
            response.getHeaders().set(
                    HttpHeaders.WWW_AUTHENTICATE,
                    "HMAC realm=\"service-api\"");
        }

        byte[] json = ("{\"type\":\"about:blank\","
                + "\"title\":\"" + title + "\","
                + "\"status\":" + status.value() + "}")
                .getBytes(StandardCharsets.UTF_8);

        return response.writeWith(Mono.just(
                response.bufferFactory().wrap(json)));
    }
}
```

This configuration uses Spring Security WebFlux APIs on Spring Security 6, Spring Framework 6, Java 17+. Imports are omitted. `HmacServerAuthenticationConverter`, `SignedBodyBufferingWebFilter`, `HmacReactiveAuthenticationManager`, and the verifier interface are illustrative components defined in the sections above.

Note the key design considerations:

- `SecurityWebFiltersOrder.FIRST` places the body buffer filter before `AUTHENTICATION`. This ordering serves body-reading flow; when combining multiple filters/chains, test the exact ordering.
- On successful authentication, `AuthenticationWebFilter` uses its success flow to continue the chain, propagating security context in Reactor Context. Manual `contextWrite` or `subscribe()` is unnecessary in typical usage.
- `NoOpServerSecurityContextRepository` avoids saving the security context into `WebSession`. Every HMAC request must prove its credentials independently.
- Public `/api/health` is skipped by the body buffer filter and the converter returns `Mono.empty()`; `permitAll` allows that route to proceed. Every other public route must be evaluated explicitly.
- `csrf(...disable)` suits only stateless APIs using header credentials rather than browser-sent session cookies. Systems with browser logins need separate chains/CSRF protection.
- `ServerAuthenticationEntryPointFailureHandler` translates `AuthenticationException` from the manager/converter into authentication responses. Other errors still require appropriate operational error handling.
- `WWW-Authenticate: HMAC ...` is merely a custom contract scheme example; there is no single universal HMAC challenge across all providers.
- Never register the same authentication filter a second time as a global `WebFilter` if it is already added to the security chain.

**Limitations of this illustrative configuration:** It does not configure browser CORS or streaming endpoints. If CORS is enabled, preflight requests must be handled prior to signature requirements and the body buffer filter must skip matching routes/methods; preflight handling must never become an unauthenticated path for business requests.

## 10. Canonical Requests in a Reactive Environment

Correct HMAC relies on **the exact same byte sequence being signed** by client and server. Using reactive publishers does not alter cryptographic requirements.

An illustrative contract:

```text
UPPERCASE_METHOD + "\n" +
CANONICAL_PATH_AND_QUERY + "\n" +
CANONICAL_SIGNED_HEADERS + "\n" +
BASE64(SHA256(EXACT_BODY_BYTES)) + "\n" +
TIMESTAMP + "\n" +
NONCE
```

This is an application-defined example, not a universal format. Both sides must agree on:

| Component | Decisions Required in the Contract |
| --- | --- |
| Method | How are `GET`/`POST` normalized? |
| URI | Raw path, context path, percent-encoding, query order, duplicate keys |
| Headers | Which header names are signed, case folding, whitespace trimming, duplicate values |
| Body | Raw bytes vs. representation after content decoding, empty body, checksum encoding |
| Timestamp | Epoch seconds vs. ISO-8601, clock skew, UTC timezone |
| Nonce | Entropy, length, lifetime, client/key scope |
| Key ID | Key version, status, rotation overlap and revocation |
| Proxy | Public URL vs. upstream URL used for verification |

Two application-equivalent JSON payloads are not necessarily raw-byte equivalent:

```json
{"amount":1000,"currency":"VND"}
```

```json
{ "currency": "VND", "amount": 1000 }
```

If the contract signs the raw body hash, these two bodies have different digests. You cannot take an object deserialized via `@RequestBody`, re-serialize it, and expect its digest to match what the client sent.

### 10.1. What Do Proxies/Gateways Change?

A client may sign `/v1/orders?id=7`, while the gateway rewrites it to `/internal/orders?id=7`. If the verifier uses `exchange.getRequest().getURI()` after rewriting while the client signed the pre-rewrite path, the signature will not match.

Headers like `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Original-URI` can help reconstruct a public URL, **but may be trusted only when set by a trusted proxy after stripping caller-supplied headers**. Verify the trust boundary at ingress rather than blindly incorporating Internet request headers into the canonical string.

Test vectors should include:

- Percent-encoded URIs (e.g., `%2F`), `+` vs. `%20`, and repeated query keys in differing order.
- Uppercase/lowercase header names, multi-value headers, whitespace, and gateway-added/removed headers.
- Unicode bodies, empty bodies, JSON whitespace, and bodies with `Content-Encoding`.
- Servers behind TLS termination, path-prefix rewriting, and multi-proxy hops.
- Overlapping key rotation, revoked keys, and nonexistent clients/keys.

If a gateway modifies the body, make the signing and verification locations explicit so no unexpected transformation occurs between them.

## 11. Error Handling, Cancellation, and Operational Safety

Reactive authentication introduces additional failure modes tied to publisher lifecycles:

### 11.1. Never Emit an Authenticated Principal on Error

The verifier returns `Mono.error(...)` whenever it cannot prove a request is safe. Never convert I/O failures into `Mono.empty()` and allow a protected route to proceed under an old identity; never return an authenticated `Authentication` merely because a signature header is present.

`Mono.empty()` from a converter means "no authentication attempt"; on HMAC-required routes, treat missing credentials as an explicit error or ensure authorization requires an authenticated principal and returns `401`.

### 11.2. Never Use Blocking I/O on the Event Loop

When the key/nonce store has only a blocking driver, the best option is typically migrating to a reactive client/database driver. If a blocking API call is unavoidable, isolate it on an appropriately managed scheduler (such as `Schedulers.boundedElastic()`) with timeouts, concurrency limits, and explicit monitoring:

```java
Mono<KeyRecord> loadKey(String keyId) {
    return Mono.fromCallable(() -> blockingKeyRepository.load(keyId))
            .subscribeOn(Schedulers.boundedElastic());
}
```

This is a transitional measure for blocking I/O and does not make the repository truly non-blocking. Never offload the entire request indiscriminately or use `parallel()` to solve what reactive I/O can handle natively.

### 11.3. DataBuffer and Cancellation

A reactive pipeline can be cancelled when a client disconnects or times out. Ensure allocated buffers are released properly per Spring WebFlux's contract. After `DataBufferUtils.join`, read data into a byte array and release the composite buffer in `finally` as shown in the example.

Never store pooled-memory `DataBuffer` instances in a global cache or inside a principal. If storing body bytes for testing/debugging, keep them request-scoped and follow retention/PII policies.

### 11.4. Protecting Logs and Responses

A `401` response should use a generic message such as "Unauthorized," revealing neither key ID existence, which key version matched, expected signatures, shared secrets, nor canonical strings containing sensitive bodies. Internal logs can record request ID, minimized client identifier, and reason codes like `signature_mismatch`, `replay_detected`, `key_store_unavailable`.

Security metrics should distinguish invalid credentials, blocked replays, insufficient permissions, and operational outages. Never log raw bodies or full signatures by default.

### 11.5. Retries and Idempotency

A nonce prevents replay for a credential within a time window; it is not an idempotency key. For order-creation requests, retrying after a timeout with the same nonce may be blocked even if the first request succeeded. Retrying with a new nonce can create a second order unless the service enforces idempotency. Both contracts must be designed alongside each other.

## 12. Testing Reactive Authentication with WebTestClient

Use `WebTestClient` against the real application running through `SecurityWebFilterChain` and WebFlux routing. Spring Boot example:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class HmacReactiveAuthenticationIT {

    @Autowired
    WebTestClient client;

    @Test
    void rejectsMissingCredential() {
        client.post().uri("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue("{\"sku\":\"A1\",\"quantity\":1}")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void acceptsSignedBody() {
        byte[] body = """
                {"sku":"A1","quantity":1}
                """.getBytes(StandardCharsets.UTF_8);

        // signedHeaders must compute the signature over the exact body byte[],
        // using the key, fresh timestamp/nonce, and canonical URI of the fixture.
        HttpHeaders headers = signedHeaders(
                "POST", "/api/orders", body, "client-with-orders-create");

        client.post().uri("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .headers(h -> h.addAll(headers))
                .bodyValue(body)
                .exchange()
                .expectStatus().isCreated();
    }
}
```

`signedHeaders` is a helper supplied by the test fixture, not a Spring API. Tests must generate unique nonces or isolate the replay store across runs, and sign **the exact byte array** actually sent.

Minimum test matrix:

| Case | Expected Result |
| --- | --- |
| Missing signature on protected route | `401`; handler/service does not run |
| Unknown/revoked key or wrong signature | `401` without leaking key state |
| Valid HMAC, sufficient authority | `2xx` per endpoint; handler receives exact body |
| Valid HMAC, missing authority | `403`; no side effects created |
| Valid HMAC, wrong tenant/ownership | Rejected per policy, no tenant data leaked |
| Single byte altered in body after signing | `401`, does not reach handler |
| Timestamp outside window | Rejected before handler |
| Replayed nonce on one or multiple instances | Duplicate rejected; concurrent race admits at most one request |
| Key rotation overlap and revocation | Only authorized key versions authenticate |
| Empty body, Unicode, repeated query params, duplicate headers | Outcome matches canonical test vectors |
| Body exceeds `MAX_BODY_BYTES` | `413`; no principal issued |
| Publisher cancelled mid-body read | No pooled buffers remain retained abnormally |
| Key store or nonce store down | Fail closed with appropriate service error response |
| Gateway rewrites path/body/headers | HMAC verifies against published representation |
| Public `/api/health` | Does not require HMAC and reaches handler |
| Multiple security chains | Protected routes match the HMAC chain in proper order |
| Handler/blocking dependencies | Event loop is not blocked uncontrolledly |

Assert that **handlers/services are not invoked** on bad signatures, replays, oversized bodies, or missing permissions. A status code alone does not prove the request was stopped before causing side effects.

### Unit Testing the Verifier and Manager

Separate canonicalization/HMAC verification into deterministic unit tests with test vectors covering:

- Valid HMAC-SHA256 signatures, single-byte signature mutations, and invalid signature encodings.
- Timestamps right at window boundaries, clock skew, and duplicated nonces after a first request succeeds in reserving.
- Two concurrent requests entering `reserveOnce` and dependency failures.
- Clients from another tenant having valid HMAC yet never receiving invalid authorities/ownership.

Use `StepVerifier` to inspect `Mono`/`Flux` outcomes and confirm error paths emit the expected `onError` signals without unexpectedly turning into success or empty signals. Never use `block()` in production merely for convenience reading publisher results.

## 13. Common Mistakes

1. **Using Servlet filters in WebFlux.** `OncePerRequestFilter`/`HttpServletRequestWrapper` are not native WebFlux HTTP APIs.
2. **Treating `Mono.empty()` from a converter as "authentication succeeded."** Empty only means no attempt; protected routes still require an identity.
3. **Storing principals in `ThreadLocal`.** Reactive chains switch threads; use Spring Security-managed Reactor Context.
4. **Calling `block()` or manual `subscribe()` inside a verifier.** Stalls the event loop, drops error propagation, and creates side effects detached from the request lifecycle.
5. **Reading `Flux<DataBuffer>` without replaying the body.** The handler may receive an empty body or an unreadable publisher.
6. **Buffering bodies unboundedly or forgetting to release `DataBuffer`s.** Risks memory exhaustion and leaks under high request rates.
7. **Using a client-supplied body hash without recomputing it.** Attackers can swap the body while the signature fails to cover the actual payload.
8. **Letting requests pass when the nonce store fails.** Breaks replay protection guarantees; always fail closed.
9. **Confusing valid HMAC with sufficient permissions.** Authorities and tenants must still be verified against server-side policy.
10. **Testing only over loopback and skipping gateways.** URI rewriting, forwarding headers, and body transformations can break canonical requests.
11. **Returning raw key/signature errors to clients.** Leaks sensitive information; return generic responses and log internally as appropriate.
12. **Ignoring CORS preflight or public routes in the filter.** Use explicit matchers rather than blindly requiring HMAC on every HTTP request.

## 14. Hands-On Exercise: End-to-End Reactive HMAC API

Build a `POST /api/orders` API using WebFlux and Spring Security. The signing contract covers method, raw path/query, `Content-Type`, raw-body SHA-256, timestamp, and nonce; header `X-Key-Id` selects a valid key version. The API requires authority `orders:create`, and the order's tenant must match the server-side principal.

Follow this order:

1. Write a canonicalizer with test vectors covering URI, headers, raw JSON bytes, and encoding.
2. Write `ReactiveHmacVerifier` using reactive key and nonce stores to verify HMAC and atomically reserve nonces.
3. Write a body-buffering `WebFilter` using `DataBufferUtils.join(..., maxByteCount)`, release, and `ServerHttpRequestDecorator` to replay the body.
4. Create `ServerAuthenticationConverter` to extract credentials and `ReactiveAuthenticationManager` to produce an authenticated `Authentication`.
5. Configure `AuthenticationWebFilter`, `SecurityWebFilterChain`, `401` entry point, `403` denied handler, and public routes.
6. Build the controller accepting `Mono<@Valid ...>` or an appropriate DTO, executing business logic through a reactive service while checking tenant and idempotency.
7. Use `WebTestClient` to test success/failure, replay, key rotation, body bytes, proxy path rewrites, and dependency errors; assert rejected requests never run the handler.
8. Observe metrics and evaluate memory under concurrent requests, avoiding logging secrets/bodies and testing cancellation.

**Completion criteria:** Every protected request reaches the WebFlux handler only after HMAC/canonical request, timestamp, nonce, and key are verified; downstream receives the exact signed body bytes; identity propagates through Reactor Context; authorization can still return `403`; and the authentication flow never blocks the event loop or skips checks when dependencies fail. This forms the foundation for secure reactive authentication in Spring WebFlux.
