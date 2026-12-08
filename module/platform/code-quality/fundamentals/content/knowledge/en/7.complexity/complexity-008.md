# Simplifying Conditions and Eliminating Unnecessary State

> **Chapter:** Complexity  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the attributes that determine whether source code is reliable, understandable, and modifiable.

A method can be only a few lines long yet still be hard to understand if it contains multiple negated branches, repeated conditions, or state variables that must always be updated in sync. When fixing a small rule, the maintainer has to search whether every branch and every related flag was updated properly. This is a form of **unnecessary complexity**: the code forces the reader to reason about more cases than the business domain actually has.

Two important ways to improve it are:

1. **Simplifying conditions** so decisions directly express intent without redundant branches or comparisons.
2. **Eliminating unnecessary state** to avoid storing multiple representations of the same fact and reduce the number of possible state combinations.

The goal is not the fewest lines. The goal is to make the code **easy to explain, hard to put into contradictory states, and modifiable without breaking the contract**. This lesson focuses on Java, though the reasoning applies across many languages and application models.

## 1. Complexity Coming from Decisions and State

Consider two methods returning the same hypothetical business condition: an account may proceed only when active and not locked.

```java
boolean canProceed(boolean active, boolean locked) {
    if (active == true) {
        if (locked == false) {
            return true;
        } else {
            return false;
        }
    } else {
        return false;
    }
}
```

```java
boolean canProceed(boolean active, boolean locked) {
    return active && !locked;
}
```

For two pure Boolean inputs, both versions yield the same result. The latter lets readers grasp the rule directly from the expression instead of tracing multiple `return` paths.

Yet branch count is only part of the picture. Suppose the object also stores three fields:

```java
boolean active;
boolean locked;
boolean canProceed; // Updated from active and locked elsewhere.
```

The value of `canProceed` can be derived from the first two fields. If all three are written and edited independently, the application risks reaching `active == false`, `locked == false`, `canProceed == true`. The problem does not lie in `if` syntax, but in **two places claiming the same truth**.

| Source of complexity | Symptom | Question to ask |
| --- | --- | --- |
| Repeated or multi-level negated conditions | Hard to tell when a branch runs | Can the same rule be expressed shorter and clearer? |
| Unreachable branches | Code contains cases excluded by invariants | Can the invariant be enforced at a reliable boundary? |
| Multiple flags representing one state | Contradictory combinations can occur | Should a mutually exclusive state type be used? |
| Derived data stored separately | Must be synchronized in many places | Can it be computed from the existing source of truth? |
| State mutated across multiple steps | Reader must track intermediate values | Can variable scope be narrowed or immutable values created? |
| Conditions tied to side effects | Reordering can change behavior | Can deciding be separated from executing? |

The two directions are connected: **conditions simplify when the state model accurately reflects the business domain**, and a sound state model reduces defensive checks against absurd combinations.

## 2. Simplifying Boolean Logic While Preserving Meaning

### 2.1. Remove Redundant Boolean Comparisons

```java
// Longer than necessary:
if (hasPermission == true && isBlocked == false) {
    grantAccess();
}

// Same meaning for primitive boolean variables:
if (hasPermission && !isBlocked) {
    grantAccess();
}
```

Do not apply this mechanically to boxed `Boolean` types that may hold `null`: auto-unboxing a `Boolean` in `if (flag)` throws `NullPointerException`. Decide explicitly whether `null` is valid, then normalize or handle it at the proper boundary.

### 2.2. Apply Boolean Rules When Operands Are Pure

| Expression | Can be rewritten as | Condition to apply |
| --- | --- | --- |
| `!!a` | `a` | `a` is a defined boolean value |
| `!(a && b)` | `!a || !b` | Equivalent in value and evaluation with corresponding logical operators |
| `!(a || b)` | `!a && !b` | De Morgan's law |
| `a && true` | `a` | No need to test constant `true` |
| `a || false` | `a` | No need for `false` branch |
| `a && !a` | `false` | `a` must be a stable computed value, not two side-effecting calls |
| `a || !a` | `true` | Same requirement on stable value |

For example, with two primitive variables:

```java
boolean canAccess = !(expired || suspended);
boolean canAccessSimplified = !expired && !suspended;
```

Both expressions give the same result. Still, rewriting **does not automatically make code easier to read**: pick whichever stays closest to business language. In some cases a name like `isEligibleForRefund()` communicates far better than repeating an expression in multiple places.

### 2.3. Avoid Double Negation

```java
if (!account.isNotVerified()) {
    // ...
}
```

If the model allows, a name like `account.isVerified()` is usually easier to understand. However, **“not unverified” does not always mean “verified”** if the domain also has `PENDING` or `UNKNOWN` states. Before renaming or merging conditions, verify the actual state set.

### 2.4. Eliminate Duplicate Branches

```java
// Two branches produce the exact same result:
if (priorityCustomer) {
    feeVnd = 0L;
} else if (promotionEligible) {
    feeVnd = 0L;
} else {
    feeVnd = STANDARD_FEE_VND;
}

// If evaluating both conditions is purely reading data:
feeVnd = (priorityCustomer || promotionEligible)
        ? 0L
        : STANDARD_FEE_VND;
```

The second version states the rule “satisfying either condition waives the fee” without duplicating the assignment. When one branch also writes logs, emits an event, or needs to record **why** the fee was waived, the two branches carry distinct meanings and must not be merged arbitrarily.

## 3. In Java, Reordering Conditions Can Change Behavior

With pure Boolean variables, `a && b` and `b && a` have identical truth tables. In real Java expressions, however, `&&` and `||` evaluate left-to-right and **short-circuit**. Hence ordering also affects exceptions and side effects.

### 3.1. Check `null` Before Accessing Members

```java
boolean canNotify(User user) {
    return user != null && user.isActive();
}
```

The following version is **not equivalent**:

```java
boolean canNotify(User user) {
    return user.isActive() && user != null; // May throw NullPointerException.
}
```

In the first version, when `user == null`, Java never calls `user.isActive()`. In the second, the call executes before the `null` check.

### 3.2. Do Not Arbitrarily Move Calls with Side Effects

```java
if (isEligible(order) && reserveInventory(order)) {
    confirm(order);
}
```

If `reserveInventory(order)` mutates inventory, swapping the two conditions makes reservation happen **before** verifying eligibility. Merging, splitting, or moving conditions is safe only once you understand the calls and their contracts.

Splitting into sequential steps can clarify intent:

```java
if (!isEligible(order)) {
    return;
}

boolean inventoryReserved = reserveInventory(order);
if (!inventoryReserved) {
    return;
}

confirm(order);
```

Both versions are equivalent in **call order of the stated methods** when `return` is allowed by the enclosing method's contract and no trailing work remains. In real code, check side effects, cleanup, exceptions, and return values as well.

### 3.3. Do Not Confuse `&&` with `&`

For `boolean` operands, `&` also computes logical AND yet **evaluates both sides**; `&&` can skip the right side. Likewise, `|` differs from `||` by performing full evaluation. If the right side can throw or mutate state, swapping operators alters behavior.

### 3.4. “At Least Quantity” Comparisons at Boundary Values

```java
if (quantity >= MINIMUM_QUANTITY) {
    // Valid right at the threshold.
}
```

Rewriting to `quantity > MINIMUM_QUANTITY` looks structurally as short yet changes the rule at the exact threshold. When simplifying conditions, **boundary cases** must be confirmed against specifications and tests.

## 4. Reduce Flag Counts to Eliminate Invalid States

Suppose an application record can be in only one of three states: **pending**, **approved**, or **rejected**.

An error-prone design:

```java
class ReviewRequest {
    boolean pending;
    boolean approved;
    boolean rejected;
}
```

Three independent flags allow up to `2^3 = 8` combinations, while the spec permits only **three states**. The other five combinations are meaningless or contradictory—such as `approved == true` with `rejected == true`, or all three being `false`.

| `pending` | `approved` | `rejected` | Per specification |
| :---: | :---: | :---: | --- |
| `true` | `false` | `false` | Pending — valid |
| `false` | `true` | `false` | Approved — valid |
| `false` | `false` | `true` | Rejected — valid |
| `false` | `false` | `false` | Undefined — invalid |
| `true` | `true` | `false` | Two states at once — invalid |
| `true` | `false` | `true` | Two states at once — invalid |
| `false` | `true` | `true` | Two states at once — invalid |
| `true` | `true` | `true` | Three states at once — invalid |

If the states are truly mutually exclusive, an `enum` expresses the value domain accurately:

```java
enum ReviewStatus {
    PENDING,
    APPROVED,
    REJECTED
}

final class ReviewRequest {
    private ReviewStatus status = ReviewStatus.PENDING;

    boolean isApproved() {
        return status == ReviewStatus.APPROVED;
    }

    void approve() {
        if (status != ReviewStatus.PENDING) {
            throw new IllegalStateException("Only pending requests can be approved");
        }
        status = ReviewStatus.APPROVED;
    }
}
```

Now `isApproved()` is **derived** from `status`, rather than stored as a second flag. The `approve()` method guards the state transition, preventing an already-processed record from being silently approved again.

Note two boundaries:

- A `ReviewStatus` reference field can still be `null` if developers allow assigning `null` via an API or external data mapping. The example above keeps the field valid only through the shown operations; input/deserialization paths need separate checks.
- Do not replace multiple flags with one `enum` when they represent **independent dimensions**. For example, “paid” and “shipped” might need to combine with “refunded”; cramming everything into a single enum creates too many state names or loses information.

### Why Do Fewer States Simplify Conditions?

With three flags, before checking `approved`, a reader still wonders whether `approved && rejected` is possible. With a controlled `status` value, `status == ReviewStatus.APPROVED` expresses the whole decision. We cut both defensive checks and scenarios to reason about.

## 5. Do Not Store Separately What Can Be Derived Safely

Another form of redundancy is storing **computed results** alongside their source inputs:

```java
class PriceSummary {
    long subtotalVnd;
    long discountVnd;
    long payableVnd;    // Can go out of sync with the two fields above.
    boolean hasDiscount; // Can go out of sync with discountVnd.
}
```

If the single rule is `payableVnd = subtotalVnd - discountVnd`, the last two fields are derived data. Updating `discountVnd` while forgetting to update `payableVnd` or `hasDiscount` creates inconsistent state.

A cleaner model:

```java
public final class PriceSummary {
    private final long subtotalVnd;
    private final long discountVnd;

    public PriceSummary(long subtotalVnd, long discountVnd) {
        if (subtotalVnd < 0L || discountVnd < 0L
                || discountVnd > subtotalVnd) {
            throw new IllegalArgumentException("Invalid monetary values");
        }
        this.subtotalVnd = subtotalVnd;
        this.discountVnd = discountVnd;
    }

    public boolean hasDiscount() {
        return discountVnd > 0L;
    }

    public long payableVnd() {
        return subtotalVnd - discountVnd;
    }
}
```

The input contract ensures non-negative amounts and no overflow on subtraction. Both `hasDiscount()` and `payableVnd()` are derived from one stable data source. There is no separate mutation path that lets them drift apart.

**Yet recomputing is not always right.** Derived values can be stored intentionally when:

- Computation is very expensive and performance evidence justifies caching.
- A **historical snapshot** is needed: invoice amounts at transaction time must stay fixed even if tax rules or price tables later change.
- A value independently confirmed by an external system must be stored, rather than merely calculated from current fields.
- An aggregated column supports queries, backed by clear synchronization, rebuild, and reconciliation mechanisms.

In those cases, the stored value is no longer “redundant” in design terms; it holds its own **explicit contract**. Specify the source of truth, update timing, refresh rules, and handling when data diverges.

## 6. Comprehensive Java Example: Warehouse Dispatch Eligibility Policy

Suppose a simple e-commerce order workflow has mutually exclusive stages:

```text
CREATED -> PAID -> PACKED -> SHIPPED
          \            /
           -> CANCELLED
```

This diagram is illustrative; a real cancellation policy must state which stages permit cancellation and refund implications. For this lesson, **an order may ship only when in `PACKED` status, with address verified and inventory reserved**. The assumed workflow guarantees `PACKED` is reached only after successful payment.

### 6.1. Design Using Many Flags and Repeated Conditions

```java
boolean canShip(
        boolean paid,
        boolean packed,
        boolean shipped,
        boolean cancelled,
        boolean addressVerified,
        boolean inventoryReserved) {

    return paid && packed
            && !shipped && !cancelled
            && addressVerified && inventoryReserved;
}
```

Boolean-wise this condition is not huge, yet the inputs allow nonsensical states: both cancelled and shipped, packed without being paid, or shipped without being packed. To stay correct, every place updating the six flags must coordinate.

### 6.2. Representing a Business Stage with One Value

```java
import java.util.Objects;

public final class ShippingEligibility {
    public enum OrderStatus {
        CREATED,
        PAID,
        PACKED,
        SHIPPED,
        CANCELLED
    }

    public static final class OrderSnapshot {
        private final OrderStatus status;
        private final boolean addressVerified;
        private final boolean inventoryReserved;

        public OrderSnapshot(
                OrderStatus status,
                boolean addressVerified,
                boolean inventoryReserved) {
            this.status = Objects.requireNonNull(status, "status");
            this.addressVerified = addressVerified;
            this.inventoryReserved = inventoryReserved;
        }

        public OrderStatus status() {
            return status;
        }

        public boolean addressVerified() {
            return addressVerified;
        }

        public boolean inventoryReserved() {
            return inventoryReserved;
        }
    }

    public static boolean canShip(OrderSnapshot order) {
        Objects.requireNonNull(order, "order");
        return order.status() == OrderStatus.PACKED
                && order.addressVerified()
                && order.inventoryReserved();
    }
}
```

This code keeps `addressVerified` and `inventoryReserved` as flags because they describe **two facts independent** of the order stage. They can change under their own rules and cannot reliably be inferred from `PACKED` alone. Conversely, `paid`, `packed`, `shipped`, and `cancelled` jointly describe **one exclusive stage** in the simple spec and are replaced by `OrderStatus`.

**This is a data-model change, not just a syntax change.** The two versions are equivalent only over valid input states defined by the spec. When migrating from flags to an enum in a real project, clarify:

1. Which flag combinations currently exist in legacy data; how should contradictory or missing values be handled?
2. Which flows transition states, and who is authorized to perform them?
3. Which attributes are genuinely independent dimensions, such as refunds, inventory holds, or address verification?
4. How must persisted schemas, API payloads, or integration events be migrated?

Safety cannot be inferred merely because `canShip(...)` in the new version is shorter.

### 6.3. Testing the Rule and Its Boundaries

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ShippingEligibilityTest {
    private static ShippingEligibility.OrderSnapshot snapshot(
            ShippingEligibility.OrderStatus status,
            boolean addressVerified,
            boolean inventoryReserved) {
        return new ShippingEligibility.OrderSnapshot(
                status, addressVerified, inventoryReserved);
    }

    @Test
    void packedOrderWithBothRequirementsMayShip() {
        assertTrue(ShippingEligibility.canShip(snapshot(
                ShippingEligibility.OrderStatus.PACKED, true, true)));
    }

    @Test
    void incompleteRequirementsPreventShipping() {
        assertFalse(ShippingEligibility.canShip(snapshot(
                ShippingEligibility.OrderStatus.PACKED, false, true)));
        assertFalse(ShippingEligibility.canShip(snapshot(
                ShippingEligibility.OrderStatus.PACKED, true, false)));
    }

    @Test
    void otherStagesCannotShip() {
        for (ShippingEligibility.OrderStatus status
                : ShippingEligibility.OrderStatus.values()) {
            if (status != ShippingEligibility.OrderStatus.PACKED) {
                assertFalse(ShippingEligibility.canShip(
                        snapshot(status, true, true)));
            }
        }
    }
}
```

These tests verify the **decision rule**, not database state-transition updates. If the business also needs duplicate-dispatch protection, concurrency control, or carrier API error handling, test those at the side-effecting layer.

## 7. Naming Conditions Reduces Cognitive Load

A mathematically simple expression can still be hard to read when it combines multiple business concepts:

```java
if (user != null && user.isActive()
        && (user.hasPremiumPlan() || user.isInTrial())
        && !user.isSuspended()) {
    showReport();
}
```

When a rule is reused or needs to be explained to domain stakeholders, a clearly named function helps:

```java
boolean canViewReport(User user) {
    return user != null
            && user.isActive()
            && !user.isSuspended()
            && (user.hasPremiumPlan() || user.isInTrial());
}
```

The name `canViewReport` states the intent while keeping the conditions in one place. However, when converting from the first expression to the method, check whether `isActive()`, `hasPremiumPlan()`, `isInTrial()`, and `isSuspended()` are pure and stable: the order of the last two checks changed. If any of them have side effects, throw exceptions, or read volatile state, preserve the original order or analyze contracts before swapping.

Naming does not mean creating a new function for every comparison. A check like `quantity > 0` is readable right where it stands. Extract a dedicated name when readers gain **a real business concept**, not merely to hide syntax.

## 8. Reduce Mutable State Inside Methods

Long-lived fields are not the only source of state complexity. A local variable reassigned across multiple branches also forces readers to trace value history:

```java
long shippingFeeVnd = 30_000L;
if (express) {
    shippingFeeVnd = 50_000L;
}
if (!express && payableVnd >= 500_000L) {
    shippingFeeVnd = 0L;
}
```

If the branches represent mutually exclusive choices under the spec, write:

```java
final long shippingFeeVnd;
if (express) {
    shippingFeeVnd = 50_000L;
} else if (payableVnd >= 500_000L) {
    shippingFeeVnd = 0L;
} else {
    shippingFeeVnd = 30_000L;
}
```

Now each execution path assigns `shippingFeeVnd` once. The `final` keyword prevents reassigning the variable after initialization; it does not by itself make a referenced object immutable.

When this rule is used multiple times, moving it into `calculateShippingFeeVnd(payableVnd, express)` also centralizes the policy for isolated testing. Avoid creating temporary state just to pass along between methods when a direct return value suffices.

### State Machine or Pure Function?

If a method simply derives a value from inputs, a **pure function** is usually simplest: no internal flags, fewer side effects, and easy to test. If the domain genuinely has a lifecycle or state transitions, a **state machine** with explicit valid transitions beats multiple independent flags.

Do not force every domain concept into a pure function, and do not build a state machine for stateless calculations. Pick the model that mirrors the facts the system must store and the decisions it must make.

## 9. Distinguish Valid Simplification from Behavioral Change

When refactoring, verify at least four layers of behavior:

| What to preserve | Common mistake |
| --- | --- |
| **Return values** | Changing `>=` to `>`, misgrouping conditions |
| **Exceptions** | Reordering checks so `NullPointerException` triggers before a business validation error |
| **Side effects** | Swapping two calls, changing call frequency or conditions |
| **Observable state** | Dropping a flag read by another system, skewing stored data, or altering valid transitions |

An equivalent Boolean expression does not guarantee equivalent method behavior if operands invoke side-effecting methods. A model with fewer fields does not guarantee compatibility with existing data, APIs, and events. Separate **behavior-preserving refactoring** from **business rule changes or data-model migrations** so verification matches the scope.

### Practical Checks

1. Restate the rule in plain words, noting valid inputs and invariants.
2. Identify which conditions are pure Booleans versus reading mutable data or potentially throwing exceptions.
3. Build a table of key cases, including thresholds, `null`, mutually exclusive states, and abnormal data.
4. Compare outputs, exceptions, and order/count of side effects before and after the change.
5. For state-model changes, verify legacy data migration paths and how invalid combinations are blocked going forward.
6. Declare an improvement only when **the code is easier to explain and evidence confirms preserved behavior**.

When a truth table covers three Boolean variables, up to eight combinations can still be verified by hand. With more variables, prioritize meaningful combinations, boundaries, and invariants using appropriate test techniques rather than relying solely on exhaustive enumeration.

## 10. Common Misconceptions

### “Fewer `if`s Means Less Complexity”

A long ternary expression or nested operator chain can be harder to read than a few well-named branches. Fewer branches may reduce control-flow metrics slightly, while **comprehension difficulty** also depends on state, side effects, naming, and assumptions to remember.

### “Combining All Conditions onto One Line Is Optimal”

Line length is not the goal. Expressions should accurately reflect rules; with many independent conditions, named variables or domain methods can lower cognitive load better.

### “An `enum` Can Always Replace Multiple Flags”

Combine only **mutually exclusive** states. If flags represent independent dimensions, a combinatorial enum bloats the model and obscures meaning.

### “Derived Values Should Never Be Stored”

A transactional snapshot or managed cache may be essential data. The real question is whether that value has a clear contract and reliable consistency mechanism.

### “Equivalent Boolean Expressions Always Yield Equivalent Code”

In Java, evaluation order, short-circuiting, unboxing, exceptions, and side effects can all create differences. Boolean equivalence is only part of verifying program behavior.

### “Invalid States Will Never Appear”

When data arrives from APIs, databases, or external events, validate inputs at entry. Using enums or validating constructors reduces bugs, yet cannot fix historical records, integration bugs, or update paths that bypass invariants.

## 11. Reviewer Checklist

| Question | Sign to inspect |
| --- | --- |
| Can the condition be stated as a single business sentence? | Multiple negations and “magic” values |
| Are there redundant `boolean == true/false` comparisons or branches returning identical results? | Comparisons or branches may be redundant |
| Were calls that can throw or produce side effects reordered? | Refactoring may have altered behavior |
| Is `null` checked before accessing fields/methods? | Risk of `NullPointerException` |
| Are multiple flags representing a single mutually exclusive state? | Invalid combinations may exist |
| Is any field merely derived from other fields? | Same truth must be synchronized in multiple places |
| If derived values are stored, are their contract and update mechanism clear? | Caches or snapshots may drift |
| Are local variables reassigned across hard-to-follow branches? | Readers must track state history |
| How does the new model handle legacy data or anomalous inputs? | Integrations and migrations may break |
| Are edge cases, exceptions, and side effects tested? | Tests cover only “happy” cases |

## 12. Practice Exercise

An account has the following fields:

```java
class Account {
    boolean pending;
    boolean active;
    boolean suspended;
    boolean canTransfer;
    long balanceVnd;
}
```

Hypothetical rule: an account is in exactly one of three states: **pending**, **active**, or **suspended**. Only active accounts may transfer money, and each transfer must also verify sufficient balance at execution time.

Tasks:

1. List the invalid combinations of the three status flags. How many combinations can be represented, and how many does the business accept?
2. Propose an `AccountStatus` enum and replace the three mutually exclusive flags with a single `status` field. Should `canTransfer` then be stored independently? What changes if transfer eligibility also depends on a separate compliance flag besides `status`?
3. Write a method returning whether the account is **eligible to initiate a transfer check**, separating the balance verification step. Avoid confusing “eligible” with “transfer succeeded.”
4. Write test cases for `PENDING`, `ACTIVE`, `SUSPENDED`, and balances just below versus equal to the transfer amount.
5. Suppose the legacy system persisted `active == true` and `suspended == true`. Describe how to detect and handle conflicting data during model migration without silently guessing a state absent a business rule.
6. Explain why checking balance and transferring money as two separate operations can still suffer concurrency bugs. What additional measures ensure balance is never overdrawn?

**Hint:** Moving from multiple flags to one meaningful status cuts absurd combinations, yet money transfers also depend on permission checks, fresh data, and atomic updates. Reducing model complexity makes reasoning clearer; it does not by itself provide transactional safety.

## Key Takeaways

Simplifying conditions exposes **the real rules**, while removing unnecessary state reduces **combinations to maintain and test**. Collapse equivalent conditions while preserving Java semantics; use one typed state for truly mutually exclusive situations; compute from the source of truth when derived values do not need storage; and preserve return values, exceptions, and side effects during refactoring. Good design is not merely shorter—it makes invalid states hard to represent and right decisions easy to verify.
