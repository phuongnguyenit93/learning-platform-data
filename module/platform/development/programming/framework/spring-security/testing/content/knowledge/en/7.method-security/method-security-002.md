# Calling Proxied Spring Beans to Pass Through the Authorization Layer

## 1. Lesson Objectives

In the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. When using `@PreAuthorize` or similar security annotations, merely seeing the annotation in source code is not enough to conclude that a method is protected. What decides this is **whether the call passes through a Spring bean with the method-security interceptor applied**.

After this lesson, you will be able to:

- Explain the roles of the Spring AOP proxy, target, and method-security interceptor.
- Distinguish calls from another bean via dependency injection from direct calls on objects created with `new` or via `this`.
- Write services and controllers with clear security boundaries, handling self-invocation, `private`/`final` methods, and common proxy types.
- Use `@WithMockUser` to test real beans, combined with MockMvc or WebTestClient to verify the path from HTTP to the service and both allowed and denied cases.
- Read test results at the proper layer: Java method exceptions differ from HTTP 401/403 status codes; mock JWT/OAuth2/OIDC helpers do not verify real token signatures.

**Version context:** The Servlet examples below use Spring Security 6.x and familiar test imports from Spring Boot 3.x. Spring Security 7.x also uses the modern method security mechanism, though some Boot 4.x test auto-configuration packages differ from Boot 3.x. When a project uses a different version, check the resolved dependencies and corresponding imports. In legacy Spring Security 5.x, you may encounter `@EnableGlobalMethodSecurity(prePostEnabled = true)`; `@EnableMethodSecurity` was introduced in Spring Security 5.6 and is what modern configurations typically use.

## 2. Where Does the Proxy Sit on the Method Call Path?

Suppose the API `GET /reports/42` calls a service that reads reports, and the service method requires the `report:read` authority. In standard proxy mode, Spring Security creates or participates in Spring's AOP infrastructure to intercept calls to methods with declared policies.

~~~mermaid
flowchart TD
    A["Client or test"] --> B["Controller / calling bean"]
    B --> C["Injected bean: AOP proxy"]
    C --> D{"Method-security interceptor: authorized?"}
    D -- "Yes" --> E["Target: run business method"]
    D -- "No" --> F["AccessDeniedException"]
    E --> G["Return result"]
    H["new Service() / this.securedMethod()"] -. "Bypass proxy" .-> E
~~~

Three key concepts:

| Component | Responsibility | Indicator in tests |
|---|---|---|
| Target | Object that executes the business logic. | Calling the target directly can bypass advice. |
| Proxy | Entry point provided by Spring; routes calls through advisors/interceptors. | Bean retrieved from `ApplicationContext` and called through an injected dependency. |
| Method-security interceptor | Evaluates `@PreAuthorize`, `@PostAuthorize`, or enabled policies based on `Authentication` and invocation data. | An unauthorized caller must be denied before the method body runs for `@PreAuthorize`. |

Spring AOP proxies typically take two forms:

- **JDK dynamic proxy:** represents the target's interfaces. Injecting the interface is the stable approach when this form is used; trying to inject the implementation type may be incompatible.
- **Class-based proxy (CGLIB):** creates a subclass of the target. Therefore, a `final` class or `final` method cannot be overridden to weave advice in the normal way; `private` methods are also not proxy interception points.

Depending on Spring Boot configuration, Spring AOP, and the application's auto-proxy policy, the runtime may choose one of these two forms. `@EnableMethodSecurity` offers a `proxyTargetClass` option to explicitly force class-based proxies when needed. Even so, **changing the proxy type does not solve self-invocation** in proxy mode. This lesson focuses on proxy mode and does not go deep into AspectJ weaving.

Some annotations intercept before execution, such as `@PreAuthorize`; `@PostAuthorize` checks after the method returns a result. Do not rely solely on post-checks to protect operations with side effects such as deleting data or transferring money: the method body may already have executed the action before access is denied.

## 3. Enabling the Right Configuration and Preparing the Spring Test Context

In a Spring Boot Servlet project, you need web, security, and the appropriate test dependencies. Maven example with Spring Boot's BOM managing versions:

~~~xml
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
~~~

Do not manually specify a `spring-security-test` version different from the Spring Security group managed by the BOM. In a Gradle project, the corresponding dependencies are `implementation` for the web/security starters and `testImplementation` for `spring-boot-starter-test`/`spring-security-test`.

Enable method security in a `@Configuration` class loaded by the Spring context:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

In modern Spring Security, `@EnableMethodSecurity` enables `@PreAuthorize` and `@PostAuthorize` by default. If you need `@Secured` or Jakarta `@RolesAllowed`, you must explicitly enable the corresponding flags:

~~~java
@EnableMethodSecurity(securedEnabled = true, jsr250Enabled = true)
~~~

Merely adding the security starter or placing `@PreAuthorize` on a class instantiated with `new` is not enough to activate authorization checks. For annotations to take effect, both the method security configuration and the business bean must live in `ApplicationContext`, and calls must pass through the proper interception path.

## 4. Creating a Safe Call Path: Controller → Bean Interface → Service

Let us build a small example where the controller does not instantiate the service directly. Defining an interface keeps the code working even when the proxy is a JDK dynamic proxy:

~~~java
// ReportOperations.java
public interface ReportOperations {
    String readReport(String id);
    String deleteReport(String id);
}
~~~

The implementation is a Spring bean carrying the authorization annotations:

~~~java
// ReportService.java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ReportService implements ReportOperations {

    @Override
    @PreAuthorize("hasAuthority('report:read')")
    public String readReport(String id) {
        return "REPORT-" + id;
    }

    @Override
    @PreAuthorize("hasRole('ADMIN')")
    public String deleteReport(String id) {
        // A real project would delete via a repository.
        return "DELETED-" + id;
    }
}
~~~

The controller injects the interface via its constructor:

~~~java
// ReportController.java
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/reports")
public class ReportController {

    private final ReportOperations reports;

    public ReportController(ReportOperations reports) {
        this.reports = reports;
    }

    @GetMapping("/{id}")
    public String read(@PathVariable String id) {
        return reports.readReport(id);
    }

    @DeleteMapping("/{id}")
    public String delete(@PathVariable String id) {
        return reports.deleteReport(id);
    }
}
~~~

The line `reports.readReport(id)` invokes the method on **a Spring-provided reference**. When method security is applied to the bean, the proxy can evaluate the policy before calling the actual `ReportService`.

In this example:

- `hasAuthority('report:read')` requires the exact authority string `report:read`.
- `hasRole('ADMIN')` requires the `ROLE_ADMIN` authority by default.
- `@WithMockUser(authorities = "report:read")` supplies the read permission; `@WithMockUser(roles = "ADMIN")` supplies `ROLE_ADMIN`.
- If the application is a JWT resource server, a scope like `reports.read` is typically converted into `SCOPE_reports.read` by the default converter. Authorization expressions must match the actual converter; do not assume roles, scopes, and custom authorities are interchangeable.

In real code, place authorization boundaries on public business service methods. Protecting only URLs can leave gaps when services are invoked from schedulers, message consumers, or another bean outside a controller.

## 5. Identifying Proxied Beans in Tests

`AopUtils` is a diagnostic utility for proxy infrastructure. The test below retrieves the bean from `ApplicationContext` instead of instantiating a new object:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ReportProxyInspectionTest {

    @Autowired
    ReportOperations reports;

    @Test
    void reportBeanIsProxy() {
        assertTrue(AopUtils.isAopProxy(reports));
    }
}
~~~

You can use `AopUtils.isJdkDynamicProxy(reports)` or `AopUtils.isCglibProxy(reports)` to observe which proxy type is active. If no proxy appears, check the `@EnableMethodSecurity` configuration, component scanning, which bean is actually injected, whether the methods are annotated, and proxy compatibility.

However, a proxy may exist because of `@Transactional` or another advisor, so **asserting that a proxy exists does not prove authorization works**. Combine it with behavioral tests for callers lacking permission. If you only test permitted users, tests can still pass even if `@EnableMethodSecurity` is accidentally omitted.

## 6. Proving Enforcement with `@WithMockUser` on the Real Bean

Use `@SpringBootTest` to load the application context with the real bean. Spring Security Test sets `Authentication` in the test's `SecurityContext` before invoking the service.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class ReportMethodSecurityTest {

    @Autowired
    ReportOperations reports;

    @Test
    @WithMockUser(authorities = "report:read")
    void correctAuthorityCanRead() {
        assertEquals("REPORT-42", reports.readReport("42"));
    }

    @Test
    @WithMockUser(authorities = "report:write")
    void wrongAuthorityCannotRead() {
        assertThrows(AccessDeniedException.class,
            () -> reports.readReport("42"));
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanDelete() {
        assertEquals("DELETED-42", reports.deleteReport("42"));
    }

    @Test
    @WithMockUser(roles = "USER")
    void ordinaryUserCannotDelete() {
        assertThrows(AccessDeniedException.class,
            () -> reports.deleteReport("42"));
    }
}
~~~

With `@PreAuthorize`, access is denied before the method body runs. In real projects, also verify that sensitive operations do not persist data or call external services when denied.

**`@WithMockUser` provides mock authentication.** It verifies authorization against a given set of authorities without validating passwords, JWT signatures, issuer/audience, or whether the user exists in a database. Spring Security Test also provides `jwt()`, `oauth2Login()`, and `oidcLogin()` on Servlet and `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` on WebFlux; these helpers are likewise suited for testing authorization with mock authentication. If the goal is to verify real tokens, write integration tests for the corresponding authentication mechanism.

Direct method tests typically expect `AccessDeniedException` (or the corresponding authorization exception), because 401 and 403 are **HTTP response codes**. Only when requests go through a controller and filter chain does Spring Security HTTP exception handling determine the status based on the configured entry point and authentication.

## 7. The Self-Invocation Trap: Annotation Present but Never Executed

Consider a service with two methods:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class UnsafeReportFacade {

    public String download(String id) {
        return readSecured(id); // Equivalent to this.readSecured(id).
    }

    @PreAuthorize("hasAuthority('report:read')")
    public String readSecured(String id) {
        return "REPORT-" + id;
    }
}
~~~

An external call to `download` goes through the proxy. However, `download` executes on the target and then calls `this.readSecured(id)`, **never going back through the proxy** in Spring AOP proxy mode. Therefore, the interceptor on `readSecured` is not invoked along this call path.

A test written to reproduce this bug can show that a user who only has `report:write` still obtains the result via `download`:

~~~java
// Used only to illustrate the design flaw; do not keep as expected behavior.
@Test
@WithMockUser(authorities = "report:write")
void selfInvocationDemonstratesBypass() {
    assertEquals("REPORT-42", unsafeReportFacade.download("42"));
}
~~~

Assume `unsafeReportFacade` is a bean injected into a `@SpringBootTest`. The test above does not prove the system is secure; it exposes that the condition on `readSecured` was never evaluated.

**Recommended fix:** extract the protected method into a separate bean so calls from the facade must go through a Spring-injected dependency:

~~~java
// SecuredReportReader.java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class SecuredReportReader {

    @PreAuthorize("hasAuthority('report:read')")
    public String read(String id) {
        return "REPORT-" + id;
    }
}
~~~

~~~java
// SafeReportFacade.java
import org.springframework.stereotype.Service;

@Service
public class SafeReportFacade {

    private final SecuredReportReader reader;

    public SafeReportFacade(SecuredReportReader reader) {
        this.reader = reader;
    }

    public String download(String id) {
        return reader.read(id);
    }
}
~~~

Tests calling along the proper `facade → secured bean` path:

~~~java
@Test
@WithMockUser(authorities = "report:write")
void unauthorizedCallerCannotDownload() {
    assertThrows(AccessDeniedException.class,
        () -> safeReportFacade.download("42"));
}

@Test
@WithMockUser(authorities = "report:read")
void authorizedCallerCanDownload() {
    assertEquals("REPORT-42", safeReportFacade.download("42"));
}
~~~

These two tests require injecting `SafeReportFacade` into a `@SpringBootTest` and using the JUnit 5/Spring Security Test imports from the previous section.

Do not treat self-injecting the class's own proxy or calling `AopContext.currentProxy()` as a default solution: they couple business logic to AOP configuration and can complicate bean management. Separating beans by clear responsibilities is easier to read and test.

**Related cases:** calling `private` methods does not go through proxy advice; `final` methods cannot be overridden by class-based proxies; calls inside constructors or manually instantiated `new Service()` objects likewise bypass Spring-managed interception. Transaction advice can suffer from the same self-invocation issue as method security when using the same proxy mechanism. AspectJ weaving has different behavior, but those exceptions should not be assumed for proxy mode.

## 8. End-to-End HTTP Verification with MockMvc

To prove that the controller invokes the bean through its proxy, test requests from the HTTP filter chain through to method security. The example below uses HTTP Basic and temporarily permits all URLs past the filter authorization step so the method-level `report:read` policy decides whether access is allowed or denied.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoHttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The global `permitAll()` configuration here is solely to **isolate method security testing**; deployed applications must define appropriate HTTP policies. Servlet CSRF can still block `POST`/`PUT`/`DELETE`. For state-changing requests, include a valid CSRF token in the test to ensure the request actually reaches the `@PreAuthorize` method.

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ReportHttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readerGets200() throws Exception {
        mvc.perform(get("/reports/42").with(user("lan")
                .authorities(new SimpleGrantedAuthority("report:read"))))
            .andExpect(status().isOk())
            .andExpect(content().string("REPORT-42"));
    }

    @Test
    void wrongPermissionGets403() throws Exception {
        mvc.perform(get("/reports/42").with(user("lan")
                .authorities(new SimpleGrantedAuthority("report:write"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousGets401WithHttpBasic() throws Exception {
        mvc.perform(get("/reports/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void ordinaryUserCannotDeleteWithValidCsrf() throws Exception {
        mvc.perform(delete("/reports/42")
                .with(csrf())
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanDeleteWithValidCsrf() throws Exception {
        mvc.perform(delete("/reports/42")
                .with(csrf())
                .with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("DELETED-42"));
    }
}
~~~

**Preconditions for these outcomes:** the application loads `@EnableMethodSecurity`, the real `ReportService` bean, the controller, and `DemoHttpSecurityConfig` as described, with HTTP Basic configured. Replacing it with form login may redirect unauthenticated callers; replacing it with bearer tokens or custom exception handling may produce different statuses/responses. If using Spring Boot 4.x, adjust the `@AutoConfigureMockMvc` import to match that version's test auto-configuration package.

When building `MockMvc` manually with `MockMvcBuilders.webAppContextSetup(context)`, integrate Spring Security via `.apply(springSecurity())` so the filter chain and request post-processors work properly.

**Test slice note:** With `@WebMvcTest`, if `ReportOperations` is replaced with a mock, you are testing the controller's interaction with a mock rather than verifying annotations on the real service. Use `@SpringBootTest` loading the real service for method security tests; you can mock repositories underneath the service if you want to isolate data access.

## 9. The Same Principle with WebFlux and WebTestClient

In the Reactive stack, method security infrastructure uses `@EnableReactiveMethodSecurity`, and `SecurityContext` is propagated through Reactor Context. The protected object must still be a bean capable of passing through the method security infrastructure.

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;

@Configuration
@EnableReactiveMethodSecurity
public class ReactiveMethodSecurityConfig {
}
~~~

WebFlux service and controller beans:

~~~java
// ReactiveReportReader.java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveReportReader {

    @PreAuthorize("hasAuthority('report:read')")
    public Mono<String> read(String id) {
        return Mono.just("REPORT-" + id);
    }
}
~~~

~~~java
// ReactiveReportController.java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/reports")
public class ReactiveReportController {

    private final ReactiveReportReader reports;

    public ReactiveReportController(ReactiveReportReader reports) {
        this.reports = reports;
    }

    @GetMapping("/{id}")
    public Mono<String> read(@PathVariable String id) {
        return reports.read(id);
    }
}
~~~

`WebTestClient` sends the request and subscribes to the publisher, allowing it to verify permissions. This is an integration test template assuming a WebFlux application context with a `SecurityWebFilterChain` configured to let requests reach the service:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class ReactiveReportSecurityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void correctAuthorityIsAllowed() {
        client.mutateWith(mockUser("lan")
                .authorities(new SimpleGrantedAuthority("report:read")))
            .get().uri("/reports/42")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("REPORT-42");
    }

    @Test
    void wrongAuthorityIsForbidden() {
        client.mutateWith(mockUser("lan")
                .authorities(new SimpleGrantedAuthority("report:write")))
            .get().uri("/reports/42")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

With WebFlux, calling a `Mono`-returning service directly only creates a publisher; tests must subscribe (e.g., via `StepVerifier`) to actually observe completion or errors. Reactive `SecurityContext` should not be accessed assuming servlet `ThreadLocal` exists on every thread. If an application has both Servlet and Reactive dependencies, confirm which stack Spring Boot actually initializes; do not mix configurations or test helpers arbitrarily across the two stacks.

## 10. Common Failure Matrix and Investigation Guide

| Symptom | Possible cause | What to verify |
|---|---|---|
| `@PreAuthorize` is present, yet a user lacking permission can still read. | Method security is not enabled, or the call bypasses the proxy. | Check the configuration and write a **denied** test directly against the real bean. |
| A test using `new ReportService()` runs even with wrong permissions. | The object is not managed by Spring. | Inject `ReportOperations` from the context; do not instantiate manually when testing interceptors. |
| Calls from another method in the same bean are not blocked. | Self-invocation via `this` bypasses the proxy. | Extract a separate bean and retest the `facade → reader` call path. |
| Service test shows a proxy exists, yet access is still not blocked. | The proxy may come from other AOP advice, or the security advisor is not targeting the method. | Assert `AccessDeniedException` instead of relying solely on `AopUtils.isAopProxy`. |
| Injecting the implementation class fails after enabling security. | Runtime uses a JDK dynamic proxy for the interface. | Inject the interface or configure the appropriate proxy type. |
| `private`/`final` methods are not controlled. | AOP proxy limitations. | Move the policy onto a public service method that can be intercepted. |
| `@WebMvcTest` returns HTTP 200 without blocking the method. | The service was replaced by a mock in the slice test. | Use the real service bean or configure an appropriate test context. |
| `DELETE` returns 403 even with role `ADMIN`. | The CSRF filter may block the request before method security runs. | Send a valid `csrf()` token, then test both roles. |
| `MockMvc` returns 302 instead of 401. | The entry point uses form login or a handler other than HTTP Basic. | Inspect `SecurityFilterChain` before changing assertions. |
| A test suite with only 200 cases stays green after deleting `@EnableMethodSecurity`. | Missing negative tests. | Add wrong-authority tests expecting an exception or 403. |
| `@WithMockUser(roles = "ADMIN")` fails `hasAuthority('ADMIN')`. | `hasRole` adds `ROLE_` by default. | Compare the actual authorities in `Authentication` against the expression. |
| `@Async` tasks lose `SecurityContext`. | `ThreadLocal` context does not automatically transfer to worker threads in Servlet. | Use controlled context propagation (e.g., `DelegatingSecurityContextAsyncTaskExecutor`) and test the async path. |
| WebFlux test does not show a security error. | The publisher was not subscribed to, or Reactor Context was wrong. | Use `WebTestClient` with `springSecurity()`, or `StepVerifier` with the proper reactive context. |

For resource ownership policies, beyond roles and authorities you must check **the specific object being accessed**. For example:

~~~java
@PreAuthorize("hasAuthority('report:read') and @reportPolicy.canRead(authentication, #id)")
public String readReport(String id) {
    return "REPORT-" + id;
}
~~~

Here `reportPolicy` is a Spring bean dedicated to ownership checks, and the authorization expression is evaluated when the call passes through the proxy. For SpEL referencing parameter names like `#id`, ensure the project retains parameter names at compile time (typically via `-parameters`) or uses a parameter-naming mechanism supported by Spring Security. Tests need three cases: right permission/right owner; right permission/wrong owner; wrong permission/right owner. Never let a sample policy return `true` for every resource by default.

## 11. Practice Exercises and Completion Criteria

1. Create `ReportOperations`, `ReportService`, `ReportController`, and `MethodSecurityConfig` as shown in the examples. Run direct service tests with the `report:read` and `report:write` authorities.
2. Use `AopUtils` to inspect whether the injected bean is a proxy. Then temporarily remove `@EnableMethodSecurity` to observe the **denied test** failing, and restore the configuration.
3. Build `UnsafeReportFacade` with a `this.readSecured` call and confirm the bypass; refactor into `SecuredReportReader` and `SafeReportFacade` to verify the flaw is resolved.
4. Run MockMvc covering allowed `GET`, denied `GET`, unauthenticated, and `DELETE` with CSRF, comparing status codes against the active HTTP security configuration.
5. On WebFlux, configure `@EnableReactiveMethodSecurity`, call `ReactiveReportReader` from a controller, and use `WebTestClient` with `mockUser` to verify both 200 and 403.
6. When an application uses JWT/OAuth2/OIDC, try the appropriate mock authentication helpers, while testing real tokens in separate integration tests.

**Completion criteria:** Calls to a service through a Spring-injected bean must genuinely pass through the authorization check layer; cases with the right authority succeed, and cases with the wrong authority are blocked before business logic runs. HTTP tests must prove the controller uses the real protected bean, while direct method tests must be strong enough to catch disabled method security or accidental proxy bypasses.
