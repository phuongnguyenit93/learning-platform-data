# SimpleStatement, PreparedStatement, and BoundStatement

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB, Redis, Cassandra, and Neo4j according to the characteristics of each data model. With Cassandra, choosing a driver and sending CQL is not just translating familiar SQL into a character string: **queries must match the partition key, CQL data types, consistency level, and how requests are distributed across nodes**.

The **Java and Cassandra** chapter focuses on three concepts of **Java Driver 4.x**:

- **`SimpleStatement`**: a CQL statement sent directly, suited for one-off or rarely repeated queries.
- **`PreparedStatement`**: a query form already parsed by Cassandra with metadata about parameters; created once, reused for the same query shape.
- **`BoundStatement`**: an **executable** statement after attaching concrete values to a `PreparedStatement`.

Suppose the `GET /orders/{id}` API must read an order by `(tenantId, orderId)`. Under concurrent requests, the application must avoid concatenating CQL strings from input, bind UUID/Decimal/Instant accurately, avoid repeatedly issuing new `PREPARE` calls, and understand why a timed-out command **does not by itself prove failure**.

This article uses the `com.datastax.oss.driver.api.*` packages of **Apache Cassandra Java Driver 4.x**. Artifact names, compatible versions, topology, and exact behavior should be verified against the deployed driver/server; do not assume a newer Cassandra version shares every option of another version.

## 1. Mental Model: CQL, Driver, and Coordinator

A Java request typically passes through these steps:

~~~text
HTTP / Application Service
          |
          v
       CqlSession
          |
          +-- SimpleStatement (CQL string + values)
          |
          +-- PreparedStatement -- bind(values) --> BoundStatement
          |
          v
Driver picks coordinator via routing metadata,
load balancing policy, topology, and node health
          |
          v
Cassandra coordinator -> partition replicas
          |
          v
Rows / Applied result / Exception / Timeout
~~~

Cassandra does not support arbitrary joins like a relational DBMS. A "syntactically valid" CQL statement does not mean the query is optimal or can execute efficiently across the cluster. Designing **partition keys and tables around access patterns** matters more than choosing between `SimpleStatement` and `PreparedStatement`.

### 1.1. Three Objects with Distinct Roles

| Object | What It Contains | Passed Directly to `execute`? | Typical Lifecycle |
| --- | --- | --- | --- |
| **`SimpleStatement`** | CQL + values and execution options | Yes | Created as needed for rarely repeated queries |
| **`PreparedStatement`** | Prepared query, ID, metadata of bind variables and results | **No**: must `bind` first | Long-lived alongside session/repository |
| **`BoundStatement`** | Reference to prepared query + bound values + execution options | Yes | Created separately per request/operation |

Common point of confusion: a `PreparedStatement` is **not** "a statement that already has values". It resembles a query template; `BoundStatement` holds the concrete values of a request.

### 1.2. Do Not Treat "Fewer Round Trips" as a Fix for Wrong Partitioning

A prepared query with `WHERE tenant_id = ? AND order_id = ?` helps the driver know the partition for routing, provided metadata/partition keys are complete. However, `SELECT * FROM orders WHERE status = ?` on a table not designed for status access does not become efficient simply by being prepared. Searching by status typically requires **a table serving that specific query**, a carefully evaluated index, or a separate projection.

## 2. Data Model Used Throughout This Article

Suppose an order management microservice has a key-lookup table:

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS commerce.orders_by_id (
    tenant_id  text,
    order_id   uuid,
    customer_id uuid,
    status     text,
    total      decimal,
    updated_at timestamp,
    version    bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

The example `dc1` and replication factor 3 are **not default configs to copy verbatim**: datacenter names, node counts, replica counts, racks/AZs, and consistency levels must match actual topology. The `CREATE` CQL here is for understanding the schema; production schema changes require approved migrations.

In this table:

- The partition key is the **pair `(tenant_id, order_id)`**. Both values together determine where an order is stored; key lookups must supply **both**.
- `customer_id`, `status`, `total`, and `updated_at` are order data; they do **not** automatically become efficiently queryable standalone columns.
- `total decimal` maps naturally to `java.math.BigDecimal`; `updated_at timestamp` to `java.time.Instant`; `order_id uuid` to `java.util.UUID`.
- `version bigint` illustrates optimistic concurrency; Cassandra does not automatically manage row versions like JPA `@Version`.

Reading by key:

~~~sql
SELECT tenant_id, order_id, customer_id, status,
       total, updated_at, version
FROM commerce.orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

A `SELECT ... WHERE tenant_id = ?` query **does not** provide the full partition key of this table; do not assume Cassandra can find all orders for a tenant without trade-offs. Listing orders by customer typically requires designing **another table per access pattern** (e.g. `orders_by_customer_month`) and a synchronization process.

### 2.1. Pay Attention to Data Types from Table Definition

| CQL Type | Commonly Used Java Driver 4.x Type | Notes |
| --- | --- | --- |
| `text` / `varchar` | `String` | UTF-8; validate IDs and length per business rules |
| `uuid` | `UUID` | Do not arbitrarily convert UUIDs to text in CQL |
| `bigint` | `long` / `Long` | Distinguish Int64 from `int` (CQL int is 32-bit) |
| `int` | `int` / `Integer` | Range -2^31..2^31-1 |
| `decimal` | `BigDecimal` | Preserve scale/precision per monetary contract |
| `timestamp` | `Instant` | UTC instant; render timezone at application boundary |
| `boolean` | `boolean` / `Boolean` | Handle `null` if column is absent |
| `blob` | `ByteBuffer` | Buffer must be managed safely to avoid unintended mutation |
| `list<text>` | `List<String>` with matching generic type | Do not use unbounded collections to simulate a large log |
| `map<text,text>` | `Map<String,String>` | Collections/UDTs require encoding/decoding via driver codecs |

Real mappings may require a custom `TypeCodec` or serialization policy if data does not belong to built-in types. Avoid using `double` for money and expecting CQL `decimal` to retain the same precision.

## 3. Creating and Managing `CqlSession`

`CqlSession` is the entry point to submit statements, prepare queries, and manage connections, topology metadata, load balancing, and driver resources. You should **create the session once for the application's lifecycle**, not inside every repository method or every HTTP request.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public class SessionExample {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("commerce")
                .build()) {
            System.out.println(
                session.execute("SELECT release_version FROM system.local")
                    .one().getString("release_version"));
        }
    }
}
~~~

This is a **local execution example** against Cassandra that already has the keyspace and datacenter `dc1`. For a production cluster:

> **Note for single-node environments:** the example keyspace uses replication factor 3, so a single standalone node may fail to satisfy `LOCAL_QUORUM` in later examples. Use a test cluster with sufficient replicas or a **lab-specific** keyspace with suitable replication; do not infer that a successful connection proves every consistency level is available.

- Configure **contact points** and **local datacenter** matching the server; do not arbitrarily pull an address from another environment.
- Manage authentication/TLS/certificates/secrets per policy; do not put passwords in code or logs.
- Configure timeouts, pools, request concurrency, execution profiles, and telemetry according to workload.
- Close the session when the application stops; **do not** close it at the end of an HTTP request.
- Do not assume `withKeyspace("commerce")` creates the keyspace automatically; schema is a migration responsibility.

If connecting fails, that is an infrastructure/configuration error and must not be turned into `Optional.empty()` as if the order did not exist.

### 3.1. CqlSession Can Be Used Concurrently

A session is designed to serve multiple requests concurrently. A `PreparedStatement` held in an adapter can be shared; **each request creates its own `BoundStatement`** with its own values. There is no reason to create a new session just to avoid two threads binding values concurrently.

### 3.2. Sync and Async Are Two Entry Paths

~~~java
ResultSet result = session.execute(statement);

CompletionStage<AsyncResultSet> stage =
    session.executeAsync(statement);
~~~

On the sync path, the calling thread typically blocks for the result and the driver may fetch additional pages while iterating. On the async path, the initial result is `CompletionStage<AsyncResultSet>`; fetching subsequent pages must be coordinated via the async API. Do not call `join()` inside every callback just to turn async into blocking without evaluating the thread model.

## 4. `SimpleStatement`: CQL Sent Directly

`SimpleStatement` is useful for **infrequent** queries, CQL statements used to check deployment/schema, or simple one-off queries. Example:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement check = SimpleStatement.newInstance(
    "SELECT release_version FROM system.local");

var row = session.execute(check).one();
if (row != null) {
    System.out.println(row.getString("release_version"));
}
~~~

With a simple statement, the server **parses the query string on every execution**; there is no prepared query ID reused in the way of `BoundStatement`. Therefore, frequent business queries should move to prepared statements.

### 4.1. SimpleStatement Still Supports Bind Markers

There is no need to interpolate values directly into CQL:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.util.UUID;

String tenantId = "shop-a";
UUID orderId = UUID.fromString(
    "5cb6dd3d-6fe1-4bf4-92cd-141addf097b9");

SimpleStatement query = SimpleStatement.builder(
        "SELECT status, total, updated_at FROM commerce.orders_by_id "
      + "WHERE tenant_id = ? AND order_id = ?")
    .addPositionalValues(tenantId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setIdempotence(true)
    .build();

var resultSet = session.execute(query);
var found = resultSet.one();
~~~

`addPositionalValues(...)` passes values separately from the CQL text. The Java driver must **infer the CQL type from the Java type** for `SimpleStatement` because there is no variable metadata from `PREPARE`; this can encounter ambiguity with numeric types, NULLs, or collection types. **`PreparedStatement`** is preferable when queries repeat and require exact type binding.

### 4.2. Named Markers in SimpleStatement

~~~java
SimpleStatement query = SimpleStatement.builder(
        "SELECT status FROM commerce.orders_by_id "
      + "WHERE tenant_id = :tenant AND order_id = :oid")
    .addNamedValue("tenant", tenantId)
    .addNamedValue("oid", orderId)
    .build();
~~~

Markers `:tenant` and `:oid` are **values**, not identifier/column/table names. If a client is allowed to choose a table name dynamically, you cannot write `FROM :table` and expect the driver to bind it as a value; identifiers must come from a **trusted configured allowlist**, never concatenated directly from input.

### 4.3. Never Concatenate Input Strings into CQL

~~~java
// Do not do this:
String cql = "SELECT * FROM commerce.orders_by_id "
    + "WHERE tenant_id = '" + tenantFromRequest + "'";
~~~

Even though Cassandra has different syntax/query limits than SQL, concatenating input into queries still creates risks of **CQL injection, quoting bugs, type mismatches, and unintended query behavior**. Only parameterize **values** via bind markers; fixed parts like table/column names and sort direction must be controlled by the application.

### 4.4. When Is SimpleStatement a Reasonable Choice?

- A controlled health/admin check such as `SELECT release_version FROM system.local`.
- Rare schema/migration operations generated from trusted configuration; never let HTTP clients submit arbitrary CQL.
- Queries genuinely run once, where `PREPARE` overhead brings no clear benefit.
- A controlled experiment comparing against prepared execution.

Do not turn every runtime query into a `SimpleStatement` because "it takes less code": the parsing, routing metadata, and type-checking benefits of prepared statements can be lost.

## 5. `PreparedStatement`: Preparing a CQL Shape for Reuse

The driver sends `PREPARE` for the CQL; Cassandra parses it and caches the information needed for subsequent runs. The server returns a **prepared statement ID and metadata**. Subsequent runs use the ID + bound values rather than resending/reparsing the entire query as in `SimpleStatement`.

~~~text
Adapter initialization:
Java             Driver              Cassandra
  | prepare(CQL)   |                     |
  |--------------->| PREPARE CQL         |
  |                |-------------------->|
  |                |   ID + metadata     |
  |<---------------|<--------------------|

Each request:
  | bind(values) -> BoundStatement        |
  | execute(bound)| EXECUTE ID + values  |
  |--------------->|-------------------->|
  |       rows / outcome                 |
  |<-------------------------------------|
~~~

### 5.1. Basic Structure

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement selectById = session.prepare(
    "SELECT tenant_id, order_id, customer_id, status, total, "
  + "updated_at, version FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement bound = selectById.bind(tenantId, orderId);
var row = session.execute(bound).one();
~~~

**Do not** pass `PreparedStatement` directly to `session.execute`; you must create a `BoundStatement`. `selectById` is safe to keep long-lived in a component and use across different tenants/orders with **separate bound values per call**.

### 5.2. Reuse by Query Shape

Prepare each stable CQL statement **once during adapter initialization**, or cache across a controlled number of query shapes:

~~~java
final class OrderDao {
    private final CqlSession session;
    private final PreparedStatement selectById;

    OrderDao(CqlSession session) {
        this.session = session;
        this.selectById = session.prepare(
            "SELECT status, total, version FROM commerce.orders_by_id "
          + "WHERE tenant_id = ? AND order_id = ?");
    }

    String status(String tenant, UUID id) {
        var row = session.execute(selectById.bind(tenant, id)).one();
        return row == null ? null : row.getString("status");
    }
}
~~~

Java Driver 4.x **caches prepared statements** within the session, yet you should still avoid calling `session.prepare(...)` on every request for constant queries: there remains cache-lookup and lifecycle overhead. If every request generates different CQL text (e.g., interpolating IDs into strings), the number of prepared query IDs grows unboundedly; **no cache can rescue an unbounded query-shape design**.

### 5.3. Metadata Is an Advantage, Not Just Parsing Performance

Prepared results typically tell the driver:

1. **CQL types of bind variables**: e.g., `order_id uuid` or `total decimal`.
2. **Result metadata**: aids in reading returned columns/types accurately and reduces metadata payload on supported paths.
3. **Partition key columns**: when fully bound, the driver can compute the routing key so token-aware load balancing picks a coordinator near suitable replicas.

However, a prepared statement **does not fix hot partitions**, missing partition keys, cluster-wide filtering queries, or poorly chosen consistency levels. Optimizations also depend on server/driver/protocol versions.

### 5.4. Caching and `UNPREPARED` After Node Restart

Prepared query IDs are cached by the server per node; not every node necessarily preserves identical state after restart/election/topology change. The driver includes a mechanism to **re-prepare** when a coordinator replies `UNPREPARED`, or when a node rejoins per configuration.

Therefore:

- Do not manually resend `PREPARE` before every execute to guard against `UNPREPARED`.
- Do not write infinite retry loops when the server returns prepare errors; use appropriate timeouts/metrics.
- A schema migration can invalidate an already-prepared query; update CQL and test compatibility in the deployment pipeline.
- **Explicitly list required SELECT columns** and avoid `SELECT *` in prepared queries during schema changes, especially with older Cassandra/driver protocols that had result-metadata issues.

## 6. `BoundStatement`: Binding Values with Exact CQL Types

`BoundStatement` is the concrete executable statement. In Java Driver 4.x, statement implementations are **immutable**: setters return a **new instance**, without mutating the existing variable.

~~~java
BoundStatement bound = selectById.bind();

// WRONG: ignoring return value, bound still does not have these values.
bound.setString(0, tenantId);
bound.setUuid(1, orderId);

// RIGHT: reassign the returned result.
bound = bound.setString(0, tenantId)
             .setUuid(1, orderId);
~~~

In real code, prefer the concise form:

~~~java
BoundStatement bound = selectById.bind(tenantId, orderId);
~~~

Or use a builder when there are many options:

~~~java
BoundStatement bound = selectById.boundStatementBuilder()
    .setString(0, tenantId)
    .setUuid(1, orderId)
    .setPageSize(100)
    .setIdempotence(true)
    .build();
~~~

Distinguish method names: **immutable statements** have setters like `setIdempotent(true)` returning a new instance; **statement builders** typically use `setIdempotence(true)`. Do not copy builder methods onto statements without checking the exact API.

### 6.1. Binding by Name and by Position

Positional markers:

~~~java
PreparedStatement ps = session.prepare(
    "SELECT status FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement b = ps.bind()
    .setString(0, tenantId)
    .setUuid(1, orderId);
~~~

Named markers:

~~~java
PreparedStatement named = session.prepare(
    "SELECT status FROM commerce.orders_by_id "
  + "WHERE tenant_id = :tenant AND order_id = :oid");

BoundStatement b = named.bind()
    .setString("tenant", tenantId)
    .setUuid("oid", orderId);
~~~

Named markers are clearer when a query has multiple conditions of the same type. With anonymous `?`, Cassandra may assign parameter names based on column metadata; however, when **the same column appears multiple times** like `created_at >= ? AND created_at < ?`, calling setters by column name becomes ambiguous. In that case, use **positions** or **distinct named markers**.

### 6.2. Type-Safe Binding Instead of Converting Everything to String

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement insert = session.prepare(
    "INSERT INTO commerce.orders_by_id "
  + "(tenant_id, order_id, customer_id, status, total, "
  + "updated_at, version) VALUES (?, ?, ?, ?, ?, ?, ?)");

BoundStatement write = insert.bind(
    "shop-a",
    UUID.fromString("5cb6dd3d-6fe1-4bf4-92cd-141addf097b9"),
    UUID.fromString("3b8d0992-5bb6-4c86-b6d4-57ee2b3d6350"),
    "NEW",
    new BigDecimal("125000.00"),
    Instant.now(),
    1L
);

session.execute(write);
~~~

Preserve `BigDecimal` for CQL `decimal`, `Instant` for timestamp, and `UUID` for UUID. For critical write commands, ensure `tenantId` is authenticated, `orderId` is stable across retries, and **do not generate a new UUID when a previous command's outcome is unknown**.

To avoid relying on parameter ordering in `bind(Object...)`, the builder offers type-specific setters:

~~~java
BoundStatement typedWrite = insert.boundStatementBuilder()
    .setString(0, tenantId)
    .setUuid(1, orderId)
    .setUuid(2, customerId)
    .setString(3, "NEW")
    .setBigDecimal(4, new BigDecimal("125000.00"))
    .setInstant(5, Instant.now())
    .setLong(6, 1L)
    .build();

session.execute(typedWrite);
~~~

The two inserts are **two alternative ways to illustrate**, not to be executed both for the same order as two business commands without an idempotency contract.

## 7. `null` and `UNSET`: Two Very Different Write Intents

In Cassandra, **writing a column with `null` can create a tombstone**, representing deleted data; whereas **UNSET** in a prepared/bound statement (when supported by protocol and server) means **skip the corresponding assignment**, leaving that column untouched.

For example, suppose you only want to update `status` while keeping the existing `updated_at`:

~~~sql
UPDATE commerce.orders_by_id
SET status = ?, updated_at = ?
WHERE tenant_id = ? AND order_id = ?;
~~~

Java:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement update = session.prepare(
    "UPDATE commerce.orders_by_id "
  + "SET status = ?, updated_at = ? "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement keepTimestamp = update.bind()
    .setString(0, "PACKING")
    .unset(1) // DO NOT overwrite updated_at.
    .setString(2, tenantId)
    .setUuid(3, orderId);

session.execute(keepTimestamp);
~~~

In Cassandra/driver versions supporting UNSET, Cassandra skips the `updated_at` column during update execution. **Do not replace `unset(1)` with `setToNull(1)`** if the business intent is "do not modify the timestamp". Writing `null` and deleting can generate tombstones, increasing read/compaction cost and affecting data lifecycle.

### 7.1. Comparison Table

| Java Case | Intended Semantics | Behavior to Understand |
| --- | --- | --- |
| `setString(i, "PACKING")` | Assign value | Writes column with bound value |
| `setToNull(i)` | Clear/set null per CQL | May generate a tombstone |
| `unset(i)` | Skip the marked assignment | Leaves column unchanged, when protocol/server supports it |
| Mandatory marker left unbound | Not a valid statement or acts as UNSET depending on construction/protocol | Do not rely on uncontrolled defaults |

For **primary key** columns or markers in required conditions, do not use `null`/`unset` as though Cassandra could query a partition missing a key. For columns appearing simultaneously in `IF`/`WHERE`, UNSET rules have specific restrictions; validate inputs and queries before sending.

### 7.2. PATCH DTOs Must Express Intent Explicitly

A REST PATCH can represent three situations:

~~~json
{}
~~~

Omitting the `shippingNote` field: **keep unchanged**.

~~~json
{"shippingNote": null}
~~~

Sending `null`: may be a **request to delete the field** (if specified by the API).

~~~json
{"shippingNote": "Giao sau 18h"}
~~~

Sending a string: **set a new value**.

If Java maps both "absent" and "present as null" to a single nullable getter, the adapter cannot tell whether to `UNSET` or `setToNull`. A sufficiently expressive DTO model (presence flag, sealed patch command, or parser checking field presence) is needed to translate intent into the statement. Do not use `NULL` as the default for every omitted request field.

### 7.3. UNSET Does Not Replace Validation and Consistency

Leaving a column untouched does not guarantee the row exists or has not been modified by another client. A normal `UPDATE` in Cassandra has **upsert semantics**: if the primary key does not exist yet, it can create a new row containing only the written fields. If the API requires "only update if the order is currently NEW", you must use a **conditional statement** like `IF status = ?` with proper constraints, not rely solely on UNSET.

## 8. Execution Options Are Part of the Statement Contract

Java Driver 4.x statements typically support execution options: consistency level, serial consistency for LWT, timeout, page size, idempotence, tracing, execution profile, and routing hints where applicable.

Example with a prepared key-lookup query:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import java.time.Duration;

BoundStatement select = selectById.bind(tenantId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(50)
    .setTimeout(Duration.ofSeconds(2))
    .setIdempotent(true);
~~~

**These are illustrative values**, not recommended SLAs for every cluster. Choose them based on datacenter, replication factor, target latency, failure model, and allowed wait time. `setPageSize(50)` for a single-row query may be unnecessary; the example uses it to introduce the option.

### 8.1. Immutable Statements: Setters Return a New Instance

This is a bug easily missed in code reviews:

~~~java
BoundStatement b = selectById.bind(tenantId, orderId);
b.setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
b.setIdempotent(true);

session.execute(b); // WRONG: b is still the old statement.
~~~

Fix:

~~~java
BoundStatement b = selectById.bind(tenantId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setIdempotent(true);
session.execute(b);
~~~

Driver 4.x provides immutable value objects so **a constructed instance can be shared** without another thread mutating its values. However, by repository convention, **create one bound statement per operation** to avoid mixing up tenants, IDs, and request options; do not store a previous request's bound values in a mutable field of a singleton service.

### 8.2. Execution Profiles Avoid Scattering Magic Numbers

An application can define policies in driver config:

~~~hocon
datastax-java-driver {
  profiles {
    order-read {
      basic.request {
        consistency = LOCAL_QUORUM
        timeout = 2 seconds
        page-size = 200
      }
    }
  }
}
~~~

Profile names and override behavior should be checked against the driver in use. Then you can write:

~~~java
BoundStatement orderRead = selectById.bind(tenantId, orderId)
    .setExecutionProfileName("order-read")
    .setIdempotent(true);
~~~

Profiles help repositories standardize policies and simplify observability; however, **a profile named "strict" does not by itself prove consistency/durability**. You must verify loaded config, replication topology, and test failover.

### 8.3. Consistency Level Is Not SQL Isolation Level

For example, with replication factor 3 in one DC:

- `ONE` can reduce ACK wait cost but introduces a stale-read window or writes not yet acknowledged by the expected replica count.
- `LOCAL_QUORUM` requires a majority of replicas in the local DC per Cassandra semantics, increasing the likelihood of consistent reads for appropriate accesses, though it may become unavailable when replicas are missing.
- `ALL` waits for all required replicas, typically impacting availability/latency; it does not turn multiple rows into an ACID transaction.
- `LOCAL_SERIAL`/`SERIAL` relates to **serial consistency** when using LWT, not a replacement for ordinary read/write consistency.

Do not interpret `LOCAL_QUORUM` as "all reads are linearizable" or "every acknowledged write cannot be lost under any failure". Tombstones, timestamp conflicts, replica lag, write durability, repair, and multi-DC topology affect actual guarantees.

## 9. Prepared Metadata and Token-Aware Routing

An often-overlooked benefit of `PreparedStatement` is metadata indicating **which bind variables belong to the partition key**. For `orders_by_id`, both `tenant_id` and `order_id` belong to the composite partition key.

~~~text
BoundStatement:
  tenant_id = "shop-a"
  order_id  = UUID(...)
          |
          v
Driver encodes partition key values
          |
          v
Computes routing key / token when metadata suffices
          |
          v
Load-balancing policy picks suitable coordinator
          |
          v
Coordinator coordinates reads/writes with replicas
~~~

The driver can select a coordinator with token awareness thanks to prepared metadata and complete bindings, which **does not** mean requests always hit the node holding the first replica or incur zero network hops; selection still depends on policy, DC location, node state, and Cassandra topology.

### 9.1. When the Routing Key Cannot Be Inferred

- The query does not supply **enough partition-key components**.
- Server metadata or driver schema metadata is unknown/incompatible.
- The query uses a statement type/expression lacking sufficient information to identify the partition key.
- The application tries to use a `SimpleStatement` with literal strings and expects the driver to fully parse it to extract the partition key like `PREPARE`.
- Multi-partition queries, range scans, or fan-outs have no single routing key.

With `SimpleStatement`, routing information can be set manually in suitable cases, but that breaks easily when partition encoding/schema changes. **`PreparedStatement` + bound values** is the sound choice for repeated OLTP queries by partition key.

### 9.2. Out-of-Order Bound Values Can Become Data Bugs

Example:

~~~java
// Two values of the same String type, so the driver may not detect a swap.
PreparedStatement ps = session.prepare(
    "SELECT order_id FROM commerce.orders_by_customer_month "
  + "WHERE tenant_id = ? AND customer_id = ? AND month_bucket = ?");

// BUSINESS BUG: customerId/tenantId swapped; both are String.
BoundStatement b = ps.bind(customerId, tenantId, month);
~~~

In real code, the CQL table `orders_by_customer_month` must be created for the right access pattern and columns; the snippet above only illustrates a **positional binding mistake**, not a schema change for this article. Using named markers `:tenant`, `:customer`, `:month` or Java wrapper types helps reduce mix-ups.

If a `String` argument is bound to a CQL `uuid` marker, prepared metadata and codecs usually catch the type mismatch early; however, **two values of the same CQL type swapped** can produce completely wrong results without throwing an exception.

## 10. Idempotence, Retries, and Unknown Write Outcomes

Java Driver 4.x has `setIdempotent(true/false)` on statements and `setIdempotence(...)` on builders. This property influences decisions of the **retry policy and speculative execution**: a request marked idempotent may be considered safe by the driver to re-execute in scenarios supported by the policy.

**Setting the flag to true does not turn a non-idempotent operation into an idempotent one.** Developers must determine the business impact if the same CQL statement runs twice.

### 10.1. Semantic Idempotence Assessment Table

| CQL Intent | Safe to Mark Idempotent? | Explanation |
| --- | --- | --- |
| `SELECT ... WHERE partition_key = ?` | Usually yes | Repeating a read creates no direct side effect |
| `INSERT ... VALUES (...)` with same key and values, no dynamic TTL/timestamp | Possibly, after checking timestamp conflicts and business rules | Cassandra INSERT is typically an upsert; external concurrency still needs checking |
| `UPDATE ... SET status = 'PAID'` | Only if conditions and side effects make repetition safe | Same value is insufficient when other writers/timestamp conflicts exist |
| `UPDATE counter_table SET value = value + 1` | **No** | Counter increment could be applied twice |
| `UPDATE ... USING TTL ?` or writes with automatic timestamps | Caution | Replay can shift expiry/writetime and version ordering |
| `INSERT ... IF NOT EXISTS` (LWT) | Evaluate based on same ID/payload and failure handling | First succeeds, second yields `[applied]=false`, which does not imply the first failed |
| Multi-mutation batch | Depends on each mutation and business ID | Simply being "a batch" does not make it replay-safe |

A clear example is a read:

~~~java
BoundStatement b = selectById.bind(tenantId, orderId)
    .setIdempotent(true);
var row = session.execute(b).one();
~~~

For **CQL counters** and operations producing unrepeatable side effects, **do not** unconditionally set `setIdempotent(true)`.

### 10.2. Timeout After Commit Does Not Prove Failure

~~~text
Java service                     Cassandra coordinator/replicas
     | UPDATE order status=PAID            |
     | ----------------------------------> |
     |                                     | write may already be applied
     |           response                  |
     | <------------------ X network lost- |
     |
     | RequestTimeoutException/WriteTimeoutException
     | => did the operation commit? Cannot tell from exception.
~~~

For payments/inventory reservations, you need a **stable operation ID** across retries, a decision record, and the ability to query the outcome before re-executing effects. If Cassandra stores a read copy (projection) from an authoritative MongoDB source, reconcile against the **authoritative source**; do not infer from a missing event in the projection that the event never existed.

### 10.3. Bounded Retry Policy

Distributed systems can encounter timeouts, unavailable coordinators, overload, transient connection errors, and user-level cancellations. A sound policy:

1. Retry only when **error class and idempotency** allow.
2. Enforce an **overall deadline**, per-query timeout, bounded attempts, and backoff per policy.
3. Avoid retry storms when the cluster already lacks quorum.
4. Distinguish **retryable infrastructure errors** from **invalid CQL/schema/codec** that cannot be fixed by resending.
5. Observe request attempts, retry counts, timeouts, coordinator/DC, and consistency levels.

Do not catch all exceptions and return `Optional.empty()` or HTTP 404. On a failed read, the application **does not know** whether the order exists; on a timed-out write, the application may also **not know** whether the mutation was applied.

## 11. Lightweight Transactions: `IF NOT EXISTS` and `IF condition`

Cassandra supports **LWT (lightweight transactions)** for conditional writes within appropriate CQL/partition semantics. When creating a decision record by unique key:

~~~sql
INSERT INTO commerce.orders_by_id
    (tenant_id, order_id, customer_id, status, total,
     updated_at, version)
VALUES (?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

Java:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement createOnce = session.prepare(
    "INSERT INTO commerce.orders_by_id "
  + "(tenant_id, order_id, customer_id, status, total, "
  + "updated_at, version) VALUES (?, ?, ?, ?, ?, ?, ?) "
  + "IF NOT EXISTS");

BoundStatement cmd = createOnce.bind(
        tenantId, orderId, customerId, "NEW",
        new BigDecimal("125000.00"), Instant.now(), 1L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row applied = session.execute(cmd).one();
if (applied == null) {
    throw new IllegalStateException("Missing LWT result");
}
boolean inserted = applied.getBoolean("[applied]");
if (!inserted) {
    // Already exists per condition, or competing operation.
    // Read/reconcile payload and operationId before concluding.
}
~~~

LWT has higher coordination cost than normal writes; `LOCAL_SERIAL` and `LOCAL_QUORUM` are **illustrative** and require checking topology and datacenter. An LWT returning `[applied]=false` does not prove **the previous request with the same operation ID** succeeded: another client using the same key with a different payload may have won. You must read and compare the decision per contract.

### 11.1. Updating Only When Status Still Matches

Example transitioning an order only from `NEW` to `PACKING`:

~~~sql
UPDATE commerce.orders_by_id
SET status = ?, updated_at = ?, version = ?
WHERE tenant_id = ? AND order_id = ?
IF status = ? AND version = ?;
~~~

Java prepared/bound:

~~~java
PreparedStatement transition = session.prepare(
    "UPDATE commerce.orders_by_id "
  + "SET status = ?, updated_at = ?, version = ? "
  + "WHERE tenant_id = ? AND order_id = ? "
  + "IF status = ? AND version = ?");

BoundStatement change = transition.bind(
        "PACKING", Instant.now(), 8L,
        tenantId, orderId, "NEW", 7L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row row = session.execute(change).one();
boolean changed = row != null && row.getBoolean("[applied]");
if (!changed) {
    // Not updated: determine current version/status/record
    // via a suitable read, then apply business rules.
}
~~~

The example assumes the caller validly read version 7 and computed new version 8; production code should pass `expectedVersion` and the next value instead of hardcoding. Referencing a CQL statement with `IF` lets Cassandra check the condition **within the conditional update boundary**; it does not automatically create a transaction spanning MongoDB, Redis, and Neo4j.

### 11.2. LWT Is Not a General Cross-Partition Transaction

You cannot update three SKUs in three different partitions, plus MongoDB Order and Redis cache, and expect a single `PreparedStatement` with `IF` to atomically commit everything. Cassandra also has batch statements and partition-scoped conditions/limits, yet **`BatchStatement` does not automatically turn multi-partition workflows into SQL transactions with general isolation/rollback**.

For multi-SKU order decisions, choose an **authoritative source**, design a ledger/idempotency, event/outbox, or saga/compensation with clear reconciliation, rather than relying on a longer CQL statement.

## 12. ResultSet, Row, and the Meaning of Not Found

Reading by key can return one row or no rows:

~~~java
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;

Optional<String> loadStatus(
        CqlSession session,
        PreparedStatement selectById,
        String tenantId,
        UUID orderId) {

    ResultSet rs = session.execute(
        selectById.bind(tenantId, orderId)
            .setIdempotent(true));

    Row row = rs.one();
    return row == null
        ? Optional.empty()
        : Optional.ofNullable(row.getString("status"));
}
~~~

**Limitation of this example:** if the row exists yet `status` is `null`, the method also returns `Optional.empty()`, losing the distinction between "row absent" and "field absent". If the business needs to distinguish them, return a DTO/`LookupResult.Found` keeping nullable status separate rather than collapsing both into `Optional<String>`.

### 12.1. Three Situations That Must Not Be Mixed

| Situation | Symptom | How to Handle |
| --- | --- | --- |
| Query completed, **no row** | `ResultSet.one() == null` | NotFound for the queried partition/key |
| Row exists yet column has no value | `row.isNull("status")`, getter may return null | Schema/data-state issue or valid nullable field |
| Query did not complete | Timeout, unavailable, invalid query, codec error | Infrastructure/data access error; **do not** return NotFound |

If `GET /orders/{id}` returns HTTP 404, it must be based on a **successful read from the authoritative source** with the exact tenant scope. If Cassandra is only a read model lagging behind MongoDB, "not found in Cassandra" may be **projection lag**, not that the order never existed.

### 12.2. Avoid Scanning the Entire Table

~~~sql
-- A query matching the pattern:
SELECT status, total
FROM commerce.orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Do not replace it with:

~~~sql
SELECT * FROM commerce.orders_by_id
WHERE status = ? ALLOW FILTERING;
~~~

`ALLOW FILTERING` does not solve an unsuitable data model and can cause uncontrolled scans/latency and cluster pressure. If querying by status is a primary requirement, design **a table by status/bucket with an appropriate partition key** or an index model carefully evaluated for cardinality, write amplification, and load distribution.

## 13. Paging: `setPageSize`, Paging State, and Memory Bounds

A query returning many rows should have an appropriate page size; the Java Driver splits results into **network pages** rather than necessarily returning all data in a single response. This is especially important for tables whose partitions hold event histories, for example:

~~~sql
CREATE TABLE IF NOT EXISTS commerce.order_events_by_order (
    tenant_id text,
    order_id uuid,
    event_time timeuuid,
    event_type text,
    description text,
    PRIMARY KEY ((tenant_id, order_id), event_time)
) WITH CLUSTERING ORDER BY (event_time DESC);
~~~

Here the partition key remains `(tenant_id, order_id)`, and clustering key `event_time` maintains ordering inside the partition. The example fits when **events per order have a practical bound**; if events can grow huge, add bucketing/retention to avoid wide partitions.

### 13.1. Sync Paging May Fetch More as the Iterator Advances

~~~java
PreparedStatement listEvents = session.prepare(
    "SELECT event_time, event_type, description "
  + "FROM commerce.order_events_by_order "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement q = listEvents.bind(tenantId, orderId)
    .setPageSize(100)
    .setIdempotent(true);

for (Row row : session.execute(q)) {
    System.out.println(row.getUuid("event_time")
        + " " + row.getString("event_type"));
}
~~~

In the synchronous API, the **`ResultSet` iterator may automatically request the next page** when passing the currently buffered rows. A `for` loop over results does not mean reading at most 100 rows; if the partition has 100,000 events, it can still fetch them all one page after another.

**Page size is a hint for rows per network page**, not an absolute limit on total rows or bytes. The server may return a different number of rows than the page size in certain situations. An API returning 20 events should combine an **appropriate query/data model and business limit**, rather than relying on page size to avoid over-reading.

### 13.2. Async Paging Is Explicit

Java Driver 4.x provides `AsyncResultSet`: `currentPage()` returns only the rows of **the current page**; to obtain the next page, you must call `fetchNextPage()`.

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

static CompletionStage<Long> countPages(
        AsyncResultSet page, long previousCount) {
    long count = previousCount;
    for (Row row : page.currentPage()) {
        // In practice process the row, not just count it.
        count++;
    }

    if (!page.hasMorePages()) {
        return CompletableFuture.completedFuture(count);
    }
    final long totalSoFar = count;
    return page.fetchNextPage()
        .thenCompose(next -> countPages(next, totalSoFar));
}

CompletionStage<Long> countStage = session.executeAsync(q)
    .thenCompose(firstPage -> countPages(firstPage, 0L));
~~~

This is an example of **how to traverse all pages via the async API**, not a recommendation to count large datasets to serve HTTP requests. Production code needs bounds on maximum rows, processing time, cancellation, backpressure, and retries when page fetches fail. Do not block the event loop with `join()` on each page.

### 13.3. Paging State Differs from Offset

The driver/Cassandra provides **paging state** to resume from the position after a page. It is not like SQL `OFFSET 10000`; offset pagination on large sets typically skips many rows and shifts easily when data is inserted/deleted.

When putting paging state into an HTTP cursor:

1. Bind the cursor to the **same query, partition scope, sort/order, page size, and version** as required.
2. **Do not accept an unvalidated raw paging state from the client**; verify validity/integrity, bound size and lifetime, and prevent leaking query internals or crossing tenant scopes.
3. Understand that paging state **does not guarantee a consistent snapshot** across requests. Concurrent writes/deletes during paging can shift the result set.
4. When schema/table/query changes, you may need to **restart pagination** instead of reusing old cursors.
5. Do not store unbounded state/cursors for millions of clients.

With keyset reads based on a clustering key like `event_time`, you can design a CQL range within the **same partition** (`event_time < ?`) if the access pattern supports it. This is an alternative to paging state and must be evaluated for duplicates/omissions under concurrent updates.

## 14. Using Prepared Statements for Tables Serving Access Patterns

A commerce system may need:

- `orders_by_id`: read one order by tenant and order ID.
- `orders_by_customer_month`: list a customer's orders in a month, sorted newest first.
- `order_events_by_order`: event history of an order.

Example second table:

~~~sql
CREATE TABLE IF NOT EXISTS commerce.orders_by_customer_month (
    tenant_id text,
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY ((tenant_id, customer_id, month_bucket),
                 created_at, order_id)
) WITH CLUSTERING ORDER BY
    (created_at DESC, order_id DESC);
~~~

**Matching query conditions**:

~~~sql
SELECT created_at, order_id, status, total
FROM commerce.orders_by_customer_month
WHERE tenant_id = :tenant
  AND customer_id = :customer
  AND month_bucket = :month;
~~~

Java:

~~~java
PreparedStatement customerOrders = session.prepare(
    "SELECT created_at, order_id, status, total "
  + "FROM commerce.orders_by_customer_month "
  + "WHERE tenant_id = :tenant "
  + "AND customer_id = :customer "
  + "AND month_bucket = :month");

BoundStatement request = customerOrders.bind()
    .setString("tenant", tenantId)
    .setUuid("customer", customerId)
    .setString("month", "2026-11")
    .setPageSize(50)
    .setIdempotent(true);
~~~

Here the query knows the **full partition key**. The driver can use prepared metadata to compute the routing key. However, data must be **written and maintained** in this table on new orders/status updates; Cassandra does not automatically JOIN or synchronize `orders_by_id` with `orders_by_customer_month` merely because both share `order_id`.

### 14.1. Do Not Confuse a Prepared Query with an Instantaneously Consistent View

If one write updates `orders_by_id` first and a second write updates `orders_by_customer_month` later, the interval between them can yield **two different states**:

~~~text
orders_by_id:             order-91 = PAID
orders_by_customer_month: order-91 = NEW
~~~

One `PreparedStatement` per table does not turn two tables into an atomic update. You must design **final decision authority**, event replay, checkpoints, idempotency, read freshness, and reconciliation. If MongoDB is the source of truth for Orders and Cassandra is only a read model, accept projection lag per SLO and do not return 404 merely because Cassandra lacks the record yet.

### 14.2. Bucketing/Splitting Partitions Is Not an Optional Detail

If partitioning only by `customer_id` in a table storing millions of orders for a large customer, the partition can grow wide or hot. `month_bucket` and similar splits bound partitions over time, yet queries must know the bucket and may even have to fan out across a few months under a specific policy.

Using prepared statements **does not** eliminate hot partitions or replace capacity modeling. Inspect partition size/traffic distribution, row sizes, tombstones, compaction, and read/write latency.

## 15. Security and Validation at the Java–CQL Boundary

Binding values prevents **input interpolation** into CQL and encodes types properly, yet is not enough to protect the application.

### 15.1. Tenant Isolation

An API:

~~~text
GET /tenants/shop-a/orders/<UUID>
Authorization: Bearer ...
~~~

must verify the actor is authorized for `shop-a`. If Java takes `tenantId` from the URL without authorization checks, a prepared query will happily return another tenant's data completely validly from Cassandra's perspective.

The service must authenticate the tenant, then bind the tenant into the partition key:

~~~java
BoundStatement query = selectById.bind(
    authorizedTenantId, validatedOrderId);
~~~

Do not let clients pick arbitrary keyspace/table names. CQL bind markers are for **values**, not binding identifiers; if querying a table by feature/tenant is needed, use a server-controlled allowlist mapping and test access permissions.

### 15.2. Validating UUID, Size, and Semantic Types

Example parsing a path UUID:

~~~java
UUID orderId;
try {
    orderId = UUID.fromString(orderIdText);
} catch (IllegalArgumentException invalid) {
    // HTTP 400: syntactically invalid ID.
    throw invalid;
}
~~~

`UUID.fromString` succeeding **does not prove the order exists** or that the actor has permission. Do not generate a new UUID when the string is malformed; doing so turns a bad request into a random lookup.

Before binding, validate:

- IDs/tenants/currencies/enums are valid and length-bounded.
- `BigDecimal` has scale, rounding, and value bounds matching the contract.
- `Instant` is not turned into a local-time string missing a timezone.
- Collection/UDT payloads have size bounds; do not create partitions holding unbounded items/events.
- TTLs and timestamps supplied to write commands do not come from arbitrary client input when affecting retention or last-write-wins conflicts.

### 15.3. Do Not Log CQL and PII Unboundedly

Metrics are useful by **statement name/query shape** and coordinator/datacenter, whereas logging every `tenantId`/`orderId`/payload can leak data or inflate cardinality. Only retain correlation/operation IDs when appropriate and restrict log access. Full Cassandra tracing has overhead; do not enable it unconditionally for every production request.

## 16. Mapping Rows: Explicit Nullability, Types, and Timestamps

With a specific SELECT:

~~~sql
SELECT tenant_id, order_id, customer_id, status, total,
       updated_at, version
FROM commerce.orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Java DTO:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

record OrderView(
    String tenantId,
    UUID orderId,
    UUID customerId,
    String status,
    BigDecimal total,
    Instant updatedAt,
    Long version
) {}
~~~

Mapper:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;

OrderView mapOrder(Row row) {
    return new OrderView(
        row.getString("tenant_id"),
        row.getUuid("order_id"),
        row.isNull("customer_id")
            ? null : row.getUuid("customer_id"),
        row.getString("status"),
        row.getBigDecimal("total"),
        row.getInstant("updated_at"),
        row.isNull("version")
            ? null : row.getLong("version")
    );
}
~~~

`row.getLong("version")` returns primitive `long`, so representing a nullable version requires checking `isNull` first. If the domain specifies version/status as mandatory, the mapper should **report an invalid data error** rather than silently returning `null` to the service as if it were a valid order.

### 16.1. CQL Timestamp vs "True Time"

Cassandra `timestamp` stores an instant, and Java Driver uses `Instant` as the matching default mapping. However:

- `Instant.now()` reads the JVM clock, and application nodes can drift.
- Cassandra write timestamps are used in write conflict resolution; this does not mean `updated_at` is a reliable version/CAS token.
- For business events, use an event ID/sequence or appropriate conditional state transition; do not just compare two time strings.
- Daily/monthly query windows must define the timezone used to compute buckets; `2026-11` in UTC vs local time can have different boundaries.

### 16.2. Missing Row Differs from Null Column

When `resultSet.one() == null`, the query returned no row. When a row exists yet column `total` is null, that is a **data state that must be handled**. If order amount is mandatory, a null should be caught by schema validation/application invariants; do not substitute `BigDecimal.ZERO` if zero carries a different business meaning.

## 17. Avoid "SELECT *" in Prepared Queries Under Schema Changes

The following is easy to write:

~~~java
PreparedStatement p = session.prepare(
    "SELECT * FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");
~~~

However, prepared statements have **cached result metadata**. When adding/removing/modifying columns, older Cassandra/protocol versions can run into stale metadata or incompatible mappings. In newer server/protocol versions metadata updates are improved, yet to keep the API stable, **listing the columns required by the application's DTO** remains good practice:

~~~java
PreparedStatement p = session.prepare(
    "SELECT status, total, updated_at, version "
  + "FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");
~~~

This also bounds bytes read/decoded and makes the contract between schema and Java explicit. After migrations, run **round-trip tests** with both pre- and post-schema-change data. Adding a new non-null business field where old records lack it means a prepared query succeeding does not guarantee the mapper handles old data properly.

### 17.1. Schema Changes Affect Both Simple and Prepared Queries

A prepared query may need **re-preparing** due to server restarts/metadata changes; a `SimpleStatement` query without prepare can still fail if columns/tables changed. Plan with expand–migrate–contract:

1. Add compatible new schema.
2. Deploy code reading both old and new data using explicit column selection.
3. Backfill/migrate data with checkpoints and idempotency.
4. Switch writers/readers to the new schema.
5. Drop old columns/tables only when no instance depends on them and restores are verified.

Do not dynamically alter CQL text with schema variants without bounds, as it increases prepared-query cache cardinality and complicates debugging version compatibility.

## 18. Common Errors and Java-Layer Classification

Calling `session.execute(...)` can return a valid result, no row, or throw an exception. For writes, some exceptions occur **after part or all of the operation has already been applied**. Therefore, an adapter should not collapse all errors into a Boolean or `Optional.empty()`.

| Situation | Java/Driver Manifestation | Meaning and Response |
| --- | --- | --- |
| Key lookup succeeds, no row | `ResultSet.one()==null` | NotFound within queried partition and consistency |
| CQL syntax/schema error | `InvalidQueryException` or equivalent server error | Fix CQL/schema; do not retry infinitely |
| Bound Java type mismatch | Codec/type conversion error or invalid values | Fix mapper/validation; do not return 404 |
| Coordinator unavailable / insufficient replicas | `UnavailableException` or related cluster error | Consistency not met; bounded retry and alert |
| Read timeout | `ReadTimeoutException` or driver timeout | Read not confirmed; do not infer row absent |
| Write timeout | `WriteTimeoutException` or request timeout | Mutation **may have applied**; reconcile before replay |
| Node/driver loses connection path | Connection/`AllNodesFailedException` | Classify as infrastructure error; monitor topology |
| LWT returns `[applied]=false` | A result row, **not necessarily an exception** | Condition not met; re-read/check business rules |
| Cassandra write succeeds yet other projection lags | Read model returns stale data | Read authoritative source or surface lag per SLO |
| Schema change/different metadata | Decode error or missing field | Check migration/schema; do not fix via retries |

Exact exception class names depend on driver version, sync/async execution path, and error wrapping. For example, `CompletionStage` may complete exceptionally and the caller receives a wrapper; unwrap/preserve the cause per API rather than checking only exception message strings.

### 18.1. Do Not Catch All Exceptions and Return Empty

~~~java
// Anti-pattern:
try {
    Row row = session.execute(bound).one();
    return row == null ? Optional.empty() : Optional.of(mapOrder(row));
} catch (Exception ignored) {
    return Optional.empty(); // Wrong: timeout disguised as NotFound.
}
~~~

Replace with an explicit interface:

~~~java
sealed interface LookupResult<T>
    permits LookupResult.Found, LookupResult.NotFound {
    record Found<T>(T value) implements LookupResult<T> {}
    record NotFound<T>() implements LookupResult<T> {}
}

LookupResult<OrderView> lookup(
        CqlSession session,
        PreparedStatement prepared,
        String tenantId,
        UUID orderId) {
    Row row = session.execute(
        prepared.bind(tenantId, orderId).setIdempotent(true)
    ).one();
    return row == null
        ? new LookupResult.NotFound<>()
        : new LookupResult.Found<>(mapOrder(row));
}
~~~

Driver exceptions are **not swallowed** here. The API layer can classify timeouts/unavailable into service errors or controlled fallbacks, while `NotFound` only occurs after a validly completed query.

### 18.2. Observing Coordinators and Retries

In the driver, `ResultSet.getExecutionInfo()` and supported metrics/telemetry provide information on coordinators, retries, warnings, paging state, or tracing within the API version's scope. For async, the corresponding info sits on `AsyncResultSet`/execution info for that execution.

Important metrics:

- Request latency p50/p95/p99 by **query shape**, avoiding labels by order ID.
- Timeouts/unavailable by DC/coordinator/consistency level.
- Retry count and speculative executions (when enabled), especially evaluating idempotence for writes.
- Prepared cache size, prepare/reprepare/unprepared events.
- Connection/pool saturation and in-flight request count.
- Rows/bytes/pages and number of partitions touched for large read paths.
- LWT contention, rejection, and percent applied.
- Replica health, compaction/tombstones/repair, and write durability on the Cassandra server side.

These names are **observability suggestions**, not immutable standard metric names across every driver version. Do not log PII, credentials, sensitive CQL bind values, or raw paging state into general logs.

### 18.3. Versioned Updates Must Not Rely on Last-Write-Wins Assumptions

Cassandra uses timestamps and reconciliation across replicas for regular writes. If two Java clients concurrently run `UPDATE status = ?` on the same key, observing only **the order responses arrive in Java** is not enough to know the final state under timestamp rules. When invariants require "transition from NEW to PAID only if not CANCELLED", use **LWT/conditional writes** or an appropriate decision source; do not roll your own CAS by doing `SELECT` followed by `UPDATE` without `IF`.

## 19. Testing All Three Statement Types Against Real Cassandra

A unit test using a mocked `CqlSession` can verify builders and mapping, yet **cannot prove** CQL grammar, prepared types, replica routing, timeout semantics, or LWT concurrency. You need integration tests against a chosen Cassandra server (e.g., container/test cluster), and fault tests in production-like topology when verifying consistency.

### 19.1. Required Test Matrix

| Test | Setup | Assertion |
| --- | --- | --- |
| One-off simple query | `system.local` or test table | Statement executes and row types match |
| Simple with markers | Bind text + UUID | No quoting errors; right partition |
| Prepared reuse | One `PreparedStatement`, multiple order IDs | No cross-request value mix-up |
| Named vs positional | Same query, both binding styles | Returns same record when types match |
| Immutable setter | Call setter without reassigning vs reassigning | Test catches ignored options/values |
| Numeric/decimal mapping | BigDecimal and Long | Round-trip preserves exact scale/range |
| Null vs UNSET | Update nullable column in test table | UNSET preserves old value; NULL clears/creates tombstone per semantics |
| Missing row vs null column | Missing key; key with nullable status | Both states distinguished |
| Full vs missing partition key | Valid/full-key query and invalid query | Missing-key query not "fixed" via ALLOW FILTERING |
| Large paged query | Create many events in a bounded partition | Page size not mistaken for total limit |
| Async paging | Call `currentPage`/`fetchNextPage` | No skipped/duplicate rows when data is static |
| Concurrent LWT | Multiple clients `IF NOT EXISTS` on same key | One winner per condition; others do not falsely claim success |
| LWT status + version | Two writers with same old version | Only one transition wins within scope |
| Timeout after write send | Fault injection on response | No blind retry of non-idempotent mutation |
| Schema migration | Add column or new converter type | Prepared result metadata/mapper does not misread |
| Cluster/DC failover | Kill/partition test per topology | Measure actual latency, availability, and data read/written |

Do not run fault injection in production outside approved procedures. Never run `DROP KEYSPACE` or delete data outside an isolated test keyspace.

### 19.2. Example Two Requests with `IF NOT EXISTS`

This test snippet assumes an existing `PreparedStatement createOnce` as in the LWT section, an isolated test keyspace, and the same non-existent `tenantId` and `orderId`:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

int clients = 12;
ExecutorService pool = Executors.newFixedThreadPool(clients);
CountDownLatch start = new CountDownLatch(1);
List<Future<Boolean>> results = new ArrayList<>();

try {
    for (int i = 0; i < clients; i++) {
        results.add(pool.submit(() -> {
            start.await();
            var b = createOnce.bind(
                    tenantId, orderId, UUID.randomUUID(), "NEW",
                    new BigDecimal("125000.00"), Instant.now(), 1L)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

            Row row = session.execute(b).one();
            return row != null && row.getBoolean("[applied]");
        }));
    }

    start.countDown();
    int winners = 0;
    for (Future<Boolean> result : results) {
        if (result.get()) winners++;
    }
    if (winners != 1) {
        throw new AssertionError("Expected exactly one LWT winner");
    }
} finally {
    pool.shutdown();
}
~~~

With a non-existent key and a healthy cluster in a fault-free test, only **one** conditional insert is applied. Note: each client is binding a different `customer_id`, so `[applied]=false` is **not** proof that all requests are equivalent retries of the same business operation. Idempotency requires a reliable `operationId`/payload hash and re-reading the winner for comparison.

If fault injection causes a request to receive no response, **do not** assert it did not win. Look up the actual decision by key and reconcile with the operation ID. If a test only asserts that the sum of `true` replies equals 1 when timeouts occur, the test has not sufficiently proven the invariant.

### 19.3. Testing Read-After-Write and Consistency Level

Experiment:

1. Create a new row under a unique key and write with the chosen write consistency.
2. Read immediately afterward with the chosen read consistency, on a different node/coordinator if the environment permits.
3. Introduce delay to one replica in **staging**; measure when stale data or timeout errors appear.
4. Repeat with read/write `LOCAL_QUORUM` and explicitly report RF/DC/failure model.
5. Record **what was actually observed**; do not conclude from a few runs that it is always linearizable in every case.

Distinguish **commands ACKed per consistency level** from **commands durable on disk**, and from **survivability after losing an entire region**. Java Driver `setConsistencyLevel` does not automatically enable backups/repair.

### 19.4. Testing Schema Changes While App Uses Prepared Statements

A verification plan:

~~~text
V1: service prepares SELECT status, total FROM table...
        |
        v
Migration adds new column with default/business contract
        |
        v
V1 and V2 run concurrently during rollout
        |
        v
V2 reads new column with nullable/backfill logic
        |
        v
Reconcile old/new data, evaluate prepared metadata
        |
        v
Only when stable retire V1 read/write paths
~~~

Do not rely on `SELECT *` and positional `Row.getObject(index)` by default to handle all schema changes. Read by column name/contracted DTO and test before, during, and after migration.

## 20. Applied Exercise: Order API Using All Three Statement Types

A Java service receives Order data from an authoritative source and stores it in Cassandra for the following access patterns:

~~~text
GET  /orders/{orderId}
GET  /customers/{customerId}/orders?month=2026-11
GET  /orders/{orderId}/events
POST /orders/{orderId}/confirm
~~~

Implementation requirements:

1. **Design tables** `orders_by_id`, `orders_by_customer_month`, and `order_events_by_order` with query-aligned partition/clustering keys. Specify partition size limits, TTL, and bucketing strategy.
2. Write a `SimpleStatement` to check a config/row in the test environment, then move repeated ID lookups to `PreparedStatement`. Explain `PREPARE/EXECUTE` metadata and when simple is more sensible.
3. In an `OrderDao`, prepare queries in the constructor, keep `PreparedStatement`, and create a **new `BoundStatement` per request**. Test 100 concurrent requests, proving no tenant/UUID cross-contamination.
4. Compare `bind(tenantId, orderId)` with `setString("tenant", ...)`/`setUuid("oid", ...)`. Try swapping two Strings of the same type in another query to verify hard-to-spot bugs.
5. Write `Row -> OrderView` mapping distinguishing **missing row** from **row with nullable fields**, checking `BigDecimal` and `Instant` round-trip.
6. Create an `UPDATE` with an optional column; test `setToNull` and `unset`, comparing post-query values and tombstone behavior as supported by the server.
7. Choose execution profiles for reads/writes: consistency, timeout, idempotence. Explain why this **is not** a policy guaranteeing RPO=0.
8. Write `INSERT ... IF NOT EXISTS` and `UPDATE ... IF status=? AND version=?`, read `[applied]`, and test multiple competing threads.
9. Design `operationId` and a handling flow when a request times out **after Cassandra may have applied the write**. Do not use `setIdempotent(true)` to legitimize counter increments.
10. Add paging for events (sync and async) with `setPageSize(100)`, bound total rows, protect HTTP cursor paging state, and verify no duplicates/omissions on a static dataset.
11. Practice a schema migration with V1/V2 running concurrently; explain the benefit of explicit column lists over `SELECT *` in prepared queries.
12. Benchmark repeated reads comparing `SimpleStatement` vs `BoundStatement` after warmup, observing query latency/p95 and driver request metrics; do not judge from a single small run.
13. Simulate Cassandra read model lag after MongoDB Order confirmation; classify API responses by authoritative source and allowed lag.
14. Write tests for unavailable/timeout/schema mismatch and verify **no error is turned into `Optional.empty()`**.

A strong solution clearly presents **query shapes, partition keys, bound types, consistency policy, statement lifecycle, and outcome classification**. Code that merely runs is insufficient if write timeouts return NotFound, updates accidentally create unintended rows, or async paging silently fetches unboundedly.

## 21. Principles to Remember

**`SimpleStatement`** sends CQL directly and fits rarely repeated queries. **`PreparedStatement`** represents a prepared CQL shape with metadata about bind types, result columns, and partition keys, kept long-lived for reuse. **`BoundStatement`** is the value-bound version of a specific request and can be submitted to `CqlSession.execute` or `executeAsync`.

In Java Driver 4.x, **statements are immutable**: every setter must be **reassigned** or constructed via a builder. Use typed bindings such as `UUID`/`BigDecimal`/`Instant` instead of string concatenation; distinguish **UNSET** from **null/tombstones**; understand `setPageSize` only controls network pages, not total row limits.

Correctness still resides in **the data model and invariants**: complete partition keys, suitable consistency levels, LWT when CAS is required, idempotency on retries, recovery on write timeouts, and clear decision authority when MongoDB, Redis, Cassandra, and Neo4j participate together. **Preparing does not cure a poorly modeled query, and an ACKed write does not mean the entire workflow committed atomically.**

### Official Technical References for Version Verification

- [Apache Cassandra Java Driver 4.x — Statement overview](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/).
- [Apache Cassandra Java Driver 4.x — Simple statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/simple/).
- [Apache Cassandra Java Driver 4.x — Prepared/bound statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/).
- [Apache Cassandra Java Driver 4.x — Idempotence](https://apache.github.io/cassandra-java-driver/4.19.0/core/idempotence/).
- [Apache Cassandra Java Driver 4.x — Paging](https://apache.github.io/cassandra-java-driver/4.19.0/core/paging/).
- [Apache Cassandra Java Driver 4.x — Async programming](https://apache.github.io/cassandra-java-driver/4.19.0/core/async/).
- [Apache Cassandra Java Driver 4.x — Driver performance](https://apache.github.io/cassandra-java-driver/4.19.0/core/performance/).
- [Apache Cassandra — CQL reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html).
