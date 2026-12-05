# Avoiding a Test Passing Simply Because the Async Branch Never Executed

In the **Asynchronous Execution and Context** chapter of the **SPRING_SECURITY_TESTING** module, a particularly deceptive risk of **false positives** occurs when a test finishes green while the critical processing never ran. A controller may have returned a `Callable`, `DeferredResult`, `CompletableFuture`, or `Mono`/`Flux`, while authentication, authorization, data queries, and exceptions only occur **when the work executes or the publisher is subscribed**. If a test only asserts that the request started async, returned an initial status, or constructed a publisher without checking the final outcome, the test can pass even when the protected branch actually fails.

The goal of this lesson is to verify **completion, errors, security identity, and side effects** of asynchronous branches using `spring-security-test`: `MockMvc` and `asyncDispatch(...)` for Servlet; `StepVerifier` and `WebTestClient` for Reactive. Tests must cover both **allowed** and **denied** users; you may use `@WithMockUser`, request post-processors, `SecurityContext`, or mocked JWT/OAuth2/OIDC principals depending on the goal. When real token authentication must be checked, do not confuse mock-principal tests with tests going through a decoder/introspection endpoint.

## 1. What Is a Test That Is "Green Before Work Starts"?

Examine these three test snippets:

```java
// Servlet: only knows the controller started async, has not verified the result.
mvc.perform(get("/api/jobs/42"))
    .andExpect(request().asyncStarted());

// Reactive: no subscriber => does not know whether the publisher emits data or error.
Mono<String> result = securedService.readJob("42");
assertNotNull(result);

// Async service: only knows CompletableFuture was created.
CompletableFuture<String> future = worker.startJob("42");
assertNotNull(future);
```

All three assertions can pass even if the underlying work throws an exception, returns wrong data, never runs, or gets rejected due to a missing `SecurityContext`.

| Model | Sign of checking only the start | Completion evidence required |
| --- | --- | --- |
| Spring MVC `Callable` | `request().asyncStarted()` | `asyncDispatch` then assert final status and body; check side effects |
| Spring MVC `DeferredResult` | Received the `DeferredResult` object | Data source called `setResult`/`setErrorResult`; redispatch and check result |
| `CompletableFuture`/`@Async` | `future != null`, `isDone()` at an arbitrary instant | `get(timeout, unit)` or assert completion/error, confirm real work ran |
| Reactor `Mono` | `Mono` is non-null | `StepVerifier` subscribes and verifies `onNext`/`onComplete` or `onError` |
| Reactor `Flux` | Publisher created | Verify elements and completion, or intentional cancellation for infinite streams |
| `WebTestClient` | Only `expectStatus().isOk()` | Verify body/stream/errors and actual security filter behavior |

**Rule:** For an async branch that performs business logic, *starting work does not equal completing work*. Write assertions that **definitively fail** if you deliberately make the async branch throw an exception or never emit a result.

```mermaid
flowchart LR
    T[Test sends request] --> F[Security filter: authN / URL rule]
    F --> H[Controller creates async work]
    H --> A[Async task or Reactor subscription]
    A --> P[Check SecurityContext / method security]
    P --> B[Business logic: data or error]
    B --> R[HTTP result or publisher signals]
    R --> V[Assert final result + side effects]
    H -. Only checks asyncStarted .-> X[False-green test]
```

## 2. Identify the Right Testing Layer Before Writing Assertions

A Spring Security system typically has several distinct checkpoints:

1. **HTTP filter chain:** `SecurityFilterChain` (Servlet) or `SecurityWebFilterChain` (Reactive) can reject requests **before** the controller creates any work. Here, anonymous callers usually receive 401 with HTTP Basic/Bearer, while authenticated users lacking permissions receive 403.
2. **Method security:** `@PreAuthorize`, `@PostAuthorize`, or service-layer policies may execute **inside** the asynchronous work, not when the HTTP request starts. Failure outcomes may appear only when the `Callable` runs or the publisher is subscribed.
3. **Business policy:** checks on subject, tenant, scope, or JWT/OAuth2/OIDC attributes after a principal exists. When this logic sits in an async branch, tests must catch errors and verify no unauthorized side effects occur.
4. **Exception handling:** errors inside an async task/publisher may be mapped to HTTP status codes **after redispatch** or by a WebFlux handler. A service-layer exception does not automatically become HTTP 403/500 without passing through an exception handler.

Do not equate an `AccessDeniedException` inside a `Mono` with HTTP 403, or assume every exception inside a `CompletableFuture` automatically produces 500. The final HTTP result depends on Spring Security, async handling mechanics, and the application's exception mapping.

## 3. Servlet: Use `asyncDispatch` to Surface `Callable` Results

Spring MVC supports controllers returning `Callable<T>`. The controller returns immediately, while the logic inside `call()` can run on another thread. Example:

```java
@RestController
class JobController {

    private final JobService jobs;

    JobController(JobService jobs) {
        this.jobs = jobs;
    }

    @GetMapping("/api/jobs/{id}")
    Callable<String> read(@PathVariable String id) {
        return () -> jobs.load(id);
    }
}

@Service
class JobService {

    private final AtomicInteger executions = new AtomicInteger();

    @PreAuthorize("hasAuthority('SCOPE_jobs.read')")
    public String load(String id) {
        executions.incrementAndGet();
        return "job:" + id;
    }

    public int executions() {
        return executions.get();
    }
}
```

The service must be managed as a **Spring bean**, and `@EnableMethodSecurity` must be active so `@PreAuthorize` executes through a proxy. If a test instantiates `new JobService()` or calls an internal method bypassing the proxy, it does not test real method security.

Example HTTP configuration blocking only unauthenticated requests at the filter, while job scope authorization is verified by the service inside the async task:

```java
@Bean
SecurityFilterChain httpSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/jobs/**").authenticated()
            .anyRequest().permitAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

In a `@SpringBootTest` class with `@AutoConfigureMockMvc`, wired with `MockMvc mvc`, the `JobService jobs` bean, and the real filter chain, the test **must execute both MockMvc passes**:

```java
@Test
void authorizedAsyncJobActuallyCompletes() throws Exception {
    int before = jobs.executions();

    MvcResult started = mvc.perform(get("/api/jobs/42")
            .with(user("fixture-reader")
                .authorities(new SimpleGrantedAuthority("SCOPE_jobs.read"))))
        .andExpect(request().asyncStarted())
        .andReturn();

    mvc.perform(asyncDispatch(started))
        .andExpect(status().isOk())
        .andExpect(content().string("job:42"));

    assertEquals(before + 1, jobs.executions());
}
```

`asyncDispatch` is `MockMvcRequestBuilders.asyncDispatch`, `request().asyncStarted()` is `MockMvcResultMatchers.request`, and `user(...)` comes from `SecurityMockMvcRequestPostProcessors`. Only after `asyncDispatch` does the test observe the **final response**. The counter adds evidence that the service actually ran; only use it when tests do not run concurrently with other requests mutating the same counter.

The `MvcResult` from the first call may already contain an `asyncResult` value, yet **the initial status is not the final business status**. A test ending right after `.andExpect(request().asyncStarted())` will fail to detect broken `job:42` content or an exception thrown inside the async task. You can add `.andExpect(request().asyncResult("job:42"))` when specifically checking the `Callable` result; still use `asyncDispatch` to verify HTTP mapping.

## 4. Async Error Paths: Do Not Test Only a Successful HTTP Status

An error from a `Callable` branch may appear only when the result is dispatched back to `DispatcherServlet`. For example, the service intentionally includes a test-only failure case:

```java
@PreAuthorize("hasAuthority('SCOPE_jobs.read')")
public String load(String id) {
    executions.incrementAndGet();
    if ("unavailable".equals(id)) {
        throw new IllegalStateException("fixture-downstream-unavailable");
    }
    return "job:" + id;
}
```

If the application has a policy mapping dependency failures to HTTP 503, you can declare a handler for this example:

```java
@RestControllerAdvice
class JobErrorHandler {

    @ExceptionHandler(IllegalStateException.class)
    ResponseEntity<String> downstreamFailure(IllegalStateException error) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body("dependency-unavailable");
    }

    // Illustrative response rule for method security errors inside Callable.
    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<String> accessDenied(AccessDeniedException error) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN)
            .body("access-denied");
    }
}
```

With the handler loaded in the test context, write both the `REQUEST` pass and the redispatch:

```java
@Test
void errorRaisedInsideCallableAppearsAtFinalResponse() throws Exception {
    MvcResult started = mvc.perform(get("/api/jobs/unavailable")
            .with(user("fixture-reader")
                .authorities(new SimpleGrantedAuthority("SCOPE_jobs.read"))))
        .andExpect(request().asyncStarted())
        .andReturn();

    mvc.perform(asyncDispatch(started))
        .andExpect(status().isServiceUnavailable())
        .andExpect(content().string("dependency-unavailable"));
}
```

HTTP 503 here is **the illustrative contract of `JobErrorHandler`**, not the default for every exception in Spring MVC. Without the handler, the exception may be rethrown or handled differently per configuration. The key lesson is that tests must reach **the final handling point**, where async errors actually surface.

### Where Are Unauthorized Requests Tested?

Because the example URL rule only requires `.authenticated()`, a user with `SCOPE_profile.read` can still pass the filter and start the `Callable`, yet `JobService`'s **method security** must reject it inside the async branch. With `JobErrorHandler` above, you can test this explicitly:

```java
@Test
void forbiddenInsideCallableIsObservedAfterRedispatch() throws Exception {
    int before = jobs.executions();

    MvcResult started = mvc.perform(get("/api/jobs/42")
            .with(user("fixture-reader")
                .authorities(new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(request().asyncStarted())
        .andReturn();

    mvc.perform(asyncDispatch(started))
        .andExpect(status().isForbidden())
        .andExpect(content().string("access-denied"));

    assertEquals(before, jobs.executions());
}
```

This test verifies that the error happens **when the `Callable` executes**, is mapped to HTTP 403 by the illustrative exception handler, and the body of `load` never runs. If your application lacks this handler, assert the exception/status according to **your actual configuration** rather than assuming every `AccessDeniedException` inside a worker yields the same body or status. Never use `request().asyncStarted()` as the sole assertion for a denied case.

If you change the URL rule to `.hasAuthority("SCOPE_jobs.read")`, an unauthorized request can be blocked **before the controller**: in that case, assert 403 and **do not expect `asyncStarted()`**. Both outcomes can be valid, yet they prove two different protection layers.

## 5. `DeferredResult`: A Test Can Pass Even If Nobody Called `setResult`

`DeferredResult<T>` lets another component complete the response after the controller returns. The data-producing branch might run in a thread pool, an event callback, a message listener, or an async service. Therefore, separate two assertions:

1. The request transitioned into async processing.
2. The result source called `setResult(...)` or `setErrorResult(...)`, and HTTP redispatch completed.

To make tests reproducible **without using `Thread.sleep()`**, create a callback port controllable from the test. Example fixture holding a pending `DeferredResult`:

```java
final class PendingReplyStore {
    private final AtomicReference<DeferredResult<String>> pending =
        new AtomicReference<>();

    DeferredResult<String> begin() {
        DeferredResult<String> reply = new DeferredResult<>(3_000L);
        pending.set(reply);
        return reply;
    }

    void complete(String value) {
        DeferredResult<String> reply = pending.getAndSet(null);
        if (reply == null || !reply.setResult(value)) {
            throw new IllegalStateException("No pending async reply");
        }
    }
}

@RestController
class DeferredController {
    private final PendingReplyStore replies;

    DeferredController(PendingReplyStore replies) {
        this.replies = replies;
    }

    @GetMapping("/api/deferred")
    DeferredResult<String> deferred() {
        return replies.begin();
    }
}
```

This is a **one-request-at-a-time fixture** illustrating completion control, not a production implementation or a system serving concurrent requests. In the test:

```java
MvcResult started = mvc.perform(get("/api/deferred")
        .with(user("fixture-reader")))
    .andExpect(request().asyncStarted())
    .andReturn();

replies.complete("completed-by-callback");

mvc.perform(asyncDispatch(started))
    .andExpect(status().isOk())
    .andExpect(content().string("completed-by-callback"));
```

If you forget to call `replies.complete(...)`, the test must not be accepted as passing: `asyncDispatch` cannot return the expected body, or must fail via a controlled timeout/error. To test failures, the fixture can add `reply.setErrorResult(exception)` and test the exception handler after redispatch.

**Security note:** With `DeferredResult`, work submitted by the application to an executor **does not automatically inherit the HTTP thread's `SecurityContext`**. If the callback needs authorization or a principal, design propagation explicitly; placing `@WithMockUser` on the test thread does not automatically make worker threads authenticated users.

## 6. `CompletableFuture`, `@Async`, and When Errors Are Observed

A test like this does not prove the branch inside `CompletableFuture` executed:

```java
CompletableFuture<String> future = reportWorker.fetch("r-7");
assertNotNull(future); // Does not check value, error, or completion.
```

An appropriate service test waits within a bound and inspects the exact outcome:

```java
@Test
void futureCompletesWithExpectedValue() throws Exception {
    CompletableFuture<String> future = reportWorker.fetch("r-7");

    assertEquals("report:r-7", future.get(3, TimeUnit.SECONDS));
    verify(reportGateway).load("r-7");
}
```

If the test intentionally makes the worker fail, verify `ExecutionException` and **the root cause**:

```java
@Test
void futureFailureIsObserved() {
    CompletableFuture<String> future = reportWorker.fetch("fail");

    ExecutionException error = assertThrows(ExecutionException.class,
        () -> future.get(3, TimeUnit.SECONDS));

    assertInstanceOf(IllegalStateException.class, error.getCause());
}
```

Both snippets are methods in a test class wired with `reportWorker`, `reportGateway`, Mockito/JUnit dependencies, and imports for `CompletableFuture`, `ExecutionException`, and `TimeUnit`. Do not use `join()` when you want a clear wait bound via `get(timeout, unit)`: `join()` has no timeout parameter, and errors are wrapped in `CompletionException` rather than `ExecutionException`.

When a Spring MVC controller returns a supported `CompletableFuture` or `CompletionStage`, add a `MockMvc` test using `request().asyncStarted()` and `asyncDispatch(...)` to assert the **final HTTP response**, just like `Callable`. Testing only `future.get()` at the service layer does not prove the filter chain and HTTP exception handling work.

### Do Not Use Instantaneous Checks or Arbitrary `sleep` Calls

`assertFalse(future.isDone())` right after `fetch()` is unstable: the job might finish before the assertion runs. Conversely, `Thread.sleep(500)` followed by a check can fail on slow CI or produce flaky passes. When ordering control is needed, use a `CountDownLatch`, a controllable test executor, or a fixture completion object; ensure timeouts and cleanup so tests do not hang indefinitely.

## 7. Propagating `SecurityContext` into Servlet Async Branches

Servlet security normally binds `SecurityContextHolder` to the request-processing thread. When moving work to another thread, you cannot assume identity appears automatically in every async task type:

| Mechanism | Context preservation capability | How to test |
| --- | --- | --- |
| Spring MVC `Callable` through Spring Security filter chain | Spring Security integrates with WebAsyncManager to propagate context to `Callable` | Read principal **inside `call()`**, check permissions and post-redispatch result |
| `DeferredResult` completed from a custom executor | Source thread context is **not automatically** propagated to app-created workers | Use executor/runnable wrappers and test both authorized and unauthorized branches |
| `@Async`/`CompletableFuture.supplyAsync` with custom executor | Does not reliably inherit thread-local `SecurityContext` on its own | Use `DelegatingSecurityContext*` or designed propagation, then await completion |
| Reactive `Mono`/`Flux` | Security context travels via **Reactor Context**, not Servlet thread-local | Use `ReactiveSecurityContextHolder`, `StepVerifier`, and proper publisher subscription |

Example proving `Callable` itself sees the real identity on the worker thread:

```java
@GetMapping("/api/async/whoami")
Callable<String> whoAmI() {
    return () -> {
        Authentication auth = SecurityContextHolder
            .getContext().getAuthentication();
        if (auth == null) {
            throw new IllegalStateException("Missing async SecurityContext");
        }
        return auth.getName();
    };
}

@Test
void callableReceivesSecurityContext() throws Exception {
    MvcResult started = mvc.perform(get("/api/async/whoami")
            .with(user("fixture-user")))
        .andExpect(request().asyncStarted())
        .andReturn();

    mvc.perform(asyncDispatch(started))
        .andExpect(status().isOk())
        .andExpect(content().string("fixture-user"));
}
```

This test is only meaningful if the Spring Security filter chain and Servlet async integration are loaded; `MockMvc` needs `.apply(springSecurity())` when built manually, or appropriate configuration like `@AutoConfigureMockMvc`. Do not read `SecurityContextHolder` **after `mvc.perform(...)` finishes** to infer worker context, because servlet filters may already have cleared the thread-local.

### Use a Propagating Executor for Custom Background Work

For `DeferredResult`/`@Async`, you can use Spring Security's `DelegatingSecurityContextExecutor` or `DelegatingSecurityContextAsyncTaskExecutor` wrappers. Example:

```java
@Bean
Executor securityAwareExecutor(TaskExecutor underlyingExecutor) {
    return new DelegatingSecurityContextExecutor(underlyingExecutor);
}

@Bean
AsyncTaskExecutor securityAwareAsyncTaskExecutor(
        ThreadPoolTaskExecutor workerPool) {
    return new DelegatingSecurityContextAsyncTaskExecutor(workerPool);
}
```

These are **two option patterns**, not necessarily both declared in a real application. Ensure tasks are **dispatched to the actual wrapped executor**, and that context is captured at the right moment for the request; never create a fixed ADMIN `SecurityContext` as the default for all tasks. With `@Async`, the executor must actually be selected by Spring Async, such as via `AsyncConfigurer` or a qualifier; merely defining a wrapper bean without wiring it has no effect.

In tests, create user A and user B with different privileges, check context **inside each task**, check final outcomes, and verify no authentication leaks from an earlier task to a later one when the thread pool reuses threads. Spring Security's wrapper is responsible for setting and cleaning up context, yet tests should still catch misconfigurations causing *context leaks*.

## 8. Reactive: `Mono`/`Flux` Executes Only with Proper Subscription

In WebFlux, the risk of false-green tests is even starker because `Mono`/`Flux` are typically **lazy publishers**:

```java
@Service
class ReactiveReportService {

    private final AtomicInteger subscriptions = new AtomicInteger();

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Mono<String> read(String id) {
        return Mono.defer(() -> {
            subscriptions.incrementAndGet();
            return Mono.just("report:" + id);
        });
    }

    int subscriptionCount() {
        return subscriptions.get();
    }
}
```

If a test merely calls `read("r-1")` and checks that the publisher is non-null, **`Mono.defer` has not run yet**. Use `reactor-test` with `StepVerifier` and configure the Reactor security context:

```java
Authentication reader = new UsernamePasswordAuthenticationToken(
    "fixture-reader", "N/A",
    List.of(new SimpleGrantedAuthority("SCOPE_reports.read")));

int before = reports.subscriptionCount();

Mono<String> result = reports.read("r-1")
    .contextWrite(ReactiveSecurityContextHolder.withAuthentication(reader));

StepVerifier.create(result)
    .expectNext("report:r-1")
    .verifyComplete();

assertEquals(before + 1, reports.subscriptionCount());
```

Tests must load the service as a **proxied Spring bean**, enable `@EnableReactiveMethodSecurity`, and import `StepVerifier`. If you instantiate `new ReactiveReportService()`, `@PreAuthorize` will not run; passing `StepVerifier` would only prove `Mono.defer` emits data, not authorization.

For a principal lacking permissions, the expected outcome at the method layer is a **publisher error**, not an HTTP status:

```java
Authentication wrongScope = new UsernamePasswordAuthenticationToken(
    "fixture-reader", "N/A",
    List.of(new SimpleGrantedAuthority("SCOPE_profile.read")));

int beforeDenied = reports.subscriptionCount();

Mono<String> denied = reports.read("r-1")
    .contextWrite(ReactiveSecurityContextHolder
        .withAuthentication(wrongScope));

StepVerifier.create(denied)
    .expectError(AccessDeniedException.class)
    .verify();

assertEquals(beforeDenied, reports.subscriptionCount());
```

This tests **both permission denial and that the `Mono.defer` branch never executed**. A test that only asserts a `Mono` was created or saw no `onNext` for a few milliseconds is insufficient to prove that.

### Using `PublisherProbe` to Verify a Branch Was Subscribed

When a service has multiple branches, you can use Reactor Test's `PublisherProbe` to detect which branch was actually subscribed:

```java
PublisherProbe<String> selected =
    PublisherProbe.of(Mono.just("visible-report"));

Mono<String> result = selected.mono()
    .map(value -> value.toUpperCase(Locale.ROOT));

StepVerifier.create(result)
    .expectNext("VISIBLE-REPORT")
    .verifyComplete();

selected.assertWasSubscribed();
selected.assertWasRequested();
```

This snippet only illustrates the probe technique. In actual tests, inject `selected.mono()` into the **dependency/branch inside the service under test** rather than probing a standalone publisher and assuming the service was tested. In unauthorized cases, use `probe.assertWasNotSubscribed()` to prove the method interceptor blocked execution before downstream ran.

## 9. `WebTestClient`: `exchange()` Sends a Real Request, Yet Header Checks Alone Are Insufficient

In Reactive HTTP tests, `.exchange()` genuinely triggers an HTTP exchange through the client bound to the app or server. However, asserting only `expectStatus().isOk()` does not necessarily prove all data **was emitted and processed successfully**; for streaming responses, status/headers can be sent before an element fails.

For finite responses (`Mono` or short `Flux`), check the **final body**:

```java
webTestClient.mutateWith(mockUser("fixture-reader")
        .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get().uri("/api/reports/r-1")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("report:r-1");
```

The client must be bound to an application context containing `SecurityWebFilterChain`, such as `.bindToApplicationContext(context).apply(springSecurity())`, or use a client properly configured by Spring Boot test. If using `bindToServer()` over real sockets, test-side `mockUser()` **does not become server authentication**; use appropriate Basic/Bearer fixtures instead.

For APIs returning a **finite** NDJSON `Flux<AuditEvent>`, extract the body stream and use `StepVerifier`:

```java
FluxExchangeResult<AuditEvent> response = webTestClient.get()
    .uri("/api/audit/stream")
    .accept(MediaType.APPLICATION_NDJSON)
    .exchange()
    .expectStatus().isOk()
    .returnResult(AuditEvent.class);

StepVerifier.create(response.getResponseBody())
    .assertNext(event -> assertEquals("opened", event.type()))
    .assertNext(event -> assertEquals("closed", event.type()))
    .expectComplete()
    .verify(Duration.ofSeconds(5));
```

This assumes the endpoint actually returns NDJSON with two `AuditEvent` items and the caller is authenticated per endpoint policy (or permitted in a test profile). `AuditEvent` is an application DTO, e.g., `record AuditEvent(String type) {}`. If the stream is **infinite**, do not wait for `onComplete`; consume an intentional number of elements and call `.thenCancel().verify(...)`, noting clearly that the test proves only the observed slice, **not all future events**.

### Denied Cases Must Verify Filters and Side Effects

In an API requiring `SCOPE_reports.read`, write three independent cases:

| Request | Expected outcome with illustrative Bearer/Basic resource server | Business branch |
| --- | --- | --- |
| Anonymous | 401 or challenge per configured entry point | Protected operation must not execute |
| Principal with `SCOPE_profile.read` but lacking `SCOPE_reports.read` | 403 when authenticated yet unauthorized | Protected data must not be emitted |
| Principal with `SCOPE_reports.read` | 200 and expected body/stream | Executes once per contract |

`mockJwt()`, `mockOpaqueToken()`, or `mockOidcLogin()` can build suitable identities for **post-authentication authorization tests**, yet do not verify JWT signatures, HTTP introspection, or OIDC callbacks. When real authentication is the goal, send test headers/tokens through a decoder or provider stub, and still assert the body/completion of the async branch.

## 10. Avoid Detached `subscribe()` and Swallowed Errors

An anti-pattern in a WebFlux controller:

```java
@PostMapping("/api/process")
Mono<String> process() {
    securedService.process().subscribe(); // Fire-and-forget, detached from the HTTP chain.
    return Mono.just("started");
}
```

An HTTP `200` response can be returned even if `securedService.process()` fails afterward, because the work was subscribed separately—making errors, cancellation, and `SecurityContext` hard to track. **A test asserting only the body `started` does not prove processing succeeded.** If the work is part of the response contract, compose it into the same pipeline:

```java
@PostMapping("/api/process")
Mono<String> process() {
    return securedService.process().thenReturn("completed");
}
```

Now errors from `securedService.process()` propagate up the HTTP publisher and must follow the exception policy. For intentional background work (job queues), design a **true asynchronous contract**: a `202 Accepted` response with a job ID, tracking final state via API or event tests, with explicit retry/idempotency. An HTTP 202 test only proves the job was **accepted**, not completed. Write separate tests waiting for the final state and checking worker permissions/side effects.

Similarly, `.onErrorResume(error -> Mono.empty())` can turn a security failure into an empty completed publisher; if a test only calls `.verifyComplete()`, it can pass even though the denial was swallowed. Assert **exact data** on the happy path and **exact error types** on negative paths; never turn `AccessDeniedException` into an allowed outcome just to avoid an error.

## 11. Synchronizing Tests Without Introducing Flakiness

Async tests often fail when execution speeds vary, especially on CI. Key principles:

- **Prefer completion signals:** `asyncDispatch`, `CompletableFuture.get(timeout, unit)`, `StepVerifier.verify(Duration)`, or terminal signals instead of `Thread.sleep`.
- **Use finite wait bounds:** never let `future.get()` block without a timeout or `StepVerifier` wait on an infinite stream forever; pick bounds wide enough for CI yet tight enough to surface hangs.
- **Control ordering via fixtures:** `CountDownLatch`, `Sinks.One`, an incomplete `CompletableFuture`, or a test-controlled `DeferredResult`; avoid relying on OS scheduling delays.
- **Avoid global counters in parallel tests:** when checking side effects, key assertions by request ID or use per-test isolated spies/mocks.
- **Ensure cleanup:** when creating executors, tasks, server stubs, or subscriptions for tests, clean up or cancel in `finally`/`@AfterEach` so threads and context do not leak to the next test.
- **Write diagnostic negative tests:** intentionally make the async branch throw an error, lack permissions, or emit nothing to confirm your test genuinely fails or captures the expected error.

Example creating a controllable async signal with Reactor `Sinks.One` without sleeping:

```java
Sinks.One<String> sink = Sinks.one();

StepVerifier.create(sink.asMono())
    .then(() -> assertEquals(
        Sinks.EmitResult.OK, sink.tryEmitValue("completed")))
    .expectNext("completed")
    .verifyComplete();
```

This verifies the publisher emitted data and completed **after subscription**. In real service tests, pass `sink.asMono()` into the dependency of the branch under test so completion of that exact branch—not an unrelated standalone publisher—is controlled and observed.

## 12. Verification Matrix Ensuring No Async Branch Is Missed

| Case | Tool | Mandatory evidence |
| --- | --- | --- |
| Allowed MVC `Callable` | `MockMvc` + `asyncDispatch` | `asyncStarted`, final HTTP 200, right body, service executed |
| MVC `Callable` throws error | `MockMvc` + exception mapping | Error status/body **after** redispatch; not just initial status |
| MVC user lacking permission at URL | MockMvc + security filter | 401/403 before async if URL rule blocks; controller never runs |
| MVC user lacking permission inside `Callable` | MockMvc + method security | Async branch denied, no protected data created, error observed after redispatch |
| Uncompleted `DeferredResult` | Fixture controlling `setResult` | Test does not pass on `asyncStarted` alone; real completion required |
| Allowed Future | `get(timeout, unit)` + spy | Final value and expected business call verified |
| Failing Future | `ExecutionException.getCause()` | Async exception not swallowed |
| Worker thread needing principal | `DelegatingSecurityContext*` + worker test | Right user inside task; no context leak between two users |
| Allowed Reactive `Mono` | `StepVerifier` | Expected `onNext` and `onComplete`, branch subscribed |
| Unauthorized Reactive `Mono` | `StepVerifier` | `onError(AccessDeniedException)`, downstream never ran |
| Finite WebFlux HTTP response | `WebTestClient.expectBody(...)` | Status and full body match |
| WebFlux streaming | `returnResult(...)` + `StepVerifier` | Elements actually emitted; intentional completion or cancellation |
| Fire-and-forget or queued job | API + job/event status | `202` means accepted only; test final worker state separately |

## 13. Hands-On Exercise: Catching and Fixing False-Green Tests

Create two test endpoints: Servlet `GET /api/jobs/{id}` returning `Callable<String>` and WebFlux `GET /api/reactive/reports/{id}` returning `Mono<String>`. Both require `SCOPE_reports.read` or an equivalent permission, with error branches and counters to observe business execution.

1. **Create an intentionally broken test:** assert only `request().asyncStarted()` in MockMvc or `assertNotNull(mono)` in Reactor. Add an always-throwing branch in the service, observe the test still passing, and explain why.
2. **Fix the Servlet test:** call `asyncDispatch(...)`, verify the real body, and test an `IllegalStateException` path with a custom status handler; verify the test cannot pass when the `Callable` does not run or returns wrong output.
3. **Test authorization:** use principals with and without `SCOPE_reports.read`. Separate HTTP-filter rejections (no `asyncStarted`) from method-security denials inside `Callable` (which may require redispatch to observe the error).
4. **Test `DeferredResult`:** use a pending-completion fixture; assert the request starts async, then explicitly call `setResult` and verify the final response. Repeat with `setErrorResult`.
5. **Test `CompletableFuture`:** verify success with `get(3, SECONDS)` and failure with `ExecutionException.getCause()`. If using `@Async`, verify the right executor and context propagation.
6. **Test Reactive:** use `StepVerifier` for allowed and denied `Mono`s; verify a downstream `PublisherProbe` is never subscribed when permissions are missing.
7. **Test Reactive HTTP:** use `WebTestClient` through a real `SecurityWebFilterChain`, testing anonymous, unauthorized, and authorized requests plus the **complete body**. For `Flux`, verify every element and policy-compliant completion or cancellation.
8. **Prevent context leaks:** run two async tasks with distinct identities on a thread-reusing executor; guarantee task B never sees A's `Authentication`.
9. **CI readiness:** remove timing-dependent `Thread.sleep`, set finite timeouts, and clean up executors/subscriptions. Never use real production accounts, JWTs, OAuth2 tokens, or OIDC sessions.

### Acceptance Criteria

- Tests do not stop at `asyncStarted`, initial HTTP headers/status, or a non-null publisher/future; they observe **the final result or error**.
- At least one negative case proves **the async branch truly executed and its error was detected**.
- `SecurityContext` is verified **inside the task or Reactor subscription**, not inferred from the test thread.
- Denied branches leak no data and produce no unauthorized side effects.
- Servlet tests distinguish initial requests from async redispatch; Reactive tests distinguish publisher assembly from subscription.
- HTTP tests use the real security filter chain and fixture authentication data, covering both allowed and denied cases.

## Takeaways

**A test can pass even when asynchronous code never ran at all.** On Servlet, `request().asyncStarted()` only proves async processing started; use `asyncDispatch(...)` to observe the final response, paired with content/error and side-effect assertions. For `CompletableFuture`, wait for completion with a timeout. For Reactor, `StepVerifier` must subscribe to the target publisher and check `onNext`/`onComplete` or `onError`; `WebTestClient` must verify the body/stream when that is part of the contract. Finally, verify `SecurityContext` reaches the right async branch and test both authorized and unauthorized users. That is how you prevent false positives in **SPRING_SECURITY_TESTING** without relying on wall clocks, thread-scheduler luck, or real production credentials.
