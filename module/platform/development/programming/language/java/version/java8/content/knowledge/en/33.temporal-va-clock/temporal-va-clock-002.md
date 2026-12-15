# TemporalField, TemporalUnit, and Support Checks in Java

**`TemporalField`** and **`TemporalUnit`** are two interfaces in `java.time.temporal` that help a Java program answer two distinct questions: **"Which fields does a date-time value have?"** and **"Which units can we calculate with?"**. These interfaces were introduced with JSR 310 in **Java 8** and remain the official current API.

For example, all of these represent "time", yet:
- `LocalDate` has **YEAR**, **MONTH_OF_YEAR**, **DAY_OF_MONTH**; it does not have **HOUR_OF_DAY**.
- `LocalTime` has **HOUR_OF_DAY**, **MINUTE_OF_HOUR**, **NANO_OF_DAY**; it does not have **DAY_OF_MONTH**.
- `LocalDateTime` has date and time fields, yet **does not have INSTANT_SECONDS** because no time zone or offset has been chosen.
- `Instant` has **INSTANT_SECONDS**, **NANO_OF_SECOND**, yet does not inherently hold **YEAR** or local time without choosing a `ZoneId`.
- `LocalDate` supports adding **DAYS**, **MONTHS**, **YEARS**, yet **does not support HOURS**; `LocalTime` is the opposite.

This lesson covers the type model, APIs for reading/adjusting/measuring spans, how to check support before operating, exceptions, extended fields `IsoFields`/`WeekFields`, the relationship with `Clock`, and **tested standalone Java 17+ examples**. Most core APIs remain Java 8 compatible; the examples do not use obsolete patterns. Whenever an API has special or type-dependent semantics, this lesson states it explicitly rather than inferring from method names.

## 1. Distinguishing Field, Unit, and Amount

These three concepts are easily conflated:

| Concept | Question answered | Interface / common types | Example |
| --- | --- | --- | --- |
| **Field** | Which component is in the value? | `TemporalField` / `ChronoField` | `DAY_OF_MONTH`, `HOUR_OF_DAY` |
| **Unit** | Which unit is used to add/subtract/count? | `TemporalUnit` / `ChronoUnit` | `DAYS`, `HOURS`, `MONTHS` |
| **Amount** | **How many** units? | `TemporalAmount`, `Duration`, `Period` | `Duration.ofMinutes(90)`, `Period.ofMonths(2)` |

`ChronoField.DAY_OF_MONTH` and `ChronoUnit.DAYS` **are not the same thing**. The field returns a value such as **day 29 of the month**; the unit `DAYS` lets you **add 2 days** or **count the number of days between two dates**.

Example (**code snippet inside a method, with `java.time.*` and `java.time.temporal.*` imported**):

```java
LocalDate date = LocalDate.of(2024, 2, 29);

int day = date.get(ChronoField.DAY_OF_MONTH);   // 29
LocalDate later = date.plus(2, ChronoUnit.DAYS); // 2024-03-02
long days = ChronoUnit.DAYS.between(
        date, later);                           // 2
```

Do not pass `ChronoField.DAY_OF_MONTH` where an API expects `TemporalUnit`, nor pass `ChronoUnit.DAYS` where an API expects `TemporalField`: they describe two different dimensions of the date-time model.

## 2. `TemporalAccessor` and `Temporal`: Reading vs. Adjusting?

The two base interfaces:

- **`TemporalAccessor`** allows **querying** a date-time value: `isSupported(TemporalField)`, `range(TemporalField)`, `get(TemporalField)`, `getLong(TemporalField)`, and `query(TemporalQuery)`.
- **`Temporal`** **extends `TemporalAccessor`**, adding adjustment and arithmetic operations: `isSupported(TemporalUnit)`, `with(field,value)`, `plus(amount,unit)`, `minus(...)`, `until(end,unit)`.

Familiar types such as `LocalDate`, `LocalTime`, `LocalDateTime`, `Instant`, and `ZonedDateTime` implement `Temporal`. Some specialized types only implement the contracts they need: for instance, `MonthDay` can read fields but is not a complete date capable of adding every unit.

Why distinguish them?
- A function that only needs to read **a field** can accept `TemporalAccessor`, avoiding unnecessary requirements for mutating/adjusting capabilities.
- A function that needs `plus(1, ChronoUnit.DAYS)` must accept `Temporal` and **check whether the unit is supported**.
- Having many methods on a `Temporal` **does not mean every field and unit is supported**.
- Standard `java.time` classes are designed to be **immutable**: calling `with`/`plus` creates a copy according to the type's contract without changing the original value.

For example, `LocalDate` is a `Temporal` yet has no hours; implementing the interface does not turn it into a "full date + time".

## 3. `ChronoField`: The Standard Set of Fields

`ChronoField` is an enum implementing `TemporalField`, comprising many fields of the ISO calendar and timeline. Important groups:

| Group | Field | Meaning |
| --- | --- | --- |
| Calendar | `YEAR` | Proleptic calendar year |
| Calendar | `YEAR_OF_ERA`, `ERA` | Year within an era and the era itself |
| Calendar | `MONTH_OF_YEAR` | Month 1–12 |
| Calendar | `DAY_OF_MONTH` | Day within the current month |
| Calendar | `DAY_OF_YEAR` | Day within the year |
| Calendar | `DAY_OF_WEEK` | Day of week 1–7 per ISO convention |
| Calendar | `EPOCH_DAY` | Count of **ISO days** from 1970-01-01 |
| Time | `HOUR_OF_DAY` | Hour 0–23 |
| Time | `MINUTE_OF_HOUR` | Minute within the hour |
| Time | `SECOND_OF_MINUTE` | Second within the minute |
| Time | `SECOND_OF_DAY` | Seconds since start of day |
| Time | `NANO_OF_SECOND` | Nanosecond within the second |
| Time | `NANO_OF_DAY` | Total nanoseconds since start of day |
| Timeline | `INSTANT_SECONDS` | Epoch seconds of an instant |
| Zone | `OFFSET_SECONDS` | UTC offset in seconds |

**Not every type has every field.** `LocalDateTime` can read `HOUR_OF_DAY` but cannot directly read `INSTANT_SECONDS` because it lacks a zone/offset. An `Instant` has epoch seconds but has no "day of month" independent of a chosen region.

Prefer specialized getters when the type is known—for instance, `date.getYear()` is clearer than `date.get(ChronoField.YEAR)`. Accessing via `ChronoField` is useful when writing **libraries/utilities that handle different `TemporalAccessor` types** or when selecting fields dynamically.

## 4. Checking Field Support with `isSupported(TemporalField)`

Before reading a field that might not exist:

```java
TemporalAccessor value = LocalDate.of(2024, 2, 29);

if (value.isSupported(ChronoField.DAY_OF_MONTH)) {
    int day = value.get(ChronoField.DAY_OF_MONTH);
}

boolean hasHour =
        value.isSupported(ChronoField.HOUR_OF_DAY); // false
```

Illustrative snippet inside a method importing `java.time.*` and `java.time.temporal.*`.

Notable results:

| Value | Field | `isSupported(field)` |
| --- | --- | --- |
| `LocalDate.of(2024,2,29)` | `YEAR` | true |
| `LocalDate.of(2024,2,29)` | `HOUR_OF_DAY` | **false** |
| `LocalTime.of(15,30)` | `DAY_OF_MONTH` | **false** |
| `LocalDateTime.of(2024,2,29,15,30)` | `HOUR_OF_DAY` | true |
| `LocalDateTime.of(2024,2,29,15,30)` | `INSTANT_SECONDS` | **false** |
| `Instant.parse("2024-02-29T00:00:00Z")` | `INSTANT_SECONDS` | true |
| `Instant.parse("2024-02-29T00:00:00Z")` | `YEAR` | **false** |

**An unsupported field does not mean its value is 0 or null.** It means the field **is not part of the information/capability that the type represents**. If you still call `get(...)` or `getLong(...)`, the API may throw `UnsupportedTemporalTypeException`.

When you always know the concrete type, use direct getters. Use `isSupported` when the field comes from an argument, metadata, plugin, or generic API—do not add redundant checks around every `LocalDate` getter.

## 5. Standalone Java Program: Supported Fields

Create file `FieldSupportDemo.java`:

```java
import java.time.*;
import java.time.temporal.ChronoField;

public class FieldSupportDemo {
    public static void main(String[] args) {
        LocalDate d = LocalDate.of(2024, 2, 29);
        LocalTime t = LocalTime.of(23, 59, 58, 123_456_789);
        LocalDateTime dt = LocalDateTime.of(d, t);
        Instant instant = Instant.parse(
                "2024-02-29T00:00:00Z");

        System.out.println("date year = " +
                d.get(ChronoField.YEAR));
        System.out.println("date day-of-year = " +
                d.get(ChronoField.DAY_OF_YEAR));
        System.out.println("date epoch day = " +
                d.getLong(ChronoField.EPOCH_DAY));
        System.out.println("date hour supported = " +
                d.isSupported(ChronoField.HOUR_OF_DAY));

        System.out.println("time date field supported = " +
                t.isSupported(ChronoField.DAY_OF_MONTH));
        System.out.println("time nano-of-day = " +
                t.getLong(ChronoField.NANO_OF_DAY));
        System.out.println("date-time hour = " +
                dt.get(ChronoField.HOUR_OF_DAY));
        System.out.println("date-time instant supported = " +
                dt.isSupported(ChronoField.INSTANT_SECONDS));

        System.out.println("instant seconds = " +
                instant.getLong(ChronoField.INSTANT_SECONDS));
        System.out.println("instant year supported = " +
                instant.isSupported(ChronoField.YEAR));
    }
}
```

Run with JDK 17+:

```bash
javac -encoding UTF-8 FieldSupportDemo.java
java FieldSupportDemo
```

Verified output:

```text
date year = 2024
date day-of-year = 60
date epoch day = 19782
date hour supported = false
time date field supported = false
time nano-of-day = 86398123456789
date-time hour = 23
date-time instant supported = false
instant seconds = 1709164800
instant year supported = false
```

Notes on units:
- `date epoch day = 19782` is **calendar days counted from 1970-01-01**, not a timestamp of 19,782 seconds.
- `time nano-of-day` is the number of nanoseconds in the day according to clock time, so it requires `long`.
- `instant seconds` is **epoch seconds** from UTC `1970-01-01T00:00:00Z`.
- `LocalDateTime` lacks `INSTANT_SECONDS` even though it has both date and time: a zone/offset is required to determine an actual instant.

## 6. `get(field)` or `getLong(field)`? Don't Just Check Today's Value

Two ways to read from a `TemporalAccessor`:

```java
int day = date.get(ChronoField.DAY_OF_MONTH);
long epochDay = date.getLong(ChronoField.EPOCH_DAY);
```

Both read a `TemporalField`, yet they **are not interchangeable**:
- `get(field)` returns `int`. Some fields have a **value domain that can exceed `int`**, so the method rejects that field with an exception even if the **current value** happens to be small.
- `getLong(field)` returns `long`, suitable for fields like `EPOCH_DAY`, `NANO_OF_DAY`, and `INSTANT_SECONDS`.
- For unsupported fields, **both are invalid**. `getLong` does not synthesize missing zone/offset information.

For example, `date.get(ChronoField.EPOCH_DAY)` can throw `UnsupportedTemporalTypeException` even though `date.getLong(EPOCH_DAY)` currently returns only `19782` (within the `int` range); the reason is the **overall range of the field**, not this particular value.

Similarly, `time.get(ChronoField.NANO_OF_DAY)` is not the right way to read it; use `getLong` or `time.toNanoOfDay()`.

Some APIs have clearer specialized getters:
- `LocalDate.toEpochDay()` returns `long`.
- `LocalTime.toNanoOfDay()` returns `long`.
- `Instant.getEpochSecond()` returns `long`.
- `Instant.getNano()` returns the nanoseconds within the second.

Do not cast `(int) date.getLong(EPOCH_DAY)` without knowing whether the data range could exceed `int` in the future.

## 7. `range(field)` and `ValueRange`: Context-Dependent Validity

`TemporalField.range()` provides the **general range** of the field. `temporal.range(field)` provides the range **refined for the specific temporal**, if supported by the type.

```java
ValueRange generic =
        ChronoField.DAY_OF_MONTH.range();

ValueRange feb2024 =
        LocalDate.of(2024, 2, 29)
                 .range(ChronoField.DAY_OF_MONTH);
```

The two objects contain different values:
- `generic` returns `1 - 28/31`: there exist months with 28, 29, 30, or 31 days.
- `feb2024` returns `1 - 29`: February 2024 has 29 days.
- `generic.isValidValue(31)` is `true`, because some months have day 31.
- `feb2024.isValidValue(31)` is `false`, because **February 2024 has no day 31**.

`ValueRange` has methods `isValidValue(long)`, `isValidIntValue(long)`, `checkValidValue(long, field)`, and `checkValidIntValue(long, field)`. The result depends on **which range you obtained**.

If you do not yet have a `LocalDate` and only have year/month from a form, use:

```java
YearMonth ym = YearMonth.of(2024, 2);
boolean valid29 = ym.isValidDay(29); // true
boolean valid30 = ym.isValidDay(30); // false
```

Illustrative snippet inside a method importing `java.time.YearMonth`. **Do not use the general range to validate Feb 31 as a real date**. If the year/month itself is invalid (e.g., month 13), `YearMonth.of(...)` throws `DateTimeException`.

### `isSupported` vs. `isValidValue`

`isSupported(field)` answers **whether the temporal type has that field**. `range(field).isValidValue(value)` checks **whether a value falls within a range for that field**. The two methods are not interchangeable: a `LocalDate` supports `DAY_OF_MONTH` yet rejects the value `30` if the date itself is in February 2024.

## 8. Java Program: Refined Ranges and Exceptions

Create `RangeAndErrorDemo.java`:

```java
import java.time.*;
import java.time.temporal.*;

public class RangeAndErrorDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, 2, 29);

        ValueRange generic =
                ChronoField.DAY_OF_MONTH.range();
        ValueRange refined =
                date.range(ChronoField.DAY_OF_MONTH);

        System.out.println("general month-day range = " +
                generic);
        System.out.println("refined month-day range = " +
                refined);
        System.out.println("general accepts 31 = " +
                generic.isValidValue(31));
        System.out.println("refined accepts 31 = " +
                refined.isValidValue(31));

        System.out.println("Feb 2024 valid day 29 = " +
                YearMonth.of(2024, 2).isValidDay(29));
        System.out.println("Feb 2023 valid day 29 = " +
                YearMonth.of(2023, 2).isValidDay(29));

        System.out.println("day-of-month adjusted = " +
                date.with(ChronoField.DAY_OF_MONTH, 28));
        System.out.println("month changed = " +
                date.with(ChronoField.MONTH_OF_YEAR, 4));

        try {
            date.with(ChronoField.DAY_OF_MONTH, 30);
        } catch (DateTimeException ex) {
            System.out.println("invalid day = " +
                    ex.getClass().getSimpleName());
        }

        try {
            date.get(ChronoField.EPOCH_DAY);
        } catch (DateTimeException ex) {
            System.out.println("get epoch day = " +
                    ex.getClass().getSimpleName());
        }

        try {
            LocalTime.NOON.get(ChronoField.NANO_OF_DAY);
        } catch (DateTimeException ex) {
            System.out.println("get nano of day = " +
                    ex.getClass().getSimpleName());
        }

        System.out.println("range valid int = " +
                refined.isValidIntValue(29));
    }
}
```

```bash
javac -encoding UTF-8 RangeAndErrorDemo.java
java RangeAndErrorDemo
```

```text
general month-day range = 1 - 28/31
refined month-day range = 1 - 29
general accepts 31 = true
refined accepts 31 = false
Feb 2024 valid day 29 = true
Feb 2023 valid day 29 = false
day-of-month adjusted = 2024-02-28
month changed = 2024-04-29
invalid day = DateTimeException
get epoch day = UnsupportedTemporalTypeException
get nano of day = UnsupportedTemporalTypeException
range valid int = true
```

**Further explanation of `with(field,value)`:** `date.with(DAY_OF_MONTH, 30)` is invalid for February 2024 and throws an exception. However, `date.with(MONTH_OF_YEAR, 4)` switches to April and returns **April 29** (which still exists). Other month/year adjustments may even adjust to the last day of the month if the old day-of-month exceeds the new month's range. Do not use `with` as a substitute for user input validation.

## 9. `ChronoUnit`: Units for Addition/Subtraction and Span Measurement

`ChronoUnit` is an enum implementing `TemporalUnit`. Common groups:

| Group | Unit | Example |
| --- | --- | --- |
| Time | `NANOS` | Add 100 nanoseconds |
| Time | `MICROS`, `MILLIS` | Add micro/milliseconds |
| Time | `SECONDS`, `MINUTES` | Add seconds/minutes |
| Time | `HOURS`, `HALF_DAYS` | Add hours/half-days |
| Calendar | `DAYS`, `WEEKS` | Calendar days/weeks |
| Calendar | `MONTHS`, `YEARS` | Calendar months/years |
| Calendar | `DECADES`, `CENTURIES`, `MILLENNIA` | Large calendar spans |
| Calendar | `ERAS` | Switch era when supported by the type |
| Not a normal additive amount | `FOREVER` | Infinite unit, typically unsupported by types for `plus/until` |

Not every `ChronoUnit` works with every type.

**`ChronoUnit.DAYS` is a day unit; when applied to `LocalDate`, it means a calendar day.** On `Instant`, `DAYS` means 86,400 seconds because `Instant` is on the timeline and has no time zone. With `ZonedDateTime`, adding days uses calendar semantics and may differ from exact 24 elapsed hours across DST. Thus, **the same unit name can carry different calendar/timeline meanings depending on the type**.

### Classifying Units

`ChronoUnit.DAYS.isDateBased()` is true; `ChronoUnit.HOURS.isTimeBased()` is true. `isDurationEstimated()` indicates whether the unit's length is estimated (typically date-based units like months/years/days in a zoned calendar context), without asserting that every month has the exact same number of nanoseconds.

`ChronoUnit.MONTHS.getDuration()` returns an **estimated duration** used in the unit API; it does **not** mean every real month has that exact duration. The real duration of "one month" depends on month/year and zone. Do not use the estimated duration of `MONTHS` to compute accounting period end dates.

## 10. Checking Unit Support with `isSupported(TemporalUnit)`

`Temporal.isSupported(TemporalUnit)` checks **whether a unit can be used for addition/subtraction on that type**. For example:

```java
LocalDate date = LocalDate.of(2024, 2, 28);

date.isSupported(ChronoUnit.DAYS);  // true
date.isSupported(ChronoUnit.HOURS); // false

LocalTime time = LocalTime.of(11, 0);
time.isSupported(ChronoUnit.MINUTES); // true
time.isSupported(ChronoUnit.DAYS);    // false
```

Illustrative snippet importing `java.time.*` and `java.time.temporal.ChronoUnit`.

Summary table:

| Temporal | `DAYS` | `HOURS` | `MONTHS` |
| --- | --- | --- | --- |
| `LocalDate` | true | **false** | true |
| `LocalTime` | **false** | true | **false** |
| `LocalDateTime` | true | true | true |
| `Instant` | true (each day = 24 hours on timeline) | true | **false** |
| `ZonedDateTime` | true | true | true |

`LocalDate.plus(1, ChronoUnit.HOURS)` throws `UnsupportedTemporalTypeException`. This is an error because the **unit is outside the type's capabilities**, not because "the hour field is 0". `LocalTime.plus(2, HOURS)` wraps the clock hour past midnight into another day's time-of-day, but does not track elapsed days.

**Do not confuse**:
- `date.isSupported(ChronoField.DAY_OF_MONTH)` is a **field check**.
- `date.isSupported(ChronoUnit.DAYS)` is a **unit check**.

Same method name, yet **the parameters are different interfaces**. A variable typed as `TemporalAccessor` only has the `TemporalField` overload; to call the `TemporalUnit` overload, you need a `Temporal` object.

## 11. Counting Units with `between` and Adjusting with `plus`

Equivalent expressions for a unit supported by the type:

```java
LocalDate start = LocalDate.of(2024, 2, 28);
LocalDate end = start.plus(2, ChronoUnit.DAYS);

long count1 = ChronoUnit.DAYS.between(start, end);
long count2 = start.until(end, ChronoUnit.DAYS);
// count1 == count2 == 2
```

This is a snippet inside a method importing `java.time.*` and `java.time.temporal.ChronoUnit`.

General operations:
- `temporal.plus(amount, unit)`: adds a number of units, returning a new temporal of that type.
- `temporal.minus(amount, unit)`: subtracts a number of units.
- `unit.addTo(temporal, amount)`: reverse-direction API (calling on the temporal is usually preferred for readability).
- `unit.between(start, end)`: returns the number of whole units between two valid temporals, in the direction `start` → `end`.
- `temporal.until(end, unit)`: equivalent expression to `between`.

**`between` does not round up** when part of a unit is missing. For example, from `2024-03-01T10:00` to `2024-03-02T09:59` is less than 24 hours, so `ChronoUnit.DAYS.between(LocalDateTime, LocalDateTime)` returns **0**, even though the calendar has moved to the next day. If you only want the distance between **two `LocalDate` values**, compare `toLocalDate()` to get calendar days; do not conclude from a `0` result that two timestamps fall on the same date.

`ChronoUnit.HOURS.between(LocalDate, LocalDate)` is invalid: `LocalDate` has no hour information. Check `date.isSupported(ChronoUnit.HOURS)` before computing if the type can vary.

### A Unit Count Is Whole Units, Not a Returned Duration/Period

`ChronoUnit.DAYS.between(...)` returns a `long` — a count of units. It does not return a `Duration` or `Period`. `Duration.between(...)` and `Period.between(...)` are separate APIs with different goals, type scopes, and representations. Do not assume a count of `DAYS` units is a timestamp or a fixed number of seconds in every zone.

## 12. Java Program: Unit Support, between, plus, and Errors

Create `UnitSupportDemo.java`:

```java
import java.time.*;
import java.time.temporal.*;

public class UnitSupportDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, 2, 28);
        LocalTime time = LocalTime.of(11, 0);
        LocalDateTime dateTime =
                LocalDateTime.of(2024, 2, 28, 11, 0);
        Instant instant =
                Instant.parse("2024-02-28T11:00:00Z");

        System.out.println("date supports days = " +
                date.isSupported(ChronoUnit.DAYS));
        System.out.println("date supports hours = " +
                date.isSupported(ChronoUnit.HOURS));
        System.out.println("time supports minutes = " +
                time.isSupported(ChronoUnit.MINUTES));
        System.out.println("time supports days = " +
                time.isSupported(ChronoUnit.DAYS));
        System.out.println("date-time supports hours = " +
                dateTime.isSupported(ChronoUnit.HOURS));
        System.out.println("instant supports days = " +
                instant.isSupported(ChronoUnit.DAYS));
        System.out.println("instant supports months = " +
                instant.isSupported(ChronoUnit.MONTHS));
        System.out.println("date supports forever = " +
                date.isSupported(ChronoUnit.FOREVER));

        System.out.println("DAYS date-based = " +
                ChronoUnit.DAYS.isDateBased());
        System.out.println("HOURS time-based = " +
                ChronoUnit.HOURS.isTimeBased());

        System.out.println("plus 2 days = " +
                date.plus(2, ChronoUnit.DAYS));
        System.out.println("plus 2 hours = " +
                time.plus(2, ChronoUnit.HOURS));
        System.out.println("days between = " +
                ChronoUnit.DAYS.between(
                        date, date.plusDays(2)));

        System.out.println("partial days between = " +
                ChronoUnit.DAYS.between(
                        LocalDateTime.of(2024, 3, 1, 10, 0),
                        LocalDateTime.of(2024, 3, 2, 9, 59)));

        try {
            date.plus(1, ChronoUnit.HOURS);
        } catch (UnsupportedTemporalTypeException ex) {
            System.out.println("unsupported date hours = " +
                    ex.getClass().getSimpleName());
        }

        try {
            ChronoUnit.HOURS.between(
                    date, date.plusDays(1));
        } catch (UnsupportedTemporalTypeException ex) {
            System.out.println("unsupported between hours = " +
                    ex.getClass().getSimpleName());
        }
    }
}
```

```bash
javac -encoding UTF-8 UnitSupportDemo.java
java UnitSupportDemo
```

```text
date supports days = true
date supports hours = false
time supports minutes = true
time supports days = false
date-time supports hours = true
instant supports days = true
instant supports months = false
date supports forever = false
DAYS date-based = true
HOURS time-based = true
plus 2 days = 2024-03-01
plus 2 hours = 13:00
days between = 2
partial days between = 0
unsupported date hours = UnsupportedTemporalTypeException
unsupported between hours = UnsupportedTemporalTypeException
```

This is actual output run on the JDK. `2024-02-28` plus 2 days becomes `2024-03-01` because 2024 has Feb 29. `partial days between = 0` indicates **not enough elapsed time for one whole day** when two `LocalDateTime` values are 23 hours 59 minutes apart, rather than denying that they fall on two different calendar dates.

## 13. `TemporalField` and `TemporalUnit` Both Use Double Dispatch

These two interfaces are not limited to enums. When you call:

```java
temporal.isSupported(field);
temporal.getLong(field);
temporal.with(field, newValue);
```

If `field` is a `ChronoField`, `java.time` classes usually handle it directly. If `field` is another implementation (e.g., `WeekFields.ISO.weekOfWeekBasedYear()`), the API can delegate to `TemporalField` to invoke `isSupportedBy`, `getFrom`, `rangeRefinedBy`, or `adjustInto` per the contract.

Similarly for units:

```java
temporal.isSupported(unit);
temporal.plus(amount, unit);
temporal.until(end, unit);
```

If `unit` is a `ChronoUnit`, the type may handle it directly; if it is another unit, methods of `TemporalUnit` such as `isSupportedBy`, `addTo`, and `between` may be called. This is a valid **extension mechanism** of `java.time.temporal`.

The snippets above are **conceptual code assuming `temporal`, `field`, `unit`, `newValue`, `amount`, and `end` already exist**, not standalone classes. When writing generic code, checking support is a necessary step, especially if fields/units come from external libraries.

### Selected Interface Methods

`TemporalField`:
- `getBaseUnit()`: the base unit of the field, e.g., `DAY_OF_MONTH` typically uses `DAYS`.
- `getRangeUnit()`: the enclosing range unit of the field, e.g., `DAY_OF_MONTH` has range unit `MONTHS`.
- `isDateBased()` / `isTimeBased()`: classifies the field.
- `range()` / `rangeRefinedBy(temporal)`: general range and refined range.
- `isSupportedBy(temporal)` / `getFrom(temporal)`: check/query.
- `adjustInto(temporal, value)`: creates an adjusted temporal.

`TemporalUnit`:
- `getDuration()`: representative or estimated duration of the unit.
- `isDurationEstimated()`, `isDateBased()`, `isTimeBased()`: describe characteristics.
- `isSupportedBy(temporal)`: applicability of the unit.
- `addTo(temporal, amount)` / `between(a,b)`: addition and counting.

**Prefer calling via the temporal value** (e.g., `date.isSupported(field)`, `date.getLong(field)`, `date.plus(2, unit)`) instead of invoking the reverse methods directly on field/unit, unless you are implementing the abstraction itself.

## 14. Writing Safe Field-Reading Functions with `TemporalAccessor`

A generic function accepting `TemporalAccessor` can describe a value without enforcing that every type contains both date and time:

```java
static String simpleSummary(TemporalAccessor value) {
    StringBuilder s = new StringBuilder();

    if (value.isSupported(ChronoField.YEAR)) {
        s.append("year=")
         .append(value.get(ChronoField.YEAR));
    }
    if (value.isSupported(ChronoField.HOUR_OF_DAY)) {
        s.append(" hour=")
         .append(value.get(ChronoField.HOUR_OF_DAY));
    }
    if (value.isSupported(ChronoField.INSTANT_SECONDS)) {
        s.append(" instantSeconds=")
         .append(value.getLong(ChronoField.INSTANT_SECONDS));
    }

    return s.toString().trim();
}
```

This is an **illustrative method inside a class importing `java.time.temporal.*`**. It can be called with `LocalDate`, `LocalTime`, `LocalDateTime`, or `Instant`. Do not use `get(ChronoField.INSTANT_SECONDS)` because that field requires `long`.

**`isSupported(field)` is a capability check, not a "catch-all error guard".** Custom field implementations can fail calculations, overflow, or encounter invalid states even when the field is supported. Do not catch every exception and silently return 0. If a missing field is valid, represent it with an optional result (such as `OptionalLong`) or choose a domain-appropriate fallback.

Do not default missing fields to `0`, because `HOUR_OF_DAY = 0` means **actual 00:00** for a temporal with hours, which is completely different from "contains no hour information".

## 15. `TemporalQuery` and `TemporalQueries.precision()`

`TemporalAccessor.query(TemporalQuery<R>)` supports general queries over date-time values. `TemporalQueries` provides built-in queries such as `precision()`, `zone()`, `offset()`, `localDate()`, `localTime()`, and `chronology()` when supported by the type.

`TemporalQueries.precision()` returns the **smallest precision unit represented by the type per its contract**, for example:
- `LocalDate` → `DAYS`.
- `LocalTime` → `NANOS`.
- `LocalDateTime` → `NANOS`.
- `Instant` → `NANOS`.
- `YearMonth` → `MONTHS`.

This **does not mean a running `Clock` actually measures accurately to the nanosecond**. Precision here is a representational property of the type; physical resolution/accuracy of the system clock is a separate matter.

If a query has no appropriate answer, `query(...)` may return `null` depending on the query/type. Do not treat every query as guaranteed to return a non-null value. When you only want to know whether a specific field is supported, `isSupported(field)` is clearer than trying to infer it from `precision`.

## 16. Java Program: Reading Different TemporalAccessors

Create `GenericTemporalDemo.java`:

```java
import java.time.*;
import java.time.temporal.*;

public class GenericTemporalDemo {
    static String describe(TemporalAccessor value) {
        StringBuilder s = new StringBuilder(
                value.getClass().getSimpleName());

        s.append(" precision=")
                .append(value.query(
                        TemporalQueries.precision()));

        if (value.isSupported(ChronoField.YEAR)) {
            s.append(" year=")
                    .append(value.get(ChronoField.YEAR));
        }

        if (value.isSupported(ChronoField.HOUR_OF_DAY)) {
            s.append(" hour=")
                    .append(value.get(ChronoField.HOUR_OF_DAY));
        }

        if (value.isSupported(ChronoField.INSTANT_SECONDS)) {
            s.append(" epochSecond=")
                    .append(value.getLong(
                            ChronoField.INSTANT_SECONDS));
        }
        return s.toString();
    }

    public static void main(String[] args) {
        System.out.println(
                describe(LocalDate.of(2024, 2, 29)));
        System.out.println(
                describe(LocalTime.of(15, 30)));
        System.out.println(
                describe(LocalDateTime.of(2024, 2, 29, 15, 30)));
        System.out.println(
                describe(Instant.parse("2024-02-29T00:00:00Z")));

        System.out.println("Month precision = " +
                YearMonth.of(2024, 2)
                        .query(TemporalQueries.precision()));
    }
}
```

```bash
javac -encoding UTF-8 GenericTemporalDemo.java
java GenericTemporalDemo
```

```text
LocalDate precision=Days year=2024
LocalTime precision=Nanos hour=15
LocalDateTime precision=Nanos year=2024 hour=15
Instant precision=Nanos epochSecond=1709164800
Month precision = Months
```

The output shows that the utility does not ask `Instant` for `YEAR` or `LocalDate` for `HOUR_OF_DAY`. Different fields are read **conditionally**. `precision=Days` does not turn `LocalDate` into a `Duration`, nor does it mean a calendar day equals exactly 86,400 seconds in every zone.

## 17. Extended Fields and Units: `IsoFields` and `WeekFields`

Not all fields belong to `ChronoField`. For example:
- `IsoFields.QUARTER_OF_YEAR`: ISO quarter of the year, from 1 to 4.
- `IsoFields.DAY_OF_QUARTER`: day within the quarter.
- `IsoFields.WEEK_BASED_YEAR`: **ISO week-based year**, distinct from calendar year.
- `IsoFields.WEEK_OF_WEEK_BASED_YEAR`: week number within the week-based year.
- `WeekFields.ISO.weekBasedYear()` and `weekOfWeekBasedYear()`: week fields according to ISO rules.
- `IsoFields.QUARTER_YEARS`: a `TemporalUnit` for quarter-years.

These APIs remain available in Java 8+ and illustrate the field/unit extension mechanism. `LocalDate` can support these fields/units by computing them from its underlying `ChronoField` values.

**Be careful: `YEAR` differs from `WEEK_BASED_YEAR`.** The date `2019-12-30` belongs to calendar year **2019** yet ISO week-based year **2020**, week 1. If a formatter uses `YYYY` (week-based year) instead of `uuuu` (proleptic calendar year), dates at the end of December can appear to "roll into the new year" too early.

`WeekFields.ISO` defines weeks starting on Monday, with week 1 requiring at least four days in the new year. For other countries or regulations, the week start day and week-1 rule may differ; do not assume every reporting system uses ISO weeks.

## 18. Java Program: Week/Quarter Fields and the QUARTER_YEARS Unit

Create `IsoWeekDemo.java`:

```java
import java.time.*;
import java.time.temporal.*;

public class IsoWeekDemo {
    public static void main(String[] args) {
        LocalDate edge = LocalDate.of(2019, 12, 30);

        TemporalField isoWeekYear =
                WeekFields.ISO.weekBasedYear();
        TemporalField isoWeek =
                WeekFields.ISO.weekOfWeekBasedYear();

        System.out.println("calendar year = " +
                edge.get(ChronoField.YEAR));
        System.out.println("ISO week-based year = " +
                edge.get(isoWeekYear));
        System.out.println("ISO week = " +
                edge.get(isoWeek));
        System.out.println("IsoFields week year = " +
                edge.get(IsoFields.WEEK_BASED_YEAR));

        System.out.println("date supports ISO week year = " +
                edge.isSupported(isoWeekYear));
        System.out.println("time supports ISO week year = " +
                LocalTime.NOON.isSupported(isoWeekYear));

        System.out.println("quarter = " +
                edge.get(IsoFields.QUARTER_OF_YEAR));

        System.out.println("quarter years add = " +
                edge.plus(1, IsoFields.QUARTER_YEARS));
        System.out.println("date supports quarter years = " +
                edge.isSupported(IsoFields.QUARTER_YEARS));
    }
}
```

```bash
javac -encoding UTF-8 IsoWeekDemo.java
java IsoWeekDemo
```

```text
calendar year = 2019
ISO week-based year = 2020
ISO week = 1
IsoFields week year = 2020
date supports ISO week year = true
time supports ISO week year = false
quarter = 4
quarter years add = 2020-03-30
date supports quarter years = true
```

`LocalTime.NOON` does not know the day of week or year, so it does not support week-based-year fields. `LocalDate` has sufficient calendar information to compute them. Adding `1 QUARTER_YEARS` from `2019-12-30` corresponds to three calendar months, yielding `2020-03-30`, rather than a fixed number of seconds.

Do not use ISO week fields in report data that follows **custom week rules** without verifying the contract; choose an appropriate `WeekFields`.

## 19. Case Study: Same Unit Name, Different Semantics Across Temporals

This is critical when building generic APIs:

`ChronoUnit.DAYS` in these two expressions:

```java
Instant instant = Instant.parse(
        "2024-03-09T17:00:00Z");

Instant nextInstant =
        instant.plus(1, ChronoUnit.DAYS);
```

and:

```java
ZonedDateTime ny = ZonedDateTime.of(
        2024, 3, 9, 12, 0, 0, 0,
        ZoneId.of("America/New_York"));

ZonedDateTime nextLocalDay =
        ny.plus(1, ChronoUnit.DAYS);
```

**does not have the same elapsed semantics across a DST transition**:
- For `Instant`, adding `DAYS` corresponds to 86,400 seconds on the timeline.
- For `ZonedDateTime`, adding `DAYS` performs local calendar addition and then resolves the offset; across New York's DST transition, from noon `2024-03-09` to noon `2024-03-10` only **23 hours** elapse.
- `ZonedDateTime.plus(24, ChronoUnit.HOURS)` adds 24 timeline hours and can produce **13:00** local time.

Therefore, `isSupported(unit) == true` only states **the unit can be applied**; it does not guarantee every type interprets that operation as a fixed number of seconds. Choosing the temporal type and unit must be domain-driven. For timeouts use an elapsed timer/`Duration`; for regional daily schedules use calendar/zone types.

Do not swap `Period.ofDays(1)` for `Duration.ofDays(1)` in a scheduling application for a DST zone. A calendar-day period and a 24-hour duration serve different purposes.

## 20. `Clock`: A Source of "Now", Not a TemporalField or TemporalUnit

`java.time.Clock` is an abstraction providing **the current instant along with a ZoneId**. It is **not** a `TemporalField` or `TemporalUnit`, and you cannot ask `clock.isSupported(ChronoUnit.HOURS)`. You must obtain a date-time value from the `Clock` and then query that type:

```java
Clock clock = Clock.fixed(
        Instant.parse("2024-06-15T18:30:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));

LocalDate today = LocalDate.now(clock);
boolean canAddDays =
        today.isSupported(ChronoUnit.DAYS); // true

Instant eventTime = Instant.now(clock);
long epochSeconds =
        eventTime.getLong(ChronoField.INSTANT_SECONDS);
```

Illustrative snippet inside a method importing `java.time.*` and `java.time.temporal.*`. `Clock.fixed` is useful for reproducible tests; production can use `Clock.systemUTC()` or `Clock.system(zone)` as needed. **`Clock` does not turn `LocalDate` into a time-bearing type**, and obtaining a `LocalDate` from a `Clock` applies the Clock's zone.

At `2024-06-15T18:30Z`, Vietnam time is `01:30` on **2024-06-16**. Taking only the UTC `LocalDate` and assuming it is Vietnam's date would be wrong at this boundary.

## 21. Java Program: Clock, TemporalField, and TemporalUnit

Create `ClockTemporalDemo.java`:

```java
import java.time.*;
import java.time.temporal.*;

public class ClockTemporalDemo {
    public static void main(String[] args) {
        Clock fixed = Clock.fixed(
                Instant.parse("2024-06-15T18:30:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        LocalDate localDate = LocalDate.now(fixed);
        LocalDateTime localDateTime =
                LocalDateTime.now(fixed);
        Instant now = Instant.now(fixed);

        System.out.println("fixed instant = " + now);
        System.out.println("local date = " + localDate);
        System.out.println("local date-time = " +
                localDateTime);
        System.out.println("clock zone = " +
                fixed.getZone());

        System.out.println("localDate month field = " +
                localDate.get(ChronoField.MONTH_OF_YEAR));
        System.out.println("localDate supports HOURS = " +
                localDate.isSupported(ChronoUnit.HOURS));
    }
}
```

```bash
javac -encoding UTF-8 ClockTemporalDemo.java
java ClockTemporalDemo
```

```text
fixed instant = 2024-06-15T18:30:00Z
local date = 2024-06-16
local date-time = 2024-06-16T01:30
clock zone = Asia/Ho_Chi_Minh
localDate month field = 6
localDate supports HOURS = false
```

From the same `Clock` with a fixed `Instant`, `LocalDate.now(clock)` obtains the date in the zone attached to the `Clock`. Subsequent read/add capabilities belong to **`LocalDate`**, not to `Clock`.

Do not use `Clock.fixed` as a replacement for `System.nanoTime()` or to simulate CPU latency; it is an abstraction of the current instant suitable for testing zoned date-time fields. A simulated elapsed ticker is a different concept.

## 22. Exceptions and Support Checks: When to Catch vs. Reject Upfront?

Common exceptions:
- **`UnsupportedTemporalTypeException`**: field/unit is unsupported by the type, e.g., `date.get(HOUR_OF_DAY)`, `date.plus(1,HOURS)`.
- **`DateTimeException`**: date-time exception family, e.g., setting a nonexistent day of month via `date.with(DAY_OF_MONTH, 30)` in February.
- **`ArithmeticException`**: may occur if a temporal calculation overflows numeric/supported bounds per contract, e.g., very large calculations.
- **`NullPointerException`**: may occur when passing a null field/unit or temporal into an API requiring non-null.

Do not write generic code like this:

```java
try {
    return temporal.get(ChronoField.HOUR_OF_DAY);
} catch (Exception ignored) {
    return 0;
}
```

This is an **anti-pattern inside a method** with `temporal` already defined. A result of `0` could mean **00:00** while simultaneously masking **having no hour at all**, causing business bugs. If a missing field is expected, check `isSupported` and use a type that clearly represents the state.

Illustrative helper example:

```java
static java.util.OptionalInt hourIfPresent(
        TemporalAccessor temporal) {
    if (!temporal.isSupported(
            ChronoField.HOUR_OF_DAY)) {
        return java.util.OptionalInt.empty();
    }
    return java.util.OptionalInt.of(
            temporal.get(ChronoField.HOUR_OF_DAY));
}
```

This snippet lives inside a class importing `java.time.temporal.*`. `OptionalInt.empty()` is distinct from an hour value of `0`. If the system **requires an hour**, a clear validation error may be better than `Optional`; that depends on the caller's contract.

### Do Not Over-Check Known-Type Getters

A `LocalDate date` always has valid year/month/day fields by type; there is no need to call `isSupported(YEAR)` every time before `date.getYear()`. For generic utilities accepting `TemporalAccessor`, the check level differs because the input type might be `LocalDate`, `LocalTime`, or `Instant`.

### Is `isSupported` Enough to Guarantee No Exception Is Ever Thrown?

No. It determines whether the type supports the field/unit; a new value can still be out of range, arithmetic can overflow, a custom `TemporalField` may have its own constraints, or a parameter may be inappropriate. **`isSupported` ≠ validating every value ≠ try/catching every error**.

## 23. API Decision Chart

| What do you want to do? | Right API | What to check |
| --- | --- | --- |
| Read day of month from `LocalDate` | `getDayOfMonth()` | Type is clear, no dynamic lookup needed |
| Read a caller-selected field | `isSupported(field)` then `get`/`getLong` | Does type have field? Can range exceed `int`? |
| Check Feb 29 validity in a specific year | `YearMonth.isValidDay` or `LocalDate.of` | Leap year, valid month |
| Inspect valid range of a field | `temporal.range(field)` | Context-specific range, not just generic |
| Add 2 days to `LocalDate` | `plusDays(2)` or `plus(2,DAYS)` | Unit is calendar days |
| Add 2 hours to `LocalTime` | `plusHours(2)` or `plus(2,HOURS)` | Type does not store days |
| Count days between two `LocalDate`s | `ChronoUnit.DAYS.between` | Start/end direction, unit |
| Count hours between two `Instant`s | `ChronoUnit.HOURS.between` / `Duration.between` | UTC timeline |
| Count whole days between two `LocalDateTime`s | `ChronoUnit.DAYS.between` | May return 0 if less than a full day |
| Get ISO week-based year | `WeekFields.ISO.weekBasedYear()` | Differs from calendar `YEAR` |
| Add a calendar quarter | `IsoFields.QUARTER_YEARS` when supported | Month/end-of-month rules |
| Get current date in Vietnam | `LocalDate.now(Clock)` | `Clock` has appropriate `ZoneId` |
| Convert `LocalDateTime` to `Instant` | Pick `ZoneId`/`ZoneOffset` first | DST gap/overlap policy |

When generic handling is unnecessary, specialized methods are usually better:
- `date.plusDays(2)` is shorter and easier to read than `date.plus(2,ChronoUnit.DAYS)`.
- `instant.getEpochSecond()` is clearer than `instant.getLong(ChronoField.INSTANT_SECONDS)`.
- `date.lengthOfMonth()` or `YearMonth.isValidDay(day)` is clearer than inferring valid dates via generic ranges.

Generic temporal APIs are useful when fields/units vary **at runtime** or when writing multi-type libraries.

## 24. Minimum Test Matrix and Design Pitfalls

**Cases to test for fields:**
1. `LocalDate` has `YEAR` but not `HOUR_OF_DAY`.
2. `LocalTime` has `HOUR_OF_DAY` but not `DAY_OF_MONTH`.
3. `LocalDateTime` does not have `INSTANT_SECONDS` without a zone.
4. `Instant` has `INSTANT_SECONDS` but not `YEAR`.
5. `getLong(EPOCH_DAY)`/`getLong(NANO_OF_DAY)` succeed; `get(...)` for these two fields throws per contract.
6. Generic `ChronoField.DAY_OF_MONTH.range()` differs from `date.range(DAY_OF_MONTH)` in February.
7. `YearMonth.isValidDay(29)` is true/false depending on leap year.
8. Extended fields `IsoFields`, `WeekFields` for dates near year boundaries.

**Cases to test for units:**
1. `LocalDate` supports `DAYS`, does not support `HOURS`.
2. `LocalTime` supports `MINUTES`/`HOURS`, does not support `DAYS`.
3. `Instant` supports `DAYS` but not `MONTHS` because it has no calendar months.
4. `ChronoUnit.FOREVER` is not a finite addition to `LocalDate`.
5. `between` in negative/positive directions and whole-unit counts.
6. `plus(1, DAYS)` on `ZonedDateTime` across DST can differ from `plus(24,HOURS)`.
7. Adding very large amounts can overflow the type's bounds even if the unit is supported.

**Design pitfalls:**
- Calling `isSupported(ChronoField.HOUR_OF_DAY)` and then reading `getLong(ChronoField.INSTANT_SECONDS)`: you checked a **different field** than the one you read, guaranteeing nothing.
- Checking only `ChronoField.DAY_OF_MONTH.range()` and allowing Feb 31: the generic range **knows nothing of year/month**.
- Treating `EPOCH_DAY` as milliseconds: wrong unit even though both are stored in `long`.
- Calling `getLong` on an unsupported field and catching broadly: does not solve missing-field data issues.
- Using `Duration.ofDays(1)` for a **calendar-day cycle in a DST zone**: can drift in local time.
- Using `ChronoUnit.MONTHS.getDuration()` to assume every month has the same number of seconds: months have different lengths.
- Treating `TemporalQueries.precision()==NANOS` as a physical clock accurate to the nanosecond: type precision and clock resolution differ.
- Assuming `ChronoField` is the complete list of fields: `IsoFields`, `WeekFields`, and custom implementations extend it.
- Implementing custom `TemporalField`/`TemporalUnit` when built-ins already suffice: increases risk of contract violations; only do so when domain-specific semantics are genuinely required.

## 25. Self-Check Exercises

**Q1.** How do `ChronoField.DAY_OF_MONTH` and `ChronoUnit.DAYS` differ?  
**Answer:** One is a field returning the **day within the month**, while the other is a unit for adding/subtracting/counting **numbers of days**.

**Q2.** Does `TemporalAccessor` have a `plus(amount,unit)` method?  
**Answer:** No. That interface is for querying; `Temporal` extends it to support addition/subtraction and adjustment operations.

**Q3.** What is `LocalDate.isSupported(ChronoField.HOUR_OF_DAY)`?  
**Answer:** `false`. `LocalDate` does not store hours.

**Q4.** What is `LocalDate.isSupported(ChronoUnit.HOURS)`?  
**Answer:** `false`. You cannot add an hour unit to a `LocalDate` as if it had time-of-day.

**Q5.** Is `LocalDateTime.isSupported(ChronoField.INSTANT_SECONDS)` true?  
**Answer:** No. It lacks an offset/zone to pinpoint an instant.

**Q6.** Is `Instant.isSupported(ChronoUnit.MONTHS)` true?  
**Answer:** No. `Instant` has no calendar-month concept without selecting a zone/calendar.

**Q7.** Why can `date.get(ChronoField.EPOCH_DAY)` throw an exception even when the current epoch day is smaller than `Integer.MAX_VALUE`?  
**Answer:** The **overall** range of the field can exceed `int`; use `getLong(EPOCH_DAY)`.

**Q8.** Does `ChronoField.DAY_OF_MONTH.range().isValidValue(31)` confirm that February 31 is valid?  
**Answer:** No. The generic range does not know the month/year; use `YearMonth.isValidDay`.

**Q9.** What is `ChronoUnit.DAYS.between(2024-03-01T10:00, 2024-03-02T09:59)` for two `LocalDateTime` values?  
**Answer:** `0`, because one whole day has not elapsed, even though the two values lie on different calendar dates.

**Q10.** What are `YEAR` and week-based-year for `2019-12-30`?  
**Answer:** Calendar `YEAR` = 2019; ISO week-based-year = 2020, ISO week 1.

**Q11.** Which interface does `IsoFields.QUARTER_YEARS` implement?  
**Answer:** `TemporalUnit`; whereas `IsoFields.QUARTER_OF_YEAR` is a `TemporalField`.

**Q12.** What does `TemporalQueries.precision()` return for `LocalDate`?  
**Answer:** `ChronoUnit.DAYS`, reflecting the granularity represented by the type.

**Q13.** A fixed `Clock` at `2024-06-15T18:30:00Z` with `Asia/Ho_Chi_Minh` gives what date for `LocalDate.now(clock)`?  
**Answer:** `2024-06-16`, because it has already rolled into the next day in Vietnam.

**Q14.** Does `isSupported(unit) == true` prove that adding one day always equals 24 elapsed hours?  
**Answer:** No. You must consider the temporal's semantics; `ZonedDateTime` across DST can differ from 24 hours.

**Q15.** If a utility needs to read the hour but the `TemporalAccessor` might just be a `LocalDate`, what should you do?  
**Answer:** Check `isSupported(HOUR_OF_DAY)` and return either the value or a clear missing-field state (e.g., `OptionalInt`), without defaulting the hour to 0.

## 26. Summary

- **`TemporalField` and `TemporalUnit` are two different dimensions:** fields read/adjust **components**, while units add/subtract/measure **spans**.
- **`TemporalAccessor`** serves field reading; **`Temporal`** extends it for unit-based addition/subtraction and difference calculation.
- For unknown fields, **call `isSupported(field)` before `get`/`getLong`**. For unknown units, **call `isSupported(unit)` before `plus`/`until`**.
- **`getLong` is required** for fields like `EPOCH_DAY`, `NANO_OF_DAY`, and `INSTANT_SECONDS`; `get` may reject them because the overall range exceeds `int`.
- **Context-refined `range(field)`** differs from generic `field.range()`; validate real date existence with `YearMonth.isValidDay`/factories when needed.
- **`ChronoUnit` is not synonymous with `Duration`:** `DAYS`, `MONTHS`, and `HOURS` have semantics matching the type, especially in zones with DST.
- **`IsoFields` and `WeekFields`** are active extensions handling quarters, ISO weeks, and week-based years.
- **`Clock`** creates a temporal at a specific instant/zone; `Clock` is neither a field nor a unit. Test with `Clock.fixed` whenever logic needs "now".
- Use the official `java.time` APIs present since Java 8 and actively maintained, without relying on obsolete approaches.

### Oracle Java SE 26 Documentation (Current)

- [`TemporalField`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalField.html): field contract, `isSupportedBy`, `rangeRefinedBy`, and `adjustInto`.
- [`TemporalUnit`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalUnit.html): unit contract, `isSupportedBy`, `addTo`, `between`.
- [`ChronoField`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoField.html): standard fields and ranges.
- [`ChronoUnit`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoUnit.html): standard units, `isDateBased`/`isTimeBased`/`getDuration`.
- [`TemporalAccessor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAccessor.html) and [`Temporal`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/Temporal.html): reading/adjusting and field/unit support.
- [`ValueRange`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ValueRange.html): validating values within a range.
- [`TemporalQueries`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalQueries.html): precision, zone, date/time queries.
- [`IsoFields`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/IsoFields.html) and [`WeekFields`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/WeekFields.html): week and quarter fields/units.
- [`LocalDate`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html), [`LocalTime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalTime.html), [`Instant`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html), [`ZonedDateTime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html), [`Clock`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html).
