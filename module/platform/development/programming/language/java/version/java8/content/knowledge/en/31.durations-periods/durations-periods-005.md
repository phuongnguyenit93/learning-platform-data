# Negative Intervals, Zero Values, and normalized in Java

> **Topic:** Java 8 — Durations and Periods. This article explains **negative Durations**, **Periods with negative fields**, how to recognize **zero values**, and the exact meaning of **normalization**. All `java.time` APIs used were introduced in Java 8 and remain helpful in current JDK versions.

## 1. Why Understand Negative Signs, Zero, and Normalization?

An application may need to handle scenarios such as:

- End time is earlier than start time: the difference is **negatively** directed, not always an error.
- Two points coincide: the interval is genuinely **zero**.
- A user enters **15 months**: the system wants to display **1 year 3 months**.
- External data contains **1 year and -12 months**: inspecting individual fields does not show zero, yet converting to total months cancels out.
- A counter has **-1 nanosecond**: converting to `long milliseconds` can yield `0`, even though the original value is negative.

To avoid mishandling them, distinguish the **two duration/period types**:

| Criterion | `Duration` | `Period` |
| --- | --- | --- |
| Units | Seconds and nanoseconds | Calendar years, months, days |
| Common uses | Timeouts, elapsed time, intervals between `Instant`s | Monthly renewals, calendar terms, adding days/months/years |
| Can be negative? | Yes, total time less than 0 | Yes, individual fields can be negative |
| Zero value | Total time is exactly 0 seconds | All 3 fields (years/months/days) are 0 |
| Normalization | Seconds/nanos are normalized **directly in factories and arithmetic** | Call `Period.normalized()` to normalize **years/months** |
| `normalized()` | **Not present** | **Present** |
| One day | `ofDays(1)` means 24 standard hours | `ofDays(1)` means one calendar day |
| Has natural ordering? | `Duration` is `Comparable` | No general length ordering among `Period`s |

Both `Duration` and `Period` are **immutable value-based classes**. Use `equals` to compare values; do not use `==` to infer whether two values are the same or different.

### 1.1. Directed Intervals

The difference between two points in time always carries a **direction**:

~~~java
Instant start = Instant.parse("2025-07-02T10:00:00Z");
Instant end = Instant.parse("2025-07-02T09:58:30Z");

Duration delta = Duration.between(start, end);
System.out.println(delta.getSeconds()); // -90
~~~

This is an **illustrative snippet**, requiring imports for `java.time.Instant` and `java.time.Duration`. Because `end` precedes `start` by 90 seconds, the difference is negative.

Do not blindly call `abs()` when the negative sign conveys information like "overdue", "occurred before milestone", or "out-of-order data".

## 2. How Are Negative Durations Represented?

### 2.1. The Seconds and Nano-of-Second Pair

`Duration` stores a length as:

~~~text
totalSeconds = getSeconds() + getNano() / 1_000_000_000.0

getSeconds(): long
getNano()   : int, from 0 to 999_999_999
~~~

The diagram above illustrates the arithmetic; in code requiring nanosecond precision, **do not convert to `double`** because rounding can occur. Key fact to remember: **`getNano()` is never negative**.

Example of `-0.5 seconds`:

~~~java
Duration minusHalf = Duration.ofMillis(-500);

System.out.println(minusHalf.getSeconds()); // -1
System.out.println(minusHalf.getNano());    // 500000000
System.out.println(minusHalf.isNegative()); // true
~~~

The total value is `-1 second + 500,000,000 nanoseconds = -0.5 seconds`. This representation is **by contract**, not a bug.

### 2.2. Special Case: Minus One Nanosecond

~~~java
Duration oneNanoBack = Duration.ofNanos(-1);

System.out.println(oneNanoBack.getSeconds()); // -1
System.out.println(oneNanoBack.getNano());    // 999999999
System.out.println(oneNanoBack.toNanos());    // -1
~~~

Java stores `-1 ns` as `-1 second + 999,999,999 ns`. If a protocol transmits a `seconds/nanos` pair separately, **never assume the nanosecond part shares the sign of the total Duration**.

### 2.3. Factory ofSeconds Automatically Normalizes nanoAdjustment

`Duration.ofSeconds(seconds, nanoAdjustment)` accepts `nanoAdjustment` values that can be negative or larger than one billion; the factory brings the result into a valid seconds/nanos pair:

~~~java
Duration a = Duration.ofSeconds(1, -1_000_000_000L);
Duration b = Duration.ZERO;

System.out.println(a.equals(b)); // true
System.out.println(a.getSeconds()); // 0
System.out.println(a.getNano()); // 0
~~~

Another example:

~~~java
Duration almostOneSecond =
        Duration.ofSeconds(1, -1L);

// Almost one second, short by exactly 1 nanosecond.
// getSeconds() == 0, getNano() == 999999999.
~~~

These two snippets are **Java 8 illustrations**. You do not need to write modulo division for negative values yourself when the API handles internal normalization.

### 2.4. Duration Does Not Have normalized()

**There is no `Duration.normalized()` method in Java 8.** Unlike `Period`, `Duration` maintains a normalized seconds/nanos pair from creation.

~~~java
// Wrong because the method does not exist:
// Duration.ofNanos(-1).normalized();

// Right: construct via factory.
Duration result = Duration.ofSeconds(0, -1);
~~~

The invalid line is clearly **commented out** so it does not affect the example. `result` represents `-1 ns` following the same normalization rule above.

## 3. Duration.ZERO and isZero/isNegative Checks

### 3.1. Zero Is an Exact Value

`Duration.ZERO` is 0 seconds and 0 nanoseconds:

~~~java
Duration zero = Duration.ZERO;

System.out.println(zero.isZero());         // true
System.out.println(zero.isNegative());     // false
System.out.println(zero.equals(
        Duration.ofSeconds(1, -1_000_000_000L))); // true
~~~

You can use `Duration.ofSeconds(0)` or `Duration.parse("PT0S")` to create a zero value. `Duration.ZERO` is a convenient constant, yet **do not use `==` to check equality** among value-based objects.

### 3.2. isNegative Differs from isZero

~~~java
Duration earlier = Duration.ofSeconds(-2);
Duration exactlyZero = Duration.ZERO;
Duration later = Duration.ofSeconds(2);

System.out.println(earlier.isNegative());   // true
System.out.println(exactlyZero.isNegative()); // false
System.out.println(exactlyZero.isZero());    // true
System.out.println(later.isNegative());     // false
~~~

`Duration.isNegative()` asks whether **the total interval is less than 0**, rather than merely checking an arbitrary field like `Period`. If you need a three-way check, use `compareTo(Duration.ZERO)`:

~~~java
int compare = d.compareTo(Duration.ZERO);

if (compare < 0) {
    // Negative interval.
} else if (compare == 0) {
    // Zero interval.
} else {
    // Positive interval.
}
~~~

This is an **illustrative snippet**, assuming `d` is an existing `Duration`. Do not assume `compareTo` always returns strictly `-1` or `1`; only the sign of the result matters.

### 3.3. Pitfall When Inspecting toMillis()

`Duration.toMillis()` converts a `Duration` into `long` milliseconds, discarding fractions smaller than one millisecond. If the `Duration` has a magnitude under one millisecond, the returned number can be 0:

~~~java
Duration tiny = Duration.ofNanos(-1);

System.out.println(tiny.isNegative()); // true
System.out.println(tiny.isZero());     // false
System.out.println(tiny.toMillis());   // 0
~~~

`toMillis() == 0` **is not equivalent to** `isZero() == true`. This is critical in timeout logic, TTLs, latency metrics, and micro/nanosecond-accurate deadlines.

If an application intentionally operates at millisecond resolution, it needs **an explicit rounding/truncation policy and handling for sub-millisecond intervals**, rather than implicitly treating all such values as true zero.

### 3.4. toNanos and Overflow

`Duration.toNanos()` calculates the total nanoseconds as a single `long`. Not every valid `Duration` can be represented in one `long` of nanoseconds because `Duration`'s range is vast. The API can throw `ArithmeticException` on overflow.

Likewise, `toMillis()` can overflow for extremely long `Duration`s. To serialize large durations while retaining nanoseconds, use the `(getSeconds(), getNano())` pair or a contracted Duration string, validated on the receiving side.

## 4. abs, negated, Addition/Subtraction, and Overflow

### 4.1. abs Takes the Non-Negative Magnitude

~~~java
Duration d = Duration.ofSeconds(-90);
Duration positiveMagnitude = d.abs();

System.out.println(positiveMagnitude.getSeconds()); // 90
~~~

`abs()` fits when business logic needs **an absolute deviation**, such as the magnitude of difference from a target. However, for `remainingUntilDeadline`, flipping negative to positive can hide overdue status.

### 4.2. negated Reverses Direction

~~~java
Duration d = Duration.ofMinutes(-2);
Duration reversed = d.negated();

// reversed represents +2 minutes; d is unchanged.
~~~

`negated()` differs from `abs()`: when the input is positive, `negated()` turns it negative, whereas `abs()` stays positive.

### 4.3. Opposite-Sign Amounts Can Cancel Out

~~~java
Duration a = Duration.ofMinutes(-3);
Duration b = Duration.ofMinutes(3);

Duration combined = a.plus(b);
System.out.println(combined.isZero()); // true
~~~

`Duration` is immutable, so `a` and `b` are unchanged. The zero result is stored in canonical form, retaining no sign from the original amounts.

### 4.4. Finite Numeric Range

`Duration` stores seconds in a `long`. Operations such as `negated`, `abs`, addition, or multiplication can throw `ArithmeticException` when exceeding the representable range.

~~~java
Duration smallestWholeSeconds =
        Duration.ofSeconds(Long.MIN_VALUE);

// Executing the following call would throw ArithmeticException:
// smallestWholeSeconds.negated();
~~~

This is an **illustrative snippet that does not execute the failing call**. `Long.MIN_VALUE` has no representable positive opposite in `long`. Do not try to "fix" it by calling `Math.abs(Long.MIN_VALUE)`: that does not turn it into a positive number either.

## 5. Negative Period Has Different Meaning from Negative Duration

`Period` is a calendar amount with three fields:

~~~java
int years = period.getYears();
int months = period.getMonths();
int days = period.getDays();
~~~

This is an **illustrative snippet**, assuming `period` is an existing `Period`.

### 5.1. Fields Can Have Different Signs

`Period.of(years, months, days)` accepts separate fields. A single value can contain **positive years and negative months**:

~~~java
Period mixed = Period.of(1, -1, 0);
~~~

It has `1 year`, `-1 month`, `0 days`. `Period` **does not automatically normalize into 11 months** upon creation.

### 5.2. Period.isNegative Checks Whether *Any Field Is Negative*

This is the key difference from `Duration`:

~~~java
Period mixed = Period.of(1, -1, 0);

System.out.println(mixed.isNegative());              // true
System.out.println(mixed.normalized());              // P11M
System.out.println(mixed.normalized().isNegative()); // false
~~~

The original has a negative month field, so `isNegative` returns `true` even though total years/months correspond to +11 months. The normalized form has only 11 positive months, so it returns `false`.

**Do not interpret `Period.isNegative()` as "the overall value is less than 0 days/seconds"**, especially when `Period` has mixed signs across years, months, and days. A month's length varies with the anchor date.

### 5.3. Period.between Can Return Negative Values

~~~java
LocalDate start = LocalDate.of(2025, 4, 10);
LocalDate end = LocalDate.of(2025, 4, 7);

Period backwards = Period.between(start, end);
// P-3D
~~~

This is an **illustrative snippet**. The end date is three calendar days earlier than the start date. Reversing the argument order makes the result positive three days.

### 5.4. No Universal Length for All Periods

A month does not always equal 30 days:

~~~java
LocalDate jan10 = LocalDate.of(2025, 1, 10);

System.out.println(jan10.plus(Period.ofMonths(1)));
// 2025-02-10

System.out.println(jan10.plus(Period.ofDays(30)));
// 2025-02-09
~~~

`Period` does not provide `Comparable<Period>` with a total order like `Duration`. To compare two calendar terms, **define a reference date and criterion** or restrict comparisons to compatible units in the domain.

## 6. Period.normalized Normalizes Months into Years

### 6.1. The 12-Months-Per-Year Rule

`Period.normalized()` returns **a new Period** with **years and months** normalized by total months. **Days remain untouched**.

Model:

~~~text
totalMonths = years * 12 + months

normalizedYears  = totalMonths / 12
normalizedMonths = totalMonths % 12
normalizedDays   = days
~~~

Integer division and remainder follow Java rules; the resulting fields must fit within the supported data range. The API can throw `ArithmeticException` if years after normalization cannot be represented.

It never converts days into months because months vary in length. `P30D` does not automatically become `P1M`.

### 6.2. Example: 15 Months

~~~java
Period raw = Period.of(0, 15, 2);
Period normalized = raw.normalized();

System.out.println(raw);        // P15M2D
System.out.println(normalized); // P1Y3M2D
~~~

Years change from 0 to 1, months from 15 to 3, and days **stay 2**. Since `Period` is immutable, `raw` is unchanged.

### 6.3. Example: Negative Months

~~~java
Period raw = Period.ofMonths(-13);

System.out.println(raw.normalized()); // P-1Y-1M
~~~

`-13 months` becomes `-1 year and -1 month`. This remains a calendar value, with no default conversion to a fixed number of seconds.

### 6.4. Years and Months with Opposite Signs

~~~java
Period p = Period.of(1, -25, 4);

System.out.println(p.normalized()); // P-1Y-1M4D
~~~

Total months is `12 - 25 = -13`. After normalizing to -1 year -1 month, **+4 days** remain because `normalized` does not touch the days field.

You cannot infer that all components after `normalized()` share the same sign. Mixed-sign data can still exist when days point opposite to years/months.

### 6.5. A Period Can Become Zero After Normalization

~~~java
Period cancellation = Period.of(1, -12, 0);

System.out.println(cancellation.isZero());              // false
System.out.println(cancellation.normalized().isZero()); // true
System.out.println(cancellation.normalized());          // P0D
~~~

Before `normalized`, years is `1` and months is `-12`, so `Period.isZero()` returns `false`. After normalization, total months is 0 and days is also 0, so `P0D` is zero.

This is why logic checking "causes no calendar change when total years/months cancel" might choose `period.normalized().isZero()`, rather than `period.isZero()` alone. Only do so if that is truly the intended business meaning.

### 6.6. Normalization Is Not Automatic in equals

~~~java
Period months = Period.ofMonths(12);
Period years = Period.ofYears(1);

System.out.println(months.equals(years));              // false
System.out.println(months.normalized().equals(years)); // true
~~~

`Period.equals` compares **the three fields years, months, and days**; it does not convert before comparing. Two `Period`s equivalent in total months yet differing in representation can still differ under `equals` and `hashCode`.

If a system wants `P12M` and `P1Y` to be the same business key, normalize per application policy before putting them into a `Set`/`Map`. Conversely, if a contract needs to preserve how the user entered it ("12 months" vs. "1 year"), do not erase the original representation unintentionally.

### 6.7. toTotalMonths Does Not Count Days

~~~java
Period a = Period.of(1, 3, 2);
Period b = Period.of(1, 3, 40);

System.out.println(a.toTotalMonths()); // 15
System.out.println(b.toTotalMonths()); // 15
~~~

Both `Period`s have the same `totalMonths` yet differ in **days**. Do not use `toTotalMonths() == 0` as a check that an entire `Period` is zero; you must still consider days.

### 6.8. Period.normalized Is Not an In-Place Mutator

~~~java
Period raw = Period.ofMonths(15);
raw.normalized(); // Return value ignored: raw is still P15M.

Period canonical = raw.normalized(); // P1Y3M.
~~~

This is an **illustrative snippet**. The method returns a new `Period`; if you want the normalized version, save the return value.

## 7. Period.ZERO and Field-Based Zero

`Period.ZERO` has all three fields (years/months/days) equal to 0. `Period.of(0, 0, 0)` and `Period.parse("P0D")` represent the same value.

~~~java
Period z = Period.ZERO;

System.out.println(z.isZero());      // true
System.out.println(z.isNegative());  // false
System.out.println(z.getYears());    // 0
System.out.println(z.getMonths());   // 0
System.out.println(z.getDays());     // 0
~~~

### 7.1. Structural Zero vs. Zero After Normalization

| Period | `isZero()` | `normalized().isZero()` | Notes |
| --- | --- | --- | --- |
| `P0D` | true | true | All three fields are zero |
| `P1Y-12M` | false | true | Two components cancel out |
| `P12M` | false | false | Equivalent to one year, not zero |
| `P1Y-12M2D` | false | false | Total months is zero, but two days remain |
| `P-3D` | false | false | Minus three days |

This table helps prevent bugs when designing validation or canonicalization. Do **not** apply `normalized` to make a semantically invalid `Period` pass business checks; it merely transforms year/month representation by rule.

### 7.2. Period.negated Flips the Sign of Each Component

~~~java
Period original = Period.of(1, -2, 3);
Period reverse = original.negated();

// reverse: years -1, months +2, days -3.
~~~

`negated()` does not automatically normalize. A value of `Integer.MIN_VALUE` in any of the three fields can cause overflow when negating, throwing `ArithmeticException`.

### 7.3. Period.isNegative Is Not Comparing Total Months Against 0

~~~java
Period mixed = Period.of(1, -1, 0);

System.out.println(mixed.isNegative()); // true
System.out.println(mixed.toTotalMonths()); // 11
~~~

Having a negative month alongside a positive `totalMonths` is completely possible. If an application wants to know whether **total months** is negative or positive **and does not care about days**, express that intent directly using `toTotalMonths()`; if days are present, there is no universal "how long in total" comparison across all start dates.

## 8. ISO-8601 Strings and Negative/Zero

### 8.1. Duration.parse

Forms accepted by the JDK:

| String | Meaning |
| --- | --- |
| `PT0S` | Zero Duration |
| `PT30S` | +30 seconds |
| `-PT30S` | -30 seconds |
| `PT-30S` | -30 seconds in component-sign syntax accepted by Java |
| `PT-0.5S` | -0.5 seconds |
| `PT1H30M` | +90 minutes |
| `-PT1H30M` | -90 minutes |

~~~java
Duration zero = Duration.parse("PT0S");
Duration negative = Duration.parse("-PT1H30M");

System.out.println(zero.isZero());       // true
System.out.println(negative.toMinutes()); // -90
~~~

This is an **illustrative snippet**. Java's parser supports both whole-string signs and, in some cases, per-component signs. When exchanging with non-Java services, standardize the format and test the remote parser rather than assuming every ISO parser accepts the same variants.

### 8.2. Period.parse

Examples:

| String | Meaning |
| --- | --- |
| `P0D` | Zero Period |
| `P1Y2M3D` | One year, two months, three days |
| `P15M` | Fifteen months unnormalized |
| `P-1Y2M` | Minus one year, plus two months |
| `-P1Y2M` | Both years and months negative |
| `P-3D` | Minus three days |

~~~java
Period zero = Period.parse("P0D");
Period months = Period.parse("P15M");

System.out.println(zero.isZero()); // true
System.out.println(months.normalized()); // P1Y3M
~~~

This is an **illustrative snippet**. Do not extract the sign from strings by checking `startsWith("-")`: `P1Y-1M` has a negative sign on months even though the string starts with `P`.

### 8.3. PT0S Differs from P0D

`PT0S` parses to `Duration.ZERO`; `P0D` parses to `Period.ZERO`. They are two distinct data types even though both represent their respective zero values.

An API should define the field/unit type clearly. Converting a `Period` to a `Duration` is not automatic when years/months are involved; you need an anchor start date and, for true elapsed time, an appropriate time zone/offset.

### 8.4. Is Using toString Mandatory in APIs?

`Duration.toString()` and `Period.toString()` return representations compatible with the JDK's own parsers, useful for logging and contracted serialization. However, **support for mixed negative signs can vary across platforms**. For cross-language APIs, establish a versioned format and integration tests.

Do not determine a `Duration`'s sign by inspecting text; call `isNegative`. Do not infer a `Period` is "overall negative" just because `toString()` contains a `-` character.

## 9. Calendar Math vs. Real Time: When Does One Day Not Equal 24 Hours?

### 9.1. Duration.ofDays(1) Is 24 Standard Hours

~~~java
Duration exactDay = Duration.ofDays(1);
System.out.println(exactDay.toHours()); // 24
~~~

### 9.2. Period.ofDays(1) Is One Calendar Day

~~~java
Period calendarDay = Period.ofDays(1);
System.out.println(calendarDay.getDays()); // 1
~~~

These are illustrative snippets. In regions with DST, **one calendar day** can have 23 or 25 real hours, whereas `Duration.ofDays(1)` is always 24 hours.

### 9.3. Example Crossing DST

In `America/New_York`, clocks spring forward on 2024-03-10:

~~~java
ZonedDateTime start = ZonedDateTime.of(
        2024, 3, 9, 12, 0, 0, 0,
        ZoneId.of("America/New_York"));

ZonedDateTime calendarTomorrow =
        start.plus(Period.ofDays(1));

ZonedDateTime after24Hours =
        start.plus(Duration.ofHours(24));
~~~

This is an **illustrative snippet**, requiring imports for `ZonedDateTime` and `ZoneId`. Under the zone rules on that date:

- `calendarTomorrow`: 12:00 on 2024-03-10, which is **23 actual hours** after `start`.
- `after24Hours`: 13:00 on 2024-03-10, exactly **24 actual hours** after `start`.

So name your variables clearly by intent: `oneCalendarDay` vs. `twentyFourHours`. If a deadline is defined as "next day on the local calendar", `Period`/`LocalDate` makes sense; if a TTL requires exactly 24h elapsed, `Duration`/`Instant` fits better.

### 9.4. Duration.between(LocalDateTime, LocalDateTime) Is Unaware of DST

`LocalDateTime` holds only local date/time, without a zone. `Duration.between(localA, localB)` calculates the difference across local values, which **is insufficient to determine true elapsed time across DST**.

When actual elapsed difference is needed, convert points that carry instant semantics into `Instant` and call `Duration.between(instantA, instantB)`. For a local date-time in a DST gap/overlap, an explicit zone/offset selection policy is needed before converting.

## 10. Business Applications of Negative, Zero, and Normalized Values

### 10.1. Deadlines: Remaining, Expired, Overdue

~~~java
Duration remaining =
        Duration.between(nowInstant, deadlineInstant);

if (remaining.isNegative()) {
    // Past deadline.
} else if (remaining.isZero()) {
    // Exactly at deadline.
} else {
    // Before deadline.
}
~~~

This is an **illustrative snippet**, assuming `nowInstant` and `deadlineInstant` already exist. It assumes both instants come from a consistent time system; in distributed systems, clock skew can still affect results.

**Do not automatically call `abs()`**: being 5 minutes overdue would turn into +5 minutes and be misread as "5 minutes remaining".

### 10.2. Timeouts: Negative Is Usually Invalid Input

~~~java
void validateTimeout(Duration timeout) {
    if (timeout == null || timeout.isNegative()) {
        throw new IllegalArgumentException(
                "timeout must be non-negative");
    }
}
~~~

This is an **illustrative method snippet**, not a standalone Java file. For `Duration.ZERO`, specify clearly per target API: zero can mean "do not wait", "immediate deadline", or another default depending on the library.

### 10.3. Monthly Contract Renewals

An input `Period.ofMonths(15)` can be normalized into `P1Y3M` for display or as a canonical key:

~~~java
Period input = Period.ofMonths(15);
Period canonical = input.normalized();
~~~

However, do not normalize if **the raw representation** ("15 months" instead of "1 year 3 months") is legal or business data that must be preserved; if needed, store both the raw input and the normalized value for calculations.

### 10.4. Mixed-Sign Periods Must Be Handled Intentionally

For `Period.of(1, -25, 4)`, total months is negative while days is positive. A question like "is this interval negative or positive" cannot be solved by checking `getDays()` or `isNegative()` and assuming a fixed number of hours. Decide:

- Are mixed-sign `Period`s permitted or rejected?
- Should years/months be normalized before storage?
- Is the days unit handled separately or anchored to a reference date?
- When comparing results, which reference date and calendar apply?

A sound rule should be tested on **month-ends, leap years, and DST** whenever those cases lie within application scope.

### 10.5. Zero Is Not a "Missing Data" Sentinel

`Duration.ZERO` and `Period.ZERO` are meaningful domain values. If an API needs to represent "not computed" or "not provided", use `Optional<Duration>`/`Optional<Period>` or a separate state instead of returning zero and leaving callers unable to distinguish them.

## 11. Complete Example Compilable with Java 8

Save the code below as **NegativeZeroNormalizedDemo.java**. Data in the program is fixed so stdout does not depend on current time, locale, or default time zone.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.Period;

public final class NegativeZeroNormalizedDemo {
    public static void main(String[] args) {
        Duration minusHalf = Duration.ofMillis(-500);

        System.out.println("negative duration = "
                + minusHalf.isNegative());
        System.out.println("duration seconds = "
                + minusHalf.getSeconds());
        System.out.println("duration nanos = "
                + minusHalf.getNano());
        System.out.println("duration text = " + minusHalf);
        System.out.println("absolute duration = "
                + minusHalf.abs());

        Duration tiny = Duration.ofNanos(-1);
        System.out.println("tiny negative = "
                + tiny.isNegative());
        System.out.println("tiny toMillis = "
                + tiny.toMillis());

        Duration cancelled =
                Duration.ofSeconds(1, -1_000_000_000L);
        System.out.println("duration zero = "
                + cancelled.isZero());
        System.out.println("Duration.ZERO text = "
                + Duration.ZERO);
        System.out.println("parse negative minutes = "
                + Duration.parse("-PT1H30M").toMinutes());

        Instant later =
                Instant.parse("2025-07-02T10:00:00Z");
        Instant earlier =
                Instant.parse("2025-07-02T09:58:30Z");
        System.out.println("backwards seconds = "
                + Duration.between(later, earlier).getSeconds());

        Period raw = Period.of(0, 15, 2);
        Period normal = raw.normalized();
        System.out.println("raw period = " + raw);
        System.out.println("normalized period = " + normal);
        System.out.println("total months = "
                + raw.toTotalMonths());
        System.out.println("days preserved = "
                + normal.getDays());

        Period mixed = Period.of(1, -1, 0);
        System.out.println("mixed isNegative = "
                + mixed.isNegative());
        System.out.println("mixed normalized = "
                + mixed.normalized());
        System.out.println("mixed normalized negative = "
                + mixed.normalized().isNegative());

        Period cancelling = Period.of(1, -12, 0);
        System.out.println("cancelling raw zero = "
                + cancelling.isZero());
        System.out.println("cancelling normalized zero = "
                + cancelling.normalized().isZero());
        System.out.println("cancelling normalized text = "
                + cancelling.normalized());

        System.out.println("negative 13 months = "
                + Period.ofMonths(-13).normalized());

        Period threeDaysBack = Period.between(
                LocalDate.of(2025, 4, 10),
                LocalDate.of(2025, 4, 7));
        System.out.println("backwards period = "
                + threeDaysBack);

        Period year = Period.ofYears(1);
        Period twelveMonths = Period.ofMonths(12);
        System.out.println("raw equality = "
                + year.equals(twelveMonths));
        System.out.println("normalized equality = "
                + year.equals(twelveMonths.normalized()));

        LocalDate jan10 = LocalDate.of(2025, 1, 10);
        System.out.println("plus one month = "
                + jan10.plus(Period.ofMonths(1)));
        System.out.println("plus thirty days = "
                + jan10.plus(Period.ofDays(30)));
        System.out.println("duration day hours = "
                + Duration.ofDays(1).toHours());

        System.out.println("parsed Duration.ZERO = "
                + Duration.parse("PT0S").equals(Duration.ZERO));
        System.out.println("parsed Period.ZERO = "
                + Period.parse("P0D").equals(Period.ZERO));
    }
}
~~~

Use JDK 17+ to compile targeting Java 8:

~~~bash
javac --release 8 NegativeZeroNormalizedDemo.java
java NegativeZeroNormalizedDemo
~~~

**Exact stdout with fixed data:**

~~~text
negative duration = true
duration seconds = -1
duration nanos = 500000000
duration text = PT-0.5S
absolute duration = PT0.5S
tiny negative = true
tiny toMillis = 0
duration zero = true
Duration.ZERO text = PT0S
parse negative minutes = -90
backwards seconds = -90
raw period = P15M2D
normalized period = P1Y3M2D
total months = 15
days preserved = 2
mixed isNegative = true
mixed normalized = P11M
mixed normalized negative = false
cancelling raw zero = false
cancelling normalized zero = true
cancelling normalized text = P0D
negative 13 months = P-1Y-1M
backwards period = P-3D
raw equality = false
normalized equality = true
plus one month = 2025-02-10
plus thirty days = 2025-02-09
duration day hours = 24
parsed Duration.ZERO = true
parsed Period.ZERO = true
~~~

### 11.1. Explanation of Each Output Group

1. `-500 milliseconds` has seconds `-1` and nanos `500000000`, totaling `-0.5s`; `abs()` returns `PT0.5S`.
2. `-1 nanosecond` is truly negative, yet when converted to whole milliseconds it truncates to `0`; this is precision loss, not zero.
3. Factory `Duration.ofSeconds(1, -1_000_000_000L)` normalizes to an exact zero Duration; `Duration.ZERO`'s string is `PT0S`.
4. `Duration.parse("-PT1H30M")` gives `-90` minutes. `Duration.between(later, earlier)` gives `-90` seconds.
5. `Period.of(0, 15, 2)` remains `P15M2D` until `normalized()` produces `P1Y3M2D`. Total months is 15, and the 2 days stay untouched.
6. `Period.of(1, -1, 0)` has a negative month field, so `isNegative() == true`; after normalizing to `P11M`, only positive months remain, so it is `false`.
7. `Period.of(1, -12, 0)` is initially not zero field-by-field; after `normalized()`, it becomes `P0D` and `isZero()` is `true`.
8. `Period.ofMonths(-13)` normalizes to `P-1Y-1M`; an end date three days before start date gives `P-3D`.
9. `P1Y` differs from `P12M` under `equals` because their three-field structures differ; normalizing the twelve months makes `equals` return `true`.
10. One month from 2025-01-10 is 2025-02-10, while thirty days gives 2025-02-09.
11. `Duration.ofDays(1)` is 24h, and parsing zero matches each respective type.

## 12. Common Mistakes to Avoid

### Mistake 1 — Thinking getNano() Is Negative for Negative Durations

Wrong: `Duration.ofMillis(-500)` has `getNano() == 500000000`. Right: inspect the normalized seconds/nanos pair or call `isNegative()`.

### Mistake 2 — Using toMillis() == 0 Instead of isZero()

Wrong if the `Duration` has magnitude under 1 ms. `Duration.ofNanos(-1).toMillis() == 0`, yet the `Duration` is still negative. Use `isZero` to check exact zero.

### Mistake 3 — Blindly Calling abs() on Negative Intervals in Deadline Logic

A negative interval can indicate overdue status. Only take `abs()` when business logic genuinely needs magnitude, without hiding time direction.

### Mistake 4 — Confusing Period.isNegative with Negative Total Months

`Period.of(1, -1, 0).isNegative()` is `true` because months is negative, even though `toTotalMonths() == 11`. Understand the per-field check contract.

### Mistake 5 — Thinking Period.of(1, -12, 0).isZero() Is True

Before `normalized`, years and months are non-zero; only after `normalized` is it zero. Clarify whether you need **per-field zero** or zero **after year-month conversion**.

### Mistake 6 — Assuming 12 Months Automatically Equals 1 Year in equals

`Period.ofMonths(12).equals(Period.ofYears(1))` is `false`. If business logic wants them as the same key, canonicalize before comparing/storing.

### Mistake 7 — Assuming normalized Turns 30 Days into 1 Month

No: `Period.normalized()` only adjusts years/months, leaving days untouched. Months have 28–31 days, so days are never automatically converted into months.

### Mistake 8 — Calling Duration.normalized()

The method does not exist. The factory `Duration.ofSeconds(seconds, nanos)` already maintains a valid internal seconds/nanos pair.

### Mistake 9 — Using Period.ofDays(1) as Exactly 24 Elapsed Hours

Across DST it can be 23 or up to 25 actual hours. Use `Period` for calendar math and `Duration` for elapsed time/TTL.

### Mistake 10 — Checking Only toTotalMonths and Ignoring Days

`Period.toTotalMonths()` excludes the days component. A `Period` with total months = 0 can still contain non-zero days.

### Mistake 11 — Using Period to Measure Seconds Without a Reference Date

A month has no fixed number of seconds. You need a date/zone and explicit business contract before converting to elapsed time.

### Mistake 12 — Swapping start/end Without Watching the Sign

`Duration.between(start, end)` and `Period.between(start, end)` are directed operations. Write explicit tests with start after end and start equal to end.

### Mistake 13 — Failing to Check for Overflow

`Duration.toNanos()`, `Duration.negated()`/`abs()`, and `Period.negated()` can throw `ArithmeticException` at numeric bounds. Validate input ranges and handle errors appropriately.

### Mistake 14 — Using == to Compare Value-Based Objects

`Duration` and `Period` are value-based. Use `equals`, `isZero`, or semantic field checks rather than relying on object identity.

### Mistake 15 — Converting Negative Durations to Whole Milliseconds Too Early

Losing sub-millisecond precision can collapse negative, positive, and zero values into the same `0`. Check meaning before lowering resolution.

### Mistake 16 — Using Zero to Represent "No Data Yet"

`Duration.ZERO` and `Period.ZERO` are valid data values. Use a separate state or `Optional` when distinguishing the absence of a measurement.

### Mistake 17 — Checking String Signs Instead of Using the Parser

The string `P1Y-1M` contains a negative sign even though it does not start with a minus sign. Parse with the API and inspect values rather than inferring sign from the first character.

### Mistake 18 — Believing normalized() Mutates the Original Object

`Period.normalized()` returns a new value. Assign/capture the return value if you need the canonical form; `Period` is immutable.

## 13. Essential Testing Checklist

| Scenario | Check |
| --- | --- |
| Zero Duration | `Duration.ZERO.isZero()` is `true`, `isNegative()` is `false` |
| Whole-second negative Duration | `Duration.ofSeconds(-5).isNegative()` is `true` |
| Duration -500ms | `getSeconds = -1` and `getNano = 500000000` |
| Duration -1ns | `isNegative` is `true`, `toMillis` is `0` |
| Factory with opposite-sign nanos | `ofSeconds(1, -1e9)` yields zero |
| Reversed Duration between | Opposite directions have opposite signs when points differ |
| abs/negated | Correct behavior and overflow handling |
| Period.ZERO | All three fields (years/months/days) are zero |
| Negative-day Period | `Period.ofDays(-3)` and reversed `Period.between` |
| Mixed sign | `Period.isNegative` is `true` when any field is negative |
| Normalize 15 months | Becomes `1Y3M`, days untouched |
| Normalize -13 months | Becomes `-1Y-1M` |
| 1 year -12 months | `isZero` differs before vs. after `normalized` |
| Period equals | `P12M` differs from `P1Y` before normalization |
| Total months and days | `toTotalMonths` ignores days |
| Text parsing | `PT0S`, `P0D`, `-PT1H30M` |
| DST | +1 calendar day differs from +24h elapsed at certain points |
| Overflow | Test `long`/`int` limits on APIs at risk |

### 13.1. Testing Duration Invariants

For any `Duration d` whose operations do not overflow:

~~~java
boolean reconstructed = d.equals(
        Duration.ofSeconds(d.getSeconds(), d.getNano()));

boolean zeroMatches = d.isZero()
        == (d.compareTo(Duration.ZERO) == 0);

boolean signMatches = d.isNegative()
        == (d.compareTo(Duration.ZERO) < 0);
~~~

These are **illustrative test expressions inside a method**, not a standalone program. They verify the normalized representation and consistency among zero, sign, and `compareTo`.

### 13.2. Testing Period.normalized Invariants

~~~java
Period normalized = p.normalized();

boolean monthsPreserved =
        normalized.toTotalMonths() == p.toTotalMonths();

boolean daysPreserved =
        normalized.getDays() == p.getDays();

boolean idempotent =
        normalized.normalized().equals(normalized);
~~~

This is an **illustrative snippet** for an existing `Period p` without overflow. These properties confirm that normalization **only changes the year-month representation without losing days**.

### 13.3. High-Value Edge Cases

- `Period` with positive years, negative months.
- `Period` with negative years, positive months.
- `Period` with negative months and positive days.
- Total months equal to 0 while individual fields are non-zero.
- `Integer.MIN_VALUE` when calling `negated`.
- `Long.MIN_VALUE` when calling `negated` on `Duration`.
- Negative `Duration` smaller than 1 ms.
- `LocalDate` points near month-end or leap day.
- `ZonedDateTime` at a DST transition window.
- Negative data read from non-Java systems using a different seconds/nanos sign convention.

## 14. Exercises and Answers

**Q1.** What are `Duration.ofMillis(-500).getSeconds()` and `getNano()`?

**Answer:** `-1` and `500000000`, totaling `-0.5` seconds.

**Q2.** What does `Duration.ofNanos(-1).toMillis()` return? Is it a zero Duration?

**Answer:** Returns `0`, yet the `Duration` is still negative, not zero. Differences smaller than 1 ms are lost when converting to whole milliseconds.

**Q3.** What is `Duration.ofSeconds(1, -1_000_000_000L).isZero()`?

**Answer:** `true`; 1 second minus one billion nanoseconds equals 0.

**Q4.** Is `Period.of(1, -12, 0).isZero()` true or false?

**Answer:** `false`. After `normalized()`, the result is `P0D` with `isZero() == true`.

**Q5.** Why is `Period.of(1, -1, 0).isNegative()` true while `normalized().isNegative()` is false?

**Answer:** Because the original has a negative month field. After normalizing, 1 year minus 1 month becomes 11 positive months.

**Q6.** What does `Period.ofMonths(-13).normalized()` yield?

**Answer:** `P-1Y-1M`.

**Q7.** Does `Period.of(0, 15, 2).normalized()` alter the 2 days?

**Answer:** No, `P1Y3M2D`; only years/months are normalized.

**Q8.** Is `Period.ofMonths(12).equals(Period.ofYears(1))` true?

**Answer:** No. `equals` compares individual fields; normalizing 12 months makes it equal to 1 year under `equals`.

**Q9.** When is `Duration.ofDays(1)` more suitable than `Period.ofDays(1)`?

**Answer:** When exactly 24 elapsed hours are needed. For a calendar day in a zone, `Period` or calendar operations fit better.

**Q10.** Is `Period.toTotalMonths() == 0` enough to conclude a `Period` is zero?

**Answer:** No, because there is also the days field, and years/months might not both be zero if unnormalized.

**Q11.** Should you use `Duration.ZERO == Duration.ofSeconds(0)` to compare values?

**Answer:** No. Use `equals` or `isZero`; do not rely on identity for value-based classes.

**Q12.** Why can `Period.ofMonths(1)` not always be converted to a fixed number of seconds?

**Answer:** Months have varying day counts and may cross DST if bound to a zone. Reference date and zone are required when elapsed time is needed.

**Q13.** Should `Duration.abs()` be applied automatically when a remaining duration is negative?

**Answer:** No. Negative may mean overdue, and `abs` erases time direction.

**Q14.** Does `Duration.toNanos()` always succeed?

**Answer:** No. Very large `Duration`s can exceed the `long` nanosecond range and throw `ArithmeticException`.

**Q15.** How can you represent a `Period` going back three days?

**Answer:** You can use `Period.ofDays(-3)` or `Period.between(endLater, startEarlier)` with appropriate argument order; inspect fields/`isNegative` per semantics.

## 15. Summary

- **Negative Duration:** Total length is negative, yet `getNano()` is always non-negative; `-0.5s` is represented as `-1s + 500 million ns`.
- **Zero Duration:** `Duration.ZERO` and `isZero()` check for true zero; `toMillis() == 0` can simply be precision loss.
- **Duration has no normalized():** Factories and arithmetic preserve valid seconds–nanos pairs.
- **Negative Period:** `isNegative()` returns `true` if **any of years/months/days is negative**, not a check of elapsed time or total months alone.
- **Zero Period:** `isZero()` inspects each current field. A `Period` whose year/month parts cancel out may only become zero **after `normalized()`**.
- **Period.normalized():** Carries excess months into years at 12 months/year while preserving days; does not convert 30 days into one month.
- **Equality:** `P12M` and `P1Y` differ under `equals` before canonicalization, despite having the same `totalMonths`.
- **Calendar vs. timeline:** `Period.ofDays(1)` is one calendar day, `Duration.ofDays(1)` is 24 standard hours; across DST they can differ.
- **Business logic:** Clarify the meaning of negative signs, zero, and normalization before implementing timeouts, deadlines, schedules, serialization, and tests.
- These APIs **still apply in modern Java**; the main code samples are Java 8 compatible.

### Official References

- [Oracle Java SE 8 — Duration](https://docs.oracle.com/javase/8/docs/api/java/time/Duration.html)
- [Oracle Java SE 26 — Duration](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html)
- [Oracle Java SE 8 — Period](https://docs.oracle.com/javase/8/docs/api/java/time/Period.html)
- [Oracle Java SE 26 — Period](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html)
- [Oracle Java SE 8 — Instant](https://docs.oracle.com/javase/8/docs/api/java/time/Instant.html)
- [Oracle Java SE 8 — LocalDate](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDate.html)
- [Oracle Java SE 8 — ZonedDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/ZonedDateTime.html)
