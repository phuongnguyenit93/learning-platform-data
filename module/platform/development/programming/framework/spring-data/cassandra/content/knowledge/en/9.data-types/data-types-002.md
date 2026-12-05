# UUID, timeuuid, and Identifier Types

## 1. Why Does Identifier Type Affect Cassandra Design?

In a system built with **Spring Data Cassandra**, an identifier does more than distinguish business objects. When an identifier participates in the **partition key** or **clustering key** of an Apache Cassandra table, its data type and generation strategy directly affect load distribution, lookup capability, display ordering, and API pagination.

For example, an application recording device measurements has two requirements:

- Look up a specific record by `readingId`.
- List a device's records for a given day, newest first.

These two requirements can lead to **two query-driven tables** even though both use the same identifier:

```mermaid
flowchart LR
    A["Measurement data with readingId"] --> B["readings_by_id<br/>PRIMARY KEY (reading_id)"]
    A --> C["readings_by_device_day<br/>PRIMARY KEY ((device_id, day_bucket), reading_id)"]
    B --> D["GET /readings/{readingId}"]
    C --> E["GET /devices/{id}/readings?day=..."]
```

Choosing `uuid`, `timeuuid`, `text`, or `bigint` must stem from **identifier semantics**, **ID generation rules**, and **data access paths**, not merely because a type can store the value.

## 2. Comparing Common Identifier Types

| CQL Type | Common Java Type | Characteristics | Best Suited For |
| --- | --- | --- | --- |
| `uuid` | `java.util.UUID` | 128-bit UUID value; does not necessarily carry time information | Object, tenant, customer, or order IDs; exact-match lookups |
| `timeuuid` | `java.util.UUID` | **Version 1** UUID containing a time component; Cassandra orders and compares it chronologically | Events ordered by creation time within a partition |
| `text` / `varchar` | `String` | Business-defined or externally issued identifier; flexible but requires normalization | SKU, country code, external ID, formatted order codes |
| `ascii` | `String` | ASCII-only string; not for Unicode characters | Technical IDs restricted to ASCII by a fixed contract |
| `bigint` | `Long` | 64-bit signed integer | Numeric IDs issued by another system, sequences/distributed IDs managed outside Cassandra |
| `int` | `Integer` | 32-bit signed integer | Category keys or small known value sets; avoid for continuously growing ID counters |
| `varint` | `BigInteger` | Variable-length integer | Specialized large numeric identifiers; uncommon as application keys |

**There is no single best identifier type for every API.** `uuid` and `timeuuid` are typically convenient when the system needs distributed ID generation; `text` fits when IDs have a stable business structure; `bigint` fits when an external ID generator already exists. Cassandra's guarantees around uniqueness, ordering, and queryability still depend on the **entire primary key**.

In particular, `timestamp` represents a point in time and **does not guarantee uniqueness on its own**. Multiple events can occur at the exact same timestamp. When you need both chronological ordering and a unique tie-breaking ID, you can use `timeuuid` as a clustering column or pair `timestamp` with a separate `uuid`.

## 3. The `uuid` Type: Time-Independent 128-Bit Identifiers

### 3.1. UUIDs and UUID Versions

A UUID is 128 bits long, typically displayed as a string of hyphen-separated hex groups:

```text
550e8400-e29b-41d4-a716-446655440000
```

Java represents UUIDs with `java.util.UUID`; CQL provides the `uuid` type. A common variant is **UUID version 4 (UUIDv4)**, generated from an appropriate random source, allowing independent processes to generate IDs with an extremely low collision probability without calling a centralized sequence generator.

```java
import java.util.UUID;

UUID orderId = UUID.randomUUID();
System.out.println(orderId);
System.out.println(orderId.version()); // Typically 4
```

`UUID.randomUUID()` in Java generates a version 4 UUID. There is no absolute mathematical guarantee that UUIDs generated across all systems will never collide; if the business requires **conditional checks upon creation**, combine Cassandra lightweight transactions (LWT) with an appropriate idempotency mechanism.

**Do not assume every UUID is time-ordered.** UUIDv4 carries no creation timestamp; sorting by UUIDv4 values does not sort by creation time. Other time-carrying UUID generations, such as UUIDv7, also do not automatically become the CQL `timeuuid` type (which enforces rules specific to version 1 UUIDs).

### 3.2. Storing and Querying UUIDs with CQL

```sql
CREATE TABLE IF NOT EXISTS orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text
);

INSERT INTO orders_by_id (order_id, customer_id, created_at, status)
VALUES (
    550e8400-e29b-41d4-a716-446655440000,
    11111111-1111-4111-8111-111111111111,
    '2026-11-25T08:00:00Z',
    'PENDING'
);

SELECT order_id, customer_id, created_at, status
FROM orders_by_id
WHERE order_id = 550e8400-e29b-41d4-a716-446655440000;
```

In the table above, `order_id` is the **sole partition key**; queries knowing `order_id` locate the partition directly. Cassandra also provides the CQL `uuid()` function to generate a random UUID; applications usually **generate the ID before writing** if they need to return it to the caller or perform multiple writes with the same identifier.

```sql
-- Valid for a uuid column; the ID is generated during CQL execution.
INSERT INTO orders_by_id (order_id, customer_id, status)
VALUES (uuid(), 11111111-1111-4111-8111-111111111111, 'PENDING');
```

The drawback of generating the ID inside `INSERT` is that the application does not immediately know the generated value to return in the response or update other read tables. For a `POST /orders` API, the cleaner choice is usually generating `orderId` in the service layer, using that same ID across write statements, and returning it to the client.

### 3.3. UUIDv4 in a Partition Key: Benefits and Limitations

If every order has a UUIDv4 as the partition key of `orders_by_id`, random keys prevent all new orders from funneling into a single partition key value. However:

- That does not mean **all** queries are evenly distributed: an `orders_by_customer` table partitioned by `customer_id` can still suffer a hot partition if one customer places too many orders.
- Knowing only `orderId` lets you read one exact order from the lookup table, but cannot automatically fetch "the 20 most recent orders for a customer." You need a table with partition/clustering keys designed for list queries.
- Hard-to-guess UUIDs **are not an authorization mechanism**. The API must still authenticate callers and enforce object access permissions by tenant/user.

## 4. The `timeuuid` Type: Version 1 UUID with Time Information

### 4.1. Key Differences

In Cassandra, `timeuuid` is specifically for **version 1 UUIDs**. A UUIDv1 embeds a timestamp component with 100-nanosecond resolution along with fields that disambiguate generated IDs. Consequently, Cassandra can **sort and compare `timeuuid` values by UUID timestamp**.

```text
uuid (e.g., UUIDv4):
  order_id = 550e8400-e29b-41d4-a716-446655440000
  Creation time order cannot be inferred from the ID.

timeuuid (UUIDv1):
  reading_id = Version 1 UUID generated at write time
  Supports ORDER BY / time-range comparisons when used as a clustering column.
```

`timeuuid` can map to the **same Java `UUID` type** as `uuid`, but the difference lies in the **CQL type and UUID version**. A `UUID.randomUUID()` in Java produces v4, so **it must not be used for a `timeuuid` column**: it violates the version rule Cassandra requires for `timeuuid`.

| Criterion | `uuid` holding UUIDv4 | `timeuuid` holding UUIDv1 |
| --- | --- | --- |
| Java object | `UUID` | `UUID` |
| Does the ID carry a timestamp? | No | Yes, reflecting UUIDv1 generation time |
| CQL ID generation | `uuid()` | `now()` |
| Java ID generation | `UUID.randomUUID()` | **Time-based UUIDv1** generator, e.g., Cassandra Java Driver utility |
| Suitable as an exact-lookup ID | Yes | Yes |
| Supports time-range filtering on clustering column | Not based on UUIDv4 time | Yes, via comparisons and `minTimeuuid`/`maxTimeuuid` functions |
| Guarantees absolute real-world event order across machines? | No | **No**; clock skew and ID issuance timing still matter |

The timestamp bits in UUIDv1 do not mean Cassandra knows the exact **business occurrence time**. If an event occurs at 08:00, arrives at the server at 10:00, and gets a `timeuuid` generated at 10:00, the ID reflects the **10:00** generation time, not the 08:00 event time. When you need the original event timestamp, store an additional `occurred_at timestamp` column and design read paths accordingly.

### 4.2. Generating `timeuuid`

Cassandra provides the CQL `now()` function, which returns a `timeuuid` at ID generation time:

```sql
CREATE TABLE IF NOT EXISTS readings_by_device_day (
    device_id uuid,
    day_bucket date,
    reading_id timeuuid,
    temperature double,
    PRIMARY KEY ((device_id, day_bucket), reading_id)
) WITH CLUSTERING ORDER BY (reading_id DESC);

INSERT INTO readings_by_device_day (
    device_id, day_bucket, reading_id, temperature
)
VALUES (
    11111111-1111-4111-8111-111111111111,
    '2026-11-25',
    now(),
    26.4
);
```

**`now()` here is different from Cassandra's internal `WRITETIME` metadata.** `now()` generates a UUIDv1 stored in the `reading_id` column itself; Cassandra's write timestamp is a separate mechanism used for per-cell conflict resolution.

When you need to know `readingId` **before** writing, generate the UUIDv1 on the application side. For example, using Cassandra Java Driver 4.x utilities:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.uuid.Uuids;

UUID readingId = Uuids.timeBased();
if (readingId.version() != 1) {
    throw new IllegalStateException("readingId must be a version 1 UUID");
}
```

The example using **`Uuids.timeBased()`** illustrates the Java Driver's UUIDv1 generator; when selecting a specific driver version in a project, verify the actual package/API available in your dependency. Regardless of whether the client or server generates the ID, align the time convention with `day_bucket` and account for clock skew across producers.

### 4.3. `timeuuid` Fits Best as a Clustering Key

In `readings_by_device_day`, rows are grouped by:

```text
Partition key = (device_id, day_bucket)
Clustering key = reading_id timeuuid DESC
```

The application can read the **50 latest records for a device on a given day**:

```sql
SELECT reading_id, temperature
FROM readings_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-25'
LIMIT 50;
```

The returned order follows the defined clustering order, newest first by UUIDv1 time. No extra `ORDER BY` is required when the table's default clustering order already matches the query.

Conversely, if you use a table:

```sql
CREATE TABLE readings_by_id (
    reading_id timeuuid PRIMARY KEY,
    device_id uuid,
    temperature double
);
```

then looking up **by a complete `reading_id`** remains efficient. However, since `timeuuid` is the **sole partition key**, you cannot rely on the ID's timestamp range to read "all records within one hour" like a clustering range scan. To query by device and time, design an appropriate partition key and place `timeuuid` in a suitable clustering column.

## 5. Time-Range Queries with `minTimeuuid` and `maxTimeuuid`

Cassandra provides `minTimeuuid(timestamp)` and `maxTimeuuid(timestamp)` to create **boundary values for comparisons** against a `timeuuid` column. These boundary values are not real event IDs and **should never be stored in a column as an identifier**.

Example reading data for a device from 09:00 (inclusive) to 10:00 (exclusive) UTC:

```sql
SELECT reading_id, temperature
FROM readings_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-25'
  AND reading_id >= minTimeuuid('2026-11-25T09:00:00Z')
  AND reading_id < minTimeuuid('2026-11-25T10:00:00Z')
LIMIT 100;
```

This predicate locates **a single partition** first using `(device_id, day_bucket)`, then performs a range scan on the clustering column `reading_id`. Using the half-open interval convention **`[from, to)`** keeps boundaries clean between adjacent time windows.

Common boundary patterns:

| Intent | Condition on `reading_id` |
| --- | --- |
| From timestamp T, including all IDs at T | `reading_id >= minTimeuuid(T)` |
| After T, excluding all IDs at exact time T | `reading_id > maxTimeuuid(T)` |
| Before T, excluding all IDs at exact time T | `reading_id < minTimeuuid(T)` |
| Up to T, including all IDs at T | `reading_id <= maxTimeuuid(T)` |

Boundary functions should only be used in **comparison predicates**. Never use `minTimeuuid(...)` or `maxTimeuuid(...)` to generate an ID for a new event. Input timestamp precision, representation resolution, and Cassandra version behavior should also be tested against boundary data.

If you need to extract the timestamp from a `timeuuid`, use:

```sql
SELECT reading_id,
       toTimestamp(reading_id) AS generated_at,
       temperature
FROM readings_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-25'
LIMIT 50;
```

`toTimestamp` converts the time portion of a UUIDv1 into a CQL `timestamp`. It **does not invent a business timestamp** and does not mean `generated_at` always equals the time the sensor recorded the event. If you must preserve both occurrence time and ingestion time, store them in separate `timestamp` columns.

### Important Limitation When Querying Time Ranges

A `timeuuid` predicate only helps when the **primary access path is valid**. If `reading_id` is a clustering column, the `WHERE` clause must still supply the full partition key defined in the schema. Cassandra does not automatically provide a cluster-wide time index just because a column has type `timeuuid`.

For data spanning multiple days, the service must query the corresponding partitions and merge the results. An API-level cursor across multiple partitions needs to track the day/bucket and corresponding paging state; you cannot assume a single CQL query's paging state acts as an offset across the entire history.

## 6. Two Ways to Model Time and Identifiers: `timeuuid` vs `timestamp + uuid`

The same event-history use case can be modeled with two schemas:

**Option A: A single `timeuuid` as the clustering key**

```sql
CREATE TABLE events_by_device_day_timeuuid (
    device_id uuid,
    day_bucket date,
    event_id timeuuid,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

**Option B: Time separated from UUID**

```sql
CREATE TABLE events_by_device_day_timestamp (
    device_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

| Criterion | Option A: `timeuuid` | Option B: `timestamp + uuid` |
| --- | --- | --- |
| Where time ordering lives | Embedded inside UUIDv1 | Separate `occurred_at` column |
| ID type | Must use UUIDv1 on write | Can use UUIDv4 for `event_id` |
| Time-range queries | Compare `timeuuid` using `minTimeuuid`/`maxTimeuuid` | Range predicates on clustering column `occurred_at` |
| Late-arriving events | ID reflects UUIDv1 creation time if assigned at ingest | Can store the actual occurrence time |
| Multiple events with identical timestamp | Other UUIDv1 fields help disambiguate IDs | `event_id` distinguishes rows sharing the same timestamp |
| Pre-write ID generation | Requires a UUIDv1 generator | `UUID.randomUUID()` is usually sufficient |

**Choose Option A** when the ID issuance time is the meaningful timestamp for event ordering and the application wants a single clustering key. **Choose Option B** when business occurrence time must be strictly separated from ingestion time, when ingesting historical/late events, or when UUIDv4 is already standardized across the system.

In both schemas, **`day_bucket` must stay consistent with the timestamp used for querying**. If buckets are computed from `occurred_at` while `event_id` is assigned at ingestion several days later, the order within a partition no longer reflects business occurrence order. Document the bucketing rule in the service layer and test late-arriving events.

## 7. Mapping `uuid` and `timeuuid` with Spring Data Cassandra

### 7.1. Entity with a Single `uuid` Key

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    protected OrderById() {
    }

    public OrderById(UUID orderId, String status) {
        this.orderId = orderId;
        this.status = status;
    }

    public UUID getOrderId() {
        return orderId;
    }

    public String getStatus() {
        return status;
    }
}
```

Repository:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
```

The ID field has `@PrimaryKey` of type `UUID`; the repository's ID generic parameter is **also `UUID`**. Spring Data does not automatically call `UUID.randomUUID()` on save. The application must assign a valid ID before calling `save`.

### 7.2. Composite Key Containing a `timeuuid` Clustering Column

For `readings_by_device_day`, use `@PrimaryKeyClass` and `@PrimaryKeyColumn`:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class ReadingKey implements Serializable {

    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "day_bucket", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate dayBucket;

    @PrimaryKeyColumn(
        name = "reading_id", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID readingId; // CQL timeuuid; must pass a version 1 UUID.

    protected ReadingKey() {
    }

    public ReadingKey(UUID deviceId, LocalDate dayBucket, UUID readingId) {
        this.deviceId = Objects.requireNonNull(deviceId);
        this.dayBucket = Objects.requireNonNull(dayBucket);
        this.readingId = Objects.requireNonNull(readingId);

        if (readingId.version() != 1) {
            throw new IllegalArgumentException("readingId must be a UUIDv1");
        }
    }

    public UUID getDeviceId() {
        return deviceId;
    }

    public LocalDate getDayBucket() {
        return dayBucket;
    }

    public UUID getReadingId() {
        return readingId;
    }

    @Override
    public boolean equals(Object value) {
        if (this == value) {
            return true;
        }
        if (!(value instanceof ReadingKey other)) {
            return false;
        }
        return deviceId.equals(other.deviceId)
            && dayBucket.equals(other.dayBucket)
            && readingId.equals(other.readingId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(deviceId, dayBucket, readingId);
    }
}
```

The entity uses **one** `@PrimaryKey` field holding the key class:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("readings_by_device_day")
public class ReadingByDeviceDay {

    @PrimaryKey
    private ReadingKey key;

    @Column("temperature")
    private Double temperature;

    protected ReadingByDeviceDay() {
    }

    public ReadingByDeviceDay(ReadingKey key, Double temperature) {
        this.key = key;
        this.temperature = temperature;
    }

    public ReadingKey getKey() {
        return key;
    }

    public Double getTemperature() {
        return temperature;
    }
}
```

The repository ID type is the **entire key class**, not just `UUID readingId`:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface ReadingRepository
        extends CassandraRepository<ReadingByDeviceDay, ReadingKey> {

    @Query("""
        SELECT * FROM readings_by_device_day
        WHERE device_id = ?0 AND day_bucket = ?1
        LIMIT ?2
        """)
    List<ReadingByDeviceDay> findLatest(
            UUID deviceId, LocalDate dayBucket, int limit);
}
```

`findById(new ReadingKey(...))` fetches **one exact row** by the full primary key. `findLatest(deviceId, day, limit)` queries **multiple rows within one partition**. You cannot replace `findLatest` with `findById(readingId)` when the table has a composite key like this.

Even though `readingId` in Java is `UUID`, the actual data type is determined by the **CQL column `reading_id timeuuid`**. Spring Data mapping **does not automatically convert UUIDv4 to UUIDv1** and does not infer the UUID version from the field name.

### 7.3. Using `CassandraTemplate` or Direct CQL

Spring Data Cassandra can map the same entity via `CassandraTemplate` alongside repositories. When custom CQL is needed, use **bind parameters / prepared statements** instead of concatenating client-supplied IDs or timestamps into CQL strings.

Example CQL requiring parameter binding:

```sql
SELECT reading_id, temperature
FROM readings_by_device_day
WHERE device_id = ?
  AND day_bucket = ?
  AND reading_id >= minTimeuuid(?)
  AND reading_id < minTimeuuid(?)
LIMIT 100;
```

If the chosen driver/CQL version does not support passing a timestamp directly into the function via a bind marker, construct the boundary values with the driver's utility API and bind the resulting `timeuuid` values. Test prepared statement validity and bind parameter types against the exact Cassandra version in use; **never concatenate raw input timestamps directly to work around a binding error**.

## 8. API Design and Pagination When Using Time-Based IDs

Example endpoint:

```http
GET /devices/11111111-1111-4111-8111-111111111111/readings?day=2026-11-25&limit=50
```

The response can return both the ID and the extracted timestamp:

```json
{
  "items": [
    {
      "readingId": "<timeuuid-v1>",
      "generatedAt": "2026-11-25T09:30:00Z",
      "temperature": 26.4
    }
  ],
  "nextCursor": "<opaque-token>"
}
```

In this JSON example, `"<timeuuid-v1>"` and `"<opaque-token>"` are illustrative placeholders, **not valid UUIDs or cursors**.

When designing the API:

1. **Parse and validate:** accept standard UUID strings and parse them into `UUID` in Java; if the CQL field requires `timeuuid`, verify `.version() == 1` before writing.
2. **Scope partitions:** require `deviceId`, day, or a reasonable time window to identify the partition. If only `readingId` is known, use a dedicated ID lookup table or designed metadata—do not scan the history table.
3. **Ordering:** clearly state "newest by `timeuuid` generation time," which does not automatically mean "newest by business occurrence time" when late-arriving data exists.
4. **Paging:** use Cassandra's `Slice`/paging state along a single appropriate read path; the cursor returned by the API should be an opaque token bound to tenant, device, bucket, filters, and sort order.
5. **Multiple buckets:** APIs reading across multiple days must merge results in order and maintain state across partitions; there is no cheap offset to jump to an arbitrary page.
6. **Authorization:** hard-to-guess IDs do not eliminate the need for authentication and resource access checks.

### `timeuuid` and Ordering Consistency

A UUIDv1 is typically issued using the clock of the ID-generating host. If multiple machines experience clock skew, `timeuuid` values do not necessarily reflect the order in which **Cassandra received requests**, the commit time, or the business order.

Additionally, while an API paginates across pages during concurrent inserts or deletes, paging state does not guarantee a static snapshot of the entire table. Define display rules for newly arriving records, especially at the boundary between two days or across multiple buckets.

## 9. Common Errors and How to Detect Them

| Error | Symptom | Fix |
| --- | --- | --- |
| Writing `UUID.randomUUID()` into a `timeuuid` column | UUIDv4 is rejected by a column requiring UUIDv1 | Use a UUIDv1 generator or change the schema to `uuid` if time is not needed in the ID |
| Assuming `uuid` always sorts chronologically | List is out of creation order | Use a `timestamp` or `timeuuid` clustering column as appropriate |
| Using `timeuuid` as the partition key and filtering a table-wide timestamp range | Query lacks a partition-routed access path | Partition by device/tenant + bucket, with `timeuuid` in clustering |
| Using `now()` when the domain needs original occurrence time | Late-arriving events appear out of order | Store `occurred_at` and key by business time |
| Storing `minTimeuuid()` output as a real ID | Boundary IDs are not meant to identify events | Use `minTimeuuid`/`maxTimeuuid` only in comparison predicates |
| Forgetting `day_bucket` in queries | Missing part of the partition key | Compute the bucket and supply the full partition key |
| Calling `findById(readingId)` on a composite-key repository | Repository ID type mismatch and missing key components | Use the full `ReadingKey` or add an ID lookup table |
| Treating `uuid` and `timeuuid` identically because both map to Java `UUID` | UUID version errors on write | Check the actual DDL and validate IDs against the CQL type |
| Treating UUIDs as security tokens | Anyone possessing an ID can access unauthorized objects | Enforce authentication and authorization independently |
| Relying on `timeuuid` alone to paginate across multiple partitions | Missing/duplicate items or wrong merged order | Design stateful multi-partition merging and API-level cursors |
| Assuming all nodes have perfectly synchronized clocks | Global ordering violates expectations | Measure clock skew, clarify the time source, and store business timestamps |

### Verifying Types Directly Against Real Data

Before modifying a repository, inspect the table DDL and run CQL:

```sql
-- In cqlsh:
DESCRIBE TABLE readings_by_device_day;

SELECT reading_id, toTimestamp(reading_id) AS generated_at
FROM readings_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-25'
LIMIT 10;
```

`DESCRIBE TABLE` is a **cqlsh** command, not standard CQL sent directly through the Java Driver. After confirming the schema and data, test via your repository/`CassandraTemplate`, especially with boundary timestamps and nearly simultaneous records.

## 10. Practice: Choosing ID Types for Three Requirements

### Scenario A: Order Lookup by ID

The application receives `GET /orders/{orderId}` and does not need to infer time from the ID. You can use `uuid` with UUIDv4 as `PRIMARY KEY` for `orders_by_id`. Explain why this table alone cannot find all recent orders for a customer.

### Scenario B: Device Event History

An API displays a device's 50 most recent events for a day. Design a table with partition key `(device_id, day_bucket)` and clustering column `event_id timeuuid DESC`; write CQL to fetch events between 08:00 and 09:00 UTC using `[from, to)` bounds.

Then answer: when a device emits an event at 08:00 that the system receives at 09:30, if `timeuuid` is generated at 09:30, which timestamp is the API sorting by? If sorting must reflect the device's actual event time, how would you revise the schema?

### Scenario C: Externally Issued IDs

An external payment system issues codes like `"PAY-2026-000123"` or `1234567890123`. Consider `text` or `bigint` depending on the data contract. Do not force a `PAY-` string into a UUID; if both an internal ID and external ID are needed, store both columns and design a separate lookup path when querying by external ID is frequent.

### Self-Check Questions

1. How do `uuid` and `timeuuid` differ when both map to `java.util.UUID`?
2. Why is `UUID.randomUUID()` unsuitable for a CQL `timeuuid` column?
3. Why does `timeuuid` support time-range queries well as a clustering key yet fail to allow efficient range scans as a partition key?
4. What are `minTimeuuid` and `maxTimeuuid` used for, and should their return values be stored as real IDs?
5. When should you choose `(occurred_at timestamp, event_id uuid)` instead of a single `event_id timeuuid`?
6. For an entity with a composite primary key, what type must the ID generic parameter of `CassandraRepository` be?
7. If data spans multiple days, what information must a pagination cursor contain or reference?
8. Why can hard-to-guess UUIDs never replace an authorization mechanism?

## Conclusion

In **Spring Data Cassandra**, `uuid` fits 128-bit identifiers for exact lookups, whereas `timeuuid` is a version 1 UUID carrying a time component that is especially useful as a **clustering key** for properly partitioned event data. Even though both map to `java.util.UUID` in Java, they have distinct generation rules and query capabilities. Choose identifier types alongside partition keys, clustering order, bucketing strategy, and API contracts; control ID issuance timing, paging, consistency, and performance on real distributed data rather than relying solely on type names.
