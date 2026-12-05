# Waiting on Conditions Instead of Relying on Fixed Delays

When testing a Spring Shell application, a command might start a background job, send a message, update data asynchronously, or produce output after another component finishes. If a test calls Thread.sleep(1000) before asserting, its outcome depends on machine speed, CI load, and thread scheduling. Fast machines waste time waiting unnecessarily; slow machines may assert too early.

Instead of guessing how many milliseconds a task takes, wait until the expected condition actually becomes true within a clear time limit. In Spring Shell 3.4, the testing documentation uses Awaitility to wait for a shell session to display prompts or output. In Spring Shell 4.x, ShellTestClient returns results after a synchronous command finishes; if the command triggers background work, the test still needs to wait separately for the business state or asynchronous result.

## Learning Objectives

After this lesson, you will be able to:

- Explain why fixed sleeps make tests slow and flaky.
- Distinguish condition-based waiting, signal-based waiting, and time-based waiting.
- Use Awaitility to wait for a condition or assertion within a bounded timeout.
- Choose appropriate timeouts, poll intervals, and poll delays.
- Test interactive shell session output in Spring Shell 3.4.
- Use ShellTestClient, ShellScreen, and ShellInputProvider in Spring Shell 4.x.
- Distinguish synchronous command completion from background jobs launched by the command.
- Choose CountDownLatch or CompletableFuture when a direct completion signal exists.
- Avoid polling with side effects, non-thread-safe conditions, and overly broad exception ignoring.
- Produce helpful failure diagnostics when conditions fail to pass before timing out.

## 1. Why Does Thread.sleep() Make Tests Flaky?

A common test anti-pattern:

~~~java
@Test
void importsCustomer() throws Exception {
    importService.startImport("customers.csv");

    Thread.sleep(1_000);

    assertThat(customerRepository.count()).isEqualTo(100);
}
~~~

This test assumes the import always finishes within one second. On a fast machine, the test sits idle for the full second even if the data finished importing earlier. When CI is under heavy load or the database responds slowly, the import may exceed one second and the assertion fails even though the system works properly.

Increasing the sleep to five or ten seconds only slows down the suite; it never proves the work finished. A sleep only guarantees the test thread paused for a fixed duration. It does not synchronize with background threads, inspect system state, or ensure data was persisted.

| Waiting Strategy | Behavior | Limitations |
|---|---|---|
| Thread.sleep(1000) | Pauses the test thread for one second | Checks no state; either wastes time or asserts too early |
| Hand-rolled polling loop | Re-reads condition until true | Easy to forget timeouts, create busy loops, or emit poor failure messages |
| Awaitility | Polls a condition with configurable timeout and interval | Requires conditions safe for repeated calls and observable state |
| CountDownLatch / CompletableFuture | Waits on a specific completion signal | Requires a callback or future representing the exact unit of work |

The goal is synchronizing on what the test needs to verify. If you need to know the import persisted 100 records, wait until the repository count reaches 100. If the task fires a completion callback, wait on that callback. Never pick an arbitrary duration and hope the task is done.

## 2. What Is Condition-Based Waiting?

Condition-based waiting repeatedly evaluates a condition until it becomes true or a timeout expires. The test does not need to know the exact number of milliseconds the work takes.

Example:

~~~java
import static java.util.concurrent.TimeUnit.SECONDS;
import static org.awaitility.Awaitility.await;

@Test
void importsCustomer() {
    importService.startImport("customers.csv");

    await().atMost(5, SECONDS)
            .until(() -> customerRepository.count() == 100);
}
~~~

The test starts the import and checks the repository repeatedly. Once the count hits 100, Awaitility exits immediately. If the condition is not met within five seconds, the test fails with a timeout exception instead of hanging forever.

The condition should express the exact end state the test cares about. A condition such as "the thread started" or "the command returned" is insufficient when the goal is verifying that records were written or messages were processed.

## 3. Awaitility and Condition Expressions

Awaitility is a Java library for condition-based waiting in tests. Basic structure:

~~~java
await()
        .atMost(5, SECONDS)
        .until(() -> repository.count() == 100);
~~~

Building blocks:

- **await():** begins a wait specification.
- **atMost(...):** caps the total wait duration.
- **until(...):** boolean condition or supplier/matcher to satisfy.
- **pollInterval(...):** delay between consecutive checks.
- **pollDelay(...):** initial delay before the first check.
- **untilAsserted(...):** re-runs an assertion block until it passes or times out.

Awaitility 4.x defaults to a 10-second timeout and 100-millisecond poll interval/poll delay unless configured otherwise. In critical tests, declare explicit timeouts so readers understand task expectations and avoid relying on implicit defaults. [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage).

### 3.1. Waiting with a Predicate

When the condition is simple, use a lambda returning boolean:

~~~java
await().atMost(5, SECONDS)
        .until(() -> jobRepository.findStatus(jobId) == JobStatus.COMPLETED);
~~~

The condition returns true only once the job reaches completion. If statuses include multiple steps such as CREATED, RUNNING, COMPLETED, and FAILED, wait for the exact terminal status targeted by the test.

### 3.2. Waiting with an Assertion

When verifying multiple properties, use untilAsserted:

~~~java
await().atMost(5, SECONDS).untilAsserted(() -> {
    ImportJob job = jobRepository.findById(jobId).orElseThrow();
    assertThat(job.getStatus()).isEqualTo(JobStatus.COMPLETED);
    assertThat(job.getImportedCount()).isEqualTo(100);
});
~~~

Whenever an assertion fails, Awaitility keeps waiting and retrying until the timeout expires. This style reads much more clearly when inspecting objects or multiple related values.

### 3.3. Using Method References or Matchers

You can separate the supplier for reuse:

~~~java
await().atMost(5, SECONDS)
        .until(customerRepository::count, count -> count == 100);
~~~

If the project uses Hamcrest:

~~~java
await().atMost(5, SECONDS)
        .until(customerRepository::count, is(100L));
~~~

Choose the style that keeps conditions clear without duplicating logic across tests.

## 4. Choosing Timeouts and Poll Intervals

The timeout is the maximum duration a test is willing to wait. The poll interval is the pause between evaluations. The poll delay is the wait before the first evaluation.

Example:

~~~java
await()
        .pollDelay(Duration.ofMillis(50))
        .pollInterval(Duration.ofMillis(100))
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(jobRepository.isCompleted(jobId)).isTrue());
~~~

Select values based on system characteristics:

- In-JVM tasks can usually use short timeouts.
- Tasks crossing message brokers, databases, or external processes must account for dependency latency.
- Overly tiny poll intervals can generate excessive queries and extra load.
- Overly large poll intervals delay test completion after the condition is met.
- Overly short timeouts cause spurious CI failures under load; overly long timeouts delay feedback on real bugs.

Never mask a stalled system behind an enormous timeout. If a task expected to finish in a couple of seconds routinely hits timeouts, investigate deadlocks, slow dependencies, or background processing bugs.

### 4.1. Naming the Wait Operation

When a test waits on multiple conditions, assign an alias so timeout errors are clear:

~~~java
await()
        .alias("customer import completion")
        .atMost(Duration.ofSeconds(8))
        .untilAsserted(() ->
                assertThat(importRepository.countByJob(jobId)).isEqualTo(100));
~~~

Aliases pinpoint which wait timed out when a test contains several await blocks.

### 4.2. Polling Must Observe, Never Mutate

The lambda inside until or untilAsserted may execute many times. Never place actions intended to run once inside the polling lambda:

~~~java
// Wrong: each polling attempt sends another request.
await().atMost(5, SECONDS).until(() -> {
    paymentService.charge(orderId);
    return paymentRepository.isPaid(orderId);
});
~~~

Trigger the action once beforehand, then observe state only:

~~~java
paymentService.charge(orderId);

await().atMost(5, SECONDS)
        .until(() -> paymentRepository.isPaid(orderId));
~~~

Polling conditions should be lightweight, idempotent on repeated calls, and free of state mutations.

## 5. Testing Interactive Shell Sessions in Spring Shell 3.4

Spring Shell 3.4 provides a test client supporting interactive sessions. Tests can boot the shell, send key sequences, and inspect the screen after the shell handles input. Because the session runs its own loop, output can arrive after the test writes input—making this a prime case for condition-based waiting.

Example based on Spring Shell 3.4.1 documentation:

~~~java
@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class InteractiveShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void displaysHelpAfterCommand() {
        InteractiveShellSession session = client.interactive().run();

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("shell"));

        session.write(
                session.writeSequence()
                        .text("help")
                        .carriageReturn()
                        .build());

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("AVAILABLE COMMANDS"));
    }
}
~~~

The test waits for the shell screen to display the prompt before sending the command. After sending help, the test waits for output to appear on screen. It never assumes the shell finishes processing within a fixed sleep window.

@DirtiesContext is used in this example to rebuild the context after each test method, preventing interactive session state from previous tests from affecting subsequent tests. You can pick another context management strategy if your test suite cleanly closes sessions and isolates state.

The Spring Shell 3.4.1 documentation itself uses Awaitility to wait on interactive and non-interactive session output. See [Spring Shell 3.4.1 — Testing Basics](https://docs.spring.io/spring-shell/reference/testing/basics.html).

## 6. Testing Non-Interactive Commands in Spring Shell 3.4

Non-interactive tests can also return a session whose screen updates after the runner executes the command. Example from 3.4.1 documentation:

~~~java
@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class NonInteractiveShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void executesHelp() {
        NonInteractiveShellSession session = client
                .nonInterative("help")
                .run();

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("AVAILABLE COMMANDS"));
    }
}
~~~

The method name nonInterative is written that way in the 3.4.1 API example. When using it, check the exact minor version and IDE autocomplete for your installed dependency.

Waiting for output makes sense when interacting with an asynchronous session. When an execution API already returns a complete result synchronously, assert directly instead of adding an unnecessary wait.

## 7. Spring Shell 4.x: Distinguishing Command Completion from Background Task Completion

Spring Shell 4.0.3 provides @ShellTest, ShellTestClient, ShellScreen, ShellAssertions, and ShellInputProvider. For synchronous commands, ShellTestClient.sendCommand(...) executes the command and returns ShellScreen once the command finishes:

~~~java
@ShellTest
@ContextConfiguration(classes = ExampleShellApplication.class)
class CustomerCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void listsCustomers() throws Exception {
        ShellScreen screen = client.sendCommand("customer list");

        ShellAssertions.assertThat(screen)
                .containsText("Customer list");
    }
}
~~~

In this case, the command returns its result synchronously, so screen assertions can run immediately after sendCommand.

A different scenario arises when a command merely submits a request and returns right away:

~~~java
@Command(command = "report refresh")
public String refreshReport(@Option String reportId) {
    reportService.startRefresh(reportId);
    return "Refresh started: " + reportId;
}
~~~

sendCommand only proves the command executed and printed "Refresh started". It does not mean the background refresh job has finished. The test must still wait on report status in the repository or an equivalent business condition:

~~~java
@ShellTest
class ReportCommandTests {

    @Autowired
    ShellTestClient client;

    @Autowired
    ReportRepository reports;

    @Test
    void refreshesReportAsynchronously() throws Exception {
        ShellScreen screen = client.sendCommand("report refresh --report-id R-100");

        ShellAssertions.assertThat(screen)
                .containsText("Refresh started: R-100");

        await().atMost(10, SECONDS).untilAsserted(() ->
                assertThat(reports.findStatus("R-100"))
                        .isEqualTo(ReportStatus.READY));
    }
}
~~~

The final condition checks the background work's outcome rather than just the command's immediate output. That distinction is crucial whenever commands enqueue jobs, publish messages, or hand work off to an executor.

Spring Shell 4.0.3 documentation: [Testing](https://docs.spring.io/spring-shell/reference/testing.html), [ShellTestClient API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html).

## 8. Simulating Input with ShellInputProvider

A command may prompt the user for additional data after starting. Spring Shell 4.0.3 provides ShellInputProvider to supply inputs and passwords in tests.

Example command reading input:

~~~java
@Bean
Command ask() {
    return new AbstractCommand("ask", "Ask for user input") {
        @Override
        public ExitStatus doExecute(CommandContext context) throws Exception {
            String message = context.inputReader().readInput();
            context.outputWriter().println("You said: " + message);
            return ExitStatus.OK;
        }
    };
}
~~~

Test supplying input:

~~~java
@Test
void readsInput() throws Exception {
    ShellInputProvider input = ShellInputProvider
            .providerFor("ask")
            .withInput("hello")
            .build();

    ShellScreen screen = client.sendCommand(input);

    ShellAssertions.assertThat(screen).containsText("You said: hello");
}
~~~

ShellInputProvider lets tests replay interactive input without reading from a physical keyboard. If a command reads multiple values or passwords, append values in the order requested by the command. Never put real passwords into test fixtures or logs.

If the command launches a background job after receiving input, supplying the input and receiving ShellScreen still do not prove the background job completed. Continue waiting on the downstream business condition after sendCommand returns.

Documentation: [ShellInputProvider API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.html) and [ShellInputProvider.Builder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.Builder.html).

## 9. When to Use Awaitility vs Completion Signals?

Polling is not the only option. When a test controls an asynchronous API that exposes a completion signal, waiting on the signal is clearer and generates fewer queries.

| Scenario | Suitable Waiting Approach |
|---|---|
| Waiting for repository update after a message | Awaitility checking repository state |
| Waiting for output on an interactive screen | Awaitility checking ShellScreen |
| Operation returns a CompletableFuture | future.get(timeout) or assert future completion |
| Worker signals completion via callback | CountDownLatch or CompletableFuture |
| Waiting for an external service state change | Poll health/status endpoint with bounded timeout and interval |
| Minimum elapsed duration is the behavior under test | Use a fake clock/scheduler if possible; otherwise verify duration with bounded timeouts |

### 9.1. CompletableFuture

If a service returns a future, the test can wait directly on that future:

~~~java
CompletableFuture<ImportResult> result =
        importService.startImport("customers.csv");

ImportResult completed = result.get(5, SECONDS);

assertThat(completed.importedCount()).isEqualTo(100);
~~~

get(timeout, unit) bounds the wait and throws TimeoutException if the future fails to complete. If the future completes exceptionally, the test receives an ExecutionException and can inspect the cause.

### 9.2. CountDownLatch

If an API signals completion via callback:

~~~java
CountDownLatch completed = new CountDownLatch(1);

importService.startImport("customers.csv", result -> completed.countDown());

assertThat(completed.await(5, SECONDS)).isTrue();
~~~

A latch lets the test wait for a concrete event. If you also need to inspect the callback payload, store it in a thread-safe structure or complete a future carrying the result.

Never create a latch solely to wait out a fixed duration. A latch should only count down when the real event occurs.

## 10. Waiting for Stable State, Not Just a Single Transient Match

Some conditions can hold true momentarily before changing again. For example, a worker transitions to READY before a cleanup step immediately moves it to STOPPING. If a test requires a state to remain stable, matching it once is insufficient.

Awaitility 4.x provides during(...) to confirm a condition stays true for a duration inside the overall timeout:

~~~java
await()
        .during(Duration.ofMillis(500))
        .atMost(Duration.ofSeconds(3))
        .untilAsserted(() ->
                assertThat(service.health()).isEqualTo(Health.UP));
~~~

Use this when the contract genuinely requires stability over a window. Do not add during to every test, as it lengthens test runs and can mask flawed test designs.

If a state is merely a transient milestone, persist a queryable terminal state or event instead of trying to catch a fleeting value via polling.

## 11. Handling Not-Yet-Ready States and Transient Exceptions

Some systems throw exceptions during startup or before a record is created. Awaitility can ignore a clearly identified exception while evaluating the condition:

~~~java
await()
        .ignoreException(TransientDataNotReadyException.class)
        .atMost(5, SECONDS)
        .until(() -> repository.loadStatus(jobId) == JobStatus.COMPLETED);
~~~

Only ignore exceptions that tests recognize as recoverable transient states. Never call ignoreExceptions() for all exceptions if doing so could hide programming bugs, permanent connection errors, or corrupted data.

When a not-ready state is modeled via Optional, null, or a PENDING status, assert on that state directly instead of relying on exceptions as control signals:

~~~java
await().atMost(5, SECONDS).untilAsserted(() -> {
    Optional<Job> job = jobRepository.findById(jobId);
    assertThat(job).isPresent();
    assertThat(job.orElseThrow().getStatus()).isEqualTo(JobStatus.COMPLETED);
});
~~~

## 12. Timeouts Should Fail with Useful Diagnostics

A timeout should say more than "the test waited too long." The condition should make clear to readers what failed to happen.

Best practices:

- Assign a descriptive alias to the await block.
- Use assertions describing the expected state.
- Include job IDs, command names, or resource IDs in messages where helpful.
- Preserve worker or message consumer logs for diagnosis.
- Distinguish waiting timeouts from actual task exceptions.

Example:

~~~java
await()
        .alias("report R-100 becomes READY")
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(reportRepository.findStatus("R-100"))
                        .as("status of report R-100")
                        .isEqualTo(ReportStatus.READY));
~~~

On timeout, inspect the current state and worker logs to see whether the job was never picked up, is still running, is retrying, or failed. Never raise timeouts blindly when the condition can never be satisfied.

## 13. Polling Conditions Must Be Thread-Safe

Awaitility evaluates conditions on a library-managed thread according to its configuration. It does not automatically guarantee memory visibility or synchronization for variables being read. Awaitility's documentation emphasizes that thread synchronization remains the responsibility of the application and test.

When a background thread updates shared state, use:

- AtomicInteger, AtomicBoolean, or matching atomic types.
- ConcurrentHashMap or thread-safe collections.
- volatile for simple state flags where appropriate.
- Futures, latches, or synchronization primitives designed for that flow.
- Repositories or status APIs with proper consistency guarantees.

Never let multiple threads read and write a plain ArrayList or unsynchronized field and expect Awaitility to make it thread-safe.

Polling conditions must also avoid mutating data. Reading state should be repeatable without introducing new race conditions.

## 14. Do Not Use Polling for Every Time-Based Problem

Some tests verify explicit time-based rules, such as:

- An action must not run before an unlock timestamp.
- Debouncing must wait for a quiet period after the last input.
- Retries are permitted only after a backoff interval.
- Cache entries expire after a TTL.

Whenever possible, inject Clock, Scheduler, or TimeSource so tests can advance simulated time without waiting in real time:

~~~java
class TokenService {
    private final Clock clock;

    TokenService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Tests can use a fixed or controllable Clock to test just before and after expiration. This is faster and far more deterministic than sleeping until a TTL elapses.

When the goal is confirming an asynchronous task eventually finishes, wait on the final state. When the goal is proving elapsed time or timer triggers, control the clock/scheduler or write targeted timing tests.

## 15. Common Pitfalls

### Calling Thread.sleep() Before Every Assertion

Replace sleeps with bounded condition waits. If a command runs synchronously and returns its full result, assert directly; if background work continues, wait on the background state.

### Waiting Only on Command Output While Ignoring Background Work

A "Job started" message only proves the command launched the job. Wait for the COMPLETED status or business outcome rather than stopping at the launch message.

### Overly Short Timeouts

Tests can flake randomly in CI. Choose timeouts based on realistic dependency latency and observed execution times.

### Overly Long Timeouts

Genuine failures take too long to surface. Set timeouts matching the test contract and attach clear diagnostics.

### Overly Small Poll Intervals

Tests can hammer the database or service with queries. Choose an interval balanced to detect state changes without saturating the system.

### Polling Conditions Performing Mutations

The lambda runs repeatedly and can trigger duplicate side effects. Move mutating actions outside await; keep the lambda read-only.

### Ignoring Every Exception

Real failures get masked as not-yet-ready states. Only ignore explicitly identified transient exceptions.

### Reading Non-Thread-Safe Fields

Tests can miss background thread updates or hit data races. Use atomics, concurrent collections, volatile fields, or proper synchronization.

### Using Awaitility for Accurate Performance Benchmarks

Polling is not a precision latency benchmark tool. Use proper benchmarking tools for performance; Awaitility is for verifying eventual conditions.

### Waiting on Fleeting Transient Conditions

Polling can miss a state that only exists between two poll checks. Wait on terminal states, durable events, or use a latch/future when capturing exact signals.

## 16. Checklist for Asynchronous Tests

- [ ] Distinguished whether the test needs to wait for command completion or background task completion.
- [ ] Selected an observable condition representing the true expected outcome.
- [ ] Applied a bounded timeout.
- [ ] Tuned the poll interval to match dependency load.
- [ ] Ensured polling conditions are read-only with zero side effects.
- [ ] Verified proper synchronization and visibility for cross-thread shared state.
- [ ] Ignored only explicitly identified transient exceptions.
- [ ] Included job or resource IDs in assertions or wait aliases.
- [ ] For Spring Shell 3.4 interactive sessions, waited for screen output before subsequent input.
- [ ] For Spring Shell 4.x, separated sendCommand completion from background work completion.
- [ ] Simulated supplementary input using an appropriate test input provider.
- [ ] Used latches or futures when direct completion signals exist.
- [ ] Considered fake clocks or schedulers for time-dependent logic.
- [ ] Avoided using Awaitility as a benchmarking tool.

## 17. Self-Check

**Question 1.** Why does Thread.sleep(1000) fail to prove a background task completed?

**Suggested answer:** It only pauses the test thread for one second. Processing speed varies, and the test never inspects the task's actual state.

**Question 2.** When should you use untilAsserted instead of until?

**Suggested answer:** When you need to evaluate one or more assertions until all pass, such as checking both job status and persisted record count.

**Question 3.** In Spring Shell 4.x, does sendCommand returning a screen mean a background job finished?

**Suggested answer:** No. It confirms the command executed and returned a screen; if the command merely launched a job, the test must wait separately for the job's business state.

**Question 4.** Why should a lambda inside until avoid mutating state?

**Suggested answer:** Awaitility can invoke the lambda repeatedly; mutations would execute multiple times and corrupt test results.

**Question 5.** When an API returns a CompletableFuture, what should you wait on?

**Suggested answer:** Wait on the future using get with a bounded timeout or assert on future completion, then verify the result.

**Question 6.** Does Awaitility automatically guarantee thread safety for polled variables?

**Suggested answer:** No. Both the application and tests must use atomics, volatile fields, concurrent collections, or proper synchronization primitives.

**Question 7.** When testing TTL expiration, what approach is often better than real waiting?

**Suggested answer:** Inject a Clock or Scheduler so tests control time directly and verify behavior before and after expiration.

## Conclusion

Tests should wait on the exact condition they verify rather than guessing a "long enough" sleep duration. Awaitility helps wait for states, assertions, or outputs within a bounded timeout. Spring Shell 3.4 uses this approach for interactive sessions and asynchronous output; Spring Shell 4.x provides ShellTestClient to run commands and return ShellScreen, while background jobs triggered by commands still require dedicated state checks.

When callbacks or futures are available, wait directly on the completion signal. When observing external state, use bounded polling with sensible intervals and read-only conditions. Ensure thread safety, avoid overly broad exception ignoring, and emit clear diagnostics on timeout. Doing so keeps tests fast on local machines, reliable in CI, and ensures failures occur only when expected conditions truly fail.

## References

- [Spring Shell 3.4.1 — Testing Basics](https://docs.spring.io/spring-shell/reference/testing/basics.html)
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell 4.0.3 — ShellTestClient API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 4.0.3 — ShellInputProvider API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.html)
- [Awaitility 4.x — Usage and polling](https://github.com/awaitility/awaitility/wiki/Usage)
