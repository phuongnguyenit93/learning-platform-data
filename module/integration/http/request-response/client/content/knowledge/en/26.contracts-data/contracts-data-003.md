# Date-Time, Time Zones, Numeric Precision, and Unrecognized Enums

## 1. Why Can HTTP 200 Still Produce Incorrect Data?

Suppose Order Service uses an HTTP client to call Inventory and Pricing. Both APIs return `200 OK`, valid JSON, and a familiar-looking schema:

```json
{
  "orderId": "ord-8291",
  "createdAt": "2026-11-01T01:30:00-04:00",
  "deliveryDate": "2026-11-03",
  "amount": 9007199254740993,
  "taxRate": 0.075,
  "status": "ON_HOLD_FOR_REVIEW"
}
```

Yet a hastily implemented client can:

- Parse `createdAt` into `LocalDateTime` and **drop the offset**, turning an actual instant into a contextless local time.
- Convert `deliveryDate` into an `Instant` at UTC midnight even though it is a **calendar date** in a regional business calendar.
- Pass `9007199254740993` through a JavaScript `Number` or `double`, losing integer precision.
- Use `double` for money and compare with `==`, accumulating rounding drift.
- Convert `0.075` into a percentage or different unit not specified by the contract.
- Fail deserialization because the client does not yet recognize `ON_HOLD_FOR_REVIEW`, or worse: silently interpret it as `APPROVED`.

That is a **contract compatibility failure**, not a TCP/TLS/HTTP status failure. From the network's perspective the request succeeded; from the business's perspective the data may be wrong or unprocessable. A reliable HTTP client must preserve data semantics at the boundary between services.

This lesson belongs to the **Contracts and Data** chapter in the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module. The module targets reliable HTTP client design: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, and testing abnormal network conditions; practicing JDK HttpClient, Spring RestClient/WebClient, error handling, and observability. This lesson focuses on JSON contracts for **date/time and time zones, numeric precision, and new/unrecognized enums**.

Objectives:

1. Choose the right type among `Instant`, `OffsetDateTime`, `ZonedDateTime`, `LocalDate`, `LocalDateTime`, and `Duration` according to **business meaning**.
2. Distinguish UTC, offset, time-zone ID, local wall time, DST, and timestamp precision.
3. Specify format, units, bounds, rounding rules, and how to preserve large integers/money across JSON.
4. Understand why `BigDecimal`/`BigInteger` differ from `double`/`long` and JavaScript `Number`.
5. Handle never-before-seen enums with forward compatibility while **never inferring permissions or executing dangerous side effects**.
6. Apply Jackson and HTTP client adapters without leaking upstream models into the domain.
7. Test success/error/edge-case contracts, versioning, and schema evolution behavior.

> **Scope:** Examples use Java 17+, Jackson 2.x (common with Spring Framework 6/Spring Boot 3), Spring RestClient/WebClient, and JDK HttpClient. APIs, defaults, and required modules may differ by version; verify your actual ObjectMapper configuration. Examples involving money, settlement dates, time zones, and enum policies are **illustrative contracts**, not universal rules for every business domain.

## 2. Separating JSON Syntax from Field Meaning

JSON only has basic value types such as **string, number, boolean, null, object, and array**. JSON has no primitive "datetime", "money", or "enum".

```json
{
  "at": "2026-12-11T08:45:31.123+07:00",
  "date": "2026-12-11",
  "value": 12.50,
  "status": "PENDING"
}
```

To interpret them correctly, the **contract** must clarify:

| Field | JSON type | Information the contract must state |
| --- | --- | --- |
| `at` | String | Instant or wall time? Offset/time zone? ISO 8601/RFC 3339? Precision? |
| `date` | String | Local date on which calendar, determined by which time zone? |
| `value` | Number | Unit/scale/range/rounding; decimal or integer? |
| `status` | String | List of known values, unknown handling, security implications |
| `quantity` | Number | Integer, may it be negative, what are the bounds? |
| `windowMinutes` | Number | Unit in minutes, integer, bounds; or ISO duration? |

A JSON parser may read `12.50` and `12.5` as the same mathematical number, yet in finance `scale` can carry display or rounding significance. Likewise, `2026-12-11T08:45:31` without an offset cannot automatically be assumed to be UTC.

### 2.1. Three layers to separate

```mermaid
flowchart LR
    A["HTTP JSON payload"] --> B["Wire DTO + strict parsing"]
    B --> C["Validation + semantic mapping"]
    C --> D["Domain model"]
    D --> E["Business decision"]
```

- **Wire DTO** reflects the external service's contract and may carry unrecognized values.
- **Validation/mapping** checks format, time zone, numeric range, and enum semantics.
- **Domain** holds invariants and permitted processing states; do not copy raw upstream fields straight into business decisions.

## 3. Temporal Types: Choose the Type by the Question Being Asked

Java `java.time` provides types with distinct semantics:

| Java type | Represents | Example | Things to note |
| --- | --- | --- | --- |
| `Instant` | Point on the UTC timeline | `2026-12-11T01:45:31Z` | Does not carry original zone ID |
| `OffsetDateTime` | Date-time with a fixed UTC offset | `2026-12-11T08:45:31+07:00` | An offset is **not** a time zone |
| `ZonedDateTime` | Date-time + `ZoneId` and rules | Asia/Ho_Chi_Minh | Zone rules/DST can change with tzdb |
| `LocalDate` | Calendar date without time/zone | `2026-12-11` | Fits birthdays, delivery dates |
| `LocalTime` | Time of day without date/zone | `09:00:00` | Does not identify an instant |
| `LocalDateTime` | Wall-clock date/time, no offset/zone | `2026-12-11T08:45:31` | Does not identify a UTC instant |
| `Duration` | Time span in seconds/nanos | `PT15M` | Distinct from calendar-based `Period` |
| `Period` | Calendar span in years/months/days | `P1M` | Month lengths vary |

**Do not choose `LocalDateTime` merely because the JSON field contains the word `time`.** Determine whether the field is an **event that already happened**, a **scheduled local wall time**, or a **calendar date**.

### 3.1. Practical type selection rules

| Business question | Usually appropriate type | Suggested wire contract |
| --- | --- | --- |
| **At what instant** did payment complete? | `Instant` | Offset-aware RFC 3339 timestamp |
| Does the API return time with original offset? | `OffsetDateTime` | RFC 3339 with `Z` or `+HH:MM` |
| Meeting at 09:00 in Paris regional time? | `LocalDateTime` + `ZoneId` or `ZonedDateTime` | Local date-time + IANA time zone ID |
| Holiday/due date on a business calendar? | `LocalDate` and explicit zone rule | `YYYY-MM-DD` + business zone contract |
| Expires after 30 seconds? | `Duration` | ISO duration or integer seconds with explicit unit |
| Extend by one calendar month? | `Period` | Explicit calendar rules; do not default to 30 days |

## 4. UTC, Offset, and Time-Zone ID Are Three Different Concepts

**UTC** is the reference timeline standard. An **offset** like `+07:00` is a numeric displacement from UTC at a given point in time. A **time zone** like `Europe/Paris` is a set of rules governing offsets over history and the future, including DST where applicable.

```text
2026-12-11T08:45:31+07:00
  -> same instant as 2026-12-11T01:45:31Z

Asia/Ho_Chi_Minh
  -> ZoneId, specifying historical/local rules

+07:00
  -> Only an offset at one point in time,
     does not describe future zone rules.
```

### 4.1. Java example: two representations, one instant

```java
import java.time.Instant;
import java.time.OffsetDateTime;

OffsetDateTime local =
        OffsetDateTime.parse("2026-12-11T08:45:31+07:00");
Instant utc = Instant.parse("2026-12-11T01:45:31Z");

assert local.toInstant().equals(utc);
```

When comparing when two events occurred, use `Instant`/timeline; when displaying time to users, convert to the contextual zone. **Do not compare raw timestamp strings** to determine ordering if strings can have different offsets or formats.

### 4.2. An offset is insufficient for future appointments

A recurring schedule at `09:00` in `Europe/Paris` cannot be reliably described long-term using only offset `+01:00`: Paris switches to `+02:00` under DST. Keep the `ZoneId` whenever calculating future local wall times.

### 4.3. Do not apply server time zone as a silent default

Code running on laptops, containers, or different datacenters can have different default zones. Any parse or conversion relying on `ZoneId.systemDefault()` produces deployment-dependent results.

**Rule:** Known instant → `Instant`; regional schedule → explicitly configured zone; field missing zone → contract must specify handling, never "guess using server time zone".

## 5. Timestamp Formats: ISO 8601, RFC 3339, and Edge Cases

Common HTTP/JSON contracts use timestamp strings following RFC 3339 or an ISO 8601 profile:

```text
2026-12-11T01:45:31Z
2026-12-11T08:45:31+07:00
2026-12-11T01:45:31.123456Z
```

A thorough contract specifies:

1. Does the field **require an offset**?
2. Are both `Z` (UTC) and `+HH:MM` accepted?
3. Are seconds or fractional seconds required?
4. What is the maximum number of fractional digits allowed?
5. Are leap seconds `23:59:60` accepted? How does the parser handle them?
6. On output, normalize to UTC `Z` or retain the original offset?
7. Are there valid domain date-range bounds?
8. Does the client use a strict parser or heuristic multi-format parsing?

`RFC 3339` is a profile of date-time formatting, but **that does not mean Java `Instant.parse` accepts every string** an upstream labels ISO 8601. Test the exact examples published by the provider.

### 5.1. Strings easily misinterpreted

| Value | Issue |
| --- | --- |
| `2026-12-11T08:45:31` | No offset/zone; not yet an instant |
| `2026-12-11 08:45:31` | Space instead of `T`; format must be agreed upon |
| `2026-12-11T08:45:31Z` | Unambiguous UTC instant |
| `2026-12-11T08:45:31+07:00` | Unambiguous offset |
| `2026-02-30` | Non-existent calendar date |
| `2026-12-11T24:00:00Z` | 24:00 handling depends on parser/profile |
| `2026-12-11T08:45:31.123456789123Z` | Precision exceeds `java.time` nanoseconds |
| `2026-12-11T08:45:31+07:00[Asia/Ho_Chi_Minh]` | Java zoned form; **not** pure RFC 3339 |

**Failing fast when formats violate the contract** is usually safer than "fixing" strings and trying multiple formats, especially for payments, expiries, and security decisions.

## 6. Rules for Timestamps in Outbound HTTP DTOs

For events with an absolute point in time, you might choose:

```json
{
  "eventId": "evt-42",
  "occurredAt": "2026-12-11T01:45:31.123Z"
}
```

The domain uses `Instant`; the adapter parses strings with a valid offset and normalizes to UTC:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;

public final class TemporalContract {
    private TemporalContract() {}

    public static Instant parseOccurredAt(String wireValue) {
        if (wireValue == null || wireValue.length() > 64) {
            throw new IllegalArgumentException(
                    "occurredAt missing or too long");
        }
        try {
            return OffsetDateTime.parse(wireValue).toInstant();
        } catch (DateTimeParseException error) {
            throw new IllegalArgumentException(
                    "occurredAt must include offset", error);
        }
    }
}
```

This is a basic parser using `OffsetDateTime`: production also needs format/precision/range checks per contract, and must not log raw strings if upstream may send untrusted data. `DateTimeParseException` can embed the original input in its message; **do not log the cause message verbatim**.

### 6.1. Do not coerce `LocalDate` into `Instant` without choosing a zone

Date `2026-12-11` might be a birth date, delivery date, or contract expiration in local time. Do not blindly call `LocalDate.atStartOfDay(ZoneOffset.UTC)` and claim it is "the same data". If conversion is required, you must have a **business zone** plus DST, cutoff, and inclusive/exclusive rules.

## 7. Daylight Saving Time: Non-Existent and Ambiguous Hours

In regions observing DST, a `LocalDateTime` can fall into:

- **Gap:** Clock time skipped when offset springs forward.
- **Overlap:** An hour occurring twice when offset falls back.

Illustrative example under `America/New_York` rules in 2026:

```text
2026-03-08 02:30 local
  -> Does not exist in New York (spring-forward gap).

2026-11-01 01:30 local
  -> Can correspond to 2 distinct instants
     (fall-back overlap, -04:00 and -05:00).
```

Calling `atZone(...)` and blindly accepting any `LocalDateTime` can cause silent adjustments: Java shifts gap times forward and picks a default offset during overlaps per rules.

### 7.1. Detecting gaps and overlaps with `ZoneRules`

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId newYork = ZoneId.of("America/New_York");
ZoneRules rules = newYork.getRules();

LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);
List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
assert gapOffsets.isEmpty();

LocalDateTime overlap = LocalDateTime.of(
        2026, 11, 1, 1, 30);
List<ZoneOffset> overlapOffsets =
        rules.getValidOffsets(overlap);
assert overlapOffsets.size() == 2;
```

Business behavior must be defined:

- **Gap:** Reject non-existent wall time, or shift according to an approved product rule.
- **Overlap:** Require an explicit offset, or pick earlier/later offset per contract.
- **Recurring schedule:** Store wall time + ZoneId and DST occurrence rule rather than permanently storing a fixed offset.

### 7.2. `tzdb` is also versioned

Governments can change DST/time-zone rules. Runtimes use a specific version of the time-zone database (`tzdb`). Two services running different JDK/tzdb versions can compute future schedules differently. For critical schedules, update tzdb/JDK in a controlled manner, store zone IDs, and test relevant years/calendars.

## 8. Epoch Seconds, Milliseconds, Microseconds: Same Number, Different Times

A numeric field like `timestamp: 1700000000` cannot be unambiguously self-interpreted. APIs use various units:

| Form | Unit | Illustrative example |
| --- | --- | --- |
| Unix epoch seconds | Seconds since Unix epoch | `1700000000` |
| Epoch milliseconds | Milliseconds | `1700000000000` |
| Epoch microseconds | Microseconds | `1700000000000000` |
| Epoch nanoseconds | Nanoseconds | `1700000000000000000` |

Do not guess units by counting digits: values near epoch, test fixtures, negative numbers, or far-future dates break heuristics. **The contract must specify the unit, integer range, and precision.**

### 8.1. Converting milliseconds/seconds in Java

```java
import java.time.Instant;

Instant fromSeconds =
        Instant.ofEpochSecond(1_700_000_000L);
Instant fromMillis =
        Instant.ofEpochMilli(1_700_000_000_000L);

assert fromSeconds.equals(fromMillis);
```

### 8.2. Microseconds are not milliseconds

```java
long micros = 1_700_000_000_123_456L;
long seconds = Math.floorDiv(micros, 1_000_000L);
long microRemainder = Math.floorMod(
        micros, 1_000_000L);

Instant time = Instant.ofEpochSecond(
        seconds, microRemainder * 1_000L);
```

Using `Math.floorDiv`/`floorMod` handles negative pre-1970 values properly; truncating division `/` and `%` can distort remainder semantics on negative timestamps. If a JSON number exceeds `long`, parse into `BigInteger` and validate bounds instead of silently overflowing.

### 8.3. Preserving precision across pipelines

`Instant` supports nanosecond precision in Java, yet backend databases, message brokers, and tracing instrumentation may retain only microseconds or milliseconds. If the contract requires microseconds, define a **rounding/truncation policy** so you do not read nanos and write millis with silent data loss. Fractional seconds formatting should be tested with 0/3/6/9 digits.

## 9. Time Rounding, Cutoffs, and Half-Open Intervals

Many bugs happen not in parsers, but in comparisons. Suppose an inventory reservation expires at `2026-12-11T01:45:31.125Z`. If the client truncates to milliseconds/seconds before testing `now >= expiresAt`, boundary outcomes can flip.

### 9.1. Inclusive/exclusive conventions

For a half-open interval `[start, end)`:

```text
start <= eventTime < end

Example:
  start = 09:00
  end   = 10:00

09:00:00.000 -> inside interval
09:59:59.999 -> inside interval
10:00:00.000 -> outside interval
```

Half-open intervals reduce "end-of-day 23:59:59.999" bugs caused by differing precisions across systems. Contracts must agree on inclusive/exclusive bounds; never substitute conventions out of habit.

### 9.2. "End of day" depends on zone and DST

Do not construct `23:59:59.999999999` as a universal boundary. To capture all events of a calendar day in a zone:

```java
import java.time.*;

ZoneId zone = ZoneId.of("Europe/Paris");
LocalDate date = LocalDate.of(2026, 3, 29);

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1)
        .atStartOfDay(zone).toInstant();

// Interval [start, end) may not be exactly 24 hours
// on a DST transition day.
Duration elapsed = Duration.between(start, end);
```

In a zone with DST, **a calendar day can be 23 or 25 hours long**. Never assume `LocalDate.plusDays(1)` equals adding `Duration.ofDays(1)` on the timeline.

### 9.3. Clock skew and expiry

`expiresAt` from upstream is subject to inter-system clock skew, network delay, and caching. Token or cached-resource expiry requires a contract-defined safety skew/deadline. Never blindly add or subtract "5 minutes" across all timestamps; policy must be configured by data type and clock reliability. Never substitute the client response-receipt time for an upstream business-event timestamp.

## 10. Jackson + `java.time`: Deliberate `ObjectMapper` Configuration

With Jackson 2.x, `jackson-datatype-jsr310` supports `java.time`. A dedicated ObjectMapper for an upstream can look like:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

JsonMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .build();
```

**Meaning:**

- `JavaTimeModule` supports `Instant`/`OffsetDateTime`/`LocalDate`, etc.
- Disabling `WRITE_DATES_AS_TIMESTAMPS` serializes to text via module serializers rather than numeric timestamps/arrays depending on type.
- Disabling `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` stops deserialization from shifting offset-aware types to the mapper's context time zone unintentionally.
- `FAIL_ON_TRAILING_TOKENS` rejects valid JSON objects followed by unexpected trailing data.

Do not treat these flags as **sufficient to enforce RFC 3339, precision, domain range, and all invariants**. Add validation and custom deserializers when the API requires a narrow profile. Across Jackson/Boot versions, verify exact behavior with tests.

### 10.1. Jackson DTO with temporal types

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;

public record ShipmentWireDto(
        String shipmentId,
        Instant createdAt,
        LocalDate promisedDate,
        OffsetDateTime lastUpdatedAt) {}
```

`createdAt` is an instant; `promisedDate` is a calendar date; `lastUpdatedAt` preserves the original offset if the contract needs it. Mapping to the domain should enforce required fields and bounds, preventing `null` from entering use cases.

### 10.2. Do not mutate the global ObjectMapper just to fix one upstream

A service may call Vendor A using ISO timestamps and Vendor B using epoch milliseconds. Altering a shared ObjectMapper to accept every timestamp style can loosen internal APIs and silently alter serialization. Prefer per-boundary `ObjectReader`/`ObjectMapper` instances or dedicated modules/configs, with an explicit shared policy only if sharing is truly intended.

### 10.3. A JSON date string alone is not enough to infer a zone

If upstream sends:

```json
{"shippedAt":"2026-12-11T08:45:31"}
```

The client **must not attach `ZoneId.systemDefault()`** to fabricate an `Instant`. Either the contract specifies the business zone and DST policy, or the value is invalid if the field truly denotes an event instant.

## 11. Numeric Precision: Money Differs from Measurements

Suppose Pricing API returns:

```json
{
  "currency": "VND",
  "unitPrice": 199.99,
  "quantity": 3,
  "taxRate": 0.075
}
```

Before choosing Java types, distinguish:

| Field | Meaning | Issues to resolve |
| --- | --- | --- |
| `unitPrice` | Unit price in a currency | Precision/scale/currency minor units |
| `quantity` | Item count | Integer or decimal? Min/max? |
| `taxRate` | Rate, e.g. 0.075 = 7.5% | Unit, scale, rounding |
| `total` | Payable amount | Who computes it? Pre-tax or post-tax? |
| `discountPercent` | Percentage or decimal ratio | Do not confuse 15 with 0.15 |

**A syntactically valid number in the wrong unit is still a contract bug.** Using `BigDecimal` does not automatically solve VND vs. USD confusion, major vs. minor units, tax-inclusive vs. tax-exclusive pricing, or rounding rules.

## 12. Why Not Use `double` for Money?

IEEE 754 binary floating-point cannot accurately represent many simple decimals such as `0.1` and `0.2`:

```java
double a = 0.1;
double b = 0.2;
System.out.println(a + b == 0.3); // false
```

`BigDecimal` stores a decimal value using an unscaled integer and a scale, fitting business contracts requiring exact decimal arithmetic:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal sum = a.add(b);

assert sum.compareTo(new BigDecimal("0.30")) == 0;
```

**Never construct `BigDecimal` from the `double` constructor:**

```java
BigDecimal wrong = new BigDecimal(0.1);
BigDecimal preferred = new BigDecimal("0.1");

// BigDecimal.valueOf(0.1) uses the decimal representation
// from Double.toString, usually better than new BigDecimal(double).
BigDecimal alternative = BigDecimal.valueOf(0.1);
```

`BigDecimal.valueOf(double)` still starts from a `double` that may already have lost precision if the source was rounded; **prefer reading decimals directly from JSON numeric tokens or contract-specified decimal strings**, avoiding `double` conversion.

### 12.1. `equals` differs from `compareTo`

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

assert x.compareTo(y) == 0;
assert !x.equals(y);
```

`equals` compares scale as well; `compareTo` compares numeric value. When checking monetary invariants, use an agreed comparison rule and **normalize scale** at the boundary if required by the contract. Do not blindly call `stripTrailingZeros` if format/scale has business meaning.

### 12.2. `BigDecimal` does not guarantee valid prices on its own

A `BigDecimal` can be huge, negative, or have excessive scale. Validate:

- Minimum and maximum values.
- Maximum `scale` and precision.
- Corresponding currency.
- Approved rounding/quantization rules.
- Potential overflow when converting to `long` or database numeric types.
- Missing/null values distinct from 0.

## 13. Rounding: Must Be Agreed Upon at the Right Business Step

Example of price times quantity:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("19.995");
BigDecimal quantity = new BigDecimal("3");
BigDecimal unrounded = price.multiply(quantity);

BigDecimal payable = unrounded.setScale(
        2, RoundingMode.HALF_UP);

System.out.println(payable.toPlainString()); // 59.99
```

In this example `19.995 * 3 = 59.985`, rounded to 2 decimal places using `HALF_UP` → `59.99`. This is an **illustrative policy** only: many markets, currencies, tax rules, or payment providers use `HALF_EVEN`, round per line item, or round on the final total.

### 13.1. A transaction can have multiple rounding points

Compare:

```text
Option A:
  round(unit price) * quantity

Option B:
  round(unit price * quantity)

Option C:
  compute tax per line, round each line, then sum

Option D:
  sum raw line amounts, apply tax, round once at invoice
```

No single option is universally right for every jurisdiction or contract. Pricing, Order, Payment, and Ledger must agree on **algorithm, operation order, intermediate precision, and rounding mode**, backed by golden test cases.

### 13.2. `BigDecimal` division requires scale or `MathContext`

`BigDecimal.ONE.divide(new BigDecimal("3"))` throws `ArithmeticException` for non-terminating decimal expansions. Specify `scale` and `RoundingMode`:

```java
BigDecimal third = BigDecimal.ONE.divide(
        new BigDecimal("3"),
        8,
        RoundingMode.HALF_EVEN);
```

Never catch `ArithmeticException` and silently return 0; that alters business outcomes and can cause financial loss.

## 14. JSON Numbers via JavaScript: Safe Integer Range

JSON syntax imposes no fixed upper bound on integers, yet JavaScript `Number` uses IEEE-754 double; it only preserves every integer exactly in `[-(2^53-1), 2^53-1]`.

```text
MAX_SAFE_INTEGER = 9007199254740991

9007199254740993
  -> may be rounded when passing through JavaScript Number
  -> two distinct IDs/amounts can collapse to the same value
```

If a backend emits huge IDs or counters that pass through browsers, Node, or API gateways parsing JSON numbers as doubles, consider **string encoding for integers** or a protocol with an appropriate numeric representation:

```json
{
  "transactionId": "9007199254740993",
  "sequenceNumber": "18446744073709551615"
}
```

**Never switch unilaterally from number to string without a version/contract change.** Specify `pattern`, range, sign, leading zeros, and parsing semantics. Java `long` has a bounded range; use `BigInteger` for larger integers when needed.

### 14.1. IDs are not quantities

IDs generally **do not need arithmetic**. Use strings when the provider defines them as opaque identifiers, even if composed solely of digits. Do not sort by numeric value unless the contract states so.

### 14.2. Decimal values through intermediaries

A Java client deserializing a JSON numeric token directly into `BigDecimal` can preserve the lexical decimal representation. However, if an intermediary already parsed → `double` → re-serialized, precision was lost before reaching Java. Contract tests must verify **end-to-end paths**, not just the final deserializer.

## 15. `BigDecimal` and JSON Serialization with Jackson

DTO using `BigDecimal`:

```java
import java.math.BigDecimal;

public record PriceWireDto(
        String currency,
        BigDecimal unitPrice,
        BigDecimal taxRate,
        int quantity) {}
```

When Jackson reads a field declared as `BigDecimal`, it can parse JSON numbers directly into decimals without passing through Java `double`:

```java
String json = """
        {
          "currency": "USD",
          "unitPrice": 19.995,
          "taxRate": 0.075,
          "quantity": 3
        }
        """;

PriceWireDto dto =
        mapper.readValue(json, PriceWireDto.class);
assert dto.unitPrice().compareTo(
        new BigDecimal("19.995")) == 0;
```

If you parse into `Map<String,Object>` or `JsonNode` and cast manually, behavior depends on mapper configuration and node type; never assume every untyped number becomes `BigDecimal`. In Jackson 2.x you can configure:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;

mapper.enable(
        DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
mapper.enable(
        DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);
```

These flags help with **untyped** floating/integer values, but do not alter declared DTO field types, do not repair numbers already rounded by intermediaries, and can impact memory/performance. Prefer **strongly typed wire DTOs** over parsing everything into `Object`/maps and casting manually.

### 15.1. Serialization representation and exponent notation

`1E+3` and `1000` have the same mathematical value but different lexical representations. One API may accept scientific notation while another accepts only plain decimal text. Jackson supports configuring how `BigDecimal` serializes (plain string vs. numeric text) by version; **test wire JSON output against the contract**, and never treat `toString` as a canonical money format.

Never apply `BigDecimal.setScale(2)` across all currencies: VND, JPY, USD, KWD, and financial instruments have differing minor-unit and precision requirements. Currency and amount must travel together in the domain.

## 16. Representing Money: Decimal Major Units or Integer Minor Units?

Two common contracts:

```json
{
  "currency": "USD",
  "amount": "19.99"
}
```

and:

```json
{
  "currency": "USD",
  "amountMinor": 1999
}
```

**There is no universal right choice:**

- Decimal strings avoid precision loss via JS Numbers, but clients must parse with an invariant format, never locale-dependent parsing.
- Integer minor units make exact cent totals straightforward for currencies with well-defined minor units, but require knowing the scale per currency/contract and integer bounds.
- Decimal JSON numbers can be read accurately by typed `BigDecimal` in Java, though intermediaries using binary floating point still pose risks.
- Some currencies/products have fractional minor units, specialized rounding, or deviate from `Currency.getDefaultFractionDigits()` defaults.

A contract must state whether amounts are tax-inclusive, which currency codes are valid, scale, min/max, rounding, and conversion units. Never use `float`/`double` as the source of truth for ledgers or payment settlement.

### 16.1. Converting money with exact validation

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal usd = new BigDecimal("19.99");
BigDecimal cents = usd.movePointRight(2);

// Throws ArithmeticException if the value is not an exact whole number of cents.
long minor = cents.longValueExact();
assert minor == 1999L;
```

`longValueExact` catches fractional loss or overflow instead of silently truncating like `longValue`. Multiply by `10^2` only when the currency/contract genuinely specifies **2 decimal places**.

## 17. Enums in JSON: The Server May Evolve Faster Than the Client

Initial API response:

```json
{
  "orderId": "ord-42",
  "status": "PENDING"
}
```

The Java client defines an enum:

```java
public enum RemoteOrderStatus {
    PENDING,
    CONFIRMED,
    CANCELLED
}
```

After an independent rollout, upstream adds `ON_HOLD_FOR_REVIEW`. The JSON is completely valid and the HTTP status is 200, yet Jackson by default throws an `InvalidFormatException`/mapping exception when reading an unrecognized enum constant.

### 17.1. Unknown enum differs from missing enum

| JSON | Semantics | Behavior to define |
| --- | --- | --- |
| `"status": "PENDING"` | Known value | Map per contract |
| `"status": "ON_HOLD_FOR_REVIEW"` | New/unknown value | Preserve/unknown/fail depending on field criticality |
| `"status": null` | Explicit null | Do not confuse with unknown |
| No `status` | Missing field | Likely a breaking contract error |
| `"status": ""` | Empty string | Usually invalid |
| `"status": 3` | Wrong JSON type | Never treat as ordinal |
| `"status": "pending"` | Different case | Do not auto-uppercase if contract is case-sensitive |

**Tolerance for new values does not mean tolerance for malformed values.** A client can preserve an unknown raw string while still rejecting null, empty, numeric, or invalid-character values.

## 18. Three Strategies for Handling Unrecognized Enums

| Strategy | When appropriate | Trade-off |
| --- | --- | --- |
| **Fail fast** | Payments, authorization, critical state machines | Upstream adding a valid status can break older clients |
| **Map to `UNKNOWN`** | Display, analytics not driving business actions | Loses raw value, hard to distinguish multiple states |
| **Preserve raw unknown string** | Integration boundaries needing forward compatibility + diagnostics | Domain must explicitly handle the unknown branch properly |

**There is no universal fallback for every enum.** Choose policy based on field semantics, especially if the status governs shipping, refunds, authentication, or access control.

### 18.1. Display-only enums

For a presentational `deliveryBadge`, unknown can render as "Other status" while preserving the raw code in the wire DTO for diagnostics per policy.

### 18.2. Enums controlling side effects

For `paymentState`, unknown must **halt actions requiring full state comprehension**: never treat unknown as `PAID`, `REFUNDED`, or `FAILED`. Return a "reconciliation required" state and query upstream via a supported endpoint instead of guessing.

### 18.3. Authorization-related enums

For `permission`/`riskDecision`/`entitlement`, unknown must **fail closed** and be audited per security policy. Never map unknown to a high default privilege, nor fall back to a different identity/scope to "make the request succeed".

## 19. Jackson `@JsonEnumDefaultValue`: Use Only When Fallback Makes Sense

Jackson 2.x offers `@JsonEnumDefaultValue` and `DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`:

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;

public enum DisplayShipmentBadge {
    NORMAL,
    DELAYED,
    DELIVERED,

    @JsonEnumDefaultValue
    UNKNOWN
}
```

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;

JsonMapper badgeMapper = JsonMapper.builder()
        .enable(
                DeserializationFeature
                        .READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE)
        .build();

record BadgeWireDto(DisplayShipmentBadge badge) {}

BadgeWireDto dto = badgeMapper.readValue(
        "{\"badge\":\"CUSTOMS_HOLD\"}",
        BadgeWireDto.class);

assert dto.badge() == DisplayShipmentBadge.UNKNOWN;
```

**Limitations:**

1. The annotation requires enabling the feature to take effect as expected; simply adding `@JsonEnumDefaultValue` is not enough.
2. Falling back to `UNKNOWN` loses the raw `CUSTOMS_HOLD` value.
3. If the feature is enabled on a shared ObjectMapper, **every enum with a matching default value** changes behavior, including places where strictness is desired.
4. Unknown is not null/missing; validate separately.
5. Never use `UNKNOWN` as a state **permitted** to trigger side effects.
6. Without a single appropriate enum default marker, do not assume Jackson always falls back as expected.

### 19.1. `READ_UNKNOWN_ENUM_VALUES_AS_NULL` can be dangerous

Another feature, `READ_UNKNOWN_ENUM_VALUES_AS_NULL`, turns unknown enums into `null`, erasing the distinction between:

```text
Server sent a new status -> null
Server sent literal null -> null
Server omitted the field -> null
```

For required or security-sensitive fields, this is a serious source of bugs. Never enable global features merely to suppress a parsing exception without evaluating business consequences.

### 19.2. Case-insensitive enums are not "tolerant of future values"

Allowing `pending` to map to `PENDING` is valid only if the provider guarantees a case-insensitive contract. Auto-uppercasing can hide breaking changes and collapse distinct codes into one. A new value like `ON_HOLD` still is not solved by uppercasing.

## 20. Preserving Raw Unknowns Using Wire DTOs and Domain Sealed Types

To retain compatibility with new enums while protecting the domain, **read the wire field as a String** after confirming the JSON token type, then map it to a type explicitly distinguishing known and unknown values.

```java
public record OrderWireDto(
        String orderId,
        String status) {}

public enum KnownOrderState {
    PENDING,
    CONFIRMED,
    CANCELLED
}

public sealed interface RemoteState
        permits RemoteState.Known, RemoteState.Unrecognized {

    record Known(KnownOrderState value)
            implements RemoteState {}

    record Unrecognized(String raw)
            implements RemoteState {}
}
```

Illustrative mapping function:

```java
public final class RemoteStateMapper {
    private RemoteStateMapper() {}

    public static RemoteState parse(String raw) {
        if (raw == null
                || !raw.matches("[A-Z][A-Z0-9_]{0,63}")) {
            throw new IllegalArgumentException(
                    "Invalid status format");
        }

        return switch (raw) {
            case "PENDING" -> new RemoteState.Known(
                    KnownOrderState.PENDING);
            case "CONFIRMED" -> new RemoteState.Known(
                    KnownOrderState.CONFIRMED);
            case "CANCELLED" -> new RemoteState.Known(
                    KnownOrderState.CANCELLED);
            default -> new RemoteState.Unrecognized(raw);
        };
    }
}
```

**Benefits:**

- Does not break the entire HTTP response when the provider adds a syntactically valid new status.
- Preserves the raw code at the integration boundary for tracking contract versions (do not put raw values in metric labels).
- Forces domain logic authors to branch on known vs. unknown.
- Enables strict failure on sensitive commands while still rendering read-only views.

**Note:** Jackson can coerce JSON numbers into `String` depending on configuration. When the contract accepts only JSON strings, validate `JsonNode.isTextual()` or configure strict Jackson coercion; do not rely solely on a Java `String` field to prove the JSON type was right.

### 20.1. Using the sealed type in business decisions

```java
public boolean mayShip(RemoteState remoteState) {
    if (remoteState instanceof RemoteState.Known known) {
        return known.value() == KnownOrderState.CONFIRMED;
    }

    // Upstream status not understood => do not ship.
    return false;
}
```

Never convert `Unrecognized("PAID_BY_NEW_PROCESS")` into `CONFIRMED` just because the string contains a familiar substring. A new state could indicate manual review, fraud, reversal, or legal holds.

### 20.2. When storing unknown raw values for reconciliation

Raw values must have bounded length/charset; never store unbounded strings or use them as dynamic metric labels. In logs, prefer `status_category=UNKNOWN` and `upstream_alias`; retain raw values in controlled business/diagnostic data only if the contract and privacy policy allow.

## 21. Checking JSON Type Before Mapping Enums

With Jackson `JsonNode` you can distinguish missing/null/non-string:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class StrictStatusReader {
    private final ObjectMapper mapper;

    public StrictStatusReader(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public RemoteState readStatus(String responseBody)
            throws Exception {
        JsonNode root = mapper.readTree(responseBody);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException(
                    "Response must be an object");
        }
        JsonNode field = root.get("status");
        if (field == null || !field.isTextual()) {
            throw new IllegalArgumentException(
                    "status must be a required JSON string");
        }
        return RemoteStateMapper.parse(field.textValue());
    }
}
```

This code is intended for **small, size-bounded** responses; in production add limits for JSON nesting/string length, object field counts, and deserialization budget. Never log the raw body on parse errors, as payloads may contain secrets or PII.

### 21.1. Null and missing may be two distinct contract errors

`root.get("status")==null` means the field is missing; `root.get("status").isNull()` means JSON `null`. Even if both are invalid for a required field, keeping error categories distinct aids diagnostics. Never silently map missing to `PENDING` or `CONFIRMED`.

### 21.2. Unknown enums inside collections or maps

For `List<RemoteOrderStatus>` or enum-keyed maps, enabling `READ_UNKNOWN_ENUM_VALUES_AS_NULL` can drop items or alter map behavior unexpectedly. Prefer preserving raw string codes in wire DTOs and validating all elements/keys, testing ordering, duplicates, and bounds. Never let an unknown permission drop out of a list and treat the remaining set as complete.

## 22. Compatibility Matrix When Upstream Adds an Enum Value

| Upstream change | Strict enum consumer | `UNKNOWN`-default consumer | Raw-preserving consumer |
| --- | --- | --- | --- |
| Adds a new known business state | Deserialization may fail | Deserializes but loses raw | Reads cleanly, keeps new raw |
| Renames an existing value | Breaking | Can mask error as UNKNOWN | Reads cleanly, semantic mapping unknown |
| Changes case | May fail | May become UNKNOWN | Keeps exact string |
| Changes JSON type string → number | Should fail | Must not treat as safe | Should fail type validation |
| Removes required field | Should fail | Risk of default/null | Should fail required validation |
| Adds value for security decision | Fails closed | **Must fail closed in domain** | Preserves but does not authorize |
| Adds display-only badge | Unnecessarily fails response | Can display "Other" | Can display "Other" and support analytics |

**Technical compatibility differs from business compatibility.** Successfully deserializing does not mean the client understands the transitions, monetary outcomes, or permissions of a new enum value. Contracts must declare whether each enum is "extensible" or "closed" **field by field**, not globally.

### 22.1. Do not auto-retry on unknown enums

An unknown value is usually a **schema/contract evolution issue**, not a transient network error. Retrying the same request three times rarely helps and increases load. Classify the failure as `CONTRACT_UNKNOWN_ENUM` or use an appropriate domain fallback; retry only if there is concrete evidence the provider will transition data/state in time and the operation is safe.

### 22.2. When is an API version bump required?

Adding an enum value can be **wire-compatible** yet breaking for the business semantics of strict consumers. For critical commands, providers must supply advance notice, compatibility windows, feature negotiation, or versioning when modifying state machines; "we only added a string value" does not prove backward compatibility.

## 23. OpenAPI/JSON Schema: Document Precision and Semantics Thoroughly

An OpenAPI 3.1-style schema with diverse fields:

```yaml
type: object
required:
  - orderId
  - occurredAt
  - deliveryDate
  - amount
  - currency
  - status
properties:
  orderId:
    type: string
    description: Opaque identifier; do not parse as integer.
  occurredAt:
    type: string
    format: date-time
    description: RFC 3339 with explicit offset; normalized to UTC on output.
  deliveryDate:
    type: string
    format: date
    description: Calendar date in business zone Asia/Ho_Chi_Minh.
  amount:
    type: string
    pattern: '^-?[0-9]+(\.[0-9]{1,2})?$'
    description: Decimal major units; no exponent; scale <= 2 for this API.
  currency:
    type: string
    pattern: '^[A-Z]{3}$'
    description: Validate supported currencies separately.
  status:
    type: string
    description: |
      Known values: PENDING, CONFIRMED, CANCELLED.
      This field may gain new values. Unknown values must not
      authorize shipping or payment actions.
```

**This is an illustrative schema**: `format: date-time` does not enforce precision/range/UTC normalization in every code generator; `pattern` checks only string syntax, not monetary rounding or currency policy. Here `amount` is a **decimal string**, distinct from a JSON number; clients must parse per contract. Across OpenAPI 3.0 and 3.1, keyword support and codegen `format` mappings vary by tool and version.

### 23.1. Closed enum vs. extensible enum

If defined as:

```yaml
status:
  type: string
  enum: [PENDING, CONFIRMED, CANCELLED]
```

Many code generators emit a **closed Java enum**, causing new values to break consumers. If the server promises additive values, the schema, documentation, and codegen strategy must reflect open/extensible semantics; vendor extensions like `x-extensible-enum` exist but **are not uniformly supported standard keywords**. Test generated clients rather than just reading YAML.

### 23.2. Declaring scale/precision beyond `format: double`

`format: float`/`double` can lead Java SDKs to generate binary floating-point types unsuitable for money. Choose decimal strings, integer minor units, or typed `BigDecimal` conventions per stack, and include examples, bounds, units, and rounding in both descriptions and tests.

### 23.3. Declaring the time zone of a calendar date

`format: date` carries no time zone. Contracts should specify the **business zone** governing due dates/cutoffs, especially when expiry follows local time. For appointments across locations, include a separate `timeZone: "Europe/Paris"` (IANA ID) and wall time rather than just an offset.

## 24. Missing, Null, 0, and Default Values: Avoid Silent Corruption

Never treat these four cases as identical:

```json
{}
```

```json
{"amount": null}
```

```json
{"amount": 0}
```

```json
{"amount": "0.00"}
```

Depending on the contract:

- **Missing:** Server omitted the field; may be a schema break or optional field.
- **Null:** Server explicitly expressed "no value"; often invalid for money/state.
- **Numeric zero:** Numeric value 0, not "unknown".
- **Decimal string zero:** Same arithmetic value, different wire type and scale.

### 24.1. Java primitives can hide missing data

Wire DTO:

```java
public record StockWireDto(int available) {}
```

Under some deserialization settings, missing/null on a primitive yields default `0` rather than an explicit error, turning "upstream forgot to send stock count" into "out of stock". For required fields:

```java
public record StockWireDtoStrict(Integer available) {
    public StockWireDtoStrict {
        if (available == null || available < 0) {
            throw new IllegalArgumentException(
                    "available is required and non-negative");
        }
    }
}
```

Beyond constructor validation, consider configuring Jackson `FAIL_ON_NULL_FOR_PRIMITIVES`, `FAIL_ON_MISSING_CREATOR_PROPERTIES`, and `FAIL_ON_NULL_CREATOR_PROPERTIES` per DTO/version. **Test actual runtime behavior** instead of assuming `required` annotations are always enforced.

### 24.2. Default only when the contract specifies a default

If `timezone` is optional and the contract mandates default `UTC`, state that default explicitly and test it. Otherwise never fall back to the system-default time zone; if `status` is missing, never default to `APPROVED`/`PAID`.

## 25. Designing a Complete Integration Adapter

Suppose Order API reads a JSON response from Billing Service:

```json
{
  "orderId": "ord-42",
  "occurredAt": "2026-12-11T08:45:31.125+07:00",
  "deliveryDate": "2026-12-15",
  "amount": "19.99",
  "currency": "USD",
  "status": "ON_HOLD_FOR_REVIEW"
}
```

The illustrative contract specifies:

- `occurredAt` must include an offset, converts to `Instant`, max millisecond precision.
- `deliveryDate` is a `LocalDate` on the service's fixed business calendar; never convert to UTC midnight.
- `amount` is a **decimal string**, no exponent, at most 2 decimal digits, bounded precision/range.
- `currency` is in the supported list; **never automatically convert USD to VND**.
- `status` must be an uppercase code string; new values are preserved but must not authorize commands.

### 25.1. Wire DTO

```java
public record OrderDetailsWireDto(
        String orderId,
        String occurredAt,
        String deliveryDate,
        String amount,
        String currency,
        String status) {}
```

Using `String` fields shows the boundary reads the **provider-defined wire profile**, without relying on global Jackson coercions or default time zones to alter semantics. However, Java `String` fields **are not enough** to prove JSON tokens were strings: strict JSON token-type checks or Jackson coercion rules may still be needed. This example assumes the response passed structural/type verification per contract.

### 25.2. Domain models

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

public record Money(String currency, BigDecimal amount) {
    public Money {
        if (!"USD".equals(currency) || amount == null
                || amount.signum() < 0
                || amount.scale() > 2
                || amount.precision() > 18) {
            throw new IllegalArgumentException(
                    "Invalid USD monetary amount");
        }
    }
}

public record OrderReadModel(
        String orderId,
        Instant occurredAt,
        LocalDate deliveryDate,
        Money amount,
        RemoteState status) {}
```

**`Money` here intentionally accepts only USD and at most 2 decimal places** for this example API. Do not reuse this prototype directly for VND/JPY/KWD, cryptocurrencies, tax fractions, or negative refunds without changing the contract.

### 25.3. Mapping and semantic validation

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;

public final class OrderContractMapper {
    private OrderContractMapper() {}

    public static OrderReadModel map(OrderDetailsWireDto wire) {
        if (wire == null) {
            throw new IllegalArgumentException(
                    "Missing order response");
        }
        if (wire.orderId() == null
                || !wire.orderId().matches("ord-[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid orderId");
        }

        Instant occurred;
        LocalDate delivery;
        try {
            occurred = OffsetDateTime.parse(
                    wire.occurredAt()).toInstant();
            delivery = LocalDate.parse(wire.deliveryDate());
        } catch (DateTimeParseException | NullPointerException error) {
            throw new IllegalArgumentException(
                    "Invalid date fields", error);
        }
        // Max millisecond precision:
        if (occurred.getNano() % 1_000_000 != 0) {
            throw new IllegalArgumentException(
                    "Timestamp precision exceeds milliseconds");
        }

        String rawAmount = wire.amount();
        if (rawAmount == null
                || !rawAmount.matches("-?[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException(
                    "Invalid amount syntax");
        }
        BigDecimal decimal = new BigDecimal(rawAmount);
        Money amount = new Money(wire.currency(), decimal);

        return new OrderReadModel(
                wire.orderId(),
                occurred,
                delivery,
                amount,
                RemoteStateMapper.parse(wire.status()));
    }
}
```

**Production additions needed:** validate `occurredAt` wire string length/allowed format and range, `deliveryDate` business range, strict JSON token types before converting into a String DTO, parser/body limits, overflow handling, and error categorization. `LocalDate.parse` uses ISO date format by default; other provider formats require dedicated parsers. `Money` enforces USD-only purely for the fixture. Never log raw wire payloads or cause messages on validation failure.

### 25.4. Unrecognized value that remains readable

`status=ON_HOLD_FOR_REVIEW` maps to `RemoteState.Unrecognized`. Read-only screens can display "In progress — contact support", while actions like ship/refund fail closed without inferring confirmed.

## 26. RestClient and WebClient: Check HTTP Status First, Map Domain After

An HTTP client adapter must separate:

1. **Transport:** DNS/TLS/timeouts/connections/pooling.
2. **HTTP protocol:** status, headers, content type, and body limits.
3. **JSON contract:** field/type/precision/enum rules.
4. **Domain:** which actions are permitted on the mapped model.

```mermaid
flowchart LR
    A["HTTP 200 + JSON response"] --> B["Status/content-type checks"]
    B --> C["Wire DTO deserialization"]
    C --> D["Semantic validation"]
    D --> E["Domain model"]
    E --> F["Read-only or command decision"]
    C --> X["Contract mismatch: typed error"]
    D --> X
```

### 26.1. Spring RestClient

```java
import org.springframework.web.client.RestClient;

public final class BillingRestAdapter {
    private final RestClient client;

    public BillingRestAdapter(RestClient client) {
        this.client = client;
    }

    public OrderReadModel getOrder(String orderId) {
        if (orderId == null
                || !orderId.matches("ord-[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid order identifier");
        }

        OrderDetailsWireDto wire = client.get()
                .uri("/v1/orders/{orderId}", orderId)
                .retrieve()
                .body(OrderDetailsWireDto.class);

        return OrderContractMapper.map(wire);
    }
}
```

With `retrieve()`, RestClient typically turns HTTP 4xx/5xx into exceptions per its status handler; however, **HTTP 200 with a bad payload passes retrieve** and fails during JSON decode/mapping. Do not catch all exceptions and convert them into `InventoryUnavailable`; classify `UPSTREAM_CONTRACT_VIOLATION`/`JSON_DECODE_ERROR` separately from network timeouts/5xx.

In production, `RestClient` needs a configured request factory/connection pool, timeouts, authentication, headers, and an `ObjectMapper`/message converter matching the contract. With String-typed wire DTOs, verify type coercions per version. Never construct a new client per request.

### 26.2. Spring WebClient

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class BillingReactiveAdapter {
    private final WebClient client;

    public BillingReactiveAdapter(WebClient client) {
        this.client = client;
    }

    public Mono<OrderReadModel> getOrder(String orderId) {
        if (orderId == null
                || !orderId.matches("ord-[A-Za-z0-9_-]{1,64}")) {
            return Mono.error(new IllegalArgumentException(
                    "Invalid order identifier"));
        }

        return client.get()
                .uri("/v1/orders/{orderId}", orderId)
                .retrieve()
                .bodyToMono(OrderDetailsWireDto.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Empty order response")))
                .map(OrderContractMapper::map);
    }
}
```

Never call `block()` on a reactive event loop to invoke `LocalDate.parse`/`BigDecimal`; lightweight mapping executes cleanly inside `map`, whereas large payloads or CPU-heavy validation require proper scheduling/limits. Overall deadlines, cancellation, max in-memory size, and error mapping must be configured on the connector/adapter.

### 26.3. Retries do not fix schema mismatches

If JSON uses the wrong datetime format, wrong amount scale, or an unknown security enum, repeatedly retrying the same URL simply repeats the failure. **Never include `InvalidFormatException`/`DateTimeParseException` in a transient retry filter.** Record the contract error category and route template and investigate the provider/schema rollout without dumping raw bodies.

## 27. JDK HttpClient and Jackson: Proactive Status and JSON Verification

JDK `java.net.http.HttpClient` does not decode JSON DTOs automatically. Pattern for small responses:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class BillingJdkAdapter {
    private final HttpClient http;
    private final ObjectMapper mapper;

    public BillingJdkAdapter(
            HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public OrderReadModel getOrder(String id) throws Exception {
        if (id == null || !id.matches("ord-[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid orderId");
        }

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                    "https://billing.example.com/v1/orders/" + id))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();
        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Billing status " + response.statusCode());
        }
        OrderDetailsWireDto wire = mapper.readValue(
                response.body(), OrderDetailsWireDto.class);
        return OrderContractMapper.map(wire);
    }
}
```

**Limitations:** `BodyHandlers.ofString()` can load the entire body into memory. Use it directly only when responses are trusted to be small; production needs byte caps, content-type validation, decoder limits, and an overall operation deadline. `HttpRequest.timeout` does not bound token acquisition, queuing, or retries outside the single request. This example also omits auth, retries, proxy, and observability. If `response.statusCode()==200` with invalid JSON, classify it as a **contract error**, not an HTTP success in the business layer.

### 27.1. UTF-8 and Content-Type

JSON over HTTP should carry a contracted media type, typically `application/json`, and valid encoding. For Unicode IDs/text, never rely on arbitrary platform-default charsets; `ofString` derives charset from the response/handler, yet strict contracts should inspect Content-Type, charset policy, and byte length prior to decoding. Never log the raw body if charset or JSON decoding fails.

## 28. Classifying Contract Errors for Accurate Observability and Fallbacks

An application adapter can distinguish:

| Error category | Example | Network retry? | Business action |
| --- | --- | --- | --- |
| `DATE_FORMAT_INVALID` | Timestamp missing offset | Not by default | Report upstream contract violation |
| `TIME_ZONE_UNKNOWN` | Invalid IANA zone ID | No | Halt conversion, never guess time zone |
| `DST_TIME_AMBIGUOUS` | Repeated 01:30 schedule, no offset policy | No | Require clear rule or data |
| `TIMESTAMP_PRECISION` | Nanos exceed microsecond limit | No | Reject/round only per contract |
| `NUMBER_OUT_OF_RANGE` | Amount/quantity exceeds bounds | No | Never truncate |
| `NUMBER_PRECISION_LOSS` | Integer exceeded safe range at intermediary | No | Fix contract/transport |
| `CURRENCY_UNSUPPORTED` | Unsupported currency code | No | Never convert blindly |
| `UNKNOWN_DISPLAY_ENUM` | New display status | No | Render "Other" if policy permits |
| `UNKNOWN_CRITICAL_ENUM` | New payment state | No | Fail closed/reconcile |
| `REQUIRED_FIELD_MISSING` | Amount absent | No | Never substitute 0 |
| `HTTP_429` | Rate limit | Conditional per retry policy | Backoff/deadline |
| `HTTP_503` | Upstream unavailable | Conditional on method/idempotency | Degraded/timeout |
| `CONNECT_TIMEOUT` | Cannot open socket | Bounded | Transport retry policy |

**Never log raw payloads or raw enum values as metric labels.** Record upstream alias, route template, error category, schema version, and validated correlation IDs in logs/traces. Metric labels must use bounded value sets only.

## 29. Unit Tests for Date-Time and DST

Temporal bugs rarely appear if tests use only UTC midnight or non-DST dates. Build **golden examples** covering varied offsets, fractional seconds, and valid/invalid dates.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TemporalContractTest {

    @Test
    void twoOffsetsCanRepresentTheSameInstant() {
        Instant utc = TemporalContract.parseOccurredAt(
                "2026-12-11T01:45:31Z");
        Instant vn = TemporalContract.parseOccurredAt(
                "2026-12-11T08:45:31+07:00");

        assertEquals(utc, vn);
    }

    @Test
    void rejectTimestampWithoutOffset() {
        assertThrows(IllegalArgumentException.class,
                () -> TemporalContract.parseOccurredAt(
                        "2026-12-11T08:45:31"));
    }

    @Test
    void newYorkDstGapAndOverlapAreDistinct() {
        var rules = ZoneId.of("America/New_York")
                .getRules();

        assertTrue(rules.getValidOffsets(
                LocalDateTime.of(2026, 3, 8, 2, 30))
                .isEmpty());

        assertEquals(2, rules.getValidOffsets(
                LocalDateTime.of(2026, 11, 1, 1, 30))
                .size());
    }

    @Test
    void offsetIsNotARegionTimezone() {
        assertNotEquals(
                ZoneOffset.ofHours(-5).getId(),
                ZoneId.of("America/New_York").getId());
    }
}
```

Tests run against the JVM's active `tzdb` version; pin/record the JDK/tzdb version in CI when testing critical DST schedules and update fixtures deliberately when statutory rules change.

### 29.1. Testing precision and epoch units

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class EpochPrecisionTest {
    @Test
    void secondsAndMillisecondsDoNotMeanTheSameNumber() {
        assertEquals(
                Instant.ofEpochSecond(1_700_000_000L),
                Instant.ofEpochMilli(1_700_000_000_000L));

        assertNotEquals(
                Instant.ofEpochSecond(1_700_000_000L),
                Instant.ofEpochMilli(1_700_000_000L));
    }

    @Test
    void preserveFractionalPrecision() {
        Instant instant =
                Instant.parse("2026-12-11T01:45:31.123456Z");
        assertEquals(123_456_000, instant.getNano());
    }
}
```

Also test pre-1970 timestamps, nanosecond/microsecond precision, valid leap days, and invalid dates. If an API rejects leap seconds, verify the parser rejects them properly rather than rolling into the next second.

## 30. Unit Tests for `BigDecimal`, Ranges, and Wire Precision

Key tests:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import org.junit.jupiter.api.Test;

class DecimalContractTest {
    @Test
    void binaryDoubleIsNotExactDecimal() {
        assertFalse(0.1 + 0.2 == 0.3);

        BigDecimal actual = new BigDecimal("0.1")
                .add(new BigDecimal("0.2"));
        assertEquals(0,
                actual.compareTo(new BigDecimal("0.3")));
    }

    @Test
    void roundingIsExplicit() {
        BigDecimal amount = new BigDecimal("19.995")
                .multiply(new BigDecimal("3"))
                .setScale(2, RoundingMode.HALF_UP);

        assertEquals(new BigDecimal("59.99"), amount);
    }

    @Test
    void doNotTruncateFractionalMinorUnits() {
        BigDecimal cents = new BigDecimal("19.999")
                .movePointRight(2);
        assertThrows(ArithmeticException.class,
                cents::longValueExact);
    }

    @Test
    void largeIntegerLosesPrecisionAsDouble() {
        long original = 9_007_199_254_740_993L;
        double viaDouble = original;

        assertNotEquals(original, (long) viaDouble);
    }
}
```

### 30.1. Testing JSON lexical representation

Verify:

- `"amount": "19.99"` parses as `BigDecimal("19.99")`.
- `"amount": 19.99` is rejected when the wire contract mandates a **string**, even though mathematically equal.
- `"amount": "1e2"` is rejected if the contract forbids exponents.
- `"amount": "19.999"` is rejected when at most 2 decimal digits are allowed.
- `"amount": ""`, `null`, and missing are rejected when amount is required.
- Values exceeding `long`/max precision are not silently truncated.
- Negative amounts are accepted only on endpoints/contracts permitting refunds/adjustments.
- Currency and amount match; never assume VND shares the same scale as USD.

**Always test the JSON token-type layer directly**, not merely a Java DTO after Jackson coerces String/Number. Use `JsonNode.isTextual`/`isNumber` or verified strict coercion settings.

### 30.2. Property-based tests

For decimals, generate valid amounts within range/scale and assert round-trip parse→serialize→parse preserves mathematical value. For time, generate valid offsets and instants and verify `toInstant()` invariance. For currency scales and DST, **property tests require explicit rules** rather than generating arbitrary numbers and treating every output as valid.

## 31. Unit Tests for Unknown Enums and Fail-Closed Business Logic

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class UnknownEnumContractTest {
    @Test
    void knownValueIsRecognized() {
        RemoteState parsed =
                RemoteStateMapper.parse("CONFIRMED");

        assertEquals(
                new RemoteState.Known(
                        KnownOrderState.CONFIRMED),
                parsed);
    }

    @Test
    void newValueIsPreservedButNeverAuthorized() {
        RemoteState parsed =
                RemoteStateMapper.parse("ON_HOLD_FOR_REVIEW");

        assertEquals(
                new RemoteState.Unrecognized(
                        "ON_HOLD_FOR_REVIEW"),
                parsed);

        assertFalse(new ShippingPolicy().mayShip(parsed));
    }

    @Test
    void nullAndMalformedValuesFail() {
        assertThrows(IllegalArgumentException.class,
                () -> RemoteStateMapper.parse(null));
        assertThrows(IllegalArgumentException.class,
                () -> RemoteStateMapper.parse(""));
        assertThrows(IllegalArgumentException.class,
                () -> RemoteStateMapper.parse("pending"));
    }
}

final class ShippingPolicy {
    boolean mayShip(RemoteState remoteState) {
        return remoteState instanceof RemoteState.Known known
                && known.value() == KnownOrderState.CONFIRMED;
    }
}
```

**Test goal:** a new status may still be readable for display or tracing, yet never permits shipping, refunds, or access grants until the client understands its semantics. Never assert merely `enum != null`—a bad fallback can create a far more dangerous bug than a parse exception.

### 31.1. Testing strict JSON type

```json
{"status": 1}
```

Verify `StrictStatusReader` from Section 21 rejects the numeric token instead of letting Jackson coerce it to `"1"`. Also test `null`/missing, arrays/objects, overly long strings, control characters, and valid uppercase unknown values.

### 31.2. Testing `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`

For display enums using `@JsonEnumDefaultValue`, assert new JSON strings resolve to `UNKNOWN`. For critical enums without a default, assert parsing fails and business actions **do not execute**. Ensure no global ObjectMapper configuration causes critical enums to fall back unexpectedly.

## 32. HTTP Integration Test for HTTP 200 with Changed Contracts

Use a controllable HTTP test server, such as MockWebServer 4.x:

```java
import static org.junit.jupiter.api.Assertions.*;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class BillingContractHttpTest {

    @Test
    void http200WithNewEnumStillMapsSafely()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                        {
                          "orderId": "ord-42",
                          "occurredAt":
                              "2026-12-11T08:45:31.125+07:00",
                          "deliveryDate": "2026-12-15",
                          "amount": "19.99",
                          "currency": "USD",
                          "status": "ON_HOLD_FOR_REVIEW"
                        }
                        """));

            RestClient client = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            BillingRestAdapter adapter =
                    new BillingRestAdapter(client);

            OrderReadModel result =
                    adapter.getOrder("ord-42");

            assertEquals(
                    java.time.Instant.parse(
                            "2026-12-11T01:45:31.125Z"),
                    result.occurredAt());
            assertEquals(
                    new java.math.BigDecimal("19.99"),
                    result.amount().amount());
            assertInstanceOf(
                    RemoteState.Unrecognized.class,
                    result.status());
            assertEquals(1, server.getRequestCount());
        }
    }
}
```

This example verifies date/time boundaries and new enums; it runs only when the project has the right dependencies and DTO classes, request factory timeouts, bounded body sizes if needed, and Jackson message converters active. **Do not extrapolate from `MockWebServer` that real DNS/TLS/timeouts/pooling were tested.**

### 32.1. Required test variations

Have the server return each payload in turn:

| HTTP status + payload | Expected adapter behavior |
| --- | --- |
| 200, valid ISO offset + USD decimal + known enum | Success |
| 200, ISO offset + unknown display enum | Success with Unknown |
| 200, unknown critical status | Model readable, critical commands fail closed |
| 200, timestamp missing offset | Contract error |
| 200, date 2026-02-30 | Contract error |
| 200, amount string 19.999 | Contract precision error |
| 200, numeric token instead of string amount | Rejected under strict schema |
| 200, numeric/array/null enum | Contract error |
| 200, required amount missing | Contract error, no default 0 |
| 200, oversized response body | Bounded decode/reject/cleanup |
| 204 when contract requires an object | Empty response contract error |
| 429/503 | Separate HTTP error/transport retry policy |
| Connection reset mid-body | Transport/partial response error; never use partial DTO |

### 32.2. Do not repeat HTTP requests simply because mapping failed

Assert **actual request count equals one** when a 200 payload is invalid, unless the contract/endpoint has an approved retry rule. Overly broad retry interceptors turn unrecognized payloads into repeated calls, amplifying load and masking rollout issues.

## 33. Provider-Driven Consumer Contracts and Versioning

Unit tests only verify your client. To guard against provider schema changes, use **consumer-driven contracts** or provider-driven fixtures:

1. Consumers define JSON fixtures for temporal types, numeric scales, and enum values.
2. Provider builds/CI verify responses conform to the active contract.
3. When adding new enums, the provider notifies, checks compatibility, and follows a rollout process.
4. Consumers test unknown enums before the provider enables the feature.
5. SDKs/generated clients are built and tested against specific schema versions.
6. Canary deployments monitor contract decode errors, not just HTTP 4xx/5xx.
7. Before changing number→string, seconds→milliseconds, or dropping time zones, follow an explicit API versioning/migration plan.

### 33.1. Changes that "look like formatting tweaks" yet are breaking

| Change | Risk |
| --- | --- |
| `2026-12-11T01:45:31Z` → `2026-12-11T08:45:31` | Loses offset/instant semantics |
| Epoch seconds → epoch milliseconds | Time shifted by a factor of 1000 |
| Fractional 3 digits → 9 digits | Client/database truncates or rejects |
| Decimal string → JSON number | Differing precision/coercion |
| `long` ID → JSON number > 2^53 | Browser/intermediary loses precision |
| USD major units → integer cents | Amounts off by 100x |
| Enum adds `ON_HOLD` | Strict clients fail or business logic misunderstands |
| Enum case `PENDING` → `pending` | Breaking for case-sensitive contracts |
| Field required → optional | Domain may apply dangerous defaults |
| Time-zone ID → fixed offset | Loses future DST schedule accuracy |

### 33.2. Semantic contracts must have ownership

Provider and consumer need designated owners responsible for:

- API/schema versions, sample payloads, and compatibility windows.
- Time-zone references, timestamp units/precision, and DST policies.
- Currency/precision/rounding; source of truth for totals.
- "Open" vs. "closed" enums per field, and unknown handling.
- Null/missing/default rules.
- Error statuses/schemas and retry guidance.

Never drop a raw list of JSON fields onto a wiki and expect every client to guess.

## 34. Protecting JSON Inputs: Type Coercion, Duplicate Keys, and Resource Limits

HTTP responses cross an external **trust boundary**, even after passing TLS and authentication. Never trust every value merely because the status is 200 and JSON parses.

### 34.1. Type coercion can hide breaking changes

Some JSON mappers automatically convert:

```text
JSON 123       -> Java String "123"
JSON "19.99"   -> Java numeric type
JSON true      -> Java String "true"
JSON null      -> Java primitive default
```

Exact behavior depends on types, coercion features, and versions. If the schema mandates `status` as a JSON string or `amount` as a decimal string, **validate the token type** and test it. In Jackson, check `CoercionConfig`, `MapperFeature.ALLOW_COERCION_OF_SCALARS`, or `JsonNode` validation per version instead of relying on application-wide defaults.

### 34.2. Duplicate JSON keys

```json
{
  "amount": "19.99",
  "amount": "1999.00",
  "status": "PENDING",
  "status": "CONFIRMED"
}
```

One parser may pick the **first field**, another the **last field**, or reject outright. When payloads govern payments or permissions, such discrepancies cause severe defects. Configure the JSON decoder to reject duplicate object keys and verify on your active runtime/parser; Jackson provides strict duplicate detection settings by version.

### 34.3. Oversized numbers and strings

JSON can carry decimals with thousands of digits or huge exponents. Never let attackers or upstream bugs force an HTTP client to:

- Construct huge `BigDecimal`/`BigInteger` instances before validation.
- Hold entire oversized response bodies in memory.
- Parse deeply nested JSON or hundred-megabyte strings.
- Spike CPU/GC formatting numbers or logging errors.

Bound **HTTP response bytes**, JSON nesting depth, string length, number length, collection sizes, and processing time prior to/during deserialization. Jackson 2.15+ offers `StreamReadConstraints` for several limits; exact APIs depend on version. Post-parse business validation still requires bounds on timestamps, amounts, precision, and raw enum codes.

### 34.4. `NaN` and `Infinity`

Standard JSON has no `NaN` or `Infinity` numeric literals. Never allow non-standard permissive parsers to admit them into domain amounts or rates. When ingesting `double`, `Double.isFinite(value)` catches `NaN`/infinities; for money, prefer decimal types and validate upfront.

## 35. Timestamps with Both Offset and Zone ID: Verify Consistency

A scheduling API may send:

```json
{
  "appointmentLocal": "2026-11-01T01:30:00",
  "timeZone": "America/New_York",
  "offset": "-04:00"
}
```

This provides enough data to disambiguate a DST overlap branch, **if the offset is valid for that zone at that local time**:

```java
import java.time.*;

LocalDateTime local = LocalDateTime.parse(
        "2026-11-01T01:30:00");
ZoneId zone = ZoneId.of("America/New_York");
ZoneOffset offset = ZoneOffset.of("-04:00");

if (!zone.getRules().isValidOffset(local, offset)) {
    throw new IllegalArgumentException(
            "Zone and offset are inconsistent");
}

Instant resolved = local.toInstant(offset);
```

Do not assume an arbitrary offset is valid simply because it parses. When a provider supplies both `ZoneId` and `OffsetDateTime`, verify `ZoneRules` at that wall time/instant; mismatches indicate contract bugs, `tzdb` drift, or forged data.

### 35.1. Storing appointments differs from storing past events

For appointments fixed to local wall time, storing `LocalDateTime + ZoneId + offset resolution policy` may be necessary if schedules shift before occurring. For events that already occurred, `Instant` is the primary source of truth; the original offset/zone is auxiliary metadata retained if business/audit contracts require it.

### 35.2. Never convert birthdays to UTC

A birth date is a `LocalDate`, not an instant. `1990-05-20` must stay on that calendar date; storing 00:00 UTC and rendering in UTC-07 turns it into May 19. That is a data contract error, not a "UI timezone bug".

## 36. Observing Contract Errors Without Leaking Data

Date-time, numeric, and enum failures must appear on dashboards without dumping raw bodies:

```json
{
  "event": "outbound_contract_validation",
  "upstream": "billing",
  "route": "/v1/orders/{orderId}",
  "http_status": 200,
  "contract_version": "v2",
  "error_category": "UNKNOWN_CRITICAL_ENUM",
  "field_category": "order_status",
  "attempt": 1,
  "outcome": "REJECTED",
  "duration_ms": 73
}
```

Never log:

- Raw enum values if they can hold arbitrary upstream data or explode metric cardinality.
- Raw timestamps/amounts if they reveal sensitive business/financial/PII metadata.
- Full response JSON, request URLs with query strings, or tokens/headers.
- Exception messages containing payloads or URIs.

### 36.1. Useful metrics

| Metric concept | Purpose |
| --- | --- |
| Contract violations by upstream/route/schema version | Detect abnormal schema rollouts |
| Timestamp parse errors by category | Catch format/offset/precision shifts |
| Decimal range/scale violations | Catch out-of-contract numeric values |
| Unknown enum rate by field category | Spot new values safely under tolerant parsing |
| Validation latency | Detect CPU/GC spikes from huge JSON |
| Raw HTTP 2xx but domain rejected | Avoid dashboards masking failures behind HTTP 200 |
| Adapter retries/attempts | Ensure schema mismatches are not blindly retried |
| Consumer version and provider deployment marker | Pinpoint when a breaking change started |

Metric labels should use **route templates, upstream aliases, bounded error categories, and schema versions**—never raw order IDs, customer IDs, timestamps, amounts, or unknown values. Correlation IDs belong in protected logs/traces rather than metric labels.

### 36.2. Data-contract SLOs

HTTP success rate and contract validation success rate are two separate signals:

```text
Transport/HTTP success:
  1000 responses, 990 status 2xx => 99.0%

Semantic contract success:
  990 responses 2xx, 30 mapping failures
  => 960 accepted domain results / 1000 calls = 96.0%
```

Monitoring only HTTP 2xx blinds operations to 30 orders dropped due to temporal, precision, or enum mismatches. Track actual domain outcomes and alert by critical field using an approved strategy.

## 37. Production Troubleshooting: 200 OK with Wrong Amounts or Statuses

**Scenario:** After a provider deployment, Billing API still returns 200, yet Order Service sees rising `InvalidFormatException`, mismatched totals, and orders arriving with new statuses.

Investigation order:

1. **Identify route and provider build/version:** which endpoint is failing and since when?
2. **Do not turn on raw body logging:** reproduce using redacted fixtures, correlation IDs, and controlled test data.
3. **Check schema changes:** was a date-time offset dropped, epoch seconds switched to millis, or amount string switched to a number?
4. **Check precision:** were prices/taxes converted through `double` or a JS intermediary before reaching Java?
5. **Check currency:** did major/minor units or currency-specific scale change?
6. **Check enums:** what new status did the provider add, and is it display-only or payment/shipping critical?
7. **Check JSON coercion:** is the mapper silently coercing numeric tokens into Strings or numbers?
8. **Check required fields:** are nulls/missing values defaulting to 0 or a known enum?
9. **Check retries:** are mapping errors treated as transient and retried in loops?
10. **Contain blast radius:** fail closed on critical commands, use read-only fallbacks if contract allows, never fake "success".
11. **Fix in a controlled way:** update provider/consumer schemas, versions, adapter mappings, and tests, then roll out; never deploy universal "unit-guessing" heuristics.
12. **Monitor after fix:** contract validation success rate, unknown enum rate, decimal mismatches, and reconciliation of affected operations.

### 37.1. Never fix by changing the server's OS time zone

If a field lost its offset, changing a container's `TZ` from UTC to Asia/Ho_Chi_Minh may make one endpoint look right while breaking others. Fix the **wire contract and parser** with explicit time zones; test across multiple zones and DST.

### 37.2. Never fix by rounding all prices to two decimal places

If a vendor sends `19.999` when the contract allows two decimal digits, auto-rounding to `20.00` hides a breaking change and alters money/tax semantics. Round only when explicitly authorized by the contract; otherwise reject/quarantine and reconcile.

### 37.3. Never fix by mapping every unknown enum to `CONFIRMED`

A new value could be `PENDING_MANUAL_APPROVAL`, `FRAUD_REVIEW`, or `CHARGEBACK`. Mapping unknown to `CONFIRMED` risks unauthorized shipments or refunds. Fail closed and engage the provider regarding the state-machine change.

## 38. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "HTTP 200 means domain data succeeded." | JSON can violate contracts/semantics despite a 200 status. |
| "Every datetime can use LocalDateTime." | Event instants need offsets/UTC; calendar dates follow different rules. |
| "2026-12-11T08:00:00 without an offset means UTC." | Cannot be inferred from the string unless the contract explicitly defines it. |
| "+07:00 is synonymous with Asia/Ho_Chi_Minh." | Offset is a fixed number; ZoneId holds historical/future rules. |
| "UTC is the right time zone for every LocalDate." | Birthdays/due dates on calendars must not be forced to UTC midnight. |
| "A day is always 24 hours." | Calendar days in DST zones can be 23 or 25 hours. |
| "atZone resolves gaps/overlaps per business rules." | It applies default shifts/offsets, not business decisions. |
| "Storing an offset suffices for annual schedules." | DST/time-zone rules change; store ZoneId. |
| "Epoch 1700000000 must be seconds because it has 10 digits." | Units must be contracted, never guessed by digit count. |
| "Instant nano precision guarantees the DB keeps nanos." | Storage/transport may truncate; test contracted precision. |
| "Simply saying ISO 8601 means all parsers agree." | Profile, offset, precision, and leap-second support vary. |
| "UTC timestamps can be compared as raw strings." | Different offsets/precisions can represent the same instant; compare on timeline. |
| "double is fine for money because amounts are small." | Binary floating-point still introduces decimal errors. |
| "new BigDecimal(0.1) equals exact 0.1." | The constructor reflects the exact binary double approximation. |
| "BigDecimal.equals and compareTo are equivalent." | equals checks scale; compareTo checks numeric magnitude. |
| "BigDecimal automatically enforces currency/rounding." | Domain rules, units, ranges, scale, and currency checks are still required. |
| "Money always has two decimal places." | Minor units and financial contracts vary by currency and product. |
| "Large JSON numbers are always safe across all SDKs." | JavaScript Number preserves exact integers only within ±(2^53−1). |
| "Digit-only IDs should be parsed as long." | IDs can be opaque and exceed long or JS safe integer limits. |
| "BigDecimal division needs no rounding." | Non-terminating decimal division throws ArithmeticException. |
| "Using BigDecimal in Java prevents precision loss." | Intermediaries may already have parsed/serialized via double. |
| "New enums are always breaking changes." | Display-only enums can be handled tolerantly; business semantics still require review. |
| "Unknown enums should map to a default success state." | Critical states must fail closed without granting permissions or side effects. |
| "@JsonEnumDefaultValue works automatically." | Requires the corresponding Jackson feature enabled and tested. |
| "READ_UNKNOWN_ENUM_VALUES_AS_NULL is safe." | Erases distinction between unknown, null, and missing. |
| "Having a String field proves the JSON token was a string." | Jackson may coerce; enforce strict JSON token-type validation. |
| "Retrying after an unknown enum error will fix it." | Unknown enums reflect contract evolution, not transient network errors. |
| "OpenAPI format: date-time makes all time rules clear." | You still need profile, offset, precision, range, and zone semantics. |
| "Adding a value to an OpenAPI enum list won't break SDKs." | Generated closed Java enums can fail deserialization. |
| "If amount is omitted, Java int/long defaulting to 0 is fine." | Missing/null must be distinguished from an explicit valid 0. |
| "Regex redaction on JSON bodies is always safe." | Nested/encoded fields and unknown properties can leak sensitive data. |
| "Parsers can accept arbitrarily large JSON numbers cheaply." | Body/parser constraints are needed to prevent DoS. |

## 39. Production Data-Contract Checklist

1. **Field semantics:** Is the meaning of every datetime, amount, and status field documented in the contract?
2. **Temporal types:** Are event instants, local dates, wall times, and zone-aware schedules separated?
3. **Time zones:** Are you avoiding `ZoneId.systemDefault()` as a hidden default for integration data?
4. **Wire format:** Do date-times have a clear profile, requiring offset/`Z` for instants?
5. **Precision:** Are fractional digits (milli/micro/nano) and truncation/rounding rules agreed upon?
6. **Epoch:** Do numeric timestamps define explicit units and ranges instead of guessing by digit count?
7. **DST:** Are gaps and overlaps handled for local schedules in DST-observing zones?
8. **Zone rules:** Are IANA `ZoneId`/`tzdb` updates and offset consistency tested?
9. **Intervals:** Are inclusive/exclusive bounds and end-of-day semantics consistent?
10. **Clock skew:** Do expiries/deadlines use an explicit safety policy rather than arbitrary timestamp edits?
11. **Decimals:** Do precision-sensitive amounts/rates use `BigDecimal`/decimal contracts without `double`?
12. **Currencies:** Do amounts travel with currencies, units/minor units, and supported code checks?
13. **Rounding:** Are rounding mode, rounding step, intermediate precision, and golden fixtures defined?
14. **Ranges:** Are min/max, integer overflow, and decimal scale/precision validated?
15. **Large IDs:** Are opaque IDs kept out of numeric parsing and safe across JS/intermediaries?
16. **JSON token types:** Do decimal strings/numbers/integers match the contract without blind coercion?
17. **Unknown enums:** Is per-field policy defined: fail fast, `UNKNOWN`, or preserve raw?
18. **Critical states:** Do unknown payment/authorization/risk statuses fail closed with zero side effects?
19. **Malformed enums:** Are numeric/null/empty/case-mismatched values handled distinctly from new values?
20. **Jackson:** Are `JavaTimeModule`, date serialization, and unknown-enum features scoped per adapter/version?
21. **Required fields:** Are missing/null/default values validated instead of becoming 0 or confirmed?
22. **Duplicate JSON fields:** Does the parser enforce strict duplicate rejection on critical data?
23. **Resource limits:** Are HTTP body, parser depth, number length, string length, and collection sizes bounded?
24. **DTO mapping:** Are wire DTOs separate from domain models, with semantic validation before business actions?
25. **HTTP errors:** Are contract decode errors separated from transport, HTTP status, and retry policies?
26. **Logging:** Are raw responses, personal data, amounts, and dynamic enums kept out of logs/metric labels?
27. **Generated SDKs:** Have date-time, `BigDecimal`, and enum mappings been tested against the actual codegen version?
28. **Provider fixtures:** Are there golden tests for offsets/DST, decimal boundaries, and unknown enums?
29. **Integration tests:** Is HTTP 200 with invalid contract payloads safely rejected without blind retries?
30. **Versioning:** Is there a compatibility plan and alerting when providers change units, types, or enum semantics?
31. **Rollout:** Does canary monitoring track contract validation success rather than only HTTP 2xx?
32. **Ownership:** Has a domain/API owner approved currency, time-zone, rounding, and enum policies?

## 40. Comprehensive Scenario Exercise

**Context:** Order Service uses Spring RestClient/WebClient and JDK HttpClient to integrate with Order History and Payment. The legacy contract returned:

```json
{
  "id": "9007199254740993",
  "paidAt": "2026-11-01T01:30:00-04:00",
  "deliveryDate": "2026-11-03",
  "amount": "19.99",
  "currency": "USD",
  "state": "PAID"
}
```

During a rollout, the provider:

- Changes `paidAt` to `2026-11-01T01:30:00` (without offset).
- Changes `amount` to JSON number `19.99`.
- Adds state `PAID_PENDING_REVIEW`.
- An intermediary converts `id` via JavaScript `Number` before forwarding the response.
- Some clients run in UTC, others in `America/New_York`.

**Questions:**

1. Why does the new timestamp lack enough information to identify an `Instant`?
2. In `America/New_York` on 2026-11-01, how many instants can `01:30` correspond to?
3. If the provider still wants to send wall time, what additional fields are needed to resolve gaps/overlaps?
4. Why can clients running in UTC and New York produce different outputs when using the system-default time zone?
5. Can JSON number `19.99` be silently accepted when the prior contract mandated `amount` as a decimal string?
6. Which data risks precision loss when an intermediary uses JavaScript `Number`?
7. Which Java types should be used for `id` and for `amount`?
8. Should `PAID_PENDING_REVIEW` be mapped to `PAID` for compatibility?
9. If the client enables `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`, what else must be checked around business actions?
10. Should this parse/semantic contract failure go into `retryWhen(max(3))`?
11. Which golden tests should be added to provider and consumer CI?
12. Which dashboard catches a broken rollout even when the HTTP 2xx rate remains unchanged?

**Suggested answers:**

- `LocalDateTime` lacks an offset/zone and therefore cannot determine an instant. During New York's DST overlap, `2026-11-01T01:30` has **two valid offsets** (−04:00 and −05:00); you must retain the offset or have an explicit disambiguation policy alongside an IANA ZoneId.
- Never use the system-default zone to guess; push the provider to retain offset-aware timestamps for events.
- A JSON number is not automatically compatible when the contract specifies a string; handle via migration/versioning and tests. The `id` exceeds JavaScript's safe integer range and can lose precision; keep opaque IDs as strings end-to-end.
- For money, use an explicit decimal wire contract and `BigDecimal` in the domain. Data already passed through `Number` may have lost original decimal or large-integer fidelity.
- `PAID_PENDING_REVIEW` is not `PAID`; preserve raw or fail fast, and **block shipping/refunds** until the state is understood.
- Contract violations are not transient network errors; classify separately, alert upstream, and do not blindly retry.
- Golden tests should cover DST gaps/overlaps, offsets, amount token type/scale, integers > 2^53, unknown enums, missing/null values, malformed JSON, and fail-closed critical commands.
- Track **semantic validation failure rate** by route, schema version, and consumer build—not just HTTP success rate.

## 41. Summary

A reliable HTTP client does more than know when to **resend a request**; it must guarantee **the data it reads carries the exact meaning the business expects**.

- **Date-time:** `Instant`, `OffsetDateTime`, `ZonedDateTime`, `LocalDate`, and `LocalDateTime` represent distinct semantics. UTC, offsets, and IANA zone IDs are never interchangeable. DST creates gaps/overlaps; epoch timestamps require explicit units and precision.
- **Numeric precision:** JSON numbers do not guarantee intermediaries preserve decimals or large integers. For money and decimal math, use `BigDecimal` with currency, bounds, scale, and rounding policies; for large opaque IDs, strings are safer than numbers.
- **Unrecognized enums:** Choose fail fast, `UNKNOWN`, or preserve raw per field semantics. Unknown display values can render safely; unknown payment/authorization states **must fail closed**, never turning into permissions or success.
- **JSON contracts:** Missing, null, numeric zero, empty, type coercion, and duplicate keys all require explicit handling. Wire DTOs and domain models need clear validation boundaries.
- **HTTP adapters:** Status `200` is only protocol success; JSON decoding, semantic validation, and domain authorization can still fail. Never retry contract errors as transient network errors.
- **Testing:** Maintain golden fixtures for offsets/DST, epoch units, decimals/rounding, JS safe integers, new enums, null/missing, and HTTP 200 with bad payloads. Measure semantic contract outcomes and govern schema changes through versioning.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, the final rule is: **never guess time zones, never silently round precision-critical values, and never turn an unknown enum value into a known business decision**. Clear boundaries between wire contracts, validation, and domain logic are the foundation of reliable HTTP integration.
