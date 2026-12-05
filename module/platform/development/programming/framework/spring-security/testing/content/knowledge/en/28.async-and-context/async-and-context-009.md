# Conditional Waiting and Time Limits in Test Cases

A Spring Security test sometimes fails not because authorization is wrong, but because **an assertion runs before asynchronous work has finished**. For instance, `POST /reports` returns `202 Accepted`, a worker processes the request and records a `REPORT_READY` event afterward; a test querying the database immediately will report a missing record. Fixing it with `Thread.sleep(3000)` may pass on a developer laptop yet stay flaky on CI. Worse still, a test that only checks HTTP `401`/`403` without waiting long enough to observe async tasks can miss unauthorized data writes **after the response has ended**.

This lesson belongs to the **Asynchronous Execution and Context** chapter of the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and practical HTTP protection using `spring-security-test` on Servlet and Reactive stacks, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed/denied cases. Its direct goal is **waiting on the condition under test and setting explicit time bounds per test case**, without equating test completion with completion of the request, business flow, or its side-effect tasks.

> **Principle:** Wait for an *observable condition* rather than a guessed duration. Every wait in a test must have a **finite deadline**. For security, HTTP outcomes and postconditions (database, events, access privileges, identity) must be verified at the right asynchronous boundaries.

## 1. Four Moments Often Confused

Suppose an API accepts a report-export command. The actual flow may look like this:

```mermaid
sequenceDiagram
    participant T as Test
    participant H as HTTP / Spring Security
    participant W as Async worker
    participant D as Repository / Event sink

    T->>H: POST /api/reports/export
    H->>H: Authentication + Authorization
    H-->>T: 202 Accepted
    H->>W: Create job (if authorized)
    W->>D: Save status COMPLETED
    D-->>W: Commit succeeds
    T->>D: Poll until status COMPLETED
    D-->>T: Condition met
```

Four milestones to distinguish:

1. **HTTP request accepted:** The filter chain and controller have started processing.
2. **HTTP response completed:** The test receives status/body; this may only mean "job accepted".
3. **Publisher/`Future` completed:** An async task emitted a terminal signal or finished.
4. **Side effect observed:** A transaction committed, an event was recorded, or external state changed.

`200 OK` or `202 Accepted` does not guarantee (3) and (4) have occurred; conversely, `401 Unauthorized` at the HTTP boundary must also be cross-checked to verify **no protected task was created**.

### 1.1. Waiting for the Right Evidence

| Question | Observation point | Appropriate wait mechanism |
|---|---|---|
| Has a Servlet `Callable`/`DeferredResult` produced a result? | `MvcResult` and async dispatch | `request().asyncStarted()`, `getAsyncResult(timeout)`, `asyncDispatch` |
| Has a `CompletableFuture` completed? | Future terminal state | `get(timeout, unit)`, `orTimeout` when appropriate |
| Will a DB state appear? | Repository/query | Awaitility `untilAsserted`/`until` with `atMost` |
| Was an event delivered to a listener? | Captured event or queue | Latch with timeout, Awaitility, Mockito `timeout(...)` |
| Did a `Mono`/`Flux` emit the expected signals? | Reactor subscriber | `StepVerifier` with `verify(Duration)` |
| Does logic depend only on clocks/delays? | Virtual Scheduler | `StepVerifier.withVirtualTime(...)` |
| Did the WebFlux server respond in time? | HTTP response | `WebTestClient.responseTimeout(...)` |
| Did the async service stop after an auth failure? | DB/outbox/queue + controllable gate | Observe postconditions and verify no unauthorized task was created |

**Do not reuse the same timeout across every boundary.** HTTP client timeout, test assertion timeout, `Mono.timeout()` in the app, database transaction timeout, and an actual job's business deadline are distinct policies.

## 2. Why Does `Thread.sleep()` Make Tests Unstable?

This is an anti-pattern:

```java
mockMvc.perform(post("/api/reports/export")
        .with(user("alice").roles("REPORT_USER")))
    .andExpect(status().isAccepted());

Thread.sleep(2000);

assertThat(exportRepository.findLatestFor("alice"))
    .isPresent();
```

If the worker finishes in 100 ms, the test wastes 1.9 seconds. If CI runs slower than 2 seconds, the test fails even though the system works properly. Even when the worker is fast, the test still does not prove **the condition was satisfied before a business deadline**; it only inspects a snapshot after a fixed wait.

A good wait has two properties:

- **Early exit:** Stops as soon as the condition is satisfied.
- **Bounded:** If the condition is never met, fails with context after a maximum duration.

For events/repositories, write:

```java
await()
    .atMost(Duration.ofSeconds(3))
    .pollInterval(Duration.ofMillis(50))
    .untilAsserted(() ->
        assertThat(exportRepository.findLatestFor("alice"))
            .isPresent()
            .get()
            .extracting(ExportJob::getStatus)
            .isEqualTo(ExportStatus.COMPLETED));
```

Example using [Awaitility](https://github.com/awaitility/awaitility), basic imports:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;
```

Here `untilAsserted` repeats the assertion until it passes or hits the limit. Each poll must be a **safe, effectively side-effect-free** read; never use polling to repeatedly invoke a job-creating `POST` endpoint.

### 2.1. The Right Condition Must Match the Contract

Checking that a record `exists()` may not be enough if the business contract requires a completed status and the exact owner. Choose assertions describing the true state:

```java
await().atMost(Duration.ofSeconds(3))
    .untilAsserted(() -> {
        ExportJob job = exportRepository
                .findByCorrelationId(correlationId)
                .orElseThrow();

        assertThat(job.getOwner()).isEqualTo("alice");
        assertThat(job.getStatus())
                .isEqualTo(ExportStatus.COMPLETED);
        assertThat(job.getDownloadUrl()).isNotBlank();
    });
```

When a repository reads from an eventually consistent read replica, account for delayed visibility and pick an appropriate deadline. Never inflate timeouts indefinitely to hide transaction bugs or flaky job processing.

## 3. Setting Time Budgets per Layer

There are at least four kinds of timeouts:

| Kind | Goal | Where configured | What happens on expiry? |
|---|---|---|---|
| **Business deadline** | Job/API must finish within business SLA | App/service/SLA | System handles error/cancel/compensate per contract |
| **HTTP client timeout** | Test does not hang waiting for response | `WebTestClient.responseTimeout(...)` or other HTTP client | Test fails at the I/O boundary |
| **Async result wait** | Finite wait for callback/Servlet async result | `MvcResult.getAsyncResult(timeout)` | Test fails if result does not arrive in time |
| **Assertion deadline** | Wait for postconditions/eventual consistency | Awaitility `atMost`, `Future.get`, `StepVerifier.verify(Duration)` | Test fails with the still-unmet condition |
| **Build/test runner timeout** | Prevent entire suite from hanging on deadlock | JUnit/Gradle/CI | Runner aborts or marks test failed |

Do not rely solely on CI's global timeout. It is usually far too wide, letting a single broken test stall the whole suite without revealing which boundary got stuck.

An illustrative test policy might define:

```java
private static final Duration HTTP_TIMEOUT =
        Duration.ofSeconds(3);

private static final Duration EVENTUAL_TIMEOUT =
        Duration.ofSeconds(5);

private static final Duration POLL_INTERVAL =
        Duration.ofMillis(50);
```

These are only **illustrative values**. Real numbers must come from your system contract, CI environment, and valid latencies; unit tests using virtual time usually need different deadlines than integration tests involving network/database I/O.

### 3.1. Be Careful About Timeout Ordering

Setting too tight a deadline at the HTTP layer and expecting DB assertions to run makes no sense: HTTP fails before returning a correlation ID. Conversely, setting `atMost(30 seconds)` for pure in-memory `Mono` logic with no I/O distorts the test scope.

Clarify each step:

```text
T0: test sends request
T1: request completes and supplies jobId
T2: job COMPLETED or FAILED is observed
T3: test concludes

HTTP timeout: bounds T0 → T1
Business deadline: contractual bound of T1 → T2
Awaitility timeout: time test spends observing T1 → T2
```

An **assertion timeout** does not necessarily trigger a **business timeout**. If the service has no production timeout, `await().atMost(...)` failing only stops the test; the task may keep running afterward. When testing cancellation or rollback, verify it explicitly.

## 4. Servlet: MockMvc and Asynchronous Request Processing

Spring MVC supports `Callable`, `DeferredResult`, `CompletionStage`, and corresponding async return types. A request can **start** async processing before the final response is ready. `MockMvc` supports two-step testing:

1. Send the initial request; assert `request().asyncStarted()`.
2. Wait finitely for the async result and call `asyncDispatch` to execute the remaining dispatch, then assert final status/body.

Illustrative controller:

```java
@RestController
@RequestMapping("/api/async")
class AsyncGreetingController {

    @GetMapping("/name")
    Callable<Map<String, String>> name() {
        return () -> Map.of(
                "name",
                SecurityContextHolder.getContext()
                    .getAuthentication()
                    .getName());
    }
}
```

Typical imports:

```java
import java.util.Map;
import java.util.concurrent.Callable;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
```

Spring Security integrates `WebAsyncManagerIntegrationFilter` to propagate `SecurityContext` to Spring MVC's `Callable` execution thread in standard setups. This **does not automatically apply** to arbitrary `CompletableFuture.supplyAsync(...)`/`@Async` calls created by the application.

### 4.1. Testing with asyncStarted, Bounded Wait, and asyncDispatch

```java
@SpringBootTest
@AutoConfigureMockMvc
class AsyncGreetingIT {

    @Autowired
    MockMvc mockMvc;

    @Test
    void callableUsesAuthenticatedPrincipal()
            throws Exception {

        MvcResult started =
                mockMvc.perform(
                        get("/api/async/name")
                            .with(user("alice")
                                .roles("REPORT_USER")))
                    .andExpect(request().asyncStarted())
                    .andReturn();

        // Wait up to 2 seconds for Spring MVC to produce the async result.
        assertThat(started.getAsyncResult(2000))
                .isNotNull();

        mockMvc.perform(asyncDispatch(started))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name")
                        .value("alice"));
    }
}
```

Main static imports:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
```

Note: `getAsyncResult(2000)` takes a timeout in **milliseconds**. If the async result fails to appear in time, the test fails/throws via Spring Test rather than waiting forever. `asyncDispatch` is required to check the final response, not just the pre-completion request state.

This test assumes the application has a security chain allowing `REPORT_USER` to `/api/async/name`, and `MockMvc` integrates Spring Security filters. If the controller is unmapped or the filter chain does not run, a lone status code is incomplete evidence.

### 4.2. Common Mistake: Asserting Response Before asyncDispatch

```java
// Semantically WRONG for a response produced asynchronously.
mockMvc.perform(get("/api/async/name")
        .with(user("alice")))
    .andExpect(status().isOk());
```

The initial status may just be a provisional value before async dispatch finishes; the body may not contain the final payload yet. A test can pass without ever asserting the final returned data.

Similarly, if using `@WithMockUser` in a `Callable` test, verify that security context reaches **the `Callable` thread** via Spring Security integration. An assertion that only reads `SecurityContextHolder` on the JUnit thread does not prove the async worker received the right principal.

## 5. Controlling Completion with CompletableFuture Instead of Sleep

For async flows whose completion you can actively drive, use a **test-controlled Future** to avoid clock dependencies. The pattern below shows a service returning a future; the controller continues only once the future completes.

```java
public interface ReportQuery {
    CompletableFuture<String> fetch(String reportId);
}

@RestController
class AsyncReportController {

    private final ReportQuery query;

    AsyncReportController(ReportQuery query) {
        this.query = query;
    }

    @GetMapping("/api/reports/{id}/async")
    CompletableFuture<Map<String, String>> report(
            @PathVariable String id) {

        return query.fetch(id)
                .thenApply(value -> Map.of(
                        "id", id,
                        "value", value));
    }
}
```

Imports:

```java
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
```

A controllable fake:

```java
final class ControlledReportQuery implements ReportQuery {

    private final ConcurrentMap<String, CompletableFuture<String>>
            pending = new ConcurrentHashMap<>();

    @Override
    public CompletableFuture<String> fetch(String id) {
        return pending.computeIfAbsent(
                id, key -> new CompletableFuture<>());
    }

    void complete(String id, String result) {
        CompletableFuture<String> future = pending.get(id);
        if (future == null) {
            throw new IllegalStateException(
                    "No pending request for " + id);
        }
        future.complete(result);
    }

    void reset() {
        pending.clear();
    }
}
```

Use the fake as a test bean replacing the report-reading port; keep the real **MVC controller and SecurityFilterChain**. When testing security flows, swap only the external I/O boundary, not the entire filter chain.

```java
@Test
void completesOnlyAfterControlledSignal() throws Exception {
    String reportId = "r-42";

    MvcResult pending = mockMvc.perform(
                get("/api/reports/{id}/async", reportId)
                    .with(user("alice")
                        .roles("REPORT_USER")))
            .andExpect(request().asyncStarted())
            .andReturn();

    controlledQuery.complete(reportId, "READY");

    assertThat(pending.getAsyncResult(2000))
            .isNotNull();

    mockMvc.perform(asyncDispatch(pending))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(reportId))
            .andExpect(jsonPath("$.value").value("READY"));
}
```

`controlledQuery` is an injected test bean holding per-test state; reset it so `CompletableFuture` instances do not leak across test cases. When running tests in parallel, use distinct report IDs or isolate the fake per test context.

### 5.1. Checking Auth Before Creating Async Work

An important negative test:

```java
@Test
void forbiddenRequestMustNotEnqueueAsyncWork()
        throws Exception {

    String reportId = "r-forbidden";

    mockMvc.perform(
                get("/api/reports/{id}/async", reportId)
                    .with(user("mallory")
                        .roles("GUEST")))
            .andExpect(status().isForbidden());

    assertThat(controlledQuery.hasPending(reportId))
            .isFalse();
}
```

`hasPending(reportId)` is a read-only helper to add to the fake (`return pending.containsKey(reportId)`). This test fits when authorization occurs **before the controller**. If the application creates work in a filter/service prior to permission checks, you may need a spy/fake at the job-submission port and assert zero invocations.

Do not try to call `asyncDispatch` when a request was rejected before async started. When `403` is returned directly by a security filter, `request().asyncStarted()` must **not** be asserted.

## 6. Awaitility: Waiting for Repositories or Events to Reach Expected State

Many systems use message brokers, outboxes, schedulers, webhooks, or job queues. The outcome to verify may not be tied to a controller `Future`. In that case, waiting on an **observable business condition** is appropriate.

Maven or Gradle dependency (example):

```groovy
dependencies {
    testImplementation 'org.awaitility:awaitility'
}
```

A test after a successful request:

```java
@Test
void allowedExportEventuallyCreatesCompletedJob()
        throws Exception {

    String correlationId = UUID.randomUUID().toString();

    mockMvc.perform(post("/api/exports")
                .with(user("alice")
                    .roles("EXPORTER"))
                .with(csrf())
                .header("X-Correlation-Id", correlationId))
            .andExpect(status().isAccepted());

    await()
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(50))
        .untilAsserted(() -> {
            ExportJob job = repository
                .findByCorrelationId(correlationId)
                .orElseThrow();

            assertThat(job.getStatus())
                    .isEqualTo(ExportStatus.COMPLETED);
            assertThat(job.getOwner())
                    .isEqualTo("alice");
        });
}
```

`ExportJob`, `ExportStatus`, the repository, and the endpoint are business examples; corresponding implementations are needed to run the snippet as-is. `.with(csrf())` applies when a Servlet app protects write requests with CSRF; in a stateless Bearer API with a different setup, tests should preserve production policy.

`untilAsserted` does not assume the job succeeds immediately. It checks eventual completion **before the test deadline**. If the job runs past the deadline, the most recent failing assertion helps debug the unexpected state.

### 6.1. Use Correlation IDs Instead of Reading "the Latest Job"

In parallel tests, `findLatestJob()` can return a job created by another test. Every request should carry its own `correlationId`/job ID and query that exact record:

```java
String correlationId =
        "it-" + UUID.randomUUID();

await().atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(repository.findByCorrelationId(
                correlationId))
            .isPresent());
```

Beyond reducing flakiness, correlation IDs help verify that **the event came from the right user/tenant/request**. For security, this is vital: a job appearing for Alice does not prove Bob's job was prevented if the query is too broad.

### 6.2. Poll Interval Is Not Business Timeout

`pollInterval(50 ms)` only controls how often state is read; `atMost(5 s)` sets the test deadline. Picking too tiny a poll interval can increase DB/queue load and cause spurious resource-contention failures. Picking too large an interval delays recognizing when the condition became true. Good values depend on your system.

Do not set `atMost` excessively high to mask a hanging system. If a worker fails to emit an event, the test should fail fast and show diagnostic info: job ID, last observed status, exception cause, retry count, and trace ID (never log credentials).

## 7. Testing That Something **Did Not Happen**: Risk of False Negatives

This test provides weak evidence:

```java
mockMvc.perform(post("/api/exports")
        .with(user("mallory").roles("GUEST"))
        .with(csrf()))
    .andExpect(status().isForbidden());

assertThat(repository.countFor("mallory"))
    .isZero();
```

At the exact instant of the assertion, a worker may **not yet** have written the job to the DB; a few hundred milliseconds later it appears. On a slow CI runner, the test can pass despite a security bug.

There are two complementary techniques, depending on architecture.

### 7.1. Verify the Job-Submission Port Was Never Called

At the controller/service boundary, inject a synchronous fake or spy for enqueue/publish actions. After HTTP `403`, assert no enqueue occurred:

```java
mockMvc.perform(post("/api/exports")
        .with(user("mallory").roles("GUEST"))
        .with(csrf()))
    .andExpect(status().isForbidden());

verifyNoInteractions(exportQueue);
```

If authorization happens before the handler, this test can prove **the request created no job through the observed port**. However, if the port was called via another method or the system has a secondary path, inspect the right collaborator.

### 7.2. Observe Absence Over a Finite Window

Awaitility can require a condition to stay true continuously over an interval:

```java
await()
    .during(Duration.ofMillis(300))
    .atMost(Duration.ofSeconds(2))
    .pollInterval(Duration.ofMillis(25))
    .until(() ->
        repository.findByCorrelationId(
                correlationId).isEmpty());
```

The test above verifies that "no job exists" **remains true throughout the observation window**. It cannot prove no event will ever appear after the window, so use it only when there is a practical reason for the window (e.g., a worker/queue has a known processing bound). For critical security checks, prioritize proving the command **was never enqueued in the first place**, or use a deterministically controllable gate/signal in the pipeline.

`await().during(...)` intentionally consumes active test time; that is a deliberate cost for a **negative temporal assertion**, unlike an unconditioned `Thread.sleep`.

### 7.3. Using a Gate to Eliminate Timing Assumptions

With a fake queue that processes messages only when signaled by the test, you can:

1. Send the rejected request.
2. Verify the fake queue received no message.
3. Open the gate for the worker and wait synchronously until all **received** messages finish processing.
4. Assert the repository did not change.

This approach is stronger than "sleep a bit and check the DB" because the test knows exactly which work was received and when the pipeline settled. However, the **gate** must be designed properly: if the producer is forbidden from creating a message on error paths, asserting at the enqueue point remains the most important check.

## 8. CompletableFuture and CountDownLatch: Bounded Waiting

For asynchronous Java tasks, `Future.get` has a timeout overload:

```java
CompletableFuture<String> result =
        asyncService.generateReport("r-42");

String value =
        result.get(2, TimeUnit.SECONDS);

assertThat(value).isEqualTo("READY");
```

If the task does not finish, `get` throws `TimeoutException`; the test does not hang indefinitely. Distinguish:

- `future.get(timeout, unit)`: bounds **how long the test thread waits**.
- `future.orTimeout(timeout, unit)`: causes the future to **complete exceptionally** on expiry (mutating future state, which can affect other consumers).
- `future.completeOnTimeout(value, timeout, unit)`: completes with a fallback value on expiry; never use this to "make a test green" if the test is meant to catch timeout errors.

When using `CountDownLatch`, always use the timeout overload too:

```java
CountDownLatch delivered = new CountDownLatch(1);

eventBus.register(event -> {
    if (event.correlationId().equals(correlationId)) {
        delivered.countDown();
    }
});

triggerAction();

assertThat(delivered.await(3, TimeUnit.SECONDS))
        .as("Wait for event of the matching correlationId")
        .isTrue();
```

Use a latch when you have an **exact signal** from producer/consumer. Do not turn a `CountDownLatch` into a global lock shared across parallel tests; an event from test A must not make test B pass.

### 8.1. Be Careful with `join()`

`CompletableFuture.join()` can block indefinitely if the future is never completed. In async tests that may fail, prefer `get(timeout, unit)` or centralized deadlines. When a future throws an error, preserve the root cause with matching assertions/exceptions rather than catching every `Exception` and treating the test as passing.

## 9. Mockito.timeout: Use in the Right Scope

Mockito supports verifying an invocation **that may arrive later**:

```java
verify(eventPublisher,
        timeout(2000).times(1))
    .publish(argThat(event ->
        correlationId.equals(
                event.correlationId())));
```

This is useful when checking that a test double receives a call within a short window. However, `verify(..., timeout(...))` only confirms **the invocation occurred**, not that a DB transaction committed or a consumer processed it successfully.

Notes:

- Invocation verification with `timeout` **does not replace** verifying the outcome of async processing.
- For absence within a window, Mockito provides `after(...)`, yet absence checks still apply only over a finite observation period.
- Do not call `verifyNoInteractions` right after calling an async producer and conclude the event is never emitted; verify whether the producer crossed the observed boundary.
- Do not assert `times(1)` if the contract allows retries/idempotency where physical call counts differ from business-effect counts; check final state and idempotency instead.

## 10. Reactor: StepVerifier Verifies Completion Signals Within a Deadline

In WebFlux, a `Mono`/`Flux` executes only when subscribed. `StepVerifier` both subscribes and checks the signal sequence. Bounded form:

```java
Mono<String> result =
        reportService.readReport("r-42");

StepVerifier.create(result)
        .expectNext("READY")
        .expectComplete()
        .verify(Duration.ofSeconds(3));
```

Distinguish:

- `.expectComplete()` declares the expected terminal signal; it does **not** subscribe or block yet.
- `.verify(Duration.ofSeconds(3))` triggers verification and bounds the wait time.
- `.verifyComplete()` is shorthand for expecting completion; when you want an explicit per-test deadline, use `.expectComplete().verify(Duration)` as above.
- `.expectError(...)` should only be used if the service is **actually** required to emit an error, never to mask errors caused by a missing Reactor security context.

Dependency:

```groovy
dependencies {
    testImplementation 'io.projectreactor:reactor-test'
}
```

Imports:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
```

### 10.1. Asynchronous Data and Event Ordering

A `Flux` can emit multiple events. If ordering is part of the contract:

```java
StepVerifier.create(eventStream)
    .expectNext("QUEUED")
    .expectNext("RUNNING")
    .expectNext("COMPLETED")
    .expectComplete()
    .verify(Duration.ofSeconds(3));
```

If the stream does not promise ordering (e.g., `Flux.merge(...)` from concurrent sources), do not hardcode ordered `expectNext` assertions; check the result set with `collectList()` and `containsExactlyInAnyOrder`, or appropriate predicates. Tests must match **the contract**, not rely on a scheduler happening to run in one order.

### 10.2. No Signal Within a Duration

`StepVerifier.expectNoEvent(Duration)` is useful for contracts with quiet periods. Remember that **subscription** itself counts as an event in `StepVerifier`; place `.expectSubscription()` before it:

```java
StepVerifier.create(
        Flux.just("READY").delayElements(
                Duration.ofMillis(200)))
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(100))
    .expectNext("READY")
    .expectComplete()
    .verify(Duration.ofSeconds(2));
```

Real-time examples can be affected by schedulers/CI load. When testing timing as pure logic, switch to **virtual time**.

## 11. Virtual Time: Avoid Waiting Real Time for Delay Logic

When logic depends solely on timers or Reactor schedulers, `StepVerifier.withVirtualTime` can advance **virtual** time rapidly without `Thread.sleep`.

```java
@Test
void reportBecomesReadyAfterFiveVirtualMinutes() {
    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofMinutes(5))
                    .map(ignored -> "READY"))
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(4))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("READY")
        .verifyComplete();
}
```

**Why is the publisher created inside the lambda?** `withVirtualTime` wires `VirtualTimeScheduler` for scheduler-backed operators created inside that scope. If you build a publisher containing `delay` **before** the lambda, it may already have bound to a real scheduler, preventing virtual time from taking effect.

Virtual time fits:

- Intentional delays (`Mono.delay`, `Flux.interval`).
- Retry/backoff using Reactor schedulers.
- Pipelines using `timeout(Duration)`.
- Logical deadline scenarios where you control the scheduler.

Virtual time **does not make** a real database commit faster, does not finish network requests, and does not shift the clock of a JWT decoder, DB, or external worker unless they are designed to share the same test clock.

### 11.1. Testing Application Timeouts Without Confusing Them with Test Timeouts

Suppose a service has a production timeout:

```java
Mono<String> withDeadline =
        remoteService.call()
            .timeout(Duration.ofSeconds(2));
```

This is an **in-application** timeout that can emit `TimeoutException` to the caller. Test:

```java
@Test
void serviceTimesOutWhenRemoteNeverReplies() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofSeconds(2)))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectError(TimeoutException.class)
        .verify(Duration.ofSeconds(3));
}
```

`verify(Duration.ofSeconds(3))` is the **test's safety bound**; `.timeout(Duration.ofSeconds(2))` is **the publisher's behavior**. The two numbers are not the same: 2 seconds is the virtual duration of the domain flow, whereas 3 seconds is the maximum real wall-clock time the test waits to verify.

Import:

```java
import java.util.concurrent.TimeoutException;
```

If a test sets `verify(Duration)` yet the application has no `.timeout(...)`, `StepVerifier` timing out only reports **the test did not receive a result**, not that the app cancels in-flight work on its own.

### 11.2. Testing Retry/Backoff with Virtual Time

```java
AtomicInteger attempts = new AtomicInteger();

StepVerifier.withVirtualTime(() ->
        Mono.defer(() -> {
            int attempt = attempts.incrementAndGet();
            if (attempt < 3) {
                return Mono.error(
                        new IllegalStateException("not-ready"));
            }
            return Mono.just("READY");
        }).retryWhen(
            Retry.backoff(2, Duration.ofSeconds(1))))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(10))
    .expectNext("READY")
    .verifyComplete();

assertThat(attempts.get()).isEqualTo(3);
```

This is a simple example; `Retry.backoff` has default jitter and exponential growth across retries. The virtual `thenAwait(10 seconds)` gives ample headroom for illustration, not an exact sum of each delay. If you need to verify each retry milestone, configure controlled jitter/schedulers and advance `thenAwait` per contract.

**Note:** Retrying a protected request must never repeat non-idempotent writes or bypass authorization. For an OAuth2 Client, token retry/refresh is its own flow; verify the new token and identity after retry, not just attempt counts.

## 12. WebTestClient: Bounding HTTP Request Response Wait Time

For a Spring WebFlux app running on a random port, `WebTestClient` can configure `responseTimeout`:

```java
@SpringBootTest(
        webEnvironment =
            SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReactiveReportHttpIT {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .responseTimeout(Duration.ofSeconds(3))
                .build();
    }

    @Test
    void validBearerGetsReport() {
        client.get()
            .uri("/api/reports/current")
            .headers(headers ->
                headers.setBearerAuth(validSignedTestToken))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.owner").isEqualTo("alice");
    }
}
```

The `validSignedTestToken` variable and `/api/reports/current` endpoint are assumed business fixtures. To test **real JWTs**, the token must be validly signed and the server must keep production `ReactiveJwtDecoder`/validators. If only testing policies with a mock principal in a bind-to-context `WebTestClient` runtime, `mockJwt()` can be used, but never claim signature/issuer/audience validation was tested.

`responseTimeout` protects **the test client** from a response that fails to arrive within the chosen bound. It does not automatically cancel DB writes, message events, or internal server tasks. When the client hits a timeout, also check logs/correlation IDs and server-side cleanup/cancellation per contract.

### 12.1. HTTP Completion Does Not Mean the Job Is Finished

A WebFlux endpoint might return `202 Accepted` with a `jobId`. Separate the checks:

```java
EntityExchangeResult<JobAccepted> accepted =
        client.post()
            .uri("/api/exports")
            .headers(h ->
                h.setBearerAuth(validSignedTestToken))
            .bodyValue(request)
            .exchange()
            .expectStatus().isAccepted()
            .expectBody(JobAccepted.class)
            .returnResult();

JobAccepted job = accepted.getResponseBody();
assertThat(job).isNotNull();

await().atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(jobRepository
            .findById(job.jobId()))
            .isPresent()
            .get()
            .extracting(ExportJob::status)
            .isEqualTo(ExportStatus.COMPLETED));
```

This is a skeleton: `JobAccepted`, `jobRepository`, `request`, and DTOs must be implemented in the application. If the Reactive app persists to DB returning `Mono<ExportJob>`, use `StepVerifier` with a timeout instead of a blocking repository query, or use a test port designed for async querying.

**Never poll the same endpoint that creates jobs.** Poll a status-reading endpoint (or the repository/fake external port) to avoid accidentally creating N extra jobs.

## 13. SecurityContext in Servlet Asynchronous Work

A test that waits properly still sees the wrong principal if security context is not propagated through the executor.

### 13.1. Spring MVC Callable and WebAsyncManager

For `Callable<T>` returned directly from a Spring MVC controller, Spring Security supports context integration via `WebAsyncManagerIntegrationFilter` in the standard filter chain. Tests should verify:

- The request carries `alice`'s authentication.
- Inside `Callable`, `SecurityContextHolder.getContext().getAuthentication()` is `alice`.
- `asyncDispatch` returns the right result.
- Unauthorized requests are rejected before running the `Callable`.

The pattern in section 4 handles the initial wiring, while rules in the project's `SecurityFilterChain` must be configured accordingly.

### 13.2. @Async or Self-Managed Executors Need Explicit Propagation

The snippet below is **not guaranteed** to have the caller's principal:

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() ->
            SecurityContextHolder.getContext()
                .getAuthentication()
                .getName());
```

It may run on the common pool, where the request's `ThreadLocal` is **not propagated**. Do not fix this with `MODE_INHERITABLETHREADLOCAL` for thread pools. When a worker needs context, use Spring Security's dedicated wrappers or pass verified identity claims per contract.

Verifiable example:

```java
ExecutorService delegate =
        Executors.newSingleThreadExecutor();

try {
    SecurityContext context =
        SecurityContextHolder.createEmptyContext();

    context.setAuthentication(
        UsernamePasswordAuthenticationToken
            .authenticated(
                "alice", "N/A",
                AuthorityUtils.createAuthorityList(
                    "ROLE_REPORT_USER")));

    SecurityContextHolder.setContext(context);

    Executor secured =
        new DelegatingSecurityContextExecutor(delegate);

    CompletableFuture<String> future =
        CompletableFuture.supplyAsync(
            () -> SecurityContextHolder.getContext()
                .getAuthentication()
                .getName(),
            secured);

    assertThat(future.get(2, TimeUnit.SECONDS))
        .isEqualTo("alice");
} finally {
    SecurityContextHolder.clearContext();
    delegate.shutdownNow();
}
```

Imports:

```java
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;
```

This is a low-level example explaining propagation. In a real application, `DelegatingSecurityContextAsyncTaskExecutor`, `DelegatingSecurityContextExecutorService`, or an appropriate adapter must be configured at the exact executor boundary used by `@Async`/tasks. Also verify context cleanup after tasks; never share a mutable `Authentication` across requests.

### 13.3. Awaitility Does Not Automatically Carry the JUnit Thread's SecurityContextHolder

Awaitility often polls conditions on another thread. Avoid writing:

```java
// Easy to misread: SecurityContextHolder is thread-bound.
await().atMost(Duration.ofSeconds(2))
    .until(() ->
        SecurityContextHolder.getContext()
            .getAuthentication() != null);
```

The test might only be observing the polling thread's `ThreadLocal`, not the principal inside the async job. Instead, inspect results written by the worker to a fake/repository under a **correlation ID**, or use a synchronization primitive/callback at the observed boundary. If business logic needs a principal inside the worker, the test must assert **the task's output reflects the right principal**, not inspect a holder on a different thread from afar.

## 14. Reactor Context: Identity Follows the Subscriber, Not the Test Thread

Spring WebFlux stores security context in `ReactiveSecurityContextHolder` via the subscription's Reactor Context. Pure Reactive tests should supply context directly to the pipeline:

```java
Authentication alice =
    UsernamePasswordAuthenticationToken
        .authenticated(
            "alice", "N/A",
            AuthorityUtils.createAuthorityList(
                "SCOPE_reports.read"));

Mono<String> current =
    ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName)
        .delayElement(Duration.ofMillis(20))
        .contextWrite(
            ReactiveSecurityContextHolder
                .withAuthentication(alice));

StepVerifier.create(current)
    .expectNext("alice")
    .expectComplete()
    .verify(Duration.ofSeconds(2));
```

`delayElement` illustrates that an operator can switch schedulers/threads while identity still stays with the Reactor subscription. Tests do not need to call `SecurityContextHolder.setContext(...)` on the JUnit thread.

For WebFlux HTTP, use:

```java
client.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_reports.read")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

Use `mockJwt()` only when the goal is **authorization with a mocked authentication**. To test a JWT decoder, send a real signed Bearer header over HTTP. Similarly, `StepVerifier.verify(Duration)` timing out does not prove missing permissions; it only indicates the publisher did not emit expected signals in time.

### 14.1. Do Not Spawn Detached Subscriptions That Lose Correlation

Code like the following is an anti-pattern inside a service:

```java
// Avoid subscribing manually inside a service.
auditPublisher.publish(event).subscribe();
return Mono.just("ACCEPTED");
```

A test waiting for the `ACCEPTED` response may finish before audit/publish executes, and Reactor Context is not guaranteed to be preserved as intended in the detached subscription. Replace with a deliberately composed chain:

```java
return auditPublisher.publish(event)
        .thenReturn("ACCEPTED");
```

If the domain truly requires fire-and-forget via a queue, use an explicit enqueue port and measure that port's ack/commit; do not treat the response of a lone `Mono` as proof that the whole queue was processed.

## 15. Testing Expired JWTs: Use a Test Clock, Do Not Wait for Token Death

Another anti-pattern:

```java
String token = createJwtExpiringInOneSecond();
Thread.sleep(1500);
assertUnauthorized(token);
```

This is both slow and sensitive to clock skew, CI timing, and caching. Instead, **mint a JWT whose `exp` is already far enough in the past** for the validator to reject it:

```java
Instant now = Instant.now();

String expiredJwt = signJwt(
        now.minusSeconds(3600),
        now.minusSeconds(600),
        Set.of("reports.read"));
```

Or, if testing exact `exp/nbf` boundaries, inject `Clock.fixed(...)` into the validator/decoder/test fixture where supported and test against a fixed instant. Do not use Reactor virtual time assuming a JWT decoder or authorization server shifts its clock with the Reactor scheduler.

When receiving `401` for an invalid JWT, tests should check:

- A validly signed JWT with valid issuer/audience/expiry **is accepted**.
- An expired JWT with otherwise valid fields is rejected.
- A JWT with an invalid signature but valid timestamps/claims is rejected.
- A rejected request triggers no async data-writing jobs.

For an OAuth2 Client performing token refresh or OIDC login, the test setup differs from a Resource Server; use the matching manager/provider and clock, and never use `@WithMockUser` to claim real refresh ran.

## 16. Application Timeouts vs. Cancellation: Two Different Things

Suppose a WebFlux service uses:

```java
return remoteApi.fetchReport()
        .timeout(Duration.ofSeconds(2))
        .onErrorResume(TimeoutException.class,
                ex -> Mono.error(
                    new ReportUnavailableException(
                        "Remote API timed out")));
```

The application has explicit timeout behavior. A test can simulate a remote that never replies:

```java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(2))
            .onErrorMap(
                TimeoutException.class,
                ex -> new ReportUnavailableException(
                    "Remote API timed out")))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(2))
    .expectError(ReportUnavailableException.class)
    .verify(Duration.ofSeconds(3));
```

At the HTTP layer, the app's custom exception handler may map this to `503`, `504`, or another status per contract; dedicated controller/request tests must verify that mapping.

**Timeout does not mean all side-effect tasks were cancelled.** For example, a `CompletableFuture`, a blocking database call, or an already-enqueued message may keep running after the client disconnects. Therefore, add tests for idempotency, cancellation propagation, and data protection by design; especially for `401/403` requests, never allow business work to start before the proper authorization step.

### 16.1. Distinguishing Test Deadlines from System Deadlines

A test using `StepVerifier.verify(Duration.ofSeconds(3))` without `.timeout(...)` inside the publisher **does not prove** how production handles slowness. If a security or operational requirement says requests must time out within 2 seconds, tests must exercise the timeout implementation and assert the matching error/mapping rather than letting the build runner kill the test after 3 seconds.

### 16.2. Guaranteeing Cleanup When Tests Fail

Every resource created for async testing must be released:

```java
ExecutorService executor =
        Executors.newSingleThreadExecutor();

try {
    // Bounded test.
} finally {
    executor.shutdownNow();
}
```

If using fake queues, latches, or pending futures, add cleanup in `@AfterEach`; if using real servers/consumers, tie lifecycle to the test context. A test failing by timeout that leaves workers running indefinitely can make the next test pass or fail spuriously from late side effects.

## 17. Avoiding Two Common Causes of Flakiness

### 17.1. Race Between "Registering a Listener" and "Emitting an Event"

Broken example:

```java
startAction();
eventBus.register(listener);
```

If the event fires before the listener is registered, the latch waits forever even though the app works properly. Register the listener/fake sink **before** triggering the action, or use a durable queue whose offset/cursor is established before the request.

A solid test:

```java
CountDownLatch received = new CountDownLatch(1);

eventBus.register(event -> {
    if (correlationId.equals(
            event.correlationId())) {
        received.countDown();
    }
});

startAction();

assertThat(received.await(
        3, TimeUnit.SECONDS)).isTrue();
```

### 17.2. Parallel Tests Sharing State or Global Timeouts

A `static CompletableFuture` shared between Alice and Bob can let test A complete test B's future. Mutating an `Awaitility` global default in one test can affect the entire suite. A global `StepVerifier.setDefaultTimeout` can alter another test's deadline.

Prefer:

- Giving each test its own fake, queue, `correlationId`, DB fixtures, and timeouts.
- Specifying `atMost(...)`, `responseTimeout(...)`, and `verify(Duration)` **explicitly at each call site**.
- Cleaning up `SecurityContextHolder` and test resources after each test.
- If multiple tests share an `ApplicationContext` with shared workers, performing controlled resets between tests or isolating contexts when needed.
- Enabling parallel execution only when data and execution schedules cannot cross identities or tenants.

## 18. Security Testing Across Asynchronous Flows

A security test suite must verify **who is allowed to execute work** and **when work gets executed**:

| Case | Principal/credential | Async scenario | Expectation |
|---|---|---|---|
| A01 | Alice with `REPORT_USER` | Controller returns `Callable` | After `asyncDispatch`, response reflects the right principal |
| A02 | Mallory lacking permission | Calls the same endpoint | Immediate `403`; no future/job created |
| A03 | No credentials | Calls authenticated endpoint | `401`; no work enqueued |
| A04 | JWT with invalid signature | HTTP Bearer via real decoder | `401`; DB/events unchanged |
| A05 | Valid JWT missing scope | Real signed Bearer header | `403`; no unauthorized export created |
| A06 | Valid Alice | Job finishes after `202` response | Awaitility reaches `COMPLETED` for the right correlationId |
| A07 | Denied Mallory | Worker queue may lag | Nothing enqueued; observe DB/events over a suitable window |
| A08 | Concurrent Alice/Bob | Two subscriptions/futures | No identity/tenant mixing |
| A09 | Worker times out | Remote `Mono.never()` or uncompleted fake | Contract timeout enforced, test bounded |
| A10 | Error mid-job | Exception in future/Flux | Error propagated or recorded, never reports false success |
| A11 | Retry | Token refresh / event handling | No duplicate unauthorized writes, idempotency preserved |
| A12 | Test cleanup | Timeout fails the test | No worker/queue leaks into subsequent tests |
| A13 | Async HTTP response with slow DB commit | `202` then `COMPLETED` status | Both HTTP and persistence measured |
| A14 | Reactive pipeline with scheduler switch | `publishOn`/`delayElement` | Reactor Context preserves principal |
| A15 | Servlet self-created executor | DelegatingSecurityContext wrapper | Right principal on worker; proper cleanup |
| A16 | Session with async request | Authentication loaded via session | Only the request's user, never the test thread's context |

Negative cases must have a **positive control**: if no jobs are ever created due to a misconfigured queue, a "low-privilege user creates no job" test can pass while the valid-user test catches the bug. When checking object-level access, inspect the specific resource rather than only HTTP status.

### 18.1. Assertions on Unauthorized Writes Must Be Stronger Than Response Checks

Suppose an async endpoint writes `Order`:

```java
mockMvc.perform(post("/api/orders/{id}/approve", orderId)
        .with(user("mallory").roles("GUEST"))
        .with(csrf()))
    .andExpect(status().isForbidden());

assertThat(orderRepository.findById(orderId)
        .orElseThrow().getStatus())
    .isEqualTo(OrderStatus.PENDING);
```

If a worker only runs after a queue receives a message, add an assertion that nothing was enqueued or observe over a window grounded in the contract. Do not call `await().untilAsserted(() -> assertThat(status).isEqualTo(PENDING))` and treat it as proof that a write never happens: that condition passes **on the very first poll** before an illegal worker executes. Use gates, enqueue-port spies, or `during(...)` as appropriate.

## 19. Debugging Strategy for a Timed-Out Test

When a test fails due to timeout, **before increasing the timeout**, classify the problem:

1. **No async request started?** Check `request().asyncStarted()` and endpoint mapping; the request may have been rejected by a security filter before reaching the controller.
2. **Async started, yet no result?** Check whether the future/latch was completed, whether the worker threw an exception, deadlocked, or was never scheduled.
3. **HTTP response arrived, yet DB unchanged?** Check the job queue, transaction commit, eventual consistency, and correlation ID.
4. **StepVerifier hung?** Check for unexpected `Mono.never()`, missing subscription, or a `Flux` that never completes per contract.
5. **Virtual time not advancing?** Check that the publisher was created *inside* `withVirtualTime`'s supplier, that operators use virtual-time schedulers, and that no real I/O is mixed in.
6. **WebTestClient response timeout?** Check server port, downstream network, connection pool, or streaming/infinite SSE responses (test by signals instead of waiting for body completion).
7. **Empty worker authentication?** Check `DelegatingSecurityContextExecutor`/`@Async` boundaries or Reactor Context rather than assuming the worker inherited the JUnit ThreadLocal.
8. **Fails only when CI runs in parallel?** Check test data, latches, global timeouts, clocks, shared `ApplicationContext`, and worker resources.
9. **Negative test passes too easily?** Run a positive control; verify jobs are not failing globally because the service/queue is broken.
10. **Side effects arrive after the test?** Check resource cleanup, pending futures, event retries, and test isolation.

If logging for diagnostics, record **correlation ID, job status, start/end timestamps, and exception type**; never log access tokens, refresh tokens, passwords, session cookies, or sensitive user details.

### 19.1. Error Messages More Helpful Than "Timed Out"

When a test stops via Awaitility, attach a description alongside the timeout:

```java
await("report export " + correlationId)
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(50))
    .untilAsserted(() ->
        assertThat(repository.statusOf(correlationId))
            .isEqualTo(ExportStatus.COMPLETED));
```

With `StepVerifier`, name tests after the expected signal (`shouldFailWhenRemoteNeverReplies`) and assert exact error types; with `MockMvc`, keep `MvcResult` and correlation IDs to debug async dispatch. Never turn a failure into `catch (Exception ignored)` just to let a test exit on time.

## 20. Comprehensive Hands-On Exercise: Export Runs Only When Authorized

This exercise combines **Spring Security with observable asynchronous work**. Suppose `POST /api/exports` requires `ROLE_EXPORTER`; when authorized, it returns `202` and a `jobId`, and a worker later writes status `COMPLETED`.

### Part A — Authorized

1. Send a `MockMvc` request with `.with(user("alice").roles("EXPORTER"))` and `.with(csrf())` if required by config.
2. Assert HTTP `202` and extract the `jobId`/correlation ID.
3. Use `await().atMost(...).untilAsserted(...)` to wait for `ExportJob.status == COMPLETED`.
4. Assert `owner == alice`, the right tenant, and that output is not confused with another job.
5. If exporting a file or emitting an event, verify content via a real or fake port at the right boundary.

### Part B — Unauthorized

1. Send the request with role `GUEST`.
2. Assert `403`.
3. Assert the enqueue/export worker port was not invoked for the rejected correlation ID.
4. If work could appear with delay, use `during(...)` or gate control to measure **absence over a meaningful window**.
5. Assert no unauthorized DB writes, outputs, or business events occurred.

### Part C — Reactive and Tokens

1. Build the equivalent WebFlux endpoint; use `WebTestClient` with a bounded `responseTimeout`.
2. For unit/service tests, use `StepVerifier` and Alice's Reactor Context to test the publisher.
3. With real JWT tokens, send a `Bearer` header over HTTP through production decoder/validators; verify missing/invalid token returns `401`, valid token missing scope returns `403`, and valid token with sufficient scope returns `202`.
4. For pure timer/retry/backoff logic, use `withVirtualTime` instead of `Thread.sleep`.
5. If the client times out waiting, verify cancellation/cleanup per its own contract — do not infer it from the test's `responseTimeout`.

### Self-Check Questions

**1.** Why is `Thread.sleep(2000)` unreliable for eventual consistency? Because it does not observe the condition, always waits the full 2 seconds, and may still be too short on CI.

**2.** Once `MockMvc` reports `asyncStarted()`, can you assert the final body immediately? No. You must wait for the async result and call `asyncDispatch` to verify the final response.

**3.** Does `StepVerifier.verify(Duration)` expiring prove the service emitted `TimeoutException`? No. It is only the verification deadline; to test a service timeout, the pipeline itself must implement and be tested for timeout behavior.

**4.** Why can `assertThat(repository.count()).isZero()` right after `403` create a false sense of security? Because an improperly triggered async task might write slightly later. Prove nothing was enqueued and check postconditions appropriately.

**5.** Does the JUnit thread's `SecurityContextHolder` automatically enter `CompletableFuture.supplyAsync()`? Not guaranteed. Use propagation via Spring Security's executor wrappers or pass identity explicitly.

**6.** Does `WebTestClient.responseTimeout(3 s)` guarantee the server cancels all work at the 3-second mark? No. It bounds how long the test client waits for a response; cancellation/rollback is a separate responsibility.

**7.** When should virtual time be used? When testing behavior driven by timers/delays/retries in Reactor, not to simulate real database or JWKS server I/O.

## 21. Pre-CI Checklist for Async Tests

- [ ] Tests express the exact **target condition**, not just a sleep interval.
- [ ] Every `Future`, latch, `StepVerifier`, Awaitility, and HTTP wait has a **finite timeout**.
- [ ] A **positive control** (valid request completing) exists alongside security negative cases.
- [ ] Tests use dedicated correlation/job IDs rather than querying "the latest" unanchored record.
- [ ] If Spring MVC uses async, `asyncStarted` and `asyncDispatch` are asserted in the right order.
- [ ] If WebFlux uses publishers, tests subscribe and assert terminal signals, not just assembly.
- [ ] `@WithMockUser` is never used to claim a JWT decoder or authorization server validated a real token.
- [ ] Principal/tenant/scope are asserted **inside** the async task or its observable output.
- [ ] `401/403` tests verify nothing was enqueued and no unauthorized DB/event writes occurred.
- [ ] Absence is observed over a **grounded window** when pipelines have latency; instantaneous snapshots are not treated as permanent proof.
- [ ] Timer logic is tested with virtual time where feasible; `Thread.sleep` is not used to wait for token expiration.
- [ ] Executors, listeners, futures, queues, and test data are cleaned up in `finally`/`@AfterEach`.
- [ ] Global timeout/scheduler/security-context settings are never mutated in ways that affect other tests.
- [ ] Failure messages identify the timed-out boundary, correlation ID, and last observed state.
- [ ] Test deadlines are separated from application timeouts/cancellation and documented in the contract.

## 22. References

- [Spring Framework — MockMvc asynchronous requests](https://docs.spring.io/spring-framework/reference/testing/mockmvc/hamcrest/async-requests.html)
- [Spring Framework — Asynchronous requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html)
- [Spring Security — Servlet integration with concurrency](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html)
- [Spring Security — Servlet integration with Spring MVC asynchronous processing](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html)
- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Project Reactor — Virtual Time](https://projectreactor.io/docs/core/release/reference/testing.html#_manipulating_time)
- [Awaitility — Usage documentation](https://github.com/awaitility/awaitility/wiki/Usage)
- [Mockito — VerificationWithTimeout](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/verification/VerificationWithTimeout.html)

**Conclusion:** A trustworthy asynchronous test must answer three questions: **what condition to wait for**, **how long to wait at most**, and **which system boundary that evidence belongs to**. `MockMvc` async dispatch, Awaitility, `Future`/latches, `StepVerifier`, and `WebTestClient` solve different waiting problems. In Spring Security testing, pair this with positive/negative authorization controls, proper security context propagation across async boundaries, and checks ensuring no unauthorized side effects occur even after the HTTP response finishes.
