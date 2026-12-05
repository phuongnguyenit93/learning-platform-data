# Distinguishing jwt Helper, Mock Decoder, and Cryptographically Verified Tokens

When testing a Spring Security Resource Server with `MockMvc`, an endpoint returning `200 OK` after using `jwt()` **does not prove the application verifies JWT signatures**. That helper prepares a `JwtAuthenticationToken` for the test request, whereas reading the Bearer token, calling `JwtDecoder`, verifying JWS signatures, and validating claims are separate steps.

This lesson belongs to the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and HTTP protection using `spring-security-test`. The focus is on **Servlet + MockMvc** applications; the final section briefly connects to `WebTestClient` for Reactive. After this lesson, you must be able to pick the right testing level, accurately interpret what a test protects, and spot "green" tests that do not verify access token validity.

## 1. Three JWT Testing Levels Do Not Provide the Same Guarantee

Imagine a Resource Server receiving a request:

```http
GET /api/orders
Authorization: Bearer eyJhbGciOiJSUzI1NiIs...
```

The normal path of a Bearer JWT through Spring Security Servlet is:

```mermaid
flowchart TD
    A["HTTP Authorization: Bearer ..."] --> B["BearerTokenAuthenticationFilter"]
    B --> C["JwtAuthenticationProvider"]
    C --> D["JwtDecoder"]
    D --> E{"Signature + validators valid?"}
    E -->|No| F["401 Unauthorized"]
    E -->|Yes| G["JwtAuthenticationConverter"]
    G --> H["JwtAuthenticationToken / SecurityContext"]
    H --> I{"Required authority present?"}
    I -->|No| J["403 Forbidden"]
    I -->|Yes| K["Controller / Service"]
```

In testing, there are three entry points into this diagram:

| Testing approach | What you construct in the test | What actually executes | What is **not** proven |
| --- | --- | --- | --- |
| `.with(jwt())` from `spring-security-test` | Mock `Jwt` and `JwtAuthenticationToken` placed in security context | Post-authentication authorization checks; controller/service receiving principal | Bearer header, `JwtDecoder`, signature, expiration, and token issuer/audience |
| Mocking `JwtDecoder` | `Authorization: Bearer ...` header + `decode(...)` outcome controlled by Mockito | Bearer filter, authentication provider, converter, `401/403` decisions | Real signature verification; the mock decoder only returns prearranged data |
| **Genuinely signed** JWT + real decoder | Compact JWS token string and test key pair | HTTP Bearer flow, token parsing, signature verification, configured validators, converter, authorization | Out-of-scope parts like TLS, discovery/JWKS from a real provider, or token issuance at the Identity Provider |

The helper name `jwt()` is easy to misread: it is a **request post-processor**, not a cryptographic JWT issuer. Per Spring Security's documentation, the helper's default JWT even has an `alg: none` header and a `scope: read` claim. A test can still pass when the policy only checks `SCOPE_read`, because no signature is verified along this path.

> **Evaluation rule:** tests using mocks remain valuable. Just state accurately the boundary they prove. Authorization, claim mapping, and cryptographic verification are three responsibilities that deserve separate tests.

## 2. Shared Sample Servlet Application for All Test Cases

Suppose the application uses Spring Boot, Spring MVC, Spring Security OAuth2 Resource Server, and JUnit 5. The examples below use Java 17+, omitting `package`/`import` lines; they can be turned into tests inside a project already configured with Spring Boot and Security.

Key Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Create an endpoint reading a `Jwt` principal:

```java
@RestController
@RequestMapping("/api")
class OrderController {

    @GetMapping("/orders")
    Map<String, String> list(@AuthenticationPrincipal Jwt jwt) {
        return Map.of(
            "subject", jwt.getSubject(),
            "result", "orders-visible"
        );
    }
}
```

Configure the policy: callers must hold the `SCOPE_orders.read` authority.

```java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

In default Resource Server JWT authentication, `scope` or `scp` claims are converted into authorities prefixed with `SCOPE_`. With `scope: "orders.read"`, the policy above receives `SCOPE_orders.read`.

**Test prerequisites:** load the real `SecurityFilterChain` into `MockMvc`. In Spring Boot, `@SpringBootTest` + `@AutoConfigureMockMvc` usually handles this. With manually built `MockMvcBuilders`, apply `springSecurity()` to wire filters and security context. The Resource Server also needs a valid `JwtDecoder` bean in the test context; if missing, the app may fail to boot even if tests only use the `jwt()` helper.

All following examples target `/api/orders` with this same policy, making it easy to compare results across one clear behavior.

## 3. Level 1: Using jwt() for Fast and Deterministic Authorization Tests

`SecurityMockMvcRequestPostProcessors.jwt()` creates a `JwtAuthenticationToken` and attaches it to the test request. Flowing through the security test infrastructure, controllers read `Jwt` from `SecurityContext` without placing a real Bearer token in the header.

Example with Spring Boot using Spring Framework 6.2+ / Spring Boot 3.4+:

```java
@SpringBootTest
@AutoConfigureMockMvc
class JwtHelperMvcTest {

    @Autowired MockMvc mvc;

    // Provides the JwtDecoder bean for the test context; the helper does not invoke it.
    @MockitoBean JwtDecoder jwtDecoder;

    @Test
    void helperAllowsScopeWithoutAnySignedToken() throws Exception {
        mvc.perform(get("/api/orders")
                .with(jwt().jwt(jwt -> jwt
                    .claim("sub", "alice")
                    .claim("scope", "orders.read")
                )))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));

        verifyNoInteractions(jwtDecoder);
    }

    @Test
    void helperDeniesMissingAuthority() throws Exception {
        mvc.perform(get("/api/orders")
                .with(jwt().jwt(jwt -> jwt
                    .claim("sub", "bob")
                    .claim("scope", "inventory.read")
                )))
            .andExpect(status().isForbidden());

        verifyNoInteractions(jwtDecoder);
    }
}
```

`@MockitoBean` belongs to `org.springframework.test.context.bean.override.mockito.MockitoBean`. On older Spring Boot projects without this annotation, use Spring Boot's `@MockBean` matching your version. No stubbing of `decode` is needed in these two tests: the requests carry no Bearer header; `jwt()` already prepared the authentication.

A test using `jwt()` can even deliberately craft untrusted claims:

```java
mvc.perform(get("/api/orders")
        .with(jwt().jwt(jwt -> jwt
            .header("alg", "none")
            .claim("sub", "alice")
            .claim("scope", "orders.read")
            .claim("iss", "https://untrusted.example.invalid")
        )))
    .andExpect(status().isOk());
```

The `200` result is **not a Resource Server vulnerability**: this test intentionally injects mock authentication, so the token decoder and validators never run. This is very useful for testing **authorization policies** independently of token issuance.

### When to Customize Authorities?

By default, the helper derives authorities from `scope`/`scp`. You can also pass authorities directly:

```java
mvc.perform(get("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read")
        )))
    .andExpect(status().isOk());
```

This separates **authorization decision testing** from claim → authority mapping tests. If the system has a custom `JwtAuthenticationConverter`, passing `authorities(...)` directly **does not test** that the production converter maps claims properly. Test the converter separately or use the Bearer + decoder path in Sections 4/5.

Also avoid substituting `@WithMockUser` for all JWT cases: it usually creates a `UsernamePasswordAuthenticationToken` with a `UserDetails` principal, whereas a JWT Resource Server uses `JwtAuthenticationToken` and a `Jwt` principal. Tests relying on `@AuthenticationPrincipal Jwt`, `sub`, `aud`, scopes, or custom JWT converters need the right authentication type.

## 4. Level 2: Mocking JwtDecoder While Still Traversing the Bearer Filter

A test aiming to verify that requests send tokens in `Authorization`, Spring Security reads the Bearer header, the converter maps claims, and the endpoint returns `401` or `403` should use a **real HTTP header** with a mocked `JwtDecoder`.

At this level, `BearerTokenAuthenticationFilter` receives the token string, `JwtAuthenticationProvider` calls `decoder.decode(token)`, and Mockito decides what `Jwt` is returned or what exception is thrown. Thus, the test still does not check RSA/EC signatures or contact a real JWK Set.

```java
@SpringBootTest
@AutoConfigureMockMvc
class MockDecoderMvcTest {

    @Autowired MockMvc mvc;
    @MockitoBean JwtDecoder jwtDecoder;

    private static Jwt decodedJwt(String rawToken, String sub, String scope) {
        Instant now = Instant.now();
        return Jwt.withTokenValue(rawToken)
            .header("alg", "RS256")
            .claim("sub", sub)
            .claim("scope", scope)
            .issuedAt(now)
            .expiresAt(now.plusSeconds(300))
            .build();
    }

    @Test
    void bearerTokenDecodedByMockThenAuthorized() throws Exception {
        when(jwtDecoder.decode("fixture-token")).thenReturn(
            decodedJwt("fixture-token", "alice", "orders.read")
        );

        mvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer fixture-token"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));

        verify(jwtDecoder).decode("fixture-token");
    }

    @Test
    void decodedTokenWithoutRequiredScopeGets403() throws Exception {
        when(jwtDecoder.decode("limited-token")).thenReturn(
            decodedJwt("limited-token", "bob", "inventory.read")
        );

        mvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer limited-token"))
            .andExpect(status().isForbidden());

        verify(jwtDecoder).decode("limited-token");
    }

    @Test
    void decoderRejectsBadTokenWith401() throws Exception {
        when(jwtDecoder.decode("invalid-token"))
            .thenThrow(new BadJwtException("JWT rejected by test decoder"));

        mvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer invalid-token"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")
            ));

        verify(jwtDecoder).decode("invalid-token");
    }
}
```

A request without a token to a protected endpoint typically receives `401 Unauthorized` under this Resource Server setup. An **authenticated case missing the required scope** receives `403 Forbidden`.

| Request state | Where it fails | Common result |
| --- | --- | --- |
| No Bearer token and no valid authentication | Authentication entry point | `401` |
| Bearer header contains a token rejected by decoder | `JwtAuthenticationProvider` / `JwtDecoder` | `401` |
| Decoder returns fixture `Jwt`, but missing `SCOPE_orders.read` | Authorization | `403` |
| Decoder returns `Jwt` with matching scope | Controller | `200` |

### "alg: RS256" in a Mock Carries No Cryptographic Value

In `decodedJwt`, `.header("alg", "RS256")` only sets **metadata on the Java object**. No signature is produced, and no RSA math is performed. Similarly, `.expiresAt(...)` on a `Jwt` returned by Mockito does not prove timestamp checks work: that behavior belongs to the real decoder/validator, which was replaced by a mock.

With a mocked decoder, this test proves:

- The application passes through the Bearer filter and invokes `decode` with the exact raw token.
- The configured `JwtAuthenticationConverter` (if applied in the Resource Server flow) turns claims into authentication.
- HTTP authorization handles succeeded and failed authentications per the stubbed scenarios.

It does not prove `exp`, `nbf`, `iss`, `aud`, `kid`, or signatures are properly checked by the system. That requires a real decoder and genuinely signed compact tokens.

## 5. Level 3: Signing a Real JWT and Letting NimbusJwtDecoder Verify the Signature

The goal at this level is keeping the Resource Server's HTTP path intact, **not mocking `JwtDecoder`**, issuing an `RS256`-signed JWT with a test private key, and configuring the decoder to trust the matching public key.

Tests run completely locally with ephemeral keys. There is no need to call an external Identity Provider, use production keys, or hardcode private keys in source code. In production, a JWKS may hold multiple keys and rotate `kid`s; the example below intentionally verifies **one trusted public key** to focus on signature validation.

### 5.1. Creating the Real Decoder and Required Validators

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(VerifiedJwtMvcTest.CryptoConfig.class)
class VerifiedJwtMvcTest {

    private static final String ISSUER = "https://issuer.example.test";
    private static final String AUDIENCE = "orders-api";
    private static final KeyPair TRUSTED_KEYS = generateRsaKeyPair();

    @Autowired MockMvc mvc;

    @TestConfiguration
    static class CryptoConfig {

        @Bean
        @Primary
        JwtDecoder jwtDecoder() {
            NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withPublicKey((RSAPublicKey) TRUSTED_KEYS.getPublic())
                .build();

            OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(ISSUER);

            OAuth2TokenValidator<Jwt> audience =
                new JwtClaimValidator<List<String>>(
                    "aud",
                    values -> values != null && values.contains(AUDIENCE)
                );

            decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, audience
            ));

            return decoder;
        }
    }

    private static KeyPair generateRsaKeyPair() {
        try {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(ex);
        }
    }

    // Tests and sign() helper are added in the next sections.
}
```

`NimbusJwtDecoder.withPublicKey(...)` verifies JWS signatures using the configured public key. `JwtValidators.createDefaultWithIssuer(...)` adds issuer checking along with default timestamp/token checks. `aud` is required by the sample API, so the test configures a dedicated audience validator; never assume every decoder automatically knows the audience your system requires.

If the application already registers its own `JwtDecoder`, isolate test profiles/contexts or ensure the test decoder is selected unambiguously so multiple beans do not cause conflicts. `@Primary` only helps with autowiring by type; it does not override a filter chain already wired to a different decoder instance.

### 5.2. Signing a Compact JWS with a Private Key

`SignedJWT` and `RSASSASigner` come from the Nimbus JOSE + JWT library, usually present on the classpath via Spring Security OAuth2 JWT. This method builds a genuine three-part compact token `header.payload.signature`.

```java
private static String signToken(
        PrivateKey signingKey,
        String subject,
        String scope,
        Instant issuedAt,
        Instant expiresAt) throws JOSEException {

    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .issuer(ISSUER)
        .audience(AUDIENCE)
        .subject(subject)
        .issueTime(Date.from(issuedAt))
        .expirationTime(Date.from(expiresAt))
        .claim("scope", scope)
        .build();

    SignedJWT signed = new SignedJWT(
        new JWSHeader.Builder(JWSAlgorithm.RS256)
            .type(JOSEObjectType.JWT)
            .build(),
        claims
    );

    signed.sign(new RSASSASigner((RSAPrivateKey) signingKey));
    return signed.serialize();
}
```

Place `signToken` and `generateRsaKeyPair` as `static` helpers inside the test class from Section 5.1. That way `ISSUER`, `AUDIENCE`, and `TRUSTED_KEYS` share the exact same values across the issuer validator, signer, and tests.

### 5.3. Verifying Accepted Tokens and Rejected Invalid Signatures

```java
@Test
void signedTokenFromTrustedKeyIsAccepted() throws Exception {
    Instant now = Instant.now();
    String token = signToken(
        TRUSTED_KEYS.getPrivate(),
        "alice",
        "orders.read",
        now,
        now.plusSeconds(300)
    );

    mvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.subject").value("alice"));
}

@Test
void tokenSignedByUnknownKeyIsRejected() throws Exception {
    KeyPair attackerKeys = generateRsaKeyPair();
    Instant now = Instant.now();

    String token = signToken(
        attackerKeys.getPrivate(), // Does not match the public key trusted by the decoder.
        "alice",
        "orders.read",
        now,
        now.plusSeconds(300)
    );

    mvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized());
}

@Test
void signedButExpiredTokenIsRejected() throws Exception {
    Instant now = Instant.now();

    String token = signToken(
        TRUSTED_KEYS.getPrivate(),
        "alice",
        "orders.read",
        now.minusSeconds(3600),
        now.minusSeconds(1800)  // Expired beyond clock skew.
    );

    mvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized());
}

@Test
void validSignatureWithoutScopeIsForbidden() throws Exception {
    Instant now = Instant.now();

    String token = signToken(
        TRUSTED_KEYS.getPrivate(),
        "alice",
        "inventory.read",
        now,
        now.plusSeconds(300)
    );

    mvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isForbidden());
}
```

These tests separate two failure categories:

- **`401`**: the token fails authentication, such as signature mismatch against trusted keys, expiration, or invalid issuer/audience per validators.
- **`403`**: the token authenticated successfully, but lacks the authority to call the endpoint.

Add tests for `wrong issuer`, `wrong audience`, and future `not-before` by varying the `JWTClaimsSet` builder; **each failure should be proven at the real decoder layer**. If a test replaces `JwtDecoder` directly with Mockito to throw exceptions, it only tests exception handling, not that the validator actually catches those errors.

Testing with a static public key still **does not verify** fetching keys from `jwks_uri`, key selection by `kid`, caching, refreshing, or key rotation. To test those, configure `NimbusJwtDecoder.withJwkSetUri(...)` and run a mock JWKS HTTP server with controlled key sets and rotation timing. Those tests can still run locally without hitting a real server.

## 6. JWT Testing Traps That Produce False Greens

### 6.1. Sending a Token in the HTTP Header While Using the jwt() Helper

```java
mvc.perform(get("/api/orders")
        .header(HttpHeaders.AUTHORIZATION, "Bearer garbage")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read")
        )))
    .andExpect(status().isOk());
```

This is **not** a test proving `garbage` is a valid JWT. The helper already injected a valid authentication into the request. Some filter configurations may still attempt to inspect the Bearer header and behave differently, so **do not mix the two techniques** to infer the decoder worked. When testing the Bearer filter, send only the header and use a mock or real decoder per your goal.

### 6.2. Bypassing the SecurityFilterChain

`MockMvcBuilders.standaloneSetup(controller)` does not automatically wire the full Spring Security filter chain. In a controller-only setup, `.with(jwt())` may not translate into authentication as expected, and HTTP policies are not verified at all. Use a properly configured context and apply `springSecurity()` when building `MockMvc` manually.

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

Avoid disabling filters with `@AutoConfigureMockMvc(addFilters = false)` in tests meant to verify HTTP protection.

### 6.3. Testing 200 OK While Forgetting to Assert Principal or Authorities

`status().isOk()` is insufficient when an endpoint is public or a test configuration accidentally sets `permitAll()`. Verify the identity claims seen by the controller (`jsonPath("$.subject")`), and add a `403` case with the wrong scope. For resource-specific policies, use at least two accounts (owner and outsider).

### 6.4. Mocking JwtDecoder While Claiming "Signature Verified"

`when(jwtDecoder.decode("x")).thenReturn(jwt)` proves the mock returned a staged `Jwt`. The `alg` header and claims on `Jwt` do not prove the decoder checked signatures or expiration. You need a test using a real `NimbusJwtDecoder` and a compact token emitted by a signer.

### 6.5. Confusing JWT Access Tokens with OIDC Login

A Resource Server verifies **access tokens** sent to an API. `spring-security-test`'s `oidcLogin()` is a helper for OAuth2/OIDC Client applications where a user logged in via OIDC and holds an `OidcUser`. A passing `oidcLogin()` test does not prove Resource Server endpoints accept or verify JWT access tokens. Likewise, ID tokens are not automatically valid as API access tokens: maintain the right issuer, audience, and token type per your authentication contract.

### 6.6. Confusing Crypto Testing with Real Identity Provider Authentication

JWTs signed with test keys only prove the verifier trusts that corresponding public key in the test environment. They do not prove tokens came from the real provider, token refresh lifecycles, OAuth2/OIDC protocol flows, or production metadata/JWKS connectivity. Those behaviors require integration tests against a mock server or provider sandbox with controlled networking and keys.

## 7. Choosing the Testing Level by Question

| Question the test answers | Which approach to pick? | Assertions to include |
| --- | --- | --- |
| Does scope `orders.read` enter the endpoint while other scopes are blocked? | `jwt()` | `200`/`403` and right principal |
| Does account A access its own data while B is denied? | `jwt()` with two principals or mock tokens | Right body/data and `403` for outsider |
| Does the app read the Bearer header and pass the exact raw token to the decoder? | Mock `JwtDecoder` | `verify(decoder).decode(rawToken)` |
| Is the decoded JWT's `scope` claim mapped to the right authorities? | Mock `JwtDecoder` + real converter | `200`/`403` by claims |
| How does the API respond when the decoder throws? | Mock `JwtDecoder` | `401` and `WWW-Authenticate` |
| Is a bad RSA signature rejected? | Real decoder + token signed by another key | `401` |
| Are expired tokens or wrong issuer/audience rejected? | Real decoder + real validators | `401` |
| Does the app pick `kid`, fetch, and refresh the JWK Set properly? | Real decoder + JWKS test server | Auth results before/after key rotation |
| End-to-end OIDC login receiving tokens from an Authorization Server? | OAuth2/OIDC client integration test | Redirect/callback/token exchange and right session/principal |

### Adding a Reactive Equivalent Case

With **WebFlux/WebTestClient**, `spring-security-test`'s `mockJwt()` serves the same purpose of creating mock authentication for authorization tests; it does not verify JWT signatures. The real Reactive resource server path uses `ReactiveJwtDecoder`, such as `NimbusReactiveJwtDecoder`, instead of Servlet's `JwtDecoder`.

```java
webTestClient.mutateWith(mockJwt()
        .jwt(jwt -> jwt
            .claim("sub", "alice")
            .claim("scope", "orders.read")
        ))
    .get().uri("/api/orders")
    .exchange()
    .expectStatus().isOk();
```

This example applies **inside a WebFlux application with a configured `SecurityWebFilterChain` and `springSecurity()` applied to `WebTestClient`**. Do not inject `ReactiveJwtDecoder` into Servlet tests or use Servlet `JwtDecoder` to draw conclusions about Reactive paths. When testing genuinely signed tokens in WebFlux, send a Bearer header and use a real `NimbusReactiveJwtDecoder` with matching validators.

## 8. Three-Level Verification Practice Exercise

1. Set up `/api/orders` per Section 2. Use `jwt()` with `scope=orders.read` and `scope=inventory.read`, asserting `200` and `403` respectively. Confirm the mock `JwtDecoder` is not called.
2. Switch to sending `Authorization: Bearer fixture-token`. Mock `JwtDecoder.decode` to return valid claims, wrong claims, and throw `BadJwtException`. Assert `200`, `403`, and `401` respectively; verify `decode` was called.
3. Remove the mock decoder; generate a test RSA key pair, configure `NimbusJwtDecoder.withPublicKey(...)`, sign a real JWT with `RS256`, and send the compact token in the Bearer header.
4. Sign a token with an untrusted key or set `exp` in the past; assert the real decoder returns `401`. Sign validly with the wrong scope and assert `403`.
5. Add issuer/audience validators and invalid `iss`/`aud` cases. Document in each test name what that test actually guarantees.

To self-assess, fill in this result table:

| Test | `jwt()` | Mock `JwtDecoder` | Real decoder |
| --- | :---: | :---: | :---: |
| Scope-based authorization | Yes | Yes | Yes |
| Bearer filter receives raw token | No | Yes | Yes |
| `JwtAuthenticationConverter` actually receives JWT from decoder | Not by default | Yes | Yes |
| JWS signature verified | No | No | Yes |
| `exp`/`iss`/`aud` verified by real validators | No | No | Yes, if configured |
| Requires external token-issuing system | No | No | Not required when signing with test keys |

**Completion criteria:** you not only have green tests, you can explain exactly which security layers were exercised. A passing `jwt()` test is strong evidence for **authorization policies**; to claim **access token signatures and claims are verified**, you must have tests with a real decoder and genuinely signed tokens.

## References

- [Spring Security — Testing OAuth 2.0 / Testing JWT Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()`, customizing claims/authorities, and mocking `JwtDecoder`.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): Bearer flow, `NimbusJwtDecoder`, scope authorities, issuer/audience validators.
- [Spring Security API — SecurityMockMvcRequestPostProcessors](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html): how `JwtAuthenticationToken` is attached to requests.
- [Spring Security — Reactive OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): `ReactiveJwtDecoder` and `NimbusReactiveJwtDecoder`.
