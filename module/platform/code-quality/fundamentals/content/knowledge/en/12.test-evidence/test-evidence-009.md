# Regression Testing for Confirmed Bugs

## 1. Why does a fixed bug still need protection?

A software bug often surfaces under specific conditions: an amount right at a threshold, a missing JSON field, two concurrent requests, or a payment gateway processing a charge whose response gets lost. If a developer fixes the code and tests it once manually, the new behavior may work today only to break on the next change.

**Bug-specific regression testing** is the process of turning a verified defect into **repeatable test evidence**. The test describes the approved correct behavior, fails on the buggy version when reproduction conditions hold, and passes once the fix fulfills the contract. It is then retained to catch the old bug if it ever returns.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is **understanding the properties that determine whether source code is reliable, understandable, and easy to change**. In the **Test Evidence** chapter, regression testing is especially important because it enhances:

- **Reliability:** turning a past failure scenario into a regularly verified condition.
- **Readability:** expressing through test names, fixtures, and assertions what the system *must do*, not just what current code *happens to do*.
- **Changeability:** enabling refactors or new features with clear alerts if a previously broken behavior regresses.
- **Operability:** connecting real incidents, fixes, and post-release monitoring into a continuous chain of evidence.

For example, a shipping fee policy specifies **free shipping when merchandise subtotal is 200.00 or more**. The code uses `subtotal > 200.00`, so exact 200.00 still gets charged. If you merely change `>` to `>=` without a test, a later refactor could reintroduce the bug. Having a test named `makesShippingFreeAtExactThreshold` turns the boundary rule into a visible contract.

After this lesson, you will be able to confirm a bug with sufficient basis, construct a minimal reproduction case, apply the *red → green → regression* workflow, pick the right test level, avoid flaky tests, and evaluate evidence before declaring a bug fixed.

## 2. Distinguishing bug detection, bug fixing, and regression evidence

These activities are related yet not identical:

| Activity | Question answered | Typical evidence |
| --- | --- | --- |
| **Incident detection** | Is something wrong happening? | User reports, logs, alerts, anomalous data |
| **Bug confirmation** | Does that behavior violate a defined contract? | Business requirements, expected input/output examples, approved decision |
| **Bug reproduction** | Can we recreate conditions reliably enough to observe the failure? | Reproduction steps, failing test, environment and data details |
| **Root-cause analysis** | Which condition or mechanism causes the bug? | Code analysis, traces, event timelines, tested hypotheses |
| **Fixing the bug** | Which change restores right behavior? | Diff, review, explanation of eliminated root cause |
| **Regression testing** | How do we catch the bug if it comes back? | Automated test protecting the confirmed rule |
| **Post-deployment verification** | Did production actually resolve the impact? | Business metrics, logs, reconciliation, post-release monitoring |

A new test passing after a fix is a helpful signal, yet **does not by itself prove** the test would have caught the old bug. Assertions might be too weak, fixtures might miss the faulty branch, or the test might accidentally reuse the same buggy logic to compute expected values.

The strength of a regression test lies in answering three independent questions:

1. **Why is this the right behavior?** Grounded in a confirmed contract or requirement.
2. **Why does the test truly catch the old bug?** On buggy code, it must fail for the expected reason.
3. **Why is the fix considered acceptable?** On fixed code, that test and related checks must pass without unintended side effects.

### Broad regression testing vs. bug-specific testing

**Regression testing** broadly means verifying existing behaviors after a change. A **bug-specific regression test** targets a specific defect that occurred or was reliably reproduced. It typically carries the exact data, boundary condition, and a name directly describing that defect.

Not every bug needs exactly one `@Test` method: a concurrency bug may need a multi-request integration test; a data-conversion bug may need a multi-record test. What matters is that **the evidence clearly identifies the failure condition** and remains stable enough to maintain.

## 3. Confirm the bug before writing the test

An incident reporter might write “orders are miscalculated” without stating which amounts, which version, or what expectation applied. Writing tests from guesswork risks locking in a behavior that violates business rules.

### 3.1. A well-documented bug record

| Field | Information to collect |
| --- | --- |
| Description | What the user observed wrong; avoid writing only “doesn't work” |
| Expected | Right behavior under approved rules |
| Actual | Observed behavior, including concrete values or states |
| Inputs | Minimal values needed to reproduce, stripped of sensitive data |
| Environment | App version, runtime, configuration, special data if any |
| Trigger conditions | Boundary values, timestamps, operation order, concurrency, timeouts, etc. |
| Impact | Severity: financial loss, data loss, or display issue |
| Evidence | Logs, request IDs, traces, repro steps, test, or version ID |
| Closure criteria | How the fix and post-release observations are confirmed |

Never put tokens, passwords, or real personal data into test fixtures. Recreate minimal data sufficient to demonstrate the bug using pseudonyms or synthetic data.

### 3.2. Establish an expected source independent of the code

When the bug is “the app charges 30.00 at exact 200.00”, if a test author reads old code and sets expected to 30.00, the test locks in the wrong behavior. Expectations must come from **confirmed business rules**, e.g., “Merchandise subtotal greater than **or equal to** 200.00 ships free”.

If documentation and current behavior conflict, or stakeholders disagree on the rule, clarify before closing the bug. “Making a green test” does not turn an unapproved assumption into a contract.

### 3.3. Minimize the reproduction case

A real incident may involve 50 order lines and complex configs. Find the smallest input that still triggers the defect. For the free-shipping threshold bug, the minimal case may be just:

```text
Conditions: standard delivery fee = 30.00, free from 200.00
Input: merchandiseSubtotal = 200.00
Expected: shippingFee = 0
Actual: shippingFee = 30.00
```

A minimal reproduction clarifies the root cause and reduces the chance of tests failing for unrelated reasons. However, **do not strip away the failure-triggering context**: for a bug appearing only when two requests run concurrently, a smaller sequential test no longer reproduces the real issue.

## 4. Java example: catching a wrong comparison at the exact threshold

Here is a unified example of the entire **confirm → red test → fix → green test → keep for regression** process.

### 4.1. Contract and buggy version

Assumed confirmed rules:

- Merchandise subtotal is non-negative, in the same currency unit as the threshold.
- When merchandise subtotal is **200.00 or more**, standard delivery fee is 0.
- When merchandise subtotal is **less than 200.00**, fee is 30.00.
- `null` or negative merchandise subtotal must be rejected; do not treat it as 0.
- No database, network, or clock calls needed for calculation.

Java 17+ version **intentionally containing a comparison bug**:

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class StandardDeliveryFee {
    private static final BigDecimal FREE_THRESHOLD =
            new BigDecimal("200.00");
    private static final BigDecimal DELIVERY_FEE =
            new BigDecimal("30.00");

    private StandardDeliveryFee() {}

    public static BigDecimal calculate(BigDecimal merchandiseSubtotal) {
        Objects.requireNonNull(merchandiseSubtotal, "merchandiseSubtotal");
        if (merchandiseSubtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        // BUG: exact threshold 200.00 still gets charged.
        if (merchandiseSubtotal.compareTo(FREE_THRESHOLD) > 0) {
            return BigDecimal.ZERO;
        }
        return DELIVERY_FEE;
    }
}
```

`BigDecimal.compareTo` returns negative, 0, or positive based on numerical comparison. When subtotal equals threshold, `compareTo` returns `0`; `> 0` evaluates to `false`, returning 30.00 instead of 0.

Using `BigDecimal` here illustrates decimal monetary comparisons; the example assumes currency and rounding policies are enforced at another boundary. A small fee class does not solve full currency domain concerns.

### 4.2. Write a failing (red) test before fixing

Create a JUnit 5 test. In a real project, place it in `StandardDeliveryFeeTest.java`.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class StandardDeliveryFeeTest {
    @Test
    void makesShippingFreeAtExactThreshold() {
        BigDecimal subtotal = new BigDecimal("200.00");

        BigDecimal actualFee = StandardDeliveryFee.calculate(subtotal);

        assertEquals(0, actualFee.compareTo(BigDecimal.ZERO));
    }

    @Test
    void chargesDeliveryFeeJustBelowThreshold() {
        BigDecimal subtotal = new BigDecimal("199.99");

        BigDecimal actualFee = StandardDeliveryFee.calculate(subtotal);

        assertEquals(0, actualFee.compareTo(new BigDecimal("30.00")));
    }

    @Test
    void makesShippingFreeAboveThreshold() {
        BigDecimal subtotal = new BigDecimal("200.01");

        BigDecimal actualFee = StandardDeliveryFee.calculate(subtotal);

        assertEquals(0, actualFee.compareTo(BigDecimal.ZERO));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> StandardDeliveryFee.calculate(new BigDecimal("-0.01")));
    }

    @Test
    void rejectsNullSubtotal() {
        assertThrows(NullPointerException.class,
                () -> StandardDeliveryFee.calculate(null));
    }
}
```

In monetary assertions, `compareTo(...) == 0` verifies **numerical equality** without requiring two `BigDecimal` instances to have identical `scale`. In contrast, `BigDecimal.equals(...)` checks both value and scale; `new BigDecimal("0.00").equals(BigDecimal.ZERO)` returns false. If the contract also specifies formatting/scale, add a separate check rather than ignoring that requirement.

On the buggy version, `makesShippingFreeAtExactThreshold` is **expected to fail** because actual is 30.00. Cases below and above threshold still pass. This distinction matters: the new test does not merely add “more coverage” to the suite—it pinpoints the **exact broken boundary**.

### 4.3. Verify RED happens for the right reason

When a test goes red, read the failure message. If the error is `ClassNotFoundException`, a missing JUnit dependency, or a wrong DB connection config, that is **not evidence** that the test reproduced the logic bug.

Valid RED evidence in this example must satisfy:

1. The test reaches the call to `StandardDeliveryFee.calculate`.
2. Input is exact 200.00.
3. Expected is 0 per contract.
4. Actual is 30.00 on the buggy version.
5. Control cases, such as 199.99 and 200.01, reflect the expected boundaries.

If the bug was already fixed before writing the test, you can verify detection capability by running the test on the previous version **in a safe test environment**, or temporarily reverting just the buggy condition on an isolated branch to observe RED before restoring the fix. Never do this directly in production.

### 4.4. Minimal fix and GREEN verification

Required change:

```diff
- if (merchandiseSubtotal.compareTo(FREE_THRESHOLD) > 0) {
+ if (merchandiseSubtotal.compareTo(FREE_THRESHOLD) >= 0) {
      return BigDecimal.ZERO;
  }
```

After the fix, the exact-threshold test is **expected to turn green** and below/above cases remain green. Do not alter the test's expected to 30.00 just to get a green build: that legitimizes the bug.

Next, run related tests for fees, promotions, orders, and integrations if the feature is used broadly. Changing `>` to `>=` is tiny, yet changes amounts right at the threshold; check whether the condition appears in another API or duplicated logic elsewhere.

### 4.5. Why keep the test after the bug is fixed?

If the test is deleted after merging the PR, the project loses automated evidence for a rule that already broke once. Keeping the test ensures:

- Future maintainers see that **free shipping at exact threshold** is intentional.
- Refactors of fee logic are re-verified.
- Accidentally flipping the comparison operator back is caught before release.

The test is valuable because it protects **behavior**, not because it locks down which `if` line is used. If the logic later moves to a policy lookup table while keeping boundary fees unchanged, the test should remain green.

## 5. A good regression case must fail when buggy behavior returns

Not every test named “regression” can actually catch regressions. Design tests with **discriminating power** between right and buggy behavior.

### 5.1. Base expectations on contracts, not the same code

Counterproductive example:

```java
BigDecimal expected = StandardDeliveryFee.calculate(subtotal);
BigDecimal actual = StandardDeliveryFee.calculate(subtotal);
assertEquals(expected, actual);
```

Both sides call the same implementation, so a comparison bug yields equal results. The test runs green while offering almost zero business evidence.

Better, expected must be an independent value from approved rules:

```java
assertEquals(0, StandardDeliveryFee
        .calculate(new BigDecimal("200.00"))
        .compareTo(BigDecimal.ZERO));
```

### 5.2. Assertions must be strong enough

| Weak assertion | Why it is weak | More relevant assertion |
| --- | --- | --- |
| `assertNotNull(result)` | Wrong values are still non-null | Check status, monetary amount, and required payload fields |
| `assertTrue(service.call() != null)` | Checks no business semantics | Compare specifically against confirmed outcomes |
| Checking only HTTP 200 | Body or business state can still be wrong | Check response contract and side effects |
| Checking only that a mock was called | Same call could carry wrong data | Check arguments, outcomes, and meaningful side effects |
| Checking only “no exception thrown” | System may silently swallow errors | Verify exact return values and error details |

At the same time, avoid assertions inspecting non-contract implementation details. For example, testing that `calculate` calls `validate` exactly once can break during a valid refactor; testing that the fee at exact threshold is 0 protects the business rule.

### 5.3. Positive, negative, and near-boundary cases

For boundary bugs, the trio **just below – exact – just above** usually provides more information than values far from the threshold. For `null` bugs, include absent data; for precedence bugs, include cases where **two conditions are true simultaneously**; for concurrency bugs, include simultaneous contention cases.

Do not turn every bug into hundreds of combinatorial tests. Pick data that exposes the faulty condition, plus a few control cases confirming the fix did not break neighboring branches.

### 5.4. A test must clearly announce deviations on its own

Names like `bug1234` help trace back to a ticket yet fail to state what must hold. A name like `doesNotChargeDeliveryAtFreeShippingThreshold` states the contract immediately. You can include the issue ID in a brief comment if helpful, but the name and assertions must stand on their own years later.

## 6. Pick the lowest test layer capable of reproducing the real bug

Write tests that are fast, stable, and close enough to the buggy behavior—**not always unit tests by default**.

| Confirmed bug type | Usually suitable test layer | Why |
| --- | --- | --- |
| Wrong comparison at threshold | Unit test of pure policy | Sufficient to reproduce and runs fast |
| Wrong value normalization/parsing | Unit/contract test of parser | Checks input and schema |
| API returns wrong error code or missing JSON field | API/contract test | Defect sits at communication boundary |
| Repository writes wrongly due to unique constraint or transaction | Integration test with matching DB | Fakes do not reflect DB constraints |
| Two requests both reserve one seat | Concurrency + integration test | Must verify real atomic updates |
| Timeout causes two transactions | Integration/failure test with idempotency and reconciliation | Defect stems from multi-component interaction |
| Scheduler runs at wrong time zone | Tests with Clock/ZoneId and integration if external scheduling | Time- and environment-dependent |
| Frontend fails to display existing error | UI/component or suitable end-to-end test | Defect happens in user-facing behavior |

### 6.1. Unit tests: isolating a broken rule

If the bug sits in a time comparison or conditional rule, a unit test delivers a clear signal in milliseconds without infrastructure. This is usually the preferred choice whenever pure logic reproduces it.

### 6.2. Integration tests: catching bugs at real boundaries

A bug occurring only during database writes, HTTP calls, or event processing needs a test running near the failure site. For instance, if two requests read inventory before writing back, an in-memory `HashMap` fake in a unit test will not reflect database isolation or constraints. The test must assert invariants on the real data store under concurrent operations.

### 6.3. End-to-end tests: verifying meaningful journeys

For bugs involving user interaction across multiple components, a full-flow test may be needed. Yet relying on E2E for every bug slows feedback and complicates localization. A balanced approach keeps **the narrowest test that catches the defect**, adding higher-layer tests when the failure mechanism requires them.

## 7. Regression scenarios harder than simple comparisons

### 7.1. Time and time-zone bugs

A bug might happen only at midnight or when CI machines run in a different timezone. Tests calling `LocalDate.now()` directly change with clock and environment, becoming flaky.

When the contract specifies calendar dates in a given timezone, use `Clock.fixed`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock clock = Clock.fixed(
        Instant.parse("2026-11-16T16:59:59Z"),
        businessZone);

LocalDate businessDate = LocalDate.now(clock);
// businessDate is determined by the fixed instant and businessZone.
```

In this example, `16:59:59Z` corresponds to `23:59:59` in UTC+07:00. If the bug happens on rollover to the next day, add a case just after the boundary to verify the local-date contract. Avoid relying on machine default timezones when business rules mandate a specific timezone.

### 7.2. Concurrency bugs

A bug where “the same seat is confirmed twice” usually requires two operations competing for one resource. Running two calls sequentially is insufficient. You need to:

- Target the same seat or business key.
- Synchronize start times or control contention timing with proper mechanisms; do not rely solely on `Thread.sleep`.
- Execute calls through the real storage layer in a test environment with production-representative isolation/constraints.
- Verify **final invariants**: at most one confirmed booking for that seat, no negative or lost counts.
- Run repeated iterations and add lower-level tests if a specific race is isolated.

A single concurrency test still cannot exercise every interleaving; therefore design storage-level invariants and constraints rather than treating a few green runs as mathematical proof of total safety.

### 7.3. Timeout and duplicate side-effect bugs

Suppose a customer clicks pay. The gateway charges the card yet the response is lost; the system records `FAILED` and sends a new request, double-charging. The regression test must protect **behavior under uncertain outcomes**, not merely simulate an exception.

Scenario matrix:

| Response/condition | What must be protected |
| --- | --- |
| Confirmed success | System records success once |
| Confirmed decline | Does not report charged |
| Timeout before outcome is known | Does not assume definite failure; stores state for reconciliation |
| Request retried with same key | Execution side deduplicates per contract |
| Two requests sharing a key with different content | Clear conflict-rejection/handling policy |
| Process crashes mid-steps | Recovery path grounded in durable state |

Unit tests can verify callers do not turn timeouts into `DECLINED`. Only integration/failure tests with suitable adapters and durable storage can evaluate idempotency key persistence, transactions, reconciliation, and restart recovery.

**Never call a system “tested against double charging” if tests only assert mock call counts inside one process.**

### 7.4. Legacy data and version-compatibility bugs

A bug may appear only with older records missing a field, new enum values unrecognized by old clients, or schemas running two app versions side by side. Tests should use fixtures recreating data **before and after the schema change**, alongside contracts of legacy callers still supported.

Use synthetic data mirroring old structures without putting real customer data in test repositories. For risky migrations, maintain dedicated migration, backup, and rollback test plans.

## 8. Making regression tests stable and maintainable

A test that flips between green and red without relevant changes destroys **trust**. Teams may disable tests or ignore alerts, allowing serious bugs to slip past unnoticed.

### 8.1. Common causes of flakiness

| Cause | Symptom | Solution |
| --- | --- | --- |
| Using wall-clock time | Fails near midnight or deadlines | Inject `Clock` or fixed timestamps |
| System timezone dependency | Passes locally, fails on CI | Specify `ZoneId` per business rules |
| `Thread.sleep` guessing completion | Sometimes enough time, sometimes not | Use latches, futures, or completion signals with timeout |
| Uncontrolled real network calls | Timeouts, rate limits, shifting data | Adapter tests with sandboxes; unit tests with doubles |
| Shared state across tests | Passes alone, fails in suite | Isolate fixtures, transaction rollbacks, avoid mutable statics |
| Execution order dependency | Outcome shifts based on prior test | Each test prepares and cleans up its own data |
| Overly “live” dynamic data | Relies on external orders/accounts | Fixed, purposeful synthetic data |
| Assertions overly tight on details | Valid refactors turn tests red | Check public behavior, not meaningless helper call order |

A test using fixed time while production code elsewhere calls `Instant.now()` still has a hidden dependency; control **every** time source directly affecting the outcome under test.

### 8.2. Isolating data and side effects

- Each test should own its fixture or use a trustworthy reset mechanism.
- Use test databases, test queues, and fake/sandbox notification targets; never send real money or real emails.
- Never let tests depend on data created by earlier tests.
- If modifying global state, restore it and avoid interference under parallel execution.
- When testing concurrency, use proper synchronization tools and set timeouts so tests cannot hang forever.

### 8.3. Do not “fix” flakiness by infinite retries

Retrying a failed test can reveal whether a failure is intermittent, yet if CI simply reruns until green and ignores the red run, real bugs get hidden. Identify the non-deterministic source, reproduce under control, and fix the harness or production code as needed.

A regression test is valuable when **a failure provides trustworthy signal** for the team to act on.

## 9. Reading test results proportionally: what does a green test prove?

A passing test provides evidence that **under the established conditions**, the code returned results matching the written assertions. It does not prove other environments, other data, or all execution paths are right.

### 9.1. Key limits

- **High coverage does not guarantee strong tests.** Tests can traverse branches without checking right outputs.
- **High test count does not prove risky behaviors are covered.** One test near a threshold can be worth more than ten at typical values.
- **Test doubles have limits.** A mock returning `SUCCESS` does not prove an adapter wrote successfully to an external system.
- **One bug can have multiple causes.** Fixing a comparison operator may fix one path while the bug persists in another input route or API.
- **Red tests are not always product bugs.** They can stem from CI environments, bad fixture data, or wrong expected values.
- **Green tests do not replace production observation.** After deployment, verify real behavior and confirm affected historical data was handled properly.

### 9.2. Mutation testing can probe test sensitivity

A supplementary check is **mutation testing**: tools deliberately alter an operator or condition in code and observe whether tests catch the change. In the shipping fee example, changing `>=` to `>` must fail the exact-threshold test.

This indicates **sensitivity to a certain class of defects**, not universal proof of correctness. Equivalent mutants or unreachable branches exist under given conditions; interpret results in business context.

### 9.3. Linking evidence to real changes

A helpful evidence record for a fixed bug might look like:

```text
Incident ID: BUG-DELIVERY-BOUNDARY
Contract: orders >= 200.00 get free standard delivery
Reproduction: subtotal=200.00 => actual=30.00 (pre-fix)
Regression test: StandardDeliveryFeeTest.makesShippingFreeAtExactThreshold
Fix: compareTo(FREE_THRESHOLD) >= 0
Verification: test failed on buggy code, passed on fix; 199.99/200.01 passed
Related checks: shipping/orders/API per impact scope
Post-deploy: monitor fees at threshold and user feedback
```

This example is an evidence record template, not a CI run report from this lesson. In real projects, record **actual test outputs** linked to the specific commit/build, never marking PASS without running.

## 10. Bug-fixing workflow with regression testing: from incident to prevention

### Step 1 — Confirm symptoms and contract

Gather inputs, actual output, approved expected output, and affected version. Distinguish bugs from new feature requests or intentional changes. If right behavior is disputed, do not “lock in” a test based on guesswork.

### Step 2 — Create a reliable reproduction case

Pick the smallest data triggering the defect while preserving special conditions such as timezone, schema version, concurrency, or network timeouts. Prefer writing the test at the **lowest layer still exposing the real root cause**.

### Step 3 — Confirm meaningful RED

On the buggy version, the test must fail on the assertion tied to the confirmed behavior. If it fails due to compilation or environment setup, fix the harness before treating it as reproduction evidence.

### Step 4 — Analyze root cause and apply a scoped fix

Use logs, traces, boundary conditions, data flows, or transaction boundaries to isolate the bug mechanism. Avoid changing unrelated behaviors in the same fix unnecessarily; scoped fixes are easier to evaluate and roll back.

### Step 5 — Confirm GREEN and check neighbors

Run the regression test, related tests, and integration tests suited to the change scope. Verify neighboring branches did not break, not merely that the initial case turned green.

### Step 6 — Evidence-based review

Reviewers should see which contract was violated, how the reproduction mirrors the bug, why the fix eliminates the cause, how tests protect boundaries, and what unverified risks remain.

### Step 7 — Release and monitor

Depending on impact, prepare canary/staged rollouts, dashboards, logs with correlation IDs, reconciliation for affected data, and rollback paths. For monetary or data bugs, fixing code does not automatically heal bad historical records.

### Step 8 — Retain tests and knowledge

Keep the test in the appropriate suite semantically linked to the business rule. If specifications change intentionally, update tests per the new contract and document why; never delete tests merely because they fail after a refactor.

```mermaid
flowchart TD
    A[Confirm bug and right rule] --> B[Reproduce with minimal conditions]
    B --> C{Test red for wrong behavior?}
    C -->|Not yet| D[Check fixture and root cause]
    D --> B
    C -->|Yes| E[Fix root cause with clear scope]
    E --> F[Run regression and related tests]
    F --> G{All relevant checks pass?}
    G -->|Not yet| H[Analyze discrepancy and refine fix]
    H --> E
    G -->|Yes| I[Evidence review and observed release]
    I --> J[Keep test to catch bug recurrence]
```

## 11. Optimizing the cost of a regression test suite

A project fixing many bugs accumulates many tests over time. Running every E2E test on every variable rename may be too slow, yet deleting important tests for speed erodes reliability. Organize suites by **feedback cadence and failure impact**.

| Approach | Benefit | Limits to manage |
| --- | --- | --- |
| Unit tests on every PR | Fast, catches logic bugs early | Does not reflect integration issues |
| Contract/integration tests in CI | Protects data and API boundaries | Takes time to spin up environments |
| Failure/concurrency tests on suitable schedule | Catches rare bugs and tough invariants | Must control stability and runtime |
| End-to-end tests for critical journeys | Evaluates end-to-end user behavior | Hard to localize faults if overused |
| Post-deployment checks | Observes real-world behavior | Does not replace pre-release prevention |

When optimizing runtime, **move heavy tests to narrower layers if detection power holds**, or tier execution across stages. Never silently drop tests and leave a high-risk financial bug unprotected.

### Should old tests ever be deleted?

A regression test can become redundant if the feature was removed or another test at an appropriate layer fully protects the same contract. Before deleting, verify:

1. Does the protected rule still exist?
2. Would another test genuinely fail if the old bug returned?
3. Should the test move layers or refresh data rather than be deleted?
4. Are you losing evidence for an important security, data, or concurrency condition?

Pruning a suite with sound rationale does not contradict keeping regressions covered; it aims to protect behavior using the **least brittle, highest-value evidence**.

## 12. Review checklist for a confirmed-bug regression test

Use this checklist when reviewing a fix or deciding whether a bug can be closed:

1. **Bug confirmed?** Is right behavior described independently of old code, not guessed?
2. **Concrete repro inputs?** Are data, version, timestamps, or event ordering clear?
3. **Test red on buggy version?** Failed on the business assertion, not missing dependencies or environment?
4. **Independent expected?** Does it avoid calling the function under test to build expected?
5. **Strong assertions?** Checks amounts, state, messages, or key side effects rather than only non-null?
6. **Neighbors checked?** For thresholds: below, at, above; for conditions: intersecting combinations?
7. **Right test layer?** Unit for logic, integration for transactions/protocols, concurrency for contention?
8. **Stable test?** Free of wall-clock time, production data, arbitrary sleeps, or run-order reliance?
9. **Readable test?** Name states behavior, fixture is concise, failures are easy to explain?
10. **No broken contracts elsewhere?** Checked APIs, legacy data, existing callers, and rollback compatibility?
11. **Side effects protected?** No duplicate sends, wrong writes, or swallowed errors when central to the bug?
12. **Unverified limits stated?** Where do mocks differ from real adapters and test envs from production?
13. **Post-deploy plan?** How are historical bad records, alerts, reconciliation, or user support handled?
14. **Kept in the right place?** Runs automatically in the workflow and is easy to locate?

## 13. Practice exercises

### Exercise 1 — Boundary condition bug

A loyalty system awards points when an order subtotal is **500.00 or more**. Code uses `amount.compareTo(threshold) > 0`. Write a red regression test at 500.00, add control tests at 499.99 and 500.01, and state the minimal fix turning it green.

### Exercise 2 — Hard-to-reproduce timezone bug

Customers in Vietnam receive “order expired” notices one day early. Code uses `LocalDate.now()` on a server in another timezone. Describe how to confirm the business timezone, choose `Clock.fixed` and near-midnight boundary data, and distinguish unit tests from scheduler integration tests.

### Exercise 3 — Green test failing to catch the bug

A test calls `calculateTotal(order)` twice and runs `assertEquals(first, second)`. In production, customers are billed wrong tax. Explain why that test stays green, propose an independent expected from the tax contract, and pick boundary values distinguishing two rounding modes.

### Exercise 4 — Lost payment response bug

The payment gateway captures funds yet the response is lost; the app retries and charges twice. Design a regression matrix covering success, decline, timeout, retry with the same idempotency key, and two concurrent requests. Identify what can only be mocked vs. what needs integration/failure tests with durable state.

### Exercise 5 — Bug appearing only on old data

After adding a new column, the API reads pre-migration records and throws `NullPointerException`. Specify minimal fixtures for old data, right behavior per contract, data-layer tests, and a rollback-path test plan when two app versions run concurrently.

### Exercise 6 — Flaky regression test

A test uses `Thread.sleep(50)` then asserts a background job finished. It passes locally yet flips green/red on CI. Replace the wait with a completion signal and timeout, describe data isolation, and explain why retrying until green proves nothing about code correctness.

### Exercise 7 — Evaluating evidence before closing a bug

A PR changes `>=` to `>`, edits the test's expected so the pipeline turns green, and writes “bug fixed”. Identify missing evidence, reviewer questions about the business contract, and a valid RED/GREEN workflow to verify the fix.

For each exercise, structure your answer as **right contract → repro case → test level → assertions → remaining risks and verification**.

## 14. Key takeaways

- **Bug-specific regression testing** turns a concrete incident into repeatable behavioral evidence, reducing the chance bugs return when code changes.
- **Know what is right before testing.** Expectations come from confirmed requirements/contracts, not from the buggy implementation.
- **RED must be meaningful:** the test fails on the buggy version due to the exact reported wrong behavior. Environment or build errors are not bug repro evidence.
- **GREEN is not the end:** check neighboring cases, suitable integration layers, and post-deployment impacts.
- **Pick test layers by defect mechanism.** Logic bugs often fit unit tests; transactions, concurrency, timeouts, and protocol compatibility usually require evidence at real boundaries.
- **Strong yet non-brittle tests:** verify business outcomes, invariants, and meaningful side effects; avoid locking internal details or relying on non-deterministic sources.
- **Keep tests and understand their limits.** Unit tests with fakes do not prove real infrastructure; high coverage does not prove all outputs right; fixing code does not automatically heal corrupted data.
- **Evidence is a continuous chain:** bug reports, reproduction, red tests, fixes, green tests, regression suites, and production observation reinforce one another.

A quality fix does more than make symptoms vanish on the current run. It helps the next maintainer understand **what went wrong, why it was wrong, which conditions triggered it, and which check will sound the alarm if it ever recurs**. That is the lasting value of regression testing for reliable, understandable, and easy-to-change code.
