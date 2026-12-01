# Recovering Accidentally Deleted Data and Verifying It Never Reappears

In the NoSQL data lifecycle, **deleting data** does not mean a record vanishes instantaneously from everywhere. Data can persist across replicas, snapshots, backups, caches, search indexes, read-model tables, message queues, and analytics warehouses. This creates two requirements that must be solved together: **recovering accidentally deleted data** and **ensuring validly deleted data never reappears**.

Restoring from an older backup can bring back a mistakenly lost profile, yet can also resurrect an account that a user asked to delete after the backup timestamp. Conversely, a replica that missed a tombstone can reintroduce a deleted record after repair or failover. A CDC consumer replaying an older `CREATE` event can push a document back into the search index even while the source record sits in `DELETED` state.

Therefore, a trustworthy recovery plan must know **what was deleted, by whom and why, which version is valid, which source may restore it, where valid deletions must remain enforced, and what evidence proves the final outcome is accurate**.

This lesson covers distinguishing accidental deletes from valid deletes, choosing snapshots/PITR, selective recovery, retaining tombstones or deletion ledgers, blocking stale event replays, and post-restore verification across NoSQL products. Examples involving MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and search/read models must always be adapted to your **actual version and configuration**, rather than treated as verbatim runbooks for every deployment.

## 1. Two distinct yet tightly coupled problems

Suppose the platform has two customers, **C-42** and **C-99**.

~~~text
10:00 — Snapshot S1 contains both C-42 and C-99.
10:05 — Buggy cleanup job accidentally deletes C-42.
10:10 — A valid request to delete C-99 is approved.
10:30 — Operations wants to restore C-42 from S1.
~~~

If you overwrite production with all of `S1`:

- **C-42** returns: that is the desired outcome.
- **C-99** also returns: that is **policy-violating resurrection**.
- Valid changes made between 10:00 and 10:30 can be lost.
- Change consumers may detect a burst of new records and trigger unwanted side effects.

Thus, **having backups** and **recovering accurately** are two separate capabilities. Backups preserve historical state, yet cannot automatically distinguish accidental deletes from valid deletes.

### Concepts to distinguish

| Concept | Meaning |
| --- | --- |
| **Accidental delete** | Wrong deletion caused by software bugs, human error, or misconfigured TTL. |
| **Intentional delete** | Deletion approved by business rules or an authorized principal. |
| **Soft delete** | Keeps the record while marking it deleted, typically via `status`/`deletedAt`/`version`. |
| **Hard delete** | Removes the record under storage semantics; does not mean all physical backups vanish immediately. |
| **Tombstone** | Deletion marker kept to propagate or preserve evidence that data is no longer valid. |
| **TTL / expiration** | Data expires after its lifetime; physical deletion mechanics vary by engine. |
| **Snapshot/backup** | Data copy preserved for recovery. |
| **PITR** | Point-in-time recovery: restores to a supported timestamp within the retention window. |
| **Resurrection** | Deleted data reappearing from stale records, replicas, restores, CDC, or imports. |
| **Deletion ledger** | Authoritative record of deletion intent, version, and deletion scope. |
| **Reconciliation** | Comparing source data, copies, and business intent to detect and repair drift. |

Cassandra tombstones, soft-deleted documents, and deletion ledger records **differ in role and guarantee scope**; never treat those three terms as synonyms.

## 2. Why can deleted data reappear?

A single source document can replicate along many paths:

~~~mermaid
flowchart LR
    API[Business API] --> SRC[Authoritative NoSQL]
    SRC --> R[Replica / Region]
    SRC --> B[Backup / snapshot]
    SRC --> E[CDC / event stream]
    E --> M[Read models]
    E --> S[Search index]
    M --> C[Cache]
    SRC --> A[Analytics / export]
~~~

Common resurrection vectors:

1. **Stale replica:** an offline node missed the delete, then rejoins carrying old data.
2. **Old backup restore:** the backup holds documents predating a valid deletion.
3. **CDC replay:** an older `CREATE`/`UPDATE` event arrives after `DELETE` and gets upserted by a consumer.
4. **Reindex:** an index rebuilds from a snapshot that did not filter deleted records.
5. **Import:** historical CSV/JSON batches get loaded into live data.
6. **Cache:** stale keys remain within TTL, invalidation was missed, or bidirectional sync writes cache back to source.
7. **Distributed regions:** conflict resolution picks an older update, or regions diverge in state.
8. **Offline devices:** a disconnected client syncs a pre-deletion version after account erasure.
9. **Denormalized read models:** detail records were deleted while list tables still hold entries.
10. **Test restore leaks:** a staging environment holding old data accidentally syncs into production.
11. **TTL lag:** data expired yet remains readable somewhere before background sweeps run.
12. **Improper repair/compaction:** deletion markers vanish before stale replicas sync.

Every vector needs a control **preventing old data from overriding newer deletion state**, not just a `DELETE` on the primary.

## 3. Not seeing data on read does not prove safe deletion

Suppose:

~~~text
GET /customers/C-99 -> NOT_FOUND
~~~

A `NOT_FOUND` result could mean the record was hard-deleted, soft-deleted, filtered by authorization, queried from a lagging replica, served from a negative cache entry, queried from an out-of-sync index, or resulted from a timeout misinterpreted as "does not exist."

Distinguish verification layers:

| Layer | What must be proven |
| --- | --- |
| **API visibility** | Users are no longer served validly deleted data. |
| **Source state** | The source of truth records the proper deletion state and version. |
| **Replica convergence** | Replicas/regions within committed scope have synced deletion state. |
| **Derived data** | Search, caches, feeds, and read models stop serving stale copies. |
| **Recovery safety** | Restores/reindexes/replays cannot recreate prohibited records. |
| **Physical retention** | Data in logs, backups, and storage is purged per approved schedules. |

These layers **do not necessarily finish simultaneously**. A system may hide data from APIs immediately while keeping backups inside a recovery retention window; state that clearly per policy. Never promise "completely deleted from every copy" without evidence and product capability backing it.

## 4. Classifying causes of accidental deletion

| Cause | Example | Evidence to collect |
| --- | --- | --- |
| Wrong DELETE predicate | Missing tenant filter | Query, actor, key list, transaction ID |
| Buggy cleanup job | Deletes all rows instead of expired rows | Job version, checkpoints, window, logs |
| Wrong TTL | Sets 1-hour TTL instead of 1-year | `expiresAt`, config, expired keys |
| Buggy schema migration | Drops fields or corrupts keys | Migration version, pre-migration snapshot |
| Bad partial update | Overwrites with null instead of omitting field | Payload, driver serialization, prior record |
| Cascading relationship delete | Deleting graph node drops edges | Node and edge list, cascade scope |
| Restored to wrong environment | Loads staging dataset into production | Permission audit, endpoints, backup ID |
| Replica conflict | Stale copy beats deletion marker | Regions/nodes, consistency, timeline, versions |
| Buggy consumer | Deletes source then recreates from old event | Event IDs, offsets, versions, consumer logs |

A dataset vanishing within the same time window does not mean every `DELETE` was erroneous. **Never restore purely by time window** when valid deletions may be interleaved.

## 5. Defining the recovery contract before picking tools

An incident recovery has three independent goals:

1. **Recover mistakenly lost data** with accurate contents, ownership, and links.
2. **Preserve valid mutations that occurred after the backup point.**
3. **Never resurrect data that was validly deleted.**

Two familiar metrics:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, typically expressed in time.
- **RTO (Recovery Time Objective):** maximum time to reach the defined recovered service state.

Add correctness invariants: **no overwriting newer versions**, **no restoring prohibited entities**, **no duplicate payments/orders**, **no reappearance in search or caches after reindex**, and **full historical auditability**.

Hypothetical incident contract example:

~~~yaml
incident:
  type: ACCIDENTAL_DELETE
  affectedTenant: T1
  affectedEntities:
    - C-42
  desiredRecoveryPoint: "Before erroneous delete"
recovery:
  rtoMinutes: 60
  rpoMinutes: 5
  restoreInto: "Isolated environment"
  mergeMode: "Conditional, version-aware"
  deletionAuthority: "Approved deletion ledger"
acceptance:
  missingApprovedRecoveredEntities: 0
  restoredLegitimatelyDeletedEntities: 0
  overwrittenNewerVersions: 0
  duplicatedBusinessSideEffects: 0
~~~

Numbers here only illustrate requirement phrasing; they are not SLAs from MongoDB, DynamoDB, Cassandra, or any specific product.

## 6. Preparing before an incident: backups and data maps

To recover a record prior to deletion, the system must still possess **backups, PITR, transaction logs, audit history, or an authorized historical source**. You cannot conjure a value out of thin air once all valid copies are gone.

Minimal entity profile:

~~~yaml
entity: Customer
primaryKey: [tenantId, customerId]
sourceOfTruth: "Customer primary store"
dependentViews:
  - customer_by_email
  - customer_search
  - profile_cache
  - daily_analytics
backup:
  type: "Product-supported snapshot or PITR"
  retention: "Approved recovery window"
deletion:
  authority: "Versioned deletion intent ledger"
  propagation: "CDC/events to derived views"
recovery:
  owner: "Authorized operations team"
  mode: "Isolated restore and selective merge"
~~~

### Test backups, don't just turn them on

Verify these questions:

- Which exact tables/collections, indexes, and metadata does the backup cover?
- Can you recover one record, or must you restore an entire table into a new resource?
- Are logs sufficient to hit the desired PITR timestamp?
- Is the retention window longer than typical error-detection latency?
- Do snapshots across multiple partitions/shards share one consistent logical time?
- Are schemas, encryption keys, version info, and restore permissions preserved?
- Have full restore tests run on realistic protected datasets?
- On restore, what protocol handles the deletion ledger and post-backup changes?

**Replication is not backup.** An erroneous `DELETE` replicates rapidly to every replica; replicas keep serving when nodes fail, yet do not preserve history to rewind past an error.

## 7. Runbook upon detecting accidental deletion

### Step 1 — Halt the faulty source

Disable the buggy job or block the erroneous write path per governance procedures, favoring reversible controls. Never start restoring while the broken program is still actively deleting data.

Do not reflexively purge tombstones, shut down replicas, or alter grace periods; those actions can destroy evidence and heighten resurrection risk.

### Step 2 — Freeze investigation context

Record:

~~~text
incidentId:
detectedAt:
suspectedStart / suspectedEnd:
affectedTenant:
knownEntityIds / keyRanges:
actor / jobVersion:
deletionOperationId:
sourceCluster / regions:
availableBackupIds:
lastKnownGoodVersion:
~~~

Gather audit logs, event offsets, and transaction IDs where available. Cross-machine timestamps can skew, so prefer authoritative log positions, versions, or sequences for ordering.

### Step 3 — Separate erroneous deletes from valid deletes

Cross-check audit logs, user requests, batch IDs, operator permissions, and **deletion intent**. A backup containing a record does not mean that record is still permitted to exist.

### Step 4 — Protect current state

Where feasible, take a current snapshot/backup for comparison and rollback in case recovery errs. Never overwrite the live source without a plan to preserve valid post-backup updates.

### Step 5 — Restore into an isolated environment

Restore the backup/PITR into a cluster, database, collection, or table **separate from production**, with restricted permissions and network access. Keep side-effect consumers, payment jobs, and email jobs disabled in this environment.

### Step 6 — Selectively filter and merge under control

Build a manifest listing `entityId`, version, backup source, current live state, delete intent, and restore decision. Write back only approved records using conditional guards so newer data is never overwritten.

### Step 7 — Rebuild read models properly

Update search/caches/feeds from the reconciled source while preserving versions/tombstones so stale events are rejected.

### Step 8 — Reconcile and monitor

Verify source, replicas, indexes, caches, event replays, failovers, and backup restore tests. Mark complete only after all critical paths pass acceptance criteria.

## 8. Why not restore an entire snapshot straight into production?

Suppose a 10:00 snapshot holds:

~~~text
C-42 ACTIVE v5
C-99 ACTIVE v8
C-50 ACTIVE v3
~~~

Production at 10:30:

~~~text
C-42 accidentally deleted at 10:05.
C-99 validly deleted at v9 at 10:10.
C-50 updated to v4 at 10:15.
~~~

Restoring the whole snapshot brings back `C-42`, yet resurrects `C-99` and regresses `C-50` from `v4` back to `v3`.

A better selective workflow:

~~~text
Backup restore (isolated)
    |
    v
Candidate records
    |
    +--> Valid deletion intent exists?
    |        -> do not restore
    |
    +--> Production already has newer generation/version?
    |        -> do not overwrite; reconcile
    |
    +--> Approved for recovery?
             -> create new RESTORE operation
             -> conditional merge
~~~

**Selective recovery** is not blindly `PUT`ting old values back. It is an approved business state transition carrying a **recovery operation ID (`recoveryId`)** and an authoritative new version/generation.

## 9. Restoring the right version and preserving newer changes

A record can change after the backup and before deletion:

~~~text
09:55 Snapshot S1: C-42 v10, old email.
10:02 C-42 changes email, becomes v11.
10:06 Buggy job deletes C-42.
10:20 Recovery begins.
~~~

Restoring `v10` brings back the profile while **losing the new email**. If PITR/change logs hold `v11`, treat `v11` as the truer recovery target. If only `v10` exists with no other source, report incomplete recoverability accurately—never report `SUCCESS` as if `v11` were recovered.

### Merge rules

- **Never overwrite a newer version** with an older backup payload.
- **Never use raw client clocks** as authoritative ordering when clock skew exists.
- **Never reuse an old version/generation** in a `RESTORE` such that consumers discard it as a stale event.
- **Never ignore valid deletions newer than the snapshot.**
- **Never reuse the same ID across two lifecycles** if business rules distinguish an old account from a newly registered one.

Example recovery event:

~~~json
{
  "eventId": "REC-E-1200",
  "operation": "RESTORE",
  "tenantId": "T1",
  "entityId": "C-42",
  "generation": 4,
  "version": 16,
  "sourceBackup": "S1",
  "recoveryId": "INC-214"
}
~~~

Versions/generations must be allocated within proper synchronization boundaries. Simply adding `1` to an old backup version without checking the current source can still collide.

## 10. Soft delete as a bounded safety net

Soft delete keeps the record at the source marked as deleted:

~~~json
{
  "tenantId": "T1",
  "customerId": "C-42",
  "state": "DELETED",
  "deletedAt": "2026-11-14T10:05:00Z",
  "deletedBy": "cleanup-job-17",
  "deleteReason": "RETENTION",
  "version": 14
}
~~~

Pros:

- Enables auditing who deleted it, when, and under which policy.
- Enables recovering accidental deletes while payload retention permits.
- Signals consumers that the record is deleted to reject stale event upserts.
- Separates **halting data serving** from **physical purge timing**.

Cons:

- Payloads persist; fails strict erasure rules for sensitive data.
- Every API must enforce visibility and authorization filters.
- Search/caches/indexes may lag behind.
- Unconditional `UPDATE`s can accidentally flip state back to `ACTIVE`.
- Purging payloads can erase anti-resurrection markers unless designed separately.

### Suggested state machine

~~~text
ACTIVE
  |
  | deletion approved
  v
DELETE_REQUESTED
  |
  | block serving + emit event
  v
DELETED
  |
  | retention elapsed, purge conditions met
  v
PURGED

RESTORE:
  occurs only when policy permits, with approval,
  using a new version/generation.
~~~

Never allow an ordinary update endpoint to arbitrarily set `state=ACTIVE` from `DELETED`. Restoration requires dedicated privileges and auditing.

## 11. Tombstones in Cassandra and resurrection risk

Apache Cassandra uses **tombstones** to represent deletions under distributed storage semantics. Offline replicas may have missed the delete; tombstones must survive long enough for repair/sync to deliver deletion markers to those replicas before tombstones are purged.

A dangerous scenario:

~~~text
Replica A: K = old-value
Replica B: K = old-value
Replica C: K = old-value, then goes offline

T1: DELETE K recorded on A/B as a tombstone.
T2: C remains offline holding old data.
T3: Tombstone on A/B is purged after grace/compaction
    while C never received the delete.
T4: C returns and participates in sync/repair.
T5: Old value on C can replicate back out.
~~~

This is **deleted data resurrecting from a stale replica**. Real compaction mechanics and safety conditions are more involved than this sketch, yet the operational rule is clear: **never let a replica holding stale data rejoin after the cluster has discarded the corresponding deletion evidence**.

### Concepts to understand

| Concept | Impact on deletion and recovery |
| --- | --- |
| **gc_grace_seconds** | Grace window governing when tombstones become purge-eligible; never lower arbitrarily just to save disk. |
| **Anti-entropy repair** | Synchronizes data and deletion markers across replicas per engine scope. |
| **Compaction** | Processes SSTables, expired data, and eligible tombstones. |
| **TTL expiration** | Produces tombstones/expired cells with their own lifecycle. |
| **Consistency level** | Governs read/write acknowledgments; never replaces repair schedules. |
| **Hinted handoff** | Helps temporarily offline replicas catch up, yet is neither an infinite backup nor a replacement for repair. |

### Operational practices

1. Monitor node offline durations, repair schedules, and grace configs.
2. Never change `gc_grace_seconds` without assessing lost-delete risks.
3. Run repairs per recommendations for your exact version, topology, and workload.
4. When a node stays offline too long, evaluate **rebuilding from healthy sources** rather than casually rejoining the stale node.
5. Test TTLs, range deletes, and heavy-tombstone scenarios.
6. After restores or failovers, verify zero deleted records reappeared.

**Cassandra tombstones protect within replication/repair boundaries**; they do not stop an app from importing an old CSV or a consumer from upserting a stale event. Business-level controls remain essential.

## 12. Cassandra/ScyllaDB snapshots are not automatic PITR

In Apache Cassandra, SSTable snapshots and version-specific backup/restore workflows can recover pre-incident data. Common admin command example:

~~~bash
nodetool snapshot -t before-recovery
~~~

Commands must be adapted to your version, keyspaces/tables, and runbooks. An SSTable snapshot **does not automatically provide a cluster-wide consistent PITR point across all business entities**.

When recovering from accidental deletion:

- Pinpoint the exact keyspaces/tables and snapshot holding the records.
- Preserve schemas, topology, and version metadata needed for restore.
- Restore into a separate cluster before extracting records.
- Evaluate incremental backups/commit logs if a timestamp closer to the delete is needed; **never assume every Cassandra cluster has arbitrary PITR**.
- Avoid copying old SSTables straight into production alongside newer tombstones and writes.
- Check the deletion ledger post-snapshot.
- Rebuild secondary read tables, compare versions, and check stale replicas.

ScyllaDB provides its own version-specific backup/snapshot/repair tools; never apply a Cassandra runbook verbatim without verification.

## 13. MongoDB: accidental deletes, soft deletes, and document recovery

MongoDB supports `DELETE`/`UPDATE` on documents per product semantics:

~~~javascript
db.customers.deleteOne({
  tenantId: "T1",
  customerId: "C-42"
});
~~~

For a recovery buffer, use conditional soft deletes:

~~~javascript
db.customers.updateOne(
  {
    tenantId: "T1",
    customerId: "C-42",
    state: "ACTIVE",
    version: 14
  },
  {
    $set: {
      state: "DELETED",
      deletedAt: new Date(),
      deleteReason: "USER_REQUEST"
    },
    $inc: { version: 1 }
  }
);
~~~

This guards **a single document** against stale-version transitions. It does not delete the document from search indexes, form a multi-collection transaction, or replace purge policies.

### Questions to resolve before restoring

- Which backups/PITR exist and how long are they retained?
- Do pre-`DELETE` snapshots and logs exist to recover pre-deletion state?
- Is this a Replica Set or Sharded Cluster, and over what scope is the recovery point consistent?
- Do change streams/oplogs retain enough history or resume tokens?
- Were pre-images enabled and retained long enough if pre-change payloads are needed?
- Does the document already have a newer version from another request or recreation under another ID?
- Will restore require rebuilding unique/secondary indexes or linked entities?
- Did valid deletion intents occur after the backup timestamp?

Never treat the **oplog/change stream** as an infinite history store. Pre-image availability and retention windows depend on configuration and deployment tier.

### Recovering a document via conditional operations

~~~text
Isolated DB restore -> locate candidate C-42.
Verify approved recoveryId.
Check deletion intents and current production version.
If allowed, write RESTORE with new version/generation
via appropriate transaction/conditional update.
Emit recovery event to read models.
Reconcile source, indexes, caches, and permissions.
~~~

Never overwrite the entire document if only one field was lost while other fields were updated by the user post-snapshot.

## 14. DynamoDB: PITR, TTL, and item-merge paths

In DynamoDB, **Point-in-Time Recovery** can be enabled per table to restore within the service's supported window. Standard PITR **creates a new table**, never automatically writing individual items back into the production table. Therefore, recovering a single customer still requires filtering, reconciliation, and conditional writes.

Example item:

~~~text
PK = TENANT#T1
SK = CUSTOMER#C-42
state = ACTIVE
version = 14
~~~

Recovery logic must never be an unconditional `PutItem`. Verify:

~~~text
approvedRecoveryId
entityId + generation
currentVersion
active deletion intent
candidateVersion from backup
~~~

If those checks span multiple items, use **`TransactWriteItems`** or an arbitration protocol within supported transaction bounds. Reading a ledger on the client and writing the source afterward **is not automatically atomic**.

### DynamoDB TTL

TTL automatically deletes expired items in the background. Once an item passes `expiresAt`:

- It can remain present/readable briefly until the TTL delete executes.
- Applications must enforce time validity themselves when strict deadline expiry is required.
- Restoring an older timestamp can bring back items that expired afterward.
- Review TTL, Streams, replication, and per-Region/deployment policies in current docs.

When misconfigured TTL deletes needed data, **fix the TTL configuration before restoring**; otherwise, restored records can immediately expire again.

## 15. Redis: caches and persistence cannot replace deletion authority

Redis provides persistence mechanisms such as RDB and AOF per config, plus replication and failover. Example:

~~~redis
SET profile:T1:C-42 "payload"
DEL profile:T1:C-42
UNLINK profile:T1:C-99
~~~

**`DEL`** removes the key per Redis semantics; **`UNLINK`** unlinks the key from the keyspace and reclaims memory asynchronously. Neither erases data from historical RDB/AOF files or past backups.

When Redis serves as a cache:

- Prefer invalidating/rebuilding from a reconciled source instead of restoring old cache snapshots.
- Never allow caches to write stale entries back into the primary source.
- Negative cache entries for `NOT_FOUND` must be invalidated when a valid `RESTORE` occurs.
- Ensure TTLs never resurrect revoked sessions or profiles.
- If cache keys rebuild from events, consumers must check versions and deletion intents.

When Redis holds critical primary state, establish explicit persistence, backups, RPOs, and recovery sequences. Never assume replicas hold full history or that old RDB files are safe to load straight into production.

## 16. Search indexes and read models post-incident

One customer can appear across many stores:

~~~text
customers                  — primary source
customers_by_email         — secondary lookup
customer_search            — search index
customer_orders_feed       — list view
profile_cache              — Redis
customer_analytics         — reporting
~~~

Restoring the source document alone fails if secondary read paths still return `NOT_FOUND` or stale info. Conversely, on valid deletions, deleting only at the source fails while search still matches by email.

Establish a **deletion propagation contract**:

| System | Valid delete | Approved RESTORE |
| --- | --- | --- |
| **Source** | Mark/delete by version and policy | Authoritative state transition, new version |
| **Replica** | Sync markers/deletes | Per published version/consistency guarantees |
| **Cache** | Evict and block stale refills | Invalidate negative cache, load fresh source |
| **Search** | Delete/upsert versioned tombstone | Reindex from approved source |
| **Read model** | Remove entry by query key | Recreate cleanly without duplicates |
| **Analytics** | Apply deletion and retention policies | Rebuild only authorized slices |
| **Event consumer** | Reject stale CREATE/UPDATE | Accept valid RESTORE with new version/generation |

**Reindexing from old sources** is a mandatory test whenever an index can rebuild from snapshots or event logs predating `DELETE`.

## 17. Deletion ledger: a barrier against stale data

Once source records are hard-deleted or purged, no document remains to prove they were ever deleted. A **deletion intent ledger** keeps minimal metadata to block reintroducing old copies:

~~~json
{
  "tenantId": "T1",
  "entityId": "C-99",
  "generation": 3,
  "deletionId": "DEL-9001",
  "deleteVersion": 18,
  "deletedAt": "2026-11-14T10:10:00Z",
  "reasonCode": "APPROVED_DELETION",
  "state": "ACTIVE_DELETION"
}
~~~

A consumer can enforce:

~~~text
On CREATE/UPDATE/import:
    determine entityId and generation.
    read authoritative marker.
    if incomingVersion <= deleteVersion
       and marker is active:
        ignore or reject.

On RESTORE:
    require recovery approval and a new operation.
    execute only with arbitrated version/generation.
~~~

### Crucial: read-then-write still races

If a consumer reads the ledger from Database A and writes a record to Database B, a fresh `DELETE` can arrive in between. Therefore **checking a ledger once before writing is insufficient** under contention. You need:

- An authority arbitrating versions/deletions via conditional writes or transactions.
- A protocol ensuring all writers obey the same version fence.
- Or intermediate states plus repair and reconciliation meeting the chosen consistency contract.

A deletion ledger **is not magic** creating cross-service atomic transactions. It supplies authoritative evidence allowing the system to reject stale events and reconcile resurrected records.

### How long should markers be retained?

Retention must consider:

- The oldest backup still permitted for restore.
- CDC/event log retention and replay windows.
- How long offline devices may submit stale mutations.
- Whether IDs/generations can ever be reused.
- Retention rules, sensitive-data erasure obligations, and any legal holds.
- Uncontrolled historical data imports.

Retain **minimal metadata** instead of deleted payloads; yet metadata and hashes still require privacy review. Never assume keeping markers forever is automatically compliant.

## 18. Versioning and event ordering in asynchronous pipelines

Example:

~~~text
v10 CREATE C-99
v12 UPDATE C-99
v18 DELETE C-99

Consumer receives:
    v10 -> v12 -> v18 -> v12 (replayed)
~~~

If `UPDATE` events run unconditional upserts, the trailing `v12` **recreates `C-99`**. Persist the last applied version:

~~~text
projectionState:
    entityId = C-99
    generation = 3
    lastAppliedVersion = 18
    deleted = true

Receiving v12:
    ignore because 12 <= 18

Receiving RESTORE v19:
    accept only with valid recovery authorization.
~~~

Key considerations:

- **Per-entity versions** are not one global timestamp.
- Never use skewed client timestamps to decide event winners without an ordering protocol.
- If events carry **deltas** rather than full state, skipping a version loses data; detect gaps and replay or read the source.
- Versions must advance per source protocol, even across hard deletes and recreations.
- When IDs are reused, use **generations/incarnations** so old account events never attach to new accounts.
- Replaying `CREATE`/`UPDATE` must never refire side effects like payments or emails during read-model rebuilds.

## 19. Soft delete, hard delete, and policy-mandated erasure

Recovery goals and erasure goals sometimes appear in tension:

- Long soft deletes ease fixing mistakes.
- Early hard deletes minimize payload exposure time.
- Long backup retention recovers late-discovered bugs.
- Older backups still contain validly deleted data.

No single duration fits all cases. Set policies per **data category**, sensitivity, business value, recovery needs, and active retention rules.

### A layered lifecycle model

~~~text
ACTIVE
  |
  v
DELETE_REQUESTED
  |
  | block serving, record intent, emit event
  v
DELETED
  |
  | purge per policy
  v
PURGED
~~~

**`RESTORE`** is a separate approved state transition, permitted only when policy allows. Once data has been purged under a valid request, **never use an old backup to arbitrarily restore the payload**.

When legal obligations govern deletion or retention, follow organizational policy and authorized counsel. This lesson does not substitute for determining specific legal or contractual duties.

## 20. Recovery permissions and auditing

A restore operation carries impact comparable to writing sensitive data straight into production. Track:

~~~json
{
  "recoveryId": "REC-2026-001",
  "incidentId": "INC-214",
  "tenantId": "T1",
  "entityId": "C-42",
  "sourceBackupId": "S1",
  "expectedCurrentVersion": 15,
  "approvedBy": "authorized-operator",
  "reason": "Accidental deletion verified"
}
~~~

Mandatory controls:

1. Who may request and approve recoveries?
2. Is independent approval required for sensitive data?
3. Which exact entities are approved for restoration?
4. Are deletion intents and current versions rechecked right before commit?
5. Is `recoveryId` idempotent if operators click twice or clients retry?
6. Who owns verifying secondary data and downstream side effects?
7. Do audit logs record the backup, timestamps, actors, and per-step outcomes?
8. Is data access isolated inside the restore environment?

Never allow ordinary APIs to flip `DELETED` back to `ACTIVE` simply by submitting an update body.

## 21. Related data: recovering the parent is not enough

A customer may own:

~~~text
Customer
   +-- Preferences
   +-- Addresses
   +-- Orders
   +-- Payment references
   +-- Support tickets
   +-- Search/read models
~~~

If a customer was accidentally deleted alongside some child documents, restoring only the parent leaves **broken references**. Yet restoring all child records blindly can resurrect items validly deleted earlier.

| Data type | Rule to evaluate |
| --- | --- |
| **Owned children** | Lost in the same accidental delete, or governed by separate lifecycles? |
| **Shared references** | Does the target entity still exist and permit relinking? |
| **Immutable ledger** | Keep originals/audits; never replay financial effects. |
| **Read models** | Can they rebuild from the reconciled source? |
| **Caches** | Can they be invalidated and reloaded rather than restored? |
| **External side effects** | Could emails, payments, or webhooks refire? |

Distinguish **`RESTORED_FOR_RECOVERY`** events from **`ORDER_CREATED`** or **`PAYMENT_CAPTURED`** so consumers never double-charge cards or resend emails while rebuilding read views.

## 22. Verifying non-resurrection requires manifests

Before running a restore, build two lists:

~~~text
approvedRecoveryManifest:
    entityId, tenantId, generation,
    approvedVersion, backupSource, recoveryId

protectedDeletionManifest:
    entityId, tenantId, generation,
    deleteVersion, deletionId, reasonCode
~~~

Post-recovery checks:

- Every entity in the recovery manifest reached its approved outcome.
- Zero entities in the protected deletion manifest reappeared in a servable state.
- Zero newer valid versions were overwritten.
- Zero business side effects executed twice.
- Read models and indexes match source state.
- Any entities lacking sufficient backup data are marked **`PARTIAL/UNRECOVERABLE`**, never silently skipped.

A matching `COUNT` **is insufficient**: losing `C-42` while resurrecting `C-99` leaves the total unchanged. Reconcile **exact IDs, versions, and per-entity states**.

## 23. Post-recovery verification layers

| Layer | How to verify | Risk if skipped |
| --- | --- | --- |
| **Source of truth** | Key, state, and version lookup | Wrong data right at the source. |
| **Replicas** | Read under defined consistency/Region | Stale node serves deleted records. |
| **Cache** | Check old keys and negative cache | Serves stale profiles or hides restored ones. |
| **Secondary indexes** | Query by email, phone, status, ID | Stale entries remain. |
| **Search** | Query multiple attributes post-refresh/reindex | Rebuilds resurrect deleted data. |
| **Read models** | Per-tenant/customer lists | Secondary rows left stale or missing. |
| **CDC consumers** | Intentionally replay old events | Stale `UPDATE` upserts deleted data. |
| **Backups** | Test restoring old backup per runbook | Deletion intents ignored. |
| **Analytics/exports** | Reconcile against retention policies | Deleted data leaks through side paths. |
| **Offline clients** | Sync stale local copies | Invalid generations written back. |

Verify across **multiple points in time**: right after deletion commit, after downstream catch-up, after cache TTL/refresh, after failover/repair, after rebuild/replay, and during scheduled restore drills.

## 24. Anti-resurrection test: offline replica

Illustrative scenario in a safe test environment:

~~~text
1. Create key K version 1; confirm replicas hold the record.
2. Take one replica offline per approved fault scenario.
3. Delete K on the active cluster.
4. Wait through a simulated downtime and repair window.
5. Bring the replica back per product procedure.
6. Run required repairs/rebuilds.
7. Read K across supported paths.
8. K must remain deleted per contract.
~~~

For Cassandra, pay close attention to **`gc_grace_seconds`**, compaction, and repair. Never run data-loss fault experiments on live production outside approved fault-injection plans.

## 25. Anti-resurrection test: old backup

~~~text
1. Create A and B.
2. Take backup S holding both.
3. Validly delete A; persist deletion intent.
4. Accidentally delete B.
5. Restore S into isolation.
6. Select B for recovery; keep A on the blocklist.
7. Merge with a new version and recoveryId.
8. Reindex/replay and verify A never reappears.
~~~

Tests should compare both **data payloads and audit logs**, not merely API row counts.

## 26. Anti-resurrection test: out-of-order events

~~~text
E1: CREATE X v1
E2: UPDATE X v2
E3: DELETE X v3

Arrival order:
    E1 -> E2 -> E3 -> E2

Expected:
    X stays DELETED v3.
    Consumer does not upsert from v2.
    Cache and search do not contain X.
~~~

Extend the test for two concurrent consumers, duplicate events after timeouts, and a `v4` event carrying the same `entityId` under a different generation.

## 27. Anti-resurrection test: TTL and cache

~~~text
1. Create item Y with valid expiresAt.
2. Let Y expire.
3. Restore from a backup predating expiresAt.
4. Verify APIs refuse to serve expired Y.
5. Verify TTL/cleanup sweeps Y per policy.
6. Verify cache and search do not retain Y after catch-up.
~~~

With DynamoDB TTL or background sweepers, items can linger past `expiresAt`; applications must enforce expiration whenever business logic demands exact cutoffs.

## 28. Anti-resurrection test: reindex and offline clients

Two commonly overlooked tests:

**Reindex from old data:**

~~~text
Source: X is DELETED v8.
Backfill snapshot: X is ACTIVE v5.
Index job receives X v5.

Expected:
    ledger/version fence blocks X v5.
    search omits X after reindex.
~~~

**Client syncing after long offline period:**

~~~text
Mobile holds X ACTIVE v2.
Server deletes X v5.
Mobile reconnects, sends UPDATE X v3.

Expected:
    server rejects stale generation/version.
    X does not resurrect from device cache.
~~~

If re-registering an account with the same ID/email is allowed, separate the **new entity** from the **old entity** via generation/incarnation per system policy.

## 29. End-to-end scenario: recovering a profile while keeping valid deletes

A commerce platform has:

~~~text
customers             — source
customers_by_email    — secondary read table
customer_search       — search index
profile_cache         — Redis
customer_changes      — event stream
deletion_intents      — ledger
backups               — snapshots and logs
~~~

Timeline:

~~~text
09:55 Snapshot S-0955: C-42 v10, C-99 v20.
10:02 C-42 changes phone number, v11.
10:04 C-99 validly deleted, delete v21.
10:06 Buggy cleanup job deletes C-42.
10:08 Incident detected.
10:12 Search consumer replays UPDATE C-99 v19.
~~~

### Analysis

**C-42** is a recovery candidate, yet the snapshot holds `v10` while the latest valid pre-`DELETE` version was `v11`. If logs/PITR retain `v11`, restore `v11`; if not, document the data-loss window accurately.

**C-99** must not be restored due to deletion intent `v21`. The replayed `UPDATE v19` must also be blocked despite arriving after deletion.

### Procedure

1. Halt the cleanup job and preserve logs.
2. Restore `S-0955` into isolation; check logs/PITR for `C-42 v11`.
3. Cross-check `deletion_intents`; mark `C-99` as `PROTECTED_DELETE`.
4. Build a recovery manifest for `C-42` with approval.
5. Conditionally merge using a new version/generation without overwriting unrelated snapshot rows.
6. Emit a `RESTORED` event updating only needed read models.
7. Invalidate `C-42`'s Redis negative cache if storing `NOT_FOUND`.
8. Verify `C-99` across source, search, cache, feeds, and the `v19` replay.
9. Verify `C-42`'s relationships, orders, and permissions.
10. Store outcome evidence, residual discrepancies, and follow-up actions.

Never replay business events like **`payment captured`** or **`send welcome email`** merely while rebuilding search or read models.

## 30. Evaluating via reconciliation, not just COUNT

Post-merge checks:

- **Membership:** approved recovery keys exist; protected deleted keys stay absent.
- **Version/generation:** zero stale copies overwrote newer states.
- **Field-level data:** restored fields match approved sources.
- **References:** zero orphans or links to obsolete incarnations.
- **Business state:** zero re-executed orders, payments, or reservations.
- **Read models:** indexes/search/caches align with source and deletion ledger.
- **Replicas:** across repairs/failovers, deleted records never reappear.
- **Recovery audit:** complete `incidentId`, `backupId`, actor, versions, and outcomes recorded.

Checksums/hashes help spot diffs only after canonicalizing data against the exact same snapshot/watermark. Aggregate checksums never replace verifying every entity that must stay deleted. Moreover, identifier hashes can carry privacy risks and should not be dumped carelessly into public logs.

## 31. Operational metrics and SLOs

Useful metrics:

~~~text
accidental_delete_detected_total
approved_restore_total
recovery_conflicts_total
recovery_missing_entities
newer_versions_overwritten
deletion_propagation_lag_seconds
resurrected_deleted_entities_total
stale_event_replays_rejected_total
cdc_oldest_unprocessed_event_age_seconds
search_deletion_backlog
replica_repair_health
backup_restore_success_total
reconciliation_mismatch_entities
~~~

**Illustrative** acceptance matrix:

| Code | Condition | Verification |
| --- | --- | --- |
| AC-01 | Zero missing entities from approved recovery set | Reconcile recovery manifest. |
| AC-02 | Zero validly deleted entities resurrected | Check deletion manifest across all read paths. |
| AC-03 | Zero newer versions overwritten | Compare version/generation pre- and post-merge. |
| AC-04 | Stale events never upsert after DELETE | Replay `v1`/`v2`/`DELETE`/`v2`. |
| AC-05 | Rejoining offline replicas never restore deleted rows | Offline-node/repair drills. |
| AC-06 | Zero re-triggered financial/email side effects | Inspect `operationId` and side-effect audits. |
| AC-07 | Search/cache meet freshness SLO | Measure propagation lag and post-catch-up queries. |
| AC-08 | Recovery meets approved RTO/RPO | Drills on representative backups and datasets. |
| AC-09 | Restore tests respect deletion intents | Restore pre-delete snapshot and merge. |
| AC-10 | Rollback/remediation evidence exists if merge fails | Audit runbooks and logs. |

When valid deletion mandates **zero reappearance**, a resurrection defect cannot be offset by fast p95 latency or a 99.9% pass rate. It is a **correctness and policy-compliance gate**, not merely a performance metric.

## 32. Tradeoffs between retention and recoverability

| Choice | Benefit | Cost / risk |
| --- | --- | --- |
| Long backup retention | Recovers late-discovered errors | Keeps more copies holding deleted data; requires restore filtering. |
| Recent-window PITR | Recovers version right before error | Needs service/log support and bounded windows. |
| Soft delete | Easy undo while payload remains | Data persists; requires access guards and purge policies. |
| Early hard delete | Minimizes payload exposure window | Harder to rescue mistakes once authorized copies vanish. |
| Long enough tombstones | Lowers stale-replica resurrection risk | Consumes disk/compaction; requires repairs. |
| Deletion ledger | Blocks old restores/replays | Needs retention, version authority, and metadata protection. |
| Rebuild read models | Reconstructs cleanly from reconciled source | Takes time and increases source read load. |

No single "best default" retention fits every entity. Tailor data classes, deletion/preservation policies, backup windows, operational load, and recovery targets to your product context.

## 33. Common mistakes

**"Having the latest snapshot guarantees a safe restore."** Snapshots can predate valid deletions and newer updates. You need selective versioned merges.

**"A replica still holds the old record, so just rejoin it."** That can bypass deletion markers and spread validly deleted data.

**"Deleting at the primary is enough."** Caches, search, replicas, data lakes, and offline devices may still hold old copies.

**"Once TTL expires, data vanishes from all storage."** Logical expiration and physical reclamation rarely happen together.

**"Purge tombstones as soon as possible."** Purging too early lets stale replicas resurrect data.

**"Source was deleted, so reindexing can't recreate it."** Reindexing from an older snapshot can bring it straight back.

**"Just upsert UPDATE events; eventual consistency fixes it."** Stale events arriving after `DELETE` resurrect records without version fences.

**"Only compare row counts before and after."** The right set could be swapped for the wrong set of equal size.

**"Recovering a profile requires replaying all historical events."** Replaying blindly can refire payments, emails, and side effects.

**"Just clear `deletedAt` to restore."** Restoration requires approval, deletion-intent checks, and versioning.

**"One `GET NOT_FOUND` proves permanent non-resurrection."** You haven't tested failovers, replays, restores, and reindexes.

**"Keeping backups forever is always better."** Weigh retention costs, security exposure, and policy erasure duties.

## 34. Practice lab: separating recovered data from data that must stay deleted

A membership system has:

~~~text
members                — source
members_by_email       — read model
member_search          — index
member_cache           — Redis
member_changes         — event stream
deletion_intents       — deletion ledger
daily_backups          — snapshots + supporting logs
~~~

Timeline:

~~~text
09:00 Snapshot S1:
    M-10 ACTIVE v4
    M-20 ACTIVE v7
    M-30 ACTIVE v2

09:15 M-10 changes email, version 5.
09:20 M-20 validly deleted, version 8.
09:30 Buggy cleanup job deletes M-10 and M-30.
09:40 Job halted.
10:00 Search consumer replays UPDATE M-20 version 6.
~~~

### Tasks

1. Identify the set allowed to restore and the set that must stay deleted.
2. Explain why restoring `S1` wholesale into production fails.
3. Determine how to recover **`M-10 v5`** rather than only `v4` from the snapshot.
4. Design the recovery manifest, deletion manifest, and idempotency key.
5. Define the rule blocking `UPDATE M-20 v6` after `DELETE v8`.
6. Decide which read models/indexes should rebuild from the source.
7. Describe how to invalidate `M-10`'s negative cache.
8. Propose an offline-replica rejoin test.
9. Address the case where logs are insufficient to recover post-snapshot changes.
10. Write acceptance criteria ensuring `M-20` never appears in results post-reindex/replay.

### Guided solution

- **M-10:** recover latest `v5` if PITR/logs retain it; otherwise disclose data loss per RPO.
- **M-30:** restore `v2` from backup after confirming no newer valid deletion intent exists.
- **M-20:** remains deleted at `v8`; block all stale events such as `v6`.
- **Read models:** rebuild from the merged source and ledger; never treat old indexes as authoritative.
- **Cache:** invalidate stale keys/negative caches and reload with version.
- **Verification:** test event replays, snapshot reindexes, failover/repair, and per-ID reconciliation before closing the incident.

## 35. Consolidated decision workflow

~~~mermaid
flowchart TD
    A[Detect accidental deletion] --> B[Halt faulty source & preserve evidence]
    B --> C[Identify entities, versions, and deletion intents]
    C --> D{Suitable backup/PITR exists?}
    D -->|Yes| E[Restore into isolated environment]
    D -->|No| F[Evaluate logs/other sources, document RPO limits]
    E --> G[Reconcile valid deletes and newer writes]
    F --> G
    G --> H{Recovery permitted?}
    H -->|No| I[Keep deleted state & block stale data]
    H -->|Yes| J[Approved RESTORE with new version/generation]
    J --> K[Conditional merge]
    K --> L[Sync indexes/caches/read models]
    I --> L
    L --> M[Test replay, reindex, replicas, failover]
    M --> N[Reconcile keys, versions, permissions, payloads]
    N --> O[Close incident once acceptance passes]
~~~

Core rules:

1. **Never restore an entire backup directly over production** without analyzing post-snapshot changes.
2. **Never restore a record merely because a backup holds it**; check active deletion intents.
3. **Never let replicas, importers, caches, or consumers bypass version fences.**
4. **Never lower tombstone grace or rejoin stale replicas recklessly.**
5. **Never replay non-idempotent business side effects** while rebuilding read views.
6. **Never claim full recovery while versions or dependent records remain missing.**
7. **Never conclude deleted data won't reappear from a single `GET`.**
8. **Run periodic restore and anti-resurrection drills**, complete with audit trails and reconciliation.

## Conclusion

Recovering accidentally deleted data in NoSQL is far more than copying a record out of a backup. It is a problem of **deletion intent, version history, recovery authorization, cross-replica consistency, and asynchronous data streams**. Snapshots and PITR can retrieve lost state, yet can equally overwrite newer updates or resurrect validly deleted records. Early tombstone purges, stale replicas, delayed CDC events, reindexes, and caches are all primary resurrection vectors.

A safe workflow must **restore into an isolated environment**, reconcile **recovery manifests and deletion intents**, perform version/generation-aware conditional merges, refresh read paths, and verify resilience through **replays, failovers, repairs, reindexes, and restore drills**. Successful recovery means **restoring exactly what is permitted, preserving all valid mutations, and proving validly deleted data never reappears**.
