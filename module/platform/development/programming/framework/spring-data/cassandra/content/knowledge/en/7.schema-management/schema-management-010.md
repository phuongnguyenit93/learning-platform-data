# Verifying the Actual Schema Against the Application Model

> **Chapter: Schema Management.** In Spring Data Cassandra, entity annotations, CQL migrations, and the physical table structure on Apache Cassandra must describe the exact same data model. This lesson walks through reconciling them prior to deployment and during incident troubleshooting, using a time-series device events table as the running example.

## 1. Goals and Context

Suppose an IoT system stores events from devices. The primary API needs to fetch the **50 most recent events for a device on a UTC day**, then paginate using paging state. The application is written in Spring Boot using Spring Data Cassandra for entity mapping, `CassandraRepository`, `CassandraTemplate`, and CQL.

A seemingly simple change—such as renaming `eventTime`, adding `eventType`, or changing the bucket from day to hour—can cause the Java model to **no longer match** the existing Cassandra table. In a distributed environment, this causes more than mapping errors: changing a partition key or clustering key can invalidate the entire query strategy.

After this lesson, you will be able to:

- Distinguish **application expectations** from the **actual schema** on Cassandra.
- Inspect keyspaces, tables, columns, CQL types, partition keys, clustering columns, ordering, table options, and relevant indexes.
- Use `cqlsh`, `system_schema`, and Java driver metadata APIs to verify state.
- Distinguish schema drift that can be rolled out compatibly from changes requiring a new table.
- Design pre-rollout checks, integration tests, and post-migration verification, even before the cluster finishes schema agreement.

This is a lesson on **schema verification and management**. No annotation or Java driver setting can turn a table with a mismatched access pattern into a fast table merely by raising timeouts or adding `ALLOW FILTERING`.

## 2. Three Layers That Must Align: Query Contract, CQL, and Entity

A schema is considered "correct" when all components answer the exact same question:

| Component | Description | What to Reconcile |
| --- | --- | --- |
| Business contract | Read events by device, UTC day bucket, newest first | Key columns support filtering, sorting, and pagination |
| CQL migration scripts | Version-controlled `CREATE KEYSPACE`, `CREATE TABLE`, `ALTER TABLE` | Structure expected by the app after each rollout |
| Live schema | Keyspaces, tables, columns, types, clustering order, options on the cluster | Whether all migrations ran and converged across nodes |
| Spring Data mapping | `@Table`, `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@Column`, Java types | Columns, types, and keys actually used by entities/repositories |
| Queries | CQL in `@Query`, `CassandraTemplate`, `CqlSession` | Full partition key supplied and predicates valid for clustering columns |

Practical example:

~~~text
Requirement:
  Read events by deviceId and a single day, eventTime DESC.

Expected CQL:
  PRIMARY KEY ((device_id, event_day), event_time, event_id)

Java model:
  deviceId + eventDay = PARTITIONED
  eventTime DESC + eventId ASC = CLUSTERED

Actual cluster:
  Does the event_day column exist?
  Does the partition key have the exact two components?
  Does clustering match order and direction?
  Is event_time actually of type timestamp?
~~~

Verifying that the application compiles is not enough. Annotations are Java-side descriptions; they **do not guarantee Cassandra has received the matching schema**.

## 3. Target Application Schema Example

To bound the scope, assume the keyspace and table are created by a separate migration before the application starts. The example below suits a **single-node development environment**:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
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

In multi-node or multi-datacenter environments, systems typically use `NetworkTopologyStrategy` with replication factors tailored to actual topology. Never copy `SimpleStrategy` and RF=1 into production.

### Why Does Key Order Matter?

- `(device_id, event_day)` is the **composite partition key**. Device and day bucket together determine the partition; historical queries must supply **both**.
- `event_time DESC` is the first clustering column: newer events appear first **within the same partition**.
- `event_id ASC` is the next clustering column: it distinguishes multiple events occurring in the same millisecond and maintains deterministic ordering.
- `event_type`, `payload`, and `received_at` are **regular columns**. They do not automatically become keys for system-wide queries by event type.
- Cassandra timestamps have millisecond precision: if using nanosecond-precision `Instant` in Java, agree on a normalization rule before placing it into a key.

Matching query:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM telemetry.events_by_device_day
WHERE device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

This query reads within a single partition in the declared clustering order. A query filtering only by `event_type` will not have equivalent routing capability.

## 4. Spring Data Cassandra Model to Reconcile Against

An intentional mapping should specify CQL names explicitly rather than relying entirely on an implicit naming strategy. Here a composite primary key is used.

**`DeviceEventKey.java`**:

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

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 0, type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 1, type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "event_time", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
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
    public void setDeviceId(UUID value) { deviceId = value; }
    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }
    public Instant getEventTime() { return eventTime; }
    public void setEventTime(Instant value) { eventTime = value; }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof DeviceEventKey that)) return false;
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

**`DeviceEvent.java`**:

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
    public void setKey(DeviceEventKey value) { key = value; }
    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }
    public String getPayload() { return payload; }
    public void setPayload(String value) { payload = value; }
    public Instant getReceivedAt() { return receivedAt; }
    public void setReceivedAt(Instant value) { receivedAt = value; }
}
~~~

In the example:

| Java Annotation / Type | Expected in Cassandra |
| --- | --- |
| `@Table("events_by_device_day")` | Exact table name in the configured keyspace |
| `UUID deviceId` + `@PrimaryKeyColumn(PARTITIONED)` | `device_id uuid`, first component of the partition key |
| `LocalDate eventDay` + `@PrimaryKeyColumn(PARTITIONED)` | `event_day date`, second component of the partition key |
| `Instant eventTime` + `CLUSTERED DESCENDING` | `event_time timestamp`, first clustering column `DESC` |
| `UUID eventId` + `CLUSTERED ASCENDING` | `event_id uuid`, second clustering column `ASC` |
| `String eventType` + `@Column("event_type")` | `event_type text` |
| `Instant receivedAt` | `received_at timestamp` |

**Java types are not CQL types.** Spring Data Cassandra's mapping/converters and the driver determine conversion. For special types like collections, tuples, UDTs, or custom converters, reconciliation must extend to element types, `frozen`, and the actual converter. Comparing column names alone will miss these bugs.

## 5. Minimum Reconciliation Rules Before Running the Application

Before verifying "schema parity," classify criticality levels:

| Object | What Must Match | Risk on Mismatch |
| --- | --- | --- |
| Keyspace | Name, replication, datacenter config per environment | Connection fails; consistency fails to behave as expected |
| Table | Name and keyspace | Driver/repository reports missing table |
| Partition key | Column list, order, data types | Cannot route expected CQL queries; requires model redesign or migration |
| Clustering key | Column list, order, types, `ASC/DESC` | Timeline ordering/paging behaves unexpectedly |
| Regular columns | Names, data types, mappability | Null reads, mapping errors, or write failures |
| Index/view | Type, target, status, and matching query needs | Wrong performance or unsupported queries |
| Table options | Default TTL, compaction, gc grace, and other policies | Data expires unexpectedly; tombstones/performance shift |
| Access privileges | Role holds permissions on keyspace/table | Build succeeds yet runtime requests are rejected |
| Schema agreement | Nodes have converged on the same schema after changes | Different nodes see different schemas during transition |

You can treat this checklist as a **schema contract** per table. In Cassandra, partition/clustering keys matter far more than comparing every attribute in a plain text diff.

Do not confuse **schema parity** with **data parity**: two tables with identical DDL can still miss rows due to a broken backfill; an independent data reconciliation process is required.

## 6. Inspecting with cqlsh: Looking Directly at the Deployed Table

First, connect to a Cassandra node in the target environment via `cqlsh` (endpoint, TLS, and auth per infrastructure). Inside the `cqlsh` session, run:

~~~text
DESCRIBE KEYSPACE telemetry;
DESCRIBE TABLE telemetry.events_by_device_day;
~~~

`DESCRIBE` is a **`cqlsh` command**, not standard CQL to pass into `CqlSession.execute(...)`. It displays DDL close to the structure reported by the cluster, including keys, column types, and table options. When reading the output, compare against expected migrations:

- Is `PRIMARY KEY ((device_id, event_day), event_time, event_id)` exact?
- Is `CLUSTERING ORDER BY (event_time DESC, event_id ASC)` exact?
- Is `event_day` actually `date`, and `event_time` `timestamp`?
- Is `event_type` `text`, or was it mistakenly defined as `int`?
- Does the keyspace have the environment's expected replication strategy and RF?

Do not conclude an environment is healthy simply because `DESCRIBE` on **one node** looks valid: the cluster may not have reached schema agreement yet. Section 11 explains the convergence check.

### CQL Catalog Inspection: `system_schema`

To fetch details programmatically or feed audit tools, Cassandra exposes `system_schema` system tables. For example:

~~~sql
SELECT keyspace_name, replication, durable_writes
FROM system_schema.keyspaces
WHERE keyspace_name = 'telemetry';
~~~

~~~sql
SELECT keyspace_name, table_name, column_name,
       kind, position, type, clustering_order
FROM system_schema.columns
WHERE keyspace_name = 'telemetry'
  AND table_name = 'events_by_device_day';
~~~

The fields of `system_schema.columns` reveal:

- `kind = 'partition_key'`: partition key component; `position` indicates index.
- `kind = 'clustering'`: clustering columns; `position` and `clustering_order` verify order and direction.
- `kind = 'regular'` or `static`: data columns, with distinct access semantics.
- `type`: CQL type name recorded by Cassandra.

The row order returned by `SELECT` **is not a contract** for direct comparison: when building a report, group by `kind`, sort by `position`, and compare each group. A proper diff understands each column's **role**; sorting names alphabetically fails to catch reordered clustering keys.

You can inspect table options:

~~~sql
SELECT keyspace_name, table_name, default_time_to_live,
       compaction, gc_grace_seconds
FROM system_schema.tables
WHERE keyspace_name = 'telemetry'
  AND table_name = 'events_by_device_day';
~~~

For indexes, system tables such as `system_schema.indexes` help verify names, targets, and options depending on Cassandra version. When using Storage-Attached Indexes or newer features, inspect how indexes are represented in **your actual server version**.

**Version note:** Columns and option payloads in system tables can change across Cassandra versions. Audit tools should be tested against your exact running version rather than writing rigid parsers over `SELECT *` without schema checks.

## 7. Inspecting with the Java Driver: Cluster Metadata

To automate checks without parsing `cqlsh` text output, Java driver 4.x exposes schema metadata:

- `CqlSession.getMetadata()`: metadata visible from the session.
- `Metadata.getKeyspace(...)`: look up keyspace by `CqlIdentifier`.
- `KeyspaceMetadata.getTable(...)`: look up table.
- `TableMetadata.getPartitionKey()`: ordered partition key columns.
- `TableMetadata.getClusteringColumns()`: clustering columns and sort directions.
- `TableMetadata.getColumn(...)`: inspect each column's data type.

Example component verifying a required **schema contract**. This is a point-in-time structural check; you can run it in integration tests or a pre-deploy gate with schema-read privileges.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.metadata.schema.ClusteringOrder;
import com.datastax.oss.driver.api.core.metadata.schema.ColumnMetadata;
import com.datastax.oss.driver.api.core.metadata.schema.KeyspaceMetadata;
import com.datastax.oss.driver.api.core.metadata.schema.TableMetadata;
import com.datastax.oss.driver.api.core.type.DataType;
import com.datastax.oss.driver.api.core.type.DataTypes;

public final class EventSchemaVerifier {
    private EventSchemaVerifier() { }

    public static void verify(CqlSession session) {
        KeyspaceMetadata keyspace = session.getMetadata()
            .getKeyspace(CqlIdentifier.fromCql("telemetry"))
            .orElseThrow(() -> new IllegalStateException(
                "Missing keyspace telemetry"));

        TableMetadata table = keyspace
            .getTable(CqlIdentifier.fromCql("events_by_device_day"))
            .orElseThrow(() -> new IllegalStateException(
                "Missing table events_by_device_day"));

        List<String> partitionKeys = table.getPartitionKey().stream()
            .map(col -> col.getName().asInternal())
            .collect(Collectors.toList());

        expect("partition keys", partitionKeys,
               List.of("device_id", "event_day"));

        Map<ColumnMetadata, ClusteringOrder> clustering =
            table.getClusteringColumns();

        List<String> clusteringNames = clustering.keySet().stream()
            .map(col -> col.getName().asInternal())
            .collect(Collectors.toList());

        expect("clustering keys", clusteringNames,
               List.of("event_time", "event_id"));

        expect("clustering order",
               List.copyOf(clustering.values()),
               List.of(ClusteringOrder.DESC, ClusteringOrder.ASC));

        expectType(table, "device_id", DataTypes.UUID);
        expectType(table, "event_day", DataTypes.DATE);
        expectType(table, "event_time", DataTypes.TIMESTAMP);
        expectType(table, "event_id", DataTypes.UUID);
        expectType(table, "event_type", DataTypes.TEXT);
        expectType(table, "payload", DataTypes.TEXT);
        expectType(table, "received_at", DataTypes.TIMESTAMP);
    }

    private static void expectType(
            TableMetadata table, String columnName, DataType expected) {
        ColumnMetadata column = table
            .getColumn(CqlIdentifier.fromCql(columnName))
            .orElseThrow(() -> new IllegalStateException(
                "Missing column " + columnName));

        expect("type of " + columnName,
               column.getType(), expected);
    }

    private static void expect(String label,
                               Object actual, Object expected) {
        if (!expected.equals(actual)) {
            throw new IllegalStateException(
                label + ": expected=" + expected + ", actual=" + actual);
        }
    }
}
~~~

Verify the iteration order returned by `TableMetadata.getClusteringColumns()` and the `ClusteringOrder` enum API for your project's driver version. This pattern targets driver 4.x and declaration-order comparison, not every Cassandra driver generation.

**What this check catches:**

- If the keyspace or table is missing, it names the exact missing object.
- If the partition key or clustering order changed, the check fails before the application serves traffic.
- If a column has the expected name with a wrong data type, the error pinpoints that column.
- If the schema merely **adds** an unused regular column, this baseline check still passes—an intentional compatibility policy rather than a strict full-catalog diff.

To verify `default_time_to_live`, compaction, indexes, replication, or UDTs, extend the contract accordingly or query the relevant catalog metadata. Never claim "the entire schema matches 100%" from the snippet above alone, as it verifies only the listed elements.

### When Might Metadata Not Yet Reflect Recent Changes?

Driver schema metadata updates via cluster event listeners and may lag briefly after DDL. Reading immediately after applying a migration can observe stale metadata. A proper deploy step must **wait for schema agreement**, wait for metadata refresh or open a fresh session in a separate verification step, and only then run the verifier. Never treat a fixed `sleep(1000)` as proof that the schema is ready.

## 8. Reconciling Against Spring Data Mappings Instead of Guessing from Field Names

Having `event_time timestamp` in the physical schema does not guarantee the entity reads properly if the Java mapping points to `created_at` by mistake. Check in **both directions**:

1. **Spring Data → Cassandra:** every `@Table`, `@PrimaryKeyColumn`, and `@Column` resolves to an existing CQL target of compatible type.
2. **Cassandra → Spring Data:** differences on the cluster are accounted for, especially key, type, TTL, or index changes affecting queries.

Build a mapping table from source and review it alongside migrations:

| Spring Data | Role | Expected DDL | Required Outcome |
| --- | --- | --- | --- |
| `DeviceEventKey.deviceId` | PARTITIONED, ordinal 0 | `device_id uuid` | Match |
| `DeviceEventKey.eventDay` | PARTITIONED, ordinal 1 | `event_day date` | Match |
| `DeviceEventKey.eventTime` | CLUSTERED, DESC | `event_time timestamp` | Match |
| `DeviceEventKey.eventId` | CLUSTERED, ASC | `event_id uuid` | Match |
| `DeviceEvent.eventType` | Regular column | `event_type text` | Match |
| `DeviceEvent.receivedAt` | Regular column | `received_at timestamp` | Match |

Do not inspect only `@Column`. Fields inside `@PrimaryKeyClass` are also table columns with special semantics. Conversely, never assume a Java property without `@Column` is unmapped: Spring Data applies a naming strategy and default mapping rules. For a transparent contract, declare CQL names explicitly on critical columns.

**Identifiers and case sensitivity:** Cassandra normally folds unquoted CQL identifiers to lowercase. Quoted identifiers can be case-sensitive—for instance, `event_time` and `"eventTime"` are distinct names. When comparing metadata, use `CqlIdentifier` and actual naming rules instead of comparing raw display strings.

## 9. Using Repositories and CassandraTemplate to Prove the Schema Works

Schema metadata detects **structural** mismatches. A small data test confirms the Spring Data mapper actually writes to and reads from the table correctly.

Example repository:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {
}
~~~

Example partition read using `CassandraTemplate`:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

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

    public List<DeviceEvent> readDay(UUID deviceId, LocalDate day) {
        Query query = Query
            .query(Criteria.where("device_id").is(deviceId))
            .and(Criteria.where("event_day").is(day))
            .limit(50);

        return template.select(query, DeviceEvent.class);
    }
}
~~~

This method should only run when the day bucket is known; it does not turn the query into a search across any `device_id` or `event_type`. Schema checks verifying **the right primary key exists** and functional tests verifying **queries supply the right primary key** complement each other.

### A Meaningful Smoke Test

Write a sample event via the repository and read it back by full key:

~~~java
UUID device = UUID.fromString(
    "22222222-2222-4222-8222-222222222222");
UUID event = UUID.fromString(
    "44444444-4444-4444-8444-444444444444");

Instant occurredAt = Instant.parse("2026-11-25T09:30:00Z");
LocalDate day = LocalDate.of(2026, 11, 25);

DeviceEventKey key =
    new DeviceEventKey(device, day, occurredAt, event);

repository.save(new DeviceEvent(
    key, "TEMPERATURE", "{\"celsius\":25.4}", Instant.now()));

DeviceEvent readBack = repository.findById(key)
    .orElseThrow(() -> new AssertionError("Could not read back event"));
~~~

In test environments, keep data and configuration isolated; use distinct UUIDs or controlled cleanup so repeated runs never affect real data. This test proves basic read/write mapping works. It does not prove timeline sorting, multi-page pagination, or performance under load; test those separately per the query contract.

## 10. Classifying Schema Changes: Compatible or Requiring a New Table?

Not every change carries the same risk. When reviewing a PR or migration, classify it:

| Change | Direct Execution Feasibility | Impacts to Check |
| --- | --- | --- |
| Add new regular column | Usually possible via `ALTER TABLE ... ADD` if type is valid | Existing rows have no value; app must accept null/missing |
| Add appropriate index | Must evaluate index type and Cassandra version | Index build time, load, and query latency |
| Change default TTL | Table option can be adjusted when appropriate | Affects data **written after the change**, tombstones, and retention |
| Change compaction strategy | Table option change may be supported | Compaction load, format/overlap, rolling performance |
| Rename regular column | Depends on type, version, and migration approach | Older app versions may still read the old name |
| Change column type | Heavily restricted; never guess arbitrarily | Converter/driver compatibility and existing data |
| Change partition key | **Cannot be modified directly like a normal ALTER** | Requires a new table, backfill, and read/write cutover |
| Change clustering columns/order | **Cannot be modified directly like a normal ALTER** | Requires a new table, backfill, and paging/sort checks |
| Change query from device-day to site-day | Not merely adding a field | Must evaluate access pattern and new read table |

Example of a simple column addition:

~~~sql
ALTER TABLE telemetry.events_by_device_day
ADD firmware_version text;
~~~

Only afterward deploy the entity containing:

~~~java
@Column("firmware_version")
private String firmwareVersion;
~~~

If the new application turns on **before** the migration runs, reading/writing the new field can fail because the column does not exist yet. A compatible rollout runs the migration first, then enables code using the column; when two app versions run concurrently, verify both continue working.

Some CQL changes have version-specific syntax; always check docs for your exact server version and test in staging. Never write `ALTER TABLE ... ALTER PRIMARY KEY`, as Cassandra does not support changing primary keys that way.

## 11. Schema Agreement: Does the Cluster See One Structure?

Cassandra is distributed. When running DDL, schema changes need time to propagate across nodes. If Node A sees the new table while Node B does not yet, the application can experience intermittent errors depending on which node handles the connection.

**Schema agreement** is the state where participating nodes have converged on the same schema version. Before opening traffic on a new schema:

1. Verify the cluster and expected nodes are up and healthy.
2. Apply migrations through a clearly controlled pipeline, avoiding multiple applications mutating schema simultaneously.
3. Wait for admin tooling/driver confirmation of schema agreement within an appropriate timeout.
4. Re-read schema metadata after convergence.
5. Run smoke tests for primary queries on the migrated keyspace/table.

Cassandra administrative tools can assist:

~~~bash
nodetool status
nodetool describecluster
~~~

`nodetool status` shows node states; `nodetool describecluster` displays the cluster's schema versions. Interpret output in light of your Cassandra version, topology, downed nodes, and reachability. Do not rely on a single command alone to declare the entire system ready.

**Distinction:** schema agreement does not prove historical data is backfilled. A new table can have valid DDL agreed upon by every node while remaining empty or missing millions of historical rows.

### Do Not Conflate "Created Successfully" with "Immediately Queryable"

Avoid this workflow:

~~~text
1. App A runs CREATE/ALTER TABLE
2. Does not wait for agreement
3. App B immediately SELECTs the new column on another node
4. Random errors occur, then timeout is increased as a workaround
~~~

Instead, govern DDL via migrations and gate deployments that use the new schema until the cluster converges and the verifier passes.

## 12. SchemaAction in Spring Boot: Using the Right Mode per Environment

Spring Boot exposes a configuration property for Spring Data Cassandra's schema action. Production environments typically set:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: telemetry
    schema-action: none
~~~

`datacenter1` is only an example: it must match the real datacenter name. Run migrations to create keyspaces/tables beforehand; `schema-action: none` prevents the app from creating or altering tables at startup.

Why not automatically "sync schema" from entities in production?

- Changing a primary key is a data-distribution and access-pattern decision, not something fixable by a simple sync.
- Multiple app instances starting together can race on DDL or observe non-converged schemas.
- DDL does not migrate existing data into a new partition key.
- Recreate/drop settings, if enabled by mistake in an environment holding real data, can cause data loss or downtime.

Depending on Spring Boot / Spring Data Cassandra version, `schema-action` values may include table creation and recreation modes. **Never use destructive recreation modes on real data.** This lesson intentionally avoids auto-creation so differences between expected migrations and the actual schema are never masked.

Remember: `schema-action: none` **does not validate schema correctness by itself**. To catch drift at deploy time, run a verifier, integration tests, or dedicated reconciliation checks.

## 13. Changing the Partition Key: Mandatory Table Migration Planning

Suppose a new business requirement asks for "the 50 most recent alerts for **a branch site** on a given day," rather than "history for **a device** on a given day." You cannot simply add `site_id` to the entity and query:

~~~sql
-- Incompatible with the old table's primary key:
SELECT * FROM telemetry.events_by_device_day
WHERE site_id = 33333333-3333-4333-8333-333333333333;
~~~

The existing table does not include `site_id` in its partition key. Increasing timeouts, using `CassandraTemplate`, or adding `ALLOW FILTERING` does not turn that read into a predictable-cost query.

If the business needs this query regularly, design a table tailored to the new query, for example:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.alerts_by_site_day (
    site_id    uuid,
    event_day  date,
    event_time timestamp,
    device_id  uuid,
    event_id   uuid,
    event_type text,
    message    text,
    PRIMARY KEY ((site_id, event_day), event_time, device_id, event_id)
) WITH CLUSTERING ORDER BY (
    event_time DESC, device_id ASC, event_id ASC
);
~~~

This schema illustrates keying by `(site_id, event_day)`. In multi-tenant systems, include `tenant_id` in the partition key alongside authorization controls to isolate tenant data. Under heavy alert volume, daily buckets can grow hot—measure rows/partition and consider hourly buckets or controlled sharding.

### Expand–Migrate–Contract Transition Plan

~~~mermaid
flowchart LR
    A["Old table and Q1 API"] --> B["Create Q2 read table"]
    B --> C["Write Q2 projection for new events"]
    C --> D["Backfill history"]
    D --> E["Reconcile source and projection"]
    E --> F["Canary Q2 API"]
    F --> G["Open traffic"]
    G --> H["Maintain and retire old path when safe"]
~~~

Do not skip backfill if the new screen must show historical data. The two tables usually live in **different partitions**; calling two `save` operations in Java does not create a multi-table ACID transaction. If Q1 succeeds and Q2 fails, you need retries/replay and reconciliation keyed by a stable event ID.

When running a schema diff, "table Q1 differs from Q2" is an **intentional design change**, not something to "fix to look alike" by forcing old annotations. Each table's contract must align with the specific query it serves.

## 14. Inspecting Indexes, UDTs, and Table Options in More Complex Systems

The earlier example used only scalar columns. Real projects may include:

- **Indexes**: secondary indexes, SAI, or version-dependent indexing features.
- **UDTs (user-defined types)**: nested fields and `frozen` usage.
- **Collections**: `list`, `set`, `map`, with their own update and query constraints.
- **Static columns**: values shared across all rows in a partition.
- **Counter tables**: update rules distinct from regular data tables.
- **Table options**: default TTL, compaction strategy, tombstone-related options, caching, compression, and gc grace.

Schema example:

~~~sql
CREATE TYPE IF NOT EXISTS telemetry.sensor_location (
    latitude double,
    longitude double
);

-- Illustrative UDT example; do not add blindly to an existing table:
-- ALTER TABLE telemetry.events_by_device_day
-- ADD location frozen<sensor_location>;
~~~

When comparing UDTs, check **field names, field order/types, and frozen usage**; when comparing collections, check element types. For certain UDT changes, compatibility and update rules vary across server versions, so use verified migrations rather than assuming type changes are safe.

For default TTL:

~~~sql
ALTER TABLE telemetry.events_by_device_day
WITH default_time_to_live = 2592000;
~~~

This change updates the expiration policy for writes per Cassandra's TTL rules, yet **do not assume all historical data immediately inherits the new TTL**. Check whether writes specify per-row TTLs, actual retention, tombstones, and compaction. A schema diff reporting "matches `default_time_to_live`" does not prove existing data is expiring per policy.

## 15. What Should a Schema Drift Report Show?

Schema drift is any divergence between the **approved contract** and the **actual structure**. A useful report highlights severity to decide whether to block deployment.

Hypothetical report example:

| Check | Expected | Actual | Action |
| --- | --- | --- | --- |
| Table | `events_by_device_day` exists | Yes | PASS |
| Partition key | `device_id, event_day` | `device_id` | **BLOCK**: distribution differs from design |
| Clustering key | `event_time DESC, event_id ASC` | `event_time ASC, event_id ASC` | **BLOCK**: timeline ordering differs |
| `event_time` | `timestamp` | `text` | **BLOCK**: type and mapping mismatch |
| `received_at` | `timestamp` | Missing | **BLOCK** if the app version uses it |
| `firmware_version` | Not required in current version | Present | Acceptable; record for tracking |
| Default TTL | 30 days (if specified by contract) | 0 | Warn/block per retention policy |

Suggested classification:

- **BLOCK:** missing required keyspace/table, wrong partition key/clustering key, incompatible type, missing column used by code, unreached schema agreement.
- **REVIEW:** differing table options affecting retention/performance, index differing from contract, unexpected columns/indexes, or uncataloged migrations.
- **ALLOW:** documented differences verified compatible during parallel rollout windows.

Log environment name, keyspace, table, check timestamp, applied migration version, and app version in CI/logs **without leaking connection secrets**. Never log only "schema mismatch" without naming the column and expected/actual values.

## 16. Integrating Checks into CI and Release Pipelines

An engineering workflow can run as follows:

1. **Review migrations and mappings in the same PR.** Reviewers verify columns, primary keys, clustering order, indexes, and queries together.
2. **Spin up test Cassandra** matching the target operational server version, e.g., via Testcontainers or a dedicated test cluster.
3. **Apply all migrations in order** on a clean keyspace. Never let entities auto-create schemas and mask missing migrations.
4. **Wait for schema agreement**, then fetch metadata.
5. **Run the schema verifier** as shown in Section 7.
6. **Run read/write integration tests** via repositories and `CassandraTemplate`, including pagination and CQL on sample partitions.
7. **Test migrations against existing data** in staging: replay along the supported upgrade path, observing speed and rollback readiness.
8. **Controlled release**: migrate first, verify, then roll out the application; monitor query errors, timeouts, and schema-related metrics.

Reference commands for learners when a project includes a Gradle Wrapper and configured tests:

~~~bash
./gradlew test
./gradlew integrationTest
~~~

`integrationTest` is **not a default task** in every Gradle build; it works only when the build defines the corresponding task, source set, or plugin. Otherwise, run integration tests with your existing configured task. This lesson does not ask learners to modify build scripts outside the lesson scope.

**You do not need to re-run every test just because the schema gained an unused regular column**, yet you should maintain at least a compatibility test and metadata verifier for critical contracts. For key changes or multi-table migrations, expand tests and run realistic data scenarios.

### Pre- and Post-Deploy Checklist

~~~text
Before deploy:
  Expected migration applied?
  Cluster running right Cassandra version?
  Metadata and columns/keys match?
  Schema agreement reached?
  Current app version compatible with change?

After deploy:
  Repositories/CassandraTemplate read and write cleanly?
  Any CQL Unknown column/InvalidQuery errors?
  Query latency and timeouts elevated?
  Data landing in the right bucket/partition?
  Backfill and projection jobs lagging or missing rows?
~~~

A good workflow also defines **ownership** when drift occurs: migration owner, application owner, DBA/SRE, or platform team. Never let multiple services race to "fix the schema" at startup.

## 17. When Production Schema Drifts, Troubleshoot by Symptom

| Symptom | Most Likely Cause | Investigate Before Fixing |
| --- | --- | --- |
| `unconfigured table` or `unconfigured keyspace` | Migration not applied, wrong keyspace, or stale metadata | Inspect keyspace/table on nodes, schema agreement, connection config |
| `Undefined column name` | App uses new column before migration, or mapping mistyped name | Compare `@Column`/`@PrimaryKeyColumn` with `system_schema.columns` |
| `InvalidQueryException` about partition key | CQL mismatches actual primary key | Compare `PRIMARY KEY` and query; redesign access pattern if needed |
| Type decode/mapping error | CQL type differs from Java converter | Inspect actual `type`, converters, and dependency versions |
| API returns results in unexpected order | Different clustering order or flawed multi-partition merge in app | Check `CLUSTERING ORDER BY` and paging logic |
| Only some nodes report missing table | Schema propagation or topology issue | Check schema agreement, node status, and logs |
| Queries slow down after migration | Index, compaction, TTL, or hot partition changed | Compare table options and inspect p95/p99/tombstones |
| New rows exist, but old rows are missing | Backfill/replay incomplete | Reconcile data, not just DDL |

Never fix a missing column by setting `schema-action: recreate` in production. That risks data loss and masks the migration bug. First classify the failure as **structural**, **schema convergence**, **query model**, or **data**.

## 18. Acceptance Criteria for a Schema Migration

A change is ready when backed by evidence:

| Criterion | Minimum Evidence |
| --- | --- |
| Keys correct | Schema verifier confirms partition key, clustering key, and ordering |
| Data types correct | Checked every column used by entities and queries |
| Queries aligned | CQL includes full partition key; tested limits, paging, and ordering |
| Reproducible migration | Staging/test rebuilds the identical schema from scripts |
| Schema converged | Verified agreement and metadata after DDL |
| Old/new apps compatible | Tested parallel deployment phase where applicable |
| Data preserved | Backfill/reconciliation results verified when switching tables |
| Permissions/retention right | Verified roles, TTLs, and managed table options |
| Operational visibility | Schema error logs, query latency, timeouts, and alerts in place |
| Rollback plan | Documented steps if app code or projection changes fail |

For a brand-new schema, testing a few rows proves mapping works, not partition size or throughput. For major changes, test against data and traffic distributions representing the highest-frequency device, not just averages.

## 19. Hands-On Exercises

### Exercise A — Detecting the Wrong Partition Key

A migration in a test environment creates:

~~~sql
PRIMARY KEY ((device_id), event_day, event_time, event_id)
~~~

Whereas the mapping requires:

~~~sql
PRIMARY KEY ((device_id, event_day), event_time, event_id)
~~~

Identify at least three consequences for data distribution, `WHERE device_id = ? AND event_day = ?` queries, and partition size. Write a checklist to detect the mismatch via `system_schema.columns` or `TableMetadata`. Can you use `ALTER TABLE` to change it directly?

### Exercise B — Mismatched Data Type and Column Name

The application uses `@Column("received_at") Instant`, while the physical schema has `received_time text`. Explain why a read/write integration test will fail, what evidence to collect, and a compatible migration sequence to add `received_at timestamp` without breaking the older application version.

### Exercise C — Race During Rollout

A three-node cluster just had `firmware_version` added by a migration; two nodes see the new schema while one node still reports the old version. Explain why you should not immediately open new traffic, how to check schema agreement, and why checking `DESCRIBE TABLE` on a single node is insufficient.

### Exercise D — Changing the Query Pattern

Product wants the 100 most recent alerts by `siteId`. Propose a new table with an appropriate partition key, explain the backfill source, how to avoid duplicate events on retries, and a schema/data parity checklist before enabling the API.

### Exercise E — Creating an Automated Schema Contract

Starting from `EventSchemaVerifier`, add checks for `received_at timestamp`, the presence of `event_type text`, and a rule catching any clustering key divergence from the contract. Identify a case where the check should **block deployment**, and a case where adding a regular column should still permit deployment.

### Exercise F — Separating Schema Checks from Data Checks

A table's `PRIMARY KEY`, column types, and options all match; however, data from the past two days has not been backfilled yet. Design two separate verification suites: one for **schema agreement/mapping**, and one for **data completeness and consistency**. Explain why the two outcomes can conflict.

**Lesson completion criteria:** you can inspect the physical schema, accurately reconcile keys/types/ordering with Spring Data mappings, wait for schema agreement, distinguish adding columns from changing keys, and maintain a verifiable migration–test–rollout plan.

## References

- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): `CREATE TABLE`, `ALTER TABLE`, primary keys, and table options.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): designing schemas around access patterns.
- [Apache Cassandra — cqlsh](https://cassandra.apache.org/doc/stable/cassandra/managing/tools/cqlsh.html): `DESCRIBE` and schema inspection.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): `@Table`, `@PrimaryKeyClass`, `@PrimaryKeyColumn`, and converters.
- [Spring Data Cassandra — Schema Management](https://docs.spring.io/spring-data/cassandra/reference/cassandra/schema-management.html): how Spring Data manages schemas.
- [Spring Boot — Data / NoSQL](https://docs.spring.io/spring-boot/reference/data/nosql.html): `spring.cassandra.*` configuration.
- [Java Driver 4 — Schema Metadata](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/metadata/schema/): `TableMetadata`, `KeyspaceMetadata`, and schema inspection.
