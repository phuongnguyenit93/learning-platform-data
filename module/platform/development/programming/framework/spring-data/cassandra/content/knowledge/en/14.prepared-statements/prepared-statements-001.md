# SimpleStatement, PreparedStatement, and BoundStatement

In **Apache Cassandra**, every query is executed as **CQL (Cassandra Query Language)**. When an application uses **Spring Data Cassandra**, you can work through entity mapping, repositories, `CassandraTemplate`, `CqlTemplate`, or directly with the **Java Driver**. At the Java Driver 4.x layer, the three core concepts to distinguish are **`SimpleStatement`, `PreparedStatement`, and `BoundStatement`**.

These three concepts are not three different table types or three different query languages. They represent **how an application prepares, binds parameters to, sends, and reuses a CQL statement**. Understanding them properly helps reduce the overhead of preparing repeated queries, bind the right data types, prevent string concatenation errors, and configure paging, consistency, and timeouts intentionally.

This lesson belongs to the **Prepared statement** chapter of the **SPRING_DATA_CASSANDRA** module. The examples use the common API of the **DataStax/Apache Cassandra Java Driver 4.x**; class names, overloads, or auto-configuration mechanisms may vary across Spring Boot, Spring Data, and driver versions. Always cross-check the API of the version you are deploying.

## 1. Three objects solving three different problems

| Object | Meaning | Commonly used for |
| --- | --- | --- |
| **`SimpleStatement`** | A CQL statement that can be executed directly, along with parameter values and request options | Infrequently repeated queries, simple operations, or CQL statements that do not yet need preparing |
| **`PreparedStatement`** | Represents a **prepared** CQL statement with metadata about bind markers and parameter types | Reusing the same CQL template across many calls |
| **`BoundStatement`** | A single **binding of concrete values** to a `PreparedStatement`, along with execution options | Sending a prepared query with each request's data |

~~~text
Branch 1 — Simple statement
Application ── SimpleStatement(CQL + values) ──> session.execute(...)
                               |
                               └── server processes the statement at execution time

Branch 2 — Prepared statement
Application ── session.prepare(CQL with markers) ──> PreparedStatement
                                                       |
                Request A ── bind(A) ────────────────> BoundStatement A
                Request B ── bind(B) ────────────────> BoundStatement B
                                                       |
                                                 session.execute(...)
~~~

**Key distinction:** `PreparedStatement` does not yet carry the full values for each individual request. It is a **prepared statement template**; `BoundStatement` is what binds the values for execution. `SimpleStatement` can also bind parameters safely **without** needing to be prepared into a `PreparedStatement`.

## 2. Preparing a Cassandra table for the example

Suppose we need to retrieve the latest orders for **a customer on a given day**. The table design is driven by that query:

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_customer_day (
    customer_id  uuid,
    order_day    date,
    placed_at    timestamp,
    order_id     uuid,
    status       text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, order_day), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id DESC);
~~~

This is an illustrative schema; the datacenter name `dc1` and RF = 3 must be adjusted to match your actual cluster and available nodes/replicas. In production, manage schemas through a CQL deployment process rather than defaulting to creating tables on every application startup.

Key components:

- `(customer_id, order_day)` is the **composite partition key**: Cassandra uses it to determine the token and responsible replicas.
- `placed_at` and `order_id` are **clustering columns**, defining the rows and their ordering **within the partition**.
- For the same customer, different days live in different partitions.

The query we will execute repeatedly:

~~~sql
SELECT placed_at, order_id, status, total_amount
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
LIMIT 100;
~~~

The two `?` symbols are positional **bind markers**, corresponding to CQL types `uuid` and `date`. Even a correctly typed and safely bound query can still be poorly designed if it fails to provide the full partition key; prepared statements do not replace query-driven table design.

## 3. SimpleStatement: sending CQL directly

In Java Driver 4.x, an example of a statement without parameters:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.newInstance(
    "SELECT data_center FROM system.local"
);

ResultSet resultSet = session.execute(statement);
~~~

`session` is a properly configured and lifecycle-managed `CqlSession` bean. The query in the example only reads local node information from a system table; it does not represent a large-scale business query.

With business parameters, **`SimpleStatement` can still bind values** without string concatenation:

~~~java
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

UUID customerId = UUID.fromString(
    "550e8400-e29b-41d4-a716-446655440000"
);
LocalDate orderDay = LocalDate.of(2026, 11, 25);

SimpleStatement simple = SimpleStatement.builder(
    "SELECT placed_at, order_id, status, total_amount " +
    "FROM commerce_ks.orders_by_customer_day " +
    "WHERE customer_id = ? AND order_day = ? LIMIT 100"
).addPositionalValues(customerId, orderDay)
 .setPageSize(25)
 .build();

ResultSet rows = session.execute(simple);
~~~

This operation sends **CQL together with bound values**. It avoids manually formatting `uuid`, `date`, or CQL string literals from input, but it **does not create a server-side prepared query for reuse in the way `session.prepare(...)` does**.

### SimpleStatement is not synonymous with unsafe string concatenation

The following two examples are **different**:

~~~java
// DO: bind values using driver-supported types.
SimpleStatement safe = SimpleStatement.newInstance(
    "SELECT * FROM commerce_ks.orders_by_customer_day " +
    "WHERE customer_id = ? AND order_day = ? LIMIT 20",
    customerId, orderDay
);

// DO NOT: concatenate input directly into CQL syntax.
String unsafeCql = "SELECT * FROM commerce_ks.orders_by_customer_day " +
    "WHERE customer_id = " + requestCustomerId +
    " AND order_day = '" + requestDay + "'";
~~~

The risk of string concatenation is injection, escaping bugs, and data type mismatches, not the `SimpleStatement` class itself. **Prepared statements are usually the better choice for repeated query templates**, while a simple statement with parameter binding remains a safe way to send input when used properly.

## 4. PreparedStatement: preparing a query template once

For frequently invoked queries, use `CqlSession.prepare(...)`:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement latestOrders = session.prepare(
    "SELECT placed_at, order_id, status, total_amount " +
    "FROM commerce_ks.orders_by_customer_day " +
    "WHERE customer_id = ? AND order_day = ? LIMIT 100"
);
~~~

During preparation, the driver and Cassandra work with the CQL template containing markers; the server parses/prepares the statement, and the driver receives the metadata needed to bind values with the right types. The statement is **identified** so it can be executed multiple times with different parameters without resending the entire CQL string as an unprepared statement on every request.

Potential benefits:

1. Avoids repeating parse/prepare overhead across executions of the same CQL template.
2. Marker metadata lets the driver validate/encode bound values according to CQL types.
3. Fixed CQL statement, making it clearer and safer to control business parameters.
4. Easy to reuse across many requests and apply per-request options on each `BoundStatement`.

**Avoid calling `session.prepare(...)` on every incoming HTTP request** when the query does not change. Preparing incurs coordination overhead with the cluster; even though the driver provides some caching, the clear strategy is to prepare according to the application lifecycle or cache by **stable CQL template**.

**Note:** a prepared statement does not automatically guarantee fast queries. A prepared query missing the partition key, scanning many partitions, reading tombstones, or returning excessive data can still be slow. Preparing only optimizes **how the CQL template is executed**; it does not fix a flawed access pattern.

## 5. BoundStatement: binding parameters for each execution

Once you have a `PreparedStatement`, use `bind(...)` to create a statement for a specific request:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

BoundStatement bound = latestOrders.bind(customerId, orderDay);

ResultSet rows = session.execute(bound);
~~~

The first value binds to the `customer_id = ?` marker and must be compatible with CQL `uuid`; the second binds to `order_day = ?` and must be compatible with CQL `date`.

Example with two requests:

~~~java
BoundStatement forDay25 = latestOrders.bind(
    customerId, LocalDate.of(2026, 11, 25)
);

BoundStatement forDay26 = latestOrders.bind(
    customerId, LocalDate.of(2026, 11, 26)
);

ResultSet day25 = session.execute(forDay25);
ResultSet day26 = session.execute(forDay26);
~~~

**The same `PreparedStatement`, but two different `BoundStatement` instances.** Because the CQL structure and marker types stay the same, the application does not need to prepare a new statement just because the customer or date changes.

In Java Driver 4.x, statements are designed to be **immutable**; configuration/bind setters on `BoundStatement` typically **return a new statement**. Be sure to capture the returned value rather than writing code assuming the setter mutates in place like a Java bean.

~~~java
// CORRECT: capture the object after adding execution options.
BoundStatement configured =
    latestOrders.bind(customerId, orderDay)
                .setPageSize(25);

// Easy bug if you assume the setter mutates the previous bound object.
BoundStatement original = latestOrders.bind(customerId, orderDay);
original.setPageSize(25);  // Returned object is discarded.
~~~

In the second example, when sending `original`, do not expect the page size to have been updated. Verify exact object behavior against the driver API you use; chaining or reassigning the return value is recommended.

## 6. Positional binding vs. named binding

### Positional markers

With CQL:

~~~sql
WHERE customer_id = ? AND order_day = ?
~~~

call:

~~~java
BoundStatement bound = latestOrders.bind(customerId, orderDay);
~~~

**The order must match.** If `LocalDate` and `UUID` are accidentally swapped, the driver may throw a codec/binding error. More dangerously, with two markers of the **same data type**, swapping their order can still execute while returning wrong or empty results.

### Named markers

When there are many parameters, named markers can help prevent ordering mistakes:

~~~sql
SELECT placed_at, order_id, status
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = :customer_id
  AND order_day = :order_day
LIMIT 100;
~~~

Java Driver 4.x can bind using marker name metadata:

~~~java
PreparedStatement named = session.prepare(
    "SELECT placed_at, order_id, status " +
    "FROM commerce_ks.orders_by_customer_day " +
    "WHERE customer_id = :customer_id " +
    "AND order_day = :order_day LIMIT 100"
);

BoundStatement byName = named.bind()
    .setUuid("customer_id", customerId)
    .setLocalDate("order_day", orderDay);
~~~

If a marker name appears repeatedly, pay attention to the named-binding semantics and metadata of your driver version; avoid designing ambiguous CQL statements where one name is reused for different meanings.

### Can you bind table names or column names?

**No.** Bind markers represent **values**, not syntactic structures like keyspaces, table names, column names, or arbitrary `ORDER BY` directions. The following example is invalid in intent:

~~~sql
-- DO NOT replace a table name with ? as if binding a value.
SELECT * FROM ? WHERE customer_id = ?;
~~~

If you need to choose a table from a business list, use a **controlled whitelist of table names** and build valid CQL templates instead of concatenating client-supplied table names.

## 7. Lifecycle and performance comparison table

| Aspect | SimpleStatement | PreparedStatement + BoundStatement |
| --- | --- | --- |
| CQL template | Tied to the executed statement | Pre-prepared CQL template without request values |
| Parameter binding | Possible, via simple statement API | Required when the prepared statement has markers |
| Server-side pre-preparation | Not via the `session.prepare(...)` path | Yes, via prepare and metadata |
| Reuse | Can recreate statements or reuse query text | Reuse `PreparedStatement`, create bound statements per request |
| Setup cost | Usually lower for a one-off execution | Has initial preparation cost |
| High-frequency repeated queries | Can run, but loses server-side prepare/cache benefits | Usually the appropriate choice |
| Injection prevention | **Yes if values are bound properly**; unsafe if concatenated | Yes if values are bound properly; identifiers must still be whitelisted |
| CQL/partition key limits | Unchanged | Unchanged |
| Timeout/CL/paging | Configurable on the statement | Configurable on the bound statement |

**Practical rule of thumb:** use prepared statements for frequent SELECT/INSERT/UPDATE templates whose structure is fixed while values vary per call. For rarely repeated statements, a simple statement with bound values can be sufficient. Never compromise key design and result limits just to optimize the CQL parse phase.

## 8. Integrating PreparedStatement with Spring Boot

Spring Boot with the synchronous starter can provide `CqlSession` as a managed bean:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
~~~

Configuration example:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: commerce_ks
    schema-action: none
~~~

§schema-action: none§ means the keyspace/tables must already be managed beforehand; preparing a statement also requires that the tables/columns referenced by the query already exist. Do not design a bean that prepares statements earlier than the schema migration process it depends on.

Example service preparing once at initialization time:

~~~java
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import org.springframework.stereotype.Service;

@Service
public class OrderHistoryReader {

    private final CqlSession session;
    private final PreparedStatement latestOrders;

    public OrderHistoryReader(CqlSession session) {
        this.session = session;
        this.latestOrders = session.prepare(
            "SELECT placed_at, order_id, status, total_amount " +
            "FROM commerce_ks.orders_by_customer_day " +
            "WHERE customer_id = ? AND order_day = ? LIMIT 100"
        );
    }

    public ResultSet findLatest(UUID customerId, LocalDate day) {
        return session.execute(
            latestOrders.bind(customerId, day)
        );
    }
}
~~~

**Design note:** returning `ResultSet` directly from the service is only for illustrating the statement lifecycle. In real applications, map rows to DTOs/models and manage row counts, result pages, logging, and timeouts. You can also create `PreparedStatement` via a `@Bean` or a dedicated query class, as long as you avoid re-preparing on every request.

When Spring Data Cassandra executes operations via `CassandraRepository`, `CassandraTemplate`, or `CqlTemplate`, the framework may manage statement generation, binding, and preparation depending on the API and version; **do not assume by default** that every call uses a single cached prepared statement exactly like the raw Java Driver example. If you need fine-grained control, inspect the CQL statements, driver metrics, and APIs supported by your project's version.

## 9. Returning results: Java types and codecs must match CQL

The driver uses **codecs** to encode Java values into CQL when binding, and to decode columns in the result set. For example:

| CQL Type | Common Java Type in Driver 4.x |
| --- | --- |
| `uuid` | `UUID` |
| `date` | `LocalDate` |
| `timestamp` | `Instant` |
| `text` | `String` |
| `decimal` | `BigDecimal` |
| `boolean` | `Boolean` / `boolean` |

Reading several columns:

~~~java
for (Row row : rows) {
    Instant placedAt = row.getInstant("placed_at");
    UUID orderId = row.getUuid("order_id");
    String status = row.getString("status");
    BigDecimal amount = row.getBigDecimal("total_amount");
    // Map to a DTO if needed; do not log sensitive data.
}
~~~

To compile, import `Row`, `Instant`, `BigDecimal`, and the corresponding classes. In Driver 4.x, `Row.getInstant` matches CQL `timestamp`, while `Row.getLocalDate` matches CQL `date`.

### Spring Data converters are different from driver codecs

A custom Spring Data `@WritingConverter` can convert the domain enum `OrderStatus.PAID` into `"paid"` when saving an entity. However, if you use `CqlSession` and a prepared statement **directly**, the driver does not automatically look up Spring Data converters. You must bind a normalized `String` or register a driver codec for your custom Java type according to driver rules.

Similarly, if CQL stores lowercase `text` while the `WHERE` parameter binds `"PAID"`, the equality query may find no rows. **Prepared statements enforce bind types, not semantic value normalization**.

## 10. Execution options on BoundStatement

Each request may need its own page size, consistency level, and timeout. Example:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.time.Duration;

BoundStatement statement = latestOrders.bind(customerId, orderDay)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(25)
    .setTimeout(Duration.ofSeconds(3))
    .setIdempotent(true);

ResultSet resultSet = session.execute(statement);
~~~

This snippet illustrates **options for a SELECT statement**; it is not a mandatory configuration for every environment.

| Option | Role | What to keep in mind |
| --- | --- | --- |
| `setConsistencyLevel(...)` | Number of replicas required to respond under CL | RF, datacenter layout, and app requirements determine the right CL |
| `setPageSize(...)` | Number of rows per fetch in paging | Not synonymous with `LIMIT` and does not fix oversized partitions |
| `setTimeout(...)` | Driver-side timeout for request processing | A timeout does not prove a write completely failed |
| `setIdempotent(...)` | Declares idempotency so the driver can decide retry/speculative behavior | Only enable when the operation is **genuinely safe to repeat** |

**Do not blindly set `setIdempotent(true)` for every write.** An operation that generates a new ID, mutates a list, updates a counter, or has external side effects outside Cassandra may not be safe to retry. Pure read `SELECT` statements are typically idempotent, though you should still understand your query semantics and driver version.

## 11. LIMIT, page size, and paging state are three different concepts

In the example:

~~~sql
SELECT placed_at, order_id, status
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ? AND order_day = ?
LIMIT 100;
~~~

If `BoundStatement` has `setPageSize(25)`:

- `LIMIT 100` caps the query at **at most 100 rows total**; it does not mean all 100 rows will arrive in a single network response.
- Page size 25 allows the driver to receive data in batches targeting around 25 rows, depending on driver/server behavior.
- With the synchronous `ResultSet` API, as code iterates through results, the driver can **fetch additional pages**; do not confuse "fetched the first 25 rows" with "the query only has 25 rows."
- In async/reactive code, fetching the next page uses the appropriate driver/framework API and continuation state.

**Paging state** belongs to a specific query and its exact parameters/conditions. Never take the paging state from `customer_id=A, order_day=25` and apply it to `customer_id=B, order_day=26`. If exposing a continuation token to clients, consider signing/encrypting it, limiting its lifetime, and binding it to the original filters.

Paging is not equivalent to SQL's `OFFSET 1000` and does not turn an enormous partition into a small one. With multiple day buckets or shards, the application also has to merge results and manage continuation state **per partition/stream**.

## 12. Reusing PreparedStatement in a distributed system

Preparing a query on one coordinator does not mean every node will forever keep all prepared metadata in memory. During operations, any of the following can happen:

- A node restarts or loses its prepared state.
- A request is routed to a node that does not yet have the statement.
- A schema change invalidates the statement's metadata.
- Clients reconnect or the application redeploys.

The Java Driver manages caches/preparation across nodes and can **re-prepare** when it receives an unprepared signal (such as `UNPREPARED`), depending on version and configuration. The application still needs to handle errors, timeouts, and incompatible schema changes; do not assume re-preparing will fix a query referencing a dropped column or altered key.

### When to prepare?

**Appropriate:** at service startup (after schema is ready), or via an internal cache keyed by **CQL text and relevant configuration factors**.

**Inappropriate:** creating a new prepared statement with literals containing a different `customer_id` or timestamp on every request. That defeats the purpose of reuse:

~~~java
// DO NOT: create a different CQL template every time by concatenating values.
String query = "SELECT ... WHERE customer_id = " + customerId;
PreparedStatement p = session.prepare(query);
~~~

Instead, use **one CQL template with bind markers** and different `BoundStatement` instances per request.

### Does preparing replace schema migration?

**No.** If the table or column does not exist yet, `prepare` can fail. When the schema changes (especially primary keys or column types), you must update queries/mappings, apply migrations, and ensure schema agreement. Multiple app instances running V1/V2 code concurrently especially require compatible rollout strategies, not just waiting for the driver to auto-re-prepare.

## 13. Prepared statements do not fix a wrong partition key

Consider two CQL statements:

~~~sql
-- Query with full partition key.
SELECT placed_at, order_id
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ? AND order_day = ?
LIMIT 100;

-- Query without specifying a partition, unsuitable for the example table.
SELECT placed_at, order_id
FROM commerce_ks.orders_by_customer_day
WHERE status = ?;
~~~

The second statement does not become valid or fast merely because it is passed to `session.prepare(...)`. Cassandra still relies on partition keys, clustering keys, and indexes to determine data access. If the application needs to list orders by status system-wide, design a **table keyed by status/day**, an index suited to your version and workload, or a separate analytics system.

Similarly:

- `ORDER BY total_amount` cannot be added freely just because a query is prepared.
- There is no general `JOIN` like in relational databases.
- `ALLOW FILTERING` can trigger expensive data scans; it is not a default solution.
- A partition with millions of rows remains huge even when `SELECT` uses binding and paging.
- Increasing the replication factor does not split one partition key into multiple independent partitions.

**Prioritize query-driven table design**, estimating row counts/bytes and peak traffic per partition before optimizing how prepared statements are sent.

## 14. Common errors and how to investigate

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Bind value error | Java type does not match CQL type or codec is missing | Cross-check schema, marker metadata, and codecs |
| Query returns no rows | Wrong bind order, wrong date/tenant, wrong value format | Safely log normalized types/values, inspect written keys |
| `UNPREPARED` or prepared query fails after node restart | Node lacks prepared metadata | Check driver re-prepare behavior, topology, logs, and version |
| Prepare reports unknown column/table | Schema not ready or version mismatch | Check migrations, keyspace, and schema agreement |
| Memory/cache bloated with prepared entries | CQL string changes with each input/literal | Use one CQL template and bind values |
| `SimpleStatement` treated as "dangerous" | Confusing simple statements with string concatenation | Use `SimpleStatement` **with bound values** |
| Setter result ignored on `BoundStatement` | Driver 4 uses immutable objects | Reassign or chain setter calls |
| Empty or duplicated result pages | Wrong paging state for query or changed inputs | Tie token to statement, parameters, and filters |
| Driver retries unsafe writes | Incorrect idempotency flag | Evaluate semantics and generate stable IDs |
| Query remains slow despite being prepared | Large partition, tombstones, high CL, excessive data | Measure p95/p99, load distribution, and access pattern |

### Step-by-step diagnostic checklist

1. **Check the CQL schema**: keyspace, table, partition/clustering keys, and column types.
2. **Check the CQL template text**: no misspelled column names, no missing partition keys.
3. **Check bind metadata**: right count, order, names, and marker types.
4. **Check data after conversion**: UTC/bucket dates, UUIDs, enum text, decimals.
5. **Check driver/session**: local datacenter, TLS/auth, timeouts, re-prepare behavior.
6. **Check query performance**: partition count, row count, tombstones, paging, and consistency.

To observe queries, use bounded logging/metrics/tracing in appropriate environments; avoid logging tokens, personal data, or full sensitive CQL values in production logs.

## 15. Hands-on exercises

### Exercise A — From simple to prepared

Initially the code creates a `SimpleStatement` every time a user opens order history for a day. Refactor it to prepare once:

~~~java
// Query template, placed in a shared location in the service.
PreparedStatement prepared = session.prepare(
    "SELECT placed_at, order_id, status " +
    "FROM commerce_ks.orders_by_customer_day " +
    "WHERE customer_id = ? AND order_day = ? LIMIT 50"
);

// For each request, only bind different values.
BoundStatement requestStatement = prepared.bind(customerId, orderDay)
    .setPageSize(20);

ResultSet result = session.execute(requestStatement);
~~~

**Verification:** vary `customerId`/`orderDay` across 10 calls while keeping the CQL statement a single template. Confirm the query reads from the right partition and does not create 10 distinct prepared statement texts.

### Exercise B — Spotting mismatched bind types

Suppose:

~~~sql
WHERE customer_id = ? AND order_day = ?
~~~

Someone writes:

~~~java
// Wrong order and wrong type:
BoundStatement wrong = prepared.bind(orderDay, customerId);
~~~

**Analysis:** the first marker expects `uuid` and the second expects `date`, so the driver may reject the binding for lacking a compatible codec. Fix it with `prepared.bind(customerId, orderDay)` or explicit named markers.

### Exercise C — Paging and consistency

A query has `LIMIT 100`, and the statement sets `setPageSize(25)` and `LOCAL_QUORUM`:

**Question:** Does Cassandra only return 25 rows for the entire query? And does `LOCAL_QUORUM` alter clustering order?

**Answer:** No. Page size is the target fetch size per page, whereas `LIMIT 100` is the overall row limit. `LOCAL_QUORUM` governs replica response requirements; it **does not change** the partition key or clustering order.

## 16. Self-check

**Q1.** Does a `PreparedStatement` store the individual `customerId` value of each HTTP request?

**Answer:** No. It is a prepared query template; each request creates a `BoundStatement` with concrete values.

**Q2.** Can parameters be bound safely with `SimpleStatement` without using `PreparedStatement`?

**Answer:** Yes. The Java Driver supports simple statements with positional/named values; avoid manually concatenating input data into CQL strings.

**Q3.** Why shouldn't you call `prepare(...)` again on every request for the same CQL template?

**Answer:** Preparing has overhead, and prepared statements are meant to be reused. Cache or retain stable query templates over the service lifecycle.

**Q4.** Is calling `original.setPageSize(25);` without saving the return value safe in Java Driver 4.x?

**Answer:** You should not do that. The Statement API follows immutable semantics; use `original = original.setPageSize(25)` or chain setters.

**Q5.** Why might a prepared query `WHERE status = ?` be unsuitable for the `orders_by_customer_day` table?

**Answer:** Because the table is partitioned by `(customer_id, order_day)`; a prepared statement does not create indexes or change Cassandra's data routing capabilities.

**Q6.** Does using the Java Driver directly automatically invoke all custom Spring Data Cassandra converters when binding enums?

**Answer:** No. The driver uses its supported codecs/Java types; if your domain needs custom conversion, the application must normalize values beforehand or register an appropriate driver codec.

---

**Key takeaway:** `SimpleStatement` represents a directly executable CQL statement (which can still bind parameters); `PreparedStatement` is a prepared CQL template for reuse; and `BoundStatement` is a single binding of concrete values to that template. In Spring Data Cassandra, proper preparation and binding reduce errors and repeated overhead, but **do not alter** the foundational principles: query-driven table design, providing the full partition key, choosing appropriate consistency, and bounding pagination.
