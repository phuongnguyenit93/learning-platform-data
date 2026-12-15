# `ResolverStyle.STRICT`, `SMART`, and `LENIENT` in Java Date-Time Formatting

## 1. Learning Objectives

When parsing date-time text in Java, a string having **the right format structure** does not guarantee it represents a **valid date-time**. For example, `2023-02-29` matches the `year-month-day` structure, yet 2023 is not a leap year. `2024-02-30` also matches structurally, yet February 2024 only has 29 days.

Since Java 8, `java.time.format.ResolverStyle` lets you choose **the policy for converting parsed fields into a meaningful date-time**:

- **`ResolverStyle.STRICT`:** enforces exact bounds and field consistency; rejects invalid date-times.
- **`ResolverStyle.SMART`:** applies sensible adjustments per field and calendar system; for ISO dates, days exceeding month-end within 1–31 can be clamped to **the last day of the month**.
- **`ResolverStyle.LENIENT`:** normalizes excess values using calendar arithmetic; month 13 or day 40 can roll into another date instead of being rejected.

**Core rule:** these are three **ways to resolve already-parsed date-time fields**, not three levels of "allowing arbitrary input strings." `LENIENT` does not mean the parser ignores all separators or guesses arbitrary formats. `SMART` is not strict validation: it can **alter the date** the user entered.

This lesson focuses on `DateTimeFormatter`, `DateTimeFormatterBuilder`, `LocalDate`, and `LocalDateTime` in current Java. These APIs remain valid in Java 17+ and newer JDKs; they are Java 8 knowledge and do not rely on legacy date-time libraries.

After this lesson, you will be able to:

1. Distinguish the two parsing phases and **`ResolverStyle`**.
2. Choose policies for forms, bulk imports, and internal formats.
3. Predict exact outcomes for invalid dates, month/day overflow, and `24:00`.
4. Avoid the `yyyy` vs. `uuuu` pitfall under `STRICT`.
5. Understand why built-in ISO formatters can be `STRICT` while pattern formatters default to `SMART`.
6. Distinguish `DateTimeFormatterBuilder.parseLenient()` from `ResolverStyle.LENIENT`.
7. Handle conflicting date field sets and understand `withResolverFields(...)`.
8. Know the scope of resolver styles: **they do not replace time-zone/DST validation**.
9. Write runnable Java examples and deterministic unit tests.

## 2. Parsing has **two phases**

According to Oracle's `DateTimeFormatter` documentation, parsing a date-time string consists of two steps:

**Phase 1 — Lexical parse:**

- Applies the defined format/pattern to recognize `-`, `/`, letters, digits, optional sections, and zone/offset if present.
- Produces a map of field values, e.g., `YEAR=2023`, `MONTH_OF_YEAR=2`, `DAY_OF_MONTH=29`.
- Can fully recognize the string's structure even if the field combination cannot form a real `LocalDate`.

**Phase 2 — Field resolution:**

- Validates and combines the fields into a date, time, or datetime.
- Applies `ResolverStyle.STRICT`, `SMART`, or `LENIENT`.
- When multiple field combinations can represent the same date, checks consistency per resolution rules.

Diagram:

```text
"2023-02-29"
      |
      v
[Pattern: uuuu-MM-dd]      Phase 1: parse digits / '-'
      |
      v
{YEAR=2023, MONTH=2, DAY=29}
      |
      v
[ResolverStyle]            Phase 2: verify/normalize
      |
      +--> STRICT  : error (2023 is not a leap year)
      |
      +--> SMART   : LocalDate 2023-02-28
      |
      +--> LENIENT : LocalDate 2023-03-01
```

With input `2023/02/29`, a formatter with pattern `uuuu-MM-dd` expects `-`: the string fails **right in Phase 1** under normal full-text parsing, regardless of resolver style. Never claim that "`LENIENT` accepts any separator."

`DateTimeFormatter.parseUnresolved(text, ParsePosition)` can inspect data after Phase 1 only, but it is a low-level API and should not replace `LocalDate.parse` in ordinary validation.

## 3. Comparing the three styles at the contract level

| Characteristic | `STRICT` | `SMART` | `LENIENT` |
| --- | --- | --- | --- |
| Does the day exist in the month? | Must be exact | In ISO, days 1–31 past month-end can be **clamped** to month-end | Can **add/subtract excess days** into another month |
| Month outside `1..12` (ISO) | Rejects | Rejects | Can normalize month 0/13/... |
| `2023-02-29` | Rejects | `2023-02-28` | `2023-03-01` |
| `2024-02-30` | Rejects | `2024-02-29` | `2024-03-01` |
| `2024-13-40` | Rejects | Rejects | `2025-02-09` |
| `24:00` under `HH:mm` | Rejects | Special case can convert to `00:00` + 1 day | Normalizes to `00:00` + 1 day |
| `25:61` under `HH:mm` | Rejects | Rejects | Normalizes excess hours/minutes |
| Common purpose | Strict input validation | Flexible UX **when adjustment is acceptable** | Data entry with explicit overflow normalization |

These are **concrete examples for the ISO chronology and the corresponding fields**, not a guarantee that every calendar/field behaves identically. The Javadoc specifies `SMART` as an intelligent **per-field** policy that can act like `STRICT`, `LENIENT`, or a third behavior. Do not describe `SMART` loosely as "mild `LENIENT`."

**Default does not mean safe:** `DateTimeFormatter.ofPattern("uuuu-MM-dd")` defaults to `ResolverStyle.SMART`. If business rules require the user-entered date to exist as written, **set `withResolverStyle(STRICT)` explicitly**.

## 4. Complete example: same string, three different outcomes

Save `ResolverStylesDatesDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.List;

public class ResolverStylesDatesDemo {
    private static String resolve(String text,
                                  ResolverStyle style) {
        DateTimeFormatter formatter = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .withResolverStyle(style);
        try {
            return LocalDate.parse(text, formatter).toString();
        } catch (DateTimeParseException ex) {
            return "INVALID";
        }
    }

    public static void main(String[] args) {
        List<String> inputs = List.of(
                "2023-02-29", "2024-02-30", "2024-13-40");

        for (String input : inputs) {
            System.out.println(input
                    + " | STRICT=" +
                    resolve(input, ResolverStyle.STRICT)
                    + " | SMART=" +
                    resolve(input, ResolverStyle.SMART)
                    + " | LENIENT=" +
                    resolve(input, ResolverStyle.LENIENT));
        }
    }
}
```

Compile and run:

```bash
javac ResolverStylesDatesDemo.java
java ResolverStylesDatesDemo
```

Stdout:

```text
2023-02-29 | STRICT=INVALID | SMART=2023-02-28 | LENIENT=2023-03-01
2024-02-30 | STRICT=INVALID | SMART=2024-02-29 | LENIENT=2024-03-01
2024-13-40 | STRICT=INVALID | SMART=INVALID | LENIENT=2025-02-09
```

The first line illustrates it most clearly:

- **`STRICT`** rejects nonexistent dates.
- **`SMART`** in ISO preserves the intent "February 2023" while clamping the day to Feb 28.
- **`LENIENT`** starts from the beginning of the month and adds the excess: Feb 29, 2023 becomes Mar 01.

The third line shows `LENIENT` can turn a completely invalid month/day into a valid date in a **different year**. When parsing birth dates, due dates, transaction dates, or legal documents, such automatic normalization can create **business-corrupted data** without throwing an exception.

### 4.1. When is an error thrown?

`LocalDate.parse(text, formatter)` throws `DateTimeParseException` if the string is invalid or cannot resolve to a date. The exception carries the error index, the parsed string, and the specific cause. In production systems, error responses should clearly indicate an input problem without depending verbatim on exception messages (message wording can vary across implementations).

For user data, catch **`DateTimeParseException` intentionally**, rather than catching `RuntimeException` and silently substituting a default date. `LENIENT` is not a rescue mechanism for all bad inputs: it can silently produce a different date without informing the user.

## 5. `STRICT`: validating calendar dates, leap years, and real bounds

`ResolverStyle.STRICT` requires day, month, and year to form a valid combination in the chosen calendar system. In the ISO chronology:

- Leap years are divisible by 4, except century years not divisible by 400; 2024 is leap, 2023 is not.
- February has 28 or 29 days; April has 30; January has 31.
- Day 0, day 32, or month 13 are not valid ISO dates and are rejected.
- `2024-02-29` is valid; `2024-02-30` is invalid.

Save `StrictCalendarDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.List;

public class StrictCalendarDemo {
    public static void main(String[] args) {
        DateTimeFormatter strict = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .withResolverStyle(ResolverStyle.STRICT);

        for (String text : List.of(
                "2024-02-29",
                "2023-02-29",
                "2024-02-30",
                "2023-04-31",
                "2024-02-00")) {
            try {
                LocalDate result = LocalDate.parse(text, strict);
                System.out.println(text + " -> " + result);
            } catch (DateTimeParseException ex) {
                System.out.println(text + " -> rejected");
            }
        }
    }
}
```

```bash
javac StrictCalendarDemo.java
java StrictCalendarDemo
```

```text
2024-02-29 -> 2024-02-29
2023-02-29 -> rejected
2024-02-30 -> rejected
2023-04-31 -> rejected
2024-02-00 -> rejected
```

**Preferred usage:** parse inputs where the entered date must be **digit-accurate** (such as dates on certificates, passport expiration dates, daily transaction keys) using `STRICT`, combined with other business rules such as not-in-the-future, age limits, or allowed date ranges. `STRICT` only verifies **calendar validity**; it does not check whether that date is permitted by business rules.

`LocalDate.of(2023, 2, 29)` also throws `DateTimeException` because constructing a date directly via the factory demands validity; `ResolverStyle` only applies when parsing through a formatter and does not change how `LocalDate.of` behaves.

## 6. `SMART`: intentional *month-end* adjustment

`ResolverStyle.SMART` does not simply ignore errors. In the ISO chronology, if day-of-month is `1` to `31` yet exceeds the actual days in that month, the formatter can clamp it to **the last day of the month**.

Examples:

- `2023-02-29` -> `2023-02-28`.
- `2024-02-30` -> `2024-02-29`.
- `2023-04-31` -> `2023-04-30`.
- `2023-04-32` -> error because day 32 is outside the range of day-of-month.
- `2024-13-01` -> error because month 13 is invalid under `SMART`.

Save `SmartCalendarDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.List;

public class SmartCalendarDemo {
    public static void main(String[] args) {
        DateTimeFormatter smart = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .withResolverStyle(ResolverStyle.SMART);

        for (String input : List.of(
                "2023-02-29",
                "2024-02-30",
                "2023-04-31",
                "2023-04-32",
                "2024-13-01")) {
            try {
                System.out.println(input + " -> " +
                        LocalDate.parse(input, smart));
            } catch (DateTimeParseException e) {
                System.out.println(input + " -> rejected");
            }
        }
    }
}
```

```bash
javac SmartCalendarDemo.java
java SmartCalendarDemo
```

```text
2023-02-29 -> 2023-02-28
2024-02-30 -> 2024-02-29
2023-04-31 -> 2023-04-30
2023-04-32 -> rejected
2024-13-01 -> rejected
```

**Business question:** if a user requests payment on `31/04`, is it permissible to silently turn it into `30/04`? Unless business rules explicitly allow it, do **not** default to `SMART`. For recurring schedules like "last day of every month," it is far better to store the *last day of month* intent and use `TemporalAdjusters.lastDayOfMonth()` when computing dates, rather than relying on `SMART` to secretly "fix" a synthetic date.

### 6.1. `SMART` does not fix every field

`SMART` applies per-field logic. For many fields, its behavior matches `STRICT`; for example, month 13 is still rejected in ISO dates. For time, there is a special case where `24:00` is resolved as end of day, which does not mean `25:61` is valid. Study the specific API rather than assuming "`SMART` always clamps any value to max."

## 7. `LENIENT`: normalizing overflow via calendar arithmetic

`ResolverStyle.LENIENT` can interpret an out-of-range field combination as **another valid date**. For ISO year–month–day, it can be understood as starting from the first day of the appropriate month/year and adding the excess months/days.

Examples:

- `2024-02-30` -> 2024-03-01 because February 2024 has 29 days.
- `2023-02-29` -> 2023-03-01 because February 2023 has 28 days.
- `2024-13-40` -> 2025-02-09.
- `2024-00-00` -> 2023-11-30: month 0 and day 0 roll backward.

Save `LenientNormalizationDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.List;

public class LenientNormalizationDemo {
    public static void main(String[] args) {
        DateTimeFormatter lenient = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .withResolverStyle(ResolverStyle.LENIENT);

        for (String text : List.of(
                "2023-02-29",
                "2024-02-30",
                "2024-13-40",
                "2024-00-00")) {
            LocalDate result = LocalDate.parse(text, lenient);
            System.out.println(text + " -> " + result);
        }
    }
}
```

```bash
javac LenientNormalizationDemo.java
java LenientNormalizationDemo
```

```text
2023-02-29 -> 2023-03-01
2024-02-30 -> 2024-03-01
2024-13-40 -> 2025-02-09
2024-00-00 -> 2023-11-30
```

**`LENIENT` does not guess intent.** `2024-13-40` computes to a real date, yet that does not prove the user *wanted* February 9, 2025. Use `LENIENT` only when the data source intentionally uses overflow arithmetic as part of a convention (for instance, intermediate data from adding/subtracting date fields), and explicitly document that results are normalized.

When migrating historical data to a new format, separate **checking original accuracy** from **normalizing under approved rules**. A dangerous import pipeline applies `LENIENT` everywhere and discards raw input; if a strange date shows up later, no trace remains to investigate.

## 8. `24:00` is a special case of `SMART`

For time of day, `24:00` is sometimes used to indicate **end of a day**, meaning `00:00` of **the next day**. `ResolverStyle.SMART` handles `24:00` when the remaining minutes/seconds are 0; `STRICT` rejects `HOUR_OF_DAY=24`. `LENIENT` can also normalize overflowing hours/minutes.

Save `TimeResolverDemo.java`:

```java
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.List;

public class TimeResolverDemo {
    private static String parse(String value,
                                ResolverStyle style) {
        DateTimeFormatter f = DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm")
                .withResolverStyle(style);
        try {
            return LocalDateTime.parse(value, f).toString();
        } catch (DateTimeParseException ex) {
            return "INVALID";
        }
    }

    public static void main(String[] args) {
        for (String value : List.of(
                "2024-03-31 24:00",
                "2024-03-31 25:61")) {
            for (ResolverStyle style : ResolverStyle.values()) {
                System.out.println(style + " " + value
                        + " -> " + parse(value, style));
            }
        }
    }
}
```

```bash
javac TimeResolverDemo.java
java TimeResolverDemo
```

```text
STRICT 2024-03-31 24:00 -> INVALID
SMART 2024-03-31 24:00 -> 2024-04-01T00:00
LENIENT 2024-03-31 24:00 -> 2024-04-01T00:00
STRICT 2024-03-31 25:61 -> INVALID
SMART 2024-03-31 25:61 -> INVALID
LENIENT 2024-03-31 25:61 -> 2024-04-01T02:01
```

Two lessons:

1. When a **date is included**, excess hours are added onto the date. Hence `SMART` with `24:00` actually advances the date, not just changes the hour digits.
2. Do not use `24:00` parsing as justification to accept arbitrary out-of-range times. `25:61` is only normalized by `LENIENT` in this example.

**Do not confuse with DST:** the example above parses a **zoneless `LocalDateTime`**. `2024-03-31` happens to be a DST transition date in Paris, yet `ResolverStyle` knows nothing about Paris; it only resolves date-time fields in the ISO chronology. DST is handled by `ZoneId` and `ZoneRules` once regional context exists (see Section 14).

## 9. `parsedExcessDays()`: overflowing hours without a date

If a formatter only parses time without a date, `SMART` `24:00` or `LENIENT` `49:30` can produce:

- A normalized `LocalTime` within `00:00..23:59...`.
- A `Period` of "excess days" queried via `DateTimeFormatter.parsedExcessDays()`.

When calling `LocalTime.parse(...)` alone, **the excess-day information is not inside `LocalTime`**. In pipelines that must detect "end of next day," query the parsed temporal result instead of keeping only `LocalTime`.

Save `ExcessDaysDemo.java`:

```java
import java.time.LocalTime;
import java.time.Period;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.time.temporal.TemporalAccessor;

public class ExcessDaysDemo {
    private static void show(String value,
                             ResolverStyle style) {
        DateTimeFormatter f = DateTimeFormatter
                .ofPattern("HH:mm")
                .withResolverStyle(style);

        TemporalAccessor parsed = f.parse(value);
        LocalTime time = LocalTime.from(parsed);
        Period excess = parsed.query(
                DateTimeFormatter.parsedExcessDays());

        System.out.println(style + " " + value +
                " -> " + time + " + " + excess);
    }

    public static void main(String[] args) {
        show("24:00", ResolverStyle.SMART);
        show("49:30", ResolverStyle.LENIENT);
    }
}
```

```bash
javac ExcessDaysDemo.java
java ExcessDaysDemo
```

```text
SMART 24:00 -> 00:00 + P1D
LENIENT 49:30 -> 01:30 + P2D
```

Meaning: `24:00` is `00:00` **plus one day**, while `49:30` is `01:30` **plus two days**. When the string already includes a **complete date**, excess days are added into the date part; `parsedExcessDays` normally returns zero once date-time is resolved, because the excess is already reflected in the resulting date.

**Practical problem:** in night-shift schedules, if the system allows entering `24:00` for "end of day," represent it in the domain as **`LocalDateTime`** or **`LocalTime` + day offset**, not merely `LocalTime.MIN`. Storing only `00:00` conflates "start of day" and "end of previous day."

## 10. Important `STRICT` trap: `yyyy` vs. `uuuu`

In `DateTimeFormatter` patterns:

- `u`/`uuuu`: **proleptic year** (`ChronoField.YEAR`); suitable when strictly parsing ISO dates without an era field.
- `y`/`yyyy`: **year-of-era** (`ChronoField.YEAR_OF_ERA`), needing an **`ERA`** value to determine the proleptic year under `STRICT`.
- `G`: **era** symbol, e.g., `AD` or `BC` per locale/chronology.

Many developers try:

```java
DateTimeFormatter wrong = DateTimeFormatter
        .ofPattern("yyyy-MM-dd")
        .withResolverStyle(ResolverStyle.STRICT);
LocalDate.parse("2024-02-29", wrong);
```

*This snippet illustrates the trap and will throw `DateTimeParseException` when resolving to `LocalDate`, even though 2024 is a leap year and the date is valid.*

The reason is not that Feb 29 was rejected as invalid on the calendar. The formatter reads `YEAR_OF_ERA=2024` without an `ERA`; under `STRICT`, it cannot convert that alone into a complete `LocalDate`. `SMART` can assume the appropriate current era in the ISO chronology for ordinary cases, which is why the same pattern "works" under `SMART` and suddenly fails when `STRICT` is enabled.

Save `YearPatternStrictDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.time.temporal.ChronoField;
import java.util.Locale;

public class YearPatternStrictDemo {
    public static void main(String[] args) {
        DateTimeFormatter yearOfEra = DateTimeFormatter
                .ofPattern("yyyy-MM-dd")
                .withResolverStyle(ResolverStyle.STRICT);
        DateTimeFormatter proleptic = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .withResolverStyle(ResolverStyle.STRICT);
        DateTimeFormatter explicitEra = DateTimeFormatter
                .ofPattern("G yyyy-MM-dd", Locale.ENGLISH)
                .withResolverStyle(ResolverStyle.STRICT);

        DateTimeFormatter defaultEra =
                new DateTimeFormatterBuilder()
                .appendPattern("yyyy-MM-dd")
                .parseDefaulting(ChronoField.ERA, 1)
                .toFormatter(Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

        try {
            System.out.println("yyyy = " +
                    LocalDate.parse("2024-02-29", yearOfEra));
        } catch (DateTimeParseException e) {
            System.out.println("yyyy = unresolved era");
        }

        System.out.println("uuuu = " +
                LocalDate.parse("2024-02-29", proleptic));
        System.out.println("G yyyy = " +
                LocalDate.parse("AD 2024-02-29", explicitEra));
        System.out.println("defaultEra = " +
                LocalDate.parse("2024-02-29", defaultEra));
    }
}
```

```bash
javac YearPatternStrictDemo.java
java YearPatternStrictDemo
```

```text
yyyy = unresolved era
uuuu = 2024-02-29
G yyyy = 2024-02-29
defaultEra = 2024-02-29
```

**Preferred choice for common ISO date input:** `uuuu-MM-dd` with `ResolverStyle.STRICT`. When genuinely managing era systems, use `G` and `yyyy` or add a default `ERA` **only if the data contract guarantees that era**. Never "fix" a `yyyy` failure by switching to `SMART` when business logic requires `STRICT`; doing so silently allows date adjustments.

### 10.1. `YYYY` is not `yyyy`

`Y`/`YYYY` is the **week-based year** per week rules, **not the ordinary calendar year**. `YYYY-MM-dd` is an inappropriate field combination for standard ISO calendar dates; week numbering can diverge around year-end/start and depends on locale. When wanting `2024-12-31`, use `uuuu-MM-dd` (or `yyyy-MM-dd` with explicit era handling) instead of `YYYY-MM-dd`.

This error is independent of choosing `STRICT`/`SMART`/`LENIENT`; a resolver style cannot turn a pattern using the wrong field into a valid data contract.

## 11. Formatter defaults: `ISO_LOCAL_DATE` differs from `ofPattern`

A common source of bugs is assuming **all** `DateTimeFormatter` instances default to `SMART` or `STRICT` identically.

- `DateTimeFormatter.ofPattern("uuuu-MM-dd")` defaults to **`SMART`**.
- `DateTimeFormatter.ISO_LOCAL_DATE` is an ISO date formatter with resolver **`STRICT`**.
- `DateTimeFormatter.ISO_DATE` and other predefined ISO formatters have their own contracts; inspect the specific API instead of extrapolating from any single constant.
- `DateTimeFormatterBuilder.toFormatter()` normally creates a formatter with `SMART` resolver style unless changed, though the builder also has separate Phase 1 parsing configuration.
- `formatter.withResolverStyle(ResolverStyle.STRICT)` returns **a new formatter**. The old formatter is unchanged.

Save `FormatterDefaultsDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;

public class FormatterDefaultsDemo {
    public static void main(String[] args) {
        DateTimeFormatter pattern =
                DateTimeFormatter.ofPattern("uuuu-MM-dd");
        DateTimeFormatter strict =
                pattern.withResolverStyle(ResolverStyle.STRICT);
        DateTimeFormatter iso =
                DateTimeFormatter.ISO_LOCAL_DATE;

        System.out.println("patternStyle = " +
                pattern.getResolverStyle());
        System.out.println("strictStyle = " +
                strict.getResolverStyle());
        System.out.println("isoStyle = " +
                iso.getResolverStyle());
        System.out.println("patternResult = " +
                LocalDate.parse("2023-02-29", pattern));

        try {
            LocalDate.parse("2023-02-29", iso);
        } catch (DateTimeParseException ex) {
            System.out.println("iso rejected invalid date");
        }

        System.out.println("unchanged = " +
                (pattern.getResolverStyle() == ResolverStyle.SMART));
    }
}
```

```bash
javac FormatterDefaultsDemo.java
java FormatterDefaultsDemo
```

```text
patternStyle = SMART
strictStyle = STRICT
isoStyle = STRICT
patternResult = 2023-02-28
iso rejected invalid date
unchanged = true
```

**Good practice:** declare a reusable formatter as a constant:

```java
private static final DateTimeFormatter INPUT_DATE =
        DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);
```

*This snippet declares a class field requiring imports for `DateTimeFormatter`, `Locale`, and `ResolverStyle`. `java.time` formatters are immutable and thread-safe, so they can be shared once configured.*

Do not confuse **default parser behavior** with **default zone/chronology/locale**. If month names or era symbols must be parsed, configure `Locale` explicitly; if ISO dates are needed, pick the chronology, pattern, and resolver style matching the contract.

## 12. Builder's `parseLenient()` is **not** `ResolverStyle.LENIENT`

This is an important distinction to get right:

**`DateTimeFormatterBuilder.parseLenient()`** affects **Phase 1**, namely the flexibility of matching text, digit widths, signs, and certain lexical rules. Builder's `parseStrict()` also operates in **Phase 1**, and is the builder's default mode unless changed.

**`formatter.withResolverStyle(ResolverStyle.LENIENT)`** affects **Phase 2**, namely how parsed day/month/hour fields are normalized into a temporal object.

Because they govern two separate phases, you can:

- Use lexical lenient with `STRICT` resolver: accept `2024-2-3` for a pattern expecting `MM-dd` once the builder relaxes digit widths, **yet still reject `2024-02-30`**.
- Use lexical strict with `LENIENT` resolver: still enforce `-` per the pattern, while normalizing `2024-13-40` once numeric fields are parsed.
- Need case-insensitive month names? Check `parseCaseInsensitive()`, `Locale`, and patterns; do not assume `parseLenient` automatically ignores all casing.

Save `ParsePhasesDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.List;
import java.util.Locale;

public class ParsePhasesDemo {
    public static void main(String[] args) {
        DateTimeFormatter lexicalLenientResolverStrict =
                new DateTimeFormatterBuilder()
                        .parseLenient()
                        .appendPattern("uuuu-MM-dd")
                        .toFormatter(Locale.ROOT)
                        .withResolverStyle(ResolverStyle.STRICT);

        for (String input : List.of(
                "2024-2-3",
                "2024-02-30",
                "2024/02/29")) {
            try {
                System.out.println(input + " -> " +
                        LocalDate.parse(
                                input,
                                lexicalLenientResolverStrict));
            } catch (DateTimeParseException e) {
                System.out.println(input + " -> rejected");
            }
        }

        System.out.println("resolver = " +
                lexicalLenientResolverStrict.getResolverStyle());
    }
}
```

```bash
javac ParsePhasesDemo.java
java ParsePhasesDemo
```

```text
2024-2-3 -> 2024-02-03
2024-02-30 -> rejected
2024/02/29 -> rejected
resolver = STRICT
```

All three outcomes are easy to verify:

- The parser can accept one or two digits for month/day when `parseLenient` is enabled.
- The date resolver remains **`STRICT`**, so Feb 30 is rejected.
- `/` does not match the literal `-` in the pattern, so lexical lenient **does not** automatically accept a different separator character.

**Design principle:** when the requirement is "users can enter `2/3` or `02/03`, yet the date must actually exist," the solution is configuring **lexical flexibility** on the format rather than loosening **calendar validation**.

## 13. Multiple date fields simultaneously: consistency checking

Text can contain both `YEAR-MONTH-DAY` and `DAY_OF_YEAR`. In leap year 2024:

- `2024-03-01` is day **61**.
- `2024-02-29` is day **60**.

If a single string contains two **conflicting** descriptions, resolution must know how to handle it. With a default formatter without field filtering, the two resolutions are cross-checked for conflict; even if each field is individually valid under `STRICT`, parsing fails if they disagree.

`DateTimeFormatter.withResolverFields(...)` can select which field set is passed to the resolution phase, e.g., keeping only `YEAR` and `DAY_OF_YEAR`. This is a **data-filtering tool**, not a trick to blindly fix bad inputs.

Save `CrossFieldResolutionDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.time.temporal.ChronoField;
import java.util.Locale;

public class CrossFieldResolutionDemo {
    public static void main(String[] args) {
        DateTimeFormatter allFields = DateTimeFormatter
                .ofPattern("uuuu-MM-dd DDD", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

        System.out.println("consistent = " +
                LocalDate.parse("2024-03-01 061", allFields));

        try {
            LocalDate.parse("2024-03-01 060", allFields);
            System.out.println("unexpected");
        } catch (DateTimeParseException ex) {
            System.out.println("conflict rejected");
        }

        DateTimeFormatter dayOfYearOnly =
                allFields.withResolverFields(
                        ChronoField.YEAR,
                        ChronoField.DAY_OF_YEAR);

        System.out.println("filtered = " +
                LocalDate.parse(
                        "2024-03-01 060", dayOfYearOnly));
    }
}
```

```bash
javac CrossFieldResolutionDemo.java
java CrossFieldResolutionDemo
```

```text
consistent = 2024-03-01
conflict rejected
filtered = 2024-02-29
```

The `filtered` line does not mean an input containing `2024-03-01` was correct. We **deliberately ignored** the month/day fields and used day-of-year (`060`) to build a `LocalDate`. For forms containing redundant data that needs consistency validation, it is better to **keep all fields and catch conflicts**. Only use `withResolverFields` when a protocol defines one field set as the source of truth and other fields must not determine the date.

### 13.1. `parseUnresolved` for error investigation, not standard validation

If debugging a parser, `parseUnresolved` performs Phase 1 only and returns a `TemporalAccessor` holding raw parsed fields. This API requires `ParsePosition` and the caller must manually verify how much text was consumed; it does not produce a validated `LocalDate`.

Avoid mistaking a successful `parseUnresolved` call for proof that a date is actually valid. For normal requests, `LocalDate.parse(text, formatter)`/`LocalDateTime.parse(...)` runs both phases completely.

## 14. Resolver styles have limits: they do not resolve DST gaps/overlaps

`ResolverStyle` controls the resolution of **parsed temporal fields**. It does not automatically turn a calendar-valid `LocalDateTime` into a valid instant in every `ZoneId`.

For example, `2024-03-31T02:30` has a **valid date and time** in the ISO calendar. Yet in `Europe/Paris` under 2024 historical rules, 02:30 local time on March 31 **does not exist** because clocks spring forward from 02:00 to 03:00.

After `STRICT` parsing succeeds, `local.atZone(paris)` **shifts the time forward** to resolve the gap per `ZonedDateTime`'s policy. If business logic wants to reject a nonexistent local time, use **`ZoneRules`** or `ZonedDateTime.ofStrict` during the zone-resolution step.

Save `ResolverVsZoneRulesDemo.java`:

```java
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;

public class ResolverVsZoneRulesDemo {
    public static void main(String[] args) {
        DateTimeFormatter strict = DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm")
                .withResolverStyle(ResolverStyle.STRICT);

        LocalDateTime local = LocalDateTime.parse(
                "2024-03-31 02:30", strict);
        ZoneId paris = ZoneId.of("Europe/Paris");

        System.out.println("parsed = " + local);
        System.out.println("validOffsets = " +
                paris.getRules().getValidOffsets(local));
        System.out.println("atZone = " + local.atZone(paris));

        try {
            ZonedDateTime.ofStrict(
                    local, ZoneOffset.ofHours(1), paris);
            System.out.println("unexpected");
        } catch (DateTimeException ex) {
            System.out.println("zoneStrict rejected gap");
        }
    }
}
```

```bash
javac ResolverVsZoneRulesDemo.java
java ResolverVsZoneRulesDemo
```

```text
parsed = 2024-03-31T02:30
validOffsets = []
atZone = 2024-03-31T03:30+02:00[Europe/Paris]
zoneStrict rejected gap
```

Separate the two policies clearly:

1. **Calendar parse policy:** are date/month/time in range and valid on the calendar? `ResolverStyle`.
2. **Time-zone resolution policy:** does that local time exist in the zone, or does it fall in a gap/overlap? `ZoneRules`, `ZonedDateTime`, and offset selection.

Even `ResolverStyle.STRICT` does not substitute for checking "does 02:30 exist in Paris?" For overlaps, there are **two** valid offsets; the application needs a policy to choose the earlier/later occurrence or prompt the user explicitly. For international scheduling, both validation layers matter.

## 15. What does a formatter parse, and into what object type?

`DateTimeFormatter` does not decide on its own whether you want `LocalDate`, `LocalDateTime`, `LocalTime`, or `OffsetDateTime`. The caller's query type determines field sufficiency:

- `LocalDate.parse(text, formatter)` requires enough fields to determine a date.
- `LocalDateTime.parse(text, formatter)` requires both date and time.
- `LocalTime.parse(text, formatter)` requires time; does not hold excess days.
- `OffsetDateTime.parse(text, formatter)` requires an offset to determine an instant.
- `formatter.parseBest(...)` can try queries in priority order, useful for patterns with optional time parts.

A pattern containing only `HH:mm` cannot construct a `LocalDate` because year/month/day are missing; `ResolverStyle.LENIENT` does not "guess today" to fill missing data. If a protocol has a documented default (for example, a date string has only month/day while the year comes from another field), use `DateTimeFormatterBuilder.parseDefaulting(...)` intentionally or compose from specialized objects, rather than silently picking the system's current date.

### 15.1. Leap seconds and other calendars

Time zones, ISO calendar, leap seconds, and calendar systems are distinct concepts. `ResolverStyle` does not replace UTC synchronization logic or leap-second detection in arbitrary data. `DateTimeFormatter.parsedLeapSecond()` is only useful when a parser/formatter supports leap seconds per contract, not a general answer for all ISO text.

For non-ISO chronologies (`JapaneseChronology`, `HijrahChronology`...), exact resolution behavior can differ from ISO. The `STRICT`/`SMART`/`LENIENT` examples here are shown for the **ISO calendar**; do not infer that all calendar systems share the same leap-year rules, month lengths, or eras. When another calendar is needed, configure its chronology transparently and test separately.

## 16. Choosing `STRICT`, `SMART`, or `LENIENT` by business use case

| Problem | Suggested policy | Reason |
| --- | --- | --- |
| Birth date, document issue date, invoice date | `STRICT` | Must not silently shift to another date |
| Transaction date or payment due date from API | `STRICT` | Preserve input meaning; errors must be reported |
| Imported file that might mistype `2024-02-30` | `STRICT` + report bad row | Avoid creating transactions on a different day |
| Intentional "last day of month" rule | Explicit business logic; `SMART` **only if clamping is approved** | Must record intent; `SMART` is just a technical policy |
| UI accepting month-end and normalizing per explicit rule | `SMART` with verification/notification of change | Allowed without hiding the altered result |
| System computing dates from excess months/days | `LENIENT` per explicit contract | Intentionally permits calendar overflow |
| `24:00` meaning "end of day" | `SMART` + `parsedExcessDays`/`LocalDateTime` | Must preserve excess day |
| String containing conflicting interpretations | `STRICT`, do not filter fields arbitrarily | Must detect inconsistency |
| Input mixing separators and digit widths | Configure parser/formatter in Phase 1 | Do not use `LENIENT` resolver to guess formats |
| Appointment in a zone with DST | `STRICT` calendar + `ZoneRules` policy | Two independent validation layers |

**Key design point:** `STRICT` validates a date's calendar existence, **not all business rules**. For instance, `2024-02-29` is valid, yet still forbidden if a form requires "not in the future." After `STRICT` parsing, you still need domain range and constraint checks.

When choosing `SMART`/`LENIENT`, log both raw input and normalized output or notify the user. Never alter a date "successfully" without letting the user know when the date carries legal, billing, or operational safety significance.

## 17. Application code: strict parse function and clear error feedback

A date-parsing service can create a reusable **immutable, thread-safe** formatter together with a parse method having a clear contract. Do not create a new formatter on every call when the format is identical; equally, do not use a mutable global configuration field to flip resolver styles while concurrent requests run.

Save `StrictDateInputDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.List;
import java.util.Locale;

public class StrictDateInputDemo {
    private static final DateTimeFormatter INPUT =
            DateTimeFormatter.ofPattern(
                    "uuuu-MM-dd", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    private static String validate(String text) {
        try {
            LocalDate date = LocalDate.parse(text, INPUT);
            if (date.isBefore(LocalDate.of(2000, 1, 1))) {
                return "outside allowed range";
            }
            return "accepted " + date;
        } catch (DateTimeParseException ex) {
            return "invalid date";
        }
    }

    public static void main(String[] args) {
        for (String input : List.of(
                "2024-02-29",
                "2023-02-29",
                "1999-12-31",
                "2024/02/29")) {
            System.out.println(input + " => " +
                    validate(input));
        }
    }
}
```

```bash
javac StrictDateInputDemo.java
java StrictDateInputDemo
```

```text
2024-02-29 => accepted 2024-02-29
2023-02-29 => invalid date
1999-12-31 => outside allowed range
2024/02/29 => invalid date
```

Separate two kinds of errors:

- `DateTimeParseException`: failed to parse or resolve a date per contract.
- **Domain violation**: date parsed cleanly yet falls outside the allowed business range.

This is illustrative code focused on input dates, omitting HTTP status codes, message localization, or null checks. In production, validate null/empty input before parsing, return structured results or clear domain exceptions, and avoid leaking stack traces externally.

### 17.1. Must every input use `STRICT`?

Not necessarily. `ResolverStyle.LENIENT` and `SMART` are valid, current APIs useful when **a data convention calls for them**. The mistake is not using `SMART`/`LENIENT`, but not knowing what they normalize. A good review question is: "If a user types Feb 30, should the system be allowed to turn it into Feb 29 or Mar 01?"

If the answer is **no**, use `STRICT`. If the answer is **yes per policy X**, document and test policy X in code and tests, even if the implementation uses `SMART`/`LENIENT`.

## 18. Testing checklist

A solid test suite for a formatter should cover at least:

- Valid dates in leap and non-leap years.
- `Feb 29` in a non-leap year; `Feb 30` in a leap year; `Apr 31`; day 0, day 32.
- Month 0, month 13; Dec 31 -> Jan 01 rollover if using `LENIENT`.
- `24:00` and overflowing hours/minutes, plus **excess days**.
- `uuuu` vs. `yyyy` under `STRICT`; with and without `ERA`.
- Pattern formatter default `SMART` vs. ISO formatter default `STRICT`.
- Builder `parseLenient()`/`parseStrict()` in the lexical phase.
- Separators, digit widths, month names, and `Locale`.
- Conflicting fields for the same date (`MONTH/DAY` vs. `DAY_OF_YEAR`).
- Missing-field inputs: time-only when date is required, date-only when offset timestamp is required.
- Local datetime inputs in a zone with DST gap/overlap; verify with **`ZoneRules` separately**.
- Domain constraints, e.g., date must lie within a range.
- Round-trips: does format-then-parse preserve the necessary semantics; if a formatter intentionally drops fields, do not assert dropped data is preserved.

**Do not write tests asserting exact full exception text.** Error messages can contain implementation details; asserting the exception type or an explicit domain result is far more resilient. The examples above print fixed `INVALID`/`rejected` labels so stdout does not depend on JDK wording.

### 18.1. Exercises

**Exercise 1:** Predict `STRICT`, `SMART`, and `LENIENT` for `2023-02-29` and `2024-02-30`. Explain why `SMART` and `LENIENT` yield different dates.

**Exercise 2:** Parse `2024-03-31 24:00` with all three styles. What information must be preserved if the input is only `24:00` without a date?

**Exercise 3:** Why can `yyyy-MM-dd` + `STRICT` fail to produce a `LocalDate` even for a valid date, while `uuuu-MM-dd` + `STRICT` succeeds? Give two valid ways to handle it.

**Exercise 4:** An import file has `2024/02/29` while the formatter is `uuuu-MM-dd`. Will switching the resolver to `LENIENT` solve the `/` literal error? Which part of the pipeline should you change?

**Exercise 5:** A protocol sends `2024-03-01` and day-of-year `060`. Choose `STRICT` with all fields or filtering via `withResolverFields`? Explain based on business contract.

**Exercise 6:** `2024-03-31 02:30` parses `STRICT` into `LocalDateTime`, yet in `Europe/Paris` it does not exist. Why? Which API will you use to reject this appointment?

### 18.2. Practical solutions

Save `ResolverStylePractice.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;

public class ResolverStylePractice {
    private static String result(String text,
                                 ResolverStyle style) {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern("uuuu-MM-dd")
                        .withResolverStyle(style);
        try {
            return LocalDate.parse(text, formatter).toString();
        } catch (DateTimeParseException e) {
            return "INVALID";
        }
    }

    public static void main(String[] args) {
        String value = "2024-02-30";

        System.out.println("strict = " +
                result(value, ResolverStyle.STRICT));
        System.out.println("smart = " +
                result(value, ResolverStyle.SMART));
        System.out.println("lenient = " +
                result(value, ResolverStyle.LENIENT));

        System.out.println("leapDayValid = " +
                LocalDate.of(2024, 2, 29).isLeapYear());
    }
}
```

```bash
javac ResolverStylePractice.java
java ResolverStylePractice
```

```text
strict = INVALID
smart = 2024-02-29
lenient = 2024-03-01
leapDayValid = true
```

Summary answers: Exercise 2 see `TimeResolverDemo`/`ExcessDaysDemo`; Exercise 3 use `uuuu` or supply a valid `ERA`; Exercise 4 fix the lexical formatter configuration or explicitly accept two formats, do not use the resolver to swap separators; Exercise 5 retain all fields if you want to detect inconsistency; Exercise 6 inspect `ZoneRules.getValidOffsets` or construct via `ZonedDateTime.ofStrict` according to regional rules.

## 19. Common mistakes to eliminate

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Thinking a valid pattern means a valid date | Parsing has two phases | Choose resolver style and test calendar validity |
| Believing `ofPattern` defaults to `STRICT` | It defaults to `SMART` | Call `withResolverStyle(STRICT)` explicitly |
| Using `SMART` for business inputs needing exact dates | `SMART` can clamp down to month-end | `STRICT` if invalid dates must be rejected |
| Using `LENIENT` to handle `/` instead of `-` | Resolver does not control lexical literals | Fix format/parser |
| Using `yyyy` with `STRICT` without an `ERA` | `YEAR_OF_ERA` is insufficient to resolve | Use `uuuu` or an explicit era |
| Using `YYYY` instead of `uuuu` for ordinary dates | Week-based year differs from calendar year | Choose the right pattern |
| Assuming `SMART` fixes every out-of-bounds value | `SMART` acts per field | Write test cases, read Javadoc |
| Assuming `24:00` equals `00:00` with no difference | Can carry **an excess day** | Keep date or `parsedExcessDays` |
| Assuming `STRICT` parsing cannot hit a DST gap | Calendar validity differs from time-zone validity | Add `ZoneRules` validation |
| Using `parseLenient` expecting Feb 30 to pass under `STRICT` | The two phases are separate | Change resolver policy if normalization is truly desired |
| Treating `parseUnresolved` as valid output | Phase 1 only | Resolve via `LocalDate.parse` |
| Filtering conflicts via `withResolverFields` without a contract | Can silently drop erroneous fields | Keep consistency checks if required |
| Forgetting non-ISO chronologies | Calendar rules differ | Configure chronology and test separately |
| Confusing parse exceptions with domain constraints | A valid date can still be forbidden | Separate date validation and business rules |
| Using `==` to compare formatter/date objects | Identity check is inappropriate | Use `equals` or value comparison |
| Treating shared formatter as mutable config | Leads to wrong state assumptions | `DateTimeFormatter` is immutable; create copy via `withResolverStyle` |

## 20. Current Java API documentation

- Oracle Java SE 26 — `ResolverStyle`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/ResolverStyle.html
- Oracle Java SE 26 — `DateTimeFormatter`, two parse/resolve phases, `SMART` default, and ISO formatters: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html
- Oracle Java SE 26 — `DateTimeFormatterBuilder`, `parseLenient`/`parseStrict`, `parseDefaulting`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html
- Oracle Java SE 26 — `ChronoField`, `YEAR`/`YEAR_OF_ERA`/`DAY_OF_YEAR`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoField.html
- Oracle Java SE 26 — `LocalDate`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html
- Oracle Java SE 26 — `LocalDateTime`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html
- Oracle Java SE 26 — `ZoneRules`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html

**Remember:** **`STRICT`** checks date-times strictly; **`SMART`** applies certain sensible adjustments (like clamping to month-end); **`LENIENT`** performs overflow normalization. These are **Phase 2** policies of `DateTimeFormatter`. The builder's `parseLenient()` is different—it belongs to **Phase 1**. For ISO dates that must be validated exactly as entered, use `uuuu-MM-dd` with `withResolverStyle(STRICT)` and add business-rule checks. If input has a zone, validate DST gaps/overlaps separately with `ZoneRules`.