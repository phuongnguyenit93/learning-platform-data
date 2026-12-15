# `DateTimeFormatterBuilder` and Optional Sections in Java

## 1. Objectives and Problem Statement

In modern Java, `java.time.format.DateTimeFormatter` is the object responsible for **converting date-time values to text (format)** and **parsing text into date-time data (parse)**. When a format is very simple, `DateTimeFormatter.ofPattern("uuuu-MM-dd")` suffices. However, communicating with users, APIs, or legacy data often involves **many optional components**:

- Input may contain **date only**: `2026-04-05`.
- Input may contain **date and time**: `2026-04-05T09:07`.
- It may include **seconds**: `2026-04-05T09:07:05`.
- It may include **fractional seconds**: `2026-04-05T09:07:05.1200`.
- It may have a **UTC offset**: `2026-04-05T09:07+07:00`, or no offset.
- It may include a **regional `ZoneId`** to apply time-zone rules.
- It may require **default values** for fields not entered.

This is where **`DateTimeFormatterBuilder`** shines. The builder lets you append formatting components sequentially, open/close **optional sections** via `optionalStart()`/`optionalEnd()`, append an optional sub-formatter via `appendOptional(...)`, set default fields during parsing via `parseDefaulting(...)`, and configure case sensitivity and validation behavior.

This lesson thoroughly covers the key uses of **"`DateTimeFormatterBuilder` and optional sections"** under **"Date-Time Formatting"**, especially **the difference between absent data and data with value 0**, valid date resolution, nested optionals, offsets, and multi-form parsers. All APIs covered remain supported in modern Java, without relying on `SimpleDateFormat`, `java.util.Date`, or legacy approaches. The complete program uses **Java 17+**.

After this lesson, you will be able to design a formatter supporting multiple date-time forms while still controlling **strictness, output types, and missing data**.

## 2. Concepts that must be distinguished

`DateTimeFormatterBuilder` is a **mutable builder object**; you call methods on the same builder to append rules in order. The result of `toFormatter()` is an **immutable, thread-safe `DateTimeFormatter`**, suitable for reuse across requests/threads.

Picture a structure like this:

```text
DateTimeFormatterBuilder (mutable, assembling rules)
  |
  |-- year-month-day (mandatory)
  |
  |-- [ start optional block
  |      literal 'T' + hour:minute
  |      [ start nested optional block
  |          ':' + second + nanosecond fraction (may be present/absent)
  |      ] end
  |   ] end
  |
  v
toFormatter(Locale.ROOT)
  |
  v
DateTimeFormatter (immutable, thread-safe, used for parse/format)
```

Terminology:

| Term | Meaning |
| --- | --- |
| Printer | Rule that **formats** a field from a `TemporalAccessor` into a string |
| Parser | Rule that **parses** a segment of a string into date-time fields |
| Optional section | A **group of components** that may be absent when parsing, or omitted from output when fields are missing to print |
| Nested optional | An optional group placed inside another optional group |
| Resolver | Step that **resolves/validates** parsed fields into a meaningful date-time, e.g., Feb 29 |
| `TemporalAccessor` | Interface for accessing temporal fields; a parse result can contain date, time, offset, or zone depending on the string |
| `parseBest` | Tries multiple ways to convert a parsed temporal into meaningful types, in the **priority order** provided |

**Crucial point:** "Optional" does not mean "omit any value equal to 0." It depends on **whether the temporal provides the field when formatting**, and on **whether matching text is present when parsing**.

## 3. Key methods of the builder

| Method | Role |
| --- | --- |
| `appendPattern(String)` | Appends a pattern using `DateTimeFormatter` symbols |
| `appendLiteral(char/String)` | Appends a **fixed** character or string |
| `append(DateTimeFormatter)` | Appends an entire sub-formatter as a **mandatory part** |
| `optionalStart()` | Starts an optional group; can be nested |
| `optionalEnd()` | Ends the innermost optional group |
| `appendOptional(DateTimeFormatter)` | Appends **an entire sub-formatter as an optional group** |
| `appendFraction(field, min, max, decimalPoint)` | Prints/parses the fractional part of a field, e.g., nanoseconds |
| `parseDefaulting(field, value)` | Assigns a value to a field **not yet present** during parsing; does not affect formatting |
| `parseCaseInsensitive()` | Switches the parser to case-insensitive text matching |
| `parseCaseSensitive()` | Re-enables case-sensitive matching from that point on |
| `parseStrict()` / `parseLenient()` | Adjusts **character/width matching** during the parse phase |
| `toFormatter(Locale)` | Finalizes the builder and creates an immutable `DateTimeFormatter` with an explicit locale |
| `withResolverStyle(ResolverStyle)` | On the formatter, selects how parsed date-times are **resolved** |

A builder should typically be used to **build once** during class initialization or in a factory, after which the `DateTimeFormatter` instance is shared. Never share a mutable builder while multiple threads continue modifying it.

### 3.1. The builder does not know which result type you want

`DateTimeFormatter.parse(text)` returns a `TemporalAccessor`. A date-only string **cannot become a `LocalDateTime`** without time data or defaulted time; a string with an offset needs a type like `OffsetDateTime` to preserve the offset. You can:

- Call `LocalDate.parse(text, formatter)` if only a date is needed.
- Call `LocalDateTime.parse(text, formatter)` if both date and time are present.
- Call `OffsetDateTime.parse(text, formatter)` if the string already includes the needed offset.
- Call `formatter.parseBest(text, OffsetDateTime::from, LocalDateTime::from)` to branch based on actual data.
- Use `parseDefaulting` if business rules allow filling in missing hour/minute/second fields.

Do not take a string missing an offset and assume UTC just because the eventual goal is an `Instant`. You must have a rule to select `ZoneId`/`ZoneOffset` from a trusted source or business requirement.

## 4. `optionalStart()` and `optionalEnd()`: opening/closing a group

Core syntax:

```java
DateTimeFormatter formatter = new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd")
        .optionalStart()
            .appendLiteral('T')
            .appendPattern("HH:mm")
        .optionalEnd()
        .toFormatter(Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);
```

This is a Java snippet inside a method with `java.time.format.*` and `java.util.Locale` imported. It represents:

```text
uuuu-MM-dd[THH:mm]
```

The square brackets in the diagram mean **the group `T` + `HH:mm` is optional together**. Do not place `T` outside:

```java
// Avoid this if date-only should be accepted:
new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd")
        .appendLiteral('T') // T is mandatory!
        .optionalStart().appendPattern("HH:mm").optionalEnd();
```

This is an **illustrative anti-pattern**. If `'T'` is required even when no time is present, a date-only string will fail to match the parser. When formatting a `LocalDate`, the printer outputs a trailing `T` with no time after it, violating the data contract.

### 4.1. When parsing, an optional group can be completely absent

With the formatter above:

- `2026-04-05` -> parses into a date value.
- `2026-04-05T09:07` -> parses into date + time.
- `2026-04-05T09:` -> **incomplete**; must not be accepted as valid data.

In the third case, the optional parser tries to match and **backtracks** when fields are incomplete. However, the characters `T09:` remain unconsumed relative to the full string, so standard full-text parsing throws `DateTimeParseException`. **Optional does not mean the parser silently ignores an invalid suffix.**

### 4.2. When formatting, an optional group is printed if fields are present

With `LocalDate.of(2026, 4, 5)`, the temporal lacks `HOUR_OF_DAY` and `MINUTE_OF_HOUR`; the time group is omitted, and output has only the date. With a `LocalDateTime` having those fields, the time group is printed. `DateTimeFormatter` does not force you to build two separate formatters for these two objects if the optional structure fits the requirement.

However, whether an optional section prints **does not depend on a field being 0**. `LocalDateTime.of(2026, 4, 5, 9, 7, 0)` has `SECOND_OF_MINUTE` equal to `0` and will still print `:00` if seconds are inside an optional section, because the second field **is present**.

**Key distinction to remember:** a field with value 0 is **present data**; a field unsupported by the `TemporalAccessor` is **nonexistent data**.

## 5. Nested optional groups: date, time, seconds, nanos

Example of a flexible formatter with structure:

```text
Date (mandatory)
└── [T + hour:minute]
    └── [:second + nanosecond fraction]
```

Implementation:

```java
DateTimeFormatter flexible = new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd")
        .optionalStart()
            .appendLiteral('T')
            .appendPattern("HH:mm")
            .optionalStart()
                .appendLiteral(':')
                .appendPattern("ss")
                .appendFraction(ChronoField.NANO_OF_SECOND, 0, 9, true)
            .optionalEnd()
        .optionalEnd()
        .toFormatter(Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);
```

Requires `import java.time.format.*;`, `import java.time.temporal.ChronoField;`, and `import java.util.Locale;`. This formatter parses:

```text
2026-04-05
2026-04-05T09:07
2026-04-05T09:07:05
2026-04-05T09:07:05.1200
```

Because `optionalStart` opens on a **stack**, the `:ss` group can only appear when the outer `T + HH:mm` group is present. Do not create an independent seconds optional outside the hour/minute section unless the format allows `date:ss`.

### 5.1. Why can `:00` appear when formatting even if the input omitted seconds?

Suppose `2026-04-05T09:07` was parsed into a `LocalDateTime`. That type always has a second component, defaulting to 0 when parsing hour/minute. Formatting it back with the formatter above yields:

```text
2026-04-05T09:07:00
```

**This is not a bug.** When formatting, the builder asks the temporal whether it has the second field; `LocalDateTime` **does**. It does not store metadata saying "the user did not type seconds in the original string." Hence the `:ss` section is printed, even though seconds equal 0.

If the requirement is **verbatim reproduction of the original input** (preserving whether seconds were entered), storing `LocalDateTime` alone **lacks enough information**. Store additional precision state/original pattern or keep the validated raw input.

### 5.2. What if seconds or nanos are not provided?

When parsing `HH:mm` into `LocalDateTime`, Java resolves seconds to 0; this differs from `parseDefaulting` used to turn a **date-only** string into `LocalDateTime` in Section 7. When parsing date-only, both hour and minute are missing, so `LocalDateTime.from(...)` cannot be called without defaulting.

## 6. `appendFraction`: optional nanoseconds and precision

Common signature:

```java
builder.appendFraction(
        ChronoField.NANO_OF_SECOND, minWidth, maxWidth, decimalPoint);
```

Parameters:

- `ChronoField.NANO_OF_SECOND`: fractional nanosecond within the second.
- `minWidth`: minimum number of fractional digits to print/parse.
- `maxWidth`: maximum number of fractional digits.
- `decimalPoint=true`: automatically inserts the `DecimalStyle` decimal point when fractional digits are printed; do not add a separate dot yourself.
- `decimalPoint=false`: does not add a decimal point automatically; if a separator is needed, append it properly in the builder.

With `appendFraction(NANO_OF_SECOND, 0, 9, true)` and 120,000,000 nanoseconds:

```java
LocalDateTime t = LocalDateTime.of(
        2026, 4, 5, 9, 7, 5, 120_000_000);
String output = flexible.format(t);
// 2026-04-05T09:07:05.12
```

**Why are the trailing `00` gone?** The formatter prints **just enough digits** within the min/max bounds; trailing zeros in the nanosecond fraction are dropped when not required. When parsed back, `.12` means `120_000_000` nanoseconds, so **the time value is preserved**, even though the displayed string differs from the original `.1200`.

### 6.1. Do not confuse "fractional length" with "rounding"

By `appendFraction`'s contract, when `maxWidth` is less than the temporal's precision, excess digits are **truncated**, **not rounded**. For example, if you only want three millisecond digits, decide whether business rules want **truncation** or **rounding** and handle it explicitly before formatting.

If you use:

```java
.appendFraction(ChronoField.NANO_OF_SECOND, 3, 3, true)
```

then you require **exactly 3 fractional-second digits**. `.1` does not have enough digits for a strict parser. If you want to accept `.1`, `.12`, and `.123`, pick the corresponding min/max range.

### 6.2. When nanoseconds equal 0

With `minWidth=0`, a zero `nano-of-second` produces **no fractional part at all**. With `minWidth=1`, the formatter prints at least one zero digit. This differs from an optional section containing `:ss`: a second value of 0 is still **printed** if the pattern asks for it.

**Do not prepend a dot before `appendFraction`** when `decimalPoint=true` is already set; otherwise, you get double dots or a dangling dot when the fraction is omitted.

## 7. `parseDefaulting`: supplying missing fields during parsing

API form:

```java
DateTimeFormatterBuilder.parseDefaulting(TemporalField field, long value)
```

It **does not format extra data**, but during parsing **immediately injects** a value into the parsed state if that field **is not yet present**. It is especially useful when input has optional date/time parts yet the application always wants a `LocalDateTime`.

Example: date-only interpreted as **00:00:00** under an explicit policy:

```java
DateTimeFormatter defaulted = new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd")
        .optionalStart()
            .appendLiteral('T')
            .appendPattern("HH:mm")
        .optionalEnd()
        .parseDefaulting(ChronoField.HOUR_OF_DAY, 0)
        .parseDefaulting(ChronoField.MINUTE_OF_HOUR, 0)
        .parseDefaulting(ChronoField.SECOND_OF_MINUTE, 0)
        .toFormatter(Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDateTime a = LocalDateTime.parse("2026-04-05", defaulted);
// 2026-04-05T00:00

LocalDateTime b = LocalDateTime.parse("2026-04-05T09:07", defaulted);
// 2026-04-05T09:07
```

Both yield `LocalDateTime` because after parsing, year/month/day/hour/minute/second are all present.

### 7.1. Place `parseDefaulting` after optional sections

Per Oracle documentation, value injection happens **at the point in parsing where it is encountered**, and the injected field is visible to parser elements **after** it. Therefore, place `parseDefaulting` **at the end of the builder**, after any components that could actually parse that field from the string.

If you default `HOUR_OF_DAY=0` too early and the parser later encounters `HH=09`, you can create a value conflict or cause the input to be rejected. `parseDefaulting` does not mean "user values always override defaults regardless of order"; order in the builder matters.

### 7.2. When a field is already present, the default does not overwrite it

If the input is `2026-04-05T09:07`, `HOUR_OF_DAY` already has value 9 and `MINUTE_OF_HOUR` is 7. Defaults for those two fields **do not replace** the parsed values. Only the default of 0 for seconds fills in the missing field.

**Data trap:** Choosing `00:00` as a default is a **business rule**, not a neutral mathematical operation. In trading schedules, a date-only value sometimes means **the entire day** rather than "start of day at 00:00." If a system needs a date range, represent it with `LocalDate` and proper day bounds instead of forcing it into a zoneless 00:00 timestamp.

### 7.3. Defaults must not mask invalid input

`parseDefaulting` only supplies missing fields; it does not fix invalid year/month/day values. `2025-02-29` must still be rejected under `ResolverStyle.STRICT`, even if you defaulted the time to `00:00`.

Never default the `UTC` offset for strings without a zone/offset if the source only recorded local wall-clock time. Doing so alters **timestamp semantics** and causes bugs when comparing events across locations.

## 8. `appendOptional(DateTimeFormatter)`: appending an optional sub-formatter

If you already have a standalone sub-formatter, you do not have to rewrite all its rules inside the parent builder.

Example of a date-time formatter with an **optional** offset:

```java
DateTimeFormatter offsetPart = new DateTimeFormatterBuilder()
        .appendOffsetId()
        .toFormatter();

DateTimeFormatter dateTimeOptionalOffset =
        new DateTimeFormatterBuilder()
            .appendPattern("uuuu-MM-dd'T'HH:mm")
            .appendOptional(offsetPart)
            .toFormatter(Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);
```

`appendOptional(offsetPart)` is effectively equivalent to:

```java
.optionalStart()
    .append(offsetPart)
.optionalEnd()
```

Usage:

```java
TemporalAccessor noOffset = dateTimeOptionalOffset.parseBest(
        "2026-04-05T09:07",
        OffsetDateTime::from,
        LocalDateTime::from);
// A LocalDateTime.

TemporalAccessor withOffset = dateTimeOptionalOffset.parseBest(
        "2026-04-05T09:07+07:00",
        OffsetDateTime::from,
        LocalDateTime::from);
// An OffsetDateTime.
```

With `OffsetDateTime`, you retain the UTC offset; with `LocalDateTime`, a string without an offset remains local date-time. Do not force every string into `OffsetDateTime` by guessing an offset when the source contract does not define a region.

### 8.1. Formatting with and without an offset

```java
OffsetDateTime odt = OffsetDateTime.of(
        2026, 4, 5, 9, 7, 0, 0, ZoneOffset.ofHours(7));

String formattedWith = dateTimeOptionalOffset.format(odt);
// 2026-04-05T09:07+07:00

String formattedWithout = dateTimeOptionalOffset.format(
        LocalDateTime.of(2026, 4, 5, 9, 7));
// 2026-04-05T09:07
```

This is an advantage of optional groups when formatting: if the temporal lacks `OFFSET_SECONDS`, the offset part is omitted. However, for an `OffsetDateTime` with `ZoneOffset.UTC`, the offset **is present** and `appendOffsetId()` prints `Z`—it is not "omitted because the offset equals zero."

### 8.2. Do not use `appendOptional` to "try infinitely many formats"

`appendOptional(formatter)` fits when a portion of **the same string structure** may be absent. It is not a mechanism to auto-detect every ambiguous date-time format.

If a system accepts both `dd/MM/uuuu` and `uuuu-MM-dd`, you may need two explicit formatters and a dispatch/parse layer following explicit rules. Trying to glue two completely unrelated structures together as two independent optionals can cause both to be skipped or only one part to parse with leftover characters.

## 9. Square-bracket patterns vs. builder optionals

`DateTimeFormatter.ofPattern(...)` supports `[` and `]` to express optional sections. Semantically, they correspond to `optionalStart()` and `optionalEnd()` in `DateTimeFormatterBuilder`.

Example:

```java
DateTimeFormatter byPattern = DateTimeFormatter
        .ofPattern("uuuu-MM-dd['T'HH:mm[:ss]]", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);
```

It supports date-only, date + hour:minute, and date + hour:minute:second. Compared with the builder:

```java
DateTimeFormatter byBuilder = new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd")
        .optionalStart()
            .appendLiteral('T')
            .appendPattern("HH:mm")
            .optionalStart()
                .appendLiteral(':')
                .appendPattern("ss")
            .optionalEnd()
        .optionalEnd()
        .toFormatter(Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);
```

**When to use which?**

- Short, readable pattern with few extra requirements -> `ofPattern` with `[...]`.
- Need `parseDefaulting`, `appendOptional` sub-formatters, `appendFraction` with differing min/max, section-scoped case-insensitive parsing, or custom offset/zone parsers -> `DateTimeFormatterBuilder` is clearer and more flexible.

**Technical note:** Every letter in a pattern has a specific meaning. `T` is not a standard pattern letter, so write `'T'` to print/parse a literal `T`. Do not insert unquoted literal letters arbitrarily; they may be reserved as pattern letters across API versions.

## 10. `parseBest`: extracting the richest result type

When a formatter has optionals, parse results can be field-rich or field-poor. A clear approach:

```java
TemporalAccessor parsed = flexible.parseBest(
        input,
        LocalDateTime::from,
        LocalDate::from);
```

If the string has time, `LocalDateTime::from` succeeds; if date-only, `LocalDateTime::from` cannot extract time, so the parser tries `LocalDate::from`.

With offsets:

```java
TemporalAccessor parsed = dateTimeOptionalOffset.parseBest(
        input,
        OffsetDateTime::from,
        LocalDateTime::from);
```

**Query order is critical.** `LocalDateTime.from(OffsetDateTime)` succeeds, because `OffsetDateTime` also contains date and time fields. If you query `LocalDateTime` first, you **accidentally discard the offset**, even when the input actually contained an offset.

Therefore, query **richer result types first**:

```text
OffsetDateTime -> LocalDateTime
ZonedDateTime  -> OffsetDateTime -> LocalDateTime
LocalDateTime  -> LocalDate
```

This ordering diagram is a guideline based on the data structure being parsed; it does not mean every formatter always requires all four types.

### 10.1. Do not assume `TemporalAccessor` is `LocalDateTime`

`formatter.parse(text)` returns a `TemporalAccessor` resolved by the formatter, without promising a specific public concrete class such as `LocalDateTime`. Do not cast blindly:

```java
// Anti-pattern: do not do this.
LocalDateTime x = (LocalDateTime) formatter.parse(text);
```

This is an erroneous example. Use `LocalDateTime.from(parsed)`, `LocalDateTime.parse(text, formatter)`, or `parseBest`.

### 10.2. Checking whether a component is present

When you need to check whether a field is present:

```java
TemporalAccessor fields = formatter.parse(text);

boolean hasOffset = fields.isSupported(ChronoField.OFFSET_SECONDS);
ZoneId zone = fields.query(TemporalQueries.zone());
```

This snippet requires importing `java.time.temporal.*`. `zone` may be `null` when parsed without zone data, and `hasOffset` may be `false`. Understand the difference between an offset and a regional `ZoneId`: `ZoneOffset` is also a `ZoneId`, yet lacks full geographic region rules.

If `parseDefaulting(OFFSET_SECONDS, 0)` was used, the offset field **gets synthesized by default**, so `isSupported` no longer distinguishes whether the input actually contained an offset. To record verbatim presence, capture input metadata or use a separate parser.

## 11. Optional `ZoneId` section in square brackets

If a protocol accepts strings with a **region zone** in square brackets:

```text
2026-04-05T09:07
2026-04-05T09:07[Asia/Ho_Chi_Minh]
```

you can use:

```java
DateTimeFormatter zoned = new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd'T'HH:mm")
        .optionalStart()
            .appendLiteral('[')
            .appendZoneRegionId()
            .appendLiteral(']')
        .optionalEnd()
        .toFormatter(Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);
```

When parsing a form with a region ID:

```java
ZonedDateTime value = ZonedDateTime.parse(
        "2026-04-05T09:07[Asia/Ho_Chi_Minh]", zoned);
// 2026-04-05T09:07+07:00[Asia/Ho_Chi_Minh]
```

When formatting a zoneless `LocalDateTime`, the bracketed part is omitted. When formatting a `ZonedDateTime` with a region `ZoneId`, it can print:

```text
2026-04-05T09:07[Asia/Ho_Chi_Minh]
```

**Choosing the right zone component:**

- `appendZoneRegionId()` expects a region-style `ZoneId`; it is not a general formatter for all offset IDs.
- `appendZoneId()` works with zone IDs or offset IDs per API rules.
- `appendZoneOrOffsetId()` picks the available zone or offset ID suited to the structure.
- `appendOffsetId()` is for **UTC offsets** such as `+07:00` or `Z`.

**Do not equate zone with offset.** `America/New_York` has DST rules, whereas `-05:00` is a fixed offset. When parsing a future appointment, a region zone is usually far more important than snapshotting the current offset.

### 11.1. Gaps and overlaps are not eliminated by optionals

A string with `LocalDateTime` and `ZoneId` can fall into a **DST gap** (nonexistent time) or **overlap** (repeated time). Conversion methods to `ZonedDateTime` have a default resolution policy; for transaction or appointment schedules requiring precision, inspect `ZoneRules.getValidOffsets(localDateTime)` and apply business policy.

An optional zone only indicates **whether the zone string segment is present or absent**, not that every local time is valid/unique in that zone.

## 12. Case-insensitive parsing and localized date-month text

If input data contains English-style month names:

```text
05 Mar 2026
05 mAr 2026
05 MAR 2026
```

the parser can support case variations:

```java
DateTimeFormatter english = new DateTimeFormatterBuilder()
        .parseCaseInsensitive()
        .appendPattern("dd MMM uuuu")
        .toFormatter(Locale.ENGLISH)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate value = LocalDate.parse("05 mAr 2026", english);
// 2026-03-05
```

When formatting the same object, the result in `Locale.ENGLISH` is typically:

```text
05 Mar 2026
```

**`parseCaseInsensitive()` applies to the parser from the point it is enabled onward.** It does not mean formatted output will be lowercase. To re-enable case sensitivity after a section, call `parseCaseSensitive()` at that point.

For data in other languages, select an explicit `Locale` rather than relying on the server's default locale. Case-insensitivity **does not mean** stripping Vietnamese diacritics, translating month names, or accepting arbitrary Unicode equivalents.

### 12.1. Builder defaults and locale

`new DateTimeFormatterBuilder().toFormatter()` uses the **default FORMAT locale**. If an application needs stable logs, files, and APIs across environments, use `toFormatter(Locale.ROOT)` for plain numeric data or an explicit locale for month/weekday text.

Do not hardcode English month names while forgetting to configure `Locale.ENGLISH`. A locale difference can change both output and parsing without any bug in the builder logic.

### 12.2. `parseLenient()` vs. `ResolverStyle.LENIENT`

There are two separate phases:

1. **Lexical parse:** characters, letter case, separators, digit counts... governed by `parseStrict()`/`parseLenient()`.
2. **Resolution:** resolving year/month/day and validating calendar rules; governed by `withResolverStyle(STRICT/SMART/LENIENT)`.

`parseLenient()` is **not equivalent** to `withResolverStyle(ResolverStyle.LENIENT)`. Conversely, `withResolverStyle(STRICT)` does not force every pattern to a single character representation if you enabled lenient lexical parsing.

For critical date-time inputs (bookings, transactions), choose a transparent validation policy. Do not enable lenient modes just to let bad data "slip through."

## 13. `ResolverStyle.STRICT` and `SMART`: non-leap year example

An important detail: a formatter created via `DateTimeFormatterBuilder.toFormatter()` defaults to **`ResolverStyle.SMART`**. `SMART` can adjust certain nonexistent dates to the corresponding month-end.

Example:

```java
DateTimeFormatter smart = new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd")
        .toFormatter(Locale.ROOT);

LocalDate parsed = LocalDate.parse("2025-02-29", smart);
// 2025-02-28 (SMART adjusts automatically)
```

To reject Feb 29 in a non-leap year:

```java
DateTimeFormatter strict =
        smart.withResolverStyle(ResolverStyle.STRICT);

LocalDate.parse("2025-02-29", strict);
// DateTimeParseException
```

In this example, 2025 is not a leap year. **However, `ResolverStyle.SMART` does not turn every out-of-range input into a valid date**; it only adjusts dates in specific cases per the JDK contract.

### 13.1. Why use `uuuu` instead of `yyyy` for `STRICT` parsing?

Patterns:

- `uuuu` -> **proleptic year**, usable with ISO without needing a separate `ERA` field.
- `yyyy` -> **year-of-era**, i.e., year within an era (BCE/CE), which may require `ERA` information to resolve strictly.
- `YYYY` -> **week-based-year**, not a calendar year and can differ around year boundaries.

When parsing an ISO date under `ResolverStyle.STRICT` with `yyyy-MM-dd` and no `ERA`, parsing can fail to resolve to `LocalDate` as expected. Use `uuuu-MM-dd` when inputs are ISO proleptic years.

Do not equate `yyyy` and `uuuu` merely because both print the same digits for modern dates.

## 14. Reading/writing with optionals: key principles

### 14.1. Having optionals does not mean format and parse are verbatim inverses

An input:

```text
2026-04-05T09:07
```

when parsed into `LocalDateTime` and formatted back using a builder with optional seconds, may output:

```text
2026-04-05T09:07:00
```

The two strings differ yet **express the same temporal value**, if policy allows omitting seconds when parsing. For nanos, input `.1200` can format to `.12`. **Do not aim for an "exact raw string round-trip"** unless you preserve metadata about which components and digit widths were originally present.

**The meaningful round-trip for temporal data is usually value equality** via `equals` or comparing required fields/`Instant`.

### 14.2. When should parser and printer be separated?

If parsing must accept multiple flexible forms while output must always follow **one canonical format**, use:

- **Flexible input formatter:** multiple optionals, case-insensitive when needed, but `STRICT` resolution.
- **Canonical output formatter:** a fixed pattern per contract, e.g., `ISO_INSTANT` or the application's JSON/API standard.

Do not force a single formatter to "preserve exactly how the user typed it" when `TemporalAccessor` does not retain that information.

### 14.3. Rejecting missing mandatory data while keeping other parts optional

A field **mandatory by business rule** must sit outside optional sections. For example, if an endpoint always requires `hour:minute` while allowing optional seconds, keep `HH:mm` outside the optional section and wrap only `:ss`. Wrapping the entire time in an optional section would allow date-only strings through, violating the contract.

### 14.4. Optionals do not create automatic "OR business logic"

Two independent optional groups can both be absent simultaneously. If you want **exactly one of two formats to be required**, use validation/dispatch logic outside the parser or design an appropriate grammar. `DateTimeFormatterBuilder` optionals help build partial grammars, not replace all application validation.

## 15. Complete Java 17+ program: nested optionals, defaults, offsets, `STRICT`

The following program tests all core behaviors on fixed data, with assertions and predictable stdout. It uses only `java.time`, with no external libraries.

Create **`FormatterBuilderOptionalDemo.java`**:

```java
import java.time.*;
import java.time.format.*;
import java.time.temporal.*;
import java.util.*;

public class FormatterBuilderOptionalDemo {
    static void check(boolean test, String what) {
        if (!test) {
            throw new AssertionError(what);
        }
    }

    static final DateTimeFormatter FLEX = new DateTimeFormatterBuilder()
            .appendPattern("uuuu-MM-dd")
            .optionalStart()
                .appendLiteral('T')
                .appendPattern("HH:mm")
                .optionalStart()
                    .appendLiteral(':')
                    .appendPattern("ss")
                    .appendFraction(ChronoField.NANO_OF_SECOND,
                            0, 9, true)
                .optionalEnd()
            .optionalEnd()
            .toFormatter(Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    static final DateTimeFormatter DEFAULTED =
            new DateTimeFormatterBuilder()
                .appendPattern("uuuu-MM-dd")
                .optionalStart()
                    .appendLiteral('T')
                    .appendPattern("HH:mm")
                .optionalEnd()
                .parseDefaulting(ChronoField.HOUR_OF_DAY, 0)
                .parseDefaulting(ChronoField.MINUTE_OF_HOUR, 0)
                .parseDefaulting(ChronoField.SECOND_OF_MINUTE, 0)
                .toFormatter(Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

    static final DateTimeFormatter OFFSET =
            new DateTimeFormatterBuilder()
                .appendPattern("uuuu-MM-dd'T'HH:mm")
                .appendOptional(
                    new DateTimeFormatterBuilder()
                        .appendOffsetId()
                        .toFormatter())
                .toFormatter(Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

    static final DateTimeFormatter ENGLISH =
            new DateTimeFormatterBuilder()
                .parseCaseInsensitive()
                .appendPattern("dd MMM uuuu")
                .toFormatter(Locale.ENGLISH)
                .withResolverStyle(ResolverStyle.STRICT);

    public static void main(String[] args) {
        TemporalAccessor d = FLEX.parseBest(
                "2026-04-05",
                LocalDateTime::from, LocalDate::from);
        TemporalAccessor dt = FLEX.parseBest(
                "2026-04-05T09:07",
                LocalDateTime::from, LocalDate::from);
        TemporalAccessor fractional = FLEX.parseBest(
                "2026-04-05T09:07:05.1200",
                LocalDateTime::from, LocalDate::from);

        check(d instanceof LocalDate, "date");
        check(dt instanceof LocalDateTime, "datetime");
        check(LocalDateTime.from(fractional).getNano()
                        == 120_000_000, "nanos");

        System.out.println("dateType=" +
                d.getClass().getSimpleName());
        System.out.println("dateTimeType=" +
                dt.getClass().getSimpleName());
        System.out.println("fractionNano=" +
                LocalDateTime.from(fractional).getNano());

        System.out.println("dateOnlyFormat=" +
                FLEX.format(LocalDate.of(2026, 4, 5)));
        System.out.println("timeFormat=" +
                FLEX.format(LocalDateTime.of(2026, 4, 5, 9, 7)));
        System.out.println("fractionFormat=" + FLEX.format(
                LocalDateTime.of(2026, 4, 5,
                        9, 7, 5, 120_000_000)));

        System.out.println("defaultDateToDateTime=" +
                LocalDateTime.parse("2026-04-05", DEFAULTED));
        System.out.println("defaultWithTime=" +
                LocalDateTime.parse(
                        "2026-04-05T09:07", DEFAULTED));
        System.out.println("defaultDoesNotPrintTime=" +
                DEFAULTED.format(LocalDate.of(2026, 4, 5)));

        TemporalAccessor plain = OFFSET.parseBest(
                "2026-04-05T09:07",
                OffsetDateTime::from, LocalDateTime::from);
        TemporalAccessor tz = OFFSET.parseBest(
                "2026-04-05T09:07+07:00",
                OffsetDateTime::from, LocalDateTime::from);

        check(plain instanceof LocalDateTime
                && tz instanceof OffsetDateTime,
                "optionalOffset");
        System.out.println("offsetAbsentType=" +
                plain.getClass().getSimpleName());
        System.out.println("offsetPresentType=" +
                tz.getClass().getSimpleName());
        System.out.println("offsetPresentInstant=" +
                OffsetDateTime.from(tz).toInstant());
        System.out.println("offsetPresentFormat=" +
                OFFSET.format(OffsetDateTime.from(tz)));
        System.out.println("offsetAbsentFormat=" +
                OFFSET.format(
                        LocalDateTime.of(2026, 4, 5, 9, 7)));

        System.out.println("englishMixedCase=" +
                LocalDate.parse("05 mAr 2026", ENGLISH));
        System.out.println("englishFormat=" +
                ENGLISH.format(LocalDate.of(2026, 3, 5)));

        DateTimeFormatter smart = new DateTimeFormatterBuilder()
                .appendPattern("uuuu-MM-dd")
                .toFormatter(Locale.ROOT);

        System.out.println("smartInvalidDay=" +
                LocalDate.parse("2025-02-29", smart));

        boolean strictRejected = false;
        try {
            LocalDate.parse("2025-02-29",
                    smart.withResolverStyle(
                            ResolverStyle.STRICT));
        } catch (DateTimeParseException ex) {
            strictRejected = true;
        }
        System.out.println("strictInvalidDayRejected=" +
                strictRejected);

        boolean incompleteRejected = false;
        try {
            FLEX.parseBest("2026-04-05T09:",
                    LocalDateTime::from, LocalDate::from);
        } catch (DateTimeParseException ex) {
            incompleteRejected = true;
        }
        System.out.println("partialOptionalRejected=" +
                incompleteRejected);

        boolean invalidHourRejected = false;
        try {
            FLEX.parseBest("2026-04-05T25:07",
                    LocalDateTime::from, LocalDate::from);
        } catch (DateTimeParseException ex) {
            invalidHourRejected = true;
        }
        System.out.println("invalidHourRejected=" +
                invalidHourRejected);

        check(strictRejected && incompleteRejected
                && invalidHourRejected, "errors must reject");
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac FormatterBuilderOptionalDemo.java
java FormatterBuilderOptionalDemo
```

**Exact stdout (verified on modern JDK):**

```text
dateType=LocalDate
dateTimeType=LocalDateTime
fractionNano=120000000
dateOnlyFormat=2026-04-05
timeFormat=2026-04-05T09:07:00
fractionFormat=2026-04-05T09:07:05.12
defaultDateToDateTime=2026-04-05T00:00
defaultWithTime=2026-04-05T09:07
defaultDoesNotPrintTime=2026-04-05
offsetAbsentType=LocalDateTime
offsetPresentType=OffsetDateTime
offsetPresentInstant=2026-04-05T02:07:00Z
offsetPresentFormat=2026-04-05T09:07+07:00
offsetAbsentFormat=2026-04-05T09:07
englishMixedCase=2026-03-05
englishFormat=05 Mar 2026
smartInvalidDay=2025-02-28
strictInvalidDayRejected=true
partialOptionalRejected=true
invalidHourRejected=true
ALL CHECKS PASSED
```

### 15.1. Explanation of results

- **`dateType` / `dateTimeType`:** `parseBest` selects `LocalDate` for date-only and `LocalDateTime` when time is present.
- **`fractionNano`:** text `.1200` parses to `120000000` nanoseconds. When formatted back, the builder drops unneeded trailing zeros, producing `.12`.
- **`timeFormat`:** even though seconds were not passed to `LocalDateTime.of(..., hour, minute)`, the object still has `second=0`, so optional `:ss` prints `:00`. This is the most important rule about optionals **when formatting**.
- **`defaultDateToDateTime`:** `parseDefaulting` creates `00:00` when the input lacks time. `defaultDoesNotPrintTime` proves defaults only apply during **parsing**, not causing `LocalDate` to carry time when formatted.
- **`offsetAbsentType` / `offsetPresentType`:** one formatter handles both an offset-less string and one with an offset, returning different types. `+07:00` converts to `Instant` `02:07Z`.
- **`englishMixedCase`:** `parseCaseInsensitive` permits reading `mAr`; when formatting with `Locale.ENGLISH`, the formatter prints canonical `Mar`.
- **`smartInvalidDay` / `strictInvalidDayRejected`:** default `SMART` adjusts Feb 29, 2025 to Feb 28; `STRICT` rejects it.
- **`partialOptionalRejected`:** suffix `T09:` lacks minutes, and the parser does not silently skip the malformed part.
- **`invalidHourRejected`:** `25:07` is invalid even though the time lies inside an optional section.

## 16. Test matrix when using optionals

| Scenario | Input/temporal | Expectation |
| --- | --- | --- |
| Date-only | `2026-04-05` | Parses to `LocalDate` |
| Date + minute | `2026-04-05T09:07` | Parses to `LocalDateTime` |
| Date + second | `2026-04-05T09:07:05` | Has `second=5` |
| Date + nano | `2026-04-05T09:07:05.1200` | `Nano=120,000,000` |
| Format `LocalDate` with nested optional | `LocalDate.of(2026, 4, 5)` | Only `2026-04-05` |
| Format `LocalDateTime` with `second=0` | `2026-04-05T09:07` | Can print `:00` |
| Default date-only | `2026-04-05` | `00:00` per policy if `parseDefaulting` |
| Default does not overwrite present field | `2026-04-05T09:07` | Keeps `09:07` |
| Optional offset absent | `2026-04-05T09:07` | `LocalDateTime`, not assumed UTC |
| Optional offset present | `2026-04-05T09:07+07:00` | `OffsetDateTime` and right `Instant` |
| Optional zone region | `[Asia/Ho_Chi_Minh]` | Parses region `ZoneId` if grammar supports |
| Mixed-case month name parse | `05 mAr 2026` | `2026-03-05` if case-insensitive enabled |
| `SMART` non-leap date | `2025-02-29` | Can become `2025-02-28` |
| `STRICT` non-leap date | `2025-02-29` | Rejected |
| Opened optional with incomplete input | `2026-04-05T09:` | Must not swallow bad suffix |
| Malformed offset | `+99:00` | Reject, do not fall back to default |
| Mandatory information missing | Date-only string when API requires time | Reject at grammar/business boundary |
| Immutable formatter across threads | Built formatter | Same parse/format rules; never mutate builder |

**Additional test data to include:** leap day Feb 29, month-end dates, `00:00` and `23:59:59`, 1/3/6/9-digit fractions, UTC `Z`, `+07:00`/`-05:00` offsets, `ZoneId` with DST, null, empty strings, and strings with trailing characters.

### 16.1. Test data-type consistency, not just strings

For example, the same formatter can parse `09:07` and format it back as `09:07:00`. A unit test checking `input.equals(output)` will report a false failure. Better to assert `LocalDateTime.from(parsed).equals(expected)` and compare offsets/`Instant` if needed.

Conversely, if an API requires **an exact canonical string**, the unit test should pin the **output** formatter and assert the specific string. The two test styles serve two different purposes.

## 17. Common mistakes when using `DateTimeFormatterBuilder`

### Mistake 1: Placing `'T'` outside the optional section

A date-only formatter is forced to print or parse `'T'` even when no time fields exist. **Fix:** wrap both separator and time fields in the same `optionalStart/optionalEnd`.

### Mistake 2: Thinking optionals automatically hide `:00` or offset `Z`

Zero seconds or zero offset **are still present data** in `LocalDateTime`/`OffsetDateTime`. **Fix:** define a separate canonical output formatter or preserve input metadata if only originally entered components should be printed.

### Mistake 3: Nesting optionals in the wrong order

An optional `:ss` outside `T HH:mm` makes the grammar accept/format unwanted structures. **Fix:** nest by dependency: time before seconds, seconds before fraction.

### Mistake 4: Calling `optionalEnd()` without a matching `optionalStart()`

The builder throws `IllegalStateException`. **Fix:** keep groups balanced and review structure whenever refactoring.

### Mistake 5: Forgetting to close optionals

`toFormatter()` automatically closes any open optionals per contract, yet relying on auto-closing hurts readability and can hide structural bugs. **Fix:** call `optionalEnd()` explicitly for important groups.

### Mistake 6: Using `append(...)` instead of `appendOptional(...)`

The sub-formatter becomes mandatory, causing offset-less date-time parsing to fail or formatting a `LocalDateTime` without an offset to break the contract. **Fix:** use `appendOptional` or wrap `append` in `optionalStart/End`.

### Mistake 7: Placing `parseDefaulting` before real parsing components

The default is injected immediately and can conflict when the field appears later. **Fix:** place at the end and default only fields permitted to be missing.

### Mistake 8: Defaulting UTC for timestamps missing an offset

Turns a local schedule into an ungrounded UTC instant, causing time shifts. **Fix:** retain `LocalDateTime` or get `ZoneId` from business rules and handle DST.

### Mistake 9: Querying `parseBest` in too field-poor an order

If `LocalDateTime` is queried before `OffsetDateTime`, a parsed offset can be lost. **Fix:** try `OffsetDateTime::from` first, then `LocalDateTime::from`.

### Mistake 10: Adding `parseStrict()` while forgetting `ResolverStyle.STRICT`

A date like Feb 29 in a non-leap year can still be adjusted by `SMART` after parsing. **Fix:** understand both phases and pick strict resolution when exact calendar data is needed.

### Mistake 11: Confusing `yyyy` with `uuuu` in strict parsers

Year-of-era differs from proleptic year; missing `ERA` can prevent resolution. **Fix:** use `uuuu` for ISO proleptic years per contract.

### Mistake 12: Adding a literal dot before `appendFraction(..., true)`

Can produce double dots or a dangling separator when no fraction is printed. **Fix:** let `appendFraction` manage the decimal point when `decimalPoint=true`.

### Mistake 13: Treating optional sections as a filter for bad input

The parser can backtrack inside an optional group, yet standard parsing must still consume the entire input. **Fix:** catch `DateTimeParseException` and return a clear validation error rather than dropping invalid suffixes.

### Mistake 14: Relying on the default locale for international APIs

Month names and localized text can differ across servers. **Fix:** use `toFormatter(Locale.ENGLISH)` or `Locale.ROOT` depending on the data.

### Mistake 15: Sharing a mutable builder across threads

The builder is only for construction and is not designed to be a thread-safe formatter. **Fix:** finish building and share the immutable `DateTimeFormatter`.

### Mistake 16: Equating `ZoneId` with offset

A region has DST or historical rules, unlike a fixed offset. **Fix:** preserve the region zone when business logic needs regional wall-clock schedules.

## 18. Practice exercises with solutions

**Exercise 1.** To accept both `2026-04-05` and `2026-04-05T09:07`, where must the `'T'` separator be placed?

**Answer:** Inside the same optional section as `HH:mm`. Wrapping only the time without `'T'` prevents date-only strings from matching the contract.

**Exercise 2.** Why does a `LocalDateTime` with `second=0` still print `:00` when seconds are inside an optional section?

**Answer:** Optional printing checks **whether the temporal provides the field**, not whether its value is non-zero. `LocalDateTime` always provides `SECOND_OF_MINUTE`.

**Exercise 3.** What does `appendFraction(NANO_OF_SECOND, 0, 9, true)` format `120,000,000` nanos as?

**Answer:** `.12`. When parsed back, it carries the exact same `120,000,000` nanos.

**Exercise 4.** To make `LocalDateTime.parse("2026-04-05", formatter)` produce `00:00`, what is needed?

**Answer:** You can place `parseDefaulting(HOUR_OF_DAY, 0)` and `parseDefaulting(MINUTE_OF_HOUR, 0)` after the optional parts; this is a **business policy** for missing time.

**Exercise 5.** Does using `parseDefaulting` cause the formatter to print `T00:00` when formatting a `LocalDate`?

**Answer:** No. `parseDefaulting` has no effect during formatting; `LocalDate` still lacks time fields.

**Exercise 6.** In what order should a formatter with an optional offset invoke `parseBest`?

**Answer:** `OffsetDateTime::from` first, then `LocalDateTime::from`. Querying `LocalDateTime` first can lose the offset.

**Exercise 7.** Under the `SMART` resolver, what can `2025-02-29` produce? And under `STRICT`?

**Answer:** `SMART` with `uuuu-MM-dd` adjusts it to `2025-02-28`; `STRICT` rejects the invalid date.

**Exercise 8.** Does `parseCaseInsensitive()` make the formatter print `mar` instead of `Mar` when formatting?

**Answer:** No. It only controls **matching during parsing**. Output formatting depends on the pattern and `Locale`.

**Exercise 9.** If a date must have mandatory time while seconds are optional, which part should be wrapped?

**Answer:** Keep `uuuu-MM-dd'T'HH:mm` outside optional sections and wrap only `:ss` (plus fraction if needed). Do not wrap `T HH:mm`.

**Exercise 10.** `parseBest` returns a `TemporalAccessor` resolved as `LocalDate` when only a date is present. Is casting `formatter.parse` directly to `LocalDateTime` valid?

**Answer:** No. Use `LocalDate.from`/`LocalDateTime.from`, the target type's `parse` methods, or `parseBest`.

**Exercise 11.** Time is optional, yet the input ends with a truncated `T09:`. Should the date be accepted by ignoring the suffix?

**Answer:** No. Standard parsing must consume the entire input; a truncated suffix causes parsing to fail.

**Exercise 12.** When formatting a `LocalDateTime` of `2026-04-05T09:07:00`, how do you print `2026-04-05T09:07` if the contract forbids printing `:00`?

**Answer:** Do not rely on placing seconds inside an optional section to hide zeros. Pick an **output formatter** whose pattern stops at minutes, or check precision before choosing the formatter; keep in mind this drops non-zero seconds if present.

**Exercise 13.** A formatter has an optional regional `ZoneId`, yet the input has no zone. Should it automatically convert to a UTC `Instant`?

**Answer:** No. A string without zone/offset only defines a local date-time, not an instant. A `ZoneId`/offset from a contract is needed to resolve it.

**Exercise 14.** What happens if `optionalEnd()` is called with no open optional group?

**Answer:** `IllegalStateException` per the builder contract.

## 19. Workflow for designing safe optional formatters

**Step 1 — Write down the grammar explicitly.** For example, accept date-only, date+`HH:mm`, date+`HH:mm:ss` and nanos, with/without offset; specify exactly what may be absent and what is mandatory.

**Step 2 — Choose nested structures.** Anything meaningful only when a parent part is present belongs inside that parent's optional, e.g., fraction inside seconds, seconds inside time.

**Step 3 — Keep separators with their groups.** `'T'` goes with time, `':'` goes with seconds, and `'.'` is managed by `appendFraction` when `decimalPoint=true`.

**Step 4 — Pick parsed output types.** If offset is optional: `OffsetDateTime` before `LocalDateTime`. If time is optional: `LocalDateTime` before `LocalDate`. If zone is needed: design a zone parser and DST policy.

**Step 5 — Decide whether defaults are permitted.** Defaulting date-only to `00:00` is a business rule, not an inference from data. `parseDefaulting` must come after actual parsing elements.

**Step 6 — Configure `STRICT`/`SMART` explicitly.** For critical inputs, consider `withResolverStyle(STRICT)` and use `uuuu` for ISO proleptic years. Do not enable lenient modes casually.

**Step 7 — Choose `Locale`.** English month parsers use `Locale.ENGLISH`; pure numeric ISO data can use `Locale.ROOT`; never let server locale alter the contract.

**Step 8 — Separate canonical output from flexible input.** Do not assume an input parsed with optionals will format back to the exact original text.

**Step 9 — Test all combinations.** With/without time, seconds, fraction, offset, zone; bad separators, bad hours, invalid leap dates, boundary fraction lengths, invalid offsets.

**Step 10 — Finalize the builder and share the formatter.** Store the immutable `DateTimeFormatter` in a `final`/`static` field where appropriate; never share a builder being mutated across threads.

## 20. Production checklist

- [ ] All mandatory fields sit outside optional sections; every separator stays with its associated data.
- [ ] Optionals are nested in true dependency order across date/time/seconds/fraction.
- [ ] Understand optionals **do not hide zero fields**; formatting checks field presence.
- [ ] Chosen `appendFraction` min/max widths and precision/trailing-zero policy.
- [ ] `parseDefaulting` only fills missing fields and appears after parsers that could supply those fields.
- [ ] No arbitrary offset/zone defaults when the original data provides none.
- [ ] `parseBest` tries **richer types first** so offsets/zones are not lost.
- [ ] Never cast `formatter.parse` directly to `LocalDateTime`.
- [ ] Use `withResolverStyle(STRICT)` when `SMART` must not fix invalid dates.
- [ ] Distinguish lexical lenient parsing from lenient resolution.
- [ ] Use `uuuu` properly for proleptic ISO years; never confuse with `yyyy` or `YYYY`.
- [ ] `Locale` is explicitly specified when month/day text is present; output formatters are stable for APIs.
- [ ] Tests cover incomplete inputs/trailing suffixes, invalid leap days, hour 25, invalid offsets.
- [ ] DST policy exists when converting local date-time + regional `ZoneId` into `Instant`.
- [ ] Format–parse tests verify **data values**, rather than requiring raw text to match without storing precision metadata.
- [ ] Never share a mutable builder across threads; share only the immutable `DateTimeFormatter`.

## Official, current documentation

1. [Oracle JDK 25 — DateTimeFormatterBuilder: optionalStart/optionalEnd, appendOptional, parseDefaulting, appendFraction, parseCaseInsensitive, parseStrict, and toFormatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html)
2. [Oracle JDK 25 — DateTimeFormatter: `[...]` patterns, parseBest, resolver styles, parse/format, and Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html)
3. [Oracle JDK 25 — ResolverStyle: STRICT, SMART, LENIENT, and resolving invalid dates](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/ResolverStyle.html)
4. [Oracle JDK 25 — TemporalAccessor: query/isSupported, without assuming a concrete temporal type](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/TemporalAccessor.html)
5. [Oracle JDK 25 — ChronoField: NANO_OF_SECOND and OFFSET_SECONDS](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/ChronoField.html)
6. [Oracle JDK 25 — OffsetDateTime: preserving a string's UTC offset](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/OffsetDateTime.html)
7. [Oracle JDK 25 — ZonedDateTime: parsing with ZoneId and handling gaps/overlaps](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html)

**Remember:** `optionalStart/optionalEnd` describes **a date-time text segment that may be absent**; it does not remember input precision or hide zero-valued fields when formatting. Use `parseDefaulting` for intentional defaults, `parseBest` to retain the richest data type, and `ResolverStyle.STRICT` when invalid calendar dates must be rejected.
