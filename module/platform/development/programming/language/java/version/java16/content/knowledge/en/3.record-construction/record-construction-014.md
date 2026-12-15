# Designing Verifiable Constructor Error Messages

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson guides you through designing error messages from canonical constructors so developers understand which condition failed, APIs stay stable, and unit tests verify the contract accurately.

## Learning Objectives

After this lesson, you will be able to:

- Write error messages that clearly identify the invalid component and condition.
- Distinguish developer diagnostic messages from user-interface messages.
- Keep messages stable, independent of implementation details or JDK default messages.
- Avoid exposing sensitive data in exception messages and logs.
- Decide when actual input values should be included in messages.
- Test exception types, messages, and error codes at the right level of API commitment.
- Keep messages consistent across canonical constructors, overloads, and static factories.

## 1. Error Messages Are Part of the API Contract

A record's canonical constructor defines the conditions for constructing a valid instance. When data fails those conditions, the constructor throws an exception. The accompanying message helps callers pinpoint which component failed and how to fix it.

Overly vague example:

```java
throw new IllegalArgumentException("Invalid input");
```

The caller cannot tell which component is wrong, what condition the value must meet, or which rule failed.

Clearer message:

```java
throw new IllegalArgumentException(
        "age must be between 0 and 150"
);
```

This message identifies the `age` component and the condition it must satisfy. Callers can fix the input without reading the implementation to guess.

A good message does not need to narrate the entire processing pipeline. It should concisely and helpfully describe the violated contract.

## 2. Structure of a Verifiable Message

For input errors in a constructor, a helpful structure usually includes:

1. **Component or parameter name:** identifies where the problematic data lies.
2. **Expected condition:** states the required range, format, or relationship.
3. **Actual value (when safe and helpful):** aids diagnosing numeric range or size failures.
4. **Stable error code (when programmatic classification is needed):** spares callers from parsing prose.

Example:

```java
public record RetryPolicy(int maxAttempts) {
    public RetryPolicy {
        if (maxAttempts < 1 || maxAttempts > 10) {
            throw new IllegalArgumentException(
                    "maxAttempts must be between 1 and 10"
            );
        }
    }
}
```

The message names the component and condition. It does not depend on local variable names, source line numbers, or helper method names.

Not every message needs all four elements. For a null reference, the component name may already suffice:

```java
Objects.requireNonNull(name, "name");
```

If you want a fuller phrasing, you can pass a fixed message:

```java
Objects.requireNonNull(name, "name must not be null");
```

What matters is keeping messages purposeful and consistent.

## 3. State the Condition, Not Just That Data Is Wrong

Phrases such as `"invalid value"`, `"bad input"`, or `"something went wrong"` do not tell callers what to change.

Describe the specific condition:

| Weak message | More helpful message |
| --- | --- |
| `"Invalid value"` | `"port must be between 1 and 65535"` |
| `"Bad name"` | `"name must not be blank"` |
| `"Invalid range"` | `"start must not be after end"` |
| `"Wrong size"` | `"tags must contain at most 20 elements"` |
| `"Missing data"` | `"currency must not be null"` |
| `"Invalid format"` | `"date must use ISO-8601 format yyyy-MM-dd"` |

Messages should describe the contract rather than the line of code that failed. For example, `"value.strip() failed"` is less helpful than `"username must not be blank"`.

When a condition is multi-component, name the involved components and the expected relationship:

```java
throw new IllegalArgumentException(
        "endDate must be on or after startDate"
);
```

Callers learn both components participating in the constraint.

## 4. Distinguish Messages for Null vs. Out-of-Range Values

The exception type and message should reflect the exact cause. For required reference components:

- Null can be reported with `NullPointerException`, typically via `Objects.requireNonNull`.
- Non-null values failing the contract can be reported with `IllegalArgumentException`.

Example:

```java
import java.util.Objects;

public record UserName(String value) {

    public UserName {
        value = Objects.requireNonNull(
                value,
                "value must not be null"
        ).strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    "value must not be blank"
            );
        }
    }
}
```

The two errors have distinct messages:

```java
new UserName(null);  // NullPointerException: value must not be null
new UserName("  "); // IllegalArgumentException: value must not be blank
```

Null messages should name the required component. Invalid-value messages should state the condition a non-null value must meet. Avoid using one generic sentence for every failure, as callers and unit tests will struggle to distinguish causes.

## 5. Place Messages in the Canonical Constructor

A record can be created via the canonical constructor, secondary constructors, or static factories. All creation paths should go through the same canonical constructor to protect shared invariants and keep messages consistent.

Example:

```java
public record PageRequest(int page, int size) {

    public PageRequest {
        if (page < 1) {
            throw new IllegalArgumentException(
                    "page must be greater than or equal to 1"
            );
        }

        if (size < 1 || size > 200) {
            throw new IllegalArgumentException(
                    "size must be between 1 and 200"
            );
        }
    }

    public PageRequest(int page) {
        this(page, 20);
    }

    public static PageRequest firstPage(int size) {
        return new PageRequest(1, size);
    }
}
```

Whether callers use `new PageRequest(0, 20)`, `new PageRequest(1, 0)`, or `PageRequest.firstPage(0)`, errors for `page` or `size` originate from the canonical constructor.

Avoid writing different messages for the same condition across different overloads. When rules change, centralized validation keeps messages and behavior aligned.

## 6. Keep Messages Stable Across Refactoring

Public error messages should reflect the data contract, not how the code is currently written.

Avoid:

```java
throw new IllegalArgumentException(
        "Validation failed in UserName.java at line 42"
);
```

Or:

```java
throw new IllegalArgumentException(
        "normalizeValue() returned an empty string"
);
```

Filenames, line numbers, helper names, and local variable names can change during refactoring. If tests or callers depend on them, a harmless internal refactor can break integrations.

Use contract-tied messages instead:

```java
throw new IllegalArgumentException(
        "username must not be blank"
);
```

This message remains accurate even if the implementation switches from `strip()` to another normalization helper.

If an internal refactor leaves the input contract unchanged, error messages should not need to change either.

## 7. Should Actual Values Be Included in Messages?

Including the actual value can help when it is safe and aids diagnosis. For a port number, showing the invalid value helps callers spot typos faster:

```java
public record ServerPort(int value) {
    public ServerPort {
        if (value < 1 || value > 65535) {
            throw new IllegalArgumentException(
                    "port must be between 1 and 65535; received " + value
            );
        }
    }
}
```

However, do not automatically include every input in messages.

Data that must not appear directly in exception messages or logs if potentially sensitive:

- Passwords, API keys, access tokens, or refresh tokens.
- Personal ID numbers, emails, or customer data.
- File contents, payloads, or query strings that may contain private information.
- Payment details or authentication credentials.

Unsafe example:

```java
throw new IllegalArgumentException(
        "apiKey is invalid: " + apiKey
);
```

Write instead:

```java
throw new IllegalArgumentException(
        "apiKey must be a non-blank value"
);
```

The message still points out the component and condition without leaking the secret value.

For non-sensitive data, consider length and format. Do not embed huge strings into exception messages. You can cap length or show safe metadata only.

## 8. Technical Messages Should Not Depend on Default Locale

If messages appear in technical logs or tests, formatting according to the default locale can cause results to vary across environments.

For example, locale-dependent number or date formatting can differ between a developer machine and CI. A test comparing exact strings can fail even though validation logic did not change.

For stable technical messages:

- Use consistent wording and formatting.
- Use canonical representations when displaying numbers or dates.
- Do not rely on default locale for strings that tests compare verbatim.
- Do not use internal exception messages directly as UI copy.

If the product needs localization, map stable error codes to localized content in the application or UI layer.

## 9. Use Error Codes When Callers Need Programmatic Classification

Text messages are for human readers. If callers need to distinguish multiple causes reliably, do not force them to parse prose. Provide structured error codes instead.

Example of a specialized exception:

```java
// File: InvalidRecordInputException.java
import java.util.Objects;

public final class InvalidRecordInputException
        extends IllegalArgumentException {

    private final String code;

    public InvalidRecordInputException(String code, String message) {
        super(message);
        this.code = Objects.requireNonNull(code, "code");
    }

    public String code() {
        return code;
    }
}
```

Record using that exception:

```java
// File: Money.java
public record Money(long minorUnits, String currency) {

    public Money {
        if (minorUnits < 0) {
            throw new InvalidRecordInputException(
                    "MONEY_AMOUNT_NEGATIVE",
                    "minorUnits must be greater than or equal to 0"
            );
        }

        currency = java.util.Objects.requireNonNull(
                currency, "currency must not be null"
        );

        currency = currency.strip().toUpperCase(
                java.util.Locale.ROOT
        );

        if (!currency.matches("[A-Z]{3}")) {
            throw new InvalidRecordInputException(
                    "MONEY_CURRENCY_FORMAT",
                    "currency must contain three ASCII letters"
            );
        }
    }
}
```

Callers can dispatch by code:

```java
try {
    Money money = new Money(-100, "VND");
} catch (InvalidRecordInputException ex) {
    switch (ex.code()) {
        case "MONEY_AMOUNT_NEGATIVE" ->
                System.out.println("Amount is below zero");
        case "MONEY_CURRENCY_FORMAT" ->
                System.out.println("Currency format is invalid");
        default ->
                throw ex;
    }
}
```

Error codes must be stable and unambiguous. If an API does not need callers to classify errors by code, standard exceptions with good messages are usually simpler. Avoid creating a custom exception hierarchy just to replace a short message.

If you choose a specialized exception, treat error codes as part of the API: avoid renaming or reusing codes for a different meaning after release.

## 10. Distinguish Diagnostic Messages from User-Interface Messages

Exception messages in constructors are typically diagnostic information for developers or technical logs. They are not automatically suitable to show directly to end users.

Technical message example:

```java
throw new IllegalArgumentException(
        "password must contain at least 12 characters"
);
```

The application can translate this error into an appropriate UI message:

```java
String userMessage = messageCatalog.get("PASSWORD_TOO_SHORT");
```

Good layering:

- Constructor or domain layer identifies errors per the data contract.
- Application layer maps errors to appropriate codes or error types.
- UI layer selects wording per language and user context.
- Technical logs record necessary metadata without secrets.

Avoid relying on parsing `getMessage()` strings to determine language or error category. Wording can change; error codes or exception types are more suitable structured signals.

## 11. Preserve the Cause When Translating Exceptions

A factory may invoke a parsing API and translate the failure into an exception belonging to the domain contract. When translating, keep the original exception as the cause so diagnostic information is not lost.

Example:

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
        if (text == null) {
            throw new NullPointerException("text must not be null");
        }

        final int parsed;
        try {
            parsed = Integer.parseInt(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "text must contain a decimal port number",
                    ex
            );
        }

        return new Port(parsed);
    }
}
```

The outer message describes the factory's contract. The cause preserves the detail that numeric parsing failed due to `NumberFormatException`.

Avoid catching all `RuntimeException`s and throwing a new error with a generic message. Catch only the specific exception type you intend to translate, so programming bugs or state errors are not hidden.

## 12. Testing Error Messages at the Contract Level

You do not always need to assert the entire message. Choose the testing level matching what the API actually guarantees.

| Verification level | When appropriate | Example |
| --- | --- | --- |
| Check exception type only | Wording is diagnostic detail, not public contract | Verify constructor throws `IllegalArgumentException`. |
| Check exact message | API commits to keeping a stable message | Compare `getMessage()` against published string. |
| Check error code or structured field | Callers need programmatic error classification | Compare `ex.code()` against stable code. |

JUnit Jupiter example testing only the exception type:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ServerPortTest {

    @Test
    void rejectsPortOutsideAllowedRange() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new ServerPort(70000)
        );
    }
}
```

If the message is part of a stable contract, test it explicitly:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class RetryPolicyTest {

    @Test
    void reportsTheInvalidComponentAndExpectedRange() {
        IllegalArgumentException ex = assertThrows(
                IllegalArgumentException.class,
                () -> new RetryPolicy(0)
        );

        assertEquals(
                "maxAttempts must be between 1 and 10",
                ex.getMessage()
        );
    }
}
```

If the API uses error codes, assert the code rather than relying on prose:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class MoneyTest {

    @Test
    void reportsStableErrorCodeForNegativeAmount() {
        InvalidRecordInputException ex = assertThrows(
                InvalidRecordInputException.class,
                () -> new Money(-1, "VND")
        );

        assertEquals("MONEY_AMOUNT_NEGATIVE", ex.code());
    }
}
```

Only assert exact messages when the project deliberately commits to keeping that wording stable. Otherwise, testing the exception type and triggering condition is usually enough to verify the contract without locking the implementation to exact phrasing.

## 13. Avoid Testing JDK Default Messages

Messages generated automatically by the JVM or JDK libraries may not be a contract controlled by your application.

Example:

```java
Objects.requireNonNull(value);
```

Or:

```java
Integer.parseInt("abc");
```

Do not write tests depending on default wording of `NullPointerException` or `NumberFormatException` produced by the JDK. Test the exception type, or provide your own message when the constructor needs a contract-level message:

```java
Objects.requireNonNull(value, "value must not be null");
```

If exact messages must be asserted, assert only messages explicitly supplied and maintained by your own code. This makes tests less coupled to JDK versions and implementations.

## 14. Validation Order Affects Which Error Is Observed

If multiple components are invalid at once, the constructor typically detects and throws at the first failing condition. Thus, validation order determines which error is observed first.

Example:

```java
import java.util.Objects;

public record DateRange(String start, String end) {

    public DateRange {
        start = Objects.requireNonNull(
                start, "start must not be null"
        );
        end = Objects.requireNonNull(
                end, "end must not be null"
        );

        if (start.isBlank()) {
            throw new IllegalArgumentException(
                    "start must not be blank"
            );
        }

        if (end.isBlank()) {
            throw new IllegalArgumentException(
                    "end must not be blank"
            );
        }
    }
}
```

If both `start` and `end` are null, the constructor checks `start` first so the first message is `"start must not be null"`. This is deterministic behavior from statement order.

Do not change validation order arbitrarily if the application or tests rely on the first error. If ordering is not part of the contract, tests should construct isolated single-error cases to avoid over-constraining internal ordering.

For APIs that need to return all errors at once, throwing on the first exception may not fit. In that case, consider a separate validation API returning a list of errors; the constructor still creates the record only once data is valid.

## 15. Messages for Inter-Component Relationship Errors

A record may have components that are individually valid yet invalid together. The message should name both components and the expected relationship.

Example:

```java
import java.time.LocalDate;
import java.util.Objects;

public record Booking(LocalDate checkIn, LocalDate checkOut) {

    public Booking {
        checkIn = Objects.requireNonNull(
                checkIn, "checkIn must not be null"
        );
        checkOut = Objects.requireNonNull(
                checkOut, "checkOut must not be null"
        );

        if (!checkOut.isAfter(checkIn)) {
            throw new IllegalArgumentException(
                    "checkOut must be after checkIn"
            );
        }
    }
}
```

`"invalid booking"` is too vague. `"checkOut must be after checkIn"` identifies the involved components and the business rule.

For date data, phrasing the relationship is usually enough. There is no need to concatenate both dates into the message unless it meaningfully helps diagnosis.

## 16. Javadoc Should Describe Conditions Without Overpromising

Javadoc on a public constructor should describe:

- The meaning of each component.
- Conditions for valid data.
- Exceptions thrown when conditions are not met.
- Null policy for reference components.
- Stable error codes or messages if they are genuinely part of the public API.

Example:

```java
public record RetryPolicy(int maxAttempts) {

    /**
     * @throws IllegalArgumentException if maxAttempts is outside the allowed range
     */
    public RetryPolicy {
        if (maxAttempts < 1 || maxAttempts > 10) {
            throw new IllegalArgumentException(
                    "maxAttempts must be between 1 and 10"
            );
        }
    }
}
```

If messages are purely diagnostic, do not promise that exact wording will never change. If callers are permitted to rely on error codes, document those codes and their compatibility policy.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `"Invalid input"` for every error | Callers cannot tell which component or condition failed. | Name the component and expected condition. |
| Including filenames, line numbers, or helper names in messages | Messages quickly go stale after refactoring. | Describe the data contract. |
| Putting passwords, tokens, or private data in messages | Can leak secrets via logs and telemetry. | State only the component and condition. |
| Treating JDK default messages as contract | Tests can become tied to JDK version or implementation. | Supply your own message if stability is required. |
| Tests always comparing the full message without API guarantee | Brittle tests that hinder wording improvements. | Test exception type; compare messages only when contracted. |
| Callers parsing prose to classify errors | Wording tweaks can break callers. | Use exception types or structured error codes. |
| Translating every RuntimeException into an input error | Masks programming bugs and drops causes. | Catch only specific exceptions and keep the cause. |
| Using one message for null and out-of-range | Hard to diagnose error kind and fix. | Separate messages by condition. |
| Relationship message saying only `"invalid range"` | Unclear which components conflict. | Name both components and the relationship. |
| Changing validation order arbitrarily | The first observed error can change. | Keep ordering deliberate or avoid guaranteeing order in the API. |
| Displaying raw exception messages to end users | Technical phrasing is confusing or may leak details. | Map error codes to UI messages. |

## 18. Practice Exercises

### Exercise 1: Improve the message

Current message:

```java
throw new IllegalArgumentException("Invalid data");
```

Record `ServerPort(int value)` accepts only ports 1 through 65535. Rewrite the message.

**Answer:**

```java
throw new IllegalArgumentException(
        "value must be between 1 and 65535"
);
```

The message clearly specifies the component and range.

### Exercise 2: Avoid leaking secrets

Record `ApiCredential(String token)` requires `token` to be non-null and non-blank. Why is the following message inappropriate?

```java
throw new IllegalArgumentException("Invalid token: " + token);
```

**Answer:** The token may be a secret and end up in logs or telemetry. Use `Objects.requireNonNull(token, "token must not be null")` and `"token must not be blank"` for empty strings, without embedding the token value in the message.

### Exercise 3: Test message or exception type?

An API guarantees only that it throws `IllegalArgumentException` when `age` is negative, without guaranteeing specific wording. How should it be tested?

**Answer:** Use `assertThrows(IllegalArgumentException.class, ...)`. Do not assert the full `getMessage()` because exact wording is not part of the committed contract.

### Exercise 4: Testing error codes

A specialized exception provides `code()` and the API guarantees the code `MONEY_AMOUNT_NEGATIVE` for negative amounts. What should be tested?

**Answer:** Capture the exception via `assertThrows` and compare `ex.code()` to `"MONEY_AMOUNT_NEGATIVE"`. Assert the message only if the API also guarantees a stable message.

### Exercise 5: Message for component relationship

Record `Booking(LocalDate checkIn, LocalDate checkOut)` requires `checkOut` to be after `checkIn`. Write the message for a violation.

**Answer:**

```java
throw new IllegalArgumentException(
        "checkOut must be after checkIn"
);
```

The message names both components and the expected relationship.

## Key Takeaways

Good constructor error messages name the violated component and condition, remain stable across refactors, and do not expose sensitive data. Distinguish diagnostic details from UI messages; if callers need programmatic classification, use exception types or structured error codes instead of parsing prose. Unit tests should assert exact messages only when the API commits to keeping them stable; for JDK-generated messages, prefer testing exception types and behavior. Place shared validation in the canonical constructor so all creation paths expose a consistent error contract.

## References

- [Java API — IllegalArgumentException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/IllegalArgumentException.html).
- [Java API — NullPointerException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/NullPointerException.html).
- [Java API — Objects.requireNonNull](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)).
- [JUnit Jupiter User Guide — Assertions](https://junit.org/junit5/docs/current/user-guide/#writing-tests-assertions).
- [Java Language Specification — Java SE 26, `8.10` Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
