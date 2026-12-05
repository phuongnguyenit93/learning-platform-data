# Bounded Flaky Test Retries with Alerts

## 1. The Goal of CI Retries: Gathering Evidence, Not Hiding Failures

A Spring Modulith `@ApplicationModuleTest` can fail intermittently due to async listeners, shared `ApplicationContext` instances, slow Testcontainers startup, uncleaned test data, or an assertion relying on `Thread.sleep(...)`. When someone clicks **Re-run failed jobs**, the test sometimes passes. Yet "green after a rerun" does not prove the architectural or behavioral contract holds: it may just be an unfixed race condition.

This topic belongs to the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The overarching goal of the module is verifying Spring Modulith boundaries via `ApplicationModules`, testing `@ApplicationModuleTest`, events, databases, and integrations; here we focus specifically on **organizing bounded retries and alerts in CI** so those gates are never weakened.

A sound retry strategy serves two functions:

1. **Diagnosis:** identifying tests whose outcomes can flip when re-run in a nearly identical environment.
2. **Gate protection:** preventing an initial failure from turning into a "clean pass" solely because a rerun succeeded.

Four states must be separated:

| Outcome | Term in This Lesson | Meaning | CI Decision |
| --- | --- | --- | --- |
| PASS on first attempt | `CLEAN` | No error observed in this run | PASS |
| FAIL first, PASS after retry | `PASSED_AFTER_RETRY` | **Instability signal**; root cause (test or infra) not yet determined | FAIL gate + alert |
| FAIL on every attempt | `FAILED_AFTER_LIMIT` | Unrecovered within budget; may be deterministic or persistently flaky | FAIL gate + alert |
| Failed before tests executed | `INFRA_FAILURE` | E.g., checkout, compile, dependency resolution, runner/storage failure | FAIL gate; investigate infra, don't auto-label test flaky |

**Do not over-interpret:** a test passing on the first try can still be rarely flaky; failing all three times does not prove a failure is deterministic. Only a FAIL→PASS sequence is direct observational evidence of **unstable outcomes within the same test run**, and it still doesn't identify the root cause by itself.

## 2. Retry Budget Conventions and Permitted Retry Conditions

Define an explicit budget for the illustrative pipeline:

| Parameter | Example Policy |
| --- | --- |
| Initial run | 1 |
| Max retries | 2 |
| Max total attempts | **3** |
| Scope | Test suite selected as gate; never auto-retry deployments/production side effects |
| Job time limit | 30 minutes, inclusive of all attempts |
| When PASS after retry | Record `PASSED_AFTER_RETRY`, **gate still FAILS**, alert owner |
| When all 3 attempts FAIL | Record `FAILED_AFTER_LIMIT`, **gate FAILS**, require investigation |
| Evidence | Logs, exit code, and JUnit XML **separate per attempt** |
| Remediation | Fix race/isolation/timing; remove retries or narrow scope once data suffices |

The number **2 retries** is an illustrative budget choice to cap cost; it is not a mandatory default of Spring Modulith, Gradle, or GitHub Actions. Adjust based on suite duration and severity.

### What Must Never Be Blindly Retried

- **Compile errors**, architectural violations from `ApplicationModules.verify()`, or incompatible schemas: rerunning won't fix the code.
- **Definitely broken inputs or fixtures**: test data will stay wrong; fix the test/fixture.
- **Commands causing side effects on shared/production environments**: retries can resend emails, duplicate payments, or mutate data repeatedly.
- **Integration tests lacking reset/cleanup**: subsequent attempts lack the same preconditions, making results incomparable.
- **Multi-layer retries in one job**: GitHub Actions job retries, Gradle Test Retry plugins, and HTTP client retries stacked together multiply attempts.

**Pick a single owner for CI retries.** The workflow in section 6 reruns the entire `test` task up to 2 times. If you already use a Gradle plugin retrying individual failed tests, calculate the real total budget and avoid enabling both accidentally. For very large suites, a plugin retrying **only failed tests** is more optimal; regardless of tooling, the `fail on passed after retry` rule and evidence preservation remain unchanged.

## 3. Locating Flaky Failures in Spring Modulith Without Mixing Them with Contract Violations

Each test group has a different degree of determinism:

| Group | Verification Example | Common Flaky Symptom | Handling Before Retrying |
| --- | --- | --- | --- |
| Architecture | `ApplicationModules.of(...).verify()` | Rarely a race; errors are usually deterministic | No separate retry policy needed; fix dependencies |
| Module behavior | `@ApplicationModuleTest` + `PublishedEvents` | Bean overrides/test state or polluted context cache | Isolate state, verify mock resets/context |
| Async events | `@ApplicationModuleListener`, `@TransactionalEventListener` | Assertion runs before listener or before commit | Bounded condition wait, real commit |
| JPA | Repositories, `@Transactional`, flush/commit | Data leaks across tests, wrong rollback assumptions | Per-test fixtures, clear transaction boundaries |
| Testcontainers | PostgreSQL/Kafka | Ports/lifecycle, container not ready, startup timeout | Wait for proper readiness, consistent lifecycle |
| External adapters | Kafka/HTTP | Broker ack or response arrives late | Check result/ack, timeouts, and isolation |
| Parallel tests | Shared keys/clocks/ports | Two tests collide on shared state | Namespace test data, separate fixtures, or limit parallelism |

### Distinguishing Real Bugs from Test Races

If `OrderPlaced` must be **published synchronously inside the module**, assert `PublishedEvents` directly in the module test. If the contract says an **external listener handles it post-commit**, test it in an integration test with appropriate transactions, listeners, and storage. Cramming everything into one test with `sleep(100)` easily creates artificial flakiness.

Before labeling a failure "flaky", capture: test class/method, stack trace, JUnit XML, attempt index, runner image, Java/Gradle version, profile, test seed if any, container logs, and commit/ack timestamps. Without evidence, retries only add noise.

## 4. Java/JUnit Example: Verifying Deterministic Publication Without Sleep

This example models an `orders` module responsible only for publishing a domain event. It **does not** promise that an async listener or Kafka received the message.

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId) {
}
```

```java
// src/main/java/com/example/shop/orders/PlaceOrderService.java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class PlaceOrderService {

    private final ApplicationEventPublisher events;

    public PlaceOrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void place(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "orderId must not be blank");
        }

        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

A **timing-independent** test:

```java
// src/test/java/com/example/shop/orders/PlaceOrderModuleTest.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
class PlaceOrderModuleTest {

    @Autowired
    PlaceOrderService orders;

    @Test
    void publishesExactEvent(PublishedEvents events) {
        orders.place("ORD-101");

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(e ->
                assertThat(e.orderId())
                    .isEqualTo("ORD-101"));
    }

    @Test
    void invalidInputDoesNotPublish(PublishedEvents events) {
        assertThatThrownBy(() -> orders.place(""))
            .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
    }
}
```

**Why does this test need no retries to "wait for the event"?** `PublishedEvents` observes events published within the Spring context. Since `PlaceOrderService.place` calls `publishEvent` synchronously here, the assertion immediately verifies the emitted event, matching the contract under test. If this test suddenly flakes, investigate context/test state; never add `Thread.sleep(...)` to paper over bugs.

### Counter-Example: Wrong-Layer Assertion

```java
// Anti-pattern in a test with an async listener.
orders.place("ORD-101");
Thread.sleep(100);
assertThat(notificationRepository.count()).isEqualTo(1);
```

This snippet is flawed in three ways:

1. **100 ms is no guarantee** the listener will finish on a CI runner.
2. `notificationRepository.count()` can be polluted by records from previous tests.
3. `orders.place(...)` above has no transaction; if the listener uses `AFTER_COMMIT`, it may never run as expected.

Do not bump the sleep to 1 or 5 seconds and consider the flake fixed; it is both slow and fails to prove the right condition.

## 5. For Post-Commit Listeners: Awaiting the Right State and Isolating Transactions

If the contract genuinely requires `notifications` to handle `OrderPlaced` **after commit**, write a separate integration test:

```java
// Integration skeleton: requires configured @SpringBootTest, TransactionTemplate,
// publisher, notificationRepository, and Awaitility.
@Test
void storesNotificationAfterCommittedEvent() {
    transactions.executeWithoutResult(status ->
        publisher.publishEvent(new OrderPlaced("ORD-IT-101")));

    await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
            assertThat(notificationRepository
                .findAllByOrderId("ORD-IT-101"))
                .hasSize(1));
}
```

**This is a fragment, not a standalone test:** `transactions` is a `TransactionTemplate` with the right transaction manager; `publisher` is `ApplicationEventPublisher`; `notificationRepository` is backed by a real implementation; `await()` comes from Awaitility. The context needs the production listener, persistence, and compatible dependencies. The test method/class **must not carry an outer Spring Test-managed `@Transactional`** when expecting `TransactionTemplate` to actually commit, unless transaction propagation/alternative techniques are explicitly used.

Another test must verify rollback produces no side effects. With transactional listeners, seeing an event in `PublishedEvents` before rollback **does not prove the listener ran**; observe the DB/outbound fake after rollback for a bounded window or signal, and enforce isolation to avoid false positives.

### Rules for Stabilizing Async Tests

- Wait on a **business condition** (DB row, completed status, message acknowledgement) instead of sleeping a fixed interval.
- Enforce a finite timeout and clear assertion messages; `await()` must never wait indefinitely.
- Use distinct IDs/namespaces per test (e.g., `ORD-IT-101` only when fixtures are cleaned/isolated).
- Avoid running tests sharing database state in parallel without locking/isolation.
- Ensure the source transaction commits/rolls back per contract.
- With Testcontainers, keep readiness checks and lifecycles consistent; never introduce races by reusing endpoints of stopped containers.
- When `@ApplicationModuleTest` loads only the target module, a listener in another module may **not be in the context**; use the right integration scope instead of waiting on an absent listener.

**Desired outcome:** fix observability and fixtures so tests are deterministic. CI retries remain useful to spot remaining intermittent regressions, never as a substitute for these fixes.

## 6. GitHub Actions: Up to Two Retries, Still Failing When Only Passing on Retry

The workflow below intentionally **uses no extra retry plugin**. It runs `./gradlew test` once, and on failure retries **at most twice** with the exact same source and runner; each attempt stores separate logs and JUnit XML. It classifies the outcome, **FAILS the gate** even when succeeding on attempt 2 or 3, and emits alerts.

Note: this is a **whole-task retry** strategy—transparent, though costlier than retrying only failed tests. Suitable for understanding the policy and small suites; for large suites, substitute a version-pinned Gradle Test Retry plugin with equivalent configuration. Never enable both retry layers simultaneously.

```yaml
# Example .github/workflows/modulith-test-gate.yml
name: Modulith test quality gate

on:
  pull_request:
  workflow_dispatch:

jobs:
  modulith-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: gradle

      - name: Compile tests (do not retry compile errors)
        run: ./gradlew --no-daemon testClasses

      - name: Test with bounded rerun (1 + max 2)
        id: tests
        shell: bash
        run: |
          pass_at=0
          mkdir -p "$RUNNER_TEMP/modulith-attempts"

          for attempt in 1 2 3; do
            dir="$RUNNER_TEMP/modulith-attempts/attempt-$attempt"
            mkdir -p "$dir"

            echo "::group::Gradle test attempt $attempt/3"
            if ./gradlew --no-daemon --rerun-tasks test \
                > "$dir/console.log" 2>&1; then
              result=0
            else
              result=$?
            fi

            tail -n 60 "$dir/console.log"
            echo "::endgroup::"

            # Save XML before the next attempt overwrites it.
            find . -type f \
              -path '*/build/test-results/test/*.xml' \
              -exec cp --parents {} "$dir/" \;

            printf 'attempt=%s exit_code=%s\n' \
              "$attempt" "$result" \
              > "$dir/outcome.txt"

            if [ "$result" -eq 0 ]; then
              pass_at=$attempt
              break
            fi
          done

          if [ "$pass_at" -eq 1 ]; then
            classification=CLEAN
          elif [ "$pass_at" -gt 1 ]; then
            classification=PASSED_AFTER_RETRY
          else
            classification=FAILED_AFTER_LIMIT
          fi

          echo "classification=$classification" >> "$GITHUB_OUTPUT"
          echo "pass_at=$pass_at" >> "$GITHUB_OUTPUT"

          # Policy: passing only after retry is still insufficient to merge.
          [ "$classification" = CLEAN ]

      - name: Annotate unstable or failed gate
        if: ${{ always() && steps.tests.outputs.classification != '' && steps.tests.outputs.classification != 'CLEAN' }}
        env:
          CLASSIFICATION: ${{ steps.tests.outputs.classification }}
          PASS_AT: ${{ steps.tests.outputs.pass_at }}
        shell: bash
        run: |
          echo "::warning title=Modulith test instability::$CLASSIFICATION (pass_at=$PASS_AT). See per-attempt artifacts."
          {
            echo "## Modulith test quality gate"
            echo "- Status: **$CLASSIFICATION**"
            echo "- First passing attempt: **$PASS_AT** (0 = none)"
            echo "- Action: investigate the first failure; do not merge."
          } >> "$GITHUB_STEP_SUMMARY"

      - name: Upload all attempt evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: modulith-test-attempts
          path: ${{ runner.temp }}/modulith-attempts/
          if-no-files-found: warn
          retention-days: 7
```

### Exact Behavior Explained

- `testClasses` is a **non-retried** gate: missing classes/imports/dependencies are never dressed up as flaky tests.
- `--rerun-tasks` forces Gradle to re-execute tests rather than reusing cached/up-to-date results; note it may rerun dependent tasks and increase cost.
- `pass_at=1` → `CLEAN`, exits 0.
- `pass_at=2` or `3` → `PASSED_AFTER_RETRY`, **step exits 1** despite the final green attempt. This is a gate-enforced alert.
- No attempt green → `FAILED_AFTER_LIMIT`, exits 1.
- `if: always()` ensures alerts and artifact uploads still execute after the test step fails. The alert condition requires `classification` to be non-empty so checkout/compile failures aren't mislabeled as flaky.
- Each attempt's `console.log`, `outcome.txt`, and XML files are copied **before the next rerun**, since Gradle's report paths get overwritten.
- `::warning` is a **GitHub Actions annotation**, not a Slack/PagerDuty alert. A failing required check is what actually blocks merges when branch protection is enabled.

### Implementation Limitations

1. Workflow targets **Ubuntu/Bash** runners with `find` and GNU `cp --parents`; do not copy verbatim to PowerShell/Windows.
2. `build/test-results/test` is the default for Gradle's `test` task; custom tasks like `integrationTest` require separate artifact paths/commands.
3. Reruns **do not magically reset environments**: if tests write to DBs/brokers, per-attempt fixtures or cleanups are needed.
4. The 30-minute job timeout covers compile, 3 test passes, and upload; tune to actual runtime.
5. GitHub Actions/Java/Gradle versions should be pinned and updated per organizational supply-chain policy; examples do not guarantee fit for every repo.
6. If Gradle fails due to compile/task configuration within an attempt, `FAILED_AFTER_LIMIT` only means **the test task didn't pass**, not the cause. Inspect logs/JUnit XML before labeling anything flaky.

## 7. Alerts Must Be Classifiable and Have Clear Ownership

A retry policy saying "Retry 2 times" with nobody receiving the signal quickly turns into technical debt. At minimum, CI must expose:

| Field | Example | Why It Is Needed |
| --- | --- | --- |
| Run/commit | GitHub run URL, SHA | Shows which change triggered the failure |
| Test identity | `OrderEventIntegrationTest.afterCommit` | Identifies the right owner |
| Attempt history | FAIL → PASS or FAIL → FAIL → FAIL | Prevents losing intermittent traces |
| Classification | `PASSED_AFTER_RETRY` / `FAILED_AFTER_LIMIT` | Routes triage properly |
| Failure signature | First exception type/message | Separates timing issues from business regressions |
| Environment | JDK/Gradle, profile, DB/broker versions | Reproduces the incident |
| Evidence | Console, XML, container logs | Enables investigation over guessing |
| Owner/action | Owning module team, issue, and due date | Prevents flakes from living forever |

The section 6 workflow delivers **a failed check, annotation, summary, and artifacts**. If your organization routes alerts to Slack/Teams/PagerDuty, connect notifications from trusted workflows or CI integrations per security policy. Never pass webhook secrets into untrusted fork PRs and never log tokens.

### How to Handle Each State

- **`CLEAN`:** let the gate pass; keep tracking trends since one clean run doesn't prove zero flakiness.
- **`PASSED_AFTER_RETRY`:** fail the gate, file an issue or notify the owner; compare attempt 1 logs with the passing attempt to spot races/fixture leaks.
- **`FAILED_AFTER_LIMIT`:** fail the gate, never auto-retry a fourth time; read the first failure and determine whether it's a real regression, infra failure, or persistent flake.
- **`INFRA_FAILURE`:** if checkout/compile/test runner never started, emit an infrastructure alert; never inflate "flaky test" stats.

**Alerts are more than yellow lines in logs.** With required CI checks, reviewers see a failing job, complete artifacts, and an accountable owner. Never attach `continue-on-error: true` to the main gate so PRs quietly merge as usual.

## 8. Verifying Retry and Alert Mechanics with Controlled Probes

Don't trust a workflow just because the YAML looks right. Test **all three branches of the algorithm** without waiting for a real flaky test to strike randomly.

### 8.1. CLEAN Branch

With probes disabled, run the workflow on a clean branch:

- `testClasses` PASSES;
- Gradle `test` attempt 1 PASSES;
- Outputs `classification=CLEAN` and `pass_at=1`;
- Job PASSES with no instability annotations;
- Attempt 1 artifact contains `console.log`/`outcome.txt` and JUnit XML if tests exist.

### 8.2. PASSED_AFTER_RETRY Branch Using a JUnit Probe

A JUnit 5 test that **only runs when an environment variable is explicitly enabled** can intentionally fail once and pass next time. This is a **CI policy test**, never to be left enabled in the regular suite.

```java
// src/test/java/com/example/shop/ci/RetryGateProbeTest.java
package com.example.shop.ci;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

import static org.junit.jupiter.api.Assertions.fail;

class RetryGateProbeTest {

    @Test
    @EnabledIfEnvironmentVariable(
        named = "CI_RETRY_PROBE", matches = "true")
    void failsOnceThenPassesOnNextGradleInvocation()
            throws Exception {

        String runnerTemp = System.getenv("RUNNER_TEMP");
        String runId = System.getenv("GITHUB_RUN_ID");

        if (runnerTemp == null || runId == null) {
            fail("Probe requires an isolated GitHub runner");
        }

        Path marker = Path.of(
            runnerTemp,
            "retry-probe-" + runId + ".marker");

        if (Files.notExists(marker)) {
            Files.createFile(marker);
            fail("Intentional first-attempt failure");
        }
    }
}
```

This is an **optional probe test for learning and validating the workflow**, not a required task file. The test uses `RUNNER_TEMP` outside the source tree and `GITHUB_RUN_ID` to avoid collisions across workflow runs; within one job, the marker persists across Gradle invocations.

Controlled test steps on a **temporary branch**:

1. Add the probe test in the proper test source package structure.
2. Only on the `Test with bounded rerun` step, set `CI_RETRY_PROBE=true`; never enable globally across pipelines.
3. Ensure no marker exists when the run starts.
4. Attempt 1 fails and writes the marker; attempt 2 passes.
5. Verify `classification=PASSED_AFTER_RETRY`, `pass_at=2`, job **FAILS**, warning annotation appears, and artifacts exist for both attempts.
6. Remove the probe/flag after testing; never use it to "generate flaky stats" in real CI.

**Limitation:** the probe simulates Gradle reruns inside **the same GitHub job** with a persistent temp filesystem. It does not simulate listener races, broker timeouts, or container flakiness. It strictly tests policy/observability.

### 8.3. FAILED_AFTER_LIMIT Branch

On an experimental branch **not meant for production merge**, change the probe to `fail("intentional permanent failure")` on every attempt (still opt-in). Expected:

- Exactly three attempts run;
- `classification=FAILED_AFTER_LIMIT`, `pass_at=0`;
- No fourth attempt;
- CI gate FAILS, annotation/summary appear;
- Artifacts contain logs/XML for all three attempts.

**Policy test pass criterion:** an intentionally failing test branch is considered successful if the system alerts and keeps the gate red as designed—not "green test suite".

## 9. Preserving Evidence, Measuring Trends, and Fixing Root Causes

When a test passes only after retry, the top priority is that **the initial failure is never overwritten or hidden from the UI**.

### Record for Each Detected Instability

```text
Flaky investigation record
- Test: notifications.OrderEventIntegrationTest#afterCommit
- Commit/run: <SHA and CI run URL>
- Attempts: 1 FAIL, 2 PASS
- First exception: AssertionError: expected notification row
- Event ID / order ID: test-specific identifier
- Transaction: committed? yes/no (from logs)
- Context: module test or full integration?
- Infra: Testcontainers readiness, broker ack, DB version
- Owner: notifications team
- Hypothesis: async listener processed after assertion
- Fix: await persisted state; isolate fixture
- Verification: N independent runs + required CI gate PASS
```

Logs and JUnit XML from attempts 1 and 2 are investigative data; never put passwords, access tokens, or PII-bearing payloads into artifacts. The 7-day retention in the workflow is only illustrative; follow organizational policy.

### Measure by Test Identity, Not Just by Job

A dashboard can track:

- `flaky_candidate_count`: occurrences of FAIL→PASS by test identity.
- `flaky_rate`: runs showing instability divided by total runs of that test.
- `time_to_fix` and open issue count.
- `timeout_count` by test class/module.
- `test_duration_p95` to detect overly tight waits.
- `retry_cpu_minutes` to track cost.
- `quarantined_test_count` and age of each quarantine.

**Avoid misinterpretation:** `PASSED_AFTER_RETRY` in the example workflow applies to the whole test task, not automatically identifying which test method flaked. To measure per-method, parse per-attempt JUnit XML/logs or use a test-retry tool reporting per-test outcomes; never claim per-test metrics without extracting the data.

### Time-Bounded Quarantine Policy

If a noisy integration test disrupts multiple teams, it can move to a separate lane **with an owner, issue, and deadline**. However:

- Never delete a test without replacement evidence for its contract.
- Never `@Disabled` indefinitely on critical architecture/transaction/idempotency gates.
- If a high-risk contract leaves the PR lane, a mandatory pre-release gate is still required.
- Never let `failOnPassedAfterRetry=false` or `continue-on-error` become a permanent workaround.
- After fixing, run enough repetitions to confirm stability, then remove the quarantine/retry exception.

**The long-term goal is reducing flaky tests, not raising the retry budget over time.**

## 10. Hands-on Exercises and Definition of Done

### Exercise A — Classifying Outcomes

A pipeline runs `./gradlew test` with up to three total attempts:

| Attempt 1 | Attempt 2 | Attempt 3 | Classification | Gate |
| --- | --- | --- | --- | --- |
| PASS | Not run | Not run | `CLEAN` | PASS |
| FAIL | PASS | Not run | `PASSED_AFTER_RETRY` | **FAIL** + alert |
| FAIL | FAIL | PASS | `PASSED_AFTER_RETRY` | **FAIL** + alert |
| FAIL | FAIL | FAIL | `FAILED_AFTER_LIMIT` | **FAIL** + alert |

**Question:** if attempt 1 FAILS because `ApplicationModules.verify()` detected an illegal cross-module import, should attempt 2 PASSING count as "architecture fixed"?  
**Answer:** No. Check which tasks/tests actually ran and why outcomes differed; the dependency graph cannot change within the same commit. If results flip, investigate test selection, build caching, classpath, parallel execution, or infrastructure. Alerts must never be ignored.

### Exercise B — Converting an Async Flaky Test into a Deterministic Test

Initially:

```java
placeOrder("ORD-17");
Thread.sleep(200);
assertThat(notifications.findAllByOrderId("ORD-17"))
    .hasSize(1);
```

Fix along these steps:

1. Verify the `AFTER_COMMIT` listener is actually in the context.
2. Ensure the source transaction commits.
3. Use a unique order/event ID and clean up state.
4. Await **the DB row or completed state**, rather than a fixed 200 ms sleep.
5. Set a reasonable timeout and collect clear errors on expiration.
6. Verify rollback creates zero notifications.
7. Run the test standalone and inside the suite repeatedly to catch state leaks.

### Exercise C — Auditing a Quality Gate

Suppose another workflow adds:

```yaml
- name: Test
  continue-on-error: true
  run: ./gradlew test
```

**Why does this fail the audit?** Test failures can be ignored, preventing downstream jobs/branch protection from blocking merges as intended. If a data-collection step genuinely needs "soft failure", there must be a **final hard gate** driven by classification and test outcomes. The section 6 workflow picks the simpler route: `Test with bounded rerun` returns non-zero for any instability or failure.

### Definition of Done Checklist

- [ ] Explicit attempt cap: one initial run + at most two retries.
- [ ] No infinite retry loops or overlapping retry owners.
- [ ] PASS after retry is **never** treated as a clean PASS.
- [ ] CI fails the gate on both `PASSED_AFTER_RETRY` and `FAILED_AFTER_LIMIT`.
- [ ] Annotations/summaries exist and accountable owners are notified per organizational process.
- [ ] Logs/JUnit XML are preserved per attempt, including failing first attempts.
- [ ] Async tests use bounded condition waits, never fixed `Thread.sleep`.
- [ ] `PublishedEvents` is used only to prove publication, never to infer broker acks.
- [ ] Transaction tests perform real commits/rollbacks when required by contract.
- [ ] Testcontainers and fixtures have proper lifecycles/isolation across reruns.
- [ ] Compile/architecture/schema failures are never silently "cured" by retries.
- [ ] `CLEAN`, `PASSED_AFTER_RETRY`, and `FAILED_AFTER_LIMIT` paths have been tested and artifacts inspected.
- [ ] Retry budgets, classifications, and quarantine policies are reviewed periodically to pay down flake debt.

**Remember:** CI retries are a **mechanism for detecting and gathering evidence of instability**, not fixing bugs. With Spring Modulith, keep `ApplicationModules.verify()` and module/event/database contracts as real quality gates; retries must be **bounded**, outcomes **clearly classified**, and **alerts unbypassable**. The ultimate goal is tests stabilized at their root cause, so pipelines turn green because **contracts hold**, not because they retried enough times.
