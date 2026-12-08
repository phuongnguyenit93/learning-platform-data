# Flaky Tests and Causes Requiring Investigation

A Java change passes every test on a developer's machine. On CI, the exact same commit fails on a time-related test. The developer clicks rerun, the test turns green, and the team concludes “CI must have been slow”. Days later, the defect returns. In reality, **a successful rerun does not explain why the previous run failed**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that make source code **reliable, understandable, and easy to change**. In the **Test Evidence** chapter, this lesson focuses on **flaky tests** and systematic investigation. A test is useful evidence only when the team understands **execution conditions, expected outcomes, observation methods, and factors capable of altering results**.

## Learning Objectives

After this lesson, you will be able to:

- Identify flaky tests and distinguish them from stably reproducible defects, intentional environment changes, or genuine product bugs.
- Classify common causes: time, asynchronous handling, thread contention, shared state, test ordering, randomness, data, and external systems.
- Write Java/JUnit 5 tests handling time with `Clock.fixed` and awaiting async work via completion signals instead of arbitrary sleeps.
- Collect **sufficient evidence for investigation**, including inputs, environment, versions, runs, traces, and differing characteristics.
- Decide when to fix the test, fix production code, fix infrastructure, or temporarily quarantine a test; avoid using retries to hide bugs.

## 1. What is a flaky test?

A **flaky test** is a test that can **pass or fail across runs expected to be equivalent**, with no intentional change to the code or behavioral contract under test explaining the difference. The classic symptom is the same commit, same test data, and same published configuration yielding alternating green and red results.

This definition requires careful application:

- Two seemingly identical runs may differ in **timezone, environment variables, test ordering, CPU load, leftover data, dependency versions, or partner service state**.
- An intermittent test can reflect a **real product defect**, such as a race condition or non-atomic logic, rather than necessarily a badly written test.
- If business rules or inputs changed, differing outcomes are **not automatically** flakiness.
- A test that consistently fails under identical conditions is a **reproducible defect**, not flakiness.

Distinguish **symptom** from **diagnosis**: “flaky test” describes observed results; “caused by `Thread.sleep`”, “caused by shared data”, or “caused by concurrent product code” are hypotheses needing verification.

### Why do flaky tests degrade quality?

| Consequence | Mechanism | Project risk |
| --- | --- | --- |
| Loss of trust in CI | Red tests occasionally turn green on rerun | Team begins ignoring real failures too |
| Slow feedback | Repeated reruns and manual triage | Development, review, and release drag out |
| Masked regressions | Retries turn the final status green | New bugs slip past checks |
| Harder maintenance | Unclear which change broke tests | Hesitation to refactor or update dependencies |
| Unclear impact | Failures lack log context | Inability to tell product bugs from environment glitches |

A “98% tests passed” report can hide a handful of critical unreliable tests. **Evidence trustworthiness depends not just on pass counts**, but also on stability, representativeness, and explainability of failures.

## 2. Recognizing failure patterns

When a test turns red and then green again, do not jump to conclusions about the cause. Record the **conditions and shape of the failure**.

| Observation | Hypothesis to test | What is NOT yet concluded |
| --- | --- | --- |
| Passes alone, fails intermittently in full suite | Cross-test state, ordering, parallel execution | Which test is polluting state |
| Fails only near midnight | Dependency on current date or default timezone | Whether bug sits in test vs. business code |
| Fails mostly on heavily loaded CI | Timeouts, fixed waits, synchronization races | Cannot assume every failure is “slow CI” |
| Fails only on Windows | Case sensitivity, file paths, line endings, locale | Does not automatically prove Windows is at fault |
| Fails after another specific test runs | Static state, shared file, uncleaned database | Must confirm the exact causal ordering |
| Fails when relying on real services | Network, rate limits, data, timeouts, partner errors | Might be a real integration incident needing handling |
| Same seed still produces changing outcomes | State outside the seed, thread order, shared data | Fixed seed does not control all sources of variance |

These signals **suggest investigation directions**, not automatic diagnosis tables. Reproduce under controlled conditions and gather matching traces.

## 3. First source of non-determinism: wall-clock time

A test checking a promo code before expiration might be written as:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class FlakyExpiryTest {
    @Test
    void couponIsStillValid() throws InterruptedException {
        Instant expiresAt = Instant.now().plusMillis(30);

        Thread.sleep(10);

        assertTrue(Instant.now().isBefore(expiresAt));
    }
}
~~~

The intent is to check the code stays valid before expiration. Yet `Thread.sleep(10)` only asks the thread to sleep **at least for the requested duration**, with no guarantee it resumes after exactly 10 ms. The JVM may pause for garbage collection, the CI machine may be busy, or the OS may schedule late. Once elapsed time exceeds 30 ms, the test fails even though `now < expiresAt` is completely right.

**Root cause:** time acts both as **business input data** and as something hidden inside test execution. The test does not control the very condition deciding its outcome.

### Making the clock an explicit dependency

A component can read time from a `Clock` passed into its constructor:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class CouponValidity {
    private final Clock clock;

    public CouponValidity(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public boolean isValidUntil(Instant expiresAt) {
        Objects.requireNonNull(expiresAt, "expiresAt");
        return clock.instant().isBefore(expiresAt);
    }
}
~~~

In production wiring, startup can use `new CouponValidity(Clock.systemUTC())`. In tests, use `Clock.fixed` to pick **a deterministic instant**:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CouponValidityTest {
    private static final Instant EXPIRES_AT =
        Instant.parse("2026-11-16T12:00:00Z");

    private CouponValidity at(String time) {
        Clock clock = Clock.fixed(
            Instant.parse(time),
            ZoneOffset.UTC
        );
        return new CouponValidity(clock);
    }

    @Test
    void validBeforeExpiry() {
        assertTrue(at("2026-11-16T11:59:59Z")
            .isValidUntil(EXPIRES_AT));
    }

    @Test
    void invalidAtExactExpiry() {
        assertFalse(at("2026-11-16T12:00:00Z")
            .isValidUntil(EXPIRES_AT));
    }

    @Test
    void invalidAfterExpiry() {
        assertFalse(at("2026-11-16T12:00:01Z")
            .isValidUntil(EXPIRES_AT));
    }
}
~~~

Now time is a **controlled input**, and tests verify the rule at exact critical moments: **before, at, and after expiration**. They no longer depend on machine speed or what calendar day tests run.

If rules use local calendar dates, specify `ZoneId` and matching date/time types explicitly. Fixing `Instant` in tests alone does not fix an application silently using the default system timezone elsewhere.

## 4. Second source of non-determinism: awaiting async work incorrectly

A test submitting work to another thread and sleeping a fixed interval often looks like:

~~~java
// Fragile pattern illustration: task completion speed
// depends on executor scheduling.
executor.submit(() -> processOrder(orderId));
Thread.sleep(50);
assertTrue(orderWasProcessed(orderId));
~~~

The test **guesses** 50 ms is enough. On a slow machine, the task is unfinished and the test turns red; raising it to 500 ms merely lowers failure probability and slows tests without observing real completion.

### Waiting on a completion signal

For APIs returning `Future` or `CompletableFuture`, wait on the task itself with a **timeout**. Self-contained JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class AsyncResultTest {
    @Test
    void waitsForResultInsteadOfGuessingDelay() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<String> result = executor.submit(() -> "PROCESSED");

            assertEquals("PROCESSED", result.get(2, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

`Future.get(timeout, unit)` waits until the task **actually finishes**, throws an error, or times out. Two seconds here is a **safety cap against hanging forever**, not a delay sleeping two full seconds before checking. When the task finishes early, the test proceeds immediately.

In callback- or event-driven systems, `CountDownLatch`, `CompletableFuture`, conditional await utilities, or an explicit result interface can fit. Wait conditions must tie to **a meaningful event**, e.g., “order recorded”, not merely “some time passed”.

**Note:** waiting on a signal does not fix race conditions inside production code. If production actually misorders operations or loses updates, a well-synchronized test helps **reproduce the real bug accurately** instead of hiding it behind arbitrary sleeps.

## 5. Third source of non-determinism: shared state and test execution order

The following illustrates a test class sharing `static` state:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SharedStateTest {
    private static final Map<String, Integer> STOCK = new HashMap<>();

    @Test
    void addsStock() {
        STOCK.put("PEN", 5);
        assertEquals(5, STOCK.get("PEN"));
    }

    @Test
    void startsWithNoStock() {
        assertEquals(0, STOCK.getOrDefault("PEN", 0));
    }
}
~~~

If `addsStock()` runs before `startsWithNoStock()` in the same JVM without clearing the map, the second test fails. In the reverse order, both pass. Under parallel execution, `HashMap` is not even thread-safe for concurrent modifications.

This is not “JUnit running tests in the wrong order”. The second test implicitly depends on an **unestablished precondition**: inventory must be empty.

### Creating independent fixtures per test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class IsolatedStateTest {
    private Map<String, Integer> stock;

    @BeforeEach
    void setUp() {
        stock = new HashMap<>();
    }

    @Test
    void addsStock() {
        stock.put("PEN", 5);
        assertEquals(5, stock.get("PEN"));
    }

    @Test
    void startsWithNoStock() {
        assertEquals(0, stock.getOrDefault("PEN", 0));
    }
}
~~~

This example relies on **JUnit Jupiter's default per-method lifecycle**: each test method gets its own instance, and `@BeforeEach` creates a fresh map. If a project switches to `@TestInstance(PER_CLASS)` and runs tests in parallel on one instance, field sharing must be re-examined. What matters is that **each test owns its own fixture**, rather than relying on `clear()` on a `static` structure still shared across tests.

For real databases, isolation usually requires **dedicated schemas or databases**, appropriate transaction rollbacks, uniquely identified data, or verified cleanup routines. For filesystems, use a separate temporary directory per test (such as `@TempDir` in JUnit 5). For network ports, never assume a hardcoded port is always free. For environment variables and `System.setProperty`, remember these are state scoped wider than a single test object.

### Be careful with parallel test execution

Ordering issues are not limited to fixtures. If tests run in parallel and mutate a shared object or resource, results can depend on **interleaving** across threads.

Do not default to **disabling all parallel testing** as a fix. That can suppress symptoms while hiding a state leak or race condition worth fixing. Some resources genuinely require sequential access; mark and isolate **only the scope that truly needs serialization**, and document why.

## 6. Other causes: environment, data, randomness, and external systems

Beyond the main three groups, many tests flake by relying on unstated external conditions:

| Source of variation | Example | How to clarify or control |
| --- | --- | --- |
| **Timezone/locale** | Parsing `01/02/2026` using defaults | Specify `Locale`, `ZoneId`, and supported formats |
| **Collection ordering** | Comparing formatted output dependent on `HashMap` order | Define ordering if contractual; sort before comparing or compare as sets |
| **Test data** | Sharing customer/order IDs with other tests | Own fixtures, independent IDs, verified cleanup |
| **Filesystem** | Hardcoded paths, stale directories, or case sensitivity | Dedicated temp dirs, canonical paths, proper permissions |
| **Randomness** | Generating different data each run without saving seed | Reproducible seeds; save both seed and failing input |
| **Network and external services** | Timeouts, DNS, rate limits, or shifting third-party API data | Fakes/contract tests for logic; isolated integration tests with clear ops conditions |
| **Infrastructure versions** | Differing JDK, DB, library, or JVM configs locally vs. CI | Record versions and reproduce in matching environments |
| **Machine resources** | CPU contention, exhausted pools, full disks | Log resource metrics; investigate timeouts and limits |
| **Caches and initialization order** | Cached entries from prior test altering results | Create fresh caches, clear via safe protocol, or key data uniquely |

### Does a fixed random seed solve everything?

No. For instance, `new Random(12345L)` keeps the sequence produced by that object repeatable under the same algorithm. Yet outcomes can still vary if code also relies on time, thread ordering, external service data, or changes in how many random draws occur.

When property-based testing or fuzzing finds a bug, record the **seed, shrunk input (if supported), tool version, and reproduction command**. The seed is only one part of the evidence record.

### Is a test using real systems always a low-quality flaky test?

No. An integration test calling a real service might fail because the external system genuinely failed to meet **service levels the product is supposed to handle**. That can be a crucial signal about resilience.

What matters is keeping **test intent clear**: if a unit test for monetary formatting depends on the public Internet, that is usually an unnecessary dependency. If a test proves an end-to-end payment workflow, network or partner incidents are environmental realities to observe, classify, and report appropriately.

## 7. Gather evidence before changing anything

When a test flakes, “Failed” or “Passed” alone cannot identify the root cause. Keep an **investigation record** capturing both failures and reruns.

| Field | Why it is needed | Illustrative example |
| --- | --- | --- |
| Test and scenario | Identify exact behavior checked | `CouponValidityTest.invalidAtExactExpiry` |
| Commit/build | Pin exact code executed | SHA or CI run ID |
| Environment | Compare JDK, OS, timezone, locale, dependencies | JDK 17, Linux, UTC |
| Input or seed | Recreate deciding conditions | `expiresAt=...12:00:00Z` |
| Actual vs. expected | See exact deviation | expected=false, actual=true |
| Relevant stack trace/logs | Locate origin | Assertion, timeout, DB error |
| Ordering and execution mode | Spot shared state | Solo vs. suite, sequential vs. parallel |
| Timing and resources | Spot contention and races | Latency, CPU, wait duration |
| Multi-run outcome | Quantify observed instability | 3 failures out of 20 runs |

**Example:** 3 failures in 20 attempts equals a **15% failure rate observed in that sample**. That is not the true failure probability across all environments or future runs; small samples, execution order, and configurations shift outcomes. Recording the count alongside **trial conditions** beats saying “fails sometimes”.

When storing logs, **redact sensitive info**, keeping tokens, passwords, and real customer data out of bug reports. Traces must suffice for reproduction while respecting data security boundaries.

## 8. Systematic investigation workflow

Apply this workflow to an intermittently failing test:

1. **Preserve the first failure.** Save outcomes, stack traces, logs, and CI run IDs before rerunning. Do not keep only the final post-retry result.
2. **Determine scope.** Does failure hit one test, a group, or the whole suite? Only one OS/JDK? Only under parallel runs or load?
3. **Challenge the “same conditions” assumption.** Compare configs, data, timezones, environment variables, dependency versions, test ordering, fixtures, and shared resources.
4. **Reproduce under control.** Run solo, run with suspected neighbor tests, invert order, toggle parallelism, or repeat; vary one major factor per experiment to draw clean conclusions.
5. **Isolate by variance source.** Inspect calls to `now()`, `sleep()`, RNGs, `static` fields, caches, network, filesystem, DB, and unawaited callbacks.
6. **Check if it is a product bug.** If concurrent operations can lose real data or produce wrong business outcomes, fix concurrency logic or contracts—not just the test.
7. **Fix the true cause.** For instance, inject `Clock.fixed`, isolate fixtures, await completion signals, isolate data sources, or add transaction/synchronization safeguards for real behavior.
8. **Verify and document post-fix evidence.** Re-run previously failing scenarios and related suites, noting environment and commands. Continue monitoring if the defect was rare.

Throughout this process, **each rerun should answer a specific question**: “If only test order changes, does the failure vanish?”, “With a fixed clock, do results still fluctuate?”, “With multiple threads, does the failure appear?”

Repeating a test hundreds of times can expose rare bugs, yet **running many times and seeing green** does not prove the root cause was eliminated. Stronger evidence is a hypothesis-driven fix backed by matching before/after observations under controlled conditions.

## 9. Fix the test or fix the product?

A core principle is **never assuming every flake is a test bug**.

| Scenario | Where does the problem lie? | Resolution direction |
| --- | --- | --- |
| Test sleeps 50 ms then checks task completion | Test synchronization | Wait on Future/latch/real signal |
| Test reads current date while expecting a fixed date | Uncontrolled data/clock | Inject `Clock`, pin date and timezone |
| Test A leaves data causing Test B to fail | Shared fixture or state | Isolate data, close resources, clean up at right scope |
| Two concurrent withdrawals push balance negative | Product consistency bug | Protect transaction/synchronization, add regression test |
| Adapter returns unordered data when contract mandates order | Likely product bug | Add `ORDER BY` or sort at the proper boundary |
| Test enforces ordering on an **unordered** collection contract | Wrong test expectation | Compare as set/multiset as appropriate |
| External service times out | Infrastructure, integration, or missing product handling | Classify by SLO/contract and test recovery mechanisms |

In practice, **multiple causes can coexist**. For example, a test may have too short a timeout *while* production code also suffers lock contention causing unacceptable latency. Never stretch timeouts to mask a real performance defect if the product commits to latency bounds.

## 10. Retries, quarantine, and protecting CI trustworthiness

**Retries** help gather evidence, especially for rare failures, yet must never erase failure history. If CI auto-retries, reports should preserve:

- The **first run** outcome.
- Retry count and outcome of each attempt.
- Error type, environment metadata, and log links.
- Root-cause tracking status, not just the final green badge.

**Quarantine** (temporarily removing a test from release-blocking gates) is sometimes necessary when one test blocks all pipelines and is confirmed unreliable. This is a **temporary risk-management measure**, not a fix:

| Governance condition | Responsible execution |
| --- | --- |
| Clear quarantine reason | Record error and flakiness evidence |
| Assigned owner or team | Assign investigation owner |
| Review deadline | Set remediation or reassessment milestone |
| No loss of visibility | Keep running and logging test results non-blockingly if feasible |
| Risk assessment | Never silently drop protection for billing, auth, safety, or critical data |

If an important test is catching a real system race condition, quarantining it can let severe defects escape. Triage risk and secure proper approval before altering quality gates.

**Never “fix” a test by deleting meaningful assertions, changing expected to match wrong actuals, or setting infinite timeouts.** Such edits destroy evidence instead of improving the product.

## 11. Designing stable tests from the start

Several practices prevent common sources of flakiness:

**Set up full state inside each test.** Inputs, fixtures, permissions, data, and clocks must be controlled or explicitly declared. A test should never “accidentally” rely on data left over from an earlier test.

**Limit external dependencies.** Unit tests need clear boundaries with fakes/stubs for I/O where appropriate; integration tests prove adapters and external systems uphold contracts. Don't mock everything, yet don't make a pure formatting function require network access.

**Wait on observable conditions.** For async processing, wait on Futures or completion signals with bounded timeouts and diagnostic messages on expiry.

**Choose unambiguous data.** Use unique IDs, explicit timezones/locales, deterministic ordering when contractual, reproducible seeds, and controlled boundary ranges.

**Manage resource lifecycles.** Close executors, clients, file streams, and transactions, and clean test state at the right scope. In Java, use `try-with-resources` for `AutoCloseable` resources or handle cleanup in `finally`.

**Test behavior rather than incidental details.** If the contract says “list contains A and B” without specifying order, do not assert the exact string `"[A, B]"`. Conversely, if order has business meaning, the test must assert it.

**Design for diagnosability.** Assertions should report meaningful expected/actual values, error logs should carry correlation IDs, timestamps, or seeds when relevant, and failures should point clearly to test, adapter, or real system.

## 12. Case study exercise

Consider a test suite for a minimal order store:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderStoreTest {
    private static final List<String> ORDERS = new ArrayList<>();

    @Test
    void savesOrder() {
        ORDERS.add("ORD-001");
        assertEquals(1, ORDERS.size());
    }

    @Test
    void startsEmpty() {
        assertEquals(0, ORDERS.size());
    }
}
~~~

**Question A.** Which test can fail when execution order changes? Why?

**Question B.** Is adding `ORDERS.clear()` inside `@BeforeEach` safe when tests share a `static` list and run in parallel?

**Question C.** How would you rewrite the suite to remove order dependency while still verifying order storage?

**Question D.** If the test fails only on CI, what minimum evidence will you collect before blaming infrastructure?

### Reference answers

**A.** `startsEmpty()` can fail if `savesOrder()` ran first and the list was not cleared. `savesOrder()` can also fail if leftover data exists from another run in the same JVM. Parallel runs also make unsynchronized `ArrayList` access non-thread-safe.

**B.** No. `@BeforeEach` clearing a shared `static` list can let one test wipe data mid-flight while another test is asserting. It adds new races instead of fixing data ownership.

**C.** Give each test its own `List<String>` or a fresh `OrderStore` instance in its fixture, seeded with that test's exact data. If tests must use a database, provide isolated data/transaction scopes and verified cleanup.

**D.** Record commit, CI run, JDK/OS, timezone/locale, logs and expected–actual assertions, test order, parallel mode, initial data, resource state, and solo vs. suite run outcomes. Only after comparing those conditions can you isolate infrastructure or shared dependencies.

## Key takeaways

**A flaky test is a signal needing investigation, not an exception to ignore.** It may stem from non-deterministic tests, unisolated data or infrastructure, or it may expose **a real concurrency or business-rule defect in the product**.

To keep test evidence trustworthy, control **time, data, ordering, resources, and async completion points**; preserve **traces of the first failure**; verify hypotheses through controlled experiments; and fix the true root cause. **Rerunning to see green does not mean you proved the system works.**
