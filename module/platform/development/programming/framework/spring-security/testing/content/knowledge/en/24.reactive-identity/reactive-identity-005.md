# Distinguishing Reactive Context from the Test Thread's SecurityContextHolder

A Spring WebFlux test can yield confusing results: `@WithMockUser(username = "alice")` or `SecurityContextHolder.getContext().setAuthentication(...)` shows that the test thread has user `alice`, yet inside a `Mono`/`Flux`, calling `ReactiveSecurityContextHolder.getContext()` returns empty. The reverse can also happen: the Reactive endpoint receives the request's `Authentication` properly, while checking `SecurityContextHolder.getContext()` on the test thread sees no such identity.

This is not automatically a Spring Security bug. **The two APIs use two different context storage mechanisms**:

- `SecurityContextHolder` in the Servlet/imperative model stores `SecurityContext` by default using the **execution thread's** `ThreadLocal`.
- `ReactiveSecurityContextHolder` in Spring WebFlux stores and retrieves `SecurityContext` through the **Reactor `Context` attached to the subscriber** of the reactive sequence.

This lesson belongs to the **Reactive Identity** chapter of the **SPRING_SECURITY_TESTING** module: verifying real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet/Reactive, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC. The specific goal is to **read identity from the right context**, **inject identity into tests properly**, and **detect false-green tests** caused by confusing the test thread's `ThreadLocal` with the request/subscription context.

## 1. Two Context Types with Different Lifecycles

### 1.1. SecurityContextHolder: Thread-Bound Model

In traditional Servlet applications, code typically writes:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

String username = authentication.getName();
```

With the default `MODE_THREADLOCAL` strategy, `SecurityContextHolder` accesses the context placed in the current thread's `ThreadLocal`. When the Servlet filter chain executes on the appropriate thread, Spring Security manages loading/setting/clearing the context per request.

In an imperative test, the following places an `Authentication` directly onto **the thread running the test statement**:

```java
Authentication alice =
        UsernamePasswordAuthenticationToken.authenticated(
                "alice",
                "N/A",
                AuthorityUtils.createAuthorityList("ROLE_USER"));

SecurityContext context =
        SecurityContextHolder.createEmptyContext();
context.setAuthentication(alice);
SecurityContextHolder.setContext(context);

try {
    assertThat(SecurityContextHolder.getContext()
            .getAuthentication()
            .getName()).isEqualTo("alice");
} finally {
    SecurityContextHolder.clearContext();
}
```

This assertion is true for **the current ThreadLocal**. It does not prove that a Reactive publisher carries `alice`.

### 1.2. ReactiveSecurityContextHolder: Subscriber-Bound Model

Spring WebFlux processes requests using `Publisher` chains. One request may execute across multiple threads while belonging to **a single subscription**, or multiple requests may share a few event-loop threads while keeping identities completely isolated.

With Reactor, subscription-scoped data is propagated via `reactor.util.context.Context`. Spring Security uses it to store `Mono<SecurityContext>` and allows reading it via:

```java
Mono<SecurityContext> context =
        ReactiveSecurityContextHolder.getContext();

Mono<String> username =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName);
```

`getContext()` returns **`Mono<SecurityContext>`**, not an immediate `SecurityContext`. Before the publisher is subscribed to, you cannot infer which identity will appear at execution time.

### Diagram of the Two Scopes

```mermaid
flowchart TB
    subgraph TEST["JUnit / imperative thread"]
        T["SecurityContextHolder"] --> TL["ThreadLocal"]
        TL --> A["Authentication: test-thread-user"]
    end

    subgraph REACTIVE["WebFlux / Reactor subscription"]
        R["HTTP request or StepVerifier"] --> S["Subscriber"]
        S --> C["Reactor Context"]
        C --> RS["ReactiveSecurityContextHolder"]
        RS --> B["Authentication: request-user"]
    end

    TL -.- X["No automatic bridge in all cases"]
    C -.- X
```

| Criterion | `SecurityContextHolder` | `ReactiveSecurityContextHolder` |
|---|---|---|
| Lookup key | Current thread | Subscriber/Reactor chain |
| API shape | Synchronous: `SecurityContext` | Reactive: `Mono<SecurityContext>` |
| Default storage | `ThreadLocal` | Reactor `Context` |
| `publishOn` switches thread | ThreadLocal may differ or be empty | Reactor Context continues following the subscriber |
| Best suited for | Servlet and imperative code with a context management contract | WebFlux and `Mono`/`Flux` logic |
| How to set in unit tests | `SecurityContextHolder.setContext(...)` | `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` |
| Common HTTP mocking | `MockMvc` + `user()`/`@WithMockUser` | `WebTestClient` + `mockUser()`/`mockJwt()` |
| What must not be concluded | Because the test thread has `alice`, the WebFlux request also has `alice` | Because Reactive context has `bob`, the test ThreadLocal also has `bob` |

**Do not try to fix the problem using `SecurityContextHolder.MODE_GLOBAL` or `MODE_INHERITABLETHREADLOCAL`.** These strategies do not replace Reactor Context propagation rules and risk mixing identities across concurrent requests/tests.

## 2. Why Cannot Reactive Rely on ThreadLocal?

Suppose a server handles two users, Alice and Bob. An event loop may sequentially run parts of both users' work on the same thread, then perform async I/O and resume on another thread.

```mermaid
sequenceDiagram
    participant A as Request Alice
    participant B as Request Bob
    participant E as Event-loop Thread
    participant P as Parallel Scheduler

    A->>E: Subscription A + Context(alice)
    E->>P: publishOn / continue processing
    B->>E: Subscription B + Context(bob)
    P-->>A: getContext() → alice
    E-->>B: getContext() → bob
```

`ThreadLocal` is not bound to a request, so a value set on thread A is not guaranteed to appear automatically when the chain continues on thread B. Conversely, if code mismanages ThreadLocal, it may accidentally leave behind the previous job's identity on a reused thread.

Reactor `Context` is designed to follow the subscriber chain. Standard Reactor pipeline operators `publishOn`/`subscribeOn` **do not lose Reactor Context**, even when the execution thread changes. However, escaping to a non-Reactor API like `new Thread(...)`, `CompletableFuture.supplyAsync(...)`, or calling `.subscribe()` manually creates an independent subscription that can lose the link without deliberate context propagation.

This leads to two rules:

1. Reactive code needing the current identity should read from `ReactiveSecurityContextHolder` or use the principal passed in by the framework.
2. Reactive test code should put the identity into **the Reactor Context of the subscription/request under test**, rather than only setting `SecurityContextHolder` on the JUnit thread.

## 3. Reading Identity Properly in a Reactive Service

A minimal WebFlux service:

```java
@Service
public class ReactiveIdentityService {

    public Mono<String> currentUsername() {
        return ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .filter(authentication ->
                        authentication != null
                                && authentication.isAuthenticated()
                                && !(authentication
                                    instanceof AnonymousAuthenticationToken))
                .map(Authentication::getName)
                .switchIfEmpty(Mono.error(
                        new AccessDeniedException(
                                "No authenticated user present")));
    }
}
```

Imports:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;
```

When the Reactive context has a valid authentication, the service returns a `Mono<String>` containing the username. When the subscription has no suitable context, the service emits `AccessDeniedException`.

In a real system, endpoint access still needs protection via `SecurityWebFilterChain` and, where applicable, method security. Manually checking `isAuthenticated()` does not replace full authorization logic; `AnonymousAuthenticationToken` must be handled per policy, and other principal types like JWT/OIDC exist.

### Common Mistake: Reading ThreadLocal Inside `Mono`

```java
// Error-prone in WebFlux: which thread's ThreadLocal is running?
public Mono<String> currentUsernameWrong() {
    return Mono.fromSupplier(() ->
            SecurityContextHolder.getContext()
                    .getAuthentication()
                    .getName());
}
```

If the context on the executing thread is empty, the code may throw `NullPointerException`. If the thread is reused and holds stale data, the code even risks reading the wrong identity. A JUnit test accidentally running `Mono.fromSupplier` on the exact thread where `SecurityContextHolder` was set can make this example **look like it works**; when `publishOn` or a real WebFlux request changes scheduling, that assumption breaks down.

### Another Valid Option: Passing the Principal Explicitly

At many endpoints, Spring WebFlux/Spring Security can provide `Principal` or `Authentication` as a parameter or publisher. If a service needs the identity to perform a specific operation, you can pass the already-verified parameter from the controller instead of accessing a global holder:

```java
@GetMapping("/me")
Mono<String> me(Mono<Principal> principal) {
    return principal.map(Principal::getName);
}
```

This makes the dependency explicit and can make testing pure services easier. However, filter/method security policies and resource-level permission checks must still execute properly.

## 4. Unit Testing with StepVerifier: Deliberately Providing Reactor Context

`reactor-test` provides `StepVerifier` to subscribe to publishers and verify results. With the service from section 3, attach Authentication to the Reactor Context at **subscription**:

```java
class ReactiveIdentityServiceTest {

    private final ReactiveIdentityService service =
            new ReactiveIdentityService();

    @Test
    void returnsPrincipalFromReactiveContext() {
        Authentication alice =
                UsernamePasswordAuthenticationToken.authenticated(
                        "alice",
                        "N/A",
                        AuthorityUtils.createAuthorityList(
                                "ROLE_USER"));

        Mono<String> tested =
                service.currentUsername()
                        .contextWrite(
                                ReactiveSecurityContextHolder
                                        .withAuthentication(alice));

        StepVerifier.create(tested)
                .expectNext("alice")
                .verifyComplete();
    }

    @Test
    void missingReactiveContextIsDenied() {
        StepVerifier.create(service.currentUsername())
                .expectError(AccessDeniedException.class)
                .verify();
    }
}
```

Main test imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.access.AccessDeniedException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
```

`contextWrite(ReactiveSecurityContextHolder.withAuthentication(alice))` adds Authentication to the **Reactor Context seen by upstream operators**. The `currentUsername()` publisher is subscribed with a context containing Alice, so it reads `alice` accurately even though the JUnit thread never called `SecurityContextHolder.setContext(...)`.

### 4.1. Setting Context with `withSecurityContext`

If you already have a `SecurityContext`, use:

```java
SecurityContext context = new SecurityContextImpl(alice);

Mono<String> tested =
        service.currentUsername()
                .contextWrite(
                        ReactiveSecurityContextHolder
                                .withSecurityContext(
                                        Mono.just(context)));

StepVerifier.create(tested)
        .expectNext("alice")
        .verifyComplete();
```

`withAuthentication(authentication)` is a convenient shortcut when you only have an `Authentication`. `withSecurityContext(Mono<? extends SecurityContext>)` is appropriate when supplying a custom context publisher.

You can use `StepVerifierOptions` to create an initial Reactor Context instead of appending `.contextWrite(...)` to the publisher:

```java
Context reactorContext =
        ReactiveSecurityContextHolder.withAuthentication(alice);

StepVerifierOptions options =
        StepVerifierOptions.create()
                .withInitialContext(reactorContext);

StepVerifier.create(service.currentUsername(), options)
        .expectNext("alice")
        .verifyComplete();
```

Depending on test style, `contextWrite` is often easier to read because the context is visibly applied directly to the publisher under test.

### 4.2. Is Setting Context at Assembly Time Enough?

Reactor Context is read at **subscription**, not merely at the time the `Mono` variable is constructed:

```java
Mono<String> pipeline = service.currentUsername();
// Not yet executed and has no identity yet.

Mono<String> asAlice =
        pipeline.contextWrite(
                ReactiveSecurityContextHolder
                        .withAuthentication(alice));

StepVerifier.create(asAlice)
        .expectNext("alice")
        .verifyComplete();
```

There is no need to set a `ThreadLocal` before the `Mono<String> pipeline = ...` line. Each subscription can receive a different context; provided the publisher does not hold state improperly, this allows reusing the same logic for multiple users.

## 5. False-Green Tests When Only Setting SecurityContextHolder

The following test creates a principal and puts it into `SecurityContextHolder`:

```java
@Test
void threadLocalAuthenticationDoesNotSupplyReactorContext() {
    Authentication alice =
            UsernamePasswordAuthenticationToken.authenticated(
                    "alice",
                    "N/A",
                    AuthorityUtils.createAuthorityList(
                            "ROLE_USER"));

    SecurityContext imperative =
            SecurityContextHolder.createEmptyContext();
    imperative.setAuthentication(alice);
    SecurityContextHolder.setContext(imperative);

    try {
        // PASS: only proves the JUnit thread has Alice.
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication()
                .getName()).isEqualTo("alice");

        // Service uses ReactiveSecurityContextHolder, and this test
        // does not supply Reactor Context for the subscription.
        StepVerifier.create(service.currentUsername())
                .expectError(AccessDeniedException.class)
                .verify();
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

This example assumes a plain unit test, **with no Spring Test listener actively bridging the test's SecurityContext to Reactor Context**. In a fully configured Spring Security test suite, `ReactorContextTestExecutionListener` can participate to support security test annotations; do not generalize the behavior of the plain unit test above into a claim that `@WithMockUser` never works on WebFlux.

The core issue is not the annotation, but **which data source the application code reads**. If you put Alice on ThreadLocal yet test logic reading Reactor Context, you need an explicit context propagation mechanism or Spring Security-supported annotation/test configuration.

### 5.1. Why Can `block()` Hide Bugs?

A test writing:

```java
SecurityContextHolder.getContext()
        .setAuthentication(alice);

String username = service.currentUsernameWrong().block();
assertThat(username).isEqualTo("alice");
```

can pass because the publisher uses `Mono.fromSupplier` and `.block()` executes immediately on the JUnit thread that has Alice's ThreadLocal. In real WebFlux, code may run after `publishOn`, on a different thread, or interleaved with multiple requests. That makes the test result unrepresentative of real requests.

**Never call `.block()` on a WebFlux application's event loop** to fetch identity or perform I/O. When asserting results in tests, `StepVerifier` explicitly models subscription and terminal signals without accidentally assuming synchronous production execution.

## 6. Creating a Real WebFlux Endpoint to Verify Request Context

A simple example:

```java
@RestController
@RequestMapping("/api/identity")
public class ReactiveIdentityController {

    private final ReactiveIdentityService service;

    public ReactiveIdentityController(
            ReactiveIdentityService service) {
        this.service = service;
    }

    @GetMapping("/me")
    public Mono<String> me() {
        return service.currentUsername();
    }
}
```

WebFlux Security configuration:

```java
@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {

        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers(
                                "/api/identity/me")
                        .authenticated()
                        .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

Basic imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;
```

In production, whether HTTP Basic or form login is enabled depends on the design. The example chooses HTTP Basic so requests without an identity clearly receive `401 Unauthorized` in tests, combined with authorize rules requiring login on the endpoint.

Spring Security WebFlux loads the security context on the server side during request handling via appropriate WebFilters and `ServerSecurityContextRepository`, and places the context into the Reactor chain. Controllers do not manually read `SecurityContextHolder` from ThreadLocal.

## 7. WebTestClient: mockUser Creates Identity for the Reactive Request

With Spring Boot WebFlux already having the beans from section 6, HTTP tests can be written as:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveIdentityHttpIT {

    @Autowired
    WebTestClient client;

    @Test
    void mockUserBelongsToReactiveRequest() {
        client.mutateWith(
                    mockUser("alice").roles("USER"))
                .get()
                .uri("/api/identity/me")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class)
                .isEqualTo("alice");
    }

    @Test
    void anonymousRequestIsRejected() {
        client.get()
                .uri("/api/identity/me")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void anotherRequestUsesItsOwnPrincipal() {
        client.mutateWith(mockUser("bob").roles("USER"))
                .get()
                .uri("/api/identity/me")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class)
                .isEqualTo("bob");
    }
}
```

Static import:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
```

Other imports come from JUnit Jupiter, Spring Boot Test, `org.springframework.test.web.reactive.server.WebTestClient`, and `org.springframework.beans.factory.annotation.Autowired`.

`mockUser("alice")` belongs to `SecurityMockServerConfigurers` and attaches security test support to the corresponding request/server. In a proper setup, it supplies authentication to **the request's Reactor Context**, so `ReactiveIdentityService` returns Alice. `@AutoConfigureWebTestClient` in a Spring Boot WebFlux project typically integrates the test client with the application context; if building the client manually with `WebTestClient.bindToApplicationContext(...)`, apply the `springSecurity()` configurer to the builder before mutating.

### 7.1. If Building WebTestClient Manually

```java
WebTestClient client =
        WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();

client.mutateWith(mockUser("alice"))
        .get()
        .uri("/api/identity/me")
        .exchange()
        .expectStatus().isOk();
```

Import:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;
```

This example assumes `context` is the `ApplicationContext` of a WebFlux application with full security configuration. If binding the client to a standalone controller, the filter chain must be constructed/wired properly; missing Spring Security Test support can cause `.mutateWith(mockUser(...))` not to affect the server as expected.

### 7.2. Do Not Send Mock Context to an External Network Server

`mockUser()`/`mockJwt()` help test **servers bound within the Spring test runtime**. If `WebTestClient` is an HTTP client calling an independent server by URL, mutating `mockUser` on the client side does not generate valid authentication headers or sessions that the remote server understands.

When integration testing over real HTTP, send:

```java
client.get()
        .uri("/api/identity/me")
        .headers(headers ->
                headers.setBearerAuth(signedTestJwt))
        .exchange()
        .expectStatus().isOk();
```

The example above only runs when the server acts as a JWT Resource Server and `signedTestJwt` is signed with a verifiable test key. This is a different test layer from `mockUser`, requiring a real decoder, validators, and authorities converter.

## 8. @WithMockUser in WebFlux Tests: Conditions to Work

`@WithMockUser` is very common in Servlet tests and can also be used in Reactive tests when **Spring Security Test listeners and WebFlux test integration are configured properly**.

Illustrative example:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class AnnotationBasedReactiveIT {

    @Autowired
    WebTestClient client;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void annotationCanProvideMockAuthentication() {
        client.get()
                .uri("/api/identity/me")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class)
                .isEqualTo("alice");
    }
}
```

In a standard Spring Security Test setup, `WithSecurityContextTestExecutionListener` prepares the security context for the test, and `ReactorContextTestExecutionListener` supports Reactor context when needed. However, `@WithMockUser` placing a value in `SecurityContextHolder` on **the test thread** does not mean every publisher or standalone HTTP server automatically receives the same identity. Annotation/listener setup, client binding, and subscription timing still govern the effective scope.

When a test wants to demonstrate which principal a **specific request** has, `.mutateWith(mockUser("..."))` is often clearer:

```java
client.mutateWith(mockUser("alice")).get()
        .uri("/api/identity/me")
        .exchange()
        .expectStatus().isOk();

client.mutateWith(mockUser("bob")).get()
        .uri("/api/identity/me")
        .exchange()
        .expectStatus().isOk();
```

If only testing a service publisher, `.contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` is the clearest approach and most independent of the HTTP test framework.

### Why Not Use a ThreadLocal Assertion to Test a WebFlux Request?

Example test with the annotation:

```java
@WithMockUser(username = "alice")
@Test
void wrongEvidence() {
    assertThat(
            SecurityContextHolder.getContext()
                    .getAuthentication()
                    .getName()
    ).isEqualTo("alice");
}
```

This test only proves **the test environment/JUnit thread** was prepared by the listener per the annotation. It never calls the WebFlux controller, SecurityWebFilterChain, or Reactor publisher. Assert HTTP results with `WebTestClient`, or execute the publisher using `StepVerifier` with Reactor Context to prove the identity is consumed in the right place.

## 9. ContextWrite, Operator Ordering, and Subscription

Reactor Context propagates from **the subscriber upstream toward earlier operators** at subscription time. Therefore, a proper `.contextWrite(...)` placement lies **downstream** of the publisher that needs to read the context in the chain:

```java
Mono<String> username =
        ReactiveSecurityContextHolder.getContext()
                .map(ctx ->
                        ctx.getAuthentication().getName());

StepVerifier.create(
            username.contextWrite(
                    ReactiveSecurityContextHolder
                            .withAuthentication(alice)))
        .expectNext("alice")
        .verifyComplete();
```

A setup placed too early on another branch, or on an independent publisher that is not a context ancestor of the reading segment, can prevent the test from seeing the authentication. In complex pipelines, place `.contextWrite(...)` at the subscription boundary under test or use `StepVerifierOptions.withInitialContext(...)` so it is clear which entire chain receives the context.

### 9.1. Context Exists Only When There Is a Subscriber

```java
Mono<String> description =
        service.currentUsername()
                .map(name -> "Hello " + name);

// No concrete request/user yet here.
```

You must subscribe (via `StepVerifier`, `WebTestClient`, or a real subscriber) with the appropriate Reactor Context in order to read the identity. Constructing a `Mono` variable outside a test method does not permanently bind it to whichever user happens to be in `SecurityContextHolder` at construction time.

### 9.2. Two Subscribers Can Use Two Identities on the Same Logic

```java
Authentication alice = auth("alice");
Authentication bob = auth("bob");

Mono<String> logic = service.currentUsername();

Mono<String> asAlice = logic.contextWrite(
        ReactiveSecurityContextHolder
                .withAuthentication(alice));

Mono<String> asBob = logic.contextWrite(
        ReactiveSecurityContextHolder
                .withAuthentication(bob));

StepVerifier.create(Flux.merge(asAlice, asBob).collectList())
        .assertNext(names -> assertThat(names)
                .containsExactlyInAnyOrder("alice", "bob"))
        .verifyComplete();
```

`auth(...)` is a test helper:

```java
private Authentication auth(String username) {
    return UsernamePasswordAuthenticationToken.authenticated(
            username,
            "N/A",
            AuthorityUtils.createAuthorityList("ROLE_USER"));
}
```

The two child publishers receive separate contexts. The outcome should not depend on scheduler execution order. `containsExactlyInAnyOrder` is appropriate because `Flux.merge` does not guarantee a fixed output order.

### 9.3. publishOn Is Not a Reason to Abandon Reactor Context

```java
Mono<String> result =
        Mono.just("start")
                .publishOn(Schedulers.parallel())
                .flatMap(ignored ->
                        service.currentUsername())
                .contextWrite(
                        ReactiveSecurityContextHolder
                                .withAuthentication(alice));

StepVerifier.create(result)
        .expectNext("alice")
        .verifyComplete();
```

Even though `publishOn` switches the thread running the downstream segment, Reactor Context stays bound to the subscriber. If changed to code reading `SecurityContextHolder` inside `flatMap`, you may see `null` or an unexpected value depending on the ThreadLocal on the new thread.

## 10. Boundaries Where Context Is Lost and How to Handle Them

Reactive context is not automatically propagated to **every** Java asynchronous mechanism:

```java
// Unsafe design: unclear which ThreadLocal or Reactor Context
// is visible inside CompletableFuture.
return Mono.fromFuture(
        CompletableFuture.supplyAsync(() ->
                SecurityContextHolder.getContext()
                        .getAuthentication()
                        .getName()));
```

If you must call an imperative library in WebFlux, read the identity **inside the publisher attached to Reactor Context** and pass the value explicitly:

```java
public Mono<String> loadReport() {
    return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName)
            .flatMap(username ->
                    Mono.fromCallable(() ->
                            blockingReportClient.loadFor(username))
                        .subscribeOn(
                                Schedulers.boundedElastic()));
}
```

`blockingReportClient` is a hypothetical collaborator; placing the blocking call on `boundedElastic` avoids blocking the event loop. The key is **passing `username` retrieved from the subscription's proper authentication** into the imperative boundary, rather than asking that boundary to guess a worker thread's ThreadLocal.

Scenarios to inspect carefully:

| Scenario | Reactor Context in Chain? | How to Clarify |
|---|---|---|
| Normal Reactor `map`/`flatMap` | Yes, within chain/subscriber scope | Read with `ReactiveSecurityContextHolder` |
| Reactor `publishOn`/`subscribeOn` | Yes, within standard chain | Do not use ThreadLocal as the identity source |
| `Mono.defer`/`deferContextual` in chain | Yes, if subscriber is given context | Use `contextWrite`/StepVerifier when testing |
| Manual `new Thread(...)` | Not guaranteed | Pass principal/ID deliberately |
| `CompletableFuture.supplyAsync` outside Reactor | Not guaranteed | Pass data or use a controlled bridge |
| Calling `.subscribe()` detached from service | Creates an independent subscription, may lose correlation | Compose chain with `flatMap`, return `Mono`/`Flux` to caller |
| Calling `.block()` on WebFlux event loop | May fail blocking checks or create hard-to-control boundaries | Use reactive pipelines, test with StepVerifier |
| Using another `Context` with colliding/overwritten keys | May alter the effective context | Scope keys per contract, avoid modifying Security keys without reason |
| Using framework with automatic context propagation | Depends on configuration and version | Explicitly test propagation behavior, do not assume ThreadLocal is always synced |

Automatic context propagation in Reactor/Micrometer can help bridge certain ThreadLocals across Context under configured conditions. It **does not make `SecurityContextHolder` and `ReactiveSecurityContextHolder` the same API**, nor does it allow bypassing `SecurityWebFilterChain` and request boundaries.

## 11. Mocked JWT/OIDC in WebFlux: Still Must Flow Through Reactive Context

When a WebFlux application receives JWTs as an OAuth2 Resource Server, quick tests can supply a mocked JWT:

```java
client.mutateWith(
            mockJwt()
                .jwt(jwt -> jwt
                    .subject("alice")
                    .claim("tenant_id", "tenant-a"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reports.read")))
        .get()
        .uri("/api/identity/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("alice");
```

Static import:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;
```

This test verifies **how WebFlux uses the mocked JWT Authentication** and authorities attached to Reactor Context. It does not test JWT signature verification, issuer/audience, or the real decoder.

Similarly, a WebFlux application with OAuth2/OIDC login can use:

```java
client.mutateWith(
            mockOidcLogin()
                .idToken(token ->
                    token.claim("sub", "alice")))
        .get()
        .uri("/api/identity/me")
        .exchange()
        .expectStatus().isOk();
```

Or `mockOAuth2Login()` when only an OAuth2 principal is needed. They construct principals to test application logic, without performing network redirects/logins. Testing real signatures/validators requires sending a real signed Bearer JWT over HTTP with `ReactiveJwtDecoder` and production validators/converters.

### 11.1. Authorities and Identity Are Two Different Aspects

In `JwtAuthenticationToken`, `getName()` typically reads the subject or principal claim per the converter. Authorities can come from scopes and role mappings, such as `SCOPE_reports.read`. A test asserting only that username is `alice` can still miss a converter dropping permissions.

When both identity and authorization need testing:

1. Call the principal-reading endpoint with a mock JWT having `sub=alice`.
2. Call the protected endpoint requiring `SCOPE_reports.read` with a JWT having the read scope and one missing it.
3. Verify `200`/`403` responses per rules.
4. When proving the production converter, send a **real signed JWT** and assert how raw claims become authorities via the real `ReactiveJwtDecoder`/converter.
5. For APIs reading/writing private data, add checks ensuring no horizontal privilege escalation and no DB changes even when status is denied.

Do not equate `@WithMockUser(roles="ADMIN")` on a request test with the scopes of an access token used to call external APIs.

## 12. WebFlux SecurityContextRepository and Preserving Identity Across Requests

In WebFlux, `ServerSecurityContextRepository` determines how `SecurityContext` is loaded/saved at the request boundary. The storage policy may use a web session or remain stateless depending on the authentication mechanism.

A WebFlux application using login/session:

- The login request authenticates successfully.
- The security context is saved according to repository configuration.
- A subsequent request with the matching session/cookie loads the context and attaches it to the Reactor chain.

A stateless Bearer API:

- Each request carries a Bearer token.
- The filter verifies the token, builds an authentication, and puts it into the Reactor chain.
- A subsequent request without a token must not be considered authenticated merely because a ThreadLocal once held an identity.

Therefore, there are **two independent tests**:

| Purpose | Required Test |
|---|---|
| Reading identity within **one** request | `WebTestClient.mutateWith(mockUser(...))` + endpoint assertions |
| Saving/restoring login/session **across multiple** requests | Run login flow or HTTP Basic/session per real config, retain cookie/session, verify subsequent request |

Mocking a user on a single request test is usually not evidence of session persistence or the login flow. If a test re-attaches `mockUser("alice")` to **every** request, a green test does not prove the server ever saved the authentication.

In session-based tests, keep the second request **free of mock security mutations**, carrying only the valid session cookie or session binding from the first request. For stateless APIs, send a second request without Bearer and confirm it is rejected.

## 13. How to Debug When Reactive Context Is Empty

When `ReactiveSecurityContextHolder.getContext()` does not return an authentication, check in order:

1. **Right application type?** WebFlux uses `SecurityWebFilterChain`; MVC/Servlet uses `SecurityFilterChain`. Do not wire Servlet config and assume it protects WebFlux.
2. **Is the test checking a request or a service publisher?** For direct services, use `contextWrite(...)`; for Reactive HTTP, use `WebTestClient` bound with Spring Security.
3. **Did you apply `.apply(springSecurity())`?** Pay special attention when constructing `WebTestClient` manually instead of using Boot auto-configuration.
4. **Is Reactive code using `SecurityContextHolder`?** Switch to `ReactiveSecurityContextHolder` or inject the principal at the proper boundary.
5. **Is the context attached to the right subscription?** Check that `.contextWrite(...)` sits on the chain that `StepVerifier` actually subscribes to.
6. **Is the flow detached via `.subscribe()` or `CompletableFuture`?** Recompose with `flatMap` or pass identity explicitly when leaving Reactor.
7. **Is another filter chain matching the URL?** Check `securityMatcher`/ordering and actual matchers in Spring Security WebFlux.
8. **Does the error happen only with `publishOn`?** The code likely depends on ThreadLocal; standard Reactor Context survives scheduler thread switches.
9. **Are parallel tests leaking a global SecurityContextHolder?** Clean ThreadLocal and avoid global mode; each subscription needs its own context.
10. **Are too many security beans mocked?** Mocking filters/services/authentication managers can make tests pass while production requests go unauthenticated.

### Controlled Diagnostic Logging

In a test environment, you can log **only the principal name or Authentication type**, avoiding logging sensitive tokens and claims:

```java
Mono<String> identity =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .doOnNext(authentication ->
                        log.debug("auth type={}, name={}",
                                authentication.getClass()
                                        .getSimpleName(),
                                authentication.getName()))
                .map(Authentication::getName);
```

Do not rely on logging `SecurityContextHolder.getContext()` on the JUnit thread to determine a request's identity. For deep debugging, you may log the request/subscription correlation ID and operator location, while avoiding printing access tokens, session IDs, or unnecessary user info.

## 14. Boundary-Accurate Testing Matrix

| Case | Test Setup | What to Assert | Bug Detected |
|---|---|---|---|
| S1: Service with Alice context | `StepVerifier` + `withAuthentication(alice)` | `alice` | Service reading wrong identity source |
| S2: Service missing context | `StepVerifier` without context | `AccessDeniedException` | Service silently allowing anonymous through |
| S3: Test thread has Alice yet Reactor does not | Set `SecurityContextHolder`, do not supply Reactive context (unit test without listener) | Service is still denied | Mixing ThreadLocal with subscriber context |
| S4: Publisher switches scheduler | `publishOn(parallel)` + Alice contextWrite | `alice` | Code coupled to execution thread |
| S5: Two subscribers | `Flux.merge` with separate Alice/Bob contexts | Receives both Alice and Bob | Using shared mutable global identity |
| H1: HTTP mock user Alice | `WebTestClient.mutateWith(mockUser("alice"))` | `200`, body Alice | WebFlux security test context |
| H2: HTTP anonymous | No mock user and no credentials | `401` with HTTP Basic config | Route protection |
| H3: HTTP mock JWT missing scope | `mockJwt()` missing required authority | `403` on scope-ruled endpoint | HTTP authorization |
| H4: Real signed JWT with wrong issuer | Bearer header + real `ReactiveJwtDecoder` | `401` | Token validator |
| H5: Session login | Login request followed by second request using only session | User remains recognized | Repository/session persistence |
| H6: Stateless API | Next request without Bearer | `401` | No auth leakage across requests |
| H7: No horizontal privilege escalation | User A reads/edits User B's ID | Denied and DB unchanged | Real data authorization |

Always include **positive controls** for negative cases. For instance, when testing missing scope returning `403`, also test a JWT with the exact scope returning `200`; otherwise the route might always be blocked for another reason. When testing a subscriber without context being denied, include a test with context returning the expected username.

## 15. Practice Exercises with Suggested Answers

### Exercise 1 — Find the Bug in the Test

Consider the code:

```java
@Test
void shouldSeeAlice() {
    SecurityContextHolder.getContext()
            .setAuthentication(auth("alice"));

    assertThat(service.currentUsernameWrong().block())
            .isEqualTo("alice");
}
```

**Question:** What does the test above prove? Does it test Reactive Security Context?

**Answer:** It only proves that a publisher written using `SecurityContextHolder` read ThreadLocal on the execution thread during `.block()`. It does not test how WebFlux carries authentication via Reactor Context. Fix the service to read `ReactiveSecurityContextHolder`, then use `StepVerifier` with `.contextWrite(withAuthentication(...))`.

### Exercise 2 — Switch Threads Without Changing Identity

Write the test:

```java
Mono<String> result =
        service.currentUsername()
                .publishOn(Schedulers.parallel())
                .contextWrite(
                        ReactiveSecurityContextHolder
                                .withAuthentication(
                                        auth("alice")));

StepVerifier.create(result)
        .expectNext("alice")
        .verifyComplete();
```

**Question:** Does `publishOn` lose Alice's context?

**Answer:** No, in a standard Reactor pipeline; `Reactor Context` belongs to the subscriber, so it remains readable by operators in scope. If the code used ThreadLocal instead, the result could fail when the scheduler switches threads.

### Exercise 3 — WebTestClient and Mock JWT

An endpoint requires scope `reports.read`. Write two tests:

```java
// Positive case: mock JWT has read scope.
client.mutateWith(
            mockJwt().authorities(
                    new SimpleGrantedAuthority(
                            "SCOPE_reports.read")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();

// Negative case: mock JWT lacks read scope.
client.mutateWith(
            mockJwt().authorities(
                    new SimpleGrantedAuthority(
                            "SCOPE_reports.export")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isForbidden();
```

These run when the corresponding WebFlux endpoint/configuration exists. Both tests measure **authorization from prepared authorities**; to prove signature, issuer/audience, or the production JWT converter, add a test with a real signed Bearer token.

### Exercise 4 — Two Requests Must Not Share Identity

A WebFlux test needs to check Alice and Bob sequentially. Use two requests with two different `mockUser`s and assert the response content. Then issue a request **without authentication** and assert it is denied. If the server returns Alice/Bob for the anonymous request, review `SecurityContextRepository` management, session cookies, caching, or shared state leaks.

### Exercise 5 — Real Data Authorization

Add an API `GET /api/documents/{id}`. Create documents for Alice and Bob in the test database, then call Bob's ID using `mockUser("alice")`. Verify:

- Rejected status per contract (`403` or `404`).
- Response contains none of Bob's secret content/metadata.
- Repository queries and real services check owner/tenant.
- A request to the same URL with `mockUser("bob")` succeeds.
- If there is a write operation, assert DB/events remain unchanged when the request is denied.

**Key point:** Reactive context supplies identity, while **object-level authorization** must be enforced by the application and tested separately.

## 16. Reference Documentation

- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): method security mechanisms on Reactive Publishers and Reactor Context.
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and how WebFlux requests are protected.
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): `WebTestClient`, `springSecurity()`, and security test configurers.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt`, `mockOAuth2Login`, `mockOidcLogin`, and mocked security contexts.
- [Spring Security API — ReactiveSecurityContextHolder](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/core/context/ReactiveSecurityContextHolder.html): `getContext`, `withAuthentication`, `withSecurityContext`.
- [Project Reactor — Adding a Context to a Reactive Sequence](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): semantics of Reactor `Context`, `contextWrite`, and subscribers.

To test Reactive identity reliably, clarify **who supplies the authentication**, **which subscription/request it is attached to**, and **where code reads it from**. Reading `SecurityContextHolder` on the JUnit thread only observes the test's ThreadLocal; reading `ReactiveSecurityContextHolder` inside `Mono`/`Flux` tests the reactive context. `StepVerifier` and `WebTestClient` allow supplying and observing that exact context; authorization rules and real tokens still need verification through the appropriate filter/validator/resource layers.
