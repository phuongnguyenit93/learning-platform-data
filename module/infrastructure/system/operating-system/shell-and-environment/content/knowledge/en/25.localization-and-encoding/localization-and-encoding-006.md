# Formatting Numbers, Dates, Times, and Data for Automated Parsing

## 1. An Identical-Looking String Can Carry Multiple Meanings

You receive reports from two machines:

```text
Machine A: amount=1,234.50; date=12/04/2026
Machine B: amount=1.234,50; date=04/12/2026
```

Reading by eye, you might guess both mean **one thousand two hundred thirty-four point five** and **December 4, 2026**. Software, however, has no right to guess that way. `1,234` can mean one thousand two hundred thirty-four or one point two three four, while `12/04/2026` can mean April 12 or December 4. Both interpretations are valid in different contexts.

In shells and automation scripts, such ambiguity does more than produce ugly output: it can cause **wrong monetary calculations, misparsed measurements, wrong dates, broken sorting, or inconsistent filenames**.

This lesson belongs to the **Localization and Encoding** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module—mastering shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes while distinguishing Bash from PowerShell for safe, testable automation. Here the focus is **separating human-display formatting from machine-protocol formatting**, independent of any single programming language.

### 1.1. After this lesson, you will be able to

- Explain how `locale`, `culture`, and `time zone` affect numbers, dates, times, and text.
- Distinguish **numeric values**, **formatted numeric strings**, and **wire/storage formats**.
- Choose unambiguous representations: dot-decimal numbers and ISO 8601/RFC 3339 timestamps with explicit offsets/UTC where appropriate.
- Recognize issues caused by thousands separators, decimal commas, Unicode spaces, `dd/MM/yyyy`/`MM/dd/yyyy` dates, time zones, and DST.
- Control `LANG`, `LC_NUMERIC`, `LC_TIME`, `LC_ALL`, and `TZ` effects in Bash/POSIX commands where supported.
- Use PowerShell/.NET with `CultureInfo.InvariantCulture` and `DateTimeOffset` for stable interchange data.
- Understand why CMD `%DATE%`/`%TIME%` are not reliable machine timestamps.
- Design CSV/JSON formats and stdout streams with explicit delimiters, encoding, schemas, and error handling.
- Write validation steps that fail transparently on invalid parses rather than silently guessing formats.

### 1.2. Principles diagram

```mermaid
flowchart TD
    A["Business value: number, date, instant"] --> B{"Intended use?"}
    B -->|"Human display"| C["Reader's locale / culture"]
    B -->|"Exchange / storage / automated parsing"| D["Fixed format contract"]
    C --> E["Example: 1.234,50 and 04/12/2026"]
    D --> F["Example: 1234.50 and 2026-12-04T07:00:00Z"]
    F --> G["Validate, parse exact, preserve typed value"]
    G --> H["Calculate / filter / compare / export"]
    H --> I["Apply locale formatting only at display layer"]
```

**Core rule:** **localized formatting for humans** differs from **invariant formatting for machines**. Never take screen-formatted terminal text and treat it as a permanent data protocol.

## 2. Distinguish Locale, Culture, Encoding, and Time Zone

These concepts relate to one another yet answer different questions:

| Concept | What does it govern? | Examples |
| --- | --- | --- |
| **Locale / culture** | Display conventions, number/date parsing, month names, sometimes sorting | `vi-VN`, `en-US`, `de-DE` |
| **Number format** | Decimal separator, digit grouping, negative sign, currency symbol | `1,234.50` vs. `1.234,50` |
| **Date/time format** | Day-month-year order, month names, 12/24-hour clock | `12/04/2026`, `04.12.2026` |
| **Time zone** | Rules mapping UTC instants to local civil time in a region | `Asia/Ho_Chi_Minh`, `Europe/Berlin` |
| **UTC offset** | Offset from UTC at **a specific instant** | `+07:00`, `-05:00` |
| **Encoding** | How Unicode characters map to bytes | UTF-8, UTF-16LE |
| **Collation** | String comparison and sorting rules | Accented letter order, letter case |
| **Schema / protocol** | Data types, required fields, parsing rules | JSON number, CSV amount column, RFC 3339 timestamp |

### 2.1. Locale is not a time zone

A process running under `vi-VN` **does not imply** its clock is UTC+07:00. A user may pick a Vietnamese UI while in Europe; a server in Vietnam may write logs in UTC; a container may fix its locale while running in a different time zone.

For example, `2026-12-04T14:00:00+07:00` and `2026-12-04T07:00:00Z` denote **the exact same instant**, regardless of UI language. `Z` denotes zero UTC offset in standard timestamp formats.

### 2.2. UTF-8 does not resolve numeric or date ambiguity

UTF-8 encodes characters such as `đ`, `é`, or Unicode separators into consistent bytes when both sides **agree on decoding**. However, both `1,234` and `1.234` are completely valid UTF-8 strings yet still disagree on **numeric meaning**.

Conversely, a schema-valid numeric/date record read with the wrong encoding can corrupt column headers, month names, or non-ASCII separators. Therefore, manage **both encoding and format/schema**.

### 2.3. Same concept “locale”, different naming conventions

On POSIX systems, names typically look like:

```text
vi_VN.UTF-8
en_US.UTF-8
C
C.UTF-8
```

In .NET/PowerShell, culture names typically look like:

```text
vi-VN
en-US
de-DE
```

These are **not always interchangeable merely by swapping underscores for hyphens**. POSIX locales depend on installed locales and the C library; .NET cultures depend on platform/runtime globalization data. Nor is `C.UTF-8` present on every system. Always verify on the real target environment.

## 3. Numbers for Display Differ from Numbers for Computation

The numeric value `1234.5` has no “thousands comma or dot” mathematically. Those characters appear only when **formatted as text**. The same value has many display forms:

| Display intent | Illustrative example | Meaning |
| --- | --- | --- |
| Machine form, dot decimal | `1234.50` | Easy to pass into protocols specifying a decimal point |
| US convention | `1,234.50` | Comma thousands grouping, dot decimal |
| Certain European conventions | `1.234,50` | Dot thousands grouping, comma decimal |
| Space-grouped form | `1 234,50` | Ordinary space or Unicode space depending on locale |
| Percentage | `12.5%` or `12,5 %` | Formatting also affects ratios and spacing |

These examples show **conventions you may encounter**, not a promise that every runtime version formats every culture with identical spacing or symbols.

### 3.1. Thousands separators are not numeric payload

If an API expects a decimal-point number per schema:

```text
1234.50
```

do not supply `1,234.50` or `1.234,50` merely because humans prefer reading it that way. An invariant parser may reject it, truncate it, or parse a different value depending on policy.

Apply display formatting **only when rendering for humans**, after values are stored and calculated in proper numeric types.

### 3.2. Decimal separators and field delimiters are two separate layers

In CSV:

```csv
id,amount
A,1234.50
```

comma is the **field delimiter** and dot is the **integer/fractional separator** per the chosen schema.

If numbers are formatted as `1234,50` while still using comma as delimiter, the row:

```text
A,1234,50
```

becomes **three columns** to a CSV parser instead of two. Quoting fields or picking another delimiter fixes column splitting, **yet the parser still must know the number format**. Changing delimiters alone does not disambiguate decimal meaning.

### 3.3. Whitespace characters may not be ASCII space

Some cultures use **non-breaking space** or **narrow no-break space** for digit grouping. They look nearly identical to an ordinary space yet differ in code point and bytes:

| Character | Unicode | Common role |
| --- | --- | --- |
| Space | `U+0020` | Ordinary whitespace |
| No-break space | `U+00A0` | Non-breaking space |
| Narrow no-break space | `U+202F` | Narrow non-breaking space |

Never write a parser by blindly “deleting all spaces” and casting to a number: that can silently corrupt values even when the sender used another grouping rule. When accepting locale-formatted numbers, use a **locale-matched parser with strict rules**.

### 3.4. String comparison and sorting can violate arithmetic

```text
Text:   "10" < "2" (lexical comparison in many sorts)
Number: 10 > 2
```

Do not `sort` numeric strings lexically and assume ascending numeric order. Parse into **numeric types** first, then sort numerically. Similarly, running `grep` on locale-formatted dates matches text substrings, not chronological order.

## 4. Designing an Invariant Machine Format for Numbers

A simple protocol can specify `amount` as a **decimal number with no thousands separators**, using `.` as decimal point, `-` for negatives, and no currency symbol:

```text
0
1234.50
-24.75
0.125
```

This is an **application-defined format contract**, not an automatic property of every locale. For money, schemas also need **currency units** and precision/rounding rules—for instance, `amount_minor_units` as an integer counting minor units, or a fixed-scale decimal.

### 4.1. Decimal fractions vs. binary floating point

Many languages use binary floating point (IEEE 754) for fractional values. A value like `0.1` has no exact finite binary representation in common float formats; summing many terms can introduce small drift when printed at full precision.

Never use “replace comma with dot” as a solution for **numeric type precision**. These are two independent issues:

- **Locale/format:** which string represents the number?
- **Numeric representation:** which data type stores/computes it, and does it risk precision loss or overflow?

For money or exact decimal quantities, consider platform `decimal` types or integer minor units, and define rounding rules before exporting.

### 4.2. Fixing decimal places can cause rounding

Formatting an input `1.235` to two decimal places requires a rounding rule. Do not implicitly assume every library shares the same midpoint rounding, numeric type, or precision.

If a protocol must **preserve precision**, specify scale, digit limits, rounding mode, and range limits. If you only need to display `1,24` to a human reader, that belongs to presentation.

### 4.3. Do not mix numbers and units in one numeric field

Avoid putting strings like these inside a numeric field:

```text
1.234,50 đ
12,5 %
24 °C
```

A cleaner model:

```json
{
  "amount": 1234.50,
  "currency": "VND",
  "ratio": 0.125,
  "temperature": 24,
  "temperature_unit": "C"
}
```

Here `1234.50` is a **JSON number** (no thousands commas), while currency and units live in separate fields. This is illustrative; real VND amounts may be stored as **integer minor units** per exact system contract.

### 4.4. Scientific notation, NaN, and Infinity require explicit contracts

Some formats accept `1.23e4` while others reject it; some libraries print special values like `NaN` or `Infinity`, yet **standard JSON has no numeric `NaN`/`Infinity` literals**. If a field must handle huge values, tiny values, or missing numbers, define the representation explicitly (number, string, null, or status object) and validate on arrival.

Do not assume every output of `ToString()` on a numeric value is a valid JSON number.

## 5. PowerShell: User Culture vs. Invariant Culture for Machines

PowerShell builds on .NET, where `System.Globalization.CultureInfo` governs many conversion and formatting rules. You can inspect session cultures and **select culture explicitly when formatting**, rather than altering system-wide settings just to export one report.

### 5.1. Inspecting active cultures

```powershell
# Read-only; runs on Windows PowerShell 5.1 or PowerShell 7+.
Get-Culture
Get-UICulture
[System.Globalization.CultureInfo]::CurrentCulture.Name
[System.Globalization.CultureInfo]::InvariantCulture.Name
```

`Get-Culture` typically reflects the culture for formatting rules; `Get-UICulture` relates to UI/resource message language. They **can differ**, and may be influenced by host, thread, PowerShell version, or environment configuration.

`InvariantCulture.Name` is typically an empty string, which does **not** indicate a missing user locale. It is a special culture designed for stable, culture-independent behavior.

### 5.2. Formatting the same `decimal` across different cultures

```powershell
$value = [decimal]1234.5
$us = [Globalization.CultureInfo]::GetCultureInfo('en-US')
$de = [Globalization.CultureInfo]::GetCultureInfo('de-DE')
$inv = [Globalization.CultureInfo]::InvariantCulture

[string]::Format($us,  '{0:N2}', $value)
[string]::Format($de,  '{0:N2}', $value)
[string]::Format($inv, '{0:F2}', $value)
```

In common globalization environments, output resembles:

```text
1,234.50
1.234,50
1234.50
```

Format specifiers:

- `N2`: **two decimal places with thousands grouping** per culture.
- `F2`: fixed-point with **two decimal places**, normally without thousands grouping.
- `InvariantCulture`: selects fixed rules for simple machine formatting rather than depending on the runner's machine settings.

These outputs are illustrative and do not assert identical Unicode spacing or globalization tables across every OS/runtime release.

### 5.3. Formatting to a string discards the numeric type

```powershell
$number = [decimal]1234.5
$display = [string]::Format(
    [Globalization.CultureInfo]::GetCultureInfo('de-DE'),
    '{0:N2}',
    $number
)

$number.GetType().Name
$display.GetType().Name
```

Expected type names are `Decimal` and `String`. After `Format()`, you have human-facing text, not a numeric type. Keep `$number` typed for arithmetic/comparison and format **only at the final display layer**.

### 5.4. Numeric parsers must specify culture or invariant explicitly

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$styles = [Globalization.NumberStyles]::AllowLeadingSign -bor
          [Globalization.NumberStyles]::AllowDecimalPoint

$parsed = [decimal]::Parse('1234.50', $styles, $inv)
$parsed.GetType().Name
```

This accepts only components permitted by the selected `NumberStyles` (alongside parser constraints). It **does not enable thousands grouping**, because the example schema forbids grouping separators.

Never call `[decimal]::Parse('1,234.50')` without a culture assuming every host parses it identically. Specify the **source's true culture** or the protocol's invariant contract.

### 5.5. Untrusted input: try-parse and fail explicitly

```powershell
function Convert-InvariantAmount {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Text)

    $culture = [Globalization.CultureInfo]::InvariantCulture
    $styles = [Globalization.NumberStyles]::AllowLeadingSign -bor
              [Globalization.NumberStyles]::AllowDecimalPoint
    $value = [decimal]0

    $ok = [decimal]::TryParse($Text, $styles, $culture, [ref]$value)
    if (-not $ok) {
        throw "Invalid invariant decimal amount."
    }

    $value
}

Convert-InvariantAmount -Text '1234.50'
```

The function returns a `Decimal` on the Success pipeline when valid and throws a terminating error when invalid. Production code can add checks **disallowing negatives**, max/min bounds, scale, length, and leading `+` handling. Avoid writing raw sensitive user strings into error logs.

**Scope limitation:** `TryParse` with `NumberStyles` is a **rule-based parser**, not a regex proving byte-by-byte conformance to a custom grammar. If an API strictly demands `[+-]?[0-9]+(\.[0-9]+)?`, validate the grammar first and clarify whether whitespace or leading zeros are allowed.

## 6. POSIX/Bash: Locales via Environment Variables

On many POSIX systems, locales are controlled via environment variables such as `LANG`, `LC_NUMERIC`, `LC_TIME`, `LC_COLLATE`, and `LC_ALL`. Programs calling system locale libraries honor these settings, though **not all programs use locale identically**.

### 6.1. Read-only inspection

```sh
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
printf 'LC_NUMERIC=%s\n' "${LC_NUMERIC-}"
printf 'LC_TIME=%s\n' "${LC_TIME-}"
printf 'TZ=%s\n' "${TZ-}"
locale
```

These commands work in standard POSIX-compatible shells when `locale` is present. `${VAR-}` avoids errors when variables are unset under `set -u`.

Never assume `LANG=vi_VN.UTF-8` works merely because the variable holds that string: a locale **not installed on the OS/container** can cause fallbacks or warnings. Run `locale -a` where supported to inspect installed locales.

### 6.2. Variables by scope of effect

| Variable | Typically governs |
| --- | --- |
| `LANG` | Default locale for categories not overridden |
| `LC_NUMERIC` | Number formatting/parsing in locale-aware apps |
| `LC_TIME` | Formatting of weekday/month names and times |
| `LC_COLLATE` | String sorting/comparison rules in supporting tools |
| `LC_CTYPE` | Character classification, multibyte/character classes |
| `LC_MESSAGES` | Message language in supporting tools |
| `LC_ALL` | When set, overrides `LC_*` categories and `LANG` |
| `TZ` | Time zone rules for supporting libraries/tools; **not** an `LC_*` category |

Do not confuse `LC_ALL` with `TZ`: choosing number/message locale and choosing time zone rules are independent choices.

### 6.3. Scoping locale to a single command

```sh
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

With standard POSIX `date`, this prints current UTC time using fixed numeric fields and separators. `LC_ALL=C command` scopes the variable **to that single invocation** in ordinary shells without altering the account's global locale.

For numeric formatting:

```sh
LC_ALL=C awk 'BEGIN { printf "%.2f\n", 1234.5 }'
```

The goal is an ASCII decimal-point string from a numeric value controlled in code. If `awk` is absent, pick an equivalent tool with an explicit invariant format contract. **Do not** assume it will parse `1.234,5` properly merely because `LC_ALL=C` is set.

### 6.4. When `LC_ALL` is already set, changing `LC_NUMERIC` may not work

Suppose the environment has `LC_ALL=de_DE.UTF-8`. Passing `LC_NUMERIC=C` to a child process while `LC_ALL` stays set typically leaves `LC_ALL` in control.

If machine formatting is needed for **one command**, explicitly run `LC_ALL=C command`. If you need C numeric formatting while keeping Vietnamese messages, resolve the locale precedence chain intentionally rather than assuming `LC_NUMERIC=C` beats an existing `LC_ALL`.

### 6.5. The `C` locale is not a universal fix for all Unicode text

`LC_ALL=C` is helpful for decimal points, bytewise sorting, and predictable ASCII components, yet it can alter Unicode character handling or localized messages.

If a script must read UTF-8 Vietnamese text while exporting invariant numbers, use **APIs/format options specific to machine data** or a verified UTF-8 locale. Never force an entire Unicode-processing program into the C locale expecting every Unicode behavior to remain unchanged.

## 7. Dates, Times, and Instants: Three Distinct Data Types

In automation, separate at least these needs:

| Need | Illustrative value | Need anything else? |
| --- | --- | --- |
| **Calendar date** | `2026-12-04` | Calendar/business semantics; no time-of-day or time zone yet |
| **Local time of day** | `14:30:00` | Insufficient to pinpoint an instant without date and zone |
| **Absolute instant** | `2026-12-04T07:30:00Z` | UTC reference; comparable with other timestamps using same rules |
| **Local date-time + offset** | `2026-12-04T14:30:00+07:00` | Identifies that instant, though not future DST rules |
| **Local date-time + zone** | `2026-12-04 14:30 Asia/Ho_Chi_Minh` | Requires zone rules and DST gap/fold disambiguation |

For instance, scheduling “09:00 AM every Monday in Berlin” requires **local time + time zone rules**, not a fixed `+01:00` offset year-round. Conversely, logs of past events can be recorded as **UTC instants**.

### 7.1. Why is `04/12/2026` dangerous for machines?

That string can mean:

- **December 4, 2026** under day/month/year order.
- **April 12, 2026** under month/day/year order.

Without locale/schema metadata, a parser cannot know which was intended. Even when people in one organization share a habit, build runners, servers, and services may run under different cultures.

**Solution:** use `2026-12-04` for Gregorian *calendar dates*; when recording an event instant, store an offset/UTC timestamp or an explicit local date-time + zone model.

### 7.2. 12h/24h clocks and month names also depend on culture

```text
2:30 PM
14:30
04 Dec 2026
04 thg 12, 2026
```

All are valid human-readable strings in different cultures. Machine parsers should not rely on month words or AM/PM unless culture, language data, and grammar are explicitly pinned.

For automated outputs, prefer **fixed numeric components** over translated month names.

### 7.3. A calendar date is not automatically midnight UTC

A birthdate `2026-12-04` or payment due date “December 4” is typically a **calendar date** per business rules. Forcing it to `2026-12-04T00:00:00Z` invents a **UTC time zone and midnight time** that never existed in the source data.

When a deadline needs an exact instant in a local region, determine the timezone and cutoff rule first before converting to an instant. Never default every date-only input to midnight UTC.

## 8. ISO 8601 and RFC 3339: Which Standard for Protocols?

**ISO 8601** spans many date/time notations. **RFC 3339** defines an Internet timestamp profile with clear date, time, and timezone offset structure. In APIs/logs, specifying an **exact subset** matters more than simply saying “use ISO”.

### 8.1. Common forms

```text
2026-12-04
2026-12-04T14:30:00+07:00
2026-12-04T07:30:00Z
2026-12-04T07:30:00.123Z
```

Breakdown:

- `YYYY-MM-DD`: calendar date in year-month-day order.
- `T`: separator between date and time.
- `HH:mm:ss`: 24-hour clock, minutes, seconds.
- `.123`: fractional seconds; digit count should be defined by schema if fixed.
- `Z`: denotes UTC.
- `+07:00`: offset of plus seven hours from UTC at that instant.

Looking ISO-like is not enough: `2026-02-30` is not a valid date; `2026-12-04T25:00:00Z` is not a valid time. Always **parse and validate actual values**, not just hyphens and `T`.

### 8.2. Same instant, two representations

```text
2026-12-04T14:30:00+07:00
2026-12-04T07:30:00Z
```

Both represent the exact same instant. To compare or sort chronologically, parse into **instant/`DateTimeOffset`** values or normalize to UTC first.

**Never lexicographically sort timestamps with differing offsets** assuming string order equals chronological order. For example, a timestamp at `+14:00` can have a later local date while representing an earlier UTC instant than one at `-10:00`.

### 8.3. Timestamps without an offset cannot pinpoint an instant

```text
2026-12-04T14:30:00
```

This string has date and time yet **no offset or timezone**. A parser might treat it as machine local time, UTC, or “unspecified” depending on API/options.

Unless explicitly defined by schema, avoid feeding offset-less strings into distributed systems to log past events. When “14:30 local time” is genuinely required, store the **zone identifier** and define DST handling by contract.

### 8.4. An offset is not a time zone name

`+07:00` is the offset of one timestamp. `Asia/Ho_Chi_Minh` is an IANA time zone identifier; it looks up offset rules across time in supporting systems.

An offset **does not capture historical or future rule changes** in a region. When scheduling “8:00 AM every Monday” in a DST-observing region, one meeting's offset cannot predict future meetings' offsets.

### 8.5. RFC 3339 does not mean all ISO 8601 strings are accepted

ISO 8601 also includes basic formats, week dates, ordinal dates, reduced-precision forms, and extensions. An RFC 3339 API **does not necessarily accept** all of them.

Document exact grammar and fractional precision, whether offset or `Z` is required, whether `+00:00` is accepted alongside `Z`, whether fractional seconds are allowed, year bounds, and leap-second policy. Never write just “timestamp field is ISO8601” and leave every client guessing.

### 8.6. Event logging is usually simpler than future scheduling

For past events, store:

```json
{
  "event": "import_completed",
  "occurred_at": "2026-12-04T07:30:00Z"
}
```

When displaying to a user in Vietnam, convert that instant to the reader's timezone and culture. For future schedules anchored to local wall-clock time, schemas may also need a **zone ID**, calendar date type, and DST gap/fold policy.

## 9. UTC Offsets, DST, and Durations: Bugs Beyond Formatting

In regions observing **daylight saving time**, local clocks can **skip** an interval or **repeat** an interval during seasonal transitions.

### 9.1. A local time may not exist

Suppose a region jumps from `01:59:59` to `03:00:00`. Local time `02:30` on that transition day **corresponds to no valid instant** in that zone.

If a parser receives `2026-... 02:30` without timezone rules, it may silently shift, reject, or guess. That behavior is a business contract decision that must be stated explicitly.

### 9.2. A local time may occur twice

When clocks fall back from `03:00` to `02:00`, local times such as `02:30` occur **twice** with different offsets. Including the offset disambiguates the two instants.

Do not assume `02:30` identifies a unique instant without a date, offset, or timezone disambiguation rule.

### 9.3. Adding 24 hours differs from adding one calendar day

A job scheduled “every day at 9:00 AM local time” must advance by **calendar day and zone**. Always adding **24 hours** to a UTC instant yields 8:00 AM or 10:00 AM local time across DST transitions.

Conversely, a 24-hour timeout must add an exact **duration** rather than advancing one local calendar day.

### 9.4. Epoch timestamps must specify their unit

```text
1764833400
1764833400000
```

These numbers may represent **seconds** or **milliseconds** since the Unix epoch, or another unit per schema. Digit length alone is not reliable proof. When using epoch numbers, specify:

- Reference epoch (typically 1970-01-01T00:00:00Z).
- Unit (seconds, milliseconds, microseconds, nanoseconds).
- Numeric type and overflow bounds.
- Handling of fractional seconds, leap seconds, and out-of-range timestamps.

A field named `timestamp` is ambiguous. Names like `timestamp_ms` or explicit unit metadata reduce 1,000x errors.

### 9.5. Recorded string precision does not equal clock accuracy

Printing a timestamp to **7 fractional digits** does not mean the clock measured the event to 100 ns accuracy. String precision, clock resolution, NTP synchronization, and logging latency are distinct concepts.

Never treat fractional digits alone as absolute proof of causal ordering between distributed hosts. When strict ordering matters, consider sequence numbers, logical clocks, or authoritative ordering sources.

## 10. PowerShell: Creating and Parsing Culture-Independent Timestamps

PowerShell exposes .NET types such as `DateTime`, `DateTimeOffset`, and `TimeZoneInfo`. When recording **when an event occurred**, `DateTimeOffset` preserves offset explicitly. When formatting for protocols, **specify format and `InvariantCulture`**.

### 10.1. Round-trip UTC timestamp

```powershell
$culture = [Globalization.CultureInfo]::InvariantCulture
$now = [DateTimeOffset]::UtcNow
$wire = $now.ToString('o', $culture)

$wire
```

Output resembles:

```text
2026-12-04T07:30:00.1234567+00:00
```

This is a **structural example**, not the exact timestamp at runtime. The .NET standard `'o'`/`'O'` format is *round-trip*, preserving fractional seconds and `DateTimeOffset` offset. `+00:00` also represents UTC; not every UTC timestamp must end with `Z`.

### 10.2. Short UTC timestamp at second precision

If the contract requires second precision with a `Z` suffix:

```powershell
$culture = [Globalization.CultureInfo]::InvariantCulture
$utc = [DateTimeOffset]::UtcNow
$timestamp = $utc.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", $culture)
$timestamp
```

Here we **intentionally use `UtcNow` before appending `'Z'`**. Never append `'Z'` to an unconverted local time, as that produces semantically false metadata.

For milliseconds, the format can be:

```powershell
$utc.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", $culture)
```

This selects output precision for files/logs; it does not prove physical clock millisecond accuracy.

### 10.3. `ParseExact` with a known offset

```powershell
$text = '2026-12-04T14:30:00+07:00'
$culture = [Globalization.CultureInfo]::InvariantCulture
$style = [Globalization.DateTimeStyles]::None

$instant = [DateTimeOffset]::ParseExact(
    $text,
    "yyyy-MM-dd'T'HH:mm:sszzz",
    $culture,
    $style
)

$instant.ToUniversalTime().ToString('o', $culture)
```

Key details:

- `yyyy-MM-dd`: fixed year-month-day order.
- `'T'`: literal `T` in .NET custom format strings.
- `HH:mm:ss`: 24-hour time with seconds.
- `zzz`: signed hour:minute offset, e.g. `+07:00`.
- `DateTimeOffset` retains offset; `ToUniversalTime()` converts that instant to UTC.

If input is `04/12/2026`, `ParseExact` here **rejects it**—which is desirable when an API specifies one strict grammar.

### 10.4. Validating bad input without breaking the whole pipeline

```powershell
function Convert-ExactTimestamp {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Text)

    $culture = [Globalization.CultureInfo]::InvariantCulture
    $style = [Globalization.DateTimeStyles]::None
    $result = [DateTimeOffset]::MinValue

    $valid = [DateTimeOffset]::TryParseExact(
        $Text,
        "yyyy-MM-dd'T'HH:mm:sszzz",
        $culture,
        $style,
        [ref]$result
    )

    if (-not $valid) {
        throw 'Invalid timestamp: expected yyyy-MM-ddTHH:mm:ss+HH:mm.'
    }
    $result
}

$dt = Convert-ExactTimestamp '2026-12-04T14:30:00+07:00'
$dt.ToUniversalTime().ToString('o')
```

This function intentionally accepts **numeric-offset format** rather than all RFC 3339 variants; e.g., `2026-12-04T07:30:00Z` requires adding that pattern or an expanded format list. When accepting multiple formats, **enumerate an explicit allowlist** and validate rather than assuming inputs are “close enough”.

### 10.5. Why not just use `[datetime]::Parse($text)`?

`DateTime.Parse` uses overloads that consult current culture/timezone defaults, and `DateTime.Kind` can end up `Local`, `Utc`, or `Unspecified` depending on input. When source data lacks an offset, assuming UTC or local time can introduce multi-hour errors.

**No single default `Parse` call fits every protocol.** For machine data, choose the **right data type**, explicit exact/allowlisted formats, explicit culture, and clear missing-offset policy.

### 10.6. `Get-Date -Format` is convenient for display, insufficient as a contract

```powershell
Get-Date -Format 'yyyy-MM-dd'
Get-Date -Format 'o'
```

Both are readable and handy in casual logs. However:

- The first gives **only the environment's local calendar date**, not a UTC instant.
- The second outputs the round-trip string of the returned `DateTime`, whose offset/`Kind` depends on type and context.
- To **guarantee UTC**, use `[DateTimeOffset]::UtcNow` or convert explicitly to UTC before formatting.
- When needing the calendar date in a specific region, **convert the instant to that region's zone first** before formatting `yyyy-MM-dd`.

### 10.7. Safe filenames on Windows

Filenames should avoid `:` because colons are invalid in many Windows filename contexts. ISO timestamps with `HH:mm:ss` work well as **metadata values** yet are poorly suited as **filenames**.

```powershell
$nameStamp = [DateTimeOffset]::UtcNow.ToString(
    "yyyyMMdd'T'HHmmss'Z'",
    [Globalization.CultureInfo]::InvariantCulture
)

$fileName = "report-$nameStamp.json"
$fileName
```

A name like `report-20261204T073000Z.json` sorts chronologically by lexical order **if all names are UTC with matching precision and width**. In real scripts, append a sequence/ID to prevent collisions when two runs finish within the same second.

## 11. Bash/POSIX: Fixed Date/Time Formatting in Scripts

Common Unix utilities format time via directives. Below are examples **independent of locale month names**, though you must still understand **time zone** and `date` implementation capabilities.

### 11.1. UTC timestamp using `date -u`

```sh
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Explanation:

| Directive | Common meaning |
| --- | --- |
| `%Y` | Four-digit year in common ranges |
| `%m` | Month `01–12` |
| `%d` | Day of month `01–31` |
| `%H` | 24-hour hour |
| `%M` | Minute |
| `%S` | Second |
| `-u` | Requests UTC output from `date` |

`-`, `T`, `:`, and `Z` in the format string are literal characters. Because `date -u` formats in UTC, trailing `Z` is accurate.

**Note:** while basic directives are widespread, extensions like `-d`, `-Iseconds`, and nanosecond `%N` vary across GNU coreutils, BSD/macOS, and BusyBox. Never treat GNU-only flags on Linux as universal POSIX syntax.

### 11.2. Generating colon-free filenames

```sh
LC_ALL=C date -u '+report-%Y%m%dT%H%M%SZ.json'
```

Output resembles `report-20261204T073000Z.json`. Second-level resolution can still collide under concurrent runs; add an ID/sequence suffix if multiple jobs write to the same directory without overwriting.

### 11.3. Time zone and locale are separate variables

```sh
TZ=UTC0 LC_ALL=C date '+%Y-%m-%d %H:%M:%S %z'
```

On POSIX systems supporting `TZ=UTC0`, this selects UTC rules and C locale for **a single command invocation**. `%z` typically prints `+0000` **without a colon**, so it is handy for inspection yet **should not be assumed to match RFC 3339** if `+00:00` is mandated.

Do not insert `:` into `%z` via naive string slicing unless you verify offset length guarantees on the target platform. For strict protocols, use a runtime datetime API that emits RFC 3339 directly.

### 11.4. Exclude weekday/month names from machine data

```sh
date '+%a %b %d %Y'
```

`%a`/`%b` emit **weekday/month names controlled by `LC_TIME`**. That suits human display, not machine APIs unless both sides pin locale versions.

### 11.5. Do not assume GNU `date` parsing options exist on macOS

On GNU Coreutils, you may see:

```sh
# GNU date only, NOT portable across all Unix systems:
date -d '2026-12-04T07:30:00Z' '+%s'
```

On BSD/macOS, `date -d` does not have the same meaning. For cross-platform systems, pick a datetime library with an exact parser or write **tested platform-specific branches**. Never replace it with `sed`/`awk` substring slicing and call that reliable timestamp parsing.

### 11.6. Bash arithmetic is not a decimal parser

```bash
value=1234
total=$((value + 6))
printf '%s\n' "$total"
```

Shell arithmetic in Bash operates on **integers** with runtime literal/base and overflow rules. Never pass `1234,50` into `$((...))` expecting decimal-comma math. For decimals, use a tool or runtime with numeric types and an explicit **invariant schema parser**.

## 12. Windows CMD/Batch: `%DATE%` and `%TIME%` Are Not Stable Timestamp APIs

In `cmd.exe`, dynamic variables:

```bat
echo %DATE%
echo %TIME%
```

are suitable only for **quick visual inspection** in a session. Format depends on regional settings, Windows version, and user preferences—such as weekday prefix presence, day/month order, and time layout.

### 12.1. Why is slicing `%DATE:~...%` fragile?

A common batch trick extracts fixed character offsets:

```text
%DATE:~0,4%
%DATE:~5,2%
```

This is **fixed-position substring slicing**, not schema-aware date parsing. If another machine prints `Fri 12/04/2026` instead of `2026-12-04`, those offsets return **completely wrong characters**.

Never slice `%DATE%` to construct filenames or logs expected to remain consistent across hosts or users. Output can also contain `/` or `:`, which are invalid in Windows filenames.

### 12.2. Calling PowerShell from CMD for a fixed timestamp

On Windows hosts with Windows PowerShell:

```bat
powershell.exe -NoProfile -Command "[DateTimeOffset]::UtcNow.ToString('o', [Globalization.CultureInfo]::InvariantCulture)"
```

This generates a round-trip UTC string (possibly using `+00:00`) without depending on the current account's `%DATE%` format.

**Shell-boundary caution:** `cmd.exe` parses outer quotes first; PowerShell parses the inner `-Command` string. Never extend this pattern with untrusted data without carefully analyzing both quoting layers.

### 12.3. Generating a safe filename timestamp via CMD

In a batch file, capture PowerShell's colon-free output:

```bat
@echo off
setlocal

for /f "delims=" %%T in ('powershell.exe -NoProfile -Command "[DateTimeOffset]::UtcNow.ToString('yyyyMMddTHHmmssZ', [Globalization.CultureInfo]::InvariantCulture)"') do (
    set "STAMP=%%T"
)

if not defined STAMP (
    echo Could not generate timestamp 1>&2
    exit /b 2
)

echo File label: report-%STAMP%.json
endlocal
```

This snippet **only prints a filename label**, without creating or deleting files. The format uses Windows-safe characters, and `FOR /F` captures one output line. However:

- `FOR /F` applies line-skipping rules and spawns a sub-command processor; it is not binary-safe.
- If PowerShell emits warnings/errors or profiles alter output, extra handling is needed. `-NoProfile` reduces profile dependence yet is not a security sandbox.
- This snippet checks only whether `STAMP` is defined, not full schema conformance or PowerShell's exit code. Production scripts must validate exit codes and formats strictly.
- **Avoid** `wmic os get LocalDateTime` as a long-term default; WMIC is deprecated/removed in modern Windows releases.

### 12.4. CMD code pages differ from culture rules

`chcp` governs **console code pages** on Windows. Switching code pages can affect how console programs decode/display bytes, yet **does not turn `%DATE%` into ISO timestamps**, force dot decimals everywhere, or fix all Unicode bugs.

Do not confuse `chcp 65001` with “selecting invariant locale”. It primarily relates to **console encoding**, and differences still remain across apps, APIs, versions, and stdout types.

## 13. CSV: Delimiter, Locale Numbers, and Dates Are Three Separate Contracts

CSV is popular because it is easy to view, yet without a defined dialect/schema it is a major source of automation ambiguity.

### 13.1. A consistent machine-readable CSV

```csv
id,amount,occurred_at
A,1234.50,2026-12-04T07:30:00Z
B,-24.75,2026-12-04T08:15:00Z
```

The contract should specify:

- Encoding: **UTF-8**.
- Delimiter: comma `,`.
- Quote character: double quote `"` per the chosen CSV dialect.
- Decimal: dot `.`, **no grouping separators**.
- Timestamp: UTC RFC 3339 subset with `Z`, explicit precision and offset policy.
- Header: fixed column names, whether case and column order are significant.
- Missing values: empty field, `null`, or specific sentinel per contract.

Never lump all these into “a CSV file” and let every host apply its local Excel settings.

### 13.2. Semicolon-delimited CSV is a different dialect

In environments using decimal commas, files often look like:

```csv
id;amount;date
A;1234,50;04/12/2026
```

A parser reading this file must know **delimiter `;`**, the numeric locale, and `dd/MM/yyyy` date order. Feeding it to a default comma-delimited CSV parser breaks column splitting.

CSV delimiter **does not automatically determine decimal separator**. You can have `;` delimiter with `1234.50`, or comma delimiter with quoted decimal-comma numeric strings if the schema specifies it.

### 13.3. Quoting CSV fields containing delimiters

```csv
id,description,amount
A,"Contains, a comma",1234.50
B,"He said ""hello""",24.75
```

In common RFC 4180-style dialects, fields containing commas are wrapped in double quotes, and inner quotes are doubled. Never write a CSV parser by **splitting lines on every comma**, as that breaks valid quoted fields.

Likewise, never parse arbitrary CSV with `cut -d,` expecting it to understand quoted fields. Use a CSV parser matching the dialect.

### 13.4. Embedded newlines in fields and line endings

A quoted CSV field can contain embedded newlines in supporting dialects. Thus **one logical record is not always one physical line**. Windows files may use CRLF while Unix commonly uses LF; parsers must follow the contract instead of assuming each `readline` is always a complete CSV record.

### 13.5. PowerShell CSV export needs culture control

```powershell
$rows = @(
    [pscustomobject]@{
        Id = 'A'
        Amount = [decimal]1234.5
        OccurredAt = '2026-12-04T07:30:00Z'
    }
)

$rows | Export-Csv -LiteralPath './report.csv' -NoTypeInformation -Encoding utf8
```

This creates a file **in the exercise directory** and can overwrite an existing file, so pick a safe path. Note:

- CSV cmdlets convert object properties to **text**; formatting of `Decimal`, `DateTime`, and delimiters can depend on PowerShell version and culture.
- `-UseCulture` (where supported) **picks the culture's list separator**, without guaranteeing invariant decimal/date serialization.
- For genuinely machine-independent CSV, **format each column to an invariant-schema string beforehand**, define delimiter/quoting rules, and test on PowerShell 5.1 and 7 as needed.

Example producing controlled text fields:

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$row = [pscustomobject]@{
    Id = 'A'
    Amount = [string]::Format($inv, '{0:F2}', [decimal]1234.5)
    OccurredAt = [DateTimeOffset]::UtcNow.ToString('o', $inv)
}

$row | Export-Csv -LiteralPath './report-invariant.csv' -NoTypeInformation -Encoding utf8
```

Output holds **schema-compliant strings**, independent of the receiver's default date/number parser. Note that `invariant` in the filename is just a label; the schema must still specify scale, offset, BOM, delimiter, and quoting.

### 13.6. CSV formula injection is separate from locale

When exporting user-supplied text into CSV opened by spreadsheets, cells starting with `=`, `+`, `-`, or `@` may be interpreted as formulas by some spreadsheet applications depending on version/settings. Standard CSV quoting **is not complete protection against formula injection**.

For spreadsheet-bound files, apply an untrusted-text export policy suited to the target application. Never “fix” it by replacing minus signs inside numeric values, as that breaks negative numbers. Separate **numeric schemas** from **user-supplied text**.

## 14. JSON: Numbers Are Invariant, Dates/Times Are Usually Strings

JSON has its own numeric grammar: dot decimal separator, no thousands commas, and no `NaN`/`Infinity` literals. JSON also **has no built-in DateTime type**: APIs typically represent timestamps as strings by contract.

```json
{
  "id": "A",
  "amount": 1234.50,
  "occurred_at": "2026-12-04T07:30:00Z",
  "currency": "VND"
}
```

### 14.1. Do not quote a number merely because it was locale-formatted

These two lines mean different things:

```json
{"amount": 1234.50}
{"amount": "1.234,50"}
```

The first holds a JSON number. The second holds a **JSON string** formatted for a specific human locale. If an API expects a numeric type and receives a string, it should return a schema error or follow a documented rule—never silently parse using the server's current culture.

### 14.2. Use a serializer; never build JSON with `echo`

In PowerShell:

```powershell
$payload = [pscustomobject]@{
    Id = 'A'
    Amount = [decimal]1234.5
    OccurredAt = [DateTimeOffset]::UtcNow.ToString(
        'o', [Globalization.CultureInfo]::InvariantCulture
    )
}

$payload | ConvertTo-Json -Compress -Depth 4
```

A JSON serializer handles quoting, escaping, and object structure far more reliably than string concatenation `'{"amount": ' + ...`. Still, **test special numeric values, large integers, decimal precision, and `DateTimeOffset`** on the target runtime; every serializer has version- and type-specific contracts.

Never pipe `Format-Table` into `ConvertTo-Json`: display formatting objects are not your original domain data.

### 14.3. JSON numbers do not have infinite precision

JSON grammar allows arbitrary-length digits, yet **receiving applications** often parse numbers as IEEE-754 doubles, losing precision on huge integers or long decimals. To preserve exact currency values or long IDs, consider:

- Integer minor units within the range supported by all sides.
- Decimals with compatible serializer/parser contracts.
- Canonical numeric strings with explicit grammar, parsed into exact decimal/integer types on receipt.

Never assume “JSON number” preserves arbitrary decimal precision everywhere.

### 14.4. JSON Lines and machine-readable logs

For programs streaming multiple events via stdout, **JSON Lines** works well: one complete JSON object per line, UTF-8 encoded, consistent schema:

```jsonl
{"event":"started","at":"2026-12-04T07:30:00Z"}
{"event":"completed","at":"2026-12-04T07:30:03Z","rows":12}
```

When stdout is consumed by a JSON Lines parser, a banner line like `Starting...` or a locale-formatted date outside JSON breaks the pipeline. Route diagnostics to **stderr/separate log streams** and keep stdout strictly for protocol data.

## 15. Encoding and Format Must Both Be Right

Suppose a CSV uses invariant numbers and RFC 3339 timestamps, yet its header contains Vietnamese:

```csv
mã_hồ_sơ,số_lượng,thời_điểm
A,12,2026-12-04T07:30:00Z
```

If the writer used UTF-8 while the reader defaults to another code page, **column names break** even though the numbers and timestamps are valid ASCII. Conversely, if encoding is valid UTF-8 yet dates use `04/12/2026` without specifying day/month order, the parser still cannot parse reliably.

### 15.1. Three layers to check separately

1. **Bytes → characters:** is the file/stream UTF-8, UTF-16LE, or another code page?
2. **Characters → fields:** what are the CSV/JSON delimiters, quotes, and escapes?
3. **Fields → typed values:** what are the numeric grammar, timestamp grammar, timezone, and types?

A file can pass the first two layers and fail at the third. Never label swapped day/month or 1,000x scaled numbers an “encoding bug” without checking layer 3.

### 15.2. UTF-8 with BOM vs. without BOM

UTF-8 can be written **without BOM** or starting with the three BOM bytes `EF BB BF`. Both are valid in supporting apps, yet simple tools may treat the BOM as a `U+FEFF` character attached to the first column name.

Therefore file schemas should specify a clear **UTF-8 BOM policy**. Never simply write “UTF-8 file” assuming every parser handles BOMs identically.

### 15.3. Windows PowerShell 5.1 and PowerShell 7 have different defaults

Across common text-output paths:

| Tool / version | Behavior to verify |
| --- | --- |
| Windows PowerShell 5.1 `>` / `Out-File` | Typically defaults to UTF-16LE for PowerShell object output |
| Windows PowerShell 5.1 `-Encoding utf8` | Typically creates UTF-8 **with BOM** |
| PowerShell 7+ many text cmdlets | Typically default to UTF-8 **without BOM** |
| PowerShell 7.4+ direct native stdout redirect | Supports preserving native stdout byte streams in applicable cases |
| `cmd.exe` / console apps | Can depend on console code page, app stream logic, and version |

Never assume the same export command produces identical bytes on PS5.1 and PS7. Specify encoding explicitly and **inspect leading/trailing file bytes** on the real runtime.

### 15.4. Writing explicit UTF-8 without BOM via .NET from PowerShell

The example below **creates/overwrites a file in the working directory**; run only in a test directory:

```powershell
$text = "id,amount,occurred_at`nA,1234.50,2026-12-04T07:30:00Z`n"
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText('./machine-data.csv', $text, $utf8NoBom)
```

In PowerShell double-quoted strings, ``n` emits LF. `UTF8Encoding($false)` tells the encoder **not to emit a BOM**. Numbers and datetimes were already normalized before writing; encoding never fixes field schemas.

**Note:** `WriteAllText` **overwrites the entire file**; for appending or crash-safe writes, design dedicated file handling (temp file, atomic rename where supported, flush, rollback) per system requirements.

### 15.5. Correct characters in the terminal do not guarantee correct bytes in a file

A terminal may render Vietnamese properly via its host decoder while a redirected `>` file uses another encoding. A program may write to console via one API and to a pipe via another; Windows Console/Terminal, ConPTY, and native tools use distinct I/O paths.

To verify a data protocol, inspect the **actual file or byte stream received by the consumer**, not just text on screen.

### 15.6. Unicode normalization and Unicode digits

Two Unicode strings can look identical while having different code point sequences (e.g., precomposed accented letter vs. base letter + combining mark). Some systems also support **Unicode digits** beyond ASCII `0-9`.

If a numeric protocol requires ASCII `0-9`, **validate against that exact character set** rather than accepting anything that looks numeric. If multiple Unicode forms are accepted, document normalization and parser rules explicitly; never blindly swap visually similar characters, which can alter meaning.

## 16. Pipelines and stdout: Do Not Let Machine Data Depend on Terminals

In shells, **stdout** is frequently piped to another program, redirected to a file, or captured by CI. When stdout acts as a data protocol, never mix in:

- Profile greetings or banners.
- Weekday/month names translated into host locale.
- Numbers formatted with operator culture grouping separators.
- Progress status lines.
- Unstructured warnings or debug messages.

### 16.1. PowerShell pattern: return objects, then serialize

```powershell
function Get-MachineRecord {
    [CmdletBinding()]
    param()

    Write-Verbose 'Collecting a demo record'

    [pscustomobject]@{
        Id = 'A'
        Amount = [decimal]1234.5
        OccurredAt = [DateTimeOffset]::UtcNow.ToString(
            'o', [Globalization.CultureInfo]::InvariantCulture
        )
    }
}

Get-MachineRecord | ConvertTo-Json -Compress -Depth 4
```

`Write-Verbose` uses a diagnostic stream rather than injecting `"Collecting..."` into the Success pipeline. `ConvertTo-Json` receives a structured object with an explicit offset timestamp string per example contract.

**Never** call `Write-Output 'Started'` before emitting the object if callers expect **only one JSON object** on stdout.

### 16.2. In Bash, reserve stdout for data and stderr for logs

```sh
#!/bin/sh
set -eu

printf 'Starting export\n' >&2
printf 'id,amount,occurred_at\n'
printf 'A,1234.50,2026-12-04T07:30:00Z\n'
```

This example writes fixed CSV on stdout and progress messages on stderr. When piping stdout to a parser, `Starting export` does not pollute CSV records.

This alone is **not enough** for a production script: real producers must validate inputs, time, permissions, exit status, and encoding. `set -e` also has shell-context exceptions and does not replace explicit error handling.

### 16.3. Producer and consumer locales must align with the contract

Suppose a producer emits `1234.50` per invariant schema, yet the consumer invokes a decimal-comma locale parser without configuration. The consumer will reject or misinterpret values.

The fix is not “set every host to identical regional settings”, but rather:

1. Producer **formats per schema**, not UI locale.
2. Consumer **parses per schema**, not host culture.
3. Parsed values remain properly typed as numbers/dates.
4. UI layer formats per viewer's locale when needed.

When importing **localized** human-created files, name the source culture explicitly, convert at the **system boundary**, and store canonical values thereafter.

### 16.4. Logs may need timestamp, offset, and timezone identifier

In distributed systems, many logs use UTC timestamps for event ordering. However, applications managing **local schedules** often must store timezone IDs and timezone rule versions too when historical reconstruction or future scheduling matters.

Never treat a hand-written `UTC+7` string as a reliable timezone ID for all appointments. For schedulers, use proper zone-data APIs instead of manually adding/subtracting hours.

### 16.5. Exit codes matter as much as format

A producer can print several valid CSV/JSON lines and then fail halfway through. If the consumer reads existing lines without checking exit status, it may store **incomplete data** while believing the job succeeded.

In Bash pipelines, `pipefail` (where supported) catches upstream stage failures; POSIX `sh` does not guarantee `pipefail`. In PowerShell, distinguish cmdlet errors, terminating/non-terminating errors, and `$LASTEXITCODE` for native executables. Valid syntax **never replaces checking execution status**.

## 17. Boundary Design: Parse Once, Validate Strictly, Process by Type

To prevent locales from accidentally altering outcomes, structure pipelines as:

1. **Declare input contract**: encoding, fields, number/date grammars, timezone, and bounds.
2. **Validate** grammar and value ranges.
3. **Parse exact** into numeric/date/time types.
4. **Compute using typed values**, not locale-formatted strings.
5. **Serialize under an invariant output contract**; apply reader culture only at the final UI step.
6. **Report structured errors**, without guessing or silently substituting defaults for invalid inputs.

### 17.1. Numeric parser with ASCII grammar and up to two decimal places

PowerShell example accepting signed decimal amounts with dot separator and no thousands grouping:

```powershell
function Convert-Amount2 {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Text
    )

    if ($Text -cnotmatch '^[+-]?[0-9]+(?:\.[0-9]{1,2})?$') {
        throw 'Invalid amount grammar: expected digits and optional .dd.'
    }

    $inv = [Globalization.CultureInfo]::InvariantCulture
    $styles = [Globalization.NumberStyles]::AllowLeadingSign -bor
              [Globalization.NumberStyles]::AllowDecimalPoint

    $result = [decimal]0
    if (-not [decimal]::TryParse($Text, $styles, $inv, [ref]$result)) {
        throw 'Amount out of Decimal range or otherwise invalid.'
    }

    $result
}

Convert-Amount2 -Text '1234.50'
```

This separates **textual grammar validation** from **numeric range validation**. It rejects `1,234.50`, `1234,50`, non-ASCII Unicode digits, and more than two fractional digits.

Business policies—**whether negatives are allowed, max amount, leading zeros, or zero amounts**—still must be stated explicitly. This provides a tight grammar, not a complete financial validator.

### 17.2. Parsing a calendar date without inventing a timezone

```powershell
$culture = [Globalization.CultureInfo]::InvariantCulture
$style = [Globalization.DateTimeStyles]::None

$day = [datetime]::ParseExact(
    '04/12/2026',
    'dd/MM/yyyy',
    $culture,
    $style
)

$day.ToString('yyyy-MM-dd', $culture)
$day.Kind
```

This is intentional: input is **pre-specified as day/month/year**, so the parser does not guess from host culture; afterward it extracts only the **calendar date**. `DateTime.Kind` without timezone context is typically `Unspecified`. Never assume a calendar date string is automatically a UTC instant.

If a user selects a date in a region and you need a deadline instant, obtain the **timezone and cutoff rule** first before converting the date to an instant.

### 17.3. Never “fix” invalid input with global character replacements

Risky pattern:

```powershell
# DO NOT USE to parse numbers from schema-unknown input:
# $number = [decimal]($text.Replace(',', '.'))
```

It can turn `1,234` into `1.234` when the source meant one thousand two hundred thirty-four, or break `1,234.50` into a two-dot string. Similarly, slicing `04/12/2026` by fixed character positions without confirming schema can swap month and day.

If the source is confirmed `de-DE`, parse under `de-DE`, validate grammar and grouping per source contract, and then convert to a numeric type. **Never guess culture from isolated punctuation marks.**

### 17.4. Distinguish `invalid` from `missing`

An empty CSV cell may mean missing data; `N/A` may be a sentinel; `1234,50` may be valid in the file's culture or a **format error** in an invariant file. Never collapse all three into numeric `0`.

Contracts should specify:

- Is the field required?
- Is an empty string allowed?
- What does `null` mean?
- Should malformed fields drop the record, fail the whole file, or route to quarantine?
- How to log errors without leaking sensitive payloads?

A well-designed importer logs **record ID, failing field, error kind, and logical line number** (when known), rather than merely `"parse failed"`.

### 17.5. Checking idempotency and round-trips

For parsed and serialized numbers, a helpful check is:

```text
parse(serialize(value)) == value
```

Comparisons must account for **precision, scale, and timezone**. Formatting a multi-decimal value with `F2` rounds it, so it will not round-trip to the exact original value. Converting `+07:00` to `Z` changes string representation while preserving the instant, so compare by **instant** rather than raw strings.

### 17.6. Canonical strings help caching and signatures, yet are not enough alone

When hashing, signing, or byte-comparing files, all parties must agree on:

- Field order and field names.
- Canonical numeric form (scale, negative sign, leading zeros, exponent).
- Timestamp form (UTC/offset, precision, suffix).
- Encoding and BOM.
- Unicode normalization, newlines, whitespace.

Choosing `InvariantCulture` alone does not turn an arbitrary JSON object into a standardized **canonical serialization**. When digital signatures are required, adopt an explicitly specified canonicalization scheme and algorithm.

## 18. Troubleshooting Table for Real-World Environments

| Symptom | Likely cause | Inspection & fix |
| --- | --- | --- |
| `1,234` parsed as `1.234` instead of `1234` | Decimal and grouping separators confused | Confirm source culture; parse exact per schema |
| Report matches on Machine A, diverges on B | Processes use different default cultures | Format/parse invariant for machine data |
| Currency value rounds unexpectedly | Binary float used or insufficient format precision | Use `Decimal`/minor units; define rounding |
| Excel CSV splits into wrong columns | Different delimiter (comma/semicolon) or quoted fields | Confirm CSV dialect; use a real CSV parser |
| Negative numbers treated as text | Minus sign or negative style differs from grammar | Mandate ASCII minus or matching culture parser |
| Vietnamese column names look garbled | UTF-8 decoded with another code page | Inspect byte encoding, BOM, and decoder |
| First header starts with `U+FEFF` | BOM retained as data by parser | Handle BOM per file contract |
| `12/04/2026` produces wrong month | Day/month order unspecified | Use `yyyy-MM-dd` or `ParseExact` with source format |
| Timestamp off by seven hours | Local time interpreted as UTC or vice versa | Store offset/zone; convert instants intentionally |
| `2026-12-04T14:30:00` differs across hosts | Missing timezone | Require offset/UTC or local date-time + zone model |
| 9:00 AM job shifts during DST change | Added 24h instead of local zone calendar day | Use timezone library and local schedule |
| Local time rejected by parser | Time falls in a DST spring-forward gap | Define gap-handling policy |
| Local time maps to two instants | Ambiguous fall-back overlap | Require offset or disambiguation policy |
| Timestamps with `+07:00` sort out of order | Lexical string sort across differing offsets | Parse as instants or normalize to UTC |
| `date -d` works on Linux, fails on macOS | GNU-specific flag | Use platform-appropriate options or datetime API |
| `LC_NUMERIC=C` has no effect | `LC_ALL` is overriding it | Check locale precedence; set env on right command |
| Changed `LANG`, month names unchanged | `LC_TIME`/`LC_ALL` overrides or locale missing | Run `locale`; check installed locales |
| `Get-Culture` differs from `Get-UICulture` | Formatting culture and UI culture are separate | Pick the culture intended for the task |
| CMD `%DATE:~...%` extracts wrong offsets | Regional settings changed date layout | Never slice local date strings for machine timestamps |
| Logs mix localized dates into JSON | Banners/debug text sent to data stdout | Keep stdout for schema, stderr/Verbose for diagnostics |
| PowerShell 5.1 writes unexpected UTF-16LE | Default `Out-File`/redirection encoding | Specify encoding explicitly; test version |
| Valid UTF-8 file fails number parsing | Encoding is right, decimal grammar is wrong | Inspect typed parsing layer, not just bytes |
| Epoch timestamp off by 1000x | Seconds confused with milliseconds | Declare units in schema; validate bounds |
| Converting to UTC shifts calendar date | Timezone crosses midnight boundary | Determine business zone before extracting date |
| `"10"` sorts before `"2"` | Lexical string sort instead of numeric | Parse numbers and sort numerically |
| `1234.50` becomes `1234.5` in JSON round-trip | Serializer changes textual scale representation | Distinguish numeric value from textual canonicalization |
| Parser accepts `NaN`, JSON fails | JSON number grammar forbids `NaN` | Specify `null`/status or numeric bounds |

### 18.1. Sequence diagnostics to avoid guesswork

1. **Reproduce exact input**: keep original file, encoding, newlines, and failing sample record.
2. **Confirm schema**: was a source locale or invariant format specified?
3. **Inspect execution environment**: shell, locale/culture, timezone, PowerShell/runtime version, tool version.
4. **Separate three layers**: bytes → fields → typed values; which layer failed?
5. **Test with an exact parser** on one minimal record to validate your hypothesis.
6. **Fix at the right boundary** (producer or consumer), without altering machine-wide regional settings.
7. **Run regression tests** with representative data across two cultures and two timezones.

Never change CSV delimiter, locale, timezone, encoding, and parser simultaneously before isolating the root cause—otherwise you cannot tell which change fixed it.

### 18.2. Safety rules when logging malformed data

Logs should record reasons such as `Invalid decimal format in amount field`, record identifier, and stage name. Never dump passwords, tokens, PII, or full sensitive CSV rows into logs merely to debug locale. Malformed data **is no less sensitive**.

## 19. Lab: Testing Numbers and Dates Without Changing Regional Settings

These exercises are designed **without altering system-wide locale, editing the registry, or requiring administrator privileges**. Choose PowerShell on Windows or Bash on POSIX depending on your environment. File-writing examples state explicit paths and must run in a **test directory holding no valuable data**.

### 19.1. Experiment A — Two cultures, one numeric value

In PowerShell:

```powershell
$v = [decimal]1234.5
$a = [Globalization.CultureInfo]::GetCultureInfo('en-US')
$b = [Globalization.CultureInfo]::GetCultureInfo('de-DE')
$inv = [Globalization.CultureInfo]::InvariantCulture

[pscustomobject]@{
    US      = [string]::Format($a, '{0:N2}', $v)
    Germany = [string]::Format($b, '{0:N2}', $v)
    Machine = [string]::Format($inv, '{0:F2}', $v)
}
```

What to observe:

1. **The value `$v` never changes** across the three formats.
2. Grouping and decimal separators can differ.
3. The machine string comes from invariant culture with **no thousands grouping**.
4. For further calculations, use `$v`, never the formatted strings.

### 19.2. Experiment B — Valid and invalid parses under one grammar

In PowerShell, run:

```powershell
$inputCases = @(
    '1234.50',
    '1,234.50',
    '1234,50',
    '-24.75',
    '12.345',
    'NaN',
    ''
)

foreach ($inputText in $inputCases) {
    try {
        $value = Convert-Amount2 -Text $inputText -ErrorAction Stop
        "{0}: OK -> {1}" -f $inputText, $value.ToString(
            'F2', [Globalization.CultureInfo]::InvariantCulture
        )
    }
    catch {
        "{0}: INVALID" -f $inputText
    }
}
```

**Prerequisite:** `Convert-Amount2` from section 17.1 must be defined in the **same session**, as this snippet invokes it. These are synthetic exercise inputs containing no personal data.

Expected results: `1234.50` and `-24.75` succeed; `1,234.50`, `1234,50`, `12.345`, `NaN`, and empty string fail the chosen grammar/scale. To permit three decimal places, **update the contract and tests** rather than patching the parser ad hoc.

### 19.3. Experiment C — One instant, two offsets

In PowerShell:

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$style = [Globalization.DateTimeStyles]::None
$pattern = "yyyy-MM-dd'T'HH:mm:sszzz"

$a = [DateTimeOffset]::ParseExact(
    '2026-12-04T14:30:00+07:00', $pattern, $inv, $style
)
$b = [DateTimeOffset]::ParseExact(
    '2026-12-04T07:30:00+00:00', $pattern, $inv, $style
)

"Same instant: $($a.Equals($b))"
"A in UTC: $($a.ToUniversalTime().ToString('o', $inv))"
```

Result is **`Same instant: True`** because both timestamps represent the same instant with different offsets. Change `07:30:00` to `08:30:00` in `$b` to observe the difference.

### 19.4. Experiment D — Ambiguous date without format specification

In PowerShell:

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$styles = [Globalization.DateTimeStyles]::None
$raw = '04/12/2026'

$dayFirst = [datetime]::ParseExact($raw, 'dd/MM/yyyy', $inv, $styles)
$monthFirst = [datetime]::ParseExact($raw, 'MM/dd/yyyy', $inv, $styles)

"Day-first:   $($dayFirst.ToString('yyyy-MM-dd', $inv))"
"Month-first: $($monthFirst.ToString('yyyy-MM-dd', $inv))"
```

Expected output:

```text
Day-first:   2026-12-04
Month-first: 2026-04-12
```

This proves practically that **the same text string can mean two different calendar dates**. Without knowing the source order, no heuristic can always guess right.

### 19.5. Experiment E — Bash scoping locale to a single command

In Bash/POSIX shell with `date` and `locale`:

```sh
printf 'Active locale:\n'
locale

printf 'UTC timestamp for a machine:\n'
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'

printf 'Human-oriented date in current locale:\n'
date '+%a %b %d %Y'
```

Do not modify `LANG` or `LC_ALL` session-wide. The UTC line uses fixed numeric formatting; the human-oriented line varies by system and installed locale. If a minimal `date` lacks a directive, note the tool limitation rather than forcing broken output.

### 19.6. Experiment F — Ensuring logs do not pollute stdout

Save this into a `.sh` script in your exercise directory if POSIX `sh` is available:

```sh
#!/bin/sh
printf 'Diagnostic: producing one record\n' >&2
printf 'id,amount\nA,1234.50\n'
```

When redirecting stdout to a CSV file, the `Diagnostic` line still goes to stderr/terminal and **does not enter the CSV**. Actual invocation depends on script path and executable permissions; no elevated privileges or system changes are needed.

In PowerShell, follow the same principle by sending objects to the Success stream and diagnostics to `Write-Verbose`/`Write-Warning` or another diagnostic stream, never printing log strings before JSON.

### 19.7. Experiment G — Machine-language-independent timestamp filename

In PowerShell:

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$stamp = [DateTimeOffset]::UtcNow.ToString(
    "yyyyMMdd'T'HHmmss'Z'", $inv
)

"report-$stamp.json"
```

This command **only prints a filename string** without creating files. It avoids `%DATE%` and localized month names. Second-level precision alone may be insufficient for uniqueness across concurrent jobs.

### 19.8. After each experiment, ask yourself

- Which values are typed numbers/dates/times, and which are already strings?
- Does any component depend on the current host culture?
- Does the timestamp include an offset/zone and truly identify an instant?
- Do stdout records conform to the machine parser schema?
- Did any operation write files, mutate persistent environment, or mask errors?
- If run under a different locale or in headless CI without a TTY, is machine-readable output still identical?

## 20. Self-Check Exercises with Answers

### Exercise A — What number is `1,234`?

**Question:** a service receives `1,234` from an external system without knowing source locale. Should it treat it as `1234` or `1.234`?

**Answer:** **never guess**. Both meanings exist in valid conventions. Clarify the source format, or reject ambiguous inputs and require the producer to adopt an agreed invariant grammar.

### Exercise B — Decimal point for machine data

You have `[decimal]1234.5` in PowerShell and want fixed text `1234.50` with no thousands grouping. What do you use?

**Sample answer:**

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
[string]::Format($inv, '{0:F2}', [decimal]1234.5)
```

Note that `F2` rounds numbers with more than two fractional digits; apply only when schema explicitly defines that scale and rounding.

### Exercise C — Does UI culture imply timezone?

A user picks culture `vi-VN` on a host running in Europe. Can you infer the machine clock is UTC+07:00?

**Answer:** no. **Culture** governs formatting/language, whereas **timezone** determines regional offset at a given instant. Read timezone from the system or explicit business data—never infer from culture.

### Exercise D — Is `04/12/2026` an invariant date?

**Question:** is `04/12/2026` safe to send across regional APIs without additional metadata?

**Answer:** no. It can mean **December 4** or **April 12**. For Gregorian calendar dates, use `2026-12-04`; for instants, use offset/UTC timestamps or explicit local time + zone schemas.

### Exercise E — Does a calendar date imply an instant?

An API receives date-only `2026-12-04` for a birthdate. Should it immediately convert that to `2026-12-04T00:00:00Z` and treat them as equivalent?

**Answer:** no. A birthdate is a **calendar date**, carrying no time or timezone. Attaching `00:00Z` injects fabricated information that can shift the displayed date in other timezones. Keep it as a calendar date type.

### Exercise F — Do two timestamps represent the same instant?

```text
2026-12-04T14:30:00+07:00
2026-12-04T07:30:00Z
```

**Answer:** yes. Both denote the same instant; differing offsets shift the wall-clock hour. Parse into `DateTimeOffset`/instant objects to compare rather than comparing raw strings.

### Exercise G — Is lexical sorting safe for timestamps?

Logs contain timestamps mixing `Z`, `+07:00`, and `-05:00`. Can lexical sorting reliably determine which event occurred first?

**Answer:** not by default. With differing offsets, **character order does not guarantee chronological order**. Parse, normalize to UTC, and compare instant values. Text sorting works only when formats are fully normalized (identical timezone, precision, and width).

### Exercise H — Offsets vs. timezone rules

A system needs a recurring job at “8:00 AM in Berlin every day”. Can it store a fixed `+01:00` instead of a timezone identifier?

**Answer:** unsuitable if the schedule must follow local wall-clock time across DST changes. An offset describes one instant's shift; the scheduler needs **timezone rules** plus gap/fold policies.

### Exercise I — Why isn't adding 24 hours always adding one calendar day?

**Answer:** regions observing daylight saving time have calendar days lasting **23 or 25 hours** during clock transitions. A 24-hour timeout is a duration; 9:00 AM the next day is a local calendar/timezone calculation.

### Exercise J — UTC timestamp in Bash

**Question:** write a common POSIX/Bash command to emit a numeric UTC timestamp formatted `yyyy-MM-ddTHH:mm:ssZ` without month names.

**Answer:**

```sh
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Output reflects **actual runtime clock**, not a static date. Verify `date` flags on the target platform rather than assuming GNU options exist on BSD/macOS.

### Exercise K — Does `LC_NUMERIC=C` always beat `LC_ALL`?

Suppose a job sets `LC_ALL=de_DE.UTF-8` and then passes `LC_NUMERIC=C` for one command. Will numeric formatting reliably switch to C?

**Answer:** no. Under standard POSIX rules, `LC_ALL` when set **outranks** other `LC_*` variables. Use `LC_ALL=C command` when the whole command should run in `C`, or manage variables intentionally across the precedence chain.

### Exercise L — Does the `C` locale also solve Unicode?

A script reads UTF-8 Vietnamese data. Should you set `LC_ALL=C` for the entire program assuming no side effects?

**Answer:** no. The C locale alters multibyte handling, collation, and messages. When invariant number formatting is needed, use explicit culture-controlled formatters/parsers or a verified UTF-8 locale.

### Exercise M — Using `%DATE:~...%` in filenames

A batch script builds filenames from fixed offsets of `%DATE%`. It works on the author's host yet fails on another.

**Answer:** `%DATE%` is a **regional display string** with no universal cross-host grammar. Use a real datetime API—such as PowerShell `DateTimeOffset.UtcNow`—and format filenames invariantly without invalid characters like `:`.

### Exercise N — Comma CSV and decimal comma

A file contains:

```text
A,1234,50
```

**Question:** if the CSV schema defines two columns `id` and `amount`, will this parse cleanly?

**Answer:** no. A standard comma-delimited parser reads **three fields**. Fix delimiter and quoting, and define numeric grammar. If decimal commas are unavoidable, pick a semicolon dialect with an explicit locale parser or quote per CSV rules and parse under source culture.

### Exercise O — Quoting CSV fields containing commas

Inspect:

```csv
A,"Hello, world",1234.50
```

**Answer:** this has **three fields** in standard CSV dialects, because the comma inside quotes belongs to the description field. Never parse arbitrary CSV by splitting on every comma.

### Exercise P — JSON number vs. JSON string

Distinguish:

```json
{"value": 1234.50}
{"value": "1.234,50"}
```

**Answer:** the first contains a **JSON number**; the second contains a **JSON string**. An automated parser should not silently coerce localized strings into numbers when the API contract requires a number.

### Exercise Q — Does UTF-8 guarantee valid numbers?

A CSV is verified valid UTF-8, yet `1.234,50` is parsed as a different number. Is encoding necessarily the cause?

**Answer:** no. That is likely a **locale/number grammar** mismatch despite valid encoding. Inspect bytes → CSV fields → typed numeric values independently.

### Exercise R — UTF-8 BOM in the first header column

A parser sees the first column name as `U+FEFFid` instead of `id`. What is the likely cause?

**Answer:** the file has a **UTF-8 BOM** that the parser did not recognize/strip per policy. Agree on BOM handling and use a compatible parser—never patch headers by randomly stripping invisible Unicode characters.

### Exercise S — Epoch timestamp without units

An API sends `1764833400000` in a `timestamp` field. Can the caller be certain it is Unix milliseconds?

**Answer:** no. Systems use seconds, milliseconds, microseconds, or custom epochs. Read **unit and epoch from the schema** (e.g., name it `timestamp_ms`). Guessing units from digit length risks bugs or overflows.

### Exercise T — Log line corrupting JSON Lines

A script writes:

```text
Starting report...
{"id":"A","amount":1234.50}
```

to **stdout**, while the caller expects every line to be a JSON object. What is wrong?

**Answer:** `Starting report...` **is not JSON**, breaking the JSON Lines contract. Move status messages to stderr/Verbose/Information streams and reserve stdout solely for schema-serialized JSON records. Callers must still check exit codes in case the producer fails mid-stream.

## 21. Checklist for Formatting Numbers, Dates, Times, and Automated Data

### 21.1. Before receiving data

- **Data source:** are numbers/dates human-entered or emitted by a system with a schema contract?
- **Culture:** do we know the **source** locale/culture rather than guessing from the local host?
- **Numeric grammar:** what is the decimal separator, are grouping separators allowed, and are signs, exponents, percentages, or units permitted?
- **Numeric type:** do we need `decimal`, integer minor units, or floating point? Are precision, range, rounding, and scale defined?
- **Date-only:** for calendar dates, are we avoiding arbitrary conversion to UTC timestamps?
- **DateTime:** are offset/UTC or timezone identifiers required per business model?
- **DST:** for local times, is there a gap/fold transition policy?
- **Epoch:** for integer timestamps, are epoch and units explicitly specified?
- **Encoding:** is the file/stream UTF-8 or another encoding, and is BOM allowed?
- **CSV dialect:** are delimiter, quote, escaped quote, embedded newlines, and headers specified?

### 21.2. During parsing and computation

- **Never infer from UI:** avoid relying on display strings from `Get-Date`, `%DATE%`, or terminal tables.
- **Parse exact:** specify culture/grammar explicitly rather than host-default parsers.
- **Validate:** reject nonexistent dates, out-of-range numbers, wrong precision, and ambiguous strings.
- **No blind replacements:** avoid globally swapping commas for dots or stripping all whitespace.
- **Numeric sorting:** parse to typed numbers before sorting/comparing instead of lexical sort.
- **Timestamp comparison:** normalize to instants across differing offsets.
- **Time zone:** apply zone rules rather than adding fixed offsets for future schedules.
- **Missing values:** distinguish missing, invalid, `0`, and `null`.
- **Data confidentiality:** avoid logging raw sensitive payloads when reporting parse failures.
- **No shell command concatenation:** keep external values as typed parameters/records rather than assembling strings for `eval`/`cmd /c`.

### 21.3. When exporting data for downstream systems

- **Machine format:** no digit grouping, fixed decimal grammar, uniform timestamp layout?
- **UTC/offset:** if timestamps represent instants, are offset/UTC mandated?
- **Precision:** are fractional-second precision, rounding mode, and numeric scale specified?
- **Serialize:** using real JSON/CSV serializers rather than string concatenation or display tables?
- **Object data:** avoiding `Format-Table`/`Write-Host` before PowerShell pipeline serialization?
- **stdout:** keeping stdout strictly protocol-compliant and routing warnings/progress to diagnostics?
- **Exit status:** if the producer fails after emitting partial output, can the caller detect it?
- **Byte encoding:** verified BOM, newlines, and Unicode handling per receiver requirements?
- **Versions:** tested behavior differences across PowerShell 5.1/7 or GNU/BSD?
- **Compatibility:** tested under at least one decimal-comma culture and one decimal-point culture?
- **Consistency:** do identically named fields share identical units/formats across files and API versions?

### 21.4. System-boundary validation flowchart

```mermaid
flowchart TD
    A["Receive bytes from file / pipe / API"] --> B{"Encoding clear and decodes strictly?"}
    B -->|"No"| X["Report encoding error; do not guess"]
    B -->|"Yes"| C{"Delimiter / JSON / schema valid?"}
    C -->|"No"| Y["Report record format error"]
    C -->|"Yes"| D{"Numeric and DateTime grammars valid?"}
    D -->|"No"| Z["Report typed parse error + field"]
    D -->|"Yes"| E["Keep typed Decimal / Date / Instant"]
    E --> F["Compute, compare, process"]
    F --> G{"Target is UI or machine?"}
    G -->|"UI"| H["Format using user's culture and zone"]
    G -->|"Machine"| I["Serialize invariant + fixed timezone/encoding"]
    I --> J["Verify schema and exit status"]
```

This diagram outlines **responsibility boundaries**. Applications may choose different libraries or formats provided contracts are consistent and tested. The goal is not forcing every system onto one command, but **separating typed numeric/date values, display formatting, serialization, and runtime environment**.

**Conclusion:** Human-oriented number and date formats vary heavily by locale and culture, whereas data exchanged between programs requires an **invariant, semantically explicit, validated contract**. Numbers need explicit decimal grammar and precision; calendar dates have no inherent timezone; instant timestamps need offsets/UTC; local schedules need timezone rules when DST applies. CSV/JSON must specify delimiters, quoting, number/date schemas, and encoding; PowerShell, CMD, and Bash must avoid machine-dependent default output. By **parsing at the boundary, computing with typed values, formatting only for display, and serializing invariantly for machines**, cross-platform scripts and pipelines become unambiguous, testable, and maintainable.
