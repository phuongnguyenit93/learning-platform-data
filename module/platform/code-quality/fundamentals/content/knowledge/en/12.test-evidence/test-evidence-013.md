# Never Equate a Green Test Suite with Complete Proof of Correctness

## 1. Lesson Objectives

In the **Test Evidence** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine the true meaning of “all tests are green”. A passing test suite is **valuable evidence**, yet it is not **proof that a program is correct for every input, every environment, and every operational scenario**.

The module's goal is **understanding the properties that determine whether source code is reliable, understandable, and easy to change**. To evaluate reliability, developers need to know **which evidence exists, which assumptions remain untested, and which risks still remain**.

After this lesson, you will be able to:

- Explain accurately what a **PASS** test-run outcome proves and what it does not prove.
- Distinguish **test cases**, **test oracles** (the basis for determining right/wrong), **coverage**, and **behavioral specifications**.
- Show how a business defect can still exist even when every current test is green.
- Design additional boundary cases, invariants, and integration-boundary tests to strengthen evidence.
- Evaluate evidence quality by **risk level**, rather than looking solely at a pass rate or coverage percentage.

## 2. What does a green result tell us?

An automated test typically prepares inputs or state, runs part of the system, and compares observed outcomes against expectations. If every assertion holds and the test runner reports no errors, the test is marked **PASS**.

Responsible interpretation:

> **For the code version, data, environment, and checks used in this run, no violation of the tested expectations was detected.**

Interpretation **not** permitted from green alone:

> “The program is definitely right for all data, all versions, all loads, and all real-world situations.”

For example, if a method accepts millions of possible inputs while the test suite tries only ten cases, green confirms **those ten cases against the written expectations**, without automatically extending that conclusion to untested cases.

This can be summarized by a difference in scope:

| Question | What green tests can support | What still needs evidence |
| --- | --- | --- |
| Do tested inputs produce expected results? | Yes, under current run conditions and if assertions actually check results. | Are expectations aligned with business requirements? |
| Are all valid inputs right? | Not enough. | Domain analysis, boundary cases, invariants, or appropriate reasoning/proofs. |
| Do all integrated components interact properly? | Only if tests actually verify those boundaries. | Contracts, integration, and realistic journeys. |
| Is the system stable under load and infra errors? | Ordinary unit tests are insufficient. | Performance, resilience testing, and operational evidence. |
| After refactoring, is code still right? | Green tests reduce risk within tested scope. | Untested behaviors, race conditions, and side effects. |

**Testing is more than case count.** A thousand tests traversing the same branch can supply less information than a few well-chosen tests at boundaries and failure scenarios.

## 3. Four commonly overlooked limits

### 3.1. Missing cases: trying many things, yet missing the right spots

Every test has a specific **input domain and environment condition**. Bugs commonly lurk at boundary values, empty data, negative numbers, overflow, character encoding, processing order, concurrency, or rare combinations.

High line coverage can still miss a single case probing the boundary deciding `>` vs. `>=`. Branch coverage likewise does not mean every value flowing through that branch was thoroughly checked.

### 3.2. Test oracles can be wrong

A **test oracle** is the basis for deciding which output is right. For business tests, the oracle may be an approved specification, independent manual calculation, invariant, or trusted reference system.

If both code and tests misunderstand the requirement, tests still pass. For instance, policy says **“free shipping from 500,000 VND”**, yet both developer and test author mistakenly assume only **over 500,000 VND** ships free. Every test built on that shared misconception stays green and silent.

Therefore, never take **the output of the implementation under test** to build expectations and call it independent verification.

### 3.3. Test environments differ from real environments

A pure method is easy to unit-test; yet real products depend on databases, configs, networks, clocks, caches, concurrency, JVM specifics, and external services.

A mock returning HTTP 200 does not prove the real adapter sends proper auth, handles timeouts, or decodes partner payloads. An in-memory database does not necessarily enforce the same transaction constraints, locking, and data types as the production database.

### 3.4. Tests may fail to actually observe errors

An assertionless test, an assertion checking the wrong object, catching and ignoring exceptions, or always feeding pre-sanitized data can finish green despite broken core logic. Tests skipped due to being disabled, filtered out of CI commands, or omitted from selected test sets contribute zero evidence to that run.

When reporting “test suite is green”, state **which tests ran, on which code version, and which assertions executed**.

## 4. Java 17 example: every current test passes yet the function is still wrong

Suppose a store calculates **net price for a line item after discount**, with policy:

1. `unitPriceVnd` is the unit price, non-negative, in VND.
2. `quantity` must be an integer **greater than 0**.
3. `discountVnd` is the line-level discount, non-negative.
4. Gross total is `unitPriceVnd × quantity`. Applied discount **cannot exceed gross total**; if discount exceeds gross, net price is **0**, never negative.
5. If multiplication cannot be represented in `long`, the operation must **report an error clearly** instead of using an overflowed result.

This is an academic example of one line item, excluding taxes, fees, decimal rounding, or order-wide promotions.

### 4.1. Buggy implementation

```java
public final class NetPriceCalculator {
    private NetPriceCalculator() {}

    public static long calculate(
            long unitPriceVnd, int quantity, long discountVnd) {
        long grossVnd = unitPriceVnd * quantity;
        return grossVnd - discountVnd;
    }
}
```

The code is short, syntactically valid, and returns right answers in many ordinary cases. Yet it has at least three defects:

- Does not reject negative prices, quantity zero, or negative discounts.
- Discount exceeding gross produces a **negative net amount**, violating the contract.
- `long` multiplication can overflow silently without throwing.

### 4.2. A green suite that is not enough

Suppose the team currently has only these cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class NetPriceCalculatorSmokeTest {
    @Test
    void calculatesOrdinaryLines() {
        assertEquals(170_000,
                NetPriceCalculator.calculate(100_000, 2, 30_000));
        assertEquals(50_000,
                NetPriceCalculator.calculate(60_000, 1, 10_000));
        assertEquals(100_000,
                NetPriceCalculator.calculate(40_000, 3, 20_000));
    }
}
```

Against Section 4.1's implementation, **all three assertions pass**. However, tests never touch discount exceeding gross, invalid inputs, or overflow. Green results **do not contradict** the function being wrong in all remaining cases: the tests only asked questions the implementation happened to answer right.

| Untested input | Contract behavior | Buggy implementation output |
| --- | --- | --- |
| `calculate(100_000, 1, 120_000)` | `0` | `-20_000` |
| `calculate(100_000, 0, 0)` | Report invalid input | `0` |
| `calculate(-10, 1, 0)` | Report invalid input | `-10` |
| `calculate(Long.MAX_VALUE, 2, 0)` | Report overflow | Multiplication overflows, wrong value |

This example highlights the gap between **“no defects found by current tests”** and **“no defects exist”**.

### 4.3. Implementation adhering to the stated contract

This is a **replacement version** for `NetPriceCalculator` in Section 4.1, not a second class sitting side by side in the same package.

```java
// NetPriceCalculator.java - fixed version
public final class NetPriceCalculator {
    private NetPriceCalculator() {}

    public static long calculate(
            long unitPriceVnd, int quantity, long discountVnd) {
        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException(
                    "unitPriceVnd must not be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
        if (discountVnd < 0) {
            throw new IllegalArgumentException(
                    "discountVnd must not be negative");
        }

        long grossVnd = Math.multiplyExact(unitPriceVnd, quantity);
        long appliedDiscountVnd = Math.min(grossVnd, discountVnd);
        return grossVnd - appliedDiscountVnd;
    }
}
```

What changed?

- Inputs are validated at the API boundary.
- `Math.multiplyExact` throws `ArithmeticException` if multiplication overflows `long`.
- `Math.min` caps discount at gross total. For valid inputs without overflow, the result stays in `0` to `grossVnd`.

What matters is not just cleaner-looking code. **The rule needs independent confirmation**: business stakeholders must genuinely want discounts exceeding gross capped at gross rather than rejecting the whole order. Either choice makes sense in different systems, leading to different contracts and tests.

## 5. Strengthening evidence with boundary and error cases

Once the spec is explicit, tests can cover **equivalence classes** and **boundary points**:

- Discount `0`: net equals gross.
- Discount **less than**, **equal to**, and **greater than** gross.
- Price `0`, minimum valid quantity `1`.
- Negative price, quantity `0` or negative, negative discount.
- Multiplication just inside `long` range and multiplication exceeding the limit.

JUnit 5 example with parameterized tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class NetPriceCalculatorTest {
    static Stream<Arguments> validCases() {
        return Stream.of(
                Arguments.of(100_000L, 2, 30_000L, 170_000L),
                Arguments.of(100_000L, 2, 0L, 200_000L),
                Arguments.of(100_000L, 2, 200_000L, 0L),
                Arguments.of(100_000L, 2, 250_000L, 0L),
                Arguments.of(0L, 2, 999L, 0L),
                Arguments.of(1L, 1, 0L, 1L)
        );
    }

    @ParameterizedTest
    @MethodSource("validCases")
    void followsDiscountContract(
            long price, int quantity, long discount, long expected) {
        assertEquals(expected,
                NetPriceCalculator.calculate(price, quantity, discount));
    }

    @Test
    void rejectsInvalidInputs() {
        assertThrows(IllegalArgumentException.class,
                () -> NetPriceCalculator.calculate(-1, 1, 0));
        assertThrows(IllegalArgumentException.class,
                () -> NetPriceCalculator.calculate(100, 0, 0));
        assertThrows(IllegalArgumentException.class,
                () -> NetPriceCalculator.calculate(100, -1, 0));
        assertThrows(IllegalArgumentException.class,
                () -> NetPriceCalculator.calculate(100, 1, -1));
    }

    @Test
    void rejectsMultiplicationOverflow() {
        assertThrows(ArithmeticException.class,
                () -> NetPriceCalculator.calculate(
                        Long.MAX_VALUE, 2, 0));
    }

    @Test
    void acceptsRepresentableUpperBound() {
        assertEquals(Long.MAX_VALUE,
                NetPriceCalculator.calculate(
                        Long.MAX_VALUE, 1, 0));
    }
}
```

Compared to the smoke suite, this version provides stronger evidence for discount clamping, input domains, and overflow. Still, it **tests only the selected cases**. Adding boundary cases does not turn finite testing into universal proof.

### Be careful with test expectations

If a test computes expected by **calling `NetPriceCalculator.calculate` itself** and comparing against it, the test becomes a self-confirming loop. If a test copies every branch of the implementation to compute expected, both can share the exact same bug.

Prefer cases with clear answers from business rules, independent arithmetic, or invariants that **any valid implementation** must satisfy.

## 6. Checking invariants across many inputs

Beyond specific examples, we can ask general questions:

**Invariants required for all valid non-overflowing inputs:**

1. `netVnd >= 0`.
2. `netVnd <= grossVnd`.
3. With zero discount (`discountVnd = 0`), `netVnd = grossVnd`.
4. Holding price and quantity fixed, **increasing discount never increases net price**.
5. When discount equals or exceeds gross total, `netVnd = 0`.

These relations do not depend on class names, variable names, or internal structure, making them valuable during **refactors**. Property-based testing can generate many inputs to check them.

An illustration using only JUnit 5 and standard Java `Random`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Random;
import org.junit.jupiter.api.Test;

class NetPricePropertiesTest {
    @Test
    void sampledInputsSatisfyBasicInvariants() {
        Random random = new Random(20261116L);

        for (int i = 0; i < 2_000; i++) {
            long price = random.nextInt(100_001);
            int quantity = 1 + random.nextInt(10);
            long discount = random.nextInt(1_000_001);
            long gross = price * quantity; // Generation range avoids overflow.

            long net = NetPriceCalculator.calculate(
                    price, quantity, discount);
            assertTrue(net >= 0 && net <= gross,
                    "Invariant violated at sample " + i);
            assertEquals(gross,
                    NetPriceCalculator.calculate(price, quantity, 0));

            long biggerDiscount = discount + 1_000;
            long netAfterBiggerDiscount =
                    NetPriceCalculator.calculate(
                            price, quantity, biggerDiscount);
            assertTrue(netAfterBiggerDiscount <= net,
                    "Increasing discount raised net at sample " + i);
        }
    }
}
```

**Advantages:** the same invariant set runs across many combinations of price, quantity, and discount; a fixed seed keeps failures reproducible.

**Limits:** 2,000 samples do not cover the entire `long` range, do not reliably hit every boundary, and do not automatically test negative inputs or overflow. Boundary cases must be **written separately**. Dedicated property-based testing tools add generators, shrinking, and seed reporting, yet still do not prove correctness for every input.

Never use random tests to replace domain knowledge. If an invariant is defined wrongly, running thousands of samples only gathers more evidence for a **wrong rule**.

## 7. Coverage, mutation testing, and easily misunderstood numbers

### 7.1. Coverage speaks only to executed code

**Line coverage** indicates how much code ran during tests; **branch coverage** reflects how many decision outcomes were traversed. These metrics help spot untested areas, yet do not directly measure whether **assertions are right or sufficient**.

Example:

```java
@Test
void executesMethodButChecksNothing() {
    NetPriceCalculator.calculate(100_000, 2, 30_000);
}
```

This test marks lines inside the method as executed, yet **never confirms the 170,000 VND result**. If the implementation returns a wrong value without throwing, the test stays green.

Do not substitute “100% coverage” for identifying the **behaviors and risks** needing verification. Nor does 100% coverage mean tests ran in a production-like environment.

### 7.2. Mutation testing measures detection power for intentional edits

**Mutation testing** makes small edits to code (e.g., `>=` to `>`, `+` to `-`) and checks if tests spot the discrepancy. If a mutant fails tests, the suite demonstrated sensitivity to **that class of deviation**. If a mutant survives, tests may lack assertions or inputs—though equivalent mutants within the contract domain cannot be killed by valid tests.

A high mutation score is a **supporting signal**, not a certificate of correctness. It also depends on mutant sets, code scope, and how equivalent mutants are counted.

### 7.3. Test counts and pass rates also have limits

| Metric | What it tells you | What it does NOT tell you |
| --- | --- | --- |
| `100% passed` | No executed test reported failure in that run | All real-world scenarios are right. |
| Large test count | Many test cases/units exist | Whether they are independent, important, or strongly asserted. |
| Line/branch coverage | Portion of code/branches executed | Whether expectations and business rules are accurate. |
| Mutation score | Detection power for a set of simulated edits | Whether all possible real bugs are caught. |
| Fast runtime | Quick feedback for developers | Whether the system meets SLOs under real load. |
| Zero known flaky tests | Less noisy signals | Whether tests are strong enough or real envs were checked. |

Read metrics **alongside test scope, oracle quality, and remaining unverified risks**.

## 8. Complementary layers of evidence

A Java service can be right at the calculation-function level yet still fail when talking to a database, handling concurrency, or running under load. Different verification methods answer different questions:

| Form | Primary evidence | Key limits |
| --- | --- | --- |
| **Unit test** | Unit rules under controlled inputs. | Does not prove config or real dependencies work. |
| **Property-based / boundary test** | Broad samples or general invariants. | Still depends on oracles and generation domains. |
| **Contract test** | Both sides of an interface agree on data, errors, and committed behavior. | Does not prove full flows or business quality. |
| **Integration test** | Real components collaborate in a test environment. | May differ from production configs, load, and data. |
| **End-to-end test** | A critical journey works across layers. | Costly, hard to cover all combinations, environment-sensitive. |
| **Static analysis / type checking** | Certain bug patterns and rules verified without running. | Does not prove all business requirements hold. |
| **Security / performance / resilience testing** | Behavior under load, simulated attacks, or specific failures. | Applies only to chosen threat models and test conditions. |
| **Metrics and operational observability** | Real post-deploy behavior: errors, latency, failure rates. | Does not pinpoint every cause or latent bug; detection may be late. |

### When multiple layers of evidence are needed

Suppose `NetPriceCalculator` already has thorough unit tests. In a checkout API, you still must verify:

- **Data contract:** does incoming JSON use the right currency units and quantity representations?
- **Integration:** are discounts applied exactly once across order creation and payment?
- **Concurrency:** do two requests updating an order lose records or trigger duplicate transactions?
- **Operations:** are third-party errors and timeouts detected, handled, and observed properly?

Unit tests of the math cannot replace evidence for those concerns. Conversely, one green “successful purchase” E2E test does not replace boundary testing of the formula.

## 9. From “tested” to grounded engineering arguments

When evaluating a change, view test results as **part of a confidence argument**, rather than an absolute declaration.

A brief review record can include:

| Component | Example |
| --- | --- |
| **Claim to support** | Line net price is non-negative when inputs are valid and gross fits in `long`. |
| **Assumptions** | Price and discount are integer VND; quantity positive; business rule caps discount at gross. |
| **Direct evidence** | Unit tests for negative inputs, discount below/at/above gross, overflow; invariant checks across samples. |
| **Related evidence** | Rule review with stakeholders, contract/integration tests of payment flow. |
| **Unproven parts** | All `long` combinations, distributed systems, and unsimulated operational failures. |
| **Next actions** | Add boundary tests around payment handling and monitor transaction discrepancies in production. |

Presenting evidence this way lets the team state **justified confidence**, understand what is protected during refactors, and prioritize remaining risks.

### Distinguishing testing from formal proof

In certain systems, **mathematical reasoning**, model checking, or formal methods can prove a property within **a defined model and stated assumptions**. Even with formal proofs, you must examine specification accuracy, environment modeling, and implementation parts outside proof scope.

By contrast, an ordinary test suite relies on **finite executions**. It can be highly persuasive for a set of risks, yet should not be called “complete proof” without corresponding formal foundations.

## 10. Prioritizing testing by failure consequences

There is no infinite time budget to try every case. Allocate effort better by **impact, likelihood, and defect detectability**.

| Area | Primary risk | Evidence to prioritize |
| --- | --- | --- |
| Pricing, reservations, permissions | Wrong billing, negative stock, unauthorized actions | Boundary conditions, invariants, error tests, suitable transaction/integration and security tests. |
| Search, list filtering | Dropped or misordered results | Representative datasets, empty data, published sorting/filter rules. |
| Caching or state sync | Stale data, race conditions | Consistency, time, concurrency, fallback, and observability tests. |
| Partner communication | Wrong payloads, timeouts, compatibility breaks | Contract, integration, failure injection, and safe retries. |
| Low-risk content formatting | Display glitches or special characters | Formatting tests, boundary data, and needed UI checks. |

Components with severe failure consequences warrant more **independent forms of evidence**. You do not necessarily add unit tests at any cost; sometimes one integration test on transactions or authorization delivers more value than dozens of ordinary comparisons.

## 11. Practical workflow when a pull request has green tests

Before accepting “change is safe”, verify in order:

1. **Confirm run scope:** did required tests actually run on the right commit, config, and dependency versions? Were any tests disabled or filtered out?
2. **Read requirements rather than just assertions:** do expectations derive from confirmed business rules and contracts?
3. **Check boundary cases:** empty, null, 0, negative, large values, threshold points, duplicates, and error paths.
4. **Check invariants:** are there properties that must hold across an entire input class that individual examples fail to express?
5. **Inspect side effects and integration:** does new code alter I/O, transactions, timeouts, caches, configs, or processing order? Do unit tests cover those?
6. **Read metrics accurately:** coverage and mutation scores flag weak spots, yet never replace oracle or risk reviews.
7. **Note remaining limits:** what stayed untested, why it is temporarily acceptable, and what monitoring or extra evidence is needed?

If tests turn red, never tweak expected automatically to green the pipeline; first determine whether **behavior is wrong or specifications genuinely changed**. If tests pass, do not stop examining areas outside the questions those tests asked.

## 12. Common misconceptions

**“All tests green means zero bugs remain.”** No. Green applies only to the scope and expectations executed.

**“100% coverage means definitely right.”** No. Coverage does not reveal whether oracles are right, assertions are strong, or data combinations suffice.

**“More tests mean higher trustworthiness.”** Not necessarily. Duplicate tests, assertionless tests, or shared false assumptions create a false sense of security.

**“High mutation score proves bug-free code.”** No. It measures detection of simulated edits, not all real defects.

**“Mocks were used, so integration tests are unnecessary.”** Mocks control environments to test logic; they do not prove real service or database behavior.

**“Random testing ran thousands of iterations, so boundary cases can be skipped.”** No. Rare yet critical values must be picked deliberately.

**“One E2E test through a successful purchase flow is enough.”** Happy-path flows do not verify error paths, race conditions, or partial payments.

**“Without absolute proof, testing has no value.”** False. Testing is hugely valuable empirical evidence for catching defects, preventing regressions, and lowering risk—just interpret it **within its true scope**.

## 13. Self-check questions

1. A discount function passes 500 unit tests without testing discounts exceeding gross total. Can we conclude it never returns negative values? Why?
2. In the `NetPriceCalculator` example, why does testing `Long.MAX_VALUE` with quantity `2` provide different evidence than testing normal prices?
3. If a test compares output against output calculated by the implementation under test, what is the **test oracle** flaw?
4. A test suite reaches 100% line coverage with zero assertions. What real evidence does it provide?
5. Unit tests using a fake payment gateway are all green. Why must idempotency, timeouts, and transactions still be verified at real boundaries?
6. If a team changes policy from “discount exceeding gross caps net at 0” to “discount exceeding gross rejects the order”, should old expected values stay just to keep tests green?

**Hints:** (1) No; that input domain remains untested and the calculation can still produce negative values. (2) It verifies overflow is reported explicitly instead of returning corrupted numbers. (3) The test lacks an independent baseline; the same defect can appear in both expected and actual. (4) Only that code executed, without detecting wrong results automatically. (5) Fakes do not reproduce real side effects, errors, or protocols fully. (6) No; that is a **business contract change** requiring spec, test, and implementation updates per approved requirements.

## 14. Key takeaways

**A green test suite is evidence that executed checks detected no deviations, not complete proof of correctness.** The value of evidence depends on **accurate oracles, chosen inputs and boundary cases, assertion observability, test environments, and target risks**. Combine unit tests, invariant checks, contract/integration tests, static analysis, business reviews, and operational signals where appropriate. Explicitly stating what **was tested** and **was not tested** helps teams build more reliable source code that stays understandable and safe to change.
