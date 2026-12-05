# Missing Claims, Wrong Claim Types, and Malformed Tokens

## 1. The Problem: A Token Looks Like a JWT Yet Cannot Be Trusted

In an API protected by an OAuth2 Resource Server, a client sends:

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer eyJhbGciOiJSUzI1NiJ9...
```

Not every string shaped like a JWT is a **valid access token**. A token may be structurally malformed from the start, have an invalid signature, be expired, lack a required claim, contain a claim of the wrong data type, or be completely valid for authentication yet **lack permission** to read the order.

The **JWT and Real Tokens** chapter of the **SPRING_SECURITY_TESTING** module focuses on verifying these outcomes over HTTP. Learners will use `spring-security-test` with `MockMvc` for Servlet, `WebTestClient` for Reactive, and contrast them with `@WithMockUser`, `SecurityContext`, `jwt()`, `oauth2Login()`, and `oidcLogin()`. The key is knowing **which tests actually execute the JWT parser, signature verifier, and validators**, and which merely inject an already-authenticated user.

In this lesson, "real token" means **a token string signed in the test environment and sent via the `Authorization: Bearer ...` header so the application's own security pipeline reads and verifies it**. No production tokens or real secret keys are required.

After this lesson, you will be able to:

- Clearly distinguish **malformed tokens**, **missing claims**, **wrong claim types**, **invalid signatures or timestamps**, and **tokens lacking permissions**.
- Define a claim contract for the application and place checks in the right spot inside `JwtDecoder` / `ReactiveJwtDecoder`.
- Create JWTs signed with test keys and verify **401 Unauthorized**, **403 Forbidden**, or **200 OK** over HTTP.
- Explain why `with(jwt())`, `mockJwt()`, `@WithMockUser`, `oauth2Login()`, and `oidcLogin()` do not prove that the JWT parser or verifier works properly.
- Avoid brittle assertions tied to exact error messages, claim conversion quirks, or internal details specific to a Spring Security version.

## 2. Categorizing Failures Before Writing Tests

A JWT signed with standard **JWS Compact Serialization** has three Base64URL segments separated by two dots:

```text
base64url(protected-header).base64url(claims-payload).base64url(signature)
             (1)                    (2)                   (3)
```

Once decoded, the header and payload must be valid JSON structures; the signature must verify under an algorithm and key that the application **explicitly accepts**. A string with only two segments, corrupted Base64URL, invalid JSON, or malformed header fields can be rejected before the system ever evaluates permissions.

**A three-segment JWS differs from a five-segment JWE** (an encrypted token). An API configured with an RSA-signing JWT decoder does not automatically accept JWEs; how it is tested depends on the token format agreed upon between issuer and resource server. Nor should an arbitrary string or opaque access token be forced through a JWS parser if the application uses introspection.

### 2.1. Cause-and-Response Reference Table

| Case | Example | Expected Rejection Point | Typical HTTP Response in Standard Resource Server |
|---|---|---|---|
| Missing bearer credential | No `Authorization` header | Authentication entry point | **401** |
| Malformed compact structure | `abc.def`, broken Base64URL/JSON, wrong segment count | Parser/decoder | **401** |
| Invalid signature | Payload altered after signing, wrong key | Signature verification | **401** |
| Disallowed algorithm | `alg` not in trusted list, `alg=none` | JWS verification policy | **401** |
| Expired or not yet effective | Invalid `exp`/`nbf` | Timestamp validator | **401** |
| Missing required claim per app contract | Missing `tenant_id` | Application-configured claim validator | **401 if validator rejects token** |
| Claim with invalid type | `"tenant_id": 42` instead of string | Parser, claim converter, or custom validator | **401 if rejected at authentication step** |
| Valid token missing scope | `scope="profile"` while API requires `orders:read` | Authorization | **403** |
| Valid token with right scope | `scope="orders:read"` | Allowed to invoke controller | **200** if controller succeeds |

These statuses assume the application uses Spring Security OAuth2 Resource Server, Bearer authentication, properly configured validators, and no custom handler overriding the result. **A missing or wrongly typed claim does not produce 401 automatically**: if the application never checks that claim, or reads it only inside the controller, the outcome may differ. This lesson explicitly validates claims during **token decoding** so failures surface at the HTTP authentication boundary.

**401 and 403 differ fundamentally:** 401 generally means no valid authentication could be established; 403 means the request is authenticated but lacks sufficient authority. Other statuses may appear with syntactically invalid HTTP headers or unhandled exceptions. Do not lump every token-related failure into 403.

### 2.2. Illustrating Missing and Wrongly Typed Claims

```json
{
  "iss": "https://issuer.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "exp": 1799999999,
  "scope": "orders:read",
  "tenant_id": "tenant-a"
}
```

This is an *illustrative payload*, not a validly signed token. The sample application contract requires:

- `iss` must match the trusted issuer.
- `aud` must contain `orders-api`.
- `exp` must still be valid; `nbf`, if present, must not lie too far in the future.
- `tenant_id` **must be present**, **must be a JSON string**, and must not be blank.
- `scope` is mapped to authorities; `orders:read` grants read access to the orders API.

The following two payloads differ, yet both must be rejected by **the application's tenant validator**:

```json
// Case A: missing tenant_id
{"iss":"https://issuer.example.test","sub":"alice","aud":["orders-api"],"scope":"orders:read"}

// Case B: tenant_id has wrong JSON type
{"iss":"https://issuer.example.test","sub":"alice","aud":["orders-api"],"scope":"orders:read","tenant_id":42}
```

Lines starting with `//` are comments for reading the example; JSON sent over the wire does not permit comments. When used in real signed JWT tests, appropriate timestamp claims and a valid signature must be included.

**Note on standard claims:** `exp` and `nbf` are JWT NumericDates (numeric seconds since the Unix epoch per RFC 7519), `aud` can be a string or an array of strings, and `scope`/`scp` follow different conventions depending on the issuer. Spring Security and JWT libraries may convert certain standard claims before exposing `Jwt.getClaims()`. Therefore, do not write tests assuming every type mismatch is rejected by the default decoder, or that every issuer represents scopes the same way.

## 3. Token Processing Pipeline: Pinpointing Where Failures Must Occur

```mermaid
flowchart TD
    A["HTTP Authorization: Bearer ..."] --> B{"Valid bearer token present?"}
    B -->|No| U["401 / authentication entry point"]
    B -->|Yes| C["Parse JWT, JSON, and JWS structure"]
    C -->|Invalid| U
    C -->|Valid| D["Verify algorithm, signature, and trusted key"]
    D -->|Invalid| U
    D -->|Valid| E["Check iss, aud, exp, nbf, tenant_id..."]
    E -->|Invalid| U
    E -->|Valid| F["Create JwtAuthenticationToken and authorities"]
    F --> G{"Has SCOPE_orders:read?"}
    G -->|No| V["403 Forbidden"]
    G -->|Yes| H["Controller returns 200 (if handling succeeds)"]
```

This diagram describes **target behavior**, without claiming that every library executes internal steps in the exact same order across versions. For example, some parsing and verification steps may happen together inside Nimbus.

An effective test design separates three boundaries:

1. **Decoding/claim validation:** call `JwtDecoder.decode(token)` or send a real bearer token over HTTP. This is where malformed tokens, invalid signatures, expired tokens, or validator violations are tested.
2. **Authentication/authority mapping:** use a valid JWT to verify that the mapper produces the expected authorities; `jwt()`/`mockJwt()` can be used here for fast authorization checks.
3. **Endpoint handling:** once authentication and authorization succeed, verify the controller returns the expected payload/HTTP status.

If the lesson goal is **catching wrongly typed claims in the decoder**, writing only `@WithMockUser` and asserting 200/403 will miss the core bug.

## 4. Establishing a Clear Security Contract for a Servlet API

The examples use Spring Boot 3, Spring Security 6, Java 17+, and the sample endpoint `GET /api/orders/42`. In a real application, select dependency versions compatible with your Spring Boot release.

```kotlin
// build.gradle.kts (illustrating the relevant dependencies)
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 4.1. Security Filter Chain for Bearer Tokens

```java
@Configuration
@EnableWebSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }
}
```

`@EnableWebSecurity` may already be enabled by auto-configuration in some Spring Boot setups; it is declared explicitly here for clarity. `csrf(...disable)` is intentional only for a **stateless API authenticating via bearer headers**, not as a default for cookie-based login web apps.

To verify `200` responses in the example, the application needs an actual endpoint:

```java
@RestController
class OrderController {

    @GetMapping("/api/orders/42")
    String findOrder() {
        return "order-42";
    }
}
```

By default, Spring Security usually converts `scope="orders:read"` into the `SCOPE_orders:read` authority via `JwtGrantedAuthoritiesConverter`. If your issuer uses `scp`, a scope array, a custom role claim, or a different prefix, configure `JwtAuthenticationConverter` / `JwtGrantedAuthoritiesConverter` accordingly and test that mapping. Never infer authorities merely from the presence of an arbitrary claim.

### 4.2. Mandatory Validator for Custom Claims

In our sample model, we decide that **tenant_id must be a nonblank string** and the audience must match the API. These constraints must be enforced on the token **after signature verification**, before authentication is accepted:

```java
static OAuth2TokenValidator<Jwt> applicationClaimsValidator() {
    return jwt -> {
        Object tenant = jwt.getClaims().get("tenant_id");

        if (!(tenant instanceof String value) || value.isBlank()) {
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "tenant_id is required and must be a nonblank string",
                    null
                )
            );
        }

        List<String> audiences = jwt.getAudience();
        if (audiences == null || !audiences.contains("orders-api")) {
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "audience is not accepted",
                    null
                )
            );
        }

        return OAuth2TokenValidatorResult.success();
    };
}
```

This is a **utility method** to place inside the configuration class or a shared helper class. Because it avoids unsafe casts on an unchecked claim type, **missing**, **number**, **boolean**, **array**, **object**, and **blank string** values all yield a clean validator failure.

When combining with standard validators, be sure to preserve **the issuer and timestamp validators** instead of accidentally replacing them with only the custom validator:

```java
static OAuth2TokenValidator<Jwt> allValidators() {
    return new DelegatingOAuth2TokenValidator<>(
        JwtValidators.createDefaultWithIssuer(
            "https://issuer.example.test"),
        applicationClaimsValidator()
    );
}

@Bean
JwtDecoder jwtDecoder(RSAPublicKey trustedIssuerPublicKey) {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withPublicKey(trustedIssuerPublicKey).build();

    decoder.setJwtValidator(allValidators());
    return decoder;
}
```

In production, `trustedIssuerPublicKey` must come from proper trust/issuer/JWKS configuration; never pull a public key supplied by the incoming request itself to "verify" it. The `JwtDecoder` snippet above shows how to attach validators when the application manages the public key directly; the next section creates a **dedicated test key** and overrides the bean in tests.

If the application already uses `issuer-uri`, `jwk-set-uri`, or a Boot-created `JwtDecoder`, declaring your own bean can alter auto-configuration behavior. Attach validators to the real decoder according to your project's design. Never disable signature verification just to write a claim test.

**Regarding error messages:** the application can record error codes and detailed reasons in controlled logs, while HTTP 401 should primarily be asserted via status code and an appropriate `WWW-Authenticate` header. Do not depend on the entire detailed error string because formatting can vary across versions and internal security structure should not be leaked unnecessarily.

## 5. Real Token Test Fixture: Self-Signed RSA, Verified by Public Key

To test the parser and signature without depending on the network or an identity provider, generate an RSA key pair **used only in tests**. `JwtEncoder` signs with the private key; `NimbusJwtDecoder` verifies with the public key. Tokens sent in the `Authorization` header are processed by Spring Security as real bearer tokens.

The following example is a complete test configuration for cryptography and validators. Place `@TestConfiguration` inside the test class or in an explicitly imported test package:

```java
@TestConfiguration
class TestJwtCryptography {

    private static final String ISSUER =
        "https://issuer.example.test";

    @Bean
    KeyPair localTestKeyPair() throws NoSuchAlgorithmException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    @Bean
    JwtEncoder jwtEncoder(KeyPair localTestKeyPair) {
        RSAKey jwk = new RSAKey.Builder(
                (RSAPublicKey) localTestKeyPair.getPublic())
            .privateKey((RSAPrivateKey) localTestKeyPair.getPrivate())
            .keyID("test-rsa-key")
            .build();

        return new NimbusJwtEncoder(
            new ImmutableJWKSet<>(new JWKSet(jwk)));
    }

    @Bean
    @Primary
    JwtDecoder jwtDecoder(KeyPair localTestKeyPair) {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withPublicKey(
                (RSAPublicKey) localTestKeyPair.getPublic())
                .build();

        OAuth2TokenValidator<Jwt> appClaims = jwt -> {
            Object tenant = jwt.getClaims().get("tenant_id");
            if (!(tenant instanceof String value) || value.isBlank()) {
                return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "invalid tenant_id", null));
            }

            List<String> audiences = jwt.getAudience();
            if (audiences == null ||
                    !audiences.contains("orders-api")) {
                return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "invalid audience", null));
            }

            return OAuth2TokenValidatorResult.success();
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                appClaims
            )
        );
        return decoder;
    }
}
```

Notable imports:

- Java: `java.security.KeyPair`, `KeyPairGenerator`, `NoSuchAlgorithmException`, `interfaces.RSAPublicKey`, `interfaces.RSAPrivateKey`, `java.util.List`.
- Spring Security: `org.springframework.security.oauth2.jwt.*`, `org.springframework.security.oauth2.core.*`, `org.springframework.security.oauth2.core.validator.*`.
- Nimbus JOSE JWT: `com.nimbusds.jose.jwk.RSAKey`, `JWKSet`, `com.nimbusds.jose.jwk.source.ImmutableJWKSet`.
- Spring Test: `org.springframework.boot.test.context.TestConfiguration`, `org.springframework.context.annotation.Bean`, `org.springframework.context.annotation.Primary`.

Each initialization of the test context generates a fresh key pair. Never put test private keys into fixed test sources reused for production, and never copy production access tokens into logs or test snapshots. The `JwtEncoder` belongs to the test fixture; in production, **the resource server needs only verification key material**, never the issuer's private signing key.

### 5.1. Helper to Issue Signed Tokens with Varying Claim Shapes

```java
private String signedToken(
        Object tenantId,
        String scope,
        Instant issuedAt,
        Instant expiresAt
) {
    JwtClaimsSet.Builder claims = JwtClaimsSet.builder()
        .issuer("https://issuer.example.test")
        .subject("alice")
        .audience(List.of("orders-api"))
        .issuedAt(issuedAt)
        .expiresAt(expiresAt);

    // null simulates completely omitting the tenant_id claim.
    if (tenantId != null) {
        claims.claim("tenant_id", tenantId);
    }
    if (scope != null) {
        claims.claim("scope", scope);
    }

    JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
        .keyId("test-rsa-key")
        .build();

    return jwtEncoder.encode(
        JwtEncoderParameters.from(header, claims.build())
    ).getTokenValue();
}

private String activeToken(Object tenantId, String scope) {
    Instant now = Instant.now();
    return signedToken(
        tenantId, scope, now.minusSeconds(5), now.plusSeconds(300));
}
```

The Java snippets in this section are meant to live in a **test class with an `@Autowired JwtEncoder jwtEncoder` field**. With `tenantId = null`, the helper omits the claim; with `tenantId = 42`, it emits a JSON number (wrong type under the contract); with `tenantId = "tenant-a"`, it emits a valid string value. All remain RSA-signed so claim errors are not masked by signature errors.

Testing real tokens is different from taking JSON, Base64-encoding it, and appending a dummy signature. **A valid-looking payload does not prove a valid signature**.

## 6. MockMvc: Separating Authentication Errors from Authorization Errors Over HTTP

Suppose the project has `ApiSecurityConfig` and `OrderController` as in section 4. We use `@SpringBootTest` to boot the security chain and import the test fixture to swap in the key source and decoder. Core of the test class:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(TestJwtCryptography.class)
class RealJwtServletTest {

    @Autowired MockMvc mvc;
    @Autowired JwtEncoder jwtEncoder;

    // Place signedToken(...) and activeToken(...) from section 5.1 here.

    private ResultActions withBearer(String token) throws Exception {
        return mvc.perform(
            get("/api/orders/42")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
        );
    }

    @Test
    void missingBearerIs401() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingTenantClaimIs401() throws Exception {
        withBearer(activeToken(null, "orders:read"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void numericTenantClaimIs401() throws Exception {
        withBearer(activeToken(42, "orders:read"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void blankTenantClaimIs401() throws Exception {
        withBearer(activeToken("  ", "orders:read"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void malformedCompactJwtIs401() throws Exception {
        withBearer("abc.def")
            .andExpect(status().isUnauthorized());
    }

    @Test
    void invalidSignatureIs401() throws Exception {
        String valid = activeToken("tenant-a", "orders:read");
        String[] segments = valid.split("\\.");

        // Keep header/payload, replace signature with invalid bytes.
        String invalidSignature = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(new byte[256]);

        withBearer(
            segments[0] + "." + segments[1] + "." + invalidSignature)
            .andExpect(status().isUnauthorized());
    }

    @Test
    void expiredTokenIs401() throws Exception {
        Instant now = Instant.now();

        String expired = signedToken(
            "tenant-a",
            "orders:read",
            now.minusSeconds(900),
            now.minusSeconds(600)
        );

        withBearer(expired).andExpect(status().isUnauthorized());
    }

    @Test
    void validTokenWithoutRequiredScopeIs403() throws Exception {
        withBearer(activeToken("tenant-a", "profile"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validTokenWithScopeIs200() throws Exception {
        withBearer(activeToken("tenant-a", "orders:read"))
            .andExpect(status().isOk())
            .andExpect(content().string("order-42"));
    }
}
```

Key imports: `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Import`, `@Test`, `@Autowired`; `MockMvc`, `ResultActions`, `HttpHeaders`, `Instant`, `Base64`, `List`, `JwtEncoder`, `JwtClaimsSet`, `JwtEncoderParameters`, `JwsHeader`, `SignatureAlgorithm`; static imports `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.status`, and `content`. The two helpers from section 5.1 must be placed in the same test class, as noted in the comment.

**Prerequisites to run the example:** Spring Boot must detect the `@SpringBootApplication` entry point, the security chain bean must load into the test context, the `GET /api/orders/42` endpoint must exist, and the fixture `JwtDecoder` must actually be the decoder used by the resource server. If the application already defines a `JwtDecoder` bean, `@Primary` on the fixture only sets bean precedence; confirm there is no inline filter-chain configuration bypassing bean selection. The tests require no internet access, JWK endpoint, or real issuer credentials.

One way to strengthen the assertion is to verify that `WWW-Authenticate` contains a Bearer challenge on 401 responses:

```java
withBearer(activeToken(42, "orders:read"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE,
        containsString("Bearer")
    ));
```

Check only the HTTP status code and stable header parts unless the application defines a strict contract for `error` / `error_description`. Detailed decoder error descriptions may be normalized or hidden by the framework.

### 6.1. The Same Valid Signature Can Yield 401, 403, or 200

All three tokens produced by `activeToken(...)` have a valid RSA signature, valid issuer, valid timestamps, and valid audience:

| Helper Call | Result | Reason |
|---|---|---|
| `activeToken(42, "orders:read")` | 401 | `tenant_id` claim has the wrong type so the validator rejects authentication |
| `activeToken("tenant-a", "profile")` | 403 | Authentication succeeds, but `SCOPE_orders:read` is missing |
| `activeToken("tenant-a", "orders:read")` | 200 | Both authentication and authorization succeed |

As a result, "wrong claim type" failures are never confused with "user lacks permissions." The test also proves that the claim validation rule is **wired into the HTTP route**, rather than sitting unused in a helper never called by the filter chain.

### 6.2. Testing Disallowed Algorithms and Unsigned Tokens

A JWS header specifying `alg=none` or an unapproved algorithm **does not make a token valid just because the payload contains valid claims**. A decoder configured with an RSA public key must reject unsigned tokens per policy.

You can construct a forged string with Base64URL-encoded header/payload, and since it is not signed with the private key, the expected result is an authentication failure. Never do something like this:

```java
// Wrong: inspecting the JSON payload or Base64URL string alone and treating it as a valid token.
String payload = "...";
assertThat(payload).contains("tenant_id");
```

The assertion above checks none of the compact structure, algorithm, signature, expiration, issuer, or audience. Likewise, never allow a token to supply its own public key via untrusted headers such as `jku`/`jwk` unless the application enforces a strictly controlled key policy.

### 6.3. When a Malformed Token Does Not Return 401 Over HTTP

Do not assume every "broken Authorization" input produces the same outcome. `Bearer abc.def` is typically accepted as a bearer credential and rejected by the decoder -> 401. However, if the header violates Bearer HTTP syntax, contains conflicting credentials, or a custom filter throws an exception, the framework may return `invalid_request` (sometimes 400) or a custom response. When writing tests, specify the **input contract**: "a bearer token is present, but the compact JWT is malformed" differs from "the Authorization header is syntactically invalid."

## 7. Testing the Decoder Directly: Separating Claim Failures from HTTP Wiring

HTTP integration tests prove the filter chain works; direct decoder unit/integration tests pinpoint **which validator** rejected the token:

```java
@Autowired JwtDecoder decoder;

@Test
void decoderRejectsNumericTenant() {
    String token = activeToken(42, "orders:read");

    assertThatThrownBy(() -> decoder.decode(token))
        .isInstanceOf(JwtException.class);
}

@Test
void decoderAcceptsValidTenant() {
    Jwt jwt = decoder.decode(
        activeToken("tenant-a", "orders:read"));

    assertThat(jwt.getClaimAsString("tenant_id"))
        .isEqualTo("tenant-a");
}
```

With AssertJ's `assertThatThrownBy`, the test does not depend on exact error messages. If you want to verify specific validator error codes and exception subclasses, check the contract of the Spring Security version your project uses; do not assume every parse, key, issuer, and claim failure throws the same subclass.

**Do not validate claims by catching exceptions in a controller.** If a token's claim is required by the authentication contract, reject it before the controller receives the request. If only a single endpoint requires that claim, you can enforce the rule at the authorization layer, but clearly specify 401/403 behavior and align tests with the chosen boundary.

## 8. Reactive: Same Real Token, Different Decoder and Test Client

Spring WebFlux uses `SecurityWebFilterChain` and `ReactiveJwtDecoder`, not Servlet's `HttpSecurity` or `JwtDecoder`:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveApiSecurityConfig {

    @Bean
    SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }
}
```

For Reactive tests, provide a `ReactiveJwtDecoder` verifying with the same public key used by the test `JwtEncoder` to sign tokens:

```java
@Bean
ReactiveJwtDecoder reactiveJwtDecoder(KeyPair localTestKeyPair) {
    NimbusReactiveJwtDecoder decoder =
        NimbusReactiveJwtDecoder.withPublicKey(
            (RSAPublicKey) localTestKeyPair.getPublic())
            .build();

    OAuth2TokenValidator<Jwt> tenantValidator = jwt -> {
        Object tenant = jwt.getClaims().get("tenant_id");
        List<String> audience = jwt.getAudience();

        if (!(tenant instanceof String value) || value.isBlank()
                || audience == null
                || !audience.contains("orders-api")) {
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "claim contract failed",
                    null
                )
            );
        }
        return OAuth2TokenValidatorResult.success();
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(
                "https://issuer.example.test"),
            tenantValidator
        )
    );
    return decoder;
}
```

This snippet is a **Reactive fixture bean**. If an application has both WebFlux and Servlet configurations present, ensure the framework and test slices target the proper stack; never import both security chains into one test context expecting their beans to override each other cleanly.

`WebTestClient` can send real bearer tokens via the header:

```java
@Autowired WebTestClient webTestClient;

@Test
void numericTenantReturns401() {
    String token = activeToken(42, "orders:read");

    webTestClient.get()
        .uri("/api/orders/42")
        .headers(headers -> headers.setBearerAuth(token))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void validTenantMissingScopeReturns403() {
    String token = activeToken("tenant-a", "profile");

    webTestClient.get()
        .uri("/api/orders/42")
        .headers(headers -> headers.setBearerAuth(token))
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void validTenantWithScopeReturns200() {
    String token = activeToken("tenant-a", "orders:read");

    webTestClient.get()
        .uri("/api/orders/42")
        .headers(headers -> headers.setBearerAuth(token))
        .exchange()
        .expectStatus().isOk();
}
```

These test methods assume a WebFlux test context configured with the matching security filter chain, `ReactiveJwtDecoder`, endpoint, and `JwtEncoder` fixture. You can use `@SpringBootTest` + `@AutoConfigureWebTestClient` for a WebFlux application, or `@WebFluxTest` + `@Import` for the required beans. With `@WebFluxTest`, ensure the security chain and reactive decoder are loaded into the slice so tokens pass through the real authentication mechanism.

If the test runs with `@SpringBootTest(webEnvironment = RANDOM_PORT)`, `WebTestClient` sends real HTTP over the application port: the JWT must still be signed with a test key trusted by **the server**. Mock helpers for context-bound `WebTestClient` do not turn into server-side authentication just because the client invokes them.

**Implementation note:** `JwtEncoder` from `spring-security-oauth2-jose` can be used in both test styles to generate token strings. However, for decoding, Servlet uses `JwtDecoder` while Reactive uses `ReactiveJwtDecoder`; matchers, entry points, and statuses must still be verified against the active filter chain.

## 9. Why Do @WithMockUser, jwt(), and mockJwt() Miss Real Token Bugs?

`spring-security-test` offers powerful helpers for fast authorization tests:

```java
// Servlet: injects an Authentication that already has authorities.
mvc.perform(get("/api/orders/42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());

// Reactive: similarly, injects a mock JWT Authentication.
webTestClient
    .mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get().uri("/api/orders/42")
    .exchange().expectStatus().isOk();
```

Even after the application adds a validator requiring `tenant_id`, both tests above **can still PASS** because the helpers synthesize an authentication to test permissions without decoding a bearer token from the header. That is not a bug in `spring-security-test`; it reflects the distinct purpose of each test type.

| Technique | What It Tests | What It Does Not Prove |
|---|---|---|
| `@WithMockUser` | Access rules with mocked user/roles in SecurityContext | JWT compact parser, signature, issuer, audience, expiration |
| `SecurityContext`/`authentication(...)` | Permissions of a test-built `Authentication` | Whether a token can be decoded/verified from HTTP |
| Servlet `with(jwt())` | Mapping/authorization using a mocked `JwtAuthenticationToken` | Signature, algorithm, or claim validation by the real decoder |
| Reactive `mutateWith(mockJwt())` | Authorization with a mocked JWT authentication in a mock exchange | HTTP bearer path through `ReactiveJwtDecoder` |
| `oauth2Login()` | Behavior with a mocked OAuth2 authentication | Authorization-code callback and access token validation |
| `oidcLogin()` | Behavior with a mocked OIDC principal | ID Token signature, nonce, and real OIDC provider flow |
| Sending `Authorization: Bearer <real signed JWT>` | Parsing, verification, validation, authentication, and authorization over HTTP | Automatically proving all production integrations (JWKS network, rotation, clock skew, real issuer) |

When testing a **missing claim**, you must sign a real token **omitting that claim** and send it in the header. When testing a **wrong type**, you must sign a real token containing a claim whose JSON type violates the contract and verify the request is rejected at authentication. `with(jwt())` can still be used to test the "missing scope -> 403" branch quickly, but it does not replace real claim tests.

OIDC logins and JWT access tokens are not interchangeable either. `oidcLogin()` places an `OidcUser` into a mocked login session; it does not test a **bearer access token** meant for a resource server. OIDC ID Tokens and JWT access tokens have different purposes, audiences, and validation rules. Always test the exact token type accepted by the endpoint.

## 10. Claim Edge Cases Worth Adding to Tests

Your claim contract should be concrete before picking expected outcomes:

| Claim / Structure | Suggested Failure Cases | What to Verify |
|---|---|---|
| `sub` | Missing, `""`, number instead of string | If the application requires an identifying subject, add an explicit validator |
| `iss` | Missing or different from trusted issuer | Issuer validator must reject |
| `aud` | Does not contain API audience, missing, wrong type | Define the exact audience; accept standard string/array variants per spec |
| `exp` | Expired, wrong type, missing if required by app | Timestamp validator; account for clock skew and whether `exp` is mandatory |
| `nbf` | Not yet effective | Test offsets exceeding clock skew |
| `iat` | Too far in the future, absent if issuer omits it | Treat as an error only if application policy actually enforces it |
| `scope`/`scp` | Missing, wrong format, lacking required permission | Separate token format errors (401 if policy rejects) from missing authority (403) |
| `tenant_id` | Missing, `null`, `42`, `true`, `[]`, `{}`, `""` | Custom validator checking type and business contract |
| Compact JWT | 1 or 2 segments, broken base64url, invalid JSON | Decoder must reject without reaching the controller |
| JWS header | `alg=none`, unexpected algorithm, `kid` not in trust config | Allow only trusted algorithms/keys |
| JWS signature | Payload or signature modified after signing | Signature rejected |
| Valid token lacking permission | Valid tenant, scope `profile` | 403, avoiding confusion with 401 |

For instance, `"aud": "orders-api"` and `"aud": ["orders-api"]` are both valid per the JWT specification; if an application accepts only one representation due to issuer specifics, document that as a **custom policy** rather than calling the other standard variant malformed. For `scope`, RFCs and issuer implementations vary: inspect your converter rather than assuming a JSON array or string will always trigger an error.

### 10.1. Preventing Time-Based Tests from Flaking

Instead of setting `exp` just one second in the past and asserting 401, place expiration well outside the allowed clock skew. For example, set `exp = now - 10 minutes`, `iat = now - 15 minutes` in expired-token tests. To test exact `exp`/`nbf` boundaries, configure `JwtTimestampValidator` with an appropriate `Clock`/leeway per your library version's API; assert boundary outcomes only when clock and skew are deterministic.

### 10.2. Never Assume the Framework Catches Every Type Mismatch Out of the Box

Decoders and claim converters may coerce standard claims (like `aud`) into a consistent type or throw errors on unparseable values. For a custom claim like `tenant_id`, without a validator like the one in section 4.2, a token containing `42` is not guaranteed to yield 401 by default in Spring Security. Authentication might succeed, with failure occurring only later when business code casts the value.

Reliable design has two halves: **defining the contract** and **writing a failing test right at the boundary**. Never write a 401 assertion for a policy that was never implemented.

## 11. Staying Secure Around Issuers, Algorithms, Keys, and Error Details

A "real token" test is meaningful when its setup preserves security guarantees:

1. **Trusted keys/algorithms:** the decoder restricts allowed algorithms and key sources; it never accepts `alg=none` or arbitrary keys embedded in the token. Tests should include forged-signature cases.
2. **Explicit issuer and audience:** `iss` proves the expected issuing authority, `aud` proves the token is meant for the right API. Avoid checking only the signature.
3. **Timestamps:** enforce `exp`/`nbf`, account for clock skew, and explicitly decide whether missing `exp` is forbidden.
4. **Right token type:** an OIDC ID token used for login does not automatically substitute for an access token calling an API; distinguish bearer JWTs from opaque tokens.
5. **No leaked secrets:** use keys generated at test runtime, never commit production keys, and never print access tokens/secrets into test logs.
6. **No accidental privilege reuse:** a decoded token with the wrong authority must still get 403 at the protected endpoint.
7. **Safe error handling:** malformed input must never cause unhandled 500 exceptions; if a claim type causes a runtime error, validate/normalize it at the boundary.

Never write your own JWT verification logic by comparing Base64URL strings. Use `JwtDecoder` / `ReactiveJwtDecoder` and proper validators; use raw payload parsing only to *inspect* data, never as proof of authentication.

## 12. Hands-On Exercise: Complete Test Matrix

Suppose `GET /api/orders/42` enforces a contract with matching `iss`, `aud` containing `orders-api`, `tenant_id` as a nonblank string, and `SCOPE_orders:read`.

Create a test `JwtEncoder` and matching public key for the decoder, then run:

1. **No credential:** send GET without `Authorization` -> 401.
2. **Malformed compact JWS:** send `Authorization: Bearer abc.def` -> rejected by parser/decoder; verify 401 per default resource server behavior.
3. **Invalid signature:** generate a signed JWT and alter the signature -> 401.
4. **Expired:** sign a JWT with `exp` clearly in the past -> 401.
5. **Missing claim:** sign a JWT omitting `tenant_id` -> 401 via custom validator.
6. **Wrong claim type:** sign a JWT with `tenant_id = 42` or `tenant_id = []` -> 401 via custom validator.
7. **Wrong audience:** validly signed JWT whose `aud` lacks `orders-api` -> 401.
8. **Missing scope:** completely valid JWT carrying only `profile` -> 403.
9. **Happy path:** valid JWT with `orders:read` -> 200, controller returns data.
10. **Mock control:** test the same endpoint with `with(jwt())` or `mockJwt()` and the right authority -> passes authorization; note that this test does not verify any JWT string.

To analyze failures, record outcomes in three columns: **input token**, **rejecting layer**, and **HTTP status**. If a wrong-claim-type test unexpectedly returns 200 or 403, check whether the claim is actually validated in the decoder. If a completely valid token returns 401, check keys, issuer, audience, and timestamps before modifying authorization rules.

**Completion criteria:** Your test suite must clearly demonstrate three independent outcomes: **tokens failing the authentication contract are rejected (typically 401); authenticated tokens lacking permissions receive 403; authenticated tokens with required permissions reach the controller successfully (200)**. At least part of the suite must send **real signed Bearer tokens** over HTTP; mocked `@WithMockUser` or `jwt()` tests alone are insufficient to verify claim and JWT structure errors.
