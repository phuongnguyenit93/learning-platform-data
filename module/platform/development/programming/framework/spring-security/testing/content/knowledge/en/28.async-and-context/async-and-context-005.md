# Preventing User Leakage Across Tasks Reusing the Same Worker

> **Chapter:** Asynchronous Execution and Context  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Verify authentication, authorization, and identity isolation when an application runs multiple tasks on a thread pool or Reactor scheduler. Uses `spring-security-test`, `SecurityContextHolder`, `ReactiveSecurityContextHolder`, `@WithMockUser`, `MockMvc`, `WebTestClient`, and allowed/denied cases. The core focus is **never letting a previous user's authentication persist in a worker reused by a later user**.

## 1. Security Bug: Task B Sees Task A's Identity

Suppose an application has a thread pool with only a single worker. Alice runs a report-generation task; right afterward, Bob runs a similar task. If Alice's task attaches `SecurityContext` to the worker and fails to clean it up upon completion, Bob can see Alice's `Authentication`. An even more dangerous scenario is an **unauthenticated** task executing under the previous task's identity, leading to cross-tenant reads, wrong audit attribution, or privilege escalation.

In multi-worker applications, this bug is easy to miss because it only surfaces when the scheduler picks the exact thread still holding stale context. Tests using a single-thread pool force worker reuse and expose the bug deterministically.

| Task | Expected identity | Risk when the worker leaks context |
| --- | --- | --- |
| A — view Alice's report | `alice` | Worker retains `Authentication(alice)` after A |
| B — view Bob's report | `bob` | B sees `alice` and may access Alice's data |
| C — unauthenticated task | No authentication | C inherits `alice` or `bob` despite not being authorized |
| D — task throwing an exception | Context cleared after failure | Worker retains context if `finally` is missing |

Testing only "Alice is allowed" is not enough. A leak-prevention test suite needs to run **at least two distinct identities and an unauthenticated request/task on the same worker**, then verify both returned data and the absence of leftover identity.

### 1.1. Leak Flow vs. Safe Flow

```mermaid
flowchart TD
    A["Request Alice"] --> B["Thread pool: worker-1"]
    B --> C["setContext(alice)"]
    C --> D["Execute A"]
    D --> E{"Cleanup in finally?"}
    E -->|No| F["worker-1 keeps alice"]
    F --> G["Request Bob / anonymous task"]
    G --> H["Reads alice by mistake → identity leak"]
    E -->|Yes| I["Clear or restore context properly"]
    I --> J["Next task receives its own context"]
```

## 2. Understanding the Scope of SecurityContextHolder

Spring Security Servlet normally uses `SecurityContextHolder` with the `MODE_THREADLOCAL` strategy: context is bound to the thread, **not automatically bound to a user, HTTP request, or logical task**. If the thread is reused, the `ThreadLocal` persists until cleared or replaced.

`SecurityContextHolder.getContext()` retrieves the current thread's context. `SecurityContextHolder.setContext(context)` sets a context for the current thread. `SecurityContextHolder.clearContext()` clears the context from the current strategy. When code creates asynchronous flows manually, the author must control both propagating and clearing context, or use Spring Security's wrappers.

| Execution infrastructure | Typical identity source | Risks / notes |
| --- | --- | --- |
| Synchronous Servlet request | `SecurityContextHolder` in the filter chain | Spring Security manages the HTTP lifecycle; do not mutate context arbitrarily |
| Custom `ExecutorService` / thread pool | Each worker thread's context | Not auto-propagated from the submitting thread; thread reuse can retain old context |
| `@Async` on `TaskExecutor` | Thread in Spring's executor | Needs an executor or decorator with security context propagation/cleanup |
| Spring MVC `Callable` | Spring Security integration with `WebAsyncManager` | Has dedicated support; do not generalize to all async callbacks |
| Spring MVC `DeferredResult` with external callback | Depends on the thread completing the callback | Context does not auto-propagate to self-created threads |
| WebFlux `Mono` / `Flux` | Reactor Context via `ReactiveSecurityContextHolder` | Context is bound to subscription; do not use ThreadLocal as the principal source |
| `CompletableFuture`, scheduler, or event listener outside Reactor | Depends on execution setup | `@WithMockUser` or Reactor Context does not cross boundaries automatically |

### 2.1. Why Doesn't MODE_INHERITABLETHREADLOCAL Solve This Problem?

`SecurityContextHolder.MODE_INHERITABLETHREADLOCAL` allows a **newly created child thread** to receive context from its parent thread at creation time. That does not mean context is transferred accurately for **each task submission** into a thread pool.

Thread pools typically create workers once and reuse them for a long time. A worker may inherit the context of whichever user happened to trigger initial thread creation, then keep using it for thousands of other tasks. Therefore, do not enable `MODE_INHERITABLETHREADLOCAL` JVM-wide to "fix" an `@Async` test that lost identity.

Do not call `SecurityContextHolder.setStrategyName(...)` in tests running in parallel: it is a global setting and can affect other tests. The right solution is **per-task context propagation**.

## 3. Broken Example: Setting SecurityContext Without Cleanup

The test below is written intentionally to reproduce the bug. It is **not a pattern to use in production**:

```java
@Test
void demonstratesLeakedIdentityOnReusedWorker() throws Exception {
    ExecutorService raw = Executors.newSingleThreadExecutor();
    try {
        raw.submit(() -> {
            SecurityContext context =
                SecurityContextHolder.createEmptyContext();
            context.setAuthentication(
                new TestingAuthenticationToken(
                    "alice", "N/A", "ROLE_USER"));
            SecurityContextHolder.setContext(context);
            // Wrong: no finally block to clean up context.
        }).get(2, TimeUnit.SECONDS);

        String leakedUser = raw.submit(() ->
            SecurityContextHolder.getContext()
                .getAuthentication().getName()
        ).get(2, TimeUnit.SECONDS);

        // Proof of BUG: subsequent task without identity still sees Alice.
        assertEquals("alice", leakedUser);

        // Clean up the demo environment so the test does not pollute others.
        raw.submit(SecurityContextHolder::clearContext)
            .get(2, TimeUnit.SECONDS);
    } finally {
        raw.shutdownNow();
    }
}
```

This experiment confirms a **design flaw**, not desired behavior. The worker stays alive after task A, so `ThreadLocal` still holds `Authentication(alice)`. You do not need multiple threads or race conditions to reproduce it.

A similar bug happens when code manually writes:

```java
executor.submit(() -> {
    SecurityContextHolder.setContext(capturedContext);
    doBusinessWork(); // If this throws an exception, context is not cleared.
    SecurityContextHolder.clearContext();
});
```

In this case, `clearContext()` never runs if `doBusinessWork()` throws an exception. Even on the happy path, setting context by hand can accidentally overwrite a context already managed by the framework. Prefer the propagation wrappers provided by Spring Security.

## 4. Right Approach for ExecutorService: Per-Task Context Propagation

Spring Security provides classes in `org.springframework.security.concurrent` such as:

- `DelegatingSecurityContextRunnable` and `DelegatingSecurityContextCallable`: attach a context while running the task, then clear/restore state according to the wrapper's contract.
- `DelegatingSecurityContextExecutor` and `DelegatingSecurityContextExecutorService`: wrap executors, wrapping submitted tasks automatically.
- Task executor variants for Spring `@Async` in `org.springframework.security.task`.

For an executor shared across multiple requests, the form **without passing a fixed SecurityContext to the constructor** is usually appropriate because context must be captured per submission:

```java
ExecutorService raw = Executors.newSingleThreadExecutor();
ExecutorService secured =
    new DelegatingSecurityContextExecutorService(raw);

// Submit via secured so the submitter's security context is carried.
Future<String> future = secured.submit(() ->
    SecurityContextHolder.getContext()
        .getAuthentication().getName());
```

This is an illustrative snippet assuming the submitting thread already holds a valid authentication. At runtime, the wrapper applies each task's context on the worker and guarantees cleanup/restoration per the wrapper's contract. Manage the executor lifecycle and shutdown properly.

**Avoid passing a fixed context containing Alice** when creating an executor shared across Alice, Bob, and anonymous tasks. The constructor taking a fixed `SecurityContext` is suited for workers **deliberately running under a single service identity**, not for requests carrying distinct user identities.

### 4.1. Do Not Share a Mutable SecurityContext Between Tasks

`SecurityContext` holds an `Authentication` that can be mutated. Copying a context reference does not create an immutable snapshot of all principal attributes. When application code modifies authentication, create a separate `SecurityContext` rather than directly mutating a context that another task may be using:

```java
SecurityContext isolated = SecurityContextHolder.createEmptyContext();
isolated.setAuthentication(authenticationForThisTask);
SecurityContextHolder.setContext(isolated);
```

This snippet only illustrates creating an isolated context on the source thread. The source thread's lifecycle must be preserved properly (set and restored in `try/finally`), and tasks should be submitted through a security wrapper. Do not store a mutable context in a singleton and replay it across accounts.

## 5. Decisive Test: Alice, Bob, and Anonymous on the Same Worker

Instead of relying on execution ordering across multiple JUnit methods, verify all three identities **in a single test method**. A single-worker executor confirms the exact same thread is reused.

### 5.1. Helper to Set Up Identity at Submission Time

```java
record Seen(String username, Thread worker) {}

static Seen observeIdentity() {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();
    String username = auth == null ? "<none>" : auth.getName();
    return new Seen(username, Thread.currentThread());
}

static <T> T submitAs(String username, Supplier<T> action) {
    SecurityContext before = SecurityContextHolder.getContext();
    SecurityContext temporary = SecurityContextHolder.createEmptyContext();
    temporary.setAuthentication(
        new TestingAuthenticationToken(username, "N/A", "ROLE_USER"));

    SecurityContextHolder.setContext(temporary);
    try {
        return action.get();
    } finally {
        SecurityContextHolder.setContext(before);
    }
}
```

`submitAs(...)` only establishes the identity on the **test thread** while submitting the task. It does not propagate the identity to the worker itself; propagation/cleanup belongs to `DelegatingSecurityContextExecutorService`. The helper uses `finally` to restore the test thread's prior context so other tests are unaffected.

### 5.2. Testing the Same Worker Without Sharing Principals

```java
@Test
void eachSubmissionHasItsOwnIdentity() throws Exception {
    ExecutorService raw = Executors.newSingleThreadExecutor();
    ExecutorService secured =
        new DelegatingSecurityContextExecutorService(raw);

    try {
        Seen alice = submitAs(
            "alice", () -> secured.submit(
                AsyncContextTest::observeIdentity))
            .get(2, TimeUnit.SECONDS);

        Seen bob = submitAs(
            "bob", () -> secured.submit(
                AsyncContextTest::observeIdentity))
            .get(2, TimeUnit.SECONDS);

        Seen anonymous = secured.submit(
            AsyncContextTest::observeIdentity)
            .get(2, TimeUnit.SECONDS);

        Seen rawAfterward = raw.submit(
            AsyncContextTest::observeIdentity)
            .get(2, TimeUnit.SECONDS);

        assertSame(alice.worker(), bob.worker());
        assertSame(bob.worker(), anonymous.worker());
        assertSame(anonymous.worker(), rawAfterward.worker());

        assertEquals("alice", alice.username());
        assertEquals("bob", bob.username());
        assertEquals("<none>", anonymous.username());
        assertEquals("<none>", rawAfterward.username());
    } finally {
        raw.shutdownNow();
    }
}
```

In this example, `AsyncContextTest` is the test class containing `observeIdentity()`; replace it with your actual class name or an appropriate method reference.

What each assertion proves:

1. `assertSame(worker, worker)` proves **the exact same Thread** processed multiple tasks. The test cannot pass merely because the scheduler happened to route users to different threads.
2. Alice sees Alice and Bob sees Bob: context is bound **per submission**, not pinned to one user on the executor.
3. Anonymous sees `<none>`: an unauthenticated task does not inherit the previous user.
4. `rawAfterward` sees `<none>`: outside the wrapper, the worker holds no leftover context from Alice or Bob. This is a direct assertion on **thread pool cleanup**, not only on return values through the wrapper.

In production code using real services, also verify that returned data and access checks match the principal rather than only reading `Authentication.getName()`. For instance, Alice must not view Bob's records, and an anonymous task must not invoke an authenticated endpoint.

### 5.3. Exceptions Must Not Leave Context Behind

```java
@Test
void failedTaskStillCleansWorkerContext() throws Exception {
    ExecutorService raw = Executors.newSingleThreadExecutor();
    ExecutorService secured =
        new DelegatingSecurityContextExecutorService(raw);

    try {
        Callable<String> crashes = () -> {
            throw new IllegalStateException("simulated failure");
        };

        Future<String> failed = submitAs(
            "alice", () -> secured.submit(crashes));

        assertThrows(ExecutionException.class,
            () -> failed.get(2, TimeUnit.SECONDS));

        Seen next = raw.submit(
            AsyncContextTest::observeIdentity)
            .get(2, TimeUnit.SECONDS);

        assertEquals("<none>", next.username());
    } finally {
        raw.shutdownNow();
    }
}
```

This test verifies cleanup even when the task throws an exception. Cancellation, timeouts, and shutdown tests can be added per application needs; cancelling a future **does not replace** verifying that the worker is cleaned up once the task actually finishes.

## 6. @Async: Must Use the Configured Executor

An `@Async` method does not automatically ensure context from an HTTP request is transferred to the worker pool. You can use `DelegatingSecurityContextAsyncTaskExecutor` wrapping a `ThreadPoolTaskExecutor`:

```java
@Configuration
@EnableAsync
class AsyncConfiguration {

    @Bean("securityAwareExecutor")
    AsyncTaskExecutor securityAwareExecutor() {
        ThreadPoolTaskExecutor raw = new ThreadPoolTaskExecutor();
        raw.setCorePoolSize(1);
        raw.setMaxPoolSize(1);
        raw.setQueueCapacity(16);
        raw.setThreadNamePrefix("audit-worker-");
        raw.initialize();

        return new DelegatingSecurityContextAsyncTaskExecutor(raw);
    }
}

@Service
class AsyncAuditService {
    @Async("securityAwareExecutor")
    public CompletableFuture<String> currentUser() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();
        String name = authentication == null
            ? "<none>" : authentication.getName();
        return CompletableFuture.completedFuture(name);
    }
}
```

`DelegatingSecurityContextAsyncTaskExecutor` does not need to hold a fixed `Authentication`. It captures the caller's security context when the task is handed to the executor; the wrapper applies the context on the worker. `ThreadPoolTaskExecutor` is configured with a single worker in this lesson so reuse is clearly observable.

Test with Spring TestContext:

```java
@SpringBootTest
class AsyncAuditIT {
    @Autowired AsyncAuditService auditService;

    @Test
    @WithMockUser(username = "alice")
    void asyncTaskReceivesTestPrincipal() throws Exception {
        assertEquals("alice",
            auditService.currentUser().get(2, TimeUnit.SECONDS));
    }

    @Test
    void noUserDoesNotInheritPreviousPrincipal() throws Exception {
        assertEquals("<none>",
            auditService.currentUser().get(2, TimeUnit.SECONDS));
    }
}
```

The two test methods demonstrate independence across TestContext lifecycles; do not rely on JUnit execution order to assume the first method necessarily runs before the second. The single-method test in section 5 is stronger evidence of Alice → Bob → anonymous order on **the same worker**.

**Proxy note:** `@Async` is executed by Spring when called through a managed bean. Internal calls like `this.currentUser()` from the same instance may bypass the proxy and execute synchronously. If a test instantiates `new AsyncAuditService()` directly, the annotation will not activate either.

### 6.1. Can a Custom TaskDecorator Replace the Wrapper?

`ThreadPoolTaskExecutor` allows configuring a `TaskDecorator`, yet a decorator built to propagate tracing, MDC, or custom context may not propagate `SecurityContext` properly. If writing one yourself, at minimum you must:

- Capture the **submitting thread's** identity, rather than using a fixed value from an earlier task.
- Apply the identity to the worker for the duration of the task.
- Ensure `finally` clears or restores context even if the task fails.
- Avoid sharing a mutable `SecurityContext` across multiple tasks.
- Check how the decorator and executor wrapper interact so context is not applied twice or restored incorrectly.

Prefer Spring Security's built-in wrappers when the goal is solely propagating security context. Whether using a decorator or a wrapper, always include tests simulating worker reuse and exceptions as in section 5.

## 7. Spring MVC Callable and DeferredResult Have Different Levels of Support

With Servlet MVC, Spring Security integrates with Spring MVC's asynchronous `Callable` handling. When a request goes through the standard filter chain (including `WebAsyncManager` integration), the request's context can be propagated to the `Callable` executed by MVC.

```java
@RestController
class ServletAsyncController {

    @GetMapping("/api/async/me")
    Callable<String> me() {
        return () -> {
            Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();
            return auth.getName();
        };
    }
}
```

Testing with `MockMvc` requires performing **async dispatch**, not stopping at the initial request:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class ServletAsyncIdentityIT {
    @Autowired MockMvc mvc;

    @Test
    void callableReceivesAuthenticatedPrincipal() throws Exception {
        MvcResult pending = mvc.perform(
                get("/api/async/me").with(user("alice")))
            .andExpect(request().asyncStarted())
            .andReturn();

        mvc.perform(asyncDispatch(pending))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }
}
```

Common static imports are `SecurityMockMvcRequestPostProcessors.user`, `MockMvcRequestBuilders.get/asyncDispatch`, and `MockMvcResultMatchers.request/status/content`.

**Do not generalize Spring MVC `Callable`'s mechanism to all async code.** A `DeferredResult` may be completed by another thread coordinated by the application or a messaging system; that callback needs explicit context propagation if it must perform permission checks. Similarly, a manually created `CompletableFuture.supplyAsync(...)` does not default to using a Spring Security-integrated executor.

## 8. WebFlux: Reactor Context Changes the Isolation Scope

In WebFlux, Spring Security places the authentication context in **Reactor Context**, bound to each subscription. Having publishers execute on the same scheduler worker does not mean they share an authentication. Read identity via:

```java
Mono<String> currentUser() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName)
        .defaultIfEmpty("<none>");
}
```

Do not use `SecurityContextHolder.getContext()` inside an async operator to guess the request's user. Reactor Context travels across `publishOn`/`subscribeOn` within the same pipeline, whereas ThreadLocal has no per-subscription semantics.

### 8.1. Testing the Same Reactor Scheduler with Three Separate Subscriptions

```java
@Test
void reactorContextIsIsolatedAcrossSubscriptions() {
    Scheduler scheduler = Schedulers.newSingle("security-context-test");
    try {
        Authentication aliceAuth =
            new TestingAuthenticationToken(
                "alice", "N/A", "ROLE_USER");
        Authentication bobAuth =
            new TestingAuthenticationToken(
                "bob", "N/A", "ROLE_USER");

        Mono<String> identity =
            ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName)
                .defaultIfEmpty("<none>");

        Mono<String> alice = identity.subscribeOn(scheduler)
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(aliceAuth));
        Mono<String> bob = identity.subscribeOn(scheduler)
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(bobAuth));
        Mono<String> anonymous = identity.subscribeOn(scheduler);

        StepVerifier.create(Flux.concat(alice, bob, anonymous))
            .expectNext("alice", "bob", "<none>")
            .verifyComplete();
    } finally {
        scheduler.dispose();
    }
}
```

This test verifies Reactor Context per subscription. `Schedulers.newSingle(...)` intentionally uses a single worker; `contextWrite(withAuthentication(...))` attaches identity per pipeline branch. `identity` is not a global variable holding the "current user"; it is a publisher reading context at subscribe time.

Do not use `Thread.sleep(...)` or rely on thread names to infer identity. If a publisher branches off with a separate `subscribe()` or crosses a callback API unaware of Reactor Context, verify context propagation across that boundary.

### 8.2. Testing WebFlux HTTP with WebTestClient

With a WebFlux application context:

```java
WebTestClient client =
    WebTestClient.bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();
```

Suppose the following handler reads `ReactiveSecurityContextHolder` and returns `username`:

```java
@RestController
class ReactiveIdentityController {
    @GetMapping("/api/me")
    Mono<Map<String, String>> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(auth -> Map.of("username", auth.getName()));
    }
}
```

Test two requests with different principals:

```java
@Test
void webFluxRequestsDoNotReuseThePreviousPrincipal() {
    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("alice"))
        .get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("alice");

    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("bob"))
        .get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("bob");
}
```

This test belongs to a class that configures `client` and loads a real `SecurityWebFilterChain`. For endpoints requiring authentication, add an anonymous case expecting `401` or a redirect depending on the entry point. If the app uses `WebTestClient.bindToServer()` over real HTTP, `@WithMockUser` in JUnit and test-side `mockUser()` do not carry identity over the network; send real HTTP Basic credentials, session cookies, or Bearer tokens instead.

### 8.3. Isolation Under Concurrent Execution

Testing Alice then Bob sequentially verifies scheduler reuse; however, applications with concurrent workloads should add tests where:

- Two requests A and B run concurrently with different identities, using a latch, virtual time, or coordinated publishers to force interleaving.
- Response A always reflects user A and response B always reflects user B; no cross-tenant reads or writes occur.
- If one pipeline errors or is cancelled, the other pipeline continues with its own Reactor Context intact.
- `flatMap`, `publishOn`, and `subscribeOn` branches run under the right context when composed, without calling detached `subscribe()`.

Do not rely on tests that depend on lucky timing. When verifying isolation under contention, coordinate publishers/executors with deterministic test synchronization primitives rather than hoping machine load reproduces a bug.

## 9. JWT, OAuth2/OIDC, and SecurityContext Should Not Be Treated as Identical

Depending on the authentication mechanism, `Authentication.getPrincipal()` can be `UserDetails`, `Jwt`, `OAuth2User`, `OidcUser`, or a custom principal. Context leakage across a worker pool can lead to using the wrong token, wrong internal account, or tenant exposure.

| Test type | Mocked identity | Does it verify real identity creation? | What to watch in async runs |
| --- | --- | --- | --- |
| `@WithMockUser(username = "alice")` | Test-supplied user-style principal and authorities | No | Propagate context per task, clean up worker |
| `MockMvc.with(user("alice"))` | Servlet request with mock user | No | Keep filter chain; test `asyncDispatch` if using MVC Callable |
| `WebTestClient.mutateWith(mockUser("alice"))` | Principal for WebFlux test request | No | Reactor Context per subscription |
| `jwt()` or `mockJwt()` | Mocked JWT principal/authorities | Does not verify signature | Do not retain user A's `JwtAuthenticationToken` for B |
| `oauth2Login()`/`oidcLogin()`, `mockOidcLogin()` | Mocked authenticated OAuth2/OIDC principal | Does not run authorization-code callback | Keep local account, roles, and tokens isolated per principal |
| Real signed Bearer JWT / real HTTP Basic login | Identity created via real filter/decoder/provider | Yes, within the fixture scope | Check identity across async boundaries and no leak across worker reuse |

A `@WithMockUser` test proves the service works given an existing principal; it does not prove JWT/OIDC callbacks, `UserDetailsService`, or password encoders work. To prove HTTP authentication flows, send credentials/tokens through the entry point and keep the appropriate filter chain/decoder active.

When an **outbound OAuth2 authorized client** must be passed to a background task, `SecurityContext` does not automatically solve storing access tokens or refresh tokens. `OAuth2AuthorizedClient` is managed by registration and principal/authorized client store; never pull token A from a singleton and attach it to request B. Write dedicated tests for authorized client selection and failure handlers.

## 10. SecurityContext Differs from MDC, Tenant Context, and Transaction Context

Some systems also carry MDC logging, tenant IDs, trace/span data, locale, and transactions. Each context type has its own propagation mechanism. Wrapping an executor with `DelegatingSecurityContextExecutorService` only solves **Spring SecurityContext**; it does not guarantee MDC, tenant resolvers, or transactions propagate properly.

Common hazards:

1. Bob's security context is right, yet MDC still logs `user=alice` from the previous task.
2. Authentication belongs to the right user, yet `ThreadLocal<TenantId>` was not cleared and queries the old tenant.
3. An interceptor reads the tenant from MDC instead of the authenticated principal, inadvertently trusting untrusted data.
4. A task fails mid-way; cleanup runs for `SecurityContext` but does not run for the tenant context.

If the application still keeps custom `ThreadLocal` state, enforce its own `try/finally` lifecycle—or better yet, derive the tenant from the verified identity and pass needed values via immutable parameters. Isolation tests should assert both principal and tenant ID; user-level security that overlooks tenant isolation can still leak data.

### 10.1. Do Not Treat Trace IDs as Security Identity

Trace IDs and correlation IDs serve observability, not authorization. Never use client-sent trace headers to select a user or tenant. Security identity must come from verified `Authentication` and active authorization policies.

## 11. Designing a Sufficiently Strong Leak-Prevention Test Suite

A regression test suite should cover these axes:

| Scenario | Must verify |
| --- | --- |
| Alice then Bob on the same worker | Bob sees Bob, not Alice |
| Alice then anonymous | Anonymous task does not inherit authentication |
| Task throws an exception | Context is cleared despite task failure |
| Task is cancelled | No leftover context remains once the worker truly completes |
| Permission-denied operation | No repository/client side effects invoked |
| Long-lived reused scheduler/task | Context does not depend on task ordering |
| Interleaved Reactive requests | Each subscriber keeps its own principal |
| JWT/OIDC with distinct scopes/tenants | Does not use another user's token or authorities |
| Initial submitting thread has a pinned user | Does not pass that user to a task meant to run anonymously |
| Test cleanup | Shut down/dispose executors and schedulers without polluting subsequent tests |

Example test blocking side effects in Spring Security Test:

```java
@Test
@WithMockUser(username = "alice", roles = "VIEWER")
void deniedIdentityMustNotWrite() {
    // A @PreAuthorize("hasRole('EDITOR')") service injected by Spring.
    StepVerifier.create(documentService.update("doc-7"))
        .expectError(AccessDeniedException.class)
        .verify();

    verifyNoInteractions(documentGateway);
}
```

The example above belongs to a **Reactive Method Security** test suite with `@EnableReactiveMethodSecurity`, a real `DocumentService`, and a mocked `DocumentGateway`. It is not a test for a ThreadLocal executor. It provides complementary proof that preventing identity leaks must pair with authorization blocking unauthorized actions.

### 11.1. Checks That Create a False Sense of Security

- **Running only one user:** Cannot detect context retained from a prior user.
- **Multi-threaded pool without checking thread reuse:** Tasks may land on different workers and hide the bug.
- **Using `@WithMockUser("admin")` in every test:** Fails to verify regular-user and anonymous authorization.
- **Mocking `SecurityContextHolder` or security services directly:** The test skips the very propagation/cleanup mechanism needing verification.
- **Asserting only HTTP 403:** CSRF or another matcher could be blocking the request; context may still be wrong.
- **Reading `SecurityContextHolder` inside Reactive code:** Results depend on the thread and do not reflect the subscription's Reactor Context.
- **Calling `Thread.sleep(...)` to create races:** Tests become flaky and do not guarantee deterministic worker reuse.
- **Assuming context clears automatically when a task returns:** Only true if an actual wrapper or cleanup lifecycle runs; verify it explicitly.

## 12. Hands-On Exercise

Build an application with an async report export feature, `ROLE_REPORTER` permissions, and multi-tenant data. Implement two variants: Servlet using `@Async`/executor pool, and Reactive using `Mono`/`Flux` on a shared scheduler.

1. Start with a single-worker executor, manually call `setContext(alice)` without cleanup; run the next task and prove the leak with an assertion in a demonstration test.
2. Switch to `DelegatingSecurityContextExecutorService` or `DelegatingSecurityContextAsyncTaskExecutor`, without using a fixed context across all users.
3. In a single test, submit Alice → Bob → anonymous on the same worker. Assert the right users and that the worker thread was actually reused.
4. Create a task that throws an exception, then submit an anonymous task to verify context is cleared after failure.
5. For `@Async`, write a `@WithMockUser` test calling the bean through the proxy and an unauthenticated test; compare with internal `this.method()` calls.
6. For Spring MVC `Callable`, use `MockMvc.asyncDispatch` and a real `SecurityFilterChain`. For custom callbacks outside MVC, add explicit propagation.
7. For WebFlux, use `ReactiveSecurityContextHolder` and `contextWrite(withAuthentication(...))`; run two identities and an anonymous publisher on the same Reactor scheduler.
8. Wire `WebTestClient.apply(springSecurity())`, test `mockUser("alice")`/`mockUser("bob")` plus an anonymous request; verify 200/401/403 per entry point and role matcher.
9. If using JWT/OAuth2/OIDC, add tests for the right principal type and differing scopes/tenants. Explain why mock helpers do not prove real signatures or callbacks.
10. Add tests for errors, cancellation, stale tenant/MDC state, and verify write operations are never called when unauthorized.

**Acceptance criteria:** Across every worker/scheduler reuse, the current task's identity comes from **the task's or subscription's own context**, never from leftover values from a previous user. Unauthorized tasks produce no side effects; all success, denial, and error paths are tested; tests never mutate the JVM-wide `SecurityContextHolder` strategy.

**Takeaway:** `SecurityContextHolder` is typically bound to a thread, while thread pools serve many users. You must **propagate and clean up context per task** with an appropriate mechanism. In Reactive apps, use **per-subscription Reactor Context**. The most important test is not "Alice has the right identity", but **Alice → Bob → anonymous on the same worker always keeps independent identities and leaves no trace behind**.
