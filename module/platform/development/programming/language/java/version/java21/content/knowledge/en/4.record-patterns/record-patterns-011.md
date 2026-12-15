# Handling `MatchException` When Matching Does Not Complete Normally

In Java 21, pattern matching can end in two different ways: a value fails to match a pattern normally, or the matching process is interrupted by an error. The second case can raise `MatchException`. In addition, a `switch` that the compiler determined to be exhaustive can still encounter `MatchException` if the actual runtime types differ from those used during compilation.

This article explains those situations, how to distinguish `MatchException` from a normal pattern mismatch, and how to handle the error at the right application boundary. The examples use Record Patterns and Pattern Matching for `switch`, which became standard features in Java 21; no preview flags are needed.

## 1. What Is `MatchException`?

`java.lang.MatchException` is a `final` class extending `RuntimeException`, added in Java 21. It indicates an unexpected failure during pattern matching.

There are two main categories of situations:

- A record pattern needs to invoke an accessor to retrieve a component value, and the accessor throws an exception. Java terminates the matching process with `MatchException` and sets the original exception in `getCause()`.
- An enhanced `switch` or `switch` expression was considered exhaustive at compile time, yet at runtime no case label applies to the input value. This can happen when data types change after the class containing the `switch` was compiled, or when nested patterns fail to match the actual runtime data.

Not every failed pattern match throws `MatchException`. If an object has the wrong type, or a component fails to satisfy a pattern, matching can simply return a non-match so the program evaluates the next branch. `MatchException` is reserved for interrupted matching or an exhaustive `switch` finding no matching branch at runtime.

## 2. Record Accessor Throwing an Exception

When Java tests a record pattern, the runtime calls the corresponding accessor for each record component to obtain its value. For example, the pattern `SensorReading(int celsius)` must invoke `celsius()` on the `SensorReading` instance.

An accessor can be written explicitly in the record. If that accessor throws an exception, matching completes abruptly and Java throws `MatchException`. The original exception is preserved in `cause`.

~~~java
record SensorReading(int celsius) {
    public int celsius() {
        if (celsius < -273) {
            throw new IllegalStateException("Value below valid limit");
        }
        return celsius;
    }
}

static String describe(Object value) {
    return switch (value) {
        case SensorReading(int celsius) -> celsius + " °C";
        default -> "Not a SensorReading";
    };
}
~~~

When calling `describe(new SensorReading(-300))`, Java must call `celsius()` to retrieve the component. The accessor throws `IllegalStateException`, so the call to `describe` terminates with `MatchException` whose cause is `IllegalStateException`.

The `default` branch cannot handle this error. `default` is considered only when case label resolution completes normally and no pattern matches. If an accessor throws an exception while Java is testing a record pattern, case selection has completed abruptly; Java does not continue trying `default`.

This rule also applies when a record pattern is used in `instanceof`. A regular `instanceof` check can return `false`, whereas if a record pattern's accessor throws an exception, the evaluation can end with `MatchException`.

## 3. Exhaustive Switch Finding No Branch at Runtime

Java 21 lets the compiler determine exhaustiveness of a pattern switch based on the selector type, pattern branches, and the set of subtypes in a sealed hierarchy. For enums, the compiler can also establish exhaustiveness from the known enum constants.

Example:

~~~java
sealed interface Payment permits Cash, Card {}

record Cash(int amount) implements Payment {}
record Card(String lastFour) implements Payment {}

static String describe(Payment payment) {
    return switch (payment) {
        case Cash(int amount) -> "Cash: " + amount;
        case Card(String lastFour) -> "Card ending in " + lastFour;
    };
}
~~~

At compile time, the two records `Cash` and `Card` cover all subtypes declared in `Payment`, so the switch expression is exhaustive and requires no `default`.

Suppose a new library version adds `BankTransfer` to the sealed hierarchy:

~~~java
sealed interface Payment permits Cash, Card, BankTransfer {}

record Cash(int amount) implements Payment {}
record Card(String lastFour) implements Payment {}
record BankTransfer(String reference) implements Payment {}
~~~

If the application recompiles only the library containing `Payment` and `BankTransfer`, while still running the older class containing the `describe` method, a `BankTransfer` instance can enter the switch without matching either compiled branch. Java then throws `MatchException`.

A similar situation can occur when a new constant is added to an enum while the class containing an exhaustive switch expression still runs older bytecode. This is a binary version mismatch between separately compiled classes, not a syntax bug in the pattern switch.

How to handle it:

- When changing a sealed hierarchy or enum, recompile modules that contain switches depending on that type.
- Ensure artifacts are deployed consistently, avoiding pairing a new library with consumers still running stale bytecode.
- If the application must continue running when encountering a new subtype or enum constant, add a `default` branch with clearly defined fallback behavior. In return, the compiler no longer forces switch authors to enumerate every known subtype.

Keep switches exhaustive when you want the compiler to detect data model changes during the build. Use `default` only when accepting unknown future values is an intentional compatibility requirement.

## 4. `null` Inside a Nested Record Pattern

A record pattern does not match a `null` value itself. With a nested record pattern, a component can be `null` even when the compiler has determined that the patterns exhaustively cover all possible subtypes.

Consider this model:

~~~java
sealed interface Delivery permits EmailDelivery, SmsDelivery {}

record EmailDelivery(String address) implements Delivery {}
record SmsDelivery(String number) implements Delivery {}
record Envelope(Delivery delivery) {}

static String route(Envelope envelope) {
    return switch (envelope) {
        case Envelope(EmailDelivery email) -> "Email: " + email.address();
        case Envelope(SmsDelivery sms) -> "SMS: " + sms.number();
    };
}
~~~

The two branches cover the permitted subtypes of `Delivery`. However, if the input is `new Envelope(null)`, the `delivery` component matches neither `EmailDelivery` nor `SmsDelivery`. Because the switch was considered exhaustive at compile time but finds no matching branch at runtime, Java throws `MatchException`.

If `null` is a valid state in the model, handle it explicitly:

~~~java
static String route(Envelope envelope) {
    return switch (envelope) {
        case null -> "Envelope does not exist";
        case Envelope(Delivery delivery) -> {
            if (delivery == null) {
                yield "No delivery method yet";
            }
            yield switch (delivery) {
                case EmailDelivery email -> "Email: " + email.address();
                case SmsDelivery sms -> "SMS: " + sms.number();
            };
        }
    };
}
~~~

In a component pattern position, an unconditional type pattern for the component's exact type (here `Delivery delivery`) can also match `null` when it appears directly in a record pattern. Therefore, the example can extract the component, check `delivery == null`, and only then perform the inner switch.

Distinguish two locations of `null`:

- `envelope == null`: the switch selector is `null`. Without `case null`, Java throws `NullPointerException`.
- `envelope` is non-null but `envelope.delivery() == null`: the outer record pattern can be tested, yet the nested pattern does not match the component. With an exhaustive switch as in the earlier example, Java can throw `MatchException`.

Similarly, with a nested record pattern such as `Customer(Address(var city))`, if `Customer` exists but its `address` component is `null`, the inner nested pattern does not match. If the switch was considered exhaustive by the compiler, this situation can lead to `MatchException`. If `null` is disallowed, validate data when constructing the record; if allowed, create a dedicated handling branch.

## 5. Distinguishing `MatchException` from Other Outcomes

| Situation | Typical Result |
|---|---|
| Value is not of the type pattern's type | Pattern does not match; `instanceof` returns `false` or switch checks the next case |
| A component does not satisfy its component pattern | Record pattern does not match; switch checks the next case |
| A record component's accessor throws an exception | `MatchException`; original exception is in `getCause()` |
| Switch expression or enhanced switch has no matching case for a non-null selector | `MatchException` |
| Switch selector is `null` and there is no `case null` | `NullPointerException` |
| Nested record pattern fails to match because inner component is `null`, while switch is considered exhaustive | Can raise `MatchException` |

This table helps avoid a common mistake: catching `MatchException` for every non-matching pattern. Let normal non-matches follow pattern-matching control flow; handle the exception only when matching genuinely completes abruptly.

## 6. Catching and Handling `MatchException`

Because `MatchException` is an unchecked exception, methods do not need to declare `throws`. Catch it at a boundary with enough context to log, translate the error, or decide whether processing can continue.

~~~java
static String safeDescribe(Object value) {
    try {
        return describe(value);
    } catch (MatchException ex) {
        Throwable cause = ex.getCause();

        if (cause instanceof IllegalStateException) {
            throw new IllegalArgumentException(
                "Unable to read SensorReading component",
                cause
            );
        }

        // Unknown cause: preserve the original error.
        throw ex;
    }
}
~~~

Principles for handling:

- Inspect `getCause()` to find the original exception if the failure originated from an accessor. Do not assume the cause is always non-null, because `MatchException` can also occur when a switch finds no matching branch.
- Preserve the cause when translating into a business-layer exception. This helps trace the root failure.
- Record the stack trace of both `MatchException` and its cause. Under the Java 21 API, when an accessor throws an exception, that exception is not added to `MatchException`'s suppressed list.
- Translate or recover only when you know the cause and have valid fallback behavior. Neither swallow the error silently nor retry blindly.
- Avoid catching overly broad `RuntimeException` if you only intend to handle pattern-matching failures; catching `MatchException` specifically preserves the semantics of other runtime errors.

Do not rely on the message text of `MatchException` for business decisions. Rely on exception type, cause, stack trace, and actual data state.

## 7. Preventing Errors Through Record Design and Build Processes

### Keep accessors simple

Record accessors should usually just return their corresponding component. Avoid putting I/O, database queries, network calls, or state mutations inside accessors. Record patterns can invoke accessors while testing patterns, so an accessor with side effects or external environment dependencies makes matching unpredictable.

If you need to protect data invariants, validate in the canonical constructor:

~~~java
record SensorReading(int celsius) {
    SensorReading {
        if (celsius < -273) {
            throw new IllegalArgumentException("Invalid temperature");
        }
    }
}
~~~

When data is invalid, the error is caught at record construction time. Automatically generated accessors can return components without re-validating or performing work that can fail.

### Define a null policy

If a component is required to have a value, enforce that condition in the constructor, such as using `Objects.requireNonNull`. If `null` carries business meaning, express it in pattern branches or check it before performing nested matching.

Do not rely solely on the compiler accepting a switch as exhaustive to conclude that every runtime data combination is valid. Exhaustiveness of nested patterns can be based on type sets while component data can still contain `null`.

### Keep binaries synchronized when changing models

When adding a subtype to a sealed hierarchy or adding an enum constant, rebuild dependent modules and test the application with the exact set of artifacts to be deployed. If a library and its consumers are released separately, maintain a process for upgrading consumers accordingly.

If compatibility with new values from an independently upgraded library is required, design a `default` branch to handle unknown states and log enough information for the team to update later.

## 8. Diagnostic Checklist

When encountering `MatchException`, check in order:

1. Determine whether the exception occurred at a record pattern or at the end of a switch.
2. Read the stack trace to locate the switch or pattern expression being evaluated.
3. Inspect `getCause()`. If a cause is present, identify which accessor threw the exception and why.
4. If there is no cause, check whether an exhaustive switch is running against an unaccounted subtype, enum constant, or nested `null` value.
5. Compare the version of the class containing the switch against the versions of the sealed hierarchy, enum, and records loaded at runtime.
6. Review the null policy on the selector and each record component.
7. Write tests for failing accessors, null components, and valid subtypes; after changing a hierarchy, rebuild all affected consumers.

## Official References

- [Java SE 21 API: MatchException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/MatchException.html)
- [Java Language Specification 21 — 14.30.2 Pattern Matching](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30.2)
- [Java Language Specification 21 — 14.11.3 Execution of a switch Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.3)
- [Java Language Specification 21 — 15.28.2 Run-Time Evaluation of switch Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28.2)
- [Oracle Java 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
- [JEP 440: Record Patterns](https://openjdk.org/jeps/440)
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441)
