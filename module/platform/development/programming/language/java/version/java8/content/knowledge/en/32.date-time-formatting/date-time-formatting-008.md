# `parse`, `parseBest`, and Querying Results in Java `DateTimeFormatter`

In Java 8 and current Java releases, `java.time.format.DateTimeFormatter` provides APIs for **formatting** and **parsing date-time strings**. Three operations that are frequently confused are:

- `formatter.parse(text)`: parses a string into a resolved `TemporalAccessor`, not yet a concrete `LocalDate`, `LocalDateTime`, or `ZonedDateTime`.
- `formatter.parse(text, query)`: parses and applies a `TemporalQuery<T>` to obtain a result of exact type `T`; for example, `LocalDate::from`, `LocalDateTime::from`, `YearMonth::from`.
- `formatter.parseBest(text, q1, q2, ...)`: parses a format that may contain **optional fields**, tries the queries **in the order passed**, and returns the first compatible object; the method's return type is `TemporalAccessor`.

After parsing, `TemporalQueries` lets you query date, time, offset, zone, or chronology. A query can return `null` if the queried data is absent; that **does not mean the parsed string had an error**.

This lesson explains all three parsing approaches, queries and return types, optional sections in patterns, `parseBest` precedence order, the difference between `ZoneId` and `ZoneOffset`, `ResolverStyle`, data errors, and practical testing techniques. Every API used remains current today.

## 1. Processing flow from text to result

`DateTimeFormatter` essentially performs **two phases**:

1. **Structural parse:** reads letters and digits according to the pattern/formatter, extracting fields like `YEAR`, `MONTH_OF_YEAR`, `DAY_OF_MONTH`, `HOUR_OF_DAY`, `OFFSET_SECONDS`, and zone.
2. **Field resolution:** validates and combines values into a valid date/time per chronology and `ResolverStyle`. For example, 2024-02-29 is valid, whereas 2024-02-30 does not exist under `STRICT` checking.

Example:

~~~text
Input:      2024-02-29 10:15
Pattern:    uuuu-MM-dd HH:mm
Raw fields: year=2024, month=2, day=29, hour=10, minute=15
Resolve:    valid leap date, time 10:15
Obtained:   LocalDate and LocalTime
Absent:     ZoneId/UTC offset/Instant
~~~

**Successful parsing does not guarantee the result has enough data for every target type.** The string `2024-02` can validly match pattern `uuuu-MM` to form a `YearMonth`, yet lacks enough data for a `LocalDate`. A string with local time but missing offset or zone does not by itself identify a unique `Instant`.

### 1.1. What does each output type require?

| Desired type | Required information | Use case |
|---|---|---|
| `YearMonth` | Year and month | Accounting month, billing cycle |
| `LocalDate` | Complete date | Birth date or event date |
| `LocalTime` | Hour/minute and time fields sufficient to resolve | Opening hours |
| `LocalDateTime` | Date and time without requiring a zone | Wall-clock schedule |
| `OffsetDateTime` | Date-time and offset | Timestamp with `+07:00` |
| `ZonedDateTime` | Date-time with appropriate `ZoneId`/offset | Regional display and scheduling |
| `Instant` | A defined point on the UTC timeline | Event timestamp, logs |
| `TemporalAccessor` | Fields after parse/resolve | Field inspection, flexible querying |

A `TemporalAccessor` is not a "most complete date-time value"; it is an **interface for accessing temporal information**. Define the output contract before selecting a `parse` overload.

## 2. `parse(CharSequence)`: obtaining a `TemporalAccessor`

Example:

~~~java
DateTimeFormatter fmt = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm")
        .withResolverStyle(ResolverStyle.STRICT);

TemporalAccessor parsed = fmt.parse("2024-02-29 10:15");
~~~

This snippet is inside a method and requires `java.time.format.*` and `java.time.temporal.*`.

`fmt.parse(text)` requires the **entire text** to match the format, returning a resolved `TemporalAccessor`. It **does not** promise to return a concrete class such as `LocalDateTime`. If you need a target object, use a query.

~~~java
LocalDate date = parsed.query(TemporalQueries.localDate());
LocalTime time = parsed.query(TemporalQueries.localTime());
ZoneOffset offset = parsed.query(TemporalQueries.offset());

// date = 2024-02-29
// time = 10:15
// offset = null
~~~

Receiving `null` for `offset` in this example **conforms to the contract** because neither the pattern nor the input supplied an offset. It is not a parse failure. Never treat `null` as UTC unless the application has an explicit policy stating so.

### 2.1. Reading a `ChronoField`

~~~java
int day = parsed.get(ChronoField.DAY_OF_MONTH); // 29
boolean hasOffset = parsed.isSupported(
        ChronoField.OFFSET_SECONDS); // false
~~~

`get(field)` retrieves an `int` value if the field is supported. If unsupported, Java throws `UnsupportedTemporalTypeException`. `getLong(field)` suits fields with a `long` range, and `isSupported(field)` checks support beforehand.

When you need **a complete date**, prefer `TemporalQueries.localDate()` or `LocalDate.from(parsed)` instead of manually assembling day/month/year from individual fields, since resolution/chronology can determine the final meaning.

### 2.2. Text with trailing characters

~~~java
fmt.parse("2024-02-29 10:15");       // Valid.
fmt.parse("2024-02-29 10:15 extra"); // DateTimeParseException.
~~~

The second line is a **counter-example**, not a program running sequentially with the line above. `parse(text)` does not silently drop unmatched trailing text. This is critical when accepting date-times from APIs, config files, or user forms.

Overloads accepting `ParsePosition` can perform partial parsing, but require manually checking the index, unlike standard full-string parsing.

## 3. `parse(text, query)`: typed result

The generic overload is:

~~~java
T value = formatter.parse(text, temporalQuery);
~~~

Typical queries are method references to `from(TemporalAccessor)` on the target type.

~~~java
LocalDateTime value = fmt.parse(
        "2024-02-29 10:15",
        LocalDateTime::from);
// 2024-02-29T10:15
~~~

These two ways of parsing a date yield the same result:

~~~java
LocalDate a = LocalDate.parse(
        "2024-02-29", DateTimeFormatter.ISO_LOCAL_DATE);

LocalDate b = DateTimeFormatter.ISO_LOCAL_DATE.parse(
        "2024-02-29", LocalDate::from);
~~~

If the target is **definitely** `LocalDate`, `LocalDate.parse` is usually clearer. If selecting among multiple types or reading complex query fields, use `DateTimeFormatter`.

### 3.1. Difference between optional query and mandatory `from` type

Two ways to ask for a date serve different goals:

~~~java
LocalDate optional = parsed.query(TemporalQueries.localDate());
LocalDate required = LocalDate.from(parsed);
~~~

`TemporalQueries.localDate()` **returns `null`** when there is not a complete date; `LocalDate.from(parsed)` **throws `DateTimeException`** if a date cannot be created. Choose the mandatory form when the schema requires a full date; choose the null-tolerant query when the date is an optional field.

Example `uuuu-MM`:

~~~java
DateTimeFormatter ym = DateTimeFormatter.ofPattern("uuuu-MM");
YearMonth month = ym.parse("2024-02", YearMonth::from);
// 2024-02

// ym.parse("2024-02", LocalDate::from); // Missing day.
~~~

Do not "fix" the failure by injecting day 1 if the application needs to know whether the user actually supplied a day.

### 3.2. Queries do not replace business validation

Even after parsing succeeds and produces a `LocalDate`, that date might fall outside the product's supported range. After parsing a `LocalDateTime`, it might be a nonexistent or repeated hour in a DST zone. After parsing an `OffsetDateTime`, the system still might not know the geographic region name needed for future schedules.

Separate **syntactic and calendar validity** from **business-policy compliance**; never equate successful parsing with satisfying every requirement.

## 4. `parseBest`: optional formats, multiple output types

`DateTimeFormatter.parseBest(text, query1, query2, ...)` tries the queries **in order**. The first query that succeeds determines the result object. Official documentation recommends placing **more complete types before minimal types**.

A pattern permitting date-only or date with time:

~~~java
DateTimeFormatter flexible = DateTimeFormatter
        .ofPattern("uuuu-MM-dd['T'HH:mm]")
        .withResolverStyle(ResolverStyle.STRICT);

TemporalAccessor dayOnly = flexible.parseBest(
        "2024-02-29",
        LocalDateTime::from, LocalDate::from);

TemporalAccessor withTime = flexible.parseBest(
        "2024-02-29T10:15",
        LocalDateTime::from, LocalDate::from);
~~~

Results:

~~~text
dayOnly -> LocalDate: 2024-02-29
withTime -> LocalDateTime: 2024-02-29T10:15
~~~

Why?

- For a date-only string, `LocalDateTime::from` fails due to missing time; `LocalDate::from` succeeds.
- For a date-and-time string, `LocalDateTime::from` succeeds immediately, so Java does not try the second query.
- If you wrote `LocalDate::from` first, it would **succeed first and discard the time information** even when the text contained a time.

### 4.1. Query ordering table

| Input | Query order | Result |
|---|---|---|
| `2024-02-29` | `LocalDateTime::from` then `LocalDate::from` | `LocalDate` |
| `2024-02-29T10:15` | `LocalDateTime::from` then `LocalDate::from` | `LocalDateTime` |
| `2024-02-29T10:15` | `LocalDate::from` then `LocalDateTime::from` | `LocalDate`, time lost |
| Date-time and zone ID | `ZonedDateTime::from` then `LocalDateTime::from` | `ZonedDateTime` when zone sufficient |
| Date-time without zone | `ZonedDateTime::from` then `LocalDateTime::from` | `LocalDateTime` when no zone override |

**Constraint:** `parseBest` requires at least **two queries**. For a single query, use `parse(text, query)`, not `parseBest`. Queries passed to `parseBest` must return types implementing `TemporalAccessor`.

### 4.2. Checking the type of the result

~~~java
TemporalAccessor best = flexible.parseBest(
        input, LocalDateTime::from, LocalDate::from);

if (best instanceof LocalDateTime dateTime) {
    // Has both date and time.
} else if (best instanceof LocalDate date) {
    // Has date, no time yet.
} else {
    throw new IllegalStateException("Unexpected parse result");
}
~~~

This is a **Java 17+ snippet**; `flexible` and `input` must be declared earlier. Java 8 also supports `instanceof`, though without pattern matching in the condition, requiring a cast inside the branch after the type check.

Do not blindly cast `(ZonedDateTime) best` when input might only be `LocalDateTime`. `parseBest` returns `TemporalAccessor` precisely because it has **multiple possible result types**.

### 4.3. `parseBest` does not ignore invalid text

If the formatter does not match the text or no query can construct a usable temporal, `parseBest` fails per contract, typically throwing `DateTimeParseException`. It does not match a leading prefix and drop leftover characters; never treat it as a "blindly accept anything" parser.

## 5. Optional sections in `DateTimeFormatter` patterns

The `[ ... ]` pattern marks an **optional** segment:

~~~java
DateTimeFormatter flexible =
        DateTimeFormatter.ofPattern("uuuu-MM-dd['T'HH:mm]");
~~~

Where:

- `uuuu-MM-dd` is the mandatory date.
- `[ ... ]` is the optional segment.
- `'T'` is enclosed in single quotes because it is a **literal character**, not a pattern field.
- Data can be `2024-02-29` or `2024-02-29T10:15`.

Do not confuse **optional** with **default**. When `HH:mm` is absent, the formatter **does not invent `00:00`** for `LocalDateTime`. To supply defaults, `DateTimeFormatterBuilder.parseDefaulting` can be used intentionally, yet unapproved defaults should not be filled in silently.

### 5.1. Optional `ZoneId`

~~~java
DateTimeFormatter optionalZone = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm[ VV]")
        .withResolverStyle(ResolverStyle.STRICT);

TemporalAccessor local = optionalZone.parseBest(
        "2024-02-29 10:15",
        ZonedDateTime::from, LocalDateTime::from);

TemporalAccessor zoned = optionalZone.parseBest(
        "2024-02-29 10:15 Asia/Ho_Chi_Minh",
        ZonedDateTime::from, LocalDateTime::from);
~~~

`VV` is the pattern for **zone ID**. The space sits inside the optional section so a zoneless string does not require a trailing space.

In the first case, `local` is `LocalDateTime`; in the second, `zoned` is `ZonedDateTime` carrying `Asia/Ho_Chi_Minh`. Do not infer the user's time zone from the server's location when the input string lacks a zone.

### 5.2. Notes on pattern letters

| Pattern code | Meaning | Example |
|---|---|---|
| `u` / `uuuu` | Proleptic year | `2024` |
| `y` / `yyyy` | Year-of-era | `2024` in an era |
| `M` / `MM` | Numeric month | `02` |
| `d` / `dd` | Day of month | `29` |
| `H` / `HH` | Hour 0–23 | `10` |
| `m` / `mm` | Minute | `15` |
| `s` / `ss` | Second | `30` |
| `VV` | Zone ID | `Asia/Ho_Chi_Minh` |
| `XXX` | ISO-style offset | `+07:00` or `Z` |
| `[ ... ]` | Optional section | With or without time |
| `'T'` | Literal `T` character | Separates date and time |

With `ResolverStyle.STRICT`, typically use `uuuu` instead of `yyyy` for ordinary ISO years: `yyyy` is **year-of-era** and may need era information to resolve into `LocalDate`. Do not casually treat `u` and `y` as completely interchangeable.

## 6. `TemporalQueries`: querying parsed attributes

`TemporalAccessor.query(TemporalQuery<R>)` returns a value of type `R`. `TemporalQueries` provides common queries:

| Query | Return type | Meaning |
|---|---|---|
| `localDate()` | `LocalDate` or `null` | Is there a complete date? |
| `localTime()` | `LocalTime` or `null` | Is there a resolved time? |
| `offset()` | `ZoneOffset` or `null` | Is there a UTC offset? |
| `zoneId()` | `ZoneId` or `null` | Is there a `ZoneId` in the strict sense? |
| `zone()` | `ZoneId` or `null` | Is there a zone; if not, falls back to offset |
| `chronology()` | `Chronology` or `null` | Calendar system in use |
| `precision()` | `TemporalUnit` or `null` | Smallest determined unit of precision |

Example:

~~~java
TemporalAccessor parsed = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm")
        .parse("2024-02-29 10:15");

LocalDate day = parsed.query(TemporalQueries.localDate());
LocalTime time = parsed.query(TemporalQueries.localTime());
ZoneOffset offset = parsed.query(TemporalQueries.offset());

// day = 2024-02-29; time = 10:15; offset = null.
~~~

`null` is a normal outcome for optional queries. If an input must contain an offset, **validate** `offset != null` and return an error when missing; do not silently default it to `+00:00`.

### 6.1. `zoneId` differs from `zone`

For an offset-only string:

~~~java
TemporalAccessor value = DateTimeFormatter
        .ISO_OFFSET_DATE_TIME
        .parse("2024-02-29T10:15+07:00");

ZoneId explicitZoneId = value.query(
        TemporalQueries.zoneId()); // null

ZoneId fallbackZone = value.query(
        TemporalQueries.zone());   // +07:00

ZoneOffset offset = value.query(
        TemporalQueries.offset()); // +07:00
~~~

- `zoneId()` is strict: asks for a `ZoneId` at the temporal's semantic level; it **does not treat a standalone offset** as a supplied region.
- `zone()` is more flexible: if no zone ID exists, it uses the offset as a `ZoneId`.
- `offset()` retrieves the exact UTC offset if present.

**An offset is not a region ID.** `+07:00` can apply to many locations and is insufficient to describe the history or future time rules of `Asia/Ho_Chi_Minh`.

### 6.2. Typed queries and reading `ChronoField` do not replace each other

~~~java
boolean hasDay = parsed.isSupported(
        ChronoField.DAY_OF_MONTH);
int day = parsed.get(ChronoField.DAY_OF_MONTH);
~~~

`isSupported` tells whether the field can be read; `get` throws `UnsupportedTemporalTypeException` if the field is absent. Use the typed query `localDate()` when wanting **a complete date**, as the date is assembled from calendar-resolved fields; use `get` only to read individual components where appropriate.

### 6.3. Custom `TemporalQuery`

~~~java
TemporalQuery<Boolean> hasCompleteDateTime = temporal ->
        temporal.query(TemporalQueries.localDate()) != null
                && temporal.query(TemporalQueries.localTime()) != null;

Boolean complete = formatter.parse(
        "2024-02-29 10:15", hasCompleteDateTime);
~~~

This is an illustrative snippet requiring `formatter` with an appropriate pattern and importing `java.time.temporal.*`. When complex rules are needed, a custom query lets you derive results from multiple fields, yet it should have no side effects and never secretly mutate parsed data.

## 7. `parseBest` pitfall with `OffsetDateTime` and `ZonedDateTime`

A very important case:

~~~java
String value = "2024-02-29T10:15+07:00";

TemporalAccessor zonedFirst = DateTimeFormatter.ISO_DATE_TIME
        .parseBest(value,
                ZonedDateTime::from,
                OffsetDateTime::from,
                LocalDateTime::from);

TemporalAccessor offsetFirst = DateTimeFormatter.ISO_DATE_TIME
        .parseBest(value,
                OffsetDateTime::from,
                ZonedDateTime::from,
                LocalDateTime::from);
~~~

Same input, yet the outputs are:

~~~text
zonedFirst: ZonedDateTime
offsetFirst: OffsetDateTime
~~~

**Explanation:** `ZonedDateTime::from` can construct a `ZonedDateTime` using the `ZoneOffset` itself as the zone, **even when no IANA region name is present**. Hence it can succeed before `OffsetDateTime::from`. `parseBest` picks **the first query that succeeds**, without inferring any "automatic preference" from the input text.

To know whether text actually contained a **region `ZoneId`**, use an explicit schema/pattern and check explicitly. Seeing `ZonedDateTime` **does not prove** the user entered `America/New_York` or another region.

### 7.1. Strings containing both offset and region

~~~text
2024-02-29T10:15+07:00[Asia/Ho_Chi_Minh]
~~~

Can be parsed:

~~~java
ZonedDateTime result = DateTimeFormatter
        .ISO_ZONED_DATE_TIME
        .parse(
            "2024-02-29T10:15+07:00[Asia/Ho_Chi_Minh]",
            ZonedDateTime::from);
~~~

Offset and `ZoneId` do not necessarily carry the same level of information. If input contains both yet they disagree with the region's rules on that date, successfully parsing into an instant via the offset should not replace **business consistency checks**. For future appointments, a full region is crucial because DST can change offsets across dates.

## 8. `STRICT`, `SMART`, and `LENIENT` when resolving

`ResolverStyle` determines how parsed fields are converted into a date-time value.

| Mode | Rule | When to use |
|---|---|---|
| `STRICT` | Invalid date/month/hour is rejected strictly | API validation, legal calendar data |
| `SMART` | Certain fields may be adjusted reasonably | UI accepting minor documented adjustments |
| `LENIENT` | Allows out-of-range fields and normalizes them | Intentionally flexible entry |

Example:

~~~java
DateTimeFormatter strict = DateTimeFormatter
        .ofPattern("uuuu-MM-dd")
        .withResolverStyle(ResolverStyle.STRICT);

DateTimeFormatter smart = DateTimeFormatter
        .ofPattern("uuuu-MM-dd")
        .withResolverStyle(ResolverStyle.SMART);

// strict.parse("2024-02-30", LocalDate::from); // Error.
LocalDate corrected = smart.parse(
        "2024-02-30", LocalDate::from);
// 2024-02-29
~~~

February 30 does not exist. `SMART` clamps it to month-end, whereas `STRICT` rejects it. If business rules require users to **actually enter an existing date**, use `STRICT` to avoid silently altering birth dates or contract signing dates.

`DateTimeFormatter.ofPattern(...)` defaults to `SMART`; `DateTimeFormatter.ISO_LOCAL_DATE` is a built-in formatter using `STRICT`. Do not assume every formatter shares the same policy.

### 8.1. Why is `uuuu` usually better than `yyyy` with `STRICT`?

`uuuu` describes **proleptic year**, whereas `yyyy` is **year-of-era**. A `STRICT` pattern with only `yyyy-MM-dd` can lack era information to resolve into `LocalDate` as expected. Use `uuuu-MM-dd` if data uses ordinary ISO years and needs strict parsing.

### 8.2. Parsing does not perform business validation automatically

Beyond valid date-times, applications must still check:
- Allowed date ranges;
- Valid region IDs and offset policies;
- Whether local time falls in a DST gap/overlap;
- Whether users are allowed to omit time/offset;
- Whether the queried result matches the required data type.

`STRICT` only ensures **fields resolve strictly per calendar rules**; it does not replace the full API contract or operating calendar.

## 9. `parseUnresolved` and `ParsePosition`: advanced use only

`DateTimeFormatter.parseUnresolved(text, ParsePosition)` performs only the **raw field parsing** phase, without resolving into a valid date-time. For example, month 0 or day 65 can still appear in unresolved fields if the character structure matches.

Never use it to accept birth dates or ordinary timestamps, because:
- The data may be invalid on the calendar;
- Callers must manage `ParsePosition` and subsequent validation steps themselves;
- The result is not equivalent to a verified `LocalDate`.

### 9.1. Partial parsing vs. full-text parsing

Overloads:

~~~java
formatter.parse(text, parsePosition);
formatter.parseUnresolved(text, parsePosition);
~~~

are **signature examples**, where `parsePosition` is `java.text.ParsePosition`. They may stop before the end of `text`, so when an API requires a complete date-time string, you must check the final parsed index and any trailing text.

Normally, use `parse(text, Type::from)`, `Type.parse(text, formatter)`, or `parseBest`, because they verify the entire string and run resolution.

### 9.2. Parse errors carry diagnostic information

~~~java
try {
    LocalDate.parse(
            "2024-02-30",
            DateTimeFormatter.ISO_LOCAL_DATE);
} catch (DateTimeParseException e) {
    int index = e.getErrorIndex();
    String input = e.getParsedString();
    // Display an appropriate message; avoid logging sensitive input.
}
~~~

`getErrorIndex()` can be `-1` in some cases; do not assume every error points to a single wrong character. When handling user-supplied input, bound input size and protect privacy in logs.

## 10. Specialized queries: `24:00` and leap seconds

`DateTimeFormatter.parsedExcessDays()` returns a `Period` indicating **excess days** when the resolver handles special hour values.

Example of `SMART` handling `24:00` with time-only:

~~~java
DateTimeFormatter time = DateTimeFormatter
        .ofPattern("HH:mm")
        .withResolverStyle(ResolverStyle.SMART);

TemporalAccessor parsed = time.parse("24:00");

LocalTime resolvedTime =
        parsed.query(TemporalQueries.localTime()); // 00:00

Period extra =
        parsed.query(DateTimeFormatter.parsedExcessDays()); // P1D
~~~

Input `24:00` is interpreted as **00:00 of the next day** where `SMART` supports it. Because the string has no date, the query retains `P1D` so callers know a day boundary was crossed. If the text included a full date, the resolver would have added the excess day into the date and `parsedExcessDays` would return `ZERO`.

Do not store `00:00` alone and lose the excess-day information when business logic defines `24:00` as the end of the previous day.

`DateTimeFormatter.parsedLeapSecond()` is a boolean query for parsers supporting leap seconds, especially via `DateTimeFormatterBuilder.appendInstant()`. Not every `HH:mm:ss` pattern accepts second 60. Use the documented formatters if your system genuinely requires leap-second support.

## 11. `Locale` and zone overrides are not merely decorative

`DateTimeFormatter.withLocale(locale)` applies month/weekday name data in the specified language. Example:

~~~java
DateTimeFormatter english = DateTimeFormatter.ofPattern(
        "dd MMM uuuu", java.util.Locale.ENGLISH);

LocalDate date = english.parse(
        "29 Feb 2024", LocalDate::from);
~~~

With patterns containing `MMM`, relying on the server's default locale can cause inputs to fail when deployed to another environment. Set locale explicitly if a protocol or UX requires a specific language.

### 11.1. `withZone` can inject a zone into the result

~~~java
DateTimeFormatter configured = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm")
        .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

`withZone` returns a new formatter with an **override zone**. When parsing a zoneless string, the override can supply a `ZoneId` to the result. Consequently, `parsed.query(TemporalQueries.zoneId()) != null` **does not prove the user entered a zone**. To know whether the zone came from text or configuration, retain input context or separate formatters/schemas.

Do not treat a zoneless `LocalDateTime` as an `Instant`. If an application accepts local times without a region, define an explicit zone policy and handle DST when resolving actual moments.

### 11.2. Prefer ISO formatters for inter-system communication

- `ISO_LOCAL_DATE`: ISO date.
- `ISO_LOCAL_DATE_TIME`: local date and time, no offset.
- `ISO_OFFSET_DATE_TIME`: date and time with offset.
- `ISO_ZONED_DATE_TIME`: date and time with zone when present.
- `ISO_INSTANT`: UTC `Instant`.

Do not manually `split` strings and re-implement leap years, offsets, or DST when the JDK already provides `DateTimeFormatter` with clear contracts.

## 12. Standalone Java program and verified stdout

Save **`ParseQueriesDemo.java`**, compile on **JDK 17+**; the code uses only current Java APIs. The program demonstrates plain and typed parsing, querying date/time/offset, `parseBest` with optional date/time/zone, query-order effects, strict/smart, trailing characters, and `24:00`.

~~~java
import java.time.*;
import java.time.format.*;
import java.time.temporal.*;

public class ParseQueriesDemo {
    public static void main(String[] args) {
        DateTimeFormatter exact = DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm")
                .withResolverStyle(ResolverStyle.STRICT);

        String input = "2024-02-29 10:15";
        LocalDateTime direct = exact.parse(input, LocalDateTime::from);
        TemporalAccessor parsed = exact.parse(input);
        System.out.println("Typed parse: " + direct);
        System.out.println("Query date: " + parsed.query(TemporalQueries.localDate()));
        System.out.println("Query time: " + parsed.query(TemporalQueries.localTime()));
        System.out.println("Query offset: " + parsed.query(TemporalQueries.offset()));
        System.out.println("Day field: " + parsed.get(ChronoField.DAY_OF_MONTH));

        DateTimeFormatter flexible = DateTimeFormatter
                .ofPattern("uuuu-MM-dd['T'HH:mm]")
                .withResolverStyle(ResolverStyle.STRICT);

        TemporalAccessor dateOnly = flexible.parseBest(
                "2024-02-29",
                LocalDateTime::from, LocalDate::from);
        TemporalAccessor dateTime = flexible.parseBest(
                "2024-02-29T10:15",
                LocalDateTime::from, LocalDate::from);
        System.out.println("Best date: " + dateOnly.getClass().getSimpleName()
                + " " + dateOnly);
        System.out.println("Best date-time: " + dateTime.getClass().getSimpleName()
                + " " + dateTime);

        DateTimeFormatter zoneOptional = DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm[ VV]")
                .withResolverStyle(ResolverStyle.STRICT);
        TemporalAccessor local = zoneOptional.parseBest(
                "2024-02-29 10:15",
                ZonedDateTime::from, LocalDateTime::from);
        TemporalAccessor zoned = zoneOptional.parseBest(
                "2024-02-29 10:15 Asia/Ho_Chi_Minh",
                ZonedDateTime::from, LocalDateTime::from);
        System.out.println("Best local: " + local.getClass().getSimpleName());
        System.out.println("Best zoned: " + zoned);
        System.out.println("Zone query: " + zoned.query(TemporalQueries.zoneId()));

        String withOffset = "2024-02-29T10:15+07:00";
        TemporalAccessor firstZoned = DateTimeFormatter.ISO_DATE_TIME
                .parseBest(withOffset, ZonedDateTime::from,
                        OffsetDateTime::from, LocalDateTime::from);
        TemporalAccessor firstOffset = DateTimeFormatter.ISO_DATE_TIME
                .parseBest(withOffset, OffsetDateTime::from,
                        ZonedDateTime::from, LocalDateTime::from);
        System.out.println("Offset-first type: "
                + firstOffset.getClass().getSimpleName());
        System.out.println("Zone-first type: "
                + firstZoned.getClass().getSimpleName());

        TemporalAccessor offsetParsed =
                DateTimeFormatter.ISO_OFFSET_DATE_TIME.parse(withOffset);
        System.out.println("Strict zoneId query: "
                + offsetParsed.query(TemporalQueries.zoneId()));
        System.out.println("Fallback zone query: "
                + offsetParsed.query(TemporalQueries.zone()));
        System.out.println("Offset query: "
                + offsetParsed.query(TemporalQueries.offset()));

        DateTimeFormatter smart = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .withResolverStyle(ResolverStyle.SMART);
        System.out.println("SMART Feb30: "
                + smart.parse("2024-02-30", LocalDate::from));

        try {
            DateTimeFormatter.ISO_LOCAL_DATE
                    .parse("2024-02-30", LocalDate::from);
        } catch (DateTimeParseException expected) {
            System.out.println("STRICT invalid date rejected");
        }
        try {
            exact.parse("2024-02-29 10:15 extra", LocalDateTime::from);
        } catch (DateTimeParseException expected) {
            System.out.println("Trailing text rejected");
        }

        DateTimeFormatter endOfDay = DateTimeFormatter
                .ofPattern("HH:mm")
                .withResolverStyle(ResolverStyle.SMART);
        TemporalAccessor midnight = endOfDay.parse("24:00");
        System.out.println("24:00 resolved time: "
                + midnight.query(TemporalQueries.localTime()));
        System.out.println("24:00 excess days: "
                + midnight.query(DateTimeFormatter.parsedExcessDays()));
    }
}
~~~

Run command:

~~~bash
javac -encoding UTF-8 ParseQueriesDemo.java
java ParseQueriesDemo
~~~

Stdout verified by running Java:

~~~text
Typed parse: 2024-02-29T10:15
Query date: 2024-02-29
Query time: 10:15
Query offset: null
Day field: 29
Best date: LocalDate 2024-02-29
Best date-time: LocalDateTime 2024-02-29T10:15
Best local: LocalDateTime
Best zoned: 2024-02-29T10:15+07:00[Asia/Ho_Chi_Minh]
Zone query: Asia/Ho_Chi_Minh
Offset-first type: OffsetDateTime
Zone-first type: ZonedDateTime
Strict zoneId query: null
Fallback zone query: +07:00
Offset query: +07:00
SMART Feb30: 2024-02-29
STRICT invalid date rejected
Trailing text rejected
24:00 resolved time: 00:00
24:00 excess days: P1D
~~~

### 12.1. Reading the output

- `Query offset: null`: date-time parsed cleanly, yet the input lacked an offset.
- `Best date: LocalDate` and `Best date-time: LocalDateTime`: formatter permits optional time, with the richer query tried first.
- `Best zoned` prints the region `Asia/Ho_Chi_Minh`, showing the zone field was present in the input.
- `Zone-first type: ZonedDateTime` in the offset-only case **does not mean the input had an IANA region**; an offset can also serve as `ZoneId`.
- `Strict zoneId query: null` and `Fallback zone query: +07:00` are both valid results on the same offset-containing string.
- `SMART Feb30: 2024-02-29`: if an application must reject nonexistent dates, choose `STRICT`.
- `Trailing text rejected`: full-text parsing rejects extra text.
- `24:00 resolved time: 00:00` with `24:00 excess days: P1D` preserves the rollover into the next day.

Current machine time is omitted from the example so results are reproducible. The program does not depend on whether the machine's default time zone is UTC or some local zone.

## 13. Choosing the API by use case

### 13.1. Birth date / contract signing date

Input has only an ISO date:

~~~java
LocalDate birthDate = LocalDate.parse(
        input, DateTimeFormatter.ISO_LOCAL_DATE);
~~~

Requires `STRICT`, rejects unexpected times or zones, and can check age/date ranges after parsing. `parseBest` brings no benefit when the schema accepts only one type.

### 13.2. Date or date-time filter

Input can be:

~~~text
2024-02-29
2024-02-29T10:15
~~~

Use an optional pattern and `parseBest` with `LocalDateTime::from` before `LocalDate::from`. Then branch: a date may represent **the whole day** in the customer's region, whereas date-time is a wall-clock moment needing further interpretation if it lacks a zone.

Do not automatically take start-of-day UTC to convert a local date into an instant unless business rules specify it.

### 13.3. Timestamp API between microservices

If the contract mandates an offset:

~~~java
OffsetDateTime timestamp = OffsetDateTime.parse(
        input, DateTimeFormatter.ISO_OFFSET_DATE_TIME);
~~~

If an absolute instant is needed, use `Instant.parse` with `ISO_INSTANT` or convert the validated offset timestamp via `toInstant()`. Avoid parsing as `LocalDateTime` and discarding the offset.

### 13.4. Event schedule with time zones

Input may consist of `LocalDateTime` and a zone ID like `America/New_York`. Store the explicit `ZoneId` so DST rules apply when computing instants. If input only contains `-05:00`, it does not fully represent New York rules across seasons.

If the time falls in a DST gap/overlap, define a selection or rejection policy. Parsing into `ZonedDateTime` does not make that business issue disappear automatically.

## 14. Testing and edge cases

| Test case | What to verify |
|---|---|
| Leap day 2024-02-29 with `STRICT` | Accepted |
| Date 2024-02-30 with `STRICT` | `DateTimeParseException` |
| Date 2024-02-30 with `SMART` | Adjusted to month-end |
| Input with year-month only | `YearMonth` valid, `LocalDate` missing field |
| Input with date only | `parseBest` picks `LocalDate` |
| Input with date and time | `parseBest` picks `LocalDateTime` when prioritized first |
| Swapping query order | Can produce a different type for identical text |
| `parseBest` with only one query | `IllegalArgumentException` |
| Offset-only input without region | `zoneId()` is `null`, `zone()` falls back to offset |
| Querying an absent field | Optional query returns `null` or `get(field)` throws |
| Input with trailing text | `parse(text)` fails |
| Input with zone override on formatter | Do not infer zone was present in text |
| `SMART` `24:00` without date | `00:00` and excess `P1D` |
| Input with localized month name | Set `Locale` explicitly |
| `parseUnresolved` month 0 / day 65 | Do not treat as resolved valid data |
| `LocalDateTime` in a DST zone | Needs zone and gap/overlap policy |
| Excessively long or ambiguous input | Validate length, format, and target type |

### 14.1. Test values, do not depend on internal classes

~~~java
LocalDateTime expected =
        LocalDateTime.of(2024, 2, 29, 10, 15);

LocalDateTime actual = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm")
        .withResolverStyle(ResolverStyle.STRICT)
        .parse("2024-02-29 10:15", LocalDateTime::from);

if (!expected.equals(actual)) {
    throw new AssertionError("Wrong parsed value");
}
~~~

When using `formatter.parse(text)`, the implementation can return an internal class with no stable public API name; never assert `getClass().getName()` on raw parsed results. With `parseBest`, check `instanceof` against the public classes passed in the queries and compare values.

### 14.2. Environment-independent tests

- Fix input dates/times; never use `now()` when asserting exact output.
- For month names, specify `Locale` explicitly.
- When testing zones, choose an explicit `ZoneId` instead of `systemDefault()`.
- For strict data, set `ResolverStyle.STRICT`.
- When parsing fails, assert the exception type and recorded status; do not lock tests to verbatim English JDK messages.

## 15. Common mistakes to avoid

**1. Assuming `parse(text)` returns `LocalDate`.** It returns `TemporalAccessor`; use `parse(text, LocalDate::from)` when needing a date.

**2. Casting `TemporalAccessor` to the desired type.** Raw parsed objects are not guaranteed to be that type; use the proper query.

**3. Assuming successful parsing means sufficient data.** `2024-02` is valid for `YearMonth` yet lacks day for `LocalDate`.

**4. Putting the smaller query before the larger query in `parseBest`.** `LocalDate` can match first even when the text includes time.

**5. Treating `parseBest` as an intelligent best-type picker.** It merely tries sequentially in the declared order.

**6. Assuming `ZonedDateTime` always proves a region was in the text.** `ZonedDateTime` can be built from a `ZoneOffset`.

**7. Confusing `zoneId()` and `zone()`.** Query `zone` falls back to offset; `zoneId` does not.

**8. Treating a `null` query result as a parse failure.** `null` can simply indicate an absent optional field.

**9. Calling `get(field)` without checking `isSupported`.** A missing field throws an exception.

**10. Using `SMART` for data requiring `STRICT`.** Nonexistent dates can be adjusted.

**11. Confusing `uuuu` and `yyyy`.** Year-of-era is not proleptic year, especially under `STRICT`.

**12. Assuming optional sections generate defaults.** Missing time does not automatically give `LocalDateTime` `00:00`.

**13. Treating a zoneless `LocalDateTime` as an instant.** Needs `ZoneId` or offset per explicit policy.

**14. Using `parseUnresolved` as validation.** It has not verified date validity.

**15. Using `ParsePosition` while ignoring trailing text.** Partial parsing differs from full parsing.

**16. Ignoring `parsedExcessDays` when accepting `24:00`.** `00:00` may belong to the following day.

**17. Assuming all formatters use the same default `ResolverStyle`.** `ofPattern` uses `SMART`; `ISO_LOCAL_DATE` uses `STRICT`.

**18. Not pinning `Locale`.** Inputs with month names can parse differently across environments.

**19. Confusing formatter zone override with user-supplied zone.** `withZone` can attach a zone to the parse result.

**20. Omitting DST/business-range validation after parsing.** Field-valid date-times may still violate appointment rules.

## 16. Self-practice exercises

1. With formatter `uuuu-MM-dd`, what does `parse("2024-02-29", LocalDate::from)` return?
2. Why does `YearMonth::from` accept `2024-02` while `LocalDate::from` does not?
3. What is the declared return type of `parse(text)`?
4. Compare `TemporalQueries.localDate()` and `LocalDate::from` when the day is missing.
5. Why does query order in `parseBest` matter?
6. Can `parseBest` be called with a single query?
7. Which text forms does pattern `uuuu-MM-dd['T'HH:mm]` allow?
8. Given only `2024-02-29T10:15+07:00`, do we know the IANA region?
9. Why can `ZonedDateTime::from` succeed when the input has only an offset?
10. How do `zoneId()` and `zone()` differ?
11. Which `ResolverStyle` rejects `2024-02-30`?
12. Why is `uuuu` usually better than `yyyy` when strictly parsing ISO years?
13. Which queries retrieve date, time, and offset?
14. Under `SMART`, how is dateless `24:00` resolved?
15. Why shouldn't `parseUnresolved` be used as final validation?
16. What happens when parsing a string with trailing text via `parse(text)`?
17. Why does `withZone(UTC)` prevent us from assuming the user entered UTC based on a zone query?
18. Give a business example where `parseBest` should be used instead of fixed-type parsing.

**Answer hints:** (1) `LocalDate` `2024-02-29`. (2) Missing `DAY_OF_MONTH`. (3) `TemporalAccessor`. (4) Optional query returns `null`; `from` method throws `DateTimeException`. (5) Picks the first succeeding query; fields can be lost. (6) No, at least two queries. (7) Date-only and date with `T HH:mm`. (8) No, only offset is present. (9) `ZoneOffset` can also serve as `ZoneId`. (10) `zone` falls back to offset; `zoneId` is strict. (11) `STRICT`. (12) `uuuu` is proleptic year. (13) `localDate`, `localTime`, `offset`. (14) `LocalTime` `00:00` and excess `P1D`. (15) Fields are not yet resolved. (16) `DateTimeParseException`. (17) The zone may come from the formatter. (18) A field allowing either a date or a date with time.

## Summary

`parse(text)` returns `TemporalAccessor`; `parse(text, query)` returns a typed object; `parseBest` tries **at least two queries in priority order** and is useful when a pattern has optional sections. `TemporalQueries` lets you ask for date/time/offset/zone and can return `null` when absent. `ResolverStyle` governs how data is resolved, so choose `STRICT` when inputs must not be auto-corrected. **Do not confuse offsets with regional `ZoneId`s, do not confuse successful parsing with business validation, and do not use legacy parsers when current `java.time` meets every requirement.**

### Current official documentation

- [Oracle Java SE 26 — DateTimeFormatter: parse, parseBest, parsedExcessDays](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Oracle Java SE 26 — DateTimeFormatterBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html)
- [Oracle Java SE 26 — ResolverStyle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/ResolverStyle.html)
- [Oracle Java SE 26 — TemporalAccessor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAccessor.html)
- [Oracle Java SE 26 — TemporalQuery](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalQuery.html)
- [Oracle Java SE 26 — TemporalQueries](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalQueries.html)
- [Oracle Java SE 26 — ChronoField](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoField.html)
