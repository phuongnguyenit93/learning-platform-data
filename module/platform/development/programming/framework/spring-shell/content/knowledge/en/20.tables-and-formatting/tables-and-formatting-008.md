# Numeric Values, Dates/Times, and Consistent Formatting Conventions

A CLI table may contain quantities, monetary amounts, percentages, and update timestamps. If every command converts these values into strings in its own way, users encounter inconsistent representations of the exact same data. For instance, the same amount of money might appear as `1234567.5`, `1,234,567.50`, or `1.234.567,50` depending on locale and formatting logic.

To keep output readable and trustworthy, retain values in appropriate Java types, choose explicit locales and time zones, define rounding rules, and format at the presentation layer. Spring Shell 4.0.4 provides table models, formatters, and aligners to apply these conventions column by column.

## 1. Keep Data Typed Before Formatting

Do not convert every value to `String` immediately upon reading from a database or receiving from a service. Preserving data types supports accurate arithmetic, comparisons, and validation; convert to strings only when preparing display output.

| Data type | Appropriate Java type | Reason |
|---|---|---|
| Countable integers | `int`, `long`, `Integer`, `Long` | No fractional part |
| Decimals requiring precision | `BigDecimal` | Explicit control over scale and rounding |
| Currency | `BigDecimal` with currency code | Avoids `double` binary floating-point errors and identifies the unit |
| Percentages | `BigDecimal` or suitable numeric type | Can be stored as a ratio `0.125` and rendered as `12.5%` |
| Calendar dates | `LocalDate` | No time-of-day or time zone |
| Local date-times | `LocalDateTime` | Has date and time, but does not identify a global instant |
| Global timestamps | `Instant` | Represents a point on the UTC timeline |
| Timestamps with time zone | `ZonedDateTime` or `OffsetDateTime` | Preserves zone or offset information when needed |

For example, money should not be stored as `double`:

```java
double price = 0.1 + 0.2;
System.out.println(price); // may print 0.30000000000000004
```

Instead, use `BigDecimal` constructed from strings:

```java
BigDecimal price = new BigDecimal("0.30");
BigDecimal quantity = new BigDecimal("3");
BigDecimal total = price.multiply(quantity);
```

Do not construct `BigDecimal` from `double` when exact decimal representation is required. `new BigDecimal("0.1")` represents the exact decimal value intended; `new BigDecimal(0.1)` retains `double`'s approximate binary representation.

## 2. Locale Determines Decimal Separators and Grouping

A locale defines language and regional conventions when displaying numbers, dates, times, or currencies. The same value `1234567.89` renders differently across locales:

| Locale | Example formatted number |
|---|---|
| `vi-VN` | `1.234.567,89` |
| `en-US` | `1,234,567.89` |
| `de-DE` | `1.234.567,89` |

Use `NumberFormat` rather than manually inserting dots or commas:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

Locale locale = Locale.forLanguageTag("vi-VN");
NumberFormat numberFormat = NumberFormat.getNumberInstance(locale);
numberFormat.setGroupingUsed(true);
numberFormat.setMinimumFractionDigits(2);
numberFormat.setMaximumFractionDigits(2);

String text = numberFormat.format(new BigDecimal("1234567.89"));
// Example: 1.234.567,89
```

Do not rely on `Locale.getDefault()` if output needs to stay consistent across developer machines, servers, and CI. Read the locale from user or application configuration and pass it explicitly to the formatter.

`NumberFormat` is mutable and not thread-safe. If a command bean is a singleton that may be invoked concurrently, do not share a single `NumberFormat` instance across threads. Create the formatter per invocation, or manage it per thread if reuse is truly necessary.

## 3. Formatting Currency with Currency and BigDecimal

Currency requires both a numeric value and a currency unit. Do not infer currency solely from locale if business logic spans multiple countries or currencies.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

Locale locale = Locale.forLanguageTag("vi-VN");
Currency currency = Currency.getInstance("VND");

int fractionDigits = Math.max(currency.getDefaultFractionDigits(), 0);
BigDecimal amount = new BigDecimal("1234567.895")
        .setScale(fractionDigits, RoundingMode.HALF_UP);

NumberFormat currencyFormat = NumberFormat.getCurrencyInstance(locale);
currencyFormat.setCurrency(currency);
currencyFormat.setMinimumFractionDigits(fractionDigits);
currencyFormat.setMaximumFractionDigits(fractionDigits);
currencyFormat.setRoundingMode(RoundingMode.HALF_UP);

String displayAmount = currencyFormat.format(amount);
```

For `VND`, the default fraction digits from currency metadata is typically `0`; for other currencies, this count can differ. If business rules define a custom scale, apply that rule rather than assuming every currency uses two decimal places.

When a table contains multiple currencies, display the currency code or symbol on each row. Never add `100 USD` and `100 EUR` directly just because both are `BigDecimal`. Aggregating across currencies requires an explicit conversion step with a defined exchange rate and rate timestamp.

## 4. Rounding Is a Business Rule

Number formatting can round values for display. Define rounding rules in the appropriate layer and do not let a display formatter silently decide calculation outcomes.

Example:

```java
BigDecimal raw = new BigDecimal("12.345");

BigDecimal halfUp = raw.setScale(2, RoundingMode.HALF_UP);   // 12.35
BigDecimal halfEven = raw.setScale(2, RoundingMode.HALF_EVEN); // 12.34
```

`HALF_UP` rounds toward the nearest neighbor and rounds away from zero on exact ties; `HALF_EVEN` rounds ties toward the even neighbor. The right mode depends on business contracts, accounting rules, and data types.

Distinguish three stages:

- Stored or intermediate values: retain full required precision.
- Business-rounded values: construct a new `BigDecimal` using the specified scale and rounding mode.
- Display strings: format the chosen value according to locale and display digit counts.

Never parse a formatted display string back into calculations. Grouping separators, currency symbols, and decimal markers are locale-dependent and unsuitable as computational representations.

## 5. Formatting Percentages Correctly

`NumberFormat.getPercentInstance(locale)` treats its input as a ratio and multiplies by 100 for display. Thus, `0.125` renders as `12,5%` under the Vietnamese locale.

```java
NumberFormat percentFormat = NumberFormat.getPercentInstance(locale);
percentFormat.setMinimumFractionDigits(1);
percentFormat.setMaximumFractionDigits(1);

String rate = percentFormat.format(new BigDecimal("0.125"));
// Example: 12,5%
```

If source data stores `12.5` meaning “12.5 percent” rather than the ratio `0.125`, convert it to a ratio before passing it to the percent formatter. Otherwise, the output becomes `1.250%`.

State the unit clearly in the column header, such as `Rate (%)`, so readers know the data is a percentage. Avoid mixing `0.125` and `12.5` within the same column.

## 6. Choosing Date/Time Types by Data Semantics

A calendar date and an instant in time are different concepts:

- `LocalDate`: a calendar date such as a birth date or invoice date, requiring no time zone conversion.
- `LocalDateTime`: a local date and time without an attached time zone. Use only when context determines the time zone elsewhere.
- `Instant`: an absolute point in time, suited for recording system events.
- `ZonedDateTime`: an instant paired with a time zone, such as `Asia/Ho_Chi_Minh`.
- `OffsetDateTime`: a date-time with a UTC offset such as `+07:00`, without full historical rules of an IANA region.

For system events, typically store `Instant` and apply a time zone when displaying. For birth dates, due dates, or report dates, use `LocalDate` when time-of-day has no meaning.

Do not attach an arbitrary `ZoneId` to a `LocalDateTime` and treat it as the original instant if the data never recorded a time zone. Two regions can share the same local clock reading while representing different instants.

## 7. Using DateTimeFormatter with Explicit Patterns

`DateTimeFormatter` supports formatting patterns and locales. Example date using Vietnamese convention:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

Locale locale = Locale.forLanguageTag("vi-VN");
DateTimeFormatter dateFormat =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", locale);

String text = dateFormat.format(LocalDate.of(2026, 11, 26));
// 26/11/2026
```

For timestamps, specify both locale and zone:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

Locale locale = Locale.forLanguageTag("vi-VN");
ZoneId displayZone = ZoneId.of("Asia/Ho_Chi_Minh");
DateTimeFormatter timestampFormat = DateTimeFormatter
        .ofPattern("dd/MM/uuuu HH:mm:ss XXX", locale)
        .withZone(displayZone);

String text = timestampFormat.format(Instant.parse("2026-11-26T04:00:00Z"));
// Example: 26/11/2026 11:00:00 +07:00
```

A formatter with an explicit zone ensures the same `Instant` renders consistently across machines running in different time zones. `DateTimeFormatter` is immutable and thread-safe, so it can be safely reused.

## 8. Avoiding Pattern Symbol Pitfalls in Date/Time Patterns

Pattern symbols are case-sensitive:

| Symbol | Meaning | Example |
|---|---|---|
| `d` / `dd` | Day of month | `26` |
| `M` / `MM` | Month | `11` |
| `MMM` / `MMMM` | Month name | `Nov` / locale month name |
| `u` / `uuuu` | Proleptic calendar year | `2026` |
| `Y` / `YYYY` | Week-based year | Can differ from calendar year at year boundaries |
| `H` / `HH` | Hour 0–23 | `14` |
| `h` / `hh` | Hour 1–12 | `02` |
| `m` / `mm` | Minute | `05` |
| `s` / `ss` | Second | `09` |
| `X` / `XXX` | UTC offset | `Z` / `+07:00` |
| `VV` | Time zone ID | `Asia/Ho_Chi_Minh` |

Two frequent mistakes:

- `MM` is month; `mm` is minute.
- `YYYY` is week-based year, not standard calendar year. Use `uuuu` for common calendar date patterns.

When parsing user-entered input, use the documented formatter and `ResolverStyle.STRICT` to reject nonexistent dates instead of silently adjusting them.

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter inputDateFormat = DateTimeFormatter
        .ofPattern("dd/MM/uuuu", Locale.forLanguageTag("vi-VN"))
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.parse("26/11/2026", inputDateFormat);
```

## 9. Separating Display Formatting from Data Interchange Formats

Human-readable formats and machine-readable formats serve different goals.

| Data | Human display | Stable machine format |
|---|---|---|
| Decimals | Locale-formatted with grouping | JSON number using decimal point, no grouping separators |
| Currency | Includes currency symbol/code and digit rules | Numeric value with separate currency code, or decimal string per schema |
| Calendar date | `26/11/2026` | ISO `2026-11-26` |
| Timestamp | In user's zone, e.g., `26/11/2026 11:00 +07:00` | ISO-8601 instant, e.g., `2026-11-26T04:00:00Z` |
| Percentage | `12,5%` | Numeric ratio `0.125` or percentage field per published schema |

Do not emit locale-grouped currency strings like `1.234.567 ₫` as JSON numbers. JSON numbers have no locale rules; currency units belong in a separate field or a contract-defined string representation.

If a command supports both `--format table` and `--format json`, keep the underlying domain data identical and use separate renderers per format. Never derive JSON or CSV from already-aligned table output.

## 10. Spring Shell Table: Models, Formatters, and Column Alignment

Spring Shell 4.0.4 provides the table API in the package:

```java
org.springframework.shell.jline.tui.table
```

Core components:

- `TableModel`: data model providing row count, column count, and cell values.
- `ArrayTableModel`: table model backed by a 2D `Object[][]` array.
- `TableBuilder`: configures how the table is displayed.
- `CellMatchers`: selects cells or columns for applying configuration.
- `Formatter`: converts a raw value into one or more lines of strings.
- `SimpleHorizontalAligner`: left-, center-, or right-aligns cell content.
- `BorderStyle`: chooses the border style.

When creating a `TableBuilder` without customizations, Spring Shell defaults to `toString()`, left alignment, and space-based wrapping. Therefore, when you need locale-formatted numbers or zone-formatted timestamps, attach dedicated formatters to the corresponding columns.

The table processing pipeline runs in stages: formatters produce strings from raw data; sizing determines column widths; wrappers handle line breaks; aligners position content inside each cell. Number and date/time formatting should be settled before the table computes column sizes.

## 11. Example Table with Currency and Timestamps

The following example uses `BigDecimal` for monetary amounts and `Instant` for update timestamps. The revenue column is formatted using `vi-VN` and right-aligned; the timestamp column displays in Vietnam time.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.NumberFormat;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Currency;
import java.util.Locale;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.jline.tui.table.ArrayTableModel;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.SimpleHorizontalAligner;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.stereotype.Component;

@Component
class RevenueCommands {

    @Command(name = "revenue list", description = "List revenue")
    public void list(CommandContext context) {
        Locale locale = Locale.forLanguageTag("vi-VN");
        Currency currency = Currency.getInstance("VND");
        int fractionDigits = Math.max(currency.getDefaultFractionDigits(), 0);

        NumberFormat moneyFormat = NumberFormat.getCurrencyInstance(locale);
        moneyFormat.setCurrency(currency);
        moneyFormat.setMinimumFractionDigits(fractionDigits);
        moneyFormat.setMaximumFractionDigits(fractionDigits);
        moneyFormat.setRoundingMode(RoundingMode.HALF_UP);

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        DateTimeFormatter timeFormat = DateTimeFormatter
                .ofPattern("dd/MM/uuuu HH:mm:ss XXX", locale)
                .withZone(zone);

        Object[][] rows = {
            {"Code", "Store", "Revenue", "Updated"},
            {"R-101", "Store A", new BigDecimal("1234567.50"),
                    Instant.parse("2026-11-26T04:00:00Z")},
            {"R-102", "Store B", new BigDecimal("98500.00"),
                    Instant.parse("2026-11-26T05:30:00Z")}
        };

        Table table = new TableBuilder(new ArrayTableModel(rows))
                .on(CellMatchers.column(2))
                    .addFormatter(value -> new String[] {
                        value instanceof BigDecimal amount
                                ? moneyFormat.format(amount)
                                : value == null ? "-" : value.toString()
                    })
                    .addAligner(SimpleHorizontalAligner.right)
                    .and()
                .on(CellMatchers.column(3))
                    .addFormatter(value -> new String[] {
                        value instanceof Instant instant
                                ? timeFormat.format(instant)
                                : value == null ? "-" : value.toString()
                    })
                    .and()
                .addHeaderBorder(BorderStyle.oldschool)
                .build();

        context.outputWriter().println(table.render(120));
    }
}
```

In the example, `CellMatchers.column(2)` targets the revenue column and `CellMatchers.column(3)` targets the timestamp column; column indices start at `0`. Each formatter checks the value type so header strings stay intact while data values are formatted. `SimpleHorizontalAligner.right` right-aligns numbers to make units, thousands, and decimals easy to compare.

`render(120)` uses an explicit table width in the example. Real applications should obtain the terminal width or pick a cap suitable for the environment. If output may be redirected, offer separate CSV/JSON output instead of treating an aligned table as a data interchange format.

## 12. Creating Shared Formatting Conventions

When multiple commands display the same kinds of data, avoid duplicating date patterns, locales, currencies, and rounding modes in every method. Create a shared formatting utility so commands follow the same rules.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.NumberFormat;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Currency;
import java.util.Locale;

final class CliFormats {

    private static final Locale LOCALE = Locale.forLanguageTag("vi-VN");
    private static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    private static final Currency CURRENCY = Currency.getInstance("VND");
    private static final DateTimeFormatter TIMESTAMP = DateTimeFormatter
            .ofPattern("dd/MM/uuuu HH:mm:ss XXX", LOCALE)
            .withZone(ZONE);

    private CliFormats() {
    }

    static String money(BigDecimal value) {
        int digits = Math.max(CURRENCY.getDefaultFractionDigits(), 0);
        BigDecimal rounded = value.setScale(digits, RoundingMode.HALF_UP);
        NumberFormat format = NumberFormat.getCurrencyInstance(LOCALE);
        format.setCurrency(CURRENCY);
        format.setMinimumFractionDigits(digits);
        format.setMaximumFractionDigits(digits);
        format.setRoundingMode(RoundingMode.HALF_UP);
        return format.format(rounded);
    }

    static String timestamp(Instant value) {
        return TIMESTAMP.format(value);
    }
}
```

In this example, `DateTimeFormatter` is immutable and can be shared safely. `NumberFormat` is instantiated on each `money` call because it is mutable and not thread-safe. If an application supports multiple locales or currencies, move those choices into configuration or a formatter factory rather than hard-coding them across commands.

## 13. Handling Null, Zero, and Missing Data

`null`, the number `0`, and an empty string are not synonymous:

| Value | Possible meaning | Recommended display |
|---|---|---|
| `null` | No data yet or not applicable | `-` or `N/A` |
| `BigDecimal.ZERO` | Numeric value equal to zero | `0` per number/currency convention |
| `""` | String present with empty content | Handle per field contract |
| `Optional.empty()` | Absent value | Display per missing-value rule |

Do not replace `null` with `0` just to avoid blank cells; that can mislead users into reading absent data as a zero result. If totals are computed, define explicitly how missing values are treated.

## 14. Testing Consistent Formatting

Tests should verify both values and visual presentation. Cases to include:

| Group | Cases | What to verify |
|---|---|---|
| Number locales | `vi-VN`, `en-US`, `de-DE` | Decimal and grouping separators match the locale |
| Currency | VND and currencies with fractional digits | Currency code/symbol and decimal digit counts follow rules |
| Rounding | Values just below, exactly at, and just above midpoint | Result matches the chosen `RoundingMode` |
| Percentage | `0`, `0.125`, `1` | Ratios are not confused with already-multiplied percentages |
| Date | Month-end, leap year, invalid dates | Strict parsing and accurate display |
| Timestamp | Same `Instant` in UTC and `Asia/Ho_Chi_Minh` | Matching moment in time with explicit offset |
| Table | Numeric, date/time, and null columns | Formatted cleanly, numbers right-aligned, missing values not turned into zero |
| Machine output | JSON/CSV | No grouping separators or presentation symbols outside the schema |

Do not test output only on a developer workstation. Run tests with explicit locale and time zone configurations, even when the JVM runs on a host with a different default locale or time zone.

## 15. Practice Exercise

Build a `sales summary` command displaying revenue by store with columns: store code, order count, revenue, return rate, and last updated timestamp.

Implement the following:

1. Use `long` for order count and `BigDecimal` for revenue and return rate.
2. Select currency by ISO 4217 code and locale `vi-VN`.
3. Define scale and `RoundingMode` explicitly for revenue.
4. Store update timestamps as `Instant`.
5. Display timestamps in `Asia/Ho_Chi_Minh` with an explicit offset.
6. Use `ArrayTableModel`, `TableBuilder`, and `CellMatchers` to format per column.
7. Right-align numeric columns and left-align text columns.
8. Handle `null`, zero, and not-applicable values distinctly.
9. Add JSON or CSV output keeping numbers and timestamps aligned with a machine-readable contract.
10. Write tests for multiple locales, rounding, leap years, and time zone conversions.

**Deliverables:** command source, locale/currency/zone conventions, sample output table, JSON/CSV output, and formatting tests.

## 16. Pre-Release Output Checklist

- [ ] Numeric and temporal data stays in appropriate Java types before rendering.
- [ ] Currency uses `BigDecimal`, never `double`, for exact calculations.
- [ ] Locale is chosen explicitly.
- [ ] Currency uses an ISO code and clear fractional-digit rules.
- [ ] Rounding mode is defined according to business rules.
- [ ] Percentages follow a consistent ratio convention.
- [ ] Calendar dates and global instants use distinct, appropriate types.
- [ ] Timestamps display zone/offset clearly.
- [ ] Date patterns use the right symbols (`MM`/`mm`, `uuuu`/`YYYY`).
- [ ] `DateTimeFormatter` and `NumberFormat` respect thread-safety characteristics.
- [ ] Table formatters target the right columns and numbers are right-aligned.
- [ ] `null` is distinguished from `0`.
- [ ] JSON/CSV output maintains stable machine formats without locale-formatted number strings.
- [ ] Tested across locales, time zones, rounding modes, and boundary inputs.

## References

- [Spring Shell 4.0.4 API — `TableBuilder`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html)
- [Spring Shell 4.0.4 API — `TableModelBuilder`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModelBuilder.html)
- [Spring Shell 4.0.4 API — `Formatter`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Formatter.html)
- [Spring Shell 4.0.4 API — `CellMatchers`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/CellMatchers.html)
- [Spring Shell 4.0.4 API — `SimpleHorizontalAligner`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/SimpleHorizontalAligner.html)
- [Java API — `NumberFormat`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/NumberFormat.html)
- [Java API — `BigDecimal`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html)
- [Java API — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Java API — `ZoneId`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZoneId.html)
