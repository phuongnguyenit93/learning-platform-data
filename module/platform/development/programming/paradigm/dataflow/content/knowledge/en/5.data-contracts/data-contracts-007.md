# Attaching Keys, Labels, and Provenance Information to Records

## 1. Why Does a Dataflow Record Need More Than a Payload?

In **Dataflow Programming**, a node receives data once its dependencies are satisfied; the node's output in turn becomes the input to other nodes. A program is typically described as a processing graph, yet a record containing only business data is not enough to operate the graph properly: join nodes need to know **which entity a record belongs to**, schedulers need to know **which worker should process it**, and monitoring and recovery systems need to know **where the record came from**.

Suppose there are two asynchronous streams:

```text
Price(order=O-101, amount=120000)  ──┐
                                    ├──> CalculateQuote
Stock(order=O-101, available=3)  ─────┘
```

Under normal conditions, computing a quote is straightforward. But when thousands of orders are in flight, data arrives out of order, users resend requests, or a worker restarts, harder questions arise:

- How does `CalculateQuote` match `Price` and `Stock` for the exact same order?
- How do we tell two messages apart as a redelivery versus two distinct business changes?
- Which messages must go to the same partition to preserve processing order?
- Can we trace a wrong quote back to the input records and rule version that produced it?
- Which metadata fields may be emitted to metrics, logs, or external systems?

This lesson belongs to the **Data and Contracts** chapter of the `DATAFLOW_PROGRAMMING` module. The goal is to design a *record envelope* carrying keys, labels, and provenance consistently—from finite `CompletableFuture` pipelines to Reactive Streams and distributed systems.

After this lesson, you should be able to identify the right key kinds; attach and propagate metadata through `map`, `filter`, `fan-out`, `join`, and `aggregate`; assess impacts on backpressure, partitioning, retries, and tracing; and recognize limits that cannot be solved by metadata alone.

## 2. Record Model: Payload and Metadata

A common structure separates business values from operational and data-contract information:

```text
Record
├── payload                 Business content
└── metadata
    ├── identity            Which record/event is this?
    ├── correlation         Which flow or entity does it belong to?
    ├── routing             Which partition/branch handles it?
    ├── labels              Classification, filtering, routing, policy
    ├── origin              Who produced it, from which source and position?
    ├── lineage             Which records contributed to creating it?
    ├── schema              Data contract version
    └── time                Event time, ingestion time, processing time
```

An illustrative JSON example (this is an **application-designed contract**, not a mandatory format of dataflow):

```json
{
  "metadata": {
    "eventId": "evt-9a3",
    "correlationId": "req-f84",
    "businessKey": "tenant-a/order/O-101",
    "partitionKey": "tenant-a/order/O-101",
    "schemaVersion": "order-placed.v2",
    "labels": {
      "tenant": "tenant-a",
      "region": "apac",
      "classification": "internal",
      "eventType": "order.placed"
    },
    "origin": {
      "system": "order-api",
      "stream": "orders",
      "partition": 2,
      "offset": 481
    },
    "eventTime": "2026-12-06T08:15:00Z",
    "ingestedAt": "2026-12-06T08:15:01Z",
    "parentEventIds": []
  },
  "payload": {
    "orderId": "O-101",
    "sku": "SKU-7",
    "quantity": 2
  }
}
```

Do not treat every field in the example as mandatory for every pipeline. For a purely in-memory pipeline, broker `partition` and `offset` may not exist; for a direct event source, source position might be a filename and line number. **Never fabricate offsets or timestamps to fill missing metadata.** The contract must specify which fields are required, which are optional, and who has authority to assign them.

## 3. Distinguishing Key Types

In practice, many dataflow bugs stem from using a single value to represent different meanings.

| Field | Question answered | Scope of uniqueness / stability | Example |
|---|---|---|---|
| `eventId` / `recordId` | Which logical record is this? | Unique within the published scope; stable when redelivering the same record | `evt-9a3` |
| `businessKey` | Which business entity is this record about? | Stable per entity within a namespace; many events can share it | `tenant-a/order/O-101` |
| `correlationId` | Which steps belong to the same request/workflow? | Shared across steps of one processing flow | `req-f84` |
| `joinKey` | Which elements may be joined together? | Same normalization rules across all inputs to the join | `tenant-a/order/O-101` |
| `partitionKey` | Which partition should the record be routed to? | Must be stable across the scope requiring ordering | `tenant-a/order/O-101` |
| `idempotencyKey` | Which side-effecting operation must not repeat unintentionally? | Stable for the same logical operation and applicable version | `persist-quote:evt-9a3:v1` |
| `traceId` | Which observability spans belong to the same trace? | Typically propagated across calls in one trace | `7df0...` |
| `attemptId` | Which execution attempt is this? | **Changes** per retry attempt | `try-02` |

### 3.1. One Order Has Multiple Events

Suppose order `O-101` transitions through states:

```text
evt-101 : OrderPlaced      businessKey = tenant-a/order/O-101
evt-102 : OrderPaid        businessKey = tenant-a/order/O-101
evt-103 : OrderCancelled   businessKey = tenant-a/order/O-101
```

Three events belong to **one entity** yet have **three distinct event identifiers**. If you deduplicate using only `orderId`, you can accidentally drop valid payment or cancellation events.

Conversely, when a broker redelivers `evt-102` because a consumer crashed before acknowledging, `eventId` can remain `evt-102`. The system uses it to detect redelivery of the same message, while whether to reprocess still depends on transaction scope and commit status.

**Rule:** a business key identifies an entity; `eventId` identifies a logical event; `attemptId` identifies an execution attempt. They are not interchangeable.

### 3.2. When Does a Join Key Need Additional Dimensions?

`joinKey = orderId` works only if `orderId` is globally unique and both sides refer to a compatible version. In multi-tenant systems or with repeated updates, use a namespaced or composite key:

```text
joinKey = (tenantId, orderId, priceRevision)
```

For example, `Price(order=O-101, revision=4)` must not join with `Stock(order=O-101, revision=3)` if the contract requires the same data snapshot. However, not every inventory and pricing system shares a synchronized revision counter; without shared versioning, design combination rules using an appropriate *business cut-off time*, snapshot ID, or time window. Simply adding a `revision` field does not create consistency on its own.

### 3.3. Partition Keys and Ordering Boundaries

Partitioning by `orderId` generally routes events for the same order to the same partition:

```mermaid
flowchart LR
    A[Orders] --> B[Compute partitionKey]
    B --> C{Hash/partitioner}
    C --> P0[Partition 0]
    C --> P1[Partition 1]
    C --> P2[Partition 2]
    P0 --> W0[Worker 0]
    P1 --> W1[Worker 1]
    P2 --> W2[Worker 2]
```

There are three important limitations:

1. **Same key does not imply global system-wide ordering.** Ordering is typically guaranteed only within a partition, provided producer, broker, and consumer adhere to the specific contract.
2. **Changing partition count or partitioning algorithm can remap keys.** Preserving order while scaling requires planning rebalances, handoffs, and keyed state.
3. **Hot keys cause load skew.** If all transactions of a major customer land on one partition, one worker can saturate while others sit idle.

The key used for `join` and the key used for `partition` **can coincide**, though they do not have to. Choose each based on correlation requirements and parallelism needs, rather than reusing one just because field names match.

### 3.4. Key Normalization Is Part of the Contract

For instance, are `" O-101 "`, `"o-101"`, and `"O-101"` the same order? That depends on business rules. If order IDs are case-insensitive, normalization might be:

```text
normalizeOrderId(raw) = uppercase(trim(raw))
businessKey = tenantId + "/order/" + normalizeOrderId(rawOrderId)
```

But if identifiers are case-sensitive, uppercasing causes **collisions**. Agree on encoding, whitespace, Unicode normalization, delimiters, and namespace rules across both producer and consumer. Implicitly normalizing a key differently can conflate distinct entities.

Also avoid putting raw emails, phone numbers, or sensitive identifiers directly into partition keys, URLs, or metric labels. If derived values are needed, specify the mapping/hashing scheme and protection model; a plain hash of a predictable email **is not anonymization**.

## 4. Labels Are a Classification Contract, Not a Dumping Ground

**Labels** (*labels/tags/attributes*) are key–value metadata enabling processors to route, filter, enforce policy, and classify records without parsing the entire payload.

Example:

```json
{
  "labels": {
    "eventType": "order.placed",
    "region": "apac",
    "channel": "mobile",
    "classification": "internal"
  }
}
```

| Label group | Purpose | Example | Key rule |
|---|---|---|---|
| Business | Group workflows and event types | `eventType=order.placed` | Use a contract-defined value set |
| Routing | Select branch/worker/destination | `region=apac` | Do not blindly trust labels from untrusted sources |
| Policy | Control access, retention, export | `classification=restricted` | Only authorized components may set or downgrade |
| Operational | Record environment or deployment track | `pipelineVersion=v3` | Do not mix transient info into record identity |
| Source type | Distinguish producer classes | `sourceType=webhook` | Verify against an authenticated source |

### 4.1. How Do Labels Differ from Payloads?

- **Payload** is the business data being computed on: `sku`, `quantity`, `price`.
- **Labels** assist selection and rule application: `region`, `eventType`, `classification`.
- **Keys** define identity, correlation, or partitioning.
- **Provenance** records origin and transformation history.

The same attribute can appear in multiple places for different needs, provided there is a **single source of truth** and clear synchronization rules. If `payload.orderId` disagrees with `metadata.businessKey`, reject or quarantine the record instead of guessing which one is right.

### 4.2. Avoid High-Cardinality Labels

Record-level labels are not identical to metrics-system labels. An `eventId` label fits well inside an envelope for tracing, yet using it as a Prometheus label per record explodes time-series counts and can overwhelm memory/TSDB.

| Field | Suitable as metric label? | Reason |
|---|---|---|
| `eventType` (bounded enum) | Usually yes, if value set is controlled | Predictable cardinality |
| `region` / `stage` | Usually yes | Useful for operational grouping |
| `orderId` | Usually **no** | Nearly unique per order |
| `eventId` / `traceId` | **No** as general metric labels | Distinct values grow with event volume |
| `customerEmail` | **No** | Sensitive and high cardinality |

Put `eventId` and `traceId` into **access-controlled logs/traces**, and keep metric labels low-cardinality. To link metrics with traces, use exemplars or dedicated trace links supported by your tooling.

### 4.3. Policy Labels Must Be Governed by Trusted Rules

An external record claiming `classification=public` must not force the pipeline to downgrade data protection. Classification levels must be established by trusted sources or contract validation, and when combining data, outputs should normally retain the **highest required protection level** per policy.

For instance, joining `Price(classification=internal)` with `CustomerProfile(classification=restricted)` yields an output containing data from both sources. If the output naively inherits `internal`, exposure risk rises. Label combination rules must be defined explicitly rather than calling `putAll()` and letting whichever label arrives later overwrite the other.

## 5. Provenance and Lineage

These two concepts are related but distinct:

- **Provenance/origin:** who fetched or created the record, from which source/path/partition/offset, and at what time.
- **Lineage:** which input records, transformation steps, code versions, or rules produced an output record.

Example:

```mermaid
flowchart LR
    O["Order event<br/>evt-order-9"] --> J["Join & Calculate<br/>quote-calculator v2"]
    P["Price snapshot<br/>evt-price-7"] --> J
    S["Stock snapshot<br/>evt-stock-5"] --> J
    J --> Q["Quote event<br/>evt-quote-1"]
    Q --> W["Persist quote"]
```

Record `evt-quote-1` might carry:

```json
{
  "eventId": "evt-quote-1",
  "parentEventIds": ["evt-order-9", "evt-price-7", "evt-stock-5"],
  "producer": "quote-calculator",
  "producerVersion": "2.0",
  "schemaVersion": "quote-calculated.v1",
  "origin": {
    "system": "quote-service",
    "stream": "quote-results",
    "partition": 0,
    "offset": 912
  }
}
```

This data helps answer which quotes were affected by stale prices, why a batch broke, or which records need recomputation after a bug fix. However, it is **system-provided metadata**. Without verification, write controls, digital signatures, or tamper-evident storage, provenance **does not automatically constitute tamper-proof evidence**.

### 5.1. Distinguishing Three Kinds of Time

| Field | Content | Authoritative source |
|---|---|---|
| `eventTime` | When the business event happened or was recorded at the source | Producer/source system; subject to clock skew |
| `ingestedAt` | When the pipeline/broker received the record | Receiving system |
| `processedAt` | When a processing stage handled or completed it | Processing worker/stage |

For example, an offline device records an event at 08:00, uploads it at 09:30, and the pipeline computes it at 09:31. These three timestamps differ. When designing streaming windows and late-event handling, use the time type **matching business semantics**; never silently substitute `processedAt` for `eventTime`.

**Note:** `eventTime` supplied by devices may be missing or untrustworthy; validate skew bounds, timezones, invalid values, and late-arrival policies. Prefer UTC timestamps with explicit timezone offsets, such as ISO 8601.

### 5.2. Source and Source Position Are Scoped Attributes

| Source | Suggested position fields | Notes |
|---|---|---|
| Kafka or log broker | `topic`, `partition`, `offset` | Offset has meaning only within a specific partition and log history |
| File or object storage | URI/bucket, version/etag, line or byte range | Path alone can point to overwritten content without a version |
| HTTP request | Request ID, endpoint, receive timestamp | Request ID does not prove the body was durably persisted |
| Database CDC | Table name, transaction/LSN/connector offset | Rely only on ordering guaranteed by source/connector |
| Internal compute task | Stage, software version, input event IDs | Do not fabricate broker offsets before publishing |

An offset is not a global `eventId`. Two topics can both have offset 481; even two partitions of the same topic reuse offset numbers. For source deduplication, use a namespaced tuple such as `(cluster, topic, partition, offset)`, ensuring components come from trusted sources.

### 5.3. Selective Metadata Propagation

As a record moves through stages, classify fields into:

1. **Preserve when transformation keeps meaning:** `correlationId`, business namespace, still-valid policy labels.
2. **Generate fresh for new records:** output `eventId`, output `schemaVersion`, producer/stage details.
3. **Update relationships:** `parentEventIds` listing direct input IDs; full `lineage` can be stored externally if chains grow large.
4. **Attach at the authoritative system:** `partition` and `offset` after the broker actually persists; `processedAt` at the corresponding stage.
5. **Drop or transform:** labels no longer accurate for the output, sensitive fields, intermediate metadata that must not leak externally.

Do not blindly copy every input label to the output: a `sourceFormat=csv` label no longer accurately describes a normalized `QuoteCalculated` record. Keep CSV origin inside provenance while labels reflect the **current** state of the output.

## 6. Metadata Rules Across Graph Transformations

| Operation | ID/key | Labels | Provenance/lineage |
|---|---|---|---|
| `map` 1→1 | Usually preserves business key; output event ID per new contract | Keep still-valid labels, update output type | Record input event ID as parent |
| `filter` 1→0/1 | Dropped records emit no output | Do not turn filter drops into completion signals | Record rejection reason in audit/dead-letter if needed |
| `fan-out` | Branches may reference same input ID or mint branch child IDs | Each branch gets only permitted labels | Retain link to source record |
| `join` N→1 | Check `joinKey` across all inputs; mint output event ID | Combine labels via consistent policy | List all direct parent IDs |
| `aggregate` N→1 | Output key typically combines group and window | Labels describe the group; avoid conflicting labels | Store aggregate lineage or reference a manifest |
| `split/flatMap` 1→N | Separate child event IDs if each part is a new logical record | Each child gets appropriate metadata | Each child points back to parent |
| `retry` | Preserve logical event ID/idempotency key per policy | Do not alter classification or origin | Record separate attempt; do not treat retry as a new source event |
| `repartition` | Preserve business key, change partitioning strategy if needed | Do not arbitrarily alter business labels | May record repartition stage in lineage/trace |

### 6.1. Fan-In: Joins Must Validate Keys and Label Policies

Suppose pricing and inventory branches process `O-101`:

```text
Price : (businessKey=tenant-a/order/O-101, eventId=P-7)
Stock : (businessKey=tenant-a/order/O-101, eventId=S-5)
                   |
                   v
Join validates matching businessKey
                   |
                   v
Quote : (businessKey=tenant-a/order/O-101,
         eventId=Q-9,
         parents=[P-7, S-5])
```

If `Price` for `tenant-a` meets `Stock` for `tenant-b`, that cannot be fixed by picking metadata from one side. **It is a data contract error**, and the record must be rejected or quarantined. For `classification` labels, apply an explicit merge policy—for instance, keeping the highest sensitivity level among combined inputs.

### 6.2. Aggregates and Lineage Can Grow Huge

A daily revenue aggregate may summarize millions of events. Never stuff millions of `parentEventIds` into a single output record. Instead, use:

- A **manifest** storing batch IDs or input sets in dedicated storage.
- Checkpoint/window IDs, partition ranges, and input snapshot versions.
- An input-set fingerprint/digest **paired with lookup sources for verification**, when needed.

Note that a digest alone cannot reconstruct inputs; retain lookup paths or source retention policies. Replayability depends on keeping both source data and corresponding code/rules available.

## 7. Concrete Contract Design for `OrderPlaced`

For a record traversing `order-api → pricing → inventory → quote-service`, a concise contract might specify:

| Field | Required? | Assigned by | Rule |
|---|---|---|---|
| `eventId` | Yes | Event producer | Unchanged across redeliveries of same message; unique in namespace |
| `businessKey` | Yes | Trusted producer/validator | Format `tenantId/order/normalizedOrderId` |
| `correlationId` | Yes for traced request flows | API gateway or workflow entry point | Preserved across related branches |
| `schemaVersion` | Yes | Producer and schema registry/release process | Parser must identify version |
| `labels.eventType` | Yes | Producer | Must belong to accepted value list |
| `labels.classification` | Yes | Classification policy | Never downgraded by labels from untrusted sources |
| `origin.system` | Yes | Adapter/ingest layer | Records authenticated source system |
| `origin.position` | Source-dependent | Corresponding broker/connector | Populated only when a real position exists |
| `eventTime` | Contract-dependent | Business source | UTC, with missing/clock-skew rules |
| `parentEventIds` | May be empty | Output-producing stage | Never invent non-existent parents |

**Invariants checked at ingest:**

- `payload.orderId` must match `businessKey` per the published canonicalization rule.
- `eventId` and `schemaVersion` must be non-blank.
- Classification label must be in the allowed set; external producers cannot grant export permissions solely via self-declared labels.
- `eventTime` is valid; if missing, preserve absent state rather than silently replacing with processing time.
- `origin.partition` / `origin.offset` must not be populated before the source/broker confirms them.
- Extension fields must use namespaces or versioning rules to avoid name collisions.

## 8. Java 17 Example: Propagating Keys, Labels, and Lineage Across Two Async Branches

The example below uses only the JDK. It shows a finite pipeline for **one quote request**, using `CompletableFuture` to fetch price and stock concurrently. Each value travels inside an `Envelope<T>` holding immutable metadata; the `join` node verifies keys from both branches and constructs a new record with parent IDs.

Pricing and stock lookups are simulated so learners can observe the contract; the code connects to no broker and **does not claim** outputs are durably persisted.

```java
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MetadataDataflowDemo {
    record Origin(String system, String channel, String position) {}

    record Envelope<T>(
        String eventId,
        String correlationId,
        String businessKey,
        String schemaVersion,
        Instant producedAt,
        Map<String, String> labels,
        Origin origin,
        List<String> parentEventIds,
        T payload
    ) {
        Envelope {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(correlationId);
            Objects.requireNonNull(businessKey);
            Objects.requireNonNull(schemaVersion);
            Objects.requireNonNull(producedAt);
            Objects.requireNonNull(origin);
            Objects.requireNonNull(payload);
            labels = Map.copyOf(labels);
            parentEventIds = List.copyOf(parentEventIds);
            if (eventId.isBlank() || businessKey.isBlank()) {
                throw new IllegalArgumentException("Missing record identity");
            }
        }
    }

    record OrderPlaced(String orderId, String sku, int quantity) {}
    record Price(long unitPrice) {}
    record Stock(int available) {}
    record Quote(String orderId, long total) {}

    // This rule is ONLY valid if orderId is case-insensitive.
    static String businessKey(String tenantId, String orderId) {
        String canonicalOrder = orderId.trim().toUpperCase(Locale.ROOT);
        return tenantId + "/order/" + canonicalOrder;
    }

    // Branch data created at a simulated stage with its own origin.
    static <T> Envelope<T> branch(
        Envelope<OrderPlaced> order,
        String stage, String schema, T payload
    ) {
        return new Envelope<>(
            stage + ":" + order.eventId(), // Stable for same input/stage.
            order.correlationId(),
            order.businessKey(),
            schema,
            Instant.now(),
            order.labels(),               // Demo: all labels remain valid.
            new Origin(stage, "direct-lookup", "no-broker-offset"),
            List.of(order.eventId()),
            payload
        );
    }

    static Envelope<Quote> join(
        Envelope<OrderPlaced> order,
        Envelope<Price> price,
        Envelope<Stock> stock
    ) {
        String key = order.businessKey();
        if (!key.equals(price.businessKey())
                || !key.equals(stock.businessKey())) {
            throw new IllegalArgumentException("Mismatched join keys");
        }
        if (order.payload().quantity() <= 0
                || stock.payload().available() < order.payload().quantity()) {
            throw new IllegalStateException("Invalid quantity or stock");
        }

        long total = Math.multiplyExact(
            price.payload().unitPrice(), order.payload().quantity());

        return new Envelope<>(
            "quote:v1:" + order.eventId(),
            order.correlationId(),
            key,
            "quote-calculated.v1",
            Instant.now(),
            Map.of(
                "eventType", "quote.calculated",
                "tenant", order.labels().get("tenant"),
                "classification", "internal"
            ),
            new Origin("quote-service", "in-memory", "not-published"),
            List.of(order.eventId(), price.eventId(), stock.eventId()),
            new Quote(order.payload().orderId(), total)
        );
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Envelope<OrderPlaced> order = new Envelope<>(
                "evt-order-101",
                "req-88",
                businessKey("tenant-a", "O-101"),
                "order-placed.v1",
                Instant.parse("2026-12-06T08:15:00Z"),
                Map.of(
                    "eventType", "order.placed",
                    "tenant", "tenant-a",
                    "classification", "internal"
                ),
                new Origin("order-api", "orders", "partition-2/offset-481"),
                List.of(),
                new OrderPlaced("O-101", "SKU-7", 2)
            );

            CompletableFuture<Envelope<Price>> price =
                CompletableFuture.supplyAsync(
                    () -> branch(order, "pricing", "price.v1",
                                 new Price(120_000L)), pool);

            CompletableFuture<Envelope<Stock>> stock =
                CompletableFuture.supplyAsync(
                    () -> branch(order, "inventory", "stock.v1",
                                 new Stock(5)), pool);

            Envelope<Quote> result = price
                .thenCombine(stock, (p, s) -> join(order, p, s))
                .join();

            System.out.println(result.payload());
            System.out.println("key=" + result.businessKey());
            System.out.println("parents=" + result.parentEventIds());
            // Quote[orderId=O-101, total=240000]
            // key=tenant-a/order/O-101
            // parents=[evt-order-101, pricing:evt-order-101,
            //          inventory:evt-order-101]
        } finally {
            pool.shutdown();
        }
    }
}
```

Save as `MetadataDataflowDemo.java`; compile with `javac MetadataDataflowDemo.java` and run `java MetadataDataflowDemo` on Java 17 or later.

### 8.1. Key Aspects to Analyze from the Example

**Immutability:** `Envelope`'s constructor uses `Map.copyOf` and `List.copyOf` to prevent structural edits to labels or parent lists via references. When `payload` is a `record` containing only primitives/Strings as here, sharing is relatively safe. If a payload contains lists, arrays, or mutable objects, deep copy or define ownership rules accordingly; `Map.copyOf` does not deep-copy nested objects.

**Output event identity:** `quote:v1:evt-order-101` is deterministic from input and rule version, so retried inputs produce the same output ID. This convention holds only when one input yields one quote under that rule; domains allowing multiple quotes or updates per order need additional version/identity fields. In production, idempotency must also be enforced by storage/transactions; generating identical IDs **is not enough by itself to prevent duplicate writes**.

**Origin details:** `no-broker-offset` or `not-published` explicitly marks the absence of a broker offset. Only after actual publishing can an adapter fill in the real broker position in transport metadata or audit records; never treat placeholder strings as commit proof.

**Labels:** the example carries labels across branches and builds output labels with a simple policy solely to illustrate the API. Real systems must verify label authority, take the highest protection level on joins, and validate `eventType`, `region`, and `classification` on outputs.

**Correlation:** both `Future`s share `businessKey` and `correlationId`. `join` rejects mismatched keys, and `parentEventIds` documents the three records producing the quote. Joining across **a multi-order stream** requires keyed buffers and timeout/window policies; this example joins two `Future`s of a single request and does not replace a full stream join.

### 8.2. Extensions to Practice on the Java Example

1. Change `stock.businessKey` to another order's key and confirm `join` throws an error without producing a quote.
2. Add `region=apac` to the source record and write a filter specifying which labels may propagate to the output.
3. Change stock's `classification` label to `restricted` and implement a protection-level merge function; verify the result is never downgraded to `internal`.
4. Simulate a retry attempt with the same `eventId` and a new `attemptId` in logs/traces; verify the output ID stays stable under the example's convention.
5. Add a `persistQuote` step with a uniqueness constraint on the idempotency key in simulated storage; call it twice and verify only one business result commits.

## 9. Metadata in Reactive Streams and Distributed Processing

In Reactive Streams, envelopes flow across `onNext` notifications. Each notification can trigger one or more operators; records carry **per-element** metadata, whereas `onError` and `onComplete` are subscription lifecycle signals, not business records.

```text
Publisher<Envelope<OrderPlaced>>
           |
           | onNext(record with eventId + key + labels + origin)
           v
       validate / map
           |
           v
       keyBy(businessKey) --> bounded parallel processing
           |
           v
       join / enrich
           |
           v
Subscriber<Envelope<Quote>>
```

A subscriber uses `request(n)` to signal demand; however, attaching keys or labels does not create backpressure on its own. If the producer outpaces the consumer, records waiting to join can accumulate; concurrency/buffer bounds, missing-branch handling, and state expiration rules are needed.

### 9.1. Metadata Crossing a Message Broker

Distributed systems typically have three places carrying information:

- **Application payload or envelope:** business identity, correlation, labels, and lineage understood by processors.
- **Message headers:** transport details or fast-access fields; dependent on broker and serializer.
- **Broker-assigned metadata:** topic/partition/offset and broker receive timestamp if available; meaningful only once confirmed by the broker per its API.

Do not assume message headers are a trusted channel for all classification labels. Headers can be set by clients, dropped when bridging brokers, or altered across frameworks. Fields affecting access control or correctness must be validated at trust boundaries.

### 9.2. What Does It Mean When a Record Arrives Twice?

| Scenario | `eventId` | `attemptId` | Recommended handling |
|---|---|---|---|
| Broker redelivers same message | Unchanged | New | Dedup/idempotency per commit state |
| Two distinct business updates for same order | Different | Separate per attempt | Do not drop new event merely because `businessKey` matches |
| Replay same source to rebuild state | Original ID kept if contract allows | Different attempt/replay-run | Clarify rebuild mode, side effects, and checkpoints |
| One input splits into two distinct child records | Distinct child IDs | Per child | Both lineages point back to parent |
| Schema/logic changes and outputs are recomputed | Depends on identity and version rules | New attempt | Version results; avoid uncontrolled history overwrites |

If a broker provides *at-least-once* delivery, attaching IDs helps **detect** duplicates; preventing duplicate side effects still requires transactions, unique constraints, idempotent sinks, or equivalent mechanisms. Metadata cannot replace commit boundaries.

## 10. Trustworthiness and Protecting Provenance Data

Provenance often exposes resource paths, service names, user IDs, sensitive content, or business relationships. Consequently, greater traceability brings data governance obligations:

| Risk | Example | Mitigation |
|---|---|---|
| Identity leakage | Email inside `partitionKey` or metric labels | Use internal keys, restrict visibility, tokenize appropriately |
| Source spoofing | Client sends `origin.system=trusted-admin` | Only trusted adapters set origin; authenticate at ingest |
| Metadata bloat | Accumulating all `parentEventIds` across every join | Bound size; reference manifests/lineage stores |
| Wrong outcome from label conflict | `restricted` overwritten by `public` | Hierarchical and authorized merge policies |
| Unreplayable history | Source file modified or deleted | Versioning/retention/checkpoints; store durable references |
| Confusing hashes/IDs with secrets | Publicly exposing SHA-256(email) | Never treat hashes of predictable values as anonymization |
| Undetected metadata tampering | Offset/parents altered after processing | Immutable records, write controls, auditing; digital signatures if genuinely needed |

Define provenance **retention**: retain long enough for investigation or required replay, without storing sensitive data indefinitely. When metadata crosses organizational boundaries, consider stripping internal `sourceUri`, user IDs, and unnecessary infrastructure details.

## 11. Testing Key, Label, and Provenance Contracts

Tests should target invariants and failure cases, not just happy paths:

| Scenario | Input | Invariant to prove |
|---|---|---|
| Blank identity | `eventId=""` | Rejected at ingress/constructor |
| Cross-namespace keys | `tenant-a/order/O-1` meets `tenant-b/order/O-1` | No join output produced |
| Key normalization | `" O-101 "` and `"o-101"` | Match when contract defines case-insensitivity |
| Collision from bad normalization | Two distinct IDs mapped to same string | Risk caught before rolling out policy |
| Out-of-order arrival | `Stock(O-2)` arrives before `Price(O-1)` | Join pairs only matching keys |
| Duplicate delivery | Same `eventId` consumed twice | Business side effect committed at most once |
| Two valid updates | Same `businessKey`, distinct `eventId` | Second update not dropped by overly broad dedup |
| Conflicting labels | `internal` + `restricted` | Output policy level is not downgraded |
| Parent lineage | Result built from three inputs | Output lists exactly those three direct parents |
| Source without position | HTTP request lacking broker offset | No fake offset fabricated |
| Asymmetric load on join | One side fast, other slow | Bounded pending state and timeout policy |
| Metric cardinality | Many unique `eventId`s | Event IDs are not pushed into metric labels |

For streaming workloads, also test **reordering**, **late events**, **window expiry**, **partition rebalance**, **worker restart**, and **retry after successful write prior to acknowledgment**. Every test should explicitly state the *scope of guarantee*: per message, per business key, per partition, or whole workflow.

### 11.1. Observability Metrics to Keep Separate

- `records_received_total{eventType,region}`: counts across cardinality-controlled labels.
- `records_rejected_total{reason,stage}`: catches contract violations.
- `join_pending_records` and `join_wait_seconds`: measures join pressure and wait times.
- `duplicate_events_total{stage}`: tracks detected redeliveries.
- `lineage_lookup_failures_total{stage}`: flags unreachable provenance/parent references.
- `pipeline_attempts_total{stage,outcome}`: observes retries, successes, and failures.

These are **suggested metric names**, not metrics automatically provided by `CompletableFuture` or Reactive Streams. Keep `orderId`, `eventId`, and `traceId` in access-controlled logs/tracing, not in general metric label sets.

## 12. Capstone Exercise: Designing Provenance for Quotes

Implement a pipeline that receives `OrderPlaced`, fetches `Price` and `Stock`, produces `QuoteCalculated`, persists the result, and emits the event. Every record must follow the envelope contract defined in Section 7.

**Expected deliverables:**

1. A dataflow diagram with `fan-out` from `OrderPlaced` into two branches and `fan-in` at the quote node.
2. A contract table defining `eventId`, `businessKey`, `correlationId`, `partitionKey`, `classification` label, timestamps, and `parentEventIds`.
3. A test suite covering tenant mismatch, version mismatch, duplicate messages, missing branches, label mismatch, and retries after persistence.
4. A backward trace from `QuoteCalculated` to the three source records and stage versions that produced the output.
5. A metadata protection policy stating which fields may enter logs, metrics, broker headers, lineage storage, and client-facing APIs.

**Completion criteria:** every output record has clear identity, accurately identifies the inputs that created it, never joins across tenants, never drops valid updates via mistaken deduplication, never arbitrarily downgrades label protection, and never causes unbounded backlog/provenance growth as the system scales.

## 13. Self-Assessment Questions

1. Are two messages with the same `orderId` but different `eventId` guaranteed to be duplicates?
2. Should a message redelivered by a broker change its `eventId` and `correlationId`?
3. Must `partitionKey` always equal `joinKey`? What determines this?
4. Why is an `eventId` fine in tracing yet dangerous in a Prometheus label?
5. How should a `join` of two records with different sensitivity levels assign the output label?
6. When processing from files, which fields are needed to locate the exact content version again?
7. Does attaching `parentEventIds` to outputs guarantee source data remains available for replay?
8. Can `processedAt` replace `eventTime` in event-time windows without changing calculation semantics?
9. What is the difference between a stable ID for retries and a new attempt ID?
10. Why is a valid business key still insufficient to prove an exactly-once side effect?

**Guidance:** (1) No, they may be two distinct events for the same entity; (2) usually keep the logical message's IDs and change attempt metadata; (3) no, it depends on correlation model and partitioning needs; (4) because of very high cardinality; (5) follow a protection policy at least as strict as the most sensitive input; (6) path + version/etag/hash + record position if needed; (7) no, it also depends on retention and source lookup availability; (8) no, those two timestamps can differ; (9) retrying the same logical work creates a new execution attempt; (10) requires combining idempotency with actual commit/transaction boundaries.

**Core mindset to retain:** keys identify the **right record/branch**, labels govern **classification and handling**, and provenance tells you **where a record came from and how it was produced**. These three metadata groups must work together with immutability contracts, assignment authority, propagation rules across every operator, and suitable storage/recovery mechanisms. Only then can a dataflow graph join streams, schedule, parallelize, apply backpressure, and run distributedly while keeping every result traceable.
