# Testing JWTs with Helpers and Supplementing with Real Signed-Token Cases

## 1. Problem: Authorization Tests Pass, Yet Real Tokens May Still Be Rejected

Suppose `GET /api/reports/42` requires a JWT bearer token carrying authority `SCOPE_reports:read`. A fast Spring Security test can be written as:

```java
mvc.perform(get("/api/reports/42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports:read"))))
    .andExpect(status().isOk());
```

This test is useful: it verifies **authorization rules once a `JwtAuthenticationToken` exists**. However, Spring Security Test's `jwt()` helper **does not sign a JWT, does not build an `Authorization: Bearer ...` header to run through a decoder, and does not verify RSA signatures, issuers, audiences, or expiration**. If the application's `JwtDecoder` configuration is broken, this test can still pass.

Conversely, sending a single self-signed token over HTTP and asserting 200 is not enough either. It can miss forged tokens, wrong audiences, expired tokens, or callers with a valid scope trying to read another tenant's data.

The topic **"Testing JWTs with Helpers and Supplementing with Real Signed-Token Cases"** belongs to the **Integrated Practice** chapter of the **SPRING_SECURITY_TESTING** module. The module goal is to verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet/Reactive stacks via `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC helpers, and allow/deny cases.

We will structure **two complementary testing layers**:

1. **Helper tests:** use `jwt()` (Servlet) or `mockJwt()` (Reactive) to construct an explicit authentication quickly and independently of cryptography.
2. **Signed-token tests:** mint JWTs **signed with a test private key**, send real Bearer headers, and let Spring Security's `JwtDecoder` or `ReactiveJwtDecoder` **genuinely verify** signatures and validators before creating an authentication.

After this lesson, you will be able to distinguish what each layer proves, generate test-only RSA keys, sign RS256 JWTs, test `iss`/`aud`/`exp`/`nbf`, scopes, and tenancy, and add **401/403/404/200** negative controls to avoid false greens.

## 2. Testing Map: From Request to Data

A JWT resource server typically processes requests as follows:

```mermaid
flowchart TD
    A["HTTP GET /api/reports/42"] --> B{"Authorization: Bearer token?"}
    B -->|No| C["401 Unauthorized"]
    B -->|Yes| D["Bearer Token Authentication Filter"]
    D --> E["JwtDecoder: JWS signature, exp/nbf, iss/aud"]
    E -->|Invalid| C
    E -->|Valid| F["JwtAuthenticationConverter"]
    F --> G["GrantedAuthority / SCOPE_reports:read"]
    G --> H{"Authorization rule"}
    H -->|Missing scope| I["403 Forbidden"]
    H -->|Sufficient scope| J["Controller / Service"]
    J --> K{"Valid tenant + owner?"}
    K -->|No| L["403 or 404 per policy"]
    K -->|Yes| M["200 and permitted data"]
```

The `jwt()` test helper typically **enters directly with an already-populated authentication**, bypassing decoder step `E` that real Bearer tokens must traverse. Hence, both test layers belong in the same quality strategy.

| What Needs Verification | `with(jwt())` / `mockJwt()` | Signed Bearer JWT + Real Decoder |
|---|---|---|
| `hasAuthority("SCOPE_reports:read")` rule | Yes, when test supplies authority | Yes |
| Claims handling in controller | Yes | Yes |
| HTTP filter chain attached | Possible, if test context configured properly | Possible, when HTTP runs through real filter chain |
| `Authorization: Bearer ...` header extraction | No | Yes |
| RS256 signature validity | No | Yes |
| Issuer `iss` valid | Skips decoder checks | Yes, if decoder configures validator |
| Audience `aud` valid | Skips decoder checks | Yes, if **audience validator is explicitly configured** |
| `exp` / `nbf` valid | Skips decoder checks | Yes, if timestamp validators are enabled |
| Mapping `scope` claim to authority | May be bypassed when `authorities(...)` is set explicitly | Yes, via the real authentication converter |
| JWKS endpoint over HTTP/TLS and key rotation | No | **Not yet**, if decoder uses an in-memory test public key |
| OAuth2 Login redirect/callback/ID Token | No | **No**; requires a separate OAuth2/OIDC suite |

**Key takeaway:** A validly signed JWT does not automatically grant sufficient permissions. Token authentication and data authorization are two separate layers.

## 3. Defining the API Contract Before Writing Tests

In this example, `GET /api/reports/{id}` enforces the following policy:

- The caller must send a verified **Bearer JWT**.
- The JWT is signed with RS256 using a trusted test-environment key.
- `iss` must equal `https://issuer.example.test`.
- `aud` must contain `reports-api`.
- The token must not be expired and must not have a future `nbf` timestamp.
- Authentication must hold `SCOPE_reports:read`.
- Claims `sub` and `tenant_id` must exist, be of the right type, and be non-blank.
- Data is returned only when the caller matches the **right tenant and owner**. This example uses 404 for out-of-scope documents so existence is not disclosed.

Sample data:

| Report ID | Tenant | Owner `sub` | Title |
|---|---|---|---|
| `42` | `alpha` | `alice` | `report-42-alpha` |
| `43` | `alpha` | `bob` | `report-43-alpha` |
| `52` | `beta` | `alice` | `report-52-beta` |

Two records owned by `alice` reside in **different tenants** so tests catch code that filters only by subject while forgetting tenant isolation.

### 3.1. Expected Output Matrix

| Request | Identity / Token | Result |
|---|---|---|
| GET `/api/reports/42` no Bearer | Anonymous | 401 |
| GET `/api/reports/42` | Valid JWT Alice/alpha, `reports:read` | 200 + `report-42-alpha` |
| GET `/api/reports/42` | Valid JWT Alice/alpha, only `profile` | 403 |
| GET `/api/reports/43` | Valid JWT Alice/alpha, `reports:read` | 404: Bob's report |
| GET `/api/reports/52` | Valid JWT Alice/alpha, `reports:read` | 404: Alice belongs to beta |
| GET `/api/reports/52` | Valid JWT Alice/beta, `reports:read` | 200 |
| GET `/api/reports/42` | JWT invalid signature | 401 |
| GET `/api/reports/42` | JWT wrong issuer | 401 |
| GET `/api/reports/42` | JWT wrong audience | 401 |
| GET `/api/reports/42` | JWT expired or future `nbf` | 401 |
| GET `/api/reports/42` | Valid JWT missing `tenant_id` | 403 per controller contract |

These statuses apply to the sample Bearer Resource Server configuration. Form-login or OAuth2 Client apps may redirect 302 for anonymous requests. For products with different object-disclosure policies, establish 403 vs. 404 consistently at the object level before writing tests.

## 4. Building the Sample Servlet App for Both Testing Layers

Use Java 17+, Spring Boot 3, and Spring Security 6 with Spring Boot-managed versions. This exercise targets Spring MVC/Servlet; the WebFlux counterpart is in section 11.

### 4.1. Dependencies

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Spring Boot's Resource Server starter brings in the required JWT/JOSE libraries via its BOM. `NimbusJwtEncoder` and `NimbusJwtDecoder` rely on Nimbus JOSE JWT integrated by Spring Security. When porting to another project, never pin an arbitrary JOSE version mismatched with Spring Boot.

### 4.2. Controller, Service, and Sample Data

```java
record ReportRow(
    long id, String tenantId,
    String ownerSubject, String title) {}

record ReportDto(long id, String title) {}

@Service
class ReportService {

    private final List<ReportRow> rows = List.of(
        new ReportRow(42L, "alpha", "alice",
            "report-42-alpha"),
        new ReportRow(43L, "alpha", "bob",
            "report-43-alpha"),
        new ReportRow(52L, "beta", "alice",
            "report-52-beta")
    );

    Optional<ReportDto> findVisible(
            long id, String tenant, String subject) {

        return rows.stream()
            .filter(row -> row.id() == id)
            .filter(row -> row.tenantId().equals(tenant))
            .filter(row -> row.ownerSubject().equals(subject))
            .map(row -> new ReportDto(row.id(), row.title()))
            .findFirst();
    }
}

@RestController
@RequestMapping("/api/reports")
class ReportController {

    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/{id}")
    ResponseEntity<ReportDto> get(
            @PathVariable long id,
            @AuthenticationPrincipal Jwt jwt) {

        if (jwt == null) {
            return ResponseEntity.status(
                HttpStatus.FORBIDDEN).build();
        }

        String subject = jwt.getSubject();
        Object tenantClaim = jwt.getClaim("tenant_id");

        if (subject == null || subject.isBlank()
                || !(tenantClaim instanceof String tenant)
                || tenant.isBlank()) {
            return ResponseEntity.status(
                HttpStatus.FORBIDDEN).build();
        }

        return reports.findVisible(id, tenant, subject)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

The example uses an immutable list to keep the focus on Spring Security. In real applications, push tenant/owner predicates into the repository query rather than loading everything and filtering in Java; after PUT/PATCH/DELETE, verify the **database did not change** on unauthorized requests.

Key imports: `java.util.List`, `java.util.Optional`, `@Service`, `@RestController`, `@RequestMapping`, `@GetMapping`, `@PathVariable`, `@AuthenticationPrincipal`, `org.springframework.security.oauth2.jwt.Jwt`, `ResponseEntity`, and `HttpStatus`.

### 4.3. SecurityFilterChain: Bearer JWT and Scope Rules

```java
@Configuration
@EnableWebSecurity
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }
}
```

Key imports: `HttpSecurity`, `SecurityFilterChain`, `HttpMethod`, `Customizer`, `SessionCreationPolicy`, `AbstractHttpConfigurer`, `@EnableWebSecurity`, `@Configuration`, and `@Bean`.

- `hasAuthority("SCOPE_reports:read")` enforces functional permission.
- `ReportService.findVisible(...)` enforces object-level data isolation.
- `oauth2ResourceServer().jwt()` activates the bearer filter and decoder for signed-token tests.
- `STATELESS` and disabling CSRF in this example apply strictly to stateless APIs using Bearer headers; browser cookies/sessions require dedicated CSRF policies.

Never add `permitAll()` to `/api/reports/**` just to get a test passing. If an unauthorized test returns 200, inspect the filter chain or rules immediately.

## 5. Layer 1: Fast Authorization Tests with the jwt() Helper

This is the layer prioritized to run continuously in CI. `SecurityMockMvcRequestPostProcessors.jwt()` lets you construct a `JwtAuthenticationToken` with custom `sub`, `tenant_id`, and authorities without generating RSA keys.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@Import(LocalJwtCryptoConfig.class)
class ReportJwtHelperMvcTest {

    @Autowired
    MockMvc mvc;

    private static RequestPostProcessor asReader(
            String subject, String tenant) {
        return jwt()
            .jwt(token -> token
                .subject(subject)
                .claim("tenant_id", tenant))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_reports:read"));
    }

    @Test
    void anonymousIsUnauthorized() throws Exception {
        mvc.perform(get("/api/reports/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readerCanReadOwnReport() throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(asReader("alice", "alpha")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.title")
                .value("report-42-alpha"));
    }

    @Test
    void authenticatedWithoutReadScopeIsForbidden()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(jwt()
                    .jwt(token -> token
                        .subject("bob")
                        .claim("tenant_id", "alpha"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void otherOwnerSameTenantIsNotVisible()
            throws Exception {
        mvc.perform(get("/api/reports/43")
                .with(asReader("alice", "alpha")))
            .andExpect(status().isNotFound());
    }

    @Test
    void sameSubjectOtherTenantIsNotVisible()
            throws Exception {
        mvc.perform(get("/api/reports/52")
                .with(asReader("alice", "alpha")))
            .andExpect(status().isNotFound());
    }

    @Test
    void missingTenantClaimIsForbidden()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(jwt()
                    .jwt(token ->
                        token.subject("alice"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reports:read"))))
            .andExpect(status().isForbidden());
    }
}
```

Static imports: `SecurityMockMvcRequestPostProcessors.jwt`, `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.status/jsonPath`. Other types: `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Import`, `@Autowired`, `@Test`, `MockMvc`, `RequestPostProcessor`, and `SimpleGrantedAuthority`.

`LocalJwtCryptoConfig` is created in section 6. It provides the decoder so the application can initialize Resource Server; **tests using `with(jwt())` do not pass through the decoder**.

### 5.1. Why Is .authorities(...) Set Explicitly?

`jwt().jwt(token -> token.claim("scope", "reports:read"))` sets a claim inside the mock JWT. However, when the test also passes `.authorities(...)`, you are directly injecting the **authorization outcome** without requiring `JwtGrantedAuthoritiesConverter` to derive that authority.

```java
.with(jwt()
    .jwt(token -> token.claim("scope", "profile"))
    .authorities(new SimpleGrantedAuthority(
        "SCOPE_reports:read")))
```

The snippet above **can be permitted** by `hasAuthority("SCOPE_reports:read")` even though the `scope` claim says `profile`. This intentional example shows how helper tests can skip real claim mapping. Never write such a test and declare "our scope converter is verified".

Sensible usage:

- When testing **controller/service authorization**, set authorities explicitly for speed and clarity.
- When testing **claim-to-authority mapping**, test the converter directly or send a real signed token so Spring Security runs the real converter.
- When using a custom converter, verify unexpected claims **do not** accidentally produce privileged authorities.

### 5.2. What Do Helper Tests Fail to Prove?

A `200` from `readerCanReadOwnReport()` **does not** prove:

- The token has a valid signature.
- The Bearer header was parsed.
- `iss` or `aud` was verified.
- `exp` and `nbf` were checked.
- The public key/JWKS endpoint is trusted and operational.
- Token revocation was checked.
- `scope` was mapped by Spring's converter from a real signed token.

A suite using only `@WithMockUser` leaves an even wider gap when controllers expect `@AuthenticationPrincipal Jwt`: a mock username/password principal does not have type `Jwt`. That is why this practice **adds Layer 2** rather than replacing Layer 1.

## 6. Layer 2: Building a Test RSA Key Pair and JwtEncoder/JwtDecoder

To test **RS256** signatures, generate an RSA key pair **strictly inside the test context**. The private key signs tokens only during tests; the decoder trusts only that pair's public key. Never use production keys, real client secrets, or real user tokens.

### 6.1. TestConfiguration Generating Keys at Context Startup

```java
@TestConfiguration(proxyBeanMethods = false)
class LocalJwtCryptoConfig {

    static final String ISSUER =
        "https://issuer.example.test";

    static final String AUDIENCE = "reports-api";

    @Bean
    KeyPair localRsaKeyPair() throws Exception {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    @Bean
    JwtEncoder jwtEncoder(KeyPair localRsaKeyPair) {
        RSAKey key = new RSAKey.Builder(
                (RSAPublicKey) localRsaKeyPair.getPublic())
            .privateKey(
                (RSAPrivateKey) localRsaKeyPair.getPrivate())
            .keyID("local-test-rsa")
            .build();

        return new NimbusJwtEncoder(
            new ImmutableJWKSet<>(new JWKSet(key))
        );
    }

    @Bean
    JwtDecoder jwtDecoder(KeyPair localRsaKeyPair) {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withPublicKey(
                (RSAPublicKey) localRsaKeyPair.getPublic())
                .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience() != null
                && jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Required audience is missing",
                        null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, audience));

        return decoder;
    }
}
```

Important imports:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPublicKey;
import java.security.interfaces.RSAPrivateKey;

import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;
```

**What this configuration means:**

- `JwtEncoder` holds the test private key to produce RS256 JWS tokens.
- `JwtDecoder` uses the public key to **verify signatures**.
- `JwtValidators.createDefaultWithIssuer(...)` includes issuer validation and standard validators such as timestamps.
- Audience **is not automatically enforced just because an issuer validator exists**, so the example adds a dedicated `OAuth2TokenValidator<Jwt>`.
- A token signed with a **different key**, different issuer, different audience, or expired timestamp must be rejected before reaching the controller.

`@TestConfiguration` must never be used as production configuration. Never feed a production Authorization Server's public key into tests to try signing tokens against it; never commit private keys or signed test tokens to git.

### 6.2. Why Avoid Hardcoded JWT Strings?

A three-part token pasted from elsewhere can expire, carry the wrong issuer, use a different algorithm, or mismatch signing keys. Generating keys and minting tokens right inside tests keeps runs deterministic and independent of production tokens.

Likewise, avoid "signing" JWTs with `alg: none`, disabling signature validation, or configuring a permissive decoder that accepts any token just to make positive tests pass. Doing so turns Layer 2 into a disguised mock.

### 6.3. Remember Clock Skew

Spring Security's default timestamp validators allow a small clock skew window. Therefore, when testing expired or future not-before tokens, set timestamps further away from `Instant.now()` than the configured skew rather than off by a single second. If the application injects a `Clock` for time-based tests, design around that clock and keep encoder/decoder consistent.

## 7. Helper Function Signing RS256 Tokens for Tests

Create a helper taking subject, tenant, scope, and timestamps, returning a **compact three-part JWT string**:

```java
private String signedToken(
        String subject,
        String tenant,
        String scope,
        String issuer,
        List<String> audiences,
        Instant issuedAt,
        Instant notBefore,
        Instant expiresAt) {

    JwtClaimsSet.Builder claims = JwtClaimsSet.builder()
        .issuer(issuer)
        .subject(subject)
        .audience(audiences)
        .issuedAt(issuedAt)
        .notBefore(notBefore)
        .expiresAt(expiresAt)
        .claim("scope", scope);

    if (tenant != null) {
        claims.claim("tenant_id", tenant);
    }

    JwsHeader header = JwsHeader
        .with(SignatureAlgorithm.RS256)
        .keyId("local-test-rsa")
        .build();

    return encoder.encode(
        JwtEncoderParameters.from(
            header, claims.build()))
        .getTokenValue();
}
```

Required imports: `JwtClaimsSet`, `JwtEncoderParameters`, `JwsHeader`, `SignatureAlgorithm`, `Instant`, `List`. `encoder` is an `@Autowired JwtEncoder encoder;` field on the test class.

To reduce boilerplate, add an overload for valid defaults:

```java
private String normalToken(
        String subject, String tenant, String scope) {
    Instant now = Instant.now();

    return signedToken(
        subject,
        tenant,
        scope,
        LocalJwtCryptoConfig.ISSUER,
        List.of(LocalJwtCryptoConfig.AUDIENCE),
        now.minusSeconds(10),
        now.minusSeconds(10),
        now.plusSeconds(300));
}
```

Pass the `scope` claim as a space-delimited string, such as `"profile reports:read"`. With default Spring Security Resource Server, `JwtGrantedAuthoritiesConverter` converts each scope into an authority prefixed with `SCOPE_`. If the app uses a custom converter, match tests against the real configuration rather than assuming the prefix always matches this example.

### 7.1. A Three-Part JWT Is Not Automatically Valid

Header and payload JSON can be Base64URL-decoded and read, **but readability does not imply verification**. JWS signature and validators must run before trusting `sub`/`tenant_id`/`scope`. Never extract tenant directly by decoding the payload in the controller and bypassing `JwtDecoder`.

## 8. Signed-Token Tests: Going Through the Bearer Header and Real JwtDecoder

Reuse `ReportController`, `ReportService`, and `ReportSecurityConfig` from section 4, **without calling `with(jwt())`**. Instead, send tokens signed by `JwtEncoder` from section 6.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@Import(LocalJwtCryptoConfig.class)
class SignedJwtReportMvcTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    JwtEncoder encoder;

    // Place signedToken(...) and normalToken(...)
    // from section 7 as instance helpers of this class.

    @Test
    void validSignedTokenCanAccessOwnedReport()
            throws Exception {
        String token = normalToken(
            "alice", "alpha", "reports:read");

        mvc.perform(get("/api/reports/42")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.title")
                .value("report-42-alpha"));
    }

    @Test
    void validSignedTokenMissingScopeGets403()
            throws Exception {
        String token = normalToken(
            "alice", "alpha", "profile");

        mvc.perform(get("/api/reports/42")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isForbidden());
    }

    @Test
    void validSignedTokenCannotReadOtherTenant()
            throws Exception {
        String token = normalToken(
            "alice", "alpha", "reports:read");

        mvc.perform(get("/api/reports/52")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isNotFound());
    }

    @Test
    void validSignedTokenForOtherTenantCanReadOwnReport()
            throws Exception {
        String token = normalToken(
            "alice", "beta", "reports:read");

        mvc.perform(get("/api/reports/52")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.title")
                .value("report-52-beta"));
    }

    @Test
    void anonymousGets401() throws Exception {
        mvc.perform(get("/api/reports/42"))
            .andExpect(status().isUnauthorized());
    }
}
```

In these tests, `.header("Authorization", "Bearer " + token)` supplies the HTTP credential. You can use `headers.setBearerAuth(token)` where the builder/callback supports it. Never attach `with(jwt())` at the same time in tests intended to prove the real decoder runs, as the helper could short-circuit authentication and **defeat the test's purpose**.

### 8.1. What Differs from the Helper Layer

When sending a Bearer header, Spring Security must:

1. Extract the token from the `Authorization` header.
2. Invoke the `JwtDecoder` injected from `LocalJwtCryptoConfig`.
3. Verify the signature with the public key plus `iss`, `aud`, and time validators.
4. Convert the `scope` claim into `SCOPE_reports:read` via the converter.
5. Evaluate the `hasAuthority(...)` rule.
6. Let the controller read subject/tenant from the accepted JWT.

Thus, signed-token tests catch bugs in steps that `with(jwt())` intentionally skips.

**Remaining limits:** `MockMvc` runs inside the test process without opening a TCP socket or testing TLS, reverse proxies, DNS, or JWKS discovery from an Authorization Server. It is an **integration test of the bearer filter and JWT decoder**, not E2E with an external IdP.

## 9. Negative Cases: Signature, Issuer, Audience, and Expiration

Testing only valid 200 tokens is insufficient. A decoder with missing validators would still accept invalid tokens; add tokens **purposefully crafted to fail**.

### 9.1. Wrong Issuer with Valid Signature

```java
@Test
void wrongIssuerIsRejectedWith401() throws Exception {
    Instant now = Instant.now();

    String token = signedToken(
        "alice", "alpha", "reports:read",
        "https://untrusted-issuer.example.test",
        List.of(LocalJwtCryptoConfig.AUDIENCE),
        now.minusSeconds(10),
        now.minusSeconds(10),
        now.plusSeconds(300));

    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + token))
        .andExpect(status().isUnauthorized());
}
```

The token is still signed with the test private key. What rejects it is the **issuer validator**, not the signature. If you omitted `JwtValidators.createDefaultWithIssuer(...)`, this test catches the configuration gap.

### 9.2. Wrong Audience with Valid Signature

```java
@Test
void wrongAudienceIsRejectedWith401() throws Exception {
    Instant now = Instant.now();

    String token = signedToken(
        "alice", "alpha", "reports:read",
        LocalJwtCryptoConfig.ISSUER,
        List.of("another-api"),
        now.minusSeconds(10),
        now.minusSeconds(10),
        now.plusSeconds(300));

    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + token))
        .andExpect(status().isUnauthorized());
}
```

`aud` must be validated by the resource server for its intended target. Checking only issuer and signature **is not** enough: an access token issued for a different API should never be accepted automatically.

### 9.3. Expired Token

```java
@Test
void expiredTokenIsRejectedWith401() throws Exception {
    Instant now = Instant.now();

    String token = signedToken(
        "alice", "alpha", "reports:read",
        LocalJwtCryptoConfig.ISSUER,
        List.of(LocalJwtCryptoConfig.AUDIENCE),
        now.minusSeconds(900),
        now.minusSeconds(900),
        now.minusSeconds(300));

    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + token))
        .andExpect(status().isUnauthorized());
}
```

Place `exp` **several minutes** in the past so the result does not depend on the decoder's small clock skew allowance.

### 9.4. Token Not Yet Valid According to nbf

```java
@Test
void notBeforeInFutureIsRejectedWith401()
        throws Exception {
    Instant now = Instant.now();

    String token = signedToken(
        "alice", "alpha", "reports:read",
        LocalJwtCryptoConfig.ISSUER,
        List.of(LocalJwtCryptoConfig.AUDIENCE),
        now,
        now.plusSeconds(600),
        now.plusSeconds(1200));

    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + token))
        .andExpect(status().isUnauthorized());
}
```

A token with a future `nbf` must be rejected despite a valid signature and scope. This test relies on `JwtValidators`'s default validators without mocking `Clock` or ThreadLocals.

### 9.5. Tampering with a Valid JWT's Signature

One deliberate way to produce an invalid signature is **altering a character in the signature segment** after signing:

```java
@Test
void tamperedSignatureIsRejectedWith401()
        throws Exception {
    String valid = normalToken(
        "alice", "alpha", "reports:read");

    String[] parts = valid.split("\\.");
    assertThat(parts).hasSize(3);

    String signature = parts[2];
    char replacement =
        signature.charAt(0) == 'A' ? 'B' : 'A';

    parts[2] = replacement + signature.substring(1);
    String forged = String.join(".", parts);

    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + forged))
        .andExpect(status().isUnauthorized());
}
```

The goal is to observe **the decoder rejecting a tampered token**, not to illustrate an attack technique. Alternatively, sign with a completely separate test key pair and send it to the decoder trusting only the original public key. Using a separate key also avoids depending on Base64URL string manipulation.

### 9.6. Valid Token Missing a Claim: Separating Authentication and Authorization

```java
@Test
void signedTokenWithoutTenantGets403() throws Exception {
    String token = normalToken(
        "alice", null, "reports:read");

    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + token))
        .andExpect(status().isForbidden());
}
```

Under the sample application contract, the decoder still accepts this token for **signature, issuer, audience, and timestamps**. The controller then denies it for missing `tenant_id`, returning **403**.

If system policy requires every access token to carry a tenant claim, you can add a **required-claim validator to `JwtDecoder`**. Then tokens missing `tenant_id` are rejected at authentication, typically returning **401** instead of 403. Align the policy and adjust tests accordingly.

## 10. Verifying the Converter: Scope Claims Are Not Automatically Authorities

In signed-token tests, we **do not use `.authorities(...)`**. Instead, the signed token carries:

```json
{
  "sub": "alice",
  "iss": "https://issuer.example.test",
  "aud": ["reports-api"],
  "scope": "profile reports:read",
  "tenant_id": "alpha",
  "exp": 1999999999
}
```

`exp` in the JSON block merely illustrates claim structure; actual tests use `Instant.now()` via the helper rather than this hardcoded timestamp.

By default, Spring Security uses `JwtGrantedAuthoritiesConverter`, reading `scope` or `scp` and producing `SCOPE_`-prefixed authorities. With `scope = "profile reports:read"`, we expect `SCOPE_profile` and `SCOPE_reports:read`.

If an application customizes it:

```java
JwtGrantedAuthoritiesConverter converter =
    new JwtGrantedAuthoritiesConverter();

converter.setAuthoritiesClaimName("permissions");
converter.setAuthorityPrefix("PERM_");
```

behavior changes. Do not assume the converter reads `scope` when production selects `permissions`. Test custom converters explicitly and send real signed bearer tokens through the real configuration.

### 10.1. A Test to Catch Broken Scope Mapping

In the example, send a validly signed token with `scope="profile"` and expect `403`. Then send a token with `scope="profile reports:read"` and expect `200`.

```java
@Test
void multipleScopesAreConvertedToAuthorities()
        throws Exception {
    String token = normalToken(
        "alice", "alpha", "profile reports:read");

    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + token))
        .andExpect(status().isOk());
}
```

This tests the **decoder + converter + rule** stack, unlike helper tests that manually attach `SCOPE_reports:read`. If tests only used `with(jwt().authorities(...))`, a broken converter mapping would stay hidden.

## 11. Reactive Counterpart: mockJwt First, Signed Bearer Second

In Spring WebFlux, Spring Security uses `SecurityWebFilterChain` and `ReactiveJwtDecoder`. The two-layer test structure is analogous, though APIs and security contexts differ from Servlet.

**Environment note:** The Reactive code below belongs to **a separate WebFlux application/test context**. Never load Servlet and Reactive controllers on the same route simultaneously, nor assume Spring Boot picks WebFlux when both Spring MVC and WebFlux are on the classpath.

### 11.1. WebFlux Security and Controller

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveReportSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(
                    HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .httpBasic(
                ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(
                ServerHttpSecurity.FormLoginSpec::disable)
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }
}

@RestController
@RequestMapping("/api/reports")
class ReactiveReportController {

    private final ReportService reports;

    ReactiveReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<ReportDto>> get(
            @PathVariable long id,
            @AuthenticationPrincipal Jwt jwt) {

        if (jwt == null) {
            return Mono.just(ResponseEntity
                .status(HttpStatus.FORBIDDEN).build());
        }

        String subject = jwt.getSubject();
        Object claim = jwt.getClaim("tenant_id");
        if (subject == null || subject.isBlank()
                || !(claim instanceof String tenant)
                || tenant.isBlank()) {
            return Mono.just(ResponseEntity
                .status(HttpStatus.FORBIDDEN).build());
        }

        return Mono.just(
            reports.findVisible(id, tenant, subject)
                .map(ResponseEntity::ok)
                .orElseGet(() ->
                    ResponseEntity.notFound().build()));
    }
}
```

Here `ReportService` uses an in-memory immutable list, keeping the call short and synchronous. With a Reactive database, replace it with a repository returning `Mono`/`Flux` and never call `block()` on the event loop.

### 11.2. ReactiveJwtDecoder with Test Public Key

In the separate WebFlux application's test configuration, reuse the test RSA key pair and `JwtEncoder` from section 6, replacing `JwtDecoder` with `ReactiveJwtDecoder`:

```java
@Bean
ReactiveJwtDecoder reactiveJwtDecoder(
        KeyPair localRsaKeyPair) {

    NimbusReactiveJwtDecoder decoder =
        NimbusReactiveJwtDecoder.withPublicKey(
            (RSAPublicKey) localRsaKeyPair.getPublic())
            .build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(
            LocalJwtCryptoConfig.ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience() != null
            && jwt.getAudience().contains(
                LocalJwtCryptoConfig.AUDIENCE)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token",
                    "Audience mismatch", null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            issuerAndTime, audience));
    return decoder;
}
```

To avoid loading an unnecessary synchronous `JwtDecoder` bean, separate key/encoder generation into a shared test config and declare **only `ReactiveJwtDecoder`** in the Reactive test context. Never ship test key beans to production.

### 11.3. WebTestClient: mockJwt()

```java
@Test
void mockJwtWithScopeCanReadReport() {
    client.mutateWith(mockJwt()
            .jwt(jwt -> jwt
                .subject("alice")
                .claim("tenant_id", "alpha"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports:read")))
        .get().uri("/api/reports/42")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.title")
        .isEqualTo("report-42-alpha");
}

@Test
void mockJwtWithoutScopeIsForbidden() {
    client.mutateWith(mockJwt()
            .jwt(jwt -> jwt.subject("bob"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_profile")))
        .get().uri("/api/reports/42")
        .exchange()
        .expectStatus().isForbidden();
}
```

These tests assume `client` is a `WebTestClient` configured against a **Reactive mock application context with a security chain**. When building manually:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();
```

`springSecurity()` here is the helper from `SecurityMockServerConfigurers`, not MockMvc's helper.

### 11.4. WebTestClient: Real Signed Bearer JWT

Use the same `JwtEncoder` and `normalToken(...)` helper to mint tokens (accessible inside the test class or fixture). **Do not call `mutateWith(mockJwt())`**:

```java
@Test
void signedTokenGoesThroughReactiveJwtDecoder() {
    String token = normalToken(
        "alice", "alpha", "reports:read");

    client.get()
        .uri("/api/reports/42")
        .headers(h -> h.setBearerAuth(token))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.title")
        .isEqualTo("report-42-alpha");
}

@Test
void reactiveDecoderRejectsExpiredToken() {
    Instant now = Instant.now();
    String expired = signedToken(
        "alice", "alpha", "reports:read",
        LocalJwtCryptoConfig.ISSUER,
        List.of(LocalJwtCryptoConfig.AUDIENCE),
        now.minusSeconds(900),
        now.minusSeconds(900),
        now.minusSeconds(300));

    client.get()
        .uri("/api/reports/42")
        .headers(h -> h.setBearerAuth(expired))
        .exchange()
        .expectStatus().isUnauthorized();
}
```

Use `@SpringBootTest(webEnvironment = MOCK)` + `@AutoConfigureWebTestClient` in the **WebFlux context**, loading the security chain and test keys/decoder properly. A controller-only `bindToController(...)` does not guarantee filters run.

`mockJwt()` passes through the mock server security context; signed-token requests send a Bearer header processed by `ReactiveJwtDecoder`. This distinction matters when debugging Reactive tests that pass locally while real Bearer requests return 401.

## 12. Adding a Live HTTP Layer to Verify a Real Server

`MockMvc` or `WebTestClient` bound to an application context **does not open a TCP socket**. When you need to verify HTTP server binding, serialization/network boundaries, and Bearer headers over a real port, use a `RANDOM_PORT` test.

Example for a **Servlet** app with the test keys and decoder from section 6:

```java
@SpringBootTest(
    webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(LocalJwtCryptoConfig.class)
class LiveJwtHttpTest {

    @Autowired
    TestRestTemplate http;

    @Autowired
    JwtEncoder encoder;

    // signedToken(...) / normalToken(...) as in section 7.

    @Test
    void signedBearerWorksOverLocalHttp() {
        String token = normalToken(
            "alice", "alpha", "reports:read");

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(token);

        ResponseEntity<ReportDto> response =
            http.exchange(
                "/api/reports/42",
                HttpMethod.GET,
                new HttpEntity<Void>(headers),
                ReportDto.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);

        assertThat(response.getBody())
            .isNotNull();

        assertThat(response.getBody().title())
            .isEqualTo("report-42-alpha");
    }

    @Test
    void anonymousIsRejectedOverLocalHttp() {
        ResponseEntity<String> response =
            http.getForEntity(
                "/api/reports/42", String.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }
}
```

`TestRestTemplate` from Spring Boot Test sends requests to the `RANDOM_PORT` server. Because both the test helper and decoder reside in the test context, this is a local **real signed-and-verified HTTP token test**; it still does not prove a production Authorization Server, reverse proxy, DNS, TLS, or JWKS network fetch works.

For WebFlux live HTTP, `WebTestClient.bindToServer()` or a `WebTestClient` auto-configured for a random port can send Bearer headers similarly. Never call `mutateWith(mockJwt())` assuming mock authentication travels over TCP to the server.

## 13. Remaining Limitations Even with Real Signed Tokens

There is an important difference between **"a real signed token minted by the test"** and **"a token issued by an Authorization Server in a production-like environment"**.

| What to Verify | Tests with Local RSA Key Pair | E2E Tests with Fake/Real IdP & JWKS |
|---|---|---|
| RS256 JWT signature | Yes | Yes |
| Resource Server decoder invoked | Yes | Yes |
| Issuer/audience/expiry validators | Yes when configured | Yes, per environment policy |
| Scope converter | Yes | Yes |
| HTTP Bearer parsing | Yes | Yes |
| JWKS URL, HTTP client, caching, and key rotation | No, decoder uses direct public key | Requires fake JWKS HTTP server or real IdP |
| OAuth2 client credentials and Token Endpoint | No | Requires separate flow/client integration tests |
| OAuth2 Login state/redirect URI | No | Requires separate authorization-code flow |
| OIDC ID Token nonce/UserInfo | No | Requires separate OIDC login validation |
| Opaque access token revocation | No | Requires separate introspection tests if using opaque tokens |
| Production TLS/proxy/gateway | No in mock/localhost HTTP | Requires matching test environment |

If production configures `issuer-uri` to fetch metadata/JWKS dynamically, local signed-token tests only cover what the test configures. To test discovery, timeouts, key-rotation caching, DNS, or TLS, use a **fake Authorization Server exposing metadata/JWKS endpoints** or a controlled integration environment. Never switch production to a hardcoded public key just because local testing is easier.

### 13.1. Key Rotation Is a Separate Branch

A production resource server may trust multiple public keys by JWS `kid` via JWKS. A single RSA key-pair test does not exercise:

- Unknown `kid` forcing a JWKS refresh.
- Expired JWKS cache or rotated keys.
- Revoked keys.
- Authorization Server returning 5xx or timing out.
- Policy restricting signing algorithms to approved ones.

Testing these paths requires an integration suite with a mock JWKS endpoint and controlled timing/caching. If a token cannot be verified because JWKS is unavailable, **never grant access from an unverified payload**.

## 14. Avoiding Practices That Invalidate Signed-Token Tests

### 14.1. Mixing a Signed Header with the jwt() Helper

```java
// DO NOT use for tests intended to verify signatures.
mvc.perform(get("/api/reports/42")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer " + forgedToken)
        .with(jwt().authorities(
            new SimpleGrantedAuthority(
                "SCOPE_reports:read"))))
    .andExpect(status().isOk());
```

This causes the post-processor to authenticate the request, so the forged Bearer token is no longer the authentication source being tested. **A real decoder test must never attach mock authentication**.

### 14.2. Creating a Decoder That Always Accepts Tokens

```java
// Do not use for a signed-token verification suite.
@Bean
JwtDecoder permissiveDecoder() {
    return token -> Jwt.withTokenValue(token)
        .header("alg", "RS256")
        .subject("alice")
        .claim("scope", "reports:read")
        .build();
}
```

This decoder constructs claims **without verifying signatures**. It is merely a stub even though tests send Bearer headers. If your test suite uses such a stub decoder, never claim JWT signatures were verified.

### 14.3. Testing Only 200 Without 401 and 403

`permitAll` or `@AutoConfigureMockMvc(addFilters=false)` can let positive 200 tests pass. Always pair them with anonymous 401 and authenticated missing-scope 403 **on the same URI and method** to catch bypassed security chains.

### 14.4. Conflating Token Errors with Permission Errors

- Invalid signature, issuer, audience, or expired token: authentication fails → **401** in the sample Bearer API.
- Valid token lacking `SCOPE_reports:read`: authentication succeeds, authorization fails → **403**.
- Valid token with scope but mismatched tenant: controller/service rejects → **403/404** per policy.
- Unreachable JWKS: does not prove token validity; HTTP status depends on decoder, exception handler, and setup — **never fall back to allowing access**.
- Anonymous form login may commonly receive **302**, not a universal 401 rule.

A 403 on a cookie/session POST may come from CSRF; when testing scopes on writes, manage CSRF cleanly to avoid confusion.

## 15. Organizing Fixtures and Isolating Test Cases

### 15.1. Never Use Production Keys or Tokens

Keys created in `LocalJwtCryptoConfig` must exist only in tests. Even without logging private keys, a **signed JWT** is still a bearer credential within the test server's scope; avoid printing it to logs or issue trackers if sensitive data is present. Use fake issuer `https://issuer.example.test`, audience `reports-api`, and mock tenants/users.

Never commit real PEM private keys to repositories. For exercises needing static key files, use a key pair **explicitly documented as a test fixture** and strictly barred from ever serving as a production trust anchor.

### 15.2. Ensuring Independence from Clock Drift and Test Order

- Base timestamps on `Instant.now()` near issuance, giving valid tokens `exp` comfortably in the future.
- Give expired tokens `exp` far enough in the past to exceed clock skew.
- Tests must not depend on JUnit ordering or a shared mutable `SecurityContextHolder`.
- Test classes sharing an application context can reuse the Spring context; the test key pair is created once per bean scope. If multiple keys are needed for rotation tests, scope fixtures cleanly instead of mutating shared beans.
- Avoid reusing one JWT across tests with different permissions: mint tokens per persona, scope, and tenant.

### 15.3. Do Not Confuse Stateful Login with Resource Servers

A JWT bearer resource server verifies each request independently rather than relying on a login session. `@WithMockUser` or `oauth2Login()`/`oidcLogin()` belong to different authentication models. Tests verifying `@AuthenticationPrincipal Jwt` should construct a matching `JwtAuthenticationToken` rather than using mock `UserDetails` and mistaking a missing tenant claim for a Resource Server bug.

If an application supports both OAuth2 Login and Bearer Resource Server across multiple filter chains, test **the exact route and chain** to avoid getting 302 from a login entry point instead of 401.

## 16. CI Regression Matrix

Separating fast tests from deeper integration tests helps CI catch authorization regressions early while still verifying real token acceptance and rejection.

| Suite | Tests | Evidence |
|---|---|---|
| Helper Servlet | Anonymous, missing authority, sufficient authority, different tenant/owner | HTTP rules and object access with mock `JwtAuthenticationToken` |
| Signed JWT Servlet | Valid RS256, invalid signature, issuer/audience, expired/nbf | Bearer filter + `JwtDecoder` + validators |
| Converter | `scope=profile` → 403, `scope=reports:read` → 200 | Claim mapping to `SCOPE_` |
| Reactive helper | `mockJwt()` 403/200 | Reactive authorization in mock exchange |
| Reactive signed JWT | Valid/expired Bearer | Real `ReactiveJwtDecoder` |
| Live HTTP | `RANDOM_PORT` with signed test token | Network HTTP server + JWT verification |
| Identity integration | Fake JWKS issuer/rotation | JWKS discovery/cache and trust boundary |
| Data isolation | Cross-tenant/cross-owner, mutations | No leakage or out-of-scope data writes |

### 16.1. Test Discovery and Reporting Are Part of the Pass Criteria

A green `./gradlew test` run does not prove signed-token tests executed if:

- Tests live in an `integrationTest` source set while CI only invokes `test`.
- `@Disabled` or JUnit tag filters exclude the suite.
- Resource Server tests lack an application context and are skipped.
- Jobs use `ignoreFailures`, `continue-on-error`, or scripts swallowing exit codes.
- Tests fail due to unready dependencies/containers yet the pipeline reports "PASS" without evidence.

Verify executed test counts in JUnit XML and classify **PASS / FAIL / BLOCKED** strictly per contract; unexecuted tests must never count as PASS.

### 16.2. Never Use Unit Mocks as an Excuse to Skip Live Token Suites

Helper tests are fast and cheap enough for every commit. Signed-token verification should run at least on every PR or critical release pipeline. When an app depends on a real IdP/JWKS, integrate a fake issuer/JWKS service in CI to eliminate external flakiness; run production-like E2E only in appropriate environments without real production tokens.

## 17. Troubleshooting: Mocks Pass, Yet Real Signed Tokens Return 401

When `ReportJwtHelperMvcTest` passes while `SignedJwtReportMvcTest` returns 401, check in order:

1. **Was the Bearer header actually sent?** Check for empty values or double prefixes like `Bearer Bearer ...`.
2. **Is mock authentication absent?** Remove `with(jwt())` / `mockJwt()` from the signed-token suite.
3. **Is the right `JwtDecoder` bean wired?** Check test context, bean overrides, and profiles.
4. **Does the signing key match the public key?** Encoder and decoder must share the same test key pair.
5. **Is the signing algorithm accepted?** This example uses RS256.
6. **Do issuer and audience match?** Signed tokens must satisfy configured validators.
7. **`exp`/`nbf`/clock skew?** Avoid expired or future tokens in positive tests.
8. **Does the converter map scopes accurately?** If status is 403, authentication typically succeeded yet the authority is missing.
9. **Did the right security chain match the route?** `@Order`, `securityMatcher`, `requestMatchers`, or path prefixes may route the request to another chain.
10. **Are there out-of-scope environmental issues?** When production uses a JWKS URL, DNS/TLS/HTTP or key caching may differ from local tests.

### 17.1. Typical Debugging Scenarios

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Helper test 200, signed test 401 | Wrong signature/issuer/audience/time; wrong decoder bean | Check keys and validators |
| Helper 200, signed 403 | `scope` claim not mapped to authority | Check `JwtGrantedAuthoritiesConverter` |
| Signed 200, wrong tenant still 200 | Service drops tenant condition | Test cross-tenant and query scoping |
| Signed invalid signature still 200 | Permissive decoder or `permitAll`/filters disabled | Run negative controls and inspect filters |
| JWT with different `aud` still 200 | Missing audience validator | Add validator and test signed wrong-audience token |
| Expired JWT still 200 | Missing timestamp validator or broken clock | Check `JwtValidators` and timestamps |
| `@WithMockUser` sees null `Jwt` | Wrong principal type | Use `jwt()` or signed token |
| Reactive `mockJwt` 200, live token 401 | Mock does not send HTTP credentials | Send Bearer header and inspect decoder |
| Test gets 404 despite valid reader | Missing route or fixture data | Positive control on exact URI and fixture |
| IdP infrastructure test fails | Unreachable JWKS/issuer endpoint | Do not disable validation; use a controlled fake IdP |

## 18. Integrated Hands-On Exercise

Build the sample application, then complete the cases in order:

1. **Basic mock helper:** Alice/alpha with `SCOPE_reports:read` reads ID 42 → 200 + expected body.
2. **Negative controls:** anonymous → 401; Bob with `SCOPE_profile` → 403.
3. **Object-level:** Alice/alpha cannot read Bob's 43 or Alice/beta's 52; Alice/beta reads 52 → 200.
4. **Key generation:** generate a 2048-bit RSA pair in tests only, configure `NimbusJwtEncoder` and `NimbusJwtDecoder` trusting its public key.
5. **Sign standard JWT:** mint RS256 with `iss`, `aud`, `sub`, `scope`, `tenant_id`, `iat`, `nbf`, `exp`.
6. **Send real Bearer:** pass the encoder's token via `Authorization` without `with(jwt())`; get 200 for Alice/alpha ID 42.
7. **Valid signature, wrong scope:** send `scope=profile` → 403.
8. **Wrong issuer:** same signing key, different issuer → 401.
9. **Wrong audience:** same signing key, different audience → 401.
10. **Expired:** past `exp` → 401.
11. **Not yet valid per nbf:** future `nbf` → 401.
12. **Invalid signature:** alter signature or sign with another test key → 401.
13. **Missing tenant claim:** cryptographically valid token without tenant → 403 per controller contract.
14. **Multiple scopes:** `scope="profile reports:read"` → 200; explain why helpers with explicit authorities skip testing the converter.
15. **Reactive counterpart:** use `WebTestClient.mutateWith(mockJwt())`, then send Bearer headers through `ReactiveJwtDecoder`.
16. **Live HTTP:** run `RANDOM_PORT` with a signed test token, confirming real HTTP transport.
17. **JWKS extension:** if possible, run a fake JWKS endpoint to test key rotation and untrusted keys.
18. **Suite mutation check:** temporarily switch `hasAuthority(...)` to `permitAll()` or swap in a permissive decoder stub; negative cases must fail. Revert before committing.

### Checklist Before Declaring JWT Integration Passed

- [ ] Includes both **allowed** and **denied** helper tests on the same URI and method.
- [ ] Real Spring Security filter chain is loaded in MockMvc/WebTestClient.
- [ ] Signed-token tests send **Bearer headers** without mock authentication.
- [ ] Encoder and decoder share consistent test keys, never production private keys.
- [ ] Invalid-signature test receives 401.
- [ ] Wrong-issuer test receives 401.
- [ ] Wrong-audience test receives 401 and decoder **includes an audience validator**.
- [ ] Past `exp` and future `nbf` tests receive 401.
- [ ] Valid scope vs. missing scope produce distinct 200/403 outcomes.
- [ ] Tenant and owner checks are verified rather than relying on scopes alone.
- [ ] Mock results are never misrepresented as JWKS/IdP E2E proof.
- [ ] No permissive decoder or `permitAll` remains in guarded suites.
- [ ] CI actually executes signed-token tests and inspects JUnit reports.

**Completion criteria:** The test suite must prove **two distinct yet complementary truths**. First, when the app receives a `JwtAuthenticationToken` with selected authorities, `SecurityFilterChain` and resource logic return **200/403/404** per policy. Second, when a client sends an **RS256 JWT signed with a test private key** via `Authorization: Bearer ...`, Spring Security verifies signature, issuer, audience, and timestamps using a **real decoder** and converts scopes into authorities before authorization: valid authorized tokens get **200**, authenticated tokens lacking permission get **403**, and invalid tokens get **401**. Clearly report the scope of mock-context, local signed-token integration, and live HTTP/JWKS/IdP tests so claims never exceed what was verified.
