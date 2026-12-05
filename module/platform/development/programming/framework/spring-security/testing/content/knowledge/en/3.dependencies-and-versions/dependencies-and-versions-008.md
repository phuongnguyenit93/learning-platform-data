# `@MockitoBean` and `@MockitoSpyBean` When Supported by Version

Starting in Spring Framework 6.2, Spring Test provides `@MockitoBean` and `@MockitoSpyBean` to replace or wrap beans in `ApplicationContext` with Mockito mocks/spies. These two annotations are useful when testing controllers, services, and Spring Security policies: we can swap out repositories or external services to isolate a test while keeping the real bean under inspection intact.

However, not every Spring version includes these annotations. Spring Boot 3.4 was the first generation to bring Spring Framework 6.2 into the Boot ecosystem; Boot 3.0–3.3 still used Framework 6.0/6.1 and required the legacy APIs or other mock-creation patterns. Boot 3.4 also deprecated Boot's `@MockBean`/`@SpyBean` to transition toward the new Framework annotations; Boot 4 removed both legacy annotations.

This lesson belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The module guides you through verifying real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and permitted or denied cases.

The goal of this lesson is to help you **identify supported versions**, choose the right mock/spy declaration style, and avoid stripping away the security mechanisms your test is meant to prove.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Determine when `@MockitoBean` and `@MockitoSpyBean` are available on the classpath.
2. Choose the right annotations based on the Spring Boot/Spring Framework version in use.
3. Distinguish a mock replacing a bean from a spy wrapping a real bean.
4. Use field-level and type-level declarations, `@Qualifier`, bean names, `types`, `enforceOverride`, and `contextName` accurately for the supported patch version.
5. Use mocks/spies in Servlet or Reactive tests while keeping the Security filter chain intact.
6. Understand the impact of bean overrides on Spring AOP, `@PreAuthorize`, `@Transactional`, `@Cacheable`, and context caching.
7. Migrate incrementally from `@MockBean`/`@SpyBean` without assuming the two generations share identical semantics.

## 2. Check the Version Before Importing

The new annotations belong to **Spring Framework Test**, not to `spring-security-test` and not as Boot-specific annotations.

| Platform | Typical Bundled Spring Framework | Usable API |
|---|---|---|
| Spring Boot 3.0–3.3 | Framework 6.0–6.1 | No `@MockitoBean`/`@MockitoSpyBean`; use Boot's `@MockBean`/`@SpyBean` or manual Mockito |
| Spring Boot 3.4–3.5 | Framework 6.2.x | `@MockitoBean`/`@MockitoSpyBean` available; `@MockBean`/`@SpyBean` deprecated since Boot 3.4.0 |
| Spring Boot 4.0 | Framework 7.0.x | Use `@MockitoBean`/`@MockitoSpyBean`; legacy Boot annotations removed |
| Plain Spring Framework 6.2+ | Framework 6.2.x | New annotations available in `spring-test`, no Spring Boot needed |
| Plain Spring Framework 6.0/6.1 | Framework 6.0/6.1 | New bean override annotations not yet available |

The table indicates **compatibility lines**, which do not replace checking resolved dependencies. A project may override `spring-test` itself or use a custom BOM; verify the actual resolved version rather than looking solely at the Boot plugin version.

### 2.1. Package and Artifact

The two annotations live in package:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
```

The artifact providing them is:

```text
org.springframework:spring-test
```

In a Boot project, `spring-boot-starter-test` typically pulls Spring Test and Mockito onto the test classpath. In a plain Framework project, declare `spring-test` and Mockito appropriately via project dependency management. `spring-security-test` is a separate dependency for `@WithMockUser`, `jwt()`, `mockJwt()`, CSRF, and security utilities.

**Do not look for these two annotations in** `org.springframework.security.test...`. They are Spring TestContext's bean replacement mechanism; Spring Security Test participates only when tests need to create authentication or simulate secured requests.

### 2.2. API Milestones by Framework 6.2 Patch Version

The core annotations were introduced in **Spring Framework 6.2.0**. However, several attributes were added in subsequent maintenance releases:

| API/Attribute | `@MockitoBean` | `@MockitoSpyBean` | Meaning |
|---|---:|---:|---|
| Core annotation | 6.2.0 | 6.2.0 | Declare mock/spy on field or type |
| `types` for type-level declaration | 6.2.2 | 6.2.3 | Explicitly specify bean types when placed on class/interface |
| `contextName` | 6.2.6 | 6.2.6 | Scope the override to one level in `@ContextHierarchy` |
| Placing annotation on constructor parameter | Not in 6.2.x | Not in 6.2.x | Supported in Spring Framework 7.1; do not assume available on Boot 4.0 running Framework 7.0 |

This has practical implications: a Boot 3.4.0 project may manage Framework 6.2.0, so you **cannot assume** `types` or `contextName` are available. Later Boot maintenance releases may manage newer `6.2.x` releases; check the resolved `spring-test` version before copying examples.

In Spring Framework 7.x, the annotations continue to be supported. APIs may expand in minor releases; for instance, Framework 7.1 documentation adds placing annotations on constructor parameters. Do not assume 7.1 features exist in all Boot 4.0 projects running Framework 7.0.

## 3. Distinguishing `@MockitoBean` and `@MockitoSpyBean`

| Criterion | `@MockitoBean` | `@MockitoSpyBean` |
|---|---|---|
| Created object | Mockito mock | Mockito spy wrapping real instance |
| Override strategy | `REPLACE_OR_CREATE` | `WRAP` |
| When bean does not exist | Creates a new mock by default | Cannot wrap if no real bean exists |
| When multiple candidates exist | Selects by type, qualifier, or name | Must identify a single candidate to wrap |
| Behavior of unstubbed methods | Returns default per mock/Mockito answer config | Runs the real bean's logic |
| Used for | Isolating collaborators, controlling return values | Observing calls or partially stubbing a real bean |
| Primary risk | Replaces real bean's logic/AOP | Real methods may have side effects; stubbing through proxies requires care |

### 3.1. Mock: Replacing a Bean with a Simulated Object

```java
@MockitoBean
private ReportRepository reportRepository;
```

Spring searches for a bean by the field type `ReportRepository`. If a matching bean is found, it is replaced by a Mockito mock. If no matching bean exists, Spring creates a new mock by default and registers it in the context.

This fits when testing a controller or service that needs a collaborator returning test-controlled data:

```java
when(reportRepository.findAll()).thenReturn(List.of("Q4"));
```

The test does not invoke real database access logic. It verifies that the class under test uses the collaborator properly and responds appropriately to the supplied data.

### 3.2. Spy: Keeping Real Logic While Observing Calls

```java
@MockitoSpyBean
private ReportPolicy reportPolicy;
```

Spring retrieves the real bean instance and wraps it in a Mockito spy. Unstubbed methods continue executing real logic; the test can verify calls:

```java
verify(reportPolicy).canRead("annual-report");
```

A spy is only appropriate when the real bean is already registered in the context and there is a single matching candidate. If the bean does not exist or multiple beans share the type without a clear qualifier/name, context creation fails.

When stubbing a spy, `when(spy.method()).thenReturn(...)` can invoke the real method while configuring the stub. If the method has side effects, use:

```java
doReturn(true).when(reportPolicy).canRead("annual-report");
doThrow(new IllegalStateException()).when(reportPolicy).refresh();
```

## 4. Field-Level Declaration: The Easiest Option

Field-level declarations are supported from Framework 6.2.0 onward and are the simplest way to get started:

```java
@SpringJUnitConfig(TestConfig.class)
class ReportServiceTest {

    @MockitoBean
    private ReportRepository reportRepository;

    @MockitoSpyBean
    private ReportPolicy reportPolicy;
}
```

Spring infers the bean type from the field type. If multiple candidates exist, use `@Qualifier`:

```java
@MockitoBean
@Qualifier("archiveRepository")
private ReportRepository repository;
```

When `@Qualifier` is absent, **the field name** can serve as a fallback qualifier. You can also choose a bean explicitly by name:

```java
@MockitoBean(name = "archiveRepository")
private ReportRepository repository;
```

With field-level annotations, do not declare `types`; the field type already identifies the bean type. If a test suite has multiple test classes overriding the same bean, keep field names and qualifiers consistent. Qualifiers contribute to the context cache key; unnecessary name differences can cause Spring to spin up extra contexts and slow the suite down.

## 5. Type-Level Declaration: Use Only When Supported by the Patch Version

Placing the annotation at the class level is handy when many tests need the same set of mocks. However, type-level declarations must specify bean types via the `types` attribute, which was added after `6.2.0`.

### 5.1. `@MockitoBean(types = ...)`

Available since **Spring Framework 6.2.2**:

```java
@SpringJUnitConfig(TestConfig.class)
@MockitoBean(types = {
    ReportRepository.class,
    AuditClient.class
})
class ReportControllerTest {
    // Two mock beans are registered for this test class's context.
}
```

If you want to select a bean by name:

```java
@MockitoBean(
    name = "archiveRepository",
    types = ReportRepository.class
)
class ArchiveControllerTest {
}
```

When specifying `name`, `types` may contain only **a single type**. Type-level declarations can also be repeated multiple times or packaged into a reusable meta-annotation.

### 5.2. `@MockitoSpyBean(types = ...)`

The `types` attribute on `@MockitoSpyBean` is available from **Spring Framework 6.2.3**:

```java
@SpringJUnitConfig(TestConfig.class)
@MockitoSpyBean(types = {
    ReportPolicy.class,
    AuditTrail.class
})
class ReportPolicyTest {
}
```

Unlike mocks, each spied type must correspond to a real bean present in the context. Do not use a type-level spy to create a nonexistent bean. If multiple beans share the type, provide an explicit bean name and ensure a single matching candidate.

### 5.3. Using Meta-Annotations to Share Configuration

When test classes share the same set of mocks, you can define a custom annotation:

```java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@MockitoBean(types = {
    ReportRepository.class,
    AuditClient.class
})
public @interface SharedReportMocks {
}
```

Then use it:

```java
@SpringJUnitConfig(TestConfig.class)
@SharedReportMocks
class ReportApiTest {
}
```

This requires Framework 6.2.2 or later because it relies on the `types` attribute. If your project only has Framework 6.2.0/6.2.1, use field-level annotations or upgrade Framework to a supporting patch; do not copy type-level examples and only add Mockito dependencies.

## 6. `enforceOverride`: Requiring the Real Bean to Exist

By default, `@MockitoBean` uses the `REPLACE_OR_CREATE` strategy: replace the bean if it exists, or create a new mock if it does not. This is very convenient in test slices where certain services/repositories are excluded from the context.

When you want to guarantee that the test replaces an actual configured production bean, use:

```java
@MockitoBean(enforceOverride = true)
private ReportRepository reportRepository;
```

With `enforceOverride = true`, the strategy is `REPLACE`: if no bean is found to replace, Spring throws an error instead of silently creating a new mock.

| Situation | Recommended Choice |
|---|---|
| `@WebMvcTest` does not load the repository, yet the controller needs the dependency to start | Default `@MockitoBean` to create the mock |
| Full application context must already have the production repository | `@MockitoBean(enforceOverride = true)` to catch missing beans |
| Want to observe real logic of a policy bean | `@MockitoSpyBean`, and the real bean must exist |
| Want to verify missing bean configuration | `enforceOverride = true` in a context intended to load that bean |

`enforceOverride` belongs to `@MockitoBean`; it does not apply to `@MockitoSpyBean`, since a spy inherently requires a real bean to wrap.

## 7. `contextName` When Using a Context Hierarchy

In tests using `@ContextHierarchy`, some configurations create multiple `ApplicationContext` layers. By default, bean overrides may apply across context layers in the hierarchy. This can sometimes inject a mock into an unintended layer.

Starting in **Spring Framework 6.2.6**, both `@MockitoBean` and `@MockitoSpyBean` support `contextName`. Its value must match the name declared in `@ContextConfiguration(name = "...")`:

```java
@ContextHierarchy({
    @ContextConfiguration(name = "root", classes = RootConfig.class),
    @ContextConfiguration(name = "web", classes = WebConfig.class)
})
@SpringJUnitConfig
class WebSecurityTest {

    @MockitoBean(contextName = "root")
    private IdentityClient identityClient;
}
```

The example illustrates scoping a mock to the `root` layer; actual test setups must declare a hierarchy and bootstrap appropriate for the project. If Framework is on 6.2.0–6.2.5, do not use the `contextName` attribute; consider organizing the test context differently or upgrading the Framework patch.

## 8. Spring Security Example: Mock Collaborators While Keeping Protected Beans Intact

This is the most important rule when using mocks/spies in security tests: **mock the dependencies a bean relies on; keep the bean carrying the Security policy you want to verify intact**.

Suppose `ReportService` has `@PreAuthorize` and calls `ReportRepository`:

```java
public class ReportService {
    private final ReportRepository repository;

    public ReportService(ReportRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public List<String> findAll() {
        return repository.findAll();
    }
}
```

A method security test can use `@MockitoBean` for the repository while injecting the real `ReportService` from the Spring context:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(ReportServiceSecurityTest.Config.class)
class ReportServiceSecurityTest {

    @Autowired
    private ReportService reportService;

    @MockitoBean(enforceOverride = true)
    private ReportRepository repository;

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void readerCanReadReports() {
        when(repository.findAll()).thenReturn(List.of("Q4"));

        assertEquals(List.of("Q4"), reportService.findAll());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_other")
    void wrongScopeIsDenied() {
        assertThrows(AccessDeniedException.class,
                () -> reportService.findAll());
    }

    @Configuration
    @EnableMethodSecurity
    static class Config {
        @Bean
        ReportRepository reportRepository() {
            return new ReportRepository() {
                @Override
                public List<String> findAll() {
                    return List.of();
                }
            };
        }

        @Bean
        ReportService reportService(ReportRepository repository) {
            return new ReportService(repository);
        }
    }
}
```

In this example:

1. `@SpringJUnitConfig` creates the Spring TestContext and integrates JUnit Jupiter.
2. `@EnableMethodSecurity` enables `@PreAuthorize` processing.
3. `ReportService` remains a real Spring-managed bean proxied according to method security configuration.
4. `@MockitoBean(enforceOverride = true)` replaces the exact repository bean defined in the configuration.
5. `@WithMockUser` provides authentication for the test; the valid authority is allowed and the wrong authority is denied.

If you replace `ReportService` itself with `@MockitoBean`, the real method may not execute and Spring AOP advice such as `@PreAuthorize` is no longer tested. The test would only invoke a Mockito mock without proving the method security policy.

## 9. Using in MVC and WebFlux Tests

Bean override annotations belong to Spring TestContext, so there are no separate Servlet and Reactive versions of them. They replace beans in `ApplicationContext`; what differs is the HTTP test client and security mutators.

### 9.1. MVC with `@WebMvcTest` and `MockMvc`

In controller slices, services are typically not loaded. You can mock the service so the controller can instantiate while importing the Security configuration under test:

Boot 3.4/3.5:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
```

Boot 4.x:

```java
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
```

Use only the import matching your running version. The test snippet below shows the illustrative body; add Mockito, MockMvc request builder, matcher, and Spring Security Test imports per your application.

```java
@WebMvcTest(ReportController.class)
@Import(SecurityConfig.class)
class ReportControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportService reportService;

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void readerCanCallEndpoint() throws Exception {
        when(reportService.findAll()).thenReturn(List.of("Q4"));

        mvc.perform(get("/api/reports"))
           .andExpect(status().isOk());
    }
}
```

Here the controller and security chain are preserved, while the service is mocked because the goal is to verify HTTP mapping/authorization at the web layer. To test `@PreAuthorize` on `ReportService` itself, write another test with the real service as in section 8.

### 9.2. Reactive with `@WebFluxTest` and `WebTestClient`

The same principle applies to WebFlux:

Boot 3.4/3.5:

```java
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
```

Boot 4.x:

```java
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
```

Use only the version-appropriate import; the example below tests a WebFlux controller:

```java
@WebFluxTest(ReportController.class)
@Import(ReactiveSecurityConfig.class)
class ReportControllerTest {

    @Autowired
    WebTestClient client;

    @MockitoBean
    ReportService reportService;

    @Test
    void analystCanRead() {
        when(reportService.findAll()).thenReturn(Flux.empty());

        client.mutateWith(mockUser("lan").roles("ANALYST"))
              .get().uri("/api/reports")
              .exchange()
              .expectStatus().isOk();
    }
}
```

This snippet illustrates WebFlux: `ReportController` and `ReportService` are application types; add appropriate Reactor/Mockito/Spring Security Test imports. `@MockitoBean` replaces the service in the context, while `mockUser()` is a Reactive mutator attaching an identity to the request. To test JWT scopes, use `mockJwt()` matching your `SecurityWebFilterChain` configuration.

**Note for Boot 4:** packages for test slice annotations and MVC/WebFlux starters were split by module; check the Boot Reference/Javadoc of your version. This does not change `@MockitoBean`'s package, which remains `org.springframework.test.context.bean.override.mockito`.

## 10. AOP Proxies, Method Security, and Spies

Bean overrides affect Spring AOP differently:

- **`@MockitoBean`:** directly replaces the bean with a mock. The mock acts as a substitute object and is not wrapped by bean post-processors like the original bean. Consequently, advice such as `@PreAuthorize`, `@Transactional`, and `@Cacheable` may no longer exist on the mocked bean.
- **`@MockitoSpyBean`:** wraps the real instance with a spy. If the bean is normally proxied by Spring AOP, the proxy can still be created around the spy. The test typically receives the proxy rather than the underlying spy object directly.

For method security, the safe approach is usually **keeping the real service and mocking repositories/clients**. If you need to spy on the real service to verify invocations, confirm the test still passes through the proxy and `@PreAuthorize` remains effective.

### 10.1. Stubbing a Spy Can Trigger Real Logic

When using:

```java
when(auditService.record(any())).thenReturn(true);
```

Mockito may invoke the real method while setting up the stub. If the method writes logs, writes to a database, or sends requests, side effects can occur before the test even runs.

Use `doReturn` or `doThrow` to avoid calling the real method during stubbing:

```java
doReturn(true).when(auditService).record(any());
doThrow(new IllegalStateException()).when(auditService).flush();
```

### 10.2. Spies Behind Proxies with Cache Advice

If a bean carries `@Cacheable`, stubbing through the proxy may cause caching advice to store an empty result while Mockito configures the stub. Subsequent calls may then receive the cached value instead of reaching the spy.

If you encounter this situation:

1. Check whether the bean injected into the test is a proxy or the spy target.
2. Consider disabling caching in tests using `NoOpCacheManager` or test configuration.
3. If you need to stub the target directly, `AopTestUtils.getUltimateTargetObject(...)` can be used per Spring Framework guidance.
4. Only do so when you fully understand the advisors wrapping the bean; do not strip proxies if the test targets method security or transaction behavior.

## 11. Bean Scope, FactoryBean, and Reset

### 11.1. Non-Singleton Beans

Behavior with prototype/scoped beans differs across Framework generations:

| Version | `@MockitoBean` | `@MockitoSpyBean` |
|---|---|---|
| Spring Framework 6.2.x | Overrides singleton beans only; attempting to override non-singletons may throw an exception | Spies singleton beans only; non-singletons are unsupported |
| Spring Framework 7.0.x | Non-singletons are replaced with a singleton mock; the bean definition is converted to singleton in the test | Non-singletons are converted to singleton when spied; scoped proxies cannot be spied directly |

Therefore, if the application has request/session/prototype-scoped beans, do not assume a bean's lifecycle in tests matches production. In Framework 7.0, non-singleton mocks/spies may be converted to singletons in the test context; scoped proxies specifically cannot be spied directly. Read the Reference/Javadoc matching your Framework version and design tests without relying on unintended scopes.

### 11.2. Beans Created by `FactoryBean`

When mocking a bean produced by a `FactoryBean`, Spring replaces the `FactoryBean` with a singleton mock of the type of **the object produced by the factory**. When spying, the spy is created for the factory-produced object, not the `FactoryBean` itself. This matters when testing clients/adapters built via factories.

### 11.3. Resetting Mocks/Spies Between Tests

By default, the `reset` attribute uses `MockReset.AFTER`: mocks/spies are reset after each test method. Resetting prevents stubs and invocations from a previous test from leaking into the next test. Only change the reset mode for a clear reason; never write tests that depend on another test's call history.

## 12. Context Cache, Nested Tests, and Context Hierarchies

Both annotations support field-level and type-level declarations, can be inherited from superclasses or enclosing `@Nested` classes, or used as meta-annotations. Type-level declarations are repeatable to register multiple beans.

Guidelines:

- Keep field names and qualifiers consistent across test classes to avoid generating unnecessary distinct context cache keys.
- When using `@Nested`, check `@NestedTestConfiguration` policy to know whether annotations are inherited.
- When using `@ContextHierarchy`, bean overrides may apply to all levels by default. Use `contextName` (Framework 6.2.6+) to restrict overrides to the right layer.
- If context configuration varies by mock/qualifier, the cache may create new contexts. Avoid varying bean names merely for different field naming.

## 13. Migrating from Boot `@MockBean`/`@SpyBean`

Spring Boot 3.4 marked `@MockBean` and `@SpyBean` as deprecated since 3.4.0, aiming to transition to Spring Framework's APIs. Spring Boot 4 removes support for the legacy Boot annotations.

| Version | Migration Path |
|---|---|
| Boot 3.0–3.3 | Keep `@MockBean`/`@SpyBean` or manual Mockito; Framework does not have the new API yet |
| Boot 3.4–3.5 | Prefer `@MockitoBean`/`@MockitoSpyBean`; legacy Boot API remains available but deprecated |
| Boot 4.x | Must migrate to the new Framework annotations or another bean override mechanism |

An important difference: legacy Boot annotations were sometimes placed on `@Configuration`/`@TestConfiguration` to declare shared mock sets. The new Framework annotations **do not support that placement**. Instead, declare mocks at type level on the test class using `types` (Framework 6.2.2+) or create a meta-annotation using `@MockitoBean`.

Example shared mock configuration:

```java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@MockitoBean(types = {ReportRepository.class, AuditClient.class})
public @interface SharedReportMocks {
}
```

Then apply it:

```java
@SpringBootTest
@SharedReportMocks
class ReportIntegrationTest {
}
```

Before migrating, search for these imports:

```text
org.springframework.boot.test.mock.mockito.MockBean
org.springframework.boot.test.mock.mockito.SpyBean
org.springframework.boot.test.mock.mockito.MockBeans
org.springframework.boot.test.mock.mockito.SpyBeans
```

Review every usage on fields, classes, or configuration classes. Where legacy code placed declarations on configuration classes, redesign them as type-level declarations or meta-annotations on test classes; do not merely rename imports.

## 14. Dependencies and Version Verification

In Spring Boot projects, `spring-boot-starter-test` normally provides Spring Test, JUnit Jupiter, and Mockito. For Boot 3.4+ or Boot 4, use the new Framework APIs if supported by the `spring-test` version. For Boot 3.0–3.3, use legacy Boot APIs or manual Mockito.

Plain Framework projects need the corresponding test dependencies:

```kotlin
dependencies {
    testImplementation("org.springframework:spring-test")
    testImplementation("org.mockito:mockito-core")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
}
```

Versions must be managed via compatible BOMs/dependency constraints. To verify actual versions:

```bash
# Maven
./mvnw dependency:tree -Dscope=test

# Gradle
./gradlew dependencyInsight --dependency spring-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
```

If `spring-test` is below 6.2, the `MockitoBean` import will not exist. If `spring-test` is 6.2.0 yet the code uses `types` or `contextName`, check the corresponding patch milestones in section 2.2.

## 15. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Cannot find `MockitoBean` | Framework below 6.2 or `spring-test` missing from test classpath | Inspect dependency tree; Boot 3.0–3.3 does not support it |
| `types` attribute unrecognized | Framework patch older than supporting milestone | Use field-level declarations or upgrade to 6.2.2/6.2.3 accordingly |
| `contextName` unrecognized | Framework below 6.2.6 | Remove attribute or upgrade patch |
| Spy cannot be created | Real bean does not exist or multiple candidates exist | Load right context, add qualifier/name, specify unique bean |
| Mock does not replace production bean | Dependency registered directly rather than as a bean, or wrong type/qualifier | Inspect ApplicationContext and bean definitions |
| Mock appears alongside existing dependency | Dependency is not a managed bean | Use proper bean registration or mock the right abstraction |
| Method security does not execute | Mocked the `@PreAuthorize` service itself | Keep the real service, mock repositories/clients |
| Spy triggers side effects when stubbed | Used `when(spy.method())` | Use `doReturn`/`doThrow` or design safe collaborators |
| Mocks/spies inflate context cache | Different field names/qualifiers across test classes | Standardize names and qualifiers |
| Boot 4 reports `@MockBean` not found | Legacy Boot annotation was removed | Use `@MockitoBean` from Spring Test |
| Scoped bean behaves differently from production | Non-singleton semantics differ across Framework versions | Read version-matched docs; avoid relying on scopes in test overrides |

## 16. Practice Exercise

Suppose a reporting service has:

- `ReportService.findAll()` protected by `@PreAuthorize("hasAuthority('SCOPE_reports.read')")`.
- `ReportRepository` accessing data.
- `AuditTrail` recording activity.
- Both MVC and WebFlux APIs sharing the service layer.

Complete the following:

1. Check your project's `spring-test` version. If below 6.2, explain why `@MockitoBean` cannot be imported.
2. On Framework 6.2.0, write a field-level `@MockitoBean` for the repository and test method security using the real service.
3. On Framework 6.2.2+, create a type-level mock using `types`; on 6.2.6+, experiment with `contextName` in a context hierarchy.
4. Use `@MockitoSpyBean` for `AuditTrail`, verify a method invocation, and use `doReturn` when stubbing is needed.
5. Write an MVC slice using a mocked service to check HTTP authorization; write a Reactive test using `mockUser()` or `mockJwt()`.
6. Try replacing the real `ReportService` with a mock and explain why the test no longer proves `@PreAuthorize`.
7. If the project upgrades from Boot 3.3 to 3.4 or Boot 4, list the imports, annotation targets, and dependencies that must change.

**Completion criteria:** the learner selects the right API for the version, chooses mock vs. spy purposefully, preserves the security beans under verification, and distinguishes HTTP tests from method security tests.

## 17. Official References

- [Spring Framework 6.2 — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html): declaration styles, bean selection, override strategies, and limitations.
- [Spring Framework 6.2 — `@MockitoBean` Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html): attributes and `Since` milestones for `types`/`contextName`.
- [Spring Framework 6.2 — `@MockitoSpyBean` Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoSpyBean.html): spy candidates, attributes, and patch milestones.
- [Spring Framework 7.0 — Bean overriding in tests](https://docs.spring.io/spring/reference/7.0/testing/testcontext-framework/bean-overriding.html): bean override mechanics in Framework 7.
- [Spring Framework 7.0 — `@MockitoBean`/`@MockitoSpyBean`](https://docs.spring.io/spring/reference/7.0/testing/annotations/integration-spring/annotation-mockitobean.html): AOP proxies and scoped bean semantics in Framework 7.
- [Spring Boot 3.4 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.4-Release-Notes): deprecation of `@MockBean`/`@SpyBean`.
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): removal of legacy Boot annotations and migration to Framework APIs.
- [Spring Security — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html) and [Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): combining bean mocks with authentication/authorization testing.

> **Remember:** only use `@MockitoBean`/`@MockitoSpyBean` when `spring-test` on the test classpath already supports them. Mock collaborators to isolate tests; keep beans with `@PreAuthorize` or logic under verification as real Spring-managed beans.
