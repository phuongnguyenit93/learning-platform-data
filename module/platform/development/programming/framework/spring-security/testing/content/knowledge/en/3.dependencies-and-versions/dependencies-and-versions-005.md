# JUnit Jupiter, SpringExtension, and the TestContext Framework

A Spring Security test can be written very concisely:

```java
@Test
@WithMockUser(roles = "ADMIN")
void adminCanAccess() throws Exception {
    mvc.perform(get("/api/admin"))
       .andExpect(status().isOk());
}
```

However, this snippet only works properly when **JUnit Jupiter discovers and executes the test**, **SpringExtension connects JUnit to the Spring TestContext Framework**, and **Spring Security Test creates the authentication context** for the call under test. If the test runs without the Spring context or security filter chain participating, the HTTP result can mislead you about the application's level of security.

This lesson belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The scope of this module is verifying authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** and **Reactive** applications, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, along with permitted and denied cases. To practice these techniques, you must first understand how **the test runner infrastructure**, **the Spring context**, and **Spring Security Test** connect together.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish JUnit Platform, JUnit Jupiter, `SpringExtension`, the TestContext Framework, and Spring Security Test.
2. Declare dependencies and register `SpringExtension` properly, or recognize when Spring Boot already registers it for you.
3. Explain the exact execution order of `@BeforeEach`, the test, `@AfterEach`, TestContext callbacks, and when `@WithMockUser` populates `SecurityContext`.
4. Write method security tests using `@SpringJUnitConfig`, Servlet tests with `MockMvc`, and Reactive tests with `WebTestClient`.
5. Recognize error scenarios caused by context caching, test slices, listeners, filter chain configuration, or mismatched library versions.

## 2. The Big Picture: Who Is Responsible for What?

```mermaid
flowchart TD
    A[Gradle Test / Maven Surefire] --> B[JUnit Platform]
    B --> C[JUnit Jupiter TestEngine]
    C --> D[JUnit @Test, @BeforeEach, assertions]
    C --> E[SpringExtension]
    E --> F[Spring TestContextManager]
    F --> G[TestContext: ApplicationContext + DI + cache]
    F --> H[TestExecutionListeners]
    H --> I[Spring Security WithSecurityContextTestExecutionListener]
    I --> J[SecurityContext from @WithMockUser]
    G --> K[MockMvc / WebTestClient / service bean]
    J --> K
    K --> L[SecurityFilterChain / SecurityWebFilterChain / Method Security]
    L --> M[Status, response, AccessDeniedException]
    M --> D
```

| Component | Where Is It? | Responsibility | Does Not Handle on Its Own |
|---|---|---|---|
| **JUnit Platform** | JUnit | Bootstrapping, discovering, and handing tests to the appropriate engines | Does not create a Spring context |
| **JUnit Jupiter** | JUnit | `@Test` API, `@BeforeEach` lifecycle, assertions, `TestEngine`, extension model | Does not build Security beans |
| **`SpringExtension`** | `spring-test` | Bridges Jupiter callbacks with `TestContextManager` | Does not auto-configure the entire web/security stack |
| **Spring TestContext Framework** | `spring-test` | Loads/caches `ApplicationContext`, dependency injection, test transactions, listeners, profiles | Does not provide all mock security principals |
| **Spring Security Test** | `spring-security-test` | `@WithMockUser`, `@WithUserDetails`, request post-processors, security mutators, authentication assertions | Does not discover/run JUnit tests; does not replace the runtime security chain |
| **Spring Security runtime** | `spring-security-core/web/config`, OAuth2 modules when needed | Decides whether a request or method is allowed | Does not create mock principals for tests |
| **Spring Boot Test** | Spring Boot test modules/starters | Auto-configures the test context, slices, `MockMvc`, or `WebTestClient` per application | Does not guarantee every slice loads the exact security rules you want to test |

One way to remember via questions:

- **Who runs the test?** JUnit Jupiter, triggered by the Platform and build tool.
- **Who creates the beans under test?** Spring TestContext, connected via `SpringExtension`.
- **Who creates the mocked logged-in user?** Spring Security Test.
- **Who decides `200`, `401`, `403`, or `302`?** The actual security and HTTP configuration present in the running context.

## 3. JUnit Platform and JUnit Jupiter in a Spring Project

From JUnit 5 onward, the ecosystem is organized into **Platform**, **Jupiter**, and **Vintage**. JUnit Jupiter provides the test-writing API and the engine to run Jupiter tests; Platform uses `TestEngine` implementations to discover and execute tests. The Vintage Engine is only needed if the project still has JUnit 3/4 tests, not as a required dependency for new tests.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PlainJupiterTest {
    private int counter;

    @BeforeEach
    void reset() {
        counter = 0;
    }

    @Test
    void increments() {
        counter++;
        assertEquals(1, counter);
    }
}
```

The snippet above needs **JUnit Jupiter**, but **does not need `SpringExtension`** because it does not use `ApplicationContext`, dependency injection, or Spring-managed proxies.

### 3.1. Common JUnit Jupiter Annotations

| Annotation/API | Purpose | Spring Security-Related Example |
|---|---|---|
| `@Test` | Marks a test case | One permitted case, one denied case |
| `@BeforeEach` | Prepares before each test | Resetting test data, preparing request fixtures |
| `@AfterEach` | Cleans up resources allocated by the test | Cleaning state outside the Spring context |
| `@BeforeAll` / `@AfterAll` | One-time setup/teardown for the test class | Initializing external resources |
| `@ParameterizedTest` | Runs the same logic with multiple inputs | Role/authority and status matrix |
| `@Nested` | Groups tests by context | Anonymous, user, and admin test groups |
| `assertThrows(...)` | Asserts an exception is thrown | Checking `AccessDeniedException` in method security |
| `@ExtendWith(...)` | Registers an extension | Registering `SpringExtension` when no composed annotation is used |

Do not confuse `org.junit.jupiter.api.Test` with JUnit 4's `org.junit.Test`. `@RunWith(SpringRunner.class)` is the JUnit 4 integration style; with JUnit Jupiter, use `@ExtendWith(SpringExtension.class)` or a corresponding composed Spring annotation.

### 3.2. Maven/Gradle Must Actually Enable JUnit Platform

With Gradle Groovy DSL:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}
```

With Gradle Kotlin DSL:

```kotlin
tasks.test {
    useJUnitPlatform()
}
```

Maven uses a version of **Maven Surefire Plugin** that supports JUnit Platform to run tests discovered during Maven's `test` phase. In a Spring Boot project using an appropriate parent/plugin management, JUnit/Jupiter and plugin configuration are typically already provided or managed. In a plain Framework project, you must explicitly configure the engine/launcher versions and plugin.

## 4. `SpringExtension`: The Bridge Between Jupiter and TestContext

`SpringExtension` resides in the package:

```java
org.springframework.test.context.junit.jupiter.SpringExtension
```

It implements JUnit Jupiter extension callbacks and delegates to `TestContextManager`. This allows Spring to:

- Create or reuse a cached `ApplicationContext` for tests with compatible configurations.
- Inject beans into the test class and support resolving eligible test parameters.
- Apply `TestExecutionListener` implementations to handle dependency injection, test transactions, and security contexts.
- Execute callbacks before/after test methods or immediately before/after executing the test method body itself.

### 4.1. Manual Registration When Using Spring Framework

Example using `@ExtendWith` combined with `@ContextConfiguration`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = ServiceTest.Config.class)
class ServiceTest {
    @Autowired GreetingService service;

    @Test
    void usesSpringBean() {
        assertEquals("hello", service.greet());
    }

    @Configuration
    static class Config {
        @Bean
        GreetingService greetingService() {
            return new GreetingService();
        }
    }

    static class GreetingService {
        String greet() {
            return "hello";
        }
    }
}
```

If you omit `@ExtendWith(SpringExtension.class)` in this plain JUnit example, JUnit can still discover `@Test` but Spring **is not connected** to inject `@Autowired`; the test may receive `null` or lack the expected Spring context.

### 4.2. Composed Annotations for Shorter Configuration

With Spring Framework, the two annotations above:

```java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = ServiceTest.Config.class)
```

can be replaced by a single annotation:

```java
@SpringJUnitConfig(classes = ServiceTest.Config.class)
```

Import:

```java
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
```

`@SpringJUnitConfig` combines `SpringExtension` registration and `@ContextConfiguration`. When a `WebApplicationContext` is needed for Servlet/MVC, `@SpringJUnitWebConfig` is the corresponding composed annotation for web contexts. In Spring Boot applications, `@SpringBootTest`, `@WebMvcTest`, or `@WebFluxTest` are typically used instead of manually declaring TestContext configuration from scratch.

### 4.3. Boot Annotations Already Connected to SpringExtension

In Spring Boot test classes, it is common to see:

```java
@SpringBootTest
class FullApplicationTest { /* ... */ }

@WebMvcTest(ReportController.class)
class MvcSliceTest { /* ... */ }

@WebFluxTest(ReportHandler.class)
class WebFluxSliceTest { /* ... */ }
```

Spring Boot test annotations integrate Spring TestContext and JUnit Jupiter. You do not need to add `@ExtendWith(SpringExtension.class)` just to get beans injected into Boot tests like these. However, test slices **load a limited set of beans**, so you must verify that the Security configuration needed by the test is actually loaded.

Import names for Spring Boot annotations may differ between **Boot 3.x** and **Boot 4.x** due to module/test starter organization changes. Always use version-matched documentation rather than trying to keep old packages after an upgrade.

## 5. What Does the TestContext Framework Handle?

The TestContext Framework is not just a single `ApplicationContext`. It is the infrastructure managing context and test lifecycle, typically comprising:

- **`TestContextManager`:** coordinates events across the test lifecycle.
- **`TestContext`:** holds test metadata and provides access to the active context.
- **Context loaders/bootstrappers:** determine how to load the Spring `ApplicationContext`.
- **`TestExecutionListener`:** hooks additional behavior before/after tests, such as dependency injection or creating a security context.
- **Context cache:** reuses contexts with compatible configurations to avoid restarting Spring repeatedly.

Example of metadata that typically affects context configuration:

```java
@SpringBootTest
@ActiveProfiles("test")
@TestPropertySource(properties = {
    "feature.reports.enabled=true"
})
class ReportIntegrationTest {
    // Loads context according to the specified profile and properties.
}
```

Two test classes with identical context configurations have the opportunity to reuse the context. Changing profiles, properties, imported classes, or certain customizers can produce a **different cache key** and force Spring to load another context.

### 5.1. Context Caching, Data Isolation, and `@DirtiesContext`

Context caching makes tests faster, but also allows singleton beans and context state to be reused across tests. Therefore:

1. Design beans, fixtures, and test data so they **do not pollute shared state**.
2. When a test genuinely alters the context itself (such as configuration or singleton state that cannot be safely reset), consider `@DirtiesContext` to force Spring to evict the context from the cache.
3. Do not annotate every test with `@DirtiesContext` out of habit: repeatedly rebuilding contexts makes the suite slow.
4. Tests with `@Transactional` can have transactions managed and rolled back by default by Spring TestContext in eligible thread-bound transaction cases; **do not assume** that guarantee applies to Reactive streams, other threads, or real HTTP servers.

`@WithMockUser` creates an authentication context **for the test** via the listener mechanism; it does not mutate singleton beans and generally does not require `@DirtiesContext`.

### 5.2. TestContextListeners and Custom Listeners

Some tests use `@TestExecutionListeners` to register listeners manually:

```java
@TestExecutionListeners(
    listeners = MyExtraListener.class,
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS
)
```

`MERGE_WITH_DEFAULTS` preserves default listeners while adding the custom listener. Conversely, replacing all default listeners without understanding the consequences can drop dependency injection, transaction management, or **the listener that sets up `SecurityContext`**.

Before managing listeners manually, check whether Spring/Spring Security has already registered the needed listeners; normally when a test has `SpringExtension` and `spring-security-test` properly on the classpath, Spring Security's listeners are loaded via the default mechanism.

## 6. Lifecycle of a Jupiter Test with SpringExtension

To understand why `SecurityContext` is or is not present in `@BeforeEach`, distinguish two kinds of callbacks:

- **JUnit Jupiter callbacks:** `@BeforeEach`, `@Test`, `@AfterEach`.
- **Spring TestContext callbacks:** `beforeTestMethod`, `beforeTestExecution`, `afterTestExecution`, `afterTestMethod`.

General sequence for **a single test method**:

| Order | Event | Mechanism |
|---|---|---|
| 1 | Prepare test instance, inject dependencies | `SpringExtension` → TestContext |
| 2 | `beforeTestMethod` | TestContext listeners, **before** `@BeforeEach` |
| 3 | `@BeforeEach` | JUnit Jupiter |
| 4 | `beforeTestExecution` | TestContext listeners, **after** `@BeforeEach`, right before the test body |
| 5 | `@Test` | JUnit Jupiter executes the test |
| 6 | `afterTestExecution` | TestContext listeners, **before** `@AfterEach` |
| 7 | `@AfterEach` | JUnit Jupiter |
| 8 | `afterTestMethod` | TestContext listeners, **after** `@AfterEach` |

At the class level, there are also `beforeTestClass`, `afterTestClass`, and JUnit's `@BeforeAll`/`@AfterAll` hooks. Depending on the test instance lifecycle and additional extensions, test instance creation may vary; the table above describes **the relationship between callbacks around each method**.

### 6.1. When Does `@WithMockUser` Prepare `SecurityContext`?

Spring Security Test provides `WithSecurityContextTestExecutionListener`. It inspects annotations such as `@WithMockUser`, constructs an `Authentication` per the annotation, and places it into `SecurityContext` so the code under test sees it.

**By default**, `@WithMockUser` uses `setupBefore = TestExecutionEvent.TEST_METHOD`, meaning the context is set up on the `beforeTestMethod` event **before `@BeforeEach`**:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ExampleWithSpringTestContext {

    @BeforeEach
    void examineAuthentication() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        // With default @WithMockUser and active Spring TestContext:
        // authentication may already be populated at this point.
    }

    @Test
    @WithMockUser(username = "lan", roles = "ADMIN")
    void mockUserIsAvailable() {
        assertEquals("lan",
            SecurityContextHolder.getContext()
                .getAuthentication().getName());
    }
}
```

**Note:** the code skeleton above illustrates the lifecycle; to run standalone, the test class needs `@SpringJUnitConfig`, `@SpringBootTest`, or `@ExtendWith(SpringExtension.class)` with appropriate context configuration. Simply adding the `spring-security-test` dependency and `@WithMockUser` annotation to a plain Jupiter test is **not enough** to trigger the TestContext listener.

If you need the context prepared **after `@BeforeEach`**, you can select:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;

@Test
@WithMockUser(
    username = "lan",
    roles = "ADMIN",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void contextPreparedImmediatelyBeforeTestBody() {
    // TestContext listener prepares context at beforeTestExecution.
}
```

In this case, do not expect `@BeforeEach` to already see the mock authentication from the annotation; setup occurs **after** `@BeforeEach`. This is a common pitfall when test fixtures read `SecurityContextHolder` too early.

### 6.2. `@WithMockUser` Can Be Placed at Class or Method Level

```java
@WithMockUser(username = "defaultUser", roles = "USER")
class ReportsTest {

    @Test
    void usesClassDefault() { /* ... */ }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void overridesAtMethod() { /* ... */ }
}
```

Placing the annotation on the class applies a default mock user to eligible test methods; a method-level annotation can override it. This helps reduce repetition in authorization test suites, though test names should be kept clear so anonymous/denied cases are not overlooked.

### 6.3. Limitations of Mock Authentication

`@WithMockUser` **does not** call a login endpoint, check passwords with `PasswordEncoder`, decode JWT signatures, or call an OIDC provider. It creates an authentication to test **behavior after the user has been authenticated**.

- `roles = "ADMIN"` generates the `ROLE_ADMIN` authority, matching `hasRole("ADMIN")`.
- `authorities = "SCOPE_reports.read"` creates that exact authority string, commonly used with `hasAuthority("SCOPE_reports.read")`.
- If a real principal from `UserDetailsService` is needed, consider `@WithUserDetails`.
- If the principal contains a tenant, claims, or a custom authentication type, consider `@WithSecurityContext` with a custom factory.

## 7. Complete Example: Testing Method Security via SpringExtension

This example requires no web server. It verifies whether the Spring proxy actually applies `@PreAuthorize` on a bean inside `ApplicationContext`.

Assume the application's runtime dependencies already include Spring Context, Spring Security Config, and Core; the test dependencies include JUnit Jupiter, `spring-test`, and `spring-security-test`. In a Boot project, starters bring in the corresponding runtime modules.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringJUnitConfig(classes = MethodSecurityTest.Config.class)
class MethodSecurityTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void readerCanRead() {
        assertEquals("report", reportService.read());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_other")
    void userWithoutScopeCannotRead() {
        assertThrows(AccessDeniedException.class,
                () -> reportService.read());
    }

    @Configuration
    @EnableMethodSecurity
    static class Config {
        @Bean
        ReportService reportService() {
            return new ReportService();
        }
    }

    static class ReportService {
        @PreAuthorize("hasAuthority('SCOPE_reports.read')")
        public String read() {
            return "report";
        }
    }
}
```

Why is this example valid?

1. `@SpringJUnitConfig` registers `SpringExtension` and specifies the Spring configuration.
2. `@Configuration` together with `@Bean` creates a **Spring-managed** `ReportService`.
3. `@EnableMethodSecurity` enables applying `@PreAuthorize` rules on Spring-managed beans.
4. `@WithMockUser` creates an authentication with the specific authority **before invoking the method**.
5. JUnit's `assertThrows` verifies the call is denied when the scope is missing.

If you manually instantiate `new ReportService()` in the test and call it directly, that call **bypasses the Spring proxy** and method security rules may not be applied. Such a test does not prove `@PreAuthorize` works.

## 8. JUnit + Spring TestContext in HTTP Servlet Tests

In a Spring MVC application, `MockMvc` tests the path through Spring MVC and, when properly configured, through the **Spring Security filter chain**. `@SpringBootTest` creates the application context, while `@AutoConfigureMockMvc` provides the MVC test client.

**Spring Boot 3.x** example assuming `GET /api/admin/reports` requires `ROLE_ADMIN`, unauthorized users receive `403`, and the controller returns `200` when permitted:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AdminReportHttpTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(roles = "USER")
    void ordinaryUserIsForbidden() throws Exception {
        mvc.perform(get("/api/admin/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminIsAllowed() throws Exception {
        mvc.perform(get("/api/admin/reports"))
           .andExpect(status().isOk());
    }
}
```

When moving to Spring Boot 4.x, use the **test starters** matching Boot 4 (such as the MVC test and Security test starters) and recheck the **package import** of `@AutoConfigureMockMvc`. The TestContext and `@WithMockUser` concepts remain essential even when packaging changes.

### 8.1. Why `SpringExtension` Alone Is Not Enough to Guarantee HTTP Security

`SpringExtension` only connects the test to the Spring context; it does not automatically wire security filters into every `MockMvc` setup.

If manually building `MockMvc` from a `WebApplicationContext`, ensure the security filter chain and integration setup are applied:

```java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

MockMvc mvc = webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

With `MockMvcBuilders.standaloneSetup(controller)`, the filter chain **does not appear automatically**. A passing `@WithMockUser` test in standalone setup may only prove the controller works, without proving the endpoint is protected by Spring Security.

### 8.2. Method-Level Annotations vs. Per-Request Credentials

`@WithMockUser` creates an authentication context tied to the test method lifecycle. If you want to test multiple identities **within a single test**, Spring Security Test provides a request post-processor:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

@Test
void compareRolesWithinOneTest() throws Exception {
    mvc.perform(get("/api/admin/reports")
            .with(user("lan").roles("USER")))
       .andExpect(status().isForbidden());

    mvc.perform(get("/api/admin/reports")
            .with(user("minh").roles("ADMIN")))
       .andExpect(status().isOk());
}
```

Both approaches require an HTTP environment properly integrated with Security. `user()` only creates the request's principal/authorities; it does not test password login. If the endpoint uses CSRF for `POST` or other state-changing methods, combine with `csrf()` and a missing/invalid token case per application policy.

## 9. JUnit + TestContext in Reactive Applications

With WebFlux, request flows execute on Reactor and `SecurityContext` is propagated via the **Reactor Context**. Therefore, do not assume every Reactive step reads the same `ThreadLocal SecurityContextHolder` as Servlet.

Spring Security Test has dedicated Reactive support: appropriate test context listeners and `WebTestClient` mutators such as `mockUser()`, `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()`.

When building a client against an `ApplicationContext` with a reactive security chain:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

Then test a mocked per-request principal:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void adminCanReadReactiveReport() {
    client.mutateWith(mockUser("minh").roles("ADMIN"))
          .get().uri("/api/admin/reports")
          .exchange()
          .expectStatus().isOk();
}
```

This example attaches to **an already-initialized client bound to the security chain**; endpoints, permissions, and WebFlux configuration are provided by the application. When testing a JWT Resource Server, switch to `mockJwt()` with the appropriate authorities. These mutators focus on **post-authentication authorization**, without verifying signatures or issuers of real tokens.

### 9.1. Can `@WithMockUser` Be Used with Reactive?

Security test annotations can be used in a Reactive environment if **TestContext and the Reactive security listener** are configured appropriately. Spring Security provides a mechanism to propagate authentication into the Reactor Context for Reactive-enabled tests. However, for `WebTestClient` request testing, `client.mutateWith(mockUser(...))` or `mockJwt()` usually states the identity bound to each request more clearly and avoids `ThreadLocal` confusion.

If `@WithMockUser` works in MVC yet Reactive requests still lack authentication, inspect **client setup**, **the reactive security filter chain**, and **the Reactive TestExecutionListener** rather than trying to call `SecurityContextHolder.setContext` on the test thread.

## 10. Declaring Dependencies for Jupiter, Spring Test, and Security Test

In Spring Boot, you typically **do not manually pin** JUnit, `spring-test`, or `spring-security-test` versions independently of runtime dependencies. Let the Spring Boot BOM pick a compatible version set and only add the needed starters/test libraries.

### 10.1. Spring Boot 3.x — Maven

MVC application example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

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
</dependencies>
```

`spring-boot-starter-test` brings together JUnit Jupiter, Spring Test, and common test libraries; `spring-security-test` adds mock authentication and security testing support. If the application is WebFlux, replace `spring-boot-starter-web` with `spring-boot-starter-webflux`.

### 10.2. Spring Boot 3.x — Gradle Kotlin DSL

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

Assumes the project already applies the Boot plugin and appropriate BOM/dependency management. Do not put `spring-security-test` in `implementation` if it is only used by test code. In Gradle Groovy DSL, use `testImplementation 'org.springframework.security:spring-security-test'` instead of Kotlin syntax.

### 10.3. Spring Boot 4.x

Spring Boot 4.x separates **test starters** by stack and capability. For example, for an MVC application, use the appropriate test dependencies:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webmvc")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-starter-webmvc-test")
    testImplementation("org.springframework.boot:spring-boot-starter-security-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

With WebFlux, choose `spring-boot-starter-webflux` and `spring-boot-starter-webflux-test`. The test starters still build upon Spring Test, Security Test, and JUnit APIs, though classpath/annotation packages may differ from Boot 3.x. Use version-matched Boot 4 docs to verify imports.

### 10.4. Non-Boot Spring Framework

Without Boot, declare `spring-test`, `spring-security-test`, and Jupiter directly, and **manage versions** with compatible Framework/Security BOMs or dependency constraints:

```kotlin
dependencies {
    // Spring Framework and Spring Security runtime dependencies
    // are already declared by the project in their own configuration.

    testImplementation("org.springframework:spring-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
tasks.test {
    useJUnitPlatform()
}
```

This shows only **test-related dependencies**, not a standalone build file. You must add Spring Context/Web, Security Config/Web, and dependency management matching your application.

## 11. Distinguishing `@SpringBootTest`, Web Slices, and Plain Tests

Choosing the test type determines how much Spring/TestContext prepares:

| Test Type | Infrastructure Loaded | Best Used to Verify |
|---|---|---|
| Plain JUnit, no SpringExtension | No `ApplicationContext` needed | Standalone Java logic, utilities |
| `@SpringJUnitConfig` | A Spring context from specified config | Services, method security on proxied beans |
| `@WebMvcTest` | Web MVC slice and test infrastructure | Controllers, MVC mapping, authorization when appropriate security config is loaded |
| `@WebFluxTest` | WebFlux slice | Reactive handlers/controllers and policy in the slice context |
| `@SpringBootTest` | Broader context, close to application config | Combined service, filter, and authorization config flows |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Starts an HTTP server on a random port | Integration tests across a real network boundary |

Default `@SpringBootTest` does not necessarily start a real HTTP server; with `MockMvc`, tests typically run on simulated Servlet infrastructure. By contrast, `RANDOM_PORT` runs a real server and can affect transaction boundaries, cookies/sessions, or how authentication is passed.

**Never assume a test slice automatically includes all application filters.** If a security test reflects production rules inaccurately, check `@Import` annotations, `SecurityFilterChain`/`SecurityWebFilterChain` configuration, mocked beans, and auto-configuration mode.

## 12. Common Mistakes and Diagnostics

| Symptom | Likely Cause | What to Check |
|---|---|---|
| `@Test` is not discovered | Wrong JUnit 4 annotation used, missing Jupiter engine/launcher, or Platform not enabled | `org.junit.jupiter.api.Test` import, `useJUnitPlatform()`, Maven Surefire |
| `@Autowired` remains `null` in a plain Jupiter test | `SpringExtension` not registered or test has no Spring context | Use `@SpringJUnitConfig` or the appropriate Boot test annotation |
| `@WithMockUser` does not set authentication | Spring TestContext listener not active; missing dependency; default listeners replaced | `spring-security-test`, `SpringExtension`, `@TestExecutionListeners` |
| `@BeforeEach` does not see the mock user | `setupBefore = TEST_EXECUTION` sets up context after `@BeforeEach` | Use default `TEST_METHOD` if the fixture needs authentication early |
| `@PreAuthorize` test always allows access | Calling a `new` object instead of a proxied bean, or missing `@EnableMethodSecurity` | Inject the bean from Spring and verify proxy/config |
| `MockMvc` returns `200` despite missing permissions | Security filter chain did not participate in request or route is permitted | `springSecurity()`, security auto-configuration, loaded policy |
| Anonymous returns `302` instead of `401` | Form login redirect instead of HTTP Basic/Bearer entry point | Actual authentication entry point |
| `POST` returns `403` despite sufficient role | CSRF may be rejecting the request | Test valid/invalid tokens and inspect CSRF policy |
| WebFlux has no principal even though test thread has `SecurityContextHolder` | Reactive pipeline uses Reactor Context | Reactive security setup and `mockUser()`/`mockJwt()` |
| `NoSuchMethodError` or `NoClassDefFoundError` | Possible Framework/Security/JUnit version mismatch | Maven dependency tree or Gradle dependencyInsight |
| Test suite slows down after adding `@DirtiesContext` | Context cache is invalidated too frequently | Dirty context only when needed; reset test state cleanly |

### 12.1. Quick Diagnostic Commands

```bash
# Maven: all dependencies in the test scope
./mvnw dependency:tree -Dscope=test

# Gradle: library versions selected for tests
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-test --configuration testRuntimeClasspath

# Run tests
./mvnw test
./gradlew test
```

With PowerShell/CMD on Windows, use the `.\mvnw.cmd` or `.\gradlew.bat` wrappers respectively. If `spring-security-test` is not on the same line as `spring-security-core`/`spring-security-web`, or `spring-test` drifts from Spring Framework runtime, realign via the Boot BOM (or Framework/Security BOMs when not using Boot).

## 13. Practice Exercise: From Plain JUnit to Tests with SecurityContext

Suppose an application has `ReportService.read()` requiring `SCOPE_reports.read`; Servlet endpoint `GET /api/reports` requiring `ROLE_ADMIN`; and Reactive endpoint `GET /api/export` requiring `SCOPE_reports.export`.

Proceed sequentially:

1. **Exercise 1 — Plain Jupiter:** write a `@Test` using `assertEquals` for a data-processing function without Spring. Explain why the test does not need `SpringExtension`.
2. **Exercise 2 — TestContext:** create a `@SpringJUnitConfig` containing a `ReportService` bean, inject the bean, and use `@WithMockUser` for one allowed case and one `AccessDeniedException` case. Ensure `@EnableMethodSecurity` is genuinely active.
3. **Exercise 3 — Lifecycle:** create a `@BeforeEach` that records the principal; compare when authentication becomes visible between `TEST_METHOD` and `TEST_EXECUTION`. Do not share a manually created `SecurityContext` across tests to avoid leaks.
4. **Exercise 4 — HTTP Servlet:** with `MockMvc` integrated with the filter chain, test anonymous, insufficient role, and sufficient role. If using CSRF on state-changing requests, add invalid token and valid token cases.
5. **Exercise 5 — Reactive:** using a `WebTestClient` bound to the reactive security chain, compare `mockUser()` or `mockJwt()` with and without the required authority. Identify the difference between authentication in Reactor Context and `ThreadLocal`.
6. **Exercise 6 — Runtime validation:** if the application uses a JWT Resource Server or OIDC, explicitly list what the mock authentication cases **have not verified**: signatures, decoder, issuer/audience, and OAuth2/OIDC handshakes.

**Passing criteria:** for each test, the learner clearly identifies **who runs the test (JUnit)**, **who provides the Spring context (TestContext/SpringExtension)**, **who creates the mocked identity (Spring Security Test)**, and **which part of the security configuration makes the decision**.

## 14. References

- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/): Platform, Jupiter, extensions, lifecycle.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html): `TestContextManager`, context caching, `TestExecutionListener`.
- [Spring Framework — JUnit Jupiter integration](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/support-classes.html): `SpringExtension`, `@SpringJUnitConfig`.
- [Spring Framework — Context caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys and `@DirtiesContext`.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): `@WithMockUser`, SecurityContext listeners, MockMvc testing.
- [Spring Security — Running a Test as a User](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `@WithUserDetails`, `setupBefore`.
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html): Reactive testing and `WebTestClient` mutators.
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): `@SpringBootTest`, test slices, auto-configuration, and test starters.

> **Key takeaway to apply:** a Spring Security test must be verified at **two independent layers**: the test runner and setup mechanism (`JUnit Jupiter → SpringExtension → TestContext`) must work; at the same time, requests/service calls must actually pass through the Security policy you intend to test. Missing either one means the test result may fail to answer the right security question.
