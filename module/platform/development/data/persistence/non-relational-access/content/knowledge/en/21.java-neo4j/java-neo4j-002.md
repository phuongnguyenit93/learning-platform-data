# Executing Parameterized Cypher and Reading Records

A Java service receives `customerId` from an API, looks up the customer in Neo4j, and returns their list of orders. An unsafe approach is concatenating input directly into the Cypher string: when a name contains quotes the query can fail, and malicious input containing Cypher syntax can alter query conditions. A durable approach is to **keep the query structure fixed, pass data via parameters**, execute within the proper session/transaction, and **map `Record`/`Value` to DTOs with type, null, and row-count checks**.

This is the topic **"Executing Parameterized Cypher and Reading Records"** in the **Java and Neo4j** chapter, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module covers how Java accesses NoSQL document, key–value, wide-column, and graph databases with MongoDB, Redis, Cassandra, and Neo4j; it also evaluates read/write design, indexing, consistency, transactions, scaling, and error handling. In Neo4j, querying graphs with Cypher is useful when following relationships, but the convenience of a graph does not replace **identity constraints, tenant authorization, parameterization, result bounds, and transaction management**.

After this lesson, learners will be able to:

- Write Cypher with `$parameter` instead of string concatenation, understanding value parameters and the limits when attempting to make labels, property names, or query structures dynamic.
- Create and manage `Driver`, `Session`, and `TransactionContext` with proper lifecycles; distinguish `executeRead`, `executeWrite`, and auto-commit.
- Use `Result`, `Record`, and `Value`; distinguish `single()`, `list()`, and `hasNext()/next()`, and check cardinality before mapping.
- Map numbers, strings, booleans, nulls, lists, maps, temporal values, and nodes/relationships/paths into Java DTOs; avoid relying on column order, `toString()`, or internal IDs.
- Design read/write queries scoped by `tenantId` and business keys; apply constraints, versioning, and idempotency under concurrency and retries.
- Handle pagination, batching with `UNWIND`, timeouts, unknown write outcomes, integration testing, and query plan optimization.

## 1. From Cypher to DTO: The Data Path

With Neo4j Java Driver 5.x/6.x using the common synchronous API, the read flow can be pictured as:

```text
HTTP / service input
  |
  +-- Validate business ID, tenant, cursor, limit
  |
  v
Fixed Cypher text + parameters (Map / Value)
  |
  v
Driver (long-lived) -> Session (per unit of work)
  |
  +-- executeRead(tx -> tx.run(query, params))
  |
  v
Result: stream of Records
  |
  +-- Record.get("alias"): Value
  +-- Check null / type / cardinality
  |
  v
DTO/domain view -> API response
```

Several layers are easily confused:

| Component | Role | What It Should Not Be Mistaken For |
| --- | --- | --- |
| `Driver` | Manages connection pool, routing, connection config, authentication | A new object created per query |
| `Session` | Execution context for database/routing/bookmarks | A default transaction spanning across requests |
| `TransactionContext` | Executes a group of statements inside a transaction function | An independent connection to MongoDB/Redis/Cassandra |
| `Result` | Query outcome consumable incrementally from Cypher | A `List<Record>` immediately loaded fully into RAM |
| `Record` | One result row consisting of returned columns | Automatically a node or relationship |
| `Value` | Typed value inside a column | Always a `String` or always present |
| DTO | Application output contract | Dependent on internal IDs or uncontrolled graph shapes |

`Record` is **one row of the result**, not necessarily equivalent to one node. For `RETURN c.customerId AS customerId, count(o) AS orderCount`, one record has two scalar columns. For `RETURN c, r, o`, one record contains graph values. A query can return **zero rows, one row, or many rows**; the repository must express expectations explicitly.

## 2. Cypher Parameters: Data and Syntax Are Two Separate Things

### 2.1. Wrong Approach: Concatenating Input into the Query

```java
// DO NOT USE: input is placed directly into Cypher code.
String query = "MATCH (c:Customer {customerId: '" +
    untrustedCustomerId + "'}) RETURN c";
var result = session.run(query);
```

A value containing `'` can break query syntax. Worse, if the input sits in an unguarded position, an attacker can alter query expressions/conditions. Do not try to fix this by manually replacing single quotes: you must **separate data values from the command string**.

### 2.2. Right Approach: Placeholders and Binding

```cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
RETURN
  c.customerId AS customerId,
  c.displayName AS displayName;
```

Java:

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class SafeCustomerQuery {
    private final Driver driver;
    private final String database;

    public SafeCustomerQuery(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public String findName(String authorizedTenant, String customerId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (c:Customer {" +
                    " tenantId: $tenantId, customerId: $customerId }) " +
                    "RETURN c.displayName AS displayName",
                    Map.of(
                        "tenantId", authorizedTenant,
                        "customerId", customerId
                    )
                );
                if (!result.hasNext()) {
                    return null;
                }
                String name = result.next()
                    .get("displayName").asString();
                if (result.hasNext()) {
                    throw new IllegalStateException(
                        "Business key did not identify a unique customer");
                }
                return name;
            });
        }
    }
}
```

The example assumes tenant and ID are already validated; `Map.of` rejects nulls. In production, obtain `authorizedTenant` from the **authentication context** rather than trusting an arbitrary caller-supplied tenant parameter. The query must have an appropriate index/unique constraint on `(tenantId, customerId)`. If `displayName` can be null, `asString()` is not a safe mapper: check `Value.isNull()` and decide on a fallback or nullable DTO. These topics are covered below.

### Why Do Parameters Improve Safety?

- Cypher text describes **structure**: MATCH node/relationship, WHERE, RETURN, ORDER BY.
- `$tenantId` and `$customerId` carry **values**, not Cypher fragments to parse.
- The driver sends values in Neo4j-supported types without requiring manual Java string escaping.
- A stable query shape benefits plan management and query caching within server support.

**Parameterization does not replace authorization.** A properly parameterized query without tenant bounds can still read another customer's data. Parameterization also does not make an unbounded graph traversal cheap.

## 3. Parameter Types: String, Number, Boolean, List, Map, Null, and Temporal

The Neo4j Java Driver converts supported Java values into Cypher values. For example:

```java
import java.time.ZonedDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

Map<String, Object> params = new HashMap<>();
params.put("tenantId", "T-1");
params.put("active", true);
params.put("minVersion", 7L);
params.put("customerIds", List.of("C-9", "C-10"));
params.put("cutoff", ZonedDateTime.now());
params.put("optionalNote", null);
params.put("criteria", Map.of("source", "crm"));
```

Useful value types are string, boolean, integer, floating-point, list, map, and temporal types. Do not arbitrarily pass complex Java entities as a node property: **a parameter can be a map/list**, whereas **Neo4j node/relationship properties** restrict allowed storable data types; not every nested map can be stored directly as a property.

### `Map.of(...)` and Null Values

`Map.of(...)` in Java rejects both null keys and null values. For optional fields:

```java
Map<String, Object> params = new HashMap<>();
params.put("tenantId", tenantId);
params.put("customerId", customerId);
params.put("note", noteOrNull);
```

In Cypher:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
SET c.note = $note
RETURN c.customerId AS customerId;
```

Setting a property to `null` is generally equivalent to **removing the property** in Cypher. Do not conflate "field omitted" with "field explicitly set to null" in a PATCH API. If you need to distinguish *missing* from *explicitly clear*, introduce a validated indicator flag or select a whitelisted query shape instead of letting a default null erase data.

### Numeric Type Safety

Cypher integers typically map to `long` in Java. Do not default to `int` for monetary minor units or IDs that can exceed 32-bit range. For values requiring decimal precision, **do not** treat floating-point as an exact currency type; use integer minor units with defined scale or an appropriate storage model. Never call `asLong()` if the stored data is actually a string that just "looks like a number."

### Lists as Parameters

```cypher
MATCH (c:Customer)
WHERE c.tenantId = $tenantId
  AND c.customerId IN $customerIds
RETURN c.customerId AS customerId;
```

`$customerIds` is a list of values, not a string built from `"'C-9','C-10'"`. Bound list lengths at the API layer: sending tens of thousands of business IDs into one query can cause unacceptable fan-out, memory usage, and latency.

## 4. Elements That Should Not Be Treated as Data Parameters

Parameters work well for **values** in `WHERE`, `SET`, `LIMIT`, `SKIP`, and permitted expressions. However, parameters cannot be viewed as a general way to substitute **arbitrary Cypher syntax fragments**.

**Wrong intent:**

```cypher
// $orderField is a value, not a column name injected into syntax.
MATCH (o:Order {tenantId: $tenantId})
RETURN o
ORDER BY $orderField;
```

Setting `$orderField="createdAt"` does not make the query equivalent to `ORDER BY o.createdAt`: the parameter here is a literal value, not automatically a property access expression.

### Whitelisting Query Shapes for Dynamic Sorting/Filtering

Java example:

```java
String orderBy = switch (requestedSort) {
    case "createdAt" -> "o.createdAt DESC, o.orderId ASC";
    case "total" -> "o.totalMinor DESC, o.orderId ASC";
    default -> throw new IllegalArgumentException("Unsupported sort");
};

String cypher =
    "MATCH (o:Order {tenantId: $tenantId}) " +
    "RETURN o.orderId AS orderId, o.status AS status " +
    "ORDER BY " + orderBy + " LIMIT $limit";
```

Here, `orderBy` is chosen strictly from **server-controlled constant strings**; user input is never concatenated directly as a Cypher fragment. You still need suitable indexes/plans and list bounds. Some Neo4j versions support forms of **dynamic labels/types** with specific syntax; support and index utilization depend on the version. Do not assume `MATCH (n:$label)` is valid label parameterization across all deployments.

Furthermore, never concatenate user-supplied database names, labels, relationship types, or property names without version-appropriate whitelisting/escaping. If multiple dynamic entity types are needed, define a set of predefined query shapes, which are easier to audit for authorization than an arbitrary query generator.

## 5. Initialize Driver Once, Session Per Unit of Work

With the Neo4j Java Driver, `Driver` is typically a **long-lived** object managing connections and routing. `Session` serves a single unit of work and must not be shared concurrently across arbitrary requests/threads.

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jConnectionFactory {
    public static Driver open(
            String uri, String username, String password) {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("NEO4J_URI is required");
        }
        Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(username, password));

        try {
            driver.verifyConnectivity();
            return driver;
        } catch (RuntimeException exception) {
            driver.close();
            throw exception;
        }
    }
}
```

A Spring service can register `Driver` as a singleton bean with a shutdown hook/destroy method. Never log credentials or URIs containing secrets, and never hardcode passwords. `neo4j://` URIs usually enable cluster routing, whereas `bolt://` usually targets a direct connection; choose scheme/TLS per deployment guidelines rather than guessing from the name. `verifyConnectivity()` is a smoke check, not proof that every read/write query and database permission is valid.

### Session with Database and Access Mode

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

public final class Neo4jSessionExamples {
    private final Driver driver;
    private final String database;

    public Neo4jSessionExamples(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public long countOrders(String authorizedTenant) {
        SessionConfig config = SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> tx.run(
                "MATCH (o:Order {tenantId: $tenantId}) " +
                "RETURN count(o) AS total",
                Map.of("tenantId", authorizedTenant)
            ).single().get("total").asLong());
        }
    }
}
```

The example uses `Map.of(...)` and declares the corresponding imports. The lesson presents code blocks separately to clarify the API; when integrating into a project, combine imports and members into actual classes.

`withDefaultAccessMode(READ)` is a routing hint for the session suitable for cluster/driver routing, **not an authorization mechanism**. Actual reads or writes still rely on account privileges, tenant filters, and proper transaction mode.

### Do Not Hold an Application-Wide Session

`Driver` can be reused to serve many requests. `Session` should be created per unit of work and closed with try-with-resources. Never hold a singleton `Session` and let multiple HTTP requests execute concurrently on it, nor return a `Result` that still depends on a closed session.

## 6. Result and Record: Know the Row Count Before Mapping

A Cypher query can return:

- Zero rows: entity does not exist, fails filters, or lacks permission per policy.
- One row: lookup by unique business key, or an aggregation like `count(...)`.
- Multiple rows: listing nodes/relationships/paths.

`Result` provides access to the result stream, while `Record` is **one row** with named columns. Do not pick a mapper merely because "the sample dataset happens to have one row."

### `single()`, `hasNext()/next()`, and `list()`

| API | Practical Meaning | Risk If Misused |
| --- | --- | --- |
| `result.single()` | Requires **exactly one** record; throws driver error otherwise | Unsuitable for optional lookups or lists |
| `result.hasNext()` / `result.next()` | Consumes incrementally, detects empty results | Forgetting to check for a second row when uniqueness is expected |
| `result.list(mapper)` | Loads all remaining records into a Java list and maps them | High memory usage if query is unbounded |
| `result.consume()` | Consumes remaining results and returns query summary | Treating execution summary as proof a business write committed |
| `result.keys()` | Column names in order | Designing APIs tied to column positions |
| `record.get("alias")` | Retrieves a column by alias | Alias must stay stable and spelled accurately |
| `record.get(index)` | Retrieves a column by position | Fragile if `RETURN` column order changes |

### Optional Lookup: Checking Strictly 0 or 1

```java
import java.util.Map;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;

public static String optionalCustomerName(
        org.neo4j.driver.TransactionContext tx,
        String tenantId, String customerId) {

    Result result = tx.run(
        "MATCH (c:Customer {" +
        " tenantId: $tenantId, customerId: $customerId }) " +
        "RETURN c.displayName AS displayName",
        Map.of("tenantId", tenantId, "customerId", customerId)
    );

    if (!result.hasNext()) {
        return null;
    }
    Record row = result.next();

    if (result.hasNext()) {
        throw new IllegalStateException(
            "Duplicate business key; verify unique constraint");
    }

    var name = row.get("displayName");
    return name.isNull() ? null : name.asString();
}
```

Returning `null` in this snippet illustrates an optional value. At the domain layer, it is usually better to return `Optional<CustomerView>` or a result type distinguishing `NOT_FOUND` from `FOUND_WITH_NULL_PROPERTY`. Also, in a multi-tenant graph, a 0-row result must mean **does not exist in the caller's scope**; never reveal another tenant's entity via error messages.

### `single()` When a Query Always Produces One Row

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN count(o) AS orderCount;
```

An ungrouped `count(o)` aggregation returns one record containing the count (even 0). In that case, `result.single().get("orderCount").asLong()` matches the cardinality. By contrast, `MATCH ... RETURN o` can return multiple rows, making `single()` the wrong choice.

## 7. Value: Check Type and Null Before Converting to Java

A `Record` contains Neo4j `Value` instances. Common methods include:

| Cypher/Neo4j Value | Java Driver API | Notes |
| --- | --- | --- |
| String | `asString()` | Does not handle null implicitly; value must match type |
| Integer | `asLong()`, sometimes `asInt()` | Watch out for 32-bit overflow |
| Float | `asDouble()` | Not suitable by default for currency |
| Boolean | `asBoolean()` | Distinguish null from false |
| List | `asList()` or `asList(mapper)` | Check element count, element types, and memory |
| Map | `asMap()` | Returned values may be nested and heterogeneous |
| Node | `asNode()` | Property graph node; internal ID is not a business ID |
| Relationship | `asRelationship()` | Relationship type, properties, endpoints |
| Path | `asPath()` | Can be very long; bound path length |
| Date/time | `asLocalDate()`, `asLocalDateTime()`, `asZonedDateTime()` per type | Do not turn every datetime into a zone-less UTC string |

### Distinguishing Null from a Default Value

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;

public record CustomerRow(
    String customerId,
    String displayName,
    Long lastPurchaseMinor
) {
    public static CustomerRow from(Record row) {
        Value id = row.get("customerId");
        Value name = row.get("displayName");
        Value amount = row.get("lastPurchaseMinor");

        if (id.isNull()) {
            throw new IllegalStateException("Missing customer business ID");
        }

        return new CustomerRow(
            id.asString(),
            name.isNull() ? null : name.asString(),
            amount.isNull() ? null : amount.asLong()
        );
    }
}
```

In this example, a nullable `Long` means **no recorded value**, whereas `0L` is a real value. Never call `asLong(0L)` on every nullable field if that erases the difference between "no transactions yet" and "total equals 0."

If an alias is not returned by the query, `row.get("alias")` and subsequent accessors can fail differently depending on the API/driver; design queries with explicit aliases, unit-test mappers, and never swallow all mapping errors to return `null`.

### Use Clear Aliases

**Recommended:**

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
RETURN
  o.orderId AS orderId,
  o.status AS status,
  o.version AS version,
  o.totalMinor AS totalMinor;
```

**Avoid** relying on columns named `o.status` or `RETURN o` for a DTO that only needs four fields. Simple, stable aliases make mappers easy to test and version; returning only needed fields also reduces data exposure.

## 8. A Complete Read Repository with DTOs and Business Keys

This example uses Java 17+ records and the synchronous Neo4j Java Driver API. The expected schema includes the constraint:

```cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

A repository:

```java
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderReader {
    private final Driver driver;
    private final String database;

    public Neo4jOrderReader(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public Optional<OrderView> findOne(
            String authorizedTenant, String orderId) {
        requireKey(authorizedTenant, "tenantId");
        requireKey(orderId, "orderId");

        SessionConfig config = SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    "MATCH (o:Order {" +
                    " tenantId: $tenantId, orderId: $orderId }) " +
                    "RETURN o.orderId AS orderId, " +
                    " o.status AS status, o.version AS version, " +
                    " o.totalMinor AS totalMinor",
                    Map.of(
                        "tenantId", authorizedTenant,
                        "orderId", orderId
                    )
                );

                if (!result.hasNext()) return Optional.empty();
                Record row = result.next();

                if (result.hasNext()) {
                    throw new IllegalStateException(
                        "Multiple orders for one business key");
                }
                return Optional.of(new OrderView(
                    row.get("orderId").asString(),
                    row.get("status").asString(),
                    row.get("version").asLong(),
                    row.get("totalMinor").asLong()
                ));
            });
        }
    }

    private static void requireKey(String v, String name) {
        if (v == null || v.isBlank()) {
            throw new IllegalArgumentException(name + " is required");
        }
    }

    public record OrderView(
        String orderId, String status, long version, long totalMinor
    ) {}
}
```

**Illustrative scope:** the code assumes the returned fields are required and stored with the expected types. Production code must account for account privileges, service-level tenant authorization, schema versions, null fields, behavior when the database is unreachable, and API error formatting. `totalMinor` uses integer minor currency units to avoid floating-point rounding.

If the source of truth for Order resides in MongoDB and Neo4j is only a graph projection, the method should be named/designed to reflect its **freshness contract**: `findOne` on the graph may not reflect an update just committed in MongoDB. Do not infer cross-store consistency merely because a query is parameterized.

## 9. Returning a List of Records: Bounding Results, Ordering, and Traversal

A graph query can return huge row counts when one customer is linked to tens of thousands of orders. Never call `list()` without bounds.

Example fetching at most 20 recent orders:

```cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN
  o.orderId AS orderId,
  o.status AS status,
  o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.orderId ASC
LIMIT $limit;
```

Checking tenant **on both Customer and Order** prevents returning transitive relationships across tenants. That still does not replace caller authorization; the backend must derive a valid `tenantId` from the request's identity.

Java:

```java
import java.util.List;
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jCustomerOrdersReader {
    private final Driver driver;
    private final String database;

    public Neo4jCustomerOrdersReader(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public List<OrderPreview> latest(
            String authorizedTenant, String customerId, int requestedLimit) {
        int limit = Math.max(1, Math.min(requestedLimit, 100));

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (c:Customer {" +
                    " tenantId: $tenantId, customerId: $customerId }) " +
                    "MATCH (o:Order)-[:PLACED_BY]->(c) " +
                    "WHERE o.tenantId = $tenantId " +
                    "RETURN o.orderId AS orderId, o.status AS status " +
                    "ORDER BY o.createdAt DESC, o.orderId ASC " +
                    "LIMIT $limit",
                    Map.of("tenantId", authorizedTenant,
                           "customerId", customerId, "limit", limit)
                ).list(row -> new OrderPreview(
                    row.get("orderId").asString(),
                    row.get("status").asString()
                ))
            );
        }
    }

    public record OrderPreview(String orderId, String status) {}
}
```

`limit` is an integer value parameter. The code returns a list bounded by `LIMIT`, rather than returning an open `Result` after the session closes. However, if there are **duplicate `PLACED_BY` relationships** to the same Order, the query can return duplicate orders. If an invariant requires one result per order, fix the relationship model/constraints or use `DISTINCT` while weighing cost and semantics.

### Why Can Large OFFSET/SKIP Be Expensive?

`SKIP $offset LIMIT $limit` can force the server to traverse and discard many rows before returning deep pages, especially with complex traversals/sorts. For large lists, **keyset/cursor pagination** on `(createdAt, orderId)` can be more efficient if supported by the query shape and plan. The cursor must bind to tenant, filters, sort order, limits, and tampering protection; never assume multiple pages read at different times form an immutable snapshot.

### LIMIT Does Not Fix Unbounded Traversals

A query like `MATCH p=(a)-[*]->(b) RETURN p LIMIT 20` may explore massive numbers of paths before picking 20. Constrain hop count, relationship types, indexed starting points, direction, and cardinality before relying on `LIMIT`. Never let clients specify unbounded path lengths in a query generator.

## 10. Mapping Lists, Maps, Nodes, Relationships, and Paths

### 10.1. Scalar Lists

Cypher:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
OPTIONAL MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN
  c.customerId AS customerId,
  collect(DISTINCT o.orderId) AS orderIds;
```

Java:

```java
import java.util.List;
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;

Record row = result.single(); // Inside callback with Result/transaction still open.
List<String> orderIds = row.get("orderIds").asList(Value::asString);
```

This is an illustrative snippet inside an active transaction where `result` is available; it is not a standalone Java class. `collect` can build a **huge list** if a customer has hundreds of thousands of orders: use it only when size is bounded, otherwise paginate rows and stream with backpressure. When `OPTIONAL MATCH` finds no Orders, `collect` typically excludes nulls; verify exact behavior for your actual query.

### 10.2. Map Projection

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
RETURN
  c {
    .customerId,
    .displayName,
    .tier
  } AS customer;
```

`row.get("customer").asMap()` returns a map of values converted to corresponding Java types. If you want a type-safe domain DTO, read explicit keys and check type/null instead of sending the raw map directly to an API response. A map projection is result data, not a managed Spring/JPA entity object.

### 10.3. Returning Node and Relationship

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[r:PLACED_BY]->(c)
RETURN o AS orderNode, r AS link, c AS customerNode
LIMIT 1;
```

Java inside the callback:

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.types.Node;
import org.neo4j.driver.types.Relationship;

Record row = result.single();
Node customer = row.get("customerNode").asNode();
Relationship relation = row.get("link").asRelationship();

String businessId = customer.get("customerId").asString();
String relationType = relation.type();
```

`Node`/`Relationship` expose property access and Neo4j element IDs. **Do not use `id(n)`/`elementId(n)` as a durable business key** exchanged with MongoDB, Redis, or other services; use stable business identifier properties such as `(tenantId, customerId)`. When working with multiple dynamic labels and relationship types, whitelist them to avoid privilege escalation or unexpected queries.

### 10.4. Path

```cypher
MATCH p = (c:Customer {tenantId: $tenantId, customerId: $customerId})
          -[:FOLLOWS*1..3]->(other:Customer)
WHERE other.tenantId = $tenantId
RETURN p AS path
LIMIT 10;
```

You can call `row.get("path").asPath()` and iterate nodes/relationships via the Neo4j Java Driver API. Never return whole paths containing sensitive properties directly over HTTP. A path may include intermediate nodes/edges belonging to other tenants even though **both endpoints** share a tenant; if strict isolation is required, constrain and validate the **entire path**, or design the graph so cross-tenant edges cannot exist outside policy.

## 11. Temporal and Special Types: Control Timezones and Empty Data

Cypher supports several temporal types: `date`, `localdatetime`, `datetime`, `time`, `duration`, etc. The Java Driver returns corresponding typed objects rather than always ISO strings.

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
RETURN
  o.createdAt AS createdAt,
  date(o.createdAt) AS createdDate;
```

Illustrative Java when `createdAt` is stored as a Neo4j `DateTime`:

```java
import java.time.LocalDate;
import java.time.ZonedDateTime;
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;

public static ZonedDateTime readCreatedAt(Record row) {
    Value value = row.get("createdAt");
    if (value.isNull()) {
        throw new IllegalStateException("createdAt is required");
    }
    return value.asZonedDateTime();
}
```

If the source data uses `localdatetime`, call `asLocalDateTime()`. Never arbitrarily attach UTC to a local timestamp that lacks a timezone. When using `datetime()`, define clearly which offset/zone timestamps carry and how they compare across services. For a legacy field stored as a string, `asZonedDateTime()` does not parse strings automatically; migrate the data or parse with validation.

Neo4j also has spatial point types. Only include them in DTOs after defining the CRS, coordinates, and serialization conventions; never treat a point as an arbitrary `lat/long` map while ignoring its CRS.

## 12. Parameterized Cypher Writes: MERGE, Optimistic Updates, and Record Handling

Important updates should guard **business key + expectedVersion** rather than reading and then writing across two separate requests.

### 12.1. Conditional Update

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
WHERE o.status = $expectedStatus
  AND o.version = $expectedVersion
SET
  o.status = $newStatus,
  o.version = o.version + 1,
  o.updatedAt = datetime()
RETURN
  o.orderId AS orderId,
  o.status AS status,
  o.version AS newVersion;
```

Java:

```java
import java.util.Map;
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderStateWriter {
    private final Driver driver;
    private final String database;

    public Neo4jOrderStateWriter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public Optional<TransitionReceipt> tryAdvance(
            String tenantId, String orderId,
            String expectedStatus, long expectedVersion,
            String newStatus) {
        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                var result = tx.run(
                    "MATCH (o:Order {" +
                    " tenantId: $tenantId, orderId: $orderId }) " +
                    "WHERE o.status = $expectedStatus " +
                    "AND o.version = $expectedVersion " +
                    "SET o.status = $newStatus, " +
                    "o.version = o.version + 1, " +
                    "o.updatedAt = datetime() " +
                    "RETURN o.orderId AS orderId, " +
                    "o.status AS status, o.version AS newVersion",
                    Map.of(
                        "tenantId", tenantId,
                        "orderId", orderId,
                        "expectedStatus", expectedStatus,
                        "expectedVersion", expectedVersion,
                        "newStatus", newStatus
                    )
                );
                if (!result.hasNext()) return Optional.empty();
                Record row = result.single();
                return Optional.of(new TransitionReceipt(
                    row.get("orderId").asString(),
                    row.get("status").asString(),
                    row.get("newVersion").asLong()
                ));
            });
        }
    }

    public record TransitionReceipt(
        String orderId, String status, long newVersion
    ) {}
}
```

`Optional.empty()` here simply represents **no row was updated**: the order may not exist, the tenant may be wrong, or there may be a status or version conflict. The application must classify outcomes according to the API contract and caller permissions. Input strings must be validated before `Map.of` and before use as keys. Allowed business transitions must be enforced in the domain layer rather than letting clients supply arbitrary `newStatus` values.

### 12.2. Idempotent Node Creation with MERGE and Constraints

```cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

```cypher
MERGE (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
ON CREATE SET
  o.status = $initialStatus,
  o.version = 1,
  o.createdAt = datetime()
RETURN o.orderId AS orderId, o.version AS version;
```

`MERGE` should rely on an **immutable key**; never put `status` or `displayName` inside the identifying pattern. A unique constraint protects against concurrent creation of nodes with the same business key. It does **not** automatically verify differing payloads or protect against two requests sharing an operation ID with different intents. If exactly-once business effects are needed, use an idempotency marker and check payload/version inside an appropriate transaction.

### 12.3. Do Not Substitute Query Summary for Business Outcome

`ResultSummary.counters()` can indicate graph changes (nodes created, properties set, etc.). However, it is **not** enough to explain why `MATCH` found no node, or to prove a transaction committed if you only called `consume()` inside a callback before commit completed. Critical write paths should return a **Record receipt** with business key/version or a structured outcome type.

## 13. executeRead, executeWrite, Auto-commit, and Transaction Retries

The Neo4j Java Driver provides two common execution styles:

- **Managed transactions**: `session.executeRead(tx -> ...)` and `session.executeWrite(tx -> ...)`. The driver manages begin/commit and can retry the transaction function on certain transient failures according to policy.
- **Auto-commit transactions**: calling `session.run(query, params)` directly. Suitable for simple operations in designed cases, provided you consume the result and understand commit/error behavior.

### Why Map DTOs Directly Inside the Transaction Callback?

```java
try (Session session = driver.session(
        SessionConfig.forDatabase(database))) {
    return session.executeRead(tx -> {
        return tx.run(
            "MATCH (o:Order {tenantId: $tenantId}) " +
            "RETURN o.orderId AS orderId LIMIT $limit",
            Map.of("tenantId", tenantId, "limit", 50)
        ).list(row -> row.get("orderId").asString());
    });
}
```

This snippet sits inside a method with `driver`, `database`, `tenantId`, and an appropriate return type. It returns a mapped `List<String>` **before the transaction/session closes**.

Do not do the following:

```java
// WRONG lifecycle: Result may still depend on closed tx/session.
Result queryOrders() {
    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run("MATCH (o:Order) RETURN o LIMIT 100"));
    }
}
```

A still-streaming `Result` must never outlive a completed transaction boundary; this code also lacks tenant filtering. Return DTOs/lists/paged responses, or use a stream/reactive mechanism with an explicitly managed lifecycle per the corresponding API.

### Transaction Callbacks Can Be Re-invoked

Wrong example:

```java
session.executeWrite(tx -> {
    tx.run("MERGE (o:Order {orderId: $id})",
        Map.of("id", orderId)).consume();

    paymentGateway.charge(card, amount); // Side effect outside Neo4j!
    return null;
});
```

When the driver retries the callback due to a transient error, `paymentGateway.charge(...)` can run again. Moreover, the Neo4j transaction cannot roll back the payment charge at the gateway. Call external systems **outside the callback** via a business protocol with idempotency/outbox/saga, never placing non-idempotent side effects inside a transaction function.

### A Timeout Does Not Prove a Write Did Not Commit

```text
T0  Java sends Cypher update.
T1  Neo4j applies changes and processes commit.
T2  Response is lost / network times out.
T3  Java sees an exception.
T4  Client may not know whether the commit succeeded.
```

If you retry `CREATE (:OrderPaidEvent {...})` with a new ID, you can create duplicate events. You need a stable `operationId`, unique business keys, a record marker, and reconciliation when commit outcome is unclear. Read-only queries are easier to retry, though they still require deadlines/backoff and protection against cluster retry storms.

### Causal Consistency

In a Neo4j cluster, use transactions/bookmarks per Java Driver semantics to support **read-your-writes** when switching nodes/sessions. Parameterizing Cypher alone does not ensure a freshly queried replica already has changes from another writer. When reading after writing on another instance, use bookmark propagation or an architecture-appropriate minimum version rather than assuming read routing always sees the latest state.

## 14. UNWIND: Passing Batch Data via One Parameter Instead of N Queries

When receiving a small batch of events/orders, sending queries in a loop creates N round trips. Cypher `UNWIND` expands a list parameter into multiple pipeline rows:

```cypher
UNWIND $orders AS row
MERGE (o:Order {
  tenantId: row.tenantId,
  orderId: row.orderId
})
ON CREATE SET
  o.createdAt = datetime(),
  o.status = row.status,
  o.version = row.version
RETURN o.orderId AS orderId;
```

Java:

```java
import java.util.List;
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderBatchWriter {
    private final Driver driver;
    private final String database;

    public Neo4jOrderBatchWriter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public List<String> createMissing(
            List<Map<String, Object>> validatedRows) {
        if (validatedRows.size() > 500) {
            throw new IllegalArgumentException("Batch too large");
        }

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx ->
                tx.run(
                    "UNWIND $orders AS row " +
                    "MERGE (o:Order {" +
                    " tenantId: row.tenantId, orderId: row.orderId }) " +
                    "ON CREATE SET o.status = row.status, " +
                    "o.version = row.version, o.createdAt = datetime() " +
                    "RETURN o.orderId AS orderId",
                    Map.of("orders", validatedRows)
                ).list(r -> r.get("orderId").asString())
            );
        }
    }
}
```

`validatedRows` holds service-validated data; each row must have valid non-null business keys and belong strictly to authorized tenants. The list must be bounded before allocation; 500 is merely an **illustrative threshold**, not a standard Neo4j limit. For operations with side effects, batching does not automatically provide event-ID idempotency or exactly-once semantics; schema and protocol design are still required.

**What to avoid:** a huge batch consumes heavy memory, holds transactions open long, and increases contention. If millions of records are needed, chunk them with checkpoints and observe per-chunk results. If the whole batch must be all-or-nothing, verify transaction limits; otherwise define partial completion and reconciliation clearly.

### Duplicate Keys Within the Same Batch

If `$orders` has two rows with the same `(tenantId, orderId)` but different `status`, `MERGE` matches the same node; `ON CREATE SET` runs only upon creation, and which row wins or is ignored depends on the query and order. The application should deduplicate/validate **by business key** before sending and define conflict resolution for mismatched payloads rather than leaving it ambiguously to `MERGE`.

## 15. Performance, Query Plans, and Controlling Returned Data

Parameter binding makes code safer, yet queries can still be slow due to missing indexes/constraints, explosive traversals, sorting, and large `collect` operations.

### Indexes/Constraints on Business Keys

```cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;

CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

When queries start from a customer/order via these key tuples, unique lookups provide good entry points. Do not create an extra index duplicating the exact same constraint without reason; a unique constraint already provides a backing index per Neo4j semantics.

### EXPLAIN, PROFILE, and Indicators

```cypher
EXPLAIN
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (o:Order)-[:PLACED_BY]->(c)
RETURN o.orderId AS orderId
LIMIT 20;
```

`EXPLAIN` shows the plan without running the query. `PROFILE` executes the query and produces runtime statistics; do not run `PROFILE` on sensitive write queries in production just to inspect a plan. When testing from Java, provide realistic parameter shapes or use a test environment.

| Signal | Meaning |
| --- | --- |
| Unique/index seek | Is an appropriate lookup path used? |
| NodeByLabelScan / AllNodesScan | Is it scanning many nodes due to a missing key/index? |
| Estimated vs actual rows | Is the planner misestimating cardinality? |
| Expand / VarLengthExpand | Do 1:N or multi-hop traversals explode intermediate results? |
| Sort / Eager / aggregation | How many intermediate rows/bytes must the query retain? |
| `dbHits`, rows, memory | Does the query path fit actual load? |
| Java P95/P99 latency | How much do round trips and pool queues contribute? |

### Do Not Return the Whole Graph to the API

`RETURN c` can leak sensitive properties if a serializer dumps every property. For public APIs, prefer scalar aliases/DTOs with whitelisted fields. Never log full `Record.toString()` or `Value.toString()` in production: they can contain emails, addresses, tokens, or sensitive relationships. For tracing, log query name, latency, row count, and a sanitized operation ID, not payloads.

### Parameters Are Not a Substitute for Schema Optimization

`MATCH (o:Order) WHERE o.status = $status RETURN o` can still scan massive data even when `$status` is properly bound. Optimization requires selective indexes/filters/graph traversals, bounded results, and realistic data; parameterization solves **one class** of problems.

## 16. Java/Neo4j Errors: Classify Before Retrying

| Symptom | Common Cause | Action to Consider |
| --- | --- | --- |
| Zero records | Entity absent from scope / does not match filter | Return NOT_FOUND or empty per API; do not treat as an outage |
| `single()` encounters multiple records | Wrong query cardinality or missing uniqueness | Flag data-integrity error; check constraints |
| `ValueException` or conversion error | Null column / wrong type / wrong alias in mapping | Fix schema, migration, or mapper; do not blindly retry |
| Syntax/query error | Invalid Cypher or version mismatch | Fix the query; do not retry infinitely |
| Constraint violation | Duplicate business-key node/relationship | Compare business key/payload; separate replay from conflict |
| Authorization failure | Missing DB privileges or wrong tenant filter | Fix permissions/query; never return out-of-scope data |
| Transient transaction error | Lock contention / routing / leadership or fleeting error | Retry per driver policy with idempotent callback |
| Result/network timeout | Unknown how far the server processed the request | If write, hold UNKNOWN until reconciled |
| Database unavailable / routing failure | Cluster/node/endpoint or TLS/auth/config | Use bounded deadlines/backoff, monitor failover |
| Out-of-memory from `list()` | Query missing LIMIT or huge collect/path | Change query/pagination rather than just increasing heap |

Never catch every exception and return an empty string/list: that erases the difference between "customer does not exist," "broken query," and "server unavailable." For updates, an error after commit may mean an **indeterminate outcome**, so the caller must not assume the transaction rolled back.

### An Illustrative Outcome Contract

```java
public sealed interface UpdateOutcome
        permits UpdateOutcome.Applied,
                UpdateOutcome.NotMatched,
                UpdateOutcome.Unknown {
    record Applied(String businessId, long newVersion)
            implements UpdateOutcome {}
    record NotMatched(String reasonCode)
            implements UpdateOutcome {}
    record Unknown(String operationId)
            implements UpdateOutcome {}
}
```

`NotMatched` means the query executed and no row satisfied the conditions; do not confuse it with a Neo4j exception or lost connection. `Unknown` requires a lookup path by `operationId`/source rather than being treated as "definitely failed."

## 17. Testing from Query to Record: Do Not Only Mock the Driver

A mapper unit test can use mocked records/values, but proving that the driver, Cypher, constraints, and transactions actually align requires integration tests against the matching Neo4j version.

### Test Matrix

| Test | Data / Scenario | Oracle |
| --- | --- | --- |
| String parameter with quotes | `customerId` with valid special characters | Query does not break syntax; data remains a value |
| Payload intentionally containing Cypher | Input resembling query syntax | Does not alter WHERE/CREATE unexpectedly |
| Tenant isolation | Same customer ID in T-1 and T-2 | Returns only the authenticated tenant's record |
| Entity not found | Non-existent lookup key | Optional.empty/NOT_FOUND, does not throw via misuse of `single()` |
| Unexpected multiple records | Duplicate nodes from legacy data | Mapper detects it; constraint migration addresses it |
| Null/missing field | `displayName` absent, `version` absent | Does not silently cast errors or pick wrong defaults |
| Type mismatch | `version` stored as string instead of integer | Reports clear mapping/schema error |
| Numbers exceeding `int` | Large long | `asLong()` preserves value without overflow |
| Temporal with timezone | `datetime` + `localdatetime` | Maps according to type and timezone policy |
| List/map/nodes/path | Query returns nested values | DTO bounds size and fields |
| 1:N lookup | Customer with many orders | `list()` returns accurately within bounds |
| Dynamic sort | Input field outside whitelist | Rejected; no arbitrary fragment concatenation |
| MERGE replay | Repeated calls with same business key | Only one node within constraint scope |
| Two writers with same version | Concurrent conditional updates | No two state transitions with the same expectedVersion succeed |
| UNWIND with duplicates | Two rows sharing key but differing payload | Prevalidation/conflict policy handles it |
| Timeout after write | Drop response in test proxy | UNKNOWN; no blind side-effect retry |
| executeWrite callback retry | Inject eligible transient error | Does not send email/charge outside DB inside callback |
| Session lifecycle | Read after closing session / unconsumed result | Test catches it and fixes by mapping DTO inside callback |
| Index/EXPLAIN | Sufficiently large dataset | Query plan uses expected lookup path |
| Causal read | Write then read on another node/session | Bookmark/causal context contract verified |

### Recommended Integration Test Steps

1. Start the target Neo4j test database/version and create unique constraints on `(tenantId, customerId)` and `(tenantId, orderId)`.
2. Seed two tenants sharing the same business IDs but with different names/statuses.
3. Test `findOne` with normal input, input containing quotes/Unicode characters, and null/missing fields.
4. Run two concurrent writers with the same `expectedVersion`, coordinated by a barrier in the test harness if needed.
5. Assert that only one valid transition succeeded; re-read the source after transactions finish.
6. Test that `executeRead` returns mapped DTOs without keeping a `Result` alive outside the session.
7. Inject a network failure after write/commit, record the operationId and verification state; do not treat timeout as rollback.
8. Inspect `EXPLAIN`/metrics on a representative node/relationship distribution, measuring P95/P99 and memory.

**Do not** run failover/leader-kill tests on a shared production database. Single-node tests verify parameter binding, Record mapping, and constraints, whereas routing, bookmarks, and failover require an appropriate topology. When commit outcome lacks sufficient proof, the test must report **INCONCLUSIVE** instead of guessing PASS/FAIL.

## 18. Comprehensive Scenario: Java Reading the Order Graph and Syncing from MongoDB

A system has:

- MongoDB as the authoritative source for orders and outbox events.
- Redis holding caches, Cassandra storing partitioned event history.
- Neo4j as a graph projection storing `Customer`, `Order`, and `PLACED_BY`.
- Each tenant has its own `customerId` and `orderId`, which may collide with IDs of other tenants.
- Outbox events can be replayed, delayed, or arrive out of order; graph data may lag behind MongoDB.

APIs to support:

```text
GET /customers/{customerId}/orders?limit=20
GET /orders/{orderId}
POST /internal/graph/apply-order-event
```

### Exercises

1. Write two constraints `customer_key` and `order_key` on `(tenantId, businessId)`. Explain why `elementId(n)` must not be used as an ID passed to other services.
2. Write parameterized Cypher for `GET /orders/{id}` returning `orderId`, `status`, `version`, and `totalMinor` under fixed aliases. Do not concatenate input.
3. Write Java Neo4j Driver code using `executeRead`, `Record.get("alias")`, `asLong()`, `asString()`, and `Optional.empty()`; distinguish zero rows from mapping errors.
4. Write a `Customer → Order` query with tenant scoping on both nodes, sorted by `createdAt`, limited to at most 20 rows. When duplicate relationships exist, explain the impact on counts and pages.
5. Choose how to map Neo4j datetime `createdAt` to a Java temporal type with a timezone policy rather than blindly parsing strings.
6. Design an `executeWrite` transaction using `MERGE` by business key and an `AppliedEvent(eventId)` unique marker; explain replay with the same event ID but a different payload hash.
7. Write an `UNWIND $orders` batch, bound the row count, and detect duplicate business keys within the batch.
8. Propose a safe dynamic sort API: whitelist `createdAt`/`totalMinor` without concatenating user-supplied Cypher fragments.
9. Design tests for injection, null, wrong types, two writers, timeout after commit, stale graph reads, and read-your-writes with bookmarks.
10. Explain why a Neo4j query reading `status="PAID"` does not by itself prove MongoDB/Redis/Cassandra are synchronized in the same transaction; propose watermarks/reconciliation from the source.

### Reference Guidance

- **Query parameters** are used for all caller-supplied values; dynamic structural choices are selected from predefined query templates/whitelists.
- **Driver** is a long-lived resource; **Session** spans a unit of work, and transaction functions keep `Result` within scope and return mapped DTOs.
- **Record** is a single row; `single()` is used only when exactly one row is expected, `list()` must be bounded, and `Value.isNull()` is checked before typed accessors for optional fields.
- **Unique constraints** protect tenant-scoped business identity; `MERGE` uses only immutable keys, and event markers/versions distinguish replays and out-of-order updates.
- **Unknown write outcomes** must not be interpreted as rollbacks; query the idempotency marker or source before deciding to retry. A successful Neo4j consumer protects only the Neo4j transaction, not cross-store ACID across MongoDB/Redis/Cassandra.
- **Performance** requires indexes on business keys, checking graph fan-out, sorts, and list sizes; run `EXPLAIN`/`PROFILE` on representative data instead of assuming a working query is fast.

**Key takeaway:** In Java Neo4j, **parameterized Cypher** protects the boundary between *query structure* and *data values*, while **`Result → Record → Value → DTO`** defines how the application interprets typed results and row counts. Both must live inside proper session/transaction scopes, with control over business keys/tenants, retries, and graph freshness. A safe query is only considered correct when it **does not leak data, mis-map values, multiply effects, and satisfies business requirements under concurrency and failures**.
