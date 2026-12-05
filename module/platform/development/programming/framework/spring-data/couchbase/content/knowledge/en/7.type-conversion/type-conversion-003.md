# Date/Time, Time Zones, and Storage Format Choices

## 1. The Date/Time Problem in Spring Data Couchbase

In **SPRING_DATA_COUCHBASE**, applications use Java entities, repositories, and `CouchbaseTemplate` to work with JSON documents. When storing order creation timestamps, delivery dates, appointment schedules, or validity windows, the question is not just "which Java type should I use?". You also need to define the **temporal semantics**, **time zone**, **precision**, **JSON format**, and **SQL++ query strategy**.

JSON has no native date/time type. A point in time can be represented as:

```json
{
  "createdAtIso": "2025-01-01T00:00:00.000Z",
  "createdAtEpochMs": 1735689600000,
  "deliveryDate": "2025-01-03",
  "deliveryTime": "09:30:00",
  "deliveryZone": "Asia/Ho_Chi_Minh"
}
```

The first two fields can describe the **same absolute instant**, whereas the delivery date and delivery time fields represent a **local calendar**; converting them into an absolute instant requires knowing the time zone and how daylight saving time (DST) transitions are resolved.

The objectives of this lesson are:

1. Distinguish `java.time` types according to business semantics.
2. Understand the difference between **instant**, **offset**, **time zone**, **local date/time**, and **duration**.
3. Choose a stable storage contract: ISO-8601 string, epoch milliseconds, or calendar values paired with `ZoneId`.
4. Know how Spring Data Couchbase's mapping layer participates in conversion and when custom converters are needed.
5. Write SQL++ queries using the right time units, suitable for indexes, and test across DST, time zones, and legacy data.

Examples focus on document mapping and type conversion; TTL/CAS, transactions, and reactive APIs are only referenced to avoid confusing concepts.

## 2. Distinguishing Absolute Instants from Local Calendars

A sales system in Vietnam might record:

- A customer paid at **09:30 on 15/05/2026 in Ho Chi Minh City**.
- The branch must deliver on **16/05/2026**, regardless of clock time during that day.
- An appointment takes place at **09:30 every Monday morning** in the branch's time zone.
- An order must be processed within **30 minutes of receipt**.

These four requirements carry four distinct semantics:

| Semantics | Typical Java Type | What Must Be Stored |
| --- | --- | --- |
| An event at an instant on the timeline | `Instant` | Epoch milliseconds or UTC ISO-8601, per the chosen contract. |
| An instant accompanied by a specific offset | `OffsetDateTime` | ISO-8601 with offset, or normalized to `Instant` with offset stored separately if needed. |
| An instant bound to geographic time zone rules | `ZonedDateTime` | Instant and `ZoneId` if both the instant and zone identity must be kept. |
| A calendar date, without time of day | `LocalDate` | `YYYY-MM-DD` string. |
| A time of day, without a date | `LocalTime` | `HH:mm:ss` string at the agreed precision. |
| Date and time on a local clock, without a time zone | `LocalDateTime` | Local datetime string **paired with a zone convention elsewhere** if an instant must be derived later. |
| A time span measured in elapsed real time | `Duration` | Consistent unit, such as seconds or ISO-8601 duration `PT30M`. |
| A calendar-based span such as one month | `Period` | ISO-8601 period `P1M` and accompanying calendar rules. |

**Rule of thumb:** Do not use `LocalDateTime` alone to represent a globally unambiguous payment timestamp. It carries neither an offset nor a time zone, so `2026-05-15T09:30:00` can point to multiple different instants.

### 2.1. `Instant`, `ZoneOffset`, and `ZoneId` Are Not Synonymous

- `Instant`: a point on the UTC timeline; has no display time zone.
- `ZoneOffset`: a fixed offset from UTC, such as `+07:00` or `-04:00`.
- `ZoneId`: a region identifier such as `Asia/Ho_Chi_Minh` or `America/New_York`; holds historical rules and offset transitions by date.
- `OffsetDateTime`: a local datetime paired with an offset; sufficient to identify an instant, though an offset alone does not capture full regional rules.
- `ZonedDateTime`: a local datetime, a zone ID, and the offset in effect at that moment.

Java example:

```java
import java.time.*;

OffsetDateTime local =
    OffsetDateTime.parse("2026-05-15T09:30:00+07:00");

Instant instant = local.toInstant();
// instant = 2026-05-15T02:30:00Z

ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime shownInHcm = instant.atZone(hcm);
// 2026-05-15T09:30+07:00[Asia/Ho_Chi_Minh]
```

Calling `instant.atZone(hcm)` only changes the **local presentation**; it does not shift the instant. Conversely, attaching a zone to an unzoned `LocalDateTime` **interprets a local clock time**, which can yield different instants.

### 2.2. UTC Is a Recording Convention, Not Every Schedule's Business Time Zone

Recording event timestamps in UTC helps multi-region systems exchange data consistently. However, "deliver before 17:00 on May 16 in branch time" must still be evaluated against the branch's calendar and `ZoneId`. Storing only UTC and discarding zone information can make schedule edits or business-date calculations difficult.

## 3. JSON Has No `Date`: Three Primary Storage Options

Couchbase stores JSON and does not automatically turn every date-like string into a special timestamp type. Spring Data uses converters to map Java types into supported JSON values.

### 3.1. Unix Epoch Milliseconds: Integer with an Explicit Unit

Epoch milliseconds is the number of milliseconds since `1970-01-01T00:00:00Z`. Example:

```json
{ "occurredAtEpochMs": 1735689600000 }
```

Java:

```java
Instant event = Instant.parse("2025-01-01T00:00:00Z");
long epochMs = event.toEpochMilli();   // 1735689600000
Instant roundTrip = Instant.ofEpochMilli(epochMs);
```

Advantages:

- Chronological numeric ordering and straightforward range comparisons with `>=`, `<`.
- Easy to index numeric fields for range queries.
- Carries no display formatting or time zone dependency at storage time.
- Convenient to exchange across Java, SQL++, and services sharing the same unit.

Drawbacks:

- A bare number cannot self-describe whether it is **seconds**, **milliseconds**, or **microseconds**.
- Using milliseconds truncates sub-millisecond fractions.
- JavaScript clients using `Number` have integer precision limits, requiring care for far-future timestamps or nano/microsecond units.
- Cannot directly store a `ZoneId` or local calendar intent.

A common mistake is passing epoch seconds (currently 10 digits) into an API expecting epoch milliseconds (typically 13 digits). **Do not use digit count as official validation**: name fields and units clearly, and validate against business value bounds.

### 3.2. ISO-8601 String: Human-Readable and Easy to Integrate

Example:

```json
{ "occurredAtUtc": "2026-05-15T02:30:00.000Z" }
```

In Java:

```java
Instant event = Instant.parse("2026-05-15T02:30:00Z");
String text = event.toString();
Instant restored = Instant.parse(text);
```

Advantages:

- Readable for humans and external APIs; offset/UTC is immediately visible.
- Easy to uphold ISO-8601/RFC 3339 interchange contracts.
- Less likely to confuse seconds vs. milliseconds when format rules are strict.

Drawbacks:

- Time-based queries may need to convert strings into epoch milliseconds.
- **String sorting does not automatically guarantee chronological order** when mixing offsets, fractional-second lengths, or formatting variants.
- Parser formats, precision, and UTC conventions must be agreed across systems.

Consider two strings:

```text
2026-05-15T09:30:00+07:00
2026-05-15T02:30:00Z
```

They denote the **same instant**, yet they are unequal as strings. Likewise, mixing `...00Z` with `...00.100Z` can produce incorrect chronological order under lexicographical comparison because of differing string lengths.

If you plan to run **direct range queries on strings**, normalize all timestamps to UTC with fixed component widths and fixed precision—for example, always `yyyy-MM-dd'T'HH:mm:ss.SSS'Z'`. If you cannot guarantee that, switch to range queries over epoch milliseconds or use a parsing function with an appropriate indexing strategy.

### 3.3. Local Calendar + Zone ID: For Appointments and Business Windows

For example, when a store schedules an appointment for "09:30 on Dec 10 in Ho Chi Minh City":

```json
{
  "appointmentLocal": "2026-12-10T09:30:00",
  "appointmentZone": "Asia/Ho_Chi_Minh"
}
```

When the instant is needed:

```java
LocalDateTime local = LocalDateTime.parse("2026-12-10T09:30:00");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime zoned = local.atZone(zone);
Instant exactTime = zoned.toInstant();
```

For recurring schedules, storing `LocalTime`, day-of-week rules, and `ZoneId` is usually more semantically accurate than fixing a single epoch timestamp. Additionally store the computed instant for **each concrete occurrence** if you need efficient reconciliation and scheduling.

## 4. Choosing the Right Java Type

The `java.time` classes have important semantic boundaries:

| Domain Data | Preferred Type | Why |
| --- | --- | --- |
| `createdAt`, `paidAt`, `processedAt` | `Instant` | Absolute instant; easy to normalize to UTC. |
| Birth date, expected delivery date | `LocalDate` | Does not implicitly attach 00:00 UTC, avoiding off-by-one-day shifts. |
| Daily opening hours | `LocalTime` and `ZoneId` | Wall-clock time at a specific location. |
| User-selected meeting in a region | `LocalDateTime` + `ZoneId`; or `ZonedDateTime` | Requires regional rules and DST handling. |
| Timestamp string with offset from external API | `OffsetDateTime` | Preserves the received offset information. |
| Timeout duration or latency | `Duration` | Measures actual elapsed time, independent of calendars. |
| One-calendar-month extension | `Period` | Not equivalent to 30 days or 30 × 24 hours. |
| Legacy Java systems | `Date`, `Calendar` when compatibility is mandatory | Convert to `java.time` at the application boundary whenever possible. |

**Do not equate a calendar date with midnight UTC.** For example, `2026-05-15` for a delivery date carries no time or time zone. Turning it into `2026-05-15T00:00:00Z` can display May 14 to users in western time zones.

**Do not equate one day with 24 hours.** Across a DST transition, the interval from 00:00 today to 00:00 tomorrow in local time can be 23 or 25 hours long.

## 5. How Does Spring Data Couchbase Convert Dates and Times?

When an entity contains temporal properties, `MappingCouchbaseConverter` and Spring Data's converter suite translate Java values into JSON-compatible structures. On read, the converter uses the target Java type and mapping metadata to convert back.

```mermaid
flowchart LR
    A["Instant / LocalDate / Date"] --> B["MappingCouchbaseConverter"]
    B --> C["Built-in or CustomConversions"]
    C --> D["JSON number or string"]
    D --> E["Couchbase document"]
    E --> F["Read JSON & metadata"]
    F --> G["Read converter"]
    G --> H["Target java.time type"]
```

Key points to grasp:

1. `Instant`, `LocalDate`, or `Date` **cannot be stored verbatim as Java types in JSON**; they require a numeric/string representation and conversion rules.
2. Spring Data Couchbase provides built-in converters, including converters for `java.time`. **The exact representation for each type and version should be verified with a round-trip test**; do not assume every temporal type defaults to an ISO string or every one defaults to epoch milliseconds.
3. Spring Data Couchbase documentation includes examples where `Date` and `Calendar` are stored as numeric timestamps with representations that may **differ in units**. This is why you must avoid inferring units solely from seeing a number in JSON.
4. Common converters for temporal types **without a time zone** may depend on the system-default time zone in some conversion paths. Two applications with different default time zones may read/write differently if no explicit contract is enforced.
5. `@Field` determines the stored field name; it **does not select time zone, precision, or ISO-8601 format**.
6. `@Id`, CAS, and TTL are document metadata; they are not storage formats for a domain field like `createdAt`.

### 5.1. Verify Instead of Guessing Default Converters

Example simple entity:

```java
import java.time.Instant;
import java.time.LocalDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record AuditEvent(
    @Id String id,
    @Field Instant occurredAt,
    @Field LocalDate businessDate
) {}
```

A self-check step inside a running application:

```java
AuditEvent input = new AuditEvent(
    "event::42",
    Instant.parse("2026-05-15T02:30:00Z"),
    LocalDate.of(2026, 5, 15)
);

CouchbaseDocument doc = new CouchbaseDocument();
converter.write(input, doc);

System.out.println(doc.export()); // Inspect Number/String type and actual value.

AuditEvent output = converter.read(AuditEvent.class, doc);
// Compare input.occurredAt(), input.businessDate() with output.
```

This snippet is an **in-memory mapping check**; it writes nothing to the server. Results depend on the configured converters. If `businessDate` does not round-trip consistently across environments with different time zones, establish an explicit storage contract and test time zone rules.

### 5.2. Why Not Use Jackson Annotations Instead of Mapping Converters?

`@JsonFormat` or `ObjectMapper` settings affect JSON APIs via Jackson, but do not assume the same rules automatically govern entity persistence in Spring Data Couchbase. The Spring Data layer has its own mapping and custom conversions pipeline. To prevent two conflicting formats, test both the JSON API and the actual document in Couchbase.

## 6. An Explicit Storage Design for an Order System

Suppose a service wants to:

- Query order creation times by range using an index.
- Display times in the store's time zone.
- Store a delivery date in the store's calendar, with no time component.

A document can be stored with explicit fields:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record OrderTimingDocument(
    @Id String id,
    @Field("created_at_epoch_ms") long createdAtEpochMs,
    @Field("store_zone") String storeZone,
    @Field("delivery_date") String deliveryDate
) {}
```

Java data before building the persisted entity:

```java
import java.time.*;

Instant createdAt = Instant.parse("2026-05-15T02:30:00Z");
ZoneId storeZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate deliveryDate = LocalDate.of(2026, 5, 16);

OrderTimingDocument doc = new OrderTimingDocument(
    "order::42",
    createdAt.toEpochMilli(),
    storeZone.getId(),
    deliveryDate.toString()
);
```

The JSON model is:

```json
{
  "_class": "com.example.orders.OrderTimingDocument",
  "created_at_epoch_ms": 1778812200000,
  "store_zone": "Asia/Ho_Chi_Minh",
  "delivery_date": "2026-05-16"
}
```

The class name in `_class` assumes the entity belongs to package `com.example.orders` and the type mapper uses standard settings; this value is not mandatory if the application configures an alias. ID `order::42` is the document key and does not need to be repeated in the JSON body.

This is an **application-defined explicit storage contract**: the epoch field is a `long`, while the zone and calendar date are strings. The default mapping layer does not need to guess complex temporal formats because the application converts at the domain/persistence boundary. In exchange, the application must maintain parse/format rules when translating between the stored entity and the domain model.

Another approach is keeping `Instant` and `LocalDate` in the entity and registering custom converters. When choosing that approach, verify that the resulting JSON still matches the agreed contract.

## 7. Customizing Converters to Store `Instant` as an ISO-8601 String

If the contract requires `occurredAt` to be a UTC string, you can register converters in both directions:

```java
import java.time.Instant;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class InstantToString implements Converter<Instant, String> {
    @Override
    public String convert(Instant source) {
        return source.toString();
    }
}

@ReadingConverter
public class StringToInstant implements Converter<String, Instant> {
    @Override
    public Instant convert(String source) {
        return Instant.parse(source);
    }
}
```

In a configuration class extending `AbstractCouchbaseConfiguration`, you can add converters to the application's additional converter list (e.g., the API in modern versions):

```java
@Override
protected void additionalConverters(List<Object> converters) {
    converters.add(new InstantToString());
    converters.add(new StringToInstant());
}
```

Import `java.util.List` in the configuration class. Converters must **actually be registered** with `CouchbaseCustomConversions`/the active version's configuration; simply placing the classes in source code is not enough. Verify whether custom converters take precedence over default converters in your deployed Spring Data Couchbase version.

There is an important caveat: `Instant.toString()` produces ISO-8601 UTC, **but the fractional-second length can vary** depending on the data's precision. This contract works well for parsing/round-trips; if you want range queries using direct string comparison, choose a **fixed-precision** format or use an epoch number.

### 7.1. When Fixed Millisecond Precision Is Needed

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;

private static final DateTimeFormatter UTC_MILLIS =
    DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm:ss.SSS'Z'")
        .withZone(ZoneOffset.UTC);

Instant source = Instant.parse("2026-05-15T02:30:00.123456Z");
String stored = UTC_MILLIS.format(source.truncatedTo(ChronoUnit.MILLIS));
// "2026-05-15T02:30:00.123Z"
```

This convention **discards micro/nanoseconds** and must be documented in the data contract. Do not silently switch to millisecond formatting if the application requires nanosecond precision. On read, `Instant.parse(stored)` restores the instant at the stored millisecond precision.

If using `ZonedDateTime` or `OffsetDateTime`, clarify whether the original offset/zone must be preserved. Storing only `Instant` preserves the **point in time**, but loses the original local clock representation and source zone name if needed for auditing.

## 8. DST and Cases That Cannot Be Solved by Adding/Subtracting 7 Hours

Vietnam currently uses `Asia/Ho_Chi_Minh` with offset `+07:00`, but many other regions observe DST. For example, `America/New_York`:

- **01:30 on 01/11/2026** occurs **twice** when clocks fall back from DST to standard time. This local datetime can map to two different instants.
- **02:30 on 08/03/2026** does not exist in that zone when clocks spring forward.

Check in Java:

```java
import java.time.*;
import java.util.List;

ZoneId newYork = ZoneId.of("America/New_York");

LocalDateTime overlap = LocalDateTime.of(2026, 11, 1, 1, 30);
List<ZoneOffset> offsetsInOverlap =
    newYork.getRules().getValidOffsets(overlap);
// There can be 2 valid offsets.

LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);
List<ZoneOffset> offsetsInGap =
    newYork.getRules().getValidOffsets(gap);
// Empty list: local time does not exist.
```

Do not let implicit overlap/gap resolution determine monetary amounts, bookings, or SLAs. Applications can:

1. Require the user to choose a specific offset when local time is ambiguous.
2. Reject nonexistent time slots, or adjust them according to an explicit, published rule.
3. Store `ZoneId` and, for confirmed scheduled events, also store the exact instant.
4. Test DST rules against calendar data for the supported regions.

For recurring schedules, keeping `ZoneId` is also vital because governments may change time zone and DST rules in the future. Storing only `+07:00` or `-05:00` cannot describe scheduling policy across all dates.

## 9. SQL++ Queries When Storing Epoch Milliseconds

Suppose documents reside in bucket `shop`, scope `ops`, collection `events`, and `created_at_epoch_ms` is a JSON number in **milliseconds**:

```sql
SELECT META(e).id AS eventId,
       e.created_at_epoch_ms AS createdAtEpochMs,
       MILLIS_TO_UTC(e.created_at_epoch_ms) AS createdAtUtc
FROM `shop`.`ops`.`events` AS e
WHERE e.created_at_epoch_ms >= $fromMs
  AND e.created_at_epoch_ms < $toMs
ORDER BY e.created_at_epoch_ms;
```

Here `$fromMs` and `$toMs` are **query parameters**; the application passes the corresponding long milliseconds. The half-open interval `[from, to)` (inclusive start, exclusive end) avoids double-counting events on the boundary between consecutive ranges.

An index suitable for time-range queries might be:

```sql
CREATE INDEX ix_events_created_at
ON `shop`.`ops`.`events`(created_at_epoch_ms);
```

Actual indexes must be designed around predicates, additional filters, sorts, and workload. Java converters do not create indexes automatically; their job is to unify units and data types at the read/write layer.

Common SQL++ date functions:

| Function | Input | Purpose |
| --- | --- | --- |
| `STR_TO_MILLIS(s)` | Valid date/time string | Parses into epoch milliseconds. |
| `MILLIS_TO_UTC(ms)` | Epoch **milliseconds** | Formats the instant in UTC as a string. |
| `MILLIS_TO_TZ(ms, zone)` | Epoch milliseconds, zone name | Formats the time in the specified time zone. |
| `DATE_PART_STR(s, part)` | Date/time string | Extracts a date/time component using supported syntax. |
| `NOW_MILLIS()` | No parameters | Current query timestamp as epoch milliseconds. |

Note: Couchbase SQL++ date functions operate on epoch numbers in **milliseconds**; do not pass epoch seconds expecting the function to auto-detect the unit.

Quick check example for an instant and branch local time:

```sql
SELECT STR_TO_MILLIS("2025-01-01T00:00:00Z") AS epochMs,
       MILLIS_TO_UTC(1735689600000) AS utcText,
       MILLIS_TO_TZ(
           1735689600000,
           "Asia/Ho_Chi_Minh"
       ) AS hcmText;
```

When querying an unnormalized ISO string field:

```sql
SELECT META(e).id AS eventId
FROM `shop`.`ops`.`events` AS e
WHERE STR_TO_MILLIS(e.created_at_iso) >= $fromMs
  AND STR_TO_MILLIS(e.created_at_iso) < $toMs;
```

This query is semantically clear, but **wrapping a field in a function inside `WHERE` can reduce the ability to use a plain index** on the original string. Use an expression index or a normalized numeric field for frequent range queries; inspect `EXPLAIN` and real statistics before drawing conclusions.

## 10. Storing Calendar Dates and Querying by Business Date

With a `delivery_date` field consistently stored as `YYYY-MM-DD`:

```json
{ "delivery_date": "2026-05-16" }
```

If every date is normalized to `YYYY-MM-DD` (zero-padded, same calendar), string comparisons can be used for chronological sorting and filtering:

```sql
SELECT META(o).id AS orderId, o.delivery_date
FROM `shop`.`sales`.`orders` AS o
WHERE o.delivery_date >= "2026-05-01"
  AND o.delivery_date <  "2026-06-01";
```

This applies to **pure calendar dates**, without offsets or times. Do not mechanically apply string sorting to timestamps that contain varying offsets or precisions.

When generating a "daily revenue in Hanoi" report, convert the instant to the business time zone before extracting `LocalDate`:

```java
Instant paidAt = Instant.parse("2026-05-15T23:30:00Z");
ZoneId storeZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate businessDate = paidAt.atZone(storeZone).toLocalDate();
// 2026-05-16, different from UTC date 2026-05-15.
```

Grouping by UTC date instead can shift a transaction onto the wrong branch day. For large-scale aggregations, you can store `business_date` computed in the zone at write time alongside the zone ID, with a strategy to recompute if business rules change.

## 11. Difference Between Business Timestamps and Couchbase TTL

A `createdAt` timestamp is a business property inside JSON. **Document expiry/TTL** is metadata managed by Couchbase that governs when the document expires on the server.

Example:

```java
@Document(expiry = 3600)
public class TemporaryEvent {
    @Id String id;

    @Field Instant occurredAt;
}
```

In this example, `expiry = 3600` specifies the document lifetime setting in the unit defined by the annotation (seconds), while `occurredAt` records when the event happened. Do not treat them as the same information:

- Changing `occurredAt` does not automatically alter the document's expiry.
- Querying `occurredAt` does not tell you exactly how much time remains before the document is deleted.
- CAS is concurrency-control metadata, not an `updatedAt` timestamp.
- Preserving/resetting TTL on updates also depends on the API, configuration, and Couchbase version.

Transactions, reactive APIs, and SQL++ consistency settings likewise do not change the seconds/milliseconds semantics of JSON date fields. Keep the data type contract consistent across all access paths.

## 12. Precision Loss, Missing/Null Data, and Schema Versioning

### 12.1. Micro/Nanoseconds Do Not Automatically Survive Epoch Milliseconds

`Instant` supports precision down to nanoseconds, whereas `toEpochMilli()` only retains milliseconds. Example:

```java
Instant precise = Instant.parse("2026-05-15T02:30:00.123456789Z");
long millis = precise.toEpochMilli();

Instant decoded = Instant.ofEpochMilli(millis);
// decoded = 2026-05-15T02:30:00.123Z
```

If you must distinguish multiple events within the same millisecond, consider a format with sufficient fractional precision or combine the timestamp with a sequence/document key. Do not store a "nano timestamp" as a `long` without checking value ranges and compatibility with SQL++/JavaScript.

### 12.2. Missing, Null, and Malformed Legacy Data

A document with `{"created_at": null}` differs from a document missing the `created_at` field. Spring Data Couchbase typically omits `null` Java properties on default entity writes, but documents written by the SDK or external imports may contain JSON `null`. When read into a reference type `Instant`, both cases can yield `null` depending on constructor and converter.

If a new required field is added to an immutable entity, legacy documents missing that field may cause entity instantiation to fail. Define a migration/backfill or default policy; avoid treating `1970-01-01T00:00:00Z` as "no timestamp" if real events could occur near the epoch.

### 12.3. Format Changes Require Controlled Migration

Suppose the legacy system stored:

```json
{ "createdAt": 1735689600 }
```

which is epoch **seconds**; the new system uses:

```json
{ "created_at_epoch_ms": 1735689600000 }
```

This changes both the **field name** and the **unit**. Switching the Java type from `long` to `Instant` will not automatically convert legacy data properly; a migration or backward-compatible reader is needed.

Safe workflow:

1. Inventory actual JSON fields: number/string type, unit, time zone, precision, missing values.
2. Pick a clearly named target contract, such as `created_at_epoch_ms`.
3. Build a compatible read path with validation and monitor errors against existing data.
4. Backfill in idempotent batches, measuring anomalies and out-of-range timestamps.
5. Once all clients have switched over, remove the legacy path and update indexes/queries.

Avoid guessing units purely from numeric magnitude without confirming the data source; negative timestamps or far-future dates can break heuristics.

## 13. Round-Trip Testing and Time Zone Bugs

At a minimum, test the following scenarios:

| Scenario | What to Verify |
| --- | --- |
| Standard UTC `Instant` | `write → read` preserves the exact instant and promised precision. |
| Same instant with different offsets | Parsing `2026-05-15T09:30+07:00` and `2026-05-15T02:30Z` produces the same instant. |
| Running under different JVM time zones | Whether mapping results for `LocalDate`/`LocalDateTime` change. |
| DST overlap/gap | Policy when a local time has two or zero valid offsets. |
| Hours near UTC midnight | Business date in `Asia/Ho_Chi_Minh` is calculated accurately. |
| Fractional seconds | Whether milliseconds truncate micro/nanoseconds as stated in the contract. |
| Null/missing | Whether legacy entities can be read or report handleable errors. |
| Seconds ↔ milliseconds | No 1000x discrepancy occurs. |
| Range queries | Whether boundary data at `from` and `to` matches the `[from,to)` convention. |
| SDK and repository paths | Whether both write paths produce the same JSON type and unit. |

### 13.1. Deterministic Testing with `Clock`

`Clock.fixed` keeps tests independent of wall-clock execution time:

```java
import java.time.*;

Clock clock = Clock.fixed(
    Instant.parse("2026-05-15T23:30:00Z"),
    ZoneOffset.UTC
);

Instant now = clock.instant();
LocalDate hcmDate =
    now.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();

assert hcmDate.equals(LocalDate.of(2026, 5, 16));
```

In a Spring application, you can inject a `Clock` bean so business logic does not scatter calls to `Instant.now()`. Time zone/DST tests should specify explicit regions and dates rather than relying on the CI runner's time zone.

### 13.2. Failure Symptoms and Root-Cause Investigation

| Symptom | Suspects | Resolution |
| --- | --- | --- |
| Date/time shifted by 7 hours | Treating local datetime as UTC or applying the wrong zone | Document timezone source; compare `Instant` before and after mapping. |
| Timestamp lands in 1970 or far future | Mixing up seconds and milliseconds | Print raw epoch number and unit; verify with `Instant.ofEpochSecond` / `ofEpochMilli`. |
| Query misses events | Mixing ISO offsets/precision or wrong range bounds | Normalize UTC/format; use half-open `[from,to)` intervals. |
| `LocalDateTime` reads differently on CI | Converter relies on default JVM zone | Use explicit converters or switch data to a timezone-aware type. |
| Appointment lands on wrong hour after DST | Storing only offset or implicitly resolving ambiguous local time | Store `ZoneId`; handle gaps/overlaps explicitly. |
| Temporal field fails to parse | Legacy string uses unexpected format or wrong JSON number type | Inspect actual JSON, converter version, and migration state. |
| Micro/nanoseconds lost | Using milliseconds or fixed-precision formatter | Confirm precision needs; adjust storage contract if necessary. |
| Poor index usage when filtering | Using `STR_TO_MILLIS(field)` on a plain-indexed string field | Use an indexed epoch field or an appropriate expression index. |

When debugging, check in order: **Java source → value in `CouchbaseDocument` → JSON on server → SQL++ query → Java after read**. This isolates discrepancies among mapping, serialization, querying, and time zone logic.

## 14. Comprehensive Practice Exercises

**Exercise 1 — Formats and Equivalent Instants.** Given `2026-05-15T09:30:00+07:00`, convert it to `Instant`, UTC ISO, and epoch milliseconds. Prove that the local time and UTC time represent the same instant. Compare the parsed results of two strings with different offsets.

**Exercise 2 — Comparing Two Storage Contracts.** Create one entity using `long createdAtEpochMs` and another using `Instant createdAt` with custom ISO converters. Write/read via repository or `CouchbaseTemplate` in a test collection, and inspect the actual JSON and preserved precision.

**Exercise 3 — Business Date.** Given timestamp `2026-05-15T23:30:00Z`, compute `LocalDate` in UTC and in `Asia/Ho_Chi_Minh`. Design a `business_date` field to report accurately for the store's region.

**Exercise 4 — SQL++ and Indexes.** Create a dataset with `created_at_epoch_ms` and an index on that field. Compare a numeric range query against filtering with `STR_TO_MILLIS(created_at_iso)`, inspect `EXPLAIN`, and determine the better choice for range-heavy workloads.

**Exercise 5 — DST.** Use `ZoneRules.getValidOffsets` to check `2026-11-01T01:30` and `2026-03-08T02:30` in `America/New_York`. Write application rules for each case and store the data required to reconstruct an accurate appointment.

### Self-Check Questions

1. Why is `Instant` suitable for `createdAt` while `LocalDate` is suitable for a birth date?
2. What information does `LocalDateTime` lack to identify a unique instant?
3. What is the difference between `ZoneOffset` and `ZoneId`?
4. Why should epoch milliseconds explicitly state its unit in the field name or contract?
5. Can two ISO timestamps with different offsets represent the same instant?
6. When can lexicographical comparison of ISO strings produce wrong ordering?
7. What data can `Instant.toEpochMilli()` lose?
8. Why must custom date/time converters be tested in both write and read directions?
9. Why does document TTL not replace a `createdAt` field?
10. Why must daily revenue reports know the business location's time zone?
11. Why can a local time in a DST-observing zone fail to exist or occur twice?
12. What differs in SQL++ queries between a numeric timestamp field and a string timestamp field that must be parsed?

## References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping, `Date`/`Calendar` examples, JSON data, and custom converters.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): registering converters, distinguishing `@ReadingConverter`/`@WritingConverter`, and notes on system-default time zones for zoneless temporal types.
- [Spring Data Couchbase — CouchbaseJsr310Converters API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/convert/CouchbaseJsr310Converters.html): list of converters supporting `java.time` types.
- [Couchbase Java SDK — JSON Modelling / Dates](https://docs.couchbase.com/java-sdk/current/howtos/json.html): choosing ISO-8601 strings or numeric Unix epochs for dates/times.
- [Couchbase Server — SQL++ Date Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datefun.html): `STR_TO_MILLIS`, `MILLIS_TO_UTC`, `MILLIS_TO_TZ`, and timestamp conventions in SQL++ functions.
- [Java SE — `java.time`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/package-summary.html): `Instant`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, `Duration`, and `Period`.

> Temporal type choices must start from **business semantics**, and only then determine the JSON format and mapping strategy. In multi-service/multi-client Couchbase systems, treat time zones, precision, and timestamp units as part of the data contract that must be tested and monitored.
