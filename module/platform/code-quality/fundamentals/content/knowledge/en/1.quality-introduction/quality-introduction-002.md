# Is Code That Runs Correctly Good Enough?

Suppose you finish writing a feature, run it a few times, and see the right results. Can you be confident the job is done? **Not necessarily.** Running correctly is the essential first condition, yet software must still be read, understood, tested, debugged, extended, and operated throughout its lifetime.

In this introduction to **code quality**, we examine why "it works" and "it is good enough to use and maintain" are two different levels of evaluation. The goal is not to turn every piece of code into a work of perfection, but to recognize risks and invest improvement effort in the right places.

## 1. What Does "Running Correctly" Actually Mean?

A program is considered **functionally correct** when its behavior matches defined requirements for the inputs and conditions covered by those requirements.

For example, a store has the following shipping fee rule:

- VIP customers get free shipping.
- Regular customers with orders of **300,000 VND** or more get free shipping.
- Other valid orders incur a **30,000 VND** fee.

If the program returns `30_000` for a regular order of `250_000` VND and `0` for a regular order of `350_000` VND, that is a good sign. However, those two trials do not prove the program satisfies **every** case in the requirements. What happens when an order is exactly `300_000` VND? What if a VIP customer buys a very cheap item? If the order amount is negative, does the system accept it?

Distinctions to keep in mind:

| Concept | Question to Answer |
| --- | --- |
| **Compiles and runs** | Does the program compile, start up, and execute? |
| **Right on sample inputs** | Do a few tested inputs produce the expected output? |
| **Correct per requirements** | Are valid cases, boundary conditions, and business rules handled properly? |
| **Good quality** | Beyond correctness, is the code understandable, changeable, verifiable, and safe enough for real-world use? |

**A single successful run is not proof that no bugs remain.** Testing increases confidence, but it only checks the cases and properties we designed it to check.

## 2. Why Can Code That Runs Correctly Still Cause Problems?

Imagine that after the shipping feature goes live, the store raises the free-shipping threshold from 300,000 to 350,000 VND. A teammate needs to find where that rule lives, update the program, and ensure VIP perks remain unaffected. If literal numbers are scattered around, variable names are cryptic, and logic is deeply nested, a small change can become time-consuming and error-prone.

Common issues include:

1. **Hard to read:** Others cannot immediately tell which rule a piece of code implements and must trace every branch to guess intent.
2. **Hard to change:** A rule is duplicated in multiple places; missing one spot during an edit can produce inconsistent results.
3. **Hard to test:** Code depends too heavily on a database, system clock, or global state, making test cases difficult to isolate.
4. **Fragile on unusual data:** The program works on the happy path but lacks clear handling for missing data, malformed inputs, boundary values, or errors from external services.
5. **Hard to operate:** When failures occur, lacking diagnostic context or proper handling prolongs recovery time.
6. **Security or performance risks:** The program returns right answers in small tests yet leaks sensitive data, consumes excessive resources, or slows down under load.

The biggest cost of poor code quality sometimes **does not show up on the day the code is written**. It shows up in the months that follow, when the team has to fix bugs, add features, and hand work over to new teammates.

## 3. Java Example: Same Output, Different Maintainability

Consider the shipping fee feature from Section 1. In this example, assume `orderTotalVnd` is always a non-negative integer validated by the input layer. We focus on code structure quality without changing the business rule.

### Version A: runs correctly, but harder to read than necessary

```java
public final class ShippingFeeCalculator {
    public static int fee(int a, boolean b) {
        int result = 30_000;

        if (b == true) {
            result = 0;
        } else {
            if (a >= 300_000) {
                result = 0;
            }
        }

        return result;
    }
}
```

For valid inputs, the method above returns the right output. Yet readers must figure out on their own: what is `a`, what does `b` represent, why `300_000`, and what does `30_000` mean? Nested `if` statements also slow down recognizing the free-shipping rule.

This is not yet a functional bug. This is **comprehension cost and risk of mistakes during maintenance**.

### Version B: expresses intent clearly

```java
public final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_THRESHOLD_VND = 300_000;
    private static final int STANDARD_SHIPPING_FEE_VND = 30_000;

    public static int calculateFee(int orderTotalVnd, boolean isVipCustomer) {
        boolean qualifiesForFreeShipping =
                isVipCustomer || orderTotalVnd >= FREE_SHIPPING_THRESHOLD_VND;

        if (qualifiesForFreeShipping) {
            return 0;
        }

        return STANDARD_SHIPPING_FEE_VND;
    }
}
```

Observable improvements:

- **Names express meaning:** `orderTotalVnd`, `isVipCustomer`, and `calculateFee` describe the data and processing purpose.
- **Named constants:** Maintainers know `300_000` is the free-shipping threshold and `30_000` is the standard fee. The `VND` unit avoids confusion with other currencies.
- **Readable condition:** The variable `qualifiesForFreeShipping` directly expresses the business rule.
- **Simple control flow:** The free-shipping case returns early, reducing nested branches and the intermediate `result` state.

The two versions are **alternative implementations**, not two classes to keep in the same project. Given the stated input contract, they produce the exact same fee. Changing how code is organized while preserving observable behavior is called **refactoring**.

> Refactoring makes code easier to understand or maintain without intentionally changing functionality. If you add a rule to reject negative orders, the feature gains new behavior; treat that as a requirement change or bug fix requiring its own tests rather than assuming it is pure refactoring.

### Testing Behavior Before and After Improvement

A small test suite can capture key examples of the fee calculation contract:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void calculatesFeeAtImportantBoundaries() {
        assertEquals(30_000, ShippingFeeCalculator.calculateFee(299_999, false));
        assertEquals(0, ShippingFeeCalculator.calculateFee(300_000, false));
        assertEquals(0, ShippingFeeCalculator.calculateFee(300_001, false));
        assertEquals(0, ShippingFeeCalculator.calculateFee(10_000, true));
    }
}
```

The test snippet above uses **JUnit 5** and applies to Version B. To run the same test cases against Version A, the method call must be changed from `calculateFee` to `fee`. Testing values **just below, equal to, and just above the threshold** catches common mistakes between `>` and `>=`. The VIP case confirms that customer tier can grant free shipping even when the subtotal is below the threshold.

This test suite still cannot confirm the program is completely bug-free: it does not yet check invalid inputs or rules that may be added later. When requirements specify that negative data must be rejected, input validation and corresponding test cases must be added.

## 4. Dimensions That Make Up Code Quality

No single metric captures all of code quality. Depending on the system, a team must weigh multiple dimensions:

| Dimension | Positive Signs | Things to Avoid |
| --- | --- | --- |
| **Correctness** | Behavior matches requirements; edge cases are considered | Testing only the "happy path" and concluding complete correctness |
| **Readability** | Meaningful names, coherent flow, easy-to-find rules | Vague names, convoluted expressions, excessive abbreviations |
| **Maintainability** | Rules change in few places, predictable impact scope | Duplicated logic and tangled dependencies |
| **Testability** | Components have clear inputs, outputs, and dependencies | Hidden dependencies on global state or environment |
| **Reliability** | Sensible error handling, resource cleanup, proper recovery | Assuming every connection and operation always succeeds |
| **Security** | Input validation, access control, secret protection | Concatenating user input directly into SQL, logging passwords |
| **Performance** | Meets speed and resource targets under expected load | Optimizing by gut feel or ignoring measured bottlenecks |
| **Consistency** | Follows shared project conventions, smooth team collaboration | Every file using different naming or error-handling styles |

These dimensions are interconnected, yet **not identical**. Concise code is not always easy to understand; code with many abstraction layers is not always easy to maintain; code passing all existing tests is not guaranteed to be secure. Evaluation must be tied to usage context and real risks.

### Quality Does Not Mean Writing as Much Code as Possible

In the shipping example, splitting every condition into its own class, defining multiple interfaces, and building a complex configuration system can make the code **harder to follow**, even if it looks "architectural." The right level of organization should be proportional to the problem being solved.

A worthwhile improvement usually helps the next person quickly answer three questions: **What does this code do? Why does this rule exist? If requirements change, where should edits be made?**

## 5. When Can We Say Code Is "Good Enough"?

"Good enough" is not an absolute state. A study program running on sample data and a payment service serving thousands of users require different levels of verification. Time, complexity, the impact of failure, and likelihood of requirement changes all determine a reasonable level of investment.

Before considering a feature complete, review it in this order:

1. **Cross-check requirements:** Can you clearly state the inputs, outputs, and rules the code must enforce? Which assumptions have been confirmed?
2. **Examine edge cases and failures:** Have you considered exact threshold values, empty data, malformed data, and failures in dependent systems?
3. **Verify with evidence:** Do you have appropriate test cases or reliable verification methods for key behaviors?
4. **Reread like a newcomer:** Do names and structure communicate intent without guesswork? Is there duplication or complex branching worth simplifying?
5. **Assess operational risks:** Are there sensitive data, access permissions, resource-heavy operations, or errors requiring special handling?
6. **Weigh improvement scope:** Does restructuring yield benefits that clearly outweigh the cost and risk of introducing bugs?

When issues arise, prioritize **correctness and major risks first**, then improve readability and maintainability in proportion to the scope of change. Do not spend hours optimizing a few milliseconds before measuring performance, and do not leave an obvious security flaw untouched just because the program runs fine in a test environment.

### A Practical Scenario

Suppose a team finds two issues during the same review:

- **Issue A:** A method name `processData()` is too generic, but the snippet is only five lines long, well-tested, and rarely changed.
- **Issue B:** An SQL query concatenates user input directly into the command string, even though search results currently look right.

Issue B must be prioritized because it can cause **SQL injection** and compromise data. Issue A is worth improving when touching the surrounding code, but generally carries lower risk. Code quality is therefore tied to **making deliberate technical decisions**, not just scoring style points.

## 6. Self-Check

**Question 1.** A shipping fee method returns right results for two sample orders. Can you conclude the feature satisfies all requirements?

*Suggested answer:* No. You still need to verify the VIP condition, the exact 300,000 VND boundary, edge cases, and the input contract.

**Question 2.** If the output does not change, what benefit comes from renaming `a` to `orderTotalVnd` and replacing `300_000` with a named constant?

*Suggested answer:* The code expresses business meaning more clearly, reduces reading time, and helps maintainers locate the exact place to edit when rules change.

**Question 3.** If a piece of code is easy to read yet occasionally leaks sensitive data in logs, can it be considered high quality?

*Suggested answer:* No. Readability is only one dimension; security and reliability are also critical requirements.

## Key Takeaways

**Running correctly is a necessary condition, not sufficient to conclude code is high quality.** Evaluate code by how well it meets requirements, handles edge cases, is verified, can be understood, changes safely, and operates reliably. The goal of code quality is to keep software **working reliably as people and requirements change**, with effort proportional to system risk.
