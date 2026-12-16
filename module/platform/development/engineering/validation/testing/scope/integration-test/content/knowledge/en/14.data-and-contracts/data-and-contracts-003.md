# Dates, Times, Time Zones, Enums, and Decimals Across Boundaries

## 1. Why Can "Type-Correct" Data Still Violate a Contract?

An integration test can receive HTTP 201, insert successfully into PostgreSQL, and emit a Kafka event, yet the resulting data can still be **semantically wrong**. An order timestamp at 02:30 gets interpreted in the CI runner's local time zone; enum `BANK_TRANSFER` gets renamed, breaking legacy consumers; an amount `1234.50` passes through `double` and gets stored with a fractional drift or wrong scale relative to the contract. These bugs often surface only when data crosses multiple layers or environments with differing time zones.

In the **Data and Contracts** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, learners practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to verify real interactions across **APIs, services, databases, messaging, and external dependencies**. For dates/times, time zones, enums, and decimals, the goal is not merely "JSON can be deserialized", but that **values retain their meaning across every boundary**.

A typical path:

```mermaid
flowchart LR
    C["HTTP client\nJSON contract"] --> A["Controller\nJackson / validation"]
    A --> S["Service\nJava time / enum / BigDecimal"]
    S --> D[("PostgreSQL\nTIMESTAMPTZ / NUMERIC")]
    S --> O[("Outbox\nJSON event")]
    O --> K[("Kafka / message broker")]
    K --> R["Consumer\nschema + semantic rules"]
    R --> P[("Projection DB")]
```

If verification stops at `HTTP 201`, the test does not know whether the database rounded the monetary amount, shifted the timestamp, or used the right enum wire value in the event. This lesson builds a **per-boundary assertion suite**, while highlighting what must be separated from test scope when mocks or stubs are used.

### Learning Objectives

After this lesson, you will be able to:

1. Choose the right `Instant`, `OffsetDateTime`, `LocalDate`, `LocalDateTime`, and `ZoneId` based on the field's meaning.
2. Distinguish **UTC instant**, **UTC offset**, and **IANA time zone**; handle nonexistent or repeated local times caused by DST.
3. Design JSON date/time contracts with explicit offsets and UTC-conversion checks.
4. Test PostgreSQL `TIMESTAMPTZ`/`TIMESTAMP` with Java time without depending on the CI runner's time zone.
5. Use stable enum wire values, define behavior on unrecognized values, and avoid coupling to Java constant names.
6. Use `BigDecimal`, SQL `NUMERIC(p,s)`, and JSON decimal contracts to preserve precision and rounding rules.
7. Write JUnit/Spring Boot/Testcontainers integration tests verifying **HTTP → service → PostgreSQL** and determine how to extend them to Kafka.
8. Prepare fixtures, negative tests, and CI evidence to reproduce bugs caused by locale, time zone, precision, or schema versions.

## 2. Four Layers of a Data Contract

Never call a value "correct" simply because it has a valid Java type. Check four layers:

| Layer | Question | Example Bug |
|---|---|---|
| **Wire format** | What string/JSON format do client and server agree on? | `occurredAt: "2026-10-25 02:30"` lacks an offset; `"amount": 12.30` loses its trailing zero on the client. |
| **Semantic type** | Does the data represent an instant, calendar date, status, or monetary amount? | Using `LocalDateTime` for a global event timestamp. |
| **Storage contract** | Does the database store the right type, precision, scale, and constraints? | `NUMERIC(10,2)` coerces/rounds when the app sends more digits; `TIMESTAMP` drops time zone info. |
| **Cross-service compatibility** | Do consumers/producers of different versions understand the value? | Renaming Java enum `BANK_TRANSFER` to `WIRE_TRANSFER` unintentionally alters JSON. |

**A cross-boundary test** must specify both the wire input and expected semantics. For example, two different time strings can represent the **same instant**, whereas two monetary strings `"1.20"` and `"1.2"` may have the same numeric value yet **differ in contract format** if the standard requires two decimal places.

### Illustrative Contract Used Throughout This Lesson

Suppose an order creation API has these fields:

| JSON Field | Chosen Contract | Internal Java | PostgreSQL |
|---|---|---|---|
| `requestId` | Client-unique string; echoed in response | `String` | `TEXT UNIQUE` |
| `occurredAt` | RFC 3339/ISO offset date-time, e.g. `2026-10-25T02:30:00+02:00` | `Instant` after parsing | `TIMESTAMPTZ` |
| `amount` | **Decimal string** with exact two fractional digits, e.g. `"1234.50"` | `BigDecimal` | `NUMERIC(14,2)` |
| `currency` | Three-letter code on whitelist, e.g. `"USD"` | Validated type/value object | `VARCHAR(3)` |
| `paymentMethod` | Wire enum `"card"` or `"bank_transfer"` | `PaymentMethod` | `VARCHAR(32)` |
| `status` (response) | Wire enum `"created"` | `OrderStatus` | `VARCHAR(32)` |

These are **design decisions for the example**, not universal rules for all systems. Some APIs choose JSON numbers for amounts or epoch milliseconds for timestamps; those choices can still be valid if semantics, precision, and compatibility are clearly documented and tested.

## 3. Choosing Java Time Types by Business Question

### 3.1. Time Types Are Not Interchangeable

| Java Type | What Information Does It Carry? | Use For | Inappropriate When |
|---|---|---|---|
| `Instant` | A single point on the UTC timeline | Event occurred-at, audit timestamps, token expiry | Need to preserve original zone ID for local scheduling. |
| `OffsetDateTime` | Local date-time plus a UTC offset like `+02:00` | Parsing wire timestamps with offset, APIs needing to store/return offset | Need a region's DST rules over time. |
| `ZonedDateTime` | Date-time plus `ZoneId`, evaluated with time-zone rules | Regional schedules/opening hours | Only need to store an instant without zone context. |
| `LocalDate` | Calendar date without time or offset | Birthdays, regional invoice dates, business dates | Need to represent an exact instant. |
| `LocalTime` | Time of day without date or zone | Store opening time 09:00 | Need to know when an event occurred globally. |
| `LocalDateTime` | Date and time **without offset/zone** | Local appointment time prior to resolving time zone | Cross-service event logs requiring an exact instant. |
| `Duration` | Measured elapsed time | Request timeouts, wait times | Calendar durations like "one calendar month". |
| `Period` | Calendar duration such as 1 month | Adding months to birthdates/contract dates | Measuring exact 30 days in seconds. |

An `Instant.parse("2026-10-25T00:30:00Z")` does not say where the user is or which time zone to use for display. If the domain needs to schedule deliveries at "09:00 in Europe/Berlin", retain **local time + zone ID + applicable rule date**; do not store only the current offset such as `+01:00`, because a zone's offset can change seasonally.

### 3.2. "UTC" and "Offset" Differ from "Time Zone"

- **UTC instant:** a unique point on the timeline, unambiguous.
- **UTC offset:** difference in hours/minutes from UTC at a given moment, e.g. `+07:00`.
- **Time zone:** a set of historical and future rules, e.g. `Asia/Ho_Chi_Minh` or `Europe/Berlin`. A zone may use multiple offsets at different times.

`+02:00` is not another name for `Europe/Berlin`. Multiple regions share `+02:00` during parts of the year, yet their DST policies may differ.

### 3.3. Two Different Strings Can Represent the Same Instant

```java
import java.time.Instant;
import java.time.OffsetDateTime;

Instant first = OffsetDateTime
    .parse("2026-10-25T02:30:00+02:00")
    .toInstant();

Instant second = OffsetDateTime
    .parse("2026-10-25T01:30:00+01:00")
    .toInstant();

assertThat(first).isEqualTo(second);
assertThat(first).isEqualTo(
    Instant.parse("2026-10-25T00:30:00Z")
);
```

If the contract specifies storing an **instant**, assertions should compare instants. If the contract requires preserving the **original offset**, the two wire values above are **not** equivalent in input metadata despite representing the same instant: the original offset must be stored in a separate field or handled per business requirements.

## 4. DST: A Local Time May Not Exist or May Occur Twice

This is a hard-to-reproduce source of bugs when CI uses UTC while users run in zones with daylight saving time.

### 4.1. Repeated Hour on Fall-Back

In `Europe/Berlin` on 2026-10-25, the local time `02:30` occurs twice when transitioning from summer time to standard time:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

ZoneId berlin = ZoneId.of("Europe/Berlin");
LocalDateTime local = LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> offsets =
    berlin.getRules().getValidOffsets(local);

assertThat(offsets).containsExactly(
    ZoneOffset.ofHours(2),
    ZoneOffset.ofHours(1)
);

Instant earlier = local.atOffset(offsets.get(0)).toInstant();
Instant later = local.atOffset(offsets.get(1)).toInstant();

assertThat(earlier).isEqualTo(
    Instant.parse("2026-10-25T00:30:00Z")
);
assertThat(later).isEqualTo(
    Instant.parse("2026-10-25T01:30:00Z")
);
```

If a client sends only `"2026-10-25T02:30:00"` with zone `Europe/Berlin` without an offset-selection policy, the contract **does not uniquely identify an instant**. Depending on business rules, you must require an offset in the request, return an ambiguity error, or specify and test a rule choosing the first/second occurrence.

### 4.2. Nonexistent Hour on Spring-Forward

```java
ZoneId berlin = ZoneId.of("Europe/Berlin");
LocalDateTime missing = LocalDateTime.of(2026, 3, 29, 2, 30);

assertThat(
    berlin.getRules().getValidOffsets(missing)
).isEmpty();
```

`02:30` on that date is skipped in Berlin when switching to summer time. `LocalDateTime.atZone(...)` may automatically adjust the gap per Java rules instead of throwing the error a test expects. If business logic requires rejecting nonexistent local times, **check `ZoneRules.getValidOffsets(...)` before converting** rather than relying on the default resolver.

### 4.3. Input Policies Must Address Ambiguity Explicitly

There are three common designs:

1. Client sends an **instant or offset timestamp**; server stores an instant. Fits events and audits.
2. Client sends **local date-time + IANA zone ID + resolver rule**; server determines the offset. Fits appointments.
3. Client sends **local time + zone ID** for a recurring schedule; each execution resolves zone rules for the specific date.

You cannot replace designs 2 or 3 by storing only the `UTC offset` at creation time if the domain must keep the local wall-clock time across DST transitions.

## 5. JSON Date/Time: Parse, Normalize, and Return Values

The illustrative API contract chooses:

- Request `occurredAt` must be an ISO offset date-time string; **reject** local date-times missing an offset.
- Server converts to `Instant` and stores as `TIMESTAMPTZ`.
- Response returns **UTC ISO 8601** with suffix `Z`. It does not promise to echo the exact offset characters sent by the client.
- Precision level is explicitly defined (e.g., milliseconds, microseconds, or whatever DB precision supports); do not implicitly compare nanoseconds if the database is limited to microseconds.

### Example Request and Response

```json
{
  "requestId": "it-time-001",
  "occurredAt": "2026-10-25T02:30:00+02:00",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer"
}
```

```json
{
  "id": "430db9db-7bd5-49ef-9d9f-b6bb2ff65262",
  "requestId": "it-time-001",
  "occurredAt": "2026-10-25T00:30:00Z",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer",
  "status": "created"
}
```

### Parse With Offset, Do Not Guess One

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

Instant parsed = OffsetDateTime.parse(
    "2026-10-25T02:30:00+02:00",
    DateTimeFormatter.ISO_OFFSET_DATE_TIME
).toInstant();

String canonical = parsed.toString();

assertThat(canonical).isEqualTo("2026-10-25T00:30:00Z");
```

Never auto-fix `"2026-10-25T02:30:00"` into `"...Z"`. Without an offset/zone, the server cannot know whether the user meant UTC or local time. On parse errors, return a 4xx with a clear contract error code; do not silently default to the runner's system time zone.

### Jackson and Java Time

Spring Boot with Jackson Java Time support can normally serialize/deserialize `Instant` and `OffsetDateTime` when the corresponding module is configured. However, output may depend on serializer settings such as numeric timestamps versus strings. When the wire contract matters, inspect **real JSON over HTTP** and pin formatting policies; never deduce output solely from Java field types.

For example, the request record may use `String occurredAt` and parse explicitly to enforce the offset requirement, or use `OffsetDateTime` directly with validation/converters. Both approaches require negative tests for invalid inputs and testing against the actual mapper configuration in the Spring context.

## 6. PostgreSQL: `TIMESTAMPTZ` Does Not Store IANA Zone Names

### 6.1. Choosing the Right Column

| PostgreSQL SQL Type | Meaning | Suggested Java Read/Write |
|---|---|---|
| `TIMESTAMP WITH TIME ZONE` / `TIMESTAMPTZ` | Represents an instant; display format depends on session time zone. Does not store IANA zone name. | `Instant` in domain, JDBC `OffsetDateTime` then `toInstant()`. |
| `TIMESTAMP WITHOUT TIME ZONE` | Local date and time, intrinsically without instant/zone. | `LocalDateTime` if domain intentionally stores local timestamps. |
| `DATE` | Calendar date, no time. | `LocalDate`. |
| `TIME WITHOUT TIME ZONE` | Time of day, no date/offset. | `LocalTime`. |

PostgreSQL `timestamptz` **normalizes values to an instant** and may display text results according to the session's `TimeZone`. It **does not store** `Europe/Berlin` or `Asia/Ho_Chi_Minh`, nor does it guarantee round-tripping the client's original offset. If you need to trace "which zone the user entered", store a separate validated `zone_id TEXT` column.

### 6.2. Example Migration

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    occurred_at TIMESTAMPTZ NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    currency VARCHAR(3) NOT NULL,
    payment_method VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    CONSTRAINT ck_payment_method
        CHECK (payment_method IN ('card', 'bank_transfer')),
    CONSTRAINT ck_order_status
        CHECK (status IN ('created', 'settled', 'rejected'))
);

CREATE INDEX ix_orders_occurred_at ON orders(occurred_at);
```

This schema illustrates the example application only. Real projects need their own migrations; tests should run those exact migrations on PostgreSQL Testcontainers rather than "simulating" a different schema inside test methods.

### 6.3. Writing and Reading Instants via JDBC

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

Instant occurred = Instant.parse("2026-10-25T00:30:00Z");

jdbc.update(
    """
    UPDATE orders
    SET occurred_at = ?
    WHERE request_id = ?
    """,
    OffsetDateTime.ofInstant(occurred, ZoneOffset.UTC),
    requestId
);

Instant stored = jdbc.queryForObject(
    """
    SELECT occurred_at FROM orders WHERE request_id = ?
    """,
    (rs, rowNum) ->
        rs.getObject(1, OffsetDateTime.class).toInstant(),
    requestId
);

assertThat(stored).isEqualTo(occurred);
```

This assumes the `requestId` record already exists. PostgreSQL JDBC supports mapping `TIMESTAMPTZ` to `OffsetDateTime`, typically at UTC offset when read back. Assert using `Instant` to avoid depending on offset representation or session time zone.

### 6.4. Precision: Nanoseconds Are Not Always Preserved

Java `Instant` has nanosecond precision, whereas PostgreSQL timestamps typically have **microsecond** precision. If an API sends `2026-10-25T00:30:00.123456789Z`, the value read back from the DB may not preserve all nine fractional second digits from Java.

Choose a clear contract:

- Restrict input to defined milliseconds/microseconds, rejecting excess precision if needed.
- Or specify how normalization/rounding/truncation works and verify under that same rule.
- Do not assert exact nanoseconds after PostgreSQL when storage cannot retain them.

For business-critical timestamps, test values near second boundaries and with varying fractional digit lengths; avoid using only whole-second timestamps.

## 7. Enums: Java Names Are Not Stable Wire Contracts

### 7.1. The Risk of `Enum.name()`

Suppose Java defines:

```java
enum PaymentMethod {
    CARD,
    BANK_TRANSFER
}
```

If Jackson serializes enums by constant name by default, clients see `"BANK_TRANSFER"`. A refactor renaming Java's `BANK_TRANSFER` to `WIRE_TRANSFER` silently changes JSON and event schemas, even though the "bank transfer" business concept did not change.

**Principle:** separate **in-code enum identifiers** from **public wire values**. Once a wire value is part of an API/Kafka contract, renaming the Java enum must not accidentally alter the wire value.

### 7.2. Binding Explicit Wire Values

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;

enum PaymentMethod {
    CARD("card"),
    BANK_TRANSFER("bank_transfer");

    private final String wire;

    PaymentMethod(String wire) {
        this.wire = wire;
    }

    @JsonValue
    public String wire() {
        return wire;
    }

    @JsonCreator
    public static PaymentMethod fromWire(String raw) {
        for (PaymentMethod value : values()) {
            if (value.wire.equals(raw)) {
                return value;
            }
        }
        throw new IllegalArgumentException(
            "Unsupported paymentMethod"
        );
    }
}
```

Here, API JSON accepts and returns `"bank_transfer"` even if the Java enum name changes later. Avoid `toLowerCase()` without a locale/case-sensitivity policy; this example intentionally accepts only exact wire values. On invalid inputs, Spring/Jackson raises a binding error; controller advice can map it to a 4xx error code per contract.

### 7.3. Enums in Responses and Events

```java
enum OrderStatus {
    CREATED("created"),
    SETTLED("settled"),
    REJECTED("rejected");

    private final String wire;

    OrderStatus(String wire) {
        this.wire = wire;
    }

    @JsonValue
    public String wire() {
        return wire;
    }
}
```

When persisting to the DB or emitting events, use the same stably designed mapping instead of `name()` if the DB/event contract expects wire values. **Never automatically change** stored `"created"` values to `"CREATED"` in a migration just because Java constants are uppercase.

### 7.4. Unknown Enum Values: Fail Fast or Evolve Compatibly?

Two common policies:

| Situation | Reasonable Policy | Why |
|---|---|---|
| Financial write API request, unsupported payment method | **Reject 400** with clear error code | Must never silently switch to another payment method. |
| Event consumer receives new unrecognized status | Handle per version/schema policy: intentionally ignore, route to DLQ, or use `UNKNOWN` when domain permits | Prevents infinite consumer crashes or wrong business interpretation. |
| New optional enum field added | Default value/versioned field specified | Backward compatibility must be tested, not guessed. |
| DB contains legacy enum after migration | Planned migration/reader adapter | A new deployment must not render historical data unreadable. |

`UNKNOWN` may suit some read models, yet is inappropriate if consumers rely on it for automated settlement. Do not apply "always map unknown enums to UNKNOWN" as a blanket rule.

## 8. Decimals: `BigDecimal`, JSON, and Monetary Precision

### 8.1. Avoid `double` When Money Must Be Exact

```java
import java.math.BigDecimal;

double approximate = 0.1 + 0.2;
// approximate often does not equal exactly 0.3.

BigDecimal exact = new BigDecimal("0.10")
    .add(new BigDecimal("0.20"));

assertThat(exact).isEqualByComparingTo("0.30");
```

`double` represents binary floating-point numbers; many base-10 decimals lack exact finite binary representations. Never pass monetary amounts through `double` or `new BigDecimal(0.1)` and expect exact equality to the original decimal. Construct `BigDecimal` from **decimal strings** or exact contract-compliant data.

### 8.2. Value and Scale Are Different

```java
BigDecimal a = new BigDecimal("1.20");
BigDecimal b = new BigDecimal("1.2");

assertThat(a.compareTo(b)).isZero();
assertThat(a.scale()).isEqualTo(2);
assertThat(b.scale()).isEqualTo(1);
```

`a` and `b` share the same numeric value yet have different **scales**. `BigDecimal.equals(...)` checks both value and scale, whereas `compareTo(...)` compares numerically. Assertions must align with the contract:

- When checking numeric equality of amounts: use `compareTo(...) == 0` or AssertJ's `isEqualByComparingTo`.
- When checking standard two-decimal formatting: check the wire string `"1.20"` or scale after normalization.
- When checking PostgreSQL `NUMERIC(14,2)`: both value and scale read back can be checked, though driver/ORM scale behavior should be observed under the exact mapping.

### 8.3. JSON Number or JSON String?

JSON supports numbers, yet **does not require** every client to preserve arbitrary precision/scale. A JavaScript client using IEEE-754 `Number` can lose precision on large numbers or fractional parts; another JSON parser might parse directly into an exact decimal. Therefore, the API must state clearly:

- `"amount": "1234.50"`: **decimal string**, preserves trailing zeros, requires clients to use decimal-aware parsing; this is the example's choice.
- `"amount": 1234.50`: **JSON number**, usable if all parties ensure precision and semantics; never assume every client preserves scale 2 automatically.
- `"amountMinor": 123450`: integer minor units are another option, but must bind currency/exponent and respect client integer limits.

There is no single right format for every system. What matters most is that the **contract is published, versioned, and tested from client → storage → event**.

### 8.4. Money Must Accompany Currency and Rounding Rules

`"1234.50"` does not fully describe a monetary amount without currency, unit, and scale. This example contract restricts `currency = USD` and exact two fractional digits; other currencies have different minor-unit counts. If a system supports multiple currencies, scale and rounding policies must derive from the domain/currency contract rather than hardcoding "every currency has two decimal places".

```java
import java.math.RoundingMode;

BigDecimal input = new BigDecimal("12.345");

BigDecimal rounded = input.setScale(
    2, RoundingMode.HALF_EVEN
);
assertThat(rounded.toPlainString()).isEqualTo("12.34");

// If the contract forbids silent rounding:
assertThatThrownBy(() ->
    input.setScale(2, RoundingMode.UNNECESSARY)
).isInstanceOf(ArithmeticException.class);
```

`HALF_EVEN` is merely an **illustrative policy**, not a universal rule of accounting or payments. If a request contract requires exactly two decimal places, it is usually clearer to **reject** three-decimal inputs rather than silently rounding them. Rounding errors should have independent test cases.

## 9. PostgreSQL `NUMERIC(p,s)` and Domain Bounds

The example schema uses `NUMERIC(14,2)`:

- **Precision 14:** at most 14 significant decimal digits in the column.
- **Scale 2:** stores two digits after the decimal point.
- For ordinary positive values, at most 12 digits before the decimal point when two digits are used for the fraction.
- PostgreSQL may **round** inputs with more than two fractional digits upon column assignment, and reject inputs overflowing precision/scale bounds afterward. Never rely on the database as a substitute for API validation/contracts.

```sql
-- Example NUMERIC(14,2) column:
INSERT INTO orders (
    id, request_id, occurred_at, amount,
    currency, payment_method, status
) VALUES (
    '3cf709be-1788-424c-bfe0-f6eeffda6e2a',
    'decimal-demo-01',
    '2026-10-25T00:30:00Z',
    1234.50,
    'USD',
    'bank_transfer',
    'created'
);

SELECT amount FROM orders
WHERE request_id = 'decimal-demo-01';
```

This SQL snippet assumes the schema already exists and no duplicate row is present. Never run seed scripts as shared production migrations; tests should use isolated fixtures and explicit cleanup.

### Cases to Test

| Wire Input `amount` | Contract Requires Exact 2 Digits | Result per Example Contract |
|---|---|---|
| `"1234.50"` | Valid | 201, stores 1234.50. |
| `"0.01"` | Valid | Stores smallest positive amount per example rules. |
| `"0.00"` | Valid format, violates `amount > 0` | 400, no row. |
| `"1.2"` | Missing second fractional digit | 400, does not auto-format to `"1.20"`. |
| `"1.234"` | Excess fractional precision | 400, no silent rounding. |
| `"1e3"` | Not canonical string format | 400, does not interpret scientific notation. |
| `"1000000000000.00"` | 13 integer digits, exceeds chosen bounds | 400, does not wait for DB overflow. |
| `"NaN"` / `"Infinity"` | Invalid decimal string | 400. |
| `1234.50` (JSON number) | Wrong wire type since contract demands string | 400 or clear schema validation error. |

If an application accepts `"1.2"` and normalizes it to `"1.20"`, that is simply a **different contract**, not necessarily a bug. Write tests reflecting the published policy, avoiding turning design choices into universal laws.

## 10. A Concrete API Contract Pattern for Integration Testing

### 10.1. Requests/Responses with Clear Semantics

```json
{
  "requestId": "it-4dfc1",
  "occurredAt": "2026-10-25T02:30:00+02:00",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer"
}
```

Expected response:

```json
{
  "id": "b0ce6246-71a9-452a-9f83-6e9bce98ded9",
  "requestId": "it-4dfc1",
  "occurredAt": "2026-10-25T00:30:00Z",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer",
  "status": "created"
}
```

A testable contract should clarify:

- `occurredAt` is the timestamp of the **client-recorded event**, not server receipt time. If the server is the timestamp authority, the contract must specify using a `Clock` and returning server-recorded time instead of trusting client input.
- Request offset may differ from output because output standardizes on UTC.
- `amount` is a decimal string with two fractional digits, not a JSON number.
- `paymentMethod`/`status` are fixed wire enums independent of Java naming.
- `currency` is a validated code; this example considers only USD to avoid multi-currency scale policies.
- `requestId` supports idempotency/fixture isolation when required by the domain; a single request alone does not prove retry/exactly-once handling.

### 10.2. Assertions Must Check Both Structure and Content

If the code only writes:

```java
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
```

then it does not verify whether the response body serialized `"amount": "1234.50"` accurately. If JSON has `amount` as a number, `asText()` might still return `"1234.5"`, causing the test to overlook a type discrepancy. When the contract demands a string, assert **the node is textual** and matches the exact string. When the contract demands ISO UTC, parse to `Instant` **and** assert canonical `Z` formatting if alternative representations are disallowed.

## 11. Java DTO and Validation at the API Boundary

A clean design keeps fields with strict wire formats as `String` on the request and parses them deterministically into domain types:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.math.BigDecimal;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

record CreateOrderRequest(
    String requestId,
    String occurredAt,
    String amount,
    String currency,
    PaymentMethod paymentMethod
) {}

record ValidatedOrderInput(
    String requestId,
    Instant occurredAt,
    BigDecimal amount,
    String currency,
    PaymentMethod paymentMethod
) {}

final class OrderInputParser {

    private OrderInputParser() {}

    static ValidatedOrderInput parse(CreateOrderRequest request) {
        if (request == null
            || request.requestId() == null
            || request.requestId().isBlank()
            || request.occurredAt() == null
            || request.amount() == null
            || request.paymentMethod() == null) {
            throw badInput("Missing required field");
        }

        Instant occurred;
        try {
            occurred = OffsetDateTime.parse(
                request.occurredAt(),
                DateTimeFormatter.ISO_OFFSET_DATE_TIME
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw badInput("occurredAt must include UTC offset");
        }

        // Example intentionally accepts only USD and two fractional digits.
        if (!"USD".equals(request.currency())
            || !request.amount().matches(
                "[0-9]{1,12}\\.[0-9]{2}"
            )) {
            throw badInput("Unsupported currency/amount format");
        }

        BigDecimal amount = new BigDecimal(request.amount());
        if (amount.signum() <= 0) {
            throw badInput("amount must be positive");
        }

        return new ValidatedOrderInput(
            request.requestId(),
            occurred,
            amount,
            request.currency(),
            request.paymentMethod()
        );
    }

    private static ResponseStatusException badInput(String message) {
        return new ResponseStatusException(
            HttpStatus.BAD_REQUEST, message
        );
    }
}
```

This is an **illustrative implementation**, not a complete validation suite for a financial product. For example, it omits authentication, request size limits, duplicate IDs, timestamp precision, standardized JSON error codes, or business authorization. Additional tests are needed for those rules if included in the contract.

**Note:** `PaymentMethod` is the `@JsonCreator` enum from Section 7; unrecognized enum inputs may be rejected by Jackson **before** `OrderInputParser.parse(...)` is invoked. Tests should verify HTTP 400 over the real path with no DB side effects, rather than assuming all errors flow through the parser.

### 11.1. Never Use the Machine's Default Time Zone

Avoid:

```java
// Wrong under a contract requiring an offset:
// LocalDateTime.parse(input).atZone(ZoneId.systemDefault())

// Prone to monetary precision/scale errors:
// new BigDecimal(Double.parseDouble(request.amount()))
```

Environment time-zone bugs often do not appear on the test author's laptop, yet fail on runners configured with `TZ=UTC` or servers in other zones. Offset-bearing inputs/responses and Java `Instant` reduce this dependency.

### 11.2. Distinguish Parser Validation from DB Validation

The API should reject invalid data **before** writing to the database if the contract calls for HTTP 400. PostgreSQL constraints remain necessary as a final safeguard, yet `NUMERIC` or `CHECK` DB errors can surface as exceptions that must be mapped properly. A good negative test asserts both the **HTTP error contract** and **no row written**.

## 12. Integration Test: HTTP → Spring → PostgreSQL Testcontainers

Verification objectives:

1. A real HTTP request carries an offset timestamp, lowercase enum, and decimal string.
2. Controller/service processes the input per contract and returns HTTP 201.
3. Response canonicalizes the timestamp to UTC, preserves the two-decimal amount text, and keeps enum wire values.
4. Real PostgreSQL stores the **same instant**, **same decimal value**, and **same enum code**.
5. Fixtures are isolated by `requestId`, and cleanup does not rely on JUnit-thread transaction rollbacks.

Assumes a Spring Boot app with `POST /api/orders`, DTOs/parser, and migrations matching the examples above. Code uses Java 17+, JUnit Jupiter, AssertJ, Spring Boot Test, Jackson, Spring JDBC, PostgreSQL driver, and Testcontainers PostgreSQL. This test **does not provide the controller/service implementation itself**.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderWireContractIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_contract_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper jsonMapper;

    private String requestId;

    @Test
    void timestampEnumAndDecimal_surviveHttpToPostgres()
            throws Exception {
        requestId = "it-" + UUID.randomUUID();

        String body = """
            {
              "requestId": "%s",
              "occurredAt": "2026-10-25T02:30:00+02:00",
              "amount": "1234.50",
              "currency": "USD",
              "paymentMethod": "bank_transfer"
            }
            """.formatted(requestId);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);

        ResponseEntity<String> response = http.exchange(
            "/api/orders",
            HttpMethod.POST,
            new HttpEntity<>(body, headers),
            String.class
        );

        // ASSERT API: do not check only the status.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        JsonNode result = jsonMapper.readTree(response.getBody());
        assertThat(result.path("requestId").asText())
            .isEqualTo(requestId);
        assertThat(result.path("occurredAt").asText())
            .isEqualTo("2026-10-25T00:30:00Z");

        assertThat(result.path("amount").isTextual()).isTrue();
        assertThat(result.path("amount").asText())
            .isEqualTo("1234.50");

        assertThat(result.path("currency").asText())
            .isEqualTo("USD");
        assertThat(result.path("paymentMethod").asText())
            .isEqualTo("bank_transfer");
        assertThat(result.path("status").asText())
            .isEqualTo("created");

        // ASSERT real DB, not reading back service object cache.
        OrderRow stored = jdbc.queryForObject(
            """
            SELECT occurred_at, amount, currency,
                   payment_method, status
            FROM orders
            WHERE request_id = ?
            """,
            (rs, rowNum) -> new OrderRow(
                rs.getObject("occurred_at", OffsetDateTime.class)
                    .toInstant(),
                rs.getBigDecimal("amount"),
                rs.getString("currency"),
                rs.getString("payment_method"),
                rs.getString("status")
            ),
            requestId
        );

        assertThat(stored).isNotNull();
        assertThat(stored.occurredAt()).isEqualTo(
            Instant.parse("2026-10-25T00:30:00Z")
        );
        assertThat(
            stored.amount().compareTo(new BigDecimal("1234.50"))
        ).isZero();
        assertThat(stored.amount().scale()).isEqualTo(2);
        assertThat(stored.currency()).isEqualTo("USD");
        assertThat(stored.paymentMethod())
            .isEqualTo("bank_transfer");
        assertThat(stored.status()).isEqualTo("created");
    }

    @AfterEach
    void cleanup() {
        // Assumes no child tables/outbox/async consumers.
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId
            );
        }
    }

    record OrderRow(
        Instant occurredAt,
        BigDecimal amount,
        String currency,
        String paymentMethod,
        String status
    ) {}
}
```

### 12.1. Distinguishing What the Test Can and Cannot Prove

| Assertion | Protected Boundary | Does Not Automatically Prove |
|---|---|---|
| HTTP 201 | Server actually received and processed valid request | DB holds right data. |
| Response `occurredAt` in UTC `Z` | Canonical timestamp output contract | Original zone ID was saved. |
| Response `amount` is textual and `"1234.50"` | JSON wire did not silently convert to number or drop trailing zero | Arbitrary JS clients process decimals properly. |
| DB `occurred_at` equals `Instant` | Server → JDBC → PostgreSQL preserves instant | Region `Europe/Berlin` was retained. |
| DB `amount NUMERIC(14,2)` matches expected BigDecimal/scale | Decimal persistence retains value and scale | Currency conversion/tax rules in other logic. |
| `payment_method`/`status` match wire strings | JSON/domain/storage use stable codes per example | Legacy Kafka consumers understand the event. |

### 12.2. Why `@Transactional` Is Not on the HTTP Test

The JUnit test sends requests over a real port, so the server executes transactions on a separate thread. A test-managed transaction opened on the JUnit thread **will not roll back** rows committed by the server. Use isolated IDs and explicit cleanup. If the application writes `order_items`, `outbox`, or uses async consumers, cleanup must respect FK order and completion timing, or use an isolated database/schema.

### 12.3. If You Need to Test Another Time Zone

You do not necessarily have to change the entire CI time zone. Actively send request timestamps with different offsets, e.g., `2026-10-25T02:30:00+01:00`, and assert the instant `2026-10-25T01:30:00Z`. When investigating bugs tied to `ZoneId.systemDefault()`, running tests under a different runner time zone can be helpful, but note the difference explicitly and never leave results dependent on uncontrolled environment settings.

## 13. Negative Tests: Catching Bugs Before Partial Commits

The happy path does not catch timestamps missing offsets, unsupported enums, or excess amount precision. You must test scenarios **where no order may be created**.

### 13.1. Test Case Table

| Case | Modified Input | Expected API | Expected DB |
|---|---|---|---|
| Timestamp missing offset | `"2026-10-25T02:30:00"` | 400 per contract | No row for requestId |
| Invalid calendar timestamp | `"2025-02-29T10:00:00Z"` | 400 | No row |
| Two offsets, same instant | `02:30+02:00` and `01:30+01:00` | Same UTC instant in response (across two distinct requestIds) | Both instants equal |
| Repeated Berlin hour, different offsets | `02:30+02:00` and `02:30+01:00` | Two distinct instants | DB retains both exact instants |
| Unknown payment method | `"crypto_transfer"` | 400 | No row |
| Wrong case (strict enum) | `"BANK_TRANSFER"` | 400 | No row |
| Decimal insufficient scale | `"1234.5"` | 400 | No row |
| Decimal excess scale | `"1234.567"` | 400 | No row |
| Non-positive decimal | `"0.00"` | 400 | No row |
| Decimal out of range | `"1000000000000.00"` | 400 | No row |
| Decimal as JSON number | `1234.50` | 400 per string-only contract | No row |
| Null or missing field | `paymentMethod: null` | 400 | No row |

If the service validates and writes to the DB inside the same transaction, verify no partial commit occurs when an exception is thrown after an earlier write. A test asserting only HTTP 400 could still miss an erroneous order write.

### 13.2. Example Test: Unknown Enum Writes Nothing to DB

```java
@Test
void unknownPaymentMethod_isRejectedWithoutPersisting() {
    requestId = "it-" + UUID.randomUUID();

    String body = """
        {
          "requestId": "%s",
          "occurredAt": "2026-10-25T02:30:00+02:00",
          "amount": "1234.50",
          "currency": "USD",
          "paymentMethod": "crypto_transfer"
        }
        """.formatted(requestId);

    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);

    ResponseEntity<String> response = http.exchange(
        "/api/orders",
        HttpMethod.POST,
        new HttpEntity<>(body, headers),
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.BAD_REQUEST);

    Long rows = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE request_id = ?",
        Long.class,
        requestId
    );
    assertThat(rows).isZero();
}
```

This snippet assumes inclusion in `OrderWireContractIT`, using its injected fields and defined cleanup; `PaymentMethod.fromWire` must enforce a reject policy. For APIs with an error schema like `{"code":"INVALID_PAYMENT_METHOD"}`, add an assertion on the specific error code, not just the status.

### 13.3. Test JSON Node Types Too, Not Just String Values

Specifically for `amount`, converters may allow JSON numbers to coerce to `String` depending on Jackson settings. If the contract must **reject JSON numbers**, having `String amount` on the DTO and hoping the converter rejects numbers is not enough. Configure explicit deserialization/schema validation or custom JSON validation, and test `"amount": 1234.50` over real HTTP.

Thus, **the 400 expectation in the table** is the target policy; the illustrative implementation in Section 11 does not automatically enforce every JSON node-type rule during binding. Tests must clarify and verify the required behavior rather than inferring it from DTO field types.

## 14. Kafka/Outbox: Same Data Plus a Schema Version Boundary

An HTTP API can process properly while the producer emits a message violating the contract. For example, the `order.created.v1` event has this schema:

```json
{
  "eventType": "order.created.v1",
  "eventId": "evt-52a8",
  "requestId": "it-4dfc1",
  "occurredAt": "2026-10-25T00:30:00Z",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer",
  "status": "created"
}
```

In a pipeline with real Kafka:

1. API receives offset timestamp, string amount, and wire enum.
2. Service writes PostgreSQL; if using transactional outbox, writes event payload/fields in the **same DB transaction**.
3. Relay publishes the message after commit.
4. Consumer deserializes according to schema version and persists projection or executes logic.
5. JUnit/Awaitility or `StepVerifier` waits for **observed outcomes** by `eventId`/`requestId`, not just broker startup.

### 14.1. Cross-Message Cases to Protect

- **Producer serializes date:** event `occurredAt` matches the DB instant in canonical UTC.
- **Producer serializes money:** `amount` stays a two-decimal string, never turning into numeric `1234.5`.
- **Producer enum stability:** producer emits `"bank_transfer"`, not `BANK_TRANSFER` or ordinal `1`.
- **Consumer compatibility:** old/new schema versions are handled per policy; unrecognized enum values are never silently turned into wrong business values.
- **Idempotency:** if the relay delivers duplicates, the consumer produces no unwanted double side effects.
- **Negative path:** invalid HTTP inputs create no order/outbox/event rows.

### 14.2. DB Rollback and Already-Published Messages

A local PostgreSQL transaction cannot automatically undo a Kafka event already accepted by the broker. If a service sends to Kafka **before DB commit**, and a decimal/constraint error subsequently causes rollback, the message may still exist. The outbox pattern synchronizes **business row + outbox row** inside one DB transaction, though producer/consumer still require retries/idempotency.

To prove no event is emitted on bad requests, do not assert only "no outbox row" if the real architecture publishes directly to Kafka. Observe the exact boundary the system design uses.

### 14.3. Event Time and Processing Time Are Distinct

- `occurredAt`: when the business event happened per contract (may be client-supplied).
- `receivedAt`: when the API received the request.
- `publishedAt`: when the producer/relay emitted the message.
- `processedAt`: when the consumer processed it.

Never substitute these timestamps for one another; events can be delayed or replayed. If a consumer reads an old message and overwrites `occurredAt` with `Instant.now()`, tests should catch the loss of historical meaning.

## 15. Fixtures and Clocks: Avoiding CI Clock Dependency

### 15.1. Use `Clock` When Code Generates Timestamps

If the server creates `createdAt` or a TTL, inject `Clock` into the service:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock testClock = Clock.fixed(
    Instant.parse("2026-10-25T00:30:00Z"),
    ZoneOffset.UTC
);

Instant createdAt = Instant.now(testClock);

assertThat(createdAt).isEqualTo(
    Instant.parse("2026-10-25T00:30:00Z")
);
```

In Spring TestContext, configure an appropriate test `Clock` bean/override for the service. Never change the runner's OS clock or make the entire suite depend on uncontrolled `LocalDateTime.now()`.

### 15.2. Keep Locale Independent from Decimal Contracts

In some locales, numbers format as `1.234,50` using a comma as the decimal separator. However, the API example chooses the canonical wire `"1234.50"`. Never use `NumberFormat.getInstance()` with the default locale to build payloads unless the API explicitly permits locale-specific formats.

**UI localization differs from the API persistence contract:**

- UI may display `1,234.50` or `1.234,50` depending on locale.
- API sends the canonical decimal string.
- Service parses using `BigDecimal(String)`.
- Database stores `NUMERIC`.
- Events emit the same published canonical representation.

If an API must support multiple locales, parser/formatter contracts must specify locale explicitly and test every supported locale. Never rely on the test runner's locale.

### 15.3. ID, Time Zone, and Transaction Isolation

- Each test uses a unique `requestId` or separate DB/schema.
- When exact replay is needed, log the `requestId`, timestamp, and actual decimal input used.
- Never use PostgreSQL's default time zone as the "source of truth" for instants.
- When testing over HTTP, fixtures must commit before the server thread reads them.
- With async Kafka consumers, wait for completion and clean up after side effects stabilize.
- When using JUnit `@Transactional` with HTTP `RANDOM_PORT`, test rollbacks do not undo server-committed transactions.

## 16. Cross-Boundary Data Failure Diagnostic Matrix

| Symptom | Likely Cause | Evidence to Inspect |
|---|---|---|
| Passes on laptop, off by 7 hours in CI | System default zone used or local timestamp parsed without offset | Raw request, `ZoneId.systemDefault()`, DB session TimeZone, conversion code. |
| Two `02:30` requests yield same instant despite differing offsets | App drops offset during parse or uses `LocalDateTime` | Wire input, Java type, TIMESTAMPTZ row, expected instants. |
| Berlin 2026-03-29 02:30 silently shifts to 03:30 | Resolver auto-adjusts DST gap | ZoneRules and nonexistent local-time policy. |
| API returns `"BANK_TRANSFER"` instead of `"bank_transfer"` | Enum defaults to serializing `name()` | Jackson config, `@JsonValue`, actual response/event. |
| Consumer crashes after adding new enum | Missing compatibility policy/schema version | Event schema, consumer enum parser, DLQ/retry logs. |
| HTTP 201 yet DB amount is 1234.51 | Wrong rounding/calculation or precision loss | Request decimal string, BigDecimal ops, SQL NUMERIC, rounding rules. |
| Response amount changes from `"1.20"` to `1.2` | DTO/serializer changed string to JSON number | JSON node type, serializer, contract tests. |
| PostgreSQL reports numeric field overflow | Value exceeds `NUMERIC(p,s)` or validation missed it | Precision/scale, actual parameter, SQLState. |
| Timestamp query shows different offset after DB TimeZone change | `TIMESTAMPTZ` displays per session, instant not necessarily wrong | Compare `Instant`, not raw formatted text when contract does not require it. |
| Test passes yet Kafka event has wrong amount | Only asserted HTTP/DB, skipped event serializer | Outbox payload, topic/key/event, consumer outcome. |
| Test only runs in one time zone | Fixtures lack DST/offset cases and CI runs same config | Test matrix and explicit date/zone inputs. |

### Practical Investigation Sequence

1. Capture the sanitized **raw JSON request/event** and DB schema/migration version.
2. Verify wire types (string vs. number), enum codes, and date/time offsets.
3. Check which Java type the parser creates and whether default zone/locale is used.
4. Inspect persistence via PostgreSQL Testcontainers using type-safe queries and semantic comparisons.
5. If Kafka/outbox is involved, inspect the actual serialized payload and schema version.
6. Only then conclude whether the bug lies in the contract, conversion code, database, or test probe.
7. Save a minimal replayable fixture to turn into a regression test.

## 17. Hands-On Exercise: Catching Three Regressions Across the Same API

**Context:** the team recently refactored a Spring Boot app from a JDBC repository to Spring Data, renamed an enum in code, and added a Kafka consumer processing `OrderCreated`. Some CI builds are green, yet business data is skewed.

### Task A — Detecting Time-Zone Drift

**Given:** request `occurredAt = "2026-10-25T02:30:00+01:00"`.

**When:** POST creates an order over real HTTP.

**Then:** HTTP response has UTC instant `2026-10-25T01:30:00Z`; PostgreSQL `TIMESTAMPTZ` reads back the same instant; it must not become `2026-10-25T00:30:00Z`.

Add a `+02:00` case to prove **the same local clock 02:30 yields two distinct instants**. If the API also accepts `zoneId=Europe/Berlin`, explain the offset/zone validation policy.

### Task B — Protecting Enums During Refactoring

**Given:** request `paymentMethod = "bank_transfer"`.

**When:** renaming the internal Java enum identifier while keeping the wire code.

**Then:** HTTP response, PostgreSQL, and Kafka event still contain `"bank_transfer"`; legacy consumers following the contract can still parse it. Also send `"unknown_method"` and assert 400 with no new row.

Explain why checking only `enum == PaymentMethod.BANK_TRANSFER` in a unit test does not protect the JSON wire format.

### Task C — Preserving Decimals

**Given:** `amount = "1234.50"`, `currency = "USD"`.

**When:** creating an order and emitting an event.

**Then:** HTTP body has `amount` of type **string**, DB stores `NUMERIC(14,2)` with value 1234.50, and event JSON also holds `"1234.50"`. Send `"1234.567"` and assert a validation error rather than silently rounding to `1234.57`.

### Evidence Submission Table Template

| Boundary | Expected | Actual to Capture |
|---|---|---|
| HTTP request | Offset timestamp, lowercase enum, decimal string | Redacted raw JSON |
| Java/domain | `Instant`, `PaymentMethod`, `BigDecimal` | Parsed values, no `double` |
| Database | `TIMESTAMPTZ` instant, `NUMERIC(14,2)`, wire code | JDBC readback on Testcontainers |
| HTTP response | UTC `Z`, textual amount, stable enum | JsonNode type + exact text |
| Kafka event | Schema version, event time, wire enum, decimal string | Actual broker record/outbox payload |
| Negative path | 400 + no side effects | HTTP error + row/outbox count |
| CI | Tests actually executed, isolated fixtures | JUnit XML, requestId, DB image/migrations |

**Completion criteria:** at least one test over real HTTP and PostgreSQL; negative tests leave no leaked data; if testing Kafka, use a real broker/probe or explicitly document any substituted dependencies and evidence limits. Never claim a test with a mocked repository "verified PostgreSQL NUMERIC".

## 18. Pre-Merge Checklist

- [ ] Is every date/time field classified as an instant, local date/time, or zoned schedule?
- [ ] Does the event timestamp wire contract require an explicit offset/zone rather than parsing with default time zone?
- [ ] If using `ZonedDateTime`, are DST overlaps/gaps and resolver policies accounted for?
- [ ] Is PostgreSQL `TIMESTAMPTZ` used when storing instants, without assuming it retains IANA zone names?
- [ ] Do tests compare `Instant` after readback rather than comparing SQL session formatted strings?
- [ ] Is timestamp precision verified when Java uses nanoseconds while PostgreSQL stores microseconds?
- [ ] Do enums have public wire values independent of `name()` plus an unknown-value policy?
- [ ] Are JSON enums in HTTP and events checked as exact wire codes?
- [ ] Do monetary decimals use `BigDecimal` instead of `double` for calculations requiring precision?
- [ ] Is the decimal contract specified as JSON string, number, or minor units and tested by exact type?
- [ ] Are precision/scale/rounding policies published, with tests for range overflow and invalid inputs?
- [ ] Are DB `NUMERIC(p,s)`, constraints, and Java mappings tested against the real engine?
- [ ] Does currency/unit accompany amounts without assuming all currencies share the same scale?
- [ ] Do negative tests assert HTTP 4xx **and** zero contract-violating rows/outbox/events?
- [ ] Do fixtures have unique `requestId`s, explicit time/locale, and cleanup after async side effects?
- [ ] Do JUnit HTTP tests avoid relying on JUnit transaction rollbacks to clean up server rows?
- [ ] Do Kafka/outbox events preserve schema versions, time semantics, decimals, and enum wire codes?
- [ ] Does CI run all required tests without skipping due to Docker or Gradle/Maven filters?
- [ ] On failure, do logs capture redacted raw inputs, DB state, schema version, and correlation IDs?

## 19. Self-Check Questions

**1. Does `LocalDateTime` uniquely pinpoint an event globally?** No. It lacks an offset or zone/resolver; the same local timestamp can correspond to multiple instants or none in regions with DST.

**2. Is `+07:00` synonymous with `Asia/Ho_Chi_Minh`?** No. An offset is a fixed difference; a zone is a set of rules over time. Even though the two may match at one point in time, they do not carry the same meaning.

**3. Why can `"02:30+02:00"` and `"01:30+01:00"` be equal?** Because both convert to the same `00:30Z` on 2026-10-25.

**4. When `Europe/Berlin` has a repeated 02:30 hour, is `LocalDateTime` enough?** No. An explicit offset or a policy selecting which occurrence is required.

**5. Does `TIMESTAMPTZ` store `Europe/Berlin`?** No. It represents an instant; if the original zone is needed, store the zone ID separately.

**6. Why does Java `Instant` have nanoseconds while PostgreSQL readbacks differ?** PostgreSQL timestamps typically have microsecond precision, so contracts must agree on precision/rounding/truncation.

**7. Why can renaming a Java enum break an API?** If Jackson serializes `enum.name()`, the wire value changes with the constant name. Bind explicit wire codes and test responses/events.

**8. Should unrecognized enums always map to `UNKNOWN`?** No. It depends on domain policy; unsupported payment requests must usually be rejected, while read-model consumers may use versioning/DLQ policies.

**9. Are `BigDecimal("1.20")` and `BigDecimal("1.2")` equal?** Numerically they are equal via `compareTo`, yet differ in `scale` and are not equal via `equals`.

**10. Why does JSON `1234.50` not guarantee every client preserves scale?** JSON numbers do not force clients to store arbitrary-precision/scale decimals; some runtimes convert them to binary floating point. String/minor-unit contracts or decimal-aware parsing must be specified.

**11. Is `NUMERIC(14,2)` the only validation needed for amounts?** No. PostgreSQL may round inserted values, whereas an API contract may require rejecting more than two fractional digits before insertion.

**12. Why is asserting only HTTP 201 insufficient for this lesson?** It does not check the instant/enum/decimal values persisted in the DB or processed by the event serializer.

**13. If an HTTP test has `@Transactional`, do server-committed rows roll back with the test?** Not in a real HTTP server model running on a separate thread/transaction; explicit cleanup or isolation is required.

**14. With Kafka, how do you verify time and amount are unaltered?** Inspect the actual payload in the outbox/broker along with schema version, compare against HTTP/DB, and verify consumer outcomes by event ID.

**15. What is the most important rule of cross-boundary data testing?** Assert **data meaning** at each key boundary, not just Java types or HTTP statuses.

**Conclusion:** Dates/times, time zones, enums, and decimals are fields prone to "silent" regressions when traveling from HTTP JSON through Java/Spring, PostgreSQL, and messaging. Represent event times with clear instants, separate offsets from zone IDs, specify DST policies, use stable enum wire values, and handle exact money with BigDecimal/NUMERIC plus scale/rounding contracts. A trustworthy integration suite verifies wire formats, semantic conversions, persisted state, and event payloads while managing fixtures, transactions, and CI so bugs stay reproducible and are never masked by a green HTTP status.
