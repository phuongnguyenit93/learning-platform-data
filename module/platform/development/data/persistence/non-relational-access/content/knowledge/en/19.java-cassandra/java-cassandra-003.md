# Parameter Binding, Type Mapping, and Managing Prepared Statements

## 1. Why Are Binding and Prepared Statements Foundational to Java Cassandra?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses multiple NoSQL models: MongoDB for documents, Redis for key-value, Cassandra for wide-column, and Neo4j for graphs. In the **Java and Cassandra** chapter, this topic focuses on **parameter binding, type mapping, and managing prepared statements** when an application uses the Apache Cassandra Java Driver.

Suppose the Order Service receives an event:

~~~text
tenantId   = tenant-a
customerId = cust-01
month      = 202611
occurredAt = 2026-11-29T08:30:00Z
eventId    = 7b69022e-8f5b-4b64-b4e6-19248df672c9
eventType  = ORDER_CREATED
orderId    = ord-102
~~~

The application needs to write the event to Cassandra and then retrieve the customer's 30 most recent events for the month. If Java code concatenates values into a CQL string, it risks quoting bugs, UUID/timestamp type errors, CQL injection, or increased prepare/parse overhead. If every request creates a new <code>CqlSession</code> or indiscriminately prepares new statements, connections and metadata can put unnecessary pressure on both driver and server.

The right approach is:

1. Design tables with **partition keys and clustering keys** matching queries.
2. Use a single <code>CqlSession</code> whose lifecycle is managed by the application.
3. **Prepare** CQL statements with bind markers, typically during startup/repository initialization.
4. On each request, create a new **BoundStatement** with validated and properly typed data.
5. Execute according to the chosen consistency level, timeout, and idempotence policy.
6. Read <code>Row</code> values with typed getters; handle nulls, timeouts, paging, and retries.
7. Reuse <code>PreparedStatement</code> instances; do not share mutable builder state across threads.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish <code>SimpleStatement</code>, <code>PreparedStatement</code>, <code>BoundStatement</code>, and <code>BoundStatementBuilder</code>.
- Use **positional** and **named** bind markers within CQL's constraints.
- Correctly map <code>text</code>, <code>int</code>, <code>bigint</code>, <code>timestamp</code>, <code>date</code>, <code>time</code>, <code>uuid</code>, <code>timeuuid</code>, <code>decimal</code>, <code>varint</code>, <code>blob</code>, collections, UDTs, and tuples.
- Explain <code>null</code>, <code>UNSET</code>, and actual values for INSERT/UPDATE.
- Ensure complete partition keys are bound so the driver can compute the routing key.
- Manage prepared statement caching/re-preparing and schema changes.
- Properly use <code>CqlSession</code> and prepared statements inside Spring singletons.
- Avoid unsafe replays with counters, TTLs, list operations, and unknown timeouts.
- Test against real Cassandra to verify data types, schema, routing, and concurrency.

## 2. Layers in a Cassandra Query from Java

~~~mermaid
flowchart LR
    A["Application command / event"] --> B["Validate data"]
    B --> C["Reused PreparedStatement"]
    C --> D["Bind values → BoundStatement"]
    D --> E["CqlSession"]
    E --> F["Driver codec + routing"]
    F --> G["Coordinator / Cassandra replicas"]
    G --> H["ResultSet / Row"]
    H --> I["Map to domain DTO"]
~~~

Four core objects:

| Object | Meaning | When Created / Used |
|---|---|---|
| <code>CqlSession</code> | Manages connections, metadata, topology, execution | One long-lived instance, typically a Spring bean |
| <code>PreparedStatement</code> | Prepared CQL, metadata for bind variables and result columns | Created once per query shape, reused |
| <code>BoundStatement</code> | Prepared query attached to concrete values and execution options | Created per invocation |
| <code>BoundStatementBuilder</code> | Builder mutating values/options before building | Used locally within a single request/thread |

A <code>PreparedStatement</code> **does not hold per-request data**. It describes the statement and server metadata; the bound statement carries the data of a single execution. This property prevents mixing request A's IDs into request B in a multithreaded service.

### 2.1. Prepare vs. Execute

~~~mermaid
sequenceDiagram
    participant Repo as Java Repository
    participant Driver as CqlSession/Driver
    participant Cass as Cassandra

    Repo->>Driver: prepare(CQL with bind markers)
    Driver->>Cass: PREPARE if needed
    Cass-->>Driver: prepared ID + metadata
    Driver-->>Repo: PreparedStatement
    loop Each request
        Repo->>Driver: bind(values)
        Repo->>Driver: execute(BoundStatement)
        Driver->>Cass: EXECUTE prepared ID + encoded values
        Cass-->>Driver: Result rows / write result
        Driver-->>Repo: ResultSet / Row
    end
~~~

Simplified diagram: the driver maintains a cache and can prepare on required nodes, while also re-preparing if a server forgets a statement. Never assert that every <code>PreparedStatement</code> initialization always performs exactly one network round trip, or that a prepared statement remains valid forever on every node.

### 2.2. Preparing Does Not Fix a Poorly Modeled Query

A <code>WHERE event_type = ?</code> query missing the partition key on a table partitioned by tenant/customer/month can still be rejected by Cassandra or perform poorly. Bind markers keep values separate from CQL syntax; **they do not turn a full scan into a partition-local lookup**. Access-pattern design remains a prerequisite.

## 3. Sample Schema Used Throughout

An illustrative keyspace with datacenter-aware replication:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_app
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
}
AND durable_writes = true;
~~~

This is an **illustrative schema for a DC named dc1 with RF=3**. Do not run it on a single-node cluster and expect <code>LOCAL_QUORUM</code> to provide production-equivalent availability. If the DC name differs, replace it with the actual cluster name; replica counts and topology must match the environment.

History table:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.activities_by_customer_month (
    tenant_id text,
    customer_id text,
    bucket_yyyymm int,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    order_id text,
    payload_json text,
    total_cents bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_yyyymm),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

Meaning:

- <code>(tenant_id,customer_id,bucket_yyyymm)</code> is the composite partition key; all components must be bound to query a partition efficiently.
- <code>occurred_at</code> and <code>event_id</code> are clustering columns, defining row identity and ordering within the partition.
- Remaining fields are regular columns; they do not automatically become query keys.
- An INSERT with the full primary key has upsert/cell-overwrite semantics under timestamp conflict rules; there cannot be two independent rows with the same primary key.

### 3.1. CQL Statements to Prepare

INSERT:

~~~sql
INSERT INTO activity_app.activities_by_customer_month
  (tenant_id, customer_id, bucket_yyyymm,
   occurred_at, event_id, event_type, order_id,
   payload_json, total_cents)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
~~~

SELECT:

~~~sql
SELECT occurred_at, event_id, event_type, order_id, total_cents
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
LIMIT ?;
~~~

Single-field UPDATE:

~~~sql
UPDATE activity_app.activities_by_customer_month
SET payload_json = ?
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Look at all three statements: **the CQL syntax is static while values vary via binding**, never via string concatenation.

### 3.2. Two Easy Mistakes with PRIMARY KEY

For example, <code>PRIMARY KEY (tenant_id, customer_id, occurred_at)</code> has **only tenant_id** as the partition key. To make the partition key consist of both tenant and customer, you must write <code>PRIMARY KEY ((tenant_id, customer_id), occurred_at)</code>. Parentheses change data placement, not just syntax formatting.

An event occurring at the same timestamp as another still needs <code>event_id</code> to distinguish the two rows. <code>timestamp</code> has millisecond precision and real data can collide in time; do not rely on timestamp as a unique key unless the source guarantees uniqueness.

## 4. CqlSession Initialization and Lifecycle

Java Driver 4.x exposes APIs under the <code>com.datastax.oss.driver.api</code> namespace. Illustrative Maven artifact:

~~~xml
<dependency>
    <groupId>com.datastax.oss</groupId>
    <artifactId>java-driver-core</artifactId>
    <version>4.17.0</version>
</dependency>
~~~

This version **only illustrates the Driver 4.x line**, without asserting it is the latest or suitable for every deployment. Verify compatibility with your Cassandra server, JDK, SSL/auth, and project dependency management.

### 4.1. Session for a Synchronous Application

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public class CassandraBootstrap {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("activity_app")
                .build()) {

            System.out.println(
                session.getMetadata().getKeyspaces().keySet());
        }
    }
}
~~~

<code>CqlSession</code> can be shared across multiple threads by Driver 4.x design. It owns connection pools/topology and metadata; creating a session per HTTP request adds unnecessary connections, handshakes, and overhead.

In production, externalize contact points, local DC, SSL, auth provider, and settings. Pass the exact Cassandra DC name to <code>withLocalDatacenter</code>; a wrong DC can leave the driver with no eligible nodes to send requests to.

### 4.2. Spring Bean to Manage Resource Closing

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.net.InetSocketAddress;

@Configuration
public class CassandraClientConfig {

    @Bean(destroyMethod = "close")
    CqlSession cqlSession() {
        return CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("activity_app")
                .build();
    }
}
~~~

Host and port are for demo purposes only. When using Spring Boot/Spring Data Cassandra auto-configuration, consider using the **framework-created session** and avoid unintentionally configuring a second session. Repositories do not close the session after each <code>execute</code>; Spring invokes <code>close</code> when the application context stops.

### 4.3. A Spring Singleton Does Not Make Every Builder Thread-Safe

A repository bean can hold <code>final PreparedStatement</code> fields. Each request obtains its own <code>BoundStatement</code> from them. However, you must never hold **a single mutable <code>BoundStatementBuilder</code>** in a field and let requests mutate its bind values concurrently.

## 5. Prepare CQL Once, Bind Many Times

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement insertActivity = session.prepare(
    "INSERT INTO activity_app.activities_by_customer_month " +
    "(tenant_id, customer_id, bucket_yyyymm, occurred_at, " +
    "event_id, event_type, order_id, payload_json, total_cents) " +
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");
~~~

<code>prepare()</code> informs the server/driver of the statement and bind marker definitions. That allows the driver to encode values into proper CQL types and compute routing keys when sufficient information is present.

### 5.1. Why Not Concatenate Strings?

Wrong:

~~~java
// ANTI-PATTERN: never do this with user data.
String cql = "SELECT * FROM activity_app.activities_by_customer_month "
        + "WHERE customer_id = '" + userSuppliedCustomerId + "'";
session.execute(cql);
~~~

Problems:

- User input alters CQL syntax: escaping/injection bugs.
- The query also omits tenant and bucket to locate the partition.
- UUID/timestamp/string have distinct types and formatting rules.
- Query text varies by input, reducing reuse of prepared metadata.
- Hard to classify/bound query shapes and attach metrics.

Right: use statements with <code>?</code> or named markers, bind typed values, and keep table/column names fixed in code.

### 5.2. Prepare per *Query Shape*, Not per Parameter Value

Different requests:

~~~text
tenant-a / cust-01 / 202611
tenant-a / cust-02 / 202611
tenant-b / cust-01 / 202610
~~~

can all use the **same PreparedStatement** as long as the CQL text and corresponding metadata are identical, differing only in BoundStatement values.

A common pattern:

~~~java
final class ActivityStatements {
    final PreparedStatement insert;
    final PreparedStatement recent;

    ActivityStatements(CqlSession session) {
        insert = session.prepare(
            "INSERT INTO activity_app.activities_by_customer_month "
          + "(tenant_id, customer_id, bucket_yyyymm, occurred_at, "
          + "event_id, event_type, order_id, payload_json, total_cents) "
          + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");

        recent = session.prepare(
            "SELECT occurred_at, event_id, event_type, order_id, total_cents "
          + "FROM activity_app.activities_by_customer_month "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND bucket_yyyymm = ? LIMIT ?");
    }
}
~~~

In Spring, this class can be a singleton bean constructed after <code>CqlSession</code> is ready. Preparing can fail if the schema does not exist yet, permissions are missing, nodes are unavailable, or CQL is invalid; startup/migration needs a suitable strategy.

### 5.3. Prepared Metadata Can Change with Schema

After an ALTER TABLE, keyspace/table change, or column type change, metadata of a prepared statement may become invalid. The driver handles node-level prepared state and re-preparing when needed, yet you cannot **change a column from text to uuid**, keep binding String as before, and expect it to fix itself automatically. Controlled migrations, compatibility tests, and a deployment strategy are required.

## 6. Positional Binding: Exact Order and Types

For the nine-marker INSERT from earlier:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.time.Instant;
import java.util.UUID;

BoundStatement write = insertActivity.bind(
        "tenant-a",                              // 0: tenant_id text
        "cust-01",                               // 1: customer_id text
        202611,                                  // 2: bucket int
        Instant.parse("2026-11-29T08:30:00Z"),  // 3: timestamp
        UUID.fromString(
            "7b69022e-8f5b-4b64-b4e6-19248df672c9"), // 4: uuid
        "ORDER_CREATED",                         // 5: event_type
        "ord-102",                               // 6: order_id
        "{\"source\":\"orders\"}",              // 7: payload text
        259000L)                                 // 8: total_cents bigint
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(write);
~~~

Values are supplied in the **order of bind markers in the CQL**, not the order of columns in the schema. If <code>tenant_id</code> and <code>customer_id</code> are swapped because both are Strings, the driver may not catch any type error, yet data gets written to the wrong logical partition.

### 6.1. The Danger of Two Parameters with the Same Type

~~~java
// Logic bug: both are String, so the codec may not catch it.
insertActivity.bind(customerId, tenantId, bucket, ...);
~~~

This can cause tenant leakage and fragment data under the wrong keys. Safeguards:

- Use clear parameter names.
- Use domain value objects/validators before binding.
- Use named markers on long queries to lower permutation risk.
- Write integration tests checking rows in the right partition with a full-key SELECT.
- Do not just test that "execute succeeded".

### 6.2. Binding Values Does Not Guarantee Complete Partition-Key Fields

A statement missing a proper partition-key WHERE clause still does not become an efficient token-aware query just by having prepared markers. CQL must be designed properly from the start; the driver can build a routing key when the statement has full bind values for the partition key components and required metadata.

### 6.3. Should Every Dynamic Value Use Binding?

For condition values, keys, timestamps, and compatible LIMITs, **always use bind markers**. However, you cannot bind a marker in place of **table names, column names, or CQL keywords** like regular values. If the application supports dynamic table/column selection, allowlist permitted identifiers instead of concatenating arbitrary input.

## 7. Named Binding: Reducing Parameter Swaps

CQL prepared statements support **named bind markers** with the appropriate syntax:

~~~sql
INSERT INTO activity_app.activities_by_customer_month
    (tenant_id, customer_id, bucket_yyyymm,
     occurred_at, event_id, event_type, order_id,
     payload_json, total_cents)
VALUES (
    :tenant, :customer, :bucket,
    :time, :event_id, :type, :order_id,
    :payload, :total
);
~~~

Creating the prepared statement:

~~~java
PreparedStatement namedInsert = session.prepare(
    "INSERT INTO activity_app.activities_by_customer_month "
  + "(tenant_id, customer_id, bucket_yyyymm, occurred_at, "
  + "event_id, event_type, order_id, payload_json, total_cents) "
  + "VALUES (:tenant, :customer, :bucket, :time, "
  + ":event_id, :type, :order_id, :payload, :total)");
~~~

Binding via builder:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatementBuilder;

BoundStatementBuilder builder =
        namedInsert.boundStatementBuilder();

BoundStatement namedWrite = builder
        .setString("tenant", "tenant-a")
        .setString("customer", "cust-01")
        .setInt("bucket", 202611)
        .setInstant("time", Instant.parse(
            "2026-11-29T08:30:00Z"))
        .setUuid("event_id", UUID.fromString(
            "7b69022e-8f5b-4b64-b4e6-19248df672c9"))
        .setString("type", "ORDER_CREATED")
        .setString("order_id", "ord-102")
        .setString("payload", "{\"source\":\"orders\"}")
        .setLong("total", 259000L)
        .setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM)
        .build();

session.execute(namedWrite);
~~~

Named markers help when statements are long and have multiple values of the same type. However:

- Marker names are **placeholder names**, not necessarily CQL field names. In the example, <code>:tenant</code> represents <code>tenant_id</code>.
- Marker names must follow CQL and API identifier rules, including duplicates or quoted identifiers.
- Never derive marker names dynamically from user input.
- There are limits/ambiguities when the same marker name appears multiple times; use unique names and test metadata.
- A new statement using named markers is still a distinct query shape; never generate different marker names per request.

### 7.1. When to Use Positional Instead of Named?

Positional <code>bind(...)</code> is concise for statements with few markers and easily verified structure; named builders fit many fields or complex updates. Both are handled as CQL prepared statements by server/driver; there is no guarantee that "named is always faster" or "positional always has lower overhead".

### 7.2. Index Binding with Explicitly Typed Getters/Setters

If you want to avoid <code>bind(varargs)</code>, the builder supports positional typed setters:

~~~java
BoundStatement select = recentPrepared.boundStatementBuilder()
        .setString(0, "tenant-a")
        .setString(1, "cust-01")
        .setInt(2, 202611)
        .setInt(3, 30)
        .build();
~~~

This reduces the risk of codecs failing to infer types from <code>Object...</code> in complex cases, yet retains the risk of **swapping indexes**. Use enums/constants for indexes or named markers for easier code review.

## 8. CQL ↔ Java Mapping Table in Driver 4.x

Actual getters/setters and codecs depend on the built-in codec registry, driver version, column type, and custom codecs. The table below describes common mappings:

| CQL Type | Typical Java Type | API / Notes |
|---|---|---|
| <code>ascii</code>, <code>text</code>, <code>varchar</code> | <code>String</code> | <code>setString</code>, <code>getString</code> |
| <code>boolean</code> | <code>Boolean</code>/<code>boolean</code> | <code>setBoolean</code>, <code>getBoolean</code>; check null |
| <code>tinyint</code> | <code>Byte</code>/<code>byte</code> | <code>setByte</code>, <code>getByte</code> |
| <code>smallint</code> | <code>Short</code>/<code>short</code> | <code>setShort</code>, <code>getShort</code> |
| <code>int</code> | <code>Integer</code>/<code>int</code> | <code>setInt</code>, <code>getInt</code> |
| <code>bigint</code> | <code>Long</code>/<code>long</code> | <code>setLong</code>, <code>getLong</code> |
| <code>counter</code> | <code>Long</code>/<code>long</code> | Counter UPDATE statements have special semantics |
| <code>float</code> | <code>Float</code>/<code>float</code> | Floating-point precision loss |
| <code>double</code> | <code>Double</code>/<code>double</code> | Unsuitable for exact currency |
| <code>decimal</code> | <code>BigDecimal</code> | <code>setBigDecimal</code>, <code>getBigDecimal</code> |
| <code>varint</code> | <code>BigInteger</code> | <code>setBigInteger</code>, <code>getBigInteger</code> |
| <code>timestamp</code> | <code>Instant</code> | <code>setInstant</code>, <code>getInstant</code>; millisecond precision |
| <code>date</code> | <code>LocalDate</code> | <code>setLocalDate</code>, <code>getLocalDate</code> |
| <code>time</code> | <code>LocalTime</code> | <code>setLocalTime</code>, <code>getLocalTime</code> |
| <code>uuid</code> | <code>UUID</code> | <code>setUuid</code>, <code>getUuid</code> |
| <code>timeuuid</code> | UUID with valid version/time semantics | Do not pass UUID v4 to a timeuuid column |
| <code>blob</code> | <code>ByteBuffer</code> | <code>setByteBuffer</code>, <code>getByteBuffer</code> |
| <code>inet</code> | <code>InetAddress</code> | <code>setInetAddress</code>, <code>getInetAddress</code> |
| <code>duration</code> | <code>CqlDuration</code> | Not equivalent to <code>java.time.Duration</code> in all cases |
| <code>list&lt;T&gt;</code> | <code>List&lt;T&gt;</code> | Element type codec, <code>setList/getList</code> |
| <code>set&lt;T&gt;</code> | <code>Set&lt;T&gt;</code> | Element type codec, <code>setSet/getSet</code> |
| <code>map&lt;K,V&gt;</code> | <code>Map&lt;K,V&gt;</code> | <code>setMap/getMap</code> |
| UDT | <code>UdtValue</code> | CQL user-defined type schema must exist |
| Tuple | <code>TupleValue</code> | CQL tuple elements by position |

### 8.1. Time Precision

Example:

~~~java
Instant instant =
        Instant.parse("2026-11-29T08:30:00.123456789Z");

BoundStatement b = namedInsert.boundStatementBuilder()
        .setInstant("time", instant)
        // Other bind markers must also be populated.
        .build();
~~~

CQL <code>timestamp</code> stores instants to **millisecond** precision; sub-millisecond nanoseconds are not fully preserved on round-trip. If a use case requires strict ordering among events within the same millisecond, add a stable event ID or appropriate timeuuid to the clustering key rather than relying on nanosecond timestamps as unique keys.

<code>date</code> is a calendar date without time of day, and <code>time</code> represents time of day; neither attaches a zone offset automatically. If business rules bucket by local timezone, compute boundaries with an explicit <code>ZoneId</code> before binding.

### 8.2. Money: bigint Cents or decimal?

The activity table example uses <code>total_cents bigint</code>:

~~~java
long totalCents = 259_000L;

BoundStatement statement = namedInsert
        .boundStatementBuilder()
        .setLong("total", totalCents)
        // ... other markers ...
        .build();
~~~

If the business requires arbitrary decimal precision, choose CQL <code>decimal</code> with <code>BigDecimal</code> and define scale/rounding. Do not bind <code>double</code> to a decimal column expecting exact monetary arithmetic.

### 8.3. Blob and ByteBuffer

~~~java
import java.nio.ByteBuffer;

ByteBuffer value = ByteBuffer.wrap(new byte[] {1, 2, 3});
// With a blob column and matching prepared statement:
// builder.setByteBuffer("payload_blob", value);
~~~

<code>ByteBuffer</code> maintains position/limit and may share backing memory. Do not mutate/reuse the backing array before the driver has safely processed it in an async operation, and avoid copying huge blobs needlessly. Cassandra is not object storage for arbitrary large files inside every row.

## 9. NULL, UNSET, and Unmodified Fields

One of the hardest bugs to diagnose with prepared statements is confusing **NULL** with **UNSET**.

In standard CQL write semantics:

- **Concrete value:** writes/updates the cell with the bound value.
- **NULL:** in INSERT/UPDATE, can mean deleting the cell/creating a tombstone per Cassandra semantics, not "skip this field".
- **UNSET:** skips the specified bind marker in supported writes so the corresponding column is not modified; does not create a tombstone merely because a marker was left unassigned.

Table example:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.customer_profiles (
    tenant_id text,
    customer_id text,
    display_name text,
    phone text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id), customer_id)
);
~~~

UPDATE:

~~~sql
UPDATE activity_app.customer_profiles
SET display_name = ?, phone = ?
WHERE tenant_id = ? AND customer_id = ?;
~~~

### 9.1. Changing Only the Name, Keeping Phone Untouched

~~~java
PreparedStatement patchProfile = session.prepare(
    "UPDATE activity_app.customer_profiles "
  + "SET display_name = ?, phone = ? "
  + "WHERE tenant_id = ? AND customer_id = ?");

BoundStatementBuilder builder =
        patchProfile.boundStatementBuilder();

builder.setString(0, "Nguyen A");
builder.unset(1);           // Skip updating phone
builder.setString(2, "tenant-a");
builder.setString(3, "cust-01");

session.execute(builder.build());
~~~

Compare this with:

~~~java
builder.setToNull(1);  // May delete phone value (tombstone)
~~~

To handle data accurately, UPDATEs need a clear policy: does an omitted field in JSON PATCH mean "keep unchanged", and does explicit null mean "delete" or "reject"? DTO mapping must distinguish **field omitted** from **explicitly null** when the API supports partial updates.

### 9.2. UNSET Is Not Valid Everywhere

Do not treat <code>unset</code> as a way to omit a partition key/primary key or WHERE conditions. Markers serving required keys must have valid values. UNSET also has constraints depending on server/statement version and certain expressions/operators; test against real Cassandra when using it.

### 9.3. Do Not Assume the Builder Initializes Every Marker to NULL

A fresh builder has its own initial state for unset variables; in Driver 4.x, unassigned values typically behave as UNSET, yet you should not rely on that without testing. For INSERTs requiring all keys and domain fields, **explicitly bind every required marker** to avoid silent omissions.

### 9.4. Nulls When Reading a Row

~~~java
Row row = session.execute(readStatement).one();

if (row != null) {
    Long totalCents = row.isNull("total_cents")
            ? null
            : row.getLong("total_cents");

    Instant time = row.isNull("occurred_at")
            ? null
            : row.getInstant("occurred_at");
}
~~~

Primitive getters like <code>getLong()</code> cannot represent null as a primitive <code>long</code>. Check <code>isNull()</code> before reading if a column can be absent, rather than turning null into 0 and corrupting reports.

**Summary:** <code>NULL</code> is a value/deletion marker per Cassandra semantics; <code>UNSET</code> omits supplying a value for a field in supported operations; and partition-key validation is mandatory and independent.

## 10. Reading Row Results and Mapping to Domain Models

Driver 4.x provides <code>Row</code> with typed getters. The repository layer should map to DTOs/domain objects rather than leaking <code>Row</code> into the business layer without strong justification.

An immutable DTO:

~~~java
import java.time.Instant;
import java.util.UUID;

public record ActivityView(
        Instant occurredAt,
        UUID eventId,
        String eventType,
        String orderId,
        Long totalCents) {}
~~~

Conversion function:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.UUID;

static ActivityView toView(Row row) {
    Instant occurredAt = row.getInstant("occurred_at");
    UUID eventId = row.getUuid("event_id");
    String eventType = row.getString("event_type");
    String orderId = row.getString("order_id");

    Long totalCents = row.isNull("total_cents")
            ? null
            : row.getLong("total_cents");

    return new ActivityView(
            occurredAt, eventId, eventType, orderId, totalCents);
}
~~~

If <code>occurred_at</code> or <code>event_id</code> are required keys, they must not be null in a valid row. If schema mismatch or codec corruption occurs, the repository should report a classified error instead of silently returning incomplete data.

### 10.1. Column Names and Aliases

If CQL uses:

~~~sql
SELECT event_type AS type, occurred_at AS at
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?;
~~~

then named getters must match **the column name in the result metadata**. Do not copy a mapper calling <code>getString("event_type")</code> for a query that only projects alias <code>type</code>. If multiple DTOs require different projections, write separate mappers or consistent aliases instead of relying on implicit column positions.

### 10.2. Nullable Primitives and the Meaning of Zero

For instance, <code>total_cents bigint</code> might be an actual 0 or null because the event lacked an amount. An unconditional <code>null → 0L</code> coercion alters accounting semantics. Choose <code>Long</code>, <code>OptionalLong</code>, or a DTO with explicit states. For <code>boolean</code>, do not merge "missing data" with false if business rules distinguish them.

### 10.3. Do Not Map Every Field to String

<code>timestamp</code> needs <code>Instant</code>, <code>uuid</code> needs <code>UUID</code>, <code>bigint</code> needs <code>Long</code>, and <code>decimal</code> needs <code>BigDecimal</code>. Converting everything to strings weakens comparisons, serialization, and domain validation. A JSON API can serialize the DTO to strings at the edge; repositories should preserve strong types in logic.

## 11. Collections, UDTs, Tuples, and Custom Codecs

Not every CQL column is scalar. Cassandra supports lists, sets, maps, tuples, and user-defined types (UDTs). The driver uses a codec registry to encode/decode between CQL and Java types.

### 11.1. List, Set, and Map

Illustrative secondary schema:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.customer_preferences (
    tenant_id text,
    customer_id text,
    tags set<text>,
    favorite_skus list<text>,
    notification_flags map<text, boolean>,
    PRIMARY KEY ((tenant_id), customer_id)
);
~~~

Named binding example:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

PreparedStatement ps = session.prepare(
    "INSERT INTO activity_app.customer_preferences "
  + "(tenant_id, customer_id, tags, favorite_skus, "
  + "notification_flags) "
  + "VALUES (:tenant, :customer, :tags, :skus, :flags)");

BoundStatement bound = ps.boundStatementBuilder()
        .setString("tenant", "tenant-a")
        .setString("customer", "cust-01")
        .setSet("tags", Set.of("java", "nosql"), String.class)
        .setList("skus", List.of("P-101", "P-102"), String.class)
        .setMap("flags",
                Map.of("email", true, "push", false),
                String.class, Boolean.class)
        .build();

session.execute(bound);
~~~

Getters:

~~~java
Set<String> tags = row.getSet("tags", String.class);
List<String> skus = row.getList(
        "favorite_skus", String.class);
Map<String, Boolean> flags = row.getMap(
        "notification_flags", String.class, Boolean.class);
~~~

When a set/list/map can be null, check <code>row.isNull()</code> or handle nullable collections per domain rules. Do not assume null collection == empty collection. Unbounded growing collections can trigger write amplification/tombstones and row/partition overhead; if you need to paginate events, usually use clustering rows instead of one massive list.

### 11.2. UDT

CQL schema:

~~~sql
CREATE TYPE IF NOT EXISTS activity_app.contact_address (
    city text,
    country_code text
);

CREATE TABLE IF NOT EXISTS activity_app.customer_contacts (
    tenant_id text,
    customer_id text,
    address frozen<contact_address>,
    PRIMARY KEY ((tenant_id), customer_id)
);
~~~

One way to work with UDTs:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.data.UdtValue;
import com.datastax.oss.driver.api.core.type.UserDefinedType;

UserDefinedType addressType = (UserDefinedType) session
        .getMetadata()
        .getKeyspace(CqlIdentifier.fromCql("activity_app"))
        .orElseThrow()
        .getUserDefinedType(
            CqlIdentifier.fromCql("contact_address"))
        .orElseThrow();

UdtValue address = addressType.newValue()
        .setString("city", "Ha Noi")
        .setString("country_code", "VN");

// With a PreparedStatement containing an address marker:
// BoundStatement b = prepared.boundStatementBuilder()
//     .setUdtValue("address", address).build();
~~~

Consider namespaces, schema agreement, frozen/non-frozen restrictions, and driver version. A UDT does not automatically become a Java POJO without configuring a mapper/codec. When using <code>UdtValue</code> directly, ensure schema and field names match metadata.

### 11.3. Tuple

CQL <code>tuple&lt;text,int&gt;</code> maps positionally to tuple elements in the driver. Unlike UDTs, tuples typically lack field names; swapping two elements of the same type can break logic silently. If the domain needs semantically named fields and readable migrations, consider a UDT.

### 11.4. Custom Codecs Are Schema Decisions

Suppose Java has <code>Money</code>, <code>CustomerId</code>, <code>EventType</code>, or <code>YearMonth</code>. You can:

- Convert explicitly in the repository to CQL <code>bigint/text/int</code>.
- Register a custom driver <code>TypeCodec</code> when the benefit justifies it.
- Use DataStax Object Mapper/Spring Data Cassandra mapping if the project already adopts it.

Custom codecs must preserve symmetric encoding/decoding, version compatibility, and avoid conflicts with other codecs. Do not assume adding a codec creates an index, validates uniqueness, or changes server partition-key semantics.

### 11.5. Decimal and Scale

<code>BigDecimal</code> carries scale and precision. For currencies with fixed scale, define a rounding policy before binding; for instance, <code>BigDecimal("1.00")</code> can carry different scale metadata than <code>BigDecimal("1")</code> in some processing contexts even though their numeric value is equal. When only the minor unit of money is needed, `bigint` cents is often simpler and cleaner for comparisons/ranges.

## 12. Routing Key: Partition-Key Binding and Performance

When a query provides complete partition-key values and the driver knows table metadata, it can compute the routing key/token. **Token-aware routing** helps choose a coordinator aligned with suitable replicas when topology/load-balancing permits, often reducing extra network hops.

Statement example:

~~~sql
SELECT occurred_at, event_id, event_type
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
LIMIT ?;
~~~

Binding:

~~~java
BoundStatement recentBound = recentPrepared
        .boundStatementBuilder()
        .setString(0, "tenant-a")
        .setString(1, "cust-01")
        .setInt(2, 202611)
        .setInt(3, 30)
        .build();
~~~

Here all partition key components are present and metadata matches, so the driver can compute the routing key. If a partition key value is missing/UNSET or the statement lacks key restrictions, token routing cannot be inferred that way.

### 12.1. Partition-Local Queries vs. Filtering by Regular Columns

A query like:

~~~sql
SELECT event_type
FROM activity_app.activities_by_customer_month
WHERE event_type = ?;
~~~

lacks the partition key even though the marker is validly bound. It still does not match the table's query pattern. Cassandra may reject it or require a separate index/filtering strategy; prepared statements do not fix the data model.

### 12.2. Bind Markers Are Values; Key Columns Are Design

Prepared statements prevent injection and aid routing, yet only when CQL provides the proper WHERE clause. If a query needs "latest PAYMENT_OK events across the whole tenant", consider creating an <code>activities_by_type_day</code> table with a tenant/type/day partition key and preparing a separate statement. Do not rely on one generic table with <code>ALLOW FILTERING</code> by default.

### 12.3. Large Partitions Cannot Be Rescued by Preparing

If a single partition has millions of rows, a `SELECT` with the full partition key can still incur high latency/tombstone scans if read unboundedly. Combine:

- Meaningful CQL <code>LIMIT</code>.
- Ranges on clustering columns when appropriate.
- Selecting only needed columns.
- Time bucketing and/or deterministic sharding.
- Bounded fan-out and paging.
- Measuring p95/p99 alongside partition sizes and replica load.

## 13. Managing PreparedStatements: Caching, Lifecycle, and Re-Preparing

A service may have dozens of fixed query shapes and millions of executions. A sound strategy is to **prepare during repository initialization** and hold references for reuse.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class ActivityQueryStatements {
    private final PreparedStatement insertActivity;
    private final PreparedStatement listRecent;
    private final PreparedStatement updatePayload;

    public ActivityQueryStatements(CqlSession session) {
        insertActivity = session.prepare(
            "INSERT INTO activity_app.activities_by_customer_month "
          + "(tenant_id, customer_id, bucket_yyyymm, occurred_at, "
          + "event_id, event_type, order_id, payload_json, total_cents) "
          + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");

        listRecent = session.prepare(
            "SELECT occurred_at, event_id, event_type, "
          + "order_id, total_cents "
          + "FROM activity_app.activities_by_customer_month "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND bucket_yyyymm = ? LIMIT ?");

        updatePayload = session.prepare(
            "UPDATE activity_app.activities_by_customer_month "
          + "SET payload_json = ? "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND bucket_yyyymm = ? AND occurred_at = ? "
          + "AND event_id = ?");
    }

    public PreparedStatement insertActivity() {
        return insertActivity;
    }
    public PreparedStatement listRecent() {
        return listRecent;
    }
    public PreparedStatement updatePayload() {
        return updatePayload;
    }
}
~~~

You do not need a separate wrapper class if the system only has one statement, yet a statement holder with clear ownership reduces CQL copy-paste and simplifies tracking schema migrations.

### 13.1. Driver Cache Does Not Replace Application Ownership

Driver 4.x caches prepared metadata to avoid duplicate work when an equivalent statement was already prepared, along with handling statements not yet prepared on a new/restarted node. Even so, calling <code>session.prepare(...)</code> on every request still:

- Adds Java work and metadata/cache-path dependency.
- Makes query lifecycle and prepare error handling awkward.
- Can inflate memory/cardinality if each request generates different CQL text.
- Obscures the true count of query shapes in the service.

Therefore, prepare **per stable query shape**, not per request. Do not build an unbounded global cache for dynamically generated CQL shaped by user fields.

### 13.2. Re-Preparing After Restarts or New Nodes

Prepared metadata on a Cassandra node does not necessarily survive restarts forever. The driver can automatically re-prepare when a node returns <code>UNPREPARED</code> or via appropriate prepared-metadata synchronization. This is **driver and topology** behavior, meaning the application does not need to manually resend PREPARE before every execute.

However, if a table/column schema changed or the keyspace was dropped, re-preparing cannot fix an invalid query. Schema/auth/codec errors must be surfaced clearly, never retried indefinitely.

### 13.3. Same CQL Text Under Different Keyspaces

Example query without the <code>activity_app.</code> prefix:

~~~sql
SELECT event_type FROM activities_by_customer_month
WHERE tenant_id = ? AND customer_id = ? AND bucket_yyyymm = ?
LIMIT ?;
~~~

If the session/default keyspace changes, this text could target a different table. Production should pick a consistent strategy: **fully qualified** CQL when ownership must be explicit, or a fixed session keyspace with clear config tests. Do not take a prepared reference created for keyspace A and expect it to switch automatically to keyspace B when tenants change.

### 13.4. Is a Prepare Failure a Startup Error or a Request Error?

If a repository prepares statements during initialization, a missing table, unauthorized user, missing node, or bad CQL can fail Spring startup. For mandatory dependencies, failing startup can be right; for apps allowed to degrade, you need a dedicated lifecycle/readiness policy rather than swallowing the exception and serving traffic with a broken repository.

Do not run DDL on every pod as an automated "table missing" fix: schema migrations must be governed by an owner and deployment pipeline.

## 14. Schema Migrations and Prepared Statement Lifecycles

A prepared statement is tied to its query shape, CQL column types, and table metadata. When schema changes, inspect each category:

| Change | Risk | Mitigation |
|---|---|---|
| Add regular column unused by query | Usually low impact on old query; still verify | Integration tests and schema agreement |
| Rename/drop a SELECTed column | Prepare/execute may fail | Expand/contract rollout |
| Change type of a bound field | Codec mismatch and legacy data issues | New table/migration with proper semantics |
| Change partition key | Not a minor ALTER | New table/backfill, shift traffic |
| Change keyspace/default keyspace | Statement may target wrong table | Fully qualified CQL or fixed session keyspace |
| Change result projection/aliases | Row mapper breaks | Version mappers and test schema |
| Node restart | Server forgets prepared ID | Let driver re-prepare via supported mechanisms |

### 14.1. Expand–Migrate–Contract Process

1. Add compatible new schema without breaking old queries.
2. Prepare/read back new schema metadata and query shapes in staging.
3. Deploy code able to read/write under the new contract.
4. Backfill data with checkpoints, bounded concurrency, and stable IDs.
5. Shift traffic via canary while watching codecs/`UNPREPARED`/timeouts.
6. Only retire old columns/tables once no reader depends on the old schema.
7. Maintain a rollback path grounded in still-valid data and rebuildable read models.

Do not assume driver re-preparing automatically migrates data between two partition schemas. Re-preparing is a **server-side statement concern**, whereas partition-key migration changes **how data is stored and routed**.

### 14.2. Prepared Statements and Schema Agreement

When one node sees the new schema while another has not yet converged, queries can encounter schema agreement/metadata transitions. After running DDL, wait for and verify cluster schema agreement before starting dependent workloads, according to your Cassandra tooling and version.

### 14.3. Risk of Unbounded Growth in Prepared Statements

If an application builds CQL with varying literals, table names, or marker counts, driver/server caches can accumulate prepared statement metadata. A search API allowing 100 filter combinations needs an access-pattern design or an allowlisted set of query templates, not hundreds of thousands of dynamically generated prepared shapes.

## 15. Thread Safety and Statement Immutability

Distinguish four levels:

| Resource | Shareable Across Requests? | Rule |
|---|---|---|
| <code>CqlSession</code> | Yes | Singleton; closed at application shutdown |
| <code>PreparedStatement</code> | Yes | Reference reused across requests |
| <code>BoundStatement</code> | Immutable completed object can be shared if truly needed, but normally created per request | Must not carry values from another request |
| <code>BoundStatementBuilder</code> | **Never share a mutable builder** | Create locally in method/thread and build |

An anti-pattern:

~~~java
final class UnsafeActivityRepo {
    private final BoundStatementBuilder sharedBuilder;

    UnsafeActivityRepo(PreparedStatement prepared) {
        this.sharedBuilder = prepared.boundStatementBuilder();
    }

    // If multiple threads call this concurrently, data can interleave:
    BoundStatement make(String tenant, String customer) {
        return sharedBuilder
                .setString(0, tenant)
                .setString(1, customer)
                .build();
    }
}
~~~

Correct approach:

~~~java
final class SafeActivityRepo {
    private final PreparedStatement prepared;

    SafeActivityRepo(PreparedStatement prepared) {
        this.prepared = prepared;
    }

    BoundStatement make(String tenant, String customer, int month) {
        return prepared.boundStatementBuilder()
                .setString(0, tenant)
                .setString(1, customer)
                .setInt(2, month)
                .setInt(3, 30)
                .build();
    }
}
~~~

In this example, the prepared statement for SELECT has four bind markers. If methods use different CQL shapes, never wrongly reuse one prepared statement for a different query.

### 15.1. BoundStatement and Immutable Options

Driver 4.x statement objects provide setters that return a new statement for standard operations. When changing consistency/timeout/page size, capture **the return value**, rather than assuming a setter on `BoundStatement` mutates the current object in place. The builder, by contrast, is designed for mutation followed by `build()`.

Example:

~~~java
BoundStatement base = prepared.bind(
        "tenant-a", "cust-01", 202611, 30);

BoundStatement withConsistency =
        base.setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM);

// Execute the object carrying the attached option.
session.execute(withConsistency);
~~~

Do not execute <code>base</code> thinking the prior <code>base.setConsistencyLevel(...)</code> call modified <code>base</code> itself if you ignored the return value.

### 15.2. Singleton Repository and Per-Request State

Keep per-request state in local variables: `tenantId`, `customerId`, statement builder, deadline, correlation ID. Never store <code>currentTenantId</code> or a shared builder in a singleton repository bean. Mapping/validation helpers should also be pure functions or free of shared mutable state.

## 16. Execution Options: Consistency, Timeout, Page Size, and Idempotence

A prepared statement describes **static CQL**; each `BoundStatement` can adjust execution policy per use case.

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.time.Duration;

BoundStatement read = recentPrepared
        .boundStatementBuilder()
        .setString(0, tenantId)
        .setString(1, customerId)
        .setInt(2, yearMonth)
        .setInt(3, 30)
        .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
        .setPageSize(30)
        .setTimeout(Duration.ofSeconds(2))
        .setIdempotent(true)
        .build();
~~~

These options are **illustrative samples**, not recommended thresholds for every application. Verify execution profiles, server topology, node counts/RF, and actual latency budgets.

### 16.1. Consistency Level: RF Differs from CL

With RF=3 in a local DC, <code>LOCAL_QUORUM</code> typically requires two replicas in that DC per quorum rules, whereas <code>LOCAL_ONE</code> requires only one eligible local replica. CL specifies acknowledgment conditions, not an automatic guarantee of fsync to disk on every replica.

If the source of truth is in MongoDB and Cassandra is a rebuildable projection, a lighter CL may fit when the product tolerates staleness. If Cassandra holds authoritative data, safety/availability policies differ. Do not hardcode `LOCAL_QUORUM` into every query simply from a textbook example.

### 16.2. Page Size Is Not LIMIT

<code>LIMIT 30</code> caps total rows returned for that specific query. <code>setPageSize(30)</code> controls the network fetch page size from the server. If `LIMIT=100` and `pageSize=25`, traversing all results incurs multiple round trips.

In an HTTP API, avoid materializing millions of rows via <code>ResultSet.all()</code> just because page size is small. The driver fetches page by page, yet if the app collects everything into a List, memory still grows with total data.

### 16.3. Timeout Is an End-to-End Budget

Driver command timeouts must sit inside the overall request deadline/transaction workflow, paired with retry bounds. A timeout in Java **does not prove** Cassandra failed to execute the INSERT/UPDATE. Retrying a non-idempotent write risks applying it multiple times.

### 16.4. setIdempotent Is the Decision Flag for Retries/Speculative Execution

The driver can rely on <code>isIdempotent()</code> to decide retry/speculative execution policies. Marking <code>true</code> on <code>counter += 1</code> or a write with non-idempotent side effects can corrupt state on replay.

**Idempotence** must be determined by the semantics of **the entire command and workflow**, not because "INSERT is a write CQL" or "the driver probably won't retry".

## 17. Async Execution and Completion Handling

CQL Driver 4.x supports async execution:

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

CompletionStage<AsyncResultSet> future =
        session.executeAsync(read);
~~~

Async avoids blocking the calling thread while waiting on the network, yet does not make Cassandra faster. Sending 100,000 concurrent requests to the same hot partition still creates a hotspot even though Java code uses futures.

### 17.1. Mapping an Async Page

~~~java
CompletionStage<List<ActivityView>> onePage =
        session.executeAsync(read)
                .thenApply(page -> {
                    List<ActivityView> mapped = new ArrayList<>();
                    for (Row row : page.currentPage()) {
                        mapped.add(toView(row));
                    }
                    return mapped;
                });
~~~

This example handles only **the first page**. For complete results, use <code>AsyncResultSet.hasMorePages()</code>/<code>fetchNextPage()</code> and compose futures properly. Do not accidentally report "all read" while more pages remain.

### 17.2. Do Not Block the Driver Event Loop

Mapping callbacks should be lightweight; never perform CPU-heavy parsing or blocking HTTP calls on the driver I/O/event-loop thread. Offload heavy work to an appropriate bounded executor. When using Spring WebFlux, avoid turning async Cassandra futures into blocking <code>join()</code>/<code>get()</code> directly on the event loop.

### 17.3. Deadlines, Cancellation, and Partial Failures

When a Java request is cancelled, cancelling the future does not necessarily undo a command Cassandra has already processed. For writes, **unknown outcomes** still require reconciliation. For multi-partition fan-outs, handle partial results per contract; do not return a seemingly complete list when one bucket fails without signaling incompleteness.

## 18. Pagination and Paging State with Prepared Statements

Cassandra paging state allows resuming query reads under the corresponding driver/server mechanism. A pattern:

~~~java
BoundStatement query = recentPrepared
        .boundStatementBuilder()
        .setString(0, tenantId)
        .setString(1, customerId)
        .setInt(2, bucket)
        .setInt(3, 100)
        .setPageSize(20)
        .build();

AsyncResultSet page = session.executeAsync(query)
        .toCompletableFuture()
        .join();

// page.currentPage() is the current page;
// if page.hasMorePages(), use fetchNextPage().
~~~

Calling <code>join()</code> only illustrates collecting results in a test/CLI flow; **never** block a reactive application's event loop.

### 18.1. Paging State Is Tied to the Same Query Shape and Bind Values

Do not take paging state from tenant A's query and apply it to tenant B's query or a different prepared statement. Tie the token to the statement, bind values, page size/consistency policy, and protect token integrity when exposed to HTTP clients.

A paging token is not a filename or session ID; do not assume it stays valid forever across schema/topology changes. APIs handling <code>PagingState</code> and serialization differ slightly across driver versions, so wrap and test against your exact version.

### 18.2. Paging Does Not Provide an Immutable Snapshot

If new rows are inserted or old rows deleted between fetches, pages may shift according to the consistency/timestamp model. Do not claim cursors guarantee reading an exact historical snapshot. When high consistency is required, use watermarks, read-model versions, or reconciliation.

### 18.3. Multi-Bucket Queries Do Not Automatically Share One Paging State

If the partition key includes month, an API reading across three months performs **three logical partition reads**. A single query's driver paging state does not automatically form a continuation token for a multi-query fan-out/merge schedule. The application must track the active bucket, per-stream cursors/positions, sort tiebreakers, and bucket read limits.

## 19. Idempotency, Retries, and Unknown Write Outcomes

A CQL command can be applied by the server while its response fails to reach Java due to timeout/network failure. That produces an **unknown outcome**; the client must not assume the write failed.

### 19.1. A Dangerous Timeline

~~~text
T0: Consumer receives OrderCreated event-101
T1: Java sends INSERT to Cassandra
T2: Cassandra writes the row
T3: Connection drops before ACK reaches Java
T4: Java receives timeout
T5: Consumer retries the command
~~~

If both attempts use **the same primary key** and payload, a regular write can reach the intended final state subject to timestamp/TTL conditions and upsert rules. However, if the retry generates a new <code>event_id = UUID.randomUUID()</code> or computes the bucket from current processing time, it can create **two distinct rows**.

### 19.2. Operation Classification

| Operation | Can It Be Idempotent? | Notes |
|---|---|---|
| SELECT by partition key | Usually yes | Consistency level may cause results to vary over time |
| INSERT with stable primary key, same values, no TTL | Potentially idempotent in final state | Concurrent writers/timestamps and side effects must be evaluated |
| UPDATE SET same value | Potentially idempotent under suitable conditions | Write timestamps/tombstones and event ordering can matter |
| UPDATE with TTL | Needs review | Retries may refresh expiration time |
| Counter <code>counter = counter + 1</code> | Not idempotent | Retries can increment twice |
| List append/prepend | Potentially non-idempotent | Can append duplicate elements |
| LWT <code>IF NOT EXISTS</code> | Guarded yet outcome needs classification | Timeout does not guarantee applied=false |
| Write Cassandra then emit external event | Not automatically atomic | Needs outbox/idempotency and reconciliation |

Even when a command is idempotent at the Cassandra row level, a workflow like "write Cassandra then update Redis or publish Kafka event" can still be non-idempotent if external side effects lack deduplication.

### 19.3. Keep Event ID, Bucket, and All Keys Stable

~~~java
record ActivityEvent(
        String tenantId,
        String customerId,
        Instant occurredAt,
        UUID eventId,
        String eventType,
        String orderId,
        String payloadJson,
        Long totalCents) {}

static int toMonthBucket(Instant occurredAt) {
    var month = java.time.YearMonth.from(
            occurredAt.atZone(java.time.ZoneOffset.UTC));
    return month.getYear() * 100 + month.getMonthValue();
}
~~~

Across retries, <code>eventId</code>, <code>occurredAt</code>, <code>customerId</code>, and tenant must come from the **verified original event**, never regenerated from consumer execution time. If a replayed message arrives late in the following month, it must still write into the event's original month partition.

### 19.4. Do Not Enable Retries/Speculative Execution Blindly

Driver retry policies and speculative execution can resend/multiply commands under configured conditions. Marking <code>setIdempotent(true)</code> on every write to "improve reliability" is wrong when commands are non-idempotent. Instead:

1. Determine command semantics.
2. Use stable keys/operation IDs when needed.
3. Classify retryable error classes.
4. Enforce deadlines and bounded attempts with backoff/jitter.
5. Reconcile after timeouts when outcomes are unknown.
6. Emit metrics for retries, duplicate/late events, and reconciliation outcomes.

### 19.5. Concurrency and Last-Write-Wins

Normal Cassandra writes use timestamp-based reconciliation per engine semantics rather than per-field compare-and-set. Two writers targeting the same primary key with different content resolve via write timestamps, not simply "whichever HTTP response reached Java last wins". When business rules demand transitioning `PENDING` to `APPROVED` exactly once, consider **LWT `IF`** on the appropriate row/partition or place the invariant in the transactional source of truth.

## 20. Binding for LWT, Batches, and Counters Requires Understanding Their Semantics

### 20.1. LWT IF NOT EXISTS

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.events_by_id (
    event_id uuid PRIMARY KEY,
    tenant_id text,
    event_type text
);
~~~

Prepared conditional INSERT:

~~~java
PreparedStatement createOnce = session.prepare(
    "INSERT INTO activity_app.events_by_id "
  + "(event_id, tenant_id, event_type) "
  + "VALUES (?, ?, ?) IF NOT EXISTS");

BoundStatement attempted = createOnce.bind(
        eventId, tenantId, eventType);

boolean applied =
        session.execute(attempted).wasApplied();
~~~

<code>wasApplied()</code> distinguishes whether the condition was applied per server result; <code>false</code> is not a network error. On timeout, the application cannot know the outcome from the exception alone; it must read/reconcile by key and payload.

LWT incurs higher coordination cost than normal writes and is used when CAS/conditional uniqueness is genuinely needed. Uniqueness by event ID in <code>events_by_id</code> **does not automatically protect** other read-model tables from duplicates or mismatches.

### 20.2. Counter

Illustrative dedicated counter schema:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.event_counts (
    tenant_id text,
    day_bucket int,
    event_type text,
    total counter,
    PRIMARY KEY ((tenant_id, day_bucket), event_type)
);
~~~

Statement:

~~~java
PreparedStatement increment = session.prepare(
    "UPDATE activity_app.event_counts "
  + "SET total = total + ? "
  + "WHERE tenant_id = ? AND day_bucket = ? "
  + "AND event_type = ?");

BoundStatement updateCount = increment.bind(
        1L, tenantId, 20261129, "ORDER_CREATED")
    .setIdempotent(false);

session.execute(updateCount);
~~~

Counter updates have specialized semantics and are **not idempotent**. Do not trust Cassandra counters paired with event consumer retries to always produce exact counts. When exact event counts matching source truth are needed, consider event IDs, deduplication, reconciliation, or aggregating from traceable data.

### 20.3. BatchStatement and Prepared Bindings

When a CQL batch is needed, Java Driver provides <code>BatchStatement</code> and bound statements. However, batches:

- Do not turn multi-partition writes into SQL transactions with full isolation.
- Multi-partition logged batches carry coordination overhead and should not be used as a default bulk-insert optimization.
- Do not preserve transactional contracts across MongoDB, Redis, or Neo4j.
- Require considering retry/idempotency of each statement inside the batch.

For many independent writes, prepared statements + bounded async concurrency is usually a more measurable path than one giant batch.

### 20.4. Cassandra TTL and Prepared Values

When INSERT/UPDATE includes TTL, retries can affect **expiration times** depending on syntax, timestamps, and how the server applies TTL. If lifetime must be anchored to a fixed event time, design retention explicitly rather than writing "TTL 7 days" without accounting for events replayed 6 days later. Do not mark all TTL statements as idempotent.

## 21. Sample Repository: One CqlSession, Multiple PreparedStatements

The following illustrates a Java repository using a **Spring-managed CqlSession**, two stable prepared statements, and a separate bound statement per operation. The <code>ActivityEvent</code>/<code>ActivityView</code> types from earlier sections should be placed in appropriate Java files in a real implementation.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.time.ZoneOffset;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Repository
public final class CassandraActivityRepository {
    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement recent;

    public CassandraActivityRepository(CqlSession session) {
        this.session = session;

        this.insert = session.prepare(
            "INSERT INTO activity_app.activities_by_customer_month "
          + "(tenant_id, customer_id, bucket_yyyymm, "
          + "occurred_at, event_id, event_type, order_id, "
          + "payload_json, total_cents) "
          + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");

        this.recent = session.prepare(
            "SELECT occurred_at, event_id, event_type, "
          + "order_id, total_cents "
          + "FROM activity_app.activities_by_customer_month "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND bucket_yyyymm = ? LIMIT ?");
    }

    public void append(ActivityEvent event) {
        validateEvent(event);

        int bucket = monthBucket(event.occurredAt());

        BoundStatement command = insert
                .boundStatementBuilder()
                .setString(0, event.tenantId())
                .setString(1, event.customerId())
                .setInt(2, bucket)
                .setInstant(3, event.occurredAt())
                .setUuid(4, event.eventId())
                .setString(5, event.eventType())
                .setString(6, event.orderId())
                .setString(7, event.payloadJson())
                .setLong(8, event.totalCents())
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .build();

        session.execute(command);
    }

    public List<ActivityView> latest(
            String tenantId,
            String customerId,
            int yearMonth,
            int limit) {

        validateKey(tenantId, "tenantId");
        validateKey(customerId, "customerId");

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                    "limit must be 1..100");
        }

        BoundStatement query = recent
                .boundStatementBuilder()
                .setString(0, tenantId)
                .setString(1, customerId)
                .setInt(2, yearMonth)
                .setInt(3, limit)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setPageSize(limit)
                .setIdempotent(true)
                .build();

        ResultSet result = session.execute(query);

        List<ActivityView> items = new ArrayList<>();
        for (Row row : result) {
            Long amount = row.isNull("total_cents")
                    ? null
                    : row.getLong("total_cents");

            items.add(new ActivityView(
                    row.getInstant("occurred_at"),
                    row.getUuid("event_id"),
                    row.getString("event_type"),
                    row.getString("order_id"),
                    amount));

            if (items.size() >= limit) {
                break;
            }
        }
        return items;
    }

    private static int monthBucket(Instant occurredAt) {
        YearMonth month = YearMonth.from(
                occurredAt.atZone(ZoneOffset.UTC));

        return month.getYear() * 100
                + month.getMonthValue();
    }

    private static void validateEvent(ActivityEvent e) {
        if (e == null) {
            throw new IllegalArgumentException("event is null");
        }
        validateKey(e.tenantId(), "tenantId");
        validateKey(e.customerId(), "customerId");
        if (e.occurredAt() == null || e.eventId() == null
                || e.eventType() == null
                || e.totalCents() == null) {
            throw new IllegalArgumentException(
                    "missing required event field");
        }
    }

    private static void validateKey(String value, String name) {
        if (value == null || value.isBlank()
                || value.length() > 120) {
            throw new IllegalArgumentException(
                    "invalid " + name);
        }
    }
}
~~~

This snippet is a learning sample; production environments require:

- Choosing CL suitable for RF/DC and data role instead of hardcoding from an example.
- Validating that <code>yearMonth</code> is a valid month within allowed query bounds.
- Setting timeouts/deadlines on the driver or execution profile.
- Bounding JSON payloads, encrypting/masking sensitive fields, and validating schemas.
- Distinguishing server unavailable, timeout, write conflict, and codec mismatch errors.
- Logging/emitting metrics by operation name rather than printing entire events.
- Placing statement preparation in controlled bootstrap instead of running DDL in constructors.
- If <code>total_cents</code> is optional, using <code>setToNull</code>/<code>unset</code> per contract rather than passing null to <code>setLong</code>.
- Never calling <code>session.close()</code> inside the repository; Spring owns the session.

### 21.1. Why Doesn't `append` Generate a New UUID?

The event ID must be stably generated **before** writing to Cassandra, ideally at the event source. If the repository calls <code>UUID.randomUUID()</code> on every retry, the same logical event gets two primary keys and ceases to be idempotent.

### 21.2. Why Doesn't `latest` Read the Entire History?

It reads a single partition <code>(tenant, customer, bucket)</code>, using a limit and explicit projection. If the API needs to read across months, a higher service layer must define bucket selection rules, bounded fan-out, and merging/cursors instead of issuing a query missing the partition key.

### 21.3. Special Characters in JSON Payloads

With prepared statements, JSON is a **text value**, not part of CQL syntax. There is no need to manually escape quotes for CQL syntax in the business layer. Of course, JSON content must be serialized from objects with a safe library and validated for payload size rather than concatenated arbitrarily.

## 22. Integration Testing Against Real Cassandra

Mocking <code>CqlSession</code> only verifies that Java code calls <code>prepare</code>, <code>bind</code>, and <code>execute</code> as expected. It does not prove:

- CQL matches the schema and column types.
- Named bind markers are recognized properly.
- <code>Instant</code> round-trips at the expected precision.
- Null/UNSET behaves as intended.
- Queries provide full partition keys and are accepted by Cassandra.
- Prepared re-prepare/schema migrations are handled appropriately.
- LWTs, counters, paging, and consistency exhibit proper semantics.

Use a real Cassandra test instance, such as **Testcontainers** or an isolated test cluster. Single-node tests prove basic mapping/statement semantics, **not** RF3/`LOCAL_QUORUM`/multi-node failover.

### 22.1. JUnit 5 + Cassandra Testcontainers Template

Example testing an isolated single-node schema and basic `PreparedStatement`:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.net.InetSocketAddress;
import java.time.Instant;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class PreparedBindingIntegrationTest {

    @Container
    static final CassandraContainer<?> CASSANDRA =
            new CassandraContainer<>(
                DockerImageName.parse("cassandra:4.1"));

    static CqlSession session;

    @BeforeAll
    static void setUp() {
        session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress(
                        CASSANDRA.getHost(),
                        CASSANDRA.getMappedPort(9042)))
                .withLocalDatacenter("datacenter1")
                .build();

        session.execute(
            "CREATE KEYSPACE IF NOT EXISTS test_activity "
          + "WITH replication = {'class': 'SimpleStrategy', "
          + "'replication_factor': 1}");

        session.execute(
            "CREATE TABLE IF NOT EXISTS "
          + "test_activity.events_by_id ("
          + "event_id uuid PRIMARY KEY, "
          + "occurred_at timestamp, "
          + "event_type text, "
          + "total_cents bigint)");
    }

    @AfterAll
    static void tearDown() {
        if (session != null) {
            session.close();
        }
    }

    @Test
    void bindsUuidInstantAndLong() {
        PreparedStatement insert = session.prepare(
            "INSERT INTO test_activity.events_by_id "
          + "(event_id, occurred_at, event_type, total_cents) "
          + "VALUES (?, ?, ?, ?)");

        PreparedStatement select = session.prepare(
            "SELECT event_id, occurred_at, event_type, total_cents "
          + "FROM test_activity.events_by_id "
          + "WHERE event_id = ?");

        UUID id = UUID.randomUUID();
        Instant occurredAt =
                Instant.parse("2026-11-29T08:30:00.123Z");

        session.execute(insert.bind(
                id, occurredAt, "ORDER_CREATED", 259000L));

        Row row = session.execute(
                select.bind(id)).one();

        assertNotNull(row);
        assertEquals(id, row.getUuid("event_id"));
        assertEquals(occurredAt, row.getInstant("occurred_at"));
        assertEquals("ORDER_CREATED",
                row.getString("event_type"));
        assertEquals(259000L, row.getLong("total_cents"));
    }
}
~~~

Image tag and dependencies are **examples** and should be pinned per CI policy and compatibility. Some container/image versions use a different datacenter name; tests should detect/verify the actual DC and configure the driver accordingly. A `SimpleStrategy, RF1` keyspace is strictly for **single-node** demos, not production. Testcontainers requires a Docker runtime.

### 22.2. Testing That Named Bindings Do Not Swap Parameters

~~~text
Input:
  tenant=tenant-a
  customer=cust-01
  bucket=202611
  event_id=stable UUID

Assertions required:
  - SELECT with matching tenant/customer/bucket finds the row
  - SELECT with a different tenant finds no row
  - event_type and order_id map to the right columns
  - Row timestamp reads back accurately to millisecond precision
~~~

A test asserting only that "INSERT does not throw" fails to catch swapped <code>tenantId</code> and <code>customerId</code> because both are Strings.

### 22.3. Testing NULL and UNSET

1. Insert a profile with <code>display_name="Old"</code> and <code>phone="123"</code>.
2. Bind an update changing `display_name` while calling <code>unset</code> on `phone`.
3. Assert `phone` remains `123`.
4. Bind another update calling <code>setToNull</code> on `phone`.
5. Assert `phone` becomes null/unset per CQL read semantics.
6. Use an isolated test database and do not arbitrarily lower <code>gc_grace_seconds</code> just to purge tombstones.

### 22.4. Testing Invalid Datatypes and Missing Keys

Write a test attempting to bind a String to a <code>timestamp</code>/<code>uuid</code> column via an incompatible typed setter and verify the error is classified. A query missing a partition-key component must be rejected by Cassandra or proven to require a different strategy; never treat an empty query result as success.

### 22.5. Testing Retries with Stable IDs

Bind the same logical event ID, timestamp, tenant/customer/bucket, and payload twice; assert the resulting row has only one primary key and the desired state. Then deliberately test generating a new UUID on retry to observe the extra row created in the test environment and understand why stable IDs are mandatory.

### 22.6. Testing Unknown Write Outcomes

In a fault-injection environment, drop the network connection after sending the write and before receiving the ACK, then read back by primary key/CL to reconcile. Never run connection-breaking chaos on production Cassandra. Single-node tests do not prove durability/quorum when replicas or DCs fail.

## 23. Common Errors When Preparing and Binding

| Symptom / Exception | Possible Cause | Investigation Path |
|---|---|---|
| CQL syntax error during prepare | Bad syntax, table/column name, keyword | Verify CQL and target keyspace |
| InvalidQueryException missing partition key | WHERE does not match key schema | Redesign query/table |
| Codec not found / conversion error | Java value lacks a codec matching the CQL type | Check schema, type, codec registry |
| IllegalArgumentException on marker name | Bind marker does not exist or misspelled | Inspect prepared variable definitions |
| Invalid number of bound values | Marker count differs from bound value count | Use named builder or review indexes |
| Timeout during prepare | Cassandra unavailable/overloaded | Check contact points, DC, deadline |
| UNPREPARED from node | Node lacks/forgot statement ID | Observe driver re-prepare and reconnects |
| Schema changed after deploy | Metadata/type mismatch | Expand-contract migration, rolling deploy |
| Bound statement reuses wrong values | Shared mutable builder or wrong reference | Create builder inside method |
| Null key / UNSET WHERE key | Invalid primary key | Validate required fields |
| Timeout after INSERT | Unknown outcome | Stable key and readback/reconciliation |
| Counter incremented twice | Non-idempotent retry | Deduplication / redesign counter |
| Batch of queries timing out for one tenant | Hot partition / large partition | Check partition sizing/TTL/tombstones |
| Excessive prepared IDs | Dynamically generated CQL shapes without reuse | Allowlist query templates/caching policy |
| Valid query yet many round trips | Page size/fan-out, many buckets | Bound limits, paging, and batching |
| CL unavailable | RF, down replicas/DC cannot satisfy | Verify topology and CL |

### 23.1. Debugging Questions to Answer

1. Exact CQL text prepared? Does it have a fully qualified keyspace?
2. How many prepared marker definitions exist, with what names/types?
3. What Java type does each bound value actually have?
4. Are any fields NULL/UNSET? Are any part of the primary key?
5. Does the query supply the full partition key for routing?
6. Do contact points and local DC match deployment?
7. What consistency/timeout/idempotence did the request use?
8. Were any retries or speculative executions triggered?
9. If schema was just migrated, have all nodes reached schema agreement?
10. Is the failure a network issue, syntax error, codec issue, or key mismatch?

### 23.2. Tracing Without Exposing Sensitive Data

Track operation names like <code>activity.insert</code>, <code>activity.recent</code>, exception types, latency, retry counts, CL, and host/coordinator where appropriate. **Never** log raw CQL containing literal secrets, full JSON payloads, tokens, passwords, phone numbers, or user IDs in metric labels. Prepared statements avoid embedding values into CQL strings, yet applications must still govern tracing and binding logs.

## 24. Observing Prepared Cache, Latency, and Routing Efficiency

A minimal metrics checklist:

| Layer | Data to Observe |
|---|---|
| Java application | Request p50/p95/p99, error ratio, timeouts, retry rate |
| Driver | In-flight requests, pool connections, coordinator latency, reconnects, prepared/re-prepare events |
| Cassandra server | Read/write latency, pending tasks, dropped messages, CPU/GC/disk |
| Partition | Hot keys, partition size, tombstone scans, buckets accessed |
| CQL | Prepared query shape count, consistency level, paging/fan-out |
| Data correctness | Event replay counts, duplicate key attempts, projection lag/mismatch |
| Schema migration | Schema agreement, failed prepares, old/new model reconciliation |

Prepared metadata helps the driver understand bind variables, yet there is no universal SQL-style <code>EXPLAIN</code> guaranteeing optimal queries as in RDBMSs. Use Cassandra tracing/driver metrics/system tables/nodetool as supported by your version, combined with partition-key restriction analysis and benchmarks on representative data.

### 24.1. What Should Benchmarks Measure?

Experiment with 10,000 customers × 20 events/day plus a hot customer with 300,000 events/day. Compare:

- Prepare once, bind many times **vs.** prepare per request.
- Statement with full partition key **vs.** unkeyed query shape (never run full scans in production).
- Named markers **vs.** positional markers for maintainability; do not assume large performance differences.
- <code>SELECT</code> only needed columns vs. returning large payloads.
- Page size 20/100 and fan-out of 1/12 buckets.
- Production-representative RF/CL and topology when evaluating failover.

Results should capture p95/p99, throughput, server load, connection counts, re-prepare counts, bytes transferred, and data discrepancies. Never rely on a single latency number to claim one binding style is always faster.

### 24.2. Hot Partitions Cannot Be Fixed by Prepared Caching

If an entire tenant/customer lives in a single partition with millions of rows, <code>PreparedStatement</code> only reduces prepare cost; the hotspot remains. Size partitions/time buckets and workload distribution first, before micro-optimizing pools or query overhead.

## 25. Anti-Pattern and Alternative Matrix

| Anti-Pattern | Consequence | Right Approach |
|---|---|---|
| Concatenating user input into CQL | Injection, escaping/type errors | Bind markers |
| Preparing queries containing literal IDs every request | Exploding query shapes, overhead | Static CQL, prepare/reuse |
| Creating `CqlSession` on every HTTP request | Pool/handshake/metadata overhead | Singleton session |
| Closing session after execute | Other requests fail | Spring/lifecycle owner closes on shutdown |
| Sharing mutable `BoundStatementBuilder` | Values mix across requests | Fresh builder per call |
| Swapping tenant and customer bindings | Writes/queries wrong partition, data leak | Named markers/validation/tests |
| Using String for all timestamps/UUIDs | Codec mismatch, broken logic | `Instant`/`UUID` matching schema |
| Using Double for exact currency | Rounding errors | `BigDecimal` or `bigint` cents |
| Using NULL when intending to keep field untouched | Tombstones/data deletion | `UNSET` per contract |
| UNSET or null on partition key | Invalid query/write | Validate all key fields |
| Omitting partition key in SELECT | CQL rejected or full scan | Read model / partition-local query |
| Believing prepare creates indexes automatically | Query stays slow | Design partition/clustering keys |
| Auto-retrying counters | Double increments | Idempotency/deduplication |
| Generating new event UUID on retry | Duplicate logical events | Stable source event ID |
| Computing bucket from consumer processing time | Replay lands in wrong partition | Bucket from event `occurredAt` |
| Treating timeout as unapplied write | Retries duplicate effects | Unknown outcome and reconciliation |
| Treating re-prepare as schema migration | Schema/types stay mismatched | Expand-contract/backfill |
| Materializing entire ResultSet into unbounded List | JVM memory spikes | Limits/paging/streaming |
| Batching millions of writes together | Coordinator/batch overhead | Bounded async concurrency |
| Marking `idempotent(true)` on every write | Unsafe speculative execution/retries | Classify each command |
| Keeping unqualified CQL across environments | Prepares/executes wrong table | Fully qualified or fixed keyspace |
| Mocking only the driver in tests | Unverified codecs and schema | Testcontainers/integration tests |
| Logging JSON/PII inside bind parameter logs | Data exposure | Controlled metadata/operation logs |

## 26. Hands-On Lab: Java ActivityStore Using Prepared Statements

**Context:** A Java application receives `OrderCreated`/`PaymentCompleted` events. MongoDB stores Orders and the event source, Cassandra stores customer/month activity lists; Redis acts as cache, and Neo4j acts as the relationship graph. Cassandra serves as a **rebuildable read model**.

### Part A — Designing Schema and Query Shapes

Definition:

~~~text
activity_app.activities_by_customer_month
  partition key:
    tenant_id + customer_id + bucket_yyyymm
  clustering:
    occurred_at DESC + event_id DESC
  regular columns:
    event_type + order_id + payload_json + total_cents
~~~

Write:

1. CQL <code>CREATE KEYSPACE</code> for single-node tests and production matching real DC/RF.
2. CQL <code>CREATE TABLE</code>.
3. Prepared INSERT with all nine bind markers.
4. Prepared SELECT by tenant/customer/bucket with LIMIT.
5. Prepared UPDATE changing only one optional field.
6. SELECT reading one specific event within a partition.

### Part B — Java Port and Repository

~~~java
interface ActivityStore {
    void append(ActivityEvent event);

    List<ActivityView> latest(
            String tenantId,
            String customerId,
            int yearMonth,
            int limit);

    boolean exists(
            String tenantId,
            String customerId,
            int yearMonth,
            Instant occurredAt,
            UUID eventId);
}
~~~

Requirements:

- Single <code>CqlSession</code> bound to Spring lifecycle.
- <code>PreparedStatement</code> initialized once and reused.
- Every call builds an independent <code>BoundStatement</code>.
- Include both positional and named binding examples.
- Bound values match Java↔CQL types and partition keys.
- <code>limit</code> is validated and reads the projection accurately.
- Retried events retain the exact same event ID, event time, tenant/customer, and bucket.
- Choose CL based on RF/node count and read-model RPO/latency.

### Part C — Type and Missing-Data Matrix

| Scenario | Outcome to Prove |
|---|---|
| UUID v4 into `uuid` column | Accurate bind/round-trip |
| String into `uuid` column via wrong typed setter | Clear codec/type error |
| `Instant` with sub-millisecond nanoseconds | Explain round-trip precision |
| `BigDecimal`/`Long` in matching columns | No unexpected precision loss |
| UNSET optional phone | Preserves old value |
| NULL optional phone | Clears value per CQL semantics |
| NULL/UNSET partition-key field | Rejected as invalid write/query |
| List/Set/Map | Element codecs and order/duplicate semantics hold |
| Two Strings tenant/customer swapped | Test detects wrong partition |
| Query missing bucket | Rejected by CQL or invalid read path |

### Part D — Concurrent Clients and Failover

1. Send 1,000 concurrent requests sharing the same `CqlSession`/`PreparedStatement`.
2. Ensure no mutable `BoundStatementBuilder` is shared.
3. Simulate a timeout after INSERT and reconcile by stable primary key.
4. Execute a counter update twice to observe why it is not idempotent.
5. Restart a node in a suitable test cluster and observe prepared re-prepare.
6. Alter schema in staging and record effects on prepared metadata and mappers.
7. Create a hot partition and measure read latency/partition size vs. bucketed schema.

### Part E — Report

| Topic | Evidence |
|---|---|
| Query shapes | CQL with clear bind markers and partition keys |
| Binding | Positional/named, order/types, validation |
| Mapping | Java↔CQL table, nullable fields, round-trip |
| Resources | `CqlSession`/`PreparedStatement` lifecycle |
| Concurrency | Singleton session, new `BoundStatement` per operation |
| Schema | Compatibility and migration/re-prepare |
| Correctness | Stable IDs, time buckets, idempotency, LWT where needed |
| Resilience | Timeouts, retries, unknown outcomes |
| Performance | Prepared reuse, routing, paging, p95/p99 |
| Security | No CQL input concatenation, no secret logging |
| Testing | Cassandra Testcontainers and controlled fault-injection |

**Passing criteria:** reads/writes hit the right partition with properly typed prepared values, no tenant/customer swaps, clear distinction between null/UNSET, thread-safe statement reuse, retries do not create duplicate logical events, and real Cassandra tests verify the outcomes.

## 27. Self-Assessment Questions

1. How do `SimpleStatement`, `PreparedStatement`, and `BoundStatement` differ?
2. When calling <code>session.prepare</code>, has the statement written any data yet?
3. Why can a single `PreparedStatement` be reused across multiple tenants/customers?
4. What mistake is easiest to make with positional bind markers compared to named markers?
5. If two fields are both Strings and get swapped, will the driver necessarily throw an exception?
6. How do you verify a `BoundStatement` has a complete composite partition key?
7. How does prepared metadata assist token-aware routing?
8. Why is a query missing a partition key not rescued merely by preparing it?
9. Why is keeping a mutable `BoundStatementBuilder` inside a Spring singleton dangerous?
10. Should `CqlSession` live per request or for the application lifecycle?
11. Why should you not close `CqlSession` at the end of a repository method?
12. With CQL `timestamp`, does `Instant` preserve nanosecond precision?
13. How do CQL `date`, `time`, and `timestamp` differ?
14. Can `UUID` v4 and `timeuuid` be used interchangeably?
15. When should you use `bigint` cents instead of `decimal`?
16. Which Java type corresponds to `blob`, and what lifecycle risks does `ByteBuffer` carry?
17. Which collection types map to CQL `list`/`set`/`map`?
18. How do UDTs and tuples differ regarding field names and ordering?
19. Does a custom codec automatically create constraints or indexes?
20. How do `NULL` and `UNSET` differ in an `UPDATE`?
21. Why can `UNSET` not be used as a substitute for a valid partition key?
22. When a row has a null `bigint`, why must you check `isNull` before calling `getLong`?
23. How should a row mapper handle CQL aliases and projections?
24. Why is preparing on every HTTP request still a bad pattern even though the driver caches?
25. When a node restarts, how do `UNPREPARED` and re-preparing relate?
26. Why does re-preparing not automatically fix a schema migration that changes the partition key?
27. Why does unqualified CQL text risk targeting the wrong keyspace?
28. How does page size differ from CQL `LIMIT`?
29. Does paging state guarantee a snapshot while data is changing?
30. In multi-bucket queries, why is a single paging state insufficient to represent the overall cursor?
31. Does driver `executeAsync` automatically reduce load on a hot partition?
32. Why can a write timeout still mean the write was applied?
33. When retrying the same event, which fields must remain immutable to keep the primary key unchanged?
34. Why should counter increments not be marked idempotent?
35. Are `Set`/`INSERT` operations with TTL always idempotent under retries?
36. How do LWT `IF NOT EXISTS` costs and guarantees differ from a normal `INSERT`?
37. Does a logged batch replace MongoDB or Redis transactions?
38. How does consistency level differ from replication factor and fsync?
39. Which semantics can a mocked `CqlSession` test not verify?
40. When a prepared query runs slowly due to a large partition, what needs tuning besides preparing?

**Conclusion:** In Java Cassandra, **`PreparedStatement`** represents a reusable query shape and metadata; **`BoundStatement`** carries the values of an individual execution; **`CqlSession`** manages connections and topology for the application lifecycle. Positional or named binding separates data from CQL syntax, prevents injection bugs, and ensures type-safe encoding, yet the requirement to design **partition keys** properly remains unchanged. Java–CQL mapping must respect numeric types, UUIDs, temporal precision, collections, nullable fields, and the distinction between **NULL** and **UNSET**. Managed prepared statements, pre-bind validation, suitable timeouts/idempotency, and real Cassandra testing form the foundation for safe, observable wide-column access alongside other NoSQL stores.
