# Reading Fields and Validating Values — Local Date and Time in Java

`LocalDate`, `LocalTime`, and `LocalDateTime` belong to Java 8's `java.time` API and continue to be used in modern JDKs. They model **ISO calendar dates**, **time within a day**, and **date + time on a local clock**. Choosing the right type makes the readable and validatable fields clear and distinct.

This topic focuses on: reading date/time components; using dedicated getters and `ChronoField`; identifying leap days and month lengths; distinguishing valid per-field ranges from valid date combinations; using the `of` factory and `STRICT` parsing; checking business conditions such as "appointment within the next 30 days"; and recognizing exceptions from invalid input. Complete runnable programs use Java 17+, while most of the core APIs have existed since Java 8.

## 1. Three Levels of Validity: Syntax, Calendar/Clock, Business

Date-time data does not merely need to match a format; it also needs to make sense:

1. **Syntactic validity**: for example, the string `"29/02/2024"` conforms to the pattern `dd/MM/uuuu`.
2. **Calendar and clock validity**: February has a 29th day **only in leap years**; April has no 31st day; `LocalTime.of(24,0)` is invalid because `LocalTime` uses hours 0–23.
3. **Business validity**: a date that exists on the calendar may still fall outside a registration window or on a day when the system does not operate.

Example:

| Input value | Each field in its own range? | `LocalDate`/`LocalTime` creation succeeds? | Why? |
| --- | --- | --- | --- |
| 29/02/2024 | Yes | Yes | 2024 is a leap year |
| 29/02/2023 | Yes for month 2 and day 29 individually | **No** | 2023 is not a leap year |
| 31/04/2024 | Yes for month 4 and day 31 individually | **No** | April only has 30 days |
| 23:59:59 | Yes | Yes | Hour/minute/second within range |
| 24:00 | **No** under `LocalTime.of` | **No** | Hour 24 is outside 0–23 |
| 10:60 | **No** | **No** | Minute 60 is outside 0–59 |

`LocalDate.of`/`LocalTime.of` check structural value validity, whereas rules like "bookings allowed only from today onward" are the application service's responsibility. **Do not conflate calendar errors with business errors** into a single ambiguous reason.

## 2. Common Getters by Type

| Field | `LocalDate` | `LocalTime` | `LocalDateTime` |
| --- | --- | --- | --- |
| Year | `getYear()` | No | `getYear()` |
| Month as enum | `getMonth()` | No | `getMonth()` |
| Month as integer | `getMonthValue()` | No | `getMonthValue()` |
| Day of month | `getDayOfMonth()` | No | `getDayOfMonth()` |
| Day of year | `getDayOfYear()` | No | `getDayOfYear()` |
| Day of week | `getDayOfWeek()` | No | `getDayOfWeek()` |
| Hour | No | `getHour()` | `getHour()` |
| Minute | No | `getMinute()` | `getMinute()` |
| Second | No | `getSecond()` | `getSecond()` |
| Nanosecond within second | No | `getNano()` | `getNano()` |
| Extract date or time part | Itself | Itself | `toLocalDate()` / `toLocalTime()` |

**`getMonth()` differs from `getMonthValue()`:** the former returns a `Month` enum such as `FEBRUARY`; the latter returns int `2`.

**`getDayOfWeek()` returns a `DayOfWeek` enum**, not a number from `Calendar`. `getDayOfWeek().getValue()` follows the ISO standard: **Monday = 1, Sunday = 7**. Do not assume every other API shares the same weekday numbering convention.

All three types are **immutable, thread-safe, and value-based**. Methods like `plusDays`/`plusHours`/`withMonth` create a new value without modifying the variable holding the original value. Use `equals` to compare values rather than relying on `==` identity comparison.

## 3. Reading Date Fields with `LocalDate`

Create an ISO date by year/month/day:

```java
LocalDate date = LocalDate.of(2024, 2, 29);

int year = date.getYear();             // 2024
Month month = date.getMonth();         // FEBRUARY
int monthNumber = date.getMonthValue();// 2
int day = date.getDayOfMonth();        // 29
int dayOfYear = date.getDayOfYear();   // 60
DayOfWeek weekday = date.getDayOfWeek();// THURSDAY
```

This code snippet is **placed inside a method**, assuming `java.time.*` has been imported. The weekday is `THURSDAY`, the 60th day of leap year 2024.

`LocalDate` also has these methods:
- `lengthOfMonth()`: number of days in the **stored month and year**.
- `lengthOfYear()`: `365` or `366`.
- `isLeapYear()`: whether the current date's year is a leap year.
- `toEpochDay()`: count of **calendar days** from ISO date `1970-01-01`. This is **not** epoch seconds/milliseconds of an `Instant`.
- `getDayOfWeek()`: directly usable for weekend logic or recurring schedules.

**You cannot call `LocalDate.getHour()`.** A `LocalDate` value contains no time, and has no "default hour 0" to read. If you need a time of day, create a separate `LocalTime` or combine them into a `LocalDateTime`.

### ISO Calendar and Leap Years

Leap years are normally divisible by 4, except century years not divisible by 400. There is no need to repeat this algorithm in every service: use `Year.isLeap` or `LocalDate.isLeapYear`. The `LocalDate.of` factories already understand ISO calendar structure, so avoid manually computing year/month/day by adding seconds or using fixed day-count arrays.

## 4. Java Program: Reading Fields and Leap Dates

Create file `DateFieldsDemo.java`:

```java
import java.time.LocalDate;

public class DateFieldsDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, 2, 29);

        System.out.println("date = " + date);
        System.out.println("year = " + date.getYear());
        System.out.println("month = " + date.getMonth());
        System.out.println("month value = " + date.getMonthValue());
        System.out.println("day = " + date.getDayOfMonth());
        System.out.println("day of year = " + date.getDayOfYear());
        System.out.println("day of week = " + date.getDayOfWeek());
        System.out.println("month length = " + date.lengthOfMonth());
        System.out.println("year length = " + date.lengthOfYear());
        System.out.println("leap year = " + date.isLeapYear());
        System.out.println("next day = " + date.plusDays(1));
        System.out.println("original = " + date);
    }
}
```

```bash
javac -encoding UTF-8 DateFieldsDemo.java
java DateFieldsDemo
```

```text
date = 2024-02-29
year = 2024
month = FEBRUARY
month value = 2
day = 29
day of year = 60
day of week = THURSDAY
month length = 29
year length = 366
leap year = true
next day = 2024-03-01
original = 2024-02-29
```

`next day` has advanced to 2024-03-01, while `original` remains Feb 29. `LocalDate` is immutable; forgetting to assign `date = date.plusDays(1)` when intending to update a variable is a common programming mistake.

## 5. Reading `LocalTime` and the Meaning of Nanoseconds

`LocalTime` holds a time of day without a date or time zone. It supports these fields:

| Component | Creation range via `LocalTime.of` |
| --- | --- |
| `hour` | `0..23` |
| `minute` | `0..59` |
| `second` | `0..59` |
| `nanoOfSecond` | `0..999_999_999` |

Example:

```java
LocalTime time = LocalTime.of(23, 59, 58, 123_000_000);

time.getHour();       // 23
time.getMinute();     // 59
time.getSecond();     // 58
time.getNano();       // 123000000
time.toSecondOfDay(); // 86398
time.toNanoOfDay();   // 86398123000000L
```

`getNano()` returns **nanoseconds within the current second**. `toNanoOfDay()` returns **total nanoseconds since the start of the day**, so it returns `long`. `toSecondOfDay()` is total seconds since `00:00:00`, excluding nanoseconds. `123_000_000` nanos equals 123 milliseconds, so the ISO printout of `LocalTime` here is `23:59:58.123`.

`LocalTime.MIN` is `00:00`; `LocalTime.MAX` is `23:59:59.999999999`. Do not call `LocalTime.of(24,0)` to mean "end of day": the factory throws `DateTimeException`. If a custom protocol permits `"24:00"`, the application must explicitly define converting it to **00:00 of the next day** instead of calling `LocalTime.of(24,0)`.

**Data type** precision down to nanoseconds does not prove the machine's physical clock has one-nanosecond accuracy. Those are two different concepts.

## 6. `LocalDateTime`: Combining Date and Time Fields, No Timezone

`LocalDateTime` can be constructed from two valid values:

```java
LocalDate day = LocalDate.of(2024, 2, 29);
LocalTime time = LocalTime.of(23, 59, 58, 123_000_000);
LocalDateTime dt = LocalDateTime.of(day, time);

dt.toLocalDate(); // 2024-02-29
dt.toLocalTime(); // 23:59:58.123
dt.getYear();     // 2024
dt.getHour();     // 23
```

Illustrative code inside a method with `import java.time.*`.

Keep these distinctions in mind:
- `LocalDateTime` has **wall-clock date and time**, yet **no offset** and **no ZoneId**.
- You cannot deduce a unique `Instant` from a `LocalDateTime` alone without choosing an offset/zone and DST resolution policy.
- `LocalDateTime.of(2024,3,10,2,30)` is valid in terms of calendar and time structure, even though in some DST time zones (e.g., New York) local time 02:30 never occurred on that day.
- If you need to store when an event occurred on the timeline, prefer `Instant` or a value with an explicit offset/zone, instead of assuming `LocalDateTime` defaults to UTC.

## 7. Java Program: LocalTime and LocalDateTime

Create file `TimeFieldsDemo.java`:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

public class TimeFieldsDemo {
    public static void main(String[] args) {
        LocalTime time =
                LocalTime.of(23, 59, 58, 123_000_000);
        LocalDateTime dt = LocalDateTime.of(
                LocalDate.of(2024, 2, 29), time);

        System.out.println("time = " + time);
        System.out.println("hour = " + time.getHour());
        System.out.println("minute = " + time.getMinute());
        System.out.println("second = " + time.getSecond());
        System.out.println("nano = " + time.getNano());
        System.out.println("second of day = " + time.toSecondOfDay());
        System.out.println("nano of day = " + time.toNanoOfDay());
        System.out.println("date-time = " + dt);
        System.out.println("date part = " + dt.toLocalDate());
        System.out.println("time part = " + dt.toLocalTime());
        System.out.println("date-time year = " + dt.getYear());
        System.out.println("date-time hour = " + dt.getHour());
    }
}
```

```bash
javac -encoding UTF-8 TimeFieldsDemo.java
java TimeFieldsDemo
```

```text
time = 23:59:58.123
hour = 23
minute = 59
second = 58
nano = 123000000
second of day = 86398
nano of day = 86398123000000
date-time = 2024-02-29T23:59:58.123
date part = 2024-02-29
time part = 23:59:58.123
date-time year = 2024
date-time hour = 23
```

This example uses fixed inputs, without `now()` or default time zones, so stdout does not vary with execution time.

## 8. Dynamic Access with `ChronoField` and `TemporalAccessor`

Specialized getters are usually the most readable. However, when writing generic components accepting `TemporalAccessor`, you can use the fields in `java.time.temporal.ChronoField`:

```java
LocalDate date = LocalDate.of(2024, 2, 29);
LocalTime time = LocalTime.of(23, 59, 58, 123_000_000);

date.get(ChronoField.DAY_OF_YEAR);       // 60
date.get(ChronoField.MONTH_OF_YEAR);     // 2
time.get(ChronoField.SECOND_OF_DAY);     // 86398
time.getLong(ChronoField.NANO_OF_DAY);   // 86398123000000L
date.getLong(ChronoField.EPOCH_DAY);     // 19782L
```

Illustrative snippet assuming `import java.time.*` and `java.time.temporal.ChronoField`. Key methods:

- `isSupported(field)` answers **whether this temporal type supports the field**.
- `get(field)` returns `int` if the field is valid and its value fits in the `get` API.
- `getLong(field)` returns `long`, required for fields with large values such as `NANO_OF_DAY`.
- `range(field)` returns `ValueRange` — the valid range of the field in the current temporal context.

| `ChronoField` | LocalDate | LocalTime | LocalDateTime |
| --- | --- | --- | --- |
| `YEAR`, `MONTH_OF_YEAR`, `DAY_OF_MONTH` | Supported | No | Supported |
| `DAY_OF_YEAR`, `EPOCH_DAY` | Supported | No | Supported |
| `HOUR_OF_DAY`, `MINUTE_OF_HOUR` | No | Supported | Supported |
| `SECOND_OF_DAY`, `NANO_OF_DAY` | No | Supported | Supported |
| `INSTANT_SECONDS` | No | No | **No** |
| `OFFSET_SECONDS` | No | No | No |

`INSTANT_SECONDS` requires knowing a point on the timeline. `LocalDateTime` only holds local information, so `dt.isSupported(ChronoField.INSTANT_SECONDS)` returns false and requesting the field throws `UnsupportedTemporalTypeException`.

### `get` Does Not Replace `getLong`

`ChronoField.NANO_OF_DAY` ranges up to nearly 86.4 trillion nanoseconds, exceeding `int` range. Thus `LocalTime.get(ChronoField.NANO_OF_DAY)` is not the right method; use `getLong` or `toNanoOfDay`. This error must not be "fixed" by casting `long` to `int`, as casting drops information.

`ChronoField.EPOCH_DAY` counts **ISO days since 1970-01-01**. It is not a timestamp in seconds or milliseconds. A `LocalDate` has no timezone to turn itself into an `Instant`.

## 9. Generic Range vs. Contextual Range

`ChronoField.DAY_OF_MONTH.range()` returns the **generic** range of day-of-month. The shortest month has 28 days and the longest has 31, so it prints as `1 - 28/31`.

Meanwhile:
- `LocalDate.of(2024,2,29).range(ChronoField.DAY_OF_MONTH)` returns `1 - 29`.
- `LocalDate.of(2023,2,28).range(ChronoField.DAY_OF_MONTH)` returns `1 - 28`.
- `LocalDate.of(2024,4,30).range(ChronoField.DAY_OF_MONTH)` returns `1 - 30`.

`ValueRange` provides `isValidValue(long)` and `checkValidValue(long, TemporalField)`, yet **where the range comes from** determines what question is answered.

**Do not use** `ChronoField.DAY_OF_MONTH.range().isValidValue(31)` to conclude Feb 31 is valid. The generic range only says `31` can be a valid day in **some months**, not February.

If the goal is "Is day `d` valid in month `m` of year `y`?", `YearMonth.of(y,m).isValidDay(d)` is the appropriate API and clearer than inspecting `ValueRange` manually.

### Guarding Unsupported Fields

In a utility taking a `TemporalAccessor temporal`:

```java
if (temporal.isSupported(ChronoField.HOUR_OF_DAY)) {
    int hour = temporal.get(ChronoField.HOUR_OF_DAY);
    // Use hour.
} else {
    // No hour field for the current type.
}
```

This is an illustrative snippet assuming `temporal` already exists. Avoid requesting a field meaningless for the type, e.g., `LocalDate` has no `HOUR_OF_DAY`. If you always work with `LocalDateTime`, the dedicated getter `getHour()` is usually simpler and safer.

## 10. Java Program: ChronoField, Ranges, and Exceptions

Create file `TemporalFieldDemo.java`:

```java
import java.time.*;
import java.time.temporal.ChronoField;
import java.time.temporal.UnsupportedTemporalTypeException;

public class TemporalFieldDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, 2, 29);
        LocalTime time =
                LocalTime.of(23, 59, 58, 123_000_000);
        LocalDateTime dt = LocalDateTime.of(date, time);

        System.out.println("date DAY_OF_YEAR = " +
                date.get(ChronoField.DAY_OF_YEAR));
        System.out.println("date MONTH_OF_YEAR = " +
                date.get(ChronoField.MONTH_OF_YEAR));
        System.out.println("time SECOND_OF_DAY = " +
                time.get(ChronoField.SECOND_OF_DAY));
        System.out.println("time NANO_OF_DAY (long) = " +
                time.getLong(ChronoField.NANO_OF_DAY));
        System.out.println("date EPOCH_DAY (long) = " +
                date.getLong(ChronoField.EPOCH_DAY));
        System.out.println("date range DAY_OF_MONTH = " +
                date.range(ChronoField.DAY_OF_MONTH));
        System.out.println("generic range DAY_OF_MONTH = " +
                ChronoField.DAY_OF_MONTH.range());
        System.out.println("date supports HOUR_OF_DAY = " +
                date.isSupported(ChronoField.HOUR_OF_DAY));
        System.out.println("dt supports INSTANT_SECONDS = " +
                dt.isSupported(ChronoField.INSTANT_SECONDS));

        try {
            dt.getLong(ChronoField.INSTANT_SECONDS);
        } catch (UnsupportedTemporalTypeException ex) {
            System.out.println(
                    "instant field = UnsupportedTemporalTypeException");
        }

        try {
            time.get(ChronoField.NANO_OF_DAY);
        } catch (DateTimeException ex) {
            System.out.println("get nano-of-day = DateTimeException");
        }
    }
}
```

```bash
javac -encoding UTF-8 TemporalFieldDemo.java
java TemporalFieldDemo
```

```text
date DAY_OF_YEAR = 60
date MONTH_OF_YEAR = 2
time SECOND_OF_DAY = 86398
time NANO_OF_DAY (long) = 86398123000000
date EPOCH_DAY (long) = 19782
date range DAY_OF_MONTH = 1 - 29
generic range DAY_OF_MONTH = 1 - 28/31
date supports HOUR_OF_DAY = false
dt supports INSTANT_SECONDS = false
instant field = UnsupportedTemporalTypeException
get nano-of-day = DateTimeException
```

The two catch blocks demonstrate two different issues. `INSTANT_SECONDS` does not belong to `LocalDateTime` because it lacks a timezone/offset, whereas `NANO_OF_DAY` can be read on `LocalTime` yet **must use `getLong`**. `UnsupportedTemporalTypeException` is a subtype of `DateTimeException`.

## 11. Checking Leap Years with `Year`, `YearMonth`, and `MonthDay`

To check calendar rules without writing algorithms manually:

```java
Year.isLeap(2024);    // true
Year.isLeap(2023);    // false

YearMonth.of(2024, 2).lengthOfMonth(); // 29
YearMonth.of(2023, 2).lengthOfMonth(); // 28

YearMonth.of(2024, 2).isValidDay(29); // true
YearMonth.of(2023, 2).isValidDay(29); // false

MonthDay.of(2, 29).isValidYear(2024); // true
MonthDay.of(2, 29).isValidYear(2023); // false
```

Illustrative snippet inside a method after `import java.time.*`.

`YearMonth` is the type representing **a month in a specific year**. `isValidDay(day)` answers whether `day` exists in that month/year. However, `YearMonth.of(2024,13)` itself throws `DateTimeException`, because **month 13 does not exist**; handle YearMonth creation errors if user-entered months may be invalid.

`MonthDay` stores **day and month without a year**. `MonthDay.of(2,29)` is valid because Feb 29 occurs in some years; calling `isValidYear(2023)` answers whether it is valid in that specific year.

`LocalDate.isLeapYear()` is used when you already have a `LocalDate`. `Year.isLeap(year)` is used when you only have a year. Never rely on `day>=1 && day<=31` as the sole validation rule; month length and leap-year rules govern which dates actually exist.

## 12. `of(...)` Checks Structure and Throws `DateTimeException`

The factories `LocalDate.of`, `LocalTime.of`, and `LocalDateTime.of` validate values and **do not return `Optional.empty()` or `null`** when calendar/clock rules fail. They throw `DateTimeException`:

| Call | Result |
| --- | --- |
| `LocalDate.of(2024,2,29)` | Creates valid date |
| `LocalDate.of(2023,2,29)` | `DateTimeException` |
| `LocalDate.of(2024,4,31)` | `DateTimeException` |
| `YearMonth.of(2024,13)` | `DateTimeException` |
| `LocalTime.of(23,59,59,999_999_999)` | Creates valid time |
| `LocalTime.of(24,0)` | `DateTimeException` |
| `LocalTime.of(10,60)` | `DateTimeException` |
| `LocalDateTime.of(2024,2,29,10,30)` | Creates valid date-time |
| `LocalDateTime.of(2024,2,29,10,60)` | `DateTimeException` |

If an API receives numeric values from a form, you can use `try/catch DateTimeException` at the **input boundary**, then convert it into a validation message. Avoid `catch (Exception)` which hides logic or infrastructure errors. If you want field-specific error messages, check ranges first and **still invoke the factory** as the final construction step.

For text inputs, `DateTimeParseException` is a more specific subclass of `DateTimeException`.

## 13. Creating an Invalid Date vs. Adjusting an Existing Date

The following two cases behave differently:

```java
LocalDate.of(2023, 2, 29); // Throws DateTimeException.
```

```java
LocalDate jan31 = LocalDate.of(2024, 1, 31);
LocalDate feb = jan31.withMonth(2);
// feb is 2024-02-29

LocalDate leapDay = LocalDate.of(2024, 2, 29);
LocalDate nextYear = leapDay.withYear(2023);
// nextYear is 2023-02-28
```

These are illustrative snippets placed inside a method that has imported `LocalDate`. `LocalDate.of` requires that the **day/month/year combination exists**. In contrast, `withMonth`/`withYear` start from an existing valid date and adjust **day-of-month** to the last day of the new month/year if necessary.

Conversely, `LocalDate.of(2024,2,29).withDayOfMonth(30)` throws `DateTimeException`, because it explicitly requests **the 30th of February**.

**Do not use `withYear` or `withMonth` as user input validators**: the fact that they can auto-adjust to Feb 28 or Feb 29 does not mean the user entered that date. When strictness is required, reject invalid input instead of silently fixing it.

## 14. Java Program: Validating Leap Years and Exceptions

Create file `ValidationDemo.java`:

```java
import java.time.*;

public class ValidationDemo {
    static void attempt(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + " = accepted");
        } catch (DateTimeException ex) {
            System.out.println(label + " = " +
                    ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        System.out.println("2024 leap = " + Year.isLeap(2024));
        System.out.println("2023 leap = " + Year.isLeap(2023));
        System.out.println("Feb 2024 has 29 = " +
                YearMonth.of(2024, 2).isValidDay(29));
        System.out.println("Feb 2023 has 29 = " +
                YearMonth.of(2023, 2).isValidDay(29));
        System.out.println("Feb 29 valid 2024 = " +
                MonthDay.of(2, 29).isValidYear(2024));
        System.out.println("Feb 29 valid 2023 = " +
                MonthDay.of(2, 29).isValidYear(2023));

        attempt("invalid date",
                () -> LocalDate.of(2023, 2, 29));
        attempt("invalid month",
                () -> YearMonth.of(2024, 13));
        attempt("invalid time",
                () -> LocalTime.of(24, 0));
        attempt("invalid hour minute",
                () -> LocalDateTime.of(2024, 2, 29, 10, 60));

        System.out.println("month adjusted = " +
                LocalDate.of(2024, 1, 31).withMonth(2));
        System.out.println("year adjusted = " +
                LocalDate.of(2024, 2, 29).withYear(2023));

        attempt("invalid with day",
                () -> LocalDate.of(2024, 2, 29)
                        .withDayOfMonth(30));
    }
}
```

```bash
javac -encoding UTF-8 ValidationDemo.java
java ValidationDemo
```

```text
2024 leap = true
2023 leap = false
Feb 2024 has 29 = true
Feb 2023 has 29 = false
Feb 29 valid 2024 = true
Feb 29 valid 2023 = false
invalid date = DateTimeException
invalid month = DateTimeException
invalid time = DateTimeException
invalid hour minute = DateTimeException
month adjusted = 2024-02-29
year adjusted = 2023-02-28
invalid with day = DateTimeException
```

`attempt` catches `DateTimeException` narrowly around the date-time operations under test and prints the **class name**, instead of depending on specific exception message text. The output clearly confirms that `of` rejects invalid dates whereas `withMonth`/`withYear` adjust to end-of-month.

## 15. Parsing Text: `ResolverStyle.SMART` vs. `STRICT`

When receiving strings from forms, CSVs, or APIs, besides valid calendar dates you must choose how parsing resolves fields. `DateTimeFormatter` has three resolver styles:

- `ResolverStyle.STRICT`: rejects invalid date combinations.
- `ResolverStyle.SMART`: for certain combinations, can **adjust** the day to the last valid day of the month. This is the default resolver style of `DateTimeFormatter.ofPattern(...)`.
- `ResolverStyle.LENIENT`: allows normalizing out-of-range fields via addition/subtraction rules in many cases; unsuitable as a default when invalid dates must be rejected.

An example **very easy to overlook in code reviews**:

```java
DateTimeFormatter smart =
        DateTimeFormatter.ofPattern("uuuu-MM-dd");

LocalDate.parse("2023-02-29", smart);
// Returns 2023-02-28 because SMART adjusts it.

DateTimeFormatter strict =
        smart.withResolverStyle(ResolverStyle.STRICT);

// LocalDate.parse("2023-02-29", strict);
// Throws DateTimeParseException.
```

This is an illustrative snippet importing `LocalDate` and `java.time.format.*`. Importantly, `LocalDate.parse("2023-02-29")` **is not the same** as the default `ofPattern` formatter above: the single-argument overload uses `DateTimeFormatter.ISO_LOCAL_DATE`, which is configured with strict resolution and rejects invalid dates.

### Choosing the Right Pattern Symbols

| Pattern | Meaning | Pitfall |
| --- | --- | --- |
| `uuuu` | Proleptic year | Suitable for strict ISO parsing |
| `yyyy` | Year-of-era | STRICT may require era info to resolve dates |
| `YYYY` | Week-based-year | **Not calendar year**, can differ around year-end |
| `MM` | Month | Distinct from `mm` which is minute |
| `dd` | Day of month | Distinct from `DD` which is day of year |
| `HH` | Hour 0–23 | Distinct from `hh` which is 1–12 and requires AM/PM |
| `SSS` | Fraction-of-second at width 3 | Typically displays milliseconds |

Use `DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT).withResolverStyle(ResolverStyle.STRICT)` when a form specifies this day/month/year format and must reject nonexistent dates.

**Regex only checks string structure**, not leap years or month lengths. Do not use regex alone to validate a `LocalDate`.

## 16. Java Program: SMART, STRICT, and ISO Parsing

Create file `ParseStrictDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class ParseStrictDemo {
    public static void main(String[] args) {
        DateTimeFormatter smart =
                DateTimeFormatter.ofPattern(
                        "uuuu-MM-dd", Locale.ROOT);
        DateTimeFormatter strict =
                smart.withResolverStyle(ResolverStyle.STRICT);

        System.out.println("ISO leap parse = " +
                LocalDate.parse("2024-02-29"));
        System.out.println("SMART invalid day = " +
                LocalDate.parse("2023-02-29", smart));
        System.out.println("STRICT valid = " +
                LocalDate.parse("2024-02-29", strict));

        try {
            LocalDate.parse("2023-02-29", strict);
        } catch (DateTimeParseException ex) {
            System.out.println(
                    "STRICT invalid = DateTimeParseException");
        }

        try {
            LocalDate.parse("2023-02-29");
        } catch (DateTimeParseException ex) {
            System.out.println("ISO invalid = DateTimeParseException");
        }

        DateTimeFormatter vn =
                DateTimeFormatter.ofPattern(
                        "dd/MM/uuuu", Locale.ROOT)
                        .withResolverStyle(ResolverStyle.STRICT);

        System.out.println("VN valid = " +
                LocalDate.parse("29/02/2024", vn));
        System.out.println("format = " +
                LocalDate.of(2024, 2, 29).format(vn));
    }
}
```

```bash
javac -encoding UTF-8 ParseStrictDemo.java
java ParseStrictDemo
```

```text
ISO leap parse = 2024-02-29
SMART invalid day = 2023-02-28
STRICT valid = 2024-02-29
STRICT invalid = DateTimeParseException
ISO invalid = DateTimeParseException
VN valid = 2024-02-29
format = 29/02/2024
```

**Important takeaway:** for the same string `2023-02-29`, SMART **converts** it to Feb 28, 2023, while STRICT **rejects** it. When building APIs accepting user-entered birth dates or appointment dates, STRICT is normally needed so an invalid date is not silently turned into another date.

`DateTimeFormatter` is immutable and thread-safe, so a formatter can be defined once and reused. `DateTimeParseException` is a subclass of `DateTimeException`; translate this exception into a form validation response at the input boundary rather than masking unrelated errors with a broad `catch (Exception)`.

## 17. "Business Validity" Comes After Obtaining LocalDate

Even a calendar-valid `LocalDate` can be invalid for a specific operation. For example, a policy allowing bookings only **from today up to 30 calendar days after today**, inclusive of both endpoints:

```java
boolean within =
        !requestedDate.isBefore(today)
        && !requestedDate.isAfter(today.plusDays(30));
```

Illustrative snippet assuming `requestedDate` and `today` are valid `LocalDate`s. `isBefore` and `isAfter` compare local dates; there is no need to convert to milliseconds.

### Define Boundaries Before Coding

- Closed interval `[start,end]`: includes both first and last day.
- Half-open interval `[start,end)`: includes start day, **excludes** end day; often useful when filtering timestamps for a day because it avoids constructing `23:59:59.999999999`.
- For dates without times, define intervals by **calendar date**.
- For real points in time, select `Instant` and the appropriate zone/offset before defining boundaries.

`LocalTime.isBefore/isAfter` only compare time of day without knowing the date; `LocalDateTime.isBefore/isAfter` compare local date + time and cannot determine the relative order of two instants in different time zones.

### Use `Clock` Instead of Depending on Server Timezone

`LocalDate.now()` depends on the machine's default clock and zone. A backend may run in UTC while users operate in `Asia/Ho_Chi_Minh`, leading to different "today" dates around midnight. Inject a domain-configured `Clock` into validators:

```java
LocalDate today = LocalDate.now(clock);
```

In tests, `Clock.fixed(instant, zone)` makes results repeatable. `Clock` has existed since Java 8 and remains the standard API. Do not hard-code the server's default time zone to decide deadlines for all users.

## 18. Java Program: Checking Dates Against a Fixed Clock

Create file `BusinessRuleDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public class BusinessRuleDemo {
    static boolean bookable(LocalDate date, Clock clock) {
        LocalDate today = LocalDate.now(clock);
        return !date.isBefore(today)
                && !date.isAfter(today.plusDays(30));
    }

    public static void main(String[] args) {
        Clock fixed = Clock.fixed(
                Instant.parse("2024-06-15T03:00:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        System.out.println("today = " + LocalDate.now(fixed));
        System.out.println("yesterday valid = " +
                bookable(LocalDate.of(2024, 6, 14), fixed));
        System.out.println("today valid = " +
                bookable(LocalDate.of(2024, 6, 15), fixed));
        System.out.println("30 days valid = " +
                bookable(LocalDate.of(2024, 7, 15), fixed));
        System.out.println("31 days valid = " +
                bookable(LocalDate.of(2024, 7, 16), fixed));
    }
}
```

```bash
javac -encoding UTF-8 BusinessRuleDemo.java
java BusinessRuleDemo
```

```text
today = 2024-06-15
yesterday valid = false
today valid = true
30 days valid = true
31 days valid = false
```

Here "today" according to `Clock` is June 15, 2024 in Vietnam; the boundary valid business dates are June 15 and July 15. The other dates still **exist on the calendar**, yet fail this example's business policy.

In real applications, confirm whether "30 calendar days" or "720 real hours" is meant, and whether non-working days are allowed. That is not the job of `LocalDate.of`.

## 19. LocalDateTime Validation Does Not Include Validity in a ZoneId

`LocalDateTime.of(2024,3,10,2,30)` is **structurally valid**: day, month, year, and time are all in range. Yet in `America/New_York`, 02:30 on March 10, 2024 falls in a **DST gap**, so that local time corresponds to no real instant in that region.

Conversely, 01:30 on November 3, 2024 in that region falls in a **DST overlap**, corresponding to **two offsets** and two different instants.

If an appointment must belong to a region, validate after creating `LocalDateTime`:

```java
ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local =
        LocalDateTime.of(2024, 3, 10, 2, 30);

int count = zone.getRules().getValidOffsets(local).size();
// 0 = gap; 1 = normal; 2 = overlap.
```

Illustrative snippet inside a method with `import java.time.*`. Never equate "valid LocalDateTime" with "valid booking time in every time zone". `atZone(zone)` has default resolution rules for gaps and overlaps; if business rules require **rejecting** nonexistent times or letting the user pick an offset when clocks fall back, implement explicit rules.

Converting a local date-time to an exact timestamp also requires a zone/offset; you cannot call `getLong(ChronoField.INSTANT_SECONDS)` directly on a `LocalDateTime`.

## 20. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Allowing all days 1–31 | Accepts Apr 31, Jun 31, Feb 29 in non-leap years | `YearMonth.isValidDay` or `LocalDate.of` |
| Checking leap year with `year % 4 == 0` alone | Wrong on certain century years | `Year.isLeap(year)` |
| Using `MonthDay.of(2,29)` to conclude Feb 29 is valid in all years | Missing year | `MonthDay.isValidYear(year)` |
| Calling `getHour()` on `LocalDate` | Hour field does not exist | `LocalTime`/`LocalDateTime` |
| Calling `time.get(NANO_OF_DAY)` | Field needs `long`, does not fit in `int` | `getLong` or `toNanoOfDay` |
| Using `ChronoField.DAY_OF_MONTH.range()` to prove Feb 31 exists | Generic range, not tied to year/month | `YearMonth.of(y,m).isValidDay(d)` |
| Assuming `LocalDate.of` returns null for invalid dates | Factory throws an exception | Catch `DateTimeException` narrowly |
| Using `withYear` to validate entered date | Can silently adjust Feb 29 to Feb 28 | `of` factory or STRICT parsing |
| Using default SMART `ofPattern` formatter for form checks | Can accept and adjust invalid dates | `withResolverStyle(STRICT)` |
| Using `yyyy` instead of `uuuu` in STRICT without handling era | Year-of-era differs from proleptic year | `uuuu` for ISO needs |
| Using `YYYY-MM-dd` for calendar years | Week-based-year differs from calendar year | `uuuu-MM-dd` |
| Confusing `MM` with `mm` | Month vs. minute | Correct pattern |
| Calling `getLong(INSTANT_SECONDS)` on `LocalDateTime` | No zone/offset | Combine with `ZoneId` per policy |
| Using `LocalDate.now()` in fixed-expectation tests | Results vary over time | Inject `Clock.fixed` |
| Not separating calendar-valid from business-valid | Accepts disallowed dates | Separate the two validation layers |
| Representing "end of day" as `23:59:59` | Misses nanoseconds of the last second | Use proper half-open intervals |
| Using local times across DST without validating zone | Gap/overlap causes nonexistent or ambiguous times | `ZoneRules.getValidOffsets` |
| Ignoring the return value of `plusDays` | Original date does not change | Assign the new object |

**For local date/time, most bugs stem from mixing up data types, missing contextual information, or using adjustment APIs in place of validation APIs.**

## 21. Practical Input-Handling Pattern

For a form accepting an appointment date in `dd/MM/uuuu` format:

1. Publish the **format** explicitly and state whether leading/trailing whitespace is allowed.
2. Parse using `DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT).withResolverStyle(ResolverStyle.STRICT)`.
3. When the string is invalid, catch `DateTimeParseException` at the input boundary and return a meaningful error. Do not catch generic `Exception` for everything.
4. Once you have a `LocalDate`, verify **business rules** such as falling within 30 days from today using a `Clock` in the appropriate region.
5. If the form also includes time and location, build a `LocalDateTime` and apply `ZoneId`/DST policies before converting to `Instant` for event storage.
6. Write tests covering leap days, end-of-month dates, allowed-range boundaries, invalid strings, and different zones.

Helper example (**illustrative snippet inside a class**):

```java
private static final DateTimeFormatter INPUT =
        DateTimeFormatter.ofPattern(
                "dd/MM/uuuu", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

static LocalDate parseRequiredDate(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Date is required");
    }
    try {
        return LocalDate.parse(text, INPUT);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException(
                "Expected a real dd/MM/uuuu date", ex);
    }
}
```

Assumes importing `java.time.LocalDate`, `java.time.format.*`, and `java.util.Locale`. `String.isBlank` was added in **Java 11**; on Java 8 use `text == null || text.trim().isEmpty()` if compatible with your whitespace policy. Do not convert every error into `null` or a default date like `1970-01-01` unless the API contract intentionally specifies it.

## 22. Testing Checklist

**Dates and calendar:**
- Leap year `2024-02-29` is valid; `2023-02-29` is rejected.
- April has day 30 but not day 31.
- `getDayOfYear()` on Feb 29 of a leap year is 60.
- `getMonth()` returns an enum; `getMonthValue()` returns an integer.
- `withMonth`/`withYear` can adjust end-of-month dates; `of` does not accept nonexistent dates.
- `MonthDay.of(2,29).isValidYear(2023)` is false.

**Times and fields:**
- `00:00:00.000000000` and `23:59:59.999999999` are within range.
- `24:00`, minute 60, second 60, and nano 1_000_000_000 are rejected by factories.
- `getNano` differs from `toNanoOfDay`.
- `LocalDate.isSupported(HOUR_OF_DAY)` is false.
- `LocalDateTime.isSupported(INSTANT_SECONDS)` is false.
- `getLong(NANO_OF_DAY)` works; `get(NANO_OF_DAY)` is inappropriate.

**Parsing and business rules:**
- `ResolverStyle.STRICT` rejects invalid dates; default SMART `ofPattern` formatters may adjust them.
- Use `uuuu` instead of `yyyy`/`YYYY` when ISO calendar year semantics are desired.
- Locale, format, and null/blank input match the contract.
- `Clock.fixed` keeps "today" deterministic.
- Verify inclusive/exclusive boundaries explicitly.
- For zoned schedules, test DST gaps and overlaps.

Test cases should use fixed values independent of system clock or timezone. If an application uses JUnit, the example programs can be converted into corresponding assertions without changing API semantics.

## 23. Self-Practice Questions

**Question 1.** What does `LocalDate.of(2024,2,29).getDayOfYear()` return?  
**Answer:** `60`. 2024 is a leap year.

**Question 2.** How do `getMonth()` and `getMonthValue()` differ?  
**Answer:** One returns the `Month` enum; the other returns the month number 1–12.

**Question 3.** Can you read `HOUR_OF_DAY` from a `LocalDate`?  
**Answer:** No. `LocalDate` has no time field. Use `LocalTime`/`LocalDateTime` when needed.

**Question 4.** Is `LocalTime.of(24,0)` valid?  
**Answer:** No. It throws `DateTimeException`.

**Question 5.** Is `LocalTime.get(ChronoField.NANO_OF_DAY)` the right API?  
**Answer:** No. Use `getLong` or `toNanoOfDay` because the value can exceed `int` range.

**Question 6.** Does `ChronoField.DAY_OF_MONTH.range().isValidValue(31)` prove Feb 31 exists?  
**Answer:** No. That is a generic range; use `YearMonth.of(year,month).isValidDay(day)`.

**Question 7.** What is `YearMonth.of(2023,2).isValidDay(29)`?  
**Answer:** `false`, whereas February 2024 returns `true` for 29.

**Question 8.** Why can `MonthDay.of(2,29)` be created while `isValidYear(2023)` is false?  
**Answer:** `MonthDay` is not bound to a year; Feb 29 exists in leap years, not in 2023.

**Question 9.** Are `LocalDate.of(2023,2,29)` and `LocalDate.of(2024,2,29).withYear(2023)` the same?  
**Answer:** No. The factory throws an error, whereas `withYear` adjusts to `2023-02-28`.

**Question 10.** Does `DateTimeFormatter.ofPattern("uuuu-MM-dd")` always reject 2023-02-29 by default?  
**Answer:** No. `SMART` can adjust it to Feb 28, 2023. Use `STRICT` if invalid dates must be rejected.

**Question 11.** Does `LocalDateTime` have `INSTANT_SECONDS`?  
**Answer:** No. Without a zone/offset, it does not determine a unique instant.

**Question 12.** Why is `LocalDate.now()` unsuitable for tests with fixed expectations?  
**Answer:** It depends on the system clock and zone. Inject `Clock.fixed` for reproducible tests.

**Question 13.** Can a calendar-valid appointment date fail to exist in a time zone?  
**Answer:** A `LocalDateTime` whose time falls in a DST gap may not occur in that region. Select a `ZoneId` and check valid offsets.

**Question 14.** Why should "due by end of day" be modeled with a half-open boundary?  
**Answer:** It avoids missing nanoseconds when hard-coding `23:59:59`; use the next day as an exclusive end bound when domain rules allow.

## 24. Key Takeaways

- **Local date and time** carry no built-in time zone: `LocalDate` is date-only, `LocalTime` is time-only, and `LocalDateTime` combines both.
- Dedicated getters such as `getYear`, `getMonthValue`, `getDayOfMonth`, `getHour`, `getMinute`, `getSecond`, and `getNano` should be preferred when the type is known.
- For generic handling, use `ChronoField`, `isSupported`, `range`, and `getLong` for wide-range fields. Do not request `INSTANT_SECONDS` on `LocalDateTime`.
- **Being in range 1–31 is not enough for a date to be valid**. Use `Year.isLeap`, `YearMonth.isValidDay`, `MonthDay.isValidYear`, and the `of` factory.
- **`LocalDate.of` rejects invalid dates; `withYear`/`withMonth` may auto-adjust to end-of-month**. Never use adjustment methods as form validators.
- **SMART vs. STRICT parsing**: configure `ResolverStyle.STRICT` when nonexistent dates must be rejected. Use `uuuu` instead of `YYYY` for ISO calendar years.
- **Calendar validity** is one step; **business validity** is another. Use an explicit `Clock` and `ZoneId` when computing "today" or converting `LocalDateTime` to an instant.
- Prefer the `java.time` API maintained since Java 8; there is no need to fall back to legacy date/time types just to read fields or check leap years.

### Official Java API Documentation (Still Valid)

- [`LocalDate`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html): date getters, `isLeapYear`, `lengthOfMonth`, `range`, `withYear`.
- [`LocalTime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalTime.html): time getters, `toSecondOfDay`, `toNanoOfDay`, and valid ranges.
- [`LocalDateTime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html): reading date-time fields and timezone-free limitations.
- [`Year`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Year.html), [`YearMonth`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/YearMonth.html), [`MonthDay`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/MonthDay.html): leap years and valid dates.
- [`ChronoField`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoField.html), [`TemporalAccessor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAccessor.html), [`ValueRange`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ValueRange.html): fields, ranges, `isSupported`, `get`, and `getLong`.
- [`DateTimeFormatter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html) and [`ResolverStyle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/ResolverStyle.html): STRICT/SMART parsing, patterns, and formatting.
- [`Clock`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html): environment-independent date/time testing.
