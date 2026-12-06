# Read-Your-Writes and Monotonic Reads

## 1. Why Can a Read Right After a Write Return Stale Data?

In a Java application using multiple NoSQL databases, write and read operations do not necessarily hit the same data replica. One request updates an order on the MongoDB primary; the next request fetches data from an unrefreshed Redis cache, a lagging MongoDB secondary, or a Cassandra/Neo4j projection that has not processed the event yet. The user just saw “Payment successful” only to refresh the page and see “Pending payment”.

This phenomenon does not necessarily mean the write failed. It can occur even when both individual requests received valid responses under their configured consistency levels. The issue lies in the **promise about data observation order across multiple operations**.

In the **Distributed Consistency** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we examine how Java applications access document, key-value, wide-column, and graph NoSQL models with MongoDB, Redis, Cassandra, and Neo4j. Choosing drivers, organizing reads/writes, indexing, transactions, scalability, and error handling must align with the consistency contract the API promises its users.

This lesson focuses on two **session guarantees**:

- **Read-your-writes (RYW):** after a session completes a successful write, subsequent reads within the same session must not return a state older than that write, within the scope of the data and acknowledged write outcome.
- **Monotonic reads:** after a session has observed a newer version of data, subsequent reads within the session must not revert to an older version of that data.

After this lesson, you can distinguish these two guarantees from eventual consistency and linearizability; identify causes of version regression; design observation sessions, version tokens, read barriers, and fallback paths; and apply the corresponding mechanisms in MongoDB, Redis, Cassandra, and Neo4j.

## 2. Where Do the Two Guarantees Overlap, and Where Do They Differ?

### 2.1. Read-Your-Writes: A Session That Wrote Must See Its Own Write

Suppose user A updates order `O-108` status to `PAID`:

~~~text
t0: A reads   O-108 {status=PENDING, version=7}
t1: A writes  O-108 {status=PAID,    version=8}  -> confirmed successful
t2: A reads   O-108 {status=PENDING, version=7}  -> VIOLATES read-your-writes
t3: A reads   O-108 {status=PAID,    version=8}  -> satisfies the write at t1
~~~

RYW does not require **other** users to immediately see `PAID` after t1. It is a guarantee over a causally related sequence of operations **within one session** (or a consistency context passed across requests). It is especially important for profile updates, saving a shopping cart, configuration changes, checkout, and posting comments.

You must define what “successful write” means. An HTTP `202 Accepted` only confirms that the request was accepted for asynchronous processing and does not necessarily promise the data has been committed at the source. When returning `200/201` with a “saved” claim, the application must clarify which write acknowledgment level and which read paths fulfill that promise.

### 2.2. Monotonic Reads: Once You Have Seen New, Do Not Go Back to Old

Suppose user B **performs no writes at all**, yet reads data updated by someone else:

~~~text
t0: B reads from replica R1 -> O-108 {status=PAID,    version=8}
t1: B reads from replica R2 -> O-108 {status=PENDING, version=7}
                               VIOLATES monotonic reads
t2: B reads                 -> O-108 {status=PAID,    version=8}
~~~

Monotonic reads apply even to **read-only** sessions. A client that has observed `version=8` should not revert to `version=7` on a subsequent read of the same entity. This guarantee commonly serves feeds, profile pages, order history, and page-navigation flows in applications.

Monotonicity refers to **version/causal ordering**, not that every numeric field must increase. For example, a valid balance decrease from 100 to 80 is a **newer** version, even though the numeric value is smaller.

### 2.3. Comparison Table

| Criterion | Read-your-writes (RYW) | Monotonic reads |
|---|---|---|
| What must be remembered | Confirmed writes of the **session itself** | Versions **already observed by the session**, regardless of who wrote them |
| What must not happen | Reading a version older than one's own confirmed write | Reading a version older than one's own prior read |
| Does the session need to write? | Yes, to exercise the RYW case | No |
| Violation example | Renamed to “Lan”, refreshed and saw the old name | Saw order `PAID`, switched pages and saw `PENDING` |
| Common implementation approaches | Causal session, reading from authoritative source, minimum write-version threshold | Observation session with watermark/version, causal session, non-regressing reads or wait/fallback |
| Scope | Per session/context and related object | Per session/context and related object |

The two guarantees are related but **distinct**. A system might ensure users read their own writes while still letting a read-only session see data move backward; conversely, it might keep reads non-regressing while still failing to make the session's own new write visible right away.

## 3. Placing Them Among Common Consistency Models

### 3.1. Eventual Consistency and Session Guarantees

Under **eventual consistency**, when updates cease and healthy replicas continue synchronizing, they converge to the same state according to the system's conflict model. During the convergence window, a client may read stale data and may observe version regressions if reads switch to a lagging replica.

RYW and monotonic reads are **additional observation-context guarantees**; they provide a more consistent experience without necessarily requiring all users everywhere to see the exact same state instantaneously. Yet they do not arise automatically merely because a database has replication, a cache has a TTL, or an application write succeeded.

### 3.2. Compared with Linearizability and Causal Consistency

**Linearizability** (on guaranteed objects/operations) places operations into a single order compatible with real-time order: if a write completes before a read begins, the read must reflect a state consistent with that order. This is a stronger guarantee with its own latency costs and availability trade-offs during failures or network partitions.

**Causal consistency** respects cause-and-effect ordering among operations (e.g., A's write followed by A's read; or reading B's version and then writing based on that value). When properly configured and operated, a causal session can provide RYW and monotonic reads along with other causal guarantees.

**Session consistency** is not synonymous with “reading on a single physical connection”. A user session can span multiple HTTP requests, multiple Java instances, and multiple database connections. The application must **propagate the appropriate consistency context**, rather than relying on the next request accidentally landing on the same thread or node.

| Level / Property | What It Promises | What Cannot Be Inferred Automatically |
|---|---|---|
| Eventual consistency | Replicas converge under the model's conditions when updates stop | Does not promise RYW/monotonic reads on every read |
| RYW | A session does not read older than its own confirmed writes | Does not promise other sessions see it immediately |
| Monotonic reads | A session does not read backward relative to what it has observed | Does not automatically promise the session's new write is already visible |
| Causal consistency | Preserves cause-and-effect ordering relationships | Does not necessarily place all independent operations in one global order |
| Linearizability | Operations on guaranteed objects appear atomic in real-time order | Does not automatically imply multi-object or multi-database ACID transactions |

The strength of a guarantee depends on **the read path, write path, consistency settings, session, topology, and actual failures**. A database having strong options does not mean the application's API automatically uses them on every access path.

## 4. Why Can the Same Application Read Backward?

~~~mermaid
flowchart LR
    UI["Java app / user"]
    P["MongoDB source\norder version=8"]
    R["Lagging MongoDB replica\norder version=7"]
    C["Unrefreshed Redis cache\norder version=7"]
    E["Cassandra projection\norder version=7"]
    G["Neo4j projection\nprocessing events"]
    UI -->|"Write & ACK"| P
    UI -->|"Read A"| P
    UI -.->|"Read B by routing"| R
    UI -.->|"Cache hit"| C
    UI -.->|"Query projection"| E
    UI -.->|"Query relationships"| G
    P -.->|"Async replication"| R
    P -.->|"Invalidation/refresh"| C
    P -.->|"Event/CDC"| E
    P -.->|"Event/CDC"| G
~~~

There are four common groups of causes:

1. **Switching read replicas:** the first request reads from an up-to-date replica, while the next routes to a slower replica due to load balancing, read preference, or failover.
2. **Lagging caches and projections:** the data source is updated, yet Redis or a summary/query table in Cassandra or Neo4j still holds an older version.
3. **Broken context across requests:** the database's consistency session is not preserved, or observed information is not passed across HTTP requests, tabs, or devices.
4. **Inconsistent version definitions:** the API does not record `version`, computes versions from clocks with skew, or two services generate incomparable values and use them to decide which data is “newer”.

**Cache TTL is not an RYW guarantee.** Within a 30-second TTL, a user can still see stale data after writing it themselves. Even deleting the cache after commit can race: request A reads the old version and repopulates the cache after request B already wrote and deleted the key.

## 5. Designing Observation Session Context and Read Barriers

### 5.1. Tracking a Minimum Acceptable Version

A common API pattern is managing a **minimum acceptable version** per entity: after writing order `O-108` to version 8, the user's read session requires all subsequent read paths for that order to return `version >= 8`.

~~~text
POST /orders/O-108/mark-paid
  -> 200 OK
  -> orderId = O-108, version = 8

GET /orders/O-108
  consistencyContext: minimumVersion(O-108)=8

  Redis/Cassandra returns version=7 -> not fresh enough
  Authoritative MongoDB returns version=8 -> return to user
  MongoDB cannot satisfy            -> bounded wait or clear error
~~~

To preserve monotonic reads, **even valid reads** must raise the watermark to the latest observed version. If the first read observes version 9 written by someone else, the session watermark advances to 9 even if the user wrote nothing.

~~~text
initial sessionWatermark[O-108] = 8
GET #1: sees version 9 -> raise watermark to 9
GET #2: cache returns version 8 -> reject; read source or wait
GET #3: sees version 10 -> raise watermark to 10
~~~

This is a **per-object watermark**, not a single global number applicable to every data type. Do not compare the version of order `O-108` with the version of profile `U-19` if both issue versions independently.

### 5.2. Read Barrier with Fallback

A simple read barrier:

~~~mermaid
flowchart TD
    A["GET order + minVersion"]
    B["Try cache / projection"]
    C{"Valid data found\nand version >= minVersion?"}
    D["Return data; raise observedVersion"]
    E["Read authoritative source\nwith appropriate consistency level"]
    F{"Source returned\nsufficiently fresh version?"}
    G["Return data from source\nand raise observedVersion"]
    H["Bounded wait or return\nretryable / syncing error"]
    A --> B --> C
    C -->|"Yes"| D
    C -->|"No"| E --> F
    F -->|"Yes"| G
    F -->|"No"| H
~~~

Note: to check whether a projection is fresh enough **for multi-object queries**, a per-record `version` may not suffice. For example, “a customer's 50 most recent orders” also needs to know how far the projection has processed events for that query range. In that case, you need the projection's event-processing position (checkpoint/offset) on a **guaranteed stream or partition**, or route the query to a source that can satisfy the requirement.

### 5.3. Java Pseudocode for a Versioned Record

~~~java
import java.util.Optional;

record OrderView(String id, String status, long version) {}

interface OrderReader {
    Optional<OrderView> read(String orderId);
}

public final class VersionAwareOrderService {
    private final OrderReader projection;
    private final OrderReader authoritative;

    public VersionAwareOrderService(
            OrderReader projection,
            OrderReader authoritative
    ) {
        this.projection = projection;
        this.authoritative = authoritative;
    }

    public OrderView read(String orderId, long minVersion) {
        if (minVersion < 0) {
            throw new IllegalArgumentException("invalid version");
        }
        Optional<OrderView> cached = projection.read(orderId);
        if (cached.isPresent() && cached.get().version() >= minVersion) {
            return cached.get();
        }

        OrderView source = authoritative.read(orderId)
                .orElseThrow(() -> new IllegalStateException(
                        "order not available at authoritative source"));
        if (source.version() < minVersion) {
            // State does not satisfy the promised guarantee. Do not return stale data.
            throw new IllegalStateException(
                    "consistency barrier not satisfied");
        }
        return source;
    }
}
~~~

**Scope of the example:** the authoritative repository itself must execute reads at a consistency level designed to satisfy the barrier; merely checking a version number cannot force a lagging replica to return newer data. The caller must persist/advance the watermark from the result and map transient errors to responses per the API contract. When deleting entities, model versions/tombstones to distinguish “does not exist because not caught up yet” from “deleted at a newer version”.

## 6. MongoDB: Causal Sessions, Majority, and Request Scope

### 6.1. Which Settings Are Relevant?

With the MongoDB Java Driver, distinguish these components:

- **`MongoClient`:** application-wide shared handle managing connections and topology.
- **`ClientSession`:** logical context for causally related operations; do not share the same session to run commands concurrently across threads.
- **Read concern:** defines what kind of data is read—for example, `majority` is data acknowledged by a majority under the replica set model.
- **Write concern:** defines write acknowledgment level—for example, `majority`.
- **Read preference:** chooses where queries may be served, such as primary or secondary; reading from secondaries can lag without appropriate causal constraints.

MongoDB supports **causally consistent sessions**. For causal guarantees described in driver/database documentation, use a session configured appropriately with **`readConcern: majority`** and **`writeConcern: majority`**, while following operation-sequencing requirements within the same session. This supports RYW and monotonic reads within the scope of causal consistency guarantees.

Do not assume that merely enabling `readConcern: majority` on individual **session-less** requests automatically carries over observations from prior requests, or that arbitrary `secondaryPreferred` reads will immediately see a newly acknowledged write.

### 6.2. Java Example Using a Causally Consistent Session

~~~java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class MongoCausalExample {
    public static void updateThenRead(String uri, String orderId) {
        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(new ConnectionString(uri))
                .readConcern(ReadConcern.MAJORITY)
                .writeConcern(WriteConcern.MAJORITY)
                .readPreference(ReadPreference.primary())
                .build();

        try (MongoClient client = MongoClients.create(settings);
             ClientSession session = client.startSession(
                     ClientSessionOptions.builder()
                             .causallyConsistent(true)
                             .build())) {

            var orders = client.getDatabase("commerce")
                    .getCollection("orders");

            orders.updateOne(
                    session,
                    eq("_id", orderId),
                    combine(set("status", "PAID"), inc("version", 1)));

            Document observed = orders
                    .find(session, eq("_id", orderId))
                    .first();
            if (observed == null) {
                throw new IllegalStateException("order not found");
            }
            System.out.println("Observed version: "
                    + observed.get("version"));
        }
    }
}
~~~

This example illustrates **scope and read/write configuration**, not a complete payment API. In production applications, you need authorization checks, `matchedCount` validation, state-transition guards, idempotency, exception handling, and `MongoClient` lifecycle management outside the method. A client should be created once at startup; wrapping it in `try` here is purely for standalone illustration. For single-document writes, atomic document updates do not automatically guarantee that every session reading from cache sees the new value.

If a session must span **multiple HTTP requests**, you cannot hold a `ClientSession` as a singleton field and share it concurrently across all users. You need a strategy to manage and pass causal context across related requests per the driver contract, or use application-level versions/read barriers. Recording the name of the last written server does not replace MongoDB's causal context.

### 6.3. What Needs to Be Verified

- Was the write actually acknowledged under the desired write concern? Timeouts and uncertain commit outcomes do not mean “the write definitely failed”.
- Do all reads needing RYW go through the corresponding session/context or a source with the matching guarantee?
- Can read preference route requests to a secondary that has not caught up?
- During failover or network partition, will the API **wait, reroute reads, or return an error** instead of returning stale data?
- If data is read from Redis or projections, MongoDB causal sessions **do not automatically propagate** to those stores; the application must protect those read paths separately.

## 7. Redis: Primary Reads, Replica Lag, and Stale Cache

### 7.1. Same Primary Still Differs from Replicas

With the same healthy Redis primary, one connection executing `SET key value` followed sequentially by `GET key` after the write returns success will typically see the newly set value, assuming no other writer intervenes. However, Redis replication is usually asynchronous:

~~~text
t0: SET order:O-108 PAID   -> primary accepts write
t1: GET on primary         -> PAID
t2: GET on lagging replica -> PENDING
t3: replica catches up     -> PAID
~~~

Therefore, if a system uses replicas to scale reads, do not promise RYW/monotonic reads when a router arbitrarily shifts requests between the primary and replicas without coordination or version checks.

Simple example with JedisPooled:

~~~java
import redis.clients.jedis.JedisPooled;

public final class RedisReadAfterWrite {
    private final JedisPooled primaryRedis;

    public RedisReadAfterWrite(JedisPooled primaryRedis) {
        this.primaryRedis = primaryRedis;
    }

    public String setAndRead(String key, String value) {
        primaryRedis.set(key, value);
        return primaryRedis.get(key);
    }
}
~~~

This example assumes the client is routed to **the same primary** and no other writer modifies the key between commands; it does not protect against rollbacks/failovers or read requests on another system's cache. The `WAIT` command can wait for a number of replicas to acknowledge receipt of prior writes within a bounded timeout, narrowing some data-loss windows, yet **it does not turn Redis replication into a consensus or linearizable durable-write protocol across all failover scenarios**.

### 7.2. Redis as a Cache for MongoDB: Read-Your-Writes Requires an Application Barrier

Suppose `MongoDB orders` is the authoritative source; Redis caches `order:O-108`. After updating MongoDB, the API deletes the cache entry. However:

1. Request A misses the cache and reads `version=7` from MongoDB before the update.
2. Request B commits `version=8` and deletes the Redis key.
3. A writes `version=7` back into Redis because its cache-fill operation finishes late.
4. User B refreshes, and the cache returns `version=7`.

**One-time cache deletion and short TTLs are not enough** to provide hard guarantees. Options include:

- **Bypass cache after write:** temporarily read directly from the authoritative source for resources the user recently modified, with a clear end time/version.
- **Version-aware cache:** store both data and version in the cache, comparing each read against the session's `minVersion` and rejecting stale entries.
- **Fencing or conditional cache writes:** prevent an older loader from overwriting newer cache entries by version using an appropriate atomic check-and-write operation.
- **Wait for cache catch-up:** if the API is allowed to wait, poll with backoff and a deadline; on timeout, fall back to the source or report syncing in progress.

When cache entries may be missing or have mismatched schemas, cache errors should be categorized properly. Never serve stale data to users merely to keep the cache hit rate high.

## 8. Cassandra: How Do Consistency Levels Help a Read Session?

### 8.1. Overlap of Replica Sets

Cassandra lets you select a **consistency level (CL)** per query, such as `ONE`, `LOCAL_QUORUM`, `QUORUM`. For a key with **replication factor N=3 in the same datacenter**, a successful `LOCAL_QUORUM` write requires `2` replicas to acknowledge; a `LOCAL_QUORUM` read also requires `2` replicas to respond. Any two subsets of size two out of three replicas must share at least one member:

\[
W + R > N,\qquad 2 + 2 > 3
\]

With properly handled data and timestamps and no conflicting writes altering the valid order, this overlap lets a quorum read after an acknowledged quorum write observe that value (or a newer state per reconciliation rules), within the relevant datacenter and key scope.

However, the formula **is not proof that the entire system is linearizable under all circumstances**. Cassandra has timestamp/last-write-wins reconciliation, retries, failures, and concurrent operations. Cross-DC replication, differing consistency levels, concurrent writes, anomalous timestamps, or multi-partition queries still require separate guarantee modeling.

### 8.2. When Using Weak CL or Switching Datacenters

~~~text
RF=3, replicas R1 R2 R3
t0: UPDATE (CL=ONE) -> R1 acknowledges
t1: SELECT (CL=ONE) -> reads R2 which missed write -> old version
t2: SELECT (CL=ONE) -> reads R1 -> new version
t3: SELECT (CL=ONE) -> reads lagging R3 -> old version
~~~

This example violates both RYW for the writing session and monotonic reads for the reading session `t2 → t3`. Increasing consistency level can raise latency and reduce availability when too few replicas respond; evaluate SLAs instead of mechanically picking the highest level.

### 8.3. Java Driver 4.x: Setting Consistency Level on Statements

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

import java.util.UUID;

public final class CassandraOrderReader {
    private final CqlSession session;

    public CassandraOrderReader(CqlSession session) {
        this.session = session;
    }

    public String readStatus(UUID tenantId, UUID orderId) {
        var stmt = SimpleStatement.builder(
                "SELECT status FROM orders_by_id " +
                "WHERE tenant_id = ? AND order_id = ?")
                .addPositionalValues(tenantId, orderId)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .build();

        Row row = session.execute(stmt).one();
        return row == null ? null : row.getString("status");
    }
}
~~~

This snippet assumes `orders_by_id` has an appropriate primary key, the local datacenter is configured, and the replication level supports `LOCAL_QUORUM`. The **related write path must also use a compatible consistency level**; enabling `LOCAL_QUORUM` on a SELECT while writers still use `ONE` is insufficient to infer RYW from the formula above.

For **conditional updates / LWT**, Cassandra provides sequential consistency within supported scopes (with `SERIAL`/`LOCAL_SERIAL` on appropriate operations). This protects data against race conditions, yet it does not turn multiple partitions, Cassandra + Redis, and projections into a single transaction. If the API needs monotonic reads across asynchronous projections, versions/checkpoints and appropriate read paths are still required.

## 9. Neo4j: Bookmarks Preserve Causal Relationships Across Sessions

Neo4j Java Driver uses **bookmarks** to pass causal context between transactions/sessions, which is especially useful when a cluster serves reads and writes across different members.

Scenario:

1. A write session updates `(:Order {id:"O-108"})` to `PAID` and commits.
2. A new read session is created to run a query on a read member.
3. If the read session receives the **appropriate bookmark** from the previous transaction, the driver/cluster can wait for a state satisfying causal ordering before executing the query; if it cannot satisfy it within the deadline, the request must handle the error.

### 9.1. Java Driver 5.x Example

~~~java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import java.util.Set;

import static org.neo4j.driver.Values.parameters;

public final class Neo4jCausalExample {
    private final Driver driver;

    public Neo4jCausalExample(Driver driver) {
        this.driver = driver;
    }

    public String writeThenRead(String orderId) {
        Set<Bookmark> bookmarks;

        try (Session writer = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            writer.executeWrite(tx -> {
                tx.run(
                    "MATCH (o:Order {id: $id}) " +
                    "SET o.status = 'PAID'",
                    parameters("id", orderId)
                ).consume();
                return null;
            });
            bookmarks = writer.lastBookmarks();
        }

        SessionConfig readConfig = SessionConfig.builder()
                .withDatabase("neo4j")
                .withDefaultAccessMode(AccessMode.READ)
                .withBookmarks(bookmarks)
                .build();

        try (Session reader = driver.session(readConfig)) {
            return reader.executeRead(tx -> tx.run(
                    "MATCH (o:Order {id: $id}) " +
                    "RETURN o.status AS status",
                    parameters("id", orderId)
            ).single().get("status").asString());
        }
    }
}
~~~

This snippet focuses on bookmarks and omits authorization/state-transition rules for clarity. `Driver` is shared across the application; `Session` and transactions have their own lifecycles. Managed transaction callbacks may be retried, so avoid side effects outside Neo4j inside callbacks. Production code must handle missing nodes and timeouts.

If sessions span multiple HTTP requests or multiple Java instances, manage and propagate bookmarks along the **exact causal chain of the user or task**. Neo4j Driver also provides application-level bookmark management; do not blindly merge bookmarks across all tenants if doing so breaks ownership boundaries and creates unnecessary dependencies. Bookmarks only establish causal guarantees within the Neo4j scope they describe; they **do not synchronize Cassandra or Redis**.

### 9.2. Monotonic Reads on a Graph

To prevent a user from reading backward across sessions, retain the observed context after each read/transaction or use application-level versions/read paths. Passing only a bookmark from an old **write** may not capture newer data observed by later reads. For a graph API aggregated from MongoDB events, a Neo4j bookmark also does not tell whether the projection has processed `orderVersion=8`: you need the corresponding projection checkpoint/version.

## 10. When the Source of Truth and Projections Live in Different Stores

Consider an order system:

| Component | Role | Content |
|---|---|---|
| MongoDB `orders` | Authoritative source | `orderId, status, version`, transactional outbox |
| Redis `order:{id}` | Cache | Order copy, TTL, and version |
| Cassandra `orders_by_customer` | Projection | Order list by customer/time |
| Neo4j `Customer-BOUGHT-Product` | Projection | Purchase relationships derived from events |

After MongoDB commits `OrderPaid(orderId=O-108, version=8)`, the outbox relay and consumers may take time to update Cassandra and Neo4j. No single Cassandra consistency level or Neo4j bookmark can force both to have received the same event from MongoDB.

### 10.1. Two Different Levels of Progress Markers

Distinguish between:

- **Entity version:** the business version of one entity, e.g., `orderVersion=8`.
- **Projection checkpoint/offset:** the event position a consumer has completely processed on a given stream/partition, e.g., `processedOffset=12045`.

A projection storing `orderVersion=8` on record `O-108` may suffice to verify reads of **that single order's details**. But for queries like “all orders paid this week”, checking only the returned orders **will not detect orders missing because events have not arrived yet**. You need a mechanism proving the projection has processed events up to a marker covering the query, or route the query to a source that can meet the business requirement.

Checkpoints also do not guarantee correctness if the consumer marks events processed before updating data. You must design idempotent processing, explicit commit ordering, and clear recovery.

### 10.2. Strategies for Choosing Read Paths

| Need | Approach | Trade-off |
|---|---|---|
| User just edited profile and reloads | Read source or version-aware cache with `minVersion` from the write | Increases source load or requires session-context management |
| View newly paid order in customer history | Wait for projection up to required checkpoint, or return details from source | Latency/timeout risk; list fallback queries can be expensive |
| Feeds/analytics that tolerate lag | Read projection/cache and expose freshness clearly | Fast response, but do not promise immediate RYW |
| Read graph right after creating a relationship directly in Neo4j | Pass bookmark / causal context | Depends on cluster member catching up to causal marker |
| Key-based Cassandra read after write | Choose read/write CL with overlapping quorums and conflict control | Latency/availability cost and datacenter constraints |
| API must preserve monotonic reads across multiple instances | Store `lastSeenVersion`/session token and verify before returning | Requires state or trusted token; must handle multi-device/tabs |

### 10.3. Do Not Assume “Read Primary” Solves Everything

Reading the MongoDB primary correctly resolves many cases of lagging replica reads, yet **it does not automatically fix**: Redis serving stale data; derived views not updated yet; lost HTTP write responses; subsequent updates by another transaction; or an API serving from another account/tenant. Always specify **which data is the authoritative source for which promise**.

## 11. What Is a Session When Users Have Multiple Tabs and Devices?

A “session” in consistency theory can be defined by an application at one of several scopes:

- **A sequence of Java operations in one service call:** easy to pass the same database session object or context.
- **One HTTP session/user in a single tab:** requires server-side state or tokens across HTTP requests.
- **Multiple tabs of the same user:** sharing a watermark requires synchronizing/reconciling updates across tabs or on the server.
- **Multiple devices:** ensuring all user devices read monotonically requires synchronizing observed state at the account level; cost and semantics differ from per-device sessions.

Never assume a TCP connection, a Java thread, or a Redis session ID is “the user's consistency session”. An HTTP load balancer can route two consecutive requests to different instances; a driver can use multiple physical connections for one client.

### 11.1. Storing and Propagating Context Safely

An illustrative design:

~~~text
ConsistencyContext:
  principal: authenticated-user-U19
  scope: orders
  lastSeen:
    O-108: 8
    O-115: 3
  maxAge: policy-defined
~~~

If the client carries a token, the token must have **integrity verification, bounded scope and size**, be bound to the authenticated user/tenant, and follow an expiration policy. Do not let clients supply arbitrary versions to bypass authorization checks. If state is held server-side, define retention, cross-node synchronization, and how watermarks merge when requests run concurrently.

For the same entity, when two concurrent responses return version 9 and version 10, the session watermark must merge via **max under a valid version order**, never letting a late-arriving version 9 response overwrite `lastSeenVersion=10`. If versions are random UUIDs or unreliable timestamps, taking `max` is meaningless; you need an ordered identifier issued by the authoritative source.

### 11.2. Deletes and Permission Changes

An order deleted at version 11 might return `404`; this response must still be distinguished from a `404` returned by a stale replica that has never seen the order. Use versioned tombstones or a scoped “deleted” state per retention policy. Never leak data to a user who has lost access just because a cache holds a newer version: **authorization must be evaluated against current permission contracts**, independent of version logic.

## 12. What Should Be Returned When the Consistency Marker Cannot Be Met?

No solution simultaneously satisfies read barriers, maintains low latency, and still returns data when all required replicas are unavailable. When the network partitions or projections lag, choose behavior based on the business need:

| Policy | When Reads Are Not Fresh Enough | Suitable Cases |
|---|---|---|
| **Wait bounded** | Wait for replica/projection to reach marker within an overall timeout | APIs with a published wait budget of a few hundred ms/seconds |
| **Fallback to source** | Bypass cache and read the authoritative source | Recently updated order/profile details where the source supports the query |
| **Return not ready** | Return `202` / business status “syncing”, with a lookup ID if appropriate | Tasks processed asynchronously |
| **Fail closed** | Return a transient error (`503` or application code) instead of serving stale data | Payment decisions, permissions, inventory, or critical state |
| **Serve stale explicitly** | Return stale data labeled with timestamp/version, only when users and business accept it | Reporting, feeds, or near-real-time dashboards |

**Never silently promise read-your-writes and then covertly serve stale data to optimize latency.** If an API allows staleness, document clearly which endpoints do, maximum expected staleness if measurable, and how fallback works.

Always enforce a **shared overall deadline** across cache → projection → source. Three steps with 3-second timeouts each can stall a request for up to 9 seconds even if the SLA allows 2 seconds. Retries need backoff and a total attempt cap; when the source is unavailable, do not spin in infinite retries.

## 13. Properly Testing RYW and Monotonic Reads

### 13.1. Timeline Test Matrix

| Test | Sequence of Operations | Expected Outcome |
|---|---|---|
| Basic RYW | Write version 8 succeeds → same session reads again | Never returns version below 8 |
| Read-only monotonic | Read version 8 → switch route/replica → read again | Never returns version below 8 |
| Updates by another user | Session A reads B's version 9 → A reads again | Never regresses below 9 |
| Stale cache miss overwrite | Loader A reads version 7 → B commits version 8 + invalidation → A writes cache | B never sees version 7 after its own write |
| Projection lag | MongoDB commits 8, Cassandra projection is still at 7 | Read barrier waits/falls back/errors per contract; never returns 7 |
| Neo4j bookmark | Commit write → pass bookmark to another read session | Read does not precede causal marker; timeouts handled explicitly |
| Weak Cassandra reads | Write CL ONE, read CL ONE from another replica | Test can observe stale data, confirming this config does not guarantee RYW |
| Cassandra quorum | RF3 same DC, write/read LOCAL_QUORUM, no conflicts | Read after confirmed write meets the corresponding guarantee |
| Two concurrent requests | Version 10 response arrives before version 9 | Final watermark does not drop to 9 |
| Data deletion | Read version 10 → delete at version 11 → read from old replica | Does not resurrect version 10 as active data |
| Context loss across instances | Write on instance A → GET on instance B | B still enforces the corresponding minVersion/bookmark |
| Source unavailable | Projection below minVersion, source fails | API rejects stale data per published policy |

### 13.2. Why Single-Threaded Tests Are Insufficient

If you run a single request against one database node, every read may travel over the same connection and always appear fresh, hiding races. Simulate **replica lag, route switching, cache stampedes, failover, outbox backlogs, lagging checkpoints, and out-of-order responses**.

In integration tests, you can write monotonically increasing revisions per entity and log every response in a session:

~~~text
session U19, order O-108:
  write ACK -> version=8
  read      -> version=8
  read      -> version=9
  read      -> version=9
  read      -> version=10
  read      -> version=8  <-- VIOLATES monotonic reads
~~~

However, “increasing version” must follow the **data source's rules**; if a system uses last-write-wins timestamps with clock skew or two writers issue the same version number, numeric comparison alone cannot prove causality. Tests must also verify the revision-issuing rule.

### 13.3. Metrics and Alerts

Track at least:

- **RYW violation rate:** responses lower than the version just confirmed written by the same session.
- **Monotonic regression rate:** responses with a revision lower than the session's observed watermark.
- **Replica lag / projection lag:** time and offset/version gap between source and replicas.
- **Read barrier fallback rate:** transitions from cache/projection to source due to stale data.
- **Wait-time and timeout p95/p99:** the cost of upholding freshness promises.
- **Cache stale hit rate:** cache hits that fail to meet `minVersion`.
- **Unknown-write-outcome rate:** cases where the client could not confirm commit outcome to safely update the watermark.

Metrics should include read-path type, datacenter, projection, and schema version (without exposing sensitive data). High cache hit rates or low average latency **do not prove** these two guarantees are satisfied.

## 14. Case Study Exercises with Solutions

### Scenario A — Just Saved Profile Still Shows Old Name

A user updates their display name in MongoDB and the API returns `200`, yet the profile page served from Redis still displays the old name for 20 seconds. How must this be fixed to satisfy RYW?

**Hint:** After writing, return the new version and store it in session context; the profile endpoint must compare the cached version against `minVersion` and read the source or wait for refresh if the cache is not fresh enough. Cache deletion/TTL are auxiliary optimizations, not guarantees while stale cache-fill races exist.

### Scenario B — Read-Only Session Sees an Order Go Back in Time

User B sees `PAID/version=8` on the history screen, navigates to another page, and sees `PENDING/version=7`. B never wrote to that order. Which guarantee was violated?

**Hint:** **Monotonic reads**. The read-only session already observed version 8, so subsequent reads of the same entity must not return an older version. You cannot detect this case merely by tracking “B's most recent write”.

### Scenario C — Cassandra with RF=3

In one datacenter, RF=3. Writes use `LOCAL_QUORUM` and subsequent reads use `ONE`. Can we conclude RYW is guaranteed?

**Hint:** Not from the overlap formula: `W=2` and `R=1` may not intersect (`2+1=3`, not greater than 3). Reads can hit the replica lacking the data. With `R=2`, the overlap condition is satisfied within the assumed RF/DC scope, though concurrent writes, timestamps, and consistency settings across all operations still matter.

### Scenario D — Neo4j and MongoDB

MongoDB just committed `OrderPaid(version=8)`. The API queries Neo4j using a session carrying the latest Neo4j bookmark. Does that bookmark guarantee the `BOUGHT` edge for that order already exists?

**Hint:** No. A Neo4j bookmark only represents the causal progress of related Neo4j transactions; it does not indicate whether the consumer has received and processed MongoDB event `version=8`. You need a projection checkpoint/event ID and a read barrier or a source read path.

### Scenario E — Two Tabs and Reversed Response Order

Tab 1 reads version 10, tab 2 reads version 9; tab 2's response arrives later and the server stores `lastSeenVersion=9`. What is the bug?

**Hint:** The server updated the watermark using “last arriving response” instead of **max observed revision** within the shared session scope. Session state must be merged monotonically; also clarify whether two tabs truly share one guaranteed session.

### Scenario F — Dashboard Tolerating Lag

An analytics dashboard tolerates 60-second data lag. Must every query use a read barrier to the latest version?

**Hint:** No. The contract can state “near real-time, data may lag”, include a freshness timestamp/checkpoint, and read from an optimized projection path. RYW/monotonic reads should be enforced on endpoints carrying those commitments; avoid paying unnecessary consistency costs on every analytical query.

## 15. Implementation Checklist and Takeaways

Before claiming an API provides RYW or monotonic reads, answer:

1. **How far does the observation session extend?** One method, multiple HTTP requests, one tab, or multiple devices?
2. **At what level is a successful write acknowledged?** Can confirmed commits be distinguished from timeouts/unknown outcomes?
3. **Which marker has a valid ordering?** MongoDB document version, Cassandra entity version, Neo4j bookmark, or projection checkpoint?
4. **Which read paths must keep the promise?** Where could MongoDB/Redis/Cassandra/Neo4j return stale data?
5. **What if a replica is below the required marker?** How long do we wait, which source do we fall back to, or what error do we return?
6. **Does the context survive load balancers and requests?** Are watermarks prevented from regressing on late responses?
7. **Do list-returning projections have sufficient sync proof?** Having a version only on returned rows may not be enough.
8. **Have replica switches, failovers, cache races, and consumer lag been tested?** If not, tests usually fail to verify what is expected.

**Conclusion:** RYW protects what the session **wrote**; monotonic reads protect what the session **observed**. Both are promises of **the data path and session scope**, not automatic properties of a Java driver. MongoDB provides causal sessions, Cassandra provides per-query consistency levels, Neo4j provides bookmarks, and Redis provides read/cache routing choices; when combining multiple stores, the application must add session context, versions, checkpoints, and read barriers so it never returns a state older than promised.
