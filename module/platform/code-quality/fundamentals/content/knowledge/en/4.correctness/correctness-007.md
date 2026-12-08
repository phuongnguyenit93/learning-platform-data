# Correctness of Numeric, String, and Temporal Data

> **Chapter:** Correctness  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize error-prone assumptions when programs process **numbers**, **Unicode strings**, and **dates/times**.
2. Choose data types, conversions, and comparisons aligned with business meaning.
3. Distinguish calculation bugs from representation, rounding, formatting, time-zone, and calendar-rule bugs.
4. Design clear data contracts across API, database, and service boundaries.
5. Write tests for boundary values, invalid data, and cases that commonly cause silent failures.

## 1. What Does Correctness Mean When Handling Data?

A program can compile, run, and return a value yet still be **wrong in the business domain**. For example:

- An order total displays `0.30`, yet comparing two floating-point numbers evaluates as unequal.
- Display names look identical, yet are stored as two different Unicode sequences, causing the system to treat them as distinct values.
- An appointment scheduled for 09:00 local time executes at 09:00 UTC.
- A transaction recorded late in the day is excluded from a report due to the wrong end boundary.

**Correctness** means actual behavior matches the defined specification—including boundary scenarios, unusual inputs, and conversions across layers. With data, the crucial step is defining the exact **meaning** of a value before writing operations on it.

| Question | Numbers | Strings | Time |
| --- | --- | --- | --- |
| What does the value represent? | Quantity, money, ratio, or measurement? | Name, identifier, password, or display text? | Instant, local time-of-day, calendar date, or duration? |
| How is it represented? | `int`, `long`, `BigDecimal`, `double` | Unicode, UTF-8, `String` type | `Instant`, `LocalDate`, `ZonedDateTime` |
| Which boundary rules apply? | Overflow, rounding, negative values, precision | `null`, empty string, whitespace, normalization, length | Time zones, DST, leap days, interval start/end |
| What must be verified? | Accurate values and units | Accurate comparison, encoding, and identity | Same instant/same local date by zone, accurate calendar math |

A reliable solution explicitly defines **valid ranges, units, representation, conversion rules, and invalid-data behavior**. When these decisions are buried across scattered functions, code quality suffers because readers cannot tell which result is truly right.

## 2. Correctness of Numeric Data

### 2.1. Integers: Value Bounds and Overflow

In Java, `int` is a 32-bit signed integer and `long` is a 64-bit signed integer. Choosing a numeric type must be based on the **range of intermediate and final results**, not just current input values.

~~~java
int count = Integer.MAX_VALUE;
int wrong = count + 1; // Overflows to Integer.MIN_VALUE.

// Detect overflow instead of silently accepting a wrong value:
int safe = Math.addExact(count, 1); // Throws ArithmeticException.
~~~

Overflow can also happen **before assignment** to a wider variable:

~~~java
int price = 1_500_000_000;
int quantity = 2;

long wrongTotal = price * quantity;       // Multiplied as int first: already overflowed.
long correctTotal = (long) price * quantity; // Cast before multiplying.
long checkedTotal = Math.multiplyExact((long) price, quantity);
~~~

For additions or multiplications that risk exceeding even `long`, consider `BigInteger` or throw an error per contract. Do not silently clamp values to `Integer.MAX_VALUE` unless the business explicitly defines that behavior.

**Questions to ask:** are negative quantities valid; does `0` mean “none” or a real value; what is the maximum limit; and when limits are exceeded, should the system reject, split, or widen types?

### 2.2. Binary Floating-Point Does Not Represent All Decimal Fractions Exactly

`float` and `double` use binary floating-point representation. Most decimal fractions such as `0.1` have no exact finite binary representation.

~~~java
double x = 0.1 + 0.2;
System.out.println(x);         // Typically prints 0.30000000000000004
System.out.println(x == 0.3);  // false
~~~

You cannot fix this by formatting `x` to two decimal places and using that string for further arithmetic. Formatting changes only display, not the underlying stored value.

`double` remains well suited for measurements, scientific computing, and algorithms that tolerate approximation—provided the **error margin** is specified and controlled. When comparing measured floats with tolerances, choose absolute and/or relative tolerances suited to the domain:

~~~java
static boolean approximatelyEqual(
        double a, double b,
        double absoluteTolerance,
        double relativeTolerance
) {
    if (!Double.isFinite(a) || !Double.isFinite(b)
            || !Double.isFinite(absoluteTolerance)
            || !Double.isFinite(relativeTolerance)
            || absoluteTolerance < 0 || relativeTolerance < 0) {
        throw new IllegalArgumentException("Invalid numeric input");
    }

    double difference = Math.abs(a - b);
    double scale = Math.max(Math.abs(a), Math.abs(b));
    return difference <= absoluteTolerance
            || difference <= relativeTolerance * scale;
}
~~~

This is only an example comparison policy. Tolerances must match the measurement; there is no universal `epsilon` constant for every application. Beyond precision, handle `NaN`, `Infinity`, `-Infinity`, huge magnitudes, and division by `0.0` when those lie outside valid domains.

### 2.3. Money and Decimals: `BigDecimal` and Rounding Rules

For money or calculations requiring exact decimal arithmetic under business rules, `BigDecimal` is typically initialized from a **decimal string** or `BigDecimal.valueOf(...)` when starting from an appropriate numeric value.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("19.90");
BigDecimal quantity = new BigDecimal("3");
BigDecimal subtotal = unitPrice.multiply(quantity); // 59.70

BigDecimal rate = new BigDecimal("0.075");
BigDecimal tax = subtotal.multiply(rate)
        .setScale(2, RoundingMode.HALF_UP);          // 4.48

BigDecimal total = subtotal.add(tax);               // 64.18
~~~

Notes:

- `new BigDecimal(0.1)` receives the **approximate `double` value of 0.1**, not exact decimal `0.1`. Prefer `new BigDecimal("0.1")`.
- `BigDecimal` is immutable: `amount.setScale(...)` returns a new value without modifying the original variable.
- In monetary domains, **when rounding occurs, decimal places, and rounding mode** are part of the specification. Rounding tax per line item and summing can differ from summing subtotals and rounding once.
- Division with non-terminating decimal expansions must specify `scale` and `RoundingMode` (or an appropriate `MathContext`).

~~~java
BigDecimal ratio = BigDecimal.ONE.divide(
        new BigDecimal("3"), 4, RoundingMode.HALF_UP); // 0.3333
~~~

**Meaningful comparison:** `new BigDecimal("2.0").equals(new BigDecimal("2.00"))` is `false` because `equals` compares both value and scale; `compareTo` returns `0` because the two values are numerically equal. When treating money purely as a numeric amount, `compareTo` fits; when scale carries contract meaning, verify scale too.

No single rounding mode is universally “right” for every invoice. Document the applied policy, currency units, and multi-currency rules. For currencies tracked only in integer minor units (for example, a system accepting only whole VND), `long` with overflow checking is also viable as long as the whole contract stays consistent on units.

### 2.4. Units, Conversions, and Validity

Many wrong results stem from **correct math with wrong units**:

~~~java
long durationMillis = 1_500L;
// Wrong if the method expects seconds:
Instant wrong = Instant.ofEpochSecond(durationMillis);
// Right for the unit in hand:
Instant correct = Instant.ofEpochMilli(durationMillis);
~~~

Values like `distance = 10`, `amount = 100`, `timeout = 30` are easily misread when units are missing from names, types, or API contracts. Prefer names like `timeoutSeconds`, `distanceMeters`, `amountMinorUnits`, and dedicated types (`Duration`, custom `Money`) when appropriate.

When receiving numbers from external systems, decide explicitly how `"1,250"` or `"1.250"` is parsed by locale and input rules. **Never assume a comma is always a thousands separator or a period is always a decimal point.** For machine protocols, a canonical form (such as JSON numbers with clear rules or fixed-format decimal strings) reduces ambiguity; user interfaces can parse using a defined locale. If using a parser capable of accepting partial strings, verify that **the entire input** was consumed.

## 3. Correctness of String Data

### 3.1. Strings Are Meaningful Data, Not Just Visible Character Sequences

Java `String` stores sequences of **UTF-16 code units**. One user-perceived character can consist of multiple code points, and one code point can require two code units. Therefore:

- `String.length()` counts UTF-16 code units, not necessarily user-visible letters.
- `charAt(i)` returns a `char` (code unit), which may be only half of a code point.
- `codePointCount(...)` counts code points, still not **grapheme clusters**.
- A UI limit of “50 characters” must specify whether it counts code units, code points, grapheme clusters, or stored bytes.

~~~java
String symbol = "😀";
System.out.println(symbol.length());                    // 2 UTF-16 code units
System.out.println(symbol.codePointCount(0, symbol.length())); // 1 code point
~~~

Slicing a string by `char` index can split a surrogate pair. If business logic genuinely limits visible characters, use Unicode-aware grapheme segmentation and test with composite emoji, combining marks, and real languages.

### 3.2. Value Comparison, Normalization, and Case Rules

Java `==` compares references. To compare string contents, use `equals` or another explicitly named comparison policy.

~~~java
String input = new String("ACTIVE");
System.out.println(input == "ACTIVE");       // false: different objects
System.out.println("ACTIVE".equals(input));  // true: equal content
~~~

Two visually identical texts can use different sequences of code points. For example, `é` can be a single precomposed code point or `e` plus a combining acute accent.

~~~java
import java.text.Normalizer;

String composed = "Café";
String decomposed = "Cafe\u0301";

System.out.println(composed.equals(decomposed)); // false
String normalized = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);
System.out.println(composed.equals(normalized)); // true
~~~

**Unicode normalization** addresses only one kind of representational difference. It does not prevent cross-script lookalike characters (homoglyphs/confusables), nor does it define policies for nicknames, proper names, or account IDs. Do not blindly apply compatibility normalization `NFKC` or strip diacritics on every field, as doing so can alter data meaning.

Case-insensitivity also requires specification. For instance, internal status codes can be normalized to uppercase in a locale-independent way:

~~~java
import java.util.Locale;

String rawStatus = "active";
String status = rawStatus.toUpperCase(Locale.ROOT); // "ACTIVE"
~~~

`Locale.ROOT` works well for technical tokens with clear casing rules; it does not replace natural-language matching, full Unicode case folding, or locale-specific collation. For personal names, addresses, and display text, do not blindly lowercase everything to check for “duplicates.”

### 3.3. `null`, Empty, Blank, and Absent Data

Commonly conflated states:

| Value | Possible Meaning |
| --- | --- |
| `null` | Not supplied, unknown, or not applicable (must follow contract) |
| `""` | Supplied with zero characters |
| `"   "` | Contains whitespace characters; may carry no useful content |
| `"0"` | A numeric character string; does not automatically equal integer `0` |
| `"N/A"` | Literal text; means “not applicable” only if the contract defines it so |

~~~java
static String requiredDisplayName(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("Name is required");
    }
    String name = raw.strip(); // Java 11+, strips leading/trailing whitespace per isWhitespace
    if (name.isEmpty()) {
        throw new IllegalArgumentException("Name must not be blank");
    }
    return name;
}
~~~

This rule fits a hypothetical *display name*; it **does not fit every string**. For example, on passwords or exact-byte tokens, silently calling `trim()`/`strip()`, altering case, or normalizing can alter the user's input without warning. When whitespace must be preserved exactly, keep it untouched.

`String.isBlank()` and `strip()` follow Java's whitespace definition and do not cover every whitespace-like character visually. If an input format permits only ASCII characters, validate against the exact allowed character set rather than guessing by appearance.

### 3.4. Character Encoding and Cross-Boundary Data Transfer

**Unicode** is the character model; **UTF-8** is a byte encoding. If a writer uses UTF-8 while a reader assumes a different charset, strings suffer mojibake or data loss.

~~~java
import java.nio.charset.StandardCharsets;

String original = "Tiếng Việt";
byte[] encoded = original.getBytes(StandardCharsets.UTF_8);
String restored = new String(encoded, StandardCharsets.UTF_8);
System.out.println(original.equals(restored)); // true
~~~

Across APIs, files, and databases, declare charset/encoding explicitly. When reading invalid byte sequences, parsers or decoders must follow a clear policy: reject invalid data or substitute replacement characters—avoid silent replacement when integrity matters.

**Identifiers are not natural-language text.** Product IDs, emails, promo codes, paths, and tokens follow distinct rules: sometimes case-sensitive, sometimes not; fixed formats; some requiring exact byte preservation. Comparison rules must follow the contract of the **specific identifier type**, not a single `normalizeEverything()` across the whole system.

### 3.5. Parsing and Input Validation

Separate three steps:

1. **Syntactic check:** does the input match the expected structure (length, delimiters, allowed characters)?
2. **Type conversion:** is the value representable in the target type?
3. **Business validation:** does the converted value lie within the valid domain?

For example, `"999999999999999999999"` consists solely of digits yet exceeds `long` range; `"-5"` parses into `int` cleanly yet is invalid for item quantity if negatives are forbidden.

~~~java
static int parseQuantity(String text) {
    if (text == null || !text.matches("[0-9]{1,6}")) {
        throw new IllegalArgumentException("Invalid quantity format");
    }
    int quantity = Integer.parseInt(text);
    if (quantity < 1 || quantity > 10_000) {
        throw new IllegalArgumentException("Quantity out of range");
    }
    return quantity;
}
~~~

Here the regex explicitly enforces ASCII digits and length limits. Depending on the API, `0`, a leading `+`, Unicode digits, or whitespace may be accepted or rejected; that decision must be written into the contract.

## 4. Correctness of Temporal Data

### 4.1. Distinguishing Time Concepts

A string `2026-11-16 09:00` is insufficient to pinpoint a global instant without knowing the time zone or offset.

| Concept | Typical Java Type | Meaning |
| --- | --- | --- |
| Absolute instant | `Instant` | A point on the UTC timeline |
| Calendar date | `LocalDate` | A date without a time zone |
| Wall-clock time | `LocalTime` | Time of day without date or time zone |
| Local date and time | `LocalDateTime` | “09:00 on day X” without uniquely identifying an `Instant` |
| Time with offset | `OffsetDateTime` | Date-time with a fixed offset from UTC |
| Zoned date-time | `ZonedDateTime` | Date-time bound to a `ZoneId` and its regional transition rules |
| Elapsed time in seconds/nanoseconds | `Duration` | Length along the physical timeline |
| Calendar-based span | `Period` | Number of calendar years, months, and days |

Java `java.time` separates these types because **“a day,” “a UTC instant,” and “24 hours” are not always equivalent**.

Example:

~~~java
import java.time.*;

Instant instant = Instant.parse("2026-11-16T02:00:00Z");
ZonedDateTime inVietnam = instant.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(inVietnam); // 2026-11-16T09:00+07:00[Asia/Ho_Chi_Minh]
~~~

The same `Instant` can fall on different local calendar dates depending on zone. Thus the question “what date was the order created?” must clarify whether it means the customer's, store's, organization's, or UTC date.

### 4.2. Time Zones, Offsets, and Daylight Saving Time (DST)

- **UTC** represents/transmits absolute instants; `Instant` fits event timestamps well.
- **Offsets** like `+07:00` are fixed differences at a moment, not full historical or future rules for a region.
- **ZoneId** like `Asia/Ho_Chi_Minh` or `America/New_York` identifies a region with historical and transition rules governed by the runtime's time-zone database.

In regions with Daylight Saving Time, local times can **fail to exist** when clocks spring forward, or **occur twice** when clocks fall back. For example, `2026-03-08 02:30` in `America/New_York` falls inside a non-existent gap during spring-forward.

~~~java
import java.time.*;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime requested = LocalDateTime.of(2026, 3, 8, 2, 30);

List<ZoneOffset> validOffsets =
        zone.getRules().getValidOffsets(requested);

if (validOffsets.isEmpty()) {
    // Local time does not exist.
    throw new IllegalArgumentException("Local time falls in a DST gap");
}
if (validOffsets.size() > 1) {
    // Local time occurs twice; requires a selection policy.
    throw new IllegalArgumentException("Ambiguous local time");
}
ZonedDateTime scheduled = ZonedDateTime.ofLocal(
        requested, zone, validOffsets.get(0));
~~~

Note that `LocalDateTime.atZone(zone)` automatically adjusts gaps/overlaps; it does not reject invalid or ambiguous local times by default. For appointments, recurring jobs, and transactions bound to local wall-clock time, **policies for gaps and overlaps** must be defined explicitly.

Regional rules can also be updated by governments; long-horizon scheduling systems must account for time-zone database versions in operations, not just the offset at creation time.

### 4.3. Calendar Dates, Durations, and Reporting Intervals

A “local day” should be bounded by the start of that day and **the start of the next day** in the same `ZoneId`. Do not blindly add 86,400 seconds if the zone observes DST.

~~~java
ZoneId zone = ZoneId.of("America/New_York");
LocalDate reportDate = LocalDate.of(2026, 11, 1);

Instant start = reportDate.atStartOfDay(zone).toInstant();
Instant endExclusive = reportDate.plusDays(1)
        .atStartOfDay(zone).toInstant();

Instant event = Instant.parse("2026-11-01T08:30:00Z");
boolean isWithinDay = !event.isBefore(start)
        && event.isBefore(endExclusive);
~~~

**The half-open interval convention `[start, end)`** includes `start` and excludes `end`. It lets adjacent days stitch together without double-counting events at exact 00:00:00, and avoids guessing the “last instant of the day” at millisecond or nanosecond resolution.

This check can be encapsulated in a self-contained helper for reuse:

~~~java
static boolean belongsToLocalDate(
        Instant event, LocalDate date, ZoneId zone
) {
    Instant start = date.atStartOfDay(zone).toInstant();
    Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
    return !event.isBefore(start) && event.isBefore(end);
}
~~~

On `2026-11-01` in New York, the day is **25 hours** long due to DST ending. Thus `start.plus(Duration.ofDays(1))` is not necessarily the start of the next local calendar day.

### 4.4. Strict Parsing, Formatting, and Date Semantics

Formats like `MM/dd/yyyy` and `dd/MM/yyyy` create confusion without a specified locale. Machine protocols should use unambiguous formats such as ISO 8601. In UIs, format according to user locale while storing internal data in semantically accurate types.

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;

DateTimeFormatter strictDate = DateTimeFormatter
        .ofPattern("uuuu-MM-dd")
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate leapDay = LocalDate.parse("2024-02-29", strictDate);
// LocalDate.parse("2025-02-29", strictDate) -> DateTimeParseException.
~~~

Use `uuuu` with strict parsing for ISO proleptic year; `yyyy` represents year-of-era and may require an era under strict mode. Tests should cover **leap days, 28/29/30/31-day months**, and year-boundary transitions.

A `LocalDateTime` **contains no time zone**. If an API sends `"2026-11-16T09:00:00"` and the server applies its host machine's time zone, identical payloads can represent different instants across environments. Contracts must pass `Instant`/offset for absolute instants, or local date-time **alongside the chosen zone** for local schedules.

### 4.5. System Clocks and Repeatable Testing

Reading current time directly throughout functions via `Instant.now()` couples tests to the real clock. For expiry rules, **inject `Clock`** to freeze time in tests:

~~~java
import java.time.*;

final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        // Expires at expiresAt inclusive.
        return !clock.instant().isBefore(expiresAt);
    }
}

Instant fixedNow = Instant.parse("2026-11-16T02:00:00Z");
ExpiryPolicy policy = new ExpiryPolicy(
        Clock.fixed(fixedNow, ZoneOffset.UTC));

System.out.println(policy.isExpired(fixedNow)); // true
~~~

Wall-clock sources (`Instant.now()`, `System.currentTimeMillis()`) can jump when adjusted. To **measure elapsed time within a process**, `System.nanoTime()` is generally better suited as a monotonic relative source for intervals, not UTC timestamps. Never transmit `nanoTime()` values over an API and interpret them as timestamps.

## 5. Bugs When Data Crosses Multiple Layers

Correctness can be lost at boundaries even when each individual piece of code looks sensible:

| Source → Target | Common Bug | Control Strategy |
| --- | --- | --- |
| JSON → Java | Large integers lose precision on client before sending; decimals coerced to `double` | Specify types and numeric ranges; use decimal strings or exact types when needed |
| Java → database | Numeric column too narrow; `DECIMAL` scale mismatch | Define precision/scale, test boundary values and rounding rules |
| Form → backend | `"1,234"` parsed differently across locales; `null` and empty strings conflated | Specify locale, parse strictly, contract required/optional fields |
| UTF-8 → external system | Mismatched charset or invalid bytes silently replaced | Declare encoding and decode error handling |
| Database → API | Offset-less timestamp interpreted in machine time zone | Use explicit instant types, serialize with offset/UTC |
| Local schedule → background job | Using `Duration.ofHours(24)` to schedule “same time tomorrow” | Distinguish calendar addition from elapsed duration; account for `ZoneId` rules |
| Daily reports | Using `23:59:59` as end bound, dropping fractional seconds | Use half-open intervals `[start, nextStart)` |

A **good data contract** does more than say “this field is a string/number.” It specifies valid range, units, time zone/locale, precision, missing-value semantics, normalization policy, rounding, error behavior, and wire format. With clear specs, testers know what to verify and maintainers do not have to guess past decisions.

## 6. End-to-End Example: Generating a Daily Revenue Report

Suppose a store needs a revenue report for **November 1, 2026 in New York time**. Each sale has:

- `orderId`: identifier string per system rules; must not silently alter casing without specification.
- `completedAt`: completion instant, stored as `Instant` (UTC).
- `amount`: decimal value, summed accurately and rounded per predefined rules.
- `currency`: currency code; sum only amounts in the specified currency.

An unclear implementation might sum money with `double`, convert dates to `Instant` using the server's time zone, and take `24h` from midnight. All three choices could make the report wrong.

A clearer design:

~~~java
import java.math.BigDecimal;
import java.time.*;
import java.util.List;
import java.util.Objects;

record Sale(
        String orderId,
        Instant completedAt,
        BigDecimal amount,
        String currency
) {}

static BigDecimal dailyRevenue(
        List<Sale> sales,
        LocalDate date,
        ZoneId businessZone,
        String currency
) {
    Objects.requireNonNull(sales, "sales");
    Objects.requireNonNull(date, "date");
    Objects.requireNonNull(businessZone, "businessZone");
    Objects.requireNonNull(currency, "currency");

    Instant start = date.atStartOfDay(businessZone).toInstant();
    Instant end = date.plusDays(1).atStartOfDay(businessZone).toInstant();

    BigDecimal total = BigDecimal.ZERO;
    for (Sale sale : sales) {
        Objects.requireNonNull(sale, "sale");
        Objects.requireNonNull(sale.completedAt(), "completedAt");
        Objects.requireNonNull(sale.amount(), "amount");
        Objects.requireNonNull(sale.currency(), "sale currency");

        if (!currency.equals(sale.currency())) {
            continue; // Report per single currency.
        }
        Instant moment = sale.completedAt();
        if (!moment.isBefore(start) && moment.isBefore(end)) {
            total = total.add(sale.amount());
        }
    }
    return total; // Rounding/display rules applied at business boundary.
}
~~~

This is a pure-computation example illustrating data semantics. A real system must also clarify whether refunds, cancellations, fees, and taxes are included in “revenue,” check for duplicate records, and ensure data source completeness. This example does not solve those requirements automatically.

Clear decisions in the code:

1. `LocalDate` specifies the **calendar date**, `ZoneId` specifies **whose day**, and `Instant` specifies **when the sale occurred**.
2. `BigDecimal` avoids binary floating-point addition errors; currency units are filtered explicitly.
3. `[start, end)` neither drops late fractional seconds nor double-counts at day boundaries.
4. Rules for missing and invalid fields are handled explicitly; behavior for negative transactions or duplicates must still be defined by the business.

## 7. Testing Error-Prone Cases

The test suite below assumes JUnit 5 and that the illustrative classes/methods are placed in an appropriate test scope. The goal is testing the **specification**, not duplicating the implementation:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.*;

class DataCorrectnessExamplesTest {
    @Test
    void decimalAmountsAreComparedNumerically() {
        BigDecimal a = new BigDecimal("2.0");
        BigDecimal b = new BigDecimal("2.00");
        assertEquals(0, a.compareTo(b));
        assertFalse(a.equals(b)); // Different scales.
    }

    @Test
    void integerOverflowIsDetected() {
        assertThrows(ArithmeticException.class,
                () -> Math.addExact(Integer.MAX_VALUE, 1));
    }

    @Test
    void unicodeCanHaveEquivalentForms() {
        String first = "Café";
        String second = "Cafe\u0301";
        assertNotEquals(first, second);
        assertEquals(first,
                Normalizer.normalize(second, Normalizer.Form.NFC));
    }

    @Test
    void invalidLeapDayIsRejected() {
        java.time.format.DateTimeFormatter formatter =
                java.time.format.DateTimeFormatter
                        .ofPattern("uuuu-MM-dd")
                        .withResolverStyle(
                                java.time.format.ResolverStyle.STRICT);
        assertThrows(java.time.format.DateTimeParseException.class,
                () -> LocalDate.parse("2025-02-29", formatter));
        assertEquals(LocalDate.of(2024, 2, 29),
                LocalDate.parse("2024-02-29", formatter));
    }

    @Test
    void newYorkFallBackDayHas25Hours() {
        ZoneId zone = ZoneId.of("America/New_York");
        LocalDate day = LocalDate.of(2026, 11, 1);
        Instant start = day.atStartOfDay(zone).toInstant();
        Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();
        assertEquals(25, Duration.between(start, end).toHours());
    }

    @Test
    void expiryBoundaryIsInclusive() {
        Instant expiry = Instant.parse("2026-11-16T02:00:00Z");
        ExpiryPolicy policy = new ExpiryPolicy(
                Clock.fixed(expiry, ZoneOffset.UTC));
        assertTrue(policy.isExpired(expiry));
    }
}
~~~

Note: the leap-day test demonstrates `LocalDate.parse` in strict mode. In real projects, add assertions for the business rule under development (e.g., date falls within an allowed range) rather than merely re-testing standard library behavior.

For each data category, prepare additional scenario groups:

| Category | Normal Cases | Boundary and Error Cases |
| --- | --- | --- |
| Integers | Small positive values, right units | `0`, negative, `MAX_VALUE`, intermediate overflow, division by 0 |
| Decimals | Pricing and tax per policy | Non-terminating fractions, differing scales, rounding right at `x.xx5`, negative money or multi-currency |
| Floating-point | Typical measurements | Very close numbers, huge/tiny magnitudes, `NaN`, infinities, `-0.0` if significant |
| Strings | Valid ASCII and Unicode | `null`, empty, blank, combining marks, composite emoji, homoglyphs, encoding errors |
| Dates | Ordinary business days | Feb 29, end of month, year rollover, invalid dates/times |
| Time zones | UTC ↔ local conversion | Date shift across zones, DST gap/overlap, offset changes |
| Intervals | Events inside interval | Exact `start`, exact `end`, high precision, 23/25-hour days |

**High line coverage does not guarantee correctness** when tests only exercise “clean” values. Testing value domains and boundaries uncovers defects much earlier.

## 8. Misconceptions to Avoid

- **“`double` has many digits, so it is always accurate for money.”** Binary precision and business decimal rules are two distinct problems.
- **“Assigning the product of two `int`s to a `long` automatically prevents overflow.”** Multiplication can overflow before assignment.
- **“Two strings that look identical must return `true` for `equals`.”** Unicode has multiple representations; equivalence depends on policy.
- **“`String.length()` counts visible characters.”** It counts UTF-16 code units.
- **“`trim()` is always a safe string normalization.”** Whitespace can be meaningful; behavior must follow each field's rules.
- **“An offset-less timestamp is a global instant.”** Without a zone or offset, it cannot uniquely determine an `Instant`.
- **“Every day has 24 hours.”** Regions with DST transitions have 23- or 25-hour days.
- **“A report day ends at `23:59:59`.”** This can miss sub-second events; use half-open intervals.
- **“If a parser reads the prefix, the input is valid.”** Verify the entire string and valid value range.

## 9. How to Apply This During Code Reviews or Fixes

When reviewing code that handles numbers, strings, or time, walk through a concrete checklist of questions:

1. **What does the data mean?** Write down valid examples and forbidden cases.
2. **Do the types preserve that meaning?** Are `double` for money, `String` for every time format, or `int` for large counters warning signs to revisit?
3. **Where do conversions happen?** Check units, charset, locale, time zone, precision, and rounding rules.
4. **What is the missing/invalid contract?** Does it reject bad inputs with clear messages and avoid silently turning invalid values into “valid” ones?
5. **Which boundaries have not been tested?** Maximum values, combining Unicode, DST, leap days, `start/end` boundaries.
6. **Will future maintainers understand it?** Name variables after units and meaning, centralize policy where responsibility belongs, and document business decisions.

For a specific bug, add a test reproducing the **input values, environment, expected rule, and actual output** before fixing. This protects correctness later as features or environments change.

## 10. Self-Check

1. Why can `long total = price * quantity` still fail when both `price` and `quantity` are `int`? Provide a fix.
2. When is `BigDecimal.compareTo()` more appropriate than `equals()`? Are there cases where scale must be distinguished?
3. A program receives `"1,250"` from users across multiple countries. What must be clarified before parsing it into a number?
4. Why can two display names that look identical fail `String.equals()`? Should every field be normalized?
5. Distinguish `Instant`, `LocalDateTime`, and `ZonedDateTime` in an appointment scheduling context.
6. A daily report in New York starts at 00:00 on 2026-11-01. Why can adding exactly 24 hours to compute the end boundary be wrong?
7. Why is `23:59:59` unsafe for defining end-of-day in a system supporting millisecond precision?
8. What tests would you write for a tax function with rounding, Unicode name handling, and expiry checks?

## Key Takeaways

Data correctness comes from **alignment between business meaning and technical representation**. For numbers, control range, units, overflow, and rounding; for strings, decide comparison rules, Unicode handling, encoding, and missing data; for time, separate instants, calendar dates, time zones, and durations. Clear decisions paired with boundary tests make code reliable, understandable, and safe to change.
