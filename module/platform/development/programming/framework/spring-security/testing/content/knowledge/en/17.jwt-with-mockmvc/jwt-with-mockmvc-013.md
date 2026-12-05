# Never Use Mock JWTs to Conclude Signatures or Token Expiration Were Verified

## 1. The Problem and Boundaries to Understand

In Spring Security testing, `MockMvc` sends HTTP requests through a Servlet application without starting an external HTTP server. The `spring-security-test` library provides `SecurityMockMvcRequestPostProcessors.jwt()` to quickly construct a mock JWT-authenticated identity. This is convenient for testing authorization rules, such as allowing callers with `SCOPE_reports:read` to access `GET /api/reports`.

However, a `200 OK` result when using `with(jwt())` **does not prove** that the application verified:

- Whether the JWS/JWT signature and signing key are trusted.
- Whether the signing algorithm is permitted, including rejecting `alg: none`.
- The expiration timestamp `exp` and not-before timestamp `nbf`.
- The issuer `iss`, audience `aud`, or custom claim validation rules.
- Whether the token has been revoked, or whether an OAuth2/OIDC logout flow invalidated the token.

In the `SPRING_SECURITY_TESTING` module, the lesson goal is knowing how to use **MockMvc to verify authorization with mock JWTs** and how to write **real Bearer token authentication tests through the filter chain and `JwtDecoder`**. Both test types have distinct value; never use evidence from one type to draw conclusions for the other.

After this lesson, you will be able to:

1. Explain the difference between `jwt()` and sending an `Authorization: Bearer ...` header.
2. Test allowed or denied endpoints using mock scopes/authorities.
3. Build genuinely signed JWS tokens to test bad signatures, expired tokens, and wrong issuers.
4. Distinguish `401 Unauthorized` caused by authentication failure from `403 Forbidden` caused by missing permissions.
5. Spot situations where mocking a decoder or disabling filters causes security tests to yield misleading results.

## 2. Two Paths in Spring Security

**Mock JWT Path (Spring Security Test):** Calling `mockMvc.perform(get(...).with(jwt()))` causes the request post-processor to construct a mock `Jwt`/`JwtAuthenticationToken` and populate the `SecurityContext` for testing. Authorization checks still run, but the test never sends a signed JWT string for `JwtDecoder` to verify.

**Real Bearer Path (OAuth2 Resource Server):** Sending `Authorization: Bearer eyJ...` with the filter chain active causes `BearerTokenAuthenticationFilter` to extract the bearer token; `JwtAuthenticationProvider` uses `JwtDecoder` to check the JWS and configured token validators. Only after the token is accepted does Spring Security create authentication and check authorities.

~~~mermaid
flowchart TD
    A["MockMvc .with(jwt())"] --> B["Spring Security Test attaches mock JwtAuthenticationToken"]
    B --> C["SecurityContext / permission check"]
    D["HTTP Authorization: Bearer <JWS>"] --> E["BearerTokenAuthenticationFilter"]
    E --> F["JwtAuthenticationProvider → JwtDecoder"]
    F --> G{"Signature and claims valid?"}
    G -- "No" --> H["401 Unauthorized"]
    G -- "Yes" --> C
    C --> I{"Required authority present?"}
    I -- "No" --> J["403 Forbidden"]
    I -- "Yes" --> K["200 OK / controller"]
~~~

| Request | Signature checked? | `exp`/`nbf` checked by decoder? | Can authorization rules run? |
| --- | --- | --- | --- |
| `get(...).with(jwt())` | No | No | Yes |
| `get(...).with(jwt().authorities(...))` | No | No | Yes, with mock authorities |
| `get(...).header("Authorization", "Bearer " + signedJwt)` | Yes, if real filter and decoder are configured | Yes, per enabled validators | Yes, after token passes validation |
| `get(...).header("Authorization", "Bearer " + invalidJwt)` | Decoder attempts validation and rejects | Depends on whether token reaches validators | Must not reach controller when authentication fails |

**Core principle:** a test only proves the behavior of components the request actually traverses. Having a `Jwt` object in `SecurityContext` does not mean the decoder or cryptographic libraries executed.

## 3. Sample Servlet Application for Testing

Suppose the application exposes `GET /api/reports` permitting only the `SCOPE_reports:read` authority. A suitable Spring Boot dependency set:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

Security filter chain:

~~~java
@Configuration
@EnableWebSecurity
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports:read")
                .anyRequest().authenticated())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

Controller:

~~~java
@RestController
class ReportsController {
    @GetMapping("/api/reports")
    String reports() {
        return "confidential-report";
    }
}
~~~

Key Java types are `HttpSecurity`, `SecurityFilterChain`, `HttpMethod`, `SessionCreationPolicy`, `Customizer`, and Spring annotations. A JWT resource server application needs a properly configured `JwtDecoder`. In Section 6, we provide a real decoder with test keys to exercise the Bearer path without depending on an external Identity Provider.

When running with Spring Boot, use `@SpringBootTest` and `@AutoConfigureMockMvc` to integrate security filters. If constructing `MockMvc` manually via `MockMvcBuilders.webAppContextSetup(...)`, apply `springSecurity()`. Never use `@AutoConfigureMockMvc(addFilters = false)` in token authentication tests.

## 4. Using `jwt()` for Its Intended Purpose: Authorization Testing

`jwt()` builds mock authentication very quickly. You can test both allow and deny branches:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@Import(LocalJwtTestConfig.class)
class MockJwtAuthorizationTests {
    @Autowired
    MockMvc mockMvc;

    @Test
    void validScopeAllowsAccess() throws Exception {
        mockMvc.perform(get("/api/reports")
                    .with(jwt().jwt(builder -> builder
                        .subject("learner")
                        .claim("scope", "reports:read"))))
               .andExpect(status().isOk())
               .andExpect(content().string("confidential-report"));
    }

    @Test
    void missingScopeIsForbidden() throws Exception {
        mockMvc.perform(get("/api/reports")
                    .with(jwt().jwt(builder -> builder
                        .subject("learner")
                        .claim("scope", "profile"))))
               .andExpect(status().isForbidden());
    }
}
~~~

By default, `JwtGrantedAuthoritiesConverter` converts `scope: "reports:read"` into the `SCOPE_reports:read` authority. With `scope: "profile"`, the user is **mocked as authenticated** yet cannot read reports, so `403` is expected rather than `401`.

When you want to skip scope conversion and set authorities directly, you can use:

~~~java
mockMvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports:read"))))
       .andExpect(status().isOk());
~~~

This test only proves that authorization rules handle an existing authority. It **does not prove the converter properly transforms claims into authorities**, because the authority was supplied directly. To test the converter separately, run dedicated converter tests or real Bearer requests passing through the conversion mechanism.

### 4.1. Important Counterexample: An Expired Mock Token Can Still Receive 200

~~~java
import java.time.Instant;
import org.springframework.security.oauth2.jwt.Jwt;

@Test
void expiredSyntheticJwtCanStillPassAuthorization() throws Exception {
    Instant now = Instant.now();

    Jwt syntheticJwt = Jwt.withTokenValue("not-a-real-signed-jws")
            .header("alg", "none")
            .subject("learner")
            .issuedAt(now.minusSeconds(1_200))
            .expiresAt(now.minusSeconds(600))
            .claim("scope", "reports:read")
            .build();

    mockMvc.perform(get("/api/reports")
                .with(jwt().jwt(syntheticJwt)))
           .andExpect(status().isOk());
}
~~~

In this example, the token value is not even a valid JWS and `exp` is 10 minutes in the past. The test can still receive `200` because `jwt()` created a mock authentication with the matching scope without invoking a decoder to check expiration or signatures.

This is **expected behavior of the mocking utility**. The right conclusion is: the authorization rule permits a principal holding the `reports:read` scope. The wrong conclusion is: production accepts unsigned or expired tokens.

## 5. Distinguishing JWT-Related Errors

| Condition | Typical default outcome in Bearer APIs | Meaning |
| --- | --- | --- |
| No bearer token sent to protected endpoint | `401 Unauthorized` | Unauthenticated |
| JWS signed by untrusted key | `401 Unauthorized` | Signature verification failed |
| Expired JWT or before `nbf` | `401 Unauthorized` | Rejected by timestamp validator |
| JWT with wrong `iss` or `aud` checked by the app | `401 Unauthorized` | Token validation failed |
| Valid JWT lacking scope/role | `403 Forbidden` | Authenticated, but unauthorized |
| `with(jwt())` with matching scope | May return `200 OK` | Mocked authentication; does not prove cryptographic token validity |

These codes apply to resource-server configurations with standard entry points and access-denied handlers. If a project customizes responses, base assertions on your actual HTTP contract.

## 6. Configuring Real Token Signing and Verification for Tests

To write tests free of external service dependencies, we mint JWS tokens signed with **HS256** using `NimbusJwtEncoder` and decode them with `NimbusJwtDecoder`. The configuration below is **for test examples only**. Production systems using RSA/ECDSA and an Identity Provider's JWK Set URI must use corresponding decoders and trusted keys.

### 6.1. Unmocked Decoder

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

import com.nimbusds.jose.jwk.source.ImmutableSecret;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;

@TestConfiguration(proxyBeanMethods = false)
class LocalJwtTestConfig {

    static final String ISSUER = "https://issuer.example.test";

    static final SecretKey TRUSTED_KEY = new SecretKeySpec(
            "0123456789abcdef0123456789abcdef"
                .getBytes(StandardCharsets.UTF_8),
            "HmacSHA256");

    static final SecretKey OTHER_KEY = new SecretKeySpec(
            "abcdef0123456789abcdef0123456789"
                .getBytes(StandardCharsets.UTF_8),
            "HmacSHA256");

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withSecretKey(TRUSTED_KEY)
                .macAlgorithm(MacAlgorithm.HS256)
                .build();

        decoder.setJwtValidator(
                JwtValidators.createDefaultWithIssuer(ISSUER));
        return decoder;
    }

    @Bean
    JwtEncoder jwtEncoder() {
        return new NimbusJwtEncoder(new ImmutableSecret<>(TRUSTED_KEY));
    }
}
~~~

`TRUSTED_KEY` and `OTHER_KEY` are public example keys in this exercise—never use them as production keys. `JwtDecoder` runs for real here: verifying signatures with the trusted key and executing timestamp/issuer validators. `JwtValidators.createDefaultWithIssuer(...)` includes default timestamp checks plus the issuer validator.

Note: many applications already define a `JwtDecoder` bean. In that case, tests must override the bean using your project's test configuration mechanism to avoid conflicting beans. **Never mock `JwtDecoder.decode(...)` to return a canned `Jwt`** when the goal is testing signatures, because doing so skips cryptographic verification again.

### 6.2. Helper to Mint Real Signed JWS Tokens

~~~java
import java.time.Instant;
import org.springframework.security.oauth2.jose.jws.JwsHeader;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;

static String sign(
        JwtEncoder encoder,
        String issuer,
        Instant issuedAt,
        Instant expiresAt,
        String scope) {

    JwtClaimsSet claims = JwtClaimsSet.builder()
            .issuer(issuer)
            .subject("learner")
            .issuedAt(issuedAt)
            .expiresAt(expiresAt)
            .claim("scope", scope)
            .build();

    return encoder.encode(JwtEncoderParameters.from(
            JwsHeader.with(MacAlgorithm.HS256).build(),
            claims)).getTokenValue();
}
~~~

`sign(...)` is a helper placed inside the integration test class in Section 7. To verify JWS handling, send **the newly signed token string** in `Authorization: Bearer ...`. Never add `with(jwt())` on the same request; doing so keeps the result from cleanly reflecting the bearer authentication path under test.

## 7. Integration Cases: Verifying Signatures, Expiration, and Permissions

The tests below use the `/api/reports` app from Section 3, `LocalJwtTestConfig` from Section 6.1, and `sign(...)` from Section 6.2. Place `sign` inside the test class:

~~~java
import java.time.Instant;
import com.nimbusds.jose.jwk.source.ImmutableSecret;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@Import(LocalJwtTestConfig.class)
class BearerJwtVerificationTests {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    JwtEncoder encoder;

    // Place static sign(...) helper from Section 6.2 in this class.

    @Test
    void validSignedTokenIsAccepted() throws Exception {
        Instant now = Instant.now();
        String token = sign(encoder,
                LocalJwtTestConfig.ISSUER,
                now.minusSeconds(60),
                now.plusSeconds(900),
                "reports:read");

        mockMvc.perform(get("/api/reports")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
               .andExpect(status().isOk())
               .andExpect(content().string("confidential-report"));
    }

    @Test
    void tokenSignedByAnotherKeyIsRejected() throws Exception {
        JwtEncoder untrusted = new NimbusJwtEncoder(
                new ImmutableSecret<>(LocalJwtTestConfig.OTHER_KEY));
        Instant now = Instant.now();
        String token = sign(untrusted,
                LocalJwtTestConfig.ISSUER,
                now.minusSeconds(60),
                now.plusSeconds(900),
                "reports:read");

        mockMvc.perform(get("/api/reports")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
               .andExpect(status().isUnauthorized());
    }

    @Test
    void expiredTokenIsRejected() throws Exception {
        Instant now = Instant.now();
        String token = sign(encoder,
                LocalJwtTestConfig.ISSUER,
                now.minusSeconds(1_200),
                now.minusSeconds(600),
                "reports:read");

        mockMvc.perform(get("/api/reports")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
               .andExpect(status().isUnauthorized());
    }

    @Test
    void wrongIssuerIsRejected() throws Exception {
        Instant now = Instant.now();
        String token = sign(encoder,
                "https://different-issuer.example.test",
                now.minusSeconds(60),
                now.plusSeconds(900),
                "reports:read");

        mockMvc.perform(get("/api/reports")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
               .andExpect(status().isUnauthorized());
    }

    @Test
    void validTokenWithoutScopeIsForbidden() throws Exception {
        Instant now = Instant.now();
        String token = sign(encoder,
                LocalJwtTestConfig.ISSUER,
                now.minusSeconds(60),
                now.plusSeconds(900),
                "profile");

        mockMvc.perform(get("/api/reports")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
               .andExpect(status().isForbidden());
    }

    @Test
    void noBearerHeaderIsUnauthorized() throws Exception {
        mockMvc.perform(get("/api/reports"))
               .andExpect(status().isUnauthorized());
    }
}
~~~

These cases produce **structurally valid JWS tokens** to test signature rejection. Sending `"Bearer garbage"` and getting `401` only proves the decoder rejects an unparseable token; it is not enough to prove signature verification ran. A token signed with `OTHER_KEY` passes parsing and must be rejected by the decoder trusting `TRUSTED_KEY`.

**A positive control is mandatory:** if every test expects `401`, the entire decoder configuration might be rejecting all requests. A properly signed token returning `200` proves at least one valid authentication flow works; only then do bad-signature, expired, and wrong-issuer cases have clear meaning.

## 8. Additional Validators and Advanced Scenarios

### 8.1. `nbf` Timestamp and Clock Skew

Spring Security uses `JwtTimestampValidator` to check validity windows. The validator may tolerate a small clock skew (typically around 60 seconds by default), so tests should use offsets of several minutes. Example of a token not yet valid:

~~~java
Instant now = Instant.now();
JwtClaimsSet claims = JwtClaimsSet.builder()
        .issuer(LocalJwtTestConfig.ISSUER)
        .subject("learner")
        .issuedAt(now)
        .notBefore(now.plusSeconds(600))
        .expiresAt(now.plusSeconds(1_800))
        .claim("scope", "reports:read")
        .build();
~~~

Sign the token with the real encoder, send the Bearer header, and expect `401`. Never test `nbf` by setting a claim on `jwt()` and drawing conclusions about validators; the mock helper does not run that validation.

### 8.2. Checking Audience When Required by the Application

`JwtValidators.createDefaultWithIssuer(...)` does not automatically check every audience required by your API. For example, if the system only trusts tokens whose `aud` contains `reports-api`, add a dedicated validator:

~~~java
OAuth2TokenValidator<Jwt> audienceValidator =
        new JwtClaimValidator<List<String>>(
            JwtClaimNames.AUD,
            aud -> aud != null && aud.contains("reports-api"));

decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(ISSUER),
            audienceValidator));
~~~

Import `OAuth2TokenValidator`, `JwtClaimValidator`, `JwtClaimNames`, `DelegatingOAuth2TokenValidator`, and `java.util.List`. Then add cases confirming `aud: ["another-api"]` is rejected and `aud: ["reports-api"]` is accepted when other conditions hold. Tokens missing an audience must also be rejected under this policy.

### 8.3. Checking Algorithms, `kid`, and Key Rotation

With a JWK Set from an Identity Provider, the decoder must pick a trusted key and allow only expected algorithms. Systems should test tokens signed with unknown keys, tokens declaring disallowed algorithms, missing `kid`s, and key rotation. Never infer an `alg: none` JWT is safe just because it has valid-looking header/payload sections or claims.

### 8.4. Logout and Token Revocation

A stateless, unexpired, validly signed JWT can still be used after logout **unless the system implements explicit revocation rules**: a `jti` denylist, version bumps, linked session invalidation, or authorization server checks. A basic decoder does not automatically know a user just logged out. With OAuth2/OIDC, local logout does not automatically revoke access tokens at the Identity Provider. Write integration tests for the actual revocation mechanism or OIDC logout when required; mock `jwt()` cannot prove that.

## 9. Distinguishing `401`, `403`, and `200`

| Test | Path | Outcome | What can be concluded |
| --- | --- | --- | --- |
| `with(jwt())` with matching scope | Mock authentication | `200` | Authorization policy permits that scope |
| `with(jwt())` missing scope | Mock authentication | `403` | Policy rejects authenticated callers lacking permission |
| Properly signed, unexpired Bearer with right issuer/scope | Real decoder | `200` | Valid bearer authentication flow works |
| Bearer signed with another key | Real decoder | `401` | Untrusted signatures are rejected |
| Bearer with past `exp` | Real decoder | `401` | Timestamp validation is enforced |
| Bearer with wrong issuer | Real decoder | `401` | Issuer validator is enforced |
| Valid Bearer missing scope | Real decoder | `403` | Authentication succeeded, authorization failed |
| Missing Bearer token | Endpoint security filter chain | `401` | Endpoint requires authentication |

Inspect HTTP responses, relevant body content, and pre/post-request conditions. For strict security requirements, add assertions on the `WWW-Authenticate` header per your API contract. Avoid exact-matching entire decoder error messages, as messages can change across versions and custom entry points.

## 10. Common Mistakes

| Practice | Problem | How to handle |
| --- | --- | --- |
| Using `with(jwt())` and claiming signatures were tested | No Bearer token decoding runs | Send real tokens in `Authorization` |
| Setting a past `exp` on a mock `Jwt` and expecting `401` | Mock authentication skips timestamp validation | Use genuinely signed JWS with `exp` far enough in the past |
| Using `jwt().authorities(...)` to test a claim converter | Authorities are injected directly | Test the converter separately or with real JWTs |
| Mocking `JwtDecoder.decode(...)` to test invalid-signature tokens | Mock decoder can always return a valid `Jwt` | Use real `NimbusJwtDecoder` and test keys |
| Disabling Spring Security filters in MockMvc | Real resource server flow is bypassed | Keep filters enabled, or use `apply(springSecurity())` |
| Having only invalid-token tests returning `401` | Decoder might be rejecting all tokens | Add a valid-token test returning `200` |
| Using `@WithMockUser` to test Bearer headers | Mock principal is created before token parsing | Use a request without mock users |
| Concluding `403` means invalid or expired token | `403` usually means insufficient permissions | Test `401` and `403` separately |
| Testing scoped JWTs without verifying the filter chain applies | Request might just hit a plain controller | Verify security config and a no-token `401` case |

Some applications use `@WebMvcTest` slices. In that setup, import the right security configuration and required beans. Pure `MockMvcBuilders.standaloneSetup(controller)` lacks the full filter chain by default, making it unsuitable for proving signature verification outcomes.

## 11. Comparing with Reactive `WebTestClient`

The `SPRING_SECURITY_TESTING` module also covers Reactive applications. The conceptual boundaries of mock JWTs are identical, though the APIs differ:

| Servlet (`MockMvc`) | Reactive (`WebTestClient`) | Goal |
| --- | --- | --- |
| `.with(jwt())` | `.mutateWith(mockJwt())` | Mock authentication for permission testing |
| `.header(HttpHeaders.AUTHORIZATION, "Bearer " + token)` | `.headers(h -> h.setBearerAuth(token))` | Send a real bearer token string |
| `JwtDecoder` | `ReactiveJwtDecoder` | Verify signatures and token validation |
| `SecurityMockMvcRequestPostProcessors` | `SecurityMockServerConfigurers` | Stack-specific test helpers |

Reactive authorization test example:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt().jwt(jwt -> jwt
            .subject("learner")
            .claim("scope", "reports:read")))
      .get()
      .uri("/api/reports")
      .exchange()
      .expectStatus().isOk();
~~~

This example does **not** prove tokens go through `ReactiveJwtDecoder`. To test signatures and expiration in WebFlux, enable `springSecurity()` on `WebTestClient` bound to the mock server, configure a real decoder, and send genuinely signed tokens via a Bearer header. WebFlux likewise needs valid-token and bad-signature/expired-token pairs.

## 12. Recommended Minimum Test Suite

Partition the test suite by what actually needs verification:

1. **Endpoint authorization:** fast and focused, using `jwt()` with varied scopes/roles; verify `200`/`403`.
2. **Resource Server integration:** using genuinely signed Bearer tokens; verify decoder, claim-to-authority conversion, and endpoints.
3. **Token security:** add bad signatures, wrong issuers, expired tokens, future `nbf`, and invalid audience/algorithm per configuration.
4. **Identity operations:** test key rotation, JWKs, revocation, and OAuth2/OIDC logout if your system includes those features.

A lean regression suite needs at minimum: mock JWT with permission (`200`), mock JWT missing permission (`403`), validly signed unexpired JWT (`200`), JWS signed with wrong key (`401`), expired JWT (`401`), and real JWT missing scope (`403`). Both test categories complement each other and catch different bugs.

When reading any JWT test, the key question is: **is the request pre-attached with a mock `Authentication`, or is it sending a bearer string for Spring Security to authenticate itself?** If it is the first case, the test cannot prove token signatures or expiration were checked, even when it returns `200 OK`.

## 13. References

- [Spring Security — Testing OAuth 2.0 Resource Server with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): using `jwt()` and mock JWTs.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): decoder, token verification, and scope mapping.
- [Spring Security — SecurityMockMvcRequestPostProcessors](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html): request post-processors, including `jwt()`.
- [Spring Security — JwtValidators](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/jwt/JwtValidators.html): standard JWT validators.
- [Spring Security — OAuth 2.0 Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()` with WebTestClient.
