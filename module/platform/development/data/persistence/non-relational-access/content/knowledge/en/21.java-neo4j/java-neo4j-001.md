# Driver Initialization, Session Creation, and Properly Scoped Resource Management

## 1. A Java Application Can Use Neo4j with Correct Queries but the Wrong Lifecycle

A Java API reads customer–product relationships with Cypher:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PURCHASED]->(p:Product)
RETURN p.id AS productId, p.name AS productName
ORDER BY productName
LIMIT $limit;
~~~

This query may run properly when tested in Neo4j Browser, yet the Java implementation still fails if:

- Every HTTP request creates a new `Driver`, then forgets to close the connection pool.
- A service holds a `Session` in a singleton field and lets multiple threads call it concurrently.
- A `Result` object is returned out of a method and the session is closed before the caller reads the records.
- A transaction is not closed when an exception occurs, leaving resources or work dangling.
- A transaction function with retry support sends emails or increments counters outside Neo4j inside the callback.
- Queries always go through a URI or database that does not match the topology, causing incorrect read/write routing.
- Millions of results are collected into a `List`, exhausting the heap even though every Cypher statement is valid.

This lesson belongs to the **Java and Neo4j** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module teaches how Java applications access NoSQL document, key–value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j, and covers trade-offs in driver selection, read/write design, indexing, consistency, transactions, scaling, and error handling. The direct focus here is **initializing the Java Neo4j Driver, using Sessions, and properly closing related resources**.

After studying this lesson, you will be able to:

1. Distinguish the lifecycles of **`Driver` / connection pool / `Session` / `Transaction` / `Result`**.
2. Create a shared `Driver`, authenticate, and verify connectivity according to deployment configuration.
3. Create short-lived `Session` instances with a database, access mode, and causal bookmarks when needed.
4. Write `executeRead`, `executeWrite`, auto-commit, and explicit transactions with proper boundaries.
5. Map records to DTOs while resources are still open, avoiding returning a lazy result outside the scope.
6. Design retry-safe callbacks, and use parameters and unique constraints to protect correctness.
7. Set timeouts, manage pooling, monitor errors, shut down cleanly, and test under load and concurrency.

> **Quick rule of thumb:** One `Driver` shared across the application; one fresh `Session` per short unit of work; transactions stay within the session scope; a `Result` must be read/consumed while its corresponding transaction or session is still valid.

## 2. Resource Map in the Java Neo4j Driver

### 2.1. Relationships Between Objects

~~~mermaid
flowchart TD
    APP["Java application lifecycle"]
    D["Driver — thread-safe, reusable"]
    P["Connection pool / routing metadata\nmanaged by Driver"]
    REQ1["HTTP request A"]
    REQ2["HTTP request B"]
    S1["Session A — short-lived"]
    S2["Session B — short-lived"]
    T1["Transaction A"]
    T2["Transaction B"]
    R1["Result / Record"]
    R2["Result / Record"]
    DTO["Immutable DTO / response"]
    APP --> D --> P
    REQ1 --> S1
    REQ2 --> S2
    D -.-> S1
    D -.-> S2
    S1 --> T1 --> R1 --> DTO
    S2 --> T2 --> R2 --> DTO
~~~

| Object | Recommended Scope | Thread Safety / Responsibility | When to Close? |
|---|---|---|---|
| `Driver` | Singleton per application / Neo4j cluster identity | Designed to be shared across threads; manages pool, routing, authentication | When the application shuts down or driver config changes |
| Connection pool | Internal to `Driver` | Managed by Driver, not where the app holds individual sockets | Follows the driver lifecycle |
| `Session` | One request, one use case, or one short unit of work | **Must not** be shared across threads; holds database/access/bookmark config | `try-with-resources` directly inside the method/service |
| Managed transaction | Inside `session.executeRead/executeWrite` | Driver manages commit/rollback/retry per contract | Driver ends it when the callback completes or fails |
| Explicit `Transaction` | Inside one session and a clearly bounded execution branch | Caller controls commit/rollback; avoid passing across threads | `try-with-resources` and explicit commit/rollback |
| `Result` / `Record` | Within the active scope of the query/transaction | Results may be fetched **on demand**; may hold stream/cursor resources | Consume or map before closing the corresponding scope |
| Immutable Java DTO | Safe to return after the session closes | Contains only application-needed values, holds no lazy handles | Follows the request/consumer lifecycle |

A `Session` **does not correspond to a fixed dedicated TCP connection** for its entire lifetime and does not necessarily open a network connection when `driver.session()` is called. The driver/pool may allocate or borrow a connection when executing a query; the exact behavior depends on the API, routing, and version.

### 2.2. Lifecycle Relationship: Nested Scopes

~~~text
Application startup:
    create Driver
    verifyConnectivity()

For each HTTP request or bounded unit of work:
    try (Session session = driver.session(config)):
        session.executeRead(tx -> ... consume/map Result ...)
        or session.executeWrite(tx -> ... consume/map Result ...)
        return immutable DTO

Application shutdown:
    driver.close()
~~~

The key decision is *which resource is shared* and *which resource must be closed quickly*. The Driver should live long to reuse the connection pool; creating a Session is cheap as an abstraction but must be closed; Result must not "leak" outside its scope.

## 3. Choosing URI, Authentication, Database, and Connection Configuration

### 3.1. Routing URI and Direct Connection

Common URI forms:

| Example URI | General Meaning | When to Consider |
|---|---|---|
| `neo4j://host:7687` | Neo4j routing scheme | Cluster/topology with proper routing, driver needs to discover read/write servers |
| `neo4j+s://host:7687` | Routing with TLS and certificate verification per system policy | Environments using trusted certificates, properly configured deployments |
| `bolt://host:7687` | Direct Bolt connection to a single endpoint | Single-node Neo4j or intentional direct infrastructure |
| `bolt+s://host:7687` | Direct Bolt with TLS and certificate verification per system policy | Direct endpoint requiring encryption/verification |

These URIs are illustrative only. Do not choose a URI simply because a configuration "seems to work" while ignoring cluster routing, failover, load balancers, TLS, server version, and actual deployment policy.

**Security note:** Never put usernames/passwords directly into source code, Cypher queries, or logs. Use a secret manager/environment/protected configuration; production deployments should use TLS with proper certificate validation. Do not disable certificate verification just to bypass configuration errors.

### 3.2. The Driver Does Not Know Which Database a Query Should Target Unless Explicitly Configured

Neo4j has the concept of databases within a DBMS. Many environments have a default database, but you should not implicitly rely on the default database if business data must be accessed in a specific database.

~~~java
import org.neo4j.driver.SessionConfig;

SessionConfig sessionConfig = SessionConfig.builder()
        .withDatabase("commerce")
        .build();
~~~

`"commerce"` is only an example database name; the database must exist and the account must have access permissions. Different Neo4j editions/deployments have different database limits and management policies. In an environment that only has `neo4j`, replace it with the right database name rather than creating one ad hoc.

### 3.3. Parameterization Does Not Mean Selecting Arbitrary Label/Database Names from the Client

In Cypher:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
RETURN c.name AS name;
~~~

`$tenantId` and `$customerId` are **value parameters**, which separate data from syntax and facilitate query plan reuse. However, structural elements such as labels, relationship types, property keys, or application-selected databases must be controlled via allowlists/server logic; never accept raw Cypher queries or arbitrary expressions from an HTTP request to concatenate into strings.

## 4. Initializing the Driver Exactly Once and Closing It Under Control

### 4.1. Java 17 Example Using the Neo4j Java Driver

The snippet below uses the `org.neo4j.driver.*` API common in Neo4j Java Driver 5.x/6.x. Match your dependency version accurately to the project environment; options and defaults can vary across versions.

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class Neo4jDriverProvider implements AutoCloseable {
    private final Driver driver;

    public Neo4jDriverProvider(
            String uri,
            String username,
            String password
    ) {
        Objects.requireNonNull(uri);
        Objects.requireNonNull(username);
        Objects.requireNonNull(password);

        Config config = Config.builder()
                .withMaxConnectionPoolSize(50)
                .withConnectionAcquisitionTimeout(
                        10, TimeUnit.SECONDS)
                .withConnectionTimeout(
                        5, TimeUnit.SECONDS)
                .withMaxTransactionRetryTime(
                        15, TimeUnit.SECONDS)
                .build();

        Driver created = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password), config);

        try {
            created.verifyConnectivity();
        } catch (RuntimeException ex) {
            created.close();
            throw ex;
        }
        this.driver = created;
    }

    public Driver driver() {
        return driver;
    }

    @Override
    public void close() {
        driver.close();
    }
}
~~~

**Explanation:**

- `GraphDatabase.driver(...)` creates a driver that manages connections; do not call it again per query.
- `verifyConnectivity()` helps **detect early** misconfigured connectivity/authentication, but **does not guarantee the database will remain available in the future**. An instance may succeed at startup and lose network connectivity later.
- A max pool size of 50 connections and an acquisition timeout of 10 seconds are **illustrative parameters**. Tune them based on concurrency, maximum request rate, DB workload, and benchmarks; do not apply fixed numbers across every service.
- `withConnectionTimeout` governs connection establishment; it is **not synonymous** with the deadline for the entire transaction or HTTP request.
- `withMaxTransactionRetryTime` bounds the retry window for managed transactions per driver policy; it **does not automatically make a transaction idempotent**.
- If verification fails, the code closes the newly created driver before throwing the error, avoiding leaking resources along a failed startup path.
- Credentials/secrets and URIs must come from a secure source. Never log passwords or connection strings containing sensitive data.

### 4.2. Application Scope Differs from HTTP Request Scope

~~~mermaid
sequenceDiagram
    participant Boot as Application startup
    participant D as Neo4j Driver
    participant A as Request A
    participant B as Request B
    participant DB as Neo4j server
    Boot->>D: Create once + verifyConnectivity
    par Concurrent requests
        A->>D: session()
        A->>DB: executeRead
        DB-->>A: DTO
        A->>D: close Session A
    and
        B->>D: session()
        B->>DB: executeWrite
        DB-->>B: outcome
        B->>D: close Session B
    end
    Boot->>D: close() at shutdown
~~~

`Driver` is shared between A and B because it is thread-safe. `Session A` and `Session B` are **two separate objects**, never to be used as one shared session across all requests.

### 4.3. Anti-pattern: Creating a Driver Inside Every Method

~~~java
// Do not initialize a new driver for every read.
public String badRead(String uri, String user, String password) {
    try (Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password));
         var session = driver.session()) {
        return session.run("RETURN 'ok' AS value")
                .single()
                .get("value")
                .asString();
    }
}
~~~

The example above closes the driver, so it is not a persistent leak, yet every request still has to set up a driver/pool and can incur significant overhead. If you forget `close()`, the consequences are worse: leaked connections/sockets and resources. The right approach is to **inject a shared driver into the repository**.

## 5. Session: Create Per Unit of Work, Never Share Across Threads

### 5.1. What Configuration Does a Session Carry?

A Session can be bound to:

- **Database** to access, e.g., `commerce`.
- **Access mode** so the driver routes read/write appropriately (not an authorization mechanism).
- **Bookmark or bookmark manager** for subsequent reads after a write when causal consistency is required.
- Session-level options supported by the driver version.

~~~java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

SessionConfig config = SessionConfig.builder()
        .withDatabase("commerce")
        .withDefaultAccessMode(AccessMode.READ)
        .build();

try (Session session = driver.session(config)) {
    // A read scope, closed promptly after mapping to a DTO.
}
~~~

Access mode hints the driver to route/query appropriately within the topology. It is **not an ACL**: real permissions must be enforced through Neo4j authentication/authorization, application tenant boundaries, and queries. Calling a write inside a read-configured session can fail due to routing/transaction mode.

### 5.2. Why Must a Session Not Be a Field on a Singleton Service?

Wrong:

~~~java
public final class BadGraphRepository {
    private final Session session;

    public BadGraphRepository(Driver driver) {
        // Session is shared across all requests.
        this.session = driver.session();
    }

    public long count() {
        return session.run("MATCH (n) RETURN count(n) AS total")
                .single()
                .get("total")
                .asLong();
    }
}
~~~

Under concurrent requests, this class shares a non-thread-safe `Session`, easily causing transaction/result interference and leaving the session with an unbounded lifecycle. If the repository is a singleton (e.g., a Spring bean), **inject `Driver`, not a singleton `Session`**.

Right:

~~~java
public final class BetterGraphRepository {
    private final Driver driver;

    public BetterGraphRepository(Driver driver) {
        this.driver = driver;
    }

    public long count() {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                    tx.run("MATCH (n) RETURN count(n) AS total")
                            .single()
                            .get("total")
                            .asLong());
        }
    }
}
~~~

In real endpoints, avoid a whole-graph `MATCH (n)` without tenant/domain bounds; the count example above only illustrates a scoped session, not a multi-tenant production query pattern.

### 5.3. Can One Session Be Created for Multiple Related Queries?

Yes, if a **short, clearly bounded unit of work** requires multiple sequential queries/transactions. However, do not keep a session open for an entire user login session or across multiple HTTP requests just to save lines of code.

A use case can do:

~~~text
Open session for one request
  executeRead(query A)
  executeRead(query B)
  compose DTO
Close session
~~~

Independent queries A and B **do not automatically form a consistent snapshot** just because they share the same session. If business logic requires reading multiple things within **one transaction**, put them in the same managed read transaction; if bookmarks are needed across multiple sessions, handle them explicitly.

## 6. Managed Transactions: `executeRead` and `executeWrite`

### 6.1. Why Use Transaction Functions?

The Java Driver lets you run read/write logic inside a callback:

~~~java
var dto = session.executeRead(tx -> {
    var result = tx.run(
            "MATCH (c:Customer {tenantId: $tenantId, id: $customerId}) " +
            "RETURN c.name AS name",
            java.util.Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId));

    return result.single().get("name").asString();
});
~~~

The driver manages the transaction scope and can retry the callback for certain transient errors according to its retry policy. This reduces commit/rollback boilerplate, which is also why **the callback must not perform side effects outside Neo4j that are unsafe to repeat**.

Key points to remember:

- Use `executeRead` for reads and `executeWrite` for writes to support proper routing.
- The callback may be invoked **multiple times** when the driver retries; do not send emails, issue HTTP charges, call Redis `INCR`, or generate new IDs on each invocation.
- Results must be mapped/consumed **inside the callback**; never return a lazy `Result` out of it.
- When the callback throws an exception, the driver handles the transaction according to managed transaction and retry policy mechanics; do not assume every error triggers a retry.
- Maintain an application deadline, and a separate transaction timeout if the SLA requires it; do not rely solely on max retry time.

### 6.2. Java Repository Reading and Mapping DTOs Within Transaction Scope

Data design: node `:Customer` has `tenantId`, `id`; node `:Product` has `id`/`name`; relationship `:PURCHASED` connects customer to product.

~~~java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class CustomerGraphReader {
    public record ProductSummary(String id, String name) {}

    private final Driver driver;
    private final String database;

    public CustomerGraphReader(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public List<ProductSummary> recentProducts(
            String authenticatedTenantId,
            String customerId,
            int limit
    ) {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("limit must be 1..50");
        }
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(customerId);

        SessionConfig config = SessionConfig.builder()
                .withDatabase(database)
                .withDefaultAccessMode(AccessMode.READ)
                .build();

        String cypher =
                "MATCH (c:Customer {tenantId: $tenantId, id: $customerId}) " +
                "-[:PURCHASED]->(p:Product) " +
                "RETURN p.id AS productId, p.name AS productName " +
                "ORDER BY productName LIMIT $limit";

        try (Session session = driver.session(config)) {
            return session.executeRead(tx ->
                    tx.run(cypher, Map.of(
                            "tenantId", authenticatedTenantId,
                            "customerId", customerId,
                            "limit", limit))
                    .list(row -> new ProductSummary(
                            row.get("productId").asString(),
                            row.get("productName").asString())));
        }
    }
}
~~~

This is a synchronous example using the Neo4j Java Driver. `list(mapper)` materializes **at most limit=50** records inside the callback, creates immutable DTOs, and only then closes the session. For large datasets, do not replace `LIMIT` with an unbounded `list()`; see the section on streaming.

**Query limitation:** A `Product` node may be shared across tenants or belong to a specific tenant. If product data has tenant boundaries, add `p.tenantId = $tenantId` or an appropriate authorization model. Filtering the customer by tenant does not automatically guarantee all adjacent nodes are permitted to be displayed.

If there are multiple `PURCHASED` relationships to the same product, the result may contain duplicate products; the API should clearly define whether to use `DISTINCT`/aggregation or accept one row per relationship. `recentProducts` in the example sorts by name to keep the query short; if **"most recent"** is truly required, store a timestamp on the relationship/event and sort by time rather than inferring from the method name.

### 6.3. Conditional Writes with Data-Layer Idempotency

If an order has a stable business ID, define a unique constraint for `(tenantId, orderId)`:

~~~cypher
CREATE CONSTRAINT order_business_key IF NOT EXISTS
FOR (o:Order) REQUIRE (o.tenantId, o.id) IS UNIQUE;
~~~

Write a single node using a stable key:

~~~java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import java.util.Map;
import java.util.Objects;

public final class OrderGraphWriter {
    private final Driver driver;
    private final String database;

    public OrderGraphWriter(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public String ensureOrderNode(
            String authenticatedTenantId,
            String stableOrderId
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(stableOrderId);

        String cypher =
                "MERGE (o:Order {tenantId: $tenantId, id: $orderId}) " +
                "ON CREATE SET o.status = 'NEW' " +
                "RETURN o.id AS id";

        var config = SessionConfig.builder()
                .withDatabase(database)
                .withDefaultAccessMode(AccessMode.WRITE)
                .build();

        try (Session session = driver.session(config)) {
            return session.executeWrite(tx ->
                    tx.run(cypher, Map.of(
                            "tenantId", authenticatedTenantId,
                            "orderId", stableOrderId))
                    .single()
                    .get("id")
                    .asString());
        }
    }
}
~~~

With an appropriate uniqueness constraint, `MERGE` on a stable business key helps prevent creating **two nodes with the same key** when a request is replayed. Do not conclude, however, that every execution applies all effects exactly once:

- If the callback also has `SET o.counter = o.counter + 1`, a retry may increment unintentionally.
- If the callback sends email, processes payment, or publishes an event, the driver may re-invoke the callback upon a retryable error.
- If two writers simultaneously modify `status` or other relationships, check version/preconditions or designate an authoritative source of state.
- `MERGE` does not replace a constraint in concurrent scenarios where duplicate nodes can be created.

The code above only protects the graph structure by key; it is **not** an atomic transaction with a MongoDB order source, Redis cache, or Cassandra projection.

## 7. Auto-commit, Managed Transactions, and Explicit Transactions

| Usage | General API | Who Commits/Rolls Back? | Key Characteristics to Remember |
|---|---|---|---|
| Auto-commit | `session.run(cypher, params)` | Driver/server in implicit mode | Must consume the result to know the query completed; no managed transaction callback retry |
| Managed read | `session.executeRead(tx -> ...)` | Driver | Selects read path; callback may be retried per policy |
| Managed write | `session.executeWrite(tx -> ...)` | Driver | Selects write path; be careful with idempotency and external side effects |
| Explicit | `session.beginTransaction()` | Application | Caller must commit/rollback/close within a clear scope; no automatic callback retry |

### 7.1. Auto-commit Fits Independent Queries, Still Must Be Consumed

~~~java
try (Session session = driver.session()) {
    var result = session.run(
            "MATCH (n:Product {id: $id}) RETURN n.name AS name",
            Map.of("id", productId));

    String name = result.single().get("name").asString();
    result.consume(); // When needing to force completion/summary in this scope.
    // Session is closed at the end of try.
}
~~~

With auto-commit, you must understand when results are **fully consumed**, when the statement is streaming, and when the server/driver confirms completion. Never return write success immediately after `session.run(WRITE_QUERY)` if the application has not completed/consumed the result or verified transaction completion per the API. `Result.single()` can consume the relevant result part, but rules should be applied consistently by query type and driver version.

### 7.2. Explicit Transaction for Multiple Statements Sharing a Boundary

~~~java
import org.neo4j.driver.Session;
import org.neo4j.driver.Transaction;

try (Session session = driver.session(
        SessionConfig.builder().withDatabase(database).build());
     Transaction tx = session.beginTransaction()) {

    tx.run(
        "MATCH (o:Order {tenantId: $tenantId, id: $orderId}) " +
        "SET o.reviewed = true",
        Map.of("tenantId", tenantId, "orderId", orderId))
        .consume();

    tx.run(
        "MATCH (o:Order {tenantId: $tenantId, id: $orderId}) " +
        "RETURN o.reviewed AS reviewed",
        Map.of("tenantId", tenantId, "orderId", orderId))
        .consume();

    tx.commit();
}
~~~

Both statements execute inside the same explicit transaction. If you need the `reviewed` value, read/map the result before `commit`/`close`; this snippet only illustrates transaction scope and does not use the return value.

**Note:** With an explicit transaction, the application controls commit and decides when retrying is safe. If an error occurs before commit, closing an uncommitted transaction triggers cleanup per the driver, but **never assume the commit outcome after a timeout**. Losing the connection during commit can leave the client unsure whether the server committed.

### 7.3. Do Not Mix Transaction Scopes Arbitrarily

Avoid patterns like opening an explicit transaction and then calling `session.executeWrite(...)` inside the same execution flow expecting it to join the same transaction. Never hold a long-running transaction across HTTP calls to another service or while waiting for user UI confirmation; doing so can hold locks/connections, increasing contention and timeouts.

If you need to orchestrate multiple data stores, split work into small, idempotent transactional steps with reconciliation/outbox instead of holding a Neo4j transaction across MongoDB and Redis.

## 8. `Result` Can Stream on Demand: Map Data While the Scope Is Still Valid

### 8.1. Wrong: Returning `Result` Out of a Method

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;

public Result badQuery(Driver driver) {
    try (Session session = driver.session()) {
        return session.run("MATCH (n:Product) RETURN n");
    } // Session is already closed when the caller starts reading Result.
}
~~~

`Result` can fetch records on demand and depends on its associated transaction/session and connection. The caller may fail because the scope has closed or the server is holding an unconsumed stream. **Do not design repositories that return a raw `Result` for a controller to iterate after the session ends.**

Right: map data to DTOs within the transaction scope:

~~~java
public List<String> productNames(Driver driver, String database) {
    try (Session session = driver.session(
            SessionConfig.builder().withDatabase(database).build())) {
        return session.executeRead(tx -> tx.run(
                "MATCH (p:Product) RETURN p.name AS name " +
                "ORDER BY name LIMIT 20")
                .list(record -> record.get("name").asString()));
    }
}
~~~

`List` here is bounded to 20 elements. If a query can return millions of records, do not call an unbounded `result.list()`; use pagination or controlled streaming.

### 8.2. `single`, `list`, `next`, and `consume` Are Not Interchangeable

| Method | Suitable Situation | Key Point to Remember |
|---|---|---|
| `result.single()` | Query must return exactly one record | Fails if there are zero or more than one record per contract |
| `result.list(mapper)` | Small set already bounded by `LIMIT` and byte budget | Materializes into the Java heap |
| `result.hasNext()/next()` | Sequential iteration within an open scope | Must close scope, handle cancellation and termination |
| `result.consume()` | Need to finish the result and obtain summary/counters | Cannot expect remaining records to read after consume |

A lookup can return `Optional`:

~~~java
try (Session session = driver.session()) {
    return session.executeRead(tx -> {
        var result = tx.run(
                "MATCH (p:Product {id: $id}) " +
                "RETURN p.name AS name LIMIT 1",
                Map.of("id", productId));
        return result.hasNext()
                ? java.util.Optional.of(
                        result.next().get("name").asString())
                : java.util.Optional.<String>empty();
    });
}
~~~

Do not turn connection errors into `Optional.empty()`. "No node found" is a valid result; driver errors, timeouts, or permission failures are a different issue.

### 8.3. Do Not Return `Node`/`Record` Directly as an API Contract

A Neo4j node may contain internal labels/properties, including data that should not be exposed and fields that evolve with the schema. Select only the required properties and map to a DTO:

~~~java
record CustomerDto(String id, String displayName) {}

return session.executeRead(tx ->
        tx.run(
            "MATCH (c:Customer {tenantId: $tenantId, id: $id}) " +
            "RETURN c.id AS id, c.displayName AS displayName",
            Map.of("tenantId", tenantId, "id", customerId))
        .list(row -> new CustomerDto(
                row.get("id").asString(),
                row.get("displayName").asString())));
~~~

Stable DTOs decouple the API from Neo4j metadata. If a field can be null/missing, check `Value.isNull()` and apply an explicit policy rather than calling `asString()` and hoping defaults always apply.

### 8.4. Streaming Many Results Still Requires Considering Retries and Heap

Example for an internal export job (snippet resides inside a method with `exportSink`, `driver`, `database`, `tenantId`):

~~~java
try (Session session = driver.session(
        SessionConfig.builder()
                .withDatabase(database)
                .withDefaultAccessMode(AccessMode.READ)
                .build())) {
    session.executeRead(tx -> {
        var result = tx.run(
            "MATCH (p:Product {tenantId: $tenantId}) " +
            "RETURN p.id AS id, p.name AS name ORDER BY id",
            Map.of("tenantId", tenantId));
        while (result.hasNext()) {
            var row = result.next();
            exportSink.write(
                    row.get("id").asString(),
                    row.get("name").asString());
        }
        return null;
    });
}
~~~

**Warning:** `executeRead` may retry the callback and cause rows written to `exportSink` to be written twice! For a non-idempotent sink, do not use this pattern as a production implementation. You need **checkpointing/dedup, a paginated job, or an explicit/auto-commit read with an appropriate lifecycle**, while also handling cancellation and snapshot consistency when data changes. Cursor iteration does not imply automatic backpressure if you push records into an unbounded queue.

## 9. Connection Pool and Thread Safety

### 9.1. The Pool Is a Finite Resource

`Driver` manages the connection pool, helping reuse sockets and route to the right servers. When concurrent queries exceed pool/server capacity, requests may wait for a connection or hit acquisition timeout.

~~~mermaid
flowchart LR
    R["HTTP workers: 200 requests"]
    D["Shared Driver"]
    P["Connection pool\nbounded max size"]
    N["Neo4j cluster"]
    R --> D --> P --> N
    W["Wait to acquire or timeout"]
    P -.-> W
~~~

A pool size of 50 is just a configuration threshold; it **does not mean the server handles 50 concurrent queries optimally**. Connection count, hold duration, and CPU/query cost must be measured together.

### 9.2. Which Timeout Controls What?

| Timeout / Limit | Scope | What It Does Not Guarantee |
|---|---|---|
| Connection timeout | Establishing a connection per driver config | Does not bound transaction duration |
| Connection acquisition timeout | Waiting to borrow a connection from the pool | Does not prove the query reached the server |
| Transaction timeout | Transaction processing per driver/server capability | Does not replace the overall HTTP and serialization deadline |
| Max transaction retry time | Managed callback retry window per policy | Does not automatically provide idempotency |
| HTTP request deadline | Total time the caller waits | Does not automatically cancel every sent query |
| Concurrency limit | Maximum concurrent work accepted | Does not replace authorization or indexes |

For an API with a two-second SLA, you cannot set an acquisition timeout of 30 seconds and expect every request to finish under two seconds. Budget deadlines across pooling, query execution, and response serialization; emit dedicated telemetry for queue/timeout events.

### 9.3. Why Must Transactions Be Short?

Long transactions can hold connections, locks, memory, and in-flight work, forcing other requests to wait and increasing retry costs. Avoid:

~~~text
begin Neo4j transaction
   call payment API 5 seconds
   wait for Redis lock 3 seconds
   send confirmation email
   update graph
commit
~~~

Instead, commit the Neo4j data portion within a short scope; coordinate external services via workflow/outbox and idempotency. Never hold a transaction open across user interaction time or uncontrolled network calls.

### 9.4. Diagnosing Root Causes of Pool Exhaustion

1. How many `Driver` instances are actually created in one process?
2. Are Session/Result/Transaction closed on exception paths?
3. Is a slow query holding connections too long due to a bad plan/lock?
4. How many connections are open across all Java application instances?
5. Is the Neo4j server bottlenecked on CPU, page cache, heap, disk, or transaction locks?
6. Is URI/routing selecting the proper read/write servers?

Increase pool size only after identifying the bottleneck. Increasing from 50 to 500 can shift the queue onto the server without improving throughput, and can even worsen p99 latency.

## 10. Dependency Injection and Safe Shutdown

### 10.1. Spring Should Own One Driver Bean

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Neo4jConfig {
    @Bean(destroyMethod = "close")
    public Driver neo4jDriver(
            @Value("${neo4j.uri}") String uri,
            @Value("${neo4j.username}") String username,
            @Value("${neo4j.password}") String password
    ) {
        Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password));
        try {
            driver.verifyConnectivity();
            return driver;
        } catch (RuntimeException failure) {
            driver.close();
            throw failure;
        }
    }
}
~~~

Spring manages the bean lifecycle and calls `close()` when the context stops. **If the application already uses Spring Boot Neo4j Starter / Spring Data Neo4j and the driver is created by the framework**, do not create an unnecessary duplicate driver/pool. Choose one clear owner for the driver.

### 10.2. Do Not Create a Driver Inside a Controller

~~~java
// Anti-pattern: initializing a driver and connection pool on every HTTP request.
@GetMapping("/products")
public List<ProductDto> list() {
    try (Driver driver = GraphDatabase.driver(uri, auth)) {
        return repositoryUsing(driver).list();
    }
}
~~~

Conversely, a singleton repository can inject `Driver` via its constructor and open a fresh `Session` inside each method using `try-with-resources`.

### 10.3. Ordered Shutdown

When a service receives shutdown:

1. Stop accepting new requests or transition readiness per runtime behavior.
2. Let in-flight requests finish within the graceful shutdown window.
3. Stop background jobs so no code opens new sessions.
4. Close the driver **after** all units of work that depend on it.
5. Track writes with unknown outcomes when the process stops.

Never close the driver at the end of a method because other requests sharing that driver will fail. Conversely, do not keep the JVM alive indefinitely because of transactions without deadlines.

## 11. Bookmarks and Causal Consistency Across Sessions

### 11.1. Why Does Read-After-Write Require Design?

A Neo4j cluster may route writes and reads to different servers. After session A commits, session B reading from another server may need a **causal dependency** so it does not observe data older than the just-completed transaction.

~~~mermaid
sequenceDiagram
    participant A as HTTP write request
    participant D as Neo4j Driver
    participant W as Write server
    participant R as Read server
    participant B as HTTP read request
    A->>D: executeWrite Session A
    D->>W: Write transaction
    W-->>D: Commit + bookmark
    D-->>A: Bookmark / causal context
    B->>D: Session B with causal dependency
    D->>R: Read after required bookmark
    R-->>B: Result satisfying committed point
~~~

Bookmarks express causal relationships between transactions. If a subsequent session is configured with a bookmark or an appropriate bookmark manager, the driver/server can wait for the state matching the dependency within topology and driver support.

### 11.2. Distinguishing Same Driver, Same Session, and Same Transaction

- **Same Driver:** shares pool/routing, not the same transaction.
- **Same Session:** sequential transactions can share a session, but that does not turn multiple transactions into a single snapshot.
- **Bookmark:** expresses a dependency from a completed transaction to another transaction, even across different sessions.
- **One read transaction:** provides dedicated semantics for multiple queries within the same transaction.

Do not treat a bookmark as an authorization token; never let callers arbitrarily modify bookmarks or mix dependencies across tenants. If a stateless service needs read-your-writes across requests, design bookmark propagation / bookmark manager usage for the active driver version and verify it in integration tests.

### 11.3. Neo4j Bookmarks Do Not Make Projections Catch Up with a MongoDB Source

~~~text
POST /orders/O-108 -> commit MongoDB
Event/outbox not yet processed by consumer
GET graph -> Neo4j does not yet have Order O-108
~~~

Neo4j bookmarks only apply to the Neo4j transactions they track. They **do not force an unrun consumer to receive an event from MongoDB**, nor do they synchronize Redis/Cassandra projections. In a multi-store architecture, you need event checkpoints/lag tracking and a read barrier on the projection, or read from the authoritative source when needed.

## 12. Errors, Timeouts, and Unknown Write Outcomes

### 12.1. Zero-Record Results Differ from Neo4j Unavailability Errors

| Error or Situation | Meaning | Handling Direction |
|---|---|---|
| Query returns 0 records | No matching results for a completed query | Return not found / empty list per authorization and contract |
| `ClientException` | Invalid query, permissions, data, or API usage per error type | Fix query/input/permissions; do not retry the same request endlessly |
| `TransientException` | Error classified as temporary | Driver may retry managed transactions per policy |
| `ServiceUnavailableException` | Cannot reach the Neo4j service in the current situation | Check topology/network; bounded circuit breaker/retry |
| `SessionExpiredException` | Session/connection no longer usable per driver conditions | May require a new session/transaction, handle outcome and retry |
| Acquisition timeout | Could not borrow a connection from the pool within deadline | Inspect concurrency, leaks, and slow queries |
| Transaction/query timeout | Did not finish within allowed budget | Review indexes, query plan, limit, SLA; may be an unknown write |
| Client disconnects during commit | May not know whether the transaction committed | Reconcile by key/request ID; do not duplicate side effects |

Actual exceptions and classifications vary across driver versions and contexts; this table only gives **classification guidance**, not an exhaustive list of every library class. Do not collapse all of them into `Optional.empty()` or HTTP 404 because that distorts their meaning.

### 12.2. Managed Retry Does Not Automatically Provide Exactly-Once

~~~mermaid
sequenceDiagram
    participant API as Java request
    participant D as Driver callback
    participant DB as Neo4j server
    API->>D: executeWrite(callback)
    D->>DB: MERGE Order by stable key
    DB-->>D: Retryable failure / uncertain response
    D->>D: Callback may be re-executed
    D->>DB: MERGE same stable key
    Note over API,DB: Constraint + stable business ID help prevent duplicate nodes
~~~

Inside a callback:

~~~java
session.executeWrite(tx -> {
    tx.run(
            "MERGE (o:Order {tenantId: $tenantId, id: $id})",
            Map.of("tenantId", tenantId, "id", orderId))
            .consume();
    paymentGateway.charge(card, amount); // Wrong: external effect.
    return null;
});
~~~

If the driver retries the callback, `paymentGateway.charge(...)` may execute multiple times. The Neo4j driver only manages transactions on Neo4j; it **does not manage** payment APIs, emails, Redis counters, or outgoing events. Replace with a ledger/outbox, an idempotent worker, and an external reconciliation step.

### 12.3. Timeout After Commit: Do Not Assume Rollback

When the server commits but the response is lost, the client cannot simply conclude the query did not run. Retrying `MERGE` with a **stable order ID** and a uniqueness constraint can avoid creating duplicate nodes, whereas if the callback generates a new `randomUUID()` each time, a retry may write a second node.

Therefore:

- Generate the request/business identifier before any retryable step can begin.
- Keep business identifiers separate from Neo4j internal node IDs; internal IDs should not serve as long-term API identifiers.
- Create uniqueness constraints on business keys; do not rely on `MERGE` alone under contention.
- For `SET o.version = o.version + 1` or creating relationships/events, consider CAS/versioning and deduplication by request ID.
- If the commit outcome cannot be determined, return `UNKNOWN` or pending/reconcile rather than pretending the write definitely failed.

### 12.4. TransactionConfig for Deadlines and Metadata

The Neo4j Java Driver supports setting transaction timeouts/metadata via the corresponding version API:

~~~java
import org.neo4j.driver.TransactionConfig;
import java.time.Duration;
import java.util.Map;

TransactionConfig txConfig = TransactionConfig.builder()
        .withTimeout(Duration.ofSeconds(3))
        .withMetadata(Map.of(
                "component", "recommendations",
                "operation", "read-products"))
        .build();
~~~

This snippet only constructs `TransactionConfig`; it must then be passed into the appropriate managed or explicit transaction API. Metadata should be small and must not contain PII, passwords, access tokens, or payloads. **Transaction timeouts do not replace** the overall HTTP request deadline and pool wait time. Never set an infinite transaction timeout to hide an unindexed query.

## 13. Sync, Async, and Reactive: Different Resource Scopes

### 13.1. Sync for Short Requests and Bounded Data

~~~text
try (Session session = driver.session()) {
    DTO = session.executeRead(tx -> mapAndReturnValue(tx));
}
~~~

Suitable for Java servlet/request threads when limits and concurrency are reasonable. In reactive web frameworks using event loops, never run blocking sync driver I/O directly on the event loop; use the corresponding async/reactive API or offload properly.

### 13.2. Async/Reactive Must Close When Work Actually Finishes

Anti-pattern:

~~~text
open async/reactive session
start future/publisher
close session immediately when method returns
return incomplete future/publisher
~~~

If work is still running when the session closes, the query can fail. With async futures, clean up resources in the completion/failure handler; with reactive publishers, scope should bind to subscription, terminal signals, and cancellation per the specific API. Do not copy sync `try-with-resources` syntax and assume a reactive pipeline finishes as soon as the `Publisher` is constructed.

Sessions/transactions are not thread-safe by default. Even though `Driver` can be shared, do not run `parallelStream()` over one `Session` or share a single transaction across multiple threads. When reading in parallel, give each worker its own session while bounding concurrency to pool/server capacity.

### 13.3. Reactive Does Not Automatically Solve All Memory Problems

Reactive streams can support backpressure, yet calling `collectList()` over millions of records still exhausts the heap. Enforce limits, keyset pagination, bounded buffers, and cancellation at the query/workflow layer. Every access pattern needs a result contract and timeout.

## 14. Multi-tenant, Access Permissions, and Database Selection

### 14.1. Sessions Do Not Automatically Filter by Tenant

One database may store graphs for multiple tenants. For example:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
RETURN c.displayName AS displayName;
~~~

`tenantId` must come from server authentication/authorization context. A session does not inject tenant predicates into every query automatically. When traversing relationships to other nodes, ensure target nodes/relationships are within allowed scope, especially when the graph contains shared data.

### 14.2. Shared Database vs. Database-per-Tenant

| Model | Benefits | Considerations |
|---|---|---|
| Shared database | Lower operational overhead and supports shared graphs | Tenant predicates, authZ, indexes, preventing data leaks via path traversal |
| Dedicated database per tenant | Stronger logical separation when edition/deployment supports it | Database lifecycle, mapping, database count, routing/permissions |
| Separate Neo4j deployment for sensitive workloads | Clearer isolation and resource scheduling | Cost, operations, cross-system synchronization |

Never take a database name directly from a client header to open arbitrary databases. If routing by tenant, the server must verify permissions and use an allowlist mapping tenant → database.

### 14.3. Principals Used by the Driver Should Follow Least Privilege

Do not grant admin accounts to an API that only reads the graph. If different services need different permissions, design credentials/roles or mechanisms supported by the driver/server for the deployment. Storing `tenantId` in keys/nodes is only a data modeling choice; **it does not create an ACL**.

## 15. Observability: Detecting Resource Leaks and Slow Queries

### 15.1. Key Metric Groups

| Group | Questions to Answer |
|---|---|
| Pool acquisition wait | Are requests waiting too long for connections? |
| Connection count / active sessions | Are multiple Drivers created or Sessions forgotten unclosed? |
| Read/write p50/p95/p99 | Is latency rising in the query or in Java-side queues? |
| Managed retries | How often are callbacks retried, and for which errors? |
| Query timeouts and cancellations | Which queries exceed deadlines, which clients disconnect early? |
| Lock contention | Which transactions hold locks too long or contend on hot nodes? |
| Server CPU, heap, page cache | Is the bottleneck on the server or network? |
| Result count and response bytes | Are large record/DTO queries driving heap growth? |
| Routing/leader changes | Are errors concentrated on one node/DC or during failover? |
| Unknown write outcomes | How many requests require reconciliation/idempotency? |

This is a list of questions to measure, **not** a claim that every metric is exposed under the same name across all driver/server editions. Never turn raw tenant/user IDs or query parameters containing PII into high-cardinality metric labels.

### 15.2. `EXPLAIN` and `PROFILE` to Inspect Query Plans

~~~cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PURCHASED]->(p:Product)
RETURN p.id AS productId
LIMIT 50;
~~~

`EXPLAIN` shows the plan without executing data operations under normal semantics. `PROFILE` executes the query and reports actual metrics; exercise caution on write queries or production datasets. Check cardinality, index usage, DB hits, traversal/fan-out, and sorting.

~~~cypher
CREATE INDEX customer_lookup IF NOT EXISTS
FOR (c:Customer) ON (c.tenantId, c.id);
~~~

If a business key must be unique, creating only a lookup index **does not replace** a uniqueness constraint. And `LIMIT 50` does not mean the server examines only 50 nodes if graph expansion/sorting before the limit is huge.

### 15.3. Distinguishing a Pool Leak from a Slow Query

When acquisition timeouts spike:

1. How many Drivers are created for the same Neo4j instance/cluster?
2. Are Sessions/transactions/results closed on all success, exception, and cancellation paths?
3. Does a query plan perform large scans or path explosions?
4. Are transactions holding long locks?
5. Do application instances and total concurrent requests exceed DB capacity?
6. Is URI routing choosing the right servers?

Increase pool size only with evidence. Adding connections can push queueing onto the server without increasing throughput.

## 16. Testing Driver, Session, and Transaction Lifecycles

### 16.1. Unit Tests and Integration Tests Serve Different Goals

**Unit tests** verify input validation, DTO mapping, query parameters, and exception classification handling. You can mock repositories or application-owned abstractions.

**Integration tests** prove that:

- The driver actually connects to Neo4j with the proper URI/TLS/credentials/database.
- Sessions and transactions work under concurrent requests.
- Constraints and `MERGE` handle duplicate keys properly.
- Read/write routing, bookmarks, and failover work under a real topology.
- Pool acquisition timeouts, cancellations, and shutdown do not leak resources.
- Queries/transactions are verified as committed or not when client responses disconnect.

Do not conclude driver thread-safety or session lifecycle correctness merely by mocking `session.executeRead(...)` to return fake values.

### 16.2. Integration Test Example Creating the Driver Once

The JUnit 5 example below relies on an available Neo4j test database; credentials must belong to a **test-only** account.

~~~java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;

public class Neo4jLifecycleIT {
    private static Driver driver;

    @BeforeAll
    static void openOnce() {
        String uri = System.getenv("TEST_NEO4J_URI");
        String user = System.getenv("TEST_NEO4J_USER");
        String password = System.getenv("TEST_NEO4J_PASSWORD");
        if (uri == null || user == null || password == null) {
            throw new IllegalStateException(
                    "Missing Neo4j test environment");
        }
        driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password));
        driver.verifyConnectivity();
    }

    @AfterAll
    static void closeOnce() {
        if (driver != null) {
            driver.close();
        }
    }

    @Test
    void twoIndependentSessionsWork() {
        var config = SessionConfig.builder()
                .withDatabase("neo4j")
                .build();

        for (int i = 0; i < 2; i++) {
            try (Session session = driver.session(config)) {
                long value = session.executeRead(tx ->
                        tx.run("RETURN 42 AS value")
                                .single()
                                .get("value")
                                .asLong());
                assertEquals(42L, value);
            }
        }
    }
}
~~~

`"neo4j"` is an **example database**. Use your deployment's actual test database. Never use a test account with write access to production. This test verifies opening and closing two sequential sessions on one driver, **not** high concurrency or failover.

### 16.3. Testing Concurrency and Resources

A small stress test scenario:

~~~text
Given:
  1 shared Driver, bounded pool size.
  N worker threads, each worker opens its own Session.

When:
  Each worker executes executeRead for a query with LIMIT 20,
  maps DTO inside callback, closes Session.

Then:
  No errors from sharing one Session across two threads.
  Session count / connection usage stabilizes after load.
  Throughput and p95/p99 stay within budget.
  No continuous growth in connection count across test rounds.
~~~

Ramp load in steps (e.g., 10, 50, 100, 200 concurrent operations) and observe pool acquisition. Avoid spawning 10,000 threads just to "prove the driver survives"; use a bounded executor/rate limit close to production workloads.

### 16.4. Testing Callback Re-execution

Instead of hoping transient errors occur at the right moment, design transaction callbacks containing only **Cypher and replayable local data processing**, then use tests/fault injection to verify:

1. The callback is re-invoked after eligible retryable errors.
2. The business ID stays unchanged across attempts.
3. `MERGE` with a uniqueness constraint creates no duplicate nodes.
4. No external side effects occur outside Neo4j inside the callback.
5. When the client loses the ACK after commit, the repository/API can reconcile state by ID.

If testing post-commit network failures, the test environment needs tooling to drop responses **after the server has written**, not merely throw exceptions before sending the query.

### 16.5. Essential Test Matrix

| Scenario | How to Test | Expected Result |
|---|---|---|
| Startup with bad URI | Point to non-existent endpoint | `verifyConnectivity` fails; driver is closed |
| Wrong authentication/TLS | Invalid credentials/cert | Fails cleanly without logging secrets |
| Driver shared | N requests through the same bean | Does not create N new pools |
| Session per request | Two threads call repository concurrently | Do not share session/transaction objects |
| Exception in callback | Query throws | Transaction scope cleaned up, session closed |
| Read returns 0 records | Lookup non-existent key | Empty/Optional per contract, not an infrastructure error |
| `single()` gets multiple records | Seed duplicate data without constraint | Detects unexpected data, fix schema |
| Result returned out of session | Intentional anti-pattern in test | Detects lifecycle failure; real repository returns DTO |
| Write result not consumed | Auto-commit write left unconsumed/unconfirmed | Ensure completion/summary before returning success |
| Callback retry | Inject retryable error | Does not charge/email/publish twice |
| Timeout during commit | Drop response after write | Unknown outcome reconciled, stable ID preserved |
| Pool exhausted | High request volume, slow queries | Acquisition deadline enforced, no infinite hang |
| Read-after-write across sessions | Cluster with read/write routing | Bookmark/causal dependency per contract |
| Request cancelled | Client disconnects while reading | Stops pulling data instead of reading indefinitely |
| Large graph expansion | Node with many neighbors | Query uses limit/filters, heap does not grow unbounded |
| Shutdown during active requests | Stop app while processing | No new sessions opened after driver closes |
| Multi-tenant traversal | Tenant A/B data with shared edge | Does not expose nodes/edges outside permissions |
| MongoDB → Neo4j async write | Delay consumer | API does not promise bookmarks make projections catch up |

## 17. Common Anti-patterns

| Anti-pattern | Consequence | Alternative |
|---|---|---|
| Creating `GraphDatabase.driver()` per request | Wastes pools/handshakes, prone to leaks | One shared driver for the app lifecycle |
| Closing Driver after every query | Other requests lose connectivity | Close on shutdown, after stopping work |
| Holding `Session` in a singleton repository | Not thread-safe, result/transaction interference | Singleton Driver, short-lived Session |
| Using one Session across `parallelStream()` | Hard-to-reproduce concurrency bugs | Independent Session per worker |
| Returning `Result` outside `try (Session...)` | Result no longer has a valid scope | Map to DTO inside transaction/session |
| Calling unbounded `result.list()` | Heap growth, GC/OOM | Query LIMIT, pagination, bounded streaming |
| Using `session.run` without consuming write | Unclear whether query completed cleanly | Consume summary/record or use managed write |
| Sending emails/payments inside `executeWrite` | Callback retry causes duplicate effects | Idempotent outbox/workflow outside callback |
| Generating random IDs inside callback | Retry creates duplicate entities | Stable business ID before callback + constraint |
| Relying on `MERGE` alone to prevent duplicates | Concurrency/different schemas can surprise | Unique constraint, query by proper business key |
| Opening a transaction then waiting on external API | Holds locks/connections long, pool starvation | Short transactions, external orchestration |
| Relying on environment-dependent default database | Reads wrong database or fails permissions | `SessionConfig.withDatabase(...)` |
| Treating access mode as an ACL | Misunderstands authorization capability | Independent AuthZ and tenant filters |
| Ignoring bookmarks when RYW is needed | Later session may observe stale state | Causal dependency per driver/topology |
| Only increasing pool size when queries are slow | Hides slow queries/leaks, may worsen p99 | EXPLAIN/PROFILE, measure acquire wait |
| Treating timeout as definite write rollback | Retry can duplicate state/effects | Stable IDs, reconciliation |
| Mixing MongoDB/Redis/Neo4j in one Neo4j tx | No automatic distributed ACID | Outbox, saga, idempotency |
| Logging password URIs or raw params | Data exposure | Proper secrets/config handling, redaction |

## 18. Practice Exercises and Guided Answers

### Exercise 1 — Choosing Which Resource Lives Long

An API creates a driver, session, and transaction on every request, then closes all of them after returning the response. Which part should change?

**Answer:** The Driver should be long-lived and shared (e.g., a singleton bean) to reuse the connection pool; Sessions and transactions remain short-lived scopes closed after each unit of work. Do not make Session a singleton to "optimize further."

### Exercise 2 — Why Is Session Not Thread-Safe?

A Spring service has field `private final Session session`. Two parallel HTTP requests call `session.run(...)`. What is wrong?

**Answer:** A Session holds transaction/result/connection state managed for a single unit of work and is not designed for concurrent use. Inject Driver and open a fresh session per method.

### Exercise 3 — Lazy Result Closed Prematurely

Repository:

~~~java
public Result query() {
    try (Session session = driver.session()) {
        return session.run("MATCH (p:Product) RETURN p");
    }
}
~~~

The controller calls `result.list()` after the method returns. How do you fix it?

**Answer:** Map to a bounded DTO/list while the Session is still open, then return immutable DTOs. For large streams, use a streaming/resource scope bound to the consumer lifecycle, or pagination with checkpoints.

### Exercise 4 — Does Auto-commit Require Reading the Result?

An application calls `session.run("CREATE ...")` and immediately returns HTTP 201 without consuming the result. Can it conclude the commit succeeded?

**Answer:** You should not conclude completion merely from obtaining a `Result`. Wait for the query to finish and consume the summary/result or use managed `executeWrite`; handle errors/timeouts and unknown outcomes.

### Exercise 5 — Payment Charged Twice

An `executeWrite` callback runs Cypher and calls a payment API. The driver retries the callback after a transient error. Why might it charge twice?

**Answer:** The callback can execute again; transaction retries only manage Neo4j and do not roll back external charges. Use a short transaction and an outbox/workflow with an idempotency key on the payment service.

### Exercise 6 — Does `MERGE` Need a Constraint?

Two workers concurrently run `MERGE (o:Order {tenantId, id})`, but the database has no uniqueness constraint on that business key. Can you strictly guarantee only one node exists?

**Answer:** No. Create a uniqueness constraint, test concurrency, and use stable keys. `MERGE` does not replace schema/uniqueness guarantees or prevent duplicate external effects outside Neo4j.

### Exercise 7 — Read-Your-Writes in a Cluster

Session A writes to a write server, and session B reads via read routing. When is a bookmark needed?

**Answer:** When the contract requires session B to observe session A's committed transaction, design causal dependency using bookmarks / a bookmark manager per driver/topology, or choose an appropriate alternative. Sharing a Driver does not make them one transaction.

### Exercise 8 — MongoDB-to-Neo4j Projection Lagging Behind

An order committed in MongoDB and its event is waiting in the consumer queue. The app uses Neo4j bookmarks, yet the graph still lacks the order. Is the bookmark broken?

**Answer:** Not necessarily. Bookmarks only track Neo4j transactions; the event has not reached Neo4j yet, so there is no corresponding graph mutation. You need an outbox checkpoint/read barrier on the projection, or read from the MongoDB source when fresh data is required.

### Exercise 9 — Pool Size and Latency

Pool size increased from 50 to 500, yet p99 got worse. What could cause this?

**Answer:** The server may be overloaded by too many concurrent queries; slow queries/lock contention still remain. Measure acquisition wait, query plans, DB CPU/heap/page cache, and concurrency before raising limits.

### Exercise 10 — Multi-tenant Security

Cypher filters `Customer` by tenant A but returns all adjacent `Product` nodes via `PURCHASED`, including internal products from tenant B. What must be fixed?

**Answer:** Define an authorization policy for target nodes/relationships, add valid predicates/traversal restrictions, or isolate the data. `SessionConfig` does not perform tenant authorization automatically.

## 19. Production Readiness Checklist for Neo4j Driver

1. **Driver ownership:** Is there a single place creating/managing the Driver for the same config/cluster, rather than creating one per HTTP request?
2. **Startup:** Are URI/TLS/credentials loaded from secure config, and are `verifyConnectivity()` plus failure-path cleanup handled?
3. **Database:** Does `SessionConfig.withDatabase(...)` select the right database and permissions, without trusting arbitrary database names from clients?
4. **Session scope:** Does each unit of work create its own Session, close it via `try-with-resources`, and avoid sharing across threads?
5. **Transaction scope:** Do reads use `executeRead` and writes use `executeWrite` where appropriate; do explicit transactions have clear commit/rollback/close handling?
6. **Result lifecycle:** Are results mapped/consumed before closing the session/transaction; is no lazy `Result` returned out of scope?
7. **Data volume:** Do queries have LIMIT, parameterization, and page/byte budgets to avoid unbounded materialization?
8. **Retry safety:** Are managed transaction callbacks idempotent, avoiding email/payment/Redis counter calls outside Neo4j?
9. **Uniqueness:** Are there stable business keys and constraints for `MERGE`/concurrent writes?
10. **Consistency:** Are bookmarks/causal dependencies needed across sessions, and are Neo4j transactions distinguished from MongoDB projection lag?
11. **Timeout:** Are budgets set for acquisition, query/transaction, retries, and HTTP deadlines; does caller cancellation stop work?
12. **Pooling:** Are max connections/concurrency tuned against real workloads; are pool waits, leaks, and failover/routing monitored?
13. **Authorization:** Are tenant boundaries, node/relationship traversals, database selection, and least-privilege principals enforced?
14. **Observability:** Are p95/p99, retries, query plans, lock waits, timeouts, and unknown write outcomes tracked?
15. **Shutdown:** Are new requests stopped and in-flight requests drained/timed out before closing the Driver?
16. **Testing:** Are there integration tests for session lifecycle, concurrency, lost ACKs, callback retries, bookmarks, and multi-tenant traversals on a test cluster?

**Conclusion:** In a Java application using Neo4j, **`Driver` should be long-lived and shared because it manages pools and routing; `Session` is short-lived and not thread-safe; transactions and `Result` must be processed, closed, and consumed within their proper scopes**. `executeRead`/`executeWrite` let the driver manage transactions and perform retries, so callbacks must be replay-safe. Database configuration, access mode, parameterized Cypher, uniqueness constraints, bookmarks, timeouts, and graceful shutdown determine system correctness and availability. When Neo4j acts as a graph projection from MongoDB, Redis, or Cassandra, proper resource lifecycles alone do not replace **idempotency, event checkpoints, and cross-store consistency**.
