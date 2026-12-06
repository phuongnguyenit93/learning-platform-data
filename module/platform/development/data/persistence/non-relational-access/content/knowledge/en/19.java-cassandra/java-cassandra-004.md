# Paged ResultSet Reading and Managing Pagination State

## 1. Reading Millions of Records Does Not Mean Loading Everything into Java Memory

Suppose a Java application serves the scan history of a shipment. Cassandra stores many `PICKED_UP`, `ARRIVED_AT_HUB`, `OUT_FOR_DELIVERY`, and `DELIVERED` events. Users want to view the 30 most recent events and then scroll further. A reconciliation batch, on the other hand, needs to iterate across many pages to process the entire history in batches.

If a developer calls `session.execute("SELECT ...")`, iterates the whole `ResultSet`, and `collect`s into a large `List`, the application may:

- Fetch multiple pages from Cassandra even when the screen only needs 30 rows.
- Hold too many Java objects on the heap.
- Trigger implicit next-page fetches as the loop crosses page boundaries.
- Increase connection hold time, causing timeouts or cluster pressure.
- Lack a safe way to hand off **pagination state** to the next HTTP request.

The lesson **"Paged ResultSet Reading and Managing Pagination State"**, in the **Java and Cassandra** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, addresses these questions. The module places Cassandra alongside MongoDB, Redis, and Neo4j when designing NoSQL access in Java; this lesson focuses on **Cassandra Java Driver 4.x** and pagination constraints tied to the wide-column model.

After this lesson, you will be able to:

1. Distinguish **driver-requested page size**, **actual returned page**, and **API item limit**.
2. Use synchronous `ResultSet` without accidentally loading the entire dataset.
3. Use `AsyncResultSet.currentPage()`, `hasMorePages()`, and `fetchNextPage()` to explicitly control page fetching.
4. Understand `PagingState` as the state to resume a query, not a page number or snapshot.
5. Return continuation tokens over an API with tenant binding, filter binding, expiration, and tamper protection.
6. Verify query design, partition keys, clustering order, consistency, timeouts, backpressure, and tombstones.
7. Write integration tests for empty/underfilled pages, data mutations between reads, invalid cursors, and mid-pagination errors.

**Key principle:** Cassandra pagination is **resuming a read along the query's state and data order**, not a constant-cost "jump to page N" like an in-memory array.

## 2. Sample Data Model: Design the Query Before Paginating

A shipping system stores event history per shipment:

```sql
CREATE TABLE shipment_events (
    tenant_id text,
    shipment_id text,
    event_time timestamp,
    event_id timeuuid,
    status_code text,
    location text,
    PRIMARY KEY ((tenant_id, shipment_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

Key meaning:

- **Partition key:** `(tenant_id, shipment_id)`. Events for one shipment belong to the same logical partition, creating a deterministic read path.
- **Clustering columns:** `event_time`, `event_id`. Data within the partition is ordered by the chosen clustering order.
- **`event_id`:** tie-breaker key when multiple events share the same timestamp; uniqueness must fit business requirements.
- **Remaining columns:** status/location for display; not arbitrary filter conditions across all partitions.

Example reading the recent history of a shipment:

```sql
SELECT event_time, event_id, status_code, location
FROM shipment_events
WHERE tenant_id = ?
  AND shipment_id = ?
  AND event_time >= ?
  AND event_time < ?;
```

This query specifies the full partition and bounds time along the clustering key. The Java driver can paginate results cleanly without scanning every shipment.

### 2.1. CQL Is Not Equivalent to SQL Offset Pagination

In relational databases, learners may be familiar with:

```sql
SELECT ...
ORDER BY event_time DESC
LIMIT 30 OFFSET 3000;
```

Standard Cassandra CQL **does not provide an equivalent deep OFFSET/skip** to jump directly to the 3,001st position in a result set. Running a broad `SELECT` and skipping 3,000 rows in Java still reads those rows; the cost is merely shifted from server/API to client.

Instead, the Cassandra driver uses a server-returned **paging state** to resume the query. If the application wants the next page, it must keep that continuation state or design a keyset/range query over clustering columns.

### 2.2. Beware of Oversized Partitions

A partition holding all events of a device over decades can grow too large. A paged query does not fix:

- Overly wide partitions spanning many SSTables.
- Scanning past old data and tombstones.
- Size skew across tenants/devices.
- Unbounded time queries causing unbounded load.

If a shipment/device accumulates a huge history, consider **bucketing** by day/month or another suitable business dimension, e.g. partition key `(tenant_id, shipment_id, event_month)`. Reading across buckets then requires an **application-level cursor** tracking the current bucket and the paging state inside that bucket. Do not introduce buckets solely for pagination: it changes the API, global ordering, and multi-partition reconciliation.

## 3. What Concepts Exist in Cassandra Paging?

Do not use the word "page" for everything without defining it.

| Concept | Meaning | What It Does Not Guarantee |
| --- | --- | --- |
| **Fetch/page size** | Desired rows per read round-trip from Cassandra, configured on the statement | Not exact row count per response; not a total limit |
| **Server result page** | A chunk of results sent by the server to the driver | Not by default a formatted HTTP page |
| **Synchronous `ResultSet`** | Iteration interface over results; can auto-fetch next pages | Does not hold all rows in RAM upfront; does not cap total rows Java iterates |
| **`AsyncResultSet`** | Result of **the current page**, with explicit call for the next page | Does not auto-pull subsequent pages unless the app calls `fetchNextPage` |
| **`PagingState`** | Query continuation state supplied by driver/server | Not a page number, not a snapshot, cannot change filters arbitrarily |
| **API page size** | Item count limit promised by the HTTP endpoint | May differ from fetch size / CQL LIMIT depending on design |
| **CQL `LIMIT n`** | Total row cap of one query per CQL semantics | Not a multi-HTTP-request pagination command |
| **Keyset cursor** | Clustering key values of the last seen row, used to query the next slice via CQL | Not identical to opaque Cassandra paging state or a snapshot |

### 3.1. Fetch Size Is a Hint, Not an "Exact N Rows" Contract

A statement with `setPageSize(50)` expresses the requested page size. However, the actual row count can be lower because:

- The result set ends before reaching 50 rows.
- Protocol and server page-byte limits are hit.
- Filters, tombstones, or deployment conditions make reading harder.
- Fewer rows remain in the partition.
- Driver/server configs or data change mid-query.

Therefore, an API must never assume "fewer than 50 rows means we hit the end". It must rely on the **has-more-pages flag** or driver-API evidence of exhaustion.

### 3.2. HTTP Limits Must Not Silently Turn into `ALLOW FILTERING`

Suppose a user asks for "50 most recent events across all shipments of all tenants". A query without partition identification that adds `LIMIT 50` and hopes Cassandra uses a generic index can become a very expensive or invalid read path.

**Design partition keys and read models for the access pattern.** Paging only governs data transfer; it does not make a query with the wrong partition key cheap.

## 4. Setting Up Java Driver 4.x: Session, Statement, and Prepared Query

The API examples below use the `com.datastax.oss.driver.api.*` packages common in Cassandra Java Driver 4.x. Some artifacts/namespaces or maintenance modes may vary across distributions and releases; in real projects, pin versions, verify APIs for your release, and run integration tests against a compatible cluster.

### 4.1. Keeping `CqlSession` as a Shared Resource

```java
import java.net.InetSocketAddress;

import com.datastax.oss.driver.api.core.CqlSession;

final class CassandraBootstrap {
    static void example() {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(
                new InetSocketAddress("127.0.0.1", 9042))
            .withLocalDatacenter("datacenter1")
            .withKeyspace("shipping")
            .build()) {

            // Query through repositories/adapters using session.
            System.out.println(session.getName());
        }
    }
}
```

This snippet is only suitable for test programs with matching contact point/DC/keyspace. In a long-running service, manage `CqlSession` at the application level and **reuse it**; never open/close a session per HTTP request. Connections, topology, policies, timeouts, and local datacenter must match the real deployment.

### 4.2. Preparing Parameterized Queries

```java
import java.time.Instant;

import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

final class ShipmentQueryFactory {
    private final PreparedStatement selectHistory;

    ShipmentQueryFactory(CqlSession session) {
        this.selectHistory = session.prepare("""
            SELECT event_time, event_id, status_code, location
            FROM shipment_events
            WHERE tenant_id = ?
              AND shipment_id = ?
              AND event_time >= ?
              AND event_time < ?
            """);
    }

    BoundStatement bind(
        String authenticatedTenantId,
        String shipmentId,
        Instant fromInclusive,
        Instant toExclusive,
        int pageSize
    ) {
        if (pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException(
                "pageSize must be within 1..200");
        }
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("invalid time range");
        }

        return selectHistory.bind(
                authenticatedTenantId,
                shipmentId,
                fromInclusive,
                toExclusive)
            .setPageSize(pageSize)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setIdempotent(true);
    }
}
```

Ensure `CqlSession` is imported in the actual file; the example is split into snippets to highlight responsibilities. Text blocks require Java 15+. `LOCAL_QUORUM` is an illustrative choice, not a universal default: consider R/W consistency, availability, replica count, and DC scope.

**Never concatenate** `tenantId`, `shipmentId`, or timestamps into CQL from HTTP requests. Parameter binding prevents syntax bugs and preserves data-type semantics; the tenant must come from an authenticated identity.

## 5. Synchronous `ResultSet`: It Can Fetch Subsequent Pages Implicitly

A common API call:

```java
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

ResultSet resultSet = session.execute(statement);

for (Row row : resultSet) {
    process(row);
}
```

An easily overlooked detail is that synchronous `ResultSet` performs **automatic paging** when the iterator needs more rows. This loop can fetch multiple pages until the entire result set is exhausted, not just the configured page size.

If an application service calls `resultSet.all()`, it can force the client to consume all remaining results and materialize them into a large list. Avoid `all()` for unbounded datasets or APIs that only need a single window.

### 5.1. Consuming Only Rows Already in the Current Page

The driver provides `getAvailableWithoutFetching()` to check how many rows are **already in the current page buffer without additional network fetches**. Example:

```java
import java.util.ArrayList;
import java.util.List;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

final class SyncPageReader {
    static List<String> currentBufferedStatuses(
        CqlSession session,
        BoundStatement statement
    ) {
        ResultSet rs = session.execute(statement);

        int available = rs.getAvailableWithoutFetching();
        List<String> statuses = new ArrayList<>(available);

        for (int i = 0; i < available; i++) {
            Row row = rs.one();
            if (row == null) {
                break;
            }
            statuses.add(row.getString("status_code"));
        }

        // Do not call rs.one() again if you only want the current page:
        // the next call can trigger fetching the next page.
        return statuses;
    }
}
```

This example shows how to avoid **unintended automatic fetches**. It does not return a cursor yet and reads only `status_code` for illustration. `getAvailableWithoutFetching()` reports rows currently buffered locally; capture it before the loop because calling `one()` consumes rows and decrements the counter.

Do not use `rs.isFullyFetched()` as a row counter or snapshot proof; it describes fetch status per the driver API, not whether the caller has viewed/processed every row.

### 5.2. Why Is Sync ResultSet Error-Prone in Controllers?

Suppose:

```java
ResultSet rs = session.execute(statement.setPageSize(50));

return StreamSupport.stream(
    rs.spliterator(), false
).map(this::toDto).limit(50).toList();
```

At a glance, it looks like it always reads just 50 rows. However, if the server returns a page with **fewer than 50 rows yet still has a paging state**, the stream pulls from the iterator again and triggers another fetch to reach 50. That is not always wrong, yet it can add unexpected latency. A controller wanting **strictly one Cassandra fetch** should control page boundaries explicitly rather than applying `limit(50)` in Java over the iterator.

If the service needs to combine multiple server pages to reach 50 DTOs, do so **deliberately**, with deadlines, a cap on pages fetched, and backpressure.

## 6. `AsyncResultSet`: Explicit Page Fetching

In Java Driver 4.x, `session.executeAsync(statement)` returns a `CompletionStage<AsyncResultSet>`. `AsyncResultSet` lets you inspect the current chunk via:

- `currentPage()`: rows belonging to the current page.
- `hasMorePages()`: whether further pages may exist.
- `fetchNextPage()`: requests the next page and returns `CompletionStage<AsyncResultSet>`.
- `getExecutionInfo()`: execution info for the page, including paging state per API version.

This fits HTTP endpoints that want to read a single server page and return a continuation token, or batches that want explicit control over **when** to fetch the next page.

### 6.1. Returning Exactly One Cassandra Page in Java

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

record ShipmentEventRow(
    Instant eventTime,
    UUID eventId,
    String status,
    String location
) {}

record DriverPage(
    List<ShipmentEventRow> rows,
    boolean hasMorePages
) {}

final class AsyncShipmentPageReader {
    private final CqlSession session;

    AsyncShipmentPageReader(CqlSession session) {
        this.session = session;
    }

    CompletionStage<DriverPage> readOne(
        BoundStatement statement
    ) {
        return session.executeAsync(statement)
            .thenApply(this::mapPage);
    }

    DriverPage mapPage(AsyncResultSet page) {
        List<ShipmentEventRow> rows = new ArrayList<>();

        // Only items in the current page;
        // does not auto-fetch subsequent pages.
        for (Row row : page.currentPage()) {
            rows.add(new ShipmentEventRow(
                row.getInstant("event_time"),
                row.getUuid("event_id"),
                row.getString("status_code"),
                row.getString("location")
            ));
        }

        return new DriverPage(
            List.copyOf(rows),
            page.hasMorePages()
        );
    }
}
```

This example separates **data mapping** from **continuation token handling**. `hasMorePages()` must be treated as the control signal; `rows.size() < pageSize` does not prove data is exhausted.

A `CompletionStage` does not make heavy CPU transformations free. The `thenApply` callback can run on a driver completion thread; do not run blocking I/O, send emails, issue other queries, or perform heavy CPU computation inside that callback. When heavy logic is needed, use a dedicated bounded executor.

### 6.2. Traversing Multiple Pages with Bounded Async Recursion

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

final class AsyncPageCounter {
    CompletionStage<Long> countTraversed(
        AsyncResultSet page,
        long soFar
    ) {
        long next = soFar;
        for (Row ignored : page.currentPage()) {
            next++;
        }

        if (!page.hasMorePages()) {
            return CompletableFuture.completedFuture(next);
        }

        final long accumulated = next;
        return page.fetchNextPage()
            .thenCompose(
                following -> countTraversed(
                    following, accumulated
                )
            );
    }
}
```

This snippet illustrates chaining across pages, not the best way to count records: **counting by fetching all pages is I/O-heavy**. In a real batch, enforce caps on rows, pages, deadlines, cancellation, backpressure, and checkpoints.

Do not arbitrarily call `CompletableFuture.join()` inside a Netty event-loop/reactive pipeline; blocking can stall threads. If the application uses synchronous Spring MVC, evaluate its thread model and end-to-end timeouts separately.

## 7. What Paging State Is and Is Not

In Cassandra's paging mechanism, server/driver use **paging state** to know where to resume when a query still has rows. It can be obtained from execution info according to the driver API and protocol capabilities.

```mermaid
sequenceDiagram
    participant UI as Client UI
    participant API as Java API
    participant C as Cassandra
    UI->>API: GET shipment history, limit 50
    API->>C: SELECT + pageSize 50
    C-->>API: Rows of page 1 + paging state
    API-->>UI: Rows + opaque nextCursor
    UI->>API: GET history with nextCursor
    API->>API: Validate tenant/filter/expiry/signature
    API->>C: Same SELECT/bind + paging state
    C-->>API: Page 2 + next paging state
    API-->>UI: Page 2 + nextCursor or null
```

**Paging state is NOT:**

- A page number 0, 1, 2 you are allowed to increment/decrement arbitrarily.
- An absolute offset to jump to any position.
- An immutable snapshot of the entire dataset while the UI browses multiple pages.
- A generic token reusable for a different CQL query, tenant, time range, or sort order.
- Proof that data has been durably committed across every failover.
- A value safe to expose directly in public if it can leak internals or be tampered with.

### 7.1. Reuse the Exact Same Query, Parameters, and Interpretation

To resume, preserve **the same query identity**: matching CQL or prepared statement, identical bound values, tenant scope, time bounds, appropriate consistency/read policy, and conditions affecting the result set.

Invalid examples:
- Page 1 reads `tenantId=A`, page 2 passes the cursor while switching to `tenantId=B`.
- Page 1 reads `2026-11-01..2026-11-30`, page 2 alters `from` or `to`.
- Page 1 reads `status=PAID`, page 2 changes filters arbitrarily.
- Starting with one shipment's partition key and reusing its state for another shipment.
- Decoding paging state bytes as a CQL key and modifying them to "skip pages".

A paging state from **the initial query** must remain tied to **the same read intent**. Driver 4.x provides a safe paging state capable of checking compatibility with the statement via the corresponding API; however, the application must still verify **authorization, tenant, filters, and cursor expiration** itself.

### 7.2. When Can a Paging State Become Unusable?

Real-world situations:
- Token was truncated, altered, or mis-encoded.
- Statement/query/parameters are no longer compatible.
- Driver/protocol or cluster version upgrades make the state incompatible per deployment.
- The database changes schema, routing, or topological constraints during an upgrade.
- The cursor was issued for an older schema/query version that a new endpoint no longer accepts.
- The token exceeded the application's TTL policy.

Do not assume **every** schema change breaks tokens, nor promise tokens survive every upgrade. The application must return an **invalid/expired cursor** error and let the client restart the query from the beginning per policy.

## 8. Extracting and Restoring Paging State in Java Driver 4.x

Across two HTTP requests, you cannot keep a `ResultSet` or `AsyncResultSet` in one instance's memory and expect the client to hit the same JVM. Serialize the **continuation state** via the driver API, then restore it on a **compatible statement**.

A pattern in Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.cql.PagingState;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

final class DriverPagingStateHelper {

    // Call after server returns page, before sending HTTP response.
    static String stateForNextPage(AsyncResultSet page) {
        if (!page.hasMorePages()) {
            return null;
        }

        // Safe state is bound to statement/query compatibility.
        PagingState state =
            page.getExecutionInfo().getSafePagingState();

        if (state == null) {
            throw new IllegalStateException(
                "Missing paging state for next page");
        }

        return state.toString(); // Driver textual encoding.
    }

    // Call only after the app has verified token,
    // tenant, filter, version, and expiration.
    static BoundStatement resume(
        BoundStatement original,
        String encodedDriverState
    ) {
        PagingState state =
            PagingState.fromString(encodedDriverState);

        return original.setPagingState(state);
    }
}
```

Things to verify in your exact driver version: return types and encoding/decoding of `getSafePagingState()`, `PagingState.fromString(...)`, and `setPagingState(...)`. Some other APIs return a **raw `ByteBuffer`**; prefer **safe paging state** where supported for statement compatibility checks. Never convert a raw `ByteBuffer` to a string with `toString()`, as that may not be a round-trip representation of the bytes.

**Important:** `PagingState.toString()` is not a signing or security encryption mechanism. It still needs an application **opaque cursor envelope** before hitting HTTP. Paging state data may contain internal information about the query and keys, depending on driver/protocol.

### 8.1. Where Does State Live with Sync `ResultSet`?

With synchronous `ResultSet`, `getExecutionInfo()` reflects the execution info of the current page per the API. If you let the iterator auto-fetch across multiple pages, do not extract paging state from the beginning and assume it still matches the first page.

For the "one HTTP request = one Cassandra page" use case, `AsyncResultSet` is usually easier to reason about: `currentPage()` and `getExecutionInfo()` both represent the current page, and the application knows exactly when `fetchNextPage()` is called.

Never call `all()` and then try to emit a cursor for "the page just displayed": by then the driver may have consumed the entire result set.

## 9. Designing the HTTP API Returning Pages and Tokens

A simple response:

```json
{
  "items": [
    {
      "eventTime": "2026-11-20T09:15:00Z",
      "eventId": "f8ad...-timeuuid",
      "status": "IN_TRANSIT",
      "location": "HUB-3"
    }
  ],
  "nextCursor": "opaque-signed-token",
  "hasMore": true
}
```

In a real API, `nextCursor` is a server-generated **opaque string**; clients must not decode, increment page numbers, or modify the token. `hasMore` should be derived from **driver paging state** rather than `items.size() == pageSize`.

Example:
- `GET /shipments/S-101/events?limit=50`: first page.
- `GET /shipments/S-101/events?limit=50&cursor=...`: next page.
- When results finish, `hasMore=false` and `nextCursor=null`.

**Do not promise `totalElements` or `totalPages`** without a dedicated counting system. Counting an entire partition or multi-year history just to render "Page 1 of 34,120" can be very expensive and unsuitable for an online API.

### 9.1. What Should an HTTP Cursor Envelope Contain?

Logical contents before protection (illustrative; do not send raw plaintext JSON if it contains sensitive info):

```json
{
  "v": 1,
  "purpose": "shipment-events-v1",
  "tenantScopeHash": "sha256-of-authenticated-scope",
  "shipmentId": "S-101",
  "queryHash": "sha256-of-canonical-query-and-bound-values",
  "pageSize": 50,
  "issuedAtEpochSec": 1795000000,
  "expiresAtEpochSec": 1795000900,
  "driverPagingState": "driver-text-encoding"
}
```

A token should:
- Carry a **version and purpose** to prevent cross-endpoint misuse.
- Be bound to the tenant/identity and filters.
- Bind or verify **page size**, ordering, query version, and consistency if they affect the contract.
- Have an expiration time and a token length limit.
- Be HMAC-signed or protected by an equivalent tamper-evident MAC with securely managed keys.
- Be **encrypted** if you do not want to expose paging state contents, partition names, scopes, or sensitive fields. **HMAC does not hide contents**.
- Never be logged in full to logs, metrics, or analytics.
- Support signing-key rotation; old tokens can expire cleanly.

For systems handling sensitive data, an alternative is a **stateful** cursor: the server stores paging state in a controlled store while the client holds only a random reference token. Evaluate TTL, HA, memory, eviction, and auth: if stored only in a Redis cache using `allkeys-lru`, tokens may be evicted prematurely.

### 9.2. Validating the Cursor Does Not Replace Per-Request Authorization

On each next-page call, the API must still:
1. Authenticate the user/tenant.
2. Verify read permission for `shipmentId` at the time of the new request.
3. Verify token integrity, expiration, purpose, and query hash.
4. Bind the exact confirmed CQL statement and parameter values.
5. Apply the paging state and choose appropriate consistency.
6. Return one page and the next token if more remain.

Never trust `tenantId` inside a cursor as a permanent access pass. When permissions are revoked, next-page requests must be denied even with a validly signed cursor.

## 10. Using Paging State Safely in an Application Service

An adapter can decouple application tokens from driver paging state:

```java
import java.time.Instant;
import java.util.List;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

record CursorContext(
    String tenantId,
    String shipmentId,
    Instant fromInclusive,
    Instant toExclusive,
    int pageSize
) {}

record VerifiedCursor(String driverPagingState) {}

interface CursorProtector {
    // Validates authenticated tenant, query hash, expiry,
    // format version and token authenticity.
    VerifiedCursor decode(
        String opaqueToken,
        CursorContext expected
    );

    // Applies signature and optional encryption.
    String encode(
        String driverPagingState,
        CursorContext context
    );
}

record ShipmentHistoryPage(
    List<ShipmentEventRow> items,
    String nextCursor
) {}

final class ShipmentHistoryPager {
    private final CqlSession session;
    private final ShipmentQueryFactory queryFactory;
    private final CursorProtector cursorProtector;
    private final AsyncShipmentPageReader rowReader;

    ShipmentHistoryPager(
        CqlSession session,
        ShipmentQueryFactory queryFactory,
        CursorProtector cursorProtector,
        AsyncShipmentPageReader rowReader
    ) {
        this.session = session;
        this.queryFactory = queryFactory;
        this.cursorProtector = cursorProtector;
        this.rowReader = rowReader;
    }

    CompletionStage<ShipmentHistoryPage> read(
        CursorContext context,
        String optionalCursor
    ) {
        BoundStatement statement = queryFactory.bind(
            context.tenantId(),
            context.shipmentId(),
            context.fromInclusive(),
            context.toExclusive(),
            context.pageSize()
        );

        if (optionalCursor != null) {
            VerifiedCursor verified = cursorProtector.decode(
                optionalCursor, context
            );

            statement = DriverPagingStateHelper.resume(
                statement, verified.driverPagingState()
            );
        }

        return session.executeAsync(statement)
            .thenApply(page -> {
                DriverPage mapped = rowReader.mapPage(page);

                String next = page.hasMorePages()
                    ? cursorProtector.encode(
                        DriverPagingStateHelper
                            .stateForNextPage(page),
                        context)
                    : null;

                return new ShipmentHistoryPage(
                    mapped.rows(), next
                );
            });
    }
}
```

This is a **component-wiring pattern**, not a complete application: `CursorProtector` must be implemented with secure signing/encryption, key management, and input validation; controllers must enforce authorization, deadlines, and response size limits. `rowReader.mapPage` iterates only the current page without calling `fetchNextPage`.

If the server returns an **empty page yet still has a next page**, a valid response can have `items=[]` and a non-null `nextCursor`. Clients must not treat an empty list as the end. Nor should repeated HTTP calls with the same token cause side effects; read queries must keep read-only semantics.

### 10.1. Avoid Holding Paging State in Static Variables / HTTP Sessions

Never do:

```java
static ResultSet lastResultSet;
static int lastPageNumber;
```

Multiple users, tenants, and Java replicas will collide on state. Requests can land on another instance; restarts lose objects; result sets hold resources and are not safe serializable cursors.

Prefer a verified continuation token or a stateful cursor store with clear scoping, TTL, HA, and cleanup policies.

### 10.2. Cursor Tokens Still Need Limits

To prevent abuse:
- Cap token length and JSON/pageSize/depth at the API gateway.
- Never issue tokens with infinite TTL.
- Never pass a raw caller-supplied `ByteBuffer` directly into `setPagingState` without validation.
- Never log full tokens, as they can let someone else resume queries.
- Reject tokens from old queries after tenant, sort/query version, or permissions change.
- Validate invalid-cursor error codes and return proper responses (e.g. HTTP 400/410 per contract), rather than meaningless 500s for tampered input.

## 11. Pagination Does Not Create an Immutable Snapshot

Paging state lets you resume reading a query; **it does not lock the entire dataset** across HTTP requests.

```text
Page 1 at t0:
  EVT-09 (09:09)
  EVT-08 (09:08)
  EVT-07 (09:07)

Between two requests:
  Writer inserts EVT-10 (09:10).
  An old event is deleted or expires via TTL.

Page 2 at t1:
  Cassandra resumes using page 1's paging state.
  Current dataset already differs from t0.
```

Depending on insertion/deletion positions, consistency, tombstones, and page fetch timing, clients can see results differing from a point-in-time snapshot at t0. Do not promise "every event appears exactly once" simply from using paging state.

### 11.1. Batches Need Dedicated Checkpoints and Idempotency

A reconciliation job processing events should:

- Attach a unique, stable `eventId` to each event.
- Choose a **high-water mark** or fixed time window when the scan set must be bounded.
- Process idempotently by `(tenantId, shipmentId, eventId)`.
- Save the checkpoint only after downstream effects are secured.
- Support replay/deduplication and recovery when paging state expires or becomes incompatible.

In particular, an event's `event_time` may differ from **ingestion time**. When data is backfilled with past timestamps, an event-time high-water mark does not by itself prove all events prior to t0 have been read.

### 11.2. TTL and Tombstones Can Cause Underfilled Pages

Cassandra uses tombstones for deletes/TTL in its storage model. A query hitting a partition with lots of deleted data may:

- Scan past many tombstones to find live rows.
- Return fewer rows than the page size.
- Increase CPU/I/O and latency, or even hit timeouts/warnings.
- Yield different results when TTL expires between fetches.

`LIMIT` or `setPageSize` cannot fix poor partition design or excessive tombstones. Review TTL, compaction, partition model, read patterns, and data bounds.

### 11.3. Consistency Level Does Not Create a Multi-Request Snapshot

`LOCAL_ONE` has specific latency/availability/freshness trade-offs, while `LOCAL_QUORUM` requires more replicas in the local DC. Neither **turns multiple pages into a snapshot**. If a use case needs read-your-writes, evaluate write/read CL, topology, and versioning/ordering, rather than just increasing page size.

## 12. Native Paging State vs. Keyset/Range Cursor

Two common strategies:

1. **Native paging state:** driver/server maintains continuation state for one query.
2. **Application keyset:** uses the last viewed clustering key to construct the next range query.

| Criterion | Paging State | Keyset by Clustering Key |
| --- | --- | --- |
| Contents | Opaque state generated by Cassandra/driver | Sort key values held by the application |
| Compatibility | Depends on statement/driver/protocol | Depends on schema, CQL, clustering order |
| Random page numbers | No | Not provided automatically |
| Resuming after invalid token | Usually needs reset or separate checkpoint | Can reconstruct query from last key if sufficient data exists |
| Security | Sign/bind; encrypt if sensitive | Still requires tamper protection and permission checks |
| Snapshot | No | No |
| Best-fit use case | "Load more" UI with the same query | Batch checkpoints along stable clustering keys |

### 12.1. Keyset Example Inside a Partition

For `shipment_events` clustered by `event_time DESC, event_id DESC`, first page:

```sql
SELECT event_time, event_id, status_code, location
FROM shipment_events
WHERE tenant_id = ?
  AND shipment_id = ?
LIMIT 30;
```

Seeking to the next page (verify **tuple comparison** rules for your Cassandra version and schema):

```sql
SELECT event_time, event_id, status_code, location
FROM shipment_events
WHERE tenant_id = ?
  AND shipment_id = ?
  AND (event_time, event_id) < (?, ?)
LIMIT 30;
```

The last two values are the clustering key of **the last row of the previous page**. With descending order, smaller keys come later. This tuple predicate only applies when columns are contiguous clustering columns and CQL/driver supports it; do not apply it to arbitrary fields.

If you only use `event_time < ?` and two events share the same timestamp, the next page can **skip** an unseen event at that timestamp. You must preserve the tie-breaker key `event_id` too.

### 12.2. Keyset Is Also Subject to Data Mutations

An event backfilled with a timestamp earlier than the boundary can show up on a later page; a new event with a later timestamp might be missed during traversal. Keyset is not an automatic solution for snapshots or exactly-once semantics.

## 13. Paginating Across Multiple Buckets or Partitions

If partitioned by month:

```sql
PRIMARY KEY (
    (tenant_id, shipment_id, event_month),
    event_time,
    event_id
)
```

Each month is a separate partition. The application cursor can hold:

```text
tenant scope: SHOP-A
shipment: S-101
time range: fixed
month: 2026-11
driver paging state: page N within 2026-11
schema/query version: v1
expiry: fixed timestamp
```

When November finishes, the app advances to October, builds a statement **for the October partition**, and initializes a fresh paging state. Never take November's paging state and apply it to October.

### 13.1. Total Ordering Across Multiple Partitions

If buckets cover non-overlapping time intervals and `event_time` strictly matches the bucket, you can traverse from newest month to oldest. However, if multiple partitions have overlapping event times, you must **merge** streams and buffer cursors/rows per partition.

A single paging state does not hold the state of the entire merge. Do not fire thousands of queries simultaneously without bounding concurrency, memory, deadlines, and partition count. For a tenant-wide timeline, consider a **tenant/time read model** rather than forcing multi-partition reads into one Cassandra pagination loop.

### 13.2. `IN` Is Not Free Global Sorting

Queries with multiple partition keys or `IN` carry specific semantics and costs. Do not assume they provide `ORDER BY event_time DESC` across all partitions like an RDBMS. When global ranking/traversal is required, design a table serving that query before choosing fetch size.

## 14. Choosing Page Size by Row Count, Bytes, and Tail Latency

| Illustrative Size | Benefit | Risk |
| --- | --- | --- |
| 20–50 rows | Suits UI and lightweight payloads | More round trips for long batches |
| 100–500 rows | Balances throughput and calls | Larger response bytes and latency |
| 1,000+ rows | Fewer round trips for small rows | Memory, tombstones, timeouts, coordinator load |
| Workload-tuned | Greater flexibility | Harder to test; requires clear cursor policy |

No single number fits every dataset; a row with a few scalar fields differs greatly from a row with large payloads.

### 14.1. Fetch Size vs. HTTP Limit

An HTTP endpoint with `limit=100` can adopt either contract:

- **One server page per response:** return fewer than 100 rows when the server page underfills, along with `nextCursor` if more exist.
- **Aggregate multiple server pages:** actively call `fetchNextPage()` to try filling 100 items, bounded by max pages/bytes/deadline.

These two contracts differ. Decide upfront rather than using `stream().limit(100)` and letting `ResultSet` silently fetch past your latency budget.

Limits to enforce together:
- Rows per page and maximum `limit`.
- Serialized response bytes.
- Maximum cell/row size per schema.
- Maximum server pages fetched per request.
- Deadlines, cancellation, and in-flight requests.
- Backpressure when downstream slows down.

### 14.2. Measure Real Workloads

Measure `p50/p95/p99` for first and follow-up pages, row/page distributions, bytes/page, coordinator CPU/disk/network, tombstone warnings, retries, heap/GC, concurrent requests, and total throughput. Never increase page size merely for "fewer round trips" if larger payloads worsen tail latency.

## 15. Batch Processing: Checkpoint After Effects, Never Fetch Unboundedly

A sound batch loop:

```text
cursor = load_verified_checkpoint()
while within_deadline_and_budget:
    page = read_one_cassandra_page(cursor)
    for event in page.rows:
        process_idempotently(event.eventId)
    commit_downstream_effect_and_checkpoint()
    cursor = page.nextCursor
    if cursor == null:
        finish
```

The biggest hazard:

```text
process page N at downstream
CRASH before checkpoint N
restart -> process page N again
```

Hence the consumer must be idempotent, or effects and checkpoints must share an appropriate atomic boundary. Cassandra paging state has no `XACK` or "ACK page" mechanism to guarantee exactly-once delivery into MongoDB/Redis/Neo4j.

### 15.1. Async Must Have Backpressure

A `CompletionStage` chain calling `fetchNextPage()` **after** processing the previous page provides natural backpressure. When reading many shipments in parallel, bound concurrency and in-flight requests rather than spawning a million futures and hoping the driver limits application memory.

Avoid `Thread.sleep` or CPU-heavy work inside driver completion callbacks. If downstream slows down, pause fetching, keep the checkpoint, and cap retries. Cassandra data TTL/retention must cover replay windows, or else transfer events requiring processing into a durable workflow.

### 15.2. Do Not Retain Every Page on the Heap

Each page should be transformed and released before fetching too many subsequent pages; never do:

```java
List<Row> everyRow = new ArrayList<>();
for (Row row : session.execute(statement)) {
    everyRow.add(row); // Unbounded memory for large histories.
}
```

An unboundedly growing `ArrayList` can trigger GC pressure/OOM even though driver paging bounds rows **transferred per round trip**. Driver paging does not manage the lifetime of lists accumulated by your code.

## 16. Mid-Pagination Errors and Bounded Retries

A `SELECT` is a read operation, easier to retry than writes with side effects. Still, **pages already delivered to the UI or processed downstream** must be tracked to avoid duplicates or premature termination.

| Situation | Conclusion | Recommended Action |
| --- | --- | --- |
| First page request times out | No valid page received yet | Retry same statement within deadline when safe |
| Page 1 succeeded, page 2 times out | Page 1 was already delivered/processed | Retry using page 1's token; do not increment page number |
| Read unavailable/failure | Cluster/replicas could not satisfy read | Classify error by CL/topology; do not return empty set |
| Paging state invalid/mismatch | Cannot resume reliably | Return invalid/expired cursor; allow restart |
| Schema/query version changed | Old token may be unusable | Versioning, compatibility policy, or reset |
| Tenant permission revoked | Old cursor no longer authorized | Reject request even if token signature is valid |
| TTL expired between two requests | Result set changed | Document live-read semantics; do not blame driver error |
| HTTP client cancels request | Running query may need cancellation | Limit useless follow-up fetches |
| Deadline expires mid-batch | Results not fully processed | Save checkpoint and resume via durable workflow |

### 16.1. Retry from a Verified Point

For UI, if page 2 fails while page 1's token remains valid, retry **that exact token**. Do not increment `page=3`, as Cassandra does not define continuation state as page numbers.

For batches, checkpoints are saved **after** a page finishes processing. On retry after a crash, some rows may be reprocessed; downstream consumers must deduplicate by `eventId`. If a token is no longer compatible, recover from the domain's last seen key if design and semantics permit.

### 16.2. Do Not Mask Cassandra Errors with Empty Responses

An anti-pattern:

```java
// Do not do this:
try {
    ResultSet rs = session.execute(statement);
    return rs.all();
} catch (Exception error) {
    return List.of(); // Timeout turned into "no history".
}
```

`List.of()` is valid **only when a read succeeds with zero rows**. CQL errors, permission failures, schema errors, server selection issues, timeouts, or decode errors must be classified and surfaced clearly. With `executeAsync`, errors propagate through a **failed `CompletionStage`**, so an outer `try/catch` around the call does not even catch async failures.

An API must never return `items=[]`, `nextCursor=null` when page 2 times out; the user would falsely conclude history ended.

### 16.3. End-to-End Deadlines Across HTTP and Driver

If the HTTP deadline is 2 seconds while driver read timeout is 5 seconds plus multiple retries, a query can keep running after the client has disconnected. Good design aligns deadlines, retry budgets, request timeouts, mapping/serialization time, and runtime cancellation.

A timed-out page can be retried, yet when thousands of requests time out simultaneously during failover, uncontrolled retries hammer a recovering cluster. Apply backoff/jitter, concurrency limits, monitoring, and honest error responses.

## 17. Spring Data Cassandra: Paging Abstractions Do Not Change CQL

Spring Data Cassandra provides repositories, `CassandraTemplate`, and query/page abstractions, yet ultimately relies on the Cassandra driver and CQL.

Some versions support `Slice` or paging requests backed by Cassandra paging state, such as `CassandraPageRequest` in compatible releases. Verify the exact Spring Data Cassandra release and BOM-managed driver before adopting them.

Distinguish:

- `Page<T>` implies total element counts, potentially requiring a count query.
- `Slice<T>` focuses on "is there a next page", typically fitting cursor paging.
- `Pageable` in many Spring Data modules suggests page numbers/offsets, whereas Cassandra **does not offer cheap random offsets** like relational databases.
- Do not take a Spring Data MongoDB `PageRequest.of(100,20)` example as proof you can equivalently jump to offset 2,000 in Cassandra.
- Repository abstractions do not fix a query missing a partition key or relying casually on `ALLOW FILTERING`.

### 17.1. A Driver-Independent Port

```java
import java.util.List;

record EventPageRequest(
    String shipmentId,
    int requestedSize,
    String opaqueCursor
) {}

record EventPageResponse(
    List<ShipmentEventRow> items,
    String nextCursor
) {}

interface ShipmentHistoryReader {
    EventPageResponse readPage(
        String authenticatedTenantId,
        EventPageRequest request
    );
}
```

The port expresses **page semantics**, without leaking `PagingState`, `BoundStatement`, or `CassandraPageRequest` into the domain. If switching between direct driver and Spring Data or upgrading the driver, the adapter preserves the same HTTP contract.

If non-blocking execution is desired, the port can return `CompletionStage<EventPageResponse>` or a suitable reactive type, provided the entire pipeline remains non-blocking with timeouts, cancellation, and backpressure.

## 18. Observing Paging in Production

| Metric | What to Monitor |
| --- | --- |
| `cassandra_page_requests_total` | Total page requests |
| `cassandra_first_page_latency_p95/p99` | First-page latency |
| `cassandra_followup_page_latency_p95/p99` | Follow-up page latency |
| `cassandra_rows_per_page` | Rows-per-page distribution and underfill |
| `cassandra_bytes_per_page` | Network payload and serialized response size |
| `cassandra_pages_per_http_request` | Is an API accidentally fetching multiple pages? |
| `cassandra_cursor_invalid_total` | Tokens failing integrity/expiry/query hash |
| `cassandra_read_timeouts_total` | Read timeouts by consistency/query class |
| `cassandra_read_failures_total` | Unavailable/failure/schema/driver errors |
| `cassandra_retry_attempts_total` | Retry storms and stability |
| `cassandra_tombstone_warnings_total` | Excessive tombstones, partition scans |
| `cassandra_batch_checkpoint_lag` | Batch backlog remaining |
| `cassandra_batch_replayed_rows_total` | Rows reprocessed during recovery |
| `cassandra_inflight_requests` | Backpressure and concurrent load |

Several of these metrics come from application instrumentation rather than out-of-the-box Java driver defaults. Never place raw paging state, access tokens, tenant IDs, or shipment IDs as metric labels, as doing so risks information leakage and cardinality explosions.

### 18.1. Diagnose Root Causes Before Increasing Page Size

- **First page fast, follow-up pages slow:** check partition size, tombstones, coordinator, and compaction.
- **Many pages return very few rows:** check TTL, tombstones, filtering, and byte limits.
- **HTTP returns 20 rows yet Cassandra reads thousands:** check for automatic fetching or post-materialization filtering.
- **Heap grows in batch jobs:** look for `all()`, `collectList()`, or lists retaining all rows/pages.
- **Invalid cursors spike after deploy:** check query/version changes, token signing-key rotation, and driver/protocol compatibility.
- **UI sees duplicates/omissions:** inspect sort keys, mutations between requests, token reuse, and confusion between paging state and snapshots.

## 19. Test Matrix for Correctness and Resilience

Run against a Cassandra test cluster matching your target version and schema; never trigger failover/tombstone storms in production.

| ID | Test Case | Expected Result |
| --- | --- | --- |
| C01 | Fewer results than `pageSize` and no next page | `hasMorePages=false`, null cursor |
| C02 | Results exceed one page | Resumes accurately via paging state |
| C03 | Server page underfills yet has state | Does not stop merely because `rows.size < pageSize` |
| C04 | Empty page yet still has state | Resumes or enforces explicit budget; does not falsely claim done |
| C05 | Sync `ResultSet` full iteration | Auto-fetches next pages per driver semantics |
| C06 | `getAvailableWithoutFetching` | Consumes only buffered rows when requested |
| C07 | Async `currentPage` | Does not auto-fetch next page before `fetchNextPage` |
| C08 | Two events sharing identical timestamp | Uses event ID tie-breaker; no lost event |
| C09 | Client alters one byte of cursor | Token rejected before reaching driver |
| C10 | Change tenant while keeping cursor | Rejected even if signature is valid |
| C11 | Change shipment/time range/pageSize | Query/scope mismatch rejected |
| C12 | Expired cursor | Clear error with reset guidance |
| C13 | Query/schema version changed | Controlled compatibility or clean rejection |
| C14 | Read timeout fetching page 2 | Does not claim entire dataset is empty |
| C15 | Retry page 2 with same token | Does not duplicate downstream effects |
| C16 | HTTP request cancelled | Driver does not continue fetching endlessly |
| C17 | Batch crashes after effects before checkpoint | Replay/deduplication succeeds |
| C18 | TTL expires between two fetches | Missing rows not treated as driver failure |
| C19 | Tombstone-heavy partition | Measure underfill, timeouts, and query latency |
| C20 | `LOCAL_ONE` vs. `LOCAL_QUORUM` | Observe freshness/latency trade-offs |
| C21 | Cluster failover/unavailable | Proper routing, retry budget, and cursor policy |
| C22 | Scan across months/buckets | Switching buckets does not reuse old paging state |
| C23 | Merge multiple partitions | Global ordering holds or unsupported query rejected |
| C24 | Page size 0, negative, or above cap | Validation rejects before CQL |
| C25 | `ResultSet.all()` on very large set | Regression test guards memory/latency |
| C26 | Query missing full partition key | Does not use `ALLOW FILTERING` as a shortcut |
| C27 | Rotate cursor signing keys | Old tokens handled per rotation policy |
| C28 | Downstream slower than Cassandra | Concurrency cap, backpressure, and checkpoints hold |

### 19.1. Dataset with Duplicate Timestamps

```text
Partition (SHOP-A, S-101):
  2026-11-20T09:05:00Z EVT-005 DELIVERED
  2026-11-20T09:04:00Z EVT-004 OUT_FOR_DELIVERY
  2026-11-20T09:04:00Z EVT-003 AT_HUB
  2026-11-20T09:02:00Z EVT-002 ARRIVED
  2026-11-20T09:00:00Z EVT-001 PICKED_UP

pageSize = 2
  Page 1: EVT-005, EVT-004
  Page 2: EVT-003, EVT-002
  Page 3: EVT-001
```

The IDs in this illustration are human-readable labels; in actual CQL, the `event_id timeuuid` column needs valid `timeuuid` values and clustering order is tested against them. If keyset stores only `event_time=09:04` and queries `event_time < 09:04`, EVT-003 is lost. Native paging or keyset over the full clustering pair avoids that bug.

### 19.2. Integration Tests vs. Mocks

Mocking `AsyncResultSet.currentPage()` helps test mapping, yet fails to prove:
- Real paging state round-trips through the driver.
- Queries resume with identical parameters.
- Server pages underfill under TTL/tombstones.
- Cluster failover and consistency behavior.
- Tuple queries match valid CQL syntax for the deployed schema.
- HTTP cursors work across multiple Java service replicas.

Test correctness on a real test-environment cluster; performance tests need data representative of large partitions and tombstone-heavy workloads.

## 20. Hands-On Exercise: Paginating Scan History and Reconciliation Batches

A system stores `shipment_events` in Cassandra with two consumers:

1. **Tracking UI:** view the 30 latest events, scroll forward, tenant auth, and payload bounds.
2. **Reconciliation batch:** scan across multiple months, update Neo4j projections, and resume after crashes without duplicating effects.

**Tasks:**

1. Write `CREATE TABLE` with partition/clustering keys and explain read order.
2. Write prepared CQL querying by tenant, shipment, and from/to; do not casually use `ALLOW FILTERING`.
3. Demonstrate synchronous `ResultSet` and `getAvailableWithoutFetching` so it never auto-fetches past one page.
4. Demonstrate `AsyncResultSet.currentPage()`, `hasMorePages()`, and `fetchNextPage()`.
5. Design an opaque cursor with version, query hash, tenant scope, expiry, paging state, and HMAC/encryption where needed.
6. Explain why Cassandra has no free page 500; compare keyset vs. paging state.
7. Seed two events with identical timestamps and verify the cursor misses neither.
8. Handle a page with fewer rows than fetch size while `hasMorePages=true`.
9. Design batch checkpointing and idempotency when crashing after writing Neo4j but before saving the checkpoint.
10. Design a cursor spanning multiple monthly buckets; how should overlapping partitions be merged?
11. Choose page size/CL considering p95/p99, payloads, replica availability, tombstones, and RYW.
12. Write at least 10 test cases covering invalid cursors, ACL/tenant checks, TTL, failover, schema upgrades, empty pages, and page-2 timeouts.

**Passing criteria:** distinguish **Cassandra-returned pages**, **API limits**, **continuation state**, and **business invariants**. Never expose raw paging state or assume multi-page reads form a snapshot.

## 21. Cassandra Paging API Implementation Checklist

1. Query binds the full **partition key**, with clustering ranges/order serving the business need.
2. Partitions do not grow unboundedly; evaluate bucketing, tombstones, and compaction.
3. Never assume **OFFSET**, random page numbers, or free total counts.
4. Understand sync `ResultSet` iterators can auto-fetch; avoid `all()` on large sets.
5. Use `AsyncResultSet` to control `currentPage/fetchNextPage` explicitly.
6. Distinguish hint `pageSize` from actual returned rows and HTTP limits.
7. Return `nextCursor` based on paging state, not `rows < limit`.
8. Use the safe paging state API for your driver release; never mutate raw bytes.
9. Protect tokens with signatures, tenant/filter binding, expiration, and encryption when sensitive.
10. Enforce authorization **on every request**; never treat a cursor as authorization.
11. Include a tie-breaker clustering key when timestamps can collide.
12. Document consistency and the fact that multi-page reads are **not a snapshot**.
13. Bound retries; never turn timeouts into empty pages.
14. Batches maintain checkpoints, replay/dedup, and clear downstream boundaries.
15. Bound page bytes, heap, concurrency, deadlines, and backpressure.
16. Run integration tests against a Cassandra test cluster, not just mocks.
17. Monitor page latency, underfill, tombstones, invalid cursors, and batch lag.
18. Verify Java Driver, Spring Data Cassandra, and server/protocol versions.
19. Invalid/expired cursors return clear errors and a restart path.
20. Never use pagination as a substitute for **query-driven data modeling**.

### 21.1. Version-Specific Reference Documentation

- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/): CQL, partition/clustering, consistency, and operations.
- [Cassandra Java Driver 4.x paging guide](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/): synchronous/async paging and paging state.
- [Cassandra Java Driver 4.x API](https://docs.datastax.com/en/drivers/java/4.17/): `ResultSet`, `AsyncResultSet`, `ExecutionInfo`, `PagingState`, and statements.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): repositories/templates/paging per release.

Documentation and driver stewardship can change across distributions. Check the documentation **for your exact release** and test on a compatible cluster; never copy code from another version without verifying the actual API.

**Conclusion:** Cassandra's synchronous `ResultSet` can **automatically fetch subsequent pages as the Java iterator consumes data**, whereas `AsyncResultSet` provides **explicit control over page boundaries**. `PagingState` resumes the same query rather than acting as a page number or snapshot, and must be protected when exposed over HTTP. Good design starts with **partition/clustering keys matching the read pattern**, then determines fetch size, consistency, cursor policy, and backpressure so Java does not hold unbounded heap and batches can recover without duplicating effects.
