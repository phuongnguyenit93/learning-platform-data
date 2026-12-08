# Distinguishing Replicas from Independent Backups in Redis

A Redis deployment has one primary and two replicas. All three nodes respond to `PING`, replication lag is low, and Sentinel can fail over the primary if a machine dies. Does that mean the system already has a **backup**? **Not necessarily.** If the application accidentally runs `DEL`, `FLUSHDB`, or overwrites every session, those protocol-valid changes are typically **replicated to the replicas**. By the time the error is detected, both the primary and all replicas may have lost the data you need to recover.

**Replicas** and **independent backups** answer different questions:

- **Replica:** "When the serving node stops working, is there another node with a fairly recent state ready to keep serving?"
- **Independent backup:** "When data is deleted, mismodified, corrupted, or the whole system suffers an outage, can we retrieve a **previously saved state** from outside the current failure domain?"

A system can have three replicas and still lack a usable recovery point. Conversely, having an RDB backup in an independent repository without replicas still lets you recover data after an incident, though you will need time to rebuild the service and may accept a longer RPO. Good designs typically combine **replication for high availability** with **restore-tested backups for data recovery**, never substituting one for the other.

This lesson belongs to the **Backup and Upgrades** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Redis is used for Strings, Hashes, Sets, Sorted Sets, Streams, TTLs, transactions, caching, persistence, Sentinel, Cluster, and Java clients. Accordingly, the content places backups across the entire operational lifecycle: classifying data, setting RPO/RTO, capturing snapshots, copying off-host, protecting, restoring, and verifying before/after upgrades.

**Learning objectives**

1. Clearly distinguish **replicas, Redis persistence, snapshot files, independent backups, and disaster recovery**.
2. Understand asynchronous replication, lag/offsets, the impact of `DEL`/`EXPIRE`/`FLUSHALL`, and failover.
3. Explain **RPO**, **RTO**, consistency points, backup retention, and failure domains.
4. Design a workflow that captures **RDB on a replica** while storing the backup file **outside the replica** with completion verification.
5. Understand why arbitrarily copying live AOF files is not a consistent backup, especially with multi-part AOF.
6. Build isolated restore procedures, data tests, and safe recovery workflows for standalone, Sentinel, and Redis Cluster.
7. Analyze cost, security, version compatibility, and backup/rollback risks during Redis upgrades.
8. Write runbooks and data-protection checklists applicable to Java applications.

## 1. Five Concepts That Must Not Be Equated

| Concept | Primary goal | Key characteristic | Does not guarantee on its own |
| --- | --- | --- | --- |
| **Redis replica** | Serve traffic when primary fails; read scaling or standby | Tracks changes from primary in near real time | Reverting to data before an accidental delete/bad write |
| **RDB persistence** | Save dataset state at a point in time as a file | Can be created via `BGSAVE`, written to Redis's disk | A copy independent of the node/volume/host |
| **AOF persistence** | Log data changes to reconstruct state on restart | Depends on `appendonly` and fsync/rewrite policies | Retaining every historical version forever or blocking deletes |
| **Independent backup** | Recover data from a separately stored recovery point | Snapshot/artifact stored outside the failure domain, with retention and restore tests | Instant failover availability |
| **Disaster recovery (DR)** | Restore service after a major outage | Combines data, infrastructure, identity, config, and runbooks | Zero RPO/RTO if not designed and tested |

**A `dump.rdb` file residing solely on the primary's disk is not an independent backup strategy**, even though it is a useful snapshot for restarting Redis. If that disk or admin account is compromised, that file can be lost too.

### 1.1. Replication Is Useful, But Solves a Different Problem

```mermaid
flowchart TD
    P["Redis primary"] -->|"Replication stream"| R1["Replica 1"]
    P -->|"Replication stream"| R2["Replica 2"]
    P -.->|"BGSAVE/AOF on same node"| LOCAL["Local persistence"]
    R1 -->|"BGSAVE + verify + copy"| B["Backup artifact"]
    B --> O["Independent storage: separate permissions, retention, immutable/offsite"]
    O --> V["Isolated restore verification"]
    R2 -.->|"Can promote on primary failure"| FAIL["Availability / failover"]
```

The diagram separates **two streams**: replicating to keep a running node ready, and versioned backups to preserve historical data. Backups can be created from a primary or a replica, but **must be moved outside the shared failure domain** to satisfy independence.

## 2. RPO and RTO: Define Before Choosing Technology

**RPO — Recovery Point Objective:** the maximum acceptable data loss, usually expressed as the time window from the recovery point to when the incident occurred.

**RTO — Recovery Time Objective:** the maximum desired time to restore a service or business capability to an acceptable level after an incident.

Hypothetical example:

```text
12:00  Last valid backup
12:37  Application miswrites/deletes data
12:45  Detected and new writes blocked
13:15  Restore completed in isolated environment
13:40  Service brought back online
```

If you decide to restore from the 12:00 backup, valid changes after 12:00 **may not be in that backup**; those changes must be reconciled/replayed from another source or accepted under the business RPO. Service recovery time can include triage, decision-making, downloading the backup, restoring, validating, and shifting traffic.

### 2.1. Replica RPO Is Not Zero

Standard Redis replication is **asynchronous**. A primary can ACK a write to Java before a replica has applied that write. If the primary is lost and a lagging replica is promoted, some ACKed writes may be absent on the new primary.

`WAIT` lets a client wait for a number of replicas to acknowledge an offset, and `WAITAOF` on supported versions waits for relevant fsync checkpoints; however, they **do not turn Redis replication into a distributed commit guaranteeing zero data loss** across every failover or network partition. Nor do these commands **create an independent backup**.

### 2.2. Two Types of RPO to Distinguish

- **Failover RPO:** how many recent changes can be lost if the primary dies and a replica is promoted.
- **Backup recovery RPO:** when the latest safe backup point was captured; if restoring after a logic bug/deletion, how many valid changes are lost or need reapplication.

These two numbers can differ dramatically. A system that fails over in seconds may still take backups only once a day.

### 2.3. RTO Is More Than RDB File Load Time

Recovery also requires DNS/service discovery, ACL/TLS, Redis version, Cluster slots, Java reconnects, cache warmup, event consumers, reconciliation, and cutover. RTO measures **restored business capability**, not merely "`redis-server` returned `PONG`."

## 3. At What Level Does Redis Replication Operate?

In the basic model:

1. The replica connects to the primary and performs synchronization.
2. Either **full synchronization** occurs using a snapshot and the corresponding replication stream portion, or **partial resynchronization** if backlog/conditions allow.
3. The primary keeps streaming dataset changes via the replication stream.
4. The replica applies received changes according to Redis order/semantics.

```mermaid
sequenceDiagram
    participant J as Java service
    participant P as Primary
    participant R as Replica
    J->>P: SET inventory:sku9 20
    P-->>J: OK
    P-->>R: Replication stream carrying change
    Note over P,R: ACK to Java may arrive before replica applies change
    R->>R: Apply change
```

Do not treat the diagram as an exact packet-ordering guarantee. In practice, the primary streams updates and returns replies according to execution, network buffering, and event-loop scheduling; the core point is that **an ACK to a client does not implicitly confirm every replica has durably saved the write**.

### 3.1. A Replica Is a Continuously Mutating Copy

A replica **is not frozen** at a point in time. It is designed to follow the primary's current logical state, including modifications, deletions, and expirations/evictions propagated via replication.

This is great for failover: the standby node stays up to date. For recovering **historical data**, however, this is its biggest limitation.

### 3.2. Observing with ROLE and INFO replication

```bash
redis-cli -h redis-primary.internal -p 6379 ROLE
redis-cli -h redis-replica.internal -p 6379 ROLE
redis-cli -h redis-primary.internal -p 6379 INFO replication
redis-cli -h redis-replica.internal -p 6379 INFO replication
```

Hostnames are illustrative; in practice, use authorized endpoints, ACLs, and TLS. Useful fields typically include `role`, `connected_slaves` on the primary, `master_link_status`, `master_sync_in_progress`, and replication offsets.

### 3.3. Replication Offset Is Not Record Count

If primary and replica offsets differ by 1000, that **does not mean the replica is missing exactly 1000 keys or 1000 commands**. An offset is a byte position in the replication stream. Use it alongside link state, timestamps, and workload to track progress—not as a count of lost data records.

## 4. When DEL Happens, Replicas Can Lose the Key Too

Suppose an application accidentally deletes a critical key:

```redis
SET order:42:state PAID
DEL order:42:state
```

If both commands are accepted and replicated successfully, the replica can quickly reach the same state as the primary: **the key no longer exists**.

```mermaid
sequenceDiagram
    participant A as App / Operator
    participant P as Primary
    participant R as Replica
    participant B as Earlier backup snapshot
    Note over P,R: order:42:state = PAID
    Note over B: Snapshot preserves PAID state
    A->>P: DEL order:42:state
    P-->>A: 1
    P->>R: Replicate deletion
    R->>R: Delete key
    Note over P,R: Both current nodes no longer have the key
    Note over B: Independent backup still has old data
```

**If you try to promote a replica after a delete has replicated, you may simply switch to another machine serving an already-deleted dataset**, without recovering the key. Replicas exist to **stay synchronized**, not to retain historical versions.

### 4.1. FLUSHDB/FLUSHALL Can Also Propagate

`FLUSHDB`/`FLUSHALL` are data-wiping commands within their respective scopes, and their effects can propagate via replication. In Redis Cluster, `FLUSHALL` on one node is scoped to that node; do not assume it is a cluster-wide coordinated command. Even so, damage to that node's data and its associated replicas remains severe.

**Never run these commands as a lab exercise on a shared Redis instance.**

### 4.2. Bad Overwrites Are Harder to Spot Than Deletes

If a buggy deploy sets prices to `0` or caches tenant A under tenant B's key, replicas receive the bad updates too. `GET` and `ROLE` may continue returning normally. Versioned backups provide a **pre-error reference point** and allow selective recovery when appropriate tools are available.

## 5. Which Failures Can Replicas Not Solve?

| Incident | How does a replica help? | Why is an independent backup still needed? |
| --- | --- | --- |
| Primary process crash | Replica can be promoted to serve | Replica may lack latest writes; independent recovery point needed |
| Primary VM failure | Replica on another host/zone boosts availability | Shared storage or credential issues can still affect all nodes |
| App deletes keys by mistake | Unreliable for recovering keys once replicated | Need a pre-delete snapshot |
| Bad values overwritten | Replicas typically copy the bad values | Need historical versions and reconciliation |
| TTL expiration | Replicas also reflect expiration semantics | Old snapshot may contain pre-expiry data, though TTL needs care on restore |
| Eviction due to RAM pressure | Evicted keys may be removed from replica datasets via replication | Must have backup/source of truth if data must be kept |
| Logic corruption | Can replicate invalid data states | Need timestamped copies and integrity tests |
| Compromised credentials | All nodes accept valid but malicious commands | Backup vault needs separate identity and immutable retention |
| Shared volume/bucket deletion | Replicas in the same failure domain can be lost together | Backups must live outside the failure domain |
| Entire region outage | Same-region replicas may also be unreachable | Cross-region/cross-account backups per RTO/RPO |
| Failed upgrade | Replicas may run the same buggy version/config | Pre-upgrade recovery artifact and restore test |

### 5.1. Is "Having a Cross-Region Replica" a Backup?

Not necessarily. A cross-region replica protects availability against a single-region failure, yet **still replicates `DELETE` or bad writes**. It does not inherently provide rollback history or retention. You need backups with independent recovery points and separate delete permissions.

### 5.2. "Stopping Replication to Preserve Old Data" Is Dangerous

Detaching a replica to freeze a temporary snapshot creates **static data unmanaged as a backup**, inviting role confusion, full resyncs that wipe/overwrite datasets upon reconnection, and degraded HA. Never use `REPLICAOF NO ONE` or block replication networking as a routine backup workflow without an approved plan.

## 6. What Must an Independent Backup Be Independent Of?

A backup file is only useful if you can access it **after the incident it was designed to survive**.

Dimensions of independence to evaluate:

1. **Physical failure domain:** different disk/host, potentially different availability zone/region.
2. **Accounts and permissions:** a service able to write to Redis should not necessarily be able to delete backups.
3. **Time:** multiple timestamped versions, not a single overwritten file.
4. **Operational blast radius:** Redis deploy/automation bugs cannot auto-delete backups.
5. **Network:** the backup repository does not need to expose Redis data ports publicly.
6. **Recoverability:** documented procedure, tools, matching Redis version, and verified restore tests.
7. **Integrity:** hashes/checksums, confirmed copy completion, and proof of non-corruption.

**Putting a copy in another directory on the same disk is not independent of disk failure.** Storing in another bucket using the same identity with permission to delete all versions also fails to protect against credential compromise.

### 6.1. Minimum Definition of a Backup Artifact

A backup record needs metadata:

```text
backup_id
created_at_utc
redis_version
source_role_and_node
source_cluster_or_shard_identity
snapshot_start_and_completion
replication_offset_or_sync_state_if_available
file_names_and_sizes
checksums
encryption_and_storage_location
retention_until
restore_test_status
```

Never place passwords or ACL secrets directly into shared manifests. Node/offset info is helpful but **does not replace** restore tests and business reconciliation.

## 7. Persistence Does Not Automatically Become an Independent Backup

Redis supports two common persistence mechanisms:

- **RDB:** creates a snapshot file representing the dataset at a point in time.
- **AOF:** records dataset changes to recover state via log replay and rewrites.

These help Redis **restart** after a process/host crash within the scope of persisted data. Yet if files stay on the same application volume, destructive volume operations or data-deletion privileges still affect both Redis and its persistence files.

### 7.1. RDB Saves Point-in-Time State, Not Every Past Change

`BGSAVE` starts a background snapshot and replies once snapshot creation **has been requested/started**, not confirming the artifact is finished. Once complete, the RDB file reflects data at that Redis process's snapshot point; changes after that point are not in the snapshot.

### 7.2. AOF Is Not an Immutable Audit Log

AOF logs data to reconstruct a Redis dataset. Rewrites can represent **current state** rather than preserving every historical command. Thus, a live AOF is not automatically an arbitrary point-in-time recovery history like an independent transaction log retention store.

### 7.3. Existing Snapshots Can Still Be Corrupted or Overwritten

If `dump.rdb` sits solely on one volume:

- A new backup job run can overwrite the previous version.
- An operator deletes the wrong directory.
- The disk/volume is encrypted by ransomware or corrupted.
- The file is never integrity-checked.

That is why **off-host storage, retention, and restore drills** are required.

## 8. RDB Snapshots: A Common Method to Create a Recovery Point

A common workflow picks a primary or replica as the source, runs `BGSAVE`, waits for completion, verifies the artifact, and **copies the file to an independent repository**.

```redis
BGSAVE
LASTSAVE
```

Signals to monitor:

```bash
redis-cli INFO persistence
redis-cli LASTSAVE
```

On compatible Redis versions, inspect `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, `rdb_last_save_time`, or equivalent fields.

### 8.1. BGSAVE Is Asynchronous

`BGSAVE` returns success when the background save request is accepted, **not always when the file is written and fsynced**. Copying too early may grab an old `dump.rdb` or not the intended artifact.

Therefore, a backup job must:

1. Record start timestamp and source identity.
2. Trigger `BGSAVE` if needed and permitted.
3. Poll until the background save finishes successfully.
4. Verify timestamp/size/path belong to the new artifact.
5. Copy safely, compute checksums, and confirm destination storage.

### 8.2. RDB Has Performance Impact

Redis uses fork/copy-on-write during background snapshots in supported environments. On nodes with large datasets or high write rates, this can affect **CPU, disk I/O, RSS, and latency**. Running on a replica can offload the primary, **yet still adds load to the replica**, disk, and network, and can induce replica lag.

### 8.3. A Replica Snapshot Can Lag Behind the Primary

If a replica is lagging, an RDB on that replica represents **the state the replica has applied**, not necessarily every write the primary has ACKed at that instant.

Never take `BGSAVE` from a replica and claim "RPO = backup interval, with zero extra loss because we have replication." Account for both replication lag and the actual snapshot timestamp.

## 9. Taking RDB Backups on a Replica: When It Makes Sense and When It Doesn't

**Common benefits:**

- Offloads part of fork/snapshot I/O from the traffic-serving primary.
- Can copy files over a separate management/backup network.
- Simplifies pulling artifacts from a designated node.
- Reduces the need for backup jobs to hold broad write/admin privileges on the application primary.

**Yet risks remain:**

1. Replica is lagging or in full sync, so the snapshot lacks recent writes.
2. Replica has weak disk/I/O, causing `BGSAVE` failures or lag spikes.
3. Node gets promoted during failover or enters resync mid-run.
4. Replica shares a volume/host with the primary, lacking true independence.
5. Backup copies still live under an account an attacker can wipe.
6. Redis version/format differences require restore testing on the target version.

### 9.1. Criteria for Selecting a Replica as Backup Source

- Replica has a healthy link and lag within the recovery budget.
- Not currently undergoing full sync or abnormal failover.
- Sufficient CPU/RAM/disk headroom for snapshotting.
- Enough timestamps and metadata to identify the source accurately.
- Captured file is copied **off the node** and verified.

**A healthy replica is a good source for creating backups; the replica itself is not a backup.**

## 10. AOF: Different from RDB in Both Recovery and Backup Mechanics

In AOF-enabled Redis, changes are appended to a log governed by `appendfsync` and rewrite policies. Modern Redis can store AOF across **multiple parts** (base, incremental, and manifest), rather than a single simple append-only file.

| Component | Function |
| --- | --- |
| AOF base | Baseline dataset generated during a rewrite or initial phase |
| AOF incremental | New changes since the base |
| AOF manifest | Links and orders the parts required for recovery |
| AOF fsync policy | Trade-off between write latency and crash durability |

### 10.1. Why You Cannot Copy a Live AOF File Being Written?

Copying during a rewrite or continuous writes can grab a manifest from time A and an incremental file from time B, producing an incomplete or mismatched artifact set. On versions using multi-part AOF, grabbing just `appendonly.aof` out of old habit **is not necessarily sufficient to restore**.

**Do not** treat `cp /data/appendonly.aof ...` on a live primary as a complete backup procedure regardless of version and config.

### 10.2. Safer Approaches

- Use **completed RDB snapshots** copied to independent storage for periodic backups.
- If backing up AOF, follow a consistent procedure supported by your Redis version or managed provider: application-coordinated filesystem snapshots, quiescing, or controlled export of all manifest/base/incremental files.
- Verify artifacts by restoring on the target Redis version; do not rely solely on file existence.
- Never treat `BGREWRITEAOF` as a "create independent backup button": rewriting is an internal persistence compaction process.

### 10.3. AOF and RDB Can Both Be Enabled

Many deployments enable both RDB and AOF for complementary recovery traits. Never assume enabling both automatically gives you an **offsite immutable backup**. You still need separate export, retention, and restore workflows.

## 11. Designing a Testable Backup Pipeline

```mermaid
flowchart TD
    S["Select healthy source Redis node"] --> C{"Replica link/role/offset OK?"}
    C -->|"No"| AB["Halt and alert: do not produce unreliable backup"]
    C -->|"Yes"| BG["Trigger BGSAVE on selected node"]
    BG --> W["Wait for background save success"]
    W --> F{"New RDB file valid?"}
    F -->|"No"| AB
    F -->|"Yes"| CP["Copy artifact to staging / independent vault"]
    CP --> CH["Checksum, manifest, encryption, retention"]
    CH --> ST["Backup vault: separate permissions / failure domain"]
    ST --> RS["Isolated restore drill"]
    RS --> QA{"Verify Redis and business data"}
    QA -->|"PASS"| OK["Mark backup recoverable"]
    QA -->|"FAIL"| AB
```

### 11.1. Three Statuses to Track Separately

```text
SNAPSHOT_CREATED       -> BGSAVE finished on source Redis
ARTIFACT_COPIED        -> Backup file reached independent vault, checksum matches
RESTORE_VERIFIED       -> Successfully restored and tested in isolated environment
```

Never equate `SNAPSHOT_CREATED` with `RESTORE_VERIFIED`. A file with a good checksum can still fail to recover in the target environment due to missing Redis version, modules, ACL/configs, or the wrong recovery point.

### 11.2. Never Overwrite a Single Backup

A fixed filename like `redis-backup.rdb` overwritten every hour loses the ability to pick a checkpoint before a bug was discovered. Use timestamped backup IDs, versioning, and intentional retention policies.

### 11.3. Defining Job Failure Conditions

A job must report FAILED if:

- Replica is not synced sufficiently per policy.
- `BGSAVE` returns an error or times out.
- A fresh snapshot file is not generated as expected.
- Upload/copy is incomplete or checksum mismatches.
- Artifact lacks required encryption or permissions per policy.
- Restore verification fails or is overdue.

A cron script exiting `0` does not equal a valid backup.

## 12. Backup Retention: Must Retain State From Before Bugs Occur

Suppose buggy software deploys at 10:00, but the team notices corrupted data only 5 days later. If retention keeps snapshots for only 24 hours, every remaining backup may contain **corrupted data**.

**Retention must account for detection delay**, not just hardware failure RPO.

| Policy | Useful when | Risk |
| --- | --- | --- |
| Frequent close snapshots | Targeting short RPO | Increases storage/upload costs |
| Multi-day daily backups | Delayed logic-bug detection | Intra-day RPO can be long |
| Weekly/monthly retention | Longer historical recovery | Restoring far back may require heavy reconciliation |
| Cross-region/offsite copy | Region/host lost | Egress cost and restore time |
| Immutable/object lock | Accidental or malicious credential/automation wipes | Requires careful retention, access, and policy-change design |
| Air-gapped or separate account | Minimizing blast radius | Harder to automate restores |

### 12.1. "3-2-1" Is a Guideline, Not a Complete Formula

Multiple copies, diverse media, and an offsite copy are helpful guidelines, but do not replace **verifying the right data is recoverable, access controls, and restore testing**. Two copies under the same account can both be deleted if credentials are compromised.

### 12.2. Define Retention by Data Classification

A product cache easily rebuilt from a DB may not need per-key backups; Redis Streams holding unprocessed events require differently designed retention and recovery. Never back up every namespace at the same frequency and cost when value and risk differ.

## 13. Protecting Backups From Loss, Tampering, or Exposure

A backup is a **data copy that can hold PII, sessions, tokens, sensitive key names, and business payloads**. The backup pipeline is a separate trust boundary:

1. Use TLS when transferring artifacts over untrusted networks.
2. Encrypt at rest using suitable storage/KMS controls.
3. Separate backup writers from backup retention/deletion admins.
4. Enable object versioning/immutability where feasible.
5. Restrict principals authorized to read/restore.
6. Keep secrets, raw Redis URIs, and passwords out of manifests and logs.
7. Audit access and alert on backup deletion or policy changes.
8. Restore real data only into controlled environments; never copy casually onto laptops.

### 13.1. Redis TLS Does Not Encrypt dump.rdb

`tls-port` protects traffic to Redis; it does not encrypt RDB/AOF/backups on disk. Manage volume encryption, backup buckets, secrets management, and KMS separately.

### 13.2. Ransomware/Credential Compromise Requires Immutable Copies

If an attacker holds credentials authorized to delete both the Redis dataset and the backup bucket, having multiple snapshots in that bucket is not enough. Separate retention permissions, immutable copies, key recovery procedures, and accounts to limit blast radius.

## 14. Distinguishing Data Backups from Configuration Backups

An RDB file restores Redis keys, yet **does not replace overall infrastructure state**:

| Category | Examples to protect | Why needed |
| --- | --- | --- |
| Data | RDB/AOF artifacts | Restore Redis keys and data structures |
| Redis config | `redis.conf`, `appendonly`, `maxmemory-policy` | Preserve runtime behavior |
| ACL/secrets | ACL files, users/credentials from secrets manager | Clients can re-authenticate after restore |
| Sentinel config | Monitored names, quorum, endpoints | Discovery/HA after recovery |
| Cluster topology | Slot/node mapping, procedural cluster config | Reconstruct partitioning and client routing |
| Redis modules/functions | Module/version, function libraries, dependency files | Datasets/queries may require exact server capabilities |
| Java service config | Endpoints, TLS truststores, serializers, feature flags | Prevents app from misreading data |
| Backup manifests | IDs, timestamps, checksums, node identity | Verify artifacts and select recovery points |

Never embed raw secrets inside an RDB artifact just for "completeness": secrets require dedicated storage and protected recovery paths. Nor should you blindly copy Cluster runtime config files and boot them simultaneously across new nodes if they contain mismatched node identities/topologies; topology recovery needs its own procedure.

## 15. Backups Still Have to Account for TTL and Expiration

Redis RDBs can store key expiration data. When restoring at a time **after an absolute TTL has passed**, that key may be treated as **expired** and not appear in the restored dataset.

Example:

```redis
SET session:42 value EX 60
```

If a snapshot is taken at 12:00:10 with 50 seconds remaining and restored at 15:00, **do not expect the session to live another 50 seconds from restore time**. TTL does not reset as if the cache entry were freshly written.

### 15.1. Why Restoring Old Sessions Can Be Dangerous?

Stripping expirations to "restore all sessions" can resurrect expired auth sessions or stale idempotency markers. Understand business semantics and set **restore/skip policies per key type** rather than blindly altering TTLs.

### 15.2. Keys Without TTL Can Still Disappear via Eviction

With `allkeys-*`, Redis can evict non-TTL keys under memory pressure, and replicas will reflect those evictions. Backups provide a recovery layer, but **never rely on backups to patch a flawed design that enables eviction on inventory/sessions/Streams**.

## 16. Snapshots and Business Consistency

An RDB snapshot of **a single Redis process** reflects state at one server checkpoint. Yet business flows often span multiple operations across Redis, SQL databases, and Kafka/HTTP services.

Example:

```text
12:00:00  SQL order: PAID
12:00:01  Redis order:status = PROCESSING
12:00:02  Redis RDB snapshot
12:00:03  Kafka event ORDER_PAID
```

Restoring Redis to 12:00:02 while SQL/Kafka keep current state can create **cross-system inconsistency**. A Redis snapshot does not create an atomic transaction across Redis, SQL, and brokers.

### 16.1. Pick the Source of Truth

If Redis is purely a DB cache, post-restore you may prefer to **invalidate and rebuild** rather than restoring stale cached values. If Redis holds non-rebuildable state, stronger backup/restore protocols and event reconciliation are required.

### 16.2. The Goal Is a Correctly Servable State

A restore that returns `PONG` and has the right key count while violating business invariants is still a **failed restore**. Tests should check sample records, idempotency keys, Streams/consumer groups, TTLs, related SQL rows, and Java serialization.

## 17. Redis Cluster: There Is No Single dump.rdb for the Whole Cluster

Redis Cluster partitions keys across **16,384 hash slots**, with different primaries owning different slot ranges. `BGSAVE` on one primary captures only **that node's** dataset, not the entire Cluster.

```mermaid
flowchart TD
    APP["Java Cluster-aware app"] --> A["Primary A: slot group A"]
    APP --> B["Primary B: slot group B"]
    APP --> C["Primary C: slot group C"]
    A --> RA["Replica A"]
    B --> RB["Replica B"]
    C --> RC["Replica C"]
    RA --> BA["RDB backup A"]
    RB --> BB["RDB backup B"]
    RC --> BC["RDB backup C"]
    BA --> M["Manifest: slots, node, timestamp, checksum"]
    BB --> M
    BC --> M
    M --> O["Independent vault + Cluster restore test"]
```

### 17.1. Must Back Up All Primary Shard Datasets

In a three-primary Cluster, taking an RDB on a replica of primary A **captures only shard A's data**. Never use that snapshot to claim "the Redis Cluster is backed up."

### 17.2. Cross-Shard Consistency Is Not Built In

Snapshot A at 12:00:00, B at 12:00:07, and C at 12:00:15 **do not form a global atomic point-in-time snapshot**. If workflows mutate state across multiple shards, a restore can expose partial operations.

Suitable approaches include:

- Capturing during a maintenance/quiesce window when business permits.
- Using application checkpoints/operation logs to resynchronize post-restore.
- Designing idempotency/sagas and reconciliation for multi-slot workflows.
- Recording timestamps/offsets/slot inventories in the manifest to document scope.

Never assume three concurrent `BGSAVE` commands yield a consistent distributed transaction.

### 17.3. Resharding Complicates Backups

While slots migrate between primaries, keys can move shards while snapshots run. Do not rely on stale node lists and risk missing or duplicating data; inspect topology/slot coverage before, during, and after backups per procedure.

### 17.4. Cluster Restore Is More Than Copying RDBs

You must reconstruct a valid topology, restore data without breaking ownership/slot mapping, verify modules/functions, TLS/ACL, replication, and client `MOVED`/`ASK` redirects. Multi-shard snapshots may need restoring into staging followed by verified migration tooling rather than blindly copying every `dump.rdb` onto every node.

## 18. Sentinel: Fast Failover Does Not Mean Historical Recovery Points

Redis Sentinel monitors primaries/replicas and can orchestrate failover in a properly configured HA setup. After a primary fails, an eligible replica is promoted. A Sentinel-aware Java client must discover the new primary and reconnect.

```mermaid
sequenceDiagram
    participant J as Java
    participant S as Sentinel
    participant P as Old primary
    participant R as New primary (former replica)
    participant B as Independent backup
    Note over P,R: Before incident, replication updates continuously
    P--xJ: Old primary stops serving
    S->>R: Coordinate promotion per Sentinel workflow
    R-->>S: Becomes primary
    J->>S: Query new primary address
    S-->>J: Node R address
    J->>R: Connect and resume serving
    Note over B: Earlier backup checkpoint remains independent
```

Failover helps when the goal is **minimizing downtime on node loss**. Yet if an operator accidentally runs `DEL key` before the primary fails and replicas received the deletion, Sentinel will promote a node **also missing that key**.

### 18.1. Quantities to Observe Separately

- Time when primary stopped serving.
- Time for Sentinel to detect failure and promote.
- Time for Java clients to reconnect and resume successful requests.
- Replication offset/lag prior to failover.
- Writes with uncertain replies or missing from the new primary.
- Latest restorable backup checkpoint.

Do not add up "quorum OK," "ROLE=master," and "PING=PONG" to conclude data is intact. Business readiness requires testing specific keys and operations.

### 18.2. Do Not Turn an Old Replica Into a Backup by Stopping Failover

Cutting links or running `REPLICAOF NO ONE` to cling to pre-incident state can break topology, raise split-brain risk, and trigger auto-resync overwrites on reconnect. Retaining historical versions must be a **dedicated backup workflow**, not ad-hoc tampering with HA mechanisms.

## 19. Upgrading Redis: Why an Independent Backup Is the Starting Prerequisite?

An upgrade is more than swapping binaries. It can involve:

- Changed RDB/AOF formats or persistence behavior across versions.
- Incompatible modules/functions.
- Changed Redis ACL/TLS/client protocol behavior.
- Rolling restarts causing replica resyncs and temporary HA redundancy drops.
- Changed Cluster reshard/topology metadata.
- Java Lettuce/Jedis version, serialization, or reconnect behavior changes.
- Namespace/TTL migration errors producing data incompatible with the old app.

**A replica sharing the dataset and receiving every write from the new version is not a stable rollback point.** If the upgrade writes corrupted data and replicates it, both primary and replicas will hold bad data.

### 19.1. Before Upgrading

1. Confirm target Redis version, support matrix, and breaking changes.
2. Record topology/roles, config, ACLs, modules, functions, and dataset size.
3. Capture a **pre-change** backup checkpoint into independent storage.
4. Verify checksums, backup retention, and **restorability on the planned Redis version**.
5. Verify Java client compatibility and reconnect/serialization behavior.
6. Verify HA/replication/Cluster quorum and capacity for rolling upgrades.
7. Write cutover/rollback/incident runbooks with clear decision gates.

### 19.2. After Upgrading

Do not stop at `PING`. Verify:

- Completeness of key types, sample keys/values, and TTLs.
- Redis Streams/group pending states if used.
- Lua/Functions and Redis modules needed by the app.
- ACL/TLS, Sentinel discovery, Cluster slot coverage.
- Java reads/writes, serialization, and error/reconnect rates.
- Replication lag, healthy persistence status, p95/p99 latency.
- Backup jobs **still run and remain restorable** on the new version.

### 19.3. Rolling Back Binaries Does Not Automatically Roll Back Data

Older versions may not read RDB/AOF files written by a newer version or new modules/data schemas. Do not assume "we still have the old binary so we can just restart it"; **verify downgrade compatibility** or plan to rebuild from the pre-upgrade backup on an appropriately versioned environment.

## 20. Comparing Models by Scenario

| System | High availability | Accidental delete recovery | Full region-outage recovery | Notes |
| --- | --- | --- | --- | --- |
| Single Redis, no persistence | Low | Not from Redis | No | Fits rebuildable caches |
| Single Redis with same-disk RDB | Low | Possibly from older RDB if intact | No if shared disk/region lost | Not independent |
| Primary + replica on same host | Limited | Unreliable | No | Shared failure domain |
| Primary + cross-zone replica | Better for node/AZ failures | Unreliable | Region-dependent | Bad data still replicates |
| Primary + 2 replicas + Sentinel | Auto failover if configured/conditions met | Unreliable | Region-dependent | HA ≠ backup |
| Redis Cluster with replicas | Survives some node failures; scale-out | Unreliable | Placement-dependent | Must back up all shards |
| Redis + periodic offsite snapshots | Depends on replication | Yes, if good old checkpoint exists | Possibly, if vault survives and restores | RPO/RTO per schedule and procedure |
| HA + immutable offsite versions + restore drills | Better across many failure types | More reliable recovery path | Better if designed and tested | Still does not guarantee zero RPO/RTO |

"Better" here is an architectural comparison, **not an SLA commitment**. Actual outcomes depend on topology, failure domains, permissions, recovery automation, infrastructure, and testing.

## 21. Choosing What to Back Up by Redis Data Type

Redis often holds data with vastly different recovery values.

| Data | Characteristics | Recovery direction |
| --- | --- | --- |
| Product catalog cache | Rebuildable from DB | Rebuild/invalidate; backups optional |
| Search result cache | Recomputable, though costly | Tune TTL/eviction and capacity; consider warm-start |
| Login sessions | Has TTL, security-sensitive | Usually prefer controlled expiry/re-login over resurrecting old sessions |
| Rate limit counters | Losing keys resets quotas | Design fail-safe behavior rather than relying on stale backups |
| Idempotency markers | Must persist long enough to stop duplicates | Durable source/operation log, retention, and reconciliation |
| Inventory balance | Business state | Transactional source of truth and strict backup/reconciliation |
| Redis Streams | Event backlog, pending/group state | Verify trimming/PEL, retention, and external event source |
| Leader locks | Has TTL/fencing semantics | Never blindly restore old locks; design safe re-election |

### 21.1. A Backup Can Degrade Current State

Restoring an entire Redis instance from an old RDB to recover **one cache key** can simultaneously:

- Wipe thousands of valid newer updates.
- Restore un-ACKed job lists, causing duplicate execution.
- Revert inventory to stale counts.
- Drop or expire sessions/markers relative to current time.

Never restore all of production over one bad key before assessing **blast radius and the right source of truth**.

### 21.2. Plan for Selective Recovery

You can restore the backup onto an **isolated** Redis, extract only the needed keys/values, verify ACLs/tenant/TTLs, and reapply via controlled APIs—or rebuild from the DB. Choose techniques by data type and invariants; never copy raw bytes into production unverified.

## 22. Java Clients and What "No Reply Received" Means

After backup/restore or failover, Java apps can encounter:

```text
GET -> timeout
INCR -> no reply received
XADD -> mid-flight reconnect
SET -> READONLY (sent to a replica)
MGET -> MOVED / ASK on Cluster topology change
```

These cases differ in **what actually happened**.

### 22.1. Classifying Write Outcomes

| Observation | Interpretation |
| --- | --- |
| Redis returns OK/success value | Command was processed by Redis per reply; durability still depends on mechanism |
| Redis returns explicit permission/validation error | Handle command error per specific semantics |
| Client receives no reply after sending | **UNKNOWN outcome**; command may already have run |
| Replica reports READONLY on write | Client hit a node/role not accepting writes in current state |
| Cluster returns MOVED/ASK | Client must route/refresh topology properly |

**Never infinitely retry `INCR`, `LPUSH`, `XADD`, or fund transfers on an UNKNOWN outcome.** Require request IDs/idempotency or a transaction source to reconcile before replaying.

### 22.2. Recovery Point Affects Java Cache Behavior

When restoring an older dataset, Java clients may hold fresher L1 caches or client-side caching metadata. Plan flush/invalidation/tracking and reconnects to avoid serving stale values or misassuming key existence. A service reconnecting to Redis when DB schemas and newer serializers don't match an older RDB can also fail.

### 22.3. Java Libraries and Upgrades

Lettuce/Jedis/Spring Data Redis must be tested against the target Redis version, TLS, ACLs, and Sentinel/Cluster. Upgrading the server does not upgrade Java clients; rolling back the server does not revert Java versions or configs.

## 23. Lab: Stand Up an Isolated Redis Primary and Replica

This section is for a **dedicated test machine** with Docker and Redis CLI—never alter topology or delete keys in production. Commands serve purely as lab instructions; **do not create extra files inside the lesson-authoring workspace**.

### 23.1. Create a Private Docker Network

```bash
docker network create redis-backup-002-lab
```

### 23.2. Run Primary and Replica

```bash
docker run -d --name redis-backup-002-primary \
  --network redis-backup-002-lab \
  -p 127.0.0.1:16381:6379 \
  redis:7.4 redis-server \
    --save "" --appendonly no

docker run -d --name redis-backup-002-replica \
  --network redis-backup-002-lab \
  -p 127.0.0.1:16382:6379 \
  redis:7.4 redis-server \
    --replicaof redis-backup-002-primary 6379 \
    --save "" --appendonly no
```

The `redis:7.4` image is an example Redis 7.x lab image, not a claim of the latest release. The lab intentionally **disables automatic snapshots and AOF** to isolate manual `BGSAVE`; this is unsuitable for production requiring durability.

### 23.3. Verify the Replication Link

```bash
redis-cli -p 16381 PING
redis-cli -p 16382 PING
redis-cli -p 16381 ROLE
redis-cli -p 16382 ROLE
redis-cli -p 16382 INFO replication
```

Wait for the replica to connect and finish initial synchronization; verify link status before proceeding. If ports 16381/16382 are in use, pick different host ports and update them consistently throughout the lab.

### 23.4. Create Sample Data

```bash
redis-cli -p 16381 SET lab:backup:002:order42 PAID
redis-cli -p 16381 HSET lab:backup:002:cart42 item_count 3 total 170000
redis-cli -p 16381 XADD lab:backup:002:events '*' type PAID orderId 42

redis-cli -p 16382 GET lab:backup:002:order42
redis-cli -p 16382 HGETALL lab:backup:002:cart42
redis-cli -p 16382 XLEN lab:backup:002:events
```

Replicas apply writes asynchronously; if reading immediately after writing shows missing data, distinguish **replication lag** from misconfiguration. Wait/verify sync status before snapshotting.

## 24. Lab: Create an RDB Snapshot on the Replica

With the lab Redis ready:

```bash
redis-cli -p 16382 BGSAVE
redis-cli -p 16382 INFO persistence
redis-cli -p 16382 LASTSAVE
```

`BGSAVE` may only return that saving started. Keep querying `INFO persistence` until:

1. `rdb_bgsave_in_progress` returns to `0`.
2. `rdb_last_bgsave_status` reports `ok` (on versions providing this field).
3. `rdb_last_save_time`/`LASTSAVE` matches the new capture.
4. No disk/permission/OOM errors appear in Redis logs.

### 24.1. Do Not Copy Immediately After "Background saving started"

A `BGSAVE` command returning success for **starting the job** may not have finished writing the RDB. Copying prematurely risks grabbing an old copy if `dump.rdb` already existed from an earlier run.

### 24.2. Copy Artifact Outside the Container

After confirming the new snapshot completed:

```bash
docker cp redis-backup-002-replica:/data/dump.rdb \
  ./redis-backup-002.rdb
```

In the official Redis Docker image with the lab settings above, `/data/dump.rdb` is the expected path. If `dir`/`dbfilename` were changed, inspect config rather than guessing paths.

**A file on the same Docker host is just a learning step for extracting an artifact from the container; it is not an offsite/independent backup against host disasters.** Production must upload to separately protected storage with encryption, permissions, and retention.

### 24.3. Verify File and Checksum

On a lab host with `sha256sum`:

```bash
ls -lh ./redis-backup-002.rdb
sha256sum ./redis-backup-002.rdb
```

If your OS uses another hash tool, use an equivalent checksum method. Record the checksum in a manifest and re-verify after upload/download. A matching hash detects changes **after hashing**, but does not prove the source dataset was right or that restore will succeed.

## 25. Lab: DEL Replicates, Backup Still Holds Old Value

Once `BGSAVE` and `docker cp` finish, run on the **lab primary**:

```bash
redis-cli -p 16381 DEL lab:backup:002:order42
redis-cli -p 16381 GET lab:backup:002:order42
redis-cli -p 16382 GET lab:backup:002:order42
```

Expected result once the replica catches up:

```text
Primary:  key lab:backup:002:order42 does not exist
Replica:  key lab:backup:002:order42 does not exist
Snapshot: old artifact still records pre-DEL state
```

**Key takeaway:** both Redis nodes are healthy, yet **neither has the key** because replication did its job properly. If you only had primary + replica with no separately copied RDB, you might have no way to recover `PAID` from Redis.

### 25.1. What Happens If DEL Occurs Before the Snapshot?

If `DEL` was applied on the replica **before** the RDB snapshot point, the new backup will **also lack the key**. Hence, a policy keeping only the latest backup can overwrite a good copy with a post-incident copy. Multi-version retention is essential.

### 25.2. Never Assume a Replica Snapshot Holds Every ACKed Primary Write

Check links/offsets before snapshotting. In a lightly loaded lab, replicas catch up quickly; production has network lag and heavy throughput, so a snapshot can miss valid recent writes.

## 26. Lab: Restore RDB Into an Isolated Redis

To prove the backup can recover the key, create **a completely separate container** and load the copied RDB. Never restore over a running primary or replica.

### 26.1. Create the Restore Container Without Starting It

```bash
docker create --name redis-backup-002-restore \
  --network none \
  redis:7.4 redis-server \
    --bind 127.0.0.1 --save "" --appendonly no
```

The container publishes no ports and uses `--network none` to isolate networking. Redis listens only on loopback inside the container's namespace.

### 26.2. Place Snapshot in Data Directory and Start

```bash
docker cp ./redis-backup-002.rdb \
  redis-backup-002-restore:/data/dump.rdb

docker start redis-backup-002-restore
```

Redis reads the RDB per configured `dir`/`dbfilename`; the lab uses defaults. If logs report an unreadable file, check permissions/version/config; **never** test against production.

### 26.3. Verify Restored Data

```bash
docker exec redis-backup-002-restore redis-cli PING
docker exec redis-backup-002-restore \
  redis-cli GET lab:backup:002:order42
docker exec redis-backup-002-restore \
  redis-cli HGETALL lab:backup:002:cart42
docker exec redis-backup-002-restore \
  redis-cli XLEN lab:backup:002:events
```

Expected:

```text
GET order42     -> "PAID" from pre-DEL snapshot
HGETALL cart42  -> fields present at capture time
XLEN events     -> entries present at capture time
```

This demonstrates the difference:

| Source | State after DEL on primary |
| --- | --- |
| Lab primary | Key lost |
| Lab replica | Key lost after sync |
| Redis restored from old RDB | Still retains `PAID` key |

### 26.4. When Would the Lab Fail to Recover the Key?

- Snapshot was taken after `DEL`.
- Replica had not received the initial `SET` before capture.
- Artifact was copied before `BGSAVE` finished.
- Redis read the wrong RDB path/file, or another AOF took precedence in config.
- File was corrupted or version-incompatible.
- Key had a TTL that expired by restore time.

Thus, **testing specific data recovery** matters more than seeing Redis start cleanly.

### 26.5. Clean Up Lab Resources Properly

```bash
docker stop redis-backup-002-restore \
  redis-backup-002-replica \
  redis-backup-002-primary

docker rm redis-backup-002-restore \
  redis-backup-002-replica \
  redis-backup-002-primary

docker network rm redis-backup-002-lab
```

Keep or delete `./redis-backup-002.rdb` according to study needs and lab permissions. If handling real data, enforce secure retention/deletion policies; here only dummy data was used. Never run `FLUSHALL` on a shared Redis to clean up.

## 27. Verifying Backups: Checksums Alone Are Not Enough

A solid verification workflow spans multiple layers:

### 27.1. File Layer

- Does the artifact exist with non-zero size?
- Do filename, backup ID, and manifest match?
- Does checksum match the post-copy record?
- Are access permissions, encryption, and retention right?
- When downloaded from object storage, does the hash still match?

### 27.2. Format Layer

Redis ships an RDB check tool (such as `redis-check-rdb` in matching environments/versions). Example on a **lab machine** if installed:

```bash
redis-check-rdb ./redis-backup-002.rdb
```

If the tool is unavailable locally, run a compatible Redis container and **boot an isolated restore**. Valid RDB checksums/formats can still miss business keys or come from an overly lagging replica.

### 27.3. Redis Dataset Layer

Check:

- Redis starts without critical errors.
- Key types and representative keys are intact?
- TTLs remain valid relative to current time?
- Hash/Set/Sorted Set/Stream entries and consumer groups are in expected state?
- For Cluster, are all shards and slot coverages complete?

### 27.4. Business Layer

Run selective Java/application checks in an isolated environment:

- Can values be read and deserialized with the right schema?
- Do orders, counters, and markers match the source of truth?
- Can Stream consumers recover pending items properly?
- Is there a replay/reconciliation plan for events after the recovery point?
- Does restore duration meet the target RTO SLO?

**Only when all relevant layers PASS should an artifact be marked "recoverable" for the defined target.**

## 28. Incidents Requiring Different Runbooks

| Incident | Primary solution | Is backup restore needed? |
| --- | --- | --- |
| Primary dies, replicas healthy | HA failover via Sentinel/Cluster | Possibly not, if data tolerates failover RPO |
| Replica dies | Recreate/resync replica, check HA redundancy | Not necessarily |
| App accidentally deletes one cache key | Rebuild from DB/source of truth | Usually not |
| Accidental delete of unrebuildable state | Isolate fault, pick recovery point, selective recovery | Usually yes |
| Entire Redis volume lost | Provision service + restore independent backup | Yes |
| Region outage | DR infrastructure + offsite backup or cross-region HA | Depends on targets |
| Redis Cluster loses one shard dataset | Assess replica/slot recovery; restore shard to matching topology | Possibly |
| Bad upgrade before traffic opens | Roll back per plan using pre-upgrade backup | Possibly |
| Upgrade writes wrong schema for hours | Quarantine, restore checkpoint, and reconcile | Possibly, often complex |
| Compromised credentials | Isolate/rotate, investigate impact and integrity | Backups may be needed if data was tampered |

No single "restore all of Redis" runbook fits every incident. **Overly broad restores can destroy newer valid data.**

## 29. Runbook: Application Accidentally Deletes or Overwrites Data

**Symptoms:** a deploy/worker/operator wipes values, and replicas have replicated the bad state.

1. **Stop ongoing damage:** halt or roll back the bad writer per procedure; restrict permissions if abuse is suspected.
2. **Preserve evidence:** timestamps, service version, affected keys/shards, logs/traces/operation IDs.
3. **Classify data:** rebuildable cache or critical state?
4. **Identify the "good point":** when data was still valid; check backup manifests/retention.
5. **Do not blindly promote a replica to fix data:** verify whether the bad operation already replicated.
6. **Restore into an isolated environment:** never overwrite production before knowing scope.
7. **Reconcile state:** SQL/Streams/operation logs and current key values/TTLs.
8. **Choose selective restore/rebuild or full restore:** requires approval from business owner and operators per procedure.
9. **Apply safely:** canary, pre-change snapshots, idempotency, and rollback capability.
10. **Post-recovery verification:** data invariants, Java APIs, p95/p99, consumer recovery, alerts.

### 29.1. Why Can the Latest Backup Be Bad?

If data was corrupted at 09:00 while hourly cron backups kept running, the 10:00 and 11:00 backups may contain corrupted data too. Locate a **pre-incident snapshot** rather than picking the newest file blindly.

### 29.2. Never Patch RDB Files Directly With Untested Tools

RDB is a Redis binary format, not a CSV to edit with a text editor. A safer route is restoring into a separate Redis instance, extracting the exact keys via approved Redis commands/APIs, verifying, and importing through a controlled workflow.

## 30. Runbook: Total Loss of Redis Node or Volume

1. Determine **node failure vs. dataset loss**, and pinpoint the failure domain.
2. If healthy replicas remain with sufficient consistency, prefer HA failover per procedure.
3. If no valid live copy remains, isolate failed infra and select the best backup point.
4. Provision compatible Redis version, modules/config, and ACL/TLS in a private network.
5. Download artifact from independent vault, verify checksum, and restore in the authorized environment.
6. For Cluster, inventory shards/slots and topology reconstruction steps.
7. Verify data/TTLs/Streams/Java serializers, replication, and observability.
8. Reconcile writes between the backup point and incident from external sources if available.
9. Cut over Java clients via Sentinel/Cluster/service discovery; monitor unknown writes/retries.
10. Re-establish backups/retention and record restore proof once service stabilizes.

**Never use an RDB from one primary shard to restore an entire Cluster.** Also never start two Redis processes on the same data directory without understanding lock and persistence ownership.

## 31. Runbook: Backup Job Reports SUCCESS Yet Fails to Restore

Common causes:

| Symptom | Investigation direction |
| --- | --- |
| File is only a few bytes or zero bytes | Job copied wrong path / file was truncated |
| `BGSAVE` accepted, but no new snapshot | Poll status, disk space, fork errors, permissions |
| Checksum changes after upload | Incomplete copy/upload or artifact tampered |
| Restore does not load RDB | Wrong `dir`/`dbfilename`, AOF config, permissions, file/version mismatch |
| Redis starts, yet keys are missing | Stale snapshot, replica lag, expired TTLs, wrong shard |
| Redis loads, yet Java fails deserialization | Incompatible serializer/schema/version |
| Cluster slots missing or duplicated | Missing shard backups/restores or wrong topology |
| Encrypted backup cannot decrypt | KMS key/role changed or lost |
| Backup exists, yet past retention needed | No recovery point remains before incident |

### 31.1. Alerting Rules

Do not alert solely on "cron failed." Alert when **no verified, restorable backup exists within the RPO window**, when restore drills are overdue, when checksums fail verification, or when backup vaults/secrets/KMS are inaccessible per runbook.

### 31.2. Never Overwrite an Older Good Snapshot With an Unverified Copy

To avoid losing the last known-good backup, workflows should write to a **new artifact ID**, verify it, and only then update the "latest verified" pointer. Never overwrite the last working backup while a job is incomplete.

## 32. Monitoring and Alerting for Both Replication and Backups

Each mechanism needs its own metrics:

| Category | Metric/signal | Question |
| --- | --- | --- |
| Replication | `master_link_status`, offsets, lag | Is the replica keeping up with primary? |
| Replication | `master_sync_in_progress`, full resync rate | Is the replica ready for failover? |
| Persistence | `rdb_bgsave_in_progress` | Is a snapshot job still running? |
| Persistence | `rdb_last_bgsave_status`, `rdb_last_save_time` | Did the last snapshot succeed? |
| AOF | `aof_enabled`, rewrite/fsync counters if present | Is persistence working properly? |
| Resources | Disk free, RSS, CPU, fork/COW | Are backups causing load or nearing failure? |
| Artifact | Last copied timestamp/bytes/checksum | Is there a recent, intact off-node copy? |
| Retention | Oldest/newest recoverable backup, version count | Do good copies predate delayed bug detection? |
| Security | Vault access/immutability/KMS alerts | Who can modify/delete/decrypt backups? |
| Restore | Last restore drill time, pass/fail, RTO | Can we actually recover? |
| Application | Retry/unknown outcomes, API/consumer readiness | Does the app serve properly post-restore? |

### 32.1. Do Not Treat "Low Replication Lag" as Backup Certification

A dashboard showing `master_link_status=up` and near-zero offset difference shows HA looks good. It **does not show** the latest backup was copied, checksums matched, retention is met, or Redis can restore.

### 32.2. INFO Is a Redis Snapshot, Not a Backup Manifest

`INFO persistence` reports RDB/AOF status on the queried node; it knows nothing about object storage, KMS keys, or whether off-host copies exist. Collect metrics from **the backup orchestrator and storage vault**.

### 32.3. Timestamps Must Be Standardized to UTC

To avoid timezone/DST bugs across Java, Redis nodes, and object storage, record backup/restore timestamps in UTC with explicit offsets/formats. Record **when data was captured**, not just when upload finished.

## 33. Reference Architecture by Criticality

| Scenario | Replication/HA | Backup | Recommended direction |
| --- | --- | --- | --- |
| DB-backed cache, cheap rebuild | Per SLO | Backups optional | Prioritize TTLs, performance, and rebuild runbook |
| Expensive-to-warm or massive cache | Optional | Snapshots for warm-start | Ensure stale cache causes no bad state |
| Sessions | Can use replicas | Depends on security requirements | Avoid blindly resurrecting old sessions |
| Rate limits/idempotency | Clear correctness model needed | May need external durable store | Fail-safe design and tight retention |
| Business Redis Streams | Have replicas, though insufficient | Snapshots + external durable event log if needed | Test retention and consumer recovery |
| Unrebuildable business state | HA per RTO | Offsite immutable versions + restore tests | Proper source of truth/transactions/reconciliation |
| Multi-shard Redis Cluster | Replicas per primary | Artifact per shard + manifest | Verify cross-shard consistency and topology |

### 33.1. Weigh Backup Costs Against Data-Loss Costs

Hourly backups, multi-version retention, encryption, and restore drills cost CPU/I/O/storage/engineering time. Yet "we have two replicas so we don't need backups" creates unacceptable data-loss exposure when a bad delete replicates.

### 33.2. Backup Protection Must Not Bottleneck Production Redis

Monitor `BGSAVE` timing, copy-on-write overhead, replica lag, upload bandwidth, and disk headroom. A dedicated backup replica in a properly designed/tested topology can help, while still accounting for HA redundancy and data freshness.

## 34. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Two replicas means two backups." | Replicas sync continuously and do not keep historical checkpoints |
| "Sentinel automatically recovers deleted keys." | Sentinel promotes a replica; it does not undo bad data |
| "Cross-region replicas protect against accidental deletes." | Deletes can replicate cross-region too |
| "Zero replica lag guarantees zero RPO." | Offsets/links do not prove durability across every write/failover |
| "WAIT creates an automatic backup." | `WAIT` is replica ACK, not a recovery artifact |
| "AOF is an immutable audit log." | AOF serves persistence/rewrites, not immutable history |
| "An RDB on the same data volume is an offsite backup." | Shared volume failure wipes both |
| "BGSAVE returning OK means copy immediately." | Must wait for background save completion |
| "Replica snapshots hold every ACKed primary write." | Replicas may lag |
| "RDB snapshots have zero performance impact." | Fork/COW, RAM, and disk I/O have real cost |
| "Copying one AOF file during rewrite is always valid." | Multi-part AOF requires a consistent files/manifest set |
| "The newest backup is always the best backup." | Logic corruption/deletes may already be baked into newer copies |
| "Matching checksums mean valid business data." | Hashes only check artifact integrity relative to hash time |
| "Redis starting cleanly means restore PASSED." | Must verify keys/TTLs/Streams/schemas/business invariants |
| "One primary's snapshot backs up the Cluster." | Must cover all primary shards and slot inventory |
| "Three BGSAVEs yield a Cluster-wide atomic snapshot." | No default global transactional snapshot exists |
| "Copying RDBs to every node lets Cluster sort it out." | Causes wrong ownership, duplicates, or lost keys |
| "Multiple backups under one admin account are immutable." | Anyone with delete permissions can wipe them |
| "Redis TLS encrypts dump.rdb." | At-rest encryption must be handled separately |
| "Backing up means cron exited 0." | Need completed copy/verify/restore evidence |
| "Restoring resets TTLs from scratch." | TTL/expire timestamps may already be past due |
| "Full Redis restore to fix one key is low risk." | Can overwrite countless valid newer updates |
| "Restoring Redis lets Java automatically understand old schemas." | Serializers/schemas/versions must remain compatible |
| "Rolling back binaries definitely reads new AOFs." | Format/downgrade compatibility must be verified |
| "Good backups only care about RPO, not RTO." | Recovery time also covers topology, apps, and reconciliation |
| "Healthy replicas mean no restore drills needed." | HA and data recovery are distinct goals |
| "Every Redis cache requires full backups." | Rebuildable caches may not justify the cost |
| "Having an RDB auto-replays post-snapshot data." | External logs/DBs and reconciliation procedures are required |
| "One successful GET proves restore worked." | Must test diverse data types, invariants, and workloads |

## 35. Review Questions and Design Exercises

1. Distinguish Redis replica, RDB persistence, AOF persistence, and independent backup in one sentence each.
2. Why does a replica answering `PONG` not prove the system can revert to pre-`DEL` data?
3. Is Redis replication normally synchronous or asynchronous? How does this affect failover RPO?
4. What does `WAIT` do, and why does it not turn Redis into a distributed commit?
5. How does RPO differ from RTO? Give an example with a recovery point 30 minutes before failure.
6. How can `DEL` and `FLUSHDB` affect replicas?
7. Data is corrupted at 09:00 and discovered at 15:00; why might the 14:00 backup not help?
8. Why is a cross-region replica still not an independent backup?
9. Name at least five dimensions of independence for a backup artifact.
10. Why does a snapshot on the same Redis node's volume fail to survive volume loss?
11. Which point in time does an RDB snapshot reflect?
12. `BGSAVE` returned started. Which fields must you check before copying the file?
13. Why can snapshotting on a replica reduce primary load while still impacting the replica?
14. If a replica is in full sync/lagging, should you claim its RDB is up-to-date backup data?
15. Distinguish `rdb_bgsave_in_progress` from `rdb_last_bgsave_status`.
16. Why shouldn't you arbitrarily copy an AOF file while Redis is rewriting it?
17. What components make up multi-part AOF, and why is the manifest critical?
18. In a three-primary Redis Cluster, how many shard datasets minimum must be covered for backups?
19. Why do per-shard snapshots not form a global atomic point-in-time snapshot?
20. What risks does resharding during backups introduce?
21. What problems does Redis Sentinel solve, and what does it not solve?
22. If a replica is promoted after receiving `DEL`, does the deleted key magically return?
23. Why might a healthy RDB lack a TTL key when restored hours later?
24. For login sessions, why can resurrecting old backup data be unsafe?
25. If Redis is purely a SQL cache, when is rebuilding safer than restoring an RDB?
26. If Redis stores inventory, why can a full restore corrupt current order states?
27. A backup job reports SUCCESS right after `BGSAVE`; what verification steps are missing?
28. Why do checksums not replace restore drills?
29. Propose fields to include in a Redis Cluster backup manifest.
30. Why protect backup buckets/KMS and separate deletion permissions?
31. What constitutes proper retention when data bugs are discovered days late?
32. How does `redis-check-rdb` differ from booting an isolated Redis restore?
33. Describe the lab: `SET` key on primary, capture RDB on replica, `DEL` on primary, restore backup to read the old value.
34. Why wait for healthy `master_link_status` before snapshotting a replica?
35. In Java, if a timeout follows `INCR`, can you be sure Redis did not execute it?
36. What might a Redis Cluster client receiving `MOVED` after restore indicate?
37. What RDB/AOF compatibility and module risks come with Redis upgrades?
38. Why does rolling back Redis binaries not equal rolling back the dataset?
39. Build separate monitoring tables for replication health and backup health.
40. If a backup copied fine yet restore tests are overdue, how should alerts report it?
41. Write a runbook for accidental deletion of a critical Stream key by an app.
42. Write a runbook for complete loss of the Redis data volume.
43. Design an offsite immutable backup strategy for Redis holding sensitive data.
44. Besides loading the RDB, what factors affect RTO in a Java system?
45. When Redis is restored but SQL/Kafka did not roll back, how should inconsistency be handled?
46. Why is a replica not a backup even though it has its own `dump.rdb` file?
47. Is a backup file copied to a Docker host via `docker cp` independent of host loss?
48. In a 16,384-slot Redis Cluster, how would you record slot mapping/ownership in the backup manifest?
49. Propose backup frequencies and retention for rebuildable caches, business Streams, and sessions.
50. Write acceptance criteria to declare a Redis backup **verified recoverable**.

## 36. Technical Completion and Design Checklist

Before approving a Redis backup strategy for critical workloads, verify:

- [ ] Classified whether Redis holds rebuildable cache or unrebuildable business state.
- [ ] Defined **failover RPO**, **backup recovery RPO**, and **service RTO** requirements.
- [ ] Replicas span failure domains and replication lag/roles are monitored.
- [ ] Backup artifacts reside **outside** Redis primaries/replicas and outside protected failure domains.
- [ ] Multi-version retention covers expected bug detection delays.
- [ ] Verified `BGSAVE` completion, fresh timestamped file, checksums, and upload success.
- [ ] AOF (if backed up) is collected **consistently** per version/manifest, never copied blindly live.
- [ ] Encryption, IAM/ACL, deletion protection, and secret/KMS lifecycles are in place.
- [ ] Restore tests run on compatible Redis version/modules in an **isolated** environment.
- [ ] Verified key types, TTLs, Streams/groups, Java serializers, and data invariants.
- [ ] For Cluster, captured snapshots/manifests for all primary shards plus cross-shard reconciliation.
- [ ] For Sentinel/Cluster, tested HA reconnects and post-restore readiness.
- [ ] Upgrade/rollback plans include a verified **pre-change** backup checkpoint.
- [ ] Alerts track **last verified recoverable backup**, not just cron exit codes.
- [ ] Runbooks distinguish selective restore, full restore, or rebuild based on fault scope.
- [ ] Production actions have clear ownership, approvals, and cutover plans.

**Remember:** **A replica maintains availability by tracking current data; an independent backup preserves a historical recovery point stored, protected, and tested separately.** Commands like `DEL`/`FLUSHDB` or bad overwrites typically replicate to replicas, so Sentinel/Cluster failover will not bring back old data. RDB/AOF sitting on the Redis node itself is **persistence**, not yet an offsite backup. Capture artifacts at clear checkpoints, wait for `BGSAVE` completion, copy to storage isolated by failure domain and deletion permissions, keep multiple versions, verify checksums, and **restore in an isolated environment**. For Cluster, cover every shard and handle cross-shard consistency; with Java/SQL/Streams, reconcile state post-recovery. Before upgrading, have **verified backups and a compatible rollback plan**. Claim recoverability only after proving **accurate data, working applications, and acceptable RPO/RTO**.
