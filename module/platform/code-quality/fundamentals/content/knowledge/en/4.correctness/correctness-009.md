# Preserving Valid Behavior When Changing Implementations

A long method is split into smaller functions, a loop is converted into a Stream, or processing logic moves into a new class. The code may become easier to read and run faster. Yet the crucial question remains: **under the same supported conditions, do system users still receive the committed results and side effects?**

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore properties that make source code **reliable, understandable, and easy to change**. In the **Correctness** chapter, an essential skill is protecting **valid behavior** while modifying implementations. This is the foundation of safe refactoring, performance optimization, library replacement, and architectural migration.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **committed behavior** from **implementation details** and from **existing bugs**.
- Identify the aspects to preserve: results, errors, state, side effects, ordering, and integration contracts.
- Write regression tests and characterization tests to establish evidence before refactoring.
- Spot cases where two seemingly equivalent Java snippets differ in behavior at boundary values or with side effects.
- Make small, verified changes and distinguish refactoring from intentional requirement changes.

## 1. What Does “Preserving Behavior” Actually Mean?

**Refactoring** means changing the internal structure of code without intending to alter its defined external behavior. Common activities include renaming, extracting methods, moving responsibilities across classes, removing duplication, and replacing control structures with clearer expressions.

However, not everything observable is as simple as a function's return value. For a feature, behavior can encompass:

| Aspect | What to Clarify | Example |
| --- | --- | --- |
| Return values | Type, value, units, and rounding rules | 2 reward points, not 3 |
| Invalid input handling | Reject, return default, or throw an exception? | Negative amounts must be rejected |
| Persisted state | Which records are created, updated, or deleted? | Order transitions to PAID only once |
| Side effects | Emails sent, events emitted, APIs called? | No duplicate payment notifications |
| Ordering and atomicity | Which action runs first; is there a shared transaction? | Emit event only after persistence succeeds |
| Public contracts | Do APIs, payloads, and error statuses stay compatible? | Legacy clients still parse the JSON |
| Committed non-functional traits | Are there timing or resource constraints to preserve? | Stay within API timeout limits |

**Valid behavior** is behavior conforming to confirmed requirements, contracts, and rules. The fact that current software does something **does not prove it is right**. If the legacy system has a bug, faithfully copying that bug can conflict with quality goals.

For example: a function returns 0 reward points for every order because a calculation was forgotten. Tests recording current behavior will show 0 from the old version, yet if business policy requires awarding points, that is a bug to fix. **Protecting valid behavior does not mean freezing every old bug.**

## 2. Observable Contracts vs. Implementation Details

Suppose a system has a hypothetical loyalty-points policy:

- Every **10,000 VND of valid purchase** earns **1 point**.
- **Premium** customers earn **2 points per 10,000 VND block**.
- Fractional amounts below 10,000 VND earn no extra points.
- Negative amounts are invalid input and must be rejected.
- The points calculation function neither reads nor mutates external data.

This policy is the example's **behavioral contract**. Variable names, helper-method counts, and choosing `if` vs. ternary operator are **implementation details**, provided results and related commitments remain unchanged.

| Input: Valid Amount (VND) | Standard | Premium | Reason |
| ---: | ---: | ---: | --- |
| 0 | 0 | 0 | Less than one block |
| 9,999 | 0 | 0 | Short by 1 VND |
| 10,000 | 1 | 2 | Reached one full block |
| 19,999 | 1 | 2 | Remainder discarded |
| 20,000 | 2 | 4 | Two full blocks |
| -1 | Error | Error | Invalid input |

Notable in this table are **integer division precision and operation order**. A flawed refactor can go unnoticed if tests use only multiples of ten thousand.

## 3. Java Example: Behaviorally Equivalent Refactor

Suppose the current version is written as:

~~~java
public final class RewardPoints {
    private RewardPoints() {
    }

    public static long calculate(long purchaseVnd, boolean premium) {
        if (purchaseVnd < 0) {
            throw new IllegalArgumentException("purchaseVnd must be non-negative");
        }

        long completeBlocks = purchaseVnd / 10_000L;
        if (premium) {
            return completeBlocks + completeBlocks;
        }
        return completeBlocks;
    }
}
~~~

A more extensible version might be written as:

~~~java
public final class RewardPoints {
    private static final long VND_PER_POINT_BLOCK = 10_000L;
    private static final long PREMIUM_MULTIPLIER = 2L;

    private RewardPoints() {
    }

    public static long calculate(long purchaseVnd, boolean premium) {
        validatePurchase(purchaseVnd);
        long completeBlocks = purchaseVnd / VND_PER_POINT_BLOCK;
        long multiplier = premium ? PREMIUM_MULTIPLIER : 1L;
        return completeBlocks * multiplier;
    }

    private static void validatePurchase(long purchaseVnd) {
        if (purchaseVnd < 0) {
            throw new IllegalArgumentException("purchaseVnd must be non-negative");
        }
    }
}
~~~

Both implementations share identical behavior under the stated policy:

1. Both reject negative amounts with `IllegalArgumentException`.
2. Both compute **complete blocks before multiplying by the tier factor**.
3. Both return `long` and yield identical results below, at, and above 10,000 VND boundaries.
4. Neither produces side effects.

Within non-negative `long` inputs, the maximum number of blocks is `Long.MAX_VALUE / 10_000`; multiplying by 2 still fits within `long`. Hence multiplication here introduces no overflow across the defined input domain.

### A “Simplified” Version That Changes Behavior

The snippet below looks similar, yet executes operations in a different order:

~~~java
// Wrong relative to the rule "per complete 10,000 VND block".
long multiplier = premium ? 2L : 1L;
return (purchaseVnd * multiplier) / 10_000L;
~~~

For `purchaseVnd = 19_999` and `premium = true`:

| Calculation | Expression | Result |
| --- | --- | ---: |
| Per policy | `(19_999 / 10_000) * 2` | **2** |
| Reordered operations | `(19_999 * 2) / 10_000` | **3** |

This is an **implicit rounding-rule change**. For large amounts, multiplying first can also cause **`long` overflow**, whereas dividing first remains safe. Thus, familiar algebraic transformations over real numbers do not necessarily preserve results with bounded integers.

## 4. Putting a Safety Net in Place Before Changing Code

To verify whether the new version preserves valid behavior, you need **test evidence with expected results independent of the implementation**. Example in JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class RewardPointsTest {
    @ParameterizedTest
    @CsvSource({
        "0,     false, 0",
        "0,     true,  0",
        "9999,  false, 0",
        "9999,  true,  0",
        "10000, false, 1",
        "10000, true,  2",
        "19999, false, 1",
        "19999, true,  2",
        "20000, false, 2",
        "20000, true,  4"
    })
    void preservesRewardRules(long purchaseVnd, boolean premium, long expected) {
        assertEquals(expected, RewardPoints.calculate(purchaseVnd, premium));
    }

    @Test
    void rejectsNegativePurchase() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RewardPoints.calculate(-1L, true)
        );
    }
}
~~~

The `expected` values come from the business rule table. Using the same formula as the function under test to generate `expected` risks repeating the code's own bug. Even if existing tests are green, adding cases like **9,999, 10,000, 19,999, 20,000** protects places prone to accidental drift.

On the refactored code, rerun this test suite. Any failure signals a need to inspect the **specification**, **test**, and **change** to pinpoint the root cause.

### Adding General Properties

Beyond fixed examples, you can assert **invariants** implied by the policy:

- For valid amounts, points are non-negative.
- Within the same customer tier, increasing purchase amount never decreases points.
- Premium points always equal **twice** standard points for the same amount.
- Within each interval from `10_000 * n` to `10_000 * (n + 1) - 1` (with `n` non-negative and within numeric bounds), points stay constant.

Property-based testing can generate many inputs to uncover overlooked cases. Still, properties must be accepted by the business; never invent an invariant merely because it is easy to write.

## 5. Characterization Tests: When Legacy Code Lacks Clear Specs

Long-lived systems sometimes have behavior customers depend on despite incomplete documentation. Before restructuring, write **characterization tests** to record *what the current code actually does* on representative inputs.

Process:

1. Identify critical flows and interaction points with users, data, or external systems.
2. Create typical inputs, boundary values, and error scenarios.
3. Record actual outputs, events, data mutations, or exceptions of the legacy version.
4. Cross-check against existing requirements and consult business owners: which behaviors are **valid to keep**, which are **bugs to fix**, and which remain unclear.
5. Turn confirmed behaviors into regression tests with clear names and expected outcomes.

For instance, if the old system returns 3 points for a Premium customer spending 19,999 VND, a characterization test can record 3 to detect any divergence from the old version. Yet if policy confirms “2 points per **complete** 10,000 VND block,” returning 3 is a **bug**. When fixing the bug, update the test to the valid behavior of 2 and document that this change is intentional.

**Critical distinction:** characterization tests capture the **status quo**; acceptance tests verify **confirmed requirements**. Sometimes they match, and sometimes they diverge. Never treat arbitrary legacy behavior as an absolute standard of correctness.

## 6. With Side Effects, “Same Return Value” Is Still Not Enough

Consider marking an order as paid. Under a hypothetical contract, the old version must:

- Permit transitioning only from `PENDING` to `PAID`.
- Persist the state transition durably.
- Emit **one** `OrderPaid` event per successful transition.
- If the same request arrives again after payment, create no duplicate transactions or events.

Refactored code might still return `true` while sending notifications twice, or emitting the notification before persistence succeeds. That **changes observable behavior** even though the return type and value stay unchanged.

Example illustrating a divergence:

~~~java
// Risk: publishing the event before confirming persistence succeeded.
eventPublisher.publish(new OrderPaid(orderId));
repository.markPaid(orderId);
return true;
~~~

If `markPaid` fails, consumers already saw `OrderPaid` even though the order never transitioned. Simply reversing the call order:

~~~java
repository.markPaid(orderId);
eventPublisher.publish(new OrderPaid(orderId));
return true;
~~~

still **does not guarantee consistency by itself**: if saving succeeds and publishing fails, the event can be lost. For reliable event publishing tied to committed state, a design like **transactional outbox** combined with retry/idempotency may fit better. Still, evaluate the specific storage engine and transaction contract; correctness cannot be concluded from three lines alone.

Key checks here include:

| Scenario | What to Observe |
| --- | --- |
| First successful payment | Status `PAID` persisted; valid event recorded exactly once per policy |
| Duplicate request resent | No duplicate business effect created |
| Persistence fails | Never falsely report payment success |
| Temporary event-publishing error | Recovery mechanism per contract without corrupting state |
| Two contending requests | No double transition or double payment recording |

When refactoring code with I/O, tests must verify not only return values, but also **persisted state, call counts, meaningful ordering, and failure-step behavior**.

## 7. API, Data, and Exception Behavior

Implementation changes can alter public contracts even when the author only intended to “clean up code”:

| Change | Behavioral Risk | Safeguard |
| --- | --- | --- |
| Swapping JSON library | Changed field names, null handling, or date formats | Contract tests with representative payloads and published schemas |
| Rewriting SQL query | Lost result order due to missing `ORDER BY` | Check whether ordering is part of the contract; if so, enforce in query and tests |
| Switching sequential to parallel | Changed ordering or introduced race conditions | Test multi-element inputs; check side effects and concurrency |
| Merging error-handling branches | Different error codes or exception types returned | Test invalid inputs and API error mappings |
| Changing cache structure | Stale data lives longer or fails to refresh on time | Check freshness, invalidation, and retries |
| Optimizing numeric math | Different rounding or overflow behavior | Test type bounds, boundary values, and units |

Not every detail must stay frozen. For instance, key ordering inside a JSON object is rarely something clients should depend on—yet **if** a protocol or signing contract mandates canonical key ordering, changing it becomes breaking. Rely on the **actual contract** to decide what must be preserved.

Similarly, internal exception messages may not be part of the public contract, whereas **HTTP status codes**, **client error types**, **error payload structure**, or **retryability** may be mandatory interface commitments.

## 8. Comparing Before and After Equivalence

When behavior is clearly specified, combine two complementary lines of evidence:

**Specification-based testing:** compare the new version's results against **expected outcomes from rules**, covering normal, boundary, error, and side-effect cases.

**Differential testing:** run both old and new versions on identical inputs and compare relevant observations. This technique is especially helpful when replacing branch-heavy algorithms or migrating tools, as it surfaces differences the team did not anticipate.

Workflow diagram:

~~~text
          Representative input set
                    |
          +---------+---------+
          |                   |
     Old implementation  New implementation
          |                   |
     Result / trace      Result / trace
          |                   |
          +---------+---------+
                    |
        Compare committed behavioral aspects
                    |
        Difference? Verify against specification
~~~

Conditions for meaningful comparison:

- Both versions must run with **equivalent** data and configuration; control time, randomness, and external state whenever they affect output.
- When comparing side effects, use test environments or fakes/spies; **never send duplicate real operations** to payment systems or users.
- Compare only properties that must be preserved; e.g., exact millisecond runtime should not be forced equal unless contracted.
- If the old version violated the specification, a difference in the new version may be an **intended bug fix**. Classify deliberately—never make old tests green by reintroducing a bug.

For `RewardPoints`, differential tests can generate many valid `purchaseVnd` values and verify old and new versions award identical points. Specification-based tests are still needed to catch cases where **both versions are wrong**.

## 9. Refactoring Workflow That Preserves Valid Behavior

A concise, evidence-based workflow:

1. **Define scope:** restructuring, optimizing performance, swapping a dependency, or changing requirements? Record which behaviors stay fixed and what changes intentionally.
2. **Clarify the contract:** consult product requirements, API docs, rule tables, sample data, and acceptance criteria. Confirm unclear points before treating them as invariants.
3. **Establish a baseline:** run existing tests and add boundary, error, state, and side-effect tests. If legacy code is obscure, use characterization tests to discover current behavior.
4. **Break changes into small steps:** rename, extract methods, move logic, and swap algorithms in reviewable increments. Run tests after each meaningful step.
5. **Verify both behavior and environment:** run relevant unit, integration, and contract tests; test sanitized real data or representative simulations. Measure performance changes under appropriate load.
6. **Review every difference:** separate refactor bugs, approved requirement changes, and previously buggy legacy behavior. Update tests, docs, and code accordingly.
7. **Deploy observably:** for high-risk changes, monitor error rates, business outcomes, external call counts, and alerts; keep a rollback plan if regressions appear.

Keep every change small enough that reviewers clearly see **what the code did before, what it does after, and what evidence proves valid behavior was preserved**.

## 10. Common Conceptual Pitfalls

| Misconception | Why It Is Insufficient | How to Verify |
| --- | --- | --- |
| “Only structural changes means zero bugs” | Refactors can still alter operators, evaluation order, exceptions, or side effects | Run behavioral tests and inspect diffs |
| “100% coverage means it is safe” | Coverage does not prove complete scenarios or expected outcomes | Add rule- and boundary-based tests |
| “Matching outputs between both versions is enough” | Both may be wrong; side effects may differ | Use acceptance tests and inspect state/I/O |
| “Small edits don't need test reruns” | One operator or precedence change can break thresholds | Run regression tests covering the modified area |
| “Legacy code is the absolute truth” | Legacy bugs are also current behavior | Confirm with business owners before preserving |
| “Renaming or reordering fields won't affect clients” | API/JSON schemas and ordered outputs can be contractual | Run consumer contract tests |

## 11. Self-Check Exercise

A points system follows the policy from Section 2. A developer wants to optimize by replacing:

~~~java
long blocks = purchaseVnd / 10_000L;
return premium ? blocks * 2 : blocks;
~~~

with:

~~~java
return premium
    ? purchaseVnd / 5_000L
    : purchaseVnd / 10_000L;
~~~

**Question A.** Are the two versions always equivalent across non-negative inputs?

**Question B.** Pick a concrete value to prove your conclusion.

**Question C.** If you want to replace the hardcoded calculation with a customer-tier configuration table, which rules and test scenarios must be protected before making the change?

### Answer Hints

**A.** No. For the Premium tier, dividing by `5_000` alters the truncation rule compared to “count full 10,000 blocks, then multiply by 2.”

**B.** For `purchaseVnd = 9_999`, the old version returns `(9_999 / 10_000) * 2 = 0`, while the new version returns `9_999 / 5_000 = 1`. Both use integers, yet **they do not preserve the same behavior**. For `purchaseVnd = 19_999`, old returns 2, new returns 3.

**C.** Confirm thresholds and multipliers per tier, per-block rounding rules, negative-total rejection, numeric type limits, absence of side effects, and fallback behavior for unsupported tiers. Tests should cover values adjacent to thresholds, every tier, large valid numbers, invalid inputs, and integrations supplying the purchase amount.

## Key Takeaways

**Preserving valid behavior when changing implementations** means keeping **committed results, states, and side effects** intact while improving internal structure for readability and maintainability. Achieving this requires **accurate specifications**, **meaningful regression tests**, **observation of side effects**, and **checking every discrepancy against requirements**. Legacy code is an important reference, yet confirmed requirements remain the final measure of correctness.
