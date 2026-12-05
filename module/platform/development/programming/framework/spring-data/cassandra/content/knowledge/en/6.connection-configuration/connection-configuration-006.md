# SessionFactory, CassandraMappingContext, and MappingCassandraConverter

## Learning objectives

When using **Spring Data Cassandra**, most business code only interacts with repositories or `CassandraTemplate`. However, to understand how a Java object is turned into a CQL statement and written into Apache Cassandra, you need to distinguish the underlying infrastructure components: **`CqlSession`**, **`SessionFactory`**, **`CassandraMappingContext`**, and **`MappingCassandraConverter`**.

After this lesson, you will be able to:

- Explain the distinct roles of `SessionFactory`, `CassandraMappingContext`, and `MappingCassandraConverter` in Spring Data Cassandra's architecture.
- Distinguish driver-level connectivity from mapping metadata and data conversion operations.
- Trace the write/read flow from an entity through `CassandraTemplate` down to a CQL table.
- Configure a Spring Boot application appropriately and recognize when auto-configuration should create the infrastructure beans.
- Analyze common errors related to keyspaces, table/column names, partition keys, data types, and custom conversions.
- Understand why proper mapping configuration cannot replace query-driven table design, consistency, paging, or performance measurement.

## 1. The big picture: connectivity and mapping are separate responsibilities

A Cassandra application must solve two concerns simultaneously:

1. **Communicating with the Cassandra cluster:** knowing contact points, local datacenter, authentication, security, keyspace, timeouts, and how to send CQL commands.
2. **Converting between Java and CQL data:** knowing which Java class maps to which table, which fields are partition/clustering keys, and what column names and types are used.

Spring Data Cassandra combines these two capabilities into a data-access API, yet each capability is provided by different components:

```mermaid
flowchart TD
    APP["Service / Repository"] --> TEMPLATE["CassandraTemplate"]
    TEMPLATE --> SF["SessionFactory"]
    TEMPLATE --> CONVERTER["MappingCassandraConverter"]
    SF --> SESSION["CqlSession (Java Driver)"]
    SESSION --> DB["Apache Cassandra Cluster"]
    CONVERTER --> CONTEXT["CassandraMappingContext"]
    CONTEXT --> META["Metadata: @Table, @PrimaryKey, @Column..."]
    CONVERTER --> CUSTOM["Custom conversions (when present)"]
```

This diagram is a **conceptual model** of responsibilities. Specific Spring Data versions or auto-configuration modes may introduce intermediate beans, yet the separation of roles remains the same.

| Component | Question it answers | Do not confuse with |
| --- | --- | --- |
| **`CqlSession`** | "How do I send CQL to the Cassandra cluster via the driver?" | A Java entity, a repository, or an ORM-style transactional session. |
| **`SessionFactory`** | "How does Spring Data access a CQL session through a unified infrastructure layer?" | Entity mapping configuration or creating a new session on every HTTP request. |
| **`CassandraMappingContext`** | "Which table/columns/keys does this Java class/property correspond to?" | Network connectivity or a CQL execution engine. |
| **`MappingCassandraConverter`** | "How do I convert data between entities and CQL values/rows using metadata and conversion rules?" | A query optimizer or partition distribution mechanism. |
| **`CassandraTemplate`** | "How does the application invoke CRUD/query operations and apply mapping?" | `JOIN` capabilities, RDBMS-style ACID transactions, or automatic performance guarantees. |

In this lesson, `SessionFactory` refers specifically to **Spring Data Cassandra's abstraction**. It is not equivalent to Hibernate/JPA's `SessionFactory`.

## 2. The connection layer: CqlSession and SessionFactory

### 2.1. What does CqlSession do?

`CqlSession` is the central API of the **Apache Cassandra Java Driver**. It represents a working session with a Cassandra cluster and is where the application or framework executes CQL.

Initializing `CqlSession` typically involves:

- **Contact points:** initial entry points for the driver to discover topology; not necessarily all nodes.
- **Local datacenter:** required for the driver to route to appropriate replicas according to its load-balancing strategy.
- **Default keyspace:** default namespace for CQL statements when using unqualified table names.
- **Authentication, TLS, and driver options:** depending on the deployment environment.
- **Timeouts, retries, and execution policies:** configured to match the application and workload characteristics.

A `CqlSession` is usually **created once and reused over the application's lifetime**, rather than created anew per query. The driver manages physical connections and request dispatch under the session; repeatedly building new sessions inflates connection and initialization overhead.

Pure Java Driver example to visualize the lowest layer:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("datacenter1")
        .withKeyspace("app_data")
        .build()) {

    session.execute("SELECT release_version FROM system.local");
}
```

This snippet illustrates the **raw driver**, not the recommended pattern to write every time a Spring Boot service needs data access. The values `datacenter1` and `app_data` are illustrative only: the datacenter and keyspace must exist and match the real cluster configuration. `try-with-resources` closes the session at the end of the block; in a Spring application, the container normally manages session lifecycle.

### 2.2. What does SessionFactory add?

`SessionFactory` is a **Spring Data Cassandra abstraction** enabling Spring's data-access components to work with a CQL session. A common implementation is `DefaultSessionFactory`, backed by the driver's `CqlSession`.

You can picture it as:

```text
Spring Repository / CassandraTemplate
                   |
            SessionFactory
                   |
          CqlSession (driver)
                   |
         Cassandra cluster
```

The benefit is that Spring Data's data layer has a unified integration point with the session executing CQL commands. **SessionFactory is not a tool for defining partition keys or converting entities into Rows**; that is the responsibility of mapping.

Lifecycle note: keep the session/`SessionFactory` at application scope and let Spring manage initialization and closing whenever possible. Do not call `close()` on a session injected into a service after each operation, because other services still rely on that session.

### 2.3. When network configuration is wrong, which layer do you fix?

If the application cannot connect to the cluster or the driver reports authentication/datacenter errors, check `CqlSession` details and driver configuration first:

- Contact points, port, and network reachability to the cluster.
- Whether local datacenter matches Cassandra's actual datacenter name.
- Credentials, TLS, and network policies.
- Whether the keyspace exists and the account has access permissions.

Adding `@Table` or rewriting a converter cannot fix TCP, TLS, or datacenter connection errors.

## 3. CassandraMappingContext: metadata map from Java to CQL

`CassandraMappingContext` is the Spring Data component that tracks **metadata of persistent entities**. It tells the framework which classes are persisted, what the table names are, which fields correspond to columns, and how primary keys are structured.

Common annotations:

| Annotation | Role |
| --- | --- |
| `@Table` | Binds an entity to a CQL table. |
| `@PrimaryKey` | Marks the primary key, including composite keys represented by a Java object. |
| `@PrimaryKeyClass` | Declares a class representing a composite primary key. |
| `@PrimaryKeyColumn` | Defines key components as `PARTITIONED` or `CLUSTERED`, along with ordinal position and ordering. |
| `@Column` | Declares the mapped column name for a property. |
| `@UserDefinedType` | Maps a Cassandra UDT when needed by the application. |

Metadata goes beyond class names. With a composite primary key:

```sql
CREATE TABLE events_by_device_day (
    device_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, bucket_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

Spring Data must understand that `device_id` and `bucket_day` **together form the partition key**, while `event_time` and `event_id` are **clustering columns**. Mistakenly marking a clustering column as a partition key alters key semantics, generates schema-incompatible statements, or breaks the intended read pattern.

### 3.1. Composite key mapping example

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class DeviceEventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "device_id", type = PrimaryKeyType.PARTITIONED, ordinal = 0)
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "bucket_day", type = PrimaryKeyType.PARTITIONED, ordinal = 1)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(
        name = "event_time", type = PrimaryKeyType.CLUSTERED,
        ordinal = 2, ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id", type = PrimaryKeyType.CLUSTERED,
        ordinal = 3, ordering = Ordering.ASCENDING)
    private UUID eventId;

    // Constructor, getters/setters, equals/hashCode per project conventions.
}
```

This is an **illustrative mapping skeleton**: add constructors and key-class methods following your project's source standards. For composite key objects, ensure Java equality rules accurately reflect all key components.

Entity containing this key:

```java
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

    // Constructor and getters/setters per project conventions.
}
```

Through the mapping context, Spring Data knows the path from `DeviceEvent.key.deviceId` to the `device_id` column, as well as regular columns. Java property names can differ from CQL column names if configuration/annotations make the mapping explicit.

### 3.2. What MappingContext does not do

`CassandraMappingContext` **does not automatically optimize data design**. It does not decide whether to bucket by hour or day, does not create extra tables per query pattern, does not distribute data across nodes, and does not solve hot partitions.

It is also **not where `SELECT` executes**. The mapping context describes data; when executing CQL, the session/driver layer communicates with Cassandra.

## 4. MappingCassandraConverter: converting entities and CQL values

`MappingCassandraConverter` uses metadata from `CassandraMappingContext` to convert data between Java representations and Cassandra-compatible representations.

On the **write** path, it reads entity properties, resolves column/key names, and converts Java values into types bindable to CQL statements. On the **read** path, it instantiates entities from returned rows, maps columns to properties, and applies conversion rules.

```text
Write path:
  DeviceEvent (Java)
      |
      v
  MappingCassandraConverter
      |  uses metadata from CassandraMappingContext
      v
  column/key values for Spring Data to bind and execute CQL
      |
      v
  SessionFactory -> CqlSession -> Cassandra

Read path:
  Cassandra -> CqlSession -> SessionFactory
      |
      v
  CQL result Row
      |
      v
  MappingCassandraConverter
      |
      v
  DeviceEvent (Java)
```

### 4.1. What does the converter handle in the example?

For table `events_by_device_day`:

| Java field | CQL type | Mapping meaning |
| --- | --- | --- |
| `UUID deviceId` | `uuid device_id` | First component of the partition key. |
| `LocalDate bucketDay` | `date bucket_day` | Second component of the partition key. |
| `Instant eventTime` | `timestamp event_time` | Time-based clustering column. |
| `UUID eventId` | `uuid event_id` | Clustering column distinguishing events with identical timestamps. |
| `String eventType` | `text event_type` | Regular data field. |
| `String payload` | `text payload` | Regular data field. |

The types above have standard mappings through Spring Data / the Java Driver. When a model includes custom domain types, nested types, or UDTs, additional annotations and conversion settings may be needed.

**The converter does not alter the partition key:** if an entity supplies an unintended `bucketDay` value, the converter still maps it cleanly to CQL, but the data is written into a different partition than the business logic expects. Standardize bucket derivation rules (for instance from UTC timestamps) in the application layer.

### 4.2. Custom conversions: when Java types do not map directly

Some applications use value objects, such as `OrderCode`, `Money`, or constrained identifier types. You may need to register conversions from a value object to a Cassandra-supported type and back.

Conceptual configuration flow:

```text
Value object (Java)
     |
     | @WritingConverter
     v
Supported CQL type (e.g. text or bigint)
     |
     | @ReadingConverter on read
     v
Value object (Java)
```

In Spring Data Cassandra, custom converters are registered in **`CassandraCustomConversions`** and used by `MappingCassandraConverter` once properly registered. Bean/configuration syntax varies by version; in Spring Boot, prefer the custom conversions configuration mechanism supported by your Boot version, and avoid creating competing converter beans in parallel.

When adding a conversion, verify:

1. **Both read and write directions exist** if data needs to round-trip.
2. **No information is lost** via type coercion, rounding, or timezone shifts.
3. **The CQL schema still matches** the target type—e.g., do not write arbitrary strings into a `uuid` column.
4. **Primary keys remain deterministic**: an inconsistent conversion could turn the same business object into different partition key values.

### 4.3. Converter vs. manual RowMapper

When using `CassandraTemplate` with mapped entities, the framework uses the converter to read and write entities. If the application calls `CqlSession.execute(...)` directly and receives a driver `Row`, application code must extract columns and convert data manually or invoke the appropriate mapping API.

Driver-layer example:

```java
// Example extracting values from a Row at the driver layer:
Row row = resultSet.one();
if (row != null) {
    UUID deviceId = row.getUuid("device_id");
    Instant eventTime = row.getInstant("event_time");
}
```

This assumes `resultSet` comes from a valid query and necessary driver imports are present. The Spring Data converter is helpful when you want a `DeviceEvent` object instead of reading individual columns manually like this.

## 5. How the components work together with CassandraTemplate and repositories

A service typically calls a repository or `CassandraTemplate`:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Query("""
        SELECT * FROM events_by_device_day
        WHERE device_id = ?0 AND bucket_day = ?1
        LIMIT ?2
        """)
    List<DeviceEvent> latestInDay(UUID deviceId, LocalDate day, int limit);
}
```

In this example, the repository expresses **a query pattern that knows the full partition key**. At runtime:

1. The repository determines the operation from the method and declared CQL query.
2. Spring Data binds parameters and sends the query through the session execution layer.
3. The driver receives the Cassandra result rows.
4. The converter, using the mapping context, transforms returned rows into `DeviceEvent` instances.

A mapping change can affect multiple repositories simultaneously because they share the application's mapping metadata and converter. That is why column-name errors, entity ID mismatches, and custom conversion bugs should be investigated at the mapping layer rather than patching individual queries ad hoc.

### When to use CassandraTemplate?

`CassandraTemplate` is useful when you need finer control over CQL/object operations than default repository CRUD provides. Depending on requirements, the application can construct queries via Spring Data's query API or supply targeted CQL.

However, whether using repositories, `CassandraTemplate`, or direct driver queries:

- `WHERE` must still satisfy Cassandra's partition key and clustering column rules.
- `LIMIT` does not make a multi-partition scan cheap.
- Paging, consistency level, and timeouts must still be configured for the workload.
- Mapping does not add `JOIN` support or relational transactions to Cassandra.

The Java access layer operates on the chosen schema; **query-driven table design remains the developer's responsibility**.

## 6. Configuring with Spring Boot: starting minimal

In many projects using Spring Boot and a Boot-compatible Spring Data Cassandra starter, this infrastructure is **auto-configured**. As a result, you usually do not need to manually define `CqlSession`, `SessionFactory`, `CassandraMappingContext`, `MappingCassandraConverter`, and `CassandraTemplate` beans.

Example `application.yml` for a local environment with Cassandra running:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: app_data
```

The `spring.cassandra.*` property names are standard in modern Spring Boot generations. Older generations used a different namespace; always check documentation for **the exact Spring Boot version you run**, and never mix properties from two generations.

**Conditions for the example to work:** keyspace `app_data` already exists, Cassandra has a datacenter named `datacenter1`, the driver has access, and the Spring Data Cassandra dependency is compatible. The configuration above omits real-world authentication/TLS.

### 6.1. Why let Boot create beans when no special customization is needed?

Infrastructure components depend on one another. If you manually declare only `MappingCassandraConverter` while omitting custom conversions, entity scanning, or custom type metadata, read/write behavior can diverge from expected defaults.

A safe approach:

1. Start with connection configuration and a simple entity.
2. Verify that repositories read and write cleanly against an existing schema.
3. Only customize beans/converters when you have a **concrete requirement**, such as custom value objects, a naming strategy, or driver settings not expressible via properties.
4. When customizing, ensure all beans share **the same consistent mapping context and conversion set**.

### 6.2. When configuring manually, what depends on what?

Illustrative wiring pseudocode diagram, **not a complete copy-paste configuration**:

```text
CqlSession                    <- driver + topology/security/keyspace
    |
    v
DefaultSessionFactory         <- adapter for SessionFactory
    |
    +-------------------------+
                              |
CassandraMappingContext       |
    |                         |
    v                         |
MappingCassandraConverter     |
    |                         |
    +------------+------------+
                 |
                 v
           CassandraTemplate
                 |
                 v
          Repository / Service
```

In non-Spring-Boot or deeply customized setups, you must also consider **entity scanning**, custom conversions, naming strategies, UDT mapping, and session lifecycle. Building upon the abstract configuration classes or extension points provided by your Spring Data Cassandra version is usually more maintainable than wiring the entire bean graph from scratch.

### 6.3. Do not mix two configuration sources

A common mistake is configuring `spring.cassandra.*` so Boot creates a `CqlSession`, and also defining another session via `CqlSession.builder()` in a separate `@Configuration` class. The result can be multiple sessions pointing to different keyspaces or datacenters, causing bean confusion and wasted resources.

If you need a customized session, clearly define which bean owns responsibility and how Boot/Spring Data will consume it. Never add extra beans "just in case" without checking what auto-configuration already creates.

## 7. Real-world scenario: data saves fine, but reads back wrong

Suppose the CQL table is defined as:

```sql
CREATE TABLE users_by_id (
    user_id uuid PRIMARY KEY,
    display_name text,
    joined_at timestamp
);
```

Java entity:

```java
@Table("users_by_id")
public class UserProfile {

    @PrimaryKey("user_id")
    private UUID userId;

    @Column("display_name")
    private String displayName;

    @Column("joined_at")
    private Instant joinedAt;

    // Constructor and getters/setters per project conventions.
}
```

If you omit `@Column("display_name")` and rely on the property name `displayName`, the framework may apply a default or custom naming strategy. Do not guess the result without checking the mapping configuration: the generated column name may differ from expectations, especially with quoted, case-sensitive CQL identifiers.

Debugging procedure:

1. Inspect the **actual schema** of the table in the application's keyspace.
2. Cross-check `@Table`, `@PrimaryKey`, `@Column`, and naming strategy configuration.
3. Inspect the entity metadata used by the mapping context.
4. Confirm Java types match CQL types and custom converters are registered.
5. Run a CQL query with the full partition key to separate mapping errors from query-design errors.

If a direct CQL query succeeds while reading through a repository fails conversion or cannot find a column, focus investigation on mapping/converters. If direct driver execution also fails due to missing keyspace or lack of permissions, fix connectivity/Cassandra configuration first.

## 8. Common errors and how to distinguish causes

| Symptom | Layer to check first | Example causes |
| --- | --- | --- |
| Cannot connect to Cassandra | `CqlSession`/driver | Wrong contact point, local datacenter, TLS, or credentials. |
| Table not found | Keyspace and schema | Session on wrong keyspace, table not created, wrong qualified name. |
| Reading/writing wrong column name | `CassandraMappingContext` | Mapping annotation or naming strategy differs from CQL schema. |
| Cannot convert Java ↔ CQL type | `MappingCassandraConverter` | Incompatible values, missing or one-way custom conversions. |
| Query fails due to missing partition key | Schema/CQL design | Repository queries by a regular column when the table does not support it. |
| Query is slow despite valid mapping | Data model and operations | Hot partition, tombstones, fan-out, large payload, unsuitable consistency/timeout. |
| Multiple session/converter beans | Spring configuration | Manual declarations overlapping auto-configuration, ambiguous injection. |

### Misconceptions to avoid

**Misconception 1 — "SessionFactory opens a new connection on every repository call."** In standard architecture, `CqlSession` is long-lived and reused; the driver manages physical connections. Never design repositories assuming each method call opens and closes an independent connection.

**Misconception 2 — "MappingContext knows the primary key so it optimizes queries automatically."** Metadata tells the framework which columns form the key; Spring Data cannot create indexes or alter schemas to make an arbitrary `WHERE` clause efficient.

**Misconception 3 — "The converter turns any Java type into CQL."** Only supported types or properly configured custom conversions map cleanly. Cassandra data types have their own constraints.

**Misconception 4 — "Changing an annotation changes the schema."** Annotations tell Spring Data how to interpret the entity; they do not ensure the live schema has been migrated safely. In production, use an explicit schema management plan rather than relying on application startup to alter every table.

**Misconception 5 — "Using CassandraTemplate bypasses consistency and paging."** The template simplifies calling data operations; requirements around consistency, page size, timeouts, and partition distribution still apply.

## 9. Connecting partition keys, consistency, and performance

The `events_by_device_day` example has partition key `(device_id, bucket_day)` to read a device's events for a given day. Even with completely accurate mapping, two queries carry very different costs:

```sql
-- Suitable: both partition key components are present
SELECT *
FROM events_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND bucket_day = '2026-11-25'
LIMIT 100;

-- Unsuitable for the current partition key:
-- Finding events for a device across all days without knowing bucket_day.
-- SELECT * FROM events_by_device_day WHERE device_id = ...;
```

`CassandraMappingContext` knows how to map both queries back to the entity, yet it cannot remove the requirement to query by the full partition key. If an API must span multiple days, the application must determine which buckets to read and may need an additional table design.

Similarly:

- **Consistency level** controls replica acknowledgment per configuration and topology; it cannot fix wrong mapping.
- **Paging** enables sequential reads using paging state, not equivalent to SQL's arbitrary `OFFSET`.
- **Partition key** determines where data lives and how load is distributed; the converter never changes partition placement.
- **Driver metrics** and latency tracking help distinguish connection/timeout problems from data-model issues.

Set a clear responsibility for each layer: **the driver connects and executes**, **mapping describes structure**, **the converter transforms data**, **templates/repositories expose operations**, and **CQL schema plus business flows determine whether a query fits**.

## 10. How to self-verify configuration in a project

Before shipping a new entity, verify in this order:

1. **Check the connection layer:** the application builds a `CqlSession` to the right datacenter and keyspace with proper permissions.
2. **Check the bean graph:** the expected session factory, mapping context, converter, and template beans exist without accidental duplicates.
3. **Check the schema:** actual tables and columns exist with CQL types matching expected Java types.
4. **Check mapping:** `@Table`, `@PrimaryKey`, `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@Column`; especially partition and clustering columns.
5. **Check conversions:** basic types, date/time types, UDTs, or value objects map accurately on both read and write.
6. **Check queries:** `WHERE` includes the full partition key; clustering columns are used in CQL-supported order.
7. **Check operational semantics:** consistency, paging, timeouts, and partition sizes fit real requests.
8. **Check failure paths:** distinguish connection failures, missing tables, insufficient permissions, type mismatches, and invalid query patterns.

For custom conversions, test write → read-back (*round-trip*) on representative data. For composite keys, verify that records differing only in clustering columns reside in the same partition when the partition key matches and can be queried as intended.

## 11. Practice exercises

**Scenario A — Wrong datacenter**

The application fails to initialize `CqlSession` because the configured local datacenter does not match Cassandra's datacenter. Should you modify `MappingCassandraConverter`?

**Hint:** No. This is a topology/driver configuration issue at the `CqlSession` layer. The mapping converter only handles data mapping.

**Scenario B — Different column names**

The table has a `created_at timestamp` column, the entity has a `createdAt` property, and you get a column-name error. Which component should you inspect?

**Hint:** Compare the CQL schema against `@Column`, the naming strategy, and `CassandraMappingContext` metadata; then verify the converter reads/writes `Instant` properly.

**Scenario C — Query missing bucket**

A repository wants to fetch all events for a `device_id` over an entire year, while the table uses `PRIMARY KEY ((device_id, bucket_day), event_time, event_id)`. Can this be fixed by adding a custom converter?

**Hint:** No. A converter cannot change partition key rules. The application must determine the relevant `bucket_day` values and query across those partitions, or introduce a dedicated table for that access pattern.

**Scenario D — Duplicate beans**

A Spring Boot project already auto-configures Cassandra, yet a custom configuration class also defines `CqlSession`, `SessionFactory`, and `MappingCassandraConverter`. What risks can arise?

**Hint:** Bean injection may become ambiguous, or different components may end up using different sessions, keyspaces, mapping conventions, and custom conversions. Establish one clear configuration strategy aligned with your Spring Boot/Spring Data version.

## Summary

The three components **`SessionFactory`**, **`CassandraMappingContext`**, and **`MappingCassandraConverter`** sit at distinct layers of Spring Data Cassandra. `SessionFactory` brings `CqlSession`'s CQL execution into Spring's data layer; `CassandraMappingContext` captures entity-to-schema metadata; `MappingCassandraConverter` uses metadata and conversion rules to read and write Java data. `CassandraTemplate` and repositories combine these responsibilities into an application API.

When troubleshooting, pinpointing the right layer yields fast, accurate fixes: **connectivity** in session/driver, **table/column/key names** in mapping, **data types** in the converter, and **query cost** in partition design, CQL, and Cassandra operations. Understanding these infrastructure layers provides a clear, safe, and effective foundation for accessing Apache Cassandra with Spring Data Cassandra.
