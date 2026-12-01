# Data Deletion Flows, Tombstones, and Log Retention

## 1. Introduction: deleted records reappearing

An e-commerce system uses NoSQL as its primary data store, Change Data Capture (CDC) streams changes into Kafka, and downstream consumers build read models for Search and Analytics:

~~~text
                        +--> Search Index
                        |
Orders NoSQL --> CDC --> Kafka --> Analytics NoSQL
                        |
                        +--> Notification/Other Consumer
~~~

At 10:00, a user deletes a shipping address. The source database commits the delete. CDC emits the change and the Search consumer removes it from the index. However, the Analytics consumer is offline; it reconnects only after part of the log has expired past retention.

When that happens, the following sequence can occur:

~~~text
10:00  Source: DELETE address:42
10:00  CDC: emits delete event
10:01  Search: removes address:42
10:01  Analytics: offline
Day 3  Kafka/CDC log: part of history was purged
Day 4  Analytics: restarts from an old snapshot or expired checkpoint
       -> never sees the delete event
       -> keeps or resurrects address:42
~~~

If you check only the source database, the deletion succeeded. Across the whole system, however, the record still lives in a read model. If it contains personal data, the fallout also violates security and data erasure obligations.

This lesson, **“Data Deletion Flows, Tombstones, and Log Retention,”** belongs to the **“Events and CDC”** chapter in the **Database No SQL** module.

The core lesson is: **deleting a row or document at the source does not mean every replica and downstream projection automatically knows to delete it**, especially when events are lost, delayed, compacted, or replayed from old snapshots.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish business deletes, soft deletes, physical deletes, database tombstones, CDC delete events, and Kafka tombstones.
2. Explain why CDC records must carry sufficient identity, version ordering, and explicit deletion semantics.
3. Explain the differences among `retention.ms`, `delete.retention.ms`, log compaction, oplog/stream retention, and backup retention.
4. Design consumers that apply deletes idempotently without resurrecting data from late or replayed events.
5. Analyze deletion and CDC behavior across MongoDB, DynamoDB, Cassandra, Redis, and Kafka/Debezium.
6. Calculate allowable consumer downtime and catch-up backlog before replayability is lost.
7. Coordinate snapshots and CDC streams when rebuilding a read model.
8. Design approaches for TTL expiration, privacy deletion, index cleanup, and deletion audits.
9. Implement Java handlers with version checks and logical tombstones in projections.
10. Design runbooks, fault-injection tests, and metrics proving how far deletions actually propagated.

---

## 2. Six types of “deletion” that must not be equated

| Concept | Target | Meaning | Risk if misunderstood |
|---|---|---|---|
| **Business delete** | Domain entity | User or system requests ending use of the data | Event expresses intent; physical purge may not have occurred yet |
| **Soft delete** | Document/row | Sets `deleted=true`, possibly retaining fields | Consumers still expose data if filters are missed |
| **Physical delete** | Storage record | Removes the record from normal read paths | Copies may remain in logs, backups, and replicas |
| **DB tombstone** | Storage engine | Metadata marking data deleted for reconciliation/compaction | Premature GC can resurrect stale data |
| **CDC delete event** | Event stream | Notification of a delete mutation from the source | Consumers may skip, misparse, or receive it late |
| **Kafka tombstone** | Log-compacted topic | Message with a **key** and **null value** clearing the key's value during compaction | Consumers treat `null` as a parse error or retain stale state |

**There is no single “universal tombstone” across the entire stack.** A Cassandra tombstone is Cassandra's storage mechanism, whereas a Kafka tombstone is a null-valued record for log compaction. Both serve related ends, yet differ in retention, purging, and protocol.

### 2.1. Business delete example

~~~json
{
  "eventType": "CustomerAddressRemoved",
  "eventId": "evt-delete-9001",
  "tenantId": "tenant-7",
  "addressId": "address-42",
  "sourceVersion": 18,
  "occurredAt": "2026-11-14T09:30:00Z",
  "reasonCode": "USER_REQUEST"
}
~~~

This is a **meaningful domain event**. It can reside in an outbox, follow schema versioning, and carry metadata; it is not merely a raw Kafka tombstone.

### 2.2. Physical delete example in NoSQL

~~~javascript
db.addresses.deleteOne({
  tenantId: "tenant-7",
  _id: "address-42"
});
~~~

When the command succeeds, the document leaves the collection under the chosen write semantics. Yet a search index fed by CDC **does not automatically know** the document vanished unless it receives and applies the corresponding signal.

### 2.3. Kafka tombstone example

~~~text
Topic: address-compacted
Key:   tenant-7|address-42
Value: null
~~~

This indicates that the latest value for that key has been marked deleted in the compacted topic. It differs from a JSON event carrying `"operation":"DELETE"` with a non-null payload.

### 2.4. Cassandra tombstone example

In Cassandra, a delete mutation writes a marker/tombstone so replicas, reads, and compaction know not to restore stale values. Never confuse a Cassandra tombstone with a null-valued Kafka message.

---

## 3. Distinguishing logical deletion, hiding from reads, and physical purge

An entity can transition through multiple stages:

~~~mermaid
flowchart TD
    A["ACTIVE"] --> B["DELETE_REQUESTED"]
    B --> C["LOGICALLY_DELETED"]
    C --> D["CDC/Outbox DELETE emitted"]
    D --> E["Read models and indexes updated"]
    E --> F["Physical purge / retention cleanup"]
    F --> G["Backups and archives reconciled by policy"]
~~~

Depending on domain and compliance rules, some steps may merge or retaining payloads post-request may be forbidden. This diagram is an **illustrative operational model**, not a universal legal workflow for every dataset.

### 3.1. Soft delete

Example:

~~~json
{
  "_id": "address-42",
  "customerId": "cus-9",
  "deleted": true,
  "deletedAt": "2026-11-14T09:30:00Z",
  "version": 18
}
~~~

Pros: easy to retain version numbers, detect stale replay/restores, and synchronize downstream. Cons: data remains on disk; every query and index must exclude deleted documents, and privacy policies may forbid retaining payloads.

### 3.2. Physical purge

Physically deleting the source document may need to wait until events or outbox records are durably captured. If purged **before CDC or outbox captures the change**, downstream consumers may never see the signal.

### 3.3. Hiding from UI is not deleting from the system

An API returning `404` because of a `deleted=true` filter does not erase the object from storage, backups, CDC logs, or analytics exports. Define the explicit **deletion scope**: source, replicas, caches, indexes, archives, durable event logs, and derived copies.

### 3.4. Do not infer retention policy from a `deletedAt` field name

Having a deletion timestamp neither enforces a TTL automatically nor proves all copies are purged. Implement explicit cleanup mechanisms, telemetry, and verification evidence.

---

## 4. Why a Delete event must carry enough context for downstream handling

A delete event should answer:

1. **Which entity was deleted?** Full tenant/entity key.
2. **Which entity version?** Version/generation so newer incarnations are not deleted by mistake.
3. **Who is the authoritative source?** Producer, stream, or aggregate owner.
4. **Is the delete committed?** Mere intent or a committed mutation?
5. **Can the delete be redelivered?** Event ID and retry semantics.
6. **Is it a temporary deactivation, soft delete, or purge?** Business semantics.
7. **Does it involve personal data?** Avoid leaking unnecessary PII inside events.
8. **How do consumers handle an unknown entity?** Idempotent deletion without needing before-images.
9. **What is its order relative to creates/updates?** Per-key ordering/versioning.
10. **What if history is lost?** Rebuilding from authoritative sources or a tombstone ledger.

### 4.1. Illustrative envelope

~~~json
{
  "eventId": "evt-901",
  "eventType": "CustomerAddressDeleted",
  "schemaVersion": 2,
  "tenantId": "tenant-7",
  "entityId": "address-42",
  "entityGeneration": 3,
  "sourceVersion": 18,
  "operation": "DELETE",
  "committedAt": "2026-11-14T09:30:00Z",
  "source": "customer-service",
  "payload": {}
}
~~~

Keeping `payload` empty is intentional: consumers can delete by key without re-emitting private home addresses. These fields illustrate a sample design, not a fixed standard across all CDC engines.

### 4.2. You do not need the full `before` payload just to delete

A search index usually needs only the document ID to delete a document. Broadcasting full user details inside delete events leaks PII into topics, logs, and DLQs.

If a consumer needs pre-delete values to reverse an aggregate, evaluate whether the consumer can maintain a `lastAppliedSnapshot` or non-sensitive metadata instead of embedding raw PII in delete events.

### 4.3. Event ID differs from entity ID

- `eventId` uniquely identifies **one logical change** for deduplication.
- `entityId` identifies the **deleted entity**.
- `sourceVersion` enforces per-entity ordering.
- `entityGeneration` distinguishes separate lifecycles when an ID is reused.

Never mint a new `eventId` when retrying publication of the same logical delete if deduplication relies on `eventId`.

---

## 5. Typical components of a CDC delete record

Conceptual CDC delete envelope:

~~~json
{
  "source": {
    "table": "customer_addresses",
    "partition": "tenant-7"
  },
  "key": {
    "tenantId": "tenant-7",
    "addressId": "address-42"
  },
  "op": "d",
  "before": {
    "tenantId": "tenant-7",
    "addressId": "address-42"
  },
  "after": null,
  "sourceOffset": "opaque-source-checkpoint",
  "eventTime": "2026-11-14T09:30:00Z"
}
~~~

This is an **illustrative envelope**, not byte-for-byte JSON across all connectors. Some CDC sources provide before-images, others emit only keys; some also append separate tombstone records or custom metadata.

### 5.1. `op=d` does not equal `value=null`

A JSON event with `op="d"` has a **non-null object value**. A Kafka tombstone has a **null value**. Consumers must distinguish both forms cleanly.

### 5.2. `before` is not always available

MongoDB change streams may include only `documentKey` on deletes; pre-images require explicit configuration and carry retention/availability limits. DynamoDB Streams supply `OldImage` only under matching `StreamViewType` settings. Never design a delete pipeline assuming full before-images unless the source guarantees them.

### 5.3. `after=null` also needs context

In a CDC envelope, `after=null` paired with `op=d` represents a delete. In another message contract, `after=null` might indicate an omitted snapshot or unknown field. Rely on the explicit **operation type** and schema rather than guessing from a single null field.

### 5.4. Deletes must reflect committed writes

A database can record a delete inside a transaction that later rolls back. CDC must emit only **committed changes** per contract; if application code emits delete events before commit, downstream projections can delete valid records prematurely.

---

## 6. End-to-end deletion flow from source to consumer

~~~mermaid
sequenceDiagram
    participant U as User/API
    participant DB as Authoritative NoSQL
    participant CDC as CDC Connector
    participant K as Event Log
    participant C as Consumer
    participant P as Search/Projection

    U->>DB: Delete entity K (commit)
    DB-->>U: ACK per write contract
    DB-->>CDC: Committed change / source log
    CDC->>K: Delete event for K
    K->>C: Deliver event (may retry)
    C->>P: Conditional delete / logical tombstone
    P-->>C: Applied or duplicate
    C-->>K: Commit offset/checkpoint
~~~

### 6.1. Latency across hops is distinct

- Source commit.
- Source log / CDC visibility.
- Connector capture.
- Broker publish.
- Consumer poll.
- Projection apply.
- Search index refresh.
- Cache invalidation.

An ACK from the authoritative NoSQL store never guarantees search indexes or caches already deleted the item across asynchronous pipelines.

### 6.2. Crashing before vs. after ACK

If a consumer deletes from the projection and crashes **before committing offsets**, Kafka redelivers the message. The consumer must apply deletes idempotently by event/version.

If the consumer commits offsets **before deleting from the projection** and then crashes, the deletion is lost downstream. Advance checkpoints only after durable applies, or pair the flow with durable retries and reconciliation.

### 6.3. CDC source logs can expire before the connector reads them

Even with generous Kafka topic retention, the source oplog, stream, or commit log may expire mutations before CDC forwards them to Kafka. Manage **both retention horizons**.

---

## 7. Kafka: log retention and log compaction are distinct mechanisms

Kafka stores records by partition. Two cleanup modes are commonly configured:

- **Delete retention:** deletes old log segments by time or size under `cleanup.policy=delete`.
- **Log compaction:** retains at least the latest value per **record key** via log cleaner passes under `cleanup.policy=compact`.

You can configure `compact,delete` together; both policies then shape which records remain over time.

### 7.1. Event-history topic

~~~text
Key K: CREATE(v1)
Key K: UPDATE(v2)
Key K: DELETE(v3)
```

Under `cleanup.policy=delete`, older segments are purged once retention expires. A consumer offline too long loses access to full event history.

### 7.2. Compacted latest-state topic

~~~text
K -> value(v1)
K -> value(v2)
K -> null
```

The cleaner discards superseded values for the same key and eventually removes the tombstone marker once compaction/retention criteria allow.

### 7.3. Compaction is not instantaneous on update

Older records and tombstones persist temporarily before cleaner passes run. Consumers must never assume the topic holds at most one record per key at every moment.

### 7.4. Per-partition ordering does not solve everything

Kafka maintains ordering within a partition per protocol. If entity K is published across **two different partitions** due to key or partitioner changes, offsets across those partitions cannot establish global order.

### 7.5. Handle `null` values in Kafka before business deserialization

If a consumer strictly expects JSON objects, a null-valued Kafka tombstone triggers deserialization errors or gets skipped. Handle tombstones explicitly by checking **record key + null value**.

---

## 8. Kafka tombstones: deletion markers for keys

A log-compacted topic may contain:

~~~text
Offset 100: key=user-42, value={"name":"An"}
Offset 120: key=user-42, value={"name":"Binh"}
Offset 150: key=user-42, value=null
```

The tombstone at offset 150 signals that `user-42` has been removed from latest key state.

### 8.1. Why must keys stay stable?

Compaction groups records by **serialized key bytes**. If a producer changes the key from `"user-42"` to `{"tenantId":"t1","userId":"42"}` without migration, both are treated as unrelated keys.

A tombstone emitted under the new key will **not remove** earlier records stored under the old key.

### 8.2. Tombstones do not carry JSON payloads

Do not publish:

~~~json
{
  "deleted": true
}
~~~

assuming Kafka's log cleaner treats it as a tombstone. To Kafka, that is a **normal non-null value** carrying a flag. Only a **null value** on a keyed record acts as a compaction tombstone.

### 8.3. Consumers cannot simply keep the “last non-null value”

If a consumer replays from offset 0 while ignoring null tombstones, it keeps the latest pre-delete record and resurrects deleted state.

### 8.4. Tombstones eventually vanish after compaction

Once the log cleaner purges a tombstone past retention, replaying the compacted log from the beginning **finds no record at all for that key**. That works when bootstrapping a **fresh empty state store**, whereas a consumer carrying **pre-existing external state** still needs a way to know that key must be deleted.

### 8.5. Never equate Kafka tombstones with domain delete events

A domain event `CustomerDeleted` serves audits, event replay, and business reactions; a Kafka tombstone represents only **latest key removal** in a compacted log. A pipeline may need **both** for different purposes.

---

## 9. `retention.ms` and `delete.retention.ms`

Common Kafka topic settings:

| Setting | General role | What not to infer |
|---|---|---|
| `cleanup.policy=delete` | Purges log segments by age/size | Individual records vanish at the exact TTL instant |
| `retention.ms` | Segment retention period under delete policy | Unlimited replay for compacted keys |
| `retention.bytes` | Size cap for log segments under delete policy | Safe event history regardless of write spikes |
| `cleanup.policy=compact` | Key-based compaction | Log keeps complete change history |
| `delete.retention.ms` | Minimum window keeping tombstones before cleaner removal | Tombstones last forever or purge at an exact timestamp |
| `min.compaction.lag.ms` | Delays eligibility for compaction | Replaces source CDC retention |
| `max.compaction.lag.ms` | Bounds uncompacted eligibility duration per Kafka rules | Every record compacts strictly on the hour |
| `segment.ms` / segment size | Controls log segment rolling, gating cleanup | Retention applies instantly per message |

Exact interactions depend on Kafka version and broker/topic configuration. Verify actual settings and cleaner behavior in operations rather than inventing SLAs from parameter names.

### 9.1. The critical role of `delete.retention.ms`

In compacted topics, tombstones must stay alive long enough for **consumers scanning from offset 0** to encounter delete markers before cleaner purges them. If a rebuild runs longer than this window, consumers can miss tombstones and reconstruct stale state.

### 9.2. Do not confuse `delete.retention.ms` with general CDC event retention

It specifically governs tombstone markers during log compaction. Create/update/delete envelopes on non-compacted topics follow standard segment retention policies.

### 9.3. Combining `compact,delete`

When a topic sets both policies, age or size retention can still delete data even though compaction keeps latest keys. Never promise that a compacted topic is a “permanent full source of truth” when delete cleanup is also active.

### 9.4. Offsets alone do not prove retention availability

An offset stored in a consumer checkpoint may already be purged. Holding checkpoint offset X does not guarantee Kafka still retains data from X; compare against earliest available offsets and test recovery paths.

---

## 10. Debezium delete events and tombstone events

In many Debezium connector configurations, a single source delete produces **two distinct records**:

~~~text
Record 1:
  key = {"id":"42"}
  value = {
    "op":"d",
    "before": {...},
    "after":null,
    "source":{...}
  }

Record 2:
  key = {"id":"42"}
  value = null
```

Record 1 delivers **change metadata**; Record 2 is the **Kafka tombstone** supporting log compaction. Tombstone emission is configurable, and exact envelope shapes and options depend on connector type and version.

### 10.1. Two records do not mean two business deletions

A search consumer may receive both `op=d` and the tombstone. Process both idempotently; never send two “deleted” notifications or decrement counts twice.

### 10.2. A consumer may act on one signal, yet must tolerate both

If it acts only on `op=d`, it still must decode/skip tombstones cleanly instead of failing on `null`. If it relies solely on tombstones, a topic without compaction or with tombstones disabled will lack them.

### 10.3. SMTs/transforms can alter shapes

A Single Message Transform such as event flattening/unwrap can change how deletes appear. After configuring transforms, test **both delete envelopes and tombstones** rather than relying on pre-transform documentation examples.

### 10.4. Schema registry

Tombstones carry a null value, so schema-aware decoders must short-circuit `null` values before invoking payload deserialization. Never classify a null tombstone as “corrupt JSON” and loop retries endlessly.

---

## 11. Three places replay can break: source log, broker, and consumer checkpoint

Pipeline:

~~~text
NoSQL source log ---> CDC connector ---> Kafka topic ---> Consumer ---> Projection
        A                   B                C           D
~~~

Recoverability depends on every link.

### 11.1. Source change history

The database uses an oplog, stream/shards, commit log, WAL, or retention buffer. If the CDC connector stays offline beyond that history window, it must resnapshot or initialize a new stream.

### 11.2. Broker event history

Kafka topics apply retention or compaction. A long-offline consumer may find its saved offset no longer present.

### 11.3. Consumer offsets/checkpoints

An offset tracks how far a consumer progressed in a partition; **it cannot recover records already purged by the source or broker**. Losing checkpoints causes over-replay or skipped changes depending on reset policy.

### 11.4. Projection state

A consumer may have written event X to the projection before crashing prior to offset commit. Replay must deduplicate; conversely, restoring an older projection snapshot behind the committed offset risks missing changes.

### 11.5. Backups/archives

When recovery spans beyond online broker/source windows, keep snapshots, durable event archives, or rebuild paths from authoritative state. Never mislabel a compacted cache/log as a complete backup.

---

## 12. Calculating retention windows and catch-up capacity

Suppose:

- Source produces \(\lambda\) events/second.
- Consumer sustains \(\mu\) events/second when running.
- Consumer stays offline for \(T_d\) seconds.
- Kafka retains required history for \(T_r\) seconds under configured policies.

Basic backlog:

\[
B=\lambda T_d.
\]

If \(\mu>\lambda\), net drain rate is:

\[
\Delta=\mu-\lambda.
\]

Estimated catch-up duration:

\[
T_c=\frac{B}{\mu-\lambda}.
\]

### 12.1. Example

~~~text
Event arrival rate:     2,000 events/s
Consumer downtime:      3 hours
Recovery drain rate:    5,000 events/s
~~~

Backlog:

\[
B=2000\times(3\times3600)=21\,600\,000\text{ events}.
\]

Net catch-up rate:

\[
5000-2000=3000\text{ events/s}.
\]

Time to catch up:

\[
T_c=\frac{21\,600\,000}{3000}
    =7200\text{ s}=2\text{ hours}.
\]

From downtime start until full catch-up takes roughly **5 hours** in the ideal case. If the earliest unconsumed event must remain readable throughout recovery, retention needs a **healthy safety margin beyond this window** covering failovers, spikes, throttling, and operational delays.

### 12.2. Critical condition

If \(\mu\le\lambda\), the consumer cannot catch up while arrivals stay constant. Raising `retention.ms` merely postpones eventual data loss.

### 12.3. With Kafka compaction, arrival-rate math alone is not enough

`delete.retention.ms` independently bounds delete marker visibility. Even with broad segment retention, compaction can purge tombstones per policy. Account for **full scan/rebuild duration alongside marker age**, not just consumer downtime.

### 12.4. Source TTL logs

If a CDC connector starts 26 hours late while the source retains changes for only 24 hours, 7-day Kafka retention **cannot recover events never published into Kafka**.

### 12.5. Idealized assumptions

These equations assume steady rates, unchanged partitions, zero retry amplification, and uniform message sizes. Production capacity planning requires measuring p95/p99 lag and running fault drills.

---

## 13. Verifying replayability along two paths

### Path A — Full event-log replay

Works when retained event history is complete and consumers enforce idempotency, per-key order, and durable checkpoints.

~~~text
Existing projection at checkpoint X
   + read events from X+1
   -> update to latest state
~~~

### Path B — Rebuilding from an authoritative snapshot

When event history has gaps, take a **valid snapshot** of the source and tail CDC from a consistent checkpoint.

~~~text
Snapshot at source position S
     +
Replay changes after S
     ->
New complete projection
~~~

### 13.1. Copying only “currently existing” data leaves stale deletes in old projections

If an old projection holds a deleted record no longer present in the current source snapshot, an incremental upsert-only backfill will never remove the orphaned row.

You must either:

- Rebuild into a **fresh empty projection**, or
- Reconcile keysets and purge keys absent at the source within scope, or
- Apply a complete durable deletion ledger / tombstone history.

### 13.2. Shadow projection cutover

Typical workflow:

~~~text
Create projection-v2 (empty).
Snapshot current source at S.
Apply CDC changes after S.
Validate counts and key differences.
Validate delete/TTL behavior.
Wait until desired watermark.
Switch reads to projection-v2.
Retire old projection safely.
~~~

### 13.3. Source snapshots must align with CDC positions

If a snapshot runs at T while CDC starts at T+10s, writes and deletes in those 10 seconds vanish. Use APIs/connectors supporting consistency checkpoints or genuine snapshot-and-tail protocols.

### 13.4. When source history is insufficient

Never recover by guessing a “recent” offset. Explicitly surface that incremental replay is impossible, then rebootstrap and reconcile from the authoritative source.

---

## 14. Time-bounded tombstones: “resurrection” after offline replicas or clients

Scenario:

~~~text
T0  Replicas A and B hold User K version 4.
T1  Replica B goes offline.
T2  A records tombstone DELETE K version 5.
T3  Tombstone is purged after retention/GC.
T4  B rejoins carrying K version 4.
T5  Synchronization treats stale state as live again.
~~~

**Data resurrection (zombie data)** occurs when proof that “K was deleted” disappears before stale replicas or late replays are rejected.

### 14.1. Two distinct mechanisms share this failure pattern

- In **Cassandra**, tombstones garbage-collected before stale replicas are repaired/reseeded reintroduce zombie rows.
- In **consumer projections**, purging logical deletion markers while old events remain replayable allows stale upserts to recreate deleted records.

### 14.2. Infinite tombstone retention is not the only defense

Mitigate risk through:

- Resnapshot/reseed of stale offline replicas rather than merging ancient state.
- Non-resetting version/generation authority.
- Retention of deletion ledgers longer than the replay horizon.
- Rejecting stale events past safety watermarks.
- Full rebuilds from authoritative state once history expires.
- Bounding how long clients/replicas may stay offline before incremental sync is disallowed.

### 14.3. Match marker retention to your failure model

Example design budget:

~~~text
Maximum supported offline consumer: 7 days
Maximum catch-up/replay duration:    2 days
Operational safety margin:           2 days
~~~

A design **relying solely on retained delete markers** to suppress stale state needs **delete-evidence retention exceeding 11 days**. This is a **scenario-specific architectural heuristic**, not a blind prescription for a single Kafka or Cassandra setting.

### 14.4. Enforce a hard cutoff

Once a consumer stays offline past its supported window, **halt incremental replay** and force a reconciled rebootstrap. Never treat “offset resume succeeded” as proof against deletion gaps.

---

## 15. TTL expiration does not equal immediate deletion

TTL serves two separate concerns:

1. **Expiration semantics:** the item is invalid after a timestamp.
2. **Physical cleanup:** storage asynchronously sweeps expired items afterward, potentially with delay.

### 15.1. DynamoDB TTL

DynamoDB TTL deletes expired items asynchronously; records are not guaranteed to vanish at the exact `expireAt` second. If reservations must expire immediately, authoritative decision paths must check `expiresAt` rather than waiting for TTL cleanup.

### 15.2. MongoDB TTL indexes

MongoDB's background TTL monitor sweeps eligible documents periodically rather than firing on millisecond timers. CDC observes deletes when physical removal happens, **not necessarily at logical expiry**.

### 15.3. Cassandra TTL

Cassandra TTL produces expiration and tombstone semantics inside storage. Do not assume every expired cell emits a **domain `EntityDeleted` event** identically to an explicit delete via CDC; verify your data model and connector behavior.

### 15.4. Redis expiry

Redis key expiration is cache-engine housekeeping; `expired` keyspace notifications depend on config and do not form a durable event log. They cannot replace business domain events.

### 15.5. Decouple logical expiry from physical cleanup

~~~text
Reservation expires at 10:00.
At 10:00 business reads must reject reservation.
At 10:05 TTL maintenance physically removes record.
At 10:05 CDC REMOVE event may be emitted.
~~~

If downstream projections wait for the 10:05 CDC event, users see expired reservations as valid for 5 extra minutes. Time-sensitive entities require **`expiresAt`-aware read contracts** or explicit expiry events.

---

## 16. MongoDB change streams: deletes and resume tokens

MongoDB change streams monitor changes at collection, database, or deployment scope (subject to topology/version support), emitting inserts, updates, replaces, and deletes.

Conceptual delete event:

~~~json
{
  "operationType": "delete",
  "documentKey": {
    "_id": "address-42"
  },
  "_id": {
    "_data": "opaque-resume-token"
  }
}
~~~

This omits other possible fields; resume tokens are **opaque** and must not be parsed to deduce time or offsets.

### 16.1. Document key

Consumers should use `documentKey` per contract to delete target projections. On sharded collections, shard keys and metadata vary by design and version; never hardcode an assumption that every delete carries only `_id` if keys differ.

### 16.2. Full documents and pre-images

Deletes normally omit full documents for post-delete lookups since the record is gone. Pre/post-image features depend on server configuration and retention limits. Never require pre-images unconditionally unless guaranteed by deployment config.

### 16.3. Resume tokens and oplog retention

Persist resume tokens/checkpoints **after processing succeeds**. If downtime outlasts oplog/change-stream history, resuming fails and requires resnapshot/rebuild.

### 16.4. Invalidate/drop events

Collection drops, renames, or invalidate events follow specific resume behaviors. Never assume `resumeAfter` crosses invalidate events universally; verify `startAfter` and restart protocols for your MongoDB version.

### 16.5. Illustrative MongoDB Java change stream

~~~java
import com.mongodb.client.ChangeStreamIterable;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.OperationType;
import org.bson.Document;

public final class MongoDeleteWatcher {

    public void consume(MongoCollection<Document> source) {
        ChangeStreamIterable<Document> stream =
            source.watch();

        try (MongoChangeStreamCursor<ChangeStreamDocument<Document>>
                cursor = stream.cursor()) {

            while (cursor.hasNext()) {
                ChangeStreamDocument<Document> event =
                    cursor.next();

                if (event.getOperationType()
                        == OperationType.DELETE) {
                    Document key = event.getDocumentKey();

                    // TODO:
                    // 1. Map stable tenant/document key.
                    // 2. Apply idempotent projection delete.
                    // 3. Persist resume token/checkpoint.
                    // 4. Classify failures/retry/rebuild.
                    handleDelete(key);
                }
            }
        }
    }

    private void handleDelete(Document key) {
        // Example: consumer-specific implementation.
    }
}
~~~

This is merely a skeleton for recognizing deletes. Production code needs durable checkpoints, error classification, resume/snapshot workflows, cancellation, and least-privilege access controls.

### 16.6. TTL deletes still raise temporal semantics issues

A delete triggered by the TTL monitor reflects physical sweep time rather than logical expiration; never rely solely on that event timestamp for time-critical business decisions.

---

## 17. DynamoDB Streams: `REMOVE`, OldImage, and TTL

When DynamoDB Streams is enabled, records emit `INSERT`, `MODIFY`, and `REMOVE` events. For deletes, consumers inspect `eventName=REMOVE` and keys.

~~~json
{
  "eventName": "REMOVE",
  "dynamodb": {
    "Keys": {
      "PK": { "S": "TENANT#tenant-7" },
      "SK": { "S": "ADDRESS#address-42" }
    }
  }
}
~~~

This JSON is abbreviated. Real records include sequence numbers, approximate creation timestamps, stream metadata, and old/new images depending on settings.

### 17.1. StreamViewType

DynamoDB Streams supports:

- `KEYS_ONLY`.
- `NEW_IMAGE`.
- `OLD_IMAGE`.
- `NEW_AND_OLD_IMAGES`.

Delete consumers need keys; to inspect pre-delete attributes, select a view type including old images. Never assume `REMOVE` always carries `OldImage`.

### 17.2. DynamoDB Streams retention

DynamoDB Streams retains records for **roughly 24 hours** per standard service limits. Check current documentation for your target deployment, and **never design around infinite stream replay**.

If consumers go down beyond this window, rebuild from snapshots/exports rather than attempting to resume expired iterators.

### 17.3. TTL removals

DynamoDB's TTL service purges expired items asynchronously, emitting `REMOVE` records that in certain configurations include service-identity metadata distinguishing TTL purges from user deletes.

However, **never assume** all global table regions or stream records preserve identical service-identity fields; verify replication origin and deployment behavior.

### 17.4. Global tables

When one region fires a TTL delete, replicated deletes in peer regions may carry altered stream metadata. Never base strict audits on “every TTL delete carries serviceUser” without checking cross-region replication semantics.

### 17.5. Java AWS SDK v2 — classifying events

~~~java
import software.amazon.awssdk.services.dynamodb.model.Record;
import software.amazon.awssdk.services.dynamodb.model.OperationType;

public final class DynamoDeleteHandler {

    public void onRecord(Record record) {
        if (record.eventName() == OperationType.REMOVE) {
            var keys = record.dynamodb().keys();

            // Use keys and stream metadata to identify the item.
            // Map to a projection delete/idempotent operation.
            // Checkpoint only after apply succeeds.
            handleDelete(keys);
        }
    }

    private void handleDelete(
            java.util.Map<String,
                software.amazon.awssdk.services.dynamodb.model.AttributeValue>
                keys) {
        // Application-specific mapping.
    }
}
~~~

Verify exact package names and enums against your `dynamodbstreams` SDK module (avoid mixing `dynamodb` and `dynamodbstreams` models); this snippet shows conceptual handling rather than standalone runnable code. Production code must use the matching `DynamoDbStreamsClient` models.

---

## 18. Cassandra: storage-engine tombstones and zombie data

Cassandra replicates data according to its replication factor. Deleting a row or cell prevents any replica from simply “forgetting” the old value, because peer replicas might still hold it.

### 18.1. Why tombstones exist

~~~text
Replica A has K=value(version 4).
Replica B has K=value(version 4).

Client DELETE K via coordinator.
A receives tombstone K(version 5).
B offline, still has value(version 4).
~~~

The tombstone tells A that K was deleted so reads, repair, and compaction never restore stale values from B.

### 18.2. Tombstones are not an infinite event log

Tombstones live inside storage/LSM lifecycles and are purged once compaction and GC conditions allow. They are not CDC envelopes with event IDs and ordering contracts for downstream replay.

### 18.3. `gc_grace_seconds`

This setting governs how long tombstones are retained before compaction can drop them. If a replica stays offline longer than grace and healthy nodes GC the tombstone before repair/reseed runs, stale data resurrects when the node rejoins.

**Never tweak `gc_grace_seconds` in isolation** without aligning repair schedules, consistency levels, and node-recovery models.

### 18.4. Repair and offline-replica horizons

Operations must ensure stale replicas are repaired or reseeded safely before tombstones expire, or decommissioned and bootstrapped cleanly if offline past the safety horizon.

### 18.5. Tombstone overhead

Accumulating tombstones increases read/compaction cost and disk/memory pressure. Slashing grace aggressively for latency without strict repair discipline invites zombie data.

### 18.6. TTL generates tombstones too

High-volume TTL expirations create storage tombstones. Consider time-bucketed data modeling, TWCS where suitable, and compaction tuning; never treat TTL deletes as “free”.

### 18.7. Cassandra CDC differs from Kafka tombstones

Cassandra CDC reads commit logs via connector ecosystems. Downstream delete propagation requires explicit decoding and mapping; **never assume** every storage tombstone becomes a Kafka `value=null` record.

### 18.8. Mandatory staging drill

Take a replica offline, execute `DELETE`, run compaction/repair under staging rules, restore the replica, and verify K never resurrects while tracking tombstone/repair metrics. Never break retention or replicas in production without approval.

---

## 19. Redis: `DEL`, expiry, and keyspace notifications are not durable CDC

Redis deletes keys via `DEL`, `UNLINK`, expiration, and protocol commands, with optional keyspace notifications.

### 19.1. Notifications are not a durable log

Redis keyspace notifications use Pub/Sub and provide no replay for offline consumers. If consumers must observe **every deletion**, rely on a durable source/event log plus reconciliation.

### 19.2. Expiry is not exact to the millisecond

Expired keys clear lazily on access or via periodic background sweeps. Expiry events are not precision business timers; never rely on them alone to release time-exact reservations.

### 19.3. Memory eviction differs from user deletion

A key evicted under `maxmemory` pressure does not mean “the user deleted source data.” Never emit domain `UserDeleted` events when Redis evicts a cache key.

### 19.4. Redis Streams also require distinction

Redis Streams persist events subject to Redis persistence/replication settings. `XDEL` and stream trimming differ from Kafka compacted-topic tombstones and domain deletions.

### 19.5. Cache-aside invalidation

When Redis acts purely as a cache, source commits invalidate cache entries. If invalidation events drop, TTLs and version checks bound staleness. For immediate access revocation, never rely solely on non-durable Pub/Sub notifications.

---

## 20. Delete events must share the partition/key ordering scope

Suppose entity K undergoes:

~~~text
v12 UPSERT(K)
v13 UPDATE(K)
v14 DELETE(K)
```

Consumers must be able to determine that `v14` supersedes `v12` and `v13`.

### 20.1. Out-of-order delivery

If network delays, brokers, or retries reorder delivery into:

~~~text
DELETE v14
UPSERT v12
UPDATE v13
```

a consumer applying operations purely by **arrival order** deletes K and then resurrects stale versions.

### 20.2. Version guards

A projection can store:

~~~json
{
  "_id": "tenant-7|address-42",
  "lastAppliedVersion": 14,
  "deleted": true
}
~~~

When `UPDATE v13` arrives afterward, reject it as stale. Never reactivate payloads just because the document already carries a deleted marker.

### 20.3. Scope versions per entity

`sourceVersion` should be assigned where ordering is guaranteed by the source. A Kafka offset provides ordering **within a single partition**, not globally across partitions or topic migrations.

### 20.4. Key reuse and generations

If a business ID can be reused post-deletion—such as an SKU code `"ABC"` reassigned to a new item—versions may reset unless modeled explicitly. Add a `generation` counter or immutable internal ID so old deletes never wipe newer incarnations.

### 20.5. Tombstone keys should avoid sensitive data

Use opaque stable keys to drive projection deletes; avoid embedding emails, phone numbers, or secrets in keys when unnecessary. Keys linger in logs and DLQs even when payloads are null.

---

## 21. Java: safe versioned consumer model for DELETE and UPSERT

The Java 17 class below is an **in-memory logic model** for unit testing. It does not replace production NoSQL conditional writes/transactions, yet demonstrates why **logical tombstones** must retain version metadata to block stale replays.

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class VersionedProjection {

    public enum Operation { UPSERT, DELETE }

    public record Change(
        String entityKey,
        long sourceVersion,
        String eventId,
        Operation operation,
        Map<String, String> body
    ) {
        public Change {
            Objects.requireNonNull(entityKey);
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(operation);
            body = body == null ? Map.of() : Map.copyOf(body);
            if (entityKey.isBlank() || eventId.isBlank()
                    || sourceVersion <= 0) {
                throw new IllegalArgumentException(
                    "Invalid change identity/version"
                );
            }
        }
    }

    public record State(
        long lastVersion,
        String lastEventId,
        boolean deleted,
        Map<String, String> body
    ) {
        public State {
            body = Map.copyOf(body);
        }
    }

    private final ConcurrentHashMap<String, State> states =
        new ConcurrentHashMap<>();

    public void apply(Change event) {
        states.compute(event.entityKey(), (key, previous) -> {
            if (previous != null) {
                if (event.sourceVersion()
                        < previous.lastVersion()) {
                    return previous; // Stale replay.
                }
                if (event.sourceVersion()
                        == previous.lastVersion()) {
                    if (!event.eventId().equals(
                            previous.lastEventId())) {
                        throw new IllegalStateException(
                            "Conflicting events at same version"
                        );
                    }
                    return previous; // Duplicate.
                }
            }

            if (event.operation() == Operation.DELETE) {
                // Preserve version even while hiding/clearing payload.
                return new State(
                    event.sourceVersion(),
                    event.eventId(),
                    true,
                    Map.of()
                );
            }

            // Suitable only when UPSERT carries a full snapshot,
            // not depending on potentially missed deltas.
            return new State(
                event.sourceVersion(),
                event.eventId(),
                false,
                event.body()
            );
        });
    }

    public Optional<Map<String, String>> read(String key) {
        State state = states.get(key);
        if (state == null || state.deleted()) {
            return Optional.empty();
        }
        return Optional.of(state.body());
    }

    public Optional<State> internalState(String key) {
        return Optional.ofNullable(states.get(key));
    }
}
~~~

### 21.1. Read paths hide tombstones

`read()` returns empty once deleted, while `internalState()` retains `lastVersion=14` and `deleted=true`. Physically erasing the entry on delete would allow a late `UPSERT v12` to recreate the record.

### 21.2. Duplicate DELETEs must be safe

Applying the same event ID and version twice creates zero extra effect in this model. However, if a handler triggers external APIs or decrements counters, those side effects require dedicated deduplication too.

### 21.3. Gaps and deltas

This example allows `v12 -> v14` when UPSERT delivers a **full snapshot**. If events carry **partial deltas**, the consumer must detect gaps and fetch missing steps instead of skipping v13.

### 21.4. Handle create-after-delete per domain rules

Here, UPSERT `v15` after DELETE `v14` succeeds. If deleted entities **cannot be recreated**, domain rules must reject it or require a fresh `entityGeneration`.

### 21.5. In-memory atomicity is not distributed atomicity

`ConcurrentHashMap.compute()` is atomic **within one JVM process**. Multiple consumer instances writing to MongoDB, DynamoDB, or Cassandra require **database-level atomic conditionals**, not JVM locks.

---

## 22. Java/JUnit 5: anti-resurrection tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

public class VersionedProjectionTest {

    @Test
    void deleteWinsAgainstStaleUpsert() {
        var model = new VersionedProjection();

        model.apply(new VersionedProjection.Change(
            "tenant-7|address-42",
            14L,
            "event-delete-14",
            VersionedProjection.Operation.DELETE,
            Map.of()
        ));

        model.apply(new VersionedProjection.Change(
            "tenant-7|address-42",
            12L,
            "event-upsert-12",
            VersionedProjection.Operation.UPSERT,
            Map.of("city", "Hanoi")
        ));

        assertTrue(
            model.read("tenant-7|address-42").isEmpty()
        );
        assertEquals(
            14L,
            model.internalState("tenant-7|address-42")
                .orElseThrow()
                .lastVersion()
        );
    }

    @Test
    void duplicateDeleteIsIdempotent() {
        var model = new VersionedProjection();

        var delete = new VersionedProjection.Change(
            "K", 5L, "E5",
            VersionedProjection.Operation.DELETE,
            Map.of()
        );

        model.apply(delete);
        model.apply(delete);

        assertTrue(model.read("K").isEmpty());
        assertEquals(
            5L, model.internalState("K")
                .orElseThrow().lastVersion()
        );
    }

    @Test
    void newSnapshotMayFollowDeleteIfContractAllows() {
        var model = new VersionedProjection();

        model.apply(new VersionedProjection.Change(
            "K", 5L, "E5",
            VersionedProjection.Operation.DELETE,
            Map.of()
        ));

        model.apply(new VersionedProjection.Change(
            "K", 6L, "E6",
            VersionedProjection.Operation.UPSERT,
            Map.of("state", "ACTIVE")
        ));

        assertEquals(
            "ACTIVE",
            model.read("K").orElseThrow().get("state")
        );
    }

    @Test
    void twoDifferentEventsCannotShareOneVersion() {
        var model = new VersionedProjection();

        model.apply(new VersionedProjection.Change(
            "K", 8L, "E8",
            VersionedProjection.Operation.DELETE,
            Map.of()
        ));

        assertThrows(
            IllegalStateException.class,
            () -> model.apply(
                new VersionedProjection.Change(
                    "K", 8L, "OTHER",
                    VersionedProjection.Operation.UPSERT,
                    Map.of("state", "ACTIVE")
                )
            )
        );
    }
}
~~~

These tests validate a specific contract: monotonically increasing versions per logical entity and stable event IDs across redeliveries. They do not substitute for integration tests against CDC sources, broker retention, database concurrency, or physical purges.

---

## 23. Atomic deletes in NoSQL read models

Across MongoDB, DynamoDB, and Cassandra, enforce:

~~~text
if incomingVersion <= lastAppliedVersion:
    ignore
else:
    atomically set deleted=true and lastAppliedVersion=incomingVersion
```

### 23.1. Never split read-then-write

Broken pattern:

~~~text
read currentVersion -> 12
if incomingVersion=14:
    write deleted=true

Meanwhile another worker:
    reads 12
    applies UPSERT v13 after the DELETE
~~~

Two separate operations race even when each handler contains an `if` guard.

### 23.2. MongoDB strategy

Store projection metadata with a fixed `_id` and `lastAppliedVersion`; use conditional updates/CAS or transactions/unique indexes so newer versions cannot be overwritten.

When issuing `upsert=true` filtered on version while a newer version already exists, handle **duplicate-key conflicts** explicitly instead of assuming `upsert` blindly updates. Test concurrent inserts alongside stale deliveries.

### 23.3. DynamoDB strategy

`UpdateItem` with a `ConditionExpression` checking `sourceVersion` blocks stale overwrites:

~~~javascript
const commandInput = {
  TableName: "AddressProjection",
  Key: {
    PK: "TENANT#tenant-7",
    SK: "ADDRESS#address-42"
  },
  UpdateExpression: [
    "SET deleted = :true",
    "sourceVersion = :v",
    "lastEventId = :e"
  ].join(", "),
  ConditionExpression:
    "attribute_not_exists(sourceVersion) OR sourceVersion < :v",
  ExpressionAttributeValues: {
    ":true": true,
    ":v": 14,
    ":e": "evt-delete-14"
  }
};
~~~

This is **pseudocode** for an SDK mapper: AWS SDK v2 uses typed `AttributeValue` wrappers rather than plain primitives. Handle `ConditionalCheckFailedException` as a stale/duplicate event or conflict per contract within the same key scope.

### 23.4. Cassandra strategy

You may need per-partition ordered consumers, LWT/CAS where justified, or single-writer projection pipelines. Standard last-write-wins timestamps differ semantically from `sourceVersion`; never treat an ordinary `UPDATE ...` as CAS.

### 23.5. Physical deletion and where to keep version metadata

If projections must purge PII physically while preserving version guards, separate the **payload store** from a **minimal deletion metadata/ledger**. Strip unnecessary PII from metadata and align its retention with legal and security policies.

---

## 24. How long should tombstones be retained?

No single duration fits every layer. Distinguish:

| Layer | Related tombstone/retention | Chosen based on |
|---|---|---|
| Cassandra storage | Tombstone GC grace / compaction | Replica outage + repair/reseed policy |
| Kafka compacted topic | Delete marker retention | Full scan/rebuild time and cleaner behavior |
| Kafka event-history topic | Event log retention | Consumer downtime + catch-up + replay needs |
| MongoDB change stream source | Oplog/history window | CDC connector downtime and snapshot strategy |
| DynamoDB Streams | Service stream retention | Max consumer lag and resnapshot rules |
| Projection database | Logical deletion marker | Late events, restores, source version horizon |
| Cache | Invalidated key / TTL | Staleness contract, not durable proof |
| Backup/archive | Retention / purge schedule | Recovery, compliance, and source delete policy |
| Offline mobile client | Local change history | Client rejoin window and conflict resolution |

### 24.1. Think in “horizons” rather than arbitrary day counts

Let:

- \(T_o\): maximum supported offline duration.
- \(T_c\): maximum catch-up/replay duration.
- \(T_f\): operational margin for failover, repair, and maintenance.

An architecture **relying solely on retained delete history** requires:

\[
T_{\text{delete evidence}}>T_o+T_c+T_f.
\]

Still, this does not map 1:1 to a single `gc_grace_seconds` or `delete.retention.ms` knob; each engine applies its own cleanup rules.

### 24.2. When markers cannot be retained long enough

Establish a **rebootstrap boundary**. Any consumer offline past the threshold must wipe and rebuild its projection from a valid authoritative snapshot rather than resuming arbitrarily from stale state.

### 24.3. Over-retaining tombstones carries costs too

Storage, compaction, search indexes, metadata, and backups all grow. Balance **cost, correctness, replay window, and privacy** without silently breaking deletion guarantees.

### 24.4. Write testable contracts

Example:

> “Any projection consumer offline longer than 48 hours must not resume incremental replay from its old checkpoint; it must rebuild from a snapshot aligned with a source position and verify keyset deletions before cutover.”

This concrete rule beats vague advice to “keep tombstones forever” when stream retention is bounded at 24 hours.

---

## 25. Do not confuse log compaction with physical deletion across copies

Log compaction removes old log records, yet never automatically deletes:

- Documents already indexed in Search.
- Computed Analytics aggregations.
- Cached objects inside Java JVMs.
- Existing database backups.
- Exported data files.
- Offline replicas.
- Data sent to external partners.

### 25.1. Materialized views require explicit delete handlers

If Search holds document K, a Kafka tombstone for K works only if the Search consumer actively invokes delete or soft-delete API calls.

### 25.2. Aggregates are harder to “delete” than document projections

If a create event incremented `dailyUserCount` and a delete arrives later, consumers must know whether to decrement, preserve historical activity metrics, or recompute from facts per domain rules. A single `DELETE K` does not automatically unwind derived sums.

### 25.3. Append-only audit logs

Sometimes audit evidence must outlive personal data. Maintain minimal pseudonymized metadata rather than assuming “immutable audit” permits storing raw deleted PII indefinitely.

### 25.4. There is no universal exact-once delete

CDC pipelines involve retries and redeliveries; consumers must execute deletes idempotently. Deleting the same key twice can be idempotent, whereas decrementing a counter twice must be blocked via event ID deduplication.

---

## 26. Multi-resource deletions: transactions and sagas

When a customer deletes an account, systems must clean up:

~~~text
Customer document
Addresses
Saved payment references
Search profiles
Recommendations
Sessions
Caches
Analytics identifiers
Object storage attachments
~~~

### 26.1. A single NoSQL transaction has a finite boundary

Deleting a Customer document in MongoDB or DynamoDB never atomically deletes records in Redis, Kafka, Search, and object storage.

### 26.2. State-machine workflow

Pattern:

~~~text
DELETE_REQUESTED
  -> AUTHORITY_UPDATED / NO_LONGER_ACCESSIBLE
  -> OUTBOX_DELETE_EVENT_COMMITTED
  -> DOWNSTREAM_PROJECTIONS_DELETED
  -> PHYSICAL_PURGE_QUEUED
  -> PURGE_VERIFIED
~~~

Depending on policy, unreachable downstream stores trigger bounded retries or quarantine tracking, ordered to satisfy security and SLA deadlines.

### 26.3. Outbox

Where local DB transactions apply:

~~~text
BEGIN TRANSACTION
  Mark Customer as deleted / apply deletion in source
  INSERT Outbox(
    eventId,
    entityKey,
    eventType=CustomerDeleted,
    sourceVersion
  )
COMMIT
~~~

Relays publish events post-commit. Because relays may retry, consumers still require idempotency.

### 26.4. Transactional outbox does not purge everything instantly

It commits source mutations alongside **event emission intent** within the local boundary, yet downstream propagation remains an eventual workflow requiring tracking and SLAs.

---

## 27. Soft delete, hard delete, and privacy constraints differ

### 27.1. Soft delete as an intermediate step

Setting `deleted=true` hides records immediately while keeping versions intact for CDC and projections. Raw fields remain on disk, so never call it physical erasure.

### 27.2. Hard delete at source does not erase history

Data can persist inside:

- CDC before-images.
- Kafka event payloads.
- DLQs and retry logs.
- Source replicas.
- Backups and snapshots.
- Export files.
- Search and Analytics stores.
- Caches and offline client devices.

### 27.3. Data minimization

Delete events should carry opaque IDs, tenant IDs, versions, and operations rather than full addresses, emails, or phone numbers. Use non-PII reason codes for audits.

### 27.4. Backup restores can resurrect data

A snapshot taken prior to deletion may be restored weeks later. Maintain deletion ledgers/watermarks and restore pipelines that reapply deletions before serving restored data.

### 27.5. Legal retention rules depend on context

Erasure duties, accounting retention, legal holds, and backup policies vary by jurisdiction, data class, and contract. Always obtain legal/privacy review rather than inventing a universal “one-size-fits-all” TTL.

### 27.6. Crypto-erasure has limits

Destroying encryption keys renders ciphertext unreadable under proper encryption designs, yet teams must check shared keys, plaintext replicas, caches, logs, backups, and metadata. Never treat key deletion alone as a complete deletion workflow without verification.

---

## 28. Deletes in event-sourced systems vs. current-state tables

### 28.1. Event sourcing

An event log might hold:

~~~text
CustomerCreated
CustomerAddressUpdated
CustomerDeleted
```

When rebuilding state, consumers apply `CustomerDeleted` in sequence. Once log retention truncates older events, full historical replay is no longer possible.

### 28.2. Compacted state topic

A `customer-state` topic holds latest key values and tombstones. It efficiently bootstraps materialized state, yet drops actors, reasons, and intermediate steps.

### 28.3. Two streams coexisting

~~~text
customer-events (business event history)
customer-state  (compacted latest state)
~~~

Establish clear contracts so one logical deletion does not trigger duplicate business actions or notifications.

### 28.4. Rebuilding from old snapshots

A snapshot taken before `CustomerDeleted` must **tail** past the delete event before taking effect. If the snapshot lacks the marker and logs purged the event, fall back to authoritative current state or the deletion ledger.

---

## 29. Event ordering across delete and recreate of the same ID

Scenario:

~~~text
v4: CREATE user-42
v5: DELETE user-42
v6: CREATE user-42 (if domain allows recreation)
```

If a consumer receives v6 followed by v5 and applies them in arrival order, it wipes the newly created entity.

### 29.1. Generation tracking

Pattern:

~~~text
EntityKey = tenantId + stableId + generation
```

When public identifiers can be reissued, increment `generation` across lifecycles or rotate immutable internal IDs.

### 29.2. Avoid reusing IDs whenever possible

Fresh immutable internal identities prevent stale deletes from colliding with new entities, while public aliases map separately.

### 29.3. Physical CDC deletes rarely create new generations automatically

If a source row is hard-deleted and re-inserted under the same primary key, a CDC stream carrying only keys and timestamps struggles to separate lifecycles. Add authoritative versions/generations in the domain layer where needed.

### 29.4. Stale updates after deletion

Even without recreation, a late `UPDATE`/`UPSERT` resurrects the record if projections discard versioned tombstones too early.

---

## 30. Consistency and ACK scopes on deletion

Systems distinguish separate milestones:

- **Source delete committed:** authoritative database acknowledged per write concern.
- **CDC emitted:** connector published the event.
- **Projection updated:** consumer applied the change to a specific downstream store.
- **Global delete observed:** all listed read paths reflect deletion.
- **Physical purge verified:** scoped copies and snapshots are purged.

These are distinct guarantees.

### 30.1. Never equate source ACKs with CDC completion ACKs

Returning `204 No Content` upon source commit does **not** prove Search or caches cleared. API contracts may permit eventual propagation, provided latency bounds are documented.

### 30.2. When permission revocation must be immediate

For security revocations, enforce checks against the authoritative store upon source commit rather than waiting on cached projections or invalidation streams. CDC lag must never extend unauthorized access.

### 30.3. Delete propagation SLOs

Example:

~~~text
99% CustomerDeleted events reflected in Search
within 60 seconds after source commit,
under healthy CDC connectivity.
```

This is an **illustrative SLO**; monitor event timestamps, connector lag, consumer apply times, and missing rates.

### 30.4. Delete verification as a workflow

Track critical deletions via durable deletion request IDs and per-destination ACKs; never treat an absent Redis cache key as compliance proof.

---

## 31. Monitoring and alerting

| Group | Metrics | Question answered |
|---|---|---|
| Source change log | Oplog/stream oldest position, age | Does the connector still have enough history to resume? |
| CDC connector | Lag, retries, snapshot state | Are deletes flowing from source to broker? |
| Kafka | Earliest/latest offsets, retention, compaction | Are events/tombstones still readable? |
| Consumer | Per-partition lag / time lag, checkpoint age | Risk of exceeding the replay horizon? |
| Delete operations | Counts by entity/type/tenant | Unexpected drops or missing deletes? |
| Tombstones | Count, age, cleaner/compaction lag | Unprocessed markers or overly short retention? |
| Projection | Last applied version/watermark | Any version regression or bad replay? |
| Reconciliation | Source vs. projection deleted-key mismatches | Any resurrection or orphan records? |
| Restore | Backup age, restore drill results | Are rebuilds and restores safe? |
| Cassandra | Tombstone scans, GC/repair/compaction | Zombie data risk and read overhead? |
| DynamoDB | Stream lag, expired iterators, TTL backlog | Were any `REMOVE` events missed? |
| MongoDB | Resume failures, restarts, oplog window | Is a resnapshot needed? |
| DLQ | Oldest delete event age, count, reason | Are delete events stuck? |
| Privacy | Open deletion requests, SLA breaches | Have all required targets purged? |
| Correctness | Reappeared deleted IDs | Did deleted data resurrect? |

### 31.1. Never monitor only aggregate consumer lag

Low average lag can hide one hot partition full of stuck deletes. Measure per-partition/key cohort lag and **oldest unprocessed event age**.

### 31.2. Never monitor only throughput

A consumer reporting 100,000 events/s while skipping tombstones is broken. Track separate counters for deletes applied, duplicates skipped, stale events rejected, unknown schemas, and DLQ routes.

### 31.3. Keyset reconciliation

Sample deleted keys and deletion request IDs to confirm downstream projections hide them (or retain valid tombstones) within SLA. Keep reconciliation privacy-safe without logging raw sensitive payloads.

---

## 32. Fault-injection matrix for CDC deletes

| ID | Scenario | Key oracle |
|---|---|---|
| D01 | Single physical DELETE at source | CDC captures key; projection deletes |
| D02 | Soft delete `deleted=true` | Consumer honors flag; never surfaces item |
| D03 | Duplicate delete event | Applied idempotently; zero duplicate side effects |
| D04 | Delete arrives before older upsert | Version guard prevents resurrection |
| D05 | Delete arrives after newer recreate | New incarnation stays intact |
| D06 | Consumer crash after projection delete, before offset commit | Replays safely |
| D07 | Consumer commits checkpoint before delete write, then crashes | Data loss caught; protocol corrected |
| D08 | Consumer offline within retention | Full catch-up and replay |
| D09 | Consumer offline past retention | Rebootstrap triggered; no fake resume |
| D10 | Source log expires before connector reads | Triggers recovery/snapshot alert |
| D11 | Kafka compacted tombstones retained long enough | Rebuild reflects deletions accurately |
| D12 | Kafka tombstones GC'd prior to rebuild completion | Detected; stale state rejected |
| D13 | Debezium `op=d` + tombstone | Does not double-count business deletes |
| D14 | JSON deserializer rejects null payload | Consumer routes/handles null tombstones properly |
| D15 | Key serialization/partitioning changes | Delete finds legacy keys or runs key migration |
| D16 | Delayed DynamoDB TTL removals | Business expiry still enforced on time |
| D17 | MongoDB pre-image unavailable | Deletes succeed via `documentKey` alone |
| D18 | Cassandra node offline past GC horizon | Zero zombie data; proper reseed |
| D19 | Redis invalidation Pub/Sub dropped | Fallback TTL/version checks hold |
| D20 | Upsert-only backfill into old projection | Orphan keys absent from source caught |
| D21 | Snapshot + tail CDC rebuild | Zero gaps or duplicate effects |
| D22 | Restoring backup predating deletion | Deleted PII does not resurrect |
| D23 | Cross-region failover | Delete events and versions never regress |
| D24 | Consumer processes same delete 10 times | Idempotency ledger/version holds |
| D25 | DLQ receives raw before-image | Data minimization/redaction enforced |
| D26 | Kafka topic `compact,delete` | Bootstrap/retention assumptions verified |
| D27 | Full snapshot with reused keys | Generation/version conflicts handled |
| D28 | Analytics aggregates incremented then deleted | Compensation/rebuild aligns with domain |
| D29 | Concurrent TTL + manual delete | Zero duplicate side effects |
| D30 | Mixed connector versions / SMTs | Both envelopes and tombstones decoded cleanly |
| D31 | Application restarts after losing checkpoints | Safe replay via proper offset rules |
| D32 | Source DB partition/replication lag | Local ACK never misreported as global purge |

Destructive tests (network partitions, forced TTL/tombstone GC, corruption, restores) must run strictly in **approved staging or disposable clusters**.

---

## 33. Test design D09: consumer exceeds log retention

### Setup

~~~text
Source key K exists in Analytics projection.
CDC events have finite retention.
Analytics consumer is stopped.
Source deletes K.
Downtime deliberately exceeds retention window in staging.
```

### Steps

1. Record initial snapshot/source position and consumer checkpoint.
2. Stop the consumer cleanly in staging.
3. Delete K at the authoritative source.
4. Confirm CDC emits the delete event per contract.
5. Wait until retained logs holding the delete expire.
6. Restart the consumer at its old checkpoint.
7. Observe out-of-range offsets, resume failures, or gap detectors.
8. Trigger rebootstrap/repair.
9. Compare K between source and projection.
10. Return consumer to serving only after data validation passes.

### Oracle

- The consumer **must never silently skip the gap**.
- On incomplete replay, it must initiate a rebuild rather than keeping stale state.
- K does not appear after rebuilt-projection cutover.
- Alerts and diagnostics explicitly surface the retention breach.

### Anti-pattern

~~~text
offset out of range -> reset to latest -> continue
```

Jumping automatically to `latest` drops every delete and update in the missed window. Use `latest` reset policies only when domain contracts allow data loss or after a full rebootstrap.

---

## 34. Test design D11/D12: tombstone compaction

### Setup

~~~text
Compacted topic:
  K -> value v1
  K -> value v2
  K -> null (tombstone)

Consumer rebuilds a state store from offset 0.
```

### Steps

1. Publish the sequence above to a staging topic.
2. Verify cleanup policies and tombstone retention settings.
3. Initialize an empty consumer state store.
4. Run a throttled rebuild and monitor completion time.
5. Observe cleaner passes removing old records and tombstones when eligible.
6. Verify final state omits K.
7. Repeat with a consumer starting from a **stale external state store**.
8. Enforce clear/rebuild gates if delete markers already expired.

### Oracle

A consumer **constructing fresh state from a consistently compacted log** may see zero records for K and arrive at the right state. A consumer carrying pre-existing state needs intact delete evidence or must wipe and rebuild. Never conflate these two scenarios.

### Note

Do not rely on arbitrary `sleep(n)` calls to force Kafka's log cleaner to trigger on command; monitor actual earliest offsets, log segments, and cleaner behavior.

---

## 35. Test design D18: Cassandra tombstones and stale replicas

### Setup

~~~text
RF=3.
K holds a value on A/B/C.
C offline.
A/B receive DELETE K.
```

### Steps

1. Inspect active repair and tombstone GC settings in staging.
2. Write data and execute `DELETE` per consistency contract.
3. Take C offline as defined by the scenario.
4. Verify tombstones exist on live replicas.
5. Simulate extended downtime and compaction per test policy.
6. Rejoin or reseed C per operational runbook.
7. Query K via reads/repairs.
8. Confirm zero zombie data and healthy compaction/repair metrics.

### Oracle

- Replicas offline past the horizon must be **reseeded/rebuilt cleanly** or barred from injecting stale state back into the cluster.
- K never reappears once deleted per contract.
- Repair logs confirm full token-range coverage.

### What not to do

Do not slash `gc_grace_seconds` in production merely to watch tombstones disappear faster; that risks real zombie data corruption.

---

## 36. Test design D22: restoring an old backup containing deleted data

### Setup

~~~text
T0: Backup contains Profile P.
T1: User deletes Profile P.
T2: CDC/consumers remove P from Search/Analytics.
T3: Restore backup T0 into a recovery environment.
```

### Oracle

- Before serving traffic, replay the deletion ledger and post-T0 source changes per policy.
- P never returns as an active profile.
- Downstream indexes keep P purged/hidden as required.
- Audit records avoid raw PII while proving remediation ran.
- Verify the restore workflow using deletion requests across multiple tenants.

### Key lesson

**A technically successful restore can still be a correctness failure** if the restored snapshot resurrects deleted data.

---

## 37. Runbook when a delete event fails to reach a consumer

### Step 1 — Define scope

- Which entity, key, and tenant?
- Was the source delete hard or soft?
- Outbox/domain events or raw CDC?
- Which downstream targets still hold it: Search, Analytics, Cache, Audit?
- Is the data privacy- or security-critical?

### Step 2 — Verify source commit

Query the authoritative source, version, and write concern. Never conclude a delete failed to commit based on a stale replica or GSI read.

### Step 3 — Inspect the connector

- Is the connector alive?
- Are source offsets/resume tokens valid?
- Does the oplog/stream history window still cover the checkpoint?
- Any schema, pre-image, or permission errors?
- Did an SMT filter out deletes unexpectedly?

### Step 4 — Inspect the broker/stream

- Correct topic, partition, and key?
- `op=d`, null tombstone, or both?
- Did retention or compaction strip required history?
- Where is earliest offset relative to consumer checkpoint?
- Any producer errors or connector DLQ messages?

### Step 5 — Inspect the consumer

- Is the consumer paused or offline?
- Did parsers reject null tombstones?
- Did delete events route to DLQ?
- Were offsets committed before projection writes?
- Do version guards block stale overwrites?
- Did key/schema migrations send deletes under mismatched keys?

### Step 6 — Contain exposed data

If privacy or security rules require immediate removal, block read paths, revoke access, or quarantine records within policy rather than passively waiting for consumer catch-up.

### Step 7 — Pick recovery strategy

- **Replay** if full history remains.
- **Rebuild projection** if history expired.
- **Reconcile against deletion ledger** to patch keysets.
- **Manual handling** when external side effects or strict legal timelines apply.

### Step 8 — Verify end-to-end

Read authoritative source and projections through documented consistency paths; check tombstone versions and ensure stale events cannot resurrect records.

### Step 9 — Prevent recurrence

Tune retention and consumer capacity, fix checkpoint ordering, enforce rebootstrap gates, add schema/null tests, tune lag alerts, and rehearse backup restores. Never blindly raise retention while ignoring inadequate consumer throughput.

---

## 38. CDC DELETE contract checklist

- [ ] Delete events carry stable entity keys and tenant scope.
- [ ] Event IDs remain immutable across retries.
- [ ] Operation type is explicit (`DELETE`, `op=d`, etc.).
- [ ] Consumers distinguish envelope deletes from Kafka null tombstones.
- [ ] Source commit semantics are documented clearly.
- [ ] Before-images are used only where necessary and guaranteed.
- [ ] Delete events avoid carrying unnecessary PII.
- [ ] Per-key ordering, version, and generation policies are enforced.
- [ ] Late-arriving old UPSERTs cannot resurrect deleted records.
- [ ] Duplicate deletes cause zero duplicate side effects.
- [ ] Both source log retention and broker retention are measured.
- [ ] Kafka tombstone retention aligns with compaction and rebuild plans.
- [ ] Consumer checkpoints advance strictly after durable applies.
- [ ] Out-of-range offsets and invalid resume tokens trigger explicit alerts/gates.
- [ ] Rebootstrap workflows exist when event history expires.
- [ ] Snapshots + tail CDC align at consistent checkpoints.
- [ ] Upsert-only backfills do not leave deleted keys orphaned in old projections.
- [ ] TTL physical cleanup delays are never confused with logical expiry timestamps.
- [ ] Cassandra tombstone GC is paired with repair/reseed policies.
- [ ] DynamoDB Streams, TTL, and OldImage settings match pipeline needs.
- [ ] MongoDB pre-images, resume tokens, and oplog windows are validated.
- [ ] Redis keyspace notifications are never treated as durable CDC.
- [ ] Search, Analytics, and Cache define explicit delete propagation SLOs.
- [ ] Backup restores never resurrect deleted data.
- [ ] Privacy/security reviews and sanitized audits are established.
- [ ] Metrics track delete lag, DLQs, tombstones, and reconciliation diffs.
- [ ] Incident runbooks separate replayable recovery from mandatory rebuilds.
- [ ] Tests cover offline consumers, late updates, failovers, TTLs, compaction, and restores.

---

## 39. Exercise 1 — Comparing tombstones

Given five cases:

~~~text
A. Cassandra DELETE row K.
B. Debezium emits op=d with JSON envelope.
C. Kafka record with key K and value=null.
D. MongoDB document has deleted=true.
E. DynamoDB Streams emits REMOVE.
```

Create a comparison table covering:

1. Is it a storage marker, business state, or stream event?
2. Which component generates it?
3. How long does it persist?
4. Does it hold enough data for a consumer to clear a read model?
5. Does it automatically purge PII from backups?
6. When a consumer goes offline for a week, what must be checked?

**Hint:** A, B, and C are distinct mechanisms; D is a soft delete, and E is a configured change-stream record.

---

## 40. Exercise 2 — Calculating backlog and retention

A CDC topic receives 3,000 records/s. The consumer stays offline for 4 hours. Upon recovery, it processes 7,000 records/s steadily while the source continues emitting 3,000/s.

1. Calculate backlog after downtime.
2. Calculate net drain rate.
3. Calculate idealized catch-up duration.
4. Calculate total elapsed time from downtime start until full catch-up.
5. If topic retention is only 5 hours, what breaks?
6. If the topic compacts with tombstones, is raising `retention.ms` alone sufficient?
7. If upstream DynamoDB Streams holds a shorter window, who triggers rebootstrap?
8. Propose alerts keyed on the age of the earliest unprocessed event.

Hint:

\[
B=3000\times4\times3600
=43\,200\,000.
\]

\[
T_c=\frac{43\,200\,000}{7000-3000}
=10\,800\text{ s}=3\text{ hours}.
\]

Ideal total elapsed time is 7 hours, excluding failovers and throughput variance.

---

## 41. Exercise 3 — Delete, late update, and recreate

Event sequence:

~~~text
v10 UPSERT(K, name="An")
v11 UPDATE(K, name="Binh")
v12 DELETE(K)
v13 CREATE(K, name="Chi") — if domain allows
```

Consumer receives in arrival order:

~~~text
v12, v10, v13, v11
```

1. After each arriving event, what should logical state and `lastVersion` be?
2. If domain rules forbid recreation, how should v13 be handled?
3. If IDs can be reused under new generations, how does the model adapt?
4. If the consumer deletes the physical row on v12 and drops `lastVersion`, what breaks?
5. Write a JUnit test guarding against stale replays.
6. If v11 were a delta update, how should gaps be handled?

---

## 42. Exercise 4 — Debezium and Kafka compacted topics

A connector emits:

~~~text
key K, value {"op":"d","before":{...},"after":null}
key K, value null
```

1. Do these two records represent two separate business deletes?
2. How should a consumer handle `value=null`?
3. What scenario does `delete.retention.ms` protect?
4. If a tombstone compacted away while a consumer rebuilds an **empty state store**, what happens?
5. What if a consumer holds a **pre-existing state store** that still contains K?
6. If key serialization changes after a migration, how do you purge old keys?
7. Under `cleanup.policy=compact,delete`, what additional risks arise?

---

## 43. Exercise 5 — TTL and point-in-time correctness

A reservation has:

~~~text
expiresAt = 10:00:00
DynamoDB TTL service deletes item at 10:07:00
CDC REMOVE reaches consumer at 10:07:05
```

1. Should the reservation be considered valid at 10:03?
2. Should quota release wait until `REMOVE` arrives?
3. If quota enforcement must be atomic, what pattern fits?
4. If downstream systems rely solely on TTL delete timestamps, how large is the skew?
5. If region B receives replicated TTL deletes lacking service-identity metadata, how should consumers behave?
6. Design an explicit `ReservationExpired` event with request/version metadata.
7. What audit/retention metadata suffices without retaining excessive PII?

---

## 44. Exercise 6 — Cassandra zombie data

A Cassandra cluster uses `RF=3`. One replica stays down for an extended period while deletes and compactions happen on the surviving replicas.

1. Why does Cassandra write tombstones?
2. Why is purging tombstones prematurely dangerous?
3. How does `gc_grace_seconds` relate to repair?
4. When a node exceeds the offline horizon, should you reseed it or just let it rejoin?
5. Does raising read consistency level alone fix every scenario?
6. Outline staging test steps to reproduce and verify protection.
7. How do high tombstone counts affect read performance?
8. Why can you not treat Cassandra tombstone retention like Kafka event history?

---

## 45. Exercise 7 — Rebuilding a Search index after log expiry

A Search index is driven by MongoDB change streams. After a 5-day consumer outage, the oplog no longer holds the resume token, leaving Search holding documents deleted during the outage.

Design the recovery plan:

1. Confirm stream history cannot be resumed safely.
2. Start a snapshot aligned consistently with a source position.
3. Build a **brand-new empty** index instead of upserting into the old one.
4. Tail change events from the snapshot checkpoint.
5. Apply deletes with version checks.
6. Compare key counts and sample deleted IDs.
7. Verify privacy-sensitive keys prior to serving.
8. Switch aliases/read routing to the new index cleanly.
9. Define rollback and old-index cleanup plans.
10. Monitor retention and catch-up headroom to prevent recurrence.

---

## 46. Exercise 8 — Designing an end-to-end data deletion protocol

Application stack:

~~~text
Source: MongoDB
CDC: change streams -> Debezium-like pipeline
Broker: Kafka
Consumers: Search, Analytics, Email preference view
Cache: Redis
Backups: nightly snapshots
Clients: may stay offline for 7 days
```

Write a **Delete Contract** covering:

- Entity IDs, event IDs, source versions, and generations.
- Commit/ACK semantics at the source.
- CDC event types and Kafka tombstone policies.
- Source log and Kafka log retention targets.
- Consumer checkpoints, replay, and rebootstrap thresholds.
- Handling late upserts and recreates.
- TTLs and logical expiration rules.
- Read models and cache invalidation.
- Backup restores paired with a deletion ledger.
- Privacy and data minimization rules.
- Propagation SLOs and verification checks.
- Incident runbook.
- Failure-test matrix covering at least 12 fault modes.

Explain why **deleting from the source** is only one milestone in this chain.

---

## 47. Common misconceptions

| Misconception | Reality |
|---|---|
| “Once deleted in the DB, Search updates automatically.” | Search must receive and apply the delete or rebuild |
| “Soft delete equals hard delete.” | Soft delete leaves records and payloads on disk |
| “A Kafka tombstone is JSON `{deleted:true}`.” | Tombstones are keyed records with `value=null` |
| “Debezium `op=d` is the Kafka tombstone.” | The delete envelope and null tombstone can be two separate records |
| “`after:null` always means delete.” | Requires operation/schema context |
| “Log compaction keeps all events.” | Compaction retains latest state per key; history can vanish |
| “Compacted tombstones never expire.” | Markers follow `delete.retention.ms` and compaction rules |
| “`retention.ms` alone governs tombstones.” | Inspect `delete.retention.ms` and cleanup policies |
| “Saved offsets mean Kafka still holds the events.” | Log segments may have expired past retention |
| “Kafka retains 7 days, so CDC can go down 7 days.” | Source oplog/stream retention is separate |
| “CDC deletes always include full before-images.” | Depends on source engine and config |
| “TTL expiry fires DELETE events instantaneously.” | Background physical sweeps lag behind logical expiry |
| “Every DynamoDB `REMOVE` is user-initiated.” | TTL purges emit `REMOVE` too |
| “Cassandra tombstones equal Kafka null records.” | Completely distinct mechanisms |
| “Lowering `gc_grace_seconds` always improves Cassandra.” | Can trigger zombie data resurrection |
| “Redis expired notifications are durable CDC.” | Pub/Sub drops events when offline |
| “Adding consumer threads guarantees replay catch-up.” | Retention may expire or drain rate may stay negative |
| “Resetting offsets to `latest` on restart is harmless.” | Silently drops all missed deletes |
| “Upsert-only backfills rebuild cleanly.” | Orphan deleted keys stay in old projections |
| “Late updates after a delete can recreate records.” | Version/generation guards must block stale writes |
| “Purging payloads means dropping all metadata.” | Tombstones/ledgers may be needed to block resurrection |
| “Source ACK means all read models deleted the item.” | CDC propagation is asynchronous |
| “Restoring an old backup does not affect deletes.” | Can resurrect deleted PII |
| “Running a `DELETE` consumer twice is always safe.” | Counters and side effects can double-apply |
| “Logs and DLQs never retain deleted data.” | Before-images and keys can carry PII |
| “Raising retention is the only fix.” | You can rebootstrap and reconcile from source |
| “Keeping tombstones forever is free.” | Costs storage, compaction, and read latency |
| “Consistent read models equal full audit proof.” | Deletion ledgers and scoped ACKs are separate |

---

## 48. Summary

The lifecycle of data deletion in NoSQL + CDC architectures never ends at the `DELETE` statement. It spans **source commits, change logs, connectors, brokers, consumer checkpoints, projections, caches, backups, and restore workflows**.

Key principles:

1. **Distinguish deletion types and tombstones.** Business deletes, storage tombstones, CDC `op=d`, and Kafka null-value tombstones are distinct concepts.
2. **Delete events need clear identity and ordering.** Stable keys, event IDs, and source versions/generations enable accurate deletes and block late replays.
3. **Log retention limits correctness.** Once source or broker history expires, consumers cannot resume blindly and pretend all deletes were seen.
4. **Kafka compaction drops history.** Tombstones also have finite lifespans; align snapshots and rebuilds with marker retention and starting projection state.
5. **Manage Cassandra tombstones alongside repair and GC.** Garbage collection ahead of stale-replica repair revives zombie data.
6. **Physical TTL sweeps do not guarantee point-in-time expiry.** Enforce business expiration against authoritative timestamps.
7. **Build idempotent, version-aware consumers.** A stale `UPSERT` arriving after a `DELETE` must never resurrect deleted records.
8. **Backups and rebuilds are real resurrection vectors.** Reapply deletion ledgers before exposing restored data.
9. **Verify privacy and security deletions end-to-end.** Raw PII can linger in before-images, logs, DLQs, and exports long after source deletion.
10. **Once past retention horizons, rebootstrap with reconciliation**—never silently seek to `latest` and discard missed changes.

**Key takeaway: “A record is truly deleted under system contract only when every required target holds verified proof of deletion, and no stale replica, delayed event, or restored backup can unlawfully bring that data back.”**
