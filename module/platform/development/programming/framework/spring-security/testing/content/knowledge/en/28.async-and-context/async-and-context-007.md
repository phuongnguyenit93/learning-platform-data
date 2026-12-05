# MockMvc Async Dispatch and Subsequent Dispatches

In the **Asynchronous Execution and Context** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and practical HTTP protection using `spring-security-test`. In Servlet applications, `MockMvc` and `SecurityContext` support testing allowed and denied requests; in Reactive applications, `WebTestClient` and Reactor context serve the corresponding role. When a Spring MVC controller returns an **asynchronous** result such as `Callable` or `DeferredResult`, the test must handle **two phases**: the initial request starts async processing, and the request is **dispatched back** so Spring MVC can complete the response.

This is a major difference from controllers returning synchronous data. If you only call `mockMvc.perform(...)` and assert `200` or the response body right away, the test may observe an *incomplete* state. Likewise, checking only the post-dispatch body while overlooking authentication/authorization on the initial request makes it easy to miss security bugs. This lesson demonstrates `request().asyncStarted()`, `request().asyncResult()`, `asyncDispatch(...)`, verifying `SecurityContext` inside `Callable`, externally completed `DeferredResult` branches, and subsequent filter/interceptor invocations.

## 1. Nature of an Asynchronous MVC Request

With a regular controller, a servlet thread receives the request, the controller processes it, and the response finishes in a single pass. With Spring MVC async, the controller can return a **handle for a future result**, allowing the Servlet request to release the initial processing thread temporarily. Once the result is ready, Spring MVC performs an **async dispatch**, resuming MVC processing to write the response.

```mermaid
sequenceDiagram
    participant T as MockMvc Test
    participant F as SecurityFilterChain
    participant M as Spring MVC
    participant W as Async worker / completion
    T->>F: perform(GET /api/async/callable)
    F->>M: Request authenticated/authorized
    M-->>T: MvcResult with asyncStarted = true
    M->>W: Execute Callable or wait for DeferredResult
    W-->>M: Result or exception
    T->>M: perform(asyncDispatch(mvcResult))
    M-->>T: Final response (status/body/headers)
```

Two corresponding test steps:

```java
MvcResult first = mockMvc.perform(get("/api/async/callable"))
        .andExpect(request().asyncStarted())
        .andReturn();

mockMvc.perform(asyncDispatch(first))
        .andExpect(status().isOk())
        .andExpect(content().string("done"));
```

This is a **workflow skeleton**, not yet complete with authentication for a protected endpoint. The runnable cases in the later examples use `httpBasic(...)` to send requests through real Spring Security filters.

| Phase | Testing API | Question to answer |
| --- | --- | --- |
| Initial request | `mockMvc.perform(...)` | Do authentication and authorization allow the request to reach the controller? |
| Async start | `request().asyncStarted()` | Did the handler actually transition the request to async? |
| Task result | `request().asyncResult(...)` or `MvcResult#getAsyncResult(...)` | Did the async work return the expected value or exception? |
| Subsequent dispatch | `mockMvc.perform(asyncDispatch(first))` | Does Spring MVC finalize status/body/headers and handle the result properly? |
| Post-dispatch | `status()`, `content()`, `jsonPath()`, `header()` | Does the final response satisfy the HTTP contract? |

**Do not misunderstand:** `asyncDispatch` simulates a servlet async dispatch on **the same request**, not a brand-new HTTP request from the client. Therefore, do not attach a different authentication or swap tokens/usernames between the two phases to "re-try" authorization. To test another user, issue a **new initial request** with that user's credentials.

## 2. How Do `Callable` and `DeferredResult` Differ?

Two common async return types:

| Type | Who decides when the work runs? | How the test explicitly controls it |
| --- | --- | --- |
| `Callable<T>` | Spring MVC registers the task with an async executor and receives the return value | Wait for the async result via MockMvc utilities; assert principal inside the task and post-dispatch response |
| `WebAsyncTask<T>` | Like Callable, but allows configuring executor, timeout, and callbacks | Test success flow, timeout, and callbacks per contract |
| `DeferredResult<T>` | The application or an external callback decides when to call `setResult(...)` or `setErrorResult(...)` | Hold a reference to `DeferredResult` and **complete it explicitly from the test** |
| `CompletableFuture<T>` / `CompletionStage<T>` | Coordinated by an executor or whatever source completes the future | Complete the future deterministically without sleeping |

With `Callable`, the initial request gives Spring Security a chance to bind context into async processing. With `DeferredResult`, completion happens on another thread potentially managed by the application itself; **you must not assume every arbitrary thread automatically receives `SecurityContext`**.

## 3. When Does Spring Security Act?

In Servlet applications, `SecurityContextHolder` normally uses `ThreadLocal` to store authentication for the request-handling thread. However, an async task can run on another thread, and the initial servlet thread is returned to the pool as soon as async starts. Spring Security integrates with Spring MVC async—specifically `WebAsyncManagerIntegrationFilter`—to assist propagating `SecurityContext` when processing `Callable`.

```mermaid
flowchart LR
    A["Request thread"] --> B["SecurityContext holds alice"]
    B --> C["WebAsyncManager / Callable"]
    C --> D["Worker thread has appropriate SecurityContext"]
    D --> E["Compute result"]
    E --> F["ASYNC dispatch"]
    F --> G["Response completes"]
```

Key rules:

- A `Callable` managed by Spring MVC can receive the security context integrated by Spring Security when the task starts; this is behavior worth proving with a real HTTP test.
- `DeferredResult` does not automatically mean "copy context to every completion callback/thread". An arbitrary callback on another scheduler or executor must be designed to propagate context or receive identity data explicitly.
- `@Async`, `CompletableFuture.supplyAsync(...)`, and self-created threads do not automatically share the servlet thread's `SecurityContext`. When context propagation is needed, use `DelegatingSecurityContextExecutor` or an equivalent tool, and manage the executor lifecycle.
- A filter extending `OncePerRequestFilter` may skip async dispatches depending on its configuration/defaults. Do not assume every custom filter re-runs during the dispatch phase.
- Some servlet filters also depend on whether `DispatcherType.ASYNC` is included in the dispatcher types registered by the container/test. Check the behavior of the **actual application filter chain**, rather than reading the name `asyncDispatch` and concluding all filters re-run.

**Scope reminder:** propagating context for an async task does not replace authorization checks. Just because `Callable` can read the name `alice` does not mean `alice` is allowed to access every piece of data. `hasRole`, `hasAuthority`, tenant, and resource-ownership rules still need dedicated tests.

## 4. Complete Example: Callable, DeferredResult, and Async Exception Controller

To test both phases clearly, we build a small Spring MVC application. The `/api/async/**` path requires `ROLE_READER` via HTTP Basic. User `alice` has that role, while `bob` does not. The controller covers three cases: returning the principal name from `Callable`, receiving an external result with `DeferredResult`, and throwing an error from `Callable`.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.async.DeferredResult;

@RestController
class AsyncReportController {

    private final AtomicReference<DeferredResult<String>> pending =
            new AtomicReference<>();

    @GetMapping("/api/async/callable")
    Callable<String> callable() {
        return () -> {
            Authentication authentication =
                    SecurityContextHolder.getContext().getAuthentication();
            if (authentication == null) {
                throw new IllegalStateException(
                        "Missing SecurityContext in Callable");
            }
            return "user=" + authentication.getName();
        };
    }

    @GetMapping("/api/async/deferred")
    DeferredResult<String> deferred() {
        DeferredResult<String> result = new DeferredResult<>();
        pending.set(result);
        return result;
    }

    void completeDeferred(String value) {
        DeferredResult<String> result = pending.getAndSet(null);
        if (result == null) {
            throw new IllegalStateException("No pending result");
        }
        result.setResult(value);
    }

    @GetMapping("/api/async/failure")
    Callable<String> failure() {
        return () -> {
            throw new IllegalStateException("async-work-failed");
        };
    }

    @ExceptionHandler(IllegalStateException.class)
    ResponseEntity<String> handleAsyncFailure(
            IllegalStateException error) {
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body("async-error");
    }
}
```

`AtomicReference` in the example lets tests complete `DeferredResult` **without using `Thread.sleep(...)`**. This is a simple test harness device, not a multi-user production request-state pattern: if two requests wait concurrently, a single reference can overwrite the earlier request's result. Real systems should use request-ID correlation, queues, thread-safe maps, or suitable event publishers; in non-parallel tests, one reference suffices for illustration.

There is no need to add `@Async` to the controller methods above. Spring MVC natively recognizes `Callable` and `DeferredResult` and triggers asynchronous request handling.

### SecurityFilterChain and Test Account Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class AsyncSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/api/async/**")
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().hasRole("READER"))
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
                User.withUsername("alice")
                    .password("{noop}pw")
                    .roles("READER")
                    .build(),
                User.withUsername("bob")
                    .password("{noop}pw")
                    .roles("GUEST")
                    .build());
    }
}
```

`securityMatcher("/api/async/**")` scopes the illustrative chain. Real applications must protect other paths with corresponding chains or a fallback chain. In tests, hit only endpoints under `/api/async/**` to avoid mistakenly thinking paths outside the matcher are protected too.

The examples above use Spring Boot 3.x / Spring Security 6.x with Jakarta Servlet, HTTP Basic, and `{noop}` passwords **strictly for testing**. Never use a no-op password encoder or sample accounts in production.

## 5. Creating MockMvc with Real Spring Security Filters

For integration tests, you can use `@SpringBootTest` and `@AutoConfigureMockMvc`. To keep the example independent of other projects' component scans, declare a minimal test application and import the controller/security configuration from section 4:

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest(classes = AsyncDispatchSecurityTest.TestApp.class)
@AutoConfigureMockMvc
class AsyncDispatchSecurityTest {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({AsyncReportController.class, AsyncSecurityConfig.class})
    static class TestApp {}

    // Fields and test methods go in the next section.
}
```

In Spring Boot tests, `@AutoConfigureMockMvc` integrates Servlet filters under default test configuration so requests pass through `springSecurityFilterChain`. If building `MockMvc` manually, apply Spring Security:

```java
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
        .apply(SecurityMockMvcConfigurers.springSecurity())
        .build();
```

This snippet requires a `WebApplicationContext` named `context` along with `MockMvcBuilders` and `SecurityMockMvcConfigurers` imports. **Never** use `MockMvcBuilders.standaloneSetup(controller)` and claim security was tested if you have not configured Spring Security filters on it.

## 6. Complete Tests: Two Async Phases and 200/401/403/500 Branches

The code below goes **inside** the `AsyncDispatchSecurityTest` class from section 5 (along with its imports). Tests send real HTTP Basic credentials through the security filter rather than pre-building an `Authentication` for the controller.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@Autowired
MockMvc mockMvc;

@Autowired
AsyncReportController controller;

@Test
void callable_giuDanhTinhVaHoanTatSauAsyncDispatch()
        throws Exception {
    MvcResult initial = mockMvc.perform(
            get("/api/async/callable")
                .with(httpBasic("alice", "pw")))
        .andExpect(request().asyncStarted())
        .andExpect(request().asyncResult("user=alice"))
        .andReturn();

    mockMvc.perform(asyncDispatch(initial))
        .andExpect(status().isOk())
        .andExpect(content().string("user=alice"));
}

@Test
void deferredResult_hoanTatDoTestChuDongDieuKhien()
        throws Exception {
    MvcResult initial = mockMvc.perform(
            get("/api/async/deferred")
                .with(httpBasic("alice", "pw")))
        .andExpect(request().asyncStarted())
        .andReturn();

    controller.completeDeferred("ready");

    mockMvc.perform(asyncDispatch(initial))
        .andExpect(status().isOk())
        .andExpect(content().string("ready"));
}

@Test
void anonymous_biChanTruocKhiBatDauAsync()
        throws Exception {
    mockMvc.perform(get("/api/async/callable"))
        .andExpect(status().isUnauthorized())
        .andExpect(request().asyncNotStarted());
}

@Test
void daXacThucNhungThieuQuyen_biChanTruocAsync()
        throws Exception {
    mockMvc.perform(get("/api/async/callable")
            .with(httpBasic("bob", "pw")))
        .andExpect(status().isForbidden())
        .andExpect(request().asyncNotStarted());
}

@Test
void callableNemLoi_exceptionDuocXuLyKhiDispatch()
        throws Exception {
    MvcResult initial = mockMvc.perform(
            get("/api/async/failure")
                .with(httpBasic("alice", "pw")))
        .andExpect(request().asyncStarted())
        .andReturn();

    mockMvc.perform(asyncDispatch(initial))
        .andExpect(status().isInternalServerError())
        .andExpect(content().string("async-error"));
}
```

The tests establish five points:

1. HTTP Basic authenticates `alice`; `Callable` reads `SecurityContext` on the async-processing thread and returns the right name. Both **the async value** and **the final HTTP response** are verified.
2. For `DeferredResult`, the test completes the task with `setResult(...)` and dispatches. No scheduler wait or fake sleep is needed.
3. Unauthenticated requests are rejected with `401` **right in the initial phase**, so async is never started.
4. `bob` logs in validly yet lacks `ROLE_READER`, receiving `403` before reaching the controller.
5. An exception thrown inside `Callable` becomes a `500` response only after MVC handles the result/exception during the dispatch phase.

This assumes `AsyncReportController` is created by Spring as a bean so it can be injected into the test. The tests use a single pending request for `DeferredResult` and do not run in parallel; if parallel test execution is enabled, isolate `pending` per request/test.

**Crucial:** `request().asyncStarted()` must be asserted on the first `perform`. Once `asyncDispatch(...)` completes a standard async cycle, the response is ready for `status()`, `content()`, or `jsonPath()`. Do not assert status `200` on the first `perform` and skip dispatching.

## 7. When to Use `asyncResult(...)` and `getAsyncResult(...)`?

`request().asyncResult(...)` fits when the exact value `Callable`/`DeferredResult` should produce is known upfront:

```java
MvcResult initial = mockMvc.perform(
        get("/api/async/callable").with(httpBasic("alice", "pw")))
    .andExpect(request().asyncStarted())
    .andExpect(request().asyncResult("user=alice"))
    .andReturn();
```

When you need to inspect types or complex predicates yourself, retrieve the result and read the async value:

```java
MvcResult initial = mockMvc.perform(
        get("/api/async/callable").with(httpBasic("alice", "pw")))
    .andExpect(request().asyncStarted())
    .andReturn();

Object value = initial.getAsyncResult(5000);
assertEquals("user=alice", value);

mockMvc.perform(asyncDispatch(initial))
    .andExpect(status().isOk());
```

`getAsyncResult(5000)` waits at most **5,000 milliseconds in the test**, not a login session TTL or a production endpoint's default timeout. Import `org.junit.jupiter.api.Assertions.assertEquals`. For failing tasks, the async result may contain an exception; inspect the exception or run `asyncDispatch(...)` and assert the HTTP response from the exception handler depending on your goal.

If the application defines a `WebAsyncTask` with a timeout, timeout/error callbacks, or `DeferredResult#setErrorResult(...)`, separate those branches into distinct tests. Do not assume raising the timeout in `getAsyncResult(...)` triggers the application's Servlet timeout mechanism: those are two different timeouts.

## 8. Subsequent Dispatches: Interceptors and DispatcherType.ASYNC

After the controller starts async, MVC resumes work on a subsequent dispatch. This affects `HandlerInterceptor`:

- `preHandle(...)` normally runs on the initial request and may run again when async dispatch resumes MVC processing.
- With `AsyncHandlerInterceptor`, `afterConcurrentHandlingStarted(...)` is invoked when the request switches to asynchronous handling.
- `postHandle(...)` and `afterCompletion(...)` normally do not run immediately as in a synchronous request during the first pass, but execute once the async result is dispatched and completed (depending on error/handler paths).

Example interceptor that merely records lifecycle milestones into a request attribute:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.ArrayList;
import java.util.List;
import org.springframework.lang.Nullable;
import org.springframework.web.servlet.AsyncHandlerInterceptor;
import org.springframework.web.servlet.ModelAndView;

final class AsyncTraceInterceptor implements AsyncHandlerInterceptor {

    @SuppressWarnings("unchecked")
    private static void mark(HttpServletRequest request, String value) {
        List<String> trace = (List<String>) request.getAttribute(
                "probe.mvcTrace");
        if (trace == null) {
            trace = new ArrayList<>();
            request.setAttribute("probe.mvcTrace", trace);
        }
        trace.add(value);
    }

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        mark(request, "pre:" + request.getDispatcherType());
        return true;
    }

    @Override
    public void afterConcurrentHandlingStarted(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        mark(request, "async-started");
    }

    @Override
    public void postHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            @Nullable ModelAndView modelAndView) {
        mark(request, "post");
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception ex) {
        mark(request, "completed");
    }
}
```

To apply the interceptor, register it with `WebMvcConfigurer#addInterceptors(...)` in the test context. When testing a successful `Callable`, you can assert the trace includes the initial request milestone, `async-started`, the subsequent dispatch milestone, `post`, and `completed`. Assert **relative ordering** rather than hardcoding every callback/dispatcher type across all servlet containers, especially when the app also has error handling or custom interceptors.

`AsyncHandlerInterceptor` is not a Servlet filter. Invoking an MVC interceptor on async dispatch and re-running a Servlet `Filter` depend on **two separate mechanisms**. To verify a custom filter runs on `DispatcherType.ASYNC`, check the dispatcher types configured when registering the filter and `shouldNotFilterAsyncDispatch()` branches if using `OncePerRequestFilter`.

## 9. SecurityContext on Worker Threads: Do Not Overgeneralize from Callable

The `Callable` example in section 6 verifies that Spring Security assists context propagation in Spring MVC-managed async flows. However, a self-managed executor does not automatically have that mechanism.

```java
CompletableFuture.supplyAsync(() -> {
    Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();
    return auth == null ? "anonymous" : auth.getName();
});
```

This snippet runs on `CompletableFuture`'s default executor and **should not be assumed** to carry the current request's authentication. Use `DelegatingSecurityContextExecutor` when a task needs context and you control the executor:

```java
import java.util.concurrent.Executor;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;

Executor delegate = applicationExecutor; // Application-managed executor
Executor contextAware =
        new DelegatingSecurityContextExecutor(delegate);

contextAware.execute(() -> {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();
    // Perform work with the appropriate context.
});
```

`DelegatingSecurityContextExecutor` attaches `SecurityContext` for the runnable and cleans up afterward per the library's contract; you must still manage the underlying executor, its lifecycle, cancellation, and exception handling. Avoid storing a user's `SecurityContext` in a singleton or shared cache, as that can leak identities across requests.

With a `DeferredResult` completed via an external callback, a resilient approach is typically to **pass business identifiers verified on the initial request** (such as user ID, tenant ID) to the work needing them, rather than relying on an unguaranteed thread-local. If the work genuinely needs current execution permissions, establish an explicit context-propagation policy and also test the no-context case.

## 10. Multi-Cycle Async Dispatch and Subsequent Requests

Normally a `Callable` or `DeferredResult` triggers **one** async start and **one** dispatch to complete the response. `asyncDispatch(initial)` is only valid when the initial `MvcResult` actually started async processing and the needed result is ready.

If a handler or interceptor design genuinely initiates another async cycle, test each round explicitly:

```java
MvcResult first = mockMvc.perform(get("/api/work")
        .with(httpBasic("alice", "pw")))
    .andExpect(request().asyncStarted())
    .andReturn();

MvcResult next = mockMvc.perform(asyncDispatch(first))
    .andReturn();

// Only perform an additional asyncDispatch(next) IF the next
// round actually started async again by handler design.
```

The snippet above is a **control skeleton**, not a real endpoint example. Never call `asyncDispatch` unconditionally in a loop on an already-completed response, and never send a new request just to "continue dispatching" an old result. For applications with streaming or long polling, processing and test models differ from a simple `Callable`; pick the test API matching the response type.

Every subsequent HTTP request (such as a call issued after an async response completes) is a **new request** with its own authentication and authorization conditions. `alice`'s `SecurityContext` must never "leak" into an anonymous request sent afterward. A useful regression test is:

```java
// After alice's asyncDispatch completes...
mockMvc.perform(get("/api/async/callable"))
    .andExpect(status().isUnauthorized())
    .andExpect(request().asyncNotStarted());
```

This test does not prove everything about thread lifecycles, yet it catches misconfigurations that retain identity across requests if that bug occurs in the test context.

## 11. Minimum Test Matrix

For the example's `AsyncSecurityConfig` and controller:

| Request / scenario | Initial phase | Async dispatch phase | What must be proven |
| --- | --- | --- | --- |
| `alice` with `ROLE_READER`, `Callable` succeeds | `asyncStarted=true` | `200` and body `user=alice` | Valid SecurityContext inside Callable and MVC completes response |
| `alice`, `DeferredResult` awaiting result | `asyncStarted=true` | `200` and test-supplied body | Can complete asynchronously without `sleep` |
| Anonymous calls `Callable` | `401`, `asyncNotStarted` | No dispatch | Blocked before controller |
| `bob` with only `ROLE_GUEST` | `403`, `asyncNotStarted` | No dispatch | Authenticated yet lacks permission |
| `alice`, `Callable` throws exception | `asyncStarted=true` | `500` and error body | Async exception is mapped to response on dispatch |
| `alice`, then test sends anonymous request | `401` on new request | No dispatch | Does not assume prior request's identity stays active |

For endpoints using JWT/OAuth2, you can replace HTTP Basic with `Authorization: Bearer <token>` to test a real decoder/introspector; `.with(jwt())` or `.with(user(...))` fits when the goal is testing authorization logic with mocked authentication, **not** proving the Bearer filter or token-verification step ran.

## 12. Common Mistakes

**Forgetting `asyncDispatch(...)`.** The test only sees that the async request started and never asserts the final status/body. Always dispatch and check the HTTP response.

**Asserting status `200` on the initial request.** In many setups the initial response is not finalized yet; the test may check the wrong phase. Use `request().asyncStarted()` and `request().asyncResult(...)` before asserting post-dispatch status.

**Attempting `asyncDispatch` on a request blocked with `401/403`.** Authorization may reject the request **before the controller starts async**. Assert `request().asyncNotStarted()`; do not dispatch a non-async request.

**Using `@WithMockUser` and claiming HTTP Basic works.** `@WithMockUser` or `.with(user(...))` supplies mock authentication; it is useful for testing rules and certain context-propagation cases, yet does not run real password verification. Use `httpBasic(...)` when testing Basic authentication paths.

**Assuming every async thread has SecurityContext.** A Spring MVC-managed `Callable` integrates with Spring Security differently from arbitrary `CompletableFuture`/schedulers. Propagate context intentionally or pass identity data per contract.

**Using `Thread.sleep(...)` to wait for `DeferredResult`.** Tests become slow and flaky in CI. Hold the reference/future in a fixture, complete it deterministically, and use `getAsyncResult(timeout)` when needed.

**Skipping verification of filter/interceptor behavior on subsequent dispatches.** A request may pass the initial phase yet fail when Spring MVC maps the body, picks an exception handler, or runs custom interceptors on completion. Add `DispatcherType` tracing and test the final response.

**Assuming every Servlet filter re-runs on ASYNC dispatch.** Depending on dispatcher registration and `OncePerRequestFilter`, that can be false. Test the actual configuration and avoid hardcoding container-specific behavior unless policy requires it.

**Sharing a `DeferredResult` fixture in parallel tests.** A global `AtomicReference` can be overwritten by another request. Isolate per request or disable parallel execution for illustrative fixtures.

**Confusing Servlet async with Reactive.** `MockMvc` and `asyncDispatch` apply to Spring MVC Servlet. For `Mono`, `Flux`, `WebTestClient`, and `ReactiveSecurityContextHolder` in WebFlux, the testing model is different and you never use MockMvc's `asyncDispatch` to "drive" a Reactor pipeline.

## 13. Pre-Completion Checklist

- The endpoint returns a real async result type (`Callable`, `DeferredResult`, `WebAsyncTask`, or an MVC-supported type).
- `MockMvc` properly integrates the application's Spring Security Servlet filters.
- The initial request asserts `request().asyncStarted()` when authorized, or `asyncNotStarted()` when blocked before the controller.
- Async results are awaited/completed deterministically without arbitrary sleep intervals.
- `asyncDispatch(mvcResult)` is called to assert the final HTTP response: status, body, headers, errors.
- Cases cover `200` with valid permissions, `401` unauthenticated, `403` missing permissions, and async exception paths if required by contract.
- If testing a `Callable` that reads authentication, verified that context inside the task actually belongs to the right principal.
- Did not extrapolate `Callable` context propagation to arbitrary executors or `DeferredResult` callbacks.
- Filters/interceptors needing visibility on async dispatch are tested against real dispatcher types and lifecycles.
- A new request after an async response does not inherit the previous request's identity.
- Distinguished `MockMvc`'s Servlet async mechanism from `WebTestClient`'s Reactor context/WebFlux.

**Core takeaway:** testing asynchronous Servlet controllers with Spring Security does not stop at `request().asyncStarted()`. Clearly separate **verifying the start phase**, **verifying the task result**, and **async dispatching to verify the final HTTP response**. At the same time, verify that unauthorized requests are blocked before starting async, and that `SecurityContext` is propagated only to the intended tasks under the configured mechanism without leaking to other requests or threads.
