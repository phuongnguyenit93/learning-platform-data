# Testing Queries with Composite Keys, Missing Data, and Empty Result Sets

> **Chapter:** `@Query` Queries  
> **Technologies:** Spring Data Cassandra, `CassandraRepository`, `CassandraTemplate`, Apache Cassandra, CQL, and Java Driver.  
> **Focus:** Writing and testing `@Query` methods when tables have a **composite partition key** and **clustering columns**; distinguishing incomplete keys, nonexistent rows, missing column values, and empty pages; ensuring queries never accidentally cross tenant boundaries or perform wide scans.

## 1. Why Does an Empty Query Result Not Automatically Mean It Works?

An IoT platform stores events from many devices. Its API must support three operations:

1. Open **one exact event** by tenant, device, UTC day, timestamp, and event ID.
2. Read the **50 newest events** for a device on a given day, with support for fetching more pages.
3. Filter a **time interval** within the same device/day for a history view.

A repository method returning `Optional.empty()` or `List.of()` can be completely valid when no matching data exists. Yet it could also mean the developer computed the **wrong UTC day**, bound parameters in the wrong order, omitted a partition key component, or queried the wrong tenant.

Therefore, tests must do more than check "no exception thrown." Tests must prove:

- The query targets the right partition and row.
- The query returns data for the **exact tenant, device, bucket, and time interval**.
- A nonexistent row is handled differently from a CQL error or connection failure.
- A regular column with a `null` value does not make the whole entity appear "nonexistent."
- Pagination over empty sets and multi-page sets has clear semantics.
- The same query works with millisecond-precision timestamps and data on UTC day boundaries.

**Rule:** An empty result is a business fact only when the query is valid, properly keyed, and succeeded. Never "catch exceptions and return an empty list."

## 2. Example Cassandra Table

Cassandra distributes data by partition key, then orders rows within each partition by clustering columns. Consider a table modeled for per-device daily history:

~~~sql
-- Demo example on single-node Cassandra.
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS telemetry.events_by_device_day (
    tenant_id   uuid,
    device_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    received_at timestamp,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id ASC
);
~~~

`SimpleStrategy` and RF=1 are only for learning environments. Multi-node or multi-datacenter setups typically require `NetworkTopologyStrategy` and a replication factor aligned with topology, availability, and consistency.

Key breakdown:

| Component | Role | Testing Impact |
| --- | --- | --- |
| `tenant_id` | Partition key, position 1 | Must never omit tenant or mix tenants |
| `device_id` | Partition key, position 2 | Must never pull events from another device |
| `event_day` | Partition key, position 3 | UTC bucket must match between writer and reader |
| `event_time` | First clustering column, DESC | Test range filtering and newest-first ordering |
| `event_id` | Second clustering column, ASC | Two events in the same millisecond remain distinct rows |
| `event_type`, `payload`, `received_at` | Regular columns | May be absent/null; not part of the key |

The **full primary key** here has five components: `tenant_id`, `device_id`, `event_day`, `event_time`, and `event_id`. The **composite partition key** consists of only the first three components.

Two distinct query shapes require separate tests:

~~~sql
-- Look up one exact row using the full primary key:
SELECT *
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_time = '2026-11-25T09:30:00Z'
  AND event_id = 33333333-3333-4333-8333-333333333333;
~~~

~~~sql
-- Look up multiple rows within a single partition:
SELECT *
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

Good tests distinguish **fetching one row by full key** from **fetching multiple rows by partition key**. Just because both use `WHERE` does not mean one method serves both.

## 3. Java Model for the Composite Primary Key

Use `@PrimaryKeyClass` and `@PrimaryKeyColumn` to declare each key component explicitly, avoiding reliance on default naming conventions when matching exact CQL queries.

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

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "event_time", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID eventId;

    public DeviceEventKey() { }

    public DeviceEventKey(UUID tenantId, UUID deviceId,
                          LocalDate eventDay, Instant eventTime,
                          UUID eventId) {
        this.tenantId = tenantId;
        this.deviceId = deviceId;
        this.eventDay = eventDay;
        this.eventTime = eventTime;
        this.eventId = eventId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID v) { tenantId = v; }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID v) { deviceId = v; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate v) { eventDay = v; }

    public Instant getEventTime() { return eventTime; }
    public void setEventTime(Instant v) { eventTime = v; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID v) { eventId = v; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof DeviceEventKey that)) return false;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(deviceId, that.deviceId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(eventTime, that.eventTime)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
            tenantId, deviceId, eventDay, eventTime, eventId);
    }
}
~~~

These Java types map to Cassandra `uuid`, `date`, and `timestamp`. `equals` and `hashCode` must include **all key components**; comparing only `eventId` causes tests or `Map`/`Set` lookups to conflate keys from different partitions.

`@PrimaryKeyClass` does not modify an existing schema. CQL migrations must create the exact table beforehand, and integration tests must run against a database whose real primary key matches the annotations.

## 4. Entity with Potentially Missing Regular Columns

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

    public DeviceEvent(DeviceEventKey key,
                       String eventType, String payload,
                       Instant receivedAt) {
        this.key = key;
        this.eventType = eventType;
        this.payload = payload;
        this.receivedAt = receivedAt;
    }

    public DeviceEventKey getKey() { return key; }
    public void setKey(DeviceEventKey v) { key = v; }

    public String getEventType() { return eventType; }
    public void setEventType(String v) { eventType = v; }

    public String getPayload() { return payload; }
    public void setPayload(String v) { payload = v; }

    public Instant getReceivedAt() { return receivedAt; }
    public void setReceivedAt(Instant v) { receivedAt = v; }
}
~~~

`payload` and `received_at` might not be written or may read back as `null`. They **differ from primary key columns**: `null` is never allowed in primary key components.

In tests, intentionally create a row with `event_type = "BATTERY_LOW"` and `payload = null`. Calling a method returning `Optional<DeviceEvent>` must return the entity, while `event.getPayload()` is `null`. That tests the distinction between "**the row exists**" and "**a column has no value**."

Do not assume every `null` write to a regular column is a no-op: writing `null` can carry tombstone semantics. This lesson focuses on **testing read outcomes**, while null vs. `UNSET` write policies should be defined explicitly on the write path.

## 5. Three `@Query` Methods Serving Three Access Patterns

The repository uses `DeviceEventKey` as its ID type, not `UUID`:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    // Single row: both partition key and clustering columns provided.
    @Query("SELECT * FROM events_by_device_day "
         + "WHERE tenant_id = ?0 AND device_id = ?1 "
         + "AND event_day = ?2 "
         + "AND event_time = ?3 AND event_id = ?4")
    Optional<DeviceEvent> findExact(
        UUID tenantId, UUID deviceId, LocalDate eventDay,
        Instant eventTime, UUID eventId);

    // Multiple rows in one partition: daily query with paging state.
    @Query("SELECT * FROM events_by_device_day "
         + "WHERE tenant_id = ?0 AND device_id = ?1 "
         + "AND event_day = ?2")
    Slice<DeviceEvent> findDay(
        UUID tenantId, UUID deviceId,
        LocalDate eventDay, Pageable pageable);

    // Time window within one partition, capped at 100 rows.
    @Query("SELECT * FROM events_by_device_day "
         + "WHERE tenant_id = ?0 AND device_id = ?1 "
         + "AND event_day = ?2 "
         + "AND event_time >= ?3 AND event_time < ?4 "
         + "LIMIT 100")
    List<DeviceEvent> findInWindow(
        UUID tenantId, UUID deviceId, LocalDate eventDay,
        Instant fromInclusive, Instant toExclusive);
}
~~~

`?0`, `?1`… are **Spring Data positional parameters**, 0-indexed; `Pageable` is a special parameter controlling paging. Reordering Java parameters without updating placeholders causes type errors, wrong data, or query failures. That is why tests must include multiple devices, multiple tenants, and multiple days.

Notice:

- `findExact` returns `Optional<DeviceEvent>` because the full key identifies at most one row.
- `findDay` returns `Slice<DeviceEvent>` because a partition can hold many rows requiring pagination.
- `findInWindow` returns `List<DeviceEvent>` capped with `LIMIT 100`; switch to `Slice`/driver paging if more than 100 rows must be traversed.
- None of these queries require `ALLOW FILTERING` because each binds the full partition key and valid clustering predicates.
- There is no JOIN or table-wide scan to look up an event by `eventId` alone.

**CQL constraint:** `event_time` can only be range-filtered in valid clustering positions. Never arbitrarily tack `WHERE event_type = ...` onto these methods thinking `@Query` bypasses Cassandra's restrictions.

## 6. How Does `@Query` Differ from `findById`?

`CassandraRepository` already provides:

~~~java
Optional<DeviceEvent> found =
    repository.findById(fullKey);
~~~

For a mapped entity, `findById(fullKey)` matches `findExact(...)` in purpose: looking up one row by its complete primary key.

| Case | Suggested Choice | Reason |
| --- | --- | --- |
| All five key components are known | `findById(DeviceEventKey)` | Concise, reuses repository mapping |
| Need explicit CQL and projection control | `@Query findExact(...)` | CQL is easy to review and audit |
| Know tenant/device/day, want 50 newest events | `@Query findDay(...)` | Reads rows within a single partition |
| Know time range within the same day | `@Query findInWindow(...)` | Uses clustering-key range predicates |
| Know only `eventId` | Lookup table by `eventId` or revise API contract | `eventId` is not the partition key of this table |

Never construct a `DeviceEventKey` with `eventTime=null` to simulate "all events for the day." `findById` requires a complete key; to list multiple rows, use a partition-key query method.

In this lesson, tests exercise both `findById` and `@Query` to verify that both exact-key paths see the same row.

## 7. Building Keys with Exact UTC Day and Millisecond Precision

A common cause of unexpected empty results is writers and readers deriving `event_day` differently or using `Instant` precision beyond Cassandra `timestamp` precision.

Cassandra `timestamp` stores **millisecond** precision, whereas Java `Instant` supports nanoseconds. Standardize this conversion right when constructing keys:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.Objects;
import java.util.UUID;

public final class EventKeyFactory {
    private EventKeyFactory() { }

    public static DeviceEventKey create(
            UUID tenantId, UUID deviceId,
            Instant occurredAt, UUID eventId) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(deviceId, "deviceId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(eventId, "eventId");

        Instant time = occurredAt.truncatedTo(ChronoUnit.MILLIS);
        LocalDate utcDay =
            LocalDate.ofInstant(time, ZoneOffset.UTC);

        return new DeviceEventKey(
            tenantId, deviceId, utcDay, time, eventId);
    }
}
~~~

Example:

~~~text
occurredAt  = 2026-11-25T23:59:59.999456789Z
stored time = 2026-11-25T23:59:59.999Z
event_day   = 2026-11-25 (UTC)

occurredAt  = 2026-11-26T00:00:00.000Z
event_day   = 2026-11-26 (UTC)
~~~

If one service uses `ZoneId.systemDefault()` while another uses UTC, two clients target different partitions around day boundaries. Tests must cover events right before and right after UTC midnight.

**Never generate a new event ID when retrying the same event.** The full key includes `event_id`; creating a new ID turns a retry into a duplicate row, corrupting tests and reports.

## 8. Classifying "Missing Data" Before Writing Tests

The phrase **missing data** covers several distinct cases:

| Missing Type | Example | Expected Outcome |
| --- | --- | --- |
| **Partition key component missing in query** | Only `tenant_id` and `device_id` provided | Query violates table access pattern; never treat as an empty result |
| **Clustering key missing when seeking one row** | `event_time` provided without `event_id` | Does not pinpoint one row; use a valid range/prefix method |
| **Valid full key, row never written** | Unknown event ID | `Optional.empty()` |
| **Partition has no rows yet** | Different device or day | Empty `Slice`/`List`, not an exception |
| **Row exists, regular column is null** | `payload=null` | Entity present, `payload` field is `null` |
| **Row deleted or TTL expired** | Mutation no longer visible | May return empty depending on state and consistency |
| **Connection failure or timeout** | Down node / network failure | Exception / system error path, **never** converted to empty |
| **Broken mapping or schema** | Query selects nonexistent column | Exception; fix migration/query/mapping |

Name tests after the specific case: `returnsEmptyWhenRowDoesNotExist` is completely different from `rejectsQueryMissingPartitionKey`.

Never catch all `DataAccessException`s and return `Collections.emptyList()`. Doing so turns production outages into "no data found," hiding connectivity and schema failures.

## 9. Result Contracts: `Optional`, `List`, and `Slice`

For `@Query`, pick the return type matching expected row cardinality.

| Return Type | When Data Exists | When No Data Exists | Notes |
| --- | --- | --- | --- |
| `Optional<DeviceEvent>` | `Optional.of(event)` | `Optional.empty()` | Fits full-key queries returning at most one row |
| `List<DeviceEvent>` | List of rows | Empty list | Does not imply "all data" if `LIMIT` is present |
| `Slice<DeviceEvent>` | `getContent()` and next-page info | Empty content | Uses paging state, not SQL offset |
| Bare `DeviceEvent` without `Optional` | Entity when found | Absent behavior depends on framework/API conventions | Prefer `Optional` to make absence explicit |
| `long` from `COUNT(*)` | Numeric count | May be `0` | Counting large partitions can be costly; avoid as broad existence check |

For a detail view, `Optional` keeps code clean:

~~~java
return repository.findExact(
    tenantId, deviceId, day, eventTime, eventId
).map(this::toDto);
~~~

On `Optional.empty()`, the HTTP layer can return 404 per API contract **after checking authorization**. Avoid letting differences between "event missing" and "unauthorized" leak information about other tenants; choosing 403 vs. 404 follows your application's security policy.

For timelines, `List.isEmpty()` or `!Slice.hasContent()` is a normal state—such as a newly provisioned device that has emitted no events today.

## 10. Designing Fixtures to Separate Multiple Empty-Result Causes

A good test fixture goes beyond "one happy-path row." It must catch **missing key filters or misordered parameter bindings**.

Assume all timestamps are in UTC:

| Fixture | Tenant | Device | Day | Timestamp | Event ID | Purpose |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | T1 | D1 | 25/11 | 09:00:00.000 | E1 | Baseline row |
| A2 | T1 | D1 | 25/11 | 09:30:00.000 | E2 | Row in same partition |
| A3 | T1 | D1 | 25/11 | 09:30:00.000 | E3 | Same timestamp, different event ID |
| A4 | T1 | D1 | 25/11 | 10:00:00.000 | E4 | Ordering and paging test |
| B1 | T1 | D1 | 26/11 | 00:00:00.000 | E5 | Different UTC bucket |
| C1 | T1 | D2 | 25/11 | 09:30:00.000 | E6 | Different device |
| D1 | T2 | D1 | 25/11 | 09:30:00.000 | E7 | Different tenant |
| N1 | T1 | D1 | 25/11 | 10:15:00.000 | E8 | Row with `payload=null` |
| X | T1 | D1 | 25/11 | 09:30:00.000 | EX | **Not inserted**: absent full key |

Use `UUID.randomUUID()` per test suite or isolated keyspace for tenants/devices, yet **fix IDs when testing tie-breaker order between identical timestamps**. If using random IDs, never hardcode expected tie-break order without comparing using Cassandra's UUID ordering rules.

This fixture matrix catches:

- Queries omitting `tenant_id` leaking events from T2.
- Queries omitting `device_id` leaking data from D2.
- Queries computing the wrong UTC date reading B1 by mistake.
- Queries filtering only `event_time` without `event_id` returning multiple rows when expecting one.
- Queries omitting `payload` in projections producing null fields intentionally or accidentally.

## 11. Organizing Integration Tests Against Real Cassandra

Mock-repository unit tests check that a service calls the right method, yet **cannot** verify that Spring Data builds valid CQL or that Cassandra accepts the key filters. Testing `@Query` requires a **real Cassandra instance in an isolated test environment**, such as Testcontainers or a dedicated integration cluster.

Setup requirements:

1. Use a Cassandra version close to production.
2. Create keyspaces and tables via the exact same migrations used in deployment—**never** rely on entity auto-DDL to mask missing migrations.
3. Configure local datacenter, contact points, and auth/TLS matching the test environment.
4. On Spring Boot 3.x, keep the starter/driver versions managed by dependency management without mixing driver versions manually.
5. Wait for schema agreement before executing test queries.
6. Never run write/delete tests against a production keyspace.
7. Isolate fixtures per suite via keyspace or unique tenant/device UUIDs; never call `deleteAll()` on shared data.

Example Spring Boot test configuration pointing at a running test Cassandra:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: telemetry_test
    schema-action: none
~~~

`telemetry_test` and its tables must already be created by test migrations. `datacenter1` is illustrative; read the real datacenter name from the test cluster. With Testcontainers, inject mapped host/port and real datacenter values into Spring configuration using your framework version's test property mechanism.

**This lesson presents illustrative code only** and does not run Gradle, Docker, or Content QA. The goal is designing tests ready to adopt in your project.

## 12. Integration Test Template: Finding One Exact Row by Full Key

Assuming the repository is Spring-injected, the schema exists, and a fixture has exact keys:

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
    void findExact_returnsRowOnlyForFullKey() {
        UUID tenant = UUID.randomUUID();
        UUID device = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        Instant time = Instant.parse("2026-11-25T09:30:00.123Z");

        DeviceEventKey key =
            EventKeyFactory.create(tenant, device, time, eventId);

        DeviceEvent stored = new DeviceEvent(
            key, "TEMPERATURE", "{\"celsius\":25.4}", time);
        repository.save(stored);

        var exact = repository.findExact(
            tenant, device, key.getEventDay(),
            key.getEventTime(), eventId);

        assertThat(exact).isPresent();
        assertThat(exact.orElseThrow().getKey()).isEqualTo(key);
        assertThat(exact.orElseThrow().getEventType())
            .isEqualTo("TEMPERATURE");

        // Inherited findById path must see the same row.
        assertThat(repository.findById(key)).isPresent();

        // Changing only eventId yields a different full key that does not exist.
        var absent = repository.findExact(
            tenant, device, key.getEventDay(),
            key.getEventTime(), UUID.randomUUID());

        assertThat(absent).isEmpty();
    }
}
~~~

This test requires a real persisted row. Mocking `findExact(...)` would fail to verify:

- Whether `?0…?4` bind in the right order.
- Whether column names in `@Query` match migrations.
- Whether `timestamp` and `date` convert cleanly.
- Whether Cassandra accepts the composite-key CQL.

**Do not equate "green tests" with complete QA:** add negative cases, multiple partitions, and pagination to prevent false positives from overly simple fixtures.

## 13. Testing Single Key-Component Mismatches Without Confusing Them with Empty Partitions

Tests should vary **one component at a time** of the full key while holding the rest constant:

~~~java
var correct = repository.findExact(
    tenant, device, day, timestamp, eventId);

var wrongTenant = repository.findExact(
    otherTenant, device, day, timestamp, eventId);

var wrongDevice = repository.findExact(
    tenant, otherDevice, day, timestamp, eventId);

var wrongDay = repository.findExact(
    tenant, device, day.plusDays(1), timestamp, eventId);

var wrongTime = repository.findExact(
    tenant, device, day, timestamp.plusMillis(1), eventId);

var wrongEvent = repository.findExact(
    tenant, device, day, timestamp, otherEventId);
~~~

If the fixture contains only the `correct` row, all other lookups return `Optional.empty()`. However, you must also seed rows for **other tenants/devices** to prove the query actually filters on them—rather than returning empty only because no other rows exist in the database.

For example, seed a row with the same timestamp and event ID under `otherTenant`, then assert the current tenant's query still returns only its own row. That catches queries that accidentally drop a tenant filter during future edits.

Even when `wrongTenant` returns empty, **never treat that as complete authorization testing**. Tenant permissions must still be enforced in the service/controller or product data-isolation layer. A repository does not authenticate HTTP users just because `tenant_id` is a column.

## 14. Missing Column Data: Row Exists, Payload Is Null

Seed a row with `event_type` populated and `payload` left empty/null per write contract:

~~~java
DeviceEvent event = new DeviceEvent(
    key,
    "BATTERY_LOW",
    null, // payload is optional
    Instant.parse("2026-11-25T10:15:00Z")
);

repository.save(event);
~~~

Then assert:

~~~java
var result = repository.findExact(
    key.getTenantId(),
    key.getDeviceId(),
    key.getEventDay(),
    key.getEventTime(),
    key.getEventId()
);

assertThat(result).isPresent();
assertThat(result.orElseThrow().getEventType())
    .isEqualTo("BATTERY_LOW");
assertThat(result.orElseThrow().getPayload()).isNull();
~~~

Meaning:

- `Optional` is present because **the row with that full primary key exists** and holds regular column `event_type`.
- `payload == null` simply indicates that column has no readable value at read time.
- If the API considers `payload` mandatory, that is a **validation/domain** issue to catch on the write path—not "event not found."
- Depending on write strategy and mapping version, `null` can reflect an unwritten column or a deleted/tombstoned cell; tests should not infer mutation history from `null` alone.

When testing `@Query` methods that project only a subset of columns, assert the **selected** fields and remember unselected columns remain unpopulated by the mapper. Use `SELECT *` in tests/code needing full entities; in production, consider DTO projections to reduce payload when rows have large fields.

## 15. Empty Result Sets for a Brand-New Partition

To test timeline queries with no data, choose a tenant/device/day that has never been written. Never pass `eventTime=null` or an incomplete key to simulate an empty partition.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.query.CassandraPageRequest;

UUID tenant = UUID.randomUUID();
UUID device = UUID.randomUUID();
LocalDate day = LocalDate.of(2026, 11, 25);

var slice = repository.findDay(
    tenant, device, day, CassandraPageRequest.first(50));

assertThat(slice.getContent()).isEmpty();
assertThat(slice.hasContent()).isFalse();
assertThat(slice.hasNext()).isFalse();
~~~

For `List<DeviceEvent>` from `findInWindow` when no rows match:

~~~java
var rows = repository.findInWindow(
    tenant, device, day,
    Instant.parse("2026-11-25T08:00:00Z"),
    Instant.parse("2026-11-25T09:00:00Z"));

assertThat(rows).isEmpty();
~~~

Never assert `slice == null` or `rows == null`: for standard collection/`Slice` return types, the contract is a **valid empty result object**, never `null` or an exception.

### Distinguish from Connectivity Errors

If Cassandra is unreachable, queries throw exceptions. Never write:

~~~java
// WRONG: turns infrastructure failures into empty data.
try {
    return repository.findDay(tenant, device, day, pageable);
} catch (Exception ex) {
    return Slice.empty();
}
~~~

The application must handle timeouts and unavailable clusters via its API error/retry policies, report monitoring alerts accurately, and never mislead users into believing "no events occurred that day."

## 16. Testing Time Windows: Inclusive vs. Exclusive Bounds

In `findInWindow`, the predicates:

~~~sql
AND event_time >= ?
AND event_time < ?
~~~

express **`[fromInclusive, toExclusive)`**. This half-open convention is valuable because adjacent time buckets stitch together cleanly without double-counting boundary events.

Example:

~~~text
Range A: [09:00:00.000, 10:00:00.000)
Range B: [10:00:00.000, 11:00:00.000)
~~~

Create three events:

- E1 at `09:00:00.000Z`.
- E2 at `09:59:59.999Z`.
- E3 at `10:00:00.000Z`.

Test:

~~~java
var rows = repository.findInWindow(
    tenant, device, LocalDate.of(2026, 11, 25),
    Instant.parse("2026-11-25T09:00:00Z"),
    Instant.parse("2026-11-25T10:00:00Z"));

assertThat(rows).extracting(
    e -> e.getKey().getEventId()
).containsExactlyInAnyOrder(e1Id, e2Id);
~~~

E3 **does not belong** to the first hour. Also seed an event at `08:59:59.999Z` to prove `>=` does not pull in rows before the start bound.

If `from >= to`, the service should reject the request or return empty according to its documented contract rather than letting callers pass arbitrary bounds and misread results.

## 17. Testing UTC Days at Midnight Boundaries

An event at `2026-11-25T23:59:59.999Z` belongs to bucket `2026-11-25`, while `2026-11-26T00:00:00.000Z` belongs to bucket `2026-11-26`.

Example:

~~~java
Instant beforeMidnight =
    Instant.parse("2026-11-25T23:59:59.999Z");
Instant afterMidnight =
    Instant.parse("2026-11-26T00:00:00.000Z");

var keyA = EventKeyFactory.create(
    tenant, device, beforeMidnight, UUID.randomUUID());
var keyB = EventKeyFactory.create(
    tenant, device, afterMidnight, UUID.randomUUID());

assertThat(keyA.getEventDay())
    .isEqualTo(LocalDate.of(2026, 11, 25));
assertThat(keyB.getEventDay())
    .isEqualTo(LocalDate.of(2026, 11, 26));
~~~

After inserting both rows, `findDay(..., 2026-11-25)` must return event A and **not** B; querying day 26 returns B.

Never rely on the test runner's system time zone as a source of truth. Always use `ZoneOffset.UTC` and `Instant.parse(...)` with `Z` so results stay deterministic across laptops, CI runners, and containers.

### Testing Timestamps with Nanoseconds

~~~java
Instant raw =
    Instant.parse("2026-11-25T09:30:00.123456789Z");

DeviceEventKey key =
    EventKeyFactory.create(tenant, device, raw, eventId);

assertThat(key.getEventTime())
    .isEqualTo(Instant.parse("2026-11-25T09:30:00.123Z"));
~~~

This test keeps writers and readers on the same canonicalization policy, eliminating `Optional.empty()` bugs from inconsistent key truncation.

## 18. Testing Equal Timestamps and Clustering Order

At millisecond precision, two events can share the exact same `event_time`. `event_id` acts as the clustering tie-breaker giving them distinct full keys.

Test:

1. Write E1 and E2 with the **same** `tenant, device, day, event_time` and different `event_id`s.
2. Both `findExact(... E1)` and `findExact(... E2)` return their respective rows.
3. `findDay(...)` does not drop either row.
4. Rows return ordered by `event_time DESC`; for identical timestamps, verify `event_id ASC` matches the DDL.

Example choosing deterministic, easily inspectable IDs:

~~~java
UUID firstId = UUID.fromString(
    "00000000-0000-4000-8000-000000000001");
UUID secondId = UUID.fromString(
    "00000000-0000-4000-8000-000000000002");

Instant time = Instant.parse("2026-11-25T09:30:00Z");

// Insert two DeviceEvents with the same time and different event_id.

var page = repository.findDay(
    tenant, device, LocalDate.of(2026, 11, 25),
    CassandraPageRequest.first(50));

// If only these two fixtures exist in the partition with the example DDL:
assertThat(page.getContent())
    .extracting(e -> e.getKey().getEventId())
    .containsExactly(firstId, secondId);
~~~

If other fixtures exist in the same partition, do not use `containsExactly` as in this two-row isolated snippet. Either isolate a dedicated partition per test or filter assertions cleanly.

**Never assume global `ORDER BY` across multiple partitions.** Tests should assert clustering order strictly within one partition, or separately test the application's merge logic when reading across multiple days.

## 19. Testing Multi-Page `Slice` Reads and Final Empty/Terminal Page

To test real pagination, seed **more rows than the page size**—for example, 5 events in one partition with `CassandraPageRequest.first(2)`.

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

List<DeviceEvent> collected = new ArrayList<>();

Slice<DeviceEvent> page = repository.findDay(
    tenant, device, day, CassandraPageRequest.first(2));

while (true) {
    collected.addAll(page.getContent());

    if (!page.hasNext()) {
        break;
    }

    page = repository.findDay(
        tenant, device, day, page.nextPageable());
}

assertThat(collected).hasSize(5);
~~~

Beyond total count, verify:

- No `eventId` is duplicated across pages.
- No seeded event in the partition is missing.
- Overall sequence follows `event_time DESC, event_id ASC`.
- A cursor/`nextPageable()` is **never reused** for another tenant/device/day.
- When the partition is empty, the first page has `getContent().isEmpty()` and `hasNext() == false`.
- Once the last page is reached, the loop stops; never call `nextPageable()` when `hasNext()` is false.

Cassandra paging state is not a SQL offset; do not write tests expecting "`page=1000`" to jump directly to row 50,000. If an API exposes cursors across HTTP requests, sign/validate the token and bind it to the filters, tenant permissions, bucket, and page size.

### A Note on Mutating Data During Paging

If a new event is written while a user paginates through older pages, Cassandra does not automatically maintain an immutable snapshot across the entire pagination session. Ordering stability tests should use fixtures **without concurrent writes**, accompanied by separate tests specifying business expectations when live data mutates mid-pagination.

## 20. An Incomplete Key Is Not an Empty Result

The following query fails to supply the table's complete composite partition key:

~~~sql
-- Does not match the table's access pattern:
SELECT *
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222;
~~~

`event_day` is the third component of the partition key. Without the daily bucket, Cassandra cannot route to a single partition as modeled.

Likewise, querying by `event_id` alone cannot locate a row:

~~~sql
-- event_id is the second clustering column, not a partition key.
SELECT *
FROM telemetry.events_by_device_day
WHERE event_id = 33333333-3333-4333-8333-333333333333;
~~~

**Never add `ALLOW FILTERING` in tests or production just to make a broken query "run."** That forces the server to filter across partitions, scaling cost with total data size.

If you need to look up an event by `eventId` alone, build a dedicated lookup table keyed by `event_id` or change the API contract so clients supply the full key. If adopting two tables, write tests verifying synchronization between the lookup table and the source table.

### Negative Test with the Java Driver

You can use `CqlSession` directly in an integration test to confirm Cassandra rejects a query missing part of the partition key, keeping that query **out of production repositories**:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.servererrors.InvalidQueryException;

assertThatThrownBy(() -> session.execute(
    "SELECT * FROM telemetry.events_by_device_day "
  + "WHERE tenant_id = 11111111-1111-4111-8111-111111111111 "
  + "AND device_id = 22222222-2222-4222-8222-222222222222"
)).isInstanceOf(InvalidQueryException.class);
~~~

Exception classes and messages can vary by Cassandra/driver version and Spring's exception translation (calling through a repository/template may throw Spring's `DataAccessException`). Focus tests on proving **the invalid query is rejected**, rather than matching exact server error text.

## 21. Never Turn a Timeout into `Optional.empty()`

A service method might look like:

~~~java
public Optional<DeviceEvent> findDetail(
        UUID tenantId, UUID deviceId,
        Instant occurredAt, UUID eventId) {

    DeviceEventKey key = EventKeyFactory.create(
        tenantId, deviceId, occurredAt, eventId);

    return repository.findExact(
        key.getTenantId(), key.getDeviceId(),
        key.getEventDay(), key.getEventTime(), key.getEventId());
}
~~~

Validate inputs in the service before invoking the repository, and translate only `Optional.empty()` into "not found" per API contract. Exceptions from Cassandra timeouts, unavailability, schema mismatches, or mapping errors must follow infrastructure error policies: contextual logging, metrics, controlled retries, and proper error responses.

**Strictly avoid:**

~~~java
// Anti-pattern: masks DB errors as "not found".
try {
    return repository.findExact(tenant, device, day, time, event);
} catch (RuntimeException ex) {
    return Optional.empty();
}
~~~

An API must distinguish HTTP 404 (record does not exist) from HTTP 503/5xx (backend unavailable). Swallowing errors blinds monitoring and causes users to act on false "missing data" claims.

## 22. Consistency Affects How "Not Found" Tests Are Interpreted

Cassandra is a distributed database with multiple replicas. In an RF=3 cluster within one datacenter, a `LOCAL_QUORUM` write waits for a local majority of replicas. A `LOCAL_ONE` read contacts a single local replica, so in certain situations it may return stale data or miss the latest mutation.

Distinguish these cases:

- **Row never written:** valid query returns empty.
- **Row just written, one replica lagging:** read outcome depends on consistency level and replica state.
- **Row deleted or TTL-expired:** query may no longer see the row.
- **Projection table not updated yet:** projection query returns empty even though the source table has the row.
- **Wrong tenant/day/time queried:** query is syntactically valid but targets a different partition or row.

For mapping and query-correctness tests, run against a stable test cluster, await write acknowledgment, and read at the configured consistency level. Never write tests claiming "`LOCAL_ONE` always returns stale data" or "`LOCAL_QUORUM` makes multi-table operations atomic"—both claims are false.

When tests flake due to timing, first pinpoint the root cause: container/schema not ready, timestamp precision, eventual consistency, pipeline lag, or an actually broken query. Never hide model or configuration bugs behind arbitrary `Thread.sleep(...)` calls.

## 23. Testing `@Query` Must Not Skip Tenant Isolation

The example table puts `tenant_id` in the partition key, yet **that alone is not full access control**. The service must verify that the caller is authorized for the requested tenant and device.

Minimum protective tests:

1. Seed tenant T1, device D1, event E1.
2. Seed tenant T2, device D1 (same device UUID if the domain allows it), event E2.
3. Query repository for T1; verify results contain only T1's event.
4. Call the API with credentials lacking access to T2; verify the system denies access or reveals nothing per security policy.
5. Never allow requests to strip `tenantId` from `@Query` or pass another tenant via a side route.

Repository tests focus on **query filter boundaries**; API/security tests focus on **authorization**. The two test layers complement each other and never replace one another.

When returning "not found" instead of revealing unauthorized access, ensure HTTP responses follow your security policy without letting callers probe whether another tenant's data exists.

## 24. When Can a Broken `@Query` Fail?

A common mistake is believing that if the application boots, every `@Query` method is valid. Depending on Spring Data Cassandra version, driver behavior, repository initialization, and the CQL text, some errors only surface when **the method is actually invoked**:

- Wrong table/column name or unrun migrations.
- Bind argument count or types incompatible with placeholders.
- `WHERE` columns violating partition/clustering key rules.
- Null required key values or malformed `date`/`timestamp` conversions.
- Projection/entity mapping type mismatches.
- Query rejected by Cassandra due to invalid filtering.

Therefore, integration tests should **invoke every critical query method at least once** against real Cassandra with populated fixtures. Booting the Spring context or running mock DAO tests alone cannot prove the server accepts the CQL.

When a codebase has multiple `@Query` methods, track test coverage with a contract table:

| Method | Data Present | Data Absent | Invalid Keys | Paging |
| --- | --- | --- | --- | --- |
| `findExact` | Exact 1 row | `Optional.empty()` | Vary each key part | N/A |
| `findDay` | Right partition & order | Empty `Slice` | Missing tenant/day rejected | First/middle/last pages |
| `findInWindow` | Right interval & limit | Empty `List` | Partition key required | `LIMIT 100` or upgrade to `Slice` |

## 25. Testing on Realistic Data Distributions

A 3–5 row test proves functional behavior, not production readiness. Follow unit/integration tests with workload-focused checks:

- Multiple rows in the same millisecond with different event IDs.
- One quiet device alongside one high-volume device.
- Empty, tiny, and huge UTC daily partitions.
- Midnight-boundary events, TTL/expirations, and late-arriving events.
- Tenants/devices sharing identical UUIDs in other dimensions to catch missing filter predicates.
- Read queries with `LIMIT`/paging under representative traffic.
- p95/p99 latency, timeouts, retries, and partitions touched.

**Never use `findAll()` or partition-less queries to check "whether the table has data"** in large environments. On isolated test fixtures, look up rows by full key or query a known test partition to verify setup.

## 26. Debugging When `@Query` Unexpectedly Returns Empty

When an API appears to "lose data," work through these steps systematically instead of adding `ALLOW FILTERING`:

1. **Log/identify the query ID** and exact `@Query` method executing.
2. **Compare the expected full primary key** against bound arguments: tenant, device, UTC day, event time, event ID.
3. **Check timestamp precision**: confirm both writer and reader truncate to milliseconds.
4. **Inspect the actual schema** with `DESCRIBE TABLE` in `cqlsh` or `system_schema`/driver metadata.
5. **Query directly by full key** in test/staging to separate missing rows from buggy repository methods.
6. **Check consistency and write status**: was the write acknowledged, and are replicas lagging?
7. **Check TTL, deletes, and projection lag** if records have lifecycles.
8. **Inspect paging state** if only later pages drop or duplicate rows.
9. **Compare tenant/device/day fixtures** to spot missing `WHERE` conditions.
10. **Classify exceptions**: server query rejections, timeouts, and genuine empty results are separate states.

When logging, record only necessary identifiers/tracing metadata and permitted timestamps; never log sensitive payloads, passwords, secrets, or unnecessary user details.

An easy-to-miss bug:

~~~text
Writer:
  event_time = 2026-11-25T23:45:00Z
  event_day  = 2026-11-25 UTC

Reader:
  event_time = 2026-11-25T23:45:00Z
  event_day  = 2026-11-26 in local time zone

Result:
  Optional.empty() — syntactically valid query,
  but looking at a different daily partition.
~~~

## 27. Anti-Patterns and Fixes

| Anti-Pattern | Why It Is Wrong | Recommended Fix |
| --- | --- | --- |
| `findExact` binding only `eventId` | Missing partition key and clustering prefix | Pass full key or build a lookup table by ID |
| Calling `findById` with null clustering fields | Incomplete row identity | Write a partition-key list query |
| `@Query` missing tenant in `WHERE` | Risks cross-tenant leaks or invalid queries | Bind complete composite partition key |
| Test suite with only 1 row in 1 partition | Fails to catch dropped key conditions | Multi-tenant, multi-device, multi-day fixtures |
| Using local date instead of UTC | Wrong bucket around midnight | Canonicalize to UTC on writes and reads |
| Passing raw nanosecond `Instant`s | Full key lookup misses stored millisecond timestamp | Truncate to milliseconds per policy |
| Catching all exceptions and returning empty | Masks DB outages as "no data" | Separate system errors from empty results |
| Requiring non-null payload for row existence | Regular column null does not mean row absent | Distinguish entity presence from field presence |
| `findDay` returning an unbounded `List` | Heap/latency spike on large partitions | Use `Slice`, `LIMIT`, and controlled paging |
| Querying multiple days expecting global `ORDER BY` | Ordering holds only within one partition | Read buckets separately and merge in app |
| Counting the entire table to verify non-empty test data | Broad `COUNT(*)` is expensive | Verify by full key or known test partition |
| Adding `ALLOW FILTERING` to make failing tests pass | Hides flawed access patterns behind scans | Fix CQL/schema; avoid arbitrary filtering |

## 28. Hands-on Exercises

### Exercise A — Classifying Empty Results

For `PRIMARY KEY ((tenant_id, device_id, event_day), event_time, event_id)`, classify five scenarios:

1. `findExact` with a full key never written.
2. `findDay` for a brand-new partition with no events.
3. Query `WHERE tenant_id=? AND device_id=?`.
4. Row has `event_type` with `payload=null`.
5. Cassandra times out running `findExact`.

**Hint:** respectively: `Optional.empty()`; empty `Slice`; query missing partition key; entity present with null field; system error/exception.

### Exercise B — Testing Swapped Parameter Order

A developer changes `@Query` to `WHERE tenant_id=?1 AND device_id=?0` while keeping the method signature unchanged. With multi-tenant, multi-device fixtures, which test catches the bug? Why does a single-row database make this bug easy to miss or under-test?

**Hint:** generate distinct IDs and seed rows across multiple partitions; assert exact results and isolation. Verify binding/types directly in integration tests.

### Exercise C — UTC Boundary

Write a test with two events at `23:59:59.999Z` on the 25th and `00:00:00.000Z` on the 26th, then call `findDay` for each day. Why must you never use `ZoneId.systemDefault()` when building `event_day`?

### Exercise D — Equal Timestamp, Different `eventId`

Create two events with identical `tenant, device, day, event_time` and different `event_id`s. Verify both are retrievable via `findExact`, both appear in `findDay`, and their order matches `event_id ASC`.

### Exercise E — Range Query

Seed events at `09:00:00.000Z`, `09:59:59.999Z`, and `10:00:00.000Z`. Call `findInWindow(..., 09:00, 10:00)` and assert it returns exactly the first two events and excludes the third.

### Exercise F — Empty `Slice` and Paging

Seed 5 events in one partition with page size 2. Write the `hasNext()/nextPageable()` loop and verify all 5 IDs arrive with no duplicates and in the right order. Then query an empty partition; what should `hasContent()` and `hasNext()` return?

### Exercise G — Null Field vs. Missing Row

Write an event with `event_type="BATTERY_LOW"` and `payload=null`. Write a test proving `findExact` returns the entity with null payload; then query an absent event ID and prove it returns `Optional.empty()`.

### Exercise H — Missing Keys and Domain Resolution

Product supplies only `eventId` and asks to open event details. Why can't a `@Query` on the device/day table look up by `eventId` alone? Design a lookup table keyed by `eventId` and outline how to test dual-writes, backfills, and idempotent retries.

### Exercise I — Evaluating Data Freshness

Writes use `LOCAL_QUORUM` and reads use `LOCAL_ONE`. Which tests verify mapping/CQL on a stable test cluster? Which tests specifically evaluate lagging replicas, consistency, and read-your-writes? Why can't you assert that `LOCAL_ONE` is always stale?

**Completion Criteria:** You can write `@Query` methods with composite partition keys and clustering columns, test full-key/missing-row/null-field/empty-collection scenarios, paginate with `Slice`, catch missing-key errors, and separate empty results from exceptions.

## 29. Pre-Merge Review Checklist for `@Query`

- [ ] Does `@Query` specify the right table and keyspace?
- [ ] Does the query bind **all partition key components** for the intended access pattern?
- [ ] When fetching one row, are all clustering columns included to form the full primary key?
- [ ] Do `?0, ?1, ...` indices match the Java parameter order exactly?
- [ ] Are `UUID`/`LocalDate`/`Instant` types compatible with CQL migrations?
- [ ] Are daily buckets computed in UTC and timestamps truncated to milliseconds?
- [ ] Does the return type (`Optional`/`List`/`Slice`) match cardinality and pagination needs?
- [ ] Do tests cover existing row, wrong full key, empty partition, and null regular column?
- [ ] Do tests cover multiple tenants/devices/days, UTC boundaries, and colliding timestamps?
- [ ] Do pagination tests cover first/middle/last pages with no duplicates or missing rows?
- [ ] Are timeout/schema exceptions propagated properly instead of swallowed into empty results?
- [ ] Are `ALLOW FILTERING` and `findAll()` avoided as workarounds for missing keys?
- [ ] Have consistency, retention/TTL, and late-arriving data been reviewed?
- [ ] Do integration tests run against real Cassandra and migration-created schemas?
- [ ] Are logs/metrics detailed enough for debugging without exposing payloads or sensitive tenant info?

## References

- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `@Query`, bind parameters, and return types.
- [Spring Data Cassandra — Cassandra Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): `CassandraRepository`, `findById`, and CRUD methods.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): `@PrimaryKeyClass`, `@PrimaryKeyColumn`, entity mapping, and Java types.
- [Spring Data Cassandra — Paging](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `Slice`, `CassandraPageRequest`, and paging state.
- [Apache Cassandra — CQL SELECT](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): partition keys, clustering restrictions, `LIMIT`, and `ALLOW FILTERING`.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven design and partitioning.
- [Java Driver 4 — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/): bind parameters, data types, and CQL execution.
