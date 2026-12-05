# The Roles of `spring-security-test`, `spring-test`, and the Test Runner

When testing Spring Security, an HTTP test typically requires **three cooperating tool layers**: the test runner executes the test; `spring-test` builds the Spring environment and simulates HTTP calls; `spring-security-test` creates identities, authorities, and security conditions to verify access rules. If one layer is missing or wired incorrectly, the test may run without going through the protection mechanisms that the real application uses.

This content belongs to the **Dependencies and Versions** chapter of **SPRING_SECURITY_TESTING**: verifying authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** and **Reactive** applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC scenarios.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the responsibility boundaries of `spring-test`, `spring-security-test`, application Spring Security, and JUnit Jupiter.
2. Choose the right dependencies for Spring Boot 3.x, Spring Boot 4.x, or non-Boot Spring projects; understand why you should not assign arbitrary versions to individual libraries.
3. Set up Servlet tests with `MockMvc` and Reactive tests with `WebTestClient`, ensuring the security filter chain actually participates in request processing.
4. Distinguish tests that mock users/JWTs from tests that verify actual login credentials or token signatures.
5. Identify configuration mistakes that cause tests to return unexpected `200`, `401`, `403`, or `302` responses.

## 2. The Big Picture: Who Does What?

```mermaid
flowchart TD
    A[Gradle test / Maven test] --> B[JUnit Platform + Jupiter Engine]
    B --> C[JUnit: @Test, @BeforeEach, assertions]
    C --> D[Spring TestContext + SpringExtension]
    D --> E[MockMvc or WebTestClient]
    F[spring-security-test: mock user / JWT / CSRF] --> E
    E --> G[SecurityFilterChain or SecurityWebFilterChain]
    G --> H[Controller, service, and method security]
    H --> I[HTTP response / exception]
    I --> C
```

| Component | Primary Role | Typical Examples | Cannot Do on Its Own |
|---|---|---|---|
| `org.springframework:spring-test` | TestContext, creating and reusing `ApplicationContext`, Servlet API mocks, `MockMvc`, `WebTestClient`, Spring test utilities | `SpringExtension`, `@ContextConfiguration`, `MockMvc` | Does not itself provide Spring Security's `@WithMockUser`, `jwt()`, `csrf()` |
| `org.springframework.security:spring-security-test` | Testing support specific to Spring Security: creating `SecurityContext`, principal, authorities, CSRF, and security request/response matchers | `@WithMockUser`, `user()`, `jwt()`, `mockJwt()`, `authenticated()` | Does not replace the application's filters/security configuration; does not run tests |
| `spring-security-config` and `spring-security-web` (or corresponding modules) | Configuring and executing authentication, authorization, and Servlet/Reactive filters in the application | `SecurityFilterChain`, `SecurityWebFilterChain`, `@EnableMethodSecurity` | Does not provide all mocking and test-running tools |
| JUnit Platform + Jupiter Engine | Discovering, scheduling, and executing tests; invoking lifecycle callbacks, reporting results | `@Test`, `@BeforeEach`, `@ParameterizedTest` | Does not build a Spring context or attach a security identity without Spring integration |
| `spring-boot-starter-test` | Aggregates common testing dependencies managed by the Boot version | JUnit Jupiter, assertion libraries, mocking, and Boot test support | Should not be assumed to automatically include the full `spring-security-test` API |
| Mockito, AssertJ, Reactor Test (when needed) | Mocking collaborators, expressing test assertions, testing asynchronous streams | `Mockito`, `assertThat`, `StepVerifier` | Does not replace testing the actual security filter chain |

**Rule of thumb:** JUnit decides *when the test runs*; `spring-test` provides *the environment and system invocation channel*; `spring-security-test` provides *security test data and tools*; the application's Spring Security decides *whether to allow the request or not*.

## 3. `spring-test`: The Foundation for Spring and HTTP Testing

### 3.1. Spring TestContext Framework

TestContext manages the Spring-based test lifecycle: loading configuration, creating the `ApplicationContext`, injecting beans into the test class, managing test transactions when configured appropriately, and **caching contexts** across tests with compatible configurations. For JUnit Jupiter, the bridge is `SpringExtension`.

```java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = TestConfiguration.class)
class ExampleSpringTest {
    @Autowired
    SomeService service;

    @Test
    void serviceIsAvailable() {
        assertNotNull(service);
    }
}
```

Spring Boot's `@SpringBootTest`, `@WebMvcTest`, and `@WebFluxTest` already include the corresponding Spring TestContext/JUnit Jupiter support; normally you do not need to add `@ExtendWith(SpringExtension.class)` for them. This is **a connector between the test runner and the Spring context**, not a user-mocking mechanism.

### 3.2. `MockMvc` for Servlet / Spring MVC

`MockMvc` resides in `spring-test` and dispatches requests through the Spring MVC infrastructure (including `DispatcherServlet`) **without starting an HTTP server**. It can execute `Filter`s and assert statuses, headers, JSON bodies, and handlers. To verify security, `MockMvc` must be wired with the **Spring Security filter chain**.

Example when manually creating `MockMvc` from a `WebApplicationContext`:

```java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

// context is a WebApplicationContext with Spring MVC and Security configured.
MockMvc mvc = webAppContextSetup(context)
        .apply(springSecurity())
        .build();
```

`springSecurity()` here is an API **from `spring-security-test`**. It integrates `FilterChainProxy` and the security context handler with `MockMvc`. If you only call `MockMvcBuilders.standaloneSetup(controller).build()`, you **do not automatically get** the full security filter chain and cannot use that test's status to conclude that the endpoint is protected.

In Spring Boot, `@AutoConfigureMockMvc` or `@WebMvcTest` can set up `MockMvc` and the filters detected in the context; you still need to verify that the intended `SecurityFilterChain` is actually loaded. Test slices only load part of the configuration and therefore may differ from a full `@SpringBootTest`.

### 3.3. `WebTestClient` for Reactive / Spring WebFlux

`WebTestClient` also belongs to the Spring testing API. It can bind to a controller, an `ApplicationContext`, or connect via HTTP to a running server. With WebFlux, it executes requests through a chain of Reactive `WebFilter`s; if the test needs to verify security, the `SecurityWebFilterChain` and the client's security integration configuration must be applied.

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

// context is the ApplicationContext of a WebFlux application with Spring Security.
WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

When using Spring Boot WebFlux with `@SpringBootTest` and `@AutoConfigureWebTestClient`, Boot can pre-configure the corresponding client. `WebTestClient` is not only for Reactive: it can also test a Spring MVC application via an adapter or send real HTTP requests to a server. Therefore, distinguish between **the client type used in the test** and **the Servlet/Reactive stack of the application under test**.

## 4. `spring-security-test`: Creating Controlled Security Scenarios

This library provides utilities to focus on testing **policies** without needing to call a login server, build a session, or sign a JWT for every test.

| Testing Need | Typical Tools | Meaning |
|---|---|---|
| Run a test method with a mocked user | `@WithMockUser`, `@WithAnonymousUser`, `@WithUserDetails`, `@WithSecurityContext` | Prepares `SecurityContext` via the Spring TestContext integration mechanism |
| Create a user per Servlet request | `SecurityMockMvcRequestPostProcessors.user()` | Creates a principal and authorities for a `MockMvc` request |
| Attach CSRF to a Servlet request | `csrf()`, `csrf().useInvalidToken()` | Tests the CSRF protection filter with a valid/invalid token |
| Simulate Bearer authentication | Servlet `jwt()`, `opaqueToken()`; Reactive `mockJwt()`, `mockOpaqueToken()` | Creates the corresponding authentication to test authorization |
| Simulate OAuth2 Login/OIDC Login | Servlet `oauth2Login()`, `oidcLogin()`; Reactive `mockOAuth2Login()`, `mockOidcLogin()` | Tests the application when an OAuth2/OIDC principal is already authenticated |
| Verify security results in `MockMvc` | `authenticated()`, `unauthenticated()` | Checks authentication state when SecurityContext is properly integrated |

### 4.1. `@WithMockUser` and `SecurityContext`

```java
@Test
@WithMockUser(username = "linh", roles = "ADMIN")
void adminCanReadReports() throws Exception {
    mvc.perform(get("/api/reports"))
       .andExpect(status().isOk());
}
```

When Spring TestContext is connected, `@WithMockUser` prepares an authenticated `Authentication` and places it into `SecurityContext` so the code under test sees it. By default, `@WithMockUser` uses username `user` and role `USER`. `roles = "ADMIN"` generates the `ROLE_ADMIN` authority; whereas `authorities = "SCOPE_reports.read"` uses **the exact** authority written, without adding a prefix.

Do not confuse `@WithMockUser` with password verification: this annotation **does not** call a login endpoint, `PasswordEncoder`, identity provider, or password verification mechanism. In scenarios needing a principal populated from application data, `@WithUserDetails` uses a `UserDetailsService` bean; when a custom identity is needed, you can write your own `@WithSecurityContext`.

### 4.2. Creating Per-Request Security Context with `MockMvc`

Suppose the `GET /api/reports` endpoint requires `ROLE_ADMIN` and the API responds with `401` for unauthenticated users using an HTTP Basic/Bearer configuration:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void accessMatrix() throws Exception {
    mvc.perform(get("/api/reports"))
       .andExpect(status().isUnauthorized()); // No identity

    mvc.perform(get("/api/reports").with(user("an").roles("USER")))
       .andExpect(status().isForbidden());    // Logged in but lacking permission

    mvc.perform(get("/api/reports").with(user("binh").roles("ADMIN")))
       .andExpect(status().isOk());           // Sufficient permission
}
```

The results in the example depend on the **specific configuration** of the application; if the application enables form login, an anonymous request may be redirected `302` to the login page. Therefore, do not assume every anonymous endpoint always returns `401`.

### 4.3. CSRF and JWT Are Not the Same Problem

For a `POST /api/reports` endpoint using cookie/session-based authentication with **CSRF enabled**, `spring-security-test` can send a valid or invalid token:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

@Test
void csrfPolicy() throws Exception {
    mvc.perform(post("/api/reports").with(user("binh").roles("ADMIN")))
       .andExpect(status().isForbidden());

    mvc.perform(post("/api/reports")
            .with(user("binh").roles("ADMIN"))
            .with(csrf()))
       .andExpect(status().isCreated());
}
```

`status().isCreated()` assumes the controller returns `201 Created` on success. This test proves the filter processes CSRF according to the current configuration; it **does not** prove the frontend application knows how to obtain and send the token properly. For stateless APIs using Bearer tokens, the CSRF policy may differ and must be tested according to the application's threat model.

When a Resource Server endpoint uses a scope in a JWT, we can mock the JWT identity:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@Test
void reportScopeCanExport() throws Exception {
    mvc.perform(get("/api/export")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
       .andExpect(status().isOk());
}
```

Assuming the `/api/export` endpoint requires `SCOPE_reports.read`. `jwt()` injects the appropriate authentication into the test flow; it **does not** test JWT signature verification, JWK keys, `issuer`, `audience`, or responses from the token-issuing system. To verify the real Bearer token path, send an `Authorization` header and configure a JWT decoder (or intentionally mock a decoder); for E2E, integrate an appropriate identity provider/test issuer.

### 4.4. Reactive Tests with `mockUser()` or `mockJwt()`

In Spring WebFlux, the security context is attached to the **Reactor Context**; do not assume `ThreadLocal SecurityContextHolder` propagates the same way as in Servlet. Mutators from `spring-security-test` supply an appropriate `SecurityContext` for the request flow:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void adminCanReadReactiveReport() {
    client.mutateWith(mockUser("linh").roles("ADMIN"))
          .get().uri("/api/reports")
          .exchange()
          .expectStatus().isOk();
}

@Test
void scopeCanReadReactiveExport() {
    client.mutateWith(mockJwt()
              .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))
          .get().uri("/api/export")
          .exchange()
          .expectStatus().isOk();
}
```

The example assumes `client` is already bound to Spring Security via `.apply(springSecurity())` or an equivalent Boot configuration. For `Mono`/`Flux` streams needing verification of asynchronous processing results outside HTTP, `reactor-test` and `StepVerifier` can be used; those are tools for Reactive streams, not an authentication mocking library.

## 5. Test Runners: JUnit, Maven/Gradle, and SpringExtension

A Spring Security test typically follows this execution chain:

1. **Maven Surefire** (`mvn test`) or the **Gradle Test task** (`gradle test`) starts the test process.
2. **JUnit Platform** discovers tests and delegates to the **Jupiter TestEngine** to run tests written with JUnit Jupiter.
3. **JUnit Jupiter** invokes `@BeforeEach`, `@Test`, `@AfterEach`, conditions, and assertions. It supports extensions via `@ExtendWith`.
4. **`SpringExtension`** connects JUnit to Spring TestContext: creating or reusing contexts, injecting beans, and invoking `TestExecutionListener`s.
5. Spring Security test support picks up annotations such as `@WithMockUser` and prepares the security context; requests travel through `MockMvc`/`WebTestClient` to produce the actual result of the security chain.

For JUnit Jupiter, use `org.junit.jupiter.api.Test` and `@ExtendWith(SpringExtension.class)` when manual Spring integration is needed. The older syntax `@RunWith(SpringRunner.class)` belongs to **JUnit 4**; do not mix both mechanisms unless there is a need to run legacy tests through the Vintage Engine. In Spring Boot projects, Boot's test annotations already include the necessary integration with `SpringExtension`.

With Gradle, a typical JUnit Platform configuration is:

```groovy
tasks.named('test') {
    useJUnitPlatform()
}
```

If running with Maven, the Surefire plugin must be recent enough to support JUnit Platform; use the version managed by the Spring Boot parent/BOM along with the plugin configuration if the project follows Boot. **JUnit is the test runner and testing API; Mockito is an object mocking library**—Mockito should not be treated as a replacement for JUnit or the security test infrastructure.

## 6. Dependency Declarations and Version Management

### 6.1. Spring Boot 3.x Projects (Spring Framework 6.x, Spring Security 6.x)

In a Spring MVC application using Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

`spring-boot-starter-test` brings in common testing infrastructure (including Spring Test support, JUnit, and Mockito/AssertJ per the Boot version); `spring-security-test` is declared separately to provide security helpers. If the application uses WebFlux, replace `spring-boot-starter-web` with `spring-boot-starter-webflux` and test with `WebTestClient`. When using JWT/OAuth2/OIDC types, the application needs the Security OAuth2 modules matching the actual functionality, such as Resource Server and JOSE when JWT processing is required.

The Maven equivalent for the core test dependencies is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 6.2. Spring Boot 4.x Projects (Spring Framework 7.x, Spring Security 7.x)

Spring Boot 4 separates **technology-specific test starters** more clearly. For a Spring MVC application, an illustrative declaration in Gradle Kotlin DSL is:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webmvc")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-starter-webmvc-test")
    testImplementation("org.springframework.boot:spring-boot-starter-security-test")
}

tasks.test {
    useJUnitPlatform()
}
```

With WebFlux, choose `spring-boot-starter-webflux` and `spring-boot-starter-webflux-test` instead of the Web MVC starters above. **`spring-boot-starter-security-test` is the Boot 4.x starter**, providing Security testing infrastructure suited to the Boot ecosystem; the core Spring Security library remains `org.springframework.security:spring-security-test`. When upgrading from Boot 3.x to 4.x, recheck the packages of test auto-configuration annotations because of module organization changes (for example, the locations of `@WebMvcTest` and `@AutoConfigureWebTestClient`). Do not copy Boot 3.x imports into Boot 4.x without verifying.

### 6.3. Non-Boot Spring Framework Projects

Without starters, you generally must explicitly add the corresponding dependency groups:

```kotlin
dependencies {
    testImplementation("org.springframework:spring-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

The snippet above only illustrates **the test dependencies**, assuming the application already has the required `spring-context`, `spring-webmvc` or `spring-webflux`, and Spring Security runtime modules. A real project also needs an appropriate dependency management/BOM to resolve **versions**; you cannot paste the snippet as-is and treat it as a standalone build. Tests using `WebTestClient` must have the necessary web/reactive libraries on the classpath.

### 6.4. Version Alignment Rules

| Application Version Line | Corresponding Ecosystem | How to Choose Test Dependencies |
|---|---|---|
| Spring Boot **3.x** | Spring Framework 6.x, Spring Security 6.x | `spring-boot-starter-test` + `spring-security-test`, using versions managed by Boot |
| Spring Boot **4.x** | Spring Framework 7.x, Spring Security 7.x | `spring-boot-starter-test`, stack-specific test starter, and `spring-boot-starter-security-test` |
| Spring Framework **without Boot** | Framework and Security must belong to compatible lines | Intentionally use BOM/dependency constraints; manually choose `spring-test`, `spring-security-test`, JUnit, and build plugins |

**Principle:** choose **one supported Spring Boot line**, letting its dependency management determine the versions of `spring-test`, `spring-security-test`, and related libraries. Do not manually pair `spring-security-test` 7.x with a Security 6.x application, or force `spring-test` 7.x to run with Framework 6.x. Across all lines, place test-only libraries in `testImplementation`/`<scope>test</scope>`; do not include them in production deployment artifacts without a specific reason.

Commands to inspect the dependency tree when multiple versions are suspected:

```bash
# Gradle: inspect the resolved version in the testRuntimeClasspath configuration
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-test --configuration testRuntimeClasspath

# Maven: inspect the project's dependency tree
./mvnw dependency:tree
```

The output shows direct dependencies, transitive dependencies, and the final resolved version. This is more reliable than guessing that a starter definitely contains every required API.

## 7. Choosing the Test Level and Toolset

| Goal | Recommended Test Type | Key Dependencies/Tools | What Is Verified? |
|---|---|---|---|
| Data processing function not needing Spring | Pure unit test | JUnit + AssertJ/Mockito | Java logic; does not assert that filters/security context work |
| Method security rules | Spring test with proxied beans | Spring TestContext + `spring-security-test`, `@EnableMethodSecurity` in required config | `@PreAuthorize`/`@PostAuthorize` and permissions on Spring-managed methods |
| HTTP Servlet / MVC | `@WebMvcTest` or `@SpringBootTest` + `MockMvc` | `spring-test` + `spring-security-test` + security filter chain | HTTP status, CSRF, access permissions through Servlet filters |
| HTTP Reactive / WebFlux | `@WebFluxTest` or `@SpringBootTest` + `WebTestClient` | `spring-test` + `spring-security-test` + reactive security chain | Reactive requests, authorities, and HTTP handling on WebFilters |
| Login, JWT decoder, OAuth2/OIDC flow, or full-system integration | Integration/E2E on a real HTTP server and required components | Test framework + runtime security + appropriate test server/identity provider | Authentication protocol, cookies/headers, token validation, and behavior at system boundaries |

`@WebMvcTest` and `@WebFluxTest` are usually faster because they only load the required web slice, though they may need `@Import` for separate security configuration if the slice does not load enough. `@SpringBootTest` loads more beans and is suitable when you want to verify a configuration close to reality; only `webEnvironment = RANDOM_PORT` starts a real server, whereas the default mock mode does not open an HTTP port.

### Recommended HTTP Test Matrix

For a resource requiring the `REPORT_READ` permission, there should be at least these independent cases:

| Scenario | Typical Expectation | Condition to Clarify |
|---|---|---|
| No identity sent | Blocked (`401` or `302` redirect) | Does the API use Basic/Bearer or form login? |
| Identity present but lacking permission | `403 Forbidden` | Does the security chain run and are authorities mapped correctly? |
| Correct permission present | `200 OK` or endpoint's success status | Do the controller/handler work properly? |
| State-changing request missing CSRF | `403` if CSRF applies | Are session/cookies used and is CSRF enabled for this route? |
| JWT missing scope/claim | Blocked according to policy | Is the test using a mock JWT or a real token through a decoder? |

`401` means there is not yet valid authentication according to the current entry point; `403` usually indicates the principal has been recognized but lacks permission, or the request was rejected by another filter (such as CSRF). **Looking at the status alone is not enough to conclude the cause**: on failure, check the filter chain, response headers, security debug logs, and `AuthenticationEntryPoint`/`AccessDeniedHandler` configuration.

## 8. Common Mistakes and Fixes

1. **Having `spring-boot-starter-test` but the IDE does not recognize `@WithMockUser`:** missing `spring-security-test` (Boot 3.x) or the corresponding Security test starter (Boot 4.x). Check `testCompileClasspath` and declare the proper test dependency.
2. **`MockMvc` always returns `200` for requests that should be blocked:** check whether `MockMvc` is wired with `springSecurity()`/the security filter. With `standaloneSetup`, integrate the filter explicitly or switch to a test with an appropriate `WebApplicationContext`.
3. **Test returns `401` instead of `403`:** the mocked user may not be attached to the request context, or the entry point mechanism differs from expected. Check `SecurityFilterChain`, authorities, authentication type, and where the check is performed.
4. **`@WithMockUser(roles = "ADMIN")` does not satisfy `hasAuthority("ADMIN")`:** the annotation creates `ROLE_ADMIN`. Use `hasRole("ADMIN")`, or switch to `authorities = "ADMIN"` if the policy checks the exact `ADMIN` authority.
5. **`POST` returns `403` despite having the right role:** in a Servlet application using CSRF, a token check is required. Add `.with(csrf())` for the valid case and a missing/invalid token case to prove protection works.
6. **JWT tests pass but the API fails with real tokens:** `jwt()`/`mockJwt()` bypass token signing and decoding. Add tests for the decoder, validator, or integration/E2E tests with appropriate real tokens.
7. **Reactive tests do not see the principal:** check that `WebTestClient` is bound to WebFlux security and uses `mockUser()`/`mockJwt()` in the right place. Do not propagate `SecurityContext` assuming `ThreadLocal` as in Servlet.
8. **`NoClassDefFoundError`/`NoSuchMethodError` after upgrading Spring Boot:** print the dependency tree; remove manually forced Spring Framework/Security versions and revert to the Boot-managed version set. Verify new test starter names and package imports after upgrading to Boot 4.x.

## 9. Mini Practice Exercise

Suppose an application has the following rules: `GET /api/public` allows everyone; `GET /api/reports` requires the `ADMIN` role; `POST /api/reports` requires the `ADMIN` role and CSRF protection when using cookies/sessions; a Resource Server endpoint requires `SCOPE_reports.read`.

Build a test suite in the following order:

1. Create a Servlet (`MockMvc`) or Reactive (`WebTestClient`) test matching your project's stack and confirm the security chain is wired in.
2. Write an anonymous case, an insufficient-permission case, and a sufficient-permission case for `/api/reports`; verify statuses according to the application's actual authentication mechanism.
3. If using Servlet with CSRF, test `POST` with no token, an invalid token, and a valid token.
4. For the JWT endpoint, use a mock JWT with and without `SCOPE_reports.read`. Clearly note which parts are not tested (signature, issuer, audience, network).
5. Run the entire suite with `./gradlew test` or `./mvnw test`, inspect the report, and use the dependency tree if classpath errors occur.

**Completion criteria:** each test clearly states how the identity is mocked, which security chain it passes through, which permission is checked, and what status/behavior is expected. A passing test is only meaningful within **the scope of the mechanisms it actually executes**.

## 10. Official References

- [Spring Security — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): `@WithMockUser`, `MockMvc` integration, JWT/CSRF testing.
- [Spring Security — Integrating MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): using `SecurityMockMvcConfigurers.springSecurity()`.
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html): WebFlux testing support.
- [Spring Framework — Spring MVC Testing](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html) and [WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): HTTP testing infrastructure of `spring-test`.
- [Spring Framework — SpringExtension](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/support-classes.html): JUnit Jupiter integration with TestContext.
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html) and [Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html): starters, test support, and dependency management.

> Code snippets are standalone examples for each scenario and make explicit assumptions about endpoints, Security policies, and test configuration. When bringing them into a real project, add the corresponding imports and use the exact APIs/packages of the running Spring Boot line.
