# ThreadLocal Does Not Automatically Propagate Identity to Other Threads

In a Spring Security Servlet application, the current identity is typically accessed via `SecurityContextHolder`. By default, the holder stores the `SecurityContext` in a `ThreadLocal` of the thread handling the request. That allows controllers and synchronous services on the same thread to read the current authentication. However, when work moves to another thread — for example `@Async`, `ExecutorService`, a thread pool, or `CompletableFuture` — the identity **does not automatically follow**.

If background code reads `SecurityContextHolder` without a context propagation mechanism, it may see an empty context or no authentication. Even more dangerously, if you set the context manually on a shared thread and forget to clean it up, the next request might see the previous user's identity. This lesson explains the context lifecycle, safe propagation approaches, and how to write tests to detect bugs.

This content belongs to the **Asynchronous Execution and Context** chapter of the **SPRING_SECURITY_TESTING** module. The module verifies authentication, authorization, and practical HTTP protection with `spring-security-test` on Servlet and Reactive applications, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied cases.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain `ThreadLocal` and why authentication does not automatically appear on every thread.
2. Describe the `SecurityContextHolder` lifecycle within a Servlet request.
3. Distinguish between a new thread, a thread pool, `@Async`, Servlet MVC async, and a Reactive pipeline.
4. Use `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextExecutor`, and `DelegatingSecurityContextAsyncTaskExecutor` to propagate context.
5. Identify the risks of `MODE_INHERITABLETHREADLOCAL` and setting context manually without cleanup.
6. Understand why WebFlux uses Reactor Context and `ReactiveSecurityContextHolder` instead of the traditional ThreadLocal model.
7. Write tests proving that authentication is properly propagated to background work and does not leak to other tests or requests.

## 2. How Do ThreadLocal and SecurityContextHolder Work?

`SecurityContextHolder` is the access point to the current `SecurityContext`. `SecurityContext` holds the `Authentication`, which contains the principal, credentials, and authorities. By default, Spring Security uses the `MODE_THREADLOCAL` strategy.

```mermaid
flowchart TD
    A[HTTP request arrives] --> B[Security filters authenticate request]
    B --> C[Set SecurityContext on request thread]
    C --> D[Controller and synchronous service]
    D --> E[Read SecurityContextHolder]
    E --> F[Authentication / principal / authorities]
    D --> G[Request processing completes]
    G --> H[Clear thread-bound context]
```

In a synchronous Servlet request, components running on the same thread can read the current context:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

String username = authentication.getName();
```

This does not mean the context is a global variable for the entire application. It is bound to the **current thread**. Another thread has a different storage area:

```java
SecurityContextHolder.getContext().getAuthentication();
```

If the snippet above runs on a thread pool thread that has not had context propagated to it, `authentication` may be `null` or the context may be empty. Calling `getContext()` may return an empty context created according to the current strategy; therefore, you should not merely check whether the context object exists, but check whether authentication is actually present.

### 2.1. Context Lifecycle in a Request

The security filter chain is responsible for loading and saving the context according to the application's configured mechanism. In modern configurations, `SecurityContextHolderFilter` reads the context from `SecurityContextRepository` and places it into the holder for processing. When the request finishes, the thread-bound context is cleared.

Key points to remember:

- A request's context is not a shared static variable across all users.
- Each authenticated request has its own authentication based on the application's session/token mechanism.
- When the request ends, Spring Security must clear the context from the thread so the thread can be safely reused.
- Tests that invoke a service directly without going through the filter chain may need to set up their own context, for example using `@WithMockUser` or an appropriate test helper.

## 3. Why Does Switching Threads Lose Identity?

`ThreadLocal` stores data per thread. When code calls an executor to submit work to another thread, the executing thread does not automatically read the calling thread's ThreadLocal.

```mermaid
sequenceDiagram
    participant R as Request thread
    participant H as SecurityContextHolder
    participant E as Executor / worker thread
    R->>H: Authentication = alice
    R->>E: submit(task)
    E->>H: getContext()
    H-->>E: Empty / no Authentication
    Note over R,E: The two threads' ThreadLocals are two separate storage areas
```

Common scenarios:

| How work is dispatched | Does SecurityContext carry over automatically? | What needs to be done? |
|---|---|---|
| Synchronous method call on the same thread | Yes, because it is still the current thread | No wrapper needed |
| Creating a new thread with `new Thread` | Not by default | Wrap Runnable/Callable or use a context-aware executor |
| Standard `ExecutorService.submit` | No | Use `DelegatingSecurityContextExecutorService` or wrap the task |
| `@Async` with a standard executor | Not by default | Configure `DelegatingSecurityContextAsyncTaskExecutor` |
| `CompletableFuture.supplyAsync` with common pool | No | Pass a wrapped executor or wrap the task |
| Spring MVC controller returning `Callable` | Spring Security integrates context for MVC Callable flows | Verify MVC/Security integration is active |
| Application manually submits task to complete `DeferredResult` | Should not assume automatic propagation | Propagate context to the application-managed executor/task |
| Reactor `publishOn`/`subscribeOn` | Reactor Context follows the pipeline; ThreadLocal does not follow automatically | Use `ReactiveSecurityContextHolder` and Reactor Context |

You cannot draw conclusions solely from whether the thread name changes. What matters is the framework's context storage mechanism and which executor the task is submitted through.

## 4. Failure Example: Using a Standard Executor and Reading ThreadLocal

Suppose a service runs work in the background:

```java
public CompletableFuture<String> currentUsername() {
    return CompletableFuture.supplyAsync(() -> {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        return authentication == null
                ? "anonymous"
                : authentication.getName();
    });
}
```

On the test or request thread, the user might be `alice`. However, `supplyAsync` defaults to using the common ForkJoinPool if no executor is specified. Worker threads do not automatically inherit the request thread's ThreadLocal, so the task may return `anonymous`.

Do not fix this by storing the username in a static variable or using a mutable singleton field for the task to read. That approach can mix identities between concurrent requests.

### 4.1. Thread Pools Make the Bug Harder to Spot

Thread pools reuse worker threads. One worker can serve many tasks for different users. If an earlier task sets authentication in ThreadLocal without clearing it, a later task can read the stale context.

Unsafe example:

```java
executor.execute(() -> {
    SecurityContextHolder.setContext(userContext);
    doWork();
    // Missing clearContext() in finally.
});
```

A task finishing does not mean the worker's ThreadLocal disappears on its own. Thread pools keep threads around for reuse. Therefore, any code that manages context manually must clean up in a `finally` block; prefer using the wrappers provided by Spring Security to avoid writing this mechanism yourself.

## 5. Propagating Context with DelegatingSecurityContextRunnable

`DelegatingSecurityContextRunnable` wraps a `Runnable` and establishes the `SecurityContext` before running the task. When the task finishes, the wrapper cleans up the context according to Spring Security's mechanism.

Example:

```java
import org.springframework.security.concurrent.DelegatingSecurityContextRunnable;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

Runnable task = () -> {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    generateReport(authentication.getName());
};

SecurityContext requestContext = SecurityContextHolder.getContext();
Runnable securedTask =
        new DelegatingSecurityContextRunnable(task, requestContext);

new Thread(securedTask).start();
```

When creating the wrapper while the request or test thread has an authentication, the wrapper uses the current context to run the task. You can also pass a specific context when the application needs to define an explicit identity for the task:

```java
SecurityContext jobContext = SecurityContextHolder.createEmptyContext();
jobContext.setAuthentication(systemAuthentication);

Runnable securedTask =
        new DelegatingSecurityContextRunnable(task, jobContext);
```

An explicit context should be created for the job's specific purpose, with the minimum authorities required. Do not use a request's authentication as a system identity for a long-running or scheduled task unless there is a clear business reason.

## 6. Propagating Context Through Executor and ExecutorService

If many tasks need to run with the submitting thread's context, you can wrap the executor instead of wrapping each `Runnable` individually.

### 6.1. DelegatingSecurityContextExecutor

`DelegatingSecurityContextExecutor` wraps an `Executor`:

```java
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutorService;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Executor delegate = Executors.newFixedThreadPool(4);
Executor securityAwareExecutor =
        new DelegatingSecurityContextExecutor(delegate);

securityAwareExecutor.execute(() -> {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    processFor(authentication.getName());
});
```

When `execute` is called from a thread with a context, the task executes with the delegated context. The wrapper also handles clearing the context after the task completes.

### 6.2. DelegatingSecurityContextExecutorService

For the `ExecutorService` API with `submit`, `invokeAll`, or `invokeAny`, use the corresponding wrapper:

```java
ExecutorService delegate = Executors.newFixedThreadPool(4);

ExecutorService securityAware =
        new DelegatingSecurityContextExecutorService(delegate);

Future<String> result = securityAware.submit(() ->
        SecurityContextHolder.getContext()
                .getAuthentication()
                .getName());
```

Manage the executor lifecycle as usual: shut it down when the application stops, do not create a new pool per request, and set appropriate resource limits. The wrapper propagates the security context; it does not replace queue management, timeouts, cancellation, or backpressure in your system.

### 6.3. Propagating an Explicit Context for a Task

Some tasks should not run as the current user. For example, a periodic aggregation job may need its own service identity. In that case, create an explicit context and use the constructor that accepts a context on the appropriate wrapper:

```java
SecurityContext jobContext = SecurityContextHolder.createEmptyContext();
jobContext.setAuthentication(reportJobAuthentication);

Executor jobExecutor =
        new DelegatingSecurityContextExecutor(delegate, jobContext);
```

Ensure that this context and authentication are not shared and mutated concurrently across jobs. If the caller's permissions are needed, use the default wrapper to propagate the context at submission time; if a service identity is needed, use a dedicated identity configured in a controlled way.

## 7. Integrating with @Async

`@Async` runs a method on an executor managed by Spring. If the executor is a regular `AsyncTaskExecutor`, the caller's ThreadLocal context does not automatically appear on the worker. You can wrap the delegate with `DelegatingSecurityContextAsyncTaskExecutor`.

### 7.1. Declaring a Security-Context-Aware Executor

Configuration example:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.security.task.DelegatingSecurityContextAsyncTaskExecutor;

@Configuration
@EnableAsync
class AsyncConfiguration {

    @Bean
    ThreadPoolTaskExecutor rawAsyncExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("report-worker-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        return executor;
    }

    @Bean("securityAwareExecutor")
    AsyncTaskExecutor securityAwareExecutor(
            @Qualifier("rawAsyncExecutor") ThreadPoolTaskExecutor delegate) {
        return new DelegatingSecurityContextAsyncTaskExecutor(delegate);
    }
}
```

Spring manages the `ThreadPoolTaskExecutor` bean and its initialization/shutdown lifecycle. The wrapper bean uses that delegate to execute tasks and propagate context.

### 7.2. Background Service Reading Username

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.security.core.context.SecurityContextHolder;

@Service
class AsyncReportService {

    @Async("securityAwareExecutor")
    public CompletableFuture<String> currentUsername() {
        String username = SecurityContextHolder.getContext()
                .getAuthentication()
                .getName();

        return CompletableFuture.completedFuture(username);
    }
}
```

When the method is called through the Spring proxy from a thread with authentication, the executor wrapper propagates the context to the worker. Do not call an async method via self-invocation within the same bean, because internal calls do not go through the `@Async` proxy.

### 7.3. Testing with @WithMockUser

```java
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class AsyncReportServiceTest {

    @Autowired
    AsyncReportService reportService;

    @Test
    @WithMockUser(username = "linh")
    void asyncTaskSeesCallingUser() throws Exception {
        String username = reportService.currentUsername()
                .get(2, TimeUnit.SECONDS);

        assertEquals("linh", username);
    }
}
```

The test must run with `@EnableAsync` configuration and the wrapped executor bean. `@WithMockUser` sets the authentication on the test thread; when the async method submits work, the wrapper propagates the context to the worker. `get(timeout)` waits for the task to complete so the test does not finish while the worker is still running.

Do not use `Thread.sleep` to wait for tasks. Use `Future.get(timeout)`, `CompletableFuture.join` with an appropriate timeout, or an explicit synchronization mechanism so tests remain reliable.

## 8. CompletableFuture: Passing the Executor Properly

`CompletableFuture` lets you pass an executor to async methods. Use the wrapped executor:

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(
                () -> SecurityContextHolder.getContext()
                        .getAuthentication().getName(),
                securityAwareExecutor);
```

If you do not pass an executor, `supplyAsync` uses the common pool; context is not transferred automatically. You also need to watch subsequent stages:

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(this::loadReport, securityAwareExecutor)
                .thenApplyAsync(this::authorizeAndFormat, securityAwareExecutor);
```

A stage running asynchronously on a different executor can lose context again. When a chain has multiple `thenApplyAsync`, `thenComposeAsync`, or callbacks that submit tasks themselves, inspect **every executor transition boundary**. Do not assume that wrapping the first stage means every executor in later stages is automatically wrapped.

If a non-async callback like `thenApply` executes on whichever thread completed the previous stage or the thread registering the callback depending on state, you should not rely on a specific thread. If the callback needs the security context, explicitly design the executor/context rather than relying on timing.

## 9. Spring MVC Async: Callable and DeferredResult

Spring MVC supports controllers returning `Callable<T>` or `DeferredResult<T>` for asynchronous request processing. Distinguish between the two cases.

### 9.1. Callable Executed by Spring MVC

Spring Security integrates with Spring MVC's async mechanism. For controllers returning `Callable`, `WebAsyncManagerIntegrationFilter` registers processing so the request's `SecurityContext` is propagated to the `Callable` executed by Spring MVC.

Example:

```java
import java.util.concurrent.Callable;

import org.springframework.security.core.context.SecurityContextHolder;

@GetMapping("/api/current-user")
Callable<String> currentUser() {
    return () -> SecurityContextHolder.getContext()
            .getAuthentication()
            .getName();
}
```

When the filter chain and MVC async integration are configured properly, the `Callable` can read the request's authentication. Tests should use the MockMvc async lifecycle to verify the final response, not just check that the request started async processing.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

MvcResult pending = mvc.perform(get("/api/current-user")
        .with(user("linh")))
    .andExpect(request().asyncStarted())
    .andReturn();

mvc.perform(asyncDispatch(pending))
    .andExpect(status().isOk())
    .andExpect(content().string("linh"));
```

The example requires importing the corresponding static request builders/result matchers and having the controller registered in the context.

### 9.2. DeferredResult and Application-Managed Tasks

With `DeferredResult`, the application usually submits work to an executor itself and calls `setResult` when finished. You should not assume that every task manually submitted by the application has context wrapped automatically by MVC.

If the worker needs the current identity, propagate context through `DelegatingSecurityContextExecutor` or an appropriate wrapper:

```java
import java.util.concurrent.Executor;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.context.request.async.DeferredResult;

@GetMapping("/api/report-status")
DeferredResult<String> reportStatus(
        @Qualifier("securityAwareExecutor") Executor securityAwareExecutor) {
    DeferredResult<String> result = new DeferredResult<>();

    securityAwareExecutor.execute(() -> {
        String username = SecurityContextHolder.getContext()
                .getAuthentication().getName();
        result.setResult("ready for " + username);
    });

    return result;
}
```

This is an illustrative example; in a real application, inject the executor via a constructor or service rather than accepting it arbitrarily in a controller. If the work does not need the caller's permissions, pass a dedicated service context or remove the dependency on `SecurityContext`.

## 10. MODE_INHERITABLETHREADLOCAL Is Not a General Solution

Spring Security provides the `MODE_INHERITABLETHREADLOCAL` strategy so child threads inherit values from the parent thread when the child thread is created. That can be useful in certain cases where a child thread is created directly within the scope of a request and is not reused.

However, with a thread pool, workers are typically created before a request submits a task. A worker is not created fresh for each request, so you cannot expect it to inherit the context at submission time. If a thread happens to be created while a user is logged in, it also risks retaining the stale context longer than intended.

| Strategy | Behavior | Notes |
|---|---|---|
| `MODE_THREADLOCAL` | Context is bound to the current thread | Default, suitable for synchronous Servlet requests |
| `MODE_INHERITABLETHREADLOCAL` | Child thread inherits value at thread creation time | Does not generally solve thread pools / worker reuse |
| `MODE_GLOBAL` | Single context shared across the entire JVM | Unsuitable for multi-user server applications |

Do not switch to `MODE_INHERITABLETHREADLOCAL` just to make an async test pass. Use an executor wrapper, because it propagates context at the submission boundary and manages cleanup explicitly.

## 11. Cleaning Up Context and Avoiding Cross-User Leaks

When setting context manually, always guarantee cleanup:

```java
SecurityContext previous = SecurityContextHolder.getContext();

try {
    SecurityContextHolder.setContext(jobContext);
    doSensitiveWork();
}
finally {
    SecurityContextHolder.setContext(previous);
}
```

In custom request/thread management code, you may need `clearContext()` instead of restoring `previous` if the thread must return to an empty state. Choose based on the lifecycle of the thread and the framework managing it. For tasks running on a thread pool, a Spring Security wrapper is a safer choice than writing save/restore logic manually.

Principles:

- Do not store a request's authentication in a static field or mutable singleton.
- Do not share a mutable `SecurityContext` across concurrent tasks if tasks might modify the authentication.
- Do not skip cleanup when a task throws an exception or is cancelled.
- Ensure background tasks complete or have their lifecycle explicitly managed before a request/test ends if the task depends on the request context.
- Do not keep request authentication indefinitely for scheduled jobs or message consumers.

`SecurityContextHolder.clearContext()` only clears the context from the current thread; it does not automatically cancel a context that was already propagated into another task. Each asynchronous boundary needs its own lifecycle and authorization policy.

## 12. Reactive: SecurityContext Lives in Reactor Context

WebFlux does not rely on ThreadLocal like the traditional Servlet model. Spring Security Reactive stores authentication in the **Reactor Context** so the context travels with the subscription/pipeline, even when operators switch threads via `publishOn` or `subscribeOn`.

Access the context with `ReactiveSecurityContextHolder`:

```java
Mono<String> currentUsername =
        ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication().getName());
```

You can set the context within a pipeline:

```java
Mono<String> currentUsername =
        ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication().getName())
                .contextWrite(ReactiveSecurityContextHolder.withAuthentication(authentication));
```

Reactor Context is bound to the subscription, not to ThreadLocal. Therefore:

- Switching threads with `publishOn` does not automatically lose the Reactor Context.
- Do not read `SecurityContextHolder` inside a reactive operator expecting it to contain the current user.
- Use `ReactiveSecurityContextHolder` or the appropriate reactive security APIs.
- Do not use `DelegatingSecurityContextExecutor` to replace the Reactor Context mechanism in a pure Reactive pipeline.

### 12.1. Testing Reactor Context with StepVerifier

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void readsUserFromReactorContext() {
    Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                    "linh", "n/a",
                    List.of(new SimpleGrantedAuthority("ROLE_USER")));

    Mono<String> username =
            ReactiveSecurityContextHolder.getContext()
                    .map(context -> context.getAuthentication().getName());

    StepVerifier.create(username.contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(authentication)))
            .expectNext("linh")
            .verifyComplete();
}
```

This is a publisher-level test. It verifies that the pipeline reads the attached context, but it does not run the HTTP Security WebFilter chain. To test real WebFlux requests, use `WebTestClient` and `spring-security-test`.

### 12.2. Testing Reactive HTTP with WebTestClient

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

client.mutateWith(mockUser("linh").roles("USER"))
        .get().uri("/api/profile")
        .exchange()
        .expectStatus().isOk();
```

`mockUser` attaches an identity to the Reactive exchange via Spring Security's test support. If the endpoint requires a JWT scope, use `mockJwt` with the corresponding authority. This mocks authentication to test authorization; it does not verify the signature or issuer of a real token.

### 12.3. When Bridging ThreadLocal with Reactor Is Needed

Some legacy libraries only read MDC or ThreadLocal. Reactor and the Micrometer ecosystem provide a context propagation mechanism to bridge certain values between Reactor Context and ThreadLocal **when explicitly configured by the application**. This mechanism does not mean ThreadLocal automatically follows every operator by default.

If integration is required, register the accessor and enable propagation mode according to the documentation for your Reactor/Micrometer/Spring version. For Spring Security WebFlux, still prefer the Reactive SecurityContext API; do not use a ThreadLocal bridge as your primary authentication storage model.

## 13. Testing Async: Scenarios to Include

A reliable async test suite should cover at least:

| Test case | Objective |
|---|---|
| Authenticated user submits task via wrapped executor | Worker sees the correct principal |
| Task runs on a regular executor | Does not assume authentication propagates automatically |
| Task throws an exception | Wrapper still cleans up context after completion |
| Two users submit tasks sequentially on a shared pool | No context from the previous user leaks to the next task |
| Task runs after the test ends | Does not depend on ThreadLocal context already cleared by the test listener |
| Reactive pipeline switches schedulers | Authentication remains available in Reactor Context |
| HTTP Reactive request | SecurityWebFilterChain and authorization are enforced |

### 13.1. Testing for No Context Leakage Between Tasks

You can write an integration test using a single-thread executor so two tasks are forced to reuse the same worker. The first task runs with user A; the second task is submitted without a context. The expected result of the second task is no authentication, proving that the wrapper performed cleanup.

Conceptual example:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutorService;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

ExecutorService delegate = Executors.newSingleThreadExecutor();
ExecutorService secured =
        new DelegatingSecurityContextExecutorService(delegate);

Callable<String> currentUsername = () -> {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();
    return authentication == null ? null : authentication.getName();
};

SecurityContext firstContext = SecurityContextHolder.createEmptyContext();
firstContext.setAuthentication(new UsernamePasswordAuthenticationToken(
        "alice", "n/a", List.of(new SimpleGrantedAuthority("ROLE_USER"))));

try {
    SecurityContextHolder.setContext(firstContext);
    Future<String> first = secured.submit(currentUsername);
    assertEquals("alice", first.get(2, TimeUnit.SECONDS));

    SecurityContextHolder.clearContext();
    Future<String> second = secured.submit(currentUsername);
    assertNull(second.get(2, TimeUnit.SECONDS));
}
finally {
    SecurityContextHolder.clearContext();
    secured.shutdownNow();
}
```

This is a conceptual example; in an actual test, create a valid authentication, ensure the caller's context is set before the first submission, and clean up in `finally`. With the default executor wrapper, the second submission from a thread without authentication must not inherit the previous task's identity.

### 13.2. Do Not Let the Test Exit While Workers Are Still Running

`@WithMockUser` is set up and torn down according to the test lifecycle. If a test submits a task and exits immediately, the test listener may clear the context on the test thread while the worker is still running. The wrapper must have already captured/propagated the context at submission time; tests should still wait for the task to finish to avoid races, resource leaks, and unpredictable results.

Use a future with a timeout or a latch; avoid `Thread.sleep`. When a timeout occurs, cancel the task and shut down/clean up the executor in `finally`.

## 14. Common Errors and How to Diagnose Them

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Controller sees user, but `@Async` does not | Executor is not wrapped | Use `DelegatingSecurityContextAsyncTaskExecutor` |
| `CompletableFuture` returns anonymous | `supplyAsync` uses common pool | Pass a context-aware executor or wrap the task |
| Second task sees the previous task's user | ThreadLocal set manually without cleanup | Use a delegating wrapper; check `finally` |
| Switching to `MODE_INHERITABLETHREADLOCAL` still fails with pools | Worker was created before request or is reused | Propagate context at submission time |
| `@WithMockUser` has no effect on worker | Annotation sets context on the test thread | Submit through a wrapped executor |
| Async test is flaky | Not waiting for future, task runs after cleanup, or race | Use `get(timeout)`/latch and manage task lifecycle |
| MVC Callable does not see context | MVC/Security async integration not engaged or test bypasses filter chain | Check `WebAsyncManagerIntegrationFilter`, filter chain, and MockMvc setup |
| DeferredResult worker lacks authentication | Application-submitted task is not wrapped | Use a delegating executor or explicit context |
| WebFlux does not see authentication via SecurityContextHolder | Using the wrong ThreadLocal API | Use `ReactiveSecurityContextHolder` |
| Reactor pipeline switches threads but keeps context | This is expected Reactor Context behavior | Continue using reactive APIs; do not force ThreadLocal |
| Authentication leaks into scheduled job | Reusing request context outside its lifecycle | Use a dedicated service identity or do not propagate user context |

## 15. Hands-On Exercise

A report management application has:

- A Servlet endpoint `POST /api/reports/export` requiring `ROLE_ANALYST`.
- A controller that dispatches export work via `@Async`.
- A worker that needs to record the requesting user's username in the audit log.
- Another WebFlux service that streams report data as `Flux<Report>` and uses scope `SCOPE_reports.read`.

Tasks:

1. Write a synchronous test using `@WithMockUser(roles = "ANALYST")` and prove the controller can read the authentication.
2. Configure `DelegatingSecurityContextAsyncTaskExecutor` for the executor running the export.
3. Write an `@Async` test that waits for the `CompletableFuture` to complete and verifies the worker receives the correct username.
4. Create a regular executor and observe that context is not guaranteed to propagate automatically.
5. Use a single-thread executor to verify that user A does not leak into the next task for user B or an anonymous task.
6. Write an MVC endpoint returning `Callable` and test async dispatch via MockMvc.
7. Write a WebFlux test using `StepVerifier` to read the user from `ReactiveSecurityContextHolder`.
8. Use `WebTestClient` + `mockJwt()` to verify that the right scope is allowed and a missing scope is denied.
9. Explain why `MODE_INHERITABLETHREADLOCAL` cannot replace an executor wrapper in a thread pool.

**Completion criteria:** learners demonstrate that context is propagated across asynchronous boundaries, cleanup prevents identity leakage, tests wait for tasks properly, and Servlet ThreadLocal is distinguished from WebFlux Reactor Context.

## 16. Official References

- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html): `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextExecutor`, and executor wrappers.
- [Spring Security API — DelegatingSecurityContextAsyncTaskExecutor](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/task/DelegatingSecurityContextAsyncTaskExecutor.html): integration with Spring `AsyncTaskExecutor`.
- [Spring Security — Servlet Integrations](https://docs.spring.io/spring-security/reference/servlet/integrations/index.html): Servlet and Spring MVC integrations.
- [Spring Security API — WebAsyncManagerIntegrationFilter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/context/request/async/WebAsyncManagerIntegrationFilter.html): SecurityContext integration with Spring MVC async.
- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): context in reactive pipelines.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): WebTestClient and security mutators.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): context bound to subscription.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executors, task execution, and scheduling.

> **Takeaway:** ThreadLocal is bound to a thread, not to a user across the entire application. When a task switches threads, propagate SecurityContext with an appropriate wrapper and let the wrapper manage cleanup. For WebFlux, use Reactor Context and ReactiveSecurityContextHolder instead of expecting ThreadLocal to propagate automatically.
