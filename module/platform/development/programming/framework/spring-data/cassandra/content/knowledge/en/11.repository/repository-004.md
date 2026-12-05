# findById, existsById, and Access Using All Key Components

> **Chapter:** Repository  
> **Technologies:** Spring Data Cassandra, Apache Cassandra, Spring Boot, Java, and CQL.  
> **Focus:** accurately understand what ID means in `CassandraRepository` when a table uses a composite primary key; use `findById` and `existsById` properly; avoid confusing single-row lookup by full primary key with multi-row reads within a partition.

## 1. Why Must IDs Be Understood Through Cassandra's Model?

In Spring Data Cassandra, repositories expose familiar operations like `save`, `findById`, `existsById`, and `deleteById`. Method names resemble repositories in other databases, yet data access still must obey the **partition key** and **clustering columns** Cassandra uses to distribute and order rows.

Suppose an IoT system ingests many events per device. Product has two distinct requirements:

1. **Event details:** open an exact event given device ID, UTC day, event timestamp, and event ID.
2. **Timeline:** view the 50 latest events for a device on a given day, then load older pages.

Both requirements involve the same table, yet they **do not share the same query criteria**. `findById` has a clear meaning for the first requirement: finding one row by **all primary key components**. The second requirement uses the **partition key** to fetch a group of rows within a partition, so it needs a dedicated query method.

In Cassandra, a primary key can be one column or multiple columns. When a primary key has multiple columns, never assume the entity ID is just a single UUID. Likewise, do not use `existsById` to "lock" data before writing: the check result can change immediately after the method returns.

### Learning Outcomes

After this lesson, you will be able to:

- Read the syntax `PRIMARY KEY ((device_id, event_day), event_time, event_id)` accurately.
- Map a composite key to a `@PrimaryKeyClass` class.
- Declare `CassandraRepository<DeviceEvent, DeviceEventKey>` with the right ID type.
- Construct a complete `DeviceEventKey` before calling `findById` or `existsById`.
- Distinguish full-key lookups from partition-key timeline queries.
- Evaluate the impact of consistency, retries, upsert writes, timestamp precision, and race conditions.
- Use `@Query`, `CassandraTemplate`, or `CqlSession` when the access pattern goes beyond finding a single exact row.
- Write tests and handle errors under a distributed data model.

## 2. Query-Driven CQL Table Design

We use `events_by_device_day` as the running example. The DDL below targets a single-node local Cassandra instance:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': '1'
};

CREATE TABLE IF NOT EXISTS telemetry.events_by_device_day (
    device_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    received_at timestamp,
    PRIMARY KEY ((device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

`SimpleStrategy` with replication factor 1 is suitable only for learning examples. Multi-node/multi-datacenter clusters typically use `NetworkTopologyStrategy` with appropriate replica counts per datacenter; always evaluate against real infrastructure.

Reading the key:

| Component | Role in Cassandra | Meaning |
| --- | --- | --- |
| `device_id` | Partition key, first component | Device identifier |
| `event_day` | Partition key, second component | UTC day bucket |
| `event_time` | First clustering column, `DESC` | Orders newest first inside the partition |
| `event_id` | Second clustering column, `ASC` | Distinguishes events sharing the same timestamp |
| `event_type`, `payload`, `received_at` | Regular columns | Application data |

The pair `(device_id, event_day)` sits **inside double parentheses** in the `PRIMARY KEY` clause because it is a **composite partition key**. The two columns `event_time` and `event_id` complete the **primary key of each row**.

Visual model:

~~~text
Partition (device A, day 2026-11-25)
    10:05:00 / event 3333...  -> BATTERY_LOW
    09:30:00 / event 2222...  -> TEMPERATURE
    08:00:00 / event 1111...  -> TEMPERATURE

Partition (device A, day 2026-11-24)
    23:59:00 / event 4444...  -> TEMPERATURE

Partition (device B, day 2026-11-25)
    10:20:00 / event 5555...  -> DISCONNECTED
~~~

In this example, to pinpoint **one exact row** for device A on the 25th, we need both `event_time` and `event_id`. To read **multiple rows** for device A on the 25th, we only need to identify the partition via `device_id` and `event_day`, then apply time bounds or `LIMIT`.

## 3. Full Key, Partition Key, and Clustering Key Are Distinct

Three terms should be used consistently:

- **Partition key:** the columns that determine where data is distributed. In this table, `device_id + event_day`.
- **Clustering key/columns:** the columns that sort rows **within a partition** and distinguish rows inside the same partition. In this table, `event_time + event_id`.
- **Full primary key:** includes **all** partition key and clustering columns. In this table, it has four components.

CQL to find one exact row:

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
  AND event_time = '2026-11-25T09:30:00Z'
  AND event_id = 22222222-2222-4222-8222-222222222222;
~~~

CQL to read a partition timeline:

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

CQL to read a clustering time range within one partition:

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
  AND event_time >= '2026-11-25T08:00:00Z'
  AND event_time <  '2026-11-25T10:00:00Z'
LIMIT 50;
~~~

**Common mistake:** if you only have `event_id`, this table is **not** designed to search efficiently cluster-wide by that ID alone. `event_id` is the second clustering column, sitting behind both the partition key and `event_time`. Looking up by `event_id` alone requires a separate read model if the business frequently needs it.

## 4. Mapping Composite Primary Keys with Spring Data Cassandra

Use `@PrimaryKeyClass` and `@PrimaryKeyColumn` to map the four key components into a single Java ID type.

**`DeviceEventKey.java`**

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class DeviceEventKey implements Serializable {

    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "device_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "event_time", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID eventId;

    public DeviceEventKey() { }

    public DeviceEventKey(UUID deviceId, LocalDate eventDay,
                          Instant eventTime, UUID eventId) {
        this.deviceId = deviceId;
        this.eventDay = eventDay;
        this.eventTime = eventTime;
        this.eventId = eventId;
    }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { this.deviceId = value; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { this.eventDay = value; }

    public Instant getEventTime() { return eventTime; }
    public void setEventTime(Instant value) { this.eventTime = value; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { this.eventId = value; }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof DeviceEventKey that)) {
            return false;
        }
        return Objects.equals(deviceId, that.deviceId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(eventTime, that.eventTime)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(deviceId, eventDay, eventTime, eventId);
    }
}
~~~

**Annotation breakdown:**

- `@PrimaryKeyClass` marks a type used to represent a **composite primary key**.
- `PrimaryKeyType.PARTITIONED` designates partition key columns.
- `PrimaryKeyType.CLUSTERED` designates clustering columns.
- `ordinal` defines the key component order within each group and mapping.
- `Ordering.DESCENDING/ASCENDING` matches `CLUSTERING ORDER BY` on the table.
- `equals` and `hashCode` compare ID objects by **value**, avoiding reliance on Java object identity.

`UUID`, `LocalDate`, and `Instant` are mapped to `uuid`, `date`, and `timestamp` respectively via the corresponding converter/driver mechanisms. Always verify that the actual schema matches these types, especially if the project defines custom converters.

In Cassandra, primary key fields must not be null. Never pass a `DeviceEventKey` with `eventTime = null` hoping the repository will interpret it as "query all events for the day". That violates the contract of `findById`.

## 5. Mapping the Entity with a Composite Key

**`DeviceEvent.java`**

~~~java
import java.time.Instant;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {

    @PrimaryKey
    private DeviceEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    @Column("received_at")
    private Instant receivedAt;

    public DeviceEvent() { }

    public DeviceEvent(DeviceEventKey key, String eventType,
                       String payload, Instant receivedAt) {
        this.key = key;
        this.eventType = eventType;
        this.payload = payload;
        this.receivedAt = receivedAt;
    }

    public DeviceEventKey getKey() { return key; }
    public void setKey(DeviceEventKey value) { this.key = value; }

    public String getEventType() { return eventType; }
    public void setEventType(String value) { this.eventType = value; }

    public String getPayload() { return payload; }
    public void setPayload(String value) { this.payload = value; }

    public Instant getReceivedAt() { return receivedAt; }
    public void setReceivedAt(Instant value) { this.receivedAt = value; }
}
~~~

In this case, `@PrimaryKey` is placed on the `key` field of **type `DeviceEventKey`**, rather than annotating `eventId` as a standalone `@Id`.

The entity describes `events_by_device_day`. The `telemetry` keyspace can be set in Spring Boot configuration:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: telemetry
    schema-action: none
~~~

The datacenter name must match the running Cassandra cluster; `datacenter1` is only an example. `schema-action: none` keeps schema management in a dedicated migration workflow; create the keyspace/table before using the repository.

## 6. Declaring CassandraRepository with the Correct ID Type

**`DeviceEventRepository.java`**

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {
}
~~~

The first generic parameter is the **entity**; the second is the **actual ID type**. Because `DeviceEvent` uses a composite key, the repository's ID must be `DeviceEventKey`.

Common inherited operations:

| API | Parameter | Result | Meaning |
| --- | --- | --- | --- |
| `save(event)` | `DeviceEvent` with full key | Entity after save | Writes data by primary key |
| `findById(key)` | Full `DeviceEventKey` | `Optional<DeviceEvent>` | Finds one exact row by key |
| `existsById(key)` | Full `DeviceEventKey` | `boolean` | Checks whether a row is currently visible to the query |
| `deleteById(key)` | Full `DeviceEventKey` | `void` | Writes a delete for the row by key, subject to tombstone semantics |
| `findAll()` | No key criteria | Collection of entities | Avoid on large tables; unsuitable for history APIs |

`findById` and `existsById` do not infer a different key from fields inside the entity. They operate on the ID type defined in the mapping. Passing a lone `eventId` will neither compile against the method signature nor provide enough key components for this table.

**Do not use `findAll()` to implement "the 100 latest device events".** It lacks a partition key and easily leads to costly or invalid queries. Pagination in Cassandra must start from an access pattern with an explicit partition key.

## 7. Calling findById with All Four Key Components

Suppose the application needs to open event details:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

UUID deviceId = UUID.fromString(
    "11111111-1111-4111-8111-111111111111");
UUID eventId = UUID.fromString(
    "22222222-2222-4222-8222-222222222222");

LocalDate day = LocalDate.parse("2026-11-25");
Instant time = Instant.parse("2026-11-25T09:30:00Z");

DeviceEventKey key =
    new DeviceEventKey(deviceId, day, time, eventId);

Optional<DeviceEvent> found = repository.findById(key);
~~~

To read properties:

~~~java
DeviceEvent event = repository.findById(key)
    .orElseThrow(() -> new IllegalArgumentException(
        "Event not found for the given key"));

String type = event.getEventType();
String payload = event.getPayload();
~~~

Semantically, this operation corresponds to `SELECT ... WHERE device_id = ? AND event_day = ? AND event_time = ? AND event_id = ?`. Cassandra has the full partition key for routing and then pinpoints the row via the clustering columns.

### Why Is event_day Required in the ID Despite Having event_time?

`event_day` is **a stored partition key component**, not optional context you can omit when calling the repository. Even though the application can derive it from `event_time`, it must still **populate** that value on the key object.

Deriving the UTC day from `event_time` must be consistent across both write and read paths. For example:

~~~java
LocalDate dayUtc = LocalDate.ofInstant(
    Instant.parse("2026-11-25T23:30:00Z"),
    java.time.ZoneOffset.UTC);
~~~

If a read request computes the bucket in a local timezone while ingestion writes in UTC, `findById` may return `Optional.empty()` even though the event exists in another bucket.

### Why Is event_id Not Enough?

In the model under consideration, `event_id` distinguishes rows sharing the same timestamp. It is **not** the partition key. If Product wants to "look up an event system-wide by eventId", you need a lookup table such as `event_location_by_id` keyed by `event_id` as the partition key, or another verified access pattern. You cannot force `findById` to execute a cluster-wide scan to locate a row using only `event_id`.

## 8. Normalizing Timestamps When Building Keys

Cassandra `timestamp` stores time at **millisecond** resolution. Java's `Instant` supports nanoseconds. If ingestion writes an `Instant` with nanoseconds and an API later reconstructs the key from an unnormalized value, the application may think two timestamps differ even though the stored value was truncated to milliseconds.

Normalize right at the ingest boundary:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.Objects;
import java.util.UUID;

public final class EventKeys {
    private EventKeys() { }

    public static DeviceEventKey fromOccurredAt(
            UUID deviceId, Instant occurredAt, UUID eventId) {

        Objects.requireNonNull(deviceId, "deviceId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(eventId, "eventId");

        Instant canonicalTime =
            occurredAt.truncatedTo(ChronoUnit.MILLIS);
        LocalDate utcDay =
            LocalDate.ofInstant(canonicalTime, ZoneOffset.UTC);

        return new DeviceEventKey(
            deviceId, utcDay, canonicalTime, eventId);
    }
}
~~~

Both writers and readers share the same normalization rule. If an API accepts timestamps from clients, define a clear policy: **require already-normalized timestamps**, or normalize in one place and return the canonical timestamp to the client upon event creation.

Avoid this mismatch:

~~~text
Ingest:
  occurredAt = 2026-11-25T09:30:00.123456789Z
  CQL stores at millisecond precision

Read:
  eventTime = 2026-11-25T09:30:00.123456789Z
  does not match the row's canonical timestamp
~~~

Furthermore, two distinct events within the same millisecond are still distinguished by `event_id`. This ID must be **stable across retries**; never generate a fresh UUID each time a client retries the same event.

## 9. What Question Does existsById Answer?

`existsById(key)` only answers: for the **full key being queried**, did the check query at that moment and under that consistency level observe the row?

~~~java
DeviceEventKey key = EventKeys.fromOccurredAt(
    deviceId,
    Instant.parse("2026-11-25T09:30:00Z"),
    eventId);

boolean found = repository.existsById(key);

if (found) {
    // Example: the UI can enable a link to event details.
}
~~~

What it does **not** guarantee:

- It does not check "does this eventId already exist in any partition?" if you only have `eventId`.
- It does not lock the row for an exclusive subsequent write.
- It does not guarantee the result remains true after the method returns.
- It does not guarantee reading the latest record if consistency/read topology does not meet freshness requirements.
- It does not check whether data has been synchronized to other projection tables.
- It does not turn "event exists" into "user is authorized to read the event".

**Never call `existsById` followed by `findById` in the same request just to avoid handling Optional.** That makes an extra database round trip and introduces a race between the two reads. If you need the entity, call `findById` directly and handle the `Optional`.

## 10. Do Not Use existsById as a Deduplication Mechanism

This is a common anti-pattern:

~~~java
if (!repository.existsById(key)) {
    repository.save(new DeviceEvent(
        key, "TEMPERATURE", "{\"celsius\":25.5}", Instant.now()));
}
~~~

Suppose two workers process the same event concurrently:

~~~text
Worker A: existsById(key) -> false
Worker B: existsById(key) -> false
Worker A: save(key)
Worker B: save(key)
~~~

Result: both workers can write, even though both "checked first". This is a **check-then-act race condition**. `existsById` provides neither isolation nor compare-and-swap.

In Cassandra, ordinary writes with the same primary key are **upserts**: if the row already exists, written columns can be updated per Cassandra semantics. For event streams, a simpler pattern is usually **designing stable keys and idempotent retries**, rather than issuing an `existsById` read for every event.

If business logic strictly requires "**create only if not exists**", evaluate a **lightweight transaction (LWT)** in CQL:

~~~sql
INSERT INTO telemetry.events_by_device_day (
    device_id, event_day, event_time, event_id,
    event_type, payload, received_at
) VALUES (
    11111111-1111-4111-8111-111111111111,
    '2026-11-25',
    '2026-11-25T09:30:00Z',
    22222222-2222-4222-8222-222222222222,
    'TEMPERATURE',
    '{"celsius": 25.5}',
    '2026-11-25T09:30:01Z'
) IF NOT EXISTS;
~~~

LWT uses a consensus mechanism for the condition, incurring higher latency and load than regular writes. Verify the condition scope and check the statement's applied result. Do not enable LWT by default across all IoT ingestion out of habit with "INSERT if not exists"; use it only when the business contract truly requires it.

When using the Java Driver:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;

ResultSet result = session.execute(
    "INSERT INTO telemetry.events_by_device_day "
  + "(device_id, event_day, event_time, event_id, "
  + " event_type, payload, received_at) "
  + "VALUES ("
  + "11111111-1111-4111-8111-111111111111, "
  + "'2026-11-25', '2026-11-25T09:30:00Z', "
  + "22222222-2222-4222-8222-222222222222, "
  + "'TEMPERATURE', '{\"celsius\":25.5}', "
  + "'2026-11-25T09:30:01Z') IF NOT EXISTS");

boolean applied =
    result.one().getBoolean("[applied]");
~~~

This snippet illustrates reading `[applied]` for a fixed statement. In real code, use prepared/bound statements for dynamic values, handle unapplied outcomes, and define LWT retry rules. `[applied] = false` indicates the condition was not satisfied; it does not mean the request failed technically.

## 11. Querying by Partition Key: Use a Dedicated Method

The query "50 latest events in a day" **must not** use `findById` because you do not yet know the `event_time` and `event_id` of those 50 rows. Declare an appropriate query instead.

**Extended `DeviceEventRepository.java`:**

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Query("SELECT * FROM events_by_device_day "
         + "WHERE device_id = ?0 AND event_day = ?1")
    Slice<DeviceEvent> findDayEvents(
        UUID deviceId, LocalDate day, Pageable pageable);
}
~~~

Using `@Query` makes the CQL explicit; `Pageable` is a special Spring Data parameter, not a CQL column. This query provides the **full partition key**; newest-first ordering comes from `CLUSTERING ORDER BY` on the table.

Fetching the first page:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<DeviceEvent> first =
    repository.findDayEvents(deviceId, day,
                             CassandraPageRequest.first(50));

for (DeviceEvent event : first.getContent()) {
    // Display the event, or map to an API DTO.
}

if (first.hasNext()) {
    Slice<DeviceEvent> next =
        repository.findDayEvents(
            deviceId, day, first.nextPageable());
}
~~~

Cassandra uses **paging state**, not SQL offsets. `Slice` is convenient for UIs because it does not force a count query across all rows just to know if another page exists.

**Never** build URLs like `?page=1000` and try to translate them into jumping straight to offset 50,000 in Cassandra. If clients must paginate across multiple HTTP requests, the application must manage a continuation token bound to the exact `deviceId`, `day`, query filters, and page size.

## 12. Which Clustering Prefixes Can CQL Query Accurately?

Cassandra supports several key-based query patterns, but omitting arbitrary primary key components is not always valid.

| `WHERE` Condition | For Example Table | Meaning |
| --- | --- | --- |
| `device_id=? AND event_day=? AND event_time=? AND event_id=?` | Valid | One exact row |
| `device_id=? AND event_day=?` | Valid | Set of rows within one partition |
| `device_id=? AND event_day=? AND event_time>=?` | Valid | Clustering time range within one partition |
| `device_id=?` only | Incomplete composite partition key | Does not match the designed timeline query |
| `event_id=?` only | Missing partition key and clustering prefix | Cannot locate row efficiently |
| `device_id=? AND event_day=? AND event_id=?` | Skips preceding clustering column `event_time` | Not a standard clustering-key query |
| `event_type=?` only | Regular column, not a lookup key | Needs a different query model |

`ALLOW FILTERING` is not a default workaround for bypassing key constraints. A statement may run in a demo with tiny data yet consume excessive resources across millions of rows.

If you need to look up by `eventId` independently, you can create a mapping table from event ID to location:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.event_location_by_id (
    event_id   uuid PRIMARY KEY,
    device_id  uuid,
    event_day  date,
    event_time timestamp
);
~~~

Read flow:

~~~text
event_id
  -> look up row in event_location_by_id
  -> build full DeviceEventKey
  -> repository.findById(key) on events_by_device_day
~~~

The second table must be written and synchronized under control; two writes to different partitions **do not automatically form a multi-table ACID transaction**. You need retry/replay, backfill, deletion, and data reconciliation strategies.

## 13. Querying by Full Primary Key with CassandraTemplate

If you need to construct conditional queries in a service rather than calling a repository, `CassandraTemplate` still must obey the Cassandra schema.

~~~java
import java.util.Objects;
import java.util.Optional;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class EventLookup {
    private final CassandraTemplate template;

    public EventLookup(CassandraTemplate template) {
        this.template = template;
    }

    public Optional<DeviceEvent> findExact(DeviceEventKey key) {
        Objects.requireNonNull(key);

        Query query = Query.query(
            Criteria.where("device_id").is(key.getDeviceId()))
            .and(Criteria.where("event_day").is(key.getEventDay()))
            .and(Criteria.where("event_time").is(key.getEventTime()))
            .and(Criteria.where("event_id").is(key.getEventId()));

        return Optional.ofNullable(
            template.selectOne(query, DeviceEvent.class));
    }
}
~~~

This illustrates the same access pattern as `findById(key)`. When you only need to look up an entity by ID, **a repository is simpler**. `CassandraTemplate` is useful when building dynamic queries that still include all valid key columns, or when specific mapping/operation options are needed.

When using `CqlSession` directly, prepare CQL with placeholders and bind values to avoid string concatenation of input:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement stmt = session.prepare(
    "SELECT event_type, payload "
  + "FROM telemetry.events_by_device_day "
  + "WHERE device_id=? AND event_day=? "
  + "AND event_time=? AND event_id=?");

Row row = session.execute(
    stmt.bind(
        key.getDeviceId(),
        key.getEventDay(),
        key.getEventTime(),
        key.getEventId()
    )).one();
~~~

The driver path bypasses some Spring Data entity mapping conveniences, so use it only when finer control over CQL/timeouts/consistency is required. Avoid having two read paths for the same business operation with inconsistent consistency settings without good reason.

## 14. Encapsulating Key Construction and Validation in Services

APIs should not let controllers construct `DeviceEventKey` in ad-hoc ways. A unified service helps:

- Verify all four key components are present.
- Normalize `eventTime` to milliseconds and compute the UTC bucket.
- Check whether the user is authorized to view `deviceId`.
- Handle `Optional.empty()` according to HTTP/domain conventions.
- Record trace IDs without logging sensitive data inside `payload`.

Example:

~~~java
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class EventDetailService {
    private final DeviceEventRepository repository;

    public EventDetailService(DeviceEventRepository repository) {
        this.repository = repository;
    }

    public Optional<DeviceEvent> find(
            UUID deviceId, Instant occurredAt, UUID eventId) {

        DeviceEventKey key =
            EventKeys.fromOccurredAt(deviceId, occurredAt, eventId);

        return repository.findById(key);
    }

    public boolean exists(
            UUID deviceId, Instant occurredAt, UUID eventId) {

        DeviceEventKey key =
            EventKeys.fromOccurredAt(deviceId, occurredAt, eventId);

        return repository.existsById(key);
    }
}
~~~

`EventKeys` is defined in Section 8. In multi-tenant systems, bind access control to the tenant/device and a data model designed for tenant isolation. `existsById` must never be used to "probe" the existence of devices a caller is not authorized to access.

If callers pass `eventDay` separately, verify it matches the UTC date of `eventTime`. Otherwise, the read request can target the wrong partition and return "not found" even though the row exists.

## 15. Consistency: false Does Not Always Mean Data Never Existed

Cassandra supports multiple consistency levels for reads and writes. With replication factor 3 in one datacenter:

| Read Level | How Replicas Respond | Impact on `findById` / `existsById` |
| --- | --- | --- |
| `LOCAL_ONE` | Requires one replica in the local datacenter | May trade lower freshness in certain scenarios |
| `LOCAL_QUORUM` | Requires a majority of local replicas, e.g., 2/3 | Typically strengthens guarantees of reading recently quorum-written data |
| `ALL` | Requires all involved replicas | Availability is easily impacted if one replica fails/slows down |

A request returning `existsById(key) = false` can have several causes: wrong key, row never written, deleted/TTL expired, write incomplete, or read consistency/replica not satisfying freshness requirements. Do not attribute every `false` to "the event definitely does not exist".

With Spring Data Cassandra, you can configure consistency on a specific query method using an annotation, for example:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.Consistency;
import org.springframework.data.cassandra.repository.Query;

@Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
@Query("SELECT * FROM events_by_device_day "
     + "WHERE device_id = ?0 AND event_day = ?1")
Slice<DeviceEvent> findDayEventsAtQuorum(
    UUID deviceId, LocalDate day, Pageable pageable);
~~~

This is an example of **a specifically annotated repository method**. Do not assume that annotation automatically applies to all inherited `findById`, `existsById`, or `save` methods. To adjust their consistency, inspect how the driver/template/repository is configured in your application version, or define dedicated query paths with explicit policies.

**`LOCAL_QUORUM` does not create a system-wide ACID transaction.** Concurrent writes, mutation timestamps, multiple partitions, and projection pipelines require appropriate consistency models. Consistency levels also do not eliminate the need for idempotency when retrying writes.

## 16. existsById and the Cost of an Extra Read

For an API returning event details, compare:

~~~text
Approach A:
  existsById(key) -> true
  findById(key)   -> Optional<Event>

Approach B:
  findById(key)   -> Optional<Event>
~~~

Approach A incurs an extra Cassandra round trip and introduces a race: the row can be deleted or expire via TTL right after `existsById` returns true. Approach B is simpler and directly fulfills the goal of returning the entity or a not-found response.

`existsById` remains valuable when business logic **only needs a boolean**, such as verifying an internal link or displaying a presence flag for the same key. However, keep in mind:

- Only call it when you know the **full key**; never implement it by scanning the entire table.
- Measure p95/p99 latency and call frequency under realistic load.
- Inspect the generated CQL if relying on a specific optimization cost; **do not assume** every repository version reads only a single column or uses a cheap count.
- Use controlled caching if repeated checks are high-volume and stale reads are acceptable.
- Never use it as a mechanism to guarantee uniqueness or concurrency control.

For example, in a pipeline ingesting 10,000 events/second: if every event calls `existsById` before `save`, the system introduces **at least one extra read per event**, raising load and significantly slowing ingestion while still failing to prevent races.

## 17. When Saving with the Same Key: Upsert and Idempotency

Ordinary Cassandra writes have upsert semantics by **full primary key**. For the event table case:

~~~java
DeviceEventKey key = EventKeys.fromOccurredAt(
    deviceId, occurredAt, eventId);

DeviceEvent event = new DeviceEvent(
    key, "TEMPERATURE", "{\"celsius\":25.5}", Instant.now());

repository.save(event);
~~~

When retrying with the same `deviceId`, `eventDay`, `eventTime`, and `eventId`, Cassandra targets the same row. Distinguish two points:

- **Does not create a new row:** the primary key stays the same, so it addresses the same row.
- **Preserves every value:** not automatically guaranteed if retries change `payload`, `receivedAt`, TTL, or write timestamps; columns can be updated according to Cassandra's rules.

To make repeated writes yield stable logical outcomes, use an event ID assigned once by the producer, a canonical timestamp, and immutable content or an explicit version-resolution policy. Writes to secondary tables or notifications to external systems must also have their own idempotency strategy.

**Deletes** also merit attention: `deleteById(key)` applies a deletion by key, and Cassandra stores deletion markers to reconcile replicas. On delete-heavy workloads, monitor tombstones and compaction; never turn an event table into a delete/rewrite churn target without benchmarking.

## 18. Common Errors When Using Composite Keys

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `findById(eventId)` fails to compile | Repository declares ID as `DeviceEventKey` | Build the full key and use the matching generic type |
| `findById(key)` returns empty even though row exists | Wrong UTC `eventDay` or timestamp precision | Use a canonical key helper for both writes and reads |
| Query fails with missing partition key | Passed only `deviceId` without `eventDay` | Query with both partition key components |
| Need to look up by `eventId` alone | `eventId` is not the partition key | Design a lookup table keyed by ID if needed |
| `existsById=false` then save still produces business duplicates | Race across workers or unstable event IDs | Use idempotent keys or LWT when strict preconditions apply |
| Calling `existsById` before `findById` increases latency | Two queries for one goal | Use a single `findById` |
| `findAll()` slows down the system | Unbounded query across partitions | Create queries aligned with access patterns and paging state |
| Events returned out of expected order | Merging multiple partitions or wrong clustering order | Read schema-aligned buckets and merge in the application |
| Newly written results do not appear yet | Unsuitable consistency or lagging projection pipeline | Check read/write consistency and pipeline lag |
| Page 2 of API misses or duplicates items | Using offsets or changing filters across cursors | Use `CassandraPageRequest`/paging state with the exact same query |
| Column/key mapping error | Annotations differ from cluster schema | Compare `@PrimaryKeyColumn` against `system_schema`/DDL |

## 19. Meaningful Testing for findById and existsById

You do not need many unit tests just to verify a getter returns a value; focus on integration tests against real Cassandra/Testcontainers or an isolated test cluster, because actual mapping and CQL are where mistakes happen.

Recommended test suite:

1. **Exact full key:** write event E, call `findById(DeviceEventKey)` and assert the entity matches; `existsById(key)` returns true.
2. **One component wrong:** alter `eventId`, `eventDay`, or `eventTime`; verify the row is not found.
3. **Same timestamp:** two events in the same millisecond with different `eventId` exist as two rows and can be retrieved individually.
4. **Wrong bucket:** write at `23:59:59Z` and query using a local date differing from UTC; proves why UTC normalization is required.
5. **Precision:** `Instant` values containing micro/nanoseconds are normalized per policy and read back cleanly by key.
6. **Timeline:** querying with the full partition key returns newest first; paginate with `nextPageable()`.
7. **Retries:** writing the same event key twice does not create a second row, while updates to other columns must be verified against policy.
8. **Consistency:** if the test cluster supports simulating slow replicas, verify differences between chosen read/write levels instead of assuming `LOCAL_ONE` and `LOCAL_QUORUM` behave identically.

Example integration test sketch (assuming repository, schema, and test Cassandra environment are configured):

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DeviceEventRepositoryIT {

    @Autowired
    DeviceEventRepository repository;

    @Test
    void findByFullKeyAndCheckExistence() {
        UUID deviceId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        Instant eventTime = Instant.parse("2026-11-25T09:30:00.123Z");

        DeviceEventKey key =
            EventKeys.fromOccurredAt(deviceId, eventTime, eventId);

        DeviceEvent stored = new DeviceEvent(
            key, "TEMPERATURE", "{\"celsius\":25.5}", Instant.now());
        repository.save(stored);

        assertThat(repository.findById(key)).isPresent();
        assertThat(repository.existsById(key)).isTrue();

        DeviceEventKey unknown = EventKeys.fromOccurredAt(
            deviceId, eventTime, UUID.randomUUID());
        assertThat(repository.findById(unknown)).isEmpty();
        assertThat(repository.existsById(unknown)).isFalse();
    }
}
~~~

This code is an illustrative test example. Never run against production keyspaces or real user data; use an isolated test keyspace/cluster with proper cleanup. `@SpringBootTest` integration tests against a live server require a running Cassandra instance and initialized schema; mock repositories do not prove CQL works.

## 20. Practical Exercises

### Exercise A — Constructing the Key

Given:

~~~text
deviceId  = 11111111-1111-4111-8111-111111111111
eventTime = 2026-11-25T23:59:59.555Z
eventId   = 22222222-2222-4222-8222-222222222222
~~~

Write Java code to construct `DeviceEventKey`, call `findById`, and explain why the day bucket must be `2026-11-25` in UTC. When the timestamp crosses into `00:00:00Z` on the next day, which partition key component changes?

### Exercise B — Distinguishing Two Read Patterns

Product requires (a) opening one exact event, (b) viewing the 50 latest events of a device on a given day, and (c) finding an event by `eventId` alone. Choose `findById`, a partition query, or a new table for each requirement and justify based on the designed keys.

### Exercise C — Race Conditions

Two workers receive the same event and both call `existsById(key)`, both observing `false`. Why can this not be treated as an "insert if not exists" mechanism? When are key-based idempotent writes sufficient, and when is LWT `IF NOT EXISTS` required?

### Exercise D — Consistency

Keyspace RF=3 in one datacenter, writes at `LOCAL_QUORUM`, reads at `LOCAL_ONE`. Analyze the case where `existsById` does not yet see newly acknowledged data, and the consequences when an API uses that result to decide whether to proceed.

### Exercise E — Timestamp Precision

A producer emits `2026-11-25T09:30:00.123456789Z` while Cassandra stores milliseconds. Design a timestamp canonicalization function and demonstrate that both `save` and `findById` use the same standard.

### Exercise F — Paging

Write code to fetch the first `Slice<DeviceEvent>` of 50 rows using `CassandraPageRequest.first(50)`, then use `first.nextPageable()`. Why is `findById` not the API for fetching timeline pages? Why are SQL-style offsets unsuitable for Cassandra?

### Exercise G — Designing an ID Lookup Table

If the system needs to look up an event by `eventId` from a shared link, design a lookup table to resolve the full key and then query the timeline table. Identify risks around writing to two tables, retries, backfills, data deletion, and projection consistency.

**Completion criteria:** learners accurately explain the full primary key, build complete Java IDs without missing components, use `findById`/`existsById` appropriately, distinguish full-key lookups from partition scans, recognize race/idempotency issues, and select APIs aligned with access patterns.

## 21. Repository Review Checklist

- [ ] Does the repository's generic ID type match the entity's primary key?
- [ ] Does `@PrimaryKeyClass` include all partition and clustering columns in the right order and types?
- [ ] Are the key's `equals/hashCode` based on all components?
- [ ] Are key fields non-null, with consistent UTC dates and millisecond timestamps?
- [ ] Is `findById` called with the **full primary key**?
- [ ] Is `existsById` used only when a boolean is genuinely needed, never as a deduplication lock?
- [ ] Do timeline queries supply the **full partition key**, row limits, and paging state?
- [ ] Do lookups using only a partial key have a dedicated read table?
- [ ] Do read/write consistency levels align with data freshness contracts?
- [ ] Do write retries use stable event IDs and idempotency policies?
- [ ] Are `findAll`, `ALLOW FILTERING`, and offsets avoided rather than masking a broken model?
- [ ] Are there integration tests against a real Cassandra schema with multi-row data?

## References

- [Spring Data Cassandra — Cassandra Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): repositories and CRUD.
- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `@Query`, `Slice`, and paging.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): composite keys and mapping annotations.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): querying via template.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): `PRIMARY KEY`, `SELECT`, conditions, and `IF NOT EXISTS`.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): designing around partition keys and access patterns.
