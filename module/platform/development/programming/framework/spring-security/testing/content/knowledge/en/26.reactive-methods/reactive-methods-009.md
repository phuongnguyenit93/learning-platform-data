# Explicitly Setting Identity Context in the Test Pipeline

In Spring WebFlux, a business method typically returns `Mono` or `Flux` and is protected with `@PreAuthorize`, `@PostAuthorize`, or another Reactive method security rule. When testing these publishers directly, the question is not just "was a mock user instantiated?", but also **is that identity actually inside the Reactor Context of the subscription being verified?**

Unlike thinking grounded in `ThreadLocal`, Reactive SecurityContext must follow an asynchronous pipeline, even across scheduler switches or multiple subscribers. A test that builds a valid `Authentication` without attaching it to the **subscription** can be denied unexpectedly; conversely, using global state can cause Alice's and Bob's tests to interfere with one another.

This lesson belongs to the **Reactive Methods** chapter of the **SPRING_SECURITY_TESTING** module. The module's goal is verifying authentication, authorization, and HTTP protection on Servlet and Reactive stacks with `spring-security-test`, MockMvc, WebTestClient, `@WithMockUser`, SecurityContext, simulated JWT/OAuth2/OIDC, and both allowed and denied cases. This lesson focuses on **explicitly setting identity with `ReactiveSecurityContextHolder.withAuthentication(...)` or `withSecurityContext(...)`, combined with `contextWrite(...)` and `StepVerifier`** to test method security at the exact subscription boundary.

## 1. Why Is Reactive SecurityContext Different from Servlet SecurityContext?

In Servlet applications, synchronous code typically reads `SecurityContextHolder.getContext().getAuthentication()` from the context bound to the request-handling thread. In WebFlux, a single request can pass through many operators and schedulers; holding identity solely in `ThreadLocal` is not a guaranteed model across a Reactive chain.

Spring Security uses `ReactiveSecurityContextHolder` to read a `SecurityContext` from the **Reactor Context** attached to the subscriber. When a publisher is subscribed to, context flows from the subscriber toward **upstream** operators. As a result, business logic and authorization checks see the authentication corresponding to that request/subscription.

```mermaid
flowchart TD
    A[Mono or Flux wrapping business call] --> B[contextWrite with Alice's Authentication]
    B --> C[StepVerifier subscribes]
    C --> D[Subscription's Reactor Context]
    D --> E[ReactiveSecurityContextHolder]
    E --> F[Reactive Method Security checks authorities]
    F --> G{Is Alice authorized?}
    G -->|Yes| H[Allow business publisher to run]
    G -->|No| I[Emit onError: AccessDeniedException]
```

The diagram illustrates the logical flow. Under Reactor mechanics, `contextWrite` creates/updates context for **upstream** operators at subscription time; it does not "write a global variable for all threads".

| Concept | Purpose | What to Avoid |
| --- | --- | --- |
| `Authentication` | Identity, authenticated status, and `GrantedAuthority` | Granting overly broad permissions across all tests |
| `SecurityContext` | Wraps `Authentication` | Treating a shared context as safe for Alice/Bob |
| `ReactiveSecurityContextHolder` | Reads/sets security context for pipelines | Using ThreadLocal `SecurityContextHolder` instead of Reactor Context |
| `contextWrite(...)` | Attaches Context to a subscription | Forgetting to attach it to the publisher actually subscribed to |
| `StepVerifier` | Subscribes and verifies `onNext`, `onComplete`, `onError` | Merely creating a `Mono` without subscribing |
| `@PreAuthorize` | Enforces permissions before running the business publisher | Calling the wrong bean or bypassing the Spring AOP proxy |

**Key principle:** directly testing a Reactive method involves no HTTP request, so there is no HTTP `401` or `403` status. At the service level, you verify an **`onError`** signal carrying a security exception; verifying HTTP status codes requires additional tests through `WebTestClient` and security web filters.

## 2. Preparing the Environment and Dependencies

Examples use Java 17+, Spring Security 6.x, Reactor, JUnit 5, and Mockito. In a Spring Boot application, the commonly required dependencies are:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
}
```

`reactor-test` provides `StepVerifier`. For the sample tests below, only a Spring Test context is needed, without starting an HTTP server or mocking an OAuth2/JWT decoder.

Examples use `@MockitoBean` from Spring Framework 6.2+ (compatible with Spring Boot 3.4+). On older Boot versions, use the mock bean annotation compatible with your project's version. Do not mix snippets from multiple Spring Security versions without checking the actual APIs.

## 3. A Reactive Service with Protected Methods

Suppose the application has two report operations: reading requires `SCOPE_reports.read`, and publishing requires `SCOPE_reports.write`. We intentionally place a collaborator at the business execution boundary to observe whether logic runs when permission is denied.

```java
import reactor.core.publisher.Mono;

public interface ReportGateway {
    Mono<String> fetch(String reportId);
    Mono<Void> publish(String reportId);
}
```

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReportService {
    private final ReportGateway gateway;

    public ReportService(ReportGateway gateway) {
        this.gateway = gateway;
    }

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Mono<String> read(String reportId) {
        return Mono.defer(() -> gateway.fetch(reportId));
    }

    @PreAuthorize("hasAuthority('SCOPE_reports.write')")
    public Mono<Void> publish(String reportId) {
        return Mono.defer(() -> gateway.publish(reportId));
    }
}
```

In this example:

1. `@PreAuthorize` is handled by **Spring Method Security**, not by `if` statements inside the service.
2. `ReportService` must be called through a **Spring-managed bean/proxy**; calling `new ReportService(gateway)` directly bypasses the security interceptor.
3. Both methods return `Mono`, matching Reactive method security.
4. `Mono.defer(...)` ensures `gateway.fetch` or `gateway.publish` runs when the publisher is **subscribed to**, making the "denied calls do not invoke business logic" test meaningful. If write logic runs immediately when building the `Mono`, the method could produce side effects before the security interceptor checks at subscription time; that design must be fixed.

**Warning:** `Mono.defer` does not replace security. Security enforcement still comes from `@PreAuthorize` on a proxied bean and `@EnableReactiveMethodSecurity`; `defer` only ensures business work does not execute eagerly during chain assembly.

## 4. Enabling Reactive Method Security in the Spring Test Context

Instead of booting the entire application, we can construct a minimal context specifically to test the method-security proxy:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableReactiveMethodSecurity
class ReactiveMethodsTestConfig {
}
```

`@EnableReactiveMethodSecurity` registers interceptors used to evaluate annotations like `@PreAuthorize` in Reactive chains. When testing, you need both this config class **and** the Spring-created `ReportService` bean.

A typical test context can use `@SpringJUnitConfig`:

```java
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = {
    ReactiveMethodsTestConfig.class,
    ReportService.class
})
class ReportServiceSecurityTest {
    // @Autowired ReportService must be a Spring-managed bean.
}
```

If the project already uses `@SpringBootTest` and enables Reactive method security in application configuration, there is no need to redeclare a separate test config. However, when writing a **pure unit test** calling `new ReportService(...)`, never interpret its results as proof that `@PreAuthorize` executed.

## 5. Creating Explicit Authentication per Principal

When the goal is testing permissions rather than HTTP login, you can create `Authentication` directly and specify exact authorities:

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

static Authentication authenticated(String username, String... authorities) {
    List<GrantedAuthority> granted = Arrays.stream(authorities)
        .map(value -> (GrantedAuthority)
            new SimpleGrantedAuthority(value))
        .toList();

    return UsernamePasswordAuthenticationToken.authenticated(
        username, "unused-test-credential", granted);
}
```

Examples:

```java
Authentication alice = authenticated(
    "alice", "SCOPE_reports.read");
Authentication bob = authenticated(
    "bob", "SCOPE_reports.write");
Authentication charlie = authenticated(
    "charlie"); // Authenticated, but has no authorities.
```

Each of these authentications has `isAuthenticated() == true`. That does **not** mean all of them can read or publish reports: `@PreAuthorize` still checks the `GrantedAuthority` required by each method.

This is a direct fixture for **method security**, not verification of JWT signatures, OAuth2/OIDC login flows, or mapping claims to authorities. To verify those mechanisms, write dedicated tests running through the corresponding filters/decoders or converters.

## 6. Core Method: `contextWrite(withAuthentication(...))`

`ReactiveSecurityContextHolder.withAuthentication(authentication)` creates a Reactor `Context` holding the matching security context. Attach the context directly to the publisher you want to test:

```java
import static org.springframework.security.core.context
    .ReactiveSecurityContextHolder.withAuthentication;

Mono<String> result = reportService.read("report-01")
    .contextWrite(withAuthentication(
        authenticated("alice", "SCOPE_reports.read")));

StepVerifier.create(result)
    .expectNext("report data")
    .verifyComplete();
```

The snippet assumes `ReportGateway.fetch("report-01")` is stubbed to return `Mono.just("report data")`. When `StepVerifier` subscribes, Reactor passes the Context to the method-security interceptor and upstream business call.

Do not write:

```java
// WRONG: calling withAuthentication(...) without attaching Context to the pipeline.
withAuthentication(authenticated("alice", "SCOPE_reports.read"));
StepVerifier.create(reportService.read("report-01"))
    .expectNext("report data")
    .verifyComplete();
```

`withAuthentication(...)` **returns a Context**; it does not activate a "global login session". Without passing that Context into `contextWrite`, there is no way for a new subscription to see Alice.

## 7. Complete StepVerifier Test Suite: Allowed and Denied

Below is a complete test class matching the configuration and service from the previous sections. It uses Mockito to observe the business collaborator while verifying Reactive signals when authorities are missing.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import java.util.Arrays;
import java.util.List;

import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(classes = {
    ReactiveMethodsTestConfig.class,
    ReportService.class
})
class ReportServiceSecurityTest {

    @Autowired
    ReportService reportService;

    @MockitoBean
    ReportGateway gateway;

    private static Authentication auth(
            String username, String... authorities) {
        List<GrantedAuthority> grants = Arrays.stream(authorities)
            .map(value -> (GrantedAuthority)
                new SimpleGrantedAuthority(value))
            .toList();
        return UsernamePasswordAuthenticationToken.authenticated(
            username, "not-used", grants);
    }

    @Test
    void readerCanFetchReport() {
        when(gateway.fetch("r-01"))
            .thenReturn(Mono.just("report:01"));

        Mono<String> result = reportService.read("r-01")
            .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
                auth("alice", "SCOPE_reports.read")));

        StepVerifier.create(result)
            .expectNext("report:01")
            .verifyComplete();

        verify(gateway, times(1)).fetch("r-01");
    }

    @Test
    void writerCannotFetchWithoutReadAuthority() {
        Mono<String> result = reportService.read("r-02")
            .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
                auth("bob", "SCOPE_reports.write")));

        StepVerifier.create(result)
            .expectError(AccessDeniedException.class)
            .verify();

        verifyNoInteractions(gateway);
    }

    @Test
    void userWithoutAnyAuthorityCannotFetch() {
        Mono<String> result = reportService.read("r-03")
            .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
                auth("charlie")));

        StepVerifier.create(result)
            .expectError(AccessDeniedException.class)
            .verify();

        verifyNoInteractions(gateway);
    }

    @Test
    void writerCanPublishReport() {
        when(gateway.publish("r-04")).thenReturn(Mono.empty());

        Mono<Void> result = reportService.publish("r-04")
            .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
                auth("bob", "SCOPE_reports.write")));

        StepVerifier.create(result)
            .verifyComplete();

        verify(gateway, times(1)).publish("r-04");
    }

    @Test
    void readerCannotPublishReport() {
        Mono<Void> result = reportService.publish("r-05")
            .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
                auth("alice", "SCOPE_reports.read")));

        StepVerifier.create(result)
            .expectError(AccessDeniedException.class)
            .verify();

        verifyNoInteractions(gateway);
    }
}
```

Each `@Test` method needs clean mocks, such as how Spring Test manages `@MockitoBean` with its default reset mechanism. If a test setup does not reset mocks between methods, clear interaction history explicitly before calling `verifyNoInteractions`.

Read outcomes across two layers:

1. `StepVerifier` verifies the **publisher** is subscribed to and emits values, completes, or errors with the expected exception type.
2. `verify(gateway)` or `verifyNoInteractions(gateway)` verifies whether **business behavior** actually executed or was blocked, rather than looking only at Reactive signals on the surface.

In this example, `ReportGateway` is invoked **inside `Mono.defer`**. That ensures an unauthorized call does not accidentally invoke the collaborator during chain construction.

## 8. No SecurityContext: Testing Unauthenticated Cases Separately

If a test neither attaches Context nor uses `@WithMockUser`, a method requiring an authority has no matching authentication. Depending on the interceptor/Spring Security version, the absence of authentication can surface as `AuthenticationCredentialsNotFoundException` (an `AuthenticationException`) or an access-denied exception.

Tests can assert the **security error family**, instead of hardcoding an HTTP status that does not exist inside the service:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void noSecurityContextCannotReadReport() {
    StepVerifier.create(reportService.read("r-06"))
        .expectErrorSatisfies(error ->
            assertTrue(
                error instanceof AuthenticationException
                || error instanceof AccessDeniedException,
                "Expected a Spring Security authentication/authorization error"
            ))
        .verify();

    verifyNoInteractions(gateway);
}
```

The goal is asserting **there is no valid identity** and **no business logic was invoked**, rather than equating a specific exception to HTTP `401`. To verify HTTP status codes, test the WebFlux HTTP layer separately since `ExceptionTranslationWebFilter`/entry points govern how exceptions map to responses.

If running tests in a class annotated with class-level `@WithMockUser`, a "no context" test is no longer genuinely anonymous. Do not place a global mock-principal annotation on the test class and still assume `StepVerifier.create(service.read(...))` runs unauthenticated by default.

## 9. One Publisher, Two Subscriptions: Alice Never Turns into Bob

A Publisher can be subscribed to multiple times; each subscription must receive **its own context**. This is a major advantage of setting security context with `contextWrite` rather than mutating static variables or `ThreadLocal`.

```java
@Test
void samePublisherCanBeSubscribedWithDifferentIdentities() {
    when(gateway.fetch("r-07"))
        .thenReturn(Mono.just("report:07"));

    // defer invokes the proxy afresh each time a subscription starts.
    Mono<String> source = Mono.defer(
        () -> reportService.read("r-07"));

    Mono<String> asAlice = source.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(
            auth("alice", "SCOPE_reports.read")));

    Mono<String> asBob = source.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(
            auth("bob", "SCOPE_reports.write")));

    StepVerifier.create(asAlice)
        .expectNext("report:07")
        .verifyComplete();

    StepVerifier.create(asBob)
        .expectError(AccessDeniedException.class)
        .verify();

    StepVerifier.create(asAlice)
        .expectNext("report:07")
        .verifyComplete();

    // Only the two valid subscriptions execute business logic.
    verify(gateway, times(2)).fetch("r-07");
}
```

The expected result is **Alice allowed twice, Bob denied once**, regardless of subscription order. There is no "set Alice globally, clear Alice, then set Bob"; each identity is bound to its specific pipeline.

Do not use `source.cache()` or `share()` unconditionally on identity-dependent publishers. Caching can reuse results computed for a different subscriber; if data is user-bound, caches must have explicit cache keys and security boundaries. That is a separate Reactive data-sharing concern not solved by `contextWrite` alone.

## 10. Placing Context in the Right Spot in a `flatMap` Chain

A common issue occurs when logic runs **inside** `flatMap`, yet context is attached to a publisher that does not enclose that step. Valid example:

```java
when(gateway.fetch("r-08"))
    .thenReturn(Mono.just("report:08"));

Mono<String> pipeline = Mono.just("r-08")
    .flatMap(reportService::read)
    .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
        auth("alice", "SCOPE_reports.read")));

StepVerifier.create(pipeline)
    .expectNext("report:08")
    .verifyComplete();
```

`contextWrite` placed at the end of the pipeline in this style supplies Context to upstream operators, including `flatMap` and the inner publisher subscribed inside it.

Easily misunderstood case:

```java
Mono<String> pipeline = Mono.just("r-08")
    .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
        auth("alice", "SCOPE_reports.read")))
    .flatMap(reportService::read);
```

Written this way, `contextWrite` only modifies Context for operators **upstream of itself**; `flatMap` downstream does not automatically receive the same update when starting its inner publisher. When invoking method security inside `flatMap`, place Context in a scope enclosing that `flatMap` call.

Always check the **final publisher that `StepVerifier` subscribes to**. Code containing `contextWrite` is not guaranteed to be right if placed on the wrong branch or disconnected from the pipeline under test.

## 11. Using `withSecurityContext` When You Need a Prepared SecurityContext

Beyond `withAuthentication`, the API offers `ReactiveSecurityContextHolder.withSecurityContext(Mono<SecurityContext>)`. This fits tests needing to supply an explicit `SecurityContext` object, e.g. to reuse an existing fixture.

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextImpl;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Authentication alice =
    auth("alice", "SCOPE_reports.read");

SecurityContext securityContext = new SecurityContextImpl(alice);

Mono<String> result = reportService.read("r-09")
    .contextWrite(ReactiveSecurityContextHolder.withSecurityContext(
        Mono.just(securityContext)));
```

In this snippet you must stub `gateway.fetch("r-09")` and subscribe with `StepVerifier` as in Section 7 to verify output. When only an `Authentication` is needed, `withAuthentication` is typically more concise.

Never share a single **mutable** `SecurityContextImpl` across parallel tests and call `setAuthentication` while publishers are running. It is better to treat contexts as immutable in practice or create a fresh one per subscription/test.

## 12. Observing the Principal Inside Reactor Context

To directly inspect the identity entering a pipeline, you can build a Reactive helper reading the context:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication())
        .map(Authentication::getName);
}
```

And test it:

```java
@Test
void contextContainsExactlyTheSubscriberIdentity() {
    StepVerifier.create(currentUsername()
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    auth("alice", "SCOPE_reports.read"))))
        .expectNext("alice")
        .verifyComplete();

    StepVerifier.create(currentUsername()
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    auth("bob", "SCOPE_reports.write"))))
        .expectNext("bob")
        .verifyComplete();

    // No context attached: no principal to emit.
    StepVerifier.create(currentUsername())
        .verifyComplete();
}
```

Calling `ReactiveSecurityContextHolder.getContext()` without a context completes empty. This helps verify **identity propagation** independently of `@PreAuthorize`; however, it does not replace method security tests, because a helper reading the principal proves nothing about whether the interceptor ran.

If tests use `publishOn` or `subscribeOn`, Reactor Context still propagates along the Reactor pipeline per library rules. Conversely, calling `subscribe()` manually inside a service and detaching from the chain breaks completion, error, and context tracking; never do this as a way "to run background work".

## 13. Comparing Explicit Identity Setup with `@WithMockUser`

`spring-security-test` supports `@WithMockUser` in certain Reactor test scenarios when the matching TestExecutionListener is enabled. This is a concise way to apply **one fixed user** for an entire test method:

```java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "reader", authorities = "SCOPE_reports.read")
void annotatedReaderCanRead() {
    when(gateway.fetch("r-10"))
        .thenReturn(Mono.just("report:10"));

    StepVerifier.create(reportService.read("r-10"))
        .expectNext("report:10")
        .verifyComplete();
}
```

However, if you need **two identities in the same test**, or want to guarantee context sits precisely on a Reactor branch, use `withAuthentication(...)` and `contextWrite(...)`. This also makes the source of access permissions clearer in the test.

| Goal | Suitable Tool |
| --- | --- |
| One fixed identity for the whole test method | `@WithMockUser` |
| Multiple principals/authorities within one test | `withAuthentication(...)` + `contextWrite(...)` |
| Directly observing `Mono`/`Flux` signals and errors | `StepVerifier` |
| Testing HTTP 401/403 with WebFlux | `WebTestClient` and security web filters |
| Simulating Reactive OAuth2/OIDC login over HTTP | `mockOAuth2Login()`, `mockOidcLogin()` |
| Simulating a Reactive Resource Server JWT | `mockJwt()` |
| Verifying real token signatures and expiration | Real `ReactiveJwtDecoder` and tokens signed with test keys |

`@WithMockUser` does not create an OAuth2User, OidcUser, or Jwt. Likewise, `contextWrite(withAuthentication(...))` does not perform any HTTP authentication mechanism; it solely provides the constructed authentication to the pipeline under test.

## 14. Connection to WebTestClient: Service Exceptions Differ from HTTP Statuses

When testing `ReportService.read(...)` directly with `StepVerifier`, missing permission typically throws `AccessDeniedException`. When the same publisher is called via a controller and `SecurityWebFilterChain`, Spring Security maps the outcome to an HTTP status via the entry point and access-denied handler.

Example WebFlux controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReportController {
    private final ReportService reportService;

    ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/api/reports/{id}")
    Mono<String> read(@PathVariable String id) {
        return reportService.read(id);
    }
}
```

With a `SecurityWebFilterChain` requiring `authenticated()` and using an HTTP Basic challenge, requests can be tested using `WebTestClient`:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

WebTestClient alice = baseClient.mutateWith(
    mockUser("alice").authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")));

WebTestClient bob = baseClient.mutateWith(
    mockUser("bob").authorities(
        new SimpleGrantedAuthority("SCOPE_reports.write")));

// These clients simulate identities on the mock WebFlux context.
alice.get().uri("/api/reports/r-11")
    .exchange()
    .expectStatus().isOk();

bob.get().uri("/api/reports/r-11")
    .exchange()
    .expectStatus().isForbidden();

baseClient.get().uri("/api/reports/r-11")
    .exchange()
    .expectStatus().isUnauthorized();
```

In the snippet above, `baseClient` must be bound to an application context containing `ReportController`, `ReportService`, `SecurityWebFilterChain`, `@EnableReactiveMethodSecurity`, and `springSecurity()` applied. Successful tests also need a stub or implementation of `ReportGateway.fetch("r-11")` returning appropriate data. This is an **example linking both test levels**, not a standalone snippet that runs without context setup.

Verification scope diagram:

```text
StepVerifier + contextWrite(Authentication)
    -> method-security proxy -> ReportService -> ReportGateway
    -> verifies onNext/onError and interactions

WebTestClient + mockUser / mockJwt / mockOAuth2Login
    -> SecurityWebFilterChain -> Controller -> method-security proxy
    -> verifies HTTP 200/401/403 and response body
```

A test that only sends `mockUser()` to a controller while forgetting to enable `@EnableReactiveMethodSecurity` can still pass the web filter's `authenticated()`, while `@PreAuthorize` on the service **goes untested**. Hence direct method security tests and HTTP tests complement each other.

## 15. Common Pitfalls When Testing Reactive Context

| Symptom | Possible Cause | How to Check or Fix |
| --- | --- | --- |
| Test sees no principal despite creating `Authentication` | `withAuthentication` not attached via `contextWrite` | Attach to the final publisher subscribed to |
| Alice and Bob tests mix permissions | Mutable global/context variable, cached publisher, or reused mock data | Create separate authentication/context per subscription |
| `@PreAuthorize` has no effect | Service instantiated with `new`, self-invocation, or missing `@EnableReactiveMethodSecurity` | Inject Spring-managed bean, check proxy |
| Assertion runs too early | Didn't subscribe or verified before `StepVerifier` finished | Place `verify(...)` after `verifyComplete()` / `verify()` |
| Collaborator called despite missing permission | Eager logic when building `Mono`, internal `subscribe()`, or proxy bypass | Use `Mono.defer`, return Publisher to caller, verify call path |
| Unauthorized test receives unexpected error type | Missing authentication follows a different path than missing authority | Separate anonymous tests from authenticated-without-permission tests |
| `StepVerifier` test expects HTTP `403` | Confusing service publisher with HTTP layer | Assert `AccessDeniedException`; use WebTestClient for HTTP |
| `SecurityContextHolder.getContext()` returns empty in reactive service | Relying on ThreadLocal outside Reactor semantics | Use `ReactiveSecurityContextHolder.getContext()` |
| Tests pass sequentially but fail concurrently | Shared mocks or mutable contexts, shared DB/cache | Isolate fixtures, subscriptions, and business resources |
| Used `mockJwt()` and concluded real JWT validation works | Mock security context skips signature checks | Write tests with bearer + real `ReactiveJwtDecoder` if required |

### Note on `contextWrite` and Subscription Order

Creating a publisher does not mean it has run; `StepVerifier.create(...)` builds the verifier, while `verify()`/`verifyComplete()` actually subscribes and awaits signals. If an application uses hot publishers, shared data sources, or external side effects, select more appropriate testing techniques; never blindly assume every publisher is cold.

### Note on Method Security with `Flux`

Security rules can also apply to methods returning `Flux<T>`. In those cases `StepVerifier` needs to check multiple items or `expectNextCount`. Crucially, verify unauthorized callers **receive no sensitive data whatsoever** before `onError`; avoid checking only a terminal error if items leaked earlier.

Example:

```java
StepVerifier.create(
        reportService.streamReports()
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    auth("viewer"))))
    .expectError(AccessDeniedException.class)
    .verify();
```

This snippet is illustrative: you must define `streamReports(): Flux<...>` with `@PreAuthorize` and a matching collaborator yourself. When actually running, verify no `onNext` signal appears prior to the error (as `expectError` immediately after subscription enforces).

## 16. Practice Exercise and Completion Criteria

Extend the example with `ReportService.delete(String id)` returning `Mono<Void>` and requiring `SCOPE_reports.delete`. Write at least the following cases:

1. Create Alice's `Authentication` with `SCOPE_reports.delete`; attach to the publisher using `contextWrite(withAuthentication(...))`; run `StepVerifier.verifyComplete()` and verify `ReportGateway.delete(...)` is called once.
2. Create Bob with only `SCOPE_reports.read`; subscribe to `delete` with Bob's Context; verify `AccessDeniedException` and zero write interactions.
3. Supply no security context; confirm the publisher terminates with an appropriate authentication/authorization error and the collaborator is never invoked.
4. Use a single `Mono.defer(() -> reportService.delete(...))` source with two distinct contexts; run Bob → Alice → Bob; confirm ordering causes no permission leakage.
5. Write `currentUsername()` with `ReactiveSecurityContextHolder.getContext()` and verify Alice/Bob return their own names when subscribed separately.
6. Create a `DELETE /api/reports/{id}` WebFlux controller and verify HTTP statuses (typically `401` for anonymous, `403` for missing authority, success per contract when authorized). Note CSRF for DELETE requests: supply a valid CSRF token in tests if web security enables CSRF so `403` genuinely reflects method security.
7. Temporarily omit `@EnableReactiveMethodSecurity` in a temporary test configuration. The missing-permission case must **stop failing as expected**; this is how you detect tests accidentally bypassing the AOP security proxy. Restore the configuration afterward.

**Passing criteria:** distinguish Reactor Context from `ThreadLocal`, explicitly supply `Authentication` in subscriptions via `contextWrite`, test `@PreAuthorize` through a proxied Spring bean, understand the difference between `onError` and HTTP `401/403`, and prove via allowed/denied cases that business logic does not run when unauthorized.

### References

- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `@EnableReactiveMethodSecurity`, `@PreAuthorize`, and Reactor Context.
- [Spring Security — ReactiveSecurityContextHolder API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/context/ReactiveSecurityContextHolder.html): `getContext()`, `withAuthentication(...)`, `withSecurityContext(...)`.
- [Spring Security — Testing Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/test/method.html): `StepVerifier` and security contexts in tests.
- [Reactor — Context Reference](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): per-subscription context rules, `contextWrite`, and context propagation direction.
