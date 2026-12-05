# Replacing the Time Source or Timestamp Data for Deterministic Tests

In the **JWT and Real Tokens** chapter of the **SPRING_SECURITY_TESTING** module, learners verify HTTP protection using `spring-security-test` on Servlet and Reactive applications: from `MockMvc`, `WebTestClient`, and `SecurityContext` to JWT/OAuth2/OIDC and permitted or denied requests. When testing **real signed JWTs**, time is a critical security input. A test that generates a token using `Instant.now()` and waits for the system to decode it might pass on a developer machine but fail on CI due to slow execution, clock skew, or the token expiring before assertions execute.

To test reliably, you must **control both the timestamp data inside the JWT and the time source the application uses to verify the JWT**. This lesson demonstrates two primary techniques: injecting a fixed or controllable `java.time.Clock` and deriving `iat`, `nbf`, and `exp` claims from predefined `Instant` values. The examples clearly distinguish testing real JWTs via the Bearer header from Spring Security Test's `jwt()`.

## 1. Why Do JWTs Depend on Time?

Three common time-related claims are:

| Claim | Full Name | Meaning | What to Verify |
| --- | --- | --- | --- |
| `iat` | Issued At | When the token was issued | Does the application enforce a max token age or reject future `iat` values? |
| `nbf` | Not Before | Token is not accepted before this timestamp | A token not yet effective must be rejected |
| `exp` | Expiration Time | Token is no longer valid after this timestamp | An expired token must be rejected |

Example of a token with fixed timestamp data:

```json
{
  "sub": "user-42",
  "iss": "https://issuer.example.test",
  "iat": 1894701540,
  "nbf": 1894701540,
  "exp": 1894701840,
  "scope": "reports.read"
}
```

The `iat`, `nbf`, and `exp` values in a JWT are typically represented as a **NumericDate**: seconds since the UTC epoch, not local-time strings. In Java, work with `Instant` and let the JWT library convert it to the proper representation. When a token becomes valid or expires must be evaluated against a consistent time source.

Consider a test written like this:

```java
Instant now = Instant.now();
String token = issueSignedToken(now, now.plusSeconds(2));
// A series of app initialization, HTTP calls, data queries...
// Only then assert that the request succeeded.
```

This test depends on machine speed, CI load, and wall-clock time. If `exp` is only two seconds after issuance, intermittent failures can occur. With hardcoded sample tokens stored in the repository, the opposite problem happens: on some future date the token expires, causing the entire test suite to start failing.

## 2. Two Places Where Time Must Be Controlled

```mermaid
flowchart LR
    A["Test's Clock"] --> B["Generate iat / nbf / exp"]
    B --> C["Sign JWT"]
    C --> D["Authorization: Bearer ..."]
    D --> E["JwtDecoder"]
    F["Validator's Clock"] --> G["Check nbf / exp"]
    E --> G
    G --> H{"Token valid?"}
    H -->|Yes| I["Authentication and authorization"]
    H -->|No| J["401 Unauthorized"]
```

**First source: issuance time.** The token factory or JWT-issuing class should obtain time via a `Clock` (or accept `Instant` directly) and derive claims from it. For example:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

class TokenTimes {
    private final Clock clock;

    TokenTimes(Clock clock) {
        this.clock = clock;
    }

    Instant issuedAt() {
        return clock.instant();
    }

    Instant expiresAt(Duration ttl) {
        return clock.instant().plus(ttl);
    }
}
```

During an actual issuance operation, it is best to read the time **once** and reuse it:

```java
Instant now = clock.instant();
Instant issuedAt = now;
Instant notBefore = now;
Instant expiresAt = now.plus(Duration.ofMinutes(5));
```

This avoids millisecond drift between claims and keeps test conditions clear. In a custom token-issuing component, `Clock` can be injected via the constructor; in isolated tests, you can pass `Instant` directly into the token builder helper.

**Second source: verification time.** Even if the token is minted from a fixed `Clock`, the decoder or validator may still compare `exp`/`nbf` against the system clock. If you want to test against hypothetical points in time, you must control **the validator's clock** as well. With Spring Security, `JwtTimestampValidator` can take an alternate `Clock` and a clock-skew tolerance (`clock skew`).

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;

Instant base = Instant.parse("2030-01-15T10:00:00Z");
Clock fixedClock = Clock.fixed(base, ZoneOffset.UTC);

JwtTimestampValidator timestamps = new JwtTimestampValidator(Duration.ZERO);
timestamps.setClock(fixedClock);
```

Here `Duration.ZERO` removes any leeway so expired/not-yet-valid scenarios can be tested precisely. In production, choose `clock skew` according to real policy because clocks across distributed systems can drift; do not default to `Duration.ZERO` outside test environments.

## 3. Distinguishing Mocked JWTs from Real Signed JWTs

The following two test snippets serve different goals:

```java
// Mocking JwtAuthenticationToken in MockMvc:
mockMvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
                .subject("user-42")
                .expiresAt(Instant.parse("2000-01-01T00:00:00Z")))))
    .andExpect(status().isOk()); // Valid only if the endpoint allows this request
```

With `SecurityMockMvcRequestPostProcessors.jwt()`, the test directly supplies a `JwtAuthenticationToken` to the security context. It is useful for testing authorization that reads claims/authorities, but **it does not prove that an expired token is rejected by `JwtDecoder`**. Even when the `exp` claim is in the past, the mocked authentication can still be accepted because neither the decoder nor the validators run along the Bearer token path.

Conversely, testing a real JWT requires sending a signed compact JWT string over HTTP:

```java
mockMvc.perform(get("/api/reports")
        .header("Authorization", "Bearer " + signedJwt))
    .andExpect(status().isUnauthorized()); // If the decoder rejects the token
```

When the request flows through `oauth2ResourceServer().jwt()`, Spring Security reads the Bearer header, calls `JwtDecoder`, evaluates the validators, and creates an authentication only if decoding and validation succeed. Configure the test context so that the Spring Security filter chain actually runs. For HTTP Servlet, use `MockMvc`; for WebFlux, use `WebTestClient` wired with the application's security configuration. The JWT-mocking helpers for each test style do not replace validating real signed JWTs.

## 4. Complete Example: Signing a Real JWT and Verifying with Fixed Time

The following example uses JUnit 5, Spring Security OAuth2 JOSE, Nimbus JWT, and JUnit Assertions. A 256-bit test HMAC key is used strictly inside the test suite, never reusing production secrets. `NimbusJwtEncoder` creates an `HS256`-signed JWT string; `NimbusJwtDecoder` verifies the signature and runs the test-configured timestamp validator.

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.nimbusds.jose.jwk.source.ImmutableSecret;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.JwtValidationException;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

class SignedJwtClockTest {

    private static final Instant T0 =
            Instant.parse("2030-01-15T10:00:00Z");

    private static final SecretKey TEST_KEY = new SecretKeySpec(
            "0123456789abcdef0123456789abcdef"
                    .getBytes(StandardCharsets.UTF_8),
            "HmacSHA256");

    private static String signedToken(
            Instant issuedAt, Instant notBefore, Instant expiresAt) {

        JwtClaimsSet claims = JwtClaimsSet.builder()
                .issuer("https://issuer.example.test")
                .subject("user-42")
                .issuedAt(issuedAt)
                .notBefore(notBefore)
                .expiresAt(expiresAt)
                .claim("scope", "reports.read")
                .build();

        NimbusJwtEncoder encoder =
                new NimbusJwtEncoder(new ImmutableSecret<>(TEST_KEY));
        JwsHeader header = JwsHeader.with(MacAlgorithm.HS256).build();
        return encoder.encode(
                JwtEncoderParameters.from(header, claims))
                .getTokenValue();
    }

    private static NimbusJwtDecoder decoderAt(Instant currentTime) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withSecretKey(TEST_KEY)
                .macAlgorithm(MacAlgorithm.HS256)
                .build();

        JwtTimestampValidator timestamps =
                new JwtTimestampValidator(Duration.ZERO);
        timestamps.setClock(
                Clock.fixed(currentTime, ZoneOffset.UTC));

        // The validator here only checks timestamps.
        // Production must also combine issuer/audience and other rules.
        decoder.setJwtValidator(timestamps);
        return decoder;
    }

    @Test
    void tokenTrongHan_duocChapNhan() {
        String token = signedToken(
                T0.minusSeconds(60),
                T0.minusSeconds(30),
                T0.plusSeconds(120));

        assertDoesNotThrow(() -> decoderAt(T0).decode(token));
    }

    @Test
    void tokenDaHetHan_biTuChoi() {
        String token = signedToken(
                T0.minusSeconds(300),
                T0.minusSeconds(300),
                T0.minusSeconds(10));

        assertThrows(JwtValidationException.class,
                () -> decoderAt(T0).decode(token));
    }

    @Test
    void tokenChuaCoHieuLuc_biTuChoi() {
        String token = signedToken(
                T0,
                T0.plusSeconds(60),
                T0.plusSeconds(300));

        assertThrows(JwtValidationException.class,
                () -> decoderAt(T0).decode(token));
    }

    @Test
    void cungMotToken_thayClockLamThayDoiKetQua() {
        String token = signedToken(
                T0.minusSeconds(60),
                T0.minusSeconds(30),
                T0.plusSeconds(120));

        assertDoesNotThrow(() -> decoderAt(T0).decode(token));
        assertThrows(JwtValidationException.class,
                () -> decoderAt(T0.plusSeconds(121)).decode(token));
    }
}
```

The final test proves that **the exact same signed token** can be valid at `T0` and expired at `T0 + 121 seconds`, without any `Thread.sleep(...)`. Both times, the decoder verifies the HMAC signature. Only the verification clock changes; the token signature and contents remain unchanged.

The example intentionally replaces the entire default validator with a single `JwtTimestampValidator` to focus on the time dimension. **Do not copy this configuration verbatim into production**: `setJwtValidator(...)` replaces the existing validator chain, which can drop `iss`/`aud` checks or other system constraints.

## 5. When the Application Also Validates Issuer, Audience, and Business Claims

In a real resource server, a token needs a valid signature, valid timestamps, the right issuer, the right audience, and business permissions. When replacing the timestamp validator, recompose the additional validators:

```java
import java.time.Clock;
import java.time.Duration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

// decoder has already been initialized with trusted algorithm/key.
JwtTimestampValidator timeValidator =
        new JwtTimestampValidator(Duration.ofSeconds(30));
timeValidator.setClock(testClock);

OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
    if (jwt.getAudience().contains("reports-api")) {
        return OAuth2TokenValidatorResult.success();
    }
    return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Unexpected audience", null));
};

decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        timeValidator,
        new JwtIssuerValidator("https://issuer.example.test"),
        audienceValidator));
```

This snippet is supplemental configuration, assuming `decoder` and `testClock` are already declared in the application/test context. If using `JwtValidators.createDefaultWithIssuer(...)` or another default validator bundle, check whether it includes a timestamp validator using **the system clock**. If you attach both a fixed-clock timestamp validator and retain a real-time timestamp validator, tests can remain flaky. Build the complete validation chain with one unified time source without omitting required rules.

`JwtTimestampValidator` validates `exp` and `nbf` by default when the corresponding claim is present; do not assume it enforces every policy around `iat`. If your system stipulates that `iat` cannot be in the future beyond a threshold or that a token cannot exceed a maximum age, add a dedicated validator and pass **the same Clock** to it.

## 6. Using Fixed Time in HTTP Tests with MockMvc

To test the entire HTTP path as well, configure a test `JwtDecoder` with a controllable clock, then send the signed JWT in the Bearer header. With Spring Boot, you can provide this configuration in `@TestConfiguration` and import it via `@Import`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import javax.crypto.SecretKey;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@TestConfiguration
class FixedJwtClockConfig {

    @Bean
    Clock jwtTestClock() {
        return Clock.fixed(
                Instant.parse("2030-01-15T10:00:00Z"),
                ZoneOffset.UTC);
    }

    @Bean
    @Primary
    JwtDecoder fixedTimeDecoder(SecretKey testSigningKey, Clock jwtTestClock) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withSecretKey(testSigningKey)
                .macAlgorithm(MacAlgorithm.HS256)
                .build();

        JwtTimestampValidator timestamps =
                new JwtTimestampValidator(Duration.ZERO);
        timestamps.setClock(jwtTestClock);
        decoder.setJwtValidator(timestamps);
        return decoder;
    }
}
```

The example above **requires the test context to supply a `SecretKey testSigningKey` bean** matching the encoder generating the JWT; this can come from a dedicated test key configuration. If the application uses RSA/EC and a JWK Set in production, tests should configure the matching key pair and decoder rather than switching algorithms to HMAC by default. Issuer/audience validators must also be added as in the previous section.

Suppose the `GET /api/reports` endpoint requires authentication and is protected by a JWT resource server filter chain. The HTTP test can look like this:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(FixedJwtClockConfig.class)
class JwtExpiryHttpTest {

    @Autowired MockMvc mockMvc;

    @Test
    void expiredBearerToken_returns401() throws Exception {
        // signToken(...) must sign the token with the same key/algorithm
        // as JwtDecoder, with exp before the fixed test timestamp.
        String expired = signToken(
                Instant.parse("2030-01-15T09:50:00Z"),
                Instant.parse("2030-01-15T09:55:00Z"));

        mockMvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + expired))
            .andExpect(status().isUnauthorized());
    }
}
```

`signToken(issuedAt, expiresAt)` here is a factory helper in the test suite, similar to `signedToken(...)` in section 4; the HTTP example assumes an appropriate endpoint and security beans are present. The main point is to illustrate **the Bearer header path**. If you use `.with(jwt())` instead of this header, the test suite will not prove that the decoder rejects expired JWTs.

When testing both passing and failing requests, generate tokens with the same factory and vary only the time claim under test. For APIs requiring scopes/roles, always include valid authorities before testing an expired token so an authorization `403` is not confused with an authentication `401`.

## 7. Advancing Time Without Sleeping

From a base clock:

```java
Instant t0 = Instant.parse("2030-01-15T10:00:00Z");
Clock base = Clock.fixed(t0, ZoneOffset.UTC);

Clock beforeExpiry = Clock.offset(base, Duration.ofSeconds(59));
Clock afterExpiry = Clock.offset(base, Duration.ofSeconds(61));
```

If a token is created with `exp = t0 + 60 seconds` and validated with zero clock skew, `beforeExpiry` succeeds while `afterExpiry` reports it as expired. This tests near the expiration boundary **without actually waiting 60 seconds**.

`Clock.offset(...)` yields a new `Clock`. For tests that send multiple HTTP requests inside **the same context** and need to actively shift time between requests, you can create a custom `Clock` backed by an `AtomicReference<Instant>` to update the instant while the test runs. However, mutable shared state across parallel tests can cause leaks and flakiness. Prefer immutable clocks, per-test decoders, or isolated test contexts; if using a mutable clock, restore its state and avoid parallel sharing.

There is no need to use `Thread.sleep`, alter the operating system clock, or depend on CI scheduling. Those approaches make tests slow, hard to reproduce, and liable to affect other tests.

## 8. Testing Clock Skew and Edge Cases

**Clock skew** is the tolerance window for clock differences between issuer and resource server. If the validator uses `Duration.ofSeconds(30)`, a token expired within that window may still be accepted, and a token whose `nbf` is slightly in the future may also be accepted. Therefore, testing only "`exp` is one second away from now" can produce unexpected results if you overlook the configured skew.

A minimal scenario matrix:

| Validator Time | Time Claims | Skew | Expected |
| --- | --- | --- | --- |
| `T0` | `nbf=T0−1 min`, `exp=T0+5 min` | 0 seconds | Valid |
| `T0` | `exp=T0−5 min` | 0 seconds | Expired |
| `T0` | `nbf=T0+5 min` | 0 seconds | Not yet valid |
| `T0+61 seconds` | `exp=T0+60 seconds` | 0 seconds | Expired |
| `T0` | `exp=T0−10 seconds` | 30 seconds | Within tolerance, acceptable per policy |
| `T0` | `exp=T0−60 seconds` | 30 seconds | Expired beyond tolerance |
| `T0` | `nbf=T0+10 seconds` | 30 seconds | Within tolerance, acceptable per policy |
| `T0` | `nbf=T0+60 seconds` | 30 seconds | Not yet valid beyond tolerance |

Avoid drawing conclusions right at **exact equality** between `now` and `exp` without verifying the exact semantics, timestamp precision, and boundary comparison behavior of the validator. For business-level tests, pick timestamps **clearly** on either side of the boundary; reserve exact-equality checks for dedicated validator tests aligned with your library version's contract.

Beyond time cases, continue testing invalid signatures, wrong `iss`/`aud`, malformed claims, missing scopes, and missing tokens. Fixing the clock solves only one source of instability and does not replace comprehensive security testing.

## 9. Specific Notes for Reactive, OAuth2, and OIDC

With Spring WebFlux, requests pass through `SecurityWebFilterChain` and `ReactiveJwtDecoder`. Do not assume a Servlet `JwtDecoder` bean automatically applies to Reactive. `WebTestClient` can send a Bearer header just like real HTTP; configure a corresponding `ReactiveJwtDecoder` (for instance, a reactive decoder wrapping the test decoder logic, depending on application design) and ensure the timestamp validator uses a deterministic clock.

```java
webTestClient.get()
    .uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(expiredSignedJwt))
    .exchange()
    .expectStatus().isUnauthorized();
```

This snippet assumes a configured WebFlux resource server and a test token signed with a key recognized by the decoder. `SecurityMockServerConfigurers.mockJwt()` suits authorization tests with a mocked authentication, while a Bearer header with a real decoder is what verifies rejection by `exp`/`nbf`.

With OAuth2/OIDC, tokens may also be governed by policies on issuer, audience, nonce, max age, login session lifetime, and refresh tokens. Do not assume replacing the clock on a single `JwtTimestampValidator` controls every time comparison in the system. If the OIDC/client library or application layer has its own time source, identify and replace the exact component under test.

## 10. Common Pitfalls and How to Avoid Them

**Calling `Instant.now()` in both production code and tests.** Each site reads a slightly different instant, putting tests into unpredictable windows. Inject `Clock` via constructor or pass `Instant` to the token factory, reading the clock once per issuance event.

**Changing `exp` without re-signing the token.** A JWT's signature protects the entire payload; hand-editing the payload section of a compact token invalidates the signature. Use `JwtEncoder` or a token factory to create and sign a fresh token for each scenario.

**Testing expired tokens with `.with(jwt())`.** This API works well for authorization assertions against `SecurityContext`, but does not execute the full real JWT authentication pipeline. Use a Bearer header when the goal is testing the decoder/validators and HTTP `401`.

**Fixing only issuance time.** If `JwtDecoder` still checks against `Clock.systemUTC()`, tokens can eventually expire even though the test did not change. You must fix or control the clock at validation time as well.

**Replacing the validator and accidentally dropping issuer/audience checks.** `setJwtValidator(...)` overwrites the active validator. Always recompose the checks required in production.

**Using local time.** Token validation should rely on `Instant` and UTC; convert to `ZonedDateTime` only for display. Never let a CI machine's timezone or DST transitions alter timestamp semantics.

**Forgetting clock skew tolerance.** With non-zero skew, tokens expired by a few seconds can still be accepted. Set skew explicitly in tests and cover timestamps both inside and outside the tolerance.

**Sharing a mutable clock across multiple tests.** Parallel tests can corrupt each other's state. Use immutable clocks or instantiate isolated test instances.

**Assuming `iat` is checked automatically.** If policy forbids tokens issued in the future or older than a maximum age, write and test a dedicated validator for that requirement.

## 11. Pre-Completion Checklist

- Tokens are genuinely signed with `JwtEncoder`/a test key matching `JwtDecoder`; no production secrets are used.
- `iat`, `nbf`, and `exp` are derived from a controlled `Instant`/`Clock` with clear TTLs.
- The validator's clock is fixed or controlled, not just the issuance clock.
- The validator chain retains all required issuer, audience, and business-rule checks.
- Tests cover **valid token**, **expired token**, **not-yet-valid token**, and **crossing the expiration boundary** without `sleep`.
- Clock skew is explicitly decided and tested at timestamps inside and outside tolerance.
- HTTP tests send `Authorization: Bearer <signed JWT>` and assert `401` on decoder rejection; separate permission tests assert `403` when identity is valid but lacks authority.
- The right stack components are used: Servlet (`JwtDecoder`/`MockMvc`) or Reactive (`ReactiveJwtDecoder`/`WebTestClient`).
- Test cases are independent of OS wall-clock time, timezone, and execution order.

**Core takeaway:** tests using real signed JWTs stay stable when time is treated as explicitly controlled data. Derive claims from fixed instants, give validators a controllable time source, and exercise pre- and post-expiration states by varying either the clock or the token timestamps. That way, your test suite cleanly separates JWT authentication errors from HTTP authorization errors and stays independent of CI speed or wall-clock time.
