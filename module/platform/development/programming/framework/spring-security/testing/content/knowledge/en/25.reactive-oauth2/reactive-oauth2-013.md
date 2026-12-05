# Adding Real Authentication Cases to Test Steps Simulated by Mutators

In Spring Security Reactive testing, `WebTestClient.mutateWith(mockJwt())`, `mockOpaqueToken()`, `mockOAuth2Login()`, and `mockOidcLogin()` let you pre-populate an authenticated identity. These helpers are very useful for testing **authorization**, how controllers read principals, or how business code uses claims. However, a test returning `200 OK` after using a mutator **does not prove the real authentication path ran**.

If the goal is to verify that a Resource Server actually checks JWT signatures, checks expiration, calls an introspection endpoint, or that an OAuth2 Client performs redirects/callbacks and exchanges authorization codes for tokens, you must **add test cases that exercise the exact step skipped by the mutator**.

This lesson belongs to the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive. The focus is WebFlux with `WebTestClient`. After this lesson, you will be able to distinguish mock-principal tests from real authentication tests, pick matching test configurations, and design `200/401/403` cases with clear evidence.

## 1. Which Part Did the Mutator Simulate?

When a Resource Server handles a normal Bearer token, the authentication flow has several steps:

```mermaid
flowchart TD
    A["HTTP request with Authorization: Bearer ..."] --> B["SecurityWebFilterChain"]
    B --> C["Bearer token authentication converter"]
    C --> D{"Token type / config"}
    D -->|"JWT"| E["ReactiveJwtDecoder: parse, verify signature and validators"]
    D -->|"Opaque"| F["ReactiveOpaqueTokenIntrospector: introspect token"]
    E --> G["Reactive Authentication / SecurityContext"]
    F --> G
    G --> H{"Valid authority and policy?"}
    H -->|"Yes"| I["Controller / Service: 200"]
    H -->|"No"| J["403 Forbidden"]
    E -->|"Invalid token"| K["401 Unauthorized"]
    F -->|"Inactive token"| K

    M["mutateWith(mockJwt / mockOpaqueToken)"] -.-> G
```

When using `mockJwt()` or `mockOpaqueToken()`, Spring Security Test directly builds an appropriate `Authentication` and supplies it to the request. It simulates the **post-authentication** state. Therefore a test can stay green even when the decoder, signature, introspection server, or token validators are misconfigured.

The same logic applies to OAuth2/OIDC login:

```mermaid
sequenceDiagram
    participant Browser as Browser / WebTestClient
    participant App as Reactive OAuth2 Client
    participant AS as Authorization Server
    Browser->>App: GET /oauth2/authorization/demo
    App-->>Browser: Redirect + state + session
    Browser->>AS: Authorization request
    AS-->>Browser: Redirect to /login/oauth2/code/demo
    Browser->>App: Callback ?code=...&state=...
    App->>AS: Exchange code for token
    AS-->>App: Access token, optional ID token
    App-->>Browser: Login succeeded + session
    Note over Browser,App: mockOAuth2Login / mockOidcLogin creates principal while skipping this exchange
```

**Consequence:** testing access to a page requiring only `authenticated()` with `mockOidcLogin()` does not test `state`, `nonce`, the token endpoint, ID token signatures, the user-info endpoint, or how the application handles an invalid callback.

## 2. Map for Selecting the Testing Level

| Technique | Where Does Identity Come From? | Verified Steps | Unverified Steps |
| --- | --- | --- | --- |
| `mockJwt()` | Mock `JwtAuthenticationToken` built by test | Post-authentication authorization decisions, controller reading claims | Bearer parsing, decoder, signature, issuer/audience/expiration |
| Bearer header + mock `ReactiveJwtDecoder` | Mock decoder returns preset `Jwt` | WebFilter, invoking right decoder, converter, authorization | Real cryptographic verification and validators |
| Bearer header + real `NimbusReactiveJwtDecoder` | Compact JWS signed with test private key | Signature verification, configured validators, converter, HTTP authorization | Provider token issuance protocol, JWKS discovery if using fixed public key |
| `mockOpaqueToken()` | Mock `BearerTokenAuthentication` | Authorization by granted authorities | Raw token, introspection, handling `active` |
| Bearer header + real `ReactiveOpaqueTokenIntrospector` | HTTP response from fake introspection server | HTTP introspection and parsing JSON `active`, scope | Token status on production Authorization Server |
| `mockOAuth2Login()` / `mockOidcLogin()` | Mock OAuth2/OIDC principal | Post-login pages and authorization | Redirect/state/callback, code exchange, ID token verification |
| Callback + test Authorization Server | Test code, state, token, ID token issued over protocol | Login filter, session/state, token endpoint, and configured validation | Production Identity Provider availability and policies |

Not every test needs an external server or real cryptography. A good test suite has **two complementary layers**: fast mutator-based tests for authorization logic, plus an integration suite dedicated to verifying the authentication steps simulated by mutators.

## 3. WebFlux Foundation Used for JWT Examples

Examples use Java 17+, Spring Boot 3.x, Spring WebFlux, Spring Security Reactive, and JUnit 5. Snippets omit `package`/`import`; in real projects, import classes matching your version.

Basic Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'

    // HTTP introspection test in section 7 (pick version matching project).
    testImplementation 'org.wiremock:wiremock:3.10.0'
}
```

Create a small controller to inspect principal claims:

```java
@RestController
class JwtReportsController {

    @GetMapping("/api/reports")
    Mono<Map<String, String>> reports(@AuthenticationPrincipal Jwt jwt) {
        return Mono.just(Map.of(
            "sub", jwt.getSubject(),
            "result", "reports-visible"
        ));
    }
}
```

Real JWT Resource Server configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class JwtApiSecurity {

    @Bean
    SecurityWebFilterChain jwtChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

With the default JWT Resource Server, scopes in `scope` or `scp` claims map to `SCOPE_`-prefixed authorities, e.g., `"reports.read"` becomes `SCOPE_reports.read`. If the app uses a custom `ReactiveJwtAuthenticationConverter`, tests must load that converter and verify real mapping.

## 4. Test #1: mockJwt() Verifies Authorization Only

`mockJwt()` comes from `spring-security-test`'s `SecurityMockServerConfigurers`. It prepares a mock `JwtAuthenticationToken` in the reactive security context.

WebFlux slice example:

```java
@WebFluxTest(controllers = JwtReportsController.class)
@Import(JwtApiSecurity.class)
class JwtAuthorizationSliceTest {

    @Autowired ApplicationContext context;

    @MockitoBean ReactiveJwtDecoder decoder;

    private WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void simulatedJwtAllowsRequiredScope() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt.claim("sub", "alice"))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")
                )
            )
            .get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.sub").isEqualTo("alice");

        verifyNoInteractions(decoder);
    }

    @Test
    void simulatedJwtWithoutScopeGets403() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt.claim("sub", "bob"))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_inventory.read")
                )
            )
            .get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(decoder);
    }
}
```

`@MockitoBean` is available in Spring Framework 6.2+ (e.g., Spring Boot 3.4+); on older projects, use `@MockBean` per version. The mock decoder is supplied so the test context can build the chain. Because `mockJwt()` creates mock authentication, `ReactiveJwtDecoder.decode(...)` **is not called**.

This `403` case is valuable to prove **policy**. However, neither test verifies JWT signatures, expiration, issuer, or audience. Never name the test `jwtSignatureIsValid` or report "JWT cryptographically verified."

### 4.1. Passing Through the Bearer Filter While Still Mocking the Decoder

When you want to verify the token is extracted from the HTTP header and reaches the right decoder, do not use the mutator. Send the header:

```java
@Test
void bearerHeaderIsPassedToDecoderMock() {
    Instant now = Instant.now();

    Jwt decoded = Jwt.withTokenValue("fixture-jwt")
        .header("alg", "RS256")
        .claim("sub", "alice")
        .claim("scope", "reports.read")
        .issuedAt(now)
        .expiresAt(now.plusSeconds(300))
        .build();

    when(decoder.decode("fixture-jwt"))
        .thenReturn(Mono.just(decoded));

    client.get()
        .uri("/api/reports")
        .headers(headers -> headers.setBearerAuth("fixture-jwt"))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.sub").isEqualTo("alice");

    verify(decoder).decode("fixture-jwt");
}
```

This test proves the WebFlux Resource Server passes through the Bearer authentication pipeline and calls `decode` with the exact raw token. Even though `Jwt` carries header `alg=RS256`, **no RSA verification takes place**, because Mockito replaced the decoder. This is a useful intermediate check when debugging filter chains or converters, not a cryptographic integration test.

## 5. Test #2: Signing a Real JWT and Using a Real ReactiveJwtDecoder

To test the exact step skipped by mutators, **sign a real compact JWS** and let `NimbusReactiveJwtDecoder` verify the signature with a trusted key. This test needs no external Identity Provider: generate an RSA keypair specifically for tests and sign tokens with the private key.

### 5.1. Configuring a Real Decoder in the Test Context

Create a dedicated test class running against a real WebFlux server using `JwtApiSecurity` from section 3. The example assumes the application context contains that controller/chain and the test supplies the exact decoder used by the chain:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive"
)
@AutoConfigureWebTestClient
@Import(RealJwtAuthenticationIT.TestJwtKeys.class)
class RealJwtAuthenticationIT {

    static final String ISSUER = "https://issuer.test.invalid";
    static final KeyPair TRUSTED_KEYS = generateRsaKeys();

    @Autowired WebTestClient http;

    @TestConfiguration
    static class TestJwtKeys {

        @Bean
        @Primary
        ReactiveJwtDecoder jwtDecoder() {
            NimbusReactiveJwtDecoder decoder =
                NimbusReactiveJwtDecoder.withPublicKey(
                    (RSAPublicKey) TRUSTED_KEYS.getPublic()
                ).build();

            decoder.setJwtValidator(
                JwtValidators.createDefaultWithIssuer(ISSUER)
            );

            return decoder;
        }
    }

    private static KeyPair generateRsaKeys() {
        try {
            KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (GeneralSecurityException exception) {
            throw new IllegalStateException(exception);
        }
    }

    // Tests in section 5.3 use this keypair and decoder.
}
```

If production already declares a `ReactiveJwtDecoder` or wires one directly in `SecurityWebFilterChain`, ensure **the test actually uses the decoder defined here**; `@Primary` only selects among beans injected by type and does not replace a decoder hardcoded inside DSL configuration.

`NimbusReactiveJwtDecoder.withPublicKey(...)` verifies JWS signatures against the configured public key. `JwtValidators.createDefaultWithIssuer(...)` adds issuer checks alongside default validations, including timestamp checks. `aud` is an application-specific requirement: to validate audience, configure an explicit audience validator as well.

### 5.2. Helper Creating a Signed Compact JWS

Using Nimbus JOSE + JWT (typically already on the classpath via Spring Security OAuth2 JWT):

```java
private static String signJwt(
        PrivateKey key,
        String subject,
        String scope,
        Instant issuedAt,
        Instant expiresAt) throws JOSEException {

    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .issuer(ISSUER)
        .subject(subject)
        .claim("scope", scope)
        .issueTime(Date.from(issuedAt))
        .expirationTime(Date.from(expiresAt))
        .build();

    SignedJWT signed = new SignedJWT(
        new JWSHeader.Builder(JWSAlgorithm.RS256)
            .type(JOSEObjectType.JWT)
            .build(),
        claims
    );

    signed.sign(new RSASSASigner((RSAPrivateKey) key));
    return signed.serialize();
}
```

Place `signJwt` inside `RealJwtAuthenticationIT` above. The returned string genuinely has three parts `header.payload.signature` signed by the private key. Never call `mockJwt()` in the tests below.

### 5.3. Cryptographic Authentication and Authorization Cases

```java
@Test
void trustedSignatureAndRequiredScopeReturn200() throws Exception {
    Instant now = Instant.now();
    String signed = signJwt(
        TRUSTED_KEYS.getPrivate(),
        "alice",
        "reports.read",
        now.minusSeconds(30),
        now.plusSeconds(300)
    );

    http.get()
        .uri("/api/reports")
        .headers(headers -> headers.setBearerAuth(signed))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.sub").isEqualTo("alice");
}

@Test
void signatureFromUnknownKeyReturns401() throws Exception {
    KeyPair unknownKeys = generateRsaKeys();
    Instant now = Instant.now();

    String signed = signJwt(
        unknownKeys.getPrivate(),
        "alice",
        "reports.read",
        now.minusSeconds(30),
        now.plusSeconds(300)
    );

    http.get()
        .uri("/api/reports")
        .headers(headers -> headers.setBearerAuth(signed))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void expiredSignedTokenReturns401() throws Exception {
    Instant now = Instant.now();

    String signed = signJwt(
        TRUSTED_KEYS.getPrivate(),
        "alice",
        "reports.read",
        now.minusSeconds(3600),
        now.minusSeconds(1800)
    );

    http.get()
        .uri("/api/reports")
        .headers(headers -> headers.setBearerAuth(signed))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void verifiedTokenWithoutRequiredScopeReturns403() throws Exception {
    Instant now = Instant.now();

    String signed = signJwt(
        TRUSTED_KEYS.getPrivate(),
        "alice",
        "inventory.read",
        now.minusSeconds(30),
        now.plusSeconds(300)
    );

    http.get()
        .uri("/api/reports")
        .headers(headers -> headers.setBearerAuth(signed))
        .exchange()
        .expectStatus().isForbidden();
}
```

Here, the `401` case with a **mismatched signing key** provides proof that the decoder really verifies signatures. The `401` case with an expired token tests the timestamp validator. The `403` case with a missing scope shows **the token passed authentication** yet policy denied access.

When consuming real Authorization Server JWTs via `issuer-uri` and `jwk-set-uri`, also test JWKS retrieval, key selection by `kid`, rotation/caching, and configured issuer/audience. Tests with a static public key **do not prove those protocol steps ran**. Still, they are markedly stronger than `mockJwt()` because real RSA verification and JWT validators actually execute.

**Security status note:** `401 Unauthorized` generally indicates authentication failure or absent authentication; `403 Forbidden` generally indicates authenticated without required permission. Custom entry point/exception mapping configuration can alter responses; tests must match the real chain.

## 6. From mockOpaqueToken() to Real HTTP Introspection

Opaque tokens require a different verification style than JWTs. In Reactive, `mockOpaqueToken()` pre-builds a `BearerTokenAuthentication` in the security context, whereas real introspection uses `ReactiveOpaqueTokenIntrospector` to send the token to an Authorization Server.

### 6.1. Mutator Test Checking Permissions Only

```java
client.mutateWith(mockOpaqueToken()
        .attributes(attrs -> attrs.put("sub", "alice"))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")
        )
    )
    .get()
    .uri("/api/opaque-reports")
    .exchange()
    .expectStatus().isOk();
```

This is an **example snippet inside a WebFlux test class with an opaque-token chain**, not wired directly to the JWT chain from section 3. It does not invoke introspection; even if a test sets `active=true` in the attributes map, that is still test-simulated data.

### 6.2. Using a Real Introspector with WireMock

Create a **separate** Resource Server configuration using opaque tokens:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class OpaqueApiSecurity {

    @Bean
    SecurityWebFilterChain opaqueChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/opaque-reports")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}

@RestController
class OpaqueReportsController {

    @GetMapping("/api/opaque-reports")
    Mono<Map<String, String>> reports(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Mono.just(Map.of(
            "sub", principal.getAttribute("sub")
        ));
    }
}
```

Let Spring Boot auto-configuration build a **real `ReactiveOpaqueTokenIntrospector`** from a URL and test credentials. A local WireMock server acts as the HTTP endpoint:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive"
)
@AutoConfigureWebTestClient
class OpaqueIntrospectionIT {

    static final WireMockServer idp =
        new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );

    static {
        idp.start();
    }

    @Autowired WebTestClient http;

    @DynamicPropertySource
    static void introspectionEndpoint(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> idp.baseUrl() + "/oauth2/introspect"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "resource-server-test"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret"
        );
    }

    @BeforeEach
    void resetIdp() {
        idp.resetAll();
    }

    @AfterAll
    static void stopIdp() {
        idp.stop();
    }

    @Test
    void activeTokenIsIntrospectedOverHttp() {
        idp.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withBasicAuth("resource-server-test", "test-only-secret")
            .withRequestBody(containing("token=opaque-active"))
            .willReturn(okJson("""
                {
                  "active": true,
                  "sub": "alice",
                  "scope": "reports.read"
                }
                """))
        );

        http.get()
            .uri("/api/opaque-reports")
            .headers(h -> h.setBearerAuth("opaque-active"))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.sub").isEqualTo("alice");

        idp.verify(1,
            postRequestedFor(urlEqualTo("/oauth2/introspect"))
                .withRequestBody(containing("token=opaque-active"))
        );
    }

    @Test
    void inactiveTokenResponseReturns401() {
        idp.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withBasicAuth("resource-server-test", "test-only-secret")
            .withRequestBody(containing("token=opaque-inactive"))
            .willReturn(okJson("""
                {"active": false}
                """))
        );

        http.get()
            .uri("/api/opaque-reports")
            .headers(h -> h.setBearerAuth("opaque-inactive"))
            .exchange()
            .expectStatus().isUnauthorized();

        idp.verify(1,
            postRequestedFor(urlEqualTo("/oauth2/introspect"))
                .withRequestBody(containing("token=opaque-inactive"))
        );
    }
}
```

Methods `post`, `postRequestedFor`, `urlEqualTo`, `containing`, and `okJson` come from WireMock 3. The example uses a loopback mock HTTP server and **does not** replace `ReactiveOpaqueTokenIntrospector` with Mockito.

**Important condition:** the test application context must use `OpaqueApiSecurity` and the real introspector; do not start the JWT chain from section 3 for the same endpoints simultaneously without configuring `securityMatcher`/`@Order`. If production defines a custom introspector bean, `opaquetoken.*` properties may not override that bean. Configure the exact implementation in use and verify via WireMock requests.

Tests at this level prove **the HTTP introspection request was sent and the `active` response was processed**. They still do not prove a real token was issued or revoked by the provider: `active` status is returned by WireMock. To verify integration with a staging Authorization Server, use real staging tokens and verify issuance/revocation behavior.

## 7. OAuth2/OIDC Login: Mutators Skip Even More Steps

Spring Security Test's `mockOAuth2Login()` and `mockOidcLogin()` create authentication resembling a logged-in user, great for testing post-login page access. Yet they **skip** the HTTP exchange between browser, application, and Authorization Server.

A post-login test using the mutator:

```java
client.mutateWith(mockOidcLogin()
        .idToken(token -> token
            .claim("sub", "alice")
            .claim("email", "alice@example.test")
        )
    )
    .get()
    .uri("/account")
    .exchange()
    .expectStatus().isOk();
```

Success here only says the app can consume the mock `OidcUser` built by the test. It does not prove valid code callbacks, anti-CSRF `state`, PKCE, `nonce`, ID token signatures, or the token endpoint.

### 7.1. Real Login Cases You Need to Add

To test the login flow over HTTP, create a **test Authorization Server** exposing `authorization`, `token`, and for OIDC also JWKS/UserInfo/metadata per configuration. You can use WireMock/MockWebServer with a test JWT signer or an Authorization Server test fixture.

A standard scenario:

1. **Initiate login:** send `GET /oauth2/authorization/{registrationId}` to the real WebFlux app; expect a redirect to the authorization endpoint carrying `state`. For OIDC, also expect `nonce` and PKCE `code_challenge` when configured.
2. **Preserve session and state:** save the session cookie from the login-initiation response; the fake Authorization Server issues `code` and redirects to the callback. The callback must carry **the exact saved state**.
3. **Exchange authorization code:** call `GET /login/oauth2/code/{registrationId}?code=...&state=...` with the matching session cookie; confirm WebFlux OAuth2 Client actually `POST`s to the token endpoint.
4. **Verify token response:** the fake Authorization Server returns an access token. For OIDC, include an ID token **signed with the test key**, with valid issuer/audience/nonce/timestamps per active validators. The app verifies the ID token and creates a login session.
5. **Read logged-in session:** call a protected endpoint with the post-callback session cookie and verify the expected identity.
6. **Negative cases:** send wrong `state`, callback missing initial session, invalid code, bad ID token signature, wrong nonce, or failing token endpoint. Verify login fails and no authenticated session is created.

OAuth2 Client/WebFlux configuration typically needs a `ReactiveClientRegistrationRepository` with matching registration and provider endpoints, plus a repository storing authorization requests/sessions. For OIDC, configure `issuer`/`jwk-set-uri`/`user-info-uri` accordingly. Never use production tokens in tests.

### 7.2. Do Not Guess One Fixed Status for Every Login Error

When OAuth2 login fails, the outcome can be a redirect to a failure URL, `401`/`403`, or an exception handler response depending on app config. What must be confirmed is that **no successful login session is created** and invalid callbacks are rejected. Beyond HTTP status, inspect the session, post-callback security context, and requests to the token endpoint.

| Step to Verify | Test Using Only `mockOidcLogin()` | HTTP Login via Fake Authorization Server |
| --- | --- | --- |
| Post-login page reads `OidcUser` | Yes | Yes |
| Generate `state` and store in session | No | Yes |
| Verify callback `state` matches | No | Yes |
| Send authorization code to token endpoint | No | Yes |
| Verify ID token signature | No | Yes, with real validator/decoder |
| Verify `nonce` (OIDC) | No | Yes, when OIDC flow is configured and executed |
| Production Identity Provider works | No | Not yet; only in real integration environment |

### 7.3. OAuth2 Client Calling Downstream Is Another Path

If the application uses `WebClient` with `ServerOAuth2AuthorizedClientExchangeFilterFunction` to call downstream services, a test using only `mockOAuth2Client()` or returning a mock `OAuth2AuthorizedClient` does not prove **the token was attached to the outgoing HTTP request**. Use WireMock/MockWebServer to observe the exact `Authorization: Bearer <token>` header at the downstream API. To test token acquisition, keep the real `ReactiveOAuth2AuthorizedClientManager` and stub the token endpoint. This boundary is separate from testing login or Resource Server JWTs.

## 8. In-Process WebTestClient vs. Calling a Live Server

When testing mutators, we typically bind `WebTestClient` to `ApplicationContext` and apply `springSecurity()`:

```java
WebTestClient inProcess = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();

inProcess.mutateWith(mockJwt())
    .get()
    .uri("/api/reports")
    .exchange();
```

This path lets Spring Security Test inject mock authentication into the WebFlux test chain.

To test real authentication over HTTP, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` + `@AutoConfigureWebTestClient` or a `bindToServer()` client pointed at the server port. Then **send raw credentials in the request**:

```java
http.get()
    .uri("/api/reports")
    .headers(h -> h.setBearerAuth(signedJwt))
    .exchange()
    .expectStatus().isOk();
```

Never treat `mutateWith(mockJwt())` or `mockOidcLogin()` as evidence that an external server accepted a token/login: mutators do not turn a mock JWT into a signed compact JWS or run redirects/callbacks.

Note that "full context" and "real HTTP server" are two independent dimensions. A `@SpringBootTest(webEnvironment = MOCK)` integration test loads the full context while still running in-process. A real signed JWT can go through a real decoder in both modes; a real HTTP server is needed when the goal includes network/transport or out-of-process callback/cookie flows.

## 9. Particularly Important Negative Cases

A strong authentication test suite must prove **invalid credentials are rejected**, because a `200`-only test can stay green even when authorization filters are bypassed or endpoints are accidentally `permitAll()`.

| Context | Negative Data | Typical Outcome | Evidence Needed |
| --- | --- | --- | --- |
| Real JWT decoder | Signed with untrusted key | `401` | Not decoded into authentication |
| Real JWT decoder | Expired token | `401` | Timestamp validator ran |
| Real JWT decoder | Wrong issuer | `401` if issuer validator configured | Issuer validator is active |
| Real JWT decoder | Wrong audience | `401` **if audience validator exists** | Do not assume default decoder checks audience |
| Authenticated JWT | Wrong scope | `403` | Authorization policy denies |
| Opaque introspection | `active:false` | `401` | Real HTTP introspector received inactive response |
| Opaque introspection | `active:true`, missing scope | `403` | Valid authentication lacking authority |
| OAuth2 login | Callback with wrong `state` | Login fails | Initial session not misused |
| OIDC login | ID token signed with wrong key | Login fails | Real ID token signature verification |
| OAuth2/OIDC login | Token endpoint returns error | Login fails | Token exchange error handling |
| Unauthenticated API | Missing Bearer/session | `401` or redirect per entry point | Endpoint is genuinely protected |

Specifically, a `mockJwt()` test with `.jwt(jwt -> jwt.claim("exp", ...))` does not test expiration validators because the decoder was bypassed. A `mockOidcLogin()` test setting `email` or `nonce` on a mock ID token does not prove OIDC token validation.

## 10. Traps That Produce "Green" Tests Without Real Guarantees

### 10.1. Using Both a Mutator and an Authorization Header

Example:

```java
client.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))
    )
    .get()
    .uri("/api/reports")
    .headers(h -> h.setBearerAuth("garbage"))
    .exchange()
    .expectStatus().isOk();
```

Do not infer that the `garbage` token was accepted by the Resource Server. Mock authentication was already supplied; handling both a Bearer header and test context depends on filter setup. When testing the decoder, **do not use `mockJwt()`** on that request.

### 10.2. Mocking the Entire Decoder in a "Signature Verification" Test

If `when(decoder.decode("x")).thenReturn(Mono.just(jwt))`, that tests **mocking decode results**, not signature verification. A real JWT test must use the real `NimbusReactiveJwtDecoder` with signed JWS tokens and include a negative test for invalid signatures.

### 10.3. Testing Login Only with @WithMockUser

`@WithMockUser` creates an identity for Spring Security Test; it does not execute OAuth2 Client redirects, token exchanges, or OIDC login. It remains very useful for controllers receiving valid authentication. Label it as an authorization/business behavior test, then add a login integration test for the authentication protocol.

### 10.4. Mocking the Security Chain or Disabling Filters

A plain `WebTestClient.bindToController(controller)` or an HTTP test bypassing `SecurityWebFilterChain` does not verify authentication filters. Tests may return `200` because the controller is invoked directly. Bind an application context containing the security chain plus `springSecurity()`, or run a real server with the production chain.

### 10.5. Confusing Authorization Errors with Authentication Errors

`401 Unauthorized` and `403 Forbidden` mean different things:

- `401`: no valid authentication (missing/invalid/expired token).
- `403`: authenticated without sufficient authority, or blocked by another policy like CSRF.
- `200`: request passed all configured checks.

In browser-oriented OAuth2 login, the app may redirect instead of returning `401`. Always base expectations on the actual authentication entry point/security chain.

### 10.6. Using a Real Decoder Without Production Validators

A test signing a JWT and passing a test public key to `NimbusReactiveJwtDecoder` verifies signatures. It does not automatically prove `audience`, `issuer`, `token_use`, `typ`, or custom business rules are checked. Claim coverage only for validators that are **explicitly configured** and verified with negative tests.

### 10.7. Failing to Isolate Test Credentials and Session State

When testing login/callbacks, keep each flow's cookies and `state` separate—never share them across Alice/Bob. Use dedicated test keypairs, client secrets, and dummy tokens; never write real access tokens to logs, assertions, or CI artifacts. If the app caches JWKS, authorized clients, or introspection results, reset or control fixtures so outcomes never depend on prior tests.

## 11. Recommended Test Suite for a Reactive API with JWT and OAuth2 Login

A WebFlux module using JWT Resource Server and OAuth2 Login typically needs **three test groups**:

1. **Fast policy slice** with `@WebFluxTest` and `mockJwt()`/`mockOidcLogin()`: verify which endpoints are allowed, which return `403`, and that principals/claims are used properly; mock services to avoid DB dependencies.
2. **Authentication integration** with `@SpringBootTest` + real decoder/introspector: send real signed Bearer tokens or opaque tokens through HTTP introspection; verify `200/401/403`, invalid signatures, expired tokens, `active: false`, and wrong scopes.
3. **Protocol integration** with a fake OAuth2/OIDC Authorization Server: exercise authorization redirect/callback, state/nonce, token endpoint, ID token verification, sessions, and corresponding error cases. If the app calls downstream services, verify outbound Bearer headers too.

One group can use mutators while others use a fake HTTP server. What matters is **never renaming tests to make verification coverage look broader than it really is**.

Test handoff matrix:

| Claim to Include in Report | Minimum Required Test |
| --- | --- |
| Users with scope can access API | `mockJwt()` with matching scope and wrong scope |
| Resource Server reads Bearer header | Raw header + mock decoder, verify `decode(rawToken)` |
| JWT signature verification works | Real signed token + real decoder, at least one bad-signature `401` |
| Expiration/issuer validation works | Real decoder + negative test per configured validator claim |
| Opaque HTTP introspection works | Real HTTP introspector + fake endpoint, verify request/`active` |
| OIDC login handles state/code properly | Initiate login, preserve session, callback, and fake token endpoint |
| ID token signature/nonce verified | Real OIDC login with validly and invalidly signed test ID tokens |
| App sends Bearer token downstream | Real HTTP client + WireMock asserting exact `Authorization` |

## 12. Hands-On Exercise

1. Create a WebFlux API `GET /api/reports` requiring `SCOPE_reports.read`. Use `mockJwt()` to run `200` and `403` tests, confirming the mock decoder is never called.
2. Remove the mutator, send `Authorization: Bearer fixture-jwt`, and mock `ReactiveJwtDecoder` to return a `Jwt`. Use Mockito to verify `decode("fixture-jwt")`. Explicitly note this test does not check signatures.
3. Use a real `NimbusReactiveJwtDecoder.withPublicKey(...)`, generate a test RSA keypair, and sign RS256 JWTs. Write tests for valid token `200`, invalid signature `401`, expired `401`, and valid token missing scope `403`.
4. Create another WebFlux test class for an opaque-token Resource Server. Use `mockOpaqueToken()` to test policy, then replace it with a Bearer header + real HTTP introspection against WireMock. Verify the path, token form, and `active:false` rejection.
5. If the app acts as an OAuth2/OIDC Client, build a fake Authorization Server and test login redirect and callback with matching session/state. Add cases for wrong callback `state` and wrongly signed ID token; confirm the app **does not** create a login session.
6. Classify each test in your report as **authorization with fake principal**, **authentication interface mock**, **cryptographic/HTTP authentication integration**, or **OAuth2/OIDC protocol integration**.

**Completion Criteria:** You demonstrate through tests that the steps simulated by Spring Security Test actually work with real credentials and protocols. A passing `mockJwt()`/`mockOidcLogin()` test is valid evidence for post-authentication logic, while only real Bearer/JWS/introspection/callback tests provide evidence for the corresponding authentication boundaries.

## References

- [Spring Security — Reactive Testing OAuth2](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOpaqueToken()`, `mockOAuth2Login()`, `mockOidcLogin()`.
- [Spring Security — Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `springSecurity()` and binding `WebTestClient`.
- [Spring Security — Reactive OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): `ReactiveJwtDecoder`, JWT validation, authorities.
- [Spring Security — Reactive OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` and introspection.
- [Spring Security — Reactive OAuth2 Login](https://docs.spring.io/spring-security/reference/reactive/oauth2/login/index.html): authorization code and OAuth2 login in WebFlux.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, issuer/audience, nonce, and validation.
- [RFC 7662 — OAuth2 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request and response.
