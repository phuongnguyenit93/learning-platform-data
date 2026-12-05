# Expired Tokens, Clock Skew, or Key Caching Making Tests Flaky

A Spring Security test can pass on a developer's machine yet intermittently fail on CI from the exact same source code: early in the morning the token is accepted, minutes later it returns `401 Unauthorized`; a JWT freshly signed with a new key is sometimes valid and sometimes rejected; or the test fails only when run alongside other classes. Three distinct root-cause groups are often lumped together: **expired tokens**, **component clock skew**, and **stale public-key/JWKS caches after key rotation**.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module. The module teaches how to verify real authentication, authorization, and HTTP protection using `spring-security-test` across Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied cases. The material below walks from identifying the failing layer to creating deterministic fixtures, writing genuinely signed JWT tests, simulating JWKS/key rotation, checking CI state, and avoiding "fixes" that weaken security policy.

> **Important rule:** Never make tests green by removing `exp` checks, inflating clock skew arbitrarily, disabling signature verification, or changing `401` to `200`. Separate **timestamp errors**, **key lookup/verification errors**, **claim errors**, and **authorization errors**, then design tests that control the exact cause.

## 1. Three Incident Groups with Similar Symptoms

An HTTP Resource Server typically returns the same `401` status for many authentication failures. Therefore, status alone cannot pinpoint the cause.

| Group | Technical condition | Typical symptom | Verification path |
|---|---|---|---|
| **Expired token** | `exp` falls outside validator's accepted window | Delayed test gets `401`; fixture reused across runs | Check `exp`, clock, fixture creation time, and real validator |
| **Not-yet-valid token** | `nbf` is in the future relative to verifier's clock | CI gets `401` right after issuance; retry passes shortly after | Check `nbf`, issuer/resource server clocks, skew |
| **Clock skew** | Authorization Server and Resource Server read different times | Same token accepted on one node yet rejected on another | Compare UTC time and leeway policy |
| **Stale JWKS cache** | Decoder still uses older public key set | JWT `kid=new` rejected until fresh JWKS fetched | Check JWKS URL, `kid`, public keys, cache lifecycle |
| **Misordered key rotation** | Issuer signs with new key before JWKS publishes it | New tokens fail with `401` en masse after deploy | Check ordering of publish key / start signing / retire key |
| **Bad signature** | Token signed with private key not matching public JWK | `401` even when timestamps are valid | Keep valid claims, vary only the signing key |
| **Wrong `iss`/`aud`** | JWT not meant for trusted issuer/API | `401` despite valid JWKS and timestamps | Test each validator independently |
| **Missing scope/role** | Authenticated JWT lacks required authority | Usually `403` on permission-gated endpoints | Check converter, matchers, and authorities |
| **Missing Bearer** | Header never sent or dropped by client | Usually `401` | Check test client, `Authorization` scheme, and chain |

An intermittent "`401`" can also come from the test harness, network/JWKS endpoint, OS clock drift, OAuth2 Client token caching, or parallel test execution. Never draw conclusions from a single `invalid_token` log line alone.

### 1.1. Two Test Paths That Cannot Substitute for Each Other

```java
// Testing authorization with a mocked Authentication:
mvc.perform(get("/api/reports")
        .with(jwt()
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

Spring Security Test's `jwt()` **does not verify raw JWT signatures or expiration**. This test can stay green even when the decoder/JWKS is misconfigured.

```java
// Testing the real Bearer authentication path:
http.get()
    .uri("/api/reports")
    .headers(h -> h.setBearerAuth(signedJwt))
    .exchange()
    .expectStatus().isOk();
```

The second snippet tests the decoder only when `http` calls the app over HTTP or a wired security stack, `signedJwt` is a genuinely signed JWT, and `JwtDecoder`/`ReactiveJwtDecoder` is **not mocked**. Identify the test type clearly before diagnosing.

## 2. Authentication Flow and Observable Failure Points

```mermaid
flowchart TD
    A["HTTP Authorization: Bearer JWT"] --> B["SecurityFilterChain / SecurityWebFilterChain"]
    B --> C["Bearer token extraction"]
    C --> D["JwtDecoder / ReactiveJwtDecoder"]
    D --> E{"Trusted public key for alg/kid?"}
    E -->|No| J["401: key lookup / trust error"]
    E -->|Yes| F{"Valid JWS signature?"}
    F -->|No| J
    F -->|Yes| G{"iss, aud, exp, nbf... valid?"}
    G -->|No| H["401: claim/timestamp validation"]
    G -->|Yes| I["JWT becomes Authentication + authorities"]
    I --> K{"Authorized for endpoint/resource?"}
    K -->|No| L["403 or 404 per policy"]
    K -->|Yes| M["Controller / Service"]
```

Each layer has a distinct responsibility:

1. **Bearer extraction**: Was the header received properly?
2. **JWS/key verification**: Is there a trusted key, valid algorithm, and valid signature?
3. **JWT validation**: Do issuer, audience, timestamps, token type, and other claims satisfy policy?
4. **Authority conversion**: From `scope`/`scp`/roles to `SCOPE_...` or configured authorities.
5. **Authorization**: Do endpoint and object-level policies allow or deny?
6. **Business side effects**: Zero unauthorized writes/commands if any earlier step rejected the request.

`401` does not imply "definitely an expired JWT"; `403` does not imply "definitely a wrong scope," as CSRF or custom handlers can also yield those statuses. Always keep a positive control and inputs that break **one condition at a time**.

## 3. Understanding exp, nbf, iat, and UTC Time Properly

JWTs express NumericDates as Unix epoch timestamps in **UTC seconds**. Three common claims:

- `exp` (*expiration time*): token must not be accepted after this instant, except for verifier-allowed leeway.
- `nbf` (*not before*): token is not yet valid before this instant, potentially with leeway.
- `iat` (*issued at*): issuance timestamp; does **not** automatically substitute for `exp` and `nbf`, nor do all validators reject a future `iat` unless configured.

Example decoded JWT payload for **internal test reading**, not a raw token to log:

```json
{
  "iss": "https://issuer.example.invalid",
  "sub": "alice",
  "aud": ["reports-api"],
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893459600,
  "scope": "reports.read"
}
```

These numbers illustrate format only; do **not** hardcode static timestamps in integration suites expected to run for months. Each test run should generate timestamps from a controllable clock or use `Clock.fixed(...)` in validator unit tests.

### 3.1. Seconds vs. Milliseconds Unit Mismatch

This is a frequent test-fixture bug:

```java
long epochMilliseconds =
        System.currentTimeMillis();

// Wrong if NumericDate claim expects seconds:
claims.claim("exp", epochMilliseconds);
```

Epoch milliseconds are ~1,000 times larger than epoch seconds, making tokens appear valid far into the future. The inverse bug passes epoch seconds where a parser expects milliseconds when constructing `Date`.

Prefer explicitly typed time APIs:

```java
Instant now = Instant.now();

Date issuedAt = Date.from(now);
Date expiresAt = Date.from(
        now.plus(Duration.ofMinutes(10)));
```

When handling JSON NumericDates, use `Instant.getEpochSecond()` or let the JWT/JWS library perform conversion. Never pass raw untyped `long` values without clear units.

### 3.2. Time Zones Do Not Directly Alter JWT Epochs

A UTC epoch `exp` does not "expire early" simply because the runner uses timezone `Asia/Ho_Chi_Minh` instead of UTC. Failures occur when **fixture code parses local date-time strings**, omits offsets, or converts `LocalDateTime` to `Instant` using different time zones.

Use:

```java
Instant fixedNow =
        Instant.parse("2032-01-15T10:00:00Z");
```

rather than:

```java
// This value lacks a timezone/offset:
LocalDateTime ambiguous =
        LocalDateTime.parse(
            "2032-01-15T10:00:00");
```

If local calendar formatting is needed, choose an explicit `ZoneId` before converting to `Instant`; token validation itself always compares absolute instants.

## 4. Clock Skew: Leeway Is a Policy, Not a Flakiness Patch

A Resource Server's clock might run 20 seconds ahead of the issuer. A token just issued with `nbf=now` could be rejected at the boundary by a faster/slower node. Spring Security's `JwtTimestampValidator` supports **clock skew** for bounded tolerance; Spring Security documentation notes a default of around **60 seconds** in documented Resource Server setups. Check your exact version and active validator—**never assume every custom decoder keeps that default**.

Illustrative model with a 30-second skew:

```text
Resource Server now = 10:00:00Z
skew = 30 seconds

exp = 09:59:50Z  → may be accepted as within leeway
exp = 09:58:00Z  → must be rejected as too far past

nbf = 10:00:20Z  → may be accepted as within leeway
nbf = 10:02:00Z  → must be rejected as too far in the future
```

Exact boundary comparisons depend on the implementation (`isBefore`/`isAfter`); **do not write wall-clock tests within one millisecond of the boundary**.

### 4.1. Do Not Raise Skew to Hours Just to Turn Red Tests Green

A change like:

```java
new JwtTimestampValidator(
        Duration.ofHours(24));
```

lets long-expired or premature tokens be accepted. That **widens the trust boundary** rather than fixing tests. Choose skew based on security requirements, time synchronization infrastructure, and your identity provider profile. To test expired tokens, construct tokens expired **well beyond the skew** rather than enlarging skew.

### 4.2. Clock Skew Cannot Cure Unbounded Clock Drift

If two nodes drift apart by minutes or hours, fix clock/NTP synchronization and health monitoring. Never hide system drift with test fixtures or validators. In CI, log UTC metadata, error categories, and build agent IDs **without raw credentials** to spot node-drift patterns.

## 5. Why Thread.sleep() Is Usually the Wrong Fix

An anti-pattern:

```java
String token = issueJwtExpiringInOneSecond();

Thread.sleep(1500);

mvc.perform(get("/api/reports")
        .header("Authorization",
                "Bearer " + token))
    .andExpect(status().isUnauthorized());
```

Why this is unstable:

- CI/scheduler speeds vary.
- `exp` may still fall inside clock skew.
- Tests waste time needlessly.
- Adjusting validator skew flips the outcome.
- Cannot separate expiration bugs from signature/JWKS bugs.
- If the test uses mock authentication, the token isn't decoded no matter how long you sleep.

Better alternatives:

- For **validator unit tests**, use `Clock.fixed()` and `Jwt` objects with explicit `exp`/`nbf`.
- For **HTTP integration**, sign test tokens with `exp` well in the past beyond skew and `nbf` in the past; keep signature and issuer/audience valid.
- For **OAuth2 Client refresh**, control authorized-client expiry via fixtures or configured clocks and test against a token endpoint/stub rather than waiting for real access tokens to expire.
- For **JWKS caches**, use cache lifecycles/clocks or isolate decoders per test instead of sleeping to guess refresh timings.

## 6. Unit Testing JwtTimestampValidator with a Fixed Clock

Low-level checks verify precisely how the validator evaluates `exp` and `nbf`, decoupled from HTTP, signatures, and JWKS.

Illustrative Java/JUnit 5 + AssertJ code:

```java
class JwtTimestampValidatorTest {

    private static final Instant NOW =
        Instant.parse("2032-01-15T10:00:00Z");

    private static final Duration SKEW =
        Duration.ofSeconds(30);

    private final JwtTimestampValidator validator =
        new JwtTimestampValidator(SKEW);

    @BeforeEach
    void setClock() {
        validator.setClock(
            Clock.fixed(NOW, ZoneOffset.UTC));
    }

    private Jwt jwt(
            Instant notBefore,
            Instant expiresAt) {

        return Jwt.withTokenValue(
                "fixture-only-not-a-signed-token")
            .header("alg", "RS256")
            .subject("alice")
            .issuedAt(NOW.minusSeconds(3600))
            .notBefore(notBefore)
            .expiresAt(expiresAt)
            .build();
    }

    @Test
    void validWindowIsAccepted() {
        Jwt token = jwt(
            NOW.minusSeconds(60),
            NOW.plusSeconds(600));

        assertThat(validator.validate(token)
            .hasErrors()).isFalse();
    }

    @Test
    void expiryFarBeyondSkewIsRejected() {
        Jwt token = jwt(
            NOW.minusSeconds(3600),
            NOW.minusSeconds(120));

        assertThat(validator.validate(token)
            .hasErrors()).isTrue();
    }

    @Test
    void notBeforeFarBeyondSkewIsRejected() {
        Jwt token = jwt(
            NOW.plusSeconds(120),
            NOW.plusSeconds(600));

        assertThat(validator.validate(token)
            .hasErrors()).isTrue();
    }

    @Test
    void expiryInsideConfiguredLeewayIsAccepted() {
        Jwt token = jwt(
            NOW.minusSeconds(3600),
            NOW.minusSeconds(10));

        assertThat(validator.validate(token)
            .hasErrors()).isFalse();
    }
}
```

Imports:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;

import static org.assertj.core.api.Assertions.assertThat;
```

**Test limitation:** `Jwt` objects come straight from the builder rather than signed JWS strings. This measures only `JwtTimestampValidator`; it does not prove `NimbusJwtDecoder` verified signatures or issuer/audience. That is intentional: **each test should fail for one reason**.

### 6.1. When Should You Test Right at the Boundary?

You can test right at `exp ± skew` when using a **fixed clock** and knowing the implementation's `isBefore`/`isAfter` contract. However, unless proving exact nanosecond boundary semantics, place timestamps **well away from the boundary** so non-business technical changes do not cause spurious failures.

### 6.2. Watch Out When Composing Validators Yourself

When replacing a decoder's validator:

```java
decoder.setJwtValidator(customValidator);
```

you **replace** the default validator suite instead of appending to it. Thus, adding an audience check while forgetting timestamp/issuer checks can let expired tokens pass.

A complete suite typically needs:

```java
OAuth2TokenValidator<Jwt> validators =
    new DelegatingOAuth2TokenValidator<>(
        new JwtTimestampValidator(
            Duration.ofSeconds(30)),
        new JwtIssuerValidator(expectedIssuer),
        audienceValidator);
```

`audienceValidator` must match your API contract. If your version/framework also uses a token-type or RFC 9068 profile validator, retain those rules when customizing rather than keeping only the three in this example. Separate `exp` and `iss` tests catch accidental removal of defaults.

## 7. Explicit Resource Server Config Preserving Validators

Suppose an API accepts only RS256 JWTs from a trusted issuer with audience `reports-api`. A Servlet app can use:

```java
@Configuration(proxyBeanMethods = false)
class JwtValidationConfig {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${app.jwt.jwks-uri}")
                String jwksUri,
            @Value("${app.jwt.issuer}")
                String expectedIssuer,
            @Value("${app.jwt.audience}")
                String expectedAudience) {

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder
                .withJwkSetUri(jwksUri)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> audience =
            jwt -> jwt.getAudience() != null
                    && jwt.getAudience()
                        .contains(expectedAudience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Invalid audience",
                        null));

        OAuth2TokenValidator<Jwt> validators =
            new DelegatingOAuth2TokenValidator<>(
                new JwtTimestampValidator(
                    Duration.ofSeconds(30)),
                new JwtIssuerValidator(expectedIssuer),
                audience);

        decoder.setJwtValidator(validators);
        return decoder;
    }
}
```

Imports:

```java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
```

**Key points to understand:**

- JWKS verifies **signatures**; it does not decide issuer/audience/time on its own.
- `JwtTimestampValidator` checks timestamps with the chosen skew.
- `JwtIssuerValidator` checks the issuer.
- Audience validator ensures the token is **intended for this API**.
- Authority converters and `SecurityFilterChain` check scopes/roles downstream.
- This config illustrates common rules; your app may enforce additional claim/token-type/profile validators that **must not be dropped**.

When using Spring Boot auto-config with `issuer-uri` and `jwk-set-uri`, Spring Security supplies defaults per version. Whenever defining a custom `JwtDecoder` bean, audit every validation requirement: replacing the bean can inadvertently drop the issuer validator.

## 8. Generating Genuinely Signed JWTs for Integration Tests

To test the real HTTP authentication path, generate a test private key to sign JWTs and expose the public key for Resource Server verification. Never put production secrets/keys in fixtures.

Factory pattern using Nimbus JOSE/JWT:

```java
static RSAKey newKey(String kid) {
    try {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);

        KeyPair pair = generator.generateKeyPair();

        return new RSAKey.Builder(
                (RSAPublicKey) pair.getPublic())
            .privateKey(
                (RSAPrivateKey) pair.getPrivate())
            .keyID(kid)
            .build();
    } catch (GeneralSecurityException exception) {
        throw new IllegalStateException(
            "Cannot create test key", exception);
    }
}
```

Signing the token:

```java
static String signedJwt(
        RSAKey key,
        String issuer,
        List<String> audience,
        Instant issuedAt,
        Instant notBefore,
        Instant expiresAt,
        String scope) throws Exception {

    JWTClaimsSet claims =
        new JWTClaimsSet.Builder()
            .issuer(issuer)
            .subject("alice")
            .audience(audience)
            .issueTime(Date.from(issuedAt))
            .notBeforeTime(Date.from(notBefore))
            .expirationTime(Date.from(expiresAt))
            .claim("scope", scope)
            .jwtID(UUID.randomUUID().toString())
            .build();

    SignedJWT token = new SignedJWT(
        new JWSHeader.Builder(JWSAlgorithm.RS256)
            .keyID(key.getKeyID())
            .build(),
        claims);

    token.sign(new RSASSASigner(
        key.toRSAPrivateKey()));

    return token.serialize();
}
```

Key imports:

```java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.UUID;
```

**Put only public JWKs in the JWKS endpoint:**

```java
String jwksJson = new JWKSet(
        key.toPublicJWK()).toString();
```

Never pass `new JWKSet(key)` containing full private key material as an HTTP response; uncontrolled serialization could expose secrets. `.toPublicJWK()` enforces a clean boundary.

### 8.1. Generating Timestamps Far from Boundaries to Reduce Flakiness

```java
Instant now = Instant.now();

String valid = signedJwt(
    trustedKey, expectedIssuer,
    List.of("reports-api"),
    now.minusSeconds(60),
    now.minusSeconds(60),
    now.plusSeconds(600),
    "reports.read");

String expired = signedJwt(
    trustedKey, expectedIssuer,
    List.of("reports-api"),
    now.minusSeconds(3600),
    now.minusSeconds(3600),
    now.minusSeconds(600),
    "reports.read");

String notYetValid = signedJwt(
    trustedKey, expectedIssuer,
    List.of("reports-api"),
    now.minusSeconds(10),
    now.plusSeconds(600),
    now.plusSeconds(1200),
    "reports.read");
```

With 30/60-second skews, ±600-second offsets sit safely away from typical boundaries. If CI genuinely suffers tens of minutes of clock drift, fix time synchronization instead of lengthening lifetimes indefinitely. When exact boundary testing is required, use `Clock.fixed()` in validator tests.

## 9. Controlled HTTP JWKS Stub Instead of Calling a Real IdP

A reliable integration test should never depend on a production IdP's JWKS endpoint, public networks, or expiring secrets.

Using `MockWebServer`, build a local server serving test-key JWKS JSON:

```java
final class TestJwksServer implements AutoCloseable {

    private final AtomicReference<String> document =
        new AtomicReference<>();

    private final MockWebServer server =
        new MockWebServer();

    TestJwksServer(RSAKey initialKey)
            throws IOException {

        publish(initialKey);

        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(
                    RecordedRequest request) {

                if ("/jwks".equals(request.getPath())) {
                    return new MockResponse()
                        .setResponseCode(200)
                        .setHeader(
                            "Content-Type",
                            "application/json")
                        .setBody(document.get());
                }

                return new MockResponse()
                    .setResponseCode(404);
            }
        });

        server.start();
    }

    void publish(RSAKey... publicKeys) {
        List<JWK> keys = Arrays.stream(publicKeys)
            .map(RSAKey::toPublicJWK)
            .map(jwk -> (JWK) jwk)
            .toList();

        document.set(
            new JWKSet(keys).toString());
    }

    String jwksUri() {
        return server.url("/jwks").toString();
    }

    @Override
    public void close() throws IOException {
        server.shutdown();
    }
}
```

Imports:

```java
import com.nimbusds.jose.jwk.JWK;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import java.io.IOException;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
```

`TestJwksServer` is a **test fixture**. `publish(keyA, keyB)` publishes the corresponding public keys. Start the server before the app/decoder needs the URI; decoder requests travel over HTTP loopback.

Do not log `RecordedRequest.toString()` in full when requests might contain credentials. JWKS GETs need no raw Bearer tokens, yet token/introspection stubs in the same suite might receive Basic client secrets or refresh tokens.

### 9.1. Configure JWKS URI and Issuer Independently

A test configuration might look like:

```yaml
app:
  jwt:
    issuer: https://issuer.example.invalid
    audience: reports-api
    jwks-uri: http://127.0.0.1:<test-port>/jwks
```

`issuer` remains a logical identity URI and must **match the token's `iss`**. The JWKS URI can point to localhost in tests; there is no need to fake `iss` as `http://localhost:...` just because keys are served locally. When using metadata discovery via `issuer-uri`, stub the metadata endpoint or configure `jwk-set-uri` directly per framework mechanics—do not conflate the two features.

## 10. Servlet: HTTP Tests Separating Expiry, Signature, Issuer, and Audience

Assume the app uses section 7's configuration, `SecurityFilterChain` guards `GET /api/reports` with `SCOPE_reports.read`, and a controller returns a marker.

```java
@Bean
SecurityFilterChain reportChain(HttpSecurity http)
        throws Exception {

    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.GET, "/api/reports")
                .hasAuthority("SCOPE_reports.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}
```

Simple controller:

```java
@RestController
class ReportController {

    @GetMapping("/api/reports")
    Map<String, String> reports() {
        return Map.of(
            "data", "AUTHORIZED_REPORT_MARKER");
    }
}
```

Real HTTP tests can use `@SpringBootTest(RANDOM_PORT)` and `WebTestClient.bindToServer()` even when the server is Spring MVC Servlet:

```java
@SpringBootTest(
    webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReportBearerHttpIT {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(
                Duration.ofSeconds(3))
            .build();
    }

    private void expect(
            String token, HttpStatus status) {

        client.get()
            .uri("/api/reports")
            .headers(h ->
                h.setBearerAuth(token))
            .exchange()
            .expectStatus()
            .isEqualTo(status);
    }

    // test methods using signedJwt(...) factory
}
```

`expectStatus().isEqualTo(status)` is Spring WebTestClient's API; `HttpStatus` constants represent expected statuses. In real code, use `expectStatus().isOk()`/`isUnauthorized()` where preferred.

### 10.1. Mandatory Positive Control

```java
@Test
void validSignedJwtReachesController()
        throws Exception {

    Instant now = Instant.now();
    String jwt = signedJwt(
        trustedKey, expectedIssuer,
        List.of("reports-api"),
        now.minusSeconds(60),
        now.minusSeconds(60),
        now.plusSeconds(600),
        "reports.read");

    client.get()
        .uri("/api/reports")
        .headers(h -> h.setBearerAuth(jwt))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.data")
            .isEqualTo("AUTHORIZED_REPORT_MARKER");
}
```

If the JWKS endpoint is broken, the issuer is wrong, or the authority converter fails, the positive control turns red. Without a positive control, an entire suite of invalid-JWT `401` tests could stay green while the decoder rejects **every token**.

### 10.2. Expired JWT with Everything Else Valid

```java
@Test
void expiredJwtIsUnauthorized()
        throws Exception {

    Instant now = Instant.now();
    String jwt = signedJwt(
        trustedKey, expectedIssuer,
        List.of("reports-api"),
        now.minusSeconds(3600),
        now.minusSeconds(3600),
        now.minusSeconds(600),
        "reports.read");

    expect(jwt, HttpStatus.UNAUTHORIZED);
}
```

A token with `exp=now.minusSeconds(1)` may still fall inside clock skew and is **not** a reliable fixture for expired-token tests.

### 10.3. Future nbf

```java
@Test
void jwtNotYetValidIsUnauthorized()
        throws Exception {

    Instant now = Instant.now();
    String jwt = signedJwt(
        trustedKey, expectedIssuer,
        List.of("reports-api"),
        now.minusSeconds(10),
        now.plusSeconds(600),
        now.plusSeconds(1200),
        "reports.read");

    expect(jwt, HttpStatus.UNAUTHORIZED);
}
```

### 10.4. Wrong Issuer or Audience, Without Intentionally Bad Timestamps

```java
@Test
void wrongAudienceIsUnauthorized()
        throws Exception {

    Instant now = Instant.now();
    String jwt = signedJwt(
        trustedKey, expectedIssuer,
        List.of("payments-api"),
        now.minusSeconds(60),
        now.minusSeconds(60),
        now.plusSeconds(600),
        "reports.read");

    expect(jwt, HttpStatus.UNAUTHORIZED);
}

@Test
void wrongIssuerIsUnauthorized()
        throws Exception {

    Instant now = Instant.now();
    String jwt = signedJwt(
        trustedKey,
        "https://other-issuer.example.invalid",
        List.of("reports-api"),
        now.minusSeconds(60),
        now.minusSeconds(60),
        now.plusSeconds(600),
        "reports.read");

    expect(jwt, HttpStatus.UNAUTHORIZED);
}
```

### 10.5. Bad Signature with the Same kid

```java
@Test
void wrongPrivateKeyIsUnauthorized()
        throws Exception {

    Instant now = Instant.now();

    // foreignKey has the same kid yet a DIFFERENT private key;
    // foreignKey's public key is NOT in the JWKS.
    String jwt = signedJwt(
        foreignKey, expectedIssuer,
        List.of("reports-api"),
        now.minusSeconds(60),
        now.minusSeconds(60),
        now.plusSeconds(600),
        "reports.read");

    expect(jwt, HttpStatus.UNAUTHORIZED);
}
```

Using the same `kid` exercises signature verification against the discovered public key; with an unknown `kid`, the decoder may reject earlier because **no key was found**. Test both cases separately when diagnosing JWKS/cache behavior.

### 10.6. Valid Token with Wrong Scope: This Is Not Expiry

```java
@Test
void validJwtWithoutReadScopeIsForbidden()
        throws Exception {

    Instant now = Instant.now();
    String jwt = signedJwt(
        trustedKey, expectedIssuer,
        List.of("reports-api"),
        now.minusSeconds(60),
        now.minusSeconds(60),
        now.plusSeconds(600),
        "reports.export");

    expect(jwt, HttpStatus.FORBIDDEN);
}
```

This tests that authentication succeeded while authorization denied access. If a wrong-scope token returns `401`, check claim validation policy or decoder; if `200`, check converter/HTTP matchers.

**Fixture wiring:** `trustedKey`, `foreignKey`, `expectedIssuer`, `client`, and `@DynamicPropertySource` configuration must be wired in the actual test class/fixture. Not every snippet in this lesson is a standalone runnable file if copied individually.

## 11. MockMvc: Tests Policy Behavior, Not Token Clocks or JWKS

In Servlet apps, `MockMvc` is fast and convenient:

```java
mvc.perform(get("/api/reports")
        .with(jwt()
            .jwt(j -> j
                .subject("alice")
                .expiresAt(
                    Instant.now().minusSeconds(600)))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This is a **valid and expected outcome of a mock test**: the `Jwt` object is injected directly into authentication so the decoder never verifies `exp`. Therefore, this test **must never be used** to conclude expired tokens are accepted in production.

If you want `MockMvc` to test the real Bearer path, send `Authorization: Bearer <signedJwt>` through `MockMvc` with a real `SecurityFilterChain` and decoder, **without** `.with(jwt())`. You do not strictly need an open socket to run the decoder, provided the test does not mock/bypass security.

### 11.1. @WithMockUser Checks JWT Expiration Even Less

```java
@Test
@WithMockUser(
    username = "alice",
    authorities = "SCOPE_reports.read")
void allowedWithMockPrincipal() {
    // Tests authorization with a mocked user.
}
```

`@WithMockUser` has no raw access token, `kid`, `exp`, `nbf`, or JWKS. It fits testing policies once identity is authenticated, not reproducing key caching or clock skew.

## 12. WebFlux: ReactiveJwtDecoder and WebTestClient

Spring WebFlux uses `SecurityWebFilterChain`, `ReactiveJwtDecoder`, and Reactor Context. Time/JWKS semantics remain identical, while test mechanics and lifecycles differ.

Sample Reactive configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReactiveReportSecurity {

    @Bean
    SecurityWebFilterChain chain(
            ServerHttpSecurity http) {

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(
                    HttpMethod.GET, "/api/reports")
                .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll())
            .httpBasic(
                ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(
                ServerHttpSecurity.FormLoginSpec::disable)
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    ReactiveJwtDecoder decoder(
            @Value("${app.jwt.jwks-uri}")
                String jwksUri,
            @Value("${app.jwt.issuer}")
                String issuer) {

        NimbusReactiveJwtDecoder decoder =
            NimbusReactiveJwtDecoder
                .withJwkSetUri(jwksUri)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                new JwtTimestampValidator(
                    Duration.ofSeconds(30)),
                new JwtIssuerValidator(issuer)));

        return decoder;
    }
}
```

This is a time+issuer-only **skeleton** illustrating a Reactive decoder; if your API also requires audience/token type/tenant checks, add validators as in section 7. Never drop production audience validators when adapting this example.

### 12.1. Testing Reactive HTTP with Raw Bearer

```java
WebTestClient http =
    WebTestClient.bindToServer()
        .baseUrl("http://localhost:" + port)
        .responseTimeout(Duration.ofSeconds(3))
        .build();

http.get()
    .uri("/api/reports")
    .headers(h -> h.setBearerAuth(
        validSignedJwt))
    .exchange()
    .expectStatus().isOk();
```

With `@SpringBootTest(RANDOM_PORT)`, this sends a real HTTP request to the WebFlux server. The Reactive decoder must verify the token before the controller runs. To test expiry/key rotation, use genuinely signed JWTs and matching JWKS/test clocks.

### 12.2. mockJwt Tests Do Not Pass Through the Decoder

```java
client.mutateWith(mockJwt()
        .authorities(
            new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

`mockJwt()` only tests authorization once authentication exists; it never replaces real `ReactiveJwtDecoder` tests. When using `WebTestClient.bindToServer()` over the network, `mockJwt()` mutations **do not transmit security context over HTTP**; send a raw Bearer header instead.

### 12.3. Reactor Virtual Time Does Not Automatically Advance the JWT Decoder's Clock

`StepVerifier.withVirtualTime(...)` advances time for Reactor operators using compatible schedulers; it **does not alter `Clock.systemUTC()` used by JWT validators**, does not expire JWKS HTTP caches, and does not shift an external IdP's clock. To test JWT timing, call `JwtTimestampValidator.setClock()` on the test validator; to test expiry over real HTTP, issue a token expired sufficiently far in the past.

## 13. Understanding JWKS and kid Mechanics

Asymmetrically signed JWTs carry a JWS header, e.g.:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "reports-key-a"
}
```

`kid` is a **key-selection hint** for finding the public key in a JWKS; it **does not prove token trustworthiness by itself**. The decoder must still restrict algorithms, load the JWK Set from a trusted source, and verify the signature.

Compact JWKS form:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "reports-key-a",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
```

The public key consists of `n` and `e`. Private exponents/private keys must never appear in a JWKS HTTP response.

### 13.1. A Key-Related 401 Can Have Many Causes

- `kid` is absent from the JWKS visible to the decoder.
- `kid` matches, yet the signing private key differs from the public key.
- Token uses an `alg` outside trusted algorithms.
- JWKS URL is wrong, unreachable, or returns malformed JSON.
- The JWKS endpoint published the new key, yet a cache holds the old set.
- Multiple issuers exist and the resolver picked another issuer's JWKS.
- A proxy/CDN serves an older cached response.
- A `kid` was reused for a new key and caches/selectors cannot distinguish them.
- The decoder bean came from a different config than the test expected.

Do not flush caches reflexively. First check **which key signed the token, which keys are published, and which source the decoder actually reads**.

## 14. Cache Layers Involved with JWKS

Not every environment uses a single cache.

| Layer | Data that may be retained | When it causes divergence |
|---|---|---|
| Authorization Server | Published public JWKs | AS has not published the new key yet when it starts signing |
| CDN / reverse proxy | HTTP JWKS response | JWKS changed yet proxy serves stale response |
| Nimbus JWK source / decoder | Downloaded JWK Set | Decoder uses pre-rotation key set |
| Custom-configured Spring Cache | JWKS JSON keyed by URI | Cache key/TTL/eviction differs from expectations |
| Spring TestContext / ApplicationContext | Reused decoder bean | Test B inherits cached state from Test A |
| HTTP stub / test server | Response JSON and routing | Parallel tests mutate server state between requests |
| OAuth2 Client authorized-client store | **Issued access token**, not JWKS | Client keeps sending an expiring token, causing downstream `401` |

Spring Security documentation for Servlet `NimbusJwtDecoder` describes a default in-memory JWKS cache of roughly **5 minutes** in documented setups, with optional custom Spring `Cache` support. **Do not treat "5 minutes" as an immutable constant across all versions, Reactive decoders, and cache layers.** Cache behavior also depends on Nimbus/JWK sources, HTTP headers, and app configuration.

### 14.1. Do Not Confuse Key Caching with Token Caching

- **JWKS cache** holds **public keys** used to verify signatures across many JWTs.
- **Access token cache / `OAuth2AuthorizedClient`** holds an **issued token** for a specific client/user.
- **Introspection response cache** (if added by the app) holds active/scope state for opaque tokens.
- **`SecurityContext`/session** holds authentication across requests per configuration.

Clearing the JWKS cache does not expire old JWTs and does not refresh an OAuth2 Client's access token. Clearing the access-token cache does not force a decoder to re-fetch JWKS.

## 15. Properly Ordered Key Rotation and Overlap Requirements

A safe key rotation typically has three phases:

```mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant JWKS as Public JWKS
    participant RS as Resource Server
    AS->>JWKS: Publish key A (current) and key B (new)
    RS->>JWKS: Fetch/refresh A+B
    AS->>AS: Start signing new tokens with key B
    AS-->>RS: Token kid=B
    RS->>RS: Verify using public key B
    AS->>AS: Wait for key-A tokens to expire per policy
    AS->>JWKS: Retire key A when safe
    RS->>JWKS: Refresh, leaving key B
```

### 15.1. Publish First, Sign Second

If the Authorization Server **starts signing with B** before JWKS publishes B, the Resource Server lacks the public key to verify. Some implementations attempt a JWKS refresh upon encountering an unknown `kid`, yet you cannot rely on that to excuse bad publish ordering. Actively test the rotation sequence.

### 15.2. A+B Overlap Is Essential

While tokens signed by A remain unexpired, JWKS must retain A so the Resource Server can verify older tokens **if policy still allows them**. Retiring A too early causes valid tokens to fail with `401` before `exp`. Overlap duration depends on token lifetime, clock skew, and rollout window.

### 15.3. Never Reuse a kid for a Different Public Key

`kid` helps decoders select keys deterministically. Replacing an RSA key pair while keeping `kid=A` lets caches hold the old public key under ID A and fail verifying new tokens. Assign a new `kid` to the new key and publish both during overlap.

### 15.4. Removing a Key Is Not a Standard Instant-Revocation Mechanism

Removing a public key from JWKS stops accepting valid-lifetime JWTs signed by that key **once verifiers refresh trust**. While stale caches remain live, other nodes may keep accepting them. Do not treat JWK deletion as an immediate per-token revocation mechanism. Revocation, denylists, introspection, and short lifetimes belong to separate policies.

## 16. Testing Key Rotation deterministically Instead of Sleeping for TTL

A naive yet **insufficient** test:

```java
jwksServer.publish(keyA, keyB);

Thread.sleep(300000);

assertValid(tokenSignedWithB);
```

This wastes 5 minutes, depends on real TTLs, and can still fail due to Spring Cache, CDNs, or ApplicationContext reuse. Replace it with **phased tests** isolating each boundary:

| Phase | Public JWKS | Token | Evidence |
|---|---|---|---|
| R01 | A | Token signed by A | Decoder A returns `200` |
| R02 | A | Token signed by B | Decoder A rejects; tests unpublished B |
| R03 | A+B | Token signed by A | Older token still accepted |
| R04 | A+B | Token signed by B | Updated decoder sees B and accepts |
| R05 | B | Token signed by B | B-only decoder accepts |
| R06 | B | Unexpired token signed by A | B-only decoder rejects **after trust/caches refresh** |
| R07 | A+B | Token signed by foreign key with same `kid` | Rejected for invalid signature |
| R08 | A+B | Token with disallowed `alg` | Rejected |

### 16.1. Separate JWKS Document Tests from Decoder Refresh Tests

**Test 1 — JWKS publisher:** After `jwksServer.publish(A,B)`, call GET `/jwks` and assert the JSON contains both public JWKs. This does **not** prove the decoder is using the new set.

**Test 2 — Fresh decoder reads updated state:** Build a **new decoder** after JWKS changes, decode token B, and assert success. This proves key B/config works, not that an existing decoder's cache auto-refreshes.

**Test 3 — Running decoder refreshes:** Keep **the same decoder instance**, let it load A first, update JWKS to A+B, trigger refresh via the documented mechanism for **your exact version/cache**, and assert B succeeds. Only this tests live cache/rotation refresh behavior.

Do not mash all three questions into one `Thread.sleep` test and declare "Spring Security rotates keys automatically."

### 16.2. Sample Test for Fresh Decoder and JWKS Source

```java
@Test
void freshlyBuiltDecoderAcceptsNewPublicKey()
        throws Exception {

    RSAKey keyA = newKey("kid-a");
    RSAKey keyB = newKey("kid-b");

    try (TestJwksServer jwks =
            new TestJwksServer(keyA)) {

        Instant now = Instant.now();

        String tokenA = signedJwt(
            keyA, EXPECTED_ISSUER,
            List.of("reports-api"),
            now.minusSeconds(60),
            now.minusSeconds(60),
            now.plusSeconds(600),
            "reports.read");

        NimbusJwtDecoder before =
            newDecoder(jwks.jwksUri());

        assertThat(before.decode(tokenA)
            .getSubject()).isEqualTo("alice");

        jwks.publish(keyA, keyB);

        String tokenB = signedJwt(
            keyB, EXPECTED_ISSUER,
            List.of("reports-api"),
            now.minusSeconds(60),
            now.minusSeconds(60),
            now.plusSeconds(600),
            "reports.read");

        // Create fresh decoder instance: independent of old cache.
        NimbusJwtDecoder after =
            newDecoder(jwks.jwksUri());

        assertThat(after.decode(tokenB)
            .getSubject()).isEqualTo("alice");
    }
}
```

Helper:

```java
private NimbusJwtDecoder newDecoder(String jwksUri) {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder
            .withJwkSetUri(jwksUri)
            .build();

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            new JwtTimestampValidator(
                Duration.ofSeconds(30)),
            new JwtIssuerValidator(EXPECTED_ISSUER),
            audienceValidator("reports-api")));

    return decoder;
}
```

`audienceValidator(...)` is a test helper building the `OAuth2TokenValidator<Jwt>` as in section 7. This test itself **does not test the TTL of the same decoder**. It establishes two clean control points before adding cache-behavior tests.

### 16.3. Testing Version-Specific Cache Behavior

For Servlet `NimbusJwtDecoder`, Spring Security provides a custom `Cache` API on supported versions:

```java
NimbusJwtDecoder decoder =
    NimbusJwtDecoder
        .withJwkSetUri(jwksUri)
        .cache(testControlledCache)
        .build();
```

`testControlledCache` should be created with controllable TTL/eviction policies rather than sharing a global production cache across test classes. To prove **the same decoder** reloads JWKS after eviction, verify the cache key (the URI) and JSON payload match your version's API, then issue token B and assert real decoding.

**Warning:** Fetch-on-unknown-`kid`, refresh, and cache interactions between Spring Security, Nimbus, and Spring Cache can vary by version. Do not write brittle assertions like "must make exactly three GET `/jwks` calls" unless the contract guarantees request counts. Verify security outcomes and bounded request counts when diagnosing rather than coupling to implementation details.

## 17. Spring TestContext Caching: Why Test A Passes Yet Test B Fails

In `@SpringBootTest`, Spring caches `ApplicationContext` instances for speed. If a cached context holds a decoder that already fetched JWKS A, and a subsequent test swaps the HTTP stub's response to JWKS B **without refreshing the context/decoder/cache**, it may still use A.

Failure pattern:

```text
TestClassA:
  JWT kid=A -> decoder fetches JWKS[A] -> 200

TestClassB:
  Stub JWKS updated to [B]
  JWT kid=B -> same cached decoder sees [A] -> 401
  Run TestClassB alone -> fresh decoder -> 200
```

This is a classic **test isolation/caching** symptom, not necessarily a production authorization bug.

Resolutions:

1. Give each test class its own JWKS URL/port so context cache keys stay distinct when needed.
2. Keep JWKS stable across timestamp/authorization suites; isolate rotation tests.
3. Use a fresh decoder/test context when not testing cache persistence.
4. When testing refresh directly, configure explicit cache lifecycles and inspect the exact same decoder.
5. Use `@DirtiesContext` only when there is a real reason to reset the Spring context; avoid sprinkling it everywhere to mask unmanaged shared state.
6. Never mutate a shared `static AtomicReference<JWKS>` across parallel tests without isolation.
7. Keep HTTP stubs alive as long as any decoder needs them; if a cached context outlives a shut-down stub, tests behave unpredictably based on cached keys.

### 17.1. Ports and @DynamicPropertySource

Common setup:

```java
@DynamicPropertySource
static void configureJwt(
        DynamicPropertyRegistry registry) {

    registry.add(
        "app.jwt.jwks-uri",
        () -> testJwksServer.jwksUri());

    registry.add(
        "app.jwt.issuer",
        () -> EXPECTED_ISSUER);

    registry.add(
        "app.jwt.audience",
        () -> "reports-api");
}
```

Ensure the JWKS server starts **before Spring initializes the decoder**. If multiple test classes share config/dynamic properties with differing server lifecycles, inspect context caching and test ordering carefully.

Never swap the JWKS URI to a real IdP URL in CI just because a stub "sometimes gets 401"; an isolated test environment with deterministic clocks and keys is far more trustworthy.

## 18. Using a Test Matrix to Isolate Each Failure Cause

A disciplined approach is **breaking only one variable per case**, pairing every negative test with a positive control on the same endpoint/security chain.

| ID | Signature | Current public key | `iss` | `aud` | Time | Scope | Expected |
|---|---|---|---|---|---|---|---|
| T01 | Valid A | A | Valid | Valid | Valid | Present | `200` |
| T02 | Valid A | A | Valid | Valid | Expired beyond skew | Present | `401` |
| T03 | Valid A | A | Valid | Valid | Future `nbf` beyond skew | Present | `401` |
| T04 | Wrong key, same `kid` | A | Valid | Valid | Valid | Present | `401` |
| T05 | Valid B | A | Valid | Valid | Valid | Present | `401` due to missing B (when cache only has A) |
| T06 | Valid B | A+B | Valid | Valid | Valid | Present | `200` once decoder sees B |
| T07 | Valid A | A | Wrong | Valid | Valid | Present | `401` |
| T08 | Valid A | A | Valid | Wrong | Valid | Present | `401` |
| T09 | Valid A | A | Valid | Valid | Valid | Missing | `403` |
| T10 | No Bearer | — | — | — | — | — | `401` |
| T11 | Valid A | A | Valid | Valid | Valid | Present, wrong owner | `403/404` |
| T12 | Valid A | A | Valid | Valid | Valid | Present, right owner | `200` |
| T13 | Valid A | A | Valid | Valid | Valid | Present | Zero business state created when another request is denied |
| T14 | Valid A | A | Valid | Valid | Valid | Present | Follow-up headerless request still `401` |
| T15 | Valid A | A | Valid | Valid | Valid | Present | Stable results under isolated parallel runs |

If testing `exp` while the token also carries a nonexistent `kid`, `401` does not prove the timestamp validator ran. If testing rotation while token B is already expired, the outcome does not prove JWKS refresh.

## 19. Resource Server JWT vs. OAuth2 Client Token Refresh

Sometimes "request failed because token expired" happens on an **outbound client**, not an inbound Resource Server.

**Inbound Resource Server:**

```text
Client sends Bearer token -> API checks signature/exp/issuer/audience
```

**Outbound OAuth2 Client:**

```text
Spring app holds OAuth2AuthorizedClient with access token
      |
      +-- WebClient attaches Bearer token when calling another service
      |
      +-- Token expired -> must re-authorize/refresh if provider supports it
```

An OAuth2 Client test can fail because:

- `OAuth2AuthorizedClient` is cached with an expired access token.
- The authorized client manager/provider lacks proper refresh-token support.
- An authorized client manager's clock skew decides the token is "about to expire."
- The refresh token expired/was revoked or the test token endpoint returned an error.
- `AuthorizedClientService`/repository holds a stale value from a prior test.
- Outbound consumers resend an old token because the WebClient filter did not reauthorize.

**Do not fix this by increasing the Resource Server's `JwtTimestampValidator` skew.** The fault sits in OAuth2 Client token management or the token endpoint.

### 19.1. Controlled Refresh Test

To verify refresh flows:

1. Build an `OAuth2AuthorizedClient` whose access token is expired relative to the client's clock while the test refresh token remains valid.
2. Keep the real `ReactiveOAuth2AuthorizedClientManager`/`OAuth2AuthorizedClientManager` and authorized-client provider in use.
3. Have a token-endpoint HTTP stub issue a new access token.
4. Call the downstream API through `WebClient` or the client service.
5. Assert the downstream request used the **new token**, not the old one.
6. Assert authorized-client state was persisted per policy.
7. Add a refresh-failure case confirming downstream is not called with an invalid token.
8. Never log raw access/refresh tokens or client secrets.

A test simply calling:

```java
headers.setBearerAuth("new-token");
```

does not prove the manager refreshed anything; it only proves `WebClient` can send a manually supplied header.

## 20. Opaque Tokens and Introspection Result Caching

Not every access token is a JWT. With **opaque tokens**, the Resource Server calls an introspection endpoint or uses another provider-specific validation mechanism; there is no `kid`, public JWKS, or JWT signature on the opaque token itself.

```json
{
  "active": true,
  "sub": "alice",
  "scope": "reports.read",
  "exp": 1893459600
}
```

Related failure modes:

- Token expired per Authorization Server, so introspection returns `"active": false`.
- Test/remote introspection endpoint disagrees due to clock skew.
- Application **caches introspection responses** with an incorrect TTL.
- Token was revoked while the cache still serves `"active": true`.
- Mock introspector in tests always returns active, hiding real responses.
- Wrong HTTP Basic client authentication to the introspection endpoint.

Good tests cover `active=true` accepted, `active=false` rejected, missing scope returning `403`, and external service errors handled per contract. Do not use section 8's JWT factory to test opaque tokens simply because the Bearer header looks similar.

## 21. Never Fix CI Failures by Disabling Validation

Dangerous "fixes":

| Action | Risk | Right solution |
|---|---|---|
| Removing `JwtTimestampValidator` | Accepts expired/premature tokens | Fix fixture/clock/skew per policy |
| Using multi-hour skew | Extends token trust window dangerously | Sync clocks, test far from boundaries |
| Removing issuer validator | Tokens from untrusted issuers enter the API | Configure issuer and test IdP properly |
| Removing audience validator | Tokens meant for another service get accepted | Keep valid `aud` in fixtures |
| Skipping signature verification | Accepts forged tokens | Use right test public JWKS keys |
| Trusting every `alg` | Expands trust boundary uncontrollably | Keep explicit trusted algorithms |
| Using `.with(jwt())` for all integration tests | Never exercises decoder/JWKS | Separate mock policy tests from signed-JWT tests |
| Changing expected `401` to `200` | Legalizes security failure | Investigate validators and token source |
| Longer `Thread.sleep` | Slow and still flaky | `Clock.fixed`/controlled caches/test lifecycles |
| Permanently hardcoded JWT fixtures | Tokens eventually expire | Generate tokens from controlled clocks |
| Creating a new decoder per production request | Defeats caching and increases load | Test cache separately; keep production lifecycle |
| Clearing global cache before every request | Masks rotation bugs and hammers JWKS | Test exact version's cache and refresh |
| Shared static keys/state in parallel tests | Order-dependent flakiness | Isolate fixtures/caches/servers/contexts |
| Printing raw JWTs in CI logs | Leaks credentials and PII | Log request ID, error category, test `kid` if safe |
| Enabling HTTP wiretap in CI with secrets | Leaks `Authorization`/cookies | Use synthetic fixtures and log allowlists |

**Never** weaken production configuration just to make an expired test fixture pass. Production security policies and test clocks/fixtures must stay clean in their separate layers.

## 22. Collecting Diagnostic Evidence Without Exposing Tokens

When intermittent `401`s happen, useful metadata looks like:

```text
request_id=7f1f...
route=/api/reports
status=401
auth_mechanism=bearer
failure_category=JWT_TIMESTAMP_INVALID
test_case=expiredJwtIsUnauthorized
jwks_endpoint=local-test-stub
decoder_instance=report-api-context
ci_node=runner-03
```

**Do not record:**

```text
Authorization: Bearer eyJ...
Cookie: SESSION=...
refresh_token=...
client_secret=...
jwt.getTokenValue()
rawJwtClaims=...
```

If logging `kid` and algorithm to debug key rotation, log only from controlled data sources with bounded log levels/retention, and never treat client-supplied header values as trusted truth. `kid` alone is not proof of a valid signature; an attacker can set arbitrary values in an unverified JWS header.

### 22.1. Categorizing Failures When Needed

Separate at minimum:

- `MISSING_BEARER`
- `JWT_MALFORMED`
- `JWT_SIGNATURE_INVALID`
- `JWT_KEY_NOT_FOUND`
- `JWT_TIMESTAMP_INVALID`
- `JWT_ISSUER_INVALID`
- `JWT_AUDIENCE_INVALID`
- `JWKS_FETCH_FAILED`
- `AUTHORIZATION_DENIED`

Use granular categories only when the decoder/stub reliably supplies them. If the library returns a generic `invalid_token`, avoid fragile string parsing on version-dependent error descriptions. Never expose internal key/validation details in public responses where attackers gain an oracle.

### 22.2. Avoid Saving Raw Test Fixtures into Artifacts

Use key pairs and tokens **strictly for tests**. In CI, never print `signedJwt` to debug, upload HTTP dumps containing Bearer headers, or store private keys in test reports. Even if collecting JWKS responses containing only public keys, keep environments distinct and avoid mixing production configs.

## 23. Runbook When Failures Appear Only on CI

When encountering "random `401`s," follow this sequence:

1. **Read the test goal:** Is it testing auth failure, authorization, or key refresh?
2. **Record expected vs. actual:** `401`, `403`, `200`, or timeout/network error?
3. **Check whether requests send a real Bearer:** Ensure `.with(jwt())`/`mockJwt()` or default headers aren't interfering.
4. **Check the signed positive control:** If valid tokens also get `401`, JWKS/config/decoder is broadly broken.
5. **Inspect fixture `exp`, `nbf`, `iat`:** Seconds units, UTC baseline, distance from skew.
6. **Inspect clock sources:** Test clock, Java process, container, CI node, and test IdP.
7. **Inspect active validators:** Did `setJwtValidator()` accidentally wipe defaults?
8. **Inspect issuer/audience:** Is the token meant for this API? Client token vs. ID token?
9. **Inspect signature/keys:** Do `alg`, `kid`, public JWKS, and signing private key match?
10. **Inspect actual stub JWKS response:** Did it publish A or A+B? Valid HTTP status/content-type?
11. **Inspect cache layers:** Is the decoder reused across test classes? Context caching or static servers shared?
12. **Inspect rotation ordering:** Was the public key published before signing with the new private key?
13. **Inspect OAuth2 Client if outbound:** Are token stores/refresh flows reusing stale tokens?
14. **Inspect concurrency:** Are parallel tests mutating shared stubs/static JWKS/caches?
15. **Inspect side effects:** Even on `401`, did DB/outbox stay untouched?
16. **Meaningful isolated rerun:** If failing only in the full suite, check test isolation/caching; if always failing, check config/fixtures.
17. **Keep failure diagnostics safe:** Never print raw credentials.
18. **Fix the right layer and re-run the matrix:** Positive/negative, boundary, rotation, and CI parallel runs.

### 23.1. Recording Investigation Findings

A helpful report:

```text
Test: bearerWithNewKidIsAcceptedAfterRotation
Expected: 200
Actual: 401
Security mechanism: JWT Resource Server (real Bearer header)
Fixture: token B valid > 10 minutes, iss/aud accurate
JWKS stub: A+B published
Decoder: same instance that loaded A in earlier test
Suspected boundary: cache refresh / TestContext reuse
Evidence: fresh decoder accepts B; stale decoder does not yet accept B
Action: isolate context or test cache refresh per version
Security policy change: NONE
```

No raw tokens appear in the report. The exact conclusion is **divergence between a fresh decoder and a stale decoder**, rather than jumping to "Spring Security does not support key rotation."

## 24. Checking Business Post-Conditions When Tokens Are Rejected

A test verifying a denial status does not prove the service avoided unauthorized data writes, especially with custom filters or async tasks.

```java
@Test
void expiredBearerDoesNotCreateExport()
        throws Exception {

    String cid = "deny-exp-" + UUID.randomUUID();

    String expiredJwt = testTokens
        .signedExpiredTokenFor("alice");

    http.post()
        .uri("/api/exports")
        .headers(h -> h.setBearerAuth(
            expiredJwt))
        .header("X-Correlation-ID", cid)
        .exchange()
        .expectStatus().isUnauthorized();

    assertThat(exportJobs
        .findByCorrelationId(cid))
        .isEmpty();

    assertThat(outbox
        .findByCorrelationId(cid))
        .isEmpty();
}
```

`testTokens`, repositories, and the endpoint are domain examples requiring real implementations. If asynchronous enqueueing/persistence might arrive after the HTTP response, add spies/gates at the business command boundary or a grounded observation check; an instant DB snapshot alone cannot prove zero delayed side effects.

A positive control **on the same endpoint** with an unexpired, properly scoped token must succeed in creating the job. If both valid and expired tokens get `401` due to a broken JWKS, the negative test becomes a false green.

## 25. Root Cause → First Action Matrix

| Symptom | Primary hypothesis | Verification check |
|---|---|---|
| Fails only after suite runs a few minutes | Fixture token nearing expiration | Check `exp` and fixture creation timestamps |
| Fails on CI, passes locally | Clock drift, timezone parsing, or different config | UTC/epoch units; fixed-clock unit test |
| Fails right near `exp` | Skew + scheduling jitter | Move fixture away from boundary; test validator separately |
| New JWT gets 401 after key rotation | JWKS hasn't published B / cached A | Test publisher, fresh decoder, and existing decoder separately |
| Older token A suddenly rejected | Retired A too early | Check overlap and A's remaining lifetime |
| Fails only when two test classes run together | ApplicationContext cache / shared JWKS | Isolate URL/context/decoder lifecycle |
| Fails only in parallel runs | Static fixture / `AtomicReference` mutated concurrently | Isolate state, remove global shared mutation |
| `mockJwt` green, real Bearer red | Broken decoder/JWKS/claim validators | Sign real token, check issuer/audience/time |
| Real Bearer 401 where missing-scope test expects 403 | Authentication failed before authorization | Fix signature/claims before testing scopes |
| Wrong-issuer token still returns 200 | Validator dropped or test bypassed decoder | Check `setJwtValidator` and real HTTP test |
| Expired token still returns 200 | Excessive skew, missing validator, or mock | Fixed-clock validator test + real HTTP |
| Opaque token always active in tests | Mock introspector | Use introspection stub returning `active=false` |
| Outbound API gets 401 after long run | OAuth2 Client holds expired token | Check authorized client/refresh manager |
| JWKS endpoint network error | Stub/CDN/proxy/timeout | Check HTTP fetch and error handling |
| `401` returned yet DB still mutated | Filter/async side effect before auth | Verify zero enqueueing, persistence, and events |

## 26. Comprehensive Lab Exercise

**Context:** Spring Boot Resource Server using RS256, issuer `https://issuer.example.invalid`, audience `reports-api`, scope `reports.read`; `GET /api/reports` requires the scope and `POST /api/exports` permits only valid tokens.

### Part A — Fixed Clock in Validator Unit Tests

1. Pick `NOW=2032-01-15T10:00:00Z`.
2. Set a 30-second skew on `JwtTimestampValidator`.
3. Verify a token with `exp=NOW+10 minutes` is accepted.
4. Verify `exp=NOW-2 minutes` is rejected.
5. Verify `nbf=NOW+2 minutes` is rejected.
6. Verify a token **within** leeway is accepted to understand the policy.
7. Never use `Thread.sleep` or `StepVerifier.withVirtualTime` to fake the validator's `Clock`.

### Part B — Genuinely Signed JWTs Over HTTP

1. Generate RSA key A and publish public JWK A on an HTTP stub.
2. Keep the application's real decoder, validators, and authority converter.
3. Valid token A with right scope → `200`.
4. Token A expired beyond skew → `401`.
5. Token A future `nbf` beyond skew → `401`.
6. Token A wrong issuer → `401`.
7. Token A wrong audience → `401`.
8. Token signed by a different key sharing A's `kid` → `401`.
9. Valid token A lacking scope → `403`.
10. Verify responses leak no secrets and denied requests write no business state.

### Part C — Key Rotation

1. Initial JWKS contains only A; token A verifies.
2. Generate key B with a different `kid`.
3. Publish A+B on the stub; verify endpoint JSON response.
4. Build a **fresh decoder** and verify token B decodes.
5. Keep the older decoder and inspect refresh behavior for your exact version/cache.
6. Use controlled cache/lifecycle to verify B is accepted after refresh.
7. Retire A per policy and verify an unexpired token A is rejected **after verifiers update trust**.
8. Never call `Thread.sleep(300000)` hoping the cache expires on its own.

### Part D — CI and Parallel Runs

1. Run each case solo and across the full suite.
2. Give tests dedicated correlation IDs and JWKS URL/decoder states as needed.
3. Intentionally run rotation and expiry classes together to surface shared caches.
4. Verify no shared mutable JWKS document is overwritten concurrently by parallel tests.
5. Inspect token-free metadata logs.
6. Record root cause by boundary: clock/fixture, validators, JWKS, cache, or test harness.

### Self-Check Questions

**1.** Why might a token with `exp=now-1s` still be accepted? Because verifier clock skew/leeway allows a small grace window.

**2.** Do green `@WithMockUser` or `mockJwt()` tests prove `exp` is enforced? No. They inject mock authentication without running a raw JWT decoder.

**3.** A JWT signed with B gets `401` when JWKS publishes only A. Is that definitely an expired token? No. It can be a key lookup/signature failure; keep B's token unexpired to distinguish.

**4.** Why must you never reuse `kid=A` for key B? Because caches and key selectors may pick public key A even though the token was signed with private key B.

**5.** Does a fresh decoder accepting token B prove an older decoder auto-refreshes? No. It only proves key B/config works without an older cache.

**6.** Does clearing the JWKS cache refresh an expired OAuth2 Client access token? No. Public-key caches and authorized-client token caches are completely separate.

**7.** If an expired token is accepted by the Resource Server in a test, should you remove the timestamp validator? No. Check mock-vs-real setup, skew, custom validators, and clock sources; never relax policies to make tests green.

**8.** A request with a bad token gets `202 Accepted`, and seconds later a new job appears in the DB—did the HTTP test pass? No. That indicates an unauthorized business side effect; check enqueueing boundaries and post-conditions.

## 27. Pre-Merge / Pre-Upgrade Checklist

- [ ] Distinguished `exp/nbf`, signature/key, issuer/audience, and authorization failures.
- [ ] JWT NumericDates use epoch seconds accurately, never milliseconds by mistake.
- [ ] No timezone-less `LocalDateTime` used when constructing JWT fixtures.
- [ ] Timestamp checks tested with `Clock.fixed` at the validator level.
- [ ] HTTP integration tests use genuinely signed tokens well outside skew boundaries when isolating causes.
- [ ] Never used `mockJwt`/`jwt()` to claim signature/expiry verification.
- [ ] Did not replace all validators with a standalone audience validator.
- [ ] Did not widen clock skew merely to fix CI.
- [ ] Included positive control with valid token accepted at the same endpoint.
- [ ] JWKS exposes **public** test keys only; private keys are never published.
- [ ] New `kid` for new keys and A+B overlap before the issuer switches to signing with B.
- [ ] JWKS publisher, fresh decoder, and existing decoder refresh tested as **three separate questions**.
- [ ] Cache TTL/eviction tested on the exact version instead of guessing defaults.
- [ ] `@DynamicPropertySource`/test server lifecycles/context caching aligned consistently.
- [ ] No shared mutable JWKS state corrupting parallel tests.
- [ ] JWKS tests never call production IdPs or depend on Internet access.
- [ ] Opaque tokens use introspection, not a JWT decoder.
- [ ] OAuth2 Client refresh tested separately from Resource Server JWT validation.
- [ ] No real tokens/cookies/client secrets in CI logs or artifacts.
- [ ] On `401/403`, verified zero DB/outbox/queue business side effects.
- [ ] Positive/negative matrix covers signature, issuer, audience, time, scope, and owner.
- [ ] Never changed expected `401` to `200` just to mask unintended policy changes.
- [ ] Reports clearly distinguish mock tests, decoder unit tests, and signed-token HTTP integration tests.
- [ ] Cleaned up JWKS servers, executors/caches/test fixtures after each test.

## 28. References

- [Spring Security — Servlet OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security — Reactive OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html)
- [Spring Security — JwtTimestampValidator API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/jwt/JwtTimestampValidator.html)
- [Spring Security — MockMvc OAuth2 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — WebFlux OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Spring Security — Servlet Authentication Persistence](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517.html)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html)

**Conclusion:** Flaky JWT tests rarely stem from a single issue. `exp`/`nbf` and clock skew must be measured with a controllable clock; signatures/JWKS must be tested with genuinely signed raw Bearer tokens against trusted public keys; key rotation requires an overlap phase and isolated cache-lifecycle tests; and OAuth2 Client refresh or opaque-token introspection require their own workflows. A strong test suite always pairs valid-token controls with single-fault negative cases, keeps credentials out of logs, and never relaxes validators just to turn CI green.
