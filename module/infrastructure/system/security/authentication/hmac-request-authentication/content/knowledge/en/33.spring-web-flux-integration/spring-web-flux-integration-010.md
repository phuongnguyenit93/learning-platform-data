# How Do MVC and WebFlux Differ for HMAC HTTP Request Authentication?

## 1. Why Distinguish the Two Models?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, a client sends an HTTP request signed using HMAC with a shared secret. The server reconstructs a **canonical request** per the signing contract—potentially including HTTP method, URI/query, selected headers, body, or body digest—then checks the signature, validates timestamp/nonce against replay, looks up currently valid keys during rotation, and determines the client's access permissions.

These security requirements **do not change** when an application moves from Spring MVC to Spring WebFlux. However, the HTTP request path, how the body is read, how `SecurityContext` is managed, and how I/O operations are handled differ substantially. Bringing a `OncePerRequestFilter` or `ThreadLocal` habits verbatim from MVC to WebFlux frequently causes filters to run incorrectly, lost bodies, resource leaks, or event-loop blocking.

This lesson belongs to the **Spring WebFlux integration** chapter, topic **MVC vs. WebFlux Differences**. After studying it, you will be able to:

- Distinguish the request-processing models of Spring MVC and WebFlux without equating "MVC = synchronous" or "WebFlux = automatically faster."
- Choose the right filter chain, authentication components, security context, and testing tools for each stack.
- Design HMAC authentication that handles bodies safely on both Servlet and Reactive stacks.
- Identify where to implement secret lookup, signature comparison, nonce anti-replay, key rotation, and client/tenant authorization.
- Recognize real-world risks when integrating proxies/gateways or using blocking libraries in a reactive pipeline.

## 2. High-Level Comparison

| Criterion | Spring MVC | Spring WebFlux |
| --- | --- | --- |
| Primary HTTP foundation | Servlet API (`HttpServletRequest`, `HttpServletResponse`) | Reactive HTTP API (`ServerWebExchange`, `ServerHttpRequest`) |
| Typical controller | `@RestController` returning objects, `ResponseEntity`; supports async | `@RestController` returning objects or `Mono`/`Flux`; end-to-end reactive capabilities |
| I/O processing | Servlets typically use a thread per request; async modes exist | Reactor `Publisher`, non-blocking I/O when involved components support it |
| Custom filter | Servlet `Filter`, `OncePerRequestFilter` | `WebFilter`, `AuthenticationWebFilter` |
| Security chain | `HttpSecurity` → `SecurityFilterChain` | `ServerHttpSecurity` → `SecurityWebFilterChain` |
| Authentication manager | `AuthenticationManager`, `AuthenticationProvider` | `ReactiveAuthenticationManager` |
| Security context | `SecurityContextHolder`, typically `ThreadLocal`-backed by default | `ReactiveSecurityContextHolder` backed by Reactor `Context` |
| Principal in handler | `Principal`/`Authentication`; injectable via argument | Principal injectable via argument or read from reactive context |
| Accessing request body | Servlet `InputStream`/`Reader`; typically single-read | `Flux<DataBuffer>`; stream content has buffer lifecycles |
| HMAC replay protection | Atomic nonce store; may use synchronous libraries | Atomic nonce store; should use reactive/non-blocking APIs |
| HTTP/security testing | `MockMvc` | `WebTestClient` |
| Common HMAC mistakes | Filter drains body, duplicate registration, wrong filter order | Manual `subscribe()`, event-loop blocking, forgetting to release `DataBuffer`, lost reactive context |

**Two important notes:**

1. MVC also supports asynchronous programming, while WebFlux does not guarantee everything is non-blocking. Calling blocking JDBC, blocking REST clients, or `Thread.sleep()` inside a reactive chain can still block the event loop.
2. WebFlux can run on Reactor Netty or a reactive-capable Servlet container. The core difference is the **programming model and I/O processing contract**, not just the web server name.

## 3. One HMAC Requirement, Two Request Paths

```mermaid
flowchart TD
    C["Client: HTTP request + HMAC signature"]
    C --> M["Spring MVC / Servlet"]
    C --> W["Spring WebFlux / Reactive"]
    M --> MF["SecurityFilterChain\n+ OncePerRequestFilter"]
    MF --> MM["AuthenticationManager\n+ AuthenticationProvider"]
    MM --> MS["SecurityContextHolder"]
    MS --> MC["DispatcherServlet / Controller"]
    W --> WF["SecurityWebFilterChain\n+ WebFilter / AuthenticationWebFilter"]
    WF --> WM["ReactiveAuthenticationManager"]
    WM --> WS["ReactiveSecurityContextHolder\n(Reactor Context)"]
    WS --> WC["DispatcherHandler / Handler"]
    MC --> B["Policy: authority + tenant + ownership"]
    WC --> B
```

In both branches, the **authentication component** must answer: which key signed the request, does the HMAC match the canonical bytes, is the timestamp valid, is the nonce unused, and is the key version still valid? Only then does **authorization** decide whether the client holds `ORDER_READ` or `ORDER_CREATE` and which tenant it may act upon.

For example, `partner-reporting` validly signs `POST /integrations/orders` but holds only `ORDER_READ`: the request **authenticated successfully** yet must still receive `403 Forbidden`. Conversely, a bad signature or replayed nonce fails **before** issuing a principal and typically returns `401 Unauthorized`.

## 4. MVC: Servlet Filters and Request-Bound Security Context

A common HMAC design on Spring MVC:

1. `OncePerRequestFilter` reads signing headers and request-target; if the contract signs the body, use a wrapper capable of replaying the body to the controller.
2. Construct an unauthenticated `Authentication` token carrying the request evidence.
3. Call `AuthenticationManager.authenticate(...)` so the provider verifies HMAC, timestamp, nonce, key, and loads client policies.
4. The provider returns an authenticated token containing the principal and server-side `GrantedAuthority` entries.
5. The filter places the token into `SecurityContextHolder` before handing off to security authorization/`DispatcherServlet`.

Core snippet of an MVC filter:

```java
// Excerpt from a OncePerRequestFilter; dependencies are application-defined.
@Override
protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain) throws ServletException, IOException {

    HttpServletRequest replayable = bodyWrapperFactory.wrap(request);
    Authentication verified;

    try {
        HmacSignedRequest signed = parser.parse(replayable);
        Authentication candidate =
                HmacAuthenticationToken.unauthenticated(signed);
        verified = authenticationManager.authenticate(candidate);
    } catch (AuthenticationException ex) {
        SecurityContextHolder.clearContext();
        authenticationEntryPoint.commence(request, response, ex);
        return;
    }

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(verified);
    SecurityContextHolder.setContext(context);
    try {
        chain.doFilter(replayable, response);
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

This is an **illustrative** example assuming `HmacSignedRequest`, `HmacAuthenticationToken`, parser, and dependencies are implemented. The wrapper must cap body size, provide exact raw bytes to the verifier, and allow `@RequestBody` to re-read them. Creating the authenticated `Authentication` occurs only after full provider verification; the filter code itself never grants permissions.

Spring Security in MVC typically uses `SecurityContextHolder` on the request-handling thread. Actual context management still depends on security filters and async dispatches; never assume `ThreadLocal` propagates automatically across arbitrary `@Async` or thread-pool threads.

Specifically, `OncePerRequestFilter` only prevents duplicate execution **within a single servlet dispatch** by design; two HTTP requests carrying the same nonce remain two separate requests. True anti-replay must live inside the HMAC verifier and nonce store.

## 5. WebFlux: Reactive WebFilter and Reactor-Context Authentication

WebFlux uses `WebFilter`, accepting `ServerWebExchange` and returning `Mono<Void>`:

```java
public interface WebFilter {
    Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain);
}
```

In reactive security, there are two common options:

- **Prefer built-in components:** `AuthenticationWebFilter` combining `ServerAuthenticationConverter` and `ReactiveAuthenticationManager`. The converter extracts HMAC evidence from HTTP; the manager verifies and produces `Authentication`.
- **Custom `WebFilter` when special orchestration is required:** e.g., when needing to cap, read, and replay the body before computing the digest. The filter orchestrates the manager/verifier, writes `401`, and puts `Authentication` into the Reactor context.

If the application requires body signing, you cannot grab an `InputStream` and read synchronously as in Servlet. WebFlux's body is a `Flux<DataBuffer>`, which should generally be **consumed once** at the inspection point and then replayed from cached bytes with a size limit. Never call `subscribe()` manually inside a filter, because doing so spawns an independent subscription outside the lifecycle of the publisher the filter returns.

Safe pattern with `AuthenticationWebFilter`:

```java
AuthenticationWebFilter filter =
        new AuthenticationWebFilter(reactiveAuthenticationManager);

filter.setServerAuthenticationConverter(
        signedRequestConverter);
filter.setSecurityContextRepository(
        NoOpServerSecurityContextRepository.getInstance());
filter.setRequiresAuthenticationMatcher(
        new PathPatternParserServerWebExchangeMatcher(
                "/integrations/**"));
```

This assumes `signedRequestConverter` implements `ServerAuthenticationConverter`, returning `Mono<Authentication>` for an **unauthenticated token**, while `reactiveAuthenticationManager` returns `Mono<Authentication>` holding the authenticated result. If the signed body is read inside the converter, it must guarantee the body remains readable for the handler; Section 7 covers how to manage those bytes.

`AuthenticationWebFilter` can be configured with success/failure handlers and a security context repository. For per-request machine-to-machine HMAC, choose stateless behavior and never store authentication in a web session.

## 6. The Most Important Difference: Where `SecurityContext` Is Stored

### 6.1. MVC Typically Reads from `SecurityContextHolder`

```java
Authentication current = SecurityContextHolder
        .getContext().getAuthentication();
String clientId =
        ((HmacPrincipal) current.getPrincipal()).clientId();
```

In a standard MVC request, Spring Security manages context across the lifecycle of servlet filters. When using async processing, you must still follow Spring Security's context propagation mechanisms.

### 6.2. WebFlux Requires Reactor `Context`

In WebFlux, processing stages can switch threads when publishers are subscribed or schedulers change. Saving authentication to a thread-local via `SecurityContextHolder.setContext(...)` inside a `WebFilter` **does not guarantee** downstream will see that authentication.

```java
Authentication verified = /* authenticated result */;

return chain.filter(exchange)
        .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(verified));
```

In a reactive service, read the principal from the context:

```java
public Mono<OrderDto> findOrder(String orderId) {
    return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(auth -> (HmacPrincipal) auth.getPrincipal())
            .flatMap(principal ->
                    orderRepository.findByIdAndTenantId(
                            orderId, principal.tenantId()))
            .map(OrderDto::from);
}
```

`OrderDto`, `HmacPrincipal`, and repository are business examples. Queries must use the tenant from the **verified principal**. If authentication/context is absent, reject the flow per policy; never substitute a client-sent tenant.

**Reactor Context is not a global variable**; values are attached to the subscription. Switching threads via normal reactive operators preserves Reactor Context, whereas calling APIs outside the reactive chain or spawning a new subscription without carrying context breaks the link.

## 7. Reading and Re-Creating the Body: How Servlet Differs from Reactive

### 7.1. MVC: Caching Bytes with a Servlet Wrapper

If an MVC filter exhausts `request.getInputStream()`, `@RequestBody` may have no data left. You need an `HttpServletRequestWrapper` holding a body copy and serving `ServletInputStream`/`getReader()` from that copy. `ContentCachingRequestWrapper` caches only bytes already read; by itself it **does not automatically guarantee** replaying the stream once the filter has consumed the entire body.

### 7.2. WebFlux: `DataBuffer` Requires an Explicit Lifecycle

In WebFlux, the body is `Flux<DataBuffer>`. To hash a small full body, aggregate buffers up to a limit using `DataBufferUtils.join(...)`, extract bytes, and release the original buffer. After verification, use `ServerHttpRequestDecorator` to supply a fresh body downstream.

Example bounded body-reading helper:

```java
static Mono<byte[]> readBody(ServerHttpRequest request, int maxBytes) {
    return DataBufferUtils.join(request.getBody(), maxBytes)
            .map(buffer -> {
                try {
                    byte[] bytes = new byte[buffer.readableByteCount()];
                    buffer.read(bytes);
                    return bytes;
                } finally {
                    DataBufferUtils.release(buffer);
                }
            })
            .defaultIfEmpty(new byte[0]);
}
```

`DataBufferUtils.join(publisher, maxBytes)` rejects total data exceeding the configured cap, preventing unbounded RAM caching. On `DataBufferLimitException`, the endpoint should return `413 Payload Too Large` or an explicitly defined response. Never collapse all I/O or system errors into `401`.

Creating a decorator to replay the body from cached bytes:

```java
static ServerHttpRequest replayableRequest(
        ServerWebExchange exchange, byte[] body) {

    return new ServerHttpRequestDecorator(exchange.getRequest()) {
        @Override
        public Flux<DataBuffer> getBody() {
            return Flux.defer(() -> Flux.just(
                    exchange.getResponse().bufferFactory()
                            .wrap(body.clone())));
        }
    };
}
```

`Flux.defer(...)` allocates a fresh `DataBuffer` on subscription, avoiding reusing an already-consumed/released buffer. Then:

```java
ServerHttpRequest replay = replayableRequest(exchange, cachedBody);
ServerWebExchange downstream =
        exchange.mutate().request(replay).build();

// After verification: pass downstream into the chain.
return chain.filter(downstream)
        .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(verified));
```

These snippets are **illustrative steps combined inside a single `WebFilter`**, not three independent filters. You must ensure **the exact same byte array** is used to compute the body digest and passed to the controller; if the controller processes different data from what was signed, HMAC integrity becomes meaningless.

Caching the entire body is intentionally bounded: for large uploads, streaming, multipart, or infinite streams, aggregating all bytes wastes RAM and can break backpressure. Those cases require a dedicated chunk-signing or streaming-digest protocol with an explicit contract; never arbitrarily use `join` for every request.

## 8. Custom WebFilter Example for Body-Signed HMAC Authentication

The following example connects the reactive steps. Assume the application defines:

```java
record HmacPrincipal(String clientId, String tenantId) {}
record VerifiedHmacClient(String clientId, String tenantId) {}
record ClientPolicy(Set<String> authorities) {}

// Reader builds HMAC evidence per byte-level contract.
interface HmacEvidenceReader {
    HmacEvidence read(ServerWebExchange exchange, byte[] body);
}

// Verifier must check key, signature, timestamp, nonce before emitting identity.
interface ReactiveHmacVerifier {
    Mono<VerifiedHmacClient> verify(HmacEvidence evidence);
}

interface ReactiveClientPolicyStore {
    Mono<ClientPolicy> findActive(String clientId, String tenantId);
}
```

`HmacEvidence` is an application data type carrying key ID, signature bytes, timestamp, nonce, and canonical bytes; it is **untrusted** immediately after parsing. The reader never grants permissions. The verifier emits `VerifiedHmacClient` only upon success, and otherwise returns `Mono.error(new BadCredentialsException(...))` or a suitable `AuthenticationException`; never return `Mono.empty()` to signify success.

Core implementation:

```java
public final class HmacWebFilter implements WebFilter {
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final HmacEvidenceReader reader;
    private final ReactiveHmacVerifier verifier;
    private final ReactiveClientPolicyStore policies;

    public HmacWebFilter(
            HmacEvidenceReader reader,
            ReactiveHmacVerifier verifier,
            ReactiveClientPolicyStore policies) {
        this.reader = reader;
        this.verifier = verifier;
        this.policies = policies;
    }

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        return readBody(exchange.getRequest(), MAX_BODY_BYTES)
                .flatMap(body -> {
                    ServerHttpRequest replay =
                            replayableRequest(exchange, body);
                    ServerWebExchange downstream =
                            exchange.mutate().request(replay).build();

                    Mono<Authentication> authenticate = Mono.defer(() -> {
                        HmacEvidence evidence =
                                reader.read(downstream, body);

                        return verifier.verify(evidence)
                                .switchIfEmpty(Mono.error(
                                        new BadCredentialsException(
                                                "Invalid HMAC request")))
                                .flatMap(client ->
                                        policies.findActive(
                                                client.clientId(),
                                                client.tenantId())
                                                .switchIfEmpty(Mono.error(
                                                        new BadCredentialsException(
                                                                "Invalid client")))
                                                .map(policy -> (Authentication)
                                                        UsernamePasswordAuthenticationToken
                                                                .authenticated(
                                                                        new HmacPrincipal(
                                                                                client.clientId(),
                                                                                client.tenantId()),
                                                                        null,
                                                                        policy.authorities()
                                                                                .stream()
                                                                                .map(SimpleGrantedAuthority::new)
                                                                                .toList())));
                    });

                    return authenticate
                            .onErrorResume(AuthenticationException.class,
                                    error -> unauthorized(exchange)
                                            .then(Mono.<Authentication>empty()))
                            .flatMap(auth -> chain.filter(downstream)
                                    .contextWrite(
                                            ReactiveSecurityContextHolder
                                                    .withAuthentication(auth)));
                })
                .onErrorResume(DataBufferLimitException.class, error -> {
                    exchange.getResponse().setStatusCode(
                            HttpStatus.PAYLOAD_TOO_LARGE);
                    return exchange.getResponse().setComplete();
                });
    }

    private Mono<Void> unauthorized(ServerWebExchange exchange) {
        exchange.getResponse().setStatusCode(HttpStatus.UNAUTHORIZED);
        return exchange.getResponse().setComplete();
    }

    // readBody(...) and replayableRequest(...) from Section 7.
}
```

Java/Spring/Reactor `import` statements are omitted for readability. `MAX_BODY_BYTES` is an illustrative value and must be chosen based on API limits and real resources. The filter isolates catching `AuthenticationException` to the **authentication publisher**, preventing downstream controller errors from accidentally turning into HMAC authentication failures. Production systems should add observability, error mapping, timeouts, cancellation handling, and body-limit testing.

This is a **custom `WebFilter` approach**, not mandatory in WebFlux. If special body intervention is unnecessary, consider `AuthenticationWebFilter` with `ServerAuthenticationConverter` and `ReactiveAuthenticationManager` because success/failure hooks and context management come built in.

## 9. Registering the Security Chain per Stack

### 9.1. Spring MVC: `HttpSecurity`

```java
@Bean
SecurityFilterChain mvcHmacSecurity(
        HttpSecurity http,
        HmacOncePerRequestFilter hmacFilter) throws Exception {
    return http
            .securityMatcher("/integrations/**")
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers(HttpMethod.GET, "/integrations/orders/**")
                        .hasAuthority("ORDER_READ")
                    .requestMatchers(HttpMethod.POST, "/integrations/orders")
                        .hasAuthority("ORDER_CREATE")
                    .anyRequest().denyAll())
            .addFilterBefore(
                    hmacFilter, UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

### 9.2. Spring WebFlux: `ServerHttpSecurity`

```java
@Bean
SecurityWebFilterChain webFluxHmacSecurity(
        ServerHttpSecurity http,
        HmacEvidenceReader reader,
        ReactiveHmacVerifier verifier,
        ReactiveClientPolicyStore policies) {

    // Instantiate directly inside the chain to avoid auto-registration as a global WebFilter.
    HmacWebFilter hmacFilter =
            new HmacWebFilter(reader, verifier, policies);

    return http
            .securityMatcher(
                    new PathPatternParserServerWebExchangeMatcher(
                            "/integrations/**"))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                    NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(exchanges -> exchanges
                    .pathMatchers(HttpMethod.GET, "/integrations/orders/**")
                        .hasAuthority("ORDER_READ")
                    .pathMatchers(HttpMethod.POST, "/integrations/orders")
                        .hasAuthority("ORDER_CREATE")
                    .anyExchange().denyAll())
            .addFilterAt(
                    hmacFilter, SecurityWebFiltersOrder.AUTHENTICATION)
            .build();
}
```

With `AuthenticationWebFilter`, substitute the configured converter/manager authentication filter for the custom `HmacWebFilter` inside `addFilterAt(...)`. **Do not add both for the same request** if both verify HMAC, avoiding reading the body, checking the nonce, or creating authentication twice.

Both configurations scope to `/integrations/**`, enforce authority rules, and deny undeclared endpoints. Other endpoints need appropriate security chains. When an application defines multiple chains, verify route coverage and matcher ordering.

Disabling CSRF applies only if machine-to-machine APIs do not rely on browser cookies/sessions for authentication. For web apps using cookies, evaluate CSRF independently. Choosing stateless sessions does not mean skipping nonces: HMAC nonces must still be retained long enough to prevent replays.

**Different configuration pitfalls:** An MVC `Filter` bean can be registered additionally by Spring Boot on the servlet container outside `SecurityFilterChain`. In WebFlux, a `WebFilter` bean can likewise join the global WebFlux filter chain outside `SecurityWebFilterChain`. Register the HMAC filter **exactly once** at the proper security layer to avoid double authentication and replay false positives.

## 10. Blocking I/O: The Decisive Factor When Choosing WebFlux

HMAC-SHA-256 on small payloads is mainly CPU work, whereas real-world authentication typically requires I/O:

- Looking up secrets and key states in a secret registry.
- Resolving key → client → tenant mappings and authorities.
- Writing nonces into a shared store atomically to prevent replays.
- Querying tenant data and executing business operations.

In Spring MVC, calling blocking libraries (such as JDBC) is the familiar model, though thread pools, timeouts, and connections must still be managed to avoid resource exhaustion.

In WebFlux, `ReactiveHmacVerifier` and repositories should use non-blocking I/O clients (such as reactive Redis or R2DBC where suitable). Avoid:

```java
// WRONG on event loop: block() stalls the thread serving reactive pipelines.
ClientPolicy policy = policyMono.block();
Thread.sleep(100);
```

If forced to integrate legacy blocking libraries, isolate them onto a dedicated blocking scheduler with resource limits:

```java
Mono<ClientPolicy> policy = Mono.fromCallable(
        () -> legacyBlockingPolicyStore.load(clientId))
        .subscribeOn(Schedulers.boundedElastic());
```

`boundedElastic()` is a compatibility bridge when full I/O cannot yet become reactive; it does not turn blocking operations into non-blocking ones. You still need timeouts, pool/queue caps, and overload handling.

Do not pick WebFlux merely because "we need high HMAC request volume." If all storage, auth providers, and business logic are blocking, MVC can be simpler and more predictable. WebFlux shines when concurrent I/O is non-blocking end-to-end and the team understands Reactor.

## 11. Timestamp, Nonce, and Key Rotation: Shared Security Principles

| HMAC Control | MVC | WebFlux |
| --- | --- | --- |
| Signature comparison | Build canonical bytes and HMAC-SHA-256; compare bytes safely | Identical contract and algorithm |
| Timestamp | Inject `Clock`; reject requests outside window | Inject `Clock`; avoid inconsistent time reads |
| Nonce | Atomic unique write per client/key with sufficient TTL | Identical logic; prefer reactive driver to avoid blocking |
| Key rotation | Look up active `keyId`/version; revoke old keys | Same as MVC; requires reactive cache invalidation |
| Authorization | `GrantedAuthority` + tenant/ownership checks | Identical policy; context via Reactor |
| Responses | `401` for invalid HMAC, `403` for missing permission | Same semantics, different response handlers |

A secure nonce store must perform an **atomic insert-if-absent** operation rather than "read then insert" under concurrent requests. Nonce scope and TTL must align with key/client policy and the timestamp window. In multi-node deployments, per-instance local caches cannot prevent cluster-wide replays.

During key rotation, two key versions can remain valid during an overlap window. Each key must map to the proper client/tenant policy, with expiration and revocation controls. Rotating a key does not grant extra permissions; key revocation or authority updates must use a cache policy preventing subsequent requests from retaining stale permissions.

## 12. Proxies/Gateways and the Canonical Request Contract

A client may sign a request as:

```text
POST /public-api/orders?region=vn
Host: partner.example.test
X-Timestamp: ...
X-Nonce: ...
SHA256(raw-body): ...
```

Yet the backend API receives:

```text
POST /integrations/orders?region=vn
Host: internal-order-service
```

If method, URI, `Host`, or signed headers are altered by a gateway, client and backend will construct two different canonical requests. This discrepancy affects **both MVC and WebFlux**.

The fix is to define clearly:

1. Whether the signature protects the pre-gateway or post-gateway request-target, and which component verifies it.
2. Who is permitted to normalize path/query/`Host`/signed headers, and how ordering, percent-encoding, and duplicate values are handled.
3. Which `Forwarded`/`X-Forwarded-*` headers the backend trusts; the gateway must strip caller-supplied headers before re-setting them per policy.
4. Whether the body is signed over raw bytes before or after content decoding, compression, or transformation; if transformed post-signing, who re-verifies.
5. Testing through a real gateway, rather than relying solely on `MockMvc` or `WebTestClient` simulated URLs.

Never rely on controller path variables or `request.toString()` to construct canonical bytes. You need an independent contract, client/server test vectors, and well-defined trust boundaries.

## 13. Testing: `MockMvc` or `WebTestClient`?

### 13.1. MVC with `MockMvc`

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class HmacMvcTest {
    @Autowired MockMvc mockMvc;

    @Test
    void unsignedRequestIsRejected() throws Exception {
        mockMvc.perform(get("/integrations/orders/O-1"))
                .andExpect(status().isUnauthorized());
    }
}
```

`MockMvc` exercises Servlet filters, Spring Security, and MVC controllers in-process when the security chain is properly wired. Never set `addFilters=false` when testing HMAC authentication. Avoid `@WithMockUser` for signature tests: that annotation supplies mock authentication and masks verifier/filter bugs.

### 13.2. WebFlux with `WebTestClient`

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class HmacWebFluxTest {
    @Autowired WebTestClient webTestClient;

    @Test
    void unsignedRequestIsRejected() {
        webTestClient.get()
                .uri("/integrations/orders/O-1")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
```

With `RANDOM_PORT`, tests send real HTTP to the running test server, exercising both the reactive HTTP stack and security chain. In `@WebFluxTest` slice tests, import the security config, verifier/manager, and required beans if testing real HMAC verification.

### 13.3. Shared Test Matrix

| Case | Expected in MVC and WebFlux |
| --- | --- |
| Valid signature, fresh nonce, active key, sufficient permission | Succeeds, exact data and tenant |
| Missing signature or bad HMAC | `401`, does not reach business logic |
| Timestamp outside window | `401` |
| Re-sending the same nonce | Second request gets `401`, no second side effect |
| Two concurrent requests with the same nonce | At most one accepted per replay policy |
| Client signs validly yet lacks authority | `403`, forbidden operation does not run |
| Client A with `ORDER_READ` reads order of tenant B | `403` or `404` per policy, no data leaked |
| Signed body, header, or path modified | `401` |
| Old key still valid during rotation | Authenticates per active client policy |
| Revoked key | `401` per revocation timing and cache policy |
| Body exceeds cache limit | `413` or specified status |
| Proxy modifies request-target or signed header | Verified per contract or safely rejected |

Beyond status codes, tests must assert that services **execute no side effects** when authentication or authorization fails. For WebFlux, add tests confirming the body replays intact after the verifier reads it and no `DataBuffer` leaks occur; for MVC, verify `@RequestBody` still reads the body intact after the servlet filter.

## 14. Common Mistakes When Moving from MVC to WebFlux

| MVC Habit | Problem in WebFlux | Fix |
| --- | --- | --- |
| Copying `OncePerRequestFilter` | Servlet filter does not fit WebFlux's filter contract | Use `WebFilter` or `AuthenticationWebFilter` |
| Calling `SecurityContextHolder.getContext()` in reactive services | Current thread does not represent the entire subscription | Use `ReactiveSecurityContextHolder` |
| Calling `Mono.block()` to fetch keys/policies/nonces | Stalls event loop and collapses throughput | Use reactive clients or offload blocking to a scheduler |
| Reading `Flux<DataBuffer>` and skipping release | Leaks pooled buffers and increases memory pressure | Release per lifecycle using `DataBufferUtils` |
| Calling `subscribe()` inside a filter to authenticate | Spawns a detached flow; request may proceed before verification | Compose publishers with `flatMap`; return `Mono<Void>` |
| Reading the body then forwarding the original request | Controller has no body left to read | Use `ServerHttpRequestDecorator` replaying verified bytes |
| Using a local nonce cache | Fails to block replays across load-balanced instances | Shared store with atomic insert-if-absent |
| Granting roles from client headers | Clients can self-escalate privileges | Fetch authorities from server registry post-auth |
| Returning `403` for all errors | Conflates auth failure with missing permissions | `401` for invalid credentials; `403` for lacking permissions |
| Testing only with `WebTestClient` against backend URIs | Misses gateway transformations | Run E2E through proxy plus canonical test vectors |

**An easy point of confusion:** `AuthenticationWebFilter` does not compute HMAC signatures itself. It only provides the framework to intercept authentication requests, invoke `ReactiveAuthenticationManager`, handle success/failure, and populate context. The HMAC verifier, nonce store, key rotation, and policy remain components the application must build.

## 15. Hands-On Exercise: One Signing Contract Across Two Stacks

Suppose an API exposes two endpoints:

- `GET /integrations/orders/{id}` requiring authority `ORDER_READ`.
- `POST /integrations/orders` requiring authority `ORDER_CREATE`.

Two clients:

- `reporting-client` in `tenant-a`, holding `ORDER_READ`.
- `fulfillment-client` in `tenant-b`, holding `ORDER_READ` and `ORDER_CREATE`.

Requirements:

1. Write a **framework-independent signing contract** specifying method, raw path/query, signed headers, timestamp, nonce, body digest, and encoding.
2. Create HMAC test vectors including at least an empty-body GET and a JSON-body POST; feed the exact same vectors to both MVC and WebFlux verifiers.
3. In MVC, use `OncePerRequestFilter`, `AuthenticationManager`, and `SecurityContextHolder`. In WebFlux, use `WebFilter`/`AuthenticationWebFilter`, a reactive manager, and Reactor Context.
4. Use a nonce store with atomic writes and TTL. In WebFlux, ensure store access never blocks the event loop.
5. Verify the controller reads the intact body after digest computation in both models.
6. Test bad signatures (`401`), missing `ORDER_CREATE` (`403`), nonce replays (`401`), cross-tenant reads (`403/404`), key rotation, and key revocation.
7. Send real requests through a gateway that rewrites paths or modifies signed headers; verify the contract or align the signature verification point to the designed boundary.

### Analysis Questions

**Question 1:** If every secret registry and data library uses blocking JDBC, should you pick WebFlux simply for higher theoretical throughput? Point out where the event loop would block and the cost of swapping libraries.

**Question 2:** Why can `SecurityContextHolder` inside a reactive service fail even if it passes simple tests? Explain the relationship between threads, subscriptions, and Reactor Context.

**Question 3:** Why must `DataBufferUtils.join(...)` enforce a limit when computing the HMAC of a request body? Describe the risk when many clients upload large bodies concurrently.

**Question 4:** Why do neither MVC's `OncePerRequestFilter` nor WebFlux's `WebFilter` prevent replays on their own? Give a correct nonce-store design for multi-instance deployments.

**Question 5:** A request is validly signed yet the client is denied order creation; should the server return `401` or `403`? Explain the boundary between authentication and authorization.

## 16. Takeaways

Spring MVC and Spring WebFlux can enforce **the exact same HMAC authentication contract** using two different integration mechanisms: MVC relies on Servlet filters/`SecurityFilterChain` and typically thread-bound context; WebFlux relies on reactive `WebFilter`/`SecurityWebFilterChain`, publishers, and Reactor Context. In WebFlux, pay special attention to reading/replaying bodies via `DataBuffer`, never blocking the event loop, and keeping context bound to the subscription.

Regardless of stack, security still rests on **consistent canonical requests, exact HMAC verification, timestamp/nonce anti-replay, key lifecycle management, server-side authority policies, and tenant/ownership checks**. Choosing MVC or WebFlux should depend on your actual I/O model, dependencies, and operational maturity; a framework is no substitute for sound authentication and authorization design.
