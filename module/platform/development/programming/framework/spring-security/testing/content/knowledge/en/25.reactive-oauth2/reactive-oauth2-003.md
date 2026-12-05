# Mock ReactiveJwtDecoder vs. Real Decoder

When testing a Spring WebFlux OAuth2 Resource Server, you can supply a JWT identity to a request in at least three ways: attach a mock `Authentication` with `mockJwt()`; send a bearer token and replace `ReactiveJwtDecoder` with a mock; or send a **real signed JWT** so `NimbusReactiveJwtDecoder` fetches keys from JWKS and verifies the token. All three are useful, but **each proves a different scope**.

This lesson belongs to the **Reactive OAuth2** chapter of the `SPRING_SECURITY_TESTING` module, where learners verify authentication, authorization, and HTTP security with `spring-security-test` across both Servlet and Reactive stacks. The focus here is WebFlux with `WebTestClient`, `ReactiveJwtDecoder`, Reactor `SecurityContext`, and allowed/denied access cases. We will build the same API and compare mock tests with real-decoder tests, pointing out where false positives can arise.

> **Principle:** Do not write `.mutateWith(mockJwt())` and conclude that you have tested JWT signature verification, issuer, audience, token expiration, or JWKS connectivity. Do not mock `ReactiveJwtDecoder` and conclude that the production decoder works properly.

## 1. The Role of ReactiveJwtDecoder in the Resource Server Flow

An HTTP request sent to the application:

```http
GET /api/reports/q4 HTTP/1.1
Host: localhost:8080
Authorization: Bearer eyJhbGciOiJSUzI1NiIsImtpZCI6ImsxIn0...
```

When the application configures `oauth2ResourceServer().jwt()`, Spring Security WebFlux extracts the bearer token, calls `ReactiveJwtDecoder.decode(String)` to decode and verify the JWT, and then uses a converter to build an `Authentication` and place it into the Reactor security context. HTTP/method security rules inspect the authorities on that `Authentication`.

```mermaid
flowchart TD
    A["WebTestClient: GET /api/reports/q4"] --> B{Test setup approach}
    B -- "mutateWith(mockJwt())" --> C["Authentication/Jwt pre-built by test configurer"]
    B -- "Authorization: Bearer ..." --> D["ServerAuthenticationConverter extracts bearer"]
    D --> E["ReactiveJwtAuthenticationManager"]
    E --> F["ReactiveJwtDecoder.decode(token)"]
    F --> G["ReactiveJwtAuthenticationConverter"]
    C --> H["AuthorizationWebFilter: hasAuthority"]
    G --> H
    H --> I{Has SCOPE_reports.read?}
    I -- Yes --> J[Controller calls business logic]
    I -- No --> K[403 if authenticated but lacking permission]
    F -. "mock decoder" .-> L["Returns stubbed Jwt/Mono.error, skipping real signature check"]
    F -. "real decoder" .-> M["Checks signature, time, issuer, audience, and may fetch JWKS"]
```

The `mockJwt()` branch **does not** go through `ReactiveJwtDecoder`. Both bearer branches can go through the authentication manager layer; the difference lies in whether `decode(...)` returns data staged by Mockito or performs real decoder verification.

`ReactiveJwtDecoder` has one central method:

```java
public interface ReactiveJwtDecoder {
    reactor.core.publisher.Mono<org.springframework.security.oauth2.jwt.Jwt>
            decode(String token) throws org.springframework.security.oauth2.jwt.JwtException;
}
```

In practice, `decode` returns a successful `Mono<Jwt>` or an error. A manually constructed `Jwt` object **is only data**; it does not prove that the bearer string's signature was valid. The decoder itself is responsible for verification according to configuration.

### Do Not Confuse Resource Server with OAuth2/OIDC Login

`ReactiveJwtDecoder` in this lesson serves an **API receiving bearer JWTs**. It is not the full **browser OAuth2/OIDC Authorization Code login** flow. `mockOAuth2Login()`/`mockOidcLogin()` mocks an already logged-in user, whereas `mockJwt()` mocks a Resource Server JWT authentication. An OIDC login ID Token has a different audience and purpose than a Resource Server access token.

## 2. Comparing the Three Testing Strategies

| Strategy | What Does the Request Send? | Calls the App's Decoder? | Checks Real Signature/Claims? | Appropriate Goal |
|---|---|---|---|---|
| **A.** `mockJwt()` | Test configurer attaches JWT authentication directly | **No** | **No** | HTTP/method authorization and controller behavior once JWT identity is present. |
| **B.** Bearer header + `@MockitoBean ReactiveJwtDecoder` | Dummy bearer string, decoder returns stubbed `Mono<Jwt>` | **Calls mock interface** | **No** | Wiring from bearer token through authentication manager, authority converter, and HTTP authorization. |
| **C.** Bearer header + real decoder + JWKS test server | Real signed RSA JWT | **Yes, real decoder** | **Yes**, per configured validators | Signature, `kid`, JWKS, issuer/audience/time, and full HTTP authorization. |

No single strategy completely replaces the others. A is fast for covering many permission cases; B controls decoder output and the path converting claims to authorities; C catches misconfigured decoders, signing keys, and token validation issues that A and B cannot see.

## 3. Sample Reactive Application Shared Across Tests

The example uses Java 17+, Spring Boot WebFlux, and dependencies `spring-boot-starter-webflux`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-test`, and `spring-security-test`. In a real Maven/Gradle build, ensure the app uses **WebFlux** and does not let Servlet MVC accidentally take over the web application type.

### SecurityWebFilterChain

The application allows only users carrying the `SCOPE_reports.read` authority to read reports.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ResourceServerSecurityConfig {

    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.GET, "/api/reports/**")
                        .hasAuthority("SCOPE_reports.read")
                        .anyExchange().authenticated())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

With the default JWT converter, the `scope` or `scp` claim typically produces authorities prefixed with `SCOPE_`. If a project uses a custom converter (for instance reading `permissions` and adding `PERM_`), update both the **authorization expression** and the **test data** together; do not take results from the default chain as proof that a custom converter was tested.

### Controller and Service

```java
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

interface ReportService {
    Mono<String> read(String reportId);
}

@Service
class DefaultReportService implements ReportService {
    @Override
    public Mono<String> read(String reportId) {
        return Mono.just("report-" + reportId);
    }
}

@RestController
@RequestMapping("/api/reports")
class ReportController {
    private final ReportService service;

    ReportController(ReportService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<String> read(@PathVariable String id) {
        return service.read(id);
    }
}
```

To observe business calls, tests may mock `ReportService`. That is valid in this example because **authorization lives in the HTTP SecurityWebFilterChain**. If you need to test `@PreAuthorize` on the service itself, keep the service as a real Spring bean and mock only its downstream dependencies so proxies/interceptors are not bypassed.

### Production Decoder with Validators

Example providing a real decoder via a configured JWKS URI. `jwk-set-uri` is used to download public keys; `issuer` is the required value for the `iss` claim. The API must also validate `aud` matching the Resource Server itself.

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;

@Configuration
class ReportJwtDecoderConfig {
    @Bean
    ReactiveJwtDecoder reactiveJwtDecoder(
            @Value("${training.jwt.jwks-uri}") String jwksUri,
            @Value("${training.jwt.issuer}") String issuer
    ) {
        NimbusReactiveJwtDecoder decoder = NimbusReactiveJwtDecoder
                .withJwkSetUri(jwksUri)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> defaultAndIssuer =
                JwtValidators.createDefaultWithIssuer(issuer);
        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains("reports-api")
                        ? OAuth2TokenValidatorResult.success()
                        : OAuth2TokenValidatorResult.failure(
                                new OAuth2Error(
                                        "invalid_token",
                                        "Required audience is missing",
                                        null));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        defaultAndIssuer, audience));
        return decoder;
    }
}
```

Both properties `training.jwt.jwks-uri` and `training.jwt.issuer` must be configured externally in production; in tests they will point to a **local** JWKS HTTP server. Never put production URIs in tests; network access and IdP key rotation schedules make tests non-reproducible. If using automatic issuer discovery instead of an explicit JWKS URI, test the discovery/metadata flow as well.

## 4. Initializing WebTestClient Correctly for WebFlux Security

For tests running in a WebFlux `ApplicationContext`, apply `SecurityMockServerConfigurers.springSecurity()`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@Autowired
ApplicationContext context;

WebTestClient webTestClient;

@BeforeEach
void setUpClient() {
    webTestClient = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
}
```

These are fields **inside a Spring test class**. A context-bound `WebTestClient` can simulate authentication using `mutateWith(...)`. If you use `WebTestClient.bindToServer()` against a **separate HTTP server**, you cannot use `mockJwt()` to inject a server-side Reactor security context; to integration-test across processes, send a real bearer token.

## 5. Strategy A: mockJwt() — Bypassing ReactiveJwtDecoder

`mockJwt()` is a `WebTestClientConfigurer` from package `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers`. It attaches a mock JWT Authentication to the request, **without sending a signed JWT string and without running the decoder**.

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

webTestClient
        .mutateWith(mockJwt()
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports.read")))
        .get()
        .uri("/api/reports/q4")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("report-q4");
```

This is a good test to answer: **given an Authentication that already holds `SCOPE_reports.read`, does the endpoint allow access and return the expected body?**

A denied test is equally simple to build:

```java
webTestClient
        .mutateWith(mockJwt()
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports.write")))
        .get()
        .uri("/api/reports/q4")
        .exchange()
        .expectStatus().isForbidden();
```

**What must not be inferred:** Even if `jwk-set-uri` is misconfigured, the public key is expired, the issuer differs, or the signature is invalid, both `mockJwt()` tests can still pass. They do not use `ReportJwtDecoderConfig` to decode tokens. Even when calling `mockJwt().jwt(jwt -> jwt.claim("scope", "reports.read"))`, remember that the post-processor does not automatically run the application's custom converter or validators.

## 6. Strategy B: Mocking ReactiveJwtDecoder, Keeping the Real Bearer/Filter Path

When you want to test the bearer filter and conversion from `Jwt` to `Authentication` without relying on RSA/JWKS, you can replace the `ReactiveJwtDecoder` bean with Mockito. `WebTestClient` **sends a real Authorization header**, while `decode(...)` is stubbed to return `Mono<Jwt>`.

The example below uses `@MockitoBean` from Spring Framework 6.2+/Spring Boot 3.4+. On older stacks, use the appropriate bean mocking mechanism.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import java.time.Instant;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        properties = {
                "training.jwt.jwks-uri=http://127.0.0.1:9/unused",
                "training.jwt.issuer=https://issuer.training.test"
        })
class MockReactiveJwtDecoderTest {
    @Autowired
    ApplicationContext context;

    @MockitoBean
    ReactiveJwtDecoder decoder;

    @MockitoBean
    ReportService reports;

    WebTestClient webTestClient;

    @BeforeEach
    void setUp() {
        webTestClient = WebTestClient
                .bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    private static Jwt jwt(String token, String scope) {
        Instant now = Instant.now();
        return Jwt.withTokenValue(token)
                .header("alg", "RS256")
                .subject("lan")
                .issuer("https://issuer.training.test")
                .audience(java.util.List.of("reports-api"))
                .issuedAt(now)
                .expiresAt(now.plusSeconds(300))
                .claim("scope", scope)
                .build();
    }

    @Test
    void bearerTokenDecodedToReadScope_isAllowed() {
        when(decoder.decode("good-token"))
                .thenReturn(Mono.just(
                        jwt("good-token", "reports.read")));
        when(reports.read("q4")).thenReturn(Mono.just("report-q4"));

        webTestClient.get()
                .uri("/api/reports/q4")
                .header(HttpHeaders.AUTHORIZATION, "Bearer good-token")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("report-q4");

        verify(decoder).decode("good-token");
        verify(reports).read("q4");
    }

    @Test
    void bearerTokenWithoutReadScope_isForbidden() {
        when(decoder.decode("write-only"))
                .thenReturn(Mono.just(
                        jwt("write-only", "reports.write")));

        webTestClient.get()
                .uri("/api/reports/q4")
                .header(HttpHeaders.AUTHORIZATION, "Bearer write-only")
                .exchange()
                .expectStatus().isForbidden();

        verify(decoder).decode("write-only");
        verifyNoInteractions(reports);
    }

    @Test
    void decoderRejectsToken_returnsUnauthorized() {
        when(decoder.decode("bad-token"))
                .thenReturn(Mono.error(
                        new BadJwtException("Token not trusted")));

        webTestClient.get()
                .uri("/api/reports/q4")
                .header(HttpHeaders.AUTHORIZATION, "Bearer bad-token")
                .exchange()
                .expectStatus().isUnauthorized();

        verify(decoder).decode("bad-token");
        verifyNoInteractions(reports);
    }
}
```

These three cases verify:

1. `Bearer good-token` goes through the reactive authentication manager; `decode` is called, the `scope` claim is turned into `SCOPE_reports.read` by the default converter, and HTTP authorization permits access (200).
2. `Bearer write-only` is accepted by the mocked decoder but lacks permission: HTTP authorization denies access (403) before invoking the service.
3. The decoder emits `BadJwtException`: authentication fails (typically 401 with the Bearer entry point), and business logic does not run.

The URL `http://127.0.0.1:9/unused` is a **test-only dummy value**; the decoder has been replaced by Mockito, so the test never makes network calls to this URI. Never use dummy configurations like this in production.

### What Strategy B Does Not Prove

A `Jwt` returned by Mockito can have a wrong `iss`, expired `exp`, missing `aud`, or fake `alg` header. As long as the mock returns `Mono.just(jwt)`, Spring Security treats it as a **successful decode** and proceeds to authorization. The validators of `NimbusReactiveJwtDecoder` **do not run**. Therefore, Strategy B tests do not prove that signature/issuer/audience/expiration are properly enforced.

On the other hand, B can test that the **production converter is wired into the authentication manager** better than A: A pre-supplies the Authentication, whereas B sends a bearer header so the system converts the `Jwt` from the decoder into an Authentication. If the application has a custom converter, include custom claims in the `Jwt` and ensure the test does not pre-supply output authorities.

## 7. Strategy C: Real Decoder, Real Signed RSA JWT, JWKS Test Server

To test real verification, **do not mock `ReactiveJwtDecoder`** and do not use `mockJwt()`. Instead, generate an RSA keypair for tests, sign a JWT, publish the public key in JWKS over loopback HTTP, and send the token via `Authorization: Bearer ...`. Then `NimbusReactiveJwtDecoder` must fetch the key, verify the signature, and run the validators.

### 7.1. RSA + JWT Fixture with Nimbus JOSE + JWT

```java
import java.time.Instant;
import java.util.Date;
import java.util.List;

import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.KeyUse;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

final class ReactiveJwtFixture {
    static final String ISSUER = "https://issuer.training.test";
    static final String AUDIENCE = "reports-api";

    static RSAKey key(String kid) throws JOSEException {
        return new RSAKeyGenerator(2048)
                .keyID(kid)
                .keyUse(KeyUse.SIGNATURE)
                .algorithm(JWSAlgorithm.RS256)
                .generate();
    }

    static String publicJwks(RSAKey key) {
        return new JWKSet(key.toPublicJWK()).toString();
    }

    static String signedToken(RSAKey signingKey)
            throws JOSEException {
        Instant now = Instant.now();
        var claims = new JWTClaimsSet.Builder()
                .issuer(ISSUER)
                .subject("lan")
                .audience(AUDIENCE)
                .issueTime(Date.from(now))
                .expirationTime(Date.from(now.plusSeconds(300)))
                .claim("scope", "reports.read")
                .build();

        var jwt = new SignedJWT(
                new JWSHeader.Builder(JWSAlgorithm.RS256)
                        .type(JOSEObjectType.JWT)
                        .keyID(signingKey.getKeyID())
                        .build(),
                claims);

        jwt.sign(new RSASSASigner(
                signingKey.toRSAPrivateKey()));
        return jwt.serialize();
    }
}
```

Publish only `key.toPublicJWK()` in the JWKS. **The private key must never be served over HTTP**; it stays strictly in the fixture to sign tokens. Tests must generate their own keypairs and never load a real IdP private key. In projects needing more scenarios, add helpers to vary `iss`/`aud`/`exp` claims to test invalid branches.

### 7.2. Local JWKS Server

The snippet below uses JDK's `HttpServer` to serve public JWKS over HTTP on `127.0.0.1`. You can swap in WireMock or MockWebServer.

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import com.sun.net.httpserver.HttpServer;

final class LocalJwksServer implements AutoCloseable {
    private final HttpServer server;
    private final AtomicReference<String> body =
            new AtomicReference<>("{\"keys\":[]}");
    private final AtomicInteger fetches = new AtomicInteger();

    LocalJwksServer() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/jwks", exchange -> {
            fetches.incrementAndGet();
            byte[] json = body.get().getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, json.length);
            try (var out = exchange.getResponseBody()) {
                out.write(json);
            }
        });
        server.start();
    }

    void publish(String jwksJson) {
        body.set(jwksJson);
    }

    String url() {
        return "http://127.0.0.1:"
                + server.getAddress().getPort() + "/jwks";
    }

    int fetches() {
        return fetches.get();
    }

    @Override
    public void close() {
        server.stop(0);
    }
}
```

The loopback server is for tests only. In production, the JWKS URI must point to a trusted source over an appropriately secured connection. When testing caching/JWKS rotation, you can swap `body` while keeping the same URI and observe `fetches()`, but **do not assume a fixed TTL number or network request count**: caching/refresh behavior depends on the Nimbus version and configuration.

### 7.3. Test Context Using a Real Decoder and Bearer Header

Example `@SpringBootTest` test class using the same `ResourceServerSecurityConfig`/`ReportJwtDecoderConfig`. It registers the dynamic JWKS URI before Spring builds the decoder:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class RealReactiveJwtDecoderTest {
    static final LocalJwksServer JWKS = startServer();

    static LocalJwksServer startServer() {
        try {
            return new LocalJwksServer();
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    @DynamicPropertySource
    static void decoderProperties(DynamicPropertyRegistry registry) {
        registry.add("training.jwt.jwks-uri", JWKS::url);
        registry.add("training.jwt.issuer",
                () -> ReactiveJwtFixture.ISSUER);
    }

    @Autowired
    ApplicationContext context;

    WebTestClient webTestClient;

    @BeforeEach
    void setUp() {
        webTestClient = WebTestClient
                .bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void realSignatureIsAccepted_butForgeryIsRejected()
            throws Exception {
        var trustedKey = ReactiveJwtFixture.key("k1");
        var otherPrivateKey = ReactiveJwtFixture.key("k1");
        JWKS.publish(ReactiveJwtFixture.publicJwks(trustedKey));

        String valid = ReactiveJwtFixture.signedToken(trustedKey);
        String forged = ReactiveJwtFixture.signedToken(otherPrivateKey);

        webTestClient.get()
                .uri("/api/reports/q4")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + valid)
                .exchange()
                .expectStatus().isOk();

        webTestClient.get()
                .uri("/api/reports/q4")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + forged)
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @AfterAll
    static void stopServer() {
        JWKS.close();
    }
}
```

The two keypairs above intentionally share the **same `kid=k1` but different private keys**: the forged token's header points to a `kid` present in the JWKS, yet its signature does not match the trusted public key. Therefore the second case must be rejected; finding a matching `kid` does not imply a valid signature.

This test uses the real `DefaultReportService` so a valid request can return 200. If you want to verify side effects on rejection, mock **business dependencies**, never the decoder. To test `iss`, `aud`, and `exp`, generate additional tokens signed by **trustedKey** with invalid claims and expect authentication failure. Never print raw tokens to result logs.

> If a real HTTP JWKS server returns 503/timeout or the cache lacks the key, the error may be mapped depending on exception-handling configuration. Do not assert just an arbitrary status: ensure the request never enters business logic and check the appropriate error type/telemetry. Wrong-signature and wrong-issuer/audience tests typically expect 401 under the default Bearer entry point.

## 8. Key Tests by Layer

| Scenario | A: mockJwt() | B: mock decoder | C: real decoder |
|---|---|---|---|
| Has required authority → 200 | **Yes** | Yes | Yes |
| Authenticated, missing authority → 403 | **Yes** | **Yes** | Yes |
| No bearer token sent → 401 | Yes, via unmutated request | Yes | **Yes** |
| Stubbed decoder returns `BadJwtException` → 401 | No | **Yes** | Stub not used |
| JWT with invalid RSA signature → rejected | No | No | **Yes** |
| Expired / wrong issuer / wrong audience JWT → rejected | No | No | **Yes** |
| Wrong JWKS URI / `kid` config or network failure | No | No | **Yes** |
| Claims → authorities converter properly wired | No if authorities pre-supplied | **Yes, if test uses claims and real converter** | **Yes** |
| Fast execution, strong isolation | Very good | Good | Requires managed key/server fixtures and cache state |

A well-designed test suite typically has many Strategy A tests to cover rules, several Strategy B tests to cover the bearer path and converter, and targeted Strategy C tests with clear security goals for signatures/claims/JWKS. Do not use a heavy Strategy C test for every simple permission combination, but equally do not substitute hundreds of Strategy A tests for a single real signature-verification test.

## 9. Traps That Cause False Positives

1. **`mockJwt().authorities(...)` pre-supplies permissions**, so it does not prove that JWT claims were mapped correctly by the application's converter.
2. **`@MockitoBean ReactiveJwtDecoder` skips signatures and validators**; `Mono.just(jwt)` can send a JWT with wrong `iss`/`aud`/`exp` straight into authorization.
3. **Using `@WithMockUser` in JWT tests** may check simple authority rules, but does not represent `JwtAuthenticationToken`, the bearer filter, or a JWT principal.
4. **Using `SecurityMockMvcRequestPostProcessors.jwt()` with WebFlux** mixes Servlet and Reactive. Choose `SecurityMockServerConfigurers.mockJwt()` for in-process `WebTestClient`.
5. **Testing only 403**: a configuration that denies every request will still pass a "missing permission" test. Always include a valid-permission case that reaches business logic successfully.
6. **Forgetting cache control across Strategy C tests**: the decoder/context may retain public JWKS from an earlier case; use separate test classes/contexts or invalidation mechanisms when cold-cache scenarios are needed.
7. **Disabling SecurityWebFilterChain in a WebFlux slice test**: a controller test returning 200 proves nothing about security running. Bind the right context and call `apply(springSecurity())`.
8. **Mocking a service annotated with `@PreAuthorize`** when the goal is testing method security. Keep the protected bean real and mock only downstream dependencies.
9. **Mixing JWT Resource Server with OIDC Login**: a login ID Token is not equivalent to an API bearer Access Token.
10. **Mocking the reactive return type wrongly**: `ReactiveJwtDecoder.decode()` must return `Mono<Jwt>`; returning `null` from a Mockito mock is not "JWT rejected"—it is a test programming error.

## 10. Reactive Context and Verifying Blocked Requests

Spring Security WebFlux uses the Reactor context to carry `SecurityContext` across the pipeline. Calling `SecurityContextHolder.getContext().setAuthentication(...)` on the test thread (the Servlet model) is **not a reliable way** to authenticate a WebFlux HTTP request. Test configurers like `mockJwt()` build a Reactive-compatible context for in-process requests; when sending a bearer token, the server's authentication manager and decoder must establish this context.

When a request is denied, assertions should go beyond HTTP status:

- For read-only `GET`: verify `service.read(...)` is not invoked, or the response leaks no data.
- For side-effecting `POST`: ensure the business publisher is never subscribed/executed; handle CSRF explicitly if the security chain enables CSRF.
- For method security: do not let URL rules block the request early if you want to measure `@PreAuthorize` specifically. Let the request reach the Spring-managed service and verify the interceptor error.
- For a real decoder: track JWKS fetch counts, authentication error events, and timeout policies; never log raw tokens or private keys.

## 11. Checklist Before Concluding "Reactive JWT Is Tested"

- [ ] Clearly identified whether the target is post-authentication permissions, converter/wiring, or real JWT signatures and claims.
- [ ] With `mockJwt()`, explicitly noted that `ReactiveJwtDecoder` is not invoked; tested both allowed and denied branches.
- [ ] With a mock decoder, sent `Authorization: Bearer ...` and stubbed `Mono<Jwt>`/`Mono.error(...)`; verified converter and business calls.
- [ ] With a real decoder, used JWTs signed by an RSA fixture, JWKS containing only the public key, and a URI from a trusted HTTP test server.
- [ ] Tested forged signatures, expired tokens, wrong issuer/audience, and confirmed rejection.
- [ ] Avoided concluding from `mockJwt().authorities(...)` that the production converter ran.
- [ ] Context-bound `WebTestClient` called `apply(springSecurity())` with a real `SecurityWebFilterChain`; if bound to a live server, credentials/tokens were sent over HTTP.
- [ ] Tests do not depend on a production IdP, do not share uncontrolled JWKS caches, and never log raw tokens or private keys.
- [ ] 401/403 errors and business interactions are clearly distinguished; CSRF and method security do not mask failure causes.

**Conclusion:** `mockJwt()` enables fast testing of **behavior after JWT authentication exists**; mocking `ReactiveJwtDecoder` tests the **bearer → decoder output → converter → authorization path**; and a real decoder with signed JWTs and local JWKS is required to test **signatures, issuer, audience, timestamps, and network dependencies**. Using the right test layer reduces false positives and keeps Reactive test suites both fast and trustworthy.
