# Verifying Context Restoration After Successful or Failed Tasks

An asynchronous test might verify that a task sees the username `alice`, yet still miss a serious security bug: **after the task finishes, the thread in the thread pool still holds Alice's `SecurityContext`**. The next task executed on the same worker thread risks seeing the stale identity and performing actions under privileges that do not belong to it.

This lesson belongs to the **Asynchronous Execution and Context** chapter in the **SPRING_SECURITY_TESTING** module. The goal is to verify authentication, authorization, and practical HTTP protection using `spring-security-test`, focusing on **testing `SecurityContext` setup and restoration even when a task throws an exception**. We use deterministic ordering examples on Servlet/Java thread pools, then connect them to `@Async`, MockMvc, WebFlux, WebTestClient, JWT, and OAuth2/OIDC.

## 1. Why Must Restoration Be Tested?

In a Servlet application, `SecurityContextHolder` typically uses the `MODE_THREADLOCAL` strategy: `Authentication` lives in the context bound to the current thread. A request may authenticate as Alice, yet if the application pushes work to an executor, that runs on **another thread**.

Visualize the execution flow:

```text
HTTP request thread                    Thread pool worker thread
-------------------                    -------------------------
SecurityContext = alice                SecurityContext = (empty or previous)
   |
   +---- submit(task)  --------------> SecurityContext = alice  [intentionally propagated]
                                             |
                                             +-- run business logic
                                             |
                                             +-- succeeds OR throws error
                                             |
                                        RESTORE previous SecurityContext
                                        (or clear if previously empty)
```

**Restoration** does not always mean calling `clearContext()`. When a wrapper enters a worker thread, it must remember the context **already present on that worker**. When the task ends, it must put the original context back; if the thread initially had no authentication, it must return to an unauthenticated state. This holds for both success and exception paths.

Questions that must be tested explicitly:

| Question | Test condition |
| --- | --- |
| Does the task see the propagated Authentication? | Inside the task, `getAuthentication().getName()` is `alice` |
| Does a normally completing task dirty the worker? | After the task, the worker holds the context it had **before the task** |
| Does a task throwing an exception dirty the worker? | The exception propagates to the caller, **while** the worker's context is restored |
| What if the worker initially had no authentication? | After the task, `getAuthentication()` is still `null` |
| Is the submitting thread's context altered? | The caller keeps its pre-submit authentication |
| Does the next task on the same worker accidentally see Alice? | No; it only sees its own policy-defined context |

Checking only that `Future.get()` returns an expected value provides no evidence of **context cleanup**.

## 2. How Is Context Propagated in Spring Security?

`SecurityContextHolder.getContext()` returns the current thread's `SecurityContext`; typically the context holds an `Authentication`. Spring Security provides classes to run code with an intentional context:

- `DelegatingSecurityContextRunnable`: wraps a `Runnable`, sets the target context before running the delegate, and restores the prior context in a `finally` block.
- `DelegatingSecurityContextCallable<V>`: the same mechanism for `Callable<V>`, allowing a return value or thrown exception.
- `DelegatingSecurityContextExecutor` and other executor wrappers: automatically wrap tasks on submission to avoid scattering set/restore logic everywhere.
- `DelegatingSecurityContextAsyncTaskExecutor`: wrapper for `AsyncTaskExecutor`, suitable when the application uses `@Async` or Spring Task mechanisms.

Conceptual example of what happens inside the wrapper:

```java
// Explanatory PSEUDOCODE, not a copy of Spring Security source.
SecurityContext previousOnWorker = SecurityContextHolder.getContext();

try {
    SecurityContextHolder.setContext(contextForTask);
    delegate.run();
} finally {
    // If previousOnWorker is an empty context, the implementation may clear.
    SecurityContextHolder.setContext(previousOnWorker);
}
```

`finally` is the decisive part. If the delegate throws `IllegalStateException`, Java still executes `finally` to put the context back. Do not implement your own wrapper that just calls `setContext()` and `run()` while forgetting restoration.

### Do Not Confuse This with the InheritableThreadLocal Strategy

`SecurityContextHolder.MODE_INHERITABLETHREADLOCAL` can propagate context when **creating a new child thread**, yet it does not safely solve **thread pools reusing workers**. Threads created before a request arrives may not receive the context; conversely, a thread that inherited context at creation time may keep inappropriate information while handling another user's tasks.

Do not switch the entire application to `MODE_GLOBAL` or `MODE_INHERITABLETHREADLOCAL` just to make an async test pass. Use an explicit context propagation mechanism and test cleanup.

## 3. Right and Wrong Behavior When Workers Are Reused

Suppose an executor has only **one worker**. Before receiving work, the worker holds context `worker-original` (set intentionally in the test for easy identification). The caller wants to run a task with context `alice`.

Correct behavior:

```text
Worker before task:       worker-original
Task running:             alice
Task succeeds:            worker-original

Worker before task:       worker-original
Task running:             alice
Task throws IllegalStateException:
                          worker-original
```

Wrong behavior:

```java
// ANTI-PATTERN: do not use in production.
executor.submit(() -> {
    SecurityContextHolder.setContext(aliceContext);
    doWork(); // May throw an exception.
    // Fails to restore the old context.
});
```

This bug might not show up in the first test because Alice's task still runs with the right permissions. It surfaces when another task runs on **the same worker** and reads Alice from `SecurityContextHolder`.

You must prove both: **context inside the task** and **context on the worker after the task**, rather than assuming the wrapper is clean just because no exception occurred.

## 4. JUnit 5 Example Testing Both Success and Failure Paths

The example below uses `DelegatingSecurityContextRunnable` and `Executors.newSingleThreadExecutor()`. Having a single worker makes test ordering reliable: once `submit(...).get()` completes, the next `submit` executes on **the exact same worker**.

Dependencies for a Spring Boot 3.x / Spring Security 6.x project:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The `SecurityContextHolder`, `@Async`, and MockMvc examples use a Servlet application. To run the standalone Reactive example with `StepVerifier` in section 9, use the corresponding WebFlux module with `spring-boot-starter-webflux` and add `testImplementation("io.projectreactor:reactor-test")`; there is no need to convert the entire MVC application to WebFlux just to run the Reactor Context test.

Below is a standalone JUnit 5 test class that can be placed under `src/test/java`:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.concurrent.DelegatingSecurityContextRunnable;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class SecurityContextRestorationTests {

    private ExecutorService worker;

    @BeforeEach
    void startWorker() {
        worker = Executors.newSingleThreadExecutor();
    }

    @AfterEach
    void cleanUp() throws Exception {
        try {
            // Clear any context created for the worker during the test.
            worker.submit(SecurityContextHolder::clearContext)
                .get(2, TimeUnit.SECONDS);
        } finally {
            worker.shutdownNow();
            SecurityContextHolder.clearContext();
        }
    }

    @Test
    void successfulTaskRestoresPreviousWorkerContext() throws Exception {
        SecurityContext original = contextFor("worker-original");
        SecurityContext alice = contextFor("alice");

        // Create a baseline ONLY to test restoration, not a standard
        // way to assign identity to a production thread pool.
        worker.submit(() -> SecurityContextHolder.setContext(original))
            .get(2, TimeUnit.SECONDS);

        AtomicReference<String> seenInside = new AtomicReference<>();

        Future<?> task = worker.submit(
            new DelegatingSecurityContextRunnable(
                () -> seenInside.set(currentPrincipalName()),
                alice));

        task.get(2, TimeUnit.SECONDS);

        assertThat(seenInside.get()).isEqualTo("alice");
        assertThat(currentNameOnWorker()).isEqualTo("worker-original");
    }

    @Test
    void failingTaskAlsoRestoresPreviousWorkerContext() throws Exception {
        SecurityContext original = contextFor("worker-original");
        SecurityContext alice = contextFor("alice");

        worker.submit(() -> SecurityContextHolder.setContext(original))
            .get(2, TimeUnit.SECONDS);

        AtomicReference<String> seenInside = new AtomicReference<>();

        Future<?> task = worker.submit(
            new DelegatingSecurityContextRunnable(() -> {
                seenInside.set(currentPrincipalName());
                throw new IllegalStateException("business failure");
            }, alice));

        assertThatThrownBy(() -> task.get(2, TimeUnit.SECONDS))
            .isInstanceOf(ExecutionException.class)
            .hasCauseInstanceOf(IllegalStateException.class);

        assertThat(seenInside.get()).isEqualTo("alice");
        // Throwing an exception MUST NOT leave Alice on the worker.
        assertThat(currentNameOnWorker()).isEqualTo("worker-original");
    }

    @Test
    void emptyWorkerContextRemainsUnauthenticatedAfterTask()
            throws Exception {

        worker.submit(SecurityContextHolder::clearContext)
            .get(2, TimeUnit.SECONDS);

        Future<?> task = worker.submit(
            new DelegatingSecurityContextRunnable(() -> {
                assertThat(currentPrincipalName()).isEqualTo("alice");
            }, contextFor("alice")));

        task.get(2, TimeUnit.SECONDS);

        // An empty context may be created when calling getContext();
        // check Authentication, do not compare context to null.
        assertThat(currentNameOnWorker()).isEqualTo("<anonymous>");
    }

    @Test
    void submittingThreadIsNotReplacedByWorkerContext()
            throws Exception {

        SecurityContextHolder.setContext(contextFor("caller"));
        SecurityContext alice = contextFor("alice");

        Future<?> task = worker.submit(
            new DelegatingSecurityContextRunnable(() -> {
                assertThat(currentPrincipalName()).isEqualTo("alice");
            }, alice));

        task.get(2, TimeUnit.SECONDS);

        assertThat(currentPrincipalName()).isEqualTo("caller");
        assertThat(currentNameOnWorker()).isEqualTo("<anonymous>");
    }

    private String currentNameOnWorker() throws Exception {
        return worker.submit(
            SecurityContextRestorationTests::currentPrincipalName)
            .get(2, TimeUnit.SECONDS);
    }

    private static String currentPrincipalName() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        return authentication == null
            ? "<anonymous>"
            : authentication.getName();
    }

    private static SecurityContext contextFor(String name) {
        SecurityContext context = SecurityContextHolder.createEmptyContext();

        context.setAuthentication(new UsernamePasswordAuthenticationToken(
            name,
            "N/A",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))));

        return context;
    }
}
```

### What the Four Tests Prove

| Test | Inside task | On worker after task | What was verified |
| --- | --- | --- | --- |
| `successfulTaskRestoresPreviousWorkerContext` | Alice | `worker-original` | Restoration after **success** |
| `failingTaskAlsoRestoresPreviousWorkerContext` | Alice, then throws error | `worker-original` | Restoration on the **exception** branch |
| `emptyWorkerContextRemainsUnauthenticatedAfterTask` | Alice | No Authentication | Cleanup when the worker was initially empty |
| `submittingThreadIsNotReplacedByWorkerContext` | Alice | Empty; caller remains `caller` | Does not accidentally mutate caller context |

In the failure test, `Future.get()` throws `ExecutionException` wrapping the `IllegalStateException` thrown by the delegate. Asserting only the exception **is not enough**: the subsequent line re-reading the worker is the proof that context was restored.

**Intentional use of `worker-original`:** this is a synthetic context designed to catch wrappers that merely call `clearContext()` instead of restoring the previous state. A real application should not leave arbitrary authentications sitting on thread pool workers.

## 5. Do Not Let Tests Cause SecurityContext Leaks Themselves

Context testing is part of a system sharing threads inside the test process. If a fixture sets a context without cleanup, subsequent tests may fail even when production code is correct.

In the JUnit example, `@AfterEach` performs two separate steps:

1. Submits a `SecurityContextHolder.clearContext()` task to the **worker thread** before shutting down, so no context remains there.
2. Calls `SecurityContextHolder.clearContext()` on the **JUnit test thread** because `SecurityContextHolder` uses `ThreadLocal`.

Calling `SecurityContextHolder.clearContext()` on the test thread **does not clear** another worker thread's context. This is a common reason a test appears to clean up while still leaving the thread pool dirty.

If a test uses `@WithMockUser`, `WithSecurityContextTestExecutionListener` sets up and tears down context according to the test method lifecycle. However, that mechanism **does not automatically clean up worker threads created by the application**. When a test manually calls `setContext()` on another thread, pair it with corresponding cleanup.

Do not use `Thread.sleep(500)` to guess whether a task has finished. `Future.get(timeout)`, `CountDownLatch`, or explicit synchronization is more reliable and avoids flaky CI results.

### Reference Passing Rather Than Automatic Deep-Copy

`DelegatingSecurityContextRunnable` accepts a `SecurityContext` object. This is not an automatic "immutable snapshot": if multiple threads concurrently modify `Authentication` or the shared context itself, races and unexpected mutations can occur.

When constructing an isolated test context, for instance, use `SecurityContextHolder.createEmptyContext()` and place the `Authentication` inside that context. In real applications, avoid mutating a shared context after submitting a task. If you need a permission snapshot at submission time, design immutable data, isolate required permissions, and re-verify when necessary; do not assume reference copying provides isolation.

## 6. Choosing an Executor Wrapper for @Async

In a Spring service, wrapping every `Runnable` manually is not always convenient. You can configure an executor decorated with `DelegatingSecurityContextAsyncTaskExecutor`:

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.Async;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.task.DelegatingSecurityContextAsyncTaskExecutor;
import org.springframework.stereotype.Service;

@Configuration
@EnableAsync
class ApplicationAsyncConfig {

    @Bean("rawExecutor")
    ThreadPoolTaskExecutor rawExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("secured-work-");
        executor.initialize();
        return executor;
    }

    @Bean("securedExecutor")
    AsyncTaskExecutor securedExecutor(
            @Qualifier("rawExecutor") ThreadPoolTaskExecutor delegate) {
        // Do not pass a fixed context: captures the SecurityContext of
        // the task-submitting thread via the wrapper mechanism.
        return new DelegatingSecurityContextAsyncTaskExecutor(delegate);
    }
}

@Service
class ReportService {

    @Async("securedExecutor")
    public CompletableFuture<String> currentUser() {
        String username = SecurityContextHolder.getContext()
            .getAuthentication().getName();

        return CompletableFuture.completedFuture(username);
    }
}
```

With this setup, tasks submitted through `securedExecutor` carry the submitting thread's context and are restored by the wrapper after execution. When an application uses `@Async`, the method must be called through a **Spring proxy**; one method in the same bean calling its own `@Async` method directly usually does not trigger the async interceptor.

An integration test can use `@WithMockUser(username = "alice")`:

```java
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ReportServiceIntegrationTests {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(username = "alice")
    void asyncServiceSeesSubmittedPrincipal() throws Exception {
        assertThat(reportService.currentUser()
                .get(2, TimeUnit.SECONDS))
            .isEqualTo("alice");
    }
}
```

**Limitation:** the test above only proves `ReportService` sees Alice. To confirm **the worker restores context after both successful and failed tasks**, check the context on the worker after task execution as in section 4, or instrument/decorate the executor used in the test. Do not conflate both claims into one just because `@WithMockUser` works.

### Fixed Context vs. Caller Context

Some executor wrapper constructors accept a **fixed** `SecurityContext`. That fits certain background jobs designed to run under a dedicated technical identity, yet is very dangerous if misused for tasks acting on behalf of multiple users: every task could receive the same identity.

For per-request workloads, usually use a wrapper that captures context at **submission time**. Always test that Bob's task does not see Alice's `Authentication` when tasks run sequentially on the thread pool.

## 7. Asynchronous Spring MVC: Callable and MockMvc

Spring Security on Servlet integrates with Spring MVC's async `Callable` mechanism via `WebAsyncManagerIntegrationFilter`. When handling an MVC request returning a `Callable`, the request's context is bound so the callable block can see the appropriate `Authentication`. This does not mean every custom async source propagates context the same way; `DeferredResult` or `CompletableFuture.supplyAsync(...)` on arbitrary executors must be evaluated separately.

Illustrative controller:

```java
import java.util.concurrent.Callable;

import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AsyncIdentityController {

    @GetMapping("/async/identity")
    Callable<String> identity() {
        return () -> SecurityContextHolder.getContext()
            .getAuthentication().getName();
    }
}
```

If `SecurityFilterChain` permits logged-in users to reach `/async/identity`, test with MockMvc and `asyncDispatch`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AsyncIdentityMvcTests {

    @Autowired
    MockMvc mvc;

    @Test
    void securityContextIsAvailableInAsyncCallable()
            throws Exception {

        MvcResult pending = mvc.perform(get("/async/identity")
                .with(user("alice")))
            .andExpect(request().asyncStarted())
            .andReturn();

        mvc.perform(asyncDispatch(pending))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }
}
```

`user("alice")` is a **spring-security-test** helper: it mocks a user for the MockMvc request rather than verifying a real HTTP login. `asyncDispatch(pending)` is the essential step to process the MVC async result and assert the final response.

This MVC test verifies **propagation to the Callable** within one request. It does not yet prove worker thread cleanup after arbitrary exceptions; thread pool tests as in section 4 provide that complementary verification. If the application has an async endpoint that fails, test both the exception handler and the absence of stale authentication on subsequent requests or tasks.

## 8. Why Is CompletableFuture.supplyAsync Not Automatically Safe?

The snippet:

```java
CompletableFuture<String> future = CompletableFuture.supplyAsync(
    () -> SecurityContextHolder.getContext()
        .getAuthentication().getName());
```

typically defaults to running on `ForkJoinPool.commonPool()` and does not automatically copy the request thread's `SecurityContext`. With `MODE_THREADLOCAL`, `getAuthentication()` on the worker may be `null`. Switching the whole JVM to `MODE_INHERITABLETHREADLOCAL` to fix this does not guarantee proper propagation/restoration in thread pools.

If you must pass an `Executor` to `CompletableFuture`, pass one configured with proper propagation and test cleanup:

```java
CompletableFuture<String> future = CompletableFuture.supplyAsync(
    () -> SecurityContextHolder.getContext()
        .getAuthentication().getName(),
    securedExecutor);
```

Here `securedExecutor` is an executor wrapped with `DelegatingSecurityContext...` and injected from application configuration. If the `CompletableFuture` has multiple async stages, check which stage runs on which executor; context will not magically follow **every branch** if later stages switch to an undecorated executor.

Do not conclude that `SecurityContext` is restored just because a task returned a successful result while overlooking `exceptionally`, `handle`, or cancelled stages; tests must cover where work actually executes and the executor's cleanup policy.

## 9. Reactive Is a Different Model: Reactor Context

On Spring WebFlux, do not rely on ThreadLocal `SecurityContextHolder` to locate `Authentication` in Reactive operators. A `Mono`/`Flux` stream can switch threads via `publishOn()` or `subscribeOn()` while still belonging to the same subscription.

Spring Security Reactive uses `ReactiveSecurityContextHolder` and **Reactor Context**. "Restoration" in this model primarily means **one subscriber's context does not leak into another subscriber**, even when a branch completes with an error, rather than resetting ThreadLocal at the end of each `Runnable`.

Test example using `reactor-test` and `StepVerifier`:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveSecurityContextIsolationTests {

    private static Authentication auth(String name) {
        return new UsernamePasswordAuthenticationToken(
            name, "N/A",
            List.of(new SimpleGrantedAuthority("ROLE_USER")));
    }

    private static Mono<String> currentUser() {
        return ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName())
            .defaultIfEmpty("<anonymous>");
    }

    @Test
    void successAndErrorDoNotLeakBetweenSubscribers() {
        StepVerifier.create(currentUser().contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    auth("alice"))))
            .expectNext("alice")
            .verifyComplete();

        StepVerifier.create(
                currentUser()
                    .flatMap(name -> Mono.<String>error(
                        new IllegalStateException("failed for " + name)))
                    .contextWrite(
                        ReactiveSecurityContextHolder.withAuthentication(
                            auth("bob"))))
            .expectErrorMatches(error ->
                error instanceof IllegalStateException
                    && error.getMessage().equals("failed for bob"))
            .verify();

        StepVerifier.create(currentUser())
            .expectNext("<anonymous>")
            .verifyComplete();
    }
}
```

Here each `StepVerifier.create(...)` opens a **separate subscription**. Alice, Bob, and the unauthenticated subscriber do not share `SecurityContext` simply because an earlier branch succeeded or failed. `contextWrite` supplies context scoped to the defined reactive chain.

With `WebTestClient`, you can use `mockUser("alice")`, `mockJwt()`, `mockOAuth2Login()`, or `mockOidcLogin()` to test authorization in a WebFlux mock server configured with `springSecurity()`. Those helpers do not turn a fake JWT into a real bearer token sent to an out-of-process server. To test real JWT/OAuth2/OIDC authentication, supply valid credentials over HTTP with the appropriate decoder/provider.

## 10. Distinguishing Context Leaks from Business Errors

A task may throw an exception due to a database, network, or validation error rather than Spring Security. Tests **must not swallow exceptions** just to wait for context cleanup:

```text
Alice's task starts
   |
   +-- calls service -> error
   |
   +-- Future/CompletionStage reports failure
   |
   +-- worker context is restored
   |
   +-- Bob's task starts and sees only Bob
```

Both facts can be true simultaneously:

1. The task fails and the caller receives the exception per the API contract.
2. The worker thread does not retain the failed task's authentication.

A test that only calls `assertThrows(IllegalStateException.class, ...)` is insufficient. Likewise, a test that only checks context after calling `run()` directly on the **test thread** does not prove behavior on a real worker. Run the wrapper on an executor and inspect a subsequent task submitted **to the same worker**, as in section 4.

### Recommended Test Case Matrix

| Scenario | Inside task | State after task | What to assert |
| --- | --- | --- | --- |
| Task succeeds, worker initially empty | Alice | No authentication | Alice inside task, `null` afterward |
| Task succeeds, worker had prior context | Alice | Prior context | Restored instead of arbitrarily wiped |
| Task throws runtime exception | Alice, error | Prior or empty context as initially | `Future.get` reports error **and** context is restored |
| Bob's task runs after Alice's | Bob | State before Bob's task | No leakage of Alice's identity |
| No propagation wrapper | No guarantee of Alice | Per executor | Test can detect missing context; do not assume auto-inheritance |
| MVC `Callable` via MockMvc | Mocked request principal | Proper async response | `asyncStarted()` then `asyncDispatch()` |
| Reactive stream errors then new subscriber | Per-subscription context | No shared context | `StepVerifier` sees no stale identity |

## 11. Common Pitfalls

### Testing Only Task Output, Not the Worker Afterward

`assertThat(seenInside).isEqualTo("alice")` proves propagation, not restoration. Submit a fresh context-inspection task after the future finishes.

### Re-Reading Context on the Test Thread Instead of the Worker Thread

`SecurityContextHolder.getContext()` on the JUnit thread tells you nothing about the worker's `ThreadLocal`. Use `executor.submit(() -> SecurityContextHolder.getContext()...)` on the same executor; single-worker tests avoid measuring the wrong thread.

### Using Sleep to Wait for Tasks

`Thread.sleep` makes tests sensitive to CPU/CI speed and prone to races. `Future.get(timeout)` or a latch deterministically confirms the task finished before inspection.

### Assuming `@WithMockUser` Propagates Automatically to Every Executor

The annotation establishes `Authentication` within the Spring Security Test lifecycle, but does not guarantee a `CompletableFuture.supplyAsync()` on the common pool sees that context. Select an appropriately wrapped executor.

### Treating Exceptions as a Reason to Skip Cleanup

The failure path is often where context leaks occur most easily. Always verify cleanup on failure branches; wrappers rely on `finally` to restore state.

### Setting a Fixed SecurityContext for All Async Requests

A wrapper initialized with a fixed high-privilege context can accidentally run every task under that identity. When tasks are request-dependent, propagate the caller's context at submission time and test principal switching between Alice and Bob.

### Using ThreadLocal in WebFlux

`ReactiveSecurityContextHolder` works with Reactor Context. Accessing ThreadLocal `SecurityContextHolder` from `publishOn` may return `null` or an unintended identity. Use the reactive API and test multiple subscriptions.

## 12. Hands-On Exercises

1. Run `successfulTaskRestoresPreviousWorkerContext` and `failingTaskAlsoRestoresPreviousWorkerContext`. Explain why the same worker must see `worker-original` after both.
2. Write a broken `Runnable` that only calls `setContext(alice)` and `run()`, without `finally`. Use a test modeled on section 4 to prove `worker-original` is overwritten by Alice after the task.
3. Add a case where the worker is initially empty and the delegate throws an error. Assert `Future.get()` fails and `getAuthentication()` on the worker remains `null`.
4. Run Alice's task followed by Bob's task on a single-worker pool, each with its own context-propagating wrapper. Assert each task sees the right principal and the pool retains no identity afterward.
5. Use `@WithMockUser(username="alice")` to call `ReportService.currentUser()` through the Spring proxy. Then replace it with `CompletableFuture.supplyAsync()` without specifying an executor and explain why the result is no longer guaranteed.
6. Write a Spring MVC endpoint returning `Callable<String>`, then use MockMvc `request().asyncStarted()` and `asyncDispatch()` to verify the principal propagates into the callable.
7. Write a Reactive test with Bob attached via `ReactiveSecurityContextHolder.withAuthentication(...)` that throws `IllegalStateException`; verify the next subscriber does not automatically carry Bob's identity.
8. Design security tests for an async service handling JWT or OAuth2 principals: distinguish checking authorities from a mocked `Authentication` from verifying real JWT signatures/issuers or OAuth2 logins.

## 13. Key Takeaways

- **Propagation and restoration are two independent requirements.** A task seeing Alice does not mean the worker was cleaned up afterward.
- **Context must be restored on both success and exception paths.** Combine assertions inside the task, `Future.get`, and a follow-up check task on **the same worker**.
- **`DelegatingSecurityContextRunnable` and Spring Security's executor wrappers handle set/restore** so you avoid writing ThreadLocal logic without `finally`.
- **Do not confuse caller context with worker context.** Clearing context on the test thread cannot substitute for cleanup on the worker thread.
- **`@WithMockUser` and MockMvc help test mocked identities**, but do not automatically turn every executor into a `SecurityContext`-propagating executor.
- **Reactive uses Reactor Context instead of ThreadLocal.** With WebTestClient and WebFlux, test per-subscriber isolation and error paths under the Reactor model.
- **Do not relax HTTP authentication to make tests green.** When real JWT/OAuth2/OIDC is required, test tokens and filter chains through corresponding HTTP requests.

In **SPRING_SECURITY_TESTING**, the decisive question is not just **"Did the task receive the right SecurityContext?"** but also **"After every exit path, does the next thread or subscription's SecurityContext still stay strictly within its own scope?"** Only a test covering both questions truly protects an asynchronous system.
