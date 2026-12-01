# Log Retention Policies, Snapshot Cleanup, and Disk-Full Prevention

A three-node NoSQL cluster is serving normal traffic. Over several weeks, data grows steadily, backup snapshots accumulate, Java services write `DEBUG`-level query logs, and a stopped CDC consumer prevents source logs from reclaiming on schedule. By Monday morning, one node's disk hits 98%. The on-call engineer spots massive `commitlog` and `snapshots` directories and considers deleting the oldest files to "quickly free 100 GB."

That could be **a decision that causes data loss or destroys recoverability**. A file named "log" is not necessarily human-readable diagnostic output; it may be a write-ahead log needed for crash recovery, history required for replica/CDC catch-up, or part of an active checkpoint. A snapshot might be the last viable restore point; it may also rely on hard links or copy-on-write so its "apparent" size differs from the physical bytes actually freed upon deletion.

In the **Cluster Operations** chapter of the **Database No SQL** module, this lesson covers three tightly linked tasks:

1. Designing **log retention and rotation policies** by purpose, owner, and retention requirements.
2. Designing the **snapshot/backup lifecycle** to purge expired copies safely while preserving RPO, RTO, and recoverability.
3. **Preventing disk exhaustion** via growth measurement, forecasting, alerts, headroom, admission control, and safe runbooks.

Guidance applies to self-managed NoSQL, Kubernetes deployments, and managed services, though exact commands and deletion rules must always be checked against your specific product, version, topology, and backup policy.

> **Supreme Principle:** Never delete files directly inside a database's data directory just because they look like logs, snapshots, or temporary files. Before cleaning up anything, know **which component owns the file, whether it still participates in recovery/replication/PITR, whether a verified restorable copy exists, and which official tool/API is permitted to delete it**.

## 1. Operational Concepts to Distinguish

| Concept | Purpose | Typical owner | Safe to delete manually at will? |
|---|---|---|---|
| Application log | Records service activity, errors, and debug info | Application / log collector | Not arbitrarily; follow log policy |
| Access log | Records HTTP/proxy traffic | Gateway / proxy / log pipeline | Per retention and security rules |
| Audit log | Tracks sensitive mutations and access | Security / audit subsystem | Never while retention obligation holds |
| Slow-query / profiler log | Diagnoses slow queries | Database / monitoring | Per engine configuration |
| WAL / write-ahead log | Recovers uncheckpointed mutations | Storage engine | **No** |
| Commitlog | Protects writes before/during flush | Database engine | **No** |
| Oplog / replication history | Drives replication and change streams | Replication engine | **No** |
| CDC log / queue | Feeds downstream change consumers | Source / connector / broker | **No** until checkpoint is confirmed |
| Snapshot | Point-in-time data image | Database / backup system | Only via supported workflow |
| Backup | Recoverable copy isolated from source faults | Backup platform / operator | Per retention and restore evidence |
| Temp / compaction files | Scratch workspace for merges/rebuilds | Database engine | **No** while engine uses them |
| Tombstone / deletion marker | Preserves delete/TTL/replica semantics | Storage engine | **No** |

### 1.1. "Log" Does Not Mean One Kind of File

`app.log.2026-11-01.gz` may be an archived diagnostic log. A file under `commitlog/` may be mandatory for crash replay. Both carry the word "log," yet deletion authority and consequences are completely different.

### 1.2. Snapshots Differ from Independent Backups

A snapshot stored on the same volume/host still dies if the volume fails. Reliable disaster-recovery backups generally must copy off-host to an independent failure domain, pass integrity verification, and be proven via restore tests.

### 1.3. Disk Full Is a Symptom, Not a Root Cause

Disk exhaustion can stem from legitimate data growth, index growth, compaction debt, stale snapshots, misconfigured log retention, or stuck replication/CDC checkpoints. A lasting fix requires identifying **what is actually consuming the space**.

### 1.4. Retention Is a Data Contract

"Keep 7 days" never means blindly deleting everything older than 7 days. Each tier has its own contract: app logs 7 days, audit logs 1 year, backups per schedule, oplog per replication needs, and PITR per recovery policy.

## 2. Map of What Consumes Disk on a NoSQL Node

~~~mermaid
flowchart TD
    DISK["Filesystem / volume capacity"] --> LIVE["Live database data"]
    DISK --> IDX["Indexes / materialized views"]
    DISK --> LOGS["WAL / commitlog / translog / AOF"]
    DISK --> REP["Replication / CDC history"]
    DISK --> SNAP["Snapshots / backup staging"]
    DISK --> COMP["Compaction / flush / recovery temp"]
    DISK --> APP["App, audit and access logs"]
    DISK --> SYS["OS / container / filesystem overhead"]
~~~

### 2.1. Logical Size Is Not Physical Size

A collection holding 300 GB of logical data can consume far more disk due to indexes, replicas, versions, tombstones, WALs, filesystem overhead, or backup snapshots. Compression shrinks physical bytes; compaction/rewrites temporarily inflate them.

### 2.2. Replica Count Does Not Multiply Usable Capacity

Three copies of a dataset do not yield triple usable capacity. In a replicated cluster, each replica holds its share of data plus its own logs and snapshots.

### 2.3. OS Disk and Data Volume May Be Separate

`/var/log`, the container writable layer, `/var/lib/db`, backup staging, and mounted object-store gateways can live on distinct filesystems. Always check **which exact mount/volume** crossed the threshold.

### 2.4. Physical Disk Can Still Grow After Users Delete Records

TTLs/tombstones, delayed compaction, retained snapshots, and lagging replicas prevent immediate space reclamation. Logical deletes never guarantee instant physical disk shrinkage.

## 3. Retention Policies Start from Recovery Objectives

Before picking a day count, answer:

- If a node crashes today, which logs must be replayed?
- How long may a replica or CDC connector lag?
- Is point-in-time recovery (PITR) to an arbitrary past timestamp required?
- What RPO and RTO has the business approved?
- What legal, forensic, or dispute obligations govern audit/security logs?
- Which backups are full, incremental, base snapshots, and dependency chains?
- Which regions/tenants store data here, and do they carry distinct retention or erasure rules?

### 3.1. RPO

**Recovery Point Objective** defines maximum acceptable data loss in time. For instance, a 15-minute RPO is a target; taking snapshots every 24 hours **does not satisfy** that requirement without log/PITR or replication covering the gap.

### 3.2. RTO

**Recovery Time Objective** defines maximum acceptable recovery duration. Having 30 snapshots does not prove a 30-minute RTO: you must measure locating copies, downloading, restoring, rebuilding indexes, replaying logs, and validating data.

### 3.3. Layered Retention

Never apply one `retentionDays=7` knob across app logs, audit logs, snapshots, oplogs, CDC, backups, and security incidents. Each layer has its own purpose and owner.

### 3.4. Data Lifecycle Differs from Recovery Lifecycle

An Order session TTL might be 30 days while backups keep history under a separate policy. Deleting from primary does not instantaneously purge backups, replicas, or object storage; design lifecycle and erasure policies accordingly.

## 4. Application Logs: Safe to Bound by Time and Size

Java services typically write via Log4j 2, Logback, an SLF4J facade, or container/runtime logging.

### 4.1. File Rotation

Instead of letting a single `app.log` grow forever, configure time- and size-based **rolling**. Closed archives can be compressed and purged per retention within the application's owned path.

### 4.2. Cap Total Footprint

Day-based retention fails if an error loop spikes log volume 100×. Enforce a **total size cap** and prioritize retaining actionable diagnostic logs rather than turning on `DEBUG` everywhere.

### 4.3. Log Levels

`DEBUG`/`TRACE` on every request or payload drives disk I/O, ingestion bills, and PII leaks. Stick to sensible log levels and sampling normally; during incidents, enable scoped, time-bounded debug flags with automatic revert.

### 4.4. Structured Logging

Structured JSON/fields (`requestId`, `operation`, `outcome`, `latency`, `instance`, `tenantTier`) support search without dumping full payloads. Never log passwords, tokens, raw queries with PII, full documents, or secrets.

### 4.5. Never Confuse App Logs with Database Engine Logs

An application owns `/var/log/myapp` and its rolling policy. It **must never** claim authority to delete files inside MongoDB/Cassandra/Redis data directories.

## 5. Logback Example: Time + Size Rolling

Configuration example for **application logs** of a Java service—never for database data/WAL:

~~~xml
<configuration>
    <appender name="FILE" class="ch.qos.logback.core.rolling.RollingFileAppender">
        <file>logs/application.log</file>
        <rollingPolicy class="ch.qos.logback.core.rolling.SizeAndTimeBasedRollingPolicy">
            <fileNamePattern>logs/application.%d{yyyy-MM-dd}.%i.log.gz</fileNamePattern>
            <maxFileSize>100MB</maxFileSize>
            <maxHistory>7</maxHistory>
            <totalSizeCap>4GB</totalSizeCap>
        </rollingPolicy>
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="FILE"/>
    </root>
</configuration>
~~~

These thresholds are **illustrative**, not production recommendations. Verify your Logback version and filesystem permissions; in Kubernetes, many stacks prefer `stdout`/`stderr` collected by a log agent rather than rolling files on a container writable layer.

### 5.1. `maxHistory` and `totalSizeCap`

`maxHistory` caps archive age under the rolling policy; `totalSizeCap` adds an aggregate archive ceiling. Neither replaces centralized security/audit retention.

### 5.2. App Restarts and Active Files

Rolling policies manage their own lifecycles. Never `rm` an actively open log file—the process keeps holding the file descriptor and consuming disk blocks until closed.

### 5.3. Security Audit Logs Need a Separate Pipeline

Security audit logs may need shipping to immutable/controlled storage before local rotation. Never lump audit logs under debug-log size caps when retention is mandatory.

### 5.4. When the Log Collector Stalls

Appenders and agents need bounded queues, backpressure, or explicit fallback policies—never let in-memory or on-disk log queues grow unbounded and crash the main application.

## 6. Access Logs, Audit Logs, and Slow-Query Logs

| Type | Goal | Notes |
|---|---|---|
| Access log | Who called the API, when, status, latency | Can grow huge at high RPS |
| Audit log | Who mutated/deleted data, permissions, config | Needs integrity and policy retention |
| Slow-query log | Which queries ran slow, plans/costs | Leaks sensitive data if logging raw queries |
| Error log | Incidents, retries, stack traces | Avoid logging millions of identical errors |
| CDC processing log | Connector progress, retries, DLQ | Does not replace actual CDC event retention |

### 6.1. Sampling Slow Queries

Logging every slow query makes an incident worse when *every* query slows down. Use thresholds, sampling, aggregated query shapes, and bounded output.

### 6.2. Sensitive Data

Queries often filter by email or account number; raw query text in logs can violate data minimization. Redaction and access controls belong in log design.

### 6.3. Never Delete Audit Logs Just Because a Volume Turned Red

Where audit retention is mandatory, offload safely, confirm durable delivery, and obtain owner approval before purging local copies.

### 6.4. Container Logs Vanish When Pods Die

Container `stdout` and ephemeral writable layers are not durable archives. Use centralized collection with pipeline reliability controls when forensic traceability is required.

## 7. WAL, Commitlog, Oplog: Database-Managed "Logs"

A storage engine writes mutations to a log first for crash replay; only once data files and checkpoints are safe does the engine decide which log segments may be reclaimed.

~~~mermaid
flowchart LR
    WR["Client write"] --> WL["Durable log / WAL"]
    WL --> MEM["In-memory state"]
    MEM --> FL["Flush / checkpoint"]
    FL --> DATA["Persistent data files"]
    DATA --> REC["Engine-managed log reclamation"]
~~~

This diagram shows the common concept without claiming every NoSQL engine uses identical ordering or ACK semantics.

### 7.1. Never Delete WAL Files While the Database Is Running

Doing so breaks crash recovery, loses uncheckpointed writes, corrupts state, or prevents the node from restarting. Use official vendor tools/APIs only.

### 7.2. Flushed Does Not Automatically Mean Safe to Delete

Replication, change streams, PITR, and checkpoint dependencies may retain history longer. Reclamation timing belongs to the engine, not a `find old files` script.

### 7.3. Full Disks Can Block Flushing

Without space to flush, the engine cannot free log segments, creating a deadlock. Provision headroom for **temporary work and recovery**, not just live data.

### 7.4. Log Retention Is a Correctness Concern

Shrinking oplog or CDC windows can strand lagging replicas or consumers. Any change must weigh lag, RPO/PITR, and rebuild/rebootstrap plans.

## 8. MongoDB: Oplog, Journaling, and Backups

MongoDB uses a storage-engine journal and a replica-set **oplog**; behavior, sizing, and retention depend on version, configuration, and deployment.

### 8.1. The Oplog Powers Replication and Change Streams

Secondaries and change-stream consumers depend on sufficient history to catch up. If lag exceeds the oplog window, initial sync or rebootstrap may be required instead of a simple reconnect.

### 8.2. The Oplog Is Not an Application Log to Rotate

Never enter `mongod`'s data directory to delete journal files or "old files" inside the storage engine. Monitor server metrics and use MongoDB configuration mechanisms rather than arbitrary filesystem edits.

### 8.3. Consistent Snapshots

MongoDB filesystem snapshots must align with the engine's crash-consistency and backup procedures, sharding topology, and journaling. Snapshotting an arbitrary volume at an arbitrary instant does not guarantee a cluster-consistent backup.

### 8.4. `db.stats()` Is Not Total Disk Accounting

Collection and storage stats omit certain engine files, snapshots, and filesystem metadata; track both DB-level and volume-level metrics.

### 8.5. Managed MongoDB

In managed deployments, the provider handles journaling and snapshots; operators use supported backup-retention/storage APIs, alerts, and capacity controls rather than requesting shell access to clean disks.

## 9. Cassandra / ScyllaDB: Commitlogs and Hard-Link Snapshots

Cassandra/ScyllaDB rely on commitlogs, SSTables, compaction, and snapshots per configuration and version.

### 9.1. Commitlog

The commitlog protects mutations prior to flushing. Never delete commitlog segments manually to free space; the engine decides which segments remain needed for recovery.

### 9.2. Snapshots Can Rely on Hard Links

In many Cassandra setups, SSTable snapshots use hard links, creating an instant point-in-time image without duplicating all bytes upfront. However, **when live SSTables are compacted or deleted**, snapshots retain references to the old blocks, preventing disk usage from dropping.

### 9.3. Snapshot Sizes Are Easily Misread

`du` across multiple hard-linked paths counts shared blocks differently depending on flags and filesystems. A snapshot's "logical" size does not equal the physical bytes freed by deleting that single snapshot.

### 9.4. Clean Up Only via Database Tools

Use only snapshot listing and clear commands supported by your Cassandra/ScyllaDB version and approved by backup policy. Never delete snapshot directories via custom scripts without verifying ownership and backup dependencies.

### 9.5. Compaction Needs Scratch Space

Compacting large SSTables requires room to write new SSTables before reclaiming old ones. With only a few GB free, the engine may fail to compact or reclaim space even after logical deletes.

## 10. Redis: RDB, AOF, Rewrites, and Persistence Budgets

Redis persistence options include RDB snapshots and Append Only Files (AOF), depending on version, config, and whether Redis acts as a cache or a source of truth.

### 10.1. RDB Snapshots

RDB writes a point-in-time image of data. Forking/copy-on-write and writing the new file create **temporary memory and disk spikes** that require headroom.

### 10.2. AOF

AOF logs write operations per persistence semantics; the file grows until rewritten/compacted. Never delete an active AOF file to "save space"—doing so breaks restore capability.

### 10.3. Rewrites and Free Disk

AOF rewrites build new files while the old file stays on disk. On a nearly full disk, rewrites can fail and worsen disk pressure.

### 10.4. Cache Redis Differs from Authoritative Redis

A rebuildable Redis cache has very different recovery policies than a Redis instance storing sole business state. Never apply identical retention/durability rules to both roles.

### 10.5. Logical Deletes Do Not Free Everything Instantly

Key expiration/eviction, allocator fragmentation, AOF rewrites, and filesystem reclamation run on different timelines. Monitor memory, RDB/AOF, and disk usage separately.

## 11. Elasticsearch / OpenSearch and Engine-Owned Files

Search engines maintain index segments, translogs, merges, snapshots, and shard replicas.

### 11.1. Segment Merges Need Disk Headroom

During merges, engines write new segments before deleting old ones. On a nearly full disk, merges and shard relocations stall, prolonging disk pressure.

### 11.2. Disk Watermarks

Clusters enforce shard-allocation limits and write blocks when crossing configured disk watermarks depending on product/version. Track watermarks and recovery plans—not just a raw `df` percentage.

### 11.3. Never Delete Index Directories from the Filesystem

The engine maintains metadata, checksums, shard states, and logs. Deleting underlying files causes corruption/inconsistency. Index deletion is **business data deletion** via authorized APIs, not temp-file cleanup.

### 11.4. Snapshot Repositories

Snapshots often share incremental segments; delete snapshots only through repository APIs so reference counting and cleanup stay accurate. Never purge objects inside a snapshot repository using arbitrary bucket lifecycle rules.

### 11.5. Managed Search

Managed search services impose their own watermark alarms, autoscaling, and storage constraints. Use supported controls rather than assuming host filesystem access.

## 12. DynamoDB / Cosmos DB and Managed Service Boundaries

### 12.1. There Is No "Log Directory" to Clean Up

In managed DynamoDB or Cosmos DB, users have no host data-directory access. Storage policies operate through TTL, backups, PITR, retention settings, throughput, account quotas, and service APIs.

### 12.2. Track Data Growth and Cost

Storage size, index/backup consumption, RU/RCU/WCU usage, logical partition caps, TTL behavior, and billing still matter even without `df`.

### 12.3. PITR Must Be Enabled Deliberately

Never assume "managed" means PITR is automatically on, retention is infinite, or restores are instant. Verify account/table/container configs and practice restores.

### 12.4. TTL Does Not Replace Backup Retention

TTL expires live items per API semantics; backup/PITR history has its own retention and lifecycle. Never promise complete erasure from backups using TTL alone.

### 12.5. Service Limits Go Beyond GB

Applications can hit throughput throttling, per-item/per-partition caps, backup storage charges, or API quotas long before reaching account-wide storage limits.

## 13. Snapshots: Definition and Consistency

A **snapshot** is a data image at a logical or physical point per engine or storage-layer mechanics. Types include:

| Type | Reference mechanism | What to verify |
|---|---|---|
| Engine logical snapshot | DB checkpoints/exports data | Transaction/replication consistency |
| Filesystem/block snapshot | Copy-on-write or volume snapshots | Crash consistency across volumes |
| Incremental snapshot | Stores deltas relative to base | Dependency chain |
| Hard-link snapshot | Points to existing data files | Reference counts and reclamation |
| RDB / image file | Serializes state at a point | Temp bytes and restore semantics |
| Object-storage backup | Off-host upload | Upload verification and permissions |

### 13.1. Quiesced Snapshots Differ from Active-Write Snapshots

Application-consistent snapshots coordinate checkpoints across components; snapshots taken under live writes may only be crash-consistent and require WAL replay.

### 13.2. Multi-Node Is Not Automatically Cluster-Consistent

Snapshotting nodes one by one at different timestamps does not capture a cluster-wide transactional point. Match consistency to product backup protocols, transaction scope, and topology.

### 13.3. A Snapshot Is a Point, Not Default PITR

A 00:00 snapshot does not allow restoring to 13:47 unless you also retain the continuous change/log history and replay tooling.

### 13.4. Local Snapshots Can Die with the Node

Cloud volume snapshots may live off-volume depending on provider, yet hard-link snapshots inside the data volume offer zero protection against volume/host loss. Map failure domains clearly.

### 13.5. Only a Restore Proves a Backup's Value

A completed backup job does not prove readability or app compatibility after restore; verify checksums, versions, and full restore drills.

## 14. Hard Links and Copy-on-Write Complicate Capacity Math

A hard-linked SSTable snapshot:

~~~text
data/live/SSTable-A
data/snapshots/2026-11-01/SSTable-A

Both paths may point to the same inode/bytes.
~~~

### 14.1. When a Snapshot Is First Created

Files are only linked by reference, adding almost zero extra data bytes even though `ls -l` shows full file size on both paths.

### 14.2. When Compaction Replaces an SSTable

Live data moves to a new file while the snapshot pins the old file; old bytes stay allocated. Snapshot retention now directly inflates disk usage.

### 14.3. Never Sum Path Sizes as Physical Disk Usage

Counting hard-linked files twice can make "logical snapshot size" exceed physical disk used. `df` and filesystem counters show real capacity; `du` and DB snapshot metadata help attribute causes.

### 14.4. Deleting One Snapshot May Free Less Than Expected

When multiple snapshots reference the same file, deleting one frees zero bytes until every remaining reference is removed.

### 14.5. Copy-on-Write (CoW) Snapshots Behave Differently

CoW volume snapshots retain old blocks as live data mutates. Incremental storage grows with write churn and retention duration, not merely logical dataset size.

## 15. Designing the Snapshot Lifecycle: Create, Verify, Offload, Expire

~~~mermaid
flowchart TD
    REQ["Backup policy / RPO"] --> CREATE["Create supported snapshot"]
    CREATE --> CHECK["Validate integrity + manifest"]
    CHECK --> COPY["Copy to independent backup destination"]
    COPY --> VERIFY["Verify completed upload / restore eligibility"]
    VERIFY --> CATALOG["Register in backup catalog"]
    CATALOG --> KEEP["Retain under policy + legal holds"]
    KEEP --> EXPIRE["Expire with dependencies checked"]
    EXPIRE --> CLEAN["Delete using supported API"]
    CLEAN --> MON["Reconcile actual reclaimed capacity"]
~~~

### 15.1. Define What "Backup SUCCESS" Means

Success is never just exit code 0; it requires complete files/segments/metadata, manifests, encryption, retention, dependency tracking, and durable storage confirmation.

### 15.2. Local Snapshots Are Often Only Staging

If snapshots exist solely for object-storage upload, purge local copies only once upload is verified, checksums/manifests match, and the backup catalog confirms zero remaining local dependency.

### 15.3. Legal Hold Copies

Retention-expiration jobs must never delete snapshots or backups under legal hold, incident investigation, or policy exceptions.

### 15.4. Delete Snapshots Only via Supported Tools/APIs

This keeps engine and backup catalog state consistent. Never run out-of-band filesystem scripts unknown to the engine.

### 15.5. Measure Again After Deletion

Inspect physical free disk, inode counts, snapshot catalogs, and restore coverage—never trust a UI's "estimated space freed."

## 16. Full Backups, Incremental Backups, and Dependency Chains

Suppose:

~~~text
Sunday: full F1
Monday: incremental I2 (depends on F1)
Tuesday: incremental I3 (depends on F1 + I2)
Wednesday: incremental I4 (depends on prior chain)
~~~

### 16.1. Never Delete a Base While the Chain Depends on It

Deleting `F1` renders `I2–I4` unusable if the format requires the base. Backup engines/catalogs must enforce dependency-aware retention.

### 16.2. Synthetic Fulls or Consolidation

Some tools build consolidated/synthetic full backups to retire old chains. Perform this only via supported APIs followed by restore verification.

### 16.3. Long Chains Hurt RTO

Restoring a full backup plus 100 incrementals can take far too long even if RPO looks good. Schedule full/base backups from measured restore times.

### 16.4. Check Dependencies per Tenant and Region

One backup may span multiple tenants or regions with distinct policies. Never apply blanket bucket-expiration rules without verifying ownership and retention rules.

### 16.5. Repository Integrity

Backup repositories track manifests, ref counts, checksums, and metadata; never purge individual objects using storage lifecycle rules incompatible with the backup engine.

## 17. Restore Tests: Prerequisite for Trusting Retention

A trustworthy backup program periodically runs restores in an isolated environment.

### 17.1. Verify Data Integrity

Row counts are not enough; check checksums/manifests, sample domain invariants, index/query consistency, and replay markers.

### 17.2. Verify Startup and Usability

Test engine version/config compatibility, auth/keys, indexes, schema migrations, replica setup, and app compatibility. Backup bytes without the right decryption key are useless.

### 17.3. Measure Real RTO

Include provisioning storage, fetching snapshots, restoring, replaying logs, rebuilding indexes, verifying, and cutting over traffic—not just file copy time.

### 17.4. Measure RPO

Pick a test timestamp, reconcile writes ACKed before that cutoff, and verify lost/duplicate outcomes against policy. PITR is never just picking a timestamp in a UI.

### 17.5. Test Across Failure Domains

Node loss, volume corruption, region outages, accidental deletes, and logical corruption impose different needs. Local snapshots do not cover all of them.

## 18. PITR and Log Retention Depend on Each Other

**Point-in-time recovery** normally combines a baseline backup/snapshot with continuous change history up to the target time.

~~~text
Snapshot S at 00:00
Change history 00:00 -> 14:00
Restore target 13:45

Needs S + a complete, applicable chain of changes
through 13:45.
~~~

### 18.1. Never Delete Logs Needed for PITR

If policy promises 7-day PITR yet an operator trims logs/CDC after 12 hours, the recovery window is broken.

### 18.2. Replication Lag Needs History Too

A disconnected replica needs enough oplog/stream history to catch up. If history rolls off, it requires an expensive initial sync/reseed that loads surviving nodes.

### 18.3. CDC Consumers Have Retention Windows

A stopped consumer can lose its resume point. If source logs roll off, fall back to snapshot/bootstrap + change-feed watermarks—never raise log retention infinitely without sizing disk.

### 18.4. Balancing RPO and Capacity

Longer history improves recovery at higher storage cost. Offload recovery history to cheaper tiers where supported rather than blindly deleting source logs.

### 18.5. Expose the "Earliest Restorable Point"

A backup dashboard should show the oldest timestamp actually restorable given intact chains and logs—not merely a count of snapshots.

## 19. How TTL, Tombstones, and Compaction Affect Disk Policy

A 30-day NoSQL TTL does not mean bytes return to the OS on day 30.

### 19.1. Logical Expiry

Expired records disappear from query results while the storage engine retains metadata/tombstones for consistency.

### 19.2. Physical Reclamation

Compaction, GC, or background sweeps reclaim bytes later; timing depends on replication/repair, engine internals, and config.

### 19.3. Replica Safety

Purging tombstones too early in some engines lets stale replicas resurrect deleted data. Never delete engine files manually to "free space faster."

### 19.4. Compaction Amplification

While writing new SSTables/segments, disks hold both old and new bytes simultaneously. Reserve sufficient headroom for compaction to complete.

### 19.5. Retention Policies Must Account for Write Rate

A 7-day table ingesting 50 GB/day has a completely different footprint than one ingesting 1 GB/day; factor in write amplification and snapshot pins.

## 20. Forecasting Disk Exhaustion from Growth Rates

Let:

\[
C = \text{physical volume capacity},\quad
U(t) = \text{used bytes at time }t.
\]

Free space:

\[
F(t) = C-U(t).
\]

To preserve a **safety reserve** of \(H\) bytes under average net growth \(g>0\) bytes/day, time until hitting the safety reserve:

\[
T_{\text{to headroom}} \approx \frac{F(t)-H}{g}.
\]

This is a **linear estimate** over the observed window—real growth rates can accelerate.

### 20.1. Calculation Example

2,000 GB volume, 1,600 GB currently used, 200 GB reserve target, 40 GB/day net growth:

~~~text
Free now = 2,000 - 1,600 = 400 GB.
Free above reserve = 400 - 200 = 200 GB.
Time to reserve threshold = 200 / 40 = 5 days.
Time to physical full (naive) = 400 / 40 = 10 days.
~~~

The actionable milestone is **5 days to the reserve threshold**, not 10 days to 100% full.

### 20.2. Net Growth Differs from Ingest Rate

Ingesting 100 GB/day while deletes/compaction reclaim 60 GB/day yields 40 GB/day net growth. However, if compaction stalls, reclamation drops to zero and net growth jumps to 100 GB/day.

### 20.3. Periodic Peak and Snapshot Spikes

If weekends need 150 GB extra for snapshot builds or rewrites, a 40 GB/day net forecast misses the spike. Reserves must cover transient peaks.

### 20.4. Distinguish Bytes from Percentages

20% free on a 100 GB volume is 20 GB; on a 10 TB volume it is 2 TB. Pair percentage thresholds with absolute byte requirements matching compaction and workload needs.

### 20.5. Forecast by the Tightest Node

The smallest or fullest node triggers the incident. Cluster averages never replace per-volume, per-shard, and per-AZ forecasts.

## 21. Purposeful Headroom Sizing

A guiding formula:

\[
H_{\text{required}}
\ge
H_{\text{compaction}}
 + H_{\text{backup staging}}
 + H_{\text{rebuild/rebalance}}
 + H_{\text{burst}}
 + H_{\text{OS/filesystem}}.
\]

Components may overlap or occur simultaneously; size headroom for **plausible concurrent peaks**, rather than blindly summing every theoretical maximum or ignoring overlaps.

### 21.1. Compaction / Merges

Reserve space for writing new SSTables/segments before old ones unlink, sized by compaction strategy and file sizes.

### 21.2. Backup Staging

If snapshots compress or stage locally on the same volume before upload, budget that temporary space—or move staging to a dedicated volume if supported.

### 21.3. Rebalancing and Node Loss

When a node fails, surviving nodes absorb redistributed replicas/shards and need room to store them.

### 21.4. Bursts and Retries

Flash sales, batch imports, or retry storms can spike write rates abruptly. Size headroom for degraded periods too.

### 21.5. No Universal Percentage Threshold Fits Every NoSQL Cluster

A 100 GB cluster and a 100 TB cluster differ sharply; filesystem, engine, growth rate, and recovery workflows set the real reserve. Numbers like 70/80/90% are **starting heuristics to calibrate**.

## 22. Tiered Actionable Alerting

| Level | Illustrative signal | Action |
|---|---|---|
| Information | Disk growth exceeds baseline | Check ingest, indexes, and retention |
| Warning | Forecast hits headroom within days | Plan capacity expansion or cleanup |
| High | A volume nears safety reserve; compaction/backups at risk | Page on-call; shed load / add capacity |
| Critical | Too few free bytes for writes/recovery; errors/throttling appear | Run incident runbook; protect durability |

### 22.1. Combine Percentage, Bytes, and Time

Strong alerts combine `freePercent`, `freeBytes`, `timeToReserve`, `compactionBacklog`, and `writeErrorRate`.

### 22.2. Forecasts Need Proper Windows

When compaction swings disk usage sharply, a 5-minute linear regression misfires. Use multi-hour windows and seasonal baselines to avoid alert fatigue.

### 22.3. Never Wait for `df` = 100%

At 100%, tools cannot write temp files, metadata, snapshots, checkpoints, or logs—often making safe cleanup impossible.

### 22.4. Alert per Volume and Shard

Detect when Node A's PVC hits 95% even while peers sit at 55%. Cluster averages hide failing nodes.

### 22.5. Alerts Need Owners and Runbooks

A bare "disk high" alert lacking topology context, volume owner, backup owner, and remediation steps invites panic-driven deletions.

## 23. Core Metrics for Log, Snapshot, and Disk Policy

| Group | Metrics |
|---|---|
| Disk | Total/used/available bytes, percent free, inodes |
| Growth | GiB/day per volume, 7d/30d trend, time-to-reserve |
| I/O | Read/write bytes/s, IOPS, latency, queue depth |
| Database data | Live size, index size, SSTables/segments, tombstones |
| Engine logs | WAL/commitlog/oplog/AOF/translog size, checkpoint health |
| Replication | Replica lag, retained history window, resync risk |
| CDC | Consumer lag, oldest unprocessed event, retention horizon |
| Snapshot | Count, age, estimated occupied bytes, upload status |
| Backup | Last successful, restore verified, chain dependencies, encryption |
| Maintenance | Compaction/flush/rewrite backlog and errors |
| App logs | Bytes/day, archive count, exporter queue/backpressure |
| Capacity | PVC/resource quotas, per-node skew, forecast |
| Correctness | Write failures, read-only mode, data recovery errors |

### 23.1. Never Rely on `du` Alone

`du` path totals can be skewed by hard links; `df` reflects filesystem blocks, while DB metrics explain internal allocation.

### 23.2. Log Exporter Queues Can Fill Disks

If network connectivity to the central log collector drops, local agent spools grow fast—track log pipelines separately from live DB data.

### 23.3. Snapshot Success Is Not Enough

Backup jobs succeeding for months without a restore drill represent silent risk. Track **age of last verified restore**.

### 23.4. Trend Direction Matters More Than One Number

80% used and falling after compaction is completely different from 80% used and climbing 100 GB/hour. Track derivatives alongside maintenance events.

## 24. Prometheus Example: Alerting on Free Capacity

On a host with `node_exporter`, metric names and labels may look like:

~~~promql
node_filesystem_avail_bytes{mountpoint="/var/lib/db"}
  / node_filesystem_size_bytes{mountpoint="/var/lib/db"}
~~~

This ratio is the **free capacity fraction**; multiply by 100 for percentage.

### 24.1. Forecasting with `predict_linear`

Illustrative expression:

~~~promql
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/var/lib/db"}[6h],
  24 * 3600
) < 0
~~~

This predicts negative free bytes within 24 hours—not a guarantee of exact exhaustion timing. Use only with sufficient sample history unskewed by transient snapshot/compaction swings, and compare against your real reserve threshold rather than `0`.

### 24.2. `avail` Differs from `free`

On many filesystems, root-reserved blocks make `avail` smaller than total `free`. Alert on the metric closest to space actually usable by the database process.

### 24.3. Volume Labels Must Match Reality

Kubernetes/PVCs may require kubelet volume stats or CSI storage-provider metrics instead of `node_exporter` mountpoints. Verify scrape targets and filesystem types.

### 24.4. Exclude Pseudo-Filesystems

`tmpfs`, `overlay`, container ephemeral filesystems, and data PVs have distinct semantics. Allowlist the exact mounts/volumes worth alerting on.

### 24.5. Add Safety Conditions

The PromQL above is a read/forecast snippet only; production alerts also need `for` durations, severity, labels, owners, maintenance silences, and version checks.

## 25. Read-Only Filesystem Inspection Commands

In an authorized Linux environment:

~~~bash
df -h /var/lib/db
df -i /var/lib/db
du -sh /var/lib/db
du -sh /var/log/my-service
ls -lh /var/log/my-service
~~~

These are **observation-only** commands that modify nothing. Replace example paths with real mounts; recursive `du` on huge data directories generates heavy I/O, so prefer telemetry/snapshot metadata or run off-peak.

### 25.1. `df`

Reports filesystem capacity and free space. Does not identify which subdirectories grew; always check the right mountpoint.

### 25.2. `df -i`

A disk can have free GB yet run out of **inodes** due to millions of tiny files, failing new file creation. Storage engines vary in file metadata patterns.

### 25.3. `du`

Shows per-path usage at potential I/O cost; hard links, sparse files, snapshots, and bind mounts affect interpretation.

### 25.4. Deleted-But-Open Files

On Unix-like systems, unlinking a file still held open by a process keeps its blocks allocated—so `df` stays high even though `ls` hides the file. Inspect open file descriptors and follow approved lifecycle/restart procedures—**never blindly kill the database**.

### 25.5. Destructive Commands Do Not Belong in Diagnosis

Never run `rm -rf` inside data directories, truncate journals/AOFs/oplogs, or delete snapshot repository objects manually just to test freeing space.

## 26. Kubernetes and Containers: Two Types of Disk Pressure

### 26.1. PVC / PV

Databases persist data on PersistentVolumeClaims, which may support resizing depending on StorageClass and CSI backend. Monitor `capacity`, `used`, `available`, PVC events, and filesystem resize support.

### 26.2. Ephemeral Storage

Container `stdout`/`stderr` logs, writable layers, temp files, and `emptyDir` consume node ephemeral storage. Pod eviction from ephemeral pressure is **different** from a full DB PVC.

### 26.3. Container Runtime Log Rotation

Container runtimes and `kubelet` configure log rotation; application-level file logging can bypass those limits and fill writable layers. Keep logging architecture consistent.

### 26.4. PVC Resizing Is Not Always Instantaneous

The storage provider may expand the block volume while the filesystem still needs online expansion; some backends only resize offline or enforce quotas. Plan per StorageClass and CSI driver version.

### 26.5. StatefulSet Replica Balance

Each pod owns its own PVC. One full PVC while three peers have free space is not solved by "cluster has 40% free" if replicas cannot immediately shed data.

## 27. Designing Cleanup Policies: Pre- and Post-Conditions

A safe cleanup job follows:

~~~text
DISCOVER CANDIDATES (read-only)
    -> CHECK owner/retention/legal hold
    -> CHECK backup/replica/CDC dependencies
    -> CHECK snapshot chain and verified restore
    -> APPROVE change in required scope
    -> DELETE through supported API
    -> VERIFY catalog, recoverability, actual free bytes
    -> AUDIT outcome
~~~

### 27.1. Never Select Candidates by `mtime` Alone

An old base backup may anchor today's incrementals. An old log file may hold recovery history needed by a lagging replica. Age alone never proves safe-to-delete.

### 27.2. Grace Periods

Adding a delay between "eligible for expiration" and "actual deletion" protects replication, uploads, legal holds, and manual rollback within policy bounds.

### 27.3. Dry Runs

Cleanup tools should output candidate IDs, rationale, estimated bytes, backup chains, tenant/resource scope, and policy decisions before deleting. Never let dry-run mode execute `delete`.

### 27.4. Idempotency

Rerunning a cleanup job must never delete unrelated copies or treat missing files as permission to wipe chains. Target explicit snapshot IDs and catalog state rather than broad globs.

### 27.5. Audit Trails

Record the actor/automation, policy version, resource ID, approval, deletion timestamp, outcome, and restore evidence—without logging credentials or sensitive data.

## 28. Safe Snapshot Cleanup Pseudocode

~~~text
function planSnapshotCleanup(catalog, policy, now):
    candidates = []
    for snapshot in catalog.listAll():
        if snapshot.age(now) < policy.minimumRetention:
            continue
        if snapshot.hasLegalHold:
            continue
        if not snapshot.backupUploadVerified:
            continue
        if not snapshot.restoreChainValidated:
            continue
        if catalog.isRequiredBaseForRetainedIncremental(snapshot):
            continue
        if catalog.isLastKnownGoodRestorePoint(snapshot):
            continue
        candidates.add({
            id: snapshot.id,
            reason: "expired-and-safe-to-review",
            estimatedReclaimBytes: snapshot.estimateExclusiveBytes()
        })
    return candidates   // NO DELETION

function executeApprovedCleanup(plan, approval, snapshotApi):
    assert approval.matches(plan)
    for item in plan:
        assert snapshotApi.revalidateEligibility(item.id)
        snapshotApi.deleteSnapshotUsingSupportedOperation(item.id)
    verifyBackupCatalogAndFilesystem()
~~~

### 28.1. "Plan" Must Have Zero Side Effects

The planning function only lists candidates without deleting anything. Final sign-off may require backup, DB, and security owners per policy.

### 28.2. Revalidate Immediately Before Deleting

A new incremental backup could start between planning and execution. Re-verify eligibility right before deletion.

### 28.3. Exclusive Bytes Are Only an Estimate

Hard links, CoW, and shared segments mean deleting a snapshot can reclaim fewer bytes than estimated. Never declare an incident resolved from estimated reclaim figures alone.

### 28.4. Vendor APIs Preserve State

`deleteSnapshotUsingSupportedOperation` is an abstract method. Implementations must call reviewed backend APIs/tools, never shell `rm` on random paths.

## 29. At 90–95% Disk: Act Calmly Yet Quickly

### 29.1. Identify the Constraining Mount/Volume

Is it DB data, WAL, log exporter spool, backup staging, or node ephemeral storage? Check `df`/PV stats alongside DB metrics.

### 29.2. Stop the Bleeding

Where permitted, pause noncritical bulk loads, dial down debug logging, cap ingest, or throttle noisy tenants. **Never arbitrarily kill durability or replication components**, as that can force logs to retain even longer.

### 29.3. Prefer Low-Risk Mitigations

Expand volumes or attach storage where supported, offload already-verified app log archives, or clear staging files via owner-approved procedures instead of touching engine files.

### 29.4. Protect Write Correctness

Acknowledged writes must retain recovery guarantees. Never disable write concern, delete WALs, or turn off `fsync` during an incident without formal architectural approval.

### 29.5. Avoid Generating Extra Temp Data

Running a full snapshot, reindex, or giant compaction near 95% can push the disk to 100%. Follow engine recovery runbooks carefully.

## 30. When the Disk Is Already Full: Priority Runbook

**This is a decision tree**, not automated commands across every engine:

~~~mermaid
flowchart TD
    ALERT["Disk full / write errors"] --> SCOPE["Identify exact volume and owner"]
    SCOPE --> SAFE["Protect data integrity and limit new workload"]
    SAFE --> CAP["Can safely expand capacity?"]
    CAP -->|"Yes"| EXPAND["Approved volume expansion / add capacity"]
    CAP -->|"No"| ALT["Find independently owned reclaimable files"]
    ALT --> CHECK["Verified backup + dependency + legal checks"]
    CHECK --> API["Supported cleanup API only"]
    EXPAND --> VERIFY["Verify DB recovery / writes / replication"]
    API --> VERIFY
    VERIFY --> ROOT["Fix growth/root cause and alert policy"]
~~~

### 30.1. Confirm Integrity Before Acting

If the DB already reports corruption or recovery errors, stop destructive actions and follow vendor incident procedures. Never delete random files to force a database to boot.

### 30.2. Shedding Load or Going Read-Only May Be Necessary

Depending on product, bounded admission, read-only fail-safe, or temporary write rejection protects data integrity. Coordinate with business and operational protocols.

### 30.3. Backup Before Cleanup If Viable?

Never write a large backup onto the exact full volume; it will fail and worsen the outage. Verify the latest off-volume backup and use external backup targets if supported.

### 30.4. Re-Evaluate After Reclaiming Space

Verify write paths, quorum, replication, compaction, CDC, snapshots, and free bytes before declaring recovery.

### 30.5. Never "Recover" by Deleting Temp Directories

Engine temp files may hold recovery state, index merges, or transaction checkpoints. Clean up only via vendor/engine lifecycle tools.

## 31. Disk Growth Caused by Lagging Replicas or CDC Consumers

A secondary goes offline for four days; the primary retains replication/change history far longer than normal per product mechanics.

### 31.1. Diagnose

Inspect replication lag, oplog/history windows, oldest retained checkpoints, consumer offsets/leases, source log growth, and bytes/day.

### 31.2. Never Purge History Before Understanding Impact

Deleting history strands lagging secondaries/consumers and forces expensive full rebuilds, piling heavy I/O and network onto a struggling cluster.

### 31.3. Remediation Options

Restore the lagging consumer/replica, expand disk capacity, tune retention safely, run a planned rebootstrap if the window already lapsed, or offload backlogs to durable streams where supported.

### 31.4. Separate Queue Retention from Source Log Retention

A CDC connector may have checkpointed into a broker while downstream consumers still lag. Check checkpoints at every tier rather than treating one offset as permission to wipe source history.

### 31.5. Track Time-to-Retention-Expiry

Do not watch bytes alone; measure the margin between the lagging consumer and the oldest available event so alerts fire before resumability is lost.

## 32. Disk Growth Caused by Log Levels and Observability Pipelines

A service turns on `DEBUG` temporarily to debug retries and forgets to turn it off, writing 10 KB JSON per request at 10,000 requests/s:

\[
10{,}000\times 10\ \text{KB/s}
=100{,}000\ \text{KB/s}\approx100\ \text{MB/s}.
\]

That equals roughly 8.6 TB/day (decimal) sustained, before compression and real traffic variation.

### 32.1. Avoid Infinite Debug Flags

Attach TTLs and owners to debug sampling flags so they auto-expire. Never dump full user payloads.

### 32.2. Rotate and Cap

Enforce rolling policies on app log files plus quotas, bounded buffers, and remote retention on log collectors. Alert if local spool fills—never let it spill onto database PVCs.

### 32.3. Central Logging Does Not Mean Zero Local Disk

Agents spool locally on nodes/volumes during network drops. Monitor exporter backlogs and local buffer caps.

### 32.4. Security and Privacy

Logs containing secrets can trigger a worse security incident than a full disk. Enforce redaction, sampling, IAM controls, and data-classified retention.

## 33. Disk Growth Caused by Broken Snapshot Retention

A cluster takes daily snapshots; backup uploads succeed, yet local snapshot cleanup is disabled.

~~~text
Day 1: first snapshot.
Day 2–20: compactions rewrite live files.
Old SSTables/blocks remain referenced by old snapshots.
Free disk shrinks even though live row count is stable.
~~~

### 33.1. Diagnose via the Catalog

Check snapshot counts/ages, upload verification status, base/incremental chains, estimated exclusive bytes, and physical disk deltas.

### 33.2. Never Delete "All Snapshots"

The newest snapshot may be needed for rollback or restore. Purge only through supported APIs matching policy and verified backup chains.

### 33.3. Deleting One Snapshot May Free Little Space

Shared hard links/segments distort estimates. Verify `df` after cleanup and keep forecasting.

### 33.4. Prevent Recurrence

Tie post-upload cleanup to verified uploads, retention checks, and an alert on `oldest local snapshot age`.

## 34. Disk Growth Caused by Stalled Compaction

A write-heavy LSM database falls behind on compaction due to insufficient IOPS, overloaded nodes, or critically low free disk:

~~~text
Write input > sustainable compaction throughput
    -> L0/SSTable backlog grows
    -> read/write amplification increases
    -> more disk usage and latency
    -> less space available for compaction
~~~

### 34.1. Symptoms

Pending compaction tasks/bytes, SSTable count, disk write bandwidth, read amplification, and latency climb hourly even when logical live data stays flat.

### 34.2. Never Delete SSTables Manually

SSTables/segments carry checksums, indexes, manifests, and replica semantics. Deleting them corrupts the DB or loses data. Tune compaction per engine rules.

### 34.3. Expanding Storage May Be Necessary

If compaction lacks scratch space to run, safe volume expansion lets the engine reclaim space cleanly; then investigate root write amplification.

### 34.4. Inspect TTLs and Schemas

Massive partitions, heavy tombstones, or version-churning update patterns drive compaction debt. Review data models and retention together.

## 35. Disk Growth Caused by Rebalancing and Repair

Adding new nodes or returning old ones triggers SSTable/shard/replica streaming, temporarily inflating disk and network usage.

### 35.1. Size for Peak Capacity

During data movement, the source may retain old copies until destination verification completes, temporarily raising total physical footprint.

### 35.2. Repair and Anti-Entropy

Some NoSQL engines require repair for replica consistency and deletion safety. Skipping repair to "save disk" creates severe data risk.

### 35.3. Losing a Node on a Nearly Full Cluster

Surviving nodes may lack headroom to receive replacement replicas. Plan N−1 capacity beforehand.

### 35.4. Pre-Migration Snapshots

Safety snapshots taken before cutovers consume storage too. Never start a migration without staging/backup headroom.

## 36. When `df`, `du`, and DB Metrics Disagree

| Symptom | Possible cause |
|---|---|
 `df` used is high, `du` looks low | Deleted-but-open files, hidden mounts, snapshots, reserved blocks |
 `du` across paths exceeds `df` used | Hard links/shared blocks, overlapping path scans |
 DB logical size is small, filesystem used is high | Indexes, WALs, snapshots, compaction, backups |
 Snapshot UI reports 1 TB, deleting frees 50 GB | Shared segments / hard links |
 Plenty of free bytes, yet writes fail | Inode exhaustion, quotas, read-only mount, permissions |
 PVC resized, yet filesystem free unchanged | Filesystem resize incomplete or wrong mount |

### 36.1. Deleted-But-Open Files

On Linux, unlinking a file does not free blocks until the last file descriptor closes. Stop deleting more files; inspect the owning process.

### 36.2. Sparse Files

Logical file length can exceed allocated blocks; backup/snapshot tools handle sparse allocations differently.

### 36.3. Filesystem Reserved Space

Blocks reserved for root/system processes mean usable space for the DB process is lower than raw free space.

### 36.4. Node vs Container View

Containerized processes may see different mount namespaces/overlays than the host; bind dashboard metrics to the exact PVC/volume.

### 36.5. Quotas Are an Independent Ceiling

User, volume, or account quotas can reject writes even while the underlying physical filesystem has free space. Check permissions, quotas, and storage-class limits.

## 37. Distinguishing Disk Full from Other Errors

A write failure can come from:

- Filesystem `ENOSPC` (out of blocks).
- Inode exhaustion.
- Volume quotas or account storage limits.
- Read-only filesystem triggered by I/O errors or policy.
- Extreme disk latency causing timeouts.
- Insufficient scratch space for compaction, rewrites, or backup staging.
- Unreachable node, leader, or quorum failures.
- Unrelated schema, transaction, or authorization errors.

### 37.1. Error Taxonomy

Never lump all failures into `database unavailable`. Log exact SDK/server error codes, node/volume IDs, `requestId`, operation, and timestamps.

### 37.2. Unknown Write Outcomes

Write timeouts or connection resets during disk incidents do not prove the write failed. Use stable `commandId`/idempotency and authoritative reconciliation on retries.

### 37.3. Never Sacrifice Durability to "Survive"

Disabling journals/WAL/`fsync` or lowering write concern speeds up ACKs while breaking durability contracts. That is never safe disk cleanup.

### 37.4. Read-Only Mode Can Be a Safety Feature

Some engines block writes automatically when disks near exhaustion. Never bypass those guardrails to keep ingesting if recovery can no longer be guaranteed.

## 38. Lifecycle-Driven Capacity Planning

Simple model:

~~~text
Live data growth
+ index growth
+ replicated copies per node/placement
+ log/CDC retention
+ snapshots retained
+ compaction/rewrite peak
+ backups staging
+ failure recovery headroom
+ OS/container overhead
= required physical capacity per failure domain
~~~

### 38.1. Size per Node, Not Just Dataset Total

Partition skew and replica placement cause hot nodes to fill first. Size from peak per-node utilization and expected rebalance cost.

### 38.2. Size from Ingestion and Retention

50 GB/day × 30 days = 1.5 TB raw ingest before compression, indexes, and versioning—never treat that number as exact physical usage.

### 38.3. Separate Steady-State from Peak

Compaction, backups, migrations, and node replacements can push peak storage well above steady-state footprint depending on engine.

### 38.4. Capacity Planning Is Recurring

Review growth, free bytes, retention windows, cost, and restore readiness weekly/monthly. Waiting for an incident is too late.

## 39. Permissions and Access Control for Cleanup Automation

### 39.1. Least Privilege

Backup jobs need create/upload rights; cleanup jobs need delete rights scoped strictly to target repositories; public APIs and application runtimes must never hold snapshot-delete permissions.

### 39.2. Separation of Duties

Proposing cleanup and approving deletion of critical backups should belong to distinct roles where security policy requires.

### 39.3. Object Lock / Immutable Backups

Ransomware-resilient backups need immutable retention or compatible object locks, balanced against legal erasure rules and cost.

### 39.4. Idempotent Workflows

Automation should carry manifests, `jobId`s, candidate lists, and audit logs so retries on lost responses never delete unintended copies.

### 39.5. Compromise Scenarios

If application credentials leak, attackers must not be able to wipe both live data and backups. Isolate identities and failure domains.

## 40. Rollout Plan for Log and Snapshot Policies

### Phase 1 — Inventory

Catalog every volume, owner, DB product/version, log type, snapshot repository, backup location, retention requirement, RPO/RTO, and data sensitivity.

### Phase 2 — Baseline

Measure daily log bytes, snapshot exclusive growth, live data/index sizes, compaction debt, CDC lag, peak node utilization, and restore times.

### Phase 3 — Policy

Define what rotates, archives, snapshots, and expires; approvers; safe cleanup APIs; headroom thresholds; and exception rules.

### Phase 4 — Automate Safely

Deploy log rolling/sampling, backup verification, dry-run candidate reporting, retention-aware deletion, audit logs, and forecast alerts.

### Phase 5 — Validate Recovery

Drill restores, replica catch-up, CDC resume, and N−1 failures in appropriate environments. Tune parameters if RPO/RTO or safety margins miss targets.

### Phase 6 — Operate and Refine

Monitor drift from schema/index/write-rate shifts; review policies regularly and update after incidents or topology changes.

## 41. Operational Policy Template in YAML

This is a **documentation template**, not a config file automatically ingested by any database:

~~~yaml
database:
  module: "Database No SQL"
  productVersion: "<product/version>"
  topology: "<replicas/shards/regions>"
  dataVolume: "<volume id>"
  owner: "<DB team>"

recovery:
  rpo: "<approved duration>"
  rto: "<approved duration>"
  latestVerifiedRestore: "<timestamp>"
  pointInTimeRecoveryWindow: "<verified window>"
  requiredReplicationHistory: "<lag plus margin>"

logs:
  application:
    rotateByTime: true
    rotateBySize: true
    maxLocalBytes: "<measured limit>"
    retention: "<approved days>"
    sensitiveFieldsRedacted: true
    shipToCentralStore: true
  audit:
    retention: "<security/legal policy>"
    immutableStorage: "<if required>"
  engineRecovery:
    managedByDatabase: true
    manualFileDeletionAllowed: false
  cdc:
    retentionWindow: "<source capability>"
    monitorOldestConsumerLag: true

snapshots:
  creation: "<database-supported mechanism>"
  schedule: "<backup schedule>"
  localStagingRetention: "<policy>"
  remoteBackupRetention: "<policy>"
  uploadManifestVerification: required
  restoreTestFrequency: "<approved interval>"
  legalHoldAware: true
  incrementalDependencyAware: true
  deletion: "vendor-supported API after approval"

capacity:
  forecastWindow: "<hours/days>"
  reserveBytes: "<compaction/rebuild/backup need>"
  reservePercent: "<product-specific>"
  warningTimeToReserve: "<duration>"
  criticalFreeBytes: "<threshold>"
  trackPerNodeAndVolume: true

operations:
  deleteDryRun: required
  deleteApproval: "<policy owner>"
  incidentRunbook: "<link>"
  changeAudit: required
  retentionReview: "<cadence>"
~~~

### 41.1. Placeholders Are Not Defaults

Populate fields based on product/backup capabilities, measured growth, and operational obligations—never copy one static threshold across all clusters.

### 41.2. Retention Windows Must Be Proven

If `pointInTimeRecoveryWindow` says 7 days, verify that intact snapshot/log chains actually cover 7 days—not just that config says `7d`.

### 41.3. Cleanup Policies and Incident Runbooks Are Related Yet Distinct

Retention automation runs periodically on clearly safe candidates; disk-full incidents demand human judgment and recovery priority—never bypass approvals to delete unverified data.

## 42. Checklist Before Cleaning Up Snapshots or Logs

1. **Is this an app log, audit log, WAL, oplog, CDC log, or snapshot?**
2. **Which engine/vendor owns the file or resource?**
3. **Which volume is filling, and how many free bytes and inodes actually remain?**
4. **Has snapshot backup upload been verified?**
5. **Are manifests, checksums, and catalog states complete?**
6. **Has a restore been tested from this backup chain?**
7. **Are there PITR/log dependencies that must stay?**
8. **Is any replica or CDC consumer lagging abnormally?**
9. **Do any incremental backups depend on this snapshot/base?**
10. **Does a legal hold, audit retention rule, or security incident pin this copy?**
11. **Do tenant/region retention policies permit deletion?**
12. **Can candidates be previewed via a dry run first?**
13. **Are approvals and audit trails in place?**
14. **Is the deletion tool/API vendor-supported?**
15. **Could deletion break engine recovery or replication consistency?**
16. **Do estimated reclaimed bytes account for hard links/shared blocks?**
17. **Does enough capacity remain for compaction/rebuilds post-cleanup?**
18. **Is there a rollback/restore plan if a mistake is discovered?**
19. **How will you verify free bytes, recovery, replicas, and write paths afterward?**
20. **Has the root cause of log/snapshot accumulation been fixed?**

## 43. Real-World Scenario: App Logs Fill Node Ephemeral Disk

A Java service enables `TRACE` for 30 minutes to debug retries and forgets to turn it off. Pods write local files to the container writable layer; `kubelet` reports ephemeral storage pressure.

### 43.1. Symptoms

Node disk usage climbs while the DB PVC stays fine. Log bytes/request jump right after a release or feature flag change. Pods risk eviction even while persistent DB volumes have plenty of room.

### 43.2. Mitigation

Disable `TRACE` in scope, restore log sampling/rolling, and inspect log shipper backlogs—never touch the database data directory.

### 43.3. Long-Term Fix

Time-bounded debug flags, local log size caps, centralized retention, payload redaction, alerts on log growth, and ephemeral storage budgets.

### 43.4. Lesson

"Disk full" can hit **node ephemeral storage** rather than the database PVC. Identify the exact mount before acting.

## 44. Real-World Scenario: Cassandra Snapshots Pin Old SSTables

A Cassandra cluster takes pre-migration snapshots weekly without cleaning them up. Live data barely grows, yet physical disk usage climbs because compaction rewrites SSTables while snapshots pin old hard-linked files.

### 44.1. Symptoms

Snapshot count/age rises; live size stays steady while old SSTables linger; free disk shrinks. `du` reports confusing numbers across hard links.

### 44.2. Verify

List snapshots using Cassandra/ScyllaDB tools, reconcile against backup manifests and verified off-site copies, and check incremental chains and legal holds.

### 44.3. Safe Cleanup

Purge only eligible snapshots through supported tools while monitoring actual reclaimed physical bytes and compaction health.

### 44.4. Prevent Recurrence

Pair post-upload snapshot cleanup with dry runs/approvals, alerts on oldest local snapshot age, and periodic restore drills.

## 45. Real-World Scenario: Oplog Window Shrinks During a Write Spike

A MongoDB replica set loses network connectivity to one secondary while the primary receives a multi-fold write spike.

### 45.1. Symptoms

Replication lag climbs and catch-up history threatens to exceed the oplog window. Change-stream consumers can also break if they fall outside retained history.

### 45.2. Wrong Action

Manually deleting journal/oplog files or shrinking history blindly to "reclaim disk."

### 45.3. Proper Response

Diagnose lag sources, check remaining history and write load, restore the replica if still within window, or prepare an initial sync / rebootstrap per supported runbooks if history lapsed.

### 45.4. Capacity

Size retention and headroom for peak write rates and recovery times—not last month's average.

### 45.5. Lesson

Logs can be a **mandatory pillar of availability and recoverability**, never a disposable cache.

## 46. Real-World Scenario: Redis AOF Rewrite Fails

Redis stores state requiring durability; the AOF grows under write load, and a rewrite meant to shrink it fails because the disk lacks space for temporary output.

### 46.1. Symptoms

AOF/rewrite status reports errors, free disk is low, persistence error metrics climb, and writes may block depending on config.

### 46.2. Never Delete an Active AOF

Deleting the AOF breaks the recovery chain; instead evaluate expanding capacity, shifting staging, or recovering persistence via supported procedures.

### 46.3. Budget for Peak Rewrite Size

Temp space needed during rewrite can exceed the active AOF size—never size disk solely from live key memory.

### 46.4. Restore Test

After recovery, test AOF/RDB loading on a copy in an isolated environment to verify state and acceptable data loss bounds.

## 47. Real-World Scenario: CDC Consumer Stopped Longer Than Retention

An app builds search projections from a change feed. The consumer stays down for days while the source retains bounded change history.

### 47.1. Symptoms

CDC lag and oldest unprocessed event age climb, resume tokens/offsets near expiry, and source history may pressure disk in self-managed setups.

### 47.2. Mistake

Trimming history to free disk while the consumer still needs it and resuming at "now," silently dropping changes.

### 47.3. Response

Restore the consumer and capacity, check earliest available position, and if history is gone, run a supported snapshot + CDC bootstrap with consistent watermarks and idempotent applies.

### 47.4. Prevent Recurrence

Alert on consumer lag relative to retention horizon, track replay costs, and maintain restart runbooks before windows expire.

## 48. Real-World Scenario: Elasticsearch Disk Watermarks

A search cluster ingests heavy documents and updates; segment merges and snapshots eat free disk, triggering disk watermarks and write blocks depending on version.

### 48.1. Symptoms

Shards stop relocating, writes block, unassigned shards or merge backlogs appear, and disk usage skews across nodes.

### 48.2. Controlled Mitigation

Throttle ingest, expand volumes/nodes via supported procedures, and review index lifecycle retention and snapshot repositories. Never delete segment or translog files.

### 48.3. Index Deletion Is Business Data Deletion

If an index is past retention with verified backups and approvals, use supported lifecycle APIs. Never treat `DELETE index` as temp-log cleanup.

### 48.4. Long-Term

Enforce Index Lifecycle policies, proper shard sizing, watermark headroom, snapshot repository verification, and predict-to-full alerts.

## 49. Common Mistakes

### "Any file named log can be rotated"

False. WALs, commitlogs, oplogs, AOFs, and audit logs have strict ownership and retention rules.

### "We have snapshots, so backups are safe"

False. Local snapshots die with the volume, may lack manifests or decryption keys, or may never have been tested via restore.

### "Daily snapshots mean PITR to any minute"

False without continuous change history and supported replay tooling.

### "Delete any file older than 7 days"

False if it is a base backup for incrementals, under legal hold, needed for replication history, or engine-owned.

### "Snapshot shows 1 TB, so deleting it frees 1 TB"

False under hard links, shared segments, CoW, and lingering references.

### "Once TTL expires data, disk drops immediately"

False because tombstones, compaction, and snapshot pins retain physical bytes.

### "CPU is low, so disk full isn't urgent"

False. Engines fail to write logs, checkpoints, or compactions even with idle CPUs.

### "Only alert at 95%"

Usually too late for staging, compaction, or rebalancing. Forecast headroom from growth rates.

### "Cluster has 30% free, so every node is safe"

False when one shard or PVC is nearing 100%.

### "Quickly clean up with `rm -rf snapshots`"

Unsafe without verifying engine tools, backup chains, and reference ownership.

### "Logical data is steady, so disk won't grow"

Index growth, write amplification, snapshots, WALs, CDC, and deleted-but-open files still grow physical bytes.

### "Backup upload succeeded means restore works"

Only integrity checks, versions, keys, manifests, and restore drills prove it.

### "Managed services need no capacity planning"

False; quotas, storage bills, retention, PITR, and per-partition limits still need active management.

### "Deleting logs fixes all write errors"

False; errors can stem from quotas, inode exhaustion, read-only mounts, or corruption.

### "Expanding the disk is the root fix"

Not if broken retention jobs, unbounded debug logs, or unbounded schemas keep filling it.

### "Lower write concern to survive the incident"

That breaks your durability contract—it is not safe cleanup.

### "`du` alone explains disk usage"

False; combine `df`, hard-link/snapshot semantics, engine stats, and volume mappings.

### "Deleted files didn't lower `df`, so keep deleting more"

Could be deleted-but-open file descriptors or shared blocks; diagnose first.

## 50. Practice Exercises

### Exercise 1 — Classifying Files

Distinguish a Logback archive, MongoDB oplog, Cassandra commitlog, Redis AOF, audit log, and snapshot; list owners and risks of deleting via filesystem scripts.

### Exercise 2 — Designing Retention

An app requires 15-minute RPO, 2-hour RTO, and 1-year audit logs. Design separate policies for app logs, engine logs, snapshots, backups, and PITR.

### Exercise 3 — Snapshots vs Backups

A hard-linked Cassandra snapshot sits on the same PVC. What happens if the PVC dies? Design off-site backup and restore verification.

### Exercise 4 — Hard-Link Accounting

Three snapshots all link to one 10 GB SSTable. Does deleting one snapshot guarantee freeing 10 GB? Explain reference semantics.

### Exercise 5 — CoW Snapshots

A CoW volume snapshot exists while live data mutates 100 GB afterward. Why does physical snapshot cost grow even though logical snapshot size looks similar?

### Exercise 6 — Comparing `df` and `du`

`df` reports 90 GB used while `du` shows 70 GB. List at least five possible causes and safe ways to verify.

### Exercise 7 — Inodes

A filesystem has 100 GB free yet refuses new files; `df -i` shows 100% inode usage. Explain why adding more GB may not fix it.

### Exercise 8 — Forecasting Time-to-Headroom

A 2 TB volume has 1.6 TB used, needs a 200 GB reserve, and sees 40 GB/day net growth. Compute time to reserve and time to full under a linear model.

### Exercise 9 — Snapshot Peaks

A node has 300 GB free; weekly compaction needs 250 GB and backup staging needs 180 GB, potentially overlapping. List what information is needed to budget reserves beforehand.

### Exercise 10 — Disk Alerts

Design warning/high/critical alerts using free percent, absolute bytes, forecasted time-to-reserve, and write failures, complete with owners and runbooks.

### Exercise 11 — Logback

Write a size/time rolling config for app logs specifying `maxHistory` and `totalSizeCap`, and contrast it with audit log retention.

### Exercise 12 — Log Explosions

A service logs 10 KB/request at 10,000 requests/s. Estimate GB/day and design sampling, TTL debug flags, and spool caps.

### Exercise 13 — Container Ephemeral Disks

A pod is evicted for ephemeral storage pressure while the DB PVC still has 60% free. In what order do you inspect container logs, writable layers, and `emptyDir`?

### Exercise 14 — PVC Growth

One database PVC nears 100% while cluster-wide free space looks plentiful. Explain why adding capacity to other nodes does not fix it automatically.

### Exercise 15 — MongoDB Oplog

Secondary lag exceeds available replication history. Why can't it resume from the old oplog position? Design a resync/rebootstrap plan.

### Exercise 16 — Cassandra Snapshots

Snapshot uploads finish, yet local snapshots remain uncleaned. Design dry-run cleanup tied to verified manifests and supported snapshot APIs.

### Exercise 17 — Redis Persistence

Redis AOF rewrite needs temporary space on a nearly full volume. Propose containment and capacity/recovery steps without deleting the AOF.

### Exercise 18 — Elasticsearch Watermarks

A search cluster blocks writes as one node nears full. Why must you not delete segments or translogs directly? Design recovery and lifecycle management.

### Exercise 19 — Incremental Chains

Full backup `F1` backs three retained incrementals. May `F1` be deleted after 7 days? Design dependency-aware retention.

### Exercise 20 — Restore Verification

A backup has a manifest and checksum yet no restore drill. List everything that could still fail during recovery, including encryption keys and app schemas.

### Exercise 21 — PITR

Snapshot taken at 00:00, log history retained until 12:00, restore needed at 13:30. Explain what extra history is required and what cannot be guaranteed.

### Exercise 22 — CDC Consumers

A connector stays down for 5 days while change history retains 3 days. Design alerts and recovery using consistent snapshots + CDC bootstrap.

### Exercise 23 — Tombstones

A table has a 7-day TTL yet disk usage fails to drop as expected. List compaction, tombstone, and snapshot metrics to inspect.

### Exercise 24 — Compaction

An LSM workload ingests 100 GB/day and compaction backlogs grow. Design a soak test plus capacity, schema, and TTL remediations.

### Exercise 25 — Rebalancing

A failed node needs its replica rebuilt onto two surviving nodes already at 85% used. Predict the risks and propose an N−1 headroom policy.

### Exercise 26 — Managed NoSQL

In DynamoDB or Cosmos DB, how do you manage backup retention, PITR, and TTL/storage costs without host filesystem access?

### Exercise 27 — Data Erasure

A tenant requests data deletion. Distinguish primary deletion, replica propagation, snapshot retention, backup legal holds, and erasure policies.

### Exercise 28 — Read-Only Diagnostic Checklist

Build a checklist using `df`, `df -i`, volume stats, DB metrics, and backup catalogs with zero mutating commands, reporting which facts remain unknown.

### Exercise 29 — Deleted-Open Files

An app deleted a 20 GB log, yet `df` did not drop. Explain file-descriptor semantics and a safe investigation workflow.

### Exercise 30 — Cleanup Approvals

Write planner pseudocode listing expired snapshots after checking uploads, legal holds, incremental bases, and recent restore tests. Explain why the planner must never delete directly.

### Exercise 31 — Metrics and PromQL

Design charts for free bytes/percent, growth rate, disk errors, snapshot counts, and retention horizons. Explain `predict_linear` limits when compaction fluctuates.

### Exercise 32 — 98% Disk Incident

Data PV hits 2% free, a backup job is about to start, and CDC lag is high. Which tasks do you prioritize, defer, and strictly forbid?

### Exercise 33 — Causal Chain

Trace the chain: heavy TTLs → tombstones → compaction backlog → disk usage → write timeouts → retry amplification. Identify falsifying metrics at each link.

### Exercise 34 — Backup Security

Application credentials accidentally hold backup-delete permissions. Design IAM, object lock/immutable retention, and separation of duties.

### Exercise 35 — Runbooks

Write runbooks for three distinct incidents: app logs filling node ephemeral disks, Cassandra snapshots pinning disk space, and an exhausted MongoDB oplog window. Every runbook must preserve recovery correctness.

### Exercise 36 — Critiquing a Bad Policy

A policy states: "Auto-delete any file in `/var/lib/db` older than 7 days; a completed snapshot means a verified backup; alert at 99% and disable journaling when disk runs low." Identify every flaw and rewrite a safe policy.

### Exercise 37 — Capacity Plan

Given a 6-node, 3-replica cluster growing 30 GB/day across partitions with overlapping snapshots/compaction and one hot shard, design a per-node capacity plan covering N−1 failures, growth forecasts, backups, and retention.

### Exercise 38 — Architecture Synthesis

Design an operational policy for a Java app + Cassandra source + Redis cache + Kafka CDC + object-storage backups: assign log owners, snapshot lifecycles, dashboards, alerts, cleanup permissions, restore drills, and full-disk safety per component.

---

**Conclusion:** **Log retention, snapshot cleanup, and disk-full prevention** are fundamentally about **recoverable data**, not hunting for big files to delete. Application logs can rotate by time and size, whereas **WALs, commitlogs, oplogs, AOFs, translogs, and CDC history are engine-managed assets** that may hold uncheckpointed writes or vital catch-up history. Snapshots need a full lifecycle: supported creation, upload and verification, backup-chain protection, restore drills, retention/legal-hold checks, and deletion strictly via supported APIs. Preventing full disks requires measuring **physical volumes and inodes per node**, understanding hard links/CoW, compaction, TTL/tombstones, and growth sources, forecasting **time-to-headroom** well before 100%, and keeping reserves for backups, rebuilds, and failovers. **When an incident hits, protect durability and recoverability first; expand capacity or shed load safely before ever considering deleting anything whose ownership and dependencies remain unverified.**
