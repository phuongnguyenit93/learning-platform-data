# Replacing Obscure Values with Meaningful Names or Models

When reading a line such as `if (status == 2 && amount >= 500_000 && attempts < 3)`, developers usually understand the comparisons yet do not know **why** the values `2`, `500_000`, and `3` appear. They might be a status code, a business threshold, and a maximum attempt limit. Having to search multiple files or ask the original author to understand their meaning means the source code forces readers to decode information that the program itself could have expressed.

In the `CODE_QUALITY_FUNDAMENTALS` module, readability is a factor that helps make code **reliable, easy to understand, and easy to change**. Naming meaningful values and choosing appropriate data models lets maintainers know what a value represents, where it is used, and which states it may take. At the same time, authors avoid mixing up units, statuses, or semantics when modifying rules.

This lesson in the **Readability** chapter focuses on choosing among raw literals, named constants, enums, domain data types, and other expressive constructs. The goal is not to add classes everywhere, but to reduce the implicit knowledge readers must hold in their heads.

After this lesson, you can:

- Spot *magic numbers*, *magic strings*, boolean flags, and sentinel values that are hard to infer from context.
- Replace values carrying stable meaning with names that clearly describe the rule or unit.
- Know when to use `enum`, `record`, value objects, `Optional`, or distinct states instead of primitives.
- Distinguish configuration data from constants and know when to keep a literal simple.
- Incrementally refactor existing code while preserving observable behavior.

## 1. The Problem Is Hidden Meaning, Not Digits

Consider this Java snippet:

```java
if (order.getStatus() == 2
        && order.getTotal() >= 500_000
        && order.getRetryCount() < 3) {
    approve(order);
}
```

Looking at this snippet alone, readers cannot answer with certainty:

1. Which status is `2`? Is it paid or awaiting confirmation?
2. Is `500_000` in VND, cents, reward points, or another unit?
3. Does `>=` intentionally include the exact threshold?
4. Is `3` the number of retries, or total attempts including the initial try?
5. Do those values apply as a global policy for all orders, or vary by region and customer?

A comment such as `// 2 = paid` only answers part of it and forces readers to mentally pair code and comment; when one changes, the other is easily forgotten. When meaning can be **expressed directly in code**, that is usually the clearer choice.

Still, not every literal is an obscure value. Expressions like `count + 1`, `items.isEmpty()`, or `String.join(", ", names)` already have complete context. There is no need to turn every `0`, `1`, or comma into a constant.

**A helpful question:** Can a reader who understands the domain yet has not seen this implementation deduce the value's meaning right at its point of use?

## 2. The Smallest Step: Name the Rule

Suppose standard shipping costs 25,000 VND and is free for orders from 500,000 VND upward. An obscure implementation:

```java
long shippingFee(long subtotal) {
    if (subtotal >= 500_000) {
        return 0;
    }
    return 25_000;
}
```

To expose the meaning immediately, we can write:

```java
final class ShippingPolicy {
    private static final long FREE_SHIPPING_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_SHIPPING_FEE_VND = 25_000L;

    long shippingFeeVnd(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }

        if (subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND) {
            return 0L;
        }

        return STANDARD_SHIPPING_FEE_VND;
    }
}
```

These names explain two facts hidden in the first version:

- **Rule:** `FREE_SHIPPING_THRESHOLD_VND` is the free-shipping threshold, not an arbitrary number.
- **Unit:** the `VND` suffix clarifies that 500,000 is Vietnamese dong and reminds callers to pass values in the same unit.

The comparison `subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND` states the rule more clearly than `subtotal >= 500_000`. Maintainers know where to look for the threshold declaration when the policy changes.

### Good Names Convey Role and Scope

Compare these names:

| Unclear name | Clearer name | Why |
| --- | --- | --- |
| `MAX` | `MAX_LOGIN_ATTEMPTS` | Identifies what is being limited |
| `TIMEOUT = 3000` | `PAYMENT_TIMEOUT = Duration.ofSeconds(3)` | States the operation and unit |
| `RATE = 10` | `DISCOUNT_PERCENT = 10` | Distinguishes percentage from monetary amount |
| `STATUS = 2` | `PaymentStatus.PAID` | Expresses the business state |
| `TYPE = "E"` | `DeliveryMode.EXPRESS` | Expresses the delivery mode |
| `value == -1` | `result.isEmpty()` when `-1` means “not found” | Expresses absence of a result |

Choose names matching real semantics. For instance, `MAX_RETRIES = 3` typically means **three retries after the first attempt**; whereas `MAX_ATTEMPTS = 3` typically includes the initial attempt. Those two naming choices can reflect different behaviors.

### When Should You Avoid Creating Constants?

Some values are self-evident parts of an operation: `index + 1`, `balance == 0`, `percentage / 100.0`. Naming them merely to avoid digits can make code harder to read:

```java
private static final int ONE = 1;
int nextIndex = index + ONE;
```

`ONE` adds zero meaning. Constants help when **the name communicates a concept or rule**, not when it merely spells out the number.

Likewise, if a threshold varies by store, schedule, or runtime configuration, hardcoding it as `static final` may misrepresent the model. Use clear names for validated configuration or policy components instead:

```java
record ShippingSettings(long freeShippingThresholdVnd,
                        long standardShippingFeeVnd) {
    ShippingSettings {
        if (freeShippingThresholdVnd < 0 || standardShippingFeeVnd < 0) {
            throw new IllegalArgumentException("Negative shipping setting");
        }
    }
}
```

Meaningful names remain essential, yet the **source of the value** can be validated configuration rather than a compile-time constant.

## 3. Magic Strings: A String Might Be Data or an Encoded State

Consider this example:

```java
if ("P".equals(payment.getStatus())) {
    showPendingMessage();
} else if ("D".equals(payment.getStatus())) {
    showPaidMessage();
}
```

`"P"` and `"D"` are codes in some interface, yet looking only at usage sites gives no certainty about what they mean. A typo `"d"` instead of `"D"` still compiles, and renaming a status requires hunting down every matching string literal.

If the set of states is finite and managed by the application, it can be modeled as an `enum`:

```java
enum PaymentStatus {
    PENDING,
    PAID,
    FAILED
}
```

In the domain layer:

```java
void showMessage(PaymentStatus status) {
    switch (status) {
        case PENDING -> showPendingMessage();
        case PAID -> showPaidMessage();
        case FAILED -> showFailedMessage();
    }
}
```

This snippet uses Java 17 syntax. Each value is a **named status**; the compiler checks type correctness. `PaymentStatus.PAID` is far clearer than an arbitrary string.

### Translate External Codes at the Boundary

Suppose an external API truly specifies `"P"` for pending, `"D"` for paid, and `"F"` for failed. You cannot change the external protocol just to match internal names. Instead, translate codes once at the boundary:

```java
enum PaymentStatus {
    PENDING("P"),
    PAID("D"),
    FAILED("F");

    private final String externalCode;

    PaymentStatus(String externalCode) {
        this.externalCode = externalCode;
    }

    static PaymentStatus fromExternalCode(String code) {
        for (PaymentStatus status : values()) {
            if (status.externalCode.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Unknown payment status: " + code);
    }
}
```

Translating right in the adapter layer spares the rest of the program from remembering `"P"`, `"D"`, and `"F"`. When the external API adds a new status, the conversion boundary is the clear place to evaluate whether the model and business logic must be updated.

The example above rejects unknown codes. In a real application where an API may introduce new codes without prior notice, the policy might be to record an `UNKNOWN` status and defer processing. **Never default unknown codes to `PAID` or `FAILED` without a corresponding business rule.**

### When Raw Strings Still Make Sense

Free-form strings such as a customer name, order note, or search query are **not** magic strings simply because their type is `String`. Do not create an `enum` for data without a fixed set of values.

Standard protocol strings can also remain as-is right at technical boundaries when the library and context already make them clear. The goal is clarifying domain concepts, not eliminating every string literal.

## 4. Booleans: Clear in Conditions, Ambiguous as Arguments

This line looks concise:

```java
orderService.create(order, true, false);
```

Without parameter names at the call site, readers have no idea what `true` and `false` mean. They could mean reserving inventory, sending email, or enabling dry-run mode. Swapping the two arguments still compiles cleanly.

**The simplest approach** is naming methods after use cases if two distinct behaviors genuinely exist:

```java
orderService.createAndNotify(order);
orderService.createWithoutNotification(order);
```

If there are multiple options of the same kind passed across layers, an `enum` can be clearer:

```java
enum NotificationMode {
    SEND,
    SKIP
}

void create(Order order, NotificationMode mode) {
    // ...
}
```

Then at the call site:

```java
orderService.create(order, NotificationMode.SEND);
```

This is purely illustrative; do not create enums when a boolean already reads clearly at its site of use, such as `if (isArchived)`. If a method has two or three independent boolean flags, reconsider the interface rather than defining constants `TRUE` and `FALSE`.

**Note:** A pair of flags can represent invalid combinations. For example, both `isPaid` and `isRefunded` being `true` causes confusion if the domain forbids it. For mutually exclusive states, a `PaymentState` enum protects the model better than two booleans.

## 5. Sentinel Values Like -1, 0, and null: Making “Absence” Explicit

A value like `-1` often carries an implicit meaning of “not found” or “not yet processed”:

```java
int customerLevel = findCustomerLevel(customerId);

if (customerLevel != -1) {
    applyBenefits(customerLevel);
}
```

The issue here is that the method returns **two kinds of information** through one integer: either a customer tier, or no result. Readers must know the method's `-1` convention.

When “absent” is a normal case, an optional type makes that explicit:

```java
import java.util.OptionalInt;

OptionalInt customerLevel = findCustomerLevel(customerId);

if (customerLevel.isPresent()) {
    applyBenefits(customerLevel.getAsInt());
}
```

`OptionalInt` surfaces the possible absence right in the method signature. In the example, `getAsInt()` is called after `isPresent()`, so it will not throw on empty.

You can use `Optional<T>` for objects, or a richer domain result when callers must distinguish “not found”, “rejected”, “insufficient permission”, and “system error”. Those cases should not all collapse into `Optional.empty()` if callers must react differently.

Not every `-1` needs replacing. For example, Java's `String.indexOf` uses `-1` under a standard, documented contract; when used directly in a short condition, Java readers understand it right away. Decide based on **context and implicit knowledge required**, not a blanket ban on a literal.

### `null` Differs from Empty or Default Values

`null` might mean unknown, not loaded, not applicable, or corrupt data. Replacing `null` with `""`, `0`, or `false` without defining semantics may simply disguise the ambiguity.

For instance, a discount of `0` may be a valid zero-dong discount, whereas “discount not yet computed” is a different state. If the two cases trigger different business behaviors, model them differently instead of overloading `0`.

## 6. When Variable Names Alone Are Not Enough: Use Domain Types

Naming parameters `orderId`, `userId`, and `totalVnd` helps readers, yet when all are `String` or `long`, the compiler cannot stop callers from swapping them:

```java
void cancelOrder(String orderId, String userId) {
    // ...
}

// Still compiles even when arguments are swapped:
cancelOrder(userId, orderId);
```

If this mix-up carries real risk and the data type appears broadly across the system, creating explicit **value objects** can help.

### Modeling Identifiers with `record`

```java
record OrderId(String value) {
    OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order ID must not be blank");
        }
    }
}

record UserId(String value) {
    UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("User ID must not be blank");
        }
    }
}

final class OrderService {
    void cancelOrder(OrderId orderId, UserId userId) {
        // Check authorization and cancel the order per business rules.
    }
}
```

Now `cancelOrder(new UserId("u1"), new OrderId("o1"))` **fails to compile** because the type order is wrong. A Java 17 `record` auto-generates accessors, `equals`, `hashCode`, and `toString` from its components; the compact constructor enforces input invariants.

Dedicated types help by:

- **Catching mix-ups at compile time:** `OrderId` is not `UserId`.
- **Centralizing invariants:** non-blank validation lives in one place.
- **Clarifying APIs:** signatures state directly which kind of identifier a method expects.
- **Reusing expression:** every component working with that ID shares a consistent contract.

The trade-off is extra types and conversion at JSON, database, URL, or framework boundaries. In small, low-risk code, `String orderId` can still be clear enough.

### Modeling Money and Units

Two identical integers might represent dong, cents, dollars, reward points, weight, or time. When units strongly affect correctness, variable names alone may not suffice:

```java
record MoneyVnd(long amount) {
    MoneyVnd {
        if (amount < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }

    MoneyVnd add(MoneyVnd other) {
        return new MoneyVnd(Math.addExact(amount, other.amount()));
    }
}
```

`add` takes `MoneyVnd` specifically and uses `Math.addExact` to catch overflow instead of producing a silent wraparound bug. Negative values are rejected by this type's invariant. **This model is for non-negative amounts** and should not be used verbatim where refunds, negative adjustments, or multiple currencies are needed; in those cases, design the model to match the domain.

Even with `record`, a solid domain model must still clarify rules such as rounding, maximum limits, or currency conversion. Strong types alone do not guarantee every monetary calculation is right.

### Use Built-in Library Types When They Already Express Meaning

There is no need to write a custom `TimeoutMilliseconds` type when the standard library already provides one:

```java
import java.time.Duration;

private static final Duration PAYMENT_TIMEOUT =
        Duration.ofSeconds(3);
```

`Duration` represents a time span and provides matching operations. It prevents confusing `3000` milliseconds with `3000` seconds. Similarly, consider `LocalDate` for dates, `Instant` for timestamps, `URI` for resource addresses, or `UUID` for UUID identifiers where appropriate. Choose types matching true semantics: `LocalDate` carries no time zone, and `Instant` does not encode local business calendars on its own.

## 7. When Multiple States Require Distinct Behavior

Suppose a system calculates shipping:

```java
if (shippingType == 1) {
    fee = 25_000;
} else if (shippingType == 2) {
    fee = 45_000;
} else {
    fee = 0;
}
```

The `else` branch turns every unrecognized type into a 0 fee, which could cause the storefront to undercharge. Replacing numeric codes with an enum expresses the supported options:

```java
enum DeliveryMode {
    STANDARD,
    EXPRESS
}

final class ShippingFeeCalculator {
    long calculateVnd(DeliveryMode mode) {
        if (mode == null) {
            throw new IllegalArgumentException("Delivery mode is required");
        }

        return switch (mode) {
            case STANDARD -> 25_000L;
            case EXPRESS -> 45_000L;
        };
    }
}
```

The `switch` expression has no `default` branch in this example. Because `DeliveryMode` currently has two constants, the Java 17 compiler checks exhaustiveness across cases. If `SAME_DAY` is added later, this `switch` must be updated to cover the new value.

Do not add `default -> 0` just “so it compiles” without understanding the new state's semantics. In business logic, that can quietly charge the wrong fee.

However, **an enum solves naming and constraining the option set**, not necessarily separating complex algorithms. If delivery modes grow long formulas, separate dependencies, and independent change rates, consider separating fee policies into dedicated components. Avoid stuffing hundreds of lines of logic into an enum solely because enum constants can have methods.

## 8. Distinguish Representation, Policy, and Configuration

A raw value typically serves one of three roles:

| Role | Example | Expressive approach to consider |
| --- | --- | --- |
| Protocol representation | External API returns `"D"` | Map to `PaymentStatus.PAID` at the boundary |
| Fixed business rule in current release | Free-shipping threshold 500,000 VND | Clearly named constant or policy parameter |
| Environment/tenant-specific config | Timeout 3s in env A, 5s in env B | Named, typed, validated configuration |

A common design mistake is mixing these roles. For example, an external protocol code `"D"` should not leak across internal business logic. Conversely, `PAYMENT_TIMEOUT`, even though named, might still need to come from environment configuration.

Ask:

1. What **meaning** does the value carry, and in what **unit** is it measured?
2. Who owns the definition: the application, an external partner, or operators?
3. Does it have a finite set of options?
4. Does it have invariants or operations to protect?
5. If the value changes, how many places need updates and what must be re-tested?

The answers point toward the lightest solution that still expresses the meaning clearly.

## 9. Signals for Choosing the Right Level of Expression

Think of the options as a spectrum:

```text
Literal with clear context
       |
       v
Named variable/constant explaining rule and unit
       |
       v
Enum for a finite set of states/types
       |
       v
Value object/record for concepts with their own invariants
       |
       v
Domain model with states, transitions, and behaviors
```

This is **not a mandatory progression**. If standard `Duration` already solves the problem, do not wrap it in another record. If external statuses change unpredictably, forcing everything into a rigid enum can make integration harder.

A quick assessment matrix:

| Code smell | Often suitable improvement | When to weigh further |
| --- | --- | --- |
| `retryCount < 3`, where 3 is a rule | `MAX_ATTEMPTS` or `MAX_RETRIES` per exact semantics | Use config if retry limit varies by environment |
| `status.equals("P")` in many places | Enum/state type mapped at boundary | Define unknown-code handling if partners expand codes |
| `send(order, true, false)` | Clear method names or mode enum | Redesign API if multiple flags accumulate |
| `amount == -1` meaning “not computed” | Optional type or explicit state | Do not use `-1` as a sentinel if `-1` is valid data |
| Two `String` params easily swapped | Records like `UserId`, `OrderId` | Parameter names may suffice for tiny, low-risk APIs |
| `3000` could be ms or seconds | `Duration.ofSeconds(3)` | Ensure libraries receive the right unit when called |
| Enum holding long per-case logic | Separate policies or domain components | Do not abstract if variants stay short and stable |

The rule of thumb is **surface meaning and constraints first; add structure when it reduces real risk or cost of change**.

## 10. A Controlled Refactoring Example

Suppose legacy code looks like this:

```java
boolean canRetry(String status, int count, long lastRequestTime) {
    return "T".equals(status)
            && count < 3
            && System.currentTimeMillis() - lastRequestTime > 1000;
}
```

Three pieces of implicit knowledge are hidden:

- `"T"` means a retryable state.
- `3` is the maximum attempt count (confirm whether it includes the first attempt).
- `1000` is the wait interval in milliseconds.

First confirm the business rules and protect the outcome with tests; then express names and units accurately:

```java
import java.time.Duration;
import java.time.Instant;

enum RequestState {
    RETRYABLE,
    COMPLETED,
    REJECTED
}

final class RetryPolicy {
    private static final int MAX_ATTEMPTS = 3;
    private static final Duration MIN_RETRY_INTERVAL =
            Duration.ofSeconds(1);

    boolean canRetry(RequestState state, int attempts,
                     Instant lastAttempt, Instant now) {
        if (state == null || lastAttempt == null || now == null) {
            throw new IllegalArgumentException("Missing retry input");
        }
        if (attempts < 0) {
            throw new IllegalArgumentException("Invalid attempt count");
        }

        Duration elapsed = Duration.between(lastAttempt, now);
        return state == RequestState.RETRYABLE
                && attempts < MAX_ATTEMPTS
                && elapsed.compareTo(MIN_RETRY_INTERVAL) > 0;
    }
}
```

Improvements in the new version:

- `RequestState.RETRYABLE` states clearly which state allows retrying.
- `MAX_ATTEMPTS` expresses attempts including the first one, **assuming that is the confirmed rule**.
- `Duration` and `Instant` replace raw, unitless millisecond numbers.
- Passing `now` makes time-based tests deterministic rather than tied to wall-clock execution time.
- Key inputs are validated instead of silently accepting `null` or negative counts.

Watch the boundary carefully: the old code only allowed retry after **more than** 1000 ms (`> 1000`). Accidentally writing the following condition in the new code would allow retrying at **exactly** one second (`>= 1 second`), changing behavior:

```java
boolean intervalElapsed = !now.isBefore(lastAttempt.plus(MIN_RETRY_INTERVAL));
```

That is why the refactored version uses `elapsed.compareTo(MIN_RETRY_INTERVAL) > 0`. Also, migrating from `System.currentTimeMillis()` to `Instant` requires checking clock sources, precision, and how `lastAttempt` is stored. The lesson from this subtle difference is that **good names and models are not enough: comparisons, units, and boundaries must be verified with tests**.

### Safe Refactoring Steps

1. **Document current understanding:** what `"T"` means, how `3` counts, what unit `1000` uses, and how negative or `null` inputs behave.
2. **Write characterization tests:** check valid and invalid states, 2 vs. 3 attempts, and before/at/after one second.
3. **Introduce the smallest name or model:** constant, enum, `Duration`, or value object matching exact semantics.
4. **Convert at boundaries:** keep reading external codes in, while internal rules use meaningful types.
5. **Update call sites and retire old representations:** avoid mixing raw literals and new constants simultaneously.
6. **Re-run tests and review behavior:** if you intend to change policy, mark that as a separate functional change.

Refactoring should usually proceed incrementally. Replacing raw literals with named constants alone can substantially cut reading effort before considering enums or records at the API boundary.

## 11. Pitfalls When “Cleaning Up” Obscure Values

**Choosing names that add no meaning.** `VALUE_1`, `MAX_VALUE`, or `STATUS_A` merely replace digits with different words. Names must state what the literal cannot say on its own.

**Turning every literal into a constant.** `ZERO`, `ONE`, or `EMPTY_STRING` often force readers to jump to declarations without adding information. Name values only when a concept stands behind them.

**Hardcoding configuration in source constants.** `static final` fits fixed rules in the running version, not thresholds tuned independently per customer or environment. Respect who owns the value.

**Using enums while ignoring unrecognized external codes.** When integrating external feeds, unknown codes need a defined policy. Forcing them into an existing domain state can corrupt behavior.

**Creating excessive wrapper layers.** `OrderId` helps if it prevents parameter mix-ups and centralizes validation. A multi-layer chain like `StringValue` → `TextValue` → `OrderIdValue` without distinct invariants makes code harder to follow.

**Hiding unit information.** `amount`, `distance`, and `time` are incomplete names. Use proper names and types; when interfacing with integer-based libraries, convert units accurately.

**Accidental semantic drift during refactoring.** Differences between `<` and `<=`, “retries” and “total attempts”, or `null` and `0` cause boundary bugs. Tests must guard these edges.

**Using default values to swallow invalid data.** A `parseStatus` returning `PAID` on an invalid code looks convenient yet introduces severe risk. Defaults must have business justification, not merely hide exceptions.

## 12. Applied Scenarios

### Scenario A: Discount Policy

A system contains this statement:

```java
if (total >= 1_000_000) {
    discount = total * 15 / 100;
}
```

Determine: who manages the threshold and rate? What unit do `total` and `discount` use? Is integer division intentionally rounding down? You can define `DISCOUNT_THRESHOLD_VND` and `DISCOUNT_PERCENT`, or introduce a discount policy if multiple customer tiers exist. Never change rounding behavior merely because you renamed variables.

### Scenario B: User Permissions

An API returns permission strings `"A"`, `"E"`, and `"V"`, while internal code repeats string comparisons everywhere. Identify where to map external codes into named roles and where to check domain permissions. If permissions are combinations of independent capabilities, a single role enum may fall short; a permission set or richer authorization model may be needed.

### Scenario C: Sending Notifications

A call reads `send(message, true, false, true)`. Analyze what each flag decides. If invalid combinations exist, propose use-case-specific APIs or a validated options object; if only two short behaviors exist, clear method names may suffice.

### Scenario D: “No Data”

`lookupPrice(productId)` returns `-1` if no price is set, `0` for complimentary items, and a positive number when priced. Choose a representation letting callers distinguish all three cases. `OptionalLong` can express “no price” while keeping `0` valid; if a price can also be “under verification”, a richer status type is needed.

For each scenario, simulate a requirement change: adding a state, changing a unit, adjusting a threshold, or adding a delivery channel. Observe whether your chosen names and data types make locating edits easier, reduce impact, and simplify testing.

## 13. Key Takeaways

Replacing obscure values means turning **meaning inside the author's head** into **meaning visible and enforceable in source code**:

- Use raw literals directly when context already explains everything and no hidden rule exists.
- Use named variables or constants when a value represents a threshold, limit, or business rule.
- Use enums for a finite set of distinct options, paired with an explicit policy for external codes.
- Use standard library types like `Duration` or value objects when units, invariants, or argument mix-ups merit type protection.
- Distinguish fixed values from configuration, and separate “absent”, “unknown”, and “invalid” from valid values.
- Test boundaries, units, and behavioral equivalence whenever adopting a new representation.

Readable code helps maintainers understand **why a value is there, what it means, and what changing it will affect**. One accurate name or small, context-appropriate model prevents bugs more effectively than many layers of uninformative abstraction.
