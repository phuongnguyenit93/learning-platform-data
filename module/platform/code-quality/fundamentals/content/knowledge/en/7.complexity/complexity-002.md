# Branches, Paths, and States to Reason About

A method may be only 20 lines long and still be hard to modify because the reader must track many conditions, many execution paths, and many possible states. Conversely, a longer piece of code that expresses sequential, clear steps can be easier to understand. Therefore, **code complexity cannot be concluded from line count alone**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the attributes that determine whether source code is **reliable, understandable, and modifiable**. Within the **Complexity** chapter, this lesson focuses on three questions: **how many decision branches does the code have, what execution paths exist, and how many states must a maintainer keep in mind when reasoning about behavior?**

## Learning Objectives

After this lesson, you can:

- Distinguish between **branch**, **execution path**, and **state**.
- Explain why the number of condition combinations can grow faster than the number of `if` statements.
- Understand the meaning and limits of **cyclomatic complexity**, **cognitive complexity**, and **branch coverage**.
- Identify invalid states caused by using multiple independent Boolean flags.
- Design tests and reorganize code to reduce how much information the reader must hold in mind while preserving business rules.

## 1. Three Easily Confused Concepts

Consider this Java example:

~~~java
int fee = 30_000;
if (vip) {
    fee -= 10_000;
}
if (hasVoucher) {
    fee -= 5_000;
}
if (express) {
    fee += 20_000;
}
return fee;
~~~

Three `if` statements create three decision points in control flow. However, to understand behavior, we must also consider the true/false combinations of `vip`, `hasVoucher`, and `express`.

| Concept | Meaning | In the example |
| --- | --- | --- |
| **Branch** | Direction of execution at a control decision | An `if` has a true direction and a false direction |
| **Execution path** | Sequence of directions the program takes in a single run | VIP condition true, voucher false, express true |
| **State** | Data and conditions currently able to influence behavior | Three passed-in flags plus the current value of `fee` |

**A branch is a local choice; an execution path is a sequence of choices; state is the information required to decide behavior.** They are related, not the same quantity.

Code with few branches can still handle many states. For example, a method might just call `order.advance(event)`, yet behind it lies the entire set of order states and transitions.

## 2. Why Few Conditional Statements Still Yield Many Combinations

Assume **three independent conditions**, each with two possibilities: true or false. The number of input combinations is:

\[
2^3 = 8.
\]

Here is the table for the **hypothetical** shipping fee rule in the example above: base fee 30,000 VND; VIP customers get 10,000 VND off; a voucher takes off another 5,000 VND; express adds 20,000 VND. Assume all three discounts/options can be combined and there are no other conditions.

| VIP | Voucher | Express | Fee (VND) |
| --- | --- | --- | ---: |
| No | No | No | 30,000 |
| No | No | Yes | 50,000 |
| No | Yes | No | 25,000 |
| No | Yes | Yes | 45,000 |
| Yes | No | No | 20,000 |
| Yes | No | Yes | 40,000 |
| Yes | Yes | No | 15,000 |
| Yes | Yes | Yes | 35,000 |

If business rules allow all eight cases and all three `if` statements execute during a pass through the method, there are **eight combinations of choices** corresponding to eight distinct control paths by true/false outcomes.

With `n` independent Boolean conditions, the maximum number of combinations is:

\[
2^n.
\]

For instance, four conditions have up to 16 combinations, six conditions up to 64, and ten conditions up to 1,024. That is why policies with many optional flags can be hard to verify even when each individual `if` is very simple.

**Do not mechanically treat `2^n` as the actual path count of every method.** This formula only counts independent Boolean value combinations. In a program:

- Two conditions may depend on each other, making some combinations impossible.
- An early `return` or `throw` branch can prevent subsequent conditions from being evaluated.
- Expressions with `&&` or `||` use *short-circuiting*, so some operands are not evaluated on every run.
- Loops can repeat many times; without an iteration bound, the number of paths by iteration count may not be bounded by `2^n`.
- Exceptions, callbacks, and concurrency can introduce additional paths or execution orders to observe.

Therefore, separate **the number of input combinations**, **the number of feasible control paths**, and **the number of distinct business behaviors**. They can differ substantially.

## 3. What Does Cyclomatic Complexity Measure?

**Cyclomatic complexity** is a metric based on the control-flow graph. For a graph with `N` nodes, `E` edges, and `P` connected components under the metric's definition, the common formula is:

\[
M = E - N + 2P.
\]

For a method with one connected control flow and simple binary decisions, we can often estimate:

\[
M \approx 1 + \text{number of binary decision points}.
\]

The fee-calculation snippet has **three independent `if` statements**, with no loops or compound conditions, so its cyclomatic complexity under the basic model is **4**. The number **4 does not mean only four combinations exist**: three conditions can produce eight paths as shown in the table above.

The difference arises because cyclomatic complexity measures structure and the number of **linearly independent paths** in the control-flow graph; it does not count every end-to-end execution combination. Independent paths are a basis for flow analysis, not synonymous with the entire set of business scenarios that need testing.

### An Example with Early Returns

~~~java
boolean canProceed(Request request) {
    if (!request.isAuthenticated()) {
        return false;
    }
    if (!request.hasPermission()) {
        return false;
    }
    if (request.isExpired()) {
        return false;
    }
    return true;
}
~~~

Three `if` statements still create three decisions, and basic cyclomatic complexity remains **4**. However, along the control flow of this snippet, there are only **four primary execution paths**:

1. Not authenticated → return `false` immediately.
2. Authenticated but lacks permission → return `false`.
3. Meets the first two conditions but request is expired → return `false`.
4. Passes all three checks → return `true`.

On the first path, Java never calls `hasPermission()` or `isExpired()`. Thus, although three Boolean properties can have up to eight value combinations as data, execution flow collapses multiple combinations into the same path via **early returns**.

### Limitations When Using the Metric

- Static analysis tools may apply different rules for `switch`, `catch`, ternary operators, compound logical expressions, and modern syntax; you must know the definition used by your tool.
- High cyclomatic complexity is often a signal to review testability, yet **does not prove the code is buggy**.
- A genuinely complex business rule may need many decisions; do not try to lower the score by hiding all logic in hard-to-find helpers.
- A method with a low score can still be hard to understand if names are vague, it contains unexpected side effects, or it depends on hidden state.

Use the metric to **guide where to read and inspect carefully**, not as a universal threshold certifying quality in every situation.

## 4. Cognitive Complexity: What Must the Reader Hold in Mind?

**Cognitive complexity** focuses on how hard control flow is for a human to follow. Nested conditions often force readers to keep multiple assumptions in mind simultaneously; jumping across multiple nesting levels can also break the main line of thought.

Example:

~~~java
boolean canProceed(Request request) {
    if (request.isAuthenticated()) {
        if (request.hasPermission()) {
            if (!request.isExpired()) {
                return true;
            }
        }
    }
    return false;
}
~~~

At the `return true` statement, the reader must remember that all three enclosing conditions have been satisfied. If each block body also contains additional work, reasoning load increases further.

It can be reorganized:

~~~java
boolean canProceed(Request request) {
    if (!request.isAuthenticated()) {
        return false;
    }
    if (!request.hasPermission()) {
        return false;
    }
    if (request.isExpired()) {
        return false;
    }
    return true;
}
~~~

The version using **guard clauses** makes rejection reasons explicit, lowers nesting depth, and lets readers follow the flow step by step. However, to claim the two versions are **behaviorally equivalent**, we must assume the check methods can be safely called in this order and have no side effects that alter results.

Both styles have three binary decisions under basic cyclomatic counting. Hence, **cyclomatic complexity can stay the same while code becomes easier to read**. This is the difference between a flow-structure metric and reasoning difficulty.

A name like `canProceed` may also be too broad. If the business rule is actually about permission to download a document, `canDownloadDocument` clarifies intent even further. Complexity should be evaluated alongside **domain language, nesting depth, coupling, and side effects**.

## 5. State: A Source of Complexity Not Fully Contained in `if` Statements

Suppose a system stores three flags for an order:

~~~java
boolean paid;
boolean packingStarted;
boolean shipped;
~~~

Representationally, three flags can form **eight combinations**. Yet not every combination is valid: `shipped == true` while `paid == false` may contradict the defined order workflow.

When using multiple flags, every method must remember the rules relating them: shipping only after packing, packing only after payment, cancelled orders cannot ship. If each place checks only part of the rules, the system easily develops **business-impossible states**.

One option is to represent the **primary stage** with a named type:

~~~java
enum OrderState {
    NEW,
    PAID,
    PACKING,
    SHIPPED,
    CANCELLED
}
~~~

This model expresses the five defined business states, eliminating invalid flag combinations within the scope of the **primary stage**. However, if the business also involves partial payments, refunds, multi-package shipments, or separate delivery statuses, a single `enum` may fall short. In that case, model clearly related state dimensions rather than cramming everything into a giant list of values.

### State Transition Table

Suppose the system has four events: `PAY`, `START_PACKING`, `SHIP`, and `CANCEL`. Under the following **hypothetical rules**, permitted transitions are:

| Current state | PAY | START_PACKING | SHIP | CANCEL |
| --- | --- | --- | --- | --- |
| **NEW** | PAID | Reject | Reject | CANCELLED |
| **PAID** | Reject | PACKING | Reject | CANCELLED |
| **PACKING** | Reject | Reject | SHIPPED | Reject |
| **SHIPPED** | Reject | Reject | Reject | Reject |
| **CANCELLED** | Reject | Reject | Reject | Reject |

Five states combined with four events yield **20 input pairs**, yet only **5 pairs** permit a state transition. This table forces the design team to answer what happens for every pair: where it transitions, or whether it is rejected.

For example, the table alone does not resolve the question **whether cancelling a paid order must issue a refund**. If it must, refunding is an additional behavior that must be specified and tested. Encoding states with an `enum` does not by itself resolve side effects or cross-system consistency.

### Distinguish Number of States from Number of Transitions

Five states do not mean there are only five behaviors to test. One state can receive multiple events; one event can be valid in one state and rejected in another. Therefore, besides tests for **states**, you must test **transitions**, **invalid events**, and—when side effects exist—**post-transition behavior**.

## 6. Independent State Dimensions Bloat the Reasoning Space

Suppose a payment request also depends on:

- Order state: **5** values.
- Payment method: **3** values.
- Partner connection status: **2** values.
- Whether the customer has priority status: **2** values.

If these dimensions are completely independent, the maximum combination space is:

\[
5 \times 3 \times 2 \times 2 = 60.
\]

In practice, some combinations may be forbidden or irrelevant to the feature under consideration. To determine that, however, we must understand the **constraints between dimensions**.

This is a form of **combinatorial explosion**. It cannot be fixed merely by splitting a 100-line method into five 20-line methods. The rule complexity still exists; good code organization only narrows the scope you have to reason about at one time.

Helpful ways to control it:

1. **Eliminate invalid states in the model** using data types, invariants, and storage-layer constraints when needed.
2. **Separate responsibilities** along relatively independent rules—for instance, deciding action authorization differs from deciding how to communicate with a partner.
3. **Express rules with decision tables or state tables** when condition count makes a long boolean expression hard to follow.
4. **Place critical checks at a consistent boundary**, avoiding each caller re-creating part of the rules.
5. **Test by risk**, prioritizing high-consequence combinations, boundary values, and condition interactions.

The goal is to reduce **what a maintainer must hold in mind at once**, not to delete rules the business genuinely requires.

## 7. Branch Coverage Does Not Mean Covering Every Path

Returning to the three independent `if` statements for shipping fees. To execute both the true branch and false branch of each `if`, the following two cases can suffice to reach **100% branch coverage** for the three decisions in this simple example:

| Case | VIP | Voucher | Express |
| --- | --- | --- | --- |
| A | No | No | No |
| B | Yes | Yes | Yes |

Yet those two cases check only **2 of 8 combinations**. A bug occurring specifically when **VIP and voucher are both enabled without express shipping** will not be caught by these two cases.

Thus we must distinguish:

| Testing goal | Question answered | What cannot yet be concluded |
| --- | --- | --- |
| Statement coverage | Which lines were executed? | Does not prove correct results or sufficient cases |
| Branch coverage | Were the true/false outcomes at decisions traversed? | Does not prove every condition sequence was tried |
| Path coverage | Which control paths were executed? | May be impractical to cover fully when loops exist |
| Decision table testing | Which business rule combinations were examined? | Depends on the completeness of the rule table |
| State transition testing | Were valid/invalid state transitions tried? | Does not automatically cover concurrency, integration, or side effects |

**High coverage is evidence of which code or flows were traversed, not a percentage probability that the program is correct.**

### How Does Pairwise Testing Help?

With three Boolean flags, the following four cases cover all four true/false combinations for **every pair of flags**:

| Case | VIP | Voucher | Express |
| --- | --- | --- | --- |
| 1 | No | No | No |
| 2 | No | Yes | Yes |
| 3 | Yes | No | Yes |
| 4 | Yes | Yes | No |

Pairwise testing is a technique for selecting a case set to reduce combinations needed when many conditions are independent. It can detect bugs caused by interactions between two conditions, yet **does not guarantee catching bugs that appear only when all three are true together**. In the table above, `VIP = true`, `voucher = true`, `express = true` has not been tested.

For a shipping fee rule with only eight combinations, writing all eight cases may be simpler and more worthwhile. With dozens of input dimensions, you must prioritize by rules, risk, boundary values, and suitable case-selection techniques.

## 8. Testing Java from a Decision Table

We encapsulate the fee-calculation example as a pure method for easy verification:

~~~java
public final class ShippingFee {
    private ShippingFee() {
    }

    public static int calculate(
            boolean vip,
            boolean hasVoucher,
            boolean express) {
        int feeVnd = 30_000;

        if (vip) {
            feeVnd -= 10_000;
        }
        if (hasVoucher) {
            feeVnd -= 5_000;
        }
        if (express) {
            feeVnd += 20_000;
        }
        return feeVnd;
    }
}
~~~

JUnit 5 tests can take expected outcomes directly from the rule table:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeTest {
    @ParameterizedTest
    @CsvSource({
        "false, false, false, 30000",
        "false, false, true,  50000",
        "false, true,  false, 25000",
        "false, true,  true,  45000",
        "true,  false, false, 20000",
        "true,  false, true,  40000",
        "true,  true,  false, 15000",
        "true,  true,  true,  35000"
    })
    void feeMatchesDecisionTable(
            boolean vip,
            boolean voucher,
            boolean express,
            int expectedFeeVnd) {
        assertEquals(
            expectedFeeVnd,
            ShippingFee.calculate(vip, voucher, express)
        );
    }
}
~~~

The expected results here come from the **hypothetical business rule**, rather than being generated by copying the algorithm inside `calculate`. As a result, if someone changes the order or writes the formula wrong, the test is able to catch the discrepancy.

If a new policy states that **VIP and voucher cannot be used together**, we must update the contract and the test cases: that combination may need to throw/return an error instead of adding two discounts. Existing paths in the code do not decide which business states are valid.

## 9. How to Reduce Complexity Without Hiding the Problem

Several technical changes help, though each addresses a different form of reasoning burden:

| Symptom | Improvement direction | What to verify |
| --- | --- | --- |
| Many nested `if` statements checking preconditions | Guard clauses, early returns with named reasons | Check order, returned errors, and side effects |
| Boolean flags combining into absurd states | `enum` or constrained state model | Valid states and transitions |
| An expression containing many business conditions | Intent-revealing method name or decision table | Precedence rules and condition combinations |
| Rules duplicated in many places | Move decision to the owning component | Do not alter behavior or bypass controls |
| Large function mixing decisions and I/O operations | Separate pure calculation from external operations | Preserve order and consistency of side effects |
| Structurally similar branches differing by policy | Consider Strategy or controlled config table | Avoid over-abstracting without a real need |

For example, extracting the three fee-calculation `if` statements into three small methods does not reduce the number of business combinations to consider. By contrast, separating the **fee calculation decision** from **reading cart data**, **calling the payment gateway**, and **saving the order** reduces how many factors a reader must track at once and makes the rules easier to test.

### Do Not Chase Metric Reduction at Any Cost

Some changes lower the cyclomatic score of **a single method** without making the rules any simpler:

~~~java
int calculateFee(Options options) {
    return externalPolicyEngine.evaluate(options);
}
~~~

The method is very short, yet readers still have to understand the rules inside `externalPolicyEngine`. If rules are pushed into untested configuration or unclear precedence order, maintainability can worsen.

**Good code decomposition splits along meaningful responsibilities and concepts**, keeping key decisions discoverable and verifiable. Splitting solely to improve a metric while forcing readers to open more files can be counterproductive.

## 10. Practice: Evaluating a Complex Piece of Code

When approaching unfamiliar code, answer in turn:

1. **What behavior is being decided?** Note inputs, outputs, state, and side effects.
2. **How many branch points are there?** Check `if`, `switch`, loops, exception catches, early returns, and logical operators.
3. **Are the conditions independent?** If dependent, record which combinations are impossible or disallowed.
4. **How many states must be remembered at once?** Distinguish persistent business state from intermediate variables recomputed each run.
5. **Which paths carry high risk?** Prioritize money transfers, authorization, data writes, retries, network failures, and concurrency when present.
6. **What does existing test evidence cover?** Check expected outcomes, boundaries, condition combinations, states, and side effects.
7. **Can the code be clarified with naming, decision tables, or state models?** Choose changes that reduce reasoning load while keeping committed behavior intact.

A high branch count is a signal worth checking, but change decisions must rest on **business context, where bugs occur, and verifiability**. The goal is not for every method to hit the same metric score, but for maintainers to reason accurately with reasonable effort.

## 11. Self-Check Exercise

A request approval feature has three Boolean conditions:

- `isAuthenticated`: the sender is logged in.
- `hasPermission`: the sender has approval permission.
- `isExpired`: the request has expired.

Hypothetical business rule: **accept only when logged in, having permission, and the request is not expired**.

~~~java
boolean approve(
        boolean isAuthenticated,
        boolean hasPermission,
        boolean isExpired) {
    if (!isAuthenticated) {
        return false;
    }
    if (!hasPermission) {
        return false;
    }
    if (isExpired) {
        return false;
    }
    return true;
}
~~~

**Question A.** How many Boolean combinations can be passed in? How many primary execution paths exist with the early returns?

**Question B.** Do two tests—“all three conditions favorable” and “all three conditions unfavorable”—guarantee every rejection reason has been tested?

**Question C.** If a `REVOKED` state is added, should you add a separate Boolean flag or model it with a request status? What must you find out before choosing?

### Suggested Answers

**A.** There are up to **8 Boolean value combinations**; with early-return control flow as written, there are **4 primary execution paths**: rejected at any one of the three checks, or accepted after all three.

**B.** No. The “all three unfavorable” test stops at `!isAuthenticated` and never exercises the branches rejecting for **missing permission** or **expiration** when prior conditions hold. At minimum, separate cases are needed to reach each return point.

**C.** You must determine whether `REVOKED` is mutually exclusive with `EXPIRED`, can occur simultaneously, or is an independent aspect; who can revoke, when it takes effect, and which transitions are allowed. If states are mutually exclusive, an `enum` can prevent absurd combinations. If they are genuinely independent dimensions, explicitly model their relationship and validity rules instead of adding flags ad hoc.

## Key Takeaways

**Branches, paths, and states** are three distinct views of complexity. A few branches can create many behavioral combinations; many flags can create invalid states; a low cyclomatic score does not guarantee readable code or thorough testing.

To manage complexity, identify **business rules**, clarify **feasible combinations**, place **decisions in the right responsibilities**, model **valid states**, and select **testing aligned with risk**. Good code lets others reason reliably about behavior without holding too many conditions in mind simultaneously.
