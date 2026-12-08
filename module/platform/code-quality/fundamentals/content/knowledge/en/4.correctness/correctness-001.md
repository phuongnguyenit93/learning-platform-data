# Turning Requirements into Testable Behavior

A feature can **run without errors**, be cleanly written, and achieve high test coverage yet still return results that violate user expectations. The cause usually lies not in Java syntax, but in the gap between **what the user asked for**, **what the development team understood**, and **what the program actually does**.

In the **CODE_QUALITY_FUNDAMENTALS** module, the goal is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Correctness** chapter, the foundational step is turning a natural-language requirement into **clear rules, observable behavior, and verifiable evidence**. When this is done, developers know what they must build, testers know what to verify, and business stakeholders have a concrete basis to accept the result.

## Learning Objectives

After this lesson, you will be able to:

- Identify ambiguities in a requirement and ask clarifying questions before implementation.
- Translate a requirement into **input conditions, outputs, business rules, error cases, and acceptance criteria**.
- Write behavioral examples using the **Given–When–Then** template, including boundary values.
- Link requirements to Java code and JUnit tests to detect discrepancies between expectations and reality.
- Distinguish between **tests passing** and **having sufficient evidence for correctness**.

## 1. Correctness Starts with a Verifiable Requirement

**Correctness** is the degree to which software behavior satisfies its defined requirements and rules. A program cannot be concluded to be correct merely because it compiles successfully, throws no exceptions, or passes tests chosen by the author of the code.

Consider the initial requirement:

> “Orders from 500,000 VND qualify for free shipping.”

This sentence sounds simple, yet it is not sufficient for consistent implementation:

- Is “order value” measured before or after applying discount codes?
- Are taxes, gift-wrapping fees, or shipping fees included in the 500,000 VND threshold?
- Does **exactly 500,000 VND** qualify for free shipping?
- Does this apply to all shipping methods and all delivery addresses?
- What happens if the total is 0, negative, or has not finished being calculated?
- When the threshold is not met, what is the shipping fee?

Two developers can write two different implementations and both believe they did it right. Therefore, **the first step is agreeing on the meaning of the requirement**, not writing an `if` statement.

## 2. From a Prose Description to a Behavioral Contract

To illustrate, suppose the product team has confirmed **the following rules** for the *domestic standard shipping fee calculation* feature. This is a hypothetical example specification, not a universal e-commerce rule.

| ID | Clarified Rule | Testable Result |
| --- | --- | --- |
| SHIP-01 | The input is the merchandise total **after discounts, excluding shipping fees**, in **whole Vietnamese Dong (VND)** | The function accepts an integer representing the amount in VND |
| SHIP-02 | Merchandise total **is 500,000 VND or more** | Shipping fee is **0 VND** |
| SHIP-03 | Merchandise total **is from 0 to under 500,000 VND** | Shipping fee is **30,000 VND** |
| SHIP-04 | Negative merchandise total | Reject with an invalid input error |
| SHIP-05 | Fee calculation does not mutate the order or call external services | The same valid input always produces the same result |

**Scope:** these rules apply only to domestic standard delivery. Express delivery, international shipping, membership-tier free shipping, and checkout eligibility conditions are separate requirements that need their own specifications if supported by the product.

We can express the fee calculation rule as a function:

\[
\operatorname{shippingFee}(t)=
\begin{cases}
\text{error}, & t<0\\
30\,000, & 0\le t<500\,000\\
0, & t\ge 500\,000
\end{cases}
\]

Where \(t\) is the merchandise total after discounts, in VND. The formula states the **boundaries** and **expected outputs** explicitly; therefore, it is easier to verify and translate into code than the initial statement.

### Essential Components of a Behavioral Specification

| Component | Question | Example in the Shipping Fee Feature |
| --- | --- | --- |
| Input | What data is received, of what type, and in what unit? | `long`, whole VND after discounts |
| Preconditions | What must be true before processing? | Total has been calculated and is non-negative |
| Rules | Under which conditions is each result chosen? | `t >= 500_000` yields a fee of 0 |
| Postconditions | After processing, what must be true? | Fee belongs to the set {0, 30,000} VND |
| Invalid input handling | What happens if preconditions are not met? | Throw `IllegalArgumentException` |
| Side effects | Does the function write data or make external calls? | None |
| Out-of-scope exclusions | What is not specified in this feature? | International shipping, express shipping |

A requirement is **testable** when at least one observation or test can be defined to distinguish **pass** from **fail**. Statements such as “shipping fees must be reasonable” or “the feature must work well” need further clarification because they lack measurable criteria or expected outcomes.

## 3. Writing Acceptance Criteria in Given–When–Then Format

**Given–When–Then** helps describe a scenario from a behavioral perspective:

- **Given**: the initial state or precondition.
- **When**: the action or event under test.
- **Then**: the observable outcome that must occur.

Example:

~~~gherkin
Feature: Calculate domestic standard shipping fee

  Scenario: Meets the exact free-shipping threshold
    Given the merchandise total after discounts is 500000 VND
    When the system calculates the shipping fee
    Then the shipping fee is 0 VND

  Scenario: One VND below the threshold
    Given the merchandise total after discounts is 499999 VND
    When the system calculates the shipping fee
    Then the shipping fee is 30000 VND

  Scenario: Invalid merchandise total
    Given the merchandise total after discounts is -1 VND
    When the system calculates the shipping fee
    Then the system rejects the input with the specified error
~~~

These are behavioral scenarios; they do not necessarily require a dedicated BDD tool. They can be translated directly into regular JUnit tests. What matters is that **business stakeholders and developers share the same expected outcome**.

### Covering Scenario Categories

A single case like “a 600,000 VND order gets free shipping” is not enough to prove the entire rule. You need to consider:

| Scenario Category | Example Data | Result per Specification |
| --- | ---: | ---: |
| Lowest valid value | 0 | 30,000 |
| Below threshold | 120,000 | 30,000 |
| **Just below threshold** | **499,999** | **30,000** |
| **Exact threshold** | **500,000** | **0** |
| Just above threshold | 500,001 | 0 |
| Far above threshold | 2,000,000 | 0 |
| Invalid input | -1 | Error |

Focusing on **boundary values** has a clear reason: defects like using `>` instead of `>=` often go undetected when testing only values far away from the threshold.

## 4. Translating the Specification into Java Code

Once all parties have agreed on the rules, the implementation can be short and clear:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    private ShippingFeePolicy() {
        // Utility class: no instantiation needed.
    }

    public static long calculate(long merchandiseTotalVnd) {
        if (merchandiseTotalVnd < 0) {
            throw new IllegalArgumentException(
                "merchandiseTotalVnd must not be negative"
            );
        }

        if (merchandiseTotalVnd >= FREE_THRESHOLD_VND) {
            return 0L;
        }

        return STANDARD_FEE_VND;
    }
}
~~~

Here, the `long` type is chosen because the input is **specified as whole VND** without fractional parts. If the domain involves multiple currencies or fractional amounts, a monetary model with explicit units and rounding rules—such as `BigDecimal` paired with a currency code—should be used; money should not be implicitly converted to `double` and compared.

Notice the traceability between rules and code:

- `SHIP-01` is reflected in the parameter name and the `Vnd` unit suffix.
- `SHIP-04` is enforced in the negative-total check branch.
- `SHIP-02` is implemented by the `>= FREE_THRESHOLD_VND` comparison.
- `SHIP-03` is handled in the branch returning the standard fee.
- `SHIP-05` is supported by the function relying solely on its parameter and returning a result without reading external state.

Variable names, constants, and program structure make code **understandable and easy to change**, but **correctness** must still be confirmed through checks independent of the code itself.

## 5. Turning Criteria into JUnit 5 Tests

A small test suite can directly verify the agreed-upon scenarios:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeePolicyTest {

    @ParameterizedTest
    @CsvSource({
        "0,       30000",
        "120000,  30000",
        "499999,  30000",
        "500000,  0",
        "500001,  0",
        "2000000, 0"
    })
    void returnsExpectedFeeForValidTotal(long totalVnd, long expectedFeeVnd) {
        assertEquals(expectedFeeVnd, ShippingFeePolicy.calculate(totalVnd));
    }

    @Test
    void rejectsNegativeTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> ShippingFeePolicy.calculate(-1L)
        );
    }
}
~~~

The `expectedFeeVnd` values come from the **confirmed rule table**, rather than being recomputed using the same algorithm as the function under test. If a test duplicates the implementation logic to generate expected results, both the code and the test can fail in the exact same way.

This unit test suite is well suited for **pure fee calculation logic**. When the actual total is derived from a shopping cart, discount codes, or a database, integration tests are needed to ensure the system passes the **post-discount total** in accordance with the contract. A correct fee-calculation function will still produce the wrong business outcome if the caller passes the **pre-discount total**.

## 6. Correctness Criteria Are Not Just Return Values

In real-world applications, behavior can include **state transitions**, **data persistence**, **event emission**, and **communication with other systems**. In those cases, acceptance criteria must specify both what is allowed and what must not happen.

For example, for a payment confirmation feature, suppose the business rules have been confirmed as follows:

| Initial State | Event | Expected State | Expected Side Effect |
| --- | --- | --- | --- |
| `PENDING` | Payment succeeded | `PAID` | Persist one valid payment record |
| `PAID` | Duplicate notification for an already processed payment | `PAID` | Do not record a duplicate payment |
| `CANCELLED` | Payment succeeded notification received | Per agreed exception-handling policy | Do not automatically transition to `PAID` |

In this example, rules for handling funds already captured on a cancelled order still need clarification; the table only illustrates how to describe **state transitions and side effects**, not a complete payment system specification.

With concurrent processing, another scenario to consider is **two notifications arriving nearly simultaneously**. Two sequential unit tests might both pass, while the system still records duplicate transactions due to a missing unique constraint or synchronization mechanism. When correctness depends on shared state, concurrent conditions that can occur must also be tested and guarded against.

## 7. Techniques for Clarifying Specifications

### Equivalence Partitioning and Boundary Value Analysis

Instead of testing every possible integer, divide inputs into **groups expected to be handled identically**: negative numbers, from 0 to 499,999, and 500,000 or more. Then pick representative values and points adjacent to boundaries to catch comparison defects.

### Decision Tables

When rules involve multiple conditions, build a table combining conditions and outcomes. For instance, if delivery types or membership tiers are added, explicitly answer **which rule takes priority** when multiple conditions hold simultaneously. Decision tables help uncover missing combinations or conflicting rules before writing nested `if` branches.

### State-Based Testing

For objects with a lifecycle (orders, applications, approval requests), list the states, events, and **allowed or disallowed transitions**. Tests must verify the final state, persisted data, and critical side effects.

### Invariants and Properties

An **invariant** is a condition that must always hold within a defined scope. For the fee calculation function above:

- Every non-negative input can only return **0 or 30,000** VND.
- As the merchandise total increases, the shipping fee under this policy **must never increase**.
- Given the same valid input, the function always produces the same result.

These properties can be checked using automatically generated values (property-based testing), complementing fixed example cases. However, properties must also originate from business rules; you must never assume guarantees the product has not committed to.

## 8. From Testing to Evidence of Correctness

Three statements must be distinguished:

1. **Tests pass:** the program produces expected results for the cases that were written.
2. **Critical requirements have been tested:** there is a clear link from each rule and risk to appropriate test cases.
3. **The system is ready for acceptance:** behavior, integration, data, and necessary risks have all been verified against agreed criteria.

The first statement **does not automatically imply** the other two. For example, 100% line coverage only indicates that lines were executed during testing; it does not prove that the 500,000 threshold or the post-discount total was checked.

A **traceability matrix** helps surface what is still missing:

| Requirement | Behavior to Prove | Tests |
| --- | --- | --- |
| SHIP-01 | Input represents post-discount total in VND units | Integration test from cart and discount codes |
| SHIP-02 | Totals from 500,000 VND qualify for free shipping | Tests for 500,000, 500,001, 2,000,000 |
| SHIP-03 | Totals under 500,000 VND incur a 30,000 fee | Tests for 0, 120,000, 499,999 |
| SHIP-04 | Negative totals are rejected | Test for -1 and verify exception type |
| SHIP-05 | No unintended state mutations occur | Unit tests and call-boundary inspection |

This is how “the shipping fee feature has been tested” becomes inspectable evidence. In large projects, this matrix can be managed using requirement IDs, test names, execution status, and change history.

## 9. Daily Workflow in Practice

A concise workflow applicable from requirement intake through code review:

**Step 1 — Restate the outcome the user needs.** Describe who performs the action, the initial conditions, and what must change. Separate vague goals like “easy to use” so dedicated measurements can be added.

**Step 2 — List ambiguities and confirm decisions.** Ask about boundaries, units, error cases, exceptions, states, and scope. Record decisions with the authorized business owner.

**Step 3 — Create a rule table and test examples.** Assign IDs to rules, describe inputs, outputs, and side effects; write at least normal cases, boundary cases, and invalid data cases.

**Step 4 — Choose testing levels.** Use unit tests for isolated rules, integration tests for component and data interactions, contract tests for cross-system communication, and end-to-end tests for critical business flows when needed.

**Step 5 — Implement and cross-check against the specification.** Use clear domain naming, validate preconditions, and protect invariants. Do not treat incidental program behavior as acceptance criteria.

**Step 6 — Review gaps and maintain traceability.** When requirements change, update the corresponding rules and tests. When a bug is found, add regression tests to prove the fix and prevent recurrence.

You do not need hundreds of tests for a simple function. Prioritize **business-critical outcomes, error-prone boundaries, and severe failure consequences**.

## 10. Common Pitfalls When Turning Requirements into Code

| Error-Prone Practice | Why It Is Dangerous | How to Improve |
| --- | --- | --- |
| Coding directly from an ambiguous requirement sentence | Everyone infers boundaries differently | Confirm rules and examples before writing code |
| Testing only a single “happy path” | Misses boundary values and invalid data | Use equivalence partitioning, boundary testing, and error cases |
| Computing expected values with the same algorithm under test | Code and test may repeat the same bug | Derive expected values from rule tables or an independent business source |
| Asserting only on return values | Fails to detect duplicate writes or wrong events | Check state, persisted data, and side effects |
| Equating coverage with correctness | Coverage does not evaluate scenario completeness | Trace requirements and test based on risk |
| Failing to update tests when policies change | Old tests may validate outdated behavior | Keep requirements, acceptance criteria, code, and tests synchronized |

## 11. Practice Exercise

Product introduces a new requirement: **“Orders with a promo code have their shipping fee calculated based on the value after subtracting the discount.”** Assume the free-shipping threshold and standard fee remain the same as rules SHIP-02 and SHIP-03 above.

**Question A.** Can this be implemented immediately? What are at least three things you need to clarify?

**Question B.** For an order with a pre-discount total of **520,000 VND** and a **30,000 VND** discount, what is the shipping fee under the known rules?

**Question C.** Write at least three test scenarios, including one that lies **exactly on the 500,000 VND post-discount threshold**.

### Hints

- You need to clarify which fees are included in the pre-discount total, how discounts are calculated (fixed amount or percentage), whether multiple promo codes can be stacked, rounding rules, and what happens when the discount exceeds the merchandise total.
- With the data in Question B, the post-discount total is **490,000 VND**. Assuming this is a valid merchandise total for domestic standard shipping calculation, the shipping fee is **30,000 VND**.
- Suitable test cases include: post-discount total **499,999 VND → 30,000 VND**; **500,000 VND → 0 VND**; **500,001 VND → 0 VND**. Add tests to verify that the order creation layer passes the **post-discount value** to the fee calculation function.

## Key Takeaways

**Correctness begins with a clearly defined expected outcome.** Before checking whether code is right, you must know **which rule it is right according to**, under **what conditions**, and with **what evidence**. Turning requirements into rule tables, acceptance criteria, test scenarios, and traceability links surfaces discrepancies early, makes code easier to understand, and reduces risk during change.
