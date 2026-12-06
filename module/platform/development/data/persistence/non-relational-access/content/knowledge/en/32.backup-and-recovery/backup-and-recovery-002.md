# Distinguishing Availability Replicas from Recovery Backups

Suppose a Java service stores orders in a three-node MongoDB replica set. When one node fails, the application fails over to the remaining active nodes and keeps serving: this is **high availability (HA)**. However, if a buggy deployment accidentally deletes all orders, the delete command is also replicated to the other nodes. Three consistent copies of **deleted** data do not help recover the original orders. That is why **independent backups** and a **restore/recovery** procedure are required.

Within the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, this lesson distinguishes replicas for availability from backups for recovery. The context is a Java application accessing NoSQL systems including **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column), and **Neo4j** (graph), while maintaining data correctness across hardware failures, application bugs, misconfigurations, infrastructure region outages, or malicious actions.

## 1. Two Mechanisms Serving Two Different Goals

### 1.1. Availability Replicas: Replication

**Replication** creates and maintains multiple copies of data within an active topology. Depending on the engine, it enables failover, read distribution, node or datacenter fault tolerance, and contributes to durability. Replicas are updated continuously or via asynchronous/synchronous mechanisms defined by the engine.

Key realities to understand correctly:

- Replicas usually reside within the **same administrative domain and operational lifecycle** as the source data. Valid mutations—including accidental deletions or corrupt writes—can propagate.
- Replica count alone does not guarantee every write is durable: one must understand write concern, consistency level, quorum, acknowledgment, and failover per engine.
- Replicas can experience **replication lag** or not yet reflect recent values; replication lag is a freshness issue, not a versioned history capable of arbitrary point-in-time recovery.
- A secondary temporarily holding an older record for a few minutes does not make it a "safe backup": it can catch up and apply the deletion at any moment.

### 1.2. Recovery Copies: Backup

A **backup** is a preserved copy of data at an intentional timestamp or set of recovery points, together with the metadata and artifacts required to restore it. Backups must be governed by retention duration, access permissions, integrity, failure scope, and restore procedures, typically separated from the live operational system.

Common forms:

| Mechanism | Contents Saved | What It Suits | Limitations |
| --- | --- | --- | --- |
| **Full backup** | Entire dataset at the backup point | Relatively simple baseline recovery | Time- and storage-intensive |
| **Incremental backup** | Only changes since a defined baseline | Reduces redundant backup data | Requires complete chain of copies and metadata to restore |
| **Consistent snapshot** | Data state image at an appropriate logical point | Fast checkpoint recovery | Must ensure consistency across nodes/shards and application data |
| **Log/archive + base backup** | Baseline copy plus continuous change logs | Can support point-in-time recovery (PITR) if supported by tooling | Logs must be complete, continuous, same scope, and match the baseline |
| **Logical data export** | Documents, records, graphs, or schema-level objects | Data migration/inspection, selective scoping | May lack operational state, metadata, or single-point consistency unless coordinated |

**Having backup files does not mean you can restore.** Only treat a backup as usable once integrity, decryption keys, metadata, matching tool versions, and a test restore procedure have been proven.

### 1.3. Data Flow and Recovery Path Diagram

~~~text
                      Continuous Operation (HA)

Java application -----> Database primary / node A
                              |
                              |   \__ replicate --> Replica C
                              +------ replicate --> Replica B

              Erroneous operations can also replicate
                              |
                              v
                    Policy-driven backup
                              |
               +--------------+------------------+
               |                                 |
         Backup at T0                      Backup at T1
               |                                 |
               +--------> Independent backup <---+
                              repository
                                  |
                           Verify / restore
                                  |
                                  v
                        Recovery environment
                       (isolated for verification)
~~~

The diagram above illustrates a primary–replica model. Cassandra does not operate with a single fixed primary, and Redis Cluster/Neo4j clusters have their own characteristics. What stays constant is that **operational replicas do not replace backups for rolling back data**.

## 2. Comparing by Goal, Failure Boundary, and Control

| Criterion | Replication / HA | Backup / Recovery |
| --- | --- | --- |
| Primary purpose | Keep service running when members fail, reduce downtime | Restore data/state from a trustworthy point |
| Freshness | Typically close to source data; lag depends on engine | Older, determined by backup, snapshot, and log archive schedules |
| Accidental delete / corrupt write | Can propagate to all replicas | Can restore from a pre-incident point if a suitable copy exists |
| Single-node hardware failure | Replicas can take over if topology permits | Usually not the fastest recovery path |
| Logic corruption, bad schema | Corrupt records can replicate | Can revert to clean data or restore selectively |
| Entire cluster/region loss | Survives only if replication truly spans beyond that failure scope | Backups in an independent failure domain enable cluster recreation |
| Intrusion / ransomware defense | Can be deleted/modified using the same admin identity | Immutable or isolated backups with separated permissions limit damage |
| Selectable timestamps | Usually no arbitrary rollback history | Snapshots and PITR allow choosing points within retention limits |
| Evaluation method | Failover testing, quorum health, availability, consistency | Restore drills, actual RPO, actual RTO, checksums, business validation |

A mature system needs **both** when data matters: replication minimizes outage during node failures; backups enable recovery when data state or an entire infrastructure domain is no longer trustworthy.

## 3. Choosing Solutions by Failure Scenario

Evaluate capabilities by **failure scenario** before naming tools:

| Scenario | What Can HA Replicas Do? | What Is Needed from Backups? |
| --- | --- | --- |
| One node dies, others healthy | Failover / serve reads and writes via other members per topology and consistency | Still retain backups to guard against cluster-level data loss |
| Availability zone outage | Can keep operating if replicas/quorum span zones | Independent backups if multiple zones fail or topology cannot cope |
| Accidental collection/table drop | Drop command can replicate | Restore from before the drop, possibly selective restore |
| New app deployment writes malformed format | Corrupt data can spread across replicas | Restore clean data version and/or apply events to repair |
| Multiple members lost simultaneously | May lose quorum, unable to serve writes | Build a new cluster from valid backups, then sync related data |
| Compromised admin credential deletes data | Replicas sharing credentials/workflows are equally exposed | Immutable backups, separated permissions, protected decryption keys |
| Network partition to one replica | Remaining replicas may serve, though data freshness shifts | Backups remain necessary even after network recovery |
| Data corruption undetected for weeks | Replicas hold the same bad data | Retention must be long enough with a clean recovery point |

In particular, **backups stored on the same host and under the same admin account as production** can be lost alongside production. Review real failure boundaries: another cluster in the same region may not survive a regional outage; snapshots locked under the same admin identity may not be safe if that account is compromised.

## 4. RPO, RTO, and Replica Lag Are Distinct Concepts

### 4.1. Definitions

- **RPO (Recovery Point Objective)** is the maximum acceptable data loss, measured as the time gap between the incident and the recovered data point. For example, a 15-minute RPO means aiming to lose at most 15 minutes of updates within the defined system scope.
- **RTO (Recovery Time Objective)** is the maximum target time to restore a function to an acceptable state after disruption. RTO covers detection, decision, infrastructure provisioning, data loading, log replay, validation, and defined traffic cutover.
- **Replication lag** is the delay between replicas as measured by the engine; it neither defines backup RPO nor equals RTO.
- **Actual measured RPO/RTO** in drills or incidents can be **higher than targets**. Report targets and actual results separately.

Illustrative timeline:

~~~text
10:00       10:15       10:30       10:45       11:00       11:20
  |-----------|-----------|-----------|-----------|-----------|
  Snapshot A              Snapshot B          Incident     Service restored
                          ^                      ^
                    Recovery point       Data newer than point B

If only the 10:30 snapshot is valid:
  + Actual RPO at the 11:00 incident = 30 minutes.
  + Actual RTO if restored at 11:20 = 20 minutes.
~~~

Actual RPO must be calculated from the **latest write point actually recoverable**, not simply the timestamp of a "backup succeeded" job. If the 10:45 job produced an incomplete file or cannot be decrypted, it cannot be used to claim a 15-minute RPO. With continuous log archiving and PITR support, recovery can reach closer to 11:00; verify how far logs actually shipped to the protected repository.

### 4.2. Recovery Time Components

One way to budget RTO:

~~~text
Actual_RTO =
    detection_and_decision_time
  + environment_preparation_time
  + download_and_restore_time
  + log_replay_or_index_rebuild_time
  + data_and_application_validation_time
  + traffic_cutover_time
~~~

Phases sometimes run in parallel, so this formula is a **planning model**, not always mechanical addition; final RTO runs from incident start until the service meets defined criteria. For large backups, data transfer throughput, networking, and index creation can dominate total time even when the restore command starts quickly.

### 4.3. Target Selection Example

Proposed order system (illustrative figures):

| Data | Target RPO | Target RTO | Handling Direction |
| --- | --- | --- | --- |
| Confirmed orders | 5 minutes | 60 minutes | Baseline backup + change history/PITR when engine and tooling support it |
| Rebuildable Redis product cache | 24 hours or no cache recovery required | 15 minutes to re-enable read path | Warm cache from primary data source |
| Application release config | 1 hour | 30 minutes | Git/artifact/config backups and re-provisioning workflow |
| Recommendation graph data | 2 hours | 4 hours | Backup or regenerate from source, verifying consistency during rebuild |

These are **hypothetical values for design practice**, not standard benchmarks for every organization. Approved RPO/RTO must reflect business needs, data classes, and actual resources; you cannot promise a 15-minute RTO if restore drills consistently take 90 minutes.

## 5. MongoDB, Redis, Cassandra, Neo4j: How Operational Replicas and Backups Differ

### 5.1. MongoDB: Replica Sets Aid Failover; Snapshots/Logs Enable Data Recovery

**HA side:** a MongoDB replica set consists of a primary and secondaries. Based on election rules and write concerns, it can elect a new primary if the old primary becomes unreachable. Depending on read preference, the Java app can read from primary or secondaries; write concern governs acknowledgment level. An erroneous delete is still written into the change stream that secondaries apply.

**Backup side:**

- You can use backup tools capable of consistent snapshots, coordinated infrastructure snapshot solutions, or managed-service backup features.
- `mongodump`/`mongorestore` suit certain logical backup or selective restore tasks. For large datasets, sharded clusters, or PITR needs, evaluate consistency/performance limits and select tools supporting the topology.
- The oplog can help produce consistent backups or perform point-in-time recovery when supported by tooling; **the oplog inside a replica set is not an independent backup**. The oplog has bounded retention and does not replace baseline backups.
- For a **sharded cluster**, consistency across shards and config metadata is mandatory. Arbitrarily copying one shard's data or a live data directory is insufficient for a cluster-wide recovery point.

**Example:** when a collection is accidentally dropped, the replica set can rapidly replicate the drop. The proper procedure is to select a timestamp before the drop, restore needed data from a verified backup into an isolated environment, check key collisions/referential links, and then re-ingest according to business strategy.

### 5.2. Redis: Replicas Do Not Mean Recoverable Historical Versions

**HA side:** Redis replication lets replicas follow a primary; Redis Sentinel or Redis Cluster (depending on setup) aids failure detection and role transition. Replication is normally asynchronous, so some client-acknowledged writes can be lost during failover; durability policies must be designed and measured separately.

**Persistence/backup side:**

- An **RDB snapshot** is a point-in-time image depending on schedule and storage; updates between snapshots can be lost when restoring from a prior image.
- **AOF (append-only file)** logs mutation operations per persistence config; durability depends on fsync mode, rewrite behavior, and failure mode. Local AOF helps with restart/crash recovery, **not automatically as an independent, immutable backup**.
- To keep Redis backups, copy RDB/AOF safely via supported procedures to an independent storage domain, then test restoring. Never arbitrarily copy files being actively mutated.
- Redis acting as a cache may **not require restoring stale cache** if origin data suffices and warm-up exists. Redis serving as a primary store/queue/critical session store has completely different backup, RPO, and recovery requirements.

**Example:** after a buggy deployment writes bad cache values, you can invalidate the cache and rebuild from MongoDB. But if Redis holds sessions or sole-source business data, "clear the cache to recover" causes data loss and requires dedicated runbooks and backups.

### 5.3. Cassandra: Partition Replication Is Fault Tolerance, Not Recovery History

**HA side:** Cassandra distributes partitions across replicas per replication factor and topology; reads/writes are coordinated via consistency levels. There is no single fixed primary across all partitions. Hinted handoff and repair help replicas converge under certain conditions, yet do not maintain historical versions to undo accidental deletions.

**Backup side:**

- Cassandra snapshots contain SSTable files at capture time on a node per tooling support. Restoring a **full keyspace/cluster** requires managing corresponding snapshots across nodes/token ranges alongside schemas and metadata.
- Incremental backups (if enabled) capture new SSTables per supported workflow; snapshot and incremental files must be shipped off-host per policy.
- Commitlog archiving can assist finer-grained recovery if implemented and supported by recovery tools; **never assume automatic PITR on every Cassandra cluster**.
- Capturing snapshots on individual nodes at uncoordinated times may not produce a globally consistent image for cross-partition transactions. If business logic requires cross-table/dataset consistency, design quiescing, coordination markers, or application-level reconciliation.

**Example:** writing a tombstone via an erroneous delete can spread to replicas and affect cluster-wide data. A higher replication factor will not restore deleted rows. Post-restore, verify schemas, token/partition ownership, repair/streaming, consistency levels, and actual data; avoid procedures that merely copy SSTables and declare success.

### 5.4. Neo4j: Replicas/Secondaries Aid Serving; Backups Preserve Recoverable Graphs

**HA side:** depending on version, edition, and cluster architecture, Neo4j supports server roles and transaction synchronization to enhance fault tolerance/reads. Backup mechanisms and role/metric names can vary across releases; verify against the actual deployed version.

**Backup side:**

- Use **database backup/restore or dump/load** tools suited to the edition, version, and online/offline state. Valid snapshots must include graph data and required metadata; where transaction logs are supported, manage logs and recovery points via corresponding procedures.
- If the application uses multiple databases, check per-database backup scopes, schemas/indexes/constraints, and cross-database consistency.
- Relationships, node properties, indexes, and constraints are all part of the graph contract to test post-restore. A loadable file alone does not prove traversals, unique constraints, and application queries behave properly.
- **Bookmarks and causal consistency** let application read sessions observe writes per policy; they are **not** backups or rollback history to revert a graph before deletions.

**Example:** a buggy job deletes many relationships. Replicas can receive the same changes, so you must restore the graph from a pre-incident backup and verify node/edge counts, labels, relationship types, and constraints before restoring into production.

### 5.5. Quick Engine Selection Matrix

| Engine | Key HA Mechanism | Backup Approach to Evaluate | Post-Restore Checks |
| --- | --- | --- | --- |
| MongoDB | Replica set, election, shard replication | Consistent backup with metadata, topology-appropriate snapshots, PITR when supported | Collections, indexes, documents, write concern/read path |
| Redis | Replication + Sentinel/Cluster per deployment | Protected RDB/AOF copies or cache rebuild from origin | Keys/values, contractual TTLs, read/write health, cache warm-up |
| Cassandra | Replication factor, consistency level, repair | SSTable snapshots/incrementals, schemas, commitlog archives when available | Partitions, schemas, cross-node/DC data, consistency |
| Neo4j | Cluster roles and transaction sync per version | Supported backup/dump with required logs/metadata | Nodes, relationships, indexes, constraints, queries/traversals |

Vendor documentation, tools, and command names change across versions. **Never run dump/snapshot/restore commands directly in production based solely on an illustrative snippet**; first confirm storage behavior and consistency scope for the exact engine, edition, and topology in operation.

## 6. Designing a Verifiable Data Protection Process

A backup policy must answer six questions: **what to back up, when, where, how long to keep it, who may touch it, and how recovery is verified?**

### 6.1. Defining Backup Scope

Do not back up data files alone. Depending on the NoSQL model, inventory:

1. **Primary data:** collections, tables/keyspaces, Redis keyspaces, graph databases, and data genuinely serving as source of truth.
2. **Schemas and metadata:** indexes, unique constraints, collection validators, UDTs, keyspace replication settings, shard/config metadata, or query/index definitions.
3. **Redeployment info:** driver/connection configs, DTO mappings and codecs, schema versions, Java builds, migration ordering.
4. **Secrets and permissions:** recovery info for encryption keys and credentials from a secure secrets manager; never bundle plaintext secrets casually inside backups.
5. **Recovery logs:** oplog/AOF/commitlog/transaction logs or change archives **if** recovery relies on them and retention is supported.
6. **Cross-store relationships:** business identifiers, event versions, CDC offsets, and cache/index/projection rebuild order for post-recovery reconciliation.

### 6.2. Ensuring Independence and Tamper Resistance

A common guideline is **3-2-1**: three copies of data, on two media/storage tiers, with one copy outside the primary failure domain. For stronger anti-tampering requirements, add **immutable/offline copies** and **error-free test restores**. Never mechanically count live operational replicas as "three independent backups."

Technical controls:

- Store backups in repositories with IAM/credentials separated from application and database admin accounts; restrict delete privileges.
- Use immutable retention or time locks where supported; audit both storage admin rights and retention policies.
- Encrypt in transit and at rest, test decryption, and verify key availability at recovery time.
- Verify checksums/manifests and reconcile sizes, file counts, and timestamps; detect broken backup chains.
- Audit changes to policies, permissions, and backup deletions; alert when backup jobs fail or fresh backups are missing.
- Separate production privileges from recovery environments to avoid accidentally restoring over live data.

Example manifest describing a backup set (containing no secrets):

~~~json
{
  "backupId": "orders-mongodb-2026-05-18T10-00Z",
  "engine": "mongodb",
  "sourceCluster": "orders-prod",
  "dataset": "orders",
  "schemaVersion": 12,
  "baseSnapshotTime": "2026-05-18T10:00:00Z",
  "verifiedRecoverableThrough": "2026-05-18T10:00:00Z",
  "backupKind": "coordinated-snapshot",
  "consistencyScope": "cluster",
  "encryptionKeyReference": "backup-key-ref",
  "checksumManifest": "sha256-manifest.json",
  "retentionUntil": "2026-06-18T10:00:00Z"
}
~~~

These fields are **merely an illustrative backup-management schema**, not JSON generated automatically by MongoDB. `verifiedRecoverableThrough` should only be populated with a point confirmed via tooling or test restore; never infer it from job start time. `consistencyScope` must reflect what tooling actually guaranteed, especially across multiple shards or systems.

## 7. Restore Drill Process: Proving Backups Work

The goal of a **restore drill** is to prove the system can return to an acceptable business state within RPO/RTO bounds, not just confirm a backup job returned exit code zero.

~~~text
Select scenario & RPO/RTO objectives
                  |
                  v
Select baseline backup + compatible logs + metadata
                  |
                  v
Verify checksums, access rights, and decryption keys
                  |
                  v
Restore in an isolated environment
                  |
                  v
Verify schema, counts, canaries, business correctness
                  |
                  v
Run Java app with read-only/isolated config
                  |
                  v
Measure duration, freshness, reconcile data, document report
~~~

Concrete practical steps:

1. **Pick a simulated incident point:** describe what data must be recovered, the last clean timestamp, and expected service resumption time. Use test datasets or properly anonymized data per policy.
2. **Select a valid backup set:** baseline snapshot, matching incrementals/logs, metadata/schema, engine version, and decryption keys. Prove all components are readable.
3. **Provision an isolated recovery environment:** separate network, accounts, cluster/database, endpoints, and namespaces; block production writers from touching it.
4. **Execute engine-specific restore:** track file download, import, log replay, index rebuild durations, node/replica health, and per-stage errors.
5. **Validate storage-level data:** collections/tables/keyspaces/databases present, schemas/indexes/constraints intact, sample documents/edges/rows/keys complete, no missing ranges.
6. **Validate via Java application:** use the matching or compatible driver/repository version; read known canary values, deserialize, check monetary amounts, timestamps, nested objects, and cross-store references.
7. **Business reconciliation:** transaction counts, monetary totals, payment states, order–customer links, processed event counts; do not rely solely on total record counts.
8. **Measure actual RPO/RTO:** identify last recovered record, writes requiring reprocessing, and time until service meets serving criteria; report variance from targets.
9. **Record results and refine procedures:** save manifests, test IDs, failure steps, redacted logs, measurements, approvers, and lessons learned.

### Example Canary Suite for Java Verification

Suppose a test environment holds three orders with fixed IDs written prior to the snapshot. Post-restore, the Java application can run a read-only check:

~~~java
import java.math.BigDecimal;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

// orderReader is a repository pointing to the RESTORED database in an isolated environment.
// This is an assertion snippet; fixture/integration setup provides the wiring.
Map<String, BigDecimal> expected = Map.of(
    "RESTORE-CANARY-01", new BigDecimal("19.99"),
    "RESTORE-CANARY-02", new BigDecimal("105.50"),
    "RESTORE-CANARY-03", new BigDecimal("0.01")
);

for (var item : expected.entrySet()) {
    OrderSnapshot restored = orderReader.findById(item.getKey())
        .orElseThrow(() -> new AssertionError(
            "Missing order after restore: " + item.getKey()));
    assertEquals(0, item.getValue().compareTo(restored.total()));
    assertNotNull(restored.createdAt());
    assertNotNull(restored.customerId());
}
~~~

`OrderSnapshot` and `orderReader` here are project-defined types, not built-in APIs; field mappings must match your real model. **Canaries are only one verification layer**—they do not replace full aggregate statistics, transaction log continuity, unique constraints, or cross-table/graph relationship checks.

### Testing a Logic-Error Scenario with a Clean Point

Practice in staging:

1. Write a canary dataset and mark version `v1`.
2. Take a backup at `T1` after confirming required writes are durable per contract.
3. Perform a simulated erroneous update/delete at `T2`; verify that live serving replicas reflect the mistake.
4. Restore the `T1` copy into another namespace/cluster and verify `v1` remains intact.
5. If using PITR, test restoring just before `T2` and verify valid writes between `T1` and pre-`T2` are preserved.
6. Measure recovery time and orchestrate handling events generated after the restore point per business policy.

Never run test deletions where production could be reached; restore drills must enforce strict isolation of identities, endpoints, and data.

## 8. Multi-Store Java Applications: Consistency at Recovery Time

An application might use MongoDB as the order source of truth, Redis as cache, Cassandra as an event log, and Neo4j as a customer–product relationship graph. Backing up each store at different timestamps can yield an **inconsistent system-wide state**.

Example:

~~~text
10:00  MongoDB: order O-42 = CONFIRMED
10:01  Cassandra: writes OrderConfirmed(O-42, version 7)
10:03  Neo4j: creates customer -> order O-42 edge
10:05  Redis: caches O-42 details

If restored to:
  MongoDB at 09:59
  Cassandra at 10:02
  Neo4j at 10:04
=> Cassandra and Neo4j have O-42, while MongoDB lacks the corresponding record.
~~~

There is no free "global snapshot" just because every store has its own replicas or backups. You need a testable recovery strategy:

- **Source of truth and regenerable data:** identify which store holds supreme durable data. After restoring the source of truth, clear/rebuild Redis caches or Neo4j projections from events/origin idempotently.
- **Logical milestones or watermarks:** attach explicit event versions/offsets; retain change logs long enough to replay projections to a consistent cut.
- **Retained outbox/CDC:** if used by the architecture, back up state/offsets and preserve replayability without silent drops or duplicate side effects.
- **Write freezes or coordinated snapshots:** when cross-store consistency is strict, throttle/pause writes or coordinate checkpoints, accepting latency trade-offs and evaluating specialized tooling.
- **Reconciliation and business compensation:** identify orders paid yet unrecorded, events present without projections, and whether to replay or refund/reconcile under authorized workflows.

**Note:** event replay must handle duplicates. An event may be re-emitted after restore, so Java handlers need idempotency keys, version checks, or processed-state tracking. Do not let scheduled jobs, consumers, or APIs write to a restored environment before reconciliation completes.

## 9. Misconceptions to Avoid

| Misconception | Why It Is Wrong | Proper Verification |
| --- | --- | --- |
| "Three replicas means three backups" | Replicas normally apply accidental deletes/corrupt writes too | Delete a canary in staging and watch replicas; restore from an independent backup |
| "Zero replication lag means data is protected" | Replicas may all be consistent on corrupt data | Check clean recovery points and retention |
| "Redis AOF is an immutable backup" | AOF can be rewritten, corrupted, lost with the host, or deleted | Back up independently and test restoring |
| "Per-node Cassandra snapshots equal a cluster snapshot" | Capture times are independent; multi-partition operations lack a single logical point | Test restoring a full keyspace and reconcile business data |
| "Backup succeeded means RTO is met" | Keys or logs may be missing, restore too slow, or schemas incompatible | Run timed restore drills with data verification |
| "Recovery point equals backup file creation time" | Backup might capture a different point or miss logs | Use valid metadata and canaries to determine the recovery point |
| "Only the database needs backup" | Missing configs, indexes, secrets, schemas, or projection data | Inventory dependencies and test running the app against the restored copy |
| "Putting a replica in another region gives full DR" | Corrupt writes/deletes propagate cross-region; shared credential compromise hits both | Measure failover and restore separately; keep backups outside fault/privilege domains |

## 10. Practical Lab: Designing and Proving a Recovery Plan

**Problem:** a Java service uses a MongoDB replica set for orders, Redis Cluster for caching, Cassandra for events, and Neo4j for recommendation relationships. The service must keep running when a node fails and recover order data deleted by a faulty deployment.

**Tasks:**

1. **Draw the topology:** show HA copies per engine, roles, consistency, failure domains, source data, and regenerable data.
2. **Define two incidents:** (A) one database node dies; (B) new code accidentally deletes orders. Specify at which steps replicas versus backups solve each incident.
3. **Choose target RPO/RTO:** for orders, cache, events, and graph; justify PITR vs snapshot-only, retention periods, and cost constraints.
4. **Build a backup manifest:** backup ID, engine/version, dataset, schema/config, timestamps/recovery point, checksum, storage location, decryption key, and retention.
5. **Practice restoring to an isolated environment:** pick a backup, restore it, run Java read-only canary tests, and reconcile at least three business metrics.
6. **Test accidental deletion in staging:** write and back up data, intentionally delete test data, observe replicas reflecting the change, then restore to pre-incident state.
7. **Measure and report results:** latest recoverable write timestamp, detection/restore/validation/cutover times; compare actual RPO/RTO against targets.
8. **Create a multi-store recovery plan:** order of restoring source of truth, rebuilding cache/graph, replaying events, controlling idempotency, and reopening application writes.

Report template table:

| Item | Illustrative Target | Findings to Record |
| --- | --- | --- |
| HA when one MongoDB node fails | Service recovers within 2 minutes if quorum holds | Failover duration, failed requests, any data loss |
| Order RPO on accidental deletion | ≤ 5 minutes | Latest **actually** recoverable data point |
| Order RTO | ≤ 60 minutes | Total time until read/write API meets defined criteria |
| Backup integrity | 100% of required files verifiable | Checksums, manifests, decryption keys, complete log chain |
| Data reconciliation | Zero missing canaries, exact monetary totals | JUnit/integration test results and reconciliation checks |
| Redis cache data | Rebuilt from source of truth | Cache warm-up time, hit ratio, post-recovery latency |

Durations and percentages in the table are **merely simulated exercise targets**; they do not reflect guarantees of any specific engine or system. If failover is fast yet orders are lost, report the gap between availability and durability clearly. If restore succeeds yet validation fails, do not count the system as recovered for RTO.

### Self-Check Questions

1. Why can accidentally dropping a collection on a MongoDB primary delete data on every secondary?
2. How do Redis replicas and RDB/AOF differ in purpose, failure boundaries, and data freshness?
3. Why does raising Cassandra's replication factor not create a history to recover a dropped table?
4. Can Neo4j bookmarks be used as backups? Why or why not?
5. With a backup at 10:30, an incident at 11:00, and service restored at 11:20, what are the actual RPO and RTO if no supplemental recovery logs exist?
6. Why should you not claim a 5-minute RPO solely because a backup job runs every 5 minutes?
7. If MongoDB restores to 09:59 while Cassandra already persisted an event at 10:01, how must the application resolve the mismatch?
8. What should a restore drill verify beyond document/row/key/node counts?

The core takeaway is that **replication protects service continuity; backups protect the ability to return to trustworthy data**. In a Java NoSQL architecture, both must be engineered around consistency, topology, engine limits, failure domains, and concrete RPO/RTO goals. Only through periodic **restore drills and business data verification** does a team obtain proof that its recovery plan actually works.
