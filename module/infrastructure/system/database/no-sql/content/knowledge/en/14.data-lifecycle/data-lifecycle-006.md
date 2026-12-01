# Hard Deletes, Tombstones, and Propagation to Replicas

## 1. Why is deleting data in distributed NoSQL not simple?

An online learning platform stores learner profile `L001` on a multi-replica NoSQL cluster. The learner requests account deletion. The API sends `DELETE` and returns success. Yet does that mean all data has vanished?

Scenarios to examine:

- An offline replica never received the delete command.
- A Redis cache still holds the old profile.
- The search index still displays the learner because the delete event has not been processed yet.
- Read model tables still store the name, avatar, or details from the account.
- SSTables, journals, snapshots, or backups still hold the old data.
- A worker processes a delayed `UPDATE` and recreates the record after deletion.

To design the data lifecycle properly, we must distinguish **hard delete**, **soft delete**, **tombstones**, **propagation to replicas**, **physical reclamation**, and **synchronizing derived business copies**. These terms are related yet not synonymous.

**Lesson goal:** After this lesson, you will be able to analyze when a deletion takes effect, explain why deletion markers must be retained to prevent data resurrection, describe the role of compaction/repair in Cassandra, design versioned delete events, control caches/search, and build a resilient deletion workflow.

Examples use Cassandra/ScyllaDB, MongoDB, DynamoDB, Redis, and search engines. Each engine has distinct semantics, limits, and consistency levels; never assume every product behaves like Cassandra.

## 2. Distinguishing soft delete, hard delete, and physical purge

### 2.1. Soft delete

The application keeps the record while updating its status:

    {
      "learnerId": "L001",
      "displayName": "An",
      "status": "DELETED",
      "deletedAt": "2026-11-14T09:00:00Z",
      "version": 8
    }

Soft delete is useful when restoration, auditing, or policy-driven history retention is needed. Yet the payload remains in the source; if a query forgets to exclude `DELETED` status, data can leak.

### 2.2. Hard delete

MongoDB example:

    db.learners.deleteOne({ _id: "L001" });

The document is no longer an active record under the semantics of the collection and corresponding read paths. DynamoDB has `DeleteItem`, Redis has `DEL`, and Cassandra supports `DELETE` via CQL.

However, **an API-level hard delete does not prove that bytes were erased immediately from every file, replica, cache, backup, or derived store**.

### 2.3. Physical purge

Physical purge is the stage where old data is reclaimed from storage structures or rendered unrecoverable per policy. It can occur when:

- SSTables undergo compaction and tombstoned data meets purge eligibility.
- The storage engine reclaims disk regions.
- Snapshots/backups reach retention expiry.
- Object storage removes older object versions.
- The system uses cryptographic erasure (crypto-erasure) with an appropriate key design.

Not every hard delete operation equates to an immediate physical purge.

### 2.4. Milestones that must be stated separately

| Milestone | What is known | What is not yet certain |
|---|---|---|
| Soft delete | Record is marked inactive | Payload remains in source |
| Hard delete ACK | Delete command acknowledged for chosen scope | Other replicas may not have converged |
| No longer visible on read | Checked read path hides the data | Search/cache/backups may still hold it |
| Tombstone persisted | Evidence exists that old data was deleted | Old bytes may not yet be reclaimed |
| Compaction/purge | Eligible old data reclaimed at storage layer | External copies still require handling |
| Entire workflow completed | Committed pipeline steps executed | Must clearly state retention scope |

In design documents, the phrase "deleted" should always specify **deleted at source**, **hidden at API**, **propagated to replicas**, **cleaned in derived stores**, or **expired from backup retention**.

## 3. What is a tombstone and why does it matter?

### 3.1. Replica misses a DELETE

Suppose key `K` is replicated across three nodes:

    Replica A: K = ACTIVE, version 7
    Replica B: K = ACTIVE, version 7
    Replica C: K = ACTIVE, version 7

`C` loses network connectivity. A version-8 delete arrives at `A` and `B`:

    Replica A: DELETE version 8 applied
    Replica B: DELETE version 8 applied
    Replica C: still holds ACTIVE version 7

If `A` and `B` simply forgot `K` entirely, when `C` returns, `C`'s stale data risks replicating back. The cluster cannot tell whether `A`/`B` lack `K` because **it never existed** or because **it was deleted at a newer version**.

### 3.2. Retaining proof of deletion

If `A`/`B` keep a deletion marker:

    Replica A: TOMBSTONE K, version 8
    Replica B: TOMBSTONE K, version 8
    Replica C: ACTIVE K, version 7

then the system has information for reconciliation. Under the storage engine's timestamp/version rules, the newer deletion decision overrides the stale data.

**Absence of data** is not the same as **evidence that data was deleted**. Tombstones preserve that evidence across a critical window.

### 3.3. Two layers of tombstones

**Storage tombstone:** engine-internal metadata—for example, Cassandra marking a cell, row, range, or partition as deleted. It is not necessarily a status field inside a document.

**Business tombstone:** an application-managed record preventing stale events from recreating data after a hard delete:

    {
      "entityId": "L001",
      "deleted": true,
      "lastAppliedVersion": 8
    }

These two layers share a similar goal yet do not replace each other. Cassandra tombstones protect replica reconciliation; business tombstones protect read models, caches, and search against out-of-order events.

### 3.4. Propagation flow

    Client sends DELETE(K)
              |
              v
        Coordinator
          /      \
         v        v
      Replica A  Replica B  -> write tombstone
                    |
                 ACK per requested level

      Replica C is offline and holds the old copy.
      When C returns, repair/sync must
      propagate the newer deletion info.

This is a conceptual diagram; exact ACK, coordinator, repair, and conflict-resolution mechanics must be verified per engine.

## 4. Cassandra/ScyllaDB: deletion markers in an LSM-tree

### 4.1. SSTables are not mutated arbitrarily in place

In **LSM-tree** storage, new mutations go through append-friendly structures and flush to immutable SSTables. A single value can have multiple versions across different files:

    Older SSTable:   K = "An", timestamp=t1
    Newer SSTable:   K = "An Nguyen", timestamp=t2
    Newest SSTable:  TOMBSTONE(K), timestamp=t3

When `t3` wins under mutation semantics, old data is no longer returned by valid read paths. Later compaction can merge SSTables and safely drop superseded values and eligible tombstones.

This explains why **a `DELETE` command finishes much faster than physical reclamation**.

### 4.2. Operations that create tombstones

In Cassandra, tombstones can arise from:

- Deleting a column (`DELETE` column).
- Deleting a row by primary key.
- Deleting a range of rows or an entire partition where syntax supports.
- Data expiring via TTL.
- Certain updates that nullify or overwrite prior values (e.g., setting `null` or replacing collections).

A tombstone does not always map one-to-one to an entire JSON document. Deletion granularity and data shape affect read and compaction costs.

### 4.3. CQL example: deleting an event

    CREATE TABLE activity_by_learner_day (
        learner_id text,
        activity_day date,
        occurred_at timestamp,
        event_id uuid,
        event_type text,
        payload text,
        PRIMARY KEY (
            (learner_id, activity_day),
            occurred_at,
            event_id
        )
    ) WITH CLUSTERING ORDER BY (
        occurred_at DESC,
        event_id ASC
    );

Deleting a single exact row:

    DELETE FROM activity_by_learner_day
    WHERE learner_id = 'L001'
      AND activity_day = '2026-11-14'
      AND occurred_at = '2026-11-14T08:40:00Z'
      AND event_id = 550e8400-e29b-41d4-a716-446655440001;

In this model, the partition key is `(learner_id, activity_day)`. If millions of events for `L001` span many days, the application needs a way to locate the relevant partitions and throttle load. Never assume `WHERE learner_id` alone efficiently deletes an entire history.

### 4.4. Mutation timestamps differ from business timestamps

In Cassandra, the mutation timestamp resolves conflicts across writes and deletes. It is not simply the business event time stored in `occurred_at`.

If clients assign arbitrary mutation timestamps or clocks drift across producers, `DELETE` and `INSERT` on the same key can yield surprising results. Respect the specific engine's timestamp, consistency, and transaction rules.

## 5. gc_grace_seconds, repair, and zombie data risk

### 5.1. Tombstones must be kept long enough

Replica `C` was offline when `A`/`B` received `DELETE`. If `A`/`B` purge the tombstone **before `C` receives the deletion**, when `C` returns it still holds the old data. Reconciliation can propagate that old data back to `A`/`B`, causing the record to **resurrect (data resurrection or zombie data)**.

### 5.2. Role of gc_grace_seconds

**gc_grace_seconds** is a Cassandra configuration governing how long tombstones are retained before becoming eligible for garbage collection, alongside other conditions.

    Day 1: A/B hold tombstone; C is offline holding old K.
    Day 2: C has not yet repaired.
    Day 5: A/B still retain deletion info.
    Day 6: Tombstone may become purge-eligible
           depending on grace, compaction, and other conditions.
    Day 7: C returns. If deletion marker was purged,
           old data on C risks resurrecting.

This illustrates the risk; it does **not** mean tombstones vanish automatically the instant `gc_grace_seconds` elapses. Compaction, overlapping SSTables still holding data, and safety checks also govern reclamation.

### 5.3. TTL and gc_grace_seconds are different

| Concept | Role |
|---|---|
| TTL | Duration a value remains valid per policy |
| Tombstone | Deletion/expiration marker |
| gc_grace_seconds | A factor determining when a tombstone becomes eligible for purge |
| Compaction | Merges older data and can drop dead values/tombstones |
| Repair | Reconciles replicas to resolve missed mutations |

A 7-day TTL does **not** prove every byte of data was physically erased at the exact second of expiration.

### 5.4. Never lower grace to 0 arbitrarily

Lowering grace merely to silence tombstone warnings can destroy deletion evidence before an offline replica is repaired. Evaluate:

- Replication factor, topology, and consistency levels.
- Maximum duration a replica may stay offline.
- Repair schedules, scope, and completion times.
- Hinted handoff retention limits.
- Active compaction strategy.
- Guidance for the exact product and version.

**Hinted handoff does not fully replace anti-entropy repair.** Hints have retention windows and coverage limits. Long-disconnected replicas still require repair to converge.

### 5.5. Tombstone-heavy queries

When a partition accumulates many TTL-expired or `DELETE`d rows, queries may scan past huge numbers of tombstones just to return a few live rows. This increases CPU, I/O, p95/p99 latency, and timeout risk.

To improve this, evaluate:

- Time bucketing and query boundaries.
- Compaction strategies suited to TTL workloads.
- Delete volume and patterns.
- Pagination designs.
- Retention lengths and write rates.

Never solve performance issues by trading away replica safety without understanding the consequences.

## 6. Consistency: what does an acknowledged DELETE mean?

### 6.1. Write and read acknowledgment levels

In an `RF=3` cluster, a `DELETE` acknowledged at a chosen write consistency level can succeed before all replicas catch up. On subsequent reads, read consistency and reconciliation determine whether stale or fresh state is observed.

Example:

    Replica A: tombstone K
    Replica B: tombstone K
    Replica C: stale data K

If the read path lacks sufficient guarantees for business requirements,
clients may temporarily observe the old value.

Quorums and overlapping replica sets improve mutation visibility guarantees, yet you should never rely on a simplistic replica-count formula as absolute proof across all races, timestamp behaviors, or topologies.

### 6.2. A timeout does not confirm deletion failed

    Client sends DELETE K.
    Server applies mutation.
    Response is lost.
    Client receives timeout.

The client cannot know for sure whether the operation applied. Retries require idempotency and potentially a version/generation check to avoid accidentally deleting a newly recreated entity reusing the same ID.

### 6.3. Read-after-delete differs from physical purge

A `GET` returning 404 after `DELETE` only proves that specific read path did not return the record at check time. It does not prove every replica, cache, search index, snapshot, and backup has been purged.

## 7. MongoDB: hard delete in a replica set

### 7.1. deleteOne and write concern

    db.learners.deleteOne({ _id: "L001" });

In a replica set, changes replicate from primary to secondaries per MongoDB mechanics. If a write is acknowledged at a level insufficient to survive rollback after failover, it carries loss risk under certain failure conditions.

When higher durability is needed, choose `majority` write concern where supported by deployment topology:

    db.learners.deleteOne(
      { _id: "L001" },
      { writeConcern: { w: "majority" } }
    );

`majority` does not mean every secondary applied it instantaneously, nor that caches, search, or backups were automatically cleared.

### 7.2. Change streams for updating derived stores

    const stream = db.learners.watch([
      { $match: { operationType: "delete" } }
    ]);

    for await (const event of stream) {
      const key = event.documentKey;
      // Delete corresponding projections.
      // Persist resume token/checkpoint.
      console.log(key);
    }

Change streams depend on replica set or sharded deployments and are bounded by oplog/change stream history retention. A worker offline longer than retention may need to backfill or rebuild.

### 7.3. Deleting a document is not secure erase

Hard-deleting from an active collection does not prove old bytes were overwritten in storage files, journals, or backups. When handling sensitive data, enforce security and retention policies across all copies.

## 8. DynamoDB: DeleteItem, GSIs, Streams, and TTL

### 8.1. DeleteItem by key

AWS SDK for JavaScript v3 example:

    import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
    import {
      DynamoDBDocumentClient,
      DeleteCommand
    } from "@aws-sdk/lib-dynamodb";

    const client = DynamoDBDocumentClient.from(
      new DynamoDBClient({ region: "ap-southeast-1" })
    );

    await client.send(new DeleteCommand({
      TableName: "Learners",
      Key: { PK: "LEARNER#L001", SK: "PROFILE" }
    }));

### 8.2. Conditional delete

If the application only wants to delete version 7:

    await client.send(new DeleteCommand({
      TableName: "Learners",
      Key: { PK: "LEARNER#L001", SK: "PROFILE" },
      ConditionExpression: "#v = :expected",
      ExpressionAttributeNames: { "#v": "version" },
      ExpressionAttributeValues: { ":expected": 7 }
    }));

If the item already moved to version 8, the condition fails, preventing blind deletion based on stale reads. This guard applies only to the source item and does not automatically propagate to other systems.

### 8.3. Eventual GSIs

DynamoDB Global Secondary Indexes update asynchronously. After `DeleteItem` completes on the base table, a GSI query can temporarily continue returning the stale entry.

Therefore, never rely solely on an eventually consistent GSI to authorize access or transactions requiring immediate consistency.

### 8.4. Streams and Global Tables

DynamoDB Streams emit item changes to projection workers. Depending on configuration, events contain keys or item images. Workers must still manage checkpoints, retries, ordering, and stream retention.

Global Tables replicate mutations across Regions per active mode. A `DELETE` concurrent with an `UPDATE` in another Region is subject to product conflict resolution. Never assume deleting in one Region instantly wins over all operations across every Region.

### 8.5. TTL does not delete instantaneously

DynamoDB TTL marks items eligible for cleanup once `expiresAt` passes. Sweeping is asynchronous; items remain readable until the service removes them. If a token expires at 09:00, the API must inspect `expiresAt` and reject it at 09:10 even if TTL has not swept the item yet.

## 9. Redis: DEL, UNLINK, and cache repopulation bugs

### 9.1. DEL and UNLINK

    SET learner:L001 "cached-data"
    DEL learner:L001

`DEL` removes the key from the logical keyspace. For large values:

    UNLINK large:key

`UNLINK` removes the key from the keyspace immediately and reclaims memory asynchronously, reducing latency spikes when freeing large data structures.

### 9.2. TTL and replication

    SET session:L001 "session-data" EX 3600
    TTL session:L001

Redis expires keys via active/passive mechanisms and replicates state between primary and replicas per version and topology. That does not mean snapshots, AOF/RDB files, or backups physically erase bytes at that same moment.

### 9.3. Cache repopulated with stale data

    t0: Request A reads L001 ACTIVE from source.
    t1: Request B hard-deletes L001 at source.
    t2: Worker DEL cache:L001.
    t3: Request A SET cache:L001 = ACTIVE from stale result.
    t4: Request C GET cache:L001 -> ACTIVE.

This is a **cache repopulation race**. Deleting the cache once is insufficient if an in-flight stale request can write back afterward.

Mitigations:

- Tag cache keys with generation or version.
- Negative cache / business tombstone that outranks older versions.
- Conditional cache writes rejecting stale sources.
- Deletion gate at the API/authorization layer.
- Appropriate TTLs, without treating TTL as an instant authorization guarantee.

Redis Cluster has constraints on multi-key operations spanning different hash slots; never assume a multi-key script or transaction executes atomically across the whole cluster.

## 10. Search indexes: deleted data can still appear

### 10.1. Delete and refresh

Elasticsearch/OpenSearch-style API example:

    DELETE /learners_v1/_doc/L001

The search engine may acknowledge the index/delete request, yet search queries only observe the change after refresh/visibility intervals. Data in older segments is also physically reclaimed later during merges.

### 10.2. Stale events causing resurrection

    v10: LEARNER_UPDATED -> ACTIVE
    v11: LEARNER_DELETED

    Worker A processes v11: deletes document.
    Worker B receives delayed v10: indexes ACTIVE.

If Worker B writes unconditionally, `L001` resurrects in search despite being deleted at the source. You need versioned deletes, business tombstones, or equivalent version enforcement.

### 10.3. Reindexing from an old snapshot

If index `v2` is built from a snapshot taken before `DELETE v11`, `L001 ACTIVE` can be reindexed. A rebuild workflow must:

1. Record the snapshot watermark.
2. Consume events occurring after that watermark, including `DELETE`s.
3. Reconcile by version/generation.
4. Validate before switching aliases.

Never rebuild from an old snapshot and assume it matches current authoritative state.

## 11. Versioned DELETE events and business tombstones

### 11.1. Deletion events with minimal metadata

Source `L001` is at version 7. Upon deletion, emit:

    {
      "eventId": "EVT-DEL-008",
      "tenantId": "T1",
      "entityType": "LEARNER",
      "entityId": "L001",
      "entityVersion": 8,
      "generationId": "GEN-001",
      "operation": "DELETE",
      "occurredAt": "2026-11-14T09:00:00Z"
    }

The event only needs fields for routing and preventing invalid replays; avoid publishing full deleted personal profiles onto message buses unnecessarily.

### 11.2. Anti-resurrection metadata

    {
      "entityId": "L001",
      "lastAppliedVersion": 8,
      "deleted": true,
      "generationId": "GEN-001"
    }

A projection can purge the payload while retaining minimal metadata showing that `UPDATE v7` is obsolete.

### 11.3. Projection update pseudocode

    apply(event):
        current = readProjectionMetadata(event.entityId)

        if current and event.generationId != current.generationId:
            handleGenerationConflict(event, current)

        if current and event.entityVersion <= current.lastAppliedVersion:
            return STALE_OR_DUPLICATE

        if event.operation == DELETE:
            removeVisiblePayload(event.entityId)
            saveTombstone(event.entityVersion)
        else:
            upsertProjection(event.payload, event.entityVersion)

Comparing versions and updating state must be **atomic or properly serialized**. Two workers reading an old version concurrently and issuing unconditional `PUT`s can still write out of order.

### 11.4. Beware ID reuse

    v8: DELETE L001 generation GEN-001.
    v9: CREATE L001 generation GEN-002.
    Delayed DELETE v8 arrives after v9.

Relying solely on `entityId` lets the stale event mistakenly delete the new entity. Options include forbidding ID reuse, using `generationId`, or maintaining monotonically increasing versions across lifecycles.

### 11.5. Tombstone retention

Business tombstones may hold IDs linked to personal data. Determine:

- How late can stale events arrive?
- How long can old backups/snapshots be restored?
- Does a deletion ledger prevent resurrection after markers expire?
- Which metadata fields are strictly needed and who may access them?

Do not keep them forever without justification, yet do not purge them too early and reopen the door to stale data reappearing.

## 12. Dual writes/deletes and the transactional outbox

### 12.1. Why sequential delete calls leave leftovers

    await source.deleteLearner(learnerId);
    await redis.del("learner:" + learnerId);
    await search.deleteDocument(learnerId);
    await dashboardView.deleteByLearner(learnerId);

If the process crashes after line one, the source is deleted while cache, search, and read models remain stale. Independent systems do not form a shared transaction simply because code invokes them sequentially.

### 12.2. Outbox when the source supports transactions

    BEGIN
      Validate deletion request.
      Record deletion version/generation.
      Delete or transition source state per policy.
      INSERT OUTBOX(LEARNER_DELETED, L001, version=8).
    COMMIT

Workers read events, update projections, and store checkpoints. The outbox closes the "committed delete without emitting event" gap, yet **does not guarantee consumers process once**.

You still need retries, idempotency, version checks, dead-letter queues, and reconciliation.

### 12.3. CDC and retention

Change Data Capture reads committed mutations from the source. Yet change logs/streams have bounded retention and ordering scopes. If a consumer goes offline too long, never assume it can replay every `DELETE` indefinitely; use backfills/rebuilds driven by the source and deletion ledger.

### 12.4. Fan-out across multiple stores

    Delete API
       |
       v
    Source + Outbox
       |
       v
    Event bus
       |------------> Cache invalidation
       |------------> Search cleanup
       |------------> Read model cleanup
       |------------> File cleanup
       |------------> Analytics cleanup
       |
       v
    Deletion job / reconciliation

Deletion paths must cover every real copy, not just the ones remembered when writing a single handler.

## 13. Deleting denormalized and linked data

A Learner may appear in:

    Learner source
      +-- Enrollment
      +-- Progress
      +-- LearningActivity
      +-- LearnerCourseView
      +-- Search index
      +-- Redis session/cache
      +-- Submitted files
      +-- Analytics, logs, exports, backups

Hard-deleting the `Learner` document does not automatically delete every `Enrollment` or `LearningActivity` without explicit cascades or workflows.

### 13.1. Design lookup paths for deletion

If activities are partitioned by `(learnerId, activityDay)`, deleting all activities requires identifying all relevant days/buckets. If a read model is keyed only by `courseId`, you need a reverse lookup or mapping table to locate every record belonging to `learnerId`.

**Query-driven modeling serves not only reads; it must also account for deletion and retention queries.**

### 13.2. Fan-out deletes

Deleting one million activities can generate:

- Massive mutations/tombstones.
- Backlogs in projection workers.
- Heavy I/O and compaction load.
- Prolonged deletion execution times.

Use batching, rate limits, checkpoints, and resumable failure paths. If policy demands immediate invisibility, block access at the API layer before physical deletion completes.

## 14. Multi-stage deletion workflows

An example state pipeline:

    REQUESTED
       |
       v
    ACCESS_BLOCKED
       |
       v
    SOURCE_DELETED
       |
       v
    PROJECTIONS_CLEANING
       |
       v
    ACTIVE_COPIES_CLEANED
       |
       v
    RETENTION_PENDING
       |
       v
    COMPLETED

**REQUESTED:** Request received and validated.

**ACCESS_BLOCKED:** API/authorization stops serving revoked data even if caches/search lag.

**SOURCE_DELETED:** Deletion applied at source per chosen consistency/durability level.

**PROJECTIONS_CLEANING:** Workers are cleaning derived copies.

**ACTIVE_COPIES_CLEANED:** Live serving stores reconciled per contract.

**RETENTION_PENDING:** Backups/snapshots remain within defined retention windows.

**COMPLETED:** Reached only after all committed workflow conditions are verified.

### 14.1. Checkpoints

    DeleteJob JOB-1001
    Target = LEARNER#L001

    Source profile:      DONE
    Enrollment:          DONE
    LearningActivity:    IN_PROGRESS, cursor=page-25
    Search:              PENDING
    Redis cache:         DONE
    Submitted files:     PENDING
    Backup:              RETENTION_PENDING

If a worker crashes, the job resumes from its checkpoint. Yet each `DONE` must define its exact meaning: command sent, unreadable, reconciled, or physically purged?

## 15. Backups, snapshots, and restores can resurrect data

### 15.1. Old backups remain valid under retention

    Day 1: Backup contains L001.
    Day 2: L001 requests deletion.
    Day 2: Source hard delete succeeds.
    Day 3: Day-1 backup still within 30-day retention.

Deleting at the source does not selectively scrub old backups. For immutable backups, explicitly define deletion and retention policies, including access restrictions and encryption.

### 15.2. Restores must replay deletion decisions

If on Day 10 you restore Day 1's backup without replaying Day 2's deletion decision, `L001` can reappear.

A restore workflow:

1. Identify the snapshot timestamp.
2. Fetch the deletion ledger/events effective after that timestamp.
3. Apply those deletions before opening restored data to users.
4. Rebuild caches/search/read models from the reconciled source.
5. Verify permissions and run reconciliation.

### 15.3. Cryptographic erasure

**Crypto-erasure** destroys per-data-group decryption keys so ciphertext becomes unreadable. Yet to guarantee effectiveness, ensure no plaintext copies or backup keys remain usable in caches, logs, snapshots, or external systems.

## 16. TTL: expiration and physical cleanup are two milestones

| Engine | Relevant semantics |
|---|---|
| Cassandra | Expired TTL acts as deletion state; physical purge runs via compaction when eligible |
| MongoDB TTL index | Background deletion; no exact-second deletion guarantee |
| DynamoDB TTL | Expired items swept asynchronously; may linger temporarily |
| Redis EXPIRE | Active/passive expiration and separate replication behavior |
| Search index | Retention jobs/ILM or delete events depending on config |

If an access token expires at 09:00 while DynamoDB TTL does not sweep the item until 09:20, the API must **reject the token at 09:10**. Access expiration belongs to auth logic, not the database's byte-reclamation schedule.

### 16.1. Late-arriving data

A sensor records an event on Day 1 that arrives on Day 40. If retention is 30 days **from measurement time**, granting a fresh 30-day TTL on ingestion keeps the data far past policy.

Standardize event time versus ingest time, how expired late events are handled, and whether writing into already-purged buckets is allowed.

## 17. Security and personal data

### 17.1. Never grant access from stale copies

An account is deleted at the source while search/cache still lag. If an API reads that stale copy and exposes sensitive data, deletion has not taken effect on the serving path.

Use a **deletion gate** or trusted authorization check to block upfront while workers finish purging derived stores.

### 17.2. Deletion metadata still needs protection

Business tombstones containing IDs and `deletedAt` may still relate to an individual. Define their allowed purpose, access permissions, retention, and purge strategy once anti-resurrection protection is no longer required.

### 17.3. Differing data-retention obligations

A paid order may involve invoices, refunds, and audits. Deleting an account does not automatically mean erasing every transaction record immediately if lawful retention obligations apply. Coordinate with legal/security policies instead of issuing one blanket `DELETE` across all data types.

## 18. Monitoring and reconciliation

### 18.1. Key metrics

| Metric | Purpose |
|---|---|
| Delete requests accepted | Accepted request volume |
| Source delete success/failure | Source health |
| Replica repair health | Risk of replicas missing mutations |
| Tombstone/compaction metrics | Deletion-marker processing cost |
| Pending deletion jobs | In-flight backlog |
| Oldest pending delete age | Stuck jobs |
| CDC/outbox lag | Replica/projection sync latency |
| Retry/DLQ count | Failing delete events |
| Search visibility lag | Index still surfacing stale items |
| Cache invalidation lag | Unconverged cache entries |
| Source–projection mismatch | Copies diverging from source state |
| Restore deletion replay failures | Resurrection risk from backups |

### 18.2. Propagation lag

\[
\text{DeletePropagationLag}
= t_{\text{copy no longer visible}}
- t_{\text{source commit}}.
\]

Measure per store at p50/p95/p99, not just `DELETE` dispatch time. Search refreshes and cache repopulation can keep data visible after a worker logs `ACK`.

### 18.3. Reconciliation

    for each deletionJob marked activeCopiesCleaned:
        verify authoritative source state
        verify search no longer serves entity
        verify read models no longer serve entity
        verify cache cannot return stale entity
        record backup/retention status
        repair or alert on mismatches

A single `GET` returning 404 on one replica does not prove the entire cluster has converged; verification checks must respect each engine's consistency semantics.

## 19. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Treating DELETE ACK as purged everywhere | False compliance claims | Distinguish deletion milestones |
| Purging tombstones before repair | Zombie data | Safe grace periods and repairs |
| Treating hinted handoff as a substitute for repair | Long-offline replicas miss deletes | Anti-entropy repair |
| Forgetting search/cache | Deleted items keep appearing | Outbox/CDC and deletion gates |
| Stale UPDATE arrives after DELETE | Projection resurrects | Versions/CAS/tombstones |
| Calling cache DEL only once | Stale request repopulates cache | Version-aware caching |
| Using eventual GSI to confirm immediate delete | Stale entries still returned | Check authoritative source |
| Using TTL as an auth-expiry clock | Expired tokens accepted | Explicit `expiresAt` checks |
| Restoring old snapshots without replaying deletes | Deleted profiles return | Deletion ledger |
| Reusing IDs without generations | Deletes wrong new entity | Stable IDs or generations |
| Deleting profiles while forgetting derived data | Data leaks | Data inventory |
| Deleting millions of rows unthrottled | Write/tombstone storms | Batches/checkpoints/buckets |
| Not measuring lag and drift | Silent prolonged bugs | Metrics and reconciliation |
| Keeping sensitive deletion metadata forever | Privacy risk | Bounded retention |

## 20. Practice exercises

### Exercise 1. Classifying deletion milestones

Given:

1. `DELETE` is acknowledged.
2. Source `GET` no longer sees the record.
3. Offline replica receives tombstone via repair.
4. Compaction reclaims old SSTable.
5. Redis/search stop returning the data.
6. Old backup expires past retention.

Classify each into **source commit, logical visibility, replica propagation, physical purge, derived-data cleanup, and backup retention**. Why can't all milestones collapse into a single `DONE` state?

### Exercise 2. Zombie data in Cassandra

`RF=3`: `A`/`B` receive `DELETE(K)`, `C` is offline. Days later, the tombstone is purged from `A`/`B` before `C` repairs.

Explain the resurrection risk, the role of `gc_grace_seconds`, and repair. Should grace be dropped to `0` just to silence tombstone alerts? State the conditions to evaluate.

### Exercise 3. Versioned delete

    v10: LEARNER_UPDATED, status=ACTIVE
    v11: LEARNER_DELETED

A worker receives `v11` and later receives `v10`. Design a business tombstone with `lastAppliedVersion`, show how `v10` is rejected, and explain `generationId` when recreating an entity with the same ID.

### Exercise 4. Cache repopulation

    t0: A reads ACTIVE user.
    t1: B DELETES user at source.
    t2: Worker DELs cache.
    t3: A SETs cache with stale ACTIVE data.

Explain the bug. Propose two cache protections and one API authorization protection while replicas remain unconverged.

### Exercise 5. TTL and access control

A token expires at 09:00, yet DynamoDB TTL sweeps the item at 09:20. May the API accept the token at 09:10? Why must `expiresAt` be checked? Can an 08:30 backup still contain the token after 09:00?

### Exercise 6. Multi-store account deletion workflow

A system stores profiles in MongoDB, events in Cassandra, `Enrollment` projections in DynamoDB, sessions in Redis, a search index, and files in object storage.

Design:

- Data inventory and access-blocking gate.
- Outbox/CDC events with ID, version, and generation.
- Per-store deletion workers with retries/idempotency.
- Checkpoints, DLQs, and reconciliation.
- Backup restore procedure without resurrecting data.
- Exact criteria required before marking `COMPLETED`.

### Exercise 7. Sensor data retention

A device emits 2,000 events/second. Events per day:

\[
2,000 \times 86,400 = 172,800,000.
\]

Why can deleting old events one by one overload the system? Propose time buckets, TTLs, and safe compaction/repair strategies. If Day-1 data arrives late on Day 45, how should it be handled under a 30-day retention policy measured from event time?

### Exercise 8. Soft delete or hard delete for orders?

A paid order contains refund records and invoices needed for reconciliation. The user asks to delete their account. Analyze how to separate identifying personal data (to delete or anonymize) from transaction records subject to retention obligations, plus impacts on search/cache/backups and deletion proof.

## 21. Summary

In distributed NoSQL, a **hard delete** is typically only the first step of a larger sequence. **Tombstones** let engines like Cassandra retain evidence that old data was deleted long enough for replicas that missed mutations to repair without resurrecting data. **Compaction, `gc_grace_seconds`, and anti-entropy repair** directly govern the safety of purging deletion markers.

At the application layer, copies can reside across **replicas, GSIs, caches, search, read models, files, logs, and backups**. Outbox/CDC, versioned/generation-tagged events, business tombstones, idempotent workers, and reconciliation workflows enable resilient propagation of deletion decisions.

When designing a deletion feature, always answer clearly:

1. **Which data is deleted in which locations?**
2. **When is data no longer served, and when is it physically reclaimed?**
3. **What stops stale replicas, events, or snapshots from resurrecting data?**
4. **If a step fails, how do retries and repairs proceed?**
5. **How do we verify all copies reached the committed deletion state?**

A trustworthy system never equates **a successful `DELETE`** with **every store having forgotten the data**. It defines explicit guarantee boundaries, propagates deletion state reliably, blocks stale events, and monitors the entire data lifecycle.
