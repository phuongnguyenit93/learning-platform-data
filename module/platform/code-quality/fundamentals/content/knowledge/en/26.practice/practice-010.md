# Performing a Small Refactoring With Before-and-After Evidence

> **Chapter:** Practice  
> **Module:** CODE_QUALITY_FUNDAMENTALS — understanding the attributes that make source code reliable, understandable, and changeable.

## Learning Objectives

After completing this practice lesson, you can:

1. Select a small refactoring scope based on observable pain and a clear objective.
2. Distinguish behavior-preserving refactoring from bug fixes and business changes.
3. Capture current behavior with characterization tests before changing structure.
4. Gather pre-refactor baseline evidence: tests, outputs, dependency scope, and relevant metrics.
5. Perform one small transformation that can be reviewed and reverted independently.
6. Re-run the exact same checks afterward and compare outcomes under matching conditions.
7. Evaluate success using behavioral and structural evidence rather than line counts or "looks cleaner" impressions.
8. Handle test failures, detect unintended behavioral changes, and decide whether to proceed, fix, or roll back.
9. Present before-and-after results so teammates can verify and maintain the change.

## 1. Small Refactoring Is Targeted Structural Change

Refactoring means changing the internal organization of code to make it easier to understand, test, or modify while preserving its defined external behavior.

A small refactoring typically has these traits:

- **Narrow scope:** one function, one policy, one dependency, or one module boundary.
- **Concrete goal:** remove duplicated business knowledge, name a responsibility clearly, or create a seam for testing.
- **Clear verification path:** knowing which tests must stay unchanged and which evidence will shift.
- **Easy to review:** a focused diff that avoids mixing mass formatting, renames, and business-rule changes.
- **Reversible:** if a regression surfaces, you can revert that single step without undoing a huge rewrite.

For instance, consolidating a duplicated discount rule shared by quoting and checkout into a single named policy is a small refactoring—provided both places genuinely share the same contract. Rewriting the entire sales module, changing APIs, altering schemas, and tweaking pricing rules simultaneously is no longer a small, easily evaluated step.

### How Refactoring Differs From Bug Fixing

| Change Type | What Changes | Example |
| --- | --- | --- |
| **Behavior-preserving refactoring** | Internal structure | Extracting an identical VIP rule into a shared policy |
| **Bug fix** | Wrong output replaced with spec-compliant output | Fixing a threshold check that missed eligible orders |
| **Business change** | Product contract or rules | Raising the VIP discount from 10% to 12% |
| **Compatibility change** | API, schema, data, or consumer behavior | Renaming a public JSON field |

A single PR may occasionally require multiple change types, yet you must state which is happening and test each accordingly. If two implementations currently give different results, unifying them may also fix a bug. Confirm the spec and document the behavior fix explicitly; never label the whole effort a behavior-preserving refactor.

## 2. Practice Exercise: Removing Duplication of a VIP Pricing Policy

Let us use a small Java example. A system has two flows:

- `QuoteService` calculates the amount displayed in a quote.
- `CheckoutService` calculates the amount due before creating a payment transaction.

Confirmed policy for this exercise:

1. `subtotalVnd` is a non-negative integer in VND.
2. VIP customers receive a 10% discount when the subtotal is **1,000,000 VND or more**.
3. The discount is `subtotalVnd` divided by 10 via integer division, rounding down the discounted VND.
4. Non-VIP customers receive no discount under this policy.
5. Given the same subtotal and VIP status, quoting and checkout must return the same amount under this policy.
6. This example excludes tax, shipping fees, vouchers, and payment side effects.

This is a hypothetical contract for practice. In a real system, confirm the rules with the business owner before turning them into test expectations.

### Observed Problem

Both services duplicate the threshold, condition, and discount formula. Whenever the policy changes, a developer must locate and edit both places. Missing one causes customers to see one price in the quote and get charged another at checkout.

The refactoring goal is **a single owner for the VIP pricing policy**, while keeping both use cases as separate services.

## 3. Step 1 — Define Scope and What Must Not Change

Before touching code, state the goal in one or two sentences:

> "Consolidate the VIP discount calculation shared by quoting and checkout into a single named policy. Preserve outputs for all valid inputs and keep rejecting negative subtotals."

Then write explicit scope boundaries:

**In Scope**

- The VIP threshold rule.
- Formula and rounding logic.
- Both callers: quoting and checkout.
- Tests proving both the policy and callers use that policy.

**Out of Scope**

- Changing discount rate or business threshold.
- Adding currencies beyond VND.
- Changing tax, shipping, or voucher models.
- Rewriting checkout or payment gateways.
- Modifying unrelated public APIs.

### Invariants to Preserve

| Input | Expected Output |
| --- | ---: |
| VIP, 999,999 VND | 999,999 VND |
| VIP, 1,000,000 VND | 900,000 VND |
| VIP, 1,000,005 VND | 900,005 VND |
| Non-VIP, 1,200,000 VND | 1,200,000 VND |
| Negative subtotal | Throws `IllegalArgumentException` |

This table is an independent oracle from the contract. It catches cases where both implementations share the same bug while agreeing with each other.

## 4. Step 2 — Inspect Callers and Dependencies Before Editing

Do not stop at seeing two methods with similar lines. Verify:

- Do quoting and checkout truly follow the same VIP policy?
- Is the passed subtotal pre-discount or already adjusted?
- Are units whole VND in both flows?
- Are rounding rules identical?
- Do the two flows differ in status, timing, or permission rules?
- Are there any other callers of either method?
- Do the methods hold side effects or transactions that must stay inside the service?

If quoting uses current policy while finalized invoices must retain historical pricing, both places may look identical today while having different reasons to change. Never merge them merely because today's formula matches.

### Brief Dependency Map

~~~text
QuoteController
    -> QuoteService
        -> VIP rule (copy A)

CheckoutController
    -> CheckoutService
        -> VIP rule (copy B)
        -> PaymentGateway
~~~

We only want to relocate ownership of the VIP rule. Controllers, payment gateways, and transaction boundaries need not change in this step.

## 5. Step 3 — Record Pre-Refactor Baseline Evidence

Pre-refactor evidence answers: **how did the system behave before the change, and what did we verify?**

Record enough details to compare later:

| Evidence | Pre-Refactor Record | Purpose |
| --- | --- | --- |
| Commit or revision | Working base revision ID | Pinpoints exact starting state |
| Relevant tests | Test suite and run results | Establishes initial status |
| Boundary input outputs | Expected versus actual values | Protects the contract |
| Policy ownership count | Two methods defining the same rule | Measures structural change |
| Callers | Quoting and checkout | Ensures no flow is missed |
| Build/static checks | Pre-change check output | Separates pre-existing issues from new ones |
| Performance | Record only if speed is a goal | Prevents unmeasured performance claims |

You do not need every system metric for a small refactor. Record evidence tied directly to the goal and risks of the change.

### Running Baseline Tests

Run the commands supported by the project with the exact configuration you will re-run afterward. Illustrative example:

~~~bash
./gradlew test --tests "*Pricing*"
~~~

Or with Maven:

~~~bash
mvn -Dtest=PricingTest test
~~~

Adjust task names and test patterns to fit the project. Do not run both commands if the repository uses only one build tool.

If baseline tests fail:

1. Identify whether the failure is pre-existing, environmental, or from unsaved edits.
2. Re-run under identical conditions if flakiness is suspected.
3. Document failing tests and known causes.
4. Never adjust test assertions just to get a green baseline before understanding the behavior.

A red baseline is not an excuse to skip tests—it is a fact to resolve or document before proceeding.

## 6. Step 4 — Add Characterization Tests Before Extracting

If clear tests are missing, add tests documenting current behavior. Here, confirm both flows follow the agreed policy.

### Code Before Refactoring

~~~java
final class QuoteService {
    private static final long VIP_THRESHOLD_VND = 1_000_000L;

    long amountDueVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (vip && subtotalVnd >= VIP_THRESHOLD_VND) {
            return subtotalVnd - subtotalVnd / 10;
        }

        return subtotalVnd;
    }
}
~~~

~~~java
final class CheckoutService {
    private static final long VIP_THRESHOLD_VND = 1_000_000L;

    long amountDueVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (vip && subtotalVnd >= VIP_THRESHOLD_VND) {
            return subtotalVnd - subtotalVnd / 10;
        }

        return subtotalVnd;
    }
}
~~~

Both methods hold the same decision in two places. Tests can check concrete expected values:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class PricingCharacterizationTest {
    private final QuoteService quote = new QuoteService();
    private final CheckoutService checkout = new CheckoutService();

    @ParameterizedTest
    @CsvSource({
        "999999, true, 999999",
        "1000000, true, 900000",
        "1000005, true, 900005",
        "1200000, false, 1200000"
    })
    void bothFlowsFollowTheConfirmedVipPolicy(
            long subtotalVnd,
            boolean vip,
            long expectedVnd
    ) {
        assertEquals(expectedVnd,
                quote.amountDueVnd(subtotalVnd, vip));
        assertEquals(expectedVnd,
                checkout.amountDueVnd(subtotalVnd, vip));
    }

    @Test
    void bothFlowsRejectNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> quote.amountDueVnd(-1L, true));
        assertThrows(IllegalArgumentException.class,
                () -> checkout.amountDueVnd(-1L, true));
    }
}
~~~

This test suite plays two roles:

- Verifies specific outcomes against the contract.
- Verifies both execution paths obey those outcomes.

Do not merely assert that quote equals checkout. If both wrongly return 910,000 VND at the threshold, a pure equality check still passes. Independent expected values catch that discrepancy.

### If Characterization Tests Expose a Difference

Suppose checkout returns 1,000,000 VND at the threshold while quote returns 900,000 VND. Pause consolidation and verify the spec:

- Is the difference a defect?
- Is there a separate promotion or state involved?
- Does one caller pass a different subtotal?
- Did the rule change without updating one caller?

If the spec confirms a bug, record the bug fix explicitly and inspect its blast radius. Only after agreeing on the right behavior should you refactor, or split the two changes for clearer review.

## 7. Step 5 — Choose One Small Transformation

Here the transformation is **Extract Class / Policy**:

1. Create `VipPricingPolicy`.
2. Move the threshold and formula into the policy.
3. Have `QuoteService` and `CheckoutService` accept the policy via constructor.
4. Keep payment logic, controllers, and historical data out of the policy.
5. Delete both duplicates once callers delegate to the shared policy.

A domain-named policy is far clearer than `CommonUtils` or `DiscountHelper` because it reveals who owns the decision and what that decision is.

There is no need to add a new dependency-injection framework for this exercise. Wire dependencies via constructors in the application's composition root.

## 8. Step 6 — Apply the Refactoring

### Code After Refactoring: One Policy Owner

~~~java
final class VipPricingPolicy {
    private static final long VIP_THRESHOLD_VND = 1_000_000L;

    long amountDueVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (vip && subtotalVnd >= VIP_THRESHOLD_VND) {
            long discountVnd = subtotalVnd / 10;
            return subtotalVnd - discountVnd;
        }

        return subtotalVnd;
    }
}
~~~

### Both Callers Retain Separate Responsibilities

~~~java
import java.util.Objects;

final class QuoteService {
    private final VipPricingPolicy vipPricing;

    QuoteService(VipPricingPolicy vipPricing) {
        this.vipPricing = Objects.requireNonNull(vipPricing);
    }

    long amountDueVnd(long subtotalVnd, boolean vip) {
        return vipPricing.amountDueVnd(subtotalVnd, vip);
    }
}
~~~

~~~java
import java.util.Objects;

final class CheckoutService {
    private final VipPricingPolicy vipPricing;

    CheckoutService(VipPricingPolicy vipPricing) {
        this.vipPricing = Objects.requireNonNull(vipPricing);
    }

    long amountDueVnd(long subtotalVnd, boolean vip) {
        return vipPricing.amountDueVnd(subtotalVnd, vip);
    }
}
~~~

### Wiring Dependencies at Initialization

~~~java
VipPricingPolicy vipPricing = new VipPricingPolicy();

QuoteService quoteService = new QuoteService(vipPricing);
CheckoutService checkoutService = new CheckoutService(vipPricing);
~~~

In a real application, the composition root or DI container creates and wires dependencies. Both services retain their own transactions, authorization, I/O, and contracts; the policy owns only the VIP calculation rule.

### Why Is This a Small Step?

- Only one policy moved.
- Both callers kept their APIs and purpose.
- Neither formula nor threshold changed.
- No side effects were added.
- Existing pre-written tests validate it immediately.
- If a regression occurs, the focused diff makes root cause and rollback straightforward.

## 9. Step 7 — Re-Run the Same Evidence After Refactoring

Re-run **the exact same test suite, environment, and configuration** used for the baseline. If you ran pricing tests before, re-run them afterward, then expand to broader caller/dependency tests if warranted.

Policy tests after refactoring:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class VipPricingPolicyTest {
    private final VipPricingPolicy policy = new VipPricingPolicy();

    @ParameterizedTest
    @CsvSource({
        "999999, true, 999999",
        "1000000, true, 900000",
        "1000005, true, 900005",
        "1200000, false, 1200000"
    })
    void calculatesAmountUsingTheConfirmedPolicy(
            long subtotalVnd,
            boolean vip,
            long expectedVnd
    ) {
        assertEquals(expectedVnd,
                policy.amountDueVnd(subtotalVnd, vip));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.amountDueVnd(-1L, true));
    }
}
~~~

And tests verifying both callers use the policy:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PricingCallersTest {
    @Test
    void quoteAndCheckoutUseTheSamePolicy() {
        VipPricingPolicy policy = new VipPricingPolicy();
        QuoteService quote = new QuoteService(policy);
        CheckoutService checkout = new CheckoutService(policy);

        assertEquals(900_000L,
                quote.amountDueVnd(1_000_000L, true));
        assertEquals(900_000L,
                checkout.amountDueVnd(1_000_000L, true));
    }
}
~~~

Policy tests protect the rule; caller tests protect wiring. Testing only the policy lets a service accidentally retain its old duplicate code. Testing only whether callers match lets both fail together. You need both independent expectations and call-path verification.

## 10. Step 8 — Compare Before-and-After Evidence

A before-and-after report must state **what remained constant and what changed**.

| Evidence | Before Refactor | After Refactor | Interpretation |
| --- | --- | --- | --- |
| Below threshold | 999,999 VND | 999,999 VND | Behavior preserved |
| At threshold | 900,000 VND | 900,000 VND | Boundary preserved |
| Subtotal 1,000,005 | 900,005 VND | 900,005 VND | Integer-division rule preserved |
| Non-VIP | No discount | No discount | Behavior preserved |
| Negative subtotal | Throws exception | Throws exception | Validation preserved |
| Where policy is defined | Two methods | One policy | Structure simplified |
| Business callers | Quote and checkout | Quote and checkout | Use-case boundaries preserved |
| Tests | Characterization tests | Policy + caller tests | Evidence cleanly layered |

Values in this table are **expected results for the practice exercise**, not output from an actual build run. When applying this to a real repository, plug in actual test-runner output and revision IDs.

### Minimal Before-and-After Report

~~~text
Goal:
  Consolidate shared VIP pricing policy under one owner.

Scope:
  QuoteService, CheckoutService, VipPricingPolicy, and related tests.

Before Evidence:
  - 2 definitions duplicating threshold and formula.
  - Characterization tests: [actual run result].
  - Build/static checks: [actual result].

Changes:
  - Added VipPricingPolicy.
  - Both services receive policy via constructor.
  - Deleted both duplicate VIP calculations.

After Evidence:
  - Same baseline tests: [actual run result].
  - Policy tests: [actual run result].
  - Caller tests: [actual run result].
  - Diff/checks: [actual result].

Conclusion:
  - Behavior: preserved across tested cases.
  - Structure: single policy owner replacing two copies.
  - Limits: performance unmeasured because speed was not a goal.
~~~

Never write "all tests pass" if only a subset ran. State the exact verification scope and what remains unverified.

## 11. Which Evidence Fits Which Goal?

No single number proves a refactoring succeeded. Match evidence to the objective:

| Refactoring Goal | Appropriate Before/After Evidence |
| --- | --- |
| Remove duplicated business logic | Count of rule owners, per-caller tests, contract-aligned outputs |
| Isolate dependencies for testability | Controllable via fakes, tests run without external services |
| Clarify naming and responsibilities | Reviewers can locate where to change policy and explain each class's job |
| Reduce coupling | Fewer affected dependencies/callers per change, cleaner module boundaries |
| Improve performance | Benchmarks under identical workload, data, config, and environment |
| Reduce recurring defects | Regression tests, failure-mode incidents, post-change observation window |
| Speed up CI | p50/p95 durations across sufficient runs, flake rate, and preserved check depth |

### Never Use Line Count as Sole Evidence

Line counts can rise after refactoring due to better naming, validation, or tests. That does not mean refactoring failed. Conversely, deleting 50 lines does not prove responsibilities became clearer.

Better questions:

- How many places are allowed to define a single policy?
- Do developers know exactly where to edit it?
- Do callers retain proper responsibilities?
- Do tests catch critical deviations?
- Is the blast radius of future edits smaller and more predictable?

## 12. If Tests Fail After Refactoring

Do not rush to change expected values to force green tests. Classify the failure:

1. **Refactoring regression:** new structure accidentally altered behavior.
2. **Test did not reflect the contract:** baseline test encoded an old bug or wrong expectation.
3. **Missing caller/wiring test:** policy is right yet one service still calls old code or is miswired.
4. **Environment issue:** test depends on timezone, DB, shared state, or execution order.
5. **Unrelated edit crept in:** an out-of-scope change altered behavior.

### Investigation Workflow

- Identify the first failing test and triggering input.
- Compare actual output against the confirmed contract.
- Inspect the smallest diff related to the failure.
- If it is a regression, fix the implementation or revert the step.
- If it is a legacy defect, separate the behavior fix and update the test with an explicit rationale.
- Re-run the exact test and check affected callers.

A failing test is evidence demanding explanation, not an annoyance to silence.

## 13. When Legacy Code Lacks Reliable Tests

You cannot always write characterization tests right away. Legacy code may couple tightly to databases, system clocks, or global singletons.

In that case:

1. Pick an observable flow via API, logs, or persisted output.
2. Build a small, reproducible data fixture.
3. Record inputs, environment state, and outputs.
4. Where needed, introduce one small seam such as `Clock`, repository, or gateway adapter.
5. Write tests at the closest verifiable boundary.
6. Do not expand refactoring into areas lacking verification paths.

For example, if `CheckoutService` cannot be tested in isolation because it instantiates its own gateway, inject `PaymentGateway` via constructor first and pass a fake in tests. Yet while refactoring pricing policy, do not simultaneously rewrite the whole payment flow unless required to protect behavior.

### When Behavior Cannot Be Proven Yet

Narrow the change or add observability first. Deferring a refactor is valid when no reliable way exists to catch regressions. Stating "no tests exist yet for the timeout path" beats claiming safety without proof.

## 14. Inspecting the Diff and Change Scope

After tests pass, review your own diff like an independent reviewer:

- Did only relevant files and responsibilities change?
- Are there unnecessary whole-file formatting diffs?
- Did any public API or schema change unintentionally?
- Did business formulas or branching logic shift?
- Were unnecessary new dependencies added?
- Were any tests deleted or weakened in contract coverage?
- Do leftover comments, TODOs, or old constructors leave two parallel implementations alive?
- Is any dead code left behind after migrating callers?

Useful inspection commands depending on project setup:

~~~bash
git diff --check
git diff --stat
git diff
~~~

`git diff --check` catches certain whitespace mistakes; it does not prove logic is right. `git diff --stat` summarizes touched files and line counts. Reading the actual diff remains essential.

## 15. When to Roll Back Instead of Patching Forward

Roll back the refactoring step when:

- Critical behavior changed and the cause is unclear.
- The diff sprawled across many parts beyond scope control.
- Baseline tests cannot reproduce reliably and no alternative evidence exists.
- The new boundary created unexpected coupling or side effects.
- Data or APIs risk breaking without a migration plan.
- Remaining time is insufficient for safe verification.

Rolling back is not personal failure; it is a risk-control tool. Once back in a safe state, record what was missing: tests, specifications, fixtures, seams, or decision owners.

For changes already deployed to production, rollbacks must follow release and data procedures; never assume `git revert` suffices if irreversible migrations or side effects already ran.

## 16. Common Practice Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Starting with mass renames/formatting | Huge diffs hiding real changes | Touch only what the goal requires |
| Skipping a baseline | Cannot tell old defects from refactor regressions | Run tests and record base revision beforehand |
| Comparing callers only to each other | Both may share the same bug | Use independent expected values from the spec |
| Merging genuinely distinct policies | Editing one domain rule breaks another | Verify reasons to change and ownership |
| Editing failing expected values without investigating | Masks regressions | Verify contract and root cause |
| Mixing refactoring with business changes | Unclear which change tests protect | Separate commits/PRs or document each clearly |
| Running only unit tests | Misses wiring, SQL, API, or transactions | Run integration/contract tests at affected boundaries |
| Measuring performance with no hypothesis | Wastes time and invites false claims | Benchmark only when speed is an explicit goal |
| Deleting old tests once new ones exist | Risks losing caller or regression checks | Compare covered contracts before deleting |
| Leaving legacy construction paths open indefinitely | Callers keep bypassing the new seam | Migrate callers and plan removal |

## 17. Writing a Refactor Report Others Can Verify

A concise report covers:

- **Problem:** what cost or risk existed?
- **Goal:** which structural change was intended?
- **Behavior to preserve:** which cases and contracts?
- **Changes:** the exact transformation performed.
- **Before/after evidence:** tests, outputs, checks, and scope.
- **Limitations:** what was not tested or measured.
- **Remaining risks:** any required follow-ups.

### Example Report

> "Both quoting and checkout services duplicated the VIP pricing rule. I introduced `VipPricingPolicy`, switched both callers to constructor injection, and removed the two copies. Below-threshold, exact-threshold, rounding, non-VIP, and negative-subtotal behaviors remain unchanged per specification tests. Both policy and caller tests pass in the project environment. Performance was not measured because speed was not a goal. Shipping fees and vouchers remain separate policies."

The report states changes and evidence rather than claiming "code quality jumped 50%" without a valid metric.

## 18. Extension Exercise: Pick One Small Refactor in Your Own Code

Choose an issue describable in one sentence:

- A business rule duplicated in two places.
- A method mixing clock reads with calculation.
- A service instantiating its own HTTP client or repository.
- A function name failing to convey units or output meaning.
- A class holding two responsibilities that change independently.
- A flaky test tied to global state.

### Follow This Worksheet

~~~text
PROBLEM
  Location:
  Observable symptom:
  Cost or risk:

GOAL
  One concrete structural change:
  Out of scope:

BEHAVIOR TO PRESERVE
  Inputs:
  Expected outputs:
  Boundary cases:
  Errors / contract:

BEFORE EVIDENCE
  Revision:
  Tests run:
  Results:
  Additional checks:

TRANSFORMATION
  Step 1:
  Step 2:
  Step 3:

AFTER EVIDENCE
  Same baseline tests:
  New tests:
  Diff / checks:
  Behavioral outcome:
  Structural change:

LIMITATIONS
  Not tested:
  Remaining risks:
  Who needs to review:
~~~

Do not pick the biggest problem. Pick one that is valuable, testable, and cleanly reversible.

## 19. Checklist Before Finishing a Small Refactor

### Before Editing

- [ ] I described the problem with a concrete observation.
- [ ] The refactoring goal has a small, clear scope.
- [ ] I separated refactoring from bug fixes and business changes.
- [ ] I inspected relevant callers, dependencies, and ownership.
- [ ] Contracts and boundary cases are confirmed.
- [ ] I ran and recorded an appropriate baseline.

### While Editing

- [ ] Each step applies one explainable transformation.
- [ ] No unrelated formatting or mass renames are mixed in.
- [ ] Callers retain proper responsibilities.
- [ ] Tests verify behavior independently rather than just comparing two implementations.
- [ ] Any discovered defects are documented and handled deliberately.

### After Editing

- [ ] I re-ran the exact same baseline tests under matching conditions.
- [ ] New tests verify structural goals or protected boundaries.
- [ ] I inspected the diff and verified touched files stay in scope.
- [ ] I compared before-and-after evidence aligned with the goal.
- [ ] I made no unmeasured performance claims.
- [ ] I documented untested areas and remaining risks.
- [ ] I can roll back this step cleanly if needed.
- [ ] Reviewers can understand the rationale and verify the outcome.

## 20. Self-Check Questions

1. How does behavior-preserving refactoring differ from bug fixing?
2. Why bound scope before starting?
3. What evidence belongs in a pre-refactor baseline?
4. How do characterization tests help when business docs are incomplete?
5. Why can tests that only compare quote against checkout miss bugs?
6. What is an independent test oracle?
7. When two callers produce different outputs, what must happen before merging them?
8. Why inspect callers and dependencies before extracting a policy?
9. Which step in the example established a single owner for the VIP policy?
10. Why should both services keep separate responsibilities after sharing a policy?
11. Which two distinct risks do policy tests and caller tests protect against?
12. Why re-run the exact same test suite after refactoring?
13. Which conditions make before-and-after comparisons unfair?
14. When should you benchmark and when should you skip it?
15. Does a drop in line count prove better maintainability?
16. If a test fails after refactoring, why shouldn't you update expected values right away?
17. When should you roll back rather than keep patching forward?
18. If no tests exist yet, how can you establish pre-refactor evidence?
19. Which limitations must a refactor report disclose?
20. Pick one small change in a system you know and fill out the before-and-after evidence worksheet.

## Key Takeaways

**A high-quality small refactor begins with an observable problem, protects behavior with pre-change evidence, applies one narrow transformation, and re-verifies under matching conditions.** Confirm contracts, read callers, write characterization tests, record a baseline, change incrementally, and compare afterward. When tests fail, investigate root causes rather than forcing green passes by editing expectations arbitrarily. Report both what was proven and what limits remain. The goal is making structure easier to understand and modify while keeping code **reliable, understandable, and changeable**.
