# Validating Nulls, Value Ranges, and Inter-Component Relationships

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still applicable in modern Java, especially `record`. This lesson guides you through establishing data invariants right in the constructor so that every successfully created record instance satisfies domain constraints.

## Learning Objectives

After this lesson, you will be able to:

- Explain why records do not automatically guarantee that components are non-null or within valid value ranges.
- Check for null values using `Objects.requireNonNull` and choose appropriate exception types.
- Validate value ranges such as positive numbers, min/max bounds, non-empty strings, and allowed sets of values.
- Check relationships between multiple components, such as a start date not being after an end date.
- Organize validation order to avoid secondary errors and confusing error messages.
- Write compact constructors or full canonical constructors to protect record invariants.
- Design tests for valid values, valid boundaries, and invalid inputs.

## 1. Records Do Not Validate Data Automatically

A record defines a data type tied to the components declared in its header:

```java
public record Customer(String name, int age) {}
```

Java provides component fields, accessors, `equals()`, `hashCode()`, `toString()`, and a canonical constructor. However, the automatically generated members **do not enforce domain rules** on input data by themselves.

Thus, the following code can still construct objects:

```java
Customer a = new Customer(null, -10);
Customer b = new Customer("", 250);
```

If the application requires a name to have content and an age to fall within a specific range, those instances are in a domain-invalid state even though Java permits constructing them.

The solution is to validate data inside the **canonical constructor**. Every call to the canonical constructor goes through these checks, whether the object is created directly or through an overloaded constructor delegating to the canonical constructor.

## 2. Choosing the Right Exception Type

Two common input error categories:

- **A required value is null:** typically uses `NullPointerException`, conveniently thrown by `Objects.requireNonNull`.
- **A value is present but violates a domain rule:** typically uses `IllegalArgumentException`.

Example:

```java
import java.util.Objects;

public record Customer(String name, int age) {
    public Customer {
        name = Objects.requireNonNull(name, "name").strip();

        if (name.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }
    }
}
```

Result:

```java
Customer customer = new Customer("  Minh  ", 30);

System.out.println(customer.name()); // Minh
System.out.println(customer.age());  // 30

// new Customer(null, 30); // NullPointerException: name
// new Customer("   ", 30); // IllegalArgumentException
// new Customer("Minh", -1); // IllegalArgumentException
```

`Objects.requireNonNull(value, "name")` returns the value itself if non-null; if null, it throws `NullPointerException` with the supplied message. This lets us combine null checking and normalization in one expression.

Exception messages should clearly state which component or condition was violated. This helps callers quickly identify which input needs fixing.

## 3. Range Validation

A component may be non-null yet still fall outside the accepted range. For example, item quantities must be greater than 0, percentages lie within an interval, or network ports belong to an allowed range.

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be greater than zero"
            );
        }
    }
}
```

Valid values:

```java
Quantity one = new Quantity(1);
Quantity many = new Quantity(25);

// new Quantity(0);  // IllegalArgumentException
// new Quantity(-1); // IllegalArgumentException
```

### Closed and open ranges

When validating bounds, clearly determine whether boundary values are accepted.

| Rule | Condition | Boundary values |
| --- | --- | --- |
| From 1 to 100, inclusive | `value >= 1 && value <= 100` | 1 and 100 are valid |
| Greater than 0 | `value > 0` | 0 is invalid |
| From 0 up to but not including 1 | `value >= 0 && value < 1` | 0 is valid, 1 is invalid |
| Non-negative | `value >= 0` | 0 is valid |

Percentage example:

```java
public record DiscountRate(int percent) {
    public DiscountRate {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                    "percent must be between 0 and 100"
            );
        }
    }
}
```

Here both 0 and 100 are valid. Do not write `percent <= 0 || percent >= 100` if the domain allows those two boundary values.

### Validating floating-point numbers and special values

With `double` or `float`, you must also account for `NaN` and infinity. Ordinary comparisons do not treat `NaN` like finite numbers; for example, both `NaN < 0` and `NaN > 0` evaluate to false.

If a component must be finite and non-negative:

```java
public record Measurement(double value) {
    public Measurement {
        if (!Double.isFinite(value) || value < 0.0) {
            throw new IllegalArgumentException(
                    "value must be finite and non-negative"
            );
        }
    }
}
```

`Double.isFinite` rejects both `NaN` and positive/negative infinity. Then the comparison ensures the value is non-negative. If the domain distinguishes `-0.0` from `+0.0`, define a separate policy; `value < 0.0` treats both as non-negative.

## 4. Validating Strings: Null, Empty, and Format

Strings must be validated according to the specific contract. These cases are usually not equivalent:

- `null`: no string object.
- `""`: zero-length string.
- Whitespace-only string: not empty, yet may carry no useful content.
- String with content but wrong format or exceeding length limits.

Identifier example:

```java
import java.util.Objects;
import java.util.regex.Pattern;

public record ProductCode(String value) {
    private static final Pattern FORMAT =
            Pattern.compile("[A-Z]{2}-[0-9]{4}");

    public ProductCode {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(java.util.Locale.ROOT);

        if (!FORMAT.matcher(value).matches()) {
            throw new IllegalArgumentException(
                    "product code must match AA-0000 format"
            );
        }
    }
}
```

Examples:

```java
ProductCode code = new ProductCode(" ab-1234 ");
System.out.println(code.value()); // AB-1234

// new ProductCode(null);       // NullPointerException
// new ProductCode("   ");      // IllegalArgumentException
// new ProductCode("ABC-1234"); // IllegalArgumentException
// new ProductCode("AB-12X4");  // IllegalArgumentException
```

Here the constructor normalizes whitespace and uppercase before checking the format. Whether to normalize or reject input depends on the API contract. If case is significant, do not convert it automatically.

`Pattern` is declared as a static field because it is shared validation data, not per-instance state of each record.

## 5. Safe Null Checks Before Using a Component

When a component may be null, validate it before calling methods on it.

Wrong order:

```java
public record Customer(String name) {
    public Customer {
        name = name.strip(); // May throw NPE without a clear message.
        if (name == null) {
            throw new IllegalArgumentException("name is required");
        }
    }
}
```

The condition `name == null` will never be reached if `strip()` has already thrown an exception earlier.

Clear approach:

```java
import java.util.Objects;

public record Customer(String name) {
    public Customer {
        name = Objects.requireNonNull(name, "name").strip();

        if (name.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }
    }
}
```

Or separate the steps so error messages reflect the policy:

```java
import java.util.Objects;

public record Customer(String name) {
    public Customer {
        Objects.requireNonNull(name, "name");

        String normalized = name.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        name = normalized;
    }
}
```

Both approaches check for null before calling methods on the string. Which to choose depends on the complexity of the validation rules and readability.

## 6. Validating Inter-Component Relationships

Not every validity rule can be checked on each component in isolation. Many invariants depend on **relationships between two or more components**.

For example, a date range whose start date must not be after its end date:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException(
                    "start must not be after end"
            );
        }
    }
}
```

Usage:

```java
DateRange valid = new DateRange(
        LocalDate.of(2026, 1, 1),
        LocalDate.of(2026, 1, 31)
);

// A single-day range is still valid if the domain permits start == end.
DateRange oneDay = new DateRange(
        LocalDate.of(2026, 1, 1),
        LocalDate.of(2026, 1, 1)
);

// new DateRange(
//     LocalDate.of(2026, 2, 1),
//     LocalDate.of(2026, 1, 1)
// ); // IllegalArgumentException
```

We check both components for null first, and only then call `start.isAfter(end)`. As a result, the comparison cannot fail unexpectedly on null.

If the domain requires the start date to be **strictly before** the end date, use the appropriate rejection condition:

- `start.isAfter(end)`: rejects `start > end`, thus still allowing `start == end`.
- `!start.isBefore(end)`: rejects `start >= end`, thus accepting only `start < end`.

Clear way to write it:

```java
if (!start.isBefore(end)) {
    throw new IllegalArgumentException(
            "start must be before end"
    );
}
```

The key is to express the domain's boundary condition accurately, especially when components have equal values.

## 7. Multi-Component Relationship Example: Monetary Amount and Currency

Suppose a monetary amount consists of a numeric amount and a currency code. We may require a non-negative amount and a currency code belonging to a supported set.

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.Set;

public record Money(BigDecimal amount, String currency) {

    private static final Set<String> SUPPORTED_CURRENCIES =
            Set.of("VND", "USD", "EUR");

    public Money {
        amount = Objects.requireNonNull(amount, "amount");
        currency = Objects.requireNonNull(currency, "currency")
                .strip()
                .toUpperCase(java.util.Locale.ROOT);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                    "amount must not be negative"
            );
        }

        if (!SUPPORTED_CURRENCIES.contains(currency)) {
            throw new IllegalArgumentException(
                    "unsupported currency: " + currency
            );
        }

        if ("VND".equals(currency)
                && amount.scale() > 0
                && amount.stripTrailingZeros().scale() > 0) {
            throw new IllegalArgumentException(
                    "VND amount must not contain a fractional part"
            );
        }
    }
}
```

This example illustrates three layers of validation:

1. **Null:** both `amount` and `currency` are required.
2. **Value range:** `amount` is non-negative; `currency` must be in the supported set.
3. **Policy-based relationship:** when `currency` is VND, the amount must not have a non-zero fractional part.

The fractional-part policy is an illustrative rule for a specific system, not an assertion that every currency system must behave the same way. In real applications, scale, rounding, and precision rules must follow the business contract and supported currencies.

Also distinguish `BigDecimal` from `double` when representing money. `BigDecimal` gives control over decimal precision; however, the application still needs to clearly define how values are created, compared, and rounded.

## 8. Organizing Validation Order

A sound validation order helps avoid secondary errors and keeps error messages meaningful:

1. **Null checks** for required reference components.
2. **Normalization** if permitted by the contract, such as trimming whitespace or normalizing codes.
3. **Range checks** on each independent component.
4. **Relationship checks** across multiple components after all involved values are valid.
5. **Reassigning parameters** in a compact constructor so the compiler stores the final values into fields.

Combined example:

```java
import java.time.LocalDate;
import java.util.Objects;

public record Subscription(
        String planCode,
        LocalDate startsOn,
        LocalDate endsOn,
        int seats
) {
    public Subscription {
        planCode = Objects.requireNonNull(planCode, "planCode")
                .strip()
                .toUpperCase(java.util.Locale.ROOT);

        Objects.requireNonNull(startsOn, "startsOn");
        Objects.requireNonNull(endsOn, "endsOn");

        if (planCode.isEmpty()) {
            throw new IllegalArgumentException("planCode is required");
        }

        if (seats < 1 || seats > 500) {
            throw new IllegalArgumentException(
                    "seats must be between 1 and 500"
            );
        }

        if (startsOn.isAfter(endsOn)) {
            throw new IllegalArgumentException(
                    "startsOn must not be after endsOn"
            );
        }
    }
}
```

After the compact constructor body completes normally, the compiler assigns the four final parameters to the component fields in header order. If any check fails, the constructor throws an exception and does not produce a valid instance.

This ordering is a helpful organizational pattern, not a requirement that every constructor have this exact number of steps. For complex data, split logic into private static helper methods so the constructor body stays easy to read.

## 9. Using Helper Methods When Rules Are Complex

Do not let a compact constructor turn into an overly long block of code. You can extract validation logic into helper methods:

```java
public record Coordinate(double latitude, double longitude) {

    public Coordinate {
        validate(latitude, longitude);
    }

    private static void validate(double latitude, double longitude) {
        if (!Double.isFinite(latitude)
                || latitude < -90.0
                || latitude > 90.0) {
            throw new IllegalArgumentException(
                    "latitude must be between -90 and 90"
            );
        }

        if (!Double.isFinite(longitude)
                || longitude < -180.0
                || longitude > 180.0) {
            throw new IllegalArgumentException(
                    "longitude must be between -180 and 180"
            );
        }
    }
}
```

In this example, both components are primitive types so there is no null. The `validate` method checks each value range independently. If the system also has a relational rule between latitude and longitude, it can be added here.

The helper method is `static` because it only needs the input parameters and does not need to access instance state. Inside a compact constructor, you do not need to—and should not—rely on component fields as if the compiler had already assigned them.

## 10. Full Canonical Constructors Follow the Same Rules

Data validation does not depend on choosing the compact or full form. Both are canonical constructors, and both are the proper place to enforce record invariants.

Full-form example:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {

    public DateRange(LocalDate start, LocalDate end) {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException(
                    "start must not be after end"
            );
        }

        this.start = start;
        this.end = end;
    }
}
```

In the full form, you manually assign all component fields using `this.start = start` and `this.end = end`. Each `final` field must be assigned exactly once on every execution path that completes normally.

In the compact form, you reassign parameters if needed and the compiler assigns the fields at the end. Do not declare both canonical constructors in the same record.

## 11. Overloaded Constructors Must Go Through Canonical Validation

A record can have overloaded constructors with different signatures. Overloaded constructors must delegate via `this(...)`; as a result, every instantiation path ultimately passes through the canonical constructor and its validation rules.

```java
public record UserName(String value) {

    public UserName {
        value = java.util.Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }

    public UserName() {
        this("guest");
    }
}
```

Calling `new UserName()` invokes the overloaded constructor, which delegates to the canonical constructor `UserName(String value)`. Hence, the value `"guest"` is also validated and normalized.

Avoid duplicating all validation rules in every overload. Centralize invariants in the canonical constructor so different construction paths do not diverge in behavior.

## 12. Testing Invariants

When writing tests for a record, do not test only one happy-path case. Cover at least:

- Typical valid values.
- Lower and upper boundary values.
- Values immediately outside the boundaries.
- Required components being null.
- Empty or whitespace-only strings.
- Valid and invalid inter-component relationships.
- Overloaded constructors delegating to the canonical constructor.

Example with `DiscountRate`:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountRateTest {

    @Test
    void acceptsBoundaryValues() {
        assertDoesNotThrow(() -> new DiscountRate(0));
        assertDoesNotThrow(() -> new DiscountRate(100));
    }

    @Test
    void rejectsValuesOutsideRange() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new DiscountRate(-1)
        );
        assertThrows(
                IllegalArgumentException.class,
                () -> new DiscountRate(101)
        );
    }
}
```

This example uses JUnit Jupiter. The assertions verify the constructor's contract from the caller's perspective. If the project uses another test framework, translate the same boundary cases to that framework.

For `DateRange`, test all three relational cases:

| Case | Expectation if single-day range is allowed |
| --- | --- |
| `start < end` | Valid |
| `start == end` | Valid |
| `start > end` | Throws `IllegalArgumentException` |

Tests must accurately reflect the chosen business rules, especially equal values at boundaries.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `strip()` before checking null | Throws NPE inside string operation without desired message. | Use `Objects.requireNonNull` first. |
| Checking null only, without range validation | Values like negative numbers or empty strings are still stored. | Add explicit domain conditions. |
| Using `<=` instead of `<` or vice versa | May mistakenly reject or accept boundary values. | Decide open/closed bounds before writing conditions. |
| Checking relationships before checking null | May throw unexpected NPE during comparison. | Validate reference components first. |
| Validating components individually while omitting inter-component rules | The record can hold contradictory combinations of values. | Validate overall invariants after independent checks. |
| Duplicating validation in every overloaded constructor | Construction paths can drift in rules. | Delegate overloads to the canonical constructor. |
| Testing only typical values | Misses bugs at boundaries and invalid inputs. | Test null, boundaries, out-of-bounds, and relationships. |
| Assuming records are automatically deeply immutable | Mutable reference components can still change state. | Use defensive copies and appropriate element types. |

## 14. Practice Exercises

### Exercise 1: Null and range validation

Write a record `PageRequest(int page, int size)` with these rules:

- `page` starts at 1.
- `size` is between 1 and 100, inclusive.

**Reference answer:**

```java
public record PageRequest(int page, int size) {
    public PageRequest {
        if (page < 1) {
            throw new IllegalArgumentException("page must be >= 1");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be between 1 and 100");
        }
    }
}
```

### Exercise 2: Component relationship validation

Write a record `PriceRange(BigDecimal min, BigDecimal max)` with these rules:

- Neither value is null.
- Both values are non-negative.
- `min` must not exceed `max`.

**Reference answer:**

```java
import java.math.BigDecimal;
import java.util.Objects;

public record PriceRange(BigDecimal min, BigDecimal max) {
    public PriceRange {
        min = Objects.requireNonNull(min, "min");
        max = Objects.requireNonNull(max, "max");

        if (min.signum() < 0 || max.signum() < 0) {
            throw new IllegalArgumentException("prices must be non-negative");
        }
        if (min.compareTo(max) > 0) {
            throw new IllegalArgumentException("min must not exceed max");
        }
    }
}
```

Use `compareTo` to compare numeric values of `BigDecimal`. Do not use `equals` for numeric ordering because `equals` also considers scale.

### Exercise 3: Choose the right boundary condition

A time interval requires `start` to be **strictly before** `end`. Which rejection condition is right?

- A. `start.isAfter(end)`
- B. `!start.isBefore(end)`
- C. `!start.isAfter(end)`

**Answer:** B is the condition to reject cases where start is equal to or after end. If testing the valid condition directly, use `start.isBefore(end)`.

### Exercise 4: Distinguish null from invalid values

For component `String email`, choose the appropriate exception type:

- `email == null`.
- `email = " "`.
- `email = "not-an-email"`.

**Reference answer:** Use `NullPointerException` for required null values (e.g., `Objects.requireNonNull`), and `IllegalArgumentException` for blank strings or invalid formats per the application's email contract.

## Key Takeaways

Records do not automatically ensure domain-valid data. Place invariants in the canonical constructor: check for null before using components, normalize if the contract permits, validate value ranges, and finally validate relationships across components. Use clear exception messages, accurately define whether boundary values are accepted, and test both valid and invalid cases. When all overloaded constructors delegate to the canonical constructor, every instantiation path follows the same validation policy.

## References

- [Java Language Specification — `8.10.4, Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4).
- [Java API — Objects.requireNonNull](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)).
- [Java API — Double.isFinite](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html#isFinite(double)).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
