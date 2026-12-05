# Limitations of Mocked Identities with Respect to Real Authentication Mechanisms

## 1. Context: What Does a Green Test Actually Prove?

In a Reactive application using Spring WebFlux and Spring Security, `WebTestClient` can send requests simulating a logged-in user with `spring-security-test`:

~~~java
client.mutateWith(mockUser("learner").roles("USER"))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();
~~~

This is a useful test: given a supplied principal carrying `ROLE_USER`, the application grants access to the protected resource. However, the `200 OK` result **does not prove** that `learner`'s password was checked, that a JWT was decoded and signature-verified, that OAuth2/OIDC login called an Identity Provider, or that a session cookie went through real authentication.

In the `SPRING_SECURITY_TESTING` module, learners must distinguish **testing authorization with a mocked identity** from **testing the mechanism that constructs an identity from a real HTTP request**. Both are necessary, but they answer different questions.

After this lesson, you will:

1. Understand `SecurityContext` in Reactive and how `ReactiveSecurityContextHolder` carries authentication via Reactor Context.
2. Properly use `mockUser()`, `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`, and `@WithMockUser` to test policies.
3. Identify which authentication paths are bypassed when using mocked identities.
4. Write tests confirming that wrong passwords or invalid Bearer tokens are rejected by real authentication mechanisms.
5. Choose `WebTestClient` bound to a mock application context or bound to a real HTTP server depending on the target scope.
6. Read `401`, `403`, and `200` accurately and avoid confusing CSRF errors with authentication errors.

## 2. The Reactive Identity Model

In Spring MVC/Servlet, `SecurityContextHolder` typically binds the context to the thread handling the request. WebFlux can switch execution across multiple threads within a single Reactive flow, so it cannot rely on a single `ThreadLocal` to represent identity throughout a request.

Spring Security Reactive provides `ReactiveSecurityContextHolder`, where `SecurityContext` propagates in the **Reactor Context** of the `Mono`/`Flux` chain. When an authorization filter needs to know who is sending the request, it accesses the security context corresponding to the running chain.

~~~mermaid
flowchart TD
    A["HTTP request enters WebFlux"] --> B["SecurityWebFilterChain"]
    B --> C["Authentication web filter or test configurer"]
    C --> D["Reactor Context containing SecurityContext"]
    D --> E["Authentication: principal + authorities"]
    E --> F{"Authorization rules?"}
    F -- "Sufficient permission" --> G["Reactive controller / service"]
    F -- "Insufficient permission" --> H["403 Forbidden"]
    C -- "Cannot authenticate" --> I["401 or redirect depending on entry point"]
~~~

| Component | Role |
| --- | --- |
| `Authentication` | Object representing principal, credentials, and authorities |
| `SecurityContext` | Holds the authentication for the security context |
| `ReactiveSecurityContextHolder` | Accesses security context in Reactor Context |
| `SecurityWebFilterChain` | Web filters responsible for authentication, CSRF, authorization, and exception handling |
| `ReactiveAuthenticationManager` | Validates credentials/tokens and returns authentication or an error |
| `ServerSecurityContextRepository` | Saves/loads security context when using sessions or a matching storage strategy |
| `SecurityMockServerConfigurers` | Creates mocked identities/contexts to test branches where authentication already exists |

**Key point to remember:** `Authentication.isAuthenticated() == true` can be supplied by a test itself, not necessarily verified successfully by a `ReactiveAuthenticationManager`. Conversely, an anonymous user does not always correspond to a `null` `Authentication`: Spring Security may represent an unauthenticated user with anonymous authentication.

## 3. Two Paths to Identity Creation: Mocked vs. Real Authentication

### 3.1. The Mocked Path

With `client.mutateWith(mockUser("learner"))`, Spring Security Test installs a principal treated as logged in for the simulated request. Web filters/authorization rules can still execute, yet the request **does not need to send a real username/password** and does not go through HTTP Basic or form login verification to create that principal.

`mockJwt()` creates a mocked JWT authentication with claims/authorities to test application logic. `mockOAuth2Login()` and `mockOidcLogin()` create mocked post-login OAuth2/OIDC users. They do not invoke a decoder or Identity Provider merely by being used.

### 3.2. The Real Authentication Path

With `WebTestClient.bindToServer()` sending:

~~~http
GET /api/private HTTP/1.1
Authorization: Basic <base64-of-real-test-credentials>
~~~

The application receives the HTTP request, runs security web filters, invokes the authentication manager and user-details service (or configured real authentication mechanism), and only then grants access if credentials are valid. With Bearer JWT, the request must traverse the bearer authentication filter and configured `ReactiveJwtDecoder`; with OAuth2/OIDC login, redirect/callback/token validation protocols must be tested separately.

| Testing Task | Mocked Principal via `mockUser()` | Real Client Sending HTTP Credentials |
| --- | --- | --- |
| Can test role/authority? | Yes | Yes, after authentication |
| Test resource returns `200`/`403`? | Yes | Yes |
| Test whether password is correct? | **No** | Yes, if real authentication manager runs |
| Test whether Bearer JWT signature is valid? | No | Yes, if real decoder/validator is used |
| Test expired token? | No | Yes, if token runs through real timestamp validator |
| Test OAuth2/OIDC authorization-code exchange? | No | Requires flow integration test with test IdP/authorization server |
| Test TCP, HTTP cookies/headers across server? | No with mock bind | Yes with `bindToServer()` |

**Do not equate "security filter chain was invoked" with "authentication provider verified real credentials".** A request carrying a mocked authentication can be allowed through even while password or JWT verification is misconfigured.

## 4. Sample WebFlux App Used Throughout

Create a Reactive API with four endpoints:

| Endpoint | Policy | Outcome to Observe |
| --- | --- | --- |
| `GET /api/public` | `permitAll()` | Guest gets `200` |
| `GET /api/private` | `authenticated()` | Guest gets `401` with HTTP Basic; authenticated user gets `200` |
| `GET /api/admin` | `hasRole("ADMIN")` | USER gets `403`; ADMIN gets `200` |
| `POST /api/notes` | Authenticated user, CSRF enabled | Missing CSRF `403`; valid CSRF and auth `200` |

Illustrative Gradle dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

The controller returns part of the identifying data so tests can observe it:

~~~java
import java.security.Principal;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class IdentityDemoController {
    @GetMapping("/api/public")
    Mono<String> publicEndpoint() {
        return Mono.just("public");
    }

    @GetMapping("/api/private")
    Mono<Map<String, String>> privateEndpoint(Mono<Principal> principal) {
        return principal.map(value -> Map.of("user", value.getName()));
    }

    @GetMapping("/api/admin")
    Mono<String> adminEndpoint() {
        return Mono.just("admin");
    }

    @PostMapping("/api/notes")
    Mono<String> createNote() {
        return Mono.just("created");
    }
}
~~~

Simple security configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class IdentityDemoSecurity {
    @Bean
    SecurityWebFilterChain filterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                    .pathMatchers("/api/public").permitAll()
                    .pathMatchers(HttpMethod.GET, "/api/admin").hasRole("ADMIN")
                    .pathMatchers("/api/private", "/api/notes").authenticated()
                    .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    MapReactiveUserDetailsService users() {
        UserDetails learner = User.withUsername("learner")
                .password("{noop}correct-password")
                .roles("USER")
                .build();
        UserDetails admin = User.withUsername("admin")
                .password("{noop}admin-password")
                .roles("ADMIN")
                .build();
        return new MapReactiveUserDetailsService(learner, admin);
    }
}
~~~

The `{noop}` passwords here are strictly for learning fixtures, never for real environments. HTTP Basic is the illustrative authentication mechanism to distinguish mocked principals from checked credentials. In production, use a secure password encoder and user store matching system requirements.

The security chain keeps default CSRF. Any POST test must account for CSRF alongside authentication and authorities.

## 5. Building WebTestClient Properly for WebFlux Mocks

To use `SecurityMockServerConfigurers` for Reactive, bind the client to `ApplicationContext` and apply `springSecurity()` explicitly:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveIdentityMockTests {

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
    void anonymousCannotAccessPrivateEndpoint() {
        client.get()
              .uri("/api/private")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void mockUserCanAccessPrivateEndpoint() {
        client.mutateWith(mockUser("learner").roles("USER"))
              .get()
              .uri("/api/private")
              .exchange()
              .expectStatus().isOk()
              .expectBody()
              .jsonPath("$.user").isEqualTo("learner");
    }

    @Test
    void mockUserWithoutAdminRoleIsForbidden() {
        client.mutateWith(mockUser("learner").roles("USER"))
              .get()
              .uri("/api/admin")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void mockAdminIsAllowed() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
              .get()
              .uri("/api/admin")
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void postWithoutCsrfIsForbiddenEvenWithMockUser() {
        client.mutateWith(mockUser("learner").roles("USER"))
              .post()
              .uri("/api/notes")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void csrfPlusMockUserAllowsPost() {
        client.mutateWith(mockUser("learner").roles("USER"))
              .mutateWith(csrf())
              .post()
              .uri("/api/notes")
              .exchange()
              .expectStatus().isOk();
    }
}
~~~

Note two components:

- `apply(springSecurity())` attaches Spring Security Test support to the mock client; from there `mutateWith(mockUser(...))` and `mutateWith(csrf())` are processed in requests.
- `@SpringBootTest(webEnvironment = MOCK)` uses the application's real WebFlux application context, yet `WebTestClient.bindToApplicationContext(...)` does not send HTTP packets over a socket.

The test results confirm **policies for mocked principals** and how the CSRF filter works in the mock server. They do not prove the user database was queried, passwords were checked, or a bearer token was decoded.

### 5.1. `@WithMockUser` and Annotation Scope

`@WithMockUser` can also set a mocked principal for Spring Security tests. In a WebFlux environment, tests must integrate Spring Security Test execution listeners and reactive context properly. Example:

~~~java
@Test
@WithMockUser(username = "learner", roles = "USER")
void principalFromAnnotationIsAllowed() {
    client.get()
          .uri("/api/private")
          .exchange()
          .expectStatus().isOk();
}
~~~

This snippet assumes the mock WebFlux client has `springSecurity()` applied as above and `@WithMockUser` is activated by Spring Test. Using `@WithMockUser` does not mean `learner`'s password was verified. If requests within the same test need different roles, `mutateWith(mockUser(...))` is usually clearer.

Specifically, with `WebTestClient.bindToServer()` sending HTTP over a network port, `@WithMockUser` in the test thread **does not automatically cross the socket** to become the server's principal. Send real credentials/tokens/cookies over HTTP.

## 6. Control Experiment: Mock USER Accepted While Wrong Password Is Rejected

This is the fastest way to grasp the limits of mocking:

| Same Endpoint | Identity Setup | Expected |
| --- | --- | --- |
| `GET /api/private` | `mutateWith(mockUser("learner"))` | `200` |
| `GET /api/private` | No credentials | `401` |
| `GET /api/private` | HTTP Basic, wrong password | `401` |
| `GET /api/private` | HTTP Basic, right password | `200` |

Test against a **real HTTP port**:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReactiveIdentityRealHttpTests {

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
    void wrongPasswordIsRejectedByRealAuthentication() {
        http.get()
            .uri("/api/private")
            .headers(headers -> headers.setBasicAuth(
                    "learner", "wrong-password"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void correctPasswordAuthenticatesRealRequest() {
        http.get()
            .uri("/api/private")
            .headers(headers -> headers.setBasicAuth(
                    "learner", "correct-password"))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.user").isEqualTo("learner");
    }

    @Test
    void noCredentialsIsUnauthorized() {
        http.get()
            .uri("/api/private")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void validUserStillCannotEnterAdminEndpoint() {
        http.get()
            .uri("/api/admin")
            .headers(headers -> headers.setBasicAuth(
                    "learner", "correct-password"))
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

Comparing the two test groups:

- `mockUser("learner")` sets an already-authenticated identity on the request. It evaluates whether the application **allows a principal granted USER** to access the right endpoint.
- Wrong-password and right-password HTTP Basic requests traverse real web filters and the authentication manager. They evaluate whether the system **rejects invalid credentials and grants authentication for valid credentials**.
- The real user lacking `ADMIN` returning `403` evaluates authorization **after authentication**.

A green mock USER test can remain green even when the password encoder, user-details service, or real authentication manager is misconfigured. Only testing the real identity-creation path catches that class of bugs.

**Limitation of the HTTP Basic example:** because these are username/password checks in a test context, they do not prove production networks, proxies, TLS, or production identity stores work; confirming those components requires the corresponding integration environment.

## 7. Why Is `ReactiveSecurityContextHolder` Not `SecurityContextHolder`?

A Reactive method can read the current user regardless of which thread handles the request:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);
}
~~~

To unit test logic using Reactor Context, intentionally attach authentication to the publisher:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

@Test
void userIdentityFlowsThroughReactorContext() {
    Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                "learner",
                "N/A",
                List.of(new SimpleGrantedAuthority("ROLE_USER")));

    StepVerifier.create(currentUsername()
                .contextWrite(
                    ReactiveSecurityContextHolder
                        .withAuthentication(authentication)))
            .expectNext("learner")
            .verifyComplete();
}
~~~

This test is useful for checking **context propagation** through a Reactive chain. It does not run HTTP filters or password validation: authentication is constructed directly in the test using the three-argument `UsernamePasswordAuthenticationToken` constructor.

Never replace this by reading `SecurityContextHolder.getContext().getAuthentication()` from the JUnit thread after `client.exchange()` finishes and concluding who the Reactive request's user was. Reactor Context lives on the **subscriber chain**, not necessarily in JUnit's thread local.

### 7.1. Context Propagation Across Asynchronous Operations

`Mono.deferContextual(...)` and `ReactiveSecurityContextHolder.getContext()` allow retrieving data from Reactor Context when subscription occurs. If code manually opens a separate subscribe, switches to `CompletableFuture`, uses manual thread pools, or loses context when integrating a library lacking propagation support, security data may disappear where needed.

A simple test calling a method with a mocked principal does not prove every asynchronous boundary preserves the security context. When an application switches schedulers, calls external services, or uses custom publishers, add tests crossing that exact boundary to check the right principal and ensure no principal leaks across requests.

## 8. Mocked JWT Does Not Prove Signature, Expiration, or Decoder Execution

In WebFlux, Spring Security Test supports `mockJwt()`:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt().jwt(jwt -> jwt
            .subject("learner")
            .claim("scope", "reports.read")))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();
~~~

This is a **mocked** JWT principal with test-chosen claims, equivalent to mocking an already-existing authentication. It does not send a JWS to `ReactiveJwtDecoder` for verification.

In a dedicated WebFlux resource server test, configuration must use `oauth2ResourceServer(...).jwt(...)`, and the application context needs a `ReactiveJwtDecoder` (real or appropriate test bean). Setting expired claims on `mockJwt()` still does not mean `JwtTimestampValidator` ran:

~~~java
import java.time.Instant;

Instant now = Instant.now();

client.mutateWith(mockJwt().jwt(jwt -> jwt
            .subject("learner")
            .issuedAt(now.minusSeconds(3600))
            .expiresAt(now.minusSeconds(300))
            .claim("scope", "reports.read")))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();
~~~

Both `iat` and `exp` are placed in valid order yet both lie in the past; this is an **example showing the mock test bypasses the validator**, not a real proven vulnerability.

To confirm the system rejects invalid-signature or expired JWTs:

1. Configure a WebFlux resource server with a real `ReactiveJwtDecoder`, trusted key set, and validators (`exp`, `nbf`, `iss`, audience if required by the system).
2. Generate real signed JWS tokens for tests, including at least one valid token, one signed with an unknown key, and one expired well past clock skew.
3. Send `Authorization: Bearer <signed-jws>` via `WebTestClient`, **without attaching `mockJwt()`** on that request.
4. Verify the valid token gets `200`, the bad-signature/expired token gets `401`, and a valid token lacking permission gets `403` if policy requires scopes/roles.
5. If real HTTP testing is needed, use `bindToServer()`; if the goal is only filters/decoder in the application context, sending a real Bearer header through the mock WebFlux client with a real decoder also works.

| Test | JWT Signature | `exp`/`nbf` | Policy |
| --- | --- | --- | --- |
| `mockJwt()` with matching scope | Not checked | Not checked | Can be checked |
| `mockJwt()` with expired `exp` | Not checked | Not checked | May still return `200` |
| Real Bearer JWS + real decoder | Checked against configured keys | Checked against configured validators | Checked after successful authentication |
| Bearer JWS signed with unknown key | Decoder rejects | May not even reach claim validation | Usually `401` |
| Bearer JWS valid signature, missing scope | Accepts token | Accepts token | Usually `403` |

Do not use `@MockBean ReactiveJwtDecoder`/Mockito returning a canned `Jwt` and conclude signatures were verified: a mock decoder can skip the exact part needing proof.

## 9. Mocked OAuth2 Login and OIDC Login: Same Protocol Limitations

Spring Security Test Reactive also provides:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

// Simulates an OAuth2 logged-in user.
client.mutateWith(mockOAuth2Login())
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();

// Simulates an OIDC logged-in user.
client.mutateWith(mockOidcLogin())
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();
~~~

These helpers are useful when controllers/services need `OAuth2User`, `OidcUser`, or post-login principal authorities and claims. Tests can set `sub`, `email`, authorities, or the corresponding client registration to test mapping, yet they do not perform:

- Redirecting the user to the authorization endpoint.
- Saving and comparing the `state` parameter on callback.
- Exchanging an authorization code for tokens via the token endpoint.
- Checking PKCE `code_verifier`/`code_challenge`.
- Verifying the OIDC ID token's signature, `iss`, `aud`, `exp`, and `nonce`.
- Real session storage, token refresh, or logout with the Identity Provider.

A `mockOidcLogin()` test returning `200` only proves the application accepts **the test-created OIDC principal**. If the requirement is "real OIDC login must reject an ID token with the wrong issuer or nonce", write an integration test with a test authorization server/IdP exercising real callbacks and validators.

`mockOAuth2Client(...)` typically concerns an authorized client/token pre-supplied to `WebClient`. It does not prove `ReactiveOAuth2AuthorizedClientManager` actually sent a POST to the token endpoint. To prove token exchange, observe the real client's HTTP request, grant parameters, client authentication, and response or error from a simulated token endpoint.

## 10. Session, Logout, and CSRF: What a Single Mock Request Does Not Prove

With form login or session-based authentication, a `mockUser()` test does not automatically create a session that went through a real login. Thus a test:

~~~java
client.mutateWith(mockUser("learner"))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();
~~~

does not confirm a `SESSION` cookie was created, the session was saved in a repository, or logout invalidates that session.

To test the session lifecycle:

1. Send a real login over HTTP or mock WebFlux filters with valid credentials and CSRF token.
2. Retain the session cookie returned by the server.
3. Use that cookie to call a protected endpoint, confirming access works.
4. Send logout with the same session and valid CSRF per configuration.
5. Reuse the old cookie/session to attempt accessing the protected endpoint, which must be rejected per the logout contract; inspect the session store if required.

When CSRF is enabled, a `POST` missing CSRF usually receives `403` **even when the user was mocked as authenticated**. This verifies CSRF, not failed authentication. Write distinguishing tests: mock user + missing CSRF (`403`), mock user + `csrf()` (`200`), no user yet valid CSRF on an endpoint requiring authentication (usually `401` or redirect depending on entry point).

Do not assume every form login returns `401`; apps using `LoginUrlAuthenticationEntryPoint` normally return a `302` redirect to the login page. `403` can also appear when a principal is authenticated but lacks sufficient roles.

## 11. Choosing the Testing Style Based on What Needs Proof

| Question | Appropriate Tool | Required Evidence |
| --- | --- | --- |
| Can `ROLE_USER` read private resources? | Mock WebFlux + `mockUser()` | `200` for USER and `401`/`403` in control cases |
| Is `ROLE_USER` blocked at `/api/admin`? | Mock WebFlux + `mockUser("learner").roles("USER")` | `403`; ADMIN gets `200` |
| Is a wrong password rejected? | `WebTestClient` sending real HTTP Basic/form credentials | Wrong password `401`/login failure; right password succeeds |
| Are passwords hashed and compared properly? | Authentication manager integration test with real user store/encoder | Valid/invalid cases, no mocked principal |
| Are bad-signature/expired JWTs rejected? | Real Bearer JWS and real `ReactiveJwtDecoder` | Valid token `200`, invalid token `401` |
| Are claims/scopes mapped to permissions properly? | Converter/policy tests and bearer integration | Matching authorities, missing scope `403` |
| Does application code handle OIDC principal properly? | `mockOidcLogin()` | Mocked principal/claims read accurately |
| Are OIDC `nonce`/issuer/signature verified? | Integration test with mock OIDC Provider or controlled environment | Real flow and token validator reject bad tokens |
| Is session invalidated after logout? | Login → cookie → logout → retry access sequence | Old session no longer has access |
| Does Reactor Context leak across requests? | Reactive pipeline and concurrent request tests | Each request receives its own principal |
| Are network stack/proxy/TLS correct? | Real HTTP integration/end-to-end tests in suitable environment | Headers, cookies, TLS, and routing accurate |

An effective testing strategy combines many mock tests for fast permission coverage with a small number of deliberate integration tests for **authentication boundaries that must not be faked**.

## 12. Distinguishing WebTestClient Setup Styles

### 12.1. Mock WebFlux Application Context

~~~java
WebTestClient client = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();
~~~

This is the right environment for `mockUser()`, `mockJwt()`, `csrf()`, and HTTP security tests without opening a port. It can also test real bearer tokens through the filter chain **if you explicitly send the header and use a real decoder**, though it does not test the network boundary.

### 12.2. Full Context with Auto-Configuration

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureWebTestClient
class WebFluxApplicationTests {
    @Autowired
    WebTestClient client;
}
~~~

`@AutoConfigureWebTestClient` injects the test client in appropriate Spring Boot WebFlux tests. For tests using Spring Security mutators, ensure the client is integrated with `springSecurity()` per project test setup; use explicit binding as in section 5 if precise control is needed.

### 12.3. Real HTTP Server

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class WebFluxHttpTests {
    @LocalServerPort
    int port;

    @Test
    void realHttp() {
        WebTestClient http = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();
        http.get().uri("/api/private")
            .exchange().expectStatus().isUnauthorized();
    }
}
~~~

This tests the headers/cookies/statuses observed by a real HTTP client. It applies to Servlet servers too, yet **cannot send a mocked principal over the socket** via `mutateWith(mockUser())`.

If the application uses Spring MVC/Servlet and you want to simulate requests without opening a port, use `MockMvc` with Servlet `spring-security-test` rather than assuming `bindToApplicationContext` creates a WebFlux security context for Servlet.

## 13. Testing Mistakes That Create a False Sense of Security

| Symptom | Misconception | Proper Verification |
| --- | --- | --- |
| `mockUser()` gets `200` | Real user login works | Send valid/invalid credentials through authentication manager |
| `mockJwt()` with past `exp` still gets `200` | Expired JWT accepted in production | Send real Bearer JWS through real decoder/validator |
| `mockOidcLogin()` gets `200` | ID token signature and `nonce` valid | Test real OIDC flow and validator |
| Mock USER gets `403` on POST | USER lacks authority | Add CSRF to request to distinguish |
| Test has `@WithMockUser` yet real server returns `401` | Spring Security lost principal | Test's mocked authentication does not cross HTTP socket |
| Test has only bad-credentials case returning `401` | Valid authentication surely works | Add valid-credentials case returning `200` |
| Disabled WebFilter/SecurityWebFilterChain to simplify tests | Endpoint is protected | Run real filters and test guest access |
| Reading `SecurityContextHolder` after `exchange()` | Read Reactive request identity | Use Reactor Context or handler response |
| Mock decoder always returns valid `Jwt` | Resource server verifies signatures well | Use real decoder with validly and invalidly signed JWS |
| Checking only mock roles in unit tests | No need to test login/logout | Add integration tests for authentication boundaries |
| Sending fake `Authorization: Bearer ...` without enabling resource server | Token was parsed | Verify real `ReactiveJwtDecoder`/filter and `401` case |
| Receiving `403` and claiming guest was blocked | May be authenticated lacking permission or missing CSRF | Design separate control cases for each cause |

## 14. Practice Exercises and Passing Criteria

### Exercise 1: Same Username, Two Different Mechanisms

On API `GET /api/private`, write one `mockUser("learner")` test receiving `200` and one HTTP Basic test with `learner` and a wrong password receiving `401`. Explain why the two results do not contradict each other.

### Exercise 2: Proving the Limits of Mock JWT

Create `mockJwt()` with subject `learner`, claim `scope=reports.read`, and `exp` in the past. With a policy allowing the matching authority, demonstrate the request can return `200` because `ReactiveJwtDecoder` does not run. Then plan real Bearer tests: valid token gets `200` and expired token gets `401`.

### Exercise 3: Preventing Identity Leakage Across Reactor Context

Create two independent publishers, each using `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` with different usernames. Use `StepVerifier` to confirm each publisher returns its own name without borrowing identity from the other. If the app uses a custom scheduler, add a case crossing that scheduler.

### Exercise 4: Distinguishing Missing Permission from Missing CSRF

Test `GET /api/admin` with mock USER and ADMIN, then `POST /api/notes` with the same mock USER with and without `csrf()`. Explain each `403` status based on the filter rejecting the request.

### Exercise 5: Testing Real OAuth2/OIDC

Suppose `mockOidcLogin()` receives `200` from a profile endpoint. List the OIDC login steps that were not executed. Design an integration test sending an authorization code callback with `state`, token endpoint, and an ID token with invalid issuer/nonce to verify the application rejects properly.

**Passing criteria:** when reading a test with a mocked principal, learners can state clearly which components executed, which authentication components were bypassed, and what real tests are needed to verify uncovered constraints.

## 15. Summary

Mocked identities are a tool to **isolate and verify policies after authentication exists**. In WebFlux, they flow through Reactor Context and APIs such as `mockUser()`, `mockJwt()`, `mockOAuth2Login()`, or `mockOidcLogin()`. That does not automatically trigger password verification, JWT signatures, token validation, or the OAuth2/OIDC protocol.

To conclude that real authentication mechanisms are secure, send **credentials/tokens/cookies along the real path** and observe both valid and rejected cases. With Reactive, use `WebTestClient` and `ReactiveSecurityContextHolder` in the right context; with Servlet, apply `MockMvc` and the corresponding matchers.

## 16. Official References

- [Spring Security — Reactive Authentication Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()`, `@WithMockUser`, and Reactive authentication tests.
- [Spring Security — Reactive Web Test Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` and `springSecurity()`.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`.
- [Spring Security — Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `csrf()` and testing stateful HTTP methods.
- [Spring Security — Security Context in WebFlux](https://docs.spring.io/spring-security/reference/reactive/authentication/architecture.html): security context and Reactive authentication mechanisms.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): `bindToApplicationContext`, `bindToServer`, and binding styles.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest` and web environments.
