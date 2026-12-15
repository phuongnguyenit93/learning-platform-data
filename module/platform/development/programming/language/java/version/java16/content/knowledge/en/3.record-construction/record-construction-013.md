# Choosing `IllegalArgumentException` vs. `NullPointerException` for Input Contracts

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson guides you in choosing exception types consistently when validating components in a canonical constructor: rejecting null references vs. rejecting non-null values that violate the data contract.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish null inputs from inputs that have a value yet are invalid.
- Choose `NullPointerException` for required components that are null and `IllegalArgumentException` for non-null values violating ranges or relationships.
- Use `Objects.requireNonNull` to check for null before processing data.
- Place validation in the canonical constructor so every creation path is checked.
- Determine when a component is permitted to be null and should not be rejected.
- Preserve specialized exceptions from parsing or conversion APIs when appropriate.
- Write Javadoc and unit tests that clearly express the exception contract.

## 1. Exceptions Are Part of the Constructor Contract

A record does not merely describe data names and types. The canonical constructor also specifies which inputs are accepted to create a valid instance.

Example:

```java
public record Percentage(int value) {
    public Percentage {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException(
                    "value must be between 0 and 100"
            );
        }
    }
}
```

This code clearly defines the valid range of `Percentage`. If a caller passes an out-of-range number, the constructor refuses to create the record and throws `IllegalArgumentException`.

For reference-typed components, also decide whether null is accepted. If a component is required to have a value, the contract should state this clearly and throw an appropriate exception when given null.

Two common situations:

- **Null reference:** the caller failed to supply a needed object for a required component.
- **Non-null but invalid value:** an object was supplied, yet its contents fall outside the valid range or violate business rules.

Separating these two cases helps API users understand the cause of the error and handle it properly on the caller side.

## 2. Use `NullPointerException` When a Required Component Must Not Be Null

In Java, `NullPointerException` is the conventional choice when a required reference argument is passed as null. `Objects.requireNonNull` provides an explicit check and returns the reference itself when non-null.

Example:

```java
import java.util.Objects;

public record UserName(String value) {

    public UserName {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    "value must not be blank"
            );
        }
    }
}
```

There are two distinct checks in the constructor:

1. `Objects.requireNonNull(value, "value")` throws `NullPointerException` if parameter `value` is null.
2. If `value` is non-null yet becomes empty after trimming whitespace, the constructor throws `IllegalArgumentException`.

Reassigning the implicit parameter `value` is valid in a compact constructor. The compiler assigns the final value to the component field after the constructor body completes normally.

Result:

```java
new UserName("  linh  "); // Valid, stores "linh"
new UserName("   ");      // IllegalArgumentException
new UserName(null);       // NullPointerException
```

There is no need to write a manual null check with a generic message if `Objects.requireNonNull` already expresses the condition clearly. If an API chooses `IllegalArgumentException` for null due to compatibility requirements or a custom contract, document that policy explicitly and apply it consistently.

## 3. Use `IllegalArgumentException` When a Non-Null Value Violates Rules

`IllegalArgumentException` fits when a value is supplied yet fails to satisfy the conditions required by the constructor.

Port number example:

```java
public record ServerPort(int value) {

    public ServerPort {
        if (value < 1 || value > 65535) {
            throw new IllegalArgumentException(
                    "port must be between 1 and 65535"
            );
        }
    }
}
```

Values `0`, `-1`, and `70000` are all valid integers at the type level, but invalid for the value domain of a TCP/UDP port.

Another example checks relationships across multiple components:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {

    public DateRange {
        start = Objects.requireNonNull(start, "start");
        end = Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException(
                    "start must not be after end"
            );
        }
    }
}
```

In `DateRange`:

- `start == null`: throws `NullPointerException` because start date is required.
- `end == null`: throws `NullPointerException` because end date is required.
- Both `start` and `end` have values, but start is after end: throws `IllegalArgumentException` because the combination of data is invalid.

Check for null before calling methods on components. Only then run domain validation on individual values and relationships between them.

## 4. Exception Selection Table

| Situation in constructor | Typically appropriate exception | Reason |
| --- | --- | --- |
| Required component receives null | `NullPointerException` | A required reference was not provided. |
| Non-null string is empty or whitespace-only | `IllegalArgumentException` | A value is present, yet fails the contract. |
| Non-null number is outside allowed range | `IllegalArgumentException` | The value is outside bounds. |
| Two non-null components conflict | `IllegalArgumentException` | The input combination is invalid. |
| Component is allowed to be null by data model | No exception needed for null | Null is a contract-permitted state. |
| Malformed string in a specialized parsing API | API-defined parse exception, or `IllegalArgumentException` if a factory normalizes the contract | Do not discard specialized error details arbitrarily. |

These are common design conventions, not a mandatory language rule requiring every null to produce `NullPointerException`. What matters is choosing a clear policy matching the input semantics and publishing it to API consumers.

## 5. Check Null Before Calling Methods on a Component

A common mistake is calling a method on a component before checking for null:

```java
public record UserName(String value) {

    public UserName {
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    "value must not be blank"
            );
        }
    }
}
```

If `value` is null, calling `isBlank()` triggers `NullPointerException` on its own. The code still fails, yet the exception comes from dereferencing and the message may not identify which component was required.

Check explicitly instead:

```java
import java.util.Objects;

public record UserName(String value) {

    public UserName {
        value = Objects.requireNonNull(value, "value");

        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    "value must not be blank"
            );
        }

        value = value.strip();
    }
}
```

`Objects.requireNonNull` clarifies the contract and lets you specify the parameter name in the message. After that check, the constructor can safely process `value`.

Combining the check and normalization is also valid:

```java
value = Objects.requireNonNull(value, "value").strip();
```

Choose separate lines or combined expressions based on readability. For multi-step validation, separate lines often help readers spot each condition more easily.

## 6. Do Not Assume Every Component Must Be Non-Null

Null should be rejected only when the data model or API contract specifies that the component is required.

For example, a profile might allow omitting a secondary display name:

```java
import java.util.Objects;

public record Profile(String username, String nickname) {

    public Profile {
        username = Objects.requireNonNull(
                username, "username"
        ).strip();

        if (username.isEmpty()) {
            throw new IllegalArgumentException(
                    "username must not be blank"
            );
        }

        if (nickname != null) {
            nickname = nickname.strip();

            if (nickname.isEmpty()) {
                nickname = null;
            }
        }
    }
}
```

In this example:

- `username` is required, so null is rejected.
- `nickname` is optional, so null is accepted.
- If nickname has a value consisting only of whitespace, the example policy normalizes it to null.

Converting an empty string to null is a business policy, not a Java requirement. If the application needs to distinguish "not provided", "empty string provided", and "has content", keep those states separate rather than normalizing automatically.

If using `Optional` as a component, the `Optional` object itself should usually be non-null, with `Optional.empty()` representing an absent value:

```java
import java.util.Objects;
import java.util.Optional;

public record Profile(String username, Optional<String> nickname) {

    public Profile {
        username = Objects.requireNonNull(username, "username");
        nickname = Objects.requireNonNull(nickname, "nickname");
    }
}
```

`new Profile("linh", Optional.empty())` is valid. `new Profile("linh", null)` is rejected because the `Optional` component requires an `Optional` instance.

## 7. Place Shared Validation in the Canonical Constructor

A record can have secondary constructors. Non-canonical constructors must delegate to another constructor of the same record via `this(...)`. Therefore, the canonical constructor is the right place to protect shared component invariants.

Example:

```java
import java.util.Objects;

public record RetryPolicy(int maxAttempts, String name) {

    public RetryPolicy {
        name = Objects.requireNonNull(name, "name").strip();

        if (maxAttempts < 1 || maxAttempts > 10) {
            throw new IllegalArgumentException(
                    "maxAttempts must be between 1 and 10"
            );
        }

        if (name.isEmpty()) {
            throw new IllegalArgumentException(
                    "name must not be blank"
            );
        }
    }

    public RetryPolicy(int maxAttempts) {
        this(maxAttempts, "default");
    }

    public RetryPolicy() {
        this(3);
    }
}
```

Whichever constructor a caller uses, execution ultimately goes through the canonical constructor:

- The no-arg constructor supplies defaults.
- The one-arg constructor adds a default name.
- The canonical constructor checks null, normalizes the name, and validates attempt limits.

Avoid repeating the same validation in each overload. If secondary constructors validate independently in different ways, the exception policy can become inconsistent.

## 8. Factory Methods Also Need Clear Exception Contracts

A static factory can validate source-specific conditions and then invoke the canonical constructor to validate shared invariants.

Example:

```java
import java.util.Objects;

public record UserId(String value) {

    public UserId {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    "value must not be blank"
            );
        }
    }

    public static UserId parse(String text) {
        text = Objects.requireNonNull(text, "text").strip();

        String prefix = "user:";
        if (!text.startsWith(prefix)) {
            throw new IllegalArgumentException(
                    "expected format user:<id>"
            );
        }

        return new UserId(text.substring(prefix.length()));
    }
}
```

Factory contract:

- `text == null`: `NullPointerException` because input text is required.
- String missing the `user:` prefix: `IllegalArgumentException` because the format is invalid.
- Empty ID portion after the prefix: the canonical constructor rejects it with `IllegalArgumentException`.
- Valid ID portion: the factory constructs `UserId` via the canonical constructor.

Factories should validate syntax or rules specific to the source; the canonical constructor protects the record's final state. Avoid duplicating all shared validation across every factory.

## 9. Do Not Force Every Parse Error into `IllegalArgumentException`

Conversion APIs in the JDK can throw specialized exceptions. Understand the contract of the API being called before deciding whether to translate an exception.

Example:

```java
int value = Integer.parseInt("abc");
// NumberFormatException
```

`NumberFormatException` is a subclass of `IllegalArgumentException`. Thus, it already fits the invalid-argument category while also preserving the detail that numeric parsing failed.

With dates:

```java
import java.time.LocalDate;

LocalDate date = LocalDate.parse("2026-99-40");
// DateTimeParseException
```

`DateTimeParseException` is a specialized exception of the date-time API and is not a subclass of `IllegalArgumentException`. A factory may let this exception propagate so callers know the failure came from the date parser.

If the API contract chooses to standardize format errors as `IllegalArgumentException`, convert deliberately and preserve the cause:

```java
public record Port(int value) {

    public Port {
        if (value < 1 || value > 65535) {
            throw new IllegalArgumentException(
                    "port must be between 1 and 65535"
            );
        }
    }

    public static Port parse(String text) {
        text = java.util.Objects.requireNonNull(text, "text");

        final int parsed;
        try {
            parsed = Integer.parseInt(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "port must be a decimal integer",
                    ex
            );
        }

        return new Port(parsed);
    }
}
```

Here the factory specifically translates the numeric syntax error into `IllegalArgumentException` and preserves `NumberFormatException` as the cause. The canonical constructor continues checking the port range.

Avoid writing `catch (RuntimeException ex)` and converting every error to `IllegalArgumentException`. Doing so can mask programming bugs, state errors, or meaningful specialized exceptions.

## 10. Distinguish Argument Errors from State Errors

`IllegalArgumentException` and `NullPointerException` are generally appropriate when arguments passed to a constructor violate the contract. Several other exceptions have distinct meanings:

| Exception | Common meaning | Example |
| --- | --- | --- |
| `NullPointerException` | Required reference is null | `Objects.requireNonNull(name, "name")` |
| `IllegalArgumentException` | Value or combination of values is invalid | Port outside 1–65535 |
| `NumberFormatException` | String cannot be parsed as a number per syntax | `Integer.parseInt("abc")` |
| `DateTimeParseException` | Date/time text cannot be parsed per formatter | `LocalDate.parse("2026-99-40")` |
| `IndexOutOfBoundsException` | Index is outside structure bounds | Accessing element at nonexistent index |
| `IllegalStateException` | Current object state forbids the operation | Invoking an operation after resource was closed |

Do not use `IllegalStateException` in place of an argument error simply because a constructor is running. The object has not been constructed yet; what is being determined is whether the input data meets the contract.

Also do not use `AssertionError` or `assert` statements to replace public input validation. Assertions can be disabled in the JVM and are primarily meant for checking internal assumptions during development.

## 11. Exception Messages Should Be Helpful and Stable

Messages should tell callers which component or condition failed:

```java
throw new IllegalArgumentException(
        "maxAttempts must be between 1 and 10"
);
```

Good messages generally:

- Name the component.
- State the expected condition or range.
- Do not depend on internal implementation details.
- Do not include sensitive data such as passwords, tokens, or secrets.
- Do not force tests to rely on JDK-generated default messages.

For null, you can pass a fixed message:

```java
Objects.requireNonNull(apiKey, "apiKey");
```

Avoid including the input value itself in the message if it may contain sensitive data. The parameter name is usually enough to locate what needs fixing.

## 12. Document Exceptions in Javadoc

Public constructors should describe input preconditions and exceptions that callers may encounter.

Example:

```java
public record Percentage(int value) {

    /**
     * @throws IllegalArgumentException if value is outside 0 through 100
     */
    public Percentage {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException(
                    "value must be between 0 and 100"
            );
        }
    }
}
```

For required reference components, add `@throws NullPointerException`:

```java
public record UserName(String value) {

    /**
     * @throws NullPointerException if value is null
     * @throws IllegalArgumentException if value is blank
     */
    public UserName {
        value = java.util.Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
```

Documentation should describe the conditions, not just list exception names. Callers need to know how to supply valid data.

## 13. Testing Exception Types and Failure Conditions

Unit tests should verify the exception type for each case in the contract. With JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class UserNameTest {

    @Test
    void rejectsNullWithNullPointerException() {
        assertThrows(
                NullPointerException.class,
                () -> new UserName(null)
        );
    }

    @Test
    void rejectsBlankWithIllegalArgumentException() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new UserName("   ")
        );
    }

    @Test
    void acceptsAndNormalizesValidValue() {
        UserName userName = new UserName("  linh  ");

        assertEquals("linh", userName.value());
    }
}
```

For `DateRange`, test all three cases:

- null start or null end: `NullPointerException`.
- start after end: `IllegalArgumentException`.
- start equal to end or start before end: succeeds.

Prefer testing exception types and contract outcomes. Assert exact messages only when those messages are treated as part of a stable API that the project commits to maintaining. Avoid depending on JDK default messages because they can vary across versions or failure mechanisms.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `IllegalArgumentException` for every null without reason | Contract blurs missing references and invalid values. | Use `NullPointerException` for required null components per API convention. |
| Calling methods on parameters before checking null | Triggers NPE from dereferencing with unclear message. | Use `Objects.requireNonNull` first. |
| Using `NullPointerException` for out-of-range numbers | Confuses out-of-bounds values with null references. | Use `IllegalArgumentException`. |
| Rejecting every null component | Cannot represent valid domain null states. | Identify which components are truly required. |
| Duplicating validation in every overload | Creation paths may throw different exception types. | Put shared invariants in the canonical constructor. |
| Converting every `RuntimeException` to `IllegalArgumentException` | Masks bugs and loses meaningful exception types. | Convert only specific exceptions when the contract requires it. |
| Using `assert` to validate public input | Assertions can be disabled. | Use explicit validation and appropriate exceptions. |
| Testing JDK default messages in unit tests | Tests become tied to JDK versions or implementations. | Test exception types and contract; use API-defined messages if needed. |
| Writing sensitive data into error messages | Can leak secrets via logs or telemetry. | State component name and condition without printing secret values. |

## 15. Practice Exercises

### Exercise 1: Choose exceptions for a username

Record `UserName(String value)` requires `value` to be non-null and non-empty after stripping whitespace. Which exception should be used for each case?

**Answer:**

- `value == null`: `NullPointerException`.
- `value` contains only whitespace: `IllegalArgumentException`.
- valid `value`: store normalized string.

### Exercise 2: Range validation

Write a record `Temperature(double celsius)` rejecting non-finite values and values below `-273.15`.

**Reference answer:**

```java
public record Temperature(double celsius) {
    public Temperature {
        if (!Double.isFinite(celsius) || celsius < -273.15) {
            throw new IllegalArgumentException(
                    "celsius must be finite and at least -273.15"
            );
        }
    }
}
```

Primitive components cannot be null. NaN, infinity, or below-limit values are invalid values, so `IllegalArgumentException` applies.

### Exercise 3: Component relationship validation

Record `DateRange(LocalDate start, LocalDate end)` requires both dates non-null and `start` not after `end`. Identify the exception for each error.

**Answer:**

- null start or null end: `NullPointerException`.
- start after end: `IllegalArgumentException`.
- Remaining cases: construction succeeds.

### Exercise 4: Preserving parse exceptions

A factory calls `Integer.parseInt(text)`. If `text` is `"abc"`, what exception does the JDK API throw? Is converting it to `IllegalArgumentException` mandatory?

**Answer:** `NumberFormatException`, which is already a subclass of `IllegalArgumentException`. Conversion is not mandatory. You can let the original exception propagate to preserve detail; only convert it to another exception if the API contract needs standardization, and preserve the cause.

### Exercise 5: Valid nullable component

Record `Profile(String username, String nickname)` permits `nickname` to be omitted. Should `Objects.requireNonNull(nickname)` be called?

**Answer:** No, if null is genuinely a state permitted by the contract. Check only the required `username`; handle `nickname` per the published nullable policy.

## Key Takeaways

Use `NullPointerException` when a required reference component receives null; use `IllegalArgumentException` when a value is present yet falls outside its range or violates data relationships. `Objects.requireNonNull` checks for null clearly before processing. Place shared invariants in the canonical constructor so all record creation paths obey the same contract. Do not reject null if the domain allows it, do not blindly swallow specialized parse exceptions, and document conditions in Javadoc and unit tests.

## References

- [Java API — Objects.requireNonNull](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)).
- [Java API — NullPointerException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/NullPointerException.html).
- [Java API — IllegalArgumentException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/IllegalArgumentException.html).
- [Java API — NumberFormatException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/NumberFormatException.html).
- [Java API — DateTimeParseException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeParseException.html).
- [Java Language Specification — Java SE 26, `8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
