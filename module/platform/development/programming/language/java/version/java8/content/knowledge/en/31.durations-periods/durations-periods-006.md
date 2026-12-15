# Addition, Subtraction, Multiplication, and Division of Time Amounts by Contract in Java 8+

When handling deadlines, timeouts, renewal schedules, or meeting durations, addition, subtraction, multiplication, and division seem simple, yet **are only correct once you establish what "time amount" means**. "Adding one day" can mean **adding 24 elapsed hours** or **moving to the same wall-clock time on the next calendar day**. "Doubling a month" can mean two calendar months rather than 60 days; "dividing a month by two" has no fixed day-count answer without knowing the start date and rounding rule.

Modern Java distinguishes two immutable classes, still supported since Java 8:

- **`Duration`**: interval of **real elapsed time** in seconds and nanoseconds; suitable for timeouts, SLAs, execution time, and distance between two `Instant`s.
- **`Period`**: **ISO calendar** interval of years, months, and days; suitable for monthly/yearly renewals, calendar dates, and local calendar rules.

This lesson focuses on **`plus`, `minus`, `multipliedBy`, `dividedBy`**, operations applied to a date-time point, type/unit constraints, precision, overflow, negative values, DST, and business rules that must be documented as explicit contracts. `Duration.dividedBy(Duration)` was introduced in **Java 9** and is supported on Java 17+, while the core APIs exist since Java 8. The complete program in this lesson compiles with `--release 17`.

## 1. What Does "By Contract" Mean?

A time-amount calculation must first answer at least six questions:

1. **Are the units elapsed time or calendar units?** 24 hours and "one local day" are not always identical.
2. **What is the start point?** "One month later" from Jan 31 triggers month-end clamping; `Period.ofMonths(1)` by itself has no fixed number of days.
3. **Is a regional time zone involved?** `America/New_York` observes DST shifts; `ZoneOffset.of("+07:00")` is not a regional time zone with transition rules.
4. **Can inputs be negative, zero, or huge?** You must know how division by zero, overflow, and negative intervals are handled.
5. **What precision is required in the result?** Nanoseconds, microseconds, or milliseconds? How are fractional remainders after division rounded?
6. **How does the application use the result?** A timeout needs a real elapsed length, a class schedule needs to preserve local time, and monthly financial reporting needs calendar rules and cutoff dates.

Never silently substitute `Duration.ofDays(30)` for `Period.ofMonths(1)` or assume every division preserves exact precision.

## 2. Choose the Right Type Before Computing

| Intent | Appropriate Type | Example |
| --- | --- | --- |
| Add 90 minutes to an occurred point in time | `Duration` + `Instant` | `instant.plus(Duration.ofMinutes(90))` |
| Subtract 15 seconds from a timeout | `Duration` | `timeout.minusSeconds(15)` |
| Split a duration into four equal parts | `Duration.dividedBy(4)` | One hour divided by 4 is 15 minutes |
| Count whole 30-minute slots in 95 minutes | `Duration.dividedBy(Duration)` (Java 9+) | 3 slots, 5 minutes remainder |
| Renew for 2 calendar months | `Period.ofMonths(2)` + `LocalDate` | `2024-01-31` → `2024-03-31` |
| Add 1 local day across DST | `Period.ofDays(1)` + `ZonedDateTime` | Preserves clock time if valid |
| Add exactly 24 hours across DST | `Duration.ofDays(1)` + `ZonedDateTime` | Real instant advances by 86,400 seconds |
| Birthdays or annual billing dates | `Period.ofYears(1)` plus month-end/leap-day policy | Do not substitute 365 days |
| Split one month into two billing cycles | **Requires additional calendar rules** | There is no `Period.dividedBy(...)` |

Both `Duration` and `Period` implement the `TemporalAmount` interface, yet **that does not make them interchangeable in all operations**. `TemporalAmount` simply describes an amount that can be added to or subtracted from a compatible `Temporal`. Supported units and outcomes depend on the amount type, temporal type, and method called.

## 3. `Duration`: Storage Mechanism and Properties

`Duration` is an immutable, thread-safe type storing length as **`long seconds` + `int nanos`**. The nano-of-second field is normalized to `0..999_999_999`, even when the entire `Duration` is negative.

```java
Duration base = Duration.ofMinutes(90);
Duration extra = Duration.ofSeconds(45);

Duration result = base.plus(extra);
// result = PT1H30M45S.
// base is still PT1H30M.
```

`Duration` can be negative, zero, or positive:

```java
Duration.ZERO;
Duration.ofSeconds(-3);
Duration.ofMillis(250);
Duration.ofSeconds(2, 500_000_000);
```

A misleading example:

```java
Duration negativeOneMillis = Duration.ofMillis(-1);

System.out.println(negativeOneMillis.getSeconds()); // -1
System.out.println(negativeOneMillis.getNano());    // 999000000
```

Explanation: `-0.001` seconds is stored as `-1 second + 0.999 seconds`. **`getSeconds()` is not total seconds truncated toward zero**; it is the normalized seconds component. Never infer from `getNano() > 0` that a `Duration` is positive.

If you only need milliseconds for an interval fitting within `long`, use `toMillis()`. That conversion discards sub-millisecond fractions and can throw `ArithmeticException` if out of `long` range. When precision matters, standardize and test against the contract instead of manually stitching `seconds * 1000 + nano / 1_000_000` without overflow handling.

### What Are `PT...` Strings?

`Duration.toString()` uses ISO-8601 duration notation:

| Expression | String Result |
| --- | --- |
| `Duration.ofMinutes(90)` | `PT1H30M` |
| `Duration.ofSeconds(45)` | `PT45S` |
| `Duration.ofDays(1)` | `PT24H` |
| `Duration.ofNanos(1)` | `PT0.000000001S` |
| `Duration.ofSeconds(-1).dividedBy(3)` | `PT-0.333333333S` |

`P` indicates period/duration in the format, and `T` introduces the time section. For `Duration`, one day means **24 standard hours**, so `Duration.ofDays(1)` prints `PT24H`. `Duration.parse("P1D")` likewise interprets `D` as 24 elapsed hours; having the letter `D` **does not** turn it into a calendar day with DST.

## 4. Adding `Duration`: `plus` and Its Overloads

Common forms:

```java
Duration sum = Duration.ofHours(1)
    .plus(Duration.ofMinutes(30))
    .plusSeconds(45);

Duration byUnit = Duration.ofMinutes(30)
    .plus(15, ChronoUnit.MINUTES);

Duration another = Duration.ofHours(2).plusMillis(250);
```

`ChronoUnit` is in `java.time.temporal`. Helpers like `plusDays`, `plusHours`, `plusMinutes`, `plusSeconds`, `plusMillis`, and `plusNanos` operate in well-defined units.

**Note on `Duration.plus(amount, unit)`:** the unit must have an exact duration, or be `ChronoUnit.DAYS` treated specially as **24 hours**. You cannot add `ChronoUnit.MONTHS` to `Duration` because a month has no fixed number of seconds:

```java
// MONTHS is an estimated-length unit, invalid for Duration:
Duration.of(1, ChronoUnit.MONTHS); // DateTimeException
```

`Duration` knows nothing about start-of-month, leap years, time zones, or holiday calendars. If the task actually involves adding calendar months, use `Period` or `LocalDate` methods.

### Adding to a Point in Time

```java
Instant start = Instant.parse("2026-01-20T02:30:00Z");
Instant deadline = start.plus(Duration.ofMinutes(90));
// 2026-01-20T04:00:00Z.
```

`Instant.plus(duration)` shifts a point on the timeline by a fixed length. This is the right choice for timeouts, TTLs, and expiration timestamps measured in real hours/seconds. The business word "one day" does not automatically mean 86,400 seconds.

## 5. Subtracting `Duration` and Signed Lengths

Corresponding methods:

```java
Duration quota = Duration.ofMinutes(90);
Duration remaining = quota.minus(Duration.ofMinutes(15));
// PT1H15M.

Duration back = remaining.minusSeconds(45);
// PT1H14M15S.
```

A negative `Duration` is not automatically bad data. If a deadline has passed, `Duration.between(now, deadline)` can be negative and very useful to indicate **how overdue it is**. Choose contract-appropriate handling:

- If the API allows remaining time to be negative: keep the sign.
- If the UI only displays 0 or above: clamp to zero at the presentation/business layer.
- If you want **absolute magnitude**: use `abs()`, bearing in mind `abs()/negated()` can overflow on an extremely negative value.
- If checking whether a deadline is still valid, compare two `Instant`s directly rather than checking a `Duration` rounded down to minutes.

`Duration.minus(Duration)` and `minus(amount, unit)` both return a new copy; the original `Duration` is unchanged. You can test:

```java
Duration base = Duration.ofMinutes(90);
Duration extra = Duration.ofSeconds(45);
boolean roundTrip = base.plus(extra).minus(extra).equals(base);
// true, within non-overflow range.
```

When calculations cross integer bounds, `ArithmeticException` can be thrown. Never assume an operation wraps around in two's complement or saturates at min/max.

## 6. Multiplying `Duration` by an Integer Factor

`Duration.multipliedBy(long multiplicand)` scales the entire length by a **signed integer factor**:

```java
Duration segment = Duration.ofMinutes(90);

Duration triple = segment.multipliedBy(3);
// PT4H30M.

Duration negative = segment.multipliedBy(-1);
// PT-1H-30M (verify via toInstant/seconds if needed),
// and the original remains PT1H30M.

Duration empty = segment.multipliedBy(0);
// PT0S.
```

The snippet above illustrates signs; because `Duration.toString()` has specific negative formatting rules, **do not rely on hand-written string representations as an unverified contract**. A more reliable check is `negative.equals(segment.negated())`.

There is no `multipliedBy(double)` overload in the `Duration` API. If business rules specify "scale by 1.5x", choose the unit/precision and rounding rule explicitly. A straightforward approach for exactly representable lengths is integer ratios:

```java
Duration original = Duration.ofMinutes(20);
Duration scaled = original.multipliedBy(3).dividedBy(2);
// PT30M.
```

When nanoseconds do not divide evenly, division loses sub-nanosecond precision; if exact rational scaling is needed in financial reporting, use `BigDecimal` in a **domain-defined unit and scale** before converting back to `Duration`.

**Order of operations can matter:** `original.multipliedBy(3).dividedBy(2)` and `original.dividedBy(2).multipliedBy(3)` can give different results if dividing first discards a remainder. Conversely, multiplying first can overflow on large inputs, so choose appropriate bounds.

## 7. Dividing `Duration`: Two Overloads with Two Result Types

There are two distinct division overloads; **do not confuse them**.

| API | Java | Result | Meaning |
| --- | --- | --- | --- |
| `Duration.dividedBy(long divisor)` | Java 8+ | `Duration` | Divides length by a signed integer |
| `Duration.dividedBy(Duration divisor)` | **Java 9+** | `long` | Number of **complete times** one Duration fits into another |

### 7.1. Dividing by an Integer: Returns a Duration

```java
Duration original = Duration.ofMinutes(90);
Duration quarter = original.dividedBy(4);
// PT22M30S.
```

A 90-minute length splits into four 22-minute-30-second parts. `dividedBy(long)` accepts any non-zero integer, including negative numbers; division operates up to nanosecond precision.

```java
Duration tiny = Duration.ofNanos(1).dividedBy(2);
// PT0S: cannot store half a nanosecond in Duration.
```

This is **truncation at nanosecond resolution**, not banker's rounding. When dividing a negative duration:

```java
Duration negativePart =
    Duration.ofSeconds(-1).dividedBy(3);
// PT-0.333333333S.
```

The real value `-0.333333333...` seconds is truncated at the nanosecond level toward zero. Hence `part.multipliedBy(3)` does not fully restore `-1` second.

**Cannot divide by 0:**

```java
try {
    Duration.ofSeconds(1).dividedBy(0);
} catch (ArithmeticException ex) {
    // Rejects divisor = 0 per contract.
}
```

Even dividing by a valid non-zero divisor can throw `ArithmeticException` if the result overflows `Duration`'s representable range.

### 7.2. Dividing by a Duration: Whole Intervals Count, Java 9+

```java
Duration budget = Duration.ofMinutes(90);
Duration slot = Duration.ofMinutes(35);

long wholeSlots = budget.dividedBy(slot);
// 2: there are 2 complete 35-minute slots in 90 minutes.
```

This overload returns **`long`, not `Duration`**. The quotient is truncated **toward zero**, even for negative results. Thus it is a tool for counting whole units, not for obtaining the length of one part.

Example counting slots and remainder:

```java
Duration quota = Duration.ofMinutes(95);
Duration unit = Duration.ofMinutes(30);

long count = quota.dividedBy(unit); // 3.
Duration remainder = quota.minus(unit.multipliedBy(count));
// PT5M.
```

This is the quotient + remainder pattern for **elapsed lengths**:

```text
quota = unit × count + remainder
95 minutes = 30 minutes × 3 + 5 minutes
```

With negative `quota` or negative `unit`, truncation toward zero can yield a signed remainder, so **never assume** the remainder is always non-negative. Billing by slots often needs rounding **up** rather than counting whole slots; implement ceil/floor/round policies explicitly.

**Java 8 does not have `Duration.dividedBy(Duration)`.** If a project must compile with `--release 8`, do not call this overload; instead use integer math in an exact, overflow-safe unit (e.g., `toMinutes()` within valid bounds, or `BigInteger` for huge ranges). The complete example at the end of this lesson uses `--release 17`, so the overload is valid there.

## 8. `Period`: **Calendar** Years, Months, and Days

`Period` has three integer fields: `years`, `months`, and `days`. It is **not a total number of seconds** and has no inherent nanosecond length:

```java
Period renewal = Period.of(1, 14, 3);
// P1Y14M3D.

Period oneMonth = Period.ofMonths(1);
Period twoWeeks = Period.ofWeeks(2);
// P14D.
```

Components of `Period` may carry independent signs. A `Period` can have `years=1`, `months=-2`, and `days=3`; `isNegative()` returns `true` if **any** component is negative, rather than checking "total time in days" (which is undefined without a start date).

Fundamental differences:

- `Duration.ofDays(1)` = **exactly 86,400 seconds**.
- `Period.ofDays(1)` = **one calendar day** when applied to an appropriate date/time point.
- `Period.ofMonths(1)` = **one calendar month**; there is no single day count (28, 29, 30, or 31) valid for all start dates.
- `Period.ofYears(1)` is not always 365 days due to leap years.

`Period` is immutable, thread-safe, and value-based. Operations `plus`, `minus`, and `multipliedBy` return copies without mutating the source.

## 9. Adding and Subtracting `Period`: **Component-by-Component** Arithmetic

Examples:

```java
Period base = Period.of(1, 14, 3);
// P1Y14M3D.

Period added = base.plus(Period.of(0, 2, 4));
// P1Y16M7D.

Period subtracted = base.minus(Period.ofMonths(1));
// P1Y13M3D.
```

`Period.plus(TemporalAmount)`/`minus(TemporalAmount)` in the ISO context add/subtract **respective years, months, and days**. They **do not automatically carry 16 months into 1 year 4 months**, nor **do they convert 30 days into 1 month**.

Helpers include:

```java
Period result = Period.ofYears(1)
    .plusMonths(6)
    .minusDays(3);
// P1Y6M-3D.
```

Negative components are representationally valid. However, a `Period` with mixed positive/negative signs can behave unexpectedly when applied across month-ends with both months and days. For API inputs, specify whether mixed-sign `Period`s are permitted or all components must have the same direction.

**Never feed `Period` straight into `Duration.plus(...)` to turn months into seconds.** You need a reference date and time zone to determine how long calendar months and days actually are.

## 10. Multiplying `Period` and Month/Year Normalization

`Period.multipliedBy(int scalar)` multiplies **each field independently**:

```java
Period base = Period.of(1, 14, 3);
Period twice = base.multipliedBy(2);
// P2Y28M6D.
```

`Period` **does not automatically normalize** after multiplication. To carry excess months into years/months:

```java
Period normalized = base.normalized();
// P2Y2M3D.

long months = base.toTotalMonths();
// 26, equal to 1*12 + 14.
```

**`normalized()` only processes years and months; it does not convert days into months.** For example, `Period.ofDays(40).normalized()` remains `P40D`; there is no exact answer for "how many months is 40 days" without knowing the start date.

Two notes:

- `Period.normalized()` changes representation without mutating the original object. `Period.ofMonths(14)` and `Period.of(1, 2, 0)` are not `equals` field-by-field prior to normalization, even though both represent 14 months.
- `toTotalMonths()` only computes **years × 12 + months**, **excluding days**. For `P1Y14M3D`, the result is 26 months; **the 3 days remain** and are not factored into the result.

If field arithmetic overflows `int`, the API throws `ArithmeticException`. For example, `Period.ofYears(Integer.MAX_VALUE).plusYears(1)` overflows; it does not wrap around to negative values.

## 11. Why Doesn't `Period` Have `dividedBy(...)`?

Java defines no `Period.dividedBy(...)` method. This is not an omission to work around by dividing seconds arbitrarily, because calendar division **is underspecified** without knowing:

- Which start and end points?
- Should it split by **whole months**, **whole days**, **real hours**, or a financial day-count convention?
- If a month has 31 days, is splitting in two 15/16 days or a fixed cutoff date?
- What rule applies if it lands on day 29, 30, 31, or a DST transition?
- If half a day occurs, does the domain allow it and how is it stored?

Three solutions depending on the contract:

**A. Divide whole month units** when the `Period` has no days and follows a monthly-unit rule:

```java
Period term = Period.ofMonths(12);
int installments = 4;
Period perInstallment = Period.ofMonths(
    (int) (term.toTotalMonths() / installments));
// P3M, assuming months divide evenly.
```

This is only valid when **evenly divisible** and the domain works in whole months. Otherwise, define a remainder-distribution policy rather than rounding silently.

**B. Divide the elapsed interval between two instants** when the requirement is equal division by seconds/nanos:

```java
Instant start = Instant.parse("2026-01-01T00:00:00Z");
Instant end = Instant.parse("2026-01-02T00:00:00Z");

Duration half = Duration.between(start, end).dividedBy(2);
// PT12H.
```

**C. Split the calendar by business cutoff dates**: determine the billing `LocalDate`s and then compute each actual interval; do not turn `Period.ofMonths(1)` into a fixed `Duration`.

Therefore, in API design, a field `"period": "P1M"` cannot by itself answer "how many seconds?" without a start date and zone, or a documented policy.

## 12. Month-Ends and Non-Associativity of Application

A critical point: **multiplying a `Period` is not always equivalent to applying a smaller `Period` multiple times to a calendar date**.

Data:

```java
LocalDate start = LocalDate.of(2024, 1, 31);

LocalDate atOnce = start.plus(Period.ofMonths(2));
// 2024-03-31.

LocalDate repeated = start.plusMonths(1).plusMonths(1);
// 2024-03-29.
```

Step-by-step explanation:

1. `2024-01-31 + 2 months` directly → `2024-03-31`, because March has a 31st day.
2. `2024-01-31 + 1 month` → `2024-02-29` (leap year; February has no 31st).
3. Then `2024-02-29 + 1 month` → `2024-03-29`.

Thus:

```text
start.plus(Period.ofMonths(2))
    != start.plusMonths(1).plusMonths(1)
```

This is not a bug in `LocalDate`. It results from **clamping to the last valid day of the month** when a day like 31 does not exist in the target month. Hence you must define the *renewal contract*:

- **Anchored to original start date**: each period is calculated from Jan 31 using the cumulative month count from the anchor date.
- **Anchored to previous due date**: each period takes the previous due date + 1 month, which can drift down to the 29th.
- **Business end-of-month**: if the start date is month-end, always pick month-end for each new cycle.
- **No automatic clamping**: reject or require manual resolution when the target day does not exist.

Never silently assume any model when billing schedules or legal deadlines are affected.

### Calendar Subtraction Is Not Always a Perfect Inverse on Dates

Due to end-of-month clamping, adding and then subtracting a month does not restore every date:

```java
LocalDate original = LocalDate.of(2024, 1, 31);
LocalDate shifted = original.plusMonths(1); // 2024-02-29.
LocalDate returned = shifted.minusMonths(1); // 2024-01-29.
```

`returned` differs from `original`. Do not test calendar logic with an invariant like `date.plusMonths(1).minusMonths(1).equals(date)` for all dates. Instead, test your domain's **date-adjustment policy** and days 28–31.

## 13. DST: `Period.ofDays(1)` Differs from `Duration.ofDays(1)`

This is the clearest illustration of the same word **"day"** having two different contracts.

In `America/New_York` before the spring 2024 DST transition:

```java
ZoneId ny = ZoneId.of("America/New_York");
ZonedDateTime before = ZonedDateTime.of(
    LocalDate.of(2024, 3, 9), LocalTime.NOON, ny);
// 2024-03-09T12:00-05:00[America/New_York].
```

**Adding one calendar day:**

```java
ZonedDateTime nextCalendarDay =
    before.plus(Period.ofDays(1));
// 2024-03-10T12:00-04:00[America/New_York].

long calendarElapsedHours = Duration.between(
    before.toInstant(), nextCalendarDay.toInstant()).toHours();
// 23.
```

Local time remains **12:00** the next day, yet between the two instants only **23 real hours** have elapsed because local clocks sprang forward by one hour.

**Adding an exact 24 real hours:**

```java
ZonedDateTime after24Hours =
    before.plus(Duration.ofDays(1));
// 2024-03-10T13:00-04:00[America/New_York].

long elapsedHours = Duration.between(
    before.toInstant(), after24Hours.toInstant()).toHours();
// 24.
```

The result is **13:00** local time the next day. Both results are accurate under their respective amount contracts:

- `Period.ofDays(1)`: *calendar day*, tries to preserve the local clock.
- `Duration.ofDays(1)`: *24 elapsed hours*, makes no promise to preserve the local clock.

During the fall DST overlap, a local day can be 25 hours long. If the domain asks for end-of-business-day, querying logs by a branch's local date, or daily class schedules, construct bounds from `LocalDate` and `ZoneId` instead of rigidly adding `Duration.ofDays(1)`.

**Note:** a local time landing in a gap may not exist; calendar arithmetic may adjust according to `ZonedDateTime` rules. If business rules prohibit silent time shifting, use `ZoneRules.getValidOffsets(local)` with an explicit resolution policy.

## 14. Operations Across Temporal Point Types

Different `Temporal` types accept different sets of units. Choose the API matching the point type:

| Data | Suitable Addition/Subtraction | Avoid |
| --- | --- | --- |
| `Instant` | `plus(Duration)`, `minus(Duration)`, `Duration.between(instant1, instant2)` | Attaching calendar months without a zone |
| `LocalDate` | `plus(Period)`, `plusMonths`, `minusDays`, `Period.between(LocalDate, LocalDate)` | Using seconds in place of calendar months/days |
| `LocalDateTime` | `plus(Duration)` or `plus(Period)` per requirement, though zoneless | Calling it a UTC point without a contract |
| `ZonedDateTime` | `plus(Duration)` for real elapsed time, `plus(Period)` for calendar | Confusing 24 hours with a local day |
| `OffsetDateTime` | `plus(Duration)` at its current offset | Treating a fixed offset as full regional DST rules |
| `LocalTime` | `plusSeconds`/`plusMinutes` within a day with wrap-around | Using `LocalTime` alone for multi-day lengths without losing day count |

**`LocalTime` is wall-clock time** and wraps around 24 hours. `LocalTime.of(23, 30).plusHours(2)` becomes `01:30`, **without tracking how many days passed**. If dates matter, use `LocalDateTime`/`ZonedDateTime` and the appropriate interval type.

`Duration.between(...)` generally suits **two instants** or two temporals supporting seconds. For two pure `LocalDate`s, use `ChronoUnit.DAYS.between(date1, date2)` or `Period.between(date1, date2)` depending on whether total days or year/month/day parts are needed. Never assume `Duration.between(LocalDate, LocalDate)` means "days × 24h"; `LocalDate` provides no time-of-day.

## 15. Rounding, Remainders, Negative Values, and Overflow by Contract

### 15.1. Duration Precision Is Nanosecond

`Duration.ofNanos(1).dividedBy(2)` returns `Duration.ZERO`. If business rules require splitting one nanosecond fairly between two parties, two equal parts **cannot** be represented as integer-nanosecond `Duration`s. Publish a remainder-distribution policy, e.g., 1 ns to one side and 0 ns to the other.

Similarly, dividing 1 second into three parts:

```java
Duration third = Duration.ofSeconds(1).dividedBy(3);
// PT0.333333333S.

Duration reconstructed = third.multipliedBy(3);
// PT0.999999999S, 1ns short.
```

Do not rely on `dividedBy` to promise "the sum of the parts equals the original" when division leaves a remainder. For charges or quotas that must conserve totals, use quotient division + remainder distribution.

### 15.2. Rounding Direction Must Be Stated Explicitly

| Context | Commonly Needed Policy | Related API |
| --- | --- | --- |
| Divide Duration by integer | Discard sub-nanosecond fraction, toward 0 | `Duration.dividedBy(long)` |
| Count whole slots | Integer quotient toward 0 | `Duration.dividedBy(Duration)` (Java 9+) |
| Count billable slots if partial minutes remain | Usually round **up** for positive inputs | Custom domain rule, not `dividedBy` alone |
| Display whole minutes | Specify floor/ceil/round | Do not assume `toMinutes` fits every business case |
| Monthly billing | Explicit cutoff date / calendar unit | `Period` + calendar rules |
| Financial amounts derived from time | Decimal precision and rounding per financial rules | `BigDecimal` / explicit unit |

`Duration.toMinutes()` returns whole minutes by dividing seconds and discarding the remainder; e.g., `Duration.ofSeconds(119).toMinutes()` is `1`. That does not round 119 seconds up to 2 minutes for service billing.

### 15.3. Overflow and Division by Zero

`Duration` is bounded by `long seconds` and nanos; `Period` stores three `int` fields. `ArithmeticException` can be thrown when:

- Multiplying a large `Duration` by a large factor.
- Adding beyond `Duration` bounds or `Period` field bounds.
- Calling `dividedBy(0)` or dividing by `Duration.ZERO`.
- Converting a huge `Duration` to `long` nanos/millis out of range.
- Calling `negated()`/`abs()` when the negated magnitude cannot be represented.

Examples:

```java
try {
    Duration.ofSeconds(Long.MAX_VALUE).plusSeconds(1);
} catch (ArithmeticException overflow) {
    // Reject out-of-range addition.
}

try {
    Period.ofYears(Integer.MAX_VALUE).plusYears(1);
} catch (ArithmeticException overflow) {
    // Reject year addition overflowing int.
}
```

Current Java implementations **do not silently clip** to max valid values or wrap around to negative values as a user might imagine. Validate API inputs and define error responses for oversized numbers instead of swallowing exceptions and returning `Duration.ZERO`.

### 15.4. Negative Values and Special Values

`Duration.between(end, start)` can be negative. `Period.of(1, -2, 3)` has a negative component and `Period.isNegative()` returns `true` because one field is negative. If an API prohibits negative amounts, enforce that check explicitly at the boundary.

`Duration.ZERO` and `Period.ZERO` are valid values for contracts permitting "zero length". In some domains, 0 is invalid input (e.g., slot size must exceed 0), but that is a **business rule**, not a constraint Java imposes on all `Duration`s.

## 16. Applications in API Design, Databases, and Scheduling

### 16.1. APIs Distinguishing Amount Types

An API contract might be designed as:

```json
{
  "retryDelay": "PT45S",
  "sessionTtl": "PT2H",
  "renewalPeriod": "P1M"
}
```

Explanation:

- `retryDelay` and `sessionTtl` are `Duration`s in real elapsed units.
- `renewalPeriod` is a calendar-month `Period`, meaningful only when applied to a renewal date.
- If using numbers instead of strings, include the unit in the field name, such as `timeoutMillis` or `intervalSeconds`.
- Do not parse `Period`'s `P1M` as a fixed one-month `Duration`; `Duration` rejects `MONTHS` because the number of seconds per month varies.

**Do not coerce invalid inputs into a default number.** For example, if a caller sends `"P1M"` into a timeout field contracted as `Duration`: return a clear validation error rather than silently treating it as 30 days.

### 16.2. Storage Matching Semantics

- **Event point in time:** `Instant`, stored in a timestamp column matching DB/driver semantics.
- **Timeout duration:** integer seconds/millis/nanos with explicit units, or controlled ISO `Duration` strings.
- **Monthly/yearly cycle:** store `years/months/days` or `Period` string/calendar contract, along with day-of-month/zone policies if applicable.
- **Calendar due date:** store `LocalDate`/SQL `DATE`.
- **Recurring schedule:** store local time, region zone ID, and recurrence rule, not just a 24h `Duration` between runs.

PostgreSQL `timestamptz` stores the actual instant without keeping the original region ID; if the schedule's zone has domain value, store `ZoneId` separately. JDBC/ORM mappings and precision require integration tests; never assume identical behavior across databases sharing a SQL type name.

### 16.3. Timeouts Are Not Scheduled Appointments

A timeout "wait at most 90 seconds" requires a `Duration`. Yet to measure **actual elapsed timeout within the same process**, consider the platform's monotonic clock (`System.nanoTime()` or compatible ticker) rather than comparing `Instant.now()` when the system wall clock may be adjusted. `Duration` represents a length; it does not make the clock used to measure it monotonic.

An appointment "Monday 09:30 every week" must use calendar logic and a `ZoneId`. Do not build the schedule by repeatedly adding `Duration.ofDays(7)`, because local time will shift after DST.

## 17. Testing Operation Invariants

Do not test only one ordinary-day example. Cover the distinct failure classes:

| Test Category | Example Case | What to Assert |
| --- | --- | --- |
| Duration add/subtract | 90 min + 45s - 45s | Returns 90 min when no overflow |
| Duration multiply | 90 min × 3 | 270 min |
| Duration even divide | 90 min / 4 | 22 min 30 sec |
| Duration uneven divide | 1ns / 2 | 0ns at nanosecond resolution |
| Negative division | -1s / 3 | -0.333333333s |
| Divide by Duration | 95 min / 30 min | 3 slots, 5 min remainder |
| Divide by zero | 1s / 0 | `ArithmeticException` |
| Duration overflow | `Long.MAX_VALUE` seconds + 1 | `ArithmeticException` |
| Period overflow | `Integer.MAX_VALUE` years + 1 | `ArithmeticException` |
| Add Period | P1Y14M3D + P2M4D | P1Y16M7D, not auto-normalized |
| Normalize Period | P1Y14M3D | P2Y2M3D, days untouched |
| Multiply Period | P1Y14M3D × 2 | P2Y28M6D |
| End-of-month | Jan 31 + 2 months vs. +1 month twice | Resulting dates **differ** |
| DST via Period/Duration | New York 2024-03-09 noon + 1 day | 12:00 next day vs. 13:00 |
| MONTHS input to Duration | `Duration.of(1, MONTHS)` | `DateTimeException` |
| Mixed-sign Period | P1Y-2M3D | `isNegative()` is `true` |

For tests involving "now", inject `Clock.fixed(...)` to avoid dependence on CI machine date, time, and default time zone. For DST schedules, use explicit regional `ZoneId`s and fixed dates; never depend on `ZoneId.systemDefault()`. If a business must reproduce historical calculations across timezone rule versions, define a tzdb and audit policy.

## 18. Complete Java Program — Verified Output

Create file **`TimeAmountArithmeticDemo.java`**. The code uses **Java 17+** to demonstrate `Duration.dividedBy(Duration)` (added in Java 9). The `plus`/`minus`/`multipliedBy` operations on `Duration`/`Period` remain available since Java 8. The program illustrates negative numbers, nanosecond division, `Period` normalization, end-of-month, DST, remainders, and exceptions.

```java
import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.*;

public class TimeAmountArithmeticDemo {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Duration base = Duration.ofMinutes(90);
        Duration delay = Duration.ofSeconds(45);
        System.out.println("duration base: " + base);
        System.out.println("duration plus: " + base.plus(delay));
        System.out.println("duration minus: " + base.minusMinutes(15));
        System.out.println("duration times three: " + base.multipliedBy(3));
        System.out.println("duration quarter: " + base.dividedBy(4));
        System.out.println("duration whole ratio: " +
                base.dividedBy(Duration.ofMinutes(35)));
        System.out.println("duration nanos truncated: " +
                Duration.ofNanos(1).dividedBy(2));
        System.out.println("duration negative third: " +
                Duration.ofSeconds(-1).dividedBy(3));
        System.out.println("duration minus one millis internals: " +
                Duration.ofMillis(-1).getSeconds() + "/" +
                Duration.ofMillis(-1).getNano());
        System.out.println("duration one day: " + Duration.ofDays(1));
        System.out.println("duration 119 seconds to minutes: " +
                Duration.ofSeconds(119).toMinutes());

        Period period = Period.of(1, 14, 3);
        System.out.println("period base: " + period);
        System.out.println("period plus: " +
                period.plus(Period.of(0, 2, 4)));
        System.out.println("period minus: " +
                period.minus(Period.ofMonths(1)));
        System.out.println("period times two: " + period.multipliedBy(2));
        System.out.println("period normalized: " + period.normalized());
        System.out.println("period total months: " + period.toTotalMonths());
        System.out.println("period mixed sign negative: " +
                Period.of(1, -2, 3).isNegative());

        LocalDate endOfJanuary = LocalDate.of(2024, 1, 31);
        LocalDate addTwoAtOnce = endOfJanuary.plus(Period.ofMonths(2));
        LocalDate addOneTwice = endOfJanuary.plusMonths(1).plusMonths(1);
        System.out.println("January 31 plus one month: " +
                endOfJanuary.plus(Period.ofMonths(1)));
        System.out.println("January 31 plus two months: " + addTwoAtOnce);
        System.out.println("January 31 plus one twice: " + addOneTwice);

        ZoneId ny = ZoneId.of("America/New_York");
        ZonedDateTime before = ZonedDateTime.of(
                LocalDate.of(2024, 3, 9), LocalTime.NOON, ny);
        ZonedDateTime calendarDay = before.plus(Period.ofDays(1));
        ZonedDateTime exactDay = before.plus(Duration.ofDays(1));
        System.out.println("DST period +1d: " + calendarDay);
        System.out.println("DST duration +1d: " + exactDay);
        System.out.println("DST period elapsed hours: " +
                Duration.between(before.toInstant(),
                        calendarDay.toInstant()).toHours());
        System.out.println("DST duration elapsed hours: " +
                Duration.between(before.toInstant(),
                        exactDay.toInstant()).toHours());

        Duration quota = Duration.ofMinutes(95);
        Duration unit = Duration.ofMinutes(30);
        long completeUnits = quota.dividedBy(unit);
        Duration left = quota.minus(unit.multipliedBy(completeUnits));
        System.out.println("whole periods in quota: " + completeUnits);
        System.out.println("remainder of quota: " + left);

        try {
            Duration.ofSeconds(1).dividedBy(0);
            throw new AssertionError("zero-divisor not rejected");
        } catch (ArithmeticException ex) {
            System.out.println("divide by zero: ArithmeticException");
        }
        try {
            Duration.ofSeconds(Long.MAX_VALUE).plusSeconds(1);
            throw new AssertionError("overflow not rejected");
        } catch (ArithmeticException ex) {
            System.out.println("duration overflow: ArithmeticException");
        }
        try {
            Period.ofYears(Integer.MAX_VALUE).plusYears(1);
            throw new AssertionError("overflow not rejected");
        } catch (ArithmeticException ex) {
            System.out.println("period overflow: ArithmeticException");
        }
        try {
            Duration.of(1, ChronoUnit.MONTHS);
            throw new AssertionError("estimated unit unexpectedly accepted");
        } catch (DateTimeException ex) {
            System.out.println("duration months invalid: DateTimeException");
        }

        check(base.plus(delay).minus(delay).equals(base),
                "plus-minus roundtrip");
        check(base.dividedBy(4).multipliedBy(4).equals(base),
                "even division roundtrip");
        check(Duration.ofNanos(1).dividedBy(2).isZero(),
                "nanosecond truncation");
        check(period.normalized().getDays() == 3,
                "normalization should not turn days into months");
        check(!addTwoAtOnce.equals(addOneTwice),
                "calendar end-of-month distinction");
        check(Duration.between(before.toInstant(),
                calendarDay.toInstant()).equals(Duration.ofHours(23)),
                "DST elapsed time");
        check(quota.equals(unit.multipliedBy(completeUnits).plus(left)),
                "quotient and remainder");
        System.out.println("all checks passed");
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 -encoding UTF-8 TimeAmountArithmeticDemo.java
java TimeAmountArithmeticDemo
```

Verified standard output:

```text
duration base: PT1H30M
duration plus: PT1H30M45S
duration minus: PT1H15M
duration times three: PT4H30M
duration quarter: PT22M30S
duration whole ratio: 2
duration nanos truncated: PT0S
duration negative third: PT-0.333333333S
duration minus one millis internals: -1/999000000
duration one day: PT24H
duration 119 seconds to minutes: 1
period base: P1Y14M3D
period plus: P1Y16M7D
period minus: P1Y13M3D
period times two: P2Y28M6D
period normalized: P2Y2M3D
period total months: 26
period mixed sign negative: true
January 31 plus one month: 2024-02-29
January 31 plus two months: 2024-03-31
January 31 plus one twice: 2024-03-29
DST period +1d: 2024-03-10T12:00-04:00[America/New_York]
DST duration +1d: 2024-03-10T13:00-04:00[America/New_York]
DST period elapsed hours: 23
DST duration elapsed hours: 24
whole periods in quota: 3
remainder of quota: PT5M
divide by zero: ArithmeticException
duration overflow: ArithmeticException
period overflow: ArithmeticException
duration months invalid: DateTimeException
all checks passed
```

Notable lines explained:

1. `duration quarter` is `PT22M30S`: 90 minutes divides evenly into four parts.
2. `duration whole ratio` equals 2: only two whole 35-minute intervals fit in 90 minutes.
3. `duration nanos truncated` is `PT0S`; 0.5 nanoseconds cannot be represented.
4. `duration negative third` is `PT-0.333333333S`; the sub-nanosecond fraction is truncated toward zero.
5. `duration minus one millis internals` = `-1/999000000` shows the normalized two-field storage.
6. `period plus` is `P1Y16M7D`, without auto-converting 16 months into years.
7. `period normalized` is `P2Y2M3D`, keeping 3 days intact.
8. Adding two months at once from 2024-01-31 yields Mar 31; adding one month twice yields Mar 29.
9. `DST period +1d` stays at 12:00 on the clock, yet only 23 real hours elapse; `DST duration +1d` lands at 13:00 on the clock, a full 24 real hours.
10. The 95-minute quota splits into 3 slots × 30 min + 5 min remainder.
11. Division by 0, overflow, and passing `MONTHS` to `Duration` all throw exceptions printed explicitly; otherwise, the program deliberately throws `AssertionError`.
12. `all checks passed` confirms that core invariants and DST behavior in the test suite match expectations.

## 19. Common Mistakes and How to Avoid Them

| Mistake | Cause | Right Approach |
| --- | --- | --- |
| Treating `Duration.ofDays(1)` and `Period.ofDays(1)` as identical in all zones | One is 24 hours, the other is a calendar day | Choose based on business rule |
| Converting a calendar month to `Duration.ofDays(30)` | Months have different lengths | `Period.ofMonths(1)` + calendar date |
| Expecting `Period.dividedBy(...)` to work | `Period` API has no such division method | Use whole months/days or convert to `Duration` once anchored |
| Confusing the two `Duration.dividedBy` overloads | One returns `Duration`, one returns `long` | Check the divisor type and return type |
| Using `dividedBy(Duration)` on Java 8 | Overload introduced in Java 9 | Raise target or use controlled alternative math |
| Dividing `1ns / 2` expecting `0.5ns` | `Duration` only goes down to nanoseconds | Define remainder and rounding rules |
| Dividing `95 min / 30 min` and treating `3` as rounded-up billable slots | Counts only whole slots | Handle the 5-minute remainder per policy |
| Calling `Duration.of(1, MONTHS)` | `MONTHS` is an estimated unit | Use `Period` for calendar months |
| Thinking `Period.plus` auto-normalizes months to years | Adds field-by-field; can retain 16 months | Call `normalized()` if needed |
| Thinking `Period.normalized` converts days into months | Days per month vary | Only normalizes years/months |
| Relying on `Period.toTotalMonths` for total length of all components | Method ignores `days` | Anchor to a start date to resolve days |
| Thinking multiplying `Period.ofMonths(1)` by 2 equals applying two consecutive cycles | Month-end clamping makes calendar rules differ | Choose anchor vs. chained renewal explicitly |
| Thinking adding then subtracting one month always returns the original date | Day 28–31 clamping rule | Test month-ends and leap years |
| Treating `Duration.toMinutes` as rounding up | Returns whole minutes only | Write explicit ceil/floor policy |
| Using `getSeconds` alone to read exact negative seconds | Nanosecond part is normalized non-negative | Combine `getSeconds/getNano` or use the right API |
| Mixing `Duration`/`Period` without checking which units a `Temporal` accepts | May lack second or calendar fields | Check temporal type and API |
| Adding a 24h `Duration` to schedule 09:00 tomorrow in a DST zone | Local clock time shifts | Use calendar date math with `ZoneId` |
| Using server timezone for user schedules | Results change across deployments | Use domain IANA `ZoneId` |
| Failing to handle division by zero | `ArithmeticException` | Validate divisor |
| Using huge numbers expecting wrap/clip | API throws on overflow | Validate range and catch errors at boundary |
| Formatting `Duration`/`Period` as a bare number without units | Loses semantics | ISO duration/period or unit-tagged fields |
| Not testing Feb 29 and DST transitions | Misses calendar bugs | Add month-end, leap-year, gap/overlap cases |
| Measuring timeouts using a system wall clock that can be adjusted | Measured elapsed time breaks | Choose a monotonic clock for elapsed measurement |
| Assuming stdout depends on default JVM timezone | Environment not locked down | Use explicit `ZoneId` and fixed dates |

## 20. Self-Study Exercises with Solutions

### Exercise 1 — Duration Addition/Subtraction

Given `Duration.ofMinutes(80)`. Add 25 minutes and subtract 10 minutes; what do you get?

**Answer:** 95 minutes = `PT1H35M`.

```java
Duration value = Duration.ofMinutes(80)
    .plusMinutes(25)
    .minusMinutes(10);
```

### Exercise 2 — Multiply Then Divide Duration

A segment lasts 15 minutes. Multiply by 8 and divide into 3 equal parts; how long is each?

**Answer:** `15 × 8 / 3 = 40` minutes per part.

```java
Duration portion = Duration.ofMinutes(15)
    .multipliedBy(8)
    .dividedBy(3);
// PT40M.
```

### Exercise 3 — Uneven Division

What does `Duration.ofNanos(5).dividedBy(2)` return? Do the two parts multiply back to 5ns?

**Answer:** `2ns` per part; multiplying by two gives `4ns`. The `1ns` remainder must be distributed if the contract requires conserving the sum.

### Exercise 4 — Whole Quotient

You have 95 minutes, with 30-minute slots. What is `dividedBy(Duration.ofMinutes(30))`?

**Answer:** 3 **complete** slots and 5 minutes remaining. If partial slots are billed, you need a ceiling rule for slot count rather than assuming 3 is the final billable answer.

### Exercise 5 — Adding Period

What does `Period.of(1, 14, 3).plus(Period.ofMonths(2))` return? And if normalized?

**Answer:** `P1Y16M3D` before normalizing; `P2Y4M3D` after normalizing. `normalized()` leaves the 3 days unchanged.

### Exercise 6 — Multiplying Period

What does `Period.ofMonths(6).multipliedBy(3)` return? Does it automatically become one year six months?

**Answer:** `P18M`. Calling `normalized()` turns it into `P1Y6M`.

### Exercise 7 — Month-End

Starting from 2024-01-31, why does `plusMonths(2)` differ from `plusMonths(1).plusMonths(1)`?

**Answer:** The first gives Mar 31, while the two-step operation passes through Feb 29 and then lands on Mar 29. The domain must decide between anchored vs. chained renewals.

### Exercise 8 — DST Day

In New York on 2024-03-09 at noon, do adding `Period.ofDays(1)` and `Duration.ofDays(1)` produce the same date and time?

**Answer:** No. `Period` yields Mar 10 at 12:00 (-04:00); `Duration` yields Mar 10 at 13:00 (-04:00). One elapses 23 real hours, the other 24 hours.

### Exercise 9 — Birth Date

Can you compute age in years by dividing the seconds between two `Instant`s by the seconds in 365 days?

**Answer:** No, that is inaccurate: leap years, time zones, and calendar birth dates make that wrong. Use `LocalDate` and `Period.between(birthDate, todayInZone)`.

### Exercise 10 — Java Version

A library must support Java 8 yet wants to call `Duration.dividedBy(Duration.ofMinutes(30))`. Will it compile with `--release 8`?

**Answer:** No. That overload was added in Java 9. Choose an alternative calculation with overflow/precision checks or raise the target JDK.

### Exercise 11 — Exceptions

How should you handle a zero divisor, `Period` years exceeding `Integer.MAX_VALUE`, and `Duration` exceeding seconds bounds?

**Answer:** Catch/validate per context; these operations can throw `ArithmeticException`. Never silently turn input errors into 0 without a product contract.

### Exercise 12 — Negative Division Result

When a negative `Duration` is divided by a positive `Duration` for whole slot count, which way is the quotient rounded?

**Answer:** `Duration.dividedBy(Duration)` truncates **toward 0**. Problems needing ceiling/floor on negatives must define and implement their own rule rather than assuming integer division is always mathematical floor.

## 21. Pre-Production Checklist for Time-Amount Arithmetic

- [ ] Are the time units **real elapsed seconds** or **calendar units**?
- [ ] Using `Duration` for elapsed lengths and `Period` for year/month/day calendars?
- [ ] Specified start point, zone, and month-end policy when using `Period`?
- [ ] Distinguished `Duration.dividedBy(long)` from `Duration.dividedBy(Duration)`?
- [ ] Does the target JDK support the needed overload (`dividedBy(Duration)` since Java 9)?
- [ ] Can the multiplier/divisor be 0 or negative? Is a policy defined?
- [ ] Any risk of overflowing `Duration`'s `long` or `Period`'s `int`?
- [ ] Are millisecond/microsecond/nanosecond precision and remainder handling clear?
- [ ] When splitting into slots, do you need whole slots or rounded-up billable slots?
- [ ] `Period.normalized()` only handles years/months—is anyone mistaking it for converting days to months?
- [ ] Have month-ends and leap years (`28, 29, 30, 31`) been tested?
- [ ] Chained per-period or anchored to original start date? Is it documented in the domain?
- [ ] Across DST, does business logic want to keep **24 real hours** or **tomorrow's local wall-clock time**?
- [ ] For recurring schedules, stored calendar rules and IANA `ZoneId`?
- [ ] Are two `Instant`s compared directly when evaluating SLA, TTL, and deadlines?
- [ ] When displaying whole minutes/hours, has the rounding rule been tested?
- [ ] Do API/DB formats explicitly document units and `Duration`/`Period` semantics?
- [ ] Do unit tests use fixed dates/zones instead of default system time?
- [ ] Are there test cases for sub-millisecond `Duration`s, negatives, zero, overflow, and divide-by-zero?
- [ ] Is real elapsed duration measured with an appropriate monotonic clock?

**In summary:** `Duration` supports addition, subtraction, multiplication, and division over elapsed lengths at nanosecond resolution; `Period` supports addition, subtraction, multiplication of calendar components, and year/month normalization, yet **has no general division**. Only when you specify a clear contract for units, anchors, time zones, precision, rounding direction, remainders, and exceptions will arithmetic produce the right results for your business.

### Current Official API Documentation

- [`Duration` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html): `plus`, `minus`, `multipliedBy`, `dividedBy(long)`, `dividedBy(Duration)` (Java 9+), nanosecond resolution, and overflow.
- [`Period` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html): year/month/day arithmetic, `multipliedBy`, `normalized`, and `toTotalMonths`.
- [`ZonedDateTime` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): timeline vs. local-calendar addition and DST rules.
- [`Instant` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): timeline events and `Duration` addition/subtraction.
- [`TemporalAmount` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAmount.html): contract for a time amount applicable to a `Temporal`.
- [`ChronoUnit` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoUnit.html): exact-length time units and estimated calendar units.
