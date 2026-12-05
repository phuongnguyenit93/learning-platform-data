# Numeric Precision, Time Zones, and Data Compatibility During Conversion

## 1. Why Can a Value Change as It Moves Between Cassandra and Java?

In **Spring Data Cassandra**, data passes through multiple layers: Java domain values, entity mapping, `CassandraTemplate` or repositories, the **Java Driver**, **Apache Cassandra** CQL data types, and back to Java—often serialized onward as API JSON. Each layer can convert, truncate precision, or interpret values according to a time zone.

Three very common error categories are:

1. **Arithmetic:** a price of `0.1` is handled as `double`, then added or compared against exact decimal numbers; or a `varint` is narrowed to `int` and overflows.
2. **Time:** a client sends `"08:30"` in local time yet the backend records it as UTC, or a nanosecond `Instant` is stored in a `timestamp` column with only millisecond precision.
3. **Compatibility:** changing a column type or Java field type without accounting for legacy rows, scale, time zones, serializers, and rolling deployment order, causing old and new app versions to read values differently.

The goal of this lesson is to know **which types preserve domain meaning** and how to verify a value across the pipeline:

```mermaid
flowchart LR
    A["Input data<br/>JSON / form / event"] --> B["Java domain<br/>BigDecimal / Instant"]
    B --> C["Spring Data mapping<br/>Repository / CassandraTemplate"]
    C --> D["Java Driver<br/>CQL codecs / bind"]
    D --> E[("Cassandra<br/>decimal / timestamp / date")]
    E --> D
    D --> F["Returned data<br/>Java / JSON"]
```

**Principle:** *Choose types and conversion rules from business requirements first*, then map them to CQL and Java. Entity mapping alone cannot guarantee precision or time-zone semantics if source data or business rules are ambiguous.

## 2. Quick Reference Mapping for Key CQL Types

The table below summarizes common mappings with **Java Driver 4.x** and compatible Spring Data Cassandra versions. Spring Data may apply additional conversions; verify your library version and any custom converters configured in your project.

| CQL Type | Common Java Type | Precision and Range | When to Choose / Avoid |
| --- | --- | --- | --- |
| `tinyint` | `Byte` / `byte` | 8-bit signed integer, −128 to 127. | Very small integers; check bounds when parsing. |
| `smallint` | `Short` / `short` | 16-bit signed integer. | Small numeric codes/ranges with clear bounds. |
| `int` | `Integer` / `int` | 32-bit signed integer. | Standard counters within 32-bit limits. |
| `bigint` | `Long` / `long` | 64-bit signed integer. | Epoch milliseconds when contracts store numbers, large numeric IDs, large quantities. |
| `varint` | `BigInteger` | Variable-length integer. | Integers beyond 64 bits; account for storage, transfer, and processing overhead. |
| `decimal` | `BigDecimal` | Decimal backed by an arbitrary-precision integer plus scale. | Money, exchange rates, and exact decimal calculations; still define scale/rounding in domain logic. |
| `float` | `Float` / `float` | 32-bit IEEE 754 binary floating point. | Measurements tolerating rounding error; never use for money requiring unit-level accuracy. |
| `double` | `Double` / `double` | 64-bit IEEE 754 binary floating point. | Scientific/sensor calculations tolerating error; do not treat as an "extra-accurate decimal." |
| `counter` | Read value typically `long` | Counters use dedicated update mechanics, not regular `bigint` columns. | Use only when Cassandra counter semantics truly fit; retries can affect totals. |
| `timestamp` | `Instant` | Absolute instant, typically stored as milliseconds since Unix epoch. | Logs, events, payment timestamps; does not store original time-zone names. |
| `date` | `LocalDate` | Calendar date, **with no time of day or time zone**. | Birth dates, report dates, business-day buckets. |
| `time` | `LocalTime` | Time of day at nanosecond resolution; **with no date or time zone**. | Opening hours or time of day under an explicit convention. |
| `duration` | Java Driver `CqlDuration` | Months, days, and nanoseconds; not always a fixed number of seconds. | Calendar durations; requires explicit rules before converting to `Duration`. |
| `uuid` | `UUID` | 128-bit UUID value. | Identifiers independent of time zones or decimals. |
| `timeuuid` | `UUID` (UUID version 1) | UUID carrying a time component in its own format. | When `timeuuid` semantics are needed; **never** replaces a standalone `timestamp` when time-zone logic is required. |

**Choose types intentionally:** CQL `decimal` represents decimals accurately, yet does not enforce "two digits after the decimal point" on behalf of the application. CQL `timestamp` stores a point in time, yet does not remember whether the user selected `Asia/Ho_Chi_Minh` or `America/New_York`.

### Nullable vs. Primitive Fields in Entities

If a Cassandra column may have no value, prefer `Integer`, `Long`, or `Double` over primitive `int`, `long`, or `double` to distinguish **absent data** from **zero**. Entity constructors and defaults must stay consistent with mapping and APIs.

In particular, Cassandra primary keys never accept `null`. Never substitute defaults like `0` or Unix epoch to "patch" a missing key component; doing so creates or reads a **completely different partition**.

## 3. Decimal Precision: `decimal` and `BigDecimal`

### 3.1. Why `double` Cannot Represent Every Decimal Exactly

Binary floating point cannot represent all decimal fractions finitely. A classic example:

```java
double a = 0.1;
double b = 0.2;
System.out.println(a + b == 0.3);  // typically false
System.out.println(a + b);         // 0.30000000000000004
```

This is not a Cassandra bug; it comes from `double` representation. Whenever business logic computes invoice prices, taxes, or totals, use `BigDecimal` with an explicitly defined scale and rounding policy.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("0.10");
BigDecimal tax = new BigDecimal("0.20");
BigDecimal result = price.add(tax);

System.out.println(result);                    // 0.30
System.out.println(result.compareTo(new BigDecimal("0.30")) == 0); // true

BigDecimal ratio = BigDecimal.ONE
    .divide(new BigDecimal("3"), 4, RoundingMode.HALF_EVEN);
System.out.println(ratio);                     // 0.3333
```

**Constructing from strings** like `new BigDecimal("0.10")` preserves the exact input value. `new BigDecimal(0.1)` receives the already-approximated binary value, producing a long decimal fraction. `BigDecimal.valueOf(0.1)` uses the string form of the `double` and typically yields `0.1`, yet **cannot recover** precision already lost in earlier `double` arithmetic.

### 3.2. Precision, Scale, and Rounding Are Three Distinct Concepts

- **Precision** of a `BigDecimal` is the number of digits in its unscaled coefficient, not the number of bytes stored on disk.
- **Scale** is the number of digits to the right of the decimal point, which may be zero, positive, or negative.
- **Rounding mode** determines which value is chosen when a result cannot be represented at the target scale.

Examples:

| Java Value | Precision | Scale | Meaning |
| --- | ---: | ---: | --- |
| `new BigDecimal("12.30")` | 4 | 2 | Two decimal places; preserves the trailing zero in representation. |
| `new BigDecimal("12.3")` | 3 | 1 | Numerically equal to `12.30`, different Java scale. |
| `new BigDecimal("1230")` | 4 | 0 | Integer in decimal representation. |
| `new BigDecimal("1.235").setScale(2, HALF_EVEN)` | 3 after rounding | 2 | Yields `1.24`; rounding rules must be explicitly specified. |

**Easy to forget:** `new BigDecimal("12.30").equals(new BigDecimal("12.3"))` returns `false` because Java checks both value and scale, whereas `compareTo(...) == 0` returns `true` for numerical equality. When comparing prices from Cassandra against DTOs or external systems, decide whether to compare **numerical value** or **format/scale**.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal source = new BigDecimal("1250.755");
BigDecimal persisted = source.setScale(2, RoundingMode.HALF_EVEN);
// persisted = 1250.76

BigDecimal valueFromDatabase = new BigDecimal("1250.760");
boolean sameAmount = persisted.compareTo(valueFromDatabase) == 0; // true
boolean sameRepresentation = persisted.equals(valueFromDatabase); // false
```

`RoundingMode.HALF_EVEN` is chosen here to demonstrate syntax—**do not assume it applies by default to every currency, tax, or accounting rule**. Scale and rounding modes must align with business contracts, currencies, and calculation steps.

### 3.3. CQL `decimal` Preserves Decimals, Applications Must Still Enforce Rules

Table example:

```sql
CREATE TABLE IF NOT EXISTS learning.invoice_by_id (
    invoice_id uuid PRIMARY KEY,
    subtotal decimal,
    tax_rate decimal,
    total decimal
);

INSERT INTO learning.invoice_by_id
    (invoice_id, subtotal, tax_rate, total)
VALUES (
    11111111-1111-1111-1111-111111111111,
    1000.00,
    0.075,
    1075.00
);
```

Java mapping typically uses `BigDecimal` for all three columns. CQL `decimal` **does not automatically round to two decimal places**; if prices must have two decimal places, normalize and validate them before writing or in the domain layer.

In calculation services, validate non-negativity, magnitude bounds, scale, and business formulas; avoid passing `Double` into a `decimal` field assuming automatic conversion guarantees accuracy.

## 4. `float`, `double`, `varint`, and Bounded Numeric Conversions

### 4.1. When Is Floating Point Acceptable?

`float` and `double` suit sensor readings, simulations, or algorithms where **rounding error is acceptable**. `double` has more bits than `float`, yet both remain **binary approximations**.

```java
float f = 0.1f;
double d = 0.1d;

System.out.println(f == d); // false: two different approximations
```

If an input sensor has a physical tolerance of ±0.1°C, `double` can be completely reasonable. If a value is a **monetary amount reconciled to the exact cent**, use `decimal`/`BigDecimal` or fixed-bound smallest integer units.

Do not assume converting CQL `decimal` to 64-bit `double` is harmless: certain values and decimal digits cannot be represented exactly afterward. When serializing to JSON, JavaScript clients also default to binary floating-point `Number`, so design JSON contracts carefully.

### 4.2. Integer Narrowing: Overflow and Fractional Loss

CQL `int` covers 32 bits, while `bigint` covers 64 bits. CQL `varint` allows even larger integers. Java example:

```java
import java.math.BigDecimal;
import java.math.BigInteger;

long total = 3_000_000_000L;

// Wrong if treating this cast as a lossless conversion:
int truncated = (int) total;

// Better: catch overflow at the boundary immediately:
int checked = Math.toIntExact(total); // throws ArithmeticException

BigInteger huge = new BigInteger("123456789012345678901234567890");
long exactLong = huge.longValueExact(); // throws ArithmeticException if exceeding long

BigDecimal unitCount = new BigDecimal("42.50");
int exactCount = unitCount.intValueExact(); // throws ArithmeticException due to fractional part
```

The three `...Exact()` calls illustrate **error-detection cases**; they intentionally throw exceptions on the sample inputs. In real code, catch them and return clear validation errors instead of allowing silent truncation.

For `varint` in JSON, integers larger than `2^53 - 1` cannot be represented accurately by JavaScript `Number`. When an API must transmit large IDs or quantities losslessly, serialize them as **decimal strings** and document that clearly in the API schema.

### 4.3. `counter` Is Not a `bigint` for Arbitrary Assignments

CQL `counter` has its own update syntax and semantics, modified via increment/decrement rather than `INSERT` assignments like regular numeric columns. Correctness under retries depends on operation semantics and cluster conditions: on client timeout, retrying an increment can double-count.

Therefore, never slap a `Long` field on an entity and treat a `counter` column like a normal `bigint` without understanding Cassandra counter constraints and application idempotency.

## 5. `timestamp` Is an Absolute Instant, Not a Time Zone

Cassandra `timestamp` represents a **point on the timeline**, typically stored as milliseconds since the Unix epoch. It does not store a `ZoneId` or region name. With Java Driver 4.x, the standard Java counterpart is `java.time.Instant`.

Example:

```text
2026-11-25T08:30:00+07:00
                   |
                   | same instant
                   v
2026-11-25T01:30:00Z
                   |
                   v
Cassandra timestamp -> milliseconds since Unix epoch
```

The two strings with different offsets above denote **the exact same instant**. When reading from Cassandra, you know when the event occurred, **not** which time zone the user originally entered. To display it in the user's time zone, the application must get `ZoneId` from a profile or a separately stored column.

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant stored = Instant.parse("2026-11-25T01:30:00Z");
ZonedDateTime hcmTime =
    stored.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
ZonedDateTime utcTime = stored.atZone(ZoneId.of("UTC"));

// Same Instant, displayed in different local times.
System.out.println(hcmTime); // 2026-11-25T08:30+07:00[Asia/Ho_Chi_Minh]
System.out.println(utcTime); // 2026-11-25T01:30Z[UTC]
```

**UTC is ideal for representing and exchanging instants**, yet that does not mean every business rule must compute dates in UTC. For instance, a "November 25 revenue report in Vietnam" must define the day boundary in `Asia/Ho_Chi_Minh`, while `timestamp` still stores a zone-independent instant.

### 5.1. Sub-Millisecond Precision Loss

Java `Instant` holds nanoseconds, whereas CQL `timestamp` typically stores only **milliseconds**. Example:

```java
import java.time.Instant;

Instant original = Instant.parse("2026-11-25T01:30:00.123456789Z");
Instant persistedPrecision =
    Instant.ofEpochMilli(original.toEpochMilli());

System.out.println(original);           // ...00.123456789Z
System.out.println(persistedPrecision); // ...00.123Z
```

When the driver writes an `Instant` into `timestamp`, sub-millisecond digits cannot be preserved. If `timestamp` is a **clustering column**, two events separated by only a few microseconds collapse to the **exact same millisecond**. If the primary key relies solely on `timestamp`, they become the same row and overwrite each other.

**Design fix:** include a disambiguating key component (such as `event_id uuid`) or pick a model matching resolution needs. Never expect `Instant` in Java to mean CQL `timestamp` retains nanoseconds.

### 5.2. Timestamp Literals and Offsets

When writing CQL as strings, use ISO 8601 timestamps **with an explicit offset**, e.g.:

```sql
-- The two values below refer to the same point in time.
-- Run as two alternative values, not two independent rows.
'2026-11-25T08:30:00.123+07:00'
'2026-11-25T01:30:00.123Z'
```

These values are **literal illustrations**, not standalone SQL/CQL statements. In production code, bind `Instant` via prepared statements instead of concatenating timestamp strings into CQL. A timestamp string **without an offset** may be parsed using a client's default time zone and yield a completely different instant; never ingest ambiguous timezone-less strings.

## 6. `date`, `time`, and `duration` Cannot Substitute for `timestamp`

| CQL Type | What It Holds | What It Omits | Java Example |
| --- | --- | --- | --- |
| `date` | A calendar date (year-month-day) | Time of day, offset, zone | `LocalDate.of(2026, 11, 25)` |
| `time` | Hour/minute/second and nanoseconds within **a day** | Date, zone, instant | `LocalTime.parse("08:30:00.123456789")` |
| `timestamp` | Absolute instant to millisecond precision | IANA zone and full nanosecond precision | `Instant.parse("2026-11-25T01:30:00Z")` |
| `duration` | Calendar span of months/days/nanoseconds | A specific start or end instant | `CqlDuration` in Java Driver |

**`LocalDate` is not an instant at 00:00 UTC.** If a `date` column represents a business date in Ho Chi Minh City, `2026-11-25` is simply that calendar date—there is no `+07:00` offset stored inside it. To convert it into an instant, you must supply a time zone.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;

LocalDate day = LocalDate.of(2026, 11, 25);
LocalTime officeOpens = LocalTime.of(8, 30);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant openingInstant =
    day.atTime(officeOpens).atZone(zone).toInstant();
// openingInstant = 2026-11-25T01:30:00Z
```

CQL `time` retains nanosecond precision for **time of day**, yet that does not give CQL `timestamp` nanosecond precision. Combining `date` and `time` into an instant also requires a **zone/offset** and DST handling policy.

CQL `duration` differs from `java.time.Duration` when **months** are present: "add 1 month" can mean 28, 29, 30, or 31 days depending on the starting date. Never convert every `CqlDuration` into fixed milliseconds without a reference date and zone.

## 7. Time Zones, DST, and Business Dates

### 7.1. `LocalDateTime` Has No Time Zone

`LocalDateTime` holds only year-month-day-hour-minute-second; it cannot identify an instant without a zone or offset. Avoid calling `atZone(ZoneId.systemDefault())` simply because a server happens to have a default time zone: that default changes across containers, regions, and hosts.

When clients send a point in time, API contracts should require either:

- **An `Instant` or timestamp with offset**, such as `2026-11-25T08:30:00+07:00`; or
- **A local date-time and an IANA `ZoneId`** (e.g., `America/New_York`), paired with explicit rules for nonexistent or ambiguous DST times.

When DST ends in certain regions, `"01:30"` occurs **twice**, each with a different offset. When DST begins, certain local hours **never exist**. To detect ambiguity, never call `LocalDateTime.atZone(...)` blindly and accept its default choice.

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

LocalDateTime input =
    LocalDateTime.parse("2026-11-01T01:30:00");
ZoneId zone = ZoneId.of("America/New_York");

List<ZoneOffset> validOffsets =
    zone.getRules().getValidOffsets(input);

if (validOffsets.size() != 1) {
    throw new IllegalArgumentException(
        "Ambiguous or nonexistent local time; explicit offset required");
}

Instant instant = input.toInstant(validOffsets.get(0));
```

`2026-11-01` in `America/New_York` is a classic example for studying repeated hours when Daylight Saving Time ends. In the snippet above, throwing an exception is **intentional** to illustrate validation; a real app might prompt the user to select an offset.

### 7.2. Computing Bucket Dates from the Same Agreed `ZoneId`

Suppose the query is **"fetch records for device X on November 25 in Vietnam time."** The table uses partition key `(device_id, local_day)`.

From an `Instant`, the application must derive `local_day` using the exact same `ZoneId` specified by the bucketing rule:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant observedAt = Instant.parse("2026-11-25T01:30:00.123Z");

LocalDate localDay =
    observedAt.atZone(businessZone).toLocalDate();
// 2026-11-25
```

If writers compute `local_day` in UTC while readers query using Vietnam's calendar date, records near midnight land in the **wrong partition**. That is a data modeling bug, not something a Spring Data repository can fix automatically.

To construct bounds for reading one day in a zone, create a `[start, end)` interval: inclusive start, exclusive end.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate day = LocalDate.of(2026, 11, 25);

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();

// start = 2026-11-24T17:00:00Z
// end   = 2026-11-25T17:00:00Z
```

**Never add a fixed 24 hours to compute the next day across arbitrary zones.** DST transition days can be 23 or 25 hours long; `day.plusDays(1).atStartOfDay(zone)` respects calendar/zone rules, whereas `start.plus(24, HOURS)` can land on an unexpected calendar day.

## 8. CQL Example: Combining Exact Decimals and Time-Zone-Aware Dates

Let us design a table serving "a device's 50 latest readings for a business day," where each record carries a billable monetary amount whose decimal digits must be preserved.

Lab keyspace example:

```sql
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};
```

Table:

```sql
CREATE TABLE IF NOT EXISTS learning.readings_by_device_day (
    device_id uuid,
    local_day date,
    observed_at timestamp,
    reading_id uuid,
    billable_amount decimal,
    sensor_value double,
    sample_count int,
    local_time time,
    business_zone text,
    PRIMARY KEY ((device_id, local_day), observed_at, reading_id)
) WITH CLUSTERING ORDER BY (observed_at DESC, reading_id ASC);
```

In this schema:

- `(device_id, local_day)` is the **composite partition key**, enabling lookups for one device on a zone-defined date.
- `(observed_at, reading_id)` is the clustering key: newest first, with UUID disambiguating rows sharing the same millisecond.
- `billable_amount decimal` stores exact monetary amounts, while `sensor_value double` stores measurements with acceptable tolerance.
- `local_time time` expresses the record's local time of day; `business_zone text` records the time zone applied for bucketing. Store local time only when business logic truly requires it; `observed_at` remains the source of truth for the absolute instant.
- `sample_count int` must stay within 32-bit bounds; if it could grow larger, choose `bigint` upfront.

Inserting a row with a UTC instant and its corresponding Vietnam date/time:

```sql
INSERT INTO learning.readings_by_device_day (
    device_id, local_day, observed_at, reading_id,
    billable_amount, sensor_value, sample_count,
    local_time, business_zone
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T01:30:00.123Z',
    22222222-2222-2222-2222-222222222222,
    125000.75,
    23.7,
    3,
    '08:30:00.123000000',
    'Asia/Ho_Chi_Minh'
);
```

Querying using the **full composite partition key**:

```sql
SELECT device_id, local_day, observed_at, reading_id,
       billable_amount, sensor_value, sample_count,
       local_time, business_zone
FROM learning.readings_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND local_day = '2026-11-25'
LIMIT 50;
```

No `ALLOW FILTERING` is needed because the full partition is specified. When reading multiple days, the application must query the corresponding partitions and merge results as needed; Cassandra does not group consecutive days into a single partition automatically. As measurement volume grows, monitor partition sizes and hot partitions, and use appropriate fetch page sizes and paging state.

## 9. Entity Mapping with Spring Data Cassandra

With **Spring Boot 3.x** and the Spring Data Cassandra starter, application configuration may look like:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

`schema-action: NONE` keeps the application using schemas provisioned via CQL/migrations. Inside a Docker network, `contact-points` should point to the appropriate service address; `127.0.0.1` in this example targets an application running on the host with mapped ports.

### 9.1. Composite Key Containing `LocalDate` and `Instant`

The snippet below focuses on **type mapping** and **key ordering**:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class ReadingKey implements Serializable {

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "local_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate localDay;

    @PrimaryKeyColumn(
        name = "observed_at", ordinal = 0,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant observedAt;

    @PrimaryKeyColumn(
        name = "reading_id", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID readingId;

    // Add constructor, getters/setters, equals, and hashCode.
    // When creating keys, truncate observedAt to millisecond precision
    // if the domain uses it to look up a specific row.
}
```

Entity:

```java
import java.math.BigDecimal;
import java.time.LocalTime;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("readings_by_device_day")
public class ReadingEntity {

    @PrimaryKey
    private ReadingKey key;

    @Column("billable_amount")
    private BigDecimal billableAmount;

    @Column("sensor_value")
    private Double sensorValue;

    @Column("sample_count")
    private Integer sampleCount;

    @Column("local_time")
    private LocalTime localTime;

    @Column("business_zone")
    private String businessZone;

    // Add appropriate constructor and getters/setters.
}
```

This is a **mapping illustration**, not a complete production-ready class. When completing it, implement constructors/accessors, key equality, validation, and rules for computing `localDay` and `billableAmount`. A matching repository takes the form `CassandraRepository<ReadingEntity, ReadingKey>`.

Why do these Java types fit?

| Java Field | CQL | Meaning |
| --- | --- | --- |
| `UUID deviceId` | `uuid` | Device ID. |
| `LocalDate localDay` | `date` | Report date computed in the business zone. |
| `Instant observedAt` | `timestamp` | UTC instant, stored only to millisecond precision. |
| `UUID readingId` | `uuid` | Disambiguates readings sharing the same millisecond timestamp. |
| `BigDecimal billableAmount` | `decimal` | Monetary amount requiring decimal precision. |
| `Double sensorValue` | `double` | Measurement tolerating binary approximation error. |
| `LocalTime localTime` | `time` | Time of day; does not indicate a time zone on its own. |
| `String businessZone` | `text` | IANA time-zone ID per business contract. |

**Important:** if `LocalDate` or `Instant` requires custom converters in a specific framework version, test on your exact version. Never swap mechanically to `java.util.Date` or `String` to "fix" mapping; that can destroy time-zone semantics and validation.

### 9.2. Using `CqlSession` and Prepared Statements to Verify Data

Direct Java Driver example; the same session can underlie Spring Data repositories and `CassandraTemplate`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class DeviceReadingQuery {

    private final CqlSession session;
    private final PreparedStatement query;

    public DeviceReadingQuery(CqlSession session) {
        this.session = session;
        this.query = session.prepare(
            "SELECT device_id, local_day, observed_at, reading_id, " +
            "billable_amount, sensor_value " +
            "FROM learning.readings_by_device_day " +
            "WHERE device_id = ? AND local_day = ? " +
            "AND observed_at >= ? AND observed_at < ? LIMIT 50"
        );
    }

    public ResultSet readBusinessDay(UUID deviceId, LocalDate day) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant start = day.atStartOfDay(zone).toInstant();
        Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();

        return session.execute(
            query.bind(deviceId, day, start, end)
                 .setPageSize(50)
        );
    }
}
```

Here `day` must be computed using the **same business zone** used on write. The prepared statement binds `UUID`, `LocalDate`, and `Instant` with strong types, avoiding parsing offsetless timestamp strings. For larger queries, note that `LIMIT 50` caps total rows returned by the query while `setPageSize(50)` sets the fetch page size; never replace them with RDBMS-style `OFFSET`.

If a query only needs the 50 newest rows **across the entire day**, omit the `observed_at` range and rely on clustering order. Add range predicates only when filtering by a time window; clustering filters must still align with key order and partitioning strategy.

## 10. Conversions Across APIs and Other Boundaries

A value can be valid in Cassandra and Java yet break when transmitted over an API or passed to another system. Define **end-to-end** contracts.

### 10.1. JSON, Monetary Amounts, and Large Integers

Example payload preserving semantics:

```json
{
  "deviceId": "11111111-1111-1111-1111-111111111111",
  "localDay": "2026-11-25",
  "observedAt": "2026-11-25T01:30:00.123Z",
  "businessZone": "Asia/Ho_Chi_Minh",
  "billableAmount": "125000.75",
  "sensorValue": 23.7,
  "sampleCount": 3
}
```

In this API example, `billableAmount` is serialized as a **decimal string** to prevent clients from parsing it as an IEEE 754 `Number` and performing inaccurate financial math. Another API might use JSON numbers if every consumer is verified to handle exact decimals or bounded scale/precision; what matters is a **consistent, tested contract**.

When Java uses `BigInteger` beyond `2^53 - 1`, likewise prevent JavaScript clients from parsing it as a standard `Number`. Format timestamps with an explicit `Z` or offset so they never depend on a browser's default time zone.

### 10.2. Where Should DTO-to-Domain Conversion Happen?

It is best to enforce **a single normalization step at the API/domain boundary**:

1. Parse decimal inputs from strings into `BigDecimal`, validating scale, range, and rounding rules.
2. Parse timestamps from ISO 8601 strings with offsets or from an upstream `Instant`.
3. If a source provides only local date-time, require a `ZoneId` or offset; handle DST gaps/overlaps explicitly.
4. Compute `localDay` consistently in the business zone.
5. Truncate `observedAt` to milliseconds **before constructing the primary key** if rows will be looked up by that key; retain `readingId` to avoid colliding on same-millisecond events.
6. Persist via repositories/templates with matching Java types; verify round-trip values.

Avoid scattering rounding and time-zone logic across controllers, listeners, and mappers with conflicting defaults. A well-tested domain service or converter eliminates hard-to-reproduce discrepancies.

### 10.3. Not Every Type Conversion Is Lossless

| Conversion | Risk | Safer Alternative |
| --- | --- | --- |
| `decimal -> double` | Loses exact decimal digits. | Keep `BigDecimal`/decimal strings across precision-critical boundaries. |
| `double -> decimal` | Captures an already-approximated binary value; cannot recover original digits. | Parse decimals directly from raw text sources before any `double` conversion. |
| `varint -> bigint/int` | Value overflow. | Use `longValueExact`/`intValueExact` or explicit bounds checks. |
| `decimal -> int/long` | Drops fractional digits, risks overflow. | Convert only with `...ValueExact()` after domain validation. |
| `Instant nanos -> CQL timestamp` | Truncates sub-millisecond digits. | Normalize upfront and include a tie-breaker ID for distinct events. |
| `LocalDateTime -> Instant` | Lacks zone/offset; ambiguous during DST. | Require `OffsetDateTime` or `LocalDateTime + ZoneId` with a DST policy. |
| `CQL date/time -> Instant` | Missing date or zone. | Combine required components and specify the time zone. |
| `CqlDuration with months -> java.time.Duration` | No fixed second count without a start date. | Keep `CqlDuration` or apply an explicit calendar reference. |
| `decimal -> JSON number -> JavaScript` | Clients may compute with binary floats. | Use decimal strings or minor-unit integers with cross-platform tests. |

## 11. Data Compatibility When Changing Schemas or Frameworks

### 11.1. Changing a Java Type Does Not Change the Column Type

Suppose an existing column is `sensor_value double`, and the app wants `BigDecimal`. Changing only the Java field from `Double` to `BigDecimal` **does not turn legacy data into exact decimals**, and drivers/converters may fail reads when Java types conflict with CQL. Moreover, data originally written as `double` has already lost exact decimal precision.

Cassandra restricts changing column types via `ALTER TABLE`; **never assume** every alteration is permitted or value-preserving. A controlled migration plan looks like:

1. Clarify the exact semantics and scale of the new column, and whether raw source records exist to reconstruct exact values.
2. Create a **new column or new table** with the target CQL type rather than relying on risky in-place type alterations.
3. Deploy application code capable of reading both old and new data during the transition.
4. Backfill rows per approved rules with rate limits, load control, and reconciliation checks.
5. Cut over write and read paths while monitoring data quality metrics.
6. Drop legacy structures only after eliminating old consumers and verifying rollback readiness.

**If only rounded `float`/`double` values remain, no type cast can reconstruct the exact original decimal.** When business accuracy is mandatory, consult raw sources, compensation rules, or explicit business decisions.

### 11.2. Changing a Bucket's Time Zone Can Change the Partition Key

Suppose an application previously computed `local_day` in UTC and now wants `Asia/Ho_Chi_Minh`. For the same instant:

```text
2026-11-24T18:30:00Z
  -> UTC date:              2026-11-24
  -> Asia/Ho_Chi_Minh date: 2026-11-25
```

Because `local_day` is part of the **partition key**, this changes partition identity—**not just UI formatting**. Editing Java logic without migrating historical rows causes new-date queries to miss part of the dataset.

The proper approach typically involves: confirming the canonical zone per device/domain, recomputing buckets, rewriting rows under the new primary key (and handling old rows), running dual-read/dual-write compatibility during cutover, reconciling counts, and testing midnight/DST boundaries. Partition-key changes must be treated as **full data migrations**.

### 11.3. Rolling Deployments and Multiple Active Versions

If version A writes monetary amounts at scale 4 while version B forces scale 2, the two versions write different representations under the same primary key. If one writes offsetless timestamps assuming `UTC` while another uses host time zone, results also diverge.

Before rolling deployments, align on a shared contract:

- CQL column types and matching Java DTO/domain types.
- Rounding/scale rules and value comparison semantics.
- Instant/offset timestamp formats and the canonical zone for business dates.
- Null/default handling and integer range limits.
- Deployment order: schema before code, backward-compatible readers, then new writers.
- Readback verification, checksum/value comparisons, and rollback procedures.

Never rely on `SchemaAction` auto-updating tables per instance to handle numeric or time-zone migrations. Manage schemas via ordered migrations, especially when multiple application versions run concurrently.

## 12. How Performance, Paging, and Consistency Relate

Accuracy cannot be separated from the distributed data model:

- **Partition keys:** when bucketing `date` by business zone, every writer and reader must use the exact same zone; wrong dates mean **wrong partitions**, skewing or missing query results.
- **Clustering keys:** `timestamp` has millisecond resolution; add `reading_id` so same-millisecond events never overwrite one another. Align clustering order with "newest" queries.
- **Data size:** `varint` and `decimal` can be larger than fixed-width types; excessive unnecessary precision inflates storage, network, and CPU costs.
- **Paging:** partition-scoped queries with `LIMIT`/page size reduce per-batch transfer; they never fix wrong precision or wrong time-zone conversions.
- **Consistency levels:** `LOCAL_ONE`, `LOCAL_QUORUM`, etc. govern replica acknowledgments, **not** how `Instant` maps to `timestamp` or `BigDecimal` to `decimal`.
- **Retries:** write timeouts can happen after replicas already applied writes; use stable IDs, idempotency, and timestamp rules on retry. `counter` increments are not inherently idempotent.
- **Time-range queries:** convert date/zone boundaries into `Instant`s before binding; use `[start, end)` intervals to avoid dropping or double-counting midnight records.
- **Converter consistency:** if custom converters exist, verify they apply consistently across repositories, `CassandraTemplate`, and direct CQL paths.

Whenever changing data types or temporal rules, evaluate **business correctness**, **partition placement**, and **query performance** together rather than merely checking that Java compiles.

## 13. Testing Scenarios and Error Handling

### 13.1. Minimum Test Matrix

| Scenario | Test Input | Expected Outcome |
| --- | --- | --- |
| Decimals with trailing zeros | `12.30` and `12.3` | Numerically equal via `compareTo`; explicitly decide whether scale must be preserved. |
| Rounding | `1.235` at scale 2 with `HALF_EVEN` | `1.24`; test additional midpoints, negative numbers, and real currency rules. |
| Integer exceeding `int` bounds | `3_000_000_000L` | `Math.toIntExact` throws an exception instead of silently overflowing. |
| `BigInteger` too large for `long` | `123456789012345678901234567890` | `longValueExact` throws an exception. |
| Nanosecond `Instant` to `timestamp` | `2026-11-25T01:30:00.123456789Z` | Round-trip retains only millisecond precision. |
| Same instant, two offsets | `08:30+07:00` and `01:30Z` | Identical epoch milliseconds in Cassandra. |
| UTC near midnight vs. Vietnam time | `2026-11-24T18:30Z` | Business date in Vietnam is `2026-11-25`. |
| DST overlap | `2026-11-01T01:30` in New York | Require explicit offset; never guess an instant. |
| DST gap | Local time inside skipped spring-forward hour | Detect nonexistent local time; apply defined policy. |
| Nullable values | Missing `sensor_value` | Distinguish `null` from `0.0` in DTOs and entities. |
| Large integer JSON | Values exceeding `2^53 - 1` | Clients lose zero digits across serialization/deserialization. |
| Writer/reader zone mismatch on buckets | Instant near day boundary | Caught as partition mismatch in integration tests. |

### 13.2. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Monetary amounts drift by tiny fractions | `float`/`double` used or converted through JSON numbers | Trace back to the first binary float usage; enforce `decimal`/`BigDecimal` contracts. |
| `BigDecimal.equals` returns `false` despite equal numbers | Scale mismatch, e.g., `12.30` vs. `12.3` | Use `compareTo` for **numeric value**, or normalize scale when comparing representations. |
| Negative numbers after converting large ints | Overflow from narrowing cast | Use `Math.toIntExact` and explicit bounds validation. |
| Row lookup by timestamp key misses | Nanoseconds truncated on write, or reconstructed with wrong zone/offset | Match epoch milliseconds; stabilize primary keys with a disambiguating ID. |
| Records appear on previous/next day | `local_day` computed in UTC instead of business zone | Align write/read zones and migrate rows if partition keys are wrong. |
| Times shift after container deployment | Parsing local times using JVM/OS default time zone | Parse explicit offsets/zones, store `Instant`, avoid host defaults. |
| Missing or duplicated records on DST day | Adding fixed 24 hours or ignoring ambiguous local times | Compute intervals with `LocalDate.atStartOfDay(zone)` and check DST rules. |
| Mapping exception after changing Java field | CQL type incompatible with Java type/codec | Inspect schema and converters; execute proper migration. |
| API monetary digits change on frontend | JavaScript client parses JSON numbers as `double` | Use decimal strings or minor units with end-to-end integration tests. |
| Higher CL still returns wrong values | Value corrupted **before write** or wrong converter/partition key | Inspect source data, binders, and converters; CL cannot fix precision or time zones. |

### 13.3. Complete Practice Exercises

1. Create `learning.readings_by_device_day` in CQL; insert a sample row, read back via `cqlsh`, and verify `billable_amount`, `local_day`, and `observed_at`.
2. Map `ReadingKey`/`ReadingEntity` and save `new BigDecimal("125000.75")` using a repository or `CassandraTemplate`.
3. Write an `Instant` with 9 nanosecond digits, read it back from Cassandra, and compare against `Instant.ofEpochMilli(original.toEpochMilli())`.
4. Insert two rows with different `reading_id`s whose `observed_at` values truncate to the exact same millisecond; confirm both rows coexist in the same partition.
5. Compute the Vietnam calendar date and `[start, end)` bounds for `2026-11-24T18:30:00Z`; confirm it maps to partition `2026-11-25`.
6. Parse `LocalDateTime` during a DST transition in New York; observe `getValidOffsets` returning 0, 1, or 2 elements depending on the timestamp.
7. Test JSON round-trips for a large `BigInteger` and a high-precision `BigDecimal` when consumed by a JavaScript client.
8. Outline a migration plan if a system previously bucketed partitions in UTC and the API now requires local dates: new table, key rewrite, reconciliation, and rollout order.
9. Convert a `BigDecimal` with fractional digits to `long` using `longValueExact`, returning a validation error instead of silently truncating.
10. Observe read/write consistency levels while confirming CL does not control rounding rules or time-zone conversions on bound values.

## 14. Code Review Checklist

- [ ] Monetary and precision-critical values use `decimal`/`BigDecimal` built from accurate decimal sources.
- [ ] Scale, precision/bounds, and rounding modes follow business rules and have boundary tests.
- [ ] `float`/`double` are restricted to approximate measurements; exact decimals are never silently cast to float.
- [ ] Narrowing integer conversions use bounds checks or `...Exact()` methods.
- [ ] `timestamp` is treated as a millisecond-precision instant, without expecting stored time zones or nanoseconds.
- [ ] `date` and `time` are not confused with instants; time zones are specified explicitly when combining them.
- [ ] Local date-time inputs include an offset or `ZoneId` plus DST gap/overlap handling.
- [ ] Partition-key date buckets are computed **consistently** across writers, readers, backfills, and queries.
- [ ] Primary keys include a disambiguating component when multiple events share the same millisecond.
- [ ] Spring Data entity converters and CQL types are tested with real reads/writes, distinguishing `null` from defaults.
- [ ] JSON contracts for `BigDecimal`/`BigInteger`/`Instant` preserve full precision for clients.
- [ ] Numeric type or time-zone migrations include data backfills, dual-version compatibility checks, and rollback plans.
- [ ] Paging, CL, latency, and partition sizes are verified without confusing them with type-conversion correctness.

**Conclusion:** When building applications with Spring Data Cassandra, picking the right Java type alone is not enough. You must preserve **semantics and precision** as values flow through CQL, the driver, entities, and APIs: use `BigDecimal` for exact decimals, treat `timestamp` as millisecond instants, define explicit zones for business dates, and guard every potentially lossy conversion.
