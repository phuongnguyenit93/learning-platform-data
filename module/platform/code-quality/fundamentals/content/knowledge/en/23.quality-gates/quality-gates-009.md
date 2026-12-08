# Diagnosing, Handling, and Tracking Flaky Checks

A pipeline can run the exact same commit three times and yield three different results: the first run fails a test, the second passes, and the third turns red on a different test. When this happens often, the team loses trust in quality gates. Developers start re-running until green, reviewers struggle to tell whether new failures are real, and real product bugs can get buried in noisy warnings.

A **flaky check** is a check whose outcome changes across runs under conditions expected to be equivalent, even though relevant source code and inputs have not changed. This behavior can originate from tests, builds, execution environments, or external dependencies. One successful re-run does not prove the problem is solved.

This lesson belongs to the **Quality Gates** chapter of **CODE_QUALITY_FUNDAMENTALS**. Aligned with the module goal—understanding the attributes that determine whether source code is **reliable, understandable, and changeable**—this lesson covers how to detect, diagnose, fix, and track flaky checks. The focus is restoring trustworthiness to CI evidence, preserving real defect detection, and managing time-bound exceptions.

## 1. What Is a Flaky Check?

A check is considered flaky when, **given the same change, same input conditions, and same controlled environment**, results sometimes pass and sometimes fail without a relevant change explaining the shift.

Examples:

- A unit test occasionally fails because two tests mutate the same static variable.
- An integration test occasionally times out when a database starts slowly.
- A test relying on the current time fails near midnight.
- A UI check occasionally fails to locate an element depending on render timing.
- A build step occasionally fails to download a dependency due to an unstable registry or network.
- A quality check consuming external API data yields different outputs across runs.

Not every CI failure followed by a passing re-run is flaky. The first run might have used a different commit, stale cache, newly published dependency, recovered service, or changed test data. Determine **which conditions were truly held constant** before concluding flakiness.

### 1.1. Distinguishing Flaky Checks from Other Failure Types

| Phenomenon | Characteristics | Approach |
| --- | --- | --- |
| **Reproducible product bug** | Same conditions consistently yield the same failure | Fix root cause in product code or config |
| **Flaky test** | Test passes sometimes and fails sometimes under equivalent conditions | Investigate non-determinism, shared state, timing, and data |
| **CI environment error** | Runner, network, disk, registry, or infra service has issues | Collect environment logs and fix infrastructure |
| **Unexpected input shift** | Fixture, API, or dependent data changed | Pin contracts/data or update tests per requirements |
| **Build configuration error** | Differing JDK versions, env vars, profiles, or dependencies | Standardize and record configuration |
| **Test without clear oracle** | Expected result relies on unverified assumptions | Clarify spec and expectations before judging stability |
| **Load- or order-sensitive bug** | Has a specific trigger condition, sometimes hard to reproduce | Inspect concurrency, resources, and system state |

A failure appearing only when two requests run concurrently may be a **real timing-dependent bug**, not something to label flaky and ignore. If production can hit the same condition, the test caught a risk that needs fixing.

### 1.2. "Could Not Reproduce" Does Not Mean "Flaky"

A bug might be rare, require special data state, or depend on scheduling. One failed reproduction attempt only tells you **that attempt did not trigger the condition**.

Record:

- Commit and artifact executed.
- Which test or CI step failed.
- Runner, JDK, OS, config, and timestamp.
- Seeds, test ordering, concurrency level if applicable.
- Logs, stack traces, screenshots, or relevant artifacts.
- Environmental differences between the failing and passing runs.

Only then evaluate whether enough evidence exists to classify as flaky or investigate further.

## 2. Why Do Flaky Checks Weaken Quality Gates?

Quality gates use check results to decide whether a change qualifies to merge, release, or deploy. If results are untrustworthy, the gate can make two kinds of errors:

- **False blocks:** good changes held back by random test failures or runner glitches.
- **False passes:** developers re-run until green, ignoring real bugs, or retry configs mask signals.

A gate constantly red from noise trains users to ignore alerts. Eventually, a real security flaw, regression, or valuable test gets dismissed as "just CI again."

### 2.1. Impact on Each Group

| Group | Impact |
| --- | --- |
| Code authors | Waste time re-running, unsure whether their change caused the failure |
| Reviewers | Cannot tell new failures apart from background noise and environment errors |
| CI maintainers | Deal with repeated alerts, re-runs, and backed-up builds |
| Release managers | Unsure whether a pass after retry is trustworthy enough to release |
| Product users | Real bugs slip through once the team gets used to ignoring red signals |

Fixing flaky checks is therefore not merely about making CI less red. The goal is ensuring **every green or red outcome carries clear enough meaning to support decisions**.

## 3. Common Sources of Instability

### 3.1. Dependence on Time and Execution Speed

Tests using `Thread.sleep` to wait for something "likely done" depend heavily on machine load and scheduler timing.

~~~java
@Test
void waitsForBackgroundWork() throws InterruptedException {
    worker.start();
    Thread.sleep(100);
    assertTrue(worker.isFinished());
}
~~~

If the worker finishes in 20 ms, the test passes; if the runner is busy and takes 150 ms, it fails. Raising sleep to 2 seconds reduces failure odds yet slows the suite and **fails to eliminate the underlying race**.

Other signs:

- Waiting a fixed duration instead of waiting for a condition.
- Calling `Instant.now()` or `LocalDate.now()` in date/time boundary tests.
- Comparing timestamps at inappropriate precision.
- Assuming background tasks complete immediately after invocation.
- Timeouts too tight for supported CI environments.

### 3.2. Shared State Across Tests

Tests can be independent when run alone yet collide when run across the full suite:

- Static variables or mutable singletons.
- Mutated system properties or environment variables left unrestored.
- Changed default locale, timezone, or charset.
- One test deleting data another test still uses.
- Unreset global caches.
- Sharing a fixed directory, port, or resource name.

Enabling parallel execution often exposes these bugs. **Disabling parallel execution only hides the trigger** if production runs multithreaded or tests truly need isolation.

### 3.3. Execution Order Dependency

A test may accidentally rely on an earlier test creating data, initializing a singleton, or configuring the system. When runners reorder tests, run one in isolation, or shard suites, results change.

A healthy suite ensures each test:

- Creates the data it needs.
- Sets up explicit state.
- Cleans up resources it owns.
- Depends on no preceding test.
- Yields the same result alone or in the full suite.

### 3.4. Non-Deterministic or Unisolated Data

Common culprits:

- External APIs returning shifting data.
- Databases shared with other users or other tests.
- Fixtures tied to the current date.
- Randomly generated IDs without logging seeds.
- Product data updated concurrently.
- Queries lacking `ORDER BY` while tests assert a fixed list order.

If order is not part of the contract, compare as sets or sort explicitly. If order is required, ensure the data source actually guarantees it.

### 3.5. CI Resources and Environment

A test can fail due to:

- Running out of disk space or inodes.
- Insufficient RAM, CPU contention, or long GC pauses.
- Fixed ports already held by another process.
- Leaked file handles or connections.
- Unready containers or databases.
- Temporarily unreachable registries or dependency proxies.
- Differing JDKs, OSes, timezones, locales, or charsets.
- Corrupted build caches or wrongly reused stale artifacts.

Do not alter product code when evidence clearly points to runner resource exhaustion. Equally, do not blame "infrastructure" if tests leak connections or fail to clean up created resources.

### 3.6. Asynchronous Systems and UIs

UI tests, message queues, and background workers easily flake when assuming a fixed completion moment.

Examples:

- Clicking and immediately querying an element before rendering finishes.
- Sending a message and immediately checking the consumer without completion confirmation.
- Calling an API and assuming caches or read replicas updated instantaneously.
- Retrying without clear deadlines, causing occasional hangs.

The fix is awaiting **meaningful conditions**, with reasonable timeouts and state logging on expiration—never fixed sleeps as synchronization.

## 4. Controlled Diagnostic Process

When encountering an unstable alert, follow a process that preserves evidence.

### Step 1 — Record the Exact Failure

Save commit SHA, job, test name, runner, timestamp, command, configuration, and logs. Preserve seeds or execution order if available. Never log just "CI was red."

### Step 2 — Confirm Identical Inputs

Ensure compared runs share the same commit, dependency lock, fixtures, profiles, and runner class. If inputs differed, differing outputs do not prove flakiness.

### Step 3 — Re-Run with Bounded Repetition

Run a controlled number of repetitions to estimate frequency, preserving every attempt's result rather than stopping at the first pass. Keep repetitions bounded to avoid wasted load or masking active failures.

### Step 4 — Isolate the Test and Compare with Full Suite

Compare:
- Running the test alone.
- Running within its class/package.
- Running the full suite.
- Running in parallel vs. sequentially.
- Running on another runner with matching software config.

If it fails only in the suite, hunt for shared state or ordering dependencies. If it fails only on a specific runner, compare environment and resources.

### Step 5 — Narrow the Trigger Condition

Fix seeds, lock execution order, shrink test sets, enable verbose logging, check timings, or minimize data. Change one factor at a time to identify what alters outcomes.

### Step 6 — Identify Root Cause or Document Unknowns

Classify as test bug, product bug, environment, dependency, data, or insufficient evidence. If unknown, keep investigation open; never mark false positive or "resolved" solely because a re-run passed.

### Step 7 — Fix and Verify Under Failing Conditions

After fixing, re-run:
- Test in isolation.
- Test within suite and relevant orderings.
- Parallel mode if supported.
- Controlled repetitions.
- Integration/CI job on a representative runner.

### Step 8 — Monitor After Closing

Record the fixing commit, evidence, and owner. Watch the same test/job across a representative window or run count; reopen investigation if it recurs.

## 5. Use Data to Reproduce, Not Just "Rerun Until Green"

One passing re-run does not show failure probability dropped. When measuring, log the sequence of outcomes under controlled conditions.

Example report:

| Run | Commit | Runner | Test | Result |
| ---: | --- | --- | --- | --- |
| 1 | `abc123` | `linux-jdk17-a` | `OrderRaceTest` | Fail |
| 2 | `abc123` | `linux-jdk17-a` | `OrderRaceTest` | Pass |
| 3 | `abc123` | `linux-jdk17-a` | `OrderRaceTest` | Fail |
| 4 | `abc123` | `linux-jdk17-a` | `OrderRaceTest` | Pass |
| 5 | `abc123` | `linux-jdk17-a` | `OrderRaceTest` | Fail |

This is **hypothetical data** for illustration. Alternating results across identical commits, environments, and tests strongly signal state or timing issues to investigate.

### 5.1. Record Seeds and Order

For randomized tests, save the seed to recreate the exact inputs. If a framework randomizes test order, save the actual order on failure. Do not save just one master seed if a test uses multiple independent random sources.

### 5.2. Reproduce on Equivalent Runners

"Passes locally" does not refute a CI failure. Local machines may be faster, use different timezones, run a different database, or run sequentially. Reproduce inside containers/runners matching the image, JDK, env vars, and resource limits.

### 5.3. Do Not Over-Interpret a Short Passing Streak

Passing 10 times does not prove zero flakiness. A bug triggered only under heavy load, rare ordering, or specific wall-clock times may simply not have fired yet.

When reporting, state **how many times it ran, under what conditions, and what remains untested**. Never turn "did not reproduce" into "proven stable."

## 6. Java/JUnit 5 Example: Fixing Time Dependencies

A test checking promotion expiration might call the system clock directly:

~~~java
import java.time.LocalDate;

final class Promotion {
    static boolean isActive(LocalDate endDate) {
        return !LocalDate.now().isAfter(endDate);
    }
}
~~~

The test uses a fixed date yet calls `LocalDate.now()`. Running near midnight, timezones or execution timing can flip the outcome.

### 6.1. Inject Clock as a Meaningful Dependency

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

final class Promotion {
    static boolean isActive(LocalDate endDate, Clock clock) {
        Objects.requireNonNull(endDate, "endDate");
        Objects.requireNonNull(clock, "clock");
        return !LocalDate.now(clock).isAfter(endDate);
    }
}
~~~

Testing with a fixed clock:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PromotionTest {
    private static final Clock FIXED_CLOCK = Clock.fixed(
            Instant.parse("2026-11-16T10:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void isActiveOnEndDate() {
        assertTrue(Promotion.isActive(
                LocalDate.of(2026, 11, 16), FIXED_CLOCK));
    }

    @Test
    void isInactiveAfterEndDate() {
        Clock afterEnd = Clock.fixed(
                Instant.parse("2026-11-17T00:00:00Z"),
                ZoneOffset.UTC);

        assertFalse(Promotion.isActive(
                LocalDate.of(2026, 11, 16), afterEnd));
    }
}
~~~

The improvement is that **time becomes a controllable input**, removing the need for tests to run at a lucky moment. In real applications, agree on the business timezone (UTC vs. local zone) and expiration semantics. A fixed clock test does not decide the right timezone policy on its own.

## 7. Java/JUnit 5 Example: Eliminating Shared State Between Tests

A test class holding a mutable static variable:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class SharedEventsFlakyTest {
    private static final List<String> EVENTS = new ArrayList<>();

    @BeforeEach
    void reset() {
        EVENTS.clear();
    }

    @Test
    void recordsCreatedEvent() {
        EVENTS.add("created");
        assertEquals(List.of("created"), EVENTS);
    }

    @Test
    void recordsPaidEvent() {
        EVENTS.add("paid");
        assertEquals(List.of("paid"), EVENTS);
    }
}
~~~

Sequentially, each test passes because `reset` runs before each method. In parallel, one test can `clear` or `add` while the other asserts, yielding non-deterministic results and even `ArrayList` concurrency errors.

### 7.1. Solution: Per-Test State Ownership

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class IsolatedEventsTest {
    @Test
    void recordsCreatedEvent() {
        List<String> events = new ArrayList<>();

        events.add("created");

        assertEquals(List.of("created"), events);
    }

    @Test
    void recordsPaidEvent() {
        List<String> events = new ArrayList<>();

        events.add("paid");

        assertEquals(List.of("paid"), events);
    }
}
~~~

The second version gives each test its own list. In real applications, if state belongs to a service, define state scope and ownership; changing only the test variable will not fix a mutable singleton inside production code.

### 7.2. When Sharing Immutable Fixtures

Immutable fixtures can be shared safely provided tests do not mutate the object or any internal mutable references. When sharing caches, databases, or servers, establish explicit namespaces, transactions, resets, and synchronization.

**Do not disable parallel execution as a default fix.** Disable parallelism only when a framework or resource genuinely cannot be isolated, and attach limits, an owner, and a review plan.

## 8. Example: Condition-Based Async Synchronization Instead of Sleep

Suppose a worker processes a background task and the test must wait for completion. `CountDownLatch` can be used in a small example:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class TaskRunner {
    private final CountDownLatch finished = new CountDownLatch(1);

    void runAsync() {
        Thread worker = new Thread(() -> {
            try {
                // Perform work.
            } finally {
                finished.countDown();
            }
        });
        worker.start();
    }

    boolean awaitFinished(long timeout, TimeUnit unit)
            throws InterruptedException {
        return finished.await(timeout, unit);
    }
}
~~~

The test can wait on the condition with a timeout:

~~~java
@Test
void completesWithinAllowedTime() throws InterruptedException {
    TaskRunner runner = new TaskRunner();

    runner.runAsync();

    assertTrue(runner.awaitFinished(2, TimeUnit.SECONDS));
}
~~~

This is merely a **synchronization illustration**. If the worker produces results or exceptions, propagate them via `Future`, `CompletableFuture`, or a suitable abstraction so tests inspect both success and failure. The timeout keeps tests from hanging forever; it must not mask a worker that might never finish.

## 9. Common Techniques for Stabilizing Tests

| Cause | Remediation Direction |
| --- | --- |
| Real-time dependency | Inject `Clock`, use fixed instants and explicit timezones |
| Sleep for waiting | Await conditions/events/futures with bounded timeouts |
| Uncontrolled randomness | Log seeds, allow seed replay, keep test data small |
| Test ordering | Build isolated fixtures, depend on no prior tests |
| Static/singleton state | Isolate state, reset cleanly, or design stateless objects |
| Shared files/ports | Use temp directories and dynamic ports, clean up post-test |
| Shared database | Separate schemas/namespaces, transactions, or independent fixtures |
| External APIs | Use fakes/stubs in unit tests; separate controlled contract/integration tests |
| Non-deterministic queries | Add `ORDER BY` when order is contracted, or assert unordered when not |
| Unready containers | Health checks or readiness wait strategies |
| Overly tight timeouts | Base on SLOs and runner conditions; generous enough without infinite wait |
| Resource leaks | `try-with-resources`, teardown, and post-failure resource checks |
| Broken build cache | Separate cache keys, verify invalidation, support clean builds |

### 9.1. Use Test Doubles Within the Right Scope

Unit tests should isolate external systems to test logic repeatably. Yet replacing every integration test with mocks blinds the team to database or API contract drift.

A balanced suite may include:

- **Unit tests:** fast, pure data, minimal environment dependencies.
- **Integration tests:** verify adapters, databases, filesystems, and frameworks.
- **Contract tests:** verify compatibility between consumers and providers.
- **End-to-end tests:** a few critical flows through a near-real system.

Do not make every test end-to-end. Give each tier a clear purpose so failures point directly to the right layer.

## 10. Distinguishing Test Bugs, Product Bugs, and Environment Errors

When CI fails, use evidence to classify. A tracking table can list:

| Category | Signals | Evidence to Gather |
| --- | --- | --- |
| **Test defect** | Shared fixtures, weak assertions, sleeps, missing cleanup | Test source, run order, seeds, stack traces |
| **Product defect** | Wrong behavior under valid inputs or real concurrency | Reproducer, app logs, reproduction test |
| **Environment failure** | Runner resource exhaustion, DNS/registry errors, service unavailable | Runner metrics, network logs, container health |
| **Dependency failure** | External provider shifts behavior or flaky downloads | Version locks, changelogs, contracts, responses |
| **Configuration drift** | JDK/profile/locale differs across jobs | Environment variables, build config, image digests |
| **Unknown** | Insufficient data to conclude | Keep gathering evidence, keep status under investigation |

A timeout does not automatically prove a test is flaky. The system might truly breach SLAs or deadlock. If the same condition times out for production users, it is a **product quality signal**.

### 10.1. Do Not Blame the Runner Too Quickly

Slower runners can expose pre-existing race conditions. Raising timeouts might get CI past, yet timing-dependent logic remains unstable. Ask:

- Does the system contract promise completion within that window?
- Is the timeout a test limit or a product SLO?
- Was the runner abnormally resource-starved?
- Was a task blocked or a lock never released?
- Does the bug reproduce under higher load in real environments?

## 11. Retries: Diagnostic Aid or Bug Mask?

Retries help collect evidence or ride out transient infrastructure glitches. However, **retries are not a fix for flaky tests**.

If a test fails first and passes second, the pipeline should record **a failure occurred**. Reporting only green without preserving the failure strips vital data.

### 11.1. When Retries Can Be Reasonable

- Dependency registry suffers transient errors and the job has bounded retry policy.
- External test service has documented transient responses/SLAs.
- Team is measuring instability frequency via controlled repetitions.
- System implements formal retries with deadlines, backoff, and idempotency.

### 11.2. When Retries Mask Problems

- Tests have race conditions.
- Assertions fail due to shared state.
- A failed attempt leaves partial writes or duplicate side effects.
- Retries pass builds without keeping failure history.
- Developers click rerun until green and merge.
- Unbounded retries bloat job times and overload systems.

### 11.3. When Gates Permit Retries, Preserve Initial Results

Example status reporting:

| First Run | Retry Run | Status to Display |
| --- | --- | --- |
| Pass | Not needed | Pass |
| Fail | Pass | **Recovered after retry / flaky signal** |
| Fail | Fail | Failed |
| Timeout | Unable to retry | Infrastructure/unknown per evidence |
| Failed on reproducible regression | Passed due to shifted data | Must not count as resolved |

Final policy depends on risk level. For security, migration, integrity, or release-critical tests, a single failure may need to **block release until investigated**, even if retry passed. For evidenced transient infra steps with safe retries, execution can continue while keeping warnings and metrics.

## 12. Quarantine: Controlled Temporary Isolation

When an unstable test blocks the whole team, **quarantine** may be needed—temporarily moving the test out of the primary blocking gate while continuing to gather evidence. This is containment, not completion.

A quarantined test needs:

- Specific test and module name.
- Rationale backed by failure logs.
- Owning person or team.
- Investigation ticket and exit criteria.
- Start date and review deadline.
- How the test keeps running and reporting outside the gate.
- Residual risk while the gate ignores its result.

### 12.1. Do Not Quarantine Wider Than Necessary

Do not disable an entire package or integration suite if only one test flakes. Quarantine **only the specific test or step**, keeping neighboring tests active.

Avoid quarantining:
- Critical security test groups merely over uninvestigated false alarms.
- Migration tests capable of catching data loss.
- Whole suites after an unidentified failure.
- New tests failing from a newly introduced regression.

Quarantined tests must still run in a separate job or observation mode so signals are not lost.

### 12.2. Quarantines Must Expire

Undated exceptions quickly become permanent config. Review periodically:
- Has the test been fixed?
- Does the ticket still have an owner?
- Has impact level shifted?
- Can it return to the required gate?
- Does a replacement test provide equivalent evidence?

Upon expiration without resolution, escalate or get an authorized decision; never auto-delete quarantines without checking impact, nor auto-renew indefinitely.

## 13. Designing Quality Gates Able to Distinguish Signals

A trustworthy gate defines **which checks are mandatory, which warn, how transient failures are handled, and who decides exceptions**.

Example model:

~~~mermaid
flowchart TD
    A[Pull request / commit] --> B[Build and static checks]
    B --> C[Unit tests]
    C --> D[Integration / contract tests]
    D --> E[Security and policy checks]
    E --> F{All required checks pass?}
    F -- Yes --> G[Qualified per gate]
    F -- No --> H[Classify failure]
    H --> I{Evidenced transient failure?}
    I -- Yes --> J[Bounded retry, preserve history]
    I -- No --> K[Block and investigate]
    J --> L{Outcome after retry}
    L -- Pass --> M[Pass with warning / per policy]
    L -- Fail --> K
    M --> N[Track flaky signal]
~~~

This diagram illustrates decision flow, without prescribing identical job names or labels for every organization.

### 13.1. Required Checks vs. Informational Checks

- **Required:** must pass or have an explicit exception decision before merge/release.
- **Informational:** provides useful signal without directly blocking.
- **Quarantined:** continues running and tracked, excluded from main blocking within documented scope.
- **Skipped / not applicable:** must state reason; never read as pass if the check should have run.

Distinguish **pass**, **skipped**, **not run**, **failed**, and **recovered after retry**. Collapsing all into green strips the dashboard of meaning.

### 13.2. Never Pass When Mandatory Checks Did Not Run

If a build fails before tests launch, "zero test failures" does not mean tests passed. Gates must verify jobs truly executed completely.

A gate should specify:
- Mandatory jobs and trigger conditions.
- When skipping is permitted.
- Wait bounds and timeouts.
- Bounded retries preserving per-attempt outcomes.
- Exception approval authority.
- Handling during CI provider or runner outages.
- Required evidence prior to merge or release.

### 13.3. Never Lower Security Standards Due to Unstable CI

If a security scanner fails to run due to network or config issues, that is **missing verification evidence**, not "no issues found." Release processes must define who decides whether to proceed, what compensating controls apply, and within what scope.

## 14. Tracking Stability with Well-Defined Metrics

You cannot improve what you do not observe. Yet metrics need precise definitions and proper denominators.

| Metric | Interpretation | What to Avoid |
| --- | --- | --- |
| **Flaky test rate** | Share of tests showing at least one inconsistent result in a window | Dividing flaky tests by total runs without stating definition |
| **Failure rate** | Share of runs failing for a test/job | Lumping product, test, and environment failures together |
| **Retry recovery rate** | Share of initial failures passing on retry | Treating recovered as proof of fix |
| **Time to diagnose** | Time from detection to evidence-backed root cause | Counting undocumented wait times |
| **Quarantine age** | Time a test remains isolated | Leaving exceptions open without owners |
| **Gate false-block rate** | Share of gate blocks confirmed unrelated to the change | Labeling false block before investigating |
| **Missed regressions** | Bugs escaping past the gate and caught later | Blaming every production defect on CI |
| **Rerun volume** | Count of re-runs and consumed runner time | Encouraging frequent re-runs to inflate pass rates |

### 14.1. Defining Flaky Test Rate

A test-level definition over a window:

`Flaky test rate = tests with both pass and fail / tests run enough observations`

A run-level alternative:

`Flaky run rate = runs classified as flaky / total runs`

The two metrics answer different questions. When reporting, state **counting unit, window, minimum repetitions, and classification rules**. A test run once lacks data to evaluate stability this way.

### 14.2. Track by Root-Cause Category

Failures can be categorized as:
- Test state/concurrency.
- Timing/timeouts.
- Data/fixtures.
- Dependencies/network.
- Runner/resources.
- Configuration/build.
- Product regressions.
- Unknown.

Tracking rising categories directs investment wisely. If most failures stem from runners running out of disk, refactoring unit tests will not fix the main problem.

### 14.3. Metrics Are Not Individual Performance KPIs

Never use flaky test counts to rank who writes or fixes the most tests. Instability stems from system design, infrastructure, and external contracts. The goal is **reducing cost and risk for the whole team**, not incentivizing hiding failures or dodging critical tests.

## 15. Logging a Flaky Check Incident

A useful ticket follows a structure like:

~~~markdown
### FLAKY-009 — <test or check name>

Status: Detected / Investigating / Contained / Fixed / Monitoring / Closed
Owner:
Detected date and review date:

Scope:
- Repository, commit, job, test name:
- Runner, image, JDK/OS, configuration:
- Run count, pass/fail counts, order, and seeds:

Evidence:
- Logs/stack trace/artifacts:
- Reproduction conditions:
- Differences between passing and failing runs:
- Isolated, suite, parallel, and alternate runner behavior:

Classification:
- Test / product / environment / dependency / config / unknown:
- Confirmed root cause or hypothesis:

Impact:
- How many times the gate was blocked:
- Runner/review time consumed:
- Risk if temporarily quarantined:

Remediation:
- Specific change:
- Tests or checks used to verify:
- Bounded retry/quarantine and rationale:

Monitoring:
- Metric and observation window:
- Criteria to restore to required gate:
- Quarantine expiration date:
- Owner sign-off to close:
~~~

Not every isolated runner blip needs a lengthy ticket. However, any test repeatedly re-run or quarantined needs **history and an accountable owner** so it is not forgotten.

## 16. Example Retry and Quarantine Policy

The YAML below illustrates policy concepts only, not syntax for a specific CI provider:

~~~yaml
qualityGate:
  required:
    - compile
    - unit-tests
    - security-scan

  retry:
    maxAttempts: 2
    preserveFirstFailure: true
    recoveredResult: "pass-with-flaky-warning"

  quarantine:
    scope: "single-test"
    requireOwner: true
    requireIssue: true
    expiryDays: 14
    runSeparately: true

  release:
    missingRequiredCheck: "block"
    securityScanUnavailable: "manual-risk-decision"
~~~

The values `2` and `14` are examples, not standard thresholds. Teams decide based on test criticality, run cost, and release risk. Safety- or data-critical checks may require stricter policies.

A configuration has value only when backed by **actual enforcement**. Writing YAML docs that CI neither reads nor enforces creates no quality gate.

## 17. Process for Restoring a Test to the Required Gate

Quarantine does not end when a test is "fixed locally." Require evidence:

1. **Identified cause:** e.g., shared static state or wall-clock dependency.
2. **Root-cause fix:** not just raising sleeps or retries.
3. **Isolated test:** passes stably when run alone.
4. **In-suite test:** order-independent.
5. **Parallel execution:** verified if system and CI support parallelism.
6. **Controlled repetition:** multiple runs across representative commits and environments; results saved.
7. **Integration:** jobs, fixtures, containers, and cleanup behave as expected.
8. **Monitoring:** zero failures from the same cause over the chosen window.
9. **Gate review:** owner approves restoring to required checks and removing quarantine.

No repetition count guarantees zero future flakiness absolutely. Choose counts and criteria by **risk level and prior failure frequency**, while stating evidence limits.

## 18. Common Pitfalls

**"CI failed then passed on rerun, so we can merge."** Not automatically. Preserve the failure, classify it, and follow gate policy; shifted data or timing could be hiding a real regression.

**"Increasing sleep fixes flaky tests."** Usually only lengthens runtime and lowers failure probability. Synchronize on meaningful conditions or events.

**"Disabling parallel execution is a permanent fix."** It hides shared state and weakens race detection. Use only with rationale, scope, and a review plan.

**"Quarantine means deleting the test."** No. Tests keep running and tracked outside the gate with owners, issues, and expirations.

**"A flaky test must mean the test is wrong."** No. Tests often reveal real concurrency or timing bugs in product code.

**"Runners are slow so raise every timeout."** Large timeouts can mask deadlocks, resource leaks, and SLO breaches. Find causes and set grounded deadlines.

**"No error log means no problem."** Missing logs just hinder diagnosis. Improve observability and retain adequate artifacts.

**"100 straight passes proves absolute stability."** No. You can only report 100 observed passes under documented conditions.

**"Every unit test must mock everything."** No. Over-mocking prevents testing integration contracts; pick the right test tier.

**"Retry recovered equals a normal pass."** Never erase failure history. Keep recovered status and flaky metrics.

**"Quarantining security scans when external services fail is safe."** No. Unexecuted required checks mean missing evidence; apply authorized risk decisions and compensating controls.

**"Low flaky rates can be ignored."** A rarely failing test guarding migrations or authorization can carry massive consequences. Prioritize by impact, not just frequency.

## 19. Practice Exercises

### Scenario A — Test Fails Only in Full Suite

A unit test passes 50 times alone, yet occasionally fails in the full suite. It stores an event list in a static variable.

**Question:** what should you check first?

**Hint:** check execution order and parallel mode, which tests access static state, fixture lifecycles, and cleanup. Isolate state per test; do not merely disable parallelism and close the issue.

### Scenario B — Test Times Out on CI Runners

An integration test waits 5 seconds for the database. Local always passes; CI sometimes times out; logs show the container is still starting.

**Question:** fix the test or infrastructure?

**Hint:** check container health/readiness, runner resources, and startup time. Use a readiness-based wait strategy with a sensible deadline, not fixed sleeps. If runners are overloaded, collect separate infra evidence.

### Scenario C — Rerun Masks Regression

A payment test fails first due to a duplicate transaction, then passes on retry because input data was already processed and state changed.

**Question:** should the gate pass after retry?

**Hint:** never treat the pass as proof the bug vanished. Inspect idempotency, fixture isolation, and post-failure state; tests must create fresh data or reset properly. Duplicate transactions can be severe product bugs.

### Scenario D — Test Relies on Current Date

A test checks whether a promotion expires today. It sometimes fails on UTC runners and sometimes passes on local developer timezones.

**Question:** what should be done?

**Hint:** pass `Clock` and business timezone as explicit inputs, use fixed instants in tests, and test day boundaries. Never change runner system dates to turn tests green.

### Scenario E — Security Scan Fails to Launch

The security scan job is skipped because a service token expired. The overall pipeline shows green because the job was marked skipped.

**Question:** can the quality gate count as passed?

**Hint:** not if the scan is required. Distinguish skipped from pass, restore credentials, and re-run; if a release exception is needed, require an approved risk decision and compensating controls.

### Scenario F — Test Quarantined for Three Months

A UI test sits quarantined on an old ticket with no owner left. Every release, it still runs in a non-blocking job and fails occasionally.

**Question:** what needs to happen?

**Hint:** assign an owner, confirm whether it still guards a critical flow, find root cause, and set a review deadline. If no longer valuable, replace with a stable test providing equivalent evidence before retiring; never leave exceptions indefinite.

### Scenario G — Raising Timeout Made Tests More Stable

After raising timeout from 2 to 60 seconds, failure rates dropped, yet the pipeline lengthened and several tests hang near a minute.

**Question:** can this be considered a complete fix?

**Hint:** not yet. Find which completion condition slowed down, whether deadlocks or resource leaks exist, or whether runners are overloaded. Use condition waits and contract-aligned deadlines; monitor both duration and failure rate.

## 20. Operational Checklist for Flaky Checks

### When a Check Fails

- **Inputs:** are commit, artifact, dependencies, and fixtures identical to the comparison run?
- **Environment:** what are runner, image, JDK, OS, timezone, locale, and resources?
- **Evidence:** do logs, stack traces, screenshots, seeds, order, and timestamps exist?
- **Scope:** how does the test behave alone, in suite, in parallel, and on equivalent runners?
- **Classification:** test defect, product defect, environment, dependency, config, or unknown?
- **Reproduction:** are repetitions bounded and per-run outcomes preserved?

### When Fixing

- **Root cause:** does the fix address root causes rather than merely raising sleep/timeout/retry?
- **Isolation:** are state, fixtures, files, ports, databases, and caches managed?
- **Synchronization:** does the test wait on conditions/events/futures with bounded timeouts?
- **Correctness:** are expectations derived from specs, testing errors and boundaries?
- **Scope:** have related tests and formerly failing conditions been re-run?

### When Using Quarantine or Retry

- **Scope:** is only the necessary test/check isolated?
- **Owner:** is a team or person accountable?
- **Deadline:** are there an expiration date and review milestone?
- **Observation:** does the test continue running with saved results?
- **Retry:** bounded, preserving initial failure, and hiding no side effects?
- **Gate:** are skipped, recovered, quarantined, and pass distinct?

### When Closing the Incident

- **Evidence:** fixing commit, repetition outcomes, full suite, and representative environments exist?
- **Monitoring:** do metrics confirm decline over a suitable window?
- **Gate restoration:** has the test returned to required checks once justified?
- **Documentation:** are root cause, limits, and lessons searchable?
- **Recurrence prevention:** are shared configs or guidelines updated if needed?

## 21. Conclusion

**A check is valuable only when the team can trust what its result means.** When a test alternates between pass and fail, do not stop at re-running; capture conditions, collect evidence, distinguish test bugs from product bugs and environment errors, and fix root causes.

Bounded retries and quarantine can keep workflows moving during investigation, provided history, owners, and review dates remain intact. Quality gates must clearly distinguish pass, fail, skipped, and recovered so missing evidence never turns into a green signal.

In **CODE_QUALITY_FUNDAMENTALS**, diagnosing, handling, and tracking flaky checks makes development **more reliable by catching real bugs, more understandable through clear statuses and root causes, and more changeable because every exception has scope, ownership, and exit criteria**.
