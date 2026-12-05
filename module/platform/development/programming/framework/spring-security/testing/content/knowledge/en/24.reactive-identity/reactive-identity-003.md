# @WithMockUser in a Test Suite with Proper Reactive Infrastructure

> **Chapter:** Reactive Identity  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Scope:** Testing authentication, authorization, and HTTP protection using `spring-security-test` in Spring WebFlux applications. Focuses on how `@WithMockUser` works with Spring TestContext, `ReactiveSecurityContextHolder`, `SecurityWebFilterChain`, `WebTestClient`, and Reactive Method Security; compares with MockMvc/Servlet and JWT/OAuth2/OIDC helpers.

## 1. Why Does @WithMockUser Need Proper Reactive Infrastructure?

In Servlet applications, we commonly see `SecurityContextHolder` store the `SecurityContext` bound to the thread handling the HTTP request. However, in WebFlux, a single request may cross multiple threads during asynchronous processing. **Reactor Context**, bound to the subscription flow, is where Spring Security Reactive propagates authentication information through the pipeline. The component that reads this context is `ReactiveSecurityContextHolder`.

`@WithMockUser` helps test an authenticated user without performing a login. However, merely putting the annotation on a JUnit method does not guarantee the WebFlux request will see that user. The test needs three proper components:

1. **Spring TestContext together with Spring Security Test support** processes `@WithMockUser` and prepares the `SecurityContext` for the test, including integration with Reactor Context during reactive testing.
2. **A WebFlux application context** containing the controllers/services and the `SecurityWebFilterChain` configuration used by the application.
3. **`WebTestClient` integrated with Spring Security** when bound to the application context; requests must pass through web filters and connect with the test's mocked authentication information.

If any of these links is missing, the test may return `401` even with `@WithMockUser`, or return `200` because the filter chain was not applied, creating a false impression that authorization was verified.

### 1.1. Processing Flow in the Test

```mermaid
flowchart TD
    A["JUnit + Spring TestContext"] --> B["@WithMockUser<br/>sets Authentication for the test"]
    B --> C["Spring Security Test<br/>Reactor Context integration"]
    D["WebTestClient<br/>bindToApplicationContext"] --> E["springSecurity() configurer"]
    C --> E
    E --> F["Real SecurityWebFilterChain"]
    F --> G["AuthorizationWebFilter / CSRF / WebFilters"]
    G --> H{"Is the request allowed?"}
    H -->|No| I["401 / 403 / redirect per config"]
    H -->|Yes| J["Controller / handler"]
    J --> K["ReactiveSecurityContextHolder<br/>reads Authentication"]
```

**Limitation:** `@WithMockUser` supplies an already-authenticated `Authentication`. It does not check whether `ReactiveUserDetailsService` finds the user, whether the password is correct, whether HTTP Basic reads credentials, whether a JWT has a valid signature, or whether an OIDC provider authenticates the user. Those parts require separate tests with real requests/tokens and authentication beans.

## 2. Three Types of Context to Distinguish

| Concept | In Servlet | In Reactive WebFlux |
| --- | --- | --- |
| Request flow | Servlet filters and `DispatcherServlet` | Web filters and `DispatcherHandler` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Reading SecurityContext during request handling | `SecurityContextHolder` | `ReactiveSecurityContextHolder.getContext()` |
| HTTP test client | `MockMvc` | `WebTestClient` |
| Setting mocked principal per request | `user()`, `jwt()`, `oauth2Login()` | `mockUser()`, `mockJwt()`, `mockOAuth2Login()` |
| Setting principal via annotation | `@WithMockUser` with Spring Security Test | `@WithMockUser` with Spring Security Test's Reactor Context support |
| Method security | `@EnableMethodSecurity` | `@EnableReactiveMethodSecurity` |

A `Mono<T>` does not execute its entire work immediately when the method is called; logic executes upon subscription. Reactor Context is bound to that subscription process, not a global variable in the JVM.

Therefore, in reactive services/handlers, avoid patterns like:

```java
// DO NOT use as a reliable identity source inside a WebFlux pipeline:
Authentication auth = SecurityContextHolder.getContext()
    .getAuthentication();
```

Replace with reactive context access:

```java
Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
}
```

If there is no `SecurityContext` in Reactor Context yet, `getContext()` may complete empty; design endpoints/authorization to handle the unauthenticated state. Just because `SecurityContextHolder` is populated on the test thread does not mean every asynchronous operation carries the same identity. Custom threads created outside Reactor, such as `CompletableFuture.supplyAsync(...)`, do not automatically inherit Reactor Context.

## 3. Dependencies and Minimal WebFlux Integration Test Suite

Gradle example using the corresponding starters (combining Spring Boot/Spring Security versions compatible with the project):

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

The application must run on **WebFlux** in this example. If the Servlet MVC starter is accidentally added and Boot chooses to run on Servlet, `WebTestClient` may still work in some cases, but it is no longer a test of the Reactive `SecurityWebFilterChain` as intended by this lesson.

### 3.1. Real SecurityWebFilterChain Under Verification

Illustrative API design:

- `GET /api/public`: anyone can call.
- `GET /api/me`: must be authenticated, returns the name from `ReactiveSecurityContextHolder`.
- `GET /api/reports`: requires `ROLE_ANALYST`.
- `POST /api/reports`: requires `ROLE_ANALYST` **and** a valid CSRF token because the example keeps default CSRF.

```java
@Configuration
class ReactiveApiSecurity {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/public").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/reports")
                    .hasRole("ANALYST")
                .pathMatchers(HttpMethod.POST, "/api/reports")
                    .hasRole("ANALYST")
                .anyExchange().authenticated())
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .build();
    }
}
```

Here `formLogin` is disabled so that an anonymous case on an endpoint requiring authentication returns `401 Unauthorized` via HTTP Basic. Applications using form login or `oauth2Login` may return a `302` redirect instead of `401`, depending on the entry point. Tests must be based on the actual configuration.

CSRF **is kept enabled**, so a `POST` without a token will be blocked even when the user is authenticated and has the appropriate role. Do not disable CSRF just to make a test pass. If a stateless application only accepts Bearer tokens via header and has a valid reason to disable CSRF, test that exact application policy.

### 3.2. Controller Reading Identity from Reactor Context

```java
record CreateReportRequest(String title) {}

@Service
class ReportWriter {
    Mono<Void> save(String title) {
        // Repository/service integration point in a real application.
        return Mono.empty();
    }
}

@RestController
@RequestMapping("/api")
class ReportsController {
    private final ReportWriter writer;

    ReportsController(ReportWriter writer) {
        this.writer = writer;
    }

    @GetMapping("/public")
    Mono<Map<String, String>> publicInfo() {
        return Mono.just(Map.of("message", "public"));
    }

    @GetMapping("/me")
    Mono<Map<String, String>> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(authentication ->
                Map.of("username", authentication.getName()));
    }

    @GetMapping("/reports")
    Mono<Map<String, String>> reports() {
        return Mono.just(Map.of("result", "visible"));
    }

    @PostMapping("/reports")
    Mono<ResponseEntity<Void>> create(
            @RequestBody Mono<CreateReportRequest> body) {
        return body
            .flatMap(request -> writer.save(request.title()))
            .thenReturn(ResponseEntity.noContent().build());
    }
}
```

The `ReportWriter` stub uses `Mono.empty()` so the sample code is self-contained; in a real application, replace it with asynchronous persistence. When testing denied flows, mock this class to prove **there are no side effects** if the WebFilter blocks the request.

### 3.3. Properly Configuring WebTestClient

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveIdentitySecurityIT {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .build();
    }
}
```

This is the base test class for the test methods in the following section. `@SpringBootTest` loads the application context, `bindToApplicationContext` allows WebTestClient to invoke WebFlux handlers in the test suite, and `springSecurity()` connects the security WebFilters to the test. No real HTTP port needs to be opened.

Common static imports:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.mockito.Mockito.*;
```

You can replace the qualified call `SecurityMockServerConfigurers.springSecurity()` with `springSecurity()` once statically imported. The test/annotation classes belong to `org.springframework.boot.test.context.SpringBootTest`, `org.junit.jupiter.api`, `org.springframework.test.web.reactive.server.WebTestClient`, and `org.springframework.security.test.context.support.WithMockUser`.

## 4. @WithMockUser Test Suite for Allowed, Denied, and Reading Identity

Add the following test methods to `ReactiveIdentitySecurityIT`. These methods run inside Spring TestContext with a listener processing `@WithMockUser`.

### 4.1. User with Role Is Allowed to Call the API

```java
@Test
@WithMockUser(username = "lan", roles = "ANALYST")
void analystCanReadReports() {
    client.get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.result").isEqualTo("visible");
}
```

The annotation creates an authenticated `Authentication` with username `lan` and authority `ROLE_ANALYST`. Spring Security authorizes `hasRole("ANALYST")` by checking for `ROLE_ANALYST` (with the default role prefix). The test does not need to supply a password or an HTTP Basic header.

### 4.2. Missing Role Must Be Denied

```java
@Test
@WithMockUser(username = "minh", roles = "VIEWER")
void authenticatedViewerIsForbidden() {
    client.get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isForbidden();
}
```

The user is authenticated but lacks `ROLE_ANALYST`, so they receive `403`. Always include both **allowed** and **denied** tests; a test suite with only `403` assertions can pass even if the configuration accidentally blocks everyone.

### 4.3. Without @WithMockUser: Testing Anonymous Access

```java
@Test
void anonymousIsUnauthorized() {
    client.get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void publicRouteDoesNotRequireLogin() {
    client.get()
        .uri("/api/public")
        .exchange()
        .expectStatus().isOk();
}
```

The `401` result depends on the HTTP Basic configuration and disabling form login in the example. If the real configuration uses a browser and login redirect, check for `302` and the target URL instead of forcing `401`.

### 4.4. Handler Reads Correct Username from ReactiveSecurityContextHolder

```java
@Test
@WithMockUser(username = "hoa", roles = "ANALYST")
void reactiveContextContainsMockIdentity() {
    client.get()
        .uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("hoa");
}
```

This is direct proof that the mocked identity flows from Spring Security Test through WebTestClient/WebFilter into the controller's Reactor Context. If a controller reads `SecurityContextHolder.getContext()` from a ThreadLocal, the test may produce unstable results when the pipeline switches schedulers; use the Reactive API.

### 4.5. Do Not Conflate Roles and Authorities

These two annotations have different meanings:

```java
@WithMockUser(roles = "ANALYST")
// Authority: ROLE_ANALYST

@WithMockUser(authorities = "SCOPE_reports:read")
// Authority: SCOPE_reports:read
```

If the filter uses `hasAuthority("SCOPE_reports:read")`, the `ROLE_ANALYST` role is not automatically equivalent. If the application has a converter mapping JWT claims or OIDC roles to authorities, `@WithMockUser` **does not run that converter**; it only provides the specified list of authorities. To test the converter, write a separate test for the corresponding JWT/OAuth2 processing path.

## 5. CSRF in Reactive Tests: @WithMockUser Does Not Replace CSRF Tokens

An authenticated user is not necessarily allowed to send a POST. With Spring Security WebFlux's default configuration, CSRF protects state-changing HTTP methods. In the example, `POST /api/reports` requires both the role and CSRF.

### 5.1. Valid Role but Missing CSRF → 403, Service Not Called

Add a mock for the dependency to the test class:

```java
@MockitoBean
ReportWriter writer;
```

`@MockitoBean` is available in Spring Framework 6.2+; older Spring Boot projects can use `@MockBean` accordingly. Use whichever fits the deployed version.

```java
@Test
@WithMockUser(username = "lan", roles = "ANALYST")
void writeWithoutCsrfIsForbidden() {
    client.post()
        .uri("/api/reports")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"title\":\"weekly\"}")
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(writer);
}
```

The WebFilter checking CSRF rejects the request before the controller calls `ReportWriter`. Thus, the test verifies both the HTTP status and that no business side effect occurred.

### 5.2. Valid Role and Valid CSRF → Proceeds

```java
@Test
@WithMockUser(username = "lan", roles = "ANALYST")
void writeWithCsrfIsAccepted() {
    when(writer.save("weekly")).thenReturn(Mono.empty());

    client.mutateWith(csrf())
        .post()
        .uri("/api/reports")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"title\":\"weekly\"}")
        .exchange()
        .expectStatus().isNoContent();

    verify(writer).save("weekly");
}
```

`csrf()` is a helper from `SecurityMockServerConfigurers`: it creates a valid CSRF token for the request in the test infrastructure. It does not prove that a real browser receives the token from a cookie/form and sends back the right header; if that contract needs verification, add an integration test over real HTTP.

Do not omit `csrf()` from negative tests just because missing a role also returns `403`: the rejection order may cause the test to only hit the CSRF layer without actually testing authorization. To test **missing role** on a POST, send a valid CSRF token and use `roles = "VIEWER"`; to test **missing CSRF**, send a sufficient role and omit the token.

## 6. How Do @WithMockUser, mockUser(), and mockAuthentication() Differ?

| Technique | Scope of Identity Placement | When to Use | What It Does Not Verify |
| --- | --- | --- | --- |
| `@WithMockUser` on test method | Identity for one test method via TestContext | HTTP or Reactive Method Security tests with the same identity | Passwords, authentication providers, real JWT/OIDC login |
| `@WithMockUser` on class | Default for multiple tests in the class | Multiple tests sharing a permission group | Real anonymous access unless overridden |
| `client.mutateWith(mockUser("lan"))` | WebTestClient with identity attached for requests from the mutated client | Testing multiple users in the same method, per-client setup | Real HTTP login |
| `mockAuthentication(authentication)` | Supplies a custom-built `Authentication` | Custom principal, custom authorities, or test-specific token | The provider that created that authentication |
| `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()` | Mocks JWT/OAuth2/OIDC state for tests | Authorization/controllers matching real principal types | Token signatures, bearer decoder, or OAuth2/OIDC callbacks |

Example test comparing two identities in the same method:

```java
@Test
void perRequestMockUserMakesAuthorizationClear() {
    client.mutateWith(mockUser("lan").roles("ANALYST"))
        .get().uri("/api/reports")
        .exchange().expectStatus().isOk();

    client.mutateWith(mockUser("minh").roles("VIEWER"))
        .get().uri("/api/reports")
        .exchange().expectStatus().isForbidden();
}
```

`mockUser()` belongs to `SecurityMockServerConfigurers`, serving a similar purpose to `@WithMockUser` but configured directly on `WebTestClient`. The test above needs no annotations; using mutators makes it clear which identity belongs to each request group. Using both annotations and mutators simultaneously makes it harder for readers to see which identity source is active; prefer one approach per objective.

### 6.1. Using @WithAnonymousUser When Annotation Is at Class Level

```java
@WithMockUser(roles = "ANALYST")
class ReportsSecurityTests {

    @Test
    void allowedForDefaultUser() {
        // WebTestClient bound to reactive application context...
    }

    @Test
    @WithAnonymousUser
    void anonymousOverridesClassUser() {
        // Request to endpoint requiring login is denied.
    }
}
```

`@WithAnonymousUser` lets you test an anonymous request even when `@WithMockUser` is at the class level. This snippet only shows the annotation structure; to execute it, define `WebTestClient` and concrete assertions as in section 4.

### 6.2. Timing of SecurityContext Creation in the Test Lifecycle

`@WithMockUser` is applied by default before the test method on the `TEST_METHOD` event; the context can be available inside `@BeforeEach`. If you need the context created **after** `@BeforeEach` initialization, you can use:

```java
@Test
@WithMockUser(
    username = "lan",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void testWithIdentityEstablishedJustBeforeInvocation() {
    // ...
}
```

Only change the timing when there is a genuine lifecycle need. Do not use this to hide context propagation bugs or asynchronous race conditions. Spring Security Test must be registered in Spring TestContext; if you configure `@TestExecutionListeners` with a mode that replaces all default listeners, you may accidentally remove the listener that creates SecurityContext or integrates Reactor.

## 7. Reactive Method Security: Testing Mono/Flux with StepVerifier

Beyond HTTP filters, Spring Security can check permissions at the service layer. In a WebFlux application, enable:

```java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {
}
```

Example service protecting a read operation:

```java
@Service
class ReportSummaryService {

    @PreAuthorize("hasAuthority('SCOPE_reports:read')")
    public Mono<String> readSummary() {
        return Mono.just("Quarterly summary");
    }
}
```

In Spring TestContext with Reactor Context test integration, `@WithMockUser` can supply `Authentication` to publishers subscribed in tests:

```java
@SpringBootTest
class ReportSummarySecurityIT {

    @Autowired
    ReportSummaryService service;

    @Test
    @WithMockUser(authorities = "SCOPE_reports:read")
    void allowedWhenScopeMatches() {
        StepVerifier.create(service.readSummary())
            .expectNext("Quarterly summary")
            .verifyComplete();
    }

    @Test
    @WithMockUser(roles = "ANALYST")
    void forbiddenWhenOnlyRoleIsPresent() {
        StepVerifier.create(service.readSummary())
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
```

This test verifies **actual method security** and distinguishes authority `SCOPE_reports:read` from `ROLE_ANALYST`. It does not verify the WebFlux HTTP status itself because there is no `WebTestClient` request. An `AccessDeniedException` in the pipeline does not automatically mean HTTP `403` without WebFlux exception translation and real response handling.

Note the condition for reliable evidence: the service bean must be Spring-managed for `@PreAuthorize` to be applied; do not use `new ReportSummaryService()` and assume Spring AOP will intercept it. If a test does not use the Spring Extension/TestContext, `@WithMockUser` standing alone does not guarantee a reactive security context for the publisher.

### 7.1. Checking Reactor Context with StepVerifier

When you need to observe the identity directly:

```java
@Test
@WithMockUser(username = "lan")
void securityContextAvailableDuringReactiveSubscription() {
    Mono<String> currentName =
        ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);

    StepVerifier.create(currentName)
        .expectNext("lan")
        .verifyComplete();
}
```

The example assumes the test class integrates Spring Security Test with Reactor Context. It does not prove HTTP endpoint permissions, only verifying that authentication info exists in Reactor Context when the publisher is subscribed. This is a good diagnostic probe when method security tests behave unexpectedly.

## 8. When Can a WebFlux Slice Test Be Misleading?

`@WebFluxTest(ReportsController.class)` loads a **web slice**, rather than the entire application context. It may not automatically load the `ReactiveApiSecurity` configuration defined by the application, or it may have different security defaults from production. When testing authorization, ensure the right chain is verified:

```java
@WebFluxTest(controllers = ReportsController.class)
@Import(ReactiveApiSecurity.class)
class ReportsWebFluxSliceTest {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    ReportWriter writer;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .build();
    }

    @Test
    @WithMockUser(roles = "ANALYST")
    void authorizedReaderCanCallReports() {
        client.get().uri("/api/reports")
            .exchange().expectStatus().isOk();
    }
}
```

This is a fast option to test the controller and imported chain. If the real security configuration has multiple WebFilters, a `ReactiveAuthenticationManager`, custom authorization logic, or beans created by other auto-configurations, `@SpringBootTest` is better suited for full integration testing.

In some cases, a WebFlux slice has security defaults that are not the application's real policy. Having a test return `401` or `403` is not enough to prove the desired role matcher is active; include a `200` case with the right role, a `403` case with the wrong role, and verify that the right chain is loaded.

### 8.1. Do Not Confuse bindToApplicationContext with bindToServer

`WebTestClient.bindToApplicationContext(context)` calls the application through the context-integrated test harness. Mutators like `mockUser()` and the `@WithMockUser` annotation are supported by Spring Security test integration here.

`WebTestClient.bindToServer()` calls a real HTTP server over the network. A `@WithMockUser` created **in the JUnit process** is not automatically sent to the HTTP server as credentials. If the server is in another process or requests cross a network connector, the test must send headers/cookies/tokens over the real protocol and test the corresponding authentication mechanism.

Even when the test server runs in the same JVM on a random port, do not assume Spring TestContext on the test thread will automatically propagate `SecurityContext` across an HTTP connection. Use `@WithMockUser` properly for context-bound tests or method security; use HTTP Basic, session login, Bearer tokens, or the test server's configured mechanism if you want to verify the network boundary.

## 9. Watch Out for JWT, OAuth2/OIDC, and Custom Identities

When an application uses multiple authentication types, principal types and authority creation differ:

| Test Goal | Suitable Technique | Limitation |
| --- | --- | --- |
| HTTP role rule with authenticated identity | `@WithMockUser(roles = "ANALYST")` or `mockUser()` | Does not test how login supplies roles |
| JWT claims/authorities used by controller | `mockJwt()`, can set specific claims/authorities | Does not decode Bearer tokens or verify signatures |
| Real Bearer JWT must be verified | Send `Authorization: Bearer <signed JWT>`, use real `ReactiveJwtDecoder` and test JWKS | Requires key fixture/test IdP; do not use `mockJwt()` to conclude valid signatures |
| OAuth2 login principal in WebFlux | `mockOAuth2Login()` and customized principal | Does not run authorization-code redirect and token exchange |
| OIDC principal with ID Token claims in controller | `mockOidcLogin()` with appropriate `OidcUser` | Does not verify OIDC ID Token or real callbacks |
| Username/password authentication | Appropriate HTTP Basic header or form login, real `ReactiveUserDetailsService` and password encoder, dependencies mocked | `@WithMockUser` skips password checking |

A JWT-only resource server may have an endpoint permitted when a test attaches `@WithMockUser`, even though production requires a Bearer token and rejects requests without a token. This **does not mean the filter chain is disabled**: the annotation pre-supplied an Authentication for the test. Therefore, always pair two test groups: **authorization tests with mocked principals** and **authentication tests over the real protocol**.

If application code casts the principal to `Jwt`, `OidcUser`, or a custom principal, `@WithMockUser` creates a `User`-type principal by default and can cause type errors. Use the appropriate helper (`mockJwt()`, `mockOidcLogin()`, or custom authentication), and also have unit/integration tests confirming that mappers/converters produce the real principal.

## 10. Common Errors and Troubleshooting

| Symptom | Cause to Check | How to Handle |
| --- | --- | --- |
| Has `@WithMockUser` yet HTTP still returns `401` | `WebTestClient` has not applied `springSecurity()`; test does not run with Spring TestContext; client calls external server | Bind to application context, enable test integration, or send real credentials over HTTP |
| Test returns `200` for user lacking permission | No real `SecurityWebFilterChain`, test binds directly to controller, wrong route matcher | Load the real chain; include both valid/invalid role tests |
| `@PreAuthorize` does not block Mono | `@EnableReactiveMethodSecurity` not enabled or bean bypasses Spring proxy | Enable method security, use bean from context |
| StepVerifier does not see identity | Missing Reactor Context test listener/integration, subscription outside test scope, context lost at custom async boundary | Check Spring Security Test and how subscription is performed |
| Right role yet POST returns `403` | Missing CSRF token | Use `mutateWith(csrf())` for authorization tests and keep a separate missing-CSRF test |
| Wrong role yet POST also returns `403` | Request was already blocked by CSRF first | Add valid CSRF when testing specifically for missing role |
| `roles = "ADMIN"` does not match `hasAuthority("ADMIN")` | Role generates authority `ROLE_ADMIN` | Set `authorities = "ADMIN"` or align the policy consistently |
| Reactive code reads user in test but fails in production | Relying on `SecurityContextHolder` ThreadLocal instead of Reactor Context | Switch to `ReactiveSecurityContextHolder` or an appropriate argument resolver |
| JWT test passes yet invalid-signature token is accepted | Used `mockJwt()` or `@WithMockUser` | Add tests with real signed Bearer tokens + decoder/JWKS |
| WebFlux slice passes yet full integration fails | Slice misses custom filters, managers, or security config | Import the right config or use full-context integration |
| `@WithMockUser` does not apply in `@BeforeEach` as expected | Non-default `setupBefore`; customized test lifecycle | Check listeners and TEST_METHOD/TEST_EXECUTION timing |

To diagnose permission errors, you can enable DEBUG logging for `org.springframework.security` in the test environment to inspect filter chains and authorization decisions; avoid logging raw access tokens, session cookies, and sensitive information. When results are unexpected, check which `SecurityWebFilterChain`, `SecurityContext`, and principal type the test is actually using.

## 11. Practice Exercise

Build a Spring WebFlux application with the four endpoints from section 3 and write a test suite per these requirements:

1. Load the Reactive application context with `SecurityWebFilterChain`, integrating `WebTestClient` using `springSecurity()`.
2. Use `@WithMockUser(username = "lan", roles = "ANALYST")` to call `GET /api/me` and `GET /api/reports`; verify body, status, and username from Reactor Context.
3. Use `@WithMockUser(roles = "VIEWER")` for `GET /api/reports`, verifying `403`; remove the annotation to verify anonymous `401`.
4. For `POST /api/reports`, test two separate rejection reasons: right role but missing CSRF, and valid CSRF but missing role. The success case must prove `ReportWriter.save(...)` was called.
5. Change one test to `mockUser("lan").roles("ANALYST")` to see identity attached to `WebTestClient`; add a test passing two different identities in the same method.
6. Enable `@EnableReactiveMethodSecurity` and protect a service with `@PreAuthorize("hasAuthority('SCOPE_reports:read')")`; use `StepVerifier` to test allowed/denied cases.
7. Add a Bearer JWT test using `mockJwt()` and a decoder test with a real token to demonstrate the exact difference in verification scope.
8. Try switching the client from `bindToApplicationContext` to `bindToServer` and explain why the JUnit annotation does not automatically create an identity over the network.

**Passing criteria:** The test suite has at least one allowed result and one denied result against the real chain, does not omit CSRF, does not rely on ThreadLocal to carry identity across a Reactor pipeline, and clearly distinguishes what is mocked by `@WithMockUser` versus what is verified via HTTP Basic, JWT, or OAuth2/OIDC.

**Remember:** `@WithMockUser` is a useful tool for placing a pre-built `Authentication` in a WebFlux test suite, provided Spring Security Test, Reactor Context, and `WebTestClient` are wired together properly. It helps prove **authorization and Reactive behavior once an identity is present**, whereas the mechanism that **constructs an identity from real credentials/tokens** must be tested using real requests and authentication components.
