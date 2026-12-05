# DelegatingSecurityContextRunnable and Callable: Propagating SecurityContext Across Asynchronous Tasks

A Servlet API can authenticate Alice successfully during an HTTP request, yet when the controller offloads work to an `ExecutorService`, the code running on the worker thread cannot find the `Authentication`. If the task needs to write audit logs, check permissions, or call a service protected by `@PreAuthorize`, losing identity can cause the operation to fail; even more dangerously, propagating context improperly can cause **the previous request's permissions to leak into the next request**.

In the **Asynchronous Execution and Context** chapter of **SPRING_SECURITY_TESTING**, we verify this problem using `spring-security-test`, JUnit, `MockMvc`, and compare with `WebTestClient`. The focus is **`DelegatingSecurityContextRunnable` and `DelegatingSecurityContextCallable` under the model the application uses**: ThreadLocal on Servlet, executors, or `@Async` on the imperative side; Reactor Context on WebFlux requires a different approach.

After this lesson, learners should be able to distinguish **authenticating a request**, **propagating context to another task**, **bounding privilege scope**, and **cleaning up SecurityContext after execution**. A passing `@WithMockUser` test on the request thread does not prove that identity was propagated to a thread pool.

## 1. Why Does SecurityContext Disappear When Switching Threads?

In a Servlet application, `SecurityContextHolder` uses the `MODE_THREADLOCAL` strategy by default. A `SecurityContext` holds the current `Authentication`, including the principal, authorities, and authentication state. That information is bound to the processing thread and does not automatically appear on another thread.

~~~text
HTTP request thread                     ExecutorService worker thread
-------------------                     -----------------------------
SecurityContextHolder                   SecurityContextHolder
  Authentication = Alice                  Authentication = null (common)
        |                                       ^
        +---- pool.submit(runnable) ------------+
                    [does not carry ThreadLocal over automatically]
~~~

Several components to distinguish:

| Component | Role | What it does not automatically guarantee |
| --- | --- | --- |
| `SecurityContextHolder` | Accesses the security context on the current thread | Automatically transfers `Authentication` to every thread in an executor |
| `SecurityContext` | Holds the processing `Authentication` | Being an immutable snapshot |
| `Runnable` | Task with no return value | Running under the request context that created the task |
| `Callable<V>` | Task that returns a result or throws an exception | Having the caller's authentication |
| `DelegatingSecurityContextRunnable` | Runs a delegate within a specified/captured `SecurityContext` | Automatically granting extra permissions or checking authorization |
| `DelegatingSecurityContextCallable<V>` | Same for a task returning a result | Automatically deciding when a principal loses permissions |

`Runnable` and `Callable` are Java concurrency types. Spring Security's wrappers do not replace `@PreAuthorize` or authentication providers; they **set the proper context so code runs under the chosen identity**.

~~~mermaid
sequenceDiagram
    participant HTTP as Request thread
    participant Pool as Executor / worker thread
    participant Task as Business task
    HTTP->>HTTP: Get Alice's SecurityContext
    HTTP->>Pool: Submit context-wrapped task
    Pool->>Pool: Save worker's existing context
    Pool->>Pool: Set Alice's context
    Pool->>Task: run() / call()
    Task-->>Pool: Result or exception
    Pool->>Pool: Clear/restore context in finally
    Pool-->>HTTP: Future completes
~~~

The most critical point is **restoring state after the task finishes even when an exception is thrown**. A worker thread may be reused for Bob immediately after Alice. If code calls `setContext(aliceContext)` manually and forgets to clean up, subsequent tasks risk seeing the Alice principal.

## 2. Two Ways to Create Wrappers: Runnable and Callable

In the standard `SecurityContextHolder` model, Spring Security provides two types:

~~~java
import org.springframework.security.concurrent.DelegatingSecurityContextRunnable;
import org.springframework.security.concurrent.DelegatingSecurityContextCallable;

SecurityContext selectedContext = SecurityContextHolder.getContext();

Runnable work = () -> auditCurrentUser();
Runnable securedWork =
    new DelegatingSecurityContextRunnable(work, selectedContext);

Callable<String> query = () ->
    SecurityContextHolder.getContext().getAuthentication().getName();

Callable<String> securedQuery =
    new DelegatingSecurityContextCallable<>(query, selectedContext);
~~~

With `Runnable`, the executor calls `run()` and there is no return value; state can be observed via an `AtomicReference`, latch, or mock. With `Callable<V>`, the executor calls `call()` and `Future<V>` can hold either a result or an error.

When an explicit context is needed, pass the `SecurityContext` argument directly. Overloads taking only the task may capture the current context at wrapper creation time; check the exact Javadoc/version used in your project so you do not mistake **when the context is captured**. When wrapping an executor in section 4, also distinguish a fixed context from a per-submission captured context.

### Creating a Dedicated Context for Tests

To avoid relying on whatever state happens to sit on the test thread, you can construct a mock `SecurityContext` and authentication directly in a fixture:

~~~java
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

static SecurityContext contextFor(String username, String authority) {
    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(
        UsernamePasswordAuthenticationToken.authenticated(
            username,
            "N/A",
            List.of(new SimpleGrantedAuthority(authority))));
    return context;
}
~~~

`createEmptyContext()` creates an object isolated from the context currently attached to the running thread. The value `N/A` is only a placeholder in tests; it is not a password verified by the system. Keep in mind that `SecurityContext` and even `Authentication` can contain mutable state: the wrapper keeps a reference to the passed context, **not an immutable snapshot copy**. When isolation is needed, create a new object per unit of work and do not concurrently mutate a context that is in use.

## 3. JUnit: Verifying Runnable Propagates Identity and Cleans the Thread Pool

The test example below does not need to boot a Spring application. It uses a single-worker executor to prove both **identity is present inside the delegate** and **no identity remains after the delegate finishes**:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.concurrent.DelegatingSecurityContextRunnable;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

class RunnableContextPropagationTest {

    @AfterEach
    void cleanTestThread() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void wrappedRunnableUsesAliceAndRestoresWorkerContext()
            throws Exception {
        SecurityContext alice = contextFor("alice", "ROLE_USER");
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            AtomicReference<String> observed = new AtomicReference<>();

            Runnable task = () -> {
                Authentication auth =
                    SecurityContextHolder.getContext().getAuthentication();
                observed.set(auth.getName());
            };

            Future<?> completed = pool.submit(
                new DelegatingSecurityContextRunnable(task, alice));
            completed.get(3, TimeUnit.SECONDS);

            assertThat(observed.get()).isEqualTo("alice");

            // Same worker thread, but outside the wrapper.
            Future<Authentication> after = pool.submit(() ->
                SecurityContextHolder.getContext().getAuthentication());
            assertThat(after.get(3, TimeUnit.SECONDS)).isNull();
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Place the `contextFor(...)` helper from section 2 in the same test class or a fixture class in test sources. The second assertion is the critical control check: if the wrapper did not clean up properly, the worker that just served Alice could leave an `Authentication` behind. Using `get(timeout, ...)` ensures the test does not hang forever if a task stalls.

**Note:** this test passes `SecurityContext` into the wrapper *as an argument*, without relying on `@WithMockUser`. It tests the wrapper's contract in a standard Spring Security environment; it does not prove that an authentication provider or HTTP filter ran.

### Same Principle with a Result-Returning Callable

~~~java
@Test
void callableReturnsTheIdentityFromItsOwnContext() throws Exception {
    SecurityContext bob = contextFor("bob", "ROLE_AUDITOR");
    ExecutorService pool = Executors.newSingleThreadExecutor();
    try {
        Callable<String> delegate = () ->
            SecurityContextHolder.getContext()
                .getAuthentication().getName();

        Callable<String> wrapped =
            new DelegatingSecurityContextCallable<>(delegate, bob);

        String result = pool.submit(wrapped).get(3, TimeUnit.SECONDS);
        assertThat(result).isEqualTo("bob");

        assertThat(pool.submit(() ->
                SecurityContextHolder.getContext().getAuthentication())
            .get(3, TimeUnit.SECONDS)).isNull();
    } finally {
        pool.shutdownNow();
    }
}
~~~

In the `Callable` test, add `import java.util.concurrent.Callable;` along with the imports from the previous example. Changing the principal Alice → Bob illustrates that the wrapper runs the task with the context passed to it, not a fixed identity bound to the thread pool. In practice, also add a test where the delegate throws an exception to prove context cleanup still happens on the failure path.

## 4. Wrapping the Executor Instead of Wrapping Each Task Manually

When an application calls an executor in many places, wrapping each `Runnable`/`Callable` is easy to forget. Spring Security also provides adapters such as `DelegatingSecurityContextExecutor`, `DelegatingSecurityContextExecutorService`, and `DelegatingSecurityContextAsyncTaskExecutor`.

### Mechanism for Capturing Context at Submission Time

~~~java
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;

ExecutorService rawPool = Executors.newSingleThreadExecutor();

// Do not pass a fixed SecurityContext to the constructor:
Executor securedExecutor = new DelegatingSecurityContextExecutor(rawPool);

// Caller currently holds Alice's SecurityContext:
SecurityContextHolder.setContext(contextFor("alice", "ROLE_USER"));
securedExecutor.execute(() -> auditCurrentUser());

// Another execute call when caller is Bob:
SecurityContextHolder.setContext(contextFor("bob", "ROLE_USER"));
securedExecutor.execute(() -> auditCurrentUser());

// In the application, manage lifecycle and shut down rawPool;
// in tests, clean up after waiting for tasks to finish.
~~~

With the constructor that takes no context argument, the wrapper executor captures the context at **work submission time** (on the thread calling `execute(...)`) and passes it to the worker. If you pass a specific `SecurityContext` to the executor constructor, tasks use **that fixed context**; this is only appropriate when you genuinely want everything to run with a preselected identity.

For example, a system job permitted to use a service account identity may use a fixed context, but that must be an explicit security decision, not a workaround to avoid "no Authentication" errors. For user tasks from Alice/Bob, **capturing context on each submission** is usually more appropriate.

### ExecutorService and Future

If the application needs `submit(...)` to receive a `Future`, use `DelegatingSecurityContextExecutorService` or wrap `Callable` manually. Example:

~~~java
ExecutorService raw = Executors.newFixedThreadPool(2);
ExecutorService secured =
    new DelegatingSecurityContextExecutorService(raw);

SecurityContextHolder.setContext(contextFor("alice", "ROLE_USER"));
Future<String> alice = secured.submit(() ->
    SecurityContextHolder.getContext().getAuthentication().getName());

SecurityContextHolder.setContext(contextFor("bob", "ROLE_USER"));
Future<String> bob = secured.submit(() ->
    SecurityContextHolder.getContext().getAuthentication().getName());

assertThat(alice.get(3, TimeUnit.SECONDS)).isEqualTo("alice");
assertThat(bob.get(3, TimeUnit.SECONDS)).isEqualTo("bob");

secured.shutdown();
SecurityContextHolder.clearContext();
~~~

This is illustrative code; in a real test, place wait and shutdown calls inside `try/finally` so the thread pool is guaranteed to shut down even if an assertion fails. When submitting two tasks with two principals, what must be confirmed is **no context mixing**. Do not reuse a single mutable `SecurityContext` and call `setAuthentication(...)` for Alice and Bob while both tasks are running: that is still the same shared object.

## 5. @Async: Using DelegatingSecurityContextAsyncTaskExecutor

In a Spring application, `@Async` typically submits work through a designated `TaskExecutor`. If a service uses `@Async` and needs to know the principal of the request that created the task, configure an executor that propagates `SecurityContext`:

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.annotation.Async;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.task.DelegatingSecurityContextAsyncTaskExecutor;
import org.springframework.stereotype.Service;

@Configuration
@EnableAsync
class SecuredAsyncConfiguration {

    @Bean("rawAuditExecutor")
    ThreadPoolTaskExecutor rawAuditExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(2);
        pool.setMaxPoolSize(4);
        pool.setQueueCapacity(32);
        pool.setThreadNamePrefix("audit-");
        pool.initialize();
        return pool;
    }

    @Bean("securityAwareAuditExecutor")
    AsyncTaskExecutor securityAwareAuditExecutor(
            @Qualifier("rawAuditExecutor") ThreadPoolTaskExecutor pool) {
        // This constructor captures context from each task-submitting thread,
        // instead of using one fixed principal for all requests.
        return new DelegatingSecurityContextAsyncTaskExecutor(pool);
    }
}

@Service
class AsyncAuditService {

    @Async("securityAwareAuditExecutor")
    public CompletableFuture<String> principalThatSubmittedWork() {
        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

        if (auth == null) {
            return CompletableFuture.completedFuture("<anonymous>");
        }
        return CompletableFuture.completedFuture(auth.getName());
    }
}
~~~

Conditions for the example to work as expected:

1. `@EnableAsync` is enabled.
2. `AsyncAuditService` is a Spring bean and is called **through the Spring proxy**, not via `new AsyncAuditService()` or self-invocation inside the same bean.
3. The `@Async` method uses the right executor, `securityAwareAuditExecutor`.
4. At the moment the call is **submitted to the executor**, the request/caller holds the corresponding `SecurityContext`.
5. Business code does not spin off work onto a second executor that does not propagate context.

Returning `CompletableFuture.completedFuture(...)` from the method body is compatible with the `@Async` proxy: the proxy itself runs the method on the executor and returns a future to the caller. If you call `CompletableFuture.supplyAsync(...)` **inside** the method, the new task moves to another pool unless an appropriate executor is passed; `@Async`'s context does not automatically follow into that new pool.

### Testing @Async with @WithMockUser

~~~java
import static java.util.concurrent.TimeUnit.SECONDS;
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class AsyncAuditSecurityTest {
    @Autowired
    AsyncAuditService audit;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void asyncTaskSeesAliceFromSubmittingTestThread()
            throws Exception {
        String observed =
            audit.principalThatSubmittedWork().get(3, SECONDS);
        assertThat(observed).isEqualTo("alice");
    }

    @Test
    @WithMockUser(username = "bob", roles = "AUDITOR")
    void subsequentTaskSeesBobInsteadOfPreviousUser()
            throws Exception {
        String observed =
            audit.principalThatSubmittedWork().get(3, SECONDS);
        assertThat(observed).isEqualTo("bob");
    }
}
~~~

The test needs both `SecuredAsyncConfiguration` and `AsyncAuditService` loaded in the Spring context. Spring Security Test attaches a mocked `Authentication` to the test thread for `@WithMockUser`; the executor wrapper transfers that information to the worker. Both cases verify that the task receives the submitter's identity, though they do not by themselves prove HTTP authentication was invoked.

Do not rely on test execution order between the two tests: JUnit may run them in a different order or in parallel. Each case must set up its own identity. For stronger leak testing, use **the same worker thread**, run Alice → Bob → an unauthenticated task, and assert all three outcomes. In that case, use a dedicated test executor fixture and coordinate explicitly via `Future`/`CountDownLatch` rather than relying on scheduler timing.

### CompletableFuture and Optional Executor

A context-switching task does not propagate automatically through `CompletableFuture.supplyAsync(...)` when using the common pool:

~~~java
// Common pool does not automatically capture the caller's SecurityContextHolder.
CompletableFuture<String> unsafeAssumption =
    CompletableFuture.supplyAsync(() ->
        SecurityContextHolder.getContext()
            .getAuthentication().getName());
~~~

The snippet above only illustrates a **wrong assumption** and should not be run as-is because `getAuthentication()` may be `null` and throw `NullPointerException`.

If you want to provide a context-propagating executor to `CompletableFuture`:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);
Executor secured = new DelegatingSecurityContextExecutor(pool);

// Caller holds the authenticated user's SecurityContext.
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> {
        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();
        return auth == null ? "<anonymous>" : auth.getName();
    }, secured);

// Wait for the future in test/application flow, then shut down the pool per lifecycle.
~~~

The `supplyAsync(Supplier, Executor)` method only requires an `Executor`, so `DelegatingSecurityContextExecutor` fits. For code using `submit(...)` and `Future` directly, `DelegatingSecurityContextExecutorService` or `DelegatingSecurityContextCallable` is a better fit.

Do not pass a user request's `SecurityContext` into a task meant to run for hours or after the user's session has been revoked without a dedicated policy. Propagating context does not re-verify permissions or session state after work submission. For long-running background jobs, consider an explicit **service identity**, or keep an immutable user ID and re-verify permissions when needed.

## 6. Servlet MVC Async Does Not Mean Every Custom Executor

In Spring MVC, a controller can return `Callable<T>` so the request is processed asynchronously. When Spring Security is properly integrated, `WebAsyncManagerIntegrationFilter` helps carry the security context into `Callable` execution managed by Spring MVC.

Controller example:

~~~java
import java.util.concurrent.Callable;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AsyncWhoAmIController {

    @GetMapping("/api/async/me")
    Callable<String> whoAmI() {
        return () -> {
            Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();
            return auth == null ? "<anonymous>" : auth.getName();
        };
    }
}
~~~

When `MockMvc` has the Spring Security filter chain configured:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@Test
void mvcCallableCanSeeItsRequestAuthentication() throws Exception {
    MvcResult pending = mockMvc.perform(get("/api/async/me")
            .with(user("alice")))
        .andExpect(request().asyncStarted())
        .andReturn();

    mockMvc.perform(asyncDispatch(pending))
        .andExpect(status().isOk())
        .andExpect(content().string("alice"));
}
~~~

In the test above, `MockMvc` needs `springSecurity()` configured or `@AutoConfigureMockMvc` on a Spring Boot application with Security enabled. Missing imports include `org.springframework.test.web.servlet.MvcResult` and JUnit's `@Test`. This test checks **Spring MVC async Callable** managed by the corresponding MVC and Security filter integration.

Do not infer that **all** asynchronous work started from a controller automatically carries `SecurityContext`. For instance, a controller that creates a `DeferredResult` and calls `executor.submit(...)` on a custom pool depends on how that pool is configured. In that case, wrapping the `Runnable`/`Callable` or executor is the explicit choice. Likewise, a `CompletableFuture` using the common pool is not automatically protected just because it was created inside an MVC request.

### Distinguishing MockMvc asyncDispatch from Runnable Tests

| Testing approach | Scope verified |
| --- | --- |
| `MockMvc.perform(...).andExpect(asyncStarted())` then `asyncDispatch` | Servlet async request, MVC integration, and HTTP result |
| `new DelegatingSecurityContextRunnable(...)` + executor | Context propagation when running a `Runnable` outside the HTTP pipeline |
| `new DelegatingSecurityContextCallable<>(...)` + `Future.get()` | Context and result of a `Callable` |
| `@Async` + `@WithMockUser` | Spring async proxy and executor configured in tests |

A well-structured suite does not mash all four into one test; each test should have a clear goal and clear evidence.

## 7. Reactive WebFlux: Use Reactor Context Instead of ThreadLocal Wrappers

`DelegatingSecurityContextRunnable` and `DelegatingSecurityContextCallable` are designed for code that relies on `SecurityContextHolder`/threads. In a WebFlux application, security context is normally passed through **Reactor Context** using the `ReactiveSecurityContextHolder` API:

~~~java
Mono<String> currentUser() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
}

Mono<String> forAlice =
    currentUser().contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(
            UsernamePasswordAuthenticationToken.authenticated(
                "alice", "N/A",
                List.of(new SimpleGrantedAuthority("ROLE_USER")))));

StepVerifier.create(forAlice)
    .expectNext("alice")
    .verifyComplete();
~~~

Here, `contextWrite(...)` propagates Authentication along the reactive subscription. It is not a `SecurityContextHolder.setContext(...)` operation on a thread. Standard Reactor operators typically preserve context along the subscription even across `publishOn` or `subscribeOn`, provided the pipeline is chained properly. Wrapping a `Runnable` with ThreadLocal APIs and assuming Reactor context will automatically appear is the wrong direction.

A WebFlux endpoint can return the principal name from Reactor Context:

~~~java
@RestController
class ReactiveWhoAmIController {

    @GetMapping("/api/reactive/me")
    Mono<String> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);
    }
}
~~~

Testing WebFlux with `WebTestClient` and `mockUser()`:

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@Test
void webFluxEndpointGetsAuthenticationFromReactorContext() {
    webTestClient.mutateWith(mockUser("alice"))
        .get()
        .uri("/api/reactive/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");
}
~~~

This snippet assumes WebFlux security context is enabled and `WebTestClient` is integrated with `spring-security-test`. `mockUser()` creates a mock principal to test HTTP protection and Reactor Context propagation; it does not verify username/password credentials or JWT signatures. When you want to test real Bearer JWT/OIDC tokens, send the token through the actual filter/decoder or corresponding login flow.

If Reactive code calls out to an imperative API outside Reactor, such as a library callback that does not reflect subscription context, an intentionally designed bridge is required. Do not use `MODE_INHERITABLETHREADLOCAL` as a blanket fix for WebFlux pipelines.

## 8. Testing Multiple Users on the Same Worker Thread

A severe bug occurs when Alice submits work, the worker keeps Alice's context, and then processes Bob's job while accidentally running under Alice's privileges. A single task returning the right principal is not enough to prove leak prevention. Test **multiple submissions to the same pool**:

~~~java
@Test
void executorUsesEachSubmittersContextAndLeavesNoStaleUser()
        throws Exception {
    ExecutorService raw = Executors.newSingleThreadExecutor();
    Executor secured = new DelegatingSecurityContextExecutor(raw);

    try {
        SecurityContextHolder.setContext(
            contextFor("alice", "ROLE_USER"));
        CompletableFuture<String> first = new CompletableFuture<>();
        secured.execute(() -> first.complete(
            SecurityContextHolder.getContext()
                .getAuthentication().getName()));

        SecurityContextHolder.setContext(
            contextFor("bob", "ROLE_USER"));
        CompletableFuture<String> second = new CompletableFuture<>();
        secured.execute(() -> second.complete(
            SecurityContextHolder.getContext()
                .getAuthentication().getName()));

        // Two tasks on the same worker must see two distinct principals.
        assertThat(first.get(3, TimeUnit.SECONDS)).isEqualTo("alice");
        assertThat(second.get(3, TimeUnit.SECONDS)).isEqualTo("bob");

        // Without the wrapper: the thread pool must no longer carry the old identity.
        Future<Authentication> after = raw.submit(() ->
            SecurityContextHolder.getContext().getAuthentication());
        assertThat(after.get(3, TimeUnit.SECONDS)).isNull();
    } finally {
        SecurityContextHolder.clearContext();
        raw.shutdownNow();
    }
}
~~~

This test intentionally uses `Executors.newSingleThreadExecutor()` to guarantee the same worker serves both simulated requests. If you use a multi-threaded pool and check randomly, the test can miss a leak because the final check happens to land on a thread that never held an authentication.

Another vital test is when **the delegate throws an exception**:

~~~java
@Test
void failingRunnableStillRestoresSecurityContext() throws Exception {
    ExecutorService raw = Executors.newSingleThreadExecutor();
    try {
        Runnable throwsError = () -> {
            assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("alice");
            throw new IllegalStateException("task failed");
        };

        Future<?> failed = raw.submit(
            new DelegatingSecurityContextRunnable(
                throwsError, contextFor("alice", "ROLE_USER")));

        assertThatThrownBy(() -> failed.get(3, TimeUnit.SECONDS))
            .isInstanceOf(ExecutionException.class)
            .hasCauseInstanceOf(IllegalStateException.class);

        Future<Authentication> after = raw.submit(() ->
            SecurityContextHolder.getContext().getAuthentication());
        assertThat(after.get(3, TimeUnit.SECONDS)).isNull();
    } finally {
        raw.shutdownNow();
    }
}
~~~

This snippet requires AssertJ's `assertThatThrownBy` and `import java.util.concurrent.ExecutionException;`, in addition to the `contextFor(...)` fixture. The wrapper must clear/restore the context in its handling block even when the delegate fails; the test deliberately checks the failure path rather than only the success path.

### Why Not Enable MODE_INHERITABLETHREADLOCAL for All Threads?

`SecurityContextHolder.MODE_INHERITABLETHREADLOCAL` can let a **newly created child thread** inherit the parent thread's context. However:

- Thread pools reuse workers, so a worker may have been created **before** Alice's request or reused for Bob.
- Worker creation time does not match each task's submission time.
- Without tight lifecycle management, an inherited permission can outlive the request.
- This approach does not model WebFlux's Reactor Context.

Therefore, do not use `MODE_INHERITABLETHREADLOCAL` as a default safe mechanism for propagating `SecurityContext` through reusable executors. Use wrappers or propagation mechanisms designed for the corresponding executor/framework and test against leaks.

## 9. When Should User Identity Not Be Propagated?

Context propagation lets a short task use the caller's permissions on another thread. Yet not all background processing should run under a user's identity:

| Work type | Typically suitable choice |
| --- | --- |
| Short query dispatched while the request is alive | Capture context on each submission via wrapper/executor |
| `@Async` handling an operation on behalf of the requester | `DelegatingSecurityContextAsyncTaskExecutor` and per-caller tests |
| Periodic job running when there is no HTTP request | Service account identity / dedicated permission scope, without assuming a user context |
| Long-running job surviving logout, account revocation, or role changes | Persist required info, re-verify policy at execution time, avoid trusting stale context indefinitely |
| WebFlux reactive pipeline | `ReactiveSecurityContextHolder` in Reactor Context |
| Calling an external API with a user's access token | Separate OAuth2 authorized client / token lifecycle logic; do not infer the token is still valid just because Authentication propagated |

`DelegatingSecurityContextRunnable` only propagates **context**; it does not re-evaluate JWT/OIDC tokens, refresh tokens, or check whether the user was locked/revoked after the job entered a queue. If the business logic requires permissions at execution time, design a re-evaluation step; if a job is allowed to "lock permissions" at request intake, state that explicitly and bound its lifetime.

Also avoid placing a raw `SecurityContext` or sensitive JWT/refresh tokens into message queues, logs, tracing baggage, or durable storage without protection policies. In distributed environments, passing a signed user ID/task or bounded authorization proof and **re-authenticating at the receiving service** is usually cleaner than trying to copy a `SecurityContext` object across machines.

## 10. Test Matrix and Troubleshooting

| Test case | Setup | Expectation | Layer verified |
| --- | --- | --- | --- |
| Bare task on another pool | Caller has Alice, but uses `rawPool.submit(...)` | Worker may have no authentication in default ThreadLocal mode | Detects wrong assumption on thread switch |
| Wrapped Runnable | `DelegatingSecurityContextRunnable(task, aliceCtx)` | Delegate sees Alice | Propagation with Runnable |
| Wrapped Callable | `DelegatingSecurityContextCallable<>(task, bobCtx)` | Future returns Bob | Propagation with Callable |
| Shared pool with two callers | `DelegatingSecurityContextExecutor` without fixed context | Alice → Bob in exact identity order | Per-submission capture |
| After task finishes | Submit unwrapped task to the same worker | No leftover Authentication | Cleanup/restoration |
| Task throws exception | Delegate errors while under Alice's context | Future reports error, worker is cleaned up | Cleanup on failure path |
| `@Async` via Spring proxy | `@WithMockUser("alice")` calls bean with secured executor | Future returns Alice | AOP async + propagation |
| Self-invocation `@Async` | Methods in the same bean call each other directly | May bypass proxy | Detects wrong test scope |
| Spring MVC Callable | MockMvc `asyncStarted` + `asyncDispatch` | HTTP response reflects Alice | Servlet async integration |
| WebFlux reactive chain | `WebTestClient.mutateWith(mockUser("alice"))` | Endpoint reads Alice from Reactor Context | Reactive context propagation |
| Mocked JWT/OIDC | `jwt()` or `mockJwt()` | Mocked identity/authorities present | Authorization, **not** real token verification |

Symptoms to diagnose:

**Worker sees `null` even though the test has `@WithMockUser`.** The test may only attach `SecurityContext` on the test thread while the task runs on a raw pool. Check which executor is actually used, not just which bean is declared in the context.

**Both Alice and Bob see Alice.** Check whether `DelegatingSecurityContextExecutor` was constructed with **a fixed Alice context**, or whether one `SecurityContext` was shared/mutated. Testing on the same worker thread helps catch this bug.

**Sometimes passes, sometimes fails.** The test may not wait for the `Future`, may use `Thread.sleep(...)` to guess completion, or may inspect a different worker. Use `Future.get(timeout)`, `CountDownLatch`, or `StepVerifier` depending on the workload type.

**Expired task still has old permissions.** Context propagation does not perform revocation checks; add a re-evaluation policy where needed.

**MockMvc Callable works, but `CompletableFuture.supplyAsync` does not.** They are two different execution paths: Spring MVC async `Callable` has dedicated security integration, whereas the common pool does not automatically know the request context.

**WebFlux has Authentication in WebTestClient, yet `SecurityContextHolder` is empty.** Reactive context is not standard ThreadLocal. Use `ReactiveSecurityContextHolder` in the pipeline and inspect how subscription is wired.

## 11. Hands-On Exercises

1. Create a `SecurityContext` for Alice with `ROLE_USER` and for Bob with `ROLE_AUDITOR`. Wrap a `Runnable` and a `Callable<String>`, run them through `ExecutorService`, and use `Future.get(...)` to prove each task sees the right principal.
2. Write a test running **two tasks on the same worker**: Alice first, Bob second, then an unwrapped task. Verify no leftover Authentication remains.
3. Have a `Callable` throw an exception, verify `ExecutionException`, and confirm `SecurityContext` is cleared when the task ends.
4. Replace `DelegatingSecurityContextExecutor(pool)` with the constructor taking Alice's fixed `SecurityContext`. Submit a task from Bob and explain why Bob ends up running as Alice. State when a fixed context is genuinely needed.
5. Create an `@Async` service and `DelegatingSecurityContextAsyncTaskExecutor`. Use `@WithMockUser` in two independent tests to verify Alice/Bob appear properly in the future.
6. Deliberately use `CompletableFuture.supplyAsync(...)` with the common pool. Observe that authentication does not propagate in a ThreadLocal setup, then supply `DelegatingSecurityContextExecutor` as the executor argument.
7. Use `MockMvc` to test a Spring MVC controller returning `Callable<String>`, verifying `asyncStarted` and `asyncDispatch` return the request's identity. Then use `DeferredResult` with a self-managed executor and compare.
8. Use `WebTestClient` and `ReactiveSecurityContextHolder` to verify the principal in a Reactive pipeline. Add Reactor's `publishOn(...)` and verify context is preserved across standard operators; contrast this with ThreadLocal.
9. Simulate a user whose permissions are revoked while a job is still queued. Design a policy requiring permission re-checking at runtime and write a test ensuring the job does not use stale permissions.
10. Pick a real service in a project and answer: **when** is context captured, who owns the executor, is cleanup performed after exceptions, how long does the task live, and can identity switch between principals?

### Expected Outcomes

Learners should distinguish **security context on the request thread**, **context propagated to workers via `DelegatingSecurityContextRunnable`/`Callable` or executor wrappers**, and **Reactor Context in WebFlux**. The core takeaway is not merely seeing the right username inside a task, but proving **permissions do not leak from one task to another**, handling exception paths, and knowing when to re-authenticate or re-authorize.

### References

- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html)
- [Spring Security — Servlet Async Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/async.html)
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
