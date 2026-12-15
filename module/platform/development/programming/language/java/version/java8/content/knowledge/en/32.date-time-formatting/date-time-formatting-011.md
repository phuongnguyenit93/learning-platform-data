# Testing Date-Time Strings: Valid, Invalid Format, and Invalid Calendar Dates (Java 8+)

## 1. Why isn't a string that looks like a date necessarily valid?

Suppose a system accepts birth dates, delivery dates, or appointment dates in the **`dd/MM/uuuu`** pattern. The following strings look quite similar yet have different meanings:

- **29/02/2024**: matches the pattern and is a real date because 2024 is a leap year.
- **29/02/2025**: matches the character pattern, **yet is not a real date**, because 2025 is not a leap year.
- **31/04/2025**: matches the character pattern, yet April only has 30 days.
- **1/03/2025**: could represent a real date if read as 01/03, yet **violates the two-digit `dd` convention**.
- **01-03-2025**: is understandable, yet uses a separator outside the contract.
- **01/03/2025 extra**: has a valid prefix, yet carries trailing data outside the format.
- **15/13/2025**: matches the numeric/separator shape, yet month 13 does not belong to the ISO calendar.
- **01/01/0000**: Java **`LocalDate`** accepts year 0 in the proleptic ISO calendar; if the field represents a civil birth date, the application may need to reject it by policy.

Therefore, **testing date-time strings must separate three layers**: input shape, calendar validity of the date/time, and domain rules. A regular expression checking character patterns alone **cannot** prove April 31 is a real date.

This article uses **`java.time.LocalDate`**, **`DateTimeFormatter`**, **`ResolverStyle`**, **`DateTimeParseException`**, **`YearMonth`**, **`MonthDay`**, and current Java SE types. They have existed since Java 8 and remain appropriate today. Standalone programs are tested on Java 17, with a Java 8 example included to clarify compatibility.

**Expected outcome:** distinguish `VALID`, `WRONG_FORMAT`, and `INVALID_CALENDAR_DATE` cases, avoid silently altering invalid inputs, build reproducible test cases, and know when time-zone validation is needed.

## 2. Three validation layers require an explicit contract

| Layer | Question | Appropriate tool | Rejected examples |
| --- | --- | --- | --- |
| **1. Shape** | Does the string have the exact digit counts and separators? | Structural check or strict formatter | `1/03/2025`, `01-03-2025` |
| **2. Real calendar date** | Do day/month/year form an ISO `LocalDate`? | `LocalDate.parse` and `ResolverStyle.STRICT` | `31/04/2025`, `29/02/2025` |
| **3. Business rules** | Is a Java-valid date permitted by the system? | Checks on `LocalDate` after parsing | Future birth date, year `0000` if system only allows positive years |

For instance, **01/01/0000** passes Layer 1 and Layer 2 if the format uses **`uuuu`**, yet can be rejected at Layer 3 under a contract requiring "birth date must fall within an allowed time range."

**Do not lump all three error types into one vague message** if users need to know how to fix them: shape errors need syntax guidance, invalid dates need a calendar reminder, and business violations need specific bounds communicated.

However, error codes returned to clients need not expose full internal exception details. In logs, birth dates are personal data requiring explicit policies around recording entered values.

## 3. Parsing in `java.time` occurs in two steps

**`DateTimeFormatter`** models converting a string into date-time fields, then **resolving** those fields into an object like `LocalDate`.

1. **Text parsing:** reads digits, separators, month names, offsets, or fields per the pattern.
2. **Field resolving:** checks whether the parsed fields produce a valid value. This step uses **`ResolverStyle`**.

When calling:

~~~java
LocalDate date = LocalDate.parse(text, formatter);
~~~

the call succeeds only if the formatter parses the input **and** resolves a valid `LocalDate`. Never check only that a string matches a regex and assume you have a valid date.

**`DateTimeFormatter` is immutable and thread-safe**, so it can be built once and reused across threads. There is no need to create a new formatter per call when pattern and locale are fixed.

**`LocalDate` is also immutable**. Once parsed cleanly, a `LocalDate` is structurally normalized date data, suitable for logic rather than repeatedly manipulating raw strings.

## 4. Building a strict formatter with `dd/MM/uuuu`

For a date contract of **two-digit day / two-digit month / four-digit year**, you can build:

~~~java
DateTimeFormatter strictDmy =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

LocalDate parsed = LocalDate.parse("29/02/2024", strictDmy);
// 2024-02-29
~~~

This snippet requires importing **`java.time.LocalDate`**, **`java.time.format.DateTimeFormatter`**, **`java.time.format.ResolverStyle`**, and **`java.util.Locale`**.

**`ResolverStyle.STRICT`** ensures that when constructing an ISO date, month and day must be valid. Hence `29/02/2025` and `31/04/2025` are not silently converted into other dates.

**`uuuu`** represents **proleptic year** (ISO axis including year 0); **`yyyy`** represents **year-of-era**. When strictly parsing year–month–day without era data, using **`uuuu`** supplies sufficient fields to construct an ISO `LocalDate`.

**`Locale.ROOT`** makes the locale explicit for numeric patterns; if a pattern contains month or weekday names, pick a locale matching the input language. Never depend unconsciously on the server's default locale.

### Caution: checking length and digits

A pattern parses fields, **but if a protocol demands strict shape** such as ASCII digits only and exact `dd/MM/uuuu`, add an upfront structural check. For example, this article's sample uses a full-string anchored regex to ensure exact 2/2/4 digits. Do not assume every combination of pattern, parser config, and locale enforces the same Unicode digit/width policy.

## 5. Distinguishing `STRICT`, `SMART`, and `LENIENT`

**`ResolverStyle`** has three modes:

| Mode | How date fields are resolved | Meaning when testing |
| --- | --- | --- |
| **STRICT** | Rejects dates nonexistent in the ISO month/year | Fits validation where inputs must be strictly accurate |
| **SMART** | Can adjust days past month-end to the last valid day of the month | Easily turns invalid inputs into different dates unintentionally |
| **LENIENT** | Can overflow day/month components using calendar arithmetic | Unsuitable when inputs must be exact |

**`DateTimeFormatter.ofPattern(...)` defaults to `SMART`**. This is easy to overlook when writing validation.

With pattern **`uuuu-MM-dd`**:

~~~java
DateTimeFormatter base =
        DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT);

DateTimeFormatter strict =
        base.withResolverStyle(ResolverStyle.STRICT);
DateTimeFormatter smart =
        base.withResolverStyle(ResolverStyle.SMART);
DateTimeFormatter lenient =
        base.withResolverStyle(ResolverStyle.LENIENT);
~~~

Observed results:

~~~text
strict rejects 2025-02-29: true
smart adjusts 2025-02-29: 2025-02-28
lenient rolls 2025-02-29: 2025-03-01
lenient accepts month 13: 2026-01-03
~~~

**Important distinction:** resolver modes determine **how fields merge into a date-time**, not a promise to ignore formatting errors. A string using `'-'` will still fail to match a formatter expecting `'/'` even under `LENIENT`.

When validating birth dates, maturity dates, invoice dates, or legal records, **never silently turn 29/02/2025 into 28/02 or 01/03** unless that is an explicitly specified business policy.

## 6. `yyyy`, `uuuu`, and `YYYY` traps in patterns

Uppercase and lowercase letters in `DateTimeFormatter` carry distinct meanings:

- **`u` / `uuuu`**: proleptic year.
- **`y` / `yyyy`**: year-of-era.
- **`Y` / `YYYY`**: week-based-year, dependent on week/locale system, **not** the ordinary calendar year.

For strict parsing of a `LocalDate` in day/month/year form without an era, use **`uuuu`**.

~~~java
DateTimeFormatter strictUuuu =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

DateTimeFormatter strictYyyy =
        DateTimeFormatter.ofPattern("dd/MM/yyyy", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);
~~~

With input **`01/05/2025`**, **`strictUuuu`** produces a `LocalDate`. **`strictYyyy`** has only `YEAR_OF_ERA` without `ERA`; under strict resolution to `LocalDate`, parsing is rejected. The Java 8 program in Section 12 confirms this case.

**Do not use `YYYY` in place of `uuuu` just because both look like four year digits.** Near the start/end of a year, week-based-year can differ from calendar year. A pattern mistake can shift scheduled dates into another year without failing mid-year tests.

**Recommendation:** use built-in ISO formatters when the protocol uses ISO, or an explicit **`dd/MM/uuuu`** pattern with `STRICT` when the system mandates day/month/year.

## 7. `ISO_LOCAL_DATE` and default `LocalDate.parse`

When input follows the ISO standard **`uuuu-MM-dd`**, Java provides a built-in parser:

~~~java
LocalDate leap = LocalDate.parse("2024-02-29");
// 2024-02-29

LocalDate other = LocalDate.parse(
        "2025-05-01", DateTimeFormatter.ISO_LOCAL_DATE);
// 2025-05-01
~~~

**`DateTimeFormatter.ISO_LOCAL_DATE`** is the ISO local-date formatter, configured with strict date checking. **`LocalDate.parse(text)`** uses `ISO_LOCAL_DATE`.

Therefore:

~~~java
// Does not succeed:
// LocalDate.parse("2025-02-29");
~~~

throws **`DateTimeParseException`**, rather than accepting `2025-02-29` as valid. Likewise, **`01/05/2025`** is not the default ISO format; to parse `dd/MM/uuuu`, pass the right formatter.

**Do not blindly replace `'-'` with `'/'` before parsing** as a general workaround. An API should define the exact shape it accepts. If multiple formats must be supported, document them, try each in a defined order, and test against ambiguity.

## 8. Test case table: valid date, wrong format, invalid calendar

The test suite below uses the **`dd/MM/uuuu`** contract: exact two-digit day and month, four-digit ISO year, and `'/'` separators.

| Input | Expected result | Explanation |
| --- | --- | --- |
| `29/02/2024` | `VALID` | 2024 is a leap year |
| `01/03/2025` | `VALID` | Real date |
| `31/12/1999` | `VALID` | Real date |
| `29/02/2000` | `VALID` | 2000 is a leap year |
| `01/01/0000` | `VALID` for `java.time` | Proleptic ISO permits year 0; business logic may forbid it |
| `29/02/2025` | `INVALID_CALENDAR_DATE` | 2025 is not a leap year |
| `31/04/2025` | `INVALID_CALENDAR_DATE` | April has 30 days |
| `15/13/2025` | `INVALID_CALENDAR_DATE` | Month 13 is invalid |
| `00/01/2025` | `INVALID_CALENDAR_DATE` | No day 0 |
| `32/01/2025` | `INVALID_CALENDAR_DATE` | No day 32 |
| `29/02/1900` | `INVALID_CALENDAR_DATE` | 1900 is not a leap year |
| `1/03/2025` | `WRONG_FORMAT` | Missing leading zero on day |
| `01-03-2025` | `WRONG_FORMAT` | Wrong separator |
| `01/03/25` | `WRONG_FORMAT` | Two-digit year |
| `01/03/2025x` | `WRONG_FORMAT` | Trailing character |
| Leading whitespace | `WRONG_FORMAT` | Fails full-string match |
| Empty string | `WRONG_FORMAT` | Missing data |
| `null` | `WRONG_FORMAT` | No string to parse |

**Leap years:** generally divisible by 4, yet century years are leap only if divisible by 400. **2000 is a leap year**, **1900 is not a leap year**. That is why tests must include both; checking only `year % 4 == 0` is wrong.

**Validity in `java.time` does not mean business validity:** a year-0 birth date, a future date, or a date outside system bounds may still need rejection in the domain layer.

## 9. Classifying errors with shape checking and a strict parser

Sometimes an application needs to return two separate error codes:

- **`WRONG_FORMAT`:** missing digits, wrong separator, unexpected character, disallowed whitespace, null.
- **`INVALID_CALENDAR_DATE`:** right shape, yet the year/month/day combination does not exist as an ISO `LocalDate`.

This can be split into two steps:

~~~java
private static final Pattern SHAPE =
        Pattern.compile("[0-9]{2}/[0-9]{2}/[0-9]{4}");

private static final DateTimeFormatter FORMATTER =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

static String classify(String input) {
    if (input == null || !SHAPE.matcher(input).matches()) {
        return "WRONG_FORMAT";
    }
    try {
        return "VALID:" + LocalDate.parse(input, FORMATTER);
    } catch (DateTimeParseException ex) {
        return "INVALID_CALENDAR_DATE";
    }
}
~~~

This is a **code snippet inside a class** requiring imports for `java.util.regex.Pattern`, `java.time.LocalDate`, `java.time.format.*`, and `java.util.Locale`; the complete program is in Section 10.

**Regex is only the structural step.** It still lets **`29/02/2025`**, **`31/04/2025`**, and **`15/13/2025`** through. Only `LocalDate.parse` with `STRICT` confirms the date actually exists. Never use a regex alone as a date validator.

**This regex intentionally restricts digits to ASCII `[0-9]`**, not arbitrary numeral characters. For internationalized numerals (Arabic-Indic, etc.), the application must design a different contract and test `DecimalStyle`/locale accordingly.

**Do not rely on `getErrorIndex()` as the sole classifier.** `DateTimeParseException` carries parse diagnostic info, yet the error index does not reliably distinguish shape vs. calendar faults across all formatters. For cleanly separated error codes, define an explicit input contract and meaningful validation steps.

## 10. Standalone Java 17 program: 18 tests verified against expectations

Create **`StrictDateInputDemo.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

public class StrictDateInputDemo {
    private static final Pattern SHAPE =
            Pattern.compile("[0-9]{2}/[0-9]{2}/[0-9]{4}");
    private static final DateTimeFormatter FORMATTER =
            DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    record Case(String input, String expected) {}

    static String classify(String input) {
        if (input == null || !SHAPE.matcher(input).matches()) {
            return "WRONG_FORMAT";
        }
        try {
            return "VALID:" + LocalDate.parse(input, FORMATTER);
        } catch (DateTimeParseException ex) {
            return "INVALID_CALENDAR_DATE";
        }
    }

    public static void main(String[] args) {
        List<Case> cases = List.of(
            new Case("29/02/2024", "VALID:2024-02-29"),
            new Case("01/03/2025", "VALID:2025-03-01"),
            new Case("31/12/1999", "VALID:1999-12-31"),
            new Case("29/02/2000", "VALID:2000-02-29"),
            new Case("01/01/0000", "VALID:0000-01-01"),
            new Case("29/02/2025", "INVALID_CALENDAR_DATE"),
            new Case("31/04/2025", "INVALID_CALENDAR_DATE"),
            new Case("15/13/2025", "INVALID_CALENDAR_DATE"),
            new Case("00/01/2025", "INVALID_CALENDAR_DATE"),
            new Case("32/01/2025", "INVALID_CALENDAR_DATE"),
            new Case("29/02/1900", "INVALID_CALENDAR_DATE"),
            new Case("1/03/2025", "WRONG_FORMAT"),
            new Case("01-03-2025", "WRONG_FORMAT"),
            new Case("01/03/25", "WRONG_FORMAT"),
            new Case("01/03/2025x", "WRONG_FORMAT"),
            new Case(" 01/03/2025", "WRONG_FORMAT"),
            new Case("", "WRONG_FORMAT"),
            new Case(null, "WRONG_FORMAT")
        );

        int passed = 0;
        for (Case test : cases) {
            String actual = classify(test.input());
            if (!test.expected().equals(actual)) {
                throw new AssertionError("input=" + test.input()
                        + " expected=" + test.expected()
                        + " actual=" + actual);
            }
            passed++;
            System.out.println(String.valueOf(test.input())
                    + " -> " + actual);
        }
        System.out.println("PASS: " + passed + "/" + cases.size());
    }
}
~~~

Compile/run on JDK 17 or higher:

~~~bash
javac StrictDateInputDemo.java
java StrictDateInputDemo
~~~

**Verified stdout:**

~~~text
29/02/2024 -> VALID:2024-02-29
01/03/2025 -> VALID:2025-03-01
31/12/1999 -> VALID:1999-12-31
29/02/2000 -> VALID:2000-02-29
01/01/0000 -> VALID:0000-01-01
29/02/2025 -> INVALID_CALENDAR_DATE
31/04/2025 -> INVALID_CALENDAR_DATE
15/13/2025 -> INVALID_CALENDAR_DATE
00/01/2025 -> INVALID_CALENDAR_DATE
32/01/2025 -> INVALID_CALENDAR_DATE
29/02/1900 -> INVALID_CALENDAR_DATE
1/03/2025 -> WRONG_FORMAT
01-03-2025 -> WRONG_FORMAT
01/03/25 -> WRONG_FORMAT
01/03/2025x -> WRONG_FORMAT
 01/03/2025 -> WRONG_FORMAT
 -> WRONG_FORMAT
null -> WRONG_FORMAT
PASS: 18/18
~~~

**Test mechanism:** each case declares **input and expected result**. The loop compares with **`String.equals`** and throws **`AssertionError`** on mismatch, so the program does not depend on whether the JVM is launched with **`-ea`**. It exits cleanly only when all 18 cases pass. This is a simple self-contained suite with zero external dependencies.

**Why use `record`?** **`record Case(...)`** is official syntax since Java 16, so this standalone program requires Java 17+. `LocalDate`, `DateTimeFormatter`, and `ResolverStyle` have all existed since Java 8. Section 12 gives a pure Java 8 program verifying key rules.

## 11. Second runnable example: three resolvers and different date types

This program separates **format and date value checks**, while demonstrating a `LocalDateTime` string that is syntactically valid yet not a real wall-clock time in a zone undergoing a DST transition.

Create **`DateResolverSemanticsDemo.java`**:

~~~java
import java.time.*;
import java.time.format.*;
import java.util.Locale;

public class DateResolverSemanticsDemo {
    private static boolean rejected(String text, DateTimeFormatter fmt) {
        try {
            LocalDate.parse(text, fmt);
            return false;
        } catch (DateTimeParseException ex) {
            return true;
        }
    }

    public static void main(String[] args) {
        DateTimeFormatter base =
                DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT);
        DateTimeFormatter strict =
                base.withResolverStyle(ResolverStyle.STRICT);
        DateTimeFormatter smart =
                base.withResolverStyle(ResolverStyle.SMART);
        DateTimeFormatter lenient =
                base.withResolverStyle(ResolverStyle.LENIENT);

        System.out.println("strict rejects 2025-02-29: "
                + rejected("2025-02-29", strict));
        System.out.println("smart adjusts 2025-02-29: "
                + LocalDate.parse("2025-02-29", smart));
        System.out.println("lenient rolls 2025-02-29: "
                + LocalDate.parse("2025-02-29", lenient));
        System.out.println("lenient accepts month 13: "
                + LocalDate.parse("2025-13-03", lenient));

        DateTimeFormatter strictYearOfEra =
                DateTimeFormatter.ofPattern("yyyy-MM-dd", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);
        System.out.println("strict yyyy rejects without era: "
                + rejected("2025-05-01", strictYearOfEra));
        System.out.println("strict uuuu succeeds: "
                + LocalDate.parse("2025-05-01", strict));
        System.out.println("ISO leap valid: "
                + LocalDate.parse("2024-02-29"));
        System.out.println("ISO invalid rejected: "
                + rejected("2025-02-29",
                           DateTimeFormatter.ISO_LOCAL_DATE));

        System.out.println("year-month: " + YearMonth.parse("2025-02"));
        System.out.println("month-day: " + MonthDay.parse("--02-29"));

        ZoneId zone = ZoneId.of("Europe/Paris");
        LocalDateTime gap =
                LocalDateTime.parse("2025-03-30T02:30");
        LocalDateTime overlap =
                LocalDateTime.parse("2025-10-26T02:30");
        System.out.println("gap syntactically valid: " + gap);
        System.out.println("gap valid offsets: "
                + zone.getRules().getValidOffsets(gap).size());
        System.out.println("overlap valid offsets: "
                + zone.getRules().getValidOffsets(overlap).size());
    }
}
~~~

Command:

~~~bash
javac DateResolverSemanticsDemo.java
java DateResolverSemanticsDemo
~~~

**Verified correct stdout:**

~~~text
strict rejects 2025-02-29: true
smart adjusts 2025-02-29: 2025-02-28
lenient rolls 2025-02-29: 2025-03-01
lenient accepts month 13: 2026-01-03
strict yyyy rejects without era: true
strict uuuu succeeds: 2025-05-01
ISO leap valid: 2024-02-29
ISO invalid rejected: true
year-month: 2025-02
month-day: --02-29
gap syntactically valid: 2025-03-30T02:30
gap valid offsets: 0
overlap valid offsets: 2
~~~

**Determinism:** the program uses fixed dates, never reading current time. Both `Europe/Paris` cases inspect the JDK's **`ZoneRules`**. For future schedules, time-zone rules can update via tzdb releases, so test against the deployed tzdb version.

## 12. Java 8-compatible program: `uuuu` and `yyyy`

When targeting a Java 8 runtime, **`java.time`** and **`ResolverStyle.STRICT`** are already available. There is no need to fall back to legacy date-time parsing APIs.

Create **`YearPatternJava8Demo.java`**:

~~~java
import java.time.*;
import java.time.format.*;
import java.util.Locale;

public class YearPatternJava8Demo {
    static boolean invalid(String text, DateTimeFormatter fmt) {
        try {
            LocalDate.parse(text, fmt);
            return false;
        } catch (DateTimeParseException e) {
            return true;
        }
    }

    public static void main(String[] args) {
        DateTimeFormatter strictUuuu =
                DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                        .withResolverStyle(ResolverStyle.STRICT);
        DateTimeFormatter strictYyyy =
                DateTimeFormatter.ofPattern("dd/MM/yyyy", Locale.ROOT)
                        .withResolverStyle(ResolverStyle.STRICT);

        System.out.println("strict uuuu: "
                + LocalDate.parse("01/05/2025", strictUuuu));
        System.out.println("strict yyyy no era: "
                + invalid("01/05/2025", strictYyyy));
        System.out.println("bad calendar: "
                + invalid("31/04/2025", strictUuuu));
    }
}
~~~

Run command (compiled targeting Java 8):

~~~bash
javac YearPatternJava8Demo.java
java YearPatternJava8Demo
~~~

Stdout:

~~~text
strict uuuu: 2025-05-01
strict yyyy no era: true
bad calendar: true
~~~

**Version distinction:** this program uses only Java 8 APIs and syntax. The 18-case program in Section 10 uses **`record`** and collection factories, requiring Java 17+.

## 13. How does wrong format differ from invalid calendar date?

A validator should clearly express each category:

**Wrong format (lexical/shape):**

~~~text
1/03/2025
01-03-2025
01/03/25
01/03/2025 extra
~~~

These strings might look like dates to a human reader, yet violate the **`dd/MM/uuuu`** contract with `'/'` and fixed width.

**Invalid calendar date:**

~~~text
29/02/2025
31/04/2025
00/01/2025
15/13/2025
29/02/1900
~~~

These all match **`[0-9]{2}/[0-9]{2}/[0-9]{4}`**, yet no ISO `LocalDate` exists for them.

**Valid in Java, invalid by business rules:**

~~~text
01/01/0000
31/12/2999
~~~

`LocalDate` supports a wide range of proleptic years. A birth date in year `0000` or `2999` may make no sense in the application. Add a domain rule, e.g., birth date within an allowed range and not after a reference date. Avoid hardcoding rules like "must be >= 1900" inside a generic date validator unless the product specifies it.

## 14. Checking leap years properly

In the Gregorian calendar used by ISO `LocalDate`:

- Years divisible by 4 are normally leap years.
- If divisible by 100, they are **not** leap years unless also divisible by 400.
- Thus 2000 is leap, 1900 is not; 2024 is leap, 2025 is not.

~~~java
System.out.println(Year.isLeap(2024)); // true
System.out.println(Year.isLeap(2025)); // false
System.out.println(Year.isLeap(1900)); // false
System.out.println(Year.isLeap(2000)); // true
~~~

This is illustrative code inside a method importing `java.time.Year`.

**Do not re-implement leap-year arithmetic just to validate a `LocalDate`.** `DateTimeFormatter` under `STRICT` and `LocalDate.parse` already verify whether Feb 29 is valid for that year/month. `Year.isLeap` is useful if UI or business logic needs to compute days in a month proactively.

Tests should include **29/02/2024**, **29/02/2025**, **29/02/1900**, and **29/02/2000** to catch oversimplified custom logic.

## 15. Validating a date is not validating a time or time zone

**`LocalDate`** holds a date only. If clients send date plus time, pick the right type:

| Submitted data | Typically suitable model |
| --- | --- |
| `2025-05-01` | `LocalDate` |
| `15:30` | `LocalTime` |
| `2025-05-01T15:30` | `LocalDateTime` |
| `2025-05-01T08:30:00Z` | `Instant` |
| `2025-05-01T15:30+07:00` | `OffsetDateTime` |
| Date-time governed by `Europe/Paris` rules | `ZonedDateTime`/`ZoneId` |

**Never parse a `Z`-suffixed timestamp with `LocalDate.parse`** by slicing the first 10 characters. If the goal is the local date in a specific region, first parse the timestamp as `Instant`/`OffsetDateTime`, then convert to the business `ZoneId` to extract the date.

Example:

~~~java
Instant instant = Instant.parse("2025-05-01T18:00:00Z");

LocalDate inVietnam = instant
        .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toLocalDate();

// 2025-05-02, different from the instant's UTC date.
~~~

Here `18:00 UTC + 7 hours` is `01:00` the next day in Vietnam. That is why you cannot simply take the date prefix of a UTC string to compute business dates in another region.

**If the input is a calendar birth date or contract deadline, keep `LocalDate`; do not attach a fake UTC offset.**

## 16. Local time across DST can parse cleanly yet not exist in a zone

For instance, **`LocalDateTime.parse("2025-03-30T02:30")`** produces a field-valid local date-time (Mar 30, 02:30). Yet in **`Europe/Paris`**, on March 30, 2025 clocks spring forward from 02:00 to 03:00: **02:30 does not exist**.

~~~java
ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime gap = LocalDateTime.parse(
        "2025-03-30T02:30");

int offsets = paris.getRules().getValidOffsets(gap).size();
// 0: no valid offset.
~~~

For repeated hours on the autumn fallback night:

~~~java
LocalDateTime overlap = LocalDateTime.parse(
        "2025-10-26T02:30");

int offsets = paris.getRules().getValidOffsets(overlap).size();
// 2: two valid offsets exist.
~~~

**Thus "a valid date-time string" has at least two meanings:**

1. The fields form a valid local `LocalDateTime`.
2. That `LocalDateTime` resolves to a real moment in a **`ZoneId`**.

If a product schedules appointments in a specific zone, define a **gap/overlap** rule: reject nonexistent times, shift to a valid instant, or let the user pick which offset applies during overlap. Never silently pick a default without the customer's awareness.

**`ZoneRules.getValidOffsets`** distinguishes 0/1/2 offsets in most cases; time-zone data can update when countries change rules.

## 17. Avoid ambiguous parsing and silent normalization

**A string like `01/02/2025` can mean February 1 or January 2** if client and server disagree on format. Therefore, APIs should agree on a single exchange format like ISO **`uuuu-MM-dd`**, while UIs can render **`dd/MM/uuuu`** by locale.

Do not build a validator accepting any string with `/`, `-`, `.`, month names, or spaces and trying formatters in arbitrary order. Trying every format can misinterpret **`03/04/2025`** if both `dd/MM` and `MM/dd` are permitted.

If multiple legacy formats must be supported:

1. Document the **list of permitted formats**.
2. Define a **priority order** and handle ambiguous inputs by rejecting or requiring explicit source format metadata.
3. Use **`STRICT`** on every format for real calendar dates.
4. After parsing, convert to **`LocalDate`** for processing rather than storing mixed strings.
5. New APIs should standardize on one consistent exchange format rather than expanding acceptance unchecked.

### Whitespace and letter casing

If the contract demands exact matching, **`" 01/03/2025"` differs from `"01/03/2025"`**. Calling `trim()` before validation is an input-normalization decision that must be documented, not assumed right by default. For text fields with month names (`Jan`/`February` or other languages), require explicit `Locale` and case-sensitivity policies.

**`DateTimeFormatterBuilder.parseCaseInsensitive()`** helps when case-insensitive parsing is genuinely required, without allowing nonexistent calendar dates. Never equate "case-flexible" with permitting invalid calendar dates.

## 18. Working with `DateTimeParseException`

When parsing fails on format or calendar validity, **`LocalDate.parse`** throws **`DateTimeParseException`** (a subclass of **`DateTimeException`**).

~~~java
try {
    LocalDate date = LocalDate.parse(
            "31/04/2025", strictDmy);
    System.out.println(date);
} catch (DateTimeParseException ex) {
    System.out.println("Invalid date");
}
~~~

This is illustrative code inside a method with **`strictDmy`** and matching imports.

The exception provides:

- **`getParsedString()`**: the string attempted for parsing.
- **`getErrorIndex()`**: the error index reported by the parser.
- **`getMessage()`**: technical diagnostic text.

**Do not infer from `getErrorIndex()` that all errors are of the same kind.** A calendar resolution failure can report differently from a lexical failure. Depending on the formatter, the index does not necessarily identify the business cause.

**Never send raw `getMessage` or `getParsedString` to clients or log them indiscriminately** for sensitive data like birth dates. Return meaningful error codes (`WRONG_FORMAT`, `INVALID_CALENDAR_DATE`, `OUT_OF_ALLOWED_RANGE`) and log carefully under data-protection policies.

**Distinguish factory exceptions:** `LocalDate.of(year, month, day)` throws `DateTimeException` when arguments are out of range; that is not a string-parse call. When building validators, catch the exact exception expected so unrelated bugs are not masked.

## 19. Testing formatting vs. testing parsing

Some systems confuse **output formatting** with **input validation**.

~~~java
DateTimeFormatter fmt =
        DateTimeFormatter.ofPattern("dd/MM/uuuu")
                .withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.of(2025, 3, 1);
String formatted = date.format(fmt);
// 01/03/2025
~~~

**`format(...)`** starts from an already-valid `LocalDate`, so it does not test whether invalid input strings are rejected. To test a parser, call `parse` across both valid and invalid inputs.

### Round-trip tests

~~~java
LocalDate original = LocalDate.of(2024, 2, 29);
String text = original.format(fmt);
LocalDate after = LocalDate.parse(text, fmt);

boolean same = original.equals(after); // true
~~~

A round-trip shows the formatter can reconstruct a given value, **but does not prove** it rejects all invalid inputs. You still need rejection cases for `29/02/2025`, `31/04/2025`, wrong separators, and trailing input.

## 20. Expanding into project unit tests

The **table-driven test** in Section 10 runs 18 cases with zero dependencies. In projects using modern **JUnit Jupiter**, these cases can become **parameterized tests** grouped by expectation:

- Valid cases: `assertEquals` against the expected `LocalDate`, not just `assertDoesNotThrow`.
- Wrong-format cases: assert `WRONG_FORMAT` or parser rejection per contract.
- Right shape but nonexistent date: `assertThrows(DateTimeParseException.class)` with a `STRICT` parser.
- Year 0 or out-of-range dates: parse into `LocalDate` cleanly, then assert domain rules reject them.
- Zoned date-times: verify gaps/overlaps if resolving to a real `Instant`.

Example verifying exact parsed date values (illustrative snippet in a JUnit test class with appropriate dependencies):

~~~java
@Test
void leapDateShouldParse() {
    LocalDate actual = LocalDate.parse(
            "29/02/2024", STRICT_DMY);
    assertEquals(LocalDate.of(2024, 2, 29), actual);
}

@Test
void invalidLeapDayShouldFail() {
    assertThrows(DateTimeParseException.class,
        () -> LocalDate.parse("29/02/2025", STRICT_DMY));
}
~~~

This snippet requires **JUnit Jupiter** and **`STRICT_DMY`** declared in the test class; it is **not** a standalone program. When implementing, use the JUnit Jupiter dependency approved by your organization and avoid coupling parsing logic to a specific library version.

**You do not need a test framework to prove an API's behavior**, yet in CI/production, automated regression tests on every formatter, contract, or JDK change are vital.

## 21. Domain policies after parsing

A **calendar-valid** date can still be unacceptable to the product:

- Birth date in the future.
- Contract date too far in the past.
- Delivery date outside the operational window.
- Appointment falling on a holiday or outside business hours.
- Feb 29 when an anniversary requires a non-leap year.
- Year `0000` when business data allows civil CE years only.

Birth-date example with an **injected reference date**:

~~~java
static boolean allowedBirthDate(
        LocalDate dob, LocalDate referenceDay) {
    LocalDate earliest = LocalDate.of(1900, 1, 1);
    return dob != null
            && !dob.isBefore(earliest)
            && !dob.isAfter(referenceDay);
}
~~~

This is an **illustrative rule**: 1900 is not a Java default or universal mandate. Applications must define bounds based on real requirements.

**The reference date should be passed in or read from a business `Clock`/`ZoneId`**, rather than silently relying on server wall time. For calendar-date inputs, never convert them to `00:00 UTC` `Instant`s before comparing, since zone shifts can alter the calendar date.

## 22. Testing checklist for real-world systems

| Category | Minimum cases |
| --- | --- |
| Valid | Ordinary day, month-end, year-end, leap-year Feb 29 |
| Wrong shape | Missing leading zero, wrong separator, wrong year width, letters mixed with digits |
| Missing/extra | Empty string, null, leading/trailing spaces, trailing suffix |
| Invalid calendar | `31/04`, `31/06`, common-year `29/02`, month 0, month 13, day 0, day 32 |
| Century leap years | 1900 non-leap, 2000 leap, 2024 leap, 2025 non-leap |
| Resolver | `STRICT` rejects, `SMART` clamps, `LENIENT` overflows |
| Pattern | `uuuu` vs. `yyyy`, watch out for `YYYY` |
| Locale | Textual month inputs must pin `Locale` |
| Timezone | Valid `LocalDateTime` yet gap/overlap when placed in `ZoneId` |
| Domain | Year 0, future birth dates, system bounds |
| Contract | `dd/MM/uuuu` and ISO `uuuu-MM-dd` never mixed arbitrarily |
| Security | Do not log sensitive values or expose internal errors to clients |
| Regression | Re-run tests in CI after formatter, JDK, locale, or tzdb updates |

A good test suite ensures **the same input, formatter, and policy always produce the same result**. Never depend on `Locale.getDefault` or `ZoneId.systemDefault` unless business logic explicitly allows it.

### Ensuring invalid inputs are never auto-fixed

When a user enters `31/04/2025`, the system should return a clear error rather than turning it into `30/04/2025`. If a business workflow wants "adjust to month-end," make that an explicit step **after confirming user intent**, not a hidden side effect of `SMART` parsing.

## 23. Common mistakes

1. **Using regex alone:** `29/02/2025` has the right shape yet does not exist.
2. **Using `ofPattern` without setting `STRICT`:** default `SMART` adjusts dates to month-end.
3. **Using `yyyy` instead of `uuuu` in `STRICT` without an `ERA`:** year-of-era does not become proleptic year on its own during resolution.
4. **Using `YYYY` for calendar year:** that is week-based-year, which can differ from the calendar year at year-start/end.
5. **Skipping years 1900 and 2000:** misses century leap-year rules.
6. **Silently normalizing by trimming or swapping separators:** lets out-of-contract inputs succeed undocumented.
7. **Using `LocalDate.parse` for timestamps:** loses time, offset, and instant semantics.
8. **Treating `LocalDateTime` as an `Instant`:** lacks `ZoneId`; gaps/overlaps can yield 0 or 2 offsets.
9. **Testing only valid strings, never invalid ones:** fails to prove strictness.
10. **Testing only `format(date)`, never `parse(text)`:** formatting and parsing test opposite directions.
11. **Equating successful parsing with business validity:** year 0 or far-future dates are still accepted by `LocalDate`.
12. **Relying on default locale:** parser behavior shifts across environments.
13. **Displaying raw exceptions to users:** technical messages and raw inputs can be confusing or sensitive.
14. **Using legacy mutable formatter objects:** `java.time`'s `DateTimeFormatter` can be reused safely; do not rely on legacy date-time APIs as the primary solution.

## 24. Exercises with answers

**Exercise 1.** Is `"29/02/2024"` valid under `dd/MM/uuuu` + `STRICT`?

**Answer:** Yes; `LocalDate` is **`2024-02-29`** because 2024 is a leap year.

**Exercise 2.** What is wrong with `"29/02/2025"`?

**Answer:** Valid `2/2/4` shape, yet **Feb 29, 2025 does not exist**. Error code per the sample contract: `INVALID_CALENDAR_DATE`.

**Exercise 3.** Can `"01-03-2025"` be parsed into a date?

**Answer:** Yes under a different contract using `'-'`, yet under `dd/MM/uuuu` it must return `WRONG_FORMAT` rather than swapping separators automatically.

**Exercise 4.** How does `SMART` handle `"2025-02-29"` with pattern `uuuu-MM-dd`?

**Answer:** Creates `LocalDate` **`2025-02-28`**. That is why `SMART` should not be used to validate inputs that must be exact.

**Exercise 5.** How does `LENIENT` handle `"2025-13-03"`?

**Answer:** Converts it to **`2026-01-03`**. Month overflow can help in calendar arithmetic, but should not be the default for input validation.

**Exercise 6.** How do you verify a string has the right shape yet represents a nonexistent date?

**Answer:** Step 1 checks shape; step 2 parses **`LocalDate`** with a `STRICT` formatter and catches `DateTimeParseException`. Never rely on regex alone.

**Exercise 7.** Why does `uuuu` differ from `yyyy`?

**Answer:** `uuuu` is proleptic-year; `yyyy` is year-of-era, which can lack era info in a strict resolver. And `YYYY` is week-based-year.

**Exercise 8.** Is `"01/01/0000"` valid?

**Answer:** Proleptic ISO `LocalDate` supports year 0, so it parses with `uuuu`. If this is a civil birth date, the domain layer can reject it.

**Exercise 9.** Is `LocalDateTime` `"2025-03-30T02:30"` valid?

**Answer:** Valid in local fields; however, **`Europe/Paris`** has a DST gap at that hour, so no valid offset exists in that zone.

**Exercise 10.** For offset time data, should you slice the first 10 characters to check `LocalDate`?

**Answer:** No if business logic needs the local date of a region. Parse `Instant` or `OffsetDateTime`, then convert to the required `ZoneId` before extracting `LocalDate`.

**Exercise 11.** Is formatting a valid `LocalDate` and parsing it back enough to test a validator?

**Answer:** No. Round-trips do not cover malformed inputs, nonexistent dates, wrong separators, `null`, or trailing text.

**Exercise 12.** When a validator rejects input, should it log the entire birth-date string and exception `getMessage`?

**Answer:** Not by default. Choose error codes and logging policies mindful of data protection, access control, and needed technical diagnostics.

## 25. Summary and official documentation

**Most important rules:**

1. **Valid shape does not mean valid calendar date.** Regex checks structure; `LocalDate.parse` + `STRICT` confirms the date exists.
2. **`DateTimeFormatter.ofPattern` defaults to `SMART`.** Use `withResolverStyle(STRICT)` when inputs must be validated strictly.
3. **`uuuu` is proleptic-year**, **`yyyy` is year-of-era**, **`YYYY` is week-based-year**.
4. **`LocalDate.parse(text)`** uses `ISO_LOCAL_DATE`, suitable for ISO date data.
5. **Leap-year tests must include 1900/2000** in addition to 2024/2025; never assume Feb 29 is always valid.
6. **`DateTimeParseException`** carries technical diagnostics, yet does not decide business error codes.
7. **A date valid in `java.time` can still violate domain rules**, such as year 0 or future birth dates.
8. **`LocalDateTime` carries no zone**: time values can fall in DST gaps/overlaps when paired with a `ZoneId`.
9. **`DateTimeFormatter` is immutable/thread-safe** and can be reused.
10. **Tests need both accept and reject cases**, asserting actual `LocalDate` values rather than merely checking no exception is thrown.

**Current official Java SE documentation:**

- **`DateTimeFormatter`** — patterns, parsing, resolver style, locale: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html
- **`ResolverStyle`** — `STRICT`, `SMART`, `LENIENT`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/ResolverStyle.html
- **`LocalDate`** — `parse`, ISO calendar, and value ranges: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- **`DateTimeParseException`** — parse errors and error index: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeParseException.html
- **`DateTimeFormatterBuilder`** — `parseCaseInsensitive` and parser design: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html
- **`ZoneRules`** — valid offsets, DST gaps/overlaps: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRules.html
- **`Year`** — leap-year checks: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Year.html

**Version:** all core `java.time` APIs have existed since Java 8 and remain applicable. The 18-case program uses Java 17 `record`/collection factory syntax, while `YearPatternJava8Demo` compiles targeting Java 8. No legacy date-time parser APIs are needed for this topic.
