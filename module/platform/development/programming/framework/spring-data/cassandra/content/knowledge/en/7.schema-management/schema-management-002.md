# Creating Tables from Entity Mapping Metadata in Spring Data Cassandra

In **Spring Data Cassandra**, a Java class annotated with `@Table` can describe the table name, columns, data types, and key structure for Apache Cassandra. Spring Data reads these annotations into **mapping metadata** to execute queries and convert between CQL rows and Java objects. If the application enables an appropriate **schema action**, the framework can also use that metadata to **create tables** in the configured keyspace.

This lesson belongs to the **Schema Management** chapter of the **SPRING_DATA_CASSANDRA** module. We will progress from a simple entity to a composite key containing partition and clustering keys, predict the generated CQL, configure Spring Boot, verify the result, and distinguish schema initialization from migration. Keep this core principle in mind throughout: **entity mapping helps describe a table; the Cassandra data model must still be designed around queries**. A syntactically valid auto-generated table does not guarantee an appropriate partition key, paging support, or load resilience.

## 1. What Is Mapping Metadata?

Spring Data Cassandra uses information from annotations to build a model of the entity:

| Component | Annotation / Concept | Meaning |
|---|---|---|
| Table | `@Table("device_state_by_id")` | Maps the Java class to a CQL table |
| Simple key | `@PrimaryKey("device_id")` | Column is the entire primary key when the table has a single key |
| Composite key | `@PrimaryKeyClass`, `@PrimaryKeyColumn` | Distinguishes partition key components and clustering columns |
| Column | `@Column("updated_at")` | CQL column name and Java property |
| Non-persisted property | `@Transient` | Excludes the property from persistence mapping |
| Java types | `UUID`, `String`, `Instant`, `BigDecimal` | Mapped by type converters to appropriate Cassandra types |
| Clustering order | `ordering = Ordering.DESCENDING` | Affects the clustering order declaration during schema generation |

Overall flow:

~~~text
Java class + annotations
          |
          v
Spring Data Cassandra MappingContext
          |
          +--> CassandraRepository / CassandraTemplate
          |       read, write, map Row <-> Entity
          |
          +--> Schema creation (when schema-action allows)
                  map metadata to DDL
                            |
                            v
                       Cassandra CQL
~~~

**Two independent functions:** mapping an entity for reads/writes does not require the framework to create tables. A production application can use repositories and `CassandraTemplate` normally with `schema-action: NONE`, provided the schema has already been provisioned or migrated beforehand.

## 2. Prerequisites Before Creating Tables

For Spring Data Cassandra to create tables from entities, at minimum you need:

1. **A valid Cassandra connection**: contact points, local datacenter, and authentication/TLS when required by the cluster.
2. **An existing keyspace**: the session must have a target keyspace. Simply setting `keyspace-name` does not create a new keyspace automatically.
3. **Entities within the mapping scan scope**: Spring must discover `@Table`-annotated classes before building metadata for table creation.
4. **A schema action allowing table creation**: for example, `CREATE_IF_NOT_EXISTS` at application startup.
5. **An account with table creation privileges**: distinct from an account that only has `SELECT`/`MODIFY` data permissions.

Example for a learning environment using a single datacenter `dc1`, one node, and replication factor 1:

~~~sql
-- Run with an administrative role. Settings only illustrate a learning environment.
CREATE KEYSPACE IF NOT EXISTS learning_data
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
}
AND durable_writes = true;
~~~

The name `dc1` must match the **actual datacenter name** in the cluster. In production, choose the replication factor based on node count, datacenter count, and fault-tolerance/consistency requirements; do not copy RF=1 merely because the example uses a single node.

## 3. Simple Entity: A Single UUID as Partition Key

Suppose an API needs to fetch the current state of a device by `device_id`. Design a table with exactly one row per device:

~~~java
package example.cassandra.model;

import java.time.Instant;
import java.util.UUID;
import org.springframework.data.annotation.Transient;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_state_by_id")
public class DeviceState {

    @PrimaryKey("device_id")
    private UUID deviceId;

    @Column("status")
    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    @Transient
    private String displayLabel;

    public DeviceState() {
    }

    public DeviceState(UUID deviceId, String status, Instant updatedAt) {
        this.deviceId = deviceId;
        this.status = status;
        this.updatedAt = updatedAt;
    }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID deviceId) { this.deviceId = deviceId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant updatedAt) { this.updatedAt = updatedAt; }
    public String getDisplayLabel() { return displayLabel; }
    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
~~~

When this mapping is fed into schema generation, the structurally expected table is:

~~~sql
-- CQL illustrating a structure equivalent to the metadata.
CREATE TABLE IF NOT EXISTS learning_data.device_state_by_id (
    device_id uuid PRIMARY KEY,
    status text,
    updated_at timestamp
);
~~~

`displayLabel` does not appear in the table because of `@Transient`. `Instant` typically maps to CQL `timestamp`; `UUID` maps to `uuid`. The exact DDL syntax generated by your Spring Data Cassandra version may differ in column order, identifier quoting, or table options; what matters is **semantic equivalence of the schema**.

### 3.1. Why Explicitly Specify Column Names?

Specifying `@Column("updated_at")` keeps the example readable and reduces reliance on the application's naming strategy. If the annotation is omitted, the framework derives names using the active mapping configuration; do not assume CQL names blindly from camelCase spelling.

In particular, renaming a Java field must not be treated as a safe column rename in Cassandra. It can point the mapping to a different column while the old data and physical schema remain unchanged.

## 4. Enabling Table Creation in Spring Boot

Suppose a Spring Boot 3.x application uses dependencies compatible with **Spring Data Cassandra**. Configuration in a **local/dev** environment:

~~~yaml
# application-local.yml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1:9042
    local-datacenter: dc1
    keyspace-name: learning_data
    schema-action: CREATE_IF_NOT_EXISTS
~~~

When the `local` profile is active, Spring Boot configures the session and Spring Data Cassandra components based on the classpath. With scanned entity metadata and appropriate CQL permissions, the schema action can create missing tables at startup.

> **Only enable proactively in appropriate environments.** Never grant DDL privileges by default to a production service account. For production environments with dedicated migrations, choose `schema-action: NONE` or disable automatic generation according to your framework version and project policy.

Common schema action options:

| Schema action | Intended Use | Things to Remember |
|---|---|---|
| `NONE` | Do not create or alter schema from entities | Suitable when schema is managed via migrations |
| `CREATE_IF_NOT_EXISTS` | Only create tables that do not exist based on metadata | Not a tool for updating existing schemas |
| `CREATE` | Execute schema creation based on metadata | May fail if objects already exist; use with control |
| `RECREATE` modes | Recreate objects based on mapping | Can **cause data loss**; use only on disposable data and when you understand the exact version semantics |

The exact list and detailed semantics of `SchemaAction` values should be checked against the Spring Data Cassandra version in use. For this exercise, you only need `CREATE_IF_NOT_EXISTS` for new schemas and `NONE` for environments where automatic schema management is disallowed.

### 4.1. Do Not Confuse Spring Boot Property Prefixes

In Spring Boot 3.x, Cassandra properties typically use the `spring.cassandra.*` prefix. Some older Spring Boot 2.x projects use `spring.data.cassandra.*`. Check the actual version and configuration metadata of your project; copying YAML from a project on a different version line can cause properties to be silently ignored.

### 4.2. When Does Schema Creation Occur?

When schema creation is enabled, the framework uses metadata while setting up Cassandra infrastructure at startup. It is not a DDL statement executed before **every** `repository.save()` or `template.insert()` call.

If an entity bean is not within the mapping scan scope, the framework will also lack metadata to create that table. Check package scanning, Spring Data Cassandra configuration, and proper `@Table` usage rather than looking solely at the YAML file.

## 5. Creating a Table with a Composite Partition Key and Clustering Columns

Most Cassandra use cases go beyond single-ID lookup tables. For example, a product needs to read the **100 most recent events for a device in a single day**. This requires a partition key consisting of `device_id` and `day_bucket`, ordered by `event_time` descending.

Desired query:

~~~sql
SELECT *
FROM events_by_device_day
WHERE device_id = ?
  AND day_bucket = ?
LIMIT 100;
~~~

Corresponding key:

~~~sql
CREATE TABLE IF NOT EXISTS learning_data.events_by_device_day (
    device_id uuid,
    day_bucket date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

Here, the **pair** `(device_id, day_bucket)` is the partition key. `event_time` and `event_id` are clustering columns. Adding `event_id` distinguishes two events that share the same timestamp.

### 5.1. Describing the Composite Key in Java

~~~java
package example.cassandra.model;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class DeviceEventKey implements Serializable {

    @PrimaryKeyColumn(name = "device_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "day_bucket", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate dayBucket;

    @PrimaryKeyColumn(name = "event_time", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID eventId;

    public DeviceEventKey() {
    }

    public DeviceEventKey(UUID deviceId, LocalDate dayBucket,
                          Instant eventTime, UUID eventId) {
        this.deviceId = deviceId;
        this.dayBucket = dayBucket;
        this.eventTime = eventTime;
        this.eventId = eventId;
    }

    public UUID getDeviceId() { return deviceId; }
    public LocalDate getDayBucket() { return dayBucket; }
    public Instant getEventTime() { return eventTime; }
    public UUID getEventId() { return eventId; }

    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof DeviceEventKey)) return false;
        DeviceEventKey that = (DeviceEventKey) o;
        return Objects.equals(deviceId, that.deviceId)
                && Objects.equals(dayBucket, that.dayBucket)
                && Objects.equals(eventTime, that.eventTime)
                && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(deviceId, dayBucket, eventTime, eventId);
    }
}
~~~

The `@PrimaryKeyColumn` annotation carries two especially important pieces of metadata: `type = PARTITIONED/CLUSTERED` and `ordinal`. Misconfiguring either can create a table with a **completely different access path** than intended, even though the Java code compiles cleanly.

### 5.2. Entity Containing the Composite Key

~~~java
package example.cassandra.model;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {

    @PrimaryKey
    private DeviceEventKey id;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public DeviceEvent() {
    }

    public DeviceEvent(DeviceEventKey id, String eventType, String payload) {
        this.id = id;
        this.eventType = eventType;
        this.payload = payload;
    }

    public DeviceEventKey getId() { return id; }
    public void setId(DeviceEventKey id) { this.id = id; }
    public String getEventType() { return eventType; }
    public void setEventType(String eventType) { this.eventType = eventType; }
    public String getPayload() { return payload; }
    public void setPayload(String payload) { this.payload = payload; }
}
~~~

When inspecting the generated table, verify that the CQL structure matches the illustration: two partition key components, two clustering columns in the exact order, and matching data types. Do not merely check that `events_by_device_day` exists and assume success.

### 5.3. Why Separate the Partition Key from the Clustering Key?

Suppose someone changes the annotations so that `event_time` also becomes part of the partition key. Then each timestamp could live in a different partition, losing the ability to retrieve the 100 latest events within **a single partition**. Conversely, using `device_id` alone as the partition key can cause events to accumulate into an oversized partition.

**Metadata must originate from query-driven design**, considering:

- Which predicates are always present in `WHERE`?
- How many events might one partition hold after a day, a month, and a year?
- Are latency, throughput, paging, and partitions read per request within SLA?
- Is a time bucket or shard needed to avoid hot partitions?

## 6. Using the Created Table with Repository and CassandraTemplate

Once the table exists, repositories and templates access the same schema:

~~~java
package example.cassandra.repository;

import example.cassandra.model.DeviceEvent;
import example.cassandra.model.DeviceEventKey;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {
}
~~~

To read by a row's full primary key:

~~~java
DeviceEventKey key = new DeviceEventKey(
        deviceId, LocalDate.parse("2026-11-25"),
        eventTime, eventId);

Optional<DeviceEvent> event = repository.findById(key);
~~~

Here `deviceId`/`eventId` are `UUID`s and `eventTime` is an `Instant` supplied by business logic. To read multiple events in a day, use a targeted query instead of `findAll()`:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.Query;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Query("SELECT * FROM events_by_device_day " +
           "WHERE device_id = ?0 AND day_bucket = ?1 LIMIT 100")
    List<DeviceEvent> findRecentInDay(UUID deviceId, LocalDate dayBucket);
}
~~~

`CassandraTemplate` can also build queries using the partition key:

~~~java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

// Example inside a service with an injected CassandraTemplate template:
Query query = Query.query(Criteria.where("device_id").is(deviceId))
        .and(Criteria.where("day_bucket").is(dayBucket))
        .limit(100);

List<DeviceEvent> events = template.select(query, DeviceEvent.class);
~~~

Both access patterns are only efficient when the table has a **matching partition key**. If the API later needs to find all events by `event_type` across all devices, adding a `findByEventType` method to the repository does not magically create an optimal read path. You may need a **different access table** or an appropriate indexing/analytics solution.

## 7. Verifying the Actual Table After Application Startup

There are two layers to verify: **Java mapping** and the **actual Cassandra schema**. Do not rely solely on an "Application started" log line.

### 7.1. Checking via cqlsh

~~~text
-- The DESCRIBE commands below are cqlsh commands, not CQL statements
-- sent directly through a Java Driver prepared statement.
DESCRIBE KEYSPACE learning_data;
DESCRIBE TABLE learning_data.device_state_by_id;
DESCRIBE TABLE learning_data.events_by_device_day;
~~~

Compare column names, CQL types, partition keys, clustering order, table options, and keyspace. You can also check by querying schema metadata:

~~~sql
SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'learning_data';

SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'learning_data'
  AND table_name = 'events_by_device_day';
~~~

In `system_schema.columns`, `kind` indicates whether a column is `partition_key`, `clustering`, `regular`, or another kind. `position` helps verify the order of key components; querying system schema tables only reads metadata.

### 7.2. Checking with a Small Query

Example of verifying the read path by partition key:

~~~sql
SELECT device_id, status, updated_at
FROM learning_data.device_state_by_id
WHERE device_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;
~~~

Returning zero rows is valid if that ID has not been written yet; that differs from an `unconfigured table` error, missing keyspace, or authorization error. A query that runs successfully still needs load testing and key-design verification before going to production.

## 8. What Schema Generation Can and Cannot Do

An entity can create a new table, but **not every annotation change is automatically propagated to an existing schema**. This is a decisive factor when taking a project to long-lived environments.

| Change on Entity | Expectation When Table **Does Not Exist** | When Table **Already Exists** with `CREATE_IF_NOT_EXISTS` |
|---|---|---|
| Add a new `@Table` | Can generate a new table when the entity is scanned | Existing table is typically left untouched |
| Add `@Column` | Included in the new table definition | Not guaranteed to run `ALTER TABLE ADD` automatically |
| Rename `@Column` | New table uses the new name | Old schema and data do not auto-migrate |
| Change Java/CQL type | New table uses the declared mapping | Existing data is not converted automatically |
| Change partition/clustering key | New table uses the new key | Does not alter the primary key in place |
| Remove property from entity | Column absent from the new table | Does not drop the old column automatically |

**`CREATE_IF_NOT_EXISTS` is not a schema drift detection and resolution tool.** If a table already exists with an incompatible mapping, the framework may start up and later fail when the mapping or driver executes an operation. Do not conclude from a successful startup that the schema is fully synchronized.

### 8.1. Adding a Regular Column in Production

Suppose `firmware_version` needs to be added to device state. A controlled migration might look like:

~~~sql
ALTER TABLE learning_data.device_state_by_id
ADD firmware_version text;
~~~

After the schema is updated, map it on the entity:

~~~java
@Column("firmware_version")
private String firmwareVersion;
~~~

The new field may have no value on existing rows. You must decide how to handle null/missing values, backfill (if needed), and maintain compatibility while some application instances are still running the older version.

### 8.2. Changing a Primary Key Usually Requires a New Table

Initial example:

~~~sql
PRIMARY KEY ((device_id, day_bucket), event_time, event_id)
~~~

Later, the application wants to find "the 100 latest events by `event_type` across an entire tenant." Changing `@PrimaryKeyColumn` in Java alone **does not move existing data** and does not make Cassandra reorganize partitions automatically. Designing a new access table such as `events_by_tenant_type_day`, with a size-bounded partition key, is usually more appropriate.

The transition should plan for **dual-writes or projection updates**, historical data backfill, reconciliation, performance measurement, and read traffic cutover. If changing the position of a key in a table, evaluate the impact on consistency, paging state, and existing APIs.

## 9. Common Pitfalls When Generating Tables from Metadata

| Issue | Why It Happens | Remedy |
|---|---|---|
| No table appears after running the app | `schema-action: NONE`, entity not scanned, or app not using the defined profile | Check active profile, properties, and mapping scan |
| App reports inability to create table | Missing DDL privileges or wrong keyspace | Provision the keyspace first and verify appropriate grants |
| Table is created, but queries fail with missing partition key | Key annotations do not match the query pattern | Redesign the primary key based on query requirements |
| Table/column names differ from expectations | Implicit naming strategy or unclear annotation names | Specify `@Table`/`@Column` explicitly and inspect actual schema |
| Entity changed, but table did not update | `CREATE_IF_NOT_EXISTS` does not migrate existing tables | Run a controlled CQL migration |
| Column missing after deployment | Migration has not run or schema is not agreed across nodes | Check migration execution and schema agreement |
| Data type error after changing Java type | Type conversion incompatible with existing CQL column | Plan a migration or compatible reader; do not change types arbitrarily |
| Test data lost after restart | Using a destructive schema recreation mode | Switch to `NONE` or `CREATE_IF_NOT_EXISTS` per environment |
| Slow startup or errors when multiple services create tables together | Multiple instances execute DDL concurrently, waiting on schema propagation | Run migrations separately before scaling up instances |

Some errors belong to the **schema** rather than the **connection**. For example, `unconfigured table` indicates the session may have connected, but the table or namespace is wrong. Conversely, if the driver cannot reach contact points, editing entity annotations will not help.

## 10. A Safe Schema Lifecycle from Local to Production

Responsibilities can be divided as follows:

~~~mermaid
flowchart TD
    A[Design queries and keys] --> B[Define entity mapping]
    B --> C[Dev: create new tables via schema-action]
    C --> D[Inspect actual CQL + benchmark]
    D --> E[Write versioned CQL migrations]
    E --> F[Staging: run migration with DDL privileges]
    F --> G[Verify schema agreement and application]
    G --> H[Production: migrate first]
    H --> I[Run app with schema-action NONE]
    I --> J[Monitor query latency and schema drift]
~~~

In local environments with disposable databases, schema generation saves manual work. In production environments, schema changes should be managed through **explicit, versioned, reviewed, and observable migrations**. The application role typically only needs `SELECT`/`MODIFY` privileges; a separate migration account holds controlled DDL privileges.

### 10.1. Suggested Configuration by Environment

~~~yaml
# application-local.yml
spring:
  cassandra:
    schema-action: CREATE_IF_NOT_EXISTS
~~~

~~~yaml
# application-prod.yml
spring:
  cassandra:
    schema-action: NONE
~~~

These configuration snippets illustrate **only the `schema-action` setting**; contact points, local datacenter, keyspace, and authentication/TLS must still be configured appropriately for each environment.

### 10.2. Why Restrict Automatic Schema Changes in Production?

- Creating or altering tables is a cluster-wide change, unlike saving a single entity.
- A deployment with many instances can attempt to run schema DDL concurrently.
- Not all entity changes are backward-compatible with older running service versions.
- Changing primary keys and moving data typically require a new table, backfill, and read cutover.
- Recreate modes can wipe data and cause outages.
- Schema migrations must be audited, monitored, and handle failures deliberately.

You do not have to write every CRUD query in raw CQL just to manage schemas safely. The application can still use Spring Data Cassandra repositories, `CassandraTemplate`, or reactive APIs against tables created beforehand by migrations.

## 11. Correlation with Consistency, Paging, and Performance

Auto-generated schemas only ensure that metadata has been turned into table definitions according to the enabled mechanism. **They do not measure or guarantee** query performance.

For example, `events_by_device_day` has a partition key by device and day. If a single device emits millions of events per day, the partition can grow too large and create a hot spot even though the schema is completely valid. You may need to bucket by hour or shard, trading off reading multiple partitions and merging results.

### 11.1. Paging Does Not Come from Annotations

Cassandra reads multi-row results using **paging state**. Spring Data Cassandra and the Java Driver expose corresponding pagination APIs; `LIMIT 100` in the example only caps total rows returned and does not replace proper paging design for an API that iterates over thousands of records.

When altering key structures or switching access tables, do not assume old paging state remains compatible with the new query. API pagination design must align with the query, parameter values, and data partitioning strategy.

### 11.2. Consistency Is Not Determined by `@PrimaryKey`

`LOCAL_ONE` and `LOCAL_QUORUM` are consistency choices for read/write operations; replication factor belongs to the keyspace. Neither is inferred from using `@Table`, `@PrimaryKey`, or `CassandraRepository`.

Therefore, distinguish clearly among:

- **Mapping metadata:** table name, columns, keys, and types.
- **Schema/keyspace:** physical tables and per-datacenter replication.
- **Statement/driver settings:** consistency, timeout, retry, fetch size.
- **Access pattern:** querying by partition key, row volume, concurrency level.

To measure performance, monitor p50/p95/p99 latency, timeouts, partition sizes, tombstones, page counts, and concurrent request rates. Tweaking schema actions alone is no substitute for benchmarking under realistic load.

## 12. Hands-On Exercises

Product requirement: a booking management application needs to fetch details of a single booking by `booking_id` and display the 30 most recent bookings for a customer per month.

**Exercise A — single booking lookup table**

1. Define `@Table("bookings_by_id")`.
2. Use `UUID bookingId` as `@PrimaryKey("booking_id")`.
3. Add `customer_id uuid`, `created_at timestamp`, and `status text`.
4. Predict the table-creation CQL and inspect it after enabling `CREATE_IF_NOT_EXISTS` locally.

An equivalent schema:

~~~sql
CREATE TABLE IF NOT EXISTS learning_data.bookings_by_id (
    booking_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text
);
~~~

**Exercise B — booking listing table**

Query to support:

~~~sql
SELECT booking_id, status, created_at
FROM bookings_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 30;
~~~

Create a `@PrimaryKeyClass` with `customer_id` and `month_bucket` as two `PARTITIONED` components, `created_at` as `CLUSTERED DESCENDING`, and `booking_id` as `CLUSTERED` for tie-breaking. Expected CQL:

~~~sql
CREATE TABLE IF NOT EXISTS learning_data.bookings_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    booking_id uuid,
    status text,
    PRIMARY KEY ((customer_id, month_bucket), created_at, booking_id)
) WITH CLUSTERING ORDER BY (created_at DESC, booking_id ASC);
~~~

**Exercise C — schema evolution**

Suppose the product adds `payment_method text` after data already exists. Explain why adding `@Column("payment_method")` and restarting with `CREATE_IF_NOT_EXISTS` **is not a migration**. Write `ALTER TABLE ... ADD payment_method text`, then outline a rollout plan compatible with the previous application version and existing rows lacking a value.

### Self-Check Questions

1. Does `@Table` automatically create a table if `schema-action: NONE` is set?
2. How does `@PrimaryKey` on a single UUID differ from `@PrimaryKeyClass` with partition and clustering columns?
3. If a table already exists, does `CREATE_IF_NOT_EXISTS` synchronize all `@Column` changes?
4. Does a table created with accurate metadata guarantee that `WHERE event_type = ?` will be efficient?
5. Why must the keyspace be created and DDL privileges confirmed before enabling schema creation?
6. Why should production run controlled migrations and keep `schema-action: NONE`?

**Answer hints:** (1) no; (2) a simple key identifies a single partition/row, while a composite key separates partition placement from row ordering; (3) no; (4) no, an appropriate read path is required; (5) the framework needs a valid target and privileges; (6) to avoid unintended DDL and manage version compatibility and historical data.

## 13. Pre-Flight Checklist Before Using Schema Generation

- [ ] Entity has `@Table`, and table/column names are explicitly mapped.
- [ ] Primary key reflects the query contract, accurately separating partition/clustering columns and ordering.
- [ ] Partition sizes, time buckets, hot keys, and expected paging have been reviewed.
- [ ] Keyspace exists with appropriate replication; the account holds purpose-specific privileges.
- [ ] Application is configured with proper contact points, local datacenter, and security settings.
- [ ] Entity is within mapping scan scope and the active profile sets the intended schema action.
- [ ] `CREATE_IF_NOT_EXISTS` is used only in environments where table initialization is explicitly desired.
- [ ] Actual schema has been inspected via `DESCRIBE`/`system_schema` and compared against metadata.
- [ ] Column/key changes on existing schemas have migrations, backfills, and compatibility plans.
- [ ] Production has a separate DDL process; the application account is not granted table-drop privileges.
- [ ] Real queries have been tested via repositories/`CassandraTemplate` with latency monitored.

## References

- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — Cassandra Configuration](https://docs.spring.io/spring-data/cassandra/reference/cassandra/configuration.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Boot — Working with Cassandra](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.cassandra).
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
