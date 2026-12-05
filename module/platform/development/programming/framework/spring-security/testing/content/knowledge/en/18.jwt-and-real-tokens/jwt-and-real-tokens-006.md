# `exp`, `nbf`, and Allowed Clock Skew When Testing JWTs

In the **JWT and Real Tokens** chapter of the **SPRING_SECURITY_TESTING** module, learners need not only to check whether a request is allowed access, but also to prove that the application **actually rejects JWTs that are not yet valid or have already expired**. This lesson focuses on three factors directly tied to token time validation: the `exp` claim, the `nbf` claim, and **clock skew/leeway** (the tolerated time drift window).

The module uses `spring-security-test` on both **Servlet** and **Reactive**, with `MockMvc`, `WebTestClient`, `SecurityContext`, `@WithMockUser`, and mocked JWT/OAuth2/OIDC identities. However, verifying `exp`/`nbf` requires clearly distinguishing **authorization tests with a mocked identity** from **tests of the authentication path for a signed bearer token**. Only the second approach—or testing the real validator directly—proves the JWT timing policy.

## 1. What Do `exp`, `nbf`, and `iat` Mean?

According to the JWT model (RFC 7519), time claims are typically represented as a **NumericDate**: the number of seconds since `1970-01-01T00:00:00Z` (UTC), not local-time strings. Some libraries support fractional seconds; in Java tests, use `Instant` and explicitly specify UTC to avoid depending on the host machine's timezone.

| Claim | Meaning | Typical Policy |
| --- | --- | --- |
| `exp` (*expiration time*) | Time after which the JWT is no longer accepted | Accept only before expiration, optionally tolerating an intentional leeway window |
| `nbf` (*not before*) | Earliest time at which the JWT is accepted | Do not accept the JWT before this timestamp, optionally tolerating an intentional leeway window |
| `iat` (*issued at*) | Time at which the JWT was issued | Used for auditing, token age calculation, and additional policies; **not synonymous with `nbf`** |

Illustrative payload example (not a signed token):

```json
{
  "sub": "fixture-user-17",
  "iss": "https://issuer.test.invalid",
  "aud": ["reports-api"],
  "iat": 1767272400,
  "nbf": 1767272400,
  "exp": 1767272700,
  "scope": "reports.read"
}
```

Here, `exp - nbf = 300` seconds, or roughly five minutes on the UTC clock. The values `sub`, `iss`, `aud`, and `scope` are test data, not real user identities. When writing tests, construct timestamps with `Instant` and let the JWT library convert them into NumericDate values; avoid typing raw epoch seconds by hand without cross-checking.

**Important distinction:** `exp` and `nbf` do not establish who signed the token. A JWT with valid timestamps but a bad signature, untrusted `iss`, or wrong `aud` must still be rejected according to application policy. Conversely, a JWT with a valid signature whose `exp` has passed must not be allowed simply because the signer is trusted.

## 2. What Is Clock Skew/Leeway and How Does It Shift the Validity Window?

Suppose the issuer and resource server run on clocks that differ by a few seconds. If the issuer mints a token with `nbf` set to its current time, a server with a slower clock might consider the token "not yet valid." If the server's clock runs fast, it might treat the token as "expired" earlier than the issuer intended.

**Leeway** is the configured tolerance added to reduce failures from clock drift. Given an evaluation instant `now` and a tolerance `L`, the policy semantics can be understood as:

```text
Check nbf:     now + L >= nbf       (accepted up to L early)
Check exp:     now - L <  exp       (accepted up to L late)

          too early                   valid window               expired
  --------|----------------------------|--------------------------|--------> UTC
       nbf - L                       nbf                        exp + L
```

This diagram assumes `nbf` precedes `exp` and omits other authentication checks. Strict inequality versus equality right on the exact boundary may vary by validator; tests should verify the behavior of **the library version and configuration actually running**, rather than inferring solely from a diagram. A token must satisfy **both** time conditions simultaneously.

Leeway is **not extra token lifetime**. If you configure a 30-second tolerance, the application may continue accepting a token several seconds past `exp`; this is a real security trade-off, not merely a performance tweak. Do not pick an arbitrarily large tolerance just to make tests pass.

### Example Matrix with a Fixed Clock

Set `now = 2026-01-01T12:00:00Z` and `L = 30 seconds`. The table below covers only `exp`/`nbf`, assuming signature, issuer, audience, and all other rules are valid. Cases are intentionally offset by 1 second from the boundary to avoid depending on exact-boundary equality:

| `nbf` | `exp` | Expected | Explanation |
| --- | --- | --- | --- |
| `now - 5 minutes` | `now + 5 minutes` | Valid | Token lies inside the time window |
| `now - 5 minutes` | `now - 29 seconds` | Acceptable | Just past `exp` but still within the 30-second leeway |
| `now - 5 minutes` | `now - 31 seconds` | Rejected | Past `exp` beyond the leeway |
| `now + 29 seconds` | `now + 5 minutes` | Acceptable | Before `nbf` but still within the leeway |
| `now + 31 seconds` | `now + 5 minutes` | Rejected | Too early relative to `nbf` |
| `now + 31 seconds` | `now - 31 seconds` | Rejected | Violates both conditions |

In high-security systems, `L = 0` may be chosen if clocks are synchronized and the token acceptance contract permits it. In distributed systems, tolerance is usually small, configured explicitly, and tested as part of security policy. Default values depend on the library, version, and how the validator is constructed; **never assume every Spring Security application uses the same default**.

## 3. Where Does Spring Security Check JWT Timestamps?

For a resource server receiving `Authorization: Bearer <JWT>`, the overall verification path is:

```mermaid
flowchart TD
  A[HTTP request with Bearer JWT] --> B[Security filter / web filter]
  B --> C[JwtDecoder / ReactiveJwtDecoder]
  C --> D{Format and signature valid?}
  D -- No --> R401[401 Unauthorized]
  D -- Yes --> E{Validators: exp, nbf, iss, aud...?}
  E -- No --> R401
  E -- Yes --> F[Authentication with authorities]
  F --> G{Sufficient permission for endpoint?}
  G -- No --> R403[403 Forbidden]
  G -- Yes --> R2XX[Allow request to proceed]
```

On Servlet, the application typically configures a `SecurityFilterChain` with `oauth2ResourceServer(...jwt...)` and a `JwtDecoder`. On Reactive, the equivalent mechanism uses `SecurityWebFilterChain` and `ReactiveJwtDecoder`. Timestamp checks can be handled by `JwtTimestampValidator`, usually combined with issuer/audience validators and custom rules.

**401** is the typical expected outcome when a bearer token is rejected by the decoder/validator, such as past `exp` or before `nbf`. **403** occurs when the token authenticated successfully but the principal lacks the required authority. Actual behavior also depends on the application's exception handling and entry point; tests should assert statuses against the real HTTP security configuration.

Tools like `@WithMockUser`, `user(...)`, `jwt()`, `mockJwt()`, `oauth2Login()`, and `oidcLogin()` are great for testing post-authentication authorization/logic. However, when using them, you are **supplying an identity already presumed to be authenticated**. Putting an expired `exp` claim into `jwt()` does not cause the request to go through `JwtDecoder` and be rejected.

## 4. Testing `JwtTimestampValidator` Directly with a Fixed Clock

To verify exact leeway boundaries without depending on test execution time, use `Clock.fixed(...)`. This is a **validator** test: it verifies the behavior of `JwtTimestampValidator`, not JWS signature verification or activation of the HTTP filter chain.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;

class JwtTimeWindowTest {

    private static final Instant NOW =
        Instant.parse("2026-01-01T12:00:00Z");

    private JwtTimestampValidator validator;

    @BeforeEach
    void setUp() {
        validator = new JwtTimestampValidator(Duration.ofSeconds(30));
        validator.setClock(Clock.fixed(NOW, ZoneOffset.UTC));
    }

    private Jwt fixture(Instant nbf, Instant exp) {
        return Jwt.withTokenValue("synthetic-unsigned-fixture")
            .header("alg", "RS256")
            .claim("sub", "fixture-user")
            .notBefore(nbf)
            .expiresAt(exp)
            .build();
    }

    @Test
    void ordinaryValidTimeWindowIsAccepted() {
        Jwt jwt = fixture(NOW.minusSeconds(300), NOW.plusSeconds(300));
        assertFalse(validator.validate(jwt).hasErrors());
    }

    @Test
    void expirationWithinLeewayIsAccepted() {
        Jwt jwt = fixture(NOW.minusSeconds(300), NOW.minusSeconds(29));
        assertFalse(validator.validate(jwt).hasErrors());
    }

    @Test
    void expirationBeyondLeewayIsRejected() {
        Jwt jwt = fixture(NOW.minusSeconds(300), NOW.minusSeconds(31));
        assertTrue(validator.validate(jwt).hasErrors());
    }

    @Test
    void notBeforeWithinLeewayIsAccepted() {
        Jwt jwt = fixture(NOW.plusSeconds(29), NOW.plusSeconds(300));
        assertFalse(validator.validate(jwt).hasErrors());
    }

    @Test
    void notBeforeBeyondLeewayIsRejected() {
        Jwt jwt = fixture(NOW.plusSeconds(31), NOW.plusSeconds(300));
        assertTrue(validator.validate(jwt).hasErrors());
    }

    @Test
    void bothChecksMustPass() {
        Jwt jwt = fixture(NOW.plusSeconds(31), NOW.minusSeconds(31));
        assertTrue(validator.validate(jwt).hasErrors());
    }
}
```

Here `synthetic-unsigned-fixture` is merely data used to construct an in-memory `Jwt` object. It is **not a bearer token that can be sent over the wire**. The `alg` header only completes the test object's fields; this test performs no algorithm or signature verification. You must use a real decoder to verify that part.

### Why Avoid `Thread.sleep()`?

If you create a token expiring in two seconds and make the test sleep for three seconds, the outcome depends on CPU scheduling, CI latency, and the system clock. Tests become flaky and slow. With `Clock.fixed`, the evaluation instant stays constant across runs; you only adjust `nbf` and `exp` to the offsets you want to test.

To test the **exact boundary** `exp = now ± L` or `nbf = now ± L`, add separate tests after confirming the comparison operators used by your version of `JwtTimestampValidator`. Do not mix library boundary tests with business rule tests to avoid making failures hard to diagnose.

## 5. Configuring Explicit Leeway on `NimbusJwtDecoder`

In a Servlet resource server, one way to control the timing policy is to construct `JwtTimestampValidator` with an explicit `Duration` and attach it to `NimbusJwtDecoder` alongside other validators. The following example uses a **test-only RSA public key** and a fictional issuer; it illustrates how validators are wired together, not a complete production configuration:

```java
@Bean
JwtDecoder testJwtDecoder(RSAPublicKey fixturePublicKey) {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withPublicKey(fixturePublicKey).build();

    JwtTimestampValidator timestamp =
        new JwtTimestampValidator(Duration.ofSeconds(30));
    timestamp.setClock(Clock.fixed(
        Instant.parse("2026-01-01T12:00:00Z"), ZoneOffset.UTC));

    OAuth2TokenValidator<Jwt> issuer =
        new JwtIssuerValidator("https://issuer.test.invalid");

    OAuth2TokenValidator<Jwt> audience =
        new JwtClaimValidator<List<String>>(
            "aud", values -> values != null && values.contains("reports-api"));

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        timestamp, issuer, audience));

    return decoder;
}
```

You need to supply an `RSAPublicKey` bean/fixture matching the test private key used to sign tokens, and import the Spring Security OAuth2 types along with `java.time`, `java.security.interfaces`, and `java.util`. When calling `setJwtValidator(...)`, you **replace the decoder's validator chain**; include all checks required by the application (`exp`, `nbf`, `iss`, `aud`, custom claims). Do not accidentally drop an essential default validator just to change the clock skew. The sample configuration uses a fixed clock **only in tests**; a live system requires synchronized real-time clocks and a leeway setting matching policy.

In Reactive, the same idea applies to `ReactiveJwtDecoder`/`NimbusReactiveJwtDecoder` and its corresponding validators, then passing that decoder into the `SecurityWebFilterChain` configuration. The exact builder APIs for decoders and issuer/JWK configuration can vary by usage and Spring Security version; what matters is **testing the real validator attached to the decoder actually serving HTTP requests**.

## 6. HTTP Integration Tests Must Send Signed JWTs, Not Mock JWTs

The `JwtTimestampValidator` test in section 4 is fast and precise, but it does not prove that the HTTP endpoint actually invokes that decoder. To test the complete HTTP path, create a **test RSA key** and a **real JWT signed with that test key**, then send the compact JWT string in the `Authorization` header.

A JWT signing fixture using Nimbus JOSE + JWT can be written as follows (focusing on token generation):

```java
static String signFixture(
    RSAPrivateKey fixturePrivateKey,
    Instant notBefore,
    Instant expiresAt
) throws JOSEException {
    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .subject("fixture-user")
        .issuer("https://issuer.test.invalid")
        .audience("reports-api")
        .issueTime(Date.from(Instant.parse("2026-01-01T11:55:00Z")))
        .notBeforeTime(Date.from(notBefore))
        .expirationTime(Date.from(expiresAt))
        .claim("scope", "reports.read")
        .build();

    SignedJWT signed = new SignedJWT(
        new JWSHeader.Builder(JWSAlgorithm.RS256)
            .type(JOSEObjectType.JWT)
            .build(),
        claims);
    signed.sign(new RSASSASigner(fixturePrivateKey));
    return signed.serialize();
}
```

Generate the keys with `KeyPairGenerator.getInstance("RSA")`, initialize to `2048` bits (or a size appropriate to your test setup), and extract `RSAPrivateKey`/`RSAPublicKey` from that pair. You can generate a fresh key per test class or test run. Never use private keys, certificates, JWKs, or tokens copied from deployed environments. The APIs used in the example are `com.nimbusds.jose.*` and `com.nimbusds.jwt.*`; Nimbus typically comes alongside Spring Security OAuth2 JOSE, though the exact dependency must be configured in your project.

In a Spring MVC test with `MockMvc`, a `SecurityFilterChain` enabling `oauth2ResourceServer(oauth -> oauth.jwt(...))`, `JwtDecoder` configured as in section 5, and a secured endpoint, typical assertions look like:

```java
Instant now = Instant.parse("2026-01-01T12:00:00Z");

String expired = signFixture(
    fixturePrivateKey, now.minusSeconds(300), now.minusSeconds(31));

mockMvc.perform(get("/api/reports")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + expired))
    .andExpect(status().isUnauthorized());

String tooEarly = signFixture(
    fixturePrivateKey, now.plusSeconds(31), now.plusSeconds(300));

mockMvc.perform(get("/api/reports")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + tooEarly))
    .andExpect(status().isUnauthorized());

String valid = signFixture(
    fixturePrivateKey, now.minusSeconds(300), now.plusSeconds(300));

mockMvc.perform(get("/api/reports")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + valid))
    .andExpect(status().isOk());
```

This is a **snippet from a test fixture that already has** `mockMvc`, `fixturePrivateKey`, a decoder with the matching public key, and the `GET /api/reports` endpoint; it is not a standalone test class to paste verbatim. Beyond timestamps, the test will return `200` only if the `SecurityFilterChain`, issuer, audience, scope, and endpoint access rules all align. Add the imports for JUnit, Spring MVC Test, `java.time`, Nimbus, and the relevant Java types in your fixture.

Add two near-boundary cases with `exp = now - 29 seconds` and `nbf = now + 29 seconds`; both should be accepted time-wise if the policy is 30 seconds. To prove that 401 came from **expiration** rather than another error, you must have at least one token signed with the same key, same issuer/audience, and same scope—but valid timestamps—accepted under **the exact same test configuration**. Only then vary each claim under test independently.

### Distinguishing `jwt()`/`mockJwt()` from Real Bearer Tokens

The following example creates a mock authentication in MockMvc:

```java
mockMvc.perform(get("/api/reports")
        .with(jwt().jwt(claims -> claims
            .expiresAt(Instant.parse("2000-01-01T00:00:00Z")))))
    .andExpect(status().isOk()); // May still return 200 if authorization rules allow
```

`SecurityMockMvcRequestPostProcessors.jwt()` does not route the JWT through the bearer decoder's signature and timestamp verification. Likewise, `SecurityMockServerConfigurers.mockJwt()` on `WebTestClient` simulates an already-authenticated JWT identity. They are great for testing **post-authentication** behavior such as `SCOPE_reports.read`, claim mapping, `@PreAuthorize`, and tenant checks, but unsuitable for proving `exp`/`nbf` enforcement at the HTTP boundary.

## 7. Reactive: Verifying the Same Policy via `WebTestClient`

For a WebFlux application, the core requirement is that `WebTestClient` sends a **real Bearer header** to an application with a real `SecurityWebFilterChain` and `ReactiveJwtDecoder`. Do not use `.mutateWith(mockJwt())` in tests verifying `exp`/`nbf`:

```java
String tooEarly = signFixture(
    fixturePrivateKey, now.plusSeconds(31), now.plusSeconds(300));

webTestClient.get()
    .uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(tooEarly))
    .exchange()
    .expectStatus().isUnauthorized();

String valid = signFixture(
    fixturePrivateKey, now.minusSeconds(300), now.plusSeconds(300));

webTestClient.get()
    .uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(valid))
    .exchange()
    .expectStatus().isOk();
```

Variables and fixtures follow section 6. For a `WebTestClient` bound directly to the application context, enable the corresponding Spring Security test configurer (`springSecurity()`) so the test does not run without security filters. For deterministic time testing, the decoder must use a defined policy/skew, and test tokens must be built against the same reference clock. On Reactive, you can also test `ReactiveJwtDecoder.decode(...)` directly and assert error signals with `StepVerifier`, then add HTTP integration tests to verify 401.

## 8. Edge Cases and Configuration Bugs to Catch

| Case | What to Check |
| --- | --- |
| Missing `exp` | RFC treats `exp` as optional; if the system **requires tokens to expire**, add a validator requiring `exp` presence rather than assuming the library always rejects it |
| Missing `nbf` | Often accepted by default policy; if the issuer contract requires `nbf`, add a claim presence rule |
| `exp <= nbf` | Token may lack a normal validity window; if policy requires, validate the consistency of both bounds, not just each claim independently |
| `iat` in the future | `iat` is not `nbf`; if you need to restrict future issuance timestamps or maximum token age, add a dedicated validator |
| Issuer in UTC, app in UTC+7 | Compare using `Instant`/epoch seconds rather than converting epochs to local time and comparing strings |
| Valid timestamps, bad signature | Decoder must reject; leeway tests must never bypass signing/verification |
| Valid timestamps, wrong `iss`/`aud` | Issuer/audience validators must reject; never assume valid timestamps imply trust |
| `L` configured too wide | Tokens may be accepted seconds or minutes past expiry or before `nbf`; review as a security policy change |
| Test time derived from `Instant.now()` | Near-threshold results can flake due to execution latency; use `Clock.fixed` in validator unit tests and sufficient offsets in integration tests |
| Overwriting default validators | When calling `decoder.setJwtValidator(...)`, verify that all mandatory validators remain present |

When policy requires `exp`, you can add a validator like this:

```java
OAuth2TokenValidator<Jwt> requireExp = jwt -> {
    if (jwt.getExpiresAt() == null) {
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error(
                "invalid_token", "Missing required exp claim", null));
    }
    return OAuth2TokenValidatorResult.success();
};
```

The `requireExp` validator must be **composed** with timestamp, issuer, and audience validators, never used alone. Similarly, to require `nbf`, check `jwt.getNotBefore() != null`. Requirements on mandatory claims must come from your API/IdP authentication contract, not guesswork from examples.

## 9. Hands-On Exercise: Verifying the Time Window for a REST API

Suppose `GET /api/reports` accepts only JWTs signed with a test RSA key, with `iss = https://issuer.test.invalid`, `aud = reports-api`, and authority `SCOPE_reports.read`. Configure `leeway = 30 seconds` in a dedicated test profile.

1. Instantiate `JwtTimestampValidator` with `Clock.fixed` and write unit tests for `exp` expired by 29/31 seconds, `nbf` early by 29/31 seconds, and a valid token inside the window.
2. Generate a test RSA key pair and sign a valid bearer JWT. Send the request via `MockMvc` and verify the API returns `200` when timestamps, signature, issuer, audience, and permissions are all valid.
3. Change only `exp` to 31 seconds in the past, keeping everything else intact. Verify `401`. Repeat with `nbf` 31 seconds in the future.
4. For WebFlux, do the same with `WebTestClient`, `SecurityWebFilterChain`, and `ReactiveJwtDecoder`. Use signed bearer tokens—do not use `mockJwt()` in timestamp tests.
5. Try a request using `jwt()`/`mockJwt()` with an expired `exp`, explain why the result does not prove decoder correctness, and keep that test scoped solely to authorization behavior.
6. Add cases for missing `exp`, missing `nbf`, wrong issuer, wrong audience, and bad signature per application policy. Never use keys or tokens taken from deployed environments.

The expected outcome is a test suite reproducible locally and in CI that clearly separates **401 from token authentication failure**, **403 from insufficient permissions**, and **200 when the token is valid and authorized**. For every negative case, record which component rejected the request: parser/signature, timestamp validator, issuer/audience validator, or authorization. This provides concrete evidence of HTTP protection policy rather than merely checking JSON claim presence.

## Takeaways

- `exp` sets the expiration cutoff; `nbf` sets when acceptance begins; `iat` is the issuance timestamp and requires a separate policy if enforced.
- Clock skew/leeway permits a small time tolerance at **both the `nbf` boundary and the `exp` boundary**; it must be chosen by policy and explicitly tested.
- `JwtTimestampValidator` with `Clock.fixed` verifies exact time windows without depending on CI speed.
- `jwt()` and `mockJwt()` are useful for authorization tests, but **do not verify signatures or the decoder's rejection of expired/not-yet-valid JWTs**.
- To verify real HTTP authentication, send a JWT **signed with a test key** via `Authorization: Bearer ...` and ensure the real decoder/validators execute inside the Servlet or Reactive filter chain.
