# Deliberately Breaking Source Code to See a Test's Fault-Detection Power

## Learning Objectives

A unit test that passes (**PASS**) only tells you that the software satisfies the conditions the test checks. It does not prove the test can catch bugs when source code is altered. In the *First Test* chapter of the Java test doubles and Mockito practice module, we will deliberately introduce **a small, controlled bug**, observe how the test reacts, and then restore the correct code.

After this lesson, you will know how to:

- Perform a **manual mutation** to test a test's fault-detection capability.
- Distinguish a test failing due to **wrong business behavior** from a test failing due to compilation, configuration, or Mockito errors.
- Use **stubs** to stabilize inputs, combining `assertEquals`, `assertThrows`, and `verify` appropriately.
- Target mutations at **boundaries**, **calculations**, and **execution paths** to uncover real gaps in a test suite.
- Keep tests useful after refactoring, avoiding checking too many internal calls.

## 1. Idea: Testing the Ability to Test

Suppose a test checks a delivery-fee calculation function and is currently green. You intentionally change `+` to `-` when adding the surcharge. If the test stays green, it may not be verifying the final value; if the test turns red with an actual value differing from the expected value, you have evidence the test catches **the kind of bug just introduced**.

This technique is commonly called **mutation testing**. Each intentional change creates a modified version of the code called a **mutant**. In this lesson, we manually apply one mutant at a time:

```mermaid
flowchart TD
    A[Run tests on correct code: PASS] --> B[Choose one business rule]
    B --> C[Deliberately edit one line of code]
    C --> D[Re-run tests]
    D --> E{Result?}
    E -->|FAIL on right behavior| F[Mutant killed]
    E -->|PASS| G[Mutant survived: review tests]
    E -->|Compile/config error| H[Retry with a valid mutant]
    F --> I[Restore correct code]
    G --> I
    H --> I
    I --> J[Re-run: PASS]
```

**"Mutant killed"** means tests distinguish the modified code from the original. **"Mutant survived"** means current tests still PASS. A surviving mutant can indicate a missing assertion, a missing boundary case, or an edit that does not alter observable behavior; analyze before concluding a test is weak.

> Make changes only in a practice branch or sandbox. For each mutant, keep a clear restore point; **restore the correct production code and re-run all related tests before finishing**. Never commit deliberate bugs.

## 2. Running Example: Delivery Fee with Zone Surcharge

Suppose the system applies the following rules:

1. A negative subtotal is invalid input and must throw `IllegalArgumentException`.
2. Orders with a subtotal of **500,000 VND or more** get free shipping.
3. Below that threshold, the fee is **30,000 VND base + delivery zone surcharge**.

An external dependency (zone table, surcharge service, or repository) provides the surcharge. Unit tests use Mockito to stub this dependency so we only test `ShippingFeeService` logic.

**Java 17+ code under test:**

```java
interface ZoneSurcharge {
    int forZone(String zone);
}

final class ShippingFeeService {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;
    private static final int BASE_FEE = 30_000;

    private final ZoneSurcharge surcharges;

    ShippingFeeService(ZoneSurcharge surcharges) {
        this.surcharges = surcharges;
    }

    int calculate(int subtotal, String zone) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        if (subtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0;
        }
        return BASE_FEE + surcharges.forZone(zone);
    }
}
```

Here, `ZoneSurcharge` is a boundary injected via constructor. We **mock the dependency** to control its return value, while `ShippingFeeService` is the **real system under test** (**SUT**).

### Writing Three Focused Tests

**JUnit 5 + Mockito:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class ShippingFeeServiceTest {
    @Test
    void addsSurchargeBelowFreeShippingThreshold() {
        ZoneSurcharge surcharges = mock(ZoneSurcharge.class);
        when(surcharges.forZone("REMOTE")).thenReturn(10_000);
        ShippingFeeService service = new ShippingFeeService(surcharges);

        int actualFee = service.calculate(499_999, "REMOTE");

        assertEquals(40_000, actualFee);
    }

    @Test
    void waivesFeeExactlyAtThreshold() {
        ZoneSurcharge surcharges = mock(ZoneSurcharge.class);
        ShippingFeeService service = new ShippingFeeService(surcharges);

        int actualFee = service.calculate(500_000, "REMOTE");

        assertEquals(0, actualFee);
    }

    @Test
    void rejectsNegativeSubtotal() {
        ZoneSurcharge surcharges = mock(ZoneSurcharge.class);
        ShippingFeeService service = new ShippingFeeService(surcharges);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.calculate(-1, "REMOTE")
        );
    }
}
```

These three tests protect **addition**, **the free-shipping boundary**, and **input validation**. On the correct code, they must PASS. `when(...).thenReturn(...)` pins the surcharge at 10,000 VND; no network, database, or clock dependency causes results to drift. Run these tests with your project's existing JUnit 5/Mockito setup before modifying code.

## 3. First Trial Error: Flipping an Arithmetic Sign

In `ShippingFeeService.calculate(...)`, change **exactly one line**:

```diff
- return BASE_FEE + surcharges.forZone(zone);
+ return BASE_FEE - surcharges.forZone(zone);
```

With `subtotal = 499_999` and stubbed surcharge `10_000`, the expected value remains **40,000** while the broken code returns **20,000**. `addsSurchargeBelowFreeShippingThreshold()` must FAIL with an assertion error similar to:

```text
expected: <40000> but was: <20000>
```

This is a meaningful mutant kill: the code still compiles, the test still executes the intended path, the stubbed data is still used, yet **the business outcome is wrong**.

After observing FAIL, **restore the `+` sign** and re-run tests to confirm PASS. Do not combine this edit with other mutants; when multiple lines are broken at once, it is hard to know which change a test caught.

## 4. Second Trial Error: Changing a Boundary Operator

Change the free-shipping condition from `>=` to `>`:

```diff
- if (subtotal >= FREE_SHIPPING_THRESHOLD) {
+ if (subtotal > FREE_SHIPPING_THRESHOLD) {
      return 0;
  }
```

The business meaning has changed: an order of exactly **500,000 VND** no longer gets free shipping. `waivesFeeExactlyAtThreshold()` must FAIL, typically displaying:

```text
expected: <0> but was: <30000>
```

Because the threshold test does not stub the surcharge, the Mockito mock returns the default `0` for `int`; the broken code enters the fee-calculation branch and returns `30_000 + 0`. This does **not** make the test weak, since the test protects `0` at the threshold, and it helps us understand the exact FAIL value shown.

A test using only `subtotal = 600_000` would **miss** the `>=` → `>` mutant, because both versions return `0`. Therefore rules with `>=`, `>`, `<=`, `<` thresholds need tests **just before**, **right at**, and when needed **just above** the boundary:

| Subtotal | Expected Result per Requirement | What Is Protected |
|---:|---:|---|
| `499_999` | Base fee + surcharge | Below threshold |
| `500_000` | `0` | Free right at threshold |
| `500_001` | `0` | Above threshold |

Restore `>=` and confirm tests PASS.

## 5. Third Trial Error: Ignoring a Value from the Mock

Modify the fee-calculation branch as follows:

```diff
- return BASE_FEE + surcharges.forZone(zone);
+ return BASE_FEE;
```

The first test must FAIL because the new result is `30_000` instead of `40_000`. This is an **ignored-dependency** bug: the SUT no longer uses the zone surcharge. This mutation differs from the sign-flip bug in section 3, yet both are caught by the return-value assertion.

A good test suite does not necessarily need a separate test case for *every* mutant. One contract-aligned assertion can catch several kinds of deviations. Restore the original line and re-run.

## 6. Fourth Trial Error: Removing an Input Validation Guard

In `calculate(...)`, temporarily remove the negative-subtotal check:

```diff
- if (subtotal < 0) {
-     throw new IllegalArgumentException("subtotal must be non-negative");
- }
```

Then `calculate(-1, "REMOTE")` can return `30_000` (since the unstubbed mock returns `0`) instead of throwing an exception. `rejectsNegativeSubtotal()` must FAIL because **no `IllegalArgumentException` was thrown**.

This mutant tests a different class of defect: **missing input validation**, not merely a wrong return value. If you only had the two fee-value tests, they would still PASS even after validation was deleted. After observing, restore the original guard.

### Expected Observation Table

| Replacement Mutant | Test That Should Catch It | Expected Signal |
|---|---|---|
| `BASE_FEE + surcharge` → `BASE_FEE - surcharge` | `addsSurchargeBelowFreeShippingThreshold` | `40_000` differs from `20_000` |
| `subtotal >= threshold` → `subtotal > threshold` | `waivesFeeExactlyAtThreshold` | `0` differs from `30_000` |
| Dropping surcharge addition | `addsSurchargeBelowFreeShippingThreshold` | `40_000` differs from `30_000` |
| Removing `subtotal < 0` guard | `rejectsNegativeSubtotal` | Missing expected exception |

The figures above are **expected outcomes when running the given examples**, not a transcript of an actual test run. If a failure differs from expectations, check the code in use, stub data, and applied mutant.

## 7. A Green Test That Catches No Bugs

Consider a test that only checks whether the dependency was called:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;

class WeakShippingFeeTest {
    @Test
    void onlyChecksDependencyCall() {
        ZoneSurcharge surcharges = mock(ZoneSurcharge.class);
        when(surcharges.forZone("REMOTE")).thenReturn(10_000);
        ShippingFeeService service = new ShippingFeeService(surcharges);

        service.calculate(499_999, "REMOTE");

        verify(surcharges).forZone("REMOTE");
    }
}
```

When `+` is changed to `-`, `surcharges.forZone("REMOTE")` **still runs**. `verify(...)` still PASSes, even though the fee is off by 20,000 VND. The test verified the **interaction**, yet failed to verify the **business outcome**.

The direct fix is to capture the return value and assert it:

```java
int actualFee = service.calculate(499_999, "REMOTE");
assertEquals(40_000, actualFee);
```

`verify(...)` remains valuable when the business contract requires a specific interaction—for instance, **do not call the payment gateway** on an invalid order, or **do not send a notification twice**. However, for a problem that only cares about the final shipping fee, value assertions withstand refactoring better. Do not add `verifyNoMoreInteractions(...)` on every mock merely to increase check count.

### Why Is Right Stubbing Still Not Enough?

`when(surcharges.forZone("REMOTE")).thenReturn(10_000)` is an **input-setup** step, not an assertion. Mockito does not automatically ensure `10_000` was properly added into the result. A test can configure many stubs and finish PASSing while checking nothing.

Warning signs to review:

- A test only calls a method and has no meaningful `assert...` or `verify(...)`.
- A test only has `assertNotNull(result)` when the actual requirement is calculating **the exact amount**.
- A test only verifies internal helper call counts; changing the math still leaves the test green.
- A test stubs with an overly broad matcher like `anyString()`, missing bugs where the SUT passes the wrong zone code even though zone code is part of the contract.
- A test uses `try/catch` and swallows exceptions, hiding business errors.

Every test should answer a verifiable question: **"If this requirement is violated, which assertion will fail?"**

## 8. Reading a FAIL Properly

A red test run can stem from many causes. For this mutation exercise, the goal is to observe **the business difference created by the mutant**:

| Signal | Does It Prove the Test Killed the Mutant? | Next Action |
|---|---|---|
| `AssertionFailedError`: expected `40000`, actual `20000` | **Yes**, if it was an intentional change and the test ran the right path | Record the mutant and killing test |
| `assertThrows` reports no exception thrown | **Yes**, if you just intentionally removed a guard and the test checks that guard | Record the discrepancy, then restore the guard |
| `Compilation failure`, `Syntax error` | **Not yet**: code did not run to test behavior | Fix the mutant into a compilable version |
| Mockito reports `UnnecessaryStubbingException` | **Insufficient**: this is a stubbing/strictness signal | Check which test and stub are redundant |
| `NullPointerException` from missing test data | **Uncertain**: may be bad setup | Check fixtures and execution path before concluding |
| Test still PASSes | Mutant **survived**, needs analysis | Add a proper case or verify whether the change has observable effect |

A mutant kill is most informative when you can state clearly: *"Which line changed, which requirement broke, and which assertion exposed the break."* Do not deliberately introduce compile errors just to see red; that tells you nothing about whether tests detect behavioral bugs.

## 9. When a Mutant Survives: What to Do Next?

If tests do not turn red, go in order:

1. **Make sure the mutant actually ran.** The IDE or build might be using stale output; confirm the right source and tests ran.
2. **Find the triggering condition.** A change at threshold `500_000` will not be exposed by tests that only pass `600_000`.
3. **Read existing assertions.** Do they check the actual outcome to protect, or only a secondary interaction?
4. **Add one test stating the requirement clearly.** For example, add a case right at the free-shipping threshold instead of adding meaningless assertions.
5. **Confirm the new test is red on the mutant and green on correct code.** If it is green on both, it does not protect the difference in question.

Not every surviving mutant indicates a test flaw. For example, changing `subtotal >= 500_000` to `subtotal > 499_999` **does not change behavior** if `subtotal` is always an integer: the two conditions are equivalent for all valid inputs. Such a mutant is called an **equivalent mutant**; no test can distinguish identical behaviors. There are also edits in dead code or cases outside the current contract. Cross-check requirements before adding tests.

## 10. Short Hands-On Exercise to Try Yourself

Follow this small cycle, **applying only one mutant at a time**:

| Step | Action | Result to Record |
|---:|---|---|
| 1 | Run all three tests on correct code | All three PASS |
| 2 | Change `+` to `-` | Surcharge test FAILs; record expected/actual |
| 3 | Revert the arithmetic | All three PASS again |
| 4 | Change `>=` to `>` | Threshold test FAILs |
| 5 | Revert the condition | All three PASS again |
| 6 | Remove surcharge addition | Surcharge test FAILs |
| 7 | Revert, then remove negative guard | Exception test FAILs |
| 8 | Revert everything and re-run | All three PASS; production code is clean |

Record each round briefly: **mutant → tests run → PASS/FAIL → why the error was caught → restored or not**. You can take screenshots or notes to compare, but never keep broken source code.

### Self-Check Questions

**Question 1.** If a test only has `verify(surcharges).forZone("REMOTE")`, will a mutant changing `+` to `-` be caught?

**Answer:** No, because the call still happens. You need an assertion on the final fee to catch the broken arithmetic.

**Question 2.** If changing `>=` to `>` still lets a `subtotal = 600_000` test PASS, what should you do?

**Answer:** Add a test at the `500_000` boundary, where the two versions diverge, and confirm the test goes red on the mutant.

**Question 3.** Should a compile error caused by a mutant count as evidence of strong tests?

**Answer:** No. You need a change that compiles, runs, and makes the test fail due to wrong behavior.

**Question 4.** Should the broken line be kept in the production branch for illustration?

**Answer:** No. Restore the correct code, re-run tests to PASS, and save only documentation or notes about the experiment.

## 11. From Manual Mutation to Automated Tools

As a test suite grows, **mutation testing** tools can automatically generate many mutants, run tests, and report which changes were caught. In the Java ecosystem, **PIT (Pitest)** is a common example; this tool does not replace JUnit/Mockito, but runs the existing test suite against mutated versions of the code.

Terms to understand when reading reports:

- **Killed:** a test failed when the mutant was applied.
- **Survived:** tests still PASSed on the mutant; inspect whether a test case is missing or the mutant did not alter behavior.
- **No coverage:** no eligible test executed the mutated code according to the tool's measurement.
- **Equivalent mutant:** changes an expression without changing observable behavior; tools cannot always eliminate these automatically.

**Mutation score** is typically expressed as the percentage of killed mutants out of evaluated mutants per each tool's rules. A high score is an additional signal, **not a guarantee** that a suite catches every bug. Good tests also require accurate business requirements, meaningful boundary data, reproducibility, and reasonable execution speed.

During the **first test** stage, flipping one operator yourself and watching `assertEquals(...)` turn red is hugely instructive: it shows what your test actually protects long before optimizing an aggregate metric.

### Key Takeaways

- **PASS on correct code** is the starting condition; **FAIL on a deliberate bug** shows the test can detect *that class of defect*.
- Manual mutation loop: pick one valid edit → run tests → explain PASS/FAIL → **restore correct code** → re-run to PASS.
- Use **Mockito stubs** to pin dependency responses; use **outcome assertions** to protect business rules. Use `verify` only when the interaction itself is a requirement.
- **Boundary** tests catch `>=` vs `>` bugs that tests far from the boundary miss.
- Distinguish behavioral failures from compile errors or test configuration errors; do not treat every red run as a killed mutant.
- A surviving mutant is something to investigate—sometimes an **equivalent mutant**—not automatic proof that tests are useless.
