# Correctness vs. Requirements and Contracts

A piece of code can compile successfully, run fast, and be cleanly formatted, yet still be low-quality code if it returns the wrong result compared to what users and the system expect. Among the source code quality dimensions in **CODE_QUALITY_FUNDAMENTALS**, *correctness* answers the foundational question: **Does the software perform the exact behavior that was requested and committed to?**

Correctness must be evaluated through what can be observed or verified: output results, state changes, returned errors, persisted data, emitted messages, and how the system handles edge cases. A function that produces the right result on a few sample inputs is not enough to conclude that it is correct across the entire data domain allowed by the contract.

## Learning Objectives

After this lesson, you can:

1. Distinguish between **requirements**, **contracts**, and **implementation code** when evaluating correctness.
2. Identify the preconditions, postconditions, invariants, and error behavior of a feature.
3. Translate business statements into testable rules, especially at boundary values.
4. Write and read JUnit tests that express the contract rather than merely repeating the implementation.
5. Recognize situations where code is correct at the function level but not yet correct at the system level, such as under concurrent access.

## 1. What Does Correctness Mean?

An implementation is considered correct **within a defined scope** if its actual behavior satisfies the requirements and contracts that apply to that scope.

You can visualize the relationship as follows:

~~~text
Business / user need
              ↓ clarify
Testable requirements
              ↓ specify
Contract (inputs, outputs, state, errors)
              ↓ implement
Program code
              ↓ verify and validate
Evidence: tests, reviews, system observation
~~~

These layers are closely related but not synonymous:

| Concept | Key question | Example |
| --- | --- | --- |
| **Requirement** | What does the user or system need? | A user can withdraw the entire remaining balance in their wallet. |
| **Contract** | Under what conditions must the component guarantee what? | If the balance is 500,000 VND and 500,000 VND is withdrawn, the new balance must be 0. |
| **Implementation** | How does the code realize the contract? | Validate the withdrawal amount, then compute the subtraction using `long`. |
| **Evidence** | How do we know the code complies with the contract? | Tests for the normal case, full withdrawal, invalid amounts, and overdrawing the balance. |

Requirements may describe business rules or technical constraints. Contracts turn those rules into explicit expectations at the boundary of a function, class, API, or service. **Testing confirms that the code follows the contract; reviewing the contract with an authorized stakeholder helps avoid implementing a specification that was already wrong against the requirements.**

### Correct for Which Inputs?

The conclusion "this function is correct" always requires context. For example, an amount-calculation function that only supports **non-negative integers in Vietnamese dong** does not imply the function must handle floating-point numbers, text strings, or other currencies. Conversely, if the contract accepts a balance of 0, rejecting that value is a bug even if the developer only tested with positive balances.

Therefore, when evaluating correctness, clearly define:

- **Valid input domain:** data types, value ranges, units of measurement, length limits, formats.
- **Expected outcomes and effects:** return values, data changes, event ordering, consistency.
- **Behavior on invalid inputs:** which error is used to reject them, whether state remains unchanged, or other handling rules.
- **Environmental conditions:** stored data, point in time, time zone, API version, transactions, or concurrent access when they affect behavior.

## 2. What Does a Software Contract Contain?

In *Design by Contract* thinking, the three core components are **preconditions**, **postconditions**, and **invariants**. In practical API design, errors and observable side effects also need to be clearly described.

### 2.1. Precondition

This is the condition that must hold when an operation starts so that the component can fulfill its commitment. For example: the current balance is non-negative; the withdrawal amount must be greater than 0 and must not exceed the balance.

Preconditions express responsibility at the call boundary. An API may specify that calls violating preconditions are rejected with a specific exception. You should not assume every API can handle every input automatically: **how it reacts to violating inputs must be specified**.

### 2.2. Postcondition

This is what must hold after the operation completes successfully, assuming preconditions were met. For example: the new balance equals the initial balance minus the withdrawal amount; the result is non-negative.

Postconditions should describe what can be verified, rather than describing the algorithm. "Returns the new balance equal to the subtraction" is a commitment; "uses an if statement and then performs subtraction" is only an implementation detail.

### 2.3. Invariant

This is a property that must be maintained at points where a valid state of an object or system is observed. For example: if a wallet does not allow overdrafts, its balance is always non-negative after every completed transaction.

An invariant differs from a postcondition in that it applies across multiple operations, such as deposits, withdrawals, and refunds. In a database, a constraint like **CHECK (balance >= 0)** can help maintain the invariant at the storage layer.

### 2.4. Error Behavior and Side Effects

A good contract also specifies what happens when a request is rejected: error type, HTTP status code or domain error code, helpful message, and whether anything is persisted or any event is emitted. For instance, if a withdrawal exceeds the balance, the system must reject it and **must not change the balance**.

The concepts above can be summarized as a conditional commitment:

> If preconditions hold at the start, a successful operation must satisfy its postconditions and maintain the relevant invariants; if the operation is rejected, the system must follow its published error behavior.

## 3. From Business Requirements to a Testable Contract

Consider the initial requirement:

> "Users can withdraw money from their wallet as long as they have sufficient balance."

This sentence is not enough to program accurately. Does "sufficient balance" include withdrawing all remaining money? Is withdrawing 0 VND allowed? Is the unit VND or thousands of VND? If the withdrawal exceeds the balance, what error does the API return? What if two requests arrive at the same time?

After clarifying with business decision-makers, we can establish an **illustrative contract** for a withdrawal calculation:

| ID | Clarified rule | How to verify |
| --- | --- | --- |
| R1 | Input balance is a non-negative integer, measured in VND. | Reject negative balances. |
| R2 | Withdrawal amount is a positive integer, measured in VND. | Reject 0 and negative numbers. |
| R3 | Withdrawal amount **does not exceed** the current balance. | Accept when equal to balance; reject when greater. |
| R4 | For valid inputs, return new balance = old balance − withdrawal amount. | Compare the result against the expected value. |
| R5 | Invalid inputs throw `IllegalArgumentException`. | Check the exception type. |
| R6 | The pure calculation does not write data or emit events. | No side effects inside the calculation function. |

This is an **example convention**, not a default rule for every banking or e-wallet application. In a real system, error policies, minimum amounts, fees, limits, overdrafts, and concurrency rules must be finalized according to business needs.

Writing scenarios in *Given / When / Then* format helps all stakeholders read them the same way:

~~~text
Given a wallet has 500,000 VND
When  the user requests to withdraw 500,000 VND
Then  the withdrawal is accepted
And   the new balance equals 0 VND
~~~

The critical phrase is **"does not exceed"**: at the equality boundary, the operation is valid. Without clarifying this point, two developers might choose two different comparison checks.

## 4. Java Example: A Small Bug Breaks the Contract

Look at the following seemingly reasonable implementation:

~~~java
public static long afterWithdrawal(long balanceVnd, long amountVnd) {
    if (balanceVnd < 0 || amountVnd <= 0 || amountVnd >= balanceVnd) {
        throw new IllegalArgumentException("Invalid withdrawal");
    }
    return balanceVnd - amountVnd;
}
~~~

This function returns the right result when withdrawing 200,000 VND from a 500,000 VND balance. However, the condition **amountVnd >= balanceVnd** accidentally rejects withdrawing the exact full balance. That is a correctness bug caused by using **>=** instead of **>**; the code still compiles, and tests that only use typical inputs may still pass.

An implementation that adheres closely to the stated contract:

~~~java
public final class WalletRules {
    private WalletRules() {
        // Utility class: do not instantiate.
    }

    /**
     * Computes the balance after a withdrawal, in VND.
     *
     * @param balanceVnd current balance, must be >= 0
     * @param amountVnd withdrawal amount, must be > 0 and <= balanceVnd
     * @return new balance, equal to balanceVnd - amountVnd
     * @throws IllegalArgumentException if inputs violate the contract
     */
    public static long afterWithdrawal(long balanceVnd, long amountVnd) {
        if (balanceVnd < 0) {
            throw new IllegalArgumentException("Balance must be non-negative");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        if (amountVnd > balanceVnd) {
            throw new IllegalArgumentException("Insufficient balance");
        }
        return balanceVnd - amountVnd;
    }
}
~~~

With the **long** type and input values constrained as above, subtraction cannot overflow: the result lies within the range from 0 to the initial balance. Using an integer type in the **defined smallest currency unit** also avoids the binary floating-point representation errors common when using **double** for monetary calculations. If the business supports fractional currency units or multiple currencies, you must specify the unit, precision, and rounding rules; **BigDecimal** can be used in accordance with that contract.

### Testing the Contract with JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class WalletRulesTest {

    @Test
    void withdrawsPartOfTheBalance() {
        assertEquals(300_000L, WalletRules.afterWithdrawal(500_000L, 200_000L));
    }

    @Test
    void allowsWithdrawingTheEntireBalance() {
        assertEquals(0L, WalletRules.afterWithdrawal(500_000L, 500_000L));
    }

    @Test
    void rejectsAmountsOutsideTheContract() {
        assertThrows(IllegalArgumentException.class,
                () -> WalletRules.afterWithdrawal(500_000L, 0L));
        assertThrows(IllegalArgumentException.class,
                () -> WalletRules.afterWithdrawal(500_000L, -1L));
        assertThrows(IllegalArgumentException.class,
                () -> WalletRules.afterWithdrawal(500_000L, 500_001L));
    }

    @Test
    void rejectsNegativeStartingBalance() {
        assertThrows(IllegalArgumentException.class,
                () -> WalletRules.afterWithdrawal(-1L, 1L));
    }
}
~~~

Each test case reflects an item in the contract, independent of how many **if** statements the function uses internally. If the code structure is later refactored while keeping behavior unchanged, the test suite remains valuable. Conversely, if business requirements change, the **contract and tests** must be updated before or alongside the implementation.

### Additional Cases Worth Testing

| Input (balance, withdrawal) | Expected | Reason |
| --- | --- | --- |
| (500,000, 200,000) | 300,000 | Normal flow. |
| (500,000, 500,000) | 0 | Boundary equal to balance, must accept. |
| (500,000, 500,001) | Exception | Just over the boundary. |
| (500,000, 1) | 499,999 | Smallest positive amount in the chosen unit. |
| (0, 1) | Exception | An empty wallet cannot withdraw a positive amount. |
| (500,000, 0) | Exception | Violates the positive withdrawal amount precondition. |
| (-1, 1) | Exception | Invalid input state. |
| (Long.MAX_VALUE, Long.MAX_VALUE) | 0 | Largest valid case for the data type. |

Beyond concrete examples, you can check **general properties**: for every valid balance **b** and amount **a** satisfying **0 < a <= b**, the result **r** must satisfy **r >= 0** and **r + a = b**. *Property-based testing* can generate many test datasets in this domain; however, it still depends on having accurately identified the properties to guarantee.

## 5. Correct at the Function Level Does Not Guarantee Correct at the System Level

The **afterWithdrawal** function is a pure calculation: it takes two numbers and returns one number. In a real e-wallet service, balances are stored in a database and multiple requests can arrive simultaneously.

Suppose a wallet has 100,000 VND. Two withdrawal requests for 80,000 VND both read the 100,000 balance, both compute 20,000, and both approve the transaction. **Each individual calculation obeys the input contract**, yet the total approved withdrawal amount is 160,000 VND. The system-wide outcome violates the invariant "must not spend beyond the balance."

To satisfy the contract at the system level, balance updates must be designed atomically, for example by using a conditional update statement inside a transaction:

~~~sql
UPDATE wallet
SET balance = balance - :amount
WHERE id = :wallet_id
  AND balance >= :amount;
~~~

The application must first verify that **amount > 0**, check the number of updated rows, handle the case where the wallet does not exist, and follow the system's transaction strategy. This approach is only **part** of the solution: recording history, transferring money to external systems, retries, and deduplication also require their own contracts.

This example shows that "correct" is not just the result of a mathematical expression. **Wherever the contract extends, the scope of proof and testing must extend just as far**: function, class, service, database, or the entire business flow.

## 6. Ways to Detect and Prevent Deviations

Correctness should be cared for from understanding requirements through operations. The techniques below provide different kinds of evidence:

| Activity | What does it detect? | Limitations to remember |
| --- | --- | --- |
| Requirement and acceptance-example review | Ambiguous terms, missing conditions, misunderstood thresholds. | Requires confirmation from the business owner. |
| Design and code review | Wrong logic branches, missing checks, undocumented assumptions. | Reviewers may share the same misunderstanding. |
| Unit testing | Functions/classes violating the contract on selected cases. | Does not cover all states and interactions. |
| Integration / API contract testing | Mismatches between components, data types, error codes, persisted data. | Does not replace full business-flow testing. |
| Property-based and boundary testing | Deviations across many data combinations, invariant rules. | Quality depends on the stated properties. |
| Static analysis, types, DB constraints | Certain latent bugs, type violations, invalid data states. | Cannot automatically determine full business intent. |
| Production observation | Deviations that only appear with real data and interactions. | Detected post-deployment; does not prove absence of bugs. |

An effective habit is building a simple **traceability matrix**: each requirement has at least one verification method. For example, R3 "allow withdrawing the exact balance" maps to test **allowsWithdrawingTheEntireBalance**; R5 "invalid inputs throw an exception" links to input-rejection tests.

**High code coverage does not equal high correctness.** A test suite that executes every branch while asserting the wrong outcome relative to requirements can still reach 100% coverage. Likewise, clean, readable code helps others spot bugs, but does not by itself guarantee correct behavior.

### Test Abnormal Paths Too

In systems with state or external integrations, also ask:

- If data does not exist, what does the system return?
- If an operation fails midway, does it leave a half-finished state?
- If a request is retried, is the result duplicated?
- If two users act concurrently, is the invariant still preserved?
- If time, rounding, time zones, or event ordering affect the result, which rule is the standard?

Testing only the *happy path* routinely misses these exact deviations.

## 7. Distinguishing Correctness from Other Quality Dimensions

| Quality dimension | Central question | Relationship to correctness |
| --- | --- | --- |
| **Correctness** | Does behavior satisfy requirements and contracts? | The focus of this lesson. |
| **Readability, maintainability** | Is the code easy to understand, modify, and check? | Helps preserve correctness during changes, but does not replace it. |
| **Reliability** | Does the system continue meeting expectations over time and under operating conditions? | Closely tied to correctness, but emphasizes operational stability. |
| **Robustness** | How does the system handle abnormal conditions and unexpected errors? | Becomes part of the contract when explicit error behavior is required. |
| **Performance** | Does it meet requirements for latency, resources, and throughput? | When performance limits are mandatory requirements, exceeding them also fails the requirement. |

For example, an invoice-calculation feature that produces the exact monetary total but takes 30 seconds is still **correct in computed value**, yet may **fail the service contract** if the committed maximum response time is 2 seconds. Always state clearly which level of contract is being evaluated.

## 8. Common Thinking Pitfalls

**"The code runs, so it's right."** The compiler mainly checks syntax and types; it does not know whether the business allows withdrawing the entire balance.

**"Having tests is enough."** Tests can encode the same misunderstanding as the code author. Cross-check test expectations against confirmed requirements.

**"If normal cases pass, boundary cases will pass."** Bugs from using **>=** instead of **>** usually only surface right at the boundary.

**"If pure functions are right, the business flow will be right."** Databases, access permissions, atomicity, transactions, retries, and integrated systems can still break the overall outcome.

**"No errors in the logs means no bugs."** A system can silently return wrong results. You need tests and reconciliation metrics tied directly to business invariants.

## 9. Practical Workflow When Developing a Feature

1. **Read and confirm the goal:** who uses it, what the desired outcome is, and which cases are rejected.
2. **Clarify the gaps:** data units, inclusive vs. exclusive thresholds, null/empty values, error states, concurrency, time, and rounding.
3. **Write a testable contract:** preconditions, postconditions, invariants, errors, and side effects.
4. **Select representative and boundary cases:** minimum values, exact thresholds, just past thresholds, invalid data, and multi-component interactions.
5. **Implement according to the contract:** use appropriate data types and invariant-protection mechanisms; avoid leaving business rules only in the author's assumptions.
6. **Verify at the necessary levels:** unit tests, integration tests, reviews, and operational observation; link each verification to a requirement.
7. **When requirements change, update together:** requirements → contract → tests → implementation → related docs/APIs.

### Self-Check

**Question 1.** A function matches its technical specification completely, but the specification says "withdraw an amount smaller than the balance" while the business allows full withdrawal. Is the function correct?

*Suggested answer:* The function is correct against the existing technical specification, but **not yet correct against the business requirement**. The specification/contract must be corrected and aligned first, followed by updating the tests and code.

**Question 2.** A method allows a withdrawal amount equal to the balance, but fails to prevent two concurrent transactions from using the same old balance. Which scope does the bug belong to?

*Suggested answer:* This is a **system-level / concurrent-state correctness** defect. Unit testing the pure calculation alone cannot catch it; integration tests and an appropriate atomic update mechanism are needed.

**Question 3.** Tests for the withdrawal function achieve 100% branch coverage. Can we conclude there are no remaining correctness bugs?

*Suggested answer:* No. Coverage neither proves that assertions reflect the true requirements nor guarantees that all inputs, states, and interactions have been checked.

## Key Takeaways

- **Requirements** define what must be achieved; **contracts** clarify verifiable conditions and commitments; the **implementation** must obey those commitments.
- A useful contract includes **preconditions, postconditions, invariants, error behavior, and side effects** where needed.
- **Boundary cases, invalid inputs, and concurrent interactions** are commonly where significant deviations appear.
- Testing provides evidence, but must stay anchored to actual requirements and be complemented by reviews, integration tests, data constraints, and operational observation.

**Rule of practice:** Before asking "How does this code work?", ask "For which inputs and states must the system do what, and how do we verify that commitment?"
