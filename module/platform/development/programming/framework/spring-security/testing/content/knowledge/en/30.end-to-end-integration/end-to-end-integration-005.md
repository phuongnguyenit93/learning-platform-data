# Resource Server Application Verifying Tokens with Real Components

## 1. Context: A Test Returning 200 Does Not Guarantee the Resource Server Verified the JWT

Suppose a reporting API only allows callers holding an access token issued by a trusted issuer, intended for audience `reports-api`, and containing the `reports.read` permission. In a test using `spring-security-test`, we might write:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This is a very useful test of **authorization with mocked Authentication**. However, MockMvc's `jwt()` creates a `JwtAuthenticationToken` for the request; it **does not send a compact JWT through a real `JwtDecoder`**. If the decoder is misconfigured with the wrong public key, omits an issuer/audience validator, or allows expired tokens, this test can still pass.

In the **End-to-End Integration** chapter of the **SPRING_SECURITY_TESTING** module, the goal is to raise the verification level: send a **genuinely signed Bearer token** into the application, let `SecurityFilterChain`/`SecurityWebFilterChain` run, allow **`JwtDecoder` or `ReactiveJwtDecoder` to actually parse, verify, and validate claims**, and only then apply HTTP authorization. This lesson combines both Servlet/MockMvc and Reactive/WebTestClient perspectives, while clarifying when HTTP JWKS or introspection testing is needed.

After this lesson, learners will be able to:

1. Distinguish unit tests using `jwt()`/`mockJwt()` from integration tests running a real decoder.
2. Generate an RSA key pair and sign compact JWTs exclusively for tests; supply the public key to a real decoder.
3. Test the HTTP Bearer token path from request to `Authentication`, controller, and HTTP authorization.
4. Verify valid tokens, invalid signatures, wrong issuer/audience, expired tokens, missing tokens, and missing scopes using 200/401/403 status codes.
5. Apply the equivalent approach on WebFlux via `ReactiveJwtDecoder` and WebTestClient.
6. State the boundaries among local public-key tests, HTTP JWKS tests, opaque-token introspection tests, and E2E tests with a full authorization server.

## 2. The Real Authentication Flow on a Resource Server

A resource server **receives and validates access tokens** sent to the API; it is not necessarily where tokens are **issued**. With a bearer JWT and Spring Security Servlet, the typical path is:

```mermaid
sequenceDiagram
    participant T as HTTP client / MockMvc
    participant F as BearerTokenAuthenticationFilter
    participant P as AuthenticationProvider
    participant D as JwtDecoder
    participant A as AuthorizationFilter
    participant C as Controller
    T->>F: GET /api/reports, Authorization: Bearer compact.jwt
    F->>P: Authentication request
    P->>D: decode(compact.jwt)
    D->>D: Verify JWS signature, exp, nbf, iss, aud per configuration
    alt Invalid token
        D-->>P: JwtException
        F-->>T: 401 + Bearer challenge
    else Valid token
        D-->>P: Jwt claims
        P-->>A: JwtAuthenticationToken + authorities
        alt Sufficient scope
            A->>C: Allow
            C-->>T: 200 + response
        else Missing scope
            A-->>T: 403
        end
    end
```

The corresponding Reactive path uses `SecurityWebFilterChain`, authentication WebFilters, `ReactiveJwtDecoder`, and the Reactor Context. The principle remains **verify credentials first, make authorization decisions second**.

| Layer | Question answered by the test | Real component that must participate |
| --- | --- | --- |
| Token extraction | Is the Bearer header recognized properly? | Resource-server authentication filter |
| Token validation | Are signature, issuer, expiration, and audience valid? | `JwtDecoder` / `ReactiveJwtDecoder` and validators |
| Mapping claims to authorities | How does `scope` become `SCOPE_reports.read`? | `JwtAuthenticationConverter` or configured converter |
| HTTP authorization | Does sufficient scope yield 200 and missing scope yield 403? | Security filter chain and authorization rules |
| Business/controller | Do the principal/claims reach the handler? | Real controller/service |

**Distinguish** 401 caused by an unauthenticated token from 403 caused by an **already valid** Authentication lacking sufficient authority. Do not use `is4xxClientError()` in place of these specific assertions.

## 3. What Counts as a "Real Component" in This Lesson?

A test can use synthetic data while still executing **real verification algorithms**. For example:

- An RSA key pair randomly generated during the test, **not a production key**.
- A JWT signed by `NimbusJwtEncoder` following the JWS standard.
- Spring Security's `NimbusJwtDecoder` using the corresponding public key to verify the signature and execute real `OAuth2TokenValidator`s.
- Requests sending `Authorization: Bearer <compact-token>`, without using `with(jwt())`, `mockJwt()`, or `@WithMockUser`.
- `SecurityFilterChain` and controllers built by Spring from the application context, without bypassing authorization by calling methods directly.

This proves **the resource server validates tokens according to the test configuration**. It **does not yet prove** that a real IdP issues tokens, discovery metadata is accurate, JWKS is fetched over the network, or rotation/revocation works, unless tests expand to verify those exact paths.

### 3.1. Comparing three test levels

| Level | How identity is prepared | Components executed | Do not conclude |
| --- | --- | --- | --- |
| Fast authorization test | `with(jwt())` / `mockJwt()` | Authorization with mocked Authentication | Decoder verifies signature, exp, issuer |
| Resource server integration | Genuinely signed Bearer JWT + real decoder | Authentication filter, decoder, validators, authority converter, HTTP authorization | Real IdP/remote JWKS definitely works |
| JWKS/IdP integration | Genuinely signed JWT + controlled fake JWKS/metadata or HTTP introspection | HTTP key-fetch/introspection + validation + HTTP authorization | Production IdP is 100% compatible |

Choose the level based on what needs to be proven. A strong test suite typically **combines** fast authorization tests with a focused set of integration tests verifying real credentials, rather than replacing all tests with one style.

## 4. Preparing Libraries and Environment

The Servlet example uses Java 17+ and Spring Boot 3.x/Spring Security 6.x. Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Spring Security JWT relies on the OAuth2 Resource Server and JOSE modules; use Spring Boot's dependency management/BOM to avoid version mismatches. With Spring Boot 4.x, some web and test starter/auto-configuration packages change; the examples below use Boot 3.x imports, so update `@AutoConfigureMockMvc` and test starter imports for Boot 4 when applying to such projects.

Across all code samples:

- URI `https://issuer.example.test` is a **test assumption**, making no calls to an external IdP.
- The key pair is generated at runtime; no real private key is used.
- `reports-api` is the resource server's expected audience.
- Endpoint `GET /api/reports` requires `SCOPE_reports.read`.
- The example API is protected by header-borne Bearer tokens; the Servlet sample does not use sessions/cookies to store authentication.

## 5. Minimal Servlet App Running Real Security

Create a test application class with a `SecurityFilterChain` protecting the API. To keep the code self-contained, use `@SpringBootConfiguration` and declare the controller as a bean without relying on external project component scanning.

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@SpringBootConfiguration
@EnableAutoConfiguration
class DemoResourceServer {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    ReportController reportController() {
        return new ReportController();
    }
}
```

For endpoints that strictly use Bearer tokens in headers and **do not automatically send credentials via browser cookies**, disabling CSRF can fit this specific stateless API architecture. **Do not copy `csrf.disable()` into an application that still uses cookies/sessions without evaluating the CSRF threat model.**

Controller returning a subset of verified claims:

```java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/api/reports")
    Map<String, String> report(@AuthenticationPrincipal Jwt jwt) {
        return Map.of(
            "subject", jwt.getSubject(),
            "tenant", jwt.getClaimAsString("tenant_id"));
    }
}
```

This endpoint acts as a probe for tests; valid tokens in the example always contain `sub` and `tenant_id`. If a production API may receive missing or mistyped claims, validate the schema or handle those cases gracefully rather than letting `Map.of` throw a 500 error. `SCOPE_reports.read` is only a scope-based permission check; it **does not automatically bind** the token's tenant to the tenant's resources. Tenant/owner constraints require dedicated rules and matching negative tests.

## 6. RSA Key Pair, Encoder, and Real Decoder in the Test Context

This is the most critical part: **the decoder must actually be invoked**. We define a `KeyPair` bean in the application context, using the private key to issue JWTs and the public key for `NimbusJwtDecoder`. The decoder checks issuer, timestamps, and audience.

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.*;

@TestConfiguration(proxyBeanMethods = false)
class TestJwtKeys {
    static final String ISSUER = "https://issuer.example.test";
    static final String AUDIENCE = "reports-api";
    static final String KEY_ID = "test-kid";

    static KeyPair newKeyPair() throws GeneralSecurityException {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    static JwtEncoder signingEncoder(KeyPair keyPair) {
        RSAKey jwk = new RSAKey.Builder(
                (RSAPublicKey) keyPair.getPublic())
            .privateKey((RSAPrivateKey) keyPair.getPrivate())
            .keyID(KEY_ID)
            .build();
        return new NimbusJwtEncoder(
            new ImmutableJWKSet<>(new JWKSet(jwk)));
    }

    @Bean
    KeyPair testSigningKeys() throws GeneralSecurityException {
        return newKeyPair();
    }

    @Bean
    JwtEncoder jwtEncoder(KeyPair testSigningKeys) {
        return signingEncoder(testSigningKeys);
    }

    @Bean
    JwtDecoder jwtDecoder(KeyPair testSigningKeys) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withPublicKey(
                (RSAPublicKey) testSigningKeys.getPublic())
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Token audience does not match this API",
                        null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audienceValidator));
        return decoder;
    }
}
```

Points to understand:

- `NimbusJwtEncoder` creates an RSA JWS token using the **fixture's private key**, not a token from the `jwt()` helper.
- `NimbusJwtDecoder.withPublicKey(...)` uses the **public key** and performs real signature verification. The Key ID in the header does not substitute for signature verification.
- `JwtValidators.createDefaultWithIssuer(...)` applies default validations such as timestamps (`exp`/`nbf`) along with the issuer. Default clock skew may tolerate some time drift; expired-token tests should be well past the current time.
- `audienceValidator` is an **application-declared check**. `aud` is not automatically checked against `reports-api` in every default configuration.
- Do not mock the `JwtDecoder` bean and do not return a canned `Jwt` from Mockito in real verification tests.

Because the key bean is created per `ApplicationContext`, test methods sharing the context can reuse the **fixture trust root** and mint distinct tokens. To test a forged key, generate a **second key pair** directly in the test; the decoder does not trust it.

## 7. Signing Compact JWTs with Controllable Claims

To test wrong issuer/audience/expiry or missing scope cases, use a helper issuing JWTs through the real encoder:

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;

final class TestTokens {
    private TestTokens() {}

    static String issue(
            JwtEncoder signer,
            String issuer,
            String audience,
            String scope,
            Instant issuedAt,
            Instant expiresAt) {

        JwtClaimsSet claims = JwtClaimsSet.builder()
            .issuer(issuer)
            .audience(List.of(audience))
            .subject("alice")
            .issuedAt(issuedAt)
            .expiresAt(expiresAt)
            .id(UUID.randomUUID().toString())
            .claim("tenant_id", "tenant-a")
            .claim("scope", scope)
            .build();

        JwsHeader header = JwsHeader
            .with(SignatureAlgorithm.RS256)
            .keyId(TestJwtKeys.KEY_ID)
            .build();

        return signer.encode(
            JwtEncoderParameters.from(header, claims))
            .getTokenValue();
    }
}
```

The token returned here is a three-part `header.payload.signature` string. To test signature verification, **this exact token** must be sent in the HTTP header; do not manually create a `JwtAuthenticationToken` for the request.

The two timestamps should be computed when the test runs:

```java
Instant now = Instant.now();
String valid = TestTokens.issue(
    jwtEncoder,
    TestJwtKeys.ISSUER,
    TestJwtKeys.AUDIENCE,
    "reports.read",
    now.minusSeconds(5),
    now.plusSeconds(300));
```

Do not hard-code a date called "in the future" and leave it forever: eventually the token expires and the test breaks. For standard tests, an `exp` a few minutes ahead of now is sufficient; for clock skew tests, configure a dedicated clock/validator.

## 8. MockMvc Integration Test: Requests Must Carry Real Bearer Tokens

In Spring Boot 3.x, combine `@SpringBootTest` with `@AutoConfigureMockMvc`. Include both the application and test-key configuration in the context so Spring wires the filter, decoder, and controller together:

```java
import java.security.KeyPair;
import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.startsWith;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest(classes = {
    DemoResourceServer.class, TestJwtKeys.class
})
@AutoConfigureMockMvc
class ResourceServerRealTokenTest {

    @Autowired MockMvc mvc;
    @Autowired JwtEncoder jwtEncoder;

    private String token(String issuer, String audience,
                         String scope, Instant issued, Instant expiry) {
        return TestTokens.issue(jwtEncoder, issuer, audience,
            scope, issued, expiry);
    }

    private String validToken(String scope) {
        Instant now = Instant.now();
        return token(
            TestJwtKeys.ISSUER,
            TestJwtKeys.AUDIENCE,
            scope,
            now.minusSeconds(5),
            now.plusSeconds(300));
    }

    @Test
    void trustedSignedTokenCanReachController() throws Exception {
        String token = validToken("reports.read");

        mvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"))
            .andExpect(jsonPath("$.tenant").value("tenant-a"));
    }

    @Test
    void missingBearerTokenIs401() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")));
    }

    @Test
    void malformedBearerTokenIs401() throws Exception {
        mvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer this-is-not-a-jwt"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void wrongIssuerIs401EvenWithValidSignature()
            throws Exception {
        Instant now = Instant.now();
        String token = token(
            "https://untrusted-issuer.example.test",
            TestJwtKeys.AUDIENCE,
            "reports.read",
            now.minusSeconds(5),
            now.plusSeconds(300));

        mvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void wrongAudienceIs401EvenWithValidSignature()
            throws Exception {
        Instant now = Instant.now();
        String token = token(
            TestJwtKeys.ISSUER,
            "some-other-api",
            "reports.read",
            now.minusSeconds(5),
            now.plusSeconds(300));

        mvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void expiredJwtIs401() throws Exception {
        Instant now = Instant.now();
        String token = token(
            TestJwtKeys.ISSUER,
            TestJwtKeys.AUDIENCE,
            "reports.read",
            now.minusSeconds(900),
            now.minusSeconds(300));

        mvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedJwtWithoutScopeIs403()
            throws Exception {
        String token = validToken("profile");

        mvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isForbidden());
    }

    @Test
    void signatureFromAnotherPrivateKeyIs401()
            throws Exception {
        JwtEncoder rogueSigner =
            TestJwtKeys.signingEncoder(TestJwtKeys.newKeyPair());
        Instant now = Instant.now();
        String token = TestTokens.issue(
            rogueSigner,
            TestJwtKeys.ISSUER,
            TestJwtKeys.AUDIENCE,
            "reports.read",
            now.minusSeconds(5),
            now.plusSeconds(300));

        mvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }
}
```

Not a single line uses `with(jwt())`, `with(authentication(...))`, or a mocked `JwtDecoder`. Every Bearer request passes through the real authentication filter and decoder. The invalid-signature test uses a **different key** even though issuer, audience, and scope look right; if the API accepts that token, it is a critical security flaw.

### 8.1. Why is missing scope 403 while wrong audience is 401?

- **Wrong issuer/audience/signature/expiration:** the decoder fails to produce a valid Authentication → the resource server typically returns 401 with a Bearer challenge.
- **Valid signature and validators, but missing `SCOPE_reports.read`:** Authentication is valid, `AuthorizationFilter` denies access → typically returns 403.
- `scope` in a real JWT is converted by Spring Security into authorities with the `SCOPE_` prefix via the default converter. If the project uses a custom converter, verify the actual mapping instead of assuming authority names always match the example.

When asserting 401/403, do not assume every response shares the same JSON body. A resource server may return only the status and `WWW-Authenticate`; any JSON error schema is part of the application's configuration.

## 9. Verifying That Assertions Actually Run Through the Decoder

A test suite can give a "false green" if the filter chain is disabled or a mock decoder accidentally replaces the real bean. Use **mandatory control cases**:

| Case | Token | Expected status | Component verified |
| --- | --- | --- | --- |
| Success | RSA signed, valid issuer/audience/time/scope | 200 | Signature + validators + authority |
| Missing Bearer | No header | 401 | Entry point/resource server |
| Malformed token | Cannot parse JWT | 401 | Bearer authentication / decoder |
| Invalid signature | Signed by a different private key | 401 | **JWS signature verification** |
| Wrong issuer | Valid key, wrong `iss` | 401 | Issuer validator |
| Wrong audience | Valid key, wrong `aud` | 401 | Application's audience validator |
| Expired | `exp` well in the past | 401 | Timestamp validator |
| Missing scope | Valid token, scope only has `profile` | 403 | Authority mapping + HTTP authorization |

If tests omit **invalid signature** and **wrong issuer** cases, an application that accidentally skips part of validation can still pass happy-path tests. If tests omit **no token**, an endpoint unprotected by the right matcher can still return 200.

Do not conclude "`JwtDecoder` was called" merely because the bean can be injected. A real test must prove that invalid-credential requests **are rejected through the HTTP pipeline itself**; you can add metrics/spies for diagnostics, but avoid `@MockBean JwtDecoder`/`@MockitoBean JwtDecoder` because that replaces the very algorithm under test.

## 10. `nbf`, Clock Skew, and Time Validation

A JWT may carry:

| Claim | Role | When to reject |
| --- | --- | --- |
| `iat` | Issued-at timestamp | Not all default decoders reject an `iat` far in the future; policy must define it |
| `nbf` | Valid only from this time onward | `nbf` is ahead of now beyond clock skew tolerance |
| `exp` | Expires at this time | `exp` is in the past beyond clock skew tolerance |

To test expired tokens, do not set `exp = now.minusSeconds(1)` and always expect 401: validators can allow tens of seconds of clock skew. In section 8, `exp` is set 300 seconds back and `iat` 900 seconds back to avoid results depending on default clock skew.

To test the exact clock skew threshold:

```java
NimbusJwtDecoder decoder =
    NimbusJwtDecoder.withPublicKey(publicKey).build();

OAuth2TokenValidator<Jwt> timeAndIssuer =
    new DelegatingOAuth2TokenValidator<>(
        new JwtTimestampValidator(Duration.ofSeconds(30)),
        new JwtIssuerValidator(TestJwtKeys.ISSUER));
decoder.setJwtValidator(timeAndIssuer);
```

This is only a **validator replacement pattern** when focusing on time checks; if the application also requires an audience, **retain or re-add the audience validator** instead of replacing all validators and accidentally dropping protection. Reliable tests control the Clock or use sufficiently separated timestamps to avoid flakiness.

## 11. When Must You Use a JWKS Endpoint Instead of a Fixed Public Key?

The `NimbusJwtDecoder.withPublicKey(...)` example runs the real signature-verification algorithm, but **does not fetch JWKS over HTTP**. For production applications typically configured with `issuer-uri` or `jwk-set-uri`, behavior may depend on:

- Fetching issuer metadata to discover `jwks_uri`.
- Fetching the JWK Set over HTTPS and selecting a key by `kid`/`alg`.
- Caching the key set, retrying, and refreshing when the issuer rotates keys.
- Handling malformed JWKS, missing keys, expired keys, or mismatched algorithms.

When the goal is testing that exact process, use **a local HTTP stub server** as the JWKS endpoint with a real decoder:

```java
// jwksUrl points to the local HTTP stub server created in the test.
NimbusJwtDecoder decoder =
    NimbusJwtDecoder.withJwkSetUri(jwksUrl).build();

OAuth2TokenValidator<Jwt> audienceCheck = jwt ->
    jwt.getAudience().contains("reports-api")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "wrong audience", null));

decoder.setJwtValidator(
    new DelegatingOAuth2TokenValidator<>(
        JwtValidators.createDefaultWithIssuer(
            "https://issuer.example.test"),
        audienceCheck));
```

The JWKS stub must return a valid **public JWK Set**, for example:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "test-kid",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus-of-test-key>",
      "e": "AQAB"
    }
  ]
}
```

The `n` value here is a structural placeholder, **not a JWKS usable for verifying JWTs**. In tests, export the real public key from the fixture:

```java
String publicJwksJson =
    new JWKSet(rsaJwk.toPublicJWK()).toString();
```

`rsaJwk` is the `RSAKey` from the fixture holding the private/public key; serve `publicJwksJson` from an HTTP stub server such as WireMock, MockWebServer, or another test server. **Never publish `rsaJwk.toJSONString()` if it contains the private key!**

### 11.1. Required JWKS integration matrix

1. JWKS has the right public key and `kid` matches the token → 200 when token is valid and authorized.
2. JWKS has a different key than the signing key → 401.
3. JWKS lacks the requested `kid` → 401, depending on refresh/cache behavior.
4. JWKS returns malformed data or an HTTP error → request must not be treated as authenticated; application applies a fail-safe error policy.
5. Key rotated in JWKS → after the appropriate cache invalidation/refresh event, new tokens succeed and old tokens follow policy.
6. Issuer metadata malformed or unreachable → discovery/setup errors are surfaced as configured.

Avoid relying on a real JWKS server on the Internet because it is slow, hard to reproduce, and subject to outages outside CI control. When testing rotation, account for caching and TTL; do not assume changing a stub response causes the decoder to immediately fetch the new key.

## 12. End-to-End in the Real HTTP Server Sense: Open a Port or Not?

`@AutoConfigureMockMvc` exercises most Servlet security and controller logic without opening a real TCP port. That is an **integration test over mock HTTP requests**, not proof that embedded Tomcat/Jetty, TLS, proxies, or load balancers are working.

If you need to test the path through a real Servlet container, choose `@SpringBootTest(webEnvironment = RANDOM_PORT)` and an HTTP client sending **the signed Bearer JWT string**:

```java
@SpringBootTest(
    classes = {DemoResourceServer.class, TestJwtKeys.class},
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ResourceServerLiveHttpTest {

    @Autowired TestRestTemplate client;
    @Autowired JwtEncoder jwtEncoder;

    @Test
    void realHttpBearerIsVerified() {
        Instant now = Instant.now();
        String token = TestTokens.issue(
            jwtEncoder,
            TestJwtKeys.ISSUER,
            TestJwtKeys.AUDIENCE,
            "reports.read",
            now.minusSeconds(5),
            now.plusSeconds(300));

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(token);
        ResponseEntity<String> response = client.exchange(
            "/api/reports",
            HttpMethod.GET,
            new HttpEntity<>(headers),
            String.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(response.getBody())
            .contains("alice");
    }
}
```

The snippet uses standard imports from Spring Boot Test, Spring HTTP, JUnit, and AssertJ. For Spring Boot 4.x, select the HTTP test client and starter matching that version. The advantage of a live HTTP test is that requests pass through the embedded server; the trade-off is higher resource cost and additional transport factors to manage.

Do not call `with(jwt())` or `mockJwt()` on a client hitting a real server expecting the remote server to receive the test's Authentication. The server only sees raw HTTP bytes, so you must send `Authorization: Bearer <compact-token>`.

## 13. Reactive Resource Server: Must Also Send Real Bearer JWTs

On WebFlux, `SecurityWebFilterChain` uses `ReactiveJwtDecoder`. Configuration example independent of the Servlet app in previous sections:

```java
import java.security.KeyPair;
import java.security.interfaces.RSAPublicKey;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
    .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveResourceServerConfig {

    @Bean
    SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    ReactiveJwtDecoder reactiveJwtDecoder(KeyPair testSigningKeys) {
        NimbusReactiveJwtDecoder decoder =
            NimbusReactiveJwtDecoder.withPublicKey(
                (RSAPublicKey) testSigningKeys.getPublic())
                .build();

        decoder.setJwtValidator(
            JwtValidators.createDefaultWithIssuer(
                TestJwtKeys.ISSUER));
        return decoder;
    }
}
```

To enforce audience like the Servlet example, combine an `OAuth2TokenValidator<Jwt>` for `aud`; the short snippet above only configures issuer and default validations. Never claim a JWT with a wrong audience will be rejected unless the Reactive decoder actually has an audience validator.

Assuming a WebFlux application context **containing only matching Reactive beans** and an existing `GET /api/reports` route, use WebTestClient:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();

client.get().uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(validCompactJwt))
    .exchange()
    .expectStatus().isOk();

client.get().uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(badSignatureJwt))
    .exchange()
    .expectStatus().isUnauthorized();
```

`validCompactJwt` and `badSignatureJwt` are **real JWT strings** signed with the helper in section 7 and the corresponding key pair in the Reactive context. `springSecurity()` attaches WebFlux mock-server security WebFilters; **do not** use `mockJwt()` in tests meant to verify signatures. If full HTTP/TCP is desired, start the WebFlux app on a random port and use `WebTestClient.bindToServer()`.

**Note:** Never load both `DemoResourceServer` (Servlet) and `ReactiveResourceServerConfig` into the same test context expecting both chains to work. They are configurations **for two separate applications/test contexts**, each with the appropriate web application type (Servlet or Reactive).

## 14. Opaque Tokens: The Real Component Is the HTTP Introspector

Signed JWTs are verified directly by the resource server. For **opaque bearer tokens**, the resource server typically queries the authorization server via a **token introspection endpoint** to check whether the token is still active and what scopes it holds.

```mermaid
sequenceDiagram
    participant T as Test HTTP client
    participant R as Resource server
    participant I as Real OpaqueTokenIntrospector
    participant S as Introspection HTTP stub
    T->>R: Authorization: Bearer opaque-test-token
    R->>I: introspect(token)
    I->>S: POST /introspect with client credentials
    S-->>I: active, sub, scope...
    I-->>R: OAuth2AuthenticatedPrincipal
    R-->>T: 200 / 401 / 403 per authn + authz
```

Example introspector bean:

```java
@Bean
OpaqueTokenIntrospector introspector() {
    return SpringOpaqueTokenIntrospector
        .withIntrospectionUri(testIntrospectionUri)
        .clientId("test-resource-server")
        .clientSecret("test-only-secret")
        .build();
}
```

`testIntrospectionUri` must point to **an HTTP stub server started by the test**, never a production endpoint. Corresponding `SecurityFilterChain` configuration:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults()));
```

The introspection stub can return:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "reports.read",
  "client_id": "test-client"
}
```

Tests must send the raw opaque string (without using mock `opaqueToken()`/`mockOpaqueToken()`) and verify the stub server received the POST with test credentials, and that the resource server produces the right outcomes:

| Introspection response | Goal | Expected |
| --- | --- | --- |
| `active: true` + `reports.read` | Valid authentication and scope | 200 |
| `active: true` + `profile` | Valid authentication but insufficient authority | 403 |
| `active: false` | Token no longer active | 401 |
| Malformed JSON/HTTP error | Do not build a valid Authentication | Fail closed per entry point/error policy |
| Mismatched client credentials | Catch introspection misconfiguration | Do not treat token as valid |

When a resource server uses introspection, **do not assume it parses tokens as JWTs**, even if the token happens to look like a JWT. The verification mechanism is chosen by configuring `opaqueToken`/`jwt`. Tests proving revoked tokens are rejected should use an introspection/revocation-aware flow or a suitable state store; offline JWT verification does not detect revocation by default.

## 15. Pitfalls That Produce False-Green Tests

**1. Using `with(jwt())` to test signatures.** The test helper pre-builds Authentication; switch to requests with a Bearer header and a real decoder.

**2. Mocking `JwtDecoder` to return a fixture `Jwt`.** Even when requests carry a Bearer header, behavior still relies on the mock rather than checking RSA signature/issuer/expiry. Only mock the decoder in tests intentionally isolating non-JWT-validation logic.

**3. Having only a 200 happy path.** If the security chain is disabled or matchers are too broad, endpoints still return 200. Include missing-token, invalid-signature, wrong-issuer, and missing-scope cases.

**4. Signing tokens with the same key and calling it "invalid signature."** Mutate the payload after signing or use a different private key; verify the decoder rejects syntactically valid but untrusted tokens.

**5. Checking audience via claims without configuring a validator.** Having `aud` in the payload does not prove the resource server checks it. Register an audience validator as in section 6.

**6. Expiring a token by only 1 second.** Clock skew may keep the token valid. Set `exp` sufficiently far in the past or configure an explicit test clock.

**7. Testing `scope` with `jwt()` assuming the production converter runs.** Using `jwt().authorities(...)` pre-attaches authorities. Use a raw JWT to test the real converter extracting scopes.

**8. Verifying a "valid token" with 200 on a permitAll endpoint.** A public endpoint does not prove the token was verified or permissions checked. Use a specifically protected endpoint.

**9. Wrong matcher/security-chain ordering.** A catch-all chain or `permitAll()` rule can intercept requests before protective rules. Place specific rules first and write anonymous tests to catch leaks.

**10. Test key differs from the active decoder.** Spring TestContext caches contexts. If each test generates a new key while the decoder holds the old key, tokens get unexpectedly rejected. Keep the key pair immutable per context or isolate separate contexts intentionally.

**11. JWKS stub rotates public key but cache hasn't refreshed.** Changing stub responses does not guarantee the decoder immediately fetches the new key. When testing rotation, manage cache/TTL and `kid`.

**12. Using real tokens or real client secrets in CI.** Always use fake keys and credentials; never print compact JWTs/secrets to logs or attachments.

**13. Treating `@SpringBootTest(MOCK)` as E2E over a real network.** MockMvc does not open a TCP port. When testing an embedded server is required, use `RANDOM_PORT` and an HTTP client.

**14. Using `mockJwt()` with `bindToServer()`.** Test-side authentication does not cross the socket; the server only receives HTTP headers/cookies/bytes.

**15. Confusing 403 with invalid signatures.** Invalid signatures must be blocked at authentication, typically 401. 403 usually indicates valid credentials lacking sufficient authority; CSRF policies can also produce 403 on state-changing endpoints.

## 16. Test Matrix for CI

| Group | Cases | Outcomes | Verification level |
| --- | --- | --- | --- |
| Bearer parsing | Missing header, wrong scheme, unparseable token | 401 | Authentication filter |
| JWS | RSA valid key; RSA wrong key | 200/401 | Real decoder |
| Timestamps | Valid JWT, expired, future `nbf` | 200/401 | Timestamp validators |
| Issuer | Valid/wrong issuer | 200/401 | Issuer validator |
| Audience | Valid/wrong audience | 200/401 | App-supplied audience validator |
| Authority | `reports.read` scope / `profile` only | 200/403 | Converter + authorization |
| HTTP status/headers | 401 Bearer challenge, 403 missing scope | Status and headers per policy | Entry point/denied handler |
| JWKS | Valid key, wrong `kid`, JWKS fetch failure | Accepted/rejected | Remote JWKS HTTP + decoder |
| Opaque | Introspection `active=true/false` | 200/401 | Real HTTP introspector |
| Reactive | `ReactiveJwtDecoder` accepts/rejects JWTs | 200/401 | SecurityWebFilterChain |
| Live HTTP | Raw Bearer over random-port server | 200/401/403 | Embedded HTTP server |
| Isolation | Two tests/keys, no shared token | Independent outcomes | Fixture lifecycle |

### 16.1. Optimal test execution balance

There is no need to turn every authorization test into an expensive integration test with RSA signing, server startup, and JWKS. An effective strategy:

1. Many `jwt()`/`mockJwt()` tests for path, method, and role authorization rules.
2. A small set of integration tests using raw signed JWTs + a real decoder to lock down the authentication contract.
3. JWKS/introspection tests with HTTP stubs when the product actually depends on those components.
4. A few live HTTP smoke tests for transport when verifying the embedded server, TLS/proxy/cookies, or integration layer.

**The goal is not the largest number of tests, but zero verification gaps across the "incoming token → real authentication → authorization → controller" boundary.**

## 17. Hands-on Practice

**Exercise 1 — Real decoder.** Build `DemoResourceServer`, `TestJwtKeys`, `TestTokens`, and MockMvc tests as in sections 5–8. Must include 200, 401 for invalid signature, 401 for wrong issuer, and 403 for missing scope.

**Exercise 2 — Audience validator.** Temporarily remove the audience validator in an experimental branch and run the wrong-audience test. Note why that case catches the bug; restore the validator and confirm the test returns 401.

**Exercise 3 — Timestamp/clock skew.** Mint a token expired by 5 minutes, a token with `nbf` 5 minutes in the future, and a valid token. Inspect the real decoder's behavior; explain the impact of clock skew.

**Exercise 4 — Real JWKS.** Replace the public-key decoder with `NimbusJwtDecoder.withJwkSetUri(jwksUrl)` backed by an HTTP stub returning a public JWK Set. Test tokens with matching `kid`, nonexistent `kid`, and rotated keys. Never serve the private JWK from the stub.

**Exercise 5 — WebFlux.** Create a Reactive application context with `SecurityWebFilterChain` and `ReactiveJwtDecoder` using the same public key fixture. Send real Bearer JWTs with WebTestClient, verify 200/401/403, and add an audience validator.

**Exercise 6 — Opaque introspection.** Start a dedicated introspection HTTP stub per test class or test method. Configure a real `SpringOpaqueTokenIntrospector` calling the stub. Write cases for `active=true` with/without scope and `active=false`.

**Exercise 7 — Live HTTP.** Run the Servlet resource server on a random port and send compact JWTs via `TestRestTemplate` or an equivalent HTTP client. Compare results against MockMvc, highlighting what extra verification was gained.

**Exercise 8 — Cross-tenant authorization.** Add a tenant parameter to the route and a rule comparing `tenant_id`/subject against access permissions. Mint a valid JWT for tenant A and verify it cannot read tenant B's data. A cryptographically valid token **does not automatically** grant access to all resources.

Passing criteria: 401/403 cases have clear causes, **no decoder is mocked**, real tokens are signed with RSA fixtures, issuer/audience/time are checked by real validators, SecurityFilterChain/Reactive chain is never bypassed, and the learner can explain exactly what was proven in the test environment.

## 18. References

- [Spring Security — OAuth 2.0 Resource Server JWT (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `JwtDecoder`, JWK Set, issuer/timestamp/audience validation, and claim conversion.
- [Spring Security — Testing OAuth2/Resource Server with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): meaning and limits of the `jwt()` helper.
- [Spring Security — Bearer Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer processing.
- [Spring Security — Resource Server JWT (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): `ReactiveJwtDecoder` and `NimbusReactiveJwtDecoder`.
- [Spring Security — Testing OAuth2 on WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()` and other authentication mocks.
- [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `springSecurity()` and WebFlux mock infrastructure.
- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `SpringOpaqueTokenIntrospector` and introspection.
- [Spring Security — Opaque Token Resource Server (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector`.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, MockMvc/WebTestClient, and test contexts.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header and challenges.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, and `jti`.
