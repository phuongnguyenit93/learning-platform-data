# Separating Remote Key Fetch Failures from Token Value Errors

An API using JWT Bearer tokens can reject the exact same request because it **could not retrieve the public key from the JWKS endpoint** or because **the token itself is genuinely invalid**. Both situations may surface as `401 Unauthorized`, an exception from `JwtDecoder`, or an "invalid token" message, yet troubleshooting and testing strategies must treat them differently. If the key-management service is experiencing an outage and a test concludes "invalid JWT signature," operators will look in the wrong place. Conversely, if a tampered JWT is only explained away as a JWKS fetch issue, the test missed the token integrity verification requirement.

In the **JWT and Real Tokens** chapter of **SPRING_SECURITY_TESTING**, we verify real authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** and **Reactive**. This lesson moves from `MockMvc`/`WebTestClient` to `JwtDecoder` and `ReactiveJwtDecoder`, explains the limits of mocked JWTs versus real signed tokens, and designs tests that separate **remote key fetch errors** from **token value errors**.

## 1. Understanding the Two Failure Axes

An asymmetrically signed JWT typically contains three segments: `header.payload.signature`. The header may declare `alg` (signing algorithm) and `kid` (key identifier). The Resource Server needs the matching **public** key to verify the signature; many applications fetch public keys from the token issuer's **JWKS (JSON Web Key Set)** URL.

Example JWT header and JWKS response (structural illustration only):

```json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "signing-key-2026-11"
}
```

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-key-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
```

The `n` value above is a placeholder, **not a JWKS usable for signature verification**. In real tests, export `n` and `e` from an RSA key pair dedicated to tests. The private key stays strictly on the signing side; the JWKS publishes only the public key.

There are at least two independent requirements:

1. **Key source is available and trusted:** the JWKS endpoint is reachable or a valid cached copy exists; the JWKS payload is well-formed and contains a key matching the algorithm and `kid`.
2. **Token is valid under application policy:** format is parseable, algorithm is permitted, signature verifies, timestamps `exp`/`nbf` are valid, and `iss`/`aud` plus custom claims satisfy requirements.

A network outage does not make a previously valid JWT's signature invalid. Nor does a `200 OK` from the JWKS make a bad signature valid.

| Key Source | Token Value | Valid Conclusion |
|---|---|---|
| JWKS reachable, right key | Valid signature and claims | JWT can authenticate, then authorization runs |
| JWKS reachable, right key | Bad signature / expired / wrong issuer | **Token or validation policy error** |
| JWKS returns 200 without matching key | `kid`/algorithm does not match published key set | **No matching key found**; investigate token, rotation, and config—not enough to blame the network |
| JWKS returns 503, timeout, DNS/TLS error | Token may or may not be valid | **Insufficient key material to judge signature**; only key retrieval is known to have failed |
| Right key already cached | Endpoint temporarily unreachable | Decoder **may** continue verifying tokens depending on cache/refresh settings; never assume an HTTP request is always sent |

Important point: a token with a wrong `kid` may cause the library to try reloading the JWKS. Seeing an outbound HTTP request to the JWKS is **not enough** to conclude the network failed; check what that HTTP request returned and whether a suitable key was present.

## 2. Tracing Each Step of Token Processing

For a Spring Security Resource Server using JWTs, the typical Servlet flow is:

```mermaid
flowchart TD
    A["Authorization: Bearer <JWT>"] --> B["BearerTokenAuthenticationFilter"]
    B -->|"Missing / malformed bearer"| C["Bearer token resolution / entry point"]
    B -->|"Token received"| D["JwtAuthenticationProvider"]
    D --> E["JwtDecoder / NimbusJwtDecoder"]
    E --> F["Read header, alg, kid"]
    F --> G{"Matching key in cache?"}
    G -->|"Not yet / refresh needed"| H["Fetch JWKS over HTTP"]
    H -->|"DNS, TLS, timeout, 5xx..."| I["Remote key source failure"]
    H -->|"Valid JWKS"| J["Select key"]
    G -->|"Yes"| J
    J -->|"No matching key"| K["Cannot verify JWT"]
    J -->|"Key found"| L["Verify signature"]
    L -->|"Invalid signature"| M["Invalid JWT"]
    L -->|"Valid"| N["Validate exp / nbf / iss / aud / claims"]
    N -->|"Failed"| M
    N -->|"Passed"| O["Create Authentication + authorities"]
    O --> P["HTTP authorization / method security"]
    P -->|"Insufficient permission"| Q["Typically 403"]
    P -->|"Sufficient permission"| R["Controller / handler"]
```

This diagram is a diagnostic model, not an exhaustive flowchart of every internal branch in a specific Spring Security/Nimbus version. For instance, JWT syntax errors may fail before the library needs any key; unsupported algorithms may also be blocked prior to fetching keys. Caching, refresh policies, key selectors, and decoder configuration can alter the exact observable order.

### Where Does Spring Security Handle Errors?

- **Servlet:** `BearerTokenAuthenticationFilter` extracts the Bearer token; `JwtAuthenticationProvider` invokes `JwtDecoder`; if authentication succeeds, a `JwtAuthenticationToken` is produced, followed by `AuthorizationFilter` and/or method security checks.
- **Reactive:** `AuthenticationWebFilter`, its corresponding authentication manager, and `ReactiveJwtDecoder` perform the reactive equivalent; `WebFilterChainProxy` and `AuthorizationWebFilter` enforce security on WebFlux.
- **Mocked JWTs in tests:** MockMvc's `jwt()` and WebTestClient's `mockJwt()` typically insert a pre-built `Authentication`, so they **do not test** sending real tokens over HTTP, reading JWKS, fetching keys, or verifying signatures.

Never infer the root cause solely from the HTTP status. Depending on exception propagation and entry point/error handler configuration, a key-source failure may surface as an authentication response, a server error response, or an exception raised inside the test. Capture **exception cause + JWKS endpoint state + when the decoder was invoked**.

## 3. JWKS, Issuer Discovery, and Easily Confused Settings

Spring Security OAuth2 Resource Server is commonly configured in one of these ways:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/demo
```

With `issuer-uri`, the Resource Server must obtain the provider's metadata, which may include `jwks_uri`. Querying **OIDC/OAuth2 metadata discovery** and querying **JWKS** are two distinct network calls. Depending on version and configuration, discovery can happen while creating the decoder/application or be deferred until first use. If startup fails at the metadata URL, you cannot call that a JWKS key-set download failure.

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/demo
          jwk-set-uri: https://identity.example.test/realms/demo/protocol/openid-connect/certs
```

Specifying `jwk-set-uri` can skip the startup network discovery step in the appropriate Resource Server setup while still using `issuer-uri` to validate the `iss` claim. If you configure only `jwk-set-uri`, do not assume the issuer is checked automatically; verify the active validators.

| External Component | Example Path | When Failing, Record |
|---|---|---|
| Issuer metadata | `/.well-known/openid-configuration` or issuer metadata endpoint | Actual URL called, HTTP status, discovery config, call timing |
| JWKS | `/protocol/openid-connect/certs`, `/.well-known/jwks.json` | HTTP status, timeout, TLS certificate, response format, `kid` values in key set |
| JWT | `Authorization: Bearer eyJ...` | Alg/`kid` and **safely decoded claims for debugging**, verification policy; never log raw tokens |

**Classification warning:** A `503` from the JWKS endpoint does not mean the API will automatically return `503`. The library may wrap an external outage into a `JwtException` or another exception. If your API must return a specific status for this scenario, design and test that error-handling policy explicitly rather than assuming Spring Security's default behavior.

## 4. Classifying by Evidence, Not Error Messages

### Group A — Remote Key Fetch Failures

Scenarios:

- DNS fails to resolve the JWKS endpoint hostname.
- TCP connect timeout or socket/read timeout.
- TLS handshake/certificate trust failure, mTLS errors, or proxy errors.
- HTTP `500`/`502`/`503`/`504` from the key provider.
- JWKS endpoint returns malformed JSON or a body that is not a JWK Set.
- Misconfigured authentication or proxy on the key endpoint yields `401`/`403`; this is a **key-service access error**, distinct from the HTTP 401/403 your API returns to its clients.

These errors belong to **key retrieval or key response parsing**. They can happen even with a completely valid JWT if the decoder has not cached the matching key yet.

### Group B — Token Value or Validation Failures

Scenarios:

- JWT has invalid compact syntax or lacks three segments.
- `alg` differs from the algorithm allowed by the decoder; e.g., token declares `none` while the API requires RS256.
- Signature does not match the public key.
- `kid` does not match any published key and the issuer did not actually sign with that key.
- `exp` has passed or `nbf` is still in the future; clock drift exceeds allowed leeway.
- `iss` does not match the trusted issuer, or `aud` omits the required audience.
- Business claims fail a custom `OAuth2TokenValidator<Jwt>`.

Many failures in this group can be verified with a **JWKS returning 200 containing the right key**. To prove cleanly that "the token is invalid," hold the key source constant and vary only the token.

### Group C — No Matching Key Found, Requiring Further Disambiguation

A token `kid` absent from the fetched JWKS could mean:

- The token was issued with an old key already removed from the JWKS.
- A forged token uses an arbitrary `kid`.
- Resource Server config points to the wrong realm/tenant/issuer.
- The issuer's new key has not propagated to the endpoint yet, or the cache has not refreshed.
- Algorithm, key type, or `use`/`key_ops` is incompatible even though `kid` matches.

If the JWKS returns **a valid 200 missing the key**, that is evidence of a **mismatch between token and key set**. If the library attempts to refresh the JWKS and the refresh times out, then you have **evidence of a key-fetch failure**. Both causes can occur together; never collapse them into a single "broken JWT" label.

## 5. Building a Two-Variable Controlled Test Matrix

Good test design keeps the token constant when varying the JWKS endpoint, and keeps the JWKS endpoint constant when varying the token:

| Test | JWKS Response | Token Sent to Decoder | Primary Assertion |
|---|---|---|---|
| Control A | `200`, public key A | JWT signed with private key A, unexpired | Decode succeeds |
| Control B | `200`, public key A | JWT signed with private key B sharing same `kid` | Invalid signature even though JWKS works |
| Control C | `200`, public key A | JWT signed with A, `exp` in the past | Token rejected due to timestamp |
| Control D | `200`, public key A | JWT signed with A, invalid `iss` | Rejected by issuer validator |
| Failure E | `503` | **Same valid JWT from A** | Decoder needs the key and cannot fetch it |
| Failure F | Timeout | **Same valid JWT from A** | Decoder hits I/O error while fetching key |
| Failure G | `200`, public key B | JWT signed with A, `kid` present only in A | No matching key found even though JWKS is healthy |

Do not reuse a decoder that already fetched the key in Control A to test Failure E: caching may keep it from contacting the JWKS again. To test the key-fetch path, use a **fresh** decoder, a token with a new `kid`, or an explicitly controlled cache configuration. Also verify that the mock JWKS server **actually received the request**. If no outbound request occurred, the test did not prove an outage scenario.

## 6. Testing JwtDecoder Directly with a Mock JWKS

Instead of calling a real issuer, stand up a local HTTP server in tests to serve JWKS responses per scenario. The example below uses **OkHttp MockWebServer**, **Nimbus JOSE + JWT**, and JUnit 5:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    // Add MockWebServer compatible with the OkHttp version managed by your project:
    testImplementation("com.squareup.okhttp3:mockwebserver:<compatible-version>")
}
```

`<compatible-version>` is a placeholder to replace with a version compatible with your project's BOM. The `com.nimbusds.jose.*`/`com.nimbusds.jwt.*` types are included in the JOSE dependency when using Spring Security OAuth2 JWT.

First, generate a test RSA key pair and sign JWTs with the **private key**; only the public key goes into the JWKS:

```java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import java.time.Instant;
import java.util.Date;

final class JwtFixtures {
    static RSAKey newRsaKey(String kid) throws Exception {
        return new RSAKeyGenerator(2048).keyID(kid).generate();
    }

    static String publicJwks(RSAKey key) {
        return new JWKSet(key.toPublicJWK()).toString();
    }

    static String signedToken(
            RSAKey key, String kid, Instant expiration, String issuer)
            throws Exception {
        Instant now = Instant.now();
        var claims = new JWTClaimsSet.Builder()
                .subject("alice")
                .issuer(issuer)
                .issueTime(Date.from(now))
                .notBeforeTime(Date.from(now.minusSeconds(5)))
                .expirationTime(Date.from(expiration))
                .claim("scope", "reports.read")
                .build();

        var header = new JWSHeader.Builder(JWSAlgorithm.RS256)
                .keyID(kid)
                .build();
        var jwt = new SignedJWT(header, claims);
        jwt.sign(new RSASSASigner(key.toPrivateKey()));
        return jwt.serialize();
    }

    private JwtFixtures() {}
}
```

Here `kid` is intentionally passed independently of the actual key so we can simulate a JWT signed with **key B** while declaring the `kid` of **key A**. That provides a controlled invalid-signature test. Never use production keys and never place private keys in the JWKS.

### 6.1. JWKS Available, Valid Token: Positive Control

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

class DecoderRemoteJwksTest {

    @Test
    void validTokenWorksWhenJwksIsAvailable() throws Exception {
        var signingKey = JwtFixtures.newRsaKey("kid-a");
        var token = JwtFixtures.signedToken(
                signingKey, "kid-a", Instant.now().plusSeconds(300),
                "https://issuer.example.test");

        var jwksServer = new MockWebServer();
        jwksServer.start();
        try {
            jwksServer.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody(JwtFixtures.publicJwks(signingKey)));

            var decoder = NimbusJwtDecoder
                    .withJwkSetUri(jwksServer.url("/jwks").toString())
                    .build();

            var jwt = decoder.decode(token);
            assertEquals("alice", jwt.getSubject());
            var request = jwksServer.takeRequest(3, TimeUnit.SECONDS);
            assertNotNull(request, "Decoder must actually call JWKS");
            assertEquals("/jwks", request.getPath());
        } finally {
            jwksServer.shutdown();
        }
    }
}
```

This example sets `jwk-set-uri` directly so it performs no issuer metadata discovery. The `iss` claim in this example is not validated unless an issuer validator is added; this is a test of **key loading and signature verification**, not the entire token policy.

### 6.2. JWKS Returns 200 but Token Signature Is Invalid

```java
@Test
void badSignatureIsTokenFailureNotJwksOutage() throws Exception {
    var publishedKey = JwtFixtures.newRsaKey("kid-a");
    var attackerKey = JwtFixtures.newRsaKey("kid-a");
    var forgedToken = JwtFixtures.signedToken(
            attackerKey, "kid-a", Instant.now().plusSeconds(300),
            "https://issuer.example.test");

    var server = new MockWebServer();
    server.start();
    try {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody(JwtFixtures.publicJwks(publishedKey)));

        var decoder = NimbusJwtDecoder
                .withJwkSetUri(server.url("/jwks").toString())
                .build();

        assertThrows(JwtException.class, () -> decoder.decode(forgedToken));
        assertNotNull(server.takeRequest(3, TimeUnit.SECONDS),
                "JWKS must be reachable in this test");
    } finally {
        server.shutdown();
    }
}
```

In the test above, `JwtException` is a sufficiently broad assertion for a decoder-level JWT verification error. Avoid asserting the full Nimbus/Spring Security error message, as wording can change across versions. The stronger evidence is that **the JWKS returned 200 with key A**, while the signature was generated with **private key B**.

### 6.3. Valid Token, but JWKS Returns 503

```java
@Test
void jwksUnavailableIsRemoteKeyFailure() throws Exception {
    var correctKey = JwtFixtures.newRsaKey("kid-a");
    var validToken = JwtFixtures.signedToken(
            correctKey, "kid-a", Instant.now().plusSeconds(300),
            "https://issuer.example.test");

    // Positive control: THIS exact token decodes when JWKS works.
    var healthyServer = new MockWebServer();
    healthyServer.start();
    try {
        healthyServer.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody(JwtFixtures.publicJwks(correctKey)));
        var healthyDecoder = NimbusJwtDecoder.withJwkSetUri(
                healthyServer.url("/jwks").toString()).build();
        assertEquals("alice", healthyDecoder.decode(validToken).getSubject());
        assertNotNull(healthyServer.takeRequest(3, TimeUnit.SECONDS));
    } finally {
        healthyServer.shutdown();
    }

    var server = new MockWebServer();
    server.start();
    try {
        server.enqueue(new MockResponse()
                .setResponseCode(503)
                .setHeader("Content-Type", "text/plain")
                .setBody("temporarily unavailable"));

        var decoder = NimbusJwtDecoder
                .withJwkSetUri(server.url("/jwks").toString())
                .build();

        assertThrows(JwtException.class, () -> decoder.decode(validToken));
        var request = server.takeRequest(3, TimeUnit.SECONDS);
        assertNotNull(request, "Must prove a JWKS fetch request occurred");
        assertEquals("/jwks", request.getPath());
    } finally {
        server.shutdown();
    }
}
```

Here the JWT is validly signed with `correctKey`; the reason the decoder could not verify it is that the key source returned an error. When you also need to inspect the **cause**, capture the thrown exception and examine the cause chain from the HTTP client/remote JWK source matching your library version, rather than hardcoding an internal exception class that may change. Some configurations may retry or cache, so the JWKS call count is not necessarily one; the test simply verifies that the mock endpoint was contacted.

> Snippets 6.2 and 6.3 are **methods added to the test class** from section 6.1, sharing the same imports and `JwtFixtures`. Add `import org.springframework.security.oauth2.jwt.JwtException;`. Do not paste these methods standalone outside a Java class.

### 6.4. JWKS Is Healthy, Token Is Expired

```java
@Test
void expiredTokenFailsAfterSuccessfulKeyRetrieval() throws Exception {
    var key = JwtFixtures.newRsaKey("kid-a");
    var expired = JwtFixtures.signedToken(
            key, "kid-a", Instant.now().minusSeconds(3600),
            "https://issuer.example.test");

    var server = new MockWebServer();
    server.start();
    try {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody(JwtFixtures.publicJwks(key)));

        var decoder = NimbusJwtDecoder
                .withJwkSetUri(server.url("/jwks").toString())
                .build();

        assertThrows(JwtValidationException.class,
                () -> decoder.decode(expired));
        assertNotNull(server.takeRequest(3, TimeUnit.SECONDS));
    } finally {
        server.shutdown();
    }
}
```

`JwtValidationException` shows that the JWT passed decoding and signature verification but failed Spring Security's validators. Add `import org.springframework.security.oauth2.jwt.JwtValidationException`. The timestamp in the example is shifted back one hour to avoid ambiguity from small clock skew; do not test expiration only a few milliseconds past the boundary when the goal is root-cause classification.

## 7. Issuer and Audience Are Claim Errors, Not JWKS Errors

A token with a valid signature that was issued for another issuer or audience must still be rejected. Having the matching key in the JWKS **does not automatically make a token valid for the resource server**.

```java
String trustedIssuer = "https://issuer.example.test";
String expectedAudience = "api://reports";

OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(trustedIssuer);

OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains(expectedAudience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Token audience is not accepted",
                        null));

decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
```

These types belong to `org.springframework.security.oauth2.core.*` and `org.springframework.security.oauth2.jwt.*`; place this snippet after instantiating `NimbusJwtDecoder` in tests or production configuration. `JwtValidators.createDefaultWithIssuer(...)` includes appropriate default validators plus issuer validation; audience is an API-specific policy.

Design three separate tests:

1. **JWT signed by A, JWKS A, valid `iss`, valid `aud`** -> decode succeeds.
2. **JWT signed by A, JWKS A, wrong `iss`, valid `aud`** -> issuer error.
3. **JWT signed by A, JWKS A, valid `iss`, wrong `aud`** -> audience error.

When building fixtures for these tests, add `.audience("api://reports")` or another value to `JWTClaimsSet.Builder`. Keep the signing key, `kid`, JWKS response, `exp`, and `nbf` constant. If a token violates multiple rules simultaneously, validator ordering or error aggregation may make the first reported message unstable; vary only one claim per test.

## 8. MockMvc: Never Use jwt() to Prove JWKS Works

Two tests may look similar yet measure **two different layers**.

### Layer 1: Mocking Authentication to Test Authorization

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void readScopeCanAccessReport() throws Exception {
    mockMvc.perform(get("/api/reports/7")
            .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isOk());
}
```

This case is appropriate when the goal is testing `hasAuthority("SCOPE_reports.read")`, `@PreAuthorize`, or a controller reading the principal. `jwt()` builds a mock authentication and **bypasses real Bearer token verification via JwtDecoder**. It offers zero proof that the app fetched the JWKS or rejected a bad signature.

### Layer 2: HTTP Authorization Header Containing a Real Signed JWT

```java
@Test
void signedBearerTokenPassesRealDecoder() throws Exception {
    String token = JwtFixtures.signedToken(
            testSigningKey,
            "kid-a",
            Instant.now().plusSeconds(300),
            "https://issuer.example.test");

    mockMvc.perform(get("/api/reports/7")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isOk());
}
```

This is a **test method snippet** meant for a `@SpringBootTest` with `@AutoConfigureMockMvc`, a real controller/HTTP security rule, a fixture `testSigningKey`, a Resource Server decoder pointing at the mock JWKS server, and the mock server response already queued before the request arrives. Never substitute `.with(jwt())`, `@WithMockUser`, or a mocked `JwtDecoder` when the goal is verifying the JWT validation path.

Example test property wiring a local JWKS via `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void jwtProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.security.oauth2.resourceserver.jwt.jwk-set-uri",
        () -> jwksServer.url("/jwks").toString());
}
```

`jwksServer` here is a mock server shared by the **test class** and must be started **before Spring creates the decoder**. Because `@DynamicPropertySource` uses a static method, manage the server/fixture lifecycle accordingly rather than grabbing a `@BeforeEach` instance arbitrarily. When running multiple tests, isolate each scenario with its own decoder/context or carefully manage cache and queued server responses.

To avoid confusion from unrelated security rules, JWKS verification tests should target **a real route with matching permissions**. A validly signed JWT carrying only a read scope may still return `403` on an endpoint requiring a write scope; that is an authorization denial, not a signature verification failure.

### Interpreting HTTP Responses Correctly

| HTTP Outcome | Can You Conclude Immediately? | Additional Evidence Needed |
|---|---|---|
| `401` on tampered signature | Not yet; could also be JWKS failure or entry point | JWKS 200, right key, matching validation exception |
| `401` when JWKS returns 503 | Not yet; that may be current decoder/filter behavior | Server received request, JWKS status 503, decoder had no cached key |
| `403` with valid JWT | Likely missing authority or method security | Created Authentication, claim-to-authority converter, matcher |
| `200` with `.with(jwt())` | Only proves test with mocked Authentication | Add real Bearer header test to prove JWT verification |
| `500`/`503` when JWKS is down | Only proves API returned an error per configuration | Inspect exception cause and app's error-mapping policy |

## 9. Reactive: WebTestClient and ReactiveJwtDecoder

With WebFlux, `mockJwt()` is an authorization test tool at the Authentication layer. It likewise does not fetch JWKS:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

@Test
void authorizedReactiveRequest() {
    webTestClient.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")))
            .get().uri("/api/reports/7")
            .exchange()
            .expectStatus().isOk();
}
```

To verify the real decoder, you can write direct tests against `ReactiveJwtDecoder`:

```java
var reactiveDecoder = NimbusReactiveJwtDecoder
        .withJwkSetUri(jwksServer.url("/jwks").toString())
        .build();

StepVerifier.create(reactiveDecoder.decode(realSignedToken))
        .assertNext(jwt -> assertEquals("alice", jwt.getSubject()))
        .verifyComplete();
```

This example requires `reactor-test`, a running JWKS server returning the corresponding public key, and `realSignedToken` signed with the test private key. For a key error:

```java
StepVerifier.create(reactiveDecoder.decode(realSignedToken))
        .expectError(JwtException.class)
        .verify();
```

Failure tests must use a **fresh decoder** or guarantee the cache does not hold the key yet, while switching the JWKS server to return `503`/timeout before subscribing. Avoid reusing the same `reactiveDecoder` that just succeeded, because a cached key can keep the failure branch from executing. An expiration case can assert the matching `JwtValidationException` while the JWKS still returns 200.

At the HTTP layer, `WebTestClient` sends the real signed JWT via the header:

```java
webTestClient.get()
        .uri("/api/reports/7")
        .headers(headers -> headers.setBearerAuth(realSignedToken))
        .exchange()
        .expectStatus().isOk();
```

Ensure the test client is bound to a WebFlux application context with a real **SecurityWebFilterChain** and a decoder pointing to the local JWKS—for example via `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).configureClient().build()` in an appropriate test setup. Without security filters installed, a 200 status does not prove the JWT was verified. Against a live server port, `WebTestClient` bound to the server also tests the HTTP path, provided the matching JWT test configuration is active.

## 10. Caching and Key Rotation: Common Sources of Flaky Tests

Suppose the issuer issues a JWT with `kid=key-01`. The Resource Server fetches the JWKS and caches this key. Later, the issuer rotates to `kid=key-02`; the new token can trigger the decoder to look up the new key:

```mermaid
sequenceDiagram
    participant Client
    participant API as Resource Server
    participant Cache as JWKS cache
    participant IdP as JWKS endpoint
    Client->>API: JWT kid=key-01
    API->>Cache: Look up key-01
    Cache-->>API: Found
    API-->>Client: Verify and check permissions
    Client->>API: JWT kid=key-02
    API->>Cache: Look up key-02
    Cache-->>API: Not found
    API->>IdP: Fetch / refresh JWKS
    alt JWKS 200 with key-02
        IdP-->>API: Updated JWKS
        API-->>Client: Verify and check permissions
    else JWKS 503 / timeout
        IdP-->>API: Service error
        API-->>Client: Respond per error handling
    else JWKS 200 missing key-02
        IdP-->>API: JWKS without key
        API-->>Client: Unable to verify JWT
    end
```

TTL values, refresh mechanisms, retry counts, cache sizes, and cache reuse depend on the decoder, HTTP client, and configuration. **Never assume** the first request always hits the JWKS or the second request always hits the cache. In tests:

- Create a dedicated decoder per key-source scenario or explicitly manage the cache supplied to the decoder.
- Use fresh `kid` values and key pairs when testing rotation to avoid accidentally matching a cached key.
- Observe actual requests arriving at the JWKS server, returned responses, and thrown exceptions.
- Never depend on test execution order when sharing a mock HTTP server.
- Do not hardcode "exactly one JWKS request" unless the test explicitly controls refresh/retry settings and the exact library version.

A common misdiagnosis example: test A just fetched the key successfully, test B makes the JWKS server return 503, yet test B's decoder still holds the cached key from A so the JWT succeeds. That may be completely valid runtime behavior, **not proof that JWKS outage handling was tested**.

## 11. Production Incident-Handling Rules

When the real JWKS endpoint has issues, the security rule is **never accept an unverified JWT**. If the cache still holds a valid public key that remains usable per policy, the decoder may continue verifying JWTs normally. However, a key-fetch failure must never degrade into "skip signature verification" or fabricating a trusted Authentication.

An application policy can distinguish:

| Issue Type | Priority Handling | Observability / Metrics to Record |
|---|---|---|
| Bad signature, expired token, wrong issuer/audience | Reject token per authentication policy | Validation error category, normalized issuer ID, clock skew |
| JWKS endpoint timeout/5xx | Reject or return temporary error per API design; allow valid cache if supported by decoder | Endpoint, timeout, HTTP status, failure count, timestamp of last successful key fetch |
| JWKS 200 missing `kid` | Check key rotation, issuer, tenant, and published key set | `kid`, list of key IDs (never private keys), refresh time |
| OAuth2/OIDC metadata discovery failure | Check issuer/discovery URL and startup phase | Metadata URL, HTTP/TLS response, decoder initialization logs |
| Valid JWT missing scope | Deny access per authorization policy | Converted authorities, applied resource/matcher |

Never return details like "signature invalid," "kid not found," or "JWK endpoint DNS failed" in public response bodies if they expose sensitive configuration or make the error contract abusable. Use internal error codes and correlation IDs for tracing, with access-restricted logs and metrics. **Never log entire Bearer tokens**, refresh tokens, or private keys; log only the minimal diagnostic metadata permitted by your project's security policy.

If an API needs to return `503 Service Unavailable` for a JWKS dependency outage, write explicit error handling and test it on Servlet/Reactive; never assume every `JwtException` represents a network outage. `JwtException` can also represent genuine token errors, so mapping all of them to 503 is both semantically wrong and distorts operational signals.

## 12. Checklist for Debugging a Failing JWT Test

1. **Confirm what the test actually checks:** if using `jwt()`/`mockJwt()`, you are testing authorization with a mock principal; to test JWK/decoder behavior, use real signed tokens and a real decoder.
2. **Trace the decoder's HTTP path:** `issuer-uri` may require metadata discovery; `jwk-set-uri` is the JWK Set address. Record the actual endpoint called by the code rather than assuming from intended configuration.
3. **Inspect the JWT header without trusting it:** `kid` and `alg` are client/token-supplied data, not yet verified. They guide key selection per decoder policy, never automatic token acceptance.
4. **Verify the JWKS server:** did the server receive a request, did it return 200/503/timeout, is the body a valid JWK Set, and does a key match `kid`/`alg`?
5. **Separate signature from claims:** use the same key pair with a validly signed token and alter only the signature; next, keep the signature valid and expire the token or change `iss`/`aud` to pinpoint the validator.
6. **Control caching:** use a fresh decoder for outage tests; manage TTL/refresh/`kid` so every test is reproducible.
7. **Look at both the exception and response layers:** the underlying decoder exception indicates the failure path; the HTTP status shows how the application mapped that exception to a response.
8. **Check authorization last:** a valid JWT can still return 403 due to missing scope/role or method security, or 404 due to routing.

An evidence template when reporting failures:

```text
Test case       : jwksUnavailableIsRemoteKeyFailure
Bearer input    : JWT signed by private key A, kid=kid-a, unexpired exp
Decoder         : NimbusJwtDecoder, JWK Set URI pointing to local mock server
JWKS request    : GET /jwks, actual request observed
JWKS response   : HTTP 503
Decoder result  : JwtException (check cause and message for your library version)
Classification  : REMOTE_KEY_FETCH_FAILED
HTTP API status : Tested separately per endpoint contract / error handler
```

And a matching control in the same format:

```text
Test case       : badSignatureIsTokenFailureNotJwksOutage
Bearer input    : JWT signed by private key B, header kid=kid-a
Decoder         : NimbusJwtDecoder, JWK Set URI pointing to local mock server
JWKS request    : GET /jwks, actual request observed
JWKS response   : HTTP 200, public key A with kid=kid-a
Decoder result  : JwtException (JWT verification error)
Classification  : TOKEN_SIGNATURE_INVALID
HTTP API status : Tested separately per endpoint contract / entry point
```

The labels `REMOTE_KEY_FETCH_FAILED` and `TOKEN_SIGNATURE_INVALID` are merely **test-report classification tags**, not default Spring Security exception codes.

## 13. Hands-On Exercise

Suppose the application allows `GET /api/invoices/42` with authority `SCOPE_invoices.read`. The trusted issuer is `https://id.example.test`, audience is `api://invoices`, and the JWKS endpoint is replaced by a local mock server in tests.

Write independent tests to:

1. Generate key A, publish public key A in the JWKS, and sign JWT A with valid `kid`, `exp`, `iss`, `aud`, and `scope`. Send via HTTP Bearer and verify the endpoint succeeds.
2. Keep JWKS A returning 200, sign a JWT with private key B while declaring A's `kid`. Prove the decoder rejects the signature even though the key source is healthy.
3. Keep JWT A from step 1, create a fresh decoder, and switch the JWKS response to 503. Verify an HTTP request hit the JWKS, the decoder failed, and record the cause as key retrieval.
4. Have the JWKS return 200 with key A, but sign an expired JWT; confirm a timestamp/validation error without blaming the network.
5. Change only the `aud` claim to `api://other` with an audience validator installed. Prove the signature remains valid while policy rejects it.
6. With a valid JWT carrying only `SCOPE_invoices.write`, verify HTTP `403` due to missing `SCOPE_invoices.read`; keep it distinct from both decoder failure groups.
7. Repeat the experiments with `NimbusReactiveJwtDecoder` or `WebTestClient` and explain why `mockJwt()` is insufficient for testing JWKS connectivity.

**Completion criteria:** Every conclusion rests on at least one **positive control**, one **controlled input change**, and **evidence about the key source** (response or request log). Test documentation separates key-fetch errors, token-validation errors, and authorization errors—never diagnosing the root cause from `401` or an exception snippet alone.
