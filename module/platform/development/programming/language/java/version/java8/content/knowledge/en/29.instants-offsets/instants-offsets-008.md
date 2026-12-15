# Precision When Transferring and Storing Temporal Data: Instant, Offsets, and Java

> **Module:** Java 8 — Instants and offsets. **Focus:** Preserving the **actual point in time**, **fractional seconds**, **offset**, and **data semantics** when sending across services, encoding as JSON/epoch, storing via SQL/JDBC, and reading back. The core `java.time` APIs in this lesson date from Java 8 and remain applicable in Java today.

## 1. The Practical Problem: Timestamps Crossing Multiple Systems

Consider a system recording transactions. A Java service creates:

~~~java
Instant eventTime =
        Instant.parse("2025-01-02T03:04:05.123456789Z");
~~~

This is an **illustrative snippet**; it requires `import java.time.Instant;`. This value contains a UTC point in time and a fractional second with **nine digits**, i.e., 123,456,789 nanoseconds past second 05.

The data may flow through:

~~~text
Java Instant
    |
    +--> JSON/API (ISO-8601 string or epoch number)
    |
    +--> Kafka/queue/event payload
    |
    +--> JavaScript or a service in another language
    |
    +--> JDBC/SQL (TIMESTAMP with its own precision)
    |
    +--> Read back into a java.time object
    |
    +--> Compared against the original value
~~~

If one step keeps only **milliseconds**, `.123456789` can become `.123`. If one step normalizes from `+07:00` to `Z`, **the Instant may stay unchanged** while **the original offset is gone**. If one step strips the offset altogether and stores a timezone-less timestamp, the information needed to identify the actual point in time can be lost.

**There is no single notion of "preserving a timestamp".** At least three aspects must be distinguished:

1. **Preserving the exact point on the timeline:** two representations resolve to the same `Instant`.
2. **Preserving resolution / fractional seconds:** for example, does going from nanoseconds to microseconds lose six digits? **No:** going from 9 digits down to 6 digits drops the **3** lowest nanosecond digits.
3. **Preserving what the sender originally expressed:** a `+07:00` string may need its original offset, format, or `ZoneId` retained depending on the business contract.

These three criteria can be independent. Data read back can match the exact *point in time* yet still differ from the input in offset or text.

## 2. Distinguishing Resolution, Accuracy, and Integrity

In temporal systems, the following concepts are frequently lumped together:

| Concept | Question | Example |
| --- | --- | --- |
| **Resolution** | What is the smallest step the data type can represent? | `Instant` stores fractional seconds down to nanoseconds, 9 digits |
| **Actual clock resolution** | What smallest step does the system clock actually advance by? | May only be micro/milliseconds depending on OS/JVM/hardware |
| **Accuracy** | How far does the clock deviate from true reference time? | Clock is off by 200 ms even when displaying 9 digits |
| **Wire precision** | How many digits does the transport format carry? | ISO timestamp with 9 digits vs. epoch millis |
| **Storage precision** | How many digits does the column/driver/database retain? | `TIMESTAMP(6)` may store only microseconds |
| **Semantic fidelity** | After a write/read cycle, does the data keep its original meaning? | Preserving Instant while losing the original offset |

An `Instant` object having a nanosecond field **does not prove the clock measured accurately to 1 ns**. For instance, calling `Instant.now()` and printing nine digits does not verify hardware precision or NTP synchronization.

**Principle:** explicitly define actual requirements for seconds, milliseconds, microseconds, or nanoseconds; clock synchronization strategy; each endpoint's capabilities; and the policy when one side does not support full granularity.

### 2.1. A Unit Conversion Table Worth Remembering

| Unit | Units per Second | Decimal Digits |
| --- | ---: | ---: |
| Second | 1 | 0 |
| Millisecond (ms) | 1,000 | 3 |
| Microsecond (µs) | 1,000,000 | 6 |
| Nanosecond (ns) | 1,000,000,000 | 9 |

For example, `05.123456789` consists of `123` ms + `456` µs + `789` ns. When keeping only 3 digits after the decimal point, the `456789` sub-millisecond nanoseconds are no longer present in the reduced-resolution representation.

Do not treat the number of **displayed** fractional digits as a measure of source accuracy. A formatter can print a dot and trailing zeros, yet trailing zeros add no physical accuracy.

## 3. Instant: A Point in Time, Epoch Seconds, and Nano-of-Second

`java.time.Instant` represents a point on the timeline. In its value model, it holds:

- A `long` count of whole seconds from epoch `1970-01-01T00:00:00Z`.
- An `int` nanosecond **within the second**, from `0` to `999_999_999`.

Key methods:

~~~java
Instant instant =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

long seconds = instant.getEpochSecond();
int nanos = instant.getNano();

Instant restored = Instant.ofEpochSecond(seconds, nanos);
boolean preserved = restored.equals(instant); // true
~~~

This is an **illustrative snippet**, using Java 8's `Instant`.

**Crucial point:** `getNano()` is not "total nanoseconds since 1970". It is only the nanosecond remainder **within the second**. For a precise protocol with low overflow risk, the `(epochSecond, nanoOfSecond)` pair is a strong representation when both sides agree on the contract.

### 3.1. Pre-Epoch Points and Positive Nanosecond Parts

~~~java
Instant beforeEpoch =
        Instant.parse("1969-12-31T23:59:59.999999999Z");

System.out.println(beforeEpoch.getEpochSecond()); // -1
System.out.println(beforeEpoch.getNano());        // 999999999
~~~

It is completely valid for `getEpochSecond()` to be negative while `getNano()` is positive. For a point **one nanosecond before the epoch**:

~~~text
epochSecond = -1
nanoOfSecond = 999999999

-1 second + 0.999999999 seconds = -0.000000001 seconds
~~~

If you invent a rule like "seconds = integer truncation toward 0" and assign a negative remainder, bugs can occur on pre-1970 points. Always define an explicit convention, or directly use `Instant.ofEpochSecond`/`getEpochSecond`/`getNano`.

### 3.2. Converting via Epoch Millis Is a **Precision-Reducing** Operation

~~~java
Instant original =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

long millis = original.toEpochMilli();
Instant fromMillis = Instant.ofEpochMilli(millis);
// 2025-01-02T03:04:05.123Z

boolean exact = original.equals(fromMillis); // false
~~~

`Instant.toEpochMilli()` returns milliseconds since the epoch. If the value contains sub-millisecond detail, the conversion **discards** that information. `Instant.ofEpochMilli(...)` cannot restore the lost digits.

In this example, the difference between the original point and the millisecond version is **456,789 ns**. After an encode/decode cycle through millis, `equals` is no longer true.

### 3.3. Numeric Overflow at Extreme Timestamps

`Instant` has a very broad domain, yet not every `Instant` can convert to **a single `long` of milliseconds**, and even fewer can be packed into **a single `long` of nanoseconds** since the epoch. `toEpochMilli()` can throw `ArithmeticException` if the millisecond count exceeds `long` bounds.

Do not build APIs assuming "`long epochNanos` suffices for every date representable by Instant". A `long` of nanoseconds since the epoch covers only a finite span around 1970, much smaller than `Instant`'s domain.

## 4. Instant and OffsetDateTime: Preserving the Instant vs. Preserving the Offset

`OffsetDateTime` stores **local date/time + UTC offset**, e.g.:

~~~text
2025-01-02T10:04:05.123456789+07:00
2025-01-02T03:04:05.123456789Z
~~~

These two strings represent **the same point in time**, yet differ in wall clock and offset.

~~~java
Instant instant =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

OffsetDateTime inPlusSeven =
        instant.atOffset(ZoneOffset.ofHours(7));

OffsetDateTime inUtc =
        inPlusSeven.withOffsetSameInstant(ZoneOffset.UTC);

System.out.println(inPlusSeven.toInstant().equals(inUtc.toInstant()));
// true
~~~

This is an **illustrative snippet** requiring imports `Instant`, `OffsetDateTime`, and `ZoneOffset`.

When transferring data:

- If you only need to know **when the event occurred**, passing/storing canonical UTC `Instant` is usually simplest.
- If you need to preserve **the offset declared by the source**, keep `OffsetDateTime` or send an additional original-offset field.
- If you need future scheduling in a **local time zone with DST rules**, a `ZoneId` (like `Europe/Paris`) differs from a fixed `ZoneOffset`. Designate regional zone metadata when business schedules require it.

### 4.1. equals() and isEqual() Are Not the Same

~~~java
OffsetDateTime a =
        OffsetDateTime.parse("2025-01-02T10:04:05+07:00");

OffsetDateTime b =
        OffsetDateTime.parse("2025-01-02T03:04:05Z");

boolean sameInstant = a.isEqual(b); // true
boolean sameRepresentation = a.equals(b); // false
~~~

This is an **illustrative snippet**. `OffsetDateTime.isEqual` asks **whether it is the same instant**. `OffsetDateTime.equals` additionally checks matching local date-time and offset. When verifying round-trips, define the **semantic** target before picking the assertion.

### 4.2. withOffsetSameInstant and withOffsetSameLocal

Do not confuse:

~~~java
OffsetDateTime localView =
        OffsetDateTime.parse("2025-01-02T10:04:05+07:00");

OffsetDateTime sameInstant =
        localView.withOffsetSameInstant(ZoneOffset.UTC);
// 2025-01-02T03:04:05Z

OffsetDateTime sameWallClock =
        localView.withOffsetSameLocal(ZoneOffset.UTC);
// 2025-01-02T10:04:05Z
~~~

`withOffsetSameInstant` preserves the actual point in time and adjusts the local clock to fit the new offset. `withOffsetSameLocal` keeps the local fields and swaps the offset, thereby **changing the actual point in time**. When a server normalizes incoming data to UTC, it usually wants **same instant**, not same local.

### 4.3. Offset Is Not ZoneId

A value `+07:00` states a specific offset. `Asia/Ho_Chi_Minh` is a regional ID with rules managed through time-zone data that can vary by historical era. An offset **lacks enough information** for long-term local reminder scheduling when a region has DST or rule changes.

Do not assume `+07:00` is permanently equivalent to every point in time for a specific region; when defining regional appointments, store the **regional `ZoneId`** alongside local values or store an appropriate representation.

## 5. Choosing a Wire Format for Data Transmission

### 5.1. Explicit ISO-8601/RFC 3339 Strings with UTC/Offset

It is usually best to choose a text format with an explicit offset:

~~~json
{
  "eventId": "evt-42",
  "occurredAt": "2025-01-02T03:04:05.123456789Z"
}
~~~

When the sender needs to preserve the original offset:

~~~json
{
  "eventId": "evt-42",
  "occurredAt": "2025-01-02T10:04:05.123456789+07:00"
}
~~~

This is **illustrative JSON**. Both payloads can denote the same instant. The receiver must parse into the proper type:

~~~java
Instant eventTime =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

OffsetDateTime sourceTime =
        OffsetDateTime.parse(
                "2025-01-02T10:04:05.123456789+07:00");

Instant normalized = sourceTime.toInstant();
~~~

This is an **illustrative snippet**. The producer should not strip `Z` or `+07:00` and assume the remainder is UTC. The offset-less string `2025-01-02T10:04:05.123456789` is insufficient to determine an instant.

**On specifications:** ISO-8601 has many variants; RFC 3339 is a commonly used profile for timestamp exchange on APIs. Contracts should specify accepted formats, whether timezone/offset is mandatory, maximum fractional digits, and error handling.

### 5.2. ISO_INSTANT and ISO_OFFSET_DATE_TIME

Java 8 provides suitable formatters:

~~~java
Instant instant =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

String utcText =
        DateTimeFormatter.ISO_INSTANT.format(instant);

OffsetDateTime offset =
        instant.atOffset(ZoneOffset.ofHours(7));

String offsetText =
        DateTimeFormatter.ISO_OFFSET_DATE_TIME.format(offset);
~~~

This is an **illustrative snippet** requiring `DateTimeFormatter` and related classes. With the data above:

~~~text
utcText    = 2025-01-02T03:04:05.123456789Z
offsetText = 2025-01-02T10:04:05.123456789+07:00
~~~

When using standard ISO formatters, objects carrying the right data can round-trip full nanosecond values. However, if the peer API **only supports 3 or 6 digits**, define a precision-reduction policy rather than silently truncating data.

### 5.3. toString() Does Not Promise Always Exactly 9 Digits

~~~java
Instant a = Instant.parse("2025-01-02T03:04:05Z");
Instant b = Instant.parse("2025-01-02T03:04:05.123Z");
Instant c = Instant.parse("2025-01-02T03:04:05.123456Z");
Instant d = Instant.parse("2025-01-02T03:04:05.123456789Z");
~~~

`Instant.toString()` uses ISO format, yet **the number of fractional second digits varies** depending on the value. Strings are not required to have fixed length. Therefore, **never validate timestamps by character count or slice strings at fixed indices**. Use parsers/formatters with explicit contracts.

Likewise, a value with zero nanoseconds does not become "less physically reliable" simply because the formatter omits `.000000000`. Zero in the fractional part can be accurately represented at any resolution.

### 5.4. Custom Patterns Can Drop Fractional Seconds

Example:

~~~java
DateTimeFormatter millisOnly =
        DateTimeFormatter.ofPattern(
                "uuuu-MM-dd'T'HH:mm:ss.SSSXXX");

String text = OffsetDateTime.parse(
        "2025-01-02T10:04:05.123456789+07:00")
        .format(millisOnly);
// 2025-01-02T10:04:05.123+07:00
~~~

This is an **illustrative snippet** using `OffsetDateTime` and `DateTimeFormatter`. The `SSS` pattern prints only **3 fractional second digits**. Parsing back from `text` cannot recover the dropped `456789` nanoseconds.

Do not "pad trailing zeros" and call that original precision. If rounding to milliseconds is required, apply a tested rule; a formatter is solely a presentation layer.

## 6. Using Epoch Time: Clarify Units and Value Ranges

API fields like `timestamp`, `createdAt`, or `time` are often sent as numbers **without stating the unit**. This is a common cause of actual points in time shifting by decades to tens of thousands of years.

### 6.1. Epoch Seconds and Epoch Milliseconds

~~~java
Instant instant =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

long seconds = instant.getEpochSecond();
long millis = instant.toEpochMilli();
int nanos = instant.getNano();
~~~

- `seconds` is **whole seconds** since the epoch, omitting the fractional part if used alone.
- `millis` is **milliseconds** since the epoch; does not preserve nanosecond resolution.
- `nanos` is **nanoseconds within the second**, which must be paired with `seconds` for the full value.

Numeric APIs should use unambiguous field names:

~~~json
{
  "epochSecond": 0,
  "nanoOfSecond": 123456789
}
~~~

This is an **example timestamp** representing `1970-01-01T00:00:00.123456789Z`. This numeric pair round-trips cleanly when clients use exact integers and construct via `Instant.ofEpochSecond(epochSecond, nanoOfSecond)`.

### 6.2. If Using a Single Numeric Field, Put the Unit in the Suffix

Self-describing name examples:

- `occurredAtEpochSeconds` — seconds since 1970 UTC.
- `occurredAtEpochMillis` — milliseconds since 1970 UTC.
- `occurredAtEpochMicros` — microseconds since 1970 UTC if the protocol truly supports it.
- `occurredAtEpochNanos` — nanoseconds since 1970 UTC if numeric types and time ranges are strictly controlled.

**Do not rename fields or change units without versioning the contract.** A client reading milliseconds as seconds can produce absurd timestamps or exceed time-domain limits.

### 6.3. JavaScript and Integer Precision

JavaScript `Number` is an IEEE-754 double, which **cannot accurately represent all integers** larger than `Number.MAX_SAFE_INTEGER = 2^53 - 1`. Modern epoch timestamps measured in **nanoseconds** have a magnitude around `10^18`, exceeding that safe integer zone.

Therefore, if passing epoch nanoseconds to JavaScript:

- Do not assume a JSON numeric literal will round-trip all bits of a nanosecond value.
- Consider ISO-8601 timestamp strings with offsets; or send a `seconds + nanos` pair with safe numeric contracts, or decimal strings.
- If using `BigInt` on the client, note that standard JSON serialization does not directly handle `BigInt` as a JSON Number. Clear schema and encode/decode rules are required.
- Current-era epoch **milliseconds** remain below JavaScript's safe integer limit, though that **does not restore lost nanoseconds**.

### 6.4. Decimal Seconds and Floating-Point

Avoid patterns like:

~~~java
double timestamp = instant.getEpochSecond()
        + instant.getNano() / 1_000_000_000.0;
~~~

This is an **anti-example snippet** if strict nanosecond preservation is required: `double` has finite bits, so adding a large epoch second count to a tiny nanosecond fraction can round away precision, failing to retain all 9 digits after the decimal point.

If a protocol mandates decimal seconds with 9 fixed fractional digits, consider representing them as **decimal strings** and using `BigDecimal` on both sides for exact arithmetic, with explicit rules for negative values and bounds. Usually it is simpler to use ISO text or a `seconds + nanos` pair.

### 6.5. Pre-Epoch Cases Are Prone to Sign Errors

Consider:

~~~java
Instant negative =
        Instant.parse("1969-12-31T23:59:59.999999999Z");

long ms = negative.toEpochMilli(); // -1
~~~

A point just **1 ns** before the epoch has a millisecond timestamp of `-1` in Java's millisecond representation, not `0`. Hand-rolled rounding using truncate-towards-zero can diverge around negative boundaries. Round-trip test suites should include **at least one pre-epoch timestamp**, not just positive modern dates.

## 7. Storing in SQL: Precision and Timezone Handling Differ Across DBMSs

There is no rule that "a `TIMESTAMP` column in every database preserves exactly 9 nanosecond digits". Some databases/column types only retain milliseconds or microseconds; some have declared precision; assignment may **round** or **truncate** depending on the DBMS, driver, and column type.

Conceptual illustration of declaring precision in a schema:

~~~sql
-- CONCEPTUAL SAMPLE ONLY: verify syntax/contract of your actual DB.
CREATE TABLE events (
    id BIGINT PRIMARY KEY,
    occurred_at TIMESTAMP(6) NOT NULL
);
~~~

`TIMESTAMP(6)` commonly indicates a target of **6 fractional second digits (microseconds)** in systems supporting this precision parameter. However, the **timezone semantics** of `TIMESTAMP`, actual precision, and how the database handles nanosecond inputs must be confirmed against the specific technology.

### 7.1. TIMESTAMP WITHOUT TIME ZONE and TIMESTAMP WITH TIME ZONE

Two type phrases appear across many DBMSs:

| Storage / Type | Can Represent | Must Verify |
| --- | --- | --- |
| SQL timestamp **without time zone** | Local date-time, no zone/offset info | Does app/driver implicitly convert timezones? |
| SQL timestamp **with time zone** | Typically used for timeline/offset points | Does the DB retain the original offset or normalize it? |
| Epoch millis as `BIGINT` | Integer milliseconds from epoch | Drops sub-millis; negative handling; `long` range |
| Epoch seconds + nanos in two columns | Pair representing `Instant` to nanos if column types suffice | Nano constraint `0–999999999`, negative rules |
| ISO timestamp as text | Can preserve exact received string if long enough | Validation, canonical format, indexing/querying/timezone |

**Important:** a column type containing the words "with time zone" **does not automatically guarantee preserving the textual offset sent by the client**. Several DBMSs normalize data to UTC/timeline points and do not store the original offset; reading back may yield `Z` even when `+07:00` was written.

If the application needs to know the original offset to display a receipt exactly as submitted, **store offset/zone metadata in a separate field** or pick a fitting schema and verify via real integration testing.

### 7.2. Microsecond Scenario Example

A Java Instant:

~~~text
2025-01-02T03:04:05.123456789Z
~~~

A system storing at most 6 digits may return one of these forms depending on its rules:

~~~text
2025-01-02T03:04:05.123456Z  (truncate down to microsecond)
2025-01-02T03:04:05.123457Z  (round to nearest microsecond)
~~~

**Do not assert that all databases behave identically.** Verify write and read-back behavior in your actual deployment environment, especially when transactions have finer precision than the database.

If business logic requires comparing timestamps without nanosecond discrepancy, a microsecond-only column **cannot satisfy the requirement**. If business logic permits microseconds, **normalize right at the boundary** under a consistent rule or clearly document the precision loss to callers.

### 7.3. JDBC 4.2 and java.time

JDBC 4.2 (in the Java 8 ecosystem) introduced mappings for several `java.time` types, yet **specific support still depends on the driver/database**. Commonly:

- `LocalDateTime` corresponds to timestamp data **without an offset**.
- `OffsetDateTime` corresponds to timestamp data **with timezone/offset** on supporting drivers.
- `Instant` may require explicit mapping; **do not assume every driver accepts `setObject(..., Instant)`**.
- `java.sql.Timestamp` holds a nanosecond field in Java, yet passing through a driver/column can still limit precision or alter timezone semantics.

The snippet below assumes the connection and column support JDBC's `OffsetDateTime` mapping:

~~~java
// Illustrative, assumes existing Connection conn,
// and events table with occurred_at compatible with offset timestamps.
OffsetDateTime utcValue = instant.atOffset(ZoneOffset.UTC);

try (PreparedStatement ps = conn.prepareStatement(
        "INSERT INTO events(id, occurred_at) VALUES (?, ?)")) {
    ps.setLong(1, eventId);
    ps.setObject(2, utcValue);
    ps.executeUpdate();
}
~~~

This is **not a standalone program**: it requires `conn`, `eventId`, `instant`, JDBC imports, and a valid schema. The key takeaway is not the INSERT syntax, but choosing a consistent **Java type + SQL type + conversion rule** and verifying actual results.

When reading, if supported by the driver:

~~~java
OffsetDateTime read =
        resultSet.getObject("occurred_at", OffsetDateTime.class);
Instant stored = read.toInstant();
~~~

This is an illustrative snippet assuming a valid `resultSet`. `stored` is only guaranteed to equal the original value if **the transport and storage path** truly avoids losing precision or misinterpreting timezones.

### 7.4. Real-World Example of the PostgreSQL Driver

The pgJDBC documentation describes common mappings: SQL `TIMESTAMP WITHOUT TIME ZONE` ↔ `LocalDateTime` and `TIMESTAMP WITH TIME ZONE` ↔ `OffsetDateTime`. The docs also note that the driver returns `OffsetDateTime` for the timezone-aware type at **UTC offset 0**, because the database stores a UTC point in time; it **does not retain the input offset as metadata**. pgJDBC does not directly support `Instant` among the listed `java.time` `getObject/setObject` mappings there.

This is an **example of one specific driver**, not a rule to extrapolate mechanically to Oracle Database, SQL Server, MySQL, SQLite, or every JDBC version. When using other engines, read the documentation for your running driver and column types.

### 7.5. When All 9 Digits Must Be Preserved

Consider strategies with explicit contracts:

1. Pick a **column type supporting nanoseconds** if the database/driver has proven round-trip fidelity.
2. Store **`epochSecond` in `BIGINT`** and **`nanoOfSecond` in an integer** constrained to `0..999999999`; reconstruct via `Instant.ofEpochSecond`.
3. Store an **ISO timestamp string** if original format/offset must also be kept, ensuring proper validation, indexing, and querying.
4. If finer precision is unneeded, **intentionally downgrade resolution** using an agreed unit and rounding/truncation rule; do not label it "lossless".

Every strategy has trade-offs: range queries, indexing, storage footprint, API compatibility, and legacy data migration. Do not choose two `seconds+nanos` columns merely because the digit 9 appears in source code; do so when business requirements genuinely demand nanosecond fidelity.

## 8. Precision-Reduction Policy: Truncate or Round?

### 8.1. truncatedTo by ChronoUnit

Java 8 provides `Instant.truncatedTo(TemporalUnit)`:

~~~java
Instant value =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

Instant micros = value.truncatedTo(ChronoUnit.MICROS);
Instant millis = value.truncatedTo(ChronoUnit.MILLIS);
Instant seconds = value.truncatedTo(ChronoUnit.SECONDS);
~~~

This is an **illustrative snippet**, requiring `java.time.temporal.ChronoUnit`. Results:

~~~text
micros  = 2025-01-02T03:04:05.123456Z
millis  = 2025-01-02T03:04:05.123Z
seconds = 2025-01-02T03:04:05Z
~~~

`truncatedTo` strips units smaller than the specified unit; it is not a rounding API using `HALF_UP` or `HALF_EVEN`. If a DB **rounds** on write while the application **truncates** before writing, expected round-trips can still diverge if the contract is inconsistent.

### 8.2. Negative Points Need Dedicated Testing

~~~java
Instant negative =
        Instant.parse("1969-12-31T23:59:59.999999999Z");

Instant byMillis = Instant.ofEpochMilli(negative.toEpochMilli());
// 1969-12-31T23:59:59.999Z
~~~

This snippet shows that a point 1 ns before the epoch becomes **1 ms before the epoch** when converted to milliseconds. Do not confuse this with Java integer division truncating toward 0 in a hand-written formula on negative total nanos. Test both pre- and post-epoch if historical data is supported.

### 8.3. Business-Rule Rounding

If the requirement is **round to nearest microsecond**, first specify:

- On an exact half-unit tie, round up, down, to even, or away from zero?
- For negative points in time, how is the rule applied along the timeline?
- Do values near a second boundary carry over into the next second?
- Do APIs and databases apply the exact same policy?
- Does it affect log ordering, closely spaced events, cursor pagination, or uniqueness keys?

Do not casually write `+500_000 nanos` followed by truncate while ignoring overflow, range limits, or negative values when software requires strictness. Use integer or `BigDecimal` arithmetic with explicit policies and boundary tests; or rely on a precision-reduction rule intentionally accepted by the system.

## 9. Timestamps in JSON, Message Buses, and Polyglot Systems

### 9.1. Contract Conventions to Establish Up Front

A solid schema should define:

1. **Semantic kind:** absolute point in time or calendar date/time?
2. **Wire type:** offset timestamp string, epoch milliseconds, or `seconds+nanos` pair?
3. **Unit:** seconds/millis/micros/nanos — never force readers to guess from digit count.
4. **Precision:** maximum supported digits, and whether fractional digits are mandatory.
5. **Normalization:** is UTC `Z` mandatory, or are arbitrary offsets accepted?
6. **Offset/Zone:** must the original offset be retained? Is regional `ZoneId` also needed?
7. **Validation:** how to handle missing offsets, out-of-range timestamps, or malformed decimals?
8. **Compatibility:** could older clients misread a new payload's unit?

When only an event timestamp is needed, a canonical UTC string field usually interoperates well:

~~~json
{
  "eventType": "PAYMENT_ACCEPTED",
  "occurredAt": "2025-01-02T03:04:05.123456789Z"
}
~~~

When local context must also be preserved, separate the fields:

~~~json
{
  "occurredAt": "2025-01-02T03:04:05.123456789Z",
  "sourceOffset": "+07:00",
  "sourceZoneId": "Asia/Ho_Chi_Minh"
}
~~~

This is **illustrative JSON**: `sourceZoneId` is only accurate if the system actually knows the origin region; never guess a regional `ZoneId` from `+07:00` alone.

### 9.2. Protobuf, Avro, Kafka, and Serialization Frameworks

A messaging framework does not automatically guarantee precision just because Java uses `Instant`. The wire schema dictates how much information can be carried:

- A schema with **seconds + nanos** can preserve subsecond precision if serializers and consumers implement it properly.
- A schema with only **epoch millis** loses sub-1 ms data.
- A schema using **double seconds** can round at sub-nanosecond levels due to binary floating-point limits.
- A schema using **ISO strings** can preserve full digits if not truncated by a formatter/adapter.
- On the same queue, two client versions may use different serializers: compatibility tests and versioned contracts are essential.

Do not infer the behavior of every serializer from its technology name. For JSON libraries, ORMs, Avro/Protobuf adapters, and message schemas, verify the configuration of **the exact version in use** and test encode/decode outputs in a real environment.

### 9.3. Default Timezones Must Not Be Decided Implicitly

When a server receives `"2025-01-02T03:04:05"` **without an offset**, do not assume it is UTC just because the JVM runs in UTC; nor assume it is Vietnam time just because the user is in Vietnam. Business logic must specify the timezone or reject under-specified payloads.

Similarly, if a DB column stores a local timestamp, reading it and calling `atZone(ZoneId.systemDefault())` can alter its meaning when deployed to a container in another region.

## 10. Round-Trip Verification: Know Exactly What Is Preserved

A **round-trip** is the journey encode → send/store → decode. Tests should not merely assert "the parser did not throw"; they must verify data invariants per contract.

### 10.1. Case Requiring Zero Nanosecond Loss

~~~java
Instant before =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

String text = DateTimeFormatter.ISO_INSTANT.format(before);
Instant after = Instant.parse(text);

boolean lossless = before.equals(after); // true
~~~

This is an **illustrative snippet**. With the same ISO API inside Java, no precision-reduction step occurs so the value stays intact. In real API/DB tests, verify the output **immediately after the real integration step**, not just an in-JVM round-trip.

### 10.2. Case Intentionally Preserving Only Microseconds

~~~java
Instant before =
        Instant.parse("2025-01-02T03:04:05.123456789Z");

Instant normalized =
        before.truncatedTo(ChronoUnit.MICROS);

// Suppose a transport channel has been proven to retain exact microseconds.
// Then compare the output against normalized, not arbitrarily against before.
~~~

This is an **illustrative snippet**, without assuming every database/driver truncates automatically. If the database rounds instead of truncates, expected values must follow the **verified actual rule**. Never accept a large discrepancy and call it "accurate enough" if business logic requires nanosecond transaction ordering.

### 10.3. Case Preserving Instant While Normalizing Offset

~~~java
OffsetDateTime before =
        OffsetDateTime.parse(
                "2025-01-02T10:04:05.123456789+07:00");

OffsetDateTime normalized =
        before.withOffsetSameInstant(ZoneOffset.UTC);

boolean sameEvent = before.isEqual(normalized); // true
boolean sameValue = before.equals(normalized);  // false
~~~

If the contract only preserves **the actual point in time**, testing `before.toInstant().equals(normalized.toInstant())` or `isEqual` is appropriate. If the contract requires **the original offset**, such a test is **insufficient**; you must verify the offset field is retained.

### 10.4. Minimum Test Case Matrix

| Test Case | Purpose |
| --- | --- |
| No fractional seconds: `...:05Z` | Zero-nanosecond case |
| `.100Z` | Preserves trailing zero in fractional representation properly |
| `.123Z` | Millisecond |
| `.123456Z` | Microsecond |
| `.123456789Z` | Nanosecond |
| `.999999999Z` | Second-rollover boundary |
| `1969-12-31T23:59:59.999999999Z` | Negative epoch, division/rounding rules |
| `+07:00` and `Z` for same instant | Offset preservation |
| Local string without offset | Rejected or handled by explicit ingestion rule |
| Timestamp outside DB range | Fails cleanly, no silent wrap |
| DB column precision smaller than input | Verified truncate/round policy |
| Write/read via **real driver** | Detects mapping behavior differing from in-memory |

Run the same test dataset across **Java → API → peer service → DB → Java** and verify rules at each boundary.

## 11. Complete Java 8 Program: Preserving and Losing Precision

Save as **TimestampPrecisionDemo.java**. The program makes no DB or network calls; it simulates conversions commonly encountered during transport and storage. Using fixed inputs ensures stdout does not depend on default timezone, wall-clock time, or environment.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;

public class TimestampPrecisionDemo {
    public static void main(String[] args) {
        Instant precise =
                Instant.parse("2025-01-02T03:04:05.123456789Z");

        OffsetDateTime plusSeven =
                precise.atOffset(ZoneOffset.ofHours(7));
        OffsetDateTime utc =
                plusSeven.withOffsetSameInstant(ZoneOffset.UTC);

        System.out.println("instant = " + precise);
        System.out.println("offset = " + plusSeven);
        System.out.println("UTC offset view = " + utc);
        System.out.println("same instant = "
                + plusSeven.toInstant().equals(utc.toInstant()));
        System.out.println("OffsetDateTime.equals = "
                + plusSeven.equals(utc));
        System.out.println("OffsetDateTime.isEqual = "
                + plusSeven.isEqual(utc));
        System.out.println("nano of second = " + precise.getNano());

        Instant micros = precise.truncatedTo(ChronoUnit.MICROS);
        Instant millis = precise.truncatedTo(ChronoUnit.MILLIS);
        System.out.println("truncate micros = " + micros);
        System.out.println("truncate millis = " + millis);
        System.out.println("lost nanos to micros = "
                + (precise.getNano() - micros.getNano()));
        System.out.println("lost nanos to millis = "
                + (precise.getNano() - millis.getNano()));

        Instant epochMilliRoundTrip =
                Instant.ofEpochMilli(precise.toEpochMilli());
        System.out.println("epoch millis roundtrip = "
                + epochMilliRoundTrip);
        System.out.println("epoch millis lossless = "
                + precise.equals(epochMilliRoundTrip));

        Instant pairRoundTrip =
                Instant.ofEpochSecond(
                        precise.getEpochSecond(), precise.getNano());
        System.out.println("seconds+nanos lossless = "
                + precise.equals(pairRoundTrip));

        String isoInstantText =
                DateTimeFormatter.ISO_INSTANT.format(precise);
        System.out.println("ISO instant roundtrip = "
                + precise.equals(Instant.parse(isoInstantText)));

        String offsetWire =
                plusSeven.format(
                        DateTimeFormatter.ISO_OFFSET_DATE_TIME);
        OffsetDateTime decoded =
                OffsetDateTime.parse(offsetWire);
        System.out.println("ISO offset roundtrip = "
                + plusSeven.equals(decoded));

        OffsetDateTime wrongChange =
                plusSeven.withOffsetSameLocal(ZoneOffset.UTC);
        System.out.println("same local changes instant = "
                + !precise.equals(wrongChange.toInstant()));

        Instant negative =
                Instant.parse("1969-12-31T23:59:59.999999999Z");
        System.out.println("negative epoch second = "
                + negative.getEpochSecond());
        System.out.println("negative nanos = " + negative.getNano());
        System.out.println("negative epoch millis = "
                + negative.toEpochMilli());

        Clock fixed = Clock.fixed(precise, ZoneOffset.UTC);
        System.out.println("fixed clock matches = "
                + Instant.now(fixed).equals(precise));
    }
}
~~~

Compile with JDK 17+ while locking API and language level to **Java 8**:

~~~bash
javac --release 8 TimestampPrecisionDemo.java
java TimestampPrecisionDemo
~~~

**Exact stdout:**

~~~text
instant = 2025-01-02T03:04:05.123456789Z
offset = 2025-01-02T10:04:05.123456789+07:00
UTC offset view = 2025-01-02T03:04:05.123456789Z
same instant = true
OffsetDateTime.equals = false
OffsetDateTime.isEqual = true
nano of second = 123456789
truncate micros = 2025-01-02T03:04:05.123456Z
truncate millis = 2025-01-02T03:04:05.123Z
lost nanos to micros = 789
lost nanos to millis = 456789
epoch millis roundtrip = 2025-01-02T03:04:05.123Z
epoch millis lossless = false
seconds+nanos lossless = true
ISO instant roundtrip = true
ISO offset roundtrip = true
same local changes instant = true
negative epoch second = -1
negative nanos = 999999999
negative epoch millis = -1
fixed clock matches = true
~~~

### 11.1. Reconciling Result Groups

1. The initial `Instant` has `.123456789`; converting to `+07:00` shifts `03:04` to `10:04` while preserving the instant.
2. Normalizing to UTC via `withOffsetSameInstant` preserves `Instant` yet changes the offset, so `OffsetDateTime.equals` is false while `isEqual` is true.
3. `truncatedTo(MICROS)` retains `.123456`, dropping `789 ns`. `truncatedTo(MILLIS)` retains `.123`, dropping `456789 ns`.
4. `toEpochMilli` followed by `ofEpochMilli` likewise degrades to `.123` and cannot recreate `.123456789`. That is **precision loss**, not just formatting change.
5. The `getEpochSecond` + `getNano` pair reconstructs the exact value via `ofEpochSecond`, hence lossless.
6. ISO strings of `Instant` and `OffsetDateTime` preserve values across the example's encode/decode cycle.
7. `withOffsetSameLocal(UTC)` keeps the `10:04` clock while attaching UTC offset, shifting the actual point by 7 hours, so `same local changes instant` is true.
8. Negative time `-1 ns` is represented by epochSecond `-1` + nano `999999999`; converting to milliseconds returns `-1`.
9. `Clock.fixed` uses the input Instant directly, so `Instant.now(fixed)` equals the specified value regardless of host timezone.

**Verification scope note:** the program proves Java APIs and in-memory conversions. It **does not replace integration tests** against a real database, real driver, and real JSON serializer. The key lesson is to verify fidelity at actual system boundaries.

## 12. Storage Architecture: When to Use UTC vs. Keeping the Offset?

### 12.1. Event Logs, Audit Logs, and Payments

Usually, business logic cares about **when an event occurred** for sorting or reconciling on the timeline. Useful design:

- Use `Instant` as the domain model or canonical UTC timestamp.
- Choose a clear wire format, such as ISO `Z` text or a `seconds+nanos` pair.
- Choose DB column type and precision matching real requirements; ensure serializers/drivers do not alter instants outside policy.
- When displaying to users, convert from `Instant` to `ZonedDateTime` in a chosen zone.

There is no need to store every request's offset if the offset carries no business meaning. However, if auditing must prove the raw data received by the system, you may need to store the raw payload or original offset as separate metadata.

### 12.2. Local Appointments

"Next Monday at 09:00 in Paris" is not the same as "a single finalized fixed Instant". If a schedule can occur in a DST region:

- Store the business-meaningful local date and time.
- Store the location's **`ZoneId`**.
- Define handling for DST gaps/overlaps and time-zone rule changes.
- Convert to an `Instant` only when generating execution/reminder tasks, per explicit policy.

A standalone `OffsetDateTime` storing today's offset is **not** enough as a rule for weekly schedules across seasons when the region's offset changes.

### 12.3. Importing Legacy Data Missing Offsets

For legacy data like `2025-01-02 10:04:05.123` lacking a zone, do not blindly attach `UTC` just to make the schema look clean. You must determine how the legacy system defined timestamps and its host timezone at creation time. If unknown, mark the data as under-specified or establish an audited migration policy.

A lost offset cannot be recovered from `LocalDateTime` alone. A local date/time can correspond to multiple Instants, or no valid Instant in a DST-observing zone.

## 13. Common Mistakes and How to Avoid Them

### Mistake 1 — Seeing Instant Support 9 Digits and Concluding the Clock Measures 1 ns

No. Representational capacity differs from physical source accuracy. **Fix:** separate clock-source, time-sync, data, and storage-precision requirements.

### Mistake 2 — Converting Instant Through epochMillis and Expecting Original Equality

`toEpochMilli` drops sub-millisecond parts. **Fix:** choose ISO text/`seconds+nanos` pairs, or explicitly accept and normalize precision.

### Mistake 3 — Forgetting Numeric Timestamp Units

One API sends seconds while the consumer treats it as millis; both use `long`, so the compiler catches nothing. **Fix:** include units in field names and add contract/schema validation.

### Mistake 4 — Using Epoch Nanoseconds as a JavaScript Number

Modern nanosecond counts exceed the safe integer range. **Fix:** use ISO strings, `seconds+nanos` pairs, or decimal strings with controlled parsers.

### Mistake 5 — Using double to Combine Seconds and Nanos

IEEE-754 cannot preserve all nanosecond parts when seconds are large. **Fix:** use an integer pair, `BigDecimal`, or ISO text.

### Mistake 6 — Assuming TIMESTAMP(6) Stores Full Nanoseconds

Six fractional second digits usually reach only microseconds. **Fix:** verify column types and run round-trip tests with `.123456789`.

### Mistake 7 — Thinking TIMESTAMP WITH TIME ZONE Always Retains the Original Offset

Some DBs normalize to UTC. **Fix:** if the original offset is needed, store a separate field and verify on the driver in use.

### Mistake 8 — Parsing Offset-Less Timestamps as UTC

A local string is insufficient to identify an Instant. **Fix:** require an offset/zone, or have a formally defined interpretation rule for that data channel.

### Mistake 9 — Using .SSSXXX Format and Expecting Round-Trips to Retain Nanos

A 3-digit formatter no longer holds `.123456789`. **Fix:** use appropriate ISO formatters or explicit precision contracts.

### Mistake 10 — Using equals to Compare OffsetDateTimes When Only Same Instant Matters

Two timestamps carrying different offsets for the same point in time can have `equals == false`. **Fix:** `toInstant().equals(...)` or `isEqual(...)` for timeline comparisons.

### Mistake 11 — Using withOffsetSameLocal to Normalize to UTC

Changing the offset while keeping the local clock **changes the instant**. **Fix:** `withOffsetSameInstant(ZoneOffset.UTC)`.

### Mistake 12 — Expecting Default JSON Serialization to Match Across All Services

The same Java type with different serializers/configs can encode as millis, strings, or arrays. **Fix:** lock down wire schemas and run integration tests across real versions.

### Mistake 13 — Failing to Test Pre-1970 Years

Negative division truncation rules can cause off-by-one-millisecond or off-by-one-second bugs. **Fix:** test `1969-12-31T23:59:59.999999999Z` and negative boundary points.

### Mistake 14 — Generating Unique IDs Solely from Timestamps

Even with nanosecond precision in `Instant`, clocks do not guarantee uniqueness across events/threads/machines. **Fix:** use dedicated IDs (UUID/sequence) and treat timestamps purely as temporal attributes.

### Mistake 15 — Using Wall Clocks to Measure Latency

System clocks can be adjusted or resynchronized. **Fix:** when measuring **elapsed time within a process**, use a monotonic source like `System.nanoTime()` for deltas; it is **not an epoch timestamp**.

### Mistake 16 — Mixing "Occurred At" Fields with "Local Appointment Time" Fields

`Instant` fits past events; regional schedules may require `LocalDateTime + ZoneId`. **Fix:** model by semantics instead of converting every field to `Instant` and losing calendar meaning.

### Mistake 17 — Inconsistent Rounding/Truncation Between Service and DB

One side truncates `.123456789` to `.123456`, while the other rounds to `.123457`. **Fix:** define boundary policies and test both directions and boundary cases.

### Mistake 18 — Relying on Arbitrary Formatted String Order to Compare Times

Strings with different offsets may sort in text order that does not match actual Instant order. **Fix:** parse and compare `Instant`; if lexicographical ordering is needed, normalize to a single UTC format and precision first, and verify the format contract.

## 14. API/Database Design Checklist for Timestamps

Before release, answer in order:

1. Is the timestamp an **actual Instant** or a local calendar date/time?
2. Do you need the **submitted offset**, regional `ZoneId`, both, or just the Instant?
3. What is the time unit on the wire?
4. What are the maximum/minimum fractional digits, and is omitting the fraction allowed?
5. Which system is the authoritative time source? Are clocks synchronized?
6. When formatting as text, is ISO-8601/RFC 3339 with explicit offset used?
7. When sending numbers, can clients retain integer precision within the range?
8. Does the database column support the required precision?
9. Does the driver support the intended `java.time` type / SQL mapping?
10. Does any ORM/JDBC/serializer step alter precision or timezone automatically?
11. If precision is insufficient, do we **round or truncate**, and at which boundary?
12. Are negative pre-epoch data and second boundaries tested?
13. Does round-trip **Instant** match, and does the **original offset** need to match?
14. Do integration tests run against real DB/driver/serializer versions?
15. Is backward compatibility guaranteed when changing timestamp units/formats?
16. Is it clearly documented that default timezones must not be inferred if a payload lacks an offset?
17. Are rules needed for near-simultaneous events, ordering, deduplication, or unique IDs?
18. Does source data auditing require keeping raw strings/source offsets alongside canonical timestamps?

### 14.1. Concise, Implementable API Contract Example

**Proposal for an absolute-timeline event requiring microsecond precision:**

~~~text
Field: occurredAt
Meaning: absolute instant of the event
Wire: RFC 3339/ISO-8601 string with UTC "Z"
Max fractional precision: 6 decimal digits
Normalization: truncate to microsecond at ingestion boundary
Validation: reject timestamp without zone/offset
Storage: database column/driver proven to preserve 6 digits
Round-trip assertion: decoded == original.truncatedTo(MICROS)
Original offset: not retained unless supplied separately
~~~

This is an **illustrative contract**, not a mandate for all systems. If nanoseconds are required, adjust wire/storage/verification accordingly and prove every hop in the pipeline retains 9 digits.

### 14.2. Handling Data Beyond Promised Bounds

If an API promises at most 6 digits yet receives a 9-digit string, there are three valid product policies:

- **Reject** and explain that the precision is unsupported.
- **Normalize** per a published rule, then return the normalized value.
- **Preserve exactly** if actually upgrading the entire pipeline and versioning the contract.

Never silently lose data while the API claims "timestamps are preserved exactly".

## 15. Self-Check Exercises and Answers

**Question 1.** How many fractional second digits does `Instant.parse("2025-01-02T03:04:05.123456789Z")` store?  
**Answer:** Nine digits, corresponding to nanoseconds within the second; does not prove the physical clock measured to 1 ns.

**Question 2.** What does `.123456789` become when truncated to microseconds?  
**Answer:** `.123456`; `789 ns` are lost.

**Question 3.** What about the same value truncated to milliseconds?  
**Answer:** `.123`; `456789 ns` are lost.

**Question 4.** Why can `Instant.ofEpochMilli(instant.toEpochMilli())` differ from `instant`?  
**Answer:** Because epoch millis only preserve down to 1/1000 of a second, dropping sub-millisecond nanoseconds.

**Question 5.** To be lossless down to nanoseconds, which pair of numbers can be used?  
**Answer:** `getEpochSecond()` together with `getNano()` under an explicit schema and range; reconstruct with `Instant.ofEpochSecond(...)`.

**Question 6.** If two `OffsetDateTime` values share the same Instant but have different offsets, is `equals` always true?  
**Answer:** No. Use `isEqual` or compare `toInstant()` if only the actual point in time matters.

**Question 7.** Is an offset-less timestamp `2025-01-02T10:04:05` sufficient to act as a UTC timestamp?  
**Answer:** No. You must know the zone/offset or have a formally defined ingestion rule.

**Question 8.** Does `TIMESTAMP WITH TIME ZONE` guarantee preserving `+07:00` after a round-trip?  
**Answer:** No. Some DBMSs/drivers normalize to UTC; verify and store separate metadata if needed.

**Question 9.** Can `long epochNanos` represent every `Instant`?  
**Answer:** No, the `long` range measured in nanoseconds is smaller than the range supported by `Instant`.

**Question 10.** Is a current-era nanosecond epoch timestamp passed as a JavaScript Number guaranteed accurate?  
**Answer:** No. Values typically exceed `2^53-1`; use strings, pairs of numbers, or deliberate integer structures.

**Question 11.** What are `getEpochSecond()` and `getNano()` for a timestamp `-1 ns` from the epoch?  
**Answer:** `-1` and `999999999`, not `0` and `-1`.

**Question 12.** Why test against a real database even when Java ISO parser unit tests already pass?  
**Answer:** Because SQL columns, drivers, or ORMs can reduce precision, round/truncate, or normalize timezones.

**Question 13.** Does the `SSS` formatter pattern preserve `123456789` nanos?  
**Answer:** No. That pattern outputs only three fractional second digits; to keep full nanos, choose an appropriate format/schema.

**Question 14.** For an audit event needing the exact instant, is it better to store Java `LocalDateTime` or `Instant`?  
**Answer:** `Instant` makes more sense because it pinpoints an actual moment, independent of timezones guessed at read time.

**Question 15.** For a weekly recurring schedule "09:00 Monday in Paris", is a single `Instant` or fixed `+01:00` sufficient?  
**Answer:** Not necessarily; you need local date-time and regional `ZoneId` to apply seasonal/clock-change rules each week.

**Question 16.** Can `System.nanoTime()` be used to generate timestamps sent over an API?  
**Answer:** No. It is a monotonic/relative time source for measuring differences within a process, not a UTC point relative to the epoch.

## 16. Summary

- **`Instant` stores epoch seconds + nanosecond-of-second**, representing points down to nanosecond resolution; do not confuse this with real clock accuracy.
- **`OffsetDateTime` stores date/time and offset**, which can resolve to the same Instant as another `OffsetDateTime`. Preserving the Instant **does not imply preserving the original offset**.
- **`toEpochMilli` drops sub-millisecond precision.** A `long epoch nanoseconds` cannot span the entire `Instant` domain; numeric JSON in JavaScript also requires safe-integer awareness.
- **ISO-8601 timestamps with offsets** are unambiguous wire choices; fractional digit counts should be contracted rather than guessed from formatting.
- **SQL/JDBC does not have uniform precision or timezone behavior across all databases.** Verify the driver, column type, and round-trips at actual boundaries.
- **Truncate and round differ**; for microseconds/milliseconds, document and test the policy, especially before the epoch and near second boundaries.
- **`OffsetDateTime.isEqual` compares same Instant**, whereas `equals` compares both local time and offset.
- **Separate actual points in time from local calendars.** Long-term schedules require `LocalDateTime` and `ZoneId`/rules when using regional timezones.
- **Round-trip tests** must specify exactly which instant, precision, and offset invariants are preserved, rather than only checking that parsing succeeds.
- Core knowledge in this lesson relies on current `java.time`/JDBC, not legacy date-time APIs.

### Official Documentation and Implementation Guides

- [Oracle Java SE 8 — Instant](https://docs.oracle.com/javase/8/docs/api/java/time/Instant.html)
- [Oracle Java SE 26 — Instant: epoch-second, nanos, toEpochMilli](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [Oracle Java SE 8 — OffsetDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/OffsetDateTime.html)
- [Oracle Java SE 26 — OffsetDateTime: equals, isEqual, offset conversions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html)
- [Oracle Java SE 8 — DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html)
- [Oracle Java SE 26 — Clock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html)
- [pgJDBC — Java 8 date and time support and mapping](https://jdbc.postgresql.org/documentation/query/#using-java-8-date-and-time-classes)
