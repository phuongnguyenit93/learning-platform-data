# Limiting Nesting Depth and Distance Between Related Information

In the **Readability** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine two factors that frequently make source code hard to understand even when syntax is valid: **deeply nested control structures** and **information needed to understand a behavior being placed far apart**.

The overarching goal of the module is to understand the properties that make source code **reliable, easy to understand, and easy to change**. A readable method helps maintainers quickly tell what happens, which conditions determine the outcome, and where to make edits. When readers must remember conditions from several layers of `if`, or jump repeatedly across files to piece together a simple rule, comprehension cost and risk of oversight rise.

This lesson focuses on **structuring control flow and arranging information for local reasoning**. “Shallow nesting” and “placing related information close together” are useful improvement directions, not formal targets to chase at all costs. What matters is that **business intent is clearly visible and behavior stays correct**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why nesting depth and distance between related information increase cognitive load.
2. Recognize hard-to-follow nesting patterns in `if`, loops, `try/catch`, and state handling.
3. Use **guard clauses**, `continue`, conditional expressions, and named methods to flatten control flow when appropriate.
4. Place variable declarations, rules, constants, and contract checks close enough to where they are used.
5. Distinguish placing information **semantically close together** from cramming everything into one function or file.
6. Preserve behavior during refactoring, especially check ordering, exceptions, side effects, and resource cleanup.
7. Evaluate readability changes based on whether others can explain, test, and modify the code.

## 2. Two Sources of Low Readability

### 2.1. What Is Nesting Depth?

*Nesting depth* indicates how many nested control blocks surround a piece of code. Common constructs that increase nesting include `if/else`, `for`, `while`, `switch`, and `try/catch`.

~~~java
if (customer != null) {                 // level 1
    if (customer.active()) {            // level 2
        if (subtotalCents >= 100_000) { // level 3
            applyDiscount();            // main action
        }
    }
}
~~~

By the time readers reach `applyDiscount()`, they have to remember three conditions simultaneously. If extra processing or multiple `else` branches sit between those checks, tracing behavior becomes harder.

Depth is not the only problem. A single long `if` with multiple negations, expressions with side effects, or interacting branches can still be hard to read even at one level of nesting.

### 2.2. What Is Distance Between Related Information?

*Information distance* is the amount of effort required to connect parts of code that together describe a single behavior. Distance can take several forms:

- **Line distance:** variable declarations, checks, and usage sites sit far apart inside a method.
- **Structural distance:** rules are split across multiple methods, classes, or modules that readers have to trace.
- **Conceptual distance:** names and abstractions do not signal that two parts share a responsibility, forcing readers to guess.
- **Distance between requirement and implementation:** an important rule lacks a name, lacks intent-describing tests, or is buried in infrastructure code.

For example, to understand a free-shipping threshold, a maintainer has to find a constant at the bottom of one file, a condition in a controller, and an exception in another service. Each piece may be short, yet **the full behavior cannot be understood in one reasonable place**.

**Principle:** information that is **frequently read, modified, and verified together** should share a clear organizational boundary; widely used information should have one authoritative definition rather than being copied across places.

## 3. Why Deep Nesting Increases Cognitive Load

Reading a program is not just reading lines sequentially. Readers simulate conditions, hold state in working memory, and ask: *“Under what circumstances does this line execute?”*

Deeply nested code forces readers to:

1. **Hold active conditions in mind.** Are we in the branch for valid customer, unpaid order, and amount meeting the threshold?
2. **Track alternative branches.** When a condition is false, which `else` runs? Does an inner `return` exit the method or only break a loop?
3. **Track mutated state.** Which variables were updated before reaching this branch?
4. **Remember the block's purpose.** The main action may be pushed far down from the top of the method.

If two people have to re-read a block several times just to explain when a line executes, that is a signal to evaluate readability.

### 3.1. Do Not Apply a Rigid Numeric Threshold to Every Case

A rule of thumb like “never nest more than two levels” can be a helpful review prompt, yet it is **not a law of quality**. A loop containing one clear `if` can be easier to read than a chain of five methods extracted solely to reduce indentation.

Consider these together:

| Question when reading code | Favorable sign | Sign to review |
| --- | --- | --- |
| Is the main action easy to find? | One glance reveals conditions and outcome. | Action is buried at the bottom of many branches. |
| Are conditions easy to interpret? | Names express intent; exclusions are clear. | Many negations, repeated checks, hard-to-distinguish branches. |
| Is state easy to track? | Few mutated variables; short lifetimes. | One variable updated across distant branches. |
| Are exit paths clear? | `return`, `continue`, exceptions in purposeful spots. | Hard to tell when the method or loop terminates. |
| How many other places must be opened? | Method names and contracts convey meaning sufficiently. | Must jump across many files just to understand one condition. |

Control-flow complexity metrics can help spot areas worth reviewing closely, though they do not replace reviewing behavior and business context.

## 4. Technique 1: Guard Clauses Bring Exclusions Forward

A *guard clause* is a check at the start of a scope that **exits early** when conditions to proceed are not met. As a result, the “main path” does not have to sit inside multiple layers of `if`.

Suppose a discount rule requires: the customer must exist, be active, have loyalty level at least 2, and have a cart subtotal of at least 100,000 minor currency units. A negative subtotal is treated as invalid input.

In both versions below, assume customer data is represented by:

~~~java
record Customer(boolean active, int loyaltyLevel) {}
~~~

### 4.1. Before: Nested Validity Conditions

~~~java
static boolean eligibleForDiscount(Customer customer, int subtotalCents) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Subtotal must be non-negative");
    }

    if (customer != null) {
        if (customer.active()) {
            if (customer.loyaltyLevel() >= 2) {
                if (subtotalCents >= 100_000) {
                    return true;
                }
            }
        }
    }
    return false;
}
~~~

This code is not necessarily wrong. Yet to understand why it returns `true`, readers must combine four conditions at varying depths.

### 4.2. After: Filter Out Ineligible Cases First

~~~java
static boolean eligibleForDiscount(Customer customer, int subtotalCents) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Subtotal must be non-negative");
    }
    if (customer == null || !customer.active()) {
        return false;
    }
    if (customer.loyaltyLevel() < 2) {
        return false;
    }
    return subtotalCents >= 100_000;
}
~~~

The second version reveals a readable sequence:

~~~text
Invalid data?        → throw error
Invalid customer?    → not eligible
Loyalty too low?     → not eligible
Remaining cases      → check order threshold
~~~

Here, guard clauses flatten the code **without changing its meaning**, because all checks are pure, have no side effects, and all rejected cases return the same `false` result.

**Note on ordering:** checking `customer == null` before accessing `customer.active()` is required. Java's `||` operator short-circuits, so the second operand is not evaluated when `customer == null`. Likewise, the negative-subtotal check stays at the top so it still throws even when the customer is missing.

### 4.3. When Do Guard Clauses Work Best?

Guard clauses usually work well when:

- There is one main success path and several simple exclusion conditions.
- Multiple failure branches end with `return`, `throw`, or a clear outcome.
- Conditions are independent and can be expressed concisely.
- Early exit does not skip mandatory work like releasing resources, committing records, or finalizing processing.

Do not turn a method into dozens of hard-to-find `return` statements, or automatically move checks upward when **evaluation order is itself part of the business requirement**.

## 5. Technique 2: Use `continue` to Reduce Nesting Inside Loops

When a loop processes a collection of elements where many items are irrelevant, checking and skipping early keeps the main action prominent.

Suppose `Invoice` has a paid status, a refunded status, and an amount in minor units. The input may contain `null` elements that should be skipped by convention; valid invoices have non-negative amounts.

### 5.1. Before: Action Buried at the Bottom of Branches

~~~java
static long settledTotalCents(List<Invoice> invoices) {
    long total = 0;
    for (Invoice invoice : invoices) {
        if (invoice != null) {
            if (invoice.paid()) {
                if (!invoice.refunded()) {
                    total = Math.addExact(total, invoice.amountCents());
                }
            }
        }
    }
    return total;
}
~~~

### 5.2. After: Skip Ineligible Items Early

~~~java
static long settledTotalCents(List<Invoice> invoices) {
    long total = 0;
    for (Invoice invoice : invoices) {
        if (invoice == null || !invoice.paid() || invoice.refunded()) {
            continue;
        }
        total = Math.addExact(total, invoice.amountCents());
    }
    return total;
}
~~~

Both snippets assume the necessary declarations and imports exist:

~~~java
import java.util.List;

record Invoice(boolean paid, boolean refunded, long amountCents) {}
~~~

These are **two alternative versions of the same method**; declarations are shown separately only to focus on control-flow structure. Using `Math.addExact` preserves the same rule: if the sum overflows `long`, Java throws `ArithmeticException` instead of wrapping silently.

The second version makes the key step easy to spot: “for each eligible invoice, add its amount.” `continue` skips the **current iteration** and moves to the next item; unlike `return`, it does not exit the entire method.

**Trade-off:** when a loop has steps that must run for every element (such as recording statistics or releasing per-item resources), `continue` can accidentally skip those steps. Therefore, you must clearly know which actions are mandatory even when an invoice is ineligible.

## 6. Technique 3: Name the Rule Instead of Making Readers Decode Expressions

Sometimes nesting is merely a symptom. The real problem is conditions that are too long and unclear in purpose.

~~~java
if (user != null
        && user.enabled()
        && user.roles().contains("APPROVER")
        && document.status() == Status.PENDING
        && !document.locked()) {
    approve(document);
}
~~~

The condition shows *how it is evaluated*, yet readers still have to infer the overall intent. If the approval policy is used in multiple places, a meaningful name helps:

~~~java
if (canApprove(user, document)) {
    approve(document);
}
~~~

The name `canApprove` lets readers grasp the intent at the call site; its implementation should live in the component responsible for approval policy, close enough to find when needed. The method's contract must specify whether `null` is allowed and how locked documents behave.

However, **not every condition needs to be extracted**. For a short, non-reused, already clear expression, creating another method can force readers to jump farther away. A good extraction should deliver at least one concrete benefit: naming intent, centralizing a rule consistently, reducing test cost, or enabling independent change.

### 6.1. Rewrite Negated Conditions into Clearer Phrasing

Compare:

~~~java
if (!(!order.paid() || order.cancelled())) {
    prepareShipment(order);
}
~~~

with:

~~~java
if (order.paid() && !order.cancelled()) {
    prepareShipment(order);
}
~~~

Both conditions are equivalent in Boolean logic, yet the second removes a layer of negation to decode. If this condition is an important rule used in multiple places, `order.isReadyForShipment()` may express intent even better, provided the name matches the defined behavior accurately.

In Java, never transform logical expressions mechanically when operands have **side effects**, can throw exceptions, or depend on evaluation order. `&&` and `||` evaluate left to right with short-circuiting; reordering operands can change behavior.

### 6.2. Do Not Push Complexity Elsewhere and Call It “Simple”

A chain like `validate() → check() → compute() → handle() → execute()` with vague names can force readers to open five methods just to understand one small rule. Reducing indentation in the top method adds no value if the **distance required to understand behavior** shoots up.

Method names should state observable purpose or outcome—such as `isWithinCreditLimit`, `calculateShippingFee`, or `rejectExpiredCoupon`—rather than `doStep2` or `processData`.

## 7. Reducing Distance Between Related Information Within a Method

### 7.1. Declare Variables Near Usage and Limit Their Lifetimes

Consider calculating an additional fee:

~~~java
int additionalFeeCents = 0;
// ... many unrelated steps ...
if (rushDelivery) {
    additionalFeeCents = 20_000;
}
// ... many other steps ...
return baseFeeCents + additionalFeeCents;
~~~

Readers must remember a variable declared long before and check whether it gets mutated anywhere in between.

If the rule is simple enough, move the calculation near where the result is used:

~~~java
int additionalFeeCents = rushDelivery ? 20_000 : 0;
return Math.addExact(baseFeeCents, additionalFeeCents);
~~~

This example illustrates shortening variable scope and focusing the calculation; `Math.addExact` also makes overflow behavior explicit for `int`. When refactoring real code, verify current requirements and overflow behavior before replacing `+` with `Math.addExact`, because adding an exception may alter the contract.

Reducing distance typically means:

- Declaring variables only once enough data is available to assign them a single time.
- Preferring local variables that are rarely reassigned when mutation is unnecessary.
- Placing precondition checks near the start of using the data they protect.
- Not letting a state variable “travel through” many unrelated branches.

### 7.2. Place Rules and Constants at the Appropriate Ownership Boundary

Example:

~~~java
final class ShippingPolicy {
    private static final int FREE_SHIPPING_FROM_CENTS = 500_000;
    private static final int STANDARD_FEE_CENTS = 30_000;

    static int feeFor(int subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
        return subtotalCents >= FREE_SHIPPING_FROM_CENTS
                ? 0
                : STANDARD_FEE_CENTS;
    }
}
~~~

Both constants are defined close to the rule that uses them and include units in their names. Readers can see the fee structure without chasing scattered “magic numbers”. This works well when the policy belongs to a single component.

If multiple services must share values, copying constants into each service is not truly “placing them close”: it creates multiple sources of truth. In that case, a shared contract or policy-management mechanism is needed. **Semantic closeness and a single owner** matter more than keeping every declaration adjacent by line number.

### 7.3. Group Information That Must Change Together at One Boundary

Suppose a policy has two parameters that always change together for a campaign:

~~~java
record ShippingSettings(int freeFromCents, int flatFeeCents) {
    ShippingSettings {
        if (freeFromCents < 0 || flatFeeCents < 0) {
            throw new IllegalArgumentException("Fees must be non-negative");
        }
    }
}
~~~

Grouping them into a named data type clarifies the cohesion of the two values. It helps maintainers find the change boundary and validation site. However, if parameters are completely independent or a class accumulates dozens of unrelated fields, bundling them all into one type reduces cohesion.

## 8. Semantically Close, Not Crammed Into One Block

A 200-line method may keep all information in a single file, yet readers still have to hunt for rules across many locations. At the opposite extreme, splitting every expression into a tiny helper forces readers to bounce around constantly.

The goal is **local reasoning**: being able to understand a processing step from its immediate context and a small number of clear contracts.

An order-processing flow often involves distinct responsibilities:

~~~mermaid
flowchart TD
    A["Receive order request"] --> B["Validate input data"]
    B --> C["Apply pricing and discount rules"]
    C --> D["Persist transaction"]
    D --> E["Publish confirmation event"]
~~~

You do not have to cram all five steps into one method or split them into five independent modules. You can keep a short **orchestration** method describing the sequence, while complex rules with clear responsibilities live in dedicated components.

Conceptual example:

~~~java
OrderResult placeOrder(PlaceOrderCommand command) {
    ValidatedOrder order = validate(command);
    PricedOrder priced = pricing.calculate(order);
    OrderResult result = orderRepository.save(priced);
    eventPublisher.publishOrderPlaced(result);
    return result;
}
~~~

This snippet only illustrates orchestration readability. Data types and dependencies are hypothetical; it does not cover transactions, guaranteed event delivery, or error handling when persistence succeeds and event publishing fails.

Readers see the main sequence right in one place; to adjust pricing rules, they go to the `pricing` component. If pricing details themselves are scattered into many poorly named helpers, readability remains poor.

### 8.1. Practical Guidelines for Organizing Information

| Information to keep cohesive | Usually appropriate location | Reason |
| --- | --- | --- |
| Intermediate value of a calculation | Local variable near usage | Shrinks the span over which state must be tracked. |
| Guard condition for an operation | Immediately before the operation or at start of valid flow | Makes preconditions easy to spot. |
| Constant specific to one rule | Same component owning the rule | Cuts searching and avoids “magic values”. |
| Steps describing one workflow | One clear orchestration method | Easy to see order and objective. |
| Independent, sufficiently complex business logic | Method/class named after domain concept | Easy to test, modify, and review. |
| Cross-component contract | Data type/API/contract doc with clear owner | Prevents differing interpretations. |
| Rationale for an unusual decision | Short comment, requirement test, or easy-to-find decision doc | Reduces reliance on author memory. |

## 9. Trade-offs to Avoid When Flattening Code

### 9.1. Early Return Can Skip Mandatory Cleanup

Unsafe example:

~~~java
Resource resource = openResource();
if (!isValid(request)) {
    return; // Resource is not closed!
}
use(resource);
resource.close();
~~~

A better approach is ensuring the resource is always closed using `try-with-resources` when the resource implements `AutoCloseable`:

~~~java
try (Resource resource = openResource()) {
    if (!isValid(request)) {
        return;
    }
    use(resource);
} // Closes resource upon leaving block, including return or thrown exception
~~~

Here `Resource`, `openResource`, and `use` are illustrative components. In Java, this syntax is valid when `Resource` implements `AutoCloseable`.

Do not skip compensation steps, mandatory audit logging, or state cleanup just to reduce indentation. With database transactions, commit/rollback and atomicity must also be considered. Guard clauses work better when placed **before** side effects occur; still, that order must be verified against actual behavior.

### 9.2. Reordering Conditions Can Change Behavior

~~~java
if (account != null && account.active()) {
    // ...
}
~~~

Never arbitrarily rewrite this as:

~~~java
if (account.active() && account != null) {
    // May throw NullPointerException when account == null
}
~~~

Even when neither condition involves `null`, swapping calls with side effects can produce different results. When refactoring nested `if` statements into a compound expression, check **short-circuiting, call ordering, exceptions, and side effects**.

### 9.3. Excessive Method Extraction Increases Context Switching

Example:

~~~java
int calculateTotal(Cart cart) {
    return stepOne(cart);
}

int stepOne(Cart cart) {
    return stepTwo(cart);
}

int stepTwo(Cart cart) {
    return cart.subtotalCents();
}
~~~

Three methods add no domain meaning; readers are forced through multiple hops just to retrieve a single value. Unless there is a concrete benefit in contract clarity, dependency isolation, or reuse, direct code is usually easier to read.

### 9.4. “Compact” Expressions Are Not Always Readable

~~~java
int fee = vip ? subtotal > limit ? 0 : 10_000
              : subtotal > limit ? 15_000 : 30_000;
~~~

The syntax is short, yet matching condition groups is hard. With multiple business branches, clear `if/else`, an appropriate `switch`, or a decision table is often easier to read.

In Java, the ternary operator (`? :`) suits **short, obvious choices**; nesting multiple ternaries purely to save lines rarely pays off.

### 9.5. “Single Exit Point” Is Not a Hard Law Either

Some teams prefer one `return` at the end of a method for easier tracking. That can make sense in workflows requiring a common finalization block. However, collecting every outcome into a `result` variable and building deep nested branches solely to have one `return` can make code harder to understand.

Choose whichever structure makes **exit points and cleanup responsibilities easiest to verify**, instead of treating `return` count as an absolute rule.

## 10. Preserving Behavior During Refactoring

A change that flattens code only improves quality when it **does not accidentally alter results or side effects**. Before editing, tabulate important cases.

For the discount example in section 4:

| Input | Behavior to preserve |
| --- | --- |
| `subtotalCents < 0`, regardless of customer | Throw `IllegalArgumentException`. |
| `customer == null` and valid amount | Return `false`. |
| Inactive customer | Return `false`. |
| Active customer with loyalty level under 2 | Return `false`. |
| Level 2 customer, cart 99,999 | Return `false`. |
| Level 2 customer, cart 100,000 | Return `true`. |
| Higher level customer, cart above threshold | Return `true`. |

Illustrative JUnit 5 tests for two boundaries and the data contract:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void acceptsAtExactThreshold() {
        Customer customer = new Customer(true, 2);
        assertTrue(DiscountPolicy.eligibleForDiscount(customer, 100_000));
    }

    @Test
    void rejectsBelowThreshold() {
        Customer customer = new Customer(true, 2);
        assertFalse(DiscountPolicy.eligibleForDiscount(customer, 99_999));
    }

    @Test
    void rejectsMissingCustomer() {
        assertFalse(DiscountPolicy.eligibleForDiscount(null, 100_000));
    }

    @Test
    void validatesAmountBeforeCustomer() {
        assertThrows(IllegalArgumentException.class,
                () -> DiscountPolicy.eligibleForDiscount(null, -1));
    }
}
~~~

These tests assume the method from section 4 is a `static` method on `DiscountPolicy` and the `Customer` record is accessible in the package scope. When integrating into a real project, place declarations in appropriate Java files, configure JUnit Jupiter, and align class/method names.

**How to verify refactoring equivalence:**

1. Read both versions and list any paths that produce different results or exceptions.
2. Check evaluation order of conditions and calls with side effects.
3. Run tests for common cases and **boundary values**.
4. Check changes in variable scope, resources, transactions, and concurrency if applicable.
5. Ask a reviewer to briefly explain the “success path” and “rejection paths” in the new version.

These tests provide evidence protecting selected cases; they do not replace reviewing behavior across all other paths.

## 11. Real-World Scenario: Approving a Refund Request

A refund-processing method currently has six nested `if` levels:

- Request exists.
- User is logged in.
- User is authorized.
- Order is paid.
- Order has never been refunded.
- Refund amount does not exceed paid amount.

At the bottom of the conditions, the method calls the payment gateway, writes to the database, and sends a notification.

### 11.1. Readability Problems

Maintainers must hold six conditions in mind to see when the transaction actually executes. Errors for `null`, unauthorized access, invalid status, and excessive amount may all be handled at the end of the method, obscuring error precedence.

If authorization lives in a controller, status checks live in a service, and amount comparison sits in a vaguely named utility, understanding the full behavior requires multiple file switches. Updating a rule risks missing one check site.

### 11.2. Direction for Improvement

Responsibilities can be divided along **real business boundaries**:

1. Define input and authorization contracts; invalid cases terminate explicitly.
2. Gather rules determining whether a refund request is eligible into one intent-expressing place.
3. Keep the orchestration flow short so the sequence is clear: **check → execute refund → save state → send notification**.
4. Use appropriate mechanisms to protect consistency when the payment gateway or database fails; do not assume external calls roll back inside the same transaction.
5. Place tests next to contracts: missing permission, already refunded, exact limit, exceeding paid amount, gateway failure, and duplicate requests.

Do not flatten the flow by reversing the order of “check authorization” and “execute refund”, nor call the refund first and return an error afterward. A method that looks tidy yet reorders side effects causes severe consequences.

### 11.3. Useful Review Questions

Reviewers can ask:

- “Can I look in one place and understand all conditions before money is refunded?”
- “Does a rejected case exit cleanly before producing side effects?”
- “If I need to change the refund limit rule, which places must I update?”
- “Do method names describe intent well enough, or must I open many files to learn what they do?”
- “Which tests show that flattening did not change outcomes or action ordering?”

These questions are far more practical than simply counting opening braces or lines of code.

## 12. Checklist for Writing and Reviewing Code

- [ ] Readers can locate the main action without holding too many nested conditions in mind.
- [ ] Invalid cases are handled clearly, preferring guard clauses when behavior does not change.
- [ ] Inside loops, `continue` or `break` is used within proper scope and does not skip mandatory actions.
- [ ] Complex conditions have names explaining **intent**, rather than merely hiding expressions behind vague helpers.
- [ ] Local variables are declared close enough to usage; unnecessary mutations are avoided.
- [ ] Rules, constants, and input checks live near the boundaries responsible for them.
- [ ] Information that tends to change together is grouped sensibly, not duplicated across sources.
- [ ] I can read the main flow without jumping across too many files with unclear names.
- [ ] I am not splitting or merging functions solely to hit depth, length, or `return`-count metrics.
- [ ] Refactoring preserves evaluation order, exceptions, side effects, and resource cleanup.
- [ ] Test cases protect boundary values and key rules before and after changes.
- [ ] Another maintainer can quickly explain the conditions, outcomes, and edit locations.

## 13. Summary

**Limiting nesting depth** keeps readers from holding excessive state and conditions in working memory. **Reducing distance between related information** lets them understand a behavior in the right place without tracing scattered logic fragments.

In **CODE_QUALITY_FUNDAMENTALS**, these are two concrete practices to make code **easier to understand**, and thereby **easier to test, modify, and trust**. Favor a clear main path, intent-expressing names, variables and rules at the right boundaries, and protect behavior with tests. Nesting levels and line counts are only signals to inspect; the deciding criterion is **the cost of understanding and changing code in its real context**.
