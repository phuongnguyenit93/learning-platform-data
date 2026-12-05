# Preserving Reactor Context Across Scheduler Switches

## 1. The Problem: Switching Execution Threads While Keeping User Identity

In traditional Servlet applications, code routinely retrieves the current user via `SecurityContextHolder.getContext().getAuthentication()`. This easily gives the impression that identity always travels with the executing **thread**. In Spring WebFlux, a single HTTP request can hop across multiple threads due to `publishOn`, `subscribeOn`, or Reactor asynchronous operators. Relying on Servlet thread-local thinking to read identity can make tests fail intermittently, see an empty user, or pick up the wrong scope.

Suppose the endpoint `GET /documents/current` calls a service:

1. WebFlux has authenticated Alice's request.
2. `@PreAuthorize` requires the `SCOPE_docs:read` authority.
3. The reactive pipeline switches from one scheduler to another.
4. The service reads the username to return Alice's document.

What we want is that **switching threads neither alters nor loses the identity of the same reactive subscription**. Conversely, Bob's request, a new subscription, or a callback launched outside the pipeline **must not accidentally inherit** Alice's authentication.

This lesson belongs to the **Reactive Methods** chapter of the **SPRING_SECURITY_TESTING** module. Its goal is to verify authentication, authorization, and HTTP behavior with `spring-security-test`: `WebTestClient` for WebFlux, `MockMvc` for Servlet, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC principals. This lesson focuses on **Reactor Context**, `ReactiveSecurityContextHolder`, `publishOn`/`subscribeOn`, and testing **reactive method security** with both `StepVerifier` and `WebTestClient`.

After this lesson, you will be able to:

- Explain why Reactor Context is bound to the **subscriber/subscription**, whereas `ThreadLocal` is bound to a thread.
- Use `ReactiveSecurityContextHolder.getContext()` to retrieve authentication inside a reactive chain.
- Switch schedulers with `publishOn` and `subscribeOn` while preserving the security context within the same pipeline.
- Use `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` to supply an identity to a `StepVerifier` test.
- Verify that `@PreAuthorize` allows or denies when a reactive publisher hops across schedulers.
- Spot context-breaking patterns such as nested `subscribe()`, `block()`, futures/threads created outside Reactor, or improperly shared caches.
- Distinguish `mockJwt()`/`mockOidcLogin()` tests from real JWT and OAuth2/OIDC verification.

## 2. Reactor Context Is Not ThreadLocal

`Reactor Context` is an immutable key/value structure attached to a **subscriber** and readable by operators inside the Reactor chain. Each subscription sees its own isolated context. Spring Security Reactive uses this mechanism to store `Mono<SecurityContext>` for authentication and authorization in WebFlux.

| Characteristic | `ThreadLocal` / Servlet Model | `Reactor Context` / WebFlux |
|---|---|---|
| Value scope | Currently executing thread | Subscriber/subscription |
| Thread switch | Does not carry `ThreadLocal` to another thread automatically | Standard Reactor operators preserve context within the same subscription |
| Reading security context | `SecurityContextHolder.getContext()` | `ReactiveSecurityContextHolder.getContext()` |
| Data type | Synchronous `SecurityContext` | `Mono<SecurityContext>` |
| Out-of-pipeline tasks | May require dedicated propagation mechanisms | Must be chained into the pipeline or receive context explicitly |
| Testing | `MockMvc` + Servlet request post-processors | `WebTestClient` + reactive test configurers; `StepVerifier` + `contextWrite` |

**Key takeaway:** `publishOn` or `subscribeOn` does not inherently drop Reactor Context when used inside **a single properly connected Reactor pipeline**. Failures usually come from opening a separate subscription, running work outside the chain, or relying on `ThreadLocal` without proper propagation.

### 2.1. How Do publishOn and subscribeOn Differ?

- `subscribeOn(scheduler)` affects where **subscribing upstream toward the source** executes; commonly used to move blocking sources wrapped in `Mono.fromCallable(...)` onto `Schedulers.boundedElastic()`.
- `publishOn(scheduler)` switches the execution scheduler for signals **downstream of that operator**.
- As long as `Mono`/`Flux` remains a valid single Reactor chain, these scheduler switches do not alter the authentication stored in the subscription's Reactor Context.
- Never assert specific thread names as proof of security correctness; threads can vary with load, Reactor version, and scheduling behavior.

Example demonstrating both:

```java
Mono<String> flow = Mono.just("start")
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .flatMap(ignored ->
        ReactiveSecurityContextHolder.getContext())
    .map(context ->
        context.getAuthentication().getName());
```

When an appropriate authentication is supplied in the Reactor Context, `flow` emits the matching username even though signals may run across multiple threads. This example uses schedulers purely to demonstrate behavior, without actual blocking work.

### 2.2. Step-by-Step Flow

```mermaid
sequenceDiagram
    autonumber
    participant T as Test / HTTP request
    participant R as Reactor subscription
    participant S1 as boundedElastic
    participant S2 as parallel
    participant SC as ReactiveSecurityContextHolder
    T->>R: subscribe + SecurityContext(Alice)
    R->>S1: subscribeOn
    S1->>S2: publishOn
    S2->>SC: getContext()
    SC-->>S2: Mono<SecurityContext(Alice)>
    S2-->>T: Alice's result
```

The diagram illustrates **context propagation semantics**, without requiring threads to appear in an identical physical sequence under every Reactor optimization.

## 3. Reading ReactiveSecurityContextHolder Properly

In WebFlux, use:

```java
Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
}
```

`ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>`. If the pipeline has no security context, the publisher may complete empty; code should never arbitrarily call `block()` to force a synchronous value inside a reactive request.

A fail-closed helper with an explicit message in a service:

```java
Mono<Authentication> currentAuthentication() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .filter(Objects::nonNull)
        .switchIfEmpty(Mono.error(
            new AuthenticationCredentialsNotFoundException(
                "Reactive authentication is missing")));
}
```

This helper logic can be useful where authentication is genuinely required. In applications with `SecurityWebFilterChain` and `@PreAuthorize`, Spring Security typically checks authentication/authorities before permitting method access; the helper above does not replace that authorization mechanism.

### 3.1. Why Does Servlet's SecurityContextHolder Cause Confusion?

The snippet below is not a reliable way to read WebFlux identity:

```java
// Should not be used to identify a Reactive subscriber's principal.
Authentication auth =
    SecurityContextHolder.getContext().getAuthentication();
```

`SecurityContextHolder` defaults to `ThreadLocal` and fits Servlet's thread-bound integrations. In WebFlux, one request can switch threads and multiple subscriptions can reuse pooled threads. The `ThreadLocal` on an arbitrary thread can be empty or hold unrelated stale data if set improperly.

Do not try to patch around this by manually copying `SecurityContextHolder` across every `publishOn`. The clean way is reading `ReactiveSecurityContextHolder` from the Reactor Context or passing minimal business data (such as a verified user ID) to downstream steps that need it.

## 4. Minimal Reactive Method Security Configuration

Examples use Java 17+, Spring Boot 3, and Spring Security 6. In real projects, align dependency versions with your application's Spring Boot version.

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

A configuration protecting HTTP and enabling reactive method security:

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/documents/current")
                    .authenticated()
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(
                ServerHttpSecurity.FormLoginSpec::disable)
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }
}
```

Key types: `@Configuration`, `@Bean`, `@EnableWebFluxSecurity`, `@EnableReactiveMethodSecurity`, `ServerHttpSecurity`, `SecurityWebFilterChain`, `HttpMethod`, and `Customizer`.

In this example:

- At the HTTP layer, `/documents/current` requires `authenticated()`; anonymous requests hit the HTTP Basic entry point and typically receive **401 Unauthorized**.
- At the method layer, the underlying service requires `SCOPE_docs:read`. An authenticated user lacking this authority must be denied.
- `@EnableReactiveMethodSecurity` enables AOP interceptors for Spring beans; it does not apply to objects constructed manually with `new` or internal calls bypassing the proxy.
- Disabling CSRF here is strictly for the **GET-only** example to reduce unrelated noise. Applications with forms/sessions and write operations must configure CSRF per their real authentication model.

### 4.1. Service Reading Authentication After Switching Schedulers

```java
@Service
class DocumentService {

    @PreAuthorize("hasAuthority('SCOPE_docs:read')")
    public Mono<String> currentDocument() {
        return Mono.just("load")
            .subscribeOn(Schedulers.boundedElastic())
            .publishOn(Schedulers.parallel())
            // Read security context AFTER scheduler switches.
            .flatMap(ignored ->
                ReactiveSecurityContextHolder.getContext())
            .map(context -> {
                Authentication authentication =
                    context.getAuthentication();
                return "document-for-" +
                    authentication.getName();
            });
    }
}
```

This is a real Spring bean with a public method returning `Mono<String>`. It exercises two verification layers:

1. **Method authorization:** `@PreAuthorize` must find an authentication with `SCOPE_docs:read` when the publisher is subscribed to.
2. **Reading identity in the pipeline:** `ReactiveSecurityContextHolder.getContext()` must still see the same authentication **after `subscribeOn` and `publishOn`**.

Since the whole chain belongs to one subscription, the expected output for Alice is `document-for-alice`. If context is lost, reading authentication or method security fails; if Bob's context "leaks" into Alice's, the body yields the wrong string.

Note: `boundedElastic` is mainly intended for blocking sources. The example includes it intentionally to show a scheduler hop; when there is no blocking work, do not unnecessarily hop to `boundedElastic` in production.

### 4.2. Controller Invoking the Proxied Bean

```java
@RestController
class DocumentController {

    private final DocumentService documents;

    DocumentController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/documents/current")
    Mono<String> current() {
        return documents.currentDocument();
    }
}
```

The controller invokes the **Spring-managed bean**, enabling the reactive method-security interceptor to run. Instantiating `new DocumentService()` or calling a same-class method via `this.someMethod()` can bypass the proxy, preventing the test from genuinely verifying `@PreAuthorize`.

To test 401/403/200 per this example, include `ReactiveSecurityConfig`, `DocumentService`, and `DocumentController` in the same application context.

## 5. Testing via WebTestClient: 401, 403, 200, and Identity After Scheduler Hop

`WebTestClient` bound to a mock WebFlux application context runs through `SecurityWebFilterChain` and method security interceptors. With `spring-security-test`, we can supply an identity per case:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureWebTestClient
class DocumentSecurityWebTestClientTest {

    @Autowired
    WebTestClient client;

    @Test
    void anonymousRequestGets401() {
        client.get()
            .uri("/documents/current")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void aliceWithScopeCanReadHerDocument() {
        client.mutateWith(
                mockUser("alice")
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_docs:read")))
            .get()
            .uri("/documents/current")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("document-for-alice");
    }

    @Test
    void bobWithoutScopeGets403() {
        client.mutateWith(
                mockUser("bob")
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_profile")))
            .get()
            .uri("/documents/current")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void carolWithScopeKeepsHerOwnIdentity() {
        client.mutateWith(
                mockUser("carol")
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_docs:read")))
            .get()
            .uri("/documents/current")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("document-for-carol");
    }
}
```

Typical imports: `@SpringBootTest`, `@AutoConfigureWebTestClient`, `@Autowired`, `@Test`, `WebTestClient`, `SimpleGrantedAuthority`; static import `SecurityMockServerConfigurers.mockUser`. When building the client manually, use:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();
```

`springSecurity()` belongs to `SecurityMockServerConfigurers`. Ensure the test context loads the **WebFlux security chain**; binding an isolated controller without security means a 200 response proves nothing about permission checks.

### 5.1. What Does Each Test Prove?

| Test | Authenticated | Authority | Outcome | Evidence |
|---|---|---|---|---|
| Anonymous | No | None | 401 | HTTP entry point requires authentication |
| Alice | Yes | `SCOPE_docs:read` | 200, `document-for-alice` | Method allows and context still sees Alice after scheduler hop |
| Bob | Yes | `SCOPE_profile` | 403 | Method security rejects insufficient authority |
| Carol | Yes | `SCOPE_docs:read` | 200, `document-for-carol` | Identity is not hardcoded to Alice |

**Bob's 403 differs from anonymous 401:** Bob authenticated successfully yet failed `@PreAuthorize`. If Bob receives 200, check whether the method interceptor is active, whether the service was invoked via `this`/`new`, and whether tests accidentally attached default `SCOPE_docs:read` to the client.

### 5.2. Tests with @WithMockUser Have Different Semantics

`@WithMockUser` comes from `spring-security-test` and can populate security context in a Spring Test context when matching listeners are active. In reactive tests, understand how identity enters the **subscription's Reactor Context**; do not look solely at `SecurityContextHolder` on the test thread.

For tests switching across multiple identities or multiple subscriptions, `WebTestClient.mutateWith(mockUser(...))` or `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` makes scope explicit and avoids class-level annotation dependencies.

## 6. Directly Testing Service Methods with StepVerifier and contextWrite

When HTTP verification is not required, we can test reactive method security on the **real service bean** using `StepVerifier`. The key is subscribing to the publisher **with a Reactor Context containing authentication**.

### 6.1. Creating Mock Authentication

```java
private static Authentication auth(
        String username, String authority) {
    return new UsernamePasswordAuthenticationToken(
        username,
        "N/A",
        List.of(new SimpleGrantedAuthority(authority))
    );
}
```

The three-argument constructor creates an `Authentication` with an authority list marked as authenticated. Because this is a test fixture, it does not go through a username/password authentication provider.

### 6.2. Supplying Context to the Exact Subscription

```java
@SpringBootTest
class ReactiveMethodSecurityStepVerifierTest {

    @Autowired
    DocumentService documents;

    private static Authentication auth(
            String username, String authority) {
        return new UsernamePasswordAuthenticationToken(
            username,
            "N/A",
            List.of(new SimpleGrantedAuthority(authority))
        );
    }

    @Test
    void readsAliceAfterSchedulerSwitch() {
        Mono<String> publisher = documents.currentDocument()
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    auth("alice", "SCOPE_docs:read")
                )
            );

        StepVerifier.create(publisher)
            .expectNext("document-for-alice")
            .verifyComplete();
    }

    @Test
    void rejectsBobWithoutRequiredAuthority() {
        Mono<String> publisher = documents.currentDocument()
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    auth("bob", "SCOPE_profile")
                )
            );

        StepVerifier.create(publisher)
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
```

Typical imports: `StepVerifier`, `ReactiveSecurityContextHolder`, `Authentication`, `UsernamePasswordAuthenticationToken`, `SimpleGrantedAuthority`, `AccessDeniedException`, `List`, `Mono`, and Spring Test annotations.

Both tests require `DocumentService` to be Spring-managed and `@EnableReactiveMethodSecurity` to be enabled. Calling `new DocumentService().currentDocument()` prevents Spring from creating an AOP interceptor, so the test rejecting Bob may **stop enforcing rules**.

`StepVerifier.create(...)` subscribes to the publisher, triggering method security and Reactor Context reads. `contextWrite(...)` sets authentication for **that subscription**, without mutating a global static variable across tests.

**If you observe an exception different from `AccessDeniedException` across Spring Security versions**, inspect the interception point and actual exception: missing authentication can follow a different error path than missing authority. For Bob who is authenticated yet lacks `SCOPE_docs:read` in this fixture, `AccessDeniedException` is the expected method authorization behavior.

### 6.3. Do Not Call .block() to "Pre-Load SecurityContext"

An incorrect test pattern:

```java
// Do not use in reactive requests or to properly simulate context.
SecurityContext context =
    ReactiveSecurityContextHolder.getContext().block();
```

`block()` opens a synchronous subscription, may miss another subscription's Reactor Context, and can block event-loop threads. Even in tests, calling `block()` and reusing a context grabbed elsewhere can mask propagation bugs.

`StepVerifier` is the right tool to verify `onNext`, `onError`, and `onComplete` signals without blocking reactive pipelines.

## 7. Proving Two Concurrent Subscriptions Do Not Mix Identities

A dangerous bug is using mutable variables or improperly shared `ThreadLocal` state so one request's principal leaks into another request. Per-subscriber Reactor Context keeps them isolated as long as code does not break that mechanism.

```java
@Test
void eachSubscriptionRetainsItsOwnIdentity() {
    Mono<String> alice = documents.currentDocument()
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                auth("alice", "SCOPE_docs:read")
            )
        );

    Mono<String> carol = documents.currentDocument()
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                auth("carol", "SCOPE_docs:read")
            )
        );

    StepVerifier.create(Mono.zip(alice, carol))
        .assertNext(pair -> {
            assertThat(pair.getT1())
                .isEqualTo("document-for-alice");
            assertThat(pair.getT2())
                .isEqualTo("document-for-carol");
        })
        .verifyComplete();
}
```

Place this test in the same test class from Section 6, using the defined `auth(...)` helper and AssertJ's static import `assertThat`.

`Mono.zip` subscribes to its input sources and combines results. Each branch has its own `contextWrite`, so Alice and Carol retain independent identities. This is a more valuable concurrency/cross-context test than testing only a single user across the entire class.

**Warning about caching:** if a principal-dependent publisher is wrapped with `.cache()` and shared across users, the cached computation/result can be reused **regardless of later subscribers' contexts**. Reactor Context stays per-subscription, yet **result sharing** can still leak data. Never share a cached `Mono` holding user-specific data across users without proper cache keys and isolation boundaries.

## 8. contextWrite: How Placement Affects Which Operators See the Value

Reactor Context flows **upstream from the downstream subscriber toward upstream operators** at subscription time. Therefore, `contextWrite(...)` is typically placed **at the end of the pipeline segment needing context** so upstream operators see it.

Example with a simple business key separate from security context:

```java
Mono<String> readRequestId = Mono.deferContextual(
        contextView ->
            Mono.just(contextView.get("requestId"))
    )
    .publishOn(Schedulers.parallel())
    .contextWrite(Context.of("requestId", "request-42"));

StepVerifier.create(readRequestId)
    .expectNext("request-42")
    .verifyComplete();
```

In this case, `deferContextual` reads `requestId` because `contextWrite` sits downstream of the reading operator and both belong to the same subscription.

Example with reversed, incorrect placement:

```java
Mono<String> missingContext = Mono.just("start")
    .contextWrite(Context.of("requestId", "request-42"))
    .flatMap(ignored -> Mono.deferContextual(
        contextView -> Mono.just(
            contextView.get("requestId")
        )
    ));
```

`flatMap` **downstream** of `contextWrite` above does not receive the key that `contextWrite` supplied only to its upstream; unless supplied from elsewhere, calling `get("requestId")` fails. Place `contextWrite` at the bottom, or pass the key explicitly where it is read.

### 8.1. Do Not Accidentally Overwrite the Whole Context

Function-style calls can replace the context visible upstream:

```java
publisher.contextWrite(context -> Context.empty());
```

Placing such a step between subscription and security operators drops existing keys from the upstream view. Add keys via `context.put(...)` or use `contextWrite(Context.of(...))` when preserving existing keys:

```java
publisher.contextWrite(context ->
    context.put("requestId", "request-42")
);
```

Do not manually edit internal keys used by `ReactiveSecurityContextHolder`. To supply authentication for tests or an intentionally authenticated subscription, use the `ReactiveSecurityContextHolder.withAuthentication(...)` or `withSecurityContext(...)` APIs directly.

### 8.2. Immutability of Context

`Context` is immutable: `put` returns a new context without modifying the original context. Calling `context.put("key", value)` and discarding its return value inside a callback updates nothing in the pipeline. In `contextWrite(context -> context.put(...))`, Reactor uses the **returned context**, applying the new key.

## 9. Paths That Commonly Lose Context

### 9.1. Nested subscribe() Creating an Independent Subscription

This is an anti-pattern:

```java
Mono<String> current = ReactiveSecurityContextHolder
    .getContext()
    .map(ctx -> ctx.getAuthentication().getName());

return Mono.fromRunnable(() -> {
    // Creates a second subscription outside the request's pipeline.
    current.subscribe(name -> audit(name));
}).then();
```

`subscribe()` opens a separate subscription; never assume it inherits the request subscription's Reactor Context automatically. Running auditing independently also detaches lifecycle, errors, and ordering from the HTTP response.

Keeping auditing **within the same reactive chain**:

```java
return ReactiveSecurityContextHolder.getContext()
    .map(ctx -> ctx.getAuthentication().getName())
    .flatMap(name ->
        auditReactive(name).thenReturn(name)
    );
```

Here `auditReactive(name)` represents a method returning `Mono<Void>`. If auditing must be guaranteed, keeping it in the chain ensures errors and completion are governed by the same subscription; when offloading to a queue or background job, pass minimal metadata explicitly with a clear propagation strategy.

### 9.2. CompletableFuture or Threads Spawned Outside Reactor

```java
// Does not guarantee the HTTP subscriber's context enters this future.
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() ->
        SecurityContextHolder.getContext()
            .getAuthentication().getName()
    );
```

That future runs on a different thread pool and reads `ThreadLocal`. In WebFlux, it does not receive the subscription's Reactor Context automatically. To integrate a blocking operation, wrap it as a reactor source:

```java
return ReactiveSecurityContextHolder.getContext()
    .map(SecurityContext::getAuthentication)
    .map(Authentication::getName)
    .flatMap(username ->
        Mono.fromCallable(() ->
                blockingRepository.loadFor(username))
            .subscribeOn(Schedulers.boundedElastic())
    );
```

Here identity is read from Reactor Context **first**, and `username` is passed as an explicit parameter to the blocking call. The repository does not need to know about Reactor Context or thread-locals. `blockingRepository.loadFor(...)` is illustrative; real applications supply their actual repository.

### 9.3. Running Blocking Code on the Event Loop

`Thread.sleep(...)`, synchronous JDBC, or `block()` inside a reactive handler can stall the event loop. `Schedulers.boundedElastic()` can fit unavoidable blocking tasks when wrapped in `Mono.fromCallable(...)`; when reactive drivers exist, prefer true non-blocking pipelines.

Switching to `boundedElastic` does not fix reading the wrong principal API. If code still reads thread-local `SecurityContextHolder` there, switching schedulers makes behavior even less predictable.

### 9.4. Merging Sources or Parallelizing Outside Scope

`flatMap`, `parallel().runOn(...)`, and `zip` preserve subscription context when using proper Reactor operators. However, if an inner branch calls `subscribe()` manually or reuses an improperly shared cached/hot publisher, identity may stop matching the caller. Verify branches are connected via `flatMap`/`concatMap`/`then`/`zip` and never store principals in static fields.

## 10. Reactor Automatic Context Propagation and ThreadLocal Limits

Modern Reactor and the Micrometer ecosystem include built-in **context propagation** mechanisms, including options to restore registered `ThreadLocal` accessors across certain boundaries or when automatic context propagation is enabled. However, this does not mean arbitrary `ThreadLocal` values or manually spawned tasks are preserved automatically.

For Spring Security Reactive:

- **The canonical source is Reactor Context.** Use `ReactiveSecurityContextHolder` to read authentication in reactive code.
- Propagation hooks, `contextCapture()`, or `ThreadLocalAccessor` target specific integrations and depend on library/version support. They do not replace reactive method security or a properly supplied security context.
- Never require `SecurityContextHolder.getContext()` to be populated on every `Schedulers.parallel()` thread.
- When interacting with blocking/thread-local-only libraries, identify the boundary and pass **explicit minimal data** or use supported propagation mechanisms, testing both directions.

Key distinction: **scheduler hops within a single Reactor subscription are generally safe for Reactor Context**, whereas **leaving the subscription for an external unit of work** requires explicit context management.

## 11. Mock JWT, OAuth2, and OIDC When Testing Method Security

The tests in Section 5 used `mockUser(...)` to demonstrate scopes. When a real application accepts bearer JWTs or uses OIDC login, the authentication type can differ:

```java
// Mock JWT principal for WebFlux tests with explicit authority.
client.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_docs:read")))
    .get()
    .uri("/documents/current")
    .exchange()
    .expectStatus().isOk();
```

`mockJwt()` provides a simulated `JwtAuthenticationToken` so authorization can inspect authorities; it does **not** verify JWT signatures, issuer, audience, exp/nbf, or parse bearer headers through `ReactiveJwtDecoder`. For endpoints expecting a JWT principal, this mock fits testing application logic and method security.

Similarly:

```java
// Mock OAuth2/OIDC login simulating an authenticated user.
client.mutateWith(mockOidcLogin()
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_docs:read")))
    .get()
    .uri("/documents/current")
    .exchange()
    .expectStatus().isOk();
```

`mockOidcLogin()` only creates an OIDC principal inside the mock exchange; it does not run authorization-code flows, token exchange, ID Token validation, or UserInfo calls. `mockOAuth2Login()` serves the analogous role for OAuth2 login principals.

With `@WithMockUser`, tests create simulated username/authorities, yet if a controller expects `OidcUser` or `Jwt`, a mock user lacks the right principal class. You may need `mockJwt()`/`mockOidcLogin()` or to build the matching `Authentication`.

If the lesson goal is **preserving Reactor Context across scheduler hops**, these mock identities suffice to test how security context travels with a subscription. If the goal is verifying **real HTTP tokens**, write separate integration tests with test-signed bearer tokens and a real `ReactiveJwtDecoder`, or OAuth2/OIDC flows with a mock provider. Never conflate the two levels.

## 12. Analyzing 401, 403, 302, and Context Errors

| Symptom | Cause to Check | How to Verify |
|---|---|---|
| Anonymous receives 401 | HTTP Basic/bearer entry point requires authentication | Check entry point configuration |
| Anonymous receives 302 | Form/OAuth2 login entry point | Do not assume 302 is an error |
| Alice with scope receives 200 | Method security and context valid | Assert body `document-for-alice` as well |
| Bob without scope receives 403 | `@PreAuthorize` rejects authority | Check exact authority name |
| Bob without scope still receives 200 | Method security proxy didn't run, rule disabled | Check `@EnableReactiveMethodSecurity` and bean calls |
| Principal is empty after `publishOn` | Wrong API read, misplaced contextWrite, detached subscription | Read `ReactiveSecurityContextHolder` and look for nested `subscribe()` |
| Different user seen after `subscribeOn` | Improperly shared data or leaked static/ThreadLocal | Test two subscriptions with two identities |
| Tests PASS yet live bearer API returns 401 | Mock bypassed decoder | Test real HTTP tokens and `ReactiveJwtDecoder` |
| StepVerifier test bypasses @PreAuthorize | Service instantiated via `new` or self-invocation | Inject bean from context |
| Results depend on test order | Client mutated globally or shared static/context state | Keep an unmutated baseClient and per-case authentication |
| Context missing in CompletableFuture | Future created outside reactive chain | Pass parameters explicitly or design dedicated propagation |
| WebTestClient RANDOM_PORT ignores mockUser | Mock configurers do not travel over TCP/HTTP | Send real HTTP credentials for live servers |

HTTP responses also depend on processing stage: **401** usually means unauthenticated, **403** means authenticated yet lacking permission; **302** can be valid when form/OAuth2 login is enabled. Errors reading Reactor Context inside a handler can surface as application errors instead of 401/403, so check **which layer actually raised the error**.

### 12.1. Reading Logs Without Exposing Sensitive Data

You can log operator names, principal types, permissions, or synthetic request correlation IDs in tests. Never print access tokens, client secrets, session cookies, or full sensitive claims to prove propagation. Good tests assert **HTTP behavior outcomes** and intentional data rather than relying on logged thread names.

## 13. Comprehensive Practice Exercise

Based on `ReactiveSecurityConfig`, `DocumentService`, and `DocumentController` in Section 4, complete the following:

1. **Authentication and authorization:** anonymous calling `/documents/current` → 401; Alice with `SCOPE_docs:read` → 200; Bob missing scope → 403.
2. **Context after scheduler hop:** use both `subscribeOn(boundedElastic)` and `publishOn(parallel)`, then confirm `ReactiveSecurityContextHolder.getContext()` returns Alice in Alice's test.
3. **Independent subscriptions:** use `StepVerifier` with separate `contextWrite(withAuthentication(...))` for Alice and Carol; `Mono.zip` must not mix the two results.
4. **Varying contextWrite placement:** write a `deferContextual` test with a `requestId` key, proving context placed downstream of the reading operator is visible, while misplaced upstream context is not.
5. **Sufficient and missing authority:** test `@PreAuthorize` directly on the Spring bean using `StepVerifier`, confirming missing permission signals `AccessDeniedException`.
6. **Reproducing anti-patterns:** try a nested `subscribe()` or `CompletableFuture` without passing context; explain why implicit authentication from the HTTP subscription cannot be relied upon.
7. **Isolated user data:** demonstrate reading the username from Reactor Context first and passing it into a `Mono.fromCallable(...)` on `boundedElastic`.
8. **Comparing with other principals:** test `mockJwt()` or `mockOidcLogin()` with `SCOPE_docs:read`, noting the test level and what remains unverified about tokens.
9. **Live HTTP:** if switching tests to `RANDOM_PORT`, supply credentials over HTTP instead of relying on in-JVM mock authentication.
10. **Regression:** temporarily remove `@EnableReactiveMethodSecurity` or instantiate the service with `new` locally to observe why Bob's negative test stops verifying the target; restore the proper configuration afterward.

**Completion criteria:** Within a single reactive subscription, switching `publishOn`/`subscribeOn` must retain **the exact authentication in the Reactor Context**, while two separate subscriptions must maintain **two independent identities**. The test suite must confirm `@PreAuthorize` genuinely works, HTTP responses **401/403/200** match configuration, and neither thread-local `SecurityContextHolder` nor nested `subscribe()` is used as a reactive request identity source. Clearly distinguish testing propagation with mock identities from verifying cryptographic JWT signatures or real OAuth2/OIDC protocols.
