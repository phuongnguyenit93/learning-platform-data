# Sending Real Credentials over HTTP Instead of Only Setting the Test `SecurityContext`

## 1. The Core Problem: A Passing Test Does Not Guarantee Login Was Tested

Suppose the `GET /api/private` API only allows authenticated users to access it. A test using Spring Security Test:

~~~java
mockMvc.perform(get("/api/private")
        .with(user("reader").roles("USER")))
    .andExpect(status().isOk());
~~~

A `200 OK` result tells us the system **permits a mock authentication holding role `USER`**. It does not prove that a password was verified, a real authentication manager ran, a JWT was decoded, or a browser completed an OAuth2/OIDC login.

Similarly, with WebFlux:

~~~java
webTestClient
    .mutateWith(mockUser("reader").roles("USER"))
    .get()
    .uri("/api/private")
    .exchange()
    .expectStatus().isOk();
~~~

This is a valid authorization test, but the principal was **pre-populated**. If the `PasswordEncoder` or `ReactiveJwtDecoder` configuration is broken, this test case can still pass.

The **End-to-End Integration** topic in the `SPRING_SECURITY_TESTING` module requires learners to verify real authentication, authorization, and HTTP protection using Spring Security Test on Servlet and Reactive stacks. This lesson explains how to **send real credentials in the test's HTTP request** and observe outcomes from real authentication components, rather than only populating `SecurityContext`.

By the end of this lesson, you will be able to:

1. Distinguish tests using `@WithMockUser`/`user()`/`mockJwt()` from tests sending an `Authorization` header or login form.
2. Distinguish **simulated HTTP** requests in `MockMvc` from requests **over real TCP/HTTP** in `@SpringBootTest(RANDOM_PORT)`.
3. Use HTTP Basic to verify valid passwords, wrong passwords, missing credentials, and users lacking authority.
4. Test genuinely signed Bearer JWTs using a real decoder/validator, instead of using `jwt()` or `mockJwt()`.
5. Identify when OAuth2/OIDC providers, cookies/sessions, and CSRF must be integrated.
6. Correctly interpret `200`, `401`, `403`, and `302` redirects according to the security configuration.

## 2. Two Independent Axes: Identity Source and Request Transport

There are **two separate questions** every test must answer.

**Axis A — Where does Authentication come from?**

- **Pre-populated**: `@WithMockUser`, `SecurityMockMvcRequestPostProcessors.user()`, `jwt()`, or `WebTestClient.mutateWith(mockUser()/mockJwt())`.
- **Authenticated by the system from credentials**: sending HTTP Basic username/password, form login, a session cookie created by a real login, or a Bearer JWS through a decoder.

**Axis B — Where does the Request travel?**

- **In-process mock server**: `MockMvc` for Servlet or `WebTestClient.bindToApplicationContext(...)` for WebFlux.
- **Real embedded HTTP server**: `@SpringBootTest(webEnvironment = RANDOM_PORT)` and `TestRestTemplate`/`WebTestClient.bindToServer()`.

These two axes form a matrix:

| Authentication | Request transport | Tooling | Valid conclusion |
| --- | --- | --- | --- |
| Mock principal | Mock Servlet | `MockMvc.with(user())`, `@WithMockUser` | Policy accepts/rejects the mock principal |
| Credentials in request | Mock Servlet | `MockMvc.with(httpBasic(...))` or `Authorization` header | Real Servlet security filters and authentication provider are exercised; **no socket** |
| Mock principal | Mock WebFlux | `mockUser()`, `mockJwt()` | Reactive policy with mock context |
| Credentials in request | Mock WebFlux | WebTestClient sending Basic/Bearer header without mock principal | Reactive filters, manager/decoder are exercised inside application context |
| Credentials in request | Real HTTP server | `RANDOM_PORT` + HTTP client | Authentication path plus network HTTP boundary within test scope |
| Mock principal on test thread | Real HTTP server | `@WithMockUser` + `bindToServer()` | **Does not propagate** principal over socket; does not replace credentials |

**Key takeaway:** opening a network port is not strictly required to test password verification or a JWT decoder. `MockMvc` dispatches a **simulated** HTTP request through the Servlet filter chain and can test real authentication. Conversely, starting an HTTP server while only testing public endpoints does not prove authentication works.

~~~mermaid
flowchart TD
    A["Start testing protected endpoint"] --> B{"Does test pre-set Authentication?"}
    B -- "Yes" --> C["Mock SecurityContext"]
    C --> D["Authorization: role/scope/policy"]
    B -- "No" --> E["HTTP request containing credentials"]
    E --> F["Security filters"]
    F --> G["AuthenticationManager / ReactiveAuthenticationManager / JwtDecoder"]
    G -- "Invalid" --> H["401 or login failure"]
    G -- "Valid" --> I["SecurityContext from real authentication"]
    I --> D
    D -- "Missing authority" --> J["403"]
    D -- "Sufficient authority" --> K["200"]
    L["MockMvc / mock WebTestClient"] -. "No socket" .-> E
    M["RANDOM_PORT / HTTP client"] -. "Real socket" .-> E
~~~

## 3. Small Servlet Sample Application

The example uses Spring Boot Servlet, HTTP Basic, and two fixture users. We intentionally use `GET` routes to separate authentication/authorization testing from CSRF on state-changing methods.

### 3.1. Dependencies

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

This example targets Spring Boot 3.x / Spring Security 6.x and Java 17+. APIs and packages may change across major versions; use dependency versions managed by your project rather than copying arbitrary versions.

### 3.2. Public and protected endpoints

~~~java
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class DemoController {

    @GetMapping("/api/public")
    String publicInfo() {
        return "public";
    }

    @GetMapping("/api/private")
    Map<String, String> privateInfo(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin";
    }
}
~~~

### 3.3. Security filter chain and user store

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class DemoHttpSecurity {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/public").permitAll()
                    .requestMatchers("/api/admin").hasRole("ADMIN")
                    .requestMatchers("/api/private").authenticated()
                    .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("reader")
                .password(encoder.encode("correct-password"))
                .roles("USER")
                .build(),
            User.withUsername("administrator")
                .password(encoder.encode("admin-password"))
                .roles("ADMIN")
                .build());
    }
}
~~~

Assume these classes belong to a Spring Boot application with `@SpringBootApplication` and are loaded in the test context. This user store is **for example purposes only**; never use sample usernames/passwords in production.

When Basic credentials are sent, Spring Security extracts details from the header into an authentication request, and the provider verifies the user and password via `UserDetailsService` and `PasswordEncoder`. The user `reader` is authenticated but lacks `ROLE_ADMIN`; therefore `/api/admin` must return `403`.

There is no need to disable CSRF to test `GET` routes. If `POST`/`PUT`/`DELETE` endpoints are added, CSRF must be evaluated based on the application's authentication method; see section 10.

## 4. Mocked Test: Useful, But Does Not Verify Passwords

A test case in the sample application:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class MockPrincipalAuthorizationTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void inventedUserCanReachPrivateEndpoint() throws Exception {
        mockMvc.perform(get("/api/private")
                    .with(user("does-not-exist").roles("USER")))
               .andExpect(status().isOk())
               .andExpect(jsonPath("$.username")
                       .value("does-not-exist"));
    }
}
~~~

`does-not-exist` **is not in `UserDetailsService`**. Yet the test can still return `200`, because `user(...)` pre-populates the test authentication for the request. This clearly demonstrates that the test case neither looks up the username nor verifies a password.

Helpers with similar semantics:

- `@WithMockUser(username = "reader", roles = "USER")`: sets up a mock authentication via the Spring Test security context.
- `SecurityMockMvcRequestPostProcessors.user(...)`: attaches a mock user for a specific MockMvc request.
- `SecurityMockMvcRequestPostProcessors.jwt()`: mocks JWT authentication without verifying a JWS signature.
- `SecurityMockMvcRequestPostProcessors.oauth2Login()/oidcLogin()`: mocks post-login state without running the authorization-code callback.
- Reactive `mockUser()/mockJwt()/mockOidcLogin()`: places mock authentication into the Reactive test security context.

These helpers are **not bad**. They are well suited for fast, stable authorization tests, as long as conclusions are scoped to **what the application's rules allow once an identity is present**.

## 5. Still Using `MockMvc`, But Sending Real HTTP Basic Credentials

To test the authentication provider, replace `with(user(...))` with `with(httpBasic(...))`. The `httpBasic` post-processor **creates an HTTP Basic header**; it does not mark the user as already authenticated. With security filters enabled, the request must go through the real authentication path:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;

@SpringBootTest
@AutoConfigureMockMvc
class MockMvcBasicAuthenticationTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void rightPasswordAuthenticates() throws Exception {
        mockMvc.perform(get("/api/private")
                    .with(httpBasic("reader", "correct-password")))
               .andExpect(status().isOk())
               .andExpect(jsonPath("$.username").value("reader"));
    }

    @Test
    void wrongPasswordIsRejected() throws Exception {
        mockMvc.perform(get("/api/private")
                    .with(httpBasic("reader", "wrong-password")))
               .andExpect(status().isUnauthorized());
    }

    @Test
    void missingCredentialsAreRejected() throws Exception {
        mockMvc.perform(get("/api/private"))
               .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedUserWithoutAdminRoleIsForbidden()
            throws Exception {
        mockMvc.perform(get("/api/admin")
                    .with(httpBasic("reader", "correct-password")))
               .andExpect(status().isForbidden());
    }

    @Test
    void adminPasswordAndAuthorityBothWork()
            throws Exception {
        mockMvc.perform(get("/api/admin")
                    .with(httpBasic(
                        "administrator", "admin-password")))
               .andExpect(status().isOk());
    }
}
~~~

Include the JUnit, `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Autowired`, `MockMvc`, `get`, and `MockMvcResultMatchers` imports as in section 4.

### 5.1. Evidence obtained

| Request | Authentication | Authorization | Expected |
| --- | --- | --- | --- |
| No Basic header | No user | Endpoint requires authentication | `401` |
| Valid Basic username, wrong password | Authentication manager rejects | No valid principal | `401` |
| Basic `reader`, valid password | User lookup and password comparison succeed | `authenticated()` | `200` |
| Basic `reader`, valid password | Authentication succeeds | Missing `ROLE_ADMIN` | `403` |
| Basic `administrator`, valid password | Authentication succeeds | Has `ROLE_ADMIN` | `200` |

This style of test is stronger than `with(user(...))` at the **password verification and user loading** boundary. However, `MockMvc` still processes simulated HTTP in-process and **does not prove TCP connections, embedded servers, reverse proxies, or TLS work**.

**Crucial condition:** `@AutoConfigureMockMvc` must retain security filters, and the application context must load the real `SecurityFilterChain` and `UserDetailsService` under test. Do not accidentally use `@AutoConfigureMockMvc(addFilters = false)`, mock `AuthenticationManager` to always accept, or add `@WithMockUser` in a password-checking test case.

## 6. Servlet Integration Over a Real HTTP Server with `RANDOM_PORT`

When the goal includes HTTP transport outside the mock processing layer, use `@SpringBootTest(webEnvironment = RANDOM_PORT)`. With Spring Boot Servlet, `TestRestTemplate` is convenient for status/header assertions because by default it does not throw exceptions solely on `4xx` HTTP responses.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ServletRealHttpBasicTests {

    @Autowired
    TestRestTemplate http;

    @Test
    void missingCredentialsReturn401() {
        ResponseEntity<String> result =
                http.getForEntity("/api/private", String.class);
        assertEquals(HttpStatus.UNAUTHORIZED, result.getStatusCode());
    }

    @Test
    void wrongPasswordReturns401() {
        ResponseEntity<String> result =
                http.withBasicAuth("reader", "wrong-password")
                    .getForEntity("/api/private", String.class);
        assertEquals(HttpStatus.UNAUTHORIZED, result.getStatusCode());
    }

    @Test
    void validPasswordReturns200() {
        ResponseEntity<String> result =
                http.withBasicAuth("reader", "correct-password")
                    .getForEntity("/api/private", String.class);
        assertEquals(HttpStatus.OK, result.getStatusCode());
    }

    @Test
    void validUserWithoutRoleReturns403() {
        ResponseEntity<String> result =
                http.withBasicAuth("reader", "correct-password")
                    .getForEntity("/api/admin", String.class);
        assertEquals(HttpStatus.FORBIDDEN, result.getStatusCode());
    }

    @Test
    void validAdminCanAccessAdminEndpoint() {
        ResponseEntity<String> result =
                http.withBasicAuth("administrator", "admin-password")
                    .getForEntity("/api/admin", String.class);
        assertEquals(HttpStatus.OK, result.getStatusCode());
    }
}
~~~

`RANDOM_PORT` starts the embedded Servlet server on a dynamically allocated port. `TestRestTemplate` is configured by Spring Boot test to send requests to that server. Here, username/password **actually travel in the HTTP header**, are verified by the server, and only then produce a result. The fixtures still reside in the test application; there is no basis to conclude that production account passwords or external infrastructure were tested.

### 6.1. Why not use `@WithMockUser` on real HTTP tests?

`@WithMockUser` populates the security context for **the test execution environment**, not a protocol for transmitting a principal from client to server over a socket. A test like:

~~~java
@Test
@WithMockUser(username = "reader", roles = "USER")
void mockUserDoesNotTravelThroughHttp() {
    ResponseEntity<String> result =
            http.getForEntity("/api/private", String.class);
    assertEquals(HttpStatus.UNAUTHORIZED, result.getStatusCode());
}
~~~

still expects `401` because the `TestRestTemplate` request **sends no credentials**. If such a test passes only because a prior session/cookie was reused, isolate the client state and re-verify.

**Note:** the server runs within the same test application, but on a separate HTTP request thread/connection. "Real HTTP" does not mean complete production infrastructure; it means the network boundary to the running embedded server was tested.

## 7. Using `WebTestClient.bindToServer()` for Servlet or WebFlux

`WebTestClient` is an HTTP test client; with `bindToServer()` it can call both **Servlet servers** and **Reactive servers** over a socket. To use `WebTestClient` in a Servlet project, the Spring WebFlux test client must be on the test classpath (e.g., adding `spring-boot-starter-webflux` with `testImplementation` scope matching your Boot version).

~~~groovy
// Only needed when Servlet tests want to use WebTestClient
// and the project does not yet have sufficient dependencies for this client.
testImplementation 'org.springframework.boot:spring-boot-starter-webflux'
~~~

HTTP Basic example:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealHttpWebTestClientTests {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void connect() {
        http = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();
    }

    @Test
    void basicAuthenticationReallyRuns() {
        http.get()
            .uri("/api/private")
            .headers(h -> h.setBasicAuth("reader", "correct-password"))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("reader");
    }

    @Test
    void wrongPasswordIsRejected() {
        http.get()
            .uri("/api/private")
            .headers(h -> h.setBasicAuth("reader", "wrong-password"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void missingAdminRoleIsForbidden() {
        http.get()
            .uri("/api/admin")
            .headers(h -> h.setBasicAuth("reader", "correct-password"))
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

`WebTestClient.bindToServer()` is **not** `WebTestClient.bindToApplicationContext(...)`. In real-server mode, mutators like `mockUser()` or `mockJwt()` meant for mock servers are not a mechanism for passing credentials to the embedded server; you must send Basic, Bearer, cookies, or form data over HTTP.

The same applies to WebFlux applications. Replace the Servlet `DemoHttpSecurity` with the corresponding `SecurityWebFilterChain` and `MapReactiveUserDetailsService`, then run `@SpringBootTest(RANDOM_PORT)` with `bindToServer()`. For HTTP Basic, the headers/expectations in the example above work the same way.

## 8. Contrast in WebFlux: Sending Basic Headers via Mock WebTestClient

To test a Reactive authentication manager without opening a socket, bind `WebTestClient` to the WebFlux application context and send real headers:

~~~java
WebTestClient client = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

client.get()
      .uri("/api/private")
      .headers(h -> h.setBasicAuth("reader", "correct-password"))
      .exchange()
      .expectStatus().isOk();

client.get()
      .uri("/api/private")
      .headers(h -> h.setBasicAuth("reader", "wrong-password"))
      .exchange()
      .expectStatus().isUnauthorized();
~~~

This snippet assumes `applicationContext` is a **WebFlux context** with a `SecurityWebFilterChain` enabling HTTP Basic, a real `ReactiveAuthenticationManager`/`ReactiveUserDetailsService`, and the `/api/private` endpoint. It cannot reuse the Servlet `SecurityFilterChain` from section 3 as-is.

If replaced with:

~~~java
client.mutateWith(mockUser("reader").roles("USER"))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();
~~~

then that test case reverts to **testing authorization with a mock identity**, without verifying passwords. The class name `WebTestClient` does not determine what is tested: **how authentication is supplied** is what makes the difference.

## 9. Bearer JWT: Requires Real JWS, Real Decoder, and Negative Cases

When an application uses OAuth2 Resource Server, `mockJwt()` or `SecurityMockMvcRequestPostProcessors.jwt()` cannot serve as proof of signature or token expiration verification. To test the real path:

1. Configure a `JwtDecoder` or `ReactiveJwtDecoder` with trusted test keys and validators.
2. Create a **genuinely signed** JWT using the test key; set `sub`, `iss`, `exp`, and `scope` claims.
3. Send `Authorization: Bearer <signed-jws>` via the HTTP client, **without attaching `mockJwt()`/`jwt()`** to the same request.
4. Verify valid tokens are accepted, tokens with invalid signatures or expired timestamps are rejected, and valid tokens lacking scopes result in `403` when rules require a scope.

### 9.1. Servlet Resource Server configuration for the reports endpoint

Example of a separate configuration **replacing** the HTTP Basic configuration from section 3 inside a dedicated JWT test context:

~~~java
@Bean
SecurityFilterChain reportJwtChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/reports")
                .hasAuthority("SCOPE_reports.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(resourceServer ->
            resourceServer.jwt(Customizer.withDefaults()))
        .build();
}
~~~

The application needs `spring-boot-starter-oauth2-resource-server`. The test context must contain a real `JwtDecoder` and a `GET /api/reports` endpoint; use a minimal controller returning `200` and the required body. Do not register two security chains with overlapping paths simultaneously without managing `@Order`/`securityMatcher`.

### 9.2. Test RSA key pair, encoder, and decoder

Example using a 2048-bit RSA key pair generated only in tests; the decoder trusts only this pair's public key:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration(proxyBeanMethods = false)
class JwtTestKeys {
    private static final KeyPair PAIR = generateKeyPair();

    private static KeyPair generateKeyPair() {
        try {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (Exception e) {
            throw new IllegalStateException("Cannot create test key", e);
        }
    }

    @Bean
    JwtEncoder jwtEncoder() {
        RSAKey signingKey = new RSAKey.Builder(
                (RSAPublicKey) PAIR.getPublic())
            .privateKey((RSAPrivateKey) PAIR.getPrivate())
            .keyID("integration-key")
            .build();
        return new NimbusJwtEncoder(
                new ImmutableJWKSet<>(new JWKSet(signingKey)));
    }

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withPublicKey((RSAPublicKey) PAIR.getPublic())
                .build();
        decoder.setJwtValidator(
                JwtValidators.createDefaultWithIssuer(
                    "https://issuer.example.test"));
        return decoder;
    }
}
~~~

`JwtTestKeys` must be imported into the test context, e.g., `@Import(JwtTestKeys.class)`. The key is generated at test runtime without storing any private key in the repository. The Nimbus and Spring OAuth2 packages in this example come from the corresponding resource server/JOSE dependencies.

### 9.3. Signing a token and sending it over HTTP

~~~java
import java.time.Instant;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwsHeader;

static String signedToken(
        JwtEncoder encoder, Instant expiresAt, String scope) {
    Instant now = Instant.now();

    JwtClaimsSet claims = JwtClaimsSet.builder()
        .issuer("https://issuer.example.test")
        .subject("reader")
        .issuedAt(now.minusSeconds(3600))
        .expiresAt(expiresAt)
        .claim("scope", scope)
        .build();

    JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
        .keyId("integration-key")
        .build();

    return encoder.encode(JwtEncoderParameters.from(header, claims))
            .getTokenValue();
}
~~~

In a `@SpringBootTest(RANDOM_PORT)` that imports `JwtTestKeys` and uses the **resource-server chain**, tests can do:

~~~java
@Autowired
JwtEncoder encoder;

@Test
void signedJwtWithReadScopeIsAccepted() {
    String jwt = signedToken(
        encoder, Instant.now().plusSeconds(600), "reports.read");

    http.get()
        .uri("/api/reports")
        .headers(h -> h.setBearerAuth(jwt))
        .exchange()
        .expectStatus().isOk();
}

@Test
void expiredSignedJwtIsRejected() {
    String jwt = signedToken(
        encoder, Instant.now().minusSeconds(600), "reports.read");

    http.get()
        .uri("/api/reports")
        .headers(h -> h.setBearerAuth(jwt))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void signedJwtWithoutReadScopeIsForbidden() {
    String jwt = signedToken(
        encoder, Instant.now().plusSeconds(600), "profile");

    http.get()
        .uri("/api/reports")
        .headers(h -> h.setBearerAuth(jwt))
        .exchange()
        .expectStatus().isForbidden();
}
~~~

Here `http` is a `WebTestClient.bindToServer()` configured as in section 7. The expiration test sets `exp` 600 seconds in the past to exceed typical clock skew tolerances; the issuer is valid so the expired case fails solely due to time. For an invalid-signature token, generate a token from **a different RSA key pair** and send it to the decoder trusting only `PAIR` above; expect `401`.

**Scope note:** the encoder creating the token and the decoder verifying it are **real implementations**, while the key/issuer are test-environment fixtures. This proves validation runs in the test context, not that the production authorization server issues tokens or that production trust store/JWKS settings are correct.

## 10. Form Login, Cookies/Sessions, and CSRF over Real HTTP

If the application uses form login, HTTP Basic does not fully model the application's protocol. You must test the proper steps:

1. `GET /login` to obtain the login page and (if CSRF is enabled) the CSRF token as configured.
2. Save the session cookie from the response; extract the valid CSRF token from HTML, cookie, or the application-designed endpoint.
3. `POST /login` sending username/password, CSRF token, and session cookie just like a real browser.
4. Verify success/failure responses, redirects, and new session cookies if configured.
5. Use the issued cookie to access protected endpoints; test without a cookie and with a cookie after logout.
6. `POST /logout` with a valid CSRF token per policy; reuse the old session and confirm it is rejected.

HTTP status codes vary by configuration. Form login typically returns **`302`** redirecting to the login page when unauthenticated, not necessarily `401`. On a wrong password, it may redirect to `/login?error`; when CSRF is missing, it may return `403` **before checking username/password**.

### 10.1. `with(csrf())` is a mock helper, not a browser-obtained token

~~~java
mockMvc.perform(post("/api/notes")
        .with(user("reader"))
        .with(csrf()))
    .andExpect(status().isOk());
~~~

This is a **mock request** case with simulated authentication and a valid CSRF token supplied by Spring Security Test. It checks server-side CSRF/authorization when the request has valid inputs, but does not prove the browser obtained the CSRF token and sent it back alongside its cookie/session.

For `RANDOM_PORT`, you must send **the real cookie and token from the previous response**. Do not apply the `csrf()` mock mutator assuming it will turn into a browser interacting over a socket.

### 10.2. When is it safe to disable CSRF?

Do not assume disabling CSRF is automatically safe simply because an API is called stateless. Consider whether a browser **automatically attaches** credentials (session cookies, cached Basic authentication, or similar mechanisms) when another site triggers a request. An API accepting only Bearer headers explicitly attached by a client application without relying on browser-attached credentials has a different threat model, yet still requires explicit evaluation.

A `POST` test missing CSRF returning `403` does not prove the password is wrong; include a control case with valid CSRF before interpreting authentication errors.

## 11. OAuth2/OIDC Login Requires a Test IdP, Not Just `oidcLogin()`

`oauth2Login()` and `oidcLogin()` in `spring-security-test` create a simulated logged-in state to test controllers and authorization. To prove the **login protocol** works, you need integration tests against a test authorization server/Identity Provider or a controlled integration environment:

| Step | Signals to verify |
| --- | --- |
| Initiate OAuth2 login | HTTP redirect to the right authorization endpoint, `client_id`, `redirect_uri`, `scope`, `state` |
| Receive callback | `state` matches stored request, authorization code is processed properly |
| Token exchange | Real HTTP POST to token endpoint with `grant_type=authorization_code`, `code`, `redirect_uri`, appropriate client authentication/PKCE |
| OIDC verification | ID token signature, issuer, audience, `exp`, `nonce`, and required constraints |
| Build principal | UserInfo/claims mapped accurately; only trusted authorities granted |
| Session/lifecycle | Cookies, session, logout, and failure cases match contract |

A test with only:

~~~java
mockMvc.perform(get("/api/me").with(oidcLogin()))
    .andExpect(status().isOk());
~~~

**has not executed** the steps above. It is very useful for testing how an endpoint handles a mock `OidcUser`, but it is not proof that an ID token was signed or a nonce matched.

For an OAuth2 Client supplying access tokens to downstream APIs, verify the real HTTP token endpoint of a test server and the outgoing Bearer header; a pre-populated mock `OAuth2AuthorizedClient` does not prove tokens were exchanged properly.

## 12. Data and Isolation Issues in Real HTTP Tests

HTTP integration tests differ from direct bean calls in that requests are handled by the server in a **separate context and transaction**. Common mistakes:

- **Uncommitted fixtures:** A `@Transactional` test creates a user inside JUnit's transaction and calls the server via `RANDOM_PORT`. Under standard isolation, the server cannot see the uncommitted user → test fails with `401` even though the data appears present in the test.
- **Session/cookie leakage:** One HTTP client reuses cookies across tests, causing a credential-less request to retain authentication.
- **Shared mutable usernames:** Test A modifies `reader`'s authorities while Test B is running, causing flaky failures.
- **Mocking the component under test:** `@MockBean AuthenticationManager` or `JwtDecoder` returning canned authentication/tokens can make tests pass without verifying passwords or signatures.
- **Tests accidentally hitting an external IdP:** OAuth2/JWT configs pointing to a real environment instead of a stable fixture make tests flaky and risk affecting live systems.

Recommended practices:

1. Create users, authorities, and key fixtures **before the HTTP request**, committed if the server uses a separate transaction.
2. Use a test database, unique IDs/usernames, and appropriate cleanup. Avoid production secrets or accounts.
3. Separate authentication provider, authorization policy, and token validation tests to pinpoint where failures occur.
4. Use `RANDOM_PORT` to avoid port collisions in CI.
5. Never print passwords, API keys, JWTs, session cookies, or client secrets into logs/test reports.
6. For clock-dependent tests, use a fixed clock or timestamps well outside clock skew boundaries.
7. For forms/sessions, explicitly retain or discard cookies rather than assuming the client has a default cookie jar.
8. For JSON responses, assert user content/context in addition to status codes to prevent false positives from another endpoint returning `200`.

**Note:** `@WithUserDetails` on a test thread creates `SecurityContext` from `UserDetailsService`; it also does not propagate identity over the `RANDOM_PORT` HTTP socket. To test real login, send credentials via the client.

## 13. Interpreting `200`, `401`, `403`, `302` by Security Chain

| Outcome | Typical explanation | Further checks needed |
| --- | --- | --- |
| `200 OK` | Request passed authentication and authorization, or endpoint is `permitAll` | Did it actually traverse the intended auth mechanism? Is the Principal right? |
| `401 Unauthorized` | Basic/Bearer requires authentication; missing/invalid credentials or invalid JWT | `WWW-Authenticate`, entry point type, decoder/provider error |
| `403 Forbidden` | Authenticated but missing authority; **or** CSRF rejected | Distinguish principal/authorities from CSRF |
| `302 Found` | Form login/OAuth2 start redirect or login failure redirect | Inspect `Location` and cookie/session |
| `5xx` | Application or infrastructure error | Never treat as a successful authentication/authorization outcome |

Do not write tests asserting "every guest must receive 401" without considering the entry point. Applications using form login may return a `302` redirect; applications with multiple security chains may behave differently across paths.

## 14. Common Misconceptions That Devalue Security Tests

| Misconception | Issue | How to verify |
| --- | --- | --- |
| `@WithMockUser` returns `200` so password is right | No password authentication ran | Send valid and invalid Basic/form credentials |
| `MockMvc` doesn't open a port so it can't test real auth | Confuses transport with identity source | Send `httpBasic()` through Servlet filters |
| `RANDOM_PORT` guarantees all auth mechanisms work | Has socket, but may not exercise target decoder/provider | Send real credentials/tokens and include negative cases |
| `jwt()`/`mockJwt()` has `exp` claim so expiration is tested | Helper mocks authentication | Send a real JWS through the decoder/validator |
| `oidcLogin()` proves the ID token is verified | No IdP/callback involved | Test OIDC flow, signature, issuer, audience, nonce |
| `200` with a valid token is sufficient | Decoder might accept anything | Add invalid-signature, expired, and missing-scope tokens |
| Wrong password returning `401` is sufficient | Provider might block every request | Add valid password returning `200` |
| `403` is always caused by a missing role | Might be missing CSRF | Test CSRF separately with a valid token |
| `@WithMockUser` crosses over to the real HTTP server | Local SecurityContext does not cross sockets | Send real Basic/Bearer/cookies |
| Replacing JwtDecoder with Mockito tests signatures | Mock decoder skips signature checks | Use a real decoder implementation |
| Sending Basic credentials in headers is safe on plain HTTP | Basic is only Base64-encoded, not transport-encrypted | Use HTTP only for local tests; enforce TLS in real environments |
| Tests should always use production tokens/users | Data, secret, and stability risks | Self-generated fixtures or controlled integration environments |

## 15. Minimum Test Matrix for a Protected Endpoint

For `GET /api/private` and `GET /api/admin` in the demo:

| Goal | Request | Expected |
| --- | --- | --- |
| Test policy with mock | `with(user("reader").roles("USER"))` | `200` on private |
| Prove mock skips user lookup | `with(user("does-not-exist"))` | Can still be `200` on private |
| Missing credentials | HTTP request without `Authorization` | `401` |
| Wrong password | Basic `reader / wrong-password` | `401` |
| Valid password | Basic `reader / correct-password` | `200` |
| Missing admin role | Basic `reader / correct-password` on admin | `403` |
| Valid admin role | Basic `administrator / admin-password` | `200` |
| Valid JWT token | Bearer JWS with valid signature, issuer, expiry, scope | `200` on reports |
| Invalid JWT signature | Bearer JWS signed by unknown key | `401` |
| Expired JWT | Bearer JWS with `exp` in the past | `401` |
| JWT missing scope | Valid Bearer JWS lacking `reports.read` | `403` |
| HTTP transport | `RANDOM_PORT` + `TestRestTemplate`/`bindToServer()` | Status, headers, body over real socket |

Always run both **accepted cases** and **rejected cases**. Negative cases catch systems that "permit everything"; positive cases catch systems that "block everything". With only one side tested, a suite can pass while missing critical flaws.

## 16. Hands-on Exercises

### Exercise 1 — Convert a mock principal into Basic credentials

Given a `MockMvc.with(user("reader").roles("USER"))` test returning `200`, rewrite it using `with(httpBasic("reader", "correct-password"))`. Add a wrong-password case expecting `401` and explain the difference in which authentication components run.

### Exercise 2 — Distinguish MockMvc from real HTTP

Re-run the three HTTP Basic cases (`401`, `403`, `200`) using `@SpringBootTest(RANDOM_PORT)` with `TestRestTemplate` or `WebTestClient.bindToServer()`. List what additional aspects are verified regarding the embedded server and what remains unverified regarding production proxies/TLS.

### Exercise 3 — A nonexistent mock principal

In a `@WithMockUser(username = "ghost")` or `with(user("ghost"))` test, the private endpoint still returns `200`. Send Basic `ghost` with any password and confirm `401`. Explain why the two outcomes do not contradict each other.

### Exercise 4 — Real JWT vs. mock JWT

Using the test RSA pair from section 9, write four tests: valid token, expired token, invalid signature, and missing scope. Verify `200`/`401`/`401`/`403` respectively; explain why `mockJwt()` cannot replace this validation test group.

### Exercise 5 — CSRF and sessions

A form-login application has `POST /login` and `POST /logout`. Design a real HTTP test walking through `GET /login` → CSRF token/cookie → login → protected endpoint → logout → re-access. Add a missing-CSRF case to distinguish `403` from a wrong password.

### Exercise 6 — WebFlux

Build a `SecurityWebFilterChain` with HTTP Basic and `MapReactiveUserDetailsService`. Compare `mockUser()`, Basic headers via `bindToApplicationContext(...).apply(springSecurity())`, and Basic headers via `bindToServer()`. Specify which parts of authorization, authentication, and network transport each test covers.

## 17. Checklist Before Claiming "End-to-End Integration Tested"

- [ ] Clarified whether tests use a mock principal or credentials from the request.
- [ ] Specified whether requests traverse MockMvc/mock WebFlux or a real HTTP socket.
- [ ] Target security filter chain and authentication manager/decoder actually run, not mocked or disabled.
- [ ] Positive cases with **valid** credentials/tokens produce the expected result.
- [ ] Negative cases with **invalid or missing** credentials/tokens are rejected.
- [ ] Cases with valid user/token but **missing authority** receive `403` per policy.
- [ ] For JWT, signature, issuer, expiration, and scopes are verified by real validators/converters when in scope.
- [ ] For OAuth2/OIDC, token endpoint/callback/ID token validation are tested separately if making claims about the protocol.
- [ ] For session/browser login, cookies and CSRF tokens follow the actual HTTP flow.
- [ ] Fixtures, transactions, test keys, and cookie state are isolated across tests.
- [ ] Logs/test reports do not expose real secrets, private keys, session cookies, or bearer tokens.
- [ ] Conclusions explicitly state scope limits: an embedded server does not equal full production networking/IdP.

## 18. Conclusion

A test using `@WithMockUser`, `user()`, `jwt()`, or `mockJwt()` primarily tests **what the application does once authentication already exists**. When the goal is **the mechanism that produces authentication**, send username/password, Bearer JWS, cookies, or OAuth2/OIDC messages in the request and let real security filters, managers/decoders, and validators process them.

**Do not confuse real authentication with real HTTP transport:** `MockMvc.with(httpBasic(...))` can verify valid/invalid passwords without opening a socket. `@SpringBootTest(RANDOM_PORT)` combined with an HTTP client additionally verifies the embedded server and HTTP transport, yet still requires valid credentials and explicit negative cases.

A strong test suite uses both layers: mock principal tests to rapidly cover many permission combinations, and purposeful integration tests to prove authentication providers, decoders, login flows, and network boundaries work properly.

## 19. References

- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): applying Spring Security filters in MockMvc.
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): `user()`, `httpBasic()`, and testing authentication.
- [Spring Security — MockMvc OAuth2 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()`, `oauth2Login()`, `oidcLogin()`, and mock limitations.
- [Spring Security — Reactive Web Test Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` with security and Reactor Context.
- [Spring Security — Reactive Authentication Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and Reactive principal testing.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): decoder, JWT validation, and authority mapping.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, `RANDOM_PORT`, and test clients.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): `bindToApplicationContext` and `bindToServer`.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF policy for browsers, sessions, and credential types.
