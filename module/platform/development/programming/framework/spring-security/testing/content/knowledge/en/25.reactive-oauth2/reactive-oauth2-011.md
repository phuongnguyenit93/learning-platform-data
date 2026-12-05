# Testing Missing or Invalid Tokens with Real Requests Against Application Configuration

A WebFlux test can return `401 Unauthorized` when a token is missing and `403 Forbidden` when a scope is missing, yet still fail to verify the **application's OAuth2 authentication configuration** if the test attaches `Authentication` using `mockJwt()`. Conversely, when sending a JWT string via a real HTTP `Authorization: Bearer ...` header, Spring Security must extract the Bearer token, decode it, check the signature and validity constraints, convert claims into authorities, and only then decide whether to allow access to the endpoint.

This lesson belongs to the **Reactive OAuth2** chapter of the **SPRING_SECURITY_TESTING** module, where learners verify authentication, authorization, and real HTTP protection via `spring-security-test` on both Servlet and Reactive stacks using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC helpers, and allowed/denied cases. The specific focus here is **testing missing or invalid tokens with real requests against application configuration**: using `WebTestClient` over HTTP to a WebFlux application with real `SecurityWebFilterChain`, `ReactiveJwtDecoder`, validators, and converters. External dependencies like JWKS can be replaced with a controllable test HTTP server.

> **Testing goal:** A valid token with the right permissions succeeds; missing tokens, invalid signatures, wrong issuer/audience, or expired/not-yet-valid tokens are blocked at the authentication layer; valid tokens lacking the required scope are blocked at the authorization layer. Each test case must isolate a controlled cause alongside a positive control to avoid false-positive green suites.

## 1. Distinguishing Mock Data from Real Bearer Requests

In Spring Security Reactive, three test styles are frequently confused:

| Identity Mechanism | Execution Path | What Is Proved | What Is Not Proved |
|---|---|---|---|
| `mockUser("alice")` | Spring Security Test injects a mock user into the test server | Authorization with an existing user/role | Whether a JWT token is valid |
| `mockJwt().authorities(...)` | Spring Security Test builds a mock JWT authentication | Scope/authority matcher behavior on test input | Signature, `iss`, `aud`, `exp`, decoder, and default claim mapping |
| `WebTestClient` sending a **real signed Bearer JWT** over HTTP | `AuthenticationWebFilter`/Resource Server → `ReactiveJwtDecoder` → validators/converter → authorization | Full token-processing pipeline executed | Out-of-band flows like IdP issuance or refresh/revocation unless tested separately |

A valid mock test:

```java
client.mutateWith(mockJwt()
        .authorities(
                new SimpleGrantedAuthority(
                        "SCOPE_reports.read")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

Here `mockJwt()` directly supplies an authentication that already has the authority. Spring Security Test does not fetch JWKS or verify any signature from a token string. Such a test should be named something like `userWithReadScopeMayAccessReports`, and must never be used as proof that `jwtSignatureIsVerified`.

An integration test against the application configuration looks like:

```java
client.get()
    .uri("/api/reports")
    .headers(headers ->
            headers.setBearerAuth(signedAccessToken))
    .exchange()
    .expectStatus().isOk();
```

`signedAccessToken` must be a **JWT signed with a test private key**, whose corresponding public key is fetched/read by `ReactiveJwtDecoder` as configured. Do not use `mockJwt()` on this request.

### 1.1. Why Do "Real Requests" Matter?

`WebTestClient` can run in two modes:

- **Mock server / application-context-bound**: `WebTestClient.bindToApplicationContext(...)` or `bindToController(...)`, running through an in-JVM simulated pipeline. Supports `mockJwt()`/`mockUser()` when Spring Security Test is applied.
- **HTTP server-bound**: `WebTestClient.bindToServer().baseUrl("http://localhost:<port>")`, sending HTTP requests over the network to a running WebFlux application. In this mode, auth must be sent via real headers/cookies understood by the server; client-side `mockJwt()` mutations do not travel over the network.

This lesson prioritizes **HTTP server-bound** to give clear evidence that requests are handled by the application's OAuth2 Resource Server configuration. Application-context-bound can still test real filters and decoders if a Bearer header is sent without bypassing security; just avoid confusing `mockJwt()` results with real token verification.

## 2. Path of a Bearer Token in WebFlux

```mermaid
flowchart TD
    C["WebTestClient HTTP request"] --> H["Authorization: Bearer <JWT>"]
    H --> F["SecurityWebFilterChain"]
    F --> AF["AuthenticationWebFilter / Bearer token resolver"]
    AF --> D["ReactiveJwtDecoder"]
    D --> S["Verify RSA signature via public JWKS"]
    S --> V["Validators: issuer, exp, nbf, audience"]
    V -->|Invalid token| U["401 Unauthorized"]
    V -->|Valid token| A["JWT → Authentication + authorities"]
    A --> Z["Authorization: authenticated / SCOPE_reports.read"]
    Z -->|Insufficient permission| X["403 Forbidden"]
    Z -->|Permitted| R["Controller / Service"]
```

Under typical configuration:

- **No Bearer token:** No JWT authentication; endpoints requiring authentication reject the request, usually with `401`.
- **Unreadable Bearer token:** Decoder cannot parse/verify it, usually returning `401` with `WWW-Authenticate: Bearer ...`.
- **Properly signed token with wrong `iss`, `aud`, or expired:** JWT validators reject it, usually returning `401`.
- **Valid token lacking the authority required by the endpoint:** Authenticated, yet blocked by authorization, usually `403`.
- **Valid token with required permissions:** Controller executes and returns the business response.

Statuses `401` or `403` are the expected outcomes in this example, **not universal invariants for every system**. Applications with multiple security chains, custom entry points, CSRF, custom error handlers, or resource-hiding policies using `404` may follow different contracts. Write tests against the actual configuration.

## 3. Scenario Design: Scope-Protected Reactive API

Suppose a reports API exposes two endpoints:

- `GET /api/identity`: requires a valid token, no specific scope required.
- `GET /api/reports`: requires a valid token with the `SCOPE_reports.read` authority.

Sample valid JWT:

```json
{
  "iss": "https://issuer.example.invalid",
  "aud": ["reports-api"],
  "sub": "alice",
  "scope": "reports.read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893459600
}
```

The timestamps above illustrate structure only; **never use a token with hardcoded timestamps as an "unexpired" test fixture**. Generate `iat`, `nbf`, and `exp` relative to the current time or a controlled test clock.

Configuration used:

- Trusted issuer: `https://issuer.example.invalid`.
- Audience for this API: `reports-api`.
- JWS algorithm: `RS256` (RSA + SHA-256).
- Scopes mapped by default from the `scope` claim into `SCOPE_`-prefixed authorities.
- Public key served from a JWKS endpoint. Tests will configure a loopback JWKS server.

**A meaningful test suite must include at least one properly signed JWT returning `200`**, because if the entire JWKS configuration is broken, every invalid request will also return `401`, giving an all-green negative suite that never proved the validator works.

## 4. Dependencies and Application Beans to Keep Real

Examples use Java 17+, Spring Boot 3.x, Spring Security 6.x. Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'

    // Mock only the HTTP JWKS server; keep the real decoder.
    testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Spring Boot manages compatible Spring Security/Jose library versions. Use your project's Boot version and check dependency management rather than manually mixing incompatible Security artifacts.

Sample application configuration:

```yaml
app:
  oauth2:
    issuer: https://issuer.example.invalid
    audience: reports-api
    jwk-set-uri: https://issuer.example.invalid/.well-known/jwks.json
```

Values in `application.yml` serve as sample config. In tests, override only the **properties pointing to test sources**, while loading the real Security class. Never put production private keys, client secrets, or production tokens in docs or test fixtures.

### 4.1. Real ReactiveJwtDecoder with Issuer, Audience, and Time Validation

WebFlux Resource Server configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
public class ReactiveApiSecurityConfig {

    @Bean
    ReactiveJwtDecoder jwtDecoder(
            @Value("${app.oauth2.issuer}") String issuer,
            @Value("${app.oauth2.audience}") String audience,
            @Value("${app.oauth2.jwk-set-uri}") String jwkSetUri) {

        NimbusReactiveJwtDecoder decoder =
                NimbusReactiveJwtDecoder
                        .withJwkSetUri(jwkSetUri)
                        .jwsAlgorithm(SignatureAlgorithm.RS256)
                        .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
                jwt.getAudience() != null
                        && jwt.getAudience().contains(audience)
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                            new OAuth2Error(
                                    "invalid_token",
                                    "Access token is not intended for this API",
                                    null));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTime, audienceValidator));

        return decoder;
    }

    // SecurityWebFilterChain in the next section.
}
```

Typical imports:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
```

`JwtValidators.createDefaultWithIssuer(issuer)` retains default timestamp and issuer checks; `audienceValidator` adds API-specific audience checking. Setting only an audience validator and dropping the default validators risks accepting expired or not-yet-valid tokens. Separate `wrongAudience` and `expiredJwt` tests catch such regressions.

To actually test signatures, `NimbusReactiveJwtDecoder.withJwkSetUri(...)` must run against a valid JWKS public key. Never replace it with:

```java
// Defeats the integration test goal if the mock returns a pre-built JWT:
@MockBean
ReactiveJwtDecoder jwtDecoder;
```

On newer Spring Boot versions using `@MockitoBean`, the same rule applies: if the goal is real token verification, do not mock the decoder.

### 4.2. SecurityWebFilterChain and Real Authorities

Inside `ReactiveApiSecurityConfig`:

```java
@Bean
SecurityWebFilterChain securityWebFilterChain(
        ServerHttpSecurity http) {

    return http
            .authorizeExchange(exchanges -> exchanges
                    .pathMatchers(HttpMethod.GET, "/api/identity")
                        .authenticated()
                    .pathMatchers(HttpMethod.GET, "/api/reports")
                        .hasAuthority("SCOPE_reports.read")
                    .anyExchange().denyAll())
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .oauth2ResourceServer(oauth2 -> oauth2
                    .jwt(Customizer.withDefaults()))
            .build();
}
```

Imports:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
```

We intentionally disable HTTP Basic and form login in this **Bearer-only API** so tests do not accidentally prove another authentication mechanism. If your real application supports multiple login mechanisms, keep the production configuration and test the right chain.

The example uses only `GET`, so it does not depend on CSRF. Never arbitrarily disable CSRF just to make `POST`/`PATCH` tests pass: for write endpoints, test the application's CSRF policy explicitly.

Spring Security Resource Server maps JWT scopes to authorities like `SCOPE_reports.read` when using the default converter. If the application swaps in a custom converter reading `scp`, `roles`, or tenant structures, **keep the production converter in the integration test** and supply accurate raw claims. Never use `.authorities(...)` to force converter outputs and claim real conversion was tested.

### 4.3. Controller Returning Data Only After Protection

```java
@RestController
class ReportsController {

    @GetMapping("/api/identity")
    Mono<Map<String, String>> identity(Mono<Principal> principal) {
        return principal.map(p ->
                Map.of("subject", p.getName()));
    }

    @GetMapping("/api/reports")
    Mono<Map<String, String>> reports(Mono<Principal> principal) {
        return principal.map(p ->
                Map.of(
                        "subject", p.getName(),
                        "data", "AUTHORIZED_REPORT_MARKER"));
    }
}
```

Imports:

```java
import java.security.Principal;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;
```

`AUTHORIZED_REPORT_MARKER` is placeholder data used to verify that blocked responses **never contain** business data. A real app should also include services/repositories and resource-ownership checks where needed; `hasAuthority("SCOPE_reports.read")` only enforces endpoint-level scopes, not that a user owns a specific resource.

## 5. Creating a Local JWKS and Real Signed JWTs

To make tests repeatable without calling a real IdP, generate **two RSA keypairs**:

1. `TRUSTED`: private key used to sign valid tokens, public key served via JWKS.
2. `UNTRUSTED`: a different private key intentionally sharing the same `kid`, whose public key is **not** placed in JWKS.

Using the same `kid` when testing a bad signature ensures the test reaches signature verification against a resolved public key; if the `kid` did not exist, the decoder could fail early due to a missing key rather than proving signature verification failed.

A JWKS has the structure:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "demo-key-1",
      "n": "<base64url RSA modulus>",
      "e": "AQAB"
    }
  ]
}
```

You do not need to build `n`/`e` manually; Nimbus JOSE/JWT exports the public JWK from an RSA test key. **Never** return the private exponent `d` or private key in the HTTP JWKS.

### 5.1. Factory Generating Keys and Signing JWTs

```java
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
                "Could not generate test key", ex);
    }
}
```

JWT signing helper:

```java
private static String signJwt(
        RSAKey signingKey,
        String issuer,
        List<String> audiences,
        String scope,
        Instant notBefore,
        Instant expiresAt) throws Exception {

    JWTClaimsSet.Builder claims = new JWTClaimsSet.Builder()
            .jwtID(UUID.randomUUID().toString())
            .issuer(issuer)
            .subject("alice")
            .audience(audiences)
            .issueTime(Date.from(
                    Instant.now().minusSeconds(60)))
            .notBeforeTime(Date.from(notBefore))
            .expirationTime(Date.from(expiresAt));

    if (scope != null) {
        claims.claim("scope", scope);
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
```

Place these helpers inside a test class; never embed test-token-generation code in production code. Timestamps should sit well outside clock skew in negative `exp`/`nbf` tests. Tokens built by this fixture **are real signed JWTs**, unlike `Jwt` objects constructed inside `.with(mockJwt())`.

## 6. Integration Test Suite Sending Requests Over Real HTTP

Below is a test suite runnable alongside the configuration and controller in section 4. The test class assumes the project has a Spring Boot WebFlux application (`@SpringBootApplication`) picking up the sample beans. Swap in `@SpringBootTest(classes = ...)` if the project uses another package layout.

**Implementation idea:** `MockWebServer` acts as the **JWKS endpoint**, while `WebTestClient.bindToServer()` sends HTTP requests to Spring Boot Reactive listening on a random port. The decoder and filter chain in the application remain real beans.

### 6.1. Test Class and JWKS Environment

```java
@SpringBootTest(
        webEnvironment =
                SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReactiveBearerTokenIT {

    static final String EXPECTED_ISSUER =
            "https://issuer.example.invalid";
    static final String EXPECTED_AUDIENCE =
            "reports-api";

    static final RSAKey TRUSTED =
            newRsaKey("demo-key-1");
    static final RSAKey UNTRUSTED =
            newRsaKey("demo-key-1");

    static final MockWebServer JWKS_SERVER =
            startJwksServer();

    @LocalServerPort
    int port;

    WebTestClient client;

    @DynamicPropertySource
    static void tokenConfig(DynamicPropertyRegistry registry) {
        registry.add("app.oauth2.issuer",
                () -> EXPECTED_ISSUER);
        registry.add("app.oauth2.audience",
                () -> EXPECTED_AUDIENCE);
        registry.add("app.oauth2.jwk-set-uri",
                () -> JWKS_SERVER.url("/jwks").toString());
    }

    @BeforeEach
    void bindToRunningServer() {
        client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();
    }

    private static MockWebServer startJwksServer() {
        MockWebServer server = new MockWebServer();

        // Publish only the public JWK of the trusted key.
        String jwks = new JWKSet(
                TRUSTED.toPublicJWK()).toString();

        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(
                    RecordedRequest request) {

                if ("/jwks".equals(request.getPath())) {
                    return new MockResponse()
                            .setResponseCode(200)
                            .setHeader("Content-Type",
                                    "application/json")
                            .setBody(jwks);
                }

                return new MockResponse()
                        .setResponseCode(404);
            }
        });

        try {
            server.start();
            return server;
        } catch (IOException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    static String token(
            RSAKey key,
            String issuer,
            List<String> audience,
            String scope,
            Instant nbf,
            Instant exp) throws Exception {

        return signJwt(
                key, issuer, audience, scope, nbf, exp);
    }

    static String validToken(String scope) throws Exception {
        Instant now = Instant.now();

        return token(
                TRUSTED,
                EXPECTED_ISSUER,
                List.of(EXPECTED_AUDIENCE),
                scope,
                now.minusSeconds(60),
                now.plusSeconds(600));
    }

    @AfterAll
    static void closeJwksServer() throws IOException {
        JWKS_SERVER.shutdown();
    }

    // Test methods in the following sections.
}
```

The `newRsaKey`/`signJwt` helpers from section 5 live inside `ReactiveBearerTokenIT` itself or in an imported test fixture. The JWKS server must be running when the decoder loads keys, so `@DynamicPropertySource` points to the already-started server before `ApplicationContext` creates beans.

Required imports for the test class:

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
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpHeaders;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.reactive.server.WebTestClient;

import java.io.IOException;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.UUID;
```

The tests below go in the `// Test methods` section of the class above. They demonstrate an **isolated failure-cause test suite** and can be adapted to real configurations/endpoints.

### 6.2. Positive Control: Valid JWT with Required Scope Is Allowed

```java
@Test
void validBearerTokenCanAccessReports() throws Exception {
    String jwt = validToken("reports.read");

    client.get()
            .uri("/api/reports")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.subject").isEqualTo("alice")
            .jsonPath("$.data")
                .isEqualTo("AUTHORIZED_REPORT_MARKER");
}
```

This is a **mandatory test**. It proves the JWKS path works, the decoder accepts the signature and validators, the converter creates the right authority, and the matcher grants access.

Add a control separating authentication from scope:

```java
@Test
void validTokenWithoutReportScopeCanStillReadIdentity()
        throws Exception {
    String jwt = validToken("unrelated.scope");

    client.get()
            .uri("/api/identity")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.subject").isEqualTo("alice");
}
```

When a valid token lacking the report scope receives `403` on `/api/reports` yet `200` on `/api/identity`, you have stronger evidence that **authentication succeeded while authorization on the reports endpoint failed**.

### 6.3. Missing Token: Rejected Before Controller

```java
@Test
void missingBearerTokenIsUnauthorized() {
    client.get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isUnauthorized();
}
```

Do not add `.mutateWith(mockUser(...))`, Basic credentials, session cookies, or a mock JWT. The request must be truly **anonymous**. Even if an earlier request carried a token, verify subsequent requests do not accidentally inherit headers from `defaultHeader(...)` or shared client state.

You can also assert the response leaks no data:

```java
@Test
void unauthorizedResponseDoesNotLeakReport() {
    client.get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isUnauthorized()
            .expectBody(String.class)
            .consumeWith(result -> {
                String body = result.getResponseBody();
                assertThat(body == null ? "" : body)
                        .doesNotContain(
                                "AUTHORIZED_REPORT_MARKER");
            });
}
```

AssertJ import:

```java
import static org.assertj.core.api.Assertions.assertThat;
```

In production, also verify relevant headers, cookies, logs, and DB state; the marker only illustrates response checking.

### 6.4. Token Is Not a Valid JWT

```java
@Test
void malformedBearerTokenIsUnauthorized() {
    client.get()
            .uri("/api/reports")
            .headers(headers -> headers.setBearerAuth(
                    "not.a.valid.signed.jwt"))
            .exchange()
            .expectStatus().isUnauthorized();
}
```

The request uses the Bearer scheme, yet the payload is not a signed token accepted by the decoder. This test verifies parse/decoder error handling. Never replace it with `mockJwt().jwt(jwt -> ...)`, because the mock API builds a valid JWT object directly in the security context.

### 6.5. Token Signed with Wrong Private Key

```java
@Test
void jwtSignedByWrongKeyIsUnauthorized() throws Exception {
    Instant now = Instant.now();

    String jwt = token(
            UNTRUSTED,
            EXPECTED_ISSUER,
            List.of(EXPECTED_AUDIENCE),
            "reports.read",
            now.minusSeconds(60),
            now.plusSeconds(600));

    client.get()
            .uri("/api/reports")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isUnauthorized();
}
```

`UNTRUSTED` uses the **same `kid`** with a different private key. The decoder fetches `TRUSTED`'s public key from JWKS and therefore rejects the signature created by `UNTRUSTED`. If a test used a non-existent `kid`, `401` might happen due to key lookup failure rather than signature verification failure.

### 6.6. Properly Signed Token with Wrong Issuer

```java
@Test
void jwtWithWrongIssuerIsUnauthorized() throws Exception {
    Instant now = Instant.now();

    String jwt = token(
            TRUSTED,
            "https://another-issuer.example.invalid",
            List.of(EXPECTED_AUDIENCE),
            "reports.read",
            now.minusSeconds(60),
            now.plusSeconds(600));

    client.get()
            .uri("/api/reports")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isUnauthorized();
}
```

Signature, audience, and timestamps are valid; only the issuer changed. If production drops `JwtValidators.createDefaultWithIssuer(...)`, this test turns red.

### 6.7. Properly Signed Token with Wrong Audience

```java
@Test
void jwtWithWrongAudienceIsUnauthorized() throws Exception {
    Instant now = Instant.now();

    String jwt = token(
            TRUSTED,
            EXPECTED_ISSUER,
            List.of("payments-api"),
            "reports.read",
            now.minusSeconds(60),
            now.plusSeconds(600));

    client.get()
            .uri("/api/reports")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isUnauthorized();
}
```

A validly signed token intended for `payments-api` must not access `reports-api`. Never check audience via `contains()` on a raw serialized JSON string; compare against the parsed audience collection.

### 6.8. Expired JWT and Not-Yet-Valid JWT

```java
@Test
void expiredJwtIsUnauthorized() throws Exception {
    Instant now = Instant.now();

    String jwt = token(
            TRUSTED,
            EXPECTED_ISSUER,
            List.of(EXPECTED_AUDIENCE),
            "reports.read",
            now.minusSeconds(1200),
            now.minusSeconds(600));

    client.get()
            .uri("/api/reports")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isUnauthorized();
}

@Test
void jwtBeforeNotBeforeIsUnauthorized() throws Exception {
    Instant now = Instant.now();

    String jwt = token(
            TRUSTED,
            EXPECTED_ISSUER,
            List.of(EXPECTED_AUDIENCE),
            "reports.read",
            now.plusSeconds(600),
            now.plusSeconds(1200));

    client.get()
            .uri("/api/reports")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isUnauthorized();
}
```

The ±600-second offsets sit well outside typical clock skew. If an `exp` test expires by only 1 second, the validator may accept it due to skew, making test results depend on CI speed. To test **exact `exp`/`nbf` boundaries**, inject a controllable clock and skew configuration rather than relying on wall-clock time.

### 6.9. Valid Token Missing the Required Scope

```java
@Test
void validTokenWithoutRequiredScopeIsForbidden()
        throws Exception {

    String jwt = validToken("reports.export");

    client.get()
            .uri("/api/reports")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isForbidden();
}
```

This test shows how `401` and `403` differ:

- The token here has a **valid signature, valid issuer/audience, and is unexpired** → authentication succeeds.
- The `scope` claim is only `reports.export` → default converter creates `SCOPE_reports.export`.
- The endpoint requires `SCOPE_reports.read` → authorization returns `403`.

A test suite checking only `403` is insufficient without `validBearerTokenCanAccessReports`: the endpoint might return `403` unconditionally due to a broken matcher or misbehaving chain.

### 6.10. Calling Two Requests Back-to-Back to Catch Identity Leakage

```java
@Test
void validRequestDoesNotAuthenticateNextAnonymousRequest()
        throws Exception {

    String jwt = validToken("reports.read");

    client.get()
            .uri("/api/identity")
            .headers(headers -> headers.setBearerAuth(jwt))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.subject").isEqualTo("alice");

    client.get()
            .uri("/api/identity")
            .exchange()
            .expectStatus().isUnauthorized();
}
```

This test assumes a stateless Bearer API with no separate login/session authentication. The default HTTP client in the example does not carry Bearer tokens onto subsequent requests; Spring Reactive Security context is scoped to the **request/subscription**. If tests use session cookies, verify state retention separately against the app's contract.

## 7. Why Run Real HTTP Instead of `mockJwt()`?

The two snippets below look similar at first glance yet differ greatly in coverage.

**Mock form:**

```java
webTestClient
    .mutateWith(mockJwt()
        .jwt(jwt -> jwt.subject("alice")
                .claim("scope", "reports.read"))
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

`mockJwt()` helps test authorization logic once authentication exists. Yet even if production has a broken decoder, wrong audience, or broken scope mapping, this test still passes because it manually attaches a valid authority.

**Integration form:**

```java
webTestClient.get()
    .uri("/api/reports")
    .header(HttpHeaders.AUTHORIZATION,
            "Bearer " + validToken("reports.read"))
    .exchange()
    .expectStatus().isOk();
```

In the integration form:

1. The `Authorization` header travels over HTTP.
2. Resource Server resolves the Bearer token.
3. `ReactiveJwtDecoder` verifies the JWT signature against trusted keys.
4. Validators check issuer, audience, and timestamps.
5. The real converter builds principal/authorities.
6. Real authorization applies the policy on `/api/reports`.
7. The controller runs only when the request is valid.

Do not name or structure tests in a way that misleads readers. Make clear which tests **mock authentication** and which **send signed tokens over HTTP**. Both styles are valuable and complement each other.

## 8. Status Codes, WWW-Authenticate, and Assertion Precision

OAuth2 Resource Server returns Bearer-related errors according to Spring Security policy and entry point configuration. Under defaults, rejections due to missing tokens or invalid JWTs typically return `401` with a `WWW-Authenticate` header starting with `Bearer`. Valid tokens lacking required authorities typically return `403`.

A test can check for the presence of the Bearer challenge:

```java
client.get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader()
    .valueMatches(
            HttpHeaders.WWW_AUTHENTICATE,
            "Bearer.*");
```

Details like `error="invalid_token"`, `error_description`, and `error_uri` vary by scenario and custom configuration. Avoid hardcoding exact error strings unless the API contract specifies them. More importantly, **never expose raw token values or sensitive data in error responses**.

| HTTP | Scenario in Example | Enforcing Layer |
|---|---|---|
| `200` | Valid JWT with `reports.read` | Decoder + validators + converter + authorization |
| `401` | Missing token | Entry point because unauthenticated |
| `401` | Unparseable Bearer | Decoder |
| `401` | JWT with invalid signature | Decoder / signature verification |
| `401` | JWT with wrong issuer/audience | Validators |
| `401` | Expired / not-yet-valid JWT | Timestamp validator |
| `403` | Valid JWT missing `reports.read` | HTTP authorization |
| `403` on write request | May be CSRF if policy enables it | CSRF filter; needs dedicated case to distinguish |

If a `POST`/`PATCH` test receives `403` without sending CSRF when configured, the result does not prove the user lacked permissions. To test scopes on write requests, supply a valid CSRF token if required; or test against a genuine Bearer-only API configured without CSRF on that chain.

## 9. False Positives Caused by Misconfiguration

These patterns make a test suite look thorough while skipping the actual pipeline.

### 9.1. Replacing the Decoder with a Mock

```java
// Do not use for suites testing real signature/issuer/audience checks.
@MockitoBean
ReactiveJwtDecoder decoder;
```

When a mocked decoder returns a valid JWT, tests can return `200` even when production fails to verify signatures or audiences. Mock the decoder only when **intentionally** testing an isolated downstream unit.

### 9.2. Omitting Security Filters in WebTestClient

If you manually build:

```java
WebTestClient client =
        WebTestClient.bindToController(
                new ReportsController())
                .build();
```

you are unlikely to have attached `SecurityWebFilterChain`. A `200` on a tokenless request happens because filters were bypassed. When testing filters/resource servers, run `@SpringBootTest` or `WebTestClient.bindToApplicationContext(context).apply(springSecurity())` with the proper context, and do **not** use `mockJwt()` for validator tests.

### 9.3. Request Matching the Wrong Security Matcher

In applications with multiple `SecurityWebFilterChain` beans, a higher-precedence chain may match `/api/reports` before the Resource Server chain; tests then verify a different policy. Use real endpoints and check `securityMatcher`, ordering, and request paths. Do not invent separate demo routes and assume the whole system shares identical protection.

### 9.4. Negative Tokens Failing Multiple Conditions at Once

A token that is **expired**, **badly signed**, and **wrong-audience** returning `401` does not prove the audience check works. To test audience, use a valid signature, valid issuer, and valid timestamps; change only `aud`. For bad-signature tests, keep all claims valid. Each negative test should intentionally break **one** condition so results stay meaningful.

### 9.5. No Positive Control

If the JWKS URI is wrong, every token returns `401`; all invalid-token tests still pass. Always ensure a valid token signed with a JWKS key **receives `200`** before drawing conclusions from negative cases.

### 9.6. Blindly Trusting Any JWT as an Access Token

OIDC ID tokens and OAuth2 access tokens can both be JWTs, yet **serve different purposes**. A validly signed token must not call an API if it lacks the required audience, token type, scopes, or IdP-contract rules. When providers emit claims like `token_use` or `typ`, add matching validators in **application configuration** and write a negative test rejecting ID-like tokens.

## 10. When the Application Uses Opaque Tokens Instead of JWTs

Not every OAuth2 access token is a JWT. For opaque tokens, a Resource Server can call an **introspection endpoint** instead of verifying JWT signatures:

```java
@Bean
SecurityWebFilterChain apiFilter(
        ServerHttpSecurity http) {

    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/api/reports")
                .hasAuthority("SCOPE_reports.read")
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

This is an **alternative configuration** for applications choosing opaque tokens; do not mix it with the previous JWT decoder without a clear authentication manager/resolver design.

To test opaque tokens with **real introspection via an HTTP stub**:

1. Keep the active `ReactiveOpaqueTokenIntrospector`/Resource Server configuration whenever possible.
2. Have the test introspection endpoint return JSON with `"active": true`, `"scope": "reports.read"`, `"sub": "alice"` for valid tokens.
3. Send `Authorization: Bearer opaque-valid-123`; assert `/api/reports` succeeds.
4. Have the introspection endpoint return `"active": false` for invalid/expired/revoked tokens; assert `401`.
5. Test an `"active": true` token with only scope `reports.export`; assert `403`.
6. Verify client authentication sent to the introspection endpoint if required by the profile, without logging client secrets.

Example JSON introspection response:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "reports.read",
  "client_id": "reports-client",
  "exp": 1893459600
}
```

Tests must match the **exact token type and authentication mechanism used in production**. Do not create `"opaque-valid-123"` and expect `NimbusReactiveJwtDecoder` to accept it; a JWT decoder is not an introspector.

## 11. Outbound OAuth2 Client Testing Differs from Inbound Resource Server Testing

A Reactive app sometimes acts as an **OAuth2 Client** sending tokens to another API, rather than or in addition to being a Resource Server receiving user tokens.

- In an **inbound Resource Server**, requests to `/api/reports` carry `Authorization: Bearer ...`; tests verify decoder/introspector, authorities, and server HTTP status.
- In an **outbound OAuth2 Client**, services use `ReactiveOAuth2AuthorizedClientManager`/`ServerOAuth2AuthorizedClientExchangeFilterFunction` to acquire tokens and attach Bearer headers to outbound API calls; tests verify sent headers, refresh/re-authorization, and downstream `401`/`403` handling.

These two paths have distinct boundaries and outcomes.

Example `WebClient` sending HTTP to a mocked downstream server:

```java
WebClient client = WebClient.builder()
        .baseUrl("http://localhost:9001")
        .build();

Mono<String> response =
        client.get()
                .uri("/remote/reports")
                .headers(headers ->
                        headers.setBearerAuth("token-test"))
                .retrieve()
                .bodyToMono(String.class);
```

In a test targeting outbound behavior, replace port `9001` with the HTTP stub's port. Verify the stub receives `Authorization: Bearer token-test`; make the stub return `401` on missing tokens or `403` on insufficient scope; then assert the app's service handles downstream errors per contract. To test **the manager acquiring/refreshing tokens**, use the real manager/provider and a test token endpoint rather than hardcoding headers in the main test.

Never attribute a `401` response from a **downstream API** to the **client app's** `SecurityWebFilterChain`. Clearly state which server produced each response.

## 12. Verifying Reactor Code When Authentication Fails

In WebFlux, the security context lives in the request's Reactor context. When a Bearer token is invalid:

- The decoder emits an error signal, which Spring Security turns into an authentication failure.
- Protected controllers/routes are never executed.
- No trusted authentication reaches business logic as it would with a valid token.

This is why real HTTP request tests are necessary, rather than building a `Mono<Authentication>` inside a service and asserting a simulated `401`.

For an **isolated service unit test**, you can still use `StepVerifier` to check internal service policies:

```java
Authentication alice =
        UsernamePasswordAuthenticationToken.authenticated(
                "alice",
                "N/A",
                AuthorityUtils.createAuthorityList(
                        "ROLE_USER"));

Mono<String> pipeline =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName)
                .contextWrite(
                        ReactiveSecurityContextHolder
                                .withAuthentication(alice));

StepVerifier.create(pipeline)
        .expectNext("alice")
        .verifyComplete();
```

This test proves **Reactor Context was populated** for the publisher, not that a Bearer token was decoded. Keep both test groups with distinct goals.

### 12.1. Do Not Use the Test Thread's ThreadLocal as Proof for Requests

In WebFlux, setting:

```java
SecurityContextHolder.getContext()
        .setAuthentication(alice);
```

on a JUnit thread does not mean the server sees `alice` during a real HTTP request, especially across event-loop threads and subscriptions. For integration requests, the Bearer header is the authentication source; for publisher unit tests, use `ReactiveSecurityContextHolder.withAuthentication(...)` or properly bound Spring Security Test tools.

### 12.2. Do Not Detach Subscriptions Inside Business Code

An async service calling `.subscribe()` and emitting events can lose context/correlation or execute side effects after a response already finished. When testing access denial, verify code never processes unauthorized requests on a detached stream. Designing services to return `Mono`/`Flux` to callers and composing with `flatMap`, `then`, etc., lets Spring Security enforce request boundaries cleanly.

## 13. Do Not Assert Status Only: Verify Data and Side Effects

A route returning `401/403` alone does not guarantee no sensitive data leaked or mutations occurred. For write endpoints, add checks such as:

```java
@Test
void invalidBearerTokenDoesNotUpdateReport()
        throws Exception {

    String before =
            reportRepository.findById(reportId)
                    .blockOptional()
                    .orElseThrow()
                    .getTitle();

    client.patch()
            .uri("/api/reports/{id}", reportId)
            .headers(headers ->
                    headers.setBearerAuth("malformed-token"))
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("""
                    {"title":"TAMPERED"}
                    """)
            .exchange()
            .expectStatus().isUnauthorized();

    String after =
            reportRepository.findById(reportId)
                    .blockOptional()
                    .orElseThrow()
                    .getTitle();

    assertThat(after).isEqualTo(before);
}
```

This is an **illustrative variation**, runnable only when the project actually has a PATCH endpoint, repository, and `reportId` fixture. If CSRF is enforced, write-request tests must account for CSRF to isolate the block cause. In the malformed-JWT example, the decoder must block before the controller; when testing missing-scope authorization on PATCH, ensure the request satisfies all earlier layers.

For Reactive repositories, use `StepVerifier` to inspect before/after state or use an isolated test transaction; avoid `.block()` in **production event loops**, though in a JUnit thread it may be used deliberately to capture snapshots. When async side effects exist (events, emails, queues), await completion signals or fake external ports and confirm no unauthorized side effects occur.

| Verification Level | State to Observe | Technique |
|---|---|---|
| HTTP | `401`/`403` per contract | `WebTestClient.expectStatus()` |
| Response | Contains no secret marker | `expectBody`, JSONPath, headers/cookies |
| Database | Record unchanged | Re-query repository after request |
| Queue/events | No business event emitted | Fake publisher, outbox, spy on external port |
| Token/session | No authenticated session granted from bad token | Follow-up anonymous request, session assertions |
| Positive control | Valid token with permissions succeeds | `200`/`204` case and expected business state |

For rejected requests, policy-mandated audit logs may still be written; "no unauthorized business side effects" is distinct from "no audit/logging activity at all."

## 14. Required Test Matrix

| ID | Bearer Token | Signature | `iss` | `aud` | Time | Scope | Expected |
|---|---|---|---|---|---|---|---|
| T01 | Missing | — | — | — | — | — | `401` |
| T02 | Not a JWT | Unparseable | — | — | — | — | `401` |
| T03 | JWT signed with other key | Invalid | Valid | Valid | Unexpired | `reports.read` | `401` |
| T04 | Cryptographically valid JWT | Valid | Wrong | Valid | Unexpired | `reports.read` | `401` |
| T05 | Cryptographically valid JWT | Valid | Valid | Wrong | Unexpired | `reports.read` | `401` |
| T06 | Cryptographically valid JWT | Valid | Valid | Valid | Expired | `reports.read` | `401` |
| T07 | Cryptographically valid JWT | Valid | Valid | Valid | Future `nbf` | `reports.read` | `401` |
| T08 | Cryptographically valid JWT | Valid | Valid | Valid | Unexpired | `reports.export` | `403` on `/api/reports` |
| T09 | Cryptographically valid JWT | Valid | Valid | Valid | Unexpired | `reports.read` | `200` on `/api/reports` |
| T10 | Valid JWT missing read scope | Valid | Valid | Valid | Unexpired | `reports.export` | `200` on `/api/identity` |
| T11 | Request after a valid request | Missing | — | — | — | — | `401`, no principal leakage |
| T12 | Valid JWT with other roles/claims | Valid | Valid | Valid | Unexpired | Per policy | Assert authority converter per config |
| T13 | JWT with wrong token type | Valid | Valid | Valid | Unexpired | Has scope | Rejected if IdP policy requires token type |
| T14 | JWT missing audience | Valid | Valid | Missing | Unexpired | `reports.read` | `401` if audience is required |
| T15 | JWT `aud` containing multiple audiences | Valid | Valid | Includes `reports-api` | Unexpired | `reports.read` | `200` if policy allows |
| T16 | Unauthorized write request | Invalid or missing permission | Per case | Per case | Per case | Per case | HTTP rejected and DB/events unchanged |

Name each case after the **security behavior** it tests, such as `expiredJwtIsUnauthorized`, `wrongAudienceIsUnauthorized`, `validTokenWithoutRequiredScopeIsForbidden`. Never write a generic test named `returns401`: reviewers cannot tell which condition it guards.

## 15. When Should You Not Use a Self-Signed Mock JWT?

If the production Resource Server uses:

- **Opaque tokens**: test with an introspection server; a self-signed JWT does not exercise the right path.
- **HMAC-signed JWTs**: verification differs from RSA/JWKS; test per real configuration and avoid hardcoding production secrets.
- **Multi-issuer JWTs**: requires an issuer resolver/manager, each with its own JWKS and validators; verify issuer A tokens never map to issuer B.
- **mTLS/DPoP sender-constrained tokens**: requires HTTP-layer proof-of-possession beyond the JWT; a plain Bearer token is insufficient to validate that security profile.
- **Tenant/client-type token binding**: check `azp`, `client_id`, `token_use`, `tenant_id` where mandated by policy, with corresponding negative cases.
- **Token introspection with revocation**: test `active=false`/revocation via a test AS; a stateless signed JWT is not automatically invalidated just because a test flips an in-memory flag.

Therefore, before writing fixtures, establish the **application's token policy**. This lesson's goal is *sending real requests matching the active configuration*, not forcing every OAuth2 Resource Server onto one token format.

## 16. Common CI Issues

| Symptom | Common Cause | Resolution |
|---|---|---|
| Every JWT returns `401` | Wrong JWKS URL, mismatched public key, wrong issuer | Run the positive case first; check JWKS server and config readback |
| Valid JWT still returns `403` | Missing scope, `SCOPE_` prefix mismatch, wrong security matcher | Inspect claims/authorities converter and endpoint policy |
| Wrong-issuer JWT still returns `200` | Issuer validator omitted or decoder mocked | Keep production validator, test token with only wrong issuer |
| Wrong-audience JWT still returns `200` | Missing audience validator | Add rule from API requirements and test wrong audience |
| Expired JWT still returns `200` | Missing timestamp validator or expiry within clock skew | Keep defaults and pick expiry well in the past |
| `mockJwt()` always returns `200` | Test supplies authorities directly | Run real signed Bearer header tests |
| Test gets `403` from CSRF | Write request missing CSRF | Separate CSRF tests from scope tests; supply valid CSRF when needed |
| Test connects to wrong port | `WebTestClient` hitting another server | Bind to the test app's `@LocalServerPort` |
| JWKS server stops early | Lifecycle out of sync with `ApplicationContext` | Keep JWKS server alive as long as the decoder uses it |
| Test results flake over time | `exp`/`nbf` close to clock skew | Generate relative timestamps or use a test clock |
| Test uses `@WithMockUser` and claims JWT was verified | Bypassed decoder | Separate mock-principal tests from real Bearer tests |
| Response is `401` yet DB was modified | Side effect occurred before authorization | Review filter/service flow and assert post-request state |
| CI depends on external IdP | Network/credentials/rate limits | Use controlled JWKS/IdP stubs for integration, separate E2E |
| `Authorization` appears in CI logs | Unprotected request logging/capture | Mask Bearer tokens, never log secrets |
| Tests pass with security disabled | Test route bypasses real chain | Test unauthenticated request; must be blocked alongside positive control |

### Managing JWKS Server Lifecycle

The sample test uses `@AfterAll` to shut down `MockWebServer`. In large suites, Spring may **cache `ApplicationContext`** across classes; if a context holding a decoder is reused after its JWKS server stopped, outcomes can depend on key caching and execution order. Design the JWKS server to match the test suite/context lifetime, isolate contexts for specific test classes, or align test lifecycles consistently. There is no need to call `Thread.sleep()` to "wait for token expiration."

### Never Store Real Tokens

All keys and tokens in tests must be test data. Never download a real IdP private key, never commit real Bearer tokens in test fixtures, and never print headers carrying credentials to centralized logs. When capturing requests to JWKS or resource server stubs, log **request type and status**; only store dummy credentials worthless outside tests.

## 17. Applying This to an Existing Application

Suppose a Spring Boot Reactive app has `GET /api/orders` protected by `SCOPE_orders.read`.

**Step 1 — Document the security contract:** Which `SecurityWebFilterChain` handles the endpoint, JWT vs. opaque tokens, JWKS/introspection location, exact issuer/audience, and scope claim. For JWTs, note trusted algorithms and converters.

**Step 2 — Build the test environment:** Boot the app with `@SpringBootTest(RANDOM_PORT)` and point JWKS/introspection to a local HTTP server. Keep real decoder/validator/converter beans and the real filter chain. Connect `WebTestClient.bindToServer()` to the assigned port.

**Step 3 — Create a positive control:** A JWT signed with the test private key, public key in JWKS, valid `iss`/`aud`, unexpired, and `scope=orders.read`. Assert `200` and expected placeholder data.

**Step 4 — Test missing and invalid tokens:** Send a request with no Bearer header; send malformed, badly signed, wrong-issuer/audience, and expired tokens. Assert `401` with no business data leaked.

**Step 5 — Test valid tokens lacking permission:** Use a valid token with another scope. Assert `403` on the protected endpoint and `200` on an authentication-only endpoint to isolate the failure cause.

**Step 6 — Test resource-level authorization:** If an order belongs to another tenant/user, use a valid token with the right scope but without ownership, checking status and verifying DB state remains unchanged. A valid scope does not automatically grant access to every object.

**Step 7 — Test side effects:** For `POST/PATCH/DELETE`, snapshot DB/outbox/email gateway state, send unauthorized requests, and verify no unauthorized writes occur. Distinguish CSRF, role/scope, and ownership checks.

**Step 8 — Integrate into CI:** Keep fast mock tests for wide permission matrices alongside a real signed-token integration suite to catch decoder/validator/converter/filter regressions. Never conflate their results.

### Self-Check Questions

**1.** `mockJwt()` returns `200` for a request: does that prove JWT signatures are verified? **No.** `mockJwt()` already supplied authentication to the test.

**2.** A wrong-`aud` token returns `401`: is that enough to conclude the audience validator works? **Only if** the token still has a valid signature, issuer, and timestamps, paired with a passing valid-audience control token.

**3.** A valid token lacking scope receives `403`: is this an authentication or authorization failure? **Authorization**, assuming the token was actually accepted by the decoder and not blocked earlier by another filter.

**4.** A test uses `WebTestClient.bindToServer()` with `.mutateWith(mockJwt())` on the client: will the server automatically receive the mock JWT? **No.** Over the network the server sees HTTP headers/cookies, not the test client's local security context.

**5.** An endpoint returns `401` yet a record was modified before the handler ended: is status assertion enough to protect data? **No.** Always assert persisted state and side effects.

**6.** How should an opaque token be verified? **Introspection** (or the product's configured mechanism)—do not force it through a JWT decoder just because an example used JWT.

## 18. References

- [Spring Security — Reactive OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html)
- [Spring Security — Reactive OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html)
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security API — NimbusReactiveJwtDecoder](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/oauth2/jwt/NimbusReactiveJwtDecoder.html)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)

When testing **missing or invalid tokens**, the question is not just "does the endpoint return `401` or `403`?"—it is **which authentication path the request traveled, which exact constraint failed, and whether the application kept data safe**. Using `WebTestClient` to send signed Bearer tokens over HTTP to a real WebFlux application, with its real decoder, validators, and security chain, lets you verify those questions directly. `mockJwt()` and `mockUser()` remain valuable for fast authorization testing, provided they stay in their proper scope so tests never create a false sense of security.
