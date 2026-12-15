# HMAC with WebFlux: Authenticating HTTP Requests in Reactive Flows

## 1. Problem Statement and Desired Outcomes

**Spring WebFlux integration** is the integration of HMAC authentication into an HTTP application running on the reactive model. In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the system verifies signatures generated from a **shared secret** and a **canonical request** according to the client-server contract; at the same time, it protects against replay using timestamps/nonces, supports key rotation, verifies proxy/gateway effects, and separates authentication from authorization.

For example: a partner calls `POST /api/signed/payments` to create a transaction. Only requests with a valid HMAC signature, within the allowed time window, using a nonce that has never been accepted before, and associated with a client having appropriate permissions are allowed to reach the business handler.

After this lesson, learners will be able to:

1. Point out the differences when implementing HMAC between Spring MVC/Servlet and Spring WebFlux.
2. Correctly choose `WebFilter`, `SecurityWebFilterChain`, `ReactiveSecurityContextHolder`, and Spring Security reactive handlers.
3. Read and verify a signed body in a **size-bounded** manner, without losing the body for downstream handlers or leaking `DataBuffer` instances.
4. Design an asynchronous verifier for key lookup and nonce store, ensuring **atomic replay protection** and fail-closed rejection when safe verification is not possible.
5. Test signatures, authorization, concurrency, key rotation, and proxy/gateway behavior using `WebTestClient`.

> Scope: the code snippets illustrate how to wire HMAC into WebFlux/Spring Security 6 on Java 17+. The canonical formula, set of signed headers, signature encoding, skew, nonce TTL, and key policy **must be standardized in the specific API contract**. "HMAC" by itself does not define a uniform HTTP protocol for every application.

## 2. Where Do HMAC and WebFlux Meet?

In Servlet, a filter receives `HttpServletRequest`, typically processes on a single thread, and may have synchronous read points. In WebFlux, a request is represented via `ServerWebExchange`; the body is a `Flux<DataBuffer>`, and an asynchronous operation returns a `Mono` or `Flux`. You cannot take a Servlet code pattern as-is and call `block()` to read the body or query Redis on the event loop.

| Topic | Servlet / Spring MVC | Spring WebFlux |
|---|---|---|
| Web filter | `Filter`, `OncePerRequestFilter` | `WebFilter`; or `AuthenticationWebFilter` when using Spring Security |
| Request object | `HttpServletRequest` | `ServerHttpRequest` inside `ServerWebExchange` |
| Reading the body | `ServletInputStream` | `Flux<DataBuffer>` consumed via a publisher |
| Security context | `SecurityContextHolder`, typically thread-based | `ReactiveSecurityContextHolder` via **Reactor Context** |
| Key/nonce store | Can use synchronous APIs | Should use a reactive client, e.g., reactive Redis |
| Completing the response | Write the response inside the filter | Return a `Mono<Void>` representing completion of writing the response |

Typical authentication flow:

~~~mermaid
flowchart TD
    A[HTTP request enters WebFlux] --> B{Belongs to an HMAC-required route?}
    B -- No --> C[Other security chain / route]
    B -- Yes --> D[Limit and collect body into byte array]
    D -- Exceeds limit --> E[413, stop flow]
    D -- Valid --> F[Read key ID, timestamp, nonce, signature]
    F --> G[Look up key and verify canonical HMAC]
    G -- Invalid / missing / expired --> H[401, stop flow]
    G -- Valid --> I[Atomically claim nonce in replay store]
    I -- Duplicate nonce --> H
    I -- Nonce store error --> J[503, stop flow]
    I -- Claim succeeded --> K[Put Authentication into Reactor Context]
    K --> L{Has access permission?}
    L -- No --> M[403 Forbidden]
    L -- Yes --> N[Business handler receives replayed body]
~~~

**HMAC authenticates** that the sender is authorized to use the secret corresponding to the key ID; **authorization** checks whether the authenticated principal is allowed to access the specific resource/action. A valid signature alone does not guarantee the `payments:write` permission.

## 3. Defining a Sample Signing Contract

Suppose the API agrees on:

~~~http
POST /api/signed/payments?source=partner HTTP/1.1
Content-Type: application/json
X-Key-Id: client-a-2026-11
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: 1bfae351-8dc8-4724-8fd3-f931062c20f7
X-Signature: <base64-of-32-byte-hmac>

{"amount":125000,"currency":"VND"}
~~~

An **illustrative-only** canonical string can consist of lines in a fixed order:

~~~text
HMAC-V1
POST
/api/signed/payments
source=partner
client-a-2026-11
2026-11-28T03:15:00Z
1bfae351-8dc8-4724-8fd3-f931062c20f7
<sha256-hex-of-original-body>
~~~

With this contract, both client and server compute:

~~~text
bodyHash = hex(SHA-256(originalBodyBytes))
canonical = joinWithNewline(
    "HMAC-V1", uppercaseMethod, rawPath, rawQueryOrEmpty,
    keyId, timestamp, nonce, bodyHash
)
signature = Base64(HMAC-SHA256(secretBytes, UTF8(canonical)))
~~~

The signed input is **bound to the key ID, method, path/query, timestamp, nonce, and body**. The example does not sign `Content-Type`; if this header affects how the request is interpreted, it must be added to the signing contract with specific canonicalization rules. Similarly, do not arbitrarily convert `rawQuery` into a map and sort it if the client signs the verbatim raw query. If you want to normalize/sort query parameters, percent-encoding, duplicate keys, spaces, case sensitivity, and ordering must be clearly defined on both sides.

For APIs passing through a gateway, `rawPath` and `rawQuery` at the verification point may differ from the data the client actually signed. Public paths, rewritten prefixes, the `Host` header, and forwarded headers must be handled according to a clear **trust boundary** policy; do not directly trust `X-Forwarded-*` headers from the Internet to substitute for the signed portion.

### Minimum Security Constraints

- A separate secret per client/key ID, stored in a secret management system; accept only allowed algorithms and versions, and never trust an algorithm parameter chosen by the request itself.
- Timestamps in a uniform format (e.g., ISO-8601 UTC); reject if malformed or outside the skew window. A ±5-minute window is only a **configuration example**, not a default of HMAC.
- Nonces must be unique within the defined scope (usually client/key) throughout the period a request can be accepted; claiming a nonce must be atomic.
- Signatures must be decoded with the proper encoding, length-bounded, and compared using a function that reduces timing side-channel leaks, such as `MessageDigest.isEqual` on two byte arrays.
- Communication must still use **HTTPS/TLS**: HMAC does not replace transport-channel encryption.

## 4. Designing the Integration with Reactive Spring Security

Spring Security for WebFlux operates with `SecurityWebFilterChain`, in which filters run in `SecurityWebFiltersOrder`. There are two implementation approaches:

**Using built-in Spring Security components:** configure `AuthenticationWebFilter`, `ServerAuthenticationConverter`, and `ReactiveAuthenticationManager`. The converter transforms the request into an unauthenticated token; the manager verifies the HMAC; success/failure handlers process the outcome. This approach fits well if request conversion does not lose the body and re-supplying the body to downstream handlers is already designed.

**Using a controlled custom filter:** write a `WebFilter` dedicated to HMAC routes, capture the body with a size limit, invoke a reactive verifier, restore the body via `ServerHttpRequestDecorator`, attach `Authentication` to the Reactor Context, and return error responses if invalid. The complete example below uses this approach to highlight body streaming constraints and processing order.

When choosing either approach, clearly define each component's responsibility:

| Component | Responsibility |
|---|---|
| `WebFilter` / `AuthenticationWebFilter` | Trigger verification on HMAC-required routes, compose reactive steps, halt invalid requests |
| `ReactiveHmacVerifier` | Build canonical string, verify key/signature/timestamp/nonce, return a trusted principal |
| `ServerAuthenticationEntryPoint` | Respond when unauthenticated, typically 401 |
| `ServerAccessDeniedHandler` | Respond when authenticated but lacking authority, typically 403 |
| `SecurityWebFilterChain` | Select routes, order filters, configure authorization |
| `ReactiveSecurityContextHolder` | Carry authentication along the Reactor Context during execution |

**Do not use `ThreadLocal`-based `SecurityContextHolder.getContext()` as the authentication source in reactive code.** A single request can switch threads as the pipeline executes, whereas the Reactor Context travels with the subscription and is read by Spring Security in subsequent steps.

## 5. The Hardest Problem: The Body Is a Flux<DataBuffer>

Common pitfalls when computing an HMAC signature for a request with a body:

1. **The body is not a pre-available byte array.** `exchange.getRequest().getBody()` returns `Flux<DataBuffer>` and may only be consumable once from the network connection. If the filter reads it and forwards the original request as-is, the controller may have no body left to read.
2. **Do not collect the body unboundedly.** `DataBufferUtils.join(...)` needs a size limit so a large request cannot exhaust heap/pooled memory. Exceeding the limit should terminate with 413 or the status code specified by the contract.
3. **Buffer management:** when reading from the joined `DataBuffer`, you must release it using `DataBufferUtils.release(...)` according to the data lifecycle. When join errors or is cancelled, Spring handles the accumulated buffers per the method's contract.
4. **Replaying the body for downstream:** use `ServerHttpRequestDecorator` to return a new publisher for the captured body data; create a fresh `DataBuffer` on each subscription, avoiding sharing a single buffer whose read position has changed.
5. **Sign the exact original bytes:** hash the raw body bytes; do not parse JSON and re-serialize it (different field ordering, whitespace, escaping, or encoding will change the signature).

Some systems require signing multi-GB bodies: buffering the entire body into memory is **inappropriate**. In that case, you need a bounded streaming/spooling strategy, authenticating before performing side effects, or a separate pre-sent digest signing contract with a reliable binding mechanism. Do not "temporarily skip" body signing just because payloads are large.

## 6. End-to-End HMAC WebFilter Example

The following example uses Java 17+, Spring WebFlux, Spring Security 6, and Reactor. The verifier is separated so it can use a reactive key/nonce store (Section 7). `AuthenticationException` errors must be emitted as `Mono.error(...)` signals or thrown while the publisher is being subscribed to.

### 6.1. Verifier Contract

~~~java
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.security.core.Authentication;
import reactor.core.publisher.Mono;

public interface ReactiveHmacVerifier {
    // Success: authenticated Authentication with authorities from server-side data.
    // Invalid signature/header/timestamp/nonce: AuthenticationException.
    // Key/nonce store unavailable: AuthenticationServiceException.
    Mono<Authentication> verify(ServerHttpRequest request, byte[] rawBody);
}
~~~

A minimal error response utility without secret/key details:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class HmacProblemResponses {
    private HmacProblemResponses() {}

    public static Mono<Void> write(ServerWebExchange exchange, HttpStatus status) {
        var response = exchange.getResponse();
        if (response.isCommitted()) {
            return Mono.empty();
        }

        String title = switch (status) {
            case UNAUTHORIZED -> "Unauthorized";
            case FORBIDDEN -> "Forbidden";
            case SERVICE_UNAVAILABLE -> "Service Unavailable";
            case PAYLOAD_TOO_LARGE -> "Payload Too Large";
            default -> throw new IllegalArgumentException("Unexpected status");
        };

        byte[] content = ("{\"type\":\"about:blank\",\"title\":\""
                + title + "\",\"status\":" + status.value() + "}")
                .getBytes(StandardCharsets.UTF_8);

        response.setStatusCode(status);
        response.getHeaders().setContentType(MediaType.APPLICATION_PROBLEM_JSON);
        response.getHeaders().setCacheControl("no-store");
        response.getHeaders().setContentLength(content.length);
        if (status == HttpStatus.UNAUTHORIZED) {
            // HMAC is the scheme name agreed upon for this example API.
            response.getHeaders().set(
                    HttpHeaders.WWW_AUTHENTICATE, "HMAC realm=\"signed-api\"");
        }
        return response.writeWith(Mono.just(response.bufferFactory().wrap(content)));
    }
}
~~~

Per HTTP semantics, a **401** response should include `WWW-Authenticate` with a challenge for the resource. The `HMAC` scheme here is a **convention of the example API**, not a universal standard authentication scheme defined by Spring Security. A **403** response is for an authenticated principal that is not permitted. Do not return the expected signature, actual canonical string, or key/nonce status in the error body.

### 6.2. Capturing the Body, Authenticating, and Allowing Downstream Re-Reads

~~~java
import java.util.Arrays;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.web.server.ServerAuthenticationEntryPoint;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class HmacWebFilter implements WebFilter {
    private static final int MAX_BODY_BYTES = 1024 * 1024; // Example: 1 MiB.

    private final ReactiveHmacVerifier verifier;
    private final ServerAuthenticationEntryPoint entryPoint;

    public HmacWebFilter(
            ReactiveHmacVerifier verifier,
            ServerAuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
    }

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        // Bounded join; Mono.empty if the request has no body.
        Mono<byte[]> captured = DataBufferUtils.join(
                        exchange.getRequest().getBody(), MAX_BODY_BYTES)
                .map(HmacWebFilter::readAndRelease)
                .defaultIfEmpty(new byte[0])
                .onErrorResume(DataBufferLimitException.class, ex ->
                        HmacProblemResponses.write(
                                exchange, HttpStatus.PAYLOAD_TOO_LARGE)
                                .then(Mono.empty()));

        return captured.flatMap(bytes -> verifyAndContinue(exchange, chain, bytes));
    }

    private static byte[] readAndRelease(DataBuffer buffer) {
        try {
            byte[] body = new byte[buffer.readableByteCount()];
            buffer.read(body);
            return body;
        } finally {
            DataBufferUtils.release(buffer);
        }
    }

    private Mono<Void> verifyAndContinue(
            ServerWebExchange exchange, WebFilterChain chain, byte[] bytes) {

        // Each subscriber gets a fresh DataBuffer, while content is always the original bytes.
        ServerHttpRequest replayableRequest =
                new ServerHttpRequestDecorator(exchange.getRequest()) {
                    @Override
                    public Flux<DataBuffer> getBody() {
                        return Flux.defer(() -> Flux.just(
                                exchange.getResponse().bufferFactory().wrap(
                                        Arrays.copyOf(bytes, bytes.length))));
                    }
                };

        ServerWebExchange replayableExchange = exchange.mutate()
                .request(replayableRequest)
                .build();

        // Catch errors ONLY belonging to the authentication stage.
        Mono<Authentication> authenticated = Mono.defer(
                        () -> verifier.verify(exchange.getRequest(), bytes))
                .filter(Authentication::isAuthenticated)
                .switchIfEmpty(Mono.error(
                        new BadCredentialsException("Invalid HMAC request")))
                .onErrorResume(AuthenticationServiceException.class, ex ->
                        HmacProblemResponses.write(
                                exchange, HttpStatus.SERVICE_UNAVAILABLE)
                                .then(Mono.empty()))
                .onErrorResume(AuthenticationException.class, ex ->
                        entryPoint.commence(exchange, ex).then(Mono.empty()));

        // Only authenticated requests run the remaining chain.
        // contextWrite attaches the principal to the downstream Reactor Context.
        return authenticated.flatMap(authentication ->
                chain.filter(replayableExchange)
                        .contextWrite(ReactiveSecurityContextHolder
                                .withAuthentication(authentication)));
    }
}
~~~

Explanation of each design choice:

- `DataBufferUtils.join(body, MAX_BODY_BYTES)` aggregates the body while capping the total byte count; an empty body becomes `byte[0]` so requests without a payload are still authenticated. When the limit is exceeded, the pipeline sends 413 and **does not invoke the filter chain**.
- `readAndRelease` copies the data and then releases the joined buffer. Do not hold onto the `DataBuffer` after releasing it, and do not access its underlying memory again.
- `ServerHttpRequestDecorator` replays the body with a fresh buffer on every subscription; the controller continues to read the original payload. The 1 MiB limit here is only an example; the system must choose a limit based on capacity and the endpoint contract.
- `Mono.defer(...)` ensures synchronous errors thrown while calling the verifier also become reactive errors. The `AuthenticationServiceException` branch comes before `AuthenticationException` because it is a subclass that must return 503 instead of 401.
- `switchIfEmpty(...)` prevents the verifier from returning `Mono.empty()` and completing the request with no response. Success must return an actually authenticated `Authentication`, constructed by the verifier from trustworthy data.
- Both `onErrorResume` handlers are attached to the **authentication publisher** and sit **before** `chain.filter(...)`; they do not turn errors from downstream controllers or authorization filters into 401.
- No `block()`, manual `subscribe()`, or `ThreadLocal`. The framework manages the subscription and Reactor Context.

This example targets small/medium APIs with bounded bodies. If the same route carries long-lived streaming requests, large file uploads, or complex multipart data, a separate authentication path must be designed to avoid defeating streaming and holding entire payloads in heap. The body-forwarding mechanism must also be verified against other filters and web handlers present in the application.

## 7. Writing an Asynchronous Verifier: Keys, Signatures, and Replay

The filter above intentionally **does not** perform cryptography itself; the verifier must handle the signing contract. Logic pattern:

~~~text
verify(request, rawBody):
    requiredSingleHeaders = keyId, timestamp, nonce, signature
    validate header count, syntax, size, accepted algorithm/version
    validate timestamp with bounded clock skew
    canonical = canonicalV1(method, rawPath, rawQuery,
                            keyId, timestamp, nonce,
                            SHA256(rawBody))

    return keyRepository.findActiveKey(keyId)  // reactive, non-blocking
        .switchIfEmpty(BadCredentials)
        .flatMap(key -> {
            expected = HmacSHA256(key.secret, UTF8(canonical))
            supplied = decodeStrictBase64(signature)
            if !constantTimeEqual(expected, supplied):
                return Mono.error(BadCredentials)

            return nonceStore.claimOnce(key.clientId, key.id, nonce, ttl)
                .flatMap(claimed -> {
                    if !claimed:
                        return Mono.error(BadCredentials)  // replay
                    return Mono.just(
                        authenticatedPrincipal(key.clientId, key.authorities))
                })
        })
~~~

This is **pseudocode** to describe the steps; key lookup, nonce claiming, and error classification require concrete implementations. If code uses `Mac` in Java, you must create or initialize a separate `Mac` instance per operation (it is mutable and cannot be shared concurrently without synchronization). Example:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256 {
    private HmacSha256() {}

    public static boolean matches(
            byte[] secret, String canonical, byte[] suppliedSignature) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] expected = mac.doFinal(
                    canonical.getBytes(StandardCharsets.UTF_8));
            return MessageDigest.isEqual(expected, suppliedSignature);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC algorithm unavailable", e);
        }
    }
}
~~~

For signature encoding/length errors, return an authentication error before calling `matches`. Do not put raw signatures or shared secrets into logs. If the key store fails to respond, treat it as **unable to verify safely** and map it to `AuthenticationServiceException` so the filter returns 503; never allow through by default.

### Atomic Nonce Claiming with Reactive Redis

Replay protection **cannot** be implemented safely with a "check if nonce exists → if not, insert" pattern. Two requests with the same nonce can both observe "not present" and both get processed. With Redis, you can use the equivalent operation:

~~~text
SET hmac:nonce:<client-or-key-scope>:<hashed-nonce> 1 NX PX <ttl-ms>
~~~

This command creates the key only if it does not already exist and sets the time-to-live **in a single operation**. Example reactive API:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

public final class RedisNonceStore {
    private final ReactiveStringRedisTemplate redis;

    public RedisNonceStore(ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    public Mono<Boolean> claimOnce(
            String scopedNonceKey, Duration ttl) {
        // setIfAbsent(key, value, timeout) corresponds to SET NX + expiry.
        return redis.opsForValue()
                .setIfAbsent(scopedNonceKey, "1", ttl);
    }
}
~~~

In production code, `scopedNonceKey` must be constructed **server-side** from a trusted client/key identifier and a format-validated nonce; hash the nonce before assembling the key to avoid unusual values or leaking data through logs/monitoring. The Redis TTL must cover **the entire window during which an accepted request could be replayed and still appear valid**, including clock skew, time boundaries, and processing time. If using a symmetric ±5-minute acceptance window, a TTL of only 5 minutes from first receipt may not be enough; calculate it according to the specific policy with a safety margin.

Place nonce claiming **after the signature has been verified** so forged requests using arbitrary nonces cannot exhaust the store or block legitimate requests. Claiming and authorization verification are two separate steps: the nonce is recorded per policy once the signature is authenticated, even if the principal ultimately lacks the required authority (403).

If Redis or the nonce store fails, do not default to `false` or `true` in `onErrorReturn(...)`. Signal an infrastructure error, translate it to `AuthenticationServiceException`, halt the request, and return 503. Clients must not be encouraged to reuse a previously sent nonce: retries should generate a new timestamp/nonce/signature and use a separate **idempotency key** for transaction creation to avoid double payments.

### Managing Key Rotation

Each key ID needs server-side metadata: client/tenant, status, validity window, permissions, and revocation lifecycle. During key rotation, the server may accept multiple **currently valid** keys within a transition window per agreed policy. Do not iterate through all secrets until one matches the signature, and do not use a revoked key just because another key has not synced yet. A compromised shared secret must have a process for immediate revocation and invalidation at the key lookup layer.

**Reactor note:** Reactive Redis does not turn small cryptographic operations into network I/O; computing HMAC-SHA256 on a bounded body can usually run quickly inline in the pipeline. If you must use blocking APIs (legacy database drivers, blocking secret managers, file reads), switch to non-blocking APIs or isolate them on an appropriate scheduler; do not perform blocking I/O on the Netty event loop.

## 8. Wiring the WebFilter into SecurityWebFilterChain

Example configuring route `/api/signed/**` to require HMAC and check authority on the payment endpoint:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.ServerAuthenticationEntryPoint;
import org.springframework.security.web.server.authorization.ServerAccessDeniedHandler;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class SignedApiSecurityConfiguration {
    @Bean
    @Order(1)
    SecurityWebFilterChain signedApiChain(
            ServerHttpSecurity http,
            ReactiveHmacVerifier verifier) {

        ServerAuthenticationEntryPoint entryPoint =
                (exchange, failure) -> HmacProblemResponses.write(
                        exchange, HttpStatus.UNAUTHORIZED);
        ServerAccessDeniedHandler deniedHandler =
                (exchange, denied) -> HmacProblemResponses.write(
                        exchange, HttpStatus.FORBIDDEN);

        return http
                .securityMatcher(
                        new PathPatternParserServerWebExchangeMatcher("/api/signed/**"))
                .securityContextRepository(
                        NoOpServerSecurityContextRepository.getInstance())
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
                .exceptionHandling(exceptions -> exceptions
                        .authenticationEntryPoint(entryPoint)
                        .accessDeniedHandler(deniedHandler))
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers(HttpMethod.POST, "/api/signed/payments")
                        .hasAuthority("payments:write")
                        .anyExchange().authenticated())
                .addFilterAt(new HmacWebFilter(verifier, entryPoint),
                        SecurityWebFiltersOrder.AUTHENTICATION)
                .build();
    }
}
~~~

`securityMatcher` scopes this filter chain to signed routes. Remaining routes need one or more separate `SecurityWebFilterChain` beans configured according to the application's protection requirements. When multiple chains exist, verify `@Order` precedence, overlapping matchers, and default policies.

In this example, disabling CSRF and the session repository is only appropriate for stateless machine-to-machine APIs that **do not rely on browser cookies** for authentication. Do not blindly apply this rule to WebFlux applications with browser sessions or other endpoints. If CORS is used, explicitly decide how to handle `OPTIONS` preflight requests; a valid preflight cannot carry the HMAC signature of the actual POST request in the usual way.

Do not register `HmacWebFilter` as a global `WebFilter` bean **at the same time** as adding that same instance to the security chain, to avoid running the filter twice. Instantiate it inside the security chain, or configure its scope explicitly so it does not accidentally intercept routes outside `/api/signed/**`.

### Error Paths for 401, 403, 503

| Scenario | Where Handled | HTTP Status |
|---|---|---|
| Missing required header, wrong canonical HMAC, invalid key | HMAC verifier and entry point | **401** |
| Expired timestamp or reused nonce | HMAC verifier and entry point | **401** |
| Valid HMAC but principal lacks `payments:write` | Spring Security authorization and denied handler | **403** |
| Key or nonce store unavailable, cannot verify | HMAC verifier/filter | **503** |
| Body exceeds allowed size | Body-buffering filter or HTTP/gateway layer | **413** |

In WebFlux, `ExceptionTranslationWebFilter` handles matching exceptions thrown by components running after it. For an HMAC filter at the authentication position, do not assume every exception emitted by the filter itself will automatically be caught downstream; the example explicitly converts authentication errors into responses via the entry point. Writing the response is a publisher **returned** for the framework to subscribe to; do not call `subscribe()` manually.

## 9. Testing with WebTestClient

`WebTestClient` lets you verify WebFlux responses and the security flow. A test using a mock verifier to isolate the HMAC filter's behavior:

~~~java
// Excerpt from a test with @MockBean/@MockitoBean or appropriate mock injection.
when(verifier.verify(any(), any(byte[].class)))
        .thenReturn(Mono.error(new BadCredentialsException("Bad MAC")));

webTestClient.post()
        .uri("/api/signed/payments")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"amount\":125000}")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().valueEquals(
                HttpHeaders.WWW_AUTHENTICATE, "HMAC realm=\"signed-api\"");

verifyNoInteractions(paymentService);
~~~

To prove the body is restored, mock the verifier to return an authenticated `Authentication`, have the handler read `@RequestBody`, and assert that the actual received payload contains all original bytes/fields. A test endpoint returning the hash of the body can be used to compare against the hash signed by the client.

Essential test cases:

| Case | Expected Outcome |
|---|---|
| Request with no body but a valid signature for an empty body | Verifier still runs; not skipped due to `Mono.empty()` |
| Missing any required signing header | 401, handler is not called |
| Changing one byte of the body or raw query after signing | 401, no side effects |
| Timestamp too old or too far in the future | 401 |
| Two concurrent requests with the same valid key ID and nonce | Atomic nonce store allows at most one request through |
| Key still valid during rotation window | Accepted per policy |
| Revoked or expired key | 401 |
| Redis nonce/key lookup outage | 503, request does not reach business logic |
| Valid signature, lacking payment creation permission | 403 from authorization |
| Body bytes altered, signature unchanged | 401, even if JSON parses to the same object |
| Body exceeds 1 MiB (example limit) | 413, no unbounded memory growth |
| Valid body read in a handler after the filter | Data is not lost and not read as empty |
| Proxy alters prefix/path/host/signed header | Outcome follows client/server canonical contract; no fallback skipping signature |
| Request sent to a route outside `/api/signed/**` | Not intercepted by this chain's HMAC filter |

In integration tests, do not only mock the verifier: you need shared client/server canonical test vectors, a fixed mock clock, real Redis or Testcontainers to prove atomic claiming, and a request path through a production-like proxy/gateway. Testing cancellation/errors while reading the body helps uncover pooled buffer leaks, double response writes, and flow-control bugs.

## 10. Observability and Common Pitfalls

**Avoid blocking the event loop.** Never use `block()`, `Thread.sleep()`, or blocking JDBC/Redis calls directly on the event loop. If a dependency lacks a reactive API, use a controlled offloading solution and evaluate load. Small pure-CPU HMAC signing is different from querying a key/nonce store over the network.

**Do not read the body twice from the network stream.** Reading once to sign and reading again in the controller can fail without a request decorator/caching. Do not assume `ServerHttpRequest.getBody()` is always a source that can be subscribed to arbitrarily.

**Do not overwrite a signed body.** A filter that decompresses, parses/re-serializes JSON, changes encoding, or mutates content can cause a mismatch. Only hash the exact byte sequence agreed upon by both sides, then forward data according to the contract. With `Content-Encoding` such as gzip, explicitly define whether the signature applies before or after decoding.

**Do not bypass the key/nonce store on errors.** 503 helps clients and operators distinguish infrastructure failures from bad request signatures. Letting requests pass undermines replay protection and authentication guarantees.

**Do not conflate authorization with the signature.** HMAC confirms the principal can use the secret; decisions like `payments:write`, ownership, or tenant isolation must be computed from trusted server-side data.

**Do not log secrets.** Logs may contain correlation IDs, templated route names, redacted/obfuscated key IDs, error categories, and verification latency. Avoid logging raw bodies, canonical strings, shared secrets, full signatures, and verbatim nonces. Track separate counts for 401, 403, 413, 503, replays, clock skew, and Redis latency.

**Do not equate WebFlux with everything being streaming.** The body-joining approach in Section 6 fits clearly bounded payloads; for large uploads or unbounded streams, a different signature architecture is needed, documented in the contract and resource-tested.

## 11. Self-Assessment Checklist

- [ ] A versioned canonical request contract exists: method, raw path/query, list of signed headers, body byte hash, timestamp, nonce, encoding, and HMAC algorithm.
- [ ] Routes requiring signing are scoped with a security matcher; requests completely missing HMAC on those routes are still rejected.
- [ ] `Flux<DataBuffer>` is read once with a size limit; buffers are properly released; a request decorator lets handlers re-read the body.
- [ ] Verifier, key lookup, and nonce store operate reactively and never call `block()` on the event loop.
- [ ] HMAC is computed using the secret for the exact key and signatures are compared byte-wise; malformed inputs are rejected.
- [ ] Nonce claiming is atomic, TTL covers the replay window, and store errors fail closed.
- [ ] `Authentication` is placed into `ReactiveSecurityContextHolder`; authorities come from the server; authorization is tested independently.
- [ ] 401, 403, 413, and 503 reflect their true causes; no sensitive data is returned to clients.
- [ ] Key rotation and proxy/gateway integration have consistent test vectors.
- [ ] `WebTestClient` verifies no side effects on rejection, intact body delivery, and that concurrent requests cannot bypass the nonce guard.

**Conclusion:** Integrating HMAC with WebFlux requires simultaneously preserving the cryptographic rules of the canonical request and respecting the reactive lifecycle of `Flux<DataBuffer>`, `Mono`, and Reactor Context. When the body is handled safely, the verifier is non-blocking, replay protection is atomic, and the filter halts on the proper error paths, requests reach business logic only after authentication; authorization remains an independent step.
