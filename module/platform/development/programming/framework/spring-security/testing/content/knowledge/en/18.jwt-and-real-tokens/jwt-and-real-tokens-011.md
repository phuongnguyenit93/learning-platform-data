# Keeping the Real Authorities Converter and Validators in Integration Tests

A Spring Security test can pass even when the real application's JWT configuration is broken. For example, a `MockMvc` request using `.with(jwt().authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))` receives `200 OK`, yet that only proves the endpoint accepts an `Authentication` **that was already pre-populated with that authority**. It does not prove that the application verified the JWT signature, issuer, audience, or expiration, or that it converted the `scope` claim into authorities properly.

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC identities, and permitted/denied cases. This lesson dives into a core principle when testing **real access tokens**: **keep the production decoder, validators, and authorities converter intact**; replace only the public-key/JWKS source with a test-controlled source.

## 1. The Security Pipeline That Needs Verification

For a Spring Security OAuth2 Resource Server (Servlet), a request carrying a JWT typically flows through this chain:

```mermaid
flowchart LR
    A["Authorization: Bearer JWT"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["JwtAuthenticationProvider"]
    C --> D["JwtDecoder"]
    D --> E["Signature + issuer + exp/nbf + audience"]
    E -->|Valid| F["JwtAuthenticationConverter"]
    F --> G["JwtAuthenticationToken + authorities"]
    G --> H["AuthorizationFilter or Method Security"]
    H -->|Authorized| I["Controller / Service"]
    E -->|Invalid| J["401"]
    H -->|Insufficient permission| K["403"]
```

A request can also be blocked earlier by another filter such as CSRF before reaching authorization; the diagram illustrates the JWT path when the request is valid at the remaining layers.

Different test layers answer independent questions:

| Layer | What Must Be Verified | Example Bugs to Catch |
|---|---|---|
| `JwtDecoder` | Signature, JWT structure, public key, and approved algorithm | Accepting a token signed by another key |
| `OAuth2TokenValidator<Jwt>` | `iss`, `aud`, `exp`, `nbf`, token type/tenant per policy | Accepting an expired access token or one meant for another API |
| `JwtAuthenticationConverter` | Which claim becomes principal; how scopes and roles map to authorities | `scope=reports.read` failing to produce `SCOPE_reports.read` |
| HTTP/method authorization | Which authority/role the endpoint policy requires | `REPORT_VIEWER` gaining access to an admin page |
| Service/data | When denied, does data remain intact and unleaked? | Returning `403` after already writing to the DB |

**You cannot conclude a JWT was authenticated merely because `SecurityContext` holds an `Authentication`.** Test helpers can construct an `Authentication` directly without passing through the decoder.

### 1.1. Comparing Common Techniques

| Test Setup | Real Decoder? | Real JWT Validators? | Real Authorities Converter? | Appropriate Goal |
|---|---|---|---|---|
| `@WithMockUser` | No | No | No | Testing authorization with a mocked user/roles |
| `.with(user("alice"))` | No | No | No | Testing endpoints inside a mocked security context |
| `.with(jwt())` | No | No | Typically no; builds `JwtAuthenticationToken` directly | Testing permissions from test-constructed claims/authorities |
| `.with(jwt().authorities(...))` | No | No | No; authorities are pre-set by the test | Testing matchers with pre-supplied authorities |
| Bearer header with `JwtDecoder` mocked to return a `Jwt` | No real signature/validator verification | No, unless the mock manually calls validators | Possibly | Testing part of filter/converter wiring |
| Bearer header **signed JWT**, real decoder/validators/converter | Yes | Yes | Yes | **Real-token integration testing** |

The following example **does not** verify the application's scope converter:

```java
mockMvc.perform(get("/api/reports/read")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

Even if the production converter were misconfigured with `scopes.setAuthorityPrefix("")`, the test would still pass because the test injects the expected outcome itself. When the goal is testing the converter, send the **raw claim** inside a real signed JWT string via the Bearer header and assert the resulting authorities.

## 2. The Allowed Mocking Boundary

You do not need to call a production identity provider for every integration test. You only need to swap the public-key source with a controllable test server while keeping the JWT processing pipeline unaltered.

| Component | Production | Integration Test |
|---|---|---|
| `SecurityFilterChain` | Application config | **Keep unchanged** |
| `JwtDecoder` / `NimbusJwtDecoder` | Application config | **Keep unchanged** |
| Validators: issuer, audience, timestamp, custom | Application config | **Keep unchanged** (expected values set for test environment) |
| Scope/role/principal converter | Production bean | **Keep unchanged** |
| JWKS | Identity provider server | Loopback HTTP server serving test public keys |
| Private key | Held only by IdP | Private key generated inside test suite to sign tokens |
| Token | Token issued by IdP | Self-minted JWT matching contract structure/claims |
| Controller/service | Application source code | **Keep unchanged** |

Keeping **the mechanisms** identical matters more than trying to reuse production URLs, issuers, or keys. Tests should provide their own test keys and test issuer/audience via environment config while executing the exact same decoder algorithm and validator composition.

In the example below, a reporting API requires:

- `GET /api/reports/read`: authority `SCOPE_reports.read`.
- `GET /api/reports/admin`: authority `ROLE_REPORT_ADMIN`.
- Token has `iss=https://id.example.invalid/issuer`, `aud=reports-api`.
- Scopes reside in the `scope` claim; roles reside in `realm_access.roles`.
- RSA SHA-256 (`RS256`) signature with public keys fetched from JWKS.

These claims form an **illustrative contract**; real implementations must match the claims and rules of your actual identity provider. In particular, an OIDC ID token is not automatically a valid OAuth2 access token for calling an API merely because it also carries a JWT signature.

## 3. Production Configuration: Real Decoder and Validators

The example aligns with Spring Boot 3.x / Spring Security 6.x, Java 17+. Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'

    // Local JWKS HTTP server; do not mock JwtDecoder.
    testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Use your Spring Boot release's dependency management rather than arbitrarily mixing incompatible Spring Security versions.

Illustrative `application.yml`:

```yaml
app:
  jwt:
    issuer: https://id.example.invalid/issuer
    audience: reports-api
    jwk-set-uri: https://id.example.invalid/issuer/keys
```

Place the following beans in a `@Configuration(proxyBeanMethods = false)` class (for example `JwtSecurityConfig`):

```java
@Bean
JwtDecoder jwtDecoder(
        @Value("${app.jwt.issuer}") String issuer,
        @Value("${app.jwt.audience}") String audience,
        @Value("${app.jwt.jwk-set-uri}") String jwkSetUri) {

    NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(jwkSetUri)
                    .jwsAlgorithm(SignatureAlgorithm.RS256)
                    .build();

    // Keep the default validators (including timestamp checks)
    // and add the expected issuer.
    OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
        if (jwt.getAudience() != null
                && jwt.getAudience().contains(audience)) {
            return OAuth2TokenValidatorResult.success();
        }

        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                        "invalid_token",
                        "JWT is not intended for reports-api",
                        null));
    };

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                    issuerAndTime, audienceValidator));

    return decoder;
}
```

Key imports:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
```

Several choices here are worth noting:

1. `NimbusJwtDecoder.withJwkSetUri` fetches public keys from JWKS to verify signatures; tests must supply **signed** tokens rather than passing pre-built `Jwt` objects into the filter.
2. `.jwsAlgorithm(SignatureAlgorithm.RS256)` explicitly pins the trusted signature algorithm rather than reading `alg` from the token header and accepting arbitrary values.
3. `JwtValidators.createDefaultWithIssuer(issuer)` combines default validators (especially `exp` and `nbf`) with issuer validation. Do not drop it when adding the audience validator.
4. Audience must contain **the identifier of the receiving API**; a valid signature alone is not enough to accept a token meant for another API.
5. Expired/not-yet-valid tests should place timestamps well outside clock skew margins, as the timestamp validator may tolerate small clock drift.

**Classic bug:** replacing `DelegatingOAuth2TokenValidator<>(issuerAndTime, audienceValidator)` with a validator that checks only `aud`. That risks dropping issuer/time checks, and tests with validly signed JWTs will not catch it unless dedicated negative cases exist for `iss`, `exp`, and `nbf`.

## 4. Production Configuration: Real Authorities Converter

A JWT with claims:

```json
{
  "iss": "https://id.example.invalid/issuer",
  "aud": ["reports-api"],
  "sub": "alice",
  "scope": "reports.read reports.export",
  "realm_access": {
    "roles": ["REPORT_ADMIN"]
  }
}
```

If the API authorizes via `hasAuthority("SCOPE_reports.read")` and `hasRole("REPORT_ADMIN")`, the converter must produce these authorities:

```text
SCOPE_reports.read
SCOPE_reports.export
ROLE_REPORT_ADMIN
```

Declare **a single converter bean shared** across environments:

```java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter scopeConverter =
            new JwtGrantedAuthoritiesConverter();

    scopeConverter.setAuthoritiesClaimName("scope");
    scopeConverter.setAuthorityPrefix("SCOPE_");

    JwtAuthenticationConverter converter =
            new JwtAuthenticationConverter();

    converter.setPrincipalClaimName("sub");

    converter.setJwtGrantedAuthoritiesConverter(jwt -> {
        Set<GrantedAuthority> result =
                new LinkedHashSet<>(scopeConverter.convert(jwt));

        Map<String, Object> realm =
                jwt.getClaimAsMap("realm_access");

        Object rawRoles = realm == null
                ? null : realm.get("roles");

        if (rawRoles instanceof Collection<?> roles) {
            for (Object item : roles) {
                if (item instanceof String role && !role.isBlank()) {
                    result.add(new SimpleGrantedAuthority(
                            "ROLE_" + role));
                }
            }
        }

        return result;
    });

    return converter;
}
```

Additional imports:

```java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
```

Never turn a role string from a request parameter, arbitrary header, or JSON body directly into an authority. Granted permissions must derive from claims of a **verified token belonging to a trusted issuer/audience**, or be resolved against a trusted server-side authorization source.

### Wiring the Converter into SecurityFilterChain

```java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        JwtAuthenticationConverter jwtConverter) throws Exception {

    http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/reports/read")
                .hasAuthority("SCOPE_reports.read")
            .requestMatchers(HttpMethod.GET, "/api/reports/admin")
                .hasRole("REPORT_ADMIN")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(jwt -> jwt
                .jwtAuthenticationConverter(jwtConverter)));

    return http.build();
}
```

Imports:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
```

`hasRole("REPORT_ADMIN")` checks for the `ROLE_REPORT_ADMIN` authority. `hasAuthority("SCOPE_reports.read")` requires the **exact string** `SCOPE_reports.read` without automatically prepending `SCOPE_`.

Illustrative controller to inspect the principal and authorities:

```java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    @GetMapping("/read")
    Map<String, Object> read(Authentication authentication) {
        List<String> authorities = authentication.getAuthorities()
                .stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList();

        return Map.of(
                "principal", authentication.getName(),
                "authorities", authorities);
    }

    @GetMapping("/admin")
    ResponseEntity<Void> admin() {
        return ResponseEntity.noContent().build();
    }
}
```

Imports:

```java
import java.util.List;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
```

In production, there is usually no reason to echo the full list of authorities back to clients. The `/read` endpoint intentionally returns them here for test visibility; in real applications you can test authorization via endpoint behavior and an internal test hook.

**Note:** If the application has multiple `SecurityFilterChain` beans using `securityMatcher` and `@Order`, integration tests must call the exact URL routed through the Resource Server chain under test. Another chain intercepting the request first can cause `401`/`403` for the wrong reason.

## 5. Signing JWTs with a Test Private Key and Serving JWKS Over Local HTTP

To test token validity **through the exact production pipeline**, generate an RSA key pair in the test. The JWKS publishes only **the public key**; the private key is used solely to mint test JWTs. Spring Security then reads the token string from `Authorization: Bearer ...`, fetches the JWKS, and verifies the signature via `NimbusJwtDecoder`.

The following test sample uses `MockWebServer` bound to loopback on a dynamic port. `@DynamicPropertySource` overrides the three config values without replacing the decoder or converter beans.

### 5.1. Spring Boot + MockMvc Integration Test

```java
@SpringBootTest
@AutoConfigureMockMvc
class RealJwtAuthorizationIT {

    private static final String ISSUER =
            "https://id.example.invalid/issuer";
    private static final String AUDIENCE = "reports-api";

    private static final RSAKey TRUSTED_KEY = newRsaKey("test-kid");
    private static final RSAKey UNTRUSTED_KEY = newRsaKey("test-kid");
    private static final MockWebServer JWKS_SERVER = startJwksServer();

    @Autowired
    MockMvc mockMvc;

    @DynamicPropertySource
    static void jwtProperties(DynamicPropertyRegistry registry) {
        registry.add("app.jwt.issuer", () -> ISSUER);
        registry.add("app.jwt.audience", () -> AUDIENCE);
        registry.add("app.jwt.jwk-set-uri",
                () -> JWKS_SERVER.url("/jwks").toString());
    }

    private static RSAKey newRsaKey(String kid) {
        try {
            KeyPairGenerator generator =
                    KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            KeyPair pair = generator.generateKeyPair();

            return new RSAKey.Builder(
                    (RSAPublicKey) pair.getPublic())
                    .privateKey((RSAPrivateKey) pair.getPrivate())
                    .keyID(kid)
                    .build();
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                    "Failed to create test JWT key", ex);
        }
    }

    private static MockWebServer startJwksServer() {
        MockWebServer server = new MockWebServer();

        // Only the public key of TRUSTED_KEY is published in the JWKS.
        String jwks = new JWKSet(
                TRUSTED_KEY.toPublicJWK()).toString();

        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                if ("/jwks".equals(request.getPath())) {
                    return new MockResponse()
                            .setResponseCode(200)
                            .setHeader("Content-Type",
                                    "application/json")
                            .setBody(jwks);
                }
                return new MockResponse().setResponseCode(404);
            }
        });

        try {
            server.start();
        } catch (IOException ex) {
            throw new ExceptionInInitializerError(ex);
        }
        return server;
    }

    private static String signedJwt(
            RSAKey signingKey,
            String issuer,
            List<String> audiences,
            String scope,
            List<String> roles,
            Instant nbf,
            Instant exp) throws Exception {

        JWTClaimsSet.Builder claims = new JWTClaimsSet.Builder()
                .jwtID(UUID.randomUUID().toString())
                .issuer(issuer)
                .subject("alice")
                .audience(audiences)
                .issueTime(Date.from(Instant.now().minusSeconds(30)))
                .notBeforeTime(Date.from(nbf))
                .expirationTime(Date.from(exp));

        if (scope != null) {
            claims.claim("scope", scope);
        }
        if (roles != null) {
            claims.claim("realm_access",
                    Map.of("roles", roles));
        }

        SignedJWT token = new SignedJWT(
                new JWSHeader.Builder(JWSAlgorithm.RS256)
                        .keyID(signingKey.getKeyID())
                        .build(),
                claims.build());

        token.sign(new RSASSASigner(
                signingKey.toRSAPrivateKey()));

        return token.serialize();
    }

    private static String validToken(
            String scope, List<String> roles) throws Exception {
        Instant now = Instant.now();

        return signedJwt(
                TRUSTED_KEY,
                ISSUER,
                List.of(AUDIENCE),
                scope,
                roles,
                now.minusSeconds(60),
                now.plusSeconds(300));
    }

    @Test
    void signedTokenGoesThroughRealDecoderAndConverter()
            throws Exception {

        String token = validToken(
                "reports.read reports.export",
                List.of("REPORT_ADMIN"));

        mockMvc.perform(get("/api/reports/read")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.principal").value("alice"))
                .andExpect(jsonPath("$.authorities",
                        hasItems(
                                "SCOPE_reports.read",
                                "SCOPE_reports.export",
                                "ROLE_REPORT_ADMIN")));
    }

    @Test
    void roleClaimEnablesAdminEndpoint() throws Exception {
        String token = validToken(
                "reports.read", List.of("REPORT_ADMIN"));

        mockMvc.perform(get("/api/reports/admin")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isNoContent());
    }

    @Test
    void signedTokenWithoutRequiredScopeIsForbidden()
            throws Exception {
        String token = validToken(
                "reports.export", List.of());

        mockMvc.perform(get("/api/reports/read")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isForbidden());
    }

    @Test
    void signedTokenWithoutAdminRoleIsForbidden()
            throws Exception {
        String token = validToken(
                "reports.read", List.of("REPORT_VIEWER"));

        mockMvc.perform(get("/api/reports/admin")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isForbidden());
    }

    @Test
    void wrongIssuerIsUnauthorized() throws Exception {
        Instant now = Instant.now();

        String token = signedJwt(
                TRUSTED_KEY,
                "https://untrusted-issuer.example.invalid",
                List.of(AUDIENCE),
                "reports.read",
                List.of(),
                now.minusSeconds(60),
                now.plusSeconds(300));

        mockMvc.perform(get("/api/reports/read")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void wrongAudienceIsUnauthorized() throws Exception {
        Instant now = Instant.now();

        String token = signedJwt(
                TRUSTED_KEY,
                ISSUER,
                List.of("billing-api"),
                "reports.read",
                List.of(),
                now.minusSeconds(60),
                now.plusSeconds(300));

        mockMvc.perform(get("/api/reports/read")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void expiredJwtIsUnauthorized() throws Exception {
        Instant now = Instant.now();

        String token = signedJwt(
                TRUSTED_KEY,
                ISSUER,
                List.of(AUDIENCE),
                "reports.read",
                List.of(),
                now.minusSeconds(900),
                now.minusSeconds(300));

        mockMvc.perform(get("/api/reports/read")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void jwtBeforeNbfIsUnauthorized() throws Exception {
        Instant now = Instant.now();

        String token = signedJwt(
                TRUSTED_KEY,
                ISSUER,
                List.of(AUDIENCE),
                "reports.read",
                List.of(),
                now.plusSeconds(300),
                now.plusSeconds(900));

        mockMvc.perform(get("/api/reports/read")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void tokenSignedByDifferentKeyIsUnauthorized()
            throws Exception {
        Instant now = Instant.now();

        String token = signedJwt(
                UNTRUSTED_KEY,
                ISSUER,
                List.of(AUDIENCE),
                "reports.read",
                List.of(),
                now.minusSeconds(60),
                now.plusSeconds(300));

        mockMvc.perform(get("/api/reports/read")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void requestWithoutBearerTokenIsUnauthorized()
            throws Exception {
        mockMvc.perform(get("/api/reports/read"))
                .andExpect(status().isUnauthorized());
    }

    @AfterAll
    static void closeJwksServer() throws IOException {
        JWKS_SERVER.shutdown();
    }
}
```

Main imports for the test class:

```java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import java.io.IOException;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.hamcrest.Matchers.hasItems;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Place the test in a package where it discovers the `@SpringBootApplication`, `JwtSecurityConfig`, and controller from section 3. For projects that do not rely on default component scanning, specify the required configuration classes on `@SpringBootTest`; make sure the exact production chain and beans are loaded.

**Intentional details in this fixture:**

- The JWKS contains only **the public key of `TRUSTED_KEY`**. `UNTRUSTED_KEY` is generated independently yet deliberately reuses the same `kid`. That lets the decoder resolve `kid`, forcing the negative test to fail at **signature verification** rather than merely failing on key lookup.
- `MockWebServer` starts before Spring builds its context, and `@DynamicPropertySource` supplies the live URL it serves. Tests call no external IdP.
- There is no `@WithMockUser`, `.with(jwt())`, `@MockBean JwtDecoder`, or `@MockitoBean JwtDecoder`. The entire chain token -> filter -> decoder -> validators -> converter -> authorization is verified.
- Time-based tests place `exp`/`nbf` several minutes away from now to clear the validator's clock skew.
- The test suite includes both **positive controls**—valid tokens succeeding on the endpoints—and **single-variable negative cases**: wrong issuer, wrong audience, wrong timestamps, bad signature, or missing permissions.

Never write production private keys or real access tokens into fixtures, logs, or CI reports. Keys generated here are strictly for the test suite.

## 6. Interpreting 401 and 403 in Context

On the sample Resource Server API, the expected results are:

| Input | Authentication | Authorization | Expected HTTP |
|---|---|---|---|
| No Bearer token | Not established | Never reaches JWT authorization | `401` |
| Signature does not match JWKS | Fails | Denied | `401` |
| Expired JWT | Fails timestamp validator | Denied | `401` |
| JWT with future `nbf` | Fails timestamp validator | Denied | `401` |
| JWT with wrong `iss` | Fails issuer validator | Denied | `401` |
| JWT with wrong `aud` | Fails audience validator | Denied | `401` |
| Valid JWT with only `reports.export` | Succeeds | Missing `SCOPE_reports.read` | `403` |
| Valid JWT with only `REPORT_VIEWER` | Succeeds | Missing `ROLE_REPORT_ADMIN` | `403` |
| Valid JWT with matching read scope | Succeeds | Has read authority | `200` |
| Valid JWT with matching admin role | Succeeds | Has admin role | `204` |

Never treat the status code as sole proof that **the intended mechanism** blocked the request. For instance, an expiry test must send a token with a valid signature, valid issuer, and valid audience; if the token also has a bad signature, a `401` does not prove the `exp` validator ran.

### Why Must Success Cases Also Be Tested?

If the JWKS URI is wrong or the JWT decoder fails to initialize, every token may return `401`, leaving negative tests green. Passing a `200`/`204` test with a real valid token proves the JWKS server and decoder actually work before interpreting negative outcomes. Likewise, if the admin route always returns `403` due to a misconfigured matcher, a missing-role test stays green; only a `204` test with the right role catches that bug.

## 7. How Tests Catch Converter and Validator Regressions

Suppose someone alters the production converter:

```java
// Configuration error: omits the SCOPE_ prefix.
scopeConverter.setAuthorityPrefix("");
```

When sending a JWT with `scope: "reports.read"`, the converter produces `reports.read` instead of `SCOPE_reports.read`. `signedTokenGoesThroughRealDecoderAndConverter` must fail because the route requires `SCOPE_reports.read`.

If the test only used:

```java
.with(jwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")))
```

the test would miss the regression because it bypassed the converter.

Similarly, if production changes from:

```java
decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, audienceValidator));
```

to:

```java
// Security error: audience validator is missing.
decoder.setJwtValidator(issuerAndTime);
```

a validly signed token with `aud=["billing-api"]` could slip into the reporting API. `wrongAudienceIsUnauthorized` will turn red.

If someone accidentally changes the role path:

```java
// Wrong when the IdP uses realm_access.roles:
Object rawRoles = jwt.getClaim("roles");
```

`roleClaimEnablesAdminEndpoint` will fail because the converter no longer produces `ROLE_REPORT_ADMIN`.

This is the core purpose of integration testing: tests **must fail when a production security component is misconfigured**. You can test this locally with a temporary mutation, confirm the corresponding test turns red, and revert; never commit mutations to source control.

## 8. Using Mock JWTs in the Right Place: Fast Tests for Authorization Matrices

`@WithMockUser`, `jwt()`, and `mockJwt()` remain valuable. Do not discard them just because they do not decode real tokens. They shine when testing many endpoint/role/owner combinations where minting a fresh signed JWT for every single case adds unnecessary overhead.

Example:

```java
@Test
void exportScopeCannotReadReport() throws Exception {
    mockMvc.perform(get("/api/reports/read")
            .with(jwt().authorities(
                    new SimpleGrantedAuthority(
                            "SCOPE_reports.export"))))
        .andExpect(status().isForbidden());
}
```

This test verifies **HTTP authorization rules** under a pre-built identity. It is not responsible for proving signature/claim mapping. Keep test categories clearly separated:

| Test Group | Tooling | Verification Commitment |
|---|---|---|
| Fast controller/authorization tests | `@WithMockUser`, `.with(user())`, `.with(jwt())` | Matchers, roles, scopes, resource ownership once authentication exists |
| Converter unit tests | Calling the `JwtAuthenticationConverter` bean with raw claims | Mapping `sub`, `scope`, `scp`, roles per contract |
| Validator unit tests | Calling validators with representative `Jwt` instances | Individual issuer/audience/tenant/time rules |
| **HTTP JWT integration** | **Real signed Bearer JWT, real decoder + validators + converter** | Real wiring across all security layers |
| E2E with a test IdP | Calling a real identity provider in a test environment | Discovery, token issuance, real claims, key rotation, network integration |

A cost-effective approach keeps many small mock tests alongside a **focused integration suite** capable of catching signature, issuer, audience, timestamp, and converter regressions.

## 9. Separating JWT Authorization from CSRF When Testing Write Requests

When adding `POST /api/reports/publish`, a request carrying a valid token can still receive `403` from `CsrfFilter` if CSRF is enabled for that request. In that case, the test fails to prove that `ROLE_REPORT_ADMIN` was enforced.

If the application enables CSRF, include a valid CSRF token when **testing permissions**:

```java
mockMvc.perform(post("/api/reports/publish")
        .with(csrf())
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + validToken(
                        "reports.write",
                        List.of("REPORT_VIEWER"))))
    .andExpect(status().isForbidden());
```

This is an extended example that runs only after adding a matching controller and matcher for `POST /api/reports/publish`. Add a positive control with `REPORT_ADMIN` and a valid CSRF token: it must succeed to prove the `403` came from authorization.

A purely stateless Bearer API that never uses cookies/sessions for authentication may follow a different CSRF policy. Disable CSRF only when real application design calls for it—never disable it in tests to mask a configuration bug.

For `POST`, `PATCH`, and `DELETE`, in addition to `401`/`403`, verify **no unauthorized writes occurred**: compare DB state before/after, check outbox/events, or mock email gateways. Returning the right status after the service already mutated data is still an authorization bug.

## 10. Reactive Equivalent with WebTestClient

On WebFlux, Spring Security Test's `mockJwt()` lets you construct an `Authentication` inside the Reactor context for fast rule tests:

```java
client.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports/read")
    .exchange()
    .expectStatus().isOk();
```

This call **does not verify parsing or signature checking of an HTTP access token**. When a real decoder is needed, use `WebTestClient` with a signed JWT string and Bearer header:

```java
@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReactiveRealJwtIT {

    @Autowired
    WebTestClient client;

    @Test
    void bearerJwtPassesRealDecoder() throws Exception {
        String token = signedTestAccessToken();

        client.get()
            .uri("/api/reports/read")
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token)
            .exchange()
            .expectStatus().isOk();
    }
}
```

This is an **illustrative skeleton** requiring `signedTestAccessToken()`, a test JWKS, and a WebFlux application. Do not reuse Servlet `JwtDecoder`/`SecurityFilterChain` directly on WebFlux; use `ReactiveJwtDecoder`, `SecurityWebFilterChain`, and a Reactor-compatible converter instead. Example decoder:

```java
NimbusReactiveJwtDecoder decoder =
        NimbusReactiveJwtDecoder.withJwkSetUri(jwkSetUri)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                audienceValidator));
```

An imperative converter can be wrapped with `ReactiveJwtAuthenticationConverterAdapter` when appropriate:

```java
@Bean
ReactiveJwtAuthenticationConverterAdapter reactiveAdapter(
        JwtAuthenticationConverter converter) {
    return new ReactiveJwtAuthenticationConverterAdapter(converter);
}

@Bean
SecurityWebFilterChain securityWebFilterChain(
        ServerHttpSecurity http,
        ReactiveJwtAuthenticationConverterAdapter converter) {
    return http.authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.GET, "/api/reports/read")
                .hasAuthority("SCOPE_reports.read")
            .anyExchange().denyAll())
        .oauth2ResourceServer(resourceServer -> resourceServer
            .jwt(jwt -> jwt
                .jwtAuthenticationConverter(converter)))
        .build();
}
```

When `WebTestClient` sends HTTP to a server running on a real port, `.mutateWith(mockJwt())` does not send a JWT over the wire to the server. Only an `Authorization` header with a real signed token traverses HTTP and the server's `ReactiveJwtDecoder`.

## 11. Extended Validators Must Still Run in the Same Pipeline

Some APIs enforce constraints beyond signature, issuer, audience, and timestamps. Those rules belong in **production validators** and must have dedicated negative tests.

### 11.1. Audience as a List

The `aud` claim may hold multiple values. Use `jwt.getAudience()` for exact membership checks:

```java
OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience() != null
                && jwt.getAudience().contains("reports-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "wrong audience",
                            null));
```

Never write `jwt.getClaim("aud").toString().contains("reports-api")`; substring matching can accept a lookalike string that does not equal the required audience.

### 11.2. Tenant

For example, a tenant stored in the `tenant_id` claim:

```java
Set<String> allowedTenants =
        Set.of("tenant-a", "tenant-b");

OAuth2TokenValidator<Jwt> tenantValidator = jwt -> {
    String tenant = jwt.getClaimAsString("tenant_id");
    if (tenant != null && allowedTenants.contains(tenant)) {
        return OAuth2TokenValidatorResult.success();
    }
    return OAuth2TokenValidatorResult.failure(
            new OAuth2Error(
                    "invalid_token",
                    "tenant_id is not accepted",
                    null));
};
```

Add this validator to `DelegatingOAuth2TokenValidator` **alongside** issuer/time/audience. A token with the wrong tenant must receive `401`; a token with a valid tenant where the user cannot access a specific record must still be denied by **authorization**. A tenant claim does not replace resource/owner-level authorization.

### 11.3. Access Token vs. OIDC ID Token

An ID token may have a valid signature and the right issuer yet **was never issued for calling a resource server**. The API needs to verify its own `aud`, scopes, token type, or `token_use` according to the IdP contract. When the issuer distinguishes token uses, write a test with the wrong token type and verify rejection. Never hardcode one claim name across all providers since IdPs structure claims differently.

### 11.4. Algorithms and Key Rotation

- Permit only trusted signature algorithms; never interpret `alg=none` as a valid token.
- Test multiple `kid` values during JWKS key rotation by publishing the matching public key for each token that should be accepted.
- If the JWKS lacks a public key for a token's signature, the token must be rejected. JWKS caching can affect refresh timing; write dedicated cache/rotation tests rather than mixing them with issuer or role tests.
- Near-boundary `exp`/`nbf` tests should control the clock and skew rather than relying on CI wall-clock timing.

## 12. Signs of False-Positive Green Tests

| Symptom | Why It Is Insufficient | How to Do Integration Testing Properly |
|---|---|---|
| Test named `realJwtTest` uses `@WithMockUser` | Does not decode a JWT | Send a signed Bearer token in the header |
| `.with(jwt().authorities(...))` | Test supplies authorities directly | Put `scope`/roles into raw token claims |
| `@MockBean JwtDecoder` or `@MockitoBean JwtDecoder` | Bypasses signature and most validators | Keep real `NimbusJwtDecoder`, stub only JWKS |
| Using `MockMvcBuilders.standaloneSetup` without security | Skips the real filter chain | Use `@SpringBootTest` + `@AutoConfigureMockMvc` or full filter config |
| Only asserting `403` on missing scope | Could fail due to CSRF or invalid JWT | Test valid token, valid CSRF if needed, and a positive control |
| Only asserting `401` on expired token | Could be caused by a wrong JWKS URL | Positive control with valid token must return `200` |
| Wrong issuer, wrong audience, and expired in one token | Unclear which validator rejected it | Each negative case violates exactly one condition |
| Test uses an ID token instead of an access token | Does not represent an API token | Build an access token matching the IdP contract |
| Test converter with `roles=ADMIN`, while prod uses `realm_access.roles` | Misses real mapping bugs | Use the exact production claim structure |
| `401`/`403` asserted without checking DB | Might still write, emit events, or leak data | Snapshot state, inspect response body and side effects |
| MockWebServer closed while context still uses it | Flaky tests due to cache/lifecycle | Align JWKS server lifecycle with the test context |

A good test must **turn red** if production drops the audience validator, accepts a token signed by another key, skips `exp` checks, changes the `SCOPE_` prefix accidentally, or reads the wrong role claim. That is far stronger verification than a `200/403` assertion after the test pre-populates `Authentication` itself.

## 13. Practical Workflow for an Existing Project

1. **Identify the token contract:** issuer, JWKS, audience, algorithm, scope claim, role claim, principal claim name, token type, and tenant if applicable.
2. **Keep the real security config in tests:** `SecurityFilterChain`, `JwtDecoder`, validators, and real converter. Verify which filter chain matches the URL under test.
3. **Prepare test JWKS:** generate a dedicated RSA key pair, serve the public key from a loopback HTTP server, and pass its URI via `@DynamicPropertySource`.
4. **Create positive tokens:** valid signature, valid issuer/audience, unexpired, with required scopes/roles. Verify the Bearer request succeeds and produces the expected authorities.
5. **Create isolated negative tokens:** bad signature, wrong issuer, wrong audience, expired, not yet valid, missing scope, missing role. Assert `401` or `403` at the appropriate layer.
6. **Add resource-level authorization tests:** confirm user A's valid token cannot read/write user B's resource, even with the same role. Check both response and persistence state.
7. **Use mock JWTs for large permission matrices:** `spring-security-test` excels at fast rule tests; keep a focused integration suite exercising the real pipeline.
8. **Run local regression checks:** temporarily alter the scope prefix or remove the audience validator, verify the matching test fails, then revert.

Only when tests send **real signed JWTs over HTTP** through the same decoder, validators, converter, and authorization rules as the application do `401`, `403`, and `200` outcomes provide clear proof of **what was actually verified**. That is the foundation for catching token/authority misconfigurations before they become authentication or authorization vulnerabilities in production.
