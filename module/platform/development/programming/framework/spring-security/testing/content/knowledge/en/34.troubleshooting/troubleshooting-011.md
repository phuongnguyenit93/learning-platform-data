# WebTestClient Mutators Do Not Apply to Real HTTP Requests

## 1. Symptom: mockUser() Is Present, Yet the Server Still Returns 401

In Spring Security Test, you may have successfully written a WebFlux test like this:

~~~java
client.mutateWith(mockUser("alice").roles("USER"))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();
~~~

Later, the team switches to `@SpringBootTest(webEnvironment = RANDOM_PORT)` and uses `WebTestClient.bindToServer()` to test over a real HTTP port. Keeping `mutateWith(mockUser(...))`, the author is surprised when requests return `401 Unauthorized`, or errors appear relating to the mock server/security test configurer.

The issue is not necessarily the `USER` role, controller, or password. **`mockUser()` is a helper that mocks `Authentication` inside a mock WebFlux exchange; it does not construct HTTP headers to send an identity to a server over a socket.**

In the `SPRING_SECURITY_TESTING` module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on both Servlet and Reactive stacks. Tools like `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC enable fast testing — yet you must distinguish **identities attached by tests to a mock exchange** from **credentials received and verified by the server from an HTTP request**.

After this lesson, you will be able to:

1. Identify whether a client is bound to a mock WebFlux context or a real HTTP server.
2. Explain why `mockUser()`, `mockJwt()`, `mockOidcLogin()`, and `csrf()` do not replace HTTP credentials, sessions, or CSRF tokens over the network.
3. Send HTTP Basic, Bearer JWS, form login, and cookies properly via `bindToServer()`.
4. Design `200`/`401`/`403` control cases to distinguish authentication, authorization, and CSRF.
5. Isolate failures caused by security chains, entry points, dependencies, wrong web stacks, or uncommitted test data.
6. Document accurately the exact integration level a test has proven.

## 2. Two Execution Modes of WebTestClient

`WebTestClient` is an API for building requests and asserting HTTP responses. **The same client name does not mean the same backend mode.** There are two key setup groups:

| Client binding mode | Example | Uses HTTP socket? | Fits mock security mutators? |
| --- | --- | --- | --- |
| Bound to WebFlux application context | `bindToApplicationContext(context)` | No | Yes, when `springSecurity()` is properly applied |
| Bound to mock router/controller | `bindToRouterFunction(router)` or `bindToController(controller)` | No | Depends on mock server/security filter setup; does not auto-load full security chain |
| Bound to real server | `bindToServer().baseUrl("http://localhost:" + port)` | **Yes** | Cannot use mock principal mutators to transmit authentication over sockets |
| Boot auto-configured client | `@AutoConfigureWebTestClient` / test injection | **Depends on test environment** | Must verify what it was bound to |

### 2.1. Binding to a Mock WebFlux Application Context

~~~java
WebTestClient client = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();
~~~

With this setup, Spring Security Test integrates with the mock server exchange inside the JUnit process. The `mockUser()` mutator creates a test authentication for the **simulated request**.

### 2.2. Binding to a Real HTTP Port

~~~java
WebTestClient http = WebTestClient.bindToServer()
        .baseUrl("http://localhost:" + port)
        .build();
~~~

This client communicates over HTTP with the embedded server. Requests must carry **credentials the server can read**: `Authorization` headers, form fields, cookies, CSRF tokens, or bearer access tokens. A `SecurityContext` on the JUnit side is not an HTTP wire format.

### 2.3. Two Axes Not to Confuse

| Identity source | Request path | What is verified |
| --- | --- | --- |
| `mockUser()` | Mock WebFlux | Authorization with a mock principal |
| HTTP Basic header | Mock WebFlux | Filter/manager validates username/password on simulated request |
| HTTP Basic header | Real server | Filter/manager **and** HTTP path over socket |
| `mockJwt()` | Mock WebFlux | Authorization with a mock `JwtAuthenticationToken` |
| Genuinely signed Bearer JWS | Mock WebFlux with real decoder | JWT decoder/validators and policy, without TCP |
| Genuinely signed Bearer JWS | Real server with real decoder | JWT decoder/validators, policy, and HTTP boundary |
| `@WithMockUser` on JUnit thread | Real server | Does not supply identity for network requests |

**Subtlety:** not every `WebTestClient` configuration feature is disabled under `bindToServer()`. Regular client options like `baseUrl`, `defaultHeader`, timeouts, or sending HTTP Basic/Bearer headers **still work**. The limitation applies specifically to `spring-security-test`'s **mock-server security mutators**, not every HTTP client customizer.

## 3. Where Does the Request Go? Cause-Isolation Diagram

~~~mermaid
flowchart TD
    A["JUnit calls WebTestClient"] --> B{"Where is client bound?"}
    B -- "ApplicationContext / mock WebFlux" --> C["MockServerWebExchange"]
    C --> D["springSecurity() test configurer"]
    D --> E["mockUser / mockJwt creates mock Authentication"]
    E --> F["SecurityWebFilterChain and handler in context"]
    B -- "bindToServer()" --> G["HTTP client encoder"]
    G --> H["TCP / embedded server"]
    H --> I["Server's SecurityWebFilterChain"]
    I --> J{"Does request carry real credentials?"}
    J -- "No" --> K["Entry point: 401 or redirect"]
    J -- "Yes" --> L["Authentication manager / decoder"]
    L -- "Valid" --> M["Authorization and controller"]
    L -- "Invalid" --> N["401 / authentication failure"]
~~~

When debugging, pinpoint the **first node skipped**. If a test uses a mock principal against real HTTP, the server receives no authentication material at all. Only if real Basic/JWT credentials are sent and still yield `401` should you investigate the authentication manager, decoder, user store, or token validator.

## 4. Complete WebFlux Example to Reproduce the Failure

Let's prepare a WebFlux app with:

| Request | Rule | Expected |
| --- | --- | --- |
| `GET /api/public` | `permitAll()` | Guest receives `200` |
| `GET /api/private` | `authenticated()` | No credentials `401`; valid Basic `200` |
| `GET /api/admin` | `hasRole('ADMIN')` | USER `403`; ADMIN `200` |
| `POST /api/notes` | `authenticated()` and default CSRF | Missing CSRF typically `403` |

Minimal Gradle dependencies for the demo:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

Depending on the Spring Boot version, test auto-configuration packages may differ; the examples explicitly build `WebTestClient` so the binding mode is crystal clear.

### 4.1. Controller

~~~java
import java.security.Principal;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class DemoApi {

    @GetMapping("/api/public")
    Mono<String> publicInfo() {
        return Mono.just("public");
    }

    @GetMapping("/api/private")
    Mono<Map<String, String>> privateInfo(Mono<Principal> principal) {
        return principal.map(p -> Map.of("user", p.getName()));
    }

    @GetMapping("/api/admin")
    Mono<String> admin() {
        return Mono.just("admin");
    }

    @PostMapping("/api/notes")
    Mono<String> createNote() {
        return Mono.just("created");
    }
}
~~~

### 4.2. Security Configuration Using HTTP Basic

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class DemoSecurity {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http.authorizeExchange(ex -> ex
                    .pathMatchers("/api/public").permitAll()
                    .pathMatchers("/api/admin").hasRole("ADMIN")
                    .pathMatchers("/api/private", "/api/notes")
                        .authenticated()
                    .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    MapReactiveUserDetailsService users() {
        UserDetails reader = User.withUsername("reader")
                .password("{noop}reader-password")
                .roles("USER")
                .build();

        UserDetails admin = User.withUsername("admin")
                .password("{noop}admin-password")
                .roles("ADMIN")
                .build();

        return new MapReactiveUserDetailsService(reader, admin);
    }
}
~~~

`{noop}` is strictly for fixed **test** accounts. Real systems require strong password encoders, secure secrets storage, and HTTPS. Because HTTP Basic is enabled, the demo expects unauthenticated requests to protected endpoints to receive `401`; with form login, the response can be a `302` redirect.

## 5. Test A: Mock WebFlux Using mockUser() Properly

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class MockReactiveSecurityTests {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
                .bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void guestIsRejected() {
        client.get()
              .uri("/api/private")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void mockReaderGetsPrivateContent() {
        client.mutateWith(mockUser("reader").roles("USER"))
              .get()
              .uri("/api/private")
              .exchange()
              .expectStatus().isOk()
              .expectBody()
              .jsonPath("$.user").isEqualTo("reader");
    }

    @Test
    void mockReaderCannotEnterAdminArea() {
        client.mutateWith(mockUser("reader").roles("USER"))
              .get()
              .uri("/api/admin")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void mockAdminCanEnterAdminArea() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
              .get()
              .uri("/api/admin")
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void postWithoutCsrfIsRejected() {
        client.mutateWith(mockUser("reader").roles("USER"))
              .post()
              .uri("/api/notes")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void postWithCsrfIsAccepted() {
        client.mutateWith(mockUser("reader").roles("USER"))
              .mutateWith(csrf())
              .post()
              .uri("/api/notes")
              .exchange()
              .expectStatus().isOk();
    }
}
~~~

**Valid conclusion:** `SecurityWebFilterChain` and controllers in the mock application context allow USER on `/api/private`, deny USER on `/api/admin`, allow ADMIN, and enforce CSRF on `POST`.

**Invalid conclusion:** "Password `reader-password` was verified" or "an out-of-process HTTP client logged in successfully." `mockUser()` never sends a password for `ReactiveAuthenticationManager` to check.

### 5.1. An Important Control Check

You can supply a username **that does not exist in the user store**:

~~~java
client.mutateWith(mockUser("ghost").roles("USER"))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk()
      .expectBody()
      .jsonPath("$.user").isEqualTo("ghost");
~~~

This case can return `200`. That is not a Spring Security bug: the test itself constructed the `ghost` principal and declared it authenticated in the mock exchange. The test's goal is authorization with a mock principal, **not account lookup**.

## 6. Test B: RANDOM_PORT with bindToServer()

Now the requirement changes: verify authentication from real HTTP requests, for both valid and invalid passwords.

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealHttpReactiveSecurityTests {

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
    void guestIsRejectedByServer() {
        http.get()
            .uri("/api/private")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void wrongPasswordIsRejectedByServer() {
        http.get()
            .uri("/api/private")
            .headers(h -> h.setBasicAuth(
                "reader", "wrong-password"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void correctPasswordIsAuthenticatedByServer() {
        http.get()
            .uri("/api/private")
            .headers(h -> h.setBasicAuth(
                "reader", "reader-password"))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.user").isEqualTo("reader");
    }

    @Test
    void readerCannotEnterAdminArea() {
        http.get()
            .uri("/api/admin")
            .headers(h -> h.setBasicAuth(
                "reader", "reader-password"))
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminCanEnterAdminArea() {
        http.get()
            .uri("/api/admin")
            .headers(h -> h.setBasicAuth(
                "admin", "admin-password"))
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void inventedAccountIsRejected() {
        http.get()
            .uri("/api/private")
            .headers(h -> h.setBasicAuth(
                "ghost", "any-password"))
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

Credentials **travel in HTTP headers**; the server receives the request, runs `SecurityWebFilterChain`, `ReactiveAuthenticationManager`, and `MapReactiveUserDetailsService`, and only then permits access.

### 6.1. Why Test Both Valid and Invalid Passwords?

| Request | Expected | Under an "allow all" bug | Under a "deny all" bug |
| --- | --- | --- | --- |
| No credentials | `401` | Caught easily | Could still pass |
| Wrong password | `401` | Caught easily | Could still pass |
| Right password | `200` | Could still pass | Caught easily |
| USER lacking ADMIN | `403` | Caught easily | Insufficient evidence |
| Authorized ADMIN | `200` | Could still pass | Caught easily |

Do not test only `401` and conclude authentication works: a server rejecting every request also returns `401`. You need at least one **authentication success** case and one **authentication failure** case.

### 6.2. HTTPS Is Required in Real Environments

`Authorization: Basic ...` only Base64-encodes username/password; it **does not encrypt the transport**. Using HTTP on localhost in test fixtures is a controlled test condition; real environments must use TLS and proper configuration. Never log Basic/Bearer headers or credentials into test reports.

## 7. Reproducing the Mistake: Why mutateWith(mockUser()) Cannot Save Real HTTP

An **unsuitable** example:

~~~java
@Test
void incorrectAttemptToUseMockIdentityAcrossSocket() {
    WebTestClient http = WebTestClient.bindToServer()
        .baseUrl("http://localhost:" + port)
        .build();

    http.mutateWith(mockUser("reader").roles("USER"))
        .get()
        .uri("/api/private")
        .exchange()
        .expectStatus().isOk();
}
~~~

This is an **example of a flawed test design**, not code for a production test suite. Depending on the Spring Security Test version and attached connector, applying a mock-server configurer on a real HTTP client may fail during setup or simply fail to send any authentication the server can use. **Do not rely on a single exact error message** as a universal rule across versions.

Fix it to:

~~~java
http.get()
    .uri("/api/private")
    .headers(h -> h.setBasicAuth("reader", "reader-password"))
    .exchange()
    .expectStatus().isOk();
~~~

Or if the application uses Bearer JWT, send:

~~~java
http.get()
    .uri("/api/private")
    .headers(h -> h.setBearerAuth(signedJws))
    .exchange()
    .expectStatus().isOk();
~~~

In the JWT example, `signedJws` **must carry a valid signature trusted by the server's configured real decoder**; a string like `"fake"` is not a valid JWT.

### 7.1. @WithMockUser on the Test Method Does Not Cross the Socket Either

~~~java
@Test
@WithMockUser(username = "reader", roles = "USER")
void methodAnnotationDoesNotBecomeHttpCredentials() {
    http.get()
        .uri("/api/private")
        .exchange()
        .expectStatus().isUnauthorized();
}
~~~

`@WithMockUser` creates a test security context on the JUnit side. When `WebTestClient.bindToServer()` sends a request over a socket, it **does not automatically add an `Authorization` header or session cookie**. Thus, the guest request is still rejected under our HTTP Basic demo.

If this test unexpectedly receives `200`, check for default headers, reused cookies/sessions, `permitAll()` endpoints, or disabled filter chains. Do not jump to thinking the annotation "crossed the network."

### 7.2. ReactiveSecurityContextHolder Is Not an HTTP Protocol

In WebFlux, authentication is carried through the Reactor Context via `ReactiveSecurityContextHolder`. That context belongs to the running server request's pipeline and **cannot be copied automatically onto a new HTTP request from another process/client**.

For the server to build authentication, use an HTTP-borne input: Basic/form credentials, bearer tokens, valid session cookies, mTLS, or another mechanism the server actually supports. A test-side Reactor Context is not an HTTP header.

## 8. Do Not Confuse Client-Configuring mutate() with Mock-Server Security Mutators

`WebTestClient` has client mutations that **remain valid against a real server**, such as setting a base URL, default headers, or timeouts:

~~~java
import java.time.Duration;

WebTestClient http = WebTestClient.bindToServer()
        .baseUrl("http://localhost:" + port)
        .responseTimeout(Duration.ofSeconds(5))
        .defaultHeader("X-Test-Client", "security-suite")
        .build();
~~~

Requests can still carry credentials:

~~~java
http.get()
    .uri("/api/private")
    .headers(headers -> headers.setBasicAuth(
        "reader", "reader-password"))
    .exchange()
    .expectStatus().isOk();
~~~

The key is not "any method containing *mutate* only works in mocks," but **what the configurer actually mutates**. `SecurityMockServerConfigurers.mockUser`, `mockJwt`, `mockOAuth2Login`, and `csrf` rely on mock WebFlux infrastructure; they are not equivalent to sending HTTP headers/bodies/cookies.

## 9. JWT: Moving from mockJwt() to Real Bearer JWS

A valid Reactive policy test:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt().jwt(jwt -> jwt
            .subject("alice")
            .claim("scope", "reports.read")))
      .get()
      .uri("/api/reports")
      .exchange()
      .expectStatus().isOk();
~~~

This test is meaningful only for the corresponding endpoint and policy inside a WebFlux context. `mockJwt()` supplies a mock principal, bypassing `ReactiveJwtDecoder` and token validators.

When switching to `bindToServer()`:

~~~java
WebTestClient http = WebTestClient.bindToServer()
    .baseUrl("http://localhost:" + port)
    .build();

http.get()
    .uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(validSignedJws))
    .exchange()
    .expectStatus().isOk();
~~~

Here `validSignedJws` is signed with the **fixture private key**, the server's decoder trusts the corresponding public key, and claims satisfy configured `iss`, `aud`, `exp`, `nbf`, and `scope` policies. This lesson omits a hardcoded JWT string because a token not signed by the key your decoder trusts will fail the test.

### 9.1. Mandatory Negative Cases

| Bearer token | What the test must reach | Typical expectation |
| --- | --- | --- |
| No token | Authentication entry point | `401` |
| Validly signed JWS, unexpired, right scope | Decoder, validators, authorization | `200` |
| Bad-signature JWS | Rejected by decoder | `401` |
| Expired JWS | Rejected by timestamp validator | `401` |
| Wrong-issuer/audience JWS per policy | Rejected by claim validator | `401` |
| Valid JWS lacking scope | Authentication succeeds, authorization denies | `403` |

Do not replace the decoder with a Mockito mock returning `Jwt` when the goal is "bad signatures must be rejected." A mocked decoder can make tests return `200` while hiding whether signature verification exists.

### 9.2. A Token with Past exp Does Not Prove Expiration Is Blocked

~~~java
client.mutateWith(mockJwt().jwt(jwt -> jwt
            .subject("alice")
            .expiresAt(Instant.now().minusSeconds(600))))
      .get()
      .uri("/api/reports")
      .exchange()
      .expectStatus().isOk();
~~~

If the policy only checks `authenticated()`, a mock JWT request can still succeed because the test injects a pre-built JWT authentication without calling validators. That is **not** proof the real system accepts expired JWTs. To test expiration, send a real JWS through `ReactiveJwtDecoder` and assert the result.

## 10. CSRF: Why Doesn't mutateWith(csrf()) Create a Token for Real Browsers?

Mock WebFlux:

~~~java
client.mutateWith(mockUser("reader").roles("USER"))
      .mutateWith(csrf())
      .post()
      .uri("/api/notes")
      .exchange()
      .expectStatus().isOk();
~~~

`csrf()` prepares CSRF state for the mock server exchange. It **does not** execute the HTTP flow itself:

1. The client calls an endpoint for the server to issue or expose a CSRF token.
2. The client receives the token and, if required, the matching session cookie/CSRF cookie.
3. The client preserves the exact cookie/token from the response.
4. The client submits the token back in a form field or HTTP header matching the real repository/request handler.
5. Spring Security compares the request token against the stored/verified state.

With `WebTestClient.bindToServer()`, execute that HTTP flow like an external client. Do not apply `csrf()` and assume browsers automatically possess a valid token.

### 10.1. Cookies and Headers Depend on Configuration

- With session-based CSRF, tokens can be tied to `WebSession`; copying only the header token without preserving the session cookie can fail with `403`.
- With `CookieServerCsrfTokenRepository`, the app may use a cookie and `X-XSRF-TOKEN` header per configuration; exact token encoding/masking also depends on your version's `ServerCsrfTokenRequestHandler`.
- With frontend login, the CSRF token may come from an HTML/meta tag or an application-provided `GET /csrf` endpoint.

Do not assume `GET /csrf` is created automatically by Spring Security in every project. If the app lacks a token-exposure mechanism for test clients, design a valid observation path per contract rather than hardcoding `"csrf-test-value"` and pretending it is valid.

### 10.2. Distinguishing 401 and 403 in POST Requests

Assuming CSRF and authentication are both enabled:

| Request | Typical outcome | Conclusion |
| --- | --- | --- |
| Anonymous POST, missing CSRF | `403` | CSRF may block before authentication |
| Valid Basic POST, missing CSRF | `403` | Likely CSRF; does not prove missing role |
| Valid Basic POST, valid CSRF | `2xx` per API | Authentication and CSRF both satisfied |
| Invalid Basic POST, valid CSRF | `401` per Basic entry point | Authentication failed |
| Valid Basic POST, valid CSRF, lacking permission | `403` | Authorization denies if that rule runs |

Never use a CSRF-less POST returning `403` to conclude `hasRole('ADMIN')` works. To test authorization, ensure the request satisfies CSRF first.

## 11. Form Login and Sessions: Cookies Must Travel Over HTTP

For apps using form login, HTTP authentication is typically a **multi-request sequence**, not a single request with a mock user.

A realistic test workflow:

1. `GET /login` to fetch HTML/form and a CSRF token if enabled.
2. Save the session cookie from the response along with the matching CSRF token.
3. `POST /login` with username/password, CSRF token, and required cookies.
4. Verify redirect or login success per config, and capture any rotated session cookie from the server.
5. `GET /api/private` with the issued cookie → allowed.
6. `GET /api/private` without a cookie → denied or redirected.
7. `POST /logout` with valid cookie and CSRF, then verify the old cookie no longer grants access.

### 11.1. Do Not Assume WebTestClient Automatically Manages a Browser Cookie Jar

An HTTP test client does not necessarily maintain a browser-style cookie jar. Explicitly capture cookies from HTTP responses and send them on subsequent requests; also check whether session IDs rotate on login.

Example sending a cookie on a request:

~~~java
http.get()
    .uri("/api/private")
    .cookie("SESSION", sessionCookieValue)
    .exchange()
    .expectStatus().isOk();
~~~

`sessionCookieValue` must come from a real login response in the test flow; `"SESSION"` is a common example name for WebFlux sessions and can vary by cookie config. Inventing an arbitrary cookie string will not make the server recognize a user.

### 11.2. @WithMockUser Without a Cookie Is Still a Guest to a Real Server

~~~java
@Test
@WithMockUser(username = "reader")
void fakeAuthenticationDoesNotPersistToHttpSession() {
    http.get()
        .uri("/api/private")
        .exchange()
        .expectStatus().isUnauthorized();
}
~~~

The `401` assertion fits section 4's HTTP Basic example. With form login, a sessionless client may receive `302`. **An annotation on a test method does not replace the login workflow.**

## 12. OAuth2/OIDC Login: Mock Helpers Do Not Replace Authorization Code Flow

In mock WebFlux:

~~~java
client.mutateWith(mockOidcLogin())
      .get()
      .uri("/api/me")
      .exchange()
      .expectStatus().isOk();
~~~

This tests how the app handles a mocked `OidcUser`. With `bindToServer()`, verifying real OIDC login requires:

1. Starting login and asserting the redirect to the authorization endpoint.
2. Preserving `state` and session/cookie-stored values.
3. Interacting with a test authorization server/IdP and receiving the `code` callback.
4. Exchanging the code at the token endpoint, verifying `client_id`, client authentication, `redirect_uri`, `grant_type`, and PKCE when applicable.
5. Verifying ID token signature, issuer, audience, expiration, nonce, and authorities mapping.
6. Calling protected endpoints with the post-login session/cookie, then testing logout and failure paths.

`mockOAuth2Login()`, `mockOidcLogin()`, and `mockOAuth2Client()` supply pre-mocked principals or authorized clients. They **do not prove** the token endpoint was called or that an Identity Provider verified identity.

**Do not convert** a `mockOidcLogin()` test to `bindToServer()` simply by changing the base URL and expecting `200`: real login tests require a test IdP, callbacks/cookies, and matching server configuration.

## 13. Can Servlet Apps Use WebTestClient?

Yes. When `WebTestClient.bindToServer()` sends HTTP over a socket, it can test a **Servlet server**. However, WebFlux mock-server mutators do not turn into a Servlet `SecurityContext`.

| Need | Servlet | Reactive |
| --- | --- | --- |
| Mock request with mock principal | `MockMvc.perform(...).with(user(...))` | `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` then `mutateWith(mockUser(...))` |
| Real HTTP, Basic | `TestRestTemplate` or `WebTestClient.bindToServer()` sending Basic header | `WebTestClient.bindToServer()` sending Basic header |
| Real HTTP, Bearer | HTTP `Authorization: Bearer ...` to Servlet resource server | HTTP `Authorization: Bearer ...` to Reactive resource server |
| Real HTTP, session | Servlet session cookie over HTTP | WebFlux session cookie over HTTP |
| Method policy tests only | `@WithMockUser` with Spring test context | `@WithMockUser` with appropriate Reactive Security Test setup |

In Servlet mock HTTP, the helper:

~~~java
mockMvc.perform(get("/api/private")
        .with(user("reader").roles("USER")))
    .andExpect(status().isOk());
~~~

sets a mock principal on the `MockMvc` request. To test an HTTP Basic password:

~~~java
mockMvc.perform(get("/api/private")
        .with(httpBasic("reader", "reader-password")))
    .andExpect(status().isOk());
~~~

`httpBasic(...)` is a request post-processor that **builds an HTTP `Authorization` header**, not a helper attaching pre-verified authentication. That is why `MockMvc` can verify real passwords **without opening a socket**; authentication source and network transport are two independent axes.

## 14. Why RANDOM_PORT + @AutoConfigureWebTestClient Easily Misleads

In Spring Boot, `@SpringBootTest(webEnvironment = MOCK)` and `@SpringBootTest(webEnvironment = RANDOM_PORT)` create different environments:

| Boot environment | Meaning | Recommended usage in this lesson |
| --- | --- | --- |
| `MOCK` | Simulated web server, no open port | Bind to WebFlux application context and `apply(springSecurity())` when using mock mutators |
| `RANDOM_PORT` | Runs embedded server on a random port | Capture `@LocalServerPort`, call `bindToServer()`, send real credentials |
| `DEFINED_PORT` | Runs embedded server on configured port | Use only with clear reason, avoid CI port conflicts |
| `NONE` | No web environment initialized | No default HTTP client/server for tests |

`@AutoConfigureWebTestClient` can provide a pre-configured client in compatible test contexts, yet you must verify **whether that client binds to a mock exchange or a real server**. When diagnosing this distinction, explicitly building the client with `bindToApplicationContext(...)` or `bindToServer()` makes test scope unambiguous.

When both `spring-boot-starter-web` and `spring-boot-starter-webflux` are on the classpath, Spring Boot may choose **Servlet** unless web application type is specified. Having `WebTestClient` on the test classpath does not prove the server runs WebFlux.

## 15. Troubleshooting Table: Symptom → Cause → Verification

| Symptom | Possible cause | Diagnostic step |
| --- | --- | --- |
| `mockUser()` works on mock context yet `bindToServer()` gets `401` | Mock principal is not transmitted over sockets | Send real Basic/Bearer/session cookie |
| Calling `mutateWith(mockJwt())` with real HTTP fails setup | Configurer only supports mock-server exchanges | Remove mock mutator, send JWS in header |
| `@WithMockUser` has no effect on `RANDOM_PORT` requests | Authentication exists only in test execution context | Inspect raw request headers/cookies |
| Right Basic credentials still return `401` | Wrong password, encoder/user store mismatch, wrong filter chain | Keep valid/invalid cases; verify server config |
| Wrong Basic credentials return `200` | Public endpoint, bypassed filter chain, or test client reused cookie | Try guest, clear cookies/default auth, check policy |
| Logged-in USER gets `403` on admin | Missing `ROLE_ADMIN` authority | Check actual authorities; add ADMIN `200` case |
| Anonymous gets `302` instead of `401` | Form login entry point | Assert `Location` and login redirect |
| POST with right Basic still gets `403` | Missing CSRF | Send valid CSRF token with matching cookie/session |
| Attaching `csrf()` to real HTTP has no effect | Mutator targets mock exchange | Obtain token from real HTTP flow and resend |
| Private GET returns `200` without credentials | `permitAll` route, stale cookie/default header, or disabled filters | Create fresh client, inspect security matchers and request |
| Mock JWT gets `200` yet real Bearer gets `401` | Decoder/issuer/signature/expiry differs from mock | Test validly signed JWS, bad signature, issuer, scope |
| Valid signed JWT gets `403` | Authenticated, yet missing scope/role | Inspect converter and authority mapping |
| Cookie from login does not work | Session not preserved, wrong cookie name/path, incomplete login | Inspect `Set-Cookie`, request `Cookie`, redirects |
| Real HTTP tests flake green/red | Shared port/fixture/DB state/transaction/cookies | Use `RANDOM_PORT`, committed isolated fixtures |
| `@AutoConfigureWebTestClient` fails to inject client | Wrong web app type/annotation/dependency for version | Check Boot version and choose explicit setup |
| MockMvc helper `user()` used on WebTestClient | Confused Servlet `RequestPostProcessor` with Reactive mutator | Check Javadoc/static imports for right stack |
| JWT validation test passes due to mocked decoder | Real decoder never ran | Use real `ReactiveJwtDecoder` implementation with test key |

Never "fix" issues by adding `permitAll()`, disabling filters, or calling `csrf().disable()` just to turn `401`/`403` into `200`. Doing so hides the exact vulnerability tests are supposed to detect.

## 16. Ordered Diagnosis to Avoid Fixing the Wrong Layer

When a test executing real HTTP requests does not return the expected status, follow these steps:

### Step 1 — Confirm Requests Hit a Real Server

- Does the test use `@SpringBootTest(webEnvironment = RANDOM_PORT)` or a separate server?
- Does `baseUrl` match the host/port from `@LocalServerPort`?
- Is `bindToApplicationContext` or `bindToServer` being used?
- If using an auto-configured client, confirm its binding scope before applying mock mutators.

### Step 2 — Check Whether the HTTP Request Carries Authentication Material

- Was the `Authorization` header actually set?
- Do fixture username/password match the server-side user store?
- Is the Bearer token **signed** and unexpired rather than a dummy `"fake"` string?
- Is there a real session cookie from a prior login?
- For POSTs, is a valid CSRF token bound to the session/cookie present?

Never log literal passwords, bearer tokens, or session cookies. Log only safe signals such as header **presence/absence**, authentication mechanism, verified issuer, and status code.

### Step 3 — Separate Authentication from Authorization

- `401`: with Basic/Bearer, usually unauthenticated; inspect entry point/decoder/provider.
- `403`: may be authenticated yet lacking permission, **or** rejected by CSRF.
- `302`: may redirect to login or an authorization endpoint per configuration.
- `200`: does not prove authentication ran if the route is `permitAll`.

### Step 4 — Inspect the Server's Security Chain

- Did the server register the right `SecurityWebFilterChain` or `SecurityFilterChain`?
- Are there multiple chains with `securityMatcher`/`@Order`? Which chain matches the request?
- Does the endpoint actually invoke the protected controller/service?
- Is a proxy, gateway, or custom filter altering headers?
- Is the test client accidentally reusing default headers or old cookies?

### Step 5 — Check Data and Transactions

With `RANDOM_PORT`, the HTTP server processes requests in a different context/transaction from the test method. If a fixture user was inserted inside a JUnit `@Transactional` test without committing, the server will not see it. Create committed fixtures with proper isolation and clean up state after the test.

### Step 6 — Add Control Pairs

After fixing, run:

- Guest → rejected.
- Wrong credentials → rejected.
- Valid credentials, sufficient permission → allowed.
- Valid credentials, insufficient permission → rejected.

With only one branch, tests stay green even if the server always allows or always denies everything.

## 17. Observing Responses Properly Without Treating Logs as Assertions

Real HTTP test example with Basic:

~~~java
http.get()
    .uri("/api/private")
    .headers(h -> h.setBasicAuth("reader", "wrong-password"))
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader().exists("WWW-Authenticate");
~~~

`WWW-Authenticate` is a header commonly returned by HTTP Basic challenges; assert it when your demo security chain enables the Basic entry point. For form-login redirects, check `Location` instead of expecting a Basic challenge.

For successful requests:

~~~java
http.get()
    .uri("/api/private")
    .headers(h -> h.setBasicAuth("reader", "reader-password"))
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.user").isEqualTo("reader");
~~~

Body assertions confirm the `200` did not come from a public endpoint or default empty response. Still, avoid asserting only values the client constructed locally if the server never processed the request; assertions must verify **responses from the system under test**.

## 18. Minimum Test Suite After Fixing

| Case | Binding | Identity input | Expected | What it proves |
| --- | --- | --- | --- | --- |
| A | Mock WebFlux | `mockUser("reader")` | `200` private | Rule for mock principal |
| B | Mock WebFlux | `mockUser("reader")` | `403` admin | Rule for missing permission |
| C | Real HTTP | No credentials | `401` private | Entry point protects route |
| D | Real HTTP | Basic wrong password | `401` private | Authentication rejects |
| E | Real HTTP | Basic right password | `200` private | Authentication accepts |
| F | Real HTTP | Valid Basic USER | `403` admin | Post-login authorization |
| G | Real HTTP | Valid Basic ADMIN | `200` admin | Sufficient permission |
| H | Mock WebFlux | `mockJwt()` with scope | Per policy | Mock JWT principal handled |
| I | Real HTTP | Badly signed Bearer JWS | `401` | Decoder rejects token |
| J | Real HTTP | Valid Bearer JWS, missing scope | `403` | Scope-based authorization |
| K | Mock WebFlux | Mock USER + `csrf()` | `2xx` POST | CSRF on mock exchange |
| L | Real HTTP | Cookie/CSRF received from server | `2xx` POST | HTTP CSRF/session flow |

The JWT and CSRF cases at the bottom **apply only when the application actually configures those mechanisms**. Do not try to run all of them against a simple HTTP Basic `SecurityWebFilterChain` without adding the corresponding resource-server/CSRF/session flows.

## 19. Lab Exercises

### Exercise 1 — From Mock Test to Real HTTP

Given `client.mutateWith(mockUser("reader"))` returning `200` on `/api/private`, write a test using `@SpringBootTest(RANDOM_PORT)` and `WebTestClient.bindToServer()` sending `Authorization: Basic` with the right password. Add wrong-password `401` and credential-less `401` cases. Explain why `mockUser()` cannot replace those two cases.

### Exercise 2 — Distinguishing API Bugs from Test Setup Bugs

A test calls `http.mutateWith(mockJwt())` when `http` was created via `bindToServer()`. Identify what the mutator tries to modify and why `SecurityContext` cannot cross sockets. Fix it by generating a real signed JWS with a test key, configuring `ReactiveJwtDecoder`, and sending a Bearer header.

### Exercise 3 — Why Is POST Still 403?

The server accepts valid Basic credentials yet `POST /api/notes` returns `403`. Write two cases: valid-Basic POST without CSRF is rejected, and valid-Basic POST with the matching CSRF token and session is allowed. Explain why you cannot conclude the user lacked a role solely from the first `403`.

### Exercise 4 — Cookies Do Not Follow Automatically

Design a form-login HTTP test that captures `Set-Cookie` after login, uses the cookie to call `/api/private`, and then calls again without the cookie and after logout. Explain why an `@WithMockUser` test does not verify session lifecycle.

### Exercise 5 — Servlet Can Also Use WebTestClient

A Spring MVC project uses `MockMvc.with(user())` for role tests. Add a `WebTestClient.bindToServer()` test sending Basic credentials to the Servlet `RANDOM_PORT` server. Compare when the servlet filter chain runs with a mock principal versus when the authentication provider processes real credentials.

### Exercise 6 — Identifying Bugs from Status Codes

Given outcomes: GET private `401`, GET admin `403`, GET private `302`, and POST `403`. Describe at least two valid hypotheses per status along with control checks distinguishing Basic authentication, form login, roles, and CSRF.

### Exercise 7 — No Hardcoded Ports

Write a `@BeforeEach` building `WebTestClient` from `@LocalServerPort`; prove the test never hardcodes `8080`. Run tests in parallel with isolated data and describe how to avoid sharing sessions, fixtures, and tokens.

## 20. Final Diagnostic Checklist

- [ ] Clearly identified whether `WebTestClient` binds to a mock context or a real HTTP server.
- [ ] Not using `mockUser()/mockJwt()/mockOidcLogin()/csrf()` to pass credentials across sockets.
- [ ] `@WithMockUser` is not treated as a real form-login/Basic/Bearer request.
- [ ] HTTP Basic credentials are in the `Authorization` header and processed by the server.
- [ ] For JWT, tokens are genuinely signed and the real decoder/validator runs.
- [ ] For form login, cookies/sessions are captured from responses and resent accurately.
- [ ] For CSRF, tokens come from the appropriate HTTP flow; not just mock `csrf()`.
- [ ] Confirmed the server's actual security chain and entry point for the tested route.
- [ ] Distinguished `401`, `403`, and `302` by specific root cause.
- [ ] Included both valid-credential success and invalid-credential failure cases.
- [ ] Included both authorized success and under-privileged failure cases.
- [ ] Test data exists before the request and is committed when needed.
- [ ] Tests isolate cookies, sessions, ports, user data, JWT fixtures, and clocks.
- [ ] Did not disable security filters, CSRF, or open `permitAll` just to make tests pass.
- [ ] Test reports clearly state scope: mock principal policy, authentication integration, or HTTP transport.

## 21. Conclusion

When `WebTestClient` uses `bindToApplicationContext(...)` with `springSecurity()`, mutators like `mockUser()`, `mockJwt()`, and `csrf()` are great for testing **security policies inside a mock WebFlux exchange**. When `WebTestClient` uses `bindToServer()`, it sends a **real HTTP request**: identity must be established by the server from credentials, tokens, or sessions carried on the wire.

**Receiving `401` does not automatically mean Spring Security dropped the principal.** First check whether that principal was ever sent over HTTP. Fix tests by picking the right tool for the target: mock mutators for policy checks; real HTTP Basic, Bearer JWS, or form login/cookies/CSRF for authentication and the HTTP boundary.

A trustworthy test suite covers both **allowed** and **denied** branches, states clearly which components executed, and never claims more than `200`/`401`/`403` results actually prove.

## 22. References

- [Spring Security — Reactive Test Web Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `bindToApplicationContext` and `springSecurity()`.
- [Spring Security — Reactive Authentication Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()`, mock authentication.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`.
- [Spring Security — Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `csrf()` for mock WebFlux.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): mock binding and `bindToServer()`.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, `MOCK`, `RANDOM_PORT`, and test clients.
- [Spring Security — Reactive JWT Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): `ReactiveJwtDecoder` and token validation.
- [Spring Security — Servlet MockMvc Test Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): Servlet test helpers and mock filter configuration.
