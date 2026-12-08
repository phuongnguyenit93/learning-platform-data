# Mutation Testing and Evidence of Test Suite Detection Power

> **Chapter:** Test Evidence  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

A test suite can run green, execute most lines of code, and still miss a critical faulty change. For example, the rule “free shipping when subtotal is **500,000 VND or more**” is mistakenly changed from `>=` to `>`. If tests only use 600,000 VND and 100,000 VND orders, both the correct and buggy versions can pass.

**Mutation testing** asks a more practical question than “how many lines of code were executed?”:

> **If we deliberately introduce a small, controlled fault into production code, will the test suite detect the difference?**

This technique generates **mutants** (slightly modified versions of the code), runs the appropriate tests against each version, and observes whether tests fail. It adds evidence about the **defect-detection power** of a test suite, yet **does not prove the code is bug-free**, nor can it replace understanding business requirements.

After this lesson, learners will be able to:

- Explain mutation testing and distinguish *killed mutants* from *surviving mutants*.
- Understand why high line/branch coverage alone is insufficient to claim strong tests.
- Write Java/JUnit 5 tests aimed at detecting defects in boundary conditions, business branches, and exceptions.
- Read mutation testing reports, calculate an illustrative score, and recognize its limits.
- Prioritize mutants worth investigating, avoiding chasing a numeric score at the expense of real risks.

## 1. Why are “green tests” and “high coverage” not enough?

Consider a method:

```java
long shippingFee(long subtotalAfterDiscountVnd) {
    return subtotalAfterDiscountVnd >= 500_000L ? 0L : 30_000L;
}
```

A test:

```java
@Test
void largeOrderGetsFreeShipping() {
    assertEquals(0L, shippingFee(600_000L));
}
```

This test proves that **input 600,000 VND** returns 0 under the configuration run. However, it **does not prove what happens at 500,000 VND**, even though that is the value deciding the meaning of “or more”.

If `>=` is changed to `>`, the test stays green. There is no contradiction: the test never asked a question capable of distinguishing the two versions.

### 1.1. Different test signals answer different questions

| Signal | Question answered | What cannot be concluded from that signal alone |
| --- | --- | --- |
| **Test pass** | For defined cases, do results match expectations? | Whether the right risks, branches, and boundaries were tested |
| **Line coverage** | Which lines were executed during test runs? | Whether tests catch wrong results in executed lines |
| **Branch coverage** | Which branches were traversed? | Whether boundary values and outputs per branch were sufficiently verified |
| **Mutation testing** | Do selected small fault changes fail tests? | Whether all real-world bugs will be caught |
| **Review and requirement analysis** | What counts as right behavior and dangerous cases? | Whether the code executes right in every scenario |

Do not treat these techniques as rivals. Coverage helps find **unexecuted areas**; mutation testing asks about **right/wrong discrimination** in potentially executed areas; domain understanding decides **which differences matter**.

### 1.2. A weak test is not necessarily missing a function call

Example:

```java
@Test
void priceCalculationDoesNotCrash() {
    assertDoesNotThrow(() -> shippingFee(600_000L));
}
```

This test only requires no exception. If the method always returned `30_000L`, the test would still pass. It executes the line yet verifies virtually none of the expected business value.

Mutation testing exposes this gap because many mutations alter outcomes without throwing exceptions.

## 2. How mutation testing works

A mutation testing tool typically follows this cycle:

1. **Identify scope:** select production classes/methods and relevant test suites.
2. **Generate mutants:** apply small edits one by one, such as flipping comparison operators, changing return values, or inverting conditions.
3. **Run tests against mutants:** check whether any test fails compared to the original code.
4. **Classify results:** mutant detected (killed), survived, uncovered by tests, invalid, timed out, or another tool-defined state.
5. **Analyze leftovers:** pick notable mutations to add tests, revisit contracts, or adjust scope.

```mermaid
flowchart TD
    A["Original code and green test suite"] --> B["Generate a controlled mutant"]
    B --> C["Run relevant tests on mutant"]
    C --> D{"Any test detects difference?"}
    D -->|Yes| E["Mutant detected / killed"]
    D -->|No| F["Mutant survived or inadequately tested"]
    F --> G["Assess: missing assertion, missing data, equivalent, or out of scope?"]
    G --> H["Add or adjust evidence as needed"]
    H --> A
```

In real tools, mutants may be generated on source code or bytecode, and tools may run only tests considered relevant to save time. Specific report terms and states depend on tool, version, and configuration.

**Critical starting condition:** tests on the **original code** must produce reliable results. If tests already fail or flake, attributing a red test to a mutant lacks grounding.

## 3. What is a mutant and what does “killed” mean?

A mutant is an intentional, usually small modification simulating a coding mistake. Examples:

| Original code | Illustrative mutation | Possible discrepancy introduced |
| --- | --- | --- |
| `amount >= threshold` | `amount > threshold` | Wrong right at the exact threshold value |
| `enabled && authorized` | `enabled || authorized` | Accepts users satisfying only one condition |
| `!cancelled` | `cancelled` | Inverts cancellation status meaning |
| `return total - discount;` | `return total + discount;` | Wrong monetary calculation |
| `return true;` | `return false;` | Flips Boolean return |
| `if (quantity <= 0) throw ...` | Remove or invert check | Accepts invalid data |
| `repository.save(order);` | Remove call when supported | Drops required side effect |

The table above describes **conceptual mutation types**. Not every tool or config includes every edit; notably, deleting method calls depends on enabled *mutators* and technical limits of the tool.

A mutant is **killed** when a relevant test **fails because of that change**: for example, an assertion no longer holds or an unexpected exception occurs. This provides evidence that the test suite is sensitive to the class of deviation modeled by the mutant.

A mutant **survived** when the tool runs selected tests and observes no failure. That is a signal to investigate—**not yet proof that tests are badly written**. A mutant may:

- Create a real bug where tests lack discriminating inputs or assertions.
- Alter behavior in an unexecuted branch.
- Produce no observable behavioral difference within contract scope (*equivalent mutant*).
- Differ only in areas not considered requirements.
- Encounter limits in test selection, configuration, timeouts, or dependency modeling.

Some tools separate **NO_COVERAGE** for mutants never reached by any test; distinguish that from a mutant that was executed yet undetected by tests.

## 4. Running Java example: free shipping rule

Suppose a system has an illustrative business contract:

- Standard shipping fee is **30,000 VND**.
- Only orders that are **not cancelled**, in a **supported area**, and have a **post-discount subtotal of 500,000 VND or more** qualify for free shipping.
- Post-discount subtotal must be a **non-negative** integer VND amount.
- The calculation function **persists no data and calls no external services**.

This is a learning example; values do not represent an actual product policy.

### 4.1. Production code under test

```java
// StandardShippingFeePolicy.java
public final class StandardShippingFeePolicy {
    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long FREE_SHIPPING_THRESHOLD_VND = 500_000L;

    private StandardShippingFeePolicy() {
    }

    public static long calculateFeeVnd(
            long subtotalAfterDiscountVnd,
            boolean supportedArea,
            boolean cancelled) {

        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        boolean eligibleForFreeShipping =
                supportedArea
                && !cancelled
                && subtotalAfterDiscountVnd >= FREE_SHIPPING_THRESHOLD_VND;

        return eligibleForFreeShipping ? 0L : STANDARD_FEE_VND;
    }
}
```

The method has three steps: input validation, free-shipping eligibility evaluation, and fee return. Eligibility requires **all three** clauses simultaneously.

### 4.2. A weak initial test suite

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class BasicStandardShippingFeePolicyTest {
    @Test
    void eligibleLargeOrderGetsFreeShipping() {
        long feeVnd = StandardShippingFeePolicy.calculateFeeVnd(
                600_000L, true, false);

        assertEquals(0L, feeVnd);
    }
}
```

This test is useful: it confirms a large, supported-area, uncancelled order gets free shipping. Yet it fails to refute many faulty versions. For instance, with the mutant:

```java
// Mutant: uses > instead of >=
boolean eligibleForFreeShipping =
        supportedArea
        && !cancelled
        && subtotalAfterDiscountVnd > FREE_SHIPPING_THRESHOLD_VND;
```

The 600,000 VND order still ships free. This mutant **survives** without a test at exact **500,000 VND**.

### 4.3. Adding tests from the contract, not from score-gaming tricks

The suite needs cases capable of distinguishing right from wrong decisions:

| Case | Post-discount subtotal | Supported area? | Cancelled? | Expectation |
| --- | ---: | :---: | :---: | --- |
| Just below threshold | 499,999 VND | Yes | No | 30,000 VND |
| **At threshold** | **500,000 VND** | Yes | No | **0 VND** |
| Above threshold | 600,000 VND | Yes | No | 0 VND |
| Unsupported area | 600,000 VND | No | No | 30,000 VND |
| Cancelled order | 600,000 VND | Yes | Yes | 30,000 VND |
| Negative input | -1 VND | Yes | No | `IllegalArgumentException` |

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class StandardShippingFeePolicyTest {
    @Test
    void justBelowThresholdStillPaysStandardFee() {
        assertEquals(30_000L, StandardShippingFeePolicy.calculateFeeVnd(
                499_999L, true, false));
    }

    @Test
    void exactlyAtThresholdQualifiesForFreeShipping() {
        assertEquals(0L, StandardShippingFeePolicy.calculateFeeVnd(
                500_000L, true, false));
    }

    @Test
    void aboveThresholdQualifiesForFreeShipping() {
        assertEquals(0L, StandardShippingFeePolicy.calculateFeeVnd(
                600_000L, true, false));
    }

    @Test
    void unsupportedAreaDoesNotQualify() {
        assertEquals(30_000L, StandardShippingFeePolicy.calculateFeeVnd(
                600_000L, false, false));
    }

    @Test
    void cancelledOrderDoesNotQualify() {
        assertEquals(30_000L, StandardShippingFeePolicy.calculateFeeVnd(
                600_000L, true, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> StandardShippingFeePolicy.calculateFeeVnd(
                        -1L, true, false));
    }
}
```

These cases add **business-meaningful evidence**. You do not need to know which mutants a tool will create to recognize that boundary conditions, area eligibility, cancellation state, and invalid inputs are risk hotspots.

### 4.4. Which mutants will the new suite detect?

| Hypothetical mutation | Test likely to fail | Why? |
| --- | --- | --- |
| `>=` to `>` | `exactlyAtThresholdQualifiesForFreeShipping` | 500,000 VND is charged wrongly |
| `supportedArea` to `!supportedArea` | `unsupportedAreaDoesNotQualify` or valid area test | Inverts area condition |
| `!cancelled` to `cancelled` | `cancelledOrderDoesNotQualify` or valid order test | Inverts cancelled status condition |
| `&&` to `||` in a supported position | Tests where one condition fails | A single condition wrongly grants free shipping |
| `return eligible ? 0L : STANDARD_FEE_VND` to another value | Corresponding fee tests | Return value no longer matches policy |
| Remove negative input check | `rejectsNegativeSubtotal` | No longer throws promised exception |

This is a **predictive analysis based on code behavior**, not execution output from a tool. Confirming a mutant is actually detected requires inspecting the report after running mutation testing in the project environment.

### 4.5. Why not check only “no exception thrown”?

For shipping policy, a mutation returning `0L` for all orders throws no exception, yet destroys shipping revenue. Calling only `assertDoesNotThrow(...)` misses it. **Assertions must reflect key postconditions**, such as “orders just below threshold pay the fee”, not merely “method returns normally”.

## 5. How to read states in a mutation testing report

Not all unkilled mutants mean the same thing:

| Common state | General meaning | Appropriate action |
| --- | --- | --- |
| **KILLED** | A test failed due to the mutation | Check whether it failed on a meaningful assertion or random error |
| **SURVIVED** | Executed tests detected no difference | Review test data, assertions, and mutant equivalence |
| **NO_COVERAGE** | No selected test reached the mutated code | Consider adding tests or excluding out-of-scope code |
| **NON_VIABLE / INVALID** | Mutant could not form valid code or execute under tool conditions | Understand exclusion rules; do not count as strong testing |
| **TIMED_OUT** | Mutant run exceeded time limit | Distinguish mutant-induced infinite loops from slow tests or infra errors |
| **EQUIVALENT** | Mutation creates no observable difference under the contract | Typically requires manual assessment or tool heuristics |

State names, scoring formulas, and whether timed-out mutants count as “killed” differ across tools. Do not compare percentages between two reports if configurations, scopes, mutator sets, or exclusion rules differ.

### 5.1. Is a “surviving” mutant always a test defect?

No. Suppose:

```java
int max(int a, int b) {
    return a >= b ? a : b;
}
```

If a mutant changes `a >= b` to `a > b`, the two versions differ only when `a == b`. Yet in that case, both branches return the exact same value. Under a **contract observing only the returned integer with no side effects**, both versions are behaviorally equivalent.

No valid test can distinguish them via return value. Adding `max(5, 5) == 5` passes on both.

This is an **equivalent mutant**: the score may drop or the report may show an unkilled mutant even though no testing gap needs fixing. Never “force-kill” a mutant when no user-observable discrepancy exists.

### 5.2. Distinguishing uncovered from unasserted

**Uncovered:** tests never reached the expression in question.  
**Covered yet survived:** tests reached the expression, yet assertions failed to recognize the difference.

In the second case, adding tests focused on boundary values or outputs is usually far more valuable than merely executing more lines.

## 6. Mutation score: reading metrics without misinterpreting them

A common metric is the **mutation score**, the ratio of detected mutants over a denominator of included mutants. However, the denominator varies by tool and reporting convention.

To illustrate, **suppose** a report selected 20 eligible mutants and classified them as:

| Hypothetical outcome | Count |
| --- | ---: |
| Killed | 14 |
| Survived | 4 |
| No coverage | 2 |
| **Total in example** | **20** |

If the team's convention includes **all eligible mutants above** in the denominator:

```text
illustrative mutation score
  = detected mutants / total eligible mutants in scope
  = 14 / (14 + 4 + 2)
  = 14 / 20
  = 70%
```

Suppose careful analysis shows **one of the four surviving mutants is behaviorally equivalent**, and the team has a clear exclusion review process. Excluding **only that mutant** adjusts the illustrative ratio to `14 / 19 ≈ 73.7%`. This is a calculation under the stated convention, **not a claim that every tool auto-excludes equivalent mutants or uses this exact formula**.

More important than the aggregate number is **the location and meaning of surviving mutants**:

- Two mutants in authorization checks may outrank ten mutants tweaking minor message formatting.
- Uncovered mutants in payment flows can signal serious test gaps.
- An equivalent mutant represents no additional testable risk.
- Good scores on simple operators do not guarantee tests catch race conditions, cross-service defects, or wrong business contracts.

**Do not treat mutation score as the sole target.** It is most useful when read alongside coverage, risk severity, the mutant list, and concrete test evidence.

## 7. From surviving mutants to better tests

A pragmatic investigation workflow:

### Step 1: Understand original behavior

Read the business rules and contract of the mutated code. Determine what outcomes must hold for valid inputs, invalid inputs, and boundaries. Do not rush to write assertions based on **how the code happens to be implemented**, because the original code itself may be buggy.

### Step 2: Understand the exact mutation

What changes when `>=` becomes `>`? What state suffers if `save()` is removed? Does inverting a Boolean leak data? Understanding the **distinguishing scenario** allows writing short, targeted tests.

### Step 3: Pick input triggering the difference

For the 500,000 VND threshold, pick **exact 500,000 VND**. For access control, test both authorized and unauthorized users. For arithmetic, test large bounds or values exposing wrong operators.

### Step 4: Assert observable outcomes

Verify **business outcomes**, exceptions, data changes, or side-effect counts/properties per contract. Avoid asserting only that an internal helper was called if that is not a contract commitment.

### Step 5: Run tests on original code, then re-run mutation testing

Confirm new tests pass on original code and detect the target mutant. If not, check test data, tool scope, and behavioral equivalence. A new test should not be deemed “improved detection” merely because it adds more assertions.

### Step 6: Weigh scope and risk

If a mutant lives in dead code, unused logic, or out-of-contract cases, deleting code, redesigning, or adjusting scope may beat adding tests. If equivalent, document the rationale in a reviewable way.

The desired outcome is not simply “mutant switched to killed”, but **adding test evidence reflecting what the system must do right**.

## 8. Diversifying test types to boost detection power

Mutation testing does not require every mutant to be killed by a standalone unit test. Depending on failure scenarios, different evidence types complement each other:

| Test type | Example | Mutants likely exposed |
| --- | --- | --- |
| **Example-based unit test** | 499,999 / 500,000 / 500,001 VND | Wrong boundary operators, wrong fee tiers |
| **Parameterized test** | Multiple delivery modes and area conditions | Inverted branch or dropped condition |
| **Property-based test** | For all valid inputs, fee is in `{0, 30000}` | Returning out-of-domain values |
| **API contract test** | Empty result differs from query failure | Masking errors with default values |
| **Integration test** | Fee saved on order matches fee sent to payment | Dropped persistence call or wrong argument |
| **Negative authorization test** | User A cannot view User B's order | Inverted or bypassed permission check |

With **property-based testing**, pick properties that are **strong enough and independent**. “Fee is always non-negative” fails to catch `>=` changed to `>`, since both versions return only 0 or 30,000. “Eligible order at exact threshold has fee 0” distinguishes the two versions.

### 8.1. Test data and oracles

A *test oracle* is the source deciding what the right outcome is. In the shipping example, the oracle comes from **the spec granting free shipping from 500,000 VND**, not from constants read out of the method under test.

A weak test might write:

```java
long expected = StandardShippingFeePolicy.calculateFeeVnd(
        500_000L, true, false);
long actual = StandardShippingFeePolicy.calculateFeeVnd(
        500_000L, true, false);
assertEquals(expected, actual);
```

Both sides invoke the same algorithm, giving virtually zero chance of catching a wrong algorithm. A more independent test uses expected **0L** derived from the business rule.

### 8.2. Tests verifying side effects

For `saveOrder(...)`, a mutant deleting `repository.save(order)` can survive if the test only asserts the method returns `true`. When the contract requires persistence, the test must inspect saved data or verify effects at the proper boundary.

Do not replace all integration tests with mocks verifying every internal call. Verification depth must match risk and user-observable outcomes.

## 9. Using mutation testing tools in Java projects

In the Java ecosystem, **PIT (PITest)** is an example tool that mutates JVM bytecode and runs tests. It supports configurable *mutators* and scoped reporting. Exact usage depends on Java version, test runner, and build tool.

Do not treat a single command copied from the internet as sufficient for every project. Before integrating mutation testing into CI, define:

1. **Code in scope:** modules, packages, or classes containing critical rules.
2. **Tests selected and execution mechanism:** JUnit 5 or actual framework; required integration components configured properly.
3. **Mutators enabled:** default set, extended set, and mutation operators meaningful for the application.
4. **Time and resource budgets:** mutation testing runs tests many times and takes longer than ordinary test runs.
5. **Report handling rules:** who reviews surviving mutants, how equivalents are documented, and whether generated or out-of-scope code is excluded.
6. **Comparison baseline:** use identical scope, mutators, tool version, and scoring formula when tracking trends.

A reference CI workflow:

```text
Compile + baseline unit tests
         |
         v
Coverage / baseline checks
         |
         v
Mutation testing on priority scope
         |
         v
Report killed / surviving mutants
         |
         v
Review risk-tied mutants
         |
         v
Add tests, record equivalents, or adjust scope
```

For a large codebase, start with critical business classes and expand gradually. You do not need to run the heaviest mutator set after every tiny edit if the cost outweighs verification value. Running on changed code plus periodic deeper runs are options to evaluate in project context.

**Practical note:** this lesson describes techniques and Java/JUnit examples; it does not claim PIT, JUnit, or any build command was executed. Mutant states in this lesson are illustrations for reading evidence.

## 10. Limits to understand before relying on mutation scores

### 10.1. Mutation testing tries only a generated family of faults

Mutators are fault models, not an exhaustive catalog of every possible bug. They excel at exposing wrong conditions, return values, or arithmetic operators, yet do not automatically cover wrong requirement changes, distributed state bugs, deployment misconfigurations, performance under real load, or contextual data leaks not modeled.

### 10.2. Equivalent mutants cannot be “killed” via equivalent behavior

If a mutant makes no user-observable change, no valid test can prove a difference. Chasing 100% without accounting for equivalent mutants can push teams into tests coupled to implementation details or asserting non-contract behaviors.

### 10.3. Killed does not always mean a good assertion

A mutant causing an infinite loop may end via tool timeout; another may crash with `NullPointerException` before reaching business assertions. These are useful signals, yet do not guarantee the key business requirement is protected. Check **which test caught it and how**.

### 10.4. Unstable tests can make reports misleading

If a test intermittently fails on original code, it can create the illusion that many mutants were killed. Fix flaky tests, global state, ordering dependencies, external data, and unreliable timeouts before trusting metrics.

### 10.5. Optimizing the score does not mean optimizing quality

For instance, writing numerous tests to kill mutants in simple getters boosts the overall score, yet reduces risk far less than one authorization test on a sensitive data path. Mutation testing should help **pick high-value test questions**, not become a metric race.

## 11. Prioritizing mutants by risk

Teams rarely have time to address every surviving mutant at once. Prioritize by:

| Relative priority | Typical mutant | Why it matters |
| --- | --- | --- |
| **High** | Dropping permission checks, wrong billing thresholds, dropping validation that corrupts data | Severe consequences even from a single-line bug |
| **High or medium** | Wrong order state, wrong service call count, swallowing exceptions | Can cause unwanted side effects or false success |
| **Medium** | Wrong filtering, pagination, or business-impacting formatting rules | Can degrade user experience and decisions |
| **Context-dependent** | Edits in uncalled code, auxiliary getters, non-contract messages | May be lower priority, though real scope must be confirmed |
| **No test needed once equivalence is proven** | `a >= b ? a : b` changed to `a > b ? a : b` for pure numeric return | No difference exists to verify |

These labels are discussion prompts, not automatic verdicts for every product. For example, a legal notice or safety warning string can carry high impact. Weigh **severity, likelihood, usage frequency, recoverability, and the value of additional evidence**.

## 12. Checklist when reviewing mutation testing evidence

| Question | If unanswered |
| --- | --- |
| Do original code and tests run stably? | Cannot trust that killed mutants resulted from the mutation |
| Which code scope and mutators were included? | Score lacks context |
| Do tests check exact values from an independent spec? | Risk of self-referential verification against the code itself |
| Were boundary conditions and negative branches tested? | Mutants flipping `>=` or dropping checks easily survive |
| Can surviving mutants alter observable behavior? | Must distinguish test gaps from equivalent mutants |
| Are there uncovered mutants on critical business paths? | Revisit testing priorities and scope |
| How are timed-out/invalid states counted? | Avoid misreading the score |
| Do tests verify exceptions and side effects where needed? | Output-only tests can miss state defects |
| Can the test killing a specific mutant be reproduced? | Evidence is insufficient for review |
| Are scores compared across equivalent configurations? | Increases/decreases may reflect config shifts rather than quality |

## 13. Applied exercise

Suppose a loyalty points system has the rule: customers earn **Silver tier** when reaching at least **1,000 points**, with an active and unlocked account. Illustrative check function:

```java
boolean eligibleForSilver(
        int points,
        boolean active,
        boolean locked) {
    if (points < 0) {
        throw new IllegalArgumentException("Negative points");
    }
    return points >= 1_000 && active && !locked;
}
```

The current test suite contains only:

```java
@Test
void highPointsActiveCustomerIsEligible() {
    assertTrue(eligibleForSilver(1_500, true, false));
}
```

Complete these tasks:

1. List **at least four mutations** that corrupt behavior, such as changing `>=` to `>`, `&&` to `||`, dropping the lock check, or dropping the negative-points exception.
2. For each mutant, identify an input causing **original and mutated code to return different results**.
3. Add tests for **999**, **1,000**, **inactive** account, **locked** account, and **-1** points; assert both return values and exceptions.
4. Suppose a report shows 15 mutants: 10 killed, 3 survived, 2 no coverage. Under the convention including all 15 eligible mutants in the denominator, compute the illustrative mutation score and explain why it is not yet enough to conclude the suite is strong.
5. If a surviving mutant is found to be behaviorally equivalent, how will you document the reason and adjust how the metric is read?
6. Suppose this test suite gates eligibility for real monetary perks. Which mutants will you inspect first, and are integration tests with the perk-granting flow also needed? Why?

**Hint:** a meaningful mutant must tie to a **contract-significant difference**. Rather than adding piles of random data, pick cases that cleanly separate right from wrong outcomes. When reading reports, care more about **what tests can catch** than the raw percentage alone.

## Key takeaways

Mutation testing provides a way to challenge a test suite: **deliberately introduce controlled faults into code and observe whether tests catch them**. A killed mutant is concrete evidence, a surviving mutant is a signal to analyze, and equivalent mutants remind us not every edit causes an observable discrepancy. Combine mutation testing with coverage, domain understanding, boundary testing, and risk assessment; the goal is a **test suite that catches critical defects**, not merely achieving a high mutation score.
