# Evaluating Data Shape, Record Size, and Growth Rate

When choosing a NoSQL data store for a Java application, the first question should not be "Is MongoDB, Redis, Cassandra, or Neo4j faster?", but rather **what shape does the data have, how large is each storage unit, and how does that volume change over time?** These three factors determine key design, record organization, indexing, data partitioning, memory layout, and operational cost estimation. They must be examined alongside query patterns, read/write ratios, latency, and consistency requirements.

After this lesson, learners will be able to:

- Describe a dataset in terms of structure, relationships, variability, key distribution, and common access patterns.
- Measure typical record sizes and unusually large cases, distinguishing logical data from actual storage footprint in the store.
- Estimate record growth rates, peak write rates, retained capacity, and the impact of replicas, indexes, and TTL.
- Identify specific risks of MongoDB, Redis, Cassandra, and Neo4j before choosing an access model from Java.
- Build a sufficiently representative test to confirm or refute a storage approach.

## 1. Start from Data Units and Access Operations

A business entity does not necessarily map one-to-one to a physical record. An order may consist of a document holding current state, multiple status-change events, and several cache keys; a device may generate millions of time-series measurements; a customer may have thousands of relationships with other customers.

Identify the **unit that is read, written, and updated together** before designing a schema. For each data category, answer:

| Investigation Question | Examples to Record | Design Implications |
| --- | --- | --- |
| Which key does the application read by? | `orderId`, `customerId`, `deviceId` + time range | Determines access keys, indexes, and partition keys |
| Read one entity or many related entities? | View one order; traverse friends of friends | Distinguishes document lookup from graph traversal |
| Append new records or update in place? | Append events; increment counters; edit profile attributes | Affects record layout and contention likelihood |
| Does data grow inside a single record? | A `statusHistory` array appended on every status change | Easily creates unbounded documents or values |
| How are keys and traffic distributed? | 1% of devices emit 50% of events | Surfaces hot keys and hot partitions |
| How long does the data live? | 30-minute sessions; 180-day logs; multi-year profiles | Determines TTL, retention policy, and steady-state capacity |
| What consistency level do operations need? | Read-your-writes; concurrent updates across multiple entities | Affects transactions, read/write paths, and engine choice |

For example, `GET /orders/{id}` needs to read the current details of an order. However, `GET /orders/{id}/events?from=...` needs to read a **chronological sequence of events**. You can store the current order in one document and store history in a separate set of records. Embedding the entire history in an `events` array within one document makes the record grow continuously even when core order information does not change.

## 2. Analyzing Data Shape

"Shape" is not just which fields exist in JSON. At least six dimensions should be examined:

1. **Structure:** flat, nested, sparse columns, key–value pairs, or relationship networks.
2. **Schema variability:** whether every record shares the same fields or each customer/event type has different optional fields; how fast the schema evolves.
3. **Relationships and navigation:** reading a whole object, joining objects, or traversing multiple hops across edges.
4. **Updates:** full-record replacement, updating a few fields, appending an element, incrementing a counter, or append-only writes.
5. **Distribution:** which keys are hot, number of elements in arrays, events per device, relationships per node; measure both high percentiles and extreme maximums.
6. **Time dimension:** which fields grow with object age, which data expires, whether events arrive late, or whether time-window queries are needed.

### Which Shape Suggests Which Model?

| Dominant Shape and Query | Model Worth Testing | Things to Check |
| --- | --- | --- |
| Objects with nested attributes, commonly read/updated by ID | Document in **MongoDB** | BSON size, unbounded arrays, indexes, atomicity of updates |
| Small values, direct key access, counters, or sessions with TTL | Key–value in **Redis** | Total memory, key count, data structure overhead, eviction, and persistence policy |
| High-write event streams, predictable queries by entity and time | Wide-column in **Cassandra** | Partition key, partition size, hot partitions, tombstones, and compaction |
| Frequently changing relationships requiring multi-hop graph traversal | Graph in **Neo4j** | Edges per node, high-degree nodes, traversal depth, and starting-point selectivity |

These are **suggestions for building a test shortlist**, not a rule that one data type can only use one product. For example, MongoDB can store time-based events; Neo4j still supports small document-like properties; Redis has multiple data structures. The final decision depends on actual queries and measurement results.

### Example: Separating Bounded Fields from Unbounded History

Current order details usually have a bounded size:

```json
{
  "orderId": "ORD-1001",
  "customerId": "C-42",
  "status": "PAID",
  "items": [{ "sku": "SKU-7", "quantity": 2, "unitPrice": 150000 }]
}
```

Meanwhile, each status change can be an independent event record:

```json
{
  "orderId": "ORD-1001",
  "eventId": "EV-9381",
  "eventTime": "2026-11-01T09:30:00Z",
  "type": "STATUS_CHANGED",
  "from": "CREATED",
  "to": "PAID"
}
```

This design allows reading current status by order key and reading history by `orderId` + time. If the two parts live in different systems, the application must clearly define the authoritative source of truth, synchronization mechanism, and failure handling if one write step fails. Splitting records solves the size-growth issue; by itself it does not guarantee cross-store consistency.

## 3. Measuring Record Size Properly

**Logical payload size** is the byte count of application content; **physical storage size** is also affected by metadata, keys, indexes, encoding formats, compression, data versions, partitioning structures, and replicas. Avoid taking the length of a JSON string and treating it as database disk bytes or RAM bytes.

Instead of relying solely on averages, measure **P50, P95, P99, and max** for record sizes and for element counts in structures that can grow:

| Metric | Question Answered |
| --- | --- |
| Average | Used to estimate overall logical volume under representative conditions |
| P50 | How large is a typical record? |
| P95/P99 | Does the distribution tail overload memory, network transfer, or latency? |
| Max, size by age | Do any documents, values, partitions, or nodes grow abnormally? |
| Records/key and edges/node | Is too much data concentrated on a single key or node? |

For example, two datasets might both average 2 KB, yet dataset A consists almost entirely of 2 KB records while dataset B has 99% small records and 1% records of several hundred KB. Dataset B is prone to erratic read/write costs and memory allocation spikes; the average hides that risk.

### What to Measure per Storage Type

- **MongoDB:** measure document BSON size, array element counts, index sizes, and working set. MongoDB limits **a single BSON document to 16 MiB**; large blobs should be managed via appropriate solutions such as GridFS or object storage with references. Do not wait until documents approach the limit before splitting data.
- **Redis:** measure actual bytes occupied in RAM by keys/values and data structures, including overhead for many small keys, allocator overhead, and replication buffers. TTL helps cap live key counts, but eviction policies and memory headroom must be checked.
- **Cassandra:** measure **partition** size in addition to row size; the number of rows in a partition and distribution across partition keys can matter more than single-row size. Overly large or hot partitions make reads, compaction, and recovery unpredictable.
- **Neo4j:** measure node/relationship property sizes, relationships per node, and nodes/edges traversed per query. A "supernode" with millions of edges can cause problems even when individual nodes are small.

### Preliminary Payload Measurement from a Java Application

You can sample typical objects, serialize them with Jackson, and compute the UTF-8 size distribution. The snippet below **only illustrates the measurement**; real data requires thousands of samples representing diverse user groups and time periods:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

public class PayloadSizeCheck {
    public static void main(String[] args) throws Exception {
        List<Map<String, Object>> samples = List.of(
            Map.of("orderId", "O-1", "items", List.of(Map.of("sku", "A", "qty", 1))),
            Map.of("orderId", "O-2", "items", List.of(Map.of("sku", "B", "qty", 4))),
            Map.of("orderId", "O-3", "items", List.of(Map.of("sku", "C", "qty", 2)))
        );

        ObjectMapper mapper = new ObjectMapper();
        long[] bytes = new long[samples.size()];
        for (int i = 0; i < samples.size(); i++) {
            bytes[i] = mapper.writeValueAsBytes(samples.get(i)).length;
        }
        Arrays.sort(bytes);

        double average = Arrays.stream(bytes).average().orElse(0);
        int p95Index = Math.max(0, (int) Math.ceil(bytes.length * 0.95) - 1);
        System.out.printf("avg=%.1f bytes, p95=%d bytes, max=%d bytes%n",
                average, bytes[p95Index], bytes[bytes.length - 1]);
    }
}
```

The UTF-8 JSON size above **does not equal** MongoDB BSON size, Cassandra encoding, Redis in-RAM data, or Neo4j storage structures. After estimation, write test data using the **actual Java driver**, read storage engine statistics, and check index size, latency, and memory/disk usage. For a reliable P99, enough samples are needed and distributions should be separated per record type; the three samples in the example only demonstrate the calculation.

## 4. Estimating Growth Over Time

Separate four quantities:

1. **Generation rate:** new records per second/day, distinguishing average and peak.
2. **Size per record:** average and distribution tail; watch for records growing via updates or appended arrays.
3. **Retention period:** number of days, TTL, archive, deletion, and retention compliance policies.
4. **Operational overhead:** replication, indexes, compression, compaction, snapshots, headroom, and scaling/migration processes.

For event types with relatively stable sizes:

```text
Logical bytes/day ≈ events/day × average logical bytes/event
Live logical bytes ≈ sum of logical bytes for days within retention
Estimated cluster bytes ≈ live logical bytes × physical factor × replica count
                         + indexes and operational overhead not included in the factor
Provisioned capacity ≈ estimated cluster bytes / target utilization
```

The "physical factor" must be measured on real data and the target engine: compression can reduce space, while metadata or storage layout can increase it. Count indexes and replicas once; avoid double-counting when using cluster-wide measurements. Off-cluster backups must be budgeted separately.

**Quantitative example:** a Java service receives `2,000,000` events/day, averaging `1.5 KB` per event (decimal KB), retained for `180 days`, with no traffic growth during this window.

| Metric | Calculation | Approximate Result |
| --- | --- | ---: |
| Logical payload/day | 2,000,000 × 1.5 KB | 3 GB/day |
| Live logical payload | 3 GB × 180 | 540 GB |
| Three replicas, before overhead/compression | 540 GB × 3 | 1.62 TB |
| Average write rate | 2,000,000 / 86,400 | 23.1 events/sec |
| Peak at 20× average | 23.1 × 20 | 463 events/sec |

The 1.62 TB figure is **not the storage capacity to purchase**: it still depends on compression, indexes, compaction, headroom, backups, and data distribution across nodes. Peak write rate must also be measured over windows of a few seconds/minutes, not merely derived from daily totals. If traffic grows 30% per year, the same 180-day retention window will hold more events next year; do not treat 540 GB as a fixed forecast.

For an object that grows in size across updates, also model:

```text
Size(object, t) ≈ initial_size + elements_added_until_t × bytes_per_element
```

For example, an array adding 500 bytes per day grows by roughly 182.5 KB/year **per object**, excluding overhead; across 1 million objects that growth becomes substantial. For Redis, TTL can bring total memory to a steady state; for Cassandra, deletes/TTL still generate tombstones and require compaction time to reclaim space; for documents, continuously growing arrays may require splitting into separate records.

For sharper forecasts, build three scenarios: **baseline**, **rapid traffic growth**, and **abnormal spikes**. Each scenario should state user/device count, records per entity per day, payload size changes, retention, and backup cost. Account for historical records being updated or deleted rather than assuming everything is append-only.

## 5. Turning Investigation Results into a NoSQL Approach

### MongoDB: Document Boundaries Must Match Read and Update Boundaries

MongoDB makes sense when most queries fetch an aggregate by ID and related fields are commonly used together. **Small, bounded** subsets can be embedded to reduce query round-trips. When an array grows with transactions or time, consider storing that part as separate documents with indexes serving common queries.

Test P95/P99 document sizes, optional field counts, index selectivity, update rate, and working set growth. If deploying sharding, verify whether shard key distribution creates hot spots from time-concentrated writes.

### Redis: Measure Key Counts and RAM Bytes Along with Lifetimes

Redis is often suitable for sessions, cached results, or values read by key at low latency. A million very small keys still incur significant overhead; a few large values can increase operation latency and network transfer pressure. Measure total live keys, TTL distribution, actual memory per value type, peak memory, and behavior near memory limits.

Do not default to Redis as a long-term source of truth solely because access is fast. If using Redis as a primary store, explicitly design durability, persistence/replication, and recovery procedures aligned with acceptable data loss.

### Cassandra: Design Partitions Around Queries and Control Bloat

For device event data, using only `tenantId` as the partition key can funnel all data of a large tenant into one partition. One candidate to test is using `(tenantId, deviceId, dayBucket)` as partition key components and ordering events by `eventTime` in clustering columns. This supports querying one device for one day; multi-day queries must access multiple partitions and aggregate in the application.

If one device has extremely high traffic, hourly buckets or controlled sharding may be required. Check both the number of partitions read per request and P99 partition size. TTL helps bound live data but can generate many tombstones; test writes, reads, and compaction with representative TTL data.

### Neo4j: Relationship Shape and Branching Are Central

For problems like "find products bought by friends of friends" or "shortest path between two entities", standalone node count does not adequately describe load. Measure relationships per node, maximum node degree, traversal depth, selectivity of starting-node lookups, and edge update frequency.

Choose a graph model when relationships and traversals are genuinely the dominant queries. If the application only reads profiles by ID, representing everything as a graph can make the system more complex without measurable benefit.

## 6. Example: Designing Data for an E-Commerce Platform

A Java system handles: viewing orders, keeping login sessions, storing shipping events, and recommending related products. The four data groups have very different characteristics:

| Data Group | Shape and Growth | Primary Query | Design Direction to Test |
| --- | --- | --- | --- |
| Current order | Document with a usually bounded item list; order count grows per customer | Fetch order by ID, list customer's recent orders | MongoDB, embedding `items` while separating unbounded status history |
| Session | Small key–value, frequent reads/writes, auto-expiring | Get by session ID, extend, or delete | Redis with TTL and key/memory monitoring |
| Shipping events | Append-only, continuously growing, 180-day retention | Read by order/device and time | Cassandra partitioned by query and time bucket; also test MongoDB if scale fits |
| Product relationships | Nodes/edges, variable link counts | Multi-hop traversal of related products | Neo4j when complex traversal is a core requirement |

The table is a **set of hypotheses**. A system is not required to use all four databases. At small scale, a simpler approach may be better: fewer systems to operate, less data synchronization, fewer driver types, and fewer failure points. Conversely, when splitting stores, the application must define desired consistency and failure handling for cross-store writes.

In Java, the data access layer should express target queries explicitly. For instance, instead of writing a generic `findAllEvents()` and filtering in memory, design calls such as `findEvents(orderId, from, to, pageSize)` and ensure keys/partitions support that operation. Drivers, timeouts, retries, idempotency, and page sizes must be tested under production-equivalent load. Retrying a non-idempotent write can double-increment counters or create duplicate records, regardless of storage choice.

## 7. Evaluation and Verification Process

A data store selection decision should be accompanied by measurement records and a repeatable test:

1. **Collect representative samples:** gather (or perform controlled synthetic generation of) diverse data types, including P99 records, long-lived entities, large tenants, and optional fields. Mask sensitive data in test sets.
2. **Profile data shape:** field counts, nesting depth, array item counts, events/keys, edges/nodes, top hot keys, and common queries.
3. **Measure size:** measure payloads from Java, write via each candidate's driver, and collect actual data, index, memory, or partition sizes. Separate logical data, physical data, and replicated capacity.
4. **Forecast:** calculate today, 6 months, 1 year, and traffic spikes; apply retention and estimate scaling, backup, and recovery needs.
5. **Run representative load:** test concurrent reads, writes, updates, paginated queries, hot keys, high-percentile payloads, and TTL/deletes. Measure throughput, P95/P99 latency, errors, Java-side GC, and storage system load.
6. **Document the decision:** state the selected model, optimized queries, consistency trade-offs, observed limits, and plans when size or traffic exceeds forecasts.

| Signal During Testing | Interpretation and Possible Action |
| --- | --- |
| P99 document size grows rapidly with order age | Review history arrays, split out events, and bound aggregate size |
| Redis memory grows even when new session count is stable | Check TTL, non-expiring keys, value sizes, and actual overhead |
| Cassandra shows a few very large or hot partitions | Change/add bucket to partition key and re-measure query fan-out |
| Neo4j queries are slow on certain high-edge nodes | Check starting points, selectivity, and relationship modeling |
| Storage is stable but peak latency exceeds target | Inspect key distribution, query size, indexes, working set, and contention |

There is no single size or throughput threshold "good for every application". A 20 MB partition, 2 MB document, or 50 KB cache value may fit one workload and fail another. Use official technical limits as guardrails, and use **your own system's SLOs and benchmark results** to decide operational thresholds.

## 8. Practice Exercise

A Java application collects locations from `50,000` vehicles. Each vehicle sends `12` records/minute, each record averaging `800 bytes` (defined as logical payload bytes), retained for 30 days. The primary API is "fetch a vehicle's history over a 2-hour window".

**Tasks:** (a) calculate average records/sec and 30-day logical capacity; (b) propose an access key and time bucket; (c) list three measurements needed before choosing MongoDB or Cassandra.

**Reference guidance:** `50,000 × 12 / 60 = 10,000` records/sec average; each day produces `864,000,000` records, equal to `691.2 GB` logical payload/day; 30 days is about `20.736 TB` logical, before compression, indexes, and replicas. The dominant query can use `vehicleId` combined with a day/hour bucket and sort by timestamp. Measure event distribution per vehicle (especially unusually chatty vehicles), partition/document sizes, and the number of buckets read in a 2-hour query; finally benchmark write peaks and query latency with realistic retention/TTL.

**Key takeaway:** decisions among document, key–value, wide-column, and graph stores are only reliable when shape and access patterns are quantified, sizes are measured across distributions, and growth accounts for both **live capacity** and **peak read/write load**.
