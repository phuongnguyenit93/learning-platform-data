# `@MockBean`, `@SpyBean`, and Their Replacements Across Spring Generations

When writing Spring Security tests, we often need to replace a dependent service with a mock to test a controller, or observe a real bean with a spy. In earlier Spring Boot projects, two familiar annotations were `@MockBean` and `@SpyBean`. Starting in Spring Framework 6.2, `@MockitoBean` and `@MockitoSpyBean` were introduced; Spring Boot 3.4 deprecated the older annotations in favor of the new APIs, and Boot 4.0 removed them.

What matters is **choosing the annotation matching your actual Framework/Boot version**, while understanding which bean it modifies in `ApplicationContext`. A mock placed mistakenly on the very service undergoing method security testing can cause the test to bypass the security proxy altogether. This lesson helps you pick the right generation of APIs and use them intentionally in Servlet/Reactive tests.

This lesson belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The module verifies real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied cases.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of `@MockBean`, `@SpyBean`, `@MockitoBean`, and `@MockitoSpyBean`.
2. Choose the right annotations for each Spring Boot/Spring Framework generation.
3. Know the packages owning the annotations and the required dependencies.
4. Use mocks to replace collaborators and spies to observe real beans.
5. Set up mocks in `@WebMvcTest`/`@WebFluxTest` while still verifying the Security filter chain.
6. Avoid accidentally replacing a bean that carries `@PreAuthorize` or an AOP proxy under test.
7. Diagnose errors caused by multiple beans of the same type, missing beans, context caching, or deprecated/removed APIs.

## 2. Four Annotations and Their Roles

| Annotation | Origin | Behavior | When to Use |
|---|---|---|---|
| `@MockBean` | Spring Boot Test (legacy) | Registers a Mockito mock in ApplicationContext; replaces a matching bean if present or adds a mock if absent | Older Boot projects or transition period |
| `@SpyBean` | Spring Boot Test (legacy) | Wraps a real bean in a Mockito spy to verify/stub partial behavior | Older Boot projects or transition period |
| `@MockitoBean` | Spring Framework Test (new) | Overrides a bean with a Mockito mock; by default replaces if present or creates a new mock if absent | Spring Framework 6.2+, Boot 3.4+, and Boot 4.x |
| `@MockitoSpyBean` | Spring Framework Test (new) | Wraps a real bean in a Mockito spy | Spring Framework 6.2+, Boot 3.4+, and Boot 4.x |

A **mock** is a simulated object whose behavior is defined by the test. A **spy** wraps a real object; unstubbed methods normally continue executing real logic. All four annotations act on beans inside the test context, but they are **not** Spring Security authentication annotations and do not create a `SecurityContext`.

### 2.1. Packages to Remember

Legacy Boot annotations:

```java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;
```

New Framework annotations:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
```

Security Test annotations have their own package:

```java
import org.springframework.security.test.context.support.WithMockUser;
```

`@WithMockUser` establishes a mocked user for the test. `@MockitoBean`/`@MockBean` replaces an application dependency. **Do not confuse the two groups**: having a mocked service does not mean the request is authenticated, and having `@WithMockUser` does not mean dependent services are mocked.

## 3. Choosing APIs by Boot and Framework Generation

Key transition milestones:

| Platform | Spring Framework | Mock/Spy API to Use | Status |
|---|---|---|---|
| Spring Boot 3.0–3.3 | Framework 6.0–6.1 | `@MockBean`, `@SpyBean` | Legacy Boot API; `@MockitoBean` is not yet present before Framework 6.2 |
| Spring Boot 3.4–3.5 | Framework 6.2 | `@MockitoBean`, `@MockitoSpyBean` | New Framework API; `@MockBean`/`@SpyBean` deprecated since Boot 3.4.0, slated for removal in 4.0.0 |
| Spring Boot 4.x | Framework 7.x | `@MockitoBean`, `@MockitoSpyBean` | Use Framework API; legacy Boot annotations are removed |
| Non-Boot Spring Framework | 6.2 or higher | `@MockitoBean`, `@MockitoSpyBean` | Built into Spring Test; requires configuring Mockito and TestContext |
| Non-Boot Spring Framework below 6.2 | Framework 6.0/6.1 or older | Manual Mockito or suitable test configuration | Do not import the new Framework annotations |

Major lines in the table are for guidance only. In a real project, check the **resolved versions** of `spring-test` and `spring-boot-test`; do not look solely at plugin or parent versions.

### 3.1. What Changed in Boot 3.4?

Spring Boot 3.4 marked `@MockBean`, `@SpyBean`, and their container annotations as deprecated for removal in Boot 4.0.0. The replacement API lives in Spring Framework 6.2, so Boot 3.4/3.5 can adopt the new annotations without waiting for Boot 4.

However, the Boot 3.4 Release Notes emphasize that **functionality is not completely identical**. For instance, the new Framework annotations do not support some legacy ways of placing annotations on `@Configuration` classes; during migration, you may need to move annotations onto test class fields or use Framework-supported type-level declarations. Inspect current usage before doing bulk renames.

### 3.2. Where Do the Dependencies Come From?

| API | Primary Artifact | Scope |
|---|---|---|
| `@MockBean`, `@SpyBean` | `org.springframework.boot:spring-boot-test` (usually brought in by Boot test starter) | Test |
| `@MockitoBean`, `@MockitoSpyBean` | `org.springframework:spring-test` | Test |
| Mockito `mock()`, `when()`, `verify()` | `org.mockito:mockito-core` (usually brought in by Boot test starter) | Test |
| `@WithMockUser`, `jwt()`, `mockJwt()` | `org.springframework.security:spring-security-test` | Test |
| `MockMvc`, `WebTestClient`, Spring TestContext | `org.springframework:spring-test` | Test |

Do not look for `@MockitoBean` inside `spring-security-test`: this annotation belongs to **Spring Framework Test**. Spring Security Test provides mechanisms to mock identities, tokens, and request security.

## 4. How Mocks and Spies Work in ApplicationContext

### 4.1. `@MockitoBean`: Replacing or Creating a Mock Bean

Example:

```java
@MockitoBean
private ReportRepository reportRepository;
```

Spring looks for a bean matching type `ReportRepository` in the context. By default, the strategy is **REPLACE_OR_CREATE**:

- If a matching bean exists, that bean is replaced with a Mockito mock.
- If no matching bean exists yet, a new mock is registered in the context.

When you want the test to fail if the real bean does not exist, use:

```java
@MockitoBean(enforceOverride = true)
private ReportRepository reportRepository;
```

With `enforceOverride = true`, the strategy becomes **REPLACE**: Spring must find an existing bean to replace, otherwise it throws an error. This is useful in a full application context to catch missing bean configurations. In a test slice that intentionally skips loading repositories, using `enforceOverride = true` can fail the test because the bean is absent from the slice; understand the context scope before enabling it.

### 4.2. `@MockitoSpyBean`: Wrapping a Real Bean

```java
@MockitoSpyBean
private ReportPolicy reportPolicy;
```

A spy requires **a single matching candidate bean** to wrap. It is not meant to create a replacement bean when no real object exists. If multiple beans share the same type, use `@Qualifier` or a bean name to disambiguate; if a single candidate still cannot be determined, context creation fails.

A spy lets you verify invocations while still running real logic on unstubbed methods:

```java
verify(reportPolicy).canRead("annual-report");
```

If the real method causes side effects during stubbing setup, avoid `when(spy.method()).thenReturn(...)` because the real call can execute while configuring the stub. `doReturn(...).when(spy).method(...)` or `doThrow(...)` is more appropriate.

### 4.3. Selecting a Bean by Type, Qualifier, or Name

When the annotation is placed on a field, the field type is the default criterion to identify the bean:

```java
@MockitoBean
private PaymentGateway paymentGateway;
```

If the context has multiple beans of the same type:

```java
@MockitoBean
@Qualifier("primaryPaymentGateway")
private PaymentGateway paymentGateway;
```

The field name can also act as a fallback qualifier when `@Qualifier` is absent. Because names/qualifiers participate in determining context configuration, use **consistent field names across test classes** if you want Spring to reuse the context cache.

You can specify the bean explicitly by name:

```java
@MockitoBean(name = "legacyPaymentGateway")
private PaymentGateway gateway;
```

The new Framework API also supports class-level declarations using the `types` attribute (when using type-level declaration), for example:

```java
@MockitoBean(types = {ReportRepository.class, AuditClient.class})
class ReportControllerTest {
    // Mocks are registered in the test's ApplicationContext.
}
```

When multiple candidates of the same type exist, provide an explicit name/qualifier. With `@MockitoSpyBean`, a corresponding real bean must always exist to wrap.

### 4.4. Only Singleton Beans Can Be Overridden

Spring Framework's bean override mechanism supports **singleton beans only**. Attempting to replace or spy a bean of another scope such as prototype causes an error. If a bean is created via a `FactoryBean`, Spring overrides the object produced by the factory according to bean override rules; do not assume the mock replaces the `FactoryBean` instance itself.

## 5. Using the New Annotations in Spring Boot 3.4+ and 4.x

Example testing an MVC controller that needs to mock the service layer. Assumptions:

- `GET /api/reports` requires the `SCOPE_reports.read` authority.
- The controller calls `ReportService.findAll()`.
- The application's `SecurityFilterChain` is imported/loaded into the test slice.
- The test uses Spring Boot 3.4+ (Framework 6.2+) or Boot 4.x.

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(ReportController.class)
@Import(SecurityConfig.class)
class ReportControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportService reportService;

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void readerCanGetReports() throws Exception {
        when(reportService.findAll()).thenReturn(List.of());

        mvc.perform(get("/api/reports"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_other")
    void wrongAuthorityIsDenied() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isForbidden());
    }
}
```

This is a skeleton example; the `@WebMvcTest` import in the snippet uses the Boot 3.4/3.5 package. For Boot 4.x, replace it with `org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest` as shown in section 5.2. Replace `ReportController`, `ReportService`, `SecurityConfig`, and `findAll()` with your application's real classes. `@MockitoBean` only replaces the service dependency. **Authentication and authorization are still enforced by the Security filter chain** thanks to `@WithMockUser` and the loaded security configuration.

### 5.1. Why Do Test Slices Often Need Mock Beans?

`@WebMvcTest` loads only an MVC slice and does not automatically load all services/repositories of the application. If the controller has a constructor dependency on `ReportService`, the test may fail to start due to a missing bean. `@MockitoBean` creates a mock so the controller can be instantiated and the test can focus on HTTP mapping/authorization.

This does not mean mocking the service tests service logic. To test service logic, write a separate test using the real bean in a Spring context or an appropriate unit test.

### 5.2. Boot 4.x and Annotation Packages

In Boot 4.x, prefer stack-specific test starters (such as MVC test or WebFlux test) and Spring Framework annotations:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
```

Do not try to keep using:

```java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;
```

The legacy Boot annotations were deprecated for removal in Boot 3.4 and removed in Boot 4. If existing code still uses them, migrate to the Framework annotations and adjust attribute/target differences rather than merely renaming classes in imports.

**Boot test slice packages also changed in Boot 4.** In Boot 3.4/3.5, import:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
```

In Boot 4.x, use the corresponding web module packages:

```java
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
```

These are version-specific alternatives; do not import both sets in the same class. Boot 4 splits test auto-configuration by stack; in addition to updating packages, the corresponding MVC/WebFlux test starter must be on the test classpath.

## 6. Boot 3.0–3.3 Projects: Using `@MockBean`/`@SpyBean`

In Boot 3.0–3.3, Spring Framework did not yet have `@MockitoBean`/`@MockitoSpyBean` (added in Framework 6.2). Use the legacy Boot annotations:

```java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;

@WebMvcTest(ReportController.class)
class LegacyReportControllerTest {

    @MockBean
    ReportService reportService;

    @SpyBean
    ReportPolicy reportPolicy;
}
```

The snippet above only illustrates field placement; the test slice must have a real `ReportPolicy` bean to spy on, and the controller/service must match the test configuration. If you only need to mock a dependency not loaded in the slice, `@MockBean` creates the mock to satisfy injection.

When upgrading Boot 3.3 to 3.4, you can migrate test classes incrementally to the new Framework annotations. If legacy code must be kept during a transition period, Boot annotations still work in Boot 3.4 though the compiler emits deprecation warnings.

## 7. API Differences to Check When Migrating

Not every attribute across the two generations can be renamed mechanically.

| Legacy API (Boot) | New API (Framework) | Migration Notes |
|---|---|---|
| `@MockBean` | `@MockitoBean` | Mocks a bean in ApplicationContext |
| `@SpyBean` | `@MockitoSpyBean` | Spies/wraps a real bean |
| `classes = {...}` | `types = {...}` | Declares types when using class-level annotation |
| `name = "beanName"` | `name = "beanName"` | Selects a bean by name |
| `value = SomeType.class` (alias depending on usage) | Field type or `types` | Prefer field declaration for clarity |
| `answer = Answers...` | `answers = Answers...` | New attribute name is plural |
| `reset = MockReset.AFTER` | `reset = MockReset.AFTER` | Both support resetting mocks/spies |
| `extraInterfaces`, `serializable` | Corresponding attributes on `@MockitoBean` | Check Javadoc for the Framework minor version in use |
| Legacy Boot placement on `@Configuration` | Not strictly equivalent | Move annotation to test class/field or use supported new declaration style |

When migrating, search for all imports:

```text
org.springframework.boot.test.mock.mockito.MockBean
org.springframework.boot.test.mock.mockito.SpyBean
org.springframework.boot.test.mock.mockito.MockBeans
org.springframework.boot.test.mock.mockito.SpyBeans
```

Then update each occurrence and check:

1. Is the annotation on a field, class, or `@Configuration`?
2. Is the bean identified by type or name?
3. Are there multiple candidates of the same type?
4. Is the mock replacing a bean whose real logic the test needs to verify?
5. Does the test context still load the same security chain?
6. Is the `spring-test` Framework dependency at least 6.2 to provide the new APIs?

Do not run project-wide blind search-and-replace without inspecting each case: the declaration style and semantics of the new API have differences.

## 8. Using Mocks/Spies While Still Verifying Spring Security

This section is especially important for the Spring Security Testing module. Mocks and spies isolate **collaborators**, while security tests must preserve **the object and mechanism under test**.

### 8.1. Mock the Repository/Client, Keep the Service with Method Security

Suppose `ReportService` is a bean carrying `@PreAuthorize`, while `ReportRepository` is merely a data-access dependency:

```java
@Service
class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public List<Report> findAll() {
        return repository.findAll();
    }
}
```

A method security test should **mock the repository**, while injecting the real `ReportService` from the context:

```java
@SpringJUnitConfig(classes = {ServiceConfig.class, SecurityConfig.class})
class ReportServiceSecurityTest {

    @Autowired
    ReportService reportService;

    @MockitoBean
    ReportRepository repository;

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void readerCanRead() {
        when(repository.findAll()).thenReturn(List.of());
        assertEquals(0, reportService.findAll().size());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_other")
    void wrongScopeIsRejected() {
        assertThrows(AccessDeniedException.class,
                () -> reportService.findAll());
    }
}
```

The example requires JUnit, Spring Security Test, Mockito, `AccessDeniedException`, `assertThrows` imports, and configuration enabling `@EnableMethodSecurity`. Key point: `ReportService` remains a real Spring-created bean proxied to enforce `@PreAuthorize`; only the repository is mocked.

### 8.2. Why You Should Not Mock the Bean Carrying Method Security Itself

`@MockitoBean` replaces a bean with a Mockito mock. The mock is registered as a replacement object and does not run the bean's real logic. In the bean override mechanism, the mock object is substituted directly and may **not be wrapped in a Spring AOP proxy** like the original bean.

Therefore, if you replace a `@PreAuthorize`-annotated `ReportService` with `@MockitoBean ReportService reportService` and call `reportService.findAll()`, you may be calling the mock directly rather than going through the security proxy. Such a test does not prove `@PreAuthorize` works.

Practical rules:

- To test method security on `ReportService`: keep the real `ReportService`, mock `ReportRepository` or external APIs.
- To test an HTTP controller: keep the controller and security filter chain, mock the collaborator services called by the controller.
- To test real service behavior while observing calls: consider spying on the appropriate bean, verifying that proxy/AOP still runs and no unwanted side effects occur.
- If the goal is to test how the caller interacts with a mock, that tests the caller's orchestration; never conclude the mocked bean's own logic was tested.

### 8.3. Spies and AOP Proxies

`@MockitoSpyBean` wraps an instance of a real bean. For beans already proxied by Spring AOP, the proxy can still surround the spy per Framework support mechanisms. Even so, verify actual runtime behavior when `@Transactional`, `@PreAuthorize`, `@Cacheable`, or custom advisors are present.

When spying on a bean with side effects, avoid invoking the real method during stubbing:

```java
doReturn(List.of()).when(reportService).findAll();
```

Do not use spies as the default solution for every test. Mocking collaborators is usually clearer and better isolated; spies are useful when most real behavior must remain intact while controlling one specific method.

## 9. Using `@MockitoBean` with WebFlux

Spring Framework's new bean override annotations are not tied specifically to Servlet. They replace beans in `ApplicationContext`, so they can be used in WebFlux test contexts when the classpath and test configuration match.

Reactive test skeleton example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.mockito.Mockito.when;

@WebFluxTest(ReportHandler.class)
@Import(ReactiveSecurityConfig.class)
class ReportHandlerTest {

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

This is an illustrative WebFlux example assuming the handler calls `ReportService` returning `Flux<Report>`, the security config requires role `ANALYST`, and the slice loads the required handler/config. Add imports for `Flux` and the application's domain types. `@MockitoBean` replaces the service; Spring Security Test's `mockUser()` sets the user for the **Reactive request**. The two APIs serve different roles.

For Boot 3.0–3.3, replace the `MockitoBean` import with `org.springframework.boot.test.mock.mockito.MockBean`. For Boot 3.4+ and 4.x, prefer the new Framework annotation.

In the WebFlux example above, the `WebFluxTest` import illustrates the Boot 3.x package. For Boot 4.x, use `org.springframework.boot.webflux.test.autoconfigure.WebFluxTest` and the `spring-boot-starter-webflux-test` starter.

## 10. Common Mistakes

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Cannot resolve `MockitoBean` | `spring-test` is below 6.2 or test dependency is missing | Check Framework version and test classpath |
| Cannot resolve `MockBean` after Boot 4 upgrade | Legacy Boot annotation was removed | Switch to `org.springframework.test.context.bean.override.mockito.MockitoBean` |
| `@MockitoSpyBean` reports no bean found | No real bean exists or multiple candidates exist | Load the proper configuration, use qualifier/name, and ensure exactly one bean is selected |
| `@MockitoBean(enforceOverride = true)` fails in `@WebMvcTest` | Service is excluded from the web slice so it does not exist yet | Remove enforce if intentionally creating a mock for the slice, or choose a broader test context |
| Controller test fails to start | Controller has an unsatisfied dependency | Mock the collaborator with the appropriate annotation |
| Method security test always permits access | Mock replaced the protected bean itself, bypassing the proxy | Mock downstream dependencies and keep the real service bean |
| Spy executes real method during stubbing | Used `when(spy.method())` | Use `doReturn`, `doThrow`, or `doNothing` as appropriate |
| Context cache grows unexpectedly | Differing field names/qualifiers across test classes or varying mock setups | Use consistent qualifiers and field names, share common configuration |
| Mock retains state across tests | Reset mode changed or parallel tests share mutable state | Check `reset`, avoid shared state, and design independent tests |
| HTTP test returns unexpected status | Bean mock only satisfies a dependency; Security chain/policy may not be loaded | Check `@Import`, filter chain, `@WithMockUser`, or stack-specific mutators |

### 10.1. Warning When Using Annotations in a Context Hierarchy

If a test uses `@ContextHierarchy`, the new bean overrides may apply across multiple context levels by default. When you want to mock a bean at only one specific level, use the `contextName` attribute matching the name configured on `@ContextConfiguration(name = "...")`. This is an advanced scenario; configure it only when your project actually uses a context hierarchy.

### 10.2. Mock Reset and Test Ordering

The new annotations reset mocks/spies after each test method by default (`MockReset.AFTER`). If you change the reset mode, ensure tests do not depend on leftover invocations or stubs from previous methods. With parallel test execution, avoid sharing a mutable mock across tests without proper isolation.

## 11. Checklist for Choosing and Migrating APIs

Before writing or converting annotations, check:

| Question | Decision |
|---|---|
| Boot 3.0–3.3 / Framework 6.0–6.1? | Use Boot's `@MockBean`/`@SpyBean` or manual Mockito |
| Boot 3.4–3.5 / Framework 6.2? | Prefer `@MockitoBean`/`@MockitoSpyBean`; legacy Boot API remains deprecated during transition |
| Boot 4.x / Framework 7.x? | Use the new Framework API; remove legacy Boot imports |
| Non-Boot with Framework 6.2+? | Use the new annotations from `spring-test` and add Mockito test dependencies |
| Must the mocked bean already exist? | `@MockitoBean(enforceOverride = true)` |
| Need to spy on a real bean? | `@MockitoSpyBean`, ensuring exactly one candidate |
| Multiple beans of the same type? | Explicit `@Qualifier` or bean name |
| Testing method security? | Keep the protected service as a real bean; mock downstream collaborators |
| Servlet or Reactive test? | Pick `MockMvc`/Servlet mutators or `WebTestClient`/Reactive mutators respectively |
| Test returns wrong status? | Check the security chain and policy; do not assume the mock annotation is at fault |

## 12. Practice Exercise

Suppose an application has:

- `ReportController` handling HTTP requests.
- `ReportService` with `@PreAuthorize("hasAuthority('SCOPE_reports.read')")`.
- `ReportRepository` accessing data.
- `SecurityFilterChain` protecting endpoint `GET /api/reports`.

Follow these steps:

1. Create a service test using a Spring context, injecting the real `ReportService` and mocking `ReportRepository`. Write one allowed case with `SCOPE_reports.read` and one denied case lacking the scope.
2. Create `@WebMvcTest(ReportController.class)`, import the Security configuration, mock `ReportService`, and test anonymous/valid scope/wrong scope.
3. If your project uses Boot 3.3, implement with `@MockBean`; upgrade the test stack to Boot 3.4/Framework 6.2 and migrate to `@MockitoBean`.
4. Create a spy on a side-effect-free policy bean, verify a method is called, and try stubbing with `doReturn(...)`.
5. Replace the mock bean with `@MockitoBean(enforceOverride = true)` in a full context and observe the outcome when the real bean exists vs. does not exist.
6. Explicitly state which test verifies the HTTP filter chain, which test verifies method security, and which test only verifies controller orchestration.

**Completion criteria:** the learner chooses the right annotation for the version, avoids mocking away the bean under security testing, and explains why mocking a service in a controller slice does not replace method security tests on that service.

## 13. Official References

- [Spring Framework — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): override strategies, qualifiers, context hierarchy, singletons, and AOP proxies.
- [Spring Framework 6.2 — `@MockitoBean` Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html): attributes, package, and usage requirements.
- [Spring Framework 6.2 — `@MockitoSpyBean` Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoSpyBean.html): spy beans and candidate selection rules.
- [Spring Boot 3.4 Release Notes — Deprecation of `@MockBean` and `@SpyBean`](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.4-Release-Notes): deprecation milestone and migration differences.
- [Spring Boot 3.4 — `@MockBean` Javadoc](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html): legacy package, deprecated since 3.4.0 for removal in 4.0.0.
- [Spring Boot 4 — `@WebMvcTest` Javadoc](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/webmvc/test/autoconfigure/WebMvcTest.html) and [`@WebFluxTest` Javadoc](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/webflux/test/autoconfigure/WebFluxTest.html): new stack-specific test slice packages.
- [Spring Security — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html) and [Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): combining bean mocks with authentication/authorization testing.

> **Remember:** `@MockitoBean` and `@MockitoSpyBean` solve replacing or observing **application beans** in the test context. `@WithMockUser`, `jwt()`, `mockJwt()`, and security mutators solve **identities and secured requests**. For a Spring Security test to be meaningful, pick the right tool for each layer and preserve the security component the test is meant to prove.
