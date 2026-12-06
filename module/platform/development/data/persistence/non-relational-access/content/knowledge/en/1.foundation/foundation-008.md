# Roadmap from Java Connectivity to Correct Reads/Writes, Testing, and Operations

## 1. The Destination of the Roadmap

A Java application that can call MongoDB, Redis, Cassandra, or Neo4j has only passed the connectivity step. A reliable data access layer must also answer: under which keys is data stored, which operations are atomic, do read-after-write calls see fresh data, can timeouts be retried safely, and how are incidents detected before users are impacted.

Within **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, we examine how Java works with four NoSQL storage styles: **document**, **key-value**, **wide-column**, and **graph**. The goal is progressing from a local working example to a design with testing, observability, and operational plans; it does not assume all four databases must be put into one system.

After this lesson, learners can:

1. Select a storage model based on query questions, scale, and consistency needs.
2. Set up Java drivers, manage connections, and configure security.
3. Design keys, indexes, queries, and writes around business invariants.
4. Distinguish successful writes, duplicate writes, concurrent conflicts, and unknown outcomes caused by timeouts.
5. Write integration tests for real database behavior, including failure cases.
6. Build metrics, alerts, and deployment, backup, and recovery procedures.

### Map of the Four Data Models

| Model | Illustrative Technology | Strong When | Questions to Answer Before Choosing |
|---|---|---|---|
| Document | MongoDB | Entities with JSON/BSON structure, multi-attribute queries, document updates | How large can documents grow? Which queries and indexes are truly needed? |
| Key-value | Redis | Caches with TTL, sessions, counters, key-based state access | Is Redis the primary data source or a regenerable copy? What happens when TTL expires? |
| Wide-column | Cassandra | High-volume distributed writes, predefined partition-based queries | Which partition key distributes load evenly? What consistency level is required? |
| Graph | Neo4j | Finding relationships, paths, multi-hop connection patterns | Which relationships are central? What are query depth and entry indexes? |

**Guiding principle:** design **queries and data invariants** first, then decide tables/documents/keys/vertices-edges and driver APIs.

## 2. Stage 0 — Define Business Logic and Read/Write Contracts

Use a central scenario: an order management service. The system needs to write orders, fetch orders by ID, list orders by customer, and transition statuses without skipping processing steps.

Example data contract:

| Attribute | Meaning | Rule |
|---|---|---|
| <code>orderId</code> | Order identifier | Unique, immutable |
| <code>requestId</code> | Order creation request identifier | Used to detect repeated requests |
| <code>customerId</code> | Order owner | Enables listing orders by customer |
| <code>status</code> | <code>CREATED</code>, <code>PAID</code>, <code>CANCELLED</code> | Only valid state transitions allowed |
| <code>version</code> | Order version | Incremented on conditional updates |
| <code>createdAt</code> | Creation timestamp | Used for stable sorting and pagination |

Operations should be defined by behavior, not just CRUD names:

- <code>createOrder(requestId, ...)</code>: resending the same <code>requestId</code> does not create a second order.
- <code>findOrder(orderId)</code>: distinguishes not found from an unreachable system.
- <code>listOrders(customerId, cursor, limit)</code>: stable ordering, bounded result size.
- <code>markPaid(orderId, expectedVersion)</code>: if the order was already modified, returns a conflict instead of overwriting newer data.

Next, specify non-functional requirements: expected read/write rates, target p95/p99 latency, data retention period, deployment region count, acceptable data-loss tolerance, stale-read tolerance, incident recovery time, and operational budget. Concrete numbers must come from real workload needs.

A solid read/write contract distinguishes five concepts:

1. **Atomicity:** which changes must happen together?
2. **Read visibility consistency:** do immediate read-after-write, replica reads, and cross-region reads have the same requirements?
3. **Durability:** when the driver receives an acknowledgment, how far has data been persisted and replicated?
4. **Uniqueness and idempotency:** does running the same request twice cause extra side effects?
5. **Availability under failure:** how do timeouts or connection drops affect retry decisions?

None of these five properties can be inferred simply because an API returns a result object.

## 3. Stage 1 — Java Connectivity with Proper Lifecycle

### 3.1. Shared Connection Foundation

Install a driver compatible with your Java version and deployed server; pin versions in the project dependency manager (Maven/Gradle). In configuration:

- Load server addresses, credentials, database/keyspace names, TLS, and timeouts from configuration or a secret store; avoid hardcoding passwords in source code.
- Initialize application-scoped client/session objects with proper lifecycle management. Do not open a new client per HTTP request.
- Distinguish constructing a client object from **verifying actual connectivity**; many drivers initialize lazily.
- Set connection timeouts, request timeouts, and pool wait limits. One failing query must not block other requests indefinitely.
- Close resources when the application shuts down. With asynchronous APIs, never block the event loop with synchronous calls.

Data access can sit behind a business port such as <code>OrderRepository</code>, yet each implementation must preserve the capabilities of its datastore. Do not force every technology into a generic CRUD interface that strips away partition keys, transactions, or consistency options.

### 3.2. MongoDB — Documents and Attribute Queries

Assuming the server is ready and the <code>MONGODB_URI</code> environment variable points to MongoDB. Example using **MongoDB Java Sync Driver**:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

public class MongoOrderDemo {
    public static void main(String[] args) {
        try (MongoClient client =
                     MongoClients.create(System.getenv("MONGODB_URI"))) {
            MongoCollection<Document> orders = client
                    .getDatabase("shop")
                    .getCollection("orders");

            orders.insertOne(new Document("_id", "o-101")
                    .append("requestId", "req-101")
                    .append("customerId", "c-1")
                    .append("status", "CREATED")
                    .append("version", 1));

            Document order = orders.find(
                    Filters.eq("_id", "o-101")).first();

            System.out.println(order == null
                    ? "NOT_FOUND"
                    : order.getString("status"));
        }
    }
}
~~~

Using a unique <code>_id</code> prevents inserting a duplicate document with the same ID; to prevent two different IDs from sharing the same <code>requestId</code>, create a **unique index** on that field. Indexes belong in schema management or migrations; this snippet focuses on read/write operations.

To list a customer's orders chronologically, a compound index like <code>(customerId, createdAt, _id)</code> typically fits better than scanning the entire collection. Index key order and direction must match actual queries, verified with <code>explain</code>.

### 3.3. Redis — Key-Based Access and Expiration

Example using **Lettuce**, caching order status for 60 seconds:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisOrderCacheDemo {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create(System.getenv("REDIS_URI"));

        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                RedisCommands<String, String> redis = connection.sync();

                redis.setex("order:o-101:status", 60, "CREATED");
                String status = redis.get("order:o-101:status");

                System.out.println(status == null
                        ? "CACHE_MISS"
                        : status);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

<code>GET</code> returning a missing key is a **cache miss**, not necessarily proof that the order does not exist. In cache-aside, the application reads the primary source on a miss, then populates the cache with a TTL; when updating the primary source, define a cache invalidation or refresh strategy. Avoid storing entries without a TTL unless key lifecycle is explicitly managed.

Redis can act as a primary store for certain workloads, but doing so requires dedicated policies for persistence, replicas, failover, backups, and data-loss bounds; do not treat every successful write as durable like an RDBMS transaction.

### 3.4. Cassandra — Reads/Writes by Partition Key

Assuming keyspace <code>shop</code> and the following table have been created:

~~~sql
CREATE TABLE shop.order_by_id (
    order_id uuid PRIMARY KEY,
    status text
);
~~~

Example using **Apache Cassandra Java Driver**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.net.InetSocketAddress;
import java.util.UUID;

public class CassandraOrderDemo {
    public static void main(String[] args) {
        UUID orderId = UUID.fromString(
                "550e8400-e29b-41d4-a716-446655440000");

        try (CqlSession session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("datacenter1")
                .withKeyspace("shop")
                .build()) {

            PreparedStatement insert = session.prepare(
                    "INSERT INTO order_by_id (order_id, status) VALUES (?, ?)");
            session.execute(insert.bind(orderId, "CREATED"));

            PreparedStatement select = session.prepare(
                    "SELECT status FROM order_by_id WHERE order_id = ?");
            Row row = session.execute(select.bind(orderId)).one();

            System.out.println(row == null
                    ? "NOT_FOUND"
                    : row.getString("status"));
        }
    }
}
~~~

The contact point and local datacenter parameters illustrate a local setup; production deployments need discovery, authentication, TLS, and suitable consistency settings. Drivers/sessions are normally reused for the entire application lifetime.

In Cassandra, queries **drive table design**. Looking up orders by customer and timestamp may require a separate <code>orders_by_customer</code> table with appropriate partition keys and clustering columns. Query-driven duplication requires synchronization mechanisms and repair procedures; do not rely on <code>ALLOW FILTERING</code> to compensate for unsuitable partition design.

### 3.5. Neo4j — Nodes, Edges, and Transactions

Assuming uniqueness constraints exist for <code>Customer.id</code> and <code>Product.id</code>. Example using **Neo4j Java Driver** to record a customer-viewed-product relationship and read it back:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

public class Neo4jRelationshipDemo {
    public static void main(String[] args) {
        try (Driver driver = GraphDatabase.driver(
                System.getenv("NEO4J_URI"),
                AuthTokens.basic(
                        System.getenv("NEO4J_USER"),
                        System.getenv("NEO4J_PASSWORD")))) {

            driver.verifyConnectivity();

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {
                session.executeWrite(tx -> {
                    tx.run(
                        "MERGE (c:Customer {id: $customerId}) " +
                        "MERGE (p:Product {id: $productId}) " +
                        "MERGE (c)-[:VIEWED]->(p)",
                        Map.of("customerId", "c-1", "productId", "p-9")
                    ).consume();
                    return null;
                });

                boolean viewed = session.executeRead(tx -> {
                    var result = tx.run(
                        "MATCH (:Customer {id: $customerId})" +
                        "-[:VIEWED]->(:Product {id: $productId}) " +
                        "RETURN true AS found LIMIT 1",
                        Map.of("customerId", "c-1", "productId", "p-9")
                    );
                    return result.hasNext();
                });

                System.out.println(viewed);
            }
        }
    }
}
~~~

Create constraints before concurrent writes begin to guarantee node identifier uniqueness. <code>MERGE</code> helps prevent duplicate creation for a specific pattern, yet correctness still depends on constraints, transaction boundaries, and business rules. Transaction callbacks may be retried by the driver on transient errors, so never send emails, call payment services, or trigger external side effects inside the callback.

## 4. Stage 2 — Design Correct Read/Write Behavior

### 4.1. Controlling Duplicate Writes and Concurrent Contention

**Scenario A: client retries an order creation request.** An API can time out after the database accepted the write. If the client retries with a new ID, the application risks creating two orders. Assign a stable <code>requestId</code> for the same business intent, enforce a unique constraint in the appropriate place, and return the already-created result on repeat requests.

**Scenario B: two tasks update the same order's status simultaneously.** If both read <code>version=3</code>, only one may advance to <code>version=4</code>. This is optimistic concurrency control (OCC) via conditional matching.

With MongoDB, conditional single-document update example:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

// orders is a MongoCollection<Document> obtained from the shared client.
long updated = orders.updateOne(
        and(eq("_id", orderId), eq("version", expectedVersion)),
        combine(set("status", "PAID"), inc("version", 1))
).getModifiedCount();

if (updated == 0) {
    // Must read/reconcile to distinguish NOT_FOUND from VERSION_CONFLICT.
    throw new java.util.ConcurrentModificationException();
}
~~~

Updating one document in MongoDB is atomic within that document. If rules demand consistent changes across **multiple documents**, evaluate transactions and their overhead, or redesign the aggregate.

Corresponding approaches across datastores:

| Datastore | Suitable Mechanism | Points of Caution |
|---|---|---|
| MongoDB | Unique indexes, version filters, multi-document transactions when needed | Conditional writes returning 0 matches must be handled; transactions may need proper retry logic |
| Redis | <code>SET ... NX EX</code> to acquire lock/mark processing, Lua scripts or transactions for multi-command updates on the same Redis | TTL expiration and failover can alter guarantees; distributed locks alone do not solve every race |
| Cassandra | Appropriate keys/partitions; <code>IF NOT EXISTS</code> or <code>IF status = ?</code> via lightweight transactions (LWT) | LWT costs more than normal writes; not a general cross-partition transaction |
| Neo4j | Constraints, <code>MERGE</code>, managed transactions, business conditions inside Cypher | Verify duplicate node/edge behavior under concurrent writes and retried callbacks |

For Cassandra, a conditional mutation:

~~~sql
UPDATE shop.order_by_id
SET status = 'PAID'
WHERE order_id = 550e8400-e29b-41d4-a716-446655440000
IF status = 'CREATED';
~~~

The application must inspect the <code>[applied]</code> result from the LWT to know whether the change took effect; merely executing without throwing an exception does not prove business success.

### 4.2. Consistency, Write Acknowledgments, and Read Visibility

There is no single best default consistency mode for all data:

- **MongoDB:** consider write concern, read concern, and read target (primary/secondary). Reasoning accurately about visibility and durability requires considering the full combination of settings and topology; secondary reads can lag.
- **Redis:** cache entries can lag behind the primary source. Replicas and persistence do not mean every write is synchronously durable across every node. For critical business data, define the source of truth and cache-loss policy.
- **Cassandra:** read and write consistency levels affect availability, latency, and visibility of new values. <code>LOCAL_QUORUM</code> is often evaluated for single-datacenter operations, yet correctness also depends on replication factor, topology, and data repair processes.
- **Neo4j:** write transactions are the consistency unit for graph changes; in clustered deployments with server routing, pay attention to mechanisms guaranteeing causal ordering across read-write sessions if business logic requires it.

Ask a concrete visibility question: “After transitioning status to PAID and the API confirms, must that same user reading again within 1 second see PAID?”. Only after answering this can you choose read preferences, consistency levels, cache syncing, and API response rules.

### 4.3. Timeout Does Not Mean Write Failed

Suppose a client sends a write command, the database applies it, yet the response packet is lost. The driver may report a timeout while the record already exists. This is an **unknown outcome**; blind retries can create duplicates.

A safe handling workflow typically includes:

1. Attach a stable request ID/operation ID before sending the command.
2. Use unique constraints or conditional operations to make retries safe.
3. On timeout, query by the stable ID or run reconciliation to determine actual state.
4. Retry only transient errors and proven idempotent operations; use backoff, jitter, and an overall retry budget.
5. If outcome remains unknown, return a reconcilable state rather than asserting “not written”.

For example, creating a new order with an ID regenerated **on every retry** is not idempotent even if the driver calls the exact same <code>insert</code> API. Idempotency must be judged by **business effect**.

### 4.4. Transaction Rules and Data Boundaries

An internal transaction does not automatically cover HTTP calls, message brokers, or a second database. For a “save order then emit event” flow, use transactional outbox (when supported by the datastore and transaction design) or event publishing with reconciliation and idempotent consumption. In architectures using both MongoDB and Redis, never assume two updates share a single transaction.

If multiple datastores exist solely to serve different read patterns, clearly define the **primary source of truth**, sync flow, acceptable lag, and how copies are rebuilt after an incident.

## 5. Stage 3 — Queries, Indexes, and Scaling

### 5.1. Designing from Query Patterns

List each endpoint, filter conditions, sort order, pagination, expected call rate, and result size. For each query, check:

- Does it use an appropriate index/partition key?
- At most how many rows/documents/relationships does it return?
- When data grows 10x or 100x, does the access path remain viable?
- During pagination, is there a risk of duplicates or skipped items due to missing tie-breaker keys in sort order?
- Does it pull all results into application memory or trigger N+1 queries?

| Technology | Query Design | Signs Requiring Review |
|---|---|---|
| MongoDB | Single/compound indexes for filters and sorts; projections; cursors or keyset pagination where suitable | Collection scans, in-memory sorts, excessive indexes slowing writes |
| Redis | Clearly namespaced keys, appropriate TTL and data types; pipelining/batching when needed | <code>KEYS *</code> in production, unbounded-lifetime keys, hot keys |
| Cassandra | Load-distributing partition keys; clustering for in-partition queries; query-driven tables | Very wide partitions, hot partitions, unsuitable scans/filters, tombstone accumulation |
| Neo4j | Constraints/indexes on graph entry points; Cypher matching relationship patterns; <code>EXPLAIN</code>/<code>PROFILE</code> | Scanning too many nodes, unbounded path expansion, Cartesian products |

**Order pagination example:** sort by <code>createdAt DESC, orderId DESC</code> and use the last item's key pair as a cursor. Avoid relying solely on offsets when datasets mutate rapidly or offsets grow large. With Cassandra, use the driver's paging state under matching query predicates; do not treat paging state as a permanent token invariant across arbitrary data or configuration changes.

### 5.2. Keys, Partitions, Hot Spots, and Write Cost

- Monotonically increasing time-based keys can skew load in some architectures; test with realistic data distributions.
- Redis can overload a single hot key even when cluster memory has plenty of headroom; consider sharding counters or changing access patterns if allowed.
- Cassandra requires evaluating partition size over time, preventing unbounded partitions, and designing TTLs and compaction strategies around workloads.
- MongoDB sharding demands a shard key matching write distribution and query routing; good single-node indexes do not prove queries will perform efficiently across multiple shards.
- Neo4j requires not only fast entry-node lookups, but also bounding how many relationship branches are traversed.

When benchmarking, record the queries, configurations, record counts, key distributions, concurrency, percentiles, and machine resources. Averages alone hide tail latency.

## 6. Stage 4 — Intentional Error Handling

The data layer should return or map errors into outcomes meaningful to the service. Neither turn every exception into <code>NOT_FOUND</code> nor retry every error.

| Outcome Group | Example | Action |
|---|---|---|
| Success | Read/written per conditions | Return result and needed metadata |
| Not found | Key/document does not exist | Return <code>NOT_FOUND</code> if definitely absent |
| Conflict | Unique constraint, version mismatch, LWT not applied | Return <code>CONFLICT</code> or existing idempotent result |
| Deterministic input error | Wrong data type, invalid query | Fix data/code; do not auto-retry |
| Transient error | Node role change, brief network drop | Bounded retry when operation is safe |
| Timeout / unknown outcome | Write timed out without acknowledgment | Reconcile by operation ID before concluding |

Implementation principles:

1. Set an **overall deadline** for the request, not just individual driver-call timeouts.
2. Limit retries and use exponential backoff with jitter. Multi-layer retries (HTTP, service, driver) can multiply request volume dramatically.
3. Use pools/bulkheads and bound queued operations so overloaded systems shed load cleanly.
4. Log with <code>requestId</code>, operation, datastore, duration, and error code; scrub credentials, tokens, and sensitive payloads.
5. Do not let library-specific exceptions leak directly into public API contracts.
6. Verify the driver's built-in retry policy before adding application-level retries, especially for transactions, repeated writes, or commands with side effects.

Valuable failure experiments: kill the database between a write and response; send concurrent duplicate requests; trigger primary/leader failover; inject network latency; exhaust connection pools; expire cache TTL while the primary source updates.

## 7. Stage 5 — Testing from Contracts to Failures

### 7.1. Three Testing Layers

**Unit tests** focus on input/output mapping and business rules: valid state transitions, request ID generation, retry decisions, distinguishing conflict from not found. Fake repositories work here, yet do not prove actual database semantics.

**Integration tests** run against real datastores, typically via isolated containers (e.g., Testcontainers), creating schemas/indexes/constraints, running reads/writes, and cleaning up data. The goal is verifying driver APIs, parameter binding, indexes, transactions, TTLs, consistency options, and conditional behavior.

**System and failure tests** run concurrent requests, simulate failover or timeouts, and verify latency bounds, data integrity, and recovery mechanisms. Passing single-threaded tests does not prove safety under concurrency.

### 7.2. Minimum Test Case Matrix

| Case | Trigger | Acceptance Criteria |
|---|---|---|
| Create and read | Create an order, read by ID | Fields match; ID preserved |
| Missing data | Read non-existent ID | <code>NOT_FOUND</code>, not an infrastructure error |
| Duplicate request | Send same <code>requestId</code> multiple times | Exactly one order creation effect |
| Concurrent update | Two threads using same <code>expectedVersion</code> | At most one thread updates successfully |
| List query | Multiple orders with identical timestamps, paginated | No duplicates/gaps from unstable ordering |
| Infrastructure error | Temporary disconnect/shutdown | Finite timeout, classified error, no hanging |
| Unknown write outcome | Drop response after sending write | Retry/reconciliation produces no duplicate effects |
| Cache TTL | Populate cache, wait for or force expiration | Cache miss reads primary source, does not conclude data loss |
| Recovery | Restart datastore/container per scenario | Behavior matches documented persistence policy |
| Access control | Configure user lacking permissions | Operation rejected cleanly, no secrets leaked |

For Cassandra, add tests reading/writing at planned consistency levels and querying across partitions. For Neo4j, add tests for uniqueness constraints and repeated relationship creation. For MongoDB, test unique indexes, OCC, and transactions if used. For Redis, test key eviction/expiration and cache invalidation.

### 7.3. A Typical Concurrency Test

Suppose an order has <code>version=7</code>. Two tasks simultaneously attempt status transitions:

~~~text
T1: read order(version=7) ----\
                               +--> update WHERE version=7
T2: read order(version=7) ----/
                               | T1 succeeds, version becomes 8
                               + T2 updates 0 records -> CONFLICT
~~~

The test criterion is **exactly one change persisted** and final version equals 8. The test must exercise real concurrency using two valid connections/transactions; a mock scripted to succeed first and fail second does not verify database behavior.

### 7.4. Evidence to Retain After Testing

Record the test environment, driver/server versions, consistency configuration, schema and indexes, assertion results, redacted error logs, p95/p99 latency on sample workloads, and unsimulated limitations. This provides a baseline to distinguish a driver change from a query-semantics change later on.

## 8. Stage 6 — Production Operations and Continuous Improvement

### 8.1. Pre-Deployment Checklist

- **Configuration:** URIs, TLS, authentication, connections, pools, deadlines, region/datacenter, and database names match the environment.
- **Schema:** create indexes, unique constraints, keyspaces, tables, and TTL policies via controlled changes; never run migrations on request paths.
- **Data:** document source of truth, cache/projection sync rules, reconciliation, and replica recovery procedures.
- **Load:** prove common queries hit proper indexes/partitions without creating obvious hot spots.
- **Incidents:** retry budgets, alerts, runbooks, backups, rehearsed restore procedures; data-compatible rollback plans.
- **Security:** least-privilege accounts, secret rotation, encryption in transit, log masking, data access policies.

### 8.2. Operational Observability Signals

| Layer | Metrics to Track | Meaning |
|---|---|---|
| Java application | Read/write throughput, p50/p95/p99, error rate by operation, retries, timeouts | Identifies symptoms experienced by users |
| Connections | Active/pooled connections, wait times, auth and TLS errors | Detects client-side bottlenecks |
| MongoDB | Slow queries, scan/index usage, replication lag, data/index size | Spots bad queries and lagging replicas |
| Redis | Latency, cache hit/miss, evictions, expired keys, memory usage, replication | Reveals ineffective caching or overload |
| Cassandra | Read/write latency, timeouts/unavailables, partition skew, tombstones, compaction | Detects queries or data models causing pressure |
| Neo4j | Cypher execution time, query plans, transaction failures, page cache, resources | Spots costly traversals/indexes and transactions |

Application metrics should carry operation and outcome-type labels; avoid labels with user/order IDs that explode cardinality. Tracing links HTTP requests to driver calls and downstream operations, without logging sensitive payloads.

### 8.3. Runbook for Investigating Slow Reads

1. Confirm scope: which endpoints, since when, how p95/p99 shifted.
2. Check saturation: pools, queues, CPU, memory, network, cluster health, and backlogs.
3. Compare slow queries and query plans against designed indexes/partitions; check traffic shifts or key distribution changes.
4. Shed pressure safely: limit concurrency, throttle heavy queries, adjust caching/traffic per tested fallback plans.
5. If rolling back, evaluate schema migrations and backward readability of data written by the newer version.
6. Re-verify with metrics and sample queries; document root cause, remediation, and regression tests.

Never treat raising timeouts as the default fix: longer timeouts may simply hold requests open longer and exhaust pools faster.

### 8.4. Data Change Rollout Plan

A safe rollout typically follows these steps: add backward-compatible schemas/indexes; deploy reads supporting both old and new shapes if needed; switch writes; run resumable backfills; monitor outcome ratios; finally remove the old data path. When changing partition keys or relationship types, assess rebuild feasibility and transition duration before releasing.

## 9. Suggested Practice Schedule

The roadmap can be split into eight sessions; each session produces a verifiable artifact rather than merely running commands once.

| Session | Practice Task | Completion Evidence |
|---|---|---|
| 1 | Write order contract, workload, and select primary datastore | List of invariants, APIs, access patterns, acceptance criteria |
| 2 | Java connectivity, configuration, and health check | Live connection demo; test bad credentials and timeouts |
| 3 | Basic CRUD, prepared/bound queries, and resource lifecycle | Read/write via driver, handling not found |
| 4 | Unique IDs, OCC/idempotency, scoped transactions | Tests for duplicate requests and concurrent writers |
| 5 | Indexes, partitions, pagination, and load testing | Query plans and p95/p99 report across dataset sizes |
| 6 | Timeouts, conditional retries, and reconciliation | Reproducible failure scenario creating zero duplicates |
| 7 | Integration tests and automated test data | Repeatable container-based test suite |
| 8 | Dashboards, alerts, backup/restore, and runbook | Incident drill and restore verification results |

You can start with **MongoDB as the primary source** for orders, then add **Redis as a cache** to practice cache-aside and invalidation. Dedicate separate sessions to Cassandra (partition-driven table design, LWT where needed) and Neo4j (constraints, relationships, traversals). Using all four datastores in one product is justified only when concrete requirements prove the extra operational cost worthwhile.

## 10. Capstone Exercise: Build the Order Access Service

**Requirements:** build a Java service exposing three APIs:

~~~http
POST /orders
GET /orders/{orderId}
PATCH /orders/{orderId}/status
~~~

Use MongoDB as the primary source in the reference solution, storing <code>orderId</code>, <code>requestId</code>, <code>customerId</code>, <code>status</code>, <code>version</code>, and creation timestamp. Design a unique index so two POST requests with the same request ID do not create two orders. PATCH must accept <code>expectedVersion</code> and update conditionally. GET distinguishes missing orders from connection failures; optionally add Redis caching with TTL to test cache consistency.

**Passing criteria:**

1. Runs standalone locally using externalized configuration; zero exposed credentials.
2. Calling POST twice with the same request ID yields the same business effect and only one order.
3. Running two competing PATCH calls on the same version allows only one state transition to succeed.
4. Connection loss does not hang the API; timeouts and conflicts are reported distinctly.
5. When cache is stale or TTL expires, GET falls back to the primary source per documented strategy.
6. Includes repeatable integration tests, documented queries/indexes, and basic latency metrics.
7. Includes a short runbook: health checks, log/metric inspection, backup, restore, and write-timeout handling.

**Extension:** serve the time-ordered <code>orders_by_customer</code> query using a Cassandra read model projected from the primary source, or build a Neo4j graph representing <code>Customer -[:BOUGHT]-> Product</code>. For each projection, document the sync mechanism, acceptable lag, reconciliation keys, and how to rebuild data after losing the copy.

## 11. Mistakes to Catch Yourself On

| Symptom | Common Root Cause | Verification Question |
|---|---|---|
| Demo works but production times out | Pools, queries, or key distribution untested under load | Did you measure p95/p99 and pool wait times per operation? |
| Two records created for one request | Retries lack a stable idempotency key | Where is the unique constraint enforced? |
| Updates overwrite each other | Read-then-write without version condition/transaction | Are there tests with two concurrent writers? |
| MongoDB/Cassandra slows as data grows | Queries fail to match indexes/partitions | Do you have query plans or partition-key evidence? |
| Cache returns stale status | Missing invalidation, TTL, or clear read strategy | What is the source of truth and acceptable lag? |
| Neo4j creates duplicate nodes/edges | <code>MERGE</code> lacks constraints or uses wrong pattern | Are constraints and concurrent write tests in place? |
| Timeouts treated as guaranteed failures | Unknown outcomes not distinguished | Is there an operation ID for reconciliation? |
| Backups exist yet restore fails | Restores never rehearsed and data unverified | What are the RPO/RTO and actual restore test results? |

**The endpoint of the roadmap** is a verifiable data layer: explicit read/write contracts, driver code with managed lifecycles and error handling, queries backed by access-plan evidence, tested concurrency, and operational metrics paired with recovery procedures. That is the foundation for evaluating consistency, transactions, scalability, and NoSQL operations in Java applications.
