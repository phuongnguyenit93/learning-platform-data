# Key Cache Limits and Network Dependencies in Key Rotation Tests

In a Spring Security application authenticating **real JWTs**, token signatures are typically verified using public keys fetched from an identity provider's **JWKS** (JSON Web Key Set). The decoder may **cache the key set** to avoid making a network call on every request. This improves performance, yet creates subtle situations when the provider **rotates signing keys**: a new JWT may use a key not yet in cache, while an old JWT may still verify under a key already removed from the provider's JWKS.

This lesson belongs to the **JWT and Real Tokens** chapter of the `SPRING_SECURITY_TESTING` module, focusing on **key cache limits and network dependencies** during key rotation. Learners will use `MockMvc` and real signed JWTs, control a local JWKS server in tests, simulate network errors, and distinguish real signature tests from `.with(jwt())`/`@WithMockUser`. The same principles apply to `WebTestClient` in Reactive applications.

> Do not assume every Spring Security/Nimbus version shares the same cache TTL, refresh behavior when a new `kid` appears, or network retry policy. Tests must measure the actual behavior of the configuration in use.

## 1. Why Do JWTs Depend on JWKS and the Network?

An asymmetrically signed JWT consists of a header, payload, and signature. Example header of a JWT using RSA:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-key-k2"
}
```

`kid` (*key ID*) helps the verifier select the public key with the matching ID. A JWKS can publish **multiple public keys** during a transition window:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-key-k1",
      "use": "sig",
      "alg": "RS256",
      "n": "<modulus-k1>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "signing-key-k2",
      "use": "sig",
      "alg": "RS256",
      "n": "<modulus-k2>",
      "e": "AQAB"
    }
  ]
}
```

The `n` strings above are illustrative placeholders, not valid RSA key material. In tests, generate real key pairs and export only **public keys** to the JWKS; never expose private keys.

Spring Security Resource Server receives `Authorization: Bearer <token>` through the filter chain, and `JwtDecoder` verifies the signature using the matching key. The decoder must also enforce configured rules for timestamps, issuer, audience, and other claims. Having a matching key is **not enough** to trust a token: it can still have a bad signature, be expired, or belong to another API.

```mermaid
flowchart TD
    A["MockMvc: Bearer JWT"] --> B[BearerTokenAuthenticationFilter]
    B --> C[JwtDecoder / Nimbus]
    C --> D{Matching key available in cache?}
    D -- Yes --> E[Verify signature]
    D -- No or refresh needed --> F[HTTP GET JWKS URI]
    F --> G{Valid key received?}
    G -- Yes --> E
    G -- No --> H[Reject authentication]
    E --> I{Signature and claims valid?}
    I -- No --> H
    I -- Yes --> J[Map authorities, check authorization]
    J --> K[Run controller or business logic]
```

This diagram shows the logical flow. Exactly when the JWKS is fetched, cache eligibility conditions, refresh behavior on an unknown `kid`, retries, and outage fallbacks **depend on the library and configuration**. Do not turn this diagram into an assumption that every new `kid` always triggers exactly one HTTP GET.

**Distinguish key caching from JWT caching:** a JWKS cache stores public keys or responses fetched from the JWKS endpoint. It never makes an expired token valid, nor does it replace per-request signature and claim verification.

## 2. Proper Rotation Schedule and Risk Windows

Suppose a provider currently signs JWTs with private key `K1` (`kid=k1`) and prepares to move to `K2` (`kid=k2`). A controlled rotation schedule:

| Milestone | Published JWKS | Signs New Tokens | What the Resource Server Must Handle |
|---|---|---|---|
| T0 | `[K1]` | K1 | May already have K1 cached from earlier requests. |
| T1 | `[K1, K2]` | K1 | Publish K2's public key early so clients can refresh caches. |
| T2 | `[K1, K2]` | **K2** | Tokens with `kid=k2` need K2 fetched if cache still holds only K1. |
| T3 | `[K1, K2]` | K2 | Keep K1 so unexpired old JWTs continue verifying. |
| T4 | `[K2]` | K2 | Remove K1 once old token lifetimes and security policy allow. |

The overlap window must account for **the maximum lifetime of tokens signed by K1**, allowed clock skew, and cache states across nodes. Removing K1 too early causes valid unexpired tokens to be rejected; removing K1 late extends the lifetime of the old key.

Notably, **removing K1 from the JWKS does not immediately revoke K1**: a node that already cached K1 can continue verifying K1-signed JWTs until the cache refreshes or expires. If private key K1 is compromised, that is a security incident requiring an additional revocation process—not merely updating JSON on the JWKS server.

## 3. Cache and Network Failure Matrix

| Condition | Possible Behavior | Testing Significance |
|---|---|---|
| JWT signed by K1, K1 cached, JWKS online | Verified from cache without fetching JWKS on every request. | Measure actual GET calls; do not assume every request hits the network. |
| JWT signed by K2, cache has only K1, JWKS publishes K2 | Decoder may refresh and find K2, or wait per refresh/cache policy. | Observe when K2 is accepted and when JWKS is re-fetched. |
| JWT signed by K2, K2 not cached, JWKS returns 503/timeout | Cannot fetch new public key to verify signature. | Must not allow a token just because `kid` is new; business logic must not run. |
| JWT signed by K1, K1 still cached, JWKS returns 503 | May still verify if cache remains valid and policy permits. | Test behavior both while cache is valid and after expiration. |
| Provider removed K1, node still caches K1 | Old JWT may still pass signature verification while claims are unexpired. | Measure practical key-retirement lag. |
| Token expired or wrong `iss`/`aud` | Must fail even if key is found. | Never equate finding a key with successful token authentication. |

You cannot conclude "when the network drops, all tokens return 401" or "if there is a cache, network outages have no impact." The answer depends on which keys are cached, refresh mechanics, timeouts, and how the application handles exceptions. In a standard Resource Server, an unverified JWT results in **401 Unauthorized**; status codes may differ if the application installs a custom exception handler.

### Cache TTL Is Not Token Expiration

JWKS cache TTL and JWT `exp` expiration are two independent quantities. A cached key **does not** extend JWT validity. Conversely, an unexpired token whose public key cannot be retrieved can still fail authentication.

When using `NimbusJwtDecoder.withJwkSetUri(uri)`, check the documentation and behavior of **your actual Nimbus/Spring Security version** rather than hardcoding a "default TTL." If adding `.cache(cache)` to plug in a custom Spring `Cache`, define TTL, invalidation strategy, issuer scoping, and handling for missing `kid` values. A cache that retains entries indefinitely can dramatically alter new-key adoption and old-key retirement timing.

## 4. Configuring Spring Resource Server with Timeouts and Claim Validation

This Java Servlet example uses `NimbusJwtDecoder` to pin the JWKS URI, HTTP call timeouts, accepted signing algorithm, and issuer/audience validators. Core dependencies include `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-web`, `spring-boot-starter-test`, and `spring-security-test`.

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.client.RestTemplate;

@Configuration
class ApiSecurityConfig {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${app.jwt.jwks-uri}") String jwksUri,
            @Value("${app.jwt.issuer}") String issuer,
            @Value("${app.jwt.audience}") String audience
    ) {
        var requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(1000);
        requestFactory.setReadTimeout(2000);

        var decoder = NimbusJwtDecoder.withJwkSetUri(jwksUri)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .restOperations(new RestTemplate(requestFactory))
                .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(issuer);
        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
                jwt.getAudience().contains(audience)
                        ? OAuth2TokenValidatorResult.success()
                        : OAuth2TokenValidatorResult.failure(
                                new OAuth2Error(
                                        "invalid_token",
                                        "Required audience is missing",
                                        null));
        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTime, audienceValidator));
        return decoder;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().permitAll())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

`.restOperations(...)` configures timeouts for **fetching the JWKS**. The 1,000 ms and 2,000 ms values are just examples; choose numbers aligned with your SLOs. `.jwsAlgorithm(RS256)` is the application-enforced algorithm allowlist—never accept arbitrary algorithms from an untrusted header.

When building `JwtDecoder` from `jwk-set-uri` yourself, ensure validators cover issuer, audience, and timestamps per API requirements; do not assume setting the URI alone is enough. `POST`, `PUT`, and `DELETE` requests are also subject to the filter chain's CSRF policy. The test examples below use `GET` to avoid confusing CSRF errors with JWT errors.

In tests, `app.jwt.jwks-uri` must point to **a loopback JWKS server**, never a production IdP. That keeps tests independent of Internet access, rate limits, live rotation schedules, or provider certificates.

## 5. Minting Real Signed Tokens with Nimbus JOSE + JWT

`.with(jwt())` from `spring-security-test` creates a mock `Authentication`, ideal for testing authorization without forcing `JwtDecoder` to verify signatures. To test JWKS and networking, you need a **real signed JWT** generated with a test RSA private key and sent via `Authorization: Bearer ...`.

The fixture below creates two independent key pairs, serves public JWKS JSON, and signs access tokens:

```java
import java.time.Instant;
import java.util.Arrays;
import java.util.Date;

import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.KeyUse;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

final class JwtFixtures {
    static final String ISSUER = "https://issuer.test";
    static final String AUDIENCE = "orders-api";

    static RSAKey signingKey(String kid) throws JOSEException {
        return new RSAKeyGenerator(2048)
                .keyID(kid)
                .keyUse(KeyUse.SIGNATURE)
                .algorithm(JWSAlgorithm.RS256)
                .generate();
    }

    static String publicJwks(RSAKey... keys) {
        return new JWKSet(Arrays.stream(keys)
                .map(RSAKey::toPublicJWK)
                .toList()).toString();
    }

    static String sign(RSAKey key) throws JOSEException {
        Instant now = Instant.now();
        var claims = new JWTClaimsSet.Builder()
                .issuer(ISSUER)
                .subject("learner-42")
                .audience(AUDIENCE)
                .issueTime(Date.from(now))
                .expirationTime(Date.from(now.plusSeconds(300)))
                .claim("scope", "orders.read")
                .build();
        var jwt = new SignedJWT(
                new JWSHeader.Builder(JWSAlgorithm.RS256)
                        .type(JOSEObjectType.JWT)
                        .keyID(key.getKeyID())
                        .build(),
                claims);
        jwt.sign(new RSASSASigner(key.toRSAPrivateKey()));
        return jwt.serialize();
    }
}
```

Because `publicJwks(...)` exports only `toPublicJWK()`, private keys never appear in JWKS responses. K1 and K2 are generated independently per test case with distinct `kid` values. JWTs returned by `sign(...)` carry genuine RSA signatures; for the API to accept them, the decoder must retrieve the right public key and validate the signature, `iss`, `aud`, and `exp`.

## 6. Creating a Local JWKS HTTP Server That Can Swap Content and Return Errors

To simulate key rotation, the JWKS server must swap its response payload while keeping **the exact same URL**. You can use WireMock/MockWebServer or a lightweight JDK HTTP server like this:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import com.sun.net.httpserver.HttpServer;

final class LocalJwksServer implements AutoCloseable {
    private final HttpServer server;
    private final AtomicReference<String> body =
            new AtomicReference<>("{\"keys\":[]}");
    private final AtomicInteger responseCode = new AtomicInteger(200);
    private final AtomicInteger totalRequests = new AtomicInteger();

    LocalJwksServer() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/jwks", exchange -> {
            totalRequests.incrementAndGet();
            int code = responseCode.get();
            byte[] bytes = body.get().getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "application/json");

            if (code == 200) {
                exchange.sendResponseHeaders(200, bytes.length);
                try (var output = exchange.getResponseBody()) {
                    output.write(bytes);
                }
            } else {
                exchange.sendResponseHeaders(code, -1);
                exchange.close();
            }
        });
        server.start();
    }

    String url() {
        return "http://127.0.0.1:"
                + server.getAddress().getPort() + "/jwks";
    }

    void publish(String json) {
        body.set(json);
        responseCode.set(200);
    }

    void failWith(int status) {
        responseCode.set(status); // For example: 503 Service Unavailable
    }

    int requests() {
        return totalRequests.get();
    }

    @Override
    public void close() {
        server.stop(0);
    }
}
```

This is a test-only fixture; `http://127.0.0.1` is reachable only on the local machine. In production, use a trusted JWKS source, secure transport, and controlled egress targets. To simulate a **read timeout** rather than HTTP 503, use a test server capable of delaying responses past the configured timeout (such as WireMock's fixed delay).

In a `@SpringBootTest` class, use `@DynamicPropertySource` to supply the dynamic URI before Spring constructs the decoder:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import org.junit.jupiter.api.AfterAll;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

static final LocalJwksServer jwks = startJwks();

static LocalJwksServer startJwks() {
    try {
        return new LocalJwksServer();
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
}

@DynamicPropertySource
static void properties(DynamicPropertyRegistry registry) {
    registry.add("app.jwt.jwks-uri", jwks::url);
    registry.add("app.jwt.issuer", () -> JwtFixtures.ISSUER);
    registry.add("app.jwt.audience", () -> JwtFixtures.AUDIENCE);
}

@AfterAll
static void stopJwks() {
    jwks.close();
}
```

Place these `static` members **inside the test class**, not as standalone top-level Java snippets. Ensure the Spring test loads the `ApiSecurityConfig` shown earlier; if multiple filter chains or profiles exist, target the chain housing the Resource Server.

## 7. Testing with MockMvc and Real Bearer JWTs

Create a simple endpoint to confirm the JWT authenticated properly:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProbeController {
    @GetMapping("/api/probe")
    String probe() {
        return "verified";
    }
}
```

Inside a test class annotated with `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Autowired MockMvc mockMvc`, and the fixture above, write the valid-K1 test:

```java
import org.springframework.http.HttpHeaders;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@Test
void tokenSignedByPublishedK1_isAccepted() throws Exception {
    RSAKey k1 = JwtFixtures.signingKey("k1");
    jwks.publish(JwtFixtures.publicJwks(k1));
    String token = JwtFixtures.sign(k1);

    mockMvc.perform(get("/api/probe")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(content().string("verified"));
}
```

Do not use `@WithMockUser` or `.with(jwt())` in this test. Requests must pass through the real `BearerTokenAuthenticationFilter` and `JwtDecoder`, triggering JWKS fetching when the decoder needs a key.

Case where K2 is not yet in the JWKS:

```java
@Test
void tokenSignedByUnpublishedK2_isRejected() throws Exception {
    RSAKey k1 = JwtFixtures.signingKey("k1");
    RSAKey k2 = JwtFixtures.signingKey("k2");
    jwks.publish(JwtFixtures.publicJwks(k1));

    mockMvc.perform(get("/api/probe")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + JwtFixtures.sign(k2)))
            .andExpect(status().isUnauthorized());
}
```

These two examples are **independent scenarios**: they require fresh decoders/caches or proper isolation. If they share one Spring context whose cache retains keys from an earlier test, outcomes can become order-dependent. Use separate test classes, intentional `@DirtiesContext`, or a project-supported cache-reset mechanism. In a test explicitly testing *rotation*, by contrast, **keep the exact same decoder** to observe the warm cache.

To test key rotation on that same decoder, execute in sequence:

1. Publish `[K1]`, send a K1-signed JWT to warm the cache, and assert 200.
2. Update the JWKS at the same URL to `[K1,K2]`, **without recreating the decoder**.
3. Send a K2-signed JWT; record the response and the delta in `jwks.requests()` before and after the request.
4. If K2 is not yet accepted, inspect the configured refresh mechanism; where TTL/invalidation can be controlled, trigger it deterministically and re-test.
5. Switch the server to 503 and send K1- or K2-signed tokens (cached vs. uncached) to establish the exact boundary where the application continues operating offline.

Never use `Thread.sleep(...)` to wait out an unverified TTL; that is both slow and flaky. For **cold cache** scenarios, create a fresh decoder/context. For **warm cache** scenarios, keep the decoder and use deterministic clock/cache controls where available.

### Counting JWKS Fetch Calls

`LocalJwksServer.requests()` counts network calls. Tests can record:

```java
int before = jwks.requests();

mockMvc.perform(get("/api/probe")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + tokenSignedWithK2))
        .andExpect(status().isOk());

int jwksFetches = jwks.requests() - before;
// Evaluate jwksFetches against the application's refresh/cache contract.
```

Here `tokenSignedWithK2` is a real JWT from the fixture. When a test verifies "refetching occurred to pick up K2," assert that a fetch happened when **the mechanism under test** requires it; avoid weak assertions like `>= 0` and avoid hardcoding "exactly one GET" when the library may retry or perform secondary cache operations.

## 8. Cases to Cover When Evaluating Cache Boundaries

| Case | Setup | Expected Outcome or Evidence to Verify |
|---|---|---|
| A. First key works | JWKS has K1, unexpired K1-signed JWT. | 200, routed through real decoder. |
| B. New key not yet published | JWKS has only K1, K2-signed JWT. | Authentication fails; business logic does not run. |
| C. Both keys coexist | JWKS has K1+K2, cold decoder cache. | Tokens signed by either key are accepted when claims are valid. |
| D. Cache holds K1 when K2 is published | Warm K1, add K2 to JWKS, send K2 JWT. | Measure refresh timing, GET count, and K2 acceptance window. |
| E. JWKS 503 with unknown `kid` | Cache lacks token's key, network fails. | Unverified token must not be allowed. |
| F. JWKS 503 while cache holds K1 | Warm K1, break JWKS, send unexpired K1 JWT. | Establish when cache keeps things running and when it fails. |
| G. Retiring K1 | Warm K1, then JWKS contains only K2. | Measure lag before K1 is evicted from cache. |
| H. Signature spoofing | Header has `kid=k1` but signed with another key. | 401, business logic skipped; `kid` does not prove signature. |
| I. Invalid claims | Validly signed, but wrong `iss`/`aud` or expired `exp`. | Rejected even when the key is cached. |
| J. JWKS fetch timeout | Needed key absent from cache; server responds slower than timeout. | Request does not hang indefinitely and grants no access. |

**Fail closed** means that whenever an untrusted token cannot be verified, the application must never treat it as authenticated. The status code may depend on the exception handler, yet protected data must never be returned and business logic must never run for unverified tokens. For APIs with side effects, assert on mock dependencies or database state to prove business logic did not execute.

## 9. Common Mistakes

1. **Using `.with(jwt())` to test JWKS rotation:** this mocks `Authentication` and never forces the decoder to verify signatures or fetch keys; fine for authorization tests, insufficient for this lesson.
2. **Mocking `JwtDecoder`:** `@MockitoBean JwtDecoder` removes the exact JWKS/cache/network layer under test. Mock the decoder only when testing a controller receiving an already-valid JWT.
3. **Depending on a real IdP:** production JWKS endpoints can change unexpectedly or suffer DNS/TLS errors and rate limits. Use a local JWKS HTTP server for exact reproducibility.
4. **Sharing caches across independent tests:** K2 fetched in a prior test breaks the "cache holds only K1" precondition. Isolate decoders or reset caches deterministically.
5. **Confusing cache TTL with `exp`:** a cached key cannot save an expired token. Write a dedicated `exp` test case.
6. **Assuming deleting a key from JWKS revokes it immediately:** a resource server's cache may continue trusting K1 until refresh.
7. **Hardcoding Nimbus TTLs or GET counts:** refresh mechanics vary across versions and cache adapters. Test explicit behavior and record actual fetches.
8. **Checking only status codes:** a 401 can come from wrong issuer, audience, expired token, or missing key; verify fixture claims, safe logs, and business behavior.
9. **Allowing arbitrary algorithms/URIs from tokens:** the application must restrict allowed algorithms and fetch keys only from configured trusted JWKS URIs.
10. **Overlooking differences across network failures:** timeouts, 503s, and cache misses behave differently; never conclude "having a cache means everything always works offline."

## 10. Production Operations and Observability

Beyond tests, maintain a rotation policy with overlap windows, publish new keys before signing with them, enforce clear JWT lifetimes, and keep an incident revocation plan for compromised private keys. Configure timeouts and retries to prevent hung requests or JWKS request floods triggered by random `kid` values. Give caches tested TTLs, invalidation hooks, and issuer scoping.

Monitor authentication failure rates, JWKS timeouts, JWKS HTTP 5xx responses, refresh counts, and missing-`kid` events, while **never writing raw access tokens or private keys to logs**. You may log sanitized error codes and `kid` values for diagnostics. Mock-JWKS tests prove application configuration behavior, not every network characteristic of production.

## 11. When the Application Uses WebFlux

With a Reactive Resource Server, use `ReactiveJwtDecoder` (such as `NimbusReactiveJwtDecoder`) and `WebTestClient`, still sending real signed JWTs in the Bearer header:

```java
webTestClient.get()
        .uri("/api/probe")
        .headers(headers ->
                headers.setBearerAuth(JwtFixtures.sign(k2)))
        .exchange()
        .expectStatus().isOk();
```

This snippet assumes `k2` is published in the local JWKS and the Reactive decoder points to that URI. `mutateWith(mockJwt())` is handy when you only need to mock authentication/authorities, but it does not test JWKS, signatures, or timeouts. Do not infer the Reactive decoder's TTL or refresh behavior solely from Servlet results; verify the Reactive version and configuration independently.

## 12. Completion Checklist

- [ ] Tests use at least two independent RSA key pairs with distinct `kid` values; JWKS contains only public keys.
- [ ] Real signed tokens are sent via `Authorization: Bearer <JWT>`, exercising the real Resource Server filter and `JwtDecoder`.
- [ ] Cases cover K1 success, unpublished K2 rejection, K1/K2 overlap, and swapping the JWKS at the same URL while the cache is warm.
- [ ] Cases cover JWKS 503/timeout, cache miss, warm cache, K1 retirement, and bad signature/claims.
- [ ] Rejected requests never expose protected data or execute protected business logic.
- [ ] `iss`, `aud`, `exp`, and approved algorithms are verified alongside key lookup.
- [ ] TTL/refresh policies are documented for your library version, JWKS requests are tracked, and caches are isolated between independent tests.
- [ ] Nothing relies on arbitrary sleep delays or assumes removing a key from JWKS revokes old tokens instantaneously.

**Remember:** JWT key rotation coordinates **what the provider publishes, what key the token uses, and what the resource server caches**. Tests are meaningful only when they observe genuine signature verification and network key retrieval while confirming the application never accepts tokens lacking verified proof.
