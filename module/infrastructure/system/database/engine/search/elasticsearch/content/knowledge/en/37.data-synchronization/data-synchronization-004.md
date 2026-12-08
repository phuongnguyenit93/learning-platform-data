# Designing Stable Document IDs and Handling Duplicate Events

When synchronizing data from a database, message broker, or another service into Elasticsearch, the same change may be delivered multiple times. Consumers can resend after timeouts, brokers can redeliver unacknowledged messages, or a process can crash right after Elasticsearch succeeds but before the consumer acknowledges the message. This is normal behavior in distributed systems.

To make a pipeline resilient to such redeliveries, every entity needs a stable document ID and every event needs its own identity and ordering check. These two mechanisms solve distinct problems: the document ID identifies which document represents which entity, whereas the event ID and source version determine which events have been processed and which state is newer.

## 1. Distinguishing Entity Identity from Event Identity

Suppose an e-commerce system emits product update events. A product may change its name, price, and status many times. Elasticsearch typically stores a single document representing the product's current state.

| Identifier | Example | Purpose |
|---|---|---|
| Business key | `tenant-7` + `product-1007` | Identifies the product within the business domain |
| Document ID (`_id`) | `p1_a81...` | Identifies the document within an Elasticsearch index |
| Event ID | `evt-8f21...` | Uniquely identifies a single event emitted from the source |
| Source version | `42` | Determines the state ordering of the product |

Do not reuse one identifier for all purposes. A single product can have hundreds of event IDs over time while having only one document ID. Conversely, one event may update multiple documents, so the event ID is not necessarily the document ID either.

Elasticsearch uses `_id` to identify a document within an index. `_id` is not globally unique across an entire cluster or across multiple indexes. If two different indexes contain documents with the same `_id`, both documents exist independently. When querying or reconciling by business key, store that key in a properly mapped field—typically `keyword`—rather than relying solely on `_id`.

## 2. Choosing a Stable Document ID

A good document ID must satisfy these requirements:

- The same entity always produces the same ID across all retries, replays, and batch reruns.
- Two distinct entities never accidentally share an ID.
- The ID does not depend on mutable attributes such as name, email, address, status, or update timestamp.
- The ID is generated consistently across all consumers and application versions.
- The ID is clearly scoped when the system spans multiple tenants, data sources, or entity types.

Three approaches are commonly used.

### Using a Source-Provided ID

If the source database already has a stable primary key, it can be used directly or combined with a namespace. For example, key `1007` is unique only within a tenant's `products` table, so the logical ID should include both entity type and tenant:

```text
product:tenant-7:1007
```

This is straightforward and easy to investigate when source IDs have a safe format, reasonable length, and contain no sensitive data. If the source assigns UUIDs to entities, generate the UUID once at entity creation and persist it at the source. Never generate a new UUID each time a consumer receives a message.

### Building an ID from a Composite Key

When a primary key is unique only within a scope, concatenate the components forming the entity's identity. For example:

```text
<entity-type> + <tenant-id> + <source-id> + <business-key>
```

Concatenation rules must avoid ambiguity. Joining with an arbitrary delimiter can cause logical collisions if component values themselves contain the delimiter. Either encode each component individually before joining or use an explicitly defined length-prefixed format.

Input normalization must also follow consistent rules. Unicode can represent the same character with different code-point sequences; if the business domain treats them as equivalent, normalize before generating the ID. Convert to lowercase only if the business key is genuinely case-insensitive. Do not arbitrarily alter whitespace, punctuation, or spelling if doing so changes the key's meaning.

### Hashing a Composite Key into a Short, Stable ID

If a composite key is long or contains characters unsuitable for `_id`, hash the normalized representation of the key. SHA-256 produces deterministic output for identical inputs with a practically negligible collision probability. Include a version prefix so ID generation rules can evolve in the future.

Java example:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;
import java.util.Base64;
import java.util.Objects;

public final class ElasticsearchDocumentIds {
    private ElasticsearchDocumentIds() {}

    private static String encodePart(String value) {
        String normalized = Normalizer.normalize(
            Objects.requireNonNull(value, "ID component"),
            Normalizer.Form.NFC
        );
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(normalized.getBytes(StandardCharsets.UTF_8));
    }

    public static String productId(String tenantId, String productId) {
        if (tenantId == null || tenantId.isBlank()
                || productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Tenant and product IDs are required");
        }

        // Base64 URL does not contain |, so components are unambiguous.
        String canonicalKey = "product:v1|"
            + encodePart(tenantId) + "|"
            + encodePart(productId);

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonicalKey.getBytes(StandardCharsets.UTF_8));
            return "p1_" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }
    }
}
```

In this example, `tenantId` and `productId` are the immutable components of the product's identity. Product name, price, and `updatedAt` do not participate in ID generation. The prefix `product:v1` is included in the hashed input to distinguish entity type and rule version. If changing the algorithm or normalization, prepare an ID migration plan; silently changing rules causes the same entity to be written as a brand-new document.

Never use `Object.hashCode()`, `String.hashCode()`, or arbitrary JSON hashing as a document ID. Those are not durable across languages, runtime versions, or field-order changes. If you hash the payload, any change to name, price, or timestamp creates a new ID, turning each version into a separate document.

## 3. Keeping Index, Routing, and Tenant Consistent

`_id` uniqueness is enforced per shard. Without custom routing, Elasticsearch computes the shard from the ID. If the application uses custom routing, the same document must always be sent with the exact same routing value across index, get, update, and delete operations.

For instance, if `tenant_id` is used as routing to co-locate a tenant's data on the same shard, every product event must supply that same `tenant_id` as routing. Sending the same `_id` with different routing values can land two writes on different shards and create two documents. Thus, routing is part of the operational identity contract and must be stored or reproduced consistently.

Tenant-based routing can speed up tenant queries, yet a very large tenant can create a hot shard. Enable custom routing only with clear, measured justification; when enabled, test data distribution and load across shards.

Index scope also matters greatly. A write alias can point to the current index and switch to a new index upon rollover. After rollover, writing the same `_id` into the new index does not automatically replace the document in the old index. When querying through a read alias spanning both indexes, the application may see two documents for the same entity.

For current-state data, choose a write and migration strategy ensuring an entity has only one active record within query scope. For time-based historical or event data, having the same key appear across multiple indexes may be intentional; in that case, include a timestamp, version, or latest-record selection rule to distinguish records.

## 4. Choosing Idempotent Write Operations

An idempotent operation can be executed multiple times while yielding the same final outcome. A stable document ID helps Elasticsearch overwrite the right document, but by itself does not guarantee entire event processing is idempotent.

### `index`: Replacing Full Document State

`index` with an explicit `_id` creates the document if missing and replaces its contents if present. This fits well when each event carries the entity's full latest state.

If the same payload is re-sent, the end state remains identical. However, if an old event arrives after a new event, `index` does not inherently know which event is newer and can overwrite fresh state with stale data. Pair it with source version controls.

### `create`: Creating Only When Absent

`create` succeeds only when `_id` does not already exist in the target index. Resending a create operation returns a `409` conflict from Elasticsearch. This suits write-once data such as immutable event records. Consumers can treat conflicts as existing redeliveries after verifying appropriate context.

Do not automatically assume every `409` is a benign duplicate. A conflict can also indicate two entities collided on the same ID or two differing payloads contested the same key.

### `update`: Partial Document Updates

`update` is useful when events carry only a subset of fields. Constant assignments—such as setting `status` to `PAID`—can be idempotent if applied repeatedly. By contrast, an increment script such as `ctx._source.quantity += params.amount` will add again on every retry. If cumulative updates are unavoidable, track applied event IDs or design version-conditioned updates.

With full-state events, `index` operations are usually easier to reason about and reconcile. With delta events, explicitly design ordering, event IDs, and mechanisms preventing double application.

## 5. Controlling Order with Source Versions

Message arrival time at the consumer does not reliably reflect change order at the source system. An earlier event may retry longer and arrive after a newer event. Never use consumer processing time to decide which state is fresher.

Prefer a monotonically increasing version issued per entity by the source, such as a revision number, sequence, or aggregate version. Store that version inside the document for observability and reconciliation:

```json
{
  "tenant_id": "tenant-7",
  "product_id": "product-1007",
  "source_version": 42,
  "last_event_id": "evt-8f21",
  "name": "Mechanical Keyboard",
  "price": 1290000,
  "updated_at": "2026-11-29T08:30:00Z"
}
```

Elasticsearch supports external versioning. The consumer sends the source version in the write operation's metadata:

```http
PUT /products-write/_doc/p1_a81...?version=42&version_type=external
Content-Type: application/json

{
  "tenant_id": "tenant-7",
  "product_id": "product-1007",
  "source_version": 42,
  "last_event_id": "evt-8f21",
  "name": "Mechanical Keyboard",
  "price": 1290000
}
```

With `version_type=external`, Elasticsearch accepts a write only if its version is strictly greater than the stored version. Old events arriving late are rejected with a version conflict, protecting newer state from overwrites. Retrying the same version also returns `409`, so the consumer must distinguish valid replays from genuine data conflicts.

`version_type=external_gte` accepts versions greater than or equal to the stored version. It is convenient when a given version always represents one immutable payload: replays can safely rewrite the same state. Use this mode only when the source enforces that guarantee. If two differing payloads share the same version, the later write silently replaces earlier content.

Upon receiving a version conflict, you can fetch the current document and compare `source_version` and `last_event_id`:

- Stored version > event version: late event; mark handled if sync policy permits dropping stale states.
- Equal version and matching event ID: likely a replay of the same event.
- Equal version but differing event ID or payload: treat as a data conflict and investigate.
- Stored version < event version: check write operation, routing, and target index because the newer event should have been accepted.

If the source does not supply a monotonic version, optimistic concurrency control using `if_seq_no` and `if_primary_term` can be used for read-modify-write flows. This prevents a write based on stale reads from overwriting newer Elasticsearch updates. It does not replace event IDs or source versions: the consumer still needs logic to determine which events are valid and how to retry.

## 6. Preventing Duplicate Processing with Event IDs

A stable document ID prevents creating duplicate documents for the same entity, but does not prevent an event from executing multiple times. For instance, receiving the same `OrderPaid` event twice might write the same order document yet still send two emails, charge money twice, or increment a counter twice.

Every event should carry a unique, immutable ID from the emitter. Consumers can maintain an inbox or idempotency table with a consumer-scoped unique key:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

When receiving an event, the consumer checks or inserts the event ID into the inbox enforced by the unique constraint. If already processed, skip duplicate execution. Otherwise, perform the work and record completion appropriately. For changes within the same database, recording the inbox row and updating business data in one transaction prevents states where the event is marked done while business data wasn't updated, or vice versa.

Elasticsearch and a relational database do not participate in a shared ACID transaction by default. If a consumer writes to Elasticsearch first and then marks the inbox, the process can crash between steps. On retry, the Elasticsearch write must be safe to re-run, typically via stable document IDs and source versions. If marking the inbox before writing to Elasticsearch, crashing after marking drops the update. Never treat these two independent operations as a single atomic transaction.

For database-backed sources, transactional outbox is a well-suited pattern: the business transaction simultaneously writes an outbox record; a publisher or CDC relays it to the broker; the consumer updates Elasticsearch using stable IDs and source versions. Since the publisher may redeliver outbox records, consumers still need idempotency. This pattern ensures business changes and publishing intent commit together at the source.

Do not rely solely on storing the last event ID inside the document as a complete deduplication mechanism. If events arrive out of order, the latest event ID does not tell you whether all older events were already processed. A `last_event_id` field helps diagnostics and detecting immediate replays, whereas durable deduplication or side-effect protection requires an event ID store with a unique constraint and appropriate retention.

## 7. Handling Delete Events and Document Resurrection Risk

Deletions are ordered changes too. Suppose event version 43 deletes a product, but update event version 42 is retried afterward. If the consumer retains no record of the deletion, the old event can recreate the deleted document.

One option is writing a tombstone instead of immediate physical deletion:

```json
{
  "tenant_id": "tenant-7",
  "product_id": "product-1007",
  "source_version": 43,
  "last_event_id": "evt-delete-43",
  "is_deleted": true
}
```

The tombstone preserves the deletion version, enabling consumers to reject older events. Read queries must filter `is_deleted: false`, and tombstone cleanup must account for maximum replay windows, event retention, and full-resync schedules.

If using physical deletes, Elasticsearch retains deletion version markers for a limited time to support version checks on near-simultaneous deletes. These markers are not permanent ledgers. When long-term protection against old events resurrecting documents is needed, persist deleted versions or tombstones in a store with sufficient retention, or keep tombstones in the index until no older events can possibly be replayed.

## 8. Structuring Mappings and Bulk Requests

Fields supporting reconciliation should have explicit data types. Example mapping for a product index:

```json
PUT products-v1
{
  "mappings": {
    "properties": {
      "tenant_id":     { "type": "keyword" },
      "product_id":    { "type": "keyword" },
      "source_id":     { "type": "keyword" },
      "source_version":{ "type": "long" },
      "last_event_id": { "type": "keyword" },
      "is_deleted":    { "type": "boolean" },
      "updated_at":    { "type": "date" },
      "name":          { "type": "text", "fields": { "keyword": { "type": "keyword" } } },
      "price":         { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}
```

`tenant_id`, `product_id`, `source_id`, and `last_event_id` are commonly used for exact filtering or reconciliation, fitting `keyword`. `source_version` requires a numeric type for comparisons. `updated_at` supports observability and time-range queries; it should not replace source versions if timestamps do not guarantee unique, monotonic ordering.

The Bulk API reduces network overhead when syncing many documents. Each operation carries its own metadata, allowing per-document IDs and versions:

```http
POST /products-write/_bulk
Content-Type: application/x-ndjson

{"index":{"_id":"p1_a81...","version":42,"version_type":"external"}}
{"tenant_id":"tenant-7","product_id":"product-1007","source_version":42,"last_event_id":"evt-8f21","name":"Mechanical Keyboard","price":1290000}
{"index":{"_id":"p1_b92...","version":18,"version_type":"external"}}
{"tenant_id":"tenant-7","product_id":"product-1008","source_version":18,"last_event_id":"evt-9a32","name":"Wireless Mouse","price":450000}
```

Bulk requests must end with a trailing newline. A successful HTTP response does not mean all items succeeded; the consumer must inspect `errors` and each item's outcome. Retry only retryable failed items while preserving the exact `_id`, routing, payload, and version. Never blindly resend the entire batch, as it may mix already-succeeded items with data-error items.

A typical processing pipeline follows these steps:

1. Receive the event and validate its schema, event ID, business key, and source version.
2. Determine the target index, document ID, and routing via deterministic rules.
3. Transform the event into a document or idempotent update operation.
4. Send the bulk request and inspect every item's response.
5. Retry transient errors such as timeouts or overload with backoff and retry limits.
6. Classify version conflicts, mapping errors, and invalid data; route unrecoverable errors to a dead-letter queue.
7. Acknowledge the message only after results are handled per consumer policy.

If a timeout occurs after Elasticsearch wrote the document but before the consumer received the response, the consumer cannot be sure whether the operation completed. Retry with the exact same document ID and version; this is precisely the scenario idempotent design handles.

## 9. Pipeline Monitoring and Reconciliation

To catch synchronization failures, monitor at least these metrics:

| Metric | What to Observe |
|---|---|
| Events received, succeeded, and retried | Detects broker redeliveries or consumer failures |
| Version conflict count | Distinguishes stale events, duplicates, and abnormal version collisions |
| Bulk errors by category | Detects mapping errors, bad data, and cluster overload |
| End-to-end latency from source to Elasticsearch | Measures pipeline lag |
| Dead-letter queue record count | Tracks data requiring manual intervention |
| Document count per tenant or source | Detects missing records or unexpected spikes |

Periodically reconcile counts and key sets between the source and Elasticsearch. For critical data, partition by tenant or key range and compare checksums of business fields and versions. When drift is detected, determine the root cause before replaying: missing events, wrong routing, writes hitting a different index after rollover, mapping failures, or stale events overwriting fresh state.

Replaying from a checkpoint must preserve identical ID and version generation rules. When changing ID algorithms, mappings, or document transformations, treat it as a planned migration: create a destination index, perform controlled backfill, verify counts and versions, swap the alias once validated, and clean up old data per retention policy.

## 10. Common Design Mistakes

- **Generating a new UUID on every retry:** One entity turns into multiple documents. Issue IDs once at the source or derive deterministic IDs from immutable keys.
- **Using mutable fields to construct IDs:** Changing a name or email spawns a new document. Use only stable identity components.
- **Hashing the entire payload:** Timestamps, field ordering, or business edits alter the ID. Hash only the normalized business key.
- **Omitting tenant or source from composite keys:** Two sources sharing the same ID overwrite each other's data. Include necessary namespaces.
- **Changing routing between writes:** The same `_id` can land on different shards. Pin routing rules or omit custom routing.
- **Relying on document IDs alone for event deduplication:** Stable IDs do not prevent increment scripts or side effects from firing twice. Track event IDs separately.
- **Using event receipt time for ordering:** Retries and network delays invert order. Use source-assigned versions or sequences.
- **Treating every `409` as a valid replay:** Conflicts can mask ID collisions or differing payloads sharing a version. Classify by version and event ID.
- **Overlooking index rollover:** Writing the same ID to a new index does not replace the document in the old index. Design index scope and migration strategies clearly.
- **Retrying entire bulk batches without reading item responses:** Bad records loop infinitely and amplify load. Retry selectively with backoff and a dead-letter queue.

## 11. Pre-Implementation Design Checklist

Before building a consumer, answer these questions clearly:

1. Which business key uniquely identifies an entity? Does it need tenant, entity type, or data source scoping?
2. Does the source provide a stable ID or must the consumer derive a deterministic one? Where are normalization rules and algorithm versions managed?
3. Which index holds the documents? Does the alias roll over? Is uniqueness enforced within one index or across multiple indexes?
4. Is custom routing used? Do all reads, writes, updates, and deletes reproduce the exact same routing?
5. Do events carry unique IDs and monotonically increasing source versions? Can two events with the same version hold different payloads?
6. Does the consumer use `index`, `create`, `update`, or delete? Is that operation safe under retries?
7. How are processed event IDs recorded? How are external side effects protected from executing twice?
8. Are deletions represented by tombstones or physical deletes? How long does the system retain anti-resurrection metadata?
9. How are failed bulk items classified, retried, and routed to a dead-letter queue?
10. What metrics and reconciliation jobs detect missing, duplicate, or stale documents compared to the source?

A solid design combines stable entity keys, distinct event IDs, ordered versions, idempotent writes, and observable retry workflows. When these rules are applied consistently from ingestion through replay or migration, the pipeline tolerates duplicate messages, timeouts, and out-of-order events while keeping Elasticsearch state verifiable.
