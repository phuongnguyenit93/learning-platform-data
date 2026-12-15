# ServerWebExchange

**ServerWebExchange** is the central access point to the **HTTP request, HTTP response, and data associated with a single HTTP exchange** in Spring WebFlux. For an API protected by **HMAC request authentication**, understanding `ServerWebExchange` properly determines whether the verifier re-signs the exact method, URI, signed headers, and raw body bytes **that the client actually sent**, and whether the request proceeds to the handler following the **non-blocking/reactive** model.

This lesson belongs to the **Spring WebFlux integration** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module covers designing HTTP request authentication using HMAC with a shared secret and a canonical request consisting of method, URI, headers, or body per the signing contract; learners practice verifying signatures, preventing replays with timestamps/nonces, managing key rotation, testing proxies/gateways, and separating authentication from authorization.

> **Core Principle:** `ServerWebExchange` provides the **in-flight request/response**, and does not by itself prove an HTTP header or tenant ID is trustworthy. An HMAC verifier must build the canonical request from a **trusted representation of the HTTP request**, look up the right secret by key ID, compare the full MAC, verify timestamp/nonce, and only then create an authenticated identity. When reading the request body's `Flux<DataBuffer>`, never block the event loop, never call `subscribe()` manually, and never let downstream consumers receive an empty body or bytes different from the signed bytes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `ServerWebExchange`, `ServerHttpRequest`, `ServerHttpResponse`, and `WebFilterChain`.
2. Distinguish the WebFlux reactive HTTP stack from Servlet `HttpServletRequest`/`OncePerRequestFilter`.
3. Read method, URI/raw path/query, headers, cookies, and HTTP request body accurately from the exchange.
4. Explain how `getAttributes()`, `getPrincipal()`, `getSession()`, and `mutate()` behave in the request pipeline.
5. Identify the **trusted signing boundary** when HMAC sits behind a reverse proxy/gateway.
6. Design request-body buffering/decorating in WebFlux with size limits, `DataBufferUtils`, and body replay.
7. Use `Mono.defer`, `flatMap`, `Flux.defer`, and `ServerHttpRequestDecorator` without breaking reactive backpressure/lifecycle.
8. Choose `SecurityWebFilterChain`, `AuthenticationWebFilter`, `ServerAuthenticationConverter`, and `ReactiveAuthenticationManager` appropriately.
9. Bind key ID, signed headers, timestamp, nonce, audience, and body digest into the canonical request.
10. Test double-read bodies, duplicate headers, revoked keys, replay store outages, tenant authorization, and gateway rewrites.

## 2. What Is ServerWebExchange?

In Spring WebFlux, an HTTP request flows through an asynchronous/reactive pipeline:

~~~mermaid
flowchart TD
    C[HMAC HTTP client] --> G[Reverse proxy or gateway]
    G --> R[Reactive server adapter]
    R --> E[ServerWebExchange]
    E --> F[WebFilter chain]
    F --> S[Spring Security SecurityWebFilterChain]
    S --> A[HMAC authentication]
    A --> Z[Authorization]
    Z --> H[WebFlux HandlerMapping and handler]
    H --> B[Business service]
    B --> P[ServerHttpResponse]
~~~

Components:

| Component | Role |
| --- | --- |
| `ServerWebExchange` | Encapsulates the request/response and metadata of the current HTTP exchange |
| `ServerHttpRequest` | Method, URI, path, query, headers, cookies, body `Flux<DataBuffer>` |
| `ServerHttpResponse` | Status, headers, cookies, response buffers, commit/write API |
| `WebFilter` | Reactive middleware receiving exchange and chain, returning `Mono<Void>` |
| `WebFilterChain` | Invokes the next filter/handler via `filter(exchange)` |
| `SecurityWebFilterChain` | Spring Security reactive filters for matching requests |
| `AuthenticationWebFilter` | Reactive authentication adapter using a matcher and converter |
| `ServerAuthenticationConverter` | Creates an unverified authentication request from the exchange |
| `ReactiveAuthenticationManager` | Verifies credentials and produces an authenticated result |
| `ReactiveSecurityContextHolder` | Security context backed by Reactor Context, not ThreadLocal by default |
| `DataBuffer` | Unit of bytes in the body stream; carries ownership/release semantics |

**Note:** `ServerWebExchange` itself is not an authentication mechanism. It merely gives layers access to representations of the HTTP request/response. A caller can send a forged `X-Key-Id` or `X-Tenant-Id`; they still appear in `exchange.getRequest().getHeaders()` even though they are untrusted.

### 2.1. Servlet and WebFlux Do Not Share a Filter API

| Spring MVC/Servlet | Spring WebFlux/Reactive |
| --- | --- |
| `HttpServletRequest` | `ServerHttpRequest` |
| `HttpServletResponse` | `ServerHttpResponse` |
| `FilterChain#doFilter` | `WebFilterChain#filter` |
| `OncePerRequestFilter` | `WebFilter` / reactive security filters |
| `InputStream` or `Reader` | `Flux<DataBuffer>` |
| `SecurityContextHolder` typically thread-bound | `ReactiveSecurityContextHolder` using Reactor Context |
| Blocking APIs appear easily | Event loop requires end-to-end non-blocking |

Do not use `OncePerRequestFilter` in a pure WebFlux runtime to authenticate HMAC. Other Servlet examples must be converted to the reactive/`ServerWebExchange` model rather than copying `doFilterInternal` verbatim.

## 3. Core Capabilities of ServerWebExchange

A `ServerWebExchange` typically provides access to:

~~~java
import java.net.URI;
import java.security.Principal;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class ExchangeBasicsV1 {
    public Mono<Void> inspect(ServerWebExchange exchange) {
        var request = exchange.getRequest();
        var response = exchange.getResponse();

        String requestId = request.getId();
        URI uri = request.getURI();
        String method = request.getMethod().name();
        String rawPath = uri.getRawPath();
        String rawQuery = uri.getRawQuery();
        String signature = request.getHeaders()
                .getFirst("X-Signature");

        // All information above is unauthenticated HTTP data.
        // Do not log signature, body, or secret in production.
        exchange.getAttributes().put(
                "hmac.demo.requestId", requestId);

        return exchange.getPrincipal()
                .cast(Principal.class)
                .doOnNext(principal -> {
                    // Principal is trustworthy only after an authenticated filter
                    // and proper security context integration.
                })
                .then();
    }
}
~~~

This snippet illustrates API access. `getPrincipal()` returns `Mono<Principal>`, which may emit no value when a request is unauthenticated; never assume a principal exists merely because an ID header is present.

### 3.1. getRequest() — HTTP Data to Be Signed

`exchange.getRequest()` provides:

- `getMethod()`: HTTP method (`GET`, `POST`, etc.).
- `getURI()`: URI in the representation seen by the server adapter.
- `getPath()`: request path represented by WebFlux via `RequestPath`; exercise caution with decoded/path segments.
- `getHeaders()`: HTTP fields, which may contain multiple values under the same name.
- `getQueryParams()`: parsed multi-value parameters, potentially decoded/normalized.
- `getCookies()`: parsed cookies, generally not used as the source of an HMAC principal.
- `getBody()`: `Flux<DataBuffer>`, not a pre-populated `byte[]`.
- `getId()`: request identifier useful for tracing; do **not** use it as the client's signed nonce.

### 3.2. getResponse() — Status and Completing the Response

`exchange.getResponse()` allows setting status/headers and writing a reactive body. On an authentication failure, you can do:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public Mono<Void> unauthorized(ServerWebExchange exchange) {
    var response = exchange.getResponse();
    if (!response.isCommitted()) {
        response.setStatusCode(HttpStatus.UNAUTHORIZED);
    }
    return response.setComplete();
}
~~~

Once the response is committed, you cannot assume status or headers can still be changed. Reactive errors in `Mono` must be handled with operators/exception handling in the right place; do not call `response.setComplete().subscribe()` inside a filter and then continue the chain.

### 3.3. getAttributes() — Internal Exchange Metadata

~~~java
exchange.getAttributes().put("hmac.v1.signedBoundary", "edge");
Object value = exchange.getAttribute("hmac.v1.signedBoundary");
~~~

Attributes share **server-side request metadata** across filters/handlers. They are not automatically authenticated truth: another module could overwrite them, or a developer might accidentally copy client-supplied headers into attributes and treat them as trusted. Use namespaced keys, restrict who writes to them, and store verified data only with clear provenance.

Attributes also **do not replace** the Reactor security context and must not be used to store long-lived secrets.

### 3.4. getPrincipal() and Authentication Context

After reactive Spring Security authenticates, `exchange.getPrincipal()` can provide the corresponding principal depending on the integration. In reactive business flows, use `ReactiveSecurityContextHolder.getContext()` or Spring Security method/controller integration rather than relying on `SecurityContextHolder.getContext()` of an arbitrary worker thread.

### 3.5. getSession(), formData, and multipartData

`getSession()` returns `Mono<WebSession>`; per-request HMAC APIs typically target **stateless auth** and should not automatically create a session from a successful HMAC to bypass signature verification on later requests.

`getFormData()` and `getMultipartData()` may **read/parse the request body**, depending on codec and content type. If the HMAC contract signs **raw body bytes**, do not call them before deciding how to capture and verify the raw stream. Parsed body objects do not guarantee a byte-for-byte match with the signer's input.

## 4. A Basic WebFilter: Receiving Exchange and Returning Mono<Void>

~~~java
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class ExchangeObservationFilterV1
        implements WebFilter {

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        // Do not block and do not manually subscribe.
        return Mono.defer(() -> {
            exchange.getAttributes().put(
                    "hmac.v1.observe.method",
                    exchange.getRequest().getMethod().name());

            return chain.filter(exchange);
        });
    }
}
~~~

A `WebFilter` returns `Mono<Void>` describing asynchronous work. Only when the framework subscribes does the pipeline actually execute. Do not do:

~~~java
// WRONG: subscribing outside the framework creates an independent, unawaited flow.
verifier.verify(exchange).subscribe();
return chain.filter(exchange);
~~~

This mistake can allow the handler to execute before authentication finishes, prevent verifier errors from blocking business logic, lose context, and cause nonce races.

### 4.1. Proper Chaining

A filter must block the request when verification fails and invoke `chain.filter(exchange)` **only after** a valid result:

~~~java
return verifier.verify(exchange)
        .flatMap(result -> {
            if (!result.accepted()) {
                return reject(exchange);
            }
            return chain.filter(exchange);
        });
~~~

If `verifier.verify` returns `Mono.empty()`, the code above **does not call the chain**; that might be a fail-closed policy or a bug that hangs the response. You must explicitly define how empty/error signals are handled and never continue the request by default. `chain.filter` must be invoked at most once per policy.

## 5. Raw URI, Parsed Path, and the Canonical Request Contract

An HTTP request might look like:

~~~http
POST /v1/tenants/tenant-A/orders?sort=a%2Fb&sort=a%2fb HTTP/1.1
Host: orders.example.test
X-Key-Id: client-a-k3
X-Timestamp: 1800000030
X-Nonce: 0123456789abcdef0123456789abcdef
X-Signature: <43-char-base64url-hmac-sha256>
Content-Type: application/json

{"orderId":"O42"}
~~~

Different sources:

~~~java
var request = exchange.getRequest();

String rawPath = request.getURI().getRawPath();
String rawQuery = request.getURI().getRawQuery();

var decodedPathRepresentation = request.getPath();
var queryParamMap = request.getQueryParams();
~~~

`rawQuery` can differ from a representation reconstructed from `getQueryParams()` due to decoding, duplicate names, ordering, or percent-hex casing. If the protocol specifies **signing the raw request-target query**, the verifier must not arbitrarily sort parsed query params or use `toString()` on a multi-value map.

### 5.1. Raw Does Not Mean Original Internet Wire Bytes

`getURI().getRawPath()` is the raw/encoded path **according to the URI at the WebFlux server adapter**, but a gateway may have already rewritten, normalized, percent-decoded, or stripped a prefix before the backend sees it. An `X-Original-URI` field from the Internet is untrusted.

Establish the signing boundary:
- Verify at the gateway before rewriting, then pass an integrity-protected authenticated assertion/context to the backend.
- Or sign a public, versioned representation that the backend reconstructs from **trusted gateway metadata**.
- Or preserve the exact signed semantics end-to-end if the actual topology supports it.

### 5.2. Sign What You Execute

If the verifier signs `/v1/tenants/tenant-A/orders` but the router/handler executes against tenant B due to a parser/proxy mismatch, a cross-tenant bypass can occur. The tenant in the signed path and headers/body (if any) must be checked and bound to the actual **trusted target resource**.

Do not implement a "compatibility fallback" by trying multiple path/query canonical forms until the MAC matches. You need a versioned contract, strict rejection rules, and independent test fixtures.

### 5.3. HTTP/1.1, HTTP/2, and Host/:authority

Host/authority can change across a gateway or during HTTP/2 conversion. If the host is signed, the contract must precisely define trusted authority, proxy mapping, and port normalization. Never let a caller supply `X-Forwarded-Host` and treat it as the signature authority source unless the gateway strips/overwrites it and protects the internal channel.

## 6. Header Parsing: Multi-Value and HTTP Field Ambiguity

Using:

~~~java
var headers = exchange.getRequest().getHeaders();
String keyId = headers.getFirst("X-Key-Id");
~~~

is **insufficient** for a security protocol if a header appears twice:

~~~http
X-Key-Id: client-a-k3
x-key-id: client-b-k1
~~~

HTTP field names are **case-insensitive**. `getFirst` hides the presence of multiple values. If a proxy has already merged or dropped duplicates, the backend cannot recover the raw wire evidence; duplicates must be rejected at a trusted ingress.

### 6.1. Strict Parser at the WebFlux Boundary

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.BadCredentialsException;

public final class StrictSignedHeaderV1 {
    private StrictSignedHeaderV1() {}

    public static String single(HttpHeaders headers, String name) {
        var values = headers.get(name);
        if (values == null || values.size() != 1) {
            throw new BadCredentialsException(
                    "Invalid signed request metadata");
        }

        String value = values.get(0);
        if (value == null || value.isEmpty()
                || value.length() > 256
                || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new BadCredentialsException(
                    "Invalid signed request metadata");
        }
        return value;
    }
}
~~~

This helper is only **one layer** of strict parsing. You must also validate individual grammars for key ID, timestamp, nonce, and tag, as well as rules for comma-combined field values. The ingress layer must reject duplicate/framing ambiguities that the WebFlux adapter can no longer observe.

### 6.2. Key ID Is a Selector, Not a Principal

A client-supplied `X-Key-Id` is **untrusted input**. The server must look up the **exact key ID** in a trusted registry to retrieve secret/algorithm/audience/status/principal. Only after the full HMAC tag matches and timestamp/nonce pass policy should an authenticated principal be created. Never construct a `SecurityContext` by parsing `client-a-k3` into a tenant or role.

### 6.3. Mandatory Signed Headers

An HMAC-HTTP-V1 contract should sign `key-id`, `timestamp`, `nonce`, audience, and the relevant `content-type`/body digest; never allow a caller to omit required fields from a signed-headers list and still pass verification just because other fields match. If a signed-header list exists, validate an allowlist/mandatory set and canonical order per version.

## 7. Request Body in WebFlux Is Flux<DataBuffer>

Unlike a Servlet `InputStream`, WebFlux represents the body as a **`Flux<DataBuffer>`**. It can emit buffers over time and is subject to **backpressure**. Key consequences:

- The entire body is not automatically available at the moment `WebFilter#filter` is invoked.
- A publisher may be subscribable **only once** depending on the HTTP transport; never assume you can re-read `getBody()` from the network.
- `DataBuffer` may be backed by **pooled reference-counted memory** (e.g., Netty), requiring proper ownership release if buffers are held outside the standard flow.
- `DataBufferUtils.join` can aggregate a bounded body, **trading streaming for buffering**.
- Arbitrary `collectList()`/`reduce`/`block()`/`subscribe()` inside a filter can cause memory leaks, block the event loop, or break authentication ordering.
- A request body read by authentication middleware must be **accurately re-supplied** to downstream if the controller still needs to read it.

### 7.1. Wrong: Reading the Body in a Separate Subscription

~~~java
// WRONG: discards the result and creates an independent subscription outside the request pipeline.
exchange.getRequest().getBody()
        .doOnNext(buffer -> {
            // update digest...
        })
        .subscribe();

return chain.filter(exchange);
~~~

Because `subscribe()` starts a separate flow, the verifier might still be reading the body while the controller runs; errors do not propagate to the chain, and the request stream can suffer contention or premature consumption. Use **composition**: data must flow through a single returned `Mono/Flux`, and the chain is invoked only after authentication completes.

### 7.2. Wrong: Blocking the Netty Event Loop

~~~java
// WRONG in reactive request processing:
byte[] body = bodyMono.block();
return chain.filter(exchange);
~~~

Calling `block()` on a reactive event loop causes stalls, may throw exceptions, and degrades throughput/latency. If key registry, nonce store, or KMS queries are blocking, do not call JDBC or a synchronous Redis SDK directly on the Netty event loop. Prefer non-blocking clients; if unavoidable, offload blocking work in a controlled manner to a bounded worker scheduler and monitor capacity.

### 7.3. Wrong: Joining the Body Without Maximum Bytes

~~~java
// Do not use the unbounded overload for untrusted requests:
return DataBufferUtils.join(exchange.getRequest().getBody())
        .flatMap(joined -> { /* ... */ });
~~~

An attacker sending a large body can cause severe memory pressure. Enforce a maximum request body size at both the gateway and the application. The educational example uses **64 KiB** for signed JSON. For streaming uploads, choose a different signing contract rather than buffering gigabytes in a filter.

### 7.4. DataBuffer Ownership

If `DataBufferUtils.join` provides a joined buffer to your code, read and **release** it after copying the bytes unless you transfer ownership downstream. Do not hold a pooled `DataBuffer` across async operations without proper retain/release; do not reuse a `DataBuffer` that has already been read and has an altered read index.

With `Flux.defer` creating a **new DataBuffer for every downstream subscription** from copied bytes, each consumer reads a fresh wrapper. Do not release the downstream buffer inside the authentication layer once handed to the HTTP framework; the pipeline consumer manages the lifecycle of the newly created buffer.

## 8. ServerHttpRequestDecorator and exchange.mutate()

An important extension point is:

~~~java
var decoratedRequest = new ServerHttpRequestDecorator(exchange.getRequest()) {
    @Override
    public Flux<DataBuffer> getBody() {
        return Flux.defer(() -> {
            DataBuffer buffer = exchange.getResponse()
                    .bufferFactory().wrap(cachedBytes.clone());
            return Flux.just(buffer);
        });
    }
};

ServerWebExchange decoratedExchange = exchange.mutate()
        .request(decoratedRequest)
        .build();

return chain.filter(decoratedExchange);
~~~

Here:

1. `ServerHttpRequestDecorator` delegates most operations to the original request, overriding only the body.
2. `exchange.mutate().request(decoratedRequest).build()` creates an exchange view with the request replaced per contract; it does not alter bytes on the wire.
3. `Flux.defer` creates fresh buffers when a downstream subscriber actually reads the body.
4. `cachedBytes` must come from a **bounded raw-body capture**, not from a caller-declared digest header.
5. Bytes are cloned per subscription so consumers cannot accidentally mutate a shared backing array. This costs memory, which is acceptable for small bounded payloads.

Do not let the controller read the original request after authentication has drained the body: it may see an empty stream. Likewise, do not use an exchange decorator to **arbitrarily alter signed paths/headers**, causing the verifier and router to process two different representations.

### 8.1. Use Mutate to Replace Request/Response Only When Needed

`ServerWebExchange.mutate()` can replace the request, response, or principal via its API. However, **never use `mutate().principal(...)` as a shortcut for self-assigned authentication** based on `X-Client-Id`. The security principal must originate from the Spring Security reactive authentication mechanism, with proper context propagation and authorization.

### 8.2. Attributes Are Not the Place to Store Raw Shared Secrets

You may store an internal fingerprint or correlation ID in exchange attributes for metrics. However, storing raw HMAC secrets, raw sensitive bodies, or full replayable requests in attributes extends data lifetime and increases logging exposure risk. If caching in RAM, bound size/lifetime, never hold request state on singleton services, and avoid leaks across exchanges.

## 9. Java 17 Example: Bounded Body Replay WebFilter

The snippet below demonstrates **how to capture the body and pass those exact bytes to `AuthenticationWebFilter` and the controller**. It is a body-boundary adapter; it **does not** decide whether HMAC is valid and **does not** create a principal.

The example targets Spring WebFlux/Spring Security reactive (Spring 6-style APIs). Imports such as `jakarta.servlet`/`HttpServletRequest` do not appear anywhere.

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class BoundedSignedBodyReplayWebFilter
        implements WebFilter {

    private static final int MAX_BODY_BYTES = 64 * 1024;

    private final ServerWebExchangeMatcher signedApiMatcher =
            new PathPatternParserServerWebExchangeMatcher(
                    "/signed-api/**");

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        return signedApiMatcher.matches(exchange)
                .flatMap(match -> {
                    if (!match.isMatch()) {
                        return chain.filter(exchange);
                    }
                    return captureAndReplay(exchange, chain);
                });
    }

    private Mono<Void> captureAndReplay(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        return Mono.defer(() ->
                DataBufferUtils.join(
                        exchange.getRequest().getBody(),
                        MAX_BODY_BYTES)
                    .switchIfEmpty(Mono.fromSupplier(() ->
                            exchange.getResponse()
                                    .bufferFactory()
                                    .wrap(new byte[0])))
                    .flatMap(joined -> {
                        final byte[] bytes;
                        try {
                            bytes = new byte[
                                    joined.readableByteCount()];
                            joined.read(bytes);
                        } finally {
                            // Joined buffer was consumed by this filter.
                            DataBufferUtils.release(joined);
                        }

                        var decoratedRequest =
                                new ServerHttpRequestDecorator(
                                        exchange.getRequest()) {
                            @Override
                            public Flux<DataBuffer> getBody() {
                                return Flux.defer(() ->
                                        Flux.just(
                                            exchange.getResponse()
                                                .bufferFactory()
                                                .wrap(bytes.clone())));
                            }
                        };

                        var decoratedExchange = exchange.mutate()
                                .request(decoratedRequest)
                                .build();

                        return chain.filter(decoratedExchange);
                    })
                    .onErrorMap(
                        DataBufferLimitException.class,
                        ex -> new ResponseStatusException(
                                HttpStatus.PAYLOAD_TOO_LARGE,
                                "Signed request body too large")));
    }
}
~~~

### 9.1. Why Use Mono.defer?

`Mono.defer` ensures reading/subscribing to the body is bound to the subscription of the **request processing flow**, avoiding eager side effects outside the pipeline. `DataBufferUtils.join` consumes the body once, copies bytes into an array, releases the joined buffer, and creates a decorator passed down the chain.

### 9.2. What Happens with an Empty Body?

For a completely empty stream, `join` may complete without emitting a `DataBuffer`. `switchIfEmpty` supplies an empty buffer so downstream still has a consistent representation. The signature of an empty body is the SHA-256 of **zero bytes**; never turn it into JSON braces, a null string, or a newline.

### 9.3. Why Is MAX_BODY_BYTES 64 KiB?

This is only a **demo limit** suited to small signed JSON payloads. Production chooses thresholds per endpoint, enforces limits at the gateway, WebFlux body codecs, and application, and pairs them with metrics and memory budgeting. Reading the entire payload to authenticate is a **pre-authentication** cost, so it remains vulnerable to DoS without concurrency/rate limits.

### 9.4. Error/Cancel/Release

`DataBufferUtils.join` handles releasing accumulated buffers on upstream error/cancel; our code releases the joined buffer once received and copied. Other error operators, custom decorators/Netty pipelines, and multipart/streaming paths require corresponding review. Never call `release` twice, never hold a reference to `joined` after release, and test cancellation and size limits via integration tests.

### 9.5. An Important Limitation of Body Replay

This is a **bounded in-memory buffering example**, not general-purpose production-ready middleware. It does not support large uploads/streaming, does not normalize `Content-Encoding`, and does not by itself prove handling of concurrent multiple subscriptions, form-data/multipart decoding, or client disconnects. Production must evaluate body lifetime, backpressure, memory pressure, and chain ordering on the real runtime.

### 9.6. Placing Before Authentication When Needed

If Spring Security's `AuthenticationWebFilter` must read the body to compute the signature, `BoundedSignedBodyReplayWebFilter` must run **before security authentication** and **only on the exact signed API routes**. `WebFilter` ordering configuration must be verified via integration tests; never assume an arbitrary `@Order` always works across all `WebFilterChainProxy` configurations.

If another middleware consumes the body before the adapter, capture will see empty or wrong bytes; you must define the body owner and trust boundary. Depending on deployment, you can integrate capture directly into a specialized authentication `WebFilter` instead of a separate preceding filter.

## 10. Reactive Spring Security Integration and Exchange Placement

With WebFlux, the standard authentication APIs are **`AuthenticationWebFilter`**, `ServerAuthenticationConverter`, and `ReactiveAuthenticationManager`. A `SecurityWebFilterChain` is configured via `ServerHttpSecurity` and ordered via `SecurityWebFiltersOrder`.

~~~mermaid
flowchart TD
    A[ServerWebExchange] --> B[Body replay adapter if required]
    B --> C[Spring Security WebFilterChainProxy]
    C --> D[AuthenticationWebFilter]
    D --> E[ServerAuthenticationConverter]
    E --> F[Unauthenticated Authentication]
    F --> G[ReactiveAuthenticationManager]
    G --> H[HMAC canonicalizer and credential verifier]
    H --> I[Timestamp plus atomic nonce policy]
    I --> J[Authenticated Authentication]
    J --> K[Reactive Security Context]
    K --> L[AuthorizationWebFilter]
    L --> M[Handler and business policy]
~~~

### 10.1. A Converter Does Not Create an Authenticated Principal

`ServerAuthenticationConverter.convert(exchange)` extracts metadata/body and creates an **unauthenticated Authentication**. Only after `ReactiveAuthenticationManager.authenticate(...)` returns a valid result is there a trusted principal.

When a converter returns `Mono.empty()`, `AuthenticationWebFilter` may treat it as **no authentication attempt** and pass through depending on configuration. Consequently, for **HMAC-required** endpoints, matchers and authorization rules must guarantee that requests missing HMAC are **never treated as permitted anonymous access**. You can have the converter throw `BadCredentialsException` when fields are missing on HMAC-only routes.

### 10.2. SecurityWebFilterChain Is Unlike Servlet SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.AuthenticationWebFilter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain signedApiSecurityChain(
        ServerHttpSecurity http,
        AuthenticationWebFilter hmacAuthenticationWebFilter) {

    return http
            .securityMatcher(new PathPatternParserServerWebExchangeMatcher(
                    "/signed-api/**"))
            .authorizeExchange(exchanges -> exchanges
                    .anyExchange().authenticated())
            // Disable CSRF only on stateless APIs that do not use
            // browser cookie/session credentials per the threat model.
            .csrf(csrf -> csrf.disable())
            .addFilterAt(
                    hmacAuthenticationWebFilter,
                    SecurityWebFiltersOrder.AUTHENTICATION)
            .build();
}
~~~

The snippet above requires the `PathPatternParserServerWebExchangeMatcher`/imports, an `AuthenticationWebFilter` configured with converter, manager, matcher, and handlers, plus another chain to handle remaining routes. If a higher-priority catch-all security chain matches first, signed routes may be handled incorrectly.

### 10.3. AuthenticationWebFilter Has Its Own Lifecycle

The framework filter manages success/failure handlers, authentication context, and chain invocation. Writing a large custom `WebFilter` to populate `ReactiveSecurityContextHolder` without understanding the lifecycle can lead to:

- Principal missing during authorization.
- A publisher being subscribed to twice.
- Authentication errors swallowed into `Mono.empty()`.
- Context overwritten or leaked across concurrent requests.
- Nonce claimed multiple times when the filter runs more than once.

Prefer the framework filter + converter/manager when it satisfies body/canonicalization requirements; use a custom `WebFilter` only when a specialized HTTP signing boundary makes it necessary.

## 11. Reactive Context, Attributes, and Principal Provenance

### 11.1. Never Use a Global Mutable Principal

~~~java
// WRONG: requests A and B can run concurrently.
static String currentClientId;
static String currentTenantId;
~~~

In a reactive stack, many requests share a few threads. A `ThreadLocal`-based principal fails when Reactor switches schedulers; use Spring Security's reactive context or explicit typed request-scoped data with clear provenance.

### 11.2. ReactiveSecurityContextHolder in a Handler

~~~java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public Mono<String> currentPrincipalName() {
    return ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication())
            .filter(auth -> auth != null && auth.isAuthenticated())
            .map(auth -> auth.getName());
}
~~~

`Authentication` must come from a trusted provider/verifier. Never set the context from `X-Key-Id` or `X-Role`. If there is no `Authentication`, the publisher above may be empty; handlers need a policy when unauthenticated.

### 11.3. Attributes Do Not Replace SecurityContext

`exchange.getAttributes()` allows storing local metadata for an HTTP exchange, such as canonical version or trace ID written by a server filter. However, `AUTHENTICATED_CLIENT` must only be set from a trusted verifier result, never copied from a client header. Spring Security `Authentication` and `ReactiveSecurityContextHolder` remain the integration point for authorization and method security.

## 12. HMAC-HTTP-V1: Canonical Request from ServerWebExchange

To give the following Java snippets a deterministic contract, we use the **illustrative protocol HMAC-HTTP-V1** (not an RFC authentication scheme):

~~~http
POST /signed-api/orders?dryRun=false HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 0123456789abcdef0123456789abcdef
X-Signature: <43-character-base64url-hmac-sha256>

{"orderId":"O42"}
~~~

Canonical bytes:

~~~text
HMAC-HTTP-V1
POST
/signed-api/orders
dryRun=false
audience:orders-api
content-type:application/json
key-id:partner-a-k3
timestamp:1800000030
nonce:0123456789abcdef0123456789abcdef
body-sha256:<lowercase-hex-of-SHA256-raw-body>
~~~

Rules:

- Join 10 lines with LF, encode as UTF-8, and **no trailing LF**.
- Method is `POST`; path is literally `/signed-api/orders`; query is literally `dryRun=false` (the demo supports only one route/shape).
- Fixed audience `orders-api`, which must be checked against credential policy and the actual routed service.
- `Content-Type` has exactly one value `application/json` (demo contract).
- Key ID, timestamp, and nonce are strictly parsed and **all included in the signed bytes**.
- Body digest is computed server-side from the **captured raw body bytes**; never trust a body hash header sent by the caller.
- Expected tag is 32-byte HMAC-SHA256; presented tag is 43-character unpadded Base64URL.
- The signature header is the output tag and **is not included in the HMAC input**.
- Unsupported encodings/headers, duplicate query parameters, and path aliases are rejected; production needs a richer canonicalization version if it intends to support them.

### 12.1. Why Does Canonicalization Need to Know About ServerWebExchange?

`ServerWebExchange` exposes method/URI/headers/body at the exact stage the request is received. Signer and verifier must agree on:
- URI before or after gateway rewrite?
- Raw query or parsed query params?
- Header name/value normalization?
- Request body hashed before or after decompression?
- Which parts are allowed to be unsigned?

If a backend HMAC verifier inspects a `ServerWebExchange` that was previously mutated, the signed fields must come from a **trusted representation** matching what the business handler executes. Never let an external `X-Canonical-Request` header dictate the canonical bytes.

### 12.2. Java 17 Canonicalizer

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.regex.Pattern;
import org.springframework.http.HttpMethod;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.security.authentication.BadCredentialsException;

public final class ExchangeCanonicalizerV1 {
    private static final Pattern KEY =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");

    private ExchangeCanonicalizerV1() {}

    public static byte[] bytes(
            ServerWebExchange exchange,
            String keyId, long timestamp, String nonce,
            byte[] rawBody) throws NoSuchAlgorithmException {

        var request = exchange.getRequest();

        if (request.getMethod() != HttpMethod.POST
                || !"/signed-api/orders".equals(
                        request.getURI().getRawPath())
                || !"dryRun=false".equals(
                        request.getURI().getRawQuery())
                || keyId == null || !KEY.matcher(keyId).matches()
                || nonce == null || !NONCE.matcher(nonce).matches()
                || timestamp < 0L
                || rawBody == null || rawBody.length > 65536) {
            throw new BadCredentialsException(
                    "Outside HMAC-HTTP-V1 contract");
        }

        String contentType = StrictSignedHeaderV1.single(
                request.getHeaders(), "Content-Type");
        if (!"application/json".equals(contentType)) {
            throw new BadCredentialsException(
                    "Invalid signed Content-Type");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);
        String bodyHex = HexFormat.of().formatHex(digest);

        String canonical = String.join("\n",
                "HMAC-HTTP-V1",
                "POST",
                "/signed-api/orders",
                "dryRun=false",
                "audience:orders-api",
                "content-type:application/json",
                "key-id:" + keyId,
                "timestamp:" + timestamp,
                "nonce:" + nonce,
                "body-sha256:" + bodyHex);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

This code restricts the HTTP shape to avoid claiming it "signs every URI correctly." Never use `getQueryParams().toString()` instead of the raw query, or sign re-serialized JSON. Production requires independent canonical byte fixtures for multi-value queries, percent-encoding, trailing slashes, Unicode, and HTTP/2 gateway semantics.

## 13. Reactive AuthenticationConverter Reading the Replayed Body

`ServerAuthenticationConverter` is responsible for **parsing an HTTP request into an unverified authentication request**, without creating an authenticated principal itself.

### 13.1. Untrusted Input Token

~~~java
import java.util.Collections;
import org.springframework.security.authentication.AbstractAuthenticationToken;

public final class PresentedHmacAuthenticationV1
        extends AbstractAuthenticationToken {

    private final String keyId;
    private final long timestampSeconds;
    private final String nonceHex;
    private final byte[] canonical;
    private final byte[] presentedTag;

    public PresentedHmacAuthenticationV1(
            String keyId, long timestampSeconds, String nonceHex,
            byte[] canonical, byte[] presentedTag) {
        super(Collections.emptyList());
        this.keyId = keyId;
        this.timestampSeconds = timestampSeconds;
        this.nonceHex = nonceHex;
        this.canonical = canonical.clone();
        this.presentedTag = presentedTag.clone();
        setAuthenticated(false);
    }

    public String keyId() { return keyId; }
    public long timestampSeconds() { return timestampSeconds; }
    public String nonceHex() { return nonceHex; }
    public byte[] canonicalBytes() { return canonical.clone(); }

    @Override
    public Object getPrincipal() {
        // UNTRUSTED selector; not an authenticated identity.
        return keyId;
    }

    @Override
    public Object getCredentials() {
        return presentedTag.clone();
    }
}
~~~

**Warning:** `getPrincipal()` on an unauthenticated token is only an input selector. Do not put it into the application `SecurityContext` or use the key ID to grant roles. The token holds the presented tag; avoid logging/`toString` and scrub sensitive data per the appropriate lifecycle in real deployments.

### 13.2. Strict Metadata/Parser

~~~java
import java.util.Base64;
import java.util.regex.Pattern;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.http.HttpHeaders;

public final class HmacMetadataParserV1 {
    private static final Pattern TIMESTAMP =
            Pattern.compile("(?:0|[1-9][0-9]{0,18})");
    private static final Pattern TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private HmacMetadataParserV1() {}

    public static long timestamp(HttpHeaders headers) {
        String raw = StrictSignedHeaderV1.single(
                headers, "X-Timestamp");

        if (!TIMESTAMP.matcher(raw).matches()) {
            throw new BadCredentialsException("Invalid timestamp");
        }

        try {
            return Long.parseLong(raw);
        } catch (NumberFormatException overflow) {
            throw new BadCredentialsException("Invalid timestamp");
        }
    }

    public static byte[] fullTag(HttpHeaders headers) {
        String encoded = StrictSignedHeaderV1.single(
                headers, "X-Signature");
        if (!TAG.matcher(encoded).matches()) {
            throw new BadCredentialsException("Invalid signature");
        }

        final byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new BadCredentialsException("Invalid signature");
        }

        if (tag.length != 32 ||
                !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(tag).equals(encoded)) {
            throw new BadCredentialsException("Invalid signature");
        }
        return tag;
    }
}
~~~

Strict parsing must also validate key ID/nonce grammar and duplicate fields via `StrictSignedHeaderV1`; the converter below turns failures into `AuthenticationException`. Time is **Unix epoch seconds**; never guess milliseconds, plus signs, leading-zero numeric strings, or overflowing values.

### 13.3. Reactive Converter

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.server.authentication.ServerAuthenticationConverter;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class HmacExchangeConverterV1
        implements ServerAuthenticationConverter {

    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public Mono<Authentication> convert(ServerWebExchange exchange) {
        return Mono.defer(() -> {
            var headers = exchange.getRequest().getHeaders();

            // Required HMAC route: missing headers means BAD request,
            // not Mono.empty() anonymous fallback.
            String keyId = StrictSignedHeaderV1.single(
                    headers, "X-Key-Id");
            String nonce = StrictSignedHeaderV1.single(
                    headers, "X-Nonce");
            long timestamp = HmacMetadataParserV1
                    .timestamp(headers);
            byte[] tag = HmacMetadataParserV1.fullTag(headers);

            return DataBufferUtils.join(
                        exchange.getRequest().getBody(), MAX_BYTES)
                    .switchIfEmpty(Mono.fromSupplier(() ->
                            exchange.getResponse()
                                    .bufferFactory()
                                    .wrap(new byte[0])))
                    .map(joined -> {
                        final byte[] bytes;
                        try {
                            bytes = new byte[
                                    joined.readableByteCount()];
                            joined.read(bytes);
                        } finally {
                            DataBufferUtils.release(joined);
                        }

                        try {
                            byte[] canonical =
                                ExchangeCanonicalizerV1.bytes(
                                    exchange, keyId, timestamp,
                                    nonce, bytes);

                            return (Authentication)
                                new PresentedHmacAuthenticationV1(
                                    keyId, timestamp, nonce,
                                    canonical, tag);

                        } catch (java.security.NoSuchAlgorithmException e) {
                            throw new AuthenticationServiceException(
                                    "SHA-256 unavailable", e);
                        }
                    })
                    .onErrorMap(DataBufferLimitException.class,
                        ex -> new BadCredentialsException(
                                "Signed request too large", ex));
        });
    }
}
~~~

**Important:** This example converter **assumes the body-replay adapter in Section 9 runs first**. It subscribes to the decorated `getBody()` to compute canonical bytes; then the controller subscribes again and reads the same bytes from the decorator. Without that wrapper, the converter consumes the request body and the controller may receive an empty body.

Do not use this converter on streaming/multipart endpoints without designing bounded payloads, replay, and a signing contract. For optimization, you can capture the body once and pass an immutable internal digest to the converter, while preserving ownership/provenance, preventing attribute spoofing, and verifying the exact body processed by the handler.

### 13.4. When Does a Converter Return Mono.empty?

If an `AuthenticationWebFilter` serves optional multi-scheme routes, `Mono.empty()` can mean "this converter does not recognize these credentials" and let another filter handle them. However, for an **HMAC-only endpoint**, missing or malformed signed fields must fail or be definitively blocked by the authorization gate; never choose empty just to "let it pass conveniently."

## 14. ReactiveAuthenticationManager and HMAC Verifier

After the converter, `ReactiveAuthenticationManager` must:

1. Accept only the expected unauthenticated token type.
2. Perform an exact lookup of the key ID from a **reactive/non-blocking** registry.
3. Verify key status (ACTIVE/RETIRING window, not REVOKED), audience, and algorithm.
4. Compute the expected HMAC over the canonical bytes and **strict 32-byte tag**.
5. Check the signed timestamp against the **server clock**.
6. Claim the nonce using a shared atomic reactive replay store.
7. Return `Authentication` with a trusted principal/authorities; never take roles/tenant from caller headers.

### 14.1. Storage-Isolating Interfaces

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

public interface ReactiveCredentialRegistryV1 {
    // Empty = verified absent ID, error = lookup unavailable.
    Mono<HmacCredentialV1> findExact(String keyId);
}

public interface ReactiveNonceStoreV1 {
    enum Claim { NEW, REPLAY, UNKNOWN }

    // One atomic create-if-absent on a shared authority.
    Mono<Claim> claimOnce(String nonceNamespace, Duration ttl);
}
~~~

Credential record:

~~~java
import java.time.Instant;
import java.util.Set;
import java.util.Objects;

public record HmacCredentialV1(
        String keyId,
        String principalId,
        String tenantId,
        String audience,
        String algorithm,
        String status,
        Instant notBefore,
        Instant notAfter,
        byte[] secret,
        Set<String> authorities) {

    public HmacCredentialV1 {
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(principalId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(audience);
        Objects.requireNonNull(algorithm);
        Objects.requireNonNull(status);
        Objects.requireNonNull(notBefore);
        Objects.requireNonNull(notAfter);
        Objects.requireNonNull(secret);
        authorities = Set.copyOf(authorities);
        secret = secret.clone();
    }

    @Override
    public byte[] secret() {
        return secret.clone();
    }
}
~~~

In production, replace `String status` with an explicit enum/state machine/rotation policy with `verifyUntil` for RETIRING; use a versioned secret manager/KMS, and avoid logging `record.toString()` since the record holds secret byte metadata. The demo manager below accepts only ACTIVE to keep the policy concise and fail closed.

### 14.2. Trusted Principal

~~~java
public record VerifiedHmacPrincipalV1(
        String principalId,
        String tenantId,
        String credentialKeyId,
        String audience) {}
~~~

The principal must be created **after** HMAC and replay admission. A `tenantId` from the trusted registry does not automatically permit access to every resource with another path tenant; authorization must check grants, scopes, and object ownership.

## 15. Java 17: ReactiveAuthenticationManager Checking HMAC and Replay

The manager below illustrates **a complete service-level HMAC admission flow** after the converter has built canonical bytes. It does not handle tenant/resource authorization; that belongs to security authorization/handlers. Public Java types across sections should be placed into their own source files when used in a project.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.authentication.ReactiveAuthenticationManager;
import reactor.core.publisher.Mono;

public final class ReactiveHmacAuthenticationManagerV1
        implements ReactiveAuthenticationManager {

    private static final long MAX_PAST_AGE_SECONDS = 300;
    private static final long MAX_FUTURE_SKEW_SECONDS = 30;
    private static final Duration REPLAY_TTL =
            Duration.ofSeconds(360);

    private final ReactiveCredentialRegistryV1 registry;
    private final ReactiveNonceStoreV1 nonceStore;
    private final Clock clock;

    public ReactiveHmacAuthenticationManagerV1(
            ReactiveCredentialRegistryV1 registry,
            ReactiveNonceStoreV1 nonceStore,
            Clock clock) {

        this.registry = registry;
        this.nonceStore = nonceStore;
        this.clock = clock;
    }

    @Override
    public Mono<Authentication> authenticate(
            Authentication authentication) {

        if (!(authentication instanceof
                PresentedHmacAuthenticationV1 candidate)) {
            // This manager does not handle other token types.
            return Mono.empty();
        }

        return Mono.defer(() -> registry
                .findExact(candidate.keyId())
                .switchIfEmpty(Mono.error(
                        new BadCredentialsException(
                                "Invalid HMAC credentials")))
                .flatMap(record -> authenticateWithRecord(
                        candidate, record)));
    }

    private Mono<Authentication> authenticateWithRecord(
            PresentedHmacAuthenticationV1 candidate,
            HmacCredentialV1 record) {

        Instant now = clock.instant();

        // Demo only: ACTIVE. Production RETIRING/rotation
        // needs explicit server-side verifyUntil policy.
        if (!record.keyId().equals(candidate.keyId())
                || !"ACTIVE".equals(record.status())
                || !"orders-api".equals(record.audience())
                || !"HmacSHA256".equals(record.algorithm())
                || now.isBefore(record.notBefore())
                || !now.isBefore(record.notAfter())) {

            return Mono.error(new BadCredentialsException(
                    "Invalid HMAC credentials"));
        }

        byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                    record.secret(), "HmacSHA256"));
            expected = mac.doFinal(candidate.canonicalBytes());
        } catch (GeneralSecurityException e) {
            return Mono.error(new AuthenticationServiceException(
                    "HMAC verifier unavailable", e));
        }

        if (!MessageDigest.isEqual(
                expected, (byte[]) candidate.getCredentials())) {
            return Mono.error(new BadCredentialsException(
                    "Invalid HMAC credentials"));
        }

        long nowSeconds = now.getEpochSecond();
        final long oldest;
        final long newest;
        try {
            oldest = Math.subtractExact(
                    nowSeconds, MAX_PAST_AGE_SECONDS);
            newest = Math.addExact(
                    nowSeconds, MAX_FUTURE_SKEW_SECONDS);
        } catch (ArithmeticException overflow) {
            return Mono.error(new BadCredentialsException(
                    "Invalid signed timestamp"));
        }

        if (candidate.timestampSeconds() < oldest
                || candidate.timestampSeconds() > newest) {
            return Mono.error(new BadCredentialsException(
                    "Invalid signed timestamp"));
        }

        String replayKey = "hmac-replay:v1:orders-api:"
                + candidate.keyId()
                + ":" + candidate.nonceHex();

        return nonceStore.claimOnce(replayKey, REPLAY_TTL)
                .switchIfEmpty(Mono.error(
                        new AuthenticationServiceException(
                                "Replay authority returned empty")))
                .flatMap(claim -> {
                    if (claim == ReactiveNonceStoreV1.Claim.REPLAY) {
                        return Mono.error(
                                new BadCredentialsException(
                                        "Request replay"));
                    }
                    if (claim != ReactiveNonceStoreV1.Claim.NEW) {
                        return Mono.error(
                                new AuthenticationServiceException(
                                        "Replay authority uncertain"));
                    }

                    var principal = new VerifiedHmacPrincipalV1(
                            record.principalId(),
                            record.tenantId(),
                            record.keyId(),
                            record.audience());

                    List<SimpleGrantedAuthority> authorities =
                            record.authorities().stream()
                                .map(SimpleGrantedAuthority::new)
                                .toList();

                    return Mono.just((Authentication)
                            UsernamePasswordAuthenticationToken
                                .authenticated(
                                    principal, null, authorities));
                });
    }
}
~~~

### 15.1. Which Part Is Reactive?

Both `registry.findExact` and `nonceStore.claimOnce` return `Mono`; the manager composes them with `flatMap` without calling `block()` or `subscribe()`. Spring Security subscribes and retrieves the result via the authentication filter.

HMAC-SHA-256 on a signed body **already capped at 64 KiB** is a small synchronous CPU operation inside the callback; there is no blocking I/O here. If decrypting large payloads or calling synchronous hardware crypto, evaluate scheduling/CPU and backpressure, and never run blocking I/O on the event loop.

### 15.2. Unknown Key Differs from Registry Outage

`Mono.empty()` from `registry.findExact` in this example means **an authoritative exact lookup confirmed the key does not exist**, so it becomes `BadCredentialsException`.

**A registry timeout must never be turned into `Mono.empty()`.** The adapter must signal a dependency failure or authentication service unavailable; the manager must never try a default secret, another client's key ID, or treat a cached REVOKED record as ACTIVE to preserve availability.

### 15.3. Key ID Must Be Bound into Canonical Bytes

`candidate.keyId()` is extracted by the converter from the signed field, and `ExchangeCanonicalizerV1.bytes` includes that key ID in the HMAC input. If an attacker changes the key ID after signing, the verifier selects the new ID's secret and the canonical bytes also change → the MAC must mismatch.

Separate credentials per client/trust boundary. If A and B share the same secret bytes, two distinct key IDs **do not provide real cryptographic isolation**.

### 15.4. Full-Tag Comparison, Not String or Prefix Comparison

The tag from the converter must decode to a strict 32-byte HMAC-SHA256 output. `MessageDigest.isEqual` is preferable to `String.equals` or an early-exit custom loop when comparing expected and presented MACs. However, it **does not** prove the entire key lookup, HTTP parsing, or registry cache is constant-time; prevent oracles via error messages/timing per your threat model.

### 15.5. Status/Revocation

The demo manager accepts only `ACTIVE` within the valid interval. Production needs a key status state machine, planned rotation `RETIRING` + `verifyUntil`, emergency `REVOKED`, and consistency guarantees across all verifier nodes.

A request using a stolen secret can carry a fresh timestamp/nonce and a completely valid MAC; once revoked, it must be **rejected based on credential status**, never accepted because its signed timestamp predates `revokedAt`.

### 15.6. Reactive Nonce Store Must Not Be Local Per-Pod

An illustrative replay namespace:

~~~text
hmac-replay:v1:orders-api:partner-a-k3:0123456789abcdef0123456789abcdef
~~~

The key is based on trusted audience, exact signed key ID, and signed nonce. Clients A and B are scoped separately; the same key ID/nonce sent to two pods must be claimed against **the same authority**, not two separate in-memory hash maps.

When the replay store returns `UNKNOWN`, `Mono.empty()`, or an error, **do not** process business logic. An acknowledged atomic operation on a Redis primary is not automatically durable across every asynchronous replica failover. If strong guarantees are required, choose appropriate consistency/durability and test failover.

### 15.7. Freshness and TTL

Let `A=300s` max past age, `F=30s` future skew, and `M=30s` safety margin. A 360s TTL starting when the nonce is claimed is a conservative bound:

\[
TTL_{\mathrm{nonce}} \ge A + F + M
\]

If the TTL is too short, an expired nonce in the store could be replayed while the signed timestamp still falls within the acceptance window. Client clock skew should be fixed via client/clock synchronization rather than indefinitely widening the future window.

## 16. Reactive Redis Adapter Illustrating Atomic Nonce Claiming

When using Spring Data Redis Reactive, an adapter can use **atomic set-if-absent with TTL**:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

public final class RedisReactiveNonceStoreV1
        implements ReactiveNonceStoreV1 {

    private final ReactiveStringRedisTemplate redis;

    public RedisReactiveNonceStoreV1(
            ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public Mono<Claim> claimOnce(
            String key, Duration ttl) {

        return redis.opsForValue()
                .setIfAbsent(key, "seen", ttl)
                .map(first -> first ? Claim.NEW : Claim.REPLAY)
                .switchIfEmpty(Mono.just(Claim.UNKNOWN));
    }
}
~~~

`setIfAbsent(key, value, ttl)` maps to an atomic conditional `SET` with expiry on compatible Redis setups. Do not use two operations (`hasKey` then `set`) because concurrent requests can both observe the key missing.

**Never use `onErrorReturn(Claim.NEW)`.** Redis errors must fail closed; map them to a typed infrastructure error so the auth failure handler handles them and metrics distinguish outages. If Redis cluster/replication/failover semantics are weaker than required, design a different authority/replay durability mechanism.

### 16.1. Body and Nonce Replay Both Mean "Once" But Have Different Meanings

- A network request's body publisher is a resource flow that may not be re-subscribable; a body-replay decorator lets **downstream re-read the bytes** within the same exchange.
- A nonce replay store prevents **a signed request** from being admitted multiple times into the business API, even across multiple nodes.

Do not confuse "replaying the body to the controller" with "allowing an HTTP request to be replayed to the server."

## 17. HMAC Authentication and Authorization in WebFlux

A successful authentication token carries a principal:

~~~text
principal = partner-a-service
credential = partner-a-k3
tenant = tenant-A
audience = orders-api
authorities = [SCOPE_orders:create]
~~~

When a client signs a request body containing `"tenantId":"tenant-B"`, the HMAC may be **valid**, yet authorization must verify tenant/resource ownership:

~~~text
HMAC verification: PASS for partner-a-k3
Replay/freshness: PASS
Authenticated principal: tenant-A
Requested business resource: tenant-B
Authorization: DENY (unless explicit trusted delegation)
~~~

You can use `authorizeExchange`, a custom `ReactiveAuthorizationManager`, method security, or domain-level tenant policies to enforce action/resource access. **Never create roles/tenants from caller-declared `X-Role`/`X-Tenant-Id` headers**, even if signed: HMAC only proves the caller claimed those values, not that the server granted the permissions.

### 17.1. Tenant Revoked Despite Valid MAC

If tenant A is REVOKED in the trusted policy store, a request from an ACTIVE credential A3 can still have a valid MAC; normal operations on A must be rejected. For queued/long-running jobs, revalidating tenant epoch/state before commit may be necessary.

### 17.2. Exchange Attributes and Authorization

If middleware sets `exchange.getAttributes().put("tenant", "...")` prior to authentication, downstream must never treat that as a trusted tenant. Only the trusted verified principal plus policy grants determine authority. A reactive request-scoped attribute useful for correlation/tracing is not an authority token.

## 18. Unit Testing the Reactive Verifier with StepVerifier and JUnit 5

The examples use **Java 17, JUnit Jupiter, reactor-test, and Spring WebFlux mock classes**. They prove the behavior of `ReactiveAuthenticationManager` and a deterministic clock, and **do not yet prove** body replay, HTTP gateway behavior, or production Redis. In a real implementation, place each public class/record/interface in its own source file and add the proper dependencies.

### 18.1. Fixture: Signed Request at a Fixed Timestamp

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.authentication.BadCredentialsException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

public final class ReactiveHmacAuthenticationManagerV1Test {
    private static final long EPOCH = 1_800_000_030L;

    private static final Instant NOW =
            Instant.ofEpochSecond(EPOCH);

    private static final byte[] TEST_SECRET =
            "independent-test-secret-for-client-A"
                .getBytes(StandardCharsets.UTF_8);

    private final Clock clock =
            Clock.fixed(NOW, ZoneOffset.UTC);

    private ReactiveCredentialRegistryV1 registry;
    private ReactiveNonceStoreV1 nonceStore;
    private ReactiveHmacAuthenticationManagerV1 manager;

    private final java.util.Set<String> claimed =
            java.util.concurrent.ConcurrentHashMap.newKeySet();

    private static HmacCredentialV1 credential(String status) {
        return new HmacCredentialV1(
                "client-a-k3",
                "client-A-service",
                "tenant-A",
                "orders-api",
                "HmacSHA256",
                status,
                NOW.minusSeconds(600),
                NOW.plusSeconds(600),
                TEST_SECRET,
                Set.of("SCOPE_orders:create"));
    }

    @BeforeEach
    void setup() {
        HmacCredentialV1 key = credential("ACTIVE");
        registry = id -> "client-a-k3".equals(id)
                ? Mono.just(key)
                : Mono.empty();

        nonceStore = (name, ttl) -> Mono.just(
                claimed.add(name)
                    ? ReactiveNonceStoreV1.Claim.NEW
                    : ReactiveNonceStoreV1.Claim.REPLAY);

        claimed.clear();
        manager = new ReactiveHmacAuthenticationManagerV1(
                registry, nonceStore, clock);
    }

    private static PresentedHmacAuthenticationV1 candidate(
            String keyId, String nonce, byte[] signerSecret)
            throws Exception {

        byte[] body = "{\"orderId\":\"O42\"}"
                .getBytes(StandardCharsets.UTF_8);

        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest
                    .post("/signed-api/orders?dryRun=false")
                    .header("Content-Type", "application/json")
                    .build());

        byte[] canonical = ExchangeCanonicalizerV1.bytes(
                exchange, keyId, EPOCH, nonce, body);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(signerSecret, "HmacSHA256"));
        byte[] tag = mac.doFinal(canonical);

        return new PresentedHmacAuthenticationV1(
                keyId, EPOCH, nonce, canonical, tag);
    }

    @Test
    void matchingKeyMacAndFreshNonceAuthenticate()
            throws Exception {

        var submitted = candidate(
                "client-a-k3",
                "0123456789abcdef0123456789abcdef",
                TEST_SECRET);

        StepVerifier.create(manager.authenticate(submitted))
                .assertNext(auth -> {
                    assertTrue(auth.isAuthenticated());
                    assertEquals("client-A-service",
                        ((VerifiedHmacPrincipalV1) auth
                            .getPrincipal()).principalId());
                    assertEquals("tenant-A",
                        ((VerifiedHmacPrincipalV1) auth
                            .getPrincipal()).tenantId());
                })
                .verifyComplete();

        assertEquals(1, claimed.size());
    }

    @Test
    void wrongSecretDoesNotClaimNonce() throws Exception {
        byte[] wrongSecret =
                "another-independent-test-secret!"
                .getBytes(StandardCharsets.UTF_8);

        var submitted = candidate(
                "client-a-k3",
                "0123456789abcdef0123456789abcdef",
                wrongSecret);

        StepVerifier.create(manager.authenticate(submitted))
                .expectError(BadCredentialsException.class)
                .verify();

        assertTrue(claimed.isEmpty());
    }

    @Test
    void sameSignedRequestCannotBeAdmittedTwice()
            throws Exception {

        var submitted = candidate(
                "client-a-k3",
                "0123456789abcdef0123456789abcdef",
                TEST_SECRET);

        StepVerifier.create(manager.authenticate(submitted))
                .expectNextCount(1)
                .verifyComplete();

        StepVerifier.create(manager.authenticate(submitted))
                .expectError(BadCredentialsException.class)
                .verify();

        assertEquals(1, claimed.size());
    }

    @Test
    void validMacUnderRevokedKeyMustFail()
            throws Exception {

        registry = id -> Mono.just(credential("REVOKED"));
        manager = new ReactiveHmacAuthenticationManagerV1(
                registry, nonceStore, clock);

        var submitted = candidate(
                "client-a-k3",
                "0123456789abcdef0123456789abcdef",
                TEST_SECRET);

        StepVerifier.create(manager.authenticate(submitted))
                .expectError(BadCredentialsException.class)
                .verify();

        assertTrue(claimed.isEmpty());
    }

    @Test
    void unknownKeyMustNotFallBackToSecret()
            throws Exception {

        var submitted = candidate(
                "client-a-k99",
                "0123456789abcdef0123456789abcdef",
                TEST_SECRET);

        StepVerifier.create(manager.authenticate(submitted))
                .expectError(BadCredentialsException.class)
                .verify();

        assertTrue(claimed.isEmpty());
    }

    @Test
    void replayStoreOutageMustNotAuthenticate()
            throws Exception {

        nonceStore = (name, ttl) ->
                Mono.just(ReactiveNonceStoreV1.Claim.UNKNOWN);
        manager = new ReactiveHmacAuthenticationManagerV1(
                registry, nonceStore, clock);

        var submitted = candidate(
                "client-a-k3",
                "0123456789abcdef0123456789abcdef",
                TEST_SECRET);

        StepVerifier.create(manager.authenticate(submitted))
                .expectError()
                .verify();
    }
}
~~~

### 18.2. A Limitation to State Explicitly

`candidate` in the test above is constructed directly using canonical bytes and the test secret; hence it **does not** prove the real `ServerAuthenticationConverter` read the body properly from `ServerWebExchange`. If both sides share the same buggy canonicalizer, happy-path tests could still pass. You need **independent golden canonical byte fixtures** and `WebTestClient` tests through the HTTP route.

### 18.3. A Fake Nonce Store Does Not Replace Production Redis

`ConcurrentHashMap.newKeySet()` is atomic **within one JVM**, and lacks TTL, replication/failover, or cluster consistency. The fake's purpose is to verify the logic "claim nonce only after valid HMAC," not to prove system-wide replay protection across multiple pods.

### 18.4. Do Not Use Thread.sleep to Test Races

For reactive/async concurrency tests, use `StepVerifier`, `VirtualTimeScheduler`, `CountDownLatch`/barriers (only for test coordination, never blocking production event loops), or a test double capable of controlling publisher completion. Test cancellation, timeouts, and double subscriptions on the body publisher.

## 19. WebTestClient: Testing ServerWebExchange and Body-Replay Flow

`WebTestClient` sends HTTP requests through the WebFlux filter/handler stack. It can bind to an application context or a live running server; choose the mode matching your requirement.

### 19.1. Key Test Cases

| Request | Expectation |
| --- | --- |
| POST `/signed-api/orders?dryRun=false` without key ID/signature | Authentication rejects, no handler side effects |
| POST with key ID failing grammar | Rejects before registry lookup |
| POST with duplicate `X-Key-Id` visible at adapter | Rejects |
| POST with malformed Base64URL tag | Rejects |
| POST with correct tag and body B | Authenticated, handler reads **exact B** |
| POST with altered body whitespace keeping old tag | MAC mismatch |
| POST same tag/nonce a second time | Replay rejected |
| POST timestamp too old/in the future | Freshness rejected |
| POST REVOKED key with valid tag | Key policy rejected |
| POST key A but MAC uses secret B | Bad MAC; no fallback |
| POST valid MAC, unauthorized tenant | Authorization denied |
| POST 64 KiB body | Handled per signed-body size contract |
| POST 64 KiB+1 body | Rejected (e.g., HTTP 413 from body adapter) |
| POST duplicate query param, percent-encoded alias | Strict contract rejection |
| POST proxy-rewritten path | HMAC matches only the agreed signing boundary |
| Redis/registry timeout | Fail closed; never return authenticated principal |

### 19.2. WebTestClient Integration Skeleton

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
public class SignedApiWebTestClientIT {

    @Autowired
    WebTestClient client;

    @Test
    void missingHmacNeverReachesBusinessHandler() {
        client.post()
                .uri("/signed-api/orders?dryRun=false")
                .header("Content-Type", "application/json")
                .bodyValue("{\"orderId\":\"O42\"}")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
~~~

**This is a skeleton**; it requires a WebFlux Spring Boot test application with the proper `SecurityWebFilterChain`, entry point, and handler. This code alone does not prove raw body preservation or multi-node replay; additional tests must send real tags computed from independent canonical fixtures.

### 19.3. Measuring Exact Body Bytes, Not Just Equivalent JSON

A test handler can echo or hash the request body:

~~~java
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class RawBodyEchoControllerV1 {
    @PostMapping(
        path = "/signed-api/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE)
    public Mono<Integer> bodyLength(
            org.springframework.http.server.reactive.ServerHttpRequest req) {

        return DataBufferUtils.join(req.getBody())
            .map(buffer -> {
                try {
                    return buffer.readableByteCount();
                } finally {
                    DataBufferUtils.release(buffer);
                }
            })
            .defaultIfEmpty(0);
    }
}
~~~

This controller only illustrates inspecting body bytes in tests, not a business endpoint. For size-limit tests, use the bounded replay adapter and assert the handler does not run if the body exceeds the limit.

To prove **byte-for-byte** equality, the handler should return the SHA-256 of the actual received bytes or compare against an independent known digest, not just length (two different bodies can have the same length). If echoing raw bytes in a response, take care not to leak sensitive payloads and do so only in a test environment.

### 19.4. Real HTTP Ingress Still Differs from In-Process WebTestClient

`WebTestClient.bindToApplicationContext` does not guarantee reproduction of raw TCP framing, HTTP/2 pseudo-headers, gateway percent-decoding, or duplicate header merging. You must run end-to-end tests through a real proxy/gateway for trust-boundary bugs.

## 20. Reactor StepVerifier: Cancellation, Empty Body, and Body Subscription

The body publisher can be cancelled when the client disconnects or downstream times out. Invariants:

1. Never leak a `DataBuffer` on upstream cancel or error.
2. No side effects from an out-of-band subscription outside the chain.
3. Empty body is treated as zero bytes, never turned into null.
4. Body must not exceed the bounded limit.
5. When a downstream consumer reads the body, the bytes must match what the verifier used for signing.
6. When authentication fails, the business handler must not be called.
7. If the filter chain is not subscribed to, neither body reading nor nonce claiming occurs.

### 20.1. A Fake WebFilterChain Recording the Raw-Body Digest

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

AtomicReference<String> downstreamBodyDigest =
        new AtomicReference<>();

WebFilterChain chain = decoratedExchange ->
        DataBufferUtils.join(decoratedExchange.getRequest().getBody())
            .flatMap(buffer -> {
                byte[] bytes = new byte[buffer.readableByteCount()];
                try {
                    buffer.read(bytes);
                } finally {
                    DataBufferUtils.release(buffer);
                }

                try {
                    byte[] sha = MessageDigest
                            .getInstance("SHA-256")
                            .digest(bytes);
                    downstreamBodyDigest.set(
                            HexFormat.of().formatHex(sha));
                    return Mono.<Void>empty();
                } catch (java.security.NoSuchAlgorithmException ex) {
                    return Mono.error(ex);
                }
            })
            .then();
~~~

Using this fake chain with `BoundedSignedBodyReplayWebFilter`, a `MockServerWebExchange` containing body B, and `StepVerifier`:

~~~java
StepVerifier.create(filter.filter(exchange, chain))
        .verifyComplete();

assertEquals(expectedSha256Hex, downstreamBodyDigest.get());
~~~

This is an **illustrative pattern**, requiring the appropriate imports/fixtures/vars `filter`, `exchange`, and `expectedSha256Hex` when creating test sources. `DataBufferUtils.join` in the fake can use a max limit if testing large bodies. Tests must also check error/cancel paths and leak detection on pooled buffers/Netty runtimes.

### 20.2. Double Subscription Is a Red Flag

If a code path accidentally subscribes to a response/auth pipeline twice, the following can happen:
- The original body cannot be replayed for the second subscription.
- The second nonce attempt gets `REPLAY`.
- Business side effects execute twice if idempotency is missing.

Design so that a single HTTP admission has **one framework-managed subscription**; replaying the body for multiple downstream readers is a local buffering technique and must never duplicate business requests.

## 21. Error Handling on ServerWebExchange: Never Fail Open

An HTTP exchange has a response commit lifecycle. If the verifier detects an error, it must return a publisher expressing **denial/failure** and **must not invoke the handler**.

### 21.1. A WebFilter Illustrating Fail Closed

~~~java
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class ExampleGateWebFilter implements WebFilter {
    private final ExchangeAdmissionService admission;

    public ExampleGateWebFilter(ExchangeAdmissionService admission) {
        this.admission = admission;
    }

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        return admission.accept(exchange)
                .switchIfEmpty(Mono.error(
                        new BadCredentialsException(
                                "Admission result missing")))
                .flatMap(accepted -> {
                    if (!accepted) {
                        return Mono.error(
                                new BadCredentialsException(
                                        "Invalid signed request"));
                    }
                    return chain.filter(exchange);
                });
    }

    public interface ExchangeAdmissionService {
        Mono<Boolean> accept(ServerWebExchange exchange);
    }
}
~~~

**Note:** This snippet **does not return HTTP 401 by itself**; real integration requires an authentication failure handler/entry point or an appropriate `WebExceptionHandler`. If you catch exceptions with `onErrorResume`, place the operator around the **admission step** so it does not swallow errors from `chain.filter` and turn every business error into "invalid HMAC."

### 21.2. 401, 403, 413, 5xx, and Scope

| Case | Category | Illustrative Response |
| --- | --- | --- |
| Missing key ID/signature on HMAC-required route | Authentication | 401 |
| Unknown/revoked credential | Credential policy | Generic 401 |
| HMAC mismatch | Authentication | Generic 401 |
| Stale timestamp or nonce replay | Admission | Generic 401 |
| Body exceeds limit | Resource protection | 413 |
| Valid HMAC but principal lacks scope | Authorization | 403 |
| Tenant REVOKED | Tenant authorization | 403 or policy status |
| Registry/KMS/Redis outage | Dependency failure, fail closed | 5xx or generic unavailable |
| Controller error | Business failure | Never mislabel as bad MAC |

Codes are illustrative; follow your specific API contract, prevent key enumeration, and guarantee **no side effects when auth fails**.

### 21.3. Response Already Committed

A filter calling `response.setStatusCode(...)` after downstream has already written the body may have no effect. Authentication must execute **before the handler/response commit**. Never run the verifier in the background and try to patch the response after business logic has started.

`response.beforeCommit(...)` is for response lifecycle hooks, **not the place to verify HMAC**, because it is too late to prevent side effects.

## 22. Logging, Tracing, and Metrics from the Exchange

`ServerWebExchange` provides correlation metadata:

~~~java
String requestId = exchange.getRequest().getId();
String logPrefix = exchange.getLogPrefix();
String path = exchange.getRequest().getURI().getRawPath();
~~~

`getLogPrefix()` is useful for correlating logs. However, never log shared secrets, expected HMACs, raw `Authorization` headers, or full still-replayable signed requests. Raw paths may also contain sensitive identifiers.

### 22.1. Useful Metrics

| Metric | Purpose |
| --- | --- |
| `hmac_parse_reject_total` | Missing/duplicate/malformed signed headers |
| `hmac_body_size_reject_total` | Body exceeds maximum |
| `hmac_mac_mismatch_total` | Wrong signature |
| `hmac_key_policy_reject_total` | Key expired/revoked/wrong audience |
| `hmac_registry_error_total` | Registry/KMS unavailable |
| `hmac_nonce_claim_new_total` | Fresh authenticated nonce |
| `hmac_nonce_replay_total` | Replay attempts |
| `hmac_nonce_store_unknown_total` | Replay authority outage |
| `hmac_canonical_reject_total` | URI/query/header/body outside contract |
| `hmac_authz_denied_total` | Valid MAC but lacking permission |
| `hmac_verify_duration_seconds` | Latency (not a timing proof) |
| `hmac_buffered_body_bytes` | Buffering cost |
| `hmac_gateway_semantics_mismatch_total` | Proxy rewrite mismatch |

### 22.2. High Cardinality and Sensitive Information

An unauthenticated `X-Key-Id` can be fabricated arbitrarily by attackers. Do not create a distinct metric label for every unknown ID; aggregate by reason and use the trusted principal where appropriate. Never store the raw signed body in `exchange.getAttributes()` and dump the entire map to logs; attributes can be accessed by many components during a request.

### 22.3. Security Audit

Audits can record correlation ID, policy/key revision, post-authentication principal, route, and redacted outcome. When a key is revoked, measure the effective rejection time **across all verifier nodes**, not just when the registry flips status.

## 23. Multi-Client, Multi-Tenant, Proxy, and Key Lifecycle

An HMAC WebFlux API might serve:

~~~text
Client A -> key A3 -> secret KA3 -> principal A -> tenant A
Client B -> key B1 -> secret KB1 -> principal B -> tenant B
Gateway G -> WebFlux nodes W1, W2, W3
~~~

With **exact key lookup**, A3 cannot be authenticated with secret B1. A valid key B1 also grants no permissions on tenant A without trusted delegation.

### 23.1. Credential States

| Key State | Mathematically Correct Tag | Expected Admission |
| --- | --- | --- |
| PROVISIONED | Possible | Deny before activation |
| ACTIVE, within validity interval | Possible | May authenticate |
| ACTIVE, expired | Possible | Deny |
| RETIRING, within approved overlap | Possible | May verify per policy |
| RETIRING, past `verifyUntil` | Possible | Deny |
| DISABLED | Possible | Deny |
| REVOKED | Possible | Deny |

Never use a client-signed timestamp predating `revokedAt` to bypass REVOKED; anyone holding a stolen secret can backdate timestamps within the freshness window.

### 23.2. Gateway Retries and Nonces

A gateway may retry a signed request to W2 after W1 already claimed nonce N. If the shared store recorded `NEW` on the first attempt, the retry must be `REPLAY` per contract. Business logic requires an idempotency key/operation status independent of the nonce. Never disable anti-replay so gateway retries "always succeed."

### 23.3. A Principal Authorized Across Multiple Tenants

Principal P may hold grants for tenants A and B. HMAC authenticates P, whereas access to A/B depends on trusted grants, resource ownership, and tenant state. A REVOKED tenant A must still deny A even if P's HMAC is valid and the nonce is fresh. Never derive tenant authorization from `X-Tenant-Id` solely because the header is signed.

### 23.4. Multi-Region Failover

A per-instance nonce store or asynchronous Redis primary failover can create a replay gap. A stale ACTIVE credential registry cache can accept a newly revoked key. Cache revision fencing, authoritative status/leases, and fail-closed policies must be designed around security guarantees and tested for partitions, failover, and rollbacks.

### 23.5. WebFlux Does Not Turn Blocking Dependencies into Non-Blocking Ones

If the verifier calls synchronous JDBC/Redis/KMS inside `flatMap`, it still blocks the event loop. Prefer reactive clients/drivers. For dependencies that must block, offload **only the narrow blocking stage** onto `Schedulers.boundedElastic()` with clear capacity/timeouts; test load and backpressure.

Do not blindly "fix" all blocking by shifting the entire HTTP request onto another scheduler.

## 24. ServerWebExchange-Specific Failure Matrix

| Scenario | Common Bug | Verification |
| --- | --- | --- |
| Converter reads raw body | Handler receives empty | Decorator replays exact bytes |
| Body publisher subscribed twice | Network stream is non-repeatable | Compose once, assert subscription count |
| Unbounded body join | Memory exhaustion | Bounded join + 413 |
| Joined pooled buffer not released | Netty direct-memory leak | Test release/ownership |
| Decorator returns consumed `DataBuffer` | Downstream sees empty/malformed | New buffer per subscription |
| `getQueryParams()` replaces raw query | Canonicalization mismatch | Versioned raw-query contract |
| Duplicate `X-Key-Id` | Key identity confusion | Reject at trusted ingress |
| Gateway rewrites path | Client/backend sign different URIs | Explicit signing boundary |
| HTTP/2 authority differs from Host | Wrong signed authority | Gateway tests |
| `X-Forwarded-Host` from Internet | Spoofed canonical host | Strip/overwrite at trusted proxy |
| Blocking Redis/JDBC in `WebFilter` | Event-loop stalls | Reactive I/O or bounded offload |
| `Mono.empty` from registry | Missing key treated as optional | Convert absent ID to reject |
| `Mono.empty` from nonce claim | Uncertain admission | Fail closed |
| `onErrorResume` calls chain | Fail-open outage | Do not continue request |
| Revoked key | Valid tag still accepted | Enforce key policy |
| Wrong secret selected | Cross-client impersonation | Exact key ID mapping |
| Local per-pod nonce | Cross-pod replay | Shared atomic authority |
| Keys A/B same nonce text | False-positive collision | Key-scoped namespace |
| `ThreadLocal` auth in reactive | Missing/leaked identity | Reactor SecurityContext |
| Exchange attribute as principal | Untrusted tenant/role | Trusted authenticated result only |
| Optional converter on HMAC-required route | Anonymous bypass | Required chain policy |
| Wrong security chain order | HMAC not invoked | `WebTestClient` integration |
| Body replay after parsing middleware | Signed bytes altered | Test filter order |
| Async/error path double verifies | Nonce replay on error | Single security admission |
| Tenant revoked after queue admission | Late side effects | Revalidate tenant policy |
| Handler executes URI different from signed | Authorization bypass | Sign what you execute |
| Logs contain body/signature | Replay/privacy exposure | Redacted telemetry |

### 24.1. Required Testing Properties

At minimum, a valid signed request must pass: strict HTTP parsing → exact credential lookup → full-tag HMAC → timestamp freshness → atomic nonce claim → trusted principal → authorization → business logic. Failure paths must **not run the handler** except authorization denials handled solely at the deny layer. For streaming/large bodies, define a separate signing flow instead of raising the max buffer indefinitely.

### 24.2. Failure Evaluation Diagram

~~~mermaid
flowchart TD
    A[Receive exchange] --> B{Signed route?}
    B -- No --> Z[Other security chain]
    B -- Yes --> C{Headers and body valid?}
    C -- No --> E[Reject]
    C -- Yes --> D{Exact key allowed?}
    D -- No or unavailable --> E
    D -- Yes --> F{HMAC matches full tag?}
    F -- No --> E
    F -- Yes --> G{Timestamp fresh?}
    G -- No --> E
    G -- Yes --> H{Nonce atomically NEW?}
    H -- No or unknown --> E
    H -- Yes --> I[Trusted authenticated context]
    I --> J{Authorized tenant/action/resource?}
    J -- No --> K[Deny authorization]
    J -- Yes --> L[Business execution]
~~~

This flow depicts logical semantics. A production WebFlux implementation may order body capture and policy checks differently to curb resource exhaustion, provided it preserves the invariants and triggers no side effects prior to authentication/authorization.

## 25. ServerWebExchange Implementation Checklist for HMAC

### 25.1. HTTP Exchange and Canonical Boundary

- [ ] HMAC mechanism runs on the **Spring WebFlux reactive stack**, not mistakenly as a Servlet Filter.
- [ ] `SecurityWebFilterChain` matches signed routes before any catch-all chain.
- [ ] Method, URI/raw path/raw query, signed headers, and body bytes are defined in a versioned contract.
- [ ] `exchange.getRequest().getURI().getRawPath()` is not assumed to equal original wire bytes before gateway rewrites.
- [ ] Canonical path/query match the exact resource semantics executed by the handler.
- [ ] Proxy `X-Forwarded-*` headers are trusted only when a trusted gateway strips/overwrites them and secures the internal channel.
- [ ] HTTP header names are case-insensitive; duplicate signature/key ID fields are rejected at trusted ingress.
- [ ] Key ID, timestamp, nonce, audience, and relevant headers/body digest are signed.
- [ ] Client-supplied canonical strings or body hashes are never accepted as authoritative.
- [ ] JSON is never parsed/re-serialized in place of raw body signing if the contract signs bytes.
- [ ] Multiple canonicalization variants or secrets are never tried on a MAC mismatch.

### 25.2. Reactive Body/Response Lifecycle

- [ ] No `block()` or manual `subscribe()` in `WebFilter`/authentication flow.
- [ ] Body publisher is captured in a controlled manner before the handler reads it.
- [ ] `DataBufferUtils.join` enforces a byte cap for signed JSON.
- [ ] Joined `DataBuffer` is released per ownership after copying.
- [ ] Empty body corresponds to zero bytes, never replaced with JSON `null` or another string.
- [ ] `ServerHttpRequestDecorator` supplies the **exact same raw bytes** to converter and controller.
- [ ] Each downstream subscription gets a readable buffer with proper lifecycle.
- [ ] Request body memory/buffer retention stays within the capacity budget.
- [ ] Cancellation, timeouts, client disconnects, and pooled memory are tested.
- [ ] Streaming/multipart/large uploads have a separate signing contract rather than unbounded buffering.
- [ ] Authentication error responses are decided before handler execution/response commit.
- [ ] Downstream business exceptions are never caught and converted into authentication failures.

### 25.3. Spring Security Reactive Authentication

- [ ] Use `AuthenticationWebFilter` + `ServerAuthenticationConverter` + `ReactiveAuthenticationManager` where appropriate.
- [ ] Converter creates an **unauthenticated token**, never an authenticated role or principal.
- [ ] HMAC-required routes cannot be bypassed via `Mono.empty()` from the converter.
- [ ] Exact credential lookup and trusted principal creation reside in the manager/verifier.
- [ ] `ReactiveSecurityContextHolder` is used properly with Reactor Context, avoiding global mutable identity.
- [ ] Authentication failure halts the chain; public errors never leak keys/secrets/expected tags.
- [ ] Successful authentication **does not** skip tenant/resource authorization.
- [ ] `WebFilter` ordering and body-capture order are verified by integration tests.
- [ ] WebFlux has no dependencies on `jakarta.servlet`/`OncePerRequestFilter`.
- [ ] CSRF/session policy fits the API threat model; never disable blindly out of habit.

### 25.4. HMAC, Replay, and Credential Lifecycle

- [ ] Expected HMAC-SHA-256 tag is computed from the exact signed canonical bytes.
- [ ] Presented tag is strict unpadded Base64URL, full 32 bytes, canonical encoding.
- [ ] Full MAC is compared with an appropriate primitive, avoiding prefix checks or early-exit custom loops.
- [ ] HMAC key ID is a selector, not a trusted principal.
- [ ] Credential ACTIVE/RETIRING/REVOKED/wrong-audience/expiry states are enforced.
- [ ] Each client/key ID selects the exact secret version; never fall back to another key.
- [ ] Timestamp freshness relies on the server clock, with explicit future/past skew policies.
- [ ] Nonce is claimed only after valid MAC, preventing unauthenticated poisoning.
- [ ] Replay namespace explicitly specifies version/audience/key ID/nonce.
- [ ] Shared atomic replay authority uses a TTL long enough to cover the freshness window.
- [ ] Redis/KMS/registry outages or unknown replay claims never fail open.
- [ ] Multi-node/failover/replication consistency has explicit guarantees and real tests.
- [ ] Compromised secrets are revoked/rotated; timestamp+nonce do not stop a holder of a stolen secret from signing new requests.
- [ ] Business idempotency is not conflated with nonce replay protection.

### 25.5. Testing and Operations

- [ ] Independent RFC 4231 HMAC primitive fixtures exist.
- [ ] Golden canonical byte fixtures exist for protocol V1, not just signer and verifier sharing one helper function.
- [ ] `StepVerifier` tests exist for manager happy/failure/replay paths.
- [ ] `WebTestClient` tests exist for exchange, body replay, and security chain.
- [ ] Tests cover empty/max/max+1 body, cancel/error, and `DataBuffer` release.
- [ ] Ingress tests cover HTTP/1.1–HTTP/2 and raw duplicate headers.
- [ ] Proxy rewrite/host/authority/URI-encoding tests exist.
- [ ] Cross-client secret and cross-tenant denial tests exist.
- [ ] Registry outage, nonce store outage, and key rotation/revocation tests exist.
- [ ] Performance/load tests prove the event loop is not blocked.
- [ ] Logs are redacted, metrics have bounded cardinality, and request correlation IDs are trustworthy.
- [ ] An incident runbook exists and revocation is verified to take effect cluster-wide.

## 26. Hands-On Exercises

### Exercise 1 — Identifying ServerWebExchange Data

Create a `WebFilter` that observes method, `getURI().getRawPath()`, `getURI().getRawQuery()`, `getHeaders()`, and `getRequest().getId()`. Put a namespaced correlation ID into `exchange.getAttributes()` without logging signature/secret/body. Explain why this request data does not yet constitute an authenticated identity.

### Exercise 2 — Raw Query vs. Parsed Query

Send two URIs with queries `a=%2F&b=1` and `a=%2f&b=1`. Compare raw query against `getQueryParams()`. Decide whether the contract signs raw encoding or a canonical query representation; write golden fixtures and reject ambiguity.

### Exercise 3 — Duplicate Headers

Send `X-Key-Id: A3` and `x-key-id: B1`. Test that the adapter/WebFlux rejects when both values are present. Then test through a real ingress because a gateway may merge/drop duplicates before the backend sees them.

### Exercise 4 — Consumed Body

Write a filter that intentionally reads `exchange.getRequest().getBody()` and then calls the chain with the original exchange. Observe the handler receiving an empty body or error. Replace with `ServerHttpRequestDecorator` and verify the handler receives byte-for-byte payload B.

### Exercise 5 — Body Size and Release

Use `BoundedSignedBodyReplayWebFilter` with bodies of 0, 1, 65,536, and 65,537 bytes. Assert the response/processing status per contract and zero pooled-buffer leaks. Add a cancellation test after emitting partial chunks.

### Exercise 6 — Never Manually Subscribe

Create a `WebFilter` that calls `verifier.verify(exchange).subscribe()` and immediately calls `chain.filter(exchange)`. Use a controlled publisher to prove the handler can run before auth. Refactor to `flatMap`/`Mono.defer` so the handler runs only after a verified result.

### Exercise 7 — Converter and AuthenticationWebFilter

Implement `HmacExchangeConverterV1`, place a bounded body replay adapter before the security chain, and add an `AuthenticationWebFilter` with an HMAC-only matcher. Ensure missing signed fields **fail** rather than falling back to permitted anonymous access.

### Exercise 8 — Exact Credential Lookup

Create keys A3/KA3 and B1/KB1. Compute HMAC using KA3 with key ID B1 and assert rejection; an unknown key ID with a valid tag under KA3 must still reject. Do not allow the manager to try multiple secrets to find a matching tag.

### Exercise 9 — Replay Across Multiple Pods

Run two WebFlux instances sharing a Redis replay authority. Send 100 concurrent copies of a signed request with nonce N. Verify at most one successful nonce claim under the configured guarantee; test primary failover/replication edge cases.

### Exercise 10 — Revoked Key with Valid MAC

Create a REVOKED credential whose secret an attacker may know; sign with a fresh timestamp/nonce. Confirm the manager rejects due to key policy rather than HMAC mismatch. Then rotate to a new independent key ID/secret.

### Exercise 11 — Tenant Authorization

Active key A3 signs a request whose payload targets a tenant B resource. HMAC and replay may pass, yet authorization must deny unless a trusted delegated grant exists. Explain why `X-Tenant-Id` having HMAC integrity does not grant authorization.

### Exercise 12 — Event-Loop Blocking

Create a fake registry with a blocking delay inside `flatMap`. Use load tests/BlockHound if appropriate and thread metrics to observe the impact. Replace with a reactive registry or isolate the blocking stage onto a bounded scheduler. Compare timeouts and throughput.

### Exercise 13 — Reactive Error Semantics

Have the credential registry return `Mono.empty()` (unknown key) or `Mono.error(...)` (outage) and the nonce store return `UNKNOWN`. Verify all cases fail closed while internal reason codes remain distinct. Never use `onErrorResume(... -> chain.filter(exchange))`.

### Exercise 14 — Gateway URI Rewrite

Client signs public path `/public/signed-api/orders` while backend sees `/signed-api/orders`. Choose the right signing boundary and test end-to-end; never try multiple canonical paths until the MAC matches.

### Exercise 15 — WebFlux SecurityContext

After a successful HMAC auth, read `ReactiveSecurityContextHolder.getContext()` in the handler. Follow with an invalid request B and verify none of A's identity leaks; test concurrent requests across Reactor schedulers.

### Exercise 16 — What WebTestClient Does Not Prove

A `WebTestClient.bindToApplicationContext` test passes with a valid JSON body. List at least five risks that still require real-server/ingress tests: HTTP framing, HTTP/2 authority, proxy rewrites, pooled `DataBuffer` lifecycle, distributed replay, and request cancellation.

## 27. Self-Check Questions

1. **What is ServerWebExchange?** The HTTP request/response and metadata of an exchange in Spring WebFlux.
2. **Does it automatically create an authenticated principal?** No; Spring Security/the verifier must authenticate per protocol.
3. **Where do you get the HTTP method?** `exchange.getRequest().getMethod()`.
4. **Where do you get the raw path/query?** `getRequest().getURI().getRawPath()/getRawQuery()` for the server-visible URI.
5. **Is the raw path in the exchange always the original bytes from the Internet?** No; a gateway may have rewritten it.
6. **Why not use `getQueryParams().toString()` by default for signing?** Parsing/decoding/ordering can differ from the raw signing contract.
7. **Does `getHeaders().getFirst()` guarantee a single header?** No; you must check multiplicity and ingress ambiguity.
8. **Does `getPrincipal()` have a value before authentication?** It can be empty; never treat caller headers as a principal.
9. **Does `getAttributes()` replace `ReactiveSecurityContextHolder`?** No; attributes are local metadata, not a trusted security identity.
10. **Should `getSession()` store HMAC auth across requests?** Typically per-request HMAC is stateless; define an explicit policy if sessions are used.
11. **What is WebFlux's request body?** `Flux<DataBuffer>`.
12. **Why not call `block()` in a WebFilter?** It can block the event loop and break reactive throughput/lifecycle.
13. **Why not call `subscribe()` and continue the chain?** Verification runs concurrently, errors fail to block the handler, and the body stream suffers contention.
14. **Does `DataBuffer` need to be released?** Yes, when a component takes ownership of a pooled buffer; e.g., a joined buffer is released after copying.
15. **What is the risk of `DataBufferUtils.join`?** Large memory buffering; requires a max size plus cancellation/error handling.
16. **What is `ServerHttpRequestDecorator` used for?** Wrapping/replacing the request view, such as replaying the body downstream.
17. **Does `exchange.mutate()` authenticate a request?** No; it only builds/adjusts an exchange view.
18. **How does `Flux.defer` help in body replay?** It creates a publisher/buffer per downstream subscription.
19. **What happens if the body is fully read by a filter without decorating?** The controller may receive an empty/unreadable body.
20. **Is a client-supplied body hash trustworthy?** No, unless the server recomputes it over raw bytes and binds it in the HMAC.
21. **How does `AuthenticationWebFilter` differ from Servlet `OncePerRequestFilter`?** It is a reactive Spring Security mechanism and does not use Servlet APIs.
22. **What does `ServerAuthenticationConverter` return?** An untrusted authentication request, typically as `Mono<Authentication>`.
23. **What does `ReactiveAuthenticationManager` do?** Verifies credentials and produces a trusted `Authentication` or signals failure.
24. **Is `Mono.empty` from a converter always an error?** Not in optional schemes; however, HMAC-required routes must not be bypassed.
25. **Can `Mono.empty` from the registry be treated as ACTIVE?** No; it represents an unknown key or an adapter error that must be handled.
26. **Is an in-pod replay store sufficient?** No, not for multi-pod HTTP admission.
27. **Does a valid HMAC automatically grant access to tenant B?** No; authorization must be checked.
28. **Should a REVOKED key with a valid tag be accepted?** No.
29. **Do timestamps and nonces stop an attacker who holds a stolen secret from creating new requests?** No; revocation/rotation is required.
30. **Does `MessageDigest.isEqual` prove the whole verifier is constant-time?** No; it is only a primitive for comparing MAC bytes.
31. **Can in-process `WebTestClient` replace raw HTTP gateway tests?** No.
32. **Does a body decorator provide exactly-once business effects?** No; business idempotency is separate.
33. **What if Redis nonce claim returns UNKNOWN?** Fail closed; do not run business logic.
34. **Why test async cancellation and pooled `DataBuffer` instances?** To avoid leaks, double subscriptions, or lost bodies when requests are cancelled.
35. **What is the most important takeaway?** Sign and verify the exact semantics of the request being executed, respect reactive body/context/lifecycle rules, and fail closed across every guard.

## 28. References and Further Reading

- **Spring Framework Reference — WebFlux / WebHandler API / WebFilter / ServerWebExchange.** HTTP reactive exchange and middleware.
- **Spring Framework API — ServerHttpRequestDecorator, ServerWebExchange.Builder, and DataBufferUtils.** Request decoration, mutable views, buffer ownership, and data flow.
- **Spring Framework Reference — WebFlux HTTP codecs, request body, streaming, and backpressure.** Limitations of full-body buffering.
- **Spring Security Reference — WebFlux Security / AuthenticationWebFilter / SecurityWebFilterChain.** Reactive authentication filters and request matching.
- **Spring Security API — ServerAuthenticationConverter, ReactiveAuthenticationManager, ReactiveSecurityContextHolder.** Primary extension points.
- **Reactor Reference Guide — Mono, Flux, Context, Backpressure, and StepVerifier.** Reactive composition and testing.
- **Spring Test — WebTestClient.** HTTP handler/filter integration tests.
- **Spring Data Redis Reactive API — ReactiveStringRedisTemplate and setIfAbsent with TTL.** Replay key admission primitive and failover limits.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Shared-secret MAC foundations.
- **RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors.** Independent known-answer tests.
- **RFC 9110, RFC 9112, RFC 9113 — HTTP semantics, HTTP/1.1, and HTTP/2.** Header/URI/message framing and proxy conversion.
- **RFC 3986 — URI Generic Syntax.** Percent-encoding and path/query representation in canonicalization.
- **OWASP API Security and Secrets Management guidance.** Authentication, tenant authorization, key rotation, and log hygiene.
- **Java SE 17 — javax.crypto.Mac, SecretKeySpec, MessageDigest.isEqual, Clock, HexFormat.** Crypto/time APIs used in the examples.

## 29. Summary

**ServerWebExchange is the centerpiece of HTTP reactive request processing**, not an authentication mechanism. It provides method, URI, headers, body publisher, response, exchange attributes, and request-scoped metadata so Spring WebFlux/Spring Security can build mechanisms such as HMAC request authentication.

For HMAC, the most critical decisions are: **aligning the signing boundary with the gateway/router**, strictly parsing key ID/timestamp/nonce/tag, signing the exact canonical bytes of method/URI/headers/raw body, **reading the body according to the reactive lifecycle**, replaying the exact bytes downstream with a decorator when needed, and never blocking the event loop or creating out-of-band subscriptions. `AuthenticationWebFilter` and `ReactiveAuthenticationManager` should manage authentication, while key policy, replay authority, tenant authorization, and business idempotency keep clear boundaries.

A request must only reach business logic when the HMAC tag matches the secret for the exact key ID, the credential is still valid, the timestamp is fresh, the nonce is claimed once, and the principal is authorized for the action/resource. These principles must be verified with **StepVerifier, WebTestClient, and real gateway/multi-node tests**, including empty bodies, request cancellations, revoked keys, Redis outages, and proxy-rewritten URIs.
