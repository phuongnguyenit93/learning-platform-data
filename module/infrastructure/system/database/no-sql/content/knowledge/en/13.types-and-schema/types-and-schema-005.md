# Dates, Times, Timezones, Precision, and Client/Server-Generated Timestamps

In a NoSQL database, dates and times appear across nearly every kind of record: when a user placed an order, an event sent by a device, the last update timestamp, session expiration, appointments, pagination cursors, and daily partition keys. Seemingly simple fields like `createdAt`, `updatedAt`, or `eventTime` can cause subtle bugs if you do not clearly distinguish **an instant on the timeline**, **local date/time**, **timezone**, **storage precision**, and **timestamp origin**.

For example, an application receives `2026-11-14 09:30` from a user. Without knowing the location or timezone, the system cannot tell whether that is 09:30 in Vietnam, Japan, or the US. If stored as integer seconds, the application loses milliseconds. If a device's local clock is used to decide which record is newer, two misconfigured devices can invert event ordering. If database timestamps are used as sort keys without a tie-breaking ID, two events in the same millisecond can collide on the same key.

This lesson explains how to represent and query temporal data with accurate semantics in NoSQL, illustrated with **MongoDB**, **Cassandra/CQL**, **DynamoDB**, **Redis**, and **Java** examples. Engines differ in types and behavior; what must remain consistent is **the application's temporal data contract**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `Instant`, local date, local time, local date-time, UTC offset, and regional time zone.
2. Normalize client-submitted timestamps into a consistent format for storage, comparison, and querying.
3. Choose **seconds, milliseconds, microseconds, or nanoseconds** matching the precision and data types the database engine actually supports.
4. Design `occurredAt`, `receivedAt`, `createdAt`, `updatedAt`, `effectiveAt`, and `expiresAt` with **clear origins and semantics**.
5. Query time ranges accurately across day boundaries, timezones, and partitions.
6. Handle late-arriving data, client clock skew, *daylight saving time (DST)* transitions, and concurrent updates.
7. Write APIs and tests without implicit dependence on the host machine's default timezone.

## 2. Running Example: Recording an Order Event

Suppose a commerce platform receives an `ORDER_PAID` event from a client device or service:

~~~json
{
  "tenantId": "merchant-a",
  "eventId": "evt-9001",
  "orderId": "O900",
  "eventType": "ORDER_PAID",
  "occurredAt": "2026-11-14T09:30:00.123+07:00",
  "sourceZone": "Asia/Ho_Chi_Minh"
}
~~~

Related timestamps:

| Field | Illustrative value | Question it answers |
| --- | --- | --- |
| `occurredAt` | `2026-11-14T09:30:00.123+07:00` | When did the event actually happen, according to the source? |
| `receivedAt` | `2026-11-14T02:30:02.491Z` | When did the API receive the event? |
| `persistedAt` | e.g., `2026-11-14T02:30:02.505Z` | What timestamp did the persistence layer record? |
| `effectiveAt` | May differ from `occurredAt` | When does business logic treat the state as taking effect? |
| `expiresAt` | Policy-dependent | When does the data or login session expire? |

`occurredAt` and `receivedAt` may differ due to network latency, queues, batching, or source clock skew. Do not treat the difference between two timestamps as exact network latency unless both systems' clocks are synchronized and monitored.

The first goal is to recognize:

~~~text
2026-11-14T09:30:00.123+07:00
               is the same instant as
2026-11-14T02:30:00.123Z
~~~

The displayed local hours differ, yet these represent **the exact same point in time**.

## 3. Distinguishing Date and Time Concepts

### 3.1. `Instant` — An Absolute Point in Time

An **Instant** is a point on the timeline, independent of how users name the hour locally. A common representation measures elapsed time from the Unix epoch `1970-01-01T00:00:00Z`.

Example:

~~~text
2026-11-14T02:30:00Z
~~~

When comparing which event happened before another or querying system-wide by time, a **normalized instant** is usually the right data type.

### 3.2. `LocalDate` — A Calendar Date

`2026-11-14` is a **date**, not an instant. That calendar date begins and ends at different UTC instants depending on the user's timezone.

For example, `2026-11-14` in `Asia/Ho_Chi_Minh` corresponds to the UTC range:

~~~text
From: 2026-11-13T17:00:00Z (inclusive)
To:   2026-11-14T17:00:00Z (exclusive)
~~~

In regions observing DST, a local day can be **23 or 25 hours** long rather than always 24 hours. Therefore, if the business asks for “today's orders for a store,” you must know **the store's timezone** and convert day boundaries to instants instead of defaulting to `00:00Z` through `24:00Z`.

### 3.3. `LocalTime` and `LocalDateTime`

`09:30:00` is a **time of day**, without a date or timezone. `2026-11-14T09:30:00` is a **local date and time**, which has a date yet **cannot identify an instant** without knowing where it takes place.

These types are meaningful for cases such as:

- “The store opens at 09:00 local time.”
- “Staff meetings occur every Monday at 08:30.”
- “Appointment time entered by a user before selecting a region.”

Do not treat a `LocalDateTime` without a timezone as an absolute timestamp for comparisons across regions.

### 3.4. UTC Offset vs. Time Zone

An **offset** is the difference from UTC at a given moment, such as `+07:00` or `-05:00`.

A **regional time zone** is a set of rules governing local time and how offsets change over time, for example:

~~~text
Asia/Ho_Chi_Minh
America/New_York
Europe/Paris
~~~

At one time of year, `America/New_York` uses offset `-05:00`; at another time, it uses `-04:00`. Thus, **an offset cannot fully replace a zone ID** when calculating future appointments or local recurrence rules.

| Value form | Determines an instant immediately? | When to use |
| --- | --- | --- |
| `2026-11-14` | No | Calendar date |
| `09:30` | No | Daily operating hours |
| `2026-11-14T09:30:00` | No | Date-time not yet bound to a zone |
| `2026-11-14T09:30:00+07:00` | **Yes** | Point in time with offset |
| `2026-11-14T02:30:00Z` | **Yes** | UTC instant |
| `2026-11-14T09:30` + `Asia/Ho_Chi_Minh` | Determinable via zone rules | Local appointment; must handle DST if applicable |

### 3.5. `Duration` and `Period` Are Not the Same

`Duration.ofHours(24)` means **86,400 physical seconds**. `Period.ofDays(1)` typically means **advancing to the same wall-clock time on the next calendar day** within a timezone.

In regions with DST, “24 hours from now” can differ from “tomorrow at the same time.” Two requirements:

~~~text
Session expires after exactly 24 hours
Delivery scheduled tomorrow at 09:00 local time
~~~

require different calculations. Picking the wrong temporal abstraction can shift deliveries, reminders, or TTLs by an hour across DST transitions.

## 4. Storage Rule: One Instant, Many Presentations

For fields representing **a point in time when something happened**, a generally safe rule is:

1. Accept input with an **explicit offset or zone**.
2. Parse and convert to a **UTC instant**.
3. Store using a native timestamp type, epoch with explicit unit, or canonical UTC string.
4. On display, convert the instant to the zone chosen by the user or business policy.
5. If auditing how the user originally entered the time is required, also store the **zone ID, original offset, or original string**, rather than replacing the instant.

~~~mermaid
flowchart LR
    A["Client: 09:30:00.123 +07:00"] --> B["Parse with offset"]
    B --> C["Instant: 02:30:00.123Z"]
    C --> D["NoSQL: normalized instant"]
    D --> E["User in Vietnam: 09:30"]
    D --> F["User in UTC: 02:30"]
    D --> G["User elsewhere: convert per zone"]
~~~

### 4.1. Never Store Contextless Timestamps

Avoid ambiguous JSON such as:

~~~json
{
  "createdAt": "2026-11-14 09:30:00"
}
~~~

The string above has no offset and specifies no location. If server A defaults to UTC while server B defaults to `Asia/Ho_Chi_Minh`, identical data can diverge by **7 hours**.

Use unambiguous forms:

~~~json
{
  "createdAt": "2026-11-14T02:30:00.000Z"
}
~~~

Or, for a future local appointment in a region:

~~~json
{
  "appointmentLocalTime": "2026-11-14T09:30:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

These two schemas express **two different requirements**. Never force a recurring local-time appointment into a single fixed instant if the application must compute future occurrences under zone rules.

## 5. DST: Non-Existent Times and Ambiguous Times

A timezone observing Daylight Saving Time has local wall-clock times that do not map one-to-one to a single instant.

### 5.1. Non-Existent Gap

In `America/New_York`, on the spring-forward DST transition day in 2026, clocks jump from just before **02:00 to 03:00**. Therefore:

~~~text
2026-03-08T02:30:00
Zone: America/New_York
~~~

is a **non-existent local time** under the zone's rules. If a scheduling system receives 02:30, it needs an explicit policy:

- Reject it and ask the user to choose a valid time.
- Or shift it to a valid time according to a published business rule.

Never silently convert it to UTC using a guessed offset and treat the result as the exact time the user requested.

### 5.2. Ambiguous Overlap

In `America/New_York`, on `2026-11-01` when DST ends, `01:30` occurs **twice**:

~~~text
2026-11-01T01:30:00-04:00 = 2026-11-01T05:30:00Z
2026-11-01T01:30:00-05:00 = 2026-11-01T06:30:00Z
~~~

The two instants are **one hour apart** despite both displaying “01:30.” When scheduling an appointment, determine whether the first or second occurrence is intended, or require an explicit offset to disambiguate.

### 5.3. Rules for Scheduling Applications

For schedules defined in local time (e.g., “09:00 Mondays in Paris”), store:

~~~json
{
  "localTime": "09:00",
  "timeZone": "Europe/Paris",
  "recurrence": "MONDAY",
  "dstPolicy": "REJECT_OR_RESOLVE_EXPLICITLY"
}
~~~

`dstPolicy` here is an illustrative policy name, not a standard database keyword. Each time an occurrence is materialized, the application uses **IANA time zone rules** to compute the instant. If legal/business rules require locking in the exact confirmed offset, you may also need to persist the scheduled instant and original metadata.

**Note:** timezone rule databases are updated when countries change regulations. Far-future appointments should have a clear policy on recomputing instants when the time-zone database updates.

## 6. Timestamp Precision and Units

A timestamp can be represented at multiple granularities:

| Unit | Symbol | Units per second | Approximate epoch around 2026 |
| --- | --- | ---: | --- |
| Seconds | s | 1 | Around `1.8 × 10^9` |
| Milliseconds | ms | 1,000 | Around `1.8 × 10^12` |
| Microseconds | µs | 1,000,000 | Around `1.8 × 10^15` |
| Nanoseconds | ns | 1,000,000,000 | Around `1.8 × 10^18` |

Just changing the number of trailing zeros completely changes the meaning:

~~~text
epochSeconds = 1794623400
epochMillis  = 1794623400000
~~~

These are illustrative values at those magnitudes; **never infer units from digit count in production code**. An API should include explicit units in field names such as `expiresAtEpochSeconds` or `occurredAtEpochMillis`, or use ISO 8601.

### 6.1. How Seconds, Milli, Micro, and Nano Differ

An event occurs at:

~~~text
2026-11-14T02:30:00.123456789Z
~~~

If stored only to millisecond precision, it becomes:

~~~text
2026-11-14T02:30:00.123Z
~~~

The `456789` nanoseconds beyond the three millisecond digits are lost. When converting, know whether your library **truncates, rounds, or throws an error**; never assume sub-millisecond precision is preserved.

### 6.2. Clock Resolution Differs from Data Type Precision

A data type supporting nanoseconds **does not mean the computer clock ticks accurately at nanosecond resolution**. Separate these concepts:

- **Representation precision:** how many fractional digits can be stored.
- **Clock resolution:** the smallest tick increment the clock produces.
- **Clock accuracy:** how closely the clock tracks true reference time.
- **Cross-machine consistency:** how far clocks across nodes can drift apart.

Storing `2026-11-14T02:30:00.123456789Z` does not prove the system genuinely knows the event happened to the exact nanosecond.

### 6.3. Integer Precision Issues in JavaScript

JavaScript `Number` represents double-precision floats; integers are exact only within:

\[
-(2^{53}-1) \ldots +(2^{53}-1)
\]

Epoch **milliseconds** around 2026 fit safely inside this range. Epoch **nanoseconds** around 2026 are much larger, so transmitting them as a JSON Number and parsing into JavaScript `Number` can round away low-order digits.

Unsafe example:

~~~javascript
const epochNanos = 1794623400123456789;
// Number cannot represent all integers of this magnitude accurately.
~~~

If nanoseconds are genuinely required, use a **decimal numeric string**, a bounded `seconds + nanos` pair, or large-integer types on both ends rather than sending them as raw JSON Numbers.

### 6.4. Never Use `int32` for Epoch Milliseconds

Modern epoch milliseconds do not fit in a 32-bit signed integer. Even signed 32-bit epoch seconds overflow in 2038.

In Java:

~~~java
long epochMillis = instant.toEpochMilli();
~~~

Never cast to `int`. In the database, use a 64-bit integer or an appropriate native timestamp type, and verify that drivers and serializers preserve the required precision.

### 6.5. Equal Timestamps Do Not Mean the Same Event

If a database stores timestamps to millisecond precision, two events can share the same `occurredAt`:

~~~text
evt-A: 2026-11-14T02:30:00.123Z
evt-B: 2026-11-14T02:30:00.123Z
~~~

Therefore, **a timestamp is not a reliable unique ID**. For time-ordered tables, a tie-breaker key is usually needed:

~~~text
(partitionKey, occurredAt, eventId)
~~~

This keeps two same-millisecond events as distinct rows, while `eventId` serves as a deterministic tie-breaker for sorting and pagination.

## 7. Temporal Data Types Across Different NoSQL Engines

Do not assume a `timestamp` field shares identical types, precision, and operations across products.

| Engine | Common temporal representations | Key notes |
| --- | --- | --- |
| **MongoDB** | BSON `Date`, milliseconds since Unix epoch | Represents an instant at ms resolution; does not store an IANA zone inside Date |
| **Apache Cassandra (CQL)** | `timestamp`, `date`, `time`, `duration`, `timeuuid` | `timestamp` is ms-level; `date` is calendar date; `time` is time of day; `timeuuid` does not replace all timestamps |
| **DynamoDB** | `String`, `Number`, `Binary` per application convention | No universal native timestamp type; standardize ISO strings or epoch, especially for sort keys |
| **Redis** | String/Hash/Sorted Set holding app-chosen strings or numbers; server-managed TTL | TTL is an expiration mechanism, not historical time; sorted-set scores are doubles |
| **Neo4j/Cypher** | `date`, `localtime`, `localdatetime`, `datetime`, `duration` depending on version | Distinguish zoned vs. unzoned types and calendar arithmetic |

Engines also differ on **string comparison, precision, indexing, replication, TTL, serialization, and write-version timestamps**. Check the exact documentation for the version you run before implementing.

### 7.1. MongoDB BSON `Date`

MongoDB `Date` is an instant stored as a 64-bit integer counting **milliseconds** since the Unix epoch. It does not store `"Asia/Ho_Chi_Minh"` or the original offset.

`mongosh` example:

~~~javascript
db.events.insertOne({
  tenantId: "merchant-a",
  eventId: "evt-9001",
  occurredAt: ISODate("2026-11-14T02:30:00.123Z"),
  sourceTimeZone: "Asia/Ho_Chi_Minh"
});
~~~

`occurredAt` is stored as `Date`, while `sourceTimeZone` is a **separate string attribute** used to explain original local context or format display output per policy.

If the API receives microsecond or nanosecond precision, define an **explicit conversion rule to milliseconds** before storing in BSON `Date`; MongoDB does not preserve nanoseconds inside `Date`.

### 7.2. Cassandra `timestamp`, `date`, `time`, and `timeuuid`

In Cassandra CQL:

- `timestamp`: represents an instant at **millisecond precision since Unix epoch**.
- `date`: a calendar date, carrying no time or timezone.
- `time`: time of day with high representational precision, carrying no date or zone.
- `duration`: a period with months/days/nanoseconds components; understand the difference between calendar spans and fixed seconds.
- `timeuuid`: a version-1 UUID with a time component, useful in certain key/time-ordering designs, yet not a single instant with global total ordering guarantees across all nodes.

**It is very easy to confuse `timestamp` (an application data column) with write timestamp (internal metadata Cassandra uses to resolve cell-level conflicts).** They are completely different concepts.

### 7.3. DynamoDB

DynamoDB does not provide a native `Date` type like MongoDB BSON `Date`. An application may store:

~~~json
{
  "occurredAtIso": "2026-11-14T02:30:00.123Z",
  "occurredAtEpochMillis": 1794623400123
}
~~~

These values illustrate formatting; when using the AWS SDK, use the appropriate DynamoDB `S` or `N` attribute type. Any time field used as a **sort key** must be normalized so lexicographical order matches chronological order; mixing different offsets and fractional-second lengths breaks string sorting relative to real time.

### 7.4. Redis

Redis can store epochs in strings or sorted-set scores:

~~~text
SET event:evt-9001:at 1794623400123
ZADD order:O900:events 1794623400123 evt-9001
~~~

In sorted sets, Redis stores scores as IEEE 754 doubles. Current epoch milliseconds fit within the safe integer range, whereas epoch nanoseconds around `10^18` **do not preserve every digit** when used as a score.

If nanosecond ordering is required, use normalized string keys with tie-breakers or a different data structure rather than squeezing nanoseconds into double scores.

## 8. Who Generates the Timestamp: Client, API Server, or Database Server?

A central schema design question is: **which party is authoritative for determining this timestamp?**

### 8.1. Client-Generated Time

The client may be:

- A mobile app.
- A web browser.
- An IoT device.
- Another service emitting events.
- A background worker.

The client knows when **it observed** the event, especially when operating offline and syncing later. However, a client clock can:

- Be manually misconfigured by the user.
- Drift by minutes or hours.
- Be in a different or misselected timezone.
- Have coarse resolution.
- Be tampered with by a malicious actor to alter business ordering.

Therefore, client-supplied `occurredAt` is valuable for **event history**, yet must not be blindly trusted to govern commit ordering, payment deadlines, or access control.

### 8.2. API Server-Generated Time

The API can attach `receivedAt` upon receiving a request:

~~~text
Client event occurredAt = 09:30:00.123 +07
Network queue / offline
API receivedAt        = 02:30:02.491Z
~~~

The advantage is that the clock lives inside controlled infrastructure where drift can be monitored. Even so, across multiple API servers, clocks can still skew relative to one another. **API server time is not proof of absolute ordering across distributed processes.**

### 8.3. Database Server-Generated Time

Some engines allow generating timestamps via database functions or update operators like `$currentDate`. This avoids relying on each client to supply update timestamps arbitrarily.

However, distinguish:

- **When the statement evaluates the DB's time function.**
- **When the mutation commits / is acknowledged.**
- **When other replicas observe the mutation.**
- **When the business change takes effect.**

These do not automatically coincide in a distributed system. Names like `persistedAt` or `committedAt` should only be used if the implementation truly captures that exact semantic moment; if a function simply calls `now()` prior to writing, name it more accurately, such as `writeRequestedAt`.

### 8.4. Decisions by Field Meaning

| Field | Suggested origin | Meaning and notes |
| --- | --- | --- |
| `occurredAt` / `observedAt` | Event source | Used for real-world history; validate and bound trust |
| `receivedAt` | System API or ingress | Time received by the system; useful for latency monitoring |
| `createdAt` of app record | Authoritative creator service or DB per contract | Should be immutable after creation; clarify business vs. record creation |
| `updatedAt` | Owning service or DB | Update timestamp; never rely on it alone to prevent lost updates |
| `effectiveAt` | Business rules | May be user-selected and validated |
| `expiresAt` | Expiration policy owner | An absolute instant; distinct from physical DB TTL |
| `processedAt` | Worker | When worker processed it; does not replace `occurredAt` |
| `deletedAt` | Deletion-confirming service | May need retention/tombstones to prevent stale replay |

**Principle:** fields generated by the client must be documented explicitly in the API; fields owned by the server must not be controllable by a client sending a matching field name.

## 9. Designing a Complete Event Schema

A simple yet unambiguous event schema:

~~~json
{
  "tenantId": "merchant-a",
  "eventId": "evt-9001",
  "orderId": "O900",
  "eventType": "ORDER_PAID",
  "occurredAt": "2026-11-14T02:30:00.123Z",
  "receivedAt": "2026-11-14T02:30:02.491Z",
  "sourceTimeZone": "Asia/Ho_Chi_Minh",
  "sourceOffset": "+07:00",
  "sourceClockQuality": "UNVERIFIED",
  "schemaVersion": 1
}
~~~

Here:

- `occurredAt` is the normalized instant from the source timestamp; it still reflects **the source's claim of when the event occurred** if the source is untrusted.
- `receivedAt` is the instant stamped by the ingress server.
- `sourceTimeZone` and `sourceOffset` provide supplemental context, **not replacements for `occurredAt`**.
- `sourceClockQuality` is an illustrative application convention indicating trust level.
- `schemaVersion` manages JSON contract evolution.

If sub-millisecond precision is required, design another representation and verify the storage engine retains the extra digits. **Do not send 9 fractional digits in JSON and assume BSON Date or CQL timestamp preserves all 9.**

### 9.1. API Contracts Should Specify Formats Explicitly

An input contract might specify:

~~~text
occurredAt:
  type: ISO 8601 / RFC 3339 offset timestamp
  required: true
  examples:
    - 2026-11-14T09:30:00.123+07:00
    - 2026-11-14T02:30:00.123Z
  reject:
    - 2026-11-14 09:30
    - 14/11/2026 09:30
    - 2026-11-14T09:30:00  (missing offset)
storagePrecision: milliseconds
serverFields:
  - receivedAt
  - updatedAt
~~~

Offsetless date-time strings should only be accepted when the API **also provides a zone/timezone definition** and a clear rule for ambiguous DST hours.

### 9.2. Never Use Client Time as a Security Authority

If a client is allowed to send an arbitrary `expiresAt`, it could mint a session lasting years. If a transaction trusts `paidAt` from a browser to decide when payment occurred, the client can spoof timestamps.

Systems must separate:

- **Client-declared time** for recording/display.
- **Server-accepted time** governed by policy.
- **Authoritative business events** from the payment/order service.

A timestamp is just an attribute; its origin and verification workflow determine trustworthiness.

## 10. Java: Parsing, Normalization, Display, and Clock Control

Java's `java.time` API provides distinct types that clarify these concepts:

| Java type | Meaning |
| --- | --- |
| `Instant` | An absolute point in time |
| `OffsetDateTime` | Date-time with a UTC offset |
| `ZonedDateTime` | Date-time with a `ZoneId` and timezone rules |
| `LocalDate` | Calendar date without timezone |
| `LocalTime` | Time of day |
| `LocalDateTime` | Local date and time without an instant |
| `Duration` | Time span based on seconds/nanoseconds |
| `Period` | Calendar span based on years/months/days |
| `Clock` | Swappable time source for testing |

### 10.1. Converting an Offset Timestamp to `Instant`

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class TimestampExample {
    public static void main(String[] args) {
        String fromClient = "2026-11-14T09:30:00.123+07:00";

        Instant instant = OffsetDateTime.parse(fromClient).toInstant();
        System.out.println(instant);
        // 2026-11-14T02:30:00.123Z

        ZonedDateTime inVietnam = instant.atZone(
            ZoneId.of("Asia/Ho_Chi_Minh")
        );
        System.out.println(inVietnam.toLocalDateTime());
        // 2026-11-14T09:30:00.123
    }
}
~~~

Using `LocalDateTime.parse(fromClient)` on an input with an offset is not equivalent; `LocalDateTime` has no offset concept. Choose the parser matching **the field's contract**.

### 10.2. Using `Clock` to Test Server-Generated Timestamps

Instead of scattering `Instant.now()` across business logic, inject a `Clock` into services:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public final class EventClock {
    private final Clock clock;

    public EventClock(Clock clock) {
        this.clock = clock;
    }

    public Instant receivedAt() {
        // Intentionally standardize storage precision to ms.
        return clock.instant().truncatedTo(ChronoUnit.MILLIS);
    }
}
~~~

Production:

~~~java
EventClock eventClock = new EventClock(Clock.systemUTC());
Instant receivedAt = eventClock.receivedAt();
~~~

Testing:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-11-14T02:30:02.491Z"),
    java.time.ZoneOffset.UTC
);

EventClock eventClock = new EventClock(fixed);
System.out.println(eventClock.receivedAt());
// 2026-11-14T02:30:02.491Z
~~~

This keeps tests independent of real wall-clock time, host default zones, or elapsed time between statements.

### 10.3. Detecting DST Overlap in Java

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public class DstExample {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        LocalDateTime local = LocalDateTime.of(2026, 11, 1, 1, 30);

        List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);

        System.out.println(offsets); // [-04:00, -05:00]
        // Two offsets: user must confirm their choice.
    }
}
~~~

When `getValidOffsets(local)` returns:

- **0 offsets:** the local time falls in a non-existent gap.
- **1 offset:** there is a single valid instant for that zone.
- **2 offsets:** the local time is ambiguous due to a DST overlap.

If the application automatically picks the earlier or later offset, that rule must be **explicitly defined in the scheduling contract**.

### 10.4. Computing Local Date Ranges by Timezone

Suppose an API filters orders for calendar date `2026-11-14` at a store in Vietnam:

~~~java
import java.time.*;

ZoneId shopZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate day = LocalDate.parse("2026-11-14");

Instant from = day.atStartOfDay(shopZone).toInstant();
Instant to = day.plusDays(1).atStartOfDay(shopZone).toInstant();

System.out.println(from); // 2026-11-13T17:00:00Z
System.out.println(to);   // 2026-11-14T17:00:00Z
~~~

Computing **both day boundaries independently via zone rules** is safer than adding `from.plus(24, HOURS)` in regions with DST.

## 11. MongoDB: Storing `Date`, Generating Timestamps, and Range Queries

Example events collection:

~~~javascript
db.events.insertOne({
  tenantId: "merchant-a",
  eventId: "evt-9001",
  orderId: "O900",
  occurredAt: ISODate("2026-11-14T02:30:00.123Z"),
  receivedAt: ISODate("2026-11-14T02:30:02.491Z"),
  sourceTimeZone: "Asia/Ho_Chi_Minh"
});
~~~

### 11.1. Indexing for the Access Path

Suppose an API fetches the 20 latest events for a tenant:

~~~javascript
db.events.createIndex({
  tenantId: 1,
  occurredAt: -1,
  eventId: 1
});
~~~

Querying UTC date `2026-11-14`:

~~~javascript
const from = ISODate("2026-11-14T00:00:00.000Z");
const to = ISODate("2026-11-15T00:00:00.000Z");

db.events.find({
  tenantId: "merchant-a",
  occurredAt: { $gte: from, $lt: to }
})
.sort({ occurredAt: -1, eventId: 1 })
.limit(20);
~~~

Use a **half-open interval (closed on the left, open on the right)**: `[from, to)`. An event at exactly `to` belongs to the next day, never both days. This also avoids guessing “the last millisecond of the day.”

If querying by a store's local calendar day, **convert boundaries to UTC in the application layer** and pass both instants into the query. Never arbitrarily slap `Z` onto a local time.

### 11.2. Server-Generated `updatedAt`

MongoDB allows setting the server timestamp during updates:

~~~javascript
db.orders.updateOne(
  { tenantId: "merchant-a", orderId: "O900" },
  {
    $set: { status: "SHIPPED" },
    $currentDate: { updatedAt: true }
  }
);
~~~

`$currentDate` set to `true` assigns the field to MongoDB's server `Date` time. This is suitable for **last-updated time**, yet it does not prove every replica immediately saw the write at that instant, nor that `updatedAt` provides a total order capable of resolving all concurrent writes.

For `createdAt`, set it **once upon object creation per contract**, and never overwrite it on subsequent edits. When generating timestamps database-side, use mechanisms suited to your MongoDB version and document field semantics clearly.

### 11.3. Sorting Multiple Events in the Same Millisecond

When `occurredAt` collides, include a secondary key `eventId` for deterministic ordering. When paginating, the cursor should store both:

~~~text
lastOccurredAt
lastEventId
~~~

rather than just the timestamp. Using only `occurredAt` can cause the next page to **skip or duplicate** events occurring in the same millisecond.

### 11.4. MongoDB TTL Indexes

A sessions collection with an `expiresAt` BSON Date field:

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

`expireAfterSeconds: 0` expires documents at the exact `expiresAt` timestamp value. However, MongoDB's TTL background monitor runs **asynchronously** and does not guarantee documents vanish at the exact millisecond specified.

If security requires tokens to become invalid immediately after `expiresAt`, the API must **check expiration during authentication**. A TTL index is only a background storage cleanup mechanism, not an authorization or token-validity check.

## 12. Cassandra: `timestamp`, Time Partitioning, and Clustering Order

In wide-column stores, time directly shapes **partition keys and read ordering**.

Suppose an IoT device streams telemetry continuously, and we want to query a device's events by day in descending time order:

~~~sql
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    day_utc date,
    occurred_at timestamp,
    event_id uuid,
    received_at timestamp,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, day_utc),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

- `(tenant_id, device_id, day_utc)` is the **partition key**.
- `occurred_at` is the first clustering column, sorted descending.
- `event_id` disambiguates events falling in the same millisecond.
- `received_at` records ingestion time, yet does not govern read order in this table.

### 12.1. UTC Bucket Convention

Suppose an event has:

~~~text
occurredAt = 2026-11-14T00:15:00+07:00
           = 2026-11-13T17:15:00Z
~~~

If buckets are defined by **UTC date**, `day_utc` must be `2026-11-13`, **not** `2026-11-14`. Writing using local dates while reading using UTC dates causes queries to hit the wrong partition.

Document this schema rule explicitly:

~~~text
day_utc := UTC_DATE(occurred_at)
~~~

If the business requirement is to display data by **each store's local day**, build a dedicated access path keyed by the store's local date, storing the timezone/bucketing rule and handling timezone configuration changes deliberately.

### 12.2. Writing with Explicit Offsets

~~~sql
INSERT INTO events_by_device_day (
    tenant_id, device_id, day_utc, occurred_at,
    event_id, received_at, payload
) VALUES (
    'merchant-a',
    'sensor-17',
    '2026-11-14',
    '2026-11-14T02:30:00.123Z',
    85c1bdc5-9367-4648-a283-408cfc74e5db,
    '2026-11-14T02:30:02.491Z',
    '{"temperatureC":28.4}'
);
~~~

In this example, `occurred_at` is stored as a `timestamp` at millisecond precision. If sources emit nanoseconds, apply an explicit conversion rule before binding to CQL.

### 12.3. Querying a Single Partition

~~~sql
SELECT occurred_at, event_id, received_at, payload
FROM events_by_device_day
WHERE tenant_id = 'merchant-a'
  AND device_id = 'sensor-17'
  AND day_utc = '2026-11-14'
LIMIT 20;
~~~

Results are scoped to **one UTC day and one device**, ordered per the declared clustering order. `LIMIT 20` does not return the top 20 across all history if the current day has fewer than 20 events; the application may need to read preceding days.

### 12.4. Querying Across a Day Boundary

Suppose querying events from `2026-11-13T23:50Z` to `2026-11-14T00:10Z`. The application must query **two daily partitions**:

~~~text
Partition day_utc = 2026-11-13
  occurred_at >= 23:50Z and < 00:00Z next day

Partition day_utc = 2026-11-14
  occurred_at >= 00:00Z and < 00:10Z
~~~

Then merge results by `occurred_at` and `event_id`. Clustering order sorts only within a single partition, not across multiple partitions.

### 12.5. CQL `timestamp` Differs from Write Timestamp

In Cassandra, the `occurred_at` column answers **when the event occurred**. The write timestamp metadata (*microseconds*) used by Cassandra for cell-level conflict resolution answers a different question: **which mutation takes precedence when multiple writes touch the same cell**.

Avoid assuming:

~~~text
Assume larger occurred_at
  -> Cassandra automatically picks that row as the winning update
~~~

In a distributed system, writers can have different write timestamps—even client-supplied ones depending on configuration—and clock skew can affect conflict resolution. For business updates requiring version control, use **conditional updates / LWT (CAS) or appropriate transactions**, rather than relying on timestamp happenstance to enforce business rules.

### 12.6. TTL in Cassandra

CQL can attach a TTL in **seconds**:

~~~sql
INSERT INTO events_by_device_day (
    tenant_id, device_id, day_utc, occurred_at,
    event_id, payload
) VALUES (
    'merchant-a', 'sensor-17', '2026-11-14',
    '2026-11-14T02:30:00.123Z',
    12345678-1234-4234-8234-1234567890ab,
    '{"temperatureC":28.4}'
) USING TTL 2592000;
~~~

`2592000` seconds equals 30 days × 24 hours × 3,600 seconds, yet TTL counts from **write time per the DB mechanism**, not “30 days from `occurredAt`.” If an event arrives 10 days late, a retention policy based on `occurredAt` differs from a 30-day TTL applied at ingest.

Cassandra also creates tombstones after TTL expiration or deletion, subject to compaction and repair. Never treat a TTL as proof that data physically vanishes at an exact wall-clock instant.

## 13. DynamoDB: ISO Strings, Epoch Numbers, and TTL

In DynamoDB, applications must **standardize temporal schemas themselves**, because there is no native timestamp type equivalent to BSON `Date`.

### 13.1. ISO Strings as Sort Keys

Design example:

~~~text
PK = TENANT#merchant-a#ORDER#O900
SK = EVENT#2026-11-14T02:30:00.123Z#evt-9001
~~~

When every timestamp is formatted in **UTC `Z` with fixed 3-digit milliseconds**, lexicographical order of this ISO sort key matches chronological order within that representation range, with `eventId` as the tie-breaker.

Conversely, never mix values like:

~~~text
2026-11-14T09:30:00+07:00
2026-11-14T02:30:00Z
2026-11-14T02:30:00.123Z
~~~

into the same sort key and assume string order equals instant order. Varying offsets and fractional-second lengths make character order diverge from actual time.

### 13.2. Storing as `Number`

You can store:

~~~json
{
  "eventId": "evt-9001",
  "occurredAtEpochMillis": 1794623400123
}
~~~

When querying a `Number` sort key, DynamoDB compares numeric values per its data type rules. All writers and queries must agree on **units**. If one service writes epoch seconds while another writes epoch milliseconds, the index mixes two incompatible scales.

### 13.3. DynamoDB TTL

DynamoDB's TTL attribute expects **epoch seconds** in a configured `Number` field. For example:

~~~text
expiresAtEpochSeconds = 1794709800
~~~

This is not epoch milliseconds; writing milliseconds into a second-based TTL attribute makes items appear to expire far in the distant future.

Expired item deletion runs **asynchronously and typically not instantaneously**, so applications must still check `expiresAt` whenever access must stop strictly at expiration. TTL policies must also align with deletion rules on GSIs, backups, caches, and downstream projections.

## 14. Redis: Absolute Instants vs. Expiration Mechanisms

Redis provides `EXPIRE` and `PEXPIRE` to set **relative lifetimes** in seconds or milliseconds, as well as commands for setting absolute expiration timestamps in seconds or milliseconds.

Example via `redis-cli`:

~~~text
SET session:abc active EX 1800
TTL session:abc
PTTL session:abc
~~~

`EX 1800` sets a **30-minute** lifetime starting when Redis processes the command per server time. `TTL` returns remaining seconds; `PTTL` returns remaining milliseconds.

This differs from domain data:

~~~json
{
  "sessionIssuedAt": "2026-11-14T02:30:00Z",
  "sessionExpiresAt": "2026-11-14T03:00:00Z"
}
~~~

`sessionExpiresAt` represents the **expiration policy**. Redis TTL helps purge keys, yet if security demands strict enforcement, authentication code must still validate expiration against trusted data.

### 14.1. TTL Does Not Replace Time-Based Queries

A key still present in Redis does not guarantee business validity if policies changed. Conversely, a key disappearing due to eviction does not mean the underlying business event expired. Keep **the cache and TTL layer** separate from **the authoritative data store** governing business state.

### 14.2. ZSET Scores and Precision

Example:

~~~text
ZADD events:O900 1794623400123 evt-9001
ZRANGEBYSCORE events:O900 1794623400000 1794623500000
~~~

Here the score represents epoch milliseconds. If you attempt to use epoch nanoseconds (`~1.8e18`), IEEE 754 doubles cannot retain all digits; closely spaced events can collapse to identical scores after rounding. When nanosecond ordering is required, use another representation or an appropriate tie-breaker.

## 15. Time-Range Queries: Use `[from, to)`

A good practice is defining every time-range query as a half-open interval:

\[
[\,\text{from},\ \text{to}\,)
\]

Meaning **inclusive of `from`** and **exclusive of `to`**.

Example:

~~~text
UTC day 2026-11-14:
  from = 2026-11-14T00:00:00.000Z
  to   = 2026-11-15T00:00:00.000Z

Condition:
  occurredAt >= from
  occurredAt < to
~~~

Benefits:

- Adjacent day intervals **never overlap**.
- No need to guess end-of-day timestamps like `23:59:59.999`.
- Less coupled to engine millisecond/microsecond/nanosecond resolution.
- Easy to split across day/hour buckets and merge results.

### 15.1. Why Avoid `<= 23:59:59.999`?

If an engine supports microseconds, an event at:

~~~text
2026-11-14T23:59:59.999500Z
~~~

still belongs to the 14th, yet is greater than `23:59:59.999Z`. Using `< 2026-11-15T00:00:00Z` captures that event accurately regardless of fractional-second digit count.

### 15.2. Convert Local Day Boundaries Before Querying

A user picks `2026-11-14` in `Asia/Ho_Chi_Minh`. The API:

1. Takes `LocalDate` and `ZoneId`.
2. Computes the start of that day in the zone.
3. Computes the start of the **next** day in the zone.
4. Converts both to `Instant`.
5. Executes `occurredAt >= fromUtc AND occurredAt < toUtc`.

In many zones, the two UTC boundaries are not exactly 86,400 seconds apart due to DST. Never compute `to = from + 24h` when the requirement is **one calendar day**.

### 15.3. Day-Partitioned Data

If the NoSQL table partitions by `day_bucket`, the application must also identify **every partition intersecting `[from, to)`**. A query spanning midnight needs two partitions even when covering only a few minutes.

Do not rely on a single `ORDER BY` to infer global ordering across rows coming from multiple partitions; merge across partitions by timestamp and secondary key.

## 16. Sorting, Pagination, and Identical Timestamps

Consider three events:

~~~text
2026-11-14T02:30:00.123Z | evt-001
2026-11-14T02:30:00.123Z | evt-002
2026-11-14T02:30:00.122Z | evt-003
~~~

A query with only `ORDER BY occurredAt DESC` does not guarantee deterministic ordering **between `evt-001` and `evt-002`** without a tie-breaker. Use:

~~~text
ORDER BY occurredAt DESC, eventId ASC
~~~

With that ordering, a cursor after `evt-001` must store both:

~~~json
{
  "lastOccurredAt": "2026-11-14T02:30:00.123Z",
  "lastEventId": "evt-001"
}
~~~

The continuation predicate matching that order is:

~~~text
occurredAt < lastOccurredAt
OR (
  occurredAt = lastOccurredAt
  AND eventId > lastEventId
)
~~~

This is a **logical condition description**; exact query encoding depends on engine capabilities. It prevents skipping events with identical timestamps.

If writes or deletes continue while paginating, you also need a snapshot or **high-water mark** strategy if the product requires stable pages; tie-breakers alone only resolve ordering among equal timestamps.

## 17. Event Time vs. Ingest Time: Late-Arriving Data

An IoT device loses connectivity from 10:00 to 10:30, then uploads buffered events:

~~~text
Event A:
  occurredAt = 10:02
  receivedAt = 10:31

Event B:
  occurredAt = 10:25
  receivedAt = 10:31

Event C:
  occurredAt = 10:31
  receivedAt = 10:31
~~~

If the UI displays measurement history by when events **occurred**, the order is C, B, A. For a “**recently ingested**” feed, events are ordered by `receivedAt`, requiring a tie-breaker for identical timestamps.

These are two separate access paths:

| Read path | Sort key | Meaning |
| --- | --- | --- |
| Real-world history | `occurredAt` | Order observed at source |
| System ingestion log | `receivedAt` | Order received by infrastructure |
| Latest business state | Valid `version`/`sequence` | Order of accepted state changes |

**Never overload one ambiguous `timestamp` field to serve all three goals.**

### 17.1. Watermarks and Late Data

In stream processing, a **watermark** typically represents an estimate/assertion that event-time progress has reached a threshold within a policy's lateness tolerance. It does not mean every device clock is always accurate.

Example hourly aggregation dashboard:

~~~text
Window by occurredAt: 10:00–11:00
Allowed lateness: 15 minutes after window close
~~~

When an event from 10:25 arrives at 11:05, the system can update the 10:00–11:00 aggregate. If it arrives at 13:00, policy might:

- Exclude it from the fast aggregate while keeping it in raw history.
- Route it to a correction/backfill pipeline.
- Log an exception for reconciliation.

Watermarks, lateness bounds, and correction policies must be designed together; correctness cannot be inferred solely from `receivedAt > occurredAt`.

### 17.2. Client Clock Skew

An event arrives with:

~~~text
occurredAt = 15:00 UTC
receivedAt = 12:00 UTC
~~~

Absent time travel, the client clock is likely **three hours fast** or stamped into the future. A pipeline might:

1. Preserve the source timestamp for investigation, if policy allows.
2. Attach a `CLOCK_SKEW_SUSPECTED` flag.
3. Prevent client timestamps from controlling authorization or financial deadlines.
4. Use business sequence/version when processing order matters.
5. Enforce maximum skew thresholds per device or event type.

Never automatically overwrite every `occurredAt` with `receivedAt`, as that destroys legitimate offline observation times.

## 18. Concurrent Updates: Do Not Rely on `updatedAt` Alone as a Version

Suppose two clients concurrently read order O900:

~~~text
Client A reads: status=PAID, updatedAt=12:00:00.123
Client B reads: status=PAID, updatedAt=12:00:00.123
~~~

A updates to `READY_TO_SHIP`, while B updates to `CANCELLED`. Relying solely on update timestamps to decide which write wins carries several risks:

- Both writes occur within the same millisecond and get identical timestamps.
- Clocks on two servers skew apart.
- Events from another system arrive late.
- A retried request mints a newer timestamp even though the business effect already occurred.

Use an **authoritative version or state precondition**:

~~~text
UPDATE Order O900
IF version = 4 AND status = PAID
SET status = READY_TO_SHIP,
    version = 5,
    updatedAt = serverClockNow()
~~~

This is pseudocode. Depending on the engine, use compare-and-set, conditional writes, transactions, or equivalent primitives.

In a successful update:

- `version` tracks and enforces business change ordering.
- `updatedAt` records and displays when the write occurred.
- `eventId` or an idempotency key distinguishes **one retried intent** from two distinct intents.

These three fields serve three distinct purposes.

### 18.1. Last-Write-Wins Does Not Replace Business Logic

Some NoSQL engines use timestamp-based conflict resolution or version precedence rules. That guarantees the engine deterministically picks *a* value, **not that the chosen value is business-correct**.

For example, a writer with a fast clock can win over a chronologically later event, or a `CANCELLED` write might arrive after a completed payment transition forbidden by the state machine.

For critical data, enforce valid transitions, writer authority, versions, and conflict resolution explicitly rather than assuming “larger timestamp wins.”

### 18.2. Time and Event Order Are Separate Concepts

An event stream might look like:

~~~text
eventId=E10, version=10, occurredAt=12:00:02
eventId=E11, version=11, occurredAt=12:00:01
~~~

If version 11 was accepted after version 10 even though the client supplied an earlier timestamp, **business order** is still E10 followed by E11. `occurredAt` reflects source-claimed time, while `version` reflects authoritative order.

## 19. TTL, Validity Expiration, and Retention Policy

Do not conflate these three concepts:

1. **Business expiration:** when a token, promotion, or session becomes invalid.
2. **Database TTL:** the storage cleanup/deletion mechanism executed by the database.
3. **Retention policy:** how long data must be kept for operations, analytics, legal compliance, or privacy.

Example:

~~~text
Token issuedAt  = 2026-11-14T02:30:00Z
Token expiresAt = 2026-11-14T03:00:00Z
DB TTL          = 1800 seconds, if set at the moment of issuance
~~~

If the token is minted in one place, written to cache 10 minutes later, and given an 1,800-second TTL then, the cache entry can survive **40 minutes past `issuedAt`** unless policy uses an absolute deadline or computes remaining TTL.

### 19.1. Choosing an Absolute Deadline or a Relative TTL

| Requirement | Preferred representation |
| --- | --- |
| “Expires at exactly 03:00 UTC” | `expiresAt` as an absolute instant |
| “Expires 30 minutes after server creation” | Compute `expiresAt = createdAt + 30 min`, optionally set matching TTL |
| “Keep logs 30 days from `occurredAt`” | Event-time retention with rules for late-arriving data |
| “Evict cache 30 minutes after last write” | Relative cache TTL |
| “Retain records per local calendar until end of month” | Calendar + timezone rules + retention policy |

If data must be **legally purged or made inaccessible immediately upon expiration**, do not rely solely on asynchronous TTL jobs. Enforce access checks at read time and purge/redact across related replicas.

### 19.2. TTL Is Not an Audit History

TTL causes records to be deleted, yet it does not prove an event **never happened**. If investigations or audits are required, maintain a separate audit log with appropriate retention and protection.

Conversely, never retain data indefinitely “for easier reconciliation” if privacy or retention policies require deletion after a fixed period.

## 20. Clock Skew, NTP, and Latency Measurement

### 20.1. Wall Clocks Can Jump

The system clock backing `Instant.now()` can be stepped, resynchronized, or reconfigured. When measuring an operation's duration with:

~~~java
long start = System.currentTimeMillis();
doWork();
long elapsed = System.currentTimeMillis() - start;
~~~

results can be distorted by wall-clock adjustments.

To measure execution duration **within the same JVM process**, prefer a monotonic clock:

~~~java
long start = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - start;
~~~

`System.nanoTime()` is suited for measuring **elapsed time**, yet its return value **is not a UTC timestamp for storing in a database or sending over APIs**. Never mix units or origins between the two clock types.

### 20.2. Clock Synchronization Across Nodes

NTP or proper clock synchronization reduces clock drift, yet **does not turn multiple hosts into one perfectly synchronized clock under all conditions**. Useful telemetry metrics:

- Clock offset relative to reference sources.
- Time since last sync.
- Whether time sync sources are unreachable.
- `receivedAt - occurredAt` deltas by device type.
- Rate of events with unexpectedly future timestamps.

Whenever update ordering matters, rely on **logical versions, sequences, or transactions**, not clock sync alone.

### 20.3. Measuring Time Across Services

If a request flows through services A → B → C, you cannot simply compute:

~~~text
C.receivedAt - A.sentAt
~~~

and trust it as exact latency if the two machines' clocks are skewed. Distributed tracing systems record multiple timestamps and span metadata; keep clock skew limitations in mind when analyzing cross-service timestamps.

Use a monotonic clock to measure step duration within one service; use proper distributed telemetry to reason about end-to-end multi-hop latency.

## 21. Illustrative Java Ingest API Design

Example using `Clock` to separate client-declared time from ingress server time:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

record ClientEvent(
    String tenantId,
    String eventId,
    String orderId,
    String occurredAt
) {}

record StoredEvent(
    String tenantId,
    String eventId,
    String orderId,
    Instant occurredAt,
    Instant receivedAt
) {}

public class EventIngestService {
    private final Clock clock;

    public EventIngestService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public StoredEvent toStoredEvent(ClientEvent input) {
        Objects.requireNonNull(input);

        // Client must send a timestamp with an offset.
        Instant observed = OffsetDateTime
            .parse(input.occurredAt())
            .toInstant();

        // Server stamps ingress time. Intentionally truncated to ms
        // to match storage supporting millisecond precision only.
        Instant received = clock.instant()
            .truncatedTo(ChronoUnit.MILLIS);
        Instant occurred = observed
            .truncatedTo(ChronoUnit.MILLIS);

        return new StoredEvent(
            input.tenantId(),
            input.eventId(),
            input.orderId(),
            occurred,
            received
        );
    }
}
~~~

Usage:

~~~java
var service = new EventIngestService(Clock.systemUTC());

var input = new ClientEvent(
    "merchant-a",
    "evt-9001",
    "O900",
    "2026-11-14T09:30:00.123+07:00"
);

StoredEvent stored = service.toStoredEvent(input);
System.out.println(stored.occurredAt());
// 2026-11-14T02:30:00.123Z
~~~

**In a real application**, also add:

- Authorization checking `tenantId` against authenticated identity; never let clients assert arbitrary tenants.
- ID and schema validation before persistence.
- Policy bounds on timestamps too far in the past or future.
- Malformed input handling with meaningful API errors.
- Persisting a **stable `eventId`** for idempotent retry handling.
- Rules for inputs with finer than millisecond precision.
- Consistent storage types and metrics.

This snippet only demonstrates **separating timestamp origins and normalization**; it does not implement transactions, idempotency, or authorization.

### 21.1. Why Not Automatically Replace `occurredAt` with `receivedAt`?

If a user records an event offline and syncs an hour later, overwriting `occurredAt` with `receivedAt` falsifies history. Keep both fields in the contract whenever the business distinguishes **when observed** from **when received by the system**.

If client data is untrusted, keep the source timestamp as a declared value with a trust flag, while using server time or sequences for authoritative decisions.

## 22. Testing Date and Time Edge Cases

Meaningful temporal testing covers far more than “parse one valid ISO string.”

| Scenario | Input or condition | What to verify |
| --- | --- | --- |
| Same instant, different offsets | `09:30+07:00`, `02:30Z` | Equal after normalization |
| Local calendar date | Nov 14 in Vietnam | UTC bounds match the local day |
| Changing default timezone | JVM running UTC vs. another zone | Stored instants remain identical |
| DST gap | New York `2026-03-08 02:30` | Rejected or resolved per policy |
| DST overlap | New York `2026-11-01 01:30` | Handles both valid offsets explicitly |
| Same-millisecond events | Identical timestamp, different `eventId` | No overwrite; deterministic sort/paging |
| High precision | Input with 9 fractional digits | Explicit truncation/rounding behavior |
| Unit mismatch | Epoch ms parsed as seconds | Rejected or detected as wrong unit |
| Fast client clock | `occurredAt` far in the future | Flagged/bounded, not blindly trusted |
| Offline/backfill | `receivedAt` hours after `occurredAt` | Preserves event-time history and ordering |
| Timeout + retry | Resubmitting the same `eventId` | Does not create duplicate business events |
| Two concurrent writers | Same `updatedAt` | Version/condition prevents lost updates |
| Expired TTL | Token past expiration while DB record still exists | API still denies access |
| Bucket boundary | `23:59:59.999` and `00:00:00.000` | Routed to the correct partition |
| Multi-day read | Query spanning midnight | Merges partitions and sorts accurately |

### 22.1. Testing Timezone Conversion Independently of Environment

In Java:

~~~java
Instant a = OffsetDateTime.parse(
    "2026-11-14T09:30:00.123+07:00"
).toInstant();

Instant b = Instant.parse(
    "2026-11-14T02:30:00.123Z"
);

if (!a.equals(b)) {
    throw new AssertionError("Both representations must yield the same instant");
}
~~~

### 22.2. Testing “Calendar Days” in DST Regions

For `America/New_York`, a DST transition day is not always 24 hours long. When computing day bounds via `LocalDate.atStartOfDay(zone)` and the next day, assert the hour difference implied by zone rules rather than hardcoding `24`.

### 22.3. Testing Zero Record Loss on Identical Timestamps

Create 1,000 events with the same `occurredAt` and distinct `eventId`s. Write them to the designed table/index. Paginate through the entire dataset and verify:

~~~text
Unique events read = 1,000
No duplicate IDs across pages
No skipped IDs from timestamp-only cursor conditions
~~~

This is a far stronger test than merely checking that `LIMIT 20` returns 20 rows.

## 23. Common Mistakes

| Mistake | Consequence | Better approach |
| --- | --- | --- |
| Storing `2026-11-14 09:30` without offset/zone | Instant cannot be determined | Use offset timestamp or local time + IANA zone |
| Treating offset `+07:00` as a full zone ID | Wrong recurrence/DST where offsets shift | Store regional zone ID for future schedules |
| Using UTC day instead of store's local day | Orders near midnight land in the wrong day | Convert `LocalDate` bounds using store's zone |
| Using `<= 23:59:59.999` across engines | Misses events with sub-ms precision | Use half-open `[from, to)` ranges |
| Storing epoch nanoseconds in JS `Number` | Loses low digits | Use safe integers/strings/sec+nano pairs |
| Using `int` for epoch milliseconds | Integer overflow | Use `long` / 64-bit numeric types |
| Treating timestamped UUID/IDs as a global clock | Ordering not guaranteed across all writers | Pair timestamps with tie-breakers or sequences/versions |
| Using `updatedAt` as the sole concurrency guard | Clock skew or timestamp collisions | Conditional updates via version/state |
| Treating `receivedAt` as `occurredAt` | Corrupts offline history | Store both timestamps with distinct semantics |
| Trusting client time for expiration/financial rules | Easily spoofed or skewed | Validate against authoritative server/business sources |
| Relying on DB TTL instead of checking token expiry | Record may linger past expiration | Validate `expiresAt` in API; use TTL for cleanup |
| Mixing different offsets in ISO sort keys | String order diverges from instant order | Normalize to UTC and fixed fractional length |
| Using timestamp alone as a unique key | Concurrent events overwrite one another | Add `eventId` / tie-breaker |
| Calling `Instant.now()` directly in all tests | Flaky tests coupled to wall clock | Inject `Clock.fixed` |
| Storing `System.nanoTime()` as a DB timestamp | Not anchored to Unix epoch | Use only for intra-process elapsed measurements |

## 24. Practice Exercises

### Exercise 1 — Normalizing Two Timezones

Client A sends:

~~~text
2026-11-14T09:30:00.123+07:00
~~~

Client B sends:

~~~text
2026-11-14T02:30:00.123Z
~~~

Determine whether both values represent the same instant, choose a storage representation, and explain why the two strings must not be compared directly lexicographically.

### Exercise 2 — Querying a Local Calendar Day

A store in `Asia/Ho_Chi_Minh` wants order statistics for `2026-11-14`. Compute `fromUtc`, `toUtc`, and write the condition `createdAt >= fromUtc AND createdAt < toUtc`. Explain why querying from `2026-11-14T00:00:00Z` to the next UTC day is wrong for this requirement.

### Exercise 3 — DST and Appointments

A user schedules `2026-11-01T01:30` in `America/New_York`. Find the valid offsets and the two corresponding instants. Propose a UX asking the user to clarify their choice, then describe what data should be stored.

### Exercise 4 — Precision Loss

A device sends:

~~~text
2026-11-14T02:30:00.123456789Z
~~~

MongoDB BSON `Date` and Cassandra CQL `timestamp` in this context store millisecond precision. Identify what information is lost if converted to `02:30:00.123Z`. If the application must distinguish order among multiple events within the same millisecond, which key design options fit?

### Exercise 5 — TTL and Access Control

A token has `expiresAt = 03:00:00Z`, yet its Redis/MongoDB record still exists at `03:00:03Z`. Should the API accept the token? Explain the difference between business expiration and storage cleanup mechanisms.

### Exercise 6 — Event Time vs. Ingest Time

Three events arrive:

~~~text
E1: occurredAt=10:00, receivedAt=10:30
E2: occurredAt=10:20, receivedAt=10:21
E3: occurredAt=10:10, receivedAt=10:40
~~~

Give the display order for a **“latest real-world events”** screen and a **“most recently received records”** screen. Describe how to design access paths and pagination when multiple events share identical timestamps.

### Exercise 7 — Concurrent Updates

Two requests concurrently read `Order.version = 7`, each attempting to transition the order to a different status. Design how to use conditional writes/versioning; then explain the role of `updatedAt` and why it must not serve as the sole conflict-prevention key.

### Exercise 8 — Multi-Engine Temporal Schema Design

An application uses:

- MongoDB for documents and historical queries.
- Cassandra for reading device events by day.
- Redis for expiring sessions.
- DynamoDB for workflow state with TTL.

Create a table for every temporal field: meaning, origin, storage type, precision, timezone, and expiration mechanism. Then propose shared tests to catch seconds/milliseconds mix-ups and day-boundary bugs.

## Conclusion

**Dates and times are semantic data, not mere strings or numbers.** In NoSQL, choices of types, key design, and timestamp origin simultaneously affect accuracy, query ordering, concurrent updates, TTL, security, and reconciliation.

Key principles to retain:

- Use **`Instant`** for past instants and system-wide comparisons; use **`LocalDate`/`LocalTime` + IANA zone** when business logic deals with local calendars and wall-clock schedules.
- **UTC offsets do not replace time zones** in recurring rules subject to DST; handle non-existent and ambiguous times explicitly.
- **Precision must match storage:** never assume client nanoseconds survive inside BSON `Date` or CQL `timestamp`; avoid mixing epoch units.
- **Client-generated and server-generated timestamps answer different questions:** `occurredAt` for source occurrence, `receivedAt` for ingestion, `version` for business ordering.
- **Date queries use `[from, to)`** with boundaries computed in the right timezone; for time-partitioned tables, read all intersecting buckets and use IDs to break timestamp ties.
- **TTL is only a storage expiration/cleanup mechanism;** access control and business validity must be enforced by an authoritative layer.
- **Never use wall-clock timestamps as a substitute for CAS/versions or cross-process elapsed timing;** time and update ordering are separate concerns.

A well-designed temporal schema states clearly **what the timestamp represents, who is authoritative for setting it, its unit and precision, and how it will be queried or used in business decisions**. Answering these questions upfront makes data easy to query, easy to test, and resilient as systems scale across timezones, devices, and databases.
