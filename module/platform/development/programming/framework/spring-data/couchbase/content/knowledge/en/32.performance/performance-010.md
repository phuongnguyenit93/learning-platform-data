# Analyzing Large Documents, Hot Keys, and Skewed Workloads

## 1. Three Symptoms Easily Lumped Together as "Couchbase Is Slow"

An e-commerce system running **Spring Data Couchbase** hits three issues: the order-view endpoint sees p99 climb as JSON documents accumulate thousands of history events; a `counter::global-orders` counter gets updated concurrently by many requests and hits CAS conflicts; and one Data node saturates while cluster-wide average CPU still looks moderate.

The three phenomena can overlap, yet they **do not share the same root cause**:

- **Large document:** many bytes must be transferred, decoded, mapped, serialized, or rewritten on every operation.
- **Hot key:** a single document ID absorbs disproportionately high read or update traffic, especially when multiple writers contend for the same version.
- **Skewed workload:** requests concentrate on a narrow subset of keys, partitions/vBuckets, nodes, tenants, or query shapes; system-wide averages mask localized bottlenecks.

The lesson **"Analyzing Large Documents, Hot Keys, and Skewed Workloads"** belongs to the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module. The module focuses on the Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; and designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to balance performance, consistency, and operability.

**After this lesson, you will be able to:**

1. Analyze document size distributions and tie them to latency, bytes, and GC.
2. Distinguish read-hot, write-hot, CAS-hot, and query-hot workloads.
3. Explain vBucket/key placement without mistaking shared prefixes for shared nodes.
4. Choose among `findById`/`get`, `lookupIn`, `mutateIn`, and SQL++ projections appropriately.
5. Design bounded documents, split summary/detail/event models, or shard counters when warranted.
6. Understand trade-offs across CAS, idempotency, TTL, transactions, and read aggregations.
7. Control reactive concurrency, cache stampedes, N+1 fan-outs, and noisy tenants.
8. Measure p50/p95/p99, goodput, body/wire bytes, per-node saturation, and conflict rates.
9. Construct multi-dimensional benchmarks across document size, key skew, and read/write mixes.

Examples target Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, and compatible Couchbase Java SDK 3.x. Metric names and settings vary by Couchbase Server version; verify on your live cluster before drawing conclusions.

## 2. Running Data Model

~~~text
Bucket: commerce

Scope: sales
  Collection: orders
    order::O-2026-001
    order::O-2026-002
  Collection: order_details
    order-detail::O-2026-001
  Collection: order_events
    order-event::O-2026-001::e-001

Scope: metrics
  Collection: counters
    counter::daily-orders::2026-11-25
    views::2026-11-25::shard-00

Scope: checkout
  Collection: carts
    cart::u-42
~~~

Initial order document:

~~~json
{
  "docType": "order",
  "tenantId": "tenant-a",
  "customerId": "u-42",
  "status": "PAID",
  "createdAtEpochMs": 1795582800000,
  "total": 150000,
  "currency": "VND",
  "items": [
    {"sku": "SKU-A", "quantity": 2},
    {"sku": "SKU-B", "quantity": 1}
  ],
  "statusHistory": [
    {"eventId": "e-001", "status": "CREATED"},
    {"eventId": "e-002", "status": "PAID"}
  ],
  "metrics": {"viewCount": 41}
}
~~~

If `statusHistory` and `items` grow unboundedly, the document gets wider over time. If `metrics.viewCount` is updated on every GET, the document also becomes write-hot. If one tenant generates the bulk of traffic, the cluster becomes skewed even with millions of keys.

## 3. High-Level Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Poor p99 latency or throughput"] --> B{"Large body bytes?"}
    B -- "Yes" --> C["Full GET/mapping/SELECT *?"]
    C --> D["Projection / lookupIn / split document"]
    B -- "No or already optimized" --> E{"Requests concentrated on few keys?"}
    E -- "Heavy reads" --> F["Cache/single-flight respecting freshness"]
    E -- "Heavy writes" --> G["CAS, retries, atomic counters, sharding"]
    E -- "Unclear" --> H["Per-node metrics, Query/Index, GC/network"]
    D --> I["Benchmark + correctness tests"]
    F --> I
    G --> I
    H --> I
~~~

These branches are not mutually exclusive. One document can be both large and write-contended. A query can be slow from a wide index scan even if the response only returns two fields.

## 4. "Large Document" Depends on Access Patterns

A 100 KiB JSON document may be small for a batch export, yet overly wide for an API reading just `status` at 5,000 GET/s. Conversely, a 2 KiB document updated thousands of times per second is still a hot key.

| Property | Diagnostic Question |
| --- | --- |
| Serialized JSON size | How many bytes is the body; what are p95/p99 sizes? |
| Read projection | Reading the full entity or only a few fields? |
| Write pattern | Replacing full JSON or updating a few paths? |
| Operations per key | What is read/write QPS on the hot key group? |
| Array growth | Does data grow unboundedly? |
| CAS conflicts | How many writers collide on stale versions? |
| TTL | Is there a deadline/expiry or `maxTTL`? |
| Indexed fields | Are frequently mutated fields indexed? |
| Mapping | How many objects do Spring Data converters allocate? |
| Tail latency | Do large documents correlate with p99 and GC spikes? |

Never impose a rigid size cutoff like "over 10 KiB is bad" without knowing the workload. Maximum document size limits also depend on server version; never design near the ceiling.

## 5. Why Do Large Documents Slow Down Reads?

~~~mermaid
flowchart LR
    A["Data service"] --> B["KV response bytes"]
    B --> C["SDK decode"]
    C --> D["Spring Data converter"]
    D --> E["Domain entity + collections"]
    E --> F["DTO / HTTP JSON"]
    F --> G["Caller"]
~~~

The `repository.findById` path incurs:

- Network payload, TLS, and compression costs.
- SDK buffers and JSON decoding.
- Java heap allocations for nested objects and arrays.
- Spring Data converters and type mapping.
- Garbage collection under high concurrent request volume.
- DTO/HTTP serialization if nearly the whole entity is returned.
- Application cache memory if caching full documents.

When an API only needs a few fields, much of that work is pure waste.

### 5.1. Logical Bytes Are Not Wire Bytes

`contentAsBytes().length` measures body bytes returned by the SDK API; it excludes protocol framing, TLS, retries, and actual bytes traversing the wire.

Reports should keep logical JSON bytes, HTTP response bytes, and network ingress/egress separate. Java `String.length()` is also not the UTF-8 byte length of JSON.

## 6. Instrumenting Body Size and KV Latency

Custom Micrometer metrics example:

~~~java
import com.couchbase.client.java.Collection;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class OrderReadProbe {
    private final Collection orders;
    private final DistributionSummary bytes;
    private final Timer timer;

    public OrderReadProbe(Collection orders, MeterRegistry registry) {
        this.orders = orders;
        this.bytes = DistributionSummary.builder(
                    "app.order.kv.response.body.bytes")
                .baseUnit("bytes")
                .tag("collection", "orders")
                .register(registry);
        this.timer = Timer.builder("app.order.kv.get.duration")
                .tag("collection", "orders")
                .register(registry);
    }

    public byte[] getRaw(String id) {
        return timer.record(() -> {
            byte[] data = orders.get(id).contentAsBytes();
            bytes.record(data.length);
            return data;
        });
    }
}
~~~

These are **custom app metrics**, not built-in metrics provided automatically by every SDK. For production operations, add a low-cardinality `outcome` tag (`success`/`not_found`/`timeout`). Never tag individual document IDs or user IDs onto time series.

### 6.1. Size Histograms Matter More Than Averages

A dataset with 99% 2 KiB documents and 1% 500 KiB documents can drive high tail latency and GC pauses despite a modest average size. Measure p50/p95/p99 body size distributions and correlate them with endpoint p50/p95/p99 latency.

Never average p99 across multiple JVM instances and call it fleet p99.

## 7. A Small DTO Does Not Make KV GET Read Fewer Bytes

~~~java
OrderDocument order = repository.findById(id)
        .orElseThrow();

return new OrderStatusResponse(
        order.getId(), order.getStatus());
~~~

This returns a slim HTTP DTO, yet `repository.findById` may still fetch and map the entire entity. Creating a DTO **after reading** does not shrink Couchbase-to-JVM traffic.

When the exact document key is known and only a few fields are needed, check SDK `lookupIn`. When searching by predicates, check SQL++ `SELECT` projections and covering indexes.

## 8. `lookupIn`: Reading Selected Paths in a Large Document

~~~java
import java.util.List;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.LookupInResult;

LookupInResult read = orders.lookupIn(
    "order::O-2026-001",
    List.of(
        LookupInSpec.get("status"),
        LookupInSpec.get("total")
    )
);

String status = read.contentAs(0, String.class);
Long total = read.contentAs(1, Long.class);
~~~

`lookupIn` is a key-based KV sub-document operation requiring no Query service or GSI. It reduces response bytes when only a few paths of a large JSON document are needed.

**Caveats:** never promise the server reads only a few bytes from disk or that `lookupIn` is always faster. Internal costs depend on engine, cache state, and workload. Handle missing paths and type errors explicitly; never lump `PathNotFoundException` together with missing documents or timeouts.

## 9. `mutateIn`: Avoid Resending Full JSON When Updating a Few Fields

~~~java
import java.time.Instant;
import java.util.List;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.StoreSemantics;

orders.mutateIn(
    "order::O-2026-001",
    List.of(
        MutateInSpec.replace("status", "PACKED"),
        MutateInSpec.upsert(
            "updatedAtEpochMs", Instant.now().toEpochMilli())
    ),
    MutateInOptions.mutateInOptions()
        .storeSemantics(StoreSemantics.REPLACE)
        .preserveExpiry(true)
);
~~~

Paths inside one `mutateIn` execute atomically on **a single document**. Keep in mind:

- `StoreSemantics.REPLACE` requires the root document to exist, preventing accidental resurrection of expired data.
- `preserveExpiry(true)` preserves TTL as supported by your API and server version.
- Direct SDK calls skip Spring Data auditing, custom converters, `@Version`, and Bean Validation.
- Updating an indexed field still triggers index maintenance.
- Smaller logical patch bytes do not imply physical disk writes shrink in exact proportion.

If status transitions are only valid from `PAID`, a blind `replace("status", "PACKED")` is **not enough**; read state first and use CAS.

## 10. CAS Conflicts Signal Contending Writers

~~~text
A: GET order status=PAID, CAS=c1
B: GET order status=PAID, CAS=c1
A: REPLACE CAS=c1 -> PACKED, new CAS=c2
B: REPLACE CAS=c1 -> CANCELLED -> CAS mismatch
~~~

CAS/`@Version` prevents stale-version overwrites. A hot document with many concurrent writers drives up CAS conflicts, retries, and p99.

Proper retry loop:

1. Re-read state and CAS.
2. Re-validate authorization and business invariants.
3. If still valid, issue mutation with the new CAS.
4. Bound retries and backoff within the latency budget.
5. If no longer valid, return the appropriate conflict or business rejection.

Never "optimize" by removing CAS if the application must prevent lost updates.

### 10.1. CAS Conflicts Differ from Timeouts

CAS mismatch indicates the version changed; a timeout can leave an ambiguous outcome. Retrying an `increment` or `arrayAppend` after an ambiguous timeout can double-apply the edit. Classify errors per SDK version and enforce idempotency.

## 11. vBucket Placement and Document Keys

Couchbase distributes KV documents across **vBuckets** using server hashing and partitioning. Each vBucket has active and replica locations per cluster topology. A specific document key is served by its active partition at that moment—updates to that single key do not spread across all Data nodes.

~~~mermaid
flowchart TD
    A["Distinct document IDs"] --> B["Hash/partition routing"]
    B --> C["vBucket active on node 1"]
    B --> D["vBucket active on node 2"]
    B --> E["vBucket active on node 3"]
    C --> F["Replica placement per bucket config"]
    D --> F
    E --> F
~~~

Important consequences:

- Many distinct keys distribute across many vBuckets and nodes.
- **One hot key** still routes writes through a single active path at any instant; adding nodes does not multiply independent write capacity for that exact key.
- Sharing a prefix like `order::` does **not** force all orders onto the same node.
- If a tiny group of keys receives most traffic, load still skews even in a massive keyspace.
- Rebalances or failovers can shift placement; never hardcode business logic around which node owns a key.

Analyze hot partitions using real cluster metrics and topology, never by guessing from key names.

## 12. Classifying Hot Keys

| Hotness Type | Symptom | Cause / Trade-off |
| --- | --- | --- |
| Read-hot | Heavy GETs on rarely changing key | Network, CPU, caching |
| Write-hot | Very high mutation rate | Replication, durability, indexes |
| CAS-hot | Many read-modify-writes on one doc | Conflicts and retries |
| Large-read-hot | Repeated GETs of huge JSON | Bytes, GC, p99 |
| Large-write-hot | Repeated replaces of huge JSON | CPU, disk, network |
| TTL-churn | Frequent create/expire/refresh cycles | Expiry and cache invalidation |
| Query-hot | Repeated SQL++ shape scanning wide ranges | Query/Index bottlenecks |

A read-only cache does not solve write-hot keys. `mutateIn` shrinks patch bytes without eliminating same-key write contention.

## 13. Skewed Traffic: Top 1% of Keys Can Drive 80% of Requests

Two-tier example:

| Tier | % of Keys | % of GET/PUT |
| --- | ---: | ---: |
| Hot set | 1% | 80% |
| Long tail | 99% | 20% |

This is an **illustrative hypothetical distribution**, not a cluster measurement. Production traffic often approximates Zipf-like curves driven by tenants, flash sales, time of day, hot SKUs, or short-lived campaigns.

Even at identical total requests/sec, uniform and skewed workloads produce vastly different p99 and per-node resource profiles.

### 13.1. Why Average Cluster CPU Can Mislead

If three Data nodes run at 90%, 30%, and 25% CPU, the average is ~48%—hiding that the first node is near saturation. Inspect CPU, disk, network, and KV latency **per node** alongside key/vBucket distribution before adding nodes or tuning concurrency.

## 14. Observing Hotness Without Exploding Cardinality

Never attach `documentId`, `userId`, or session tokens to every time-series metric: high label cardinality destabilizes monitoring systems and leaks sensitive information.

Instead:

- Use timers/histograms tagged by operation, collection, outcome, and instance.
- Use sampled, masked/hashed logs or traces per policy to analyze hot cohorts.
- Aggregate key frequencies outside metric labels (heavy-hitter analysis).
- Use bounded cohort labels like `hot_cohort=yes/no` once properly classified.
- Inspect node metrics and topology via Couchbase UI/APIs for your version.
- Record the exact keyspace without logging raw document bodies, OTPs, or secrets.

Do not assume the server always exposes queryable per-key metrics directly; application-side sampling and proper observability tooling may be needed.

## 15. A Hot Node Is Not Always Caused by One Key

An overloaded Data node can stem from:

1. A single hot key in an active partition.
2. Multiple hot keys placed on the same node.
3. Degraded disk, network, or CPU on that specific node.
4. Temporary data migration, rebalance, or failover load.
5. Oversized payloads or heavy document churn.
6. A noisy-neighbor tenant workload.
7. Query/Index fetch pressure landing on Data nodes.

Diagnosis requires correlating per-node resource metrics, KV op rates, partition placement, retries/timeouts, app GC, and query plans. **Adding nodes helps cluster-wide capacity**, yet may not relieve single-key contention.

## 16. CAS Conflict Ratios and Retry Amplification

~~~text
CAS conflict ratio =
  CAS mismatch attempts / total CAS-guarded write attempts

Business goodput =
  successful business writes / measurement seconds

SDK attempt rate =
  all write attempts including retries / seconds
~~~

A business write requiring three attempts counts as **one** successful request and **three** SDK attempts—not three processed orders.

Measure p50/p95/p99 latency, offered rate, completed goodput, CAS mismatches, timeouts/ambiguous outcomes, total retries, and Data service saturation together. If retries climb while goodput stagnates, contention amplification is occurring.

## 17. Reduce Write Frequency Where Business Rules Allow

Before implementing sharded counters, ask whether every event truly requires an immediate write.

Examples:

- `lastViewedAt` might only need updating once per minute if the product contract permits.
- Analytics events can flow through time-windowed aggregation pipelines.
- Multiple edits to one document can merge into a single `mutateIn`.
- Avoid refreshing TTL on every GET unless session semantics require sliding expiration.
- Use debouncing/coalescing where valid without dropping required events.

Never silently drop or batch payment, billing, or audit events. Write reduction must obey risk and retention contracts.

## 18. Atomic Increments Reduce Lost Updates Without Eliminating Hot Keys

~~~java
import java.util.List;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.StoreSemantics;

counters.mutateIn(
    "counter::daily-orders::2026-11-25",
    List.of(MutateInSpec.increment("value", 1)),
    MutateInOptions.mutateInOptions()
        .storeSemantics(StoreSemantics.REPLACE)
        .preserveExpiry(true)
);
~~~

`increment` avoids the CAS-less GET→compute→REPLACE lost-update pattern. Still, every increment hits **the same document**, still generating replication, durability, and TTL/index work as configured.

On an ambiguous timeout, **blindly retrying an increment can double-count**. Exactly-once counting requires event IDs, idempotency, and deduplication per business design.

## 19. Sharded Counters: Splitting One Hot Key into Many Keys

~~~text
Before:
counter::pageviews::2026-11-25

After:
pageviews::2026-11-25::shard-00
pageviews::2026-11-25::shard-01
...
pageviews::2026-11-25::shard-31
~~~

Events route to a shard using a stable ID or testable distribution scheme. When shard keys spread evenly, the per-document write rate drops.

~~~mermaid
flowchart LR
    A["Event with eventId"] --> B["Hash(eventId) mod N"]
    B --> C["Shard 0"]
    B --> D["Shard 1"]
    B --> E["Shard ..."]
    B --> F["Shard 31"]
    C --> G["Read + Sum"]
    D --> G
    E --> G
    F --> G
~~~

**Trade-offs:**

- Reading the total requires N reads or a materialized summary.
- Those reads do not automatically form an atomic snapshot while values mutate.
- Retrying the same event still needs idempotency; hashing picks a shard without preventing double-counting.
- Resizing shard counts requires migration and routing versioning.
- TTL and retention must be managed per shard.
- A poor hash input can still skew.

Do not use sharded counters like this for quotas or billing requiring exact atomic totals without a dedicated consistency design.

## 20. Deterministic Shard Selection by Event ID

~~~java
public final class ShardKeys {
    private static final int SHARDS = 32;

    private ShardKeys() {}

    public static String forEvent(
            String day, String stableEventId) {
        if (day == null || day.isBlank()
                || stableEventId == null
                || stableEventId.isBlank()) {
            throw new IllegalArgumentException("Invalid input");
        }

        int shard = Math.floorMod(
            stableEventId.hashCode(), SHARDS);

        return "pageviews::" + day
                + "::shard-" + String.format("%02d", shard);
    }
}
~~~

`hashCode()` is a deterministic hashing example for simulation, not cryptographic security. Measure the actual distribution: if event IDs are correlated or attacker-controlled, a stronger hash or salt may be needed.

- Hash by event ID: distinct events spread across shards.
- Hash by user ID: a hyper-active user still concentrates onto one shard.
- Random shard per attempt: risks splitting retries of the same event without solving duplicates.
- All service instances must agree on shard count and routing version.

## 21. Summing Shards and Understanding the New Read Cost

A blocking GET loop:

~~~java
long sum = 0L;
for (int shard = 0; shard < 32; shard++) {
    String key = "pageviews::2026-11-25::shard-"
            + String.format("%02d", shard);
    try {
        var row = counters.get(key);
        sum += row.contentAsObject().getLong("value");
    } catch (com.couchbase.client.core.error
            .DocumentNotFoundException ignored) {
        // Valid only if an absent shard is defined as 0.
    }
}
~~~

This runs **32 sequential GETs**, resulting in high total read latency. You can use bounded concurrent fan-out or periodic summaries where the contract permits.

Never treat a missing shard as 0 if the schema requires every shard to exist. Summing 32 GETs during concurrent writes **does not guarantee an instantaneous snapshot**. If an exact figure is needed for payment decisions, use a different mechanism.

## 22. Time-Bucket Shards and Late-Arriving Data

Example:

~~~text
views::2026-11-25::09::shard-00
views::2026-11-25::09::shard-01
views::2026-11-25::10::shard-00
...
~~~

Time buckets can:

- Limit how long any single key endures continuous updates.
- Align TTL and retention with time windows.
- Support hourly or daily reporting.
- Prevent unbounded growth in one document.

You must still handle: UTC/timezones, day boundaries, late events, replays, shard initialization, fixed TTL deadlines, and higher document/index-entry counts.

Never share a single TTL across order details, sessions, and view aggregates: their lifecycles differ.

## 23. Sharding Differs from Replication and Durability

Sharding creates **multiple logical keys** to spread operations. Replication creates **copies of data** for fault tolerance and supported replica reads. Adding replicas does not create 32 independently writable counters for the same business total.

For each shard, durability levels still follow the failure contract. `MAJORITY` adds cost per write; never drop durability just to make hot-counter benchmarks look faster if data loss is unacceptable.

## 24. Hot Reads: Caching and Single-Flight When Freshness Allows

A heavily read, rarely updated product profile can be cached:

~~~text
HTTP -> Authorization -> cache lookup
                         |
                hit      |      miss
                |        |        |
              DTO       KV GET -> cache -> DTO
~~~

Define carefully:

- Cache keys including tenant, locale, and permission context when responses depend on them.
- TTL and invalidation on mutations or revocations.
- Maximum tolerable staleness age.
- Cache memory limits and eviction behavior.
- Stampede protection when a key expires.
- Error handling when Couchbase times out.

**A cache hit is not a faster KV GET**; benchmarks must separate cache hits/misses from total Couchbase operation rates.

### 24.1. Cache Stampedes Trigger Hot-Read Bursts

When a hot key's cache entry expires, thousands of requests miss simultaneously and hit Couchbase together, spiking QPS. Single-flight/request coalescing, TTL jitter, and bounded background refresh help, provided errors are handled cleanly.

Never cache expired or revoked sessions/OTPs past their deadline; performance never overrides security contracts.

## 25. Full-Document Replacement and Hot Writes

A service reads an entire document just to change `status`:

~~~java
import com.couchbase.client.java.kv.ReplaceOptions;

var previous = orders.get(orderId);
var json = previous.contentAsObject();
json.put("status", "PACKED");

orders.replace(
    orderId,
    json,
    ReplaceOptions.replaceOptions()
        .cas(previous.cas())
        .preserveExpiry(true)
);
~~~

This makes sense when validating the whole aggregate, modifying many fields, or preserving domain lifecycle logic. Yet for a 200 KiB body just to flip a short string, GET + full REPLACE creates unnecessary bytes, mapping, and allocations.

Benchmark against `lookupIn` to read required state + `mutateIn` with CAS, holding authorization, durability, and TTL constant. Never compare full replace with CAS against a CAS-less blind sub-document write and credit the gap purely to payload size.

### 25.1. Sometimes One Document Should Stay Unified

When fields share a strict atomic invariant and are usually read and written together, keeping them in **one document** often beats splitting across keys. Shrinking size is not the sole goal; weigh business semantics and post-split transaction costs.

## 26. Unbounded Arrays: Growth Over Time

An order embedding a long status history:

~~~json
{
  "status": "PAID",
  "statusHistory": [
    {"eventId": "e-1", "status": "CREATED"},
    {"eventId": "e-2", "status": "PAID"},
    {"eventId": "e-3", "status": "PACKED"}
  ]
}
~~~

Even if `MutateInSpec.arrayAppend` keeps write requests small, the array and document keep growing. Eventually full GETs, conversions, index maintenance, and replication grow heavy.

Alternative model:

~~~text
orders:
  order::O-2026-001
    status, total, recentEventIds, timestamps

order_events:
  event::O-2026-001::e-001
  event::O-2026-001::e-002
  event::O-2026-001::e-003
~~~

Order summaries stay compact while events are immutable records. History can be queried by `orderId` and `eventAt` using a suitable index.

**Never discard audit history just to boost throughput.** Retention and compliance must remain intact; post-split, you may need transactions or an outbox if order state and events must commit together.

## 27. Split Documents Around Real Access Patterns

| Logical Entity | Contents | Access Pattern |
| --- | --- | --- |
| Order summary | ID, customer, status, totals, timestamps | KV GET, SQL++ list |
| Order detail | Address, items, discounts | KV GET on detail view |
| Order events | Audit/event records | SQL++ by `orderId`/time |
| View counter shards | Numeric counter state | KV increment and sum |
| Cart/session | State, expiry/deadline | KV CAS, policy-driven TTL |
| Inventory reservation | Quantities and reservation IDs | KV/transaction per invariant |

List reads avoid fetching details or events. However, the detail endpoint may now issue 2–3 GETs plus assembly mapping. **Measure the end-to-end request graph**, not just summary read speed.

### 27.1. Do Not Over-Split Every Field into Its Own Document

Each separate document adds metadata overhead, key management, indexing/TTL rules, network calls, and transaction complexity when fields must stay synchronized. Split only when work saved exceeds new overhead.

## 28. Splitting Documents Changes Atomicity

Before splitting, a single `mutateIn` updated `status` and `updatedAt` atomically **inside one document**.

After splitting:

~~~text
order::O-1
event::O-1::e-42
~~~

two independent KV mutations no longer commit together automatically. If the contract mandates "every status change must record an audit event," use Couchbase Transactions or an outbox/saga pattern to preserve architectural consistency.

CAS/`@Version` protects the version of **one document**—it does not span multiple keys. Transactions carry staging, commit, metadata, and retry costs; balance against real invariants rather than dropping transactions for a prettier p99.

## 29. SQL++ Projection Shrinks Width; Good Indexes Shrink Scans and Fetches

Query returning the full entity:

~~~sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Narrow projection:

~~~sql
SELECT META(o).id AS id,
       o.status,
       o.total,
       o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Selecting fewer fields reduces serialized JSON/DTO bytes. Yet if Query still `Fetch`es 50,000 documents and sorts before `LIMIT`, a narrow response **is not enough**. Align indexes with predicates and sorting, and verify with `EXPLAIN`.

Candidate index:

~~~sql
CREATE INDEX ix_orders_customer_recent
ON `commerce`.`sales`.`orders` (
    customerId,
    createdAtEpochMs DESC,
    status,
    total
);
~~~

If the optimizer can use the index to filter, order, and cover the projection, it may eliminate `Fetch` and extra sorting. Still, syntax, sargability, missing fields, and actual plans depend on your Couchbase Server release; **never claim an index covers or pushes down before running `EXPLAIN`**.

### 29.1. Cost of Wide Indexes

Indexes containing many fields expand disk/memory usage and write amplification. A large document whose indexed fields mutate frequently can load the Index service even while KV GET endpoints stay fast. Measure reads and writes together.

## 30. Avoid N+1 Patterns After Splitting

Anti-pattern:

~~~text
SQL++ fetches 1,000 summaries
   -> 1,000 KV GET details
   -> Java filters down to 20
   -> HTTP returns 20
~~~

Fixes:

1. Push predicates, `ORDER BY`, and `LIMIT` into SQL++ before returning results.
2. When the list view needs only summary fields, use a covering projection and skip detail GETs.
3. Fetch detail documents strictly for the final displayed subset.
4. Apply bounded concurrency and timeout budgets to KV fan-outs.
5. Cache details safely if business rules permit.
6. Never silently swallow missing details if that signals an integrity error.

Shrinking one document's byte size while introducing 1,000 extra round trips **is not a net optimization**.

## 31. Bounded Reactive Fan-Out

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<JsonObject> details =
    Flux.fromIterable(detailIds)
        .flatMap(
            id -> orderDetails.reactive()
                .get(id)
                .map(r -> r.contentAsObject())
                .onErrorResume(
                    DocumentNotFoundException.class,
                    e -> Mono.empty()
                ),
            12
        );
~~~

This assumes `detailIds` is a bounded list and `orderDetails` is an initialized SDK `Collection`. Ignore not-found only when the business contract allows; otherwise let errors propagate.

- `flatMap` concurrency of 12 is illustrative, not a fixed optimum.
- Total concurrency = requests × fan-out × instances; many small pipelines can still flood the Data service.
- `flatMap` does not guarantee result order; use `flatMapSequential` or attach IDs if order matters.
- Never call `block()` on a WebFlux event loop.
- Backpressure does not increase Data or Query service capacity.
- `collectList()` on a stream of millions of rows still risks OOM.

### 31.1. System-Wide Request Bounds

Beyond single-pipeline caps, enforce admission control, rate limits, and per-tenant/per-workload bulkheads so one hot endpoint cannot degrade the entire service. Monitor in-flight operations fleet-wide, not just per request.

## 32. Spring Data Mapping and Data Model Changes

Summary entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderSummaryDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String customerId;
    private String status;
    private Long total;
    private Long createdAtEpochMs;

    protected OrderSummaryDocument() {}

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Long getTotal() { return total; }
    public Long getCreatedAtEpochMs() { return createdAtEpochMs; }
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderSummaryRepository
    extends CouchbaseRepository<OrderSummaryDocument, String> {
}
~~~

`findById` uses key-based KV lookup. Derived methods by customer/status generate SQL++/index queries; inspect the framework's actual generated SQL++ before designing indexes.

### 32.1. SDK Patches Do Not Run Spring Data Callbacks

When using SDK `mutateIn`:

- JSON paths must match persisted field names, which may differ from Java properties via `@Field`.
- Repository auditing and lifecycle callbacks do not run automatically.
- Document CAS changes even when modifying a single field.
- Preserve type metadata and converter expectations.
- `@Document(expiry)` does not automatically govern raw SDK options.
- Cross-test that repositories deserialize documents written by SDK mutations and vice versa.

Do not mass-refactor `repository.save` to raw SDK JSON without verifying mapping, concurrency, and TTL behavior.

## 33. Index Maintenance Does Not Disappear with Sub-Document Edits

A common misconception:

> "I only changed one JSON path, so the server and Index service only do a few bytes of work."

`mutateIn` shrinks client request payloads, yet the Data service still maintains the document, replication/durability, and related indexes. If `status` belongs to a GSI, updating `status` still triggers index maintenance.

Measure KV latency, bytes, Data CPU/disk/network, Index CPU/size, Query scans, error rates, and write throughput. Never extrapolate physical I/O purely from `S_patch / S_full` without measuring.

## 34. TTL and Split Documents

After splitting, documents may have separate lifetimes:

- Order summary outlives cart/session data.
- Order detail follows order retention rules.
- Audit events follow legal retention policies.
- Counter shards expire after their reporting window.
- Bucket/collection `maxTTL` may impose defaults or caps.

When patching a live key with a fixed deadline:

~~~java
var changed = counters.mutateIn(
    shardKey,
    java.util.List.of(
        MutateInSpec.increment("value", 1)
    ),
    MutateInOptions.mutateInOptions()
        .storeSemantics(StoreSemantics.REPLACE)
        .preserveExpiry(true)
);
~~~

Here `counters`, `shardKey`, and SDK imports follow earlier examples. `preserveExpiry(true)` requires server/API support; verify expiry metadata before and after in integration tests. Never let each increment accidentally extend TTL when retention must stay fixed.

### 34.1. Is a Missing Shard Zero or an Error?

If shards are lazily created by policy, missing shards can mean 0. However, if a shard should exist and expired early via TTL before aggregation, treating it as 0 corrupts reports. Define shard lifecycles, late-event handling, backfills, and monitoring clearly.

## 35. Multi-Tenant Skew and Noisy Neighbors

One tenant can generate 70% of Query/Index or KV traffic, degrading other tenants even when each tenant owns many keys.

Evaluate:

- Metrics segmented by bounded tenant cohorts—never unrestricted user ID tags.
- Workload-specific rate limiting and admission control.
- Composite indexes starting with `tenantId` plus business filters.
- Separating reporting/batch jobs from latency-sensitive online traffic.
- Dedicated namespaces or clusters for massive workloads.
- Fairness and p99 benchmarks for unaffected tenants under noisy-neighbor load.

Do not spin up per-tenant buckets or collections without assessing index, configuration, RBAC, and migration overhead.

## 36. Query-Hot Workloads Without a Single Hot KV Key

Example report query:

~~~sql
SELECT o.status, COUNT(1) AS orderCount
FROM `commerce`.`sales`.`orders` AS o
WHERE o.createdAtEpochMs >= $fromEpochMs
GROUP BY o.status;
~~~

Run continuously, this query scans many index entries, aggregates, and consumes Query/Index resources even with no single hot document ID.

Mitigations:

- Indexes tailored to predicates and projections.
- `EXPLAIN`, query profiles, and scanned/fetched row counts.
- Pre-aggregation or materialized counters where consistency permits.
- Time-windowed report caching and bounded request rates.
- Isolated reporting services and scheduled batch loads.

Do not try to cure every SQL++ bottleneck by introducing sharded KV counters.

## 37. Replica Reads and Consistency

Certain SDK APIs support reading from replicas, though visibility and staleness differ from active-node reads per API and server version.

For read-hot keys:

1. Determine whether stale reads are acceptable.
2. Verify SDK support, active/replica topology, and feature constraints.
3. Measure actual tail latency, error rates, and bytes.
4. Test mutation visibility, TTL, and failover behavior.
5. Never weaken consistency on endpoints requiring read-your-writes.

Replication improves fault tolerance and supports permitted read patterns, without turning one hot document into multiple independently writable copies.

## 38. Durability Adds Cost to Hot Writes

`DurabilityLevel.MAJORITY` or persistence levels add replica/disk acknowledgment requirements. A continuously updated hot key exposes tail latencies across network links, disks, and server queues.

Check:

- Replica counts, topology, and server version.
- Data service CPU and disk latency.
- Ambiguous mutation outcomes.
- Retry storms and idempotency.
- Index maintenance on indexed fields.
- Goodput and p99 under skewed loads.

Never lower durability just to trim p99 when business rules require surviving node failures. **A timeout after an increment does not prove the increment did not apply**—never blind-retry.

## 39. Transactions and Aggregate Boundaries

If splitting creates:

~~~text
order::O-1
order-detail::O-1
order-event::O-1::e-42
~~~

and business logic requires multiple documents to commit together, use Couchbase Transactions or an outbox/saga pattern.

A hot inventory key inside transactions causes conflicts and retries; raising concurrency can worsen throughput. When optimizing, consider reservation records, aggregate boundaries, and idempotency.

**CAS is not a multi-document transaction.** Updating status and inventory on two separate keys independently can succeed on one and fail on the other.

## 40. Benchmark Matrix: Size × Skew × Read/Write Ratio

Vary axes independently:

| Variable | Example Levels | Goal |
| --- | --- | --- |
| Document size | 2, 64, 512 KiB | Bytes, mapper, GC |
| Key distribution | Uniform; top 1% gets 80% of requests | Hotness and skew |
| Read/write ratio | 95/5, 80/20, 20/80 | Isolate bottlenecks |
| Concurrency | 1, 8, 32, 128 | Queues and saturation |
| Access method | GET, `lookupIn`, `mutateIn`, `replace` | Real efficiency |
| Index coverage | Indexed vs. unindexed updated fields | Index maintenance |
| Durability | Business-required level | Replica/disk cost |
| Cache | Cold/warm with tracked hit ratio | Cache effects |
| TTL | No TTL vs. fixed deadline | Expiry correctness |
| Node topology | Cluster size, node count, placement | Per-node skew |

Levels above are **planning examples**, not measured baselines. Avoid uncontrolled load against production.

### 40.1. Experiment Separating Size from Skew

At least four cells:

~~~text
A: uniform keys, small JSON
B: uniform keys, large JSON
C: skewed keys, small JSON
D: skewed keys, large JSON
~~~

Comparing only A and D cannot isolate how much comes from payload size versus skew. Hold hardware, SDK, config, consistency, and arrival model constant.

### 40.2. Compare Updates Under Identical Business Contracts

~~~text
Full write:
  GET -> validate state -> REPLACE CAS -> preserveExpiry

Sub-document:
  lookupIn -> validate state -> mutateIn CAS -> preserveExpiry
~~~

Never drop validation or CAS from the second option and report "subdoc is X% faster" as if they were equivalent.

## 41. Generating Synthetic Skewed Workloads Safely

~~~java
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

public record SkewedKeys(
        List<String> hot,
        List<String> cold,
        double hotProbability) {

    public SkewedKeys {
        if (hot == null || hot.isEmpty()
                || cold == null || cold.isEmpty()
                || hotProbability < 0 || hotProbability > 1) {
            throw new IllegalArgumentException(
                "Invalid distribution");
        }
    }

    public String next() {
        var r = ThreadLocalRandom.current();
        var candidates = r.nextDouble() < hotProbability
                ? hot : cold;
        return candidates.get(r.nextInt(candidates.size()));
    }
}
~~~

With 1% hot keys and `hotProbability=0.8`, roughly 80% of requests hit the hot cohort in this two-tier simulation. This is **not an exact Zipf distribution**; calibrate against observed production key frequencies for complex skew.

Use synthetic IDs instead of real production IDs, PII, or tokens, preserving needed sizes and patterns without leaking sensitive data into tests.

## 42. Open-Loop Load and Coordinated Omission

**Closed-loop** generators send the next request only after the prior one completes; slowdowns naturally throttle the offered rate. **Open-loop** generators maintain a target arrival rate, revealing true p99 and saturation under growing load.

When benchmarking:

- Record offered requests/s separately from completed goodput/s.
- Track in-flight, queued, and cancelled requests.
- Never exclude timeouts from reported conclusions.
- Verify load generator CPU, network, and socket capacity.
- Understand how your tool accounts for coordinated omission.
- Separate warm-up from steady state and record a run ID.

Tests of only a few dozen requests lack statistical basis for p99.

## 43. Layer-Accurate Metrics to Collect

| Metric | Useful Grouping |
| --- | --- |
| HTTP p50/p95/p99 | Endpoint, outcome, size cohort |
| KV p50/p95/p99 | GET, `lookupIn`, `mutateIn`, `replace` |
| Business goodput | Successful requests/s |
| SDK attempt rate | Includes retries |
| CAS conflicts | Rate and conflict ratio per attempts |
| Logical body bytes | Histogram per collection and operation |
| HTTP/network bytes | Egress/ingress at clearly defined layer |
| Data service CPU/disk/network | Per-node, not just cluster average |
| Query/Index service | Plans, scanned entries, Fetch, CPU |
| App JVM heap/GC | Allocations and pauses |
| Hot cohort share | Bounded cohorts, never raw IDs |
| Cache hits/misses | Miss storms and evictions |
| Timeouts/ambiguous outcomes | Never hidden in success averages |

If your SDK or server version does not expose a specific assumed metric name, use the telemetry actually supported by your release and document any visibility limits.

## 44. Illustrative Figures and Avoiding False Conclusions

| Metric | Uniform 2 KiB GET | Skewed 512 KiB GET |
| --- | ---: | ---: |
| Average | 8 ms | 35 ms |
| p95 | 18 ms | 110 ms |
| p99 | 40 ms | 240 ms |
| Logical bytes/s at 400 GET/s | ~800 KiB/s | ~200 MiB/s |
| Highest Data node CPU | 40% | 90% |
| App GC pressure | Low | High |

**All figures are completely hypothetical**, not real Couchbase measurements. Since both size **and** skew changed simultaneously, you cannot blame hot keys alone. Run uniform-large and skewed-small cells as well.

### 44.1. Units

`KiB` = 1,024 bytes; `MiB` = 1,048,576 bytes; `Mbps` typically means megabits/second. Logical JSON payload differs from physical network wire bytes due to compression, TLS, and retries.

## 45. Hot-Endpoint SLOs Must Watch Tail Latency

If `GET /orders/{id}` has p50 = 12 ms yet p99 = 600 ms during a flash sale, tail users still suffer timeouts. Inspect p95/p99 segmented by body size, hot cohort, instance/node, cache hit/miss, Query plan, retries, and time window.

Never average per-node p99 values to produce a fleet p99. Use mergeable histograms/distributions.

## 46. Quick Diagnostic Matrix

| Symptom | Hypothesis | How to Verify |
| --- | --- | --- |
| Every key slow on one node | Disk/network/CPU health | Per-node metrics |
| Only a few keys very slow | Hot key / CAS contention | Hot cohort sampling |
| Only large documents slow | Bytes/mapping/GC | Size vs. latency histogram |
| Rising CAS mismatches | Many writers on one doc | Retry attempts, write rate |
| Fast KV, slow SQL++ | Query/Index plan | `EXPLAIN` and profiles |
| Fast SDK, slow HTTP | DTO/GC/other downstream | End-to-end trace |
| Read burst after cache TTL | Stampede | Hit/miss/concurrency metrics |
| GET count jumped post-split | N+1 pattern | Bounded fan-out |
| Double-counted increments | Retried increment | Event idempotency |
| Uneven shard distribution | Hash/input skew | Per-shard stats |
| Stale replica reads | Staleness | Consistency contract |
| Missing shard | Bad TTL/retention | Expiry metadata |
| Skew shifted after rebalance | Active placement moved | Cluster topology |

Do not treat a Query service bottleneck by raising KV timeouts, or fix mapping CPU by adding Index nodes.

## 47. Integration Tests After Document Splitting

Checks to cover:

1. Create summary/detail/event test documents with unique IDs.
2. Repository `findById` reads summaries from the exact bucket/scope/collection.
3. Detail API assembles data matching the response contract.
4. List API avoids fetching detail docs when unneeded.
5. Zero cross-tenant leaks across detail or event lookups.
6. JSON fields match `@Field` and converters.
7. CAS/`@Version` blocks lost updates.
8. Each document type honors its TTL/expiry policy.
9. Transactions/outbox preserve order+event invariants if required.
10. Missing details or expired events produce explicit outcomes rather than silent corruption.

Never treat a single HTTP 200 response as proof all consistency invariants hold.

## 48. Testing Counter Contention and Idempotency

~~~text
Arrange:
  Counter shards initialized to value=0
  50 events with stable IDs

Act:
  Run concurrent increments in the test cluster
  Inject controlled ambiguous timeouts
  Read all shard values

Assert:
  If contract requires exactly-once effect:
    sum == unique event ID count
    Deduplication mechanism verified
  If at-least-once:
    assert per corresponding contract
  No shards expired prematurely
  Retries remain visible in metrics
~~~

Atomic increments do **not** guarantee exactly-once effects across timeouts and retries. Tests must verify the idempotency layer, not merely SDK arithmetic.

### 48.1. Deterministic Hot CAS Test

Two writers read the same CAS `c1`; Writer A succeeds, so Writer B submitting `c1` must fail with mismatch. On retry, Writer B re-reads and re-validates business invariants. Avoid `Thread.sleep(5)` to manufacture races.

## 49. Testing Shard TTL and Late-Arriving Data

A thorough retention test:

- Create a shard with an explicit expiry/hard deadline.
- Increment multiple times using `preserveExpiry(true)`.
- Read expiry metadata before and after.
- Assert the deadline did not drift past policy.
- After expiry, verify missing-shard handling.
- Send late events across hour/day boundaries and check routing.
- Verify archivable data meets retention rules.

Never lump counters, sessions, and order histories under one TTL policy when lifecycles differ.

## 50. Rolling Out from One Hot Counter to Shards

Suggested rollout sequence:

1. **Baseline:** measure per-key write rate, p99, CAS/errors, and correctness.
2. **Design:** choose `N` shards, hashing/routing, retention, and summary reads.
3. **Test:** uniform/skew distribution, idempotency, read amplification, and TTL.
4. **Compatibility:** plan dual-writes/backfills if legacy totals must be preserved.
5. **Reconcile:** compare old vs. new totals during a controlled shadow window.
6. **Cutover:** switch read path behind a feature flag and rollback switch.
7. **Observe:** monitor write goodput, per-shard skew, and summary read p99.
8. **Decommission:** drop the old key only once dependencies cease and retention allows.

Dual-writing two documents **is not automatically atomic**; if logical updates must be counted once, design reconciliation and idempotency.

## 51. Practical Decision Matrix

| Problem | Optimization to Evaluate | Trade-Off |
| --- | --- | --- |
| Large JSON GET needing only `status` | `lookupIn`, split summary | Path schema, more docs |
| SQL++ list using `SELECT *` | Projection / covering index | Index footprint |
| Unbounded audit array | Event documents / time buckets | Querying, retention, atomicity |
| Hot counter | Atomic increment / shards | Idempotency, sum reads |
| Read-hot product | Cache / single-flight | Staleness, auth, memory |
| Write-hot order | Trim writes, CAS/backoff, split state | Business invariants |
| One overloaded Data node | Check placement, skew, node health | Capacity / rebalance |
| Noisy-neighbor tenant | Rate limits / resource isolation | Fairness, operations |
| Post-split fan-out | LIMIT/projection, concurrency cap | Error semantics |
| Heavy SQL++ report | Indexes, pre-aggregates, caching | Freshness |
| Hot inventory in transactions | Reservation / data-model redesign | Atomicity |
| Stale replica reads | Proper consistency API | Latency vs. availability |

There is no universal "speed-up button." Always start from the **measured bottleneck**.

## 52. Practice Scenario

An e-commerce application manages:

~~~text
commerce.sales.orders            # growing documents
commerce.sales.order_events      # audit records
commerce.metrics.counters        # daily totals
commerce.checkout.carts          # TTL
commerce.inventory.stock         # hot SKU
~~~

**Questions:**

1. The list API needs only `status`/`total`, while entities embed 500 items. Why is mapping a DTO after `findById` insufficient to shrink KV payloads?
2. When should you pick `lookupIn` vs. SQL++ projections?
3. Why does the `order::` prefix not place all orders into one vBucket?
4. One key receives 5,000 writes/s; will adding Data nodes automatically scale write capacity for that key?
5. Which metrics distinguish read-hot from CAS-hot workloads?
6. Why does `MutateInSpec.increment` curb lost updates without solving hot-counter load?
7. Design 32 shards for pageviews and explain the summary read cost.
8. Why does hashing by `userId` still skew if one user drives most traffic?
9. If an increment times out after the server already applied it, what risk does immediate retry create?
10. How does splitting order summaries from events alter atomicity?
11. Design fixed TTL deadlines for time-bucket shards.
12. A SQL++ report is slow despite a small body: which operators and metrics should you inspect?
13. Why do cache stampedes trigger hot-read bursts?
14. WebFlux reads 20 detail IDs: where should concurrency be bounded?
15. One tenant consumes 70% of Query CPU: how do you design isolation and measure fairness?
16. Why can `collectList()` on a large `Flux` still trigger OOM?
17. When should you keep a large document unified to protect invariants?
18. Per-node p99 is high while average cluster CPU is low—what should you investigate?
19. Design a four-cell benchmark separating payload size from key skew.
20. If sharding lowers write p99 while losing strong total snapshots, is it automatically a valid optimization?

**Guidance:** classify document size, key popularity, and node skew; select projections, sub-document ops, splitting, caching, sharding, or topology tuning; test CAS, TTL, idempotency, and authorization; and compare goodput, p99, bytes, and resource costs.

## 53. Production Checklist

- [ ] Measured document size distributions, not only averages.
- [ ] Tracked HTTP/SDK/Query p50/p95/p99 by workload and outcome.
- [ ] Measured goodput, errors/timeouts, CAS conflicts, and retry rates.
- [ ] Separated logical JSON, HTTP, and wire bytes.
- [ ] Distinguished large documents, hot keys, and cluster/node skew in diagnosis.
- [ ] Verified exact bucket/scope/collection and document IDs.
- [ ] Never assumed shared key prefixes map to the same vBucket.
- [ ] Never assumed adding nodes solves single-key write bottlenecks.
- [ ] Excluded document IDs, user IDs, and PII from high-cardinality metric tags.
- [ ] Monitored per-node Data metrics and Query/Index resources.
- [ ] Avoided loading full entities when endpoints only need a few fields without reason.
- [ ] Tested `lookupIn` paths/types and benchmarked against GET.
- [ ] Preserved CAS, TTL, and validation in `mutateIn` per business contract.
- [ ] Verified raw SDK patches do not break Spring Data `@Field`/converters/`@Version`.
- [ ] Evaluated unbounded arrays/audit events for splitting and retention.
- [ ] Measured N+1 fan-outs and full request graphs after document splitting.
- [ ] Added transactions or outboxes where splits broke atomic invariants.
- [ ] Defined explicit retry/idempotency rules for counter increments.
- [ ] Measured shard hash distributions rather than guessing uniformity.
- [ ] Defined freshness/snapshot contracts for counter aggregations.
- [ ] Established migration and late-event policies for shard/time-bucket resizing.
- [ ] Governed cache hit/miss, stampedes, TTL/invalidation, and authorization.
- [ ] Ensured session/OTP caches never outlive deadlines or revocations.
- [ ] Enforced fairness and resource controls for noisy tenants.
- [ ] Verified SQL++ with `EXPLAIN`, aligned indexes, and narrow projections.
- [ ] Bounded reactive concurrency per request and fleet-wide.
- [ ] Avoided blocking WebFlux event loops or materializing unbounded streams.
- [ ] Matched durability/replica settings to the failure model.
- [ ] Tested TTL/`maxTTL`/expiry metadata after mutations and migrations.
- [ ] Verified load-driver capacity and arrival models against coordinated omission.
- [ ] Benchmarked size × skew × read/write matrix across multiple load steps.
- [ ] Included uniform-large and skewed-small cells to isolate variables.
- [ ] Ran rebalance/failover tests safely in isolated environments.
- [ ] Prepared reconciliation and rollback for migration/sharding rollouts.
- [ ] Never dropped tenant checks, CAS, or transactions just to optimize latency.
- [ ] Based conclusions on correctness + p99 + goodput + resource usage.

## 54. Summary

A **Spring Data Couchbase** system can slow down because **documents are overly wide**, **specific keys take extreme read/write rates**, or **traffic skews onto a subset of vBuckets and nodes**. All three issues can coexist, yet each requires targeted diagnosis and remedies.

For large documents, inspect full-entity mapping and adopt `lookupIn`, SQL++ projections, or bounded summary/detail/event documents where appropriate. For hot writes, inspect CAS conflicts, retries, `mutateIn`, atomic counters, sharding, and time buckets; for read-hot keys, evaluate caching and single-flight only where freshness allows. When node load skews, inspect key popularity, placement, noisy neighbors, and node health before simply adding nodes.

**Credible optimizations must be proven with p50/p95/p99, goodput, bytes, GC, per-node metrics, CAS conflicts, and correctness tests.** Never sacrifice tenant authorization, TTL, durability, or transactions for prettier numbers. The goal is cutting wasted work and distributing load sensibly **while keeping every business contract intact**.
