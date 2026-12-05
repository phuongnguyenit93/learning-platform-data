# Range, inclusive/exclusive bounds, and unbounded ranges

`org.springframework.data.domain.Range<T>` represents a range of values using a lower bound and an upper bound. Each bound can be inclusive of the boundary value, exclusive of the boundary value, or unbounded. As a result, a condition such as "price from 100 to less than 500" is expressed more clearly than with a pair of variables where the reader has to guess whether the endpoints are included.

This lesson belongs to the **Shared Data Types** chapter of the **SPRING_DATA_COMMONS** module. The focus is on range semantics and how to translate a range into accurate data conditions. Commons provides the shared value object; whether a specific repository, derived query, or store accepts and executes `Range` still depends on that module's integration support.

## 1. A range consists of two bounds with independent meaning

Given two values a and b, we need to know:

1. Does a lower bound exist?
2. If so, is a value equal to a included or excluded?
3. Does an upper bound exist?
4. If so, is a value equal to b included or excluded?

Common mathematical notation:

| Notation | Meaning |
| --- | --- |
| `[a, b]` | a ≤ x ≤ b |
| `(a, b)` | a < x < b |
| `(a, b]` | a < x ≤ b |
| `[a, b)` | a ≤ x < b |

Square brackets include the boundary value; parentheses exclude the boundary value.

For example, the price range `[100, 500)` includes 100, 250, and 499.99, but excludes 500. This differs from `[100, 500]` specifically at the upper boundary value, a small notational difference that can change query results.

`Range` is a value object representing the bounds, not a collection containing all intermediate values. It does not generate number sequences, increment by a step, or access the database.

## 2. Creating the four types of finite ranges

Import the correct Spring Data type:

```java
import org.springframework.data.domain.Range;
```

The factory methods correspond directly to the semantics:

```java
Range<Integer> closed = Range.closed(5, 10);
Range<Integer> open = Range.open(5, 10);
Range<Integer> leftOpen = Range.leftOpen(5, 10);
Range<Integer> rightOpen = Range.rightOpen(5, 10);
```

| Expression | Range | Includes 5? | Includes 7? | Includes 10? |
| --- | --- | --- | --- | --- |
| `Range.closed(5, 10)` | `[5, 10]` | Yes | Yes | Yes |
| `Range.open(5, 10)` | `(5, 10)` | No | Yes | No |
| `Range.leftOpen(5, 10)` | `(5, 10]` | No | Yes | Yes |
| `Range.rightOpen(5, 10)` | `[5, 10)` | Yes | Yes | No |

In the name `leftOpen`, "left" refers to the left side, i.e., the lower bound. In `rightOpen`, "right" refers to the right side, i.e., the upper bound. Do not misread "open" as "unbounded": an open bound still has a boundary value, it simply excludes that exact value.

The factory methods and containment-checking overloads are documented in the [Range API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Range.html).

### 2.1. A range containing a single integer

```java
Range<Integer> exactlySeven = Range.just(7);

boolean containsSeven = exactlySeven.contains(7); // true
boolean containsEight = exactlySeven.contains(8); // false
```

In this case, `just(7)` corresponds to `[7, 7]`. Two equal bounds do not automatically make a range empty; it also depends on whether the bounds are inclusive or exclusive.

### 2.2. Not every empty range can be detected just by comparing endpoints

Under natural ordering:

```text
[7, 7]  contains the value 7
(7, 7)  contains no values
[7, 7)  contains no values
```

Additionally, `(5, 6)` contains no integers, yet it contains decimal numbers such as 5.5 if the value domain is decimal numbers.

A check for "does the range contain any elements?" must consider the data domain, ordering, and bound semantics. Do not blindly apply integer rules to money, dates, or another domain type.

## 3. Range.Bound represents a single bound

Bounds can be created explicitly:

```java
import org.springframework.data.domain.Range;
import org.springframework.data.domain.Range.Bound;

Bound<Integer> lower = Bound.inclusive(5);
Bound<Integer> upper = Bound.exclusive(10);

Range<Integer> range = Range.of(lower, upper);
```

The range above is `[5, 10)`. An alternative way using the builder:

```java
Range<Integer> range = Range
        .from(Bound.inclusive(5))
        .to(Bound.exclusive(10));
```

Both approaches keep each bound's decision separate, especially when bounds are built from dynamic filters.

### 3.1. Reading bound state

```java
Range<Integer> range = Range.rightOpen(5, 10);

Bound<Integer> lower = range.getLowerBound();
Bound<Integer> upper = range.getUpperBound();

boolean lowerHasValue = lower.isBounded();   // true
boolean lowerIncludes = lower.isInclusive(); // true
Integer lowerValue = lower.getValue().orElseThrow(); // 5

boolean upperIncludes = upper.isInclusive(); // false
```

`getValue()` returns `Optional<T>`. Check whether the bound is bounded before requiring a mandatory value.

For an unbounded bound, do not interpret the inclusive flag in isolation as if there were an actual boundary value. An unbounded bound without a value is a different state from an inclusive or exclusive bound at a specific value. These methods belong to the [Range.Bound API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Range.Bound.html).

### 3.2. Do not use null to create a bounded endpoint

Calls that create a valued bound require a non-null value:

```text
Bound.inclusive(null) does not represent "no bound".
Range.closed(min, null) is not a range with only a lower bound.
```

To omit a bound, use the corresponding unbounded factory method. This makes the intent explicit and avoids ambiguity between missing data and a valid domain value.

## 4. Ranges unbounded on one or both sides

### 4.1. No lower bound

```java
Range<Integer> atMostTen =
        Range.leftUnbounded(Bound.inclusive(10));

Range<Integer> lessThanTen =
        Range.leftUnbounded(Bound.exclusive(10));
```

Meaning:

| Expression | Range | Condition |
| --- | --- | --- |
| `leftUnbounded(inclusive(10))` | `(-∞, 10]` | x ≤ 10 |
| `leftUnbounded(exclusive(10))` | `(-∞, 10)` | x < 10 |

### 4.2. No upper bound

```java
Range<Integer> atLeastFive =
        Range.rightUnbounded(Bound.inclusive(5));

Range<Integer> greaterThanFive =
        Range.rightUnbounded(Bound.exclusive(5));
```

Meaning:

| Expression | Range | Condition |
| --- | --- | --- |
| `rightUnbounded(inclusive(5))` | `[5, +∞)` | x ≥ 5 |
| `rightUnbounded(exclusive(5))` | `(5, +∞)` | x > 5 |

### 4.3. Unbounded on both sides

```java
Range<Integer> allIntegers = Range.unbounded();

boolean containsNegative = allIntegers.contains(-100); // true
boolean containsPositive = allIntegers.contains(100);  // true
```

It can also be created from two unbounded bounds:

```java
Range<Integer> allIntegers = Range.of(
        Bound.<Integer>unbounded(),
        Bound.<Integer>unbounded());
```

The ∞ symbols here carry mathematical meaning only. You do not need to—and should not—replace them with sentinel values such as `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, or a far-future date to represent "no bound".

A maximum value is still a finite value of that type. When the data type or domain policy changes, a sentinel value may no longer accurately express the intent.

### 4.4. Unbounded does not mean accepting null

`Range.unbounded()` is not a contract requiring `contains(null)` to return true. The containment API requires a non-null reference value.

If a database column is nullable, the application must define separately how the range filter handles null records. Omitting comparison predicates in a query and calling `Range.contains` in Java do not automatically produce the same null contract.

## 5. Checking whether a value falls within a range

### 5.1. Types with a suitable natural ordering

```java
Range<Integer> interval = Range.rightOpen(5, 10);

boolean a = interval.contains(4);  // false
boolean b = interval.contains(5);  // true
boolean c = interval.contains(9);  // true
boolean d = interval.contains(10); // false
```

Semantically, the value must satisfy both sides:

```text
Satisfies lower bound AND satisfies upper bound
```

If one side is unbounded, that side adds no comparison constraint. This implementation is shown in the [Range source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/domain/Range.java).

### 5.2. Using a Comparator when ordering needs to be specified

`Range<T>` does not force T to implement a specific Comparable interface at the class declaration level. You can supply a comparator when checking containment:

```java
import java.util.Comparator;

Range<String> names = Range.closed("an", "minh");

boolean included = names.contains(
        "Binh",
        String.CASE_INSENSITIVE_ORDER);
```

The result is determined by the chosen comparator, not by some notion of an ordering "correct for every language". For accented text or specific collation requirements, define the appropriate comparison policy.

An example with dates:

```java
import java.time.LocalDate;
import java.util.Comparator;

Range<LocalDate> dates = Range.rightOpen(
        LocalDate.of(2026, 11, 1),
        LocalDate.of(2026, 12, 1));

boolean included = dates.contains(
        LocalDate.of(2026, 11, 25),
        Comparator.naturalOrder());
```

The single-parameter convenience overload accepts `Comparable<T>`. Meanwhile, `LocalDate` implements `Comparable<ChronoLocalDate>`, so passing a comparator explicitly also avoids running into this generic difference. The type hierarchy and semantics of timezone-less dates are described in the [LocalDate API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/LocalDate.html).

Use the same ordering rule when validating bounds and when checking values. Changing the comparator between the two steps can cause the "lower bound" to no longer precede the "upper bound".

## 6. Validating bound order yourself

Do not treat the ability to construct a `Range` as proof that the lower bound is less than or equal to the upper bound.

For example:

```java
Range<Integer> reversed = Range.closed(10, 5);
```

Do not rely on this factory to automatically swap 10 and 5 or raise an ordering error for the application. In the referenced implementation, range creation focuses on holding the two bound objects; enforcing ordering policy is the caller's responsibility.

An ordering validation helper can be written as:

```java
import java.util.Comparator;
import java.util.Objects;
import java.util.Optional;

import org.springframework.data.domain.Range;

static <T> void requireOrdered(
        Range<T> range,
        Comparator<T> comparator) {

    Objects.requireNonNull(range);
    Objects.requireNonNull(comparator);

    Optional<T> lower = range.getLowerBound().getValue();
    Optional<T> upper = range.getUpperBound().getValue();

    if (lower.isPresent()
            && upper.isPresent()
            && comparator.compare(
                    lower.orElseThrow(),
                    upper.orElseThrow()) > 0) {

        throw new IllegalArgumentException(
                "Lower bound must not exceed upper bound");
    }
}
```

Place this helper in an application class. It only verifies the order of two finite values; it does not assert that the range contains elements.

If the use case forbids empty ranges, add the corresponding policy. Equal endpoints with an exclusive bound is one checkable case; an integer range `(5, 6)` also requires understanding the integer domain. Do not conflate all of these rules into a general claim that "lower ≤ upper is enough".

Do not silently fix reversed-bound inputs if the API contract requires rejecting them. Silently swapping them can turn an input error into a query that differs from the user's intent.

## 7. Price range example with BigDecimal

### 7.1. Using an appropriate decimal type

```java
import java.math.BigDecimal;

import org.springframework.data.domain.Range;

Range<BigDecimal> prices = Range.rightOpen(
        new BigDecimal("100.00"),
        new BigDecimal("500.00"));

boolean atLower = prices.contains(
        new BigDecimal("100.00")); // true

boolean atUpper = prices.contains(
        new BigDecimal("500.00")); // false
```

For money, choose an appropriate type and rounding policy instead of accidentally introducing binary floating-point representation errors into bounds. Currency, unit, and accepted scale remain domain rules; `Range<BigDecimal>` does not automatically know whether two numbers use the same currency.

`BigDecimal.compareTo` compares numeric value, whereas `equals` also considers representation with scale. Therefore, range containment checks and value object equality comparisons should not be treated as the same operation. See the [BigDecimal API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).

### 7.2. Converting optional bounds from an API contract

Suppose an API has the following conventions:

```text
minPrice is present -> inclusive lower bound
maxPrice is present -> inclusive upper bound
Corresponding parameter is absent -> unbounded on that side
Finite prices must be non-negative
If both are present -> minPrice must not exceed maxPrice
```

This can be converted to a Range:

```java
import java.math.BigDecimal;

import org.springframework.data.domain.Range;
import org.springframework.data.domain.Range.Bound;

static Range<BigDecimal> toPriceRange(
        BigDecimal minPrice,
        BigDecimal maxPrice) {

    if ((minPrice != null && minPrice.signum() < 0)
            || (maxPrice != null && maxPrice.signum() < 0)) {

        throw new IllegalArgumentException(
                "Price bounds must not be negative");
    }

    if (minPrice != null
            && maxPrice != null
            && minPrice.compareTo(maxPrice) > 0) {

        throw new IllegalArgumentException(
                "minPrice must not exceed maxPrice");
    }

    Bound<BigDecimal> lower = minPrice == null
            ? Bound.unbounded()
            : Bound.inclusive(minPrice);

    Bound<BigDecimal> upper = maxPrice == null
            ? Bound.unbounded()
            : Bound.inclusive(maxPrice);

    return Range.of(lower, upper);
}
```

Null here is only a way to represent an absent parameter at the conversion boundary. After conversion, the unbounded state is represented by `Bound.unbounded()`, not a finite bound with a null value.

If the API allows choosing inclusive or exclusive bounds, add separate input parameters and validation. Do not silently turn `maxPrice` into an exclusive bound just because another endpoint uses a half-open range.

## 8. Half-open time intervals for partitioning periods

A useful representation for period-based reporting is:

```text
[start, nextStart)
```

For example, two consecutive intervals:

```text
[2026-11-01, 2026-12-01)
[2026-12-01, 2027-01-01)
```

An instant right at the start of December belongs only to the second interval. You do not need to subtract one nanosecond from the next month's boundary to avoid boundary overlap.

If data is stored as `Instant`, convert local dates using the business time zone:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

import org.springframework.data.domain.Range;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = LocalDate.of(2026, 11, 1)
        .atStartOfDay(businessZone)
        .toInstant();

Instant endExclusive = LocalDate.of(2026, 12, 1)
        .atStartOfDay(businessZone)
        .toInstant();

Range<Instant> november =
        Range.rightOpen(start, endExclusive);
```

Do not assume a local date is a UTC timestamp. In regions with daylight saving time transitions, you should also not compute the next day's start by adding a fixed number of hours to an instant and assuming all days have the same length.

Database and driver timestamp precision must still be considered when translating bounds into queries. Half-open intervals avoid depending on guessing the "last storable moment" of a day.

## 9. Map transforms bound values without proving new semantics

`Range.map` applies a conversion function to the bound values. For example:

```java
Range<Integer> input = Range.rightOpen(10, 20);

Range<Long> converted = input.map(Integer::longValue);
```

This conversion preserves value order, so the new range has the corresponding meaning `[10L, 20L)`.

However, not every function preserves order:

```text
[10, 20) then transform each bound with x -> -x
    -> the two bound values become -10 and -20
```

The true image of the original range under negation is `(-20, -10]`. Mapping both bounds as above does not automatically produce that result. You must re-evaluate both bound positions and inclusive/exclusive flags if you actually want to transform the value set.

Also note: if the mapper returns null for a bound value, the API converts that bound into an unbounded one. Do not use a "return null on parse error" function to map a bound and assume the query still keeps the original scope.

`map` does not verify monotonicity, units, or business rules of the conversion function. Bound mapping details, including the null-return case, are documented in [Range.Bound.map](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Range.Bound.html#map(java.util.function.Function)).

## 10. Translating ranges to queries must preserve semantics

For a property x:

| Bound | Semantically equivalent query condition |
| --- | --- |
| Inclusive lower bound a | x ≥ a |
| Exclusive lower bound a | x > a |
| Inclusive upper bound b | x ≤ b |
| Exclusive upper bound b | x < b |
| Unbounded | Add no condition for that side |

Both sides are combined with AND. For example, `[100, 500)` must keep the upper bound excluding 500 rather than turning into a comparison inclusive on both ends simply because the query method name contains "between".

Do not assume every `Between` derived query method across all stores understands inclusive/exclusive bounds or accepts `Range<T>` directly. Check the contract of the specific module. If the store lacks that integration, the application must translate the bounds into criteria, predicates, or another supported query mechanism.

Several limitations should be kept clear:

- `Range` does not automatically register HTTP converters for arbitrary types T.
- A property of type `Range` does not automatically become a native database range type.
- Query by Example does not automatically turn a probe field into arbitrary range conditions.
- Output projections do not alter the query's bound semantics.
- Auditing metadata such as creation time only filters accurately by range when using the right temporal type, time zone, and store query support.

Do not load all data and call `contains` in Java as a default substitute for a bounded query. Filtering after pagination can also cause the page content and total element count to describe two different result sets.

An unbounded range also does not remove other mandatory conditions such as tenant, read permissions, or business scope. It only places no bounds on the property under consideration.

## 11. Scenarios to verify

For a finite range, boundary values are usually more important than a value deep inside:

| Scenario | What to verify |
| --- | --- |
| Value immediately below lower bound | Not included under the chosen ordering |
| Value equal to lower bound | Depends on inclusive or exclusive bound |
| Interior value | Satisfies both bounds |
| Value equal to upper bound | Depends on inclusive or exclusive bound |
| One side unbounded | No comparison condition generated for that side |
| Both sides unbounded | Not replaced by finite sentinel values |
| Equal bounds | Distinguish a single-point range from an empty range |
| Lower bound exceeds upper bound | Handled according to validation policy |
| Range between two consecutive integers | Consider the data domain when concluding emptiness |
| Null value | Has an explicit policy, not treated as a point in the range |
| Type conversion or mapping bounds | Preserves order, units, and bound inclusivity |
| Translation to store | Comparison semantics are not altered at either end |
| Splitting time into consecutive periods | No duplicate or missing data at adjacent boundaries |

Choosing the right bound type turns a vague condition into a clear contract. Afterward, the application must still validate inputs and ensure the repository executes the exact range represented.
