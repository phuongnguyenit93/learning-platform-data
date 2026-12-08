# Readability and Intention-Revealing Code

> **Chapter:** Quality Dimensions  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the attributes that determine whether source code is reliable, understandable, and easy to change.

Source code is not written solely for computers to execute. Throughout a product's lifecycle, developers must read code to fix bugs, add features, assess the impact of changes, and verify correctness. Therefore, **readability** and **intention-revealing code** are two essential attributes of code quality.

A well-written piece of code helps the reader answer both questions:

1. **What is the code doing?** Can you follow the data and control flow without excessive effort?
2. **Why does the code have to do this?** Can you recognize the business rules, applicability conditions, and the purpose of the design decision?

## 1. Distinguishing Readability and Intention-Revealing Code

These two attributes are closely related but not identical:

| Attribute | What the reader needs to understand | Positive signs | Examples of problems |
| --- | --- | --- | --- |
| **Readability** | Structure, processing order, values, and conditions | Consistent naming, small blocks with clear responsibilities, minimal unnecessary nesting | A long expression combining multiple negations, single-letter variable names |
| **Intention-revealing** | Goals and rules behind the operation | Names reflecting domain language, meaningful constants, clear responsibility boundaries | Condition comparing against `500000` without knowing what threshold it represents |

Example:

```java
if (total >= 500000) {
    fee = 0;
}
```

The syntax above is very easy to read, yet you cannot tell whether `total` is the amount before or after discounts, what threshold `500000` represents, or what kind of fee `fee` is. Renaming to express intent:

```java
if (subtotalAfterDiscountVnd >= FREE_SHIPPING_MIN_SUBTOTAL_VND) {
    shippingFeeVnd = 0;
}
```

The reader can now deduce this is a free-shipping condition based on the item subtotal after discount. However, **good names do not replace a business specification**: if the real rule also depends on delivery zone or order status, the code must still express those conditions.

> **Principle:** Readable code helps others *follow how it is done*; intention-revealing code helps them *understand the purpose and limits of how it is done*.

## 2. Why Do These Two Attributes Affect Product Quality?

Suppose a new requirement forces the system to change the free-shipping threshold. Without being able to identify the relevant variables and conditions, a developer could mistakenly alter a value used for another policy. Hard-to-understand code increases investigation time, the number of assumptions that must be verified, and the risk of breaking behavior.

Readability and clear intent typically yield the following benefits:

- **More accurate change assessment:** modifiers can tell which conditions belong to a policy and which protect data validity.
- **More effective reviews:** reviewers can compare code against business requirements rather than guessing intent from syntax.
- **Earlier bug detection:** clear names and structure make missing or contradictory conditions stand out.
- **Easier maintenance:** new developers can reconstruct the processing model mentally without tracing through excessive functions or hidden state.
- **More meaningful tests:** rule names and boundaries suggest the edge cases that need testing.

This is not a guarantee that readable code will always be correct or safe. **Correctness still needs to be confirmed** through requirements, testing, reviews, and observing real behavior.

## 3. Signs That Make Code Hard to Understand

| Sign | Harm to the reader | Direction for improvement |
| --- | --- | --- |
| Ambiguous names like `x`, `data`, `process()` | Unclear what concept the data or operation represents | Name by role and unit, such as `subtotalAfterDiscountVnd` |
| Numbers or strings without context (*magic numbers/strings*) | Unclear if a value is a threshold, status, or integration code | Use named constants or appropriate domain types |
| Deeply nested and multi-negated conditions | Must hold many logic branches in working memory while reading | Simplify expressions, extract meaningful conditions, consider *guard clauses* |
| Function doing many things | Hard to state the function's primary responsibility | Split by responsibility when clear boundaries exist |
| Helper functions with overly generic names | Must jump to many places to understand meaning | Name to state purpose clearly and keep the main flow easy to follow |
| Hidden side effects | Name suggests a query, yet the function mutates state or sends notifications | Name to reflect impact and clarify the interface |
| Comments restating statements or gone stale | Adds noise, or even misleads the reader | Let code show *what* it does; use comments for reasons not derivable from code |
| Multiple names for the same concept | Hard to know whether variables/functions mean the same thing | Standardize domain vocabulary within the same scope |

Do not mechanically apply rules like "the shorter the function, the better," "every condition needs its own function," or "never write comments." The ultimate goal is **reducing the effort needed to understand behavior accurately**.

## 4. Java Example: Expressing a Free-Shipping Policy Clearly

Suppose a system has the following rules:

- Standard shipping fee is **30,000 VND**.
- An order that is **not cancelled**, has a **subtotal after discount of 500,000 VND or more**, and belongs to a **supported delivery zone (zone code 1)** receives free shipping.
- All other orders pay the standard fee.

In this example, all monetary amounts are represented as integers in Vietnamese dong (`long`). This is a hypothetical policy to illustrate how intent is expressed.

### 4.1. Harder-to-Understand Version

```java
public static long fee(long total, int zone, boolean cancelled) {
    long f = 30000;
    if (total >= 500000 && zone == 1 && !cancelled) {
        f = 0;
    }
    return f;
}
```

The snippet works according to the stated rule, yet the reader needs external knowledge to know:

- whether `total` already has discounts subtracted;
- what business meaning `zone == 1` has;
- what kinds of values `500000` and `30000` are;
- which policy the combined condition expresses.

### 4.2. Intention-Revealing Version

```java
public final class ShippingFeePolicy {
    private static final long STANDARD_SHIPPING_FEE_VND = 30_000L;
    private static final long FREE_SHIPPING_MIN_SUBTOTAL_VND = 500_000L;
    private static final int SUPPORTED_DELIVERY_ZONE_CODE = 1;

    private ShippingFeePolicy() {
        // Policy holder class; no instantiation needed.
    }

    public static long calculateShippingFeeVnd(
            long subtotalAfterDiscountVnd,
            int deliveryZoneCode,
            boolean cancelled) {

        boolean isActiveOrder = !cancelled;
        boolean reachesFreeShippingThreshold =
                subtotalAfterDiscountVnd >= FREE_SHIPPING_MIN_SUBTOTAL_VND;
        boolean hasSupportedDeliveryZone =
                deliveryZoneCode == SUPPORTED_DELIVERY_ZONE_CODE;

        boolean eligibleForFreeShipping =
                isActiveOrder
                && reachesFreeShippingThreshold
                && hasSupportedDeliveryZone;

        return eligibleForFreeShipping ? 0L : STANDARD_SHIPPING_FEE_VND;
    }
}
```

**Improvements:**

1. Method name `calculateShippingFeeVnd` states clearly that the result is the shipping fee in VND.
2. Parameter name `subtotalAfterDiscountVnd` locks down the meaning of the input number.
3. Constants distinguish the **fee amount**, **applicability threshold**, and **zone code**, avoiding contextless numbers.
4. Boolean variables express the three independent conditions of the rule.
5. Variable `eligibleForFreeShipping` summarizes the business intent, making the return statement easy to read.

When applying this in a real project, if delivery zone codes have many values or complex rules, consider a domain data type instead of `int`. Data type design should be based on actual needs, avoiding extra classes just to wrap a simple comparison.

### 4.3. Checking Behavior Before and After Refactoring

Refactoring must preserve the defined behavior. For corresponding inputs, the two versions above must produce identical results:

| Subtotal after discount | Zone code | Cancelled? | Expected shipping fee |
| ---: | ---: | :---: | ---: |
| 499,999 VND | 1 | No | 30,000 VND |
| 500,000 VND | 1 | No | 0 VND |
| 600,000 VND | 2 | No | 30,000 VND |
| 600,000 VND | 1 | Yes | 30,000 VND |
| 600,000 VND | 1 | No | 0 VND |

In particular, **500,000 VND** is a critical boundary case: changing `>=` to `>` breaks the policy even though the code still compiles. Clear names help evaluate intent; tests help confirm behavior.

## 5. Clarifying Control Flow with Guard Clauses

Multiple layers of `if` force the reader to hold a chain of conditions in memory to locate the primary operation. For example:

```java
void createInvoice(Order order) {
    if (order != null) {
        if (order.isConfirmed()) {
            if (!order.isCancelled()) {
                invoiceRepository.create(order);
            }
        }
    }
}
```

In a method with only the responsibility above, *guard clauses* can move invalid cases to the top of the method:

```java
void createInvoice(Order order) {
    if (order == null) {
        return;
    }
    if (!order.isConfirmed()) {
        return;
    }
    if (order.isCancelled()) {
        return;
    }

    invoiceRepository.create(order);
}
```

The reader easily sees "only create an invoice for confirmed and non-cancelled orders." The two snippets are equivalent regarding **whether** `invoiceRepository.create(order)` is called. In a real system, you must decide whether invalid inputs should be ignored, return an error result, or throw an exception; that is a business decision, not something derivable from the refactoring technique.

Guard clauses are useful for flattening control flow. However, many `return` statements scattered inside a large function can also make it hard to trace; choose the clearest structure for the specific situation.

## 6. Naming to Reveal Intent

Good names give the reader enough information to understand the role, not necessarily as long as possible.

**Names reflecting the business domain:**

```java
// Ambiguous: which amount is this?
long amount = order.getTotal();

// Clearer if it really is the amount due for payment:
long payableAmountVnd = order.getTotalPayableVnd();
```

Do not rename it to `payableAmountVnd` if the actual value is the total *before* promotions. **Names must match semantics**, not just sound professional.

**Boolean names expressing a proposition:**

```java
boolean valid = user != null && user.isActive();
boolean isActiveUser = user != null && user.isActive();
```

The second name helps the reader understand what `true` means. When possible, avoid double negations like `!isNotApproved`; for complex conditions, choose a name expressing a rule that can be stated as a sentence.

**Keep vocabulary consistent:** if the team calls the post-discount amount "total payable," do not mix `subtotal`, `netTotal`, and `payableAmount` when they actually mean the same concept. Conversely, if the three values differ, distinguish them clearly. Consistency turns names into a map of the business domain.

## 7. When to Comment vs. When to Fix the Code

Comments generally should not repeat what can be seen directly:

```java
// Increment the counter by one.
retryCount++;
```

Comments are useful when recording **reasons** that names and structure cannot adequately express, such as a constraint from an integrated system:

```java
// Hypothetical example: legacy shipping partner defines zone code 1 as the supported zone.
// When changing this code, coordinate with the partner's configuration.
private static final int SUPPORTED_DELIVERY_ZONE_CODE = 1;
```

This is a **hypothetical example context**, not a real requirement for every system. In a real project, only write comments like this when backed by a specification or technical decision. If a method name is misleading or a condition is hard to read, fix the code before adding comments to explain syntax.

## 8. Process for Improving Code Without Breaking Behavior

When encountering hard-to-read code, you can follow this sequence:

1. **Identify current behavior:** inputs, outputs, side effects, boundary cases, and business rules to preserve.
2. **State intent in words:** write one or two sentences explaining the condition used to calculate or decide.
3. **Rename meaningfully:** variables, parameters, functions, and constants; add units to easily confused values.
4. **Reduce cognitive load:** extract conditions carrying distinct meaning, flatten nesting, place the main operation prominently.
5. **Cross-check behavior:** use existing tests or add representative and boundary cases; check especially with `null`, negated conditions, and `>` / `>=` comparisons.
6. **Review from a newcomer's perspective:** can someone understand *what the condition is for* without the author explaining it in person?

Renaming or extracting methods may require updating call sites, especially for public APIs. Before refactoring, determine the impact scope. Purely presentational improvements must not unilaterally alter error handling, side-effect ordering, or calculation rules.

## 9. Trade-offs and Common Misconceptions

- **Fewer lines do not equal easier to understand.** A short but densely packed conditional expression is sometimes harder to read than three clearly named Boolean variables.
- **Many small functions are not automatically better.** Having to open five functions just to understand a simple decision can increase reading effort due to fragmentation.
- **Long names do not guarantee accuracy.** `calculateFinalPriceAfterAllPromotionsIncludingTax()` still misleads if the actual implementation does not calculate tax yet.
- **Comments do not replace tests.** Comments can go stale; testing key scenarios helps verify behavior.
- **Readability depends on the reader and context.** A domain term may be concise and exact for the team yet need explanation at boundaries used by newcomers or other teams.
- **Readability is only one quality dimension.** It must be evaluated alongside correctness, performance, security, testability, and modifiability based on actual requirements.

## 10. Self-Evaluating a Piece of Code

Try answering these questions when reading a function you have never seen before:

| Question | Sign to revisit |
| --- | --- |
| Can you state the function's purpose in one sentence? | Function lacks a clear primary responsibility |
| Can each important name be tied to data or a domain concept? | Generic names, hidden units |
| Do numbers and statuses have clear meaning? | Many "mystery" values inside conditions |
| Are the main path and exception cases easy to spot? | Deep nesting, consecutive negations |
| Can you identify boundary conditions for testing? | Rules hidden in a hard-to-explain expression |
| If one rule changes, do you know which code must change? | Mixed responsibilities or scattered conditions |

### Short Exercise

Given the code snippet:

```java
if (customer != null && customer.getPoints() >= 1000 && !customer.isBlocked()) {
    level = 2;
}
```

Perform three tasks yourself:

1. State in one sentence the condition for a customer to reach `level = 2`. What cannot yet be concluded from the code alone?
2. Propose names for threshold `1000` and value `2` based on *an explicitly stated hypothetical specification*, such as "reaching at least 1,000 points and not being blocked makes the customer a Silver member."
3. Rewrite using named conditions, then test three cases: **999 points**, **1,000 points**, and **1,000 points while blocked**. Avoid changing how `customer == null` is handled during refactoring.

From a single short statement, you can see the difference between **being able to read a comparison** and **revealing the policy that the comparison enforces**.

## Key Takeaways

Readability makes code easy to follow; intention-revealing code helps others understand *why* a processing flow exists. Prioritize accurate names, directly expressed rules, appropriate structure, and tests that guard behavior. The goal of refactoring is for the next person to understand and modify the code accurately with fewer assumptions.
