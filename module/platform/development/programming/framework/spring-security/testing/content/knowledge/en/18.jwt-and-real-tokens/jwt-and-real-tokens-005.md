# Audience Validation According to the Application's Actual Configuration

## 1. Scenario: A Valid Signature Can Still Belong to a Token Meant for Another API

Suppose a system has two resource servers:

- **Orders API** accepts only access tokens targeting the audience `api://orders`.
- **Reports API** accepts only access tokens targeting the audience `api://reports`.

Both APIs trust the same authorization server, for example `https://issuer.example.test`. A token issued for Orders API has a valid signature, a matching `iss`, and is unexpired, yet that does not grant it permission to call Reports API. The `aud` (audience) claim specifies which resource the token is intended for. To protect Reports API, the application **must actually configure a validator that enforces the required audience** and test it with tokens flowing through that decoder.

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks. This lesson focuses on the boundary between mocked JWT tests and real access token tests: **`mockJwt()` or `jwt()` can set an `aud` claim, but by themselves they do not prove that the application's `JwtDecoder` checks `aud`.**

After this lesson, you should be able to:

1. Explain the meaning of `aud` and distinguish it from `iss`, `sub`, `scope`, `azp`, and the JWT signature.
2. Identify the validator that actually executes inside the `Authorization: Bearer ...` flow of a Spring Security Resource Server.
3. Configure `JwtDecoder`/`ReactiveJwtDecoder` to require a specific audience while retaining issuer and timestamp validation.
4. Use **real test-signed JWTs** via MockMvc or WebTestClient to prove that tokens with the right audience are accepted and tokens with a wrong or missing audience are rejected.
5. Interpret HTTP 401 and 403 accurately and avoid false conclusions from `@WithMockUser`, `jwt()`, or `mockJwt()`.

## 2. Interpreting `aud` Under the Resource Server Contract

Example of a JWT access token after decoding the payload (structural illustration only; not a signed token):

```json
{
  "iss": "https://issuer.example.test",
  "sub": "alice",
  "aud": ["api://reports"],
  "iat": 1735689000,
  "nbf": 1735689000,
  "exp": 1735692600,
  "scope": "reports.read"
}
```

| Claim or Property | Meaning | Why It Is Not Enough on Its Own |
| --- | --- | --- |
| Valid JWS signature | Token was signed with a key trusted by the decoder | One issuer can issue tokens for multiple resources |
| `iss` | Issuer identifier | The same issuer can issue tokens for both Orders and Reports |
| `aud` | One or more intended token recipients | Must match the audience accepted by the current API |
| `sub` | Subject identifier | A valid identity does not tell which API the token is meant for |
| `exp`/`nbf` | Expiration time and not-before timestamp | An unexpired token can still be intended for another service |
| `scope` or `scp` | Permissions granted per authorization server conventions | Having the expected scope with the wrong audience should still be rejected |
| `azp` or `client_id` | Authorized party/client, depending on token type and provider | Must not automatically substitute for `aud` |

Per the JWT specification, `aud` can be a single string or an array of strings; the application should use Spring Security's normalized API such as `Jwt#getAudience()`, rather than manually casting with `getClaimAsString("aud")`. A token whose `aud` contains multiple targets should be accepted only if **application policy allows it** and one of the values matches the required audience exactly.

For example, when Reports API requires `api://reports`:

| `aud` in Token | Decision of an Element-Matching `contains` Validator |
| --- | --- |
| `["api://reports"]` | Valid |
| `["api://orders", "api://reports"]` | Valid, if the application allows multi-audience tokens |
| `["api://orders"]` | Invalid |
| `[]` or missing `aud` | Invalid |
| `["api://reports-admin"]` | Invalid |
| `["API://REPORTS"]` | Invalid under exact case-sensitive matching |

**Warning:** Audience is not an authorization mechanism replacing scopes/authorities. Reports API must still verify `SCOPE_reports.read` (or an equivalent policy) **after** the token passes signature, issuer, timestamp, and audience validation.

### Verification Flow When Using a Real Bearer Token

```mermaid
flowchart TD
    A["GET /api/reports<br/>Authorization: Bearer JWT"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["JwtAuthenticationProvider"]
    C --> D["JwtDecoder parses and verifies JWS"]
    D --> E{"Signature and format valid?"}
    E -->|No| U["401 Unauthorized"]
    E -->|Yes| F["OAuth2TokenValidator: timestamp, issuer, audience..."]
    F --> G{"All validators succeed?"}
    G -->|No| U
    G -->|Yes| H["JwtAuthenticationToken and authorities"]
    H --> I{"Has endpoint permission?"}
    I -->|No| X["403 Forbidden"]
    I -->|Yes| Y["200 OK"]
```

The flow above depicts a common Servlet setup. In Reactive, the corresponding filter/provider classes differ, but the core principle holds: **the input is a real bearer token passing through the real decoder before reaching authorization**.

## 3. Never Assume Spring Security Enables Audience Validation Automatically

Spring Security Resource Server provides standard JWT verification mechanisms such as signature, timestamp, and issuer validation depending on how the decoder is initialized. **Do not assume that merely setting `issuer-uri` or building a `NimbusJwtDecoder` enables the audience checks required by your API.** Audience enforcement may come from framework/Boot configuration in a particular version, a custom validator, a custom decoder, or policy at another layer; determine **the configuration that is actually active at runtime**.

Specifically:

- `JwtValidators.createDefaultWithIssuer(issuer)` provides default JWT checks and issuer validation, **not a guarantee that your application's required audience was added**.
- When declaring a custom `@Bean JwtDecoder`, auto-configuration may back off; you must compose the required validators yourself.
- `JwtDecoder#setJwtValidator(...)` replaces the decoder's validator with the one passed in. If you pass only `AudienceValidator`, you risk dropping the default timestamp and issuer checks.
- `@WithMockUser`, `SecurityMockMvcRequestPostProcessors.jwt()`, and `SecurityMockServerConfigurers.mockJwt()` establish an Authentication for tests; they do not verify a JWS with the application's configured decoder.
- JWT/audience configuration properties vary across Spring Boot versions. If using properties instead of a bean, verify that the property is actually bound and applied by the decoder in the running version.

To make the guarantee "Reports API always rejects JWTs with the wrong audience," you need **an integration test sending a properly signed bearer token with the wrong `aud`** and asserting a 401 response. This test protects the configuration against future decoder refactors.

## 4. Servlet Configuration: Validating Audience Alongside Issuer and Timestamps

The example uses Spring Security 6.x, Spring Boot 3.x, and a JWT resource server on the Servlet stack. The configuration below illustrates a decoder reading the issuer's JWK Set, verifying signatures, and applying validators.

Typical dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Create a dedicated audience validator that also handles tokens missing the `aud` claim:

```java
import java.util.List;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class RequiredAudienceValidator
        implements OAuth2TokenValidator<Jwt> {

    private final String requiredAudience;

    public RequiredAudienceValidator(String requiredAudience) {
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        List<String> audiences = jwt.getAudience();
        if (audiences != null && audiences.contains(requiredAudience)) {
            return OAuth2TokenValidatorResult.success();
        }
        OAuth2Error error = new OAuth2Error(
            "invalid_token", "JWT audience is not accepted", null);
        return OAuth2TokenValidatorResult.failure(error);
    }
}
```

Checking `audiences != null` ensures a token missing the claim is rejected with `OAuth2TokenValidatorResult.failure(...)` instead of throwing a `NullPointerException` that might turn into an HTTP 500. Comparisons should match the exact registered audience string in the system, avoiding `contains` on **a single String**, `startsWith`, or fuzzy matching.

Attach the validator to the decoder used by HTTP security:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportsApiSecurity {
    static final String ISSUER = "https://issuer.example.test";
    static final String JWKS_URI =
        "https://issuer.example.test/.well-known/jwks.json";
    static final String REQUIRED_AUDIENCE = "api://reports";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(JWKS_URI).build();

        OAuth2TokenValidator<Jwt> defaultsAndIssuer =
            JwtValidators.createDefaultWithIssuer(ISSUER);
        OAuth2TokenValidator<Jwt> audience =
            new RequiredAudienceValidator(REQUIRED_AUDIENCE);

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                defaultsAndIssuer, audience));
        return decoder;
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

With this `JwtDecoder`, `NimbusJwtDecoder` verifies the JWS using keys from the JWK Set. `DelegatingOAuth2TokenValidator` requires **all validators** to succeed: default/issuer checks and the audience check. Scopes are converted into authorities according to the JWT Resource Server defaults. If the provider uses a different claim or custom scope conventions, configure `JwtAuthenticationConverter` accordingly; do not confuse authority failures with audience failures.

The example uses `https://issuer.example.test` for illustration, not a real token-issuing endpoint. In production, the issuer/JWK URI must match the trusted issuer; fetching JWKS may depend on networking and caching. When an API accepts multiple issuers or multiple audience groups, define a clear trust policy per issuer/decoder; never relax audience matching to accept arbitrary values.

## 5. Meaningful Test Pattern: Real Signed JWTs and Real HTTP Headers

To test audience validation, the test must generate a **real signed JWT**, send it into the application via `Authorization: Bearer <token>`, and have `JwtDecoder` verify it. You can use a locally mocked issuer/JWKS server or configure a test decoder with a test RSA key pair. The example below uses an RSA key pair in the test context, independent of any external network issuer.

This is a **minimal test fixture** to clearly show the mechanism. In a real application, you must run against the application's actual `SecurityFilterChain` and decoder bean (or inject the test key into the real configuration) so the results verify the production setup. If you replace the entire security configuration with a test fixture, the test only verifies the fixture.

### 5.1 Integration Test Using MockMvc

The test uses Spring Boot 3.x and Spring Security 6.x, assuming `RequiredAudienceValidator` from section 4 is importable in the test package. The imports below explicitly show the required types; your IDE can organize them as needed.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.List;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(classes = AudienceJwtIntegrationTest.TestApp.class)
@AutoConfigureMockMvc
class AudienceJwtIntegrationTest {
    private static final String ISSUER =
        "https://issuer.example.test";
    private static final String AUD = "api://reports";

    @Autowired MockMvc mvc;
    @Autowired JwtEncoder jwtEncoder;

    private String signedToken(
            String issuer, List<String> audiences,
            String scope, Instant expiresAt) {

        JwtClaimsSet.Builder claims = JwtClaimsSet.builder()
            .issuer(issuer)
            .subject("alice")
            .issuedAt(Instant.now().minusSeconds(30))
            .expiresAt(expiresAt)
            .claim("scope", scope);

        if (audiences != null) {
            claims.audience(audiences);
        }

        JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
            .keyId("test-rsa")
            .build();
        return jwtEncoder.encode(
            JwtEncoderParameters.from(header, claims.build()))
            .getTokenValue();
    }

    private String bearer(List<String> audience, String issuer,
                          String scope) {
        return "Bearer " + signedToken(
            issuer, audience, scope, Instant.now().plusSeconds(300));
    }

    @Test
    void matchingAudienceAndScopePass() throws Exception {
        mvc.perform(get("/api/reports").header(
                HttpHeaders.AUTHORIZATION,
                bearer(List.of(AUD), ISSUER, "reports.read")))
            .andExpect(status().isOk())
            .andExpect(content().string("reports ok"));
    }

    @Test
    void wrongAudienceIsRejectedEvenWithValidSignature() throws Exception {
        mvc.perform(get("/api/reports").header(
                HttpHeaders.AUTHORIZATION,
                bearer(List.of("api://orders"), ISSUER, "reports.read")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingAudienceIsRejected() throws Exception {
        mvc.perform(get("/api/reports").header(
                HttpHeaders.AUTHORIZATION,
                bearer(null, ISSUER, "reports.read")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void multipleAudiencesIncludingRequiredAudiencePass()
            throws Exception {
        mvc.perform(get("/api/reports").header(
                HttpHeaders.AUTHORIZATION,
                bearer(List.of("api://orders", AUD),
                       ISSUER, "reports.read")))
            .andExpect(status().isOk());
    }

    @Test
    void matchingAudienceWithoutRequiredScopeIsForbidden()
            throws Exception {
        mvc.perform(get("/api/reports").header(
                HttpHeaders.AUTHORIZATION,
                bearer(List.of(AUD), ISSUER, "orders.read")))
            .andExpect(status().isForbidden());
    }

    @Test
    void differentIssuerIsRejected() throws Exception {
        mvc.perform(get("/api/reports").header(
                HttpHeaders.AUTHORIZATION,
                bearer(List.of(AUD), "https://wrong-issuer.example.test",
                       "reports.read")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void expiredTokenIsRejected() throws Exception {
        String token = signedToken(
            ISSUER, List.of(AUD), "reports.read",
            Instant.now().minusSeconds(300));
        mvc.perform(get("/api/reports").header(
                HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void noBearerTokenIsRejected() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized());
    }

    // Fixture only illustrates the mechanism. Use the real security config
    // in integration tests protecting the production application.
    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(ReportProbe.class)
    static class TestApp {
        @Bean
        KeyPair testKeyPair() throws Exception {
            KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        }

        @Bean
        JwtEncoder testJwtEncoder(KeyPair keys) {
            RSAKey jwk = new RSAKey.Builder(
                    (RSAPublicKey) keys.getPublic())
                .privateKey((RSAPrivateKey) keys.getPrivate())
                .keyID("test-rsa")
                .build();
            return new NimbusJwtEncoder(
                new ImmutableJWKSet<>(new JWKSet(jwk)));
        }

        @Bean
        JwtDecoder jwtDecoder(KeyPair keys) {
            NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withPublicKey((RSAPublicKey) keys.getPublic())
                .build();
            decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    JwtValidators.createDefaultWithIssuer(ISSUER),
                    new RequiredAudienceValidator(AUD)));
            return decoder;
        }

        @Bean
        SecurityFilterChain security(HttpSecurity http)
                throws Exception {
            http.authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/reports")
                        .hasAuthority("SCOPE_reports.read")
                    .anyRequest().authenticated())
                .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()));
            return http.build();
        }
    }

    @RestController
    static class ReportProbe {
        @GetMapping("/api/reports")
        String reports() {
            return "reports ok";
        }
    }
}
```

These tests differ from mock JWTs in that **the token is signed with a test private key, verified with the public key in `NimbusJwtDecoder`, and sent via the bearer header**. The authentication chain executes through MockMvc's security filters. The decoder verifies the signature; the validators verify issuer, timestamps, and audience. Finally, authorization checks `SCOPE_reports.read`.

Interpreting the outcomes:

- **200**: the token was validly authenticated **and** has sufficient authority for the endpoint.
- **401**: missing bearer token, unverifiable token, or rejected by a JWT validator. Wrong/missing `aud` falls into this category.
- **403**: the token passed authentication but lacks access permission (e.g., `scope=orders.read` instead of `reports.read`).

Do not hardcode private keys or skip signature checks to save fixture setup effort. The key pair generated in the test stays inside the test context and should never be logged or placed in production environments. For systems using an asymmetric JWK Set, you can also serve a JWKS from a local mock HTTP server and keep the application's `NimbusJwtDecoder.withJwkSetUri(...)` untouched.

### 5.2 Moving from Fixture to Testing the Application's Real Configuration

A test protects production only if the system **actually uses** the decoder/validator exercised by the test. In a real project:

1. Use `@SpringBootTest` to load the application's real security configuration; if multiple `SecurityFilterChain` beans exist, send requests to the exact protected route.
2. Point the test environment's issuer/JWK Set at a controllable local endpoint, or inject the test key pair through configuration supported by the application.
3. Issue a JWT with a valid signature, valid issuer, and sufficient scope, but **wrong audience**, and call the real API through `MockMvc` with the `Authorization: Bearer` header.
4. Assert **401**. Then send a token changing only `aud` to the valid audience and assert the appropriate success response (typically **200**).
5. Remove any `@MockBean JwtDecoder` (or similar bean-replacement mechanism), `@WithMockUser`, `with(jwt())`, and `mockJwt()` from validator verification tests; those techniques serve different purposes.

When running tests over the network, you can use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a real HTTP client. MockMvc suffices to verify Spring Security filters and decoders in the Servlet context, while live HTTP tests also verify how servers/proxies forward the bearer header.

## 6. Why Can `jwt()` Let a Wrong-Audience Test Stay Green?

`spring-security-test` provides a very convenient helper:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

mockMvc.perform(get("/api/reports")
        .with(jwt()
            .jwt(builder -> builder.audience(
                List.of("api://orders")))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This can be a valid test for **the authorization decision after Authentication exists**, but calling it an audience validation test leads to the wrong conclusion. `jwt()` places a `JwtAuthenticationToken` directly into the request's security context; the decoder never receives a signed token to verify. The 200 result does not prove that a bearer token for `api://orders` would pass Reports API's validator.

Similarly:

| Helper or Call Style | What It Tests | Does It Verify the Decoder's Audience Validator? |
| --- | --- | --- |
| `@WithMockUser` | Permissions by username/roles in tests | **No**: no JWT involved |
| `MockMvc.with(jwt())` | Rules based on `JwtAuthenticationToken`/authorities | **No**: bypasses JWS decoding |
| `WebTestClient.mutateWith(mockJwt())` | WebFlux authorization with a mocked Authentication | **No**: bypasses reactive decoder |
| `@MockBean JwtDecoder` returning a canned `Jwt` | Token/authority conversion from a fake decoder | **No**: real validators do not run |
| `Authorization: Bearer <real signed JWS>` with real decoder | Signature, issuer, timestamps, audience, authority mapping, and HTTP protection | **Yes**, if the real decoder is wired into the active filter chain |

Therefore, you can use **both test layers** without mixing their goals: fast unit/authorization tests with `jwt()` to check permission rules, and integration tests with real signed bearer tokens to verify trust boundaries and decoder configuration.

## 7. Reactive/WebFlux: Same Policy, Different Test Path

If the application runs on WebFlux, use `SecurityWebFilterChain` and `ReactiveJwtDecoder`. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveReportsSecurity {
    private static final String ISSUER =
        "https://issuer.example.test";
    private static final String AUD = "api://reports";

    @Bean
    ReactiveJwtDecoder reactiveJwtDecoder() {
        NimbusReactiveJwtDecoder decoder =
            NimbusReactiveJwtDecoder.withJwkSetUri(
                "https://issuer.example.test/.well-known/jwks.json")
            .build();
        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                new RequiredAudienceValidator(AUD)));
        return decoder;
    }

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

`WebTestClient` can test WebFlux endpoints against the application context or a live server connection:

```java
String tokenForOtherApi = "..."; // JWT signed with the test issuer

webTestClient.get()
    .uri("/api/reports")
    .headers(headers ->
        headers.setBearerAuth(tokenForOtherApi))
    .exchange()
    .expectStatus().isUnauthorized();
```

For the test above to truly verify the audience validator, WebTestClient must connect to a handler and filter chain **with a real ReactiveJwtDecoder**; the token must be a valid JWS matching the test public key/JWK Set. The `"..."` placeholder in the snippet simply represents output from the fixture's real JWT-signing helper, not a literal string you can send as-is. You can use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and a server-bound `WebTestClient` to verify the full HTTP path.

Conversely, the snippet below is only for authorization unit tests:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;

webTestClient
    .mutateWith(mockJwt().jwt(jwt ->
        jwt.audience(List.of("api://orders"))))
    .get().uri("/api/reports")
    .exchange();
```

`mockJwt()` prepares the SecurityContext for the test itself; it **does not** verify `ReactiveJwtDecoder#setJwtValidator(...)`. Moreover, a test missing permissions could return 403 even if audience was never checked; always inspect the Authentication contents and authority rules when interpreting results.

## 8. Test Matrix Needed to Prevent Configuration Regressions

| Scenario | Signature / Issuer / Expiry | `aud` | Scope | Expected for Reports API |
| --- | --- | --- | --- | --- |
| Baseline valid | Valid | `api://reports` | `reports.read` | 200 |
| Another API's audience | Valid | `api://orders` | `reports.read` | 401 |
| Missing `aud` | Valid | Absent | `reports.read` | 401 |
| Empty audience | Valid | `[]` | `reports.read` | 401 |
| Near-match audience | Valid | `api://reports-admin` | `reports.read` | 401 |
| Multi-audience token | Valid | `[api://reports, api://orders]` | `reports.read` | 200 if policy permits multi-audience tokens |
| Valid audience, wrong issuer | Valid signature, wrong issuer | `api://reports` | `reports.read` | 401 |
| Valid audience, broken signature | Invalid signature | `api://reports` | `reports.read` | 401 |
| Valid audience, expired | `exp` past allowed clock skew | `api://reports` | `reports.read` | 401 |
| Valid audience, missing scope | Valid | `api://reports` | `orders.read` | 403 |
| Missing bearer header | No token | Absent | Absent | 401 |

Tie expected statuses to the **actual endpoint contract**: the table assumes Reports API is a Bearer-only resource server returning HTTP 401 for authentication errors and 403 for insufficient permissions. If the application has a custom entry point or access denied handler, tests must reflect that policy while still distinguishing authentication errors from authorization errors.

Cases with **wrong audience while everything else is valid** are the most important. If you construct a token that has both the wrong audience and a bad signature, a 401 test will stay green even after someone deletes the audience validator: the bad signature alone is enough to reject the token. Keep all other variables valid so each test proves the exact condition under scrutiny.

## 9. How to Determine Which Validator Actually Runs?

In an application with multiple security configurations, trace the request rather than only reading property names:

1. Identify the endpoint and the `SecurityFilterChain`/`SecurityWebFilterChain` that actually matches it.
2. Identify the decoder bean or inline decoder configured in the Resource Server DSL. For Servlet, inspect `JwtDecoder`; for Reactive, `ReactiveJwtDecoder`.
3. Identify the code configuring `OAuth2TokenValidator<Jwt>`, especially `setJwtValidator(...)`. Check whether it preserves default issuer/timestamp checks alongside the audience check.
4. Confirm where the required audience value comes from, which environment it applies to, and that it matches access tokens issued by the issuer.
5. Send a validly signed JWS with the wrong audience to the endpoint. Ensure the test does not use an Authentication-mocking helper or mock decoder.
6. Separate authentication tests (401) from authorization tests (403); avoid "fixing" a test by granting extra scopes to a wrong-audience token.

If an application simply instantiates `NimbusJwtDecoder.withJwkSetUri(...)` and wires up Resource Server **without any audience validator**, a token for another audience will still authenticate if its signature and other claims are valid; it could only be stopped incidentally by some secondary rule. When designing a specific audience requirement, that is where you add the validator and lock down the behavior with an integration test.

### Key Test Parameters

- **Token with valid issuer** but wrong audience: isolates the audience check.
- **Valid signature** using the test private key matching the decoder's trusted public key: avoids 401 from signature failure.
- **Unexpired** with valid `nbf`: avoids 401 from timestamp failure.
- **Sufficient scope**: prevents 403 from masking authentication checks or skewing expectations.
- **No mocked decoder/SecurityContext**: ensures real filters and validators run.
- **Correct route/chain**: applications with multiple filter chains make it easy to test the wrong endpoint.
- **No dependency on public Internet JWKS** in repeatable tests: use test keys or a local JWKS mock to avoid flaky tests.

## 10. Common Pitfalls and Remedies

### "I added `aud` to `jwt()`, yet wrong-audience tokens are still accepted"

`jwt()` essentially mocks Authentication; it does not call `JwtDecoder`. Generate a real signed bearer token, send the header to an endpoint routed through Resource Server, and test the validator. Keep `jwt()` separate for testing scope/role rules.

### "I configured `issuer-uri`, so audience must already be checked"

Issuer and audience are two separate constraints. Verify the active validator, the properties for your exact Boot version, and the decoder bean in use. Never infer audience validation from a valid signature or valid issuer.

### "After adding an audience validator, expired tokens are being accepted"

You likely called `setJwtValidator(new RequiredAudienceValidator(...))` and replaced the default validator suite. Combine `JwtValidators.createDefaultWithIssuer(...)` or an equivalent validator with the audience validator using `DelegatingOAuth2TokenValidator`.

### "A token missing `aud` causes HTTP 500"

Never write `jwt.getAudience().contains(expected)` when the list might be `null`. The validator must return `OAuth2TokenValidatorResult.failure(...)` for missing or invalid claims; a missing-`aud` test is an essential regression test.

### "A near-match audience slips through"

Avoid `audience.startsWith("api://reports")` or `audience.contains("reports")` on strings; those can accept a token for `api://reports-admin`. Match the **full element** of the audience set against the configured string.

### "A token with the right audience returns 403"

A valid audience only gets the token past the authentication layer. Check `scope`/`scp`, `JwtAuthenticationConverter`, `SCOPE_...` mappings, and authorization rules. A missing scope is an access-permission error, not proof that the audience validator failed.

### "An OIDC client token has `aud` equal to the client ID"

That is usually an **ID token**, meant to convey authentication results to the client, not automatically an access token authorized to call an API. The Resource Server must verify the right token type, issuer, **API** audience, and provider-specific constraints. Never treat `aud=client_id` as an API acceptance standard unless your resource server contract specifies it.

### "One shared validator accepts multiple APIs"

Do this only when there is an explicit policy: for instance, a gateway designed to front multiple resources where each endpoint still enforces scopes/roles properly. Avoid a global "any audience in the organization" configuration that accidentally opens cross-API access. Multiple `SecurityFilterChain` beans may need separate decoders/validators per URL region.

### "My mocked JWT has the exact same claims—why does it behave differently from a real token?"

Claims alone do not determine authentication outcomes: signature, key ID, JWS algorithm, issuer, clock skew, decoder wiring, and authority mapping all affect the result. Tests must state clearly which layer they verify. Never infer decoder behavior from mock results.

## 11. Hands-On Exercises

**Exercise 1 — Prove a missing audience validator.** Stand up a test resource server with only the default/issuer validator. Issue two tokens signed with the same key and same issuer: token A has `aud=api://reports`, token B has `aud=api://orders`; both carry scope `reports.read`. Send the bearer tokens directly and observe the behavior before adding the audience validator. Use only in a test environment.

**Exercise 2 — Lock down the configuration with integration tests.** Add `RequiredAudienceValidator("api://reports")` alongside the default validators, asserting token A is allowed and token B returns 401. Add tests for missing `aud` and `aud=["api://orders", "api://reports"]` to establish your multi-audience policy.

**Exercise 3 — Distinguish 401 and 403.** Create a token with the right audience and wrong scope; prove authentication succeeds while the endpoint returns 403. Write a `MockMvc.with(jwt())` test for the authority rule and explain why it cannot replace Exercise 2's test.

**Exercise 4 — Test the real application configuration.** Migrate the integration test from the `TestApp` fixture to the application's real security configuration and a local test issuer/JWKS. If the system uses Servlet, use `MockMvc`; if WebFlux, use `WebTestClient` with real bearer tokens.

**Exercise 5 — Guard against configuration regressions.** Deliberately remove `RequiredAudienceValidator` from the test environment's decoder and re-run the wrong-audience test. The test must fail in a way that shows audience is no longer checked. Restore the validator and verify the suite passes.

Success criteria: you can pinpoint **the exact configuration and validator in effect**, generate at least one real signed JWS with a wrong audience and otherwise valid claims, receive 401 from the resource server, and also have a 200 case with the right audience and a 403 case for missing permissions. This enforces the proper boundary between "which API the token is authenticated for" and "what the token is permitted to do."

## 12. References

- [RFC 7519 — JSON Web Token (JWT), `4.1.3 Audience Claim](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.3): `aud` semantics and string/array representation.
- [Spring Security — OAuth 2.0 Resource Server JWT (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): decoders, JWT verification, and custom validators.
- [Spring Security — OAuth 2.0 Resource Server JWT (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): `ReactiveJwtDecoder` and WebFlux configuration.
- [Spring Security — MockMvc OAuth 2.0 Resource Server Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): scope of `jwt()` in tests.
- [Spring Security — WebTestClient OAuth 2.0 Tests](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): scope of `mockJwt()` in reactive tests.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and resource server validation.
