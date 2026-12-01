# Handling Late, Out-of-Order, and Duplicate Updates

In a **NoSQL Database** architecture built on **events** and **Change Data Capture (CDC)**, applications typically write business data to an authoritative source, then propagate changes to downstream systems: Search Indexes, Redis Caches, Materialized Views, Analytics, Notifications, or other services. This decouples synchronous dependencies and scales processing, yet does not guarantee that every event arrives on time, in order, and strictly once.

Consider a Product:

~~~text
t0  Product v40: price=100000, status=ACTIVE
t1  Source commit v41: price=120000
t2  Source commit v42: status=INACTIVE

Consumer receives:
    Event v42 first
    Event v41 afterward
    Event v41 redelivered by the broker a second time
~~~

If the consumer simply performs `SET` on whichever event arrives last, Search may regress to stale information. If the event is `StockDecreased(amount=1)` and executes twice, inventory in the read model gets over-deducted. If `ProductDeleted(v43)` was processed and then `ProductUpdated(v40)` replays, data can **resurrect after deletion**.

This lesson belongs to the **Events and CDC** chapter in **NoSQL Database**. It covers delivery fault classification, ordering scopes, event and version identity, idempotent apply algorithms, version guards, inboxes, tombstones, snapshots combined with CDC, event-time/watermarks, Java consumers, and examples with MongoDB Change Streams, DynamoDB Streams, Redis Streams, and Kafka.

**General principle:** An event may produce its **valid business effect once, according to the identity and ordering defined by the domain**. Never assume a higher timestamp means newer, or that single-delivery by a broker guarantees a target database mutates only once.

## 1. Why Do Events Not Arrive in Expected Order?

A simple path:

~~~mermaid
flowchart LR
    A["Write at source"] --> B["Outbox / CDC"]
    B --> C["Broker / Stream"]
    C --> D["Consumer"]
    D --> E["NoSQL projection"]
    D --> F["Search / Cache"]
~~~

Delays or duplicates can happen at every hop:

- The producer republishes after missing an acknowledgment.
- The network drops and retries.
- The broker delivers the event to a new consumer after a rebalance.
- The consumer processes successfully then crashes before acknowledging.
- The consumer processes multiple messages concurrently.
- One partition/shard runs faster than another.
- An event moves to a DLQ and replays later.
- Backfills/snapshots produce older records while live CDC runs.
- One region syncs slower than another.
- Clock skew causes observed timestamps not to reflect commit order.

Conclusion: **delivery**, **application**, and **business order** are three distinct problems.

## 2. Distinguishing Late, Out-of-Order, and Duplicate Events

| Phenomenon | Description | Example |
|---|---|---|
| **Late event** | Event observed late relative to a timestamp or processing window of interest | Event with eventTime 09:55 arrives at 10:20 |
| **Out-of-order delivery** | Two events received outside expected order within an ordered scope | Product v42 arrives before v41 |
| **Duplicate delivery** | Same logical event received multiple times | EventId E123 appears twice |
| **Duplicate business command** | Two requests for the same intent create distinct events/IDs | Client retries CreateOrder with a new requestId |
| **Missing event** | Event has not arrived or fell outside retention | Receive v43 without seeing v42 |
| **Replay** | Re-reading historical events intentionally or during recovery | Rebuilding projection from an older offset |
| **Concurrent conflicting updates** | Two sources modify the same entity without a shared order | Multi-region writers update price simultaneously |

These conditions can occur simultaneously, yet **have no single universal fix**. Deduplication handles duplicates; version guards prevent downgrades; gap recovery handles missing events; watermarks govern tolerance for late event-times.

## 3. Late Events Differ from Stale Events

A **late event** can still carry valid information the system has not yet seen. For instance, an order paid at 09:00 arrives at 11:00; daily revenue reporting must still count that payment under its business event-time.

A **stale event** by version may no longer represent current state. For instance, Product v40 arrives after v42. If a read model only displays the latest state, it generally must not overwrite v42 with v40.

Therefore:

- **Current-state projections:** prioritize accurate state by source version.
- **Historical event logs:** store events by identity and business time.
- **Windowed analytics:** handle late events via watermarks/allowed lateness.
- **Side-effect workflows:** deduplicate effects by business operation ID.

A system may **skip event v40 for `CurrentProduct`**, while still **recording event v40 in audit history** if it was never ingested before.

## 4. Two Clocks: Event Time and Processing Time

An event may carry timestamps:

~~~json
{
  "eventId": "e-421",
  "aggregateId": "product-101",
  "aggregateVersion": 42,
  "eventTime": "2026-11-14T09:00:00Z",
  "sourceCommittedAt": "2026-11-14T09:00:01Z",
  "publishedAt": "2026-11-14T09:00:02Z"
}
~~~

The consumer may receive it at 09:10:00.

Distinguish:

- **Event time:** business time recorded in the event.
- **Commit time:** when the source accepted the change; semantics depend on the engine.
- **Publish time:** when the event entered the broker.
- **Ingest/processing time:** when the consumer observed or processed it.
- **Apply time:** when the target projection committed the effect.
- **Visibility time:** when read APIs observe the new projection.

Timestamps may originate from different clocks. **Never compare timestamps as a global total order unless the protocol guarantees it.**

## 5. Reliable Event Envelope Format

A template:

~~~json
{
  "eventId": "evt-9d31",
  "eventType": "ProductStateChanged",
  "eventSchemaVersion": 2,
  "source": "CatalogService",
  "tenantId": "tenant-17",
  "aggregateType": "Product",
  "aggregateId": "product-101",
  "aggregateGeneration": 1,
  "aggregateVersion": 42,
  "occurredAt": "2026-11-14T09:00:00Z",
  "committedAt": "2026-11-14T09:00:01Z",
  "operationId": "cmd-8fa2",
  "payload": {
    "title": "Mechanical Keyboard",
    "priceMinor": 120000,
    "status": "INACTIVE"
  }
}
~~~

Each field plays a distinct role:

| Field | Primary role |
|---|---|
| `eventId` | Detects whether the same logical event was already received |
| `operationId` | Links multiple events to one business intent |
| `aggregateId` | Identifies the entity and ordering scope |
| `aggregateVersion` | State order within the **same aggregate** |
| `aggregateGeneration` | Distinguishes deleted and recreated entities sharing an ID |
| `eventSchemaVersion` | Version of the payload structure |
| `committedAt` | Observes commit time if supported by the source |
| `eventTime`/`occurredAt` | Event-time analytics/domain |
| Broker offset/sequence | Position within a specific stream/partition |

`eventId`, `aggregateVersion`, `schemaVersion`, and broker offsets **are not interchangeable**.

## 6. Event IDs Must Remain Stable Across Retries

If a producer sends event E and misses the acknowledgment, it may resend. If the second send generates a **new eventId**, consumers cannot recognize both messages as the same logical event using `eventId` alone.

Rule:

~~~text
One source change -> one stable eventId
Retry publish     -> same eventId
Consumer replay   -> same eventId
```

With a transactional outbox, `eventId` should be created **alongside the outbox record**, durably stored, and kept unchanged on every publisher retry.

Never allocate a new UUID every time a Kafka producer callback retries to represent the same business fact.

## 7. Event IDs and Business Operation IDs

A checkout may produce:

~~~text
operationId = checkout-K100
events:
  OrderCreated(E101)
  InventoryReserved(E102)
  PaymentRequested(E103)
~~~

These are **three distinct logical events** sharing one business intent. Therefore:

- `eventId` deduplicates each event.
- `operationId` deduplicates/tracks status of the business command.
- `aggregateVersion` protects state-change order on one aggregate.
- External payments need an idempotency key tied to the **payment intent**, not an arbitrary `eventId`.

**Message deduplication does not stop two `CreateOrder` calls from a client if they carry different eventIds.**

## 8. Ordering Is Meaningful Only Within a Scope

Ordering can exist:

- Per aggregate/entity.
- Per shard/partition.
- Per transaction log.
- Per broker partition.
- Per stream group/region.
- Per source process.
- Via a global sequencer if one truly exists.

Example:

~~~text
Product A: v10 -> v11 -> v12
Product B: v50 -> v51
```

You cannot say Product B v51 is “business-newer” than Product A v12. Versions are typically **local per aggregate**.

To avoid confusion, state explicitly in every consumer design:

~~~text
orderingKey = tenantId + aggregateType + aggregateId
orderingField = aggregateVersion
orderingGuarantee = monotonic per aggregate, single authoritative writer
```

If multiple writers operate without a shared sequencer, a different conflict policy is needed; self-assigned integer versions do not solve concurrency on their own.

## 9. Partition Keys Help Preserve Order

In a partition-ordered broker, events for the same aggregate should generally be published with the **same partition key**.

~~~text
key = "tenant-17#product-101"
event v40 -> Partition P3
event v41 -> Partition P3
event v42 -> Partition P3
~~~

A partition has log order, yet that **does not guarantee ordered consumer application** if the application:

- Dispatches messages to multiple parallel threads.
- Sends a failed message to a retry queue while continuing to process the next message.
- Mishandles rebalances/offset ACKs.
- Merges multiple distinct sources/streams.
- Replays a snapshot concurrently with a live stream.

**Broker ordering is a helpful precondition, not proof of ordered application at the target database.**

## 10. Broker Offsets Are Not Source Versions

Suppose Kafka partition P2 holds:

~~~text
offset=1000 -> Product A v11
offset=1001 -> Product B v51
offset=1002 -> Product A v12
~~~

Offsets tell the consumer where to read **inside P2**, not the individual versions of Product A or B. If a key switches partitions, offsets across two partitions cannot be compared to determine newer state.

Similarly, a CDC sequence number may only be comparable within one log/shard. To apply “latest state wins” per entity, use a **verified source order**, never comparing arbitrary offsets against versions.

## 11. Full State Differs from Delta Events

Two event payloads:

**State event:**

~~~json
{
  "eventType": "InventorySnapshot",
  "sku": "SKU-A",
  "version": 20,
  "available": 7
}
~~~

**Delta event:**

~~~json
{
  "eventType": "StockDecreased",
  "eventId": "dec-333",
  "sku": "SKU-A",
  "aggregateVersion": 20,
  "quantity": 2
}
~~~

With a **full snapshot** carrying a trustworthy version, a current-state projection can apply the newer version and discard older ones.

With **deltas**, duplicated events over-subtract; missing events leave inaccurate state; out-of-order delivery changes outcomes when operations are non-commutative. You need deduplication, gap detection, and/or rehydration from the source.

## 12. “Latest State Wins” Holds Only for a Specific Class of Use Cases

Example:

~~~text
Target ProductCard sourceVersion=42
Incoming ProductStateChanged v41
-> skip state update

Incoming ProductStateChanged v43
-> apply full state v43, with atomic guard
~~~

Preconditions:

1. Events genuinely carry the **complete state of all projected fields**, or can reconstruct them from the source.
2. Versions have reliable ordering within scope.
3. Targets apply versions atomically.
4. No intermediate event requires executing its own side effects.
5. Deletes/generations are handled explicitly.

If an event carries only a patch, skipping v42 and applying patch v43 loses fields updated in v42. Never apply latest-wins unconditionally to arbitrary `updateDescription` payloads.

## 13. Decision Table by Event Type

| Event type | Duplicate | Out of order | Missing |
|---|---|---|---|
| Full snapshot state | Skip if version already applied | Guard by version/generation | Can apply latest snapshot if fields complete |
| Partial patch | Deduplicate and check version | Buffer/request snapshot or replay in order | Do not apply if gap affects fields |
| Increment/decrement | Deduplicate by event ID + atomic effect | Depends on operation/invariant | Must replay all contributions |
| Set membership add/remove | Deduplicate and model membership semantics | Needs proper ordering/CRDT | Can corrupt membership |
| Payment/notification request | Deduplicate by operation intent | Driven by state machine | Must not drop critical side effects |
| Analytics fact | Deduplicate fact/event ID | Can arrive late and update window | Must backfill/correct if past retention |
| Delete/tombstone | Versioned idempotent delete | Prevent stale resurrection | Needs reconciliation/deletion manifest |

## 14. Version Guards at the Write Site

Scenario:

~~~text
Target v40
Consumer A prepares to apply v42, gets paused
Consumer B applies v43 successfully
Consumer A resumes and applies v42
```

An in-memory `if (targetVersion < incomingVersion)` is insufficient because the target can change after the read.

You need an **atomic conditional write/CAS at the target database**:

~~~text
if current.generation == incoming.generation:
    accept only if incoming.version > current.version
else:
    compare generation according to ownership policy
```

On equal versions, verify payload hashes/schemas or idempotency; never overwrite blindly.

## 15. Pattern for Applying a Full-State Event

Pseudocode:

~~~text
applyFullState(event):
    assertValidSchemaAndTenant(event)
    target = readProjection(event.key)

    if target missing:
        conditionalInsertIfAbsent(event)
        return

    if target.generation > event.generation:
        return STALE_GENERATION

    if same generation and target.sourceVersion > event.version:
        return STALE_EVENT

    if same generation and target.sourceVersion == event.version:
        if same canonicalDigest and schema:
            return DUPLICATE_OR_ALREADY_APPLIED
        return INTEGRITY_MISMATCH

    atomicCompareAndReplace(
        expectedTargetVersion=target.sourceVersion,
        expectedTargetGeneration=target.generation,
        incomingState=event.fullState,
        incomingVersion=event.version
    )
~~~

If `atomicCompareAndReplace` fails to match, another consumer may have just won. Re-read and re-evaluate rather than overwriting with stale state.

## 16. Not Every Event Has a `version`

A CDC feed with only:

~~~json
{
  "documentKey": { "_id": "p-101" },
  "updateDescription": {
    "updatedFields": { "status": "INACTIVE" }
  }
}
~~~

Without a `sourceVersion`, the consumer must rely on the stream's true ordering guarantees and replay/checkpoint mechanisms, or **re-read authoritative state** to build a full projection. Stamping `System.currentTimeMillis()` at the consumer and treating it as a source version is an error-prone design.

For critical aggregates, it is usually better to persist an atomically incremented version alongside source mutations, or rely on a source log position with strong enough semantics for routing/application.

## 17. Detecting Version Gaps

Target sits at v40 when event v43 arrives:

~~~text
Target lastAppliedVersion=40
Incoming partial event version=43
Missing versions: 41,42
~~~

If the event is a **patch**, the target may be missing two required changes. Options:

- Boundedly buffer v43 and wait for v41/v42.
- Fetch missing events from the source log.
- Rehydrate the latest full snapshot from the source.
- Mark the projection `NEEDS_REBUILD`.
- Enqueue the key for reconciliation.
- If unrecoverable, alert instead of silently applying bad state.

If v43 is a **self-contained full state snapshot**, many current-state views can apply v43 directly, though audits/history or side effects for v41/v42 remain separate concerns.

## 18. Bound Gap Waiting Times—Never Wait Forever

A consumer receives v43 while missing v42. It may temporarily hold v43:

~~~text
pending[key] = { v43, firstSeenAt, attempts }
```

Risks:

- v42 was actually purged from retention.
- Queued entries bloat RAM.
- A hot key gets blocked indefinitely.
- A consumer group partition stalls behind one poison message.

Required controls:

- Timeout/recovery budgets.
- Bounded pending bytes/entries per key.
- Backpressure or DLQs for unprocessable data.
- A source path to request snapshots/replays.
- Alerts on gap duration.
- Clear documentation of the impact of skipping a gap.

You cannot achieve strong guarantees merely by hoping missing events will show up later.

## 19. Deduplicating by Event ID

A consumer can store:

~~~text
ProcessedEvent:
  consumerName
  eventId
  processedAt
  payloadDigest
~~~

When the same `eventId` reappears, the consumer knows it was already processed.

However, **checking and writing the marker separately** creates a race:

~~~text
Worker A: eventId not seen
Worker B: eventId not seen
A executes increment
B executes increment
A writes processed marker
B writes processed marker
~~~

For non-idempotent effects, the marker and effect must be protected within the **same transaction/atomic boundary** or another provably safe mechanism.

## 20. The Inbox Pattern

An **Inbox** is a table/collection tracking which events a consumer has accepted for processing.

Diagram:

~~~mermaid
flowchart TD
    E["Incoming event E"] --> Tx["Begin DB transaction"]
    Tx --> I{"Inbox already contains E?"}
    I -->|"Yes"| N["Return already processed"]
    I -->|"No"| P["Insert inbox record"]
    P --> D["Apply domain/projection effect"]
    D --> C["Commit transaction"]
    C --> A["Acknowledge broker"]
    N --> A
~~~

Precondition: the inbox and data effect must live in **one transaction with appropriate guarantees**. If source/destination span different databases, use outboxes/idempotency/workflows; a Java `@Transactional` annotation does not automatically commit across two independent systems.

## 21. Atomic Deduplication for Delta Updates

Suppose an event arrives:

~~~json
{
  "eventId": "stock-dec-333",
  "sku": "SKU-A",
  "quantity": 2
}
~~~

A transactional design:

~~~text
BEGIN
  INSERT ProcessedEvent(consumerId,eventId) IF ABSENT
  IF duplicate:
      RETURN ALREADY_PROCESSED
  UPDATE StockProjection SET available = available - 2
  COMMIT
ACK event
```

In an engine supporting multi-document transactions, the unique marker insert and Stock update share a transaction. If it aborts, neither takes effect. If it commits yet the ACK is lost, redelivery hits the marker and skips.

**Never decrement stock first and write the marker in a separate transaction** when effect-once semantics are required.

## 22. Deduplication Windows Must Not Be Too Short

If an event replays after 30 days while `ProcessedEvent` markers have a 24-hour TTL, the consumer can process it again.

Compare against:

- Broker retention.
- DLQ retention and replay windows.
- Disaster recovery from snapshots.
- Maximum worker offline duration.
- Business idempotency retention.
- Privacy/data retention policies.
- Ability to rehydrate from authoritative state.

For full-state events with monotonic versions, version guards reduce the need to keep `eventId`s forever. For `INCREMENT`, `CHARGE`, and `SEND`, size idempotency retention to actual risk.

## 23. Deduplication Does Not Solve Out-of-Order Delivery

Receiving v43 then v42 involves two events with different `eventId`s:

~~~text
E43: status=INACTIVE
E42: price=120000
```

Deduplication only sees that neither has been processed. If the consumer blindly applies partial patches, the target can end up in a hybrid state that never existed in any source snapshot.

Combine:

- Idempotency.
- Ordering or version checks.
- Gap detection.
- Transformation rules.
- Snapshots/rebuilds when patches cannot be applied cleanly.

**At-least-once processing safety = no duplicate effects + no state regression + domain-appropriate gap/order handling.**

## 24. Event Deduplication Does Not Block Duplicate Business Commands

A client sends `POST /orders` once; the server commits the Order, then the response is lost. The client retries with a new request, generating a new `eventId`:

~~~text
E101 OrderCreated order-1
E102 OrderCreated order-2
~~~

The inbox views E101 and E102 as two distinct facts. To prevent duplicate orders, the source needs a **business idempotency key / unique business intent**. Message deduplication does not replace command idempotency.

## 25. At-Most-Once, At-Least-Once, and Exactly-Once

| Delivery/processing expectation | Interpretation | Risk |
|---|---|---|
| At-most-once | Does not resend along the path considered | Events can be lost |
| At-least-once | May redeliver until ACKed | Consumers may see duplicates |
| Exactly-once effect | Business effect protected once within a scope | Requires transactional/idempotent design |

“Exactly-once” must always state its **scope**: within one Kafka transaction, within one DB transaction, or end-to-end across a payment gateway? A broker with certain guarantees **does not automatically make external API calls execute once**.

## 26. Post-Commit ACKs and Recovery

A common path:

~~~text
1. Receive event E
2. Apply to target database
3. Target commits
4. ACK message/commit consumer offset
```

If a crash happens between (3) and (4), the event is redelivered—hence the need for **idempotent effects**.

If the ACK happens at (2) before the target commits and the worker crashes before (3), the message may be skipped even though no effect exists. That risks **data loss**.

No simple ACK ordering solves both loss and duplication on its own. You need transactions, inboxes, monotonic applies, and checkpointing strategies.

## 27. Kafka Offset Commits and Completion Order

A partition delivers offsets 100, 101, 102. The app processes in parallel:

~~~text
offset 100: slow
offset 101: success
offset 102: success
~~~

If the consumer commits offset past 102 as if all earlier records finished, a crash can lose processing of 100.

When processing in parallel within a partition, track **contiguous completed offsets** or an equivalent protocol. The simplest pattern for strongly ordered projections is serial per-key/per-partition processing, committing only after durable effects.

## 28. Concurrency by Key Instead of the Whole Stream

A consumer receives multiple events:

~~~text
Product A v10
Product B v50
Product A v11
Product C v30
~~~

You can process concurrently **across aggregate keys** while preserving order **within each key**.

Designs like per-key serial executors or sharded worker queues give much better throughput than serializing all events on one thread. You still must handle rebalances, worker restarts, and target version guards against residual races.

## 29. Using Full Snapshots to Recover from Gaps

If missing partial events v41/v42 cannot be retrieved, you can read full source state v43:

~~~text
Target v40
Missing patches v41,v42
Source snapshot v43 with full fields
-> conditional replace target with snapshot v43
~~~

Preconditions:

- The source read is sufficiently authoritative/fresh.
- The snapshot includes every projected field, or transforms have all dependencies.
- The projection does not need side effects/history from the missing events.
- Deletes, generations, and schemas are handled.
- Repair writes are version-guarded.

If every transition had to fire a notification, **a snapshot cannot automatically reconstruct all event-level side effects**.

## 30. Tombstones Prevent Data Resurrection

Timeline:

~~~text
Product v30 ACTIVE
Product v31 DELETED (tombstone)
Consumer apply delete v31
Delayed ProductUpdated v29 arrives
~~~

If the target hard-deletes without keeping version/generation metadata, the consumer may treat v29 as a brand-new record and re-insert it.

A tombstone marker:

~~~json
{
  "_id": "tenant-17#product-101",
  "generation": 1,
  "sourceVersion": 31,
  "deleted": true
}
~~~

blocks any event at v30 or lower within the same generation. When PII payloads must be scrubbed, retain **minimal metadata** if policy allows; never retain personal data copies indefinitely purely for technical convenience.

## 31. ABA Problems and Entity ID Reuse

If IDs are reused:

~~~text
Generation 1: Product P v100, then DELETE
Generation 2: Product P v1, created again
~~~

Comparing versions alone fails: v100 of the old entity is not “newer” than v1 of the new entity generation.

Solutions:

- Never reuse IDs, or
- Issue an authoritative, ordered `aggregateGeneration`/epoch, or
- Include generation in the identity.

Consumers compare `(generation, version)` per domain policy and block stale-generation events from overwriting newer instances.

## 32. Versions and Deletes Must Be Created Atomically with Source Mutations

A source update:

~~~text
SET Product.status=INACTIVE
SET Product.version=42
EMIT ProductChanged(version=42)
~~~

If these three steps run independently without coordination, an event can claim v42 while the source stays at v41, or the source moves to v42 while the event is lost.

Typical solutions:

- Increment version within the same source write.
- Write outbox in the same transaction/atomic scope when supported.
- Or read CDC directly from the committed log.
- Retry publishing with a stable `eventId`.
- Apply idempotently on consumers.

**Source/outbox transactions do not cover external Search or Redis**; consumers must still tolerate redelivery.

## 33. Transactional Outbox

A source transaction:

~~~text
BEGIN
  Update Order.status=PENDING, version=8
  Insert Outbox(
      eventId=E100,
      aggregateId=Order-100,
      aggregateVersion=8,
      type=OrderChanged,
      payload=...
  )
COMMIT
~~~

Publisher reads the outbox:

~~~text
Read pending event E100
Publish E100
Mark delivered when safe under publication contract
~~~

If publishing succeeds and the publisher crashes before marking, E100 may republish. **Outbox solves atomicity between source state and intent-to-publish**, not exactly-once delivery to every sink.

## 34. CDC Extracts Events from Committed Data

CDC reads changes from a database's log or stream per engine capabilities. Advantages:

- Eliminates “DB write succeeded, queue send failed” dual-write bugs.
- Events derive from committed mutations.
- Serves audits, search projections, and analytics.

Yet CDC brings challenges:

- Format and schema evolution.
- Positions/resume tokens.
- Retention/lag.
- Transaction grouping.
- Initial snapshots.
- Deletes and TTL expirations.
- Partition ordering.
- Source version/identity fields.
- Reprocessing and consumer checkpoints.

Never treat CDC as a message bus with an immutable global order across all shards and databases.

## 35. Initial Snapshots and CDC Streams

When creating a new projection, you may need to load millions of existing records while simultaneously ingesting live changes.

A race:

~~~text
Snapshot reader sees Product v40
Source updates Product v41
CDC consumer applies v41
Snapshot loader writes v40 afterward
```

If the loader overwrites unconditionally, the projection regresses. You need a sound snapshot/CDC cutover protocol or a **unified version guard** across backfill and live consumers.

General strategy:

1. Record stream positions/watermarks per source capabilities.
2. Read a consistent snapshot or execute a safe backfill algorithm.
3. Buffer/replay CDC changes from a sufficiently early point.
4. Apply snapshots and CDC with version/generation guards.
5. Verify coverage, gaps, and drift.
6. Switch to live-only once checkpoints are safe.

**Never assume a cursor scan yields a cluster-wide consistent snapshot unless the engine provides those semantics.**

## 36. Losing Resume Position After Retention Expires

A consumer stays offline longer than log retention. Old resume tokens/offsets no longer work.

At this point:

- Never jump straight to latest and claim the projection is accurate.
- Mark gap/coverage unknown.
- Rebuild/resnapshot from the authoritative source.
- Replay changes newer than the snapshot.
- Verify deletes/orphans.
- Alert when lag approaches the retention safety margin.

That is why you must monitor **oldest available log position**, consumer lag, and time-to-rebuild—not merely events/second.

## 37. MongoDB Change Streams: Scope and Checkpoints

MongoDB Change Streams observe changes on a collection, database, or deployment per capability, providing resume tokens to continue streaming within storage and support limits.

An event can contain:

- `operationType` such as insert/update/replace/delete.
- `documentKey`.
- `resumeToken`/`_id` of the change event.
- `clusterTime` and transaction metadata depending on context.
- `updateDescription` for updates.
- `fullDocument` if requested and available per semantics.
- Namespace/collection metadata.

**Resume tokens resume streams; they are not Product versions.** Never combine tokens from two arbitrary namespaces to synthesize a global total order across all entity updates.

## 38. MongoDB Change Streams: `updateDescription` Differs from Full State

An update event may look like:

~~~json
{
  "operationType": "update",
  "documentKey": { "_id": "p-101" },
  "updateDescription": {
    "updatedFields": { "status": "INACTIVE" }
  }
}
~~~

This is a **partial mutation**, not a full Product snapshot. If a consumer skipped earlier updates, it may lack title/price.

Depending on requirements:

- Replay complete ordered updates.
- Query the source to rebuild the full projection.
- Use change stream options aligned with the contract.
- Add an application-managed aggregate version.
- Reconcile whenever gaps are detected.

Never apply `updateDescription` as if it replaced the entire document.

## 39. `fullDocument: updateLookup` Is Not Always the Event-Time Snapshot

When using MongoDB Change Streams with `fullDocument: "updateLookup"` in applicable modes, the full document is fetched as of lookup time, which **can reflect a newer mutation than the event being processed**, not necessarily the exact before/after image of the original mutation.

Therefore:

- Never assume `fullDocument.version` always equals the event's version.
- An update event for v41 may arrive with a lookup showing document v43.
- For current-state projections, the latest full state can be useful if applied with guards.
- For audits/history needing event-specific before/after images, use supported pre-/post-image features and retention—do not misrely on `updateLookup`.
- When `fullDocument` is unavailable, implement fallbacks/retries per contract.

## 40. MongoDB Java: Reading a Change Stream

Illustrative Java Sync Driver example:

~~~java
import com.mongodb.client.ChangeStreamIterable;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.Document;

public final class MongoProductWatcher {
    public void consume(MongoCollection<Document> source) {
        ChangeStreamIterable<Document> stream = source.watch()
            .fullDocument(FullDocument.UPDATE_LOOKUP);

        try (MongoCursor<ChangeStreamDocument<Document>> cursor =
                 stream.iterator()) {
            while (cursor.hasNext()) {
                ChangeStreamDocument<Document> change = cursor.next();

                // 1. Identify change type + documentKey.
                // 2. Map to projection event with accurate version.
                // 3. Apply to target idempotently/conditionally.
                // 4. Persist resume token ONLY AFTER durable effect.
                processAndPersistCheckpoint(change);
            }
        }
    }

    private void processAndPersistCheckpoint(
            ChangeStreamDocument<Document> change) {
        // Pseudocode: implement per specific sink/checkpoint.
    }
}
~~~

This example omits reconnects, backoff, resume token serialization, `updateLookup` races, transaction grouping, visibility gaps, error classification, and retention. Do not use it verbatim as a production daemon.

## 41. MongoDB Change Stream Checkpoints

If a consumer:

~~~text
receive token T100
persist T100
crash before writing Search
```

on restart it resumes after T100 and **skips the effect** of T100.

A safer pattern is usually:

~~~text
receive T100
apply idempotent target
persist checkpoint T100
```

If a crash happens after apply and before checkpoint, T100 is re-read and ignored by the version guard/inbox.

If checkpoint and effect live in the same transaction-capable database, they can commit atomically when appropriate. Across two different systems, rely on **at-least-once replay + idempotency**.

## 42. MongoDB Java Projection: Optimistic Updates

Suppose the target MongoDB document is:

~~~json
{
  "_id": "tenant-17#product-101",
  "generation": 1,
  "sourceVersion": 40,
  "status": "ACTIVE"
}
~~~

A Repository receives full-state event v42. Having read target v40, it can use CAS:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

public boolean replaceIfUnchanged(
        MongoCollection<Document> target,
        String key,
        long expectedVersion,
        long incomingVersion,
        String status) {

    if (incomingVersion <= expectedVersion) {
        return false;
    }

    UpdateResult result = target.updateOne(
        and(
            eq("_id", key),
            eq("generation", 1),
            eq("sourceVersion", expectedVersion)
        ),
        combine(
            set("status", status),
            set("sourceVersion", incomingVersion)
        )
    );
    return result.getMatchedCount() == 1;
}
~~~

This illustrates the **existing-target branch** with a fixed generation to highlight CAS. Missing-target branches need conditional inserts/unique keys; `matchedCount=0` requires re-reading. For multi-field projections, replace all source-owned fields consistently per schema rather than `status` alone.

## 43. MongoDB Inbox and Projection in One Transaction

If a consumer receives delta events and both inbox and projection live in one transaction-capable MongoDB deployment:

~~~text
withTransaction:
  insert Inbox(consumerId,eventId)  // unique key
  update projection by delta
commit
ACK broker
```

If the event is already in the inbox, the callback must detect the duplicate via unique constraint/lookup and skip the delta.

Caveats:

- If a duplicate-key exception aborts the transaction, handle it outside the attempt properly.
- `withTransaction` may retry callbacks on certain errors.
- Never call email/payment APIs inside the callback.
- Pass the same `ClientSession` to both inbox and projection operations.
- Respect engine-supported isolation/transaction scope.
- Commit outcomes can be unknown; never blindly replay external effects.

## 44. DynamoDB Streams: Record Ordering and Identity

DynamoDB Streams exposes item change records with shard-scoped sequence/stream metadata within supported bounds. Events for the same item have stream ordering guarantees, yet when using Lambda, shard readers, retries, redrives, or multiple consumer paths, **applications still need idempotency and version guards** to protect sinks.

A stream record can supply:

- Item keys.
- `NewImage` or `OldImage` per `StreamViewType`.
- Sequence number within the shard.
- Event name `INSERT`/`MODIFY`/`REMOVE`.
- Approximate creation time.
- Stream ARN/shard metadata.

Never use sequence numbers as global source versions across shards or regions.

## 45. DynamoDB: Conditional Projection Updates

Suppose the source emits full state v42 and the target table stores `sourceVersion`.

Illustrative AWS SDK for Java v2 request:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

public boolean applyLatest(
        DynamoDbClient dynamo,
        String pk, String sk,
        long version, String status) {

    UpdateItemRequest request = UpdateItemRequest.builder()
        .tableName("ProductReadModel")
        .key(Map.of(
            "pk", AttributeValue.fromS(pk),
            "sk", AttributeValue.fromS(sk)
        ))
        .updateExpression("SET #s = :status, sourceVersion = :v")
        .conditionExpression(
            "attribute_not_exists(sourceVersion) OR sourceVersion < :v"
        )
        .expressionAttributeNames(Map.of("#s", "status"))
        .expressionAttributeValues(Map.of(
            ":status", AttributeValue.fromS(status),
            ":v", AttributeValue.fromN(Long.toString(version))
        ))
        .build();

    try {
        dynamo.updateItem(request);
        return true;
    } catch (ConditionalCheckFailedException alreadyNewer) {
        return false;
    }
}
~~~

This example assumes monotonic `sourceVersion` and targets updatable via `UpdateItem`. Production requires tenant/generation fields, schema/digests, delete semantics, IAM, and distinguishing `already applied` from `target ahead` via reads when needed. **Never treat `ConditionalCheckFailedException` as blindly retryable.**

## 46. DynamoDB: Deduplicating Deltas in a Transaction

If a `CreditAdded` event must increment a balance projection once, one approach uses DynamoDB `TransactWriteItems` to:

- Put a processed-event marker with condition `attribute_not_exists(pk)`.
- Update the target item with the delta in the same transaction.
- Commit together.
- ACK the stream/broker after a definite transaction outcome.

Never put two actions on the **same item** inside one `TransactWriteItems` call due to DynamoDB's restriction; use a separate marker item. Account for transaction limits, supported same-account/region scope, cancellation reasons, idempotency token windows, and unknown results.

If source and target live across regions or separate databases, a local DynamoDB transaction does not span them all.

## 47. DynamoDB Global Tables and Concurrent Updates

With multi-region writes, two regions can update the same logical item concurrently:

~~~text
Region A writes status=ACTIVE
Region B writes status=INACTIVE concurrently
```

This is not merely “events arriving out of order”; it is a **concurrent conflict**. Ordering and conflict resolution depend on Global Tables modes/versions and service behavior. Never pick the higher client timestamp as business truth.

Domain policies needed:

- Single authoritative write region per aggregate where suitable.
- Conditional writes/fencing within supported scope.
- Conflict-free/commutative merges if allowed by the domain.
- Reconciliation and audits for concurrent writes.

## 48. Redis Streams: Consumer Groups and Pending Entries

Common operations in Redis Streams:

~~~text
XADD        publish entry
XREADGROUP  read within consumer group
XACK        acknowledge processed entry
XPENDING    inspect pending entries
XAUTOCLAIM  reclaim idle pending entries
```

A consumer crashing before `XACK` leaves the message in the Pending Entries List, where it can be claimed/reprocessed. Target **idempotent effects** are required.

Redis Stream IDs identify entries within **one stream**, not a Product's business version. If a business event is `XADD`ed again with a new stream ID, consumers need a stable `eventId` inside the payload to deduplicate.

## 49. Redis Streams: Processing and ACKing

Pseudocode:

~~~text
messages = XREADGROUP(group,consumer,stream)

for message in messages:
    try:
        applyIdempotentlyToAuthoritativeTarget(message)
        XACK(stream,group,message.streamId)
    catch transient:
        do not ACK yet
        retry with backoff or allow claim
    catch invalid:
        move to DLQ/quarantine according to policy
        ACK only after durable disposition
```

Never ACK before the effect is durable. Because Redis Streams and an external NoSQL sink lack a shared atomic transaction by default, redelivery must always be handled.

## 50. Redis Caching Projections: Versioned SET

When Redis is only a read cache, event v42 can invalidate the key instead of performing a full edit:

~~~text
ProductChanged(v42):
  invalidate ProductCard tenant-17#product-101
```

If refreshing directly:

~~~text
incoming v42
cached v43 -> do not overwrite
cached v40 -> replace with v42
```

A Lua script or Redis Function can run atomic compare-and-set on the same key within supported bounds. Never run two separate `GET` then `SET` commands when defending against races.

In Redis Cluster, multi-key scripts/transactions must respect hash-slot constraints.

## 51. Kafka: Per-Partition Ordering, Not Topic-Wide

A Kafka topic has multiple partitions:

~~~text
Partition 0: A-v1, A-v2
Partition 1: B-v1, B-v2
```

Ordering within a partition is meaningful; there is no automatic global order between partition 0 and partition 1.

If the same aggregate is sent with different keys or the topic partition count changes, events can route to different partitions and lose expected ordering. Producers should use stable partition keys; consumers still need sink version guards.

## 52. Kafka Consumer Group Rebalances

When consumer A dies, its partition moves to consumer B. This can happen:

~~~text
A applied event E
A has not committed offset
B receives E again
```

This matches at-least-once processing. Targets must stay safe when B re-applies E.

If A still has an async task running after losing partition ownership, it might write late. A **version/CAS guard** at the sink blocks stale overwrites. For non-rollbackable side effects, use idempotency/fencing or a dedicated state machine.

## 53. Kafka Java: Illustrative Consumer Loop

Java pseudocode illustrating post-effect commits:

~~~java
while (running) {
    ConsumerRecords<String, Event> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, Event> record : records) {
        Event event = record.value();

        try {
            projectionService.applyIdempotently(event);
            // Once all required prior partition records finish,
            // update the safe commit position.
            checkpointManager.markProcessed(
                record.topic(),
                record.partition(),
                record.offset()
            );
        } catch (RetryableFailure ex) {
            retryCoordinator.defer(record, ex);
            // Do not commit past an unprocessed gap.
        } catch (InvalidEvent ex) {
            quarantineStore.persist(record, ex);
            checkpointManager.markDurablyDisposed(record);
        }
    }
    checkpointManager.commitContiguousPositions(consumer);
}
~~~

**This is pseudocode, not a runnable Kafka Java client**; `ConsumerRecords`, `Event`, `checkpointManager`, `retryCoordinator`, and exceptions must be implemented/imported per project. The core idea is **committing offsets only after effects commit or events reach a durable disposition**, never skipping past unfinished records.

## 54. Kafka Exactly-Once Has a Bounded Scope

Kafka offers transactional producers and exactly-once processing in suitable Kafka-to-Kafka pipelines when properly configured. However:

~~~text
Kafka input -> Java consumer -> MongoDB -> external Email
```

a Kafka transaction **does not automatically encompass MongoDB writes and Email APIs**. You still need an idempotent MongoDB sink, inbox/outbox, or equivalent protocol. Never advertise “end-to-end exactly-once” simply because Kafka enabled an idempotent producer.

## 55. Event-Time Analytics Differs from State Projections

An event:

~~~json
{
  "eventId": "purchase-100",
  "eventTime": "2026-11-14T09:55:00Z",
  "ingestTime": "2026-11-14T10:20:00Z",
  "amountMinor": 100000
}
~~~

If a dashboard computes hourly revenue by **`eventTime`**, this amount belongs to the 09:00–10:00 window, not 10:00–11:00.

If a consumer simply adds into the “current processing hour,” late events corrupt reports. Use event-time windowing, watermarks/allowed lateness, or backfills/corrections.

## 56. Watermarks Are Progress Markers, Not Exact Clock Guarantees

In stream processing, a **watermark** is an estimate/conditional commitment of event-time progress observed so far under framework semantics. It tells the system that events with event-times prior to a threshold have mostly arrived, paired with a policy for late arrivals.

Watermarks do not automatically:

- Reorder all events by source version.
- Deduplicate an event ID.
- Repair overwritten projections.
- Prove no older event will ever appear in any system.
- Replace consumer checkpoints.

A stream can pass watermark 10:00 and still receive `eventTime=09:55`; handling depends on allowed lateness and retention.

## 57. Allowed Lateness and Window Updates

Suppose analytics uses a window:

~~~text
Window: [09:00,10:00)
Watermark advanced past 10:00
EventTime=09:55 arrives at 10:20
```

Business options:

1. **Drop late events** with metrics/audits (only if accepted by the domain).
2. **Update/retract results** of the previously emitted window.
3. **Side output/quarantine** for manual backfills.
4. **Reopen/recompute** windows within an allowed horizon.
5. **Store a correction ledger** for financial reporting.

Allowed lateness should not be picked purely for memory convenience. Factor in **accuracy SLOs**, real arrival delays, and whether downstream accepts retroactive updates.

## 58. Emitted Window Results May Need Corrections

Initially:

~~~text
Revenue 09:00–10:00 = 10,000,000
```

Later a late payment of 200,000 arrives:

~~~text
Corrected Revenue 09:00–10:00 = 10,200,000
```

If the consumer emits the new total 10,200,000 and downstream adds it onto 10,000,000, the dashboard breaks. Design **upserts by window key + `resultVersion`**, or emit **retraction/correction events** with explicit semantics.

This is an **idempotent aggregate update** problem, not just “receiving late events.”

## 59. Deduplicate Facts Before Summing Totals

A payment fact has `eventId=P100`, amount 200,000. If delivered twice:

~~~text
P100 -> add 200000
P100 -> add 200000 again
```

Revenue doubles.

One solution:

- A contribution ledger storing each `paymentId`/fact ID.
- Insert contributions only if absent.
- Totals update in a matching transaction or recompute from the ledger.
- Changes/cancellations/refunds use separate events and additive rules.
- On replay, existing facts become no-ops.

Never use a **different timestamp** as an excuse to accept the same logical payment again.

## 60. Commutative Operations Help, Yet Are Not Enough

Some operations are commutative:

\[
a+b=b+a
\]

Two events adding 2 and adding 3 can apply out of order and still equal 5. However, **applying the add-2 event twice** yields 7; commutativity **does not confer idempotency**.

Similarly:

- Set union by event/member ID can be idempotent if modeled properly.
- `SET status=X` is idempotent for the same X, yet vulnerable to stale overwrites.
- `INCREMENT` is not idempotent.
- Add/remove set membership may need causal semantics.
- CRDTs handle certain concurrent merges, provided the type fits the domain.

Never turn every domain into “last write wins” merely because it is easy to implement.

## 61. When the Domain Needs Every Transition

A current-state projection needing only to know an Order is DELIVERED can skip intermediate states for display. Yet a workflow may require:

~~~text
CREATED -> PAID -> SHIPPED -> DELIVERED
~~~

An `OrderDelivered` event arriving before `OrderPaid` may not be executable while `OrderPaid`'s side effects are missing.

Distinguish:

- **State materialization:** final result for reads.
- **Workflow orchestration:** preconditions/postconditions and side effects.
- **Audit:** every transition.
- **Notifications:** may require sending each notification once.

A version guard “accept v4, skip v2/v3” may be valid for a read card yet **wrong for workflows requiring payment, shipment, and complete audits**.

## 62. Cross-Aggregate Events with Causal Dependencies

Example:

~~~text
CustomerCreated(C1)
OrderCreated(O1, customerId=C1)
~~~

The two events may sit on different topics/partitions, so the Order consumer receives its event before Customer exists.

No shared source version orders everything. Design options:

- Order consumer creates a placeholder or stores a bounded pending reference.
- Retry with backoff and dead-letter when dependencies stay missing.
- Use a saga/orchestrator to coordinate progress.
- Place facts in the same transactional envelope when supported by the engine.
- Allow eventual referential integrity with periodic reconciliation.
- Ensure idempotency when events reprocess after dependencies appear.

Never block a partition forever just because a secondary entity has not materialized yet.

## 63. Multi-Writer: Scalar Versions May Not Resolve Conflicts

Suppose two regions write the same entity:

~~~text
Region A: version=10, status=ACTIVE
Region B: version=10, status=INACTIVE
~~~

Equal versions with different content represent a concurrent conflict—not a duplicate, and with no obvious “earlier arrival is right.”

You need:

- Single-writer authority or ownership epochs.
- Strong enough transaction/consensus mechanisms.
- Vector clocks / dotted version vectors if the model fits.
- CRDTs when the domain allows merges.
- Auditable conflict resolution rules.
- Human intervention when safe automated merges are impossible.

**Newer timestamps** can be a valid LWW policy for some fields, yet never protect account balances, approvals, or payment states on their own.

## 64. LWW Can Lose Updates

A “last-write-wins by timestamp” policy:

~~~text
A updates address to X at clock 10:00:01
B updates address to Y at clock 10:00:02
~~~

If clocks on A and B skew, timestamp order may contradict causal order. Worse, LWW picks one winner and **discards the other change**.

LWW may suit some preference fields, whereas counters, ledgers, inventory, and workflow transitions require explicit domain merges or coordination.

## 65. Schema Evolution and Late-Arriving Events

A newer consumer version may receive an event produced under an older schema:

~~~text
E100 schemaVersion=1, field price
E200 schemaVersion=2, fields amountMinor + currency
~~~

Consumers need:

- A schema registry / version handling per system.
- Upcasters or compatibility mappings.
- Domain-meaningful defaults.
- Tests with historical events.
- No new serializers guessing wrong currency units.
- Routing/filtering when obsolete schemas are retired.
- Quarantine and alerts instead of corrupting projections.

A late event can carry both **stale business state and an old schema**—two distinct problems.

## 66. Duplicate Event IDs with Different Payloads Signal Integrity Issues

If two messages share `eventId=E100` yet carry different payloads:

~~~text
E100 amount=100000
E100 amount=900000
```

Never pick the first-arriving message silently. The producer may have misreused an ID, mutated payloads post-publish, or corrupted data.

Inboxes can store `payloadDigest`/`schemaVersion` to detect:

- Same ID + same digest → duplicate.
- Same ID + different digest → **integrity mismatch**, quarantine/alert.

Never log raw PII or payment credentials to prove mismatches; log digests and metadata.

## 67. Poison Events and Unbounded Retries

An unparseable-schema event fails even after a million retries. A consumer retrying the same record forever stalls the entire partition.

Classification:

| Failure | Example | Handling |
|---|---|---|
| Transient | MongoDB timeout | Bounded retry/backoff |
| Dependency not ready | Customer projection missing | Bounded defer, snapshot/reconcile |
| Duplicate | Event ID already in inbox | ACK/no-op |
| Stale version | Incoming v40, target v42 | ACK/no-op for state projections |
| Gap | Incoming patch v43, target v40 | Buffer/replay/rebuild |
| Schema invalid | Missing required field | Quarantine/DLQ |
| Integrity conflict | Same ID, different payload | Alert/quarantine |
| Business rejection | Invalid state transition | Domain disposition, no blind retry |
| Unknown commit | Response lost after write | Reconcile/idempotency before replay |

A DLQ also needs retention, ownership, and a redrive procedure. Never let a DLQ turn into an unmonitored trash bin.

## 68. Retries and Backoff

When a NoSQL sink throttles or times out:

- Respect driver retryability signals.
- Use exponential backoff + jitter.
- Cap max attempts and total deadlines.
- Enforce per-key/partition concurrency limits.
- Never ACK before durable effect/disposition.
- Never generate a new `eventId` on retries.
- Prevent multi-layer retries from multiplying load uncontrollably.
- Still enforce version/inbox guards during delayed replays.

Never retry a stale event as if waiting longer will make it newer.

## 69. Backpressure to Protect Both Source and Sink

If CDC emits 50,000 events/s while Search indexes only 10,000/s, backlogs grow. Options:

- Scale consumers/sinks if the bottleneck allows.
- Batch writes by routing key/partition policy.
- Coalesce full-state updates per key when the business permits.
- Bound load/concurrency.
- Split hot partitions or revise key design if needed.
- Reduce refresh/reindex costs.
- Alert as lag nears retention thresholds.
- Prioritize deletes/security events per policy.

Never arbitrarily coalesce `PaymentCaptured` or `BalanceIncremented`: every individual fact can matter.

## 70. Event Coalescing Is Only Safe for Self-Contained State

A Product mutates:

~~~text
v40 title=A
v41 title=B
v42 title=C
```

If Search only needs the newest title, updates can coalesce into full snapshot v42, provided source versions and delete semantics hold.

However, an event stream:

~~~text
v40 StockDecreased 1
v41 StockDecreased 2
v42 StockIncreased 1
```

cannot discard v40/v41 if v42 only carries delta `+1`. Coalescing requires computing the **net contribution** across all facts or using an authoritative full-state snapshot.

## 71. Reconciliation After Replays

A consumer can “read the whole topic” and still end up with a wrong projection due to:

- Events lost past retention.
- Historical mapping bugs.
- Skipped writes whose checkpoints still advanced.
- Deletes lacking tombstones.
- Manual edits on the target.
- Incomplete schema migrations.
- Version guards using the wrong scope.

Run **periodic source-to-target comparisons** and **target-to-source reverse orphan scans** where fitting. Compare source versions, generations, schemas, and canonical digests to detect drift; repair via conditional writes that never downgrade.

Reliable event processing and reconciliation are two complementary layers.

## 72. Handling Deletes After Hard-Deletes at the Source

The source hard-deleted an entity while the target still holds a record. Without a tombstone or deletion manifest, a source `GET` returning `NOT_FOUND` may not be sufficient proof to auto-delete because of:

- Stale/inconsistent read replicas.
- Wrong tenant/key mappings.
- Source unavailability.
- Entity migrations.
- Key recreation under a new generation.

Require authoritative deletion evidence and clear retention policies. For PII, prioritize meeting deletion deadlines and preventing event replays from resurrecting payloads.

## 73. Security and Tenant Context on Events

An event:

~~~json
{
  "tenantId": "tenant-17",
  "aggregateId": "order-100",
  "eventType": "OrderStatusChanged"
}
~~~

Consumers must verify:

- The event origin is authenticated/authorized.
- Tenant namespace is part of keys or routing.
- Tenant A events never update Tenant B projections.
- Event payloads cannot grant unauthorized permissions to others.
- Schema/size/input validation defends against malicious payloads.
- PII is encrypted/stored/traced per policy.
- Secrets never leak into DLQ payloads or plain logs.
- Replay tools enforce access control and auditing.

**Complete ordering keys usually include tenant + aggregate type + ID**, not raw `orderId` alone.

## 74. Tracing an Event Across Stages

A tracing envelope might record:

~~~json
{
  "eventId": "E42",
  "operationId": "checkout-K100",
  "source": "OrderService",
  "aggregateId": "order-100",
  "aggregateVersion": 42,
  "brokerPartition": "P2",
  "brokerOffset": "1001",
  "attemptNo": 2,
  "applyOutcome": "SKIPPED_STALE",
  "latencyMs": 31
}
~~~

Never log raw sensitive data. Because `aggregateId` has high cardinality, keep it in access-controlled logs/traces rather than Prometheus labels for every key.

## 75. Key Metrics

| Metric | What it measures |
|---|---|
| `eventsReceived` | Messages received |
| `eventsApplied` | Effects committed |
| `eventsDuplicate` | Repeated `eventId`s seen |
| `eventsStaleSkipped` | Rejected due to lower version |
| `eventsOutOfOrder` | Versions arriving out of expected order |
| `versionGapCount` | Gaps detected |
| `gapRecoveryAge` | Time taken to recover |
| `inboxConflictCount` | Marker conflicts/deduplications |
| `sameVersionDigestMismatch` | Integrity issues |
| `tombstoneResurrectionPrevented` | Stale events blocked post-delete |
| `consumerLagSeconds` | Delay between source/stream and sink |
| `oldestUnprocessedAge` | Oldest backlog item |
| `cdcRetentionMargin` | Time remaining before losing resumability |
| `projectionDriftCount` | Divergence from source |
| `retryCount` | Backoffs/retries |
| `dlqBacklog` | Unresolved poison events |
| `windowLateEventCount` | Late event-time arrivals |
| `windowCorrectionCount` | Retroactively updated analytics results |
| `projectionApplyP95/P99` | Processing latency |
| `unknownWriteOutcomeCount` | Commits requiring reconciliation |

Do not assume `received == applied` is mandatory: duplicate/stale events validly become no-ops.

## 76. Measure Lag on the Right Segments

Break lag into segments:

~~~text
Source commit -> broker published
Broker published -> consumer received
Consumer received -> target committed
Target committed -> read visible
```

A system with tiny consumer lag yet large Search refresh delay still serves stale results to users.

Measure using trustworthy source timestamps/versions and reliable comparisons—never subtract timestamps across unsynchronized clocks and claim millisecond precision.

## 77. Do Not Alert Solely on Rising Duplicate Counts

Duplicates can be normal under at-least-once delivery. More critical alerts:

- Duplicate effects corrupting data.
- Version gaps unresolved within deadlines.
- Lag approaching retention windows.
- Unprocessed DLQ backlogs.
- Same-ID / digest mismatches.
- Stale events resurrecting deleted records.
- Stale-write guards bypassed.
- Projection drift exceeding SLOs.
- Broken correctness invariants.

A new deployment can spike duplicates due to rebalances; investigate it rather than immediately assuming data loss.

## 78. Test: Duplicate Delivery

Setup:

~~~text
Initial projection: credits=10
Event E100: CreditAdded(amount=5)
Deliver E100 twice, even concurrently
```

Assert:

- Final credits=15, not 20.
- Inbox/dedup marker accurate.
- Concurrent workers do not both apply the delta.
- ACKs/retries drop no events.
- Metrics record duplicate counts.
- Same event ID with a different payload gets quarantined.

## 79. Test: Out-of-Order Full State

Setup:

~~~text
Initial Product target v40
Deliver v43 first, then v41, then v42
```

Assert:

- Final target is v43.
- v41/v42 do not downgrade.
- Same-version duplicates are no-ops.
- Digests/schemas are valid.
- Business side effects are not skipped if the use case truly requires per-event processing.

## 80. Test: Gaps in Partial Patches

Setup:

~~~text
Target v40
v41 updates price
v42 updates title
Deliver v43 updates status without v41,v42
```

Assert:

- Consumer does not silently claim full state when fields are missing.
- Gap detection triggers.
- Replay/snapshot rebuild runs.
- Event v43 processes after recovery or reaches a durable disposition.
- No infinite loop if v41/v42 expired retention.

## 81. Test: Delete and Replay

Setup:

~~~text
Source Delete v44
Target gets tombstone v44
Replay ProductUpdate v40
```

Assert:

- No resurrection.
- Target/metadata preserves appropriate generation and `sourceVersion`.
- PII payloads do not return.
- Event v40 ACKs/no-ops rather than retrying forever.

## 82. Test: Crash After Apply Before ACK

Setup:

~~~text
Consumer receives E100
Target commit succeeds
Kill consumer before ACK
Restart, broker redelivers E100
```

Assert:

- Effect does not apply twice.
- Consumer ACKs after detecting the duplicate.
- Final checkpoint advances.
- No other events are lost when committing offsets.

## 83. Test: Snapshot and Live Event Race

Setup:

~~~text
Snapshot reader loads Source v40
Live consumer applies v41
Snapshot reader tries write v40 after
```

Assert:

- Target stays at v41.
- Backfill and live updaters share the same guard.
- Newer schema generations are not overwritten.
- Coverage/cutover checkpoints are accurate.

## 84. Test: Late Event-Time Arrival

Setup:

~~~text
Window [09:00,10:00)
Watermark passes 10:00
Event E100 has eventTime 09:55 and arrives 10:20
```

Assert per business policy:

- If within allowed lateness: window update/retraction succeeds.
- If beyond: side output/backfill or audited drop.
- Event E100 is not double-counted on replay.
- Downstream does not double-add a corrected total.

## 85. Test: Concurrent Consumers and Rebalances

Have two consumers receive or overlap processing of one aggregate after a rebalance:

~~~text
A: event v42 slow
B: event v43 fast
A commits late
```

Assert final target is v43, not v42. For deltas, event IDs and transaction guards ensure effect-once. Never commit offsets past unprocessed records.

## 86. Test: Same ID with Different Payload

Same `eventId`, two payloads with different amounts.

Assert:

- Second payload is not silently ignored as a normal duplicate.
- Integrity conflict quarantined.
- No PII/plain secrets logged.
- Traces/audits pinpoint the producer bug source.

## 87. Test: Expired Log Retention

Simulate a long consumer outage so the resume token expires.

Assert:

- Does not jump straight to live and claim valid data.
- Triggers snapshot/rebuild.
- Replays post-snapshot changes.
- Verifies deletes/orphans.
- Alerts and metrics report the coverage gap.

## 88. Exercise A — Out-of-Order Updates

Target is v10. Consumer receives full snapshot v12 before v11.

**Question:** Should v11 be written after v12?

**Solution hint:** Not for a current-state projection. Target version guards block downgrades, provided v12 contains all fields and versions are reliably ordered.

## 89. Exercise B — Duplicate Deltas

Stock projection=10. Event `Decrement(2)` arrives twice.

**Question:** Is comparing for a strictly higher version enough?

**Solution hint:** Event/delta semantics must be explicit. Deduplicate `eventId` and protect the effect atomically; never subtract 2 twice.

## 90. Exercise C — Version Gap

Target is v5; patch v8 arrives.

**Question:** Can it apply immediately?

**Solution hint:** Usually unsafe if v6/v7 updated fields that must be preserved. Buffer/replay or rebuild from a full snapshot.

## 91. Exercise D — Full Snapshot

Target is v5; full Product snapshot v8 arrives.

**Question:** Must it wait for v6/v7?

**Solution hint:** Possibly not for a current-state view if v8 is self-contained, versions are authoritative, and intermediate events had no required side effects/history.

## 92. Exercise E — Broker Offsets

Kafka P0 offset 100 for Product A and P1 offset 200 for Product B.

**Question:** Can we conclude Product B is newer than A?

**Solution hint:** No. Offsets are per-partition and are not horizontally comparable entity versions.

## 93. Exercise F — Timestamps

Region A `eventTime` 10:01, Region B `eventTime` 10:02 with skewed clocks.

**Question:** Does picking the larger timestamp preserve all business invariants?

**Solution hint:** No; you need source ordering, conflict ownership, domain merges, or coordination.

## 94. Exercise G — ACK Before Commit

Consumer ACKs E1 then crashes before updating MongoDB.

**Question:** What is the risk?

**Solution hint:** Lost effect because the broker may not redeliver. ACK after durable commit/disposition alongside idempotency.

## 95. Exercise H — Commit Before ACK

Consumer writes to DB successfully then crashes before ACK.

**Question:** What is the risk and defense?

**Solution hint:** Broker redelivers the event; defend with inbox, monotonic updates, and idempotent consumers.

## 96. Exercise I — Delete Followed by Stale Update

Product deleted at v20. Update event v17 arrives afterward.

**Question:** How do you prevent resurrection?

**Solution hint:** Tombstone/version/generation guards with retention matching the replay window.

## 97. Exercise J — Inbox and Effect in Separate Transactions

Consumer writes `ProcessedEvent` marker and commits; crashes before incrementing counter.

**Question:** What happens?

**Solution hint:** Replay sees the marker and skips, losing the effect. Marker and effect must share an atomic transaction or equivalent protocol.

## 98. Exercise K — Kafka Rebalance

A applies offset 100 then crashes before commit; B receives 100 again.

**Question:** Is this a broker bug?

**Solution hint:** Not by default; that is normal at-least-once behavior. Consumers must be idempotent.

## 99. Exercise L — Mongo `updateLookup`

Change stream event v41 receives `fullDocument` containing v43 state.

**Question:** Can we call that the exact after-image of v41?

**Solution hint:** No. `updateLookup` can return newer state. Use appropriate semantics for audits and version guards for current-state projections.

## 100. Exercise M — Redis Stream IDs

Producer `XADD`s the same business event twice, generating two distinct stream IDs.

**Question:** Do stream IDs deduplicate like a stable `eventId`?

**Solution hint:** Not sufficient; payloads need a stable logical `eventId`, or another source contract guard.

## 101. Exercise N — EventTime Windows

Payment event occurred at 09:55 yet arrived at 10:20.

**Question:** Which hourly revenue bucket does it belong to?

**Solution hint:** Under event-time reporting, `[09:00,10:00)`; handle late arrivals/corrections per policy.

## 102. Exercise O — Aggregate Retractions

Dashboard emitted 1 million total; after a late event it recomputed 1.2 million. Downstream added 1.2 million on top.

**Question:** What went wrong?

**Solution hint:** Confused “new total” with “delta.” Use upserts keyed by window/version or explicit correction/retraction semantics.

## 103. Exercise P — Two Source Versions

Search Card holds Product v10 and Inventory v400. Product event v11 arrives.

**Question:** Should Product v11 be dropped because 11 < 400?

**Solution hint:** No. Each owner/stream has its own version; compare Product v11 against Product v10.

## 104. Exercise Q — Same ID, Different Payload

Two messages share E100 yet carry different prices.

**Question:** Is simply dropping the second message enough?

**Solution hint:** No. That is an integrity mismatch or producer bug; alert/quarantine and verify owner/version.

## 105. Exercise R — Deduplication TTL

`ProcessedEvent` TTL is 1 day, broker retains messages 7 days, and a replay runs after 4 days.

**Question:** What is the hazard?

**Solution hint:** Dedup markers expired, so deltas can re-run. Align retention/strategy with the replay horizon.

## 106. Exercise S — Lost Partial Patch

Consumer sees the new `status` yet missed the earlier `price` patch.

**Question:** Does the target have enough data to build a complete Search Card?

**Solution hint:** Uncertain; replay the gap or fetch a full authoritative snapshot.

## 107. Exercise T — Source Hard Delete vs. Timeout

Source `GET` times out while Search still has the record.

**Question:** Should the target delete immediately?

**Solution hint:** No. Timeouts are not authoritative deletion proof; retry/quarantine and consult tombstones/deletion manifests if available.

## 108. Exercise U — Concurrent Region Writes

Two regions emit the same version with conflicting payloads.

**Question:** Can a version guard pick the right winner?

**Solution hint:** No. You need a conflict resolution policy/ownership protocol or domain merge.

## 109. Exercise V — Multi-Thread Reordering

Broker delivers offsets 100, 101, 102 in order, yet a Java worker pool finishes 102 before 100.

**Question:** Did broker ordering protect the target?

**Solution hint:** Not yet. Enforce per-key serial apply, target guards, and contiguous-only checkpoints.

## 110. Exercise W — Choosing an Audit Strategy

Read projection needs only the latest Order state, while auditing needs every transition.

**Question:** Can both use “apply highest version only”?

**Solution hint:** No. Audits must preserve every fact/ID and ordering semantics; current-state cards can use full latest snapshots.

## 111. Event and CDC Processing Design Checklist

1. Does the event carry **full state, a patch, a delta, or a business fact**?
2. Is `eventId` stable across retries/replays?
3. Is `operationId` for business intent separated from `eventId`?
4. Are `tenantId`, `aggregateId`, `generation`, and version scope clear?
5. Does version increment atomically with source mutations?
6. Within which key/partition/log is ordering guaranteed?
7. Are broker offsets ever confused with source entity versions?
8. Does the consumer apply concurrently within the same key?
9. Is gap detection active when receiving patch v43 after v40?
10. Do gaps have recovery budgets, snapshot/replay paths, and alerts?
11. Do full snapshots genuinely include all source-owned fields?
12. Does the target use atomic conditional writes/CAS to block downgrades?
13. Are same-version / different-digest conflicts triaged separately?
14. Do deletes carry tombstones/version markers blocking resurrection?
15. Are ID reuse / generation / ABA risks addressed?
16. Do inbox dedup markers and non-idempotent effects commit atomically in the same scope?
17. Does dedup retention cover log/DLQ/replay horizons?
18. Do acknowledgments/checkpoints advance only after durable applies/dispositions?
19. Does async processing track contiguous offsets?
20. Do initial snapshots guard against races with live CDC?
21. Do consumers detect expired log retention and resnapshot?
22. Are event-time, ingest-time, and source version clearly separated?
23. Do watermarks and allowed lateness match business reporting policies?
24. Do window corrections use idempotent/versioned upserts?
25. Does multi-writer concurrency have a domain conflict policy?
26. Does schema evolution test historical events and upcasters?
27. Do poison events have DLQs/quarantine and redrive procedures?
28. Do retries have bounded backoff, jitter, and backpressure?
29. Are data owners, tenants, security, and PII protected during replays?
30. Are metrics tracking lag, duplicates, stale skips, gaps, DLQs, and integrity mismatches?
31. Does reconciliation compare source/target and run reverse orphan scans?
32. Have you tested concurrent duplicates, reordering, missing patches, tombstones, crash/ACKs, snapshot/live races, and retention expiry?
33. Do external side effects have stable idempotency keys and dedicated workflows?
34. Do exactly-once promises explicitly document **scope** and failure models?

## 112. Illustrative Event-Processing Contract

~~~yaml
pipeline: ProductStateProjection
sourceOfTruth:
  owner: CatalogService
  key: tenantIdAndProductId
  version: monotonicPerAggregate
event:
  logicalId: stableEventId
  identity:
    - tenantId
    - aggregateType
    - aggregateId
    - aggregateGeneration
  schemaVersion: required
  payloadType: fullState
  businessTime: occurredAt
delivery:
  guarantee: atLeastOnce
  orderingScope: perAggregateKeyWithinPartition
  retries: boundedWithBackoffAndJitter
processing:
  applyPolicy: incomingVersionGreaterThanTarget
  sameVersionSameDigest: noOp
  sameVersionDifferentDigest: quarantine
  staleEvent: acknowledgeWithoutDowngrade
  sourceVersionGap:
    fullState: allowedForCurrentStateOnly
    patch: replayOrRebuild
  parallelism: perKeySerial
  checkpoint: afterDurableEffect
  unknownOutcome: reconcileBeforeReapply
delete:
  tombstone: versioned
  staleResurrection: reject
  generation: requiredIfIdsReused
snapshot:
  bootstrap: snapshotPlusCDC
  cutover: supportedWatermarkAndVersionGuard
  retentionGap: resnapshotAndVerify
observability:
  - appliedEvents
  - duplicateEvents
  - staleSkipped
  - versionGaps
  - sameVersionDigestMismatch
  - oldestUnprocessedAge
  - consumerLag
  - dlqBacklog
  - projectionDrift
tests:
  - duplicateDelivery
  - outOfOrderFullState
  - missingPatch
  - lostAckAfterCommit
  - tombstoneThenOldUpdate
  - backfillAndLiveRace
  - retentionExpired
  - eventTimeLateCorrection
~~~

This is an **architectural documentation template**, not a configuration automatically enforced by MongoDB, DynamoDB, Redis, Kafka, or any Java framework. Guarantees must be implemented across drivers, source schemas, consumers, and database sinks.

## 113. Contract Template for Analytics vs. Current-State Views

~~~yaml
pipeline: RevenueByHour
event:
  type: PaymentCaptured
  identity: stablePaymentFactId
  eventTimeField: capturedAt
window:
  type: tumbling
  duration: oneHour
  allowedLateness: accordingToBusinessSlo
  beyondLateness: correctionLedgerOrBackfill
effect:
  deduplication: factId
  aggregateKey: tenantAndHourAndCurrency
  updateSemantics: versionedUpsertOrRetraction
  cannotSkipIntermediateFacts: true
sink:
  checkpointAfterDurableCommit: true
  consumerRetrySafe: true
observability:
  - lateEventCount
  - correctedWindowCount
  - duplicateFactCount
  - unreconciledContributionCount
~~~

Both YAML specs show **different policies for the same late/duplicate-event problem**: a Product Card may only need the newest snapshot version, whereas revenue must account for every payment fact and support retroactive updates.

## 114. Conclusion

Late, out-of-order, and duplicate updates are **normal operating conditions to plan for** when using CDC, event streams, and NoSQL read models. The hard part is not merely receiving another message—it is ensuring that message neither corrupts target state nor re-executes an already-completed effect.

Keep these distinctions sharp:

- **Late by event-time** does not automatically mean **stale by source version**.
- **EventId deduplication** does not solve **ordering** or **duplicate business commands** on its own.
- **Version guards** suit **full-state projections**, whereas **deltas/patches** may require complete replays.
- **Watermarks** govern event-time windows; they do not fix source ordering.
- **Post-commit ACKs** permit redelivery; consumers must be idempotent.
- **Tombstones/generations** block stale events from resurrecting deleted data.
- **Snapshot+CDC cutovers** must defend against races and prove coverage during backfills.
- **Exactly-once** is meaningful only within a designed scope, never extending automatically to external side effects.

> **A sound consumer does not ask “did this message just arrive?”, it asks “which fact is this, which history does it belong to, has it already applied, is it still valid against the current version, and how does it affect business invariants?”**

When source ownership, event identity, ordering scopes, checkpoints, and idempotent target writes are clearly defined, a NoSQL pipeline can **converge safely** despite late, duplicate, or out-of-order messages—while use cases needing every historical event get dedicated replay and correction mechanisms instead of hiding under a naive latest-wins rule.
