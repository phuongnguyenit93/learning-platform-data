# Executor, CompletableFuture, and Scopes Requiring Separate Testing

A Servlet request may be properly authenticated by Spring Security, yet when a controller or service offloads work to an `Executor`, `@Async`, or `CompletableFuture`, the background code fails to see the current user. Even worse, if a worker thread still holds a leftover `SecurityContext` from an earlier job, it can process an operation under the wrong identity.

The problem is not that Spring Security "forgot to authenticate" the request. It is an **asynchronous execution boundary**: `SecurityContextHolder` binds context to the running thread by default; a task executed by another thread does not automatically inherit that context.

This lesson belongs to the **Asynchronous Execution and Context** chapter of the **`SPRING_SECURITY_TESTING`** module. In this module, learners verify authentication, authorization, and practical HTTP protection with `spring-security-test` on Servlet and Reactive stacks, using MockMvc, WebTestClient, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed/denied cases. The scope of this lesson focuses on **Servlet + executor-based concurrency**, explaining cases where Spring MVC natively supports context propagation and cases that must be tested separately; at the end, it contrasts this with WebFlux's **Reactor Context**.

After completing this lesson, you will be able to:

- Explain the per-thread scope of `SecurityContextHolder` and why `CompletableFuture.supplyAsync(...)` typically does not see the request's Authentication.
- Use `DelegatingSecurityContextExecutor`, `DelegatingSecurityContextExecutorService`, and `DelegatingSecurityContextAsyncTaskExecutor` for their intended purposes.
- Create standalone tests verifying that tasks **receive the right identity** and **do not leak identity** across thread reuse.
- Distinguish Spring MVC `Callable` (which has built-in context integration) from self-managed tasks, `DeferredResult`, and `CompletableFuture`.
- Use `MockMvc`, `asyncDispatch`, `@WithMockUser`, and assertions with reasonable timeouts; verify both body and HTTP status/authorities.
- Recognize limitations: context propagation does not automatically grant permissions to a task, is not session persistence, does not replace service-layer authorization, and does not apply mechanically to WebFlux.

## 1. Why Does Switching Threads Change SecurityContext?

In a default Servlet application, `SecurityContextHolder` uses the `MODE_THREADLOCAL` strategy. After the filter chain processes a request, an authenticated `Authentication` can typically be read via:

```java
Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();

String name = auth == null ? "NO_AUTH" : auth.getName();
```

However, when a service uses:

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> {
            Authentication auth =
                    SecurityContextHolder.getContext()
                            .getAuthentication();
            return auth == null ? "NO_AUTH" : auth.getName();
        });
```

`supplyAsync(...)` **without passing an executor** usually runs on `ForkJoinPool.commonPool()`; that is not the request thread. As a result, the output is often `NO_AUTH` even when the caller has an `Authentication` for "alice". A `CompletableFuture` completing successfully only indicates that the task finished, **not that the task had the right security context**.

```mermaid
sequenceDiagram
    participant R as HTTP request thread
    participant H as SecurityContextHolder (ThreadLocal)
    participant P as Executor worker thread
    R->>H: Set Authentication("alice")
    R->>P: submit(supplyAsync task)
    P->>H: getContext() on worker
    H-->>P: Usually no Authentication
    P-->>R: CompletableFuture("NO_AUTH")
    Note over R,P: No default context propagation mechanism for arbitrary tasks
```

### Three Scopes to Distinguish

| Scope | Where does the context come from? | Does it carry over automatically to another thread/publisher? |
| --- | --- | --- |
| Servlet request after Spring Security | Filter chain loads Authentication into `SecurityContextHolder` | Does not automatically travel to an arbitrary `Executor` |
| Task in a thread pool | Worker thread's own context | Must have an explicit propagation mechanism; worker must also be cleaned up |
| WebFlux Reactive `Mono`/`Flux` | `ReactiveSecurityContextHolder` backed by **Reactor Context** | Subscription-scoped semantics; not equivalent to `ThreadLocal` |

**Do not use `SecurityContextHolder.MODE_INHERITABLETHREADLOCAL` as a default solution for thread pools.** InheritableThreadLocal only supports inheritance when creating a **new thread**; pools typically reuse existing threads, so identity may not be propagated, may become stale, or may have the wrong scope. `MODE_GLOBAL` is even less suitable for multi-user applications because it can mix identities across requests.

## 2. What Context Propagation Mechanisms Does Spring Security Provide?

Spring Security provides the `DelegatingSecurityContext...` family of wrappers. They establish the required `SecurityContext` on the worker right before running the task, then restore/clear the context appropriately in `finally`. This allows the task to see the correct Authentication while avoiding leaving context behind for subsequent work.

| API | When should it be used? | Purpose |
| --- | --- | --- |
| `DelegatingSecurityContextRunnable` | Wrapping a single `Runnable` | Runs the runnable under the chosen context |
| `DelegatingSecurityContextCallable<V>` | Wrapping a single `Callable<V>` | Runs the callable under the chosen context |
| `DelegatingSecurityContextExecutor` | Code only needs the `Executor` interface | Wrapper for `execute(Runnable)`; useful with `CompletableFuture.supplyAsync(..., executor)` |
| `DelegatingSecurityContextExecutorService` | Code needs `submit`, `invokeAll`, or `ExecutorService` lifecycle | Wraps `ExecutorService` tasks |
| `DelegatingSecurityContextAsyncTaskExecutor` | Spring `@Async` using `AsyncTaskExecutor` | Wraps tasks submitted through a Spring Task executor |

Two ways to choose the context:

```java
Executor rawExecutor = Executors.newFixedThreadPool(2);

// 1. Capture the SUBMITTING thread's SecurityContext on each execute call.
Executor currentCallerExecutor =
        new DelegatingSecurityContextExecutor(rawExecutor);

// 2. Explicitly choose a SPECIFIC SecurityContext.
SecurityContext fixed = SecurityContextHolder.createEmptyContext();
fixed.setAuthentication(serviceAuthentication);
Executor fixedIdentityExecutor =
        new DelegatingSecurityContextExecutor(rawExecutor, fixed);
```

In the variant **without a fixed context**, the wrapper captures the caller's context when the task is submitted for execution. This fits tasks serving the current request. In the **fixed context** variant, every task run through that wrapper executes under the provided identity: useful for a system job with its own technical identity, but **dangerous if Alice's context is accidentally registered as a singleton** for all subsequent requests.

Note on objects: the chosen context may hold references to `Authentication` and mutable objects; the wrapper is not a deep-copy or serialization mechanism. Do not mutate `SecurityContext.setAuthentication(...)` on a context currently used by another task, and do not keep a request context alive longer than intended. If you need a context snapshot, create a separate `SecurityContextHolder.createEmptyContext()` and set the appropriate `Authentication`; also evaluate the mutability of the `Authentication` itself.

**Propagation does not mean authorization:** when a worker sees "alice", that does not guarantee Alice is permitted to perform the work. Services still need to check data permissions, such as `hasAuthority("REPORT_EXPORT")` or tenant policies, before performing side effects.

## 3. Application Example: CompletableFuture Through a Context-Protected Executor

The example below uses Java 17+, Spring Boot 3.x, Spring Security 6.x, and these dependencies:

```text
implementation:
  spring-boot-starter-web
  spring-boot-starter-security

testImplementation:
  spring-boot-starter-test
  spring-security-test
```

`@Configuration`, `@Service`, and `@RestController` classes are placed in packages scanned by Spring Boot. Each public class resides in its corresponding Java file. This is a **Servlet** example; a `SecurityFilterChain` configuration for the API can look like this:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().permitAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

### Creating the Pool and Wrapper as Two Beans

```java
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.concurrent
        .DelegatingSecurityContextExecutor;

@Configuration
class AuditExecutorConfig {

    @Bean(value = "auditPool", destroyMethod = "shutdown")
    ExecutorService auditPool() {
        return Executors.newFixedThreadPool(2);
    }

    @Bean("securedAuditExecutor")
    Executor securedAuditExecutor(
            @Qualifier("auditPool") ExecutorService pool) {
        // Context is captured from the caller at execute() time.
        return new DelegatingSecurityContextExecutor(pool);
    }
}
```

The `auditPool` bean has its lifecycle managed by Spring; when the context closes, `shutdown()` is called. In production systems, use a pool with bounded threads/queues, timeouts, a shutdown policy, and proper monitoring. Do not create a new pool per HTTP request.

### Service Reading Context Inside the Task

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
class AsyncAuditService {

    private final Executor executor;

    AsyncAuditService(
            @Qualifier("securedAuditExecutor") Executor executor) {
        this.executor = executor;
    }

    record ActorView(String username, List<String> authorities) {}

    CompletableFuture<ActorView> actorSeenByWorker() {
        return CompletableFuture.supplyAsync(() -> {
            Authentication auth =
                    SecurityContextHolder.getContext()
                            .getAuthentication();

            if (auth == null) {
                return new ActorView("NO_AUTH", List.of());
            }

            return new ActorView(
                    auth.getName(),
                    auth.getAuthorities().stream()
                            .map(GrantedAuthority::getAuthority)
                            .sorted()
                            .toList());
        }, executor);
    }
}
```

### Controller Returning CompletableFuture for Spring MVC Async Completion

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AsyncAuditController {

    private final AsyncAuditService audit;

    AsyncAuditController(AsyncAuditService audit) {
        this.audit = audit;
    }

    @GetMapping("/api/worker-identity")
    CompletableFuture<AsyncAuditService.ActorView> identity() {
        return audit.actorSeenByWorker();
    }
}
```

The Servlet controller returns `CompletableFuture` without calling `join()` or `get()` on the request thread. Spring MVC handles completion using the framework's async mechanism. Meanwhile, **the context inside the task itself** is propagated by `DelegatingSecurityContextExecutor`, not because Spring MVC sees the `CompletableFuture` return type.

If `, executor` is omitted from `supplyAsync(...)`, the task runs on CompletableFuture's default executor and does not automatically receive the context. If replaced with a regular unwrapped `Executor`, the result can also be `NO_AUTH`. Therefore, you must test **what the worker actually reads**, not just the HTTP response status.

## 4. Controlled Unit Test: Raw Executor vs. Wrapped Executor

To study the propagation mechanism, start with an HTTP-independent experiment. We explicitly set an Authentication on the **test thread**, submit a task to a pre-started worker, and compare both executors.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.concurrent
        .DelegatingSecurityContextExecutor;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

class ExecutorSecurityContextTest {

    private static void setUser(String username) {
        Authentication auth = new UsernamePasswordAuthenticationToken(
                username,
                null,
                List.of(new SimpleGrantedAuthority("REPORT_READ")));

        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(auth);
        SecurityContextHolder.setContext(context);
    }

    private static String observedUsername() {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();
        return auth == null ? "NO_AUTH" : auth.getName();
    }

    @Test
    void rawExecutorLosesCallerContext_wrapperCarriesAndCleansIt()
            throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            // Warm up worker before the test thread has an identity.
            pool.submit(SecurityContextHolder::clearContext)
                    .get(2, TimeUnit.SECONDS);

            setUser("alice");

            String raw = CompletableFuture
                    .supplyAsync(
                            ExecutorSecurityContextTest::observedUsername,
                            pool)
                    .get(2, TimeUnit.SECONDS);
            assertThat(raw).isEqualTo("NO_AUTH");

            Executor secured =
                    new DelegatingSecurityContextExecutor(pool);

            String propagated = CompletableFuture
                    .supplyAsync(
                            ExecutorSecurityContextTest::observedUsername,
                            secured)
                    .get(2, TimeUnit.SECONDS);
            assertThat(propagated).isEqualTo("alice");

            // Wrapper does not leave Alice on the worker after the task.
            String after = CompletableFuture
                    .supplyAsync(
                            ExecutorSecurityContextTest::observedUsername,
                            pool)
                    .get(2, TimeUnit.SECONDS);
            assertThat(after).isEqualTo("NO_AUTH");
        } finally {
            SecurityContextHolder.clearContext();
            pool.shutdownNow();
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

This test assumes `SecurityContextHolder` is using the default `MODE_THREADLOCAL` strategy. If the test suite has reconfigured it to `MODE_GLOBAL` or `MODE_INHERITABLETHREADLOCAL`, the control comparison may differ and that configuration itself should be evaluated separately; do not alter assertions to hide the difference.

The intentional steps:

1. Initialize and "warm up" the worker thread before attaching Alice's Authentication, so you do not accidentally observe inheritance at thread creation time.
2. With the raw `pool`, the worker does not see the test thread's context.
3. With `DelegatingSecurityContextExecutor(pool)`, the wrapper loads Alice's context for the task.
4. Immediately afterward, a task running **directly** on `pool` still does not see Alice: the wrapper cleaned up, reducing the risk of identity leaking to later work.
5. `finally` clears the context on the test thread and shuts down the pool, avoiding leftover state that could affect other tests.

This is an example testing **context propagation semantics**, not a benchmark or guarantee that every executor uses a single thread. We deliberately chose a single-thread executor so ordering and worker reuse can be observed deterministically. `get(timeout)` prevents the test from hanging indefinitely; in HTTP handling code, you should not replace asynchrony by blocking on `get()` on the request thread.

## 5. Testing Two Consecutive Principals and No Permission Leakage

Checking "Alice sees Alice" is necessary but not sufficient. With thread pools, a more serious bug is when the second task receives **the first task's permissions**. Test two different submissions and ensure the principal is chosen **per task submission**:

```java
@Test
void sameExecutorUsesEachSubmittingThreadsIdentity()
        throws Exception {
    ExecutorService pool = Executors.newSingleThreadExecutor();
    Executor secured =
            new DelegatingSecurityContextExecutor(pool);
    try {
        setUser("alice");
        String first = CompletableFuture.supplyAsync(
                    ExecutorSecurityContextTest::observedUsername,
                    secured)
                .get(2, TimeUnit.SECONDS);

        setUser("bob");
        String second = CompletableFuture.supplyAsync(
                    ExecutorSecurityContextTest::observedUsername,
                    secured)
                .get(2, TimeUnit.SECONDS);

        assertThat(first).isEqualTo("alice");
        assertThat(second).isEqualTo("bob");
        assertThat(first).isNotEqualTo(second);
    } finally {
        SecurityContextHolder.clearContext();
        pool.shutdownNow();
    }
}
```

This snippet is an additional `@Test` method **for the `ExecutorSecurityContextTest` class in section 4**, reusing the `setUser` and `observedUsername` helpers.

If an executor uses a fixed context for Alice across all tasks, this test will catch that Bob is not observed properly. For privilege-sensitive operations, also verify authorities:

```java
private static boolean hasAuthority(String expected) {
    Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();
    return auth != null && auth.getAuthorities().stream()
            .anyMatch(a -> expected.equals(a.getAuthority()));
}
```

For example, submit one task with `REPORT_READ` and a second task with only `REPORT_VIEW`, then assert that the second worker no longer has `REPORT_READ`. Do not compare only usernames: two authentications can share the same name while carrying different permissions.

**Note on capture timing:** the wrapper captures context when `execute(...)` is called, not "when a `CompletableFuture` is constructed somewhere and triggered later". If you want to defer task submission, ensure the executor is called from the thread holding the right identity. If a task is scheduled from a system scheduler, the request `SecurityContext` may no longer be present at submission time.

## 6. Multi-Stage CompletableFuture: Do Not Lose Context Mid-Chain

`CompletableFuture` has many ways to chain stages. A new asynchronous stage can switch executors:

```java
CompletableFuture<String> pipeline =
        CompletableFuture.supplyAsync(
                () -> currentUsername(), securedExecutor)
        .thenApplyAsync(firstName -> {
            // If NO executor is passed, this stage may run
            // in the common pool, without carrying the SecurityContext.
            return firstName + "/" + currentUsername();
        });
```

In this example, `currentUsername()` is a helper reading `SecurityContextHolder` like `observedUsername()` in the test section. If the first stage returns `alice` but the next stage runs in the common pool, the result can be `alice/NO_AUTH`. That is not an authorization error for Alice, but **a new async boundary not wrapped by a context-aware executor**.

A clearer approach:

```java
CompletableFuture<String> pipeline =
        CompletableFuture.supplyAsync(
                () -> currentUsername(), securedExecutor)
        .thenApplyAsync(
                firstName -> firstName + "/" + currentUsername(),
                securedExecutor);
```

However, understand the limitation of this example: on which thread and at what moment is `thenApplyAsync(..., securedExecutor)` **registered**? If the previous future already completed or the callback is triggered from a thread with no context, a caller-capturing executor wrapper may capture an unintended context. For complex chains, **pass authorized data explicitly**, or create a wrapper using an intentionally captured snapshot context for that specific task.

Example capturing a specific context right before submitting the entire pipeline:

```java
SecurityContext snapshot = SecurityContextHolder.createEmptyContext();
snapshot.setAuthentication(
        SecurityContextHolder.getContext().getAuthentication());

Executor taskExecutor =
        new DelegatingSecurityContextExecutor(rawExecutor, snapshot);

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(
                () -> currentUsername(), taskExecutor)
        .thenApplyAsync(
                name -> name + ":" + currentUsername(),
                taskExecutor);
```

**Only use a fixed-context wrapper within the scope of that request/task**; do not register a wrapper carrying Alice's context as a singleton bean. In practice, avoid carrying the entire `Authentication` far downstream when the service only needs a verified `userId`/`tenantId`. Passing a minimal DTO into the task is usually clearer and lowers the risk of leaking information.

### Distinguishing CompletableFuture APIs

| API | How is the executor selected? | Warning |
| --- | --- | --- |
| `supplyAsync(supplier)` | Usually `ForkJoinPool.commonPool()` | No request context by default |
| `supplyAsync(supplier, executor)` | Passed-in executor | Useful if the executor has proper propagation |
| `thenApply(fn)` | May run on the thread completing the previous stage or the calling thread if already complete | Do not rely on it to guarantee SecurityContext |
| `thenApplyAsync(fn)` | Default executor if no argument is passed | Easily switches to a thread without context |
| `thenApplyAsync(fn, executor)` | Specified executor | Must consider timing and source of context capture |
| `whenComplete(...)` / `handle(...)` | Have sync/async variants | Must test both success and failure branches, not just the happy path |

In business code, also configure timeouts, cancellation handling, and exception handling; do not swallow `AccessDeniedException` and return "allowed by default" data. When a stage fails, `CompletableFuture` may complete exceptionally; HTTP controllers/services should translate errors into responses consistent with the application's contract.

## 7. Spring `@Async`: Configure the Right Executor Then Test Separately

The `@Async` annotation runs a method using a Spring task executor and does not automatically ensure `SecurityContextHolder` is propagated to the worker. A common approach is wrapping `AsyncTaskExecutor`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.Async;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.security.task
        .DelegatingSecurityContextAsyncTaskExecutor;

@Configuration
@EnableAsync
class AsyncConfiguration {

    @Bean("workerPool")
    ThreadPoolTaskExecutor workerPool() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(2);
        pool.setMaxPoolSize(4);
        pool.setQueueCapacity(32);
        pool.setThreadNamePrefix("secure-worker-");
        pool.initialize();
        return pool;
    }

    @Bean("contextAwareAsyncExecutor")
    AsyncTaskExecutor contextAwareAsyncExecutor(
            @Qualifier("workerPool") ThreadPoolTaskExecutor workerPool) {
        return new DelegatingSecurityContextAsyncTaskExecutor(
                workerPool);
    }
}
```

Service:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
class BackgroundReportService {

    @Async("contextAwareAsyncExecutor")
    public CompletableFuture<String> currentActor() {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();
        String name = auth == null ? "NO_AUTH" : auth.getName();
        return CompletableFuture.completedFuture(name);
    }
}
```

`@Async` creates a boundary: the caller receives a `CompletableFuture`; the method executes on the specified executor. Because the task executor is context-aware, the caller's `SecurityContext` is placed on the worker while the method runs.

**Do not equate `@Async` with `CompletableFuture.supplyAsync()` inside the method.** If an `@Async` method itself calls `supplyAsync(..., rawPool)`, you have just created **a second boundary** that does not propagate context automatically. Configure propagation for each boundary or pass the needed data as parameters.

Testing with Spring Security Test:

```java
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class BackgroundReportServiceTest {

    @Autowired
    BackgroundReportService service;

    @Test
    @WithMockUser(username = "alice",
            authorities = {"REPORT_RUN"})
    void asyncMethodReceivesAuthenticationFromCaller() throws Exception {
        String observed = service.currentActor()
                .get(2, TimeUnit.SECONDS);
        assertThat(observed).isEqualTo("alice");
    }
}
```

`@WithMockUser` places an Authentication into the test thread's context via the Spring Security Test listener. The test uses the **Spring bean `BackgroundReportService`**, not `new BackgroundReportService()`: the call must go through the Spring AOP proxy for `@Async` to take effect. `@EnableAsync` must be enabled in the loaded configuration.

When you want to verify the task truly runs on a different thread, you can return the thread name as well or use an appropriate test hook/`CountDownLatch`. Do not rely on `Thread.sleep(...)` or a race condition to "prove" async execution. Checking only the value Alice proves propagation under the sample configuration, but does not prove the timing/scheduling behavior of a production pool.

### Avoiding Misconceptions About `@WithMockUser`

`@WithMockUser` mocks an Authentication for testing; it does not check passwords or HTTP bearer tokens. It is suited for testing context propagation and permissions once an identity exists. HTTP login/JWT/OIDC tests must be added at another layer if the goal is to verify real authentication steps.

## 8. Spring MVC Callable: A Case with Built-In Special Integration

Not all Servlet async work requires a wrapper you configure yourself. Spring Security integrates with **Spring MVC asynchronous `Callable`** via `WebAsyncManagerIntegrationFilter` (when the filter chain is configured properly).

Controller example:

```java
import java.util.concurrent.Callable;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CallableIdentityController {

    @GetMapping("/api/callable-identity")
    Callable<String> identity() {
        return () -> {
            Authentication auth =
                    SecurityContextHolder.getContext()
                            .getAuthentication();
            return auth == null ? "NO_AUTH" : auth.getName();
        };
    }
}
```

Spring MVC executes the `Callable` on an MVC-managed task executor. When the standard Spring Security filter chain is active, the built-in integration saves the necessary context and sets it for the `Callable` before running it. This support is **specifically for Spring MVC's Callable mechanism**, not a guarantee for every `ExecutorService` or `CompletableFuture` you create yourself.

A MockMvc test requires **two steps**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class CallableIdentityMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void mvcCallableSeesSecurityContextFromOriginalRequest()
            throws Exception {
        MvcResult pending = mvc.perform(
                    get("/api/callable-identity")
                        .with(user("alice").roles("USER")))
                .andExpect(request().asyncStarted())
                .andReturn();

        mvc.perform(asyncDispatch(pending))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
```

`request().asyncStarted()` verifies that the request entered async mode; `asyncDispatch(pending)` simulates the second dispatch once the `Callable` result is ready. You should not only assert `status().isOk()` on the first `perform(...)` because the final response may not have completed yet. If you have custom async timeouts, exception resolvers, or multiple security filter chains, tests must observe the final dispatch's response and timeout behavior.

**Precondition to maintain:** the Spring Security filter chain must be integrated with MockMvc. Spring Boot `@AutoConfigureMockMvc` normally registers filters by default; if using manual setup, apply `springSecurity()`. Configuring `addFilters = false` or a standalone controller without Security renders propagation testing meaningless.

## 9. DeferredResult, CompletableFuture, and Application-Managed Tasks: Test Separately

Spring MVC also supports `DeferredResult` and `CompletionStage/CompletableFuture` as asynchronous return values. However, the fact that Spring MVC **knows how to wait for the result** does not mean Spring Security **automatically copies ThreadLocal context into whatever task produces that result**.

Error-prone example:

```java
@GetMapping("/api/raw-future")
CompletableFuture<String> rawFuture() {
    return CompletableFuture.supplyAsync(() -> {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();
        return auth == null ? "NO_AUTH" : auth.getName();
    });  // Context-aware executor not passed.
}
```

The controller may return 200 when the future completes, yet the body is `NO_AUTH`. A test that only checks for 200 will miss the bug. To fix it, pass a context-wrapped executor as in section 3, or capture authorized data on the request thread and pass it explicitly into the task.

With `DeferredResult`, the application might complete the result from a scheduler, message listener, or thread pool:

```java
@GetMapping("/api/deferred")
DeferredResult<String> deferred() {
    DeferredResult<String> result = new DeferredResult<>();

    rawExecutor.execute(() -> {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();
        result.setResult(
                auth == null ? "NO_AUTH" : auth.getName());
    });

    return result;
}
```

Here `rawExecutor` is an application-provided executor. Seeing no Authentication is the expected outcome under default configuration; Spring Security cannot automatically know how to propagate context into **all** of your external callbacks. If the code genuinely needs to read `SecurityContext`, wrap the executor or pass minimal identity into the task. With `DeferredResult`, you also need to test result completion/timeouts before starting async dispatch so requests do not hang.

### Accurately Comparing Scopes

| Servlet mechanism | Who picks the execution thread? | Does context carry over by default? | Testing tool |
| --- | --- | --- | --- |
| Synchronous controller | HTTP request thread | Yes, when filter chain is correct | MockMvc request + status/body |
| Spring MVC `Callable<T>` | Spring MVC async infrastructure | Has standard Spring Security integration for `Callable` | MockMvc `asyncStarted()` + `asyncDispatch()` |
| `CompletableFuture.supplyAsync(...)` | Common pool or app-chosen executor | Not guaranteed; must design propagation | Service test and MockMvc async response |
| Spring `@Async` | Spring `AsyncTaskExecutor` | Not guaranteed for all contexts by default; use context-aware wrapper | Spring bean test + `@WithMockUser` |
| `DeferredResult<T>` set from external thread | Application scheduler/worker/callback | Does not auto-propagate to app-managed threads | Worker test + MockMvc async dispatch |
| WebFlux `Mono/Flux` | Reactor pipeline/subscriber | Uses Reactor Context, not Servlet ThreadLocal | WebTestClient + StepVerifier |

In a real application, the Spring Security version, custom filter chains, async support, and executor configuration can affect details. For an unfamiliar path, write **a test observing the name/authorities directly inside the task** and verify it empirically before assuming it is safe.

## 10. End-to-End CompletableFuture Testing with MockMvc

For `AsyncAuditController` from section 3, we need to verify context across **two boundaries**: from the HTTP request to the service, and from the service to the worker:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.hamcrest.Matchers.hasItem;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class AsyncAuditMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void workerReceivesNameAndAuthoritiesThroughExecutor()
            throws Exception {
        MvcResult pending = mvc.perform(
                    get("/api/worker-identity")
                        .with(user("alice")
                                .authorities(() -> "REPORT_READ")))
                .andExpect(request().asyncStarted())
                .andReturn();

        mvc.perform(asyncDispatch(pending))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("alice"))
                .andExpect(jsonPath("$.authorities",
                        hasItem("REPORT_READ")));
    }

    @Test
    void anotherRequestDoesNotInheritPreviousIdentity()
            throws Exception {
        MvcResult pending = mvc.perform(
                    get("/api/worker-identity")
                        .with(user("bob")
                                .authorities(() -> "REPORT_VIEW")))
                .andExpect(request().asyncStarted())
                .andReturn();

        mvc.perform(asyncDispatch(pending))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("bob"))
                .andExpect(jsonPath("$.authorities",
                        hasItem("REPORT_VIEW")));
    }
}
```

In this example, `ActorView` is serialized to JSON containing `username` and `authorities`. The result must contain the request's exact authority; the second test should add an assertion that `REPORT_READ` is absent if there is any risk of stale context reuse.

**Note on async timing:** `MockMvc` runs the application in a mocked environment, where it may receive an already-completed `CompletableFuture` very quickly. Spring MVC still handles the async return type, though if your project has a custom return value handler, you should verify `request().asyncStarted()` against your actual setup. For longer-running tasks, use `MvcResult.getAsyncResult(timeout)` or a test synchronization mechanism so `asyncDispatch` does not run before the result is ready, rather than arbitrary `Thread.sleep` calls.

There is no need to call both `@WithMockUser` and `.with(user(...))` for the same request without reason; pick one observable and consistent source of Authentication. Here `.with(user(...))` is convenient for testing two identities in separate requests.

## 11. SecurityContext, Sessions, and Permissions in Long-Running Tasks

When handing off a task taking many seconds or minutes, a more important security question than "did the wrapper copy the context?" is **whose identity and permissions from what point in time is the task allowed to use?**

Some examples:

- User Alice clicks "export report"; the request is authorized, and the task runs after the HTTP response finishes. Should the task proceed, or must permissions be re-checked when it starts running?
- While the task sits in a queue, an administrator revokes the `REPORT_EXPORT` permission. Should a stale Authentication snapshot still be accepted?
- Alice's session expires, yet the background task still holds an Authentication reference. Should it be used to access external systems?
- If the task is retried by another scheduler or after an application restart, does the original `ThreadLocal`/`SecurityContext` still exist?

**There is no single "automatically safe" answer for every system.** `DelegatingSecurityContextExecutor` only propagates context so code sees the identity at the boundary; it **does not update permissions in real time**, does not refresh sessions, and does not persist a durable identity for job retries. For long-running jobs or ones with sensitive side effects, you should typically:

1. Check permissions **at command acceptance time**.
2. Record the requester ID, tenant, job purpose, and required permissions into a validated job record.
3. Explicitly define whether permissions must be **revalidated** when the task starts, before writing data, or upon retry.
4. Use a dedicated service identity for infrastructure operations where appropriate, rather than holding user access tokens longer than necessary.
5. Audit allowed/denied actions, without logging passwords, bearer tokens, session IDs, or the entire `SecurityContext`.

When testing, separate **propagation** ("the worker sees Alice") from **authorization** ("Alice is authorized to run the export in the current tenant"). Both tests may use similar Authentication setup while asserting different goals. A worker seeing a stale `ROLE_ADMIN` in a snapshot might make a propagation test PASS while still violating the application's permission-revocation policy.

### Context Leakage Across Pooled Workers Is a Real Security Issue

Dangerous scenario:

```text
Request Alice (REPORT_EXPORT) -> worker #2
                      worker #2 still holds Alice's ThreadLocal
Request Bob (REPORT_VIEW)   -> worker #2
                      Bob's work is seen as Alice
```

Do not patch this by calling `SecurityContextHolder.setContext(...)` and forgetting `clearContext()`. Use wrappers designed to restore/clear in `finally` or manage `try/finally` proactively when integrating other libraries; add a test reusing the same worker with two identities as in section 5.

In particular, a pooled worker may execute a task that is cancelled or throws an exception. Failure-branch tests must prove the context is cleaned up **even when the task fails**, not only after normal completion. If you use Spring Security's wrappers, cleanup is part of the wrapper's responsibility; with custom wrappers, write explicit `finally` logic and tests.

## 12. Reactor Context: Do Not Copy the Servlet Model Blindly to WebFlux

In Spring WebFlux, `SecurityContext` follows the **subscriber's Reactor Context**, not a Servlet-style `ThreadLocal` `SecurityContextHolder`. Reactive service example:

```java
import org.springframework.security.core.context
        .ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> reactiveUsername() {
    return ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName());
}
```

`publishOn(...)` switching schedulers within the same reactive chain can still preserve Reactor Context via Reactor's mechanism; you do not need to wrap every operator with `DelegatingSecurityContextExecutor` to read `ReactiveSecurityContextHolder`. Conversely, if inside a Reactive service you manually call `CompletableFuture.supplyAsync(...)`, the worker inside `CompletableFuture` **does not automatically receive a ThreadLocal SecurityContext** from WebFlux.

A safe pattern, when an external task only needs identity, is to extract the **already-authenticated** info inside the pipeline and pass the data explicitly:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.security.core.context
        .ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> reactiveToExternalTask(Executor rawPool) {
    return ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName())
            .flatMap(name -> Mono.fromFuture(
                    CompletableFuture.supplyAsync(
                            () -> "audit:" + name, rawPool)));
}
```

Here the task does not try to read the worker's `SecurityContextHolder`, so there is no need to pass the entire Authentication through ThreadLocal. When the task policy needs more data, pass an immutable DTO containing `userId`, `tenantId`, and verified permissions; also define a revalidation policy for sensitive operations.

Testing a Reactive service can use `StepVerifier` and:

```java
Authentication alice = new UsernamePasswordAuthenticationToken(
        "alice",
        null,
        List.of(new SimpleGrantedAuthority("REPORT_READ")));

StepVerifier.create(
        reactiveUsername().contextWrite(
                ReactiveSecurityContextHolder
                        .withAuthentication(alice)))
        .expectNext("alice")
        .verifyComplete();
```

This is an **illustrative test snippet**, requiring the corresponding JUnit/Reactor imports and `reactiveUsername()` defined as above in the service under test. If you want to test HTTP filters or authorization at a WebFlux handler, use `WebTestClient` with `springSecurity()` and the appropriate `mockUser()/mockJwt()/mockOidcLogin()`. `MockMvc.asyncDispatch()` is a Spring MVC Servlet tool and is not used for WebFlux.

| Question | Servlet / Executor | Reactive / WebFlux |
| --- | --- | --- |
| Where to read the current user? | `SecurityContextHolder` | `ReactiveSecurityContextHolder` |
| What does the context follow? | Thread, or a specific task wrapper | Reactor subscription `Context` |
| What tests HTTP async? | `MockMvc` + `asyncDispatch` | `WebTestClient` |
| What tests the service? | JUnit + `CompletableFuture.get(timeout)` | `StepVerifier` + `contextWrite(...)` |
| When calling an external executor? | `DelegatingSecurityContextExecutor` or pass identity | Prefer reading data from Reactor Context and passing it explicitly |

## 13. Testing Matrix and Common Mistakes

| Scenario | Execution path | Key assertion |
| --- | --- | --- |
| `supplyAsync` task without passing executor | Common pool | Worker usually has no request Authentication |
| Task via `DelegatingSecurityContextExecutor` | Context-aware pool | Worker sees the exact username and authorities |
| Two requests reusing a worker | Pooled thread | Bob does not see Alice or Alice's permissions |
| Task throws an exception | Context-aware pool | Future fails properly and later tasks see no leaked context |
| `@Async("contextAwareAsyncExecutor")` | Spring AOP + task executor | Service method sees caller's Authentication |
| MVC `Callable` | WebAsyncManager integration | `asyncStarted`, `asyncDispatch`, body has the right name |
| MVC `DeferredResult` created from raw executor | Custom application worker | Must test propagation separately |
| MVC controller returning `CompletableFuture` | App-controlled future | HTTP 200 is not enough; assert data inside the worker |
| Reactive `Mono/Flux` | Reactor Context | `StepVerifier` reads the right principal |
| Long-running task after permission revocation | Job queue | Permissions are re-checked per policy, not solely relying on snapshot |

Mistakes to actively look for in code reviews and tests:

1. **Not passing an executor to `supplyAsync`** and expecting the request context to appear automatically.
2. **Setting `SecurityContextHolder.MODE_INHERITABLETHREADLOCAL` globally** to handle pooled workers, causing stale contexts or unpredictable results.
3. **Registering a wrapper holding one user's context as a singleton**, causing other users' tasks to run under the old identity.
4. **Only asserting that `CompletableFuture` completed**, without asserting the principal/authorities the worker actually observed.
5. **Having no cleanup tests** after tasks or exceptions, letting permissions leak to the next request.
6. **Mixing two task executors**: the first task has a wrapper, but a later `thenApplyAsync` stage uses the common pool.
7. **Calling `@Async` via self-invocation or `new`**, bypassing the Spring AOP proxy.
8. **Assuming MVC `Callable` integration applies to every `CompletableFuture` and `DeferredResult`** scheduled manually by the application.
9. **Forgetting `MockMvc asyncDispatch`**, thus observing only an incomplete response.
10. **Reading ThreadLocal SecurityContext in WebFlux** instead of Reactor Context.
11. **Not clearing SecurityContext in tests**, leading to order-dependent tests.
12. **Carrying full tokens/credentials to background jobs** when only user ID/tenant ID is needed.
13. **Treating context propagation as permanent authorization**, ignoring token expiry, session invalidation, and role revocation.
14. **Running unbounded tasks without limits or timeouts**, causing requests/tests to hang indefinitely.

## 14. Hands-On Exercises and Checklist

### Exercise 1 — Detect Context Loss on Thread Switch

Set Alice's Authentication on the test thread and call `CompletableFuture.supplyAsync(...)` with a raw executor. Assert `NO_AUTH` in `MODE_THREADLOCAL` mode; switch to `DelegatingSecurityContextExecutor` and assert `alice`. Explain why `assertThat(future).isCompleted()` is not enough.

### Exercise 2 — Verify Isolation Between Two Identities

Using the same `Executors.newSingleThreadExecutor()`, first submit a task as Alice with `REPORT_EXPORT`, then as Bob with `REPORT_VIEW`. Verify both name and authorities on both runs. Afterward, submit a raw task to verify the worker no longer holds the previous run's Authentication.

### Exercise 3 — Verify a Second Async Stage

Create a pipeline `supplyAsync(..., securedExecutor).thenApplyAsync(...)`, then add the executor to the second stage. Compare the behavior and explain why using `thenApply` is not a guarantee of context propagation. Write a variant that passes an immutable `actorId` DTO instead of reading ThreadLocal in the later stage.

### Exercise 4 — From WebMvc Callable to CompletableFuture

Write a `Callable<String>` controller returning the username and test it with `MockMvc` + `asyncDispatch`. Then switch to a `CompletableFuture<String>` run by a raw executor. Pinpoint where a wrapper is needed; restore a PASSING test with a context-aware executor.

### Exercise 5 — `@Async` and Business Permissions

Create `BackgroundReportService.export()` annotated with `@Async("contextAwareAsyncExecutor")`. Test with `@WithMockUser(username="alice", authorities={"REPORT_EXPORT"})` and a user without the authority. Verify both context propagation **and** that the permission policy actually prevents side effects when the authority is missing.

### Exercise 6 — WebFlux Comparison

Write a `Mono<String>` reading `ReactiveSecurityContextHolder.getContext()`. Test with `StepVerifier` and `contextWrite(withAuthentication(...))`, then apply `publishOn(...)`. Compare this mechanism with Servlet's ThreadLocal without using `MockMvc` to test WebFlux.

### Pre-Merge Checklist

- [ ] Clearly identify every **thread/subscription boundary** that work crosses.
- [ ] If a task needs Authentication, choose an appropriate **context-aware executor** or explicitly pass minimal identity.
- [ ] Include tests for **correct user**, **correct authorities**, and **no context leakage**.
- [ ] Include exception/cancellation tests or at least an appropriate cleanup/`finally` policy.
- [ ] `@Async` is invoked through the Spring proxy and uses the right executor bean.
- [ ] If using Spring MVC `Callable`, test with `asyncDispatch` and the real filter chain; for custom futures/deferred results, test propagation separately.
- [ ] Long-running jobs have a permission revalidation policy rather than treating an Authentication snapshot as permanent authorization.
- [ ] Do not use Servlet `ThreadLocal` to reason about the context of WebFlux `Mono/Flux`.

### References

- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html)
- [Spring Security — Spring MVC Async Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html)
- [Spring Security — Testing Spring MVC](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Framework — MVC Asynchronous Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html)
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html)

> **Conclusion:** When a Servlet request offloads work via `Executor`, `@Async`, or `CompletableFuture`, the user's context does not automatically cross every boundary. `DelegatingSecurityContext...` helps set up and clean up context within tasks, while Spring MVC `Callable` has dedicated integration with Spring Security. Therefore, tests must verify **who the worker saw, what permissions it had, and whether context was cleaned up**, rather than just checking HTTP 200 or future completion. For WebFlux, verify Reactor Context with WebTestClient and StepVerifier instead of assuming the ThreadLocal model still applies.
