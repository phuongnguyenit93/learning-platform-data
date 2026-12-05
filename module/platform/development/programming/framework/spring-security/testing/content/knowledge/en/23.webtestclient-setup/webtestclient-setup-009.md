# Distinguishing a Per-Test Customized Client from a Shared Client

In Spring WebFlux testing, `WebTestClient` is the tool for sending HTTP requests to an application or server and observing responses. When the application uses Spring Security, the client can also be given a **test identity**, a CSRF token, or other request settings. Without managing the scope of these customizations, a test checking "an ordinary user cannot create data" can accidentally run with admin privileges left over from an earlier test, leading to false conclusions about the security policy.

This lesson belongs to the **WebTestClient Setup** chapter in the **SPRING_SECURITY_TESTING** module, serving the goal of verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive. The content focuses on Reactive WebFlux and three tasks: building a **shared base client**, creating a **customized client for a single test**, and verifying the base client remains unaffected. The same state-isolation principle applies when mocking `SecurityContext`, JWT, OAuth2, or OIDC, though each has its own tools and limitations.

## 1. Base Client and Customized Client Solve Two Different Needs

`WebTestClient` is created with a builder and then used to execute multiple requests. There are two groups of configuration:

| Configuration | Examples | Recommended Scope |
| --- | --- | --- |
| Connection infrastructure | `bindToApplicationContext(context)`, `springSecurity()`, `responseTimeout(...)` | Base client for the entire test class |
| Stable suite defaults | Base URL, codecs, non-identity common headers | Base client, if needed by all tests |
| Identity for a single scenario | `mockUser("alice")`, `mockJwt()`, `mockOidcLogin()` | A local client inside that exact test |
| Credentials for a specific request | Bearer header, cookie, CSRF token | A single request or a local client |
| Communication variants | An experimental header, custom codec/timeout | Copy created via `mutate()` |

A **base client** is a consistent starting point, ideally unauthenticated. A **customized client** is a separate `WebTestClient` derived from the base client to apply scenario-specific details.

With Spring Framework's `WebTestClient`:

- `baseClient.mutate()` returns a **builder** initialized from the current client's configuration. You must call `build()` to obtain the new client.
- `baseClient.mutateWith(configurer)` returns a **client with the configurer applied**. With `spring-security-test`, configurers such as `mockUser(...)` or `csrf()` are typically used this way.
- Creating a new client **does not modify the `baseClient` variable itself**; however, reassigning `baseClient = baseClient.mutateWith(...)` mutates the shared reference in test code and can cause subsequent tests to use the wrong identity.
- A customization on a client applies to **every request sent through that instance**, not just the first request. Therefore, an identity-bound client should be declared locally and not reused outside its scenario.

```mermaid
flowchart TD
    A[WebFlux ApplicationContext] --> B[Base WebTestClient: springSecurity, no user]
    B --> C[Test A: Alice client via mutateWith mockUser]
    B --> D[Test B: Bob client via mutateWith mockUser]
    B --> E[Test C: EDITOR + csrf client]
    B --> F[Test D: anonymous client]
    C --> G[Alice's SecurityContext]
    D --> H[Bob's SecurityContext]
    E --> I[EDITOR, valid POST]
    F --> J[No Authentication]
```

The diagram depicts inheritance of **configuration**; it does not assert that requests shared the same HTTP session. Test sessions/cookies separately if the application uses server-side login state.

## 2. Setting Up a Sample WebFlux Application with Different Permissions

Suppose the API has four paths:

| Endpoint | Policy | Success Outcome |
| --- | --- | --- |
| `GET /api/public` | Permitted for everyone | `200`, body `public` |
| `GET /api/me` | Must be authenticated | `200`, body is principal name |
| `POST /api/notes` | Must have `ROLE_EDITOR` and valid CSRF | `200`, body `created` |
| `GET /api/echo-header` | Permitted for everyone | `200`, returns test header or `none` |

The sample controller contains minimal logic to observe state:

```java
import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class DemoApiController {

    @GetMapping("/api/public")
    Mono<String> publicData() {
        return Mono.just("public");
    }

    @GetMapping("/api/me")
    Mono<String> me(Principal principal) {
        return Mono.just(principal.getName());
    }

    @PostMapping("/api/notes")
    Mono<String> createNote() {
        return Mono.just("created");
    }

    @GetMapping("/api/echo-header")
    Mono<String> echo(
            @RequestHeader(name = "X-Test-Correlation",
                           defaultValue = "none") String value) {
        return Mono.just(value);
    }
}
```

The security config uses the **Reactive** API, i.e., `SecurityWebFilterChain` and `ServerHttpSecurity`, instead of Servlet's `SecurityFilterChain` and `HttpSecurity`:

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
class DemoApiSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/public", "/api/echo-header").permitAll()
                .pathMatchers(HttpMethod.POST, "/api/notes")
                    .hasRole("EDITOR")
                .pathMatchers("/api/me").authenticated()
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            // Keep default CSRF enabled to test POST with/without a token.
            .build();
    }
}
```

In the configuration above, `hasRole("EDITOR")` requires authority `ROLE_EDITOR`. Anonymous requests to `/api/me` typically receive **401** due to the HTTP Basic entry point and form login being disabled in the example. Authenticated users without the matching role receive **403**. A `POST` missing a CSRF token can also receive **403**, even with `ROLE_EDITOR`. Therefore, design tests to distinguish the two causes of rejection.

The sample application uses `spring-boot-starter-webflux`, `spring-boot-starter-security`, and test dependencies `spring-boot-starter-test`, `spring-security-test`; JUnit 5 is the test runner. The controller and security config must be within the test application's component scan scope.

## 3. Creating a Base Client with `bindToApplicationContext` and `springSecurity()`

When you want to test the application's configured `SecurityWebFilterChain` **without opening a real TCP port**, bind the client to the Spring `ApplicationContext`:

```java
import java.time.Duration;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers;
import org.springframework.test.web.reactive.server.WebTestClient;

class WebTestClientFixture {

    @Autowired
    ApplicationContext applicationContext;

    protected WebTestClient baseClient;

    @BeforeEach
    void initWebTestClient() {
        baseClient = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .responseTimeout(Duration.ofSeconds(5))
            .build();
    }
}
```

Meaning of each step:

1. `bindToApplicationContext` uses the handlers, controllers, `WebFilter`s, and WebFlux beans in the context under test.
2. `apply(springSecurity())` wires Spring Security support into the mock server and enables `SecurityMockServerConfigurers` such as `mockUser()` and `csrf()` to work with `WebTestClient`.
3. `configureClient()` transitions to the client-configuration builder (timeouts, default headers, URI, etc.).
4. `build()` returns the base instance, **with no default user or token attached**.
5. `@BeforeEach` ensures `baseClient` is initialized cleanly for each test. If the framework already injects a standard `WebTestClient`, you can use that instance as the base as long as the Security filter chain and security test support are properly configured.

This example uses only WebFlux components in the context. If the application contains both Spring MVC and WebFlux, confirm the test actually boots a **Reactive application context**, avoiding the situation where you intend to test `SecurityWebFilterChain` but the test runs the servlet stack.

### Do different bind modes test security equally?

| Creation Method | Request Execution Environment | Scope Verified |
| --- | --- | --- |
| `bindToApplicationContext(context)` + `springSecurity()` | In-app Mock WebFlux | Controllers, web filters, and `SecurityWebFilterChain` in the context |
| `bindToController(controller)` | Directly declared controller/mock server | Fast controller testing; **does not auto-load full production security config** |
| `bindToRouterFunction(router)` | Directly bound RouterFunction | Tests functional routes; security must be explicitly configured if needed |
| `bindToServer().baseUrl("http://...")` | Real HTTP to a running server | Full network stack and running server configuration |

For `bindToServer()`, mock configurers like `mockUser()` cannot "attach a SecurityContext" to a remote server. To test a real server, send valid credentials, cookies, or bearer tokens per the system's protocol. The remaining examples in this lesson continue using mock WebFlux bound to the application context.

## 4. Creating a Local Client with `mutateWith(mockUser(...))`

A test can use Alice's principal without turning every subsequent test into Alice. Use a new instance declared inside the test method:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = "spring.main.web-application-type=reactive"
)
class SecurityClientIsolationTest extends WebTestClientFixture {

    @Test
    void aliceClientDoesNotModifyAnonymousBaseClient() {
        WebTestClient aliceClient =
            baseClient.mutateWith(mockUser("alice").roles("USER"));

        aliceClient.get().uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("alice");

        // Subsequent requests from the base client must still be anonymous.
        baseClient.get().uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

The code uses `@SpringBootTest` to obtain the full declared security chain and controller. `mockUser("alice")` creates an `Authentication` for Reactive testing; this is **not a real HTTP login flow**. The test checks the principal and HTTP authorization as the request passes through the security chain.

If using `@WebFluxTest(DemoApiController.class)`, import the relevant security configuration to avoid running with a default or unintended chain. If the project already auto-injects `WebTestClient` via `@AutoConfigureWebTestClient`, you can use that client while still distinguishing the base from customized variants.

### Why not reassign the customized client back to the shared field?

Here is a pattern prone to leaking test state:

```java
// Avoid doing this in a test method when baseClient is a shared field.
baseClient = baseClient.mutateWith(mockUser("admin").roles("ADMIN"));
```

Every subsequent request sent from `baseClient` will carry the `admin` identity until the field is reset. If tests share an instance or run under a special lifecycle configuration, anonymous test cases can be affected. Resetting the field in `@BeforeEach` reduces the risk, but avoiding reassignment is clearer and safer:

```java
WebTestClient adminClient =
    baseClient.mutateWith(mockUser("admin").roles("ADMIN"));
```

The rule is simple: **base configuration is shared; identity is per-scenario data**.

## 5. Testing Two Independent Users and Request Ordering

With only a single case for Alice, cross-test principal mix-ups are hard to spot. Add Bob and re-check anonymous:

```java
@Test
void twoLocallyCustomizedClientsHaveDifferentPrincipals() {
    WebTestClient alice =
        baseClient.mutateWith(mockUser("alice").roles("USER"));
    WebTestClient bob =
        baseClient.mutateWith(mockUser("bob").roles("USER"));

    alice.get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");

    bob.get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("bob");

    // Repeat Alice after calling Bob to detect shared context leakage.
    alice.get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");

    baseClient.get().uri("/api/me")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

This style shows that each customized client holds **its own mock authentication configuration**. It does not automatically test server session data or an OAuth2 authorized client repository because these requests neither log in nor use a real session. Session tests must manipulate `WebSession` or cookies explicitly and verify server-side state.

If tests run asynchronously across threads or in parallel, avoid static/shared fields for principals or request mutators. Each test should create its own data so Alice, Bob, and anonymous cases do not depend on execution order.

## 6. Combining `mockUser()` and `csrf()` in the Same Test

For `POST /api/notes`, you must separate **having sufficient permissions** from **having a valid CSRF token**. In a mock WebFlux environment, `SecurityMockServerConfigurers.csrf()` adds appropriate CSRF data to requests sent by the customized client.

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

@Test
void editorWithCsrfCanCreateNote() {
    WebTestClient editorClient = baseClient
        .mutateWith(mockUser("editor").roles("EDITOR"))
        .mutateWith(csrf());

    editorClient.post().uri("/api/notes")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("created");
}

@Test
void editorWithoutCsrfIsForbidden() {
    WebTestClient editorClient =
        baseClient.mutateWith(mockUser("editor").roles("EDITOR"));

    editorClient.post().uri("/api/notes")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void nonEditorWithCsrfIsForbiddenByRoleRule() {
    WebTestClient viewerClient = baseClient
        .mutateWith(mockUser("viewer").roles("VIEWER"))
        .mutateWith(csrf());

    viewerClient.post().uri("/api/notes")
        .exchange()
        .expectStatus().isForbidden();
}
```

In the second case, `403` comes from missing CSRF even though the principal has `ROLE_EDITOR`. In the third case, CSRF is supplied but the user lacks `ROLE_EDITOR`, so `403` verifies the **authorization rule**. Without adding `csrf()` to the insufficient-role case, the test would still get `403` without ever reaching the intended authorization step.

When CSRF is intentionally disabled, the second case's outcome will differ. Follow the application's real configuration rather than assuming every POST endpoint enforces the same CSRF policy.

## 7. Using `mutate()` to Test Headers in a Single Test Only

Other settings such as default headers, timeouts, or codecs must also be isolated. `mutate()` creates a builder based on the base client, allowing you to adjust a variant and then `build()` a new client.

```java
@Test
void defaultHeaderFromOneTestDoesNotAffectBaseClient() {
    WebTestClient headerClient = baseClient.mutate()
        .defaultHeader("X-Test-Correlation", "case-17")
        .build();

    headerClient.get().uri("/api/echo-header")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("case-17");

    baseClient.get().uri("/api/echo-header")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("none");
}
```

This is a direct behavior check: if you accidentally changed the default header on the shared instance, the second request would not receive `none`. By design, headers such as `Authorization`, `Cookie`, and CSRF tokens should not be set as defaults on a client shared across multiple permission tests.

When only one request needs a header, it is even more concise:

```java
baseClient.get().uri("/api/echo-header")
    .header("X-Test-Correlation", "one-request")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("one-request");
```

A header from `.header(...)` belongs to the request being built; it does not become a default header for subsequent requests.

## 8. Which Scope Should Security Tools Be Placed In?

You do not always need a separate variable for every operation. Choose the smallest scope that accurately expresses a scenario:

| Tool | Effect | Suggested Scope |
| --- | --- | --- |
| `springSecurity()` | Wires Spring Security support into mock WebFlux | When creating the base client |
| `mockUser("alice")` | Sets a mock user for requests of a customized client | Local client for Alice's test |
| `mockJwt()` | Creates a mock JWT authentication for a Reactive Resource Server | Local client for JWT endpoint tests |
| `mockOAuth2Login()` | Simulates an OAuth2 logged-in user | Local client for OAuth2 login tests |
| `mockOidcLogin()` | Simulates an OIDC principal | Local client for OIDC login tests |
| `csrf()` | Injects valid CSRF data into test requests | Local client for POST/PUT/DELETE scenarios |
| `@WithMockUser` | Prepares SecurityContext for a test method/class | Reasonable for simple cases; local client is clearer when switching identities inside one test |
| `Authorization: Bearer ...` header | Sends credentials at the HTTP level | Single request or dedicated client when testing real bearer tokens |

`mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` help test **authorization and controller behavior** with simulated identities. They **do not replace** full tests of JWT signature verification, Authorization Code exchange, ID Token validation, or connecting to a real identity provider. If you need to verify those flows, use appropriate test tokens and test servers.

Quick example for a Reactive endpoint protected by a JWT scope:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;

WebTestClient reportsClient = baseClient.mutateWith(
    mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")));

// Use reportsClient only for requests meant to simulate this authority.
```

In another test that needs to prove denial due to missing permissions, start fresh from `baseClient`; do not reuse `reportsClient` that already has the authority.

## 9. Shared Base Client: What Should and Should Not Be Included

One challenge is separating **configuration needed by the entire suite** from **state that must vary between tests**.

Include in the base client:

- Binding to the application context with the right-scoped `SecurityWebFilterChain`.
- `springSecurity()` at mock WebFlux setup time.
- Reasonable timeouts, codecs, or common default headers that carry no user identity.
- Standard base URL if all requests share it, plus data encoding rules.

Keep inside individual tests:

- Identities or roles such as Alice, Bob, EDITOR, VIEWER.
- JWT claims, OAuth2/OIDC login principals, CSRF tokens.
- Bearer headers, session cookies, access tokens, and scenario-specific parameters.
- Any mock responses or stored data that another test could overwrite.

If a test needs a special configuration for a series of requests within **the same test method**, creating a local client once and issuing multiple requests from it makes sense. A local client's scope is **the scenario**, not necessarily a single HTTP request.

## 10. Verifying Isolation with Control Cases

A suite containing only Alice's passing test cannot prove that the client will not carry the wrong identity when switching principals. The following minimal matrix helps detect improper client reuse:

| Test | Starting Client | Local Customization | Endpoint | Expected |
| --- | --- | --- | --- | --- |
| Public | `baseClient` | None | `GET /api/public` | `200` |
| Anonymous | `baseClient` | None | `GET /api/me` | `401` |
| Alice | `baseClient` | `mockUser("alice")` | `GET /api/me` | `200`, body `alice` |
| Bob | `baseClient` | `mockUser("bob")` | `GET /api/me` | `200`, body `bob` |
| Second Anonymous | `baseClient` | None | `GET /api/me` | Still `401` |
| Valid EDITOR | `baseClient` | `mockUser(EDITOR) + csrf()` | `POST /api/notes` | `200` |
| EDITOR missing CSRF | `baseClient` | Only `mockUser(EDITOR)` | `POST /api/notes` | `403` |
| VIEWER with CSRF | `baseClient` | `mockUser(VIEWER) + csrf()` | `POST /api/notes` | `403` |
| Custom Header | `baseClient.mutate().build()` | `X-Test-Correlation` | `GET /api/echo-header` | Exact custom value |
| Base Header | `baseClient` | None | `GET /api/echo-header` | `none` |

Note: in an application enabling `formLogin()` instead of `httpBasic()`, anonymous users may receive `302` to the login page. Thus `401` in the table is the outcome **of the example configuration itself**, not a universal rule for all applications.

## 11. Common Mistakes When Running Multiple Tests

### Attaching `mockUser()` to the shared variable

If the `baseClient` field is reassigned after turning it into an admin client, an anonymous test may run with an authenticated user. The fix is to keep the base client reference immutable, create a local `WebTestClient` via `mutateWith`, and reinitialize the fixture before each test when needed.

### Calling `mutateWith` without using the returned client

The snippet below **does not make the request run as Alice**:

```java
baseClient.mutateWith(mockUser("alice"));

baseClient.get().uri("/api/me")
    .exchange()
    .expectStatus().isUnauthorized();
```

You discarded the returned instance. The right way is `WebTestClient alice = baseClient.mutateWith(mockUser("alice"));`, then send requests using `alice`. Similarly, `baseClient.mutate().defaultHeader(...)` is still only a builder; you must call `build()` and use the new instance.

### Missing `springSecurity()` or binding to the wrong environment

If you use `bindToController` for an isolated test and expect production's `SecurityWebFilterChain` policy to apply, the test may not traverse the filters as expected. For integrated security testing at the mock WebFlux level, use a context with the security chain and `apply(springSecurity())`. If sending over the network via `bindToServer`, use real HTTP credentials and test against a real server.

### Using `403` to conclude missing permissions without checking CSRF

A POST request can be blocked by the CSRF filter before checking authorities. When you need to confirm a role is denied, send a valid CSRF token and write a separate test checking missing CSRF. Do not use one generic `403` test for two distinct security requirements.

### Unintentionally sharing cookies, sessions, or mock state

The base `WebTestClient` does not act as an account or session store by itself. If the builder sets a default cookie/token or tests intentionally reuse a session, requests can share application state. In real login tests, use a separate cookie jar/session per flow, reset state with side effects, and avoid putting access tokens in suite-wide defaults. With parallel tests, shared data such as DB, caches, or mock servers must also be isolated appropriately.

### Testing permissions but forgetting to assert the principal or response body

`expectStatus().isOk()` alone does not prove the endpoint received Alice rather than Bob. Have the endpoint echo a non-sensitive value taken from the principal and assert that content. If the backend stores data per owner, add a check verifying Alice's data is not returned when a request carries Bob's principal.

## 12. Hands-On Exercise

Build a test class for a WebFlux Resource Server with `GET /api/reports` requiring `SCOPE_reports.read`, then perform the following:

1. Create a base client with `bindToApplicationContext(...).apply(springSecurity())`, without a mock JWT or user.
2. Create a report-reading client with `mutateWith(mockJwt().authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))` and verify `200`.
3. Create another client with `SCOPE_reports.write` but without `reports.read`, and verify `403`.
4. Send a request using the base client and verify the anonymous outcome per the API's security entry point (typically `401` for a bearer resource server).
5. Re-run the report-reading client after the denied client and verify the authority was not overwritten.
6. Try a variant adding the `X-Test-Correlation` header via `mutate().defaultHeader(...).build()`; verify the base client does not receive that header.
7. If replacing the mock JWT test with real token verification, send a bearer token signed with a test key and configure a real Reactive JWT decoder; explicitly note the scope of signature, issuer, expiration, and audience being verified.

**Completion criteria:** You can explain the difference between `mutate()` and `mutateWith()`, identify where `springSecurity()` must be applied, create customized clients without modifying the base client, test allowed/denied cases with different identities, and state when a mock security context suffices versus when real HTTP credentials are required.

### References

- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html): integrating WebFlux security into Reactive tests.
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): `WebTestClient`, `springSecurity()`, `mockUser()`, and `csrf()`.
- [Spring Security — Reactive OAuth2 Resource Server Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()`.
- [Spring Framework — Testing WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): binding modes, client setup, and customization with `mutate()`.
