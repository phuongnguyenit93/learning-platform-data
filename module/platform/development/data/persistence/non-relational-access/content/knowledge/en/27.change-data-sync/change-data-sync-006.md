# Distinguishing Updates, Deletes, and Expirations When Syncing to Other Systems

Suppose a learning platform stores user progress in MongoDB, uses Redis to cache progress, Cassandra to store activity events, Neo4j to build a skill graph, and a search index to display content. A learner just renamed a course and then requested deleting a learning history record. Simultaneously, a Redis cache key expires naturally after 10 minutes, and a MongoDB document is cleaned up by the TTL monitor after its retention period. If all of these are turned into a single generic `DELETE` event, three severe failures can happen:

- Redis cache expires yet a consumer interprets it as **deleting business progress**, unintentionally deleting the source record.
- An intentionally **deleted document** reappears because an older `UPDATE` event replays after `DELETE`.
- MongoDB/DynamoDB/Cassandra physically deletes via TTL while destination systems **never receive an event**, leaving behind sensitive data or invalid search index entries.

The issue is not merely identifying a database command. A multi-store system must distinguish **business intent**, **logical changes**, **physical changes**, **effective times**, **how events are observed**, and **delivery guarantees**. During synchronization, "record not found" is not enough to conclude the user deleted it; "`expiresAt` in the past" also does not prove the engine emitted a reliable deletion event.

This lesson belongs to the **Change and Data Synchronization** chapter, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module examines how Java applications access document, key–value, wide-column, and graph stores using MongoDB, Redis, Cassandra, and Neo4j, while evaluating drivers, reads/writes, indexes, consistency, transactions, scaling, and error handling. This lesson additionally uses DynamoDB and Kafka/Debezium to illustrate TTL and CDC pitfalls. The goal is designing **auditable synchronization contracts**, without assuming every product shares the same APIs or semantics.

> **Rule:** `UPDATE`, `DELETE`, and `EXPIRE` must have **distinct semantics in domain events**. Physical cleanup operations and cache evictions are never automatically treated as business deletion decisions. Consumers apply changes only after verifying the **right entity, right tenant, right version, and right policy**.

## 1. Learning Objectives and Running Scenario

After this lesson, learners can:

1. Explain the differences between **updates**, **intentional deletes**, **soft deletes**, **TTL expirations**, **evictions**, and **compaction**.
2. Design `UPSERTED`/`DELETED`/`EXPIRED` domain events with `aggregateId`, `version`, `operationId`, timestamps, and causes.
3. Use **tombstone/version gates** to keep late-arriving events from resurrecting deleted data.
4. Distinguish **CDC** produced from change logs from a **transactional outbox** explicitly recording business intent.
5. Understand practical observation behavior across MongoDB Change Streams, Redis keyspace notifications, Cassandra TTL, Neo4j, and DynamoDB TTL/Streams.
6. Implement Java publishers/consumers with **checkpoints, idempotency, retries, DLQs, reconciliation**, and tenant permissions.
7. Test synchronization under duplicate events, reordering, delayed TTL cleanup, lost streams, and schema changes.

**Running dataset:** `LearningProgress` keyed by `tenantId=t1, userId=u42, lessonId=l03`, `state=COMPLETED`, `version=7`. Authoritative source is MongoDB; Redis stores a cached copy with a 10-minute TTL, Neo4j stores `(User)-[:COMPLETED]->(Lesson)`, and Cassandra stores event history. Event `v8` modifies state; `v9` deletes progress; later an old retry of `v8` arrives again.

```mermaid
flowchart LR
    U["Java command API"] --> M["MongoDB source of truth"]
    M --> O["Outbox / CDC"]
    O --> B["Durable event stream"]
    B --> R["Redis cache projection"]
    B --> C["Cassandra activity history"]
    B --> N["Neo4j relation projection"]
    B --> S["Search / read model"]
    O -. "checkpoint + reconcile" .-> B
```

The diagram shows **one authoritative source** and multiple projections; it does not imply a shared transaction across the four stores.

## 2. Terminology Map: Six Non-Equivalent Phenomena

| Phenomenon | Who Decides? | Observable Signal | Proper Effect at Destination |
| --- | --- | --- | --- |
| **UPDATE** | Business command or data modification | CDC update/replace, outbox `UPDATED` | Update the right fields/version and perform needed invalidation |
| **Intentional DELETE** | Authorized user or business rule | Domain event `DELETED`; CDC delete if source removed it | Hide/delete projection, preserve anti-resurrection proof |
| **SOFT DELETE** | Business sets `deletedAt/status` | Usually an **update** at the CDC level | Consumer must interpret logical state as removed from read results |
| **EXPIRATION** | `expiresAt`/TTL policy | Can be an intentional business event or delayed physical cleanup | Remove domain projection only if contract states expiration means that |
| **EVICTION** | Cache engine removes due to memory pressure/policy | Redis `evicted` event if configured and observed | Normal cache miss/refresh; **never deletes the authoritative source** |
| **COMPACTION/garbage collection** | Storage engine cleans traces/regions | Not necessarily a CDC event per cleanup | Never treat as a new command; preserve tombstone/replay semantics |

**Major trap:** `SET deletedAt=...` in MongoDB is an `update` in CDC, yet a `delete` in the **domain**. Conversely, Redis `expired` may be a **physical cache deletion**, yet **does not** mean the learner deleted their progress.

### 2.1. Logical Deletion vs. Physical Deletion

- **Logical deletion:** the entity is marked invalid/excluded from user results; tombstones, audits, and versions can be kept.
- **Physical deletion:** records/bytes are removed by the engine from a storage location; can involve delays, replicas, snapshots, backups, and separate retention.
- **Privacy erasure:** data protection rules may require removal across multiple projections, logs, and backup lifecycles per policy; "hidden from API" does not prove bytes were purged everywhere.
- **Expire:** may simply mark a validity cutoff at time T, with a background process reclaiming bytes later at T+Δ.

**A system can be logically deleted yet not physically deleted; or lose a physical cache record while the business record remains valid.**

## 3. Two Axes to Separate: Domain Intent and Storage Observation

The exact same physical delete can arise from:

```text
A. User requests deletion    -> DELETE requested by user
B. Retention expires         -> background TTL worker removes record
C. Operator runs cleanup     -> maintenance removes old records
D. Cache evicts LRU key      -> Redis drops cached item
E. Schema migration          -> replace collection/table/read model
```

A CDC record showing only `operationType=delete` (e.g., MongoDB Change Stream) **is insufficient** to prove cause A versus B in every setup. Similarly, a `REMOVE` event in DynamoDB Streams must be interpreted via `userIdentity`/source details when available and per region/version; it does not automatically mean "user requested delete".

### 3.1. Classify from the Application Before the Database

Good design prioritizes **intentional domain events**:

```json
{
  "eventType": "PROGRESS_DELETED",
  "reason": "USER_REQUEST",
  "aggregateType": "LearningProgress",
  "aggregateId": "t1/u42/l03",
  "tenantId": "t1",
  "version": 9,
  "operationId": "evt-991/progress-delete",
  "occurredAt": "2026-11-29T08:00:00Z"
}
```

Compared to an infrastructure event:

```json
{
  "eventType": "CACHE_KEY_EXPIRED",
  "cacheKey": "progress:t1:u42:l03",
  "observedAt": "2026-11-29T08:10:03Z"
}
```

The second event only indicates the cache key was gone when the engine evicted it (if the event was received at all); it **never** authorizes deleting MongoDB progress or Cassandra audits.

### 3.2. When Is `EXPIRED` a Business Event?

For example, course access has `validUntil`. Upon expiration, business rules define `ACCESS_EXPIRED`; this can be a domain event updating graph/search/notifications. Yet to enforce behavior at the deadline, **authorization queries must check `validUntil`** even if the expiry event has not been emitted yet. An expiry scheduler can emit a versioned event after verifying state; never rely on physical TTL cleanup firing at the exact second to block access.

## 4. State Machine: Updates, Deletes, and Expirations Are Not One Boolean Flag

Suppose a progress record has these states:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: CREATE v1
    ACTIVE --> ACTIVE: UPDATE v2...
    ACTIVE --> DELETED: DELETE vN
    ACTIVE --> EXPIRED: DOMAIN_EXPIRE vN
    DELETED --> ACTIVE: RESTORE vN+1 (if policy allows)
    EXPIRED --> ACTIVE: RENEW vN+1 (if policy allows)
    DELETED --> [*]: purge physical later
    EXPIRED --> [*]: purge physical later
```

**`DELETED` and `EXPIRED` can both hide an entity from display**, yet they differ in cause, recoverability, audit obligations, and retention:

- User deletes typically carry `deletedBy`, `reason`, request timestamp, and privacy policies.
- Domain expirations typically carry `expiresAt`, policy reason, and renewal paths.
- Cache TTL never alters domain state.
- Restore/Renew **must not** merely replay an old `UPDATE`; they require a new command, proper permissions, and a **higher version**.

### 4.1. Never Treat `null` as a Universal Delete

These payloads are not equivalent:

```json
{"operation":"PATCH","set":{"displayName":"An"}}
```

```json
{"operation":"PATCH","unset":["avatarUrl"]}
```

```json
{"operation":"DELETE","aggregateId":"t1/u42/l03"}
```

A `PATCH` omitting `avatarUrl` does not mean deleting the avatar. `unset`ting one field does not mean deleting the whole document. A `REPLACE`/snapshot event intentionally replaces the whole entity; fields absent from the snapshot may need to be removed from projections if the contract is **full replacement**. Without explicitly distinguishing patch vs. replace, consumers will retain stale fields or accidentally wipe valid ones.

## 5. Event Envelopes Informative Enough to Update and Prevent Resurrection

An event contract should carry:

| Field | Role |
| --- | --- |
| `eventId` / `operationId` | Delivery/idempotency identifier of the operation |
| `tenantId` + `aggregateType` + `aggregateId` | Entity identity, permission scope, and ordering key |
| `aggregateVersion` | Authoritative logical order assigned per aggregate |
| `eventType` | `UPSERTED`, `PATCHED`, `DELETED`, `DOMAIN_EXPIRED`, `RESTORED`... |
| `reason` | User request, retention policy, access policy, maintenance where applicable |
| `occurredAt` | When the business command committed/took domain effect |
| `effectiveAt` | When the state becomes logically effective; may differ from write time |
| `expiresAt` | Logical policy expiration time; **not automatically physical purge time** |
| `schemaVersion` | Event format and consumer upgrade path |
| `payload` or `patch` | Projection data permitted to be consumed |
| `sourceCheckpoint` / `traceId` | Reconciliation, observability, and recovery (never as domain version) |

Two events for the same aggregate:

```json
{
  "eventId": "evt-990",
  "eventType": "PROGRESS_UPDATED",
  "tenantId": "t1",
  "aggregateType": "LearningProgress",
  "aggregateId": "t1/u42/l03",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T07:55:00Z",
  "schemaVersion": 1,
  "payload": {
    "state": "IN_PROGRESS",
    "completionPercent": 80
  }
}
```

```json
{
  "eventId": "evt-991",
  "eventType": "PROGRESS_DELETED",
  "tenantId": "t1",
  "aggregateType": "LearningProgress",
  "aggregateId": "t1/u42/l03",
  "aggregateVersion": 9,
  "occurredAt": "2026-11-29T08:00:00Z",
  "reason": "USER_REQUEST",
  "schemaVersion": 1
}
```

If a consumer receives `v9 DELETE` before `v8 UPDATE`, it must retain a version-9 watermark/tombstone so it **does not apply v8**, even if the target record was physically deleted.

### 5.1. Domain Version Differs from System Time

Using `occurredAt` timestamps alone for ordering risks clock skew, late arrivals, retries from other nodes, coarse clock precision, and concurrent source updates. A **monotonically increasing per-key aggregate version** is far more reliable when enforced under conditional writes/CAS or transactions at the source.

If multiple concurrent sources write the same aggregate without a shared version allocator, use a different conflict-resolution model: single writer, appropriate vector clocks/CRDTs, CAS at the authoritative source, or explicit conflict resolution. Never assign `version` as a random number and pretend it preserves order.

### 5.2. `expiresAt` Must Never Replace Tombstone Versions

A cache entry has `expiresAt=08:00`, and at 08:05 Redis removes the key. If the consumer loses both the payload **and version 9 of the delete event**, replaying v8 can `SET` the key again and resurrect data. Therefore, the **version/tombstone gate must live long and durably enough** across the replay window; never place all deletion proof inside the same short-TTL key and assume it is safe.

## 6. Behavior Matrix When Syncing Across Datastores

| Source Event / Change | MongoDB Authoritative Source | Redis Cache | Cassandra History/Read Model | Neo4j Graph | Search/Index |
| --- | --- | --- | --- | --- | --- |
| **UPDATE v8** | Commit state v8 | Invalidate/replace cache if version permits | Append event v8 or update projection by version | Update node/properties/edges per domain | Update document/index v8 |
| **DELETE v9** | Mark deleted or delete per policy; keep version gate | Delete/invalidate cache; block v8 recreation | Record deletion event/tombstone for projection | Remove/soft-delete scoped nodes/edges | Remove/mark inaccessible immediately per permissions |
| **DOMAIN_EXPIRE v10** | Mark expired, update entitlement/status | Invalidate cache | Append domain expiration event | Remove access relation if rules require | Hide expired documents |
| **Redis TTL expiry** | **No change** | Cache miss is normal | **No change** | **No change** | **No change** |
| **Redis eviction due to memory** | **No change** | Cache miss and authorized refill | **No change** | **No change** | **No change** |
| **Source TTL cleanup** | Physical delete per engine; not second-exact | Needs authoritative delete event if deletion required | Delete only with explicit contract/reconciliation | Same | Same |

**Compatibility principle:** the authoritative source produces **intent events**; destinations can apply them as physical deletes, logical tombstones, cache invalidations, or relationship updates. Never force every datastore to represent deletion the exact same way.

### 6.1. Never Delete Audit Data Just Because a Cache Expired

Cassandra event history may retain business records under retention/audit policies. A Redis cache hitting TTL is no signal to delete Cassandra rows. Privacy-driven personal data erasure requires an authorized **erasure workflow** with clear scope/retention, not cache expirations.

### 6.2. TTL Is a Per-Layer Policy

`expiresAt` on a cache key may be 10 minutes; MongoDB retention 90 days; Cassandra events 1 year; Neo4j graph relationships their own lifecycle. Each TTL serves a different purpose. A Redis TTL expiry must never copy straight over to Cassandra TTL or MongoDB deletion unless explicitly defined by domain policy.

## 7. Timing Traps: When Did It Occur vs. When Was It Observed?

Define four timestamps:

- `occurredAt`: when the business change was accepted/committed.
- `effectiveAt`: when the state becomes logically active; can be in the future.
- `expiresAt`: logical expiration cutoff per policy.
- `observedAt`: when a consumer/CDC/TTL monitor saw the change.

```text
08:00:00  access validUntil passes -> domain no longer valid
08:00:05  Java API must still deny access based on validUntil
08:02:00  expiry scheduler emits ACCESS_EXPIRED v12
08:12:00  storage TTL worker physically deletes record
08:13:00  CDC consumer receives deletion log
```

Never synchronize by assuming `observedAt == expiresAt`. For resources that must lose access at 08:00, **check permissions on the read/access path** against authoritative data even if the expiration event or physical cleanup lags.

### 7.1. Use UTC for Absolute Instants

`expiresAt` should be an instant with an unambiguous timezone (ISO 8601 UTC or epoch per contract). In Java, prefer `Instant` and `OffsetDateTime` to avoid local date comparison bugs. For policies like "expires end of day in Asia/Ho_Chi_Minh", convert **local calendar date → UTC instant** before storing. Never store a timezone-less string like `"2026-11-29 23:59"` and let each consumer interpret it differently.

### 7.2. Grace Periods and Late Processing

Domain expiration may include grace periods/renewals. `EXPIRED` should only be emitted when the condition still holds at emission time and **matches the version**. If a user renews access at v11, a job scanning stale v10 expiry candidates must not emit `v12 EXPIRED` based on stale state without rechecking conditions. Use CAS/transactions and idempotent schedulers.

## 8. How Does CDC Differ from Transactional Outbox?

**Change Data Capture (CDC)** captures changes that occurred in a database via change logs/streams (or product-specific techniques). **Transactional outbox** writes a domain event inside the **same transaction** as the business mutation, and a publisher relays the outbox to brokers/targets.

| Criterion | Pure Database CDC | Transactional Outbox |
| --- | --- | --- |
| Event source | Data change logs/notifications | Application-created event record |
| Knows "user delete" vs. "TTL cleanup"? | Uncertain; usually sees only operation type/metadata | Explicitly records `reason` and command intent |
| Carries `aggregateVersion`/`operationId` | Only if columns/fields exist or metadata enriched | Proactively included in event schema |
| State and event sync | Follows committed source changes | Shares source transaction when supported |
| Needs connector/publisher? | Yes: change stream/log reader | Yes: outbox poller or CDC on outbox |
| Duplicate delivery | Possible on replay/restart | Possible if publish succeeds then ACK is lost |
| Multi-store exactly-once? | **Not by default** | **Not by default** |

A very common strategy is **outbox + CDC on the outbox collection/table**. Here the database transaction guarantees state and outbox commit together, while CDC forwards well-defined domain events to the broker. This closes the forgotten-publish gap after commit, yet **does not** automatically make commits atomic across source, Kafka, Redis, Cassandra, and Neo4j.

### 8.1. Why Direct Dual-Write Easily Goes Out of Sync

```java
// Incorrect pseudocode regarding atomicity guarantees:
mongo.updateProgress(command); // Source commit succeeds
kafka.publish("PROGRESS_DELETED", event); // May time out
```

If the app crashes between the two calls, the source changed while the broker has no event. Reversing the order is also broken: publishing first and then failing the MongoDB update makes projections apply an event false to the source. Use an **outbox inside the same source transaction**, or a CDC model verified to reconstruct exact intent.

### 8.2. Outbox + CDC + Projector Sequence

```mermaid
sequenceDiagram
    participant API as Java command handler
    participant DB as MongoDB source
    participant OUT as Outbox
    participant CDC as CDC publisher
    participant BUS as Durable event stream
    participant PROJ as Redis/Neo4j/Cassandra consumer
    API->>DB: Transaction: update progress v9
    API->>OUT: Transaction: insert PROGRESS_DELETED v9
    Note over DB,OUT: Commit inside same MongoDB transaction
    CDC->>OUT: Read committed outbox entries
    CDC->>BUS: Publish domain event
    BUS-->>CDC: Ack
    Note over CDC,BUS: Publisher crash may cause redelivery
    BUS->>PROJ: At-least-once delivery
    PROJ->>PROJ: Check version/eventId, apply idempotently
    PROJ-->>BUS: Ack after apply or durable handoff
```

**Practical requirement:** MongoDB multi-document transactions require a supporting deployment topology (appropriate replica set or sharded cluster). When using transactions, understand sessions, write concerns, time limits, retries, and unknown commit outcomes on disconnects. Never trigger external side effects inside a transaction callback that the driver may retry.

## 9. Initial Snapshot + Change Stream: Avoiding Lost Changes at the Boundary

When building a new projection from scratch, you must:

1. Capture an **initial snapshot** at an identified point/checkpoint.
2. Capture **all changes occurring while the snapshot scans**.
3. Apply snapshot/change events under one consistent ordering/version rule.
4. Maintain durable checkpoints and rebuild/reconcile mechanisms.

**Trap:** "scan all of MongoDB first, then subscribe to the change stream" can drop records created and deleted in between. "Subscribe first, then scan" must still manage buffering/ordering: the scan may read newer versions while the stream still holds older ones, so arrival order cannot be applied blindly.

### 9.1. Verifiable Boundary Procedure

```text
T0: establish source stream position / high-water mark
T1: start durable capture/buffer from that position
T2: snapshot source entities in bounded pages
T3: write snapshot projection with source version
T4: replay buffered changes ordered per aggregate key
T5: switch to continuous CDC consumption
T6: retain checkpoint and monitor lag
```

The exact mechanism for obtaining checkpoints and consistent snapshots depends on MongoDB/DynamoDB/Cassandra/connectors; never take the Java machine's clock as a database resume token. **Version gates** block old snapshots from overwriting newer events, yet do not resolve deletions that occurred before capture started if the snapshot was inconsistent and lacks tombstones.

### 9.2. Understand Log Retention Windows

CDC streams have **finite retention**. If a consumer stops longer than the log window, old cursors/resume tokens can expire. When that happens:

- Stop applying data under the assumption all events were seen.
- Re-snapshot or run the designed resync mechanism.
- Keep status as "projection stale/incomplete"; never claim synchronized.
- Reconcile deleted entities, not only upserting surviving ones.
- Keep the new projector off the online read path until caught up.

**A backfill writing only existing entities will not remove deleted documents from the projection.** Proper rebuilds require mark-and-sweep within tenant/partition scope, tombstone ledgers, or rebuilding a new index/version with safe cutover.

## 10. MongoDB Change Streams: Operation Type Alone Does Not Describe Full Cause

MongoDB Change Streams on supported deployments emit changes such as `insert`, `update`, `replace`, and `delete`. Each event carries an `_id` **resume token**, `documentKey`, `ns`, `clusterTime`; additional fields depend on `operationType` and options/configuration.

| `operationType` | Reflects | What Consumer Must Clarify |
| --- | --- | --- |
| `insert` | New document created | Upsert/insert projection with source version |
| `update` | Certain fields modified | Use `updateDescription.updatedFields` and `removedFields` or fetch snapshot per contract |
| `replace` | Document replaced | Treat as **full replacement**; watch for fields omitted from snapshot |
| `delete` | Document physically deleted | Delete/hide projection; user/TTL/maintenance cause not known automatically |
| invalidate/DDL-related | Stream invalidated on drop/rename or DDL | Resume/rebuild appropriately; never treat as normal item delete |

### 10.1. Update Patch vs. Replace Snapshot

Suppose a MongoDB document is:

```json
{
  "_id": "t1/u42/l03",
  "state": "COMPLETED",
  "note": "Completed",
  "version": 7
}
```

When running `$unset: {note: ""}`, an `update` change event can report `removedFields=["note"]`. If a consumer reads only `updatedFields` and ignores `removedFields`, Redis/Search projections retain the stale note. For `replace`, fields absent in the new document must follow **full-snapshot semantics**; never blind-merge so removed fields linger.

### 10.2. `fullDocument=updateLookup` Is Not a Same-Instant Before/After Image

With `FullDocument.UPDATE_LOOKUP`, MongoDB **looks up the latest document** after the update when serving the change stream—not necessarily the exact snapshot of that single change if subsequent updates happened immediately after. The document may also no longer exist at lookup time. If stricter before/after images are needed, evaluate MongoDB **change stream pre/post images**, collection config, and retention for your server version.

**Never classify business events by inferring from current `fullDocument`** without a version/operation ID. Under rapid v8→v9 updates, v8's lookup `fullDocument` may carry v9 state; a naive consumer can mispublish `UPDATED v8` with v9's payload.

### 10.3. MongoDB TTL Monitor Deletes Documents Asynchronously

TTL indexes purge expired documents on a **background sweep schedule**, not precisely at `expiresAt`. TTL deletions can appear as `delete` in Change Streams, yet a delete change event **is not a standardized `EXPIRED` domain event** across deployments.

If accurate `ACCESS_EXPIRED` notifications are needed, use a **business scheduler** updating state + outbox under CAS prior to TTL cleanup, or store events in a separate durable source. Never rely on re-reading the document *after TTL deleted it* to obtain `version`/`reason`: it may already be gone.

### 10.4. Resume Tokens and Read Checkpoints

`ChangeStreamDocument.getResumeToken()` is a MongoDB-issued token, not an offset integer you can increment. Consumers must store tokens durably for recovery and advance **only after** the event/projection has applied or been durably handed off.

If publishing to Kafka succeeds and the process crashes before saving the token, the event will be re-read—**at-least-once**. Saving the token before publishing and crashing can lose the event. The solution is at-least-once + idempotent consumers or suitable outbox checkpoint transactions—**never** blindly saving tokens ahead of side effects.

### 10.5. Java Sync Driver: Consuming Change Events with Checkpoints

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.Document;

interface DurableHandoff {
    void submit(ChangeStreamDocument<Document> event);
    void checkpoint(org.bson.BsonDocument resumeToken);
}

static void pumpChanges(
        MongoCollection<Document> collection,
        DurableHandoff handoff) {

    try (MongoChangeStreamCursor<ChangeStreamDocument<Document>> cursor =
             collection.watch()
                 .fullDocument(FullDocument.UPDATE_LOOKUP)
                 .cursor()) {

        while (cursor.hasNext()) {
            ChangeStreamDocument<Document> change = cursor.next();

            // submit must complete or durably persist work
            // before checkpointing the token.
            handoff.submit(change);
            handoff.checkpoint(change.getResumeToken());
        }
    }
}
```

**This is intentionally a skeleton**, omitting reconnects, startup resume tokens, backpressure, shutdown, retries, invalidate handling, network errors, auth, and retention. On restart, resume from the saved checkpoint with `resumeAfter`/appropriate mechanism after checking event/token kind. On `invalidate`, `startAfter` support depends on API/version; never apply an arbitrary token blindly across all collection states.

The testable requirement is the ordering: **durable handoff → checkpoint**. Those two steps do not share a transaction with the broker, so crashes can create duplicates; consumers must be idempotent.

## 11. Java MongoDB: Transactional Outbox Written with Business Updates

A safe logical-delete command must update the aggregate version and insert an outbox event in **the same MongoDB transaction** on a transaction-capable deployment. Snippet illustrates the Java Sync Driver, not a complete controller:

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;

final class ProgressDeletionService {
    private final MongoClient client;
    private final MongoCollection<Document> progress;
    private final MongoCollection<Document> outbox;

    ProgressDeletionService(
            MongoClient client,
            MongoCollection<Document> progress,
            MongoCollection<Document> outbox) {
        this.client = client;
        this.progress = progress;
        this.outbox = outbox;
    }

    void delete(
            String authorizedTenant,
            String userId,
            String lessonId,
            long expectedVersion,
            String stableEventId) {

        String key = authorizedTenant + "/" + userId + "/" + lessonId;
        long nextVersion = Math.addExact(expectedVersion, 1L);
        Instant now = Instant.now();

        // Event ID and intent content are constructed BEFORE the callback
        // because the driver may retry the transaction callback.
        Document event = new Document("_id", stableEventId)
            .append("eventType", "PROGRESS_DELETED")
            .append("reason", "USER_REQUEST")
            .append("tenantId", authorizedTenant)
            .append("aggregateId", key)
            .append("aggregateVersion", nextVersion)
            .append("occurredAt", Date.from(now))
            .append("schemaVersion", 1);

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                UpdateResult result = progress.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", key),
                        Filters.eq("version", expectedVersion),
                        Filters.eq("lifecycleState", "ACTIVE")
                    ),
                    Updates.combine(
                        Updates.set("lifecycleState", "DELETED"),
                        Updates.set("deletedAt", Date.from(now)),
                        Updates.set("version", nextVersion)
                    )
                );

                if (result.getMatchedCount() != 1L) {
                    throw new IllegalStateException(
                        "Stale version, deleted, or not found");
                }

                outbox.insertOne(session, event);
                return null;
            });
        }
        // Only now acknowledge the business command per transaction
        // result/commit semantics confirmed by the driver.
    }
}
```

**Careful notes:**

1. `authorizedTenant` must come from authentication; `userId`/`lessonId` must be authorized and encoded under a canonical schema avoiding collisions/tenant mismatches.
2. `expectedVersion` comes from inspected state; CAS prevents an old delete request from overwriting newer state.
3. `stableEventId` must remain constant if the caller retries the same business intent. Outbox unique `_id` catches duplicates; reconcile on unknown retry outcomes instead of rotating event IDs and creating new deletes.
4. MongoDB transaction callbacks can retry per error labels/driver semantics; never send emails, ACK Kafka, or publish Redis **inside the callback**.
5. Transactions can return errors/unknown commit outcomes; never assume rollback just because the client missed the ACK. Re-read state/outbox by event ID/version to reconcile.
6. The example keeps a **soft delete/tombstone** and version at the source rather than immediately purging physically. Physical purging requires its own policy so projectors/replays never resurrect data.
7. If your deployment does not support MongoDB multi-document transactions, use another write model with appropriate atomicity (e.g., embedding event intent inside the source document) and dedicated publish/reconcile mechanics; **never** pretend two independent `updateOne`/`insertOne` calls are atomic.

### 11.1. Content Updates Follow the Same Idea, Yet Must Define Patches

A v8 update may run `Updates.set("state",...)`, `Updates.unset("note")` and write `PROGRESS_UPDATED` in the same transaction. The event must specify **patch set/unset** or a **full new snapshot**, `aggregateVersion`, and data scope. Consumers must never treat every property omitted from a patch as needing deletion.

### 11.2. Physical Deletion After Soft Delete

A cleanup job can purge logically deleted documents after appropriate retention/audit/replay horizons. If it also wipes `version=9`, another source replaying `v8` can recreate the record in a projection lacking a version gate. Keep tombstones/operation ledgers durably long enough, or verify all replay paths have moved past v9 before purging and no restores/old events can reappear.

## 12. Domain Expiration: Conditional Schedulers, Never Physical TTL Cleanup as Event Emitter

Suppose access rights carry `expiresAt`. A worker can scan entries that are still `ACTIVE` with `expiresAt <= now`. However, it must **never** emit the event first and check state afterward: the user may have just renewed.

Proper flow:

1. Select candidates whose `expiresAt` has passed.
2. Use an atomic condition/CAS checking **current version**, `ACTIVE`, `expiresAt`, and relevant rights.
3. Transition to `EXPIRED`, bump version, and write `ACCESS_EXPIRED` to the outbox **inside the same transaction/aggregate atomic boundary**.
4. Consumers receive the event and update Redis/Neo4j/search by version.
5. Physical TTL cleanup (if any) runs **later** and must never be the sole event channel.
6. On the read/authorization path, check `expiresAt <= now` even before the scheduler catches up.

```mermaid
flowchart TD
  A["Candidate expiresAt <= now"] --> C{"CAS: still ACTIVE, matching version/expiry?"}
  C -->|False| S["Skip: already renewed/updated/deleted"]
  C -->|True| T["Transaction: EXPIRED vN + outbox event"]
  T --> B["Publish durable change event"]
  B --> P["Projection versioned update/invalidate"]
  P --> D["Physical cleanup per retention"]
```

**Critical race:** If the job picks a candidate with `expiresAt=08:00`, while a v11 renewal command updates `expiresAt=12:00`, CAS against the old version/expiry must fail. Never "emit EXPIRED v12" based on a stale 08:00 snapshot.

## 13. Java Event Consumers: Targets Must Use Stable Keys and Versions

A consumer must not convert every stream event into an unconditional `delete by key`. Java model:

```java
import java.time.Instant;
import java.util.Map;

enum ChangeKind {
    UPSERTED,
    PATCHED,
    DELETED,
    DOMAIN_EXPIRED,
    RESTORED
}

record ChangeEnvelope(
    String eventId,
    String tenantId,
    String aggregateId,
    long version,
    ChangeKind kind,
    Instant occurredAt,
    Instant effectiveAt,
    Instant expiresAt,
    int schemaVersion,
    Map<String, Object> payload
) {}

record ProjectorResult(
    boolean applied,
    boolean alreadyProcessed,
    boolean conflict,
    long observedVersion
) {}
```

**Never** add `CACHE_KEY_EXPIRED` into this domain enum and process it like `DELETED`. TTL/eviction are infrastructure events; if needed for observability, route them through a separate pipeline.

### 13.1. Version-Aware Projector Algorithm

```text
for each ChangeEnvelope event in durable stream:
    validate schemaVersion, tenant, key, event kind
    verify that this projection is authorized to hold this data

    current = read durable projection state (including tombstone/version)

    if event.version < current.version:
        classify STALE, ACK only after a safe decision
    if event.version == current.version:
        same eventId + same payload hash => DUPLICATE
        otherwise => CONFLICT / alert
    if event.version > current.version:
        atomically apply projection + update version gate
        record eventId/outcome
        ACK message only after commit or durable handoff

    if state becomes DELETED/EXPIRED:
        hide/remove content from public reads
        preserve enough tombstone/version to reject older updates
```

**This is a logical model**, not an atomicity promise across Redis, MongoDB, Cassandra, Neo4j, and Kafka. To eliminate crash windows between projection data and version gates, use **atomic primitives in the target store itself** (MongoDB transactions/conditional updates, Redis Lua/Functions on the same hash slot, Cassandra LWT where appropriate, Neo4j transactions with CAS, etc.), or reconciliation/durable inboxes.

### 13.2. Why "Comparing Timestamps" Is Insufficient

An event v8 has `occurredAt=08:01` yet arrives after `v9 DELETE` with `occurredAt=08:02`. Using `lastArrivalAt` might treat v8 as newer because it arrived at 09:00. The true condition is **source aggregate version 8 < 9**, so v8 must be ignored. Use `occurredAt` for audit/freshness, **not as the ordering key replacing version**.

## 14. Redis: `EXPIRE`, `DEL`, Eviction, and Keyspace Notifications Are Four Different Things

Redis commonly serves as a **cache/read model**, not the authority deciding whether a learner deleted their progress. Common commands and notifications:

| Situation | Meaning in Redis | Interpretation for Sync |
| --- | --- | --- |
| `SET key value EX 600` | Writes value and sets 600s TTL | Cache data expires after interval; **not** a domain delete |
| `EXPIRE key 600` | Sets/updates TTL on existing key | Cache key may be purged later; not a delete yet |
| `DEL key` | Intentionally deletes key in Redis | May be cache invalidation; not authoritative deletion |
| `UNLINK key` | Unlinks key from keyspace, frees memory asynchronously | Cache invalidation semantics; not domain delete |
| `expired` keyevent | Server removed key on TTL expiry | Best-effort infra event; no second-exact guarantee |
| `evicted` keyevent | Server removed key under memory policy | Cache pressure; neither `EXPIRED` nor user delete |
| `SET` without `KEEPTTL`/expiry options | Usually drops old TTL and writes new key | Can accidentally turn a 10-minute cache into non-expiring |

### 14.1. Redis Does Not Delete at the Exact Instant the Clock Touches TTL

Redis uses **passive expiration** (on key access) and background **active expiration**. When a key reaches TTL without yet being checked/swept, the `expired` event may not have fired yet. Cache readers consider the expired key unusable per Redis logic, yet the **keyevent notification** time can trail `expiresAt`.

When using Redis as a cache, this is normally acceptable: **cache miss → read authoritative source → refill**. Using `expired` events to trigger business workflows with strict deadlines or exact record counts lacks adequate guarantees.

### 14.2. Keyspace Notifications: Useful for Observation, Not a Durable Queue

Redis can configure notifications—for example, choosing the keyevent channel and expired events:

```text
CONFIG SET notify-keyspace-events Ex

# Example subscription:
SUBSCRIBE __keyevent@0__:expired
```

This config example is purely for understanding Redis: `E` for keyevent notifications, `x` for expired events. Production configs may be admin-managed or locked down; never run `CONFIG SET` casually on production clusters.

**Important limitations:**

1. Notifications use **Pub/Sub** semantics, not a durable log with built-in offsets/replay.
2. Disconnected subscribers can **miss** events.
3. Events fire when Redis **actually removes the key**, not guaranteed at exact logical expiration time.
4. Manual deletes emit different events; memory evictions emit a different type too.
5. Clusters require understanding node scope and subscription topology; never assume all notifications arrive at one central server.
6. Never expose passwords, sensitive user keys, or raw payloads on event channels/logs violating data policy.

**Conclusion:** `expired` notifications can assist metrics, auxiliary cache cleanup, or best-effort workflows; **they should never be the sole source of a mandatory business deletion event**.

### 14.3. `SET` Can Accidentally Wipe Out a Previous TTL

```text
SET progress:t1:u42:l03 "{...}" EX 600
TTL progress:t1:u42:l03         -> ~600

SET progress:t1:u42:l03 "{...}"  # without EX/PX/KEEPTTL
TTL progress:t1:u42:l03         -> -1 (no TTL)
```

This makes cached data linger longer than intended. On cache updates, define whether TTL resets; some caches want **sliding expiration**, others **absolute expiration** matching source `expiresAt`. `KEEPTTL` preserves an existing Redis TTL where appropriate, yet does not replace domain expiration logic.

## 15. Java/Redis Lua: Version Gate Separated from TTL-Bound Data Keys

If a consumer receives `UPDATE v8`, `DELETE v9`, and then `UPDATE v8` again, `DEL cache-key` alone cannot stop v8 from re-writing. You must keep a **version gate** separate from the cached value. Redis Lua/Functions can perform compare-and-update atomically **across keys on the same Redis node/hash slot**.

Example Lua for one aggregate, using:

- `KEYS[1]`: version metadata (without a short TTL).
- `KEYS[2]`: cached payload with TTL.
- `KEYS[3]`: operation ID metadata (without a short TTL).
- `ARGV[1]`: incoming version.
- `ARGV[2]`: `UPSERT`/`DELETE`/`EXPIRE`.
- `ARGV[3]`: operation ID.
- `ARGV[4]`: payload string for UPSERT.
- `ARGV[5]`: positive TTL milliseconds for UPSERT.

```lua
local oldVersion = tonumber(redis.call('GET', KEYS[1]) or '-1')
local newVersion = tonumber(ARGV[1])
local kind = ARGV[2]
local operationId = ARGV[3]

if not newVersion or newVersion < 0 then
  return redis.error_reply('INVALID_VERSION')
end
if kind ~= 'UPSERT' and kind ~= 'DELETE' and kind ~= 'EXPIRE' then
  return redis.error_reply('INVALID_KIND')
end

-- Ignore stale events.
if newVersion < oldVersion then
  return -1
end

-- Same version: only same operationId is an idempotent replay.
if newVersion == oldVersion then
  if redis.call('GET', KEYS[3]) == operationId then
    return 0
  end
  return redis.error_reply('VERSION_CONFLICT')
end

if kind == 'UPSERT' then
  local ttlMs = tonumber(ARGV[5])
  if not ttlMs or ttlMs <= 0 then
    return redis.error_reply('INVALID_TTL')
  end
  redis.call('SET', KEYS[2], ARGV[4], 'PX', ttlMs)
else
  -- Logical DELETE and DOMAIN_EXPIRE both invalidate cache.
  -- The durable metadata survives data cache TTL.
  redis.call('DEL', KEYS[2])
end

redis.call('SET', KEYS[1], tostring(newVersion))
redis.call('SET', KEYS[3], operationId)
return 1
```

**Return convention:** `1` applied new version, `0` replay with same version/op ID, `-1` stale event ignored; version conflict errors require investigation. Production needs added validation on `aggregateId`/tenant, a payload hash/intent check to catch same op ID with different payloads, authorization, and timeouts.

### 15.1. Hard Problem: Non-TTL Metadata Grows Without Bound

Keeping version/operation ID metadata forever for every key ever seen can bloat Redis. Yet if the version gate **expires with the payload**, the consumer can resurrect deleted state on an old replay.

Design options:

- Keep tombstones/versions **durably in the authoritative source or inbox ledger**, treating Redis purely as a cache. Before refilling on a cache miss, read the authoritative source and verify version/lifecycle.
- Set metadata TTL longer than the **max retry/replay horizon** and ensure old sources cannot return after cleanup; without a bounded replay horizon, this is insufficient.
- Separate the Redis cache from durable state projectors: after restarts/bulk replays, reconstruct via the authoritative source holding tombstones.
- For data that must never resurrect, enforce version CAS in a durable store rather than relying solely on an eviction-prone cache.

**Special cache-miss refill nuance:** if metadata is at version 8 while the payload's TTL expired, replaying `UPSERT v8` makes Lua return `0` without re-writing the payload. This may be **intentional** to avoid duplicate events. The **cache-rehydration path from the authoritative source** must be a separate operation: read current `ACTIVE` state/version, check permissions, and apply an atomic primitive that will not regress if metadata already hit `v9 DELETE`. Never treat "replaying an old event" as reliable cache refilling.

**Integer limit in Lua:** `tonumber` normally uses double representation and cannot represent every 64-bit `long` accurately when versions grow very large. This demo assumes versions fit in the safe integer range; in production, use a verified representation/comparison (e.g., fixed-width decimal, or delegate to a durable store supporting 64-bit integers and CAS) rather than silently rounding versions into equality.

### 15.2. Redis Cluster: Script Keys Must Share the Same Hash Slot

In Redis Cluster, multi-key atomic Lua requires routing keys per cluster rules, usually the same **hash slot**. Example:

```text
progress:{t1:u42:l03}:version
progress:{t1:u42:l03}:payload
progress:{t1:u42:l03}:operation
```

The `{...}` substring serves as a Redis Cluster hash tag placing all three in the same slot. Never assume a multi-key Lua script updates keys atomically across multiple slots/nodes. Splitting durable metadata to MongoDB while keeping payload in Redis gives **no cross-store atomic transaction**; use reconciliation/version checks on the read path.

## 16. Cassandra: TTL Creates Tombstones, Not Automatic Domain Expiry Events

Apache Cassandra supports `USING TTL` per cell/write. Once TTL elapses, values are no longer live under read-path semantics and data is managed via tombstones/compaction per storage engine rules. This is a **storage lifecycle mechanism**, not a durable per-row `DOMAIN_EXPIRED` event subscription API.

```cql
-- Example CQL, assuming schema has partition key tenant_id, event_id.
INSERT INTO learning_activity (
    tenant_id, event_id, lesson_id, state
) VALUES (
    't1',
    11111111-1111-1111-1111-111111111111,
    'l03',
    'COMPLETED'
) USING TTL 86400;
```

24 hours after the applicable write time, cells written with this TTL expire. When bytes are reclaimed from SSTables depends on compaction, `gc_grace_seconds`, and replica/repair status per version/config. **Never** use SSTable compaction time as a business event time.

### 16.1. Explicit `DELETE` Differs from TTL Expiry

```cql
DELETE FROM learning_activity
WHERE tenant_id = 't1'
  AND event_id = 11111111-1111-1111-1111-111111111111;
```

`DELETE` is an intentional mutation in Cassandra, typically creating tombstones. TTL expiry can also lead to tombstones in storage, yet external consumers do **not** automatically receive two distinct event streams from Cassandra. To update Neo4j/Redis when access expires, use an explicit **business event/outbox/product-specific CDC** with a clear contract, not compaction.

### 16.2. Tombstone Compaction and Data Resurrection Risk

Cassandra tombstones must live long enough for absent replicas to learn data was deleted. If an old replica rejoins after tombstones were purged without timely repair, **zombie data** can reappear from older data on that replica. `gc_grace_seconds`, repair cadence, tombstone purging, and distribution specifics must be configured deliberately.

**Distinction:** Cassandra zombies are an **internal storage** replication/compaction problem; "projection resurrection from `UPDATE v8` arriving after `DELETE v9`" is a **cross-system ordering/idempotency** problem. Both need tombstones, yet their solutions and lifecycles differ.

### 16.3. Do Not Use Write Timestamps as Business Versions Without Understanding Semantics

Cassandra has cell timestamps and last-write-wins; setting timestamps/TTLs manually does not turn them into per-aggregate event sequences. If a delete mutation carries a lower timestamp than an older write or clocks conflict, results can surprise you. Define the source of versions/order and how read models materialize; a distribution-specific Cassandra CDC feed must also be evaluated for how it tracks TTL/expiration events.

## 17. Neo4j: Deleting Nodes/Edges Differs from Access Expiration

Neo4j stores nodes and relationships. A `PROGRESS_DELETED` event might require:

- Deleting or hiding the `(User)-[:COMPLETED]->(Lesson)` edge.
- Marking a progress node inactive.
- Keeping an audit/tombstone sync version to stop an older event from recreating the edge.
- Not accidentally deleting `User`, `Lesson`, or the surrounding graph.

### 17.1. `DELETE` and `DETACH DELETE` Are Not Interchangeable

- `DELETE r` deletes one specific relationship.
- `DELETE n` on a node that still has relationships fails unless related edges are removed first.
- `DETACH DELETE n` deletes the node and all incident relationships—**dangerous** if a progress-delete event meant removing only one edge.
- `SET n.deletedAt=...` is a soft-delete property update, not a physical node deletion.
- Neo4j should not be assumed to have a **standard automatic business-node TTL purge** like a cache; expiry needs explicit jobs/domain models.

### 17.2. Cypher Deleting the Right Edge and Echoing Operation ID

```cypher
UNWIND $events AS event
OPTIONAL MATCH
  (u:User {tenantId: event.tenantId, userId: event.userId})
  -[rel:COMPLETED]->
  (l:Lesson {tenantId: event.tenantId, lessonId: event.lessonId})
WITH event, collect(rel) AS matchingRelationships
FOREACH (r IN matchingRelationships | DELETE r)
RETURN
  event.operationId AS operationId,
  size(matchingRelationships) AS removedCount;
```

**Preconditions:** indexes/constraints enforce proper User/Lesson key semantics. If multiple valid edges of the same type exist (e.g., user completed a lesson across multiple sessions), this deletes **all matching edges**; to delete a single session, include the session/event ID in the pattern. `removedCount=0` can simply mean the edge was already absent, not necessarily an error.

**Ordering warning:** after deleting the edge at v9, a `MERGE` from a late `UPDATE v8` can recreate the edge unless tombstones/versions are checked. Because physically deleted nodes/edges no longer hold a version, maintain a per-aggregate **`SyncState`** or durable inbox/ledger holding `lastAppliedVersion` updated atomically with the graph mutation in the same transaction. Never rely on `MERGE` being idempotent to block events of **different versions**.

### 17.3. Domain Expiration Must Be Interpreted per Relationship

An `ACCESS_EXPIRED` event may require removing `[:CAN_ACCESS]` while **keeping** `[:COMPLETED]` because learning history remains valid. `PROGRESS_DELETED` may need to remove progress edges while preserving skill recommendation graphs; each relationship type needs its own policy. Never run `DETACH DELETE user` upon receiving a course-expiration event.

## 18. DynamoDB: TTL and Streams `REMOVE` Are Not a Business Clock

DynamoDB TTL uses a **Number** attribute storing Unix epoch **seconds** marking when an item becomes eligible for deletion by the service. TTL deletion is **asynchronous**, and can happen substantially after the TTL timestamp (AWS documents cleanup occurring within days in many cases). In the meantime, expired items **can still be returned by Query/Scan/GetItem** unless the application filters by expiry logic itself.

```json
{
  "PK": {"S": "TENANT#t1#USER#u42"},
  "SK": {"S": "PROGRESS#l03"},
  "version": {"N": "9"},
  "expiresAtEpochSeconds": {"N": "1795940000"}
}
```

Example illustrates attribute shape only; when configuring DynamoDB TTL, select the exact attribute name and use epoch seconds, never milliseconds.

### 18.1. DynamoDB Streams: Distinguishing Domain vs. Service Deletion

DynamoDB Streams records `INSERT`, `MODIFY`, and `REMOVE` events per stream view config, optionally including OldImage/NewImage depending on `StreamViewType`. When the **TTL service deletes an item** in the region where deletion occurred, the stream record may include `userIdentity` identifying the service principal. However:

- Not every `REMOVE` is caused by TTL; application deletes also emit `REMOVE`.
- Identifying TTL service deletions follows specific rules; with **global tables/replicated TTL deletes**, replica regions must not assume identical `userIdentity` metadata.
- TTL `REMOVE` fires **when the service actually deletes**, not at `expiresAt`.
- Streams retain data for a finite window (DynamoDB Streams is typically **24 hours**); projectors stopped longer can lose continuous replay and require resync.
- Never rely on a replica's TTL `REMOVE` to trigger business logic requiring accuracy at exact expiration time.

### 18.2. Proper Model for Expiring Access

If access ends at `expiresAt=08:00`, the Java API must **check `expiresAt`** on reads/authorization. A scheduler/outbox can emit versioned `ACCESS_EXPIRED` events to update Neo4j/search and send notifications. DynamoDB TTL handles physical cleanup **after** domain responsibilities are accounted for—never as the sole mandatory notification system.

### 18.3. `MODIFY` on an Item Past TTL Yet Not Deleted

An item eligible for TTL can still exist and be updated before cleanup runs. If the application extends TTL in time, the TTL worker may skip deleting it depending on timing/mechanics; however, business renewals require CAS/versions and a `RENEWED` event. Never rely on lucky background-cleanup timing to resolve races between renewals and expirations.

## 19. Kafka/Debezium: Delete Events Differ from Kafka Compaction Tombstones

When using Kafka Connect/Debezium to stream CDC into topics, two record shapes are commonly confused:

1. **Change event describing deletion**: payload with metadata indicating a `delete` op, record key, and `before`/`after` if supported by connector and config.
2. **Kafka tombstone record**: a record with a **key** and **null value**, used by **log compaction** so older records for that key can be purged from a compacted topic.

In Debezium relational CDC envelopes, `op` codes typically include `c` (create), `u` (update), `d` (delete), and `r` (snapshot read) depending on connector and event shape. A delete CDC event may be followed by a null tombstone record if tombstone emission is enabled. **Never** infer that a "null value" equals a domain `USER_REQUEST_DELETE` carrying an `aggregateVersion`.

### 19.1. Easily Confused Example

```text
key=tenant-t1/progress-u42-l03
value={op:"u", after:{version:8,state:"COMPLETED"}}

key=tenant-t1/progress-u42-l03
value={op:"d", before:{version:8,...}, after:null}

key=tenant-t1/progress-u42-l03
value=null  # Kafka compaction tombstone, not JSON
```

Consumers must know whether they are reading a **Debezium CDC topic** or a **domain outbox topic**. When an outbox carries domain event `PROGRESS_DELETED v9`, consumers should process the **versioned, reason-bearing event** and treat Kafka tombstones strictly per compacted state-topic policies.

### 19.2. Do Not Mix Up Kafka Tombstones and Cassandra Tombstones

| Tombstone Type | Where Stored? | Purpose |
| --- | --- | --- |
| Business tombstone | Domain source/ledger/projection | Preserves lifecycle state and last version to prevent resurrection |
| Kafka tombstone | Compacted topic record with null value | Signals cleanup of older values sharing the Kafka key |
| Cassandra tombstone | Storage engine mutation/TTL expiration | Marks values non-live and coordinates replica/compaction |
| MongoDB soft delete | Document with `deletedAt/status` | Logical marker retaining metadata |
| DynamoDB TTL cleanup | Background physical removal | Purges eligible items; not a business version |

**Tombstone retention horizons also differ.** Kafka `delete.retention.ms` affects how long consumers can observe delete markers during log compaction; Cassandra has `gc_grace_seconds`/repair; business ledgers must outlive all replays from brokers, backups, or batch imports. Never pick one 24-hour TTL and assume it covers all layers.

### 19.3. Within What Scope Does a Partition Key Protect Ordering?

When publishing, using the **aggregate key** as the Kafka message key generally routes events for the same aggregate to **the same partition**, preserving order within the topic/partition per producer and broker semantics. However:

- Different topics have no cross-topic total order.
- Concurrent producers can contend on order; versions must be managed at the source.
- Consumer rebalances, retries, and DLQs can deliver to the destination out of original order.
- A batch worker processing messages in parallel can complete version 9 before version 8.
- After replaying from snapshots or another topic, global order cannot be inferred from arrival time.

**Consumer-side version gates remain essential** even when the source sets Kafka keys properly.

## 20. Versioned Projectors: `UPSERT`, `DELETE`, and `EXPIRED` Must Share CAS

A good projector keeps **aggregate state and last version** within one atomic boundary. In a MongoDB projection, you might store:

```json
{
  "_id": "t1/u42/l03",
  "tenantId": "t1",
  "lastVersion": 9,
  "lastEventId": "evt-991",
  "lifecycleState": "DELETED",
  "payload": null,
  "deletedAt": "2026-11-29T08:00:00Z"
}
```

A late `PROGRESS_UPDATED v8` must be rejected because `8 < 9`. A valid restore must be emitted from the source at **version 10 or higher** per policy, transitioning `DELETED → ACTIVE`; merely replaying update v8 is not a restore.

### 20.1. Java Sync Driver: Conditional Upsert Preserving Version

```java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.Date;

enum ApplyStatus {
    APPLIED,
    STALE,
    DUPLICATE,
    CONFLICT,
    NEEDS_RECONCILIATION
}

static ApplyStatus applyToMongoProjection(
        MongoCollection<Document> projection,
        ChangeEnvelope event) {

    // Contract: aggregateId is already canonical key "t1/u42/l03".
    String key = event.aggregateId();
    if (!key.startsWith(event.tenantId() + "/")) {
        throw new IllegalArgumentException("Tenant/key mismatch");
    }
    Bson eligible = Filters.and(
        Filters.eq("_id", key),
        Filters.or(
            Filters.exists("lastVersion", false),
            Filters.lt("lastVersion", event.version())
        )
    );

    String state = switch (event.kind()) {
        case DELETED -> "DELETED";
        case DOMAIN_EXPIRED -> "EXPIRED";
        case UPSERTED, PATCHED, RESTORED -> "ACTIVE";
    };

    // Demo updates metadata only, not building patch/full snapshots.
    Bson change = Updates.combine(
        Updates.set("tenantId", event.tenantId()),
        Updates.set("lastVersion", event.version()),
        Updates.set("lastEventId", event.eventId()),
        Updates.set("lifecycleState", state),
        Updates.set("lastChangedAt",
            Date.from(event.occurredAt())),
        (state.equals("ACTIVE")
            ? Updates.set("payload", new Document(event.payload()))
            : Updates.unset("payload"))
    );

    try {
        UpdateResult result = projection.updateOne(
            eligible, change, new UpdateOptions().upsert(true));

        if (result.getMatchedCount() > 0 ||
            result.getUpsertedId() != null) {
            return ApplyStatus.APPLIED;
        }
    } catch (MongoWriteException error) {
        // An old event failing the filter can cause
        // upsert(true) to attempt inserting same _id -> duplicate key.
        if (error.getCode() != 11000) {
            // Do not blindly assume every exception is a definite conflict.
            return ApplyStatus.NEEDS_RECONCILIATION;
        }
    }

    // Read back to distinguish stale, replay, and conflict.
    Document stored = projection.find(Filters.eq("_id", key)).first();
    if (stored == null) return ApplyStatus.NEEDS_RECONCILIATION;

    long version = stored.getLong("lastVersion");
    if (version > event.version()) return ApplyStatus.STALE;
    if (version == event.version() &&
        event.eventId().equals(stored.getString("lastEventId"))) {
        return ApplyStatus.DUPLICATE;
    }
    return ApplyStatus.CONFLICT;
}
```

**Goal of this example:** illustrate `lastVersion`/`lastEventId` and prevent stale upserts from recreating data. It is **not a complete production implementation**:

- `aggregateId` already embeds the tenant per the event contract; do not prepend tenant twice. In production, use a strictly validated **canonical compound key**, never treating `startsWith` as complete authorization.
- `PATCHED` here writes as a snapshot payload, which is **wrong if the event holds set/unset patches**. Handle `PATCHED` separately with explicit field updates or fetch full snapshots from the source; never use this method directly for production patches.
- On `DELETED`/`DOMAIN_EXPIRED`, `Updates.unset("payload")` clears content from the projection document while keeping the tombstone/version. Removing data from indexes/caches still needs execution in their respective projectors.
- `getLong` assumes the field is stored as `Long`; legacy `Integer` values need normalized schema mapping.
- A duplicate-key error can stem from a **different** unique constraint rather than `_id`; inspect index/constraint errors and read state safely.
- `NEEDS_RECONCILIATION` does not confirm the operation failed; configure error-specific retry policies, read concerns, and durable inboxes/checkpoints.
- Even when `APPLIED` returns, **ACK messages** only after meeting write concern/durability requirements; on lost responses, reconcile by version/event ID.

### 20.2. Common Java Bug: Full Update Differs from Patch

To implement properly, distinguish explicit event kinds:

```text
UPSERTED/RESTORED:
    payload is full allowed snapshot -> replace projection payload.

PATCHED:
    payload contains set/unset -> apply each field accordingly;
    do not delete fields outside the patch.

DELETED/DOMAIN_EXPIRED:
    remove or hide payload per permissions,
    retain tombstone and lastVersion.
```

**Never** map a `PATCH` to `REPLACE` and lose unmentioned fields. And never apply `DOMAIN_EXPIRED` identically to `USER_DELETED` if audit/restore/retention rules differ.

## 21. Preventing Resurrection: Tombstones Must Outlive Stale Change Sources

Classic scenario:

```text
T0: Update v8 -> projector has ACTIVE v8
T1: Delete v9 -> projector removes data, keeps tombstone v9
T2: Worker restarts, replays Update v8
T3: If tombstone v9 remains -> ignores stale v8
T4: If tombstone expired via TTL -> projector is empty
T5: Blind upsert of v8 -> ACTIVE v8 is resurrected
```

**A tombstone is state data**, not "garbage" to purge the instant payload disappears. Retention must consider:

- Max replay retention of Kafka/queues.
- How far back historical snapshots/backfills can re-run.
- Durability/backup restores, disaster recovery, and reindexes.
- How long consumers/workers can remain offline.
- DLQ handling time and manual recovery operations.
- Ordering of source versions and generation/epoch assignment on recreation.

### 21.1. What If Tombstones Cannot Be Kept Forever?

Options:

1. **Source-of-truth version gate:** any rehydrate/rebuild request must check current version from the authoritative source.
2. **Generation/epoch:** each valid recreation after deletion gets a higher generation, separating events from prior lifetimes.
3. **Rebuild new namespace:** build a fresh projection from bounded snapshot + CDC and cut over, rather than replaying ancient events into an old index forever.
4. **Durable delete ledger:** store `aggregateId + deletedVersion` in appropriately retained storage (compactable by key/version), with GC only once safety is proven.
5. **Bounded replay horizon:** if the architecture enforces a hard, auditable limit, tombstone TTL must **exceed** that limit plus safety margin.

Never use "set a 24h Redis TTL on tombstones" as proof of safety when backups or DLQs might replay a month later.

### 21.2. Valid "Recreate" Must Not Be Confused with Resurrection

A user may delete progress v9 and create new progress v10 with `eventType=PROGRESS_RESTORED/CREATED` per policy. That is valid because the **source** issued a new version/generation. Never discard every event after a delete; reject only older events or unauthorized restores.

## 22. Reconciliation: Fixing Errors Streams Cannot Heal via Single Retries

Retries can hit CDC retention limits, schema errors, or deletions lacking domain events. Thus **periodic reconciliation** is required:

1. Select a bounded tenant/partition/time-window scope.
2. Capture source and projector watermarks/checkpoints.
3. Compare source versions, states, tombstones, and content hashes (where applicable).
4. When source is `ACTIVE` and projection is missing/stale, upsert by version.
5. When projection has a record **no longer valid** at source, verify deletion/expiry/version and remove/tombstone.
6. For `UNKNOWN_OUTCOME`, check operation ID/aggregate version before retrying.
7. Advance reconciled checkpoints only after durable state writes.
8. Log conflicts/DLQ items if source truth cannot be inferred cleanly.

### 22.1. Anti-Entropy Is Not Just "Upserting All Living Records"

Suppose MongoDB source has 9,000 active documents while Search still holds 9,100 because 100 were deleted while the CDC subscriber was offline. Backfilling the 9,000 active documents **will not delete the 100 orphan documents**.

You need one of these strategies:

- Build a **new index generation** from a defined snapshot, replay CDC, then atomically cut over.
- Use **mark-and-sweep** tied to a frozen-scope snapshot generation; delete unmarked index documents only if they have no newer updates.
- Maintain a **delete log/tombstone ledger** and replay missing deletes.
- Two-way reconciliation by IDs/versions when projection keys can be enumerated.

**Caution:** mark-and-sweep over a mutating dataset can delete a document created after the snapshot if you skip high-water-mark/generation and version checks. Reconciliation needs explicit watermarks—never treat "absent in one scan" as absolute proof of deletion.

### 22.2. Checkpoints Show How Far You Read, Not Business Order

A CDC checkpoint tells how far the consumer processed/handed off in the source log. It does **not** replace `aggregateVersion` when a key's events cross different partitions/workers, nor prove Redis, Neo4j, and Cassandra share identical state when each projector maintains its own checkpoint.

Track:

```text
sourceVersion / sourceLogPosition
outboxPublishedCheckpoint
redisProjectorAppliedCheckpoint
cassandraProjectorAppliedCheckpoint
neo4jProjectorAppliedCheckpoint
searchProjectorAppliedCheckpoint
lastReconciliationAt
```

Each checkpoint has its own **scope, partitions, retention, and transaction semantics**; never compare Kafka partition-0 offsets directly against MongoDB `clusterTime` or DynamoDB sequence numbers to decide which system is "newer" without an explicit mapping.

## 23. Race Conditions: `UPDATE`, `DELETE`, `EXPIRE`, `RENEW` Can Reorder

A system running multiple consumer instances or retry workers cannot assume events arrive in source time order. For every `aggregateId`, verify these arrival orders:

| Received Event Order | True Source Intent | Right Projector Outcome |
| --- | --- | --- |
| `UPDATE v8 → DELETE v9` | v9 deleted after v8 | Final state `DELETED v9` |
| `DELETE v9 → UPDATE v8` | v8 arrived late | Keep `DELETED v9`; no resurrection |
| `EXPIRED v9 → RENEWED v10` | Valid renewal after expiry | `ACTIVE v10` if source allows |
| `RENEWED v10 → EXPIRED v9` | Late v9 expiry | Keep `ACTIVE v10` |
| `DELETE v9 → RESTORED v10` | Authoritative restore | `ACTIVE v10`, right generation |
| `DELETE v9 → UPDATE v10` | Suspicious if UPDATE is not restore | Validate state machine/domain intent; possibly `CONFLICT` |
| `UPDATE v8 → UPDATE v8` | Duplicate delivery | Ignore if same `eventId`/payload hash |
| `UPDATE v8a → UPDATE v8b` | Two different events at same version | Conflict; never pick latecomer |
| `CACHE EXPIRED` | Only cache key hit TTL | Never changes domain version/source |
| `TTL REMOVE` arriving after `RENEWED` | Cleanup overlaps new lifecycle | Never apply old TTL `REMOVE` as new domain delete |

### 23.1. Source Version Order Is Necessary, Not Sufficient

If event v10 is `PATCHED` carrying only one field, the consumer still must know whether patching over `DELETED v9` is permitted. If domain rules forbid **modifying a deleted record without restoring first**, a higher version alone does not make `PATCHED` valid.

Hence projectors need **two fences**:

1. **Version gate:** incoming event must be newer than applied state or a verifiable duplicate.
2. **Transition gate:** transitioning `DELETED → ACTIVE` is allowed only via permitted event types/conditions, such as `RESTORED` with valid generation/version.

Without a state machine, "highest version wins" can resurrect deleted documents if a worker mistakenly emits `UPDATED v10` without restore authority.

### 23.2. Pure Java Function Deciding Event Applicability

Decouple decision logic from drivers for unit testing:

```java
enum Decision {
    APPLY,
    STALE,
    DUPLICATE,
    CONFLICT,
    ILLEGAL_TRANSITION
}

record AppliedState(
    long version,
    String eventId,
    ChangeKind lifecycleEvent
) {}

static Decision evaluateChange(
        AppliedState current,
        ChangeEnvelope incoming) {

    if (current == null) return Decision.APPLY;

    if (incoming.version() < current.version()) {
        return Decision.STALE;
    }

    if (incoming.version() == current.version()) {
        return incoming.eventId().equals(current.eventId())
            ? Decision.DUPLICATE
            : Decision.CONFLICT;
    }

    boolean terminal =
        current.lifecycleEvent() == ChangeKind.DELETED ||
        current.lifecycleEvent() == ChangeKind.DOMAIN_EXPIRED;

    boolean invalidResume =
        terminal && (incoming.kind() == ChangeKind.PATCHED ||
                     incoming.kind() == ChangeKind.UPSERTED);

    if (invalidResume) {
        return Decision.ILLEGAL_TRANSITION;
    }

    return Decision.APPLY;
}
```

This is an **illustrative** pure function, not a complete authorization check. It omits `payloadHash` checks on duplicate event IDs, generations on recreation, fine-grained `RESTORED`/`RENEWED` rules, and domains permitting intentional re-initializing `UPSERTED`. Production must pin the state machine to domain rules and enforce atomic CAS in storage; a pure Java function does not replace transactions when multiple consumers write to the same projection.

### 23.3. JUnit 5 Verifying Two Core Races

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.time.Instant;
import java.util.Map;

class ChangeOrderingTest {
    private static ChangeEnvelope event(
            String id, long version, ChangeKind kind) {
        return new ChangeEnvelope(
            id, "t1", "u42/l03",
            version, kind,
            Instant.parse("2026-11-29T08:00:00Z"),
            null, null, 1, Map.of()
        );
    }

    @Test
    void staleUpdateCannotResurrectDeletedProgress() {
        AppliedState deleted = new AppliedState(
            9L, "evt-991", ChangeKind.DELETED);

        assertEquals(
            Decision.STALE,
            evaluateChange(
                deleted,
                event("evt-990", 8L, ChangeKind.UPSERTED))
        );
    }

    @Test
    void duplicateIsNotANewBusinessChange() {
        AppliedState current = new AppliedState(
            9L, "evt-991", ChangeKind.DELETED);

        assertEquals(
            Decision.DUPLICATE,
            evaluateChange(
                current,
                event("evt-991", 9L, ChangeKind.DELETED))
        );
    }

    @Test
    void patchCannotRestoreWithoutExplicitCommand() {
        AppliedState current = new AppliedState(
            9L, "evt-991", ChangeKind.DELETED);

        assertEquals(
            Decision.ILLEGAL_TRANSITION,
            evaluateChange(
                current,
                event("evt-992", 10L, ChangeKind.PATCHED))
        );
    }
}
```

These tests compile against the types defined in `13` and `23.2` in the same test module; they verify transition logic only. Integration tests are needed for MongoDB transactions, Redis Lua, Kafka ordering, concurrent CAS races, and real TTL behavior.

## 24. Security, Privacy, and Verifiable Data Erasure

When a user requests deleting learning history, data does not reside solely in MongoDB. Copies may exist in:

- Redis caches and older versioned keys.
- Cassandra event/activity history.
- Neo4j nodes/relationships.
- Search indexes, vector embeddings, and source snippets.
- Outbox topics, Kafka event logs, and DLQs.
- Logs/tracing/metrics carrying payloads or user IDs.
- Backups, replicas, exports, and offline analytics.

**Removing from an API does not equal physical deletion across every layer.** Separate business policy, legal obligations, legitimate retention durations, and how data erasure requests are fulfilled. If audit records must remain, explicitly regulate minimal retained fields and legal basis instead of storing raw sensitive payloads because "tombstones need versions".

### 24.1. Minimize Tombstones: Retain Version Without Excess PII

A minimal tombstone might contain:

```json
{
  "aggregateId": "pseudonymous-stable-key",
  "lastVersion": 9,
  "lastEventId": "evt-991",
  "lifecycleState": "DELETED",
  "deletedAt": "2026-11-29T08:00:00Z",
  "reasonCode": "USER_REQUEST"
}
```

There is no need to keep `displayName`, raw text, email, IP addresses, or full documents merely to reject v8. Even `aggregateId`/event IDs may count as personal data if linkable back to a learner; enforce retention, encryption, and access control policies.

### 24.2. Authorization Is a Hot Path—Do Not Wait for CDC

When a user's access is revoked at 08:00, a vector search/Neo4j read model lagging by 2 minutes may still contain the data. Services must check **current permissions** at a trusted source, or maintain synchronous revocation strong enough for the contract. Never return private content merely because Search still has `published=true` while the source marked `DELETED`.

**Never** feed private content into a reranker/LLM and filter afterward in the UI; the data already crossed a trust boundary before the user saw the response.

### 24.3. Delete in the Exact Scope—Do Not Delete Neighboring Graph Data

A `PROGRESS_DELETED` command for `tenant=t1,user=u42,lesson=l03` is not a request to delete node `Lesson l03` referenced by other users. A graph delete or Redis wildcard purge lacking tenant filters can cause cross-tenant data loss. Domain events must carry complete stable identities and consumers must enforce guardrails/key constraints; never run `delete all where lessonId=l03` for a single user's progress.

### 24.4. TTL Is Not a Compliance SLA for Byte-Purge Timing

Setting a 30-day TTL does not guarantee every replica/backup/log purged bytes at the exact 30-day mark. To prove data erasure upon request, combine retention/backup lifecycles, job status, durable erasure workflows, and audit evidence up to product capabilities. Never rely on keyspace `expired` Pub/Sub or DynamoDB TTL Streams as the sole legal audit record.

## 25. Failure Taxonomy: Never Turn Missing Results into a Delete Event

| Case | Meaning | Action |
| --- | --- | --- |
| Complete `UPDATE v8` | Newer state with higher version | Apply patch/snapshot per schema |
| Explicit `DELETE v9` | Domain decided to delete | Hide/remove projection and keep tombstone |
| Domain `EXPIRED v9` | Expired by policy | Update access/projection by version |
| Redis key missing | Cache miss/TTL/eviction/`DEL` or never existed | Read authoritative source; never domain delete |
| Cassandra `SELECT` empty | Row not live/absent/CL mismatch | Never infer user requested delete |
| MongoDB `fullDocument=null` | Lookup snapshot unavailable/already deleted | Never invent payload; use op metadata/source |
| Mongo CDC `delete` | Physical deletion occurred | Never assume `reason=USER_REQUEST` |
| DynamoDB Streams `REMOVE` | Item removed | Classify origin and metadata per region/version |
| Kafka key + null value | Log compaction tombstone | Handle per topic contract; never invent reasons |
| Consumer timeout after target write | Outcome uncertain | Reconcile `eventId`/version; idempotent replay |
| Unsupported event schema | Cannot decode safely | Quarantine/DLQ; never silently skip & checkpoint |
| Stream retention lost | Insufficient log for continuous replay | Rebuild/resync; never claim caught up |
| Domain `EXPIRED` after `RENEWED` | Stale event or race | CAS/version gate and state-machine check |
| Unpublish lagging behind index | Projection stale, leak risk | Check trusted source auth; prioritize revocation |
| Outbox published, ACK lost | Possible duplicate delivery | Stable `eventId`, idempotent projector |
| Snapshot and CDC overlap | Older/newer versions interleave | Version gate, snapshot boundary, checkpoint |

### 25.1. Unknown Outcome Is Not a `DELETE` Event

If Java calls Redis `DEL` or MongoDB `deleteOne` and loses connection, you **cannot** conclude:

- The command definitely did not run; or
- The command definitely ran; or
- The business domain now has a new delete event.

The true state is **no completion evidence** for that attempt. Reconcile by `operationId`, source version, unique key, write concern, and safe reads before retrying. Even though `DELETE` is key-idempotent, verify whether the object was recreated at a newer version between attempts.

### 25.2. Throttling and Retry Amplification

If the source emits 10,000 updates/second and the projector slows down, retrying everything on a fixed backoff swells the backlog and worsens errors. Apply:

1. Backpressure, bounded in-flight counts, and batch sizes.
2. Exponential backoff + jitter for transient errors.
3. Deadlines and max attempts; hand off durable retries.
4. Poison events to DLQ with full traces for handling.
5. Never retry schema/authorization errors verbatim forever.
6. Never ACK offsets past unapplied or un-handed-off events.
7. Bulkhead projectors per store so Redis errors do not halt source ingestion.
8. Reconcile when replay horizons expire or side effects are unknown.

### 25.3. "Exactly Once" Only Means Something When the Transaction Boundary Is Stated

A Kafka connector/stream processor can have transactions or exactly-once semantics **within its own scope**, which does not create atomic commits across MongoDB, Redis, Cassandra, and Neo4j. Most real architectures run **at-least-once delivery + stable event ID + idempotent target writes + checkpoints**; non-idempotent operations (counter increments, notifications) need outbox/inbox or conditions to avoid duplicated side effects.

## 26. Observability: Knowing Whether Projections Are Updating, Lagging Deletes, or Missing Expirations

A system succeeding on 99% of events is still broken if **the lost 1% are delete events**, leaving revoked data exposed in targets. Track sync quality by **change type**.

| Metric | What Question Does It Answer? |
| --- | --- |
| `sourceEventsByType`: UPDATED/DELETED/EXPIRED | Which events are flowing through the pipeline? |
| `outboxPendingCount/Age` | Are committed business intents waiting unpublished? |
| `cdcLagSeconds` per connector/partition | How far is CDC behind source? |
| `projectorLagSeconds` per target | How far behind are Redis/Cassandra/Neo4j/Search? |
| `lastAppliedVersionGap` by cohort | Are projections falling behind in versions? |
| `deletePropagationLatency` | Source delete until absent from target |
| `expireEventLagSeconds` | How late are domain expiration events past `effectiveAt`? |
| `physicalTtlCleanupLag` where observable | How engine byte cleanup lags; not an access SLA |
| `staleEventRejectedCount` | Is the version gate blocking stale events? |
| `resurrectionPreventionCount` | How many stale replays were blocked by tombstones? |
| `sameVersionConflictCount` | Are two different intents sharing a version? |
| `unknownOutcomeCount` | How many target writes/publishes lack proof? |
| `retryAttempts/BackoffMillis` | Is retry amplification happening? |
| `deadLetterCount/Age` | Are events stuck in DLQ long? |
| `checkpointAge/StreamRetentionRemaining` | Risk of losing resume capability? |
| `redisExpired/EvictedCount` | Is cache hitting TTL or memory pressure? |
| `tombstoneRetentionCoverage` | Do tombstones outlast replay horizons? |
| `reconciliationMismatchRate` | Are projections drifting from source? |
| `orphanDocumentCount` | Are invalid records lingering in targets? |
| `schemaDecodeErrorCount` | Is consumer hitting unsupported formats? |
| `unauthorizedResultBlockedCount` | Did the read path block stale leaks? |

**Never** attach high-cardinality `userId`, `aggregateId`, `documentId`, raw `eventId`, or `tenantId` to metric labels. Group by store, event type, error category, connector partition, and acceptable cohort buckets; detailed logs carry correlation IDs under restricted read permissions and retention policies.

### 26.1. An Auditable Trace

```json
{
  "changeType": "PROGRESS_DELETED",
  "operationId": "evt-991/progress-delete",
  "sourceVersion": 9,
  "sourceStore": "mongodb",
  "sourceCommitObservedAt": "2026-11-29T08:00:01Z",
  "outboxPublishedAt": "2026-11-29T08:00:02Z",
  "targetStore": "neo4j",
  "targetAppliedAt": "2026-11-29T08:00:03Z",
  "targetVersion": 9,
  "outcome": "APPLIED"
}
```

Timestamps are illustrative. One trace proves only that **target Neo4j** processed per current confirmation; it does not conclude Cassandra/Redis/Search or backups finished without their own checkpoints/evidence.

### 26.2. SLOs Must Separate Business Expiration from Physical Cleanup

Example product policies:

```text
Auth read path:
  enforce effectiveAt/expiresAt at read time.

Domain expiration:
  scheduler/outbox publishing target < 60s after expiry
  (illustrative, monitored SLO).

Deletion:
  public results blocked immediately by source authorization.
  async projections propagate within policy budget.
  physical erasure completed per retention/backup workflow.

Cache:
  Redis TTL may expire without durable notification;
  cache miss is normal, not a sync failure.
```

If guarantees are insufficient, return errors/deny access or fall back to trusted sources; never claim zero event delay merely because TTL was set.

## 27. Testing State, Latency, and Event Loss

| Scenario | Setup | Required Outcome |
| --- | --- | --- |
| Single update | `UPDATE v8` | Projection `ACTIVE v8`, exact payload |
| Delete after update | `UPDATE v8 → DELETE v9` | `DELETED v9`, payload hidden |
| Late update | `DELETE v9 → UPDATE v8` | Stays `DELETED v9`, no resurrection |
| Duplicate delete | `DELETE v9` sent 3 times | Idempotent, single intent |
| Same-version conflict | v9 `eventId` A vs. v9 `eventId` B | `CONFLICT`, never pick by arrival order |
| Valid restore | `DELETE v9 → RESTORED v10` | `ACTIVE v10` if domain permits |
| Non-restore update | `DELETE v9 → PATCH v10` | Reject transition or handle per explicit policy |
| Patch removes field | `$unset note` in MongoDB | Redis/Search drop old `note` |
| Replace omits field | Full snapshot v8 lacks `note` | Projection does not retain `note` |
| Mongo change `fullDocument` | Rapid v8 then v9 update | Never mistake v9 `fullDocument` for v8 snapshot |
| Mongo TTL delete | TTL monitor deletes late | Never infer `reason=USER_REQUEST` |
| Redis TTL timeout | Cache entry hits TTL | MongoDB/domain stays `ACTIVE` |
| Redis eviction | `maxmemory` evicts key | Never emits domain `DELETE` |
| Redis notification subscriber offline | Pub/Sub misses expired event | System does not lose business deletes |
| Redis `SET` forgets TTL | Cache update turns TTL to `-1` | Test catches and fixes TTL options |
| Lua gate same version | Repeated `UPSERT v8` same `eventId` | Duplicate no-op; zero new side effects |
| Lua gate stale | `DELETE v9` then `UPSERT v8` | Payload not resurrected |
| Lua metadata GC too early | Version gate vanishes before v8 replay | Test exposes resurrection risk |
| Cache refill after TTL | Payload missing, source `ACTIVE v8` | Rehydrate from current source, not blind v8 replay |
| Cassandra TTL expires | Cell no longer live | No fake domain expiry emitted |
| Cassandra offline replica | Wrong tombstone purge/repair | Operational test catches zombie risk |
| Neo4j relationship delete | Progress `DELETE` event | Only targeted edge/aggregate deleted |
| Neo4j stale `MERGE` | `DELETE v9` then `UPDATE v8` | `SyncState` prevents edge recreation |
| DynamoDB delayed TTL cleanup | Expired item not yet removed | Java auth `expiresAt` check blocks access |
| DynamoDB global table | Replicated TTL remove | Never assume every region carries service `userIdentity` |
| Kafka CDC delete + tombstone | `op=d` then key/null | Distinguish domain/delete record from compaction tombstone |
| Snapshot/CDC overlap | Update during backfill | No regression/no missed deletions |
| CDC retention exceeded | Consumer offline past log retention | Rebuild/resync; never report fake resume success |
| Outbox publish duplicate | Publish ACK lost then retry | Consumer dedups by `eventId`/version |
| Source update then crash before publish | Outbox in same transaction | Poller/CDC recovers event after restart |
| Projection ACK lost | Target write committed | Reconcile before replay duplicates side effects |
| Expiry vs. renewal race | Scheduler holds old snapshot, user renews | CAS blocks wrong expiry |
| Index orphan after delete | Source deleted, search keeps document | Reconciliation removes orphan |
| GDPR/privacy request | Source and all projections | Policy erasure workflow, not just cache `DEL` |
| Tenant isolation | T1/T2 share `userId`/`lessonId` | Zero cross-tenant deletions |
| Unknown schema version | Event schema v3, consumer knows v1/v2 | Quarantine; never silently skip |

### 27.1. Unit Tests on Change Kind

For the pure function `evaluateChange` in `23.2`, test at least:

```text
current        incoming            expected
null           UPSERTED v1         APPLY
ACTIVE v8      DELETED v9          APPLY
DELETED v9     UPSERTED v8         STALE
DELETED v9     DELETED v9 same ID  DUPLICATE
DELETED v9     DELETED v9 other ID CONFLICT
DELETED v9     PATCHED v10         ILLEGAL_TRANSITION
DELETED v9     RESTORED v10        APPLY (if authorized)
EXPIRED v11    UPSERTED v10        STALE
```

Unit tests cover decision policy only. Combine with integration tests of **concurrent CAS**, change streams, retries, retention, and connector configs to prove zero races when two workers write concurrently.

### 27.2. Fault Injection: Crash at Every Boundary

```mermaid
flowchart TD
  A["1. Source transaction commit"] --> B["2. Outbox publisher reads"]
  B --> C["3. Broker ACK publish"]
  C --> D["4. Projector receives event"]
  D --> E["5. Target write committed"]
  E --> F["6. Projector ACK/checkpoint"]
```

Simulate crashes **after each step** and restart:

- After (1) before (2): outbox still exists; event must publish.
- After (3) before saving publish-checkpoint: event may republish; consumer must not duplicate side effects.
- After (5) before (6): consumer re-reads event; version/`eventId` deduplicates.
- If source physically deleted between (1) and (2), outbox must still carry enough payload/version to delete projections accurately.
- If projector stays offline past stream retention, switch to resync instead of pretending full replay.

### 27.3. Reconciliation Tests Must Include "Orphan" Records

```text
Source:
  A: ACTIVE v8
  B: DELETED v9
  C: no longer live, tombstone v10

Search index:
  A: ACTIVE v7
  B: ACTIVE v8
  C: ACTIVE v7
  D: ACTIVE v4 (orphan)

Expected after safe reconcile:
  A updated to v8
  B hidden/removed and protected by v9
  C hidden/removed and protected by v10
  D removed only after authoritative absence proof
```

If the reconciler only upserts A, it leaves B/C/D broken. If it blindly deletes anything absent from a source snapshot without version checks, a fresh restore can be wrongly erased. Use snapshot boundaries, watermarks, and non-regressing checks.

## 28. Case Study Exercise: Syncing 10,000 Learner Progress Records

The system has:

- MongoDB as authoritative source, storing `LearningProgress` with `version` and `lifecycleState`.
- Transactional outbox + CDC pushing events into Kafka.
- Redis state cache with 10-minute TTL.
- Cassandra storing activity history with a different TTL.
- Neo4j holding `COMPLETED` and `CAN_ACCESS` edges.
- Search engine holding document metadata and display status.
- Periodic expiration job handling expired access entitlements.

One day, user `u42` undergoes this sequence:

```text
08:00   Progress UPDATE v8
08:01   Progress DELETE v9
08:02   Redis cache key hits TTL
08:03   Kafka replays UPDATE v8 due to consumer restart
08:04   Expiry scheduler scans stale candidate
08:05   User RENEW ACCESS v11 via valid command
08:06   Domain EXPIRE v10 from old job reaches consumer
08:07   MongoDB TTL cleanup purges another document
08:08   New Neo4j projector comes online after long downtime
```

### 28.1. Practice Questions

1. Distinguish UPDATE, explicit DELETE, and TTL expiry using three examples above.
2. Why must Redis `expired` notifications never emit `PROGRESS_DELETED`?
3. Determine the exact domain state after `v9 DELETE` and `v8` replay.
4. Given `v11 RENEW`, how must a late-arriving `v10 EXPIRED` event be handled?
5. If domain rules forbid UPDATE after DELETE without RESTORE, what outcome should `v10 PATCH` yield?
6. List the minimum fields of `ChangeEnvelope` to prevent cross-wiring tenants/keys/versions.
7. Distinguish `eventId` from `aggregateVersion` and `resumeToken`.
8. If a change stream `update` contains only `removedFields=["note"]`, what must the consumer do?
9. Why is `fullDocument=updateLookup` not guaranteed to be each event's individual snapshot?
10. Why is a MongoDB `delete` change event not guaranteed to be user-requested?
11. Design a transaction writing a soft delete + outbox event in MongoDB.
12. If the MongoDB source is a single instance not supporting multi-doc transactions, what options must be considered?
13. When a consumer saves the resume token before publishing and crashes, what bug occurs?
14. When a publisher publishes successfully yet loses the ACK, how do you avoid duplicate application?
15. Why can scanning a snapshot first and subscribing afterward lose events?
16. Does a backfill copying active records remove all search orphans? Why?
17. When Redis `SET` forgets `EX 600`, what can `TTL` become?
18. Distinguish `expired` and `evicted` in Redis.
19. Why don't keyspace notifications replace durable Kafka/outboxes?
20. How does Redis Lua stop `UPSERT v8` from resurrecting after `DELETE v9`?
21. If the Redis version key shares the payload's TTL, what risk arises?
22. How do you refill cache after TTL expiry when the same source version is not replayed?
23. Does Cassandra `USING TTL` emit per-row domain `EXPIRED` events by default?
24. Explain Cassandra tombstones/compaction versus business tombstones.
25. Is Neo4j `DETACH DELETE User` appropriate for deleting one progress relationship?
26. Once Neo4j deletes an edge, how do you keep an old `MERGE` event from recreating it?
27. Do DynamoDB TTL attributes use epoch seconds or milliseconds?
28. Does DynamoDB TTL remove items at the exact second of `expiresAt` and block reads before cleanup?
29. Why is `REMOVE` in a global table replica insufficient proof of TTL service deletion?
30. Distinguish Debezium `op=d` from Kafka tombstones `value=null`.
31. What does a per-aggregate Kafka partition key achieve, and which ordering problems still require a version gate?
32. Design `lastVersion` + `eventId` for a projector and explain stale/duplicate/conflict.
33. A user requests personal data deletion: list the stores/projections/logs/backups to inspect.
34. If a consumer is offline longer than stream retention, what recovery fits?
35. For a Search index holding orphans after deletion, propose a safe reconciliation algorithm.
36. Propose 5 observability metrics for deletion propagation and expiration.
37. Write at least 8 integration tests covering out-of-order, missed notifications, TTL lag, reboots, and tenant isolation.
38. If `DOMAIN_EXPIRED` arrives late while `expiresAt` has already passed, what must the Java auth API decide?
39. When may tombstone version v9 be purged from the durable ledger?
40. Explain why **physical cleanup** and **business authorization** must be monitored with two separate SLOs.

### 28.2. Suggested Answers and Practice Guidance

- **UPDATE v8 → DELETE v9 → UPDATE v8:** final state is `DELETED v9`. Version gate ignores replayed v8; cache TTL does not change domain version.
- **RENEW v11 → EXPIRE v10:** under shared aggregate version ordering, v10 is stale; current access is decided by the authoritative source. Expiry schedulers must CAS so they never emit a domain event contradicting current state.
- **MongoDB:** update state/version and write outbox in the same transaction; CDC forwards outbox events carrying reasons. Never infer `USER_REQUEST` from raw delete events.
- **Redis:** TTL lacks durable subscription guarantees. Use cache invalidation/authoritative reload; when strong guards are needed, store durable `lastVersion` metadata and apply atomically with payloads.
- **Cassandra:** TTL and `DELETE` manifest as storage tombstones, not default `DOMAIN_EXPIRED` messages to other systems. Proper repair/compaction keeps deletions across replicas.
- **Neo4j:** delete the exact relationship and persist sync-state versions; never `DETACH DELETE` user nodes just for a progress delete.
- **DynamoDB:** TTL cleans asynchronously using Number epoch seconds; read paths must check `expiresAt`; stream `REMOVE` is not a guaranteed reason-bearing domain event across all regions.
- **Kafka/Debezium:** `op=d` describes a DB delete, null tombstones serve compaction. Business reason events live in the outbox domain schema.
- **Reconciliation:** rebuild generations or run two-way ID/version comparisons with checkpoints rather than copying live records and assuming deletes propagated.
- **Privacy:** block reads per current permissions, and run dedicated erasure/retention workflows across every store, queue, backup, and log.
- **Testing:** same key across v8/v9/v10/v11, duplicate events, source delete + crash, stream retention expiry, multi-tenant isolation, lost expiration notifications, and index orphans.

## 29. Implementation Checklist and Conclusion

Before releasing a multi-store sync pipeline, verify every item:

1. **Authoritative source:** which store owns authority over state, deletes, restores, and domain expirations?
2. **Classification:** separated `UPDATE`, `PATCH`, `REPLACE`, `SOFT DELETE`, `HARD DELETE`, `DOMAIN EXPIRE`, `CACHE TTL`, and `EVICTION`?
3. **Event intent:** explicit reason/actor/aggregate ID rather than guessing business cause from physical changes?
4. **Keys:** tenant, `aggregateId`, source generation, and operation ID encoded deterministically?
5. **Version:** monotonically increasing within each aggregate and updated under CAS/transactions?
6. **Payload semantics:** `set/unset` patches distinct from full replacements without retaining deleted fields?
7. **Lifecycle:** restores/renewals require valid events and transitions, never letting old updates resurrect?
8. **Tombstones:** payloads deleted while `lastVersion`/delete markers survive long enough?
9. **Outbox:** source changes and event intents committed atomically per source capabilities?
10. **CDC:** understand operation types, resume tokens/checkpoints, retention, and `invalidate` cases?
11. **Snapshot:** initial loads have CDC boundaries, catch-up replays, and source version gates?
12. **Checkpoints:** advance only after apply or durable handoff, safely accepting duplicate replays?
13. **MongoDB:** `update`/`replace`/`delete` and `updateDescription`/`fullDocument` properly understood?
14. **MongoDB TTL:** TTL monitor is not treated as an exact-time domain expiry emitter?
15. **Redis:** `EXPIRE`/`expired`/`evicted` never converted into business deletes?
16. **Redis Pub/Sub:** never rely on keyspace notifications as a durable mandatory event source?
17. **Redis versions:** cache TTL does not clear proof blocking stale replays?
18. **Cassandra:** TTL/tombstones/compaction/repair never confused with CDC domain events?
19. **Neo4j:** delete only targeted nodes/relationships; never run `DETACH DELETE` out of scope?
20. **DynamoDB:** Number epoch-second TTL, async removal, and Streams retention/region identity understood?
21. **Kafka/Debezium:** CDC deletes distinguished from null-valued Kafka tombstones and business tombstones?
22. **Permission filters:** read paths verify current state/rights while projections lag?
23. **Lateness:** `UPDATE v8` after `DELETE v9` cannot resurrect; `RENEW v11` blocks stale `EXPIRE v10`?
24. **Idempotency:** `eventId`/payload hash/version and stored outcomes verified on retry?
25. **Failures:** timeouts/unknown outcomes never treated as definite deletes or definite failures?
26. **DLQ:** poison events, schema mismatches, and version conflicts retained for investigation?
27. **Reconcile:** able to detect and purge orphan documents, not merely upserting live source?
28. **Retention:** replay horizon, backups, and offline consumer durations accounted for before purging tombstones?
29. **Privacy:** deletes/hides scoped properly across every store, with logs/queues/backups obeying lifecycles?
30. **Metrics:** delete propagation lag, domain expiry delay, stale rejections, conflicts, CDC backlogs, and orphan counts tracked?
31. **Tests:** tests cover duplicates, reordering, stream retention expiry, cache notification loss, cross-tenant, and version CAS?
32. **Operations:** when a projector is offline long, rebuild/cutover/rollback runbooks and auditable checkpoints exist?
33. **Versions:** drivers, MongoDB, Redis, Cassandra, Neo4j, DynamoDB, and Kafka/Debezium pinned to real environment?
34. **SLOs:** separate "access expires on time", "event reaches projections", and "bytes physically purged"?

**Conclusion:** When syncing Java changes across multiple datastores, **updates**, **deletes**, and **expirations** are not synonymous. An `UPDATE` can be a patch or replacement; `DELETE` can be an intentional domain event or mere physical deletion; `EXPIRE` can mark logical end-of-validity while physical TTL cleanup arrives late. Redis cache evictions, Cassandra tombstones, MongoDB Change Stream deletes, DynamoDB Streams `REMOVE`, and Kafka compaction tombstones are **signals at different layers**, not interchangeable.

A reliable architecture writes **domain events with reasons and versions** at the authoritative source, transports them through checkpointed outboxes/CDC, and applies them to projections using **version gates + state-machine validation + idempotency**. Tombstones and reconciliation guard retries, lost streams, and destination "orphans". Read/authorization paths enforce expirations and revocations against authoritative truth rather than waiting for background physical TTL sweeps. Across MongoDB, Redis, Cassandra, Neo4j, and specialized datastores, **a write acknowledged in one store never implies every system is synchronized**.

### Reference Documentation

- MongoDB Manual — Change Streams: https://www.mongodb.com/docs/manual/changeStreams/
- MongoDB Manual — TTL indexes and background deletion process: https://www.mongodb.com/docs/manual/core/index-ttl/
- MongoDB Manual — Change Stream pre- and post-images: https://www.mongodb.com/docs/manual/changeStreams/#change-streams-with-document-pre--and-post-images
- MongoDB Java Sync Driver — Change Streams/transactions: https://www.mongodb.com/docs/drivers/java/sync/current/
- Redis — EXPIRE command and semantics: https://redis.io/docs/latest/commands/expire/
- Redis — Keyspace notifications, expired and evicted events: https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/
- Redis — SET/KEEPTTL options: https://redis.io/docs/latest/commands/set/
- Apache Cassandra — CQL TTL, delete/tombstone/repair documentation by version: https://cassandra.apache.org/doc/latest/
- Neo4j — Cypher DELETE and DETACH DELETE: https://neo4j.com/docs/cypher-manual/current/clauses/delete/
- Neo4j — Java Driver transactions and retries: https://neo4j.com/docs/java-manual/current/
- DynamoDB Developer Guide — Time to Live (TTL): https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html
- DynamoDB Developer Guide — TTL and DynamoDB Streams: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/time-to-live-ttl-streams.html
- DynamoDB Developer Guide — Streams retention and stream view types: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html
- Debezium Documentation — Change events, deletion, tombstones, outbox pattern: https://debezium.io/documentation/
- Apache Kafka Documentation — Topic log compaction and tombstones: https://kafka.apache.org/documentation/
- AWS Prescriptive Guidance — Transactional outbox pattern: https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html
