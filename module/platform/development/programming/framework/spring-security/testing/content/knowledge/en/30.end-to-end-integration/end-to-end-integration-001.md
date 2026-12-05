# @SpringBootTest with a Server Running on a Random Port

In Spring Security testing, a passing test with `MockMvc` or `WebTestClient.bindToApplicationContext(...)` can effectively prove **the filters and authorization rules inside the ApplicationContext**. However, sometimes we need to test another level of integration: the application **actually starts an HTTP server**, the client establishes a connection to a listening TCP port, sends credentials over the network, and receives a response with status, body, headers, and cookies according to the active configuration.

Spring Boot supports this scenario with:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
```

This is the topic of the lesson **“@SpringBootTest with a Server Running on a Random Port”** in the **SPRING_SECURITY_TESTING** module. The lesson focuses on verifying real authentication, authorization, and HTTP security with Spring Security on **Servlet** and **Reactive**, clarifying the roles of `TestRestTemplate`, `WebTestClient`, `@LocalServerPort`, `@WithMockUser`, and the JWT/OAuth2/OIDC helpers from `spring-security-test`.

After completing this lesson, you will be able to write a `200/401/403` test suite that goes through a real HTTP server, distinguish it from mock authentication tests, handle CSRF/session state properly, and understand why `@Transactional` placed on a test method **does not automatically roll back** data changes made in the HTTP server execution flow.

## 1. What does RANDOM_PORT change in a test?

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, Spring Boot initializes a **full ApplicationContext** for the web application and starts an embedded server on a port automatically chosen by the operating system.

```mermaid
sequenceDiagram
    participant Test as JUnit test thread
    participant HTTP as TestRestTemplate / WebTestClient
    participant Port as Embedded HTTP server : random port
    participant Chain as Spring Security filter chain
    participant App as Controller / Service
    participant DB as Database

    Test->>HTTP: Send request with real credentials
    HTTP->>Port: TCP/HTTP request
    Port->>Chain: Authentication + Authorization
    alt Missing or invalid credentials
        Chain-->>Port: 401
    else Authenticated, missing authority
        Chain-->>Port: 403
    else Valid identity and authority
        Chain->>App: Continue processing
        App->>DB: Read/write data (if any)
        DB-->>App: Result
        App-->>Port: Response
    end
    Port-->>HTTP: HTTP status + headers + body
    HTTP-->>Test: Assertions
```

Key characteristics:

- `@SpringBootTest` is a **full-context test**, not a controller slice like `@WebMvcTest` or `@WebFluxTest`.
- `RANDOM_PORT` starts a real server: requests are sent over HTTP instead of invoking `DispatcherServlet` or the WebFlux handler directly inside the test process.
- `@LocalServerPort` reads the port assigned to the **test's ApplicationContext**, not a fixed application port in production.
- `TestRestTemplate` (for Servlet/Spring MVC) or `WebTestClient.bindToServer()` (for WebFlux) makes observable network requests.
- The server and the test run in **different threads**; mechanisms bound only to the test thread are not treated as HTTP client credentials.
- A real server **does not yet** mean a full end-to-end environment: databases, Kafka, OAuth2 Authorization Server, proxies, or other services may still be mocked or replaced with test fixtures.

### 1.1. Distinguishing MOCK and RANDOM_PORT

| Setup | Embedded HTTP server? | Full context or slice? | Typical test client |
| --- | :---: | --- | --- |
| `@WebMvcTest` + `MockMvc` | No | MVC slice | `MockMvc` |
| `@WebFluxTest` + `WebTestClient` | No | WebFlux slice | In-process `WebTestClient` |
| `@SpringBootTest(webEnvironment = MOCK)` + `MockMvc` | No port required | Full context | `MockMvc` |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Yes | Full context | `TestRestTemplate` or `WebTestClient` over HTTP |
| `@SpringBootTest(webEnvironment = DEFINED_PORT)` | Yes, configured port | Full context | External HTTP client or test client |

**Two axes must be separated:** *full context versus slice* and *in-process versus real HTTP*. They are not synonymous. A full context can run with `MOCK`, while `RANDOM_PORT` indicates there is an actual server listening.

## 2. Why use a random port?

If multiple test suites or two CI workers simultaneously try to start the application on `8080`, one may fail with `Address already in use`. When choosing `RANDOM_PORT`, Spring Boot requests a dynamic port (`server.port=0`), and the server receives an available port at bind time.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class SecurityHttpIT {

    @LocalServerPort
    int port;

    @Test
    void serverIsRunning() {
        assertThat(port).isGreaterThan(0);
    }
}
```

`@LocalServerPort` is in the `org.springframework.boot.test.web.server.LocalServerPort` package in Spring Boot 3.x versions. For older Spring Boot versions, the package may differ; use the API matching your actual dependencies.

**Do not guess the port** or read `server.port` and assume it is the actual bound port. With `server.port=0`, the configured property value remains `0`, whereas `@LocalServerPort` reflects the runtime port.

When using `TestRestTemplate` provided by Spring Boot in `RANDOM_PORT`, you can call relative URLs such as `"/api/reports/42"`. When building `WebTestClient.bindToServer()` manually, you must pass `baseUrl("http://localhost:" + port)` or the specifically configured server URL.

### 2.1. RANDOM_PORT does not mean a new port for every method

Spring Test has **ApplicationContext caching**. When multiple test classes use the same context configuration, they can share the same context and the same embedded server/port. The port is assigned **at server startup**, and does not necessarily change on every `@Test` method.

If a test modifies data, singleton state, or mock configuration in a way that could affect another test, the solution is **isolating data and test fixtures**, not relying on the port always changing. Only use `@DirtiesContext` when you truly need to close and recreate the context, as this slows down the test suite significantly.

## 3. Servlet Example: Spring MVC, HTTP Basic, and API Access Control

The first example uses Spring Boot 3.x, Java 17+, Spring MVC, and Spring Security. We create an API that only allows users with the `SCOPE_reports.read` authority to access it.

Core Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

The example assumes the `@SpringBootApplication` class is in a parent package of the controller and security configuration. Do not declare both the Servlet and Reactive configurations from the two examples in the same test context: they are **two separate setups**.

### 3.1. Controller reflecting the authenticated user

```java
@RestController
class ReportsController {

    @GetMapping("/api/public")
    Map<String, String> publicEndpoint() {
        return Map.of("result", "public");
    }

    @GetMapping("/api/reports/{id}")
    Map<String, String> report(
            @PathVariable String id,
            Principal principal) {

        return Map.of(
            "reportId", id,
            "requestedBy", principal.getName()
        );
    }

    @PostMapping("/api/reports")
    @ResponseStatus(HttpStatus.CREATED)
    Map<String, String> createReport(
            @RequestBody Map<String, String> body,
            Principal principal) {

        return Map.of(
            "createdBy", principal.getName(),
            "title", body.getOrDefault("title", "")
        );
    }
}
```

Here, the request's `Principal` reveals the identity placed into the request by Spring Security after authentication. You should not trust an arbitrary header like `X-User` to determine who the caller is unless there is a trusted authentication/signing mechanism for that header.

### 3.2. SecurityFilterChain actually running in the HTTP server

```java
@Configuration
class ReportsSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.POST, "/api/reports")
                    .hasAuthority("SCOPE_reports.write")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The configuration intentionally uses **HTTP Basic** because it is easy to supply real credentials for HTTP tests; it does not require an OAuth2 server. `httpBasic()` selects the appropriate entry point so unauthenticated requests receive `401` with `WWW-Authenticate`. Users with a valid password who lack the required authority receive `403`.

**CSRF remains enabled by default** for state-changing requests such as `POST`. We will test this behavior separately in section 5, rather than disabling CSRF just to make the test pass.

### 3.3. Use a test-only user store, not production accounts

Inside a test class, you can import a `@TestConfiguration` providing test users and passwords. For example:

```java
@TestConfiguration(proxyBeanMethods = false)
class TestAccounts {

    @Bean
    PasswordEncoder testPasswordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService testUsers(PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
            .password(encoder.encode("alice-secret"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")
            )
            .build();

        UserDetails bob = User.withUsername("bob")
            .password(encoder.encode("bob-secret"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_inventory.read")
            )
            .build();

        UserDetails editor = User.withUsername("editor")
            .password(encoder.encode("editor-secret"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.write")
            )
            .build();

        return new InMemoryUserDetailsManager(
            alice, bob, editor
        );
    }
}
```

`TestAccounts` should reside in the test source set and only be `@Import`ed in the corresponding tests. If the production application already defines a custom `UserDetailsService` or `AuthenticationProvider`, you must design explicit test profiles/bean overrides; **do not** assume importing a test store will always replace the production provider.

Within the scope of this pedagogical example, the application has no competing authentication provider, so these HTTP Basic credentials are verified by `DaoAuthenticationProvider` using the `UserDetailsService`/`PasswordEncoder`.

## 4. SpringBootTest RANDOM_PORT + TestRestTemplate: Testing 200/401/403

Create an integration test class in the test source set:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(TestAccounts.class)
class ReportsHttpSecurityIT {

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate rest;

    @Test
    void anonymousRequestGets401() {
        ResponseEntity<String> response =
            rest.getForEntity("/api/reports/r-1", String.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);

        assertThat(response.getHeaders()
            .getFirst(HttpHeaders.WWW_AUTHENTICATE))
            .contains("Basic");
    }

    @Test
    void wrongPasswordGets401() {
        ResponseEntity<String> response =
            rest.withBasicAuth("alice", "incorrect-password")
                .getForEntity("/api/reports/r-1", String.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void authenticatedUserWithoutAuthorityGets403() {
        ResponseEntity<String> response =
            rest.withBasicAuth("bob", "bob-secret")
                .getForEntity("/api/reports/r-1", String.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.FORBIDDEN);
    }

    @Test
    void authorizedUserGets200AndOwnPrincipal() {
        ResponseEntity<Map> response =
            rest.withBasicAuth("alice", "alice-secret")
                .getForEntity("/api/reports/r-1", Map.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);

        assertThat(response.getBody())
            .containsEntry("reportId", "r-1")
            .containsEntry("requestedBy", "alice");
    }

    @Test
    void publicEndpointDoesNotRequireCredentials() {
        ResponseEntity<Map> response =
            rest.getForEntity("/api/public", Map.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(response.getBody())
            .containsEntry("result", "public");
    }
}
```

`TestRestTemplate` belongs to `org.springframework.boot.test.web.client.TestRestTemplate`. In a Spring Boot `RANDOM_PORT` test with Spring MVC, it is normally auto-configured with the embedded server's base URI. `TestRestTemplate` is also designed **not to throw exceptions for 4xx/5xx statuses** by default, allowing us to assert `401` or `403` cleanly.

This test genuinely passes through:

```text
JUnit -> TestRestTemplate -> TCP/HTTP -> embedded Servlet container
      -> Spring Security filter chain -> DispatcherServlet
      -> Controller -> HTTP response -> JUnit assertion
```

Even though the user store only contains fixtures, **the authentication provider still verifies the real password**; `alice-secret` succeeds, while `incorrect-password` fails. The test does not use `@WithMockUser` to simulate `SecurityContext`.

### 4.1. Asserting both status and identity

If you only check `200 OK`, an accidental `permitAll()` configuration or a bypassed filter could still let the test pass. The test suite should cover:

- User **without credentials** → `401`.
- User with **invalid credentials** → `401`.
- User with **valid credentials but missing authority** → `403`.
- User with **valid credentials and authority** → `200`, along with a response reflecting the expected principal.
- Public endpoint → `200` without credentials.

These control cases help distinguish authentication errors, authorization errors, and endpoint routing issues.

### 4.2. Verifying the URL and port

`@LocalServerPort` helps verify the assigned port, though `TestRestTemplate` does not require you to assemble the URL manually. If you construct a `RestClient`, `HttpClient`, or `WebTestClient` manually, you must supply the runtime URL:

```java
String baseUrl = "http://localhost:" + port;

assertThat(port).isPositive();
```

Do not hard-code `8080`. When tests run in containers/CI with different networking setups, `localhost` here refers to the host where the embedded server is running; it does **not** automatically point to a service running in another container.

## 5. Testing CSRF with Real HTTP Requests

Spring Security protects state-changing methods, such as `POST`, with CSRF by default in a browser/session-based web app. With the filter chain in section 3, even a user authenticated via HTTP Basic with write authority can receive `403` if the request lacks a CSRF token.

```java
@Test
void authenticatedWriterWithoutCsrfTokenGets403() {
    ResponseEntity<String> response =
        rest.withBasicAuth("editor", "editor-secret")
            .postForEntity(
                "/api/reports",
                Map.of("title", "Year-end"),
                String.class
            );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.FORBIDDEN);
}
```

**Correct interpretation:** A `403` on a `POST` request does not yet prove the user lacks `SCOPE_reports.write`. It can happen **before the authorization manager evaluates authorities**, because `CsrfFilter` rejects requests missing the token.

To test a successful `POST` through a real HTTP server, follow the actual protocol sequence:

1. Obtain the CSRF token according to the application's design, such as via a page/form or a dedicated endpoint that generates a `CsrfToken`.
2. Preserve the exact **session cookie or CSRF cookie** returned by the server.
3. Send the `POST` with the CSRF token in the header/form field required by the configured repository, along with the corresponding credentials and cookies.
4. Assert the status, response body, and allowed side effects.

Do not copy `csrf()` from `SecurityMockMvcRequestPostProcessors` or `SecurityMockServerConfigurers` expecting it to automatically create valid HTTP cookies for an external server. Those helpers target **in-process testing**, not real credentials issued by an HTTP server.

If the production API is truly **stateless** and relies solely on Bearer tokens in headers without automatically accepting credentials from cookies/browsers, the application may choose an appropriate CSRF-disabling policy. In that case, the test must reflect the approved configuration; do not disable `csrf` in a test security chain while production keeps it enabled, as doing so renders the test unable to catch misconfigurations.

## 6. Why @WithMockUser Does Not Replace Basic/Bearer Credentials in RANDOM_PORT

A common misconception:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class MisleadingTest {

    @Autowired TestRestTemplate rest;

    @Test
    @WithMockUser(username = "alice")
    void doesNotAuthenticateTheRemoteHttpRequest() {
        ResponseEntity<String> response =
            rest.getForEntity("/api/reports/r-1", String.class);

        // With the HTTP Basic chain, the request over the network is still anonymous.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }
}
```

`@WithMockUser` sets up a mock authentication **within Spring Security Test scope on the test thread**. However, `TestRestTemplate` dispatches a new HTTP request; the server receives that request on a separate processing thread and must authenticate it based on credentials **actually sent over the wire**. An annotation on the test method does not automatically turn into an HTTP Basic header or session cookie.

Similarly:

- `MockMvcRequestPostProcessors.user(...)` applies to `MockMvc` requests, not to `TestRestTemplate`.
- `MockMvcRequestPostProcessors.jwt()` pre-creates a `JwtAuthenticationToken` in an in-process request, rather than generating a signed JWT.
- `SecurityMockServerConfigurers.mockUser()`, `mockJwt()`, `mockOpaqueToken()`, and `mockOidcLogin()` are for setting up security context in in-process `WebTestClient` tests; they are not real HTTP login/JWT validation flows on an external server.

**Rule of thumb:** when using `RANDOM_PORT` and a real HTTP client, send **HTTP Basic headers, a validly signed Bearer token, valid cookies/sessions, or perform a real OAuth2/OIDC login flow** according to the application's design.

This is why a `MockMvc` test using `jwt()` returns `200`, whereas a network test with `Authorization: Bearer garbage` typically receives `401` when rejected by the real JWT decoder.

## 7. WebFlux Variant: RANDOM_PORT + WebTestClient.bindToServer()

For Spring WebFlux, you can use the same `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a `WebTestClient` **calling a real server**. This is an independent setup from the Servlet example; do not combine both a Servlet `SecurityFilterChain` and a Reactive `SecurityWebFilterChain` in the same context.

Suppose the WebFlux application has a controller:

```java
@RestController
class ReactiveReportsController {

    @GetMapping("/reactive/reports/{id}")
    Mono<Map<String, String>> report(
            @PathVariable String id,
            Mono<Principal> principal) {

        return principal.map(p -> Map.of(
            "reportId", id,
            "requestedBy", p.getName()
        ));
    }
}
```

Corresponding security configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReactiveReportsSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers(HttpMethod.GET, "/reactive/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Test fixture accounts for reactive authentication:

```java
@TestConfiguration(proxyBeanMethods = false)
class ReactiveTestAccounts {

    @Bean
    PasswordEncoder reactiveTestPasswordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    MapReactiveUserDetailsService reactiveUsers(
            PasswordEncoder encoder) {

        UserDetails alice = User.withUsername("alice")
            .password(encoder.encode("alice-secret"))
            .authorities("SCOPE_reports.read")
            .build();

        UserDetails bob = User.withUsername("bob")
            .password(encoder.encode("bob-secret"))
            .authorities("SCOPE_inventory.read")
            .build();

        return new MapReactiveUserDetailsService(alice, bob);
    }
}
```

### 7.1. Connecting the HTTP client to the random port

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive"
)
@Import(ReactiveTestAccounts.class)
class ReactiveReportsHttpIT {

    @LocalServerPort
    int port;

    private WebTestClient http;

    @BeforeEach
    void createClient() {
        http = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(5))
            .build();
    }

    @Test
    void anonymousRequestGets401() {
        http.get()
            .uri("/reactive/reports/r-1")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void validPasswordAndAuthorityGet200() {
        http.get()
            .uri("/reactive/reports/r-1")
            .headers(h ->
                h.setBasicAuth("alice", "alice-secret"))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.reportId").isEqualTo("r-1")
            .jsonPath("$.requestedBy").isEqualTo("alice");
    }

    @Test
    void validPasswordButWrongAuthorityGets403() {
        http.get()
            .uri("/reactive/reports/r-1")
            .headers(h ->
                h.setBasicAuth("bob", "bob-secret"))
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void invalidPasswordGets401() {
        http.get()
            .uri("/reactive/reports/r-1")
            .headers(h ->
                h.setBasicAuth("alice", "wrong-secret"))
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

Here `WebTestClient.bindToServer()` builds an HTTP client targeting the runtime port. Calls to `headers(h -> h.setBasicAuth(...))` genuinely send the `Authorization: Basic ...` header. It **does not** need `.apply(springSecurity())`, because the client is not bound in-process to the WebFlux ApplicationContext.

Another approach is to use `@AutoConfigureWebTestClient` with `@SpringBootTest(RANDOM_PORT)` in a WebFlux application so Spring Boot pre-configures an appropriate client. Using `bindToServer()` in this example highlights the real HTTP boundary and avoids confusion with `bindToApplicationContext(...)`.

If the project contains both Spring MVC and WebFlux dependencies, Spring Boot typically defaults to Servlet based on the classpath. The `spring.main.web-application-type=reactive` property here is only suitable when the application has a WebFlux server and does not depend on Servlet beans. The two Servlet/Reactive examples must be organized into **two independent application configurations or test contexts**.

### 7.2. Distinguishing the three WebTestClient modes

| How WebTestClient is built | Where are requests handled? | Can `mockUser()/mockJwt()` simulate authentication? |
| --- | --- | --- |
| `bindToController(...)` | Tests WebFlux controller in-process | Only if security filters are explicitly configured; does not automatically load production policy |
| `bindToApplicationContext(ctx).apply(springSecurity())` | In-process WebFlux context | Yes, with Spring Security Test |
| `bindToServer().baseUrl("http://localhost:...")` | Real HTTP server | Not as a server-side authentication mechanism; must send real credentials |

Choosing the right client type ensures the test accurately describes its guarantee scope: **HTTP transport + real authentication via server** versus **simulated authentication for policy verification**.

## 8. Testing JWT with RANDOM_PORT: Needs a Real Token, Not the jwt() Helper

If the production API is an OAuth2 JWT Resource Server, HTTP Basic is only an easy-to-observe starting example. When switching to JWT, you still use `RANDOM_PORT` but replace the security chain with:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.jwt(Customizer.withDefaults())
);
```

and provide an appropriate `JwtDecoder` (Servlet) or `ReactiveJwtDecoder` (WebFlux).

Example of **the HTTP request part only** with a compact JWT signed in the test:

```java
HttpHeaders headers = new HttpHeaders();
headers.setBearerAuth(signedJwtFromTestKey);

HttpEntity<Void> request = new HttpEntity<>(headers);

ResponseEntity<String> response = rest.exchange(
    "/api/reports/r-1",
    HttpMethod.GET,
    request,
    String.class
);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.OK);
```

This snippet belongs to a **separate JWT Resource Server test class**, rather than reusing the HTTP Basic `ReportsSecurityConfig` from section 3. `signedJwtFromTestKey` must be a genuine compact JWS signed with a test private key, while the real decoder trusts the corresponding public key.

A JWT test suite over HTTP should include these cases:

| Token or scenario | Expected outcome |
| --- | --- |
| Token signed by trusted test key, valid claims and scope | `200` |
| Missing Bearer token | `401` |
| Signature does not match trusted key | `401` |
| Expired token (beyond clock skew) | `401` |
| Invalid `issuer`/`audience`, if validator is configured | `401` |
| Authenticated token lacking required scope | `403` |

In cryptographic verification tests, **do not mock `JwtDecoder`/`ReactiveJwtDecoder`**. If the decoder is replaced with Mockito, you only prove that the HTTP filter calls the decoder interface and handles the mocked result—you do not prove signature verification actually works.

Tests can use a `@TestConfiguration` to register a real `NimbusJwtDecoder` or `NimbusReactiveJwtDecoder` with a test public key, while tokens are signed using Nimbus JOSE + JWT. When verifying JWKS retrieval/rotation, use a fake JWKS HTTP server instead of hard-coding a public key. This avoids calling a production Identity Provider in CI.

## 9. OAuth2/OIDC and Opaque Tokens: A "Real Server" Is Not Enough to Prove a Real IdP

An application can genuinely start on a random port while still relying on supporting fakes:

- **Opaque token:** `OpaqueTokenIntrospector` or `ReactiveOpaqueTokenIntrospector` calls a WireMock endpoint returning `active:true/false`. The test verifies that the HTTP introspection request **was sent**, not that the token was issued or revoked by a production provider.
- **OAuth2/OIDC login:** A fake Authorization Server provides the authorization endpoint, token endpoint, JWKS, and callback; the test verifies `state`, `nonce`, session cookies, code exchange, and ID token verification per configuration. `mockOidcLogin()` alone bypasses all of these steps.
- **Outbound OAuth2 Client:** The application calls a downstream service with an access token; WireMock checks that the request received `Authorization: Bearer ...` from the correct registration. A `RANDOM_PORT` test targeting an inbound app endpoint does not automatically verify outbound headers.
- **JWT:** A real decoder verifies signatures and claims; a mocked JWT principal is not proof of authentication.

**Defining "end-to-end" must specify both ends.** A real HTTP test from client to application guarantees that the application's transport and security chain are executed; if all external dependencies remain mocked, it is an **application integration test over HTTP**, not proof that the entire multi-service system works in production.

### 9.1. Where should WireMock/Testcontainers be placed?

You can start a fake Authorization Server or downstream API before the Spring context is built, then inject the dynamic URL via `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void externalEndpoints(DynamicPropertyRegistry registry) {
    registry.add(
        "external.reports.base-url",
        fakeDownstream::baseUrl
    );
}
```

This snippet illustrates overriding the URL for an external dependency; `fakeDownstream` must be a test server already started before the context consumes the property, with clear lifecycle/cleanup management.

When using a Testcontainers database, you can configure JDBC/R2DBC properties via `@DynamicPropertySource` or Spring Boot's `@ServiceConnection` mechanism depending on your version. The key is ensuring test resources are isolated and data is controlled, never pointing accidentally to production.

## 10. The Transaction Pitfall: @Transactional on a Test Does Not Roll Back the HTTP Server

This is a critical difference between in-process tests and tests over a real port.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Transactional
class MisleadingRollbackIT {

    @Autowired TestRestTemplate rest;

    @Test
    void writesMaySurviveTestRollback() {
        // POST runs on the server thread and inside the application's transaction.
        rest.postForEntity(
            "/api/reports",
            Map.of("title", "Created over HTTP"),
            String.class
        );

        // Rolling back the test thread's transaction does not necessarily
        // roll back the transaction already committed on the server thread.
    }
}
```

`@Transactional` placed on a test method/class normally creates a transaction bound to the **test thread**. A real HTTP request is processed on a **server thread** (or a separate reactive pipeline). It runs its own transaction and can **commit before the test ends**.

Consequences:

- Test A creates a report believing `@Transactional` will delete it afterward, yet the data persists.
- Test B runs later, sees the leftover report, and returns an incorrect result.
- The test suite may pass when run individually, but fail when run in parallel or in reverse order.
- A `@DirtiesContext` recreating the Spring context **does not automatically delete** data already committed to an external database.

The right approach is to manage test data explicitly:

1. Use a dedicated database for tests, potentially via Testcontainers with an isolated database/schema.
2. Seed immutable reference data explicitly or assign unique IDs/users per test.
3. Clean up data via repositories/appropriate SQL cleanup after each test, or reset the database/transaction at the layer that owns the data.
4. When testing transaction atomicity, observe **the final state in the database** through an independent read path after receiving the HTTP response.
5. Only use `@Transactional` on tests as a rollback mechanism if you are certain execution shares the same transaction; do not carry this assumption from `MockMvc` over to `RANDOM_PORT`.

For reactive R2DBC tests, the core principle remains the same: the request/subscription transaction must be managed inside the application, and does not automatically attach to the test thread just because JUnit has `@Transactional`.

## 11. Cookies, Sessions, Redirects, CSRF, and Headers Must Be Tested Like an HTTP Client

An HTTP integration test must simulate **the real protocol**, not just the security context:

| Scenario | What the client must send/retain | Assertions to include |
| --- | --- | --- |
| HTTP Basic | `Authorization: Basic ...` | `401/403/200` and `WWW-Authenticate` |
| JWT Resource Server | `Authorization: Bearer <compact-jws>` | Valid or invalid signature/claims, `401/403/200` |
| Opaque Resource Server | Raw Bearer token | Introspection request, `active` and scope |
| Form login | Form credentials, session cookie | Redirect, `Set-Cookie`, access after login |
| OIDC login | Session, `state`, `code`, `nonce`/ID token | Callback, token exchange, and logged-in state |
| CSRF | Matching cookie/session and CSRF header/form field | POST without token rejected, POST with valid token processed |
| OAuth2 client calling downstream | App holds authorized client/valid token | Downstream HTTP receives exact Bearer header |
| CORS | `Origin` and preflight headers | `Access-Control-Allow-*` matching policy |

### 11.1. Do not let the HTTP client hide redirects

Some HTTP clients automatically follow `302`/`303` to the login page; the test may only see the final `200` response of the login page and mistakenly think the protected endpoint allowed access. When accurately testing form/OIDC flows, configure the client **not to follow redirects automatically** or capture each intermediate response, then assert `Location`, cookies, and authentication state.

`TestRestTemplate` may behave differently from other HTTP clients regarding redirects/cookies depending on the underlying request factory; choose an explicit configuration matching what you need to verify.

### 11.2. Separate each request identity

A client holding default `Authorization` headers or cookies from Alice could accidentally run Bob's request under Alice's identity. Create separate requests with distinct credentials; for example:

```java
rest.withBasicAuth("alice", "alice-secret")
    .getForEntity("/api/reports/r-1", String.class);

rest.withBasicAuth("bob", "bob-secret")
    .getForEntity("/api/reports/r-1", String.class);
```

With sessions/OIDC, maintain a **separate cookie jar** per user. A solid test suite includes at least two identities with different permissions and an anonymous client.

## 12. Common Pitfalls and Troubleshooting

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| `Connection refused` or test hits wrong app | Hard-coded `8080` instead of runtime port, server not started | `@LocalServerPort`, base URL, application logs |
| Test has `@WithMockUser` but HTTP still gets `401` | Mock authentication only exists on the test thread | Send real Basic/Bearer/cookie |
| `WebTestClient.mutateWith(mockJwt())` doesn't send a JWT to server | Mutator targets in-process security context | Send a genuinely signed compact JWT via Bearer header |
| `POST` test gets `403` despite correct authorities | Missing CSRF, not necessarily missing authority | Check CSRF policy/cookie/header |
| Server returns redirect instead of `401` | Form/OAuth2 login entry point is active | Inspect `Location` and filter chain |
| JWT test returns `200` but decoder is mocked | No cryptographic verification is performed | Use a real decoder and test invalid signatures |
| One test creates data and another sees it left behind | HTTP server transaction is outside test thread rollback | Clean up DB explicitly or isolate test database |
| Port does not change for every `@Test` | ApplicationContext is cached | Design tests not to depend on a fresh port per method |
| Servlet test uses WebFlux handler | Mismatched classpath/web application type | Clarify Servlet vs Reactive; separate configurations |
| `401/403` passes but endpoint is unexpectedly public | Only negative tests exist or matcher rule is wrong | Add `200` with valid credentials and verify principal |
| Test passes even when real DB is broken | Service/repository is still mocked | Clarify boundaries; add DB integration tests |
| Tests are slow/flaky across repeated runs | Fake network servers, dynamic ports, clock, caches, shared data | Isolate fixtures, clear timeouts, cleanup, avoid fixed ports |

### 12.1. Debugging steps for an unexpected 401 test

1. Verify the exact URL `http://localhost:<runtime-port>` and endpoint path.
2. Read the status and `WWW-Authenticate`/`Location`; distinguish Basic, Bearer, and form login.
3. Inspect the HTTP headers actually sent. `@WithMockUser` does not generate headers automatically.
4. Check which `SecurityFilterChain` the request matches, and whether there are multiple matchers/`@Order` annotations.
5. If using JWT, verify the real decoder, keys, and validators; if using opaque tokens, inspect the introspection endpoint.
6. If using client sessions, check that cookies are preserved across requests.
7. Finally inspect the controller/service, because an unauthenticated request may never reach business logic.

Never temporarily set `permitAll()`, disable filters, or return a fake principal to "fix" an integration test if the goal is to verify real authentication.

## 13. Design Layered Test Suites Instead of Forcing Everything Into One Test

For a Spring Security Testing module, tests can be organized into layers:

- **Unit/security policy tests:** `@WithMockUser`, `jwt()`, `mockJwt()`, mocked services; fast execution, verifying application-layer rules/claims.
- **MVC/WebFlux slices:** `@WebMvcTest`/`@WebFluxTest` with `@Import`ed security configuration; verifying controllers, filters, and HTTP mappings in-process.
- **Full-context HTTP tests:** `@SpringBootTest(RANDOM_PORT)` with `TestRestTemplate` or `WebTestClient.bindToServer()`; verifying real HTTP, entry points, authentication, authorization, and headers.
- **External dependency integration:** WireMock/Testcontainers or a test Authorization Server; verifying tokens, DB, OAuth2/OIDC protocols, and outbound requests.
- **Real staging/end-to-end systems:** verifying deployed components and specific integration environments with controlled accounts/test data.

At each layer, state **which end is real and which end is a fixture**. For example, "real HTTP server with an in-memory user store" is far more accurate than "verified the entire IAM system."

### 13.1. Minimum verification matrix for handoff

| Test | Client type | Credentials | Expected | Proof |
| --- | --- | --- | --- | --- |
| Public GET | `TestRestTemplate` | None | `200` | Public route |
| Protected GET anonymous | `TestRestTemplate` | None | `401` | Authentication entry point |
| Protected GET wrong password | `TestRestTemplate` | Invalid Basic | `401` | Real password authentication |
| Protected GET missing authority | `TestRestTemplate` | Valid Basic, wrong scope | `403` | Authorization rule |
| Protected GET with authority | `TestRestTemplate` | Valid Basic, right scope | `200` + principal | Authentication + controller |
| POST missing CSRF | Real HTTP client | Valid Basic, missing CSRF | `403` | CSRF filter active |
| Reactive GET with valid scope | `WebTestClient.bindToServer` | Valid Basic | `200` | Reactive chain over HTTP |
| JWT signed by untrusted key | Real HTTP client | Bearer JWS | `401` | Signature verification with real decoder |
| Signed JWT, missing scope | Real HTTP client | Bearer JWS | `403` | Authenticated, blocked by authorization |

## 14. Hands-on Practice

1. Create a Spring MVC application with `/api/public` and `/api/reports/{id}` as in section 3. Configure HTTP Basic and the `SCOPE_reports.read` authority.
2. Write `@SpringBootTest(webEnvironment = RANDOM_PORT)`, injecting `@LocalServerPort` and `TestRestTemplate`. Do not use a fixed port.
3. Create `TestAccounts` using `InMemoryUserDetailsManager` with Alice having the required authority and Bob lacking it. Test `200/401/403`, wrong password, and assert the response body returns the correct username.
4. Try adding `@WithMockUser` onto a method sending an HTTP request **without a Basic header**. Explain why the server still treats the request as anonymous.
5. Create a `POST` endpoint and verify that missing CSRF is rejected. If you want to verify a successful `POST`, fetch the CSRF token/cookie following the application's real protocol.
6. Repeat the tests in an independent WebFlux application using `WebTestClient.bindToServer().baseUrl("http://localhost:" + port)` and `headers(h -> h.setBasicAuth(...))`.
7. If using JWT, use a test profile configuring a real decoder with a test public key, and generate validly and invalidly signed compact JWS tokens. Verify `200`, `401`, and `403` over HTTP; do not use `mockJwt()` in signature verification cases.
8. If an endpoint writes to a database, create a record via HTTP and read it back after the response. Ensure you do not rely on `@Transactional` rollback on the JUnit thread; clean up data after each test.

**Completion criteria:** You have a test suite that genuinely starts the server on a random port, uses an HTTP client to send credentials over the network, verifies authentication/authorization outcomes and response headers/bodies, and accurately explains the boundary with `spring-security-test` in-process helpers and mocked dependencies.

## References

- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, `RANDOM_PORT`, HTTP clients, context, and transaction notes.
- [Spring Boot — TestRestTemplate](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.with-running-server): calling the embedded server and handling error responses.
- [Spring Security — MockMvc Security Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): `MockMvc` setup and request post-processors.
- [Spring Security — WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `bindToApplicationContext(...).apply(springSecurity())`.
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and `ServerHttpSecurity`.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): why state-changing requests need CSRF protection.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): Bearer tokens and real `JwtDecoder`.
