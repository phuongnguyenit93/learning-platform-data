# DateTimeException and Invalid Data in `java.time`

## 1. Objectives

When working with dates and times in a Java application, a string that looks like a date does not necessarily represent a **valid date**. Users can enter `2023-02-29`, `2024-13-01`, `24:15`, or a local date-time falling right inside a daylight saving time transition in a particular time zone. Java provides tools to validate these cases and report errors through the **`DateTimeException`** family.

`java.time.DateTimeException` extends `RuntimeException`. It is used when **creating**, **querying**, or **manipulating** date-time objects encounters invalid values or unsupported operations. `DateTimeParseException`, `ZoneRulesException`, and `UnsupportedTemporalTypeException` are key subclasses.

This lesson focuses on:

- Which date/time inputs cause `DateTimeException` or `DateTimeParseException`.
- Differences between **syntactically malformed strings**, **nonexistent dates**, and **missing data**.
- The role of `DateTimeFormatter` together with `ResolverStyle.STRICT`, `SMART`, and `LENIENT`.
- Pitfalls involving `uuuu`, `yyyy`, default patterns, and "auto-correcting" invalid dates.
- DST *gap/overlap* cases where a local date-time is arithmetically valid yet fails to identify a single point in time.
- Operations that intentionally adjust dates such as `plusMonths`, distinguished from exceptions.
- Designing validation that returns stable error codes, boundary testing, and catching errors at the right scope.

This knowledge from Java 8 **still applies in modern Java, not legacy techniques**. The complete programs below run on **JDK 17+**; places using post-Java 8 features will be noted.

## 2. Classification of DateTimeException and Related Errors

Abbreviated inheritance diagram:

```text
RuntimeException
    |
    +-- java.time.DateTimeException
          |
          +-- java.time.format.DateTimeParseException
          +-- java.time.temporal.UnsupportedTemporalTypeException
          +-- java.time.zone.ZoneRulesException
```

| Type | Meaning | Example |
| --- | --- | --- |
| `DateTimeException` | Invalid date-time value or operation | `LocalDate.of(2023, 2, 29)` |
| `DateTimeParseException` | Failure while reading/resolving a string into a temporal type | `LocalDate.parse("2023-02-29")` |
| `UnsupportedTemporalTypeException` | Querying a field/unit unsupported by the temporal type | Querying `HOUR_OF_DAY` from `LocalDate` |
| `ZoneRulesException` | Missing or unresolvable time zone rules | `ZoneId.of("Mars/Phobos")` on standard TZDB |
| `NullPointerException` | Passing `null` to a required non-null parameter | `LocalDate.parse(null)` |
| `IllegalArgumentException` | Invalid API configuration argument | `DateTimeFormatter.ofPattern("QQQQQQ")` |
| `ArithmeticException` | Arithmetic overflow in certain date-time addition/subtraction calls | Depends on overload and very large increment values |

**Two points to distinguish:**

1. `DateTimeException` is an **unchecked exception**; methods are not required to declare `throws`.
2. **Not every error during date-time operations is a `DateTimeException`**. `null`, malformed patterns, or arithmetic overflow can throw other exception types. Do not catch `DateTimeException` and assume every failure is bad user input.

If a single `try` block handles both parse errors and other date-time errors, catch order must run from **subclass to superclass**. `DateTimeParseException` extends `DateTimeException`, so it must come first.

## 3. Invalid Data When Creating Date-Times

### 3.1. LocalDate.of Validates the Day-Month-Year Combination

`LocalDate.of(year, month, dayOfMonth)` checks not only each field individually, but also whether the combination exists in the ISO calendar:

```java
// Illustrative code; requires import java.time.LocalDate.
LocalDate leap = LocalDate.of(2024, 2, 29); // Valid.
LocalDate invalid = LocalDate.of(2023, 2, 29); // DateTimeException.
```

Common invalid examples:

| Input | Outcome |
| --- | --- |
| `LocalDate.of(2024, 2, 29)` | Valid: leap year |
| `LocalDate.of(2023, 2, 29)` | Error: Feb 2023 has 28 days |
| `LocalDate.of(2024, 4, 31)` | Error: April has only 30 days |
| `LocalDate.of(2024, 13, 1)` | Error: month 13 does not exist |
| `LocalDate.of(2024, 1, 0)` | Error: day of month must start at 1 |

**Leap-year note:** Divisibility by 4 is not the complete rule in the Gregorian calendar. Years divisible by 100 are not leap years unless divisible by 400. Use `LocalDate` and `Year.isLeap(year)` instead of writing incomplete custom conditions.

### 3.2. LocalTime, ZoneOffset, and Field Bounds

`LocalTime.of(hour, minute)` accepts hours from `0` to `23` and minutes from `0` to `59`. Thus `LocalTime.of(24, 15)` throws `DateTimeException`.

`ZoneOffset` has a maximum valid range of ±18 hours. `ZoneOffset.ofHours(19)` throws `DateTimeException`. Do not accept out-of-range offsets and try to "clamp" them to the nearest valid offset.

### Example 1 — DateConstructDemo.java

Create the file **DateConstructDemo.java**:

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneOffset;

public class DateConstructDemo {
    static void test(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=OK");
        } catch (DateTimeException ex) {
            System.out.println(name + "=" +
                ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        System.out.println("validLeap=" +
            LocalDate.of(2024, 2, 29));

        test("notLeap",
            () -> LocalDate.of(2023, 2, 29));

        test("month13",
            () -> LocalDate.of(2024, 13, 1));

        test("hour24",
            () -> LocalTime.of(24, 15));

        test("offset19",
            () -> ZoneOffset.ofHours(19));
    }
}
```

```bash
javac DateConstructDemo.java
java DateConstructDemo
```

Stdout:

```text
validLeap=2024-02-29
notLeap=DateTimeException
month13=DateTimeException
hour24=DateTimeException
offset19=DateTimeException
```

The `test` helper is solely a tool for **illustrating and testing** API behaviors. Production code should not catch every `DateTimeException` and ignore the cause. For each input field, provide clear feedback to the user.

## 4. DateTimeParseException: Errors When Converting Strings to Date-Times

`DateTimeParseException` in `java.time.format` is thrown when parsing cannot complete. Two common cases:

- **Syntax error**: `"2024/02/29"` does not match ISO format `uuuu-MM-dd`.
- **Semantic date error**: `"2023-02-29"` looks syntactically well-formed, yet the date does not exist.

`LocalDate.parse(text)` uses `DateTimeFormatter.ISO_LOCAL_DATE`, a formatter with **`STRICT`** resolution rules.

```java
// Standalone semantic illustration; invalid lines throw exceptions.
LocalDate.parse("2024-02-29"); // 2024-02-29.
LocalDate.parse("2023-02-29"); // DateTimeParseException.
LocalDate.parse("2024/02/29"); // DateTimeParseException.
```

### 4.1. Distinguishing Parsing from Numeric Date Construction

| Input | Method | Error type on failure |
| --- | --- | --- |
| `2023, 2, 29` | `LocalDate.of` | `DateTimeException` |
| `"2023-02-29"` | `LocalDate.parse` | `DateTimeParseException` |
| `"2024/02/29"` | `LocalDate.parse` | `DateTimeParseException` |
| `null` | `LocalDate.parse(null)` | `NullPointerException` |
| `2023, 366` | `LocalDate.ofYearDay` | `DateTimeException` |

**Do not assume from the name `parse` that it turns `null` into an empty date.** For `null`, callers must validate inputs beforehand according to contract.

### 4.2. getParsedString and getErrorIndex

`DateTimeParseException` exposes additional details:

```java
// Illustrative signatures.
String getParsedString();
int getErrorIndex();
```

- `getParsedString()` returns the string that was being parsed.
- `getErrorIndex()` gives the `0`-based index where the parser detected the error.

For example, the first `/` in `"2024/02/29"` is at index `4`. However, when an error arises during **date semantic resolution** (such as a non-leap year), the error index does not necessarily point directly to the "day" field. It is where the parser reported failure, not a complete business root-cause classifier.

Keep **privacy** in mind: `getParsedString()` contains the raw input, which may be a birth date or personal data. Only log data allowed under security policy. Do not treat `ex.getMessage()` as a fixed API contract string; messages are for diagnostics and can change across JDKs.

## 5. ResolverStyle: STRICT, SMART, and LENIENT

Parsing with `DateTimeFormatter` has two main phases:

1. **Reading text** per pattern/formatter into field–value pairs.
2. **Resolving** those fields into meaningful calendar dates/times, potentially validating or adjusting them.

`ResolverStyle` controls the **second** phase.

| Mode | Meaning | `2023-02-29` with pattern `uuuu-MM-dd` |
| --- | --- | --- |
| `STRICT` | Requires the exact date to exist | Rejected |
| `SMART` | Can adjust using smart rules | `2023-02-28` |
| `LENIENT` | Allows excess days to overflow into the next month | `2023-03-01` |

An easily overlooked detail:

- `DateTimeFormatter.ofPattern("uuuu-MM-dd")` defaults to **`ResolverStyle.SMART`**.
- `DateTimeFormatter.ISO_LOCAL_DATE` uses **`ResolverStyle.STRICT`**.
- `LocalDate.parse(text)` uses the strict ISO formatter by default.

If user-entered dates **must exist exactly as entered**, do not accidentally use default `ofPattern(...)` and silently accept adjusted dates.

### 5.1. uuuu and yyyy Are Not Always Equivalent

Patterns in `DateTimeFormatter` have distinct letters:

- `u`: proleptic year.
- `y`: year-of-era.
- `Y`: week-based-year.
- `M`: month; `m`: minute.
- `d`: day of month; `D`: day of year.

When strict-parsing an ISO date without an era, `"uuuu-MM-dd"` is the clear choice. With `"yyyy-MM-dd"` and `ResolverStyle.STRICT`, the year may be parsed only as `YEAR_OF_ERA`; without an era to resolve it, a seemingly valid date string like `"2024-02-29"` can still be rejected. This behavior has been verified on the JDK.

**Do not choose patterns out of habit from other formatting APIs**, since `DateTimeFormatter` assigns specific semantics to each letter.

### Example 2 — ResolverStylesDemo.java

Create the file **ResolverStylesDemo.java**:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;

public class ResolverStylesDemo {
    private static final DateTimeFormatter BASE =
        DateTimeFormatter.ofPattern("uuuu-MM-dd");

    static void strictParse(String raw) {
        try {
            System.out.println("strict=" +
                LocalDate.parse(
                    raw,
                    BASE.withResolverStyle(ResolverStyle.STRICT)
                ));
        } catch (DateTimeParseException e) {
            System.out.println("strict=REJECTED");
        }
    }

    public static void main(String[] args) {
        System.out.println("patternDefault=" +
            BASE.getResolverStyle());

        System.out.println("isoStyle=" +
            DateTimeFormatter.ISO_LOCAL_DATE.getResolverStyle());

        strictParse("2023-02-29");

        System.out.println("smart=" +
            LocalDate.parse(
                "2023-02-29",
                BASE.withResolverStyle(ResolverStyle.SMART)
            ));

        System.out.println("lenient=" +
            LocalDate.parse(
                "2023-02-29",
                BASE.withResolverStyle(ResolverStyle.LENIENT)
            ));

        System.out.println("valid=" +
            LocalDate.parse(
                "2024-02-29",
                BASE.withResolverStyle(ResolverStyle.STRICT)
            ));

        try {
            LocalDate.parse(
                "2024/02/29",
                DateTimeFormatter.ISO_LOCAL_DATE
            );
        } catch (DateTimeParseException ex) {
            System.out.println("syntax=REJECTED");
            System.out.println("index=" + ex.getErrorIndex());
        }
    }
}
```

```bash
javac ResolverStylesDemo.java
java ResolverStylesDemo
```

Stdout:

```text
patternDefault=SMART
isoStyle=STRICT
strict=REJECTED
smart=2023-02-28
lenient=2023-03-01
valid=2024-02-29
syntax=REJECTED
index=4
```

**Interpretation:** given the same invalid input `2023-02-29`, `STRICT` rejects it, `SMART` adjusts it to the end of the month, and `LENIENT` carries over into the next month. Not throwing an error does not automatically mean matching business requirements. Birth dates, legal dates, and payment deadlines usually require **no unintended auto-correction** of user input.

`DateTimeFormatterBuilder.parseStrict()` is a separate option governing **character parsing rules**; it does not replace `withResolverStyle(ResolverStyle.STRICT)` in the calendar resolution step. Distinguish these two levels when building custom formatters.

## 6. Designing User Input Validation

Input data should be categorized into meaningful outcomes:

1. **MISSING:** not entered, `null`, or blank string per contract.
2. **INVALID_DATE:** string fails to parse in the specified format or does not exist in the calendar.
3. **VALID:** date can be constructed into a `LocalDate`.
4. **BUSINESS_INVALID:** valid calendar date that violates application rules, e.g., end date before start date.

Applications can separate `INVALID_FORMAT` and `INVALID_CALENDAR_DATE` if distinct user messages are needed. However, avoid trying to deduce the exact field from `DateTimeParseException.getErrorIndex()` in all cases.

### 6.1. Why Not Return LocalDate.now() on Parse Failure?

Bad pattern:

```java
// DO NOT DO THIS: invalid input turns into today's date.
try {
    return LocalDate.parse(raw);
} catch (DateTimeParseException ex) {
    return LocalDate.now();
}
```

This is just an illustrative snippet inside a method with variable `raw`. It loses original input, fabricates a valid date, and can alter the meaning of invoices, bookings, due dates, or schedules.

Instead, return a result type with a **stable error code**, or throw a clearly explained domain exception.

### Example 3 — InputParsingDemo.java

Create the file **InputParsingDemo.java**:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Arrays;

public class InputParsingDemo {
    record ParseResult(
        String input,
        LocalDate value,
        String error
    ) {
        String label() {
            return error == null ? value.toString() : error;
        }
    }

    static ParseResult parse(String raw) {
        if (raw == null || raw.isBlank()) {
            return new ParseResult(raw, null, "MISSING");
        }

        try {
            return new ParseResult(
                raw,
                LocalDate.parse(
                    raw,
                    DateTimeFormatter.ISO_LOCAL_DATE
                ),
                null
            );
        } catch (DateTimeParseException ex) {
            return new ParseResult(raw, null, "INVALID_DATE");
        }
    }

    public static void main(String[] args) {
        for (String raw : Arrays.asList(
            null,
            "",
            "2024-02-29",
            "2023-02-29",
            "2024/02/29"
        )) {
            ParseResult result = parse(raw);

            System.out.println(
                "input=" + (raw == null ? "<null>" : raw) +
                " -> " + result.label()
            );
        }
    }
}
```

```bash
javac InputParsingDemo.java
java InputParsingDemo
```

Stdout:

```text
input=<null> -> MISSING
input= -> MISSING
input=2024-02-29 -> 2024-02-29
input=2023-02-29 -> INVALID_DATE
input=2024/02/29 -> INVALID_DATE
```

**Version note:** `record` became an official feature in Java 16, and `String.isBlank()` arrived in Java 11. The code above targets JDK 17+. In codebases that must compile on Java 8, replace `record` with an immutable class, and replace `isBlank()` with an appropriate blank check matching requirements (e.g., `trim().isEmpty()`, noting it is not completely identical to `isBlank()` for all Unicode whitespace). `LocalDate.parse` and `DateTimeFormatter.ISO_LOCAL_DATE` work in Java 8.

**Input design:** The example keeps `raw` as-is rather than trimming before parsing. If the business allows leading/trailing whitespace, normalize intentionally before parsing—just document that rule explicitly instead of silently accepting unannounced formats.

**Logging security:** The example prints safe synthetic test data. For real inputs, especially birth dates and personal data, do not log raw strings automatically. Prefer error codes and permitted metadata.

## 7. A Valid LocalDateTime May Still Be Invalid in a Time Zone

`LocalDateTime` stores **local date and time**, without `ZoneId` or UTC offset. The fields `2024-03-31T02:30` are arithmetically valid, yet in `Europe/Paris` that moment falls inside a **DST gap** and does not exist.

### 7.1. Gap and Overlap

A *gap* is a local time interval skipped when the offset springs forward. For example, on 31/03/2024 in Paris, `02:30` does not exist due to the daylight saving shift.

An *overlap* is a local time interval occurring twice when the offset falls back. For example, `2024-10-27T02:30` in Paris can represent **two different `Instant`s**, one with `+02:00` and one with `+01:00`.

A `ZonedDateTime` combines a local date-time with `ZoneId` rules. Some factories/conversions apply automatic gap/overlap resolution policies rather than throwing an exception:

- `local.atZone(zone)` in a gap generally **pushes local time forward** by the gap length.
- In an overlap, without a preferred offset, it generally chooses the **earlier offset** per contract.
- `withLaterOffsetAtOverlap()` selects the later offset in an overlap when available.
- `ZonedDateTime.ofStrict(local, offset, zone)` requires the offset to be valid for that local date-time and zone; otherwise it throws `DateTimeException`.

**Business policy:** For scheduling requiring strict accuracy, never treat `atZone` succeeding without error as proof that the user-entered local time uniquely exists.

### 7.2. Checking ZoneRules.getValidOffsets

`zone.getRules().getValidOffsets(localDateTime)` reports the valid offsets for a local time:

| Offset count | Typical meaning |
| --- | --- |
| `0` | Gap: local time does not exist |
| `1` | Normal point in time |
| `2` | Overlap: ambiguous local time, two offsets |

When strict validation is required, inspect this result and **apply a policy**: reject gaps, choose an offset in overlaps, or prompt the user.

### Example 4 — ZoneTransitionDemo.java

Create the file **ZoneTransitionDemo.java**:

```java
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

public class ZoneTransitionDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        LocalDateTime gap =
            LocalDateTime.of(2024, 3, 31, 2, 30);

        LocalDateTime overlap =
            LocalDateTime.of(2024, 10, 27, 2, 30);

        System.out.println("gapOffsets=" +
            paris.getRules().getValidOffsets(gap).size());

        System.out.println("gapResolved=" +
            gap.atZone(paris));

        try {
            ZonedDateTime.ofStrict(
                gap,
                ZoneOffset.ofHours(1),
                paris
            );
            System.out.println("strictGap=OK");
        } catch (DateTimeException ex) {
            System.out.println("strictGap=REJECTED");
        }

        System.out.println("overlapOffsets=" +
            paris.getRules().getValidOffsets(overlap).size());

        ZonedDateTime early = overlap.atZone(paris);

        System.out.println("overlapEarlier=" + early);
        System.out.println("overlapLater=" +
            early.withLaterOffsetAtOverlap());
    }
}
```

```bash
javac ZoneTransitionDemo.java
java ZoneTransitionDemo
```

Stdout verified against current historical time zone rules for 2024:

```text
gapOffsets=0
gapResolved=2024-03-31T03:30+02:00[Europe/Paris]
strictGap=REJECTED
overlapOffsets=2
overlapEarlier=2024-10-27T02:30+02:00[Europe/Paris]
overlapLater=2024-10-27T02:30+01:00[Europe/Paris]
```

**Four key lessons:**

1. A gap has `0` valid offsets, yet `atZone` can still **adjust to `03:30`** without throwing an exception. That is defined behavior, not evidence that `02:30` existed.
2. `ofStrict` can be used when invalid offsets must be rejected instead of auto-adjusted.
3. An overlap has two offsets so the intended point in time must be disambiguated. Same `LocalDateTime` does not imply same `Instant`.
4. Time zone history depends on the TZDB rules database supplied by the JDK. In testing, use fixed zones and dates, manage timezone data versions properly, and do not assume all zones share Paris's DST rules.

`ZoneId.of("Europe/Paris")` identifies a **region with historical rules**, unlike `ZoneOffset.of("+02:00")`, which is a fixed offset. Do not replace a geographic region with a fixed offset when appointments must follow future DST rules.

## 8. Date-Time Arithmetic Can Adjust Validly Without Throwing Errors

Another mental trap is assuming that if a calculation does not throw `DateTimeException`, the result equals simple arithmetic addition on the original fields.

`LocalDate.plusMonths` and `plusYears` follow a **day-of-month clamping rule** to produce a valid result:

```java
// Illustrative code.
LocalDate jan31 = LocalDate.of(2024, 1, 31);
LocalDate feb = jan31.plusMonths(1);
// feb = 2024-02-29

LocalDate leap = LocalDate.of(2024, 2, 29);
LocalDate nextYear = leap.plusYears(1);
// nextYear = 2025-02-28
```

`LocalDate.of(2024, 2, 31)` throws an exception. There is no contradiction:

- `of` attempts to construct **the exact requested date**, so it rejects nonexistent dates.
- `plusMonths` and `plusYears` define **how to compute** when the day in the target month/year is shorter: pick the last valid day.

**If business rules say "advance one month while preserving the day of month," this adjustment policy may not satisfy the requirement.** Verify against business rules rather than expecting an exception.

### Example 5 — DateManipulationDemo.java

Create the file **DateManipulationDemo.java**:

```java
import java.time.DateTimeException;
import java.time.LocalDate;

public class DateManipulationDemo {
    public static void main(String[] args) {
        LocalDate jan31 = LocalDate.of(2024, 1, 31);

        System.out.println("plusMonth=" +
            jan31.plusMonths(1));

        System.out.println("plusYear=" +
            LocalDate.of(2024, 2, 29).plusYears(1));

        try {
            LocalDate.of(2024, 4, 30)
                .withDayOfMonth(31);
        } catch (DateTimeException ex) {
            System.out.println("invalidDay=REJECTED");
        }

        System.out.println("yearDay=" +
            LocalDate.ofYearDay(2024, 60));

        try {
            LocalDate.ofYearDay(2023, 366);
        } catch (DateTimeException ex) {
            System.out.println("invalidYearDay=REJECTED");
        }
    }
}
```

```bash
javac DateManipulationDemo.java
java DateManipulationDemo
```

Stdout:

```text
plusMonth=2024-02-29
plusYear=2025-02-28
invalidDay=REJECTED
yearDay=2024-02-29
invalidYearDay=REJECTED
```

`withDayOfMonth(31)` on April requests a nonexistent day and is rejected. Day `60` of leap year 2024 is `29/02`; day `366` of 2023 does not exist.

For recurring billing or scheduling, write explicit tests for month-end rules, leap-year cycles, daylight saving transitions, and handling results beyond `LocalDate` bounds.

## 9. Catching Exceptions Properly: DateTimeParseException Before DateTimeException

`DateTimeParseException` is a subclass of `DateTimeException`. If a single `try` has multiple catch clauses, catch the subclass first:

```java
// Illustrative code inside a method taking String input.
try {
    return LocalDate.parse(input);
} catch (DateTimeParseException ex) {
    // Input string failed to parse.
    throw new IllegalArgumentException("Invalid date", ex);
} catch (DateTimeException ex) {
    // Other date-time problem, depending on operations inside try.
    throw ex;
}
```

Reversing the order to catch `DateTimeException` first makes the subclass catch block **unreachable**, and the code will not compile.

In business code, keep `try` scopes **narrow**; catch expected exceptions and return meaningful errors so configuration mistakes or bugs are not misclassified as user input errors.

### Example 6 — ExceptionHierarchyDemo.java

Create the file **ExceptionHierarchyDemo.java**:

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

public class ExceptionHierarchyDemo {
    static String type(Runnable action) {
        try {
            action.run();
            return "OK";
        } catch (DateTimeParseException e) {
            return "DateTimeParseException";
        } catch (DateTimeException e) {
            return e.getClass().getSimpleName();
        } catch (IllegalArgumentException e) {
            return "IllegalArgumentException";
        } catch (NullPointerException e) {
            return "NullPointerException";
        }
    }

    public static void main(String[] args) {
        System.out.println("parse=" +
            type(() -> LocalDate.parse("oops")));

        System.out.println("construct=" +
            type(() -> LocalDate.of(2023, 2, 29)));

        System.out.println("zone=" +
            type(() -> ZoneId.of("Mars/Phobos")));

        System.out.println("pattern=" +
            type(() ->
                DateTimeFormatter.ofPattern("QQQQQQ")));

        System.out.println("nullInput=" +
            type(() -> LocalDate.parse(null)));
    }
}
```

```bash
javac ExceptionHierarchyDemo.java
java ExceptionHierarchyDemo
```

Stdout:

```text
parse=DateTimeParseException
construct=DateTimeException
zone=ZoneRulesException
pattern=IllegalArgumentException
nullInput=NullPointerException
```

These examples prove that a date-time method can encounter **different categories of errors**. `ZoneRulesException` is a `DateTimeException` for time zone configuration/rules; `IllegalArgumentException` here is a code pattern error; `NullPointerException` reflects a caller passing an argument invalid under the contract.

**Never turn application configuration errors into "invalid date entered"**. Use domain error codes for user input, and internal logs/monitoring for program bugs and time zone data errors. The `type` helper is only for demo purposes.

### 9.1. UnsupportedTemporalTypeException

`LocalDate` holds only a date, with no time of day. Therefore:

```java
// Illustrative snippet; import java.time.* and java.time.temporal.*.
LocalDate date = LocalDate.of(2024, 1, 1);

date.get(ChronoField.HOUR_OF_DAY);
// UnsupportedTemporalTypeException.
```

This is an error of **using the wrong data type or field**, not a string parsing error. If you need hours, use `LocalTime`, `LocalDateTime`, or a temporal type supporting that field.

### 9.2. It Is Not Only DateTimeException

`DateTimeFormatter.ofPattern("QQQQQQ")` throws `IllegalArgumentException` because the pattern is invalid. `LocalDate.parse(null)` throws `NullPointerException`. Certain calculations with huge amounts can throw `ArithmeticException` alongside date-time range errors. Read the Javadoc of the specific method; never treat `catch (DateTimeException)` as a catch-all filter for every time-related mistake.

## 10. Rules for Choosing the Right Date-Time Type Up Front

| Data semantics | Recommended type | Pitfall |
| --- | --- | --- |
| A calendar date | `LocalDate` | Holds no time zone or absolute point in time |
| A time of day | `LocalTime` | Lacks date/zone information |
| Local date and time | `LocalDateTime` | Can fall in a DST gap/overlap when attaching a zone |
| A point on the timeline | `Instant` | Displaying to users requires an appropriate zone |
| Date-time with an offset | `OffsetDateTime` | Offset is not equivalent to a geographic zone across DST |
| Date-time with a time zone region | `ZonedDateTime` | Requires understanding offset rules, gap/overlap, and TZDB |

Do not take a `LocalDateTime`, slap an arbitrary offset on it, and call it a "UTC timestamp". Determine the zone/offset matching the data. Also avoid `ZoneId.systemDefault()` in tests requiring reproducible outputs when a specific zone is part of the logic.

A date valid on the calendar can still be **business-invalid**: a birth date in the future, an end date before a start date, a blocked appointment date, or a payment date before account creation. Check business rules **after** syntactic and calendar parsing/validation.

## 11. Organizing Validation in Proper Layers

A design can separate:

1. **Input boundary:** check null/blank, format, length, and return user-facing error codes.
2. **Calendar validation:** use `LocalDate.parse`/`LocalDate.of`, formatter, and resolver style matching policy.
3. **Timezone validation:** if `ZonedDateTime` is needed, validate the zone, valid offsets, and gap/overlap handling.
4. **Business validation:** check deadlines, start–end date relationships, allowed dates, etc.
5. **Persistence/transport:** decide `Instant`/local date representation and zone metadata per contract.

Exceptions are not required for checking every condition, yet **parsing at the boundary** with `try/catch DateTimeParseException` makes sense when input arrives from untrusted sources.

### 11.1. Stable Error Codes

Instead of returning `ex.getMessage()` verbatim, you can use codes such as:

| Code | Meaning |
| --- | --- |
| `MISSING_DATE` | No input value provided |
| `INVALID_FORMAT` | Does not match the published format |
| `INVALID_DATE` | Date does not exist or parsing could not complete |
| `INVALID_ZONE` | Disallowed zone or no rules found |
| `NONEXISTENT_LOCAL_TIME` | Local time falls inside a DST gap |
| `AMBIGUOUS_LOCAL_TIME` | Local time has multiple offsets in an overlap |
| `BUSINESS_RULE_FAILED` | Calendar-valid, yet fails business constraints |

These are examples of **application-defined** codes, not built-in `java.time` enums. Choose appropriate granularity for the API and avoid exposing unnecessary infrastructure details to users.

### 11.2. Clock for Testing Logic Dependent on "Today"

If validation states "the date must be today or later," inject `Clock` or pass the reference date explicitly instead of calling `LocalDate.now()` in uncontrolled places:

```java
// Illustrative snippet in a context with import java.time.*.
Clock clock = Clock.fixed(
    Instant.parse("2024-01-01T00:00:00Z"),
    ZoneId.of("UTC")
);

LocalDate today = LocalDate.now(clock);
// 2024-01-01
```

Using a fixed `Clock` keeps tests independent of execution time, CI time zone, or system clock changes.

## 12. Key Test Matrix

| Case | Input | Expected with strict ISO format |
| --- | --- | --- |
| Valid date | `2024-03-15` | Accepted |
| Leap year | `2024-02-29` | Accepted |
| Non-leap year | `2023-02-29` | Rejected |
| Month 13 | `2024-13-01` | Rejected |
| April 31 | `2024-04-31` | Rejected |
| Day 0 | `2024-01-00` | Rejected |
| Wrong separator | `2024/02/29` | Rejected when only ISO is accepted |
| Empty string | `""` | MISSING per contract |
| Null | `null` | MISSING before parsing |
| Extra whitespace | `" 2024-02-29 "` | Rejected if trimming is disallowed |
| Hour 24 | `24:15` | Rejected per `LocalTime.of` |
| Offset +19 hours | `+19:00` | Rejected |
| Nonexistent zone | `Mars/Phobos` | Zone/rules error |
| Paris gap | `2024-03-31T02:30` | `0` valid offsets |
| Paris overlap | `2024-10-27T02:30` | `2` valid offsets |
| Next month from Jan 31 | `2024-01-31 + 1 month` | `2024-02-29` |
| Next year from Feb 29 | `2024-02-29 + 1 year` | `2025-02-28` |

**Crucial trap:** Test cases that **throw no exception yet auto-adjust**: `SMART` parsing, `plusMonths`, and `atZone` inside a DST gap. A pipeline completing without exceptions can still yield a result violating business policy.

### 12.1. Round-Trip Verification

With a valid value and proper formatter:

```java
// Illustrative snippet.
LocalDate original = LocalDate.of(2024, 2, 29);
String text = original.format(DateTimeFormatter.ISO_LOCAL_DATE);
LocalDate parsed = LocalDate.parse(
    text,
    DateTimeFormatter.ISO_LOCAL_DATE
);

boolean equal = original.equals(parsed); // true.
```

A round-trip only proves a valid sample can be encoded and decoded. It does not replace tests for invalid inputs, DST, leap days, or business rules.

## 13. Common Mistakes

### Mistake 1 — Validating dates with regex only

Regex can verify string shape, not days per month or leap years.

**Fix:** use `LocalDate.parse` with the right formatter and resolver style.

### Mistake 2 — Thinking ofPattern defaults to STRICT

Formatters built via `ofPattern` normally default to `SMART` and may silently adjust nonexistent dates.

**Fix:** use `DateTimeFormatter.ISO_LOCAL_DATE` or `withResolverStyle(ResolverStyle.STRICT)` when inputs must match strictly.

### Mistake 3 — Confusing yyyy, uuuu, Y or MM, mm

`yyyy` is year-of-era, `uuuu` is proleptic year, `Y` is week-based-year, `MM` is month, and `mm` is minute.

**Fix:** design and test patterns with boundary values, especially at year start/end.

### Mistake 4 — Assuming parse success means the entered date was preserved

`SMART`/`LENIENT` can alter the input date.

**Fix:** select the resolver style intentionally; if input preservation is required, use `STRICT`.

### Mistake 5 — Treating null as a parse error

`LocalDate.parse(null)` is a null-argument error, not `DateTimeParseException`.

**Fix:** validate null/blank before calling the parser.

### Mistake 6 — Catching DateTimeException and turning every error into INVALID_DATE

This can mask `ZoneRulesException`, `UnsupportedTemporalTypeException`, or infrastructure bugs.

**Fix:** catch specific types at boundaries without hiding bugs or configuration errors.

### Mistake 7 — Using getErrorIndex as a guaranteed pointer to the wrong field

The index reported by the parser does not necessarily pinpoint the full calendar error cause.

**Fix:** use verified diagnostics and domain error codes.

### Mistake 8 — Logging getParsedString indiscriminately

It may contain raw birth dates or personal data.

**Fix:** restrict logging, sanitize data, and use appropriate error codes.

### Mistake 9 — Thinking LocalDateTime has a time zone

It holds no zone/offset; attaching a zone can hit a gap or overlap.

**Fix:** specify a `ZoneId` and a policy for handling ambiguous times.

### Mistake 10 — Assuming atZone always throws on a DST gap

`atZone` typically shifts local time forward across the gap.

**Fix:** check `ZoneRules.getValidOffsets` or use `ZonedDateTime.ofStrict` if you want to reject gaps.

### Mistake 11 — Using a fixed offset as a geographic time zone

`+02:00` does not describe all DST rules of `Europe/Paris`.

**Fix:** use a region `ZoneId` when local schedules span across time.

### Mistake 12 — Assuming invalid date arithmetic always throws an exception

`plusMonths`/`plusYears` can adjust to the last day of the month.

**Fix:** read the method contract and test month-end/leap-day cases.

### Mistake 13 — Automatically falling back to today

Returning `LocalDate.now()` on parse failure turns invalid input into a fake valid date.

**Fix:** return a validation error, prompt for re-entry, or use a fallback only when explicitly stated in business rules.

### Mistake 14 — Mixing up system errors with user errors

Missing time zone rules or invalid patterns can stem from configuration, not user input.

**Fix:** separate error boundaries and monitoring mechanisms.

### Mistake 15 — Depending on system default zone in tests

CI, laptops, and servers can have different time zones.

**Fix:** fix `Clock` and `ZoneId` whenever correctness should not depend on environment.

## 14. Review Questions

**Question 1.** Is `DateTimeException` a checked exception?

**Answer:** No. It is a `RuntimeException`.

**Question 2.** What does `LocalDate.of(2023, 2, 29)` throw?

**Answer:** `DateTimeException`, because 2023 is not a leap year.

**Question 3.** What does `LocalDate.parse("2023-02-29")` throw?

**Answer:** `DateTimeParseException` under the strict ISO formatter.

**Question 4.** Why is `LocalDate.parse(null)` not handled solely by catching `DateTimeParseException`?

**Answer:** It throws `NullPointerException` on null input, which must be checked at the boundary.

**Question 5.** What style does `DateTimeFormatter.ofPattern("uuuu-MM-dd")` use by default?

**Answer:** `SMART`.

**Question 6.** How is `2023-02-29` resolved under `SMART`?

**Answer:** `2023-02-28`.

**Question 7.** Same input under `LENIENT`?

**Answer:** `2023-03-01`.

**Question 8.** When nonexistent dates must be rejected rather than silently adjusted, which style should be chosen?

**Answer:** `STRICT`.

**Question 9.** Why can `yyyy` and `uuuu` produce different results under strict parsing?

**Answer:** `yyyy` is year-of-era and `uuuu` is proleptic year; without an era, year-of-era may fail to resolve.

**Question 10.** Does a valid `LocalDateTime` guarantee the local time exists in a zone?

**Answer:** No. DST gaps/overlaps must be checked when attaching a zone.

**Question 11.** What does `getValidOffsets(local)` returning `0` elements mean?

**Answer:** The local time lies in a gap; there is no valid offset in that zone.

**Question 12.** How many valid offsets does a typical overlap have?

**Answer:** Two; you must decide which offset to pick.

**Question 13.** Why does `LocalDate.of(2024,1,31).plusMonths(1)` not throw an error?

**Answer:** `plusMonths` clamps to the last day of the target month, resulting in `2024-02-29`.

**Question 14.** Should you catch `DateTimeException` and return "invalid date entered" in all cases?

**Answer:** No. Distinguish input parsing, time zone configuration, unsupported fields, and code bugs.

## 15. Current Official Java Documentation

- [Oracle Java SE 25 — DateTimeException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/DateTimeException.html): base exception when creating, querying, or manipulating date-times.
- [Oracle Java SE 25 — DateTimeParseException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeParseException.html): `getParsedString()`, `getErrorIndex()`, extends `DateTimeException`.
- [Oracle Java SE 25 — LocalDate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html): validation and `plusMonths`/`plusYears` rules.
- [Oracle Java SE 25 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html): patterns, parsing/resolution, and ISO formatters.
- [Oracle Java SE 25 — ResolverStyle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/ResolverStyle.html): `STRICT`/`SMART`/`LENIENT`.
- [Oracle Java SE 25 — ZonedDateTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html): gap, overlap, and `ofStrict`.
- [Oracle Java SE 25 — ZoneRules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRules.html): checking valid offsets.

**Conclusion:** `DateTimeException` indicates an invalid date-time operation, whereas `DateTimeParseException` is dedicated to parse failures. Distinguish **format errors**, **calendar date errors**, **missing data**, **time zone errors**, and **business rules**. When accuracy matters, use formatters with `STRICT`, proactively detect DST gaps/overlaps, catch exceptions at the appropriate layer, and remember that many valid APIs **adjust values without throwing errors**.
