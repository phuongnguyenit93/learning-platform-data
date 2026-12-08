# Dual-Write Risks Between a Business Database and Elasticsearch

Many systems use a relational database to store business data and Elasticsearch for searching, filtering, sorting, or analytics. When a business operation must write to both places, applications commonly face the **dual-write** problem: two systems must receive corresponding changes, yet no ordinary transaction guarantees that both commit or both roll back together.

If the application writes to the database successfully and Elasticsearch fails, search data becomes stale. If Elasticsearch succeeds but the database transaction rolls back, search results may expose a record that was never accepted by business logic. Timeouts are even trickier: the client does not know whether the server processed the request. Uncontrolled retries can create duplicate records, overwrite newer data with old events, or cause a deleted document to reappear.

A safe design starts by designating the **business database as the source of truth** and Elasticsearch as a query-serving projection. A transactional outbox or Change Data Capture (CDC) records changes durably alongside the business transaction, then synchronizes asynchronously to Elasticsearch. Consumers must handle duplicates safely, control event ordering, persist failures for replay, and run reconciliation processes to detect drift.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module guides document indexing, full-text search, and data analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search, along with hands-on shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Within the **Data Synchronization** chapter, this lesson focuses on dual-write risks between a business database and Elasticsearch, along with architectural patterns for maintaining search data consistency.

## 1. Why Does Dual Write Easily Create Inconsistent Data?

Suppose a product management service stores primary data in PostgreSQL and creates a corresponding document in Elasticsearch to serve search. A price update request must modify both systems.

A direct write flow typically looks like this:

~~~mermaid
sequenceDiagram
    participant API as Application
    participant DB as Relational DB
    participant ES as Elasticsearch
    API->>DB: UPDATE product
    DB-->>API: COMMIT
    API->>ES: INDEX product document
    ES-->>API: Success or failure
~~~

The database and Elasticsearch are two independent resources. A database-managed transaction does not automatically encompass HTTP requests sent to Elasticsearch. Thus, a Spring transaction annotation or SQL transaction does not turn these two operations into a distributed atomic transaction.

### First Failure Window: Database Commits, Elasticsearch Fails

1. The application updates the product in the database.
2. The database commits successfully.
3. The application sends the document to Elasticsearch.
4. The request fails due to a timeout, unavailable node, mapping error, or dropped connection.

The database now has the new value while the index still holds the old value. If the application returns an error to the user and the user resubmits, the business operation may execute twice even though the database committed on the first attempt.

### Second Failure Window: Elasticsearch Succeeds, Database Rolls Back

If the application writes to Elasticsearch first:

1. Elasticsearch indexes the new document.
2. The database transaction encounters an error and rolls back.
3. The search document contains data that does not exist in the business source.

This outcome is especially dangerous when the document can lead users to an entity that was never successfully created or was rejected by business rules.

### Third Failure Window: Ambiguous Timeout

An index request may have already been processed by Elasticsearch, yet the response was lost in transit. The application receives a timeout and cannot tell whether the operation succeeded.

Retries can be safe if a stable document ID is used and the write replaces the entire document. However, retries are not automatically safe for counter-increment update scripts, append operations, random IDs, or old events arriving after newer ones.

This is also an idempotency issue at the business API layer: if the database committed but the response to the client was lost, the client may resend the same command. Use a client-generated idempotency key or stable request ID, store the processing result in the database with a unique constraint, and check it within the same transaction. This mechanism prevents a business command from being applied twice; it differs from `event_id`, which identifies duplicate deliveries at the consumer.

### Fourth Failure Window: Out-of-Order Events

Suppose a product is updated twice:

- Event version 10 changes the price to 100.
- Event version 11 changes the price to 120.

If event 11 is processed first and then event 10 is retried later, Elasticsearch can be overwritten back to price 100 if the consumer does not check versions.

### Common Risks

| Risk | Consequence |
|---|---|
| Partial failure | Database and Elasticsearch hold two different states |
| Ambiguous timeout | Unknown whether the request was processed |
| Duplicate delivery | The same event is processed multiple times |
| Out-of-order delivery | Stale state overwrites newer state |
| Lost event | Database commits without leaving information to re-sync |
| Delete race | A deleted document is recreated by an old event |
| Mapping drift | Source data does not match index mappings |
| Bulk partial failure | Part of the items succeed while the rest fail |
| Faulty replay | Replaying old events corrupts ordering or restores outdated data |

Dual write is not merely an exception-handling problem. It is a problem of transaction boundaries, event durability, processing order, and recoverability.

## 2. Defining the System of Record and Consistency Level

In common architectures, the business database is the **system of record**. Elasticsearch holds a projection optimized for search and can be rebuilt from the database or event log.

This means:

- Critical business rules and transactions are enforced in the database.
- Elasticsearch is not treated as the sole store of business data if the system still depends on the database.
- If Elasticsearch loses data, the index can be rebuilt from the authoritative source or an event log with sufficient history.
- Search read endpoints tolerate a defined synchronization lag.
- Operations requiring confirmation of the latest state can read from the database or use a dedicated read-your-writes strategy.

### Strong Consistency vs. Eventual Consistency

**Strong consistency** requires reads to observe write results in a defined consistent order. Dual writes between a database and Elasticsearch do not inherently provide this guarantee.

**Eventual consistency** allows Elasticsearch to lag behind the database temporarily, but once the system stops producing errors and all events are processed, the index converges to the source state.

Clear operational targets must be established:

- Maximum p95/p99 synchronization lag.
- Maximum duration an event is allowed to remain in backlog.
- Number of failed events permitted before alerting.
- Recovery time after Elasticsearch or pipeline downtime.
- How read requests immediately following a write are handled.

Never describe a system as "real-time" without measurable SLAs for latency from database commit to when a document becomes searchable in Elasticsearch.

### Read-Your-Writes

If a user just updated a product and needs to see the new price immediately, several options exist:

1. Return the result from the database in the write operation's response.
2. Have the detail endpoint read from the database while the search page reads from Elasticsearch.
3. Return an indexing-pending status and let the client check synchronization status.
4. Wait for a specific event to be processed within a short bounded timeout, if the product requirement truly demands it.
5. Design the read flow to fall back to the database for specific cases.

Do not hold a database transaction open while waiting for Elasticsearch indexing. Doing so prolongs locks and increases contention without creating an atomic commit across both systems.

## 3. Why Don't Ordinary Transactions Solve Dual Write?

A common Java/Spring example:

~~~java
@Transactional
public Product updateProduct(ProductCommand command) {
    Product product = productRepository.findById(command.id())
        .orElseThrow();

    product.changePrice(command.price());
    productRepository.save(product);

    elasticsearchOperations.save(
        ProductDocument.from(product)
    );

    return product;
}
~~~

The `@Transactional` annotation typically governs transactions on resources managed by a transaction manager, such as a relational datasource. An Elasticsearch request is sent via an HTTP client and does not automatically participate in that database transaction.

Several scenarios can occur:

- Elasticsearch save succeeds, then the database transaction rolls back.
- The database commits successfully, but the Elasticsearch request times out.
- The Elasticsearch request succeeds, but the application loses the response and rolls back the database.
- Elasticsearch throws a mapping error, yet the database changes if the transaction boundary does not cover that operation.

Placing an Elasticsearch call inside a `@Transactional` method does not create a distributed transaction. It also extends the duration of database transactions and locks while waiting on the network.

### Can Distributed Transactions Be Used?

Two-phase commit or distributed transactions can coordinate multiple resources if both support the same protocol and transaction coordinator. However, Elasticsearch is not a conventional XA transactional resource designed to plug directly into database transactions in common setups. Trying to build a custom distributed commit mechanism across these two systems increases complexity, failure modes, and operational cost.

For a rebuildable search index, an outbox/CDC architecture and eventual consistency are generally a better fit. If the business requires a synchronous decision, keep that decision in the database and design APIs to read from the authoritative source.

## 4. How Does Transactional Outbox Solve Lost Events?

Transactional Outbox writes the business change and an event record into the **same database transaction**. After the transaction commits, a relay reads the outbox and forwards the event to a message broker or directly to an Elasticsearch sync consumer.

Flow:

~~~mermaid
flowchart LR
    API[Application] --> TX[Database transaction]
    TX --> DB[(Business tables)]
    TX --> OB[(Outbox table)]
    OB --> RELAY[Outbox relay or CDC]
    RELAY --> MQ[Message broker]
    MQ --> CONSUMER[Indexer consumer]
    CONSUMER --> ES[(Elasticsearch)]
~~~

The core insight: the database cannot commit a business change while forgetting the outbox record, because both reside in the same transaction.

If the transaction rolls back, both the business change and the outbox event roll back. If the transaction commits, the event remains durably stored in the database even if the broker or Elasticsearch is currently down.

### Designing the Outbox Table

PostgreSQL example:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(200) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    claim_token UUID,
    locked_until TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_event (occurred_at, event_id)
    WHERE published_at IS NULL;

CREATE UNIQUE INDEX uq_outbox_aggregate_version
    ON outbox_event (
        aggregate_type,
        aggregate_id,
        aggregate_version
    );
~~~

Key columns:

- **event_id:** Unique ID for the event, used for tracing and deduplication.
- **aggregate_type:** Business entity type such as Product or Order.
- **aggregate_id:** Stable key of the entity.
- **aggregate_version:** Version incremented on each change to the entity.
- **event_type:** Event type such as ProductCreated, ProductUpdated, or ProductDeleted.
- **payload:** Data needed to update the search projection.
- **occurred_at:** Business timestamp when the event was created.
- **published_at:** Timestamp when the relay confirmed the broker received the event; does not mean Elasticsearch has indexed it or the document is searchable.
- **attempts/last_error:** Aids observability and retry investigation.
- **claim_token/locked_until:** Lease allowing a worker to claim events for a bounded duration without holding row locks during publishing.

The outbox grows continuously, so an archiving or deletion policy is required for published events after their retention period and once audit/replay requirements are satisfied. Do not delete events still needed for CDC, consumer recovery, or index rebuilds.

A unique key on aggregate and version helps detect two events sharing the same version for an entity. Choose ID types, retention, and partitioning strategies according to the database and event scale.

The unique constraint above assumes each aggregate emits only one projection event per version. If one transaction produces multiple events at the same version, add `event_sequence` or an appropriate discriminating key to the schema and ordering rules; do not drop the constraint without a way to detect duplicate events.

### Writing Business Data and Outbox in the Same Transaction

Spring example:

~~~java
@Service
public class ProductService {

    private final ProductRepository products;
    private final OutboxRepository outbox;
    private final ObjectMapper objectMapper;

    @Transactional
    public Product updatePrice(String id, BigDecimal newPrice) {
        Product product = products.findById(id)
            .orElseThrow();

        product.changePrice(newPrice);
        product.incrementVersion();

        products.save(product);

        ProductChanged payload = new ProductChanged(
            product.getId(),
            product.getVersion(),
            product.getName(),
            product.getPrice(),
            product.getStatus()
        );

        outbox.save(OutboxEvent.create(
            UUID.randomUUID(),
            "Product",
            product.getId(),
            product.getVersion(),
            "ProductChanged",
            serialize(payload)
        ));

        return product;
    }

    private String serialize(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", e
            );
        }
    }
}
~~~

This example illustrates the transaction boundary: `Product` and `OutboxEvent` are saved through the same datasource and transaction manager. If serializing or saving the outbox event fails, the transaction does not commit the product change.

In a real application, design optimistic locking or version-update mechanisms so concurrent requests do not produce the same `aggregate_version`. You can use a JPA version column, a conditional `UPDATE` checking the version, or appropriate locking according to your data model.

Do not generate events after transaction commit using an in-memory callback if zero event loss is required. The process can crash between database commit and callback execution; the outbox record must be durably written inside the transaction itself.

## 5. Relaying the Outbox via Polling

A simple approach uses a worker that periodically queries unpublished events, sends them to the broker, and marks them as published.

Example claiming a batch with a lease so multiple workers do not send the same event simultaneously:

~~~sql
WITH picked AS (
    SELECT event_id
    FROM outbox_event
    WHERE published_at IS NULL
      AND (locked_until IS NULL OR locked_until < now())
    ORDER BY occurred_at, event_id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event AS o
SET claim_token = :claim_token,
    locked_until = now() + interval '30 seconds',
    attempts = o.attempts + 1
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.event_id,
          o.aggregate_type,
          o.aggregate_id,
          o.aggregate_version,
          o.event_type,
          o.payload,
          o.occurred_at;
~~~

In the example, `claim_token` is a unique parameter generated by the worker for the batch. Commit the claim transaction immediately after the `UPDATE` statement, then publish messages so row locks are not held during network calls. Once the broker acknowledges, mark the event published conditioned on `claim_token`:

~~~sql
UPDATE outbox_event
SET published_at = now(),
    claim_token = NULL,
    locked_until = NULL
WHERE event_id = :event_id
  AND claim_token = :claim_token
  AND published_at IS NULL;
~~~

If publishing fails, the worker can record `last_error` and reset `locked_until` to a retry time or let the lease expire. The lease timeout should be long enough for a normal batch, paired with a renewal mechanism if publishing runs long. If the process crashes after the broker receives the message but before updating `published_at`, the lease expires and the event is re-published; the consumer must remain idempotent.

### Failure Window During Relay Publishing

An important failure window exists:

1. The relay publishes the event successfully.
2. The broker acknowledges receiving the message.
3. The relay crashes before updating `published_at`.
4. After restarting, the relay publishes the event again.

Therefore, outbox polling typically provides **at-least-once delivery**, not exactly-once guarantees across database and broker. Consumers must handle duplicates safely.

If events are marked published before actually publishing, a network error can lose the event permanently. The safe order is generally publishing first and recording success afterward, accepting possible duplicate emissions and resolving them with idempotency.

### CDC Instead of Polling

Change Data Capture reads the database transaction log to detect new outbox records. For example, Debezium can read the WAL/binlog and emit events to Kafka or another supported broker.

Advantages:

- Avoids continuously scanning the outbox table with polling queries.
- Can reduce periodic query load on business tables.
- Preserves log order within the partition/log scope guaranteed by the connector.
- Integrates cleanly with Kafka Connect and streaming systems.

Requires operating connectors, replication slots or log retention, a schema registry if used, topic retention, and consumer offsets. If a connector stops for too long, the transaction log may grow significantly or expire from retention before the connector catches up. Monitoring lag and log disk usage is mandatory.

CDC on an outbox table differs from CDC on all business tables. Outbox CDC emits events explicitly modeled by the application around business meaning; direct table CDC requires consumers to interpret row changes, deletes, schemas, and how to join multiple rows into a single document.

## 6. Consumers Must Be Idempotent

At-least-once delivery means the same event can reach a consumer multiple times. The consumer must ensure processing a repeated event does not alter the final outcome incorrectly.

A common approach is using a stable document ID equal to `aggregate_id`. Upon receiving `ProductChanged`, the consumer re-indexes the entire search document for that product:

~~~java
public void handle(ProductChanged event) {
    ProductDocument document = new ProductDocument(
        event.productId(),
        event.name(),
        event.price(),
        event.status(),
        event.version()
    );

    elasticsearchClient.index(request -> request
        .index("products-write")
        .id(event.productId())
        .version(event.version())
        .versionType(VersionType.External)
        .document(document)
    );
}
~~~

If the same event is delivered twice with the same payload and ID, the index operation replaces the document with the same ID. The final state is identical. This provides idempotency at the document result level.

However, using a stable ID alone is insufficient if:

- The event payload is not full state, only a delta.
- The consumer applies increments or appends.
- An older event arrives after a newer event.
- A random ID is generated on each processing attempt.
- Delete and update events are reordered.

### Recording Processed Events

Processed `event_id` values can be recorded in an inbox or deduplication table:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The consumer marks the event and executes side effects within a transaction matching the deduplication store. However, if Elasticsearch and the inbox table live in two separate systems, there is no shared transaction between them. A failure window still exists:

- Writing to Elasticsearch succeeds, but writing to the inbox fails: the event may be processed again.
- Writing to the inbox succeeds first, then Elasticsearch fails: the event could be marked done even though the index was not updated.

Hence, a dedup table is useful for tracking and reducing duplicate work, but does not replace idempotent writes in Elasticsearch. Combining stable document IDs with version guards is usually more critical.

## 7. Controlling Order with Aggregate Versions

Each aggregate should have a version that increases monotonically whenever business state changes. Events carry that version so consumers can reject stale events.

Example:

| Event | Aggregate ID | Version | State |
|---|---|---:|---|
| ProductChanged | p-100 | 8 | price = 90 |
| ProductChanged | p-100 | 9 | price = 95 |
| ProductChanged | p-100 | 10 | price = 110 |

If version 10 has already been indexed, event version 9 must not overwrite it.

### Using External Versioning in Elasticsearch

Elasticsearch supports versioning on index operations. With external versioning, the client sends a version managed by the data source:

~~~http
PUT products-write/_doc/p-100?version=10&version_type=external
{
  "product_id": "p-100",
  "price": 110,
  "version": 10
}
~~~

Elasticsearch accepts the operation only if the external version is strictly greater than the document's current version. If stale event version 9 arrives after version 10, the request is rejected with a version conflict.

Options:

- **external:** The new version must be strictly greater than the stored version.
- **external_gte:** The new version must be greater than or equal to the stored version.

`external_gte` can be useful when the same event/version is retried with an identical payload. However, if two different payloads share the same version, the later request overwrites the earlier one. Therefore, the system must guarantee that one aggregate version represents exactly one deterministic state.

With `external` versioning, resending the same version returns a conflict because the version must be greater than the stored one. The consumer can verify the stored version to classify it as a duplicate/stale event and mark it complete per policy. With `external_gte`, the same version is accepted; use it only when one aggregate version always maps to a single deterministic payload.

The Java API Client can pass version and version type in an `IndexRequest` according to the client version's API:

~~~java
elasticsearchClient.index(request -> request
    .index("products-write")
    .id(event.productId())
    .version(event.version())
    .versionType(VersionType.External)
    .document(document)
);
~~~

Enum names and builder APIs may vary across Java API Client versions. Check the generated client API in use before integrating.

### Distinguishing Stale-Event Version Conflicts from Real Errors

An HTTP 409 / version conflict may mean the event being processed is outdated because a newer event was indexed first. In that case, do not infinitely retry the old event.

The consumer must:

1. Determine whether the conflict is due to a lower version than currently stored or another cause.
2. Record that the event has been superseded.
3. Increment a stale-event metric.
4. Commit the offset or mark processed per policy once the newer state is confirmed to exist.

If a conflict stems from two events having the same version but different payloads, that is an event or version-generation design bug and requires alerting.

### Preserving Order in the Message Broker

With Kafka, choose `aggregate_id` as the message key so events for the same entity route to the same partition. This preserves ordering within a partition in the order the broker received the messages.

However, keying by aggregate does not fix all ordering anomalies if publishers send events out of order, multiple producers emit concurrently, or consumers process asynchronously outside the partition. A polling relay with multiple workers can also claim two versions of the same aggregate and publish them out of order. You can serialize publishing per aggregate or partition the relay by `aggregate_id`; a version guard in Elasticsearch remains the final line of defense.

## 8. Handling Creates, Updates, and Deletes

Delete synchronization must be explicitly designed because an old event can resurrect a deleted document.

### Create and Update

An event can carry the full latest state of the aggregate. The consumer uses the Index API with a stable ID to replace the document.

If an event carries only partial changes, the consumer must ensure deltas are applied in order. For search projections, emitting full-state events generally simplifies retries and replays, even though payloads may be larger.

### Delete

When deleting a product in the database, write a `ProductDeleted` event to the outbox in the same transaction. The consumer deletes the corresponding document:

~~~java
public void handle(ProductDeleted event) {
    elasticsearchClient.delete(request -> request
        .index("products-write")
        .id(event.productId())
        .version(event.version())
        .versionType(VersionType.External)
    );
}
~~~

If a delete is processed before an old update event, the old update could recreate the document. Use one of the following strategies:

- Retain a tombstone document containing the ID and deletion version.
- Persist deleted versions where the consumer can check them.
- Use external versioning for both deletes and index operations so old events are rejected.
- Preserve per-aggregate ordering within partitions and disallow parallel processing of the same aggregate in the consumer.

External versioning on the Delete API rejects deletes older than the current document. However, Elasticsearch keeps internal delete tombstones only for a bounded period controlled by garbage collection; once the tombstone is collected, older versions may no longer be blocked. If long-term protection against very old replays is needed, use a versioned tombstone document or store deleted versions in a durable state store that the consumer checks before indexing.

Elasticsearch retains internal delete tombstones for a while to support replication/merges, but this mechanism should not be treated as a permanent deletion-version store for the application. After the tombstone is collected, an old event without a version guard can recreate the document.

### Soft Delete

Some systems use soft deletes: the database keeps the row with `deleted=true`. The search projection can either delete the document or keep a `deleted` field for filtering. Choose one consistent approach:

- Deleting the document keeps the index leaner.
- Keeping a tombstone in the index can help with auditing or synchronization, though it requires filtering and retention management.
- Never allow deleted documents to appear in normal search queries.

## 9. Retries, Backoff, and Dead Letter Queues

Not all synchronization errors share the same handling strategy.

| Error Type | Examples | Handling |
|---|---|---|
| Transient | Network reset, node restart, 429, 503 | Bounded retries with exponential backoff and jitter |
| Auth/permission | 401, 403 | Stop retrying quickly, fix credentials or privileges |
| Data/schema | mapper_parsing_exception, wrong field type | Route to DLQ, fix mapping/payload or transform |
| Stale event | External version conflict from old event | Mark superseded, do not retry endlessly |
| Ambiguous | Timeout after sending request | Retry idempotently and check version/result |
| Resource pressure | Full queue, bulk rejection | Reduce concurrency/batch size, back off, and alert |

Exponential backoff progressively increases the wait time between retries. Jitter adds randomness so multiple consumers do not retry at the exact same instant after an outage.

Illustrative retry schedule: 1 second, 2 seconds, 4 seconds, 8 seconds, 16 seconds, with a maximum cap and jitter. Actual values should be based on SLAs, retry budgets, and cluster capacity.

### Bulk API with Per-Item Errors

A Bulk API request can contain multiple operations. The response includes an `errors` field and individual status per item. The consumer must inspect every item:

- Successful items are marked complete.
- Transiently failed items are retried individually or re-queued.
- Data-error items are routed to the DLQ.
- Stale-version items are recorded per version-guard policy.

Do not retry the entire batch just because one item failed if other items already succeeded and operations are not designed to be idempotent.

### What Should a DLQ Store?

A Dead Letter Queue should preserve enough context for investigation and replay:

- `event_id`, `aggregate_id`, `aggregate_version`.
- `event_type` and schema version.
- Original payload or normalized payload.
- Creation timestamp, processing timestamp, and retry count.
- Target index, consumer name, and partition/offset if applicable.
- Error type, status, reason, and `caused_by`.
- Correlation ID or trace ID.

The DLQ can be a dedicated Kafka topic, a database table, or a specialized queuing system. Set retention, access controls, and alerts for the DLQ. Payloads containing sensitive data must be protected and masked per policy.

Do not delete an event from the DLQ simply because it was re-sent. Only mark it processed after confirming the document was indexed or clearly classifying the event as stale/invalid according to rules.

## 10. Synchronization Lag and Pipeline Observability

A synchronization pipeline must measure the time from business commit until the document becomes searchable.

Useful metrics:

- **Outbox pending count:** Number of unpublished events.
- **Oldest pending age:** Age of the oldest unpublished event.
- **CDC lag:** Latency reading the transaction log or connector offset.
- **Consumer lag:** Number of messages or time the consumer trails behind the broker.
- **Indexing latency:** Time from receiving an event until Elasticsearch acknowledges the operation.
- **Search visibility latency:** Time from database commit until the document can be found in search after refresh.
- **Retry count:** Number of retries grouped by error class.
- **DLQ count/age:** Number of failed events and age of the oldest one.
- **Version conflict count:** Number of events rejected because they were stale.
- **Reconciliation mismatch:** Number of entities differing between source and index.

### Distinguishing Indexed vs. Searchable

Elasticsearch may acknowledge an index operation before the document appears in search because a refresh has not yet run. Therefore, two distinct milestones exist:

1. **Index acknowledgement:** Elasticsearch confirms the index operation was processed.
2. **Search visibility:** The document appears in search results after refresh.

Do not call refresh immediately after every document in production, as doing so degrades indexing throughput. Use a refresh policy suited to the workload; only use `wait_for` or proactive refresh on flows that genuinely require read-after-write and have been impact-assessed.

### End-to-End Sync Latency Calculation Example

Suppose:
- Database commit at 10:00:00.000.
- Outbox relay publishes at 10:00:00.120.
- Consumer receives at 10:00:00.180.
- Elasticsearch acknowledges index at 10:00:00.240.
- Document becomes searchable after refresh at 10:00:01.000.

Then:
- Publish lag is roughly 120 ms.
- Consumer/indexing lag is roughly 120 ms.
- Search visibility lag is roughly 1 second from database commit.

Measuring all three stages helps pinpoint whether pipeline slowness lies in the database relay, broker, consumer, Elasticsearch indexing, or refresh.

## 11. Reconciliation: Detecting and Repairing Drift

Outbox/CDC reduces the risk of lost events, but does not eliminate all operational errors. Events can land in the DLQ, connectors can reset, mappings can change, or indexes can be deleted accidentally. Reconciliation is needed to compare the database and Elasticsearch.

Approaches:

**ID and version comparison.** Fetch a set of IDs from the database, read the corresponding documents in Elasticsearch, and compare versions or checksums.

**Partitioned counting.** Compare record counts by tenant, date, or business group. Count discrepancies signal an investigation, though matching counts do not prove identical content.

**Batch checksums.** Normalize key fields, compute hashes per ID group, and compare both sides. If hashes differ, bisect the group to locate mismatched records.

**Event backlog inspection.** Check outbox pending counts, consumer lag, and the DLQ. An index mismatch may stem from an in-flight pipeline backlog rather than lost data.

### Repairing Drift

When missing or stale documents are detected:

1. Confirm the database is the authoritative source.
2. Read the latest state and current version of the aggregate.
3. Build a projection from the authoritative state or emit a repair event with a valid version.
4. Write the document using a stable ID and version guard.
5. Re-read from Elasticsearch and compare fields/checksums.
6. Record an audit entry for the repair run.

Never modify the database merely to match Elasticsearch if Elasticsearch is a projection. If the authoritative source holds erroneous data, fix it via business workflows and let new events update the projection.

## 12. Backfill and Index Rebuilds

When creating a new index, changing mappings, or recovering from data loss, you must backfill from the authoritative source. You must handle races between the database snapshot and changes occurring during the backfill.

A common strategy:

1. Record a watermark or database snapshot boundary.
2. Read database records in batches and create documents for the new index.
3. Simultaneously capture events occurring after the watermark into a queue or outbox.
4. Once backfill finishes, replay events occurring after the watermark.
5. Use aggregate versions to prevent old events from overwriting newer state.
6. Run reconciliation.
7. Switch the read alias to the new index after verification.

Flow:

~~~mermaid
flowchart TD
    DB[(Database snapshot)] --> BACKFILL[Batch backfill]
    BACKFILL --> NEWIDX[(New Elasticsearch index)]
    LOG[Events after watermark] --> REPLAY[Replay events]
    REPLAY --> NEWIDX
    NEWIDX --> VERIFY[Count, version and checksum checks]
    VERIFY --> SWITCH[Switch read alias]
~~~

If you simply run a database scan and index each document while the application keeps writing, a record can change between scan time and index time. Event versions and replaying after the watermark ensure convergence to the latest state.

Do not rely solely on application timestamps as a watermark if clocks are unsynchronized or transaction commit order differs from event timestamps. Prefer database log positions, transaction snapshot boundaries, or a well-defined watermark mechanism.

### Switching Aliases

Once the new index is complete and verified, switch the read alias in a single request:

~~~json
POST _aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    }
  ]
}
~~~

Keep the old index for the policy-defined rollback period. Delete it only after confirming queries, data, and write flows operate stably.

## 13. Choosing Between Outbox, CDC, and Direct Dual Write

| Criterion | Direct Dual Write | Transactional Outbox + Relay | CDC from Outbox |
|---|---|---|---|
| Atomic DB change + event | No | Yes, within the same DB transaction | Yes, if outbox is written in the same transaction |
| Lost event after DB commit | Can occur | Outbox persists event durably | Outbox/WAL supplies event |
| Initial complexity | Low | Medium | Medium to high |
| Supporting systems | DB and Elasticsearch | DB, relay, optionally broker | DB log, CDC connector, broker |
| Delivery | Depends on retry code | Usually at-least-once | Usually at-least-once depending on connector/broker |
| Backlog observability | Custom-built | Outbox pending and relay metrics | Connector lag and consumer lag |
| Best suited for | Prototypes or easily rebuildable, low-risk data | Systems needing durable events and control | Streaming platforms or multiple consumers |

### When Is Direct Dual Write Acceptable?

It may be used for prototypes, non-critical cache data, or easily rebuildable indexes if the application has repair mechanisms and tolerates short-term drift. Even when choosing the simple path, you should still:

- Use stable IDs.
- Never assume a timeout means the operation did not run.
- Log and track sync error metrics.
- Run reconciliation jobs.
- Never let Elasticsearch accidentally become the system of record.

### When to Use an Outbox?

An outbox fits when every database change must be emitted durably, yet the system does not need a synchronous transaction spanning the database and Elasticsearch. This is a solid choice for business applications requiring zero event loss.

### When to Use CDC?

CDC fits when a streaming platform is already in place, high throughput or multiple consumers are required, or changes need to be read from the transaction log. It requires a team capable of operating connectors, brokers, schemas, and log retention.

Outbox and CDC can be combined: the application writes to the outbox; Debezium reads the outbox via the transaction log and emits events to Kafka; the consumer indexes into Elasticsearch.

## 14. Bulk Processing and Throughput

At high event volumes, indexing one document per request introduces network overhead and lowers throughput. The Bulk API allows batching multiple operations.

Example consumer sending bulk requests:

~~~java
BulkResponse response = elasticsearchClient.bulk(request -> request
    .operations(operations)
);

for (BulkResponseItem item : response.items()) {
    if (item.error() != null) {
        // Classify item failure and retry or send to DLQ.
    }
}
~~~

Bulk size should be tuned according to payload size, shard count, latency, and cluster resources. Batches that are too large can cause heap pressure, request timeouts, or indexing pressure. Batches that are too small increase per-request overhead.

Operational guidelines:

- Bound both operation count and total bytes per batch.
- Inspect every item in the response.
- Separate retryable errors from mapping/validation errors.
- Bound the number of concurrent batches.
- Apply backoff upon receiving 429 or rejections.
- Monitor bulk latency, indexing pressure, and queues.
- Do not commit message offsets before required operations are acknowledged per consumer semantics.

With Kafka consumers, if a bulk batch contains messages from multiple partitions, track offsets per partition and commit only up to the highest contiguous completed offset. Do not commit past an unhandled failed message if zero event loss is required.

## 15. Schema Evolution and Event Versioning

Events may outlive the application version that produced them. New consumers must be able to read old events during replays or prolonged backlogs.

Include metadata:

~~~json
{
  "event_id": "c9a4fbd3-6d2f-4f2b-8ef3-9dfe8d7a1001",
  "event_type": "ProductChanged",
  "schema_version": 2,
  "aggregate_type": "Product",
  "aggregate_id": "p-100",
  "aggregate_version": 12,
  "occurred_at": "2026-11-29T10:30:00Z",
  "payload": {
    "product_id": "p-100",
    "name": "Mechanical Keyboard",
    "price": 89.9,
    "status": "ACTIVE"
  }
}
~~~

Rules:

- Prefer backward-compatible changes such as adding optional fields.
- Do not change the meaning of an existing field without incrementing the schema version.
- Consumers should ignore unrecognized fields while handling missing required fields gracefully.
- Provide adapters to transform older event versions to the current projection model.
- Retain old events long enough to support replays and rebuilds.
- Deploy updated Elasticsearch mappings before consumers emit data matching the new schema.

If changing an Elasticsearch field type incompatibly, create a new index version and backfill. Do not expect old mappings to automatically convert to match new events.

## 16. Security and Permissions in the Sync Pipeline

Sync pipelines may carry customer data, orders, or internal records. Secure the outbox, broker, consumer, and Elasticsearch alike.

- Store only fields needed for the search projection in events.
- Encrypt connections between applications, databases, brokers, and Elasticsearch.
- Restrict read access on the outbox and topics to the designated relay/consumers.
- Use dedicated credentials per service.
- Do not write full payloads or secrets into logs.
- Enforce retention and sensitive data deletion per policy.
- Protect the DLQ because failed payloads still contain original data.
- Audit replay, repair, and deletion operations.

Elasticsearch indexes are optimized for querying and do not necessarily need every database column. Minimizing copied data reduces exposure surface and storage costs.

## 17. Investigation Runbook When Database and Elasticsearch Diverge

When search results differ from the database:

1. **Pick a specific aggregate:** Identify the business ID and timestamp of the discrepancy.
2. **Read the database:** Retrieve the authoritative state and current aggregate version.
3. **Read Elasticsearch:** Retrieve the document, version, and relevant metadata.
4. **Check events:** Locate the corresponding event in the outbox, broker, consumer logs, or DLQ.
5. **Check ordering:** Determine whether an older event arrived after a newer event.
6. **Check the consumer:** Look for mapping errors, 401/403, 429, timeouts, or version conflicts.
7. **Check search visibility:** Distinguish an unconfirmed index write from an unrefreshed document.
8. **Repair:** Rebuild the projection from the database or emit a repair event with a valid version.
9. **Verify:** Re-read the document, compare versions/checksums, and test user queries.
10. **Prevent recurrence:** Add metrics, alerts, validation, or concurrency controls.

Do not simply fix one document manually and close the investigation. Determine whether the incident affected a group of events, a partition, an index, or the entire consumer.

## 18. Safe Dual-Write Design Checklist

- [ ] The business database is designated as the source of truth.
- [ ] Synchronization lag and consistency levels are explicitly documented.
- [ ] Business changes and outbox events commit in the same transaction.
- [ ] Events carry a unique ID, aggregate ID, and aggregate version.
- [ ] Relay/CDC has recovery mechanisms when processes or connectors stop.
- [ ] Delivery is treated as at-least-once and consumers handle duplicates safely.
- [ ] Elasticsearch document IDs are stable per aggregate.
- [ ] Version guards prevent stale events from overwriting newer state.
- [ ] Deletes have a tombstone/version strategy to prevent resurrection.
- [ ] Retries are bounded with backoff and jitter.
- [ ] Data errors route to a DLQ with a replay process.
- [ ] Bulk responses are checked item by item.
- [ ] Consumers commit offsets only after processing per chosen semantics.
- [ ] Metrics exist for outbox age, consumer lag, indexing latency, and DLQ.
- [ ] Reconciliation checks IDs/versions/checksums.
- [ ] Backfill, replay, and alias cutover plans exist for index rebuilds.
- [ ] Event schemas are versioned and replay-compatible.
- [ ] Credentials, topics, outbox tables, and DLQs are secured.
- [ ] Outage drills are practiced for database, broker, and Elasticsearch failures.

Direct dual writes easily create periods where the database and Elasticsearch diverge because two systems do not share an ordinary transaction. Transactional outbox or CDC ensures business changes are paired with durable events; idempotent consumers, aggregate versions, and reconciliation converge the system toward the authoritative state. When consistency levels, event ordering, retries, and rebuild processes are clearly designed, Elasticsearch can reliably serve search without becoming a second source of business truth.
