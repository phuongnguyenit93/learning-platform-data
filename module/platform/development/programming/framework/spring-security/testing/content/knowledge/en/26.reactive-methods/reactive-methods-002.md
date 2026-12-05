# Invoking a Proxied Bean Returning Mono or Flux

Reactive method security only protects calls that go through a **Spring-managed proxy**. When a service is configured with `@EnableReactiveMethodSecurity` and a method has `@PreAuthorize`, the caller must invoke the Spring-injected bean; then verify the `Mono` or `Flux` publisher by subscribing, for example with `StepVerifier`. Creating the service manually with `new`, calling methods via `this`, or bypassing the proxy can prevent the interceptor from running.

This lesson in the **Spring Security Testing** module focuses on this invocation boundary: how to inject and invoke a proxied bean, how to understand authorization errors in reactive publishers, how to maintain `SecurityContext` in the Reactor Context, and how to verify that the repository/business logic does not execute when the user is denied. Examples use both `Mono` and `Flux`, with direct testing via `StepVerifier` and HTTP testing via `WebTestClient`.

## 1. Why Does the Proxy Matter?

Spring method security relies on AOP interceptors. When Spring creates a bean with protected methods, the bean is exposed to callers as a proxy. The proxy intercepts the call, runs the authorization interceptor, and then allows execution to proceed according to the policy.

~~~mermaid
flowchart TD
    A[Caller injects bean from Spring] --> B[Proxy intercepts method call]
    B --> C[Target method creates Mono or Flux]
    C --> D[Interceptor wraps publisher with authorization]
    D --> E[Caller subscribes]
    E --> F{Is Authentication authorized?}
    F -- No --> G[Publisher emits AccessDeniedException]
    F -- Yes --> H[Reactive work is subscribed]
    H --> I[Publisher emits data or completes]
~~~

With reactive method security, the method can be invoked to build a publisher; the interceptor attaches authorization checks to the publisher and verifies permissions during subscription. The publisher's reactive work only proceeds when authorization allows it. Therefore, you should not just invoke the method and conclude permissions were checked:

~~~java
Mono<Report> result = reportOperations.findById(id);
// The publisher has only been created; there is no subscriber yet to observe the outcome.
~~~

Subscribe with `StepVerifier`, `WebTestClient`, or an actual subscriber:

~~~java
StepVerifier.create(reportOperations.findById(id))
    .expectNextCount(1)
    .verifyComplete();
~~~

If the user lacks permission, the subscriber receives an error signal instead of data. This is reactive behavior; it is not necessarily a synchronous exception thrown at the line where the method is called.

Because the method may execute Java code used to assemble the publisher prior to subscription, avoid performing imperative side effects during assembly. Put operations inside `Mono.defer` or `Flux.defer` so they only execute within the pipeline after authorization succeeds.

## 2. Injecting Beans Through the Spring Container

Example of a service exposing an interface so callers depend on an abstraction:

~~~java
public interface ReportOperations {
    Mono<Report> findById(UUID id);
    Flux<Report> findRecent();
    Mono<Void> archive(UUID id);
}

@Service
class SecuredReportService implements ReportOperations {

    private final ReportRepository repository;

    SecuredReportService(ReportRepository repository) {
        this.repository = repository;
    }

    @Override
    @PreAuthorize("hasAuthority('report:read')")
    public Mono<Report> findById(UUID id) {
        return repository.findById(id);
    }

    @Override
    @PreAuthorize("hasAuthority('report:read')")
    public Flux<Report> findRecent() {
        return repository.findRecent();
    }

    @Override
    @PreAuthorize("hasAuthority('report:archive')")
    public Mono<Void> archive(UUID id) {
        return repository.archive(id);
    }
}
~~~

In this example, annotations are placed on the public methods of the implementation. Callers inject `ReportOperations` from the application context:

~~~java
@Service
class ReportFacade {

    private final ReportOperations reports;

    ReportFacade(ReportOperations reports) {
        this.reports = reports;
    }

    Mono<Report> load(UUID id) {
        return reports.findById(id);
    }
}
~~~

`ReportFacade` receives the bean via constructor injection. Calling `reports.findById(id)` goes through the reference provided by Spring, so the method security interceptor has a chance to apply. In tests, also inject `ReportOperations` or `ReportFacade` from the context instead of instantiating the implementation directly.

Do not write:

~~~java
ReportOperations reports = new SecuredReportService(repository);
~~~

A directly instantiated object does not go through Spring's proxy creation process. The `@PreAuthorize` annotation is still on the method, but no interceptor automatically runs on that object.

## 3. Proxies Do Not Intercept Self-Invocation

A bean calling its own protected method via `this` bypasses the proxy:

~~~java
@Service
class ReportService {

    public Mono<Report> loadForDashboard(UUID id) {
        // Internal calls do not go back through the proxy.
        return this.findById(id);
    }

    @PreAuthorize("hasAuthority('report:read')")
    public Mono<Report> findById(UUID id) {
        return repository.findById(id);
    }
}
~~~

External callers invoke `loadForDashboard` through the proxy, but the `this.findById` call happens inside the target object. The interceptor for `findById` is not triggered simply because the method carries the annotation.

Appropriate design approaches:

- Extract the protected method into a separate service bean and inject that bean.
- Have callers invoke the protected method directly through the proxy.
- If self-reference is needed, use a Spring-supported proxy-aware design and test it explicitly; avoid turning proxy self-calls into hard-to-maintain circular dependencies.

Similarly, methods on objects created with `new`, unmanaged test fixture objects, or target objects unwrapped and called directly have no method security guarantees.

## 4. Proxy Types and Method Signatures

Spring AOP can use JDK dynamic proxies or class-based proxies. With JDK proxies, callers typically inject interfaces; with class-based proxies, Spring generates a subclass of the target class. To prevent tests from depending on proxy implementation details:

- Inject the interface when the service has an appropriate interface.
- Keep protected methods public and call them through the proxied bean.
- Avoid `final` classes/methods when class-based proxies are needed.
- Do not cast to the target object or unwrap the target from the proxy to invoke it directly.
- Check the application's proxy configuration if tests behave differently between interfaces and classes.

You can use `AopUtils.isAopProxy` for diagnostics in tests:

~~~java
assertThat(AopUtils.isAopProxy(reportOperations)).isTrue();
~~~

This assertion only confirms the reference is an AOP proxy; it does not prove the authorization expression is right or that the publisher is subscribed properly. Behavior still needs to be verified with tests for both authorized and unauthorized users.

## 5. Both Mono and Flux Must Be Returned from Protected Methods

Reactive method security requires methods to return a reactive publisher so the interceptor can combine authorization with reactive execution. Common signatures:

~~~java
@PreAuthorize("hasAuthority('report:read')")
public Mono<Report> findById(UUID id) {
    return repository.findById(id);
}

@PreAuthorize("hasAuthority('report:read')")
public Flux<Report> findRecent() {
    return repository.findRecent();
}

@PreAuthorize("hasAuthority('report:archive')")
public Mono<Void> archive(UUID id) {
    return repository.archive(id);
}
~~~

- `Mono<T>` emits at most one element or completes empty.
- `Flux<T>` emits zero, one, or many elements.
- `Mono<Void>` represents an asynchronous operation where only completion or error matters.

Do not turn a reactive method into `void` and call `subscribe()` internally:

~~~java
// Avoid: the publisher is detached from the caller and the method does not return a publisher.
@PreAuthorize("hasAuthority('report:archive')")
public void archive(UUID id) {
    repository.archive(id).subscribe();
}
~~~

When a method returns `void`, the reactive interceptor has no publisher to attach reactive-context checks to. Moreover, internal subscription detaches errors and operation lifecycle from the caller. Return `Mono<Void>` so the caller controls subscription and observes the outcome.

## 6. Do Not Perform Side Effects Before the Protected Publisher

The method body may be called to build the publisher. Therefore, do not place imperative side effects before returning `Mono`/`Flux`:

~~~java
@PreAuthorize("hasAuthority('report:archive')")
public Mono<Void> archive(UUID id) {
    auditLog.write("archive requested: " + id); // Eager side effect.
    return repository.archive(id);
}
~~~

The snippet above can write logs or cause side effects while the method is called to construct the publisher, before the subscriber observes the authorization result. Move the work into the reactive pipeline:

~~~java
@PreAuthorize("hasAuthority('report:archive')")
public Mono<Void> archive(UUID id) {
    return Mono.defer(() -> {
        auditLog.write("archive requested: " + id);
        return repository.archive(id);
    });
}
~~~

Reactive repository calls usually only build a publisher and execute on subscription, but do not assume every library is lazy. Check the API contract and wrap eager operations in `Mono.defer`/`Flux.defer` when needed. Do not call `block()` or `subscribe()` inside protected methods.

## 7. SecurityContext Must Follow the Reactor Context

In Reactive, threads can switch between operators. Spring Security uses the Reactor Context to carry authentication through the pipeline, rather than relying on a fixed `ThreadLocal`.

If a service needs to read the current user:

~~~java
Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName());
}
~~~

Do not use `SecurityContextHolder.getContext()` as in imperative code and expect it to always hold the principal inside a reactive pipeline. Also do not manually subscribe to publishers inside the service, as the caller's context may no longer be bound to that subscription.

Standard Reactor operators preserve the Reactor Context according to Reactor semantics. When integrating external callbacks or async APIs, verify context propagation; do not assume a callback running outside the pipeline automatically has the security context.

`@PreAuthorize` also needs authentication from the reactive context to evaluate expressions. A test with `@WithMockUser` where the publisher runs as anonymous is usually a sign that the test context/listener is not configured properly or the publisher is subscribed outside the expected context.

## 8. Directly Testing a Mono Proxy with StepVerifier

Direct service tests verify the method interceptor without needing an HTTP layer. Load the application context containing `@EnableReactiveMethodSecurity`, inject the proxied interface, and use `StepVerifier`.

~~~java
@SpringBootTest
class ReportOperationsSecurityTest {

    @Autowired
    ReportOperations reportOperations;

    @Autowired
    ReportRepository reportRepository;

    private static final UUID REPORT_ID =
        UUID.fromString("11111111-1111-1111-1111-111111111111");

    @Test
    @WithMockUser(authorities = "report:read")
    void readerCanSubscribeToFindById() {
        StepVerifier.create(reportOperations.findById(REPORT_ID))
            .expectNextMatches(report -> report.id().equals(REPORT_ID))
            .verifyComplete();
    }

    @Test
    @WithMockUser(authorities = "report:write")
    void writerWithoutReadAuthorityIsDenied() {
        StepVerifier.create(reportOperations.findById(REPORT_ID))
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
~~~

The example assumes the test context has a repository containing a report with `REPORT_ID`. You can use a test database or a mock repository. For tests using mocks, verify that the repository is not called on the denied path:

~~~java
verify(reportRepository, never()).findById(REPORT_ID);
~~~

This proves authorization blocked execution before data access. If the test uses a real repository, replace interaction assertions by verifying that no unwanted queries or mutations occurred.

### Supporting Reactor Context in Tests

Spring Security Test provides `@WithMockUser` and `ReactorContextTestExecutionListener` to support `@WithMockUser` in reactive method security. When using Spring's default test execution listeners, this listener is registered by Spring Security Test. If the project customizes `@TestExecutionListeners` and disables default listeners, keep the corresponding reactive listener registered.

Another option is to set authentication explicitly in the Reactor Context:

~~~java
Authentication authentication =
    UsernamePasswordAuthenticationToken.authenticated(
        "lan",
        "N/A",
        List.of(new SimpleGrantedAuthority("report:read"))
    );

StepVerifier.create(
        reportOperations.findById(REPORT_ID)
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(authentication)))
    .expectNextCount(1)
    .verifyComplete();
~~~

The explicit approach is useful when tests need exact control over authentication or do not use test annotations. The context is attached to the publisher subscription; do not just invoke the method and add context to an unrelated publisher.

## 9. Testing Flux and Mono<Void>

For `Flux`, check both item count/content and the denied branch:

~~~java
@Test
@WithMockUser(authorities = "report:read")
void readerCanSubscribeToRecentReports() {
    StepVerifier.create(reportOperations.findRecent())
        .expectNextCount(2)
        .verifyComplete();
}

@Test
@WithMockUser(authorities = "report:write")
void writerCannotSubscribeToRecentReports() {
    StepVerifier.create(reportOperations.findRecent())
        .expectError(AccessDeniedException.class)
        .verify();
}
~~~

For operations returning `Mono<Void>`, do not use `expectNext`; verify publisher completion:

~~~java
@Test
@WithMockUser(authorities = "report:archive")
void archivistCanArchive() {
    StepVerifier.create(reportOperations.archive(REPORT_ID))
        .verifyComplete();
}

@Test
@WithMockUser(authorities = "report:read")
void readerCannotArchive() {
    StepVerifier.create(reportOperations.archive(REPORT_ID))
        .expectError(AccessDeniedException.class)
        .verify();
}
~~~

If your version or configuration wraps access denied into a specific subtype, assert according to your project's exception contract, such as `expectErrorMatches(error -> error instanceof AccessDeniedException)`. Do not change errors into successes just to make tests pass.

## 10. WebTestClient Testing Calls Through Controller to Proxy

Direct service tests prove method security. To verify that WebFlux requests go through the HTTP filter chain and then reach the service proxy, use `WebTestClient` integrated with Spring Security:

~~~java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    private final ReportOperations reports;

    ReportController(ReportOperations reports) {
        this.reports = reports;
    }

    @GetMapping("/{id}")
    Mono<Report> findById(@PathVariable UUID id) {
        return reports.findById(id);
    }
}
~~~

Test:

~~~java
@SpringBootTest
@AutoConfigureWebTestClient
class ReportControllerSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void readerCanReadReport() {
        webTestClient
            .mutateWith(mockUser().authorities(
                new SimpleGrantedAuthority("report:read")))
            .get()
            .uri("/api/reports/11111111-1111-1111-1111-111111111111")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void userWithoutReadAuthorityIsDeniedByMethodSecurity() {
        webTestClient
            .mutateWith(mockUser().authorities(
                new SimpleGrantedAuthority("report:write")))
            .get()
            .uri("/api/reports/11111111-1111-1111-1111-111111111111")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

Both tests assume URL rules require authentication while allowing authenticated users through to the controller; the service then requires `report:read`. If URL rules reject first, the test does not prove method security. Keep the URL policy permissive enough for valid requests to reach the controller and use distinct authorities to isolate method authorization.

## 11. Distinguishing HTTP Errors from Method Security Errors

A rejected request can be blocked at multiple layers:

| Observation | Possible Cause | How to Isolate |
| --- | --- | --- |
| Anonymous receives `401`/redirect before controller | HTTP authentication | Use a mock user to test the method layer separately. |
| Authenticated user receives `403` at URL before controller | HTTP authorization | Allow the URL for authenticated users and test the service method. |
| URL passes but service publisher emits access denied | Reactive method security | Call the proxy directly with StepVerifier or verify the controller called the service. |
| Repository is not called | Method security may have blocked before business logic | Verify user/token and add a control test with sufficient permissions. |
| Repository is called despite denied method | Eager side effect, call bypassed proxy, or annotation not applied | Check the proxy, self-invocation, and how the publisher is created. |

Method security does not replace HTTP security. A protected service can still be reached from URLs lacking proper authentication policies; conversely, an `authenticated()` URL does not guarantee the caller holds business authorities.

## 12. Common Mistakes When Invoking Proxied Beans

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Annotation is present but method still runs | Caller invoked an object created with `new` | Inject the bean from the Spring context. |
| External calls are blocked, internal calls are not | Self-invocation via `this` | Move the method to another bean or call via the proxy. |
| Test does not receive access denied | Publisher is not subscribed | Use StepVerifier/WebTestClient to trigger and observe the publisher. |
| Test gets a different synchronous error than expected | Method performs eager work/side effects before returning the publisher | Move the work into `Mono.defer`/`Flux.defer`. |
| Context has no user | Subscription does not carry Reactor Context | Use `@WithMockUser` with the reactive listener or `contextWrite`. |
| Repository still executes on the denied branch | Call bypassed the proxy or had eager side effects | Check the proxy and verify repository invocations. |
| `void` method is not protected with reactive semantics | Does not return a Publisher | Return `Mono<Void>` and let the caller subscribe. |
| Proxy does not intercept method | `final` method/class, visibility, or unsuitable proxy type | Use public methods and inject via an appropriate interface/proxy. |

## 13. Checklist for Testing Proxied Calls

- [ ] The service is a Spring-managed bean.
- [ ] `@EnableReactiveMethodSecurity` configuration is loaded in the test context.
- [ ] Callers inject the bean via Spring, preferably through an appropriate interface.
- [ ] Protected methods return `Mono`, `Flux`, or a supported reactive Publisher.
- [ ] Invocations go through the proxy, not direct target calls or self-invocation.
- [ ] Publishers are subscribed to using StepVerifier or WebTestClient.
- [ ] Authentication is present in the Reactor Context.
- [ ] Tests cover both authorized and unauthorized users.
- [ ] Denied branches emit access denied and the repository/service produces no side effects.
- [ ] Side effects are placed inside the pipeline, not executed eagerly before authorization.
- [ ] HTTP authorization is isolated from method authorization in tests.

## Practice Exercise

An `InvoiceOperations` bean has two methods:

- `Mono<Invoice> findById(UUID id)` requiring `invoice:read`.
- `Mono<Void> approve(UUID id)` requiring `invoice:approve`.

Write tests:

1. Inject the bean from the Spring context and confirm the reference is an AOP proxy.
2. A user with `invoice:read` subscribes to `findById` and receives the invoice.
3. A user with only `invoice:approve` subscribes to `findById` and receives access denied.
4. A user with `invoice:approve` subscribes to `approve` and the publisher completes.
5. A user with only `invoice:read` subscribes to `approve` and receives access denied.
6. Verify the repository is not called in the denied cases.
7. Invoke the method through another facade bean and verify the call still goes through the proxy.
8. Create a self-invocation example, observe the proxy limitation, then refactor the method into a separate bean.

**Self-check:** Why is `reportOperations.findById(id)` alone not enough to conclude authorization was checked? Because the method returns a publisher; the test must subscribe to observe the result or error signal in the reactive pipeline.

## Key Takeaways

Invoke protected methods through a **Spring-injected proxied bean**, and let the caller subscribe to `Mono`/`Flux`. Reactive method security binds authorization to the publisher and uses the Reactor Context to retrieve authentication. Manually instantiating objects, calling via `this`, returning `void` and subscribing internally, or performing eager side effects can cause tests to bypass security boundaries. Use `StepVerifier` for services, `WebTestClient` for full HTTP flows, and verify that repositories do not run when access is denied.
