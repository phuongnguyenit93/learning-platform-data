# Statement Coverage, Branch Coverage, and Interpretation Limits

In the **Test Evidence** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we learn how to read one of the metrics that frequently appears in CI reports: **code coverage**. In particular, two common metrics are **statement coverage** and **branch coverage**.

The module's goal is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. A strong test suite gives maintainers evidence when modifying programs. However, a “100% coverage” report easily creates excessive reassurance if we do not understand precisely what that number measures.

> **Coverage tells you which parts of the program structure were executed during the measured test runs. It does not tell you whether expected outcomes are right, whether assertions are strong enough, or whether bugs lurk outside the executed scenarios.**

This lesson focuses on interpreting *statement coverage*, *branch coverage*, and their limits in Java development.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what statement coverage and branch coverage measure.
2. Distinguish a line of code having executed from a behavior having been verified.
3. Calculate coverage from small examples and recognize why 100% statement coverage can still miss branches.
4. Explain why 100% branch coverage can still miss bugs in boundary values, condition combinations, state, or integration.
5. Read Java coverage reports without confusing line coverage with statement or branch coverage.
6. Choose additional test cases based on requirements and risks, rather than trying merely to raise a percentage.
7. Combine coverage with meaningful assertions, boundary values, mutation testing, and integration testing.
8. Communicate evidence scope honestly when bringing test results into code reviews or release decisions.

## 2. What does coverage actually measure?

Coverage tools record which parts of code were executed during tracked runs. Depending on the metric and tool, a “code part” may be a statement, source line, bytecode instruction, conditional branch, method, or another unit.

Picture it as:

~~~text
Program code
    |
    +-- Execution paths chosen by inputs and state
    |          |
    |          v
    |     Executed statements / branches
    |          |
    |          v
    |     Tool records coverage
    |
    +-- Unexecuted paths
               |
               v
         Areas lacking execution evidence
~~~

Coverage depends on the **executed test subset**, **code version**, **measurement tool configuration**, and **scope of code included in the report**. A run with only unit tests can yield different numbers than one combining integration tests. Excluding code from the report also changes the denominator.

Coverage is **information about execution extent**, not a general proof of correctness.

### 2.1. A simple quantitative model

For the counted units within report scope:

\[
\text{Coverage} = \frac{\text{Number of covered units}}{\text{Total number of units counted}} \times 100\%
\]

The exact figure depends on how a “unit” is defined. If the denominator has 10 executable statements and tests ran through 8, *statement coverage* under that model is 80%. If there are 6 branch outcomes to consider and tests executed 4, *branch coverage* under that model is about 66.7%.

This is an **example calculation**, not a claim that all tools count statements and branches identically.

## 3. Statement coverage

**Statement coverage** is the proportion of executable statements that ran at least once during the measured test suite.

Conceptually:

\[
C_{\text{statement}} =
\frac{\text{Number of statements executed at least once}}
{\text{Total number of executable statements}}
\times 100\%
\]

A statement only needs to execute **once** to be counted as covered. How many times it ran and which values it processed are not directly reflected in the formula.

### 3.1. Java example: all statements run yet a branch is missed

Suppose a shipping policy states: orders of 500,000 minor currency units or more ship free; smaller orders incur a 30,000 fee.

~~~java
static int shippingFee(long subtotalCents) {
    int fee = 30_000;
    if (subtotalCents >= 500_000) {
        fee = 0;
    }
    return fee;
}
~~~

First test:

~~~java
@Test
void offersFreeShippingForLargeOrder() {
    assertEquals(0, shippingFee(600_000));
}
~~~

With input `600_000`, the initial assignment, the reassignment `fee = 0`, and the return statement all execute. Under the statement-counting model above, **100% of statements in the method were executed**.

Yet the condition `subtotalCents >= 500_000` was only evaluated for its **true** branch. No execution proved the method returns 30,000 for orders **below** the threshold.

This is a key limit: **executing all statements once does not mean testing every control-flow direction**.

### 3.2. Simply running through statements does not verify outcomes

If someone writes:

~~~java
@Test
void exercisesShippingFee() {
    shippingFee(600_000);
}
~~~

The test executes the exact same statements, yet **has no assertion** confirming the fee must be 0. For instance, if the implementation had a bug returning 15,000, this test would still pass as long as no exception was thrown.

A valuable test must connect to **requirements and expected outcomes**, not merely generate execution activity to inflate coverage.

## 4. Branch coverage

**Branch coverage** measures the proportion of control-flow decision outcomes executed. For a simple `if` condition that can evaluate to both `true` and `false`, we care about both outcomes.

Under a simple model:

\[
C_{\text{branch}} =
\frac{\text{Number of branch outcomes executed}}
{\text{Total number of counted branch outcomes}}
\times 100\%
\]

In the shipping fee example, there are two paths:

~~~text
           subtotal >= 500_000?
                    |
              +-----+-----+
              |           |
            true         false
              |           |
           fee = 0    keep fee = 30_000
              |           |
              +-----+-----+
                    |
               return fee
~~~

| Test input set | Condition outcomes occurred | Statement coverage per example | Branch coverage per example |
| --- | --- | --- | --- |
| Only `600_000` | Only `true` | 100% | 1/2 = 50% |
| `600_000` and `400_000` | Both `true` and `false` | 100% | 2/2 = 100% |

This illustrates a **source-code condition model**. Specific tools may measure branching instructions at the bytecode level and report additional metrics, so displayed numbers can differ from manual counts.

### 4.1. Adding a test for the missing branch

~~~java
@Test
void chargesShippingBelowThreshold() {
    assertEquals(30_000, shippingFee(400_000));
}
~~~

The new test executes the `false` branch while verifying part of the requirement for sub-threshold orders. This is the sensible way to use coverage: **find missed branches, examine the business reason, and add meaningful assertions**.

### 4.2. Why is branch coverage generally more informative than statement coverage?

An `else` path might contain no explicit statements of its own, yet still represent a distinct behavioral case. Branch coverage exposes that unexecuted case.

However, it does not tell you **which values within each input group** were selected, or whether results were verified properly. Branch coverage adds information beyond statement coverage; it does not replace requirement analysis.

## 5. 100% branch coverage can still miss boundary value bugs

Suppose a developer writes the wrong comparison operator:

~~~java
// Violates requirement: exact threshold 500_000 still gets charged.
static int shippingFeeWithBug(long subtotalCents) {
    if (subtotalCents > 500_000) {
        return 0;
    }
    return 30_000;
}
~~~

The following suite checks both directions:

~~~java
@Test
void freeForClearlyLargeOrder() {
    assertEquals(0, shippingFeeWithBug(600_000));
}

@Test
void chargesForClearlySmallOrder() {
    assertEquals(30_000, shippingFeeWithBug(400_000));
}
~~~

Both tests **pass**, and both `true` and `false` outcomes of the condition executed. Under this `if` branch model, **branch coverage is 100%**.

Yet a test at the **exact threshold** catches the defect:

~~~java
@Test
void freeAtExactThreshold() {
    assertEquals(0, shippingFeeWithBug(500_000));
    // FAIL: actual is 30_000.
}
~~~

Decision table for the threshold:

| Merchandise subtotal | Business requirement | Version using `>` |
| ---: | --- | --- |
| 499,999 | Fee 30,000 | Correct |
| 500,000 | Fee 0 | **Wrong** |
| 500,001 | Fee 0 | Correct |

Lesson: **branch coverage checks that paths were traversed, but does not ensure tests selected the most critical values along those paths**.

Complementary techniques such as **boundary value analysis**, **equivalence partitioning**, and **decision tables** help select more meaningful inputs.

## 6. Compound conditions: one overall branch can hide multiple possibilities

In Java, conditional expressions can combine multiple clauses:

~~~java
static boolean eligible(boolean premium, long subtotalCents) {
    return premium && subtotalCents >= 200_000;
}
~~~

Behavior depends on both parts: whether the customer has premium status and whether the subtotal meets the threshold.

| `premium` | `subtotalCents >= 200_000` | Result |
| --- | --- | --- |
| `false` | `false` | `false` |
| `false` | `true` | `false` |
| `true` | `false` | `false` |
| `true` | `true` | `true` |

### 6.1. Seeing both overall outcomes does not mean covering all combinations

If we only test:

- Regular customer, low amount → `false`.
- Premium customer, high amount → `true`.

We have observed both **overall outcomes** of the expression, yet have not tested a premium customer with a low amount or a regular customer with a high amount. A mistake in one business clause can still slip through.

**Distinguish measurement methods:** some tools record branches for each bytecode jump generated by `&&`. Thus, “tested overall true and false of the expression” **does not necessarily equal 100% branch coverage reported by a tool**.

### 6.2. Testing the independent effect of each condition

For two clauses A and B in `A && B`, these three cases show each clause can independently alter the outcome when the other is held appropriately:

1. A = `true`, B = `true` → `true`.
2. A = `false`, B = `true` → `false`.
3. A = `true`, B = `false` → `false`.

This is the intuition behind stricter criteria such as **Modified Condition/Decision Coverage (MC/DC)**, where each condition must be shown to independently affect the decision outcome under the applicable definition. Do not treat those three example cases as a universal recipe for complex expressions: coupled, repeated, or non-independent conditions may require deeper analysis.

### 6.3. Short-circuiting makes tool-accurate measurement even more important

Java evaluates `&&` and `||` left-to-right with short-circuiting:

~~~java
if (customer != null && customer.active()) {
    grantBenefit();
}
~~~

If `customer == null`, `customer.active()` is never called. The two cases “customer does not exist” and “customer exists but is inactive” both yield an overall `false`, yet have different execution behavior.

When analyzing coverage reports for compound expressions, understand **which branch outcomes the tool actually instrumented**, and avoid equating a percentage with “all combinations tested”.

## 7. Why is full path coverage also hard to achieve?

*Path coverage* considers possible execution paths through a piece of code. With multiple independent conditions, the number of path combinations grows very quickly.

For example, with 10 sequential independent binary decisions, up to \(2^{10} = 1024\) outcome combinations can exist. Loops with arbitrary iteration counts and environment-dependent calls can create vastly larger—or unbounded—path spaces.

Thus:

- **Statement coverage:** did each statement run?
- **Branch coverage:** did measured branch directions occur?
- **Path coverage:** did specific paths across those branches occur?

100% branch coverage **does not imply** 100% path coverage. Tests might take A-true in one case and B-true in another, without ever running the sequence A-true followed by B-true if that combination matters.

In practice, teams select **high-risk paths** rather than trying to cover every combination. Techniques like pairwise testing, decision tables, state testing, property-based testing, or fuzzing can help depending on the problem.

## 8. Complete Java example: from missing branches to justified tests

Suppose the system requirement states:

> Order subtotal must be non-negative. Premium customers receive a 10% discount when subtotal reaches at least 200,000 minor currency units. The discount is rounded down to the smallest unit. Non-premium customers or orders below the threshold get no discount.

### 8.1. Business function

~~~java
public final class DiscountPolicy {
    private DiscountPolicy() {}

    public static long discountCents(boolean premium, long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (!premium) {
            return 0;
        }

        if (subtotalCents < 200_000) {
            return 0;
        }

        return subtotalCents / 10;
    }
}
~~~

The function contains three `if` decisions, each having `true` and `false` directions in the source model.

Scenarios to verify go beyond “entering a branch”:

- Negative input must throw an exception.
- Regular customers receive no discount, even on high subtotals.
- Premium customers below threshold receive no discount.
- Premium customers **at exact threshold** receive the discount.
- Values not divisible by 10 must round down via integer division.

### 8.2. JUnit 5 suite covering risk cases

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> DiscountPolicy.discountCents(true, -1));
    }

    @Test
    void regularCustomerDoesNotGetDiscount() {
        assertEquals(0,
                DiscountPolicy.discountCents(false, 500_000));
    }

    @Test
    void premiumCustomerBelowThresholdDoesNotGetDiscount() {
        assertEquals(0,
                DiscountPolicy.discountCents(true, 199_999));
    }

    @Test
    void premiumCustomerAtThresholdGetsDiscount() {
        assertEquals(20_000,
                DiscountPolicy.discountCents(true, 200_000));
    }

    @Test
    void discountUsesIntegerRoundingDown() {
        assertEquals(20_001,
                DiscountPolicy.discountCents(true, 200_019));
    }
}
~~~

With this suite, both `true` and `false` directions of all three `if` statements execute, and assertions check **distinct requirements**. This is far better test design than picking a few random inputs just to turn a report green.

### 8.3. Mapping decisions to test cases

| Decision | `true` path checked by | `false` path checked by |
| --- | --- | --- |
| `subtotalCents < 0` | `rejectsNegativeSubtotal` | Non-negative input cases |
| `!premium` | `regularCustomerDoesNotGetDiscount` | Premium cases |
| `subtotalCents < 200_000` | `premiumCustomerBelowThresholdDoesNotGetDiscount` | Threshold-meeting premium cases |

When spotting an uncovered branch, use this table to ask: **is there a valid business or error case that hasn't been tested yet?** If the branch is genuinely unreachable per contract, re-examine the design or preconditions rather than inventing meaningless inputs to “paint” the report green.

### 8.4. Bugs can still exist even with full coverage

Even after every branch runs, questions remain outside the function:

- Is `premium` fetched accurately from customer state?
- Can two threads concurrently redeem a promo code past its usage limit?
- Are monetary amounts in API/database in the right units, or mixed up between major and minor units?
- Does the rounding spec match legal and business requirements?
- Do discount rates vary by campaign in ways the function does not yet model?

These questions require integration tests, spec cross-checks, and other evidence. **Coverage of one function does not evaluate the entire business lifecycle.**

## 9. Measuring coverage in Java practice: know which metric you are viewing

Popular Java coverage tools such as **JaCoCo** instrument programs during test runs and report measures of executed code.

Important caveat: **not every tool displays “statement coverage” as a separate metric**. For example, JaCoCo reports metrics like *instruction coverage*, *line coverage*, *branch coverage*, *method coverage*, and *complexity coverage*. These are built from bytecode information and mapped back to source lines when debug symbols are available.

### 9.1. Statement, line, and instruction coverage differ

| Metric | Unit measured | Practical interpretation |
| --- | --- | --- |
| **Statement coverage** | Executable statements as defined by tool/model. | Did each statement run at least once? |
| **Line coverage** | Source lines containing executable code per tool mapping. | Was a line's code executed fully, partially, or not at all? |
| **Instruction coverage** | Compiled instructions, e.g., JVM bytecode. | How many instructions executed? |
| **Branch coverage** | Conditional branch targets counted by the tool. | Which branch outcomes have not executed? |

A single Java line can contain **multiple expressions or multiple branches**; a single source statement can compile into many bytecode instructions. Therefore, **100% line coverage must not be automatically interpreted as 100% statement coverage or 100% branch coverage**.

### 9.2. Reading reports within proper scope

When reviewing a coverage report, first verify:

1. **Test suite run:** unit tests only, or integration tests as well?
2. **Calculation scope:** which packages/classes are included, which are excluded?
3. **Code version:** which commit/build does the report belong to?
4. **Metric definition:** are you looking at line, instruction, branch, or another metric?
5. **Gaps:** do uncovered branches/methods belong to critical business logic or auxiliary code?
6. **Instrumentation config:** do debug info, tool filters, and generated-code handling affect the numbers?

If two teams use different configurations and scopes, comparing “team A has 90%, team B has 80%” easily leads to wrong conclusions.

### 9.3. Bytecode branches and exceptions

Some tools, including JaCoCo, count branches based on bytecode jump instructions like `if` and `switch`; **control-flow edges caused by exception handling are not necessarily counted in branch coverage**. Thus, `catch` paths and exception-throwing cases must be designed from risk, even when branch reports look complete.

Similarly, short-circuit expressions, ternaries, `switch`, lambdas, or compiler-generated code can affect how a tool highlights uncovered code. When a metric looks unusual, consult the documentation for the **exact tool version** and compare source code against real scenarios.

## 10. Why does 100% coverage not mean 100% correctness?

There are multiple independent reasons:

### 10.1. The oracle may be wrong

A *test oracle* is the rule determining expected outcomes. If the true requirement is free shipping at 500,000 yet the test expects a 30,000 fee at the threshold, a buggy implementation can pass with very high coverage.

### 10.2. Assertions may be weak or missing

A test that only invokes a function, or checks only non-null results, will not necessarily catch wrong business values. Coverage does not assess assertion strength.

### 10.3. Boundary values were not chosen

A test set can hit both branches without checking exact thresholds, negative numbers, huge numbers, or expiration dates. Overflow, wrong comparison operators, and rounding bugs can slip through.

### 10.4. Interacting conditions and states

Branch A may have run, and branch B may have run, without any case where A and B happen together. For stateful objects, **call ordering** can also affect behavior.

### 10.5. Integration and environment defects

Unit tests may use fake repositories and mock APIs, missing issues with commits, permissions, serialization, timeouts, or real environment configs.

### 10.6. Concurrency and rare events

Two sequential tests passing do not prove read–check–write operations are atomic under concurrent threads. The space of concurrent schedules is usually vastly larger than measured test runs.

### 10.7. Missing functionality never appears in the denominator

If a requirement demands a validation step that **has not been written yet**, coverage of existing code can still be 100%. Coverage has no knowledge of business behaviors that ought to exist but are absent from the codebase.

## 11. Supplementing evidence: mutation testing and property checks

Coverage shows code ran; the next question is **“if the code is slightly wrong, will tests notice?”**

### 11.1. Mutation testing

Mutation testing tools make small edits to code, such as:

- Changing `>=` to `>`.
- Changing `+` to `-`.
- Negating a Boolean result.
- Removing an action or altering a return value.

The test suite then runs against the mutated version. If tests catch the difference and fail, the mutant is **killed**. If tests still pass, cases or assertion strength may be lacking.

For instance, a mutant changing `subtotalCents >= 500_000` to `subtotalCents > 500_000` will be caught by a test at **exact threshold 500,000**, yet may survive if tests only check 400,000 and 600,000—even with 100% branch coverage.

**Limit:** some mutants are behaviorally equivalent within the contract domain; not every surviving mutant is a test gap. Mutation testing adds signal, not absolute proof of correctness.

### 11.2. Property-based testing

Instead of listing only a few datasets, you can state properties that hold across an input domain.

For the discount function:

- For `subtotalCents >= 0`, the result is non-negative.
- For non-premium customers, the discount is always 0.
- For premium customers, subtotals below the threshold receive no discount.
- For valid values, the discount never exceeds the subtotal.

A property-based testing tool can generate many cases searching for counterexamples. Still, the **data generator**, **applicable domain**, and **written properties** must themselves be accurate; an overly weak property can still miss bugs.

### 11.3. Evidence to add by risk

| Risk | Appropriate supplementary evidence |
| --- | --- |
| Errors at monetary thresholds or expiration dates | Boundary values, decision tables, business examples. |
| A compound condition clause has no real effect on outcome | Cases making each condition change the result, logic analysis, MC/DC when needed. |
| Weak assertions | Mutation testing, oracle review, and expected-outcome review. |
| Failures after a sequence of operations | State-transition testing, pre/post invariant checks. |
| Transactions losing updates | Integration tests with real storage, atomicity reasoning. |
| Incompatible APIs | Contract tests and multi-version client testing. |
| Unpredictable inputs | Fuzzing, property-based testing, unusual data checks. |

## 12. Is low coverage always bad?

**Unexecuted code is a signal to investigate.** However, not every line or branch carries equal risk and value.

Examples:

- A miscalculated payment fee branch can cause financial loss.
- An error-handling branch for dependency timeouts can cause data loss.
- A minor debug logging path may be weighed with appropriate priority.
- Auto-generated code, code running only on another platform, or an error path unreachable under proven assumptions may warrant separate analysis.

Do not skip tests for critical behaviors merely because they are hard to trigger. For error branches, you may need control points like stubs, fakes, integration environments, or fault injection to create the right conditions.

Conversely, forcing every branch “green” using assertionless tests, altering production code just to ease measurement, or arbitrarily excluding code from reports makes metrics look pretty while **weakening evidence value**.

### 12.1. Unreachable cases

If a tool reports an unexecuted branch that you believe is unreachable, ask:

1. Which precondition or invariant makes that branch impossible?
2. Is that invariant checked or enforced at every call site?
3. If the assumption fails in production, should that branch handle it safely?
4. Can dead code be removed or the contract clarified for readers?

Do not label code “unreachable” purely on intuition. A rare production scenario might simply be something ordinary tests have not reproduced yet.

## 13. Using coverage as an investigation tool in code review

A practical workflow when reviewing a pull request modifying Java logic:

1. **Read requirements first.** Identify behaviors to add/modify, boundary cases, and what must remain unchanged.
2. **Read the diff.** Locate new `if`, `switch`, compound conditions, exceptions, and side effects.
3. **Check coverage of changed code.** Which newly added or edited statements/branches have not been executed in tests?
4. **Tie branches to business rules.** Is an unexecuted branch a valid case, error case, rare condition, or dead code?
5. **Add tests with oracles.** Write assertions on outputs, exceptions, data, or events per contract.
6. **Review boundaries even if coverage is full.** Probe exact thresholds, near-threshold values, and risky unusual values.
7. **Check integration level if needed.** Unit test coverage does not replace database, API, or concurrency guarantees.
8. **Document evidence scope.** Clearly state what was verified and which risks still depend on environments or other test levels.

### 13.1. Example of a clear review comment

> “The branch for orders below 500,000 was not executed in the unit test suite. I suggest adding a case at 499,999 and checking for the 30,000 fee. There is currently a test for a 600,000 order, but no test at the exact 500,000 threshold to catch `>` instead of `>=`. After adding these, let's check both the assertion results and branch coverage of the changed code.”

This comment identifies **behavior lacking evidence**, rather than merely demanding a prettier percentage.

### 13.2. When coverage rises while quality may not

Suppose a PR adds tests invoking hundreds of methods with few assertions. Line coverage can jump significantly. You still must check whether the new tests catch wrong outputs, missed state updates, or wrong boundaries.

Another PR adds a few boundary tests that barely nudge coverage yet catch a real billing bug. In that context, **verification value** can far outweigh percentage delta.

## 14. Setting quality gates without turning metrics into box-ticking

Teams can use a coverage threshold in CI to warn when a change sharply drops test levels. This is a useful governance tool when its scope is understood properly.

### 14.1. Thresholds need context

A blanket rule like “every module must reach 80% line coverage” does not guarantee equal fairness or quality. Modules differ in risk, dependencies, stability, and environment controllability.

Prefer prioritizing:

- Critical financial, authorization, and data-state rules having tests for both normal paths and reachable error paths.
- New changes adding evidence proportional to new behavior.
- Uncovered branches having documented explanations or risk-based verification plans.
- Rejecting coverage increases achieved by dropping assertions, weakening tests, or excluding code without justification.

### 14.2. Changed-code coverage vs. overall coverage

Whole-repository coverage can be skewed by lots of old, rarely touched code. Coverage of **recently changed code** helps assess whether a PR was tested adequately.

Still, looking only at *diff coverage* has limits: a small data or contract change can affect code **outside the diff**. Relevant regression and integration tests still need to run.

### 14.3. What to learn from a coverage drop

If branch coverage drops after a change, a helpful question is:

> “Which branch was added or stopped running? What scenario does it represent? Should we test it, redesign it, or document the scope?”

This question generates concrete engineering value rather than an automated message saying “79.9%, failed by 0.1%”.

## 15. Real-world scenario: green coverage yet wrong shipping fee charged

A development team had a 100% branch coverage report for its shipping fee function. They used two cases:

- Order 400,000 → fee 30,000.
- Order 600,000 → fee 0.

After release, customers with orders of **exactly 500,000** were still charged a fee. The code used `subtotal > 500_000` instead of `subtotal >= 500_000`.

### 15.1. Root cause analysis

Coverage recorded both `true` and `false` branches, so **the metric itself was not miscalculated**. The problem lay in **test data design**: the team never checked the exact boundary defined in the spec.

Failures could span multiple layers:

- The requirement “500,000 or more” was never translated into a test at exact 500,000.
- Reviewers checked only the coverage percentage without inspecting the test cases.
- Tests lacked assertions protecting key boundary conditions.

### 15.2. Fixes with lasting value

1. Confirm the free-shipping requirement at **500,000 or more** and the currency unit used.
2. Add regression tests at 499,999, 500,000, and 500,001.
3. Fix the comparison operator; keep assertions tied to business requirements.
4. Trace the path from cart data to the fee function so pre-discount and post-discount subtotals are not confused.
5. Keep coverage as a signal for unexecuted branches; use boundary value tables to check **accuracy and sufficiency of test cases**.

This scenario illustrates that **accurate coverage can still coexist with an insufficiently strong test suite**. The improvement is combining multiple forms of evidence.

## 16. Self-assessment exercises

### Scenario A: 100% statements, 50% branches

Consider:

~~~java
int handlingFee(boolean urgent) {
    int fee = 10_000;
    if (urgent) {
        fee = 20_000;
    }
    return fee;
}
~~~

The only test calls `handlingFee(true)` and asserts 20,000.

**Question:** under statement counting and two `if` branches, what is the coverage? Which case is missing?

**Hint:** all statements ran, but only the `true` path executed. Add a test for `handlingFee(false)` expecting 10,000.

### Scenario B: 100% branches, still violates requirement

A function grants free shipping when order value is **greater than or equal to** 1,000, yet the code uses `> 1_000`. Tests with 900 and 1,100 both pass.

**Question:** why can branch coverage be complete while the bug remains?

**Hint:** both condition outcomes were traversed, yet the exact 1,000 threshold was missed. Add boundary values 999, 1,000, and 1,001.

### Scenario C: unexecuted timeout-handling branch

Code calls a payment API, catches a timeout exception, and transitions to “pending confirmation”. The report shows the timeout handler is uncovered.

**Question:** what should you do to gather evidence without waiting for a real provider outage?

**Hint:** build a stub or integration environment that returns a timeout on demand, and check state and call counts. If transaction and queue consistency need verification, add integration tests at the real boundary.

### Scenario D: a compound condition

A feature only grants a discount when `premium && amount >= threshold`. The suite has only two cases: regular customer with low amount, premium customer with high amount.

**Question:** which combinations are missing and why should you also check how the tool counts branches?

**Hint:** regular customer with high amount and premium customer with low amount have not been tried. Two overall Boolean outcomes do not automatically show all sub-conditions evaluated both ways in bytecode.

## 17. Checklist for interpreting coverage reports

- [ ] I know whether the report measures **statement, line, instruction, or branch coverage**.
- [ ] I know the code version, scope, and test suite used to generate the report.
- [ ] I do not equate “line executed” with “behavior verified”.
- [ ] Tests have assertions derived from confirmed requirements or contracts.
- [ ] New branches and critical error branches have been analyzed.
- [ ] I checked **boundary values** even when coverage was 100%.
- [ ] For compound conditions, I understand which sub-conditions and combinations were checked.
- [ ] I considered exceptions, state, concurrency, and integration boundaries where relevant.
- [ ] I know coverage cannot measure missing behavior in specs or unwritten code.
- [ ] Any report exclusions have clear justification and scope.
- [ ] I do not add assertionless method-calling tests just to polish percentages.
- [ ] I can explain what evidence supports confidence in the change and what remains unverified.

## 18. Conclusion

**Statement coverage** shows which statements ran; **branch coverage** adds information about control-flow directions. Both are valuable signals for finding code untouched by tests, especially in changes introducing new conditions and error cases.

However, **no coverage percentage by itself proves software is correct**. A test needs an accurate oracle and strong assertions; a covered branch needs suitable inputs, especially at boundary values; and data, concurrency, and integration risks demand other evidence.

In **CODE_QUALITY_FUNDAMENTALS**, using coverage properly means turning reports into **specific questions about behaviors needing verification**. Maintainers gain real confidence when changing code if they know precisely which cases were tested, why they were chosen, and the limits of the conclusion—rather than staring at a percentage alone.
