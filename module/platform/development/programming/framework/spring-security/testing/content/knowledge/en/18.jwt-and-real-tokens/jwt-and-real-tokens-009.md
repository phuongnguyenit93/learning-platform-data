# JWK Set, `kid` Selection, and Key Rotation in Test Infrastructure

> **Chapter:** JWT and Real Tokens  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive; specifically, test JWTs **signed with real test keys**, verified by `JwtDecoder`, and selected by `kid` from a mocked JWK Set (JWKS).

A resource server must not accept a JWT just because the token has three dot-separated segments, a valid `sub`, or the expected `scope` claim. It must verify the signature, approved algorithm, validity window, issuer, audience (if required by the system), and finally endpoint access permissions. When an identity provider rotates signing keys, the system must also select the right public key from the JWKS and tolerate an overlap period where two keys coexist.

This lesson builds reproducible test infrastructure: generating two dedicated RSA key pairs for tests, serving a JWKS containing only public keys, signing JWTs with private keys, sending `Authorization: Bearer` headers to the application, and then updating the JWKS payload to verify `kid` selection, cache refresh cycles, and key rotation behavior.

## 1. Foundational Concepts to Distinguish

### 1.1. JWT, JWS, JWK, and JWK Set

| Concept | Role | What to Verify |
| --- | --- | --- |
| JWT | Token format carrying claims such as `iss`, `sub`, `aud`, `exp`, `scope` | Claims conform to application policy |
| JWS | Signing mechanism, usually producing a three-part JWT `header.payload.signature` | Signature verifies under an approved algorithm and key |
| JWK | JSON representation of a key, e.g., an RSA public key with `kty`, `n`, `e`, `kid` | Key has the right type, usage, and parameters |
| JWKS | JSON containing a `keys` array of multiple JWKs | Decoder finds the active issuing key and handles key rotation |
| `kid` | Key ID in the JWS header hinting which key to pick from the JWKS | ID matches the right key, and unknown IDs or rotated keys are handled properly |
| `alg` | JWS algorithm declared in the header, e.g., `RS256` | Decoder accepts only algorithms configured as trusted |

Example JWKS structure (`…` indicates shortened data, **not usable keys**):

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-2026-01",
      "alg": "RS256",
      "n": "base64url-public-modulus-…",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-2026-02",
      "alg": "RS256",
      "n": "base64url-new-public-modulus-…",
      "e": "AQAB"
    }
  ]
}
```

A JWT might have a header like:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-2026-02"
}
```

**Core point:** `kid` lives in a header supplied by the token sender; it is **not trusted** before signature verification. The decoder uses `kid` as a hint to locate a matching public key in a **pre-configured trusted** JWKS source, then uses that key to verify the signature. `kid` does not by itself prove token validity, does not replace `iss`, `aud`, `exp`, `nbf` checks, and does not grant access permissions.

### 1.2. Key Selection and Verification Flow

```mermaid
flowchart TD
    A["GET /api/orders<br/>Authorization: Bearer JWT"] --> B["BearerTokenAuthenticationFilter<br/>or WebFlux authentication filter"]
    B --> C["Read JWS header: alg, kid"]
    C --> D["JwtDecoder / ReactiveJwtDecoder"]
    D --> E["Fixed JWKS source<br/>(with cache)"]
    E --> F{"Found valid key<br/>matching kid, kty, alg…?"}
    F -->|No| G["Authentication failure → 401"]
    F -->|Yes| H{"Verify signature"}
    H -->|Invalid| G
    H -->|Valid| I{"Check iss, timestamps,<br/>aud if configured"}
    I -->|Invalid| G
    I -->|Valid| J["Map scope/authority"]
    J --> K{"Sufficient endpoint permissions?"}
    K -->|No| L["403 Forbidden"]
    K -->|Yes| M["Controller → 200 OK"]
```

In practice, JWK selection criteria also depend on the implementation and key metadata (`kty`, `use`, `key_ops`, `alg`). Never assume the library will always pick "the first element with a matching `kid`"; a JWKS must avoid ambiguous or colliding IDs. Exact check ordering also depends on the active filter chain and decoder.

**Security note:** A resource server's JWKS needs only **public keys**. Private keys belong strictly on the token-issuing side, even in tests. Never put private keys in HTTP responses, logs, or published fixtures. A JWS-signed JWT does not encrypt its payload: anyone receiving the token can read the claims after Base64URL decoding.

## 2. Choosing the Right Test Level in Spring Security

In `SPRING_SECURITY_TESTING`, learners can use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and JWT/OAuth2/OIDC helpers. However, each tool proves a different scope:

| How User/Token Is Supplied | Runs Application Authorization? | Reads Bearer Header and Selects JWKS? | Verifies Real RSA/ECDSA Signature? |
| --- | --- | --- | --- |
| `@WithMockUser` / `user()` | Possibly, if filter chain and integration setup are active | No | No |
| `jwt()` (MockMvc) or `mockJwt()` (WebTestClient) | Possibly | No | No |
| Bearer header + mock `JwtDecoder` | Yes | Handles bearer token, but does not fetch real keys via decoder | No |
| **Bearer header + real decoder + JWKS stub + real signed JWT** | **Yes** | **Yes** | **Yes** |
| Bearer header + real identity provider | Yes | Yes | Yes, but depends on external infrastructure |

`jwt()` is very useful when you only need to test a specific permission, for example:

```java
mockMvc.perform(get("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

However, the test above pre-constructs a `JwtAuthenticationToken`, so it **cannot catch** `kid` bugs, JWKS caching issues, bad signatures, wrong key-server URLs, disallowed algorithms, or a decoder unable to fetch keys. To prove those behaviors, you must send a real signed JWT via the Bearer header and keep the real `JwtDecoder`.

## 3. Designing Reliable JWT Test Infrastructure

We simulate a resource server exposing `GET /api/orders`. Users must hold the `SCOPE_orders:read` authority; tokens come from issuer `https://issuer.example.test/tenant`; and the JWKS is served over an HTTP server bound to loopback without calling any real identity system.

```mermaid
flowchart LR
    T["JUnit + MockMvc"] -->|Bearer: RS256-signed JWT| A["Spring Boot Application"]
    A --> F["Real SecurityFilterChain"]
    F --> D["Real NimbusJwtDecoder"]
    D -->|GET /jwks.json| W["MockWebServer<br/>Mutable JWKS"]
    K["Private RSA key<br/>tests only"] -->|Signs JWT| T
    P["Public RSA keys"] -->|Exposes JWKS| W
    F -->|Has SCOPE_orders:read| C["/api/orders"]
```

Fixture principles:

1. **Generate dedicated test keys**; private keys never go into the JWKS. Use at least 2048-bit RSA for `RS256` examples.
2. **Keep the application's filter chain** and real Resource Server configuration. Mock only the HTTP endpoint serving the JWKS.
3. **Issue real signed JWTs** with specific `kid`, `iss`, `exp`, and appropriate permissions.
4. **Serve a dynamic JWKS** to simulate the key-transition phase.
5. **Shut down the HTTP server after tests**, use no production issuers or keys, and require no internet access.

### 3.1. Dependencies and Servlet Configuration

Gradle example with Spring Boot 3.x and Spring Security 6.x:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

Nimbus JOSE + JWT usually comes transitively via the Resource Server starter; avoid adding a separate conflicting version unnecessarily. Illustrative endpoint configuration:

```java
@Configuration
class ApiSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }
}

@RestController
class OrdersController {
    @GetMapping("/api/orders")
    List<String> orders() {
        return List.of("order-001");
    }
}
```

The example disables CSRF because this demo API accepts only Bearer tokens in headers and does not rely on session cookies for authentication. For applications using cookie-based sessions or endpoints exposed to CSRF risk, **do not copy this choice blindly**; preserve the application's CSRF policy and test it separately.

Spring Boot can auto-configure `JwtDecoder` from:

```properties
spring.security.oauth2.resourceserver.jwt.issuer-uri=https://issuer.example.test/tenant
spring.security.oauth2.resourceserver.jwt.jwk-set-uri=http://localhost:<dynamic-port>/jwks.json
```

`<dynamic-port>` here is a placeholder filled in from the mock server when tests run. Specifying both `issuer-uri` and `jwk-set-uri` uses the known JWKS endpoint without calling OIDC/OAuth2 discovery on the issuer at startup, while still enforcing the `iss` claim under the standard configuration. If the application defines its own `JwtDecoder` or custom validators, test that exact bean since auto-configuration may back off.

### 3.2. Generating RSA Keys, Public JWKS, and Real Signed JWTs

The following example uses Nimbus. `newKey` generates two distinct private keys, `jwks` exports only public keys, and `signedToken` signs tokens with a private key and sets `kid` in the JWS header:

```java
static final String ISSUER = "https://issuer.example.test/tenant";
static final RSAKey KEY_OLD = newKey("signing-2026-01");
static final RSAKey KEY_NEW = newKey("signing-2026-02");

static RSAKey newKey(String kid) {
    try {
        return new RSAKeyGenerator(2048)
            .keyID(kid)
            .generate();
    } catch (JOSEException e) {
        throw new IllegalStateException("Cannot create test RSA key", e);
    }
}

static String jwks(RSAKey... keys) {
    List<JWK> publicKeys = new ArrayList<>();
    for (RSAKey key : keys) {
        publicKeys.add(key.toPublicJWK());
    }
    return new JWKSet(publicKeys).toString();
}

static String signedToken(
        RSAKey signingKey, String headerKid, Duration lifetime)
        throws JOSEException {
    Instant now = Instant.now();
    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .issuer(ISSUER)
        .subject("alice")
        .audience("orders-api")
        .claim("scope", "orders:read")
        .issueTime(Date.from(now))
        .notBeforeTime(Date.from(now.minusSeconds(5)))
        .expirationTime(Date.from(now.plus(lifetime)))
        .build();

    JWSHeader header = new JWSHeader.Builder(JWSAlgorithm.RS256)
        .type(JOSEObjectType.JWT)
        .keyID(headerKid)
        .build();

    SignedJWT jwt = new SignedJWT(header, claims);
    jwt.sign(new RSASSASigner(signingKey));
    return jwt.serialize();
}
```

Key types include `com.nimbusds.jose.*`, `com.nimbusds.jose.jwk.*`, `com.nimbusds.jose.jwk.gen.RSAKeyGenerator`, `com.nimbusds.jose.crypto.RSASSASigner`, `com.nimbusds.jwt.*`, and Java's time and collection classes.

In the helper, `headerKid` is a separate parameter from `signingKey` so we can intentionally construct mismatch tests: signing with `KEY_NEW` while declaring `KEY_OLD`'s `kid` proves that **matching a key ID does not guarantee a valid signature**. Never use this pattern in real token-issuing code.

### 3.3. Mutable HTTP Server Serving the JWK Set

MockWebServer lets you swap the JWKS between requests without restarting the application:

```java
static final AtomicReference<String> PUBLISHED_JWKS =
    new AtomicReference<>(jwks(KEY_OLD));

static final MockWebServer JWKS_SERVER = new MockWebServer();

static {
    JWKS_SERVER.setDispatcher(new Dispatcher() {
        @Override
        public MockResponse dispatch(RecordedRequest request) {
            if (!"/jwks.json".equals(request.getPath())) {
                return new MockResponse().setResponseCode(404);
            }
            return new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody(PUBLISHED_JWKS.get());
        }
    });
    try {
        JWKS_SERVER.start();
    } catch (IOException e) {
        throw new ExceptionInInitializerError(e);
    }
}
```

Imports specific to the stub are `okhttp3.mockwebserver.MockWebServer`, `Dispatcher`, `MockResponse`, `RecordedRequest`, and `java.util.concurrent.atomic.AtomicReference`. `PUBLISHED_JWKS` is updated to `jwks(KEY_OLD, KEY_NEW)` when it is time to publish the new key.

Wire it into Spring Boot tests with `@DynamicPropertySource`. Place the following inside the same test class as the fields/helpers above:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class JwkRotationIT {
    // Place ISSUER, KEY_OLD, KEY_NEW, PUBLISHED_JWKS,
    // JWKS_SERVER, and the helpers from the sections above here.

    @Autowired
    MockMvc mvc;

    @DynamicPropertySource
    static void jwtProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.jwt.issuer-uri",
            () -> ISSUER);
        registry.add(
            "spring.security.oauth2.resourceserver.jwt.jwk-set-uri",
            () -> JWKS_SERVER.url("/jwks.json").toString());
    }

    @BeforeEach
    void publishOriginalKey() {
        PUBLISHED_JWKS.set(jwks(KEY_OLD));
    }

    @AfterAll
    static void stopJwks() throws IOException {
        JWKS_SERVER.shutdown();
    }

    void expectJwt(String rawJwt, ResultMatcher expected) throws Exception {
        mvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + rawJwt))
            .andExpect(expected);
    }
}
```

The class is shown in pieces for readability: in practice, assemble the helpers, server, and test methods into **one** test class. Additional imports needed include `DynamicPropertyRegistry`, `DynamicPropertySource`, `MockMvc`, `ResultMatcher`, `HttpHeaders`, JUnit and Spring Boot Test annotations; `get` and `status` are static imports from `MockMvcRequestBuilders` and `MockMvcResultMatchers`.

`@AutoConfigureMockMvc(addFilters = true)` ensures requests traverse the servlet filter chain. Do not use `@WithMockUser`, `jwt()`, or a mock `JwtDecoder` in these signature and JWKS verification tests. Stub only the JWKS-serving endpoint; the decoder and bearer filter stay real.

## 4. `kid` and Signature Test Cases

Place the methods below inside `JwkRotationIT` above.

### 4.1. Published Key Is Accepted

```java
@Test
void acceptsJwtSignedByPublishedKid() throws Exception {
    String token = signedToken(
        KEY_OLD, KEY_OLD.getKeyID(), Duration.ofMinutes(10));

    expectJwt(token, status().isOk());
}
```

This case tests end-to-end: Bearer header → `SecurityFilterChain` → `JwtDecoder` → public JWK → RS256 signature → timestamp/issuer claims → `SCOPE_orders:read` authority → controller.

### 4.2. Unknown `kid` Is Rejected

```java
@Test
void rejectsUnknownKid() throws Exception {
    String token = signedToken(
        KEY_NEW, "kid-never-published", Duration.ofMinutes(10));

    expectJwt(token, status().isUnauthorized());
}
```

Although the JWT has a valid signature under `KEY_NEW`, the test JWKS contains no public key with that ID. The decoder must reject the request. It **may** attempt to re-fetch the JWKS upon encountering an unknown ID, depending on the library and cache setup; avoid hardcoding assertions on HTTP request counts in this functional test.

### 4.3. Valid `kid` with Invalid Signature

```java
@Test
void rejectsSignatureFromAnotherPrivateKey() throws Exception {
    String token = signedToken(
        KEY_NEW, KEY_OLD.getKeyID(), Duration.ofMinutes(10));

    expectJwt(token, status().isUnauthorized());
}
```

Although the header says `kid=signing-2026-01`, the signature was created using the private key of `signing-2026-02`. The public key matching that `kid` in the JWKS cannot verify the signature, so the token is rejected. This is a key test to prevent the misconception that checking `kid` is enough.

### 4.4. Expired Token Is Rejected

```java
@Test
void rejectsExpiredToken() throws Exception {
    String token = signedToken(
        KEY_OLD, KEY_OLD.getKeyID(), Duration.ofHours(-2));

    expectJwt(token, status().isUnauthorized());
}
```

A negative duration in the helper simply generates a test token whose `exp` is two hours in the past. Choose a gap large enough to clear the timestamp validator's allowed clock skew. Also add cases for future `nbf`, mismatched `iss`, and missing `scope`:

- Valid signature, but expired `exp` or not-yet-valid `nbf` → `401` when the corresponding validator is active.
- Valid signature, but `iss` does not match the trusted issuer → `401`.
- Token authenticates successfully, but lacks `SCOPE_orders:read` → `403`.
- Wrong or missing `aud` → `401` **only when audience validation is configured**; never assume every decoder checks audience for your app by default.

For a standard REST Resource Server, `401` represents a Bearer authentication failure and `403` represents authenticated-but-unauthorized access. If the application has a custom entry point or access-denied handler, assert according to your application's actual behavior.

## 5. Testing Key Rotation with an Overlap Period

A safe key-rotation plan typically has three phases:

| Phase | Published JWKS | Signing Key for New Tokens | Expected Behavior |
| --- | --- | --- | --- |
| T0 — Before rotation | `[OLD]` | `OLD` | OLD tokens accepted |
| T1 — Overlap | `[OLD, NEW]` | Switched from `OLD` to `NEW` | Unexpired old tokens and new tokens are both valid |
| T2 — Old key retired | `[NEW]` | `NEW` | NEW tokens valid; OLD tokens rejected **after cache no longer holds OLD** |

```mermaid
timeline
    title Publishing JWKS and issuing JWTs during key rotation
    T0 : JWKS = OLD
       : Sign JWT with OLD
    T1 : JWKS = OLD + NEW
       : Switch JWT signing to NEW
       : Both OLD and NEW can be valid
    T2 : Wait for old JWTs to expire
       : Include skew + cache duration
       : Publish JWKS = NEW
```

### 5.1. Accepting Both Keys During the Overlap Phase

```java
@Test
void rotationOverlapAcceptsOldAndNewTokens() throws Exception {
    String oldToken = signedToken(
        KEY_OLD, KEY_OLD.getKeyID(), Duration.ofMinutes(10));

    // Start of phase: only OLD is published.
    PUBLISHED_JWKS.set(jwks(KEY_OLD));
    expectJwt(oldToken, status().isOk());

    // Publish NEW while retaining OLD so existing JWTs remain valid.
    PUBLISHED_JWKS.set(jwks(KEY_OLD, KEY_NEW));
    String newToken = signedToken(
        KEY_NEW, KEY_NEW.getKeyID(), Duration.ofMinutes(10));

    expectJwt(newToken, status().isOk());
    expectJwt(oldToken, status().isOk());
}
```

With common Nimbus/Spring Security versions, a request carrying a `kid` unknown to the cache may trigger a JWKS reload and permit the NEW token. **This is behavior to verify on your application's exact version**, not a universal guarantee that every decoder always refreshes immediately. If the test fails, inspect caching, refresh mechanisms, the JWKS endpoint, headers, and JWK selection results before adjusting expectations.

If your organization needs to test **cache/refresh policy** deterministically, add dedicated tests with an explicitly configured cache, a controllable time source, or a fresh decoder per phase. Avoid `Thread.sleep(...)` with arbitrary durations assuming every environment picks up new keys on the same schedule.

### 5.2. Retiring the Old Key and Cache Effects

Changing the MockWebServer response from `[OLD, NEW]` to `[NEW]` **does not mean** every running decoder immediately forgets OLD. A decoder with a warm JWKS cache can continue verifying OLD-signed tokens until the cache expires or refreshes. Merely updating MockWebServer's response cannot prove that the old key was revoked across all resource servers.

To test **JWKS state after key retirement** without depending on cache timing, construct a fresh decoder with the same validator policy:

```java
PUBLISHED_JWKS.set(jwks(KEY_NEW));

NimbusJwtDecoder freshDecoder = NimbusJwtDecoder
    .withJwkSetUri(JWKS_SERVER.url("/jwks.json").toString())
    .jwsAlgorithm(SignatureAlgorithm.RS256)
    .build();

freshDecoder.setJwtValidator(
    JwtValidators.createDefaultWithIssuer(ISSUER));

String oldToken = signedToken(
    KEY_OLD, KEY_OLD.getKeyID(), Duration.ofMinutes(10));
String newToken = signedToken(
    KEY_NEW, KEY_NEW.getKeyID(), Duration.ofMinutes(10));

assertThrows(JwtException.class, () -> freshDecoder.decode(oldToken));
assertEquals("alice", freshDecoder.decode(newToken).getSubject());
```

This snippet is a **direct test on a fresh decoder**, not an end-to-end MockMvc test; it proves that the post-retirement JWKS accepts only NEW under the newly constructed decoder configuration. To verify that the running resource server transitions from OLD to NEW on schedule, write dedicated tests for TTL/cache invalidation on **the exact decoder serving HTTP**, and assert HTTP statuses after controlled cache refresh. Never reuse a `JwtDecoder` with a stale cache and claim OLD was revoked instantaneously.

**Operational recommendation:** Publish the NEW public key before signing NEW tokens; keep OLD in the JWKS for at least as long as OLD tokens remain valid, plus clock skew allowance and appropriate propagation/cache delay. Only then retire OLD. If a private key is compromised, that is an emergency revocation incident requiring a dedicated plan; simply removing it from the JWKS may not immediately invalidate warm caches.

## 6. Algorithms, Key Metadata, and Advanced Negative Cases

### 6.1. Defining a Signing Algorithm Allowlist

The `alg` header is token-supplied data; the decoder must never switch to another algorithm just because the token asks for it. For a resource supporting only `RS256`, specify the algorithm explicitly:

```java
NimbusJwtDecoder decoder = NimbusJwtDecoder
    .withJwkSetUri(jwksUri)
    .jwsAlgorithm(SignatureAlgorithm.RS256)
    .build();
```

`jwsAlgorithm` here specifies the algorithm accepted by the decoder; `jwksUri` must come from trusted configuration. In some Spring Security setups, `RS256` is already the default; writing it explicitly keeps tests from silently accepting other algorithms if configuration changes.

Be sure to cover:

- Header `alg` outside the allowlist, such as `HS256` on an RS256-only system → rejected.
- Unsigned token (`alg=none`) → rejected.
- JWT validly signed with another key but carrying the same `kid` → rejected because the signature fails.
- JWKS containing keys with unsuitable `kty` or `use`, leaving no usable key → rejected.
- JWKS containing multiple keys with duplicate `kid` → treat as a publisher misconfiguration; do not rely on array order to predict which key the decoder picks.
- JWT containing headers like `jku` or `x5u` pointing to an arbitrary URL → the decoder must trust only the configured key source and never fetch arbitrary URLs from the token.

Never log private keys or real access tokens when debugging test failures; use keys and mock tokens generated solely for the test environment.

### 6.2. Checking Issuer, Audience, and Timestamps Beyond the Signature

A valid signature alone is not enough. Example custom decoder validating both issuer and audience when required by the application:

```java
NimbusJwtDecoder decoder = NimbusJwtDecoder
    .withJwkSetUri(jwksUri)
    .jwsAlgorithm(SignatureAlgorithm.RS256)
    .build();

OAuth2TokenValidator<Jwt> audienceValidator =
    new JwtClaimValidator<List<String>>(
        "aud",
        audiences -> audiences != null &&
            audiences.contains("orders-api"));

decoder.setJwtValidator(
    new DelegatingOAuth2TokenValidator<>(
        JwtValidators.createDefaultWithIssuer(ISSUER),
        audienceValidator));
```

`JwtValidators.createDefaultWithIssuer` includes standard checks and the `iss` constraint; `audienceValidator` here illustrates a specific application policy. If the resource server uses a `@Bean JwtDecoder` like this, ensure the integration test exercises **that exact bean**. Creating a separate decoder externally and testing only that instance does not prove the filter chain uses the same policy.

With Spring Boot, built-in properties for audience or default validators vary by version and configuration; inspect the real bean rather than assuming `aud` is always checked. Near-boundary `nbf`/`exp` tests should use a controllable clock or sufficient time margins for stability.

## 7. Reactive: Same Goal with WebTestClient

On WebFlux, `SecurityWebFilterChain` and `ReactiveJwtDecoder` fulfill the corresponding roles. To verify signatures and JWKS, continue sending real signed JWTs in the Bearer header with the real resource server filter active:

```java
@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.GET, "/api/orders")
                .hasAuthority("SCOPE_orders:read")
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .build();
}
```

In a Reactive app using `spring-boot-starter-oauth2-resource-server`, similar issuer/JWKS properties can configure `ReactiveJwtDecoder`. When binding `WebTestClient` to the application context:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveJwksIT {
    @Autowired ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void bindClient() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void acceptsRealSignedBearerJwt() throws Exception {
        String token = signedToken(
            KEY_OLD, KEY_OLD.getKeyID(), Duration.ofMinutes(10));

        client.get()
            .uri("/api/orders")
            .headers(headers -> headers.setBearerAuth(token))
            .exchange()
            .expectStatus().isOk();
    }
}
```

The Reactive example reuses the key/JWKS helper suite and must load the same test JWKS properties (via `@DynamicPropertySource` or suitable test configuration); a `GET /api/orders` handler is assumed to exist. `SecurityMockServerConfigurers.springSecurity()` attaches the real security WebFilters to `WebTestClient` when bound to the context. If using `WebTestClient.bindToServer()` against an HTTP port, simply send the Bearer header like a real client and let the server apply the filter chain.

For comparison, `mutateWith(SecurityMockServerConfigurers.mockJwt())` installs a pre-built JWT principal in the test. That suits authorization or controller tests, but **does not** verify signatures, `kid` selection, or JWKS fetching. Never use `mockJwt()` as evidence of key-rotation behavior.

## 8. Testing JWKS Infrastructure Failures and Avoiding Flaky Tests

| Scenario | Expected / Measurement | Notes |
| --- | --- | --- |
| JWKS returns `200` with valid public keys | Valid token → `200`, bad signature → `401` | Verify real HTTP route and authorities |
| JWKS returns `404`, `500`, or broken JSON on cold cache | Decoder cannot verify → `401` | Avoid asserting exact exception types outside your app's public API |
| JWKS server unreachable while decoder holds valid cache | Tokens using cached key **may** still pass | Test warm cache and cold cache separately |
| NEW `kid` published while decoder caches `[OLD]` | Verify refresh mechanism per decoder version/setup | Do not hardcode that refresh always occurs within a fixed second count |
| OLD removed from JWKS while decoder caches OLD | OLD may still verify | Account for TTL, cache invalidation, or a fresh decoder |
| Token reuses same `kid` but key material changed | Unpredictable cache/refresh behavior; prone to verification failures | When rotating keys, **use a new `kid`**, never reuse IDs |
| JWKS contains two entries with duplicate `kid` | Ambiguous key distribution config | Test JWKS publishing to catch duplicate IDs |
| Wrong `iss` or `aud` | `401` when corresponding validators are enabled | Never infer validation from payload values alone |
| Valid JWT lacking required scope | `403` | Distinguish authentication from authorization |

A few practices to keep tests reliable:

1. Use random ports and loopback so tests run in parallel without colliding with real services.
2. Never use production keys/tokens, OIDC discovery over the Internet, or external provider lifetimes.
3. Control fixture state: if multiple tests share an `AtomicReference` and decoder cache, run sequentially or isolate environments per test. Resetting the HTTP response **does not reset** the decoder's cache.
4. Do not assert exact JWKS HTTP call counts in business tests when caching/refresh depends on library versions. If measuring fetch counts, configure caching explicitly and test cache behavior separately.
5. Test both the success path **and** the rejection paths. Tests with only `401` expectations can pass accidentally due to broken endpoints or misconfiguration; a `200` case with a real token proves the pipeline actually works.
6. Never use `Thread.sleep` to "wait for cache expiration" without explicit TTL control. Prefer a fresh decoder/cache or a mocked clock when testing key-retirement policies.
7. When troubleshooting, enable DEBUG logging for `org.springframework.security` and selectively log the HTTP stub. Avoid printing raw JWTs or private keys into CI output.

## 9. Hands-On Exercise and Evaluation Criteria

**Requirement:** Build a Servlet resource server with `GET /api/orders` requiring `SCOPE_orders:read`, an in-process JWKS server with two RSA keys, an RS256 JWT-signing helper, and a `MockMvc` test suite. Repeat the same matrix with `WebTestClient` on a WebFlux variant.

Follow this sequence:

1. Publish `OLD`, sign a token with OLD, and verify the endpoint returns `200`.
2. Test an unpublished `kid`, a `kid` pointing to OLD signed with NEW, and an expired token; all must be rejected.
3. Publish `[OLD, NEW]` and sign a new token with NEW; verify both unexpired OLD tokens and NEW tokens work during the transition phase.
4. Switch the JWKS to `[NEW]` and use a fresh decoder to prove only NEW is accepted. Then write a dedicated cache test if the application has a specific revocation-window requirement.
5. Keep the signature valid while changing issuer, audience, or scope; verify `401` or `403` per the configured validators and authorization rules.
6. Simulate a failing JWKS endpoint on a cold cache, then on a warm cache; record and explain the difference.

A submission meets the standard when it demonstrates **independent evidence** for four things: (1) the filter chain reads the Bearer header; (2) the decoder selects the public key by `kid` from a trusted JWKS and verifies the real signature; (3) claims and authorities are validated accurately; and (4) the rotation overlap and cache effects are properly understood, without claiming instant revocation merely from changing an HTTP stub response.

**Remember:** In Spring Security JWT/OAuth2/OIDC testing, `@WithMockUser`, `jwt()`, and `mockJwt()` answer the question "is an already-authenticated user/token allowed to call this endpoint?". Only a **real signed JWT**, sent via the Bearer header to a real `JwtDecoder` or `ReactiveJwtDecoder` with a controlled JWKS, answers the question "does the application actually verify the token, select the right `kid`, and handle key rotation safely?".
