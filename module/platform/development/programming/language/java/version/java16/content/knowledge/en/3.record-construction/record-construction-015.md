# Testing Boundary Values, Invalid Data, and Normalized Data

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson demonstrates how to test canonical constructors across boundary values, contract-violating inputs, and normalized outputs to confirm that records are constructed only with valid state.

## Learning Objectives

After this lesson, you will be able to:

- Partition the input domain into equivalence classes and choose representative values for testing.
- Test values at the lower bound, upper bound, and immediately outside the valid range.
- Test null, malformed values, and invalid inter-component relationships separately.
- Verify that accessors return data normalized inside a compact constructor.
- Identify overflow, NaN, infinity, and decimal comparison pitfalls.
- Use JUnit Jupiter parameterized tests to test many cases clearly.
- Write tests focused on the record's observable contract rather than implementation details.

## 1. Why Test Record Constructors?

Records are used to represent structured data. The canonical constructor is the gatekeeper of object creation: it can validate inputs, normalize values, and reject invalid states.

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

Testing only `50` is not enough to prove the contract. You must also verify:

- Minimum valid boundary: `0`.
- Maximum valid boundary: `100`.
- Value immediately below the boundary: `-1`.
- Value immediately above the boundary: `101`.
- A few representative values inside the range.
- That valid values are stored properly in the record.

A solid test suite catches bugs in comparison operators, validation order, data normalization, and edge-case handling.

## 2. Partitioning Inputs into Equivalence Classes

Before writing tests, identify input groups that share the same expected outcome under the contract. This is *equivalence partitioning*.

For `Percentage` with valid range 0 through 100:

| Group | Examples | Expected outcome |
| --- | --- | --- |
| Below lower bound | `-1`, `-20` | Reject |
| At lower bound | `0` | Accept |
| Inside range | `1`, `50`, `99` | Accept |
| At upper bound | `100` | Accept |
| Above upper bound | `101`, `150` | Reject |

There is no need to test every integer in each group. Pick representative values sufficient to verify the rule and error-prone points.

For reference-typed components, groups may include:

- Null if the component is required.
- Empty or whitespace-only strings.
- Values in an invalid format.
- Valid values needing normalization.
- Valid values already in normalized form.

With multiple components, add groups for each relationship: reversed dates, equal bounds, lists exceeding maximum size, or conflicting pairs of values.

## 3. Testing Exact Boundaries and Just Outside Boundaries

*Boundary value analysis* focuses on points right around limits, where comparison-sign mistakes frequently occur.

For the range `0 <= value <= 100`, the key points are:

- `-1`: immediately below the lower bound.
- `0`: valid lower bound.
- `1`: immediately inside the lower bound.
- `99`: immediately inside the upper bound.
- `100`: valid upper bound.
- `101`: immediately above the upper bound.

JUnit Jupiter can use `@ParameterizedTest` and `@ValueSource` to test valid cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class PercentageTest {

    @ParameterizedTest
    @ValueSource(ints = {0, 1, 50, 99, 100})
    void acceptsValuesInsideInclusiveRange(int value) {
        Percentage percentage = new Percentage(value);

        assertEquals(value, percentage.value());
    }
}
```

Test invalid cases separately:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class PercentageInvalidTest {

    @ParameterizedTest
    @ValueSource(ints = {-1, -100, 101, 200})
    void rejectsValuesOutsideRange(int value) {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Percentage(value)
        );
    }
}
```

The tests verify both sides of every boundary. If `value < 0` were accidentally changed to `value <= 0`, the test at `0` catches the bug. If the upper condition were changed to `value >= 100`, the test at `100` catches it.

## 4. Testing Ranges Alongside Data Type Limits

When a component is `int` or `long`, also watch out for primitive type limits. A validation expression can overflow before the result is compared.

Buggy example intending to bound the absolute value:

```java
public record BoundedOffset(int value) {
    public BoundedOffset {
        if (Math.abs(value) > 100) {
            throw new IllegalArgumentException(
                    "absolute value must not exceed 100"
            );
        }
    }
}
```

`Math.abs(Integer.MIN_VALUE)` stays negative because the corresponding positive value cannot be represented in `int`. Consequently, the check can fail to catch `Integer.MIN_VALUE`.

A safer way to write a symmetric bound of 100:

```java
public record BoundedOffset(int value) {
    public BoundedOffset {
        if (value < -100 || value > 100) {
            throw new IllegalArgumentException(
                    "value must be between -100 and 100"
            );
        }
    }
}
```

Tests should cover both domain bounds and type extremes:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class BoundedOffsetTest {

    @Test
    void rejectsIntegerExtremes() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new BoundedOffset(Integer.MIN_VALUE)
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> new BoundedOffset(Integer.MAX_VALUE)
        );
    }
}
```

If business arithmetic can exceed type bounds, check for overflow or use checked arithmetic APIs like `Math.addExact`, `Math.subtractExact`, and `Math.multiplyExact` when appropriate. Never rely on an overflowed result to validate data.

## 5. Testing Floating-Point Numbers: NaN, Infinity, and Adjacent Bounds

With `float` and `double`, checking only less-than and greater-than can miss `NaN`. All comparisons with `NaN` return false.

Example:

```java
public record Ratio(double value) {
    public Ratio {
        if (value < 0.0 || value > 1.0) {
            throw new IllegalArgumentException(
                    "value must be between 0 and 1"
            );
        }
    }
}
```

The code above fails to reject `Double.NaN`. The contract must check finiteness first:

```java
public record Ratio(double value) {
    public Ratio {
        if (!Double.isFinite(value) || value < 0.0 || value > 1.0) {
            throw new IllegalArgumentException(
                    "value must be finite and between 0 and 1"
            );
        }
    }
}
```

The test suite should include:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class RatioTest {

    @Test
    void acceptsBothInclusiveBoundaries() {
        assertEquals(0.0, new Ratio(0.0).value(), 0.0);
        assertEquals(1.0, new Ratio(1.0).value(), 0.0);
    }

    @Test
    void rejectsValuesImmediatelyOutsideRange() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Ratio(Math.nextDown(0.0))
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> new Ratio(Math.nextUp(1.0))
        );
    }

    @Test
    void rejectsNonFiniteValues() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Ratio(Double.NaN)
        );
        assertThrows(
                IllegalArgumentException.class,
                () -> new Ratio(Double.POSITIVE_INFINITY)
        );
        assertThrows(
                IllegalArgumentException.class,
                () -> new Ratio(Double.NEGATIVE_INFINITY)
        );
    }
}
```

`Math.nextDown` and `Math.nextUp` are handy when you need the closest representable floating-point value just below or above a number. For currency or exact decimal arithmetic, prefer `BigDecimal` over `double`.

## 6. Testing `BigDecimal` and Value-Based Comparison

`BigDecimal` can represent the same numeric value with different scales. For instance, `1.0` and `1.00` compare equal via `compareTo`, yet `equals` returns false due to differing scales.

Example record accepting non-negative amounts and normalizing away trailing zeros:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record Amount(BigDecimal value) {

    public Amount {
        value = Objects.requireNonNull(value, "value");

        if (value.signum() < 0) {
            throw new IllegalArgumentException(
                    "value must be non-negative"
            );
        }

        value = value.stripTrailingZeros();

        if (value.scale() < 0) {
            value = value.setScale(0);
        }
    }
}
```

Tests should verify the zero boundary, positive values, and rejection of negative values:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class AmountTest {

    @Test
    void acceptsZeroAndNormalizesScale() {
        Amount zero = new Amount(new BigDecimal("0.00"));
        Amount amount = new Amount(new BigDecimal("12.3400"));

        assertEquals(0, zero.value().compareTo(BigDecimal.ZERO));
        assertEquals(new BigDecimal("12.34"), amount.value());
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Amount(new BigDecimal("-0.01"))
        );
    }
}
```

Do not use `BigDecimal.equals` to check whether two values are numerically equal when scale may vary. Use `compareTo` when the contract is about numeric value. If scale is part of the contract, test scale separately and normalize per business policy.

## 7. Testing Normalized Data in a Compact Constructor

A compact constructor can reassign implicit parameters before the compiler saves them to component fields. Tests should inspect the value observed through the accessor after constructing the record.

Example:

```java
import java.util.Locale;
import java.util.Objects;

public record CountryCode(String value) {

    public CountryCode {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException(
                    "value must contain two ASCII letters"
            );
        }
    }
}
```

Tests confirming normalized storage and rejection of bad input:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CountryCodeTest {

    @Test
    void storesNormalizedValue() {
        CountryCode code = new CountryCode("  vn ");

        assertEquals("VN", code.value());
    }

    @Test
    void rejectsWrongLength() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new CountryCode("VNM")
        );
    }

    @Test
    void rejectsNonAsciiLetters() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new CountryCode("éV")
        );
    }
}
```

The `storesNormalizedValue` test matters because merely checking that the constructor does not throw fails to prove the component was saved in normalized form. Assert on the accessor to verify the actual result.

Using `Locale.ROOT` provides consistent uppercasing independent of the host machine's default locale. The regex rule in this example intentionally accepts only two ASCII letters; if the domain requires Unicode, define a different rule explicitly and test accordingly.

## 8. Testing the Order of Normalization and Validation

Processing order can change outcomes. If the requirement is to accept strings with surrounding whitespace while requiring non-empty content after trimming, normalize first and check emptiness afterward.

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

Cases to test:

| Input | After normalization | Outcome |
| --- | --- | --- |
| `"  linh  "` | `"linh"` | Accept, store `"linh"` |
| `"linh"` | `"linh"` | Accept |
| `"   "` | `""` | Reject |
| `""` | `""` | Reject |
| `null` | No value | Throw `NullPointerException` |

JUnit tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class UserNameTest {

    @Test
    void trimsWhitespaceBeforeStoring() {
        assertEquals("linh", new UserName("  linh  ").value());
    }

    @Test
    void rejectsBlankAfterTrimming() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new UserName("   ")
        );
    }

    @Test
    void rejectsNullInput() {
        assertThrows(
                NullPointerException.class,
                () -> new UserName(null)
        );
    }
}
```

Do not test only raw inputs. A record's contract usually describes the final stored value, so verify the component post-normalization.

## 9. Testing String Length Boundaries

If a component has a length limit, test immediately below the limit, at the limit, and immediately above the limit.

Example record capping codes at 12 UTF-16 code units:

```java
import java.util.Objects;

public record ProductCode(String value) {

    public ProductCode {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty() || value.length() > 12) {
            throw new IllegalArgumentException(
                    "value must contain 1 to 12 UTF-16 code units"
            );
        }
    }
}
```

Test suite:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ProductCodeTest {

    @Test
    void acceptsLengthBelowMaximum() {
        ProductCode code = new ProductCode("ABCDEFGHIJK");

        assertEquals(11, code.value().length());
    }

    @Test
    void acceptsMaximumLength() {
        ProductCode code = new ProductCode("ABCDEFGHIJKL");

        assertEquals(12, code.value().length());
    }

    @Test
    void rejectsLengthAboveMaximum() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new ProductCode("ABCDEFGHIJKLM")
        );
    }
}
```

Note that `String.length()` counts UTF-16 code units, not Unicode code points or user-perceived characters. If business rules limit code points, use `codePointCount`; if limiting perceived characters (grapheme clusters), define that clearly and use appropriate Unicode utilities. Naming the unit of measure in the contract avoids confusion.

## 10. Testing Collections at Size Boundaries

For collection components, test:

- Empty if allowed.
- One element if that is the minimum valid count.
- Exact maximum count.
- One element above the maximum.
- Null collection and null elements per policy.

Example:

```java
import java.util.List;
import java.util.Objects;

public record Tags(List<String> values) {

    public Tags {
        values = List.copyOf(
                Objects.requireNonNull(values, "values")
        );

        if (values.size() > 3) {
            throw new IllegalArgumentException(
                    "values must contain at most 3 elements"
            );
        }
    }
}
```

Testing size boundaries:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;

class TagsTest {

    @Test
    void acceptsEmptyCollection() {
        assertEquals(List.of(), new Tags(List.of()).values());
    }

    @Test
    void acceptsOneElement() {
        assertEquals(List.of("a"), new Tags(List.of("a")).values());
    }

    @Test
    void acceptsMaximumSize() {
        assertEquals(
                3,
                new Tags(List.of("a", "b", "c")).values().size()
        );
    }

    @Test
    void rejectsOneAboveMaximum() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Tags(List.of("a", "b", "c", "d"))
        );
    }
}
```

In this example, `List.copyOf` runs before the size check, so a null collection or null element is rejected with `NullPointerException`. If failure ordering is part of the contract, write dedicated tests for each case. If the collection can be mutated concurrently from another thread, control snapshotting before checking size.

## 11. Testing Inter-Component Relationships

Each component may be valid individually yet violate domain rules in combination.

Example of a date range requiring `start` not to be after `end`:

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

Boundary cases:

- `start` equals `end`: valid if a single-day range is allowed.
- `start` immediately before `end`: valid.
- `start` immediately after `end`: invalid.
- null `start` or `end`: invalid under the required contract.

Tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalDate;

import org.junit.jupiter.api.Test;

class DateRangeTest {

    @Test
    void acceptsSameStartAndEnd() {
        LocalDate day = LocalDate.of(2026, 5, 10);

        DateRange range = new DateRange(day, day);

        assertEquals(day, range.start());
        assertEquals(day, range.end());
    }

    @Test
    void acceptsStartBeforeEnd() {
        LocalDate start = LocalDate.of(2026, 5, 10);
        LocalDate end = start.plusDays(1);

        DateRange range = new DateRange(start, end);

        assertEquals(start, range.start());
        assertEquals(end, range.end());
    }

    @Test
    void rejectsStartAfterEnd() {
        LocalDate start = LocalDate.of(2026, 5, 11);
        LocalDate end = LocalDate.of(2026, 5, 10);

        assertThrows(
                IllegalArgumentException.class,
                () -> new DateRange(start, end)
        );
    }
}
```

Do not test the two components only in isolation. Test the relationship itself at both valid and invalid boundaries.

## 12. Testing Null Data and Malformed Data

For required reference components, test null separately from blank strings or invalid formats.

Example `EmailAddress`:

```java
import java.util.Objects;

public record EmailAddress(String value) {

    public EmailAddress {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty() || !value.contains("@")) {
            throw new IllegalArgumentException(
                    "value must be a non-blank email-like address"
            );
        }
    }
}
```

Tests:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class EmailAddressTest {

    @Test
    void rejectsNull() {
        assertThrows(
                NullPointerException.class,
                () -> new EmailAddress(null)
        );
    }

    @Test
    void rejectsBlank() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new EmailAddress("  ")
        );
    }

    @Test
    void rejectsMissingAtSign() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new EmailAddress("user.example.com")
        );
    }
}
```

This example only illustrates simple contract testing, not a complete Internet-standard email validator. Do not infer that checking for `@` is sufficient for validating real-world email addresses.

## 13. Testing Secondary Constructors and Static Factories

Secondary constructors and factories typically delegate to the canonical constructor. Tests must confirm they produce the same normalized state and do not bypass validation.

Example:

```java
public record PageSize(int value) {

    public PageSize {
        if (value < 1 || value > 200) {
            throw new IllegalArgumentException(
                    "value must be between 1 and 200"
            );
        }
    }

    public PageSize() {
        this(20);
    }

    public static PageSize defaultSize() {
        return new PageSize();
    }
}
```

Tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PageSizeTest {

    @Test
    void constructorAndFactoryUseExpectedDefault() {
        assertEquals(20, new PageSize().value());
        assertEquals(20, PageSize.defaultSize().value());
    }

    @Test
    void canonicalValidationAppliesToEveryCreationPath() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new PageSize(0)
        );
    }
}
```

For factories accepting different input forms, test both the factory's own conversion errors and the canonical constructor's final validation. Do not repeat the entire canonical constructor test suite for every overload if the overloads simply forward; test the distinct behavior each extra creation path introduces.

## 14. Using Parameterized Tests for Case Groups

JUnit Jupiter supports multiple data sources for `@ParameterizedTest`. Common annotations:

| Annotation | When to use |
| --- | --- |
| `@ValueSource` | Simple list of values of the same type |
| `@NullSource` | Testing null input |
| `@EmptySource` | Testing empty strings or collections |
| `@NullAndEmptySource` | Testing both null and empty |
| `@MethodSource` | Needing multiple parameters or complex objects |
| `@CsvSource` | Tabular data with a few simple columns |

Example using `@MethodSource` to test named cases:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class PercentageCasesTest {

    static Stream<Integer> invalidValues() {
        return Stream.of(-1, -100, 101, 200);
    }

    @ParameterizedTest
    @MethodSource("invalidValues")
    void rejectsInvalidValues(int value) {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Percentage(value)
        );
    }
}
```

If you want to express both input and expected outcome, use `Arguments`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class CountryCodeCasesTest {

    static Stream<Arguments> validInputs() {
        return Stream.of(
                Arguments.of("vn", "VN"),
                Arguments.of(" VN ", "VN"),
                Arguments.of("us", "US")
        );
    }

    @ParameterizedTest
    @MethodSource("validInputs")
    void normalizesInput(String input, String expected) {
        assertEquals(expected, new CountryCode(input).value());
    }
}
```

Parameterized tests reduce duplication while keeping test names descriptive of the behavior group. If each case has a distinct meaning or needs custom setup, separate tests may be easier to read.

## 15. Test Normalized Outputs, Not Internal Fields

Record component fields are private. Tests should verify data through public accessors:

```java
CountryCode code = new CountryCode(" vn ");

assertEquals("VN", code.value());
```

There is no need to use reflection to read fields. Testing through the public API verifies exactly what record users observe and avoids coupling to how the compiler stores fields.

For defensively copied collections or arrays, test both directions:

- Mutating the source after record creation does not alter the accessor output.
- Mutating the copy returned by the accessor does not alter subsequent reads.

With nested mutable objects, test deeper per the chosen copy contract. A simple reference comparison or checking only collection size does not prove the data is protected.

## 16. Avoid Tests Coupled to JDK Default Messages

If a constructor defines a stable message and the API commits to it, checking `getMessage()` is fine. However, do not depend on default wording automatically generated by the JDK.

For instance, tests should prefer:

```java
assertThrows(
        NullPointerException.class,
        () -> new UserName(null)
);
```

over checking the default message of a `NullPointerException` thrown from dereferencing. Default wording can change across versions or failure mechanisms.

Similarly, with JDK parsing APIs, check the exception type and contract outcomes. Assert exact messages only if your own application code explicitly supplies and commits to keeping them stable.

## 17. Testing Time and Environment-Dependent Data

Do not let boundary tests depend on the current date/time, default time zone, or host machine's default locale.

For example, a record with a factory for the current date should accept a `Clock` so tests can control time:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public record ReportDay(LocalDate value) {

    public ReportDay {
        value = Objects.requireNonNull(value, "value");
    }

    public static ReportDay today(Clock clock) {
        Objects.requireNonNull(clock, "clock");
        return new ReportDay(LocalDate.now(clock));
    }
}
```

Test using a fixed clock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

class ReportDayTest {

    @Test
    void usesProvidedClock() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-05-10T10:00:00Z"),
                ZoneOffset.UTC
        );

        ReportDay day = ReportDay.today(clock);

        assertEquals(LocalDate.of(2026, 5, 10), day.value());
    }
}
```

The test does not depend on the actual run date. Similarly, use `Locale.ROOT` for technical normalization when the contract does not depend on system language.

## 18. Common Mistakes When Testing Constructors

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only one valid value in the middle of the range | Misses off-by-one comparison signs at boundaries. | Test min, max, and values just outside bounds. |
| Testing only the lower boundary | Misses bugs at the upper boundary. | Test both ends of the range. |
| Not testing null separately | Fails to confirm the required-reference contract. | Add null tests for reference components. |
| Only asserting the constructor does not throw | Unknown whether the normalized value was stored. | Assert accessor output after creation. |
| Comparing BigDecimal with `equals` when scale does not matter | Tests may fail on numerically equal values with different scales. | Use `compareTo` or test scale per contract. |
| Ignoring NaN and infinity | Floating-point validation can admit non-finite data. | Check `Double.isFinite` or `Float.isFinite`. |
| Using `Math.abs` to validate int bounds | `Integer.MIN_VALUE` can bypass checks due to overflow. | Compare directly against negative and positive bounds. |
| Testing components only individually | Misses invalid inter-component relationships. | Add tests for valid and invalid combinations. |
| Tests depending on current date or locale | Outcomes differ across developer machines and CI. | Inject `Clock` and use `Locale.ROOT` where appropriate. |
| Testing every implementation detail | Brittle tests that hinder refactoring. | Test observable contract via accessors and exceptions. |

## 19. Practice Exercises

### Exercise 1: Boundary values for `Percentage`

Record `Percentage(int value)` accepts 0 through 100. List at least six values to test along with expected outcomes.

**Answer:**

| Value | Outcome |
| --- | --- |
| `-1` | Reject |
| `0` | Accept |
| `1` | Accept |
| `99` | Accept |
| `100` | Accept |
| `101` | Reject |

### Exercise 2: Testing normalization

Record `UserName(String value)` calls `strip()` and rejects empty strings. Write tests proving `"  linh  "` is stored as `"linh"` and `"   "` is rejected.

**Reference answer:**

```java
assertEquals("linh", new UserName("  linh  ").value());

assertThrows(
        IllegalArgumentException.class,
        () -> new UserName("   ")
);
```

### Exercise 3: Spotting a NaN bug

A record `Ratio(double value)` only checks `value < 0 || value > 1`. What case can slip through, and how should it be tested?

**Answer:** `Double.NaN`, because less-than and greater-than comparisons with NaN both return false. Add a `Double.isFinite(value)` check and test NaN alongside both infinities.

### Exercise 4: Testing maximum collection size

Record `Tags(List<String> values)` allows up to three elements and permits an empty list. List the sizes to test.

**Answer:** 0, 1, 3, and 4 elements. Sizes 0, 1, and 3 are accepted; 4 is rejected. Also test a null collection and null elements per `List.copyOf` policy.

### Exercise 5: Relationship between two dates

Record `DateRange(start, end)` requires `start` not to be after `end`. Choose three boundary cases and their outcomes.

**Answer:**

- `start` equals `end`: accepted if a single-day/empty range is allowed.
- `start` immediately before `end`: accepted.
- `start` immediately after `end`: throws `IllegalArgumentException`.

## Key Takeaways

Record constructor tests should cover equivalence groups, both boundaries, and values immediately outside the valid range. For reference data, test null, blank strings, and malformed formats separately. For compact constructors with normalization, always verify the final stored value through the accessor. Watch out for NaN, infinity, integer overflow, BigDecimal scale, and relationships across multiple components. Use parameterized tests when multiple cases share one rule while keeping tests focused on the record's public contract.

## References

- [JUnit Jupiter User Guide — Parameterized Tests](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parameterized-tests).
- [JUnit Jupiter User Guide — Assertions](https://junit.org/junit5/docs/current/user-guide/#writing-tests-assertions).
- [Java API — Double.isFinite](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Double.html#isFinite(double)).
- [Java API — Math.nextDown and Math.nextUp](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html).
- [Java API — BigDecimal.compareTo](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html#compareTo(java.math.BigDecimal)).
- [Java API — Math exact arithmetic methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html).
- [Java Language Specification — Java SE 26, `8.10` Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
