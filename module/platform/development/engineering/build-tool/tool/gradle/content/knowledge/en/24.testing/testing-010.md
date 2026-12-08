# Flaky Tests, Retrying with the Right Plugin, and Root-Cause Diagnosis in Gradle

## 1. What Is a Flaky Test?

A **flaky test** is a test that can **PASS or FAIL when executed against the same source code and supposedly equivalent inputs**, with no software functional change explaining the different outcomes. Examples:

- The first `./gradlew test` run fails; re-running it passes.
- The test always PASSES when run alone, yet occasionally FAILS in the full suite.
- Passes on a developer laptop, fails sporadically on a CI runner.
- Fails only when parallel execution is enabled or the machine is under heavy load.
- Fails around midnight, in a different timezone, or when a repository/service returns changing data.

**Not every “re-run and it goes away” failure is a flaky test.** A build can also fail because a repository temporarily loses network connectivity, a compiler uses a different JDK, a container has not finished starting, or an artifact cache is corrupted. Always identify **which Gradle task** failed, **which test case** failed, and the **actual cause** before adding retries.

A reliable test should reflect product behavior rather than depending on execution order, machine clock, network weather, another test's state, or leftover resources. Risks of flaky tests:

1. Red CI noise wastes debugging time and slows code reviews.
2. Developers get used to “rerunning until green”, eroding trust in testing.
3. Genuine race conditions or isolation bugs get hidden behind retries.
4. Tests stop signaling whether a software change actually broke functionality.
5. Release pipelines can ship defective code if “PASS on the final attempt” is treated as sufficient.

**Proper strategy:** collect evidence → isolate the test → cap retries with an appropriate plugin → record every FAIL → find and fix the root cause → remove special-case retries once stable.

## 2. Distinguishing Three Ways of “Re-Running”

| Approach | Re-Run Unit | Tool | Purpose |
| --- | --- | --- | --- |
| **Rerun task** | The entire `test` task and its dependencies coordinated by Gradle | `./gradlew test --rerun-tasks` | Re-execute the test task without `UP-TO-DATE` shortcuts |
| **Retry failed tests** | Failing test cases inside the test task, bounded | `org.gradle.test-retry` plugin | Observe and bound transient failure impact |
| **Repeated execution** | Run multiple times in a loop or via framework `@RepeatedTest` | Script / CI / JUnit | Trigger flaky behavior to measure frequency and investigate |

These three mechanisms are **not equivalent**:

- `--rerun-tasks` **does not retry a failing testcase inside the currently running test task**; it makes Gradle re-run tasks bypassing up-to-date checks.
- The Test Retry Plugin **does not re-invoke the entire `./gradlew test` command**; it retries failing tests inside the same `Test` task according to policy.
- JUnit `@RepeatedTest(100)` is a framework feature running a test many times unconditionally, **not** a plugin that retries only failing tests.
- The `--continue` flag only lets Gradle continue eligible independent tasks after a failure; it **does not** retry tests.
- `ignoreFailures = true` reduces build blocking, yet **fixes nothing** and masks red signals.

Use “rerun entire task” when **investigating**; use the Test Retry Plugin when you need **bounded retries, per-attempt reporting, and flake tracking** in CI. Never use retries to turn a deterministic FAIL into a fake PASS.

## 3. Symptoms and Common Root-Cause Categories

| Cause Category | Symptom | Concrete Example |
| --- | --- | --- |
| Timing / race condition | Passes when stepping in debugger, fails under load | A worker thread hasn't finished; test sleeps `Thread.sleep(50)` then asserts |
| Shared mutable state | Passes alone, fails in suite | Unreset static `Map`, singleton, fake clock, cache, or DB rows |
| Ordering dependency | Different outcome when order changes | Test B assumes Test A already created an account |
| Parallel interference | Fails only with multiple workers | Same port 8080, same temp file, shared DB schema |
| External service | Fails when network/API/service is slow or changes | DB not ready, HTTP 503, expired token |
| Data / environment | Fails on a specific runner or timezone | Locale, `TZ`, encoding, file separator, DST |
| Clock / randomness | Fails near boundaries or by seed | `LocalDate.now()`, random UUID, random iteration order |
| Resource leak | Subsequent test fails, retry sometimes passes | Unclosed socket, file handle, thread, or executor |
| Test framework misuse | Improper setup/teardown | Shared `@BeforeAll` state, unreset mocks |
| Process boundaries | Fails only across forked JVMs | `static` state absent after a fork, in-memory cache |
| Build configuration | Fails only with different cache/scope | Mismatched test/runtime dependencies, different JDK/toolchain |
| Broken test code itself | Fails consistently | Assertion disagrees with business rules |

A test that FAILS then PASSES can be caused by **production code** or the **test harness**. Do not blame “weak CI” without data.

## 4. Diagnostic Process Before Adding a Plugin

### Step 1 — Identify the Test Task and Original Failure

Single-project task example:

~~~bash
./gradlew test --stacktrace --console=plain
~~~

Multi-project:

~~~bash
./gradlew :service:test --stacktrace --console=plain
~~~

Observe:

- Did the Gradle `test` task actually run, or was it `UP-TO-DATE`/`FROM-CACHE`?
- Is it a test assertion failure, JVM crash, compilation error, dependency resolution error, or CI timeout?
- What is the fully qualified class/method name, exception, expected/actual, and first stack trace?
- Did “Test worker process finished with non-zero exit value” or OOM occur?
- Was there a failure in `@BeforeEach`/`@AfterEach`/`@BeforeAll` or resource cleanup?

`--stacktrace` makes Gradle print build-level exceptions; test stack traces and method names are usually clearer in **HTML/XML test reports**. Never paste raw CI logs containing secrets or tokenized URLs onto public issues.

### Step 2 — Read the Test Report Before Changing Configuration

With the Gradle Java plugin, standard paths are:

~~~text
build/reports/tests/test/index.html
build/test-results/test/TEST-<test-class>.xml
~~~

These follow conventions; if `reports` or `layout.buildDirectory` is customized, paths differ. XML/HTML shows test names, retry attempts, failure messages, stack traces, durations, and stdout/stderr when enabled. Never rely solely on the `BUILD FAILED` line.

### Step 3 — Run the Suspected Test in Isolation

~~~bash
./gradlew test --tests "demo.CalculatorTest" --rerun-tasks --no-build-cache
~~~

Target a specific method if needed:

~~~bash
./gradlew test --tests "demo.CalculatorTest.addsPositiveNumbers" --rerun-tasks --no-build-cache
~~~

`--tests` is a **task option** supported by Gradle's `Test` task using framework-compatible class/method patterns. From a multi-project root, specify the exact task path:

~~~bash
./gradlew :service:test --tests "com.example.OrderTest"
~~~

**Useful conclusions:**

- Fails when run alone → cause likely lies in the test itself, production code, external service, or environment.
- Fails only when run with the suite → prioritize checking shared state, task ordering, and parallel/resource contention.
- Fails only in CI → check runner/JDK/OS, timezone/locale, available resources, containers, network, and credentials.

### Step 4 — Repeat Under Controlled Conditions

A single PASS does not prove stability. Reproduce the same test across multiple runs in a safe environment, recording PASS/FAIL counts and conditions per run. In Bash:

~~~bash
for i in 1 2 3 4 5; do
    echo "Attempt $i"
    if ./gradlew test --tests "demo.CalculatorTest" \
         --rerun-tasks --no-build-cache --console=plain; then
        echo "PASS attempt $i"
    else
        echo "FAIL attempt $i"
    fi
done
~~~

In PowerShell:

~~~powershell
1..5 | ForEach-Object {
    Write-Output ("Attempt " + $_)
    & .\gradlew.bat test --tests "demo.CalculatorTest" --rerun-tasks --no-build-cache --console=plain
    if ($LASTEXITCODE -eq 0) {
        Write-Output ("PASS attempt " + $_)
    }
    else {
        Write-Output ("FAIL attempt " + $_)
    }
}
~~~

**These script snippets are purely diagnostic**; they do not replace test reports and do not form a valid CI gate if they only return the final attempt's exit code. If a CI step must fail whenever any attempt fails, accumulate failure counts and exit non-zero at the end. Avoid infinite loops, especially for tests touching databases, payments, or external services.

### Step 5 — Change One Variable at a Time

Useful experiments:

- `maxParallelForks = 1` vs. current parallel configuration.
- JUnit Jupiter parallel execution on/off.
- Running the test alone vs. the entire suite.
- Running with the same JDK/toolchain vendor and version as CI.
- Using a fresh database container vs. a shared development DB.
- Using a fake clock and a fixed random seed.
- Running in a clean workspace with no leftover files from earlier runs.

If a test stabilizes only when run sequentially, search for the **shared resource**. Do not leave `maxParallelForks=1` forever while ignoring the data race.

## 5. The Right Plugin: Gradle Test Retry Plugin

The official plugin for this use case has ID:

~~~text
org.gradle.test-retry
~~~

On the Gradle Plugin Portal, version `1.6.6` was released on 2026-09-07. Examples in this lesson pin this version for a concrete configuration; in real projects, verify against your Gradle Wrapper, JDK, plugin portal/mirror, and dependency update policies.

**Applying the plugin does not enable retries automatically.** You must configure `retry.maxRetries` on each `Test` task. The plugin adds a `retry` extension onto `Test`-type tasks and supports JUnit 4, JUnit Jupiter/JUnit Platform, TestNG, and Spock in versions compatible with the plugin's documentation. For unusual frameworks or custom `Test` tasks, verify real compatibility.

General behavior:

1. Runs the `Test` task's tests as normal.
2. After execution, the plugin identifies eligible failed tests.
3. Retries only those tests, rather than re-running the entire suite by default.
4. Stops when no failed tests remain, `maxRetries` is exhausted, or `maxFailures` is reached.
5. Emits per-attempt details to console and reports via Gradle/plugin mechanisms.
6. The final task PASS/FAIL depends on remaining failures and the policy for tests that “passed after retry”.

**Important:** retries reduce CI noise, yet **never fix the flaky root cause**. Plugin documentation itself advises pairing retries with tracking and fixing flaky tests rather than setting retries and forgetting them.

## 6. Retry Parameters to Understand Precisely

| Property | Meaning | Usage Guidance |
| --- | --- | --- |
| `maxRetries` | Maximum retries **after the initial run** of a failed test | Small, e.g., 1–2 to avoid masking defects |
| `maxFailures` | Threshold of failed tests in **each round**; halts retries when reached | Protects against retrying when the whole suite/infra is down |
| `failOnPassedAfterRetry` | If a test FAILS first then PASSES on retry, the task still FAILS when true | Fits strict CI / flake detection |
| `failOnSkippedAfterRetry` | If FAIL then SKIP on retry, the task FAILS when true | Prevents equating SKIP with PASS |
| `filter { ... }` | Limits which classes/annotations are eligible for retry | Scopes retries intentionally to specific groups |
| `classRetry { ... }` | Re-runs the entire test class for matching classes | When tests share state across methods |

**Clarifying attempt counts:** `maxRetries.set(2)` permits **up to three attempts** for a test: 1 initial run + 2 retries, unless stopped earlier by another policy. It does **not** mean two attempts total.

**Defaults per plugin docs:** `maxRetries=0` (no retries); `maxFailures=0` (no failure limit); `failOnPassedAfterRetry=false`, `failOnSkippedAfterRetry=true`. Never rely on implicit defaults in critical CI: configure policies explicitly.

### 6.1. `failOnPassedAfterRetry` Is a Policy Choice

Suppose a test produces:

~~~text
Attempt 1: FAIL
Attempt 2: PASS
~~~

- With `failOnPassedAfterRetry.set(false)`, if all failed tests eventually PASS, the `Test` task can succeed. Nevertheless, the test **revealed flakiness**.
- With `failOnPassedAfterRetry.set(true)`, the `Test` task is marked FAILED even though the last attempt passed, keeping CI from silently legitimizing failures.
- If all attempts still FAIL, the task FAILS regardless of this flag.
- If `ignoreFailures=true`, task-level failure policies can be defeated; never enable it casually to “green the pipeline”.

Recommendation while **investigating root causes:** set `failOnPassedAfterRetry=true` to preserve the signal. If an organization temporarily relaxes CI to unblock releases, require dashboard/issue tracking, strict retry caps, an expiration date, and an assigned owner.

### 6.2. `maxFailures` Is Not the Retry Count

Per plugin docs, `maxFailures` is evaluated against the **number of failures in each execution round**. For example, with `maxFailures=5`: if the initial round produces ≥5 failed tests, the plugin **does not start retrying**; it does not wait through five retry rounds. This avoids wasting resources during widespread DB or CI infrastructure outages.

## 7. Runnable Demo: Java 17, JUnit Jupiter, and Test Retry Plugin

This demo starts with **stable** tests to verify the JUnit and plugin configuration. We intentionally **avoid adding randomness by default**, because a lesson should not suggest random tests are good practice.

### 7.1. Prerequisites

- JDK 17 available or toolchain configured for provisioning per policy.
- Gradle Wrapper compatible with the project's JDK/Gradle.
- Access to Gradle Plugin Portal and Maven Central (or approved mirrors) when dependencies are uncached.
- Code runs on `Java 17+`. JUnit `5.11.4` is pinned for the demo, not claimed to be the latest in 2026.
- No Docker, database, fixed ports, or cloud credentials needed.

Structure:

~~~text
flaky-tests-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/
    ├── main/java/demo/
    │   ├── Calculator.java
    │   └── Main.java
    └── test/java/demo/
        └── CalculatorTest.java
~~~

Wrapper scripts and the JAR must be valid Gradle Wrapper artifacts, not empty placeholder files.

### 7.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "flaky-tests-demo"
~~~

### 7.3. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.testing.logging.TestExceptionFormat
import org.gradle.api.tasks.testing.logging.TestLogEvent

plugins {
    java
    id("org.gradle.test-retry") version "1.6.6"
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()

    // Isolate parallel causes in the demo.
    maxParallelForks = 1

    // Retry only failed tests, up to 2 extra attempts.
    retry {
        maxRetries.set(2)
        maxFailures.set(10)
        failOnPassedAfterRetry.set(true)
        failOnSkippedAfterRetry.set(true)
    }

    testLogging {
        events(TestLogEvent.FAILED, TestLogEvent.SKIPPED)
        exceptionFormat = TestExceptionFormat.FULL
    }

    reports.junitXml.apply {
        isOutputPerTestCase = true
        // Keep each attempt separate during diagnosis.
        mergeReruns = false
    }
}
~~~

**Syntax notes:**

- `plugins { java }` provides the `Test` task and source sets.
- `id("org.gradle.test-retry") version "1.6.6"` applies the external plugin, fetched from configured plugin repositories.
- `tasks.test { useJUnitPlatform() }` selects JUnit Platform for Jupiter.
- `junit-jupiter` provides the required API/engine in the dependency graph; `junit-platform-launcher` is placed at runtime as advised by Gradle Java testing docs.
- `retry` is a DSL added by the plugin, not `JavaExec` or Gradle's core `Test` task.
- `maxParallelForks=1` reduces noise for the demo; it **does not fix race conditions in the application**.
- `failOnPassedAfterRetry=true` keeps the failure signal when flakiness is detected; change this policy only via an explicit CI decision.
- `mergeReruns=false` preserves each attempt separately in XML during root-cause analysis.

If the plugin fails to resolve, check `pluginManagement.repositories` in settings as well as proxy/TLS; `repositories { mavenCentral() }` for app/test dependencies does not replace plugin repositories.

### 7.4. Java Source: `Calculator.java`

~~~java
package demo;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }
}
~~~

### 7.5. Java Source: `Main.java`

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("2 + 3 = " + Calculator.add(2, 3));
    }
}
~~~

### 7.6. JUnit Jupiter Test: `CalculatorTest.java`

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsPositiveNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void addsNegativeNumbers() {
        assertEquals(-3, Calculator.add(-5, 2));
    }
}
~~~

These assertions are deterministic: fixed inputs, no clock/network/threads, and no shared mutable state. They serve as a **solid baseline** verifying that the `test` task genuinely works.

### 7.7. Running Tests with Gradle

Linux/macOS:

~~~bash
./gradlew test --console=plain
./gradlew test --tests "demo.CalculatorTest" --rerun-tasks --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat test --console=plain
.\gradlew.bat test --tests "demo.CalculatorTest" --rerun-tasks --console=plain
~~~

With valid code and resolvable dependencies, both test methods PASS and the `Test` task succeeds. **There is no fixed stdout from the test methods** because they only assert without `println`. The Gradle console prints task outcomes and `BUILD SUCCESSFUL` per version and environment.

To verify a specific class or method:

~~~bash
./gradlew test --tests "demo.CalculatorTest.addsPositiveNumbers" --rerun-tasks
~~~

### 7.8. Running Java Sources with `javac`/`java`, Without JUnit

To separate application issues from Gradle plugins or repositories, compile and run just the two production files with Java 17:

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 -d out \
    src/main/java/demo/Calculator.java \
    src/main/java/demo/Main.java
java -cp out demo.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\Calculator.java src\main\java\demo\Main.java
java -cp out demo.Main
~~~

**Exact stdout from Java `Main`:**

~~~text
2 + 3 = 5
~~~

This command **does not run JUnit tests** and **does not exercise the Test Retry Plugin**. It merely proves production code compiles and runs, helpful when Gradle is failing on plugin resolution or test infrastructure.

### 7.9. Deterministic Failure Experiment: Verifying Retries Without Committing

In a **temporary copy** of `CalculatorTest.java`, change one assertion to:

~~~java
@Test
void intentionallyFails() {
    assertEquals(99, Calculator.add(2, 3));
}
~~~

This is an **experimental change snippet**, absent from the default demo. `Calculator.add(2,3)` is always 5, so this assertion always FAILS; the plugin retries it up to `maxRetries` times, yet **cannot turn a deterministic error into a PASS**.

After observing, **delete this broken test**; never commit it to production/CI sources. Lesson: retries never alter the correctness of a function.

## 8. Simulating Flakiness to Recognize It—Never Copy the Anti-Pattern to Production

A test relying on timing without reliable synchronization:

~~~java
// ANTI-PATTERN: illustrates flaky-prone code; never use in production.
@Test
void reliesOnSleep() throws InterruptedException {
    java.util.concurrent.atomic.AtomicBoolean finished =
            new java.util.concurrent.atomic.AtomicBoolean(false);

    Thread worker = new Thread(() -> finished.set(true));
    worker.start();

    Thread.sleep(1);
    org.junit.jupiter.api.Assertions.assertTrue(finished.get());

    worker.join();
}
~~~

**Why is this wrong:** after 1 ms, there is zero guarantee the OS has scheduled the worker thread. It may PASS on an idle machine and FAIL under CPU load. `AtomicBoolean` only ensures memory visibility; it **does not guarantee thread progress**. Furthermore, if the assertion throws, `worker.join()` is skipped, risking a thread leak in this illustration. Never use this pattern in real tests.

**Better approach:** synchronize with coordination APIs instead of `sleep`:

~~~java
@Test
void waitsForWorkerResult() throws Exception {
    java.util.concurrent.ExecutorService executor =
            java.util.concurrent.Executors.newSingleThreadExecutor();
    try {
        java.util.concurrent.Future<Integer> future =
                executor.submit(() -> 42);

        int value = future.get(5, java.util.concurrent.TimeUnit.SECONDS);
        org.junit.jupiter.api.Assertions.assertEquals(42, value);
    } finally {
        executor.shutdownNow();
    }
}
~~~

This is a **JUnit Jupiter snippet**; it needs the `@Test` import (as in the demo file) and normal thread scheduling. A 5-second timeout is reasonable for an example without guaranteeing every machine meets it; if infrastructure hangs, the test must FAIL diagnostically. Use `Future`, `CountDownLatch`, `CompletableFuture`, or async testing utilities fitting the application's real API.

Retries help classify “sometimes works”, whereas waiting/scheduling bugs **must be fixed with proper synchronization, bounded timeouts, and executor cleanup**.

## 9. Experiment 1: Failures Caused by Shared Mutable State

A very common cause is tests sharing mutable static state or singletons.

Anti-pattern:

~~~java
package demo;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SharedStateTest {
    private static final List<String> ITEMS = new ArrayList<>();

    @Test
    void firstTestAddsItem() {
        ITEMS.add("A");
    }

    @Test
    void secondTestExpectsEmpty() {
        assertTrue(ITEMS.isEmpty());
    }
}
~~~

This code is **unsuitable for the default demo tests**. Results depend on the order in which the framework runs methods, state sharing, and whether another test touched the list. Running the method alone may PASS while running the whole class FAILS.

Better design:

~~~java
package demo;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class IsolatedStateTest {
    private List<String> items;

    @BeforeEach
    void setUp() {
        items = new ArrayList<>();
    }

    @Test
    void addItem() {
        items.add("A");
        assertEquals(1, items.size());
    }

    @Test
    void startsEmpty() {
        assertEquals(0, items.size());
    }
}
~~~

Each test method receives a fresh list. In real systems, cleanup must cover DB transactions, caches, message queues, temp files, mock servers, and static singletons. Not every shared resource can be fixed solely with `@BeforeEach`; systems sharing a database need isolation at the DB layer.

### 9.1. Do Not “Fix” With `@TestMethodOrder` When Tests Are Actually Coupled

Enforcing order can help reproduce a workflow test, yet if two supposedly independent unit tests depend on each other, that is a design flaw. `@TestMethodOrder` fits only when ordering is an explicit requirement of an intentionally designed suite—and even then requires proper cleanup, rollbacks, and failure diagnostics.

## 10. Experiment 2: Tests Sharing Filesystem Paths or Ports

Two tests concurrently writing the same path:

~~~java
// ANTI-PATTERN: cross-test/process interference.
var path = java.nio.file.Path.of("build/tmp/test/result.txt");
java.nio.file.Files.writeString(path, "test A");
~~~

If Test B also writes `result.txt`, results depend on scheduling. Tests can also be polluted by stale files from a previous build, especially if the task does not clean that directory.

JUnit Jupiter's `@TempDir` is a solid option for tests needing dedicated directories:

~~~java
package demo;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import static org.junit.jupiter.api.Assertions.assertEquals;

class IsolatedFilesTest {
    @TempDir
    Path tempDir;

    @Test
    void writesOwnFile() throws Exception {
        Path file = tempDir.resolve("result.txt");
        Files.writeString(file, "ok");
        assertEquals("ok", Files.readString(file));
    }
}
~~~

Even with `@TempDir`, external side effects outside `tempDir` still need management. For network ports, avoid hardcoding `8080` across tests. When a framework/server supports **port 0 (ephemeral)**, let the OS assign a port and read the bound port from the server; never “find a free port by opening and closing a socket” beforehand, as that creates a race between check and use.

### 10.1. Gradle `maxParallelForks` Is Not JUnit's Parallel Config

`maxParallelForks` controls the number of forked test JVM processes Gradle can spawn. JUnit Jupiter has its own parallel execution settings **inside a single JVM**. Lowering `maxParallelForks` to 1 disables only one concurrency dimension and does not eliminate intra-JVM concurrency. When diagnosing, turn off independent parallel layers systematically, then re-enable them under control.

## 11. Experiment 3: Clock, Timezone, Locale, and Randomness

Time-dependent anti-pattern:

~~~java
// ANTI-PATTERN: current date varies by wall clock and timezone.
assertEquals(
    java.time.LocalDate.of(2026, 11, 9),
    java.time.LocalDate.now()
);
~~~

Proper design for clock-dependent business logic: **inject `Clock`**:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DateServiceTest {
    static LocalDate today(Clock clock) {
        return LocalDate.now(clock);
    }

    @Test
    void usesFixedClock() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-11-09T00:00:00Z"),
            ZoneOffset.UTC
        );
        assertEquals(
            LocalDate.of(2026, 11, 9),
            today(clock)
        );
    }
}
~~~

This test does not depend on the system clock; if business rules require a specific timezone, pin the appropriate zone and test DST boundaries deliberately. Code using randomness should accept an explicitly seeded `Random` or fake generator rather than calling `Math.random()` in tests and hoping retries hide randomness.

**Avoid band-aid fixes:** inflating `Thread.sleep`, adding arbitrary delays, or forcing `-Duser.timezone=UTC` to hide code improperly relying on the default timezone. Define time semantics explicitly in the API.

## 12. Configuring the Gradle `Test` Task to Aid Diagnosis

A `Test` task has useful knobs to isolate causes:

~~~kotlin
import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.testing.logging.TestExceptionFormat
import org.gradle.api.tasks.testing.logging.TestLogEvent

tasks.named<Test>("test") {
    useJUnitPlatform()

    maxParallelForks = 1
    forkEvery = 0

    testLogging {
        events(
            TestLogEvent.FAILED,
            TestLogEvent.SKIPPED
        )
        exceptionFormat = TestExceptionFormat.FULL
        showStandardStreams = false
    }
}
~~~

**This is an alternative/supplementary diagnostic snippet**, not a second config to run alongside the demo without reconciliation. Explanation:

- `maxParallelForks` defaults to `1`; raising it spawns multiple forked JVMs and can expose races.
- `forkEvery=0`: sets no cap on test classes per forked JVM. Lowering it helps isolate static state leaks at the cost of longer test runtime.
- `testLogging` improves failure diagnostics; `showStandardStreams` can expose sensitive data and should stay off by default, enabled temporarily only after auditing output.
- `useJUnitPlatform()` must match the test framework and engine used by the project.
- `failFast` differs from retries: setting it to `true` stops early after the first failure, reducing overall failure visibility; keep `false` when collecting all failures.

### 12.1. Trying `forkEvery=1`

~~~kotlin
tasks.named<Test>("test") {
    forkEvery = 1
}
~~~

This tells Gradle to launch a fresh test process after the configured number of test classes; it can make static-leak errors vanish or help narrow down their scope. However, process startup cost is high and it does not isolate DBs or shared external resources. Use it as a **diagnostic experiment**, not a blanket suite-wide default.

### 12.2. When Should Timeouts Be Increased?

An asynchronous operation needs a bounded timeout, yet bumping a timeout from 1 second to 60 seconds without knowing the completion condition only slows the pipeline. Good design awaits **a verifiable condition**—such as server health, queue offset, or future completion—using the timeout to fail informatively when the condition is not met.

## 13. Bounded Retry Configuration for CI

The retry plugin works best with **explicit bounds** and failure collection. To retry only in CI, you can check the `CI` environment variable provided by CI systems:

~~~kotlin
val ciRetries = providers.environmentVariable("CI")
    .map { 2 }
    .orElse(0)

tasks.test {
    retry {
        maxRetries.set(ciRetries)
        maxFailures.set(10)
        failOnPassedAfterRetry.set(true)
    }
}
~~~

This **replaces the `maxRetries.set(2)` value in the demo**; do not paste it twice assuming both apply. It treats the **presence** of the `CI` env var as a CI indicator; some runners set `CI` to an empty string, `"false"`, or leave it unset, so verify your runner's behavior. A pipeline-managed Gradle property can be used when greater explicitness is desired.

A practical policy framework:

- Local development: `retry = 0` or `1` so developers see root failures immediately.
- CI integration: at most 1–2 retries, preserving the first failure log.
- CI release gate: consider `failOnPassedAfterRetry=true`, or an explicit quarantine/owner policy.
- Widespread infrastructure outage: `maxFailures` halts pointless retries.
- Tests with real side effects (payments, sending emails, mutating shared DBs): never enable retries unless idempotency and cleanup are guaranteed.

Never allow `maxRetries=100` to dodge failures; final pass probability rises while test quality does not improve.

## 14. `filter` and `classRetry`: Retrying the Right Test Classes

By default, the plugin can retry all eligible failed tests. To retry only integration tests:

~~~kotlin
tasks.test {
    retry {
        maxRetries.set(2)
        filter {
            includeClasses.add("*IntegrationTest")
            excludeClasses.add("*NonRetryableIntegrationTest")
        }
    }
}
~~~

`includeClasses`/`excludeClasses` match **test class name patterns**, unlike Gradle's method-level `--tests` filter. Names must match the class identity reported by the framework. For dynamic or parameterized test names, consult plugin documentation because testcase identity resolution may differ.

If tests inside one class depend on shared `@BeforeAll` state or a step-wise workflow where individual methods cannot be re-run independently, the plugin provides `classRetry`:

~~~kotlin
tasks.test {
    retry {
        maxRetries.set(2)
        classRetry {
            includeClasses.add("*StepWiseIntegrationTest")
        }
    }
}
~~~

This retries **the entire class** when matched; it does not magically make methods independent. Prefer **fixing fixture isolation** whenever possible. The plugin supports filtering by class-level annotation names for suitable cases, though do not assume JUnit `@Tag` always works identically to the retry plugin's class annotation filter.

### 14.1. Cases That Must Never Be Retried Blindly

- Tests creating payments/orders with side effects lacking safe rollback.
- Tests verifying migrations/schemas mutating a real DB.
- Tests calling rate-limited external services; retries can worsen errors.
- Tests crashing from OOM, disk full, or JVM abort; retrying single cases does not fix infrastructure.
- Tests timing out over long durations during widespread network outages.
- Tests marked `@Disabled` or repeatedly skipped, which must not be counted as PASS.

Separate integration tests into their own task suite and apply retry rules specifically to that task, avoiding identical settings across unit and end-to-end tests.

## 15. Retry Reporting and Understanding `mergeReruns`

Gradle normally outputs test reports to:

~~~text
build/reports/tests/test/index.html
build/test-results/test/TEST-*.xml
~~~

With the Test Retry Plugin, individual attempts can appear separately in Gradle's console, HTML, and XML. Gradle provides the option:

~~~kotlin
tasks.test {
    reports.junitXml.apply {
        isOutputPerTestCase = true
        mergeReruns = true
    }
}
~~~

**Most common pitfall:** `mergeReruns` controls **JUnit XML report presentation** and **does not trigger retries by itself**. When enabled, a testcase that FAILS then PASSES can be recorded with a `<flakyFailure>` inside one `<testcase>` rather than multiple separate `<testcase>`/`<failure>` entries. Different CI parsers may treat that testcase as PASS or display flakiness differently.

- `mergeReruns=false` (default) records each execution as its own testcase in XML; good for seeing the first failure clearly, though some CI JUnit parsers fail the build whenever any failure attempt appears.
- `mergeReruns=true` can cause CI JUnit parsers to stop counting a pass-on-retry as a regular failure; ensure your tooling still tracks `<flakyFailure>`.
- If `failOnPassedAfterRetry=true`, the **Gradle `Test` task can still FAIL** even if an XML parser reads the merged testcase as PASS; align your CI gate across exit codes and retry reporting policy.
- If parameterized tests have display names varying by random values or clocks, merging may misgroup or split testcases. Keep test identities stable.

Never enable `mergeReruns=true` solely to make CI look greener. If your dashboard misses flaky failures, adopt a suitable plugin/parser or a separate report preserving first-attempt failures.

## 16. Measuring Flake Rates Instead of Merely Counting Red Builds

Once reports are collected, compute metrics such as:

| Metric | Interpretation |
| --- | --- |
| **First-attempt failure count** | Times a test failed on its very first run across total run opportunities |
| **Passed-after-retry count** | Times a test initially FAILED yet succeeded on retry |
| **Always-failing count** | Times a test FAILED through the entire retry budget |
| **Flaky rate** | First-attempt failures / initial test executions actually started |
| **Mean retries used** | Average retries consumed per test invocation |
| **CI rerun cost** | Extra runtime/compute spent on retries |
| **Quarantine age** | Days a test has been isolated/excluded from the CI gate |

Example: a test starts 200 times, FAILS 10 times, and passes on retry all 10 times:

~~~text
First-attempt failure rate = 10 / 200 = 5%
Passed-after-retry cases = 10
Persistent failures = 0
~~~

Never conclude “the test is 100% stable” from 0 persistent failures. This test has a **5% first-attempt failure rate**, large enough to severely disrupt a big CI pipeline. Also do not jump to “caused by timing” from the rate alone; examine stack traces, system metrics, test order, and environment evidence.

### 16.1. Do Not Use Total Retry Attempts as a Broken Denominator

If a test fails once and is retried twice, that is **one initial test invocation and two extra attempts**, not three independent CI runs. To compare flakiness fairly across tests, standardize the denominator and group by **class/method/parameters/runner context**.

### 16.2. Prefer History Over a Single Run

A testcase passing 10 times in a row can still fail on the 11th run. Record trends in CI, Build Scans/Develocity, or an approved test-report management system—linking commit, runner/JDK, fork config, seed/clock, test name, and first stack trace. Avoid logging secrets in test outputs.

## 17. Root Cause: Timing and Race Conditions

When failures involve threads or async code:

1. Search for `Thread.sleep`, busy waiting, and unawaited asynchronous callbacks.
2. Check for data races and missing happens-before relationships between threads.
3. Extract the real condition being awaited instead of “wait arbitrarily N milliseconds”.
4. Use `CountDownLatch`, `Future.get(timeout)`, `CompletableFuture`, or structured concurrency/async utilities matching the JDK and libraries.
5. Record latency timestamps using a **monotonic clock**; do not rely on wall-clock timestamps to measure durations.
6. Stress-test under realistic CPU load to verify stability.
7. If failures occur only in parallel, audit mutexes, thread safety, and shared storage.

**Warning:** raising a timeout reduces flakiness frequency without fixing a race. Fixing synchronization conditions and lifecycles is the goal.

## 18. Root Cause: Database, Filesystem, and External Services

### 18.1. Database

- Give each test isolated fixtures with unique identifiers.
- Prefer transaction rollbacks where supported by the framework, while checking for async/out-of-transaction side effects.
- Clean up test-created data in `@AfterEach`/fixture teardown; never depend on test order.
- For parallel tests, isolate schemas, databases, or containers, or use appropriately scoped locks.
- Never run destructive tests against a shared production DB.

### 18.2. Filesystem

- Use JUnit `@TempDir` or unique directories per test/process.
- Never let Test A and B both write `build/tmp/result.json`.
- Use atomic file operations when necessary; never assume filesystem iteration order.
- Close streams and handles properly.
- On Windows, file-locking semantics differ from Linux; test cross-platform when applicable.

### 18.3. HTTP / Service Readiness

- Never assume a container/service is “ready” merely because the process started.
- Poll a health/readiness condition with a bounded timeout and clear logs.
- Use mock/stub HTTP when testing business logic that does not require real networking.
- For real integration tests, provision service versions, ports, and data per policy; avoid calling rate-limited public APIs.
- Distinguish HTTP 503, 401/403, connection refused, DNS, and TLS errors; retrying a test case adds load without fixing bad credentials or TLS.

### 18.4. Timezone and Randomness

- Inject `Clock` and specify explicit time zones.
- Use `Locale.ROOT` for language-independent case conversion and parsing.
- Pin random seeds and log the seed when tests are genuinely property-based.
- Avoid assertions expecting “one exact timestamp” when code interacts with schedulers or network jitter.

## 19. Root Cause: JDK, Test JVM, and CI Resources

Gradle's `Test` task executes tests in a **separate forked JVM**, not the Gradle Daemon JVM. Comparing local vs. CI therefore requires checking:

- Gradle Wrapper version.
- JDK vendor, version, and Java toolchain runtime of the test worker.
- JVM options (heap, GC, timezone, `--add-opens`).
- `maxParallelForks` and JUnit parallel execution configuration.
- Container CPU quota, RAM, filesystem, and network timeouts.
- System locale, `TZ`, and environment variables.
- External service/DB versions and connection pools.
- Dependency versions/lockfiles and test runtime classpath.
- Other test tasks or plugins running concurrently in multi-project CI.

You can temporarily add diagnostics inside the **test process**:

~~~java
System.out.println("Java: " + System.getProperty("java.version"));
System.out.println("Zone: " + java.time.ZoneId.systemDefault());
System.out.println("Worker: " + System.getProperty("org.gradle.test.worker"));
~~~

This is a diagnostic snippet with **no fixed output**; Gradle's `org.gradle.test.worker` property identifies forked test workers. Verify outputs before logging OS paths or credentials. Never blindly edit `org.gradle.jvmargs` expecting to alter `Test.jvmArgs` of the forked JVM; they are two separate runtime layers.

## 20. Groovy DSL Equivalent

For projects using `build.gradle`, the equivalent plugin and `test` task configuration is:

~~~groovy
plugins {
    id 'java'
    id 'org.gradle.test-retry' version '1.6.6'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

test {
    useJUnitPlatform()
    maxParallelForks = 1

    retry {
        maxRetries = 2
        maxFailures = 10
        failOnPassedAfterRetry = true
        failOnSkippedAfterRetry = true
    }

    reports {
        junitXml {
            outputPerTestCase = true
            mergeReruns = false
        }
    }
}
~~~

**Pick one DSL:** `build.gradle.kts` uses Kotlin and `.set(...)` on retry properties; `build.gradle` uses Groovy assignment. Never mix syntaxes. The plugin version here is pinned for the example and not guaranteed compatible with every legacy Gradle Wrapper. With centralized convention plugins/build logic, apply the retry plugin where `Test` tasks are actually created rather than assuming it exists across all subprojects.

## 21. Common Mistakes

| Mistake | Why Wrong | Fix |
| --- | --- | --- |
| Re-running until green and discarding FAIL logs | Loses flaky signals and root causes | Keep first failures, cap retries, track issues |
| Calling `--rerun-tasks` a retry plugin | Reruns the whole task, not just failed tests | Use `org.gradle.test-retry` for selective retries |
| Reading `maxRetries=2` as two attempts total | It means 1 initial + up to 2 retries | Document exact semantics in CI |
| Reading `maxFailures` as retry count | It is the failed-tests threshold per round | Check plugin docs |
| Applying plugin yet forgetting `maxRetries` | Defaults to 0 (no retries) | Set `retry.maxRetries` explicitly |
| `failOnPassedAfterRetry=false` with no metrics | Flakiness is masked by eventual PASS | Track dashboards/issues; consider `true` in release gates |
| `ignoreFailures=true` | Ignores test failures in Gradle | Keep the default `false` |
| Assuming `mergeReruns=true` retries tests automatically | Only changes JUnit XML format | Configure plugin/framework retries separately |
| Treating `--continue` as a retry | Only continues other tasks | Use the right tool |
| Passing alone, concluding the bug is gone | Hasn't tested shared state or ordering | Run the full suite and isolate resources |
| Increasing `Thread.sleep` indefinitely | Hides races and slows CI | Use condition-based synchronization |
| Leaving parallelism disabled forever | Can hide resource-sharing bugs | Separate fixtures/ports/files, then re-enable |
| Using `@TestMethodOrder` to hide order dependence | Tests remain coupled | Enforce independent isolation/setup/teardown |
| Retrying tests with non-idempotent side effects | Can duplicate data or transactions | Ensure cleanup/idempotency or skip retries |
| Writing binary/JUnit reports into source dirs | Dirties the workspace and risks leaks | Use Gradle's report output directories |
| Reading only Gradle `--stacktrace` | May miss the first assertion failure | Read Test HTML/XML and test stack traces |
| XML parser reports green while Gradle FAILS | Mismatch between `mergeReruns` and policy | Gate on task exit code + reporting semantics |
| Raising heap automatically on CI failures | Not every failure is OOM | Gather CPU/memory/GC metrics and real exceptions |
| CI retries run for hours | Retry budget is too high | Keep `maxRetries` low, set `maxFailures`, split suites |
| Checking flakiness once then closing ticket | Low-probability bugs recur | Monitor trends and add regression tests |

## 22. When Should a Flaky Test Be Quarantined?

Sometimes a flaky test blocks every commit while fixing the root cause takes time. A **temporary, controlled** measure is quarantining the test out of the release gate while continuing to run and report it in a separate job.

Minimum conditions:

1. Clear issue link and assigned owner.
2. Verified reason or strong hypothesis backed by data.
3. Expiration date and review workflow—never quarantine indefinitely.
4. Never quarantine tests guarding security, data integrity, payments, or critical paths without explicit risk controls.
5. Continue running the test and measuring flakiness if infrastructure permits.
6. Once fixed, return the test to the standard gate and delete special exceptions/retries.

`@Disabled` can drop a test out of coverage and hide signals; prefer separate suites, tags, or jobs governed by organizational policy. Setting `ignoreFailures=true` on the whole suite is even riskier because it masks unrelated failures.

## 23. Three-Loop Sample CI Workflow

### Loop A — Main Test Run

~~~bash
./gradlew test --console=plain
~~~

CI should archive Test report artifacts per retention/access policy; if the retry plugin is enabled, retain first failures and attempt metadata.

### Loop B — Targeted Reproduction When Flakiness Is Detected

~~~bash
./gradlew test \
    --tests "com.example.order.OrderServiceTest" \
    --rerun-tasks --no-build-cache \
    --info --console=plain
~~~

The class name is illustrative. Avoid exposing `--info` publicly if logs contain secrets, HTTP headers, or sensitive test data. Collect only the evidence needed.

### Loop C — Compare Environments and Fix

- Use the exact same Git commit, Gradle Wrapper, JDK/toolchain, and dependency locks.
- Run with `parallel=1` to check shared state, then re-enable.
- Audit class fixtures, DB isolation, clock/seed, and external readiness.
- After fixing code, run both targeted tests and the full suite multiple times per policy.
- Monitor first-attempt failure rate after the fix, not just “green builds”.

**A pass-after-retry test is an observation of flakiness**, not proof the root cause is gone.

## 24. Self-Check Exercises and Answers

**Exercise 1.** Does `./gradlew test --rerun-tasks` re-run only failed tests?  
**Answer:** no. It tells Gradle to rerun tasks (and dependencies per Gradle's model), not selectively rerun failed test methods.

**Exercise 2.** Which plugin suits automatically retrying failed tests within the same `Test` task?  
**Answer:** `org.gradle.test-retry`, configuring `retry.maxRetries` on the `Test` task.

**Exercise 3.** What is the maximum total attempts per testcase with `maxRetries.set(2)`?  
**Answer:** up to 3 (1 initial + 2 retries), unless another policy stops earlier.

**Exercise 4.** What does `maxFailures.set(5)` do if the first round has 5 failures?  
**Answer:** the plugin stops and does not start retries for that round per the failure threshold.

**Exercise 5.** A test FAILS initially, PASSES on retry, and `failOnPassedAfterRetry=true`. What happens to the task?  
**Answer:** the task is marked FAIL to preserve the flakiness signal, unless overridden by failure-ignoring flags.

**Exercise 6.** Does `mergeReruns=true` make tests retry automatically?  
**Answer:** no; it only changes how attempts are recorded in XML.

**Exercise 7.** A test PASSES alone yet FAILS in the suite; which cause categories should be checked?  
**Answer:** shared mutable state, test order, files/ports/DB, parallel interference, and fixture teardown.

**Exercise 8.** Why is `Thread.sleep(100)` a dangerous wait strategy?  
**Answer:** elapsed wall time does not guarantee an asynchronous operation finished; use synchronization or condition-based waiting.

**Exercise 9.** Does `maxParallelForks=1` always disable JUnit Jupiter parallel tests within one JVM?  
**Answer:** no. The two parallel execution layers are independent and both must be controlled appropriately.

**Exercise 10.** A test relying on `LocalDate.now()` fails on the first day of the month. How to fix?  
**Answer:** inject a fixed `Clock` in tests, specify the timezone explicitly, and test exact date boundaries.

**Exercise 11.** What can happen when two parallel tests both write `result.txt`?  
**Answer:** races, overwrites, and flakiness; use `@TempDir` and isolated paths.

**Exercise 12.** A test fails continuously because the database is offline; should `maxRetries` be raised from 2 to 50?  
**Answer:** no; fix readiness/infrastructure, keep retries low, and use `maxFailures`.

**Exercise 13.** In the Java 17 demo, what does `java -cp out demo.Main` print?  
**Answer:** exactly `2 + 3 = 5`.

**Exercise 14.** Does the default JUnit Jupiter demo have any test failures?  
**Answer:** no, when code and dependencies are right; both assertions PASS.

**Exercise 15.** Which Gradle command runs only `demo.CalculatorTest`?  
**Answer:** `./gradlew test --tests "demo.CalculatorTest"`.

**Exercise 16.** Is `@RepeatedTest(10)` equivalent to the Retry Plugin?  
**Answer:** no. `RepeatedTest` runs multiple iterations unconditionally in the framework; the Retry Plugin targets failed tests after a run.

**Exercise 17.** When seeing “passed after retry”, what should you record?  
**Answer:** first failure stack trace, retry count, commit, runner/JDK, seed/time, cause category, and issue owner.

**Exercise 18.** Why shouldn't you retry tests that send real emails or charge payments without idempotency?  
**Answer:** retries can trigger duplicate or uncontrolled side effects.

**Exercise 19.** Are the test worker JVM and the Gradle daemon JVM always the same process?  
**Answer:** no. Gradle `Test` runs in a forked JVM; verify Java version and JVM options on the worker itself.

**Exercise 20.** What does it suggest when a test improves under `forkEvery=1`?  
**Answer:** possible per-process static or resource leaks; you still need to find the root cause and weigh performance trade-offs.

**Exercise 21.** Why keep the initial failure even when a retry eventually PASSES?  
**Answer:** it is flaky evidence that helps separate regressions and prevents “rerunning until green”.

**Exercise 22.** A CI parser reads only JUnit XML and reports PASS even though the Gradle `Test` task FAILED. What should you inspect?  
**Answer:** `mergeReruns`, `failOnPassedAfterRetry`, retry plugin semantics, and whether the CI gate enforces task exit codes.

**Exercise 23.** Is a consistent `java.lang.AssertionError` always a flaky test?  
**Answer:** no evidence of flakiness. If it fails deterministically, fix the assertion or production code; retries will not help.

**Exercise 24.** Tests time out because a newly started service is not ready yet; what should be improved?  
**Answer:** readiness/health conditions with bounded timeouts, fixture lifecycles, and diagnostics before raising retries.

## 25. Practical Adoption Checklist

- [ ] Exact test method, `Test` task, first failure, and stack trace identified?
- [ ] Gradle build failure distinguished from JUnit assertion failure?
- [ ] HTML/XML reports read and evidence archived safely?
- [ ] Difference between `--rerun-tasks` and the selective retry plugin understood?
- [ ] `org.gradle.test-retry` pinned to a version compatible with Wrapper and CI?
- [ ] `retry.maxRetries` kept low and `maxFailures` bounded where needed?
- [ ] `failOnPassedAfterRetry` set explicitly per CI gate policy?
- [ ] `failOnSkippedAfterRetry` prevents treating skipped tests as passed?
- [ ] `mergeReruns` and CI XML parser preserve flaky signals?
- [ ] `ignoreFailures=true` is not masking suite-wide failures?
- [ ] Retried tests are idempotent when retries occur?
- [ ] Test order, shared static state, and mutable singletons audited?
- [ ] Gradle forks distinguished from JUnit internal parallelism?
- [ ] Temporary directories, unique ports, and isolated database fixtures used?
- [ ] Arbitrary `Thread.sleep` replaced with condition-based waits?
- [ ] Clock, locale, timezone, and random seeds controlled where relevant?
- [ ] Exact Gradle Wrapper, JDK/toolchain, and CI runner compared?
- [ ] Resource leaks and cleanup handled in `finally`/teardown?
- [ ] First-attempt failure rate tracked rather than only final PASS?
- [ ] Any quarantine has an owner, issue link, and expiration date?
- [ ] Critical tests are not removed from gates without risk acceptance?
- [ ] Both targeted tests and the full suite re-verified over multiple runs after fixes?

## 26. Official Documentation and References

- [Gradle Plugin Portal — Test Retry Plugin](https://plugins.gradle.org/plugin/org.gradle.test-retry): plugin ID, versions, and `plugins` DSL configuration.
- [Gradle Test Retry Plugin — README](https://github.com/gradle/test-retry-gradle-plugin): retry mechanics, `maxRetries`, `maxFailures`, policies, filters, class retry, and reporting.
- [Gradle — Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html): `Test` task, JUnit Platform, test filtering, forked JVMs, XML reports.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--rerun-tasks`, `--continue`, `--tests`, task paths.
- [Gradle — Test DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html): `maxParallelForks`, `forkEvery`, `ignoreFailures`, `testLogging`.
- [Gradle — Best Practices for Testing](https://docs.gradle.org/current/userguide/best_practices_testing.html): test isolation, performance, environments, and suite organization.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): `@Test`, `@RepeatedTest`, `@TempDir`, lifecycle, and parallel execution.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting JDKs for test/compile workers.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): interaction between build config and test infrastructure.
- [Gradle — Test Report Aggregation](https://docs.gradle.org/current/userguide/test_report_aggregation_plugin.html): aggregating test results across multiple modules.

**Conclusion:** A flaky test is **a signal of an ununderstood defect**, not an invitation to rerun indefinitely. Use `--tests` to narrow scope, `--rerun-tasks` to re-execute tasks, and `org.gradle.test-retry` for **bounded retries of failed tests** within the same `Test` task. Preserve first failures, configure `failOnPassedAfterRetry` and JUnit XML reporting per CI policy, and investigate timing, shared state, parallelism, external services, clocks, data, and environments. The ultimate goal is **tests that pass reliably on the very first attempt**, not an ever-higher “green after retry” rate.