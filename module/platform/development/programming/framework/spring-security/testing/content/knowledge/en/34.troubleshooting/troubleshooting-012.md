# Reactive Test Did Not Subscribe or Lacks Reactor Context

In Spring Security Reactive testing, two failures can look similar on the surface: the test does not receive expected data, the service/repository never appears to run, or an allowed request is denied. Yet the root causes can be completely different:

1. **The publisher was never subscribed to:** code inside `Mono`/`Flux` has not executed yet, so assertions on side effects, security, or error flows have not verified anything.
2. **The publisher was subscribed to, yet Reactor Context is missing or wrong:** the flow ran, yet `ReactiveSecurityContextHolder` sees no `Authentication` for that request/subscription. The result can be `Mono.empty()`, an authorization exception, or the wrong principal.

This is the lesson **"Reactive Test Did Not Subscribe or Lacks Reactor Context"** in the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module. The module aims to verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks, through `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and JWT/OAuth2/OIDC helpers. This lesson focuses on WebFlux/Reactor while also highlighting Servlet habits that cause confusion when moving to Reactive.

After studying this lesson, you should know **which publisher was subscribed to**, **which security context was placed on that subscription**, **which filters/method security actually executed**, and why a passing test with mock authentication does not prove the real authentication protocol.

## 1. Quick Diagnosis: Never Ran or Ran Without Identity?

```mermaid
flowchart TD
    A["Test does not get expected security outcome"] --> B{"Was there a terminal subscription?"}
    B -->|"No"| C["Only created Mono/Flux or WebTestClient request spec"]
    C --> D["StepVerifier.verify / WebTestClient.exchange / real subscriber"]
    B -->|"Yes"| E{"Does Reactor Context hold Authentication?"}
    E -->|"No"| F["Check mockUser, @WithMockUser listener, contextWrite"]
    E -->|"Yes"| G{"Are authorities, filter chain, and proxy right?"}
    G -->|"No"| H["Check @Import security config, @PreAuthorize, JWT converter"]
    G -->|"Yes"| I["Check service, repository, timeouts, and assertions"]
    D --> E
```

| Symptom | Possible cause | First check |
| --- | --- | --- |
| `Mono` created yet `doOnNext`/repository never runs | Never subscribed, no terminal operation | Use `StepVerifier.create(...).verify...` |
| `StepVerifier.create(...)` written yet test finishes immediately | Forgot `verifyComplete()`/`verify()`/terminal verification | Complete the `StepVerifier` chain |
| `Mono.empty()` when reading username | `ReactiveSecurityContextHolder.getContext()` has no context | Attach authentication via `contextWrite` on the right subscription |
| `@WithMockUser` present yet method security still denies | Missing Spring Security Test Reactor listener, proxy, or context scope | Check `@SpringJUnitConfig` and listeners |
| `WebTestClient` lacks auth despite `mockUser()` | Client not wired with security, mutator placed on wrong client, or `exchange()` omitted | Check client setup and actual request |
| `403` instead of `200` | User is authenticated yet lacks authority; or CSRF | Read rules and actual authorities |
| `401` instead of `200` | Authentication absent/invalid per entry point | Check request helpers or HTTP credentials |
| `@PreAuthorize` never denies | Service mocked, instantiated with `new`, missing proxy, or unsubscribed | Test real Spring service bean |
| `ReactiveSecurityContextHolder` works initially then vanishes in a branch | Detached `subscribe()`, uncomposed pipeline, or overwritten context | Inspect subscriptions and `contextWrite` |
| `Thread.sleep` causes flaky pass/fail | Wrong synchronization for async publisher | Use `StepVerifier`/test scheduler |

**Do not diagnose from status codes alone.** A `403` from missing CSRF differs from a `403` from missing authority; a request without `Authentication` differs from an authenticated request with the wrong scope. Likewise, `Mono.empty()` can result from missing context, a repository finding no record, or a publisher programmed to return empty.

## 2. Cold Publishers: Creating a Mono Does Not Mean Code Ran

Most Reactor publishers used in Spring WebFlux are **cold**: they describe work to execute upon subscription. If a service returns `Mono<Void>` and the test never subscribes, work inside `Mono.defer`, `Mono.fromRunnable`, `flatMap`, or similar operators may never happen.

Consider this example:

```java
final class AuditService {

    private final AtomicInteger records = new AtomicInteger();

    Mono<Void> recordAudit() {
        return Mono.defer(() -> {
            records.incrementAndGet();
            return Mono.<Void>empty();
        });
    }

    int numberOfRecords() {
        return records.get();
    }
}
```

Test missing the mark:

```java
@Test
void publisherWasOnlyCreated() {
    AuditService service = new AuditService();

    Mono<Void> result = service.recordAudit();

    assertThat(result).isNotNull();
    assertThat(service.numberOfRecords()).isZero();

    // No subscription, so the audit was never recorded.
}
```

This is not evidence that the audit mechanism ran or was blocked by authorization. It only proves a publisher was returned.

Test with a real subscription:

```java
@Test
void publisherRunsWhenSubscribed() {
    AuditService service = new AuditService();

    Mono<Void> result = service.recordAudit();

    assertThat(service.numberOfRecords()).isZero();

    StepVerifier.create(result)
        .verifyComplete();

    assertThat(service.numberOfRecords()).isEqualTo(1);
}
```

`StepVerifier.verifyComplete()` **subscribes, awaits signals, and checks completion**. Only afterward should you assert side effects. When a business operation returns a value, prefer `expectNext(...)` or `assertNext(...)` to prove both that the publisher ran and that it emitted the right data.

### 2.1. Which Operations Actually Subscribe?

| Usage | Starts a subscription? | Note |
| --- | :---: | --- |
| `Mono<String> mono = service.call()` | Not necessarily | Method may run eager code while building the publisher; check implementation |
| `StepVerifier.create(mono)` | Not until verification starts | Needs `verify()` or a `verify...()` method |
| `StepVerifier.create(mono).expectNext("x").verifyComplete()` | Yes | Creates subscription and asserts events |
| `mono.block()` | Yes | Blocking; use only at appropriate boundaries, never inside Netty event loops |
| `mono.subscribe()` | Yes | Creates detached subscription; hard to control assertions/lifecycle |
| `WebTestClient.get().uri(...)` | Has not sent request yet | Needs `exchange()` or terminal request operation |
| `WebTestClient.get().uri(...).exchange()` | Yes | Sends HTTP request and returns response spec |
| WebFlux controller returns `Mono` to runtime | Runtime subscribes | HTTP tests must actually call `exchange()` |
| `Mono.just(expensiveCall())` | `expensiveCall()` runs eagerly | Do not generalize "everything runs only on subscribe" |

The last point is crucial: **Reactor is lazy by contract for many operators, yet Java code constructing a publisher can be eager**. `Mono.just(saveToDb())` executes `saveToDb()` before creating the `Mono`; `Mono.defer(() -> saveToDbMono())` defers creation until subscription. Tests must distinguish eager vs. lazy portions.

## 3. Verifying Subscription with PublisherProbe and Reactor Signals

When `StepVerifier` passes yet you suspect a branch wasn't invoked, `PublisherProbe` from `reactor-test` checks whether the wrapped publisher was subscribed to.

```java
@Test
void probeShowsSubscriptionHappened() {
    PublisherProbe<String> probe =
        PublisherProbe.of(Mono.just("report-ready"));

    Mono<String> result = probe.mono();

    probe.assertWasNotSubscribed();

    StepVerifier.create(result)
        .expectNext("report-ready")
        .verifyComplete();

    probe.assertWasSubscribed();
}
```

You can also use `probe.assertWasRequested()` to verify upstream received demand. Distinguish **subscription** from **request demand** and **signal emission**: having a subscriber does not guarantee a publisher emits an item, as `Mono.empty()` can complete validly.

A lighter technique is instrumenting the pipeline directly:

```java
Mono<String> traced = service.currentUsername()
    .doOnSubscribe(subscription ->
        log.debug("currentUsername subscribed"))
    .doOnNext(value ->
        log.debug("currentUsername emitted"))
    .doOnError(error ->
        log.debug("currentUsername failed: {}", error.getClass().getName()));
```

Log only status and error types; **never log raw JWTs, API keys, or passwords**. `doOnSubscribe` confirms subscription occurred; `doOnNext` distinguishes data emission; `doOnError` reveals unasserted error signals.

### 3.1. StepVerifier verifyComplete Alone May Not Be Enough

```java
StepVerifier.create(Mono.<String>empty())
    .verifyComplete();
```

This test passes even though **no value was emitted**. If logic should return Alice's username, assert the value:

```java
StepVerifier.create(service.currentUsername())
    .expectNext("alice")
    .verifyComplete();
```

If the service returns `Mono.empty()` due to missing Reactor Context, the second test fails while the first would miss the bug. When testing `Mono<Void>`, assert corresponding side effects or outcomes, such as verifying the repository was called or no record was created when denied.

## 4. How Does Reactor Context Differ from Servlet's SecurityContextHolder?

In Servlet apps, Spring Security typically uses `SecurityContextHolder` tied to the thread handling the HTTP request. In WebFlux, a pipeline can hop across multiple threads via `publishOn`/`subscribeOn`. Spring Security Reactive uses **Reactor Context attached to the subscription** to provide `SecurityContext` to downstream operators.

Do not use ThreadLocal-based `SecurityContextHolder.getContext()` to read authentication inside a reactive service expecting it to survive scheduler switches.

```mermaid
sequenceDiagram
    participant Test as JUnit test
    participant Sub as Reactor subscription
    participant Ctx as Reactor Context
    participant Sec as ReactiveSecurityContextHolder
    participant Svc as Service Publisher

    Test->>Sub: StepVerifier subscribe
    Test->>Ctx: contextWrite(withAuthentication(alice))
    Sub->>Svc: Start reactive chain
    Svc->>Sec: getContext()
    Sec->>Ctx: Read subscription's SecurityContext
    Ctx-->>Sec: Authentication alice
    Sec-->>Svc: Username alice
    Svc-->>Test: onNext(alice), onComplete
```

### 4.1. Service Reading Identity Properly

```java
final class CurrentUserService {

    Mono<String> currentUsername() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);
    }
}
```

`ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>`; it is not a synchronous lookup on a global thread-local. If the subscription lacks a security context, the publisher may **complete empty**. Hence tests asserting only `verifyComplete()` without `expectNext` easily miss bugs.

### 4.2. Attaching Authentication to the Right Subscription with contextWrite

You do not need an HTTP server to prove Reactor Context works; you can supply mock authentication in unit tests:

```java
@Test
void eachSubscriptionCanHaveItsOwnAuthentication() {
    CurrentUserService service = new CurrentUserService();

    Authentication alice =
        UsernamePasswordAuthenticationToken.authenticated(
            "alice",
            "unused",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

    Authentication bob =
        UsernamePasswordAuthenticationToken.authenticated(
            "bob",
            "unused",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

    Mono<String> basePublisher = service.currentUsername();

    Mono<String> asAlice = basePublisher.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)
    );

    Mono<String> asBob = basePublisher.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(bob)
    );

    StepVerifier.create(asAlice)
        .expectNext("alice")
        .verifyComplete();

    StepVerifier.create(asBob)
        .expectNext("bob")
        .verifyComplete();
}
```

`contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` binds the context **to that specific subscription**. It does not mutate global authentication, does not cause Bob to inherit Alice, and does not verify real passwords.

A test **intentionally missing context**:

```java
@Test
void missingContextProducesNoUsername() {
    CurrentUserService service = new CurrentUserService();

    StepVerifier.create(service.currentUsername())
        .verifyComplete(); // No onNext emitted.
}
```

This test illustrates the symptom, not a standard business requirement. For endpoints requiring authentication, include a negative HTTP `401` or method-security denial case rather than silently treating missing authentication as an empty username.

### 4.3. Do Not Set an Arbitrary Context Key Expecting Spring Security to Understand It

A custom key:

```java
Mono<String> result = service.currentUsername()
    .contextWrite(Context.of("username", "alice"));
```

is not equivalent to `ReactiveSecurityContextHolder.withAuthentication(alice)`. Spring Security does not automatically treat a `"username"` string as a valid `Authentication`. Use Spring Security's API or compatibly configured mechanisms.

## 5. @WithMockUser: Why Can a Reactive Unit Test Lack Context?

`@WithMockUser` instructs Spring Security Test to create a mock `SecurityContext` for a test. In Reactive tests, an extra step is required to **bridge the test's security context into Reactor Context** when a reactive publisher is subscribed to. Spring Security Test provides supporting components including `WithSecurityContextTestExecutionListener` and `ReactorContextTestExecutionListener`.

These listeners are typically wired automatically via Spring TestContext. However, if a project customizes `@TestExecutionListeners` and **replaces all default listeners**, or builds `Mono` outside Spring TestContext, authentication may fail to appear in the right place.

### 5.1. Proper Test with a Spring-Managed Service and StepVerifier

Method security example:

```java
final class SecuredReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Mono<String> readReport() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(auth -> "report-for-" + auth.getName());
    }
}

@Configuration(proxyBeanMethods = false)
@EnableReactiveMethodSecurity
class ReactiveMethodTestConfig {

    @Bean
    SecuredReportService securedReportService() {
        return new SecuredReportService();
    }
}
```

Test using real Spring TestContext:

```java
@SpringJUnitConfig(ReactiveMethodTestConfig.class)
class ReactiveMethodSecurityTest {

    @Autowired
    SecuredReportService service;

    @Test
    @WithMockUser(
        username = "alice",
        authorities = "SCOPE_reports.read"
    )
    void allowWhenScopeIsPresent() {
        StepVerifier.create(service.readReport())
            .expectNext("report-for-alice")
            .verifyComplete();
    }

    @Test
    @WithMockUser(
        username = "bob",
        authorities = "SCOPE_other.read"
    )
    void denyWhenScopeIsMissing() {
        StepVerifier.create(service.readReport())
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
```

In this example:

- `@EnableReactiveMethodSecurity` enables the method-security interceptor for the real bean.
- `service` is a Spring-managed bean, not a direct `new SecuredReportService()` inside the test.
- `@WithMockUser` creates the mock identity; Spring Security Test bridges the context to the reactive subscription.
- `StepVerifier` actually subscribes to the publisher, triggering evaluation of the method-security decision.
- The insufficient-scope test expects an error signal when method security denies access.

If `denyWhenScopeIsMissing` emits a value instead of an error, check **whether the service runs through a proxy**, whether the annotation sits on the right method, whether listeners are active, and whether you accidentally mocked the service.

### 5.2. Tests Overriding Listeners Can Drop the Reactor Listener

When adding `@TestExecutionListeners`, consider `mergeMode = MERGE_WITH_DEFAULTS` instead of replacing the entire list. If the test infrastructure omits `ReactorContextTestExecutionListener`, `@WithMockUser` may exist on the test thread without propagating into the subscriber context.

Do not patch the symptom by calling:

```java
SecurityContextHolder.getContext().setAuthentication(auth);
```

hoping every reactive operator sees `auth`. That touches thread-local context and is not the standard identity propagation mechanism in Reactor.

In unit tests **without annotations/listeners**, a clean approach is calling `contextWrite(ReactiveSecurityContextHolder.withAuthentication(auth))` directly on the publisher under verification, as in section 4.2.

## 6. Another Mistake: Calling the Service Directly Loses the Method Security Proxy

Consider:

```java
SecuredReportService service = new SecuredReportService();

StepVerifier.create(
        service.readReport().contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(bob)
        )
    )
    .expectNext("report-for-bob")
    .verifyComplete();
```

This snippet executes plain Java logic even though `@PreAuthorize` is declared on the class, because an object instantiated with `new` **does not pass through a Spring AOP proxy**. This does not mean Spring Security ignores the policy at runtime; it means the test **did not load the interceptor mechanism**.

To test method security:

1. Enable `@EnableReactiveMethodSecurity` in the test Spring context.
2. Inject the real service bean from the context.
3. Use `@WithMockUser` with appropriate test listeners or `contextWrite(withAuthentication(...))`.
4. **Subscribe and assert** both authorized and under-privileged cases.
5. If the service depends on a repository, mock the **underlying** repository, not the service carrying `@PreAuthorize`.

Watch out for **self-invocation**: a method inside the same bean calling another method on `this` can bypass the Spring proxy. If a test only invokes an unproxied method, annotations on internal methods are not necessarily enforced.

## 7. WebTestClient: Must Send the Request and Wire Security Properly

In WebFlux tests, building a client or request spec is not enough:

```java
// No HTTP exchange yet:
WebTestClient.RequestHeadersSpec<?> request =
    client.get().uri("/api/me");
```

Without `.exchange()`, the request is never sent. To test security filters, execute the exchange and assert the response:

```java
client.get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isUnauthorized();
```

### 7.1. Sample Controller and Chain for 200/401/403

```java
@RestController
class WhoAmIController {

    @GetMapping("/api/me")
    Mono<Map<String, String>> whoAmI() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(auth -> Map.of("username", auth.getName()));
    }
}

@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class WhoAmISecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/me")
                    .hasAuthority("SCOPE_profile.read")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Choosing `httpBasic()` establishes a clear `401` entry point for anonymous callers. The endpoint requires `SCOPE_profile.read`, so authenticated users lacking that authority receive `403`. The controller reads the principal from Reactor Context after the security filter creates the authentication.

### 7.2. @WebFluxTest and Auto-Configured WebTestClient

```java
@WebFluxTest(controllers = WhoAmIController.class)
@Import(WhoAmISecurityConfig.class)
class WhoAmIWebFluxTest {

    @Autowired
    WebTestClient client;

    @Test
    void aliceWithScopeGets200() {
        client.mutateWith(
                mockUser("alice").authorities(
                    new SimpleGrantedAuthority("SCOPE_profile.read")
                )
            )
            .get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("alice");
    }

    @Test
    void bobWithoutScopeGets403() {
        client.mutateWith(
                mockUser("bob").authorities(
                    new SimpleGrantedAuthority("SCOPE_other.read")
                )
            )
            .get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void anonymousGets401() {
        client.get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

`mockUser()` comes from `spring-security-test`'s `SecurityMockServerConfigurers`. With `@WebFluxTest`, Spring Boot's auto-configured `WebTestClient` is typically bound to the WebFlux application context and its filters. `@Import` ensures **our example's security configuration** is present in the slice instead of relying on default policy.

If you omit `@Import(WhoAmISecurityConfig.class)` and test only that anonymous receives `401`, the test might stay green under default security while never proving the `SCOPE_profile.read` rule was loaded. Keep all three `200/401/403` cases to separate authentication from authorization.

### 7.3. Manually Building WebTestClient: Requires springSecurity()

When binding the client to the context manually:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`springSecurity()` resides in `SecurityMockServerConfigurers`; it integrates `WebTestClient` with Spring Security WebFlux inside the context so mutators like `mockUser()` work properly.

Comparison:

| Binding approach | What the test runs | Risk to avoid |
| --- | --- | --- |
| `@Autowired WebTestClient` from `@WebFluxTest` | Request into WebFlux test context | Custom security policy might not be imported |
| `bindToApplicationContext(ctx).apply(springSecurity())` | In-process, security testing wired explicitly | Must ensure context has the right `SecurityWebFilterChain` |
| `bindToController(controller)` | Controller and minimal web infrastructure | Does not automatically include production security chain |
| `bindToServer().baseUrl("http://localhost:...")` | Sends HTTP to a real server | `mockUser()`/`mockJwt()` are not network-transmitted credentials |

Do not mix Servlet `MockMvc`/`SecurityContextHolder` with Reactive `WebTestClient`/`ReactiveSecurityContextHolder` when diagnosing a test. Each stack has its own authentication propagation mechanism.

## 8. Mock Authentication Can Succeed While Real Credentials Fail

`@WithMockUser`, `mockUser()`, `mockJwt()`, `mockOpaqueToken()`, `mockOAuth2Login()`, and `mockOidcLogin()` let you test behavior **once authentication exists**. These helpers do not verify passwords, JWT signatures, opaque introspection, OAuth2/OIDC callbacks, or HTTP token exchanges.

For example, on a WebFlux JWT Resource Server, a test using:

```java
client.mutateWith(
        mockJwt()
            .jwt(jwt -> jwt.claim("sub", "alice"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")
            )
    )
    .get().uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

is designed to test authorization once a principal exists. It **does not pass a real signed compact JWT** into the decoder. If the test needs to prove `exp`, `iss`, `aud`, signatures, or raw Bearer headers, write a separate test with a real `ReactiveJwtDecoder` and matching signed token.

### 8.1. JWT Helpers and Reactor Context Are Two Separate Boundaries

A test may apply `mockJwt()` properly on the client while the controller reads identity via `SecurityContextHolder.getContext()`. Here the application code is using the **wrong context mechanism** for WebFlux; do not blame the JWT helper. Update production code to use `ReactiveSecurityContextHolder` or inject `Principal`/`Authentication` via reactive WebFlux argument resolvers.

Conversely, a controller reading Reactor Context properly can still see anonymous if `WebTestClient` lacks security test wiring or the request lacks valid authentication.

### 8.2. @WithMockUser on the Test Thread Does Not Log Into a Real Server

`@SpringBootTest(webEnvironment = RANDOM_PORT)` runs the HTTP server on separate request-handling threads/contexts. The annotation:

```java
@Test
@WithMockUser("alice")
void doesNotSendCredentialsToServer() {
    // If using WebTestClient.bindToServer or a real HTTP client
    // without sending Authorization/cookies, the server does not see alice.
}
```

does not turn into a Basic/Bearer header or cookie. To test authentication protocols over TCP, send real HTTP credentials and let the server process them. Reactor Context **cannot cross the network** just via client-side `contextWrite`.

## 9. Why publishOn Is Usually Not the Culprit

A common misconception: "Reactor Context was lost because `publishOn` switched threads." In a properly composed Reactor stream, Context **travels with the subscription across operators**, even across scheduler switches. Plain `ThreadLocal` is what fails to follow subscriptions across thread hops.

Example:

```java
@Test
void contextSurvivesPublishOn() {
    Authentication alice =
        UsernamePasswordAuthenticationToken.authenticated(
            "alice",
            "unused",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

    Mono<String> name = ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName)
        .publishOn(Schedulers.parallel())
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(alice)
        );

    StepVerifier.create(name)
        .expectNext("alice")
        .verifyComplete();
}
```

Therefore, do not "fix" issues by forcing all reactive operations onto a single thread. When context disappears, look first for **new subscription boundaries**, uncomposed publisher sources, or context being constructed/overwritten in the wrong place.

### 9.1. Detached subscribe() Creates a Separate Lifecycle

Anti-pattern:

```java
Mono<Void> handle() {
    return Mono.just("start")
        .doOnNext(value -> {
            // Creates a detached subscription outside the root pipeline.
            currentUserService.currentUsername()
                .subscribe(username -> audit(username));
        })
        .then();
}
```

Calling `subscribe()` inside `doOnNext` creates a subscription detached from the request flow. There is no guarantee it shares the request's transaction, context, error propagation, or cancellation. Even in environments with automatic context-propagation hooks, this pattern remains fragile and hard to test.

Cleaner composition:

```java
Mono<Void> handle() {
    return currentUserService.currentUsername()
        .flatMap(username -> saveAudit(username))
        .then();
}
```

Assuming `saveAudit(username)` returns an appropriate `Mono<?>`, composing keeps the entire flow in one subscription chain, propagating Reactor Context and audit errors along the returned publisher.

If an independent background queue/worker is required, pass the verified identity as **minimal business data** inside the message; do not expect the HTTP request's Reactor Context to live indefinitely inside another worker.

### 9.2. A Cached Publisher Can Replay Someone Else's Identity

A bug far worse than missing context is **caching the username from the first subscription and replaying it to subsequent requests**:

```java
@Service
class UnsafeIdentityCache {

    private final Mono<String> username =
        ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName())
            .cache();

    Mono<String> currentUsername() {
        return username;
    }
}
```

If this cache lives on a singleton, when Alice's request subscribes first, `"alice"` can get cached and later returned to Bob's request. Each request's Reactor Context is fine; the bug is a **cached publisher shared across identities**.

The fix is never caching user-dependent values on a singleton:

```java
Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName());
}
```

If business logic genuinely requires caching, cache keys must include the appropriate subject/tenant/scope with proper eviction/expiration, verified by an Alice → Bob → Alice and cross-tenant test sequence.

## 10. contextWrite, deferContextual, and Context Placement

Reactor Context is **bound to the subscriber/subscription**. `contextWrite` returns a new publisher; it does not mutate a global variable.

Example:

```java
Mono<String> source = currentUserService.currentUsername();

Mono<String> alice = source.contextWrite(
    ReactiveSecurityContextHolder.withAuthentication(aliceAuth)
);

Mono<String> bob = source.contextWrite(
    ReactiveSecurityContextHolder.withAuthentication(bobAuth)
);
```

Each derived publisher uses its own subscription's context when verified. Subscribing to the original `source` still has no authentication unless another context source provides one.

### 10.1. Context Written "After" a Branch Does Not Retroactively Reach Detached Places

With operator chaining, where you place `contextWrite` determines which upstream operators see that context. Place context at the boundary enclosing the entire protected publisher:

```java
Mono<String> secured =
    currentUserService.currentUsername()
        .flatMap(name -> loadProfile(name))
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(aliceAuth)
        );
```

Meanwhile, a sub-pipeline subscribed separately with `subscribe()` is not automatically part of the same subscriber chain.

When reading information from Context inside a custom operator, use `Mono.deferContextual(...)` or `Flux.deferContextual(...)` rather than reaching for global ThreadLocals. For **security authentication**, prefer `ReactiveSecurityContextHolder` to honor Spring Security's abstraction.

### 10.2. Reading Context at Publisher Assembly Time Is Semantically Wrong

Do not do:

```java
Authentication auth =
    SecurityContextHolder.getContext().getAuthentication();

Mono<String> name =
    Mono.just(auth.getName());
```

This reads a ThreadLocal eagerly when the method is called, potentially getting `null` or the wrong request's user; `Mono.just(...)` also requires a non-null value. Build publishers that read authentication **at subscription time** via `ReactiveSecurityContextHolder.getContext()`.

## 11. Contrasting Both Bugs with a Minimal Test

Let's build tests against the same service highlighting different root causes.

### Test A — Did Not Subscribe

```java
@Test
void testA_didNotSubscribe() {
    AtomicInteger calls = new AtomicInteger();

    Mono<String> publisher = Mono.defer(() -> {
        calls.incrementAndGet();
        return Mono.just("alice");
    });

    assertThat(publisher).isNotNull();
    assertThat(calls.get()).isZero(); // Not executed yet.

    // Even though the test passes, no request/authentication was verified.
}
```

### Test B — Subscribed, Missing Security Context

```java
@Test
void testB_subscribedButMissingContext() {
    CurrentUserService service = new CurrentUserService();

    StepVerifier.create(service.currentUsername())
        .expectNext("alice")
        .verifyComplete();

    // Test fails: no onNext alice because security context is missing.
}
```

### Test C — Subscribed with Proper Context

```java
@Test
void testC_subscribedWithContext() {
    CurrentUserService service = new CurrentUserService();

    Authentication alice =
        UsernamePasswordAuthenticationToken.authenticated(
            "alice", "unused",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

    StepVerifier.create(
            service.currentUsername().contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(alice)
            )
        )
        .expectNext("alice")
        .verifyComplete();
}
```

During debugging, all three cases might be mislabeled as "Reactive security context is broken," yet:

- Test A never subscribed, giving zero basis to evaluate context.
- Test B subscribed, yet supplied no authentication.
- Test C subscribed with the right authentication, proving context reading works.

Putting them side by side cleanly separates **lifecycle** from **identity propagation**.

## 12. Distinguishing 401/403 from Mono.empty and StepVerifier Exceptions

`Mono.empty()`, `AccessDeniedException`, and HTTP `401/403` belong to different layers:

| Observed outcome | Originating layer | Possible meaning |
| --- | --- | --- |
| `Mono.empty()` from `ReactiveSecurityContextHolder.getContext()` | Publisher reading context | Subscription holds no context value |
| `AccessDeniedException` on `@PreAuthorize` method subscription | Reactive method security | Authority mismatch or missing authentication |
| `401 Unauthorized` | HTTP authentication entry point | No valid authentication per chain |
| `403 Forbidden` | HTTP authorization or CSRF | Identity present yet lacks permission, or CSRF failed |
| `StepVerifier.expectNext("alice")` fails on completion | Test assertion | Publisher emitted no value as expected |
| Timeout or no events yet | Reactive scheduling/IO | Slow upstream, awaiting scheduler, or publisher never terminates |

When diagnosing, inspect the **exact root cause** instead of changing production to `permitAll()`, disabling CSRF, or forcing tests to return `Mono.just(...)` just for a green build.

### 12.1. Using StepVerifier to Assert Error Signals

Writing only:

```java
StepVerifier.create(securedService.readReport());
```

is incomplete: there is no terminal verification. For a service guarded by method security:

```java
StepVerifier.create(securedService.readReport())
    .expectError(AccessDeniedException.class)
    .verify();
```

To inspect exception details:

```java
StepVerifier.create(securedService.readReport())
    .expectErrorSatisfies(error -> {
        assertThat(error)
            .isInstanceOf(AccessDeniedException.class);
    })
    .verify();
```

Avoid vague `expectError()` assertions whenever possible, as they let `NullPointerException` or database connection errors pass green when your goal is testing security policy.

### 12.2. Virtual Time Does Not Cure Missing Context

`StepVerifier.withVirtualTime(...)` accelerates `delay`, `timeout`, and `retryWhen` operators using a virtual scheduler. It **does not supply authentication**, create HTTP sessions, or magically propagate `@WithMockUser` across detached subscriptions.

When both virtual time and security context are needed, combine them explicitly:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofMinutes(10))
            .then(currentUserService.currentUsername())
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(aliceAuth)
            )
    )
    .expectSubscription()
    .thenAwait(Duration.ofMinutes(10))
    .expectNext("alice")
    .verifyComplete();
```

The time-based publisher is created **inside the supplier** after the virtual scheduler is active. Reactor's virtual scheduler and Reactor Security Context are two independent concerns.

## 13. Troubleshooting Checklist When @WebFluxTest or @SpringBootTest Fails

When seeing wrong statuses or missing identities, check in order:

1. **Did the test subscribe?** Were `StepVerifier.verify...()`/`WebTestClient.exchange()` called?
2. **Is the publisher cold or eager?** Use `doOnSubscribe`, `PublisherProbe`; do not infer execution from a non-null `Mono`.
3. **Where does security run?** Reactor unit test, in-process WebFlux, or real HTTP server on random port?
4. **Does Reactor Context hold auth?** Use `ReactiveSecurityContextHolder`, or `contextWrite(withAuthentication(...))` in unit tests.
5. **Are test listeners active?** Are `@WithMockUser` in Spring TestContext and `ReactorContextTestExecutionListener` retained?
6. **Does method security use a real bean?** `@EnableReactiveMethodSecurity`, proxy, not manually `new`-ed or mocked away?
7. **Is the client wired to the right chain?** Did `@WebFluxTest` `@Import` the real security config; does custom `WebTestClient` have `springSecurity()`?
8. **Are authorities right?** `ROLE_ADMIN` differs from `SCOPE_reports.read`; test data must match policy.
9. **Was the subscription detached?** Are there nested `subscribe()` calls inside `doOnNext`, shared caches, or fake thread-locals?
10. **Are 401/403 causes right?** Anonymous, wrong scope, CSRF, decoders, sessions, and entry points differ.
11. **Are JWT/OIDC mutators misused?** `mockJwt()` and `mockOidcLogin()` do not run cryptographic/protocol validation.
12. **Are assertions strong enough?** Assert values, exception types, and side effects, not just `verifyComplete()` or statuses.
13. **Does CI run this suite?** Are JUnit tags, Gradle tasks, or integration test source sets skipped?

Record conclusions by **evidence layer**: "Mono subscribed without Reactor Context," "wrong `SecurityWebFilterChain` in slice," "method security service mocked," or "HTTP credentials not sent," rather than a generic "Spring Security returned the wrong 403."

## 14. Lab Exercises

1. Create `AuditService` with `Mono.defer` as in section 2. Write one test that only creates the publisher and one using `StepVerifier.verifyComplete()`; explain why the counter differs.
2. Wrap the publisher with `PublisherProbe`. Prove `assertWasNotSubscribed()` before verify and `assertWasSubscribed()` afterward.
3. Create `CurrentUserService.currentUsername()` reading `ReactiveSecurityContextHolder.getContext()`. Write a contextless test completing empty and a test with `contextWrite(withAuthentication(alice))` emitting `alice`.
4. Add an Alice/Bob test sharing the same source publisher with different `contextWrite` calls; verify no identity leaks across subscriptions.
5. Create `SecuredReportService` with `@PreAuthorize` and `@EnableReactiveMethodSecurity`. Use `@SpringJUnitConfig`, `@WithMockUser`, and `StepVerifier` to verify sufficient scope succeeds and missing scope throws `AccessDeniedException`.
6. Instantiate the service with `new` instead of injecting the Spring bean; explain why the method-security proxy did not run.
7. Build `@WebFluxTest`, `@Import(WhoAmISecurityConfig.class)`, and `WebTestClient` per section 7. Run all three `200/401/403` cases; omit `exchange()` briefly to confirm the request never executes.
8. Create a detached `subscribe()` inside an operator and observe `doOnSubscribe` logs; fix with `flatMap`/`then` to compose the pipeline properly.
9. If your module includes JWT/OIDC, write mutator tests for authorization and real HTTP credential/decoder/IdP integration tests; document the exact scope proven by each.

**Completion criteria:** when a reactive test fails, you can identify whether subscription occurred, which subscription's Reactor Context holds authentication, which security filters/proxies executed, and which mechanism produced `200/401/403`. Tests must prove exact **identity, authorities, value/error signals, and side effects** — not merely construct a `Mono` or put annotations in source files.

## References

- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, virtual time, and publisher testing.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/advancedFeatures/context.html): Reactor Context, subscriptions, and `contextWrite`.
- [Reactor Test — PublisherProbe API](https://projectreactor.io/docs/test/release/api/reactor/test/publisher/PublisherProbe.html): verifying subscription and demand.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `@EnableReactiveMethodSecurity` and Reactor security context.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): security test context and reactive tests.
- [Spring Security — WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `springSecurity()` when binding `WebTestClient`.
- [Spring Security — WebTestClient Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and `@WithMockUser`.
- [Spring Security — WebTestClient OAuth2](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOidcLogin()`, and limits of authentication helpers.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@WebFluxTest`, `@SpringBootTest`, real servers vs. in-process tests.
