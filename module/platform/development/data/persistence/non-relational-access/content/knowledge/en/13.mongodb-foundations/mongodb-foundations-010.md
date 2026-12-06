# Cursor Management, Resources, and Mid-Read Failures

A Java API needs to read the 50 newest orders from MongoDB. During testing, the list arrives in one call. Once data grows to millions of documents, a query may span multiple network **batches**. If the client stops early midway through a page, a network failure strikes during **`getMore`**, or a consumer processes slowly, the **cursor** can hold server resources open and the application may have already processed partial data before failing.

The problem goes beyond "did the query use the right filter?" A reliable system must also answer **who owns the cursor**, **when it closes**, **how batches are fetched**, **how memory and time are bounded**, **how empty results differ from failures**, and **how to recover safely after reading partial results**.

This lesson belongs to the **MongoDB Foundations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, within the curriculum on accessing document, key-value, wide-column, and graph NoSQL stores from Java. While focusing on the MongoDB Java Driver, principles around resource lifecycles, query bounds, consistency, retries, and idempotency apply broadly across Redis, Cassandra, and Neo4j, even though each engine's cursor API differs.

After this lesson, you will be able to:

- Distinguish **MongoIterable**, **FindIterable**, **MongoCursor**, result batches, and server-side cursors.
- Iterate documents inside **try-with-resources**, closing cursors even on errors or early exits without closing `MongoClient` per request.
- Explain the distinct roles of **limit**, **batchSize**, **projection**, **maxTime**, and application deadlines.
- Handle failures during **cursor initialization**, **hasNext/next** calls, and **`getMore`** batch fetches.
- Design pagination and checkpoints to resume work after failures without dangerous duplicate processing.
- Identify differences among **tailable cursors**, **change streams**, reactive APIs, sessions, and transactions.

## 1. MongoDB Streams Results in Batches, Not Necessarily All at Once

With the synchronous MongoDB Java Driver, queries typically begin with **`MongoCollection.find(...)`**, returning a **`FindIterable`** describing how to fetch data before consuming results via **`iterator()`**, **`first()`**, or other terminal operations.

For large result sets, MongoDB's protocol typically works conceptually as follows:

1. The driver sends a **`find`** command to the server with filter and options.
2. The server returns **`firstBatch`** and, if more results remain, a **`cursor ID`**.
3. Java reads documents from the local batch.
4. When the current batch runs out and a server cursor remains open, the driver sends **`getMore`** for the next batch.
5. When iteration finishes, the cursor closes or is killed, releasing resources per server/driver rules.

~~~mermaid
sequenceDiagram
    participant J as Java Service
    participant D as MongoDB Driver
    participant S as MongoDB Server
    J->>D: collection.find(filter).batchSize(20)
    Note over J,D: Only builds FindIterable configuration
    J->>D: iterator()
    D->>S: find + options
    S-->>D: firstBatch + cursorId if more data remains
    D-->>J: MongoCursor
    J->>D: hasNext() / next()
    D-->>J: Document from current batch
    J->>D: hasNext() when batch exhausted
    D->>S: getMore(cursorId)
    S-->>D: nextBatch / error
    D-->>J: Document / exception
    J->>D: close()
    D->>S: killCursors if needed and possible
~~~

This diagram illustrates the typical flow—not that every **`hasNext()`** triggers a network call. When buffered documents remain locally, the driver returns them immediately; otherwise **`hasNext()`** may block on **`getMore`**, hit a network timeout, or receive a server error.

### Objects to Distinguish

| Object | Role | Appropriate Lifecycle |
|---|---|---|
| **MongoClient** | Manages connections, pools, topology, codecs, and driver config | Shared for application lifetime; close on shutdown |
| **MongoDatabase** | Handle to a database | Reusable; not a per-request borrowed connection |
| **MongoCollection** | Handle to a collection | Injectable/reusable; configured per requirement |
| **FindIterable / MongoIterable** | Describes the query and fetch options | Lives within the query-construction/consumption scope |
| **MongoCursor** | Result iterator possibly bound to a server cursor and batches | **Close after use**, especially when stopping before exhaustion |
| **ClientSession** | Session context, optionally holding a transaction | Closed per unit of work; never shared carelessly across threads |

**`FindIterable` is not an in-memory `List` of results.** In the snippet below, `iterable` does not hold a million documents yet:

~~~java
import com.mongodb.client.FindIterable;
import org.bson.Document;

FindIterable<Document> iterable =
    orders.find(new Document("tenantId", "tenant-01"));

// Creating the iterable does not fetch all data.
// A terminal operation like iterator() or first() is required.
~~~

Opening the cursor is typically when the query executes and fetches the first batch; subsequent batches load during iteration. Never assume constructing a `FindIterable` materializes a full snapshot in the JVM.

## 2. Standard Java Pattern: Open, Consume, and Close Cursor in One Scope

Suppose the `orders` collection stores String `_id`, `tenantId`, `createdAt` (BSON Date), and `status`. To retrieve at most the 50 newest orders for a tenant:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;

public final class OrderReader {
    private final MongoCollection<Document> orders;

    public OrderReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public record OrderView(
        String id, Instant createdAt, String status
    ) {}

    public List<OrderView> recent(String tenantId) {
        List<OrderView> result = new ArrayList<>(50);

        try (MongoCursor<Document> cursor = orders
                .find(eq("tenantId", tenantId))
                .projection(fields(include("_id", "createdAt", "status")))
                .sort(descending("createdAt", "_id"))
                .limit(50)
                .batchSize(20)
                .maxTime(2, TimeUnit.SECONDS)
                .iterator()) {

            while (cursor.hasNext()) {
                Document doc = cursor.next();
                result.add(new OrderView(
                    doc.getString("_id"),
                    doc.getDate("createdAt").toInstant(),
                    doc.getString("status")
                ));
            }
        }

        return result;
    }
}
~~~

**Guarantees and assumptions of this pattern:**

- **try-with-resources** invokes **`close()`** even if **`hasNext()`**, **`next()`**, document mapping, or loop logic throws an exception.
- **`limit(50)`** caps total returned documents; **`batchSize(20)`** hints per-batch size and does not replace `limit`.
- **projection** fetches only needed fields, reducing network bytes and Java memory usage.
- **`sort(descending("createdAt", "_id"))`** guarantees deterministic ordering when orders share timestamps, assuming `_id` values are comparable under a consistent BSON type and stably assigned.
- **`maxTime(...)`** sends a server execution time limit per driver/server support; it does not replace overall HTTP request deadlines or network timeouts.
- This snippet assumes `createdAt` is a valid BSON Date, `status` is non-null, and `_id` is a String. For heterogeneous schemas, adapters must validate types/nulls and raise explicit mapping errors.
- Buffering at most 50 objects fits small paginated APIs; never **load unbounded results into a `List`** for million-row reports.

Notice this code never opens a `MongoClient` or raw socket inside `recent`. The adapter receives an application-managed `MongoCollection` handle; only the cursor is scoped to the query.

## 3. Why Close Cursors Even Though the Server Has Timeouts?

Server cursors hold iteration state and resources for future `getMore` calls. The driver also retains local state, implicit sessions, or references. If your code stops at the 3rd element of a query matching millions of documents, **the cursor can remain open**.

Example stopping as soon as a matching element is found:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

Document selected = null;
try (MongoCursor<Document> cursor = orders
        .find(new Document("tenantId", "tenant-01"))
        .batchSize(100)
        .iterator()) {

    while (cursor.hasNext()) {
        Document doc = cursor.next();
        if ("PRIORITY".equals(doc.getString("type"))) {
            selected = doc;
            break; // Exits early, yet try-with-resources still closes the cursor.
        }
    }
}
~~~

When you only need the first matching document, **putting the condition in the filter and calling `first()`** is far better than scanning in Java. Still, this example shows that **`break`** does not skip closing when wrapped in try-with-resources.

### Lifecycle Pitfalls

| Usage Pattern | Problem | Better Practice |
|---|---|---|
| Creating a cursor and returning the raw cursor from a method without clear ownership | Caller may forget to close; session or resources end mid-read | Consume inside clear scope or return an abstraction with explicit close/cancel contract |
| Iterating a cursor and returning/breaking early without finally/try-with-resources | Leaves server cursor open until idle expiration | Wrap **`MongoCursor`** in try-with-resources |
| Creating **`MongoClient`** per page and closing right after creating iterable | Wastes connections and can close client before consumption | Long-lived client, short-lived cursor |
| Setting **`noCursorTimeout(true)`** to hide leaks | Masks leaks and holds cursors open even longer | Close cursors, paginate, and keep work units short |
| Sharing one cursor across multiple threads | Cursor iteration is not thread-safe | One consumer owns the cursor; parallelize via disjoint partitions/queries |
| Draining all documents via **`into(new ArrayList<>())`** with no limit | Can exhaust JVM heap | Bounded limits, projections, streaming/batching |

Standard server cursors eventually expire after idle timeouts (typically measured in minutes depending on server config). **Never rely on server idle timeouts as resource management.** Moreover, **`noCursorTimeout`** does not eliminate all termination conditions: server sessions, idle sessions, failovers, or network drops can still invalidate the cursor.

**`close()` is best-effort cleanup.** If a server cursor remains, the driver sends **`killCursors`** or cleans up per driver mechanics; if the network is already down, the server may not receive cleanup immediately. This reinforces keeping reads short, closing promptly, and bounding execution time.

## 4. `limit`, `batchSize`, `projection`, and Timeouts Control Different Things

A classic mistake is calling **`batchSize(20)`** assuming MongoDB will return at most 20 documents total. Incorrect: after the first batch, Java sends repeated **`getMore`** commands and reads every matching document.

| Option or Technique | Controls | Does NOT Guarantee |
|---|---|---|
| **`limit(n)`** | Maximum documents returned by a standard query | Server filter/sort work is always cheap |
| **`batchSize(n)`** | Target document count per batch from server | Total results capped at `n`; exact `n` items per batch |
| **`projection`** | Fields sent back to Java | Query avoids scanning indexes/documents or CPU work |
| **`sort`** | Field ordering of results | Cheap sorting without indexes; deterministic order if sort fields tie |
| **`maxTime(...)`** | Server-side operation time limit where supported | Total HTTP request deadline, pool wait, or Java processing time |
| **Client/socket timeout** | Driver/client wait bounds for network I/O | Server definitely aborted the query when Java timed out |
| **API deadline** | Overall business unit budget | Automatic interruption of blocking calls without cooperative cancellation |

An actual batch can hold fewer documents than requested due to BSON message size limits or execution constraints. Therefore **`batchSize(100)`** does not guarantee every **`getMore`** returns exactly 100 documents.

### 4.1. Small `LIMIT` Can Still Be Slow

Example:

~~~javascript
db.orders.find({tenantId: "tenant-01"})
  .sort({createdAt: -1, _id: -1})
  .limit(50)
~~~

Without an index covering both the filter and sort, the server may scan and sort massive amounts of data before emitting 50 documents. A compound index to consider:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1
});
~~~

This is a **directional example**, not universally optimal for every schema. Use **`explain()`** to inspect keys/documents examined, sort stages, data distribution, and latency under real load. Indexes also consume disk/RAM and add write overhead.

### 4.2. Why Not Pick Huge Batch Sizes?

Larger batches cut round trips yet raise memory usage, single-response transfer size, and time-to-first-batch. Smaller batches lower memory pressure and suit slow consumers, at the cost of extra **`getMore`** round trips. No single batch size fits all workloads.

Compare documents of a few hundred bytes versus documents carrying multi-megabyte arrays. Alongside **document count**, watch **bytes per batch**, heap pressure, p95/p99 latency, network throughput, and open cursor count. With wide documents, projections often yield far bigger gains than tweaking `batchSize`.

## 5. Failures Can Happen Mid-Stream: Partial Reads Do Not Equal Success

Imagine a query expected to return 1,000 documents:

~~~text
find -> firstBatch 100 documents             : succeeds
Java processes documents #1 to #100          : succeeds
getMore -> nextBatch 100 documents           : succeeds
Java processes documents #101 to #173        : succeeds
next getMore or batch processing             : network / server / mapping error
Business outcome                             : only partially processed
~~~

Failures can occur at multiple stages:

- Calling **`iterator()`**, when the driver runs `find` and fetches the first batch.
- Calling **`hasNext()`** when it triggers **`getMore`** and waits on the server.
- Calling **`next()`** when consuming data or decoding BSON.
- Mapping **`Document`** to records/domain objects inside the adapter.
- Processing each document against downstream APIs or external stores.
- Closing the cursor or ending a session/transaction.

**Never treat a mid-stream `getMore` failure as "the query returned fewer documents" and return HTTP 200 without signaling incompleteness.** If an API promises a complete page, any failure before completing the page must report page failure.

~~~mermaid
flowchart TD
    A["Open cursor"] --> B{"First batch succeeded?"}
    B -- "No" --> F["Classify error, close resources, handle safe retry"]
    B -- "Yes" --> C["Iterate documents in batch"]
    C --> D{"More data?"}
    D -- "Yes, needs getMore" --> E{"getMore succeeded?"}
    E -- "Yes" --> C
    E -- "No" --> G["Partial results already processed"]
    G --> H["Close cursor; decide retry/resume via checkpoint"]
    D -- "Exhausted" --> I["Close cursor; complete result"]
~~~

### 5.1. Separating Database Errors from Document Processing Errors

Not every exception inside a cursor loop comes from MongoDB. If **`doc.getDate("createdAt")`** returns `null` and code calls **`toInstant()`**, Java throws **`NullPointerException`**; retrying the same query will not fix corrupt stored data.

Classify errors distinctly:

| Error Type | Example | Handling |
|---|---|---|
| **MongoDB network/socket** | Socket drops mid-`getMore` | Check read idempotency, processed progress, and remaining deadline |
| **Server selection/availability** | No eligible node available | Inspect topology; bounded backoff retry if appropriate |
| **Server query timeout** | Exceeded `maxTime` | Fix query cost, indexes, and scope; do not endlessly retry slow queries |
| **Invalidated cursor** | Cursor killed/timed out, node stepped down | Never reuse old cursor ID; re-query from checkpoint |
| **Query/syntax/authorization** | Invalid filter/aggregation or missing permissions | Fix config/query; retries are futile |
| **Java mapping/validation** | Mistyped field or missing data | Route to schema/migration handling or dead-letter error list |
| **Downstream failure** | Writing output to external API fails | Track whether side effect occurred; use idempotency/reconciliation |

This matters when adding **Spring Retry**, **Resilience4j**, or custom retry loops: **never use a blanket "retry all `RuntimeException`" predicate**. Data bugs or programming errors will simply hammer the server repeatedly.

### 5.2. Catching Errors Within Cursor Ownership Scope

~~~java
import com.mongodb.MongoException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;

public final class SafeOrderScanner {
    private final MongoCollection<Document> orders;

    public SafeOrderScanner(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public int scanTenant(String tenantId) {
        int processed = 0;
        try (MongoCursor<Document> cursor = orders
                .find(eq("tenantId", tenantId))
                .batchSize(100)
                .limit(500)
                .iterator()) {

            while (cursor.hasNext()) {
                Document doc = cursor.next();
                validateOrder(doc); // May throw data validation error.
                processed++;
            }
        } catch (MongoException dbFailure) {
            // Throw contextual exception so caller knows read did not finish.
            throw new OrderReadException(
                "Failed to finish reading orders", dbFailure);
        }
        return processed;
    }

    private void validateOrder(Document doc) {
        if (doc.getString("_id") == null) {
            throw new IllegalArgumentException(
                "Document missing String _id");
        }
    }

    public static final class OrderReadException
            extends RuntimeException {
        public OrderReadException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

This snippet wraps database errors in **`OrderReadException`**, keeping data validation errors from **`validateOrder`** out of network retry branches. Whenever an exception fires, try-with-resources still closes the cursor.

For jobs with side effects, an in-memory `processed` counter cannot survive crashes. Resuming reliably requires durable checkpoints and duplicate-safe processing.

## 6. Never Blindly Restart the Full Cursor After Partial Processing

Suppose batch 1 already updated 100 records in an external system, and then **`getMore`** fails. Re-running the same query from the beginning will process those first 100 records a second time.

This is especially dangerous when the loop:

- Sends emails or SMS messages.
- Increments Redis counters.
- Calls payment gateways.
- Emits events with fresh IDs on each run.
- Updates Cassandra counters or creates graph relationships lacking deterministic IDs.

For a pure **in-memory `List` builder** that has not emitted anything externally, discarding the partial list and retrying the query within a bounded deadline is fine (if data freshness changes are acceptable). For jobs **producing external side effects**, you need a safe resumption strategy.

### 6.1. Resuming via Last Processed Key and Stable Ordering

One pattern sorts ascending by **`(createdAt, _id)`**, persists a **checkpoint of the last successfully processed document**, and re-queries strictly past that key.

~~~javascript
db.orders.find({
  tenantId: "tenant-01",
  $or: [
    {createdAt: {$gt: ISODate("2026-11-28T10:00:00Z")}},
    {
      createdAt: ISODate("2026-11-28T10:00:00Z"),
      _id: {$gt: "order-42"}
    }
  ]
})
.sort({createdAt: 1, _id: 1})
.limit(100);
~~~

Assuming `_id` is BSON String and `createdAt` is BSON Date, the equivalent Java filter:

~~~java
import java.util.Date;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;
import static com.mongodb.client.model.Filters.or;
import static com.mongodb.client.model.Sorts.ascending;

// Key pair loaded from validated checkpoint.
Date lastCreatedAt =
    Date.from(java.time.Instant.parse("2026-11-28T10:00:00Z"));
String lastId = "order-42";

Bson after = or(
    gt("createdAt", lastCreatedAt),
    and(
        eq("createdAt", lastCreatedAt),
        gt("_id", lastId)
    )
);

Bson filter = and(eq("tenantId", "tenant-01"), after);

try (MongoCursor<Document> cursor = orders
        .find(filter)
        .sort(ascending("createdAt", "_id"))
        .limit(100)
        .batchSize(25)
        .iterator()) {

    while (cursor.hasNext()) {
        Document doc = cursor.next();
        processIdempotently(doc);
        // Persist checkpoint only after processing succeeds.
        persistCheckpoint(
            doc.getDate("createdAt"), doc.getString("_id"));
    }
}
~~~

**`processIdempotently`** and **`persistCheckpoint`** are business components you must implement. If processing succeeds and the service crashes right before saving the checkpoint, that document will be seen again—hence **`_id`/`operationId` idempotency**, safe upserts, or atomic outbox/checkpoint commits are essential. Conversely, persisting the checkpoint *before* processing risks **skipping** records on failure. No simple ordering loop alone yields cross-system exactly-once execution.

### 6.2. Conditions for Valid Keyset Continuation

- Sort order must be **deterministic with a unique tie-breaker**, such as `(createdAt, _id)`.
- Every resumption must reuse the exact same tenant, filter, collation, and BSON key types.
- Queries need an index matching filter and sort, such as `{tenantId: 1, createdAt: 1, _id: 1}`.
- If sort fields are mutable, updated documents can jump across the checkpoint, causing skips or duplicates; prefer immutable sort keys or snapshot strategies.
- When documents are inserted/deleted during scanning, keyset reads do not guarantee a frozen snapshot. Define time windows, watermarks, or consistency policies per requirements.
- Bind checkpoints to query/schema versions; never reuse a checkpoint across changed filters.

**You cannot resume a normal `find` cursor by saving the server's `cursor ID` and calling `getMore` after the cursor dies.** Server cursor IDs are not durable application resume tokens. Once a cursor expires or breaks, **re-query** from a business key or adopt a different workflow.

## 7. API Pagination Without Holding Cursors Across Requests

An HTTP API returning 50 items per page should never keep a server cursor open while waiting minutes for a user to click "Next Page." Instead:

1. Accept a capped **`pageSize`** and an optional **`nextCursor`** token from the caller.
2. Validate the token, tenant, filter, and sort.
3. Open a fresh query filtering **after the last returned key** (keyset).
4. Fetch up to **`pageSize + 1`** documents to detect whether a next page exists.
5. Close the `MongoCursor` **before sending the HTTP response**.
6. Mint the next `nextCursor` from the last returned item, signing/authenticating the token if exposed to clients.

~~~mermaid
flowchart LR
    P1["HTTP page 1"] --> Q1["find + limit 51"]
    Q1 --> C1["Close MongoCursor"]
    C1 --> T["Return 50 items + nextCursor"]
    T --> P2["HTTP page 2"]
    P2 --> Q2["find after last key + limit 51"]
    Q2 --> C2["Close MongoCursor"]
    C2 --> R["Return next page"]
~~~

Never confuse an API **`nextCursor`** token with MongoDB's internal **`cursor ID`**. API tokens belong to the application—bound to tenant, filter, sort, tamper protection, and TTL—whereas server cursor IDs are not long-lived client pagination contracts.

**Offset pagination (`skip`/`limit`)** is simple to write, yet deep skips grow slow and shift pages under concurrent writes. Keyset pagination scales smoothly for deep sequential lists, requiring deterministic ordering and matching indexes.

## 8. Timeouts, Deadlines, and `noCursorTimeout`

Separate at least three timing layers:

| Layer | Purpose | Notes |
|---|---|---|
| **Server-side operation limit** | Caps server execution time via APIs like `maxTime` | Does not cover total multi-batch request duration |
| **Driver/network/selection timeout** | Prevents infinite waits on server selection, sockets, or responses | Exact option names/units depend on Java Driver version |
| **Application deadline** | End-to-end budget from HTTP/job entry to completion | Encompasses backoff, `getMore`, mapping, downstream calls, and serialization |

In a query:

~~~java
try (MongoCursor<Document> cursor = orders
        .find(eq("tenantId", "tenant-01"))
        .batchSize(50)
        .limit(500)
        .maxTime(2, java.util.concurrent.TimeUnit.SECONDS)
        .iterator()) {

    while (cursor.hasNext()) {
        handle(cursor.next());
    }
}
~~~

**`maxTime(2 seconds)`** does **not** guarantee the Java method finishes in two seconds. Connection acquisition, multiple batches, processing 500 documents, and network round trips all add up. Check exact `maxTime` semantics for `find`/`getMore` in your MongoDB/driver version and enforce **overall use-case deadlines**.

If the HTTP deadline is 4 seconds while every batch waits up to 2 seconds, total runtime easily blows the budget. Bound batch counts, processing time, and cancellation hooks per driver support.

### Does `noCursorTimeout` Solve Long-Running Reads?

MongoDB offers **`noCursorTimeout(true)`** on certain queries:

~~~java
var iterable = orders.find(eq("tenantId", "tenant-01"))
    .noCursorTimeout(true);
~~~

**Do not enable this by default.** It suppresses standard cursor idle expiration within supported server bounds, yet:

- It does not speed up queries, create indexes, or prevent Java heap exhaustion.
- It does not make server cursors immortal; idle sessions, failovers, shutdowns, or network drops still kill them.
- It leaks server resources longer if code forgets to call `close()`.
- It does not replace durable checkpoints or short-batch processing for multi-hour jobs.

Prefer **bounded read units, persisted progress, and prompt cursor closing**. Use `noCursorTimeout` only when clearly justified alongside explicit session management and monitoring for orphaned cursors.

## 9. Cursors Inside Sessions and Transactions: Never Cross Boundaries

`ClientSession` tracks sessions and transactions in the MongoDB Java Driver. A cursor opened via **`collection.find(session, filter)`** belongs to that session; never close the session and continue reading the cursor.

Reading inside a transaction:

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (ClientSession session = mongoClient.startSession()) {
    session.startTransaction();
    try {
        try (MongoCursor<Document> cursor = orders
                .find(session, new Document("tenantId", "tenant-01"))
                .limit(50)
                .iterator()) {
            while (cursor.hasNext()) {
                inspect(cursor.next());
            }
        }
        session.commitTransaction();
    } catch (RuntimeException failure) {
        session.abortTransaction();
        throw failure;
    }
}
~~~

Notice **the cursor closes before the transaction commits and the session closes**. This assumes a transaction-capable topology, proper read/write concerns, and an `inspect` method free of external side effects. Production code must also handle unknown commit outcomes, write conflicts, and driver retry rules instead of a bare catch-all.

**Never open a transaction solely to scan a huge list and process items slowly.** Long transactions hold snapshots/locks open, escalate write conflicts, and hit lifetime limits. For large scans, use short batches and checkpoints; reserve transactions for operations whose invariants truly require atomic multi-document commit.

Sessions must not be used concurrently across multiple threads outside driver-supported rules. **`MongoClient`** is the object meant to be shared across requests.

## 10. Tailable Cursors: No New Data Does Not Mean End of Stream

**Tailable cursors** operate on capped collections under supported constraints. They can await newly appended documents and remain open after reaching the end of existing data. Consequently, standard `find` cursor assumptions do not hold for streaming cursors.

| Regular Cursor | Tailable / Await Cursor |
|---|---|
| Reads matching query results until exhausted | Waits for newly inserted documents after reaching current end |
| No more documents normally means finished | Temporarily seeing no new documents does not mean stream ended forever |
| Used for lists, reports, pagination | Used for tailing streams on capped collections |
| Pairs naturally with `limit`/page APIs | Requires long-lived loops, shutdown flags, heartbeats/cancellation, and dead-cursor recovery |

Methods like **`tryNext()`** return **`null`** when no document is currently available, which is particularly useful for tailable cursors. **`null` does not necessarily mean the stream ended permanently.** Conversely, a cursor can die due to collection changes, node failovers, or disconnects; build clean re-query recovery without busy-spinning CPU in a tight loop.

With tailable cursors, ensure you:

- Use an appropriate **capped collection**, cursor type, and await options per driver API.
- Wire stop flags/cancellation and clean cursor shutdown when workers exit.
- Avoid busy polling when idle; configure sensible await timeouts.
- Handle **possible gaps or duplicates** on reconnect; for general change-tracking needs, consider **change streams**.

Never use tailable cursors for standard HTTP pagination or as an exactly-once event guarantee.

## 11. Change Streams: Resume Tokens Do Not Replace Idempotency

MongoDB **change streams** let applications subscribe to changes across supported collections, databases, or deployments. Unlike standard `find` cursors, change stream events include a **resume token** for resuming the stream within engine history limits.

Synchronous MongoDB Java Driver example:

~~~java
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.BsonDocument;
import org.bson.Document;

try (MongoChangeStreamCursor<ChangeStreamDocument<Document>> cursor =
        orders.watch().cursor()) {

    while (!Thread.currentThread().isInterrupted()
            && cursor.hasNext()) {
        ChangeStreamDocument<Document> event = cursor.next();
        handleEventIdempotently(event);

        BsonDocument resumeToken = event.getResumeToken();
        persistResumeToken(resumeToken);
    }
}
~~~

**`handleEventIdempotently`** and **`persistResumeToken`** must be implemented by your application. If the service crashes after handling an event but before saving its resume token, that event will be redelivered upon resume. Saving the token *before* processing risks dropping events. Consumers therefore must be **idempotent**, or commit processing outcomes and checkpoints atomically when residing in the same store.

Key change stream considerations:

- Drivers automatically resume certain classified resumable errors depending on version/config; avoid layering unverified infinite retries on top.
- Resume tokens do not last forever: resumability depends on oplog history, topology changes, and deployment configuration.
- When a token expires or becomes invalid, applications need a **resync/backfill** plan rather than retrying the dead token forever.
- Monitor event processing lag, backlog, reconnects, duplicates, and cursor health.
- Never confuse a **change stream resume token** with a `find` **`cursor ID`** or an HTTP API keyset token.

Change streams excel for projections, cache invalidation, and CDC pipelines. If you just need the latest 50 orders, **`find + limit + close`** is far simpler and more appropriate.

## 12. Reactive / Async: Cancelling Subscriptions Manages Cursor Lifecycles

Applications using the MongoDB Reactive Streams Driver receive a **`Publisher`** rather than a synchronous `MongoCursor`. Data flows via request/backpressure and `Subscription`; resource cleanup ties directly to **`onComplete`**, **`onError`**, and **`cancel`**.

Illustrative example using **MongoDB Reactive Streams Driver** and **Project Reactor**:

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

// reactiveOrders is a com.mongodb.reactivestreams.client.MongoCollection.
Flux<Document> flow = Flux.from(
        reactiveOrders.find(eq("tenantId", "tenant-01"))
            .sort(descending("createdAt", "_id"))
            .limit(50)
            .batchSize(20)
    )
    .take(50)
    .timeout(Duration.ofSeconds(3))
    .doFinally(signal ->
        recordCompletionSignal(signal.name())
    );
~~~

**Note:** Reactor's **`Flux.timeout(Duration)`** bounds the **idle wait between consecutive signals**, not the total wall-clock duration of the entire stream. If items trickle in every second, the stream can still blow past an HTTP budget. Enforce end-to-end request deadlines alongside driver timeouts and cancellation hooks.

- **`limit(50)`** bounds the MongoDB query on the server; **`take(50)`** adds a pipeline guard without replacing server-side limits.
- Reactor **cancels** the subscription on `take` or `timeout`, letting the driver clean up the underlying cursor per Reactive Streams semantics. Never subscribe manually and drop the `Subscription` reference.
- **`doFinally`** observes completion/error/cancel for metrics; do not try to issue manual **`killCursors`** there when the driver owns the lifecycle.
- Turning an unbounded publisher into **`collectList()`** without a limit can still trigger OOM even with backpressure.
- Never block event-loop threads with **`Thread.sleep()`** or synchronous driver calls inside reactive callbacks; manage schedulers and concurrency bounds cleanly.

**Asynchronous does not mean unbounded.** Bound item counts, concurrency, in-flight bytes, and subscription lifetimes. When an HTTP client disconnects, propagate cancellation down to the pipeline and driver per your framework.

## 13. Mid-Read Failures and HTTP / Streaming Response Contracts

For APIs that **buffer one full page before returning JSON**, the flow is:

1. Open cursor.
2. Read up to `pageSize + 1` items in bounded memory.
3. If any batch fails, fail the request instead of returning a truncated page as success.
4. Close cursor.
5. Only after the full page succeeds, serialize and send the HTTP response.

For **streaming HTTP responses**, the server may already have flushed bytes or events before `getMore` fails. Once headers are sent, changing the status code to HTTP 500 is impossible. Contracts must plan for this:

- Close the stream abnormally or emit a protocol-defined terminal error event when supported.
- Attach **`operationId`**, **`sequence`**, or **`checkpoint`** to emitted records so clients know how far processing progressed.
- Let clients resume from a stable token or safely restart.
- Ensure clients do not mistake an abrupt stream truncation for "normal completion."
- Never restart and re-emit the entire stream blindly without client-side deduplication.

For **large CSV/ZIP exports or big reports**, prefer asynchronous background export jobs with checkpoints that save a finished artifact and return a download link rather than holding HTTP connections and server cursors open for minutes.

## 14. Consistency Across Multi-Batch Reads

Iterating a cursor does not create a frozen snapshot immune to concurrent writes. While Java reads batches, other writers can insert, delete, or update documents. What gets observed depends on read concern, query plan, transactions/snapshots, and topology.

**Risk examples:**

- Page 1 sorts by **`createdAt`**, a document's `createdAt` is updated before page 2, and it jumps positions.
- Queries hit a lagging secondary, so consecutive reads observe shifting replication states.
- A job sorts without a unique tie-breaker, dropping or duplicating items across batch boundaries or restarts.
- Users expect "an exact report as of 10:00," while code scans for several minutes via independent un-snapshotted queries.

Approaches by requirement:

| Requirement | Approach |
|---|---|
| UI list allowed to change over time | Deterministic sort, keyset cursor, clear eventual-change UX |
| Periodic scan with side effects | Immutable sort keys + checkpoints + idempotency |
| Exact point-in-time report | Snapshot/read concern/transaction aligned to MongoDB resource limits |
| Continuous change synchronization | Change stream with resume tokens and backfill |
| Immediate visibility of fresh writes | Suitable read preference/read concern and consistency; never assume secondaries are instant |

Never hold massive multi-hour transactions open solely to get "zero change during a huge scan." At scale, combine watermarks, backfills, and SLA-aligned consistency checks.

## 15. Cursor Observability and Production Tuning

Counting HTTP 200 responses is not enough. An API can return HTTP 200 while open cursors, `getMore` counts, and heap pressure climb dangerously.

| Signal | What to Watch |
|---|---|
| **open cursors / timed-out cursors** | Are cursors leaking unclosed or consumers reading too slowly? |
| **find/getMore latency** | Is the initial batch slow or are subsequent batches degrading? |
| **documents returned / batch** | Does batch size fit real document byte sizes? |
| **bytes read / network transfer** | Are projections missing or payloads/batches oversized? |
| **connection pool wait / in-use** | Are concurrent cursors starving the connection pool? |
| **getMore errors / timeouts** | Which failure paths interrupt active scans? |
| **query examined keys / docs** | Is a small `LIMIT` doing huge scans due to missing filter/sort indexes? |
| **consumer processing rate** | Is Java or a downstream call slower than the cursor fetch rate? |
| **partial results / resumed jobs** | How many jobs resume mid-way and produce duplicates? |
| **heap, GC, in-flight requests** | Are handlers materializing huge lists or leaking subscriptions/cursors? |

MongoDB provides server diagnostics such as **`serverStatus`**, current operations, the database profiler, and `explain` (per privileges/config). Drivers offer command monitoring and connection-pool listeners to track `find`/`getMore` timings—**redact sensitive filter values** and never log full documents or credentials.

**Never assume every cursor permanently pins one connection for its entire lifetime.** Connection checkout/return depends on driver internals, sessions, transactions, and cursor types. Still, active cursors and `getMore` bursts affect pool pressure, memory, network, and latency. Measure real traffic rather than assuming a 1-to-1 cursor-to-socket mapping.

### Code Review Checklist

- Is the cursor opened and closed within one scope, or governed by explicit ownership/cancellation?
- Are **server-side `limit`** and **projection** set on paginated endpoints?
- Was `batchSize` benchmarked against real document byte sizes?
- Does the query have an index matching both filter and sort, verified with `explain`?
- Are **`hasNext`/`next`/`getMore`** treated as network failure points?
- Are mid-stream failures reported as **partial failures** rather than complete success?
- If side effects occur, do retries use checkpoints and idempotency?
- Do HTTP requests and jobs enforce overall deadlines and concurrency caps?
- Have you avoided misusing **`noCursorTimeout`**, unbounded **`into(List)`**, and long transactions?
- Do reactive streams propagate cancellation and avoid blocking event loops?
- Are `getMore`, pool waits, open cursors, and post-resume duplicates/skips measured?

## 16. Testing Cursor Lifecycles and Mid-Read Failures

Mock-based unit tests can verify **`close()`** gets called on error, yet cannot test real `getMore` batches, session lifetimes, network drops, or server limits. Run integration tests against real MongoDB covering:

| Scenario | Objective |
|---|---|
| Query matches 0 documents | **`hasNext() = false`**, returns valid empty list, closes cursor |
| Results fit in one batch | No wasted `getMore` calls and no leaks |
| Results span multiple batches | Consumes cleanly within `limit` and closes afterward |
| Early exit after a few documents | Cursor still closes in `finally`/try-with-resources |
| Mapping exception at Nth document | Exception propagates cleanly; cursor still closes |
| Network drops before first batch | Classified as cursor-open failure, not empty query |
| Network drops mid-`getMore` | Detected as partial failure; never returns HTTP 200 |
| Cursor expired / killed | Never reuses old server cursor ID as resume token |
| Request cancellation / consumer interrupt | Resources cleaned up; no runaway background loops |
| Client shutdown mid-read | Clean drain/cancel policy; avoids using closed client |
| High load and large documents | Heap, pool wait, and `getMore` latency stay bounded |
| Job resumes after crash | No skipped records; duplicates absorbed by idempotency |
| Change stream reconnect | Resume token persisted at right time; backfill plan if unresumable |

**Inject faults at the right moment:** merely blocking MongoDB *before* `find` does not test **losing connectivity after reading 173 of 1,000 documents**. In isolated test environments, use fault-injection/network proxies or controlled topology shifts between batches; never run destructive tests on production.

### 16.1. Testing Across Multiple Small Batches

To exercise **`getMore`**, seed enough documents and set a small **`batchSize`** (e.g., 2) while reading 20 documents. Every batch transition exercises timeouts and resource handling.

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.ascending;

// orders is an initialized MongoCollection<Document>.
int count = 0;
try (MongoCursor<Document> cursor = orders
        .find(eq("tenantId", "tenant-test"))
        .sort(ascending("_id"))
        .limit(20)
        .batchSize(2)
        .iterator()) {

    while (cursor.hasNext()) {
        cursor.next();
        count++;
    }
}

if (count != 20) {
    throw new AssertionError(
        "Test dataset must contain at least 20 matching documents");
}
~~~

This snippet assumes the test set has at least 20 matching documents and comparable `_id` values. It exercises a multi-batch read path, though it **does not by itself prove** `getMore` fired on the wire or that the server cursor freed instantly. Verify wire behavior using **command monitoring**, server/driver metrics, and network fault injection.

### 16.2. Testing Batch Boundaries and Checkpoints

Seed 100 documents ordered by `(createdAt, _id)` with `batchSize = 10`. Have the worker process 27 documents and then fail. Upon restart:

1. Load the last persisted checkpoint.
2. Re-query via keyset after the checkpoint.
3. Verify previously processed documents trigger **no second side effect** via idempotency.
4. Verify all remaining qualifying documents get processed.
5. Repeat with tied timestamps, deleted documents, and concurrent inserts between runs.

Whenever logic seeks "once per document" across MongoDB and external stores, pair with proper transactions/deduplication; **cursors alone never provide exactly-once guarantees**.

## 17. Case Study Questions

**Q1 — Ownership.** A service opens a `MongoCursor` and returns it straight out of a method, leaving the caller with no close contract. What can go wrong and how should you design it safely?

**Q2 — Batches.** A query sets **`batchSize(10)`** without **`limit`**. Java iterates to completion and receives 150,000 documents. Does this contradict `batchSize(10)`?

**Q3 — `getMore`.** Java processes 70 documents successfully, then **`hasNext()`** throws a socket error. Should the API return HTTP 200 with those 70 documents claiming success?

**Q4 — Retries.** After `getMore` fails, a job restarts the same query from scratch. Each document earlier executed Redis **`INCR`**. What is the risk?

**Q5 — Cursor ID.** A developer saves MongoDB's cursor ID in Redis to "resume later" after a server cursor gets killed. Is that a durable resume strategy?

**Q6 — `noCursorTimeout`.** A multi-hour job often leaks unclosed cursors. The team proposes enabling `noCursorTimeout(true)` globally for stability. Why can this keep resources pinned even longer?

**Q7 — Mapping.** `getMore` returns a batch cleanly, then a document missing **`createdAt`** triggers an NPE. Should you retry the query three times to fix it?

**Q8 — Read consistency.** While a cursor scans orders across batches, a worker updates the field used in `sort`. Is keyset pagination on that field guaranteed not to skip or duplicate items?

**Q9 — Change streams.** A consumer processes an event successfully and crashes before persisting the resume token. Can the next startup receive that event again? What is required?

**Q10 — Reactive.** A `Flux` reading MongoDB calls **`collectList()`** with no limit and no time/byte caps. Why is backpressure alone insufficient to protect memory?

**Q11 — Timeouts.** An API sets **`maxTime(2 seconds)`**, yet processes 100 batches where each batch makes a 1-second downstream call. Can you conclude the HTTP response finishes under 2 seconds?

**Q12 — Production.** Server cursor counts climb alongside database CPU and pool wait time, yet HTTP responses only return 20 documents. What should you inspect?

### Guided Answers

1. Cursors can leak unclosed, server/client resources stay pinned, and errors surface lazily out of scope. Consume inside `try-with-resources` or expose an abstraction with strict ownership/cancellation.
2. No contradiction. `batchSize` only sets per-batch fetch size; total returned documents must be bounded by **`limit`** or application logic.
3. No. That is a partial failed query; page APIs must report failure. Streaming APIs need protocol-level error termination/checkpoint markers.
4. Previously processed documents can trigger **`INCR`** again. Use key-based checkpoints and deduplication/idempotency instead of unguarded restarts.
5. No. Server cursor IDs are not durable resume tokens. Use keyset/checkpoints; change streams use resume tokens with their own history semantics.
6. It prevents normal idle-timeout cleanup while sessions or node failures can still kill cursors. Fix the leak, close cursors, and break jobs into short batches.
7. No. That is a data/mapping error, not a transient network fault. Fix schemas, migrations, or malformed-record handling.
8. Not guaranteed. Documents can shift across checkpoints; use immutable sort keys, snapshots/watermarks, or duplicate/skip handling.
9. Yes, it can be redelivered. Consumers must be idempotent/deduplicating and advance checkpoints only after processing succeeds.
10. `collectList` buffers everything in heap without an aggregate cap; backpressure regulates flow rate, not total accumulated memory.
11. No. `maxTime` is not an end-to-end HTTP, Java, and downstream deadline across multiple batches; enforce timeouts/caps at every layer.
12. Inspect cursor ownership/`close()`, early exits, `batchSize`/`limit`/projections, cursor timeouts, query plans, `getMore` latency, long transactions/sessions, orphaned reactive subscriptions, and pool metrics.

## Takeaways

**A cursor is a lifecycle-managed resource, not a preloaded `List`.** With the MongoDB Java Driver, consume results inside **`try-with-resources`**, apply **`limit`**, **`batchSize`**, and **`projection`** purposefully, and close cursors on completion, early exit, or failure. Mid-stream failures during **`getMore`** can occur after partial processing; treat them as **partial failures** and never blindly replay side-effecting jobs. To resume safely, pair deterministic ordering, keyset checkpoints, and idempotency; with change streams, understand resume tokens and history bounds. Finally, scope `MongoClient`, sessions, timeouts, cancellation, and metrics properly so Java applications read large datasets without leaking resources or corrupting business outcomes.
