# Self-Invocation Within the Same Object and Proxy Limitations

## 1. Why Might Security Annotations Fail to Run?

In the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. When a method has `@PreAuthorize` yet callers without the required authority can still execute it, one cause to check is **self-invocation**: one method in an object directly calls another method on the same object.

In proxy mode, Spring Security enforces method security through a Spring AOP interceptor. External callers invoke the bean wrapped in a Spring proxy; the proxy checks the policy before forwarding the call to the target. However, when the target calls `this.securedMethod()`, the internal call never goes back through the proxy. The interceptor never gets a chance to evaluate the called method's annotations.

This is a limitation with real security impact: `@PreAuthorize` may be clearly visible in source code while the actual call path bypasses the policy.

After this lesson, you will be able to:

- Describe the `caller → proxy → interceptor → target` call path.
- Distinguish external calls on a bean from `this.method()` calls within the same object.
- Write tests proving self-invocation bypasses `@PreAuthorize` and tests proving the fix.
- Understand the limitations of JDK dynamic proxies and class-based proxies (CGLIB).
- Organize beans so every sensitive call path goes through a proxy.
- Recognize the same issue with `@PostAuthorize`, `@PreFilter`, `@PostFilter`, `@Transactional`, and other Spring AOP advice.
- Verify the same principle in WebFlux, where `SecurityContext` propagates via Reactor Context.

> **Scope:** Servlet examples use Spring Security 6.x, Spring Boot 3.x, and JUnit 5; Reactive examples use WebFlux and Reactor. The content focuses on proxy-based method security enabled by `@EnableMethodSecurity` or `@EnableReactiveMethodSecurity`.

## 2. How Does Proxy Mode Work?

Spring creates a proxy representing the advised bean. When another bean invokes a method through the proxy reference, the call passes through interceptors before reaching the target.

~~~mermaid
sequenceDiagram
    participant Caller as Controller / another bean
    participant Proxy as Spring AOP proxy
    participant Interceptor as Method-security interceptor
    participant Target as Target object

    Caller->>Proxy: readDocument("doc-42")
    Proxy->>Interceptor: Check @PreAuthorize
    Interceptor->>Interceptor: Read Authentication and authorities
    alt Authorized
        Interceptor->>Target: Call method
        Target-->>Interceptor: Result
        Interceptor-->>Proxy: Result
        Proxy-->>Caller: Result
    else Missing permission
        Interceptor-->>Proxy: AccessDeniedException
        Proxy-->>Caller: Exception
    end
~~~

Inside a bean with two methods, an internal call takes a different path:

~~~mermaid
flowchart TD
    A["External caller"] --> B["Proxy of ReportService"]
    B --> C["Target.preview()"]
    C --> D["this.readInternal()"]
    D --> E["Target.readInternal()"]
    E --> F["Method body runs"]
    G["Method-security interceptor"] -. "Not invoked again" .-> E
~~~

Here the proxy only intercepts calls entering from outside. Once the target is executing, `this` points to the target object itself; `this.readInternal()` is a plain Java method call. It does not pass through the proxy again.

This is not unique to Spring Security. Features built on Spring AOP proxies such as `@Transactional`, `@Cacheable`, `@Async`, or custom aspects can also be bypassed when one method calls another within the same bean. Each feature has its own configuration and rules, but the root cause of self-invocation in proxy mode is the same.

## 3. Reproducing the Bug with `@PreAuthorize`

Enable method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

A service with an intentional design flaw:

~~~java
// UnsafeReportService.java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class UnsafeReportService {

    public String preview(String reportId) {
        // Self-invocation: call does not go back through the Spring proxy.
        return readInternal(reportId);
    }

    @PreAuthorize("hasAuthority('report:read')")
    public String readInternal(String reportId) {
        return "REPORT-" + reportId;
    }
}
~~~

If an external caller invokes the proxied bean directly:

~~~java
unsafeReportService.readInternal("42");
~~~

method security is enforced and the caller must hold `report:read`.

However, if the caller invokes:

~~~java
unsafeReportService.preview("42");
~~~

the proxy intercepts `preview()`, and then `target.preview()` calls `this.readInternal()`. The second call executes on the target and skips the interceptor. Because `preview()` has no security policy of its own, a caller lacking `report:read` still receives the result.

### 3.1. Test Proving Self-Invocation Bypasses the Proxy

The test must load the Spring context and inject the real bean:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class SelfInvocationSecurityTest {

    @Autowired
    UnsafeReportService reports;

    @Test
    @WithMockUser(username = "lan", authorities = "report:write")
    void externalCallToSecuredMethodIsDenied() {
        assertThrows(AccessDeniedException.class,
            () -> reports.readInternal("42"));
    }

    @Test
    @WithMockUser(username = "lan", authorities = "report:write")
    void selfInvocationBypassesMethodSecurity() {
        assertEquals(
            "REPORT-42",
            reports.preview("42")
        );
    }
}
~~~

The two tests establish contrasting evidence:

- Calling `readInternal()` directly through the proxy bean: a caller lacking `report:read` is denied.
- Calling `preview()`: the same caller still receives the result because the internal call bypassed the proxy.

The second test intentionally documents a security flaw so learners understand the mechanism. Never keep this design in production if `preview()` exposes sensitive data. In real application tests, you can also verify that a collaborator such as a repository or audit recorder was called to prove the method body actually ran; use isolated test data to avoid shared state between tests.

**Do not use Mockito `@InjectMocks` to prove method security.** Objects created by Mockito are not beans wrapped in a Spring method-security proxy. Such unit tests can check Java logic, but they do not verify the interceptor.

## 4. Preferred Fix: Extracting the Protected Method into a Separate Bean

The clearest and easiest-to-test solution is to place the security boundary on another bean. The calling bean injects the dependency via Spring; calls will pass through the protected bean's proxy.

~~~java
// SecuredReportReader.java
public interface SecuredReportReader {
    String read(String reportId);
}
~~~

~~~java
// SecuredReportReaderService.java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class SecuredReportReaderService implements SecuredReportReader {

    @Override
    @PreAuthorize("hasAuthority('report:read')")
    public String read(String reportId) {
        return "REPORT-" + reportId;
    }
}
~~~

~~~java
// ReportPreviewService.java
import org.springframework.stereotype.Service;

@Service
public class ReportPreviewService {

    private final SecuredReportReader reader;

    public ReportPreviewService(SecuredReportReader reader) {
        this.reader = reader;
    }

    public String preview(String reportId) {
        // Call through injected bean; this reference is the reader's proxy.
        return reader.read(reportId);
    }
}
~~~

Now the call path is:

~~~mermaid
flowchart LR
    A["Controller"] --> B["ReportPreviewService"]
    B --> C["SecuredReportReader proxy"]
    C --> D["Method-security interceptor"]
    D --> E["SecuredReportReaderService target"]
~~~

Write tests for both outcomes:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class RefactoredReportSecurityTest {

    @Autowired
    ReportPreviewService previews;

    @Test
    @WithMockUser(username = "lan", authorities = "report:write")
    void callerWithoutReadAuthorityIsDeniedThroughFacade() {
        assertThrows(AccessDeniedException.class,
            () -> previews.preview("42"));
    }

    @Test
    @WithMockUser(username = "lan", authorities = "report:read")
    void callerWithReadAuthorityCanPreview() {
        assertEquals(
            "REPORT-42",
            previews.preview("42")
        );
    }
}
~~~

The first test is crucial: the caller invokes an unannotated facade, yet the facade delegates to the protected `reader` bean. Because the call goes through the `reader` proxy, method security denies access before `target.read()` executes.

Separating beans also gives each class a clear responsibility: the facade orchestrates the use case; the reader performs the read operation with its own access policy. When multiple callers exist—controllers, schedulers, and message consumers—they can all inject the same protected bean.

## 5. Alternative Workarounds and Trade-offs

### 5.1. Placing the Policy on the Outer Public Method

If every entry point into `preview()` requires the same permission, you can protect `preview()` directly:

~~~java
@PreAuthorize("hasAuthority('report:read')")
public String preview(String reportId) {
    return readInternal(reportId);
}
~~~

When the proxy intercepts `preview()`, callers lacking `report:read` are denied before the target runs. However, if `readInternal()` is also called from other beans, that public call path still needs protection. Do not let another public method invoke it internally and accidentally create a bypass path.

This works when a single permission applies to the entire outer use case. It does not work when `preview()` is broadly accessible while a sub-operation needs stricter permissions.

### 5.2. Self-Calling Through an Injected Proxy

Some projects use self-injection to keep calls going through the proxy. You can inject a lazy interface reference or use `ObjectProvider` to obtain the proxied bean when needed. This approach requires caution:

- Can create a circular dependency between the bean and itself.
- Proxy/interface configuration must match; calling the target directly still skips advice.
- Readers struggle to see why a bean injects itself as a dependency.
- Can complicate unit tests and bean lifecycles.

Only consider this when responsibilities cannot be separated into a distinct bean and you have tests proving the injected reference is genuinely a proxy.

### 5.3. `AopContext.currentProxy()`

Spring AOP can expose the current proxy via `AopContext.currentProxy()` if configured to expose it. Code can then invoke methods through that proxy instead of `this`.

This is rarely the first choice:

- Business code becomes tightly coupled to Spring AOP.
- Requires enabling `exposeProxy` in the proxy configuration.
- If a call runs outside an active proxy invocation context, `currentProxy()` is unavailable.
- Code becomes harder to read and port.

If used, you must write tests proving method security actually triggers. Never treat a successful call to `currentProxy()` as sufficient proof.

### 5.4. AspectJ Weaving

AspectJ weaving applies advice differently from proxy mode and can intercept certain internal calls that proxies miss. However, enabling weaving for Spring AOP does not mean every method security annotation automatically switches to an equivalent weaving mechanism. This is an architectural change requiring verification of support for the specific feature and version, weaving configuration, build/runtime agents, and integration tests. For most ordinary service applications, extracting a separate bean is far easier to understand.

## 6. Limitations of JDK Dynamic Proxies and CGLIB

Spring AOP typically creates proxies in one of two ways:

| Characteristic | JDK dynamic proxy | Class-based proxy (CGLIB) |
|---|---|---|
| Creation mechanism | Generates an object implementing the bean's interfaces | Generates a subclass of the target class |
| Type to inject | Interface implemented by the bean | Class or interface depending on configuration |
| Methods callable through proxy | Methods declared on the proxied interfaces | Methods that can be overridden and intercepted |
| Notable limitations | Methods absent from the interface are not exposed via the proxy | Cannot override `final` classes/`final` methods; `private` methods are not overridable interception points |
| Self-invocation | Still bypasses the proxy | Still bypasses the proxy |

### 6.1. JDK Dynamic Proxy

When using JDK proxies, callers should depend on the interface:

~~~java
public interface ReportReader {
    String read(String reportId);
}
~~~

~~~java
@Service
public class ReportReaderService implements ReportReader {

    @Override
    @PreAuthorize("hasAuthority('report:read')")
    public String read(String reportId) {
        return "REPORT-" + reportId;
    }
}
~~~

~~~java
@Service
public class ReportControllerFacade {

    private final ReportReader reader;

    public ReportControllerFacade(ReportReader reader) {
        this.reader = reader;
    }

    public String preview(String id) {
        return reader.read(id);
    }
}
~~~

If the proxy is a JDK dynamic proxy, injecting the concrete implementation type may be incompatible with the supplied proxy object. Injecting the interface decouples callers from the proxy type. The invoked method must appear on the interface exposed by the proxy.

### 6.2. CGLIB Class-Based Proxy

CGLIB creates a subclass to intercept methods. Because a subclass must override methods, a `final` class or `final` method cannot be intercepted by this mechanism; `private` methods cannot be overridden either. For method security, prefer `public` methods on Spring beans called through a proxy.

Do not guess from source code alone whether an application uses CGLIB or JDK proxies. AOP configuration, Spring Boot settings, and actual beans/interfaces determine the proxy type. You can inspect it with `AopUtils` in tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ReportProxyTypeTest {

    @Autowired
    ReportReader reader;

    @Test
    void injectedBeanIsAopProxy() {
        assertTrue(AopUtils.isAopProxy(reader));
    }
}
~~~

`AopUtils.isAopProxy()` only proves the object is an AOP proxy. A proxy might exist due to transactions, caching, or another advisor. To prove method security, add behavioral tests using a principal lacking permissions.

## 7. Other Places Where Proxies Can Be Bypassed

Self-invocation is not the only case:

| Call path | Why the method-security interceptor does not run |
|---|---|
| Using `new Service()` | Object is not managed by Spring and has no proxy. |
| Calling `this.securedMethod()` | Call goes directly to the target without returning to the proxy. |
| Calling a `private` method | Cannot be invoked through normal public/interface proxies; class proxies cannot override `private` methods. |
| Calling a method absent from the interface under JDK proxy | JDK proxy does not expose that method to callers. |
| Calling a `final` method under CGLIB proxy | Subclass cannot override a `final` method to insert advice. |
| Calling inside a constructor or target initialization | Target may be running before the complete proxy is published. |
| Calling the target directly through another reference | Call path bypasses the Spring proxy. |

With `@PostAuthorize`, `@PreFilter`, and `@PostFilter`, the same issue applies: if the call skips the interceptor, return-value checks or argument/result filtering do not happen either. Do not check only `@PreAuthorize` when auditing for self-invocation.

Other Spring AOP annotations can be affected similarly. For instance, a `@Transactional` method calling `this.writeAudit()` does not cause `writeAudit()` to open its own transaction as a reader might expect; a `@Cacheable` method internally calling another cacheable method can bypass cache advice. Verify each feature against its proxy mechanism and specific configuration.

## 8. Testing the Call Path with `MockMvc`

A controller can call the facade, and the facade calls the reader through its proxy:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/reports")
public class ReportController {

    private final ReportPreviewService previews;

    public ReportController(ReportPreviewService previews) {
        this.previews = previews;
    }

    @GetMapping("/{id}/preview")
    public String preview(@PathVariable String id) {
        return previews.preview(id);
    }
}
~~~

In HTTP tests, the filter chain configuration must let requests reach the controller so method security can be observed. Practice configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoHttpSecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
            .build();
    }
}
~~~

`MockMvc` test:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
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
class ReportProxyHttpTest {

    @Autowired
    MockMvc mvc;

    @Test
    void userWithReadAuthorityCanPreview() throws Exception {
        mvc.perform(get("/reports/42/preview")
                .with(user("lan").authorities(
                    new SimpleGrantedAuthority("report:read"))))
            .andExpect(status().isOk())
            .andExpect(content().string("REPORT-42"));
    }

    @Test
    void userWithoutReadAuthorityIsDeniedByReaderProxy()
            throws Exception {
        mvc.perform(get("/reports/42/preview")
                .with(user("lan").authorities(
                    new SimpleGrantedAuthority("report:write"))))
            .andExpect(status().isForbidden());
    }
}
~~~

Global `permitAll()` here is only to isolate method security. Real applications need appropriate URL authorization. Tests must load the real `ReportPreviewService`, `SecuredReportReaderService`, and controller; mocking the reader or facade stops verifying the service proxy.

## 9. WebFlux: Self-Invocation Remains a Proxy Limitation

Reactive method security uses `@EnableReactiveMethodSecurity` and Reactor Context to evaluate `Authentication`. Yet an internal call within the same target is still a direct Java call; it does not magically route back through a Spring proxy just because a method returns `Mono` or `Flux`.

Unsafe example:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class UnsafeReactiveReportService {

    public Mono<String> preview(String id) {
        return readInternal(id);
    }

    @PreAuthorize("hasAuthority('report:read')")
    public Mono<String> readInternal(String id) {
        return Mono.just("REPORT-" + id);
    }
}
~~~

If a caller invokes `preview()` through the proxy, `target.preview()` calls `this.readInternal()`. The protected method can run without going through the reactive method-security interceptor.

The fix is again extracting a separate bean:

~~~java
public interface ReactiveReportReader {
    Mono<String> read(String id);
}
~~~

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveReportReaderService implements ReactiveReportReader {

    @Override
    @PreAuthorize("hasAuthority('report:read')")
    public Mono<String> read(String id) {
        return Mono.just("REPORT-" + id);
    }
}
~~~

~~~java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveReportPreviewService {

    private final ReactiveReportReader reader;

    public ReactiveReportPreviewService(ReactiveReportReader reader) {
        this.reader = reader;
    }

    public Mono<String> preview(String id) {
        return reader.read(id);
    }
}
~~~

WebFlux configuration:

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
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .anyExchange().permitAll())
            .build();
    }
}
~~~

WebFlux controller:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveReportController {

    private final ReactiveReportPreviewService previews;

    public ReactiveReportController(ReactiveReportPreviewService previews) {
        this.previews = previews;
    }

    @GetMapping("/reactive/reports/{id}/preview")
    public Mono<String> preview(@PathVariable String id) {
        return previews.preview(id);
    }
}
~~~

`WebTestClient` testing two authority sets:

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
class ReactiveReportProxyTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void readAuthorityCanPreview() {
        client.mutateWith(mockUser("lan").authorities(
                new SimpleGrantedAuthority("report:read")))
            .get().uri("/reactive/reports/42/preview")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("REPORT-42");
    }

    @Test
    void writeOnlyAuthorityCannotPreview() {
        client.mutateWith(mockUser("lan").authorities(
                new SimpleGrantedAuthority("report:write")))
            .get().uri("/reactive/reports/42/preview")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

These tests require the application to actually run WebFlux and load the controller, facade, reader bean, and `ReactiveSecurityConfig`. `WebTestClient` subscribes to the `Mono` and sets a mock `Authentication` in Reactive `SecurityContext`. When testing a `Mono`-returning service directly, use `StepVerifier` with an appropriate Reactor Context; merely creating a publisher does not prove the interceptor ran.

## 10. Checklist for Auditing Self-Invocation in a Codebase

When reviewing a service with security annotations, trace call paths rather than just looking for annotations:

1. Find methods with `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, or `@PostFilter`.
2. Find every caller of each method, including callers in the same class.
3. Determine whether the caller invokes through an injected bean or uses `this.method()`.
4. Check whether the bean is created by Spring or instantiated manually with `new`.
5. Check whether the method is exposed on an interface if the application uses JDK proxies.
6. Check whether the class/method is `final` or the method is `private` when CGLIB is used.
7. Check whether calls happen inside constructors or initialization callbacks before the proxy is ready.
8. Write a missing-authority test along the real call path, not only calling the annotated method directly.
9. If extracted into separate beans, test `facade → secured bean` to ensure calls traverse the proxy.
10. If a self-injection or `AopContext` workaround is used, document why and add tests proving the interceptor runs.

You can use `AopUtils` to verify an injected object is a proxy, but that alone is insufficient. A proxy might exist for another advisor. Behavioral tests with a principal lacking permission are what prove method security protects the real call path.

## 11. Common Errors and How to Fix Them

| Symptom | Cause | How to fix |
|---|---|---|
| `@PreAuthorize` is present, yet internal calls still execute. | Self-invocation uses `this` and bypasses the proxy. | Move the protected method to a separate bean or protect the outer public use case. |
| Direct service call in a unit test is not blocked. | Test created the object with `new` or `@InjectMocks`. | Use `@SpringBootTest` and inject the real bean. |
| Controller calls facade, facade calls sensitive method, yet missing permission still passes. | Facade and sensitive method live on the same target; internal call skips the proxy. | Inject a separate protected bean into the facade. |
| Injecting the implementation fails after enabling AOP. | Bean is provided as a JDK interface proxy. | Inject the interface exposed by the proxy or configure proxy mode as needed. |
| `private`/`final` methods are not advised under CGLIB. | Class proxy cannot override those call points. | Place policies on suitable methods, typically `public` methods on injected beans. |
| Checking `AopUtils.isAopProxy()` alone and concluding it is safe. | Proxy may come from transaction/cache or another advisor. | Add negative tests proving missing authority is denied. |
| `@PostAuthorize` or `@PostFilter` are also bypassed. | Call skips the method-security interceptor. | Audit every method security annotation on the call path, not just `@PreAuthorize`. |
| `@Transactional` does not take effect on self-calls. | Same proxy-based AOP limitation. | Extract transactional operations to another bean or place transactions at the use-case boundary. |
| WebFlux returns results despite `@PreAuthorize`. | Reactive self-invocation or reactive method security not enabled. | Check proxying and `@EnableReactiveMethodSecurity`; call through a separate Reactive bean. |
| `AopContext.currentProxy()` throws a runtime error. | Proxy is not exposed or code is not running inside a proxy invocation context. | Prefer extracting a separate bean; if forced to use it, configure `exposeProxy` and test thoroughly. |

## 12. Practice Exercises and Completion Criteria

1. Create `UnsafeReportService` where `preview()` calls `readInternal()` via `this`; annotate `readInternal()` with `@PreAuthorize("hasAuthority('report:read')")`.
2. Use `@SpringBootTest` and `@WithMockUser(authorities = "report:write")` to prove calling `readInternal()` directly is denied while calling `preview()` still runs. Explain exactly which call goes through the proxy.
3. Extract `readInternal()` into a separate `SecuredReportReader` bean and inject that interface into `ReportPreviewService`.
4. Rewrite the tests so a `report:write` caller is denied through the facade while `report:read` is allowed.
5. Check `AopUtils.isAopProxy()` on the injected bean, then prove enforcement with a negative behavioral test; explain why checking only for a proxy is not enough.
6. Try both JDK proxy and class-based proxy configurations if your project supports them; test injection, interface methods, `final` methods, and `private` method limits.
7. Find a `@Transactional` or `@Cacheable` method that calls another method in the same bean; predict which advice is bypassed and write an appropriate test.
8. On WebFlux, create a reactive facade calling a separate reactive reader bean; use `WebTestClient` with `mockUser` to test valid and invalid authorities.
9. Audit your codebase using the checklist and document any call paths at risk of bypassing method security.

**Completion criteria:** Learners can explain why `this.method()` does not go through the Spring proxy, demonstrate the bypass with a test using a principal lacking permission, and fix it by extracting a bean and proving proxy traversal from the facade. Tests must verify real behavior on the Servlet or Reactive stack used by the application.

## References

- [Spring Framework — Understanding AOP Proxies and Self Invocation](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)
- [Spring Security 6.5 — Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html)
- [Spring Security 6.5 — Reactive Method Security](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/method.html)
- [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/introduction-proxies.html)
