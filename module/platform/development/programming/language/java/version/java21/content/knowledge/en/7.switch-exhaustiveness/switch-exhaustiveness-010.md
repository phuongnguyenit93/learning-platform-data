# Choosing between compile-time exhaustiveness and a business fallback branch

When writing a `switch` in Java 21, you should clearly decide whether the program ought to handle every case allowed by the data type explicitly or provide a fallback branch for unknown values. For a closed data domain such as an `enum` or a `sealed` hierarchy, letting the compiler check exhaustiveness helps catch new cases immediately on recompilation. For open data coming from external protocols, configurations, or systems, a `default` branch can be a necessary business rule to reject, log, or route unrecognized cases for manual handling.

These two choices serve different goals. Compile-time exhaustiveness protects the known domain model; a fallback branch defines behavior when encountering values outside the handled cases. Do not add `default` just to silence compiler errors if the appearance of a new state genuinely warrants developer review.

## 1. Exhaustiveness of `switch` in Java 21

A switch block is called *exhaustive* when every value within the selector type's domain has at least one matching `case` label. Java 21 enforces this requirement on:

- Every `switch` expression. The expression must produce a value or terminate by throwing an exception on every possible branch.
- Enhanced `switch` statements. These are switch statements that use patterns or a `null` label, or have a selector type outside the primitive/wrapper integer types, `String`, and `enum` supported by traditional switch statements.

Traditional switch statements using only `case` constants with a compatible integer, `String`, or `enum` selector retain non-exhaustive behavior for legacy source compatibility. If no label matches and the selector is non-null, the statement can complete normally without running any branch. For new code requiring exhaustiveness checks, prefer switch expressions or enhanced switch statements.

Example of a non-exhaustive switch expression:

```java
static int classify(Object value) {
    return switch (value) {
        case String text -> text.length();
        case Integer number -> number;
        // Compile error: Object can still be many other types.
    };
}
```

Adding a `default` branch makes the switch expression exhaustive:

```java
static int classify(Object value) {
    return switch (value) {
        case String text -> text.length();
        case Integer number -> number;
        default -> 0;
    };
}
```

In this example, `default` covers every other value not handled by the preceding patterns. However, `null` still needs separate consideration: `default` does not match a `null` selector.

## 2. When the data domain is closed, let the compiler catch new cases

### Enum: list every constant, without `default`

An enum is a finite set of declared constants. A switch expression can be determined by the compiler to be exhaustive when all enum constants are handled:

```java
enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}

static String describe(OrderStatus status) {
    return switch (status) {
        case CREATED -> "Order newly created";
        case PAID -> "Paid";
        case CANCELLED -> "Cancelled";
    };
}
```

No `default` is needed because the compiler knows those three constants are all enum values declared in the version being compiled. If `REFUNDED` is later added to `OrderStatus` and the class containing `describe` is recompiled, the compiler reports that the switch expression is not exhaustive. The developer must decide what `REFUNDED` means before the build succeeds.

This is the right choice when every state is part of the application's business responsibility and new states must be reviewed during code review. A `default` such as `default -> "Unknown"` would mask this compile-time signal.

### Sealed hierarchy: cover every permitted subtype

A `sealed` class or interface restricts which subclasses may implement or extend it. The compiler can use the list of permitted subtypes to determine whether a `switch` handles the entire type domain.

```java
sealed interface Payment permits CardPayment, CashPayment { }

record CardPayment(String transactionId) implements Payment { }
record CashPayment(long receivedAmount) implements Payment { }

static String describe(Payment payment) {
    return switch (payment) {
        case CardPayment card -> "Card: " + card.transactionId();
        case CashPayment cash -> "Cash: " + cash.receivedAmount();
    };
}
```

The switch expression above is exhaustive because `CardPayment` and `CashPayment` are all permitted subtypes of `Payment`. If `BankTransfer` is added to the `permits` clause, upon recompilation the compiler requires adding handling for `BankTransfer`.

An enhanced switch statement can also leverage sealed hierarchy exhaustiveness:

```java
static void audit(Payment payment) {
    switch (payment) {
        case CardPayment card ->
            System.out.println("Card transaction: " + card.transactionId());
        case CashPayment cash ->
            System.out.println("Cash: " + cash.receivedAmount());
    }
}
```

Because the labels are type patterns, this is an enhanced switch statement and must be exhaustive. Adding a new subtype without adding a corresponding branch prevents the source code from compiling.

### Exhaustiveness can be checked without `default`

The compiler can determine exhaustiveness from known cases, most commonly:

| Selector type | How exhaustiveness is proven |
|---|---|
| `enum` | Labels exist for all enum constants |
| `sealed` class/interface | Patterns cover all permitted subtypes that can belong to the selector type |
| Record | Record patterns cover the record type and corresponding components |
| Open types such as `Object` or `String` | Usually needs `default` because there is no finite set of subtypes/constants to enumerate |

For sealed generic hierarchies, the compiler also takes the selector's type arguments into account. A permitted subtype that cannot have a type parameterization compatible with the selector may not need its own branch. Thus, do not deduce the list of required branches solely from class names in `permits`; rely on the compiler's check and JLS type coverage rules.

## 3. When should you have a business fallback branch?

A fallback branch makes sense when the input domain can evolve independently of the code being compiled, or when business rules clearly define how to handle unrecognized data. For example:

- Reading status codes from an API or message broker managed by another system.
- Reading configuration that may be deployed new before the application is upgraded.
- Handling events that may be added by another service version.
- Routing unsupported cases to a review queue, logging/recording metrics, or returning an intentional error.

In these scenarios, `default` is a handling policy, not merely a way to make the `switch` compile. The fallback branch needs clear and safe behavior.

Example of an application receiving payment status codes from an external protocol:

```java
enum PaymentStatus {
    CREATED,
    PAID,
    DECLINED
}

enum Decision {
    CONTINUE,
    COMPLETE,
    RETRY,
    MANUAL_REVIEW
}

static Decision decide(PaymentStatus status) {
    return switch (status) {
        case CREATED -> Decision.CONTINUE;
        case PAID -> Decision.COMPLETE;
        case DECLINED -> Decision.RETRY;
        default -> Decision.MANUAL_REVIEW;
    };
}
```

The `default` branch expresses a policy: statuses not recognized by the application must be routed to review. If the runtime enum library adds a constant, the fallback branch can still receive that value. Conversely, if a constant is added to the enum and the source code is recompiled, the compiler will not require the developer to write a separate branch for the new constant.

If you want to distinguish invalid data from a valid but unsupported status, you can reject it explicitly:

```java
static Decision decide(PaymentStatus status) {
    return switch (status) {
        case CREATED -> Decision.CONTINUE;
        case PAID -> Decision.COMPLETE;
        case DECLINED -> Decision.RETRY;
        default -> throw new IllegalArgumentException(
                "Unsupported payment status: " + status);
    };
}
```

This `default` branch is not a branch that silently ignores data. It produces observable, testable rejection behavior. If `PaymentStatus` is a closed domain managed by the application itself, consider removing `default` so the next added status becomes a compile-time code update requirement.

### String-based protocol data

If input arrives from JSON, HTTP, or external messages, you can keep the wire-format code as a `String` and map it to an internal model. Since `String` has infinitely many values, the switch expression needs a fallback branch:

```java
static Decision fromWireStatus(String code) {
    return switch (code) {
        case "created" -> Decision.CONTINUE;
        case "paid" -> Decision.COMPLETE;
        case "declined" -> Decision.RETRY;
        case null -> throw new IllegalArgumentException("Missing status");
        default -> Decision.MANUAL_REVIEW;
    };
}
```

Here, an unknown status code is an expected scenario under the integration contract, so `default` is part of the business logic. The `null` branch is separated so missing data is not confused with a new unsupported code.

If both `null` and any unknown value must share the exact same behavior, Java 21 allows writing `case null, default`:

```java
static Decision fromWireStatus(String code) {
    return switch (code) {
        case "created" -> Decision.CONTINUE;
        case "paid" -> Decision.COMPLETE;
        case "declined" -> Decision.RETRY;
        case null, default -> Decision.MANUAL_REVIEW;
    };
}
```

Combine the two cases only when business requirements truly want them handled identically. In many systems, `null` is a data error while an unknown code is a version-compatibility scenario; separating them makes logs, metrics, and responses more accurate.

## 4. `default` changes how domain model changes are detected

Compare two ways of writing a switch with an enum:

```java
// A. Without default: the compiler forces handling each known constant.
static String label(OrderStatus status) {
    return switch (status) {
        case CREATED -> "Created";
        case PAID -> "Paid";
        case CANCELLED -> "Cancelled";
    };
}
```

```java
// B. With default: accepts any other constant under a fallback policy.
static String label(OrderStatus status) {
    return switch (status) {
        case CREATED -> "Created";
        case PAID -> "Paid";
        case CANCELLED -> "Cancelled";
        default -> "Other status";
    };
}
```

| Criterion | Without `default` | With `default` |
|---|---|---|
| Adding an enum constant and recompiling | Compiler requires handling the new constant | New constant enters the fallback branch |
| Adding a permitted subtype to a sealed hierarchy and recompiling | Compiler requires adding a pattern | New subtype enters the fallback branch |
| Open/unforeseen data | Requires an appropriate input model and explicit handling branch | Can handle unrecognized values |
| Ability to catch missing business logic during development | Higher for closed type domains | Lower because the fallback branch masks new cases |
| Responsibility of code | Enumerate each known case | Define policy for the remainder |

For sealed hierarchies, the effect is similar: adding a permitted subtype and recompiling a `switch` without `default` produces a compile-time error if the new subtype is not covered. With `default`, the compiler considers the `switch` exhaustive and does not require a separate branch.

Therefore, treat `default` as a decision about how the data model evolves. If every new subtype needs its own algorithm or business decision, omit `default`. If the system must keep operating when receiving new values and already has a safe fallback policy, keep `default`.

## 5. `when` guards do not prove exhaustiveness by themselves

A guarded pattern matches only when both the pattern and the `when` condition are true. Because a guard can evaluate to false, the compiler does not use an ordinary guarded pattern to prove that an entire type is covered.

The following example is not exhaustive even though `Shape` has only two permitted subtypes:

```java
sealed interface Shape permits Circle, Rectangle { }
record Circle(double radius) implements Shape { }
record Rectangle(double width, double height) implements Shape { }

static double area(Shape shape) {
    return switch (shape) {
        case Circle circle when circle.radius() > 0 ->
            Math.PI * circle.radius() * circle.radius();
        case Rectangle rectangle
                when rectangle.width() > 0 && rectangle.height() > 0 ->
            rectangle.width() * rectangle.height();
        // Compile error: guards can be false.
    };
}
```

There are two ways to handle this exhaustively. The first is to place conditional logic inside an unguarded pattern branch:

```java
static double area(Shape shape) {
    return switch (shape) {
        case Circle circle -> circle.radius() > 0
                ? Math.PI * circle.radius() * circle.radius()
                : 0;
        case Rectangle rectangle ->
                rectangle.width() > 0 && rectangle.height() > 0
                        ? rectangle.width() * rectangle.height()
                        : 0;
    };
}
```

The second is to keep the guard for the primary case and add an unguarded pattern for the same subtype to handle the remainder. Choose the fallback result according to domain rules, such as returning area 0, throwing an exception, or flagging invalid data.

## 6. Null is a separate case

In Java 21, `default` does not match a `null` selector. If the selector is `null` and the `switch` has no `case null` label, Java throws `NullPointerException`, even if the `switch` already has `default`.

```java
static String describe(String value) {
    return switch (value) {
        case "java" -> "Java";
        default -> "Another value";
    };
}
```

Calling `describe(null)` throws `NullPointerException`. If `null` has business meaning, express it explicitly:

```java
static String describe(String value) {
    return switch (value) {
        case "java" -> "Java";
        case null -> "No value";
        default -> "Another value";
    };
}
```

When a `switch` needs to cover `null` and all remaining values with the same policy, use `case null, default`. Do not write `case null, String text`; Java 21 permits combining the `null` label only with `default` within a single case label.

## 7. Exhaustive at compile time can still fail to match at runtime

Exhaustiveness proven by the compiler is based on the types and subtypes/constants visible at compile time. When components are compiled separately and type versions change, the runtime may encounter a value unknown to the old `switch`.

For example: one module declares a sealed interface `Payment` with two subtypes `CardPayment` and `CashPayment`. Another module compiles a switch expression without `default` based on those two subtypes. Later, the module declaring `Payment` adds `BankTransfer`, while the module containing the `switch` still runs old bytecode. If a `BankTransfer` enters the `switch`, no branch matches and Java 21 can throw `MatchException`.

This can also happen when an enum changes its set of constants between the switch's compile time and runtime, or when a nested record pattern is considered type-exhaustive yet the actual component is `null`. Therefore:

- When changing an enum or sealed hierarchy, recompile dependent modules that contain exhaustive switches.
- If the application must stay compatible with library or service versions that evolve independently, consider `default` with defined fallback behavior.
- Do not treat `MatchException` as business handling for a new state. It signals that a `switch` was exhaustive according to compile-time information but found no matching label at runtime.
- Check `null` on the selector and nested components if the data model permits `null`.

`MatchException` is a Java 21 exception type, not a preview API. It can occur when a switch expression or enhanced switch statement was determined exhaustive at compile time but finds no matching label at runtime.

## 8. Choosing a style by data domain

| Context | Style to consider | Reason |
|---|---|---|
| Internal enum managed by the same application | Switch expression listing every constant, no `default` | Adding a constant creates a handling requirement on recompilation |
| Sealed hierarchy representing business variants | Pattern switch listing every permitted subtype, no `default` | Adding a subtype forces updating handling logic |
| Protocol data where new codes may be added | `default` mapping to unknown/review status or rejecting | Service still has a policy for unrecognized codes |
| Selector may be `null` and `null` needs handling | Separate `case null` or `case null, default` | `null` is not covered by `default` alone |
| Guarded pattern may evaluate to false | Add an unguarded pattern or `default` per business rules | Guards do not prove type coverage |
| Sealed/enum changes across independently deployed modules | Consider fallback and version/recompile management | Prevents old bytecode from encountering new values without a policy |

Some practical principles:

1. Prefer switch expressions when transforming an enum or sealed-type value into a result; the compiler forces every branch to return a result or throw an exception.
2. For closed type domains, do not add `default` just to avoid updating the `switch` when the model changes.
3. For open input domains, write `default` as a business rule: log, increment metrics, route to review, return an unknown status, or reject explicitly.
4. Handle `null` separately if `null` can occur and means something different from an unknown value.
5. Do not rely on `when` guards to prove a `switch` covers a subtype.
6. When upgrading an enum or sealed hierarchy version, recompile modules with exhaustive switches and run integration tests against the new type version.

## Official references

- [Oracle Java SE 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
- [Java Language Specification, Java SE 21 — Exhaustive Switch Blocks (Section 14.11.1.1)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1.1)
- [Java Language Specification, Java SE 21 — The Switch Block of a switch Statement (Section 14.11.2)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.2)
- [Java Language Specification, Java SE 21 — Switch Expressions (Section 15.28)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28)
- [Java SE 21 API — MatchException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/MatchException.html)
- [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
