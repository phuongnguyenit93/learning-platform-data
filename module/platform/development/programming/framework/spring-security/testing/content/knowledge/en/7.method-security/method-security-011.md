# Do Not Mock the Very Method Under Authorization Testing

## 1. Why Does Mocking the Wrong Object Render Security Tests Meaningless?

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications. A method security test needs to prove that Spring genuinely evaluates permissions before allowing the business method to run.

A common mistake is mocking the very service that carries the security annotation. For example, `ReportService.read()` has `@PreAuthorize`, yet the test replaces `ReportService` with a Mockito mock and configures `when(read(...)).thenReturn(...)`. At that point the test mainly verifies mock behavior or how the controller invokes its dependency. It no longer proves that the real method body passed through the method-security interceptor and that the policy was enforced.

Key principles:

- **Keep the bean containing the protected method as a real Spring-managed bean.**
- **Mock downstream dependencies** such as repositories, gateways, or HTTP clients to control data and avoid infrastructure dependencies.
- Invoke the service through the Spring proxy in tests; use `@WithMockUser` or request post-processors to supply `Authentication`.
- Include both allowed and denied tests. Denied cases must prove the business method did not run—for instance, that the repository was never called.

After this lesson, you will be able to:

- Distinguish mocking the protected service from mocking the repository that the service uses.
- Explain why `@Mock`, `@InjectMocks`, `@MockBean`, or `@MockitoBean` on the service can cause tests to skip security logic.
- Write a `@SpringBootTest` keeping the real service while replacing dependencies with `@MockitoBean`.
- Test sufficient authority, missing authority, and anonymous cases using `@WithMockUser`/`@WithAnonymousUser`.
- Verify the HTTP path with `MockMvc` while keeping both the controller and service real.
- Apply the same principle to WebFlux, `Mono`, and `WebTestClient`.
- Know when mocking a service is appropriate for controller slice tests, and why those tests do not replace authorization integration tests.

> **Example versions:** Main Servlet examples use Spring Boot 3.4+ / Spring Framework 6.2+ to demonstrate `@MockitoBean` from Spring Test. On Spring Boot 3.3 and earlier, use Spring Boot's `@MockBean`. Reactive examples require WebFlux and Reactive Method Security enabled separately. Use the API matching your project's dependency versions.

## 2. The Boundary Between Real Objects and Mocked Dependencies

A protected service typically has this structure:

~~~mermaid
flowchart LR
    A["Test / Controller"] --> B["Spring proxy of ReportService"]
    B --> C["Method-security interceptor"]
    C --> D["Real ReportService"]
    D --> E["Mock ReportRepository"]
    E --> D
    D --> B
    B --> A
~~~

Tests must preserve the path from caller through proxy and interceptor to the real service. The mock repository merely supplies predictable data results.

| Component | In a method security test | Reason |
|---|---|---|
| `ReportService` with `@PreAuthorize` | Real bean, injected by Spring | This is the object whose interceptor and policy are under test. |
| `ReportRepository` | Mockito mock | Controls data and verifies whether the query ran or was blocked. |
| Controller | Real bean in HTTP integration tests | Verifies requests actually invoke the protected service. |
| `Authentication` | `@WithMockUser` or request post-processor | Supplies deterministic principal and authorities. |
| Database, remote API | Can be replaced with appropriate mocks/fakes | Real infrastructure is unnecessary to test method security decisions. |

Example service:

~~~java
import java.util.Optional;

public interface ReportRepository {
    Optional<Report> findById(String id);
}
~~~

~~~java
public record Report(String id, String title) {
}
~~~

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    private final ReportRepository repository;

    public ReportService(ReportRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('report:read')")
    public Report read(String id) {
        return repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                "Report not found: " + id
            ));
    }
}
~~~

Method security configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

When testing `ReportService.read()`, do not mock `ReportService`. Instead, mock `ReportRepository` and call the real `ReportService` through an `@Autowired` field.

## 3. Anti-Pattern: Mocking the Very Service Under Test

An example unsuitable for testing method security:

~~~java
@SpringBootTest
class ReportControllerTest {

    @MockitoBean
    ReportService reportService;

    @Autowired
    MockMvc mvc;

    @Test
    void controllerReturnsMockedReport() throws Exception {
        when(reportService.read("r-1"))
            .thenReturn(new Report("r-1", "Quarterly report"));

        mvc.perform(get("/reports/r-1")
                .with(user("lan").authorities(
                    new SimpleGrantedAuthority("report:write"))))
            .andExpect(status().isOk());
    }
}
~~~

This test can be useful if the goal is solely checking how the controller maps responses or invokes its dependency. However, it does not prove `@PreAuthorize("hasAuthority('report:read')")` on the real implementation is enforced. A Mockito mock can return stubbed data without running the body of `ReportService.read()`.

Depending on how beans are replaced and proxies are built, runtime details can vary; the key takeaway is that **you cannot use a mocked service as proof that policies on the real implementation ran**. A security test must keep the real service in the application context and verify both allowed and denied outcomes.

The following forms have the same problem if used to replace the very object under test:

~~~java
@Mock
ReportService reportService;

@InjectMocks
ReportController controller;
~~~

Or:

~~~java
@MockBean
ReportService reportService;
~~~

`@Mock` creates a Mockito mock outside the Spring context. `@InjectMocks` constructs an object via Mockito without adding a Spring method-security proxy. `@MockBean`/`@MockitoBean` replaces the bean in the context with a mock. None of the three is suitable for proving the real `ReportService` interceptor works.

## 4. The Right Way: Mock the Repository, Keep the Real Service

### 4.1. Using `@MockitoBean` with Spring Framework 6.2+

`@MockitoBean` replaces a dependency in the Spring context with a Mockito mock. Place the annotation on the repository, not on the service under test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class ReportServiceMethodSecurityTest {

    @Autowired
    ReportService reports;

    @MockitoBean
    ReportRepository repository;

    @Test
    @WithMockUser(
        username = "lan",
        authorities = "report:read"
    )
    void callerWithReadAuthorityCanRead() {
        when(repository.findById("r-1"))
            .thenReturn(Optional.of(
                new Report("r-1", "Quarterly report")
            ));

        Report result = reports.read("r-1");

        assertEquals("r-1", result.id());
        assertEquals("Quarterly report", result.title());
        verify(repository).findById("r-1");
    }

    @Test
    @WithMockUser(
        username = "lan",
        authorities = "report:write"
    )
    void callerWithoutReadAuthorityIsDeniedBeforeRepositoryCall() {
        assertThrows(
            AccessDeniedException.class,
            () -> reports.read("r-1")
        );

        verifyNoInteractions(repository);
    }

    @Test
    @WithAnonymousUser
    void anonymousCallerIsDeniedBeforeRepositoryCall() {
        assertThrows(
            AccessDeniedException.class,
            () -> reports.read("r-1")
        );

        verifyNoInteractions(repository);
    }
}
~~~

The crucial check in the second and third tests is `verifyNoInteractions(repository)`. It demonstrates that the denial occurred before the method body ever called the repository. If the service were replaced by a mock, the test could no longer prove this ordering.

Spring Security Test sets up `Authentication` for the test via `@WithMockUser` or `@WithAnonymousUser`. The Spring method-security proxy wraps the real `ReportService`; Mockito replaces only `ReportRepository`. `@SpringBootTest` must load a configuration with `@EnableMethodSecurity`.

### 4.2. Using `@MockBean` on Older Spring Boot Versions

On Spring Boot 3.3 and earlier, use `@MockBean`:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;

@SpringBootTest
class ReportServiceMethodSecurityTest {

    @Autowired
    ReportService reports;

    @MockBean
    ReportRepository repository;

    // Tests and Mockito stubbing/assertions are identical to the example above.
}
~~~

Spring Boot 3.4 deprecated `@MockBean` in favor of Spring Framework's `@MockitoBean`. Follow whichever API your project version provides; the principle stays the same: mock the repository or collaborator, and keep the `@PreAuthorize` service as a real bean.

### 4.3. Why Not Use Pure Mockito Unit Tests Alone?

A plain unit test can test service logic with a mocked repository:

~~~java
@ExtendWith(MockitoExtension.class)
class ReportServiceUnitTest {

    @Mock
    ReportRepository repository;

    @InjectMocks
    ReportService reports;

    @Test
    void returnsReportWhenRepositoryFindsIt() {
        when(repository.findById("r-1"))
            .thenReturn(Optional.of(
                new Report("r-1", "Quarterly report")
            ));

        assertEquals("r-1", reports.read("r-1").id());
    }
}
~~~

This test has no Spring context, no `@EnableMethodSecurity`, and no proxy. It tests the Java method body; it is not a method-security test. Even with an empty `SecurityContext`, depending on how it is invoked, the method runs as a plain Java object.

Keep plain unit tests for business logic if helpful, but add integration tests with the Spring proxy to verify security annotations.

## 5. Tests Must Prove Both Branches

A test covering only valid users can pass even when method security is disabled. That is why negative tests are essential: callers lacking permission must be blocked.

| Scenario | Authentication | Expected result | Repository |
|---|---|---|---|
| Authorized | `report:read` | Returns `Report` | Invoked |
| Missing permission | `report:write` | `AccessDeniedException` | Not invoked |
| Anonymous | `AnonymousAuthenticationToken` | `AccessDeniedException` in method test | Not invoked |
| Data not found after authorization succeeds | `report:read` | Business/not-found error | Invoked |
| No `Authentication` in context | Empty context | Denied under modern method security configuration | Not invoked |

The "data not found" case differs from "missing permission": the user passed authorization, the method body ran, and only then did the repository fail to find a record. Do not assert `AccessDeniedException` for that business error.

You can also add a test for an empty `SecurityContext`:

~~~java
import org.springframework.security.core.context.SecurityContextHolder;

@Test
void emptySecurityContextDoesNotReachRepository() {
    SecurityContextHolder.clearContext();

    assertThrows(
        AccessDeniedException.class,
        () -> reports.read("r-1")
    );

    verifyNoInteractions(repository);
}
~~~

In modern Spring Security using authorization managers, an ungranted expression typically raises `AccessDeniedException`/`AuthorizationDeniedException`. A legacy interceptor or configuration may throw `AuthenticationCredentialsNotFoundException` on an empty context. If your project behaves differently, assert the exception matching your active interceptor/version; the key verification is that the repository is never called.

## 6. Testing HTTP with `MockMvc` Without Mocking the Service

When testing HTTP, keep both the controller and `ReportService` real. Replace only the repository:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/reports")
public class ReportController {

    private final ReportService reports;

    public ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/{id}")
    public Report read(@PathVariable String id) {
        return reports.read(id);
    }
}
~~~

Test HTTP configuration letting requests reach the controller so method security decides:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class TestHttpSecurityConfig {

    @Bean
    SecurityFilterChain testSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

`permitAll()` is only to isolate method security in this exercise. Real applications must define appropriate URL authorization.

`MockMvc` test:

~~~java
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ReportControllerSecurityTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportRepository repository;

    @Test
    void authorizedRequestUsesRealServiceAndReturnsReport() throws Exception {
        when(repository.findById("r-1"))
            .thenReturn(Optional.of(
                new Report("r-1", "Quarterly report")
            ));

        mvc.perform(get("/reports/r-1")
                .with(user("lan").authorities(
                    new SimpleGrantedAuthority("report:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("r-1"));
    }

    @Test
    void unauthorizedRequestIsRejectedBeforeRepositoryCall()
            throws Exception {
        mvc.perform(get("/reports/r-1")
                .with(user("lan").authorities(
                    new SimpleGrantedAuthority("report:write"))))
            .andExpect(status().isForbidden());

        verifyNoInteractions(repository);
    }
}
~~~

This is a meaningful integration test: the request goes through `MockMvc`, the real controller calls the real service, the method-security proxy checks authorities, and the mock repository proves the service body did not run upon denial.

If a test uses `@WebMvcTest(ReportController.class)` with `@MockitoBean ReportService`, that is a controller slice test. It remains useful for checking JSON mapping or HTTP contracts, yet it does not test `@PreAuthorize` on `ReportService`. Name tests accurately for their scope so maintainers do not misunderstand what is guaranteed.

## 7. When Is Mocking a Service Reasonable?

Mocking a service is not always wrong. It is wrong when the test is used as evidence for method security policies declared on that service.

Appropriate cases:

- Controller slice tests checking only request mapping, input validation, status/response formatting, and that the controller delegates to the service.
- Testing another client or adapter that invokes a service interface and only needs to verify orchestration.
- UI/API contract tests independent of service implementation.

Inappropriate cases:

- Proving `@PreAuthorize` on a service actually blocks callers lacking an authority.
- Testing `@PostAuthorize` against return values of the real service.
- Verifying `@PreFilter`/`@PostFilter` filtered arguments or results.
- Proving the method-security proxy is active along the production call path.

| Test goal | Service | Repository/gateway | Appropriate tool |
|---|---|---|---|
| Pure Java logic | Real object instantiated with Mockito | Mock | JUnit + Mockito |
| Method security | Real bean via Spring proxy | Mock | `@SpringBootTest` + `@WithMockUser` |
| Controller mapping | May be mocked | Irrelevant | `@WebMvcTest` |
| HTTP + method security | Real bean | Mock | `@SpringBootTest` + `MockMvc` |
| Reactive method security | Real Reactive bean via proxy | Mock | `@SpringBootTest` + `WebTestClient` |

## 8. Caution with `@SpyBean` and Mockito Spies

A Mockito spy calls real methods by default when unstubbed. However, combining spies with Spring AOP proxies can stack multiple proxy layers or obscure advice ordering. Stubbing like `when(spy.read(...)).thenReturn(...)` can even invoke the real method while configuring the stub.

If the goal is testing method security, you do not need to spy on the service to verify a method was called. Mock the collaborator and call `verify` on the collaborator. To observe service side effects, use a mock repository, mock event publisher, or a dedicated test recorder.

With Spring Framework 6.2+, `@MockitoSpyBean` can wrap a bean in a spy; older Spring Boot versions provide `@SpyBean`. These tools fit certain integration tests, yet should not replace tests using real method-security beans and clear proxy call paths. When forced to use a spy, write a negative test verifying unauthorized callers are still denied before collaborators run.

## 9. Reactive WebFlux: Keep the Real Service, Mock the Reactive Repository

The same principle applies to WebFlux. Do not mock a Reactive service with `@PreAuthorize` if you are testing reactive method security. Keep the service real and mock the `Mono`-returning repository.

Reactive repository:

~~~java
import reactor.core.publisher.Mono;

public interface ReactiveReportRepository {
    Mono<Report> findById(String id);
}
~~~

Reactive service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveReportService {

    private final ReactiveReportRepository repository;

    public ReactiveReportService(ReactiveReportRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('report:read')")
    public Mono<Report> read(String id) {
        return repository.findById(id);
    }
}
~~~

Enabling Reactive Method Security:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
public class ReactiveTestSecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveTestFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .anyExchange().permitAll())
            .build();
    }
}
~~~

Reactive controller:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/reactive/reports")
public class ReactiveReportController {

    private final ReactiveReportService reports;

    public ReactiveReportController(ReactiveReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/{id}")
    public Mono<Report> read(@PathVariable String id) {
        return reports.read(id);
    }
}
~~~

`WebTestClient` test with `@MockitoBean` on the repository:

~~~java
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;

import reactor.core.publisher.Mono;

@SpringBootTest
class ReactiveReportMethodSecurityTest {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    ReactiveReportRepository repository;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void authorizedCallerReceivesReport() {
        when(repository.findById("r-1"))
            .thenReturn(Mono.just(
                new Report("r-1", "Quarterly report")
            ));

        client.mutateWith(mockUser("lan").authorities(
                new SimpleGrantedAuthority("report:read")))
            .get().uri("/reactive/reports/r-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.id").isEqualTo("r-1");
    }

    @Test
    void callerWithoutReadAuthorityIsDeniedBeforeRepositoryCall() {
        client.mutateWith(mockUser("lan").authorities(
                new SimpleGrantedAuthority("report:write")))
            .get().uri("/reactive/reports/r-1")
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(repository);
    }
}
~~~

The example requires running WebFlux and loading `ReactiveTestSecurityConfig`, the real controller, and the real service. `WebTestClient` subscribes to the publisher and supplies `Authentication` via Reactive `SecurityContext`. The mock repository returns a `Mono` so the service stays reactive; do not call `block()` inside the service or policy.

On Spring Boot 3.3 and earlier, replace `@MockitoBean` with `@MockBean` from Spring Boot Test. Still keep the real `ReactiveReportService` in the application context.

## 10. Common Errors and How to Fix Them

| Symptom | Cause | How to fix |
|---|---|---|
| User lacking permission still receives data in tests. | Service with `@PreAuthorize` was replaced with a mock. | Keep the real service; mock only the repository/gateway. |
| `@WithMockUser` test passes green without proving method security. | Test invokes an object created with `new` or `@InjectMocks`. | Use a Spring context, inject the proxied bean, and add negative tests. |
| Controller slice test returns 200 for an unauthorized user. | `@WebMvcTest` uses a mocked service, so method annotations on the implementation never run. | Use `@SpringBootTest` + `MockMvc` for authorization integration tests. |
| Repository is called despite caller lacking authority. | Method security not enabled, call bypasses proxy, or test invokes a mock service. | Check `@EnableMethodSecurity`, real bean, and `verifyNoInteractions`. |
| `@MockitoBean` annotation not found. | Project's Spring Framework/Spring Boot version is older. | Use `@MockBean` for your version, or upgrade framework if `@MockitoBean` is desired. |
| `@MockitoBean` placed on `ReportService` makes tests return only stubbed data. | Bean was replaced by a mock; real method body and policy are untested. | Move the mock to `ReportRepository`. |
| Spy calls real method during stubbing. | Using `when(spy.method())` on a spy. | Avoid spying on the service; if truly needed, understand `doReturn` and test proxying separately. |
| Negative test receives a database error instead of `AccessDeniedException`. | Mock repository was unstubbed or method body executed. | Stub data for allowed cases; for denied cases, verify the repository was never called. |
| WebFlux test does not deny wrong-authority users. | Service is mocked or Reactive Method Security is not enabled. | Keep the real service, enable `@EnableReactiveMethodSecurity`, and use `WebTestClient` with `mockUser`. |
| Mockito mock of reactive repository returns `null`. | `Mono`/`Flux` was not stubbed for the allowed case. | Return `Mono.just(...)`, `Mono.empty()`, or an appropriate publisher. |
| Only valid-user tests exist. | If the interceptor is disabled, happy paths can still pass. | Require missing-authority tests and verify collaborators did not run. |

## 11. Practice Exercises and Completion Criteria

1. Create `ReportRepository`, `ReportService` with `@PreAuthorize("hasAuthority('report:read')")`, and enable `@EnableMethodSecurity`.
2. Write a misplaced test replacing `ReportService` with a Mockito mock. Observe that this test only proves the mock returns stubbed data, not that the policy on the implementation is enforced.
3. Rewrite it with `@SpringBootTest`, `@Autowired` real `ReportService`, and `@MockitoBean ReportRepository`.
4. Use `@WithMockUser(authorities = "report:read")` to verify an authorized reader receives data from the mock repository.
5. Use `@WithMockUser(authorities = "report:write")` to verify an unauthorized caller receives `AccessDeniedException` and the repository sees zero interactions.
6. Use `@WithAnonymousUser` to verify anonymous callers are blocked.
7. Add the real controller, use `MockMvc`, and mock only the repository; verify authorized requests return 200 and unauthorized requests return 403.
8. On WebFlux, create `ReactiveReportService` returning `Mono`, keep the service real while mocking `ReactiveReportRepository`, and use `WebTestClient` to test valid and invalid authorities.
9. Replace the mock repository with a fake test implementation if complex queries must be tested; never replace the protected service itself.
10. Name tests according to their scope—business unit test, controller slice test, or method-security integration test—so reviewers know precisely what is proven.

**Completion criteria:** Tests must invoke methods on the real Spring bean carrying the security annotation. Dependencies are mocked to control data. Callers with matching authorities are allowed; callers lacking authorities or anonymous callers are denied before the repository runs. For HTTP, both controller and service are real beans; for Reactive, publishers are subscribed within Reactor `SecurityContext` via `WebTestClient`.

## References

- [Spring Security 6.5 — Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html)
- [Spring Security 6.5 — Testing Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/test/method.html)
- [Spring Framework 6.2 — MockitoBean API](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html)
- [Spring Boot 3.4 — MockBean API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html)
- [Spring Security 6.5 — Reactive Method Security](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/method.html)
