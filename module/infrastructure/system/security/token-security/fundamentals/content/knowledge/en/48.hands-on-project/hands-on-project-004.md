# Build a Resource Server That Validates Issuer and Audience

## 1. Project Objectives

In this project, you build a REST API using Spring Security Resource Server to accept JWT access tokens and accept only tokens issued by a trusted issuer, within their validity window, and carrying the audience intended for the API. After authenticating the token, the API checks scopes before permitting operations.

This is a hands-on exercise in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The focus is the trust model between the Authorization Server and Resource Server: the resource server trusts signatures from public keys published by the configured issuer, validates issuer/audience/time claims, and only then uses scopes for authorization. Visually decoding a JWT payload or checking a single claim is insufficient to validate a token.

After this project, you will have an API with the following behaviors:

- JWT with valid signature, correct issuer, correct audience, and within validity period: passes authentication.
- JWT with invalid signature, wrong issuer, wrong audience, expired, or before its valid-from timestamp: rejected with an authentication error.
- Valid JWT missing the required scope: rejected at the authorization step.
- Valid JWT with sufficient scope: permitted to call the corresponding endpoint.

## 2. Architecture and Trust Flow

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant A as Authorization Server
    participant R as Orders Resource Server
    participant J as JWKS Endpoint
    C->>A: OAuth authorization flow
    A-->>C: JWT access token
    C->>R: Request + Bearer token
    R->>J: Fetch public key by kid (cache miss/refresh)
    J-->>R: JWKS public keys
    R->>R: Verify signature, issuer, exp, nbf, audience
    R->>R: Check scope / endpoint policy
    alt Token valid and authorized
        R-->>C: 200 OK
    else Token invalid
        R-->>C: 401 Unauthorized
    else Token valid but unauthorized
        R-->>C: 403 Forbidden
    end
~~~

| Component | Responsibility |
| --- | --- |
| Authorization Server (AS) | Authenticates clients/users, enforces authorization policy, and issues access tokens |
| JWT access token | Carries issuer-signed claims, including issuer, subject, audience, lifetime, and scopes |
| JWKS endpoint | Publishes public keys so the resource server can verify signatures |
| Resource Server (RS) | Verifies signatures/claims and decides API access permissions |
| API client | Obtains tokens via permitted OAuth flows and sends Bearer tokens to the right resource |

**Issuer** identifies the party that issued the token. The **iss** claim value must match the exact issuer trusted by the resource server. **Audience** identifies the resource server or resource group permitted to accept the token. A token with the right issuer but wrong audience must still be rejected. Scope answers which actions the token is allowed to perform within the identified resource.

## 3. Environment Setup

Requirements:

- Java 17 or higher.
- Maven or Gradle.
- Spring Boot 3.x and compatible Spring Security Resource Server.
- A test Authorization Server capable of issuing JWT access tokens and publishing metadata/JWKS, such as Keycloak or a development OAuth/OIDC provider.
- The exact issuer URI and audience the project API will accept.

Sample values:

| Configuration | Value |
| --- | --- |
| Issuer URI | **https://idp.example.test/realms/token-lab** |
| Audience | **orders-api** |
| Read scope | **orders.read** |
| Admin scope | **orders.admin** |
| API | **GET /api/orders**, **GET /api/admin** |

The hostname and values above are placeholders. Replace them with values from your test Authorization Server. The issuer URI must match the **iss** claim in the access token, including scheme, hostname, path, and trailing slash if the issuer publishes one.

### 3.1 Create a Spring Boot Project

Create a project with the dependencies:

~~~text
Spring Web
Spring Security
OAuth2 Resource Server
Spring Boot Starter Test
Spring Security Test
~~~

If using Maven, the core dependencies section looks like:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Let the Spring Boot BOM manage compatible versions; do not arbitrarily mix different Spring Security versions.

Recommended directory structure:

~~~text
token-resource-server/
  src/
    main/
      java/com/example/tokenapi/
        TokenApiApplication.java
        config/SecurityConfig.java
        security/AudienceValidator.java
        web/ApiController.java
      resources/application.yml
    test/
      java/com/example/tokenapi/
        security/AudienceValidatorTest.java
        security/JwtDecoderIntegrationTest.java
        web/ApiAuthorizationTest.java
~~~

## 4. Configure Issuer and Audience

Create **application.yml**:

~~~yaml
server:
  port: 8080

spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.test/realms/token-lab

security:
  jwt:
    audience: orders-api
~~~

Spring Security uses the issuer URI to discover the Authorization Server's metadata and JWKS endpoint. The resource server fetches the public key matching **kid** in the JWT, verifies the signature, and applies default validators. We will add an audience validator because we must never assume every JWT decoder configuration already checks the audience required by our API.

The **issuer-uri** value is a trust configuration. Do not take the issuer from headers/bodies sent by the API client. If the issuer changes, that is a trust configuration change requiring review and controlled deployment.

## 5. Write AudienceValidator

Create **AudienceValidator.java**:

~~~java
package com.example.tokenapi.security;

import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class AudienceValidator implements OAuth2TokenValidator<Jwt> {
    private final String requiredAudience;

    public AudienceValidator(String requiredAudience) {
        if (requiredAudience == null || requiredAudience.isBlank()) {
            throw new IllegalArgumentException("Required audience must not be blank");
        }
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        if (jwt.getAudience() != null
                && jwt.getAudience().contains(requiredAudience)) {
            return OAuth2TokenValidatorResult.success();
        }

        OAuth2Error error = new OAuth2Error(
                "invalid_token",
                "The required audience is missing",
                null);
        return OAuth2TokenValidatorResult.failure(error);
    }
}
~~~

This validator requires the JWT audience to contain the exact value **orders-api**. A JWT with multiple audiences can still be valid if the API's policy permits it and the list contains the required audience. If the system requires a single exclusive audience, add that rule explicitly.

Do not use substring matching on a concatenated string, as that can falsely accept a different audience. **Jwt.getAudience()** returns the audience list parsed by the decoder according to the JWT structure.

## 6. Configure JwtDecoder to Validate Issuer, Lifetime, and Audience

Create **SecurityConfig.java**:

~~~java
package com.example.tokenapi.config;

import com.example.tokenapi.security.AudienceValidator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    JwtDecoder jwtDecoder(Environment environment) {
        String issuerUri = environment.getRequiredProperty(
                "spring.security.oauth2.resourceserver.jwt.issuer-uri");
        String audience = environment.getRequiredProperty(
                "security.jwt.audience");

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuerUri).build();

        OAuth2TokenValidator<Jwt> issuerAndTimeValidator =
                JwtValidators.createDefaultWithIssuer(issuerUri);
        OAuth2TokenValidator<Jwt> audienceValidator =
                new AudienceValidator(audience);

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                issuerAndTimeValidator,
                audienceValidator));

        return decoder;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers("/api/admin/**")
                    .hasAuthority("SCOPE_orders.admin")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

**JwtValidators.createDefaultWithIssuer(issuerUri)** applies default checks including issuer and validity timestamps such as **exp/nbf**. **AudienceValidator** adds the audience check. **NimbusJwtDecoder** verifies the signature using public keys retrieved from issuer metadata/JWKS.

In the example, CSRF is disabled because the API authenticates exclusively via Bearer tokens in the Authorization header and does not use cookie/session authentication. If the application also accepts credentials automatically sent via cookies, do not apply this configuration blindly; retain appropriate CSRF defenses.

By default, Spring Security maps scopes in the **scope** or **scp** claim into authorities prefixed with **SCOPE_**. For example, **orders.read** becomes **SCOPE_orders.read**. If the issuer uses a different schema, configure a custom converter and test the mapping.

## 7. Create Protected Endpoints

Create **ApiController.java**:

~~~java
package com.example.tokenapi.web;

import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ApiController {

    @GetMapping("/api/orders")
    public Map<String, String> readOrders() {
        return Map.of(
                "resource", "orders-api",
                "result", "orders-read-allowed");
    }

    @GetMapping("/api/admin")
    public Map<String, String> readAdminData() {
        return Map.of(
                "resource", "orders-api",
                "result", "orders-admin-allowed");
    }
}
~~~

The **/api/orders** endpoint requires the **orders.read** scope. The **/api/admin** endpoint requires the **orders.admin** scope. Both undergo issuer, lifetime, and audience validation before reaching scope authorization.

## 8. Configure the Test Authorization Server

On the Authorization Server, create appropriate clients/resources and configure JWT access token issuance. Ensure that:

- The token's issuer matches the issuer URI in the resource server.
- The JWT is signed with a key whose corresponding public key is published in JWKS.
- The token's audience contains **orders-api**.
- The token contains **orders.read** or **orders.admin** scopes according to granted permissions.
- The token contains **exp** and required timestamps.

Illustrative payload when decoded for inspection:

~~~json
{
  "iss": "https://idp.example.test/realms/token-lab",
  "sub": "user-123",
  "aud": ["orders-api"],
  "iat": 1795431000,
  "exp": 1795431300,
  "scope": "orders.read"
}
~~~

This payload is only a structural example, not a usable token. Decoding a JWT only lets you inspect claims; it **does not verify the signature**. The resource server must verify the signature using a trusted public key before using claims.

If the Authorization Server does not automatically add a custom audience, configure an audience mapper/resource indicator per the provider's capabilities. Do not modify a JWT payload after issuance; any change invalidates the signature.

## 9. Run and Call the API

Start the resource server:

~~~bash
mvn spring-boot:run
~~~

Obtain an access token from the test Authorization Server using the grant appropriate for the client. Do not put client secrets in source code or command history; use a secret manager or protected environment variables. Then call:

~~~bash
curl -i http://localhost:8080/api/orders \
  -H "Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER"
~~~

The expected result when the token is valid, has the right audience, and carries the read scope is **200 OK**.

Call the admin endpoint with a token that only has the read scope:

~~~bash
curl -i http://localhost:8080/api/admin \
  -H "Authorization: Bearer ACCESS_TOKEN_WITH_ORDERS_READ"
~~~

The expected result is **403 Forbidden**. The token authenticated successfully but lacks the **SCOPE_orders.admin** authority.

Calling the API with a token that has the wrong issuer or an audience not containing **orders-api** will be rejected at authentication, typically with **401 Unauthorized**. Do not use real tokens in screenshots, logs, tickets, or submissions.

## 10. Test AudienceValidator

Create **AudienceValidatorTest.java** to test the audience logic independently:

~~~java
package com.example.tokenapi.security;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

class AudienceValidatorTest {
    private static final String AUDIENCE = "orders-api";
    private final AudienceValidator validator =
            new AudienceValidator(AUDIENCE);

    private Jwt jwtWithAudience(List<String> audiences) {
        Instant now = Instant.now();
        return Jwt.withTokenValue("test-token")
                .header("alg", "RS256")
                .issuer("https://idp.example.test/realms/token-lab")
                .subject("user-123")
                .audience(audiences)
                .issuedAt(now.minusSeconds(1))
                .expiresAt(now.plusSeconds(300))
                .build();
    }

    @Test
    void acceptsTokenWithRequiredAudience() {
        assertFalse(validator.validate(
                jwtWithAudience(List.of("orders-api"))).hasErrors());
    }

    @Test
    void acceptsRequiredAudienceInAllowedAudienceList() {
        assertFalse(validator.validate(
                jwtWithAudience(List.of("inventory-api", "orders-api")))
                .hasErrors());
    }

    @Test
    void rejectsTokenWithDifferentAudience() {
        assertTrue(validator.validate(
                jwtWithAudience(List.of("billing-api"))).hasErrors());
    }
}
~~~

These tests check only the audience validator against a pre-built `Jwt` object. They **do not verify signature, issuer, or expiry**. Those checks belong to the decoder and must be verified with integration tests in the next step.

## 11. Test JwtDecoder with Real Signed JWTs in Tests

To prove the decoder actually verifies signature, issuer, audience, and lifetime, generate a separate RSA key pair in the test. The private key exists only within the test process; the public key configures the decoder. Never use production signing keys.

Example **JwtDecoderIntegrationTest.java**:

~~~java
package com.example.tokenapi.security;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import com.nimbusds.jose.proc.SecurityContext;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

class JwtDecoderIntegrationTest {
    private static final String ISSUER =
            "https://idp.example.test/realms/token-lab";
    private static final String AUDIENCE = "orders-api";

    private JwtEncoder encoder;
    private JwtDecoder decoder;

    @BeforeEach
    void setUp() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        KeyPair keyPair = generator.generateKeyPair();

        RSAKey signingJwk = new RSAKey.Builder(
                (RSAPublicKey) keyPair.getPublic())
            .privateKey((RSAPrivateKey) keyPair.getPrivate())
            .keyID("test-key")
            .build();

        var jwkSource = new ImmutableJWKSet<SecurityContext>(
                new JWKSet(signingJwk));
        encoder = new NimbusJwtEncoder(jwkSource);

        NimbusJwtDecoder nimbusDecoder = NimbusJwtDecoder
                .withPublicKey((RSAPublicKey) keyPair.getPublic())
                .signatureAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(ISSUER);
        OAuth2TokenValidator<Jwt> audience =
                new AudienceValidator(AUDIENCE);
        nimbusDecoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
        decoder = nimbusDecoder;
    }

    private String issueToken(
            String issuer,
            List<String> audiences,
            Instant expiresAt) {
        Instant now = Instant.now();
        JwtClaimsSet claims = JwtClaimsSet.builder()
                .issuer(issuer)
                .subject("user-123")
                .audience(audiences)
                .issuedAt(now.minusSeconds(1))
                .expiresAt(expiresAt)
                .claim("scope", "orders.read")
                .build();

        JwsHeader headers = JwsHeader
                .with(SignatureAlgorithm.RS256)
                .keyId("test-key")
                .build();
        return encoder.encode(
                JwtEncoderParameters.from(headers, claims))
                .getTokenValue();
    }

    @Test
    void acceptsSignedTokenWithExpectedIssuerAudienceAndExpiry() {
        String token = issueToken(
                ISSUER,
                List.of(AUDIENCE),
                Instant.now().plusSeconds(300));

        assertDoesNotThrow(() -> decoder.decode(token));
    }

    @Test
    void rejectsTokenWithModifiedSignature() {
        String token = issueToken(
                ISSUER,
                List.of(AUDIENCE),
                Instant.now().plusSeconds(300));
        int signatureStart = token.lastIndexOf('.') + 1;
        char replacement = token.charAt(signatureStart) == 'A' ? 'B' : 'A';
        String tamperedToken = token.substring(0, signatureStart)
                + replacement
                + token.substring(signatureStart + 1);

        assertThrows(JwtException.class, () -> decoder.decode(tamperedToken));
    }

    @Test
    void rejectsWrongIssuer() {
        String token = issueToken(
                "https://untrusted.example.test/issuer",
                List.of(AUDIENCE),
                Instant.now().plusSeconds(300));

        assertThrows(JwtException.class, () -> decoder.decode(token));
    }

    @Test
    void rejectsWrongAudience() {
        String token = issueToken(
                ISSUER,
                List.of("billing-api"),
                Instant.now().plusSeconds(300));

        assertThrows(JwtException.class, () -> decoder.decode(token));
    }

    @Test
    void rejectsExpiredToken() {
        String token = issueToken(
                ISSUER,
                List.of(AUDIENCE),
                Instant.now().minusSeconds(300));

        assertThrows(JwtException.class, () -> decoder.decode(token));
    }
}
~~~

This test uses a decoder with a known public key to verify signature checking and validators. In production, the decoder uses issuer discovery/JWKS as configured in Section 6; do not hardcode test public keys into the application. Add an invalid-signature test by signing a token with a different key pair and confirming the decoder rejects it.

## 12. Test Scopes at the HTTP Layer

Spring Security Test provides the **jwt()** request post-processor to create a simulated `Authentication`. It is useful for testing endpoint authorization without calling the Authorization Server:

~~~java
@Test
void rejectsAdminEndpointWhenTokenOnlyHasReadScope() throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isForbidden());
}

@Test
void allowsOrdersEndpointWhenTokenHasReadScope() throws Exception {
    mockMvc.perform(get("/api/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isOk());
}
~~~

**Important note:** **jwt()** creates an authenticated principal for testing and skips actual JWT decoding/verification. Therefore, the tests above only prove endpoint scope rules. They do not prove issuer, audience, signature, or expiry are checked. Use **JwtDecoderIntegrationTest** or HTTP tests with real signed tokens to verify the decoder; use **jwt()** for the authorization layer.

## 13. End-to-End Testing with the Authorization Server

Once local unit and integration tests pass, connect to the test Authorization Server:

1. Register an appropriate client and grant the **orders.read** scope.
2. Configure an audience mapper so the access token contains **orders-api**.
3. Obtain a token via a permitted OAuth flow.
4. Call **GET /api/orders**; expect 200.
5. Obtain a token with the right issuer but a different audience; call the API and expect 401.
6. Obtain a token with the right audience but a different issuer; call the API and expect 401.
7. Obtain a valid token carrying only an unrelated scope; call the API and expect 403.
8. Wait for the token to expire or use an expired token fixture; verify the API returns 401.
9. Verify the resource server loads JWKS and handles key rotation per cache policy.

When creating negative tokens, use a dedicated test client/realm. Do not edit a signed token to alter issuer/audience because the signature will fail; if you want to isolate issuer/audience validators specifically, use real-signed tests as in Section 11.

## 14. Diagnosing Common Failures

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Every request returns 401 | Wrong issuer URI, discovery/JWKS unreachable, signature/key mismatch | Compare exact `iss`, check TLS/network, and JWKS `kid` |
| Token with right issuer still returns 401 | Audience missing or wrong | Inspect `aud` of the test token and audience configuration |
| Token with right issuer/audience still returns 401 | `exp` passed, `nbf` in the future, clock skew, or invalid signature | Check UTC time, NTP, and decoder error |
| Valid token returns 403 | Missing scope or wrong claim mapping | Check granted scopes and authority mapping |
| New JWKS key not recognized | Cache not refreshed or `kid` missing | Check JWKS cache, key rotation, and overlap |
| MockMvc test passes but production returns 401 | `jwt()` test bypassed real decoder | Add decoder/integration tests with real signed JWTs |
| ID token sent to API | Client confused ID token with access token | Use only access tokens carrying the resource API's audience |

Do not log Authorization headers or raw JWTs for diagnosis. You may log correlation IDs, issuer aliases, audience aliases, `kid`, reason codes, and status per allow-list. The subject claim may be personal data; log it only when genuinely needed and per data policy.

## 15. Project Completion Criteria

- [ ] Project starts with Spring Boot and Resource Server dependencies.
- [ ] Resource server uses a fixed, trusted configured issuer URI.
- [ ] JWT signature is verified using public keys from issuer/JWKS.
- [ ] Issuer claim is matched exactly.
- [ ] `exp`/`nbf` claims are validated.
- [ ] Audience must contain **orders-api**.
- [ ] Orders endpoint requires **SCOPE_orders.read**.
- [ ] Admin endpoint requires **SCOPE_orders.admin**.
- [ ] Tokens with wrong issuer, audience, signature, or lifetime are rejected.
- [ ] Valid tokens missing scopes are rejected with 403 per contract.
- [ ] Unit tests exist for `AudienceValidator`.
- [ ] Decoder integration tests exist using real signed JWTs and RSA test keys.
- [ ] Clear understanding that MockMvc `jwt()` does not test the real decoder.
- [ ] No tokens/secrets committed to source control, logs, or test reports.

## References

- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** claim profiles and usage of JWT access tokens.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure and registered claims such as `iss`, `sub`, `aud`, `exp`, `nbf`.
- **RFC 8725 — JSON Web Token Best Current Practices:** validating algorithms, issuer, audience, and JWT security considerations.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** Authorization Server metadata discovery.
- **RFC 8693 — OAuth 2.0 Token Exchange:** audience/resource and scope when issuing tokens for other services.
- **Spring Security Reference — OAuth 2.0 Resource Server JWT:** configuring issuer, JWKS, `JwtDecoder`, and token validators.
- **Spring Security Reference — Testing OAuth 2.0:** testing authorization with MockMvc request post-processors.

A resource server should accept a JWT only when the signature is verified using keys belonging to a trusted issuer, issuer and audience match, lifetime is valid, and scopes satisfy endpoint policy. The project is complete when both decoder tests and authorization tests prove those boundaries; a simulated test principal does not replace real token verification testing.
