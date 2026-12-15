# `DateTimeParseException` and Error Diagnostics When Parsing Date-Times in Java

## 1. What is `DateTimeParseException` and why must you understand it?

When a date-time string goes through `java.time`, Java must answer at least three questions: **does the string match the expected syntax**, **do the fields form a valid calendar value**, and **does that data contain enough information to build the target type**. When parsing fails to meet these requirements, APIs such as `LocalDate.parse`, `LocalDateTime.parse`, `Instant.parse`, or `DateTimeFormatter.parse` throw **`java.time.format.DateTimeParseException`**.

This exception belongs to `java.time`, introduced in **Java 8** and still used in modern Java. It is an **unchecked exception**, extending `java.time.DateTimeException`. You do not need to declare `throws` just to call `LocalDate.parse`; however, at **boundaries accepting external data** (forms, JSON, CSV, configuration), errors must be handled intentionally.

Example:

```java
LocalDate valid = LocalDate.parse("2024-02-29");
// 2024-02-29: valid because it is a leap year

// DateTimeParseException: 2023 has no Feb 29
LocalDate invalid = LocalDate.parse("2023-02-29");
```

This is an **illustrative snippet**, not a complete program: the second line intentionally throws an exception. If an application takes user input and lets the exception propagate directly to the UI/HTTP response, users may see confusing messages or the system may expose the raw input string. Conversely, catching all exceptions and silently falling back to today's date can **turn invalid data into fake valid data**. The right approach is to inspect the error details, classify them, and map them to a message matching the input contract.

### 1.1. Situations that commonly cause a parse exception

| Input | Requested type | Issue |
| --- | --- | --- |
| `2024-05-20` | `LocalDate` | Valid ISO local date |
| `2024-0X-20` | `LocalDate` | Invalid character/syntax in month part |
| `2024-05-20XYZ` | `LocalDate` | Trailing text after the date part |
| `2023-02-29` | `LocalDate` | Looks like a valid date syntactically, yet **invalid day in a common year** |
| `2024-13-01` | `LocalDate` | Month outside the 1–12 range |
| `2024-05-01T09:30:00` | `LocalDate` | Input includes time; target accepts date only |
| `2024-05-01T09:30:00+07:00` | `OffsetDateTime` | Valid because offset is present |
| `2024-05-01T09:30:00` | `OffsetDateTime` | Missing offset to construct target type |
| `--02-29` | `MonthDay` | Valid, represents month-day without year |
| `2024-02` | `YearMonth` | Valid, represents year-month without day |

A string failing to parse is **not necessarily** "garbage" data: it may be valid for **another date-time type**, yet mismatch the formatter or target type being requested. Define the input contract clearly before adjusting the parser.

## 2. Error information the exception actually provides

Abbreviated declaration:

```java
public class DateTimeParseException extends DateTimeException {
    public String getParsedString();
    public int getErrorIndex();
    // getMessage(), getCause() are inherited from Throwable.
}
```

This is an **API outline for explanation**, not source code redefining the standard class. Useful information includes:

1. **`getParsedString()`**: the string the parser attempted to parse. It helps correlate with the received input, but can also contain **private data**.
2. **`getErrorIndex()`**: the character index recorded where parsing failed. This index is **0-based**, not 1-based.
3. **`getMessage()`**: a technical textual description that may include the input and position info; **do not parse the message with regex** as a stable protocol, nor send it verbatim to end users.
4. **`getCause()`**: the underlying cause if the failure originated from resolution or a sub-operation and has a cause; **it can be `null`**. Do not assume every parse failure carries a nested cause.
5. The stack trace shows developers the code path leading to the error; it is **not** safe error data to expose in UI/API responses.

Example of reading details intentionally:

```java
String raw = "2024-0X-20";

try {
    LocalDate.parse(raw);
} catch (DateTimeParseException exception) {
    int index = exception.getErrorIndex();
    String attempted = exception.getParsedString();
    Throwable cause = exception.getCause();
    // Only use attempted/cause in trusted logs, with redaction.
}
```

This snippet requires importing `LocalDate` and `DateTimeParseException`. When returning errors to a UI, generate a **stable error code** such as `INVALID_DATE_FORMAT` instead of returning `exception.toString()`.

### 2.1. The two constructors of `DateTimeParseException`

The API has constructors accepting three or four arguments:

```java
DateTimeParseException(
    String message,
    CharSequence parsedData,
    int errorIndex)

DateTimeParseException(
    String message,
    CharSequence parsedData,
    int errorIndex,
    Throwable cause)
```

Use these when you **build your own parser** that needs to throw this exact exception type. However, for business validators ("this date is outside business hours," "account expired"), use a **separate domain exception/result**, because that is no longer a date-time syntax parse error. Never use `DateTimeParseException` as a catch-all label for every date-related business rule.

## 3. Understanding `getErrorIndex()`: a technical index, not the name of the wrong field

A string has character positions indexed in Java:

```text
String: 2 0 2 4 - 0 X - 2 0
Index:  0 1 2 3 4 5 6 7 8 9
                  ^
            failing month segment
```

For input `"2024-0X-20"`, the ISO parser reports an error when the month part fails syntax rules. Do not force the UI to assume `errorIndex` always lands on `"X"`; in some cases the parser reports the **start of the mismatched segment** (such as the start of the month field), and for **calendar value resolution** errors, the index often points to the whole date value rather than the specific digit needing correction.

**Important contract:** `getErrorIndex()` provides the **index where the parser reported encountering an error**; it does not promise to pinpoint a single wrong character or identify which business field failed.

### 3.1. Trailing data after the format

`LocalDate.parse("2024-05-20XYZ")` reads 10 date characters and then detects that `XYZ` was not consumed. With `DateTimeFormatter.parse(CharSequence)`, full parsing requires **consuming the entire string**; any leftover content triggers an error.

Do not "fix" this by blindly taking `raw.substring(0, 10)`: doing so can hide corrupted data or an important suffix (offset, time, region code...). If a protocol allows a suffix, define an **explicit** formatter/input type.

### 3.2. The index counts Java `String` units, not UI pixels

`getErrorIndex()` is an index into the string the parser received. In Java, `String` uses **UTF-16 code units** for `charAt`/`substring`. If input contains emojis or Unicode characters outside the BMP, a single character can take **two** code units. A Java index does not necessarily match what a UI counts as Unicode code points or grapheme clusters.

Therefore, when highlighting errors in a browser/app:

- Use the exact **string actually parsed**, not a string trimmed or normalized in another step.
- Convert indices if the UI counts code points instead of UTF-16 units.
- Guard indices against string bounds before calling `charAt`/`substring`; the error index can be at **the end of the string** when a mandatory part is missing.
- Never expose secret strings or personal data merely to highlight an error index.

### 3.3. Do not promise fixed index values for semantic errors

For `"2023-02-29"`, the lexical parser reads `2023`, `02`, `29` successfully. Failure occurs **afterward** while resolving fields, so the error index does not necessarily point at `29`. A friendly API should report **"Date does not exist in the selected month/year"** rather than inferring a field name from the index via fragile rules.

## 4. Two-phase parsing: reading text and resolving fields

`DateTimeFormatter` does not simply "run a regex with `-`." The parsing model has **two phases**:

1. **Lexical parse:** guided by the formatter, reads text and produces field–value pairs, e.g., `YEAR=2023`, `MONTH_OF_YEAR=2`, `DAY_OF_MONTH=29`.
2. **Resolve:** combines fields into `LocalDate`, `LocalTime`, `OffsetDateTime`, or the requested type per calendar rules, valid ranges, chronologies, and `ResolverStyle`.

Two categories of failures:

| Phase | Example | Diagnosis |
| --- | --- | --- |
| Reading characters / pattern mismatch | `2024-0X-20` | Month part does not match format |
| Failing to consume full input | `2024-05-20abc` | Trailing suffix outside formatter contract |
| Resolving date | `2023-02-29` | Numeric fields parsed, yet cannot form a valid common-year date |
| Resolving target type | Only `2024-05` present when `LocalDate` requested | Missing day field to build target without a default policy |
| Requiring offset | `2024-05-01T09:30` passed to `OffsetDateTime.parse` | Insufficient offset information |

This explains why `DateTimeParseException` can wrap another `DateTimeException` as its `cause` for semantic errors, while simple lexical errors may have no cause.

### 4.1. `parseUnresolved` does not replace validation

`DateTimeFormatter.parseUnresolved(text, ParsePosition)` mainly performs the **unresolved field reading** phase and returns a `TemporalAccessor` before full date resolution. Hence, `parseUnresolved` succeeding **does not prove a valid `LocalDate`**.

```java
DateTimeFormatter formatter =
    DateTimeFormatter.ofPattern("uuuu-MM-dd");

ParsePosition position = new ParsePosition(0);
TemporalAccessor partial =
    formatter.parseUnresolved("2023-02-29", position);

// Characters can be read; Feb 29, 2023
// is still rejected under STRICT resolution.
```

This snippet requires importing `java.text.ParsePosition`, `java.time.temporal.TemporalAccessor`, and `DateTimeFormatter`. `ParsePosition` also has `getIndex()` and `getErrorIndex()` describing read position; do not confuse their meaning with `DateTimeParseException.getErrorIndex()` across the full resolution pipeline.

Most applications should use `LocalDate.parse(input, formatter)` or `formatter.parse(input, LocalDate::from)` to **actually obtain resolved values**, rather than managing `ParsePosition` manually.

## 5. `ResolverStyle.STRICT`, `SMART`, and `LENIENT`

`ResolverStyle` determines **how parsed fields are resolved**:

- **`STRICT`:** requires values to form an exact valid date-time, e.g., rejects `2023-02-29`.
- **`SMART`:** may adjust certain fields within reasonable bounds; e.g., Feb 29 in a common year clamps to Feb 28.
- **`LENIENT`:** accepts out-of-range values and overflows using calendar arithmetic; e.g., Feb 32 rolls into March.

```java
DateTimeFormatter base =
    DateTimeFormatter.ofPattern("uuuu-MM-dd");

DateTimeFormatter strict =
    base.withResolverStyle(ResolverStyle.STRICT);
DateTimeFormatter smart =
    base.withResolverStyle(ResolverStyle.SMART);
DateTimeFormatter lenient =
    base.withResolverStyle(ResolverStyle.LENIENT);

// SMART: 2023-02-29 -> 2023-02-28
LocalDate adjusted = LocalDate.parse("2023-02-29", smart);

// LENIENT: 2023-02-32 -> 2023-03-04
LocalDate rolled = LocalDate.parse("2023-02-32", lenient);

// STRICT: this line throws DateTimeParseException.
// LocalDate.parse("2023-02-29", strict);
```

Note: `DateTimeFormatter.ofPattern` defaults to `ResolverStyle.SMART` for resolution; many developers assume `"uuuu-MM-dd"` is automatically strict. When validating **birth dates, payment dates, or cutoff dates**, pick `STRICT` explicitly.

### 5.1. `parseStrict()` is not `withResolverStyle(STRICT)`

`DateTimeFormatterBuilder.parseStrict()` and `parseLenient()` configure **strictness in the character-reading phase**, including width/matching rules and how fields are parsed. They **do not replace** `ResolverStyle` in the resolution phase.

```java
DateTimeFormatter formatter = new DateTimeFormatterBuilder()
    .parseStrict()                   // Phase 1: lexical parse
    .appendPattern("uuuu-MM-dd")
    .toFormatter(Locale.ROOT)
    .withResolverStyle(ResolverStyle.STRICT); // Phase 2: resolve
```

This snippet requires importing `DateTimeFormatter`, `DateTimeFormatterBuilder`, `ResolverStyle`, and `Locale`. `parseStrict` is the builder's default lexical state, though writing it explicitly clarifies the two responsibilities. Even if `parseLenient()` is used, calendar validation does not become lenient if the resolver remains `STRICT`.

### 5.2. When are `SMART` or `LENIENT` needed?

Use them only when **the business contract calls for converting/adjusting inputs**; for example, a legacy data tool permitting day overflow to express adding days. If a user enters `"29/02/2023"` in a birth-date form, silently turning it into `"28/02/2023"` alters the data rather than validating what the user entered.

For user inputs with clear constraints, **`STRICT` is usually the better design default**—contrary to the mindset "the easier to parse, the better."

## 6. Easy-to-confuse patterns: `uuuu`, `yyyy`, `YYYY`, `MM`, and `mm`

In `DateTimeFormatter`, pattern letters are **case-sensitive**:

| Pattern | Meaning | Trap |
| --- | --- | --- |
| `u`, `uuuu` | *proleptic year* | Useful for strict ISO dates, including year 0 and negative years |
| `y`, `yyyy` | *year of era* | Strict resolution may require era information |
| `Y`, `YYYY` | *week-based year* by locale | Does not always equal calendar year at year-end/start |
| `M`, `MM` | Month of year | `MM` is not minute |
| `m`, `mm` | Minute of hour | `mm` is not month |
| `d`, `dd` | Day of month | Not day of year |
| `D` | Day of year (Nth day) | Distinct from `d` |
| `H` | Hour 0–23 | Suitable for 24-hour format |
| `h` | Hour 1–12 | Needs `a` (AM/PM) for unambiguous resolution |
| `S` | Nanosecond fraction | Output/parse width depends on number of `S` letters |
| `X`, `XXX` | ISO-style offset | Requires matching pattern/data type |

### 6.1. Why can `yyyy-MM-dd` with `STRICT` fail to parse?

`yyyy` parses **`YEAR_OF_ERA`**; under strict resolution without an era, that value alone is insufficient to resolve to the proleptic year for `LocalDate`. `uuuu` parses **`YEAR`** directly and usually fits complete ISO year–month–day strings better.

```java
DateTimeFormatter correct =
    DateTimeFormatter.ofPattern("uuuu-MM-dd")
        .withResolverStyle(ResolverStyle.STRICT);

// Parses cleanly:
LocalDate day = LocalDate.parse("2024-02-29", correct);

// Fails under STRICT if no era is provided:
DateTimeFormatter yearOfEra =
    DateTimeFormatter.ofPattern("yyyy-MM-dd")
        .withResolverStyle(ResolverStyle.STRICT);
// LocalDate.parse("2024-02-29", yearOfEra);
```

This is a snippet: the final call is intentionally commented so the sample compiles and runs cleanly. `yyyy` **is not legacy**; it fits applications genuinely modeling era-based years. For everyday strict ISO dates, pick `uuuu` for clarity.

### 6.2. `YYYY-MM-dd` is not "current year"

`Y` is **week-based-year** and week rules also depend on locale/`WeekFields`. At the start/end of a year, week-year can differ from calendar year; pairing `YYYY` with `MM-dd` is an error-prone pattern design. If the contract is ISO date `2024-12-31`, use `uuuu-MM-dd` or `DateTimeFormatter.ISO_LOCAL_DATE`, never `YYYY`.

### 6.3. Prefer built-in formatters when the contract is ISO

`DateTimeFormatter.ISO_LOCAL_DATE`, `ISO_LOCAL_DATE_TIME`, `ISO_OFFSET_DATE_TIME`, and `ISO_INSTANT` already define standard formats cleanly. Do not write custom patterns unnecessarily simply out of unfamiliarity with the built-ins.

```java
LocalDate date = LocalDate.parse("2024-05-20");
LocalDateTime time = LocalDateTime.parse("2024-05-20T09:30:00");
OffsetDateTime offset = OffsetDateTime.parse(
    "2024-05-20T09:30:00+07:00");
Instant event = Instant.parse("2024-05-20T02:30:00Z");
```

If an input has no offset, do not append `Z` and call it valid UTC parsing: that is a **semantic data interpretation** requiring an explicit contract.

## 7. Parsing dates vs. times, offsets, time zones, and partial date types

### 7.1. Pick the type matching the information level

| String | Appropriate type | Reason |
| --- | --- | --- |
| `2024` | `Year` | Year only |
| `2024-05` | `YearMonth` | Year-month only |
| `--02-29` | `MonthDay` | Recurring month-day |
| `2024-05-20` | `LocalDate` | Complete date |
| `09:30:00` | `LocalTime` | Wall-clock time only |
| `2024-05-20T09:30:00` | `LocalDateTime` | Date+time without offset |
| `2024-05-20T09:30:00+07:00` | `OffsetDateTime` | Date+time with offset |
| `2024-05-20T02:30:00Z` | `Instant` | UTC instant |
| `2024-05-20T09:30+07:00[Asia/Ho_Chi_Minh]` | `ZonedDateTime` | Has region identifier |

"Unable to obtain LocalDate from TemporalAccessor" errors can stem from the formatter parsing several fields yet **lacking enough fields** to construct `LocalDate`. If the input genuinely represents a monthly period, the result should be `YearMonth` rather than forcing a synthetic default day.

### 7.2. If business rules require defaulting a day, declare it explicitly

When you truly intend to default `"2024-05"` to **the first day of the month**:

```java
DateTimeFormatter monthWithDefaultDay =
    new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM")
        .parseDefaulting(ChronoField.DAY_OF_MONTH, 1)
        .toFormatter(Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate firstDay = LocalDate.parse(
    "2024-05", monthWithDefaultDay);
// 2024-05-01
```

This is a **domain rule added by the programmer**, not a claim that `"2024-05"` inherently carries day `01`. Requires importing `ChronoField` from `java.time.temporal`, `Locale`, and the formatter classes. Do not silently inject defaults if the system needs to preserve exact "year-month only" semantics.

### 7.3. Offset is semantic data, not merely an optional suffix

`OffsetDateTime.parse("2024-05-20T09:30:00+07:00")` determines an `Instant`. `LocalDateTime.parse("2024-05-20T09:30:00")` **does not** determine an instant, because it has no zone/offset. If an API requires an absolute timestamp, a failure due to missing offset signals that the client must send complete data—do not "patch" it with `ZoneId.systemDefault()`.

If data carries a region `[Europe/Paris]`, use `ZonedDateTime` and pick the matching formatter/contract; current offset differs from storing future time-zone policy.

## 8. `Locale`, month names, and upper/lowercase

`DateTimeFormatter.ofPattern("dd MMM uuuu", Locale.ENGLISH)` parses abbreviated English month strings. `Locale` is part of **interpreting words**, not only choosing display language.

```java
DateTimeFormatter english =
    DateTimeFormatter.ofPattern(
        "dd MMM uuuu", Locale.ENGLISH)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate parsed = LocalDate.parse(
    "05 May 2024", english);
// 2024-05-05
```

Never rely on the default locale when an API contract must be reproducible across servers. If users enter month names in another language, pass the right locale or use numeric ISO formats for machine exchange.

### 8.1. `parseCaseInsensitive()` allows case variation in text

When a contract states month names are case-insensitive:

```java
DateTimeFormatter ignoreCase =
    new DateTimeFormatterBuilder()
        .parseCaseInsensitive()
        .appendPattern("dd MMM uuuu")
        .toFormatter(Locale.ENGLISH)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate day = LocalDate.parse("05 mAy 2024", ignoreCase);
// 2024-05-05
```

`parseCaseInsensitive` controls text matching in the lexical phase. It **does not** make month 13 valid and does not replace strict resolution. Nor does `parseCaseInsensitive` turn Vietnamese words into English month names; language is determined by `Locale` and the formatter definition.

### 8.2. Digits and separators follow conventions too

`DateTimeFormatter` works with `DecimalStyle`, locale, and digit characters; it does not automatically trim spaces or convert arbitrary numeral systems in every case. For machine inputs, specify `uuuu-MM-dd` clearly and constrain length and separators. For human inputs, any documented normalization step must **preserve the original input as needed for error reporting** and not drop data before validation.

## 9. Safe error handling at data ingestion boundaries

A clean parsing layer separates two levels of responsibility:

- **Technical level:** the formatter returns `LocalDate` or throws `DateTimeParseException`; the exception holds input, error index, message, and cause.
- **Product level:** the API returns a **stable error code** and helpful guidance, e.g., `INVALID_DATE` / "Date must follow YYYY-MM-DD and exist on the calendar."

Example:

```java
static LocalDate parseUserDate(String raw) {
    DateTimeFormatter strict = DateTimeFormatter
        .ofPattern("uuuu-MM-dd", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

    try {
        return LocalDate.parse(raw, strict);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException(
            "Date must be in valid year-month-day format", ex);
    }
}
```

This is a **method snippet** requiring imports for `LocalDate`, `DateTimeFormatter`, `ResolverStyle`, `Locale`, and `DateTimeParseException`. Web applications can map this intentional `IllegalArgumentException` to HTTP 400 or a domain error code per framework conventions. Do not turn every `IllegalArgumentException` everywhere into "invalid input": distinguish error origins by layer.

### 9.1. Do not log `getParsedString()` raw by default

Date-time strings can be accompanied by booking codes, personal data, or sensitive fields in the same input. `getMessage()` can echo the input. Therefore:

- To end users: return field name and valid format guidance.
- To technical logs: prefer **error code**, index, formatter ID, and safely designed correlation/request ID; log raw input only redacted when permitted.
- Avoid stack traces and full request bodies in responses.
- Bound input length before parsing to prevent log bloat and abnormal string processing.
- Never ship full `getParsedString()` values to third-party analytics without an appropriate privacy policy.

### 9.2. Highlighting errors at `errorIndex` only when helpful

If an app renders a date-time input box, it can highlight near `getErrorIndex()`. That is not mandatory. For nonexistent dates (Feb 29 in a common year), explaining the issue at the field level is usually clearer than placing a cursor at index 0.

When slicing strings:

```java
int error = ex.getErrorIndex();
String parsed = ex.getParsedString();

boolean inBounds = error >= 0 && error <= parsed.length();
// Only use index in UI after bounds checking and accounting for UTF-16.
```

This is a snippet inside a `catch (DateTimeParseException ex)` block, not a standalone program. Bounds checking matters because the end of the string can signify **missing data**; never call `charAt(length)`. If the UI counts code points/graphemes, map the index accordingly.

## 10. Complete, verifiable Java program

This code uses **Java 8 APIs only**, independent of current clock time or default time zone. It demonstrates:

1. Successful ISO date parsing.
2. Character error and trailing suffix, reading `getErrorIndex()` and `getParsedString()`.
3. Invalid date rejected by `STRICT`, whereas `SMART` and `LENIENT` behave per contract.
4. Difference between `yyyy` and `uuuu` under `STRICT` resolution.
5. Locale-aware parsing with case-insensitive month names.
6. Parsing `YearMonth`, `MonthDay`, and offset timestamps.
7. `parseDefaulting` used **intentionally**.
8. Catching input errors at the boundary and returning a stable code instead of technical messages.

Save as **`DateTimeParseDiagnosticsDemo.java`**:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.MonthDay;
import java.time.OffsetDateTime;
import java.time.YearMonth;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.time.temporal.ChronoField;
import java.util.Locale;

public class DateTimeParseDiagnosticsDemo {
    private static final DateTimeFormatter STRICT_DATE =
        DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    private static String safeParse(String input) {
        try {
            return LocalDate.parse(input, STRICT_DATE).toString();
        } catch (DateTimeParseException ex) {
            return "INVALID_DATE";
        }
    }

    public static void main(String[] args) {
        System.out.println("ISO valid: "
            + LocalDate.parse("2024-02-29"));

        String invalidChar = "2024-0X-20";
        try {
            LocalDate.parse(invalidChar, STRICT_DATE);
        } catch (DateTimeParseException ex) {
            System.out.println("Invalid character index: "
                + ex.getErrorIndex());
            System.out.println("Original input preserved: "
                + invalidChar.equals(ex.getParsedString()));
        }

        String trailing = "2024-05-20XYZ";
        try {
            LocalDate.parse(trailing, STRICT_DATE);
        } catch (DateTimeParseException ex) {
            System.out.println("Trailing index: "
                + ex.getErrorIndex());
        }

        try {
            LocalDate.parse("2023-02-29", STRICT_DATE);
        } catch (DateTimeParseException ex) {
            System.out.println("Strict leap date rejected: true");
            System.out.println("Semantic error index available: "
                + (ex.getErrorIndex() >= 0));
        }

        DateTimeFormatter base =
            DateTimeFormatter.ofPattern("uuuu-MM-dd");
        System.out.println("Smart adjusted: " + LocalDate.parse(
            "2023-02-29",
            base.withResolverStyle(ResolverStyle.SMART)));
        System.out.println("Lenient rolled: " + LocalDate.parse(
            "2023-02-32",
            base.withResolverStyle(ResolverStyle.LENIENT)));

        DateTimeFormatter yearOfEra =
            DateTimeFormatter.ofPattern("yyyy-MM-dd")
                .withResolverStyle(ResolverStyle.STRICT);
        boolean yearOfEraFailed = false;
        try {
            LocalDate.parse("2024-02-29", yearOfEra);
        } catch (DateTimeParseException ex) {
            yearOfEraFailed = true;
        }
        System.out.println("yyyy strict rejected: "
            + yearOfEraFailed);
        System.out.println("uuuu strict accepted: "
            + LocalDate.parse("2024-02-29", STRICT_DATE));

        DateTimeFormatter insensitive =
            new DateTimeFormatterBuilder()
                .parseCaseInsensitive()
                .appendPattern("dd MMM uuuu")
                .toFormatter(Locale.ENGLISH)
                .withResolverStyle(ResolverStyle.STRICT);
        System.out.println("English month case ignored: "
            + LocalDate.parse("05 mAy 2024", insensitive));

        System.out.println("YearMonth parsed: "
            + YearMonth.parse("2024-05"));
        System.out.println("MonthDay parsed: "
            + MonthDay.parse("--02-29"));

        DateTimeFormatter monthWithDefaultDay =
            new DateTimeFormatterBuilder()
                .appendPattern("uuuu-MM")
                .parseDefaulting(ChronoField.DAY_OF_MONTH, 1)
                .toFormatter(Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);
        System.out.println("Explicit default day: "
            + LocalDate.parse("2024-05", monthWithDefaultDay));

        OffsetDateTime offset = OffsetDateTime.parse(
            "2024-05-20T09:30:00+07:00");
        Instant actualInstant = offset.toInstant();
        System.out.println("Offset to instant: "
            + actualInstant);

        System.out.println("Safe invalid result: "
            + safeParse("2024-02-30"));
        System.out.println("Safe valid result: "
            + safeParse("2024-02-29"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 DateTimeParseDiagnosticsDemo.java
java DateTimeParseDiagnosticsDemo
```

**Exact stdout:**

```text
ISO valid: 2024-02-29
Invalid character index: 5
Original input preserved: true
Trailing index: 10
Strict leap date rejected: true
Semantic error index available: true
Smart adjusted: 2023-02-28
Lenient rolled: 2023-03-04
yyyy strict rejected: true
uuuu strict accepted: 2024-02-29
English month case ignored: 2024-05-05
YearMonth parsed: 2024-05
MonthDay parsed: --02-29
Explicit default day: 2024-05-01
Offset to instant: 2024-05-20T02:30:00Z
Safe invalid result: INVALID_DATE
Safe valid result: 2024-02-29
```

### 10.1. Reading meaningful outputs

- Input `"2024-0X-20"` causes the parser to report the start index of the mismatched month segment; the code reads the index directly from the exception. The program also confirms `getParsedString()` preserves the parsed input.
- When trailing `XYZ` follows a valid date, the parser detects unconsumed trailing text starting at index `10` (0-based).
- `STRICT` rejects `2023-02-29`. This article does not claim the semantic exception points specifically to `29`, only checking that a diagnostic index is present.
- `SMART` converts 2023-02-29 to 2023-02-28; `LENIENT` rolls 2023-02-32 to 2023-03-04. This demonstrates how "permissiveness" **can alter data**.
- `yyyy` under strict mode lacks an era to resolve `LocalDate` in the example formatter, while `uuuu` strict accepts the valid leap day.
- `parseCaseInsensitive()` allows reading `mAy` via the English month table without relaxing calendar date validation.
- `parseDefaulting` intentionally fills day `1` for `2024-05`; apply only when specified by business rules.
- An offset timestamp determines an instant. `safeParse` demonstrates **not forwarding raw exception messages and inputs externally**.

## 11. Test the right failure mode instead of verbatim `getMessage()`

Tests should verify:

1. **Exception type:** invalid inputs throw `DateTimeParseException`.
2. **Success value:** parsed date/time matches the expected value.
3. **Diagnostic details:** `getParsedString()` reflects the attempted input; `getErrorIndex()` is a valid index in the test context.
4. **Resolver rules:** nonexistent dates are rejected by strict mode; smart/lenient are only accepted if business rules want them.
5. **No silent conversions:** formatters use explicit locale, zone, and offset.
6. **API error messages:** error codes and user explanations do not depend on JDK-generated `getMessage()`.
7. **Round-trips:** `formatter.format(parsedValue)` produces the canonical format; parsing back yields the same value within supported range.

Avoid writing tests like:

```java
// Fragile if JDK wording changes:
// assertEquals("Text '...' could not be parsed ...", ex.getMessage());
```

Asserting verbatim messages rarely proves parser correctness and couples tests to JDK wording. Asserting exact text makes sense only for messages **your application constructs itself**.

### 11.1. Input test matrix to cover

| Category | Sample input | Expectation with `STRICT_DATE` |
| --- | --- | --- |
| Valid date | `2024-02-29` | Parses to `LocalDate` |
| Non-leap year | `2023-02-29` | `DateTimeParseException` |
| Out-of-range month | `2024-13-01` | `DateTimeParseException` |
| Day 0 | `2024-02-00` | `DateTimeParseException` |
| Day 31 in April | `2024-04-31` | `DateTimeParseException` |
| Wrong separator | `2024/05/20` | `DateTimeParseException` |
| Missing leading zero on month | `2024-5-20` | `DateTimeParseException` |
| Trailing suffix | `2024-05-20XYZ` | `DateTimeParseException` |
| Time present for `LocalDate` | `2024-05-20T09:30` | `DateTimeParseException` |
| Empty string | `""` | `DateTimeParseException` |
| Null string | `null` | Usually `NullPointerException` for `parse`; validate null separately |
| Very large/out-of-range year | Year exceeding `LocalDate` range | `DateTimeParseException` or related error, depending on phase |
| Other numerals/locale | Digits/locale outside contract | Fails if unsupported by formatter |
| Leading/trailing spaces | `" 2024-05-20 "` | Not trimmed unless specified by app |

This table lists **cases to include in a test suite**, not advice to build a "super-flexible parser" accepting all variations. Accepting whitespace, two-digit years, or multiple locales requires explicit contracts and tests.

### 11.2. Use `parseBest` only when truly supporting multiple forms

`DateTimeFormatter.parseBest` tries multiple `TemporalQuery` instances to pick an appropriate result type, requiring proper formatter design and query ordering. It is not a way to "parse any non-standard date-time without errors." If an API accepts both date-only and date-time, create **two explicit parse paths** per published formats, or one formatter with optional sections and `parseBest` backed by full tests.

Do not catch `DateTimeParseException` and try dozens of random formatters as a default strategy: ambiguous dates like `03/04/2024` can be interpreted differently between two countries.

## 12. `DateTimeException`, `DateTimeParseException`, and related errors

| Scenario | Common exception | Handling meaning |
| --- | --- | --- |
| Unable to parse input with formatter | `DateTimeParseException` | Input violates syntax/fields/resolver/target type |
| Creating nonexistent date directly, e.g., `LocalDate.of(2023, 2, 29)` | `DateTimeException` | Invalid date arguments, not necessarily a text parse error |
| Invalid pattern in `ofPattern` | `IllegalArgumentException` | Configuration/coding bug, do not blame user input |
| Querying field unsupported by temporal | `UnsupportedTemporalTypeException` (a `DateTimeException`) | Wrong operation/type, distinct from syntax error |
| `null` input in non-null API | `NullPointerException` | Validate input parameters separately |
| Formatter cannot print temporal missing fields | `DateTimeException` | Format/query error, not necessarily a parse exception |

When handling user input only, **catching `DateTimeParseException` specifically** is clean and controlled. Do not catch `RuntimeException` broadly and return "invalid date," as that hides programming bugs like `NullPointerException`, driver errors, or formatter misconfigurations.

If classifying invalid data **constructed directly from fields** (not strings), handle `DateTimeException` in a shared validation layer with clear provenance. Never treat every `DateTimeException` as a text formatting error.

### 12.1. `getCause()` and nested exception layers

When the parser reads fields yet fails to resolve the date, `getCause()` can hold the error from constructing the date (e.g., day out of month range). When parsing fails on a separator, the cause can be `null`. Safe handling:

```java
try {
    return LocalDate.parse(input, formatter);
} catch (DateTimeParseException ex) {
    Throwable cause = ex.getCause();
    // Classify/log cause safely;
    // do not assume cause is always non-null or expose stack traces.
    throw new InvalidDateInputException("INVALID_DATE", ex);
}
```

This is an **architectural snippet** requiring an application-defined `InvalidDateInputException`, `input`/`formatter` variables, and a method returning `LocalDate`. It is not standalone; the runnable section in Section 10 uses `IllegalArgumentException`/error codes for simplicity.

### 12.2. Never fall back from a parse error to "today's date"

`LocalDate.now()` is the current date according to a clock/time zone; it has no relationship to an invalid input string. Substituting it for user input can corrupt billing schedules, birth dates, and audit trails. Only use a fallback if **the domain contract explicitly specifies that default** and users understand the decision.

## 13. Designing endpoints/APIs for structured error details

If an API expects an ISO date:

```json
{
  "invoiceDate": "2024-05-20"
}
```

A reference error response:

```json
{
  "error": "INVALID_DATE",
  "field": "invoiceDate",
  "message": "Invalid date. Please enter in year-month-day format.",
  "expectedFormat": "uuuu-MM-dd"
}
```

This is an **application-designed contract example**, not JSON generated automatically by `DateTimeParseException`. Do not include `errorIndex` in every response blindly, as a technical index may not help users fix semantic errors; for UIs with caret highlighting, attach an index **only after bounds checking**.

### 13.1. Where should the handling layer live?

A clean processing flow:

```text
Request JSON / form / CSV
         |
         v
Check null / length / data type
         |
         v
Explicitly configured formatter
(uuuu-MM-dd, STRICT, locale/zone if needed)
         |
   +-----+------------------+
   |                        |
Parses to LocalDate       DateTimeParseException
   |                        |
   v                        v
Business processing       Map to INVALID_DATE
                             |
                             v
                       HTTP 400 / field error
                       (omit raw input / stack trace)
```

With JSON, a framework may wrap parse errors into its own binding/deserialization exception. That does not change `DateTimeParseException` semantics in `java.time`, though the endpoint layer must know where it sits in the exception chain to map errors accurately.

### 13.2. Keep date parse errors separate from business logic errors

`2024-05-20` can parse completely validly yet still be rejected because:

- Orders cannot be placed on holidays.
- Payment date falls outside the accounting period.
- End date is earlier than start date.
- The user lacks permission to edit a closed period.

These reasons are **not `DateTimeParseException`**. Return distinct business error codes such as `OUTSIDE_BILLING_PERIOD` or `END_BEFORE_START`. Separating them helps the frontend give accurate instructions, improves metrics, and eases debugging.

## 14. Performance, thread safety, and large-scale processing

### 14.1. `DateTimeFormatter` is immutable and thread-safe

Modern Java formatters like `DateTimeFormatter` are **immutable** and can be reused across threads. When parsing the same format repeatedly, declare a `static final DateTimeFormatter`:

```java
private static final DateTimeFormatter STRICT_ISO =
    DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);
```

This is a class field snippet. There is no need to rebuild the formatter on every parse or add synchronization. `DateTimeFormatterBuilder` is a **configuration builder**; once `toFormatter` creates the formatter, share the resulting formatter, never a mutable builder being modified as thread-safe.

### 14.2. Bound input length before parsing

An endpoint accepting only `uuuu-MM-dd` should normally reject strings millions of characters long. Checking length per contract prevents wasted processing and log-bloat risks. Because ISO years can exceed four digits if a domain supports them, design length limits **per domain** rather than hardcoding length `10` mechanically for all date cases.

Do not try to optimize by replacing date resolution entirely with a hand-written regex; a basic character regex does not know the actual days in February or leap years.

### 14.3. Separate input normalization from validation

If an application chooses to allow `" 2024-05-20 "` by trimming, document that explicitly, parse the trimmed string, and preserve its relation to original input for accurate error reporting. If whitespace is disallowed, strict parsing should reject it. If converting full-width digits or localized month names, write round-trip tests and avoid silently dropping data.

### 14.4. Structured error collection in batch processing

When reading a 1,000-line CSV file, a date error may need to be **recorded per line** rather than aborting the whole import. A record might contain:

```text
line=17, column=invoiceDate, code=INVALID_DATE,
errorIndex=5, expectedFormat=uuuu-MM-dd
```

This is an illustrative error record. For sensitive data, avoid storing the entire raw date column unnecessarily. To preserve consistency, define the "import all valid rows" vs. "all-or-nothing" policy in the business layer; `DateTimeParseException` itself is not a transaction manager.

## 15. Common mistakes and fixes

### 15.1. Catching `DateTimeException` and treating every error as bad user date input

Formatter construction errors or business errors might not be input parse failures. **Fix:** catch `DateTimeParseException` specifically at the text ingestion layer and handle code/config bugs separately.

### 15.2. Reading `getErrorIndex` as "the exact wrong month/day column"

Resolution errors can report the start of the string even when the logical fault lies later. **Fix:** treat the index as diagnostic metadata, not sole proof of which business field failed.

### 15.3. Using `yyyy` instead of `uuuu` in strict ISO parsing

`yyyy` is year-of-era and can lack era information under strict resolution. **Fix:** use `uuuu-MM-dd` or `ISO_LOCAL_DATE` when the contract is ISO proleptic year.

### 15.4. Using `YYYY-MM-dd` to write calendar years

`YYYY` is locale-dependent week-based-year, which can shift years around year-end. **Fix:** use `uuuu`/`y` semantically; avoid `Y` unless modeling week-years.

### 15.5. Relying on default `ofPattern` for strict validation

Formatters from `ofPattern` default to `SMART` in the resolution phase. **Fix:** call `withResolverStyle(ResolverStyle.STRICT)` when exact dates are required.

### 15.6. Confusing `parseStrict` with resolver `STRICT`

`parseStrict` governs lexical text reading, not calendar resolution. **Fix:** configure both explicitly when needed, especially with `DateTimeFormatterBuilder`.

### 15.7. Slicing strings to strip trailing text

Input `2024-05-20XYZ` gets treated as `2024-05-20` if you blindly slice 10 characters. **Fix:** accept only full-string matches per contract or define a format with explicit suffixes.

### 15.8. Logging `getMessage()` and `getParsedString()` raw

Both can contain input and sensitive data. **Fix:** log controlled metadata, mask/redact, bound lengths, and never leak stack traces in responses.

### 15.9. Letting the default locale govern month names

`05 May 2024` is an English month name. **Fix:** pass `Locale.ENGLISH` or use numeric ISO, rather than expecting every server to share the same locale.

### 15.10. Injecting a day into `YearMonth` strings

`2024-05` has no day. **Fix:** return `YearMonth` when appropriate; only use `parseDefaulting(DAY_OF_MONTH, 1)` if the contract defines day `01`.

### 15.11. Attaching UTC arbitrarily to `LocalDateTime`

A zoneless local string does not determine an instant. **Fix:** use `LocalDateTime` or require offset/`ZoneId` per domain rather than attaching UTC or system default arbitrarily.

### 15.12. Testing only valid strings

Unit tests must include month 13, day 0, Apr 31, non-leap Feb 29, trailing strings, missing fields, other locales, `null`, and oversized inputs. **Fix:** test syntax, resolution, and error mapping.

### 15.13. Asserting exact `getMessage()` text

JDK-generated messages are diagnostics, not a stable UI contract. **Fix:** assert exception type, values, index where appropriate, and application-defined error codes.

## 16. Self-check questions (with answers)

**Q1.** Is `DateTimeParseException` checked or unchecked?  
**Answer:** Unchecked; it extends `DateTimeException`, which is under `RuntimeException`.

**Q2.** What are its two specialized getters?  
**Answer:** `getParsedString()` and `getErrorIndex()`, in addition to inherited `getMessage()`/`getCause()`.

**Q3.** Why can `"2023-02-29"` pass character parsing yet still fail?  
**Answer:** Year, month, and day match the numeric syntax, yet cannot resolve into a valid `LocalDate` because 2023 is not a leap year.

**Q4.** How does `withResolverStyle(STRICT)` differ from `parseStrict()`?  
**Answer:** `STRICT` applies in the calendar field resolution phase; `parseStrict()` configures lexical parsing strictness in the builder.

**Q5.** If a formatter uses `SMART` on `2023-02-29`, what can happen?  
**Answer:** The date is adjusted to `2023-02-28`, which is inappropriate if the domain must reject invalid user inputs.

**Q6.** Do `yyyy` and `uuuu` have the same meaning in a pattern?  
**Answer:** No. `yyyy` is year-of-era; `uuuu` is proleptic year. Strict ISO dates typically use `uuuu`.

**Q7.** Should `getMessage()` be returned verbatim in JSON error responses?  
**Answer:** No, because it is a technical message and may contain the raw input string.

**Q8.** Does `getErrorIndex() == 0` guarantee "the first character is wrong"?  
**Answer:** No. Resolution failures can report index 0 even when the logical conflict lies in another field.

**Q9.** Does input `2024-05` fit `YearMonth` or `LocalDate` better?  
**Answer:** `YearMonth` if only year and month are present. To obtain `LocalDate`, an intentional default day must be defined.

**Q10.** Why shouldn't you trim trailing suffixes from malformed strings?  
**Answer:** It destroys the ability to detect extra/out-of-contract data and can silently discard offsets, times, or critical data.

**Q11.** Can `DateTimeFormatter` be shared across threads?  
**Answer:** Yes, the formatter is immutable and thread-safe; the configuration builder should not be mutated concurrently.

**Q12.** Which type should a parser produce for `2024-05-20T09:30+07:00`?  
**Answer:** `OffsetDateTime` if the contract preserves offset; convert to `Instant` if an absolute point in time is desired.

**Q13.** Can a failed parse string contain sensitive data?  
**Answer:** Yes. Therefore, never log `getParsedString()` indiscriminately or leak raw input in error messages.

**Q14.** If `null` is passed to `LocalDate.parse`, will you definitely receive `DateTimeParseException`?  
**Answer:** No. The API requires non-null text and throws `NullPointerException`; validate `null` separately first.

**Q15.** Should parse errors be caught and replaced with `LocalDate.now()`?  
**Answer:** No, unless the domain contract truly specifies that fallback and users are aware of it.

## 17. Official references

The following APIs belong to `java.time`/`java.time.format` since Java 8 and remain maintained in modern Java:

- [`DateTimeParseException` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeParseException.html): `getParsedString()` and `getErrorIndex()` getters, constructors, and inheritance hierarchy.
- [`DateTimeFormatter` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html): two parse/resolve phases, `parse(CharSequence)`, `parseUnresolved`, ISO standard formatters, and return types.
- [`DateTimeFormatterBuilder` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html): `parseStrict`, `parseLenient`, `parseCaseInsensitive`, `parseDefaulting`.
- [`ResolverStyle` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/ResolverStyle.html): `STRICT`/`SMART`/`LENIENT` and handling nonexistent dates.
- [`LocalDate` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html): `parse`, `of`, and leap-year rules.
- [`OffsetDateTime` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/OffsetDateTime.html): offset inputs and `toInstant()` conversion.
- [`YearMonth` and `MonthDay` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/YearMonth.html): partial-precision types without forcing into `LocalDate` when fields are missing.
