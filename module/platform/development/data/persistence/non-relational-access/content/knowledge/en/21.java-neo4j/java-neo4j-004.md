# Routing Read or Write Operations According to Driver Capabilities

## 1. The Problem: One Cypher Statement Can Run on Different Machines

A Java application using Neo4j may access the same database through multiple cluster members. Some members can serve reads, while write operations must follow a Neo4j-supported route to the appropriate primary. If the application fails to declare **read or write intent**, the client may overload the write path with read queries or send commands to an address incapable of serving them.

Suppose a product recommendation service must:

1. Read user-interest product relationships.
2. Write a new relationship when a user follows a product.
3. Immediately read the graph back to return updated results for that user.
4. Keep serving when one cluster member leaves the cluster.

An error-prone design:

```java
try (Session session = driver.session()) {
    // Default implicit transaction does not distinguish read/write
    var result = session.run(
        "MATCH (u:User {userId: $id})-[:FOLLOWS]->(p:Product) " +
        "RETURN p.sku AS sku",
        Map.of("id", userId)
    );
    return result.list();
}
```

The query here is purely a read, yet with default `Session.run()` settings the driver **does not parse** the Cypher query to infer read intent. Under routing configurations, the query may be sent to the write route instead of being distributed across readable members.

This is the lesson **"Routing Read or Write Operations According to Driver Capabilities"** in the **Java and Neo4j** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module teaches Java access to NoSQL stores including MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), while evaluating indexing, consistency, transactions, scaling, and error handling.

Objectives:

- Distinguish **routing URIs `neo4j://`** from **direct connections `bolt://`**.
- Choose `executeRead`, `executeWrite`, `Driver.executableQuery`, or `Session.run` with proper semantics.
- Understand `AccessMode.READ`, `RoutingControl.READ`, database selection, and session lifecycles.
- Use **bookmarks** when later reads must observe earlier writes across sessions/cluster members.
- Design retry-safe callbacks that do not duplicate side effects outside Neo4j.
- Test routing, failover, concurrency, and permissions rather than merely checking that a query runs on a single instance.

## 2. Visualizing Routing in a Neo4j Cluster

In a multi-member deployment, the driver can receive a **routing table** per database along with member role metadata. Depending on topology and version, read queries can go to members supporting reads, while write queries route to the appropriate primary/leader.

```mermaid
flowchart LR
    APP["Java service"] --> DRIVER["Neo4j Java Driver"]
    DRIVER --> ROUTE["Per-database routing table"]
    ROUTE -->|READ| R1["Readable member A"]
    ROUTE -->|READ| R2["Readable member B"]
    ROUTE -->|WRITE| W["Writable primary"]
    W -. "Replication / cluster coordination" .-> R1
    W -. "Replication / cluster coordination" .-> R2
```

This diagram illustrates the idea; it **does not promise** every cluster has exactly one system-wide primary, two secondaries, or one fixed layout. Roles depend on database allocation, topology, Neo4j version, and deployment routing features.

Concepts to keep separate:

| Concept | Meaning | What Not to Infer |
| --- | --- | --- |
| **Read routing** | Sends read-only work to a read-capable member | That every result is always up-to-date without causal context |
| **Write routing** | Sends write transactions to a write-capable member | That every transaction commits even if the connection drops |
| **Driver routing table** | Refreshable route/member information | That the server list stays static forever |
| **Bookmark** | Causal dependency token between transactions | A shared transaction across databases |
| **Transaction function** | Callback the driver may retry on transient errors | That external side effects outside Neo4j roll back automatically |
| **Read-only intent** | Routing hint / operation characteristic declaration | A security authorization control |
| **Write permission** | Privileges enforced by database/roles | Automatically granted just by calling `executeWrite` |

**Driver routing is not a database replication protocol.** It picks where to send transactions; the cluster/storage layer applies and replicates data according to Neo4j's supported guarantees.

## 3. Neo4j URIs: How Do `neo4j://` and `bolt://` Differ?

The driver uses the Bolt protocol to communicate with Neo4j, while the **connection URI scheme** determines discovery and routing behavior.

| URI Scheme | Purpose | Routing Behavior |
| --- | --- | --- |
| `neo4j://host:7687` | Routed connection | Fetches routing information from the server |
| `neo4j+s://host:7687` | Routing + TLS with CA-trusted certificates | Suitable when deployment requires secure routing |
| `neo4j+ssc://host:7687` | Routing + TLS accepting self-signed certs per driver policy | Choose only per trust policy and environment |
| `bolt://host:7687` | Direct host connection | Bypasses client-side routing tables |
| `bolt+s://host:7687` | Direct Bolt + CA-signed TLS | Does not automatically distribute across cluster |
| `bolt+ssc://host:7687` | Direct Bolt + self-signed cert handling | Trust policy risk must be controlled |

Future Neo4j releases may add scheme capabilities/limits; the table focuses on common schemes.

### 3.1. A `neo4j://` Routing URI Does Not Promise Magical Load Balancing

A `neo4j://` URI lets the driver use the routing table; when the cluster changes, the driver can refresh routing state. Still:

- The seed hostname must be reachable.
- The **advertised** addresses in the routing table must also be reachable from the Java host.
- DNS, proxies/firewalls, TLS certificates, and container networking must be configured properly.
- Connection counts, transaction duration, hot queries, and individual member capacity still dictate latency.
- A database may have fewer readers than expected due to role placement or unready members.

Using `neo4j://` is a prerequisite for client-side routing **when the endpoint supports it**, not a guarantee of SLA/HA by itself.

### 3.2. When Does `bolt://` Make Sense?

`bolt://` can be appropriate when:

- Developing locally against a single Neo4j instance.
- Targeting one specific member for diagnostics under operational permissions.
- Operating behind explicitly configured server-side routing requirements.
- An integration intentionally connects directly and the application manages behavior when that member fails.

If you point `bolt://` at **a non-writable replica** expecting the driver to discover the primary via a routing table, that assumption is false. Conversely, sending all traffic through `bolt://` to the primary can turn it into a bottleneck and complicate failover.

### 3.3. Pick the Scheme per Deployment, Never Guess

For Aura or TLS-enforced infrastructure, use the provider-supplied URI, such as `neo4j+s://...`. Never switch to `neo4j+ssc://` just to "make certificate errors go away" without a security review; trust schemes must be approved.

## 4. Initializing the Driver Properly in Java

Example using the Neo4j Java Driver in package `org.neo4j.driver`:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jConnectionExample {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USERNAME");
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri,
                AuthTokens.basic(user, password))) {
            driver.verifyConnectivity();
            System.out.println("Neo4j connectivity verified");
        }
    }
}
```

Validate configuration before calling the driver; the example assumes the three environment variables are valid. **Never hardcode passwords** in source code, commit them to Git, or log URIs containing credentials.

### 4.1. Driver Is Typically Shared; Sessions Are Short-Lived

- `Driver` holds connection pools, routing state, and underlying infrastructure; create it once per application lifecycle and **share it across threads**.
- `Session` is lightweight yet **must not be treated as thread-safe**; create per unit of work/request and close when done.
- One session may run multiple sequential transactions, but never use the same session for concurrent transactions across threads.
- `Result` must be processed/consumed within the transaction/session scope; never pass a lazy result to code executing after resources close.

### 4.2. What Does `verifyConnectivity()` Actually Verify?

It catches basic connectivity/authentication/compatibility issues early. It **does not prove** a specific read/write query will route properly, that all cluster members are reachable, that write privileges are sufficient, that schema constraints exist, or that post-failover SLOs are met.

Integration tests should execute **actual read and write transactions** using the target scheme and database.

## 5. Every Session Should Specify Its Database Explicitly

Neo4j supports multiple databases depending on version/edition/deployment. With the Java Driver:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .build())) {

    // Transactions target the selected database.
}
```

If no database is specified, the driver/server may have to resolve the user's **home database**, adding extra round trips and configuration coupling. Specifying the database explicitly improves predictability and per-database routing table accuracy.

### 5.1. Routing Tables Can Be Scoped per Database

Do not assume a single router/reader/writer list applies identically to every database. In a multi-database cluster, different databases may be hosted on different members.

Running a command against the wrong database can:

- Miss expected nodes even though data exists in another database.
- Fail because that database is offline on that member.
- Apply different roles/permissions than expected.
- Access another tenant's dataset if the app maps database names unsafely.

### 5.2. Do Not Switch Databases by Dynamically Prepending `USE` in Cypher

When a project needs multi-database access, prefer `withDatabase(...)` or `QueryConfig.withDatabase(...)` instead of building `"USE " + userInput`. `USE` in Cypher also has rules around server-side routing/composite databases and execution capability.

Database names are **configuration/whitelisted values**, never arbitrary strings sent by an HTTP request. In multi-tenant designs, validate the tenant → permitted database mapping.

## 6. `executeRead`: Read Transactions Routed According to Intent

Recommended pattern for read-only queries:

```java
import java.util.Map;
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public static List<String> findFollowedSkus(
    Driver driver,
    String userId
) {
    try (Session session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        return session.executeRead(tx ->
            tx.run("""
                MATCH (u:User {userId: $userId})
                      -[:FOLLOWS]->(p:Product)
                RETURN p.sku AS sku
                ORDER BY sku
                """, Map.of("userId", userId))
                .list(record -> record.get("sku").asString())
        );
    }
}
```

Choosing `executeRead` informs the driver the transaction is read-only so, in a routed cluster, it can select a member serving read access. In a single-instance setup, functional behavior is usually identical, yet declaring intent keeps the code clear.

### 6.1. Never Use `executeRead` for Queries with Write Effects

Cypher can both read and write:

```cypher
MATCH (u:User {userId: $userId})
SET u.lastSeenAt = datetime()
RETURN u.userId AS userId
```

Even though it starts with `MATCH` and has `RETURN`, this is a **write query**. You must choose `executeWrite`. Never classify read vs. write by checking whether a string starts with `MATCH` or ends with `RETURN`.

Procedures and plugins can also have side effects; classification must rely on actual query semantics and procedure privileges, not just the first clause keyword.

### 6.2. Read Routing Does Not Promise "Always Use a Secondary"

A read transaction may be served by **any readable member** per routing policy, including the primary in some topologies. Never write tests asserting every `executeRead` must hit "replica #2"; test **supported roles and routing behavior** instead.

### 6.3. `list()` Loads All Results into Memory

The example above is reasonable when a user's SKU list is small. On large graphs, `list()` causes memory pressure. Use projections, `LIMIT`, deliberate pagination, and streaming inside the transaction scope. `executeRead` does not bound response size by itself.

## 7. `executeWrite`: Writing on a Neo4j-Supported Route

Example creating or updating a follow relationship:

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public static void follow(
    Driver driver,
    String userId,
    String productId
) {
    try (var session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        session.executeWriteWithoutResult(tx -> {
            tx.run("""
                MATCH (u:User {userId: $userId})
                MATCH (p:Product {productId: $productId})
                MERGE (u)-[:FOLLOWS]->(p)
                """, Map.of(
                    "userId", userId,
                    "productId", productId
                )).consume();
        });
    }
}
```

`executeWriteWithoutResult` is concise when the callback does not need to return a Java value. If you need a DTO or `ResultSummary`, use `executeWrite(tx -> { ...; return value; })`.

### 7.1. Why Must You Call `consume()`?

A `Result` can be processed lazily. Inside a transaction function, reading/consuming results and summaries ensures the query is processed within the callback before returning; for write queries, it ensures counters/errors are surfaced and commit is coordinated properly.

Never return `Result` from a callback and try to iterate it after the transaction ends:

```java
// Anti-pattern: Result must not escape the transaction callback.
var result = session.executeRead(
    tx -> tx.run("MATCH (n) RETURN n")
);
```

Instead, map `Record` values into DTOs/values inside the callback.

### 7.2. `MERGE` Does Not Automatically Guarantee All Business Uniqueness

`MERGE` helps avoid recreating a pattern when it already exists under the Cypher criteria. Still, to guarantee unique node IDs under concurrent requests, you must have a **constraint** on the identifying property:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.userId IS UNIQUE;
```

Constraints apply to the targeted database; constraint names and schema privileges should be managed via migrations, not run on every HTTP request.

For relationships with their own identity, design appropriate identity/constraints; never treat a `MERGE` over a multi-node pattern without constraints as an absolute deduplication promise in every scenario.

### 7.3. Write Route Is Not Write Permission

`executeWrite` routes by intent; it **does not grant permissions**. If the Neo4j user/role lacks privileges to create/edit relationships, the command must fail even when routed to the primary. Enforce permissions with Neo4j roles/privileges and application authorization, not merely by route selection.

## 8. `executeRead`/`executeWrite` Override the Default Session Mode

A session can be configured with:

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.SessionConfig;

var sessionConfig = SessionConfig.builder()
    .withDatabase("neo4j")
    .withDefaultAccessMode(AccessMode.READ)
    .build();
```

This matters for queries executed via **implicit/explicit transactions** that use the session's default mode. However, in the modern Java Driver:

- `Session.executeRead(...)` **specifies read access for that transaction**.
- `Session.executeWrite(...)` **specifies write access for that transaction**.
- These two managed transaction methods **override the session's default access mode** according to their read/write nature.

Do not argue that because a session has `AccessMode.READ`, calls inside `executeWrite` will take the read route; the transaction function's mode determines the route.

### 8.1. When Does the Default Mode Matter?

When calling:

```java
session.run("MATCH (p:Product) RETURN p.productId");
```

this is an **implicit transaction**; the driver does not parse the query to tell read from write. The session's default mode picks the router path here, so configure `READ` when you are certain the query only reads.

For explicit transactions via `beginTransaction()`, also check how default mode and API/config behave in your target driver version.

### 8.2. What If a READ Session Runs a Write Query?

Normally, a write query sent in read mode is rejected by a read-only server member, yet this is **not a security boundary**. Never treat READ mode as a safeguard preventing a malicious user from mutating data.

You need database privileges, input validation, procedure restrictions, and real authorization.

## 9. `Driver.executableQuery()`: Simple, but Must Configure Routing for Reads

The modern Neo4j Java Driver provides a direct way to run single queries:

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.QueryConfig;
import org.neo4j.driver.RoutingControl;

public static long countProducts(Driver driver) {
    var result = driver.executableQuery("""
            MATCH (p:Product)
            RETURN count(p) AS total
            """)
        .withConfig(
            QueryConfig.builder()
                .withDatabase("neo4j")
                .withRouting(RoutingControl.READ)
                .build()
        )
        .execute();

    return result.records().get(0).get("total").asLong();
}
```

`executableQuery()` is convenient when a single query does not need multiple statements coordinated in one transaction. **By default, queries route as writes unless routing is configured**, even when the Cypher is only `MATCH...RETURN`.

### 9.1. Write Query via executableQuery

```java
var result = driver.executableQuery("""
        MATCH (p:Product {productId: $id})
        SET p.name = $name
        RETURN p.productId AS id
        """)
    .withParameters(Map.of(
        "id", "P-101",
        "name", "Navy Shirt"
    ))
    .withConfig(
        QueryConfig.builder()
            .withDatabase("neo4j")
            .build()
    )
    .execute();
```

The default WRITE routing fits queries containing `SET`. You may specify `withRouting(RoutingControl.WRITE)` explicitly if your API/version and project style prefer it, though it is not required just to select the default write route.

### 9.2. Results from executableQuery

`execute()` returns an outcome exposing `records()` and `summary()`; counting queries can read the first row, while creates/updates can inspect summary counters.

**Never infer from `summary.counters().containsUpdates()==false` that the driver automatically routed the query as READ**; routing direction is decided from configuration prior to execution.

### 9.3. Bookmarks Are Managed Automatically Where Supported

`Driver.executableQuery()` uses a default bookmark manager in supporting driver versions, helping subsequent executions preserve causal order per contract. When mixing `executableQuery` with sessions or disabling the bookmark manager, understand how to chain causal context (next section) rather than assuming every independent transaction is causally ordered.

## 10. `Session.run()`: Implicit Transactions and Easily Forgotten Limits

Example:

```java
try (var session = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .withDefaultAccessMode(AccessMode.READ)
            .build())) {

    var result = session.run(
        "MATCH (p:Product) RETURN p.productId AS id LIMIT 20"
    );

    var ids = result.list(r -> r.get("id").asString());
}
```

`Session.run()` creates an implicit/auto-commit transaction. The driver **does not parse the query to detect READ/WRITE**; if no mode is specified, the default typically routes as WRITE.

### 10.1. Must Consume Results to Know the Query Finished

```java
var summary = session.run(
    "CREATE (n:ImportMarker {key: $key})",
    Map.of("key", "M-101")
).consume();
```

If you do not consume records/summary of an implicit transaction, commit timing can behave unexpectedly when closing the session or running a subsequent query. For writes needing clear guarantees, managed transactions are usually simpler.

### 10.2. Implicit Transactions Do Not Share the Same Retry Contract as Managed Transactions

Neo4j Java Driver releases differ in implicit transaction retry behavior; for example, modern driver docs describe a special retry for errors tagged idempotent by the server. **Do not assume every implicit query retries like a managed transaction function**, nor assume it never retries.

If correctness depends on attempt counts, check your 5.x/6.x driver version and which errors the server/driver classify as idempotent.

### 10.3. When Is Implicit Necessary?

Certain Cypher workflows like `CALL { ... } IN TRANSACTIONS` have special requirements and run via implicit transactions per Neo4j documentation. Do not wrap every such operation in `executeWrite` merely out of general best-practice habit.

Read the transaction constraints of the syntax in use and verify result consumption, batch sizing, retries, bookmarks, and write routing.

## 11. Managed, Explicit, and Implicit Transactions

| Mechanism | API | Route | Retry | When to Use |
| --- | --- | --- | --- | --- |
| Managed read | `Session.executeRead` | READ | Driver may retry callback on transient errors | One or more read queries in one transaction |
| Managed write | `Session.executeWrite` | WRITE | Driver may retry callback | Writes requiring atomicity in Neo4j |
| Simple managed query | `Driver.executableQuery` | WRITE default, READ if configured | Driver handles retries per contract | One short Cypher query |
| Implicit auto-commit | `Session.run` | Follows default access mode | Limited / version-specific | Imports or Cypher requiring implicit mode |
| Explicit transaction | `Session.beginTransaction` | Follows session/default mode | App controls, no managed callback retry | Conditional commit/rollback, special multi-step control |

### 11.1. Writing an Explicit Transaction

```java
try (var session = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .withDefaultAccessMode(AccessMode.WRITE)
            .build())) {

    try (var tx = session.beginTransaction()) {
        tx.run("""
            MERGE (u:User {userId: $userId})
            ON CREATE SET u.createdAt = datetime()
            """, Map.of("userId", "U-101")).consume();

        tx.run("""
            MERGE (p:Product {productId: $id})
            """, Map.of("id", "P-101")).consume();

        tx.commit();
    }
}
```

If an exception occurs before `commit()`, an uncommitted explicit transaction rolls back per driver/server mechanics on close/abort; the application must still classify **lost ACK during the commit phase** rather than assuming nothing was written.

### 11.2. Managed Transactions Usually Keep Retry Logic Cleaner

`executeRead/executeWrite` open the transaction, invoke the callback, commit or roll back, and retry on transient errors. Because the callback may run again, keep it free of external side effects outside Neo4j.

Never claim "a transaction function executes only once."

### 11.3. Read/Write Mode Depends on Transaction Behavior, Not Service Method Names

A service method `getAndTouch(...)` might read and also update `lastSeenAt`. Starting a method name with "get" does not make it read-only; the entire unit of work requires WRITE routing.

## 12. Bookmarks: Seeing Prior Writes Even When Reading in Another Session

An application writes a `FOLLOWS` relationship and immediately issues a read request to return recommendations. If the read hits a member that has not yet applied the change, the user may see "followed" confirmation while the list looks stale.

Neo4j uses **bookmarks** to coordinate causal consistency: a transaction carrying bookmarks from a prior transaction can wait until the required state is applied before executing.

```mermaid
sequenceDiagram
    participant C as Java client
    participant P as Writable member
    participant R as Readable member
    C->>P: executeWrite CREATE/MERGE follow
    P-->>C: Commit + bookmark B
    C->>R: executeRead with bookmark B
    Note over R: Wait for state up to B to be ready
    R-->>C: Result observes the follow
```

This illustrates causal dependency, not a guarantee that every query on every member sees the global latest snapshot **without carrying bookmarks**.

### 12.1. Within One Session, Bookmarks Chain Automatically

Example:

```java
try (var session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (u:User {userId: $userId})
            """, Map.of("userId", "U-101")).consume();
    });

    boolean exists = session.executeRead(tx ->
        tx.run("""
            MATCH (u:User {userId: $userId})
            RETURN count(u) > 0 AS found
            """, Map.of("userId", "U-101"))
            .single()
            .get("found")
            .asBoolean()
    );
}
```

The session manages the causal chain across sequential transactions per driver support. The second transaction's `executeRead` still uses **READ routing**, not necessarily always going to the primary; bookmarks make the reader wait for the required data.

### 12.2. Across Two Independent Sessions, Pass Bookmarks Explicitly

Modern Neo4j Java Driver example:

```java
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.SessionConfig;

Set<Bookmark> committedBookmarks;

try (var writer = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    writer.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (:User {userId: $userId})
            """, Map.of("userId", "U-101")).consume();
    });

    committedBookmarks = writer.lastBookmarks();
}

try (var reader = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .withBookmarks(committedBookmarks)
            .build())) {

    var users = reader.executeRead(tx ->
        tx.run("""
            MATCH (u:User {userId: $id})
            RETURN u.userId AS id
            """, Map.of("id", "U-101"))
            .list(r -> r.get("id").asString())
    );
}
```

Key points:

- Capture `lastBookmarks()` **after the write transaction finishes**.
- Pass bookmarks to the causally dependent read session rather than assuming independent sessions link automatically.
- For multiple dependent transactions, combine bookmarks using supported APIs.
- Never use bookmarks to guarantee synchronization in **MongoDB, Redis, or Cassandra**.
- Never equate bookmarks with pessimistic locks, inspectable transaction IDs, or business event IDs.

### 12.3. Bookmarks Do Not Provide Application-Wide Linearizability

Causal consistency means "transaction B must observe changes it depends on." It does not guarantee B observes **every** concurrent write from all clients across the cluster or obtains a system-wide point-in-time snapshot.

If business logic requires serializable workflows or conflict control, use proper transactions, constraints, locks, or versioning within **Neo4j boundaries**, not bookmarks alone.

### 12.4. Bookmarks Can Add Latency

Readers must wait until dependent state is applied on the serving member. Under high cluster lag, a reader can experience higher latency or timeout even when the read query itself is trivial.

If a use case is analytics that does not require read-your-writes, do not force every read path to wait on the newest global bookmarks. Match consistency contracts to business needs.

## 13. The Bookmark Manager of `executableQuery()`

In modern Java Driver releases, `Driver.executableQuery()` manages bookmarks by default, making it convenient for sequential calls needing causal order.

```java
driver.executableQuery("""
        MERGE (:User {userId: $id})
        """)
    .withParameters(Map.of("id", "U-201"))
    .withConfig(
        QueryConfig.builder()
            .withDatabase("neo4j")
            .build()
    )
    .execute();

var result = driver.executableQuery("""
        MATCH (u:User {userId: $id})
        RETURN u.userId AS id
        """)
    .withParameters(Map.of("id", "U-201"))
    .withConfig(
        QueryConfig.builder()
            .withDatabase("neo4j")
            .withRouting(RoutingControl.READ)
            .build()
    )
    .execute();
```

Example of a WRITE followed by a READ via `executableQuery`. Check exact bookmark manager behavior against your driver version and application concurrency model.

### 13.1. Mixing executableQuery and Sessions Requires Sharing the Causal Context

When one workflow uses `driver.executableQuery()` to write and `driver.session()` to read, share the corresponding bookmark manager:

```java
var config = SessionConfig.builder()
    .withDatabase("neo4j")
    .withBookmarkManager(
        driver.executableQueryBookmarkManager()
    )
    .build();

try (var session = driver.session(config)) {
    var result = session.executeRead(tx ->
        tx.run("MATCH (u:User) RETURN count(u) AS n")
            .single().get("n").asLong()
    );
}
```

This keeps the same causal context across workflows sharing the manager per driver API. Never unconditionally share one manager across unrelated tenants or workloads if doing so causes unrelated requests to wait on each other and increases latency.

### 13.2. Never Treat Bookmarks as Authentication Tokens

A bookmark does not prove a user is authorized to view data. Never replace validation/authorization by accepting a bookmark string from a client and trusting that the client may access whatever database the bookmark references.

Response data must still respect tenant/role checks and avoid leaking unnecessary database metadata.

### 13.3. Do Not Propagate Bookmarks Beyond Workflow Boundaries

If bookmarks are stored/passed across requests, establish contracts for lifetime, database/tenant binding, size/validity checks per API, and tamper protection. In many applications, staying within one session or using an internal manager is simpler than exposing bookmarks as a public API.

## 14. Same Workflow Reads and Writes: Route WRITE and Group into One Transaction

A "follow product if user is eligible" use case needs to:

1. Locate user and product.
2. Check status/existence.
3. Create the relationship.
4. Return confirmation details.

This is **one write transaction**, not a separate "read then write" split into two transactions when protecting invariants.

```java
public record FollowResult(
    String userId,
    String productId,
    boolean linked
) {}

public static FollowResult followIfPresent(
    Driver driver,
    String userId,
    String productId
) {
    try (var session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {

        return session.executeWrite(tx -> {
            var result = tx.run("""
                MATCH (u:User {userId: $userId})
                MATCH (p:Product {productId: $productId})
                MERGE (u)-[:FOLLOWS]->(p)
                RETURN u.userId AS userId,
                       p.productId AS productId
                """, Map.of(
                    "userId", userId,
                    "productId", productId
                ));

            if (!result.hasNext()) {
                return new FollowResult(
                    userId, productId, false
                );
            }

            var row = result.single();
            return new FollowResult(
                row.get("userId").asString(),
                row.get("productId").asString(),
                true
            );
        });
    }
}
```

`false` here means **the query failed to match both endpoints**, without distinguishing whether user or product was missing unless queried further. `MERGE` on the pattern creates the link if absent; node ID uniqueness requires constraints.

### 14.1. Do Not Split READ Then WRITE When Atomicity Protects Invariants

Anti-pattern:

```text
Session A (READ): check user is not yet following
Session B (WRITE): CREATE follow
```

Two clients can both see "not following" and create duplicate relationships unless guarded by constraints, patterns, or locking. If correctness depends on check-and-create, put the condition and mutation inside a Neo4j-backed transaction/model and design uniqueness.

### 14.2. Keep Non-Neo4j Steps Out of Callbacks

Never send emails, publish Kafka messages, or write Redis inside `executeWrite(tx -> ...)`. The driver can retry **the entire callback** on transient errors; external side effects do not roll back with the graph transaction and can run twice.

If an outbox/event is needed, consider writing an event record in Neo4j within the same transaction when design allows, then let an idempotent publisher dispatch it. When the source of truth is MongoDB, use the source's outbox rather than expecting Neo4j and MongoDB to commit together.

## 15. Managed Transactions Can Retry Callbacks

Driver documentation highlights:

- `executeRead` and `executeWrite` create managed transactions.
- Upon errors classified as **transient**, the driver can re-run the callback per retry policy and time budget.
- Callbacks are not guaranteed to execute only once.
- Once the retry budget is exhausted, the exception propagates to the application.

### 15.1. A Callback Containing Only Neo4j Operations Is Safer

```java
try (var session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (p:Product {productId: $id})
            ON CREATE SET p.createdAt = datetime()
            SET p.name = $name
            """, Map.of(
                "id", "P-101",
                "name", "Navy Shirt"
            )).consume();
    });
}
```

Even if the driver retries, the code avoids emitting external side effects from the callback. Still, an unconditional mutation like `SET p.name=$name` **is not automatically business-idempotent under concurrent writers**: a late retry can overwrite a newer name.

### 15.2. Anti-pattern: Sending Email Inside executeWrite

```java
// DO NOT DO THIS:
session.executeWrite(tx -> {
    tx.run("""
        MERGE (:Order {orderId: $orderId})
        """, Map.of("orderId", orderId)).consume();

    emailService.sendOrderCreated(orderId);
    return null;
});
```

If the transaction retries or rolls back after sending the email, the user may receive a notification **for an uncommitted order** or receive duplicate emails.

Replace with a graph transaction recording an operation ID/event record and a reconciled dispatch pipeline. When side effects require exactly-once business effects, idempotency keys at external consumers/providers remain essential.

### 15.3. Retry Does Not Prove Commit Never Happened

Failures can occur **after the server commits but before Java receives the ACK**. If an adapter reports failure and re-submits a command with a new ID, duplicates can result.

Even with internal driver retries, outer application retries must preserve a **stable business operation ID** and verify outcomes.

### 15.4. `executeRead` Callbacks Also Must Be Side-Effect Free

A retried read callback can run Java code multiple times. Never increment internal counters, deduct quotas, send analytics, or mutate global state inside the callback assuming "once only."

## 16. Idempotency and Constraints: Write Routing Does Not Prevent Duplicate Data

Routing handles **sending the transaction to the right member role**. It does not replace identity modeling, uniqueness, or duplicate handling.

Suppose two concurrent requests create user `U-101`. Using:

```cypher
CREATE (:User {userId: 'U-101'});
```

without a uniqueness constraint can create two nodes sharing `userId`.

### 16.1. Put Constraints on Identifiers

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.userId IS UNIQUE;
```

Create constraints via permission-controlled migrations, not inside every business transaction.

With a constraint in place, `MERGE (u:User {userId:$id})` is the standard pattern to find or create a node by business ID.

### 16.2. Do Not Treat MERGE as Always "Exactly Once"

`MERGE` matches or creates based on a pattern. If properties in the pattern are unstable, a retry with differing payload can produce differences. On multi-node/relationship patterns, schema and concurrency can still create unintended duplicates without constraints/locks.

Best practices:

- Define stable business IDs.
- Create appropriate uniqueness constraints.
- For an important **intent**, use an `operationId` and record the outcome.
- Retry with the same ID and verified payload; reject matching IDs with differing intent.
- Never generate random IDs inside a retry callback when replays must map to one request.

### 16.3. Generating UUIDs Inside a Callback Is Risky

```java
// RISKY:
session.executeWriteWithoutResult(tx -> {
    String newId = java.util.UUID.randomUUID().toString();
    tx.run("""
        CREATE (:Order {orderId: $id})
        """, Map.of("id", newId)).consume();
});
```

If the callback re-runs due to a transient failure, `newId` differs between attempts. That can create duplicate business entities or make verifying the committed intent difficult. Generate IDs/`operationId` **before the callback** and keep them fixed across attempts.

## 17. Reading from Secondaries: Freshness, Bookmarks, and SLAs

The benefit of read routing is distributing read queries. Potential trade-offs include:

- Read replicas/members have not yet applied the latest writes.
- Replication lag combined with large graph traversals.
- Waiting on bookmarks when reads depend on just-committed writes.
- Readable members may differ in latency and cache warmth.
- Routing/discovery overhead during failover.

### 17.1. Different Reads Have Different Freshness Needs

| What Is Being Read? | Freshness Requirement | Recommendation |
| --- | --- | --- |
| General product recommendations | Can tolerate brief lag | READ routing, monitor projection age |
| "Just followed successfully" page | Must see the follow just written | Bookmark / same-session causal read |
| Account authorization config | May require strict freshness | Stronger transaction/consistency boundary |
| Historical batch analytics | May need snapshot semantics | Dedicated query/transaction design |
| Query driving a write decision | Read must uphold transactional invariants | Combine read + write inside a WRITE transaction |

Never apply one global rule "all reads hit secondaries and never wait" when the business also has causal-consistency flows.

### 17.2. Bookmarks and Failover

When the driver routes a read with bookmarks, the serving member may need to wait for state propagation. If members become unreachable or time out, handle errors/timeouts per policy—**never drop bookmarks to return stale data when the UI expects fresh writes**.

If business logic allows stale reads, use a non-bookmarked read path and document that contract clearly.

### 17.3. Do Not Infer a Fixed Physical Host from "Read Route"

Neo4j may allow the primary to serve reads, or use server-side routing/proxies depending on configuration. Tests should verify **logical routing/roles** and availability rather than hardcoding that read IPs must differ from write IPs in every deployment.

## 18. Failover: When the Primary Changes While Writing

A cluster may elect a new leader/primary due to restarts, network events, maintenance, or failures. With `neo4j://`, the driver can refresh its routing table and route transactions to the appropriate member per supported rules.

```mermaid
sequenceDiagram
    participant App as Java service
    participant D as Neo4j driver
    participant Old as Old primary
    participant New as New primary
    App->>D: executeWrite operationId=op-701
    D->>Old: RUN + COMMIT
    Old--xD: Connection lost
    Note over D,App: Cannot tell whether COMMIT ACK was sent
    D->>New: Rediscover write route / retry per policy
    New-->>D: Result or error
    D-->>App: Success / transient failure / uncertain outcome
```

Failures during execution can happen at distinct phases:

1. **Before sending:** proof it did not commit; safe to retry per policy.
2. **After server receipt but before ACK:** unknown whether mutation committed.
3. **During commit:** outcome may be indeterminate.
4. **After complete ACK:** considered succeeded per configured Neo4j/cluster contract.

Driver routing/retries improve availability, yet they never replace **application idempotency**.

### 18.1. Use the Right URI for Cluster Discovery

If Java connects to `bolt://old-primary:7687`, when the old primary dies it keeps targeting that host (unless behind an external routing proxy). With `neo4j://...`, the routing table discovers eligible members provided seeds, discovery, reachable addresses, and cluster state permit.

Never assume changing the URI scheme alone handles every failure; test DNS/TLS/proxies, advertised addresses, election times, and retry budgets.

### 18.2. Do Not Retry Infinitely When No Writable Member Exists

If the cluster lacks a writable member or quorum, hammering readers with retries only generates load and errors. Return a temporary unavailable error, bound retries/deadlines, and never fake success.

### 18.3. TransientError Differs from Validation/Permission Errors

The driver retries properly classified transient errors; do not retry when:

- Cypher syntax is invalid.
- A constraint violation reflects a real business duplicate.
- Unauthorized/forbidden.
- Input violates validation rules.
- Target database or schema is missing in the deployment.

Error classifiers must inspect supported exception types/codes/statuses rather than matching free-form message strings.

## 19. Transaction Atomicity Differs from Separate Read-Then-Write Operations

Neo4j supports ACID transactions within a database and version capabilities. If a transaction contains:

```cypher
MATCH (u:User {userId: $userId})
MATCH (p:Product {productId: $productId})
MERGE (u)-[:FOLLOWS]->(p)
SET u.lastFollowAt = datetime()
```

and all statements execute in **one Neo4j transaction**, commit/rollback applies to that entire transaction.

Unlike:

```text
Tx 1 READ: user exists
Tx 2 WRITE: add follow
Tx 3 WRITE: update timestamp
```

Three independent transactions can leave intermediate states after failures.

### 19.1. Write Then Read Inside One Transaction: WRITE Route

A use case creating an order graph edge and returning the new relationship can use `executeWrite` and read inside the same callback:

```java
var result = session.executeWrite(tx -> {
    return tx.run("""
        MATCH (u:User {userId: $userId})
        MATCH (p:Product {productId: $productId})
        MERGE (u)-[:BOUGHT]->(p)
        RETURN u.userId AS userId, p.productId AS productId
        """, Map.of(
            "userId", userId,
            "productId", productId
        )).single();
});
```

At the driver level, returning a materialized `Record` works when values are scalars; for node/relationship objects consider transaction lifetimes and mapping to DTOs to avoid resource coupling, and never return a lazy `Result`. Good practice: convert to a Java record/domain DTO inside the callback.

### 19.2. Do Not Use Bookmarks Instead of Transactions Where Atomicity Is Needed

Bookmarks only enforce **causal ordering across coordinated transactions**; they do not make the three separate transactions above commit all-or-nothing.

### 19.3. Neo4j Transactions Do Not Span Redis/MongoDB/Cassandra

If one Java service method runs:

```text
Neo4j: create relationship
MongoDB: insert event
Redis: invalidate cache
Cassandra: append activity
```

a Neo4j transaction will not roll back changes in the other three stores. Use a transactional outbox at the **authoritative store**, sagas/compensation/idempotent consumers, and projection versioning as needed.

## 20. Spring Data Neo4j: Mark Read-Only Appropriately

Many applications do not call `Driver` directly everywhere and instead use Spring Data Neo4j (SDN), `Neo4jRepository`, `Neo4jClient`, or `Neo4jTemplate`.

In modern SDN releases, certain built-in read repository methods are marked read-only; custom queries and service transactions may need explicit declarations.

Example:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.transaction.annotation.Transactional;

public interface ProductGraphRepository
        extends Neo4jRepository<ProductNode, String> {

    @Transactional(readOnly = true)
    @Query("""
        MATCH (p:Product {productId: $productId})
        RETURN p
        """)
    ProductNode findOneForView(String productId);
}
```

`ProductNode` is a project-defined Spring Data Neo4j entity. Verify mappings/configuration and generated queries/transactions in your actual SDN version.

### 20.1. Why Does `@Transactional(readOnly = true)` Matter?

If a custom `@Query` lacks read-only intent, Spring Data may default to write mode to support queries that mutate state. Marking **truly read-only** methods read-only allows the SDN/driver layer to choose read routing per version behavior.

**Never** mark Cypher methods containing `MERGE`, `CREATE`, `SET`, `DELETE`, write procedures, or other side effects as read-only.

### 20.2. The Outermost Service Transaction Can Dictate Context

If a service calls several repository methods inside an outer `@Transactional` scope, whether that transaction is `readOnly` or write shapes the unit of work. An inner method annotated `readOnly` will not necessarily trigger a new `READ` transaction route if it joins an outer write transaction.

Inspect propagation and `Neo4jTransactionManager` behavior in practice rather than looking only at a single method annotation.

### 20.3. `@Transactional` Is Not Global Across Multiple Transaction Managers

A Spring Boot application may use MongoDB, Neo4j, Cassandra, and an RDBMS concurrently. With multiple transaction managers, know which manager each `@Transactional` binds to and which resources participate.

Never assume one `@Transactional` spanning Neo4j + MongoDB + Redis forms a distributed transaction; each store keeps its own boundary unless coordinated explicitly.

### 20.4. Spring Data Preserves Causal Bookmarks Within Supported Contexts

SDN includes bookmark management for supported transaction chains, yet it **does not automatically place all independent HTTP requests** into one global causal chain. When read-your-writes is needed across async jobs or processes, design causal tokens/operation IDs explicitly and test in practice.

## 21. Read/Write Routing in Application Architecture

Express intent at method/service boundaries instead of parsing Cypher strings with regex.

One design direction:

```java
public interface GraphReadPort {
    List<String> followedProductIds(String userId);
}

public interface GraphWritePort {
    void follow(String userId, String productId);
}
```

Adapter:

```text
GraphReadPort   -> executeRead / RoutingControl.READ
GraphWritePort  -> executeWrite / RoutingControl.WRITE
```

Advantages:

- Code reviews immediately spot which commands mutate state.
- Read and write metrics separate cleanly.
- Retry/idempotency policies attach naturally to write intents.
- Read/write routing tests have clear targets.
- Read-only queries do not accidentally run on the primary via defaults.

### 21.1. Avoid a Single `runCypher(String query)` Function for All Use Cases

Anti-pattern:

```java
public List<Map<String, Object>> execute(String cypher) {
    // Unknown whether query is read, write, schema, procedure...
    return runAndCollect(cypher);
}
```

A generic executor loses authorization granularity, routing optimization, deadlines, and idempotency. If tooling requires a shared executor, enforce **declared query intent**, whitelists, and strict permissions.

### 21.2. Method Names Alone Are Not Reliable Signals

`findAndMarkViewed` is not read-only because it has a side effect. `MERGE` is also a write even when only "getting or creating" a node. A `CALL procedure` may write data even if it starts with `CALL` or `MATCH`.

Cypher code, procedure privileges, and expected mutations determine the mode.

## 22. Security: Read Routing Does Not Replace a READ Role

Separate two layers:

- **Routing:** driver picks where to send a transaction.
- **Authorization:** Neo4j decides what a user/role may do on databases/nodes/relationships/properties.

Never rely on `SessionConfig.withDefaultAccessMode(READ)` to protect public endpoints from write Cypher. Depending on database/proxy/server-side routing config, sending an operation in read mode must not be treated as an enforceable security ban.

Requirements:

1. Dedicated read-only credentials/roles for read-only services where appropriate.
2. Never grant application roles unneeded schema/admin privileges.
3. Parameterize values; never concatenate node/user IDs into Cypher.
4. Whitelist labels/relationship types in any dynamic query builder.
5. Enforce tenant/owner checks in both queries and the authorization layer.
6. Encrypt transport using deployment-required URI/TLS schemes.
7. Never log passwords/tokens or raw sensitive properties.
8. Restrict side-effecting procedures and execution rights.
9. Separate secrets across production/dev and rotate them.
10. Audit high-risk write/schema operations.

### 22.1. Query Parameters and Cypher Injection

Avoid:

```java
String cypher =
    "MATCH (u:User {userId: '" + userInput + "'}) RETURN u";
```

Use:

```java
tx.run("""
    MATCH (u:User {userId: $userId})
    RETURN u.userId AS id
    """, Map.of("userId", userInput));
```

Binding values separates query structure from data. When queries need dynamic relationship types/labels, simple parameters are not supported everywhere across versions; use whitelists or version-supported dynamic syntax and test against your Neo4j version.

### 22.2. Tenant/Database Routing Must Be Validated

If the app picks a database per tenant, never write:

```java
.withDatabase(httpRequest.getParameter("database"))
```

without validating the tenant → database mapping. A database name is the **target datastore**, not merely a display filter.

## 23. Performance: What Read Routing Helps With and What It Does Not

Declaring read routing properly distributes read-heavy workloads across readable members, relieving pressure on the write route. Still, performance depends on query plans, indexes, graph density, and result sizes.

| Problem | Does Routing Help? | Other Measures Needed |
| --- | --- | --- |
| All READ queries defaulting to WRITE | Can offload the write route | Use `executeRead` or `RoutingControl.READ` |
| Unindexed identity `MATCH` | Does not fix query plans | Constraints/indexes, `PROFILE`/`EXPLAIN` |
| Huge traversal fan-out | Only spreads cost across readers | Bound depth, cardinality, query model |
| Client querying one node per request | Does not remove N+1 queries | Cypher `UNWIND`/batching + mapping |
| Long-running READ transactions | Can still tie up connections long | Consume/stream properly, bound transactions |
| Replicas lagging behind bookmarks | Can increase causal read latency | Monitor lag and set appropriate SLOs |
| Writer/leader busy with updates | READ routing removes some read load | Improve write model / transaction batching |
| Exhausted connection pool | Does not expand pool size | Backpressure, close sessions/results, capacity |
| Hot relationship patterns | Does not eliminate contention | Identity/uniqueness/locking model |

### 23.1. Index Before Adding More Readers

Example lookup by user ID:

```cypher
MATCH (u:User {userId: $userId})
RETURN u.userId;
```

Put a uniqueness constraint or appropriate index on `:User(userId)` when it is a common identity lookup. Use `EXPLAIN`/`PROFILE` on production-like data to confirm index seeks/scans and cardinality rather than assuming routing makes queries fast.

### 23.2. Never Use `list()` on Queries Returning Millions of Nodes

A transaction callback:

```java
return session.executeRead(tx ->
    tx.run("MATCH (n) RETURN n").list()
);
```

can materialize massive data in the JVM. When the UI needs 50 results, design keyset/cursor pagination or identity lookups rather than loading the database and slicing in Java.

### 23.3. `UNWIND` Reduces Round Trips for Bulk Writes

Instead of one transaction/query per event:

```cypher
UNWIND $events AS event
MATCH (u:User {userId: event.userId})
MATCH (p:Product {productId: event.productId})
MERGE (u)-[:FOLLOWS]->(p);
```

In Java, pass a size-bounded `List<Map<String,Object>>` via `Map.of("events", chunk)`. Chunking protects transaction memory/time and avoids hotspots; `UNWIND` alone does not make side effects exactly-once across retries or duplicate events.

### 23.4. Routing Does Not Guarantee Perfect Load Balancing

Readers do not necessarily receive identical request counts. Drivers weigh routing policies, member availability, connection pools, transaction lifetimes, and caches. Measure **per-member traffic** alongside application throughput, not just "read mode" flags in code.

## 24. Connection Pools, Session Concurrency, and Timeouts

`Driver` typically manages connection pools; sessions borrow connections as needed and return them once transactions/results complete.

Principles:

1. Create one Driver per application lifecycle, not per request.
2. Give each concurrent unit of work **its own session**; never share Sessions across threads.
3. Use try-with-resources to close sessions even on exceptions.
4. Consume results and close transactions promptly.
5. Bound active transactions; never spawn unbounded futures.
6. Align timeouts/transaction timeouts/retry time budgets with SLAs.
7. Monitor connection acquisition time, pool utilization, and active transactions.
8. On timeouts, never assume a write rolled back if the commit ACK may have been lost.

### 24.1. TransactionConfig Example

```java
import java.time.Duration;
import java.util.Map;
import org.neo4j.driver.TransactionConfig;

var txConfig = TransactionConfig.builder()
    .withTimeout(Duration.ofSeconds(5))
    .withMetadata(Map.of(
        "operation", "findFollowedProducts",
        "component", "graph-read-service"
    ))
    .build();

try (var session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    var skus = session.executeRead(tx ->
        tx.run("""
            MATCH (u:User {userId: $userId})
                  -[:FOLLOWS]->(p:Product)
            RETURN p.productId AS id
            """, Map.of("userId", userId))
            .list(r -> r.get("id").asString()),
        txConfig
    );
}
```

`withMetadata` aids transaction tracing on the server. Send only metadata **free of PII/secrets** and avoid millions of distinct high-cardinality labels.

### 24.2. Timeouts Differ from Transaction Retry Timeouts

The driver has a retry time budget for managed transactions; server transaction timeouts bound running transactions. Outer HTTP deadlines must be accounted for in the **end-to-end budget**; if the API gateway times out while the database finishes, the app needs idempotency/reconciliation.

Never set `maxTransactionRetryTime` infinitely high to mask prolonged leader loss.

### 24.3. ResultSummary Is for Observability, Not Just a Success Flag

From `Result.consume()` or `executableQuery()`, you obtain summaries/counters. Values like `nodesCreated`, `relationshipsCreated`, or `containsUpdates()` help observe mutations.

Never conclude `nodesCreated=0` means failure: `MERGE` matches existing nodes without creating new ones. For create-only semantics or uniqueness conflicts, rely on constraints, operation IDs, and explicit outcome policies.

## 25. Driver Errors: Choose Retry or Reconciliation Based on Evidence

Error categories to separate:

| Situation | Appropriate Handling |
| --- | --- |
| Syntax/invalid Cypher | Fix code/query; do not retry like a network error |
| Validation/constraint violation | Map to business error when evidenced |
| Authentication/authorization failure | Security/config error; never switch routes to bypass |
| No writable member / cluster unavailable | Bounded retry or return service unavailable |
| Connection lost before/during commit | May be UNKNOWN; reconcile |
| SessionExpired / transient routing issue | Let managed transaction retry within time budget |
| Read query yields no results | No records matched, distinct from timeout |
| Read mode receives write query | Wrong intent/routing or permission/config; fix code |
| Bookmark wait expired | Do not assume data does not exist; may be replica lag |

### 25.1. Classify Neo4jException by Code/Status

Java Driver releases expose exception hierarchies such as `Neo4jException`, `ServiceUnavailableException`, `SessionExpiredException`, and server error codes. When handling:

```java
try {
    return readGraph(driver, userId);
} catch (org.neo4j.driver.exceptions.Neo4jException e) {
    String code = e.code();
    // Map code to deliberate error categories.
    throw e;
}
```

use **supported error codes/statuses** rather than matching free-form message strings. Error codes/GQL statuses can evolve across Neo4j versions, so test compatibility.

### 25.2. Never Wrap Managed Transactions in an Infinite Retry Loop

Anti-pattern:

```java
while (true) {
    try {
        session.executeWrite(tx -> performWrite(tx));
        break;
    } catch (Exception ignored) {
        // Triggers retry storm, swallows validation errors too.
    }
}
```

Inside managed transactions, the driver already retries eligible transient errors. Application-level retries must clarify **retry ownership**, deadlines, attempt caps, backoff/jitter, and operation IDs.

### 25.3. Do Not Turn Write Timeouts into "Not Written"

```text
Client sends CREATE relationship
Server COMMITs
Network drops before ACK
Client sees exception
```

Resending `CREATE` with a new relationship ID can produce duplicates. Using `MERGE`/constraints/idempotency keys reduces risk, yet you must still distinguish "already present from this intent" from "already present from a different intent."

### 25.4. Error Boundaries Should Expose Clear Outcomes

Example:

```java
public enum GraphWriteOutcome {
    APPLIED,
    ALREADY_APPLIED,
    CONFLICT,
    NOT_FOUND,
    REJECTED,
    UNKNOWN
}

public record GraphCommandResult(
    String operationId,
    GraphWriteOutcome outcome,
    String safeErrorCode
) {}
```

Not every use case needs all six states. Still, when retries and failover exist, a single boolean `success=false` rarely suffices to separate conflicts from indeterminate outcomes.

## 26. Testing Routing on a Real Cluster or Equivalent Topology

Unit tests mocking `driver.session()` only prove the app calls the right APIs, **not** that the cluster routes to the right members.

Matrix:

| Scenario | What to Verify |
| --- | --- |
| `neo4j://` URI, healthy cluster | Driver discovers routing table per config |
| `bolt://` URI, fixed host | Does not assume client routing to other hosts |
| `executeRead` from Java | Read query succeeds on READ route |
| `executeWrite` from Java | Write succeeds on WRITE route |
| `executableQuery()` without READ config | Defaults to WRITE, even for Cypher MATCH |
| `executableQuery()` `RoutingControl.READ` | READ route is selected |
| `Session.run()` default WRITE | Does not parse Cypher into READ |
| `Session.run()` with `AccessMode.READ` | Read-only implicit transaction per session mode |
| `executeWrite` on READ-default session | Managed write overrides session default |
| `executeRead` on WRITE-default session | Managed read overrides session default |
| WRITE query attempted in READ | Fails cleanly with error/permission; READ is not an ACL |
| Session A writes, Session B reads unbookmarked | Measure stale-read behavior under lag/failure model |
| Session B carries A's bookmark | Causal dependency upheld per contract |
| Mixing executableQuery + Session | Share bookmark manager when needed |
| Primary leaves cluster mid-write | Routing refresh and retry outcome |
| Connection lost on commit | Does not falsely report rollback; idempotency/reconcile |
| Reader lags behind bookmark | Measure wait/timeout; never fake missing data |
| Wrong database name | Detects error/schema mismatch before returning success |
| Unreachable advertised address | Seed connect may succeed while routing fails |
| TLS hostname/cert mismatch | Fails closed; never disables TLS silently |
| Concurrent multi-thread Sessions | Avoids data races via session-per-task |
| Slow query / large result | Backpressure enforced, no unbounded materialization |
| Spring `@Transactional(readOnly=true)` | SDN path uses appropriate READ routing |
| Spring outer WRITE transaction | Inner read does not turn outer transaction into READ |
| Neo4j read-only role | Cannot write even when forcing WRITE route |
| Multi-store workflow | Does not assume Neo4j commit implies Redis/MongoDB commit |

### 26.1. Observing Serving Routes Without Hardcoding Server Names

Depending on driver/server version, inspect `ResultSummary.server().address()` or driver/debug logs and per-member metrics. An integration test can record which server handled READ/WRITE transactions and compare against current topology/roles.

Never assert "reads must be served by fixed IP X"; read routes may use primaries or secondaries, and the driver refreshes as cluster state changes.

### 26.2. Testing Causal Consistency

A three-step test:

1. Session A writes a node/relationship with a unique ID.
2. Capture bookmarks after commit.
3. Session B with those bookmarks runs `executeRead` and verifies the new data is visible.

Measure latency, propagation waits, and failures when readers lag.

### 26.3. Failover Chaos Test with Operation IDs

Prepare a batch of operation IDs:

```text
op-001, op-002, ..., op-500
```

Write each ID with acknowledgement tracking, disconnect the primary at varying points, then inspect acknowledged operations vs. `UNKNOWN` operations. Whenever an attempt may have committed before timeout, retries must reuse the same operation ID rather than minting new random IDs.

### 26.4. Testing Callback Side Effects

Place a fake email publisher inside a managed transaction in a test environment and simulate a transient retry to **demonstrate that the flawed design calls the publisher multiple times**; then move the side effect to an idempotent workflow/outbox and retest.

Never induce production failures or destabilize shared systems to prove the point.

## 27. Practice Scenarios

### Exercise A: 90% Read Traffic, Yet the Primary Is Overloaded

A service runs only `MATCH ... RETURN` through default `session.run()`. The cluster has several readable members, yet primary CPU is high.

**Task:** Identify the likely cause and fix the Java API usage.

**Hint:** Implicit transactions default to WRITE routing because the driver does not parse Cypher. Switch to `executeRead`, session `AccessMode.READ`, or `executableQuery` with `RoutingControl.READ`. Also inspect indexes/plans before concluding routing is the sole cause.

### Exercise B: `bolt://` Targeting Old Host After Failover

Production uses `bolt://node-a:7687` despite running a cluster. Node A goes down; Java continually reports unavailable.

**Task:** Explain why the driver does not discover the new primary via a client routing table.

**Hint:** `bolt://` makes a direct connection. Use a `neo4j://` URI with cluster-supported seed/routing configuration, verify advertised addresses and TLS, and drill failover.

### Exercise C: Immediate READ After WRITE Misses Data

Session A commits a follow successfully; independent Session B queries via READ route and does not see the relationship yet.

**Task:** Analyze and propose causal control.

**Hint:** Pass bookmarks from A → B, or reuse one session / share a `BookmarkManager`. When UI promises read-your-writes, never drop bookmarks just to return stale results faster.

### Exercise D: Write Query Inside `executeRead`

A service runs:

```cypher
MATCH (u:User {userId:$id})
SET u.lastSeenAt=datetime()
RETURN u
```

wrapped in `executeRead`.

**Hint:** The query mutates state despite starting with `MATCH`. Use a WRITE transaction; do not treat READ routing as a security rule.

### Exercise E: Email Sent Twice

An `executeWrite` callback creates an order node and calls the email service before returning. The driver retries the transaction on a transient error.

**Hint:** Callbacks can re-run. Never run external side effects inside callbacks; use outbox, operation IDs, and idempotent dispatch.

### Exercise F: Do Bookmarks Make All Reads Latest?

Client A obtains a bookmark after writing A. Another client concurrently commits B; a reader carrying A's bookmark runs a query.

**Hint:** Bookmarks enforce causal dependencies related to A, not automatically visibility of unrelated concurrent write B.

### Exercise G: Spring `@Query` Read Running on Write Route

A repository has a read custom `@Query` lacking `@Transactional(readOnly=true)`, and server logs show read traffic hitting the write member.

**Hint:** Check SDN default transaction semantics and outer service transactions; annotate `readOnly` at the proper method/service boundary and verify on a real cluster/version.

### Exercise H: Invalid TLS URI

An application uses `neo4j+s://...` and hits a certificate error. A developer suggests switching to `neo4j://` as a quick fix.

**Hint:** Wrong security fix. Verify hostname/cert chain, cert expiry, trust stores, and provider-recommended scheme; never drop encryption/verification to bypass a config issue.

### Exercise I: Writing Relationship and Updating Redis Cache

Neo4j commits the follow successfully, while Redis invalidation fails.

**Hint:** There is no shared transaction. Use versioned projections, invalidation retries, outbox, or reconciliation; never assume Neo4j rolled back because Redis failed.

### Exercise J: Unknown Outcome After Commit Timeout

Java submits a transaction creating a new relationship and loses the ACK. The application retries using a fresh random event ID each time.

**Hint:** Duplicate risk. Keep `operationId`/business keys fixed, enforce uniqueness constraints, and reconcile intent; driver routing does not solve idempotency.

## 28. Code Review Checklist for Neo4j Read/Write Routing

1. **Is the connection URI `neo4j://` or `bolt://`?** Does it match deployment and routing requirements?
2. **TLS** uses an approved scheme? Certificate validation is never bypassed?
3. **Advertised addresses** and DNS are reachable from pods/clients?
4. Is **database** explicitly set via `SessionConfig`/`QueryConfig`?
5. Does `Driver` have a singleton lifecycle with sensible startup connectivity checks?
6. Are Sessions short-lived, closed properly, and never shared across threads?
7. Do pure read queries use `executeRead`/`RoutingControl.READ`?
8. Do write queries use `executeWrite`/proper write routing?
9. Does anyone assume `Session.run` parses Cypher to route READ?
10. Does anyone assume `Driver.executableQuery` routes READ by default?
11. Does any query starting with `MATCH` contain `SET/MERGE/CREATE/DELETE` or write procedures?
12. Is `readOnly` mistakenly used as security authorization instead of Neo4j roles?
13. Is **read-your-writes** needed across transactions/sessions?
14. If so, are bookmarks/`BookmarkManager` passed properly and tested?
15. Is read replica lag acceptable on eligible endpoints?
16. Can transaction callbacks retry safely without external side effects?
17. Do IDs/`operationId` stay fixed across retries/failovers?
18. Are appropriate uniqueness constraints present for `MERGE`/business keys?
19. Are managed transactions used for work units needing Neo4j atomicity?
20. Are implicit-only syntax cases like `CALL IN TRANSACTIONS` handled deliberately?
21. Are `Result` values consumed/mapped before closing the session/transaction?
22. Are result sizes, fetch sizes, page limits, and transaction timeouts bounded?
23. Do multi-layer retry policies have bounded deadlines and backoff?
24. Does the app distinguish `CONFLICT`, `NOT_FOUND`, `UNKNOWN`, and unavailable?
25. Are Spring Data custom read methods annotated `@Transactional(readOnly=true)` properly?
26. Are Spring transaction managers for Neo4j/MongoDB/RDBMS kept clearly separated?
27. Are per-member read/write traffic and failover latency measured?
28. Are real cluster tests run for routing, bookmarks, failover, and permissions?
29. Are tenant/database selection and Cypher parameters strictly controlled?
30. Is it clear Neo4j transactions do not span Redis, Cassandra, or MongoDB?

## 29. Decision Summary

| Need | Preferred API / Mode | Notes |
| --- | --- | --- |
| One simple read query | `driver.executableQuery(... RoutingControl.READ)` | Configure database explicitly |
| Multi-statement read unit | `session.executeRead(...)` | Driver routes READ with managed retry |
| Multi-statement write unit | `session.executeWrite(...)` | Atomic in Neo4j, replay-safe callback |
| Write callback returning nothing | `executeWriteWithoutResult(...)` | No side effects outside Neo4j |
| Implicit read query | `Session.run(...)` with `AccessMode.READ` | Consume result; different retry semantics |
| Implicit write needing special syntax | `Session.run(...)` in WRITE mode | Understand transaction behavior |
| Explicit caller-controlled commit | `beginTransaction` | Handle errors and retries manually |
| Read-your-writes across sessions | `lastBookmarks` + `withBookmarks` | Can increase read latency |
| Mixing executableQuery and sessions | Share `BookmarkManager` when needed | Do not couple unrelated causal chains |
| Spring Data Neo4j read query | `@Transactional(readOnly=true)` as suitable | Verify outer transaction and version |
| Direct host debugging | `bolt://` | No automatic cluster read/write routing discovery |
| Cluster-aware standard app | `neo4j://` / `neo4j+s://` per deployment | Routing table, advertised addresses, TLS |

## 30. Key Takeaways

- **`neo4j://` differs from `bolt://`**: the Neo4j scheme enables routing/discovery, while the Bolt scheme connects directly to a host.
- **`executeRead` and `executeWrite` declare transaction intent**, letting the driver pick the proper read/write route in a cluster.
- **`Session.run()` and `Driver.executableQuery()` do not parse Cypher to infer read-only intent**; specify READ mode/routing explicitly when needed.
- **Session default mode does not override managed transaction mode**: `executeRead`/`executeWrite` dictate their respective modes.
- **Read routes do not guarantee a fixed secondary**; topology/cluster policy picks the serving member.
- **Read-your-writes across multiple sessions requires causal context**; use bookmarks or a bookmark manager per version and workflow.
- **Bookmarks are not an application-wide linearizable snapshot**, much less a cross-store transaction.
- **Managed transaction callbacks may execute multiple times**; never put email/Kafka/Redis side effects inside callbacks.
- **Routing does not solve duplicates, validation, or authorization**; use constraints, operation IDs, database roles, and retry/reconciliation.
- **Drivers can be shared; Sessions must not be shared across threads**; consume Results and close resources properly.
- **Spring Data Neo4j needs read-only transactions on truly read-only queries** to leverage routing, without treating `readOnly` as a security control.
- **Cluster failover can leave commit outcomes uncertain**; bound retries, maintain idempotency, and test on real topologies.

## 31. Version-Specific References

This lesson uses modern Neo4j Java Driver terminology and APIs (especially patterns common in 5.x/6.x). Before shipping code to production, verify against your project's pinned dependency and server versions:

- [Neo4j Java Driver Manual — Connection and clustering](https://neo4j.com/docs/java-manual/current/connect/)
- [Neo4j Java Driver Manual — Connection URI, routing and TLS](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Java Driver Manual — Query with executableQuery](https://neo4j.com/docs/java-manual/current/query-simple/)
- [Neo4j Java Driver Manual — Managed transactions and access modes](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Implicit transaction/Session.run](https://neo4j.com/docs/java-manual/current/query-advanced/)
- [Neo4j Java Driver Manual — Bookmarks and causal consistency](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver Manual — Performance recommendations](https://neo4j.com/docs/java-manual/current/performance/)
- [Neo4j Java Driver Manual — Upgrade notes between driver generations](https://neo4j.com/docs/java-manual/current/upgrade/)
- [Spring Data Neo4j Reference — FAQ: read-only transactions and cluster](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Operations Manual — Cluster routing](https://neo4j.com/docs/operations-manual/current/clustering/setup/routing/)

In particular, bookmark APIs and implicit transaction retry rules vary across driver generations. Never copy a method from Driver 6.x into a 4.x project without checking compatibility. **This lesson completes the Knowledge authoring step; testing on a real cluster and academic Content QA are carried out in the next phase of the module workflow.**
