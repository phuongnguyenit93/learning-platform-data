# Creating a New `SecurityContext` per Case Instead of Mutating a Shared Object

## 1. Why Does Each Test Need Its Own Security Context?

`SecurityContext` is a mutable object holding the current `Authentication`. When a test calls `SecurityContextHolder.getContext().setAuthentication(...)`, it mutates the exact context object that the holder returns on the current thread. If multiple tests, requests, or asynchronous tasks hold references to a shared `SecurityContext`, identities can be overwritten, permissions from one test can leak into another, or results can become order-dependent.

For example, test A sets up user `alice` in `tenant-a`; test B changes the authentication to `bob` in `tenant-b`. If both mutate a static context, test A may unexpectedly observe `bob` during assertions. Bugs of this kind are especially hard to reproduce when parallel test execution is enabled.

In the **SPRING_SECURITY_TESTING** module, we verify authentication, authorization, and HTTP protections using `spring-security-test` on Servlet and Reactive applications. For custom security contexts, the foundational rule is: **create a fresh `SecurityContext` for each test run, attach only that scenario's authentication, and let the test lifecycle clean up state afterward**.

After this lesson, you will be able to:

- Recognize how reusing mutable contexts and static variables causes identity leakage.
- Create independent contexts via `SecurityContextHolder.createEmptyContext()`.
- Design a `WithSecurityContextFactory` that stores neither contexts nor authentications in shared state.
- Set up and clean up contexts safely in manual tests using `try/finally`.
- Understand the limits of `ThreadLocal`, propagating context to executors, and using Reactor Context in WebFlux.
- Verify isolation between allowed and denied test cases, even under parallel execution.

## 2. How Does `SecurityContextHolder` Hold a Reference to the Context?

Basic model:

```mermaid
flowchart TD
    A[SecurityContextHolder] --> B[Current SecurityContext]
    B --> C[Authentication]
    C --> D[principal]
    C --> E[authorities]
    F[Test A] --> G[Dedicated Context A]
    H[Test B] --> I[Dedicated Context B]
    G --> J[Authentication A]
    I --> K[Authentication B]
```

`SecurityContextHolder` is a facade accessing the context through a `SecurityContextHolderStrategy`. In standard Servlet configurations, the default strategy uses `ThreadLocal`: each thread has its own current context reference. However, `ThreadLocal` **does not automatically clone objects**. If code explicitly places the same `SecurityContext` instance on multiple threads or keeps it in a static variable, threads can still mutate the same object.

Distinguish two operations:

```java
// Get the current context and mutate that object:
SecurityContextHolder.getContext().setAuthentication(authentication);

// Create a new context object, attach authentication, then set it as the current context:
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);
```

The second snippet creates clearer ownership boundaries: the new context belongs to the current test. `createEmptyContext()` asks the active strategy to create an appropriate empty context; do not assume every application uses a specific implementation such as `SecurityContextImpl`.

### Things That Should Not Be Shared Across Tests

- A mutable `SecurityContext` stored in a `static` field or singleton fixture.
- An `Authentication` whose details, state, or credentials can be mutated if tests share and modify it.
- A mutable principal holding tenant, roles, or account status that changes between tests.
- A mutable `Collection<GrantedAuthority>` that a fixture keeps modifying after attaching it to an authentication.

Even when a particular `Authentication` or principal appears immutable, creating a fresh context and identity data per case still keeps ownership clear and avoids relying on implementation details. For authority collections, prefer collections that are not modified after creation, such as `List.of(...)`.

## 3. Anti-Pattern: Sharing One Context and Swapping Authentication

The example below is unsafe if multiple tests use the static context:

```java
class SharedContextFixture {

    static final SecurityContext SHARED =
            SecurityContextHolder.createEmptyContext();

    static void loginAs(String username) {
        SHARED.setAuthentication(
                UsernamePasswordAuthenticationToken.authenticated(
                        username,
                        null,
                        List.of(new SimpleGrantedAuthority("invoice:read"))));
        SecurityContextHolder.setContext(SHARED);
    }
}
```

Suppose two tests call `loginAs("alice")` and `loginAs("bob")`. Even though each thread's holder may point to a thread-local reference, both holders point to **the exact same `SHARED` instance**. When test B mutates `SHARED.authentication`, test A sees the change too. `ThreadLocal` cannot protect a mutable object that was explicitly shared.

An equally common variant is allocating one context once and replacing the authentication before each test:

```java
private static final SecurityContext CONTEXT =
        SecurityContextHolder.createEmptyContext();

@BeforeEach
void setUp() {
    CONTEXT.setAuthentication(authenticationForCurrentTest());
    SecurityContextHolder.setContext(CONTEXT);
}
```

Resetting authentication before each test does not turn a static context into a private object. If a test retains an old reference, runs asynchronously, or runs in parallel, mutations can still interfere with each other. Remove shared state and create a new context on every setup.

## 4. The Right Approach: A Factory Creating a New Context per Call

Minimal principal example in application code:

```java
package com.example.security;

import java.security.Principal;

public record TestUserPrincipal(String userId, String tenantId)
        implements Principal {

    @Override
    public String getName() {
        return userId;
    }
}
```

Annotation used in tests:

```java
package com.example.security;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithTestUserFactory.class)
public @interface WithTestUser {

    String userId() default "u-100";

    String tenantId() default "tenant-a";

    String[] authorities() default {};
}
```

Factory:

```java
package com.example.security;

import java.util.Arrays;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithTestUserFactory
        implements WithSecurityContextFactory<WithTestUser> {

    @Override
    public SecurityContext createSecurityContext(WithTestUser marker) {
        TestUserPrincipal principal =
                new TestUserPrincipal(marker.userId(), marker.tenantId());

        var authorities = Arrays.stream(marker.authorities())
                .map(SimpleGrantedAuthority::new)
                .toList();

        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        principal, null, authorities);

        // Every factory call creates a new context.
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

The factory has no static or instance fields holding the context, authentication, or principal from a previous invocation. Each invocation creates a new principal, authority collection, authentication, and context. This is the contract to maintain when extending the factory: do not cache contexts by username, do not return a singleton context, and do not call `SecurityContextHolder.setContext()` from inside the factory.

Spring Security Test calls the factory via `WithSecurityContextTestExecutionListener`. The listener prepares the context according to the Spring Test lifecycle and clears it after the test. Consequently, annotations are ideal when a test uses the same identity throughout the test method. If you need two identities for two different requests within one method, use `MockMvc` request post-processors or `WebTestClient` mutators to assign identity per request.

### 4.1. Configuring Each Case to Receive Only Necessary Permissions

```java
@Test
@WithTestUser(userId = "reader-1", tenantId = "tenant-a",
        authorities = { "invoice:read" })
void readerCanRead() {
    // ...
}

@Test
@WithTestUser(userId = "writer-1", tenantId = "tenant-a",
        authorities = { "invoice:issue" })
void writerDoesNotAutomaticallyRead() {
    // ...
}

@Test
@WithTestUser(userId = "guest-1", tenantId = "tenant-a")
void noAuthorityIsDenied() {
    // ...
}
```

Each test declares its own subject and permissions. The factory retains no state from `reader-1` for `writer-1`, nor does `guest-1`'s empty permission set pick up authorities from an earlier test.

## 5. Manual Setup: Create Fresh, Place in Holder, and Always Clean Up

Not every test requires an annotation. For an isolated test or a block that intentionally swaps the context, create a new context and place it in the holder:

```java
@Test
void manualContextIsClearedAfterUse() {
    SecurityContext context = SecurityContextHolder.createEmptyContext();
    Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                    new TestUserPrincipal("u-200", "tenant-b"),
                    null,
                    List.of(new SimpleGrantedAuthority("invoice:read")));
    context.setAuthentication(authentication);

    try {
        SecurityContextHolder.setContext(context);

        assertThat(SecurityContextHolder.getContext().getAuthentication())
                .isSameAs(authentication);
        // Call the synchronous service under test as user u-200.
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

`clearContext()` clears the context from the active strategy on the running thread. Put it in `finally` so cleanup still runs when an assertion or tested code throws an exception. Do not simply call `setContext(newContext)` at the start of a test and forget cleanup when managing the holder manually.

If a test needs to restore a prior context rather than clearing completely, save the previous context before replacing it and restore it in `finally`. Only do this when intentionally nesting scopes; do not use it to mask tests sharing a mutable context. For most independent tests, `clearContext()` is the cleanest cleanup.

### 5.1. A Reusable Helper Across Tests

Extract context creation into a pure function returning a new object:

```java
static SecurityContext newContext(
        String userId,
        String tenantId,
        String... authorityNames) {

    var authorities = Arrays.stream(authorityNames)
            .map(SimpleGrantedAuthority::new)
            .toList();

    Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                    new TestUserPrincipal(userId, tenantId),
                    null,
                    authorities);

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(authentication);
    return context;
}
```

This helper does not place the context into the holder and holds no state; the caller decides when to use and clean it up. Every call creates new objects. You can write a test verifying the helper's independence:

```java
@Test
void moiLanTaoLaMotContextKhacNhau() {
    SecurityContext first = newContext("alice", "tenant-a", "invoice:read");
    SecurityContext second = newContext("bob", "tenant-b", "invoice:issue");

    assertThat(first).isNotSameAs(second);
    assertThat(first.getAuthentication()).isNotSameAs(second.getAuthentication());
    assertThat(first.getAuthentication().getName()).isEqualTo("alice");
    assertThat(second.getAuthentication().getName()).isEqualTo("bob");
}
```

This test checks that the helper produces distinct context and authentication instances; it does not replace verifying lifecycle listeners or the security filter chain in integration tests.

## 6. Context Lifecycle in Spring Test and `MockMvc`

With `@WithSecurityContext`, `WithSecurityContextTestExecutionListener` invokes the factory and installs the context at the configured phase. The default is `TestExecutionEvent.TEST_METHOD`, meaning the context is prepared in `beforeTestMethod`, before JUnit Jupiter's `@BeforeEach`. With `setupBefore = TestExecutionEvent.TEST_EXECUTION`, the context is prepared later, after `@BeforeEach` and before the test method body.

```java
@WithSecurityContext(
        factory = WithTestUserFactory.class,
        setupBefore = TestExecutionEvent.TEST_EXECUTION
)
```

Choose the timing based on fixture needs. If `@BeforeEach` reads `SecurityContextHolder`, use the default `TEST_METHOD`; if `@BeforeEach` must run before the mock context appears, pick `TEST_EXECUTION`. Do not also set another authentication manually in `@BeforeEach` and assume the listener will preserve your expected ordering.

In Servlet tests with `MockMvc`, `@WithTestUser` establishes the context for the test method; Spring Security Test bridges the test context to mock requests through filter chain integration. In Spring Boot, `@AutoConfigureMockMvc` normally configures the filters. If building `MockMvc` manually with `MockMvcBuilders.webAppContextSetup(context)`, apply `.apply(springSecurity())`.

Example of allowed and denied cases:

```java
@SpringBootTest
@AutoConfigureMockMvc
class InvoiceContextIsolationTests {

    @Autowired
    MockMvc mvc;

    @Test
    @WithTestUser(userId = "reader", tenantId = "tenant-a",
            authorities = { "invoice:read" })
    void readerReadsOwnTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk());
    }

    @Test
    @WithTestUser(userId = "other-tenant-reader", tenantId = "tenant-b",
            authorities = { "invoice:read" })
    void readerCannotReadAnotherTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithTestUser(userId = "no-permission", tenantId = "tenant-a")
    void authenticatedWithoutAuthorityIsDenied() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    void anonymousIsRejected() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isUnauthorized());
    }
}
```

These statuses assume HTTP Basic or an entry point returning `401`, method security checking permissions and tenant, and an attached filter chain. An app using form login might redirect instead of returning `401`. The purpose of the tests is to confirm each case's context is independent and policy is enforced; statuses must match the actual app configuration.

### 6.1. Setting Authentication per Request

When a single test method needs multiple users in the same test, method-level annotations are inconvenient because they represent one context for the entire test. Use `authentication(...)` or `user(...)` per request:

```java
Authentication reader = UsernamePasswordAuthenticationToken.authenticated(
        new TestUserPrincipal("reader", "tenant-a"), null,
        List.of(new SimpleGrantedAuthority("invoice:read")));

Authentication writer = UsernamePasswordAuthenticationToken.authenticated(
        new TestUserPrincipal("writer", "tenant-a"), null,
        List.of(new SimpleGrantedAuthority("invoice:issue")));

mvc.perform(get("/api/tenants/tenant-a/invoices")
        .with(authentication(reader)))
    .andExpect(status().isOk());

mvc.perform(get("/api/tenants/tenant-a/invoices")
        .with(authentication(writer)))
    .andExpect(status().isForbidden());
```

This example requires static imports `SecurityMockMvcRequestPostProcessors.authentication`, `get`, and `status`. Each request receives its own authentication. Do not mutate a token/context used by the previous request to reuse it for the next request.

## 7. Parallel Test Execution and the Boundaries of `ThreadLocal`

JUnit Jupiter can run tests in parallel when parallel execution is enabled. With the `ThreadLocal` strategy, each thread has its own context holder, isolating contexts created separately per thread. Still, tests can share objects through static fields, singletons, or closures. If two threads hold references to the same `SecurityContext`, mutating authentication on one thread can still be observed by the other.

To stay safe when tests run in parallel:

1. Create a fresh context and authentication in each factory/helper invocation.
2. Never cache contexts or mutable principals in static fields.
3. Let the listener manage the context when using `@WithSecurityContext`; when managing the holder manually, always clean up in `finally`.
4. Do not mutate authority lists or principals after placing them into the context.
5. Avoid switching the global `SecurityContextHolder` strategy inside individual tests; changing the strategy affects other running tests.

### 7.1. Why Should You Not Arbitrarily Use `MODE_INHERITABLETHREADLOCAL`?

`MODE_INHERITABLETHREADLOCAL` lets child threads inherit the context reference upon creation. However, thread pools reuse worker threads, so thread creation time and task submission time are not the same. Consequently, an inheritable thread local is not a reliable mechanism for propagating security contexts across executors, and it risks keeping stale contexts alive longer than intended.

When you need to propagate context to async tasks, use Spring Security wrappers/decorators such as `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextCallable`, or `DelegatingSecurityContextExecutor`. They establish the proper context around the task and clear/restore it according to the wrapper's lifecycle. Verify that the executor is configured to capture the context at submission time and does not share a mutable context across tasks.

Example using a wrapped executor:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;

ExecutorService delegate = Executors.newSingleThreadExecutor();
Executor secured = new DelegatingSecurityContextExecutor(delegate);

SecurityContext context = SecurityContextHolder.createEmptyContext();
Authentication alice = UsernamePasswordAuthenticationToken.authenticated(
        "alice", null, List.of(new SimpleGrantedAuthority("invoice:read")));
context.setAuthentication(alice);

try {
    SecurityContextHolder.setContext(context);
    CompletableFuture.runAsync(() -> {
        Authentication current =
                SecurityContextHolder.getContext().getAuthentication();
        assertThat(current.getName()).isEqualTo("alice");
    }, secured).join();
} finally {
    SecurityContextHolder.clearContext();
    delegate.shutdownNow();
}
```

This illustrates propagating context from the submitting thread to the executor; `DelegatingSecurityContextExecutor` wraps the task with the context captured at submission time. `join()` waits for task completion and surfaces assertion errors back to the test thread; the test-created executor is also shut down in `finally`. Never let assertions run after the test has already ended.

## 8. Reactive: Each Pipeline Has Its Own Reactor Context

WebFlux does not rely on `SecurityContextHolder`'s `ThreadLocal` to propagate security context through a reactive pipeline. Spring Security uses Reactor Context; therefore, creating a fresh context still matters, and it must be placed into the right pipeline.

With `WebTestClient`, Spring Security Test provides mutators to supply authentication per request:

```java
Authentication authentication = UsernamePasswordAuthenticationToken.authenticated(
        new TestUserPrincipal("reader", "tenant-a"),
        null,
        List.of(new SimpleGrantedAuthority("invoice:read")));

webTestClient.mutateWith(mockAuthentication(authentication))
        .get().uri("/api/reactive/tenants/tenant-a/invoices")
        .exchange()
        .expectStatus().isOk();
```

This assumes a matching Reactive route with an appropriate policy; statically import `SecurityMockServerConfigurers.mockAuthentication`. If the client is built from an application context, apply `springSecurity()` when building `WebTestClient`. Use a new authentication for each request needing a distinct identity; do not mutate a token referenced by another pipeline.

If you need to set context directly within a pipeline, `ReactiveSecurityContextHolder.withSecurityContext(...)` returns a `Context` operator to write the security context into the Reactor Context:

```java
SecurityContext securityContext = SecurityContextHolder.createEmptyContext();
securityContext.setAuthentication(authenticationFor("reader"));

Mono<String> result = Mono.deferContextual(view ->
        ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication().getName()))
    .contextWrite(ReactiveSecurityContextHolder.withSecurityContext(
            Mono.just(securityContext)));
```

In this example, `securityContext` is freshly created for the current pipeline; do not store it in a static field for multiple pipelines to mutate. For reactive method security tests using `@WithSecurityContext`, integrate `ReactorContextTestExecutionListener` so the listener puts the context into the Reactor Context. Do not assume `SecurityContextHolder.setContext(...)` on the JUnit thread automatically flows into a WebFlux pipeline.

## 9. Verifying Isolation: Fresh Context, Fresh Authentication, and Cleanup

An isolation check suite should verify three things:

| What to verify | How to check | Bug detected |
| --- | --- | --- |
| Factory returns a different context each time | Compare object identity of two `createSecurityContext` or helper results | Reused singleton/static context |
| Authentication/principal differs per scenario | Assert username, tenant, and authorities of each context | Previous user's data leaking into next test |
| Holder is cleared after manual tests | After `finally`, check `SecurityContextHolder.getContext().getAuthentication()` no longer holds old auth | Context leaking to the next test on the same thread |

Example verifying cleanup in a manually managed context test:

```java
@Test
void manualSetupAlwaysClearsHolder() {
    SecurityContext context = newContext("alice", "tenant-a", "invoice:read");

    try {
        SecurityContextHolder.setContext(context);
        assertThat(SecurityContextHolder.getContext().getAuthentication())
                .isNotNull();
    } finally {
        SecurityContextHolder.clearContext();
    }

    assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
}
```

Note: calling `getContext()` after `clearContext()` may cause the strategy to create a new empty context. What needs to be verified is that the previous authentication is gone, not that the holder returns a `null` context.

When using `@WithSecurityContext`, prefer letting the listener clear the context rather than adding manual `clearContext()` calls in `@AfterEach`; manual cleanup can alter lifecycle ordering or mask a misconfigured listener. If registering `@TestExecutionListeners` manually, merge with the default listeners when appropriate so you do not accidentally drop `WithSecurityContextTestExecutionListener`.

## 10. Common Errors and How to Fix Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| Parallel tests read the wrong user | Multiple tests share a mutable context or mutable principal | Create a fresh context/principal per invocation; remove static state |
| Test passes in isolation, fails in full suite | Manual context not cleared or listener replaced | Clean up in `finally`; check `@TestExecutionListeners` |
| `setContext` called, yet another thread does not see the user | Holder uses ThreadLocal; context does not auto-propagate across executors | Use `DelegatingSecurityContextExecutor` or the appropriate wrapper |
| Task in thread pool sees stale user | Relying on `MODE_INHERITABLETHREADLOCAL` or retaining context on worker | Use delegating wrappers and ensure task lifecycle finishes |
| `@WithSecurityContext` has no effect | Missing Spring Test integration/listener or wrong annotation retention | Check `@Retention(RUNTIME)`, `@WithSecurityContext`, Spring Test setup |
| `@BeforeEach` does not see principal | `setupBefore = TEST_EXECUTION` selected | Choose `TEST_METHOD` if setup needs the context earlier |
| WebFlux does not receive context | Context set in ThreadLocal instead of Reactor Context | Use `WebTestClient` mutators or `ReactiveSecurityContextHolder` |
| Real HTTP port test lacks mock user | Test context is not transmitted over the network | Send credentials/token/session in the HTTP request |
| Subsequent test affected by earlier test | Static principal/authority collection or missing cleanup | Create independent data and assert object identity |

## 11. Practice Exercise

Create two test scenarios for the invoice-reading endpoint:

1. `reader-a` in `tenant-a` with `invoice:read` → reads `tenant-a` invoices successfully.
2. `reader-b` in `tenant-b` with the same authority → reading `tenant-a` invoices is denied.

Then carry out the following steps:

- Write a `WithSecurityContextFactory` that always calls `SecurityContextHolder.createEmptyContext()` on every `createSecurityContext` call.
- Create a `newContext(...)` helper without static variables and verify two calls return two distinct context and authentication instances.
- Write a manual setup test with `try/finally` and prove the old authentication is gone after `clearContext()`.
- Run tests in parallel (if the project allows) and verify no identity or authority leaks between the two scenarios.
- If a service submits tasks to an executor, wrap the executor with `DelegatingSecurityContextExecutor` and verify the task receives the right caller.
- For WebFlux, convert a test to `WebTestClient.mutateWith(mockAuthentication(...))` without relying on ThreadLocal to propagate context.

### Self-Assessment Questions

- Why does `ThreadLocal` fail to protect a static `SecurityContext` explicitly shared across threads?
- What is the difference between `SecurityContextHolder.getContext().setAuthentication(...)` and `createEmptyContext()` followed by `setContext(...)`?
- Why should a factory not store a `SecurityContext` in a field or cache it by username?
- When should you use `@WithSecurityContext`, and when should you use a `MockMvc` request post-processor?
- Why is `MODE_INHERITABLETHREADLOCAL` not an appropriate solution for all thread pools?
- By what mechanism does WebFlux propagate the security context, and why can you not rely on ThreadLocal?

## References

- [Spring Security — SecurityContextHolder](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Testing Method Security and `@WithSecurityContext`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html)
- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)

Good test isolation does not merely supply the right user—it owns a dedicated context and ends in a clean state. Create a new context on every run, avoid mutating shared objects, propagate context across executors with Spring Security's concurrency support, and use Reactor Context for WebFlux. That way, test results reflect each identity's policy rather than execution order or scheduling.
