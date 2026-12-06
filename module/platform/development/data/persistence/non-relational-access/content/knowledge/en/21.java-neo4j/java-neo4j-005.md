# Bookmarks and Maintaining Causal Consistency Across Sessions When Needed

## 1. The Problem: Writing in Session A, Reading in Session B, and Missing Data

Suppose the Order Service processes a Java request: add customer `C-71` and a purchase relationship to `BOOK-01` in Neo4j. After the write succeeds, the UI calls another endpoint to read the customer's relationship history. The read endpoint may open a **new Neo4j Session** and be routed to a cluster member that has not yet observed the write result.

~~~text
T0  Session A, WRITE: MERGE Customer + PURCHASED, COMMIT succeeds
T1  Cluster leader has written; one read replica is still catching up
T2  Session B, READ: MATCH Customer -> PURCHASED
T3  Without causal chaining: B may read a lagging version
T4  If B receives A's bookmark: B waits for sufficiently fresh state before executing
~~~

A Neo4j **Bookmark** is a **token representing an achieved transaction state of the database**. When passing a bookmark from a completed unit of work to a dependent unit of work, the driver/server uses it to ensure the subsequent transaction **does not execute before the state represented by that bookmark has been established**. This is **causal chaining / causal consistency** across transactions or sessions, not passing node/relationship payloads inside the token.

This lesson belongs to the **Java and Neo4j** chapter in module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. The module surveys how Java accesses NoSQL storage models including MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), evaluating drivers, queries, consistency, transactions, scaling, and error handling. Here we focus on **Neo4j bookmarks in the Java Driver**, specifically propagating causal dependencies across sessions and request flows, and placing them accurately inside a multi-store architecture.

After this lesson, you will be able to:

1. Explain **causal consistency** and scenarios requiring **read-your-writes** on a Neo4j cluster.
2. Distinguish **bookmarks**, **transactions**, **cluster routing**, **entity versions**, and **idempotency keys**.
3. Use `Session.lastBookmarks()` and `SessionConfig.withBookmarks(...)` to chain session A → B.
4. Use `BookmarkManager` when multiple sessions within the same causal scope need to share bookmarks.
5. Understand how `driver.executableQuery()` manages bookmarks and how to combine it with sessions.
6. Design bookmark propagation across services/HTTP requests with security, lifetime, and database-scope bounds.
7. Diagnose timeouts while waiting for bookmarks, handle failover/unknown outcomes, and test in a cluster.

## 2. Why Does a Successful Transaction Still Require Care for Other Read Sessions?

Neo4j supports **ACID transactions** for a single database. Within a committed transaction, node and relationship changes are persisted with transaction semantics. However, a cluster may consist of a leader/primary and read-serving members per routing/configuration; data being committed on one side **does not automatically mean every read endpoint on every member immediately observes the exact same state**.

~~~mermaid
sequenceDiagram
    participant A as Session A / Java writer
    participant P as Neo4j primary
    participant R as Read replica
    participant B as Session B / Java reader
    A->>P: MERGE OrderView / transaction commit
    P-->>A: Success + bookmark b17
    Note over P,R: Replication / apply is not instantaneous
    B->>R: READ without dependency b17
    R-->>B: May not yet see OrderView
    B->>R: READ with bookmark b17
    Note over R: Wait until at least state b17 is applied
    R-->>B: Reads committed effects per b17
~~~

The diagram shows **the potential for stale reads and how bookmarks add a constraint**; it does not promise a bookmarked request always succeeds immediately. If a replica lags or the cluster cannot satisfy the bookmark before the deadline, the request can **wait and then fail/time out** rather than returning stale data as if the condition were met.

### 2.1. Precise Terminology

| Term | Meaning Here | What It Is Not |
|---|---|---|
| **Transaction** | Commit/rollback unit for Neo4j operations | Cross-store ACID transaction across Redis/MongoDB/Cassandra |
| **Bookmark** | Token representing an achieved state point of a **Neo4j database** | JSON snapshot, node version, password, or distributed lock |
| **Causal consistency** | Dependent work can observe changes ordered before it causally | One immutable snapshot for all readers |
| **Read-your-writes** | Subsequent reads can see what that same flow wrote earlier | Guarantee that every other reader sees it immediately |
| **Eventual consistency** | Replicas/projections may catch up after some delay | Promise that every query responds with zero lag |
| **Unique constraint** | Prevents two identities with the same key when properly designed | A bookmark |
| **Optimistic version** | Prevents overwriting stale state by aggregate revision | A Neo4j bookmark |

### 2.2. A Bookmark Means "Reached at Least This Point"

When a later session is configured with a bookmark from an earlier transaction, it does not mean it will read **the exact data frozen at that transaction**. It may also observe **newer** committed transactions. A bookmark is a **minimum progress bound**, not a point-in-time snapshot to replay history.

If business logic must compare exact revision `8` of an order, store `sourceVersion` or domain metadata and check it directly. A bookmark alone cannot tell whether an `OrderView` node is at version 8, version 9, or already deleted by a newer transaction.

## 3. When Are Bookmarks Needed and When Are They Not?

### 3.1. Cases with Real Causal Dependencies

| Workflow | Should You Chain Causally? | Why |
|---|---|---|
| `POST /customers` writes Neo4j, then `GET /customers/{id}` in another session | **Yes, if the API promises read-your-writes** | GET needs to see the created record |
| Two independent workers create Customer A, B, then worker C links A and B | **Yes, pass both bookmarks** | C needs to see both endpoints |
| API updates graph then runs traversal query in a new session | **Yes, if traversal depends on the update** | Avoids lagging read replicas |
| Sequential reads inside the same session | **Usually chained automatically** | Driver manages bookmarks within the session |
| Independent dashboard queries accepting eventual consistency | **Not necessarily** | Waiting on bookmarks adds latency without clear gain |
| Multiple tenants running independent jobs | **Do not force into one global causal chain** | Adds unnecessary waits and coupling |
| MongoDB just committed, Neo4j projector has not run yet | **Neo4j bookmarks do not help** | Dependency is **cross-store**, needs outbox/version/lag |

### 3.2. Benefits and Trade-offs

Bookmarks **encode work dependencies into the database protocol** instead of assuming "returning 200 means every reader everywhere sees the node immediately." In return, they can:

- Increase **wait latency** for replication/application of the prior transaction.
- Cause dependent requests to fail if the bookmark cannot be satisfied before timeout.
- Force unrelated operations to **wait on one another** if the app shares a manager too broadly.
- Introduce metadata that must be passed/stored across processes or HTTP requests.

Therefore **only apply bookmarks when a real causal dependency exists**. Avoid turning on global synchronization for every query just to mask an unclear consistency contract.

## 4. Three Operational Scopes to Distinguish

~~~mermaid
flowchart TD
    A["1. Within one Session"] --> A1["Driver automatically chains sequential transactions"]
    B["2. Multiple Sessions in same Java service"] --> B1["lastBookmarks → withBookmarks or BookmarkManager"]
    C["3. Multiple Java services / HTTP requests"] --> C1["Pass causal context explicitly and under control"]
    D["4. Multiple databases: MongoDB → Neo4j"] --> D1["Outbox, version, and projection progress; do not substitute Neo4j bookmarks"]
~~~

Neo4j **`Driver`** is typically shared and holds the connection pool. **`Session`** is a lightweight unit of work, not thread-safe for arbitrary concurrent transactions; create/close sessions per use case. **`BookmarkManager`** holds bookmarks for sessions/queries belonging to the **same causal scope** when needed.

Never treat a Java Neo4j session as an HTTP user session. A Neo4j Session is a driver abstraction; it does not replace authentication, authorization, cookies, or business workflow state.

## 5. Within One Session: Causal Order Maintained Automatically

When running sequential transactions inside a single `Session`, the Neo4j Driver manages bookmarks across those transactions automatically. A Java Driver 6.x example:

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class SameSessionExample {
    private final Driver driver;

    SameSessionExample(Driver driver) {
        this.driver = driver;
    }

    boolean createThenRead(String tenantId, String customerId) {
        var config = SessionConfig.builder()
            .withDatabase("neo4j")
            .build();

        try (var session = driver.session(config)) {
            session.executeWriteWithoutResult(tx -> {
                tx.run("""
                    MERGE (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    """, Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId
                )).consume();
            });

            return session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    RETURN count(c) AS n
                    """, Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId
                )).single().get("n").asLong() >= 1
            );
        }
    }
}
~~~

**Because the session is used sequentially**, the read depends on the preceding write. Enforce a unique constraint on `Customer(tenantId,customerId)` if the domain requires at most one Customer. Bookmarks **do not prevent duplicates** and do not enforce tenant permissions automatically.

### 5.1. Limits of "Keeping the Same Session"

- Never share one `Session` across concurrent requests or multiple threads.
- Never hold a Neo4j transaction open waiting for a user to click a UI button.
- When a workflow spans two HTTP requests, the second request may hit a **different Java instance**; you cannot rely on the first request's session object.
- Within a single transaction, Cypher statements share snapshot/transaction semantics; **bookmarks primarily operate between transactions**, not to create atomicity inside a single transaction.

## 6. Two Sessions: lastBookmarks and withBookmarks

The clearest case: a write transaction in **Session A**, followed by **Session B** needing to read the newly created node.

~~~java
import java.util.Map;
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class CrossSessionExample {
    private final Driver driver;
    private final String database;

    CrossSessionExample(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    boolean writeThenRead(
        String tenantId, String customerId
    ) {
        Set<Bookmark> bookmarks;

        try (var writer = driver.session(
            SessionConfig.builder().withDatabase(database).build()
        )) {
            writer.executeWriteWithoutResult(tx ->
                tx.run("""
                    MERGE (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).consume()
            );

            // Capture only after managed write returns cleanly.
            bookmarks = writer.lastBookmarks();
        }

        try (var reader = driver.session(
            SessionConfig.builder()
                .withDatabase(database)
                .withBookmarks(bookmarks)
                .build()
        )) {
            return reader.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    RETURN count(c) AS n
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).single().get("n").asLong() == 1
            );
        }
    }
}
~~~

**Points to remember:**

1. `lastBookmarks()` returns **`Set<Bookmark>`**, not a single version number or lone string.
2. Capture bookmarks after the transaction is **confirmed complete** (and results consumed when needed).
3. Session B uses `SessionConfig.builder().withBookmarks(bookmarks)` to enforce Session A's minimum state point.
4. Both sessions must target the **same Neo4j database**. A bookmark from database A is not a replication wait token for database B.
5. B seeing a record **does not guarantee only one node exists** if the schema lacks a uniqueness constraint. The `==1` check in the example is a domain check, not a guarantee provided by bookmarks.

### 6.1. Why Not Capture Bookmarks Before Commit?

~~~java
// ANTI-EXAMPLE: bookmarks taken before a write transaction
// is confirmed in this session may not yet represent
// the change the application intends to causally chain.
var oldBookmarks = writer.lastBookmarks();
writer.executeWriteWithoutResult(tx -> performWrite(tx));
// Passing oldBookmarks to session B may miss the new point.
~~~

`performWrite` is an illustrative method. **Bookmarks must reflect an actually committed transaction**; never fabricate tokens by incrementing numbers or using `System.currentTimeMillis()`.

## 7. Multiple Predecessor Sessions: Merging Bookmarks

Suppose two independent tasks write in A and B. Task C creates `(a)-[:KNOWS]->(b)`, so C must observe **both completed writes**.

~~~mermaid
flowchart LR
    A["Session A: commit Person A"] --> BA["Bookmark bA"]
    B["Session B: commit Person B"] --> BB["Bookmark bB"]
    BA --> C["Session C: withBookmarks({bA,bB})"]
    BB --> C
    C --> D["MATCH A, MATCH B, MERGE KNOWS"]
~~~

Example using `Set<Bookmark>`:

~~~java
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class JoinedCausalDependencies {
    private final Driver driver;

    JoinedCausalDependencies(Driver driver) {
        this.driver = driver;
    }

    void ensureBothThenConnect(String idA, String idB) {
        Set<Bookmark> dependencies = new HashSet<>();

        try (var a = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            a.executeWriteWithoutResult(tx ->
                tx.run("MERGE (:DemoPerson {id: $id})",
                    Map.of("id", idA)).consume()
            );
            dependencies.addAll(a.lastBookmarks());
        }

        try (var b = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            b.executeWriteWithoutResult(tx ->
                tx.run("MERGE (:DemoPerson {id: $id})",
                    Map.of("id", idB)).consume()
            );
            dependencies.addAll(b.lastBookmarks());
        }

        try (var c = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .withBookmarks(dependencies)
                .build()
        )) {
            c.executeWriteWithoutResult(tx ->
                tx.run("""
                    MATCH (a:DemoPerson {id: $idA})
                    MATCH (b:DemoPerson {id: $idB})
                    MERGE (a)-[:KNOWS]->(b)
                    """, Map.of(
                    "idA", idA,
                    "idB", idB
                )).consume()
            );
        }
    }
}
~~~

The example runs A then B sequentially for readability; in production A and B **can run in parallel**, after which an orchestrator awaits **both committed cleanly**, collects each session's bookmarks, and merges them before starting C.

**Never launch C merely because both tasks "were dispatched."** Causal dependency makes sense only once A and B have confirmed transaction outcomes. If A times out after possibly committing, its confirmed bookmark is missing; reconcile by business key/event ID or perform controlled idempotent work before creating the dependent relationship.

### 7.1. A Bookmark Set Is Not a Transaction Log List

Using a set avoids retaining identical copies; do not interpret the set's size as "how many transactions committed." Bookmarks are managed by the driver/server and represent consistency points; they are **not domain event IDs**, and applications must never compare token strings lexicographically.

## 8. BookmarkManager: Automatic Coordination Across Related Sessions

When multiple service methods open separate `Session` instances within one **causal workflow**, manually threading `lastBookmarks()` through every method can be cumbersome. The Neo4j Java Driver provides **`BookmarkManager`** to store and supply bookmarks across sessions/queries bound to that manager.

### 8.1. Creating a Shared BookmarkManager Within One Causal Scope

~~~java
import java.util.Map;
import org.neo4j.driver.BookmarkManager;
import org.neo4j.driver.BookmarkManagerConfig;
import org.neo4j.driver.BookmarkManagers;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class CustomerCausalWorkflow {
    private final Driver driver;
    private final String database;
    private final BookmarkManager bookmarks;

    CustomerCausalWorkflow(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
        this.bookmarks = BookmarkManagers.defaultManager(
            BookmarkManagerConfig.builder().build()
        );
    }

    void ensureCustomer(String tenantId, String customerId) {
        try (var session = openSession()) {
            session.executeWriteWithoutResult(tx ->
                tx.run("""
                    MERGE (c:Customer {
                        tenantId: $tenantId,
                        customerId: $customerId
                    })
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).consume()
            );
        }
    }

    boolean containsCustomer(String tenantId, String customerId) {
        try (var session = openSession()) {
            return session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                        tenantId: $tenantId,
                        customerId: $customerId
                    })
                    RETURN count(c) AS n
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).single().get("n").asLong() > 0
            );
        }
    }

    private org.neo4j.driver.Session openSession() {
        return driver.session(
            SessionConfig.builder()
                .withDatabase(database)
                .withBookmarkManager(bookmarks)
                .build()
        );
    }
}
~~~

This code uses **Java Driver 6.x** and a manager created when constructing the workflow. After `ensureCustomer` commits, calling `containsCustomer` through a separate session **sharing the same manager** is causally chained. If both methods run concurrently before A commits, do not expect B to automatically wait for an **unfinished** transaction; the application must express **A finishes → B starts**.

**Scope warning:** this example stores the manager as a field on the workflow object. If that object is a singleton shared across thousands of tenants and unrelated operations, you accidentally create a massive global causal chain. Scope managers per **request workflow / dependent task group**, or propagate explicit bookmarks. Never use one unbounded global manager just because it is easy to inject.

### 8.2. Choosing Manual Bookmarks vs. BookmarkManager

| Approach | Pros | Trade-offs |
|---|---|---|
| Single sequential session | Minimal boilerplate, tracks points automatically | Cannot carry session object across HTTP/processes |
| `lastBookmarks()` + `withBookmarks(...)` | Explicit dependencies, clear source/destination | Caller must pass bookmarks to the right place |
| Per-workflow `BookmarkManager` | Automatically shares bookmarks across bound sessions | Overly broad scope causes causal coupling |
| `executableQuery()` default manager | Simple for sequential high-level queries | Can create unneeded dependencies across queries on one driver |
| Passing bookmarks across service boundaries | Ensures read-your-writes in distributed workflows on the **same Neo4j DB** | Must manage tokens, failure cases, and cross-instance state |

Use none of these when there is no clear causal requirement. Each choice affects cluster latency and load.

### 8.3. Is Implementing a Custom BookmarkManager Hard?

The `BookmarkManager` interface exposes `getBookmarks()` and `updateBookmarks(previous, new)`. If you need to integrate external causal state storage, evaluate driver-supported builder options or an outer management layer before implementing one yourself.

- Manager methods **must not block for long** because they sit on the driver's execution path.
- Implementations **must never call back into the Neo4j driver** inside manager methods to avoid recursion/deadlocks.
- Thread safety and pruning rules for superseded bookmarks are required.
- Scope must be partitioned by **database and workflow**, avoiding arbitrarily merging unrelated tokens.
- An in-memory manager in process A **does not automatically share state with process B**.

## 9. driver.executableQuery(): Default Bookmark Management

The Neo4j Java Driver provides `driver.executableQuery()` for single Cypher statements through a high-level API. Per current driver docs, this API **manages bookmarks by default** across calls and runs queries in managed transactions with retry policies.

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.QueryConfig;

final class ExecutableQueryExample {
    private final Driver driver;

    ExecutableQueryExample(Driver driver) {
        this.driver = driver;
    }

    void writeThenRead(String tenantId, String customerId) {
        var queryConfig = QueryConfig.builder()
            .withDatabase("neo4j")
            .build();

        driver.executableQuery("""
            MERGE (c:Customer {
                tenantId: $tenantId,
                customerId: $customerId
            })
            """)
            .withParameters(Map.of(
                "tenantId", tenantId,
                "customerId", customerId
            ))
            .withConfig(queryConfig)
            .execute();

        var result = driver.executableQuery("""
            MATCH (c:Customer {
                tenantId: $tenantId,
                customerId: $customerId
            })
            RETURN count(c) AS n
            """)
            .withParameters(Map.of(
                "tenantId", tenantId,
                "customerId", customerId
            ))
            .withConfig(queryConfig)
            .execute();

        System.out.println(result.records().get(0)
            .get("n").asLong());
    }
}
~~~

This example uses the **same Driver** and **same database**, executing two calls **sequentially**. `executableQuery()` uses its default bookmark manager for causal chaining. `result.records()` returns records in an `EagerResult`; because a `count` query returns one row under normal conditions, the code reads the first row. In production APIs, handle Cypher errors, auth, and input validation.

### 9.1. Combining executableQuery with Session

If a use case writes via `executableQuery()` and then reads via a new session, share **ExecutableQuery's default manager**:

~~~java
import org.neo4j.driver.SessionConfig;

driver.executableQuery("""
    MERGE (:Marker {key: $key})
    """)
    .withParameters(Map.of("key", "demo-A"))
    .execute();

try (var session = driver.session(
    SessionConfig.builder()
        .withDatabase("neo4j")
        .withBookmarkManager(
            driver.executableQueryBookmarkManager()
        )
        .build()
)) {
    long n = session.executeRead(tx ->
        tx.run("""
            MATCH (m:Marker {key: $key})
            RETURN count(m) AS n
            """, Map.of("key", "demo-A"))
            .single().get("n").asLong()
    );
    System.out.println(n);
}
~~~

This pattern is recommended by Neo4j to keep **the same causal chain** across both APIs. If you execute queries on a **different Driver instance**, driver A's default manager **does not sync automatically** to driver B; use explicit propagation or an appropriate sharing mechanism.

### 9.2. Disabling the Bookmark Manager When No Dependency Exists

For truly independent queries, configure:

~~~java
import org.neo4j.driver.QueryConfig;

driver.executableQuery("RETURN 1 AS value")
    .withConfig(QueryConfig.builder()
        .withDatabase("neo4j")
        .withBookmarkManager(null)
        .build())
    .execute();
~~~

This disables bookmark management for the configured query; **it does not disable Neo4j transaction guarantees**. Never use this option on requests **promising read-your-writes** without another causal context mechanism.

## 10. Cluster READ/WRITE Routing and the Role of Bookmarks

The Neo4j Java Driver routes queries based on scheme/configuration, session access mode, and managed transaction type. In a cluster, `executeRead` requests a read-capable route while `executeWrite` requests a write route. Bookmarks ensure a read query executes **after the committed state it depends on**, regardless of which server routing selects.

~~~mermaid
flowchart LR
    W["Session A: executeWrite"] --> P[("Primary / leader")]
    P --> BM["Bookmark b17"]
    BM --> R["Session B: executeRead + b17"]
    R --> X[("Readable cluster member")]
    X --> A["Wait until at least b17 is reached, then return result"]
~~~

### 10.1. Does Configuring Read Access Make Transactions "More Consistent"?

No. **Read routing** chooses an eligible member to serve workload; it does not define query dependencies. `executeRead` and `executeWrite` communicate read/write intent for routing, while **bookmarks** convey known causal dependencies. Reading only from the primary in a particular setup may hide replication lag temporarily, yet **you must never rely on routing assumptions as a cross-request consistency protocol**.

### 10.2. Bookmarks Do Not Guarantee Fast Reads

If the cluster lags applying transaction b17, a read session can **wait longer**. This is especially likely when:

- A follower/replica recently recovered and is catching up on replication.
- Inter-member networking is slow or partitioned.
- A causal chain waits across many linked transactions.
- The application forces every query through an overly broad shared manager.

Measure both **end-to-end request latency** and transaction start/completion latency, not only server Cypher execution time after conditions are met. Every wait must be bounded by deadlines/timeouts and clear recovery policies.

## 11. Passing Bookmarks Across Multiple HTTP Requests / Service Instances

Scenario: a gateway receives `POST /graph/customer` handled by worker A; next, the client calls `GET /graph/customer`, which may land on worker B. Worker B's session **does not share in-memory bookmark manager objects** with worker A.

### 11.1. Causal Token Contract at the Boundary

One design returns an **opaque causal handle** from POST and accepts it back in GET:

~~~http
POST /graph/customers
Content-Type: application/json

{"tenantId":"T-01","customerId":"C-71"}

201 Created
Graph-Causal-Token: <opaque-token-issued-by-service>
~~~

~~~http
GET /graph/customers/C-71
Graph-Causal-Token: <same-opaque-token>

200 OK
Content-Type: application/json

{"customerId":"C-71","exists":true}
~~~

**This is an application-defined API contract**, not a standard header automatically emitted by the Neo4j Java Driver. Prefer an **opaque handle** backed by short-lived secure server storage, or an integrity-protected/authenticated token, instead of exposing raw bookmarks arbitrarily to every client.

### 11.2. Serializing Set<Bookmark> for Internal Storage/Transport

In **Neo4j Java Driver 6.x**, `Bookmark.value()` and `Bookmark.from(String)` convert **a single bookmark** to and from an opaque string:

~~~java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.neo4j.driver.Bookmark;

final class BookmarkWireCodec {
    private BookmarkWireCodec() {}

    static List<String> encode(Set<Bookmark> bookmarks) {
        return bookmarks.stream()
            .map(Bookmark::value)
            .sorted()
            .toList();
    }

    static Set<Bookmark> decode(List<String> wireValues) {
        if (wireValues == null || wireValues.size() > 16) {
            throw new IllegalArgumentException(
                "Invalid bookmark list size"
            );
        }
        return wireValues.stream()
            .map(Bookmark::from)
            .collect(Collectors.toUnmodifiableSet());
    }
}
~~~

**The limit `16` is merely an application input-size guard example**, not a Neo4j-published token limit. This illustrative code **lacks signature verification, database binding, and authorization**, so it is only suitable as an internal helper **after a boundary has validated trusted input**; never pass a raw list straight from a public HTTP header into `decode` and straight to the driver.

### 11.3. Security and Operational Rules

1. **Database binding:** causal context must be bound to the proper database/cluster; never pass a bookmark from `graph-a` into `graph-b`.
2. **Tenant and permissions:** possessing a token never grants read access to arbitrary nodes. Enforce authorization independently before running queries.
3. **Integrity:** public tokens/handles must be signed or stored server-side to prevent causal context tampering; enforce expiry, size limits, and replay-abuse controls per threat model.
4. **Never inspect internals:** bookmark values are **opaque**; never parse them as transaction IDs or compare them lexicographically.
5. **Lifetime:** never treat bookmarks as permanent immutable artifacts across migrations, database restores, or topology/schema/driver upgrades.
6. **Observability:** log correlation IDs and whether a causal token was present/absent; avoid logging full raw tokens by default.
7. **Deadlines:** tokens can make requests wait; prevent clients from sending huge token lists to exhaust resources.

### 11.4. Why Not Store a Neo4j Session in an HTTP Session Cookie?

A user's HTTP session can live for hours, whereas `org.neo4j.driver.Session` must be short-lived and closed after its use case. Never stash session or transaction objects in cookies, Redis, or static maps waiting for future requests. When causal chaining is needed, persist a **properly scoped bookmark token** or server-side handle, then open a **fresh session** on the next request.

## 12. Do Bookmarks Replace Business Versions, eventId, or Idempotency?

No. They answer **different questions**:

| Mechanism | Core Question | Example |
|---|---|---|
| Neo4j bookmark | Can the next transaction start once the **prior DB point** is present? | GET graph after POST graph |
| Business `sourceVersion` | Which event/snapshot is **newer** for the same aggregate? | Order v8 event is not overwritten backward by v7 |
| `eventId` / idempotency receipt | Has this command/event already been processed? | Consumer receives duplicate `OrderPaid` |
| Unique constraint | Can two entities exist with the same business key? | `Customer(tenantId,customerId)` |
| Managed Neo4j transaction | Do a group of Neo4j operations commit/roll back together? | Creating node and relationship |
| Outbox | Are source events emitted after commit and replayable? | MongoDB commit → Neo4j projector |

**Bookmarks do not contain enough business state to verify "Order v8 has been applied by the projector."** A completed Neo4j transaction might only have created a metric or an unrelated node. To satisfy `minVersion=8`, the query must check **`sourceVersion` on the target aggregate** or an authoritative projection progress table/checkpoint.

### 12.1. Bookmarks Only Chain Related Neo4j Transactions

If MongoDB just saved `OrderPaid v8` while the outbox relay has not yet sent the event to Neo4j, a bookmark from Neo4j transaction v7 **will not force the projector to run**. Nor does it know anything about MongoDB transaction v8.

~~~mermaid
flowchart TD
    M[("MongoDB Order v8")] --> O["Outbox event v8"]
    O --> C["Projector awaiting processing"]
    C --> N[("Neo4j OrderView v8")]
    N --> B["Neo4j bookmark of v8 commit"]
    B --> R["New Neo4j READ session can see v8 commit"]
    M -. "Cannot be replaced by Neo4j v7 bookmark" .-> R
~~~

If the client must see v8 immediately while the graph lags, the API can **fall back to reading MongoDB**, return `202 Projection Pending` per contract, or wait with a deadline on `OrderView.sourceVersion >= 8`. Bookmarks only help **after a specific Neo4j transaction has completed**.

## 13. A Clean Java Adapter: Returning Both Business Result and Bookmarks

To keep `Session` handling inside the infrastructure layer, return a **receipt** containing the business identity and bookmarks in an internal type. The application decides whether to pass that receipt to subsequent requests.

~~~java
import java.util.Map;
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

record GraphWriteReceipt(
    String customerId,
    Set<Bookmark> bookmarks
) {}

final class GraphCommandAdapter {
    private final Driver driver;
    private final String database;

    GraphCommandAdapter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    GraphWriteReceipt ensureCustomer(
        String tenantId, String customerId
    ) {
        if (tenantId == null || tenantId.isBlank() ||
            customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                "Tenant and customer ID are required"
            );
        }

        try (var session = driver.session(
            SessionConfig.forDatabase(database)
        )) {
            String id = session.executeWrite(tx ->
                tx.run("""
                    MERGE (c:Customer {
                        tenantId: $tenantId,
                        customerId: $customerId
                    })
                    RETURN c.customerId AS id
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).single().get("id").asString()
            );

            // Capture bookmarks only after transaction is confirmed.
            return new GraphWriteReceipt(
                id, Set.copyOf(session.lastBookmarks())
            );
        }
    }
}
~~~

The read side consumes that receipt:

~~~java
import java.util.Map;
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class GraphQueryAdapter {
    private final Driver driver;
    private final String database;

    GraphQueryAdapter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    boolean customerExistsAfter(
        String tenantId, String customerId,
        Set<Bookmark> requiredBookmarks
    ) {
        var config = SessionConfig.builder()
            .withDatabase(database)
            .withBookmarks(requiredBookmarks)
            .build();

        try (var session = driver.session(config)) {
            return session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                        tenantId: $tenantId,
                        customerId: $customerId
                    })
                    RETURN count(c) AS n
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).single().get("n").asLong() > 0
            );
        }
    }
}
~~~

**Usage inside a workflow:**

~~~java
GraphWriteReceipt receipt =
    commands.ensureCustomer("T-01", "C-71");

boolean visible = queries.customerExistsAfter(
    "T-01", receipt.customerId(), receipt.bookmarks()
);
~~~

`commands` and `queries` are properly initialized/injected adapter instances. This pattern **does not try to pass a `Session` object** from command to query; it passes **a value describing causal dependency**. The example assumes the same database and a unique constraint on `Customer(tenantId,customerId)` when business uniqueness is required.

### 13.1. Separating Result Types

The application should express at least:

| Outcome | Meaning |
|---|---|
| `APPLIED + receipt` | Write transaction confirmed; bookmarks usable for dependent steps |
| `NOT_FOUND` on read | Neo4j query found no matching node for predicate |
| `CAUSAL_WAIT_TIMEOUT` | Required state not reached before deadline, or read failed while waiting |
| `UNKNOWN_WRITE_OUTCOME` | Write timeout/network error; uncertain whether commit succeeded |
| `UNAUTHORIZED` | Caller lacks permission for resource/tenant |
| `INVALID_BOOKMARK_CONTEXT` | Causal token has wrong database/scope/format/age or fails validation |
| `INTEGRATION_ERROR` | Codec/Cypher/schema/other driver errors |

Never turn every read exception into "not found," and never return old bookmarks as if a failed or ambiguous new write succeeded.

## 14. A Bookmark Is Not Proof of Commit If the Write Response Was Lost

An important infrastructure failure mode is **unknown commit outcome**:

~~~mermaid
sequenceDiagram
    participant APP as Java application
    participant DB as Neo4j primary
    APP->>DB: executeWrite MERGE eventId=evt-42
    DB->>DB: Commit succeeds
    DB--xAPP: ACK lost / connection timeout
    Note over APP: No confirmed new receipt or bookmark
    APP->>DB: Reconcile by eventId
    DB-->>APP: Record present or absent
    Note over APP: Decide per source and business contract
~~~

If `executeWrite` or an external call throws an exception, **never assume the transaction definitely rolled back**. The command may have committed before the response dropped. Conversely, you cannot manufacture a bookmark for an unconfirmed state point.

### 14.1. Recovery Design

1. Use a stable **business key/eventId** in the write command, backed by a constraint.
2. On write timeout, record **UNKNOWN_OUTCOME** and run lookup/reconciliation.
3. If a record matches the **same eventId and payload contract**, treat the effect as applied and proceed using **a newly confirmed read**.
4. If absent, still weigh read consistency/routing and timeout state; do not jump to conclusions before the cluster stabilizes.
5. Only retry commands proven **idempotent** within bounded limits/deadlines.
6. Once a new transaction is confirmed, use its session/transaction bookmarks for subsequent steps rather than reusing old bookmarks to hide gaps.

### 14.2. Why Is MERGE Alone Insufficient for Idempotency?

~~~cypher
MERGE (c:Customer {customerId: $customerId})
ON CREATE SET c.views = 0
ON MATCH SET c.views = c.views + 1
~~~

Retrying after a lost response can increment `views` again. `MERGE` only ensures a pattern exists; **it does not turn an increment side effect into exactly-once**. To count each view event once, use an event ID/receipt/aggregation inside the Neo4j transaction or at the authoritative source.

## 15. Bookmarks and Managed Transaction Retries

The Java Driver's `Session.executeRead` and `Session.executeWrite` use **managed transactions**; callbacks can be invoked multiple times on retryable transient errors.

~~~java
try (var session = driver.session(
    SessionConfig.forDatabase("neo4j")
)) {
    session.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (e:AppliedEvent {eventId: $eventId})
            ON CREATE SET e.eventType = 'OrderPaid'
            """, Map.of("eventId", eventId))
            .consume();
    });
    var bookmarkAfterCommit = session.lastBookmarks();
    // Use bookmarkAfterCommit for dependent steps.
}
~~~

Because callbacks can retry:

- Never send emails, call payment providers, push to Redis, or write Cassandra **inside the callback** expecting them to roll back when Neo4j retries.
- Never mint a new eventId/UUID inside the callback per attempt if the goal is processing **one logical event**.
- Never store a bookmark into a shared variable **from inside the callback before commit**; read bookmarks only after `executeWrite` returns cleanly.
- Rely on parameterized Cypher, unique constraints, transaction boundaries, and idempotent semantics.

### 15.1. A Bookmark Is Not a Transaction ID to Resume From

When a transaction fails and the driver retries, bookmarks from earlier completed transactions help **preserve causal order**, yet they **do not resume an interrupted transaction** at step three. The entire managed transaction callback may re-run. Never use bookmarks to skip business steps without a recorded receipt or domain state.

### 15.2. Causal Read Retries Can Lengthen Wait Times

An `executeRead` carrying an unsatisfied bookmark may wait for required state, and retry policies can extend total duration beyond a typical fast query. Ensure:

- API-level deadlines.
- Appropriate driver/transaction timeouts.
- Error mapping when causal dependencies cannot be met.
- No infinite retry loops "waiting for replicas."
- Telemetry separating causal wait time from Cypher execution time where instrumentation supports it.

## 16. When Two Independent Flows Run Concurrently

A common misconception is: "If session A and session B belong to the same service, the driver will always order transactions properly for me."

**False when two independent sessions share no bookmarks/manager or when the application has not defined the dependency.** The driver cannot guess that step C must wait for an in-flight transaction A running on another thread.

### 16.1. Sequential Dependency

~~~text
Task A: commit Customer node -> capture bookmark bA
Task B: receive bA -> MATCH Customer then MERGE relationship
~~~

The application must ensure **Task B starts after A is confirmed**, not merely that both exist in the same thread pool.

### 16.2. Fan-In / Multi-Branch Dependency

~~~text
      A: commit Customer, bA
     /
Start
     \\
      B: commit Product, bB
             \
       Join A + B -> Task C receives {bA,bB} -> MERGE relationship
~~~

Here C must wait for **two** predecessors to succeed. If A committed and B failed, you cannot substitute `bA` for `bB` and pretend both endpoints exist. Handle failures, retries, and compensation per contract.

### 16.3. One Manager for All Tenants Can Create a False "Global Barrier"

Suppose tenant T-01 runs a 5-million-node graph backfill job while tenant T-02 merely reads an unrelated customer. If both share the **same `BookmarkManager`**, T-02's reads may wait on T-01's progress points. That adds zero correctness for T-02 while degrading latency and causing head-of-line blocking. Partition managers by **causal dependency scope** and isolate workloads.

### 16.4. Bookmarks Are Not Concurrency Locks

If A and B update the same node under conflicting business rules, sharing bookmarks **does not replace unique constraints, locks, atomic property updates, or version guards**. Bookmarks define ordering/freshness dependencies; they do not block two concurrent writers from racing without guards.

## 17. Performance: Use Only When Needed to Avoid Unwanted Latency

### 17.1. Latency Breakdown with Bookmarks

~~~text
Total time for bookmarked GET
  = admission/pool wait
  + route/connect
  + causal catch-up wait (if replica lags behind point)
  + Cypher execution + result fetch
  + decode/serialize response
~~~

A query with `MATCH ... LIMIT 10` and great indexes can still be slow if waiting on causal state at a read replica. Do not rush to add indexes simply because end-to-end latency rose after enabling bookmarks.

### 17.2. Trade-off Between "Same Session" and "Multiple Sessions"

When logic fits cleanly in **one transaction** or **one sequential session**, it is simpler and avoids manual bookmark passing. Use cross-session bookmarks only when work genuinely spans boundaries: separate endpoints, multiple workers, or combining high-level and low-level APIs.

### 17.3. Benchmarks Must Distinguish Scenarios

| Scenario | What to Measure |
|---|---|
| Local instance with zero replication lag | Baseline latency, functional correctness |
| Healthy synced cluster | Bookmark overhead under normal conditions |
| Intentionally lagged read replica | Causal wait, timeout rate, and p99 |
| Multiple combined bookmarks | Longest dependency wait and causal context size |
| Overly broad shared manager | Head-of-line blocking across unrelated workflows |
| 100 users concurrently requesting read-your-writes | Pool utilization, throughput, error rate |
| Driver failover / leader switch | Managed retries, bookmark reachability, unknown outcomes |

Never treat a test on **single-node** Neo4j as sufficient proof that cross-session bookmark logic handles cluster routing and replication. Single-node tests verify APIs and flow, not replica lag.

## 18. Classifying Errors When Using Bookmarks

| Symptom | Accurate Diagnosis | Action |
|---|---|---|
| Session B returns stale data because **bookmarks were omitted** | Missing causal dependency in application | Pass bookmarks/manager or adjust read contract |
| Bookmark belongs to wrong database | Invalid causal context | Reject/reconcile; do not retry blindly |
| Cluster misses point before deadline | Causal wait failure/timeout | Report error/pending per SLO; never serve stale data as fresh |
| Write A failed or outcome unknown | No confirmed bookmark A exists | Reconcile by eventId/business key |
| Driver auth/permission error | Not replication lag | Fix permissions/config, not bookmarks |
| Session closed before consuming/committing needed work | Work may not have completed as intended | Consume results, await commit, capture bookmarks after success |
| Unique constraint conflict | Competing writers or invalid payload | Classify as business conflict; bookmarks will not solve it |
| Neo4j projector has not received MongoDB event | Cross-store projection lag | Check outbox, consumer, `sourceVersion` |
| Tampered or oversized HTTP token | Untrusted input | Reject before passing to driver |

**Never write:**

~~~java
try {
    return queryWithBookmarks();
} catch (RuntimeException any) {
    return java.util.List.of(); // Wrong: timeout turned into empty graph.
}
~~~

`queryWithBookmarks` is a pseudo-method illustrating a design flaw. When the required point is not met, **never silently downgrade consistency** by retrying without bookmarks and returning 200 on an API that promised read-your-writes.

## 19. Testing Causal Consistency in Java

### 19.1. Testing API Behavior Across Two Sessions

~~~java
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class Neo4jBookmarkIntegrationTest {
    private Driver driver; // Injected from Neo4j test fixture.

    @Test
    void readInAnotherSessionAfterCommittedWrite() {
        String id = "bookmark-test-" + UUID.randomUUID();
        Set<Bookmark> afterWrite;

        try (var writeSession = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            writeSession.executeWriteWithoutResult(tx ->
                tx.run("""
                    MERGE (n:BookmarkTest {id: $id})
                    """, Map.of("id", id)).consume()
            );
            afterWrite = writeSession.lastBookmarks();
        }

        assertFalse(afterWrite.isEmpty());

        try (var readSession = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .withBookmarks(afterWrite)
                .build()
        )) {
            long count = readSession.executeRead(tx ->
                tx.run("""
                    MATCH (n:BookmarkTest {id: $id})
                    RETURN count(n) AS n
                    """, Map.of("id", id))
                    .single().get("n").asLong()
            );
            assertEquals(1L, count);
        }
    }
}
~~~

**This is a test skeleton**—it does not initialize/inject `Driver` and **is not executed at the content-authoring step**. It requires an isolated test instance/database, matching schema/fixtures, and cleanup of test-created nodes. Single-node instances behave differently from clusters with recovering replicas; this test verifies **API propagation**, not stale-read avoidance under replication lag.

### 19.2. Concurrency Test: A and B Then C

To verify C waits for **two predecessors**:

1. Open two independent sessions A and B in two tasks; use a barrier to start concurrently.
2. A creates `DemoPerson idA` and B creates `DemoPerson idB` with proper constraints.
3. After **both transactions complete cleanly**, collect `Set<Bookmark>` from each session.
4. Merge the bookmark sets and open session C with `withBookmarks(set)`.
5. C `MATCH`es both endpoints and `MERGE`s the relationship.
6. Re-read node/relationship counts; if an endpoint is missing, the test must fail clearly rather than accepting "MATCH returned 0 rows so the query succeeded without creating the edge."

**Important:** a Cypher callback running only `MERGE` without `RETURN` can silently create nothing if either leading `MATCH` finds no endpoint. To confirm workflow success, the write/read query should **return counts or relationship IDs** and assert exact data. Bookmarks guarantee state visibility, not that supplied business keys were valid or that prior transactions actually created the nodes.

### 19.3. Integration and Chaos Test Matrix

| Scenario | Expectation |
|---|---|
| Two writes/reads in one session | Later operation sees state it depends on |
| Write A → read B via `lastBookmarks/withBookmarks` | B observes A's committed effects |
| Two writes A/B → C with union of bookmarks | C sees both predecessors |
| Unbookmarked read query | May read stale state in a cluster; not a read-your-writes contract |
| Sequential `executableQuery` | Default manager chains transactions |
| Mix `executableQuery` → Session with shared manager | Causal chain preserved |
| Manager attached to unrelated sessions | Measure head-of-line blocking / latency impact |
| Across Java processes | In-memory manager is not shared; explicit propagation required |
| Bookmark for wrong database or tampered token | API rejects/fails clearly without silent fallback |
| Read replica lag | Bookmarked request waits/times out per deadline, never serves stale data |
| Read replica failover | Driver/routing handles per policy and errors are classified |
| Write timeout after commit | UNKNOWN_OUTCOME; reconcile by event ID |
| Managed transaction retry | No duplicate external side effects outside Neo4j |
| MongoDB committed, Neo4j projector lagging | Old Neo4j bookmark does not promise source v8 visibility |
| Graph read has newer `sourceVersion` than requested | API does not mistake bookmarks for exact snapshots |
| Tenant permissions changed | Authorization still enforced even with valid bookmarks |
| Single-node test | Verifies APIs; do not extrapolate to replica lag |

### 19.4. Never Use Production Data for Testing

Avoid creating test nodes in a production graph and cleaning up with `MATCH (n) DETACH DELETE n`, which can wipe real data. Use dedicated test databases/containers, isolated label/key namespaces, fixture-managed TTL/cleanup, and least-privilege credentials. Failover and network-partition tests must run only on controlled test clusters.

## 20. Metrics and Runbook When Causal Reads Slow Down

### 20.1. Metrics and Traces to Measure

| Proposed Metric | Interpretation |
|---|---|
| `neo4j_causal_read_latency_p95/p99` | Latency of reads requiring causal checkpoints |
| `neo4j_read_latency_without_bookmark` | Baseline for independent queries |
| `neo4j_causal_wait_timeout_total` | Requests failing to satisfy causal dependency before deadline |
| `neo4j_read_routing_failures_total` | Read endpoint selection or connection failures |
| `neo4j_transaction_retry_total` | Retry frequency of managed transactions |
| `neo4j_connection_pool_wait` | Time waiting for connection slots in the driver |
| `neo4j_bookmark_context_reject_total` | Out-of-scope, invalid, or oversized tokens |
| `neo4j_projection_lag_seconds` | How far the Neo4j projector lags behind the source |
| `neo4j_min_version_unmet_total` | Graph has not yet reached required `sourceVersion` |
| `http_get_after_post_failed_total` | API failed to honor read-your-writes contract |

These names are **application-proposed metrics**, not claims that all exist built-in in the Neo4j Driver. Measuring bookmark wait precisely requires controlled tracing and only splitting out "causal wait" where instrumentation supports it.

**Never use raw bookmark values, customerId, eventId, or email as metric labels** due to cardinality, sensitive data, and instability. Use bounded labels like `operation`, `databaseRole`, `causalRequired`, and `result`.

### 20.2. Short Runbook for "POST Succeeded, GET Cannot See It"

~~~mermaid
flowchart TD
    A["Did POST confirm commit?"] --> B{"Corresponding bookmark/receipt exists?"}
    B -- "No" --> C["Distinguish missing propagation vs unknown write outcome"]
    B -- "Yes" --> D{"Did GET use same database + bookmarks?"}
    D -- "No" --> E["Fix causal context/routing/HTTP handoff"]
    D -- "Yes" --> F{"Did GET wait and time out?"}
    F -- "Yes" --> G["Inspect replication lag/cluster health/deadlines"]
    F -- "No" --> H{"Does graph query match right tenant/key?"}
    H -- "No" --> I["Fix query/authorization/schema"]
    H -- "Yes" --> J["If Neo4j is a projection: inspect outbox/sourceVersion"]
    C --> K["Idempotently reconcile by eventId"]
~~~

**Follow in order:**

1. Confirm POST actually committed a **Neo4j transaction** rather than only committing the MongoDB source.
2. If Neo4j wrote cleanly, verify `lastBookmarks()` was captured **after** commit and the new query uses those bookmarks.
3. Inspect database name, routing URI, cluster health, wait times, and managed retries.
4. Verify `MATCH` predicates, `tenantId`, ID types, unique constraints, and data permissions.
5. If the graph is a read model, compare `sourceVersion` against the source and consumer lag; bookmarks cannot fix an unapplied projection.
6. Evaluate queue/pool/thread contention if p99 is high; never increase timeouts infinitely.
7. Only drop bookmark requirements when the **API contract permits eventual consistency**, never silently.

### 20.3. Never Solve with Fixed Sleeps

~~~java
// ANTI-EXAMPLE.
writeGraph();
Thread.sleep(500);       // No guarantee replicas caught up.
return readGraph();
~~~

Fixed sleeping inflates average latency and still returns stale data whenever replication lags beyond 500 ms. When reads depend on a Neo4j commit, use bookmarks; when they depend on MongoDB → Neo4j projection, use **projection progress/`sourceVersion`** or return pending.

## 21. Practice Exercises

**Context:** A Java Commerce Platform uses MongoDB for authoritative orders, Redis for caches, Cassandra for timelines, and Neo4j for the `Customer–PURCHASED→Product` graph. Neo4j runs as a routed cluster; each HTTP request may hit a different Java instance. Events from MongoDB flow via an outbox; the projector can lag and the broker can redeliver events.

### Exercise A — Read-Your-Writes Within One Session

Write one `Session` using `executeWrite` to create `Customer(T-01,C-71)` and then `executeRead` to check the node. Explain why you do not need to manually capture `lastBookmarks` between sequential transactions in the same session, and why a session must not be shared across two concurrent HTTP requests.

### Exercise B — Two Separate Sessions

Write Customer in session A, close A, then open session B to read. Use:

~~~java
Set<Bookmark> bookmarks = sessionA.lastBookmarks();
// ...
SessionConfig.builder().withDatabase("neo4j")
    .withBookmarks(bookmarks).build();
~~~

Explain **when** to capture bookmarks and what happens if the write fails before commit.

### Exercise C — Two Independent Branches

Worker A writes Customer; worker B writes Product. Worker C must create `(Customer)-[:FOLLOWS]->(Product)`.

**Task:** Sketch the dependency DAG, collect bookmarks from A and B, merge them, and allow C to run only after both commits are confirmed. If B has not committed yet, is a union containing only A's bookmark enough?

### Exercise D — BookmarkManager and Manager Scope

Create a `BookmarkManager` with `BookmarkManagers.defaultManager(BookmarkManagerConfig.builder().build())`. Attach it to two sessions in the same workflow. Then suppose every tenant shares that same manager for independent GET requests.

**Task:** Analyze overly broad causal chains, latency, and memory/scope, and propose how to partition managers appropriately.

### Exercise E — executableQuery and Session

Use `driver.executableQuery()` to write a Marker node, then open a new session to read Marker. Attach:

~~~java
.withBookmarkManager(driver.executableQueryBookmarkManager())
~~~

Explain the difference compared to a new session **without a manager**, and why a second `Driver` instance does not automatically inherit the first instance's in-memory bookmark manager.

### Exercise F — HTTP Across Two Java Instances

`POST /graph/customer` runs on Java instance A; `GET /graph/customer` runs on instance B. Design an **opaque causal handle** bound to database + tenant + deadline, issued after Neo4j commit. What does B do with the handle?

**Requirements:** Never serialize the session object; never treat bookmarks as auth tokens; prevent clients from tampering with bookmarks to gain read access; classify out-of-context tokens.

### Exercise G — Graph Lag vs. Cross-Session Lag

MongoDB Order v8 committed, while Neo4j OrderView is still at v7. An API carries a Neo4j bookmark produced by an earlier transaction.

**Task:** Does the old bookmark guarantee seeing Order v8? Design `minVersion=8` based on graph projection progress/outbox, contrasting it with causal reads after the Neo4j v8 projector **has committed**.

### Exercise H — Timeout After Write

Neo4j committed `AppliedEvent(eventId=evt-42)`, but the response was lost. The caller received no new bookmark and retries with the same `eventId`.

**Task:** Distinguish unknown outcome from a missing node; design idempotency/reconciliation. May you fabricate `"b42"` by incrementing an old bookmark value?

### Exercise I — Load Testing and Consistency Contracts

Compare 1,000 GET requests with and without bookmarks on a Neo4j cluster when one replica is intentionally lagged. Choose metrics to measure and a policy when bookmark waits exceed the deadline.

**Task:** Explain why a single-node test cannot prove cross-session read-your-writes across cluster members.

## 22. Solution Guidance and Traps to Avoid

| Exercise | Key Answer to Cover |
|---|---|
| A | Same session chains bookmarks across sequential transactions automatically; close session after use case |
| B | Capture bookmarks after confirmed commit; session B uses `withBookmarks` on the same database |
| C | C needs **the full set of bookmarks from all predecessors**, and the app joins after commits |
| D | A shared manager fits one causal scope; a global manager causes unnecessary waiting |
| E | `executableQuery` has a default manager; sessions can share it via `executableQueryBookmarkManager` |
| F | Use a protected causal handle bound to database/tenant; keep auth separate |
| G | Neo4j bookmarks know nothing about MongoDB v8; use `sourceVersion`/projection progress |
| H | Never fabricate bookmarks; look up event ID, verify payload, use bounded idempotent retries |
| I | Measure p99/timeouts, causal wait, pool, and replication lag; never silently drop bookmarks |

**Common traps:**

- Treating bookmark tokens as numeric versions you can add/subtract.
- Capturing bookmarks **before the write commits**.
- Opening a new session without passing bookmarks when an API promises read-your-writes.
- Passing bookmarks from a different Neo4j database.
- Sharing one manager across thousands of independent workflows.
- Thinking bookmarks prevent duplicate nodes/events or lock concurrent writers.
- Using Neo4j bookmarks in place of MongoDB outbox / Cassandra projection progress.
- Retrying non-idempotent `CREATE` or increments blindly on timeouts without reconciling.
- Calling fixed `Thread.sleep` and treating it as a consistency guarantee.

## 23. Decision Flow for Designing Causal Consistency

~~~mermaid
flowchart TD
    A["Request needs to read graph"] --> B{"Depends on an earlier Neo4j write?"}
    B -- "No" --> C["Use standard read policy"]
    B -- "Yes" --> D{"Was Neo4j write commit confirmed?"}
    D -- "No / unknown" --> E["Idempotent reconciliation by eventId/business key"]
    D -- "Yes" --> F{"Sequential in same Session?"}
    F -- "Yes" --> G["Driver chains causally automatically"]
    F -- "No" --> H{"Sessions share BookmarkManager?"}
    H -- "Yes" --> I["Use manager scoped to causal workflow"]
    H -- "No" --> J["Capture lastBookmarks and pass withBookmarks"]
    G --> K["executeRead with deadline"]
    I --> K
    J --> K
    K --> L{"Succeeded and matches business predicate?"}
    L -- "Yes" --> M["Return result"]
    L -- "No" --> N["Classify lag / timeout / wrong key / source projection"]
    E --> N
~~~

### 23.1. Design Template Before Coding

For each API, write a brief **consistency contract**:

~~~text
API: GET /graph/customers/{id}/purchases
Source: Neo4j purchase graph projection
Database: neo4j (explicit)
Read requirement:
  - DEFAULT: eventual consistency permitted, no supplied causal token
  - AFTER_GRAPH_WRITE: must observe acknowledged Neo4j bookmark
  - AFTER_ORDER_WRITE: requires Order sourceVersion >= minVersion,
    otherwise pending/fallback; bookmark alone insufficient
Routing: executeRead (cluster read routing)
Timeout: endpoint deadline includes causal waiting
Failure handling:
  - invalid/unauthorized token -> reject
  - causal wait exceeded -> explicit failure/pending
  - projection not yet caught up -> minVersion policy
Observability: latency, timeouts, lag, retry, token scope
~~~

Exact timeout numbers must be chosen from **SLOs**, not copied from examples. The contract must distinguish "after a direct Neo4j write" from "after a write in another source not yet projected to the graph."

### 23.2. When Is Waiting on Bookmarks Unnecessary?

A graph overview dashboard refreshing every 60 seconds can accept **eventual consistency**; passing every tenant's latest bookmark into every query incurs needless overhead. Conversely, a workflow that just added a relationship and immediately checks it to decide the next step should use explicit causal chaining **or combine both into one Neo4j transaction** where appropriate.

**The key question is not "Should every API use bookmarks?", but "Which confirmed Neo4j commit must this work observe?"**

## 24. Production Readiness Checklist

1. **Business requirement:** Which APIs truly require read-your-writes, and which permit eventual consistency?
2. **Causal predecessor:** Have you identified the exact Neo4j transaction that must be visible?
3. **Database scope:** Do writer and reader both specify the exact database and target cluster?
4. **Transaction completion:** Are bookmarks captured **only after a successful commit**, with results consumed as needed?
5. **Single-session case:** Do you avoid unnecessary manual bookmark plumbing when sequential transactions share one session?
6. **Cross-session:** Are `lastBookmarks()` passed completely and `withBookmarks(...)` applied only to dependent sessions?
7. **Multi-predecessor:** Are all required predecessor bookmarks merged only after every predecessor commits cleanly?
8. **BookmarkManager:** Is the manager scoped to one causal workflow rather than causing global coupling?
9. **executableQuery:** Are its default manager and session-sharing mechanics understood?
10. **Read/write routing:** Are `executeRead/executeWrite` used per intent without mistaking routing for read-your-writes?
11. **Concurrency:** Are `Session` instances never shared across threads or held open across HTTP requests?
12. **Cross-instance:** Is causal context handed off across Java service instances when requests can land on different nodes?
13. **HTTP security:** Do tokens/handles enforce identity, database, tenant, integrity, TTL, size limits, and separate authorization?
14. **Opaque format:** Do you avoid comparing/incrementing bookmark strings or guessing transaction numbers?
15. **Version compatibility:** Are you using the right APIs for Neo4j Java Driver 5.x/6.x (6.x uses `lastBookmarks()` and per-token `Bookmark.from/value`)?
16. **No global snapshot assumption:** Do you remember bookmarks enforce only a minimum point, not a fixed historical revision?
17. **Domain version:** Do you have separate `sourceVersion`/`eventId` handling for late or duplicate events?
18. **Cross-store:** Do you avoid assuming Neo4j bookmarks mean MongoDB/Redis/Cassandra are synchronized?
19. **Unknown outcome:** Do write timeouts have reconciliation workflows rather than fabricating fake success tokens/receipts?
20. **Managed retries:** Are `executeWrite` callbacks idempotent with no non-rollbackable external side effects?
21. **Deadlines:** Do causal-wait reads enforce timeouts/budgets instead of sleeping or retrying indefinitely?
22. **Error mapping:** Do you separate stale reads, missing nodes, invalid tokens, auth errors, projection lag, and causal wait timeouts?
23. **Constraints:** Are business identities guarded by unique constraints rather than relying on bookmarks to prevent duplicates?
24. **Observability:** Do you track causal read latency, manager scope, routing/pool wait, lag, failover, and error rates?
25. **Integration tests:** Have you tested cross-session handoff, union bookmarks, `executableQuery`, managers, timeouts, and cross-process handoff?
26. **Cluster tests:** Have you tested replica lag and failover rather than single-node tests alone?
27. **Security/logging:** Are raw bookmarks, credentials, tenant IDs, and PII kept out of logs and metrics?
28. **Rollback plan:** If causal chaining degrades p99, is there a plan to adjust scope/contracts without silently breaking consistency promises?

## 25. Key Takeaways

**A Neo4j bookmark is a transaction checkpoint**, allowing **causally dependent** operations to begin once the database has reached at least the prior transaction's state. Within one `Session`, the Java Driver manages bookmarks automatically; across dependent sessions, use **`lastBookmarks()` and `withBookmarks(...)`** or a **`BookmarkManager`** scoped appropriately.

**`driver.executableQuery()` includes a default bookmark manager** and can share it with `Session` when mixing both APIs. However, bookmarks are not transaction locks, not entity revisions, not idempotency keys, not authorization credentials, and **do not replace data synchronization across MongoDB, Redis, Cassandra, and Neo4j**.

When designing a Java API, ask **"Which confirmed Neo4j commit must I observe?"**, propagate the corresponding causal context, bound timeouts, and verify data via business predicates. When MongoDB is the source and the graph lags behind, solve it with **outbox, projection progress, `sourceVersion`, and reconciliation**—not an outdated Neo4j bookmark.

This keeps **causal ordering accurate when truly required**, while preventing unrelated requests from blocking each other and degrading system scalability.

### Official Documentation to Verify Against Your Deployment Version

- [Neo4j Java Driver Manual — Coordinate parallel transactions (Bookmarks)](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver Manual — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Run queries with executableQuery](https://neo4j.com/docs/java-manual/current/query-simple/)
- [Neo4j Java Driver Manual — Upgrade from older versions](https://neo4j.com/docs/java-manual/current/upgrade/)
- [Neo4j Java Driver API — Bookmark](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Bookmark.html)
- [Neo4j Java Driver API — Session.lastBookmarks](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Session.html)
- [Neo4j Java Driver API — SessionConfig.Builder.withBookmarks/withBookmarkManager](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/SessionConfig.Builder.html)
- [Neo4j Java Driver API — BookmarkManagers](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/BookmarkManagers.html)
- [Neo4j Java Driver API — QueryConfig.Builder](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/QueryConfig.Builder.html)
