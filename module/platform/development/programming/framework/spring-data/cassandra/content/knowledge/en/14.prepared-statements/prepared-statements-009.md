# Token-Aware Routing and When the Driver Has Complete Key Information

In Apache Cassandra, a partition is distributed to replicas according to **the partition key's token**. When a Java application uses a **prepared statement**, the Cassandra Java Driver can compute the *routing key* from bound values and use cluster metadata to **prefer a node holding a replica of that partition** as the coordinator. This mechanism is commonly called **token-aware routing**.

However, `PreparedStatement` is not a "magic switch" guaranteeing every query always goes straight to the right replica. The driver must know the **keyspace, table, positions of partition key components in bound parameters, valid values, and topology**. When any of those are missing, or preferred nodes are unavailable, the driver falls back to its load-balancing policy's query plan. The query can still succeed, yet it incurs an extra forwarding hop from coordinator to replica, increasing network hops and affecting latency.

This lesson belongs to the **Prepared statement** chapter of the `SPRING_DATA_CASSANDRA` module. It focuses on routing logic in **Java Driver 4.x**, CQL and Java examples, integration with repositories, `CassandraTemplate`/`CqlTemplate`, consistency levels, paging, and performance governance. Cross-check APIs against the exact versions of Spring Boot, Spring Data Cassandra, Java Driver, and Cassandra you are running.

## 1. Partition key, token, and coordinator: three distinct concepts

Suppose a table models the query "list orders for one customer in one month":

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    placed_at timestamp,
    order_id uuid,
    state text,
    total_minor bigint,
    PRIMARY KEY ((customer_id, bucket_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (
    placed_at DESC,
    order_id DESC
);
```

Here:

- **Partition key:** the pair `(customer_id, bucket_month)`.
- **Clustering columns:** `placed_at` and `order_id`, defining row order and uniqueness **within the partition**.
- **Token:** the partitioner's output applied to the byte encoding of the **entire partition key**. With the common `Murmur3Partitioner`, a token is a signed integer, not a row's timestamp or UUID.
- **Replica:** nodes storing the partition's data according to replication strategy, RF, and topology.
- **Coordinator:** the node receiving the statement from the driver, coordinating operations with replicas, and assembling the response per consistency level.

**Tokens are computed from the partition key, not the full primary key.** Two orders for the same `customer_id` and `bucket_month` with different `placed_at` or `order_id` still belong to the same partition and therefore share the same token.

With a composite partition key, the correct token cannot be computed from `customer_id` alone: `bucket_month` is also required. Hashing a string `customer_id + bucket_month` with an arbitrary application function is not equivalent to Cassandra's partitioner; the driver uses CQL encoding and metadata.

### Query routing flow

```mermaid
flowchart LR
    A["Java Application"] --> B["PreparedStatement + bound values"]
    B --> C["Java Driver"]
    C --> D{"Can routing key be determined?"}
    D -->|Yes| E["Compute token + read token map"]
    E --> F["Prefer matching replica in query plan"]
    D -->|No| G["Pick node via load-balancing policy"]
    F --> H["Coordinator"]
    G --> H
    H --> I["Replicas process per RF/CL"]
    I --> A
```

The driver **does not send a query directly to every replica in place of a coordinator**. It picks the first node in its routing plan; that node acts as coordinator. When that coordinator is itself a replica for the partition, it can handle part of the work locally and reduce network hops compared to a non-replica coordinator. Still, the coordinator must contact other replicas whenever the consistency level demands it.

## 2. What token-aware routing does and does not help with

Token-aware routing is designed to reduce unnecessary forwarding hops and distribute queries naturally by partition token.

| When the driver has a routing key | When the driver lacks a routing key |
|---|---|
| Can consult the token map to identify the partition's replica set | Cannot infer replicas for a specific partition from the statement |
| Load-balancing policy can prioritize eligible replicas | Uses eligible nodes per fallback load-balancing policy |
| Reduces chances the coordinator must forward to replicas on other nodes | Selected coordinator may not be a replica, requiring forwarding |
| Still subject to DC, node state, connections, retries, and CL | Query can still succeed if CQL is valid and cluster has healthy replicas |

**Not a guarantee:** "Prepared statements always hit an exact replica directly." The routing plan depends on node availability, local datacenter, current metadata, load-balancing policy, connection state, schema metadata, and retry behavior. Specific drivers/versions may also prioritize replicas differently.

It is also **not data consistency**. Token-aware routing governs **coordinator selection**; `LOCAL_ONE`, `LOCAL_QUORUM`, and `ALL` govern **how many/which replicas must acknowledge**. Picking a nearby coordinator does not raise CL or keep multi-table business projections synchronized.

## 3. What information does the Java Driver need?

Preparing a query only gives the driver an **opportunity** to obtain metadata. To determine a routing key, all of the following are required:

| Condition | Why it matters | Common failure scenarios |
|---|---|---|
| **Keyspace and table identified** | Token maps and replica placement depend on keyspace/table metadata | Statement lacks clear table/keyspace context |
| **Driver knows partition-key bind variables** | Must know which parameters correspond to each partition key component | Server did not return or driver could not infer routing metadata for the CQL template |
| **All partition key components have values** | Composite keys need every part to build the routing key | Binding `customer_id` while omitting `bucket_month` |
| **Values encoded with matching codecs** | Routing key is computed from CQL-typed byte representations | Wrong bound type or missing codec for custom type |
| **Usable token map / topology** | Must know which nodes are replicas for that token in the keyspace | Stale metadata, nodes joining/leaving, or incomplete topology |
| **Load-balancing policy supports and permits the node** | Token awareness is one factor in the query plan | Replica is outside allowed DC, down, or disconnected |

In Java Driver 4.x, when preparing Cassandra-supported CQL statements, **prepared statement metadata** can include the bind marker indices corresponding to the partition key. The driver combines that metadata with values in `BoundStatement` to determine the routing key. Never assume **every** prepared statement returns full routing metadata; complex/dynamic commands or queries not targeting a single partition may not yield the routing path you expect.

### Composite keys require both values

For `orders_by_customer_month`:

```sql
-- Full partition key; eligible for computing a routing key.
SELECT order_id, placed_at, state
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
LIMIT 20;
```

A query containing only:

```sql
-- Missing full composite partition key.
SELECT order_id, placed_at, state
FROM orders_by_customer_month
WHERE customer_id = ?
LIMIT 20;
```

no longer identifies a single partition. Cassandra may reject the second query without a dedicated query mechanism; even if filtering were allowed, the driver would have no single routing key for the target partition. **Never use `ALLOW FILTERING` to compensate for a missing partition key component** on critical read paths.

### Bound values must be usable

A `null` or `UNSET` value is not a valid value for identifying a partition key in standard mutations. For statements requiring `customer_id` and `bucket_month`, validate inputs before calling the driver. Generating `UUID.randomUUID()` or a new date/month bucket on every retry also shifts the request to a **different partition**, causing business bugs independent of token-aware routing.

## 4. PreparedStatement, BoundStatement, and routing keys

In Java Driver 4.x, the typical flow is:

1. **Prepare** the CQL template once per session/keyspace/schema.
2. Cassandra validates/parses CQL and returns bind marker metadata.
3. The driver retains `PreparedStatement` for reuse.
4. Each request builds a `BoundStatement` with **its own parameter values**.
5. The driver computes the routing key/token if sufficient metadata exists, then selects a coordinator per the query plan.

```mermaid
sequenceDiagram
    participant App as Application
    participant Driver as Java Driver
    participant Node as Cassandra Coordinator
    App->>Driver: session.prepare(CQL)
    Driver->>Node: PREPARE
    Node-->>Driver: Prepared ID + variable metadata
    Driver-->>App: PreparedStatement
    App->>Driver: prepared.bind(customer, month)
    Driver->>Driver: Resolve routing key / token (if possible)
    Driver->>Node: EXECUTE with bound values
    Node-->>Driver: Rows according to CL
    Driver-->>App: ResultSet
```

These steps illustrate logical flow and do not mean the driver executes every network step exactly once: caching and re-preparation exist on nodes, and connections evolve over the runtime lifecycle.

**`PreparedStatement`** is typically shared across requests; **`BoundStatement`** carries values for one call. Never concatenate user data into CQL strings per request to mimic prepared statements. That introduces CQL injection risks, generates needless statement variants, and prevents reuse.

## 5. Java example: querying with full keys so the driver can route

Assume keyspace `shop` already contains the table from section 1. Java Driver 4.x example:

```java
import java.net.InetSocketAddress;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("dc1")
        .withKeyspace("shop")
        .build()) {

    PreparedStatement findByCustomerMonth = session.prepare(
        "SELECT order_id, placed_at, state, total_minor " +
        "FROM shop.orders_by_customer_month " +
        "WHERE customer_id = ? AND bucket_month = ? LIMIT ?"
    );

    UUID customerId = UUID.fromString(
        "11111111-1111-1111-1111-111111111111"
    );
    LocalDate month = LocalDate.of(2026, 11, 1);

    BoundStatement statement = findByCustomerMonth.bind(
        customerId, month, 20
    );

    ResultSet rows = session.execute(statement);

    rows.forEach(row -> {
        UUID id = row.getUuid("order_id");
        System.out.println(id);
    });
}
```

This snippet is solely for syntax illustration; it requires a running Cassandra cluster, keyspace `shop`, and the exact schema to execute. `?` is a positional bind marker. `customerId` and `month` are encoded as CQL `uuid` and `date`. `LIMIT` is also bound to avoid concatenating client-supplied integers directly into CQL.

With both partition key parameters populated and complete metadata, the driver can compute the routing key. **Read correctness does not depend on the client knowing replica addresses**: the application simply sends the query and the driver/cluster handles topology.

In Spring Boot, **never create a session with try-with-resources per request**. Inject the lifecycle-managed `CqlSession`, prepare/cache frequently used CQL templates, and retain `PreparedStatement` as a reusable dependency.

### Prepare once, bind many times

```java
public final class CustomerMonthReader {
    private final CqlSession session;
    private final PreparedStatement prepared;

    public CustomerMonthReader(CqlSession session) {
        this.session = session;
        this.prepared = session.prepare(
            "SELECT order_id, placed_at, state, total_minor " +
            "FROM shop.orders_by_customer_month " +
            "WHERE customer_id = ? AND bucket_month = ? LIMIT ?"
        );
    }

    public ResultSet read(UUID customerId, LocalDate month, int maxRows) {
        if (customerId == null || month == null) {
            throw new IllegalArgumentException(
                "Both partition-key components are required");
        }
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException("maxRows must be 1..100");
        }

        BoundStatement bound = prepared.bind(customerId, month, maxRows);
        return session.execute(bound);
    }
}
```

This class uses the Java Driver, `UUID`, and `LocalDate` imports from the previous example; in real source organization, add imports, bean lifecycle wiring, and `ResultSet` handling as needed. `ResultSet` can fetch additional pages during iteration: avoid materializing huge lists for long queries.

If schema/metadata changes during deployment, the driver may need to refresh metadata or **re-prepare** statements on nodes; never cache a `PreparedStatement` indefinitely across schema changes without a verification plan.

## 6. What counts as "complete key information" for INSERT, UPDATE, and DELETE?

Routing capability is not limited to `SELECT`. Mutations carrying complete partition-key values can also be routed by token when the driver has appropriate metadata.

### INSERT with a composite key

```sql
INSERT INTO shop.orders_by_customer_month (
    customer_id, bucket_month, placed_at, order_id, state, total_minor
) VALUES (?, ?, ?, ?, ?, ?);
```

Once the statement is prepared and both `customer_id` and `bucket_month` are bound, the driver has enough values to identify the partition. `placed_at` and `order_id` distinguish rows inside the partition, but **do not alter the token**.

### UPDATE must identify the row to update

```sql
UPDATE shop.orders_by_customer_month
SET state = ?
WHERE customer_id = ?
  AND bucket_month = ?
  AND placed_at = ?
  AND order_id = ?;
```

The partition key bind markers sit in `WHERE`; the server/driver identifies them from prepared metadata. The first markers in CQL do not have to be the partition key: here `state` precedes `customer_id`. **Never guess key positions by parameter index order**; let prepared statement metadata identify which markers belong to the partition key.

### DELETE with full keys

```sql
DELETE FROM shop.orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
  AND placed_at = ?
  AND order_id = ?;
```

`DELETE` here targets a single row. In Cassandra, deletes generate tombstones; good routing does not eliminate tombstone and compaction costs.

### Querying one partition across a range of clustering rows

```sql
SELECT order_id, placed_at
FROM shop.orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
  AND placed_at >= ?
  AND placed_at < ?;
```

Both partition key components remain fixed, so a range filter on clustering column `placed_at` **does not prevent partition token resolution**. This range filter differs from `WHERE token(customer_id, bucket_month) > ?` used for token-range scans (analyzed in section 9).

## 7. Cases where the Driver cannot determine a reliable routing key

| CQL pattern | Routing issue | How to handle |
|---|---|---|
| `SELECT` with full partition key and valid bound values | Can compute routing key when metadata is complete | Keep prepared statement and bind properly |
| `SELECT` with only part of a composite partition key | Does not identify one partition | Revise requirement or design another read table |
| `SELECT` filtering regular columns via `ALLOW FILTERING` | May scan multiple partitions | Do not treat token-aware routing as a fix |
| `WHERE customer_id IN (?, ?, ?)` across partitions | Involves multiple routing keys; cannot assume a single token | Split into per-partition queries if optimization/control is needed |
| `SELECT` by token range | Specifies a token range, not a known partition key | Use controlled scan/token-range mechanisms |
| Dynamic CQL changing table/keyspace or structure | Prepared metadata/cache for one template no longer applies | Use stable templates, prepared per valid schema |
| Java type lacking a matching codec | Cannot encode bound value into valid CQL type | Fix mapping/converter or register codec |
| `SimpleStatement` without explicit routing key/token | Cannot assume prepared-statement bind metadata | Use prepared statements or appropriate explicit routing APIs |
| Batch containing mutations across multiple partitions | No single routing key represents all mutations | Avoid multi-partition batches just for throughput |

A key distinction: **Cassandra rejecting a query** and **the driver failing to route token-aware** are two separate issues. A statement can be valid CQL yet lack enough info to pick the optimal coordinator. Conversely, a statement with a valid routing key can still be rejected if its CQL syntax or conditions are invalid.

### Composite partition keys and IN

With a list of many customers, `customer_id IN (...)` typically targets **multiple partitions**; there is no single routing key. Rules for `IN`, `ORDER BY`, and paging across partitions also carry Cassandra version-specific limits. If an app only needs a few customers, issuing separate full-partition-key queries and merging in the application often yields more predictable latency and failure isolation. For very large lists, redesign the query rather than fanning out unboundedly.

## 8. Prepared statements and SimpleStatement are not equivalent

The Java Driver supports multiple statement types. They do not always share the same ability to infer routing keys.

```java
SimpleStatement simple = SimpleStatement.builder(
        "SELECT * FROM shop.orders_by_customer_month " +
        "WHERE customer_id = ? AND bucket_month = ?")
    .addPositionalValues(customerId, month)
    .build();
```

This snippet uses positional values, but it is **not a `PreparedStatement`**. Depending on the driver, a simple statement may lack exact variable metadata identifying partition key components for automatic routing-key calculation. When stable routing is needed on hot query paths, prepare a **`PreparedStatement`** and bind values.

The driver also offers APIs to set an **explicit routing key or routing token** on statements in special scenarios. This is a low-level option only suited when the application knows exact partition-key encoding or target tokens and understands keyspace coupling. **Manually hashing UUIDs or concatenating strings to build routing keys is error-prone**; a wrong routing hint steers the driver to a suboptimal coordinator without changing actual data partitioning.

Comparison:

| Aspect | `PreparedStatement + BoundStatement` | `SimpleStatement` |
|---|---|---|
| Server parse/prepare | Prepares template, reused via driver/server mechanisms | Executes as simple statement |
| Bind markers and metadata | Has variable metadata from preparation | Lacks the same prepared metadata contract |
| Automatic token awareness | Can compute from complete bound partition key + metadata | Do not assume by default; may need explicit routing hint |
| CQL template reuse | Strong fit for hot paths | Suitable for simple or infrequent operations |
| User data handling | Binds values instead of concatenating | Also offers positional-value APIs, though not prepared |
| Coordinator selection | Still governed by load-balancing query plan | Still governed by load-balancing query plan |

**Do not call `prepare()` on every request.** The driver has caching, yet unnecessary checks and prepare-storm risks remain if an app generates countless distinct CQL variants. Keep query templates stable and prepare once as appropriate, or maintain a bounded cache.

## 9. Token-aware routing is not querying the token() function

CQL allows the `token()` function in certain contexts to select a **token range**, such as analytics jobs, migrations, or coordinated scans:

```sql
-- Illustrates a token-range query, not a point lookup.
SELECT customer_id, bucket_month, placed_at, order_id
FROM shop.orders_by_customer_month
WHERE token(customer_id, bucket_month) > ?
  AND token(customer_id, bucket_month) <= ?;
```

These two parameters are **token boundaries**, not `customer_id` and `bucket_month` values of a single partition. The query can span many partitions, so no single routing key represents the entire range.

Distinguish:

- **Token-aware routing:** the driver computes a token from **one statement's partition key** to prefer a coordinator holding a replica.
- **Token-range query:** a CQL statement asking Cassandra to read **a range of tokens**; can span many partitions, with cost proportional to range size.

Never mechanically use `token()` to simulate "OFFSET pagination" in user-facing APIs. Token order does not equal business order such as `placed_at`; user pagination should rely on partition/clustering keys and paging state.

## 10. Replication factor, datacenter, and consistency level

Suppose a cluster has **three nodes in DC `dc1`** and keyspace `shop` uses `NetworkTopologyStrategy` with RF=3.

```sql
CREATE KEYSPACE IF NOT EXISTS shop
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
```

For each partition, Cassandra places replicas according to the replication strategy and token map. A driver configured with `local-datacenter: dc1` prefers nodes matching that DC and routing policy; among eligible nodes, token-aware routing prioritizes replicas.

| CL | Illustrative requirement (RF=3, single DC) | Role of routing |
|---|---|---|
| `LOCAL_ONE` | Requires one local replica to reply | Coordinator being a replica can save a hop |
| `LOCAL_QUORUM` | Requires two of three local replicas | Replica coordinator still coordinates responses from peers |
| `ALL` | Requires all three replicas | Good routing does not reduce required replicas |

These counts assume **RF=3** in that DC. With RF=1, even `LOCAL_QUORUM` requires just one replica. If the preferred node is unavailable, the load-balancing policy picks another node; the query still succeeds if topology/CL can be satisfied, though there is no guarantee the chosen node is a replica for that token.

In multi-datacenter deployments, the driver's `local-datacenter` name and each DC's RF must be configured consistently. Never assume the first contact point defines the application's datacenter. Token-aware routing **does not force** the app to wait on remote DCs if the CL only requires local replicas; nor can it fix an under-replicated RF configuration.

## 11. Combining Spring Data Cassandra with the Java Driver

Spring Data Cassandra commonly exposes three layers:

```text
Business service
  ├─ CassandraRepository      CRUD / derived queries / @Query
  ├─ CassandraOperations      Entity mapping + query APIs
  │     └─ CassandraTemplate
  ├─ CqlOperations            CqlTemplate, RowMapper, raw CQL
  └─ CqlSession               Java Driver, prepared/bound statements
```

Repositories and templates can share **the single `CqlSession` managed by Spring Boot**. However, do not conclude "every Spring Data query is always prepared and token-aware" without checking the actual CQL and your Spring Data/Driver versions. Spring layers may take different execution paths depending on method, mapping, and query API.

### 11.1. Injected CqlSession with retained PreparedStatement

```java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import org.springframework.stereotype.Repository;

@Repository
public class OrderCqlReader {
    private final CqlSession session;
    private final PreparedStatement query;

    public OrderCqlReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare(
            "SELECT order_id, placed_at, state, total_minor " +
            "FROM shop.orders_by_customer_month " +
            "WHERE customer_id = ? AND bucket_month = ? LIMIT 20"
        );
    }

    public int countFetched(UUID customerId, LocalDate bucketMonth) {
        BoundStatement bound = query.bind(customerId, bucketMonth);
        int n = 0;
        for (var ignored : session.execute(bound)) {
            n++;
        }
        return n;
    }
}
```

`countFetched` only counts rows **returned within the query's limit**, not the total rows in the partition. This is a sample DAO; production applications should return DTOs or proper paginated APIs and prepare queries at a lifecycle stage capable of handling connection failures.

This example clearly shows: **CQL supplies the full partition key**, **`PreparedStatement` is reused**, and **`BoundStatement` binds distinct values per call**. In Spring Boot, avoid creating a second session manually, as its metadata, codecs, local DC, or policies may diverge from the session used by other repositories.

### 11.2. CqlTemplate and CassandraTemplate

`CqlTemplate`/`CqlOperations` executes CQL with `RowMapper`; `CassandraTemplate`/`CassandraOperations` provides `@Table`, `@PrimaryKey`, `Query`, and `Criteria` mapping. They run through the driver while leaving routing prerequisites intact:

- Access paths supplying the **full partition key** remain the foundation of query-driven design.
- Only when the underlying driver statement has suitable metadata can the driver compute a routing key.
- **The mapping layer does not conjure a routing key merely because a Java entity has an ID field** if the generated CQL does not match the schema's partition key.
- For hot-path queries, you can deliberately use `CqlSession` and prepared statements to control CQL shape, bindings, and statement options.

For instance, a repository looking up a record by `order_id` fits if the table has **partition key `order_id`**. If the actual table uses `(customer_id, bucket_month)`, calling a "find by order ID" method without both partition key values cannot magically become a valid token-routed lookup. You need a dedicated lookup table or a revised access pattern.

## 12. Paging state, timeouts, and retries

Prepared statements and token-aware routing can combine with paging. Example:

```java
BoundStatement bound = prepared.bind(customerId, bucketMonth, 200)
    .setPageSize(50);
```

In this example:

- `LIMIT 200` (if the CQL includes `LIMIT ?`) sets the **total row cap** of the statement.
- `setPageSize(50)` sets the driver's fetch page size, **not** a total cap of 50.
- Paging state belongs to **the statement, query, and parameters**; never reuse it for a different customer/month or CQL template.

The driver selects coordinators for page requests according to its query plan, while replicas and metadata may change mid-iteration. Token-aware routing does not create a frozen snapshot across pages and does not keep results static during concurrent writes.

**Timeouts are not guaranteed failures:** for `INSERT`/`UPDATE`, the mutation may have applied on replicas before the client timed out. On retry, preserve the primary key and business request ID rather than generating new IDs that cause duplicates. Choose CL, timeout, and retry policies based on idempotency and business risk, never enabling unconditional retries.

When an application must read across multiple month buckets, each bucket is a separate partition; issue dedicated queries and manage per-bucket merging/paging rather than assuming token-aware routing stitches history into one partition.

## 13. Batches and multi-partition queries: understanding routing limits

A logged batch containing mutations to **multiple partitions** does not share a single routing key. The driver chooses a coordinator by its own rules; do not expect batches to boost throughput automatically via token-aware routing.

```sql
BEGIN BATCH
    INSERT INTO shop.orders_by_customer_month (
        customer_id, bucket_month, placed_at, order_id, state, total_minor
    ) VALUES (?, ?, ?, ?, ?, ?);
    INSERT INTO shop.orders_by_customer_month (
        customer_id, bucket_month, placed_at, order_id, state, total_minor
    ) VALUES (?, ?, ?, ?, ?, ?);
APPLY BATCH;
```

If the two `customer_id + bucket_month` pairs differ, multiple replica groups are involved. Logged batches carry overhead and specific atomicity semantics; they **do not turn the whole operation into an isolated multi-partition ACID transaction**. For high-volume writes, evaluate bounded async concurrency, single-partition batching where appropriate, backpressure, and retries instead.

With `IN` over multiple partitions, CQL can return accurate data, yet the driver lacks a single routing key to prefer all replicas simultaneously. When hot paths must read multiple independent partitions, controlled application-level fan-out and merging are often easier to measure and monitor than one overly broad statement.

## 14. Observing whether the driver actually routes as expected

You cannot conclude token-aware routing is active merely by seeing `session.prepare()` in Java code. Verify through a controlled measurement process:

1. **Verify topology:** which nodes are present, which are up, DC/rack layout, and RF/keyspace via Cassandra admin tools.
2. **Verify CQL:** does the prepared query supply the full partition key, targeting one or multiple partitions?
3. **Verify bindings:** no null/unset key components; matching Java/CQL types and codecs.
4. **Verify metadata:** did the driver receive the expected keyspace/schema, token map, and bind-variable metadata from prepare?
5. **Observe coordinator:** use logging/tracing or driver observability in a test environment to see which node handles requests.
6. **Compare fallback cases:** test an equivalent `SimpleStatement` without routing hints, a query missing a key, or a temporarily unavailable node, and observe the difference.
7. **Measure latency:** per-statement p50/p95/p99, network hops if observable, timeouts/retries, and replica/coordinator load.
8. **Avoid over-claiming:** one request landing on a replica does not prove the driver computed a routing key; it could have been picked by chance.

CQL tracing can be enabled in test contexts to inspect coordinator and execution paths, though tracing is expensive and **should not be enabled for all production requests**. Mask sensitive data in bound values before logging.

### Tools to inspect tokens

In `cqlsh`, to inspect the token of a specific partition key:

```sql
SELECT token(customer_id, bucket_month)
FROM shop.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND bucket_month = '2026-11-01'
LIMIT 1;
```

This query returns a token only if a matching row exists; `token()` here is for **observing the Cassandra-side token**, not instructing the driver how to route. If no row exists, you can evaluate `token(...)` expressions where CQL permits for testing values, without turning it into an application read path.

When verifying, cross-check the node receiving the request against the keyspace's token map and replica placement. Never guess replicas from random IPs or compute tokens using Java's `hashCode()`.

## 15. Common errors and troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Prepared query is valid yet still slow | Hot partition, tombstones, CL, network, overloaded replica | Measure partition size, p95/p99, tracing, and node metrics |
| Driver does not pick expected replica | Missing routing metadata, node down, policy/local DC, stale token map | Check statement, keyspace, policy, and topology |
| `SELECT` with `customer_id` fails to run | Missing `bucket_month` in composite key | Supply full partition key or redesign read table |
| `CodecNotFoundException` on bind | Java type cannot map to CQL type | Fix codec/converter and parameter type |
| CQL error binding NULL/UNSET to key | Partition key requires a valid value | Validate inputs before building `BoundStatement` |
| `IN` query across many customers has erratic latency | Multi-partition fan-out; no single routing key | Bound partition set or split queries |
| Still seeing hops despite routing key | Coordinator is not a matching replica, or CL needs extra replicas | Check policy, DC, node health, and CL |
| Queries fail after schema change | Schema agreement/reprepare or mapping mismatch | Inspect metadata, prepared cache, and deploy order |
| Duplicate/missing rows after changing filter while paging | Paging state reused on different query or concurrent writes | Preserve query/bind context; use proper cursors |
| Retries create duplicate rows | App generates new ID/bucket after timeout | Use stable IDs and idempotent retries |

Do not confuse routing issues with data errors: a statement hitting a suboptimal coordinator still returns accurate data, whereas a statement with a perfect routing key can still fail with consistency, timeout, or CQL errors if other requirements aren't met.

## 16. Lab: testing two read paths and a fallback

Run this lab strictly on an isolated test cluster; never intentionally take down production nodes.

### Setup

1. Create keyspace `shop` with an RF suited to your test node count and the `orders_by_customer_month` table from section 1.
2. Initialize `CqlSession` with valid contact points and the `local-datacenter` matching your Cassandra nodes.
3. Insert data for two customers `customerA`, `customerB` and at least two `bucket_month` values.
4. Use **one** `PreparedStatement` `WHERE customer_id = ? AND bucket_month = ?`; bind varying values.
5. Observe returned row counts and coordinator nodes using appropriate tracing/metrics.

### Test cases

| Case | Statement | Expected behavior |
|---|---|---|
| A | Prepared `SELECT` + full `customer_id`, `bucket_month` | Eligible to compute routing key/token and prioritize replicas |
| B | Prepared `SELECT` for another customer/month | Token may differ; query plan may prefer different replicas |
| C | Equivalent `SimpleStatement` without routing hint | Should not be assumed to have prepared partition-key metadata |
| D | Prepared `SELECT` with only `customer_id` | Does not identify a single partition; may be rejected by Cassandra |
| E | Prepared `INSERT` with full composite partition key | Eligible for token routing if metadata is complete |
| F | One replica node temporarily unavailable **in lab** | Driver can fall back to another valid node; success depends on RF/CL |

**Observe carefully:** with **RF=3 on exactly three nodes**, every node is a replica for every partition. Comparing "token A routes to node 1, token B routes to node 2" is not strong evidence there, because all nodes hold replicas for both A and B. To clearly observe replica preference differences, use a topology with **more nodes than RF** (e.g., four nodes with RF=3) and sensible DC/rack placement. Never distort topology artificially just to force an outcome; rely on the real token map.

### Self-check questions

**Q1.** A table has `PRIMARY KEY ((account_id, bucket_day), occurred_at)`. A prepared `SELECT` takes `account_id` but not `bucket_day`. Can the driver know a complete routing key?

**Answer:** no. The composite partition key consists of both parts. Without `bucket_day`, the query does not identify the target partition.

**Q2.** A prepared `SELECT` has the full partition key and proper bindings, yet a request reaches a non-replica node. Is the driver definitely broken?

**Answer:** no. Load-balancing plans, local DC rules, metadata state, and node availability can cause the chosen coordinator to differ from a preferred replica. Inspect the specific conditions.

**Q3.** Does using `LOCAL_QUORUM` guarantee the driver routes only to two replicas and never touches any other node?

**Answer:** no. `LOCAL_QUORUM` specifies the required acknowledgment count; coordinator selection and replica coordination are separate decisions.

**Q4.** Can Java's `hashCode()` of a composite key be used to derive the Cassandra token?

**Answer:** no. Tokens depend on the partitioner and the CQL byte representation of the key, not a Java object's `hashCode()`.

## 17. Checklist for a token-aware read path

1. **Schema:** right keyspace, table, partition key, and clustering columns for the business query.
2. **CQL:** equality conditions with concrete values provided for the entire partition key?
3. **Statements:** hot paths properly use `PreparedStatement` and `BoundStatement`?
4. **Metadata:** does the prepared query let the driver identify the partition-key bind markers?
5. **Bindings:** all key components non-null/non-UNSET with matching CQL codecs?
6. **Session:** single lifecycle-managed `CqlSession` with up-to-date topology and token map?
7. **Local DC:** load-balancing policy permits desired replicas without confusing DC from contact points?
8. **CL/timeouts:** appropriate consistency level and idempotent retries, not conflated with routing?
9. **Paging:** `LIMIT` and `setPageSize` serve distinct roles; paging state tied to the right statement?
10. **Fan-out:** avoid `IN` or multi-partition batches while expecting a single routing token.
11. **Monitoring:** measure coordinator choice, query plans, latency, hops, retries, hot partitions, and tombstones on representative data.
12. **Rollouts:** whenever schema, keyspace, or driver version changes, re-verify prepared metadata and mappings.

**Conclusion:** token-aware routing is an optimization for **choosing a coordinator based on the partition key's token**. Prepared statements supply the driver with the metadata needed to infer a routing key, but only when **keyspace/schema context, full partition key bound values, codecs, and topology** are all present. When information is incomplete, the driver can still dispatch statements via fallback load balancing; that neither fixes nor bypasses CQL rules. To use Spring Data Cassandra effectively, combine **query-driven table design**, prepared/bound statements, consistency, paging, and measurements on real clusters.

## References for version cross-checking

- [Apache Cassandra Java Driver — Load Balancing](https://apache.github.io/cassandra-java-driver/4.18.1/core/load_balancing/): query plan components, token awareness, and local datacenter.
- [Apache Cassandra Java Driver — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.18.1/core/statements/prepared/): prepared/bound statements, metadata, and query reuse.
- [Apache Cassandra Java Driver — Manual Routing](https://apache.github.io/cassandra-java-driver/4.18.1/core/load_balancing/#routing-key): routing key/token scenarios and routing limits.
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html): `CqlOperations`/`CqlTemplate`, CQL binding, and row mapping.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): entity mapping and query execution.
