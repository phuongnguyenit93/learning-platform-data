# Valid and Mismatched Issuers

In a Spring Security application using JWTs as bearer tokens, the Resource Server needs to know **who is allowed to issue tokens**. The `iss` (*issuer*) claim inside a JWT identifies the issuing party; a token with a valid signature that declares an issuer different from the trusted source must still be rejected. This check is independent of being able to parse the JWT or verify its signature.

This lesson belongs to the **JWT and Real Tokens** chapter of **SPRING_SECURITY_TESTING**. The goal is to verify authentication, authorization, and HTTP protection using **spring-security-test**, specifically distinguishing tests that attach a mocked `JwtAuthenticationToken` from tests that send a **signed JWT** through the real HTTP processing flow. The main examples use Spring Security Resource Server on **Servlet** with **MockMvc**; the end of the lesson connects to **WebTestClient** for Reactive and OAuth2/OIDC providers.

## 1. What Is an Issuer and Where Is It Checked?

A typical JWT has three parts:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Example payload (decoded for readability):

```json
{
  "iss": "https://identity.example.test/realms/training",
  "sub": "alice",
  "aud": ["spring-security-testing-api"],
  "iat": 1764028800,
  "exp": 1764032400
}
```

- **`iss`**: identity of the issuing party. With OIDC, this usually matches the exact `issuer` value in the provider's discovery document. It is a URL-style identifier, **not an arbitrary address that the API accepts**.
- **`sub`**: subject of the token, such as the user `alice`. `sub` is not a substitute for `iss`.
- **`aud`**: intended recipient of the token. A token from a trusted issuer may still not be meant for the current API if the audience is wrong.
- **`iat`, `exp`, `nbf`**: timing metadata. Tokens that are expired or not yet valid must be handled according to the authentication policy.
- **Signature**: verifies that the token has not been tampered with and was signed by a key trusted by the decoder.

Decoding the payload with Base64URL is merely **data decoding**—it does not verify the signature, issuer, expiration, or audience. An attacker could easily write `"iss": "https://identity.example.test/realms/training"`. The API may trust that value **only after** the token has passed cryptographic verification and the claim validators.

Suppose the API trusts a single issuer:

```text
EXPECTED_ISSUER = https://identity.example.test/realms/training
```

| Token | Valid Signature? | `iss` | Expected Result |
| --- | --- | --- | --- |
| A | Yes | `https://identity.example.test/realms/training` | Passes the issuer check; still must pass remaining checks |
| B | Yes | `https://identity.example.test/realms/other` | **401 Unauthorized** due to issuer mismatch |
| C | Yes | Missing `iss` | **401 Unauthorized** when an issuer-requiring validator is enabled |
| D | No | Correct issuer | **401 Unauthorized** due to invalid signature; a valid issuer cannot save the token |
| E | Yes | Correct issuer but expired | **401 Unauthorized** due to invalid validity window |

In the experiments below, JWT A and JWT B are signed with the **same test key**, share the same `sub`, and are both unexpired. We vary only `iss` to isolate the rejection reason: **mismatched issuer**.

## 2. Spring Security Resource Server Validation Flow

With Servlet and `oauth2ResourceServer().jwt()`, a typical request is processed as follows:

```mermaid
flowchart TD
    A["GET /api/me with Authorization: Bearer ..."] --> B["BearerTokenAuthenticationFilter"]
    B --> C["JwtAuthenticationProvider / JwtDecoder"]
    C --> D{"Signature, algorithm, and timestamps valid?"}
    D -- "No" --> E["401 Unauthorized"]
    D -- "Yes" --> F{"Does iss match trusted issuer?"}
    F -- "No" --> E
    F -- "Yes" --> G["Create JwtAuthenticationToken"]
    G --> H{"Has required endpoint permissions?"}
    H -- "No" --> I["403 Forbidden"]
    H -- "Yes" --> J["Controller: 200 OK"]
```

The diagram is a conceptual model. In the actual implementation, `JwtDecoder` verifies the signature while `OAuth2TokenValidator<Jwt>` enforces claim constraints; steps may execute in a different internal order. Distinguish the two key outcomes:

- **401**: the request lacks an accepted token for authentication, e.g., invalid signature or wrong `iss`.
- **403**: the request is authenticated, but lacks sufficient permissions under the endpoint's authorization rules, such as a missing role or scope.

Do not use a test returning 403 for a missing scope to conclude that the issuer was rejected; issuer validation tests must target the **authentication** phase.

### Common Application Configuration

Spring Boot Resource Server can receive the issuer via configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/training
```

When Boot auto-configures `JwtDecoder` from `issuer-uri`, Spring Security uses the provider's metadata to locate verification keys and validate the corresponding issuer. Depending on the setup, fetching metadata or JWKS may require connecting to the Identity Provider. **Do not** depend on a real Identity Provider to test issuer validation logic: later in this lesson we supply a test `JwtDecoder` with an in-memory RSA key and `JwtValidators.createDefaultWithIssuer(...)`.

If the application only sets `jwk-set-uri` or provides its own `JwtDecoder`, explicitly check **whether an issuer validator is configured**. Knowing the public key to verify a signature does not automatically ensure that only approved issuers are accepted under product policy.

## 3. Setting Up an Endpoint Requiring a Bearer Token (Servlet)

The example uses a Spring Boot Servlet project with starter dependencies:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Create a `SecurityFilterChain` that requires JWT authentication for `/api/me` and a controller that returns the subject of the accepted token:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/me").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(resourceServer ->
                resourceServer.jwt(Customizer.withDefaults()))
            .build();
    }
}

@RestController
class MeController {

    @GetMapping("/api/me")
    String me(@AuthenticationPrincipal Jwt jwt) {
        return jwt.getSubject();
    }
}
```

Key point: the controller runs only after the filter and `JwtDecoder` have accepted the token. In integration tests, we send the HTTP header `Authorization: Bearer <token>` to exercise **this real execution path**.

## 4. Generating a Real Signed JWT Without Calling an Identity Provider

In the test, we generate a 2048-bit RSA key pair ourselves. The **private** key signs the JWT, and the **public** key lets `NimbusJwtDecoder` verify the signature. Both live inside the test suite; these are disposable keys, **not** for production environments.

A default `JwtDecoder` created from a public key must have an issuer validator attached to fulfill this lesson's goal. The following configuration uses:

- `NimbusJwtEncoder` to sign tokens with RSA `RS256`;
- `NimbusJwtDecoder.withPublicKey(...)` to verify the signature;
- `JwtValidators.createDefaultWithIssuer(TRUSTED_ISSUER)` to check the issuer and default constraints such as timestamps;
- `@TestConfiguration` to provide test beans that run offline with no network dependencies.

```java
// Place in the same test package as the application; this configuration class is imported via @Import in section 5.
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.KeyUse;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.JWKSource;
import com.nimbusds.jose.proc.SecurityContext;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration(proxyBeanMethods = false)
class LocalJwtTestConfig {

    static final String TRUSTED_ISSUER =
        "https://identity.example.test/realms/training";

    @Bean
    RSAKey localRsaKey() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        KeyPair pair = generator.generateKeyPair();

        return new RSAKey.Builder((RSAPublicKey) pair.getPublic())
            .privateKey((RSAPrivateKey) pair.getPrivate())
            .algorithm(JWSAlgorithm.RS256)
            .keyUse(KeyUse.SIGNATURE)
            .keyID("local-test-key")
            .build();
    }

    @Bean
    JwtEncoder jwtEncoder(RSAKey key) {
        JWKSource<SecurityContext> source =
            (selector, context) -> selector.select(new JWKSet(key));
        return new NimbusJwtEncoder(source);
    }

    @Bean
    JwtDecoder jwtDecoder(RSAKey key) throws Exception {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withPublicKey(key.toRSAPublicKey())
            .build();

        // This line is the exact issuer rule that the tests will verify.
        decoder.setJwtValidator(
            JwtValidators.createDefaultWithIssuer(TRUSTED_ISSUER));

        return decoder;
    }
}
```

Because the test configuration provides its own `JwtDecoder` bean, it explicitly controls issuer verification and does not need to call discovery or JWKS endpoints over the network. It is used **instead of** the auto-configured `issuer-uri` decoder in the test context; if your production app uses a complex custom decoder, test that actual decoder with an appropriate test configuration.

## 5. Testing Valid and Mismatched Issuers with MockMvc

The test cases share the same RSA key. The `signedToken(...)` helper provides independent control over `iss`, `iat`, and `exp`. Changing only the issuer causes the same filter chain to accept token A and reject token B.

```java
import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Import(LocalJwtTestConfig.class)
class JwtIssuerIntegrationTests {

    private static final String TRUSTED_ISSUER =
        LocalJwtTestConfig.TRUSTED_ISSUER;

    private static final String OTHER_ISSUER =
        "https://identity.example.test/realms/other";

    @Autowired
    MockMvc mvc;

    @Autowired
    JwtEncoder encoder;

    @Test
    void validIssuerAndSignatureAreAccepted() throws Exception {
        Instant now = Instant.now();

        String token = signedToken(
            TRUSTED_ISSUER, now, now.plusSeconds(600));

        mvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void mismatchedIssuerIsRejectedEvenWithValidSignature()
            throws Exception {
        Instant now = Instant.now();

        String token = signedToken(
            OTHER_ISSUER, now, now.plusSeconds(600));

        mvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingIssuerIsRejectedWhenIssuerValidationIsRequired()
            throws Exception {
        Instant now = Instant.now();

        String token = signedToken(
            null, now, now.plusSeconds(600));

        mvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void expiredTokenIsRejectedEvenWithTrustedIssuer()
            throws Exception {
        Instant now = Instant.now();

        String token = signedToken(
            TRUSTED_ISSUER,
            now.minusSeconds(3600),
            now.minusSeconds(120));

        mvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void mockJwtDoesNotProveRealIssuerValidation() throws Exception {
        mvc.perform(get("/api/me")
                .with(jwt().jwt(builder -> builder
                    .subject("alice")
                    .claim("iss", OTHER_ISSUER))))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    private String signedToken(String issuer, Instant issuedAt,
                               Instant expiresAt) {
        JwtClaimsSet.Builder claims = JwtClaimsSet.builder()
            .subject("alice")
            .issuedAt(issuedAt)
            .expiresAt(expiresAt);

        if (issuer != null) {
            claims.issuer(issuer);
        }

        JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
            .keyId("local-test-key")
            .build();

        return encoder.encode(
            JwtEncoderParameters.from(header, claims.build()))
            .getTokenValue();
    }
}
```

### Reading Results Without Confusion

| Test | Request Characteristics | Result | Accurate Statement |
| --- | --- | --- | --- |
| `validIssuerAndSignatureAreAccepted` | Signed Bearer JWT, matching issuer, unexpired | **200** | Passed authentication checks for this token |
| `mismatchedIssuerIsRejectedEvenWithValidSignature` | Bearer JWT with same key, different issuer | **401** | Wrong issuer rejected in the real authentication flow |
| `missingIssuerIsRejectedWhenIssuerValidationIsRequired` | Validly signed JWT without `iss` | **401** | Validator requires a trusted issuer |
| `expiredTokenIsRejectedEvenWithTrustedIssuer` | Matching issuer, but `exp` in the past | **401** | A matching issuer alone is not enough for token acceptance |
| `mockJwtDoesNotProveRealIssuerValidation` | No real signed JWT sent; mocked Jwt attached with wrong issuer | **200** | Authentication was mocked; the decoder was not tested |

The last test **deliberately accepts a wrong issuer** in the mocked flow. It illustrates the limitation of `SecurityMockMvcRequestPostProcessors.jwt()`: the helper places a `JwtAuthenticationToken` into the test context without going through real JWT verification in `JwtDecoder`. Therefore, the 200 response from this test is **not an issuer bug in the decoder**.

In a real test suite, keep two kinds of tests with distinct responsibilities:

1. **Mocked authorization tests:** use `jwt()`, `@WithMockUser`, or `@WithSecurityContext` to quickly verify role/scope access rules; intentionally skip signature/issuer decoding.
2. **Real token tests:** send a Bearer JWT string in the header, exercising SecurityFilterChain and the real decoder with validators; always include matching issuer, mismatched issuer, and necessary token condition cases.

When testing 401 responses, you can also assert `WWW-Authenticate: Bearer` and the `invalid_token` error code depending on your error handler and application HTTP contract. However, do not couple tests to the entire internal error message string when all you need to verify is that the request is rejected.

## 6. Common Configuration Mistakes That Mislead Tests

### Building JWTs Only with a Mock Post-Processor

```java
mvc.perform(get("/api/me")
        .with(jwt().jwt(builder ->
            builder.claim("iss", "https://identity.example.test/realms/other"))))
    .andExpect(status().isOk());
```

This statement is suitable for simulating an already-authenticated user. It **does not pass a signed Bearer JWT to JwtDecoder**. If all of your issuer tests rely solely on `jwt()` or `@WithMockUser`, you have no evidence that the real application rejects tokens with a wrong `iss`.

### Setting Only the Verification Key and Forgetting the Issuer Validator

```java
NimbusJwtDecoder decoder =
    NimbusJwtDecoder.withPublicKey(publicKey).build();
```

The decoder can verify the signature and timestamps; however, if the application requires a single trusted issuer, you must configure the issuer validator explicitly, for example:

```java
decoder.setJwtValidator(
    JwtValidators.createDefaultWithIssuer(TRUSTED_ISSUER));
```

In a test suite verifying issuer enforcement, **omitting this line can allow tokens from another issuer to be accepted**, depending on the decoder configuration and attached validators.

### Testing Issuer with a Token That Has Too Many Errors at Once

If a JWT has both a bad signature **and** a wrong issuer, an HTTP 401 does not tell you which condition failed. To prove issuer comparison, keep the signing key, algorithm, validity window, endpoint, subject, and scopes identical; change only `iss`. Likewise, using an expired token also tests expiry and clouds conclusions about the issuer check.

### "Close Enough" Issuer Comparisons

```text
https://identity.example.test/realms/training
https://identity.example.test/realms/training/
https://identity.example.test/realms/other
```

These three values are three distinct issuer strings. `JwtIssuerValidator` compares `iss` against the configured issuer; never assume a trailing `/`, a different tenant, or a similar domain is equivalent. Obtain the canonical issuer from your identity provider and ensure the configuration matches issued tokens verbatim.

### Confusing Issuer with Audience or Permissions

Issuer answers "who issued the token?", audience answers "which API is this token meant for?", and scopes/authorities govern "what can this token do?". A token with a valid issuer still needs an **audience validator** when the API must restrict audience, alongside expiration checks, signature verification, and authorization rules. Never assume every decoder automatically checks audience per application needs; configure it explicitly if required by security policy.

## 7. OIDC, Multiple Issuers, and Reactive

### OAuth2/OIDC

If the system uses OpenID Connect, the `issuer` value in the Provider's metadata is the source of truth for Resource Server configuration. In multi-tenant architectures, multiple valid issuers may exist, but that list must be **pre-trusted and explicitly managed**. Never construct a decoder dynamically from whatever `iss` string a client sends and blindly trust the token. Each issuer requires its own key set and corresponding claim policies.

An account with `sub: alice` at issuer A is not guaranteed to be the same identity as `sub: alice` at issuer B. In multi-issuer systems, combining `iss` and `sub` is often necessary to identify a principal globally.

### Reactive and WebTestClient

With Spring WebFlux, the Resource Server uses `SecurityWebFilterChain` and `ReactiveJwtDecoder`; HTTP tests use `WebTestClient`. The testing mindset is identical:

```java
// Illustration assuming the client is already configured for a WebFlux application.
webTestClient.get()
    .uri("/api/me")
    .headers(headers ->
        headers.setBearerAuth(realSignedJwtWithWrongIssuer))
    .exchange()
    .expectStatus().isUnauthorized();
```

`SecurityMockServerConfigurers.mockJwt()` in spring-security-test is useful for testing WebFlux authorization, but it also mocks authentication. To prove issuer validation, route a real bearer token through `ReactiveJwtDecoder` configured with the matching issuer validator.

## 8. Hands-On Exercises

1. Run `validIssuerAndSignatureAreAccepted` and `mismatchedIssuerIsRejectedEvenWithValidSignature`. Explain why the results are 200 and 401 respectively even though both JWT signatures are valid.
2. Remove `decoder.setJwtValidator(JwtValidators.createDefaultWithIssuer(...))` in the test configuration, re-run the mismatched-issuer test, and record what changes. Restore the validator afterward.
3. Keep the issuer valid but set `exp` in the past. Explain why the test must still return 401 and why that result cannot be used as evidence that a wrong issuer was rejected.
4. Use `jwt()` with a wrong `iss` and compare it against a real bearer token with the same claims. Pinpoint where their request paths diverge.
5. Add an audience requirement for `spring-security-testing-api`: create a custom audience validator and a wrong-`aud` test case. Verify that a valid issuer does not automatically make the audience valid.
6. Add an endpoint requiring the `SCOPE_profile:read` authority. Compare an authenticated token lacking the scope (typically 403) against a token with a mismatched issuer (401).

## 9. Key Takeaways

- **A valid `iss` is a necessary condition, not a sufficient one.** The API must also verify the signature, algorithm, timestamps, audience, and policy-required permissions.
- **Mismatched issuers must be tested in the real bearer token flow.** Signing JWTs with the same key while varying only `iss` yields clear, unambiguous tests.
- **`jwt()` and `@WithMockUser` are for mocking Authentication.** They test authorization very well, but they do not prove that the decoder verifies signatures and issuers.
- **Validator configuration must be explicit when building decoders manually.** `JwtValidators.createDefaultWithIssuer(...)` is the direct tool for enforcing a trusted issuer.
- **HTTP results must be interpreted in context.** `401` signals an unaccepted token; `403` is for an already-authenticated principal lacking permissions in standard configurations.

When writing tests for **SPRING_SECURITY_TESTING**, the key question is: **"Was the JWT accepted because it passed every real token check, or merely because the test pre-installed a principal?"** Only by distinguishing those two scenarios can you catch configurations that accept the wrong issuer before deployment.
