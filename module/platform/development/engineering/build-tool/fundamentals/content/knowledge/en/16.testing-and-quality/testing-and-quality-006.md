# Unstable Tests and Their Impact on Build Reliability

A reliable build needs to tell the development team whether source code changes meet the verified requirements. If the same commit, same test suite, and same execution conditions produce passes sometimes and failures other times, the build outcome becomes hard to trust. This phenomenon is commonly called a **flaky test** — an unstable test.

Flaky tests can cause a pipeline to report errors even when source code has not changed, wasting team time investigating false failures. If the system automatically reruns tests and keeps only the final result, it can mask real bugs or condition the team to ignore warnings. Both scenarios diminish the build's value as a quality signal.

This lesson explains how to identify flaky tests, common sources of instability, their impact on builds and CI, how to design deterministic tests, how to investigate them, and how to use retries or controlled quarantine in Gradle, Maven, and pipelines.

## 1. What Is a Flaky Test?

A **flaky test** is a test that can produce different outcomes across runs even though the source code and input conditions are supposedly unchanged. The test can pass at one time and fail at another without any corresponding change in the product.

For example, a test verifying an order processing service:

```java
@Test
void shouldCreateOrder() {
    Order order = orderService.create(customerId);

    assertNotNull(order);
    assertEquals("CREATED", order.status());
}
```

If this test fails only when another test runs before it and leaves data behind in a shared database, its outcome depends on execution order. When run alone, it may always pass; when run in the full suite, it may fail inconsistently.

Flaky tests commonly appear in several ways:

- Same test and commit pass on a developer's machine yet fail in CI.
- The test passes when run alone yet fails when run with the full suite.
- The test fails on the first run and passes on a rerun with no changes.
- The test fails only at certain times of day, days of the week, or under heavy machine load.
- The test fails only under parallel execution or when test ordering changes.

Not every one-off failure is a flaky test. A failure caused by an external service outage, a runner running out of disk space, or an unreachable dependency repository is an environment/infrastructure failure. However, if a test depends on conditions outside its control and therefore yields erratic results, the issue still needs to be addressed in test design or pipeline operations.

## 2. Why Do Flaky Tests Reduce Build Reliability?

Builds and tests are commonly used as gates before merging or releasing. When a test behaves erratically, the pipeline's green/red status no longer clearly reflects commit quality.

```mermaid
flowchart TD
    C["One unchanged commit"] --> R1["CI run 1"]
    C --> R2["CI run 2"]
    C --> R3["CI run 3"]
    R1 --> P["Test passes"]
    R2 --> F["Flaky test fails"]
    R3 --> P2["Test passes"]
    P --> S["Inconsistent build results"]
    F --> S
    P2 --> S
    S --> D["Slower reviews, frequent reruns, lower trust in CI"]
```

### 2.1. False Negatives: Red Builds Even Though Changes Caused No Errors

A flaky test can fail the pipeline when a commit introduces no real regression. The team has to open logs, rerun the job, inspect runners, and verify whether there is a product bug.

If this repeats, review and merge times increase. Developers may end up rerunning multiple times to obtain a green status while the root cause remains untouched.

### 2.2. False Positives: Retries Mask Real Bugs

If a pipeline automatically reruns failed tests and reports success when a later attempt passes, a real yet intermittent bug can slip through. For instance, a race condition that occurs only when two requests overlap in time. The rerun does not reproduce the timing, so the pipeline goes green, yet users can still hit the bug in production.

Retries reduce some failures caused by random noise, yet they do not prove the test is stable or the product is correct. Retry outcomes must be recorded as a distinct signal.

### 2.3. Time and Resource Costs

Flaky tests lengthen pipelines because the team must rerun jobs, enable verbose logging, reproduce environments, and analyze multiple runs. Automatic retries also raise average CI duration.

A slow, unstable test can also tie up runners, queuing other jobs behind it. In large suites, a handful of flaky tests can significantly affect team-wide throughput.

### 2.4. Erosion of Trust in the Test Suite

When developers routinely see false test failures, they tend to treat warnings as noise and ignore red builds. This is dangerous because a real regression can be misattributed to flakiness. The test suite still runs, yet it no longer effectively protects quality.

## 3. Probability and Cumulative Impact

A flaky test with a small false-failure probability can still generate many red builds when a pipeline runs frequently.

Suppose a test has a 2% probability of false failure per run, and temporarily assume runs are independent. The probability of no false failure in a single run is 98%. Across 100 runs, the probability that the test never causes a false failure is:

\[
0.98^{100} \approx 0.1326
\]

Therefore, the probability of at least one false failure across 100 runs is:

\[
1 - 0.98^{100} \approx 86.7\%
\]

This is an illustrative probability example, not a forecast for every system. Actual runs can be correlated: a load-induced failure may affect multiple consecutive jobs; a timezone-related failure may repeat on the same runner.

The key takeaway is that even a small per-test flaky rate creates substantial pipeline cost when tests run hundreds or thousands of times.

## 4. Common Sources of Instability

Flakiness usually stems from a test depending on an uncontrolled factor or assuming ordering/timing that the system does not guarantee.

### 4.1. Depending on Wall-Clock Time

Tests using current time can fail near second, minute, day, or timezone boundaries.

Unstable example:

```java
@Test
void shouldExpireTokenAfterOneMinute() {
    Token token = tokenService.issue();

    assertTrue(token.expiresAt().isAfter(Instant.now().plusSeconds(59)));
}
```

This test depends on execution timing and how `expiresAt` is computed. Under a slow runner or varying scheduling, the assertion can fail.

A better design is injecting a `Clock`:

```java
class TokenService {
    private final Clock clock;

    TokenService(Clock clock) {
        this.clock = clock;
    }

    Token issue() {
        Instant now = Instant.now(clock);
        return new Token(now, now.plusSeconds(60));
    }
}
```

Test using a fixed clock:

```java
@Test
void shouldExpireTokenAfterOneMinute() {
    Instant fixedTime = Instant.parse("2026-01-01T10:00:00Z");
    Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);
    TokenService service = new TokenService(clock);

    Token token = service.issue();

    assertEquals(fixedTime.plusSeconds(60), token.expiresAt());
}
```

A fixed clock gives the test deterministic time inputs. For tests checking elapsed time, a fake clock that advances on demand can be used.

### 4.2. Using Uncontrolled Random Data

Tests generating random data can hit rare edge cases or generate values colliding with leftover state from a previous run.

```java
@Test
void shouldGenerateUniqueReference() {
    String reference = randomReference();
    assertFalse(repository.existsByReference(reference));
}
```

If a test uses a different random seed on every run, failures are hard to reproduce. When randomness is needed to explore many cases, fix the seed or log the seed so the failing case can be replayed.

```java
long seed = 123456L;
Random random = new Random(seed);
```

With property-based testing, frameworks typically support saving seeds and shrinking input data to reproduce failures. Do not eliminate random data altogether when the goal is broad input exploration; ensure failures can be replayed with a specific seed.

### 4.3. Depending on Test Order

Tests should be independent and able to run in any order. If test A creates data that test B implicitly uses, the suite may pass under favorable ordering and fail when ordering changes.

Common causes:

- Sharing a database schema or table without clearing data.
- Mutating static mutable state or singletons during tests.
- Changing system properties or environment settings without restoring them.
- Sharing temporary files, ports, or resource names.
- One test relying on another test having initialized a cache or service.

Have each test create the data it needs, use unique IDs, clean up state afterward, and avoid sharing mutable state unless necessary.

### 4.4. Parallel Execution and Race Conditions

Tests can pass sequentially yet fail in parallel due to contention over shared resources.

Examples:

- Two tests writing to the same `output.json` file.
- Two tests binding the same fixed port `8080`.
- Two tests deleting the same database record.
- One test altering global configuration while another reads it.
- Tests sharing a mock server or container without lifecycle synchronization.

A sustainable fix is isolating resources, allocating dynamic ports, using separate temporary directories, creating per-test data, and managing service lifecycles cleanly. Turning off parallelism helps identify race conditions, though it is not necessarily the long-term fix if tests must run in parallel in CI.

### 4.5. Fixed Sleeps and Time-Based Waits

A pattern prone to flakiness is:

```java
Thread.sleep(1000);
assertTrue(job.isFinished());
```

One second may suffice on a fast machine yet fall short on heavily loaded CI. Increasing it to 10 seconds only slows tests down and still offers no completion guarantee.

Instead, wait for a specific condition with a bounded timeout:

```java
await()
    .atMost(Duration.ofSeconds(5))
    .until(job::isFinished);
```

This example uses Awaitility for illustration. You can use any library or waiting mechanism suited to your system. Avoid unbounded busy-waiting; timeouts should produce clear messages stating which condition was not met.

### 4.6. Network and External Services

Tests calling public APIs, cloud services, email servers, or payment systems directly depend on network connectivity, quotas, rate limits, latency, and third-party availability.

A unit test should not require the Internet to verify internal logic. Mock or fake at external boundaries. For integration tests that must verify real communication, use a managed test environment, isolated data, sensible timeouts, and request/response observability.

If a test depends on an uncontrollable external service, classify it as an integration/contract test and give it an appropriate schedule or execution condition rather than letting it destabilize every local build.

### 4.7. Shared Data and Incomplete Cleanup

Tests may create records, files, or queue messages without deleting them afterward. Subsequent runs see stale state and yield different results.

Use fixtures with clear lifecycles:

- Create data before the test suite or before each test case.
- Use isolated namespaces/test IDs.
- Clean up data after tests even when assertions fail.
- Use transaction rollbacks when appropriate for the test type.
- Avoid depending on sample data that another test might modify.

Cleanup must be safe under parallel execution. Never wipe an entire shared database while other tests are still running.

### 4.8. Environment Differences

Tests may depend on:

- Machine default timezone, locale, or charset.
- JDK version, operating system, or CPU architecture.
- File paths and case sensitivity.
- Environment variables and system properties.
- File permissions, disk space, or memory.
- Docker, database, browser, or native library configuration.

Declare toolchains, required locale/timezone settings, and test environments explicitly. Do not assume developer laptops and CI runners share the same defaults.

### 4.9. Weak Assertions or Unwarranted Ordering Assumptions

Tests may check a collection whose order is not guaranteed yet assert against an ordered list. Or a test may assert that processing time stays below a tight threshold on every type of machine.

Identify the API's actual contract. If ordering is not guaranteed, compare as sets or normalize data before asserting. For performance checks, use benchmarks or thresholds tailored to controlled environments rather than ordinary unit tests.

## 5. Distinguishing Flaky Tests from Other Build Failures

Do not label every failure that is not immediately reproducible as flaky. Classify the error to route it to the right owner.

| Symptom | Indicators | Investigation Direction |
|---|---|---|
| Flaky test | Same commit/test sometimes passes, sometimes fails; outcome depends on timing, order, concurrency, or state. | Controlled reruns, find non-determinism, and isolate the test. |
| Real regression | A change causes a test to fail consistently or reproducibly under specific conditions. | Inspect diff, assertions, stack trace, and product behavior. |
| CI infrastructure failure | Multiple tests/jobs fail together due to runner, network, disk, service, or container issues. | Inspect runners, agents, network, resources, and shared services. |
| Environment configuration error | A specific group of runners or OS/JDK consistently fails. | Compare toolchains, env vars, locale, timezone, trust stores, and permissions. |
| Test data error | Failures depend on leftover data, shared data, or execution order. | Inspect fixtures, database, cleanup, and namespaces. |
| Test timeout | Execution exceeds time limit, often under high load or waiting on a condition that never completes. | Check slowness causes, synchronization, timeouts, and resource contention. |

A test that fails only on Linux while passing on Windows may be an OS compatibility bug rather than flaky in the narrow sense. Still, if the build supports both operating systems, it remains an issue to address in the test matrix.

## 6. Impact on Build Reliability and Delivery

Build reliability is not just the build success rate. It is also how faithfully pass/fail outcomes reflect commit quality.

### 6.1. Increased Feedback Latency

A red pipeline caused by a flaky test forces developers to wait for reruns before knowing whether their commit has issues. If a pull request requires several reruns, time from change creation to merge grows.

### 6.2. Distorted Merge Decisions

If a team allows merging after a passing rerun without investigation, a test can mask a regression. Conversely, if every failure blocks merging with no handling process, a single flaky test can stall good changes from integrating.

### 6.3. Degraded Alert Quality

When false alarms occur frequently, recipients may ignore or deprioritize real alerts. This is alert fatigue.

### 6.4. Harder Regression Root-Cause Analysis

If tests fail randomly on a regular basis, a new regression blends into an already noisy failure history. The team struggles to pinpoint when the bug appeared and which commit introduced it.

### 6.5. Reduced Reproducible Releases

A trustworthy build is an input to the release process. If the same source revision yields inconsistent test states, the team struggles to prove the artifact was verified by a stable process.

## 7. Designing Deterministic Tests

The goal is making test outcomes depend on controlled inputs rather than external random state.

### 7.1. Use Independent Tests

Each test should set up the data and state it needs. No test should rely on another test running first.

```java
@BeforeEach
void setUp() {
    repository.deleteAll();
    customer = repository.save(new Customer("test-customer"));
}
```

This is a simple repository test example. In shared systems, use transactions, isolated schemas, or namespaced data so cleanup does not affect other tests.

### 7.2. Control Time and Randomness

Inject `Clock` instead of calling `Instant.now()` across the codebase. Fix random seeds when specific cases need to be reproducible. Log seeds, inputs, and test configurations when a test fails.

### 7.3. Wait on Conditions, Not Fixed Sleeps

Use polling or callbacks with bounded timeouts. On timeout, failure messages should state the awaited condition, elapsed wait time, and last observed state.

### 7.4. Isolate Resources

Each test should have its own files, ports, database records, queues, and containers, or use safe synchronization mechanisms. Use framework-provided temporary directories instead of a hardcoded filename in the working directory.

### 7.5. Mock at the Right Boundaries

Unit tests should focus on logic and replace external services with fakes/mocks. Integration tests should verify real components in a controllable environment. Avoid turning every test into an integration test dependent on networks or live services.

### 7.6. Do Not Rely on Collection or Thread Ordering

If an API does not guarantee ordering, tests should not expect that order. If a test verifies concurrent processing, use synchronization primitives and explicit completion conditions rather than timing luck.

### 7.7. Make Environment Settings Explicit

Specify the JDK/toolchain, timezone, locale, charset, and required environment variables. Use build wrappers to keep build tool versions consistent. In CI, log runtime and OS versions for comparison when failures occur.

## 8. Process for Investigating a Flaky Test

When a test fails inconsistently, preserve evidence before rerunning it too many times.

### Step 1: Record the Exact Failure

Save:

- Commit SHA and branch.
- Full test name, module, and task.
- JDK, Gradle/Maven version, OS, and runner.
- Timestamp, timezone, and locale if relevant.
- Random seed, test data, or fixture ID.
- Stack trace, test logs, and XML/HTML reports.
- Whether it ran alone or in a suite, and whether parallelism was enabled.

Do not save only the `BUILD FAILED` line. Capture the stack trace and logs of the failing test.

### Step 2: Rerun the Test in Isolation

Running the test alone helps determine whether the failure involves interaction with other tests.

With Gradle:

```bash
./gradlew test --tests "com.example.OrderServiceTest.shouldCreateOrder"
```

With Maven Surefire, use the `-Dtest` property:

```bash
./mvnw -Dtest=OrderServiceTest#shouldCreateOrder test
```

Class and method names must match the actual test. If the test fails only within the full suite, focus on shared state, ordering, concurrency, and cleanup.

### Step 3: Repeat the Same Test Under Similar Conditions

Run it several times with the same commit, seed, and environment. If the test alternates between pass and fail, you have evidence of instability. Avoid changing multiple factors simultaneously, as that makes isolating the cause difficult.

You can repeat tests with a shell script or bounded CI reruns. Save all results, not just the final passing run.

### Step 4: Vary One Factor at a Time to Narrow Down

Try potentially relevant conditions:

- Run tests sequentially instead of in parallel.
- Run the test alone, then in the full suite.
- Reuse the same seed, then vary the seed.
- Use a fixed clock.
- Use a fresh database/schema.
- Run on a different runner or the same runner type under low load.
- Disable or enable an external service in the test environment.

Each change tests one hypothesis. For example, if disabling parallelism stabilizes the test, look for shared resources or race conditions instead of concluding that the test suite must always run sequentially.

### Step 5: Fix the Root Cause

Fix the test or production code so the outcome is deterministic. Provision necessary data and conditions, manage resource lifecycles, control time and randomness, or fix synchronization.

### Step 6: Verify Across Contexts

After fixing, run the test alone, run the full suite, run with parallelism if CI uses parallelism, and rerun on CI or an equivalent environment. A single pass is not enough to prove the test is stable.

## 9. Retries: When Useful and When Dangerous?

A retry reruns a test or job after a failure. Retries can help with transient infrastructure failures or when gathering extra evidence on a flaky test. However, retries do not eliminate the root cause.

### 9.1. Why Retries Can Mask Bugs

Suppose a test has a transient failure probability `p` per run. If runs are independent and only one pass is needed within at most two runs, the probability of still failing at the end is `p²`.

For example, if `p = 0.05`, the final failure probability under the independence model drops from 5% to 0.25%. Yet this only describes the probability of turning red, not that the test has become stable. Failures that pass upon retry remain critical data to track.

In reality, failures are often not independent. If the cause is corrupt test data, a disconnected service, or a race condition, retries may keep failing or pass depending on timing. Therefore, do not use a simple probability model to justify unlimited retries.

### 9.2. When Should Retries Be Used?

Retries can be appropriate for:

- Specific, bounded, identified transient infrastructure failures.
- Integration tests depending on external services with clear retry policies.
- Investigation phases to gather more evidence of flakiness.

Retries should not be used to:

- Automatically turn every failing test green.
- Replace fixing race conditions or shared state.
- Bypass meaningful assertion failures.
- Mask regressions that appear only under certain timing or load.
- Rerun indefinitely or fail to record the initial failure.

### 9.3. Recording Retry Outcomes

If a test fails on the first attempt yet passes on retry, the pipeline should record that status as flaky/retried or at least save the initial failure. A report showing only the final green state erases information needed to prioritize fixing the test.

A sensible policy might be:

1. The first failure is saved along with logs and reports.
2. Rerun at most a small, predefined number of times.
3. If the retry passes, the pipeline may continue per policy while emitting an alert or flaky metric.
4. If the retry still fails, the job fails.
5. Tests exceeding a retry threshold are assigned an owner and a resolution deadline.

For release builds or high-risk checks, the team may refuse to accept tests that only pass after retries. Policy should reflect the level of confidence required for the artifact.

## 10. Retries in Gradle

The Gradle `Test` task provides settings for worker counts, forks, and logging. Gradle core does not provide a general flaky-test retry policy out of the box like dedicated plugins do. A common approach is using a dedicated retry plugin, such as the Gradle Test Retry plugin, at an organization-approved version.

Illustrative configuration with a retry plugin:

```groovy
plugins {
    id 'java'
    id 'org.gradle.test-retry' version '<approved-version>'
}

tasks.withType(Test).configureEach {
    retry {
        maxRetries = 1
        failOnPassedAfterRetry = true
    }
}
```

`<approved-version>` is a placeholder; choose a tested plugin version and pin it in the build. `failOnPassedAfterRetry = true` expresses a strict policy: a test passing after retry still fails the task to surface flakiness clearly. If the team allows the pipeline to continue, record retry states and track metrics instead of ignoring them.

APIs and property names can change across plugin versions. Check the documentation for the exact version before applying.

### 10.1. Configuring the `Test` Task for Diagnostics

Example enabling more detailed test logs:

```groovy
tasks.withType(Test).configureEach {
    testLogging {
        events 'failed', 'skipped'
        exceptionFormat 'full'
        showStandardStreams = true
    }
}
```

Only enable standard streams when needed, because output can be large or contain sensitive data. Before saving or sharing logs, scrub tokens, passwords, and personal data.

### 10.2. Limiting Parallelism During Investigation

The Gradle `Test` task can run tests across multiple forks:

```groovy
tasks.withType(Test).configureEach {
    maxParallelForks = 1
}
```

This limit helps identify errors caused by resource contention between forks. It does not guarantee tests inside the same JVM do not share state, nor does it fix race conditions in the application. After finding the cause, design tests to run safely at the parallelism level CI requires.

## 11. Retries in Maven

The Maven Surefire Plugin has the `rerunFailingTestsCount` option to rerun failing tests. Example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
            <configuration>
                <rerunFailingTestsCount>1</rerunFailingTestsCount>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an example configuration; use a plugin version matching your Maven/JDK and project policy. Surefire can record in its report that a test failed and then passed on rerun. Inspect reports so you do not confuse that status with a stably passing test.

For integration tests running through the Maven Failsafe Plugin, check the retry configuration and reports for the exact plugin/version in use. Do not assume Surefire settings automatically apply to all integration tests.

### 11.1. Test Timeouts and Retries

Retries do not replace sensible timeouts. If a test waits indefinitely or depends on an unresponsive service, configure timeouts and cleanup. Timed-out tests should capture state and logs needed to determine whether they were slow, deadlocked, or waiting for a condition that never occurred.

## 12. Quarantine: Time-Bounded Isolation of Unstable Tests

**Quarantine** means removing a flaky test from the primary gate for a controlled period while still tracking it for a fix. Quarantine does not mean deleting the test or ignoring it indefinitely.

For example, an integration test depends on an external sandbox that is currently unstable. The team can temporarily move that test into a separate scheduled job or dedicated pipeline so the main test suite continues providing a more stable signal.

A quarantine process should include:

- Test name and reason for isolation.
- Owner responsible for investigating.
- Tracking ticket and expiration date.
- Alternative job or schedule so test coverage is not completely lost.
- Pass/fail count metrics and time spent in quarantine.
- Criteria for returning the test to the main suite.

If a quarantined test is no longer executed anywhere, the team can lose protection over an important behavior. If quarantine has no deadline, it easily becomes a dumping ground for forgotten tests.

### 12.1. Choosing the Right Quarantine Scope

Isolate the specific test rather than disabling an entire test class or the whole suite if only one case is unstable. The narrower the scope, the more signal you preserve from working tests.

If a test protects security, payment, or critical data behavior, assess the risk before removing it from merge/release gates. You can move it to a separate controlled gate rather than dropping it.

## 13. Measuring Test Flakiness and Build Reliability

To improve, measure rather than relying solely on how often developers complain.

### 13.1. Per-Test Flaky Rate

A simple measure is:

\[
\text{Flaky rate} =
\frac{\text{Number of inconsistent test runs}}{\text{Total observed test runs}}
\]

"Inconsistent" needs a clear definition. For example, on the same commit and equivalent conditions, a test having both passes and failures within an observation window is flagged as showing flaky behavior.

### 13.2. Build Rerun Rate

Track the percentage of pipelines that must be rerun due to non-reproducible test failures. This metric reveals the cost flakiness imposes at the CI level.

### 13.3. Retry Pass Rate

Measure the percentage of tests that fail on the first run yet pass after retry. A high metric indicates unstable tests or unstable environments. It should not be treated as a test suite achievement.

### 13.4. Quarantine Age

Track the number of quarantined tests, average quarantine age, and overdue tests. If the list keeps growing, the team is pushing quality debt into the future.

### 13.5. Pipeline Impact

Other useful metrics:

- Time from commit to reliable CI outcome.
- Ratio of jobs failing due to tests vs. failing due to infrastructure.
- Average number of reruns per pull request.
- Flaky test rate by module, runner, OS, or JDK.
- Time from flaky test detection to fix.

Do not optimize a single metric in isolation. For instance, reducing reruns by ignoring all failing tests may make pipelines turn green faster while reducing regression detection capability.

## 14. Organizing the Test Suite by Type and Reliability

One way to reduce the impact of environment-dependent tests is categorizing tests by scope:

| Test Type | Goal | Environment Characteristics |
|---|---|---|
| Unit test | Verify a small unit of logic. | Fast, isolates external dependencies, deterministic results. |
| Component test | Verify a component with controlled dependencies. | Can use local databases/containers or fake services. |
| Integration test | Verify multiple components communicating together. | Requires managed environments and data. |
| Contract test | Verify the contract between consumer and provider. | Uses reproducible contracts and provider states. |
| End-to-end test | Verify a user flow across the system. | Slower, depends on many components, requires data management. |

Unit tests should form the majority because they are fast and easy to isolate. Integration and end-to-end tests remain necessary, but should have appropriate environments, timeouts, data, and execution schedules. Do not use unit tests to test live networks, and do not use end-to-end tests for every small logic branch.

## 15. Team Workflow for Managing Flaky Tests

A practical workflow may include:

1. **Detection:** record tests that fail then pass on retry, or produce differing outcomes on the same commit.
2. **Ticket creation:** store test name, commit, runner, logs, seed, and impact.
3. **Triage:** determine whether the cause lies in the test, product, environment, or infrastructure.
4. **Prioritization:** evaluate frequency, criticality of the tested behavior, and pipeline impact.
5. **Fix:** isolate state, control time/randomness, replace sleeps, manage data, or fix synchronization.
6. **Verification:** run multiple times, run the full suite, enable parallelism, and verify in a representative CI environment.
7. **Remove quarantine/retry:** return the test to the primary gate once stability criteria are met.
8. **Monitoring:** measure flakiness and resolution time to catch recurrences.

Every flaky test needs an owner. Without clear responsibility and a deadline, isolation easily drags on.

## 16. Example of Investigating a Flaky Test in a Java Application

Suppose the following test occasionally fails:

```java
@Test
void shouldProcessPayment() throws Exception {
    paymentService.submit(payment);
    Thread.sleep(500);

    assertEquals("COMPLETED", paymentRepository.find(payment.id()).status());
}
```

The test submits a payment asynchronously and sleeps for exactly 500 ms. On a fast laptop, processing completes within that window; on heavily loaded CI, it may need longer. The test is therefore timing-dependent.

A better approach is waiting on state with a timeout:

```java
@Test
void shouldProcessPayment() {
    paymentService.submit(payment);

    await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            Payment saved = paymentRepository.find(payment.id());
            assertEquals("COMPLETED", saved.status());
        });
}
```

The test still needs to ensure `payment.id()` is unique and the database holds no stale state. If multiple tests share a database, create isolated data and perform safe cleanup.

Verification workflow:

1. Run the test alone multiple times to check timing.
2. Run the full suite to check shared state.
3. Run with CI-like parallelism.
4. Log completion duration and final state on timeout.
5. Run in CI after the fix.

## 17. Example CI Policy for Unstable Tests

A CI policy might stipulate:

```text
Unit tests:
  - No automatic retries in the primary merge gate.
  - Every failure must be investigated.

Integration tests:
  - Retry at most 1 time for specific classified infrastructure errors.
  - Record the initial failure and retry status.
  - Do not treat a retry pass as a stable test.

Quarantined tests:
  - Run in a separate job or scheduled run.
  - Must have an owner, ticket, and deadline.
  - Return to the primary gate after stability is confirmed.

Release:
  - Do not release if critical tests are skipped without an approved decision.
```

This is an example policy, not a mandatory rule for every organization. The team should clearly define which tests are mandatory gates, which tests may retry, who has authority to quarantine, and the maximum time allowed for fixes.

## 18. Common Misconceptions

### "A test passing on retry means the test is stable"

No. It only shows that the subsequent run passed. The first failure remains evidence of instability and must be retained.

### "Increasing timeouts fixes every flaky test"

No. Overly short timeouts can cause false failures, yet raising timeouts does not fix shared state, race conditions, stale data, or broken services. Identify the condition the test is waiting on.

### "Disabling parallelism is how you fix flaky tests"

Disabling parallelism helps isolate race conditions, yet it can merely hide shared resource usage. If CI runs in parallel, tests must be designed to be safe under those conditions or isolated deliberately.

### "Quarantine means deleting the test from the suite"

Quarantine is tracked isolation with an owner and a deadline. The test still needs to run in an appropriate place during investigation.

### "Every CI failure that does not reproduce locally is a flaky test"

No. It could be differences in JDK, OS, timezone, file permissions, network, containers, or runner configuration. Classify before fixing.

### "Multiple retries make results more reliable"

Multiple retries reduce the probability of a red pipeline, yet they can also mask real bugs and lengthen builds. What matters is preserving every failure and fixing root causes.

## 19. Practice: Detecting and Handling Flaky Tests

In a Java project with the Gradle Wrapper or Maven Wrapper, try:

1. Pick a test involving time, randomness, or shared resources as an example; do not introduce destructive tests into shared pipelines.
2. Run the test alone multiple times and save the results.
3. Run the test in the full suite to observe ordering and shared-state effects.
4. Run sequentially and then in parallel to check for race conditions.
5. Record the JDK, OS, timezone, seed, and service environment.
6. Replace wall-clock time with a fixed `Clock` where appropriate.
7. Replace `Thread.sleep` with condition-based waiting with a timeout.
8. Create isolated fixtures and safe cleanup.
9. Rerun multiple times after fixing and verify in CI.
10. If temporary quarantine is needed, create a ticket, assign an owner, set a deadline, and configure a tracking job.

With Gradle, use `--tests` to run individual tests and inspect `Test` task reports. With Maven Surefire, use `-Dtest=ClassName#methodName` to filter tests; inspect XML reports when configuring reruns.

After practicing, answer for yourself:

- What does getting different pass/fail results on the same commit indicate?
- Why do fixed sleeps easily cause flaky tests?
- How do `Clock` and random seeds help reproduce tests?
- Why can a test pass alone yet fail inside a suite?
- How does retrying differ from fixing the root cause?
- What metadata and deadline does quarantine require?
- Which metrics measure the impact of flaky tests on CI?

## 20. Conclusion

A flaky test is a test that produces inconsistent outcomes under supposedly unchanged conditions. It causes builds to emit false signals, increases reruns and feedback latency, induces alert fatigue, and can mask regressions when retries are used without control.

To improve reliability, design independent and deterministic tests: control clocks and randomness, manage data, isolate resources, wait on conditions, avoid order dependencies, and limit interactions with external services. When an unstable test is found, preserve evidence, reproduce in a controlled way, find the root cause, and verify in a CI-like environment. Retries should be bounded and preserve initial failures; quarantine requires an owner, a deadline, and a plan to restore the test. Then the build status will reflect software quality much more reliably.
