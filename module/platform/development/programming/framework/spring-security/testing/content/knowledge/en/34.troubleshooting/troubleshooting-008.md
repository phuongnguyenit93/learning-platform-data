# Method Security Does Not Run Because the Object Is Called Without Going Through a Proxy

A service has `@PreAuthorize("hasAuthority('REPORT_READ')")`, the application enables `@EnableMethodSecurity`, yet an under-privileged user can still read the report. Calling the sensitive method directly from a controller returns 403; calling it indirectly through another method **in the same class** returns 200. This is the classic symptom of **self-invocation bypassing a Spring AOP proxy**: a direct call on `this` does not pass through the method-security interceptor.

This lesson belongs to the **Troubleshooting** chapter of the **`SPRING_SECURITY_TESTING`** module. The module aims to verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet/MockMvc and Reactive/WebTestClient, with `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied access cases. This lesson focuses on diagnosing **"Method security does not run because the object is called without going through a proxy"** and turning that bug into a regression test.

By the end of the lesson, you will be able to:

- Explain the path `caller → Spring AOP proxy → method-security interceptor → target method`.
- Recognize self-invocation, `new Service()`, `@InjectMocks` objects, and methods that cannot be intercepted by proxies.
- Build a **RED** test: with the same under-privileged principal, a direct call gets 403 while a call through `this` leaks unauthorized data.
- Fix it by extracting the `@PreAuthorize` behavior into another Spring bean and **injecting that bean**, or protecting the right public entry point.
- Use `AopUtils`, `@SpringBootTest`, `MockMvc`, `@WithMockUser`, and negative controls to verify whether calls pass through a proxy.
- Apply the same reasoning to Reactive Method Security using `StepVerifier`, Reactor Context, and WebTestClient.
- Distinguish proxy bugs from missing annotation enablement, SpEL/authority bugs, HTTP filters, CSRF, or invalid test fixtures.

## 1. Symptom and Problem Statement

A seemingly protected service:

```java
@Service
class ReportService {
    @PreAuthorize("hasAuthority('REPORT_READ')")
    public String readSensitiveReport() {
        return "confidential report";
    }

    public String exportReport() {
        // Call inside the same object:
        return this.readSensitiveReport();
    }
}
```

Spring method security can block `service.readSensitiveReport()` when another bean invokes it **through the proxy**. However, `this.readSensitiveReport()` inside `exportReport()` executes on the target object directly, **never re-entering the proxy**, so `readSensitiveReport()`'s advice does not run.

| Observation | What can be inferred | What cannot yet be concluded |
| --- | --- | --- |
| Direct call via bean without permission → `AccessDeniedException` | Interceptor runs for external calls | All internal call paths are also protected |
| Calling `exportReport()` returns data | Suspect self-invocation bypass | Need to inspect routes, proxy, and actual annotations |
| `AopUtils.isAopProxy(service)` is true | Injected bean is an AOP proxy | Calls via `this` can still bypass it |
| MockMvc returns 403 | Some security layer blocked it | HTTP filter or CSRF might have blocked before the method |
| `new ReportService().readSensitiveReport()` returns data | Manually instantiated object has no proxy | Production Spring bean also skips interceptors |
| `@WithMockUser(roles="ADMIN")` returns 200 | Test set up a mock Authentication | Whether under-privileged cases are properly denied |

Core diagnostic question: **"Does this specific call to the method enter the Spring AOP proxy?"** rather than only "is the method annotated?"

## 2. Proxy Mechanism and Self-Invocation

When `@EnableMethodSecurity` is active, Spring Security registers the corresponding advisors/interceptors; for example, `AuthorizationManagerBeforeMethodInterceptor` handles `@PreAuthorize`. They are invoked when an invocation enters the **Spring AOP proxy** and matches the method-security pointcut.

```mermaid
flowchart TD
    A["Controller or another bean"] --> B["Spring AOP proxy"]
    B --> C{"@PreAuthorize: authorized?"}
    C -->|No| D["AccessDeniedException / HTTP 403"]
    C -->|Yes| E["Target.readSensitiveReport()"]
    E --> F["Valid result"]

    G["Controller calls proxy.exportReport()"] --> H["Target.exportReport()"]
    H --> I["this.readSensitiveReport()"]
    I --> J["Bypasses proxy and inner method's advice"]
```

**External invocation**: `controller → reportProxy.readSensitiveReport()`. The proxy gets a chance to verify `Authentication` and authorities before executing the body.

**Internal invocation**: `controller → reportProxy.exportReport() → target.exportReport() → this.readSensitiveReport()`. `this` points to the running target instance, not the proxy, so the inner call bypasses advice. Even if you omit the `this` keyword, e.g., `return readSensitiveReport();`, it is still self-invocation.

If `exportReport()` itself also carries `@PreAuthorize`, the initial call through the proxy can be guarded at that entry point. However, that **does not automatically enforce** `readSensitiveReport()`'s annotation on the internal call, especially if the inner method demands stricter permissions.

### How Do Proxy and Target Differ?

| Component | Role |
| --- | --- |
| Injected Spring bean | May be a proxy carrying advisors |
| AOP proxy | Receives external calls, executes interceptors |
| Target object | Holds business code; `this` inside points to target |
| Method annotation | Metadata used by advisor to decide access **when calls pass through the proxy** |
| `SecurityContext` / `Authentication` | Identity and permissions read **when the interceptor actually runs** |

**Having a valid SecurityContext does not fix a bypass:** if the interceptor is never invoked, the `@PreAuthorize` expression is never evaluated.

## 3. Classification Checklist Before Fixing

Not every case where "`@PreAuthorize` has no effect" is self-invocation.

| Cause | Symptom | Check |
| --- | --- | --- |
| Method security not enabled | Even external bean calls are unblocked | Is `@EnableMethodSecurity` loaded in the context? |
| Object created with `new` | Object bypasses IoC/AOP | Is the bean injected from `ApplicationContext`? |
| Self-invocation | External call denied; internal call returns data | Is there `this.securedMethod()` or an implicit self-call? |
| Method cannot be intercepted | CGLIB proxy cannot override `private`/`final` | Check visibility, final class/method, and proxy mode |
| JDK proxy differs from expectation | Injection/interface/method signature mismatch | Check proxy type and exposed interface |
| Different annotation type not enabled | `@Secured` or `@RolesAllowed` not running | Enable `securedEnabled`/`jsr250Enabled` as needed |
| Wrong permission expression | Advice runs yet decision differs from intent | Check `ROLE_`, `SCOPE_`, SpEL, arguments |
| HTTP filter blocks earlier | HTTP 403 even though service isn't called | Let HTTP layer pass when testing method layer |
| Test uses Mockito object instead of Spring bean | `@InjectMocks` has no Spring advisors | Use `@SpringBootTest` + `@Autowired` for integration tests |
| Test always mocks admin | Denial case never existed | Write a separate insufficient-authority case |

**Spring Boot Starter Security does not automatically enable method-level authorization.** Servlet configuration in Spring Security 6.x must enable it explicitly:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration
        .EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

`@EnableMethodSecurity` supports `@PreAuthorize`, `@PostAuthorize`, and related pre/post annotations by default. `@Secured` and JSR-250 annotations must be enabled explicitly when used:

```java
@EnableMethodSecurity(
        prePostEnabled = true,
        securedEnabled = true,
        jsr250Enabled = true)
```

`@EnableWebSecurity` is for HTTP security and **does not substitute** for `@EnableMethodSecurity`. With WebFlux, choose `@EnableReactiveMethodSecurity` rather than applying Servlet mechanisms to a Reactor pipeline.

## 4. Sample Servlet App Reproducing the Exact Bug

Examples apply Java 17+, Spring Boot 3.x, and Spring Security 6.x. Typical dependencies:

```text
implementation:
  spring-boot-starter-web
  spring-boot-starter-security

testImplementation:
  spring-boot-starter-test
  spring-security-test
```

The test intentionally sets HTTP authorization to `authenticated()` instead of `hasAuthority('REPORT_READ')`. That way authenticated requests reach the controller, so **method security itself must deny insufficient permissions**. If the HTTP filter also demanded `REPORT_READ`, 403 would occur **before entering the service** and mask the self-invocation bug.

### 4.1. Application and SecurityFilterChain

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProxyTroubleshootingApplication {
    public static void main(String[] args) {
        SpringApplication.run(ProxyTroubleshootingApplication.class, args);
    }
}
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration
        .EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers
        .AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ProxySecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/reports/**")
                            .authenticated()
                        .anyRequest().permitAll())
                .httpBasic(Customizer.withDefaults())
                .formLogin(AbstractHttpConfigurer::disable)
                .build();
    }
}
```

GET endpoints do not require a CSRF token under standard settings. For POST/DELETE, supply a valid CSRF token if you want to verify **method security** rather than getting blocked earlier by the CSRF filter.

### 4.2. Intentionally Broken Service: Calling Protected Method via `this`

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class LegacyReportService {

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public String readSensitiveReport() {
        return "internal-report";
    }

    public String readViaThis() {
        // BUG: internal call bypasses proxy.
        return this.readSensitiveReport();
    }
}
```

Spring can create a proxy for `LegacyReportService` and guard `readSensitiveReport()` on external calls. Yet `readViaThis()` hits the internal method implementation directly. That is what the test must prove.

### 4.3. Fix by Extracting a Bean to Create a Real Proxy Boundary

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ReportReader {
    @PreAuthorize("hasAuthority('REPORT_READ')")
    public String readSensitiveReport() {
        return "internal-report";
    }
}
```

```java
import org.springframework.stereotype.Service;

@Service
class ReportFacade {

    private final ReportReader reader;

    ReportFacade(ReportReader reader) {
        this.reader = reader;
    }

    public String readSafely() {
        // Goes through ReportReader's proxy.
        return reader.readSensitiveReport();
    }
}
```

`ReportFacade` receives `ReportReader` from the Spring container. The injected instance is AOP-wrapped with method-security advisors; calling `reader.readSensitiveReport()` from the facade to another bean is an **external call through the proxy**, so `@PreAuthorize` takes effect.

### 4.4. Controller with Three Control Paths

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    private final LegacyReportService legacy;
    private final ReportFacade facade;

    ReportController(LegacyReportService legacy, ReportFacade facade) {
        this.legacy = legacy;
        this.facade = facade;
    }

    @GetMapping("/api/reports/direct")
    String direct() {
        return legacy.readSensitiveReport();
    }

    @GetMapping("/api/reports/unsafe")
    String unsafe() {
        return legacy.readViaThis();
    }

    @GetMapping("/api/reports/fixed")
    String fixed() {
        return facade.readSafely();
    }
}
```

| Route | Call path | Alice lacking `REPORT_READ` |
| --- | --- | --- |
| `/api/reports/direct` | Proxy → `@PreAuthorize` → target | `403` |
| `/api/reports/unsafe` | Proxy → target `readViaThis` → `this.readSensitiveReport()` | **200 — BUG** |
| `/api/reports/fixed` | Facade → `ReportReader` proxy → `@PreAuthorize` | `403` |

**`/api/reports/unsafe` is intentionally insecure code for diagnostic demonstration.** Never deploy such a route to production. After reproducing the bug in tests, fix or remove the bypassing call path before putting the suite into CI.
## 5. Using MockMvc to Create a Red Test and Turn It Green

Use `@SpringBootTest` and `@AutoConfigureMockMvc` so the controller invokes real Spring context beans/proxies. Do not use `MockMvcBuilders.standaloneSetup(new ReportController(...))` when testing AOP method security.

```java
import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest(classes = ProxyTroubleshootingApplication.class)
@AutoConfigureMockMvc
class ReportMethodSecurityMvcTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    LegacyReportService legacy;

    @Autowired
    ReportReader reader;

    @Test
    void serviceBeansAreProxied() {
        assertThat(AopUtils.isAopProxy(legacy)).isTrue();
        assertThat(AopUtils.isAopProxy(reader)).isTrue();
    }

    @Test
    void directCallRejectsMissingReportAuthority()
            throws Exception {
        mvc.perform(get("/api/reports/direct")
                    .with(user("alice").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void refactoredCrossBeanCallRejectsMissingAuthority()
            throws Exception {
        mvc.perform(get("/api/reports/fixed")
                    .with(user("alice").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void authorizedCallerCanReadReport() throws Exception {
        mvc.perform(get("/api/reports/direct")
                    .with(user("auditor").authorities(
                            new SimpleGrantedAuthority("REPORT_READ"))))
                .andExpect(status().isOk())
                .andExpect(content().string("internal-report"));

        mvc.perform(get("/api/reports/fixed")
                    .with(user("auditor").authorities(
                            new SimpleGrantedAuthority("REPORT_READ"))))
                .andExpect(status().isOk())
                .andExpect(content().string("internal-report"));
    }

    @Test
    void anonymousCallIsRejectedAtHttpLayer()
            throws Exception {
        mvc.perform(get("/api/reports/fixed"))
                .andExpect(status().isUnauthorized());
    }
}
```

**Key point:** `user("alice")` creates a test Authentication for authorization testing; it does not test passwords or HTTP Basic login. This keeps Alice eligible to pass HTTP `authenticated()`, letting **method security** reject her for lacking `REPORT_READ`.

### 5.1. RED Test Reproducing the Bypass

Add the following test to `ReportMethodSecurityMvcTest`:

```java
@Test
void internalCallMustNotBypassReportAuthority()
        throws Exception {
    mvc.perform(get("/api/reports/unsafe")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
}
```

**Security expectation:** 403. **Actual result with buggy `LegacyReportService`:** 200 and body `internal-report`. The test will **FAIL**. That is concrete proof that an unauthorized user performed a forbidden action. Never change the test to `isOk()` just to make the pipeline green.

Follow the **red → fix → green** workflow:
1. Reproduce the bug with a 403 test against the bypassing endpoint (RED).
2. Refactor the call path to `ReportReader`/`ReportFacade` and update the controller accordingly.
3. Re-run **the exact same negative test**: it must return 403 (GREEN).
4. Verify a user with `REPORT_READ` still gets 200 (positive control).
5. Remove the unsafe demo endpoint and keep the regression test on the real endpoint.

### 5.2. Why Can a 403 Test Still Miss the Target?

If HTTP security sets `.requestMatchers("/api/reports/**").hasAuthority("REPORT_READ")`, under-privileged Alice is blocked **before the controller calls the method**. Then `/api/reports/unsafe` also returns 403, hiding the self-invocation bug. Similarly, a POST missing CSRF can be rejected earlier by `CsrfFilter`. To test method security, upstream layers must let the request proceed.

HTTP tests should distinguish:
- `401` anonymous: HTTP authentication entry point, does not prove method security.
- `403` from HTTP role matcher: HTTP authorization, does not prove method security.
- `403` from `@PreAuthorize` when HTTP only requires `authenticated()`: **stronger evidence** of method security, once the Spring bean/proxy and call path are verified.

### 5.3. Testing the Service with @WithMockUser

You can test the method advisor without HTTP. Inject the **bean from the Spring container**, never `new` it yourself:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(classes = ProxyTroubleshootingApplication.class)
class ReportMethodSecurityServiceTest {

    @Autowired
    ReportReader reader;

    @Autowired
    ReportFacade facade;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void proxyRejectsCallerWithoutReportRead() {
        assertThatThrownBy(reader::readSensitiveReport)
                .isInstanceOf(AccessDeniedException.class);

        assertThatThrownBy(facade::readSafely)
                .isInstanceOf(AccessDeniedException.class);
    }

    @Test
    @WithMockUser(username = "auditor",
            authorities = "REPORT_READ")
    void proxyAllowsUserWithReportRead() {
        assertThat(reader.readSensitiveReport())
                .isEqualTo("internal-report");
    }
}
```

`@WithMockUser` populates a `UsernamePasswordAuthenticationToken` in the test SecurityContext; no real database account is needed. It is well suited for proving rules execute inside the method interceptor. In a plain JUnit test instantiating `new ReportReader()`, there is no advice, so denied cases do not exercise Spring Security.

## 6. Inspecting the Proxy from ApplicationContext: Right-Sized Evidence

Sometimes the issue is not self-invocation: the test injected the wrong object, the bean was not scanned, or a JDK proxy exposes a different interface than expected.

AOP diagnostic utility:

```java
import org.junit.jupiter.api.Test;
import org.springframework.aop.framework.Advised;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(classes = ProxyTroubleshootingApplication.class)
class ReportProxyDiagnosticsTest {

    @Autowired
    ReportReader reader;

    @Test
    void inspectRealSpringBean() {
        assertThat(AopUtils.isAopProxy(reader)).isTrue();
        assertThat(AopUtils.getTargetClass(reader))
                .isEqualTo(ReportReader.class);

        System.out.println(
                "bean class = " + reader.getClass().getName());
        System.out.println(
                "JDK proxy = " + AopUtils.isJdkDynamicProxy(reader));
        System.out.println(
                "CGLIB proxy = " + AopUtils.isCglibProxy(reader));

        if (reader instanceof Advised advised) {
            for (var advisor : advised.getAdvisors()) {
                System.out.println(
                        advisor.getClass().getSimpleName());
            }
        }
    }
}
```

This is a **diagnostic test**, not standalone proof that every method is protected. A bean can legitimately be a proxy and still suffer self-invocation inside the target. Because advisor names/classes can vary across Spring versions, avoid rigid assertions on generated class names.

**Privacy note:** the output above prints only bean/proxy metadata, not `Authentication`, sessions, bearer tokens, or secrets. When enabling security trace logs in tests, keep tokens and sensitive details out of CI artifacts.

### JDK Dynamic Proxy vs. Class-Based Proxy

| Proxy type | How it works | What to watch out for |
| --- | --- | --- |
| JDK dynamic proxy | Proxy implements interfaces and intercepts interface calls | Inject by interface when applicable; do not expect proxy to expose class-only methods |
| Class-based (CGLIB) | Proxy subclasses target class and overrides interceptable methods | `final` classes/methods and `private` methods cannot be overridden by subclass proxies |

**Neither proxy type fixes self-invocation automatically.** Forcing `proxyTargetClass=true` only changes the proxy mechanism; it does not turn `this.securedMethod()` into an external call.

Note a subtlety: a `final` method on a class cannot be intercepted under CGLIB, yet a JDK dynamic proxy can still intercept **calls through an interface method** even if the concrete implementation method is `final`. Therefore, do not assume "every final method is always unprotected"—examine the actual proxy type and call path.

In Kotlin, classes/methods are `final` by default; configuring the Kotlin Spring/all-open plugin or designing interface-based APIs is necessary when Spring uses subclass-based proxies. A proxy failing to initialize due to a `final` class differs from a service running without advice; handle based on the actual error.

## 7. Fix Options: Choosing a Testable Boundary

### Option A — Extract a Service (Recommended)

Move the sensitive method into `ReportReader`, and have `ReportFacade` invoke it via a constructor-injected dependency. This is clean, reusable, and independently testable.

```java
@Service
class ReportReader {
    @PreAuthorize("hasAuthority('REPORT_READ')")
    public String read() {
        return "internal-report";
    }
}

@Service
class ReportFacade {
    private final ReportReader reader;

    ReportFacade(ReportReader reader) {
        this.reader = reader;
    }

    public String export() {
        return reader.read(); // Calls another bean through proxy.
    }
}
```

This is a **concise variant** of the classes in section 4—do not declare duplicate beans of the same name in one project. Pick one consistent implementation when assembling sample code.

### Option B — Protect the Public Entry Point

If every path into an operation must require the same permission, place `@PreAuthorize` on the entry method invoked by external beans:

```java
@PreAuthorize("hasAuthority('REPORT_READ')")
public String exportReport() {
    return this.readSensitiveReport();
}
```

This protects `external caller → proxy.exportReport()`. However, the internal call to `readSensitiveReport()` **still skips its own annotation**. If the inner method requires stricter rules, or another call path lacks the entry-point annotation, you still need a structural fix. Do not use this to pretend self-invocation isn't there.

### Option C — Self-Injection or `AopContext` (Not Default)

You can inject a Spring-managed self-reference to call through the proxy, yet this invites circular dependencies and makes code harder to follow. `AopContext.currentProxy()` requires exposing the proxy and couples business code directly to Spring AOP; Spring Framework documentation recommends **refactoring to avoid self-invocation** first. Do not enable global proxy exposure just to patch one method call when extracting a service works cleanly.

### Option D — AspectJ Weaving (Specialized Cases)

AspectJ compile-time/load-time weaving can advise calls inside the same class because it instruments bytecode rather than intercepting only proxy boundaries. However, this is **not a trivial switch**: it requires configuring advice mode, `spring-security-aspects`, and compatible weaving/tooling, plus validating framework/version, build, test, and runtime compatibility. Do not switch to AspectJ mid-debug just because a test is red; most apps stay far simpler by splitting beans.

### Option E — Keep an Explicit Policy Check in the Domain

For sensitive data mutations, do not rely solely on a method annotation that might be reachable through multiple paths. Use a policy bean checking data/tenant/owner rules at the domain boundary before side effects; method security remains an additional layer. Explicit domain policy checks do not replace understanding and testing HTTP/method-level security, yet they reduce exposure when call graphs evolve.

## 8. Reactive Method Security: Same Proxy Problem, Different Authentication Carrier

In WebFlux, method security uses `@EnableReactiveMethodSecurity` and the subscriber's Reactor Context. Still, **invocation interception remains proxy-based** (unless the app intentionally configures another weaving mechanism). Thus, self-invocation bypasses advice just like in Servlet apps.

### 8.1. Broken and Fixed Reactive Services

Place this example in a separate **WebFlux-only test context**, not mixed into the Servlet demo above:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class ReactiveLegacyReportService {

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public Mono<String> read() {
        return Mono.just("internal-report");
    }

    public Mono<String> readViaThis() {
        // BUG: bypasses proxy, advice on read() does not run.
        return this.read();
    }
}

@Service
class ReactiveReportReader {

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public Mono<String> read() {
        return Mono.just("internal-report");
    }
}

@Service
class ReactiveReportFacade {
    private final ReactiveReportReader reader;

    ReactiveReportFacade(ReactiveReportReader reader) {
        this.reader = reader;
    }

    public Mono<String> readSafely() {
        return reader.read(); // Goes through bean proxy.
    }
}
```

In modern Spring Security Reactive, methods return Reactor `Mono`/`Flux` so authorization decisions run inside the pipeline against the subscriber context. Calling the method directly on the Spring proxy engages the interceptor appropriately; calling `this.read()` **does not enter the proxy** to be intercepted.

### 8.2. Unit/Integration Test Using Bean Proxy and StepVerifier

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.config.annotation.method.configuration
        .EnableReactiveMethodSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import reactor.test.StepVerifier;

@SpringJUnitConfig(classes = ReactiveReportProxyTest.TestConfig.class)
class ReactiveReportProxyTest {

    @Configuration
    @EnableReactiveMethodSecurity
    @Import({
        ReactiveLegacyReportService.class,
        ReactiveReportReader.class,
        ReactiveReportFacade.class
    })
    static class TestConfig {}

    @Autowired
    ReactiveLegacyReportService legacy;

    @Autowired
    ReactiveReportReader reader;

    @Autowired
    ReactiveReportFacade facade;

    private static Authentication userWithoutReportRead() {
        return new UsernamePasswordAuthenticationToken(
                "alice", null,
                List.of(new SimpleGrantedAuthority("ROLE_USER")));
    }

    @Test
    void proxiedReactiveMethodRejectsMissingAuthority() {
        StepVerifier.create(
                reader.read()
                    .contextWrite(
                        ReactiveSecurityContextHolder
                            .withAuthentication(
                                userWithoutReportRead())))
                .expectError(AccessDeniedException.class)
                .verify();
    }

    @Test
    void crossBeanReactiveCallAlsoRejects() {
        StepVerifier.create(
                facade.readSafely()
                    .contextWrite(
                        ReactiveSecurityContextHolder
                            .withAuthentication(
                                userWithoutReportRead())))
                .expectError(AccessDeniedException.class)
                .verify();
    }

    @Test
    void diagnosticOnly_selfInvocationBypassesAdvice() {
        // BUG EVIDENCE: this test is green because the method is bypassed,
        // NOT safe behavior to keep.
        StepVerifier.create(
                legacy.readViaThis()
                    .contextWrite(
                        ReactiveSecurityContextHolder
                            .withAuthentication(
                                userWithoutReportRead())))
                .expectNext("internal-report")
                .verifyComplete();
    }
}
```

The first two cases prove the proxy is applied and a user lacking `REPORT_READ` is denied. The third case **serves solely to reproduce the bug**: an under-privileged user receives data due to self-invocation. Once the legacy call path is fixed, convert the third case into a **negative regression expecting `AccessDeniedException`**, never keeping a "bypass still allowed" test as an acceptance criterion.

`StepVerifier` subscribes to the Publisher, allowing reactive authorization to run inside the Reactor Context supplied by `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))`. Pure service tests need no `MockMvc`, do not use Servlet's `SecurityContextHolder` ThreadLocal, and must not call `block()` inside request handlers.

### 8.3. WebTestClient When Proving HTTP and Method Security Run Together

In a WebFlux app, use a `SecurityWebFilterChain` requiring only `authenticated()` for the test route, inject `ReactiveReportFacade` into the controller, then:

```java
client.mutateWith(mockUser("alice").roles("USER"))
        .get()
        .uri("/api/reports/fixed")
        .exchange()
        .expectStatus().isForbidden();

client.mutateWith(mockUser("auditor").authorities(
                new SimpleGrantedAuthority("REPORT_READ")))
        .get()
        .uri("/api/reports/fixed")
        .exchange()
        .expectStatus().isOk();
```

This snippet **requires a real WebFlux app, controller, and client setup** (e.g., `WebTestClient.bindToApplicationContext(context).apply(springSecurity())`). The test proves method security only when the HTTP layer allows both requests to reach the controller. If the HTTP route already demands `REPORT_READ`, 403 could come solely from the WebFilter chain rather than the method interceptor.

## 9. Step-by-Step Diagnostic Workflow When Method Security "Does Not Run"

Instead of tweaking annotations randomly, trace one concrete call path:

```mermaid
flowchart TD
    A["Method has @PreAuthorize yet under-privileged user enters?"]
    A --> B{"Is method security enabled?"}
    B -->|No| C["Enable @EnableMethodSecurity / @EnableReactiveMethodSecurity"]
    B -->|Yes| D{"Is bean Spring-managed and proxied?"}
    D -->|No| E["Check new, @InjectMocks, scan, proxy mode, final/private"]
    D -->|Yes| F{"Does call come from external bean via proxy?"}
    F -->|No| G["Self-invocation: split service or protect entry point"]
    F -->|Yes| H{"Does method pointcut/advisor match?"}
    H -->|No| I["Annotation type, visibility, JDK/CGLIB, config"]
    H -->|Yes| J{"Are SecurityContext/SpEL/authorities right?"}
    J -->|No| K["Check ROLE_/SCOPE_, user, #param, and policy"]
    J -->|Yes| L["Set breakpoint/log on interceptor and method"]
```

### Step 1 — Ensure Method Security Config Is in the Test Context

- Spring Security Servlet: `@EnableMethodSecurity`.
- Spring Security Reactive: `@EnableReactiveMethodSecurity`.
- `@Secured`: needs `securedEnabled=true` if used.
- `@RolesAllowed`: needs `jsr250Enabled=true` if used.
- For `@PreAuthorize`: ensure `prePostEnabled` was not disabled or method advisors overridden by custom configuration.

### Step 2 — Inspect the **Object** Held by the Caller

- Was it injected from `ApplicationContext`, or instantiated with `new`?
- Does the test use `@InjectMocks` and construct the service via Mockito?
- Was the secured bean replaced by a mock, accidentally removing the real method/advice under test?
- Is a reference obtained directly from the target instead of the proxy?
- Is `AopUtils.isAopProxy(bean)` true? If false, find why (config not enabled, bean outside pointcut, proxy cannot be created…).

**Do not equate every `new` with a bug:** if an instance is returned from a `@Bean` factory method and managed by Spring, Spring can wrap that bean in a proxy. The problem is **calling a self-constructed instance directly outside the container/proxy**.

### Step 3 — Follow the Call Graph Looking for `this`

Trace the actual path:
```text
Controller
  -> ServiceA.method1()
       -> ServiceA.method2()       // self-invocation, suspect
       -> ServiceB.securedMethod()  // external call via injected proxy, proper
```

Do not search only for the literal `this.`; implicit `securedMethod()` calls, calls from helpers in the same class, constructor/lifecycle hooks, or callbacks capturing `this` also need evaluation. Extracting beans or designing clean entry boundaries is the clearest fix.

### Step 4 — Verify Whether the Method Can Be Advised

`private` is not an entry point intercepted by proxies. `final` classes/methods cannot be overridden by CGLIB class-based proxies. With JDK interface proxies, calls through the interface can still be intercepted even if the concrete implementation has different modifiers; verify the actual proxy mode.

When needed, enable targeted logging **only in test/development**:

```properties
# Depending on Spring Security version, logger names may vary.
logging.level.org.springframework.security.authorization.method=TRACE
logging.level.org.springframework.aop=DEBUG
```

Set breakpoints in `AuthorizationManagerBeforeMethodInterceptor`/the method security advisor and inside the target method, then compare external calls with self-invocation. Never record sensitive data (passwords, tokens, session IDs) into CI logs/traces.

### Step 5 — Check the Right Identity and Exact Authority String

These two annotations **do not have the same semantics**:

```java
@PreAuthorize("hasRole('ADMIN')")
// Typically looks for GrantedAuthority("ROLE_ADMIN").

@PreAuthorize("hasAuthority('ADMIN')")
// Looks for exact GrantedAuthority("ADMIN").
```

In Spring Security Test:

```java
@WithMockUser(roles = "ADMIN") 
// Grants ROLE_ADMIN, not literal authority "ADMIN".

@WithMockUser(authorities = "REPORT_READ")
// Grants REPORT_READ, not ROLE_REPORT_READ.
```

Similarly, JWT scopes typically carry the `SCOPE_` prefix after conversion. A method-security interceptor that **did run** yet evaluated differently due to authority mapping is not the same bug as "the proxy wasn't called."

### Step 6 — Check Whether 403 Happens Before or After the Controller

In MockMvc, ensure authorized requests clear HTTP filters. For CSRF-protected writes, send a valid CSRF token; for method-level role checks, keep the HTTP matcher at `authenticated()`. Run direct service tests with `@WithMockUser` to exclude HTTP factors; if direct proxy calls get 403 while self-invocation returns data, the diagnosis is clear.

## 10. Do Not Fix by Masking the Bug or Removing Barriers

Several "fixes" turn tests green while making the system less secure:

| Action | Why it is wrong |
| --- | --- |
| Changing expected `403` to `200` | Legalizes the bypass; stops enforcing permissions |
| Removing `@PreAuthorize` "because it wasn't running anyway" | Loses security rule on external calls |
| Adding `hasRole` only to HTTP matchers and dropping service checks | Protects one route while other callers/batch jobs bypass the service |
| Enabling `proxyTargetClass=true` expecting self-calls to intercept | Class-based proxies also skip calls on `this` |
| Moving everything into `@PostAuthorize` | Side effects may already execute before denial |
| Using `AopContext.currentProxy()` everywhere | Couples business code tightly to AOP; adds config complexity and risk |
| Removing Spring Security filters in MockMvc | Stops testing HTTP protection properly |
| Mocking the entire secured service when testing proxies | Mocks skip real methods/advice; wrong boundary |
| Giving `@WithMockUser` overly high privileges | Hides policy denial branches |
| Collapsing every error into `is4xxClientError()` | Hides whether authentication, CSRF, or method authorization blocked it |

For methods that mutate data, add assertions for **zero side effects** when lacking permission: verify database rows unchanged, events not emitted, and outbound calls not invoked. A 403 after mutating data is not "successful security."

## 11. Regression Suite to Retain After Fixing

A minimum suite must cover both positive and negative cases at the **same boundary**:

| Case | Setup | What must be proven |
| --- | --- | --- |
| Anonymous calls route | No Authentication | HTTP entry point 401/redirect per config |
| User lacking `REPORT_READ` calls directly | Authenticated, missing authority | 403 from method advisor |
| User lacking `REPORT_READ` calls via facade | Authenticated, missing authority | 403, proving cross-bean call through proxy |
| User with `REPORT_READ` | Authenticated, sufficient authority | 200 and expected data |
| Previously bypassing call path | Authenticated, missing authority | **After refactor must be 403** |
| Plain `new ReportReader()` in diagnostic | No Spring proxy | Recognize this is not a method-security integration test |
| Reactive proxy call with StepVerifier | Reactor Context lacking authority | `AccessDeniedException` |
| Reactive cross-bean call with StepVerifier | Context lacking authority | `AccessDeniedException`, no item emitted |
| Denied mutation | Existing resource/fixture | Data store and downstream side effects unchanged |

When organizing tests by layer:
- **Unit/domain:** tests pure policy logic and owner/tenant data rules.
- **Spring bean integration:** tests advisors, AOP proxies, `@WithMockUser`, or Reactor Context.
- **HTTP integration:** tests MockMvc/WebTestClient through real security chains and controllers.
- **Authentication integration:** tests JWT decoders, OAuth2/OIDC callbacks, or X.509 transport separately as needed — outside the scope of self-invocation tests.

### Putting Negative Regressions into CI

You can tag insufficient-authority and previously bypassed cases with `@Tag("security-method")`:

```java
@Tag("security-method")
@Test
void fixedCallMustRejectAliceWithoutReportRead()
        throws Exception {
    mvc.perform(get("/api/reports/fixed")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
}
```

Place this inside the test class holding `MockMvc mvc` and add the `org.junit.jupiter.api.Tag` import. This test must **fail if someone changes the facade to call the target without a proxy**. Keep a positive control alongside it so the endpoint isn't locked down for everyone, turning negative tests into false greens.

These tests work well as fast CI gates using a small `@SpringBootTest` context or focused test configuration. Never remove a test just because it "fails when running the whole suite"; inspect test isolation, `SecurityContext` cleanup, shared mock/stub state, and execution-order sensitivity.

## 12. Diagnostic Exercises and Self-Assessment

**Exercise 1 — Reproduce self-invocation precisely.** Starting from `LegacyReportService` in section 4, hit all three endpoints as Alice holding only `ROLE_USER`. Record status/body. Explain why the bean is an AOP proxy yet `/unsafe` returns 200.

**Exercise 2 — Red/green fix.** Write a test expecting `/unsafe` to return 403 and confirm it is RED. Extract the method into `ReportReader`, inject it into a facade, update the controller call path; re-run the test and verify GREEN. Do not alter the expected status.

**Exercise 3 — Distinguish 403 causes.** Change the HTTP matcher to `hasAuthority('REPORT_READ')` and observe `/unsafe` now also returns 403. Show why this test **no longer detects the bypass**; restore HTTP `authenticated()` to test method security.

**Exercise 4 — Proxy type.** Use `AopUtils` to print bean class, JDK/CGLIB flags, and advisors. Introduce a `ReportOperations` interface; switch injection to the interface under a JDK proxy. Explain why changing proxy mode does not fix self-invocation.

**Exercise 5 — Non-interceptable methods.** Try making the method `private` or `final` in a class-based proxy setup. Use logs/exceptions and direct/indirect tests to observe behavior, then fix the design so the protected method is public and invoked through a bean proxy.

**Exercise 6 — Reactive StepVerifier.** Write `ReactiveReportReader.read()` returning `Mono<String>` with `@PreAuthorize`. Test under-privileged Alice with `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` receiving `AccessDeniedException`. Introduce self-invocation to observe the bypass, then fix with a cross-bean call.

**Exercise 7 — Guard side effects.** Replace the `"internal-report"` string with a test data-persistence operation. When the caller lacks permission, assert denial **and zero rows/events/outbound calls**. Never rely on `@PostAuthorize` as the sole shield after side effects already happened.

### Pre-Completion Troubleshooting Checklist

- [ ] Method Security is enabled on the exact Spring context the test loads.
- [ ] The protected method belongs to a Spring-managed bean, not a directly instantiated object.
- [ ] The proxy is verified with `AopUtils` and callers actually invoke through the proxy.
- [ ] No self-invocation remains to a method whose policy sits only on that inner method.
- [ ] Method visibility and proxy type are compatible; `private`/`final` does not drop advice.
- [ ] Insufficient-authority tests reach the method layer rather than being blocked upstream by HTTP/CSRF.
- [ ] Positive tests with sufficient authority still succeed.
- [ ] Post-fix suite retains the previously bypassing case to catch regressions.
- [ ] If WebFlux, tests use Reactor Context and `StepVerifier`/`WebTestClient`.
- [ ] If the method causes side effects, denied cases leave data untouched and make zero downstream calls.
- [ ] Neither the unsafe demo endpoint nor a test expecting 200 without permission is shipped to production/CI.

### References

- [Spring Security — Method Security (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Framework — AOP Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)

**Conclusion:** `@PreAuthorize` does not automatically turn every Java call into a permission check. Under Spring AOP's default proxy model, **only calls intercepted by the proxy** run method-security advice. A `this.securedMethod()` call, an object created outside Spring, or a non-proxiable method can let policy be bypassed even when the annotation itself is completely right. The effective diagnostic strategy is comparing external calls against internal calls, inspecting the Spring proxy, and separating HTTP security from method security. After fixing with a real proxy boundary, keep **both denied and allowed cases** in your CI test suite to prevent the vulnerability from returning.



