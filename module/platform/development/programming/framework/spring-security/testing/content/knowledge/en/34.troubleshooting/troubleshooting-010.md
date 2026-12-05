# jwt Helper Makes Tests Pass Even When the Real Decoder or Converter Is Broken

In the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module, an especially dangerous testing trap occurs when a test using MockMvc's `jwt()` or WebTestClient's `mockJwt()` returns `200 OK`, yet a request carrying a **real Bearer JWT** fails with `401 Unauthorized` or `403 Forbidden`. There is no contradiction here. The helpers in `spring-security-test` are designed to place an **already-authenticated `Authentication`** into the test context so you can test permissions and application logic **after authentication**. They do not invoke `JwtDecoder`, do not verify signatures/`iss`/`aud`/`exp`, and can even bypass the `JwtAuthenticationConverter` that production uses to turn claims into authorities.

For **Servlet/MockMvc** and **Reactive/WebTestClient** applications, learners must know how to separate *testing authorization with a mock principal* from *testing real Bearer JWT ingestion*. This lesson builds a diagnostic workflow: reproduce a false-green test, prove which step was skipped, test the converter independently, send a **test-key-signed** token through the real decoder/filter, and verify HTTP `200/401/403` with zero data leaks.

## 1. Symptom: Mock JWT Succeeds While Real Bearer Fails

Suppose `GET /api/documents/{id}` must require authority `PERM_documents.read`. A system-issued JWT carries claims:

```json
{
  "iss": "https://issuer.test.invalid",
  "sub": "fixture-reader-42",
  "aud": ["documents-api"],
  "permissions": ["documents.read"],
  "exp": 1893456300,
  "iat": 1893456000
}
```

The Unix timestamps in this JSON only illustrate structure; do **not** use these literal values as valid JWT timestamps at arbitrary run times. In real integration tests, compute `iat`/`exp` relative to a controllable clock or `Instant.now()` well away from expiration boundaries.

A MockMvc test like this can turn green:

```java
mvc.perform(get("/api/documents/42")
        .with(jwt().jwt(token -> token
            .subject("fixture-reader-42")
            .claim("permissions", List.of("documents.read")))
            .authorities(new SimpleGrantedAuthority(
                "PERM_documents.read"))))
    .andExpect(status().isOk());
```

However, if the application configures `JwtAuthenticationConverter` to read the `scope` claim instead of `permissions`, a real JWT produces empty authorities or the wrong prefix, causing the URL rule to deny with **403**. The test above **fails to catch the bug** because `.authorities(...)` hardcoded the authorization outcome manually instead of letting the production converter compute it.

Similarly, if `JwtDecoder` has the wrong `issuer-uri`, fetches the wrong JWKS, trusts only an old key, rejects a valid algorithm, or lacks a required validator, a test using `jwt()` can still stay green. Only a test sending `Authorization: Bearer <signed-fixture-token>` exercises that decoding/validation path.

### Stages to Distinguish

```mermaid
flowchart TD
    A[HTTP Authorization: Bearer JWT] --> B[BearerTokenAuthenticationFilter or AuthenticationWebFilter]
    B --> C[JwtDecoder or ReactiveJwtDecoder]
    C --> D{Signature, issuer, timestamps, audience valid?}
    D -- No --> E[Authentication failure: typically 401]
    D -- Yes --> F[JwtAuthenticationConverter]
    F --> G[JwtAuthenticationToken + GrantedAuthority]
    G --> H{Authorized?}
    H -- No --> I[Access denied: typically 403]
    H -- Yes --> J[Controller / Service 200]

    M[MockMvc jwt() / WebTestClient mockJwt()] --> K[Mock JwtAuthenticationToken + fixture authorities]
    K --> H
```

This diagram shows testing logic and does not imply Servlet and Reactive classes share identical names. In Spring Security Servlet, `BearerTokenAuthenticationFilter` reads the Bearer header; in WebFlux, the reactive filter mechanism reads the bearer token and invokes `ReactiveJwtDecoder`. The common thread: mock helpers **bypass the segment from Bearer header through decoder and converter**, while still allowing authorization checks downstream.

## 2. Understanding the Contract of jwt() and mockJwt()

| Test utility | Where used | What is actually mocked | What is **not** proven |
| --- | --- | --- | --- |
| `jwt()` | `SecurityMockMvcRequestPostProcessors` in Servlet MockMvc | `JwtAuthenticationToken`/security context attached to request | Bearer header parser, `JwtDecoder`, signature and validators; real converter if authorities are supplied manually |
| `mockJwt()` | `SecurityMockServerConfigurers` in Reactive WebTestClient | JWT principal and authorities in reactive security context | `ReactiveJwtDecoder`, HTTP bearer authentication, and real converter |
| `@WithMockUser` | Spring Security Test | Regular username/roles principal | Does not create a `Jwt` principal, does not verify JWT |
| HTTP `Authorization: Bearer ...` | MockMvc through real filter or HTTP server | Sends token string through real processing path | Meaningful only if decoder/converter beans are not mocked/bypassed |

In many Spring Security versions, `jwt()`/`mockJwt()` have convenient default claims/authorities. **Do not rely on defaults to verify production mapping.** When a test needs a specific authority, declare it explicitly with `.authorities(...)`, while documenting clearly that it is a **post-authentication authorization test**.

For a real test to be meaningful, verify these conditions: the client request passes through the **real security filter chain**, the decoder bean is the implementation under test (or a test-key decoder still running signature/validators), the production converter is wired into the security DSL, and no mock-principal post-processor is attached to the same request.

## 3. Classifying Failures: 401 and 403 Point to Different Layers

| Symptom when sending real token | Likely root cause | Next check |
| --- | --- | --- |
| HTTP 401, invalid token signature | Public key/JWKS mismatch, tampered JWT, disallowed `alg` | Real decoder, test public key, JWT header, redacted error logs |
| HTTP 401, wrong issuer | Token `iss` differs from trusted issuer or validator mismatch | Issuer config and validation chain |
| HTTP 401, expired / not yet valid | `exp`/`nbf`, clock, clock skew | Check validator and test timestamps |
| HTTP 401, disallowed audience | **Only when app configures `aud` checks** | Verify audience validator is actually registered |
| HTTP 403 with authenticated JWT | Missing required authority or tenant/resource policy denial | `JwtAuthenticationConverter`, prefix, URL/method rules |
| HTTP 200 for a token that should be denied | Missing validation, wrong security chain, `permitAll` matcher, mocked decoder | Negative test with invalid Bearer token and no-access assertion |
| Mock JWT 200 yet real Bearer 403 | Mocked authorities differ from real converter output | Unit test converter independently and run signed-token HTTP test |
| Mock JWT 200 yet real Bearer 401 | Mock bypassed a failing decoder/validator | Run test-signed JWT through real decoder, check issuer/JWKS |

HTTP 401/403 are **common expectations** for OAuth2 Resource Server APIs using Bearer tokens. If an application defines a custom `AuthenticationEntryPoint`, `AccessDeniedHandler`, proxy, or error mapper, status codes may follow a custom contract. Even then, unauthenticated or under-privileged requests must **never access protected content**.

**Do not equate the two failure types:** a valid JWT missing a scope is an **authorization** error (typically 403); a JWT with a bad signature or wrong issuer is an **authentication** error (typically 401). If a test gets 401 when expecting 403, diagnose the decoder before editing the converter.

## 4. Illustrative Converter Bug: Wrong Claim Name or Wrong Prefix

Suppose the contract specifies the JWT contains `permissions: ["documents.read"]` and the endpoint requires `PERM_documents.read`. Proper converter:

```java
@Bean
JwtAuthenticationConverter documentsJwtConverter() {
    JwtGrantedAuthoritiesConverter granted =
        new JwtGrantedAuthoritiesConverter();
    granted.setAuthoritiesClaimName("permissions");
    granted.setAuthorityPrefix("PERM_");

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(granted);
    converter.setPrincipalClaimName("sub");
    return converter;
}
```

If a developer accidentally writes:

```java
granted.setAuthoritiesClaimName("scope");  // Wrong relative to contract.
granted.setAuthorityPrefix("SCOPE_");       // Wrong relative to URL rule.
```

then `JwtGrantedAuthoritiesConverter` fails to emit `PERM_documents.read`. Yet a test writing `jwt().authorities(new SimpleGrantedAuthority("PERM_documents.read"))` still passes because it **pre-supplied the conversion output manually**.

On the other hand, merely adding a `permissions` claim inside `jwt().jwt(...)` **does not guarantee** the production converter ran either. Many test helpers construct authentication directly from the test JWT or use a fixture default converter rather than invoking the converter bean wired into the real resource server.

### Separate the Three Contracts

1. **Claim parsing:** `JwtDecoder` produces a `Jwt` with properly typed claims after verifying signature and policy validators.
2. **Authority conversion:** `JwtAuthenticationConverter` converts the `Jwt` into an authentication with the right principal and authorities.
3. **HTTP authorization:** `SecurityFilterChain`/`SecurityWebFilterChain` blocks or allows requests based on the generated authorities.

Test each layer separately, and include at least one test **exercising all three layers** using a test-key-signed Bearer JWT.

## 5. Testing the Converter Directly: No HTTP Needed, Must Use Real Production Bean

To catch mapping bugs, first test the converter with a `Jwt` fixture matching the contract claims:

```java
@Test
void converterMapsPermissionsFromActualClaim() {
    Jwt jwt = Jwt.withTokenValue("fixture-not-a-real-token")
        .header("alg", "RS256")
        .subject("fixture-reader-42")
        .claim("permissions", List.of("documents.read", "documents.write"))
        .build();

    JwtAuthenticationConverter converter = documentsJwtConverter();
    AbstractAuthenticationToken authentication = converter.convert(jwt);

    assertNotNull(authentication);
    assertEquals("fixture-reader-42", authentication.getName());
    assertTrue(authentication.getAuthorities().contains(
        new SimpleGrantedAuthority("PERM_documents.read")));
    assertTrue(authentication.getAuthorities().contains(
        new SimpleGrantedAuthority("PERM_documents.write")));
    assertFalse(authentication.getAuthorities().contains(
        new SimpleGrantedAuthority("SCOPE_documents.read")));
}
```

In a real test, **inject the application's converter bean** with `@Autowired JwtAuthenticationConverter converter` (if declared as a bean) rather than instantiating a new converter in the test. The snippet above calls `documentsJwtConverter()` only to illustrate structure; the real test must exercise the converter **used by the DSL**. If the converter is built inline inside `SecurityFilterChain`, extract it to a bean or shared factory used by both production config and tests instead of creating a second converter with potentially divergent behavior.

Avoid asserting in this converter test that the JWT has a valid signature: `Jwt.withTokenValue(...)` builds only a **data object**; no JWS signature or cryptographic decoder is involved.

### Writing a Test That Guarantees a Misconfigured Converter Is Caught

```java
@Test
void wrongClaimNameProducesNoRequiredAuthority() {
    Jwt fixture = Jwt.withTokenValue("fixture")
        .header("alg", "RS256")
        .claim("sub", "fixture-reader")
        .claim("permissions", List.of("documents.read"))
        .build();

    JwtGrantedAuthoritiesConverter wrong =
        new JwtGrantedAuthoritiesConverter();
    wrong.setAuthoritiesClaimName("scope"); // Claim absent from fixture.
    wrong.setAuthorityPrefix("SCOPE_");

    assertFalse(wrong.convert(fixture).contains(
        new SimpleGrantedAuthority("PERM_documents.read")));
}
```

This test demonstrates the **root cause of the failure**, not acceptance of broken config. Your application's regression test must assert that the **production converter** emits the expected authority; when claim name or prefix is intentionally broken in config code, that regression test must turn red.

If mapping draws from multiple sources like `scope`, `scp`, `realm_access.roles`, or `permissions`, document the **issuer-committed token schema**. Never turn arbitrary claim strings into trusted authorities blindly; the converter should validate data types and prefixes per policy.

## 6. Servlet Configuration Ensuring the Real Converter Is Invoked

Example Servlet resource server allowing document reads only with `PERM_documents.read`:

```java
@Configuration
class DocumentsApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http,
            JwtAuthenticationConverter documentsJwtConverter)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("PERM_documents.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(jwt ->
                jwt.jwtAuthenticationConverter(documentsJwtConverter)))
            .build();
    }
}
```

This requires a `JwtDecoder` supplied by real or test configuration. If the project already wired a different converter inside `SecurityFilterChain`, declaring a new converter bean **does not automatically make the DSL use it**; wire it as shown above or via the equivalent mechanism. With multiple security chains, matchers and `@Order` also determine which chain handles requests.

A MockMvc suite **testing only post-authentication authorization** can continue using:

```java
@Test
void helperAuthorizesSuppliedAuthorities() throws Exception {
    mvc.perform(get("/api/documents/42")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("PERM_documents.read"))))
        .andExpect(status().isOk());
}

@Test
void helperRejectsOtherAuthorities() throws Exception {
    mvc.perform(get("/api/documents/42")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("PERM_profile.read"))))
        .andExpect(status().isForbidden());
}
```

These tests need a fixture controller returning valid responses and security filters actually enabled (`@SpringBootTest` + `@AutoConfigureMockMvc` or a MockMvc builder with `springSecurity()`). The two 200/403 results show the URL rule checks the test authentication's authorities; they **do not prove claim-to-authority mapping on real Bearer requests**.

## 7. Building a Test-Key-Signed JWT to Pass Through JwtDecoder

To test both the decoder and converter, send a **genuinely signed JWT string**. Use a dedicated test RSA key pair; pass the public key to the decoder and keep the private key solely for signing fixtures. Example decoder bean verifying signature, issuer, audience, and timestamps with configured validators:

```java
@TestConfiguration(proxyBeanMethods = false)
class TestJwtDecoderConfig {

    static final String ISSUER = "https://issuer.test.invalid";

    @Bean
    KeyPair fixtureRsaKeyPair() throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    @Bean
    @Primary
    JwtDecoder fixtureJwtDecoder(KeyPair fixtureRsaKeyPair) {
        RSAPublicKey publicKey =
            (RSAPublicKey) fixtureRsaKeyPair.getPublic();

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withPublicKey(publicKey).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);
        OAuth2TokenValidator<Jwt> audience =
            new JwtClaimValidator<List<String>>(
                JwtClaimNames.AUD,
                values -> values != null
                    && values.contains("documents-api"));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
        return decoder;
    }
}
```

This is **test configuration**—never include private keys or key-generation logic in production runtime. `JwtValidators.createDefaultWithIssuer(...)` checks the issuer and default validators (including timestamps per supported policy), while `JwtClaimValidator` adds audience verification per application contract. **Never assume audience is checked automatically** just because the decoder parses the `aud` claim. When testing near `exp`/`nbf` boundaries, control the validator clock according to your Spring Security version; the example below uses timestamps far from boundaries to prevent flakiness.

Signing an RS256 token with Nimbus JOSE + JWT (helper may declare `throws Exception` in the test class):

```java
String signFixtureJwt(KeyPair keyPair,
        String issuer,
        List<String> audiences,
        Instant issuedAt,
        Instant notBefore,
        Instant expiration,
        List<String> permissions) throws JOSEException {

    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .issuer(issuer)
        .subject("fixture-reader-42")
        .audience(audiences)
        .issueTime(Date.from(issuedAt))
        .notBeforeTime(Date.from(notBefore))
        .expirationTime(Date.from(expiration))
        .claim("permissions", permissions)
        .build();

    SignedJWT token = new SignedJWT(
        new JWSHeader.Builder(JWSAlgorithm.RS256)
            .type(JOSEObjectType.JWT)
            .build(),
        claims);
    token.sign(new RSASSASigner(
        (RSAPrivateKey) keyPair.getPrivate()));
    return token.serialize();
}
```

Types come from `java.security.*`, `java.security.interfaces.*`, `java.time.Instant`, `java.util.*`, `com.nimbusds.jose.*`, `com.nimbusds.jwt.*`, Spring Security OAuth2 JWT, and Spring Boot Test. These **plug into** a test class with an existing context; add imports matching your project's dependencies and version. Key pairs generated in tests are short-lived fixtures, never shared with deployed environments.

**Configuration note:** when using `@Primary JwtDecoder`, ensure the context does not have two qualified decoders causing ambiguity and that the security chain selects the decoder under test. If you want to test `issuer-uri`/`jwk-set-uri` and JWKS discovery itself, use an HTTP JWKS/provider stub instead of a direct public-key decoder; this example tests the **signature/validator/converter pipeline** with an explicit public key, not the discovery endpoint.

## 8. MockMvc with Real Bearer Token: Running Decoder and Converter Together

With `@SpringBootTest` and `@AutoConfigureMockMvc`, import `TestJwtDecoderConfig` so the app uses the signature-verifying fixture decoder while keeping production converter/authorization rules intact:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(TestJwtDecoderConfig.class)
class SignedJwtHttpSecurityTest {

    @Autowired MockMvc mvc;
    @Autowired KeyPair fixtureRsaKeyPair;

    @Test
    void signedJwtWithRequiredPermissionIsAccepted() throws Exception {
        Instant now = Instant.now();
        String token = signFixtureJwt(
            fixtureRsaKeyPair,
            TestJwtDecoderConfig.ISSUER,
            List.of("documents-api"),
            now,
            now.minusSeconds(5),
            now.plusSeconds(600),
            List.of("documents.read"));

        mvc.perform(get("/api/documents/42")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isOk());
    }
}
```

This test **does not use `.with(jwt())`**. The request flows through the header-parsing security filter, `JwtDecoder` verifies the JWS and claim validators, and the converter generates `PERM_documents.read`. If the production converter still uses the wrong claim name or prefix, this test **must fail with 403** despite the valid signature. If the decoder rejects the key or issuer, the test **must fail at the authentication layer**, typically 401.

In an app with a `GET /api/documents/42` controller, assert both the **expected response body** and that the service runs only when authorized, rather than only HTTP status. If the endpoint hits a database, use isolated fixtures to confirm no cross-tenant data leak occurs.

### Diagnosing When Signed-Token HTTP Returns 401

1. Check that the JWT has valid three-part compact JWS syntax and a well-formed Bearer header.
2. Check that the `alg` algorithm is permitted and the test public key matches the signing private key.
3. Check the token's issuer and `iss` validator; avoid mixing values from another realm/tenant.
4. Check `exp`, `nbf`, and clock skew; expired or not-yet-valid tokens are rejected before the converter runs.
5. Check the **configured** audience validator and whether `aud` contains the target API.
6. Verify no mock `JwtDecoder` or `jwt()` post-processor remains on the request testing the decoder.

### Diagnosing When Signed-Token HTTP Returns 403

1. Confirm the JWT was accepted by the decoder (distinct from the 401 branch).
2. Read the list of authorities on the authentication **inside the test request** via a test-only diagnostic endpoint/mode or direct converter test; never log raw JWTs.
3. Compare claim names `permissions`/`scope`/`scp` and value types (list vs. string) against the token contract.
4. Compare prefix and exact authority strings: `PERM_documents.read` differs from `SCOPE_documents.read` and `ROLE_documents.read`.
5. Check `hasAuthority`/`hasRole` rules, URL matchers, method security, and the selected security chain.
6. If a tenant/ownership policy exists, check it **after confirming the converter is right**.

## 9. Negative Matrix: Invalid Tokens Must Be Rejected at the Right Layer

| Test case | Fixture | Primary expectation |
| --- | --- | --- |
| Valid token, right permission | Signed with test RSA key, valid `iss`/`aud`/`exp` | 200 and contract body |
| Valid token, missing permission | Same key/issuer/audience, empty `permissions` claim | 403; protected business logic not called |
| Wrong-signature token | Signed with a key differing from decoder public key | 401; converter never succeeds |
| Tampered payload token | Claims altered after signing without re-signing | 401 due to invalid signature |
| Wrong-issuer token | `iss` differs from `TestJwtDecoderConfig.ISSUER` | 401 when issuer validator is active |
| Wrong-audience token | `aud` lacks `documents-api` | 401 when audience validator is active |
| Expired token | `exp` in the past well beyond skew | 401; does not reach URL authorization |
| Not-yet-valid token | `nbf` in the future well beyond skew | 401 |
| Missing Bearer header | No authentication | 401 with illustrative bearer entry point |
| Converter wrong claim/prefix | Validly signed token, `permissions` claim accurate | 403; **regression test must turn red** |

Do not combine multiple errors in one fixture: if a token has both a bad signature and a bad audience, a 401 test **does not prove** the audience validator ran. Keep a valid baseline and vary **exactly one condition** per case. On failed HTTP responses, verify controllers/repositories were not invoked or caused no side effects; 401/403 is worthless if data was mutated before authorization ran.

Short example for an expired token:

```java
@Test
void signedExpiredJwtIsRejectedByRealDecoder() throws Exception {
    Instant now = Instant.now();
    String expired = signFixtureJwt(
        fixtureRsaKeyPair,
        TestJwtDecoderConfig.ISSUER,
        List.of("documents-api"),
        now.minusSeconds(7_200),
        now.minusSeconds(7_100),
        now.minusSeconds(3_600),
        List.of("documents.read"));

    mvc.perform(get("/api/documents/42")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + expired))
        .andExpect(status().isUnauthorized());
}
```

The helper accepts `issuedAt`, `notBefore`, and `expiration` separately: this test sets `iat`/`nbf` in the past prior to `exp`, keeping timestamps consistent and well clear of clock skew. For future `nbf` tests, similarly keep `iat`/`exp` valid and satisfy all other validators so the failure stems solely from `nbf`.

## 10. WebFlux: mockJwt() Has the Same Limits; Use Real ReactiveJwtDecoder When Needed

In Reactive apps, the typical helper is:

```java
webTestClient.mutateWith(mockJwt()
        .jwt(token -> token
            .subject("fixture-reader-42")
            .claim("permissions", List.of("documents.read")))
        .authorities(new SimpleGrantedAuthority(
            "PERM_documents.read")))
    .get().uri("/api/documents/42")
    .exchange()
    .expectStatus().isOk();
```

This remains a **post-authentication authorization test with a mock JWT principal**. It does not invoke `ReactiveJwtDecoder` and can bypass the application's reactive converter as well.

WebFlux configuration reusing the same mapping logic via adapter:

```java
@Bean
SecurityWebFilterChain reactiveApiSecurity(ServerHttpSecurity http,
        JwtAuthenticationConverter documentsJwtConverter) {
    return http.authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.GET, "/api/documents/**")
                .hasAuthority("PERM_documents.read")
            .anyExchange().denyAll())
        .oauth2ResourceServer(oauth -> oauth.jwt(jwt ->
            jwt.jwtAuthenticationConverter(
                new ReactiveJwtAuthenticationConverterAdapter(
                    documentsJwtConverter))))
        .build();
}
```

Spring Security Reactive can also use a custom reactive converter directly instead of an adapter. Either way, ensure `ReactiveJwtDecoder` and the converter are actually attached to the selected `SecurityWebFilterChain`. A converter bean sitting in the context **unused by the security DSL** has no effect on requests.

For **HTTP requests via `WebTestClient`**, send a Bearer header:

```java
webTestClient.get().uri("/api/documents/42")
    .headers(headers -> headers.setBearerAuth(signedTestJwt))
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("document:42");
```

`signedTestJwt` must be signed with a test key trusted by the `ReactiveJwtDecoder` in the **server/application context**. With `WebTestClient.bindToApplicationContext(context)`, the client runs the real filter chain; with `bindToServer()`, test mock configurers **do not pass principals over the socket**, while the Bearer header is sent for real. When testing the converter/decoder, do not call `.mutateWith(mockJwt())` on the same request.

A Reactive test pair needs: (a) valid token, sufficient permission → 200 and right body; (b) valid token, missing permission → 403; plus bad-signature/issuer JWTs → 401. If services also use `@PreAuthorize`, enable `@EnableReactiveMethodSecurity` and call through the real bean proxy rather than mocking the service holding method security.

## 11. Debugging Test Context Configuration: Mocking the Wrong Bean Makes Bugs Disappear

The same app can be tested in multiple ways:

| Test context | Misleading setup | Verification |
| --- | --- | --- |
| `@WebMvcTest` controller slice | `JwtDecoder` mocked so context boots | Label strictly as controller/authorization test; add separate real-decoder integration test |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | `.with(jwt())` bypasses decoder; test stays 200 | Send Bearer header with test JWS, verify decoder/converter |
| `MockMvcBuilders.standaloneSetup(...)` | Security filters not loaded properly | Load filter chain + `springSecurity()` or use Spring Boot integration |
| `@WebFluxTest` | `@MockitoBean ReactiveJwtDecoder` only satisfies dependency | Do not treat `mockJwt()` as a decoder test |
| `WebTestClient.bindToController(...)` | Handler runs without full security WebFilters | Bind application context with `springSecurity()` or real server |
| Multiple `SecurityFilterChain`s | Matcher/`@Order` picks another chain | Inspect URL and active chain's filter/authorization policy |
| Custom converter bean | Bean exists yet DSL uses default converter | Wire bean into DSL, test authorities from real Bearer |
| Test disables security | `addFilters=false` or `permitAll` test config | Remove bypass, add anonymous 401 and under-privileged 403 |

On Spring Boot 3.4+ you may see `@MockitoBean` instead of `@MockBean`; changing annotations **does not turn a mocked decoder into a real decoder**. Check the bean's actual type and where it is injected. If security tests depend on a mocked decoder just to start the context, that is a **signal to split the two test kinds**: mock principals for authorization, real decoders for authentication.

### Bounded Observation Without Leaking Sensitive Data

In a test profile, enable Spring Security DEBUG logging to see which chain processed a request and whether authentication or authorization rejected it; never emit raw Bearer tokens, raw JWTs, Authorization headers, cookies, or keys. For converters, assert **normalized authority names** and authentication types rather than dumping full user claims. For signature/JWKS failures, log only the fixture issuer/`kid` and error category, never private keys or secrets.

## 12. A Strong Suite Must Turn "Red" When the Decoder or Converter Is Broken

One way to evaluate regression test strength is controlled *mutation* on a scratch branch:

1. Change `setAuthoritiesClaimName("permissions")` to `"scope"`. **Both the converter unit test and signed-token HTTP happy path must fail**, while `jwt().authorities(...)` tests may stay green. That directly proves the cause of false positives.
2. Change prefix `"PERM_"` to `"SCOPE_"`. Cases requiring `PERM_documents.read` must fail if testing the real converter.
3. Swap the decoder's public key to a different key. Tests sending JWTs signed by the old key **must receive 401**; mocked `jwt()` cannot catch this.
4. Temporarily drop issuer/audience validators **in an experimental fixture**. Negative wrong-`iss`/`aud` tests must turn red if you actually enforce that policy.
5. Temporarily switch the URL rule to `permitAll()`. Missing-permission cases must turn red; if not, tests are hitting the wrong rule or filter chain.

Never commit changes that intentionally weaken security. The purpose is proving the test suite catches the **right class of bugs**, not keeping validator-less code.

### Layering the Suite for Speed and Confidence

| Test layer | Data / setup | What it catches |
| --- | --- | --- |
| Unit converter | `Jwt` fixture with explicit claims | Wrong claim name, prefix, principal claim, authority mapping |
| Mock HTTP authorization | MockMvc `jwt()` / WebTestClient `mockJwt()` | URL/method policy, 200/403, post-authentication logic |
| Signed-JWT integration | Test public/private keys, real decoder/converter | Signature/issuer/audience/time + mapping + security filter |
| Real HTTP/server test (when needed) | Random port and test-signed Bearer token | HTTP serialization, socket filters, real server config |
| Database side-effect test | Isolated repository/database test | 401/403 leaves data untouched; 200 writes right data |

These layers **complement** rather than replace each other. Run unit converter and mock authorization tests frequently; keep at least one signed-token integration test in CI to catch miswired decoders/converters. If an app supports multiple issuers, tenants, or claim schemas, cover each contract to prevent tokens from one group being wrongly trusted in another.

## 13. Lab Exercise: Turning a False-Green Test into a Valuable Regression

Given a Spring Boot resource server with `GET /api/documents/{id}` requiring `PERM_documents.read` and a token contract using `permissions: ["documents.read"]`. Intentional bug: the converter uses claim `scope` or prefix `SCOPE_`.

1. **Reproduce the false green:** use `jwt().authorities(PERM_documents.read)` in MockMvc, or `mockJwt().authorities(...)` in WebTestClient. Confirm authorized requests return 200, and explain why this does not prove the converter works.
2. **Test the converter:** construct a `Jwt` with the `permissions` claim and inject the **real** converter. Assert `PERM_documents.read` is generated. The test must be red while the config is broken.
3. **Fix wiring:** configure `JwtAuthenticationConverter` to read `permissions` with prefix `PERM_` and verify the resource server DSL uses that converter; for Reactive, wire the matching reactive converter/adapter.
4. **Test real signed Bearer:** generate a test RSA key pair, configure `NimbusJwtDecoder` with the public key plus issuer and audience validators, sign a JWS with the private key, and send `Authorization: Bearer ...` **without `jwt()/mockJwt()`**. Assert 200 and expected body.
5. **Four negative cases:** validly signed token lacking permission → 403; wrong signature → 401; wrong issuer → 401; wrong audience → 401 when audience validator is configured.
6. **Timestamps:** build an expired token outside clock skew → 401; when testing tight boundaries, control the validator clock rather than calling `Thread.sleep`.
7. **Multi-tenant:** keep the permission while changing the tenant claim; if policy enforces tenant isolation, the request must not read another tenant's document.
8. **Reactive:** repeat mock vs. real Bearer tests using `WebTestClient` and `ReactiveJwtDecoder`; verify the real security filter chain is selected.
9. **Assertion strength:** break the converter claim name again temporarily to verify signed-token and converter unit tests turn red while mock helper tests may stay green.
10. **Safe CI:** never use production private keys, real tokens, or live deployed IdPs; log only seeds, case IDs, error types, and non-sensitive fixture metadata.

### Completion Criteria

- Clearly explain why `jwt()`/`mockJwt()` can pass even when the production `JwtDecoder` or `JwtAuthenticationConverter` is broken.
- Include at least **one direct converter test** exercising the exact converter used by the DSL.
- Include at least **one test-key-signed Bearer token test** passing through the decoder, validators, converter, and URL security rule.
- Properly distinguish **401** (authentication) from **403** (authorization) per configured entry point/handler.
- Do not test signatures, `exp`, `nbf`, issuer, or audience using mock principals alone.
- Denied cases must not access data or trigger unauthorized protected side effects.
- The suite must fail when claim names, prefixes, keys, or validators are intentionally broken; do not test only the 200 happy path.

## Takeaways

**The `jwt()` and `mockJwt()` helpers test post-authentication logic, not `JwtDecoder` or the real converter.** If a test supplies `PERM_documents.read` via `.authorities(...)`, it can completely hide a mapping bug on the `permissions` claim; if tests only use mock JWTs, they will likewise miss bad signatures, issuers, audiences, or clock skew. In **SPRING_SECURITY_TESTING**, cleanly separate **mocked authority tests**, **converter claim-mapping tests**, and **real signed-JWT Bearer header tests**. Only when `200/401/403` cases pass through the real processing path with zero data leakage can the suite reliably guard your application against decoder/converter bugs that mock fixtures overlook.
