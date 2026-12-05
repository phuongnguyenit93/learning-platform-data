# `@SpringBootTest` Combined with `WebTestClient` by Target Scope

## 1. Goal: Choosing the Right HTTP Security Testing Scope

In Spring Security, the same check—"an unauthenticated user cannot access the API"—can run at several levels:

- **A single controller and part of the WebFlux configuration**: run a slice test for fast feedback.
- **The full Reactive application without opening an HTTP port**: use `@SpringBootTest` with `WebTestClient` bound to `ApplicationContext`.
- **The full application over real HTTP**: use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and `WebTestClient` connected via the running port URL.
- **A Servlet/Spring MVC application**: use `MockMvc` for mock HTTP, or `WebTestClient.bindToServer()` if you want to test through a real Servlet server.

Deliberately choosing scope is critical in the `SPRING_SECURITY_TESTING` module. Learners need to verify authentication, authorization, and HTTP protection with Spring Security Test across both Servlet and Reactive, with `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC, and allowed or denied requests.

For example, a request receiving `200 OK` via `mockUser()` proves the application handles a mock principal as expected. It **does not** prove a browser or external HTTP client verified a real password, JWT signature, or OAuth2 login. Conversely, a request passing through a real HTTP port can test cookies, headers, and entry points from the client perspective, at the cost of server startup time.

**After this lesson**, you will know how to choose between `@WebFluxTest`, `@SpringBootTest` in mock mode, and `@SpringBootTest` with a real port, and how to write `401`, `403`, `200`, and CSRF assertions in the right context.

## 2. Decision Matrix by Goal

| Goal | Recommended Setup | Request Path | What Can Be Verified |
| --- | --- | --- | --- |
| A WebFlux controller and a few related beans | `@WebFluxTest(YourController.class)`, import required security config | Mock WebFlux | Routing, binding, controller handling, and security filters present in the test context |
| Full WebFlux app, without opening an HTTP port | `@SpringBootTest(webEnvironment = MOCK)` + `@AutoConfigureWebTestClient` | Binds WebTestClient to the WebFlux application context | Integration of all beans, WebFlux handlers, and web filters in server simulation |
| Ensure mock client supports `mockUser()`, `csrf()` | `@SpringBootTest(MOCK)` + `bindToApplicationContext(context).apply(springSecurity())` | Mock WebFlux with Spring Security Test | Mock SecurityContext and request post-processors in the request lifecycle |
| WebFlux over real socket, testing headers/cookies | `@SpringBootTest(RANDOM_PORT)` + `bindToServer()` | Real TCP/HTTP | Embedded server, filters, codecs, HTTP status, headers, and sessions |
| Spring MVC/Servlet, needing mock HTTP | `@SpringBootTest` + `@AutoConfigureMockMvc` | MockMvc through Servlet filter chain | Form login, security filters, servlet session, CSRF, authorization |
| Spring MVC/Servlet, wanting `WebTestClient` API | `@SpringBootTest(RANDOM_PORT)` + `WebTestClient.bindToServer()` | Real TCP/HTTP | HTTP behavior of the Servlet server; no reactive mock server |
| Testing only a business method | Plain JUnit/Mockito | Not over HTTP | Method behavior; does not prove HTTP security |

`@SpringBootTest` loads the full application context, whereas `@WebFluxTest` loads only a WebFlux slice. A slice test may need `@Import` for security config and mocks for out-of-slice dependencies. If security config is omitted from the slice, test results do not represent the policy the real application uses.

**Core distinction:** `WebTestClient` is a **test client API**; it does not imply the application is Reactive by default. When bound to a WebFlux `ApplicationContext`, it uses no sockets. When bound via `bindToServer()`, it sends real HTTP and can test both WebFlux and Servlet servers.

## 3. Test Structure and Required Dependencies

For WebFlux examples, a basic Gradle configuration:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

The libraries needed for WebTestClient and standard test annotations are provided by the test starter via appropriate dependencies. When writing security tests with `mockUser()`, `mockJwt()`, or `csrf()`, `spring-security-test` must be on the test classpath.

In **Spring Boot 3.x**, `@AutoConfigureWebTestClient` resides in `org.springframework.boot.test.autoconfigure.web.reactive`, and `@LocalServerPort` resides in `org.springframework.boot.test.web.server`. Import paths may differ in newer Spring Boot lines; rely on the version and auto-imports from your project's actual dependencies.

Do not include both `spring-boot-starter-web` and `spring-boot-starter-webflux` in an application and assume it is Reactive. When both are present, Spring Boot typically prefers **Servlet MVC** unless another application type is configured. In that case, `@AutoConfigureWebTestClient` for WebFlux simulation does not automatically turn a Servlet application into WebFlux.

### 3.1. A Small WebFlux API Example

Suppose we have four endpoints:

| Method/Path | Policy | Expected Result |
| --- | --- | --- |
| `GET /api/public` | `permitAll()` | `200` for anonymous users |
| `GET /api/private` | `authenticated()` | `401` when unauthenticated; `200` when authenticated |
| `GET /api/admin` | Role `ADMIN` | `403` for `USER`; `200` for `ADMIN` |
| `POST /api/notes` | Authenticated; CSRF enabled by default | `403` if CSRF missing; succeeds with valid authentication/CSRF |

WebFlux controller:

~~~java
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
    Mono<String> privateInfo() {
        return Mono.just("private");
    }

    @GetMapping("/api/admin")
    Mono<String> adminInfo() {
        return Mono.just("admin");
    }

    @PostMapping("/api/notes")
    Mono<String> createNote() {
        return Mono.just("created");
    }
}
~~~

Spring Security configuration for WebFlux:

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
class DemoSecurity {
    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/api/public").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/admin")
                    .hasRole("ADMIN")
                .anyExchange().authenticated())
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

The `{noop}` passwords in the example are only for mock test accounts. Real applications require an appropriate password encoder and secure secret management. With `httpBasic`, requests without credentials to an authenticated endpoint typically receive `401 Unauthorized`; principals with insufficient permissions receive `403 Forbidden`.

CSRF remains enabled by default. Do not disable CSRF just to make `POST` tests turn green; decide the CSRF policy based on the authentication architecture and write matching tests.

## 4. `@SpringBootTest(MOCK)` + `@AutoConfigureWebTestClient` for WebFlux

This is the choice when you want to load the full application and run simulated HTTP tests without starting a network port:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureWebTestClient
class ReactiveFullContextMockTests {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void publicEndpointAllowsAnonymousClient() {
        webTestClient.get()
                .uri("/api/public")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("public");
    }

    @Test
    void privateEndpointRejectsAnonymousClient() {
        webTestClient.get()
                .uri("/api/private")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
~~~

**Part-by-part explanation:**

1. `@SpringBootTest(webEnvironment = MOCK)` loads the full Spring application context and uses a mock web environment. With WebFlux, no real HTTP port is allocated for the test.
2. `@AutoConfigureWebTestClient` instructs Spring Boot to configure a `WebTestClient` so the test can inject it.
3. `.exchange()` executes a request through the bound path and returns the assertions object.
4. `.expectStatus().isUnauthorized()` checks the output of the security entry point; it does not itself check passwords, JWTs, or OAuth2 tokens.
5. `.expectBody(String.class).isEqualTo(...)` verifies the payload as part of the HTTP contract.

This example is suitable for testing filter configuration, routing, controllers, and general serialization in a WebFlux application. However, everything stays inside the test process: it does not test TCP ports, proxies, or TLS.

**Precondition:** `@AutoConfigureWebTestClient` operates in a WebFlux context and requires the necessary WebFlux test dependencies. If the application is Spring MVC/Servlet, use `MockMvc` for mock mode or `WebTestClient` bound to a real server per section 8.

## 5. When `mockUser()` and `csrf()` Are Needed: Explicitly Apply `springSecurity()`

For security tests with mock principals, you can build the client directly from `ApplicationContext` and apply Spring Security test configuration. This makes the integration of the filter chain and mutators explicit:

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

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveSecurityMockTests {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void bindSecurityAwareClient() {
        client = WebTestClient
                .bindToApplicationContext(applicationContext)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void readerCanAccessPrivateEndpoint() {
        client.mutateWith(mockUser("reader").roles("USER"))
              .get()
              .uri("/api/private")
              .exchange()
              .expectStatus().isOk()
              .expectBody(String.class).isEqualTo("private");
    }

    @Test
    void readerCannotAccessAdminEndpoint() {
        client.mutateWith(mockUser("reader").roles("USER"))
              .get()
              .uri("/api/admin")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void adminCanAccessAdminEndpoint() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
              .get()
              .uri("/api/admin")
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void missingCsrfIsRejectedForPost() {
        client.mutateWith(mockUser("reader").roles("USER"))
              .post()
              .uri("/api/notes")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void csrfAllowsAuthenticatedPost() {
        client.mutateWith(mockUser("reader").roles("USER"))
              .mutateWith(csrf())
              .post()
              .uri("/api/notes")
              .exchange()
              .expectStatus().isOk()
              .expectBody(String.class).isEqualTo("created");
    }
}
~~~

`mockUser("reader").roles("USER")` injects a test principal into the request. This allows verifying authorization of `SecurityWebFilterChain` without going through HTTP Basic or an external Identity Provider. `csrf()` adds appropriate CSRF data for the simulated request. This is a **test of application security configuration**, not a test that a user entered a real password.

### 5.1. How to Interpret Results

| Test Case | Principal | CSRF | Expected | Valid Conclusion |
| --- | --- | --- | --- | --- |
| `GET /api/private` | Anonymous | Not applicable | `401` | Entry point protects endpoint |
| `GET /api/private` | Mock USER | Not applicable | `200` | Policy allows authenticated users |
| `GET /api/admin` | Mock USER | Not applicable | `403` | Lacks ADMIN permission |
| `GET /api/admin` | Mock ADMIN | Not applicable | `200` | Policy allows ADMIN role |
| `POST /api/notes` | Mock USER | Missing | `403` | CSRF filter blocks write operation |
| `POST /api/notes` | Mock USER | Present | `200` | Request satisfies authentication and CSRF policy in demo |

**Be careful:** if an unauthenticated request calls `POST` without CSRF, it can be rejected with `403` by the CSRF filter before reaching the authentication requirement. To accurately verify login policy, use `GET` or supply valid CSRF before evaluating authorization results.

### 5.2. Using `@WithMockUser` in WebFlux

Spring Security Test supports `@WithMockUser` to establish a mock authentication in the test context. With WebFlux, test execution listeners and the reactive security context mechanism must be properly integrated. That is why the example above uses `mutateWith(mockUser(...))` per request: the context supplied by the test is visible right at the specific request, avoiding confusion with an HTTP client sending requests to an out-of-process server.

If a test contains multiple requests using different users, per-request mutators also make cases easier to read. Do not use `@WithMockUser` or `mockUser()` to conclude that HTTP Basic checked a password or a JWT was decoded.

### 5.3. Reactor Context vs. Servlet ThreadLocal

WebFlux uses `ReactiveSecurityContextHolder`, carrying `SecurityContext` via Reactor Context. Servlet typically accesses `SecurityContextHolder` with a ThreadLocal strategy during request processing. In a Reactive application, do not read `SecurityContextHolder.getContext()` on the test thread after `exchange()` and assume it represents the completed WebFlux request.

If you need to inspect the principal inside a reactive handler or service, use `ReactiveSecurityContextHolder.getContext()` inside the reactive chain or inject `Mono<Principal>`/`Authentication` appropriately. For HTTP tests, prefer asserting observable status and response; for method security, add dedicated service tests.

## 6. `@WebFluxTest`: When Testing Only a Slice

A full-context `@SpringBootTest` can incur unnecessary startup overhead if the goal is only mappings, validation, controller errors, or a WebFlux rule. In that case:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(controllers = DemoApi.class)
@Import(DemoSecurity.class)
class DemoApiSliceTests {

    @Autowired
    WebTestClient client;

    @Test
    void publicEndpointWorksInSlice() {
        client.get()
              .uri("/api/public")
              .exchange()
              .expectStatus().isOk();
    }
}
~~~

`@Import(DemoSecurity.class)` ensures the test carries the intended security configuration. Depending on how security and auto-configuration are declared, some security beans may already be loaded by the slice test; imports should be chosen per the actual project to avoid duplicate beans. If the controller depends on services, provide mock beans/test fixtures matching your Spring Boot version.

A slice test does not automatically prove that **omitted** filters or beans work correctly across the entire application. Therefore, when security relies on multiple security chains, custom authentication managers, OIDC, or custom filters, have at least one `@SpringBootTest` covering the critical path.

### 6.1. Do Not Use Context Breadth as the Sole Metric

Full context is not necessarily the right test if you disable security filters, mock every authentication provider, or pre-populate a principal on all requests. Conversely, a well-configured slice test can catch very useful authorization bugs. What matters is that **the set of components actually executed** matches the goal.

## 7. `@SpringBootTest(RANDOM_PORT)`: Real HTTP Testing

When the goal includes the embedded server, routing over sockets, headers, cookies, login redirects, or how external clients receive responses, run the real application on an automatically chosen port:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReactiveRealHttpTests {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void buildHttpClient() {
        http = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();
    }

    @Test
    void anonymousClientGets401() {
        http.get()
            .uri("/api/private")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void realBasicCredentialsAreChecked() {
        http.get()
            .uri("/api/private")
            .headers(h -> h.setBasicAuth(
                    "reader", "reader-password"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("private");
    }

    @Test
    void validUserWithoutAdminRoleGets403() {
        http.get()
            .uri("/api/admin")
            .headers(h -> h.setBasicAuth(
                    "reader", "reader-password"))
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

Here `bindToServer()` creates a client sending real HTTP, with no mechanism to automatically attach `Authentication` from `mockUser()`. The test exercises HTTP Basic via `Authorization: Basic ...`, so if the password is wrong, the authentication manager must reject it. This provides stronger evidence than a `mutateWith(mockUser())` case when the goal is verifying HTTP Basic.

### 7.1. Notes on Client and Server Context

With `RANDOM_PORT`, the application runs on an embedded server inside the test process but over a real HTTP connection. `@WithMockUser` is a facility for setting a test security context in the test process; it does not automatically transmit a principal over the network in external HTTP requests. Mock-server `mockUser()`, `mockJwt()`, and `csrf()` also do not replace real headers/cookies when using `bindToServer()`.

When testing form login over real HTTP, send form data and the CSRF token the way a browser does, preserve the session cookie across requests, and verify the redirect or access denied response. When testing Bearer JWT, send a validly signed token in the header and configure a real decoder/validator; mock JWT does not prove signatures were verified.

### 7.2. Do Not Force Every Unauthenticated Request to Return 401

The demo above enables HTTP Basic, so the default result for `GET /api/private` without credentials is `401`. If an application enables form login and uses `LoginUrlAuthenticationEntryPoint`, the request may receive `302` to the login page. If the user is authenticated but lacks an authority, the result may be `403`. Missing CSRF on POST also typically yields `403`.

Base your assertions on the **actual security filter chain and entry point**. A single status code alone does not prove authentication/authorization works across every configuration.

## 8. Using `WebTestClient` with Servlet/Spring MVC Applications

`WebTestClient` can test a Servlet application **through a real HTTP server**, because it is an HTTP client. Example:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ServletWithWebTestClientTests {

    @LocalServerPort
    int port;

    @Test
    void protectedServletEndpointRejectsAnonymous() {
        WebTestClient http = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();

        http.get()
            .uri("/api/private")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

The example assumes the Spring MVC application configures `/api/private`, a `SecurityFilterChain`, and an authentication entry point returning `401`. The test dependencies for `WebTestClient` and the `WebFlux` test client components must match your Spring Boot version; using the same client API does not mean the server is running WebFlux.

If you want to test **Servlet without opening a port**, use:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ServletMockSecurityTests {
    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousIsRejected() throws Exception {
        mockMvc.perform(get("/api/private"))
               .andExpect(status().isUnauthorized());
    }
}
~~~

In the MockMvc example, statically import `MockMvcRequestBuilders.get` and `MockMvcResultMatchers.status`. Spring Framework also provides the `MockMvcWebTestClient` adapter allowing the WebTestClient API on top of a MockMvc backend, though it is a **MockMvc adapter**, neither a WebFlux application context nor a real HTTP port. Choose `MockMvc` when testing Servlet-specific matchers such as `SecurityMockMvcResultMatchers.authenticated()` or HTTP sessions.

## 9. Mock JWT/OAuth2/OIDC in WebTestClient: Limitations to State Explicitly

In mock WebFlux tests with `springSecurity()` applied, Spring Security Test provides these mutators:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

// Simulate a JWT principal with scope "reports.read".
client.mutateWith(mockJwt().jwt(jwt -> jwt
            .subject("reader")
            .claim("scope", "reports.read")))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk();
~~~

The example above is only valid when the application context under test has a policy compatible with the mock JWT principal. It **does not test `ReactiveJwtDecoder`**, JWS signatures, issuers, or token expiration. Similarly, `mockOidcLogin()` creates a mock OIDC principal to test post-login logic; it does not execute the authorization-code flow or verify a real ID token.

| Goal | Mock WebFlux | Real HTTP |
| --- | --- | --- |
| Test policy with roles | `mockUser(...)` | Send valid credentials/token/cookie |
| Test policy with JWT claims | `mockJwt(...)` | Send Bearer token via HTTP header |
| Test OAuth2/OIDC principal | `mockOAuth2Login(...)` / `mockOidcLogin(...)` | Run integrated login flow or use a test IdP |
| Test CSRF policy | `csrf()` mutator | Retrieve and send CSRF token/cookie like a real client |
| Test JWT signature/expiration | Only when sending real Bearer through a decoder in the test context | Send real Bearer through decoder |
| Test HTTP Basic password | Do not use `mockUser()` to infer this | Send `Authorization: Basic ...` and check status |

These techniques complement one another. Use mocks to quickly test many permission combinations; use real HTTP when the goal directly involves network-boundary behavior or the contract with external callers.

## 10. Configuration, Timeouts, and Reproducibility

### 10.1. Use dynamic ports

`RANDOM_PORT` helps parallel tests avoid competing for a fixed port. Do not hardcode `localhost:8080` and hope a server happens to be running. `@LocalServerPort` retrieves the exact port used by the test application.

### 10.2. Use an explicit base URL

For real clients, configuring `baseUrl("http://localhost:" + port)` prevents `.uri("/...")` requests from hitting the wrong host. With mock binding, requests are dispatched within the application context, requiring no network base URL.

### 10.3. Timeouts must not mask authentication failures

`WebTestClient` can configure response wait times, for example:

~~~java
WebTestClient http = WebTestClient.bindToServer()
        .baseUrl("http://localhost:" + port)
        .responseTimeout(Duration.ofSeconds(5))
        .build();
~~~

Import `java.time.Duration`. For long response streams or SSE, test timeouts and body consumption properly; do not raise timeouts indefinitely to hide a hanging endpoint. When testing security, prioritize verifying that a clear status was returned rather than merely whether the request finished.

### 10.4. Avoid unintentional session or state sharing

When testing multiple authentication paths, make sure cookies, security contexts, and token fixtures do not leak across test cases. A reused `WebTestClient` does not automatically simulate a full browser cookie jar; for real HTTP login/session flows, explicitly extract and pass cookies from responses when needed.

With `mockUser()`, configuring the principal per request isolates USER and ADMIN cases. With mutable databases, full-context `@SpringBootTest` may require cleaning fixtures after each test or proper transaction/test data setup; using mock HTTP does not automatically roll back all data.

## 11. Common Issues and Causes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot inject `WebTestClient` with `@SpringBootTest(MOCK)` | App is Servlet, missing WebFlux test auto-configuration, or missing dependency | Verify web application type; use `@AutoConfigureWebTestClient` for WebFlux |
| Test uses `mockUser()` but gets `401` | Mock client lacks `springSecurity()`, wrong filter, or non-matching rule | Use explicit binding from section 5, check real chain |
| POST gets `403` despite mocked user | Missing CSRF | Use `csrf()` if CSRF is enabled; write a separate missing-CSRF case |
| Anonymous POST gets `403` instead of `401` | CSRF filter rejects before authentication entry point | Check login policy with GET or send valid CSRF |
| `@WithMockUser` has no effect in `RANDOM_PORT` | Test principal does not cross the socket | Send real Basic/Bearer/cookie via the client |
| `mockJwt()` gives `200` for seemingly expired JWT | Helper mocks authentication without calling decoder | Send real JWS to `ReactiveJwtDecoder` |
| Slice test is green but full test fails | Slice omits filters/config/services present in real context | Import proper beans into slice and add full-context tests |
| Full context test is green but production fails | Authentication provider was mocked, filters disabled, or real HTTP untested | Verify executed components; add real-HTTP tests as needed |
| Servlet test cannot use WebFlux mock binding | Servlet and WebFlux have different server adapters | Use `MockMvc` or `WebTestClient.bindToServer()` |
| Flaky failures during parallel runs | Fixed port, shared data, or token timing | `RANDOM_PORT`, isolated fixtures, and stable clock |
| Checking 302 as 401 | App uses form login rather than HTTP Basic/Bearer entry point | Align assertions with the actual chain and redirect |

## 12. Practice by Goal

### Exercise A: Choosing the test level

A new WebFlux API needs to check `ROLE_ADMIN` permission on `GET /api/admin`, without needing to test a network port. Use `@WebFluxTest` with imported security config, or `@SpringBootTest(MOCK)` if the policy depends on many beans. Write two cases: mock USER gets `403` and mock ADMIN gets `200`. Explain which security components were loaded.

### Exercise B: Verifying real HTTP Basic

Use `@SpringBootTest(RANDOM_PORT)` and `WebTestClient.bindToServer()`. Send `GET /api/private` with no header, Basic with wrong password, and Basic with right password. Expect `401`, `401`, and `200` per the demo. State why this result is stronger than a `mockUser()` test when the requirement is "is the password verified?".

### Exercise C: Distinguishing authorization and CSRF

With `POST /api/notes` and CSRF enabled, write three cases: (1) mock USER without CSRF gets `403`, (2) mock USER with CSRF gets `200`, (3) mock ADMIN with CSRF also gets `200` if the policy only requires authentication. Explain why `403` in case 1 does not necessarily mean the user lacks a role.

### Exercise D: Mock JWT vs. real JWT

Run `mockJwt()` with a valid scope to confirm authorization. Then set up a real `ReactiveJwtDecoder` with a token signed by a test key and send the Bearer header over HTTP. Test an expired token or invalid signature; explain why only the second case proves the decoder checked the token.

### Exercise E: Using WebTestClient for Spring MVC

A Servlet project already has `@SpringBootTest(RANDOM_PORT)`. Write a `WebTestClient.bindToServer()` test checking `GET /api/private`. Then write the same case using `@AutoConfigureMockMvc`. Compare the scopes: one request goes through a real HTTP server and one goes through the mock Servlet filter chain.

## 13. Acceptance Matrix Before Concluding Test Scope Is Sufficient

| Question | If Answer Is "Yes" | Add When "No" |
| --- | --- | --- |
| Need to confirm the filter chain executes? | Keep security filters in mock/full context | Do not disable filters or run only standalone controller |
| Need to confirm all app beans interact? | `@SpringBootTest` | Slice tests do not represent the full context |
| Need to confirm status/headers over a real socket? | `RANDOM_PORT` + `bindToServer()` | Mock binding does not test the HTTP port |
| Need to verify Basic passwords? | Send real Basic header through server/security chain | `mockUser()` does not verify passwords |
| Need to verify JWT or ID token signatures? | Real token and real decoder/validator | `mockJwt()` / `mockOidcLogin()` only simulate |
| Need to test many permission combinations quickly? | Mock principals with matching authorities | Real HTTP may not be needed for every combination |
| Need to test CSRF? | Cases with token and without token | `200` on GET does not tell whether POST CSRF works |
| Need to test multi-request user/session? | Save cookies and run sequential flow | One mock request does not prove session lifecycle |

When a test records `200`, `401`, or `403`, first identify **whether the request is going through mock WebFlux, MockMvc, or an embedded HTTP server**. Only then can you conclude which part of the security stack the test verified.

## 14. Official References

- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, web environment, and test clients.
- [Spring Boot — Testing Spring WebFlux](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.with-mock-environment): auto-configuration of WebTestClient in a mock environment.
- [Spring Security — WebFlux Test Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient.bindToApplicationContext` and `springSecurity()`.
- [Spring Security — Reactive Authentication Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and security context.
- [Spring Security — Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `csrf()` for WebTestClient.
- [Spring Framework — Testing WebFlux Applications](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): binding modes, `bindToServer()`, and WebTestClient.
- [Spring Framework — MockMvcWebTestClient](https://docs.spring.io/spring-framework/reference/testing/mockmvc/webtestclient.html): WebTestClient adapter for Spring MVC applications.
