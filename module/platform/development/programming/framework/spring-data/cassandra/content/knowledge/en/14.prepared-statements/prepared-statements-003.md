# Reusing Prepared Statements Across the Session Lifecycle in Spring Data Cassandra

## 1. The problem: a CQL query called thousands of times

A Spring Boot service needs to read orders by `order_id`. In a single day, the exact same CQL query may run hundreds of thousands of times, differing only in the UUID value:

~~~sql
SELECT order_id, state, total_cents
FROM app_ks.orders_by_id
WHERE order_id = ?;
~~~

If every request calls `session.prepare(...)` before calling `execute(...)`, the application repeats unnecessary query preparation work, increasing processing overhead and potentially putting pressure on both the client and Cassandra nodes. Conversely, preparing the query **once on a live `CqlSession`**, and then creating a **new `BoundStatement` with different parameters** on each call, separates two responsibilities: preparing the CQL statement structure and executing it with actual data.

That is the core topic of this lesson in the **Prepared statement** chapter of the **Spring Data Cassandra** module. An application can access Cassandra via entity mapping, repositories, `CassandraTemplate`, `CqlTemplate`, or the Java driver; when you need to control prepared statements yourself, you must understand the **`CqlSession` lifecycle** and each object's responsibility.

**Objectives:**

1. Distinguish `CqlSession`, `PreparedStatement`, `BoundStatement`, and their respective lifecycles.
2. Understand why you should reuse prepared statements per **session and stable CQL query**, while creating a **new bound statement for each execution**.
3. Write Java driver 4.x examples and integrate them with Spring beans without creating sessions or preparing queries on every HTTP request.
4. Handle multiple keyspaces/sessions, dynamic queries, schema changes, node restarts, and `UNPREPARED` scenarios.
5. Recognize the boundaries of prepared statements: they do not alter partition keys, consistency, paging, atomicity, or data model quality.

## 2. Understanding the three objects accurately

| Object | Role | Recommended lifecycle | Shared across threads? |
| --- | --- | --- | --- |
| **`CqlSession`** | Manages connections, metadata, routing, and CQL execution in a cluster | Typically one long-lived bean per connection config, managed by Spring | **Yes**, used to serve many requests |
| **`PreparedStatement`** | Prepared CQL template with bind variable and result metadata | Reused within the scope of the **session that prepared it** while the schema/query remain valid | **Yes**, references can be shared |
| **`BoundStatement`** | Prepared template + **parameter values for one call**, plus execution options | Typically created fresh per operation | Immutable in Java driver 4.x, but do not reuse the **same value set** for a different request |
| **`ResultSet`/`Row`** | Results and rows of an execution | Scoped to each execution | Do not treat as a long-lived business data cache |

Visualizing the lifecycle:

~~~mermaid
flowchart TD
    A[Spring Boot startup] --> B[Create CqlSession]
    B --> C[prepare stable CQL query]
    C --> D[Hold PreparedStatement as Spring bean/service field]
    D --> E[Request 1: bind UUID A]
    D --> F[Request 2: bind UUID B]
    D --> G[Request 3: bind UUID C]
    E --> H[session.execute]
    F --> H
    G --> H
    H --> I[Cassandra coordinator and replicas]
    J[Spring context closes] --> K[Close CqlSession]
~~~

A `PreparedStatement` **is not a query result**. It is also **not a dedicated TCP connection**; the Java driver manages connection pools through the session. Holding a prepared statement does not pin a single node as the coordinator for every call.

## 3. Where is a prepared statement actually prepared?

When using the Java driver to run `session.prepare(cql)`, the driver sends or uses CQL preparation state from Cassandra according to the driver version and configuration:

1. **Client** sends the query with parameter placeholders (`?` or supported bind marker forms).
2. **Cassandra** parses syntax, checks schema, and produces metadata plus a prepared query identifier on the handling node.
3. **Driver** keeps the `PreparedStatement` so subsequent calls can bind values without re-interpreting the raw query at the application layer.
4. **On execute**, the driver sends the bound query to the selected coordinator node; the node must have the corresponding prepared state or have it re-prepared via driver/server mechanisms.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Driver as CqlSession / Driver
    participant N as Cassandra Node
    App->>Driver: prepare(CQL with ?)
    Driver->>N: PREPARE
    N-->>Driver: prepared id + metadata
    Driver-->>App: PreparedStatement
    loop Many requests
        App->>Driver: execute(prepared.bind(values))
        Driver->>N: EXECUTE prepared id + values
        N-->>Driver: Rows or write status
        Driver-->>App: ResultSet
    end
~~~

The diagram is a conceptual model: **the driver may cache preparation results, prepare on other nodes, or auto-reprepare** depending on specific features and settings. Do not assume that every `prepare` call sends a single network packet, or that one `PREPARE` on one node means the entire cluster holds that prepared query forever.

**Core benefit:** reducing repeated query preparation work and providing a consistent parameterized execution path. It does **not** bypass data read/write costs, execution network round-trips, replica consistency, or key-based Cassandra query planning.

## 4. Tables and two stable queries to study

The examples below use an **already existing** `app_ks` keyspace. Keyspaces and replication must be managed appropriately for your actual cluster.

~~~sql
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    total_cents bigint,
    updated_at timestamp
);

CREATE TABLE app_ks.orders_by_customer_day (
    customer_id uuid,
    order_day date,
    created_at timestamp,
    order_id uuid,
    state text,
    total_cents bigint,
    PRIMARY KEY ((customer_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

Two query templates:

~~~sql
-- Template A: single-row lookup by partition key.
SELECT order_id, state, total_cents
FROM app_ks.orders_by_id
WHERE order_id = ?;

-- Template B: read within one partition and a clustering range.
SELECT order_id, created_at, state
FROM app_ks.orders_by_customer_day
WHERE customer_id = ? AND order_day = ?
  AND created_at >= ? AND created_at < ?
LIMIT 50;
~~~

**Data modeling notes:**

- `order_id` in the first table is the full partition key, suited for looking up a single order.
- The second table has a composite partition key `(customer_id, order_day)` and clustering `created_at, order_id`, suited for per-customer/per-day queries.
- Reading with a prepared statement still requires providing all partition key components for an efficient access path.
- `LIMIT 50` does not turn a query into a pagination system on its own; if you need the next page, use paging state/cursors with proper semantics.
- Both tables may represent the same business data for different access patterns, so the application must design updates and reconciliation accordingly.

Do not use `prepare` as a way to "legitimize" `WHERE state = ?` when `state` is not backed by keys or an index. Prepared statements **do not** create indexes, do not make `ALLOW FILTERING` efficient, and do not change partition tokens.

## 5. Java driver 4.x: prepare once, bind many times

This is a standalone driver example to make the lifecycle explicit. It does not use Spring to manage the session, so `try-with-resources` is responsible for closing the session:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.net.InetSocketAddress;
import java.util.UUID;

public class PreparedLookupExample {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .build()) {

            PreparedStatement findOrder = session.prepare(
                "SELECT order_id, state, total_cents " +
                "FROM app_ks.orders_by_id WHERE order_id = ?"
            );

            UUID firstId = UUID.fromString(
                "11111111-1111-4111-8111-111111111111"
            );
            UUID secondId = UUID.fromString(
                "22222222-2222-4222-8222-222222222222"
            );

            BoundStatement first = findOrder.bind(firstId);
            BoundStatement second = findOrder.bind(secondId);

            ResultSet firstResult = session.execute(first);
            ResultSet secondResult = session.execute(second);

            Row a = firstResult.one();
            Row b = secondResult.one();
            System.out.println(a == null ? "Missing first" : a.getString("state"));
            System.out.println(b == null ? "Missing second" : b.getString("state"));
        }
    }
}
~~~

**Key point:** `session.prepare(...)` sits **outside the per-ID handling code**. Both `BoundStatement` instances have different values while referencing **the exact same query template**. Different parameter values do not generate a new prepared statement.

The DC name `dc1` is an **assumption**, not a universal default for every cluster. Verify it using Cassandra tooling before connecting. In Spring Boot, do not create and close a session on every request as in this `main` example.

### 5.1. Binding styles: positional or named

For a CQL statement with question marks:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, updated_at = ?
WHERE order_id = ?;
~~~

The bind positions are:

| Index (0-based) | Value | Java Type |
| ---: | --- | --- |
| 0 | `state` | `String` |
| 1 | `updated_at` | `Instant` |
| 2 | `order_id` | `UUID` |

~~~java
PreparedStatement updateOrder = session.prepare(
    "UPDATE app_ks.orders_by_id " +
    "SET state = ?, updated_at = ? WHERE order_id = ?"
);

BoundStatement mutation = updateOrder.bind(
    "PAID",
    java.time.Instant.parse("2026-11-25T02:00:00Z"),
    orderId
);

session.execute(mutation);
~~~

CQL and the driver also support **named bind markers** depending on syntax and version, and the driver can bind by variable identifier name. For basic read/write examples, **positional binding** is straightforward to verify. If you change the order of `?` in the CQL statement, update the Java variable order and tests to match.

Never concatenate values directly into SQL/CQL strings just to avoid binding, such as building `"... order_id = " + userInput`. That forfeits query shape reuse and introduces syntax, type-conversion, and injection risks.

## 6. BoundStatement is immutable in driver 4.x

In Java driver 4.x, configuration methods on `BoundStatement` typically **return a new statement instance** instead of mutating the existing statement variable. Therefore, you must **capture the return value** of `set...` calls:

~~~java
PreparedStatement prepared = session.prepare(
    "SELECT order_id, state, total_cents " +
    "FROM app_ks.orders_by_id WHERE order_id = ?"
);

BoundStatement base = prepared.bind();

// CORRECT: retain the object returned after setting the value.
BoundStatement ready = base.setUuid(0, orderId);
Row row = session.execute(ready).one();
~~~

Conversely, the following style **should not be used**:

~~~java
BoundStatement wrong = prepared.bind();
wrong.setUuid(0, orderId); // Returned BoundStatement is discarded.
session.execute(wrong);   // May still have unbound values.
~~~

When using `bind(value1, value2, ...)`, values are set upfront, so discarding a return value is less likely. For options such as consistency, page size, or timeout, also respect the API's immutability rules:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

BoundStatement readStatement = prepared.bind(orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(100);
~~~

**Do not cache a mutable/shared BoundStatement by ID and overwrite its parameters across concurrent requests.** Cache the `PreparedStatement`, create a new bound statement per parameter set, and keep it scoped to that execution. That allows handling concurrent requests without mixing user data.

## 7. Spring Boot integration: session and prepared statements across bean lifecycles

In Spring Data Cassandra, `CqlSession` is typically auto-configured by Spring Boot from properties, specifying contact points, port, local datacenter, keyspace, and environment-specific TLS/auth settings:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cassandra-a.internal
      - cassandra-b.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: app_ks
~~~

These values are illustrative. Spring Boot 3.x commonly uses `spring.cassandra.*`; many Spring Boot 2.x apps use `spring.data.cassandra.*`. Apply the actual prefix for the version you run.

### 7.1. Declaring prepared statements as beans

When important queries have a fixed CQL shape, a clean option is to prepare them **at Spring context startup**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderPreparedStatementsConfig {

    @Bean(name = "findOrderByIdStatement")
    PreparedStatement findOrderByIdStatement(CqlSession session) {
        return session.prepare(
            "SELECT order_id, state, total_cents " +
            "FROM app_ks.orders_by_id WHERE order_id = ?"
        );
    }

    @Bean(name = "updateOrderStateStatement")
    PreparedStatement updateOrderStateStatement(CqlSession session) {
        return session.prepare(
            "UPDATE app_ks.orders_by_id " +
            "SET state = ?, updated_at = ? WHERE order_id = ?"
        );
    }
}
~~~

**Lifecycle distinctions:**

- `CqlSession` is a long-lived bean that manages connections and must be closed when the context shuts down.
- `PreparedStatement` is a query template; **you do not need to call `close()` on it** because it does not own the session.
- Standard Spring `@Bean` definitions default to **singleton** scope unless customized; requests share the same `PreparedStatement` reference.
- If the schema/keyspace is not ready at startup, `PreparedStatement` bean creation can fail and prevent the context from starting. This can be a useful **fail-fast** strategy, though services with many optional features may prefer lazy or asynchronous preparation.
- With multiple `CqlSession` beans, do not inject blindly when multiple candidates exist; disambiguate the session with `@Qualifier`.

### 7.2. Service reusing the bean without preparing per method call

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {
    private final CqlSession session;
    private final PreparedStatement findById;

    public OrderReadService(
            CqlSession session,
            @Qualifier("findOrderByIdStatement") PreparedStatement findById) {
        this.session = session;
        this.findById = findById;
    }

    public Optional<OrderView> find(UUID orderId) {
        Row row = session.execute(findById.bind(orderId)).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(new OrderView(
            row.getUuid("order_id"),
            row.getString("state"),
            row.getLong("total_cents")
        ));
    }
}
~~~

`OrderView` is an application-defined DTO, for example `record OrderView(UUID orderId, String state, long totalCents)` on Java versions supporting records. The snippet illustrates the Java driver 4.x API and assumes the keyspace and schema already exist. If `total_cents` can be null, reading with `getLong` requires explicit null handling before converting to a primitive; the example assumes the column is populated in valid rows.

**Why is `@Qualifier` needed?** The configuration declares both `findOrderByIdStatement` and `updateOrderStateStatement`, both of type `PreparedStatement`. Injecting a `PreparedStatement` without a qualifier can cause bean resolution failure or inject the wrong CQL statement. Bean names make the link from the service to the exact query explicit.

### 7.3. Do CqlTemplate, CassandraTemplate, and repositories need these beans?

Not necessarily:

- **`CqlTemplate`** provides APIs to execute CQL with bind parameters and `RowMapper`, while internal prepared statement handling depends on the method and version; do not assume it uses your `findOrderByIdStatement` bean directly.
- **`CassandraTemplate`** provides entity-mapping operations aligned with schema/driver; not every operation requires defining a custom `PreparedStatement` bean.
- **`CassandraRepository`** offers CRUD and queries declared by method name or `@Query`, backed by the corresponding Spring Data layer. Do not add a manual prepared statement layer if the repository API already meets requirements and you have not measured a benefit.
- **Direct `CqlSession`** is the right choice when you need explicit control over specific prepared statements, execution options, metadata, or async flows.

Choose the appropriate abstraction level. Regardless of API, CQL query restrictions around partition keys and clustering keys remain the same.

## 8. Do not re-prepare on every request

A common anti-pattern:

~~~java
// NOT RECOMMENDED: calling prepare on every HTTP request.
public Optional<OrderView> find(UUID id) {
    PreparedStatement ps = session.prepare(
        "SELECT order_id, state, total_cents " +
        "FROM app_ks.orders_by_id WHERE order_id = ?"
    );
    Row row = session.execute(ps.bind(id)).one();
    // Map row ...
}
~~~

**Why avoid this?**

1. Reading the code shows no clear boundary between query template initialization and parameterized execution.
2. You rely on driver caching without controlling query stability or real effectiveness.
3. If CQL is dynamically concatenated and keeps changing, each variant can create a new prepared query and cache entry.
4. Under concurrent warm-up requests, extra preparation work can occur and increase startup/query latency.

**Be precise about the distinction:** many Java driver versions maintain a **per-session prepared statement cache**, so calling `prepare` repeatedly **does not necessarily** send a `PREPARE` over the network every time. Even so, keeping a long-lived `PreparedStatement` reference for fixed query templates keeps the code transparent and avoids unnecessary preparation logic. When optimizing, **measure actual metrics** rather than claiming every `prepare` call definitely incurs a network round-trip.

## 9. Session boundary: which session does a prepared statement belong to?

This is the most important principle of **session-lifecycle reuse**.

### 9.1. Do not pass a PreparedStatement to a different session

Suppose an application has two sessions:

~~~text
catalogSession --> cluster A, keyspace catalog_ks
billingSession --> cluster B, keyspace billing_ks
~~~

A `PreparedStatement` created from `catalogSession.prepare(...)` should never be passed arbitrarily to `billingSession.execute(...)`, even if the two CQL queries look identical. Prepared metadata, query identity, keyspace, schema, and node-level preparation state are managed within the **session/cluster context**. You must **prepare separately** on the session that will actually execute the statement.

A clear wiring pattern:

~~~java
@Bean(name = "catalogFindProduct")
PreparedStatement catalogFindProduct(
        @Qualifier("catalogSession") CqlSession catalogSession) {
    return catalogSession.prepare(
        "SELECT product_id, name FROM catalog_ks.products_by_id " +
        "WHERE product_id = ?"
    );
}

@Bean(name = "billingFindInvoice")
PreparedStatement billingFindInvoice(
        @Qualifier("billingSession") CqlSession billingSession) {
    return billingSession.prepare(
        "SELECT invoice_id, state FROM billing_ks.invoices_by_id " +
        "WHERE invoice_id = ?"
    );
}
~~~

These are illustrative bean methods that belong in a `@Configuration` class with the proper imports and both sessions defined. In services, also inject **both the right session and the right statement using `@Qualifier`**.

### 9.2. Default keyspace and fully qualified table names

In the main examples, `FROM app_ks.orders_by_id` is used instead of `FROM orders_by_id`. Writing **fully qualified** names avoids ambiguity when an application uses multiple keyspaces and reduces the risk of a prepared statement targeting the wrong table if default keyspace settings change.

If you use queries without a keyspace prefix, resolution depends on the default keyspace / statement keyspace and the preparation behavior of that driver version. Never execute `USE other_keyspace` between requests on a shared session while assuming all prepared statements switch along with it; maintain an explicit keyspace policy.

### 9.3. When the Spring context restarts

When a Spring context closes, the session closes and that context's prepared statement beans reach the end of their useful lifecycle. When a new context creates a new session, re-prepare the templates the application needs. **Never persist or serialize a `PreparedStatement` to a file or distributed cache** for reuse across JVMs or restarts.

If the system changes endpoints, TLS settings, or credentials, or fails over from cluster A to cluster B, establish a new session and prepare statements accordingly rather than changing a config variable inside a service while retaining old references.

## 10. Query cache: what should and should not be reused?

### 10.1. Cache a bounded set of stable CQL templates

Suitable templates:

~~~sql
SELECT order_id, state FROM app_ks.orders_by_id WHERE order_id = ?;

UPDATE app_ks.orders_by_id
SET state = ? WHERE order_id = ?;

SELECT order_id, created_at FROM app_ks.orders_by_customer_day
WHERE customer_id = ? AND order_day = ?
  AND created_at >= ? AND created_at < ?
LIMIT 50;
~~~

They have **fixed statement structure**. Bind values can change millions of times while the query template remains identical.

### 10.2. Do not turn every input value into a separate query shape

**Wrong:**

~~~java
String cql = "SELECT order_id, state FROM app_ks.orders_by_id " +
    "WHERE order_id = " + orderId;
PreparedStatement ps = session.prepare(cql);
~~~

This creates a distinct CQL string for every ID, defeating prepared caching, complicating governance, and creating risks if input comes from untrusted sources.

**Right:**

~~~java
PreparedStatement ps = session.prepare(
    "SELECT order_id, state FROM app_ks.orders_by_id WHERE order_id = ?"
);
BoundStatement bs = ps.bind(orderId);
~~~

Here `prepare` runs **during initialization/configuration**, not on every ID lookup.

### 10.3. Dynamic WHERE and ORDER BY

**Bind markers are for values**, not for replacing table names, column names, arbitrary CQL expressions, or `ASC/DESC` sort directions. You cannot write `FROM ?` and bind a table name the way you bind a UUID.

If an API offers valid query choices, create **a small set of whitelisted query shapes**:

~~~text
findById             -> SELECT ... WHERE order_id = ?
findByCustomerDay    -> SELECT ... WHERE customer_id = ? AND order_day = ?
findByDayRange       -> SELECT ... WHERE ... created_at >= ? AND created_at < ?
~~~

Schema/column choices must be controlled by application code; never concatenate column names from an HTTP request directly into CQL. Every query shape must be vetted for **partition keys**, clustering restrictions, `ORDER BY` validity, and result limits.

## 11. Node prepared cache, UNPREPARED, and node restarts

Cassandra stores prepared query information per server/node according to its implementation and version. A prepared query used through a session may be executed on **different coordinators**. When a new node joins, a node restarts, or a node's prepared cache evicts the entry, that node may not recognize the prepared ID.

This situation typically manifests as an **`UNPREPARED`** response. The Java driver includes mechanisms to re-prepare automatically when needed and exposes settings for preparing across multiple nodes or when nodes come back online; **exact behavior depends on version and configuration**.

~~~mermaid
flowchart TD
    A[Client holds PreparedStatement] --> B[Execute on coordinator]
    B --> C{Node knows prepared id?}
    C -->|Yes| D[Execute with bound values]
    C -->|No| E[UNPREPARED]
    E --> F[Driver may reprepare per policy/config]
    F --> G[Retry execution per policy]
    G --> D
~~~

**Do not write your own infinite retry loop** just because you see a prepared statement error. Distinguish between:

- A node recently restarted and needs **reprepare**: usually a recoverable event.
- **Schema changed**, rendering old prepared metadata invalid: may require updating the query/code and creating a new prepared statement.
- **Timeout/Unavailable** during cluster issues: not something reprepare can always resolve.
- **Unauthorized** or missing keyspace/table: re-preparing forever cannot fix permission or schema errors.

In production, monitor metrics and logs for prepare/reprepare counts, `UNPREPARED` frequency, driver errors, and latency; if re-preparing happens continuously, investigate node churn, cache pressure, or unusual query shape proliferation.

## 12. Schema migrations can make a PreparedStatement stale

A prepared statement retains metadata about **bind variables**, columns, and data types from the time it was prepared. If the schema changes—such as altering column types, dropping/renaming columns, or deploying a new entity mapping—an older prepared statement may no longer match the actual table.

For example, the application previously read:

~~~sql
SELECT order_id, state, total_cents
FROM app_ks.orders_by_id
WHERE order_id = ?;
~~~

If a schema migration renames `total_cents`, the CQL query must also be updated. **Re-preparing does not turn a schema-incompatible query into a valid one.**

Deployment practices:

1. Use **versioned schema migrations**, applying and verifying Cassandra schema state before rolling out code that depends on the new schema.
2. Prefer **explicit column projections** over `SELECT *` in queries requiring stability; if a column is added, `SELECT *` can alter result metadata and mapping behavior.
3. Roll out schema and application changes along a backward-compatible path when multiple app versions run concurrently.
4. When changing a query shape, prepare a **new prepared statement** and remove references to the old template once unused.
5. In integration tests, reinitialize the session/application after migration if you want to verify the fresh preparation path.

**Do not treat prepared statements as a schema management mechanism.** A driver successfully preparing a query only means the CQL was valid at preparation time, not that all future migrations will remain compatible.

## 13. Performance: preparing once does not make execution free

### 13.1. Costs that can be reduced

- Reduces repeated parsing/preparation work for **stable query shapes**.
- Takes advantage of driver and Cassandra node prepared query caches.
- Binds values with proper types, encouraging code reuse and reducing the risk of generating per-input CQL strings.
- Clearly separates the warm-up/initialization phase from request serving, making latency easier to observe.

### 13.2. Costs that do not disappear

| Operation | Does a prepared statement eliminate it? |
| --- | --- |
| Sending the request over the network to the coordinator | **No** |
| Reading/writing replicas per consistency level | **No** |
| Reading large partitions / hot partitions | **No** |
| Processing many tombstones | **No** |
| Returning many rows and decoding data | **No** |
| Paging across multiple fetch round-trips | **No** |
| Re-preparing on node or schema changes | **No** |
| Lost updates or duplicate writes across business operations | **No** |

If a query is slow due to a poor partition key choice, a perfectly reused `PreparedStatement` can still execute **a very expensive query**. Verify key-based access paths and read/write metrics before optimizing prepared query initialization.

### 13.3. Do not "prepare everything" unboundedly

Each query shape consumes metadata/cache and potentially node resources. If an application generates tens of thousands of nearly identical CQL strings by embedding literals, needlessly permuting field order, or building `IN` clauses with arbitrary bind marker counts, it can bloat caches and raise preparation overhead.

For APIs allowing multi-way filtering/sorting, **bound the supported query set** based on access patterns using predefined query shapes and measure resource usage. If dynamic query requirements outgrow Cassandra's fit, revisit the data model or offload flexible search to a dedicated engine.

## 14. Consistency, paging, null, and idempotence still belong to each execution

### 14.1. Consistency level

A single prepared statement can be reused across many bindings and execution options. Consistency level expresses the requirement of a specific read/write based on replication strategy and topology; do not assume "prepared means strongly consistent data."

~~~java
BoundStatement statement = findOrder.bind(orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
ResultSet rs = session.execute(statement);
~~~

With RF = 3 in a single datacenter, `LOCAL_QUORUM` typically requires 2 replicas to respond for that operation. This configuration **does not** permit queries missing a partition key and does not replace application-level concurrency control.

### 14.2. Paging

For query templates returning multiple rows, you can set a page size on the bound statement (depending on the API):

~~~java
BoundStatement pageOne = preparedRange.bind(
        customerId, orderDay, fromInclusive, toExclusive)
    .setPageSize(100);
ResultSet result = session.execute(pageOne);
~~~

**Page size** is not `LIMIT`: page size controls how many rows are fetched per page, whereas `LIMIT` caps total rows for the query. Iterating a synchronous `ResultSet` can trigger **fetching the next page** on demand; consider async APIs or row caps if you do not want unbounded reads.

Paging state is valid only for **the exact same query and parameters** within its context. Never apply a paging token from one order/day to another query. If an API requires long-lived cursors, design safe tokens accounting for driver/version limits and concurrently changing data.

### 14.3. Null and UNSET

In Cassandra, **writing null** and **omitting / UNSET** are not equivalent. Writing null can represent deleting a value and creating a tombstone; `UNSET` in supported contexts leaves that column unchanged.

With a prepared mutation:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ? WHERE order_id = ?;
~~~

When the requirement is "do not change state," it is better **not to execute this mutation**; if an operation has multiple optional columns, use bind/null/unset APIs appropriate to your version and verify the actual CQL behavior. Do not turn every missing parameter into `null` or assume `bind()` with missing values automatically carries the intended semantics.

### 14.4. Idempotence and timeouts

Preparing an `UPDATE` statement once for many executions does not determine whether the operation is **idempotent**. For example:

- Writing the same value to the same key can be designed for safer retries, provided timestamps, TTLs, and concurrency are accounted for.
- Counter increments/decrements or operations emitting secondary events may **not be idempotent**.
- A `WriteTimeout` does not prove the prior write failed to apply on any replica.

When configuring retry policies or marking a statement idempotent, understand the **business semantics of the CQL statement**—do not guess idempotence merely because the statement was prepared.

## 15. Asynchronous preparation and the warm-up phase

Preparing many CQL statements during startup can add startup latency. For applications needing fast boot times or preparing a set of independent queries, Java driver 4.x provides `prepareAsync(...)`.

Illustrative example:

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

CompletionStage<PreparedStatement> lookupFuture =
    session.prepareAsync(
        "SELECT order_id, state FROM app_ks.orders_by_id WHERE order_id = ?"
    );

CompletionStage<PreparedStatement> updateFuture =
    session.prepareAsync(
        "UPDATE app_ks.orders_by_id SET state = ? WHERE order_id = ?"
    );

// Handle or compose CompletionStages according to your initialization policy.
~~~

**Considerations:**

1. Do not start serving requests that need a query before its `PreparedStatement` **has finished preparing**, unless the code has a safe wait or fallback path.
2. Do not carelessly call `join()`/`get()` on a driver event-loop thread; avoid blocking I/O threads.
3. If hundreds of templates are prepared concurrently, bound concurrency and monitor cluster load.
4. Decide clearly between **fail-fast** and **lazy prepare** policies. For core queries, a schema error at startup may be a vital signal; for rarely used features, lazy preparation can make sense.
5. Asynchronous **does not mean** a prepared statement can be used before preparation metadata arrives.

If you use synchronous Spring `@Bean PreparedStatement` definitions as shown in section 7, that is a simple choice for a small number of query shapes. There is no need to convert every statement to async solely because the API exists.

## 16. Common mistakes

| Misconception or bad practice | Consequence | Correct practice |
| --- | --- | --- |
| "`prepare` per request is always fast because of caching." | Relies on driver cache; hard to measure and structure lifecycle | Reuse `PreparedStatement` references for fixed queries |
| "One `PreparedStatement` works across any `CqlSession`." | Wrong session/schema/keyspace context | Prepare separately on the session that will execute it |
| "Cache `BoundStatement` and mutate parameters between requests." | Risks mixing values or breaking immutability flows | Create a new `BoundStatement` from `PreparedStatement` |
| "`bound.setUuid(...)` mutates in place without capturing the return value." | Can execute a statement with missing values | Reassign the setter result or use `bind(values...)` |
| "Prepared statements replace `ALLOW FILTERING`." | Query still lacks a proper access path | Design tables around partition keys and clustering |
| "`FROM ?` and bind the table name." | Bind markers are not for CQL identifiers | Whitelist query structures and use explicit schema names |
| "`UNPREPARED` is always unrecoverable." | Can occur normally after a node restart | Understand driver reprepare behavior and monitor errors |
| "`UNPREPARED` always auto-recovers so no logging is needed." | Can mask prolonged schema/cache/node churn | Track reprepare frequency, latency, and errors |
| "Even if schema changes, the old query stays valid because it was prepared." | Metadata/columns may no longer be valid | Use versioned migrations, update queries, and re-prepare |
| "Preparing makes queries fast no matter how large the partition is." | Still reads replicas and tombstones | Check access patterns, LIMIT/paging, and cluster load |
| "Prepared statements automatically ensure multi-table atomicity." | Misunderstands Cassandra boundaries | Design workflows, retry/idempotency, and consistency |
| "Keep `CqlSession` in a static global even after Spring context closes." | Risks using a closed session | Let Spring manage lifecycle and resource scope |

## 17. Testing to prove proper reuse

### 17.1. Service-level unit tests

Mocking `CqlSession` and `PreparedStatement` can verify that the **constructor/bean prepares the query once**, while each `find` call binds different parameters. However, when mocking `BoundStatement`'s immutable API, accurately simulate methods returning new instances; do not assume setters mutate the object in place.

Example test logic pseudocode:

~~~text
Given:
  session.prepare(QUERY) returns prepared
  two calls: find(orderA), find(orderB)

Expect:
  prepare(QUERY) is called once during initialization
  bind(orderA) is called with A
  bind(orderB) is called with B
  execute(...) is called twice with bound statements carrying the right parameters
  no prepare(...) call occurs inside find(...)
~~~

Unit tests verify **code structure**, but do not prove Cassandra accepts the query or that driver caching behaves as expected.

### 17.2. Integration tests with a test Cassandra instance

With `app_ks` keyspace and `orders_by_id` table created:

1. Initialize one `CqlSession` and prepare `SELECT ... WHERE order_id = ?` once.
2. Write two test rows with valid CQL; bind two different IDs from the same `PreparedStatement`.
3. Verify each result returns the right row and state; looking up a third ID must return 0 rows.
4. Execute multiple concurrent queries from one `PreparedStatement` reference, each binding its own ID; verify data never leaks across calls.
5. Verify the Spring context holds one properly configured session and that prepared statement beans are injected with the right `@Qualifier`.
6. Compare execution times across comparable query shapes while controlling warm-up and test conditions; never infer benefits from a single run.
7. In a controlled test environment, restart a Cassandra node or add a new node; observe the driver's ability to continue executing and re-prepare. **Never run fault injection in production.**
8. Run a migration in the test keyspace that invalidates the old query; observe the error and verify the prepared statement update process.
9. Verify that range queries on `orders_by_customer_day` always provide the full partition key, time boundaries, and an appropriate `LIMIT`.

### 17.3. Operational checklist

| Metric / Signal | Question to answer |
| --- | --- |
| Number of open `CqlSession` instances | Are sessions accidentally created per request or per tenant? |
| Number of prepared CQL templates | Does it grow with input data rather than query shapes? |
| Prepare/reprepare frequency | Is there node churn, schema change, or cache pressure? |
| `UNPREPARED` and execute errors | Does the driver recover, and what is causing persistent failures? |
| Startup and first-request latency | Is there abnormal warm-up cost or request-time preparation? |
| Partition size / tombstones | Is the query slow despite reusing prepared statements? |
| Timeout / Unavailable | Are consistency, network, and replicas meeting targets? |
| Rows / pages fetched | Are we reading more than needed or confusing `LIMIT` with page size? |

## 18. Comprehensive hands-on lab

**Scenario:** A Spring Boot application exposes `GET /orders/{id}`. Throughout the day, it receives many requests with the same structure, each carrying a different UUID.

**Requirements:**

1. Create table `app_ks.orders_by_id` with primary key `order_id`.
2. Configure `spring.cassandra.contact-points`, `port`, `local-datacenter`, and keyspace for your lab environment.
3. Create bean `findOrderByIdStatement` via `session.prepare(...)` exactly once at context initialization.
4. Inject the bean into `OrderReadService` using `@Qualifier` and bind each UUID into a new `BoundStatement`.
5. Return `Optional.empty()` when CQL returns 0 rows; let timeouts and mapping errors flow through your error-handling policy instead of turning them into fake 404s.
6. Send two concurrent requests for two UUIDs and verify results do not get mixed up.
7. Try writing a version that calls `prepare` on every request; describe differences in lifecycle organization, caching behavior, and observable overhead.
8. Add a range method reading up to 50 orders by `customer_id + order_day`, then add a second prepared statement. Never use a CQL query missing partition key components.
9. Try renaming a column in the test schema and explain why the query shape must be migrated/re-prepared rather than merely retried.
10. Describe the lifecycle when the Spring context shuts down and restarts, and explain why old `PreparedStatement` references must not be carried over to a new session.

**Success criteria:** the learner demonstrates the flow **long-lived `CqlSession` → reused `PreparedStatement` → new `BoundStatement` per request → execute**, explains node-level cache/preparation limits, and does not equate prepared statements with transactions, indexing, or consistency.

## 19. Self-check questions

1. Why are prepared statements well suited for queries with fixed structure whose parameter values change frequently?
2. How do `CqlSession`, `PreparedStatement`, and `BoundStatement` differ in role and lifecycle?
3. Where should a prepared statement be created in a Spring Boot application serving thousands of HTTP requests?
4. Why can the same `PreparedStatement` be used by many requests while the same set of bound values should not?
5. In Java driver 4.x, what happens if you discard the return value of `bound.setUuid(...)`?
6. Why doesn't calling `prepare` repeatedly necessarily mean a new network round-trip every time?
7. Should a prepared statement created on `catalogSession` be executed on `billingSession`?
8. What is the benefit of explicitly writing `app_ks.orders_by_id` in a prepared CQL query?
9. Why cannot `FROM ?` be used to bind a table name?
10. When a node restarts and loses prepared state, what situation can the driver and server encounter?
11. When a schema renames a column or changes its type, is simply re-preparing the old query enough?
12. Do prepared statements solve queries missing a partition key, hot partitions, or tombstones?
13. How do `LIMIT`, page size, and paging state differ for a prepared query?
14. Why must a `WriteTimeout` on a prepared `UPDATE` never be immediately interpreted as "nothing was written"?
15. Which tests and metrics should you use to prove that prepared statement reuse behaves as expected?

**Key takeaway:** **prepare stable CQL templates once within the `CqlSession` lifecycle, retain the `PreparedStatement` for reuse, and create a new `BoundStatement` for each parameter set**. Let Spring manage the session lifecycle, respect keyspace/cluster boundaries, and handle re-preparation when topology or schema changes. Prepared statements make parameterized CQL execution more efficient, but **do not replace query-driven table design, partition keys, consistency, paging, or distributed performance governance**.
