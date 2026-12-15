# WebFilter in HMAC Request Authentication Integration with Spring WebFlux

## Lesson Objectives

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, an HTTP request is authenticated using an HMAC signature generated from a **shared secret** and a **canonical request** agreed upon by client and server. In Spring WebFlux, `WebFilter` is the appropriate interception point to verify a request before forwarding it to a handler/controller within an asynchronous processing chain.

After this lesson, learners will be able to:

- Explain the placement, contract, and lifecycle of `WebFilter` in WebFlux compared to Servlet `Filter`.
- Implement HMAC verification based on HTTP method, raw URI, timestamp, nonce, and SHA-256 of the body; process the request body using the reactive model.
- Place the authenticated identity into **Reactor Context** so Spring Security can continue checking access permissions.
- Prevent replay attacks using a nonce store with atomic writes and support credential/key rotation.
- Identify real-world failures caused by proxies/gateways altering URI, body, or headers, or by mishandling `DataBuffer` reads.
- Distinguish **authentication** (which client owns the request) from **authorization** (which actions that client is allowed to perform).

## 1. Where Does WebFilter Live?

`org.springframework.web.server.WebFilter` has one primary method:

```java
Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain);
```

`ServerWebExchange` holds the request, response, and per-exchange attributes. `WebFilterChain` represents the downstream processing pipeline. `chain.filter(exchange)` returns `Mono<Void>`; the request is processed when the publisher is subscribed to. Therefore, do not use `block()`, do not create manual `subscribe()` calls, and do not read the body with Servlet APIs.

```mermaid
flowchart LR
    A["HTTP client"] --> B["Reverse proxy / gateway"]
    B --> C["WebFlux WebFilter chain"]
    C --> D["HMAC verification at AUTHENTICATION"]
    D --> E["Spring Security authorization"]
    E --> F["Handler / controller"]
    D -- "401 / 413" --> G["HTTP response"]
    E -- "403" --> G
```

With Spring Security WebFlux, there are three common approaches:

| Integration Approach | When to Use | Notes |
|---|---|---|
| Standalone `WebFilter`, registered globally | Filtering/correlation IDs, infrastructure rules across many routes | Must manually control ordering relative to Spring Security; easy to authenticate twice if also added to the security chain |
| `WebFilter` inserted via `ServerHttpSecurity.addFilterAt(..., SecurityWebFiltersOrder.AUTHENTICATION)` | Place HMAC at the exact security chain position and use `authorizeExchange` | Suitable for the example in this lesson; register the filter **only once** |
| `AuthenticationWebFilter` with `ServerAuthenticationConverter` and `ReactiveAuthenticationManager` | When you want full standard Spring Security authentication machinery | The parsing/verification logic below can be moved into these components as the system grows |

**Key point:** a valid signature produces a trusted `Authentication`; access permissions must still be determined by Spring Security or the business layer. HMAC does not automatically grant administrative privileges or access across all tenants.

## 2. Finalizing the Signing Contract Before Writing the Filter

Suppose the protected endpoint is `/partner/**`. The client sends these headers:

| Header | Meaning | Example Contract |
|---|---|---|
| `X-Key-Id` | Public ID for looking up the key and credential status | 1–64 characters `[A-Za-z0-9._-]` |
| `X-Timestamp` | Unix epoch **seconds**, UTC | 10 digits; maximum ±300 seconds skew vs. server clock |
| `X-Nonce` | Unique value per request | 16 random bytes encoded in Base64URL without padding, forming 22 characters |
| `X-Content-SHA256` | SHA-256 of the **actual body bytes**, lowercase hex | Exactly 64 characters |
| `X-Signature` | HMAC-SHA256 of the canonical request | Standard Base64 of the 32-byte MAC |

In the illustrative version `HMAC-SHA256-V1`, the canonical request consists of exactly the eight UTF-8 lines below, separated by LF (`\n`), **with no trailing LF**:

```text
HMAC-SHA256-V1
<METHOD_IN_UPPERCASE>
<RAW_PATH>
<RAW_QUERY_OR_EMPTY_STRING>
<X-KEY-ID>
<X-TIMESTAMP>
<X-NONCE>
<LOWERCASE_HEX_SHA256_OF_BODY>
```

Example request `GET /partner/orders?state=ready%2Fhold&limit=10` with an empty body produces the string to sign:

```text
HMAC-SHA256-V1
GET
/partner/orders
state=ready%2Fhold&limit=10
partner-k1
1795800000
AbCdEfGhIjKlMnOpQrStUv
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The timestamp value above is purely for structural illustration; real requests must use the current time within the allowed window. The client computes:

```text
contentDigest = lowercaseHex(SHA256(rawRequestBodyBytes))
signature = Base64(HMAC-SHA256(secretBytes, UTF8(canonicalRequest)))
```

Additional points must be agreed upon before releasing a client SDK:

1. **URI:** use `getRawPath()` and `getRawQuery()` as received by the server; `%2F` differs from `/`, `a=1&b=2` differs from `b=2&a=1`. Do not unilaterally decode, sort, or sanitize the query on one side.
2. **Body:** sign the exact bytes read by the verification layer. Do not parse and re-serialize JSON because whitespace, field order, encoding, or number formatting may change.
3. **Semantically significant headers:** e.g., `Content-Type`, `Content-Encoding`, tenant, or API version should be fixed by policy or included in the next canonical version. Never change the signing contract implicitly between client and server.
4. **Keys:** `X-Key-Id` is only a lookup identifier; the shared secret is never sent in the request. Each client/tenant has an independent credential and permission scope configured on the server.
5. **Transport:** HMAC does not replace TLS. Always use HTTPS; requests altered by a gateway must adhere to the agreed signing contract.

## 3. Asynchronous WebFilter Implementation Example

The snippet below uses Java 17+, Spring WebFlux, and Spring Security reactive. The example illustrates the full flow of **a single** filter; the credential registry and replay guard are separated into interfaces to plug into a real secret store/Redis. The body is capped at 1 MiB for learning purposes; production limits depend on the API and load capacity.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Duration;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record HmacPrincipal(String clientId, String tenantId) {}

record HmacClient(
        HmacPrincipal principal,
        byte[] secret,
        List<GrantedAuthority> authorities) {}

interface HmacClientRegistry {
    // Returns Mono.empty() if key ID does not exist or credential has been disabled.
    Mono<HmacClient> findActive(String keyId);
}

interface ReplayGuard {
    // True only on the first call; implementation must be atomic across all instances.
    Mono<Boolean> claim(String key, Duration ttl);
}

final class InvalidHmacException extends RuntimeException {}

public final class HmacWebFilter implements WebFilter {

    private static final int MAX_BODY_BYTES = 1_048_576;
    private static final long ALLOWED_SKEW_SECONDS = 300;
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);

    private final HmacClientRegistry clients;
    private final ReplayGuard replayGuard;
    private final Clock clock;

    public HmacWebFilter(
            HmacClientRegistry clients,
            ReplayGuard replayGuard,
            Clock clock) {
        this.clients = clients;
        this.replayGuard = replayGuard;
        this.clock = clock;
    }

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        ServerHttpRequest request = exchange.getRequest();

        return readBody(request)
                .flatMap(body -> authenticate(request, body)
                        .flatMap(authentication -> {
                            // getBody() is a single-use stream: re-provide body bytes
                            // so downstream controllers or filters can still read them.
                            ServerHttpRequest replayable =
                                    new ServerHttpRequestDecorator(request) {
                                @Override
                                public Flux<DataBuffer> getBody() {
                                    return Flux.defer(() -> Flux.just(
                                            exchange.getResponse()
                                                    .bufferFactory()
                                                    .wrap(body.clone())));
                                }
                            };

                            ServerWebExchange continued = exchange.mutate()
                                    .request(replayable)
                                    .build();

                            return chain.filter(continued)
                                    .contextWrite(
                                            ReactiveSecurityContextHolder
                                                    .withAuthentication(authentication));
                        }))
                .onErrorResume(InvalidHmacException.class,
                        error -> reject(exchange, HttpStatus.UNAUTHORIZED))
                .onErrorResume(DataBufferLimitException.class,
                        error -> reject(exchange, HttpStatus.valueOf(413)));
    }

    private Mono<byte[]> readBody(ServerHttpRequest request) {
        return DataBufferUtils.join(request.getBody(), MAX_BODY_BYTES)
                .map(buffer -> {
                    try {
                        byte[] body = new byte[buffer.readableByteCount()];
                        buffer.read(body);
                        return body;
                    } finally {
                        // DataBuffer may be a pooled buffer; always release it.
                        DataBufferUtils.release(buffer);
                    }
                })
                .defaultIfEmpty(new byte[0]);
    }

    private Mono<Authentication> authenticate(
            ServerHttpRequest request, byte[] body) {

        String keyId = singleHeader(request, "X-Key-Id");
        String timestamp = singleHeader(request, "X-Timestamp");
        String nonce = singleHeader(request, "X-Nonce");
        String digestHeader = singleHeader(request, "X-Content-SHA256");
        String signatureHeader = singleHeader(request, "X-Signature");

        // Strict syntax rules to prevent multiple interpretations of one request.
        if (keyId == null || !keyId.matches("[A-Za-z0-9._-]{1,64}")
                || timestamp == null || !timestamp.matches("[0-9]{10}")
                || nonce == null || !nonce.matches("[A-Za-z0-9_-]{22}")
                || digestHeader == null || !digestHeader.matches("[0-9a-f]{64}")
                || signatureHeader == null || signatureHeader.length() > 64) {
            return Mono.error(new InvalidHmacException());
        }

        long sentAt = Long.parseLong(timestamp);
        long now = clock.instant().getEpochSecond();
        if (sentAt < now - ALLOWED_SKEW_SECONDS
                || sentAt > now + ALLOWED_SKEW_SECONDS) {
            return Mono.error(new InvalidHmacException());
        }

        byte[] receivedSignature;
        try {
            receivedSignature = Base64.getDecoder().decode(signatureHeader);
        } catch (IllegalArgumentException error) {
            return Mono.error(new InvalidHmacException());
        }
        if (receivedSignature.length != 32) {
            return Mono.error(new InvalidHmacException());
        }

        byte[] actualBodyDigest = sha256(body);
        byte[] claimedBodyDigest = HexFormat.of().parseHex(digestHeader);
        if (!MessageDigest.isEqual(actualBodyDigest, claimedBodyDigest)) {
            return Mono.error(new InvalidHmacException());
        }

        String rawQuery = request.getURI().getRawQuery();
        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                request.getMethod().name(),
                request.getURI().getRawPath(),
                rawQuery == null ? "" : rawQuery,
                keyId,
                timestamp,
                nonce,
                digestHeader);

        return clients.findActive(keyId)
                .switchIfEmpty(Mono.error(new InvalidHmacException()))
                .flatMap(client -> {
                    byte[] expected = hmacSha256(client.secret(), canonical);
                    if (!MessageDigest.isEqual(expected, receivedSignature)) {
                        return Mono.error(new InvalidHmacException());
                    }

                    // Claim the nonce ONLY AFTER the signature is valid.
                    String replayKey = "hmac:v1:" + keyId + ":" + nonce;
                    return replayGuard.claim(replayKey, NONCE_TTL)
                            .flatMap(firstUse -> {
                                if (!firstUse) {
                                    return Mono.error(new InvalidHmacException());
                                }

                                Authentication auth =
                                        new UsernamePasswordAuthenticationToken(
                                                client.principal(),
                                                null,
                                                client.authorities());
                                return Mono.just(auth);
                            });
                });
    }

    private static String singleHeader(
            ServerHttpRequest request, String name) {
        List<String> values = request.getHeaders().get(name);
        return values != null && values.size() == 1 ? values.get(0) : null;
    }

    private static byte[] sha256(byte[] bytes) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(bytes);
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }

    private static byte[] hmacSha256(byte[] secret, String canonical) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(error);
        }
    }

    private static Mono<Void> reject(
            ServerWebExchange exchange, HttpStatus status) {
        exchange.getResponse().setStatusCode(status);
        return exchange.getResponse().setComplete();
    }
}
```

**Design decisions to understand in this code:**

- `readBody()` buffers the body with a **size limit**, computes the digest from the actual bytes, calls `release` on the buffer after copying, and uses a decorator so the controller can read it downstream. If `join` exceeds the limit, the request receives HTTP 413. For high throughput or true streaming, another verification design or chunked signing scheme is more appropriate; avoid holding the entire body of many concurrent requests in memory.
- `Mono` sequences the tasks: read body → verify content and signature → `ReplayGuard.claim` → build `Authentication` → invoke downstream chain. There are no `block()` or out-of-band `subscribe()` calls.
- `MessageDigest.isEqual` verifies the MAC without ordinary string comparison. Invalid signatures, expired timestamps, locked keys, or reused nonces all become a generic 401 error, leaking neither secret material nor sensitive reasons.
- `clients.findActive(keyId)` authenticates only when the credential is still valid. `HmacPrincipal` holds tenant and client identity; `secret` is **not** placed in the principal or security context.
- `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` propagates identity in the **Reactor Context** for subsequent processing; ordinary `ThreadLocal` is unreliable in a reactive pipeline due to thread switching.
- Infrastructure errors from the registry/Redis must **not** be treated as `firstUse=true`. Let errors propagate to the application's 5xx/503 handling, failing closed when the nonce store is unavailable; never skip the replay guard.

This example intentionally focuses on authentication. In a real system, pre-validate small headers and syntax before buffering the body to save resources on junk requests; enforce header size, concurrency, and timeout limits at the gateway/web server, and configure error responses per API policy.

## 4. Putting WebFilter into SecurityWebFilterChain

If partner endpoints use HMAC, place the filter into the **security chain** for those exact routes. Configuration example:

```java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.util.matcher
        .PathPatternParserServerWebExchangeMatcher;

@Configuration
class PartnerSecurityConfig {

    @Bean
    @Order(0)
    SecurityWebFilterChain partnerChain(
            ServerHttpSecurity http,
            HmacClientRegistry clients,
            ReplayGuard replayGuard) {

        // Instantiate directly inside the chain to avoid re-registering
        // the same WebFilter as a global WebFlux filter.
        HmacWebFilter hmac = new HmacWebFilter(
                clients, replayGuard, Clock.systemUTC());

        return http
                .securityMatcher(
                        new PathPatternParserServerWebExchangeMatcher("/partner/**"))
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
                .addFilterAt(hmac, SecurityWebFiltersOrder.AUTHENTICATION)
                .authorizeExchange(exchange -> exchange
                        .anyExchange().authenticated())
                .build();
    }
}
```

Here `@Order(0)` prioritizes the `/partner/**` chain when the application has multiple `SecurityWebFilterChain` instances. Other routes must have their own security chains and policies. Disabling CSRF in the example applies only to HMAC APIs that do not rely on browser cookies/sessions; this must be re-evaluated if the API also accepts cookie authentication.

Do not simultaneously annotate `HmacWebFilter` with `@Component`/`@Bean` so Spring auto-collects it as a global filter if you already instantiate and insert it directly into the security chain. If it accidentally runs twice, the second pass will see the same nonce as a replay and return 401.

In the controller, you can retrieve the authenticated identity via `Authentication` or `ReactiveSecurityContextHolder`. However, a client belonging to tenant A does **not** automatically gain access to tenant B's orders. Check `tenantId`, scopes, and permissions on each resource after authentication; lacking permission typically results in HTTP 403.

## 5. ReplayGuard Must Use Atomic Operations

The `claim(replayKey, ttl)` step cannot be implemented as "`GET` to check, then `SET`", because two parallel requests can both observe the key as absent. On Redis, use an equivalent atomic operation:

```text
SET hmac:v1:partner-k1:AbCdEfGhIjKlMnOpQrStUv 1 NX EX 660
```

- Returns `OK` for the first request: `claim = true`.
- Returns null for duplicate key: `claim = false`.
- On connection error/timeout: propagate the error outward; do not authenticate successfully.

The 660-second TTL is greater than twice the 300-second timestamp window plus a buffer; the actual value must match the clock skew/retry contract. The replay store must be **shared across all instances** so a signature accepted by server A cannot be replayed against server B.

If a client retries after losing a response, **do not reuse the nonce**. The client must generate a new nonce and re-sign the request. This only prevents replay at the protocol layer; if an order/payment creation operation might be invoked twice by two valid requests, an `Idempotency-Key` along with business-layer transaction checks is still required.

## 6. Key Rotation and Permission Assignment

`X-Key-Id` allows looking up the right credential version when client and server rotate keys. A viable workflow:

1. Provision a new key with a new ID, a new secret, and server-bound permissions/tenant.
2. Allow old and new keys to both remain valid during a short transition period per policy.
3. Client signs with the new key, server verifies by the corresponding ID; monitor usage rate of the old key.
4. Disable the old key after the deadline; treat rejected requests as invalid credentials.

Do not select a secret based on a self-declared tenant header or try secrets sequentially across all keys. `HmacClientRegistry` must enforce active status, validity window, owning client, tenant, and scopes. Authorities in `GrantedAuthority` must be granted from verified server-side data, never inferred from headers sent by the client.

## 7. Proxy/Gateway: Agreeing on the Actual Signed Bytes

The hardest bugs to track down usually appear when the client signs string A while `WebFilter` receives string B:

| Scenario | Risk | Mitigation |
|---|---|---|
| Gateway rewrites `/api/v1/partner/orders` to `/partner/orders` | Raw path signed by client differs from raw path seen by application | Explicitly specify whether signing uses pre-rewrite or post-rewrite path; lock down gateway config and run end-to-end tests |
| Proxy decodes `%2F`, reorders query parameters, or normalizes encoding | Both sides build different canonical strings | Use the exact raw path/raw query per contract; avoid implicit normalization |
| Gateway decompresses, modifies body, or changes line endings or charset | Body SHA-256 mismatch | Specify at which boundary bytes are signed and avoid transformations after signing |
| Duplicate headers, merged values, altered values, or stripped headers | Different header parsing/formatting | Accept only a single value for each signed header; define proxy policy and header limits |
| Trusting `X-Forwarded-Uri` from external clients | Attacker controls the string used for verification | Only use forwarded metadata from a **trusted** proxy per configuration; never blindly trust arbitrary headers |
| Multi-node app with clock drift or local nonce store | Valid requests get rejected, or replays succeed on another node | Synchronize clocks; use a shared atomic replay store |

For JSON request bodies, "semantically identical JSON" is not enough: `{"a":1}` and `{ "a": 1 }` have different digests. If you want to sign logical structure instead of raw bytes, you must design a dedicated canonical JSON specification and test Unicode, numbers, `null`, and duplicate keys; do not bolt it onto HMAC V1 ad hoc.

## 8. Required Test Matrix

Use `WebTestClient`/integration tests and a client-side signer independent of the verification code. For every case, assert both the HTTP status and whether the handler was invoked.

| Test Case | Expected Result |
|---|---|
| Valid signature, fresh timestamp, new nonce, active key | Passes filter; permissions checked next; handler receives full body |
| Single byte altered in body or `X-Content-SHA256` | 401; handler does not run |
| Method/path/raw query altered while reusing signature | 401 |
| Timestamp beyond ±300 seconds, duplicate nonce, nonexistent or revoked key | 401 |
| Missing header, invalid Base64 characters, multiple values for same header name | 401 |
| Body exceeds 1 MiB | 413; no authentication granted |
| Valid signature but lacking permission on resource/tenant | 403 from authorization |
| Two **concurrent** requests with same key ID and nonce across two instances | Exactly one claim succeeds |
| Redis/replay store down | Fails to authenticate; verify infrastructure error handling |
| Empty body, UTF-8, binary, JSON with whitespace; query containing `%2F` | Digest/canonical matches received bytes |
| End-to-end through gateway with path/prefix rewrite, proxy headers, body forwarding | Matches signing contract or rejects clearly on mismatch |
| Key rotation: old/new both active; old revoked | Matches status of each key ID |

Test **reading the body twice** separately: the controller must receive the exact intact bytes after authentication. Also test requests cancelled mid-stream to catch pooled `DataBuffer` leaks. Use `Clock.fixed(...)` when testing time windows and an atomic fake `ReplayGuard` when testing race conditions.

### Observability and Troubleshooting

Log safe fields such as request ID, truncated/hashed key ID, error code, verification latency, credential lookup result, and replay check result. **Do not** log shared secrets, raw bodies containing sensitive data, full canonical requests, or signatures. For 401 responses, return a generic message to the client; detailed failure categories can be recorded in internal metrics/logs with proper access controls.

Useful metrics: `hmac.verify.success`, `hmac.verify.failure` by reason group, replay rate, body size, key lookup duration, Redis latency, proxy mismatch errors, and old-key ratio during rotation.

## 9. Hands-On Exercise

Suppose a WebFlux service receives `POST /partner/orders` with a JSON body, and has two clients `partner-a` and `partner-b` belonging to two tenants. Implement these three scenarios:

1. Write a small client signer using `SecureRandom` to generate a 16-byte nonce, `Instant.now().getEpochSecond()` for the timestamp, and HMAC-SHA256 for canonical V1. Verify that re-sending the exact same request after a successful call returns 401.
2. Configure `HmacClientRegistry` with two key IDs having different tenants and permissions; allow each client to read only resources belonging to its own tenant. Demonstrate that a valid signature can still receive 403.
3. Place the application behind a reverse proxy with path rewriting. Create two tests: when signer and verifier observe the agreed path, it succeeds; when the signer uses a different path, it returns 401. Record the exact canonical strings in the test environment (never log secrets in production).

**Self-check questions:** Why must `WebFilter` never call `subscribe()` manually? Why must the same `Mono<Void>` returned by `chain.filter` be wrapped with `contextWrite`? Why must the nonce store be atomic and shared across nodes? Why must permissions still be checked after HMAC has been verified?

**Desired outcome:** Learners can integrate HMAC authentication into Spring WebFlux's reactive flow without blocking the event loop; requests proceed only when the signature, body digest, timestamp, nonce, and credential are valid; identity propagates properly in the Reactor Context; and authorization is controlled independently in Spring Security/the business layer.
