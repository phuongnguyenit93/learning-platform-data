# Multi-Key Reads or Writes and Per-Item Result Correlation Rules

## 1. Why Do Multi-Key Operations Need Their Own Contract?

In Java applications using MongoDB, Redis, Cassandra, or Neo4j, reading multiple product IDs may look straightforward: take a list of IDs, return a list of products. Yet actual results can have a **different element count**, a **different order**, **duplicate IDs**, **missing records**, or **partial writes** completed before an error occurred.

Consider requesting four products:

```text
Input (by position):
[0] P-10
[1] P-99
[2] P-10
[3] P-20

Datastore contains: P-10, P-20; P-99 is absent.
```

A `Map<String, Product>` containing `P-10` and `P-20` is useful for internal lookups, yet **does not directly represent the four requested positions**: positions 0 and 2 both ask for `P-10`, while position 1 must receive an explicit "not found" status.

On the write side, the problem is harder: if you send a batch of 100 writes and a timeout occurs after 60 operations, you may not know for certain which operations the server applied. Reporting "100 succeeded" or "100 failed" can both corrupt business logic.

This lesson belongs to the **Read-Write Operations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, focusing on designing per-key results in Java applications across NoSQL storage models: document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j).

After this lesson, learners will be able to:

- Distinguish **multi-get**, **batch/pipeline**, **bulk write**, **multi-key queries**, and **transactions**.
- Correlate every outcome back to its input using **position**, **business key**, or **operation ID** as appropriate.
- Explicitly represent `FOUND`, `NOT_FOUND`, `APPLIED`, `CONFLICT`, `FAILED`, and `UNKNOWN`.
- Handle duplicate inputs, missing results, extra results, and out-of-order query outputs.
- Design retries/idempotency, batch sizes, concurrency, and post-disconnect reconciliation.

## 2. Four Operation Types Commonly Lumped Together as "Batch"

| Form | Meaning | What must **not** be assumed |
| --- | --- | --- |
| **Multi-get / multi-key read** | A single call or query fetching multiple values by key | May not preserve order; may omit entries for missing keys |
| **Pipeline / async fan-out** | Sending multiple separate commands with fewer waits or concurrency | Does not combine those commands into an atomic transaction |
| **Bulk write / batched operations** | Submitting a set of write operations via a bulk API | Does not guarantee every operation succeeds or gets detailed per-item status |
| **Transaction** | Grouping changes with store-provided commit/rollback semantics | Does not automatically span other stores or arbitrary partitions/nodes |

Examples:

- Redis `MGET` returns values for multiple keys in one command; Redis `MSET` sets multiple keys per Redis command semantics when executed validly on a single server/slot.
- MongoDB `find(Filters.in(...))` queries documents whose keys belong to the requested set; `bulkWrite` batches multiple write models.
- Cassandra optimizes queries by partition key; multiple `SELECT` calls across partitions can run asynchronously with bounded concurrency rather than defaulting to `BATCH` for arbitrary read/write speedups.
- Neo4j uses `UNWIND` to turn an input list into rows for Cypher; write operations may run inside one Neo4j transaction or across multiple transactions.

**The word "batch" describes how work is submitted, not atomicity, ordering, or recoverability.** Always document the contract of the exact operation.

## 3. Defining Outcomes per Individual Request

### 3.1. Never Correlate Results by List Position Blindly

An API expects a list:

```text
input  = ["P-10", "P-99", "P-20"]
output = [Product(P-20), Product(P-10)]
```

If the application "zips" the two lists by index, it pairs P-20 with P-10. This bug is common with `IN` queries in document or graph stores: databases **do not guarantee returning results in input-list order** unless explicitly stated by the query and contract.

The safe approach is retaining **requestIndex** and **key** from the input, then mapping results back via a reliable identifier.

### 3.2. Illustrative Java Read Contract

```java
public record KeyRequest(int requestIndex, String key) {
    public KeyRequest {
        if (requestIndex < 0) {
            throw new IllegalArgumentException("Negative request index");
        }
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException("Missing key");
        }
    }
}

public enum ReadStatus {
    FOUND,
    NOT_FOUND,
    FAILED
}

public record ReadItem<T>(
    int requestIndex,
    String key,
    ReadStatus status,
    T value,
    String errorCode
) {
    public ReadItem {
        if (status == ReadStatus.FOUND && value == null) {
            throw new IllegalArgumentException("FOUND needs value");
        }
        if (status != ReadStatus.FOUND && value != null) {
            throw new IllegalArgumentException(
                "Only FOUND may carry value"
            );
        }
    }
}
```

These are illustrative port/application DTOs, not driver classes. `errorCode` carries only stable, classified error codes—never passwords, URIs, stack traces, or sensitive payloads. In production, also enforce validity rules pairing status and `errorCode`.

Example output for the input in Section 1:

| requestIndex | key | status | value |
| ---: | --- | --- | --- |
| 0 | P-10 | `FOUND` | Product(P-10) |
| 1 | P-99 | `NOT_FOUND` | `null` |
| 2 | P-10 | `FOUND` | Product(P-10) |
| 3 | P-20 | `FOUND` | Product(P-20) |

If the same key is requested twice, both outcomes may share the same immutable object from a single read, yet **each request position still gets its own `ReadItem`**.

### 3.3. Write-Side Contract

For writes, each request needs an **operation ID** tracked alongside the key. Two writes targeting `P-10` at different positions/times are two distinct operations despite sharing the key.

```java
public record WriteRequest(
    int requestIndex,
    String key,
    String operationId,
    long expectedVersion,
    String newName
) {}

public enum WriteStatus {
    APPLIED,       // Evidence confirms operation was applied
    NOT_FOUND,     // No entity matched lookup condition
    CONFLICT,      // Version/uniqueness condition not met
    REJECTED,      // Input/business precondition rejected
    FAILED,        // Known not to have been applied
    UNKNOWN        // Cannot prove whether applied or not
}

public record WriteItem(
    int requestIndex,
    String key,
    String operationId,
    WriteStatus status,
    String errorCode
) {}
```

`UNKNOWN` is especially critical after **network timeouts or lost responses**: whether the request reached the server and committed may be unknown. Never overwrite `UNKNOWN` with `FAILED` just to simplify the interface.

**Note:** `FAILED` should be used only with proof of non-application; some failures abort or obscure the entire batch, requiring per-row status to remain `UNKNOWN` until verified.

## 4. Preprocessing Inputs: Duplicate Keys, Missing Keys, Batch Size

Before invoking a driver, define explicit policies for:

1. **Are duplicate keys allowed?** For reads, you can allow them, query once, and reconstruct results per position. For multiple writes to the same key, ordering changes meaning: reject duplicates, merge by rule, or execute sequentially in declared order.
2. **Are indices stable?** `requestIndex` should be assigned at the API boundary prior to chunking or retrying, not reset inside each chunk.
3. **How is invalid input handled?** If one key is blank, decide whether to reject the entire request or mark `REJECTED` for that position alone.
4. **Are there size limits?** Cap keys/batch, total bytes, in-flight commands, and execution time; a request carrying millions of keys must not blindly spawn millions of futures.
5. **Is a consistent snapshot required?** Reading multiple keys under concurrent writes can observe data from different points in time. Reading "at once" does not equal a system-wide snapshot.

Example building a deduplicated key list while keeping original requests:

```java
List<KeyRequest> requests = List.of(
    new KeyRequest(0, "P-10"),
    new KeyRequest(1, "P-99"),
    new KeyRequest(2, "P-10"),
    new KeyRequest(3, "P-20")
);

List<String> uniqueKeys = requests.stream()
    .map(KeyRequest::key)
    .distinct()
    .toList();

// Query uniqueKeys; then reconstruct outcomes matching requests.
```

Deduplicate only when it **preserves semantics**. Incrementing a counter twice has a different meaning from incrementing once; never drop duplicate write entries blindly by key.

## 5. Redis: `MGET` Preserves Position, `MSET` Has Different Boundaries

### 5.1. Multi-Key Reads with Lettuce

For Redis string values, `MGET` returns one result per input key in exact input order; missing keys or non-string values yield empty results per `MGET` semantics.

Java example with Lettuce sync commands using an infrastructure-managed Redis connection:

```java
import io.lettuce.core.KeyValue;
import io.lettuce.core.api.sync.RedisCommands;

static List<ReadItem<String>> readRedis(
    RedisCommands<String, String> redis,
    List<KeyRequest> requests
) {
    String[] keys = requests.stream()
        .map(KeyRequest::key)
        .toArray(String[]::new);

    List<KeyValue<String, String>> raw = redis.mget(keys);

    if (raw.size() != requests.size()) {
        throw new IllegalStateException("Unexpected MGET result count");
    }

    List<ReadItem<String>> out = new ArrayList<>();
    for (int i = 0; i < raw.size(); i++) {
        KeyRequest req = requests.get(i);
        KeyValue<String, String> entry = raw.get(i);

        if (!req.key().equals(entry.getKey())) {
            throw new IllegalStateException("MGET alignment mismatch");
        }

        if (entry.hasValue()) {
            out.add(new ReadItem<>(
                req.requestIndex(),
                req.key(),
                ReadStatus.FOUND,
                entry.getValue(),
                null
            ));
        } else {
            out.add(new ReadItem<>(
                req.requestIndex(),
                req.key(),
                ReadStatus.NOT_FOUND,
                null,
                null
            ));
        }
    }
    return out;
}
```

This example intentionally passes **duplicate keys as well** so Redis returns a slot per position. For large requests, still chunk and preserve original indices. Distinguish a **true cache miss** from an existing key holding a non-string type: if that can happen, enforce namespace/type conventions or perform extra checks; do not assume `nil` always proves the key never existed.

**Redis Cluster:** multi-key commands are constrained by hash slots. Never assume a large `MGET` accesses keys across arbitrary nodes with uniform semantics; cluster driver support for cross-slot `MGET` varies by API/version. If multi-key atomicity is needed, all keys must fall in the supported scope, typically the same hash slot; weigh hash tags against load-distribution skew.

### 5.2. Multi-Key Writes: `MSET` Is Not Pipelining

Lettuce can call:

```java
Map<String, String> values = Map.of(
    "product:P-10", "{\"name\":\"Áo xanh\"}",
    "product:P-20", "{\"name\":\"Áo đen\"}"
);

String reply = redis.mset(values); // Redis returns OK when command succeeds.
```

When Redis executes a valid `MSET` within a single server/slot boundary, setting the keys is a single **atomic command under Redis semantics**. That is still not a transaction spanning MongoDB, Cassandra, or Neo4j. `MSET` also does not satisfy "per-key pass/fail reporting": the reply does not list individual key statuses.

Conversely, sending individual `SET` commands via pipelining reduces round-trips, yet commands can still execute individually and fail/time out at different points. Keep each future/response correlated to its `requestIndex`, and **never equate sending a command with server commit confirmation**.

If per-key TTLs are required, `MSET` does not directly replace individual `SET ... EX` commands. Verify TTL semantics for each choice before using it for caching.

### 5.3. State After Timeout

An `MGET` timeout can usually be retried when business logic tolerates concurrent updates between reads. With `MSET` or a `SET` pipeline, a client losing the response may **not know whether the server wrote or not**. Idempotent value overwrites can be retried per policy, whereas commands like `INCR` cannot be blindly repeated if an extra increment matters.

## 6. MongoDB: `$in` Drops Order, `bulkWrite` Lacks Per-Item Success

### 6.1. Reading by Multiple `_id`s and Reconstructing Results

MongoDB can retrieve all products whose `_id` is in a list:

```java
List<Document> found = products.find(
    Filters.in("_id", uniqueKeys)
).into(new ArrayList<>());
```

Query results contain only existing documents; **there is no guarantee of matching `uniqueKeys` order**. The right pattern is building an `_id` lookup map and reconstructing every requested position:

```java
static List<ReadItem<Document>> readMongo(
    MongoCollection<Document> products,
    List<KeyRequest> requests
) {
    List<String> keys = requests.stream()
        .map(KeyRequest::key)
        .distinct()
        .toList();

    Map<String, Document> byId = new HashMap<>();
    for (Document doc : products.find(Filters.in("_id", keys))) {
        String id = doc.getString("_id");

        if (byId.putIfAbsent(id, doc) != null) {
            throw new IllegalStateException(
                "Duplicate _id in query result"
            );
        }
    }

    List<ReadItem<Document>> results = new ArrayList<>();
    for (KeyRequest req : requests) {
        Document value = byId.get(req.key());
        results.add(new ReadItem<>(
            req.requestIndex(),
            req.key(),
            value == null ? ReadStatus.NOT_FOUND : ReadStatus.FOUND,
            value,
            null
        ));
    }
    return results;
}
```

This assumes `_id` is a string per the module schema and carries the default unique index. If a mapper fails decoding a document, that is a **data/adapter error**, not `NOT_FOUND`. If the whole query fails, return a batch-level error or mark all requests `FAILED` per contract; never assume MongoDB returns half the list cleanly on failure.

If outputs need only selected fields, add a projection to reduce wire traffic while keeping the ID field used for correlation. For large key counts, chunk into bounded batches instead of constructing unbounded `$in` filters.

### 6.2. Writing Multiple Documents with `bulkWrite`

The MongoDB Java Driver allows sending multiple write models in one batch:

```java
List<WriteRequest> requests = ...; // Already validated.
List<WriteModel<Document>> operations = new ArrayList<>();

for (WriteRequest req : requests) {
    Document replacement = new Document("_id", req.key())
        .append("name", req.newName())
        .append("version", req.expectedVersion() + 1);

    operations.add(new ReplaceOneModel<>(
        Filters.and(
            Filters.eq("_id", req.key()),
            Filters.eq("version", req.expectedVersion())
        ),
        replacement,
        new ReplaceOptions().upsert(false)
    ));
}

BulkWriteResult summary = products.bulkWrite(
    operations,
    new BulkWriteOptions().ordered(false)
);
```

This **illustrates command assembly**; it is not yet a complete adapter classifying every `WriteItem`. With `upsert(false)`, an unmatched `replaceOne` (missing ID or stale version) is simply **a non-modifying operation without an error**. Thus `summary.getModifiedCount()` does not reveal which specific requests were `NOT_FOUND` vs. `CONFLICT`. When per-item classification is required, design write conditions, state reconciliation, or individual command results upfront.

With `ordered(false)`, operations may execute out of input order on server/driver; one error does not stop other operations from attempting. **If the same key appears multiple times in the batch, you cannot rely on input order to infer the final state.** Either forbid duplicate keys or enforce an explicit sequential workflow.

With `ordered(true)`, the driver attempts execution in order and stops at a reported error; however, a timeout or network drop can still leave final state indeterminate. Bulk write does not create a multi-document transaction. If multi-document atomicity is required, use MongoDB sessions/transactions and accept their cost; never assume MongoDB transactions cover Redis or Neo4j.

### 6.3. Errors by Operation Index

Some bulk-write exceptions report the **operation index** relative to the submitted `WriteModel` list, such as in `MongoBulkWriteException.getWriteErrors()`. That index is very useful provided the adapter maintains:

```text
originalRequestIndex -> chunkIndex -> bulkOperationIndex
```

However, the error list **is not a complete status table of all operations**. An operation absent from the error list may have succeeded, been skipped in ordered mode, not matched its filter, or have an unknown outcome on disconnect. Always distinguish:

- Errors explicitly reported by the server at a specific index.
- Unmatched update conditions that are not reported as write errors.
- Aggregate counts of acknowledged operations.
- **UNKNOWN** status after transport errors or insufficient write-concern acknowledgment.

A reliable pattern for writes needing per-item verification is using **operation IDs/idempotency keys**, version preconditions, and durable outcome records retrievable on retry.

## 7. Cassandra: Bounded Fan-Out Instead of Assuming "Batch Is Fast"

### 7.1. Reading Across Multiple Partition Keys

Suppose the table is:

```sql
CREATE TABLE product_snapshot_by_id (
    product_id text PRIMARY KEY,
    name text,
    version bigint
);
```

Standard query for one partition key:

```sql
SELECT product_id, name, version
FROM product_snapshot_by_id
WHERE product_id = ?;
```

Given many `product_id` values, one option is issuing partition-key queries **asynchronously with bounded concurrency**. Cassandra optimizes around partition keys; do not assume a massive `IN` across many partitions or a `BATCH` is better.

### 7.2. Java Driver 4.x Example Returning Per-Input Outcomes

```java
record CassandraRow(String id, String name, long version) {}

static CompletionStage<List<ReadItem<CassandraRow>>> readCassandra(
    CqlSession session,
    PreparedStatement statement,
    List<KeyRequest> requests
) {
    List<CompletableFuture<ReadItem<CassandraRow>>> futures =
        new ArrayList<>();

    for (KeyRequest req : requests) {
        BoundStatement bound = statement.bind(req.key());

        CompletableFuture<ReadItem<CassandraRow>> future =
            session.executeAsync(bound)
                .handle((result, error) -> {
                    if (error != null) {
                        return new ReadItem<CassandraRow>(
                            req.requestIndex(),
                            req.key(),
                            ReadStatus.FAILED,
                            null,
                            "CASSANDRA_READ_FAILED"
                        );
                    }

                    Iterator<Row> rows =
                        result.currentPage().iterator();

                    if (!rows.hasNext()) {
                        return new ReadItem<CassandraRow>(
                            req.requestIndex(),
                            req.key(),
                            ReadStatus.NOT_FOUND,
                            null,
                            null
                        );
                    }

                    Row row = rows.next();
                    CassandraRow value = new CassandraRow(
                        row.getString("product_id"),
                        row.getString("name"),
                        row.getLong("version")
                    );

                    return new ReadItem<>(
                        req.requestIndex(),
                        req.key(),
                        ReadStatus.FOUND,
                        value,
                        null
                    );
                }).toCompletableFuture();

        futures.add(future);
    }

    return CompletableFuture.allOf(
        futures.toArray(new CompletableFuture[0])
    ).thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join)
            .toList()
    );
}
```

Here `statement` is a `SELECT` prepared statement created once, sharing `CqlSession`. **This snippet suits only small, externally bounded batches**; firing 100,000 futures at once can overwhelm both application and cluster. In production, use a semaphore/async limiter, chunking, backpressured queues, and deadlines; tune concurrency via benchmarks.

The method returns results in the exact order of `requests` because it collects from the initial `futures` list, **regardless** of completion order. Missing rows yield `NOT_FOUND`; per-request errors yield `FAILED` at that exact slot. For single-row primary-key tables, `currentPage()` suffices to check row existence; for multi-row queries, the adapter must handle paging and multi-result contracts.

### 7.3. Why Not Use CQL `BATCH` as a General-Purpose Batch?

Cassandra `BATCH` groups mutations for atomicity/coordination, not to improve throughput across unrelated partition keys. Multi-partition batches incur coordination overhead and load. Logged batches provide specific mutation-application guarantees, yet **do not equate to fully isolated SQL transactions**; readers may observe changes at different times depending on consistency model and architecture.

To write many independent events, prefer concurrency-bounded prepared statements with stable per-event IDs; if closely coupled mutations must be grouped, carefully examine batch behavior, partitions, timeouts, and operation idempotency.

For each ID-keyed write, acknowledgment depends on configured **consistency level** (`ONE`, `LOCAL_QUORUM`, etc.), not "all replicas have persisted the data". After a timeout, the write may still have applied on some replicas; never automatically turn timeouts into `FAILED`.

## 8. Neo4j: `UNWIND` Generates Rows from Input, `OPTIONAL MATCH` Preserves Missing Keys

### 8.1. Multi-ID Queries Still Require Correlation

If you write:

```cypher
MATCH (p:Product)
WHERE p.id IN $ids
RETURN p.id AS id, p.name AS name
```

the query returns only found nodes, may not preserve order, and will not duplicate outputs when an ID repeats in `$ids`. When you need one result row for **each input position**, pass objects carrying `idx` and use `UNWIND`:

```cypher
UNWIND $requests AS req
OPTIONAL MATCH (p:Product {id: req.id})
RETURN req.idx AS idx,
       req.id AS requestedId,
       p.id AS foundId,
       p.name AS name
ORDER BY idx
```

Thanks to `OPTIONAL MATCH`, missing positions return `null` for `foundId`, allowing the application to emit `NOT_FOUND` at that exact slot.

**Prerequisite:** enforce a uniqueness constraint on `Product.id` so one ID cannot match multiple nodes. Otherwise `OPTIONAL MATCH` multiplies rows and breaks the "one result per request" assumption.

```cypher
CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.id IS UNIQUE
```

### 8.2. Java Example with the Neo4j Driver

```java
record GraphReadRow(
    int requestIndex,
    String requestedId,
    String foundName
) {}

static List<GraphReadRow> readNeo4j(
    Driver driver,
    List<KeyRequest> requests
) {
    List<Map<String, Object>> args = requests.stream()
        .map(req -> Map.<String, Object>of(
            "idx", req.requestIndex(),
            "id", req.key()
        ))
        .toList();

    String cypher = """
        UNWIND $requests AS req
        OPTIONAL MATCH (p:Product {id: req.id})
        RETURN req.idx AS idx, req.id AS requestedId,
               p.name AS name
        ORDER BY idx
        """;

    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run(cypher, Map.of("requests", args))
              .list(record -> new GraphReadRow(
                  record.get("idx").asInt(),
                  record.get("requestedId").asString(),
                  record.get("name").isNull()
                      ? null
                      : record.get("name").asString()
              ))
        );
    }
}
```

This snippet returns a `null` name if the property is missing **or** the node does not exist, so if `name` could legitimately be null, also return `p.id` to distinguish `NOT_FOUND` from "node exists without name". In production, return `foundId` and classify on `foundId == null`, while checking row cardinality/requested IDs. This example focuses on carrying `idx`; it does not replace post-query data validation.

### 8.3. Writing Multiple Keys in Cypher

```cypher
UNWIND $requests AS req
MERGE (p:Product {id: req.id})
SET p.name = req.name,
    p.version = req.version
RETURN req.idx AS idx, p.id AS id
```

A statement like this runs inside a Neo4j transaction with that transaction's commit/rollback semantics; if a later error rolls back the transaction, **earlier computed `RETURN` rows are not proof of commit**. Report `APPLIED` only after the transaction commits and per-item semantics are verified.

If multiple items share an ID, `MERGE`/`SET` may update the same node repeatedly; do not treat `UNWIND` row order as a business guarantee without explicit concurrency controls. For version conflicts, use conditional updates or transaction checks and verification; `MERGE` by ID alone does not stop stale versions from overwriting newer versions.

Oversized batches increase transaction hold time, memory, and locking. You can split into smaller transactions with `operationId`, though chunking limits atomicity to each individual transaction.

## 9. Result Aggregation Rules: One Input, One Outcome

After reads/writes finish, the adapter must construct a complete report. Treat the following as core invariants:

1. **Position completeness:** every input `requestIndex` receives exactly one matching outcome, unless the API fails the entire request.
2. **No spurious positions:** results never contain indices outside the input set.
3. **Key match:** `result.key` equals `request.key` at that index.
4. **Separate missing from failure:** absent records are not query errors.
5. **Never assume success on lost response:** write timeouts may require `UNKNOWN`.
6. **Preserve duplicate keys:** querying the same key twice still returns an outcome for each occurrence.
7. **Never mask conflicts:** writes with stale `expectedVersion` must report `CONFLICT`, not `APPLIED` merely because the command was sent.

### 9.1. Validating Adapter Outputs

```java
static <T> void validateReadResults(
    List<KeyRequest> input,
    List<ReadItem<T>> output
) {
    if (input.size() != output.size()) {
        throw new IllegalStateException("Result count mismatch");
    }

    Map<Integer, KeyRequest> expected = new HashMap<>();
    for (KeyRequest req : input) {
        if (expected.putIfAbsent(
            req.requestIndex(), req
        ) != null) {
            throw new IllegalArgumentException(
                "Duplicate requestIndex"
            );
        }
    }

    Set<Integer> seen = new HashSet<>();
    for (ReadItem<T> item : output) {
        KeyRequest req = expected.get(item.requestIndex());
        if (req == null ||
            !req.key().equals(item.key()) ||
            !seen.add(item.requestIndex())) {
            throw new IllegalStateException(
                "Unexpected, mismatched or repeated result"
            );
        }
    }

    if (seen.size() != expected.size()) {
        throw new IllegalStateException("Missing result positions");
    }
}
```

The validator does not require output order to match input order; it verifies **correlation identity**. To return API responses in exact input order, sort outputs by `requestIndex` **provided** those indices faithfully reflect the request order without mixing other requests.

### 9.2. Reassembling Chunks Without Losing Original Indices

A 2,500-key batch might split into 25 chunks of 100 keys each. Never reset `requestIndex` to `0..99` per chunk and concatenate, because indices collide across chunks. Preserve the original index in the DTO.

```text
Global requestIndex:      0 ... 99 | 100 ... 199 | ... 2400 ... 2499
Chunk index (internal):   0       | 1           | ... 24
Driver operation index:   0 ... 99 | 0 ... 99    | ... 0 ... 99
```

When a driver reports an error at `driverOperationIndex=17` in chunk 4, look up the original position from the **preserved mapping** (`chunkRequests.get(17).requestIndex()`) rather than multiplying, especially if invalid or duplicate inputs were filtered out.

## 10. Are Multi-Key Reads Point-in-Time Consistent?

Not necessarily. Example:

```text
T0: Product A costs 100; Product B costs 200
T1: application reads Product A
T2: system updates both products via independent operations
T3: application reads Product B
```

The result may include A from before T2 and B from after T2. Returning both in one Java response **does not guarantee snapshot isolation**. Even for a single multi-key query, consistency semantics depend on the engine and read configuration; never assume it provides full transaction snapshot guarantees.

If business rules require a consistent dataset:

- Define the **consistency unit** explicitly (single document, single-store transaction, or versioned snapshot).
- In MongoDB, evaluate sessions/transactions and matching read concerns for multi-document consistency, trading off latency and transaction limits.
- In Redis, distinguish single-command atomicity from multi-step reads; never infer a snapshot spanning Redis and MongoDB.
- In Cassandra, per-read/write consistency is part of design; reading multiple partitions does not form a transactional snapshot.
- In Neo4j, use transactions within the same database when needed, without expecting cross-store snapshots.

For features tolerating slight lag like caches or recommendations, multi-source results are fine if allowed staleness is advertised. For locking prices or deducting balances, verify against the authoritative source within an appropriate atomic boundary.

## 11. Multi-Key Writes: Distinguishing Evidenced Outcomes

### 11.1. Five Situations Not to Confuse

| Situation | What to report | Why |
| --- | --- | --- |
| Server acknowledges write and condition matched | `APPLIED` | Evidence confirms success at the chosen acknowledgment level |
| Version condition mismatched | `CONFLICT` | Command ran, yet refused to apply the change |
| Schema/validation invalid prior to sending | `REJECTED` | Known never to have been sent for write |
| Server explicitly reports refusal/failure to apply | `FAILED` | Evidence proves operation was rejected/unapplied |
| Client times out or disconnects after sending | `UNKNOWN` | Insufficient evidence regarding commit |

`APPLIED` does not mean every cluster replica persisted the write or every cache/projection has synced. Acknowledgment scope depends on driver, topology, write concern, or consistency level.

### 11.2. Why Retries Can Introduce Extra Side Effects

Suppose `INCR counter` succeeds on the server, yet the response is lost. Retrying `INCR` increments twice. Likewise, retrying an `INSERT` that generates a fresh ID per attempt creates two records.

For safe retries, consider:

- Using stable **operation IDs** so server/adapter recognizes the same business intent.
- Using deterministic keys, optimistic locking, and version-guarded writes.
- Using immutable `eventId`s and idempotent consumers for events.
- Reading state or durable outcome records before deciding what needs retrying.
- Bounding retries with backoff and an overall deadline; avoid stacking retries across driver, adapter, application, and gateway unexpectedly.

No single idempotency mechanism suits all writes. **Value overwrites**, **counter increments**, and **order creation** require distinct policies.

### 11.3. Reconciling After Indeterminate Failures

If a write with `operationId=req-123` returns `UNKNOWN`, an appropriate workflow is:

```mermaid
flowchart TD
    Start["Write result UNKNOWN"] --> Check["Read state / operation record"]
    Check --> Exists{"Operation already applied?"}
    Exists -->|Yes| Applied["Return APPLIED / stored outcome"]
    Exists -->|No, with proof| Retry{"Safe to retry?"}
    Exists -->|Insufficient proof| Pending["Keep UNKNOWN; controlled reconcile/retry"]
    Retry -->|Yes| Send["Retry with same operationId"]
    Retry -->|No| Escalate["Escalate for business handling"]
    Send --> Check
```

Re-reading a single field does not always prove *your* operation ran, especially under concurrent writes. For instance, a product name of `"X"` could have been written by **another request**. When strict proof is required, persist `operationId`/version and verifiable outcomes within a suitable transaction boundary.

## 12. Designing Java APIs for Multi-Key Operations

Ports should express explicit contracts instead of returning bare `List<T>` without metadata:

```java
public interface ProductBatchReader {
    List<ReadItem<Product>> findByIds(List<KeyRequest> keys);
}

public interface ProductBatchWriter {
    BatchWriteReport write(List<WriteRequest> requests);
}

public record BatchWriteReport(
    List<WriteItem> items,
    int applied,
    int rejected,
    int conflict,
    int unknown
) {}
```

Summary counts **must be computed from the final item list**, never by taking a raw `modifiedCount` and treating it as successful items.

Align on these questions upfront:

- Is exceeding size limits a full-request error or chunked by the adapter?
- When one chunk fails, are outcomes from other chunks still returned?
- Should per-item `FAILED` be returned, or should the entire batch throw an exception?
- Does the adapter auto-retry, and under what exact conditions?
- Does output guarantee one item per input or one item per **unique key**?
- Are results returned in input order or only correlated via `requestIndex`?

Never force application services to decode driver-specific `BulkWriteError`, `KeyValue`, `Row`, or `Record` types directly. Adapters translate them into a unified, semantically accurate contract.

### 12.1. Illustrative HTTP Response Design

```json
{
  "batchId": "b-2026-001",
  "items": [
    {
      "requestIndex": 0,
      "key": "P-10",
      "status": "APPLIED"
    },
    {
      "requestIndex": 1,
      "key": "P-99",
      "status": "NOT_FOUND"
    },
    {
      "requestIndex": 2,
      "key": "P-20",
      "status": "UNKNOWN",
      "errorCode": "WRITE_ACK_TIMEOUT"
    }
  ]
}
```

This JSON is **illustrative**, showing `NOT_FOUND` for updates requiring an existing target. Real systems may return HTTP `200` when batch processing finished, `202` when continuing asynchronously, or other contract-defined codes; the overall HTTP status never replaces per-item status. Never expose driver messages or secrets inside `errorCode`.

## 13. Performance: Batch Size, Concurrency, and Database Load

### 13.1. Chunking Is About More Than Element Count

100 large documents can weigh more than 2,000 short IDs. Bounds to measure include:

| Bound | Considerations |
| --- | --- |
| Keys per batch | Parsing cost, wire size, memory, API limits |
| Total request/response bytes | Document/JSON sizes, buffers, serialization |
| In-flight requests | Threads/connections/pools, event loops, server queues |
| Query/transaction duration | Pool wait, locking, retries, p99 latency |
| Selectivity/indexes | MongoDB `$in`, Neo4j `Product.id`, Cassandra partitions |
| Key distribution | Hot keys/partitions and fan-out across cluster nodes |

Tune batch sizes using representative workloads, starting with smaller chunks and increasing only when metrics prove gains. No universal "batch of 1,000 is always best" rule exists.

### 13.2. Easy-to-Verify Estimation Formula

Suppose you need to read **4,000 keys** in chunks of **100 keys**:

```text
Chunk count = ceil(4,000 / 100) = 40
```

Dispatching all 40 chunks concurrently can queue up to 40 simultaneous requests and saturate pools or nodes. Capping at **4 concurrent chunks** keeps at most four chunks in flight at that layer; total duration may lengthen slightly while stability improves.

This estimates work units only, not exact latency, because drivers route and execute differently. Measure P95/P99 latency, CPU/I/O load, queuing, retries, pool wait, and throughput across batch size and concurrency settings.

### 13.3. Bounded Fan-Out and Backpressure

Pattern applicable to Cassandra, Redis pipelines, or multi-key graph queries:

1. Carry `requestIndex` and `operationId` on every item.
2. Chunk inputs by both item count **and** total byte size.
3. Dispatch at most `N` concurrent tasks with time limits.
4. Collect each task's result into its index slot; record per-item/chunk errors.
5. Retry only safe operations; never resend a whole batch after partial application without idempotency.
6. Return a report covering every slot; unverified writes after timeout become `UNKNOWN`.

When the application shuts down mid-batch, track which work was acknowledged and persist remaining work if tasks must resume after restart.

## 14. Handling Queries Across Storage Models

Access-path summary:

| Multi-key requirement | Redis | MongoDB | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Multi-ID read | `MGET` within supported scope; positional output | `$in`, build map by `_id` | Point reads by partition key; bounded async | `UNWIND` + `OPTIONAL MATCH` + `idx` |
| Missing key | Position returns nil | Absent from result set | Point read returns no row | `OPTIONAL MATCH` yields null |
| Duplicate key | `MGET` returns per position | `$in` does not duplicate rows per input | Fan-out or reconstruct per input | `UNWIND` keeps each input if cardinality holds |
| Multi-key write | `MSET` or pipeline depending on TTL/slot/atomicity | `bulkWrite`, ordered/unordered, transaction if needed | Prepared async writes; batch only for specific reasons | `UNWIND`/transactions in chunks |
| Write correlation | Command outcome or per-future; no implicit per-key ACK | Error index + summary + readback/operation ID | Per-future ACK, consistency, and ID | Per-input `idx`, transaction commit, version |
| Atomic boundary | Single command/slot per Redis semantics | Single document or MongoDB transaction | Per Cassandra operation/batch semantics; no global snapshot | Single Neo4j transaction in database |
| Performance risks | Cross-slot, oversized keys, queuing | Overlarge `$in`, missing index | Excessive fan-out, hot partitions | High-cardinality queries, long transactions |

This table aids selection, **not** a substitute for checking specific driver APIs and cluster configurations.

## 15. Security, Logging, and Sensitive Data

Bulk APIs are prone to abuse or resource exhaustion because a single request triggers many operations. Enforce:

- **Caps on key count and payload size**, rate limits, and caller quotas.
- **Per-item authorization checks**, especially when a batch contains keys across tenants. Passing API-level auth does not mean every ID is readable.
- **Tenant scoping inside keys/query predicates** whenever the data model requires it, rather than filtering post-read if exposure risk exists.
- **Avoid logging full lists of sensitive IDs**; log `batchId`, per-status counts, duration, classified error codes, and a trace ID.
- **Never leak driver internals in HTTP responses**; keep internal errors and URIs/secrets inside protected monitoring.
- **Guard against redundant writes** using operation IDs and audit trails when mutations need traceability.

If a bulk request holds 10,000 items, logging entire payloads per layer duplicates sensitive data and inflates observability costs. Emit **structured summaries**, retaining only necessary details per policy.

## 16. Practice Exercises

### Exercise A: Out-of-Order Reads from MongoDB

Input:

```text
[P-3, P-9, P-3, P-1]
```

`$in` query returns:

```text
[Document(P-1), Document(P-3)]
```

Construct the four-position output and explain why you must not zip by `output[i]`.

**Suggested solution:**

```text
[0] P-3 -> FOUND(P-3)
[1] P-9 -> NOT_FOUND
[2] P-3 -> FOUND(P-3)
[3] P-1 -> FOUND(P-1)
```

Build an `_id -> document` map for correlation, then iterate over the original input list.

### Exercise B: Write Batch Timeout

Three write requests:

```text
[0] P-1, op-101, expectedVersion=3
[1] P-2, op-102, expectedVersion=8
[2] P-3, op-103, expectedVersion=1
```

The driver reports a network error after sending the batch without full confirmation. Can you report all three as `FAILED` or `APPLIED`? Design a reconciliation flow.

**Suggested solution:** per-item outcomes cannot be determined yet; assign `UNKNOWN` to unverified positions. Query `operationId` or authoritative version/state via a reliable path, retrying only operations with safe idempotency/preconditions. Some items may resolve to `APPLIED` or `CONFLICT` after reconciliation; still-ambiguous items stay `UNKNOWN` for further handling.

### Exercise C: Cassandra with 5,000 Keys

Given a table keyed by `product_id`, the app must read 5,000 products together. Why can spawning 5,000 futures immediately cause trouble? Outline an algorithm with bounded concurrency, `requestIndex` preservation, and result aggregation.

**Hint:** split into chunks, cap in-flight requests at N, prepare CQL once outside the loop, map outcomes by index, and distinguish `NOT_FOUND`/`FAILED`. Measure tail latency before raising N.

### Exercise D: Neo4j Returning Duplicate IDs

A Cypher `UNWIND` + `OPTIONAL MATCH` returns two rows for the same `requestIndex`. What are possible causes? Why does a uniqueness constraint on `Product.id` make the contract easier to enforce?

**Hint:** either multiple nodes share the ID, or the query expands across a one-to-many relationship multiplying rows. Queries must enforce proper cardinality (constraint, aggregation, or collecting per input) before mapping to a single `ReadItem`.

### Exercise E: Writing Contract Tests

Write unit/contract tests covering:

- Empty input read: issues zero unnecessary commands, returns empty list.
- Duplicate key read: produces outcomes for all positions.
- MongoDB returning records out of order: correlates accurately.
- Missing single key: `NOT_FOUND`, not `FAILED`.
- Redis GET/MGET timeout: errors or falls back per policy; never treated unconditionally as cache miss.
- Bulk write with version conflict: never reported as `APPLIED`.
- Lost write ACK: `UNKNOWN` and reconciliation path.
- Multi-chunk merge: never duplicates or drops `requestIndex`.
- Neo4j returning multiple rows for one index: detects cardinality violation.

These tests verify the **caller-observable contract**, rather than mirroring implementation details.

## 17. Key Takeaways

- **One input must yield one outcome** whenever the API promises per-request results; keep `requestIndex` and `key` for correlation.
- **Multi-key reads do not guarantee input ordering:** MongoDB `$in` and Neo4j `MATCH ... IN` do not preserve input order automatically. Redis `MGET` aligns positionally within valid command scope.
- **Duplicate keys and missing keys are orthogonal concerns:** deduplicating reads saves load, yet outcomes must still be reconstructed per requested position.
- **Bulk/pipelining is not a transaction:** call something atomic only when the exact engine/transaction boundary guarantees it for the target data scope.
- **Writes have an unknown state:** post-send timeouts leave commit status unclear; use `UNKNOWN`, operation IDs, idempotency, and reconciliation.
- **Never infer individual item success from aggregate counts:** MongoDB bulk summaries, Cassandra consistency ACKs, or pre-commit Cypher `RETURN` rows are insufficient for all business classifications.
- **Bound batch sizes and concurrency**, check per-item authorization, normalize error codes, and monitor latency, queues, and retries for operational stability.
