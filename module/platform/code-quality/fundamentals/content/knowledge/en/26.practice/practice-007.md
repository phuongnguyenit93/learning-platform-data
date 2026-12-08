# Writing a Test That Catches a Confirmed Bug

In the **Practice** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson explains how to turn a confirmed bug into a reproducible test that prevents the defect from returning. The goal is not merely adding one more assertion. A developer must pinpoint the triggering condition, establish the right behavior from requirements or contracts, craft the minimal input that exposes the deviation, and keep that test as regression evidence.

The **CODE_QUALITY_FUNDAMENTALS** module helps learners understand the attributes that make source code **reliable, understandable, and changeable**. A solid regression test supports all three: it documents required behavior, clarifies an important business case for readers, and catches deviations when structure or logic changes later.

> **For a confirmed bug, write a test that reproduces the failure against the buggy version, checks expected results using an oracle independent of the implementation, and retain that test after fixing the bug to protect the behavior.**

This exercise uses a Java/JUnit 5 free-shipping threshold example. The specification states that orders qualify for free shipping when the subtotal is **at or above the threshold**, whereas current code grants free shipping only when the subtotal is **strictly above** the threshold. This is a concrete boundary bug with a tiny reproducing input and an unambiguous expected outcome.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish a confirmed bug from a suspicion, code smell, or unverified warning.
2. Gather evidence covering inputs, conditions, actual behavior, and expected behavior.
3. Reduce an incident or bug report to a minimal, deterministic reproduction case.
4. Choose the test layer matching where the defect occurs and which contract needs protection.
5. Write tests with independent oracles, behavior-describing names, and assertions on observable outcomes.
6. Verify the test fails on the buggy version before fixing and passes after fixing.
7. Add related boundary cases without turning a focused regression test into an unfocused test suite.
8. Evaluate a test for reliability, isolation, readability, and long-term protective value.

## 2. When Can a Defect Be Called Confirmed?

A bug is **confirmed** when there is sufficient basis showing current behavior violates an agreed requirement, contract, or invariant. Someone saying "the result looks wrong" is a signal to investigate, not complete proof.

Confirmation typically requires four elements:

- **Condition:** what data or state triggers the bug?
- **Actual behavior:** what is the system currently doing?
- **Expected behavior:** what do the specification, business rule, or contract mandate?
- **Deviation:** where does actual differ from expected?

Example:

| Element | Detail |
| --- | --- |
| Condition | A STANDARD order has a subtotal of exactly 500,000 cents. |
| Actual behavior | The system charges a 30,000-cent shipping fee. |
| Expected behavior | Orders from 500,000 cents and up get free shipping. |
| Deviation | The exact-threshold case is wrongly charged. |

Both the condition and result can be reproduced in a single function call. Expected behavior comes from the rule "from the threshold and up," never inferred by reading the buggy code.

### 2.1. Distinguishing Bugs From Suspicions and Code Smells

| Observation | What Is Known | Next Step |
| --- | --- | --- |
| "The method has many branches." | A structural smell exists. | Examine control flow and maintenance cost. |
| "The threshold might be wrong." | A boundary-bug hypothesis exists. | Check the spec and reproduce it. |
| "An order of exactly 500,000 is charged even though the spec grants free shipping from 500,000 up." | A concrete deviation is established. | Write a regression test for this input. |
| "Tests occasionally time out." | Unstable symptom observed. | Investigate environment, concurrency, and dependencies before blaming a product bug. |

Do not automatically call every failing test a product bug. A test can have wrong expectations, invalid fixtures, or environmental dependencies. **Verify a test against the contract before treating it as proof.**

## 3. Gathering Evidence Before Writing the Test

Before opening the IDE, write down what is already known. That prevents building tests on flawed interpretations.

### 3.1. Minimum Information Set

1. **Version:** commit, build, or release where the bug was observed.
2. **Input conditions:** relevant values, states, roles, or configurations.
3. **Reproduction steps:** ordered actions that trigger the failure.
4. **Actual outcome:** return value, persisted state, exception, or side effects.
5. **Expected outcome:** quoted from an authoritative requirement or contract.
6. **Scope:** occurs only in a unit, one endpoint, one data type, or multiple paths?
7. **Repeatability:** happens every time under the same conditions or intermittently?
8. **Evidence:** sanitized logs, stack traces, existing tests, or incident reports.

Never copy raw production logs into tests. Keep only the minimal values needed to reproduce, and never place tokens, passwords, personal data, or real customer records into fixtures.

### 3.2. Document Unknowns Explicitly

If you do not know which version introduced the bug, or if it only reproduces in one environment, state that clearly. Never turn a guess into fact just to ship a quick test.

Example:

> "Reproduced shipping fee error at subtotal exactly 500,000 on build X. Current specification states '500,000 and above.' Impact on orders saved prior to version X has not yet been verified."

A test protects the updated calculation going forward, yet cannot answer questions about historical persisted data on its own.

## 4. Isolating the Bug Trigger Into a Minimal Scenario

A production bug report may span many steps: creating accounts, importing data, calling services, running queues, and updating databases. To write a strong test, find the smallest slice that preserves the root cause.

### 4.1. Minimize Step by Step

- Strip out actions that do not affect the faulty condition.
- Keep data that changes the decision branch.
- Replace external dependencies with fixtures or fakes if the defect is not in those dependencies.
- Keep exact units, timezones, locales, and required states.
- Try removing fields one by one to verify whether the defect still reproduces.
- Compare against an adjacent case that already works correctly.

For the fee threshold example, a full request reduces to:

~~~java
long actual = policy.fee(500_000L, CustomerTier.STANDARD);
~~~

If this single call reproduces the specification violation, there is no need to spin up an HTTP server, database, or message queue to test the calculation itself.

### 4.2. Preserve the Actual Root-Cause Factor

Minimizing does not mean changing context until it no longer triggers the same bug. If a bug appears only under two concurrent requests, a sequential unit test cannot prove a race condition. If a bug stems from a database transaction, a fake repository misses the root cause.

Choose the **highest isolation level that still reproduces the bug's actual mechanism**.

## 5. Choosing the Right Test Layer

A defect can surface across multiple layers. Write the test where the contract can be checked reliably with the fastest feedback.

| Test Layer | Fits When | Example |
| --- | --- | --- |
| **Unit test** | Bug lives in a calculation or local business rule. | Wrong comparison operator at free-shipping threshold. |
| **Integration test** | Bug depends on real database, broker, or library interaction. | Migration corrupts monetary values. |
| **Contract test** | Bug stems from producer/consumer contract mismatch. | API returns wrong status code or field. |
| **End-to-end test** | Bug appears only across a multi-component user flow. | Checkout displays a fee different from order confirmation. |
| **Concurrency test** | Bug depends on execution order or concurrent contention. | Two requests overwrite shared state. |

Do not pick E2E just because the symptom was reported via the UI. If the cause is a pure calculation function, a unit test there is clearer and more stable. Conversely, if a bug comes from serialization or transactions, unit tests cannot substitute for integration checks.

### 5.1. A Small Test Can Pair With a Higher-Layer Test

If a unit test proves the calculation is right while the original bug also involved how the API passes arguments, add an integration or contract test at that boundary too. Do not repeat every assertion across every layer; each test should prove something lower layers cannot guarantee.

## 6. Defining the Oracle: Where Does the Right Answer Come From?

A *test oracle* is the authoritative reference determining whether an outcome is right. For a confirmed bug, the oracle must be independent of the buggy implementation.

Valid oracle sources include:

- Approved business requirements.
- API contracts or schemas.
- Data rules and invariants.
- Independently verified calculations.
- Accepted behavior recorded from a prior release, when backward compatibility is the contract.
- Legal regulations or relevant standards.

Never write tests like:

~~~java
assertEquals(policy.fee(input), policy.fee(input));
~~~

That assertion compares a result to itself. It has no oracle.

Nor should you copy the production formula into the test to compute expected values. If both share the same mistake, the test still passes.

### 6.1. Oracle for the Shipping Example

Confirmed hypothetical specification:

- STANDARD gets free shipping when subtotal is 500,000 cents or more.
- PREMIUM gets free shipping when subtotal is 300,000 cents or more.
- Below the threshold, the fee is 30,000 cents.
- Negative subtotals are invalid.
- Null customer tier is invalid.

From this, expected values are clear:

| Tier | Subtotal | Expected Fee | Rationale |
| --- | ---: | ---: | --- |
| STANDARD | 499,999 | 30,000 | Below threshold. |
| STANDARD | 500,000 | 0 | Exact threshold, covered by "threshold and up." |
| STANDARD | 500,001 | 0 | Above threshold. |
| PREMIUM | 299,999 | 30,000 | Below threshold. |
| PREMIUM | 300,000 | 0 | Exact threshold. |
| PREMIUM | 300,001 | 0 | Above threshold. |

This table is the oracle for the example. In real systems, verify units, when thresholds apply, and discount ordering before locking in numbers.

## 7. Example Confirmed Bug: Wrong Operator at Free-Shipping Threshold

Suppose the current Java code is:

~~~java
import java.util.Objects;

enum CustomerTier {
    STANDARD, PREMIUM
}

final class ShippingFeePolicy {
    long fee(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(tier, "tier");

        long threshold = tier == CustomerTier.PREMIUM
                ? 300_000L
                : 500_000L;

        // BUG: specification requires free shipping at threshold and above.
        return subtotalCents > threshold ? 0L : 30_000L;
    }
}
~~~

The defect is the `>` operator. When subtotal equals the threshold, the expression evaluates to false, charging 30,000 cents. Yet the spec says "at or above the threshold," which includes the exact threshold value.

Crucially, this is a **bug confirmed by the contract**, not a hunch that `>` "looks suspicious."

## 8. Writing the First Regression Test for the Exact Failing Case

In JUnit 5, a test directly expresses the failing behavior:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void standardOrderAtFreeShippingThresholdPaysNoFee() {
        long actual = policy.fee(500_000L, CustomerTier.STANDARD);

        assertEquals(0L, actual);
    }
}
~~~

The test name clearly states:

- Customer tier: STANDARD.
- Condition: subtotal right at the free-shipping threshold.
- Expected outcome: zero fee.

The assertion checks the method's public return value, not private fields or how the operator is written.

### 8.1. Why Must This Test Fail Before the Fix?

With the current code:

- Input: `subtotalCents = 500_000`.
- STANDARD threshold: `500_000`.
- Condition `500_000 > 500_000` is false.
- Function returns `30_000`.
- Test expects `0`.

Therefore, against the buggy code, the test must fail with **expected 0, actual 30000**. This output is derived directly from the example code; this lesson does not claim to have executed tests against a specific repository.

### 8.2. Why Practice Order Matters

1. Add the test to the buggy version.
2. Run that test alone and confirm it fails on the behavior assertion.
3. Verify it did not fail due to compilation errors, missing dependencies, environment issues, or broken fixtures.
4. Only after observing RED evidence, fix the code.
5. Re-run the test to confirm GREEN.
6. Run related tests to check for side effects.

If you fix the code before writing the test, the test may still be useful, yet you lose direct proof that it actually catches the buggy version.

## 9. Expanding Tests Around Related Boundaries

The first test catches the exact confirmed bug. Add adjacent boundary cases to protect the contract and prevent an overly broad fix.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void standardJustBelowThresholdPaysFee() {
        assertEquals(30_000L,
                policy.fee(499_999L, CustomerTier.STANDARD));
    }

    @Test
    void standardAtThresholdIsFree() {
        assertEquals(0L,
                policy.fee(500_000L, CustomerTier.STANDARD));
    }

    @Test
    void standardAboveThresholdIsFree() {
        assertEquals(0L,
                policy.fee(500_001L, CustomerTier.STANDARD));
    }

    @Test
    void premiumJustBelowThresholdPaysFee() {
        assertEquals(30_000L,
                policy.fee(299_999L, CustomerTier.PREMIUM));
    }

    @Test
    void premiumAtThresholdIsFree() {
        assertEquals(0L,
                policy.fee(300_000L, CustomerTier.PREMIUM));
    }

    @Test
    void premiumAboveThresholdIsFree() {
        assertEquals(0L,
                policy.fee(300_001L, CustomerTier.PREMIUM));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.fee(-1L, CustomerTier.STANDARD));
    }

    @Test
    void nullTierIsRejected() {
        assertThrows(NullPointerException.class,
                () -> policy.fee(100_000L, null));
    }
}
~~~

The expanded suite checks three points—below, at, and above the threshold—for both tiers. The last two tests protect existing input validation.

Not every bug needs dozens of tests. Add cases tied directly to the root cause, contract, and regression risk. Avoid inflating a bug-fix test into an exhaustive suite for unrelated features.

## 10. Fixing the Bug and Verifying RED to GREEN

The minimal fix for this example changes the comparison to `>=`:

~~~java
final class ShippingFeePolicy {
    long fee(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(tier, "tier");

        long threshold = tier == CustomerTier.PREMIUM
                ? 300_000L
                : 500_000L;

        return subtotalCents >= threshold ? 0L : 30_000L;
    }
}
~~~

Outcomes to verify:

| Stage | Outcome | Meaning |
| --- | --- | --- |
| Before fix | Exact-threshold test fails: expected 0, actual 30,000. | Test catches the confirmed bug. |
| After fix | Exact-threshold test passes. | Fix satisfies the failing scenario. |
| After adding adjacent cases | Below/above-threshold and validation tests all pass. | Fix does not break documented cases. |

This describes expected results for the example. In a real project, record actual test-runner output, commit hash, and execution environment.

### 10.1. One Test Turning Green Does Not Prove Everything Works

A specific test may pass while:

- PREMIUM tier still uses the wrong threshold.
- An API path passes currency in dollars instead of cents.
- Pre-discount versus post-discount totals get mixed up.
- Persisted records are not handled properly.
- Another client computes fees differently.
- Side effects or exception contracts changed.

Treat a regression test as **scoped evidence**, then select additional checks along affected boundaries.

## 11. Verifying That the Test Truly Catches the Defect

A test that passes after the fix might still be weak if it fails to catch the bug returning. Check test strength with these questions:

1. If `>=` reverts to `>`, does the exact-threshold test fail?
2. If the threshold changes, did the expected value come from the contract or accidentally mirror the code?
3. If this test were deleted, would the pipeline still detect the bug?
4. Does the test run in mandatory CI gates?
5. Does the test depend on environment state or unrelated data?
6. Are assertions specific enough to distinguish right from wrong?

Mutation testing tools can help if available—deliberately flipping an operator or branch to confirm tests catch it. You do not need mutation tooling for every bug; an intentional manual check often suffices for small changes.

### 11.1. Avoid Redundant Tests That Add Zero Evidence

Three tests calling the same input through three forwarding helpers and asserting the same value do not boost confidence. Pick tests across distinct boundaries instead: calculation logic, endpoint tier mapping, or integration with stored data.

## 12. Choosing Minimal Fixtures and Making Tests Deterministic

A regression test should reproduce the bug without relying on random state.

### 12.1. Use Deterministic Data

- Fixed input values.
- Fake clocks or explicit time parameters if dates/times matter.
- Explicit locale/timezone whenever relevant.
- Unique IDs and test data that do not collide under parallel test runs.
- Explicit random seeds if randomized generation is needed.
- No calls to production APIs or real networks unless that boundary is under test.

### 12.2. Never Use `sleep` to Guess Timing

If a bug involves async processing, waiting a fixed duration creates flaky tests. Wait on explicit conditions with clear timeouts, controllable clocks, or synchronization primitives designed for the system.

### 12.3. Clean Up State After Tests

Integration tests must isolate data and resources. Ensure transactions, containers, temp files, queues, and threads are cleaned up even when assertions fail.

Flaky regression tests erode team trust and risk being quarantined—allowing the original bug to slip back undetected.

## 13. When the Bug Lives at the Database or Integration Boundary

Suppose the defect is not inside the fee function, but in database mapping: a money column uses a type or conversion that truncates boundary precision.

In that case, a policy unit test is not enough.

An integration test can:

1. Spin up a compatible test database version.
2. Run relevant migrations.
3. Persist an exact-threshold value.
4. Read it back via the repository.
5. Invoke business logic or verify mapped values.
6. Assert the value was neither altered nor truncated.

Conceptual example:

~~~java
@Test
void repositoryPreservesExactThresholdValue() {
    Order order = new Order("order-1", 500_000L);
    orderRepository.save(order);

    Order loaded = orderRepository.findById("order-1").orElseThrow();

    assertEquals(500_000L, loaded.subtotalCents());
}
~~~

This illustrates the concept only; actual classes, repositories, and DB setup belong to the target project. If a bug lives in migrations or SQL column types, run tests against a real database or compatible engine in the test environment rather than mocking the repository.

## 14. When the Bug Lives at an API or Cross-Component Contract

A unit test may prove the policy returns 0 while a controller still:

- Receives VND/dollars instead of cents.
- Maps customer tiers incorrectly.
- Serializes results into the wrong field or error code.
- Skips authorization checks.
- Applies the wrong policy version.

For API-boundary defects, write contract or integration tests verifying request, response, status code, and data semantics. Reserve E2E tests for defects that genuinely depend on multi-component flows or cannot be reliably isolated lower down.

A higher-level test can stay as user-flow proof while smaller unit tests pinpoint the exact calculation.

## 15. When the Bug Appears Only Under Concurrency

A race condition cannot be confirmed by a simple sequential test. Preserve the concurrent conditions that caused the bug:

- Use barriers/latches to coordinate timing between threads.
- Avoid `sleep` hoping two threads interleave.
- Create isolated data and shared state matching production.
- Verify final invariants, not just method-call ordering.
- Run repeatedly when useful, without treating "passed 100 times" as absolute proof.

Conceptual example: two requests reserve the same single unit of inventory. The contract is that total reserved quantity must never exceed available stock. The test must coordinate two transactions reading initial stock simultaneously and both attempting to update; sequential calls will never trigger the defect.

Under concurrency, integration tests against the real database or component are usually necessary because locks, isolation levels, and transaction semantics are part of the root cause.

## 16. Common Mistakes When Writing Tests for Confirmed Bugs

### 16.1. Setting Expected Values to Match the Buggy Output

If code currently returns 30,000 and the test sets expected to 30,000 because "that is the current output," the test cements the bug. Expected values must come from confirmed requirements.

### 16.2. Fixing the Code First, Testing Later

Tests written after fixing may pass even when they fail to catch the old bug. Run the test against the buggy version whenever possible, or recreate the bug safely in a branch/fixture to prove detection.

### 16.3. Oversized Tests That Are Hard to Diagnose

A slow E2E test failing over a shipping fee takes minutes and produces noisy logs. If the cause sits in a policy function, a targeted unit test fails faster and explains the defect clearly.

### 16.4. Tests Asserting Implementation Details

Asserting that a private helper ran twice breaks whenever internal structure is refactored, even when external behavior stays right. Assert public outcomes or component contracts instead.

### 16.5. Mocking Away the Actual Cause

If the bug is in a SQL query, mocking the repository skips SQL. If the bug is in serialization, mocking the HTTP client misses schema mistakes. Mocks help only when replacing components outside what is being verified.

### 16.6. Adding Arbitrary Cases Without Reason

Testing random values does not guarantee risk coverage. Pick cases based on branches, boundaries, error paths, and spec assumptions.

### 16.7. Deleting Tests Because They Flake

If a new test is unstable, investigate fixtures, environment, synchronization, and cleanup. Never drop a regression test just because it occasionally fails; if temporary quarantine is unavoidable, record owner, reason, compensating test, and fix deadline.

## 17. Putting the Test Into the Pipeline and Keeping It Running

A test sitting only on a developer's machine protects nothing later. After verifying, make sure the test:

- Is committed to the repository in the proper test suite.
- Has a name describing condition and expected outcome.
- Runs in the right CI task.
- Is not accidentally excluded by tags or filters.
- Uses stable fixtures with reasonable runtime.
- Produces clear failure diagnostics.
- Is reviewed alongside the fix and expected contract.

If a test runs only in release pipelines while the bug could be caught on PRs, consider moving a lightweight check into PR gates. If the test needs an expensive integration environment, keep it at the proper tier while ensuring it runs before risky releases.

## 18. Recording Evidence in the Pull Request

A bug-fix PR should help reviewers answer:

- Which requirement or incident confirmed the bug?
- Which condition does the new test reproduce?
- Did the test fail on the old code?
- Which behavior does the fix change?
- Which adjacent cases were verified?
- What risks remain uncovered?

Short template:

~~~markdown
## Confirmed Bug
STANDARD orders with a subtotal of exactly 500,000 cents were charged shipping,
whereas the active rule grants free shipping at 500,000 cents and above.

## Regression Test
- Added test for exact-threshold subtotal.
- Confirmed test fails on the buggy revision.
- Added below- and above-threshold tests for STANDARD/PREMIUM.

## Fix
Changed comparison operator to include the threshold value.

## Verification
- Shipping policy unit tests.
- Related tests covering policy callers.
- Recorded CI output and unverified scope.
~~~

This is an illustrative template. In real projects, substitute actual tests, issue links, and observed run output.

## 19. Practice Exercises

### Exercise A: Free-Shipping Threshold

Specification: "STANDARD gets free shipping from 500,000 cents and up." Code uses strict greater-than.

**Tasks:**

1. Write a test for exactly 500,000 cents.
2. Explain why it must fail on the old code.
3. Fix the operator.
4. Add tests for 499,999 and 500,001.
5. State what scope the tests still do not cover.

**Expected result:** exact-threshold test fails before the fix and passes afterward; adjacent tests guard below/above boundaries.

### Exercise B: Monetary Rounding Defect

A confirmed rule requires rounding total tax once at invoice level, yet code rounds each line item and sums them. With two small lines, the total is off by one minor currency unit.

**Tasks:**

1. Construct the smallest input reproducing the discrepancy.
2. Confirm the oracle from the rounding specification.
3. Write a test comparing invoice total against an independent expected value.
4. Explain why single-line tests miss the invoice-total defect.
5. Determine whether persistence integration tests are needed.

**Hint:** never infer rounding rules from existing code; take precision and rounding point directly from the spec.

### Exercise C: Timezone Defect

A daily report drops transactions near midnight when run in a different timezone.

**Tasks:**

1. Record the timestamp, timezone, business date, and wrong result.
2. Use a fixed clock or explicit timestamp inputs.
3. Write tests on both sides of the day boundary.
4. Determine whether the timezone belongs to the user, store, or system.
5. Choose unit or integration tests depending on whether the bug lies in calculation or data queries.

### Exercise D: Authorization Defect

A user in tenant A can read tenant B's resource via an endpoint.

**Tasks:**

1. Create two tenants and two test identities.
2. Write a test asserting tenant A cannot read tenant B's resource.
3. Also test tenant A's valid access case.
4. Pick the test layer where authorization is actually enforced.
5. Never place production user data in fixtures.

**Hint:** this is a confirmed security defect; policy unit tests help, yet you must verify the API/service boundary where enforcement occurs.

### Exercise E: Inventory Reservation Race Condition

Two requests reserve the last remaining unit and both succeed.

**Tasks:**

1. State the inventory invariant.
2. Write a test coordinating two concurrent transactions.
3. Assert final reserved count never exceeds available stock.
4. Pick a database/integration test if the cause involves transactions or isolation.
5. Explain how to avoid relying on random sleeps.

## 20. Checklist for Creating a Test for a Confirmed Bug

- [ ] Bug verified against an authoritative requirement, contract, or invariant.
- [ ] Condition, actual result, and expected result documented.
- [ ] Version and scope of occurrence identified.
- [ ] Reproduction data is minimal while preserving the root cause.
- [ ] No secrets or real personal data in fixtures.
- [ ] Oracle is independent of the buggy code.
- [ ] Test sits at the lowest layer preserving the bug's mechanism.
- [ ] Test name states condition and expected behavior.
- [ ] Assertions check public outcomes/contracts rather than locking implementation details.
- [ ] Test confirmed to fail on the buggy revision when feasible.
- [ ] Test turns green after the fix.
- [ ] Related boundary cases covered: below, at, above threshold or equivalent edges.
- [ ] Exceptions, side effects, and relevant states considered.
- [ ] Mocks do not hide the component causing the defect.
- [ ] Test is deterministic, isolated, and repeatable.
- [ ] Test runs in the right CI suite.
- [ ] PR documents bug, reproduction test, fix, and verification evidence.
- [ ] Unchecked limitations stated honestly.

## 21. Conclusion

**Writing a test that catches a confirmed bug** turns a concrete deviation into repeatable evidence. The author needs to know when the bug triggers, what the contract demands, what observable outcome the test asserts, and why the test is focused enough to isolate the root cause.

In the shipping example, the exact-threshold test fails because code used `>` while "from the threshold and up" requires `>=`. After fixing, the regression test continues guarding that threshold alongside adjacent cases. The same method applies to data, API, timezone, authorization, and concurrency bugs—provided you pick the test layer that preserves the failing condition.

In **CODE_QUALITY_FUNDAMENTALS**, a valuable regression test makes source code **more reliable by guarding behavior, more understandable by documenting contracts, and easier to change by catching drift early**. Keep the test after fixing the bug, run it in the right pipeline, and treat it as shared engineering knowledge maintained by the team.
