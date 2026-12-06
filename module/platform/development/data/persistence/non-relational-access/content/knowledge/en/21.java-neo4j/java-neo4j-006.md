# Managing Results as a Stream and Avoiding Holding the Entire Graph in Memory

A Java application has an endpoint that exports customer, order, and product relationship history from Neo4j. On test data with a few dozen nodes, `tx.run(cypher).list()` works fine. In production with millions of results, the same code can load every `Record`, `Node`, `Relationship`, and `Path` into the JVM heap, causing long GC pauses, `OutOfMemoryError`, or holding transactions open too long. If the Cypher query also uses `collect(p)` or unbounded path traversals, **database-side memory** can also run out, even if Java reads `Result` one record at a time.

The lesson **"Managing Results as a Stream and Avoiding Holding the Entire Graph in Memory"** belongs to the **Java and Neo4j** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module explores how Java applications access NoSQL document, key–value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j; practicing driver selection, read/write design, indexing, consistency, transactions, scaling, and error handling. Here we focus on the **Neo4j Java Driver** and the full data path from Cypher to JVM, HTTP responses, or export jobs.

After this lesson, learners will be able to:

- Distinguish **server-side query processing**, `Result/Record` streaming over Bolt, **fetch size**, **client-side buffering**, and DTO/application memory.
- Know when `Result.hasNext()/next()` fits, when `list()` or `collect()` is dangerous, and how to keep `Session`/transaction open strictly across the result-consumption scope.
- Design APIs returning bounded pages with deterministic ordering and cursor/keyset pagination, avoiding misusing `LIMIT` or `SKIP`.
- Map each `Record` to compact DTOs without retaining the whole object graph or accidentally returning sensitive properties.
- Organize batch exports, checkpoints, idempotent sinks, timeouts/cancellations, reactive backpressure, and error handling when reading millions of records.
- Test heap limits, record counts read, customers with millions of edges, retries/failover, and strict tenant isolation.

## 1. "Streaming" in Neo4j Involves Multiple Layers

Data can accumulate in at least four places:

```text
Neo4j storage / indexes
       |
       v
Cypher execution operators
  Scan / Expand / Filter / Sort / Aggregate
       |
       | records produced by query
       v
Bolt protocol / server-client flow control
       |
       | batches requested according to driver fetch settings
       v
Neo4j Java Driver Result
  hasNext() / next() / Record / Value
       |
       +--> map one Record to a small DTO
       |
       +--> bounded List<Page> / output stream / checkpointed worker
```

**There is no universal rule that "reading one Record at a time makes a query O(1) memory."** Memory cost also depends on the query plan: `ORDER BY` over large sets, `collect`, `DISTINCT`, `Eager`, certain aggregations, or variable-length traversals may buffer intermediate state on the server before emitting the first record. On the Java side, `Result.list()` or storing every `Record` in an `ArrayList` retains all data in memory even though Bolt transmits in batches.

| Layer | What Can Inflate Memory | How to Control |
| --- | --- | --- |
| **Cypher execution** | Path-exploding traversals, sorts/aggregations/grouping, `collect` | Query shape, indexes, bounded paths, early filters, pagination |
| **Driver/Bolt** | Oversized batches, too many in-flight queries, connection buffers | Fetch size, concurrency limits, deadlines |
| **Java mapping** | Long-lived `Record`/`Node`/`Path`, eager `list()` | Small scalar DTOs, per-record processing, bounded pages |
| **Business application** | Unbounded caches, huge dedup/merge sets, huge JSON responses | Cursors, backpressured stream sinks, checkpoints |
| **HTTP/messaging** | Buffering full responses, retries duplicating data, slow clients | Bounded streaming, timeouts, idempotent consumers, disconnect handling |

**Two concepts to separate:** "The driver lets you read Result record by record" is an API property; "end-to-end streaming with bounded memory and backpressure" is a **pipeline-wide property** that must be designed and verified.

## 2. Result, Record, Value: Which API Does What?

In the Neo4j Java Driver, `Result` represents Cypher rows awaiting consumption. Each `Record` is **one row**; each column is accessed via `Value`. A record may hold scalars, lists, maps, nodes, relationships, or paths.

Example query selecting only needed fields:

```cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN
    o.orderId AS orderId,
    o.createdAtMs AS createdAtMs,
    o.status AS status
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $limit;
```

Sequential consumption:

```java
Result result = tx.run(cypher, params);

while (result.hasNext()) {
    Record record = result.next();

    String id = record.get("orderId").asString();
    long timestamp = record.get("createdAtMs").asLong();
    String status = record.get("status").asString();

    // Map / process; never retain Records unboundedly.
}
```

This is a **snippet inside a transaction callback** where `tx`, `cypher`, and `params` are already defined; import `org.neo4j.driver.Result` and `org.neo4j.driver.Record` in real Java files. Crucially, the loop **consumes one record at a time**. However, if the loop keeps calling `records.add(record)`, the entire result set still ends up in application memory.

### Choosing APIs by Cardinality

| API | Behavior | When Appropriate |
| --- | --- | --- |
| `hasNext()/next()` | Consumes one record at a time | Multi-row results needing bounded processing |
| `single()` | Expects **exactly one** record | Lookup by unique key or single-row aggregate |
| `list()` / `list(mapper)` | Consumes and collects **all** remaining rows into a List | Queries with small `LIMIT` or known bounded output |
| `consume()` | Consumes remaining results and returns summary | No need to return rows; does not mean "skip running query" |
| `stream()` | Java Stream reading records from driver | Only within an active session/transaction scope; never unbounded `collect(toList())` |
| `keys()` | List of column names | Verifying aliases/mappers, not row data |

`list()` is **not bad** when a query returns at most 20 or 100 small records. It becomes dangerous without `LIMIT`, with millions of rows, when each record holds a huge path, or when called in a loop loading every page.

### Should `Record` Outlive the Transaction?

Return **immutable scalar DTOs** out of transactions. Never pass a `Result` or Java Stream still pulling records outside a callback after the transaction manager finishes or the session closes. Even though a materialized `Record` is a Java object, storing one million `Record` objects for later processing still defeats memory bounds and leaks Neo4j shapes up into the API layer.

## 3. Managing Driver, Session, and Transaction Lifecycles During Long Reads

A `Driver` is typically created once per database/cluster configuration, managing pools and routing. A `Session` is context for a **unit of work**; never share it across concurrent requests/threads. Using the sync API in Java Driver 5.x/6.x:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jDriverFactory {
    public static Driver open(String uri, String user, String password) {
        Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password)
        );
        try {
            driver.verifyConnectivity();
            return driver;
        } catch (RuntimeException ex) {
            driver.close();
            throw ex;
        }
    }
}
```

A service can inject a Spring-managed singleton `Driver` and open a `Session` per request or per page/job chunk:

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .withFetchSize(128)
            .build())) {

    var rows = session.executeRead(tx -> {
        var result = tx.run(
            "MATCH (o:Order {tenantId: $tenantId}) " +
            "RETURN o.orderId AS id LIMIT $limit",
            java.util.Map.of("tenantId", tenantId, "limit", 50)
        );
        var ids = new java.util.ArrayList<String>();

        while (result.hasNext()) {
            ids.add(result.next().get("id").asString());
        }
        return java.util.List.copyOf(ids);
    });
}
```

This snippet belongs **inside a class/method** providing `driver`, `database`, and `tenantId`. It returns at most 50 IDs, mapped **inside the callback**. `withFetchSize(128)` guides how the driver fetches result batches; it is **not** a total record limit or an absolute heap cap.

### What Not to Do

```java
// WRONG: returning a Result tied to an expired transaction/session.
public Result unsafeQuery() {
    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run("MATCH (n) RETURN n"));
    }
}
```

Life-cycle-wise, the transaction callback has ended, `Result` has not been fully consumed, and the session is closing. The driver may need to pull additional records from the server when the caller invokes `next()`; there is no safe streaming contract outside that scope. The query also scans the entire graph without tenant scoping or bounds.

**A transaction boundary must own the result-consumption lifecycle.** For list APIs, read one bounded page and close the session. For long exports, prefer multiple cursor-chained transactions/read pages over keeping one transaction open across millions of records and slow network I/O.

## 4. Fetch Size Is Neither LIMIT Nor System-Wide Backpressure

The Neo4j Driver uses a protocol pull/fetch mechanism configured via options such as `SessionConfig.withFetchSize(...)` in supporting versions. Suppose:

```text
Cypher query returns 1,000,000 rows
Fetch size configured: 128
Java code calls hasNext()/next()
```

The driver can request/receive record chunks matching the fetch size rather than buffering 1 million records in the JVM up front. However:

1. **Total query rows do not shrink**: to return only 50 rows, use `LIMIT 50` with an appropriate query shape.
2. **Each individual record can still be huge**: one long path with thousands of elements can outweigh 128 small DTOs.
3. **Server memory is not bounded by fetch size**: `Sort`, aggregation, or `collect` can still retain massive intermediate state.
4. **Tiny fetch sizes** increase round trips and overhead; huge fetch sizes increase client buffering.
5. **Concurrent queries** can simultaneously hold many in-flight batches and exceed heap expectations.
6. **Network/application buffering** downstream can still break end-to-end streaming goals.

Illustrative comparison:

| Fetch Size | Total Query Rows | Appropriate Conclusion |
| --- | ---: | --- |
| 32 | 1,000,000 | Driver pulls small batches, yet total result work stays huge |
| 128 | 1,000,000 | Balance must be measured against RTT, payload, and concurrency |
| 2,000 | 1,000,000 | Fewer fetch round trips, though each batch consumes more RAM |
| 128 + `LIMIT 50` | ≤ 50 | Total records bounded at the query layer |
| 128 + `collect(allPaths)` | Possibly one giant record | Fetch size cannot shrink the single giant value returned by server |

**There is no universally optimal fetch size.** Measure P95/P99, heap, GC pauses, row/record bytes, network RTT, pool waits, and server load; define concurrency and SLOs, then tune.

### Fetch Size When a Query Returns One Huge Record

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[:PLACED_BY]->(c)
RETURN collect(o) AS everyOrder;
```

Even with **one `Record`**, column `everyOrder` is a list holding every order. The driver still materializes that huge list value, and the server still collects it. **One record does not mean small memory usage.**

## 5. Query Shape: Avoid Materializing the Entire Graph in One Result

A query can explode data on the server before Java ever gets to "stream."

### 5.1. Return Scalars Instead of Nodes/Paths When Unneeded

**Good for an order list:**

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN
    o.orderId AS orderId,
    o.status AS status,
    o.createdAtMs AS createdAtMs
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT 50;
```

**Bad for the same API:**

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH p=(o:Order)-[:PLACED_BY]->(c)
RETURN collect(p) AS allPaths;
```

The second query can collect massive paths and return node/relationship properties the client does not need. For a graph projection fed from MongoDB or Cassandra, never turn Neo4j into a way to dump the entire read model into one Java object.

### 5.2. Variable-Length Paths Must Bound Hops and Relationship Types

```cypher
MATCH p=(start:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:FOLLOWS*1..3]->(other:Customer)
WHERE other.tenantId = $tenantId
RETURN p
LIMIT 50;
```

This bounds hops to 1–3 and output to 50 paths. Yet if a node has huge degree, potential paths grow rapidly; `LIMIT` **does not guarantee** the server touches only 50 paths or uses little memory. Intermediate nodes could also belong to other tenants if cross-tenant edges exist; enforce policies checking **the entire path**, not just endpoints.

If the use case only needs target node IDs, return `other.customerId` instead of `p`. If it needs path lengths, return scalar `length(p)` with an appropriate query. Evaluate start-node indexes, relationship cardinality, and timeouts.

### 5.3. Operators That Can Hurt Streaming Efficiency

| Cypher Pattern / Operator | Risk to Watch |
| --- | --- |
| `ORDER BY` over millions of rows | Sorting may buffer vast data before yielding a page |
| `DISTINCT` over large sets | Deduplication can require significant state |
| `collect(...)` | Aggregates many values into a single list |
| `count(...)` / aggregation | May scan large subgraphs before emitting one row |
| `UNWIND` from a huge list parameter | Client already allocates a huge list; server processes many rows |
| `MATCH p=(a)-[*]->(b)` | Combinatorial path explosion without bounds |
| Multiple 1:N `OPTIONAL MATCH` branches | Multiplies intermediate row cardinality on unguarded joins |
| `RETURN n` | Transfers all properties instead of whitelisted DTO fields |

Use `EXPLAIN` on queries and `PROFILE` in appropriate environments to inspect plans, rows, dbHits, and memory. `PROFILE` **executes the query**; never run it carelessly on production write/delete statements.

## 6. Bounded Result Pages: Java Reading Records into DTOs

For web APIs, the safe choice is usually returning a **small page**, such as 20–100 orders, instead of piping an unbounded stream directly into every client response.

Expected schema includes:

```cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

Reading one tenant-scoped page:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderPageReader {
    private final Driver driver;
    private final String database;

    public Neo4jOrderPageReader(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public List<OrderRow> firstPage(
            String authorizedTenant, int requestedLimit) {

        if (authorizedTenant == null || authorizedTenant.isBlank()) {
            throw new IllegalArgumentException("tenantId required");
        }
        int limit = Math.max(1, Math.min(requestedLimit, 100));

        SessionConfig config = SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .withFetchSize(128)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    "MATCH (o:Order {tenantId: $tenantId}) " +
                    "RETURN o.orderId AS orderId, " +
                    "o.createdAtMs AS createdAtMs, " +
                    "o.status AS status " +
                    "ORDER BY o.createdAtMs DESC, o.orderId ASC " +
                    "LIMIT $limit",
                    Map.of(
                        "tenantId", authorizedTenant,
                        "limit", limit
                    )
                );

                List<OrderRow> rows = new ArrayList<>(limit);
                while (result.hasNext()) {
                    Record row = result.next();
                    rows.add(new OrderRow(
                        row.get("orderId").asString(),
                        row.get("createdAtMs").asLong(),
                        row.get("status").asString()
                    ));
                }
                return List.copyOf(rows);
            });
        }
    }

    public record OrderRow(
        String orderId, long createdAtMs, String status
    ) {}
}
```

Key characteristics:

- `Result` is consumed completely **inside** the transaction callback and session scope.
- Results are mapped into `OrderRow` with just three scalar fields, returning no raw nodes/relationships.
- `LIMIT` is enforced at the server; `ArrayList` capacity is bounded by page size.
- `authorizedTenant` comes from backend authentication/authorization, never trusted directly from client input.
- `createdAtMs` is an **integer timestamp** agreed between source and graph; if stored as Neo4j `datetime`, adapt the mapper/type accordingly.
- Returning one page does not prove the query is fast; `ORDER BY` can still sort many orders without an appropriate index/plan.

**Never turn this into a multi-million-record export** by changing `LIMIT 100` to `LIMIT 10000000` or calling unbounded `list()`. If the API needs paging, add cursor/keyset pagination.

## 7. Pagination: SKIP/LIMIT vs. Keyset/Cursor

### 7.1. Why Is Large SKIP Not a Long-Term Solution?

An API might use:

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN o.orderId AS orderId
ORDER BY o.createdAtMs DESC, o.orderId ASC
SKIP $offset
LIMIT $limit;
```

At `offset=1_000_000`, the server may process and discard huge numbers of rows before returning 20. Moreover, if new orders arrive between requests, offset positions shift, causing duplicate or skipped records. `SKIP` suits shallow pages on small datasets, not stable cursors over large histories.

### 7.2. Keyset Pagination with a Unique Tie-Breaker

Use ordering `(createdAtMs DESC, orderId ASC)`. If the previous page ended at `(1700001000000, "O-017")`, the next page needs records coming **after** that tuple:

```cypher
MATCH (o:Order {tenantId: $tenantId})
WHERE
    o.createdAtMs < $lastCreatedAtMs
    OR (
        o.createdAtMs = $lastCreatedAtMs
        AND o.orderId > $lastOrderId
    )
RETURN
    o.orderId AS orderId,
    o.createdAtMs AS createdAtMs,
    o.status AS status
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $fetchLimit;
```

Because timestamps are descending, records with **smaller** timestamps follow the cursor; on equal timestamps, **larger** `orderId` values follow because `orderId` is ascending. Test this invariant carefully, especially on equal-timestamp boundaries.

**Correctness prerequisites:** `orderId` must be unique within the tenant with consistent collation/comparison semantics. If `createdAtMs` can be null or mutated after creation, adjust the model/cursor. If the query also filters by `status` or customer, bind the cursor to that exact filter; changing filters mid-pagination alters the result set.

### 7.3. Java Repository with Next Cursor and Lookahead

Complete example using **two fixed query shapes** so page one never mixes `$cursor IS NULL` checks into every request:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jKeysetOrders {
    private static final String FIRST =
        "MATCH (o:Order {tenantId: $tenantId}) " +
        "RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs, " +
        "o.status AS status " +
        "ORDER BY o.createdAtMs DESC, o.orderId ASC " +
        "LIMIT $fetchLimit";

    private static final String NEXT =
        "MATCH (o:Order {tenantId: $tenantId}) " +
        "WHERE o.createdAtMs < $lastCreatedAtMs " +
        "OR (o.createdAtMs = $lastCreatedAtMs " +
        "AND o.orderId > $lastOrderId) " +
        "RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs, " +
        "o.status AS status " +
        "ORDER BY o.createdAtMs DESC, o.orderId ASC " +
        "LIMIT $fetchLimit";

    private final Driver driver;
    private final String database;

    public Neo4jKeysetOrders(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public Page read(
            String authorizedTenant, Cursor after, int pageSize) {
        if (authorizedTenant == null || authorizedTenant.isBlank()) {
            throw new IllegalArgumentException("tenantId required");
        }
        int limit = Math.max(1, Math.min(pageSize, 100));
        int fetchLimit = limit + 1; // One lookahead row for hasMore.

        Map<String, Object> params = new HashMap<>();
        params.put("tenantId", authorizedTenant);
        params.put("fetchLimit", fetchLimit);

        if (after != null) {
            if (after.orderId() == null || after.orderId().isBlank()) {
                throw new IllegalArgumentException("Invalid cursor");
            }
            params.put("lastCreatedAtMs", after.createdAtMs());
            params.put("lastOrderId", after.orderId());
        }

        SessionConfig config = SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .withFetchSize(128)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    after == null ? FIRST : NEXT, params);

                List<OrderRow> rows = new ArrayList<>(fetchLimit);
                while (result.hasNext()) {
                    Record row = result.next();
                    rows.add(new OrderRow(
                        row.get("orderId").asString(),
                        row.get("createdAtMs").asLong(),
                        row.get("status").asString()
                    ));
                }

                boolean hasMore = rows.size() > limit;
                if (hasMore) {
                    rows.remove(rows.size() - 1); // Remove lookahead.
                }

                Cursor next = hasMore
                    ? new Cursor(rows.get(rows.size() - 1).createdAtMs(),
                                 rows.get(rows.size() - 1).orderId())
                    : null;

                return new Page(List.copyOf(rows), next);
            });
        }
    }

    public record Cursor(long createdAtMs, String orderId) {}
    public record OrderRow(
        String orderId, long createdAtMs, String status
    ) {}
    public record Page(List<OrderRow> items, Cursor nextCursor) {}
}
```

In this example, the query returns at most `pageSize+1` records, keeping Java allocations per read bounded. `Cursor` here is an **internal type**; when exposing cursors over HTTP, encrypt/sign them and bind them to tenant, filters, ordering, and expiration. Never let clients alter cursors to bypass permissions or cross queries.

**Note:** the example assumes all `Order` nodes have valid `orderId`, `createdAtMs`, `status` types and an immutable `orderId`. For legacy data missing fields, handle/reconcile mapping errors rather than silently skipping rows and reporting complete totals.

### 7.4. Keyset Pagination Does Not Automatically Create a Multi-Request Snapshot

Page 1 and page 2 are two read transactions at **two different points in time**. If an order has `createdAtMs` modified or is deleted, pages can miss or reorder items; newly inserted orders may not appear in earlier pages. When an export needs a "fixed dataset," enforce:

- A stable watermark/cutoff, e.g., reading only records created before `exportStartedAt` with immutable sort keys.
- Soft-delete/update policies during export.
- Deduplication by business key and checkpoints; possibly post-export audit/reconciliation.
- If a long-lived immutable snapshot is truly required, use dedicated snapshot/export architectures instead of holding one Neo4j transaction open for hours.

## 8. Pagination with High-Degree Graph Traversals

Suppose a customer has one million order relationships. Query:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $limit;
```

It returns few records to Java, yet the database may have to **traverse many relationships and sort** before picking top-N. A unique constraint on `Customer(tenantId,customerId)` locates the customer fast, **not automatically optimizing** sorting every order adjacent to a high-degree node.

Design options:

1. If customer order listing is a critical API, add an appropriate **access path / index / read model** (e.g., tenant+customer key and timestamp on `Order`) if business logic allows.
2. Start from indexed `Order` nodes rather than expanding all edges of a hot customer and sorting; test query shapes and plans.
3. Reserve graph traversals for genuine relationship queries with hop/type bounds.
4. Use time-bucketed summary models for massive historical relationships if suitable.
5. Benchmark worst-case high-degree customers, not just average customers.

A query starting from Order:

```cypher
MATCH (o:Order {
    tenantId: $tenantId,
    customerId: $customerId
})
WHERE o.createdAtMs < $cutoff
RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $limit;
```

This requires storing `Order.customerId` **as a derived property** with matching indexes/query shape; it is a denormalization trade-off to serve a critical read path. Never copy properties broadly without an update strategy and drift checks. Verify index usage via `EXPLAIN/PROFILE` rather than assuming the second query is always faster.

### Duplicate Relationships Inflate Record Counts

If an `Order` has two `PLACED_BY` relationships to the same `Customer`, a traversal query returns two rows for that single order. `LIMIT 20` then caps **20 traversal rows**, not necessarily 20 distinct orders. Fix data integrity at the source; `DISTINCT` can help display results yet adds dedup cost and does not replace domain invariants.

## 9. Streaming to HTTP or Exporting Files: Preserve Backpressure and Resource Limits

An `GET /orders/export` API may emit many records as NDJSON/CSV. There are three main strategies:

| Strategy | Best For | Risks |
| --- | --- | --- |
| **Bounded paginated responses** | Normal web APIs | Client must paginate; cursor semantics must be clear |
| **Streaming Record-by-Record in one transaction** | Short exports with fast, monitored sinks | Holds transaction open if client is slow; disconnect/side effects hard to handle |
| **Checkpointed paged export job** | Millions of records, easy retry/resume | Needs event IDs, watermarks, ordering, reconciliation, and checkpoint store |

For large volumes, paged jobs are usually easier to control:

```text
Export command (exportId, tenant, filter, watermark)
      |
      v
Read page 1 from Neo4j (<= 500 small DTOs)
      |
      v
Write page to sink with idempotent IDs
      |
      v
Ack sink, save checkpoint(cursor, exportId, page/offset)
      |
      v
Read next page ...
      |
      +-- Failure -> resume from durable checkpoint
                       with dedup/reconciliation
```

### Java Pseudocode for a Checkpointed Job

```java
Cursor cursor = checkpointStore.load(exportId);

while (true) {
    Page page = repository.readPage(
        authorizedTenant, exportWatermark, cursor, 500);

    if (page.items().isEmpty()) {
        checkpointStore.markCompleted(exportId);
        break;
    }

    // Sink must identify rows by exportId + businessId/version,
    // or support a resumable write protocol without duplication.
    sink.writeAndConfirm(exportId, page.items());

    // Save checkpoint after sink confirmation.
    checkpointStore.save(exportId, page.nextCursor());

    if (page.nextCursor() == null) {
        checkpointStore.markCompleted(exportId);
        break;
    }
    cursor = page.nextCursor();
}
```

This is **pseudocode** illustrating the protocol; `Cursor`, `Page`, `checkpointStore`, and `sink` are application abstractions, not built-in Java Driver classes. If the worker crashes **after writing to the sink but before saving the checkpoint**, that page may be written again. Hence you need an **idempotent sink**, stable object names/record IDs, or a chunk/commit protocol; checkpoint ordering alone does not give exactly-once across Neo4j and object storage.

### Why Not Send Emails or Kafka Messages Inside an executeRead Callback?

Managed transaction functions like `session.executeRead(tx -> ...)` can be re-invoked by the driver on eligible transient failures. If the callback simultaneously sends emails or writes to Kafka per record, a retry can **replay side effects**. Furthermore, if an HTTP client disconnects mid-transaction, the response is incomplete while the read transaction already ran partially and the sink already emitted partial items.

Safe approach: let the callback **only read and map one bounded page**, and pass the page to an idempotent sink only after the callback returns cleanly. If direct streaming is truly needed for latency/memory, explicitly design cancellation, retries, partial responses, and separation of side effects from transactions.

## 10. Reactive Streaming and Backpressure: Understand the Contract, Do Not Mix APIs

The Neo4j Java Driver provides sync, async, and reactive interfaces depending on driver version; Spring Data Neo4j may add reactive repository abstractions depending on starter/version. **Never** assume a method returning `Flux<Record>` automatically bounds memory: the source must honor downstream demand, the query must not materialize large state, and Java operators must not buffer everything.

```text
Reactive Neo4j record publisher
             |
             v
map(record -> DTO)
             |
             v
filter small/cheap
             |
             v
limitRate / bounded buffering / sink with demand
             |
             v
HTTP NDJSON or async export consumer
```

Common mistakes:

- `collectList()` or `buffer(Integer.MAX_VALUE)` over millions of records defeats streaming.
- High-concurrency `flatMap(...)` can trigger thousands of independent Neo4j queries (N+1), spiking connection pool pressure.
- `publishOn(...)`/schedulers do not speed up server reads; measure thread-switching overhead.
- Cancelling a subscription without properly closing/terminating the session/transaction can hold resources until timeout.
- Reactor backpressure **does not** bound intermediate rows built by a server-side `ORDER BY/collect`.
- Wrapping imperative `session.executeRead` with `Flux.fromIterable(result.list())` already loads all results into RAM **before** backpressure engages.

### Reactive Lifecycles Must Wrap the Subscription

A sound design ensures:

1. Opening the session when subscription begins, not when constructing the pipeline.
2. Query, records, and DTO mapping stay inside the corresponding session/transaction lifecycle.
3. On completion, error, or cancellation, closing/releasing the session and resources.
4. No inner sub-subscriptions inside mappers, and never sharing one session across independent subscriptions.
5. Bounding concurrency, request rates, overall timeouts, retry policies, and buffer sizes.
6. With retryable callbacks, placing no non-idempotent side effects inside the callback.

These design rules are syntax-independent. **Reactive API names** differ across driver/framework lines; when implementing, use your chosen dependency version and integration-test cancellation and resource cleanup rather than copying incompatible snippets.

### Async Does Not Automatically Mean Streaming

Async APIs can return `CompletionStage` or a result cursor depending on version. If a callback materializes all records into a list before completing the future, heap usage still scales with total data. Controlling **concurrent requests and materialization depth** matters more than simply renaming sync to async.

## 11. Timeouts, Cancellation, Retries, and "Partial Results Already Sent"

### 11.1. When an API Response Has Sent Only Part of Its Output

Example HTTP NDJSON:

```text
{"orderId":"O-1","status":"PAID"}
{"orderId":"O-2","status":"PAID"}
<connection closed before O-3>
```

The client received partial results. The server cannot "take back" two lines already transmitted. Therefore:

- Provide a **cursor/continuation token**, `exportId`, or sink offset to resume.
- Never promise "all or nothing" once HTTP streaming has started.
- Already-sent records may be re-processed on client retry; downstream consumers need deduplication for business actions.
- An error at line 50 must not look like a complete HTTP 200 response without a partial-response signal.
- For APIs needing simple semantics and strict contracts, bounded paginated responses are far easier to handle than long-lived HTTP streams.

### 11.2. Failures While Waiting on Result.next()

The driver can raise network/driver/client exceptions or query timeouts when fetching the next batch. Distinguish carefully:

| Situation | Valid Conclusion | Policy |
| --- | --- | --- |
| Read query yields no records | No matching data in scope, or query logic issue | Return empty page if query actually completed cleanly |
| Fetch of later page times out | Currently read page is **incomplete** | Never return a truncated page as success; retry page/checkpoint if safe |
| Query cancelled on client disconnect | Incomplete response; resources must close | Propagate cancel, close session, stop processing |
| Managed read callback retries | May re-read same set or fresher state | Callback has no side effects; use watermarks/cursors if needed |
| Database failover mid-export | Read stream interrupted or observation point shifts | Resume and reconcile by business ID/version |
| Write Cypher mistakenly sent on read path | Routing/permission/transaction mismatch | Separate read and write queries and APIs cleanly |

**Never** catch an exception inside `while(result.hasNext())` and return the partial list read so far when the API contract promises a complete page. On failure, discard and re-read the page; if writing to a sink, ensure re-reads are idempotent.

### 11.3. Managed Transaction Retries and Consistency Points

`executeRead` can retry the callback on errors the driver treats as temporary. If the first attempt read 100 records and wrote them externally, a retry can read and emit them again. Furthermore, the snapshot across attempts can differ as data updates. Therefore:

- Keep transaction callbacks strictly to reading/mapping a small page.
- Publish/acknowledge pages **only after** the callback returns cleanly.
- Use timestamps/watermarks or versions when consistent history is required.
- When an immutable snapshot spanning hours/days is needed, solve it via export/source architecture rather than a single long `Session`.

## 12. Memory Beyond Lists: DTOs, Maps, Caches, JSON, and Graph Objects

Several RAM issues come from structures developers do not call "a result list":

| Anti-pattern | Why It Consumes Memory | Fix |
| --- | --- | --- |
| `result.list()` without `LIMIT` | Buffers all records in JVM | Bounded pages, iterator inside transaction |
| `collect(n)` or `collect(p)` in Cypher | Server builds huge lists and returns giant column values | Return scalar rows, paginate |
| Caching `Node`/`Path` objects | Retains large properties and references | Cache tiny DTOs by key/version with eviction |
| `objectMapper.writeValueAsString(allRows)` | Builds one giant JSON string before sending | Bounded NDJSON/page streaming |
| Unbounded `Flux.collectList()` | Loads every item into RAM | Map per item; bounded buffers |
| `groupingBy(...)` over full export | Hash maps spanning every customer/tenant | Bounded grouping or aggregate in a dedicated store |
| `distinct()` over full history in Java | Set retains every ID | Fix data integrity, keyset paging, chunked dedup where viable |
| N+1 queries inside mappers | Each record spawns many new Results | Better query shape / bounded batch lookup |
| Failing to close sessions on error | Pools/resources leak | try-with-resources or reactive cleanup |
| 100 concurrent full-graph exports | Each holds batches, transactions, and buffers | Job queues, admission control, concurrency caps |

**Never store `Result` in a field** of a singleton service; it holds consumption state bound to a session/query. In mapper methods, avoid side effects or caching full object graphs assuming GC will reclaim them instantly.

### Worst-Case Memory Estimation

A review estimation rule of thumb:

```text
estimated_client_working_set ≈
    active_queries
    × (driver_prefetch_records × avg_record_bytes
       + application_buffer_records × avg_dto_bytes)
    + JSON/sink buffers + heap overhead

server_memory != client_memory
server_memory depends on query operators and workload
```

This is an **estimation formula**, not an exact driver guarantee. Records containing nested lists, paths, or very long strings can skew averages; test P95/P99 record sizes and worst-case scenarios.

## 13. Indexes, EXPLAIN, and PROFILE: Streaming Cannot Fix a Bad Query Plan

A query returning 20 records that scans millions of nodes/relationships will still be slow even if Java retains very little data. For business-key lookups, create tenant-scoped constraints if absent:

```cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;

CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

For time-ordered `Order` listings, a candidate index worth testing:

```cypher
CREATE INDEX order_tenant_created_id IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.createdAtMs, o.orderId);
```

Indexes are not magic: the query planner may still require sorts, filters, or traversals depending on predicates and Neo4j version. Run `EXPLAIN`/`PROFILE` and real benchmarks, and factor in write-time index maintenance costs.

Example:

```cypher
EXPLAIN
MATCH (o:Order {tenantId: $tenantId})
RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $limit;
```

Signals to inspect:

- **IndexSeek / NodeUniqueIndexSeek / NodeIndexScan** vs. `NodeByLabelScan`, `AllNodesScan`.
- Estimated vs. actual rows after `MATCH`, `Expand`, `Filter`, `Sort`.
- `dbHits`, memory/sort operators, and data transfer volume.
- High-degree node cardinality and intermediate relationship/path counts.
- Java P95/P99 latency, heap, GC, pool queueing, and fetch round trips.
- Returned row counts, average and max bytes/DTO, and export job concurrency.

`PROFILE` executes the query; use it only on read queries or isolated test environments when you do not want to touch data. Query plans vary by server version, data distribution, and index state, so re-verify after migrations and upgrades.

## 14. Resource Configuration and Observability in Java Services

An operational policy should define:

1. **Max page size**: e.g., 100 for interactive APIs; 500 for batch jobs if benchmarks justify it.
2. **Fetch size**: benchmark 64/128/512 on representative data instead of guessing one global value.
3. **Max concurrent reads/exports**: explicit queues and backpressure so HTTP requests cannot trigger unbounded full-graph scans.
4. **Query timeouts/deadlines**: short for APIs, boundedly longer for batches; never leave transactions open indefinitely.
5. **Session lifecycle**: try-with-resources, cleanup on error/cancel; close the driver cleanly on shutdown.
6. **Result size budgets**: cap rows, property projections, path hops, depth, and bytes/row.
7. **Retry policy**: retry only when safe, with jitter/deadlines and zero external side effects inside callbacks.
8. **Checkpoint/watermark**: mandatory for long exports alongside idempotent sinks and reconciliation.
9. **Tenant scope**: verify authorization before opening queries and on both ends of traversals where applicable.
10. **Monitoring**: track by query name, status, size bucket, and latency; never log PII or sensitive query parameters.

### Metrics and Logs

| Metric / Field | What It Tracks | Notes |
| --- | --- | --- |
| `neo4j_read_page_latency_seconds` | P50/P95/P99 page read latency | Label by query type, never `customerId` |
| `neo4j_records_consumed_total` | Records read per query shape | Do not confuse with business-meaningful records |
| `neo4j_active_sessions` / pool wait | Concurrency and connection contention | Grouped by normalized datasource/role |
| `neo4j_export_chunks_total` | Chunks confirmed at sink | Distinguish retries from commits |
| `neo4j_export_retry_total` | Retries by cause | Never mask failed/unknown as success |
| `neo4j_stream_cancel_total` | Client disconnects or job cancellations | Verify resource cleanup |
| `neo4j_result_mapping_errors_total` | Type mismatches / nulls / bad aliases | May indicate schema migration needed |
| `neo4j_graph_fanout_rows` | Rows before/after traversal | Helps spot abnormal node degrees |
| `jvm_gc_pause_seconds` / heap | Client memory pressure | Correlate with query latency |

Never put `tenantId`, `customerId`, `orderId`, or cursors into **high-cardinality metric labels**. In access-controlled structured logs, keep sanitized correlation/operation IDs, record counts, query fingerprints, and checkpoints; never log raw `Record.toString()` or properties containing PII.

## 15. Testing Streaming with Large Data, Failures, and Concurrency

Unit tests mapping one mocked `Record` do not prove streaming keeps RAM bounded. You need integration tests on the target Neo4j version with production-like distributions and memory/plan observability.

| Scenario | Test Setup | Oracle / Expected Observation |
| --- | --- | --- |
| 20-record page | ≥ 100 Orders in tenant | JVM retains list of at most 20 DTOs |
| Lookahead 21 | `pageSize=20`, 21 records exist | Returns 20 + `nextCursor`; page 2 does not repeat item 20 |
| Equal timestamps | Multiple Orders sharing `createdAtMs` | `orderId` breaks ties cleanly, no lost rows at page boundaries |
| Cross-tenant | Two tenants sharing `orderId` | Never returns another tenant's orders |
| Oversized page size | Caller sends 1,000,000 | Request capped per policy; never allocates million-item list |
| Unbounded list | Anti-pattern `result.list()` on large dataset | Test detects RAM spike; banned from production paths |
| Path fan-out | Node with thousands of edges / var-length path | Measure row count and dbHits; bound hops/types |
| Single huge record | `collect(allOrders)` | Detects high server/client RAM despite small fetch size |
| Small vs. large fetch size | 32, 128, 2,000 on identical query | Benchmark throughput, round trips, memory |
| Client aborts mid-stream | HTTP disconnect/cancel after 10 records | Session/transaction cleaned up; response not marked complete |
| Query fails mid-page | Drop network connection after partial fetch | Never return partial page as success |
| Export crash after sink | Sink writes chunk, worker dies before checkpoint | Resume avoids duplicates via idempotent sink |
| Export crash before sink | Worker dies right after reading page | Resume re-reads page without skipping records |
| Driver managed retry | Inject eligible transient error | No duplicate email/Kafka emission inside callback |
| Data changes while paging | Insert new Order between page 1 and page 2 | Documented cursor/watermark semantics hold |
| Missing/wrong record type | `createdAtMs` null or string | Mapper fails cleanly, never silently skips |
| Read model lag | Neo4j lags behind MongoDB | Freshness contract is not overpromised |
| Pool/concurrency | N parallel export jobs | Stays within heap/pool limits and SLOs |
| Graph read after failover | Authorized cluster test | Cursor/bookmark/retry/freshness behaves properly or reports unknown |

### A Reproducible Pagination Test

```text
Seed in Neo4j (tenant=T-1):
  (createdAtMs=300, orderId=O-1)
  (createdAtMs=300, orderId=O-2)
  (createdAtMs=300, orderId=O-3)
  (createdAtMs=200, orderId=O-4)
  (createdAtMs=100, orderId=O-5)

Request pageSize=2:
  page1 -> [O-1, O-2], nextCursor=(300,O-2)
  page2 -> [O-3, O-4], nextCursor=(200,O-4)
  page3 -> [O-5], nextCursor=null

Assert:
  5 unique order IDs, no duplicates/skips
  stable order createdAtMs DESC, orderId ASC
  each returned row belongs to tenant=T-1
```

Each page uses a query with `LIMIT 3` for lookahead. The test must verify tie-breaking and cursor pointers; if consistency across concurrent updates/deletes/inserts is required, add tests with watermarks/cursor versions and document what is not guaranteed.

### PASS / FAIL / INCONCLUSIVE Criteria

- **PASS:** Clear invariants verified (exact row counts, no tenant leaks, bounded heap in measured runs, retries do not multiply effects, clean resource release).
- **FAIL:** Unbounded memory growth, duplicates/skips violating contract, session leaks, unbounded queries, or unauthorized data.
- **INCONCLUSIVE:** Fault injection failed to simulate the target fault, insufficient evidence of whether the sink ACKed the chunk, or data changed mid-read in a test lacking watermarks.

Never run full-graph benchmarks or kill leaders on a shared production cluster. A single-node Neo4j container can test mapping/pagination/heap; verifying routing, bookmarks/causal reads, and failover requires the proper topology.

## 16. Exercise: Exporting a Large Customer–Order Graph Without Overflowing the Heap

A Java system has:

- MongoDB as the authoritative source for `Order` and outbox, Redis as cache, Cassandra storing partitioned history.
- Neo4j receiving projections containing `Customer`, `Order`, `Product`, `PLACED_BY`, and `CONTAINS`.
- Tenant `T-1` has 500,000 Orders; one huge customer has 150,000 Orders; each Order has multiple Product relationships.
- API `GET /customers/{id}/orders` returns the 20 latest orders with a next cursor.
- Job `exportOrders(exportId, tenantId)` exports all Order metadata for a tenant, must survive interruptions, and resume cleanly.
- Sometimes Neo4j projection lags MongoDB by several seconds; clients may drop connections mid-response.

**Tasks:**

1. Compare server/client memory of `RETURN collect(o)` vs. `RETURN o.orderId, o.status LIMIT 20`. Why does a small fetch size not fix `collect`?
2. Write Java using a singleton `Driver`, `SessionConfig.withFetchSize(...)`, `session.executeRead`, a `hasNext()/next()` loop, and small DTOs. Never return `Result` out of the callback.
3. Design keyset pagination on `createdAtMs DESC, orderId ASC`, with a lookahead row and a next cursor bound to tenant/filters.
4. For the customer with 150,000 relationships, test two query shapes: traversing from Customer vs. looking up from indexed Order. Use `EXPLAIN/PROFILE` to measure DB hits and sorts; never judge by returned DTO count alone.
5. Define `maxPageSize`, `maxConcurrentExports`, memory budget, query deadlines, maximum path length, and acceptable load limits.
6. Design paged/chunked exports with `exportId`, watermarks, cursors, an idempotent sink, and checkpoints. Analyze two crash points: after sink write before checkpoint, and after checkpoint before client ACK.
7. Evaluate Reactor `Flux` and backpressure: show why `collectList()`, unbounded `flatMap`, and opening sessions outside subscriptions defeat streaming.
8. Design handling when HTTP sends 10 lines then closes, or when the driver times out on the third fetch batch. Should the API outcome count as success?
9. Write tests for equal timestamps, multiple tenants, exact 20-item pages, null/wrong-type result mapping, client cancellation, chunk replay, and graph fan-out.
10. Explain why Neo4j streaming does not make MongoDB/Redis/Cassandra commit together, and how to determine the latest projection state via watermarks/event versions.

**Reference Guidance:**

- **Driver streaming** avoids holding the full `Result` in the JVM while reading record by record; **fetch size** tunes pull chunks rather than capping record totals or server-side aggregations.
- **Bounded queries/pages** anchor web APIs: tenant- and filter-scoped `MATCH/WHERE`, `ORDER BY` with tie-breakers, `LIMIT pageSize+1`, stable cursors, and mappers building only scalar DTOs.
- **Long exports** should run in checkpointed chunks with deduplicating sinks instead of multi-hour transactions; save checkpoints **after** sink confirmation and prepare for crash replays.
- **Reactive backpressure** must span the entire pipeline; `Flux` wrapping a giant `List` is not real streaming, and cancellation must release sessions/transactions.
- **Query plans** still matter: 1:N traversals, sorts, and `collect` can consume heavy server RAM before Java receives the first row; test against hot customers rather than averages alone.
- **Consistency** between the MongoDB source and Neo4j projection belongs to event propagation and reconciliation, not `SessionConfig.withFetchSize`.

**Key takeaway:** To avoid holding the entire graph in memory, control **every layer** from Cypher query shape, cardinality, traversals, and sorts through Bolt fetch size, Java `Result` consumption, DTO buffers, HTTP/sinks, and transaction lifecycles. `Result.hasNext()/next()` is insufficient if the query returns a giant `collect`; `LIMIT` is insufficient if the server must traverse the whole graph; `Flux` is insufficient if the pipeline calls `collectList()`. Sound design means **bounded read paths, stable cursors, clean resource release, checkpoint/idempotency, and verification through realistic benchmarks and fault tests**.
