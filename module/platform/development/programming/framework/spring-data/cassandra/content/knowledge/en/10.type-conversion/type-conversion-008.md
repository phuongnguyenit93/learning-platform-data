# Impact of Type Conversion on Query Predicates

When working with **Apache Cassandra** via **Spring Data Cassandra**, applications rarely use raw CQL types directly across every Java class. For instance, domain code represents statuses with enums, customer IDs with value objects, or timestamps with `Instant`; in Cassandra tables, they are stored as `text`, `uuid`, `timestamp`, or `date`. **Type conversion** bridges these two worlds.

A subtle bug occurs when **the value converted at write time differs from the value converted at query time**. Entities may save cleanly, yet `WHERE` finds no rows; or queries fail because a parameter has an incompatible CQL type. This lesson belongs to the **Type Conversion** chapter of the **SPRING_DATA_CASSANDRA** module, focusing on how converters affect equality predicates, range queries, partition keys, clustering keys, repositories, `CassandraTemplate`, prepared statements, and performance.

## 1. Two conversion directions, one data contract

Distinguish the **domain value** from the **stored value in Cassandra**:

~~~text
                         WRITE PATH
Java EventType.PAID --------------------> CQL text 'paid'
                    writing converter

                         READ PATH
CQL text 'paid' ------------------------> Java EventType.PAID
                    reading converter

                         QUERY PATH
Java EventType.PAID --> CQL bind value 'paid' --> WHERE event_type = ?
~~~

When building a `WHERE` clause, the bound value must have the **matching CQL type and storage representation**. If the writing converter stores `'paid'` while the query path sends `'PAID'` to the `text` column, an equality query can return **zero rows** even though the data exists.

| Concept | Question to answer |
| --- | --- |
| Java domain type | Does code pass `EventType`, `UUID`, `Instant`, or a value object? |
| CQL column type | Does the schema declare `text`, `uuid`, `date`, `timestamp`, `decimal`…? |
| Writing conversion | What CQL value is Java converted into when saving? |
| Reading conversion | What Java type is the CQL value converted back into when reading? |
| Query parameter conversion | Who converts the `WHERE` parameter before binding: Spring Data, the driver, or application code? |
| Query semantics | Which CQL type's comparison rules does Cassandra apply to the **stored value**? |

**Important note:** converters are not functions automatically executed by Cassandra inside `WHERE`. Cassandra compares stored CQL values; type conversion happens on the application/driver side before the query is sent or when results are mapped back to Java.

## 2. Running example: querying events by tenant, day, and type

Suppose an API needs to return the **20 latest events for a tenant on a given day, of a selected event type**. The table is designed specifically for that query:

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS commerce_ks.events_by_tenant_day_type (
    tenant_id   uuid,
    event_day   date,
    event_type  text,
    occurred_at timestamp,
    event_id    uuid,
    details     text,
    PRIMARY KEY ((tenant_id, event_day), event_type, occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    event_type ASC,
    occurred_at DESC,
    event_id DESC
);
~~~

Here:

- **Partition key:** `(tenant_id, event_day)`. Both values must be known to read a specific partition.
- **Clustering columns:** `event_type`, `occurred_at`, `event_id`. Within a partition, rows are grouped by event type and then sorted in descending time order per type.
- **`event_type` column values:** stored as lowercase `text`, e.g., `'created'`, `'paid'`, `'cancelled'`.

Valid key-based query:

~~~sql
SELECT event_type, occurred_at, event_id, details
FROM commerce_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND event_type = ?
LIMIT 20;
~~~

To filter further by timestamp, you can use a range predicate on the `occurred_at` clustering column after the equality predicate on `event_type`:

~~~sql
SELECT event_type, occurred_at, event_id
FROM commerce_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND event_type = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 20;
~~~

**Table trade-off:** the query "20 latest events **regardless of type**" does not get global chronological order just by reading this table, because `event_type` precedes `occurred_at` in the clustering key. That is a query-design trade-off, not a bug a converter can fix.

The datacenter name `dc1` and RF = 3 here are illustrative only; production deployments must use appropriate topology, replication settings, and keyspaces.

## 3. Converting a Java enum to CQL text: an easy mistake to make

On the Java side, we want an enum instead of passing arbitrary strings:

~~~java
public enum EventType {
    CREATED,
    PAID,
    CANCELLED
}
~~~

The storage contract mandates **lowercase text**. Write a single shared conversion utility rather than letting layers independently choose uppercase or lowercase:

~~~java
import java.util.Locale;

public final class EventTypeStorage {
    private EventTypeStorage() {}

    public static String toCql(EventType value) {
        return value.name().toLowerCase(Locale.ROOT);
    }

    public static EventType fromCql(String value) {
        return EventType.valueOf(
                value.toUpperCase(Locale.ROOT)
        );
    }
}
~~~

These two functions illustrate encoding/decoding **for valid values**. In real systems, explicitly define how to handle `null`, unsupported codes, or invalid values instead of silently turning unfamiliar values into another business state.

Use Spring Data `@WritingConverter` and `@ReadingConverter` to map to/from CQL:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class EventTypeWriteConverter
        implements Converter<EventType, String> {
    @Override
    public String convert(EventType source) {
        return EventTypeStorage.toCql(source);
    }
}

@ReadingConverter
public class EventTypeReadConverter
        implements Converter<String, EventType> {
    @Override
    public EventType convert(String source) {
        return EventTypeStorage.fromCql(source);
    }
}
~~~

Register the converters in Spring Data Cassandra configuration using APIs compatible with your project version:

~~~java
@Configuration
public class CassandraConversionConfig {

    @Bean
    CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(
            List.of(
                new EventTypeWriteConverter(),
                new EventTypeReadConverter()
            )
        );
    }
}
~~~

In the snippet above, imports for `Configuration`, `Bean`, `List`, and `CassandraCustomConversions` are omitted for brevity. The purpose of `CassandraCustomConversions` is to inform **Spring Data mapping** about the conversion pair. In a real project, verify the constructor/configuration extension point for your Spring Data/Boot version, avoid creating two competing beans, and avoid dropping existing custom converters.

**Why must both directions stay in sync?** If writes produce `'paid'` while the reading converter only accepts `'PAID'`, reading entities will fail conversion. Conversely, if you customize reads but forget custom writes, enums may be written using a default representation different from expected. Test round trips rather than relying on assumptions about library enum defaults.

## 4. Entity mapping: Java types do not alter the CQL schema

To map Spring Data to the table above, a concise primary key class might look like:

~~~java
@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @CassandraType(type = CassandraType.Name.TEXT)
    @PrimaryKeyColumn(
        name = "event_type", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private EventType eventType;

    @PrimaryKeyColumn(
        name = "occurred_at", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Appropriate constructor, getters/setters, equals/hashCode.
}

@Table("events_by_tenant_day_type")
public class EventRow {
    @PrimaryKey
    private EventKey key;

    @Column("details")
    private String details;
}
~~~

Imports and standard Java boilerplate are omitted. `@CassandraType(type = CassandraType.Name.TEXT)` expresses the expected CQL type for a non-`String` Java property; custom converters control the lowercase **value** when Spring Data performs conversion. Verify this mapping works with your exact Spring Data Cassandra version, especially when a domain type is part of a composite primary key.

**You cannot change an existing schema merely by changing Java types.** If the table declares `event_type text`, Cassandra still requires CQL `text` values. Switching a Java field to an enum does not convert the column on the cluster into a new CQL type. Changing how **clustering/partition key** values are encoded may require migrating or rewriting data and updating every query path.

## 5. How do converters affect `WHERE` parameters?

Suppose a row is stored with `event_type = 'paid'`. These two queries are **not equivalent**:

~~~sql
-- Matches the storage contract:
SELECT *
FROM commerce_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND event_type = 'paid'
LIMIT 20;

-- May miss data because CQL text is case-sensitive:
SELECT *
FROM commerce_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND event_type = 'PAID'
LIMIT 20;
~~~

Do not confuse **Java enum constant names** with **stored CQL text values**. `text` columns compare stored values; Cassandra does not automatically invoke Java converters on the literal `'PAID'`.

**Execution paths have different conversion behaviors:**

| Access path | Who prepares the comparison value? | Notes |
| --- | --- | --- |
| Repository operating with mapped entity/key | Spring Data mapping/conversion per API | Test with actual converters and keys |
| Repository method with `@Query` and simple parameters | Spring Data binding mechanism, depending on parameter mapping and version | Avoid assuming every enum/raw parameter is always custom-converted |
| `CassandraTemplate` with query objects | Mapping layer can convert values based on field metadata | Verify generated CQL/binds and column/property naming |
| Direct Java Driver `CqlSession`/prepared statements | Driver codecs and **the application** | Does not automatically use Spring Data custom converters |
| Literal written directly in CQL | Developer | No Java type conversion happens |

Therefore, to guarantee the right value, you can **explicitly convert to the storage type** at the boundary of a hand-written query. Especially with direct driver queries, never pass an enum into a `text` parameter expecting the driver to know about Spring Data converters.

## 6. Repositories: binding normalized values matching the CQL contract

Example repository returning events for a tenant/day/type:

~~~java
public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Query("""
        SELECT * FROM events_by_tenant_day_type
        WHERE tenant_id = ?0
          AND event_day = ?1
          AND event_type = ?2
        LIMIT 20
        """)
    List<EventRow> recentByType(
        UUID tenantId,
        LocalDate eventDay,
        String storedEventType
    );
}
~~~

The service is responsible for converting `EventType` into `String` per the contract:

~~~java
@Service
public class EventQueryService {
    private final EventRepository repository;

    public EventQueryService(EventRepository repository) {
        this.repository = repository;
    }

    public List<EventRow> recent(
            UUID tenantId,
            LocalDate day,
            EventType eventType) {
        return repository.recentByType(
            tenantId, day, EventTypeStorage.toCql(eventType)
        );
    }
}
~~~

Here, the repository method accepts `String` because the Cassandra column is `text`. We **reuse the exact same** encoding function called by the writing converter, so write and query paths never diverge in casing. This is an explicit choice for hand-written CQL queries; if a method takes an enum directly, verify how your Spring Data version binds enums with custom converters in that specific case.

The snippet uses Java text blocks (Java 15+) and needs appropriate imports and constructors; on older Java, use standard string concatenation. The example assumes the default keyspace is `commerce_ks`; otherwise, qualify the table name or configure the keyspace accordingly.

**Query semantics note:** a properly converted parameter **does not fix** missing `tenant_id` or `event_day`. Cassandra still requires predicates matching the partition key before evaluating clustering keys and comparison values.

## 7. CassandraTemplate and CqlSession: verifying which layer performs conversion

With `CassandraTemplate`, the application can build query objects using `Criteria` and entity mapping. Illustrative example:

~~~java
Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId),
    Criteria.where("event_day").is(day),
    Criteria.where("event_type")
            .is(EventTypeStorage.toCql(eventType))
).limit(20);

List<EventRow> rows = cassandraTemplate.select(query, EventRow.class);
~~~

Class names and imports for `Query`, `Criteria`, and `CassandraTemplate` depend on the corresponding Spring Data API. In this example we **explicitly supply the normalized `text` value**, making query intent clear; still verify how Spring Data maps field/column names and bound types in your actual version.

With the Java Driver, the driver never automatically calls `EventTypeWriteConverter` registered in Spring Data. Convert beforehand:

~~~java
PreparedStatement prepared = session.prepare("""
    SELECT event_type, occurred_at, event_id, details
    FROM commerce_ks.events_by_tenant_day_type
    WHERE tenant_id = ? AND event_day = ? AND event_type = ?
    LIMIT 20
    """);

BoundStatement bound = prepared.bind(
    tenantId,
    day,
    EventTypeStorage.toCql(eventType)
);

ResultSet result = session.execute(bound);
~~~

In this snippet, `session` is `CqlSession`; `tenantId` is `UUID`, `day` is `LocalDate`, and the last parameter is `String`. The driver binds them using codecs compatible with `uuid`, `date`, and `text`. If a CQL column is `uuid` while the application passes a custom object with no matching codec, binding fails **before the query even runs**.

**Distinguish the two layers:** Spring Data **converters** map domain values; Java Driver **codecs** encode/decode driver-supported Java types to/from CQL types. A Spring Data custom converter does not automatically become a driver codec, and registering a driver codec does not automatically fix all Spring Data mappings.

## 8. Conversions affect both equality and range queries

`WHERE col = ?` and `WHERE col >= ?` have different requirements. Equality needs a **stable canonical representation**; range queries also require **order preservation** if CQL comparisons are meant to match Java comparisons.

Suppose a system stores quantities:

| Logical value | Stored as CQL numeric type | Stored as unpadded text |
| --- | --- | --- |
| 2 | `2` | `'2'` |
| 10 | `10` | `'10'` |
| 100 | `100` | `'100'` |

Numeric comparison orders them `2 < 10 < 100`. Lexicographical string comparison cannot be assumed to match numeric order: for example, `'10'` precedes `'2'` in string order. Therefore, when numeric range queries are needed, **prefer an appropriate numeric CQL column**. Do not just add an `Integer -> String` converter and expect `>` to retain numeric meaning.

Similarly:

- Storing timestamps as `timestamp` is far better than inconsistent date/time strings when time-range comparisons are required.
- Version strings like `v2` and `v10` stored as `text` do not naturally follow semantic version ordering.
- Date strings formatted as `'dd/MM/yyyy'` do not support lexicographical range queries; use `date` or a deliberately designed, tested encoding.
- If a pre-storage transformation is **non-monotonic** (hashing, arbitrary encoding, truncation), range queries over transformed values lose meaning.

**CQL still constrains `WHERE` structure.** Even when a converter preserves ordering, Cassandra only supports range predicates where partition/clustering keys or indexes and cluster version features permit them. Converters do not unlock arbitrary filtering like a relational database.

## 9. Timestamps, timezones, and day buckets

Another common bug is converting timestamps while **losing timezone or precision**. Suppose CQL declares:

~~~sql
occurred_at timestamp,
event_day   date
~~~

In Java, choose `Instant` for absolute timestamps and `LocalDate` for date buckets:

~~~java
Instant occurredAt = incomingEvent.occurredAt();
LocalDate eventDay = occurredAt
        .atZone(ZoneOffset.UTC)
        .toLocalDate();
~~~

At write time, the writer computes `eventDay` in **UTC**. At query time, the reader must compute the bucket using the **exact same rule**. If the writer uses UTC dates while the reader computes dates in a local timezone, an event near 00:00 can land in a different partition than where the reader searches.

**Range query boundaries:** convert start/end boundaries into the same reference frame, typically UTC `Instant`:

~~~java
Instant from = requestStart.atZone(zone).toInstant();
Instant to   = requestEnd.atZone(zone).toInstant();
// Process the [from, to) interval and determine the overlapping event_day partitions.
~~~

With CQL `timestamp`, remember that Cassandra/driver storage precision may be **millisecond-level**, whereas Java `Instant` holds nanoseconds. Two close Java values may not retain nanosecond differences after a round trip. Exact equality on timestamps must be verified; where appropriate, use half-open ranges `>= from AND < to` and normalize precision per your data contract.

**Do not confuse conversion errors with partition errors:** even when timestamps bind properly, a query missing partition key components will still be rejected by Cassandra or force unwanted scans.

## 10. Key conversions: stricter determinism requirements

For **partition keys** or **clustering keys**, converter consistency is especially critical. Keys determine partition routing, data placement, and row uniqueness.

A converter producing key values must be:

1. **Deterministic:** the same domain value always yields the same CQL value, independent of current time, OS locale, or random state.
2. **Stable across versions:** changing storage formats requires a migration and read/write compatibility plan.
3. **Free of unintended collisions:** two distinct domain values must not accidentally collapse into the same CQL key.
4. **CQL-type accurate:** a `uuid` key must bind in a form accepted by the driver/Cassandra, never mixed up with `text`.
5. **Consistent in normalization:** if IDs are case-insensitive, both write and query paths must apply the same rule; if IDs are case-sensitive, never silently lowercase them.

Dangerous example: previously a converter stored `ORDER_PAID` as `'paid'`; a new release changes it to `'payment_completed'` without migrating old data. Old rows retain the clustering value `'paid'`, while new queries search only for `'payment_completed'`. Data appears to "vanish" from results even though it was never deleted.

For statuses **that change over time**, if the status is part of the primary key, changing status means **changing the row's key**. Cassandra does not automatically "move a row" across clustering or partition keys just by mutating a Java property; business logic may need to write a new row, delete the old row, and handle related consistency concerns. Consider a dedicated read table or immutable event types if requirements differ.

## 11. Nulls, invalid values, and one-way conversions

Never let a converter silently "heal" invalid data in a way that alters query meaning.

| Situation | Potential consequence | How to handle |
| --- | --- | --- |
| Writing converter returns `null` for a key | Cannot construct/bind a valid primary key | Validate early; never treat null as an ordinary key |
| Reading converter fails on legacy value | Query succeeds yet entity materialization fails | Implement V1/V2 compatibility or run migration |
| Lossy normalization | Two distinct keys collide on the same text | Normalize only when consistent with domain identity |
| New enum unknown to older service | Older service reads new data and crashes | Plan compatible rollout and test both versions |
| Hand-written CQL literal differs from writing converter | Empty results despite rows existing in the table | Share codec/normalization logic when building queries |
| Only reading converter registered | Writes and queries may use mismatched formats | Verify writes, reads, bindings, and round trips |

For `null` values, Spring Data or the driver may handle nulls before calling a converter depending on the API; never base critical business logic on assuming "the converter is always invoked even for null". For key columns, validate values **before building queries or entities**.

## 12. Performance: converters do not change the data model

Type conversion incurs Java-layer CPU cost and affects bytes transferred through the driver, yet most Cassandra cost remains tied to **partition keys, row scan ranges, tombstones, consistency, paging, and replica load**.

Example:

~~~sql
-- Matches key: tenant/day, then event_type.
SELECT event_id, occurred_at
FROM commerce_ks.events_by_tenant_day_type
WHERE tenant_id = ? AND event_day = ? AND event_type = ?
LIMIT 20;

-- Missing tenant/day; does not fit this table's partitioning.
SELECT event_id
FROM commerce_ks.events_by_tenant_day_type
WHERE event_type = 'paid';
~~~

Successfully converting `EventType.PAID -> 'paid'` does not make the second query route properly. Adding `ALLOW FILTERING` is also not a fix for data models under heavy workloads.

Performance guidelines:

- **Partition first:** ensure `WHERE` provides full partition keys; align clustering columns with range/sort patterns.
- **Bound row counts:** use `LIMIT` and driver paging; do not treat page size as a fix for oversized partitions.
- **Measure size and distribution:** when a converter encodes an object into large text, storage and network transfer sizes grow.
- **Choose consistency thoughtfully:** RF and consistency levels control replica acknowledgments; they do not normalize converter values.
- **Avoid heavy converters on hot paths:** repeated expensive encoding/parsing should be benchmarked; avoid network lookups or blocking calls inside converters.
- **Watch parsing errors:** a mapping error on a single row can fail an entire repository or reactive pipeline.

When using `ReactiveCassandraRepository` or `ReactiveCassandraTemplate`, converters still run during reads and writes. Returning `Mono`/`Flux` does not make a CPU-heavy converter cheap, nor does it allow CQL to support extra query predicates.

## 13. End-to-end testing for a custom converter

Unit testing `toCql` and `fromCql` alone is necessary but insufficient. Test from **actual writes to actual queries** against a test environment with a production-like schema:

1. **Schema:** confirm `event_type` is `text` and sits in the clustering key in the right order; confirm entity mapping matches.
2. **Round trip:** write an entity with `EventType.PAID`, read back by full primary key; the returned Java value must still be `PAID`.
3. **Query predicate:** invoke the repository query with `EventTypeStorage.toCql(PAID)`; verify the written row is found.
4. **Negative case:** test literal `'PAID'` in CQL and verify it does not match `'paid'` (in a controlled dataset).
5. **Driver bind:** prepare CQL with `?` and verify binding `UUID`, `LocalDate`, and `String` with exact types.
6. **Range:** use `Instant` and `[from, to)`; test boundary timestamps and UTC day boundaries.
7. **Versioning:** read data written by older converters using new code; handle values no longer present in the enum.
8. **Paging:** fetch subsequent pages with the same CQL and parameters; paging state is bound to the same query without changing conversion between pages.

Tests should verify the **actual stored CQL value**, not merely compare two Java objects passed through the same converter. For example, query the table directly with the driver to verify `event_type = 'paid'` was actually persisted.

### Quick test matrix

| Test | Java input | Expected CQL form | Outcome |
| --- | --- | --- | --- |
| Write event type | `EventType.PAID` | `'paid'` | Write succeeds |
| Read entity | `'paid'` | `EventType.PAID` | Accurate round trip |
| Query by type | `PAID` via encode helper | `WHERE event_type = 'paid'` | Row found |
| Query without encoding | Literal `'PAID'` | Does not match `'paid'` | No matching row returned |
| Query missing partition key | Event type only | Cannot route to a single partition | Must redesign access path |
| Timestamp query | UTC `Instant` | Bind `timestamp` at proper precision | Accurate range filtering |

## 14. Common misconceptions

| Misconception | What to understand instead |
| --- | --- |
| "Converters apply automatically to every `?` placeholder." | Only when the **execution path** integrates the corresponding mapping/conversion; direct driver calls do not use Spring Data converters. |
| "Enum `PAID` and text `'paid'` are always equal." | CQL compares stored text values; case differences change results. |
| "Converters can change partition keys without affecting old data." | Post-conversion key values determine logical placement; changing encoding requires migration or compatibility logic. |
| "Numbers stored as text still range-query like numbers." | Lexicographical order differs from numeric order; choose an appropriate CQL numeric type. |
| "`@Query` is CQL so converters always transform literals inside it." | Literals embedded in CQL strings do not pass through Java converters. |
| "Converters let `WHERE` filter on any field." | Cassandra still enforces partition/clustering/index rules. |
| "Reactive repositories fix conversion bugs automatically." | Reactive changes the I/O model, not data, keys, or schemas. |
| "Testing the converter class alone is enough." | You must verify write paths, read paths, and **actual bound parameters**. |

## 15. Self-check

**Question 1.** A converter writes `OrderStatus.PAID` as `'paid'`. Will a `@Query` hardcoding `WHERE status = 'PAID'` find the row?

**Answer:** No. Text values are case-sensitive; literals do not pass through Java converters. The query must use the exact stored representation, e.g., `'paid'`.

**Question 2.** Why must a writing converter for a partition key be deterministic and stable across new deployments?

**Answer:** Because the conversion output determines the key/partition and how queries locate rows. Changing the encoding without migration causes new readers to look up a different key than old data.

**Question 3.** An application stores prices as text `'2'` and `'10'`. Can lexicographical comparison guarantee `2 < 10`?

**Answer:** No. String ordering does not match numeric ordering; store an appropriate CQL numeric type for range queries.

**Question 4.** Using `CqlSession` directly and binding a Java enum into a `text` column—will the driver automatically find a `@WritingConverter` registered in Spring Data?

**Answer:** No. You must bind a Java type supported by a driver codec (such as normalized `String`) or configure an appropriate driver-level codec/parameter preparation.

**Question 5.** The converter transforms the value properly, yet CQL only specifies `WHERE event_type = ?` on `events_by_tenant_day_type`. Why is the query still invalid/wrong?

**Answer:** The table's partition key is `(tenant_id, event_day)`; filtering only on a clustering column does not identify a partition, so the query violates the access pattern. Conversion does not alter Cassandra's partitioning rules.

---

**Key takeaway:** type conversion alters the **value representation** Cassandra receives when storing and comparing data. For `WHERE` predicates, use the matching CQL type and the exact same encoding rules as writes; for **range queries**, preserve ordering semantics; for **partition/clustering keys**, ensure determinism and version compatibility. Spring Data Cassandra assists with mapping, yet never replaces query-driven table design, parameter normalization, paging, and real CQL testing.
