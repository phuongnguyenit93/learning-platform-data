# Verifying After Subscription Instead of Only Creating a Publisher

In Spring WebFlux, a method call returning `Mono<T>` or `Flux<T>` typically **only builds a description of work**. It does not automatically mean data queries, state mutations, or authorization checks have completed. When testing **Reactive Method Security** with `spring-security-test`, if a test merely calls a method and asserts the Publisher is non-`null`, the test can easily give a false positive: nobody subscribed, and there are no completion or error signals to assert.

This lesson belongs to the **Reactive Methods** chapter of the `SPRING_SECURITY_TESTING` module, where learners verify authentication, authorization, and HTTP protection on Servlet/Reactive stacks using `MockMvc`, `WebTestClient`, `@WithMockUser`, and `SecurityContext` builders. The focus of this lesson is how to **actually trigger and observe authorization checks after subscription**: using `StepVerifier`, `ReactiveSecurityContextHolder`, asserting `AccessDeniedException`, verifying whether services/dependencies were invoked, and extending to `WebTestClient`.

> **Core Principle:** Testing a Publisher must **subscribe and await verifiable signals**. Creating a Publisher, asserting `notNull`, or calling `StepVerifier.create(...)` without `verify()` does not prove reactive authorization ran.

## 1. Method Invocation and Subscription Are Two Separate Moments

A *cold publisher* usually defers execution until a Subscriber subscribes. Consider:

```java
Mono<Void> publisher = reportService.export("R-42");
// Has not necessarily queried the DB, sent a message, or finished checking permissions.

StepVerifier.create(publisher)
        .verifyComplete();
// Subscribed: verifies the publisher emits a completion signal.
```

In the second snippet, `verifyComplete()` subscribes, drives the Publisher, and confirms it finishes without error. When access is denied, the test must **expect an error** instead of completion.

```mermaid
sequenceDiagram
    actor Test as JUnit test
    participant Proxy as Spring method-security proxy
    participant Pub as Mono / Flux
    participant Ctx as Reactor SecurityContext
    participant Gateway as Business dependency
    Test->>Proxy: export("R-42")
    Proxy-->>Test: Publisher
    Note over Test,Pub: No proof yet that authentication/permissions were checked
    Test->>Pub: StepVerifier.create(...).verify()
    Pub->>Ctx: Read Authentication from Reactor context
    alt Missing REPORT_EXPORT
        Pub-->>Test: onError(AccessDeniedException)
        Note over Gateway: Must not produce side effects
    else Has REPORT_EXPORT
        Pub->>Gateway: Execute business publisher
        Gateway-->>Pub: onComplete
        Pub-->>Test: onComplete
    end
```

This is the conceptual flow for a **properly protected reactive method**, with business logic deferred via `Mono.defer(...)`. Do not claim that *all* Java code is always deferred until subscription: **code that constructs the Publisher can run immediately when the method is called**. Only operations inside a lazy reactive source, such as `Mono.defer`, are deferred by design. This exact distinction makes it necessary for tests to observe both subscription time and side effects.

| Action in Test | Guarantees Subscription? | What Does It Prove? |
|---|---|---|
| `Mono<?> p = service.run()` | No | The method returned a Publisher object (if no synchronous error occurred). |
| `assertThat(p).isNotNull()` | No | Checks reference only; draws no conclusion about authorization. |
| `StepVerifier.create(p)` | Not yet | Only builds the test script; `verify` has not been called. |
| `StepVerifier.create(p).verifyComplete()` | **Yes** | The Publisher was subscribed to and completed without error. |
| `StepVerifier.create(p).expectError(...).verify()` | **Yes** | The Publisher was subscribed to and emitted the expected error type. |
| `p.block()` / `p.block(Duration)` | Yes for cold Mono | Executes, though error/signal assertions are less flexible; never use `block` on production event loops. |
| `WebTestClient...exchange()` | Yes, on the HTTP flow handled by WebFlux | Tests end-to-end over HTTP with SecurityWebFilterChain and real handlers if bound properly. |

## 2. Why Do Publisher-Creation-Only Tests Pass Falsely?

An **insufficient** example:

```java
@Test
void deniedUser_testThatProvesNothing() {
    Mono<Void> result = exportService.export("R-42");

    assertThat(result).isNotNull();
    // No subscription -> denial is not verified.
    // The test can still PASS even if @PreAuthorize is removed.
}
```

Similarly, the snippet below misses the decisive step:

```java
StepVerifier.create(exportService.export("R-42"))
        .expectError(AccessDeniedException.class);
// Missing .verify(): the expectation is described but never executed.
```

In practice, interceptors and code blocks run at different moments; tests must not infer that "the method was called" means "Spring evaluated authorization and blocked business work". A meaningful test must verify **`onNext`/`onComplete`/`onError` after subscription** and, where relevant, **interactions with side-effecting dependencies**.

## 3. Enabling Real Reactive Method Security

Examples apply to Spring Boot WebFlux, Java 17+ with `spring-boot-starter-webflux`, `spring-boot-starter-security`, `spring-boot-starter-test`, `spring-security-test`, and `reactor-test`. `reactor-test` provides `StepVerifier`/`PublisherProbe`; if missing from the test classpath, add the dependency with test scope.

For Spring Security to create interceptors for method security annotations, enable `@EnableReactiveMethodSecurity` and invoke through a **Spring-managed bean**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration
        .EnableReactiveMethodSecurity;

@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {
}
```

A business gateway producing side effects:

```java
import reactor.core.publisher.Mono;

public interface ExportGateway {
    Mono<Void> send(String reportId);
}
```

Service with authorization annotation:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReportExportService {
    private final ExportGateway gateway;

    public ReportExportService(ExportGateway gateway) {
        this.gateway = gateway;
    }

    @PreAuthorize("hasAuthority('REPORT_EXPORT')")
    public Mono<Void> export(String reportId) {
        return Mono.defer(() -> gateway.send(reportId));
    }
}
```

`@PreAuthorize` requires the **exact** `REPORT_EXPORT` authority. It does not prepend `ROLE_` as `hasRole("...")` does. `Mono.defer` ensures `gateway.send(reportId)` runs upon subscription, not when building the Publisher. This establishes a clean boundary: callers lacking permission cannot make the dependency send data or cause side effects.

**Condition for tests to be valid:** Inject `ReportExportService` from the Spring context; do not write `new ReportExportService(...)`. Creating the object manually or calling internal methods without going through the proxy can bypass method security annotations. Spring must also have method security configuration enabled in the exact test context in use.

## 4. Attaching Authentication to Reactor Context in Unit/Integration Tests

In Servlet applications, many developers are used to calling `SecurityContextHolder.getContext().setAuthentication(...)` before calling a method. In Reactive, authentication must travel with the **Reactor context** through the publisher chain, rather than residing solely in the JUnit thread's ThreadLocal.

We construct an `Authentication` and pass it into the publisher using `ReactiveSecurityContextHolder.withAuthentication(...)`:

```java
import java.util.List;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

static Authentication authenticationWith(String authority) {
    return new UsernamePasswordAuthenticationToken(
            "lan",
            "unused",
            List.of(new SimpleGrantedAuthority(authority)));
}

static <T> Mono<T> withUser(
        Mono<T> publisher,
        String authority
) {
    return publisher.contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                    authenticationWith(authority)));
}
```

These are two helpers **inside the test class**. We use the three-argument constructor of `UsernamePasswordAuthenticationToken` to create an `Authentication` marked as authenticated with the specified authority list. `contextWrite` attaches the info for that subscription's Reactive pipeline; it does not permanently install a user across all requests or tests.

You can use `@WithMockUser` in Spring tests configured with `spring-security-test` and matching listeners; however, **explicitly attaching the Reactor context** in this example makes the verification point clear and avoids confusion with ThreadLocal-style `SecurityContextHolder`.

## 5. Core Test: Subscribe First, Then Assert Denial

The Spring integration test class below keeps the real `ReportExportService` and replaces `ExportGateway` with a Mockito mock. `@MockitoBean` is a Spring Framework 6.2+/Spring Boot 3.4+ API; for older versions use the corresponding mock bean mechanism.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.security.access.AccessDeniedException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@SpringBootTest
class ReportExportMethodSecurityTest {
    @Autowired
    ReportExportService exportService; // Real bean: must go through proxy

    @MockitoBean
    ExportGateway gateway; // Mock only the downstream dependency

    @Test
    void deniedAfterSubscribe_andGatewayIsNotCalled() {
        Mono<Void> result = withUser(
                exportService.export("R-42"),
                "REPORT_READ");

        // Creating the Publisher does not prove authorization by itself.
        // The real assertion comes after subscribing:
        StepVerifier.create(result)
                .expectError(AccessDeniedException.class)
                .verify();

        verifyNoInteractions(gateway);
    }

    @Test
    void allowedAfterSubscribe_andGatewayRuns() {
        when(gateway.send("R-42"))
                .thenReturn(Mono.empty());

        Mono<Void> result = withUser(
                exportService.export("R-42"),
                "REPORT_EXPORT");

        StepVerifier.create(result)
                .verifyComplete();

        verify(gateway).send("R-42");
    }
}
```

In the code above, `withUser(...)` and `authenticationWith(...)` from Section 4 must be placed in the same test class (or a shared utility class). The test methods do not instantiate `ReportExportService` manually, giving `@PreAuthorize` a chance to execute via the proxy.

**Two crucial branches:**

- User with `REPORT_READ` lacking `REPORT_EXPORT`: after subscribing, the Publisher emits `AccessDeniedException` (or a subtype). The test verifies the dependency **was never invoked**.
- User with `REPORT_EXPORT`: after subscribing, the Publisher completes; the dependency was invoked with `R-42`.

With Reactive method security, authorization errors are emitted as an `onError` signal in the pipeline. `StepVerifier` observes the error, whereas `assertThat(publisher).isNotNull()` does not. Interaction assertions must come **after** `verify()`; checking interactions too early may merely reflect that the Publisher has not yet been subscribed to.

### Why Is Testing Only the Denied Branch Still Not Enough?

A misconfiguration that denies **all** users would still keep an `expectError(AccessDeniedException.class)` test green. An authorized `verifyComplete()` test that verifies dependency execution is mandatory; together they catch both **over-permissive** and **over-restrictive** policies.

## 6. Verifying Actual Publisher Subscription with PublisherProbe

`reactor-test` provides `PublisherProbe` to observe subscription, requests, and cancellation. This tool is especially useful when a method security test must prove whether a downstream business Publisher **ran or did not run**, rather than merely whether a Java method was called.

```java
import reactor.test.publisher.PublisherProbe;

@Test
void allowedFlowSubscribesToGatewayPublisher() {
    PublisherProbe<Void> probe = PublisherProbe.empty();
    when(gateway.send("R-42"))
            .thenReturn(probe.mono());

    Mono<Void> result = withUser(
            exportService.export("R-42"),
            "REPORT_EXPORT");

    probe.assertWasNotSubscribed();

    StepVerifier.create(result)
            .verifyComplete();

    probe.assertWasSubscribed();
    probe.assertWasRequested();
    verify(gateway).send("R-42");
}
```

Denied cases can assert `verifyNoInteractions(gateway)` as in Section 5, or if business code intentionally returns a pre-built Publisher, use `PublisherProbe.assertWasNotSubscribed()` to prove **the downstream Publisher was not subscribed to**. The two assertions differ:

| Assertion | What It Observes | Limitation |
|---|---|---|
| `verify(gateway).send(...)` | Dependency's Java method was called. | Does not guarantee the returned Publisher was subscribed to. |
| `verifyNoInteractions(gateway)` | No Mockito calls to the dependency. | Does not observe side effects on other objects. |
| `probe.assertWasSubscribed()` | The probed Publisher received a subscription. | Does not inherently prove business logic outside the probe succeeded. |
| `probe.assertWasNotSubscribed()` | The probed Publisher has not been subscribed to. | Does not prove other publishers haven't run. |
| `StepVerifier.verifyComplete()` | Publisher was subscribed to and completed cleanly. | Does not prove security by itself if requests/tests bypass the security proxy. |

Good tests combine **reactive signals** with **real interactions/effects**.

## 7. Dangerous Trap: Side Effects Happening Before Subscription

Never assume every method returning `Mono` automatically defers work. Compare:

```java
// RISK: emits event immediately when the Java method runs.
public Mono<Void> exportEagerly(String id) {
    auditLogger.write("EXPORT_REQUESTED", id); // Synchronous side effect!
    return gateway.send(id);
}

// BETTER: invoke side-effecting tasks only upon subscription.
public Mono<Void> exportLazily(String id) {
    return Mono.defer(() -> {
        auditLogger.write("EXPORT_REQUESTED", id);
        return gateway.send(id);
    });
}
```

In the first method, `auditLogger.write(...)` can run **right during the Java invocation**, before reactive authorization checks permissions at subscription time; this invalidates the assumption "no subscription means no side effects". In the second method, logic sits inside `Mono.defer` and can be blocked before execution if the reactive method-security interceptor works properly.

A similar trap:

```java
// If remoteService.startNow() kicks off work immediately,
// Mono.fromFuture(...) cannot undo side effects that already started.
Mono<Result> result =
        Mono.fromFuture(remoteService.startNow());

// When you need to defer future creation, use the supplier overload:
Mono<Result> deferred =
        Mono.fromFuture(() -> remoteService.startNow());
```

Therefore, besides `StepVerifier` assertions, sensitive tests must verify **no DB writes, no events, and no external system requests** when permission is missing. `Mono.defer` defers execution, but it is not a standalone security control: the method must still be invoked through a bean/proxy with `@PreAuthorize` or an equivalent protection policy.

## 8. @PostAuthorize: Checking After Obtaining a Value Cannot "Undo" Side Effects

`@PreAuthorize` is usually the right choice when you must block **before** sensitive logic runs. `@PostAuthorize` serves a different purpose: it may need the **returned value** to evaluate access, e.g. only allowing users to view reports they own.

```java
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

class ReportView {
    private final String id;
    private final String owner;

    ReportView(String id, String owner) {
        this.id = id;
        this.owner = owner;
    }

    public String getId() { return id; }
    public String getOwner() { return owner; }
}

interface ReportLookup {
    Mono<ReportView> find(String id);
}

@Service
class SecuredReportLookup {
    private final ReportLookup lookup;

    SecuredReportLookup(ReportLookup lookup) {
        this.lookup = lookup;
    }

    @PostAuthorize("returnObject.owner == authentication.name")
    public Mono<ReportView> find(String id) {
        return Mono.defer(() -> lookup.find(id));
    }
}
```

Upon subscription, upstream may need to read the report before `@PostAuthorize` knows `owner` to compare with the principal. For non-owners, tests can expect `AccessDeniedException` and **no data emitted to the consumer**; however, **the read query may already have executed**. Hence, do not write `@PostAuthorize` tests asserting the dependency never ran, unless the architecture adds an earlier guard layer.

The following test uses `StepVerifier` (assuming `SecuredReportLookup` is injected and the repository is mocked):

```java
when(lookup.find("R-42"))
        .thenReturn(Mono.just(new ReportView("R-42", "an")));

Mono<ReportView> denied = securedReportLookup.find("R-42")
        .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                        authenticationWith("REPORT_READ")));

StepVerifier.create(denied)
        .expectError(AccessDeniedException.class)
        .verify();

verify(lookup).find("R-42"); // May need to read first before checking owner.
```

Here the `authenticationWith` helper creates a principal named `lan`, while `owner="an"`; the plain `REPORT_READ` authority does not alter the ownership check. For a control test, return a `ReportView` with `owner="lan"` and use `expectNextMatches(...).verifyComplete()`.

**Warning:** Do not use `@PostAuthorize` as the sole barrier for writes, money transfers, or event emissions, because side effects may already have happened before post-check denial. For mutations, apply `@PreAuthorize` and verify ownership/tenant before writing when needed.

## 9. WebTestClient: Testing All the Way to the HTTP Response

Testing the service directly with `StepVerifier` pinpoints method security exceptions. Afterward, include `WebTestClient` integration tests to prove the **Reactive SecurityWebFilterChain** translates authorization failures into appropriate HTTP statuses.

For a WebFlux application, configure URL rules to only require an authenticated user; keep the `REPORT_EXPORT` permission on the service's `@PreAuthorize`. That way a 403 response genuinely originates from **method security**, rather than being blocked earlier by URL rules.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ExportHttpSecurityConfig {
    @Bean
    SecurityWebFilterChain filterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/api/exports/**").authenticated()
                        .anyExchange().permitAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

The controller must **return the publisher** instead of subscribing manually:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/exports")
class ExportController {
    private final ReportExportService exportService;

    ExportController(ReportExportService exportService) {
        this.exportService = exportService;
    }

    @PostMapping("/{id}")
    Mono<ResponseEntity<Void>> export(@PathVariable String id) {
        return exportService.export(id)
                .thenReturn(ResponseEntity.accepted().<Void>build());
    }
}
```

`thenReturn(...)` only emits the response after `exportService.export(...)` completes. If method security denies access, the Publisher signals an error and the HTTP pipeline handles it instead of always returning 202. Never call `subscribe()` inside a controller and return a response immediately: that is fire-and-forget, dropping error signals and detaching side effects from HTTP verification.

### Properly Mocking WebFlux Users and CSRF

`spring-security-test` provides `SecurityMockServerConfigurers.mockUser()` and `csrf()` for WebFlux. Do not use Servlet's `SecurityMockMvcRequestPostProcessors`.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReportExportHttpTest {
    @Autowired
    ApplicationContext context;

    @MockitoBean
    ExportGateway gateway;

    WebTestClient webTestClient;

    @BeforeEach
    void setUp() {
        webTestClient = WebTestClient
                .bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void missingMethodAuthority_returns403_withoutSideEffect() {
        webTestClient
                .mutateWith(mockUser("lan").authorities(
                        new SimpleGrantedAuthority("REPORT_READ")))
                .mutateWith(csrf())
                .post()
                .uri("/api/exports/R-42")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(gateway);
    }

    @Test
    void correctMethodAuthority_returns202_afterCompletion() {
        when(gateway.send("R-42"))
                .thenReturn(Mono.empty());

        webTestClient
                .mutateWith(mockUser("lan").authorities(
                        new SimpleGrantedAuthority("REPORT_EXPORT")))
                .mutateWith(csrf())
                .post()
                .uri("/api/exports/R-42")
                .exchange()
                .expectStatus().isAccepted();

        verify(gateway).send("R-42");
    }

    @Test
    void missingCsrf_isForbidden_beforeMethodExecution() {
        webTestClient
                .mutateWith(mockUser("lan").authorities(
                        new SimpleGrantedAuthority("REPORT_EXPORT")))
                .post()
                .uri("/api/exports/R-42")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(gateway);
    }
}
```

In this example, `csrf()` keeps the POST request eligible to pass the CSRF filter so **@PreAuthorize** is tested. Without CSRF, a 403 could come from CSRF rather than missing `REPORT_EXPORT`. Therefore authorization tests must include a **control case with sufficient permission + passing CSRF**. If a project intentionally disables CSRF for stateless APIs, expectations should reflect the actual SecurityWebFilterChain.

`WebTestClient.exchange()` triggers the HTTP pipeline and receives the response; subsequent assertions reflect the handled outcome's status. If the system runs async side effects outside the returned Publisher, checking HTTP status alone is insufficient to conclude side effects finished; verify final state/dependencies or use proper observability.

## 10. Never Let Tests Finish Before Reactive Signals

A common mistake is manually subscribing without waiting:

```java
@Test
void unreliableTest() {
    Mono<Void> result = withUser(
            exportService.export("R-42"),
            "REPORT_READ");

    result.subscribe(); // Does not properly await completion/error.
    // The test can return before the pipeline signals an error.
}
```

Never call manual `subscribe()` and discard `Disposable` and error handlers in a security test. Replace with:

```java
StepVerifier.create(
        withUser(exportService.export("R-42"), "REPORT_READ"))
        .expectError(AccessDeniedException.class)
        .verify();
```

If a publisher uses an asynchronous scheduler, `StepVerifier.verify()` awaits signals per the script; set suitable timeouts per test policy to avoid infinite hangs. For time-based logic (`delay`, `timeout`), `StepVerifier.withVirtualTime(...)` helps, but you must construct the Publisher **after the virtual scheduler is activated**, typically via a supplier; it does not replace verifying security context and permissions.

For `Flux`, you also need to verify individual item signals and the terminal signal. Example:

```java
StepVerifier.create(reportQuery.findVisibleReports())
        .expectNextMatches(report -> report.isVisibleTo("lan"))
        .expectNextCount(2)
        .verifyComplete();
```

This snippet illustrates a `Flux<Report>` query in an environment with an appropriate Reactor authentication context, assuming exactly **three** items. If `@PreAuthorize` denies access, use `expectError(AccessDeniedException.class).verify()` and confirm no sensitive data is emitted. Also remember **subscription does not equal demand or completion**: a `Flux` may not emit items due to backpressure or may be infinite. Design `thenRequest`, `thenCancel`, or timeouts for those scenarios.

## 11. Multiple Subscriptions, Caching, and Per-User Permissions

A cold Publisher can be subscribed to multiple times, each time with a different Reactor context. If the same Publisher is shared across multiple users, ensure permissions are evaluated within **each user's subscription**; never treat "ran once as admin" as license to reuse results for another user.

```java
Mono<Void> sharedDescription = exportService.export("R-42");

StepVerifier.create(withUser(
                sharedDescription, "REPORT_READ"))
        .expectError(AccessDeniedException.class)
        .verify();

// When creating another subscription with an authorized user:
// stub the gateway appropriately and verifyComplete().
```

Be cautious when using `cache()`, `share()`, or manually memoizing Publishers containing user/tenant-specific data: those operators can replay signals or data across subscribers according to their semantics. If caching sits **after** identity-dependent results are emitted, assess cross-request data-leak risks. Permission checks must bind to each request/tenant and never let cached data bypass required checks.

Do not assume every second subscription necessarily re-invokes the dependency: that depends on cold/hot publishers, caching, and pipeline structure. Verify with `PublisherProbe` or side-effect counters if multi-subscription behavior is an application requirement.

## 12. Recommended Test Matrix

| Scenario | Tool | Meaningful Assertion |
|---|---|---|
| Unauthorized user calls `@PreAuthorize` method | `StepVerifier` + Reactor context | `expectError(AccessDeniedException.class).verify()`; dependency did not run. |
| Authorized user calls `@PreAuthorize` method | `StepVerifier` | `verifyComplete()`; dependency called; business publisher subscribed when needed. |
| Creating Publisher without subscribing | `PublisherProbe`/Mockito | Only observes non-execution; **do not call this a passing authorization test**. |
| `@PostAuthorize` with result not owned by user | `StepVerifier` | Emits no result externally; read dependency may have been called. |
| HTTP POST with wrong authority | `WebTestClient` + `mockUser()` + `csrf()` | 403 with no side effects; HTTP rules must not block at wrong layer. |
| HTTP POST with right authority | `WebTestClient` | Appropriate 202/2xx and business work completed or initiated as promised. |
| HTTP POST missing CSRF | `WebTestClient` | 403 due to CSRF per configured chain; do not misattribute to method security. |
| Method returning non-completing `Flux` | `StepVerifier` with request/cancel/timeout | Confirms actual signals/demand, avoiding test hangs. |

## 13. Mistakes to Avoid

1. **Only `assertNotNull(Mono)`**: Without subscribing, neither allow nor deny is verified.
2. **Omitting StepVerifier's `verify()`**: Test expectations are built but never executed.
3. **Checking `verifyNoInteractions(...)` before subscribing and declaring protection works**: May simply mean no reactive source ran yet.
4. **Using `new Service()` instead of a Spring bean**: Bypasses the `@PreAuthorize` proxy.
5. **Placing synchronous side effects before `Mono.defer`**: Can run immediately on method call without waiting for security checks.
6. **Using ThreadLocal `SecurityContextHolder` to simulate a Reactive user**: Does not guarantee authentication travels through Reactor context.
7. **Testing only the 403 branch**: A deny-all config would also stay green; always include positive tests.
8. **Mistaking `@PostAuthorize` for pre-execution side-effect blocking**: Post-checks can run after data has been read or written.
9. **Mocking the `@PreAuthorize` service itself**: Skips the interceptor under test; mock only downstream dependencies.
10. **Forgetting WebFlux CSRF when sending POSTs**: A CSRF 403 masks a method-authorization 403.
11. **Using Servlet post-processors with `WebTestClient`**: Choose Reactive's `SecurityMockServerConfigurers`.
12. **Calling manual `subscribe()` and ignoring terminal errors**: Tests can finish before real outcomes occur.
13. **Caching publishers with principal-dependent outputs without isolation**: Makes per-subscriber permission verification hard and risks data leaks.

## 14. Completion Checklist

- [ ] `@EnableReactiveMethodSecurity` is enabled in the test context and the `@PreAuthorize` bean is injected from Spring.
- [ ] Side-effecting methods follow reactive lazy semantics, never running sensitive work when building the Publisher.
- [ ] Tests use `StepVerifier.verify()`, `verifyComplete()`, or `expectError(...).verify()`, not merely non-null checks.
- [ ] Reactor context carries the right Authentication/authorities for the **subscription under test**.
- [ ] Missing-permission branch emits `AccessDeniedException` (or subtype) and executes no side effects.
- [ ] Authorized branch completes cleanly and asserts downstream dependency/publisher subscription.
- [ ] For `@PostAuthorize`, non-emission of data is distinguished from upstream potentially having executed.
- [ ] For HTTP, `WebTestClient` binds the proper Spring Security Reactive context; POSTs supply CSRF when testing method authorization.
- [ ] Both positive and negative tests exist, without confusing 401/403 causes or ignoring terminal signals.
- [ ] Cached publishers or ThreadLocals are not used as shortcuts around per-request permission checks.

**Conclusion:** With Reactive Method Security, **creating a `Mono` or `Flux` is not enough to conclude authorization was enforced**. Tests must subscribe, observe completion/error signals, and verify real side effects. `StepVerifier` directly verifies Publishers at the service layer; `WebTestClient` proves outcomes when the pipeline actually runs over HTTP.
