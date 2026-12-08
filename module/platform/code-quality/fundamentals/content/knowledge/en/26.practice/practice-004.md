# Reducing Complexity in Multi-Branch Processing Logic

## 1. The Goal Is Making Decision Flow Easy to Understand and Verify

Multi-branch processing logic usually starts simply enough: validate inputs, inspect state, apply a policy, and return a result. After several rounds of feature additions, nested conditions creep in, the same rule gets checked in multiple places, and branch order becomes fragile. Maintainers can no longer tell whether a new condition belongs above or below existing ones, or whether a small edit alters outcomes for unrelated cases.

In the `CODE_QUALITY_FUNDAMENTALS` module, learners study **the attributes that determine whether source code is reliable, understandable, and changeable**. Belonging to the **Practice** chapter, this lesson teaches how to **reduce complexity in multi-branch processing logic** by clarifying rules, precedence order, and responsibility boundaries.

The goal is not to delete as many `if` statements as possible or force every method under an arbitrary line count. Code with few branches that relies on hidden state is still hard to follow; code with many branches organized around an explicit decision table can be far easier to verify.

While practicing, answer five questions:

1. Which conditions actually determine the outcome?
2. Do the conditions have a precedence order or are they independent?
3. Which input combinations need to be tested?
4. Can steps or policies be extracted without hiding control flow?
5. What evidence shows the refactor preserves confirmed behavior?

After this lesson, you will be able to spot nested branches and duplicated conditions, convert early-exit cases into guard clauses, use decision tables to clarify precedence, extract predicates or policies, write tests for boundaries and key interactions, and recognize when not to introduce heavier patterns.

## 2. Where Does Branch Complexity Come From?

A branch is a point where execution selects a path based on a condition—such as `if`, `else if`, `switch`, conditional operators, or loop conditions. Having many branches is not automatically bad. Trouble starts when readers struggle to determine:

- Which condition is evaluated first.
- Which branches can hold simultaneously.
- Which branches mutually exclude others.
- Which conditions are duplicated with slightly different phrasing.
- Which value is assigned on each execution path.
- Which cases a change might affect.
- Which paths already have test protection.

### 2.1. Nested Branches Increase Cognitive Load

Illustrative example:

```java
if (orderIsValid) {
    if (paymentIsAuthorized) {
        if (stockIsAvailable) {
            if (customerIsEligible) {
                applyDiscount();
            } else {
                useRegularPrice();
            }
        } else {
            rejectOrder();
        }
    } else {
        waitForPayment();
    }
} else {
    rejectInvalidOrder();
}
```

To understand why `applyDiscount()` runs, the reader must hold every outer condition in working memory. Adding a new state such as "manual review required" at the wrong nesting level can cause it to be skipped or processed twice.

### 2.2. Multiple Conditions Can Create Large Combinations

With \(n\) independent Boolean conditions, there can theoretically be up to \(2^n\) input combinations. Not every combination is valid or needs a dedicated test, yet this exponential growth explains why a large method quickly becomes hard to verify.

For example, six Boolean conditions yield up to 64 combinations. If business rules allow only 12 valid combinations, document those constraints explicitly so readers and tests do not have to guess.

### 2.3. Duplicated Conditions Drift Apart Easily

Two branches may both check "customer is eligible," with one using `>=` and the other using `>`. A policy update touching only one branch introduces inconsistent behavior.

### 2.4. Precedence Is Part of Business Logic

Suppose an order is flagged for fraud risk while also awaiting payment. Should the outcome be "wait for payment" or "send for manual review"? Counting branches cannot answer that. You must confirm precedence with the business owner and express it in code, decision tables, or tests.

## 3. Distinguishing Cyclomatic Complexity From Cognitive Complexity

These two concepts are often used when discussing complexity, yet they measure different aspects.

| Concept | What It Roughly Measures | Key Takeaway |
| --- | --- | --- |
| **Cyclomatic complexity** | Number of linearly independent control-flow paths; commonly estimated as decision points plus one | Suggests how many path tests to consider; does not directly measure understandability |
| **Cognitive complexity** | How hard it is to follow control flow, especially with nesting or flow breaks | Helps identify code that forces readers to juggle heavy context |
| **Line / branch count** | Visible size or syntactic count | Insufficient on its own to judge quality |
| **Test coverage** | Fraction of code/branches executed as defined by the tool | Does not prove assertions are strong or all combinations are verified |

Cyclomatic complexity is commonly defined by the formula:

\[
M = E - N + 2P
\]

where \(E\) is the number of edges, \(N\) is the number of nodes in the control-flow graph, and \(P\) is the number of connected components. For a single simple function, the standard rule of thumb is **one plus the number of decision points**. Different tools may count `catch`, `case`, Boolean expressions, and logical operators under slightly different conventions.

### 3.1. Guard Clauses Usually Reduce Nesting, Not Necessarily Cyclomatic Complexity

Flattening nested conditions into early returns can make the flow much easier to read. Yet if the number of decisions stays unchanged, the method's cyclomatic complexity may stay the same. Never claim you "reduced the number of paths" simply because indentation depth decreased.

### 3.2. Extract Method Simplifies One Method Without Eliminating Total Complexity

Extracting logic into a well-named method helps readers focus on one part of a decision. Still, total conditions in the system do not vanish. Moving 20 branches into another class merely to make a dashboard look nicer leaves the underlying business risk intact.

### 3.3. Do Not Optimize a Single Number in Isolation

A method with low complexity that calls a dozen vaguely named helpers can be harder to read. Conversely, an access-control function with several crisp branches may be completely appropriate. Metrics should pinpoint areas for review, not drive mechanical code splitting.

## 4. Before Refactoring: Define the Contract and Decision Order

Before altering multi-branch code, write down:

- Possible input states.
- Invalid conditions.
- Higher-precedence conditions.
- Possible return values.
- Branches with side effects.
- Exceptions belonging to the contract.
- States that must never occur.
- Confirmed correct behavior versus known bugs.

Never treat the existing implementation as an infallible specification. If legacy code contains a bug, characterization tests can capture current behavior, while a separate decision defines the correct behavior.

### 4.1. State Precedence Explicitly in Prose

This exercise uses an **order-routing decision** with the following hypothetical policy:

1. Non-positive total amount: reject as an invalid order.
2. Blocked by fraud check: reject due to risk.
3. Payment declined: reject order.
4. Payment pending: hold order in waiting state.
5. Payment authorized but fraud review required: route to manual review.
6. Out of stock: create backorder if permitted, otherwise reject.
7. In stock and VIP customer selected expedited shipping: priority shipping.
8. In stock and expedited shipping selected: expedited shipping.
9. All remaining cases: standard shipping.

**The first matching rule determines the outcome.** Therefore, an order that is both fraud-blocked and pending payment is rejected for fraud risk. An order pending payment that is also out of stock stays in wait-for-payment per the confirmed order.

This precedence belongs to this example's business policy, not every ordering system universally. In real projects, confirm precedence with the business owner.

### 4.2. Decision Table Clarifies All Cases

| Priority | Condition | Outcome |
| ---: | --- | --- |
| 1 | Total ≤ 0 | `INVALID_ORDER` |
| 2 | Fraud = `BLOCKED` | `REJECT_FRAUD` |
| 3 | Payment = `DECLINED` | `REJECT_PAYMENT` |
| 4 | Payment = `PENDING` | `WAIT_FOR_PAYMENT` |
| 5 | Fraud = `REVIEW` | `MANUAL_REVIEW` |
| 6 | Inventory = `OUT_OF_STOCK` and backorder allowed | `BACKORDER` |
| 7 | Inventory = `OUT_OF_STOCK` and backorder not allowed | `REJECT_OUT_OF_STOCK` |
| 8 | VIP and expedited | `PRIORITY_SHIPPING` |
| 9 | Expedited | `EXPEDITED_SHIPPING` |
| 10 | None of the above | `STANDARD_SHIPPING` |

This table helps reviewers spot unintended ordering shifts. For example, moving the out-of-stock branch above pending payment changes the outcome for that input combination.

### 4.3. Distinguish Mutually Exclusive Conditions From Combinable Ones

Some states are mutually exclusive by type: payment has only one status at a time. Other conditions combine freely: VIP and expedited can both be true; fraud review and pending payment can also co-occur. Tests must focus on **interactions that alter decisions**, not just single conditions in isolation.

## 5. Reading Nested Logic and Locating Pain Points

Start by listing:

1. Input conditions.
2. Terminal branches.
3. Potentially nested branches.
4. Repeated conditions.
5. Sections with side effects.
6. Rules that deserve names.
7. Untested paths.

A practical technique is writing each branch as a plain sentence. If explaining one outcome requires chaining multiple "if", "unless", and "provided the earlier case wasn't..." clauses, the rule likely needs extraction or a decision table.

### 5.1. Initial Code Example

Below is an illustrative nested version. Full data types are defined in the later implementation section.

```java
Decision decide(OrderFacts facts) {
    if (facts.totalCents() <= 0) {
        return Decision.INVALID_ORDER;
    } else {
        if (facts.fraudStatus() == FraudStatus.BLOCKED) {
            return Decision.REJECT_FRAUD;
        } else {
            if (facts.paymentStatus() == PaymentStatus.DECLINED) {
                return Decision.REJECT_PAYMENT;
            } else {
                if (facts.paymentStatus() == PaymentStatus.PENDING) {
                    return Decision.WAIT_FOR_PAYMENT;
                } else {
                    if (facts.fraudStatus() == FraudStatus.REVIEW) {
                        return Decision.MANUAL_REVIEW;
                    } else {
                        if (facts.inventoryStatus()
                                == InventoryStatus.OUT_OF_STOCK) {
                            if (facts.allowBackorder()) {
                                return Decision.BACKORDER;
                            } else {
                                return Decision.REJECT_OUT_OF_STOCK;
                            }
                        } else {
                            if (facts.customerTier() == CustomerTier.VIP) {
                                if (facts.expedited()) {
                                    return Decision.PRIORITY_SHIPPING;
                                } else {
                                    return Decision.STANDARD_SHIPPING;
                                }
                            } else {
                                if (facts.expedited()) {
                                    return Decision.EXPEDITED_SHIPPING;
                                } else {
                                    return Decision.STANDARD_SHIPPING;
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
```

This snippet can produce the exact results from the decision table, yet its structure forces readers through deep nesting. It also duplicates `STANDARD_SHIPPING` across both customer-tier branches.

Not every `else` is wrong. When two branches are symmetric or share resource scope, `else` clarifies the relationship. In this example, rejections and waits are early exits, so lifting them to the top highlights the normal processing flow.

## 6. Technique One: Use Guard Clauses for Early-Exit Cases

A **guard clause** checks a condition requiring an early exit, usually returning a result or throwing an exception right away. It shines when specific checks rule out the normal processing path.

Example:

```java
if (facts.totalCents() <= 0) {
    return Decision.INVALID_ORDER;
}
if (facts.fraudStatus() == FraudStatus.BLOCKED) {
    return Decision.REJECT_FRAUD;
}
if (facts.paymentStatus() == PaymentStatus.DECLINED) {
    return Decision.REJECT_PAYMENT;
}
```

Readers immediately see which cases stop early. Everything below handles valid orders moving forward.

### 6.1. Preserve Exact Precedence Order

Guard clauses must not be reordered by personal taste or what "looks most important." If the decision table says fraud block takes priority over pending payment, code must preserve that order.

One review technique is matching each guard line against the precedence table and checking co-occurring conditions. If two conditions cannot hold simultaneously by type, skip artificial combination tests.

### 6.2. Avoid Guard Clauses With Hidden Side Effects

A guard clause should read like "if condition is invalid, return result." If it simultaneously writes to the database, emits events, and mutates shared state, readers can miss side effects happening before later branches.

When side effects are needed, name actions clearly and protect transactions. For example, validate inputs before writing; never move validation after a write just to create an early return.

### 6.3. Never Return Early If Required Cleanup Is Skipped

If code holds a lock, open stream, or allocated resource, every exit path must release it properly. In Java, use `try-with-resources`, `finally`, or resource-managing abstractions. Guard clauses are never an excuse to leak resources.

## 7. Technique Two: Extract Meaningful Conditions

A complex condition can be named so readers grasp why a decision happens.

Before:

```java
if (customer.tier() == VIP
        && order.totalCents() >= VIP_THRESHOLD
        && !customer.isSuspended()
        && order.region().supportsPriority()) {
    // ...
}
```

After:

```java
if (qualifiesForPriorityHandling(customer, order)) {
    // ...
}
```

Predicate names should express a true/false proposition. Examples:

- `isPaymentReady(...)`
- `requiresManualReview(...)`
- `canCreateBackorder(...)`
- `qualifiesForPriorityHandling(...)`

### 7.1. Predicates Must Have Stable Meaning

Do not name a check `isValid(...)` if it only verifies inventory. An overly broad name misleads callers into thinking other rules were checked too.

If a predicate reads external data or causes side effects, its name must say so. `hasAvailableStock(...)` sounds like a query; if it also reserves stock, `reserveStockIfAvailable(...)` is far more honest.

### 7.2. Do Not Extract Trivial Conditions Just to Multiply Methods

`if (amount > 0)` rarely needs an `isAmountPositive` method when names and context are already clear. Extracting a predicate pays off when it:

- Represents a named business rule.
- Is reused across multiple places under the same contract.
- Simplifies a long expression that is hard to inspect.
- Creates a valuable independent test point.
- Hides lower-level details from the caller's abstraction level.

### 7.3. Do Not Alter Evaluation Order If Expressions Have Side Effects

Conditions should be pure and side-effect free. If an expression invokes a state-changing method, moving it into a helper can accidentally alter how many times or in what order it runs. Separate queries/state inspection from decisions whenever possible.

## 8. Technique Three: Separate Independent Policies

If one processing block decides multiple distinct policies, split them into small functions or classes:

- Deciding whether payment is ready.
- Deciding whether fraud review is needed.
- Deciding whether a backorder can be created.
- Selecting shipping method.

Split by **reason to change**, not line by line. For a small pure function with a single caller, a private or package method suffices—no Strategy, factory, or registry is needed yet.

### 8.1. When to Use Switch or a Decision Table?

A `switch` on an enum fits when a single state maps cleanly to finite outcomes and cases can be enumerated exhaustively. A decision table fits when outcomes depend on combinations of multiple conditions and precedence requires review.

A decision table can drive test cases, documentation, or configuration. However, if the table is merely an out-of-sync spreadsheet divorced from the implementation, it quickly becomes misleading.

### 8.2. When to Use Polymorphism or Strategy?

Consider Strategy when variants involve **distinct algorithms** that evolve independently or are selected by configuration/domain. Do not introduce polymorphism merely to eliminate a couple of `if`s on an enum. A concise, exhaustive `switch` is often cleaner than several forwarding classes.

### 8.3. When to Use a Rule Engine?

A rule engine makes sense when there are many rules, updated frequently by business teams, needing independent versioning or decision explanations. It carries modeling, debugging, observability, and testing overhead. For a stable 6–8 branch decision, clearly named Java code is usually simpler.

+## 9. Refactoring the Example: From Nested Branches to Guard Clauses

We keep the confirmed precedence table from Section 4. The goal is surfacing early-exit cases at the top of the method and consolidating shipping selection at the end.

### 9.1. Input Data Model

Using enums instead of arbitrary strings restricts values to valid states. A record groups the required facts into one named object.

```java
import java.util.Objects;

public final class OrderRoutingPolicy {
    public enum PaymentStatus {
        AUTHORIZED,
        PENDING,
        DECLINED
    }

    public enum FraudStatus {
        CLEAR,
        REVIEW,
        BLOCKED
    }

    public enum InventoryStatus {
        AVAILABLE,
        OUT_OF_STOCK
    }

    public enum CustomerTier {
        STANDARD,
        VIP
    }

    public enum Decision {
        INVALID_ORDER,
        REJECT_FRAUD,
        REJECT_PAYMENT,
        WAIT_FOR_PAYMENT,
        MANUAL_REVIEW,
        BACKORDER,
        REJECT_OUT_OF_STOCK,
        PRIORITY_SHIPPING,
        EXPEDITED_SHIPPING,
        STANDARD_SHIPPING
    }

    public record OrderFacts(
            long totalCents,
            PaymentStatus paymentStatus,
            FraudStatus fraudStatus,
            InventoryStatus inventoryStatus,
            CustomerTier customerTier,
            boolean allowBackorder,
            boolean expedited) {

        public OrderFacts {
            Objects.requireNonNull(paymentStatus, "paymentStatus");
            Objects.requireNonNull(fraudStatus, "fraudStatus");
            Objects.requireNonNull(inventoryStatus, "inventoryStatus");
            Objects.requireNonNull(customerTier, "customerTier");
        }
    }

    private OrderRoutingPolicy() {}
}
```

In this example, a non-positive total maps to `INVALID_ORDER` to illustrate a business branch. Enums reject `null` because the record enforces non-null checks at construction time. If a project wants `null` to mean "unknown," model that state as an explicit enum value instead of relying on implicit nulls.

### 9.2. Refactored Method

Add the following method to `OrderRoutingPolicy`:

```java
public static Decision decide(OrderFacts facts) {
    Objects.requireNonNull(facts, "facts");

    if (facts.totalCents() <= 0) {
        return Decision.INVALID_ORDER;
    }
    if (facts.fraudStatus() == FraudStatus.BLOCKED) {
        return Decision.REJECT_FRAUD;
    }
    if (facts.paymentStatus() == PaymentStatus.DECLINED) {
        return Decision.REJECT_PAYMENT;
    }
    if (facts.paymentStatus() == PaymentStatus.PENDING) {
        return Decision.WAIT_FOR_PAYMENT;
    }
    if (facts.fraudStatus() == FraudStatus.REVIEW) {
        return Decision.MANUAL_REVIEW;
    }
    if (facts.inventoryStatus() == InventoryStatus.OUT_OF_STOCK) {
        return facts.allowBackorder()
                ? Decision.BACKORDER
                : Decision.REJECT_OUT_OF_STOCK;
    }
    if (facts.customerTier() == CustomerTier.VIP && facts.expedited()) {
        return Decision.PRIORITY_SHIPPING;
    }
    if (facts.expedited()) {
        return Decision.EXPEDITED_SHIPPING;
    }
    return Decision.STANDARD_SHIPPING;
}
```

This method highlights three clear groups:

1. **Early exits:** invalid data, fraud risk, unfinished payment, or manual review.
2. **Inventory handling:** backorder logic runs only after higher-priority checks are ruled out.
3. **Shipping selection:** VIP expedited, regular expedited, or standard.

### 9.3. What Changed and What Stayed the Same?

| Aspect | Before | After |
| --- | --- | --- |
| Precedence order | Buried in nested layers | Expressed by guard-clause order |
| Terminal cases | Deep inside branches | At the top of the method |
| Out-of-stock rule | Nested backorder condition | Single branch with explicit result |
| VIP shipping | Nested tier then expedited | Combined domain-clear predicate |
| Standard outcome | Duplicated across two branches | Single default at the end |
| Total conditions | Corresponding decision points | Business decision points remain |

This refactor primarily reduces **nesting depth and tracking effort**. It does not eliminate rules, and you should not claim cyclomatic complexity dropped simply because the method is flatter.

### 9.4. Do Not Let the Default Branch Mask Unmodeled States

`STANDARD_SHIPPING` is only the fallback when every preceding condition has been excluded. If `PAYMENT_UNKNOWN` or `INVENTORY_CHECKING` is added later, explicitly decide its placement and outcome. Never let new states fall silently into standard shipping.

## 10. JUnit 5: Testing Outcomes, Boundaries, and Precedence

One test per enum value is not enough. You must test interactions where precedence changes the decision.

Place tests in `OrderRoutingPolicyTest.java`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OrderRoutingPolicyTest {
    private OrderRoutingPolicy.OrderFacts facts(
            long totalCents,
            OrderRoutingPolicy.PaymentStatus payment,
            OrderRoutingPolicy.FraudStatus fraud,
            OrderRoutingPolicy.InventoryStatus inventory,
            OrderRoutingPolicy.CustomerTier tier,
            boolean allowBackorder,
            boolean expedited) {
        return new OrderRoutingPolicy.OrderFacts(
                totalCents, payment, fraud, inventory,
                tier, allowBackorder, expedited);
    }

    @Test
    void rejectsNonPositiveTotal() {
        var order = facts(
                0,
                OrderRoutingPolicy.PaymentStatus.AUTHORIZED,
                OrderRoutingPolicy.FraudStatus.CLEAR,
                OrderRoutingPolicy.InventoryStatus.AVAILABLE,
                OrderRoutingPolicy.CustomerTier.STANDARD,
                false,
                false);

        assertEquals(OrderRoutingPolicy.Decision.INVALID_ORDER,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void fraudBlockTakesPriorityOverPendingPayment() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.PENDING,
                OrderRoutingPolicy.FraudStatus.BLOCKED,
                OrderRoutingPolicy.InventoryStatus.OUT_OF_STOCK,
                OrderRoutingPolicy.CustomerTier.VIP,
                true,
                true);

        assertEquals(OrderRoutingPolicy.Decision.REJECT_FRAUD,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void rejectsDeclinedPayment() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.DECLINED,
                OrderRoutingPolicy.FraudStatus.CLEAR,
                OrderRoutingPolicy.InventoryStatus.AVAILABLE,
                OrderRoutingPolicy.CustomerTier.STANDARD,
                false,
                false);

        assertEquals(OrderRoutingPolicy.Decision.REJECT_PAYMENT,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void waitsForPaymentBeforeConsideringStock() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.PENDING,
                OrderRoutingPolicy.FraudStatus.CLEAR,
                OrderRoutingPolicy.InventoryStatus.OUT_OF_STOCK,
                OrderRoutingPolicy.CustomerTier.STANDARD,
                true,
                false);

        assertEquals(OrderRoutingPolicy.Decision.WAIT_FOR_PAYMENT,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void sendsReviewCasesToManualReviewAfterPaymentIsAuthorized() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.AUTHORIZED,
                OrderRoutingPolicy.FraudStatus.REVIEW,
                OrderRoutingPolicy.InventoryStatus.AVAILABLE,
                OrderRoutingPolicy.CustomerTier.STANDARD,
                false,
                false);

        assertEquals(OrderRoutingPolicy.Decision.MANUAL_REVIEW,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void createsBackorderWhenAllowed() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.AUTHORIZED,
                OrderRoutingPolicy.FraudStatus.CLEAR,
                OrderRoutingPolicy.InventoryStatus.OUT_OF_STOCK,
                OrderRoutingPolicy.CustomerTier.STANDARD,
                true,
                false);

        assertEquals(OrderRoutingPolicy.Decision.BACKORDER,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void rejectsOutOfStockWhenBackorderIsDisabled() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.AUTHORIZED,
                OrderRoutingPolicy.FraudStatus.CLEAR,
                OrderRoutingPolicy.InventoryStatus.OUT_OF_STOCK,
                OrderRoutingPolicy.CustomerTier.STANDARD,
                false,
                false);

        assertEquals(OrderRoutingPolicy.Decision.REJECT_OUT_OF_STOCK,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void vipWithExpeditedShippingGetsPriorityShipping() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.AUTHORIZED,
                OrderRoutingPolicy.FraudStatus.CLEAR,
                OrderRoutingPolicy.InventoryStatus.AVAILABLE,
                OrderRoutingPolicy.CustomerTier.VIP,
                false,
                true);

        assertEquals(OrderRoutingPolicy.Decision.PRIORITY_SHIPPING,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void standardCustomerCanStillChooseExpeditedShipping() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.AUTHORIZED,
                OrderRoutingPolicy.FraudStatus.CLEAR,
                OrderRoutingPolicy.InventoryStatus.AVAILABLE,
                OrderRoutingPolicy.CustomerTier.STANDARD,
                false,
                true);

        assertEquals(OrderRoutingPolicy.Decision.EXPEDITED_SHIPPING,
                OrderRoutingPolicy.decide(order));
    }

    @Test
    void defaultsToStandardShipping() {
        var order = facts(
                10_000,
                OrderRoutingPolicy.PaymentStatus.AUTHORIZED,
                OrderRoutingPolicy.FraudStatus.CLEAR,
                OrderRoutingPolicy.InventoryStatus.AVAILABLE,
                OrderRoutingPolicy.CustomerTier.STANDARD,
                false,
                false);

        assertEquals(OrderRoutingPolicy.Decision.STANDARD_SHIPPING,
                OrderRoutingPolicy.decide(order));
    }
}
```

This illustrative suite covers main outcomes, invalid values, out-of-stock branches, and key precedence combinations. Tests use fixed expected values from the decision table rather than invoking the implementation itself as an oracle.

### 10.1. Why Are Interaction Tests Necessary?

Testing `fraudStatus = BLOCKED` alone and `paymentStatus = PENDING` alone does not tell us what happens when both hold together. `fraudBlockTakesPriorityOverPendingPayment` protects that precedence policy. `waitsForPaymentBeforeConsideringStock` protects another precedence boundary.

You do not need to test every arbitrary combination. Choose combinations that can change the decision or carry high consequences if ordering breaks.

### 10.2. Testing Null at the Right Boundary

The `OrderFacts` record checks for null enums at construction. To verify that contract, add a test:

```java
@Test
void rejectsNullPaymentStatusAtConstruction() {
    assertThrows(NullPointerException.class,
            () -> new OrderRoutingPolicy.OrderFacts(
                    10_000,
                    null,
                    OrderRoutingPolicy.FraudStatus.CLEAR,
                    OrderRoutingPolicy.InventoryStatus.AVAILABLE,
                    OrderRoutingPolicy.CustomerTier.STANDARD,
                    false,
                    false));
}
```

This verifies the data-construction contract. It does not replace HTTP/message-boundary validation; the ingress layer must still translate invalid inputs into appropriate responses.

## 11. Risk-Based Testing Instead of Exhaustive Combinations

With many conditions, combinations grow fast. A balanced testing strategy combines:

- **Branch coverage:** every important branch executes at least once.
- **Boundary tests:** values just below, at, and just above thresholds.
- **Decision/condition coverage:** each decision and component condition evaluates true and false where appropriate.
- **Pairwise testing:** testing pairs of values when many factors interact, especially with large configurations.
- **Priority tests:** cases where multiple conditions match simultaneously to verify precedence.
- **Property-based tests:** verifying general properties across generated inputs.
- **Integration tests:** confirming data and states passed from real adapters.

### 11.1. Branch Coverage Does Not Prove All Combinations Are Right

One test may hit the fraud-block branch and another the payment-pending branch without testing both together. Whenever precedence between them matters, add a dedicated combined test.

### 11.2. Pairwise Is Not Enough for Every Risk

Pairwise testing ensures every pair of values appears across some combinations, keeping test counts manageable for many parameters. Yet bugs can trigger only when three or more conditions hold simultaneously. For payment rules, authorization, or high-impact data, add known high-risk combinations and critical invariants.

### 11.3. Property-Based Tests for General Invariants

For example, if every order with `totalCents <= 0` must return `INVALID_ORDER` regardless of other states, that is a property testable across many combinations. However, data generators must respect the input model and valid ranges; null fields rejected at the record constructor cannot be treated as valid inputs to `decide`.

## 12. When to Use Decision Tables, Switch, Strategy, or a Rule Engine

No single construct fits every multi-branch method.

| Construct | Use When | Watch Out For |
| --- | --- | --- |
| Guard clauses | Clear early-exit cases and precedence order | Early returns skipping cleanup or altering side effects |
| Extract predicate | Long condition with clear business meaning | Vague helper names or extracting trivial expressions |
| Extract policy | Rules with independent reasons to change | Over-fragmenting so readers jump across many places |
| Switch on enum | Single state branching over finite values | Nesting switches across multiple dimensions |
| Decision table | Combinations and precedence need review | Table drifting out of sync with code/tests |
| Strategy / polymorphism | Variants have distinct algorithms evolving independently | Creating many classes just to avoid a few branches |
| Rule engine | Many dynamic rules needing separate versioning/ownership | High debugging, explanation, and operational overhead |

### 12.1. Example Switch for One State Dimension

A `switch` on an enum works well when one state maps cleanly to finite outcomes and all cases can be listed exhaustively. Java 17 example:

```java
import java.util.Optional;

Optional<Decision> paymentDecision(PaymentStatus status) {
    return switch (status) {
        case DECLINED -> Optional.of(Decision.REJECT_PAYMENT);
        case PENDING -> Optional.of(Decision.WAIT_FOR_PAYMENT);
        case AUTHORIZED -> Optional.empty();
    };
}
```

This snippet illustrates an exhaustive switch expression. In a real system, `AUTHORIZED` does not necessarily mean standard shipping; it merely means payment status does not force an early decision. To represent "no decision yet," use an explicit result type such as `Optional<Decision>` or an internal classification enum. Never use `null` as an implicit, cryptic state.

### 12.2. When to Split Into Multiple Steps

If one method validates input, queries the database, decides policy, and writes results, splitting steps along responsibility boundaries helps. Still, preserve ordering and transactions. Never move a write outside a transaction merely to shorten a method.

### 12.3. A Rule Engine Is an Architectural Choice, Not a Cure-All for Ifs

A rule engine can fit when business rules change independently, require external configuration/versioning, auditing, and decision explanations. For a small, stable set of conditions versioned with the codebase, plain Java is usually easier to test and operate.

## 13. Common Mistakes When Reducing Complexity

| Mistake | Why It Hurts | Better Approach |
| --- | --- | --- |
| Removing `else` without recording precedence | Can alter outcomes when multiple conditions match | Build a decision table and test precedence |
| Reordering guard clauses by intuition | Lower-priority checks may shadow critical ones | Confirm order with business owner |
| Combining checks into one giant Boolean expression | Hides individual condition rationale and interactions | Name predicates after rules |
| Extracting every `if` into its own method | Increases indirection, harder to trace | Extract only meaningful conditions |
| Nesting `switch` across every dimension | Preserves combinatorial nesting | Split rules by responsibility or use a table |
| Adding Strategy for a single variant | Adds unnecessary classes and wiring | Use clean enums/switches where appropriate |
| Moving branches into unvalidated config | Policy bugs hard to review and version | Version, validate, and test configuration |
| Using `default` for unknown states | New states may silently follow happy path | Model `UNKNOWN`/`PENDING` explicitly |
| Testing only isolated branches | Misses interactions and precedence | Test meaningful combinations |
| Chasing cyclomatic complexity scores | May just push complexity into helpers | Evaluate readability and overall risk |
| Putting side effects in predicates | Call counts and order can shift | Keep predicates pure; separate actions |
| Returning early while holding resources | Skips required cleanup or commits | Use `try-with-resources`/`finally`/transactions |
| Mixing refactoring with business changes | Hard to tell if test failures mean regression or new rules | Separate behavioral and structural changes |
| Computing test expecteds via the tested function | Tests always agree with the implementation | Use independent oracles from the contract |

### 13.1. Avoid Double-Negated Boolean Expressions

Conditions like `if (!(!eligible || suspended))` are harder to read than direct phrasing. If a condition carries business meaning, name a predicate or rewrite it positively when logically equivalent.

### 13.2. Do Not Turn a Method Into an Unstructured List of Returns

Guard clauses clarify early exits, yet 25 scattered returns without logical grouping are still hard to follow. In those cases, consider a decision table, extracted policies, or returning a status-describing result type.

## 14. Step-by-Step Practice Process

A workflow applicable to existing code:

1. **Pick a specific method:** identify inputs, outputs, and callers.
2. **Write the contract in prose:** list states, boundaries, and precedence.
3. **Create a decision table:** one row per outcome or precedence rule.
4. **Add baseline tests:** capture behavior to keep and isolate known bugs.
5. **Identify early exits:** validation, rejections, waits, or review routing.
6. **Convert to guard clauses:** preserve confirmed order.
7. **Name predicates:** extract only meaningful conditions.
8. **Extract policies when reasons to change are independent:** avoid unnecessary abstractions.
9. **Write interaction tests:** verify co-occurring conditions and precedence branches.
10. **Compare before and after:** outputs, exceptions, side effects, and mental jumps.
11. **Review the diff:** confirm no unintended contract changes.
12. **Re-measure if needed:** use complexity metrics as secondary signals alongside review time and regression rates.

```mermaid
flowchart TD
    A[Select multi-branch code] --> B[Write contract and precedence]
    B --> C[Build decision table]
    C --> D[Add outcome and interaction tests]
    D --> E[Convert early exits to guard clauses]
    E --> F[Extract meaningful predicates or policies]
    F --> G[Run tests and review side effects]
    G --> H{Behavior preserved and flow clearer?}
    H -->|No| I[Inspect order, tests, and boundaries]
    I --> E
    H -->|Yes| J[Finish change and document remaining limits]
```

### 14.1. Split Changes for Easier Review

When changing structure, fixing a bug, and updating policy at the same time, separate commits or pull requests where feasible. A clean, verifiable sequence is:

- Add tests describing the right contract.
- Fix any bug.
- Refactor structure while preserving confirmed behavior.
- Add new policy rules in a separate business change.

### 14.2. Do Not Run Every Test Type for Every Refactor

A pure function may only need unit tests and compilation. A branch touching database transactions needs integration tests. An access-control change needs security and caller tests. Choose test layers by risk rather than bloating pipelines with unrelated checks.

## 15. Review Checklist

When reviewing a complexity-reduction change, ask:

1. Is the specific goal reducing nesting, duplication, mental load, or bug risk?
2. Have the contract and precedence order been confirmed?
3. Can multiple conditions be true at the same time?
4. Do guard clauses preserve the right order and outcomes?
5. Do new predicate names accurately state the rule?
6. Are there side effects inside conditions or helpers?
7. Do all exit paths preserve cleanup and transactions?
8. Are `UNKNOWN`/`NULL` states modeled explicitly?
9. Does the decision table match both implementation and tests?
10. Do tests use independent expected values and check boundaries?
11. Do critical interactions have precedence tests?
12. Do any tests unnecessarily lock down private helpers/implementation details?
13. Were Strategy, factories, or rule engines introduced prematurely?
14. Are cyclomatic/cognitive metrics interpreted with their limits in mind?
15. Are bug fixes or business changes mixed into the refactor?
16. Are callers, APIs, and existing data affected?
17. After the change, can readers follow the main flow faster?

## 16. Practice Exercises

### Exercise 1 — Converting Nested Branches Into Guard Clauses

A request handler checks: invalid input, locked account, declined payment, pending payment, insufficient stock, and expedited shipping. Write the precedence table, then flatten the nested code into guard clauses. Write at least two tests proving precedence order.

### Exercise 2 — Catching Duplicated Conditions

Two branches both check VIP status and order total, yet one uses `>= 50000` and the other uses `> 50000`. Confirm the right rule, create below/at/above boundary tests, and extract a clearly named predicate.

### Exercise 3 — Choosing Between Switch and Strategy

A system has three shipping-fee calculations, each with distinct algorithms and data, selected by customer contract type. Decide between `switch` and Strategy. Explain your reasoning, how to test each variant, and how to add a new type without circular dependencies.

### Exercise 4 — Multiple Combined Conditions

An access-control decision depends on role, account status, tenant, and resource type. Build a decision table, distinguish exclusive from combinable states, pick key interaction tests, and explain why branch coverage alone is insufficient.

### Exercise 5 — Default Branch Masking a New State

An enum adds `PAYMENT_UNKNOWN`, yet the code defaults all unknown states to `APPROVED`. Identify the risk, change the result type or default branch, and write tests ensuring unknown states are not treated as approved.

### Exercise 6 — Guard Clause Skipping Cleanup

A method opens a file, acquires a lock, and has several early returns when validation fails. Identify exit paths that leak resources, rewrite using `try-with-resources`/`finally`, and design tests confirming cleanup.

### Exercise 7 — Dashboard Complexity Drops While Readability Worsens

A team extracts 15 helpers, each holding a single condition, lowering the main method's complexity score while forcing reviewers across multiple files. Evaluate the real benefit, inline meaningless helpers, and propose review criteria beyond a single metric.

### Exercise 8 — Changing Precedence Order

Legacy code processes fraud block before pending payment. A PR moves pending payment ahead to "avoid false rejections." Determine whether this is a refactor or a business change, write a test for both states occurring together, and identify who must approve the decision.

### Exercise 9 — Extracting a Predicate With Side Effects

A condition calls `reserveStock()` and inspects the result in a Boolean expression. A maintainer extracts `hasStock()` and accidentally invokes it twice. Analyze the change in side-effect count, redesign into explicit query/command separation, and write tests confirming stock is reserved only once.

### Exercise 10 — Optimizing Tests Across Many Combinations

A method has 5 enums and 3 Booleans, producing a huge number of combinations. Identify invalid combinations, use pairwise testing for ordinary interactions, add dedicated tests for high-risk cases, and explain the limits of test-reduction strategies.

For each exercise, present: **contract → conditions & order → refactored structure → required tests → remaining risks**.

## 17. Key Takeaways

- **Reducing complexity means making decision flow easier to understand and verify**, not deleting every branch or hitting a metric target.
- **Precedence is part of business logic.** Before moving branches, write down which condition wins when multiple match.
- **Guard clauses reduce nesting**, though not necessarily cyclomatic complexity or independent path count.
- **Extract predicates when conditions carry meaning.** Names must reflect the proposition and never hide side effects.
- **Split policies by reason to change.** Avoid Strategy, factories, or rule engines when a clear switch or pure function suffices.
- **Decision tables expose the full rule set.** Keep them synchronized with code and tests so they never become stale documentation.
- **Test both boundaries and interactions.** Branch coverage does not prove precedence combinations; pairwise does not catch every multi-factor bug.
- **Protect cleanup, transactions, and side effects.** Early returns must never alter write ordering or skip resource release.
- **Separate refactoring from bug fixes and business changes.** Evidence must show which changes preserve behavior and which intentionally alter results.
- **Judge by readability and modifiability.** Metrics assist reviews; the ultimate test is whether the next developer can predict and verify behavior effortlessly.

Multi-branch logic becomes easy to change when **rules are named, ordering is confirmed, key cases have tests, and code structure makes paths obvious**. Developers can then add a new condition without navigating a nested maze or guessing which branch wins.
