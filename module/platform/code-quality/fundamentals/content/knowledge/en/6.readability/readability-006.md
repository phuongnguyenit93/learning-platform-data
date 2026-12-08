# Clarifying Boolean Conditions and Control Branches

Code may run correctly today yet remain hard to maintain if readers must decode a long boolean expression or trace through multiple layers of **if/else** to understand why a branch was chosen. When business requirements change, unclear phrasing increases the risk of editing the wrong condition, missing edge cases, and introducing regressions.

In the **CODE_QUALITY_FUNDAMENTALS** module, readability is a key factor determining whether source code is reliable, easy to understand, and easy to change. This lesson focuses on expressing **condition semantics**, organizing **processing branches**, and verifying that cleaner phrasing preserves exact required behavior.

## 1. Reading a Boolean Condition Is Reading a Decision

A boolean expression returns **true** or **false**, yet its meaning in a program usually goes beyond a logic value:

- Is the input valid?
- Does the user have permission to perform the operation?
- Is the transaction allowed to transition state?
- Should the service execute the next action?

Example:

~~~java
if (a && b && !c) {
    process();
}
~~~

To understand this snippet, readers must track down **a**, **b**, and **c**. If they have obscure names or are computed far away, verifying the code takes considerable effort.

A more domain-aligned version:

~~~java
if (isAccountActive && hasValidSubscription && !isSuspended) {
    process();
}
~~~

The second expression shows the conditions that must be met. Even so, clear names do not replace verifying that they are actually computed accurately and updated at the right time.

**A readable condition must answer:** “When is this branch executed, and why?”

## 2. Signs That Make Conditions Hard to Understand

| Sign | Example or symptom | Risk |
| --- | --- | --- |
| **Ambiguous variable names** | ok, flag, check, a, b | Readers must trace backward many steps to learn the meaning. |
| **Stacked negations** | !isNotEligible | Easy to misread the inverted outcome. |
| **Long expressions** | Many && and &#124;&#124; operators mixed together | Hard to see the rule and operator precedence. |
| **Deeply nested branches** | if inside if, each branch containing further if/else | Hard to follow all paths and exit points. |
| **Repeated conditions** | Same permission check duplicated across branches | When policy changes, copies can drift out of sync. |
| **Side effects inside conditions** | Checking while writing data or calling the network | Hard to predict execution order and outcomes. |
| **Boolean lacking states** | true/false when “unknown” also exists | May force an unknown state into the wrong decision. |

How to improve depends on the root issue: renaming, grouping expressions, extracting a domain intent, using **guard clauses**, splitting methods, or using a more suitable data type.

Do not turn every simple comparison into its own method. The goal is to clarify decisions, not inflate line or class counts.

## 3. Name Booleans Positively as Clear Propositions

Effective boolean names usually read like propositions:

~~~java
boolean isExpired;
boolean hasPermission;
boolean canRetry;
boolean requiresApproval;
boolean wasDelivered;
~~~

When used in conditions, readers can picture the behavior:

~~~java
if (hasPermission && !isExpired) {
    grantAccess();
}
~~~

Helpful conventions:

- Use names reflecting **domain meaning**, e.g. **hasPermission** instead of **flag1**.
- Choose **positive** phrasing when possible: **isActive** is easier to read than **isNotInactive**.
- Keep meaning consistent: **canCancel** should only be true when cancellation conditions are truly met, not merely when the user opens the cancel screen.
- Distinguish **state** from **action**: **isPaid** (already paid) differs from **shouldCharge** (needs to be charged).
- Avoid misleading names: **isValid** is too broad if it actually only checks code format.

**There is no rule requiring every boolean to start with is/has/can.** What matters is that the name is clear and consistent in context.

### When Negation Changes Interpretation

Compare:

~~~java
if (!isNotEligible) {
    approve();
}
~~~

and:

~~~java
if (isEligible) {
    approve();
}
~~~

Logically, the two expressions are equivalent **if** isEligible is defined strictly as the negation of isNotEligible. However, do not arbitrarily rename if the real model includes an “unevaluated” or “unknown” state. In that case, two true/false values may not capture the full domain semantics.

## 4. Running Example: Order Cancellation Conditions

Suppose an order cancellation policy has these rules:

1. The requester and the order must exist; the requester has a valid identifier.
2. The requester must be **active** and **the order owner**.
3. The order must be in **DRAFT** or **CONFIRMED** status.
4. The order has not yet been dispatched for shipping.
5. If the order is paid, a refund path must be available. If unpaid, no refund path is needed.

A densely packed version may still return the right result:

~~~java
boolean canCancel(User u, Order o) {
    return u != null && o != null
            && u.id() != null && !u.id().isBlank()
            && u.active() && u.id().equals(o.ownerId())
            && (o.status() == Status.DRAFT
                || o.status() == Status.CONFIRMED)
            && !o.dispatched()
            && (!o.paid() || o.refundAvailable());
}
~~~

Readers have to hold many concepts in mind: inputs, authorization, status, shipping, and refunds. It is also easy to mis-edit the final condition or forget parentheses when adding a rule.

### Version Clarifying the Flow with Guard Clauses

~~~java
public final class OrderCancellationPolicy {
    public enum Status { DRAFT, CONFIRMED, SHIPPED, CANCELLED }

    public record User(String id, boolean active) {}

    public record Order(
            String ownerId,
            Status status,
            boolean dispatched,
            boolean paid,
            boolean refundAvailable) {}

    private OrderCancellationPolicy() {}

    public static boolean canCancel(User user, Order order) {
        if (user == null || order == null) {
            return false;
        }

        if (user.id() == null || user.id().isBlank()) {
            return false;
        }

        if (!user.active() || !user.id().equals(order.ownerId())) {
            return false;
        }

        if (!isCancelableStatus(order.status()) || order.dispatched()) {
            return false;
        }

        return !order.paid() || order.refundAvailable();
    }

    private static boolean isCancelableStatus(Status status) {
        return status == Status.DRAFT || status == Status.CONFIRMED;
    }
}
~~~

Each step corresponds to a category of rejection reasons:

1. **Missing data** → cannot evaluate.
2. **Invalid identity** → cannot identify the requester.
3. **Fails ownership and active status** → cannot cancel.
4. **Order or shipping status disallows** → cannot cancel.
5. **Refund condition** → final decision.

In this example, returning false on missing data is part of the **contract of the eligibility check function**. In a real API, missing input might need a distinct validation response; authorization checks must rely on server-verified identity. Returning true also only confirms **eligibility at the moment of check**. The system must still validate and update order state safely when executing cancellation, especially under concurrent modifications.

### Decision Tables Help Read and Verify Policy

| User | Status | Dispatched | Paid | Refund available | Can cancel? |
| --- | --- | :---: | :---: | :---: | :---: |
| Active order owner | DRAFT | No | No | No | **Yes** |
| Active order owner | CONFIRMED | No | Yes | Yes | **Yes** |
| Active order owner | CONFIRMED | No | Yes | No | **No** |
| Active order owner | CONFIRMED | Yes | No | No | **No** |
| Active order owner | SHIPPED | No | No | No | **No** |
| Another user or inactive account | DRAFT | No | No | No | **No** |
| Missing user or missing order | Any | Any | Any | Any | **No** |

Decision tables clarify cases that look deceptively similar. For example, **unpaid** and **paid with a refund path available** can both be cancelled, but for different reasons.

## 5. Understanding AND, OR, NOT, and Parentheses Correctly

In Java, common boolean operators are:

| Operator | Meaning | Example |
| --- | --- | --- |
| **!** | Negation | !isExpired |
| **&&** | Short-circuit AND: true when both sides are true | isActive && hasPermission |
| **&#124;&#124;** | Short-circuit OR: true when at least one side is true | isAdmin &#124;&#124; isOwner |
| **==**, **!=** | Equality/inequality; for object references, compares object identity | status == Status.DRAFT |

When combining **&&** and **&#124;&#124;**, **&& has higher precedence than &#124;&#124;**. The two expressions below have different meanings:

~~~java
// Allows admins or active order owners.
boolean allowedA = isAdmin || (isOwner && isActive);

// Allows only active users who are (admins or order owners).
boolean allowedB = (isAdmin || isOwner) && isActive;
~~~

If **isAdmin = true**, **isActive = false**, and **isOwner = false**, then **allowedA = true** while **allowedB = false**. Thus, adding or removing parentheses can change access permissions.

**Principle:** Add parentheses to express business policy explicitly, even when you know Java's precedence rules. Do not rely on reviewers memorizing every precedence rule to understand a critical decision.

### De Morgan's Two Laws

When simplifying negations, two rules apply:

~~~java
!(isAdmin || isOwner) == (!isAdmin && !isOwner)
!(isActive && hasPermission) == (!isActive || !hasPermission)
~~~

These are boolean identities for reasoning. In executable code, distinguish the **== comparison operator** from meaning “logically equivalent”. Do not write the entire identity above as production business logic. Moreover, when restructuring expressions, preserve short-circuit evaluation and any side effects of calls.

Only transform conditions after verifying that the new form expresses the exact requirement.

## 6. Short-Circuit Evaluation and Null Checks

In Java, **&&** and **&#124;&#124;** evaluate left to right and may skip the right-hand side:

- With **&&**, if the left side is false, the right side is not evaluated.
- With **&#124;&#124;**, if the left side is true, the right side is not evaluated.

Correct example:

~~~java
boolean isActiveUser = user != null && user.active();
~~~

If user is null, Java does not call active().

Swapping the order causes a bug:

~~~java
// WRONG: active() is called before the null check.
boolean isActiveUser = user.active() && user != null;
~~~

Another dangerous case is extracting a variable too early:

~~~java
// WRONG: method is called before the null guard.
boolean active = user.active();
if (user != null && active) {
    proceed();
}
~~~

Extracting a condition into a variable or method only helps readability if it preserves **exact evaluation order**. If an expression can throw an exception, make a network call, or mutate state, extracting it can change behavior even when the boolean logic appears equivalent.

**Prefer conditions that read state without side effects.** For example, avoid combining permission checks with automatic audit writes or inventory deductions inside operands of &&. Separating decision steps from execution steps makes behavior easier to predict.

## 7. How Guard Clauses Reduce Nesting

Deeply nested branches:

~~~java
void submit(Request request) {
    if (request != null) {
        if (request.isValid()) {
            if (request.isAuthorized()) {
                save(request);
            } else {
                reject("Not authorized");
            }
        } else {
            reject("Invalid");
        }
    } else {
        reject("Missing request");
    }
}
~~~

can make the main flow clearer by handling unmet preconditions up front:

~~~java
void submit(Request request) {
    if (request == null) {
        reject("Missing request");
        return;
    }
    if (!request.isValid()) {
        reject("Invalid");
        return;
    }
    if (!request.isAuthorized()) {
        reject("Not authorized");
        return;
    }

    save(request);
}
~~~

In the second version, **save** appears at the end after all blocking conditions are checked. Readers do not need to track multiple layers of braces.

Switching to guard clauses is only appropriate when behavior stays unchanged. For example, if reject throws an exception, the trailing return statements are unnecessary; if reject only writes a response, return prevents continuing into the success branch. You must understand reject's contract clearly.

### When Should `if/else` Be Kept?

Not every if/else needs to become an early return. A **symmetric two-choice** structure is often very clear:

~~~java
if (isNewCustomer) {
    discount = WELCOME_DISCOUNT;
} else {
    discount = STANDARD_DISCOUNT;
}
~~~

The case above has no deep nesting and clearly displays two opposing behaviors. Clarity matters more than forcing one style across an entire project.

## 8. Extract Conditions by Business Intent

A long expression filled with details can become easy to understand when split along independent questions:

~~~java
boolean hasAccess(User user, Document document) {
    if (user == null || document == null) {
        return false;
    }

    boolean isOwner = user.id() != null
            && user.id().equals(document.ownerId());

    boolean canReadSharedDocument = document.isShared()
            && user.hasSharedReadPermission();

    return isOwner || canReadSharedDocument;
}
~~~

The names **isOwner** and **canReadSharedDocument** allow the return statement to express policy. Still, exact security requirements must be confirmed: if a locked user must not read even their own documents, the method above is missing a condition. Good naming helps **spot** omissions, though it does not prove a policy is complete.

Do not over-extract:

~~~java
private static boolean isGreaterThanZero(int value) {
    return value > 0;
}
~~~

Such a method rarely adds meaning. In an inventory context, **hasAvailableStock** or **isPositiveQuantity** can be more useful if tied to a genuine rule without pointlessly hiding simple logic.

## 9. Do Not Use Boolean for Decisions with More Than Two States

If a business rule has three states—**ALLOWED**, **DENIED**, and **UNKNOWN**—squeezing them into a boolean leaves callers unable to tell whether **false** means denied or indeterminate due to a dependency failure.

Example:

~~~java
enum Eligibility {
    ALLOWED,
    DENIED,
    UNKNOWN
}
~~~

Here, an enum shows readers immediately which states must be handled:

~~~java
Eligibility decision = checkEligibility();

switch (decision) {
    case ALLOWED -> proceed();
    case DENIED -> reject("Not eligible");
    case UNKNOWN -> retryLater();
}
~~~

This illustrates modern Java **switch statement** syntax with an enum. retryLater should only be executed when retrying is genuinely safe in context; UNKNOWN does not automatically allow retrying an operation with side effects.

Furthermore, calls with multiple boolean parameters are often unclear:

~~~java
sendNotification(true, false, true);
~~~

Readers cannot tell what the three values stand for without checking the method definition. You can use named parameters on a configuration object, enums for multi-valued choices, or separate operations with clear domain meaning.

## 10. Clarifying Branches in `switch` and State Flows

For multiple values of the same state, **switch** can be easier to read than repeated comparisons:

~~~java
String label(OrderCancellationPolicy.Status status) {
    if (status == null) {
        return "Unknown";
    }

    return switch (status) {
        case DRAFT -> "Draft";
        case CONFIRMED -> "Confirmed";
        case SHIPPED -> "Shipped";
        case CANCELLED -> "Cancelled";
    };
}
~~~

The advantage is each status gets its own branch, easy to scan and check for missing cases. With an exhaustiveness-checked **switch expression over an enum**, adding a new enum constant may require updating the code; exact checking depends on the Java version and switch form.

Do not use switch just to stuff overly complex rules into dozens of unrelated branches. Rules can be separated by state or delegated to dedicated policy objects when the number of states and transitions grows genuinely large.

## 11. Verifying That Clarifying Code Does Not Alter Behavior

Making code easier to read is not enough if the edit changes outcomes. For the cancellation policy in section 4, JUnit 5 cases can verify boundaries:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderCancellationPolicyTest {
    private static final OrderCancellationPolicy.User OWNER =
            new OrderCancellationPolicy.User("u-1", true);

    private static OrderCancellationPolicy.Order order(
            OrderCancellationPolicy.Status status,
            boolean dispatched,
            boolean paid,
            boolean refundAvailable) {
        return new OrderCancellationPolicy.Order(
                "u-1", status, dispatched, paid, refundAvailable);
    }

    @Test
    void draftUnpaidCanBeCancelled() {
        assertTrue(OrderCancellationPolicy.canCancel(
                OWNER,
                order(OrderCancellationPolicy.Status.DRAFT,
                        false, false, false)));
    }

    @Test
    void paidOrderRequiresRefundPath() {
        assertFalse(OrderCancellationPolicy.canCancel(
                OWNER,
                order(OrderCancellationPolicy.Status.CONFIRMED,
                        false, true, false)));
        assertTrue(OrderCancellationPolicy.canCancel(
                OWNER,
                order(OrderCancellationPolicy.Status.CONFIRMED,
                        false, true, true)));
    }

    @Test
    void dispatchedOrderCannotBeCancelled() {
        assertFalse(OrderCancellationPolicy.canCancel(
                OWNER,
                order(OrderCancellationPolicy.Status.CONFIRMED,
                        true, false, false)));
    }

    @Test
    void otherUserCannotCancel() {
        var otherUser = new OrderCancellationPolicy.User("u-2", true);
        assertFalse(OrderCancellationPolicy.canCancel(
                otherUser,
                order(OrderCancellationPolicy.Status.DRAFT,
                        false, false, false)));
    }

    @Test
    void invalidIdentityAndNullAreRejected() {
        assertFalse(OrderCancellationPolicy.canCancel(null, 
                order(OrderCancellationPolicy.Status.DRAFT,
                        false, false, false)));
        assertFalse(OrderCancellationPolicy.canCancel(
                new OrderCancellationPolicy.User(null, true),
                order(OrderCancellationPolicy.Status.DRAFT,
                        false, false, false)));
    }
}
~~~

These cases verify key scenarios rather than **replacing the full decision table**. Additional tests can cover SHIPPED/CANCELLED states, inactive users, null orders, blank IDs, other owners, and remaining policy combinations.

When refactoring production code, also check:

- **Before and after behavior:** For the same inputs and state, are return values or exceptions equivalent?
- **Side effects:** Did repository call counts, operation ordering, or state updates change?
- **Short-circuiting:** Does any call now run before a guard prevents null or errors?
- **Edge cases:** Do thresholds, state transitions, and empty data preserve their meaning?
- **Added conditions:** Is this an intentional requirement change or an accidental behavior shift during cleanup?

If the original code contains a **business bug**, do not preserve the bug just to claim an equivalent refactor. Separate **clarifying structure** from **fixing behavior**, backed by tests confirming the desired requirement.

## 12. Transformations That Easily Go Wrong

| Before | Seemingly reasonable edit | Why re-check? |
| --- | --- | --- |
| A && B | B && A | Pure boolean logic matches, yet evaluation order and side effects may differ. |
| A &#124;&#124; B | A && B | Changes meaning from “at least one” to “both”; not equivalent. |
| !paid &#124;&#124; refundable | !paid && refundable | When unpaid, the new version requires refund eligibility too; wrong business rule. |
| admin &#124;&#124; owner && active | (admin &#124;&#124; owner) && active | Changes permissions for an inactive administrator. |
| if (valid) { save(); } | if (!valid) { return; } save(); | Equivalent only if there is no else branch or cleanup/logging step that must always run. |

Before restructuring conditions, write a **small truth table** for decision variables when unsure. Three boolean variables give at most eight combinations; when constraints exist, remove impossible combinations.

### Example Truth Table for the Refund Condition

| Paid? | Refund available? | !paid &#124;&#124; refundAvailable |
| :---: | :---: | :---: |
| false | false | true |
| false | true | true |
| true | false | false |
| true | true | true |

This table proves the policy: **if unpaid, no refund path is needed; if paid, a refund path is required**. This is clearer proof than merely saying “the expression looks right”.

## 13. Process for Reviewing Conditions and Branches

1. **State the decision in words.** For example: “Only an active order owner can cancel a DRAFT or CONFIRMED order that has not been dispatched; paid orders require a refund path.”
2. **Identify each constraint group.** Inputs, authorization, status, exceptions, and side effects are separate groups.
3. **Name by meaning.** Avoid vague flags and double negations; use names readable as propositions.
4. **Organize clear paths.** Guard clauses for early rejections; if/else for two symmetric branches; switch for multiple state values.
5. **Check compound expressions.** Watch parentheses, &&/&#124;&#124; precedence, short-circuiting, and null risks.
6. **Check side effects.** Do not let variable extraction invoke dependencies earlier or more often than expected.
7. **Write tests for the decision.** Cover truth tables, boundaries, missing data, invalid states, and expected outputs.
8. **Keep refactors within an understandable scope.** If policy must change, express behavioral changes separately and prove them with tests.

Abstraction should be **just enough to express intent**. A small function with clear conditions can be easier to read than a multi-layer rule framework, while a large policy benefits from splitting into named concepts.

## 14. Self-Practice

### Exercise 1 — Spot Semantic Differences

Given two expressions:

~~~java
boolean a = isAdmin || (isOwner && isActive);
boolean b = (isAdmin || isOwner) && isActive;
~~~

**Question:** When **isAdmin = true**, **isOwner = false**, and **isActive = false**, what are a and b? Are the two expressions interchangeable?

**Hint:** a is true, b is false. Only use the expression matching the defined authorization policy.

### Exercise 2 — Clarify a Multi-Level `if` Method

~~~java
String classify(int score, boolean submitted) {
    if (submitted) {
        if (score >= 0) {
            if (score <= 100) {
                return score >= 50 ? "PASS" : "FAIL";
            }
        }
    }
    return "INVALID";
}
~~~

**Task:** Rewrite so invalid cases are handled early while keeping the exact same result.

One solution:

~~~java
String classify(int score, boolean submitted) {
    if (!submitted || score < 0 || score > 100) {
        return "INVALID";
    }
    return score >= 50 ? "PASS" : "FAIL";
}
~~~

Check the cases: not submitted, scores -1, 0, 49, 50, 100, and 101. The new version is shorter because the three rejection checks form one group with a clear meaning.

### Exercise 3 — Side Effects in Conditions

~~~java
if (isValid(order) && paymentService.charge(order)) {
    confirm(order);
}
~~~

**Question:** What can happen if **charge** collects money yet **confirm** fails? Does simply renaming the condition resolve the risk?

**Hint:** The issue lies in side effects and transaction boundaries; appropriate recording, idempotency, recovery, or reconciliation mechanisms must be defined. A readable boolean check does not automatically make the whole workflow atomic.

---

**Key Takeaway:** A readable condition must express **business intent**, and control branches must clearly show **allow conditions, rejection conditions, and the continuation path**. Use meaningful names, explicit parentheses, guard clauses where appropriate, and tests to protect behavior. Readable code helps maintainers spot gaps and make changes more safely.
