# Dates, Times, Time Zones, and Round-Trip Precision

## 1. Why Is Storing Time a Correctness Problem?

A payment event occurs at **10:15:30.123456789 on November 29, 2026** in Vietnam, in the <code>Asia/Ho_Chi_Minh</code> time zone (UTC+07:00). The event can be represented in several ways:

~~~text
Local time:     2026-11-29T10:15:30.123456789+07:00
UTC Instant:    2026-11-29T03:15:30.123456789Z
Stored to ms:   2026-11-29T03:15:30.123Z
~~~

The first two lines refer to **the exact same instant in time**, displayed differently. The last line has **lost sub-millisecond precision**. Successfully persisting a time field does not automatically guarantee all three properties: preserving the same instant, preserving the original time zone, and preserving precision.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses four NoSQL families: document via MongoDB, key-value via Redis, wide-column via Cassandra, and graph via Neo4j. This lesson belongs to the **Data Representation** chapter and focuses on choosing temporal types, serializing through drivers, and verifying read-back results in each technology.

After this lesson, learners should be able to:

1. Distinguish absolute instants, local dates/times, time zones, offsets, and durations.
2. Choose the right <code>java.time</code> type, API format, and storage type for MongoDB, Redis, Cassandra, and Neo4j.
3. Explain what temporal information is lost when converting nanoseconds → milliseconds or dropping zone IDs.
4. Write accurate time-range and business-date queries in regions with DST.
5. Distinguish business expiration timestamps from background TTL/cleanup deletion.
6. Design unit tests and integration tests with exact round-trip expectations.

The core question is: **After writing a value to a datastore and reading it back, what do we still know for certain?**

## 2. Determine Business Meaning Before Choosing a Type

Not every field named <code>time</code> or <code>date</code> represents a point on the UTC timeline.

| Meaning | Example | Java Type | Is It an Instant? |
|---|---|---|---|
| Event that occurred | When was the order confirmed? | <code>Instant</code> | Yes |
| Calendar date | Birth date, branch accounting date | <code>LocalDate</code> | No |
| Time of day | Store opens at 09:00 | <code>LocalTime</code> | No |
| Local date and time | Meeting on 12/01 at 09:00 | <code>LocalDateTime</code> | Not without a zone/offset |
| Date/time with UTC offset | <code>2026-11-29T10:15:30+07:00</code> | <code>OffsetDateTime</code> | Can determine an instant |
| Date/time in a zone | "09:00 in America/New_York" | <code>ZonedDateTime</code>, <code>ZoneId</code> | Yes after resolving DST |
| Fixed duration | Cache for 30 minutes | <code>Duration</code> | No |
| Calendar interval | Bill again after one month | <code>Period</code> | No |

### 2.1. `Instant` Does Not Carry a Source Time Zone

<code>Instant</code> uniquely identifies a point on the UTC timeline. To display it in a specific region, you must apply a <code>ZoneId</code>.

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant instant = Instant.parse(
        "2026-11-29T03:15:30.123456789Z");

ZonedDateTime vietnamTime =
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(vietnamTime);
// 2026-11-29T10:15:30.123456789+07:00[Asia/Ho_Chi_Minh]
~~~

From a lone <code>Instant</code> value, you cannot tell whether the user was originally in Hanoi, Bangkok, or another zone sharing the same offset. If you need to reconstruct the exact zone the user selected, you must store <code>sourceZoneId</code> alongside it.

### 2.2. Zone ID and Offset Are Not Interchangeable

<code>+07:00</code> is a **UTC offset** at a specific moment. <code>Asia/Ho_Chi_Minh</code> is an **IANA zone name** containing historical and current time-zone rules. Similarly, <code>America/New_York</code> may use <code>-05:00</code> or <code>-04:00</code> depending on the date.

If you need to repeat a job at 09:00 local time every day, store **local time + zone ID** and DST resolution rules. If you only need to record an event that already happened, use <code>Instant</code> as the primary data.

### 2.3. Designing a Clear Contract

Example of an order event model:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

record OrderEvent(
        String eventId,
        String orderId,
        Instant occurredAt,
        Instant receivedAt,
        LocalDate businessDate,
        String sourceZoneId
) {
    OrderEvent {
        if (eventId == null || orderId == null
                || occurredAt == null || receivedAt == null
                || businessDate == null) {
            throw new IllegalArgumentException("Missing required field");
        }
        if (sourceZoneId != null) {
            ZoneId.of(sourceZoneId); // Validate IANA zone name.
        }
    }
}
~~~

<code>occurredAt</code> is when the event happened at the source; <code>receivedAt</code> is when the system received it. The two can differ due to network latency, queues, and source clock skew. <code>businessDate</code> may be computed in a business time zone other than UTC. Avoid undocumented <code>timestamp</code> fields whose unit, zone, and precision are unspecified.

## 3. `java.time` and Principles for Generating Timestamps

### 3.1. `Clock` Enables Testability

Obtain time from a <code>Clock</code> injected via constructor instead of calling <code>Instant.now()</code> everywhere:

~~~java
import java.time.Clock;
import java.time.Instant;

final class EventTimeProvider {
    private final Clock clock;

    EventTimeProvider(Clock clock) {
        this.clock = clock;
    }

    Instant now() {
        return Instant.now(clock);
    }
}
~~~

Production can use <code>Clock.systemUTC()</code>; tests use <code>Clock.fixed(...)</code> to reproduce exact timestamps. Components participating in the same business operation can receive a shared timestamp when consistency is required.

### 3.2. Use the Right Kind of Clock

<code>Instant</code> from the system wall clock serves business timestamps, logging, or audit records. Measuring the duration of an operation within a single process should use a monotonic clock such as <code>System.nanoTime()</code> so it is unaffected by wall-clock adjustments.

Never subtract timestamps from two independent nodes and assume the difference is accurate latency, because clock skew and NTP adjustments can distort the result.

### 3.3. Machine Default Time Zone Is a Source of Bugs

Never parse a string like <code>2026-11-29 10:15:30</code> and apply the machine's default time zone unless the input contract explicitly states it. Such input lacks an offset and will resolve to two different instants on machines running UTC versus `Asia/Ho_Chi_Minh`. Instant inputs should include <code>Z</code> or an offset per an explicit contract.

## 4. Resolution and Precision Loss Across Round-Trips

<code>Instant</code> stores seconds and nanoseconds. A datastore may store only milliseconds or seconds. That difference is **representation resolution**.

| Precision Level | Corresponding Nanoseconds | Example |
|---|---:|---|
| Seconds | 1,000,000,000 ns | <code>.000000000</code> |
| Milliseconds | 1,000,000 ns | <code>.123000000</code> |
| Microseconds | 1,000 ns | <code>.123456000</code> |
| Nanoseconds | 1 ns | <code>.123456789</code> |

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant original = Instant.parse(
        "2026-11-29T03:15:30.123456789Z");

long epochMillis = original.toEpochMilli();
Instant restored = Instant.ofEpochMilli(epochMillis);

System.out.println(original);
// 2026-11-29T03:15:30.123456789Z

System.out.println(restored);
// 2026-11-29T03:15:30.123Z

System.out.println(
        original.truncatedTo(ChronoUnit.MILLIS).equals(restored));
// true
~~~

If a test checks <code>original.equals(restored)</code> after saving in a millisecond-only type, the test will fail even though the adapter preserved all the precision the storage type supports.

### 4.1. Truncation and Rounding

Publish an explicit nano → milli rule: truncate sub-millisecond precision, round per a defined rule, or reject overly precise inputs. Examples use <code>Instant.toEpochMilli()</code> and <code>Instant.ofEpochMilli()</code>; tests should also include timestamps before 1970 to catch bugs with negative timestamps.

Never convert timestamps into <code>double</code> to carry sub-second fractions. Modern epoch nanoseconds exceed the exact integer range of IEEE-754 `double` / JavaScript `Number` (2^53−1). When full nanosecond fidelity is needed, use canonical ISO strings or a seconds + nanos structure.

### 4.2. Epoch Seconds vs. Milliseconds

A numeric timestamp must carry its unit:

~~~java
long occurredAtEpochMillis = original.toEpochMilli();
Instant decoded = Instant.ofEpochMilli(occurredAtEpochMillis);
~~~

<code>toEpochMilli()</code> differs from <code>getEpochSecond()</code> by a factor of 1,000. A field named <code>timestamp: 179592...</code> with no documented unit is an error-prone design. Name it <code>occurredAtEpochMillis</code> or use UTC ISO-8601 with <code>Z</code> for clarity.

## 5. Comparison of Temporal Storage Capabilities

| Storage System | Common Type | Precision | Preserves Source Zone ID Automatically? |
|---|---|---|---|
| MongoDB | BSON Date (signed int64 epoch milliseconds) | Milliseconds | No |
| Redis | Application-serialized string/bytes/hash | Codec-dependent: can retain nanoseconds | Only if explicitly stored |
| Cassandra | CQL <code>timestamp</code> | Milliseconds | No |
| Neo4j | <code>datetime</code> | Can represent nanoseconds | Can keep temporal offset/zone; verify mapper behavior |
| Cassandra <code>date</code> | Calendar date | Day granularity | Not applicable |
| Cassandra <code>time</code> | Time of day | Nanoseconds within day | No |
| Neo4j <code>localdatetime</code> | Date/time without offset/zone | Has nanoseconds | No instant without a zone |

Type precision **does not** mean the host clock actually measures true nanoseconds. Storing nine fractional digits does not prove the source had corresponding physical clock accuracy.

## 6. MongoDB: BSON Date Stores an Instant to Milliseconds

### 6.1. Illustrative Document

~~~javascript
{
  _id: "evt-1001",
  orderId: "ord-501",
  occurredAt: ISODate("2026-11-29T03:15:30.123Z"),
  sourceZoneId: "Asia/Ho_Chi_Minh",
  businessDate: "2026-11-29"
}
~~~

BSON Date holds epoch milliseconds; the UTC/ISO formatting shown by admin tools does not mean the stored value contains a zone ID. The <code>sourceZoneId</code> field is independent metadata. Storing <code>businessDate</code> as a <code>yyyy-MM-dd</code> string is a documented schema choice, not a BSON Date.

MongoDB also has a BSON <code>Timestamp</code> type, primarily used for internal contexts such as replication/oplog. Do not replace BSON Date for business events with BSON Timestamp just because the name contains "timestamp."

### 6.2. Saving and Reading Back in Java

Example with MongoDB Java Sync Driver, using <code>java.util.Date</code> at the adapter boundary (client/collection managed externally):

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Date;

final class MongoEventTimeAdapter {
    private final MongoCollection<Document> events;

    MongoEventTimeAdapter(MongoCollection<Document> events) {
        this.events = events;
    }

    Instant saveAndRead(String eventId, Instant original) {
        events.insertOne(new Document("_id", eventId)
                .append("occurredAt", Date.from(original))
                .append("sourceZoneId", "Asia/Ho_Chi_Minh"));

        Document found = events.find(
                Filters.eq("_id", eventId)).first();

        if (found == null) {
            throw new IllegalStateException("Event not found");
        }
        return found.getDate("occurredAt").toInstant();
    }

    static boolean sameStoredInstant(Instant input, Instant readBack) {
        return input.truncatedTo(ChronoUnit.MILLIS)
                .equals(readBack);
    }
}
~~~

<code>Date.from(original)</code> discards nanoseconds below one millisecond. For the sample <code>.123456789</code>, the valid stored result is <code>.123Z</code>. If a service strictly requires preserving nanoseconds, store an additional canonical representation (such as an ISO string or epoch seconds + nano pair) and define the source of truth, sort keys, indexes, and synchronization rules between fields.

### 6.3. Querying Boundaries Accurately

Use a half-open interval <code>[startInclusive, endExclusive)</code>:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Filters.lt;

Instant start = Instant.parse("2026-11-29T00:00:00Z");
Instant end = Instant.parse("2026-11-30T00:00:00Z");

var filter = and(
        gte("occurredAt", Date.from(start)),
        lt("occurredAt", Date.from(end))
);
~~~

When filtering/sorting by order, consider indexes on filter/order fields such as <code>orderId</code>, <code>occurredAt</code>, and ID as a tie-breaker. Verify the query plan against real data rather than assuming every time query runs fast with a generic index.

## 7. Redis: Temporal Format Is Determined by the Application Serializer

Redis has no universal instant type like <code>java.time.Instant</code>. Values may be ISO strings, epoch numbers, JSON, or hash fields.

| Codec | Preserves Nanoseconds? | Limitations |
|---|---|---|
| ISO-8601 UTC string, e.g. <code>2026-11-29T03:15:30.123456789Z</code> | Yes | Must parse consistently; never mix formats |
| Epoch milliseconds integer | No | Unit must be clearly documented |
| Pair <code>epochSeconds</code> and <code>nanoAdjustment</code> | Yes | Requires schema/validation |
| JSON view containing timestamp | Per configuration | Can lose precision through JavaScript Number or mappers |

### 7.1. Java with Lettuce: Preserving Nanoseconds via ISO-8601

~~~java
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Instant;

final class RedisEventTimeAdapter {
    private final RedisCommands<String, String> redis;

    RedisEventTimeAdapter(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    void save(String eventId, Instant timestamp) {
        redis.set("event:" + eventId + ":time",
                timestamp.toString());
    }

    Instant find(String eventId) {
        String raw = redis.get("event:" + eventId + ":time");
        return raw == null ? null : Instant.parse(raw);
    }
}
~~~

<code>Instant.toString()</code> and <code>Instant.parse()</code> can round-trip full nanoseconds if the adapter does not truncate the string. Returning <code>null</code> in this example indicates the key does not exist, not that the source of truth lacks the event; if Redis is a cache, handle cache misses explicitly.

### 7.2. Redis TTL Is Not a Value Timestamp

<code>EX</code> specifies TTL in **seconds**, <code>PX</code> in **milliseconds**. Key expiration manages only key lifecycle; it does not replace business fields like <code>occurredAt</code> or <code>expiresAt</code>.

~~~java
redis.setex("cache:event:evt-1001", 60, "cached-view");
~~~

This command sets the key to live for approximately 60 seconds under Redis eviction/expiration policies; it does not represent when the event occurred. Cache entries can also be evicted before TTL depending on memory configuration, so cache misses must be handled independently.

### 7.3. Sorted Set Scores and Timestamps

Redis sorted sets use double-precision scores. Modern epoch milliseconds fit within `double`'s exact integer range, whereas modern epoch nanoseconds do not. When ordering by millisecond score, events sharing the same millisecond require a distinct key/tie-breaker or ordering convention; never assume scores establish global causal order.

## 8. Cassandra: Millisecond Timestamps and Time-Based Partitions

### 8.1. Table Design

Example querying events by customer and UTC day:

~~~sql
CREATE TABLE shop.event_by_customer_day (
    customer_id text,
    day_utc date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((customer_id, day_utc), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

<code>day_utc</code> is a UTC day bucket; <code>occurred_at</code> is an instant at millisecond precision; <code>event_id</code> prevents primary-key collisions when two events share a millisecond. The UUID provides a stable secondary ordering per database comparison, not proof of which event happened first.

If daily partitions still grow too large, adjust bucketing based on actual traffic volume. Also evaluate consistency levels, clustering/query patterns, and TTL where applicable.

### 8.2. Java with Apache Cassandra Java Driver 4.x

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

final class CassandraEventTimeAdapter {
    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement select;

    CassandraEventTimeAdapter(CqlSession session) {
        this.session = session;
        insert = session.prepare(
            "INSERT INTO event_by_customer_day " +
            "(customer_id, day_utc, occurred_at, event_id, event_type) " +
            "VALUES (?, ?, ?, ?, ?)");
        select = session.prepare(
            "SELECT occurred_at FROM event_by_customer_day " +
            "WHERE customer_id = ? AND day_utc = ? " +
            "AND occurred_at = ? AND event_id = ?");
    }

    Instant saveAndRead(
            String customerId, UUID eventId, Instant original) {

        Instant millis = Instant.ofEpochMilli(original.toEpochMilli());
        LocalDate dayUtc = millis.atZone(
                ZoneOffset.UTC).toLocalDate();

        session.execute(insert.bind(
                customerId, dayUtc, millis, eventId, "PAID"));

        Row row = session.execute(select.bind(
                customerId, dayUtc, millis, eventId)).one();

        if (row == null) {
            throw new IllegalStateException("Event not found");
        }
        return row.getInstant("occurred_at");
    }
}
~~~

This assumes <code>CqlSession</code> is already configured for keyspace <code>shop</code>. CQL <code>timestamp</code> supports <code>Instant</code> in Java Driver 4.x, though sub-millisecond parts are not preserved. Normalizing <code>millis</code> before using it in the clustering key ensures queries for the just-written value match the stored representation.

### 8.3. Temporal Types to Distinguish

- <code>date</code> is a calendar date, not a point on the timeline.
- <code>time</code> is time of day with nanosecond resolution, without date or zone.
- <code>timestamp</code> is an instant with millisecond precision.
- <code>timeuuid</code> is a version 1 UUID containing a 100-ns time component, yet it guarantees neither true 100-ns clock accuracy nor global ordering.
- <code>duration</code> contains calendar components such as months/days plus nanoseconds; never mechanically convert "one month" into a fixed number of milliseconds.

Cassandra TTL is specified in seconds; TTL expiration involves tombstones and compaction under a distributed storage model, and does not mean physical deletion occurs at an exact business deadline.

## 9. Neo4j: `datetime` Holds an Instant, `localdatetime` Has No Zone

Neo4j provides temporal types including <code>date</code>, <code>time</code>, <code>datetime</code>, <code>localtime</code>, and <code>localdatetime</code>.

~~~cypher
CREATE (e:OrderEvent {
    id: "evt-1001",
    occurredAt: datetime("2026-11-29T10:15:30.123456789+07:00"),
    sourceZoneId: "Asia/Ho_Chi_Minh"
})
~~~

<code>datetime</code> in this example contains a date/time with offset and nanoseconds; <code>sourceZoneId</code> is separate metadata for reconstructing the zone used by the source system. <code>localdatetime</code> lacks offset/zone and cannot be converted into a unique instant without supplying zone rules.

### 9.1. Java with the Neo4j Java Driver

~~~java
import org.neo4j.driver.Session;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.Map;

final class Neo4jEventTimeAdapter {
    private final Session session;

    Neo4jEventTimeAdapter(Session session) {
        this.session = session;
    }

    Instant saveAndRead(String id, Instant original) {
        ZonedDateTime value = original.atZone(ZoneOffset.UTC);

        ZonedDateTime readBack = session.executeWrite(tx -> {
            var result = tx.run(
                "MERGE (e:OrderEvent {id: $id}) " +
                "SET e.occurredAt = $occurredAt " +
                "RETURN e.occurredAt AS occurredAt",
                Map.of("id", id, "occurredAt", value));
            return result.single().get("occurredAt")
                    .asZonedDateTime();
        });

        return readBack.toInstant();
    }
}
~~~

The adapter uses UTC <code>ZonedDateTime</code> to bind the Neo4j <code>datetime</code> property. This allows round-trip testing with full nanoseconds without passing through epoch milliseconds. When the original zone name must be preserved, compare the zone ID separately rather than checking <code>toInstant()</code> alone.

Managed transaction callbacks may be retried by the driver in certain failure scenarios. Place only safe database operations inside the callback; avoid non-idempotent external side effects such as sending emails or charging payments.

### 9.2. Querying by Time Range

~~~cypher
MATCH (e:OrderEvent)
WHERE e.occurredAt >= $startInclusive
  AND e.occurredAt < $endExclusive
RETURN e.id AS id, e.occurredAt AS occurredAt
ORDER BY occurredAt, id
LIMIT $limit
~~~

Start/end parameters must be bound with matching temporal types, such as UTC <code>ZonedDateTime</code>. For large datasets, verify indexes and execution plans. Never mix <code>datetime</code> and <code>localdatetime</code> without defining explicit conversion rules.

## 10. APIs and JSON Are Part of the Round-Trip

When an intermediate API serializes <code>Instant</code> to JSON and another consumer parses it back, precision loss can occur before data ever reaches the database.

### 10.1. Recommended API Contract

~~~json
{
  "eventId": "evt-1001",
  "occurredAt": "2026-11-29T03:15:30.123456789Z",
  "sourceZoneId": "Asia/Ho_Chi_Minh",
  "businessDate": "2026-11-29"
}
~~~

With an ISO-8601 string ending in <code>Z</code>, <code>occurredAt</code> is a UTC instant; <code>sourceZoneId</code> retains original zone information; <code>businessDate</code> is the business calendar date. If sending numeric epochs, include the unit in the field name, such as <code>occurredAtEpochMillis</code>.

### 10.2. Jackson and the Java Time Module

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

Ensure the <code>jackson-datatype-jsr310</code> dependency matches the project's Jackson version. Serializer configuration must still be paired with tests verifying inputs with <code>Z</code> or offsets, fractional-second preservation across round-trips, and that the application does not apply the machine's default time zone.

### 10.3. Same Instant, Different Strings

~~~text
2026-11-29T03:15:30Z
2026-11-29T10:15:30+07:00
2026-11-28T22:15:30-05:00
~~~

All three values represent the exact same instant. Never compare raw strings to check for "the same moment in time"—parse them into <code>Instant</code> first. If the application needs to preserve how the user originally entered the time, store the offset, zone ID, or raw input string separately per system rules.

## 11. DST: Local Times That Do Not Exist or Occur Twice

Regions observing Daylight Saving Time can produce local clock times that are invalid or ambiguous. In <code>America/New_York</code> in 2026:

- <code>2026-03-08T02:30</code> does not exist, because clocks spring forward from 02:00 to 03:00.
- <code>2026-11-01T01:30</code> occurs twice, when clocks fall back from 02:00 to 01:00.

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");

LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);
List<ZoneOffset> gapOffsets =
        zone.getRules().getValidOffsets(gap);
System.out.println(gapOffsets.size()); // 0

LocalDateTime overlap = LocalDateTime.of(2026, 11, 1, 1, 30);
List<ZoneOffset> overlapOffsets =
        zone.getRules().getValidOffsets(overlap);
System.out.println(overlapOffsets.size()); // 2
~~~

A meeting scheduled for "01:30 on Nov 1 in New York" must specify whether it means the first or second occurrence; "02:30 on Mar 8" requires a policy for nonexistent times. The default behavior of <code>LocalDateTime.atZone()</code> does not substitute for a business decision.

### 11.1. Zone-Based Recurring Schedules Differ from 24-Hour Durations

A schedule of "09:00 every day in New York" should store <code>LocalTime</code> + <code>ZoneId</code> + recurrence rules. Never compute the next run by always adding <code>Duration.ofHours(24)</code> to the previous instant, because DST transition days can be 23 or 25 hours long. If national time-zone policies change, future rules can be updated in the time-zone database.

## 12. Computing Business-Date Intervals in UTC

A user asking for "events on Nov 29 in Vietnam" does not mean Nov 29 in UTC. Compute the exact interval:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate businessDate = LocalDate.of(2026, 11, 29);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant startInclusive =
        businessDate.atStartOfDay(zone).toInstant();
Instant endExclusive =
        businessDate.plusDays(1).atStartOfDay(zone).toInstant();

System.out.println(startInclusive);
// 2026-11-28T17:00:00Z
System.out.println(endExclusive);
// 2026-11-29T17:00:00Z
~~~

Query condition:

~~~text
occurredAt >= startInclusive
AND occurredAt < endExclusive
~~~

A half-open interval avoids double-counting events occurring exactly at 00:00 of the next day. In DST zones, **never** assume <code>endExclusive = startInclusive + 24 hours</code>; in New York, 2026-03-08 is 23 hours long and 2026-11-01 is 25 hours long.

### 12.1. Applying This to Each Datastore

| Datastore | Approach | Notes |
|---|---|---|
| MongoDB | <code>$gte</code>/<code>$lt</code> on BSON Date | Millisecond limit; index for filter/sort |
| Redis | Filter timestamps stored in values or sorted-set scores | Key TTL is not a date filter |
| Cassandra | Query relevant partitions/buckets, then filter clustering column | One local day can span two UTC day partitions |
| Neo4j | Query <code>datetime</code> with temporally typed start/end parameters | Keep on the same timeline; do not confuse with `localdatetime` |

If Cassandra partitions by <code>day_utc</code>, one day in Vietnam spans two UTC days. The application must query both partitions and merge in order, or maintain a read model partitioned by <code>businessDate</code> if workload justifies it.

## 13. Timestamps Alone Do Not Guarantee Causal Ordering

Two events can occur within the same millisecond. An earlier event can arrive at the service later; two nodes can experience clock skew. Therefore, <code>ORDER BY occurredAt</code> alone does not guarantee global event order.

Additional mechanisms depending on requirements:

1. **Per-aggregate sequence/version**, such as an order version incrementing from 1 to 2.
2. **ID tie-breaker** for deterministic pagination when timestamps collide, without assuming an arbitrary ID reflects real-world order.
3. **Event log offset/position** if the event broker provides ordering guarantees.
4. **Logical clocks or coordination protocols** when causal relationships must be inferred.
5. **Clock-skew monitoring** to detect unreliable time sources.

In Cassandra, millisecond timestamps paired with <code>event_id</code> prevent primary-key collisions. In MongoDB and Neo4j, `ORDER BY` can pair <code>occurredAt, id</code> for stable results. This establishes a deterministic technical query order, not proof that "event A happened before B" in the real world.

## 14. `expiresAt` and TTL Are Two Different Contracts

Consider a verification code valid until <code>expiresAt</code>. Three distinct milestones must be separated:

1. **Business expiration:** from what moment must it no longer be accepted?
2. **Absence from queries:** do queries filter expired items accurately?
3. **Physical deletion:** when does TTL/background cleanup remove the data?

| Datastore | Cleanup Mechanism | Limitations |
|---|---|---|
| MongoDB | TTL index and background deletion thread | Never assume deletion occurs at the exact expiration millisecond |
| Redis | Key expiration, plus potential memory eviction | A cache miss does not prove the business event never occurred |
| Cassandra | TTL in seconds; tombstones and compaction | Physical cleanup may happen after TTL expires |
| Neo4j | Cleanup job/query or system-specific mechanism | No built-in automatic TTL across arbitrary nodes/relationships |

Business logic must check expiration explicitly:

~~~java
import java.time.Clock;
import java.time.Instant;

boolean isExpired(Instant expiresAt, Clock clock) {
    return !Instant.now(clock).isBefore(expiresAt);
}
~~~

Once <code>now >= expiresAt</code>, the system must reject per business contract even if the record has not yet been purged. Use TTL for retention/resource management, and use <code>expiresAt</code> to evaluate validity.

If a rule says "expires at the end of the local day," convert <code>LocalDate</code> + <code>ZoneId</code> to the end-of-day instant. If a rule says "valid for 30 more minutes," use <code>Duration</code>; never add durations ambiguously to local date-times.

## 15. Migrating Legacy Temporal Data

| Legacy Data | Risk | Mitigation |
|---|---|---|
| <code>"2026-11-29 10:15:30"</code> without offset | Unknown whether UTC or local time | Verify source/time zone before converting |
| Numeric epoch without unit | Confusing seconds and milliseconds | Check producer schema/docs and test samples |
| BSON Date converted to `LocalDateTime` | May be reinterpreted in machine default time zone | Convert to `Instant` first |
| Millisecond timestamp converted to nanoseconds | Cannot recover lost precision | Mark source precision; do not fabricate precision |
| Recurring schedule with only UTC instant | Lost local time / zone intent | Find source metadata or flag uncertain cases |
| <code>expiresAt</code> and TTL conflated | Alters validity rules | Separate validity checks from retention |

Migration workflow:

1. Inventory types, units, precision, and time zones of legacy producers.
2. Verify samples around midnight rollovers, DST transitions, pre-1970 dates, and leap days.
3. Write pure conversion functions and test invalid/ambiguous inputs; never default to UTC when source zone is missing.
4. Deploy compatible schema additions and run resumable batch backfills.
5. Reconcile round-trips, interval counts, and edge cases.
6. Cut over write/read paths with monitoring; preserve rollback capability until all consumers support the new format.

When the source zone cannot be confirmed, an "unknown" state is usually safer than fabricating a plausible-looking instant.

## 16. Round-Trip Unit and Integration Tests

### 16.1. Testing Epoch Millisecond Conversion

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import org.junit.jupiter.api.Test;

class InstantRoundTripTest {
    @Test
    void epochMillisLosesSubMillisecondPrecision() {
        Instant original = Instant.parse(
                "2026-11-29T03:15:30.123456789Z");
        Instant restored =
                Instant.ofEpochMilli(original.toEpochMilli());

        assertEquals(
                original.truncatedTo(ChronoUnit.MILLIS),
                restored);
    }

    @Test
    void isoStringRetainsNanoseconds() {
        Instant original = Instant.parse(
                "2026-11-29T03:15:30.123456789Z");

        assertEquals(original, Instant.parse(original.toString()));
    }
}
~~~

These are Java-only tests and do not prove driver persistence/deserialization. Run matching test cases against real datastores to verify BSON, CQL, Redis codecs, and Neo4j temporal types.

### 16.2. Testing Business Dates

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import org.junit.jupiter.api.Test;

class BusinessDateTest {
    @Test
    void eventAtUtcEveningIsNextDayInVietnam() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T17:15:30Z"),
                ZoneId.of("UTC"));

        LocalDate businessDate = Instant.now(clock)
                .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                .toLocalDate();

        assertEquals(LocalDate.of(2026, 11, 29), businessDate);
    }
}
~~~

### 16.3. Datastore Test Matrix

| Test | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Write <code>.123456789</code> | Expect <code>.123</code> with BSON Date | ISO string can retain full nanos | <code>timestamp</code> retains <code>.123</code> | <code>datetime</code> can retain nanos |
| Same instant, different offsets | Compare epoch milliseconds | Normalize to <code>Instant</code> in codec | Compare UTC millis | Compare <code>toInstant()</code> |
| Business date boundaries | Correct <code>$gte/$lt</code> | Query timestamp/score in matching unit | Query relevant UTC buckets | Bind temporal start/end |
| Two events in same millisecond | Add secondary ID to sort | Explicit member/tie-breaker | Clustering includes event ID | `ORDER BY` includes ID |
| TTL vs. `expiresAt` | Do not assume TTL deletes instantaneously | Do not assume key presence implies validity | Second-level TTL and tombstones | Separate cleanup |
| Malformed data | Explicit mapping failure | Explicit parse failure | Explicit type/bind failure | Explicit temporal type mismatch failure |

Additional test cases: epoch 0, pre-1970, leap days, non-zero nanoseconds, 23/25-hour DST days, skipped/repeated local times under DST, JSON serialization, and clock skew. Use Testcontainers or equivalent integration environments against real databases, recording driver/server versions and system time-zone settings.

**Round-trip evidence** should capture: Java input, stored representation, read-back representation, expected precision, preserved/lost zone ID, and assertion result. Logging "insert success" alone never proves temporal correctness.

## 17. Capstone Lab: Order Timeline Service

A Java service receives order events, writes the authoritative record to MongoDB, caches views in Redis, projects daily activity into Cassandra, and records event relationships in Neo4j.

Shared contract:

~~~text
eventId          String/UUID  — unique ID
orderId          String       — order ID
occurredAt       Instant      — event time on the UTC timeline
receivedAt       Instant      — time received by the service
sourceZoneId     IANA ZoneId  — source region (if present)
businessDate     LocalDate    — business date in the chosen zone
sequenceNumber   long         — per-aggregate order, if needed
expiresAt        Instant      — expiration instant, if applicable
~~~

| Store | Recommended Representation | Round-Trip Rule |
|---|---|---|
| Primary MongoDB | BSON Date + `sourceZoneId` | Sub-millisecond nanos lost; must be documented |
| Redis cache | UTC ISO string + separate TTL | Retains nanos if codec does not truncate |
| Cassandra projection | CQL timestamp, `day_utc` partition, and `event_id` | Milliseconds; ID prevents key collisions |
| Neo4j relation/event | `datetime` + zone metadata if needed | Compare `Instant` and check zone separately |

### Lab Requirements

1. Construct <code>Instant.parse("2026-11-29T03:15:30.123456789Z")</code> in Java.
2. Write and read MongoDB BSON Date: assert against <code>.123Z</code>.
3. Write and read Redis ISO string: assert against full nanosecond instant.
4. Write and read Cassandra <code>timestamp</code>: assert millisecond value and verify the event ID tie-breaker.
5. Write and read Neo4j <code>datetime</code>: compare <code>toInstant()</code>, and verify zone separately if stored.
6. Compute the Nov 29, 2026 boundary in Vietnam: <code>[2026-11-28T17:00:00Z, 2026-11-29T17:00:00Z)</code>.
7. Compute day lengths in New York across DST transitions, confirming 23-hour and 25-hour days.
8. Create a record whose <code>expiresAt</code> has passed but has not yet been purged; the API must evaluate it as expired.
9. Write a brief ADR specifying units, precision, time zones, and data migration/reconciliation approach.

Pass criteria: tests execute through real drivers with before/after comparison evidence, never confuse local time with an instant, and never rely on TTL to determine business validity.

## 18. Mistakes to Catch Yourself On

| Symptom | Cause | Fix |
|---|---|---|
| Two servers parse the same local datetime into different instants | Relying on default time zone | Require offset/zone from the source |
| BSON Date drops `456789` nanoseconds | BSON Date is millisecond-only | Accept/document loss or store an additional representation |
| Cassandra `timestamp` drops nanoseconds | CQL `timestamp` is millisecond-only | Normalize and test against expected precision |
| Redis score loses epoch nanos | `double` score cannot hold very large integers exactly | Use epoch millis or another representation |
| Neo4j `localdatetime` cannot convert to an instant | Missing zone or offset | Use `datetime` or supply explicit zone |
| Business date is wrong for users in another time zone | Filtering by UTC date | Compute start/end using `LocalDate` + `ZoneId` |
| Daily schedules drift across DST | Adding a fixed 24 hours | Store local schedule and compute next run in the zone |
| Same-millisecond events reorder unstably | Sorting only by timestamp | Add event ID or sequence |
| Expired tokens still accepted after `expiresAt` | Relying on background cleanup | Check `expiresAt` in business logic |
| Migration assumes UTC for offset-less strings | Guessing source zone | Verify or mark unknown |
| Precision lost after intermediate JSON hop | Serializer/mapping converts to number or Date | Test the entire path through codecs and APIs |

## 19. Self-Assessment Questions

1. Does <code>Instant</code> store the zone name <code>Asia/Ho_Chi_Minh</code>? What must you do to reconstruct the user's selected zone?
2. How can two strings <code>10:15+07:00</code> and <code>03:15Z</code> on the same date represent the same instant?
3. Why do MongoDB BSON Date and Cassandra `timestamp` drop nanoseconds below one millisecond?
4. Why can Redis preserve full nanoseconds in a string while a sorted-set score loses precision?
5. How does <code>Neo4j datetime</code> differ from <code>localdatetime</code> in instant semantics?
6. Why is <code>2026-11-01T01:30</code> in New York an ambiguous local time?
7. How do you compute the UTC interval for Nov 29 in Vietnam without assuming the UTC date is the same day?
8. Why can a local day in a DST zone last 23 or 25 hours?
9. Can a timestamp replace a version/sequence number to guarantee causal order?
10. Why does a record still existing in the database not prove it is still valid according to <code>expiresAt</code>?
11. How do you test round-trip integrity across an intermediate JSON serialization step?
12. When legacy data lacks a time zone, should you default to treating it as UTC?

**Expected outcome:** every temporal field is designed with an explicit **meaning**, **unit**, **precision**, **zone/offset**, **query rule**, and **read-back expectation**. Across MongoDB, Redis, Cassandra, and Neo4j, learners know which temporal properties are preserved or lost, and verify them with round-trip tests using real data.
