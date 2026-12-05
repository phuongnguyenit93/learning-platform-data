# `StepVerifier` for Allowed Results and Denied Errors in Reactive Methods

In the **Reactive Methods** chapter of the **SPRING_SECURITY_TESTING** module, learners need to prove that a method returning `Mono` or `Flux` genuinely enforces Spring Security policies: an **authorized** principal receives valid data; an **unauthorized** principal encounters an access denied error; and protected business code produces no side effects when an invocation is not permitted. The right tool at the publisher layer is **`StepVerifier`** from `reactor-test`.

The **SPRING_SECURITY_TESTING** module verifies authentication, authorization, and HTTP protection on both Servlet with `MockMvc` and Reactive with `WebTestClient`, using `spring-security-test`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC identities. This lesson specifically focuses on **WebFlux/Reactor method security**: `@EnableReactiveMethodSecurity`, `@PreAuthorize`, `ReactiveSecurityContextHolder`, and asserting `onNext`, `onComplete`, and `onError` signals from `Mono`/`Flux`. The final part connects method-layer outcomes to the HTTP 401/403/200 responses observed by `WebTestClient`.

## 1. What Does `StepVerifier` Prove?

In Reactor, `Mono<T>` represents a publisher emitting at most one value before completing, while `Flux<T>` can emit multiple values. Methods returning publishers usually **do not execute fully** until subscribed. Therefore, merely calling the method or checking the returned object is insufficient to verify security:

```java
Mono<String> publisher = reportService.readReport("r-101");

// The line above only creates or obtains the publisher.
// Without subscribing, there is no evidence of the pipeline's result or error.
```

`StepVerifier` actively subscribes, inspects each signal, and confirms the publisher terminates as expected:

| Goal | `StepVerifier` Assertion | Meaning |
| --- | --- | --- |
| Return exact allowed data | `.expectNext("report:r-101").verifyComplete()` | Receives expected data, followed by `onComplete` |
| Return ordered dataset | `.expectNext("a", "b").verifyComplete()` | `Flux` emits exact two items then completes |
| Denied by method security | `.expectError(AccessDeniedException.class).verify()` | Publisher terminates with access denied error |
| Need to inspect exception details | `.expectErrorSatisfies(error -> ...).verify()` | Inspects error type, extra details, or cause |
| Emit no data before denial | `.expectErrorMatches(predicate).verify()` | Error occurs before any unexpected `onNext` |

A plain `verifyComplete()` allows an empty publisher to succeed. When business logic **must return data**, use `expectNext(...)` or `assertNext(...)` before `verifyComplete()` to avoid tests passing when a service accidentally returns `Mono.empty()`.

### How Does Spring Security Put Denial into the Publisher?

With reactive method security, Spring AOP applies an interceptor around methods annotated with `@PreAuthorize` or equivalent security annotations. The interceptor reads `Authentication` from the reactive security context, decides whether to allow method execution, and returns the result as a publisher. When denied, the subscriber receives an error signal, typically `AccessDeniedException` or a subtype for an authenticated principal lacking permission. Never check for a synchronous exception **without subscribing** and conclude method security ran.

```mermaid
flowchart TD
    T[StepVerifier subscribes] --> C[Reactor Context contains Authentication]
    C --> P[Proxy + reactive method security interceptor]
    P --> A{Authorized per @PreAuthorize?}
    A -- Yes --> M[Execute business Mono / Flux]
    M --> V[onNext and onComplete]
    A -- No --> E[onError: AccessDeniedException]
```

**Distinguishing test layers:** `StepVerifier` directly on a service tests the **publisher and method security**, without producing an HTTP response. `AccessDeniedException` in a service **is not an HTTP 403 status**; HTTP 403 only appears when invoked through WebFlux security/filters and the application's exception handling. Conversely, unauthenticated HTTP requests are typically turned into 401 (with HTTP Basic/Bearer) or a redirect by the entry point depending on the active login mechanism.

## 2. Configuring Method Security for a Reactive Service

Examples use Spring Security 6, Spring Boot 3, Java 17+, and Project Reactor. Dedicated method security configuration for reactive beans:

```java
@Configuration(proxyBeanMethods = false)
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {
}
```

`@EnableReactiveMethodSecurity` is the key to activating the interceptor for `@PreAuthorize`. Tests must also register **the service as a Spring bean** so calls pass through the proxy. The snippet below illustrates a service with two distinct permissions:

```java
@Service
class ReportService {

    private final AtomicInteger executed = new AtomicInteger();

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Mono<String> readReport(String reportId) {
        return Mono.defer(() -> {
            executed.incrementAndGet();
            return Mono.just("report:" + reportId);
        });
    }

    @PreAuthorize("hasRole('AUDITOR')")
    public Flux<String> auditEvents() {
        return Flux.just("audit-open", "audit-close");
    }

    public int executionCount() {
        return executed.get();
    }
}
```

`hasAuthority('SCOPE_reports.read')` requires an authority **exactly** named `SCOPE_reports.read`. `hasRole('AUDITOR')` by default requires the `ROLE_AUDITOR` authority. Do not confuse `roles("AUDITOR")` with an unprefixed `AUDITOR` authority.

`Mono.defer(...)` in `readReport` ensures the business operation (here incrementing a counter and emitting data) happens upon subscription. The counter is only a **test observation fixture**, helping prove that denied calls do not execute side-effect-producing logic. In real applications, side effects might include database writes, API calls, event emissions, or state changes.

Service calls must pass through a **Spring proxy**. Instantiating `new ReportService()` directly does not apply `@PreAuthorize`; calling a protected method from another method **on the same object** can suffer from *self-invocation*, bypassing the proxy. Therefore, when verifying the real interceptor, obtain the bean from the Spring context and avoid testing only on test-instantiated objects.

## 3. Building a Mock `Authentication` for the Reactor Context

For service-layer unit/integration tests, a clean way to specify identity per subscription is creating a mock `Authentication` and putting it into `ReactiveSecurityContextHolder`:

```java
private Authentication userWithAuthorities(
        String username, String... authorityNames) {
    List<GrantedAuthority> authorities = Arrays.stream(authorityNames)
        .map(SimpleGrantedAuthority::new)
        .map(authority -> (GrantedAuthority) authority)
        .toList();

    return new UsernamePasswordAuthenticationToken(
        username, "fixture-credentials", authorities);
}

private <T> Mono<T> runAs(Mono<T> publisher, Authentication user) {
    return publisher.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(user));
}

private <T> Flux<T> runAs(Flux<T> publisher, Authentication user) {
    return publisher.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(user));
}
```

The `UsernamePasswordAuthenticationToken` constructor accepting authorities creates an authenticated token within the test suite. This is strictly an internal fixture; **it does not prove real username/password verification**. `ReactiveSecurityContextHolder.withAuthentication(...)` creates a Reactor `Context` holding the corresponding security context. When the subscriber runs, method security reads that identity to enforce rules.

Key imports include `org.springframework.security.core.Authentication`, `GrantedAuthority`, `SimpleGrantedAuthority`, `UsernamePasswordAuthenticationToken`, `org.springframework.security.core.context.ReactiveSecurityContextHolder`, `reactor.core.publisher.Mono`, `Flux`, and `java.util.Arrays`, `List`.

Do not read `SecurityContextHolder.getContext()` on the JUnit thread and assume it follows the Reactor flow. **Reactive security context relies on the Reactor Context**, not on a `ThreadLocal` bound to the publisher-creating thread. Attaching context directly to the publisher before `StepVerifier` subscribes keeps tests deterministic without needing deployment users/sessions/tokens.

## 4. Testing Allowed `Mono`: Correct Data and Completion

The test class needs to load the method security configuration alongside the service as Spring beans:

```java
@SpringJUnitConfig(classes = {
    ReactiveMethodSecurityConfig.class,
    ReportService.class
})
class ReportServiceSecurityTest {

    @Autowired
    ReportService reportService;

    @Test
    void readerWithScopeCanReadReport() {
        Authentication reader = new UsernamePasswordAuthenticationToken(
            "fixture-reader", "N/A",
            List.of(new SimpleGrantedAuthority("SCOPE_reports.read")));

        Mono<String> result = reportService.readReport("r-101")
            .contextWrite(ReactiveSecurityContextHolder.withAuthentication(reader));

        StepVerifier.create(result)
            .expectNext("report:r-101")
            .verifyComplete();
    }
}
```

`@SpringJUnitConfig` comes from Spring Test; `StepVerifier` comes from `reactor.test.StepVerifier`; and JUnit 5 uses `@Test`. The example uses the proper `@EnableReactiveMethodSecurity` configuration, a service bean with `@PreAuthorize`, and a principal with the matching authority. Do not use `@WebFluxTest` or start an HTTP server for this test since the target is the **method layer**.

A solid positive test should verify both the value and completion signal: if the service emits different data, completes empty, throws an error, or hangs, the test must fail. Do not use only `expectNextCount(1)` when you need to prove exact data values, especially for security-sensitive info tied to a subject/tenant.

## 5. Testing Denied `Mono`: Missing Authority and No Business Execution

Using the same service, change only the user's authorities. The principal is still marked authenticated but lacks `SCOPE_reports.read`:

```java
@Test
void authenticatedUserWithoutScopeIsDenied() {
    Authentication reader = new UsernamePasswordAuthenticationToken(
        "fixture-reader", "N/A",
        List.of(new SimpleGrantedAuthority("SCOPE_profile.read")));

    int before = reportService.executionCount();

    Mono<String> result = reportService.readReport("r-101")
        .contextWrite(ReactiveSecurityContextHolder.withAuthentication(reader));

    StepVerifier.create(result)
        .expectError(AccessDeniedException.class)
        .verify();

    assertEquals(before, reportService.executionCount());
}
```

`AccessDeniedException` is `org.springframework.security.access.AccessDeniedException`. In newer Spring Security versions, the concrete exception may be a subtype like `AuthorizationDeniedException`; `expectError(AccessDeniedException.class)` checks the same access-error family. Verifying the counter did not increment proves the side-effect-producing `Mono.defer` block was **not subscribed** after being blocked by method security policy.

If you want to inspect details while still accepting valid subtypes, write:

```java
StepVerifier.create(result)
    .expectErrorSatisfies(error -> {
        assertInstanceOf(AccessDeniedException.class, error);
        assertNotNull(error.getMessage());
    })
    .verify();
```

Do not assert the entire exception message as a fixed string unless the application defines that contract itself; error messages can vary by Spring Security version and locale. More importantly, **no `onNext` occurs before the denial signal** and no side effects happen.

### Cases Without Authentication

For a publisher given no reactive security context, method security must deny calls when rules require permissions. However, the **exact exception type** at the service layer may differ from an authenticated-but-unauthorized principal, such as `AuthenticationCredentialsNotFoundException` or an access denial error depending on version/configuration. Assert according to your test environment's contract:

```java
@Test
void noAuthenticationCannotReadReport() {
    StepVerifier.create(reportService.readReport("r-101"))
        .expectErrorSatisfies(error -> {
            assertTrue(
                error instanceof AuthenticationException
                    || error instanceof AccessDeniedException);
        })
        .verify();
}
```

`AuthenticationException` is `org.springframework.security.core.AuthenticationException`. This snippet only verifies that missing context causes method denial; it does not assert an HTTP status code. When you need to confirm an exact 401 for anonymous requests, write a **WebTestClient test through the WebFilter chain** as in Section 9.

## 6. Testing `Flux`: Multiple Items When Allowed, Error When Denied

The security interceptor also applies to methods returning `Flux`. With `auditEvents()` requiring `ROLE_AUDITOR`:

```java
@Test
void auditorReceivesAllEventsInOrder() {
    Authentication auditor = new UsernamePasswordAuthenticationToken(
        "fixture-auditor", "N/A",
        List.of(new SimpleGrantedAuthority("ROLE_AUDITOR")));

    Flux<String> result = reportService.auditEvents()
        .contextWrite(ReactiveSecurityContextHolder.withAuthentication(auditor));

    StepVerifier.create(result)
        .expectNext("audit-open", "audit-close")
        .verifyComplete();
}

@Test
void nonAuditorCannotSubscribeToAuditEvents() {
    Authentication user = new UsernamePasswordAuthenticationToken(
        "fixture-user", "N/A",
        List.of(new SimpleGrantedAuthority("ROLE_USER")));

    Flux<String> result = reportService.auditEvents()
        .contextWrite(ReactiveSecurityContextHolder.withAuthentication(user));

    StepVerifier.create(result)
        .expectError(AccessDeniedException.class)
        .verify();
}
```

In the denied case, `expectError(...)` immediately after subscription is meaningful: if an item is emitted first and an error follows later, StepVerifier will fail. This aligns with `@PreAuthorize` protecting **the entire invocation** before streaming starts. If an application requires **per-element** authorization within a stream, you need a dedicated design and tests for that policy; `@PreAuthorize` at the method boundary does not automatically guarantee every `Flux` element belongs to an authorized tenant.

If you use `.expectNextCount(2)`, the test only checks the count, not values or order. For sensitive data, use `assertNext(...)` to verify identity/tenant and content of each element.

## 7. Placing Reactor Context Where `StepVerifier` Actually Subscribes

`StepVerifier.create(publisher)` subscribes when `verify()` or `verifyComplete()` is called. Common mistakes stem from attaching the security context to a publisher **other than the one actually being verified**.

**Correct:**

```java
Mono<String> secured = reportService.readReport("r-101")
    .contextWrite(ReactiveSecurityContextHolder.withAuthentication(reader));

StepVerifier.create(secured)
    .expectNext("report:r-101")
    .verifyComplete();
```

**Incorrect:**

```java
Mono<String> result = reportService.readReport("r-101");

result.contextWrite(
    ReactiveSecurityContextHolder.withAuthentication(reader));

// contextWrite returns a NEW publisher; 'result' is still the original one.
StepVerifier.create(result)
    .expectNext("report:r-101")
    .verifyComplete();
```

Reactor operators are immutable: `.contextWrite(...)` **does not mutate** the original publisher in place. You must capture the new publisher or chain it directly when passing to `StepVerifier`.

Another mistake is calling `reportService.readReport(...).block()` before asserting a plain Java value. `.block()` also triggers subscription, but it hides signal verification and makes it easy to miss context, timeout, or streaming bugs. For reactive method security tests, use `StepVerifier` to preserve the asynchronous model.

### Can `@WithMockUser` Be Used?

`spring-security-test` supports `@WithMockUser` alongside Spring Test Execution Listeners to set a test identity; when configured with an appropriate **Reactor context test listener**, reactive tests can use the annotation instead of `.contextWrite(...)`:

```java
@Test
@WithMockUser(username = "fixture-reader", authorities = "SCOPE_reports.read")
void annotatedReaderCanReadReport() {
    StepVerifier.create(reportService.readReport("r-101"))
        .expectNext("report:r-101")
        .verifyComplete();
}
```

The annotation example depends on Spring Test configuration and `ReactorContextTestExecutionListener` being registered in the test context; it does not apply universally to pure JUnit Reactor tests. If an annotation test fails due to missing authentication, check test listeners instead of disabling method security. Using `.contextWrite(withAuthentication(...))` directly is often clearest when needing **multiple identities in one test class** or avoiding external context setup dependencies.

## 8. Testing `@PreAuthorize` with Mock JWT/OAuth2/OIDC Principals

The core value of method security often lies in **authorities** and `Authentication` properties evaluated by SpEL expressions. For simple service tests checking `hasAuthority('SCOPE_reports.read')`, a mock `UsernamePasswordAuthenticationToken` suffices. However, if the expression or service requires a specific principal type, use the matching fixture:

| Application Code Needs | Appropriate Fixture | What It Does Not Prove |
| --- | --- | --- |
| Standard roles/authorities | `@WithMockUser` or `UsernamePasswordAuthenticationToken` with authorities | Real password verification |
| Principal containing JWT claims | `JwtAuthenticationToken` from a JWT fixture, or WebTestClient `mockJwt()` | JWT signature, issuer/audience, and expiration via decoder |
| `OAuth2AuthenticatedPrincipal` from opaque bearer token | `BearerTokenAuthentication`/test principal or `mockOpaqueToken()` on WebTestClient | Real HTTP introspection |
| OAuth2 Login principal | `OAuth2AuthenticationToken` containing `OAuth2User` | Authorization Code flow |
| `OidcUser`/ID token/UserInfo | `DefaultOidcUser` fixture principal or `mockOidcLogin()` | Nonce, signature, and ID token verification process |

For example, a `@PreAuthorize("authentication.name == #owner")` rule checks the **caller's identity**. If business logic relies on `tenant_id` or `sub` from JWT/OIDC, populate the exact claim and assert cross-tenant cases are denied. Do not simply grant a valid authority and assume tenant conditions were tested.

For **pure service tests using StepVerifier**, construct the appropriate `Authentication` and attach it with `ReactiveSecurityContextHolder.withAuthentication(...)`. Meanwhile, `mockJwt()`, `mockOpaqueToken()`, `mockOAuth2Login()`, and `mockOidcLogin()` are typically used on **WebTestClient** to simulate users at the HTTP layer. Each helper has its own boundary; never use `mockJwt()` to conclude a decoder accepts a real token's signature.

## 9. From `StepVerifier` Exceptions to HTTP 401/403/200

A service emitting `AccessDeniedException` only indicates that the method security policy denied the subscription. When the service is invoked over HTTP, WebFlux security filters and exception handling translate that outcome into an HTTP response according to the application's configuration.

Example adding a `SecurityWebFilterChain` using HTTP Basic for clear anonymous expectations:

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ApiSecurityConfig {

    @Bean
    SecurityWebFilterChain httpSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/api/reports/**").authenticated()
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class ReportController {

    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/api/reports/{id}")
    Mono<String> find(@PathVariable String id) {
        return reports.readReport(id);
    }
}
```

When using `WebTestClient` bound to the application context with the security chain and `.apply(springSecurity())`, the scenarios are:

```java
// No Authentication: HTTP Basic filter chain returns 401.
client.get().uri("/api/reports/r-101")
    .exchange()
    .expectStatus().isUnauthorized();

// Authenticated but missing authority: @PreAuthorize denies -> 403.
client.mutateWith(mockUser("fixture-user").roles("USER"))
    .get().uri("/api/reports/r-101")
    .exchange()
    .expectStatus().isForbidden();

// Matching authority: @PreAuthorize allows -> 200.
client.mutateWith(mockUser("fixture-reader")
        .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get().uri("/api/reports/r-101")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("report:r-101");
```

The example assumes the test loads the controller, `ReportService`, security configuration, `WebTestClient` integrated with Spring Security Test, and imports `SecurityMockServerConfigurers.mockUser`. If the application uses form login, OAuth2 Login, or custom exception handlers, anonymous users may be redirected or receive a different status code per contract; **do not assume 401 for every application**.

Method-layer tests and HTTP tests complement one another:

| `StepVerifier` on Service | `WebTestClient` via WebFilter | Conclusion |
| --- | --- | --- |
| Expected `onNext` + `onComplete` | 200 with expected body | Method allowed; HTTP endpoint returns result successfully |
| `onError(AccessDeniedException)` | 403 for unauthorized user | Method security denied; filter/handler applies matching HTTP rule |
| Exception when no Authentication | 401 when HTTP Basic/Bearer requires login | Authentication required before calling protected method |
| Publisher denied, side-effect counter unchanged | Controller/service does not execute sensitive logic | Protection before side effects is satisfied |

Do not verify a publisher with `StepVerifier` and claim "HTTP 403" without sending an HTTP request. And do not assert only 200 with an authorized user: if the security WebFilter is bypassed, the controller may return 200 and produce false-positive tests. Always include unauthorized and anonymous cases.

## 10. Common Pitfalls When Testing Reactive Method Security

| Symptom | Common Cause | Fix / Verification |
| --- | --- | --- |
| Test always allows despite `@PreAuthorize` | Used `new Service()` or self-invocation, bypassing Spring AOP proxy | Obtain bean from Spring Test context; call public method via proxy |
| Test always reports missing authentication | `SecurityContextHolder` on thread but missing Reactor context | Use `.contextWrite(ReactiveSecurityContextHolder.withAuthentication(auth))` or configure test listeners |
| Called `contextWrite` yet still unauthorized | Ignored the new publisher returned by `contextWrite` | Reassign publisher or chain directly before StepVerifier |
| Test passes when service returns empty | Used only `.verifyComplete()` | Add `.expectNext(...)` or `.assertNext(...)` |
| Exception mismatches 401/403 expectation | Testing service directly without HTTP exchange | Assert reactive error in StepVerifier; HTTP status in WebTestClient |
| User with `ROLE_USER` enters method needing `SCOPE_reports.read` | Method security not enabled or test bypasses proxy | Load `@EnableReactiveMethodSecurity`, check rules and negative tests |
| Test hangs because publisher never completes | Infinite publisher or unbounded wait | Use `thenCancel()` for infinite streams, set appropriate verify timeouts |
| Other tenant's data is still emitted | `@PreAuthorize` checks only role/scope, lacking tenant rule | Add tenant policy and test with other-tenant data/principal |
| Error converted to success data by `onErrorResume` | Pipeline swallows `AccessDeniedException` | Do not map authorization errors into allowed values; classify errors accurately |
| HTTP test gets 200 yet security filter didn't run | WebTestClient bound directly to controller | Bind application context/server with SecurityWebFilterChain, test 401/403 |

### Subscription Order, Errors, and Side Effects

For methods returning `Mono`/`Flux`, part of the code can run **eagerly** before subscription if the method author calls side-effecting APIs while constructing the publisher. Even when the interceptor blocks execution, tests still need to verify **no unauthorized side effects** occur. For reactive I/O, prefer deferring work with `Mono.defer`, `Mono.fromCallable` (with an appropriate scheduler if blocking), or reactive APIs that perform I/O only on subscription. Never use `Thread.sleep()` or `block()` in reactive methods to wait on security outcomes.

If a service returns an infinite `Flux`, `StepVerifier` cannot call `verifyComplete()`; instead use `.expectNext(...).thenCancel().verify()` with an appropriate timeout. This only checks the observed items and does not prove all future items adhere to tenant policies.

## 11. Practice Exercise: Verifying Allowed and Denied Outcomes

Create two Spring-managed methods:

```java
@PreAuthorize("hasAuthority('SCOPE_documents.read')")
public Mono<String> readDocument(String documentId) {
    return Mono.just("document:" + documentId);
}

@PreAuthorize("hasRole('AUDITOR')")
public Flux<String> events() {
    return Flux.just("created", "approved");
}
```

Then write a test suite with `@EnableReactiveMethodSecurity`, obtaining the service bean from Spring and using `StepVerifier` across these steps:

1. **Allowed:** attach authentication with `SCOPE_documents.read`, verify `readDocument("d-1")` emits `document:d-1` then `onComplete`.
2. **Missing scope:** attach authentication with only `SCOPE_profile.read`, verify `onError(AccessDeniedException)` and no document data emitted.
3. **Unauthenticated:** omit authentication from the Reactor context, verify the publisher is denied; explain why HTTP 401 cannot be inferred directly from this result.
4. **Authorized Flux:** attach `ROLE_AUDITOR`, verify both events `created` and `approved` arrive in order and complete.
5. **Unauthorized Flux:** attach `ROLE_USER`, verify the stream errors before emitting any elements.
6. **Prevent side effects:** add a counter or I/O spy in the business layer, verify denied cases do not run the protected work; fix the fixture if eager execution is detected.
7. **HTTP verification:** use `WebTestClient` against a controller calling the service in a WebFlux app with a real security filter; verify anonymous gets 401 (with Basic/Bearer), unauthorized user gets 403, and authorized user gets 200.
8. **Principal type check:** if the method relies on JWT/OIDC/opaque attributes, replace the plain username fixture with the matching principal and include wrong or missing claim cases; ensure tests do not grant access via arbitrary attributes.

### Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Method security actually enabled | Service bean is proxied; missing-scope test produces access error |
| Security context follows Reactor model | Authentication in `contextWrite` is visible to interceptor on subscribe |
| Happy path verifies data | `StepVerifier` observes expected `onNext` and `onComplete` |
| Denial leaks no data | Publisher errors before `onNext`, with no unauthorized side effects |
| Method and HTTP layers distinguished | Service errors asserted with StepVerifier; HTTP statuses asserted with WebTestClient |
| Reproducible and independent tests | Uses principal, authority, and token fixtures; no deployment credentials/IdP needed |

## Key Takeaways

**`StepVerifier` verifies publisher signals rather than activating Spring Security by itself.** To test reactive method security, you need `@EnableReactiveMethodSecurity`, **a service bean invoked through its proxy**, and `Authentication` present in the **Reactor Context** at subscription time. For authorized principals, verify exact data and `onComplete`; for unauthorized principals, verify `onError(AccessDeniedException)` and confirm protected business code produces no side effects. Finally, use `WebTestClient` with real security WebFilters to verify HTTP 401/403/200 outcomes. This is how you build a `SPRING_SECURITY_TESTING` suite covering both allowed and denied scenarios without depending on real accounts or tokens.
