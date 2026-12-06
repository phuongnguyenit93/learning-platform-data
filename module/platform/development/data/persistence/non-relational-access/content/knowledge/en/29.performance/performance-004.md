# Avoiding N+1 Queries and Batching Operations Where Beneficial

## 1. A Shipment Tracking Page Can Accidentally Hit Databases Hundreds of Times

Suppose a Java API returns 100 shipments for a customer. Each shipment needs:
- Basic information in MongoDB.
- Real-time status cached in Redis.
- The latest scan event in Cassandra.
- The next hub in the Neo4j graph.

A straightforward but dangerous implementation:

```java
List<ShipmentDto> result = new ArrayList<>();

for (Shipment shipment : pageOfShipments) {
    String status = redis.getStatus(shipment.id());
    ScanEvent lastScan = cassandra.latest(shipment.id());
    String nextHub = neo4j.nextHub(shipment.id());

    result.add(new ShipmentDto(
        shipment.id(), status, lastScan, nextHub
    ));
}
```

If fetching the initial list takes **one** query, and then each record triggers three secondary queries, the total number of accesses can reach:

\[
Q(N) = 1 + 3N
\]

With `N=100`, that is **301 operations** from a single HTTP request. Latency and load scale with page width even when each individual query appears fast. As concurrent users increase, thousands of tiny queries can exhaust connection pools or overload NoSQL coordinators.

The lesson **"Avoiding N+1 Queries and Batching Operations Where Beneficial"** belongs to the **Performance** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module examines how Java accesses document, key-value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j; practicing driver selection, read/write design, and evaluating indexes, consistency, transactions, scaling, and error handling.

**Learning objectives:**
1. Identify N+1 patterns in services, mappers, GraphQL resolvers, ORM-like repositories, and per-item writes.
2. Measure real cost via query count, round-trip time (RTT), bytes, CPU, p95/p99, and connection pool pressure.
3. Reduce accesses through **multi-get, keyset fetch, projection, precomputed read models, bounded parallelism, and batching**.
4. Understand why batching is **not always better**, especially with non-selective queries, scattered keys, or large transactions.
5. Write Java code that joins results by key, preserves order, and handles duplicates, missing items, and tenant isolation.
6. Distinguish `bulkWrite`, Redis `MGET`/pipelining, Cassandra `BATCH`/async fan-out, and Neo4j `UNWIND`/`collect`.
7. Design timeouts, retries, partial failures, idempotency, backpressure, and benchmarks before optimizing.
8. Create hands-on exercises and tests proving data correctness, not merely reduced query counts.

**Guiding principle:** avoiding N+1 is about optimizing **access patterns and end-to-end cost**, not blindly packing as many statements as possible into one request.

## 2. Exact Definition of N+1 and Its Variants

N+1 occurs when fetching a set of `N` elements triggers `N` additional per-element accesses, often hidden deep inside mappers, callbacks, or repositories.

```mermaid
flowchart TD
    A[HTTP GET list of 100 shipments] --> B[MongoDB find 100 shipments]
    B --> C{for each shipment}
    C --> D[Redis GET status]
    C --> E[Cassandra SELECT latest scan]
    C --> F[Neo4j lookup next hub]
    D --> G[Assemble ShipmentDto]
    E --> G
    F --> G
    G --> H[HTTP response]
```

Common variants:

| Pattern | Symptom | Commonly seen in |
| --- | --- | --- |
| **Read hydration N+1** | Fetch list of IDs, then `findById` for each ID | MongoDB, Redis, Neo4j |
| **Nested resolver N+1** | Each field resolver calls the DB separately | GraphQL, REST mappers |
| **Write N+1** | Sequential `save()` or `updateOne()` in a loop | Migrations, backfills, imports |
| **Nested graph N+1** | Read nodes then query neighbors per node | Neo4j graph endpoints |
| **Partition fan-out** | Query each Cassandra partition to return one shared page | Cassandra, wide-column |
| **Cache lookup N+1** | `GET` per key despite `MGET` or pipeline support | Redis |
| **Duplicate-key amplification** | The same ID appearing 100 times causes 100 identical queries | Any store |
| **Hidden lazy loading** | Accessing a property triggers I/O invisible to the caller | Mappers, persistence wrappers |
| **Recursive N+1** | One parent query triggers N child queries, each spawning M more | Graph/recursive services |

A single request can suffer **multi-level N+1**. If each shipment has 20 line items and the service queries the SKU for each item, the total can become `1 + N + N × 20` instead of a few batched lookups.

### 2.1. Not Every Case with N Queries Is an N+1 Bug

Some workloads must read **N independent partitions** because the Cassandra partition model does not support merging them into a single good query. In that case, the target may be **bounded asynchronous concurrency** rather than one giant `IN` clause. Do not label every legitimate fan-out as an error to be eliminated at all costs.

N+1 deserves attention when:
- Repeated queries arise **from application loop structure** rather than a measured business requirement.
- An appropriate fetch/batching mechanism exists that preserves semantics.
- Query count grows with input size and contributes heavily to latency/load.
- Batching/prefetching/read models can cut RTT/connection overhead **without introducing larger costs elsewhere**.

### 2.2. Switching from Sequential to Parallel Does Not Eliminate N+1

```text
Sequential:
GET key1 -> wait -> GET key2 -> wait -> ... -> GET key100

Parallel:
launch 100 GET calls at once -> await all
```

Parallelism can reduce **latency for a single request**, yet it still issues 100 commands, 100 results, and potentially 100 in-flight operations. With 500 concurrent HTTP requests, you can generate **50,000 operations** and saturate the backend.

The right solution depends on whether valid multi-key commands exist, partitioning/slots, indexes, concurrency bounds, and desired consistency.

## 3. Cost Model: Reducing Round Trips Is Not an Absolute Optimum

Roughly model a single DB call:

\[
T_{\text{call}} \approx T_{\text{RTT}} + T_{\text{server}} + T_{\text{transfer}} + T_{\text{client}}
\]

If `N` queries run sequentially after an initial list query:

\[
T_{\text{sequential}} \approx T_{\text{initial}} + \sum_{i=1}^{N} T_i
\]

If a valid multi-get is possible:

\[
T_{\text{batch}} \approx T_{\text{RTT}} + T_{\text{server-batch}} + T_{\text{transfer-all}} + T_{\text{decode-all}}
\]

Batching yields high gains when **RTT/per-request overhead is large relative to server work**, and the element count is modest enough for the server to handle efficiently. However, if a batch spikes `T_server-batch`, transfer/JSON/GC, or lock contention, `T_batch` can exceed the old approach.

### 3.1. Illustrative Calculation, Not a Benchmark

Assume fixed RTT of `4 ms` and server CPU/DB work per key of `0.2 ms`:

| Approach | Idealized estimate |
| --- | --- |
| 100 sequential GETs | `100 × (4 + 0.2) = 420 ms` |
| 1 MGET for 100 keys | `4 + 100 × 0.2 = 24 ms` |
| 100 parallel GETs, concurrency 10 | At least ~`10 × 4.2 = 42 ms` given sufficient capacity |
| Huge MGET, server 100,000 keys | Can raise CPU, memory, response bytes, and tail latency; cannot extrapolate from the formula above |

This is a simplified model to explain mechanics, **not a measurement of MongoDB/Redis/Cassandra/Neo4j**. Real factors include serialization, packet size, network jitter, disk cache, server queues, node distribution, and in-flight contention.

### 3.2. Three Quantities Not to Confuse

- **Latency**: time for one request or one DB operation to complete (especially p95/p99).
- **Throughput**: requests or items processed per second under a given load.
- **Efficiency**: CPU/IO/heap/network/connection cost per operation/business transaction.

A change can reduce latency for one HTTP request while **reducing system-wide throughput** by firing many queries concurrently. Evaluate all three alongside error rate and correctness.

### 3.3. Query Count Is a Signal, Not the Sole Goal

A `JOIN/$lookup` or `UNWIND` scanning too much data can cost more than 100 indexed queries. Cutting query count from 101 to 1 while raising p99 from 100 ms to 1,500 ms **is not a success**.

## 4. Detecting N+1 from Traces and Metrics

An illustrative trace:

```text
HTTP GET /shipments?limit=100
  MongoDB find tenant=SHOP-A limit=100             12 ms
  Redis GET status:S-1                               4 ms
  Cassandra SELECT latest scan S-1                   7 ms
  Neo4j MATCH next hub S-1                           9 ms
  Redis GET status:S-2                               5 ms
  Cassandra SELECT latest scan S-2                   8 ms
  Neo4j MATCH next hub S-2                          10 ms
  ...
  300 child storage spans
```

Attach `requestId` / safe trace context to count queries per HTTP request without logging raw personal data or secrets in span attributes.

| Metric | What it helps detect |
| --- | --- |
| `db_calls_per_request` | Direct N+1 indicator; p50/p95/max distribution |
| `db_calls_by_operation` | Which query type repeats most often |
| `db_unique_keys_per_request` | Whether duplicate keys can be deduplicated |
| `db_batch_keys_requested/returned` | Batch efficiency and missing counts |
| `db_batch_bytes` | Are requests/responses too large? |
| `db_read_amplification` | Rows examined/returned, bytes scanned/returned |
| `db_connection_pool_in_use/wait` | Pool saturation caused by fan-out? |
| `db_query_latency_p95/p99` | Does tail latency rise due to batching? |
| `request_latency_p95/p99` | User-facing impact |
| `db_errors/timeouts/retries` | Failure rate under higher load |
| `JVM heap/GC/event_loop_blocking` | Memory/execution overhead |
| `cache_hit/miss/eviction` | Which lookups belong in cache? |
| `partition_hotspot/throttling` | Concentrating into an overloaded partition/hub |

A query repeating the **same fingerprint** many times within one trace, differing only by ID parameter, is a strong N+1 signal. However, fingerprints may contain collection/table/Cypher names and must not record raw queries with PII or sensitive parameters.

### 4.1. Defining Thresholds per Use Case

For example: a list endpoint capped at 100 shipments has a budget of `<= 5 storage operation groups` on the normal path; this is not a hard rule for every endpoint. With Cassandra requiring multiple partitions, a budget might be `<= 100 async reads with concurrency <= 16`; in that case, measure bottlenecks and consider a read model.

Set budgets per API and workload rather than enforcing a blanket "max three queries" rule across all stores.

## 5. Prioritized Strategies for Eliminating N+1

1. **Reduce data needs**: have the API fetch only truly needed fields instead of hydrating every relation.
2. **Change the read model**: denormalize, embed in documents, or build a materialized projection aligned with the access pattern if freshness and updates can be managed.
3. **Batch keys**: deduplicate IDs and read via multi-get, `$in` filters, `UNWIND`/collect, or appropriate batch loaders.
4. **Reduce round trips**: pipeline independent commands without treating pipelining as a transaction if it is not one.
5. **Bound fan-out when batching is impossible**: distinct Cassandra partitions, specialized graph queries; cap concurrency, timeouts, and queues.
6. **Request-scoped/hot-data caching**: avoid repeating the same key; enforce invalidation, TTL, and tenant isolation.
7. **Adjust the endpoint**: pagination/cursors, event streaming, or adding read indexes when requesting overly large sets.
8. **Benchmark and verify**: query plans, CPU, p99, memory, and errors before/after changes.

| Need | Preferred tool | What not to use automatically |
| --- | --- | --- |
| N Mongo documents by IDs | `$in` on indexed key + projection, or sliced bulk reads | A single `$in` with hundreds of thousands of IDs |
| N Redis string keys in same slot | `MGET`, or `HMGET` within one hash | `KEYS *` in production |
| N independent Redis commands | Bounded pipelined batches | Treating a pipeline as an atomic transaction |
| N Cassandra partitions | Bounded async reads / token-aware driver | A giant logged `BATCH` to "speed up" reads/writes |
| N Neo4j nodes/relationships | One `MATCH WHERE id IN` or `UNWIND $rows` with index | Thousands of per-node queries |
| N nested GraphQL resolvers | Request-scoped DataLoader / bulk endpoint | Global cache without tenant scoping |
| N writes to same collection | Bounded MongoDB `bulkWrite` with error mapping | Assuming all ops are atomic together |
| Large ETL | Chunks/pages/cursors + checkpoints & idempotency | `collectList()` loading everything into RAM |

## 6. Batching Lookups Must Preserve Identity, Order, Missing Items, and Isolation

After replacing `N` calls with a bulk lookup, a common bug is **misaligning results**. Databases typically **do not guarantee returning rows in input ID order**, unless the API explicitly states so or you re-order intentionally.

Suppose a list requests `[S-1, S-2, S-1, S-3]`:
- Deduplicate to read `[S-1, S-2, S-3]` once.
- Map results by `shipmentId` (and `tenantId`).
- Preserve order/duplicates in the output response if required by the contract.
- Handle missing `S-2` according to domain policy.
- Never use values returned for another tenant even if `shipmentId` matches.

```java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

record Shipment(
    String tenantId,
    String shipmentId,
    String status
) {}

interface BulkShipmentReader {
    // Returns matching shipments for the authenticated tenant.
    // Does not promise ordering; must have bounded input.
    List<Shipment> findByIds(
        String authenticatedTenantId,
        List<String> ids
    );
}

final class OrderedHydration {
    static List<Shipment> loadPreservingInputOrder(
        BulkShipmentReader reader,
        String tenantId,
        List<String> requestedIds
    ) {
        if (requestedIds == null
            || requestedIds.size() > 100) {
            throw new IllegalArgumentException("too many IDs");
        }

        Set<String> distinct = new LinkedHashSet<>();
        for (String id : requestedIds) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("invalid ID");
            }
            distinct.add(id);
        }

        if (distinct.isEmpty()) {
            return List.of();
        }

        List<Shipment> rows = reader.findByIds(
            tenantId, List.copyOf(distinct)
        );

        Map<String, Shipment> byId = rows.stream()
            .peek(row -> {
                if (!tenantId.equals(row.tenantId())
                    || !distinct.contains(row.shipmentId())) {
                    throw new SecurityException(
                        "Unexpected tenant or ID in result"
                    );
                }
            })
            .collect(Collectors.toMap(
                Shipment::shipmentId,
                Function.identity(),
                (first, second) -> {
                    throw new IllegalStateException(
                        "Duplicate source key"
                    );
                }
            ));

        List<Shipment> ordered = new ArrayList<>();
        for (String id : requestedIds) {
            Shipment row = byId.get(id);
            if (row != null) {
                ordered.add(row);
            }
        }
        return List.copyOf(ordered);
    }
}
```

**Contract in this example:** IDs with no result are **omitted**. Another API might need to return `List<Optional<Shipment>>` matching input length or a 404 error; choose intentionally. Never silently assign `status="UNKNOWN"` on a database timeout error.

### 6.1. Never Merge Keys Across Different Tenant Namespaces

If shipment IDs are unique only within a tenant, the cache/batch key must be `(tenantId, shipmentId)`, not `shipmentId` alone. A global DataLoader or cache keyed solely by ID risks leaking tenant A's data to tenant B.

### 6.2. Batch Sizes Must Be Capped

Scaling from `100` IDs to `10,000` or `1,000,000` requires **splitting into slices** bounded by key count, bytes, and response budget. An oversized bulk call can exceed BSON/RESP/request payload limits, trigger timeouts, or spike GC. Any API accepting an ID list from a client must validate element count **before** constructing a batch.


## 7. MongoDB: Use `$in` on an Indexed Key Instead of `findById` in a Loop

Suppose you need statuses for 100 shipments. One query can take the set of IDs:

```javascript
db.shipments.find(
  {
    tenantId: "SHOP-A",
    shipmentId: { $in: ["S-101", "S-102", "S-103"] }
  },
  {
    _id: 0,
    tenantId: 1,
    shipmentId: 1,
    status: 1,
    sourceVersion: 1
  }
);
```

Suggested index for this pattern:

```javascript
db.shipments.createIndex(
  { tenantId: 1, shipmentId: 1 },
  { unique: true }
);
```

A single `$in` can replace 100 `findOne` calls, but it is not automatically fast without a matching index, if the ID set is too large, or if full documents must be read. Use `explain("executionStats")` to measure `totalKeysExamined`, `totalDocsExamined`, index/collection scans, returned docs, and latency.

### 7.1. Java MongoDB Sync Driver: Bounded List Read

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import org.bson.Document;

final class MongoBulkShipmentReader {
    private final MongoCollection<Document> collection;

    MongoBulkShipmentReader(
        MongoCollection<Document> collection
    ) {
        this.collection = collection;
    }

    List<Document> findByIds(
        String authenticatedTenantId,
        Collection<String> ids
    ) {
        if (ids == null || ids.size() > 200) {
            throw new IllegalArgumentException("too many IDs");
        }

        List<String> distinct = List.copyOf(
            new LinkedHashSet<>(ids)
        );
        if (distinct.isEmpty()) {
            return List.of();
        }

        return collection.find(Filters.and(
                Filters.eq("tenantId", authenticatedTenantId),
                Filters.in("shipmentId", distinct)
            ))
            .projection(Projections.fields(
                Projections.include(
                    "tenantId", "shipmentId",
                    "status", "sourceVersion"
                ),
                Projections.excludeId()
            ))
            .into(new ArrayList<>());
    }
}
```

**Notes:**
- Validate that all IDs are non-`null` before `List.copyOf` and before calling the DB; this example focuses on limits and driver APIs.
- Obtain the tenant from a verified authentication context; never use raw user input for access control.
- `$in` response order is **not guaranteed** to match input order; map by ID as shown in section 6.
- A huge `$in` still consumes BSON bytes, parse/planning/query memory, and response bandwidth; slice into batches when exceeding the request budget.
- Use projections to fetch only needed fields; a covered query may be achieved when all predicates/returned fields are satisfied by an appropriate index.
- Do not equate an `empty result` with a timeout or authorization failure.
- `MongoCollection` and `MongoClient` lifecycles should be managed at application level; avoid creating a client per item.

### 7.2. `$lookup` Consolidates Calls but Can Still Create Heavy Server Fan-Out

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A", status: "ACTIVE" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 50 },
  {
    $lookup: {
      from: "tracking_latest",
      let: { tid: "$tenantId", sid: "$shipmentId" },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$tenantId", "$$tid"] },
                { $eq: ["$shipmentId", "$$sid"] }
              ]
            }
          }
        },
        { $project: { _id: 0, status: 1 } }
      ],
      as: "tracking"
    }
  }
]);
```

`$lookup` pushes join work onto the server; it **does not make joins free**. Measure the explain plan, indexes on the foreign collection, lookup candidate counts, memory/sharding cost, and result bloat. Limit the page before `$lookup` when semantics allow.

If you only need the latest event for a shipment with millions of events, avoid looking up all events and calling `get(0)` in Java. Consider an index-backed sort/limit pipeline or a `tracking_latest` projection updated via CDC.

### 7.3. Batching Does Not Create a Distributed Snapshot

Consolidating 100 MongoDB reads into one `$in` still requires appropriate read concerns/transactions when business logic demands it. Combining results with Redis/Cassandra/Neo4j means reading across different points in time; parallel calls or ID batching do not create cross-store transactions. Use `sourceVersion`, watermarks, and reconciliation if responses tolerate eventual consistency.


## 8. MongoDB `bulkWrite`: Reducing Round Trips for Batchable Writes

A loop writing each event individually generates many requests:

```java
for (EventInput event : events) {
    collection.insertOne(toDocument(event));
}
```

For **immutable event records** with deterministic IDs, you can consolidate into a bounded bulk write:

```java
import java.util.ArrayList;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

record EventInput(
    String eventId,
    String tenantId,
    String status
) {}

final class MongoEventBulkWriter {
    private final MongoCollection<Document> collection;

    MongoEventBulkWriter(
        MongoCollection<Document> collection
    ) {
        this.collection = collection;
    }

    void writeChunk(List<EventInput> events) {
        if (events == null || events.size() > 500) {
            throw new IllegalArgumentException(
                "chunk too large"
            );
        }
        if (events.isEmpty()) {
            return;
        }

        List<WriteModel<Document>> ops = new ArrayList<>();
        for (EventInput event : events) {
            // Immutable insert-if-absent example.
            // Ensure _id is unique within the relevant namespace.
            Document onInsert = new Document()
                .append("tenantId", event.tenantId())
                .append("status", event.status());

            ops.add(new UpdateOneModel<>(
                Filters.eq("_id", event.eventId()),
                new Document("$setOnInsert", onInsert),
                new UpdateOptions().upsert(true)
            ));
        }

        collection.bulkWrite(
            ops,
            new BulkWriteOptions().ordered(false)
        );
    }
}
```

This example only fits **insert-if-absent for immutable events**; do not use it to "update latest status" while ignoring `sourceVersion`, and do not use an `eventId` that can collide across tenants in a shared collection. `matchedCount` on a record with the same ID but a different payload can hide corruption; the system should verify payload/version conflicts when required by the contract.

### 8.1. Ordered and Unordered Are Not the Same

| Mode | On command error | When to use |
| --- | --- | --- |
| `ordered(true)` (default) | Halts subsequent operations per contract upon a write error | When ordering dependencies exist |
| `ordered(false)` | Continues valid operations; server may reorder/execute in parallel | Independent, idempotent operations |
| Bulk inside a supported transaction | Has transaction semantics per backend/version | When atomicity is needed and its cost/limits have been measured |

**`bulkWrite` is not inherently an atomic transaction across the whole batch.** If an unordered bulk encounters a partial error, part of the batch has committed while part has not. Retrying the whole chunk can create duplicate effects if using `$inc`, pushing events, or sending external notifications.

MongoDB has `maxWriteBatchSize`, BSON request byte limits, and driver splitting; server maximums **are not** recommended chunk sizes for every application. Typically start with a moderate batch sized by bytes/latency and benchmark.

### 8.2. Do Not Let Unordered Execution Alter Business Ordering

```text
Operation 1: SET shipment.status=IN_TRANSIT
Operation 2: SET shipment.status=DELIVERED
```

If operations can be reordered, status can regress. Use conditional version predicates/atomic updates or serialize per entity when needed. Updating status from event versions requires an idempotency key and last-applied state; `bulkWrite` is only a transport mechanism for commands.

### 8.3. Handle Both Write Errors and Write-Concern Errors

A bulk write can fail at individual operations or with write-concern/failover errors. Losing an ACK on the network after the server commits leaves the outcome **unknown**. For resumable ETL, checkpoint only through the **contiguous prefix** with confirmed effects; in an unordered bulk with a gap at E453 while E454 committed, the checkpoint must not jump past E453.

Choose ordered or unordered based on correctness and latency, not solely on peak benchmark numbers.


## 9. Redis: `MGET`, `HMGET`, and Pipelining Do Not Share the Same Semantics

A screen needing 100 statuses via 100 sequential `GET` calls pays many RTTs. Redis offers different mechanisms:

| Need | Solution | Notes |
| --- | --- | --- |
| N string keys | `MGET key1 ... keyN` | Returns values in input order, `nil` for missing keys |
| N fields of **one hash** | `HMGET hash field1 ... fieldN` | Do not use HMGET to read 100 different hashes |
| N heterogeneous/independent commands | Bounded pipelining | Cuts RTT, **not automatically atomic** |
| Commands needing isolation from interleaved clients | `MULTI/EXEC` or Lua when appropriate | Distinct transaction semantics and cluster slot rules |
| N keys in Redis Cluster | Same-slot `MGET` or bounded client scatter/gather | `CROSSSLOT` error for cross-slot multi-key commands |
| Auditing keyspace | Cursor-based `SCAN` | Not a snapshot; may yield duplicate keys |

### 9.1. `MGET` Preserves Positions, and `nil` Is Part of the Result

```redis
SET tracking:{SHOP-A}:S-101 DELIVERED
SET tracking:{SHOP-A}:S-103 IN_TRANSIT
MGET tracking:{SHOP-A}:S-101 tracking:{SHOP-A}:S-102 tracking:{SHOP-A}:S-103
```

The result has three positions matching the request order:

```text
["DELIVERED", nil, "IN_TRANSIT"]
```

Do not strip `nil` values and zip the remaining values against the ID list by index: doing so assigns S-103's `IN_TRANSIT` to S-102. Java clients typically offer APIs returning values in key order or `KeyValue` pairs; verify against your driver release and handle missing entries properly.

`MGET` is a multi-key command executed on the Redis server, distinct from sending 100 `GET` commands in a pipeline. Redis Cluster normally requires multi-key commands to target the **same hash slot**. A hash tag `{SHOP-A}` puts keys into the same slot, but can create a **hot slot** for a large tenant; do not "force every key of a tenant into one slot" if severe hotspots are measured.

### 9.2. Pipelining Cuts Round Trips, Not a Transaction

```text
Without pipeline:
client GET A -> wait -> GET B -> wait -> GET C -> wait

Pipeline:
client GET A
client GET B
client GET C
server replies in order, client consumes replies
```

Pipelining sends multiple commands without waiting for each reply. It reduces network and socket overhead, yet:
- Provides no automatic atomicity or rollback if the second command fails.
- A pipeline of 1,000,000 commands can force Redis and the client to buffer huge reply/command memory.
- Redis Cluster routes by hash slot; a raw pipeline to a single connection does not automatically fan out across nodes.
- If the network drops mid-pipeline, **never assume none of the commands executed**.
- Replaying `INCR` is not idempotent like `SET` with identical data/version.

In Java applications, choose a bounded pipeline batch size and measure `p95 latency`, bytes, server memory, blocked clients, connection pool metrics, and errors. If atomic state mutation is required, use transactions/scripts matching the contract and verify cluster/TTL semantics rather than relying on pipelining.

### 9.3. A Cache Miss Is Not a Backend Error

If Redis is an optional cache:
- `MGET` returns `nil` for 3 out of 100 keys: fall back to the authoritative DB only for those 3 keys, not all 100.
- Redis times out: do not treat all 100 keys as missing; classify the error and apply your degraded-mode policy.
- An entry has a lower `sourceVersion` than required: reject/refill per read-your-writes policy.
- With TTL/eviction, cache misses can be completely normal.
- Never use Redis `KEYS *` to fetch thousands of keys for a real-time request.

### 9.4. Redis Cluster: Group by Slot When Helpful

For same-slot multi-key commands, place hash tags on keys with **strong business affinity** such as `tracking:{S-101}:status` and `tracking:{S-101}:eta`; they share a slot, while other shipments distribute across slots.

If an endpoint needs 100 distinct shipments, use a cluster-aware client to group commands by node/slot with bounded pipelining. Do not funnel an entire tenant onto one hot slot just to use a single `MGET`.


## 10. Cassandra: Multiple Partitions Often Need Bounded Async Fan-Out, Not a Giant `BATCH`

Cassandra is designed around **partition keys and predefined query patterns**. Suppose each shipment has its own partition:

```sql
CREATE TABLE latest_scan_by_shipment (
    tenant_id text,
    shipment_id text,
    event_id text,
    status_code text,
    PRIMARY KEY ((tenant_id, shipment_id))
);
```

Querying a single shipment is simple:

```sql
SELECT event_id, status_code
FROM latest_scan_by_shipment
WHERE tenant_id = ?
  AND shipment_id = ?;
```

If an HTTP request needs statuses for 100 shipments, it may genuinely have to read **100 partitions**. Trying to rewrite this as a huge `IN` over partition keys or a multi-partition CQL `BATCH` is rarely better. CQL `BATCH` groups **mutations**, not `SELECT` statements; logged batches spanning multiple partitions incur coordinator/batchlog overhead and are usually discouraged as a throughput trick.

### 10.1. An Application Can Improve Read Patterns Instead of Batching Queries

- If the UI normally fetches events **per shipment**, partitioning by `(tenantId, shipmentId)` is appropriate.
- If the UI normally fetches 100 shipments in a tenant at once, consider a different read model (such as a page/group projection) while bounding partition size/hotspots and updateability.
- Do not create a tenant mega-partition with millions of shipments just so one `SELECT` serves the list page.
- For multi-partition queries where each query specifies the full partition key, use **bounded asynchronous reads**, monitoring pool saturation and coordinator distribution.
- If a per-tenant list is needed, paginate the list from an appropriate source/index first, then look up only the partitions corresponding to the **resolved page**.

### 10.2. Java Cassandra Driver 4.x: A Window of Up to 16 Concurrent Reads

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

record ShipmentKey(String tenantId, String shipmentId) {}

record LastScan(String eventId, String statusCode) {}

final class CassandraLatestScanReader {
    private final CqlSession session;
    private final PreparedStatement statement;

    CassandraLatestScanReader(CqlSession session) {
        this.session = session;
        this.statement = session.prepare("""
            SELECT event_id, status_code
            FROM latest_scan_by_shipment
            WHERE tenant_id = ?
              AND shipment_id = ?
            """);
    }

    CompletionStage<List<Optional<LastScan>>> readWindow(
        List<ShipmentKey> keys
    ) {
        if (keys == null || keys.size() > 16) {
            throw new IllegalArgumentException(
                "max 16 partitions per window"
            );
        }
        List<CompletableFuture<Optional<LastScan>>> futures =
            new ArrayList<>();

        for (ShipmentKey key : keys) {
            BoundStatement bound = statement.bind(
                key.tenantId(), key.shipmentId()
            );

            CompletableFuture<Optional<LastScan>> one =
                session.executeAsync(bound)
                    .thenApply(result -> {
                        Row row = result.one();
                        return row == null
                            ? Optional.<LastScan>empty()
                            : Optional.of(new LastScan(
                                row.getString("event_id"),
                                row.getString("status_code")
                            ));
                    })
                    .toCompletableFuture();

            futures.add(one);
        }

        CompletableFuture<Void> all =
            CompletableFuture.allOf(
                futures.toArray(new CompletableFuture[0])
            );

        return all.thenApply(ignored ->
            futures.stream()
                .map(CompletableFuture::join)
                .toList()
        );
    }
}
```

**What the code demonstrates:** at most 16 async reads within **one `readWindow` call**, preserving order matching `keys` via the futures list, representing missing rows with `Optional.empty`, and avoiding blocking the caller thread during I/O.

**Limits that must be enforced at the application layer:** 100 keys must be split across multiple windows executed under a system-wide quota; if 1,000 concurrent HTTP requests call `readWindow(16)`, total requests could reach 16,000. You need a **service-wide** bulkhead/semaphore/in-flight budget, driver pooling, and backpressure. `allOf` holds 16 results in memory and a failure in one inner stage fails the combined stage; define an explicit partial-result policy.

Avoid CPU-heavy parsing inside `thenApply` running on driver I/O threads; offload to an appropriate executor if mapping is CPU-intensive. `CqlSession` is reused across the cluster and closed on application shutdown, never created per row.

### 10.3. Cassandra `BATCH` Is Not Meant to Optimize Every Write

```sql
BEGIN BATCH
  INSERT INTO scan_events_by_shipment (
      tenant_id, shipment_id, sequence_no, event_id
  ) VALUES ('SHOP-A', 'S-101', 1, 'E1');
  INSERT INTO scan_events_by_shipment (
      tenant_id, shipment_id, sequence_no, event_id
  ) VALUES ('SHOP-A', 'S-102', 1, 'E2');
APPLY BATCH;
```

If S-101 and S-102 belong to different partitions, a logged batch adds coordinator/batchlog overhead. Cassandra documentation emphasizes that **multiple-partition BATCH is often a performance anti-pattern** when throughput is the goal; sending prepared async statements to distinct partitions with bounded concurrency is usually better.

A single-partition BATCH can make sense when **grouping related mutations** with Cassandra's partition isolation semantics. However, do not infer from the word `BATCH` that it provides SQL transactions with arbitrary read-before-write or multi-partition rollback. Cross-partition unlogged batches can leave partial effects on error.

### 10.4. Paging Is a Different Problem from Batch Fan-Out

`AsyncResultSet.currentPage()` provides only the current page's rows; `fetchNextPage()` loads the next page asynchronously. Increasing page size does not eliminate N+1 if you still query 100 separate partitions. For a single partition with millions of events, paging avoids materializing everything; for 100 partitions, bounded async scatter directly addresses fan-out latency.

## 11. Neo4j: `UNWIND`, Parameterized Lookups, and Returning Enough Info in One Query

Java code looping over 100 shipments and executing `MATCH (s)-[:CURRENT_AT]->(h)` per ID can create an N+1 problem. In Neo4j, packing the ID list into one Cypher query reduces round trips.

### 11.1. Reading Multiple Nodes and Relationships per Request Input

Assuming `:ShipmentProjection` has a unique key on `(tenantId, shipmentId)` and `:Hub` has an explicit identity:

```cypher
UNWIND $requests AS req
OPTIONAL MATCH (s:ShipmentProjection {
    tenantId: $tenantId,
    shipmentId: req.shipmentId
})
OPTIONAL MATCH (s)-[:CURRENT_AT]->(h:Hub)
RETURN
    req.position AS position,
    req.shipmentId AS shipmentId,
    s.status AS status,
    collect(DISTINCT h.hubId) AS hubIds
ORDER BY position;
```

`$requests` has the form:

```json
[
  { "position": 0, "shipmentId": "S-101" },
  { "position": 1, "shipmentId": "S-102" },
  { "position": 2, "shipmentId": "S-101" }
]
```

Notes:
- `UNWIND` generates rows from a list, reducing **client-server query round trips**, without guaranteeing a proportional drop in internal DB lookups.
- `OPTIONAL MATCH` preserves positions for non-existent IDs, with `status=null` when no node exists (if the contract expects a row); do not drop missing items and misalign order.
- `collect(DISTINCT h.hubId)` aggregates relationships; if a shipment has thousands of edges, the response can still grow large.
- `ORDER BY position` preserves result order; `UNWIND` by itself does not guarantee ordering.
- If the input contains duplicate IDs, the query processes them repeatedly. Deduplicate before calling and map back to input order when duplicate processing is unnecessary.
- Enforce tenant isolation on **both** nodes and relationships/hubs when required by the domain. The example above does not automatically block edges pointing to another tenant's hub.
- Ensure proper indexes/constraints and measure with `PROFILE`; `UNWIND` of 100,000 rows in one transaction is not automatically lighter than N small queries.

### 11.2. Java Neo4j Driver: One Parameterized Read Transaction

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

record HubLookup(int position, String shipmentId) {}

record ShipmentHub(
    int position,
    String shipmentId,
    String status,
    List<String> hubIds
) {}

final class Neo4jBatchLookup {
    private final Driver driver;
    private final String database;

    Neo4jBatchLookup(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    List<ShipmentHub> lookup(
        String tenantId, List<HubLookup> input
    ) {
        if (input == null || input.size() > 100) {
            throw new IllegalArgumentException("too many IDs");
        }
        if (input.isEmpty()) {
            return List.of();
        }

        List<Map<String, Object>> params = input.stream()
            .map(item -> Map.<String, Object>of(
                "position", item.position(),
                "shipmentId", item.shipmentId()
            ))
            .toList();

        String cypher = """
            UNWIND $rows AS row
            OPTIONAL MATCH (s:ShipmentProjection {
                tenantId: $tenantId,
                shipmentId: row.shipmentId
            })
            OPTIONAL MATCH (s)-[:CURRENT_AT]->(h:Hub)
            RETURN row.position AS pos,
                   row.shipmentId AS shipmentId,
                   s.status AS status,
                   collect(DISTINCT h.hubId) AS hubIds
            ORDER BY pos
            """;

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeRead(tx ->
                tx.run(cypher, Map.of(
                    "rows", params,
                    "tenantId", tenantId
                )).list(record ->
                    new ShipmentHub(
                        record.get("pos").asInt(),
                        record.get("shipmentId").asString(),
                        record.get("status").isNull()
                            ? null
                            : record.get("status").asString(),
                        record.get("hubIds")
                            .asList(value -> value.asString())
                    )
                )
            );
        }
    }
}
```

This is a **bounded request-scope lookup**. `Session.executeRead` can retry the callback on transient errors; the callback must only read/map, never send emails or write to Redis inside. Close the session after materializing results; never return a raw `Result` object outside a closed transaction.

### 11.3. Neo4j `UNWIND` for Writes Must Be Split into Small Batches

```cypher
UNWIND $rows AS row
MERGE (s:ShipmentProjection {
    tenantId: row.tenantId,
    shipmentId: row.shipmentId
})
SET s.status = row.status;
```

This reduces query round trips from Java, yet:
- Requires unique constraints, version guards, and idempotency on retry.
- A huge list consumes transaction heap/locks and increases latency.
- `CALL { ... } IN TRANSACTIONS OF n ROWS` can split into **inner commits** where supported by the server; it must run in an **implicit/auto-commit transaction**, not inside an explicit managed transaction.
- Inner batches that already committed do not automatically roll back if a later batch fails. Use checkpoints/replay/receipts rather than promising whole-dataset atomicity.

`UNWIND` helps when schema and query plans let the server process many rows cheaply; however, an unbounded deep graph traversal can still explode paths even when sent as a single query.

## 12. GraphQL/DataLoader: Request-Scoped Batching Without Cross-Tenant Cache Leaks

GraphQL resolvers often take this shape:

```text
shipments(pageSize=50)
  shipment 1 -> resolver currentHub -> Neo4j
  shipment 2 -> resolver currentHub -> Neo4j
  ...
  shipment 50 -> resolver currentHub -> Neo4j
```

If every resolver calls `findHub(id)`, N+1 arises easily. A DataLoader collects keys within the same dispatch cycle, calls `loadMany(keys)` once, and caches repeated keys **within the request scope**.

A loader contract:

```java
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CompletionStage;

record TenantShipmentKey(
    String tenantId, String shipmentId
) {}

interface AsyncHubBatchLookup {
    CompletionStage<Map<TenantShipmentKey, String>> lookup(
        Set<TenantShipmentKey> distinctKeys
    );
}
```

When resolvers call `load(K1)`, `load(K2)`, `load(K1)`, the loader batches them into `lookup({K1,K2})` and dispatches map entries back to each key. This is an illustrative interface model, not a specific DataLoader library implementation.

**Risks to avoid:**
- Creating a singleton DataLoader caching across requests using only `shipmentId` as the key: cross-tenant data leak risk.
- Merging too many keys from large pagination; enforce max batch size/bytes.
- A batch loader returning a list that breaks alignment on missing entries.
- Waiting synchronously on `load` inside a callback, preventing the loader from batching dispatches.
- Omitting trace context/authorization per key.
- Caching `null`/failed results indefinitely while the source mutates; define TTL and invalidation.

Even if an API does not use GraphQL, the same principle applies to service-level request-scoped memoization and bulk lookup: **move I/O out of loops** and hydrate DTOs in memory.


## 13. Multi-Layer Fan-Out: Batch by Dependency Graph, Not Blindly

An endpoint might need to:
1. Fetch 50 orders from MongoDB.
2. Extract unique shipment IDs.
3. Fetch latest status from Redis.
4. For misses, read authoritative MongoDB.
5. Fetch route/hub relationships from Neo4j for valid shipments.
6. If expanded details are enabled, load Cassandra scan history **only for 10 selected shipments**.

```mermaid
flowchart LR
    A[Request 50 shipments] --> B[MongoDB get page]
    B --> C[Dedup shipment IDs]
    C --> D[Redis MGET cache]
    D --> E{Misses?}
    E -->|Only missing keys| F[MongoDB authoritative lookup]
    E -->|Hits| G[Merge by key]
    F --> G
    C --> H[Neo4j bounded UNWIND]
    H --> I[Merge by key]
    G --> J[Assemble response]
    I --> J
```

Some reads can execute in parallel when **independent**; others must wait for IDs or authoritative results. Good batching reduces requests, yet cannot put every step into one cross-store transaction across four databases.

### 13.1. Eliminate Unnecessary Lookups First

If an endpoint returns 50 shipment summaries and the client did not request scan history, **do not read Cassandra history for all 50**. Sometimes the most effective N+1 optimization is **not querying that field at all**.

An API supporting `include=route,history` or separate detail endpoints can cut load dramatically. Keep the contract clear so you do not strip a field the UI still needs and turn server latency into 50 client HTTP requests.

### 13.2. Do Not Shift N+1 from the Server Down to the Client

Suppose the Java API eliminates N+1 by returning only shipment IDs, and the frontend then calls `GET /shipments/{id}` 100 times. Total client-server round trips may be even worse. Design bulk endpoints or summary DTOs to **optimize the entire request path**, not merely the service's internal query count.

### 13.3. Align Batching Boundaries with Ownership and Consistency

If MongoDB owns shipment status and Redis is only a cache, MongoDB status is the authoritative fallback. If Neo4j holds an eventual graph projection, do not assume a single "`UNWIND` batch" guarantees the graph has caught up with the MongoDB version. Use read-your-writes/version watermarks when needed, and expose read-model freshness clearly to clients.

## 14. Use Document Embedding or Denormalized Read Models When It Matches the Primary Access Pattern

Sometimes N+1 recurs on every request because the data model is normalized for writes rather than aligned with reads.

| Solution | Benefit | Cost |
| --- | --- | --- |
| Embed small related fields in MongoDB document | One read returns complete summary | Update amplification, document growth, consistency |
| Build `latest_scan_by_shipment` from Cassandra events | Avoids reading/aggregating history for latest | Derived data needing CDC/repair/TTL |
| Redis cache for status/ETA | Lowers latency for hot keys | TTL, invalidation, cross-slot/hot keys |
| Neo4j graph read projection | Single query fetches needed relationships | Projection lag, index/graph traversal cost |
| Materialized API read model | Single query returns UI summary DTO | Fan-out shifts to write pipeline, requires reconciliation |
| Per-request bulk lookup | Cuts RTT without changing ownership | Key count and payload limits |

### 14.1. Embedding Does Not Suit Every Relationship

A shipment with **3 small fields** always read together can make sense to embed. However, embedding a list of **5 million scan events** inside a MongoDB document hits document size limits, update costs, and read amplification.

A frequently changing many-to-many graph relationship may not fit embedding inside each MongoDB order; Neo4j with indexed identities and bounded traversals may be a better match.

### 14.2. Read Models Must Have a Reconciliation Path

If turning `latestScan` from Cassandra history into an event-updated projection, define:
- Source event ID/version and ordering.
- Duplicate events and late events.
- Delete/TTL/tombstone semantics.
- Gapless backfill/snapshot + CDC when building anew.
- Repair/reconciliation if consumers miss events.
- Freshness SLO/watermarks for the UI.

Fast reads returning the **wrong latest scan** are not a performance success.

## 15. Batch Size Has an Optimum Rather Than Growing Forever

Too-small batches still pay RTT overhead; overly large batches increase CPU, memory, response bytes, and connection/transaction hold times.

An approximate model:

\[
T(B) \approx R + Bc + \text{serverOverhead}(B) + \text{serialization}(B)
\]

where `R` is fixed RTT, `B` is item count, and `c` is per-item cost. As `B` increases, RTT **per item** falls, while `serverOverhead(B)` and serialization can grow non-linearly.

### 15.1. Designing a Batch Size Experiment

Pick sizes to benchmark in a representative environment: `B = 1, 8, 32, 64, 128, 256, 512` (not recommended optimums for every system).

For each `B`, measure:
- p50/p95/p99 latency for the **entire HTTP request**, not just the driver call.
- Throughput (requests/s and items/s).
- CPU, heap, GC, and request/response bytes.
- `keysExamined/docsExamined` (MongoDB), slot/node routing (Redis), coordinator pressure (Cassandra), DB hits/traversal (Neo4j).
- Connection pool wait, timeouts, throttling, error rate.
- Likelihood of partial errors and cost of retrying an entire chunk.
- Tail latency of **other** workloads sharing the backend.

Cap **both max keys and max bytes**. With uneven item sizes, `batchSize=100` does not protect against a 100 × 2 MB request.

### 15.2. Adaptive Batching Can Help Within Bounds

A system can shrink batches when p99 or errors rise and grow them gradually when the backend is idle. However, an adaptive controller needs:
- Protection against oscillation when multiple clients scale up together.
- A global concurrency cap and per-store min/max bounds.
- Preserved consistency across chunk splits.
- Fairness so one large tenant cannot monopolize batching queues.
- Fallback to benchmarked defaults if metrics are missing or stale.

This is an advanced option, not a prerequisite for removing N+1.

### 15.3. Batch Response Cost Matters Too

A MongoDB `$in` returning 1,000 large documents can strain heap/GC and JSON serialization even though it is one database call. If the client only needs 20 items, **paginate at the data source first** rather than fetching all tenant IDs and trimming afterward.

## 16. Bounded Concurrency: When No Good Batch Command Exists

Do not force Cassandra/Neo4j/Redis through a mega-batch if the data model does not support it. Reduce wait time with **bounded concurrency**:

```mermaid
flowchart LR
    A[100 keys] --> B[Deduplicate & split]
    B --> C[Max 8 in-flight reads]
    C --> D[Driver connection pool]
    D --> E[Database partitions]
    E --> F[Join results by key]
    F --> G[Response page]
```

Reactor example with a truly asynchronous repository:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record Key(String tenantId, String id) {}

interface ReactiveStatusReader {
    Mono<String> readStatus(Key key);
}

final class BoundedFanout {
    Flux<String> read(
        Flux<Key> input,
        ReactiveStatusReader reader
    ) {
        return input
            .take(100)
            .flatMap(reader::readStatus, 8);
    }
}
```

`flatMap(...,8)` limits inner subscriptions at the operator, but **does not guarantee input order** when partition results finish out of order. To preserve identity, return `record(key,result)` and join by key; to preserve output order, use `concatMap` or `flatMapSequential` while accounting for buffering.

### 16.1. Reactive Does Not Eliminate Backend Cost

`Flux` or `CompletionStage` does not make a Cassandra query without a partition key fast, does not create a MongoDB index, and does not cap global DB calls. Reading 100 partitions still triggers 100 read operations; it only reduces **sequential caller waiting time**.

### 16.2. Blocking Drivers Must Be Isolated from Event Loops

```java
Mono<String> status = Mono.fromCallable(() ->
        blockingStatusReader.findStatus(key)
    )
    .subscribeOn(
        reactor.core.scheduler.Schedulers.boundedElastic()
    );
```

This bridge only keeps the **event loop unblocked**; a worker thread still blocks on I/O. Never use `Mono.just(blockingCall())`, as the call executes eagerly before the Mono is constructed. Schedulers/queues must have quotas; Java 21+ virtual threads are another option where appropriate, yet still require connection/DB concurrency caps.

## 17. Service-Wide Bulkheads: Local `flatMap` Limits Are Not Enough

Suppose each HTTP request uses `flatMap(concurrency=8)`, and 1,000 requests run simultaneously. Theoretically that can fire `8,000` concurrent operations, exceeding DB capacity.

Multiple layers of protection are needed:

| Layer | Purpose | Example |
| --- | --- | --- |
| Per-request | Bound IDs and fields | Max 100 IDs, max 500 KB |
| Per-batch | Bound keys/bytes | 64 keys or 256 KB |
| Per-query | Deadlines, rate/size/consistency | 500 ms and index/partition predicates |
| Per-service | Total in-flight DB requests | Semaphore/bulkhead/circuit breaker |
| Per-tenant | Fairness | 20 concurrent reads, plan-based quotas |
| Driver | Connection pools/request queues | Max pool and acquisition timeout |
| Backend | Resource limits | CPU/IO/quotas, slow query logs |
| Retries | Storm prevention | Bounded attempts/jitter/total deadline |

### 17.1. Do Not Launch Thousands of Futures and Wait in Chunks

An anti-pattern:

```java
List<CompletableFuture<Row>> pending =
    ids.stream()
        .map(id -> startAsyncDbRead(id).toCompletableFuture())
        .toList();

// All reads have already been launched right here.
for (int i = 0; i < pending.size(); i += 16) {
    waitForNext16(pending, i);
}
```

Even though waiting in groups of 16, thousands of requests **have already been dispatched** when constructing `pending`. To genuinely limit concurrency, **start at most 16 reads at a time**, waiting for completion or using an asynchronous semaphore/bounded queue before launching more.

A circuit breaker stops requests when a backend is unhealthy; it does not replace quotas/backpressure and does not automatically guarantee data correctness during fallback.

## 18. Paginated Results and Streaming: Avoid N+1 by Not Hydrating Unboundedly

For `GET /shipments?limit=100`:
1. Fetch **one stable page** of 100 shipment identities using sorting/keyset pagination.
2. Deduplicate keys needing hydration on the page.
3. Batch lookups that can be grouped; use bounded async fan-out for what cannot.
4. Join by key (never trust backend return order).
5. Return only the fields/relations requested by the client.
6. Never trigger lookups for items outside the page.
7. Return cursors/next tokens with proper semantics and cap response bytes.

An API exporting millions of records should not `collectList()` all DTOs into RAM before responding. Use streaming, chunks, checkpoints/idempotency, and bounded queues with resource cleanup on client cancellation.

### 18.1. Deep Offsets and Graph Expansion Multiply Cost

`skip(100000)` in MongoDB or `SKIP 100000` in Neo4j can force the engine to inspect many records before returning a page. If sort keys are stable and the domain permits, use keyset/cursor pagination; in Cassandra, use partition/clustering paging per contract.

Graph traversals can grow path counts **very rapidly** with depth. An `UNWIND` batching 100 roots where each root fans out into millions of paths is not a performance solution. Cap depth, relationship types, and results, and evaluate with `PROFILE`.

### 18.2. Decide Data Shape Before Querying

A list endpoint usually needs only summaries; a detail endpoint may require full history or graph context. Never hydrate an entire history just to read `status`. Designing read models/API fields around access patterns reduces N+1 more durably than tuning loops alone.


## 19. Batching Must Preserve Data Correctness, Not Just Reduce Statements

A combined read across stores may be faster yet **change semantics** if:
- MongoDB returns `sourceVersion` v18 while Redis cache still holds v17.
- A Redis pipeline times out after applying partial updates.
- MongoDB `bulkWrite(ordered=false)` executes two updates for the same entity out of order.
- Neo4j `UNWIND` returns multiple relationships for a shipment while the DTO assumes a single hub.
- Cassandra reads partitions at differing consistency levels.
- A page mutates between fetching IDs and hydrating them.

### 19.1. Concurrency Does Not Create Cross-Store Snapshots

`Mono.zip(mongo, redis, neo4j)` or `CompletionStage.thenCombine` overlaps I/O but does not create a **distributed transaction**. For critical data, specify the authoritative store, read concern/consistency, and source version or watermark.

If read-your-writes is required, require projections/caches to have applied at least a minimum version; otherwise read the authoritative store or indicate non-converged state. Never return stale status as current merely because it arrived faster.

### 19.2. Idempotency on Batch Retry

If a bulk write or pipeline loses an ACK, the server may have partially executed it. Retrying the same payload:
- Is typically safer with immutable insert-if-absent or conditional upserts keyed by deterministic key/version.
- Is dangerous with `$inc`, Redis `INCR`, appending duplicate events, sending emails, or charging payments.
- Can regress state when an older event replays after a newer one.
- Requires operation IDs, version predicates, receipts/checkpoints, and postcondition checks.

Reducing 100 commands to 1 does **not** make those 100 effects atomic.

## 20. Partial Failure: Manage Per-Item Outcomes Before Checkpointing

Suppose a batch of 100 writes has 97 successes, 2 validation errors, and 1 timeout. Never report 100/100 just because the server accepted the batch, and never retry the whole batch as if none of the operations ran.

| Status | Action |
| --- | --- |
| Success ACK | Mark effect complete per durability contract |
| Not found | Apply domain missing policy; do not confuse with backend timeout |
| Validation error | DLQ/quarantine or reject; do not retry indefinitely |
| Transient unavailable | Bounded retry with exponential backoff and jitter |
| Unknown write outcome | Reconcile receipt or retry with the same idempotency key |
| Unordered partial success | Track indices/IDs; checkpoint only confirmed items |
| Rate limit | Lower concurrency, adjust batch size |
| Lease/checkpoint conflict | Stop worker or reclaim; never regress progress |

### 20.1. Only Checkpoint Over a Contiguous Completed Prefix

```text
E451 DONE
E452 DONE
E453 FAILED
E454 DONE
E455 DONE

Last completed contiguous key: E452
```

If checkpointed at E455, E453 would be skipped on restart. You can store receipts for out-of-order completions, while advancing a single `lastCompleted` pointer only across a **gapless prefix**.

### 20.2. Oversized Batches Cause Retry Amplification

A timed-out batch retried three times can create more work than smaller chunks. When a backend throttles, **shrinking batch size/concurrency** can raise successful throughput despite more round trips. Enforce max attempts and a total retry deadline.

## 21. Caching and Batching Complement Each Other for Different Problems

Caching reduces repeated reads of the same key across requests; batching reduces round trips across many keys within one request.

```text
Page IDs [A,B,C,D,E]
   |
   v
Redis MGET or request cache
   |
   +-- hits A,B,D
   +-- misses C,E
          |
          v
MongoDB indexed bulk get [C,E]
          |
          v
Optional cache fill
          |
          v
Join results by requested key
```

Do not re-fetch all of `[A,B,C,D,E]` when only C and E missed. Conversely, if Redis fails with a **network error**, that is `UNAVAILABLE`, not five normal cache misses.

### 21.1. Cache Stampede Creates Cross-Request N+1

500 concurrent HTTP requests missing `S-101` in cache can fire 500 MongoDB queries. Mitigate with request-scoped memoization, bounded cross-request single-flight, TTL jitter, refresh-ahead, or stale-while-revalidate **when business freshness permits**.

A distributed lock lacking fencing and an appropriate TTL does not protect against all races; never treat a lock as a substitute for idempotent writes.

### 21.2. Avoid Cross-Tenant Caching and Caching Errors as Missing

Cache keys need tenant/permission scope and schema/freshness versions. Request-scoped DataLoaders should be instantiated per authenticated request; a singleton loader keyed solely by `shipmentId` can leak data.

If authoritative MongoDB times out, never populate a negative cache as a real 404. Distinguish `MISS`, `STALE`, and `UNAVAILABLE`; negative caching is valid only when the source confirms absence, with appropriate TTL/permissions.


## 22. Use Query Plans to Avoid Replacing Small N+1 Calls with One Giant Scan

A batched call may leave **one DB command**, while the DB server still executes many lookups/traversals. Inspect using the right tool per store:

| Backend | Tool | What to measure |
| --- | --- | --- |
| MongoDB | `explain("executionStats")`, profiler | `IXSCAN` vs `COLLSCAN`, examined/returned, stage costs |
| Redis | `INFO commandstats`, `SLOWLOG`, latency/pool metrics | MGET size, pipelined replies, slot hotspots |
| Cassandra | Driver/cluster metrics, selective query tracing | Coordinator distribution, tombstones, hot partitions, pool waits |
| Neo4j | `EXPLAIN`, `PROFILE`, query log | DB hits, cardinality, expansion, memory, time |
| Java | OpenTelemetry, JVM/GC/executor metrics | DB calls per request, in-flight, p95/p99, bytes |

### 22.1. One Query That Scans Far More

Suppose the old path ran 50 indexed MongoDB `findById` calls; the new path runs one `$lookup` on an unindexed collection, scanning hundreds of thousands of documents. Query count drops 50 → 1, yet CPU/IO and p99 can worsen. Measure examined/returned counts and execution plans, not trace span counts alone.

### 22.2. Graph Expansion Is Not Automatically Bounded

`UNWIND` batches 100 roots, yet Cypher traversing depth 10 across a dense graph can produce huge path combinations. `LIMIT 100` after expansion does not make earlier work cheap. Bound depth/relationship types, add uniqueness/constraints, and run `PROFILE` on realistic cardinality.

### 22.3. Cassandra Partition Modeling Matters More Than Short CQL

A `SELECT` with `IN` over too many partition keys or `ALLOW FILTERING` can involve many coordinators/replicas. Optimization starts with partition+clustering keys aligned to reads and bounded fan-out, rather than forcing every query into one CQL command.

## 23. Realistic A/B Benchmarking While Preserving Data Correctness

To compare sequential N+1, bounded async, multi-get, and materialized read models, keep **the same data, business output**, and load conditions.

| Variant | Read path | Question to answer |
| --- | --- | --- |
| A | 1 + 3N sequential queries | What is baseline latency/load? |
| B | 3N queries at concurrency 8 | Does p95 drop without overloading pools? |
| C | MongoDB indexed `$in` + map | Does RTT drop while examined/bytes stay healthy? |
| D | Slot-aware Redis MGET/pipeline | How do cache misses, node hotspots, and p99 behave? |
| E | Neo4j UNWIND 50 roots | Do DB hits/relationship expansions drop? |
| F | Shipment summary read projection | Is it worth the write amplification, lag, and cost? |

### 23.1. Datasets Must Be Representative

Fix these variables:
- Page sizes 10/50/100 and duplicate ID ratios.
- Small/large records, missing ratios, and TTLs.
- Cache hit rates of 0/50/95%.
- Tenant counts, hot-key distributions, and partition/shard counts.
- Neo4j relationship fan-out of 1/10/1,000 edges per node.
- Cassandra hot partitions, tombstones, and TTLs.
- MongoDB indexes and data distributions.
- Cold/warm cache, network RTT, and storage limits.

A benchmark of 10 documents on localhost cannot represent 100 concurrent requests across millisecond-latency networks.

### 23.2. Measure Both Throughput and Impact on Other Workloads

At the same `RPS`, test concurrency levels; record p50/p95/p99 HTTP latency, successful throughput, DB CPU/IO, connection waits, queue lengths, errors/timeouts, heap/GC, and query counts. Monitor backend load for other tenants: variant B might speed up the tested endpoint while hurting p99 for everyone else.

### 23.3. Avoid Benchmark Bias

- Do not compare an old cold-cache path against a new warm-cache path.
- Do not time only `CompletionStage` creation while ignoring stage completion.
- Do not change indexes, payload size, and batching simultaneously and credit batching alone.
- Do not compare mismatched outputs (accidentally dropping missing IDs or tenant filters) and claim speedup.
- Include warm-up, multiple runs, steady-state duration, and sufficient sample sizes.
- Never generate risky load against production; use authorized test environments.
- Report driver/server versions, CPU/network specs, and pool/timeout settings.
- Abort tests if error rates spike or the backend shows signs of overload.

When gains are unclear, **keep the simpler, verifiable solution** instead of adding complex pipelines or loaders.

## 24. Common Anti-Patterns to Watch For

| Mistake | Consequence | Alternative |
| --- | --- | --- |
| Calling DB inside DTO mapper | N+1 | Collect keys, bulk lookup, join |
| Assuming batch results match input ID order | Misaligned mapping on missing/reorder | Join by stable key |
| Cross-slot `MGET` on Redis Cluster | `CROSSSLOT` error | Same-slot grouping or bounded cluster fan-out |
| Putting all tenant keys into one hash tag | Hot slot | Partition according to workload |
| Treating Redis pipeline as a transaction | Partial effects | MULTI/Lua or idempotent operations |
| Launching millions of `CompletableFuture`s before limiting | Pool/memory exhaustion | Lazy bounded fan-out |
| Using `flatMap(concurrency=100)` and assuming one query | DB load remains high | Bulk read/read model or quota |
| Multi-partition Cassandra BATCH for throughput | Batchlog/coordinator bottleneck | Bounded async writes |
| Cassandra query missing partition key | Read amplification | Partition-aligned data model/query |
| Unbounded Neo4j UNWIND list | High transaction memory | Slice batches |
| Unbounded graph traversal depth | Path explosion | Bounded graph queries |
| Unindexed MongoDB `$lookup` | High scan/CPU | Explain, indexes, read projections |
| Unordered bulk updating same entity without version | Regressed state | CAS/version/per-entity serialization |
| Retrying non-idempotent bulk | Duplicate effects | Stable operation IDs, receipts |
| `collectList` on millions of rows | OOM | Cursors/pages/streaming |
| Treating Redis timeout as cache miss | Masks backend outage | Distinguish MISS/ERROR |
| Singleton DataLoader caching by ID | Cross-tenant leak | Request scope and composite keys |
| Caching a 404 from a backend timeout | Stale negative cache | Proper retries and error mapping |
| Single `IN` with 100,000 IDs | BSON/planning/heap pressure | Chunk with byte budgets |
| Optimizing solely by query count | Can raise CPU/p99 | End-to-end benchmarks |
| Mixing queries with differing SLAs/consistency in one batch | Stale/inconsistent data | Separate by contract |
| Running only unit tests | Fails to prove server plan/cluster behavior | Integration/load tests |


## 25. Test Matrix for N+1, Batching, and Real-World Faults

Three layers are needed:
1. **Unit tests** proving key batching, mapping, order, missing handling, tenant isolation, deduplication, and chunk sizing.
2. **Integration tests** against real MongoDB/Redis/Cassandra/Neo4j instances verifying query plans, cluster/slot/partition behavior, and partial errors.
3. **Load/failure tests** measuring p95/p99, pool/heap, throttling, failover, and retry effects in a test environment.

| ID | Scenario | What must be proven |
| --- | --- | --- |
| P01 | Page of 100 shipments with 3 lookups each | Baseline counts exactly 1+3N calls |
| P02 | Deduplicate IDs [A,B,A,C] | Bulk reader receives only A,B,C |
| P03 | Source returns order [C,A] | DTO output follows input keys regardless of server order |
| P04 | Source omits B | Missing handled per domain policy without misassignment |
| P05 | DB timeout during bulk lookup | Timeout is not converted into empty list/404 |
| P06 | Tenant A requests Tenant B's ID | Query filter/auth context prevents leak |
| P07 | Two tenants share the same shipmentId | Cache/DataLoader key is tenant-scoped |
| P08 | 101 keys when max=100 | Validation rejects before DB call |
| P09 | 100 keys with huge payloads | Max request/response bytes protect heap |
| P10 | 100 requests each with concurrency=8 | Global bulkhead caps in-flight work |
| P11 | `CompletableFuture` starts 10,000 calls then awaits in chunks | Test catches non-bounded fan-out |
| P12 | `flatMap` concurrency=8 | At most 8 inner subscriptions at the operator |
| P13 | `flatMap` returns out of order | Correct join by key, not completion order |
| P14 | `concatMap` ordering | Preserves order when semantics require it |
| P15 | `collectList` on large stream | Limits/paging/chunks protect memory |
| P16 | Indexed MongoDB `$in` | Explain shows sensible plan/keysExamined |
| P17 | Unindexed MongoDB `$in` | Performance regression detected |
| P18 | MongoDB `$in` with 10,000 IDs | Sliced by keys/bytes within budget |
| P19 | MongoDB `$lookup` with large fan-out | Measured docsExamined/response size bounded |
| P20 | MongoDB `$lookup` needing only latest record | Does not hydrate entire history |
| P21 | MongoDB ordered bulk fails mid-list | Subsequent ops are not assumed executed |
| P22 | MongoDB unordered bulk partial failure | Per-item outcomes/IDs and idempotent replay |
| P23 | MongoDB unordered writes to same entity | Version guard prevents state regression |
| P24 | Bulk timeout after server commit | Outcome reconciliation prevents duplicate side effects |
| P25 | Redis MGET [A,B,C] with B missing | Keeps slot B as `nil` without shifting indices |
| P26 | Redis MGET encounters non-string key | `nil` does not mask wrong-type per MGET contract |
| P27 | Redis Cluster cross-slot MGET | Reports CROSSSLOT or client handles per capability |
| P28 | Redis same-slot tag for large tenant | Measure hot slots and p99, not just query count |
| P29 | Redis pipeline of 100 GETs | Cuts RTT, still not an atomic transaction |
| P30 | Redis pipeline containing INCR retried | Prevents double increment without receipt |
| P31 | Very large Redis pipeline | Buffer memory and latency bounded |
| P32 | Redis cache miss vs cache timeout | Accurately distinguishes MISS/UNAVAILABLE |
| P33 | 500 concurrent requests miss same key | Single-flight/bulkhead prevents stampede if chosen |
| P34 | Cassandra 100 independent partitions | Bounded async concurrency, no blind logged BATCH |
| P35 | CPU-heavy Cassandra `executeAsync` callbacks | Do not block driver I/O threads |
| P36 | Cassandra multi-partition BATCH | Observe batchlog/coordinator overhead |
| P37 | Cassandra same-partition BATCH | Matches atomic/isolation contract, bounded size |
| P38 | Cassandra query missing partition key | Rejected or read amplification detected |
| P39 | Cassandra `AsyncResultSet` with next page | Does not pull entire dataset into heap |
| P40 | Cassandra read error on one partition | Clear partial-result policy enforced |
| P41 | Neo4j UNWIND 50 IDs with missing node | OPTIONAL MATCH preserves input row/position |
| P42 | Neo4j UNWIND duplicate IDs | Deduplicate when appropriate to cut repeated work |
| P43 | Neo4j one shipment with many hubs | `collect` and business cardinality policy clear |
| P44 | Cross-tenant Neo4j relationship | Filter/constraint blocks leak |
| P45 | Neo4j UNWIND writing millions of rows | Chunked, bounded memory/locks |
| P46 | Neo4j CALL IN TRANSACTIONS in explicit tx | Rejects invalid transaction mode |
| P47 | Neo4j inner batch 1 commits, batch 2 fails | No assumption of whole-write atomicity; checkpointed |
| P48 | Unbounded graph traversal depth | PROFILE detects path explosion |
| P49 | GraphQL resolver creates per-request DataLoader | No N lookups for N duplicate keys |
| P50 | Singleton GraphQL DataLoader caching by ID | Test catches cross-tenant leak/stale reuse |
| P51 | Varying cache hit rate 0/50/95% | Benchmarks and falls back only on actual misses |
| P52 | Batch size scaling 8→512 | Measures p95/p99, CPU, heap, partial errors |
| P53 | Concurrent user traffic during benchmark | Does not speed up one API by degrading others |
| P54 | Query count drops 100→1 but triggers COLLSCAN | Rejects false optimization due to higher server work |
| P55 | Stale read model vs newer sourceVersion | Blocks stale result per consistency policy |
| P56 | Batch request canceled by client | Cleans up connections/cursors; write outcome may remain unknown |
| P57 | Throttling/connection pool exhaustion | Retry budget and global concurrency cap |
| P58 | Large pages over HTTP response | Payload budget, compression/serialization, and GC |
| P59 | Canary rollout of batching | Before/after correctness/latency/error comparison |
| P60 | Source data mutates between two stores | Response includes watermark/authority metadata per contract |

### 25.1. Unit Test Proving Deduplication and Order Preservation

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

final class OrderedHydrationTest {
    @Test
    void deduplicatesQueriesButKeepsInputOrder() {
        AtomicInteger calls = new AtomicInteger();

        BulkShipmentReader reader = (tenantId, ids) -> {
            calls.incrementAndGet();
            assertEquals(
                List.of("S-1", "S-2", "S-3"), ids
            );

            // Backend intentionally returns out of order.
            return List.of(
                new Shipment(tenantId, "S-3", "DELIVERED"),
                new Shipment(tenantId, "S-1", "IN_TRANSIT")
            );
        };

        List<Shipment> result =
            OrderedHydration.loadPreservingInputOrder(
                reader,
                "SHOP-A",
                List.of("S-1", "S-2", "S-1", "S-3")
            );

        assertEquals(1, calls.get());
        assertEquals(
            List.of("S-1", "S-1", "S-3"),
            result.stream().map(Shipment::shipmentId).toList()
        );
    }

    @Test
    void neverAcceptsAnotherTenantInBatchResult() {
        BulkShipmentReader wrongTenant = (tenant, ids) ->
            List.of(new Shipment(
                "SHOP-B", "S-1", "PRIVATE"
            ));

        assertThrows(SecurityException.class, () ->
            OrderedHydration.loadPreservingInputOrder(
                wrongTenant,
                "SHOP-A",
                List.of("S-1")
            )
        );
    }
}
```

Unit tests prove only that Java logic separated I/O from loops and mapped IDs accurately. They **do not** prove MongoDB uses an index or Redis Cluster `MGET` works across multiple hash slots. Integration tests must verify those behaviors against real servers.

### 25.2. Benchmark Proving Efficiency Beyond Correctness

A credible test:
1. Create 100,000 shipment IDs distributed across tenants/shards with varying record sizes.
2. Test 10/50/100 IDs per HTTP request with 0/50/95% cache hits.
3. Run the baseline N+1 and batch/async/read-model variants under identical load.
4. Verify **every response** has identical IDs/statuses/tenants per contract.
5. Measure query counts, DB CPU/IO, p95/p99 latency, bytes, queue/pool waits, and GC.
6. Inject faults into Redis/Mongo/Cassandra/Neo4j and verify partial responses/retries behave properly.
7. Ramp concurrency up to SLO/resource budgets and compare successful throughput.
8. Compare impact on other workloads sharing the same backend.
9. Record driver versions, indexes, network RTT, dataset, and batch sizes.
10. Pick the balanced trade-off, not simply the option with the fewest queries.


## 26. Hands-On Exercise: Optimizing a 4-Store Shipment Tracking Page

A Java service serves `GET /tracking/shipments?limit=100`:

- MongoDB is the authoritative source for shipments.
- Redis caches status and ETA with TTL/eviction.
- Cassandra stores scan history partitioned by shipment.
- Neo4j holds hub and route relationships.
- The HTTP API returns a summary list of statuses and hubs; users can request expanded history per shipment.

The initial version fetches 100 shipments, then sequentially calls Redis, Cassandra, and Neo4j for each ID. With one initial list query, the normal path issues roughly **301 storage calls** and suffers high p99 under concurrent requests.

### 26.1. Implementation Tasks

1. Draw the endpoint's call graph and express access count in terms of `N`.
2. Add the `db_calls_per_request` metric and traces separated per driver.
3. Prove why launching 300 futures at once does not actually eliminate the operations.
4. Identify fields needed for the list UI versus fields that belong only in detail/expand views.
5. Deduplicate the ID list and test when the same ID appears multiple times.
6. Create the MongoDB index `(tenantId, shipmentId)` and use `$in` with field projection.
7. Compare `explain("executionStats")` between `N findOne` calls and one paged `$in`.
8. Test MongoDB `$lookup` against an indexed read projection; measure `docsExamined` and memory.
9. Design same-slot Redis `MGET` or cluster-aware pipelining for statuses.
10. Test a missing Redis key mid-list and prove indices do not shift.
11. Test Redis timeouts and cache TTL/eviction, without treating both as the same state.
12. Measure Redis Cluster hot slots when grouping keys by a tenant hash tag.
13. Create Cassandra `latest_scan_by_shipment` with a partition key and prepared statement.
14. Read 16 partitions via `CompletionStage` in one window, then split 100 IDs into quota-bounded windows.
15. Explain why multi-partition Cassandra CQL `BATCH` is not a general SELECT batching or bulk insert optimization.
16. Write a Neo4j `UNWIND` to read hub relationships in one query, preserving missing-node cases.
17. Measure Cypher `PROFILE` at 1/10/100 relationships per shipment.
18. If using GraphQL, apply a request-scoped DataLoader; explain singleton cross-tenant cache risks.
19. Write a Java mapper joining results by key while preserving input order and optional fields.
20. Add max IDs, max bytes, a global DB bulkhead, per-tenant quotas, and deadlines.
21. Implement cache single-flight protection against concurrent cache misses on a hot key.
22. Test MongoDB ordered/unordered bulk partial failures and idempotent replay.
23. Describe response consistency when MongoDB is at version 18 while cache/graph is at version 17.
24. Run A/B benchmarks with pages of 10/50/100, cache hits of 0/50/95%, and concurrent HTTP requests.
25. Identify an option that reduces query count yet increases CPU/p99 or hotspots; explain why.
26. Recommend whether to introduce a `shipment-summary` read model for lists along with its CDC/reconciliation mechanism.
27. Write at least 15 integration/failure tests from matrix P01–P60.
28. Produce an end-to-end report covering correctness, query count, successful RPS, p95/p99, DB load, memory, and cost.

**Passing criteria:** the endpoint no longer issues linear storage calls for lookups that can reasonably be batched; Cassandra partitions use bounded, measured fan-out concurrency; outputs always preserve tenant isolation, order, and missing/error semantics; throughput and tail latency improve **by benchmark**, not merely by command count.

## 27. Checklist Before Deploying Batching Optimizations to Production

1. **Prove N+1:** have trace/query-count baselines.
2. **Identify access pattern:** list, detail, export, or stream.
3. **Avoid over-fetching:** read only required fields/relations.
4. **Deduplicate keys:** avoid looking up the same ID multiple times.
5. **Enforce tenant keys:** composite keys matching authorization.
6. **Return correct order:** join by key, never trust driver result order.
7. **Distinguish missing from errors:** never turn timeouts into null/404.
8. **Bound pages:** cap max IDs, request/response bytes, and deadlines.
9. **MongoDB `$in`:** indexed and bounded in size.
10. **MongoDB `$lookup`:** inspect foreign index/fan-out via explain.
11. **MongoDB `bulkWrite`:** ordered/unordered, partial success, and write concern.
12. **MongoDB write retries:** idempotent/conditional, never blindly re-incrementing.
13. **Redis MGET:** verify value types, `nil` slots, and cluster slots.
14. **Redis HMGET:** fields within one hash, not confused across hashes.
15. **Redis pipelining:** cuts RTT but is not an atomic transaction.
16. **Redis Cluster:** hash tags must balance load and avoid hot slots.
17. **Redis cache:** separate hit, miss, stale, and unavailable.
18. **Cassandra:** query by partition key with prepared statements.
19. **Cassandra BATCH:** never use cross-partition thinking "it'll be faster."
20. **Cassandra async:** cap fan-out both per request and service-wide.
21. **Cassandra paging:** avoid materializing whole partitions unnecessarily.
22. **Neo4j UNWIND:** batch within bounded input pages.
23. **Neo4j PROFILE:** inspect DB hits, expanding paths, and output cardinality.
24. **Neo4j write transactions:** use proper mode for `CALL IN TRANSACTIONS`, with checkpoints.
25. **DataLoader:** request-scoped, no cross-tenant cache leaks.
26. **Reactor:** `flatMap` concurrency does not replace a global bulkhead.
27. **Never block the event loop:** bridge blocking calls via an appropriate scheduler.
28. **No unbounded `collectList`:** use cursors/pages/streams.
29. **Budgeted retries:** backoff/jitter and unknown-outcome handling.
30. **Explicit consistency:** batching/async does not create cross-store transactions.
31. **Read models have provenance:** versions/watermarks/reconciliation.
32. **Batch sizes measured:** never picked from server maximums.
33. **End-to-end metrics:** p95/p99, throughput, errors, and query count.
34. **Verify backend work:** CPU/IO, keys/docs examined, DB hits, tombstones.
35. **Safe load tests:** representative test environment, never breaking production.
36. **Rollbackable optimization:** canary, regression thresholds, and feature flags where appropriate.
37. **Do not optimize by query count alone:** preserve correctness and system-wide efficiency.
38. **Simplest solution that works:** batch when beneficial, bounded fan-out when needed.

## 28. Product- and Version-Specific Technical Documentation

- [MongoDB `$in`](https://www.mongodb.com/docs/manual/reference/operator/query/in/): membership queries and performance notes.
- [MongoDB `$lookup`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/lookup/): aggregation joins and pipeline options.
- [MongoDB `explain`](https://www.mongodb.com/docs/manual/reference/command/explain/): query plans and execution statistics.
- [MongoDB `bulkWrite`](https://www.mongodb.com/docs/manual/reference/method/db.collection.bulkWrite/): ordered/unordered execution, partial errors, and write batches.
- [Redis MGET](https://redis.io/docs/latest/commands/mget/): multiple string keys, missing keys, and cluster behavior.
- [Redis Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/): RTT reduction and bounded pipeline buffers.
- [Redis Multi-Key Operations](https://redis.io/docs/latest/develop/using-commands/multi-key-operations/): slots, hash tags, and cluster restrictions.
- [Redis CROSSSLOT](https://redis.io/docs/latest/develop/reference/errors/common/crossslot/): same-slot requirement for multi-key operations.
- [Apache Cassandra BATCH](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): semantics of CQL batches.
- [Cassandra Driver Async](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/): `CompletionStage` and driver callback threads.
- [Cassandra Driver Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): `AsyncResultSet` and paging state.
- [Neo4j UNWIND ingestion](https://neo4j.com/docs/data-ingestion-guide/ingestion-methods/unwind/): packing records into parameterized Cypher.
- [Neo4j CALL IN TRANSACTIONS](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/): inner transactions and implicit mode.
- [Neo4j Java Driver Transactions](https://neo4j.com/docs/java-manual/current/transactions/): sessions, managed transactions, and retries.
- [Project Reactor Core](https://projectreactor.io/docs/core/release/reference/): `flatMap`, concurrency, schedulers, and backpressure.
- [OpenTelemetry Java](https://opentelemetry.io/docs/languages/java/): traces and metrics for fan-out analysis.

**Version note:** drivers, Redis Cluster distributions, Cassandra query engines, Neo4j Cypher syntax, and MongoDB bulk APIs have version-dependent limits. The Java code in this lesson illustrates access patterns and error control; verify with integration/load tests on the real system, and do not treat the hypothetical RTT table as a benchmark.

**Conclusion:** avoiding N+1 means optimizing the **data access flow**, not blindly combining as many statements as possible. MongoDB `$in`/`bulkWrite`, Redis `MGET`/pipelining, Neo4j `UNWIND`, and Cassandra async fan-out are all effective when paired with proper partitions/indexes and business contracts. The problem is solved when **latency and resources drop while identity, ordering, tenant isolation, consistency, and error handling remain intact**—rather than merely turning 100 requests into one oversized request.
