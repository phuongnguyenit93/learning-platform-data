# Reactor Context Differs from ThreadLocal Inheritance

A subtle testing bug in asynchronous applications occurs when the initial request is authenticated, yet once work moves to another execution thread, code reading `SecurityContext` receives `null`, an anonymous user, or even the previous request's identity. The bug is even easier to overlook when tests run synchronously on a single thread.

In the **Asynchronous Execution and Context** chapter of the `SPRING_SECURITY_TESTING` module, we must distinguish two models for **storing and propagating security context**:

- In **Servlet/imperative**, `SecurityContextHolder` defaults to `ThreadLocal`. When work runs on another thread, the context does not appear automatically unless an appropriate propagation mechanism is present. `InheritableThreadLocal` is an option based on **thread-creation relationships**, not a general solution for thread pools.
- In **WebFlux/Reactive**, `ReactiveSecurityContextHolder` uses **Reactor Context bound to the subscriber/subscription**. It travels along the reactive chain through compliant operators rather than depending on a fixed Java thread. `contextWrite(...)` and subscription timing determine what context upstream operators see.

Both models serve the same goal — making the authenticated identity available wherever security decisions are made — yet they are **not equivalent** and cannot substitute for each other merely by switching threads or adding test annotations.

This lesson uses Java, Spring Security Test, `MockMvc`, `WebTestClient`, `StepVerifier`, and executor examples to demonstrate the difference. No real OAuth2/OIDC infrastructure is needed: the focus is how an **existing authentication** is propagated and observed in asynchronous code.

## 1. A Real-World Scenario: Right Identity in the Controller, Wrong Identity in the Service

Suppose a `GET /api/whoami` API returns the current user's name. Inside the request handler, Spring Security has already authenticated Alice.

In Servlet:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

String name = authentication.getName(); // "alice"
```

If the service spawns another task itself:

```java
CompletableFuture.supplyAsync(() -> {
    Authentication current =
        SecurityContextHolder.getContext().getAuthentication();

    return current == null ? "missing" : current.getName();
});
```

Without explicit context propagation, code inside the task typically sees **no authentication** because the task runs on a different thread. You must not assume the context follows the task just because the initial request was logged in.

In WebFlux, attempting to read `SecurityContextHolder.getContext()` as in the Servlet snippet above is also the wrong choice. A `Mono`/`Flux` chain can execute across different threads, whereas Spring Security Reactive organizes context through `Reactor Context`:

```java
Mono<String> name = ReactiveSecurityContextHolder
    .getContext()
    .flatMap(ctx ->
        Mono.justOrEmpty(ctx.getAuthentication()))
    .map(Authentication::getName);
```

This second style executes only when a subscriber subscribes to the publisher within the corresponding reactive context.

### Lesson Objectives

After this lesson, you will be able to:

1. Explain why `ThreadLocal`, `InheritableThreadLocal`, and `Reactor Context` have different lifecycles.
2. Write tests proving a `Mono` subscribed under two different contexts does not share identity.
3. Use `ReactiveSecurityContextHolder.withAuthentication(...)` and `StepVerifier` to test Reactive services.
4. Use `WebTestClient` with `mockUser()` to verify WebFlux controllers and filter chains receive the right authentication, while understanding the helper's limits.
5. Know when `DelegatingSecurityContextExecutor` is needed for Servlet/imperative async and why `MODE_INHERITABLETHREADLOCAL` should not be used to fix arbitrary async bugs.
6. Design tests preventing context leakage across requests/subscriptions and distinguish context bugs from authorization bugs.

## 2. How Does SecurityContextHolder's ThreadLocal Work?

In the imperative model, `SecurityContextHolder` provides a static API:

```java
SecurityContext context = SecurityContextHolder.getContext();
Authentication authentication = context.getAuthentication();
```

The common default strategy for `SecurityContextHolder` is `MODE_THREADLOCAL`. A thread can hold its own `SecurityContext` throughout request handling. Spring Security Servlet sets up and prevents leaks of context through filters and manages its lifecycle per configuration.

This model is easy to picture:

```text
Thread A (handling Alice)
    ThreadLocal[A] -> SecurityContext(Alice)

Thread B (handling Bob)
    ThreadLocal[B] -> SecurityContext(Bob)

Thread C (async task)
    ThreadLocal[C] -> typically no Authentication
```

Even if A calls a method that schedules a task on C, `ThreadLocal[A]` is **not automatically copied** to `ThreadLocal[C]`.

### 2.1. InheritableThreadLocal Inherits at Thread Creation Time

Java provides `InheritableThreadLocal`. When a **child thread is created**, the child thread can receive an initial value from the parent thread. Spring Security offers `SecurityContextHolder.MODE_INHERITABLETHREADLOCAL`.

However, this mechanism has critical limitations:

- Values are inherited upon **thread creation**, not per job submitted to a pool.
- Thread pools typically create or reuse threads before Alice's or Bob's requests start; tasks on a thread pool do not have the intuitive "brand-new child thread of the request" relationship.
- If a long-lived thread receives a context at the wrong moment, it can retain the wrong context for future tasks unless lifecycle cleanup is handled strictly.
- Changing `SecurityContextHolder`'s strategy is a **JVM-wide global change**; doing so in parallel tests or other applications can cause unpredictable side effects.

Therefore, **do not use `MODE_INHERITABLETHREADLOCAL` as a default patch** for `@Async`, `ExecutorService`, `CompletableFuture`, or thread pools.

Pure Java example showing the "inherit at thread creation" property:

```java
import java.util.concurrent.atomic.AtomicReference;

InheritableThreadLocal<String> inherited =
    new InheritableThreadLocal<>();

inherited.set("alice");
AtomicReference<String> childSaw = new AtomicReference<>();

Thread child = new Thread(
    () -> childSaw.set(inherited.get())
);
child.start();
child.join();

assertThat(childSaw.get()).isEqualTo("alice");
inherited.remove();
```

This result only proves Java passed a value **when creating a child thread**. It does **not** prove regular `ThreadLocal` works that way, and offers no guarantee of the same result when submitting multiple requests to an executor sharing pre-existing threads.

### 2.2. Why Are Thread Pools Easy to Misunderstand?

A thread pool can run sequentially:

```text
Request Alice -> submit(task A) ─┐
                                 ├-> Worker-1 (long-lived)
Request Bob   -> submit(task B) ─┘

Task A needs Alice, task B needs Bob.
```

Here, `Worker-1` does not become a fresh child thread for each request. If task A leaves Alice's context on the shared thread, task B risks reading Alice by mistake. Conversely, if the thread pool has no context, both tasks see missing authentication.

This is a **per-task context propagation and cleanup** problem, not simply turning on "ThreadLocal inheritance".

## 3. Reactor Context: Context Belongs to the Subscription, Not the Thread

Reactor provides `reactor.util.context.Context` and `ContextView`. Instead of "holding a per-thread global variable", Reactor passes contextual data when a **subscriber subscribes** to a `Mono` or `Flux`.

Essential properties:

- `Context` acts as an immutable key–value structure by usage: calling `put(...)` yields a new context rather than mutating a shared mutable map.
- Context flows from the **downstream subscriber up to upstream operators** at subscription assembly time; `contextWrite(...)` modifies the context visible to **upstream** operators.
- Operators like `publishOn(...)` or `subscribeOn(...)` can switch execution threads, yet switching threads itself does not mean losing Reactor Context.
- A single publisher can be subscribed to multiple times. Each subscription can carry a **different** context.
- Reactor Context does not automatically flow into a `Runnable` pushed to an out-of-pipeline executor or a detached `subscribe()` where you did not propagate context.

### 3.1. A Non-Security Example to Understand Context

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

Mono<String> requestId = Mono.deferContextual(context ->
    Mono.just(context.getOrDefault("traceId", "unknown"))
);

StepVerifier.create(
        requestId
            .publishOn(Schedulers.parallel())
            .contextWrite(Context.of("traceId", "trace-42"))
    )
    .expectNext("trace-42")
    .verifyComplete();
```

`Mono.deferContextual(...)` reads `ContextView` when subscription occurs. `contextWrite(...)` attaches `traceId` for upstream operators. Despite `publishOn(Schedulers.parallel())`, the test does not rely on the current thread holding a matching `ThreadLocal<String>`.

This is ordinary contextual data, **not authentication**. Do not use an arbitrary key like `"user"` and treat it as a trusted `SecurityContext`; Spring Security provides dedicated APIs to place authentication results into Reactor Context.

### 3.2. Why Do We Say contextWrite Affects Upstream?

Consider this expression:

```java
Mono<String> seen = Mono.deferContextual(ctx ->
        Mono.just(ctx.getOrDefault("key", "missing")))
    .contextWrite(ctx -> ctx.put("key", "inner"))
    .contextWrite(ctx -> ctx.put("key", "outer"));

StepVerifier.create(seen)
    .expectNext("inner")
    .verifyComplete();
```

The context-reading operator at the top of the pipeline sees the modification from the `contextWrite` closer to it upstream, so it receives `"inner"`. Underneath, each subscription builds its own context chain. Having `contextWrite` appear near the bottom of the code does not mean it "runs last" in terms of data visibility.

**Implication for Security tests:** Place `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` on the exact publisher/chain you intend to test; if you branch off to an independently subscribed publisher, nothing guarantees both subscriptions share the same context.

## 4. How Does ReactiveSecurityContextHolder Store Authentication?

Spring Security Reactive provides `ReactiveSecurityContextHolder`, with commonly used APIs:

| API | Role |
| --- | --- |
| `ReactiveSecurityContextHolder.getContext()` | Returns `Mono<SecurityContext>` from Reactor Context on subscribe |
| `ReactiveSecurityContextHolder.withAuthentication(authentication)` | Builds a Reactor `Context` carrying the supplied authentication |
| `ReactiveSecurityContextHolder.withSecurityContext(Mono<SecurityContext>)` | Builds context from a `Mono<SecurityContext>` |
| `ReactiveSecurityContextHolder.clearContext()` | Creates a context modifier function to clear security context in a relevant branch |

In a real WebFlux flow, a security web filter extracts authentication info from the request/repository, applies the configured authentication mechanism, and builds the context used for the reactive chain. Operators reading via `ReactiveSecurityContextHolder.getContext()` observe the current subscription's context.

`ReactiveSecurityContextHolder.getContext()` is **not** a synchronous call equivalent to `SecurityContextHolder.getContext()`. It returns a `Mono`: data is read only during subscription.

### 4.1. Service Reading Username the Reactive Way

```java
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class CurrentUserService {

    Mono<String> currentName() {
        return ReactiveSecurityContextHolder.getContext()
            .flatMap(ctx ->
                Mono.justOrEmpty(ctx.getAuthentication()))
            .filter(authentication ->
                authentication.isAuthenticated()
                && !(authentication
                    instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName)
            .defaultIfEmpty("anonymous");
    }
}
```

Two important notes:

1. `Authentication.isAuthenticated()` is not enough to exclude every anonymous token type, because `AnonymousAuthenticationToken` can return `true` for that flag. Therefore, the example checks the token type as well; Spring Security's real authorization policies use dedicated voter/authorization manager mechanisms to distinguish anonymous users.
2. `defaultIfEmpty("anonymous")` is merely a data-representation choice for the demo. It does not let anonymous callers access endpoints protected by `authenticated()`, because the authorization filter can reject the request **before calling the controller**.

If the service method strictly requires authentication, you can leave the pipeline empty or return an appropriate business error rather than emitting `"anonymous"`. The choice should follow the application's contract.

## 5. Unit Testing ReactiveSecurityContextHolder with StepVerifier

This is the clearest place to verify that a publisher receives authentication from the subscriber context. Neither `WebTestClient` nor an HTTP server is needed when the target is just the service.

Use JUnit Jupiter, Spring Security, and `reactor-test`. In a Spring Boot project, `spring-boot-starter-test` normally supplies the needed test dependencies; check actual dependencies when extracting standalone tests.

### 5.1. Creating a Pre-Authenticated Authentication in a Fixture

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

import reactor.test.StepVerifier;

class CurrentUserServiceTest {

    private final CurrentUserService service =
        new CurrentUserService();

    private static Authentication user(String username) {
        return UsernamePasswordAuthenticationToken.authenticated(
            username,
            "not-a-real-password",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );
    }

    @Test
    void userIsReadFromReactorContext() {
        StepVerifier.create(
                service.currentName()
                    .contextWrite(
                        ReactiveSecurityContextHolder.withAuthentication(
                            user("alice")
                        )
                    )
            )
            .expectNext("alice")
            .verifyComplete();
    }
}
```

`UsernamePasswordAuthenticationToken.authenticated(...)` in tests constructs an authentication **already marked as authenticated**. This test verifies the service reads context properly; **it does not prove Alice's password was checked by an HTTP filter or authentication provider**. When you need to test password verification, go through the real authentication mechanism with a request and valid credentials.

### 5.2. Two Subscriptions Must See Two Different Users

You can subscribe to the same **logical publisher** with two contexts:

```java
@Test
void onePublisherCanBeSubscribedWithDifferentIdentities() {
    Mono<String> source = service.currentName();

    StepVerifier.create(source.contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                user("alice")
            )
        ))
        .expectNext("alice")
        .verifyComplete();

    StepVerifier.create(source.contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                user("bob")
            )
        ))
        .expectNext("bob")
        .verifyComplete();

    StepVerifier.create(source)
        .expectNext("anonymous")
        .verifyComplete();
}
```

Add `import reactor.core.publisher.Mono;`. This test demonstrates an essential property: **the publisher has no "last user" sitting in a shared ThreadLocal**. Each subscription reads the data supplied by its own subscriber.

Subscribing a third time with no authentication and getting `anonymous` is also a baseline check against identity leakage across test runs.

### 5.3. Two Subscribers Operating Concurrently

Another independent check is combining two publishers with separate contexts:

```java
@Test
void separateSubscribersDoNotShareAuthentication() {
    Mono<String> alice = service.currentName()
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                user("alice")
            )
        );

    Mono<String> bob = service.currentName()
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                user("bob")
            )
        );

    StepVerifier.create(Mono.zip(alice, bob))
        .expectNextMatches(names ->
            names.getT1().equals("alice")
            && names.getT2().equals("bob"))
        .verifyComplete();
}
```

If code accidentally reads a static value shared across requests, this test can catch the wrong output. Still, a simple zip test does not replace stress or load testing when a real application involves caching and complex thread scheduling.

## 6. Switching Schedulers Does Not Mean Losing Reactor Context

A common misconception: "Running on a different thread guarantees Reactor Security Context is lost." In a **properly composed reactive chain**, that is false. Reactor Context travels with the subscription and can be present when upstream operators execute on a different scheduler.

Example:

```java
import reactor.core.scheduler.Schedulers;

@Test
void authenticationSurvivesSchedulerSwitchInSameChain() {
    Mono<String> pipeline = Mono.defer(
            () -> service.currentName())
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel());

    StepVerifier.create(
            pipeline.contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    user("alice")
                )
            )
        )
        .expectNext("alice")
        .verifyComplete();
}
```

Here, `subscribeOn(...)` and `publishOn(...)` can change which threads execute operators, yet the service is still subscribed within a context containing Alice. The decisive point is that **the chain remains continuous and subscriber context is propagated properly**.

Do not create your own ThreadLocal and expect it to behave that way. Likewise, do not force all async logic onto `Schedulers.boundedElastic()` to "fix" security errors; doing so can mask where context is genuinely lost.

### 6.1. What Can Prevent Context from Reaching New Work?

Hazardous boundaries include:

- Calling `publisher.subscribe()` manually inside a controller/service, creating an independent subscription and returning a different publisher. Request context may not propagate as expected.
- Calling `CompletableFuture.supplyAsync(...)` or `executor.execute(...)` and reading `SecurityContextHolder` inside the task when identity existed only in Reactor Context.
- Passing data into callbacks of non-Reactor libraries without an appropriate context propagation mechanism.
- Calling `block()` mid-reactive-chain to extract a value and continue imperative processing, especially on an event-loop.
- Storing `Authentication` in a static field or singleton, allowing requests to share or overwrite security data.

This does not mean **every** call to an external API loses Reactor Context: a library may support context propagation integration. However, having a `ThreadLocal` populated at one moment is never enough to prove another subscription automatically carries the right context.

### 6.2. Why Should You Not Call subscribe() Inside a Service?

Anti-pattern:

```java
void startWork() {
    service.currentName()
        .subscribe(name -> sendAudit(name));
}
```

This method returns immediately and creates a detached subscription. The caller cannot easily control completion, errors, cancellation, or context for the work. Instead, return the publisher and let the caller compose:

```java
Mono<Void> auditCurrentUser() {
    return service.currentName()
        .flatMap(name -> sendAuditReactive(name));
}
```

If `sendAuditReactive(name)` returns `Mono<Void>`, the caller can write:

```java
return auditCurrentUser()
    .then(responsePublisher);
```

Composing keeps the work inside a reactive chain with clearer lifecycle and context boundaries. If you truly need fire-and-forget, define the background job's context boundary, error handling, and ownership explicitly instead of relying on the request context staying alive forever.

## 7. Testing WebFlux HTTP with WebTestClient

Unit tests with `StepVerifier` prove the service understands Reactor Context. Yet they do not prove WebFlux web filters and controllers set/read context properly when handling an HTTP request.

To test the full path **WebFlux request → SecurityWebFilterChain → handler → ReactiveSecurityContextHolder**, use `WebTestClient.bindToApplicationContext(...)` combined with `SecurityMockServerConfigurers.springSecurity()`.

### 7.1. SecurityWebFilterChain and Test Users

For a self-contained example, create a Spring Boot WebFlux application with dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
}
```

Sample configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class WebFluxContextSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    MapReactiveUserDetailsService users(PasswordEncoder encoder) {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password(encoder.encode("correct-test-password"))
                .roles("USER")
                .build()
        );
    }
}
```

In production, user/credential lists must come from an appropriate source and be securely managed. The hardcoded values above are only illustrative fixtures. If an application defines multiple `SecurityWebFilterChain` beans, tests must hit endpoints matching the intended chain.

### 7.2. Handler Using Reactor Context

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ContextDemoController {

    private final CurrentUserService service;

    ContextDemoController(CurrentUserService service) {
        this.service = service;
    }

    @GetMapping("/api/whoami")
    Mono<Map<String, String>> whoami() {
        return service.currentName()
            .map(name -> Map.of("name", name));
    }

    @GetMapping("/public/context")
    Mono<String> publicContext() {
        return service.currentName();
    }
}
```

The `/api/whoami` endpoint requires an authenticated user; `/public/context` lets us test the unauthenticated branch, and the service returns `anonymous` when no real principal is found.

### 7.3. Testing with mockUser() to Verify Request Security Context

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
class WebFluxSecurityContextTest {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void mockAuthenticatedRequestSeesAliceInReactorContext() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .get()
            .uri("/api/whoami")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.name").isEqualTo("alice");
    }

    @Test
    void unauthenticatedRequestCannotReachProtectedHandler() {
        client.get()
            .uri("/api/whoami")
            .accept(MediaType.APPLICATION_JSON)
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void publicHandlerWithoutLoginSeesAnonymous() {
        client.get()
            .uri("/public/context")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("anonymous");
    }
}
```

What each test shows:

- `mockAuthenticatedRequestSeesAliceInReactorContext` shows `mockUser()` supplies authentication for the test request, WebFlux routes the request through security filters, and the service reads Alice from `ReactiveSecurityContextHolder`.
- `unauthenticatedRequestCannotReachProtectedHandler` shows real access control protecting `/api/**`; Basic auth with form login disabled returns 401 when unauthenticated.
- `publicHandlerWithoutLoginSeesAnonymous` verifies the service handles the absence of an authenticated user without reusing Alice from the earlier test.

**Limitation:** `mockUser()` does not send Alice's password over HTTP and does not invoke `ReactiveAuthenticationManager` to verify the password. This test verifies **propagating and observing an existing authentication** in Reactor Context. To test HTTP Basic authentication, send a request with a Basic header.

### 7.4. Comparing with a Request Sending Real Basic Credentials to WebFlux Filters

In the same class:

```java
@Test
void httpBasicCredentialsReachReactiveAuthenticationMechanism() {
    client.get()
        .uri("/api/whoami")
        .headers(headers -> headers.setBasicAuth(
            "alice", "correct-test-password"))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.name").isEqualTo("alice");
}
```

This request goes through `AuthenticationWebFilter` for HTTP Basic in the WebFlux test server, using the configured user details service and password encoder. It proves **authentication via HTTP header inside the WebFlux filter chain**, yet because `bindToApplicationContext(...)` runs in memory, **it does not prove TCP/TLS sockets were exercised**. If you need to test HTTP over the network, start Spring Boot on `RANDOM_PORT` and use `WebTestClient.bindToServer()`.

Key comparison:

| Test | Where is identity created? | Verifies credentials? | Verifies Reactor Context? |
| --- | --- | --- | --- |
| `StepVerifier + withAuthentication(alice)` | Directly in test | No | Yes, at the service |
| `WebTestClient + mockUser("alice")` | Spring Security test configurer | No | Yes, through WebFlux request |
| `WebTestClient + Basic header` | Reactive authentication filter/provider | Yes, per test configuration | Yes, through WebFlux request |
| `WebTestClient.bindToServer() + Basic header` | Real server | Yes | Yes, plus HTTP network connection |

A 200 status may look identical, yet different protection layers are verified. When diagnosing a context bug, choose tests that separate "credentials were not authenticated" from "authentication succeeded but was not propagated to where it was needed".

## 8. Servlet Async: Must Actively Propagate SecurityContext to Executor

In Servlet, `SecurityContextHolder` still defaults to `ThreadLocal`. For a job running on a thread pool, Spring Security offers wrappers such as `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextCallable`, `DelegatingSecurityContextExecutor`, and `DelegatingSecurityContextAsyncTaskExecutor` to set and restore context around the work.

Do not change the global strategy from `MODE_THREADLOCAL` to `MODE_INHERITABLETHREADLOCAL` just to test a `CompletableFuture`.

### 8.1. Example Explicitly Propagating Context to an Executor

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

class ServletSecurityContextExecutorTest {

    @Test
    void explicitlyDelegatedContextIsVisibleInWorkerTask()
            throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Authentication alice =
                UsernamePasswordAuthenticationToken.authenticated(
                    "alice",
                    "not-a-real-password",
                    List.of(new SimpleGrantedAuthority("ROLE_USER"))
                );

            SecurityContext context =
                SecurityContextHolder.createEmptyContext();
            context.setAuthentication(alice);

            // Set an explicit context on the wrapper for this fixture.
            var securedExecutor =
                new DelegatingSecurityContextExecutor(pool, context);

            CompletableFuture<String> result =
                new CompletableFuture<>();

            securedExecutor.execute(() -> {
                try {
                    Authentication current =
                        SecurityContextHolder.getContext()
                            .getAuthentication();

                    result.complete(current.getName());
                } catch (Throwable error) {
                    result.completeExceptionally(error);
                }
            });

            assertThat(result.get(3, TimeUnit.SECONDS))
                .isEqualTo("alice");
        } finally {
            pool.shutdownNow();
            SecurityContextHolder.clearContext();
        }
    }
}
```

In this test, `DelegatingSecurityContextExecutor` wraps the task so the worker can see the specified `SecurityContext`; the wrapper is responsible for restoring/cleaning up execution context per its contract. When passing an explicit context to the constructor, the wrapper uses **the chosen context** for the tasks it handles. Never reuse that same wrapper pinned to Alice's identity to run Bob's tasks.

If you want the wrapper to **capture `SecurityContext` at task submission time**, use the wrapper overload designed to grab the current context. You still need to ensure the request/thread calling `execute(...)` holds the right context and that the executor lifecycle is managed properly.

### 8.2. @Async Requires an Appropriate Security-Aware Executor

A Spring method:

```java
@Async
public CompletableFuture<String> generateReport() {
    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

    return CompletableFuture.completedFuture(
        authentication.getName());
}
```

does not automatically have authentication on the `@Async` thread unless the executor propagates context. With Spring `@EnableAsync`, you can configure an `AsyncTaskExecutor` wrapped with `DelegatingSecurityContextAsyncTaskExecutor`, then ensure `@Async` uses that executor.

Conceptual example:

```java
@Bean(name = "securityAsyncExecutor")
AsyncTaskExecutor securityAsyncExecutor() {
    ThreadPoolTaskExecutor delegate =
        new ThreadPoolTaskExecutor();
    delegate.setCorePoolSize(2);
    delegate.setMaxPoolSize(4);
    delegate.initialize();

    return new DelegatingSecurityContextAsyncTaskExecutor(delegate);
}
```

When using `@Async("securityAsyncExecutor")`, the wrapper can carry the caller's context into the task. In real applications, manage executor shutdown, exception handling, and context propagation policy when tasks serve multiple users. Tests should assert **Alice in Alice's task, Bob in Bob's task, and no leakage between executions**, not merely that the task completed successfully.

**Important:** This is a mechanism for **imperative Spring Security context**. It does not automatically turn Reactor Context into `ThreadLocal`, and it does not replace `ReactiveSecurityContextHolder` when APIs already use WebFlux/Reactor.

## 9. Spring MVC Async Callable Is Not the Same as a Self-Created Executor

Spring MVC has an asynchronous mechanism built around `Callable` and `DeferredResult`. Spring Security Servlet integrates with parts of the MVC async lifecycle—for example via `WebAsyncManagerIntegrationFilter`—to support `SecurityContext` on `Callable`s coordinated by Spring MVC.

Therefore, distinguish:

- **Spring MVC-managed `Callable`:** has built-in integration supporting context along the framework-recognized async path. It does not mean every `CompletableFuture` or self-created thread is similarly protected.
- **An arbitrary `CompletableFuture`/`Executor`:** may execute outside MVC's mechanism; requires an explicit wrapper or context propagation.
- **`DeferredResult` completed by an external callback:** inspect where the callback runs and whether it needs `SecurityContext`; do not infer from the return type name that every involved thread holds context.

Servlet handler example:

```java
@GetMapping("/api/async-user")
Callable<String> asyncUser() {
    return () -> SecurityContextHolder.getContext()
        .getAuthentication()
        .getName();
}
```

When testing with `MockMvc`, if the controller returns a `Callable`, verify the request transitions to async and then perform `asyncDispatch(...)`:

```java
MvcResult first = mockMvc.perform(
        get("/api/async-user")
            .with(user("alice")))
    .andExpect(request().asyncStarted())
    .andReturn();

mockMvc.perform(asyncDispatch(first))
    .andExpect(status().isOk())
    .andExpect(content().string("alice"));
```

Corresponding static imports in the test are `SecurityMockMvcRequestPostProcessors.user`, `MockMvcRequestBuilders.get/asyncDispatch`, and `MockMvcResultMatchers.request/status/content`. The test suite needs Spring Security integrated into `MockMvc` (e.g., `@SpringBootTest + @AutoConfigureMockMvc` or `.apply(springSecurity())` when configured manually).

This test proves the MVC `Callable` flow is properly integrated in that specific configuration. It does **not** prove every new thread in the application inherits `ThreadLocal`.

## 10. Integration Boundaries That Must Be Tested Separately

Do not lump all "async context" into a single generic answer. Identify precisely where new work is spawned.

| Boundary | Desired context source | Risk | Test approach |
| --- | --- | --- | --- |
| Spring MVC request on same thread | `SecurityContextHolder` | Wrong filter/setup | MockMvc request with/without auth |
| `ExecutorService` under Servlet | ThreadLocal supplied by wrapper | Context loss or cross-task leakage | Alice/Bob test with wrapper |
| `@Async` | Context from caller via executor | Unwrapped executor / wrong bean | Test task with real executor and cleanup |
| Spring MVC `Callable` | MVC/Security async integration | Missing filters / missing `asyncDispatch` | MockMvc `asyncStarted`/`asyncDispatch` |
| WebFlux controller | Request's Reactor Context | Improper composition | WebTestClient + `mockUser`/real header |
| `publishOn`/`subscribeOn` in same chain | Reactor Context | Mistakenly using ThreadLocal | StepVerifier check after scheduler switch |
| Detached `subscribe()` | New subscriber's context | Context/lifecycle loss | Refactor composition, test independently |
| Callback/`CompletableFuture` outside Reactor | Context-propagation adapter if truly needed | Missing bridge, wrong data | Test boundary and explicit context propagation |
| Outbound HTTP request to another service | Credentials sent over HTTP | Target server does not automatically know user | Verify headers/tokens with HTTP stub |

**Micrometer Context Propagation** integrations or Reactor hooks may exist to bridge certain `ThreadLocal` values with Reactor Context. Those features depend on library versions, configuration, and registered `ThreadLocalAccessor`s. They **do not merge the two models into one**, nor should they be assumed to be enabled in every application.

If a project enables automatic context propagation, write dedicated tests proving the exact required value crosses the desired boundary. Do not assume every `ThreadLocal`—especially security data—is permitted or safely copied by default.

## 11. Testing Against Context Leakage Across Users

A core requirement of security testing is **not only proving Alice sees Alice**, but also proving Bob does not see Alice in another request or subscription.

### 11.1. Reactor: Use a Separate Context per Subscription

A minimal way to test:

```java
Mono<String> source = service.currentName();

Mono<String> forAlice = source.contextWrite(
    ReactiveSecurityContextHolder.withAuthentication(user("alice"))
);

Mono<String> forBob = source.contextWrite(
    ReactiveSecurityContextHolder.withAuthentication(user("bob"))
);

StepVerifier.create(Mono.zip(forAlice, forBob))
    .expectNextMatches(tuple ->
        tuple.getT1().equals("alice")
        && tuple.getT2().equals("bob"))
    .verifyComplete();

StepVerifier.create(source)
    .expectNext("anonymous")
    .verifyComplete();
```

The objective is not benchmarking scheduler speed, but preventing a singleton/static cache or faulty ThreadLocal from polluting identities across subscribers.

### 11.2. Servlet/Executor: Guarantee Cleanup After Tasks

If the application uses a wrapper to place `SecurityContext` onto worker threads, submit two tasks sequentially with different contexts, followed by a task carrying no context. Tests must verify each task's result does not bleed into the others.

Never put `SecurityContext` in a static field to "share across all threads", and never omit `finally` when manually manipulating `SecurityContextHolder.setContext(...)`. Spring Security's dedicated wrappers reduce the risk of forgetting restore/clear, yet tests should still verify context does not leak under the real executor configuration.

### 11.3. Do Not Confuse Authentication with Authorization

Having authentication does not mean a user can access every endpoint. In WebFlux:

- `mockUser("alice").roles("USER")` can read `/api/whoami` when the endpoint requires `authenticated`.
- If `/api/admin` requires `ROLE_ADMIN`, the same Alice must receive **403** even though the service can read Alice from Reactor Context.
- Unauthenticated requests to protected endpoints may return **401** or a redirect depending on the entry point; in the Basic-only example above, we expect 401.

An authorization failure does not automatically mean Reactor Context was lost. Compare the observed principal against the URL protection policy to diagnose the actual root cause.

## 12. Common Testing Pitfalls

### 12.1. Using SecurityContextHolder.getContext() in WebFlux Code and Expecting Alice

`SecurityContextHolder` defaults to `ThreadLocal` in the imperative model; `ReactiveSecurityContextHolder` is the standard API for reading `SecurityContext` in a Reactor chain. Reading ThreadLocal inside a reactive callback can return an empty context, depend on the active thread, or behave unpredictably under project-specific propagation hooks. Never rely on a test accidentally executing on the same thread.

### 12.2. Assuming InheritableThreadLocal Works with Every Thread Pool

Values are inherited when a thread is created, not updated per job. A pool reusing threads may miss the current context or see an unintended context. Propagate context per task with an appropriate wrapper and test cleanup.

### 12.3. Attaching contextWrite to a Publisher That Is Not Subscribed To

If a test attaches context to one publisher and then **subscribes to a different publisher**, context will not automatically flow into that independent publisher. Build a clear chain and identify the single subscription point managed by the caller or framework.

### 12.4. Calling subscribe() Inside a Controller for Background Work

This spawns a new subscription whose errors, lifecycle, and identity are hard to track. To test services/handlers with guaranteed context, return `Mono`/`Flux` and compose. If a background job is needed, pass minimal identity per a defined contract instead of holding the entire request context indefinitely.

### 12.5. Using block() to "Stay on the Same Thread"

`block()` is not a `SecurityContext` propagation mechanism. It breaks non-blocking flow when called on an event-loop and can cause deadlocks or runtime errors on non-blocking schedulers. When integrating blocking libraries, isolate I/O and manage context explicitly; never assume `block()` solves the problem.

### 12.6. Treating StepVerifier withAuthentication as Password/JWT Verification

`withAuthentication(authentication)` injects a test-constructed authentication. It tests **reading the context**, not passwords, JWT signatures, or opaque token introspection. For JWT/OAuth2/OIDC, helpers such as `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` likewise focus on post-authentication testing; never treat a 200 status as proof that real protocol/cryptographic validation ran.

### 12.7. Skipping Negative Cases and Running Uncontrolled Parallel Tests

If only Alice's test succeeds, context leaks may go undetected. Add Bob and unauthenticated tests, and check subsequent requests. Calling global `SecurityContextHolder.setStrategyName(...)` in tests lets one test affect others; prefer avoiding global strategy changes, or restore them cleanly outside parallel test execution.

### 12.8. Returning Authentication/Credentials in Logs and Error Responses

Tests should assert minimal names/authorities rather than dumping the entire `SecurityContext` or Bearer token into JSON or CI logs. Reactor Context can hold sensitive data; do not log the entire context view while debugging. With JWT/OIDC fixtures, also avoid logging raw tokens or client secrets.

## 13. Recommended Test Matrix

| Case | Code type | Tool | Key assertion |
| --- | --- | --- | --- |
| Service sees Alice when context has Alice | Reactive service | StepVerifier + `withAuthentication` | `alice` |
| No context | Reactive service | StepVerifier | `anonymous` or designed fallback |
| Two independent subscriptions | Reactive service | `Mono.zip` + separate contexts | Alice/Bob do not mix |
| Scheduler switch mid-chain | Reactive service | `subscribeOn/publishOn` | Still sees subscriber's identity |
| WebFlux handler reads Reactor Context | Reactive HTTP mock server | WebTestClient + `mockUser` | 200, name Alice |
| WebFlux blocks unauthenticated request | Reactive HTTP | WebTestClient | 401/redirect per policy |
| WebFlux authenticates HTTP Basic | Reactive HTTP | WebTestClient + Basic header | Provider creates Alice, 200 |
| Servlet same thread | MVC HTTP mock | MockMvc + `@WithMockUser`/`user()` | Right principal |
| Servlet Callable async | MVC async | MockMvc + `asyncDispatch` | Right principal when Spring Security integrated |
| Executor task with identity | Imperative async | DelegatingSecurityContextExecutor | Alice in Alice's task |
| Executor task leak-free | Imperative async | Alice/Bob/no-context tests | No old identity seen |
| JWT/OIDC helper | Reactive security test | `mockJwt/mockOidcLogin` | Mocked authorization/claims, do not infer decoder |
| HTTP over network | WebFlux/Servlet live server | WebTestClient `bindToServer` | Auth header/cookie reaches real server |

## 14. Comprehensive Hands-On Exercise

Build a `GET /api/whoami` endpoint returning the username read from `ReactiveSecurityContextHolder` and complete these steps:

1. **Reactor unit test:** Create a `Mono<String>` from the service and subscribe under Alice/Bob contexts using `StepVerifier`. Each subscription must return the right name; a subscription without context must return `anonymous` or the agreed fallback.
2. **Async scheduler:** Add `publishOn(Schedulers.parallel())` or `subscribeOn(Schedulers.boundedElastic())` within the same chain while keeping Alice/Bob assertions passing. Explain why this is not a property of ordinary `ThreadLocal`.
3. **WebFlux integration:** Configure `SecurityWebFilterChain` protecting `/api/**` and use `WebTestClient.bindToApplicationContext(...).apply(springSecurity())`. With `mockUser("alice")`, the endpoint returns Alice; without a user, the endpoint blocks the request; with a valid Basic header, the real provider creates authentication.
4. **Imperative contrast:** Use `ExecutorService` and `DelegatingSecurityContextExecutor` in a unit test. With an explicit Alice context, the task sees Alice; analyze why enabling `InheritableThreadLocal` is not a safe solution for shared pools.
5. **Negative cases:** Verify Alice's context never appears in Bob's subscription or an anonymous request. Hit an endpoint requiring a higher role and check for 403 to distinguish authorization errors from lost security context.

**Completion criteria:** Learners can explain and prove that **Reactor Context follows the subscriber/subscription**, whereas **ThreadLocal follows the Java thread** and **InheritableThreadLocal inherits only at child thread creation time**. Tests must clearly separate mocked identities injected into tests, authentication created from HTTP credentials, and context propagation to asynchronous tasks, while catching risks of losing or leaking authentication when switching execution flows.
