# Tests That Execute Code Without Detecting Bugs

A test suite can pass, report high code coverage, and still let serious business defects escape. The reason is that **executing a line of code does not mean verifying that line produces the right result**. Testing only catches defects when it creates a situation that exposes the bug, has a mechanism for determining expected outcomes, and asserts strongly enough to detect discrepancies.

This lesson belongs to the **Test Evidence** chapter of **CODE_QUALITY_FUNDAMENTALS**. The module's goal is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. The focus here is reading test evidence properly: distinguishing **executed code** from **verified behavior**, spotting weak “green” tests, and improving regression-detection capability.

## 1. What does a test need to prove?

A useful test typically has three parts:

1. **Arrange:** set up required input data, state, or dependencies.
2. **Act:** invoke the behavior under verification.
3. **Assert:** compare observed results against predetermined correctness criteria.

For example, the business rule is: **orders of 500,000 VND or more receive free shipping**. A test needs not only to call the function with a 500,000 VND order, but also to verify that the **returned fee equals 0 VND**.

If the test merely calls the function without checking the outcome, it may prove “the function did not throw an exception during this run”, yet fail to prove the function calculated the fee correctly.

### 1.1. Four crucial questions

| Question | If the answer is “no” |
| --- | --- |
| Does the test **put the code into the defect-relevant situation**? | Error branches, boundary conditions, or target states may never appear |
| Does the test **observe the consequence of the defect**? | The bug may occur yet remain invisible from the assertion point |
| Does the test **know the expected outcome independently of the code under test**? | It may compare two identical wrong values and still pass |
| Does the test **fail when the outcome is wrong**? | Overly weak assertions or swallowed exceptions can yield false green runs |

The first three factors are commonly referred to as **reachability/triggering**, **observability**, and **test oracle**—the basis for deciding what is right. Asserting and failing properly ensures real deviations fail the test.

## 2. Coverage shows code was executed, not verified

**Code coverage** is a family of metrics describing which parts of code executed during test runs. Coverage helps spot untouched areas, yet does not directly measure assertion quality.

| Measure | What does it reflect? | What cannot be concluded |
| --- | --- | --- |
| **Line coverage** | Which executable lines were traversed | Whether outcomes of those lines were verified |
| **Statement coverage** | Whether tool-counted statements executed | Whether data and error cases are sufficient |
| **Branch coverage** | How many modeled control-flow directions were traversed | Whether all boundary values or sub-conditions were tried |
| **Method coverage** | Which methods were called at least once | Whether all behaviors of the method were confirmed |
| **Condition/decision coverage** | Certain truth values of conditions/decisions were exercised | Whether key combinations or independent effects of each condition were proven |
| **Path coverage** | Which execution paths were considered | Whether all paths are feasible or exhaustively testable in real programs |

Counting rules for branches, conditions, and paths **vary by tool, language, compiler, and bytecode representation**. Do not assume two reports from different tools share the same rules. In Java, bytecode-based coverage tools may report more branches than the number of `if` statements visible in source code.

A “100% line coverage” result means the lines counted within the report scope were executed, **not** that the software has zero defects.

### 2.1. Why are high coverage and defect-detection effectiveness different things?

A line such as:

~~~java
return subtotalVnd > 500_000L ? 0L : 30_000L;
~~~

can be executed with both a 400,000 VND order and a 600,000 VND order. Both outputs match expectations so tests pass, yet **exactly 500,000 VND** is still wrong.

The defect is not inside an unexecuted branch. It sits right on the **boundary dividing the two branches**. To catch it, choose inputs at the threshold and assert the fee is waived.

## 3. Complete example: good coverage yet still missing a boundary bug

### 3.1. Business specification

Suppose shipping fees are:

- Order subtotal is non-negative.
- If subtotal is **500,000 VND or more**, fee is **0 VND**.
- If subtotal is below the threshold, fee is **30,000 VND**.

The Java version below contains an intentional bug:

~~~java
final class ShippingPolicy {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    static long feeVnd(long subtotalVnd) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "subtotalVnd must not be negative");
        }

        // BUG: should be >= instead of >.
        if (subtotalVnd > FREE_THRESHOLD_VND) {
            return 0L;
        }
        return STANDARD_FEE_VND;
    }
}
~~~

Defect: for **subtotalVnd = 500_000L**, the function returns 30,000 VND, violating the “or more” rule.

### 3.2. Suite traversing both directions yet skipping exact threshold

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingPolicyIncompleteTest {
    @Test
    void waivesFeeAboveThreshold() {
        assertEquals(0L, ShippingPolicy.feeVnd(600_000L));
    }

    @Test
    void chargesFeeBelowThreshold() {
        assertEquals(30_000L, ShippingPolicy.feeVnd(400_000L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingPolicy.feeVnd(-1L));
    }
}
~~~

This test suite traverses:

- Negative and non-negative input validation branches.
- Free-shipping branch when above threshold.
- Standard-fee branch when below threshold.

Under basic branch counting for this snippet, all main directions ran. A coverage report can therefore look very high—even covering 100% of counted branches. **However, no test invokes 500,000 VND**, so all three tests pass despite the policy failing at that amount.

### 3.3. Adding assertions right at the risk point

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingPolicyBoundaryTest {
    @Test
    void waivesFeeAtExactThreshold() {
        assertEquals(0L, ShippingPolicy.feeVnd(500_000L));
    }

    @Test
    void chargesFeeJustBelowThreshold() {
        assertEquals(30_000L, ShippingPolicy.feeVnd(499_999L));
    }

    @Test
    void waivesFeeJustAboveThreshold() {
        assertEquals(0L, ShippingPolicy.feeVnd(500_001L));
    }
}
~~~

The **waivesFeeAtExactThreshold** test fails against the buggy implementation. To fix it, replace:

~~~java
if (subtotalVnd > FREE_THRESHOLD_VND) {
~~~

with:

~~~java
if (subtotalVnd >= FREE_THRESHOLD_VND) {
~~~

After the fix, the boundary tests along with earlier tests help prove the rule works properly at those specific inputs. They still **do not prove every case of the entire system**: taxes, promotions, overflow limits, or integration issues may still require separate evidence.

**Core lesson:** coverage reminds us code executed; **selecting data at thresholds and using independent test oracles** catches bugs.

## 4. Types of “green” tests that lack defect-detection power

### 4.1. Tests checking only for no exception

~~~java
@Test
void smokeTest() {
    assertDoesNotThrow(() -> ShippingPolicy.feeVnd(500_000L));
}
~~~

This test passes even if the shipping fee returns 30,000 VND. It only proves the call threw no exception in that case. If the goal is a **smoke test checking startup**, that may be fine. If the goal is **verifying fee correctness**, it is insufficient.

Add a business value assertion:

~~~java
assertEquals(0L, ShippingPolicy.feeVnd(500_000L));
~~~

### 4.2. Tests asserting only non-null or “reasonable-looking” values

~~~java
@Test
void returnsFee() {
    long fee = ShippingPolicy.feeVnd(500_000L);
    assertTrue(fee >= 0L);
}
~~~

Both 0 VND and 30,000 VND are non-negative, so the test detects no discrepancy. Broad assertions like “non-negative price” are useful for **general invariants**, yet cannot replace asserting the free-shipping rule at the threshold.

A good test suite can include **both**: exact business assertions for key cases and invariant checks across broad input spaces.

### 4.3. Tests comparing a result with itself

~~~java
long actual = ShippingPolicy.feeVnd(500_000L);
assertEquals(actual, actual);
~~~

This assertion carries no independent information about behavior. It passes for any returned `long` value and cannot verify the right fee. A similar error occurs when computing **expected** with the same flawed expression copied directly from the code under test.

**Expected values must come from specifications, decision tables, confirmed examples, or an independent trustworthy source**, never from the function under test itself.

### 4.4. Tests performing actions without observable assertions

~~~java
@Test
void executesCalculation() {
    ShippingPolicy.feeVnd(500_000L);
}
~~~

This case can increase coverage without checking the return value. For a **void** method, you often need to inspect state changes, persisted records, emitted messages, or observable behavior at the corresponding boundary. Adding just any random assertion is not enough either.

### 4.5. Swallowed exceptions letting the test complete normally

~~~java
@Test
void dangerousExceptionHandling() {
    try {
        performOperation();
    } catch (Exception ignored) {
        // Test does not fail, so unexpected errors can go unnoticed.
    }
}
~~~

If failures from `performOperation()` ought to fail the test, catching and ignoring exceptions lets tests stay green even when operations fail. Let exceptions propagate, or use `assertThrows` **only when that exception is the expected outcome**, while checking error type and relevant conditions.

### 4.6. Mocks verifying interaction without verifying business outcomes

Suppose a test verifies `repository.save(...)` was called once. That may matter if the contract requires saving exactly once, yet it does not prove the saved object has the **right amount, owner, or status**.

When persisted objects carry important data, inspect argument contents, post-operation state, or meaningful boundary results. At the same time, avoid locking down internal calls that are not part of the contract; tests coupled tightly to implementation break easily during safe refactors.

### 4.7. Tests checking only result collection size

Checking that a list has three elements does not prove those are the **three right elements** or belong to the right user. In features with authorization, checking only **size** can miss bugs that return another user's records.

Check business-valuable attributes: record IDs, owners, ordering if required by contract, statuses, and access boundaries.

### 4.8. Overly uniform test data

If every case uses one VIP customer, the same subtotal well above threshold, and the same item type, tests can repeat a single execution path despite high test counts. Design **equivalence partitions** and **boundary values**, plus critical state combinations.

## 5. Test oracle: how do we know the right result?

A **test oracle** is the rule or information source used to judge actual results. For fee calculation, the oracle is the spec “500,000 VND or more is free”, not a formula lifted from the function under test.

Multiple oracle sources exist:

| Source | When useful | Risk to avoid |
| --- | --- | --- |
| Agreed business specification | Fees, permissions, limits, states | Ambiguous or outdated specs |
| Confirmed input/output examples | Normal, boundary, bug-regression cases | Picking only easy examples and skipping hard cases |
| Invariants | Non-negative totals, no duplicate records, no data leaks | Overly weak invariants failing to verify exact values |
| Independent reference implementation | Cross-checking a new algorithm against a trusted version | Both copies sharing a defect or outdated rule |
| Metamorphic relations | Exact answers are hard, yet relations must hold | Assuming a relation that violates business rules |
| Contracted external system results | Integration reconciliation or boundary correctness | Unsynced data, stale updates, or version mismatch |

### 5.1. Avoid deriving oracles from the same faulty assumption

A test might compute `expectedFee` by copying `subtotal > 500_000` verbatim from production code. If both production code and test use the wrong `>` operator, the test stays green. That is **sharing the same source of error**.

Instead of copying formulas, use a **decision table from business rules**:

| Order total (VND) | Expected fee (VND) | Reason |
| ---: | ---: | --- |
| 0 | 30,000 | Below threshold |
| 499,999 | 30,000 | Just below threshold |
| 500,000 | 0 | At exact threshold, waived |
| 500,001 | 0 | Just above threshold |
| 800,000 | 0 | Above threshold |
| -1 | Exception | Invalid data |

This table establishes expected outcomes **before looking at implementation details**. It also flags points needing clarification if requirements did not address negative totals yet.

### 5.2. Invariants supplement but do not replace exact examples

For instance, a quoting system may have invariants:

- **amountDueVnd = subtotalVnd - discountVnd + shippingFeeVnd**
- **discountVnd ≥ 0**
- **shippingFeeVnd ≥ 0**

These invariants catch many arithmetic mistakes, yet a quote wrongly charging 30,000 VND at the threshold still satisfies the sum invariant. Therefore, **policy threshold tests** are needed alongside general relation checks.

### 5.3. Metamorphic testing when exact answers are hard to compute

For a function summing non-negative prices, a relation might be: adding a line item with non-negative price `x` without overflow must increase the total by `x`. For search, certain data transformations may preserve the result set.

You must prove or verify **the relation truly holds under the contract**. For example, adding an item can change discounts or shipping fees, so linear addition **does not necessarily hold for final amounts**. Metamorphic testing does not permit ignoring business rules that alter the relation.

## 6. Choosing data so bugs have a chance to surface

### 6.1. Equivalence partitioning

Instead of trying random nearby amounts, divide into groups with similar expected behavior: **negative**, **below threshold**, **at threshold**, **above threshold**. Pick representatives from each group and pay special attention to behavioral transitions.

If policy also depends on customer tier, order status, or effective date, consider the new partitions and interactions between conditions.

### 6.2. Boundary values

`>` vs. `>=` bugs appear right at boundaries. For integers, the triplet **threshold - 1, threshold, threshold + 1** is typically useful.

Not all boundaries are numbers. Others include:

- Empty list, one element, many elements.
- Required field missing or **null**.
- Empty string, whitespace-only string, Unicode.
- Exact expiration timestamp, date rollovers, time zones.
- Maximum representable number, overflow-inducing values.
- Result matching pagination limit or max size.
- State transitions right before/after a transaction or timeout.

### 6.3. Condition combinations and precedence

For the rule `vip || total >= threshold`, **VIP below threshold**, **non-VIP at threshold**, **non-VIP above threshold**, and **non-VIP below threshold** are all meaningful. Using only VIP customers can mask bugs in the subtotal check because **`||`** short-circuits.

Condition coverage levels or methods like MC/DC help in high-assurance contexts, yet do not replace understanding business rules, input states, and failure consequences.

### 6.4. Error and failure paths

Tests running only happy paths can miss major issues:

- External service times out after executing side effects.
- DB returns an error mid-transaction.
- File contains corrupted lines or lacks access permissions.
- Queue redelivers the same message.
- Two threads concurrently modify shared state.
- Data adds a new enum/status unrecognized by legacy clients.

For failure paths, assert **not only that an exception occurred**, but also post-error state, whether side effects happened, retryability, and invariant preservation.

## 7. Mutation testing: probing the detection strength of a test suite

**Mutation testing** deliberately makes small edits to production code, called **mutants**, then runs tests to see whether the suite catches behavioral changes. This tests assertion quality, not merely code traversal.

For example, a mutant changes:

~~~java
if (subtotalVnd >= FREE_THRESHOLD_VND) {
~~~

into:

~~~java
if (subtotalVnd > FREE_THRESHOLD_VND) {
~~~

If the suite includes the **exact 500,000 VND threshold** case asserting fee 0, the mutant is **killed**: tests fail due to the faulty change. If tests only include 400,000 and 600,000, the mutant **survives**: all tests still pass.

### 7.1. Understanding mutant states

| State | Common meaning | Interpretation |
| --- | --- | --- |
| **Killed** | A test failed due to the mutated code, per tool rules | Evidence that the suite is sensitive to that change |
| **Survived** | Executed tests still passed despite the mutant | Possible missing data, missing oracle, or behavior-preserving mutant |
| **Not covered** | No relevant test reached the mutated code as measured by the tool | Unexercised area needing attention |
| **Timed out / error** | Tests did not finish or tool could not run the case | Analyze separately; do not equate directly with business bug detection |
| **Equivalent mutant** | Syntactic change whose observable behavior is unchanged under the contract | No valid test may exist that can kill the mutant |

For example, changing **x + 0** to **x - 0** does not change mathematical results for ordinary numeric types; an equivalent mutant like this can exist without indicating weak tests. In practice, proving equivalence for arbitrary code can be hard.

**Mutation score** usually calculates the ratio of killed mutants over eligible mutants counted by the tool. The denominator and handling of unrun, timed-out, or excluded mutants **depend on the tool**; read report definitions before comparing numbers. A high score is helpful evidence, **not a certificate of bug-free software**.

### 7.2. Why do tests execute a line yet let mutants survive?

Suppose a loyalty points system:

~~~java
final class RewardPolicy {
    static long points(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("subtotalVnd < 0");
        }

        long basePoints = subtotalVnd / 1_000L;
        return vip ? Math.multiplyExact(basePoints, 2L) : basePoints;
    }
}
~~~

A weak test:

~~~java
@Test
void returnsNonnegativePoints() {
    assertTrue(RewardPolicy.points(100_000L, true) >= 0L);
}
~~~

If a mutant changes **multiply by 2** to **multiply by 1**, the test still passes: both 100 and 200 are non-negative. Improve it:

~~~java
@Test
void doublesVipPoints() {
    assertEquals(200L, RewardPolicy.points(100_000L, true));
}

@Test
void keepsNormalPoints() {
    assertEquals(100L, RewardPolicy.points(100_000L, false));
}
~~~

The new assertions state **business outcomes** and detect changes that remove doubling. They do not require running more production lines; they **increase sensitivity to deviations** on lines already executed.

### 7.3. When to use mutation testing?

- Before refactoring a critical area, to see if tests catch common errors.
- When coverage is very high yet regressions keep escaping.
- To guide adding tests for boundaries, formulas, or branches with weak assertions.
- To audit tests covering high-risk financial, authorization, or data rules.

Mutation testing carries substantial runtime cost and can produce equivalent mutants or noise from flaky tests. Start with **critical modules/rules**, inspect meaningful surviving mutants, and avoid turning mutation score into a numerical chase detached from business needs.

In Java projects, tools like **PIT (Pitest)** can generate mutants and reports, requiring compatible versions, plugins, and project configs. This lesson describes the methodology without requiring running a specific command or tool.

## 8. From coverage to defect-detection evidence

Bug detection can be viewed as a chain:

~~~mermaid
flowchart LR
    A[Select relevant scenario] --> B[Execute relevant code path]
    B --> C[Trigger deviation]
    C --> D[Observe result/side effect]
    D --> E[Compare against independent oracle]
    E --> F[Test fails on defect]
~~~

If any link is missing, a test can pass without generating real evidence:

- **Wrong data chosen:** boundary condition never triggered.
- **Relevant region not reached:** buggy code never ran.
- **Deviation not exposed:** execution path produced no differing outcome.
- **Consequences not observed:** side effects in DB, queue, or output went unchecked.
- **Wrong or weak oracle:** expected value is wrong, too loose, or derived from the code under test.
- **Deviation fails to fail the test:** missing assert, skipped check, or swallowed exception.

In practice, this chain helps systematically diagnose test failures or surviving mutants instead of adding tests at random.

## 9. Multi-level testing: a green test does not cover every boundary

Even a strong unit test usually verifies only local logic. For ordering, a shipping fee unit test **cannot verify** SQL, shipping APIs, transactions, or access permissions.

| Test level | Question answered well | What still needs other evidence |
| --- | --- | --- |
| **Unit test** | Does a rule or object return right outcomes for chosen inputs? | Wiring, queries, I/O, and real state |
| **Component/integration test** | Do components integrate per contract in a controlled environment? | All production errors and differing configurations |
| **Contract test** | Do both sides agree on schemas, statuses, and communication semantics? | Partner availability, business data accuracy |
| **End-to-end test** | Does a major flow work across layers in chosen scenarios? | All input combinations, speed, and rare bugs |
| **Property/metamorphic test** | Do invariants or general relations hold across many inputs? | Any rule not expressed in properties |
| **Mutation test** | Is the suite sensitive to injected code mutations? | All real bugs or requirement mismatches |

Do not replace all unit tests with E2E tests, nor mock every dependency and skip integration tests. Place assertions at **boundaries where behavior is observable and verifiable**.

### 9.1. Do not equate a mock returning values with the real system working

A mock repository returning sample data helps verify calculation logic, yet does not prove SQL is right or transactions commit. If a real bug is an API omitting a field, a mock always returning a complete object will never catch it.

Design adapter tests with malformed payloads, timeouts, or communication errors, and verify how the application interprets those states. A clean boundary isolates tests, yet **must not eliminate integration evidence**.

### 9.2. Check post-error side effects and state

For example, when a payment call times out, asserting only “method throws exception” is not enough. The system may have created a transaction before losing connection. Verify **uncertain** status, idempotency strategy, or reconciliation per contract. For DB writes, verifying post-transaction state matters more than only verifying a normal return.

## 10. Test data and environments can hide bugs

### 10.1. Fixtures not representing real inputs

A test dataset using only ASCII names, small positive integers, and short lists misses Unicode, large size, null, and nested structure defects. Choose data from **real input classifications**, defect history, and risk, not merely convenient fixtures.

Real customer data need not go into tests; well-designed synthetic data is typically safer and easier to control.

### 10.2. Tests run yet assertions never execute

For instance, placing assertions inside a loop that only runs when data exists, while the fixture yields an empty list:

~~~java
for (Order order : orders) {
    assertEquals("PAID", order.status());
}
~~~

If `orders` is empty, the loop never runs and no assertion checks order status. Verify preconditions or expected sizes:

~~~java
assertFalse(orders.isEmpty(), "Expected at least one order");
for (Order order : orders) {
    assertEquals("PAID", order.status());
}
~~~

Conversely, if the contract allows empty results and that is what you want to check, write a dedicated test asserting **isEmpty()** for that input.

### 10.3. Tests run yet skip critical checks

Tests marked **disabled**, filtered out of CI, run on another environment, or aborted via unmet assumptions do not provide the same evidence as tests whose assertions actually executed. Quality reports must separate **passed**, **failed**, **skipped/aborted**, and unselected cases.

### 10.4. Flaky tests weaken signals

Tests relying on real-time clocks, execution order, thread scheduling, or unstable networks can fail randomly on valid code. When teams grow accustomed to ignoring or retrying until green, real defect signals drown in noise. Isolate dependencies, control time and data, manage shared state, and never use test retries to mask product bugs.

**Randomly failing tests** and **tests passing on buggy products** are distinct problems; both degrade test evidence trustworthiness.

## 11. Method for improving a high-coverage suite that still misses bugs

### Step 1 — Document the real bug by trigger conditions

Describe inputs, state, right behavior, wrong behavior, and impact. E.g., “orders of exactly 500,000 VND still charged 30,000 VND; policy specifies free shipping at threshold”.

### Step 2 — Write a regression test that fails on the buggy version

Create a test with an **independent oracle** and reproducible data. Running it against the buggy code proves it truly distinguishes right from wrong. If the test passes, revisit trigger conditions or assertions.

### Step 3 — Fix code and verify the test turns green

Fix the root cause and re-run both the new test and related suites. A regression test has value when it was **red due to the bug** and turned **green due to the fix**; never keep tests green by altering expected to match buggy code.

### Step 4 — Search for neighboring cases

Check below threshold, exact threshold, above threshold; add customer tiers, order statuses, invalid data, or side effects if affected. Avoid adding dozens of identical tests that expand detection capability not at all.

### Step 5 — Audit assertion quality

For each test, ask:

- If a key value returns wrongly, will the test fail?
- If data is not persisted or the wrong object is written, will the test catch it?
- If an operator, comparison sign, order, or processing step is changed/dropped, which test alerts?
- If a dependency returns an error, do assertions prove post-error state is safe?

### Step 6 — Combine coverage with mutation and risk-based review

Use coverage to spot unexecuted areas; use test oracles and mutation to find areas **executed yet lacking detection power**; use business reviews to catch unverified requirements. For critical code, add property or integration tests.

### Step 7 — Keep tests understandable, reliable, and easy to change

Test names should describe behavior, fixtures should stay small yet meaningful, and assertions should state precisely what is protected. Reduce coupling to internal details; tests should fail when **contracts are violated**, not when safe refactors reorder helper calls.

## 12. Illustrative test matrix for the shipping policy

Suppose policy adds a condition: VIP customers always get free shipping regardless of subtotal; regular customers get free shipping from 500,000 VND.

| Scenario | VIP? | Order total (VND) | Expected fee (VND) | Goal |
| --- | --- | ---: | ---: | --- |
| Regular below threshold | No | 499,999 | 30,000 | Fee-charging branch |
| Regular at threshold | No | 500,000 | 0 | **>=** boundary |
| Regular above threshold | No | 500,001 | 0 | Free-shipping branch |
| VIP below threshold | Yes | 100,000 | 0 | VIP free-shipping path |
| VIP at threshold | Yes | 500,000 | 0 | Two free-shipping reasons coinciding |
| Negative subtotal | Yes/No | -1 | Exception | Input invariant |

This table does not merely “traverse branches”; it links **rules**, **inputs**, and **expected outcomes**. When another condition is added, such as cancelled order status, update the matrix according to business semantics. Rows can become parameterized tests, while **data and expectations** remain the part carrying detection value.

## 13. Common misconceptions

**“100% coverage means no bugs.”** False. Coverage only describes executed code per measurement rules. Boundary data defects, business conditions, shared state, and external dependencies can still fail.

**“Adding more tests increases quality.”** Not necessarily. Many tests hitting the same path with the same weak assertion only slow execution. Add meaningful scenarios and oracles.

**“Having an assert is enough.”** False. Assertions must check the property being protected. **assertNotNull** on a quote object does not prove the monetary amount is right.

**“Testing both true and false of an if is enough.”** Not necessarily. Control flow traversed both paths, yet exact threshold boundaries, condition combinations, error states, or large values may remain untested.

**“A high mutation score is an absolute guarantee.”** No. It depends on mutant types, tools, scope, flaky tests, and equivalent mutants; it is supplementary evidence, not a substitute for business requirements.

**“Mocking every dependency makes tests reliably trustworthy.”** Mocks isolate responsibilities yet can hide wrong real contracts, mapping bugs, transaction errors, and communication error states.

**“Passing locally proves a safe release.”** No. Environments, configuration versions, real data, and concurrency can differ. Choose integration tests, observability, and rollouts according to risk.

**“Expected can be taken from current output because it currently works.”** Without an independent verification source, this can freeze a bug into a “golden output”. Before saving outputs as baselines, conduct business reviews or cross-check against reliable evidence.

**“Low coverage means every test is bad.”** Not necessarily. A few tests with strong oracles for critical areas can be valuable despite modest overall coverage. Still, untested areas remain risks to recognize.

## 14. Self-check exercises

### Scenario A — Green tests on both branches

A fee function uses `amount > 500_000`. The team has tests with 400,000 and 600,000; both pass, and reports show both comparison directions ran.

**Question:** what bug remains, and which test is needed?

**Hint:** the requirement is free shipping from **500,000**, so `>` is wrong. Add a test at exact **500,000** expecting fee 0; then fix the code to `>=`.

### Scenario B — Mock writes data without checking values

A use case calls **repository.save(invoice)**. The test only asserts **save()** was called. In reality, the invoice is saved with the wrong total because a discount was applied twice.

**Question:** what is missing from the test?

**Hint:** check the amount, customer ID, and critical invariants in the object passed to save or in persisted state. Interaction tests can stay, yet never replace checking business outcomes.

### Scenario C — Mutant survives even though function was called

A mutant changes `isVip && total >= threshold` to `isVip || total >= threshold`. Existing tests only use VIP customers with subtotals above threshold.

**Question:** which data distinguishes the two expressions?

**Hint:** test a **non-VIP** customer above threshold, or a **VIP** customer below threshold, per original policy. Pick cases where the two expressions differ and assert per specification, not merely to execute the code.

### Scenario D — Assertion loop never runs

A test queries the repository for paid records and loops through each record asserting **status == PAID**. The fixture produces an empty list.

**Question:** why does the test pass, and what should be added?

**Hint:** the loop has zero items so no assertion runs. If the contract demands at least one record, assert the result is non-empty and verify expected IDs/data. If an empty set is valid behavior, write a separate test for the empty case.

### Scenario E — Reusing output as baseline

A team records current JSON responses as golden files without business sign-off. Thereafter all snapshot tests pass, yet **taxAmount** had been wrong from the start.

**Question:** are snapshot tests useless?

**Hint:** snapshots detect unintended format or output changes, yet do not prove the baseline snapshot was right. Validate key values and add oracles derived from tax rules; whenever updating snapshots, review the meaning of diffs as well.

## 15. Checklist to know whether tests really produce evidence

Before saying a feature “has been tested”, ask:

- **Requirement:** which specific rule or invariant is the test proving?
- **Scenario:** does data trigger relevant conditions, especially thresholds and error states?
- **Observation:** are required outputs and side effects actually read/checked?
- **Oracle:** does expected come from specifications or independent evidence, or was it copied from production code?
- **Assertion:** if the software returns an important wrong answer, will assertions fail the test?
- **Environment:** did the test actually run, unskipped, and reliably enough to trust?
- **Integration:** do adapters, durable storage, and external communication have separate evidence?
- **Regression:** do encountered bugs have tests failing before the fix and passing afterward?
- **Mutation:** are plausible wrong changes caught by tests, and which survivors matter?
- **Maintainability:** do tests describe behavior clearly without relying on unnecessary implementation details?

The most useful test evidence is not “this code ran”, but **“under defined conditions, if the code violates this rule, the test will fail”**. In **CODE_QUALITY_FUNDAMENTALS**, building tests with defect-detection power is how we make source code **more reliable in operation, clearer through executable examples, and safer to change thanks to timely regression detection**.
